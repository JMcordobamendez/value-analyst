import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.cli as cli
import valor.quote as market
from valor.cli import main
from valor.report import TABLE_ORDER, spanish, table_base
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=True)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def fetched(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal("1.2")) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")


def test_report_tables_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "report-tables", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_report_tables_gives_every_table_in_order_and_the_same_bytes_twice(capsys, env):
    fetched(capsys, env)
    code, first = run(capsys, env, "report-tables", "ACME")
    _, second = run(capsys, env, "report-tables", "ACME")
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there; `overrides`
    # only if one is in force (none here)
    bases = list(dict.fromkeys(table_base(n) for n in first["order"]))  # `unknowns` may come in parts
    assert [n for n in bases if n not in ("restatements", "sources", "identity")] == [
        n for n in TABLE_ORDER
        if n not in ("compare", "restatements", "overrides", "metrics_bank", "metrics_real_estate", "ffo",
                     "printed_measures", "price_discount", "sum_of_parts", "metrics_insurer", "old_standard")]
    assert bases[1] == "identity"  # the Ficha's table (Plan 5): after the summary and the overrides
    assert first["order"][-1] == "sources"  # the filing it stored, which a note may cite
    assert first["company"] == "Acme Corp"
    assert first["markdown"] == "\n\n".join(first["tables"][n] for n in first["order"])
    text = first["tables"]["accounts_is"]
    assert text.startswith("<!-- valor-table:accounts_is -->\n**Cuenta de resultados (millones de USD")
    assert "| Ingresos |" in text
    assert "latest_note" not in first and "latest_quarter" in first["tables"]


