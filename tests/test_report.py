import io
import json
import re
import shutil
from contextlib import redirect_stdout
from decimal import Decimal

import pytest
from golden_support import golden_cache

from valor.cli import main
from valor.report import (
    ASC606_NOTE,
    METRIC_GROUPS,
    accounts_tables,
    cell_years,
    crosses_asc606,
    market_table,
    metrics_tables,
    restatements_table,
    spanish,
    stability_table,
    summary_figures,
)

D = Decimal


def cell(value, mark="✓", reason=None):
    out = {"value": None if value is None else D(str(value)), "mark": mark if value is not None else "—"}
    if reason:
        out["reason"] = reason
    return out


@pytest.mark.parametrize("value, places, text", [
    ("1234567.891", 1, "1.234.567,9"),   # decimal comma, dot for thousands
    ("0.25", 1, "0,3"),                  # a tie goes up
    ("7.25", 1, "7,3"),
    ("-0.04", 1, "0,0"),                 # no negative zero
    ("-1234.5", 0, "-1.235"),            # a tie goes away from zero
    ("0", 2, "0,00"),
    ("999.995", 2, "1.000,00"),
])
def test_spanish_number_format(value, places, text):
    assert spanish(D(value), places) == text


def analysis_stub(last=2023):
    y = str(last)
    return {
        "currency": "USD", "fiscal_years": [last], "latest_balance": {"fiscal_year": last},
        "averages": {"roce": {"last5": cell("0.1534")}, "roic": {"last5": cell("0.12")}},
        "series": {
            "solidity": {"net_debt_ebit": {y: cell("1.25")}, "interest_cover": {y: cell("12.04")}},
            "growth": {"revenue_cagr10": {y: cell("0.0834")},
                       "eps_diluted_cagr10": {y: cell(None, reason="insufficient_history:eps_cagr10")}}},
        "market": {"yields": {
            "fcf_yield_adjusted_last5": cell("0.0725", "Q"),
            "fcf_yield_conservative_last5": cell(None, reason="insufficient_history:eps_cagr10")}}}


def test_the_summary_table_is_exactly_this_markdown():
    assert summary_figures(analysis_stub()) == "\n".join([
        "<!-- valor-table:summary_figures -->",
        "**Cifras clave (ejercicio 2023)**",
        "",
        "| Cifra | Valor |",
        "|---|---:|",
        "| ROCE medio (5 años) | 15,3 % ✓ |",
        "| ROIC medio (5 años) | 12,0 % ✓ |",
        "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |",
        "| Rentabilidad FCF sobre VE conservador (5 años) | — [1] |",
        "| Deuda financiera neta / EBIT | 1,3x ✓ |",
        "| Cobertura de intereses | 12,0x ✓ |",
        "| Ventas, CAGR 10 años | 8,3 % ✓ |",
        "| BPA diluido, CAGR 10 años | — [1] |",
        "",
        "- [1] insufficient_history:eps_cagr10",
        "<!-- /valor-table:summary_figures -->"])


def test_the_summary_notes_asc_606_when_one_figure_draws_on_years_across_the_adoption():
    analysis = analysis_stub()
    analysis["fiscal_years"] = [2013, 2023]  # a wide horizon alone does not trigger the note
    assert "ASC 606" not in summary_figures(analysis)
    cagr = analysis["series"]["growth"]["revenue_cagr10"]["2023"]
    cagr["inputs"] = ["revenue@2013", "revenue@2023"]
    assert summary_figures(analysis).endswith(
        f"- [1] insufficient_history:eps_cagr10\n{ASC606_LINE}\n<!-- /valor-table:summary_figures -->")
    cagr["inputs"] = ["revenue@2018", "revenue@2023"]
    assert "ASC 606" not in summary_figures(analysis)


ASC606_LINE = ("- ASC 606 (ingresos de contratos con clientes, 2018): los años cruzan esa adopción; "
               "las cifras de ingresos, y las que se calculan con ellas, pueden no ser comparables "
               "entre antes y después")


