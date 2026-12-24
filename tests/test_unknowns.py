"""«Lo que no sé» starts with what the engine does not know: the figures without a value and the notes of
judgement it left on the figures that have one, explained, grouped, with their years (Plan 4)."""

import pytest

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    UNKNOWNS_WRAP,
    block_lines,
    table_base,
    unknowns_tables,
    year_ranges,
)


def cell(value=None, reason=None, notes=()):
    return {"value": value, "reason": reason, "notes": list(notes), "mark": "✓" if value else "—"}


def test_the_years_are_runs_and_a_gap_is_not_hidden():
    assert year_ranges([2016, 2014, 2015, 2019]) == "2014-2016, 2019"
    assert year_ranges([2020]) == "2020" and year_ranges([]) == "—"


def test_a_gap_of_the_accounts_and_a_judgement_of_the_metrics_are_explained_with_their_years():
    accounts = {"lines": [{"label": "Fondo de comercio", "values": {
        "2019": cell(reason="no_mapping"), "2020": cell(reason="no_mapping"), "2021": cell("5"),
        "2022": cell(reason="not_tagged")}}]}
    analysis = {"series": {"cash": {"maintenance_capex": {
        "2021": cell("3", notes=["floor_binds"]), "2022": cell("4", notes=["floor_binds"]),
        "2023": cell("4")}}}, "averages": {"roic": {"last5": cell(reason="insufficient_history:roic")}}}
    (block,) = unknowns_tables(analysis, accounts).values()
    assert ("| un concepto del informe sin mapear a la línea | Fondo de comercio | 2019-2020 | "
            "no_mapping |") in block
    assert ("| el capex de mantenimiento lo fija el suelo de la mitad de la depreciación | Capex de "
            "mantenimiento | 2021-2022 | floor_binds |") in block
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROIC medio (5 años) | — "
            "| insufficient_history |") in block


def test_figures_with_the_same_explanation_and_years_share_a_row():
    analysis = {"series": {"returns": {"roe": {"2014": cell(reason="insufficient_history:roe")},
                                       "roce": {"2014": cell(reason="insufficient_history:roce")}}},
                "averages": {}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROE; ROCE | 2014 | "
            "insufficient_history |") in block
    assert "not_tagged" not in block  # a plain absence is the accounts' own footnote, not a gap


def test_nothing_to_say_is_no_table_and_the_table_is_in_the_report_order():
    assert unknowns_tables({"series": {}, "averages": {}}, {"lines": []}) == {}
    assert TABLE_ORDER[-1] == "unknowns"


def test_apple_has_its_table_of_what_the_engine_does_not_know_and_each_part_fits_a_page(aapl_world):
    parts = [b for n, b in aapl_world.run["tables"].items() if table_base(n) == "unknowns"]
    assert parts and all("| Por qué | Cifras | Años | Código |" in b for b in parts)
    assert all(block_lines(b, UNKNOWNS_WRAP) <= BLOCK_BUDGET for b in parts)
    assert any("| el capex de mantenimiento lo fija el suelo" in b for b in parts)


def test_a_heading_goes_with_the_portrait_table_it_introduces():
    """Before a long portrait table (``unknowns`` is one), a heading left at the foot of a page would be
    its last line (``heading_ends_page``): it travels with the table in a block that is never broken."""
    from valor.pdfreport import body_html

    block = "<!-- valor-table:t -->\n**T**\n\n| a | b |\n|---|---:|\n| x | 1,0 ✓ |\n<!-- /valor-table:t -->"
    html = body_html(f"Texto.\n\n### El título\n\n{block}\n", allow_wide=True)
    assert '<div class="keep"><h3>El título</h3>' in html and html.index("Texto.") < html.index("keep")


NO_PRICE = "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla"


def graham(*criteria):
    return {"criteria": list(criteria), "currency": "USD"}


def crit(label, verdict, why, years, holds=None):
    return {"id": "x", "label": label, "verdict": verdict, "why": why, "years": years,
            "figures": {} if holds is None else {"holds_in_available_years": holds}}


def test_the_unknown_and_the_covered_criteria_of_graham_are_listed_with_their_years():
    result = graham(
        crit("Crecimiento del BPA", "unknown", "insufficient_history:9_of_12_years", [2017, 2018, 2019]),
        crit("Estabilidad de beneficios", "unknown", "insufficient_history:9_of_10_years",
             list(range(2016, 2025)), holds=True),
        crit("PER", "unknown", "missing_input:price(quote_not_stored)", []),
        crit("Liquidez", "pass", "", [2024]), crit("Tamaño", "fail", "revenue_below", [2024]))
    (block,) = unknowns_tables({"series": {}, "averages": {}}, {"lines": []}, graham=result).values()
    assert ("| historia insuficiente: no hay años bastantes para calcularla | Graham: Crecimiento del BPA "
            "| 2017-2019 | insufficient_history |") in block
    assert ("| criterio cubierto, no superado: cumple en los años que hay y el criterio pide más "
            "| Graham: Estabilidad de beneficios | 2016-2024 | insufficient_history |") in block
    assert (f"| {NO_PRICE} | Graham: PER | — | missing_input |") in block
    assert "Liquidez" not in block and "Tamaño" not in block  # a verdict is not an unknown