def test_the_tables_are_the_figures_the_other_commands_print(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--min-revenue-eur", "100")
    _, quarter = run(capsys, env, "latest", "ACME")
    revenue = Decimal(quarter["quarter"]["lines"]["revenue"]["current"]["value"]) / 1_000_000
    assert f"| Ventas | {revenue:.1f}".replace(".", ",") in out["tables"]["latest_quarter"]
    _, graham = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100")
    size = next(line for line in out["tables"]["graham"].splitlines() if "Tamaño" in line)
    assert size.startswith("| Tamaño: ventas de al menos 100 millones de euros | Cumple |")
    assert next(c for c in graham["criteria"] if c["id"] == "size")["verdict"] == "pass"
    assert (f"- Superados {graham['passed']} de {graham['of']}; cubiertos {graham['covered']}; "
            f"no superados {graham['failed']}; desconocidos {graham['unknown']}"
            ) in out["tables"]["graham"]


def test_the_peers_add_the_comparison_and_say_who_is_not_covered(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--peers", "NOPE")
    bases = list(dict.fromkeys(table_base(n) for n in out["order"]))
    assert bases[-4:] == ["compare", "fcf_bridge", "unknowns", "sources"]
    assert "- No cubierta: NOPE (no se ha descargado todavía)" in out["tables"]["compare"]
    assert "| Ventas |" in out["tables"]["compare"]


def test_a_peer_named_twice_or_the_company_itself_is_not_covered_as_a_duplicate(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--peers", "ACME", "NOPE", "NOPE")
    text = out["tables"]["compare"]
    assert "- No cubierta: ACME (ya está en la comparación)" in text
    assert text.count("- No cubierta: NOPE (") == 1  # listed once, as in `valor compare`
    _, plain = run(capsys, env, "compare", "ACME", "ACME", "NOPE", "NOPE")
    assert [c["company"] for c in plain["not_covered"]] == ["ACME", "NOPE"]


def test_report_tables_takes_the_options_of_metrics_and_graham(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME", "--years", "2", "--min-revenue-eur", "100",
                 "--peers", "ACME")
    assert out["tables"]["accounts_is"].splitlines()[3] == "| Línea | 2020 | 2021 |"
    assert out["tables"]["metrics_returns"].splitlines()[3] == "| Métrica | 2020 | 2021 |"
    assert "ventas de al menos 100 millones de euros" in out["tables"]["graham"]
    code, out = run(capsys, env, "report-tables", "ACME", "--fcf-window", "6", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "at least 7" in out["message"]
    code, out = run(capsys, env, "report-tables", "ACME", "--fcf-window", "7", "--lynch", "cyclical")
    assert code == 0  # a window longer than the history is a gap in the yields, not an error
    assert ("- [7] no hay cuentas de 2011: la historia guardada es más corta; no se usa Ventas, CAGR 5 "
            "años, por el mismo motivo en 2016; no se usa Ventas, CAGR 3 años, por el mismo motivo en 2018"
            in out["tables"]["summary_figures"])
    for years in ("0", "101"):  # the Plan 1 bounds of --years
        code, out = run(capsys, env, "report-tables", "ACME", "--years", years)
        assert code == 1 and out["error"] == "usage"
    for minimum in ("0", "-5", "abc"):  # as in `valor graham`
        code, out = run(capsys, env, "report-tables", "ACME", "--min-revenue-eur", minimum)
        assert code == 1 and out["error"] == "usage"


def test_without_an_interim_report_the_note_says_so_instead_of_a_table(capsys, tmp_path):
    seed_acme(tmp_path / "data" / "cache", interim=False)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "report-tables", "ACME")
    assert out.get("latest_note") == "no interim report after the last annual report"
    assert not any(name.startswith("latest_") for name in out["order"])


def test_the_day_given_to_every_calculation_is_the_exchange_day_not_the_utc_one(
        capsys, env, monkeypatch):
    fetched(capsys, env)
    seen = {}

    def spy(name):
        real = getattr(cli, name)

        def wrapped(*args, **kwargs):
            seen[name] = kwargs["today"]
            return real(*args, **kwargs)

        monkeypatch.setattr(cli, name, wrapped)

    for name in ("analyse", "graham", "latest", "compare"):
        spy(name)
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 2, 0, tzinfo=UTC))
    run(capsys, env, "report-tables", "ACME", "--peers", "NOPE")
    # 02:00 UTC is still the evening before in New York
    assert seen == dict.fromkeys(("analyse", "graham", "latest", "compare"), date(2026, 10, 21))


def test_the_price_ratios_are_those_of_the_stored_quote_as_metrics_prints_them(capsys, env):
    fetched(capsys, env)
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "USD",
        "--source", "Google Finance")
    _, metrics = run(capsys, env, "metrics", "ACME")
    _, out = run(capsys, env, "report-tables", "ACME")
    price = metrics["market"]["price"]
    assert (Decimal(price["value"]), price["mark"]) == (Decimal(10), "Q")
    assert f"| Precio | {spanish(Decimal(price['value']), 2)} {price['mark']} |" in out["tables"]["market"]
    assert ("- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra "
            "fuente; fuente indicada al darlo: Google Finance") in out["tables"]["market"]
    # the gaps are those of `valor metrics`: no cover share count, so no market cap, no PER
    no_shares = "missing_input:shares(cover_share_count_not_available)"
    assert metrics["market"]["market_cap"]["reason"] == no_shares
    assert "- [1] falta «Acciones»: la portada no trae recuento de acciones" in out["tables"]["market"]


def test_the_accounts_are_asked_for_as_many_years_as_the_metrics(capsys, env, monkeypatch):
    fetched(capsys, env)
    seen = []
    real = cli._accounts
    monkeypatch.setattr(cli, "_accounts", lambda *a: (seen.append(a[2]), real(*a))[1])
    run(capsys, env, "report-tables", "ACME", "--years", "12")
    assert seen == [12]  # a history longer than 10 years must not lose columns