@pytest.mark.parametrize("years, crosses", [
    ([2017, 2018], True), ([2013, 2023], True), ([2010], False), ([2018, 2019], False),
    ([2019, 2023], False), ([], False)])
def test_a_window_crosses_asc_606_only_if_it_starts_before_2018_and_reaches_it(years, crosses):
    assert crosses_asc606(years) is crosses  # a window that starts in 2018 is all on the new basis


def test_the_note_is_the_fixed_line_the_tables_print():
    assert "- " + ASC606_NOTE == ASC606_LINE


def test_the_years_of_a_figure_come_from_its_window_and_its_inputs():
    assert cell_years(cell("1")) == set()  # the price, the market cap: no year in the trace
    assert cell_years(cell("1") | {"inputs": ["revenue@2013", "price", "revenue@2023"]}) == {2013, 2023}
    assert cell_years(cell("1") | {"detail": {"years_used": [2019, 2020]}}) == {2019, 2020}
    assert cell_years(cell(None) | {"inputs": ["revenue@2013"]}) == set()  # no figure, no years
    assert cell_years(None) == set()


def accounts_stub():
    def line(item, label, statement, unit, values):
        return {"line_item": item, "label": label, "statement": statement, "unit": unit,
                "values": {str(y): v for y, v in values.items()}}

    return {"company": "Synth", "currency": "USD", "fiscal_years": [2022, 2023], "lines": [
        line("revenue", "Revenue", "is", "currency",
             {2022: cell(1_000_000_000), 2023: cell(1_234_500_000)}),
        line("eps_diluted", "Diluted EPS", "is", "per_share",
             {2022: cell("2.5"), 2023: cell(None, reason="not_tagged")}),
        line("cash", "Cash", "bs", "currency", {2022: cell(50_000_000, "✓!"), 2023: cell(60_000_000)}),
        line("st_debt", "Short-term debt", "bs", "currency",
             {2022: cell(None, reason="not_tagged"), 2023: cell(None, reason="not_tagged")}),
        line("cfo", "Cash from operations", "cf", "currency",
             {2022: cell(-30_000_000), 2023: cell(40_000_000)})]}


def test_an_accounts_table_has_the_marks_and_a_footnote_for_each_gap():
    tables = accounts_tables(accounts_stub())
    assert list(tables) == ["accounts_is", "accounts_bs", "accounts_cf"]
    assert tables["accounts_is"] == "\n".join([
        "<!-- valor-table:accounts_is -->",
        "**Cuenta de resultados (millones de USD, salvo por acción)**",
        "",
        "| Línea | 2022 | 2023 |",
        "|---|---:|---:|",
        "| Revenue | 1.000,0 ✓ | 1.234,5 ✓ |",
        "| Diluted EPS | 2,50 ✓ | — [1] |",
        "",
        "- [1] not_tagged",
        "<!-- /valor-table:accounts_is -->"])
    assert "| Cash | 50,0 ✓! | 60,0 ✓ |" in tables["accounts_bs"]
    assert "Short-term debt" not in tables["accounts_bs"]  # no figure in any year: named below
    assert tables["accounts_bs"].endswith(
        "- Sin dato en ningún año: st_debt\n<!-- /valor-table:accounts_bs -->")
    assert "| Cash from operations | -30,0 ✓ | 40,0 ✓ |" in tables["accounts_cf"]
    assert "ASC 606" not in tables["accounts_is"]  # 2022-2023 starts after the adoption


def test_the_income_statement_of_a_window_that_crosses_2018_says_so_the_other_tables_do_not():
    stub = accounts_stub()
    stub["fiscal_years"] = [2017, 2018, 2019]
    tables = accounts_tables(stub)
    assert tables["accounts_is"].endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:accounts_is -->")
    assert "ASC 606" not in tables["accounts_bs"] and "ASC 606" not in tables["accounts_cf"]
    stub["fiscal_years"] = [2018, 2019]
    assert "ASC 606" not in accounts_tables(stub)["accounts_is"]