def test_the_figures_that_need_a_quote_say_so_once_the_quote_is_missing():
    gap = {"value": None, "status": "missing", "reason": "missing_input:price(quote_not_stored)", "notes": []}
    analysis = {"series": {}, "averages": {}, "latest_balance": {"fiscal_year": 2025}, "stability": {},
                "market": {"price": {"value": None, "reason": "quote_not_stored", "notes": []},
                           "market_cap": gap, "ev": {"adjusted": gap}, "ratios": {"per": gap},
                           "yields": {"fcf_yield_adjusted_last5": gap}}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert "| sin cotización guardada: `valor quote` la guarda | Precio | — | quote_not_stored |" in block
    assert (f"| {NO_PRICE} | Capitalización; VE ajustado; PER; "
            "Rentabilidad FCF de caja sobre VE ajustado (5 años) | — | missing_input |") in block


def test_the_latest_period_and_the_stability_notes_are_read_too():
    ltm_gap = {"value": None, "reason": "ltm_basis_differs:basis_break:asc606", "notes": []}
    left = {"value": "0.1", "notes": ["left_out:2023"], "mark": "✓J"}
    latest = {"available": True,
              "ltm": {"lines": {"revenue": ltm_gap}},
              "quarter": {"lines": {}}, "year_to_date": None,
              "market": {"shares": {"value": "5", "notes": ["stale_share_count"]},
                         "per_cap_ltm": {"value": None, "reason": "quote_not_stored", "notes": []}},
              "balance_sheet": {"date": "2026-06-30", "reason": "no_interim_balance"}}
    analysis = {"series": {}, "averages": {}, "stability": {"roic": {"stdev": left}}}
    (block,) = unknowns_tables(analysis, {"lines": []}, latest=latest).values()
    assert ("| los doce meses no salen en la misma base | Últimos doce meses: Ventas | — | "
            "ltm_basis_differs |") in block
    assert ("| un año no significativo queda fuera de la media | ROIC (desviación típica) | 2023 | "
            "left_out |") in block
    assert "| recuento de acciones de más de seis meses | Últimos doce meses: Acciones (M) | — | " \
           "stale_share_count |" in block
    assert "| sin cotización guardada: `valor quote` la guarda | PER (últimos doce meses) | — | " in block


def _fetched(tmp_path_factory, ticker, quote_of=None):
    """A frozen company fetched offline; ``quote_of`` is the company id given a stored quote and a rate."""
    import shutil
    from datetime import UTC, datetime
    from decimal import Decimal

    import pytest
    from golden_support import GOLDEN, golden_cache
    from run_support import PRICE_DATE
    from test_compare_golden import run_cli

    import valor.quote as market
    from valor.fx import parse_ecb
    from valor.store import QuoteRow, Store

    root = tmp_path_factory.mktemp(f"unknowns-{ticker}")
    shutil.copytree(golden_cache(ticker), root / "cache")
    run_cli(root, "fetch", ticker, "--years", "12")
    if quote_of:
        store = Store(root / "valor.sqlite")
        store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
        store.add_quote(QuoteRow(quote_of, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD",
                                 PRICE_DATE.isoformat(), None, {"reason": None}))
        store.close()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: datetime(2026, 10, 22, 10, 0, tzinfo=UTC))
        out = run_cli(root, "report-tables", ticker, "--years", "12")
    return "\n".join(b for n, b in out["tables"].items() if table_base(n) == "unknowns"), None


@pytest.fixture(scope="module")
def apple_without_quote(tmp_path_factory):
    return _fetched(tmp_path_factory, "AAPL")[0]


@pytest.fixture(scope="module")
def micron(tmp_path_factory):
    return _fetched(tmp_path_factory, "MU")[0]


def test_apple_with_a_quote_lists_its_graham_criteria_that_are_only_covered(aapl_world):
    text = "\n".join(b for n, b in aapl_world.run["tables"].items() if table_base(n) == "unknowns")
    assert ("| criterio cubierto, no superado: cumple en los años que hay y el criterio pide más | Graham: "
            "Beneficios positivos en cada uno de los últimos 10 años; Graham: Dividendos pagados sin "
            "interrupción durante 20 años | 2017-2025 | insufficient_history |") in text
    assert "Crecimiento del BPA de al menos un tercio en 10 años" in text  # the unknown one, with the CAGRs
    assert "quote_not_stored" not in text and "falta el precio" not in text  # it has a price