def test_the_ficha_lists_the_years_with_discontinued_operations_the_engine_sees(
        capsys, env, monkeypatch):
    from dataclasses import replace

    fetched(capsys, env)
    real = cli._facts

    def with_line(ctx, company, **kw):
        found = real(ctx, company, **kw)
        template = next(f for f in found if f.value is not None)
        year = template.fiscal_year
        kept = [f for f in found if (f.line_item, f.fiscal_year) != ("discontinued_ops", year)]
        return [*kept, replace(template, line_item="discontinued_ops", value=Decimal("-42000000"))]

    _, plain = run(capsys, env, "report-tables", "ACME")
    assert "Años con actividades interrumpidas" not in plain["tables"]["identity"]
    monkeypatch.setattr(cli, "_facts", with_line)
    _, out = run(capsys, env, "report-tables", "ACME")
    row = [r for r in out["tables"]["identity"].splitlines()
           if r.startswith("| Años con actividades interrumpidas |")]
    assert len(row) == 1 and ": -42,0 M USD" in row[0]


# ---- the PDF in the Ficha, in «Lo que no sé» and in the accounts (Plan 6, Task 12) ----------------------


def ficha(**pdf):
    from valor.report import identity_tables

    base = {"years": {"pdf_checked": [], "pdf_checked_partial": [], "pdf_single": []},
            "not_looked": [], "check2_is_check3": [], "carve_out": [], "derived": [], "interim": [],
            "short_periods": [], "left_out": [], "filled": {"note_only": [], "comparative": []}}
    identity = {"standard": "ifrs-full", "lei": None, "isin": None, "cik": None, "source": "esef_xbrl",
                "cross_check": None, "years": {"esef_xbrl": [2019, 2020], "pdf": [2016, 2017, 2018]},
                "currency": "EUR", "discontinued": {}, "pdf": {**base, **pdf}}
    return identity_tables(identity)["identity"]


def row_of(text, name):
    [row] = [line for line in text.splitlines() if line.startswith(f"| {name} |")]
    return row


def test_the_identity_table_says_the_years_by_pdf_status_and_the_overlap_caveat():
    text = ficha(years={"pdf_checked": [2018], "pdf_checked_partial": [2016, 2017], "pdf_single": []},
                 esef_overlap={"year": 2018, "direct": True})
    row = row_of(text, "Años en PDF por estado")
    assert "comprobados (P): 2018" in row and "parciales (P½): 2016-2017" in row and "únicos" not in row
    assert "informe PDF: 2016-2018" in row_of(text, "Años por fuente")
    assert ("una pasada del solapamiento con ESEF avala directamente un solo año; los demás años de su "
            "diseño lo heredan") in text
    assert "2018" in row_of(text, "Solapamiento con ESEF")
    single = ficha(years={"pdf_checked": [], "pdf_checked_partial": [], "pdf_single": [2016]})
    assert "únicos (P¹): 2016" in row_of(single, "Años en PDF por estado")
    assert "avala directamente" not in single  # no overlap, no caveat to make


def test_the_identity_table_lists_the_figures_check_3_did_not_look_at_with_their_reason():
    text = ficha(not_looked=[
        {"line_item": "lease_interest", "fiscal_year": 2018, "why": "not_compared"},
        {"line_item": "ebit", "fiscal_year": 2016, "why": "other_layout"},
        {"line_item": "ebit", "fiscal_year": 2017, "why": "other_layout"},
        {"line_item": "revenue", "fiscal_year": 2019, "why": "esef_year"}])
    row = row_of(text, "Cifras que la comparación con ESEF no miró")
    assert "no comparada: Intereses de arrendamientos 2018" in row
    assert "otro diseño: EBIT (resultado de explotación) 2016-2017" in row
    assert "año del informe ESEF: Ingresos 2019" in row
    assert "Cifras que la comparación con ESEF no miró" not in ficha()  # nothing to say, no row


def test_the_identity_table_says_derived_pdf_lines_take_the_weakest_status_of_their_inputs():
    text = ficha(derived=[{"line_item": "gross_profit", "fiscal_year": 2017,
                           "status": "pdf_checked_partial"}])
    assert "líneas derivadas" in text and "el estado de su entrada más débil" in text
    assert "«calculada»" in text
    for line in ("total pasivo", "beneficio bruto", "beneficio neto", "deuda"):
        assert line in text.lower()
    assert "líneas derivadas" not in ficha()