def restated_accounts_stub():
    stub = accounts_stub()
    revenue, eps = stub["lines"][0]["values"]["2022"], stub["lines"][1]["values"]["2022"]
    revenue.update(mark="✓R", flags=["restated"], detail={
        "original_value": "980000000", "original_document": "A2022", "restated_in": "A2023"})
    eps.update(mark="✓R", flags=["restated"], detail={
        "original_value": "2.4", "original_document": "A2022", "restated_in": "A2023"})
    return stub


def test_the_restatements_table_gives_the_original_value_and_the_report_that_corrected_it():
    assert restatements_table(restated_accounts_stub()) == "\n".join([
        "<!-- valor-table:restatements -->",
        "**Cifras reexpresadas (millones de USD, salvo por acción)**",
        "",
        "| Línea | Año | Original | Vigente | Informe original | Reexpresado en |",
        "|---|---:|---:|---:|---|---|",
        "| Revenue | 2022 | 980,0 | 1.000,0 ✓R | A2022 | A2023 |",
        "| Diluted EPS | 2022 | 2,40 | 2,50 ✓R | A2022 | A2023 |",
        "",
        "- Original: el valor del primer informe en que aparece; vigente: el del informe más "
        "reciente, con su marca",
        "<!-- /valor-table:restatements -->"])
    assert restatements_table(accounts_stub()) is None  # no restated figure: no table


def test_a_restated_figure_with_no_original_on_record_still_has_its_row():
    stub = restated_accounts_stub()
    del stub["lines"][0]["values"]["2022"]["detail"]
    assert "| Revenue | 2022 | — | 1.000,0 ✓R | — | — |" in restatements_table(stub)


def test_the_accounts_tables_show_the_r_mark_beside_the_restated_figure():
    assert "| Revenue | 1.000,0 ✓R | 1.234,5 ✓ |" in accounts_tables(
        restated_accounts_stub())["accounts_is"]


def metrics_stub():
    sample = {"millions": 2_500_000, "pct": "0.5", "times": "2.5", "plain": "1.5"}
    series = {group: {key: {"2023": cell(sample[kind])} for key, _, kind in rows}
              for _, group, rows in METRIC_GROUPS.values()}
    return {"currency": "USD", "fiscal_years": [2023], "series": series}


def test_the_metric_tables_format_each_row_by_its_kind():
    tables = metrics_tables(metrics_stub())
    assert list(tables) == ["metrics_returns", "metrics_cash", "metrics_solidity",
                            "metrics_growth", "metrics_per_share"]
    assert "| ROE | 50,0 % ✓ |" in tables["metrics_returns"]
    assert "| Capex | 2,5 ✓ |" in tables["metrics_cash"]
    assert "| Ratio corriente | 2,5x ✓ |" in tables["metrics_solidity"]
    assert "| BPA diluido | 1,50 ✓ |" in tables["metrics_per_share"]
    assert tables["metrics_returns"].startswith(
        "<!-- valor-table:metrics_returns -->\n**Rentabilidad (millones de USD, salvo ratios y por "
        "acción)**\n\n| Métrica | 2023 |\n|---|---:|\n")


def test_the_metric_tables_of_a_window_that_crosses_2018_carry_the_note():
    stub = metrics_stub()
    assert all("ASC 606" not in text for text in metrics_tables(stub).values())
    stub["fiscal_years"] = [2017, 2018]
    assert all(text.endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:{name} -->")
               for name, text in metrics_tables(stub).items())


def stability_stub():
    def row(stdev, low, high):
        return {"stdev": cell(stdev), "min": cell(low), "max": cell(high)}

    return {"revenue_growth": row("0.0517", "-0.02", "0.18"),
            "ebit_margin": row("0.0123", "0.2", "0.25"),
            "roic": {"stdev": cell(None, reason="insufficient_history:needs_3_values"),
                     "min": cell(None, reason="insufficient_history:needs_3_values"),
                     "max": cell(None, reason="insufficient_history:needs_3_values")}}