def test_apple_without_a_quote_says_what_depends_on_the_price(apple_without_quote):
    text = apple_without_quote
    assert "| sin cotización guardada: `valor quote` la guarda | Precio | — | quote_not_stored |" in text
    assert f"| {NO_PRICE} | Capitalización; VE ajustado; VE con arrendamientos;" in text
    assert ("PER; VE / EBIT; Precio / valor contable; "
            "Rentabilidad FCF de caja sobre VE ajustado (5 años)") in text
    assert f"| {NO_PRICE} | Graham: PER no superior a 15" in text
    assert "| sin tipo de cambio guardado para esa fecha | Graham: Tamaño" in text  # and no rate either


def test_micron_lists_the_year_left_out_of_its_deviation_and_the_rule_judgements(micron):
    assert ("| un año no significativo queda fuera de la media | ROIC medio (5 años); ROIC medio (periodo "
            "completo); ROIC (desviación típica); ROIC (mínimo); ROIC (máximo) | 2023 | left_out |") in micron
    assert ("| un extremo del crecimiento compuesto no es positivo: no significativo | BPA diluido, CAGR "
            "5 años | 2023 | cagr_end_not_positive |") in micron
    assert "| los arrendamientos van dentro de la deuda de la empresa | ROIC con arrendamientos;" in micron
    assert "| denominador nulo o negativo: no significativa | Tasa impositiva;" in micron


def test_the_columns_of_words_are_not_right_aligned(micron):
    assert "\n|---|---|---|---|\n" in micron


def test_the_judgement_of_an_official_share_count_is_explained():
    analysis = {"series": {}, "averages": {},
                "market": {"shares": cell("5", notes=["official_share_count"]),
                           "ratios": {"per": cell("12", notes=["split_check_by_official_count"])}}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert ("| acciones del recuento registrado por la skill, leído en un informe publicado por la empresa "
            "| Acciones | — | official_share_count |") in block
    assert ("| PER con la comprobación de partición hecha por el recuento oficial (valor share-count) "
            "| PER | — | split_check_by_official_count |") in block


def test_the_list_of_unknowns_reads_a_market_that_carries_the_simple_yields():
    """From Task 1 the engine writes two more yield keys; ``report-tables`` died on them as ``internal``."""
    yields = {"fcf_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_conservative_last5": cell(reason="insufficient_history:eps_cagr10")}
    (block,) = unknowns_tables({"market": {"yields": yields}}, {"lines": []}).values()
    assert "| Rentabilidad FCF de caja sobre VE ajustado (5 años) |" in block
    assert "simple" not in block  # a simple yield with no value is never part of the note


def test_a_simple_yield_the_market_table_draws_is_listed_among_the_unknowns():
    yields = {"fcf_yield_adjusted_last5": cell(reason="insufficient_history:eps_cagr10"),
              "fcf_simple_yield_adjusted_last5": cell("0.05", notes=["leases_inside_debt"])}
    (block,) = unknowns_tables({"market": {"yields": yields}}, {"lines": []}).values()
    assert "| Rentabilidad FCF simple sobre VE ajustado (5 años) |" in block


def test_the_paid_interest_cover_gap_the_solidity_table_draws_is_listed_among_the_unknowns():
    from test_report import metrics_stub

    stub = metrics_stub()
    gap = "missing_input:interest_expense_debt@2023(note_only)"
    stub["series"]["solidity"]["interest_cover"]["2023"] = cell(reason=gap)
    stub["series"]["solidity"]["interest_cover_paid"] = {
        "2023": cell(reason="missing_input:interest_paid@2023(note_only)")}
    blocks = unknowns_tables(stub | {"market": {"yields": {}}}, {"lines": []})
    assert any("Cobertura de intereses (sobre intereses pagados)" in block for block in blocks.values())


def test_the_footer_names_the_sections_that_hold_the_analysts_own_unknowns():
    """The table sits in section 10 of a version-1 note and in the annex of a version-2 one: the footer
    says where the rest goes (10 and 11), not «below»."""
    accounts = {"lines": [{"label": "Fondo de comercio", "values": {"2019": cell(reason="no_mapping")}}]}
    (block,) = unknowns_tables({"series": {}, "averages": {}}, accounts).values()
    assert ("Lo que el motor no sabe o decidió por regla; lo que el análisis no sabe y lo que el "
            "interrogatorio rebajó van en las secciones 10 y 11 de la nota") in block
    assert "debajo" not in block