def test_the_identity_table_says_the_last_pre_esef_year_had_check_2_and_3_as_one_comparison():
    text = ficha(check2_is_check3=[2018])
    assert ("en 2018, último año anterior a ESEF, la comprobación con el informe siguiente y la comprobación "
            "con ESEF son una sola comparación: el comparativo del primer informe ESEF") in text
    assert "una sola comparación" not in ficha()


def test_the_identity_table_says_an_interim_is_vouched_only_through_its_prior_year_comparative():
    text = ficha(interim=[2020])
    assert ("un informe intermedio se avala solo por su comparativo del año anterior: no pasa de P½"
            ) in text
    assert "los doce meses que mezclan piezas de ESEF y de PDF lo dicen" in text
    assert "dos fuentes distintas" not in text
    assert "ltm:mixed_sources" not in text
    assert "intermedio" not in ficha()


def test_the_identity_table_lists_carve_out_years_short_periods_and_what_was_left_out():
    text = ficha(carve_out=[2016], short_periods=[{"fiscal_year": 2015, "months": 7}],
                 left_out=[{"fiscal_year": 2014, "why": "another currency: GBP, not EUR; never converted"}],
                 filled={"note_only": [{"line_item": "lease_interest", "fiscal_year": 2020}],
                         "comparative": []})
    assert "2016" in row_of(text, "Años con carve-out") and "cuentas combinadas" in text
    assert "marca C" in text
    short = row_of(text, "Periodos cortos fuera de la serie")
    assert "2015: 7 meses" in short and "no se anualiza" in text
    left = row_of(text, "Años de PDF dejados fuera")
    assert "2014: cifras en otra moneda (GBP, no EUR); nunca se convierten" in left
    filled = row_of(text, "Huecos de cifras que ESEF solo da en las notas, rellenados desde el PDF")
    assert "Intereses de arrendamientos" in filled
    quiet = ficha()
    for name in ("Años con carve-out", "Periodos cortos fuera de la serie", "Años de PDF dejados fuera"):
        assert f"| {name} |" not in quiet


def test_the_pdf_source_has_its_name_and_its_documents_their_kind():
    from valor.report import SOURCE_KIND, SOURCE_NAME, sources_tables

    assert SOURCE_NAME["pdf"] == "informe PDF" and SOURCE_KIND["pdf_report"] == "informe PDF"
    assert SOURCE_KIND["pdf"] == "PDF web"  # the snapshot of a web PDF keeps its own kind
    table = "\n".join(sources_tables([{"id": "A1", "kind": "pdf_report", "filed": "2019-03-01",
                                       "url": "https://www.example.com/r.pdf"}], []).values())
    assert "| A1 | A | informe PDF | example.com |" in table


def test_a_pdf_check_failed_gap_and_a_label_not_mapped_gap_have_their_own_text():
    from valor.report import GAP_TEXT, _explained, unknowns_tables

    checks = ("printed", "not_consolidated", "text_lookup", "duplicate_disagrees", "sign", "identity",
              "table_shape", "scale", "currency", "comparative", "esef_overlap", "no_check")
    texts = [_explained(f"pdf_check_failed:{check}", GAP_TEXT) for check in (*checks, "other")]
    assert all(texts) and len(set(texts)) == len(texts), "each check says its own"
    assert _explained("pdf_check_failed:something_new", GAP_TEXT)  # a check we do not know still has a text
    assert "etiqueta" in _explained("label_not_mapped", GAP_TEXT)
    accounts = {"lines": [{"label": "Ingresos", "values": {
        "2017": {"value": None, "reason": "pdf_check_failed:comparative", "mark": "—"},
        "2018": {"value": None, "reason": "label_not_mapped", "mark": "—"}}}]}
    analysis = {"series": {}, "averages": {}, "stability": {}}
    text = unknowns_tables(analysis, accounts)["unknowns"]
    assert "sin valor" not in text and "pdf_check_failed" not in text and "label_not_mapped" not in text
    assert "una etiqueta del informe PDF" in text
    assert "no coincide con el comparativo de otro informe" in text