def test_the_stability_table_says_the_deviation_is_the_sample_one():
    analysis = {**analysis_stub(), "stability": stability_stub()}
    assert stability_table(analysis) == "\n".join([
        "<!-- valor-table:metrics_stability -->",
        "**Estabilidad (sobre los años que se muestran)**",
        "",
        "| Métrica | Desviación típica | Mínimo | Máximo |",
        "|---|---:|---:|---:|",
        "| Crecimiento de ventas | 5,2 % ✓ | -2,0 % ✓ | 18,0 % ✓ |",
        "| Margen EBIT | 1,2 % ✓ | 20,0 % ✓ | 25,0 % ✓ |",
        "| ROIC | — [1] | — [1] | — [1] |",
        "",
        "- [1] insufficient_history:needs_3_values",
        "- Desviación típica muestral (n − 1), no poblacional: de 3 a 10 ejercicios son una "
        "muestra de la historia de la empresa",
        "<!-- /valor-table:metrics_stability -->"])


def test_the_stability_table_carries_the_asc_606_note_when_its_window_crosses_2018():
    window = {"inputs": ["ebit_margin@2016", "ebit_margin@2023"]}
    analysis = {**analysis_stub(), "stability": stability_stub()}
    for row in analysis["stability"].values():
        for part in row.values():
            part.update(window)
    assert ASC606_LINE in stability_table(analysis)
    assert ASC606_LINE not in stability_table({**analysis_stub(), "stability": stability_stub()})


def test_the_market_table_names_the_year_of_each_ratio():
    analysis = analysis_stub()
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"),
        "ev": {"adjusted": cell(1_050_000_000, "Q")},
        "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"),
                   "price_book": cell(None, reason="missing_input:equity_attrib")},
        "yields": {"fcf_yield_adjusted_last5": cell("0.0725", "Q")}}
    text = market_table(analysis)
    assert "| Precio | 10,00 Q |" in text and "| VE ajustado (M) | 1.050,0 Q |" in text
    assert "| PER (BPA 2023) | 12,5x Q |" in text
    assert "| Precio / valor contable (2023) | — [1] |" in text
    assert "| Rentabilidad FCF sobre VE ajustado (5 años) | 7,3 % Q |" in text
    assert "ASC 606" not in text  # the price and the market cap have no year in their trace


def test_the_market_table_notes_asc_606_when_a_yield_window_spans_the_adoption():
    analysis = analysis_stub()
    window = {"years_used": [2017, 2018, 2019, 2020, 2021]}
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
        "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"), "price_book": cell("1.2", "Q")},
        "yields": {"fcf_yield_adjusted_last5": cell("0.0725", "Q") | {"detail": window}}}
    assert market_table(analysis).endswith(f"\n\n{ASC606_LINE}\n<!-- /valor-table:market -->")
    window["years_used"] = [2019, 2020, 2021, 2022, 2023]
    assert "ASC 606" not in market_table(analysis)


# ---- the shapes the real engine gives (the stubs above are the plan's hand-written ones) -----------


def test_a_line_omitted_for_a_reason_other_than_not_tagged_names_the_reason():
    stub = accounts_stub()
    stub["lines"].append({"line_item": "marketable_noncurrent", "label": "Marketable securities",
                          "statement": "bs", "unit": "currency", "values": {
                              "2022": cell(None, reason="ambiguous_concept:us-gaap:MarketableSecurities"),
                              "2023": cell(None, reason="ambiguous_concept:us-gaap:MarketableSecurities")}})
    stub["lines"].append({"line_item": "pension", "label": "Pension", "statement": "bs",
                          "unit": "currency", "values": {"2022": cell(None, reason="not_tagged")}})
    assert tables_bs_tail(stub) == (
        "- Sin dato en ningún año: st_debt, marketable_noncurrent "
        "(ambiguous_concept:us-gaap:MarketableSecurities), pension")


def tables_bs_tail(stub):
    lines = accounts_tables(stub)["accounts_bs"].splitlines()
    return lines[-2]


@pytest.mark.parametrize("reason, gloss", [
    ("denominator<=0:adjusted_ev", True), ("denominator<=0:ev_with_leases", True),
    ("denominator<=0:conservative_ev", True),
    ("input_not_meaningful:adjusted_ev@2023(denominator<=0:adjusted_ev)", True),
    ("denominator<=0:eps_diluted", False), ("denominator<=0:level", False)])
