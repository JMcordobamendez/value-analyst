"""``valor report-tables`` on the two frozen real companies (Apple, Coca-Cola), offline.

The expected figures are the literals of the frozen filings (checked in the cache bodies) and the
ECB file read with the csv module, never the table the engine prints."""

import re
import shutil
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import M, golden_cache
from golden_tables import APPLE_FY2025, KO_FY2025
from summary_support import with_marks
from test_compare_golden import APPLE, COCA_COLA, ECB, PRICE_DATE, average, run_cli

import valor.quote as market
from valor.fx import parse_ecb
from valor.report import BLOCK_BUDGET, RUN_ORDER, block_lines, spanish, table_base
from valor.store import QuoteRow, Store

D = Decimal
WALMART = "sec:0000104169"


@pytest.fixture(scope="module")
def report(tmp_path_factory):
    tmp_path = tmp_path_factory.mktemp("report")
    shutil.copytree(golden_cache("AAPL"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "AAPL", "--years", "12")
    shutil.rmtree(tmp_path / "cache")
    shutil.copytree(golden_cache("KO"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "KO", "--years", "12")
    shutil.rmtree(tmp_path / "cache")
    shutil.copytree(golden_cache("WMT"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "WMT", "--years", "12")
    store = Store(tmp_path / "valor.sqlite")
    store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
    for company_id, price in ((APPLE, "250"), (COCA_COLA, "70"), (WALMART, "100")):
        store.add_quote(QuoteRow(company_id, "2026-10-22T09:00:00", "agreed", D(price), "USD",
                                 PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    def no_network(*args, **kwargs):
        raise AssertionError("valor report-tables touched the network")

    patch = pytest.MonkeyPatch()
    patch.setattr(market, "now", lambda: datetime(2026, 10, 22, 10, 0, tzinfo=UTC))
    patch.setattr(socket, "socket", no_network)
    patch.setattr(socket, "create_connection", no_network)
    try:
        out = {name: run_cli(tmp_path, "report-tables", name, "--peers", peer, name, "NOPE",
                             "--years", "12")
               for name, peer in (("AAPL", "KO"), ("KO", "AAPL"))}
        out["WMT"] = run_cli(tmp_path, "report-tables", "WMT", "--years", "12")
        graham = run_cli(tmp_path, "graham", "AAPL")
        metrics = run_cli(tmp_path, "metrics", "AAPL", "--years", "12")
        again = run_cli(tmp_path, "report-tables", "AAPL", "--peers", "KO", "AAPL", "NOPE",
                        "--years", "12")
        # a hand price nothing was compared with: the same company, a quote of another kind
        run_cli(tmp_path, "quote", "KO", "--price", "70", "--date", "2026-10-20", "--currency",
                "USD", "--source", "Google Finance")
        by_hand = run_cli(tmp_path, "report-tables", "KO", "--years", "12")
    finally:
        patch.undo()
    return out, again, graham, metrics, by_hand


def test_every_table_comes_in_report_order_and_twice_the_same_bytes(report):
    out, again = report[:2]
    assert out["AAPL"] == again
    for answer in (out[name] for name in ("AAPL", "KO")):
        assert sorted(answer["order"], key=lambda n: RUN_ORDER.index(table_base(n))) == answer["order"]
        assert answer["markdown"] == "\n\n".join(answer["tables"][n] for n in answer["order"])
        after = answer["order"][answer["order"].index("graham") + 1:]
        # the last table of the report, maybe in parts; then what the engine does not know, and the sources
        assert after and {"compare"} <= {table_base(n) for n in after} <= {
            "compare", "fcf_bridge", "unknowns", "sources"}
        assert "latest_note" not in answer


def test_apple_quarter_is_the_third_fiscal_quarter_with_the_year_to_date_too(report):
    answer = report[0]["AAPL"]
    bases = list(dict.fromkeys(table_base(n) for n in answer["order"]))  # compare comes in parts
    assert bases[-10:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                           "latest_market", "graham", "compare", "fcf_bridge", "unknowns",
                           "sources"]
    quarter = answer["tables"]["latest_quarter"]
    assert quarter.splitlines()[1] == (
        "**Trimestre 2026-03-29..2026-06-27 frente a 2025-03-30..2025-06-28 (informe 10-Q Q3, "
        "presentado 2026-07-31; cifras intermedias no auditadas)**")
    # 109.417 M against 94.036 M of revenue, 54.770 M of gross profit: from the frozen 10-Q
    change = (D(109_417) - D(94_036)) / D(94_036) * 100
    margin = D(54_770) / D(109_417) * 100
    assert f"| Ventas | 109.417,0 ✓ | 94.036,0 ✓ | {spanish(change, 1)} % ✓ |" in quarter
    assert f"| Margen bruto | {spanish(margin, 1)} % ✓ |" in quarter
    assert "| EBIT | 35.695,0 ✓ | 28.202,0 ✓ |" in quarter


def footnotes(table, row_start):
    """The text of each footnote the row of a table points to."""
    lines = table.splitlines()
    row = next(x for x in lines if x.startswith(row_start))
    said = {m[1]: m[2] for x in lines if (m := re.fullmatch(r"- \[(\d+)\] (.*)", x))}
    return [said[n] for n in re.findall(r"\[(\d+)\]", row)]


def test_apple_cash_from_operations_of_the_quarter_says_it_is_nine_months_less_six(report):
    answer = report[0]["AAPL"]["tables"]
    quarter, ytd = answer["latest_quarter"], answer["latest_ytd"]
    assert "| Caja operativa | 34.369,0 ✓ [1] | 27.867,0 ✓ [1] |" in quarter
    assert "- [1] calculada: 9M − 6M" in quarter
    assert footnotes(quarter, "| Ventas |") == []  # printed in the 10-Q: nothing to say
    assert "| Caja operativa | 116.996,0 ✓ |" in ytd  # the year to date is printed too


def test_coca_cola_total_liabilities_and_short_term_debt_say_they_are_computed(report):
    tables = report[0]["KO"]["tables"]
    balance = tables["accounts_bs_1"] + tables["accounts_bs_2"]  # too tall for one page: two parts
    assert set(footnotes(balance, "| Total pasivo |")) == {"calculada por identidad contable"}
    assert set(footnotes(balance, "| Total activo |")) == set()
    debt = footnotes(balance, "| Deuda financiera a corto plazo |")
    assert debt and set(debt) == {"calculada como suma de filas del balance"}


def test_coca_cola_first_quarter_has_no_separate_year_to_date_and_a_zero_denominator_is_a_gap(report):
    answer = report[0]["KO"]
    assert "latest_ytd" not in answer["order"]
    quarter = answer["tables"]["latest_quarter"]
    assert quarter.splitlines()[1].startswith(
        "**Trimestre 2026-01-01..2026-04-03 frente a 2025-01-01..2025-03-28 (informe 10-Q Q1, "
        "presentado 2026-04-30")
    # the cash from operations of the first quarter of 2025 was -5.202 M: no change against it
    assert "| Caja operativa | 2.021,0 ✓ | -5.202,0 ✓ | — [1] |" in quarter
    assert ("- [1] no significativa: «Flujo de caja de explotación del periodo anterior» es cero o "
            "negativo") in quarter
    assert "| Ventas | 12.472,0 ✓ |" in quarter


@pytest.mark.parametrize("name", ["AAPL", "KO"])
def test_graham_has_nine_years_of_history_so_two_criteria_are_covered_not_passed(report, name):
    text = report[0][name]["tables"]["graham"]
    assert ("| Beneficios positivos en cada uno de los últimos 10 años | Cumple (cubierto) | — "
            "| hay 9 de los 10 años que se piden | 2017-2025 (9) |") in text
    assert ("| Dividendos pagados sin interrupción durante 20 años | Cumple (cubierto) | — "
            "| hay 9 de los 20 años que se piden | 2017-2025 (9) |") in text
    assert ("| Crecimiento del BPA de al menos un tercio en 10 años (medias de 3 años) "
            "| Desconocido | — | hay 9 de los 12 años que se piden | 2017-2025 (9) |") in text
    assert "| Tamaño: ventas de al menos 2000 millones de euros | Cumple | Ventas (M EUR) " in text
    assert " | — | 2025 (1) |" in text
    assert "- Superados 1 de 7; cubiertos 2; no superados 3; desconocidos 1" in text


def test_the_comparison_converts_each_company_at_the_average_of_its_own_year(report):
    apple = "\n".join(parts_of(report[0]["AAPL"], "compare"))  # in parts: the figures are in any
    one = average(date(2024, 9, 29), date(2025, 9, 27))
    two = average(date(2025, 1, 1), date(2025, 12, 31))
    assert (f"| Ventas | {spanish(D(416_161_000_000) / one / 1_000_000, 1)} Q "
            f"| {spanish(D(47_941_000_000) / two / 1_000_000, 1)} Q |") in apple
    assert "| Cifra | Apple Inc. (2025-09-27; 9 años) | COCA COLA CO (2025-12-31; 9 años) |" in apple
    # Coca-Cola's marketable securities are ambiguous: its net debt is a gap with that reason
    assert "| Deuda financiera neta |" in apple and "— [" in apple
    assert ("falta «Valores negociables, corrientes» de 2025: el concepto del informe puede ser esta "
            "línea, otra línea parecida o un total que las suma") in apple
    assert "- No cubierta: NOPE (no se ha descargado todavía: `valor fetch NOPE`)" in apple
    assert "- No cubierta: KO (ya está en la comparación)" in "\n".join(parts_of(report[0]["KO"], "compare"))


def test_graham_shows_the_figures_of_the_engine_in_spanish_format_with_their_marks(report):
    _, _, graham, _, _ = report
    text = report[0]["AAPL"]["tables"]["graham"]
    criteria = {c["id"]: c for c in graham["criteria"]}
    revenue = criteria["size"]["figures"]["revenue_eur"]
    rate = average(date(2024, 9, 29), date(2025, 9, 27))
    assert D(revenue["value"]) / 1_000_000 == D(416_161_000_000) / rate / 1_000_000
    assert f"Ventas (M EUR) {spanish(D(revenue['value']) / 1_000_000, 1)} {revenue['mark']} |" in text
    ratio = criteria["liquidity"]["figures"]["current_ratio"]
    assert f"Ratio corriente {spanish(D(ratio['value']), 1)}x {ratio['mark']};" in text
    per3 = criteria["per"]["figures"]["per3"]
    assert f"PER sobre el BPA medio de 3 años {spanish(D(per3['value']), 1)}x {per3['mark']} |" in text
    product = criteria["price_book"]["why"].removeprefix("per_x_pb=")
    assert f"| PER por precio / valor contable: {spanish(D(product), 1)} |" in text
    assert product not in text  # the raw decimal does not leak
    assert "- Precio: cotización del 2026-10-20" in text  # an agreed quote has no further note


def test_a_hand_price_that_nothing_confirmed_is_said_under_the_graham_table(report):
    text = report[4]["tables"]["graham"]
    # the run is of 2026-10-22: the session of the 21st came after the price
    assert ("- Precio: cotización del 2026-10-20 (de hace 2 días; ha habido sesiones después); precio dado a "
            "mano; sin contrastar con otra fuente; fuente indicada al darlo: Google Finance") in text
    assert "precio dado a mano" in report[4]["tables"]["market"]


def test_the_price_ratios_are_those_of_valor_metrics(report):
    _, _, _, metrics, _ = report
    market_table = "\n".join(t for n, t in report[0]["AAPL"]["tables"].items() if table_base(n) == "market")
    price, per = metrics["market"]["price"], metrics["market"]["ratios"]["per"]
    assert (D(price["value"]), price["mark"]) == (D(250), "Q")
    assert f"| Precio | {spanish(D(price['value']), 2)} {price['mark']} |" in market_table
    assert f"| PER (BPA 2025) | {spanish(D(per['value']), 1)}x {per['mark']} |" in market_table


@pytest.mark.parametrize("name", ["AAPL", "KO"])
def test_the_financial_debt_metric_says_it_uses_a_sum_of_rows_in_every_year(report, name):
    solidity = report[0][name]["tables"]["metrics_solidity"]
    debt = footnotes(solidity, "| Deuda financiera |")
    assert len(debt) == 9 and set(debt) == {
        "usa una cifra calculada como suma de filas del balance"}


def number(text):
    """A figure printed in Spanish format, read back."""
    return D(text.replace(".", "").replace(",", "."))


def test_apple_ltm_ratios_are_the_hand_calculation_on_the_interim_balance_sheet(report):
    tables = report[0]["AAPL"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(250) * D(14_594_180_000)  # the price against the share count of the 10-Q cover
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    # profit of the last twelve months: FY2025 + nine months - the same nine months a year ago
    profit = (D(APPLE_FY2025["net_profit_attrib"][2025]) + 101_464 - 84_544) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    # the yield is the free cash flow of the last twelve months (136.683 M) over the EV that counts
    # the leases, which the same table prints
    leases_ev = re.search(r"\| VE con arrendamientos, balance intermedio \(M\) \| ([\d.,]+) QJ", market)
    ev = number(leases_ev[1]) * M
    assert ev > cap
    assert (f"| Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses) | "
            f"{spanish(D(136_683) * M / ev * 100, 1)} % QJ") in market
    assert "- Balance del 2026-06-27 (desfase de" in market
    assert "- Acciones: recuento de la portada del 2026-07-17" in market  # the date of the 10-Q cover
    assert balance.splitlines()[1] == (
        "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**")
    assert "| Activo total | 383.266,0 ✓ |" in balance  # printed in the 10-Q
    # debt 1.997 + 11.007 + 71.340 and liquidity 39.544 + 22.855 from the frozen 10-Q, so the EV is
    # the capitalization plus 84.344 M less 62.399 M, none of it read from the engine
    assert "| Deuda financiera | 84.344,0 ✓" in balance and "| Liquidez | 62.399,0 ✓" in balance
    assert f"| VE ajustado, balance intermedio (M) | {spanish(cap / M + 84_344 - 62_399, 1)} QJ" in market


def test_walmart_ltm_ratios_count_minorities_redeemable_equity_and_leases_in_the_interim_ev(report):
    tables = report[0]["WMT"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    # debt 10.479 + 3.470 + 36.462, cash 11.529 and no liquid investments (said to be taken as 0),
    # minorities 6.268 and redeemable equity 293, finance leases 880 + 5.952 (frozen 10-Q)
    assert "| Deuda financiera | 50.411,0 ✓ [1] |" in balance
    assert "| Liquidez | 11.529,0 ✓ [2] |" in balance
    cap = D(100) * D(7_933_746_000)  # the price against the share count of the 10-Q cover
    ev = cap / M + 50_411 + 6_268 + 293 - 11_529
    assert f"| VE ajustado, balance intermedio (M) | {spanish(ev, 1)} Q [1] [2] |" in market
    leases_ev = ev + 880 + 5_952
    assert f"| VE con arrendamientos, balance intermedio (M) | {spanish(leases_ev, 1)} Q [1] [2] |" in market
    label = "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)"
    assert f"| {label} | {spanish(D(13_509) / leases_ev * 100, 1)} % Q [3] [2] |" in market


def test_coca_cola_ltm_ratios_are_gaps_that_name_the_interim_concept_and_the_balance_too(report):
    tables = report[0]["KO"]["tables"]
    market, balance = tables["latest_market"], tables["latest_balance"]
    cap = D(70) * D(4_302_482_418)
    assert f"| Capitalización (M) | {spanish(cap / M, 1)} Q |" in market
    profit = (D(KO_FY2025["net_profit_attrib"][2025]) + 3_924 - 3_330) * M
    assert f"| PER (últimos doce meses) | {spanish(cap / profit, 1)}x Q |" in market
    reason = ("falta «Valores negociables, corrientes» del balance intermedio: el concepto del informe "
              "puede ser esta línea, otra línea parecida o un total que las suma")
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in market
    assert f"- [1] {reason}" in market and "Balance del" not in market
    assert "- Acciones: recuento de la portada del 2026-04-28" in market
    assert "| Activo total | 104.217,0 ✓ |" in balance
    assert "| Liquidez | — [2] |" in balance and "| Deuda financiera neta | — [2] |" in balance
    assert f"- [2] {reason}" in balance


def test_the_interest_cover_of_every_year_is_in_the_solidity_table_and_the_last_in_the_summary(report):
    tables, metrics = report[0]["AAPL"]["tables"], report[3]
    series = metrics["series"]["solidity"]["interest_cover"]
    row = next(x for x in tables["metrics_solidity"].splitlines()
               if x.startswith("| Cobertura de intereses |"))
    cells = [c.strip() for c in row.strip("|").split("|")[1:]]
    assert len(cells) == len(metrics["fiscal_years"])
    for text, year in zip(cells, metrics["fiscal_years"], strict=True):
        cover = series[str(year)]
        if cover["value"] is None:
            assert text.startswith("— ["), year
        else:
            assert text == f"{spanish(D(cover['value']), 1)}x {cover['mark']}", year
    for name in ("AAPL", "KO"):  # the summary shows the last year's, the same as the table
        shown = report[0][name]["tables"]
        last = next(x for x in shown["metrics_solidity"].splitlines()
                    if x.startswith("| Cobertura de intereses |")).strip("|").split("|")[-1].strip()
        assert with_marks(shown["summary_figures"])["Cobertura de intereses"].startswith(last.split(" [")[0])


def parts_of(answer, base):
    return [answer["tables"][n] for n in answer["order"] if table_base(n) == base]


def test_no_table_of_a_real_report_is_taller_than_a_page_and_the_long_ones_come_in_parts(report):
    for name in ("AAPL", "KO"):
        answer = report[0][name]
        for base in ("accounts_is", "accounts_bs", "accounts_cf", "restatements", "metrics_returns",
                     "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
                     "compare"):
            assert all(block_lines(b) <= BLOCK_BUDGET for b in parts_of(answer, base)), (name, base)
    apple, coca = report[0]["AAPL"], report[0]["KO"]
    assert len(parts_of(apple, "accounts_bs")) == 1  # 29 lines and 3 notes: one page
    first, second = parts_of(coca, "accounts_bs")  # 29 lines and notes that wrap: two
    assert first.count("\n| ") and "| Total activo |" in first and "| Total activo |" not in second
    assert "parte 1 de 2" in first.splitlines()[1] and "parte 2 de 2" in second.splitlines()[1]
    restated = parts_of(coca, "restatements")
    assert len(restated) >= 2  # 59 restated figures (55 before the seven lines of the normalised FCF)
    rows = [x for b in restated for x in b.splitlines() if re.match(r"\| .* \| \d{4} \| ", x)]
    assert len(rows) == 59


def test_every_part_of_a_split_real_table_says_its_own_gaps_and_its_legend(report):
    coca = report[0]["KO"]
    assert all("Original: el valor del primer informe" in b for b in parts_of(coca, "restatements"))
    assert all("Sin dato en ningún año:" in b for b in parts_of(coca, "accounts_bs"))


def test_the_comparison_is_never_taller_than_a_page(report):
    for name in ("AAPL", "KO"):
        parts = parts_of(report[0][name], "compare")
        assert parts and all(block_lines(b) <= BLOCK_BUDGET for b in parts), name


def test_no_line_of_the_tables_of_apple_and_coca_cola_carries_a_raw_engine_code(report):
    from valor.reasons import RAW_CODE

    raw = []
    for answer in report[0].values():  # AAPL, KO (and WMT): the comparison with a peer not covered too
        for name, text in answer["tables"].items():
            for line in text.splitlines():
                if line.startswith("<!--"):
                    continue
                if table_base(name) == "unknowns" and line.startswith("| "):
                    line = line.rsplit("|", 2)[0]  # its last cell, «Código», is the engine code on purpose
                raw += [(name, found[0]) for found in [RAW_CODE.search(line)] if found]
    assert not raw, raw


@pytest.mark.parametrize("name, kept", [("AAPL", 9), ("KO", 9), ("WMT", 10)])
def test_the_ten_year_growth_rows_of_a_real_company_leave_with_a_closing_line(report, name, kept):
    """C3 on the real engine's cells: if the engine stopped writing ``insufficient_history`` into them the
    rows would come back and this would fail."""
    tables = report[0][name]["tables"]
    # the table is one block, or its parts when the footnotes of the normalised FCF row (Plan 9, Task 8:
    # WMT) make it longer than a page; each part closes with the line
    parts = [t for key, t in tables.items() if table_base(key) == "metrics_growth"]
    assert parts, sorted(tables)
    text = "\n".join(parts)
    assert "| Ventas, CAGR 10 años |" not in text and "| BPA diluido, CAGR 10 años |" not in text
    assert "| Ventas, CAGR 5 años |" in text
    assert (f"- Sin datos por historia corta ({kept} ejercicios guardados): "
            "Ventas, CAGR 10 años; BPA diluido, CAGR 10 años") in text
    closing = (f"- Sin datos por historia corta ({kept} ejercicios guardados): "
               "Ventas, CAGR 10 años; BPA diluido, CAGR 10 años")
    assert [closing in part for part in parts] == [True] * len(parts)  # every part closes with it (WMT: 3)


def test_the_bridge_of_every_frozen_company_is_one_table_that_fits_a_page(report):
    for name in ("AAPL", "KO", "WMT"):
        answer = report[0][name]
        assert [n for n in answer["order"] if table_base(n) == "fcf_bridge"] == ["fcf_bridge"], name
        assert block_lines(answer["tables"]["fcf_bridge"]) <= BLOCK_BUDGET, name
        assert block_lines(answer["tables"]["fcf_bridge"]) <= 40, name


def lease_cells(report, name):
    table = report[0][name]["tables"]["fcf_bridge"]
    line = next(x for x in table.splitlines() if x.startswith("| Principal de arrendamientos |"))
    return table, [c.strip() for c in line.split("|")[2:-1]]


SAYS_US_LEASES = ("arrendamientos operativos (US GAAP): su coste ya resta en el beneficio y no hay "
                  "principal que quitar")
FINANCE_WARNING = "principal de arrendamientos financieros"


def test_coca_cola_says_in_every_year_why_its_lease_principal_is_zero(report):
    table, cells = lease_cells(report, "KO")
    assert cells and all(c.startswith("no etiquetado [") for c in cells), cells
    assert f"] {SAYS_US_LEASES}" in table


def test_apple_says_it_only_in_the_years_it_has_no_finance_lease_warning(report):
    table, cells = lease_cells(report, "AAPL")
    head = next(x for x in table.splitlines() if x.startswith("| Término |"))
    years = [c.strip() for c in head.split("|")[2:-1]]
    ref_of = {}
    for line in table.splitlines():
        if line.startswith("- ["):
            ref_of[line.split("]")[0][3:]] = line.split("] ", 1)[1]
    said = {y: (ref_of.get(c.split("[")[1].rstrip("]")) if "[" in c else None)
            for y, c in zip(years, cells, strict=True)}
    with_us = [y for y, t in said.items() if t == SAYS_US_LEASES]
    with_finance = [y for y, t in said.items() if t and t.startswith(FINANCE_WARNING)]
    assert with_us and with_finance, said
    assert all(2017 <= int(y) <= 2019 for y in with_us), said
    assert all(int(y) >= 2020 for y in with_finance), said


@pytest.fixture(scope="module")
def diageo_20f(tmp_path_factory):
    """Diageo's 20-F from the frozen cache, offline: the longest bridge of the frozen companies."""
    tmp_path = tmp_path_factory.mktemp("diageo")
    shutil.copytree(golden_cache("DEO"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "DEO", "--years", "12")
    run_cli(tmp_path, "quote", "DEO", "--price", "100", "--date", "2026-10-20", "--currency", "USD",
            "--source", "Google Finance")
    return run_cli(tmp_path, "report-tables", "DEO", "--years", "12")


def test_the_bridge_of_diageos_20f_is_one_table_of_at_most_forty_lines(diageo_20f):
    assert [n for n in diageo_20f["order"] if table_base(n) == "fcf_bridge"] == ["fcf_bridge"]
    assert block_lines(diageo_20f["tables"]["fcf_bridge"]) <= 40


def test_the_comparison_of_a_real_report_has_the_normalised_rows_and_the_year_of_the_yield(report):
    text = "\n".join(parts_of(report[0]["AAPL"], "compare"))
    assert "| FCF normalizado del año |" in text
    assert "| FCF del año |" not in text
    assert "Rentabilidad FCF sobre VE" not in text and "Rentabilidad FCF antes de arrendamientos" not in text
    adjusted = next(x for x in text.splitlines()
                    if x.startswith("| Rentabilidad FCF normalizado sobre VE ajustado |"))
    assert "(ejercicio 2025)" in adjusted.split("|")[2]  # Apple: the first column