def test_the_net_change_row_is_after_fx_in_every_year_of_the_accounts_table():
    from valor.report import accounts_tables

    def cell(value, status, mark, **detail):
        return {"value": value, "status": status, "mark": mark, "reason": None, "flags": [],
                "detail": detail or None}
    net_change = {"line_item": "net_change_cash", "label": "Variación neta de la caja", "statement": "cf",
                  "unit": "currency", "values": {
                      "2018": cell("5000000", "official", "✓"),
                      "2019": cell("95000000", "pdf_checked_partial", "P½", as_printed="100000000",
                                   fx_effect="-5000000", net_change_includes_fx=True),
                      "2020": cell("100000000", "pdf_single", "P¹", as_printed="100000000",
                                   not_converted="no_fx_effect")}}
    accounts = {"currency": "EUR", "fiscal_years": [2018, 2019, 2020], "lines": [net_change]}
    text = "\n".join(t for n, t in accounts_tables(accounts).items() if n.startswith("accounts_cf"))
    row = row_of(text, "Variación neta de la caja")
    assert row.count("antes del efecto del cambio") == 0  # the note is a footnote number, not the cell
    cells = [c.strip() for c in row.strip("|").split("|")][1:]
    assert cells[0] == "5,0 ✓" and cells[1] == "95,0 P½" and cells[2].startswith("100,0 P¹ [")
    number = cells[2].split("[")[1].rstrip("]")
    assert f"- [{number}] antes del efecto del cambio" in text  # only the unconverted year says it
    assert "después del efecto del cambio en todos los años" in text
    plain = {**accounts, "lines": [{**net_change, "values": {"2018": net_change["values"]["2018"]}}]}
    assert "antes del efecto del cambio" not in "\n".join(accounts_tables(plain).values())


def test_the_ficha_says_the_statement_rule_as_it_is_with_its_crossings():
    text = ficha()
    assert "solo da una línea del estado que su tabla presenta" in text
    assert "depreciación y amortización" in text and "de un estado a otro" in text
    assert "las que una nota imprime" in text
    assert "el total de depreciación y amortización de una nota solo vale si casa" in text
    assert "STATEMENT_LINES" not in text


def test_a_line_a_pdf_year_did_not_give_has_its_own_gap_text_and_is_a_plain_absence():
    from valor.report import GAP_TEXT, PLAIN_ABSENCE, _explained

    assert "not_read_in_pdf" in PLAIN_ABSENCE  # the line itself is no news; the metric that needs it says so
    assert "no se toma como cero" in _explained("not_read_in_pdf", GAP_TEXT)
    assert _explained("missing_input:st_debt@2018(not_read_in_pdf)", GAP_TEXT)  # the metric's reason


def test_report_tables_still_renders_for_a_company_with_a_stored_quote_and_names_the_normalised_yield(
        capsys, env):
    fetched(capsys, env)
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "USD",
        "--source", "Google Finance")
    code, out = run(capsys, env, "report-tables", "ACME")
    assert code == 0 and "error" not in out
    _, metrics = run(capsys, env, "metrics", "ACME")
    assert "fcf_normalised_yield_adjusted" in metrics["market"]["yields"]
    unknowns = "\n".join(v for k, v in out["tables"].items() if k.startswith("unknowns"))
    assert "Rentabilidad FCF normalizado sobre VE ajustado" in unknowns


def test_the_first_page_of_report_tables_has_the_yields_of_the_last_year(capsys, env):
    fetched(capsys, env)
    _, out = run(capsys, env, "report-tables", "ACME")
    summary = out["tables"]["summary_figures"]
    assert "| Rentabilidad FCF normalizado sobre VE ajustado (2021) | — [3] |" in summary
    assert "| Rentabilidad FCF normalizado sobre VE conservador (2021) | — [4] |" in summary
    rows_only = summary.split("\n- [")[0]  # the table, without its footnotes
    assert "(5 años)" not in rows_only.split("ROIC medio (5 años)")[1] and "FCF simple" not in rows_only
    assert "- [3] falta «Beneficio neto consolidado» de 2021: el informe no trae esta línea" in summary
    assert "Aviso" not in summary  # no contrast to warn about without a price and a flow