def test_a_footnote_for_an_enterprise_value_at_or_below_zero_says_ev_le_0(reason, gloss):
    analysis = analysis_stub()
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
        "ratios": {"per": cell("12.5", "Q"), "price_book": cell("1.2", "Q"),
                   "ev_ebit": cell(None, reason=reason) | {"status": "not_meaningful"}},
        "yields": {}}
    footnote = [line for line in market_table(analysis).splitlines() if line.startswith("- [1]")]
    assert footnote == [f"- [1] {reason} (EV <= 0)" if gloss else f"- [1] {reason}"]


GOLDEN_YEARS = 12


def real_world(ticker, tmp_path_factory):
    """`valor accounts` and `valor metrics` on the frozen cache of a real filer, as the command
    prints them: JSON, so the figures are strings and the cells are exactly what the engine says."""
    data = tmp_path_factory.mktemp(ticker)
    shutil.copytree(golden_cache(ticker), data / "cache")
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}

    def run(*argv):
        out = io.StringIO()
        with redirect_stdout(out):
            assert main([*argv, ticker, "--years", str(GOLDEN_YEARS)], env=env) == 0
        return json.loads(out.getvalue())

    run("fetch")
    return run("accounts"), run("metrics")


@pytest.fixture(scope="module", params=["AAPL", "KO"])
def real(request, tmp_path_factory):
    return real_world(request.param, tmp_path_factory)


@pytest.fixture(scope="module")
def ko(tmp_path_factory):
    return real_world("KO", tmp_path_factory)


def every_table(accounts, analysis):
    return {**accounts_tables(accounts), **metrics_tables(analysis),
            "summary_figures": summary_figures(analysis), "metrics_stability": stability_table(analysis),
            "market": market_table(analysis), "restatements": restatements_table(accounts)}


def test_every_table_of_a_real_filer_has_its_anchors_and_a_footnote_for_every_gap(real):
    accounts, analysis = real
    for name, text in every_table(accounts, analysis).items():
        assert text is not None, name
        lines = text.splitlines()
        assert lines[0] == f"<!-- valor-table:{name} -->" and lines[-1] == f"<!-- /valor-table:{name} -->"
        rows = [line for line in lines if line.startswith("| ") and line != lines[3]]
        cited = {int(n) for row in rows for n in re.findall(r"— \[(\d+)\]", row)}
        defined = {int(m.group(1)) for line in lines if (m := re.match(r"- \[(\d+)\] \S", line))}
        assert cited == defined, name  # no gap without its reason, no reason without a gap
        assert "| |" not in text and "|  |" not in text, name  # never a blank cell


def test_a_real_gap_keeps_the_engine_reason_to_the_letter(ko):
    accounts, analysis = ko  # the ambiguous marketable securities are KO's
    reason = "ambiguous_concept:us-gaap:MarketableSecurities"
    solidity = metrics_tables(analysis)["metrics_solidity"]
    liquid = next(line for line in solidity.splitlines() if line.startswith("| Liquidez"))
    assert liquid.count("— [") == 5  # 2021 to 2025
    assert f"missing_input:marketable_current@2021({reason})" in solidity
    balance = accounts_tables(accounts)["accounts_bs"]
    assert f"marketable_noncurrent ({reason})" in balance  # a whole line of gaps is still said


def test_a_real_filer_has_a_restatements_table_with_originals(real):
    accounts, _ = real
    text = restatements_table(accounts)
    assert re.search(r"\| \d{4} \| [\d.]+,\d \| [\d.]+,\d ✓R \| \d{10}-\d\d-\d{6} \|", text)


def test_the_real_market_block_without_a_quote_is_gaps_with_the_reason_not_zeros(real):
    _, analysis = real
    text = market_table(analysis)
    assert "| Precio | — [1] |" in text and "- [1] quote_not_stored" in text
    assert "0,0" not in text and "| 0,00" not in text
