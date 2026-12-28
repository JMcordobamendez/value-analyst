import io
import json
import re
import shutil
from contextlib import redirect_stdout
from decimal import Decimal

import pytest
from golden_support import golden_cache

from valor import reasons
from valor.cli import main
from valor.metrics import bank, insurer, real_estate
from valor.report import (
    ASC606_NOTE,
    METRIC_GROUPS,
    TABLE_ORDER,
    Notes,
    _yield_label,
    accounts_tables,
    cell_years,
    compare_tables,
    crosses_asc606,
    figure,
    graham_table,
    latest_market_tables,
    latest_tables,
    market_table,
    may_cross_asc606,
    metrics_tables,
    report_tables,
    restatements_tables,
    restrict_years,
    spanish,
    stability_table,
    summary_figures,
    table_base,
    window_label,
)

D = Decimal


def test_a_very_large_figure_is_formatted_not_an_error():
    assert spanish(D(10) ** 30, 0) == "1" + ".000" * 10
    assert spanish(D("1" + "0" * 40 + ".55"), 1) == "10" + ".000" * 13 + ",6"


def cell(value, mark="✓", reason=None):
    out = {"value": None if value is None else D(str(value)), "mark": mark if value is not None else "—"}
    if reason:
        out["reason"] = reason
    return out


@pytest.mark.parametrize("value, places, text", [
    ("1234567.891", 1, "1.234.567,9"),   # decimal comma, dot for thousands
    ("0.25", 1, "0,3"),                  # a tie goes up
    ("7.25", 1, "7,3"),
    ("-0.0", 1, "0,0"),                  # no negative zero
    ("-0.04", 1, "-<0,1"),               # not zero, but it would print as one
    ("0.04", 1, "<0,1"), ("0.004", 2, "<0,01"), ("0.4", 0, "<1"),
    ("0.05", 1, "0,1"),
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


def summary_stub(last=2023):
    """The analysis of the first page: the yield of the last fiscal year over each EV with the range of the
    last five years beside the adjusted one. The yields of the market table stay as ``analysis_stub`` has
    them."""
    stub = analysis_stub(last)
    years = list(range(last - 4, last + 1))
    stub["market"]["yields"] |= {
        "fcf_normalised_yield_adjusted": cell("0.0725", "Q") | {
            "detail": {"fiscal_year": last, "years_used": [last]}},
        "fcf_normalised_yield_adjusted_range_low": cell("0.039", "Q") | {
            "detail": {"fiscal_year": years[0], "years_used": years}},
        "fcf_normalised_yield_adjusted_range_high": cell("0.0725", "Q") | {
            "detail": {"fiscal_year": last, "years_used": years}},
        "fcf_normalised_yield_conservative": cell(None, reason="insufficient_history:eps_cagr10")}
    return stub


def test_the_summary_table_is_exactly_this_markdown():
    assert summary_figures(summary_stub()) == "\n".join([
        "<!-- valor-table:summary_figures -->",
        "**Cifras clave (ejercicio 2023)**",
        "",
        "| Cifra | Valor |",
        "|---|---:|",
        "| ROCE medio (5 años) | 15,3 % |",
        "| ROIC medio (5 años) | 12,0 % |",
        "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | 7,3 % (entre 3,9 % y 7,3 % en "
        "2019-2023) |",
        "| Rentabilidad FCF normalizado sobre VE conservador (2023) | — [1] |",
        "| Deuda financiera neta / EBIT | 1,3x |",
        "| Cobertura de intereses | 12,0x |",
        "| Ventas, CAGR 10 años | 8,3 % |",
        "| BPA diluido, CAGR 10 años | — [1] |",
        "",
        "- [1] la historia guardada es más corta de lo que hace falta",
        "- Calidad de cada cifra (la leyenda explica las marcas): ROCE, ROIC, Deuda neta / EBIT, "
        "Cobertura de intereses, Crecimiento de ventas, ✓; FCF sobre VE ajustado, Q",
        "<!-- /valor-table:summary_figures -->"])


def test_the_summary_shows_the_fallback_with_its_label_and_a_note():
    stub = analysis_stub()
    stub["averages"]["roce"]["last5"] = cell(None, reason="insufficient_history:needs_3_meaningful_years")
    stub["series"]["returns"] = {"roce": {"2023": cell("0.2")}}
    text = summary_figures(stub)
    assert "| ROCE (ejercicio 2023) | 20,0 % [1] |" in text
    assert ("- [1] ROCE medio (5 años) no está disponible (hacen falta al menos 3 años con significado): "
            "se muestra ROCE (ejercicio 2023)") in text


def test_each_yield_label_of_the_summary_names_the_year_of_its_own_figure():
    stub = summary_stub()  # the latest balance sheet is of 2023
    yields = stub["market"]["yields"]
    yields["fcf_normalised_yield_adjusted"] = cell("0.0730", "Q") | {"detail": {"fiscal_year": 2022}}
    yields["fcf_normalised_yield_conservative"] = cell("0.0611", "Q") | {"detail": {"fiscal_year": 2021}}
    text = summary_figures(stub)
    assert "| Rentabilidad FCF normalizado sobre VE ajustado (2022) |" in text
    assert "| Rentabilidad FCF normalizado sobre VE conservador (2021) |" in text


def test_the_two_yields_without_a_price_share_one_note():
    stub = analysis_stub()
    no_price = cell(None, reason="missing_input:price@2023(quote_not_stored)")
    stub["market"]["yields"] = {key: no_price for key in (
        "fcf_normalised_yield_adjusted", "fcf_normalised_total_capex_yield_adjusted",
        "fcf_simple_yield_adjusted_year", "fcf_normalised_yield_conservative",
        "fcf_normalised_total_capex_yield_conservative", "fcf_simple_yield_conservative_year")}
    text = summary_figures(stub)
    assert "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | — [1] |" in text
    assert "| Rentabilidad FCF normalizado sobre VE conservador (2023) | — [1] |" in text
    assert "- [1] falta «Precio» de 2023: sin cotización guardada: falta apuntar el precio\n" in text


def test_the_summary_notes_asc_606_when_one_figure_draws_on_years_across_the_adoption():
    analysis = summary_stub()
    analysis["fiscal_years"] = [2013, 2023]  # a wide horizon alone does not trigger the note
    assert "ASC 606" not in summary_figures(analysis)
    cagr = analysis["series"]["growth"]["revenue_cagr10"]["2023"]
    cagr["inputs"] = ["revenue@2013", "revenue@2023"]
    assert summary_figures(analysis).endswith(
        "- [1] la historia guardada es más corta de lo que hace falta\n"
        "- Calidad de cada cifra (la leyenda explica las marcas): ROCE, ROIC, Deuda neta / EBIT, "
        "Cobertura de intereses, Crecimiento de ventas, ✓; FCF sobre VE ajustado, Q\n"
        f"{ASC606_LINE}\n<!-- /valor-table:summary_figures -->")
    cagr["inputs"] = ["revenue@2019", "revenue@2023"]
    assert "ASC 606" not in summary_figures(analysis)


ASC606_LINE = ("- ASC 606 (ingresos de contratos con clientes; obligatoria desde los ejercicios que empiezan "
               "después del 15 de diciembre de 2017, y el ejercicio en que la adoptó esta empresa no se ha "
               "leído): los años pueden cruzar esa adopción; las cifras de ingresos, y las que se calculan "
               "con ellas, pueden no ser comparables entre antes y después")


@pytest.mark.parametrize("years, crosses", [
    ([2017, 2018], True), ([2013, 2023], True), ([2010], False), ([2018, 2019], True),
    ([2018], True), ([2019, 2023], False), ([2020, 2023], False), ([], False)])
def test_a_window_may_cross_asc_606_if_it_starts_before_2019_and_reaches_2018(years, crosses):
    # without a reading the first year on the new basis is 2018 (calendar fiscal year) or 2019
    assert may_cross_asc606(years) is crosses


@pytest.mark.parametrize("years, first, crosses", [
    ([2017, 2018], 2018, True), ([2018, 2019], 2018, False), ([2018, 2019], 2019, True),
    ([2019, 2020], 2019, False), ([2010, 2018], 2019, False), ([], 2019, False)])
def test_with_a_reading_a_window_crosses_only_if_it_starts_before_the_year_read_and_reaches_it(
        years, first, crosses):
    assert crosses_asc606(years, first) is crosses


def test_the_note_is_the_fixed_line_the_tables_print():
    assert "- " + ASC606_NOTE == ASC606_LINE


def test_the_years_of_a_figure_come_from_its_window_and_its_inputs():
    assert cell_years(cell("1")) == set()  # the price, the market cap: no year in the trace
    assert cell_years(cell("1") | {"inputs": ["revenue@2013", "price", "revenue@2023"]}) == {2013, 2023}
    assert cell_years(cell("1") | {"detail": {"years_used": [2019, 2020]}}) == {2019, 2020}
    assert cell_years(cell(None) | {"inputs": ["revenue@2013"]}) == set()  # no figure, no years
    assert cell_years(None) == set()


def restated_one(accounts):
    """The one table of restatements, or None when nothing was restated."""
    tables = restatements_tables(accounts)
    assert list(tables) in ([], ["restatements"])
    return tables.get("restatements")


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
        "- [1] el informe no trae esta línea",
        "<!-- /valor-table:accounts_is -->"])
    assert "| Cash | 50,0 ✓! | 60,0 ✓ |" in tables["accounts_bs"]
    assert "| Short-term debt" not in tables["accounts_bs"]  # no figure in any year: named below
    assert tables["accounts_bs"].endswith(
        "- Sin dato en ningún año: Short-term debt\n<!-- /valor-table:accounts_bs -->")
    assert "| Cash from operations | -30,0 ✓ | 40,0 ✓ |" in tables["accounts_cf"]
    assert "ASC 606" not in tables["accounts_is"]  # 2022-2023 starts after the adoption


def test_the_income_statement_of_a_window_that_crosses_2018_says_so_the_other_tables_do_not():
    stub = accounts_stub()
    stub["fiscal_years"] = [2017, 2018, 2019]
    tables = accounts_tables(stub)
    assert tables["accounts_is"].endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:accounts_is -->")
    assert "ASC 606" not in tables["accounts_bs"] and "ASC 606" not in tables["accounts_cf"]
    stub["fiscal_years"] = [2018, 2019]
    assert ASC606_LINE in accounts_tables(stub)["accounts_is"]  # 2018 may be the last year on the old basis
    stub["fiscal_years"] = [2019, 2020]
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
    assert restated_one(restated_accounts_stub()) == "\n".join([
        "<!-- valor-table:restatements -->",
        "**Cifras reexpresadas (millones de USD, salvo por acción)**",
        "",
        "| Línea | Año | Original | Vigente | Informe original | Reexpresado en |",
        "|---|---:|---:|---:|---|---|",
        "| Revenue | 2022 | 980,0 ✓ | 1.000,0 ✓R | A2022 | A2023 |",
        "| Diluted EPS | 2022 | 2,40 ✓ | 2,50 ✓R | A2022 | A2023 |",
        "",
        "- Original: el valor del primer informe en que aparece; vigente: el del informe más "
        "reciente, con su marca",
        "<!-- /valor-table:restatements -->"])
    assert restated_one(accounts_stub()) is None  # no restated figure: no table


def test_a_restated_figure_with_no_original_on_record_still_has_its_row():
    stub = restated_accounts_stub()
    del stub["lines"][0]["values"]["2022"]["detail"]
    text = restated_one(stub)
    assert "| Revenue | 2022 | — [1] | 1.000,0 ✓R | — [2] | — [3] |" in text
    assert ("- [1] no se guardó la cifra original\n- [2] no se guardó el documento de la cifra original\n"
            "- [3] no se guardó el informe donde se reexpresó") in text


def test_the_accounts_tables_show_the_r_mark_beside_the_restated_figure():
    assert "| Revenue | 1.000,0 ✓R | 1.234,5 ✓ |" in accounts_tables(
        restated_accounts_stub())["accounts_is"]


def metrics_stub():
    sample = {"millions": 2_500_000, "pct": "0.5", "times": "2.5", "plain": "1.5",
              "net_millions": 2_500_000, "net_times": "2.5", "pct_two": "0.012", "points": "0.044"}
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
    tables = metrics_tables(stub)
    # only the tables with a revenue-based row: solidity and per-share measure no revenue
    assert [name for name, text in tables.items() if "ASC 606" in text] == [
        "metrics_returns", "metrics_cash", "metrics_growth"]
    assert all(tables[name].endswith(f"\n{ASC606_LINE}\n<!-- /valor-table:{name} -->")
               for name in ("metrics_returns", "metrics_cash", "metrics_growth"))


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
        "",
        "- Sin datos por historia corta (1 ejercicio guardado): ROIC",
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
    assert "| Rentabilidad FCF de caja sobre VE ajustado (5 años) | 7,3 % Q |" in text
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
        "- Sin dato en ningún año: Short-term debt; Marketable securities "
        "(el concepto del informe puede ser esta línea, otra línea parecida o un total que las suma); "
        "Pension")


def tables_bs_tail(stub):
    lines = accounts_tables(stub)["accounts_bs"].splitlines()
    return lines[-2]


@pytest.mark.parametrize("reason, sentence", [
    ("denominator<=0:adjusted_ev", "no significativa: el VE ajustado es cero o negativo"),
    ("denominator<=0:ev_with_leases", "no significativa: el VE con arrendamientos es cero o negativo"),
    ("denominator<=0:conservative_ev", "no significativa: el VE conservador es cero o negativo"),
    ("input_not_meaningful:adjusted_ev@2023(denominator<=0:adjusted_ev)",
     "no significativa: el VE ajustado es cero o negativo en 2023"),
    ("denominator<=0:eps_diluted", "no significativa: «BPA diluido» es cero o negativo"),
    ("denominator<=0:level", "no significativa: «level» es cero o negativo")])
def test_a_footnote_for_an_enterprise_value_at_or_below_zero_has_no_suffix(reason, sentence):
    analysis = analysis_stub()
    analysis["market"] = {
        "price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
        "ratios": {"per": cell("12.5", "Q"), "price_book": cell("1.2", "Q"),
                   "ev_ebit": cell(None, reason=reason) | {"status": "not_meaningful"}},
        "yields": {}}
    footnote = [line for line in market_table(analysis).splitlines() if line.startswith("- [1]")]
    assert footnote == [f"- [1] {sentence}"]


GOLDEN_YEARS = 12


def fetched(ticker, tmp_path_factory):
    """The frozen cache of a real filer fetched offline into a data directory of its own."""
    data = tmp_path_factory.mktemp(ticker)
    shutil.copytree(golden_cache(ticker), data / "cache")
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}

    def run(*argv):
        out = io.StringIO()
        with redirect_stdout(out):
            assert main([*argv, ticker, "--years", str(GOLDEN_YEARS)], env=env) == 0
        return json.loads(out.getvalue())

    run("fetch")
    return data, run


def real_world(ticker, tmp_path_factory):
    """`valor accounts` and `valor metrics` on the frozen cache of a real filer, as the command
    prints them: JSON, so the figures are strings and the cells are exactly what the engine says."""
    _, run = fetched(ticker, tmp_path_factory)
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
            "market": market_table(analysis), **restatements_tables(accounts)}


def test_every_table_of_a_real_filer_has_its_anchors_and_a_footnote_for_every_gap(real):
    accounts, analysis = real
    for name, text in every_table(accounts, analysis).items():
        assert text is not None, name
        lines = text.splitlines()
        assert lines[0] == f"<!-- valor-table:{name} -->" and lines[-1] == f"<!-- /valor-table:{name} -->"
        rows = [line for line in lines if line.startswith("| ") and line != lines[3]]
        cited = {int(n) for row in rows for n in re.findall(r"\[(\d+)\]", row)}  # "— [n]" and "✓ [n]"
        defined = {int(m.group(1)) for line in lines if (m := re.match(r"- \[(\d+)\] \S", line))}
        assert cited == defined, name  # no gap without its reason, no reason without a gap
        assert "| |" not in text and "|  |" not in text, name  # never a blank cell


def test_a_real_gap_says_the_engine_reason_in_spanish(ko):
    accounts, analysis = ko  # the ambiguous marketable securities are KO's
    reason = "el concepto del informe puede ser esta línea, otra línea parecida o un total que las suma"
    solidity = metrics_tables(analysis)["metrics_solidity"]
    liquid = next(line for line in solidity.splitlines() if line.startswith("| Liquidez"))
    assert liquid.count("— [") == 5  # 2021 to 2025
    assert f"falta «Valores negociables, corrientes» de 2021-2025: {reason}" in solidity
    balance = "\n".join(text for name, text in accounts_tables(accounts).items()
                        if table_base(name) == "accounts_bs")  # the balance may come in two parts
    assert f"Marketable securities, non-current ({reason})" in balance  # a whole line of gaps is still said


def test_a_real_filer_has_a_restatements_table_with_originals(real):
    accounts, _ = real
    text = "\n".join(restatements_tables(accounts).values())  # a long list comes in parts
    assert re.search(r"\| \d{4} \| -?[\d.]+,\d ✓ \| -?[\d.]+,\d ✓R \| \d{10}-\d\d-\d{6} \|", text)


def test_the_real_market_block_without_a_quote_is_gaps_with_the_reason_not_zeros(real):
    _, analysis = real
    text = market_table(analysis)
    assert "| Precio | — [1] |" in text and "- [1] sin cotización guardada: falta apuntar el precio" in text
    assert "0,0" not in text and "| 0,00" not in text


# ---- fix round 1: assumed zeros, windows, price, balance, split check, net cash -----------------


def test_the_same_reason_keeps_its_number_whenever_it_comes_back():
    notes = Notes()
    assert [notes.ref("a"), notes.ref("b"), notes.ref("a"), notes.ref(None), notes.ref(None)] == [
        1, 2, 1, 3, 3]
    assert notes.items == ["a", "b", "no_reason"]
    gaps = Notes()
    assert figure(None, "pct", gaps) == "— [1]" and gaps.items == ["la cifra no se calculó"]


def test_a_reason_is_one_line_that_cannot_close_an_anchor():
    notes = Notes()
    notes.ref("odd\n  reason <!-- /valor-table:x -->")
    assert notes.items == ["odd reason &lt;!-- /valor-table:x -->"]


def zero_cell(*lines):
    return cell(0, "✓J") | {"notes": [f"assumed_zero:{line}@2023" for line in lines]}


IDENTITY = "accounting identity: gross profit = revenue - cost of sales"
SUM_ROWS = "sum of the reported short-term debt rows of the balance sheet"
NO_PRINCIPAL_TEXT = ("principal de arrendamientos financieros sin etiquetar: el balance tiene "
                     "arrendamientos financieros y se toma como 0")


def test_a_figure_the_engine_computed_says_so_beside_its_mark_never_a_plain_official_check():
    notes = Notes()
    totals = cell(3_000_000) | {"detail": {"derived": IDENTITY}}  # a total of the accounts
    assert figure(totals, "millions", notes) == "3,0 ✓ [1]"
    summed = cell(5_000_000) | {"detail": {
        "derived": "sum of the reported short-term debt rows of the balance sheet"}}
    assert figure(summed, "millions", notes) == "5,0 ✓ [2]"
    quarter = cell(7_000_000) | {"notes": ["derived:9m-6m"]}  # the 10-Q prints the nine months only
    assert figure(quarter, "millions", notes) == "7,0 ✓ [3]"
    half = cell(8_000_000) | {"notes": ["derived:6m-3m"]}
    assert figure(half, "millions", notes) == "8,0 ✓ [4]"
    by_identity = cell(9_000_000) | {"notes": ["derived:identity"]}  # a ratio on a derived total
    assert figure(by_identity, "millions", notes) == "9,0 ✓ [5]"
    by_sum = cell(4_000_000) | {"notes": ["derived:sum"]}  # a metric built on a sum of rows
    assert figure(by_sum, "millions", notes) == "4,0 ✓ [6]"
    assert notes.items == ["calculada por identidad contable",
                           "calculada como suma de filas del balance", "calculada: 9M − 6M",
                           "calculada: 6M − 3M",
                           "usa una cifra calculada por identidad contable",
                           "usa una cifra calculada como suma de filas del balance"]
    mixed = cell(2_000_000) | {"notes": ["derived:identity", "derived:sum"]}
    both = Notes()
    assert figure(mixed, "millions", both) == "2,0 ✓ [1]"  # one footnote that says both
    assert both.items == ["usa una cifra calculada por identidad contable; "
                          "usa una cifra calculada como suma de filas del balance"]


def test_a_derived_line_says_it_is_calculated_and_a_metric_built_on_it_only_says_it_uses_it():
    notes = Notes()
    line = cell(3_000_000) | {"notes": ["derived:sum"], "detail": {"derived": SUM_ROWS}}
    assert figure(line, "millions", notes) == "3,0 ✓ [1]"  # the line itself, with its own note too
    assert notes.items == ["calculada como suma de filas del balance"]
    metric = cell(3_000_000) | {"notes": ["derived:sum"]}
    assert figure(metric, "millions", notes) == "3,0 ✓ [2]"
    assert notes.items[1] == "usa una cifra calculada como suma de filas del balance"


def test_a_derivation_the_engine_does_not_know_is_an_error_in_the_report_too():
    odd = cell(3_000_000) | {"detail": {"derived": "difference of two rows"}}
    with pytest.raises(ValueError, match="unknown derivation"):
        figure(odd, "millions", Notes())


def test_a_derived_figure_with_an_assumed_zero_carries_both_notes_and_a_filed_one_neither():
    both = cell(3_000_000, "✓J") | {"notes": ["derived:9m-6m", "assumed_zero:capex_intangibles@interim"]}
    notes = Notes()
    assert figure(both, "millions", notes) == "3,0 ✓J [1] [2]"
    assert notes.items == ["tratada como 0: Inversión en intangibles", "calculada: 9M − 6M"]
    twice = cell(3_000_000) | {"notes": ["derived:identity"], "detail": {"derived": IDENTITY}}
    notes = Notes()  # the note and the detail say the same thing: said once
    assert figure(twice, "millions", notes) == "3,0 ✓ [1]"
    assert notes.items == ["calculada por identidad contable"]
    repeated = cell(3_000_000) | {"notes": ["derived:identity", "derived:identity"]}
    notes = Notes()
    assert figure(repeated, "millions", notes) == "3,0 ✓ [1]"
    assert notes.items == ["usa una cifra calculada por identidad contable"]  # said once
    assert figure(cell(3_000_000), "millions", Notes()) == "3,0 ✓"  # filed: nothing to say
    assert figure(cell(None, reason="x") | {"notes": ["derived:9m-6m"]}, "millions",
                  Notes()) == "— [1]"  # a gap has the reason, not the derivation


def test_an_untagged_lease_principal_with_finance_leases_is_explained_beside_the_judgement():
    fcf = cell(3_000_000, "✓EJ") | {"notes": ["assumed_zero:lease_principal_paid@2023",
                                              "lease_principal_not_tagged"]}
    notes = Notes()
    assert figure(fcf, "millions", notes) == "3,0 ✓EJ [1] [2]"
    assert notes.items == ["tratada como 0: Principal de arrendamientos pagado", NO_PRINCIPAL_TEXT]
    assert figure(cell(3_000_000, "✓EJ"), "millions", Notes()) == "3,0 ✓EJ"


def lease_zeros(period):
    """It says what the engine read, never what the company tags: a US GAAP filer's operating leases are
    tagged and not read, and a concept of debt may hold the finance ones."""
    return (f"en {period} el motor no lee aparte la deuda por arrendamientos (lo que la empresa debe por lo "
            "que toma en alquiler): aquí suma 0, aunque puede existir o ir ya dentro de la deuda financiera")


def test_a_figure_completed_with_an_assumed_zero_says_so_beside_its_mark():
    notes = Notes()
    both = figure(zero_cell("lease_current", "lease_noncurrent"), "millions", notes)
    again = figure(zero_cell("lease_current", "lease_noncurrent"), "millions", notes)
    other = figure(zero_cell("st_debt"), "millions", notes)
    other_notes = figure(cell("5") | {"notes": ["price_not_checked"]}, "plain", notes)
    assert (both, again, other, other_notes) == ("0,0 ✓J [1]", "0,0 ✓J [1]", "0,0 ✓J [2]", "5,00 ✓")
    assert notes.items == [lease_zeros("2023"), "tratada como 0: Deuda financiera a corto plazo"]


def test_a_tiny_figure_is_not_shown_as_a_zero():
    assert figure(cell("0.0004"), "pct", Notes()) == "<0,1 % ✓"
    assert figure(cell("-400"), "millions", Notes()) == "-<0,1 ✓"


def test_the_leases_of_a_real_filer_that_gives_none_are_a_judged_zero_that_says_so(ko):
    solidity = metrics_tables(ko[1])["metrics_solidity"]
    leases = next(line for line in solidity.splitlines() if line.startswith("| Arrendamientos"))
    assert re.fullmatch(r"\| Arrendamientos( \| 0,0 ✓J \[\d+\]){9} \|", leases), leases
    assert re.search(re.escape(lease_zeros("YEARS")).replace("YEARS", r"\d{4}-\d{4}"), solidity)
    assert "no etiqueta sus arrendamientos" not in solidity


def test_the_split_check_warning_of_accounts_table_goes_under_the_income_statement():
    stub = accounts_stub()
    assert "split check" not in accounts_tables(stub)["accounts_is"]
    stub["share_count_check"] = "ok"
    assert "split check" not in accounts_tables(stub)["accounts_is"]
    stub["share_count_check"] = "jump_not_confirmed"
    tables = accounts_tables(stub)
    assert tables["accounts_is"].endswith(
        "\n- Cifras por acción: salto en el recuento de acciones: puede haber una partición después "
        "del último informe anual\n<!-- /valor-table:accounts_is -->")
    assert "split check" not in tables["accounts_bs"] and "split check" not in tables["accounts_cf"]
    stub["share_count_check"] = None  # not recorded is not ok either
    assert ("- Cifras por acción: el recuento de acciones de la portada no está comprobado"
            in accounts_tables(stub)["accounts_is"])


def test_the_per_share_table_says_when_the_per_share_figures_cannot_be_mixed_with_the_price():
    stub = metrics_stub()
    assert "Por acción:" not in metrics_tables(stub)["metrics_per_share"]
    stub["market"] = {"per_share_guard": None}
    assert "Por acción:" not in metrics_tables(stub)["metrics_per_share"]
    stub["market"] = {"per_share_guard": "share_count_check:cover_jump"}
    tables = metrics_tables(stub)
    assert tables["metrics_per_share"].endswith(
        "\n- Por acción: el recuento de acciones de la portada no está comprobado; las cifras por "
        "acción de los informes no se mezclan con el precio y el PER se rechaza\n"
        "<!-- /valor-table:metrics_per_share -->")
    assert all("Por acción:" not in text for name, text in tables.items()
               if name != "metrics_per_share")


def test_a_negative_net_debt_is_net_cash_with_its_absolute_value():
    stub = metrics_stub()
    stub["series"]["solidity"]["net_debt"]["2023"] = cell(-2_500_000)
    stub["series"]["solidity"]["net_debt_ebit"]["2023"] = cell("-0.25")
    assert "| Deuda financiera neta | Caja neta 2,5 ✓ |" in metrics_tables(stub)["metrics_solidity"]
    assert "| Deuda neta / EBIT | Caja neta 0,3x ✓ |" in metrics_tables(stub)["metrics_solidity"]
    stub["series"]["solidity"]["net_debt"]["2023"] = cell(2_500_000)
    assert "| Deuda financiera neta | 2,5 ✓ |" in metrics_tables(stub)["metrics_solidity"]
    analysis = analysis_stub()
    analysis["series"]["solidity"]["net_debt_ebit"]["2023"] = cell("-1.25")
    assert "| Deuda financiera neta / EBIT | Caja neta 1,3x |" in summary_figures(analysis)


def test_the_shares_rows_say_they_are_in_millions_of_shares():
    stub = accounts_stub()
    stub["lines"].append({"line_item": "shares_basic", "label": "Weighted shares, basic",
                          "statement": "is", "unit": "shares",
                          "values": {"2022": cell(4_272_000_000), "2023": cell(4_259_000_000)}})
    tables = accounts_tables(stub)
    assert "| Weighted shares, basic | 4.272,0 ✓ | 4.259,0 ✓ |" in tables["accounts_is"]
    assert "**Cuenta de resultados (millones de USD, salvo por acción; acciones en millones)**" in (
        tables["accounts_is"])
    assert "acciones en millones" not in tables["accounts_bs"]
    assert "acciones en millones" not in accounts_tables(accounts_stub())["accounts_is"]


def test_an_omitted_line_names_each_distinct_reason_once_in_order_of_appearance():
    def line(item, *reasons):
        return {"line_item": item, "label": item, "statement": "bs", "unit": "currency",
                "values": {str(2022 + i): cell(None, reason=r) for i, r in enumerate(reasons)}}

    stub = accounts_stub()
    stub["lines"] += [line("one", "zeta", "alpha", "zeta", "not_tagged", "no_filing_for_year"),
                      line("two", "not_tagged")]
    stub["lines"].append({"line_item": "three", "label": "three", "statement": "bs", "unit": "currency",
                          "values": {"2022": None, "2023": cell(None, reason="beta")}})
    assert ("- Sin dato en ningún año: Short-term debt; one (motivo del motor: `zeta`; "
            "motivo del motor: `alpha`); two; three (motivo del motor: `beta`)\n"
            ) in accounts_tables(stub)["accounts_bs"]


def test_the_omitted_lines_are_split_by_semicolons_because_labels_contain_commas():
    stub = accounts_stub()
    stub["lines"].append({"line_item": "capex_intangibles", "label": "Capex, intangibles",
                          "statement": "bs", "unit": "currency", "values": {"2022": None, "2023": None}})
    assert tables_bs_tail(stub) == "- Sin dato en ningún año: Short-term debt; Capex, intangibles"


def test_the_income_statement_of_exactly_2017_and_2018_carries_the_asc_606_note():
    stub = accounts_stub()
    stub["fiscal_years"] = [2017, 2018]
    assert ASC606_LINE in accounts_tables(stub)["accounts_is"]


def test_a_year_in_a_trace_needs_its_at_sign():
    assert cell_years(cell("1") | {"inputs": ["revenue_2013", "note1999x", "ebit@2020"]}) == {2020}


def test_a_restated_figure_with_no_value_has_no_row():
    stub = restated_accounts_stub()
    stub["lines"][0]["values"]["2022"].update(value=None)
    text = restated_one(stub)
    assert "| Revenue |" not in text and "| Diluted EPS | 2022 |" in text


def test_a_restated_original_whose_per_share_basis_is_unknown_is_shown_as_printed_with_an_s():
    stub = restated_accounts_stub()
    detail = stub["lines"][1]["values"]["2022"]["detail"]  # the shape normalise.py gives
    detail.update(original_value=None, original_basis_unknown=True, original_as_printed="2.4")
    text = restated_one(stub)
    assert "| Diluted EPS | 2022 | 2,40 ✓S [1] | 2,50 ✓R | A2022 | A2023 |" in text
    assert "- [1] no se sabe en qué base estaba la cifra original" in text
    assert "no se guardó la cifra original" not in text


def test_the_restatements_table_says_when_its_shares_are_in_millions():
    stub = restated_accounts_stub()
    stub["lines"].append({"line_item": "shares_basic", "label": "Shares", "statement": "is",
                          "unit": "shares", "values": {"2022": cell(4_272_000_000) | {
                              "flags": ["restated"], "detail": {
                                  "original_value": "4000000000", "original_document": "A2022",
                                  "restated_in": "A2023"}}}})
    text = restated_one(stub)
    assert "(millones de USD, salvo por acción; acciones en millones)" in text
    assert "| Shares | 2022 | 4.000,0 ✓ | 4.272,0 ✓ | A2022 | A2023 |" in text


def market_world():
    def at(value, mark="Q", years=None, lag="9.7"):
        out = cell(value, mark)
        out["detail"] = {"balance_sheet_date": "2025-12-31", "lag_months": lag}
        if years is not None:
            out["detail"]["years_used"] = years
        return out

    analysis = analysis_stub()
    analysis["xbrl_lag"] = None
    analysis["market"] = {
        "quote": {"price_date": "2026-10-20"},
        "price": cell("10", "Q") | {"notes": ["price_given_by_hand", "price_not_checked"]},
        "market_cap": cell(1_000_000_000, "Q"),
        "ev": {"adjusted": at(1_050_000_000), "with_leases": at(1_060_000_000),
               "pension_associates": at(1_070_000_000), "conservative": at(1_080_000_000)},
        "ratios": {"per": cell("12.5", "Q"), "ev_ebit": at("9.5"), "price_book": cell("1.2", "Q")},
        "yields": {
            "fcf_yield_adjusted_last5": at("0.05", years=[2021, 2022, 2023, 2024]),
            "fcf_yield_adjusted_with_leases_last5": at("0.06", years=[2020, 2021, 2022, 2023, 2024]),
            "fcf_yield_conservative_last5": at("0.07", years=[2024]),
            "fcf_yield_adjusted_full": at("0.08", years=[2019, 2020, 2021]),
            "fcf_yield_adjusted_with_leases_full": at("0.09", years=[2019, 2020, 2021, 2022]),
            "fcf_yield_conservative_full": at("0.10", years=[2017, 2019]),
            "fcf_yield_adjusted_judgement": at("0.11", years=list(range(2015, 2023))),
            "fcf_yield_adjusted_with_leases_judgement": at("0.12", years=list(range(2014, 2023))),
            "fcf_yield_conservative_judgement": cell(None, reason="insufficient_history:window")}}
    return analysis


MARKET_PIN = "\n".join([
    "<!-- valor-table:market -->",
    "**Ratios a precio de hoy (USD)**",
    "",
    "| Ratio | Valor |",
    "|---|---:|",
    "| Precio | 10,00 Q |",
    "| Capitalización (M) | 1.000,0 Q |",
    "| VE ajustado (M) | 1.050,0 Q |",
    "| VE con arrendamientos (M) | 1.060,0 Q |",
    "| VE con pensiones y asociadas (M) | 1.070,0 Q |",
    "| VE conservador (M) | 1.080,0 Q |",
    "| PER (BPA 2023) | 12,5x Q |",
    "| VE / EBIT (2023) | 9,5x Q |",
    "| Precio / valor contable (2023) | 1,2x Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado (4 años) | 5,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años) | 6,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE conservador (1 año) | 7,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado (periodo completo, 3 años) | 8,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (periodo completo, 4 años) | 9,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE conservador (periodo completo, 2 años) | 10,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado (ventana por criterio, 8 años) | 11,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (ventana por criterio, 9 años) "
    "| 12,0 % Q |",
    "| Rentabilidad FCF de caja sobre VE conservador (ventana por criterio) | — [1] |",
    "",
    "- [1] la historia guardada es más corta de lo que hace falta",
    "- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente",
    "- Balance del 2025-12-31 (desfase de 9,7 meses respecto al precio): VE ajustado (M); "
    "VE con arrendamientos (M); VE con pensiones y asociadas (M); VE conservador (M); "
    "VE / EBIT (2023); Rentabilidad FCF de caja sobre VE ajustado (4 años); "
    "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años); "
    "Rentabilidad FCF de caja sobre VE conservador (1 año); "
    "Rentabilidad FCF de caja sobre VE ajustado (periodo completo, 3 años); "
    "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (periodo completo, 4 años); "
    "Rentabilidad FCF de caja sobre VE conservador (periodo completo, 2 años); "
    "Rentabilidad FCF de caja sobre VE ajustado (ventana por criterio, 8 años); "
    "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (ventana por criterio, 9 años)",
    ASC606_LINE,
    "<!-- /valor-table:market -->"])


def test_the_market_table_is_exactly_this_with_every_label_kind_window_and_balance_date():
    assert market_table(market_world()) == MARKET_PIN


def test_the_market_table_says_when_the_price_precedes_the_balance_sheet_and_the_filing_is_pending():
    analysis = market_world()
    analysis["market"]["ev"]["adjusted"] = analysis["market"]["ev"]["adjusted"] | {
        "notes": ["price_before_balance"],
        "detail": {"balance_sheet_date": "2025-12-31", "lag_months": "-0.5"}}
    analysis["market"]["price"]["notes"] = ["price_checked"]
    analysis["xbrl_lag"] = {"form": "10-K", "filed": "2026-02-01"}
    lines = market_table(analysis).splitlines()
    assert ("- Precio: cotización del 2026-10-20; contrastado con otra fuente; el precio es anterior "
            "al balance") in lines
    assert ("- Datos pendientes: el 10-K presentado el 2026-02-01 aún no está en los datos XBRL; las cifras "
            "de esta tabla parten del último informe cargado, anterior a ese") in lines
    assert any(line.startswith("- Balance del 2025-12-31 (desfase de -0,5 meses respecto al precio): "
                               "VE ajustado (M)") for line in lines)


def test_the_market_table_without_a_quote_has_no_price_line_and_no_balance_line():
    analysis = market_world()
    del analysis["market"]["quote"]
    analysis["market"]["price"] = cell(None, reason="quote_not_stored")
    analysis["market"]["ev"] = {"adjusted": cell(None, reason="missing_input:price(quote_not_stored)")}
    analysis["market"]["yields"] = {}
    analysis["market"]["ratios"]["ev_ebit"] = cell(None, reason="missing_input:price")
    text = market_table(analysis)
    assert "- Precio:" not in text and "- Balance del" not in text


def test_a_window_label_counts_the_years_the_window_really_used():
    short = {"detail": {"years_used": [2022, 2023]}}
    one = {"detail": {"years_used": [2023]}}
    assert window_label("ROCE medio", "last5", cell("1") | short) == "ROCE medio (2 años)"
    assert window_label("ROCE medio", "last5", cell("1") | one) == "ROCE medio (1 año)"
    assert window_label("ROCE medio", "last5", cell("1")) == "ROCE medio (5 años)"  # no trace
    assert window_label("ROCE medio", "last5", cell(None, reason="x") | short) == (
        "ROCE medio (5 años)")  # a gap used no year
    assert window_label("Y", "full", cell("1") | short) == "Y (periodo completo, 2 años)"
    assert window_label("Y", "judgement", cell("1") | short) == "Y (ventana por criterio, 2 años)"
    assert window_label("Y", "full", None) == "Y (periodo completo)"


@pytest.fixture(scope="module", params=[3, 5])
def aapl_history(request, tmp_path_factory):
    """`analyse` on the real AAPL facts cut to the last 3 or 5 annual reports."""
    from datetime import date

    from valor.analysis import analyse
    from valor.cli import build_context
    from valor.config import load_config
    from valor.fx import FxBook
    from valor.model import Source

    data, run = fetched("AAPL", tmp_path_factory)
    ctx = build_context(load_config({"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}))
    try:
        company = ctx.store.company("AAPL")
        facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)
    finally:
        ctx.store.close()
    reported = sorted({f.fiscal_year for f in facts if f.value is not None})
    keep = set(reported[-request.param:])
    kept = [f for f in facts if f.fiscal_year in keep]
    out = analyse(company, kept, None, FxBook({}), today=date(2026, 10, 21))
    return request.param, json.loads(json.dumps(out, default=str))


def test_the_averages_of_a_short_real_history_say_how_many_years_they_used(aapl_history):
    n, analysis = aapl_history
    text = summary_figures(analysis)
    if n == 5:  # five reports give four years of ROCE (each needs the balance before it)
        assert len(analysis["averages"]["roce"]["last5"]["detail"]["years_used"]) == 4
        assert "| ROCE medio (4 años) | " in text and "ROCE medio (5 años)" not in text
    else:  # three reports give two: not enough for a mean, so the row shows the single year and says so
        assert analysis["averages"]["roce"]["last5"]["value"] is None
        assert "| ROCE (ejercicio 2025) | " in text and "| ROCE medio" not in text
        assert ("ROCE medio (5 años) no está disponible (hacen falta al menos 3 años con significado): "
                "se muestra ROCE (ejercicio 2025)") in text


def test_the_summary_with_every_figure_shows_each_one_in_its_kind():
    analysis = summary_stub()
    analysis["market"]["yields"]["fcf_normalised_yield_conservative"] = cell("0.0611", "Q")
    analysis["series"]["growth"]["eps_diluted_cagr10"]["2023"] = cell("0.0512")
    assert summary_figures(analysis) == "\n".join([
        "<!-- valor-table:summary_figures -->",
        "**Cifras clave (ejercicio 2023)**",
        "",
        "| Cifra | Valor |",
        "|---|---:|",
        "| ROCE medio (5 años) | 15,3 % |",
        "| ROIC medio (5 años) | 12,0 % |",
        "| Rentabilidad FCF normalizado sobre VE ajustado (2023) | 7,3 % (entre 3,9 % y 7,3 % en "
        "2019-2023) |",
        "| Rentabilidad FCF normalizado sobre VE conservador (2023) | 6,1 % |",
        "| Deuda financiera neta / EBIT | 1,3x |",
        "| Cobertura de intereses | 12,0x |",
        "| Ventas, CAGR 10 años | 8,3 % |",
        "| BPA diluido, CAGR 10 años | 5,1 % |",
        "",
        "- Calidad de cada cifra (la leyenda explica las marcas): ROCE, ROIC, Deuda neta / EBIT, "
        "Cobertura de intereses, Crecimiento de ventas, Crecimiento del BPA, ✓; FCF sobre VE ajustado, "
        "FCF sobre VE conservador, Q",
        "<!-- /valor-table:summary_figures -->"])


PINNED_METRICS = {
    "metrics_bank": ("El banco, año a año", "bank", [
        ("bank_tangible_equity", "Patrimonio tangible", "millions"),
        ("bank_tbv_per_share", "Valor contable tangible por acción", "plain"),
        ("bank_rote", "ROTE, tras el cupón de los AT1", "pct"),
        ("bank_return_on_assets", "Rentabilidad de los activos", "pct_two"),
        ("bank_asset_leverage", "Activos / patrimonio tangible", "times"),
        ("bank_net_interest_on_assets", "Margen de intereses / activos medios", "pct_two"),
        ("bank_efficiency", "Eficiencia, con tasas y fondos de garantía", "pct"),
        ("bank_efficiency_without_charges", "Eficiencia sin tasas ni aportaciones a fondos", "pct"),
        ("bank_cost_of_risk", "Coste del riesgo", "pct_two"),
        ("bank_losses_over_margin", "Pérdidas por crédito / margen antes de pérdidas", "pct"),
        ("bank_bad_loan_ratio", "Morosidad, según el banco", "pct_two"),
        ("bank_coverage", "Cobertura, según el banco", "pct"),
        ("bank_uncovered_bad_loans",
         "Dudosos menos todas las provisiones, más adjudicados / patrimonio tangible", "pct"),
        ("bank_cet1_ratio", "Ratio CET1", "pct"),
        ("bank_cet1_headroom", "Margen sobre el CET1 exigido", "points"),
        ("bank_cet1_headroom_amount", "Margen sobre el CET1 exigido, en importe", "millions"),
        ("bank_rwa_density", "Activos ponderados por riesgo / activo total (dos perímetros)", "pct"),
        ("bank_lcr", "LCR", "pct"),
        ("bank_loans_to_deposits", "Créditos / depósitos", "pct"),
        ("bank_bond_gap", "Ganancia (+) o pérdida (−) latente en bonos / CET1", "pct"),
        ("bank_tbv_growth_with_dividends", "Valor contable tangible por acción más dividendos", "pct"),
        ("bank_payout", "Pagado en el año / beneficio", "pct")]),
    "metrics_returns": ("Rentabilidad", "returns", [
        ("roe", "ROE", "pct"), ("roce", "ROCE", "pct"), ("roic", "ROIC", "pct"),
        ("roic_with_leases", "ROIC con arrendamientos", "pct"),
        ("tax_rate", "Tasa impositiva", "pct"), ("gross_margin", "Margen bruto", "pct"),
        ("ebit_margin", "Margen EBIT", "pct"), ("net_margin", "Margen neto", "pct")]),
    "metrics_cash": ("Caja", "cash", [
        ("fcf_normalised", "FCF normalizado", "millions"),
        ("fcf_normalised_before_leases", "FCF normalizado antes de arrendamientos", "millions"),
        ("fcf_normalised_total_capex", "FCF normalizado con todo el capex", "millions"),
        ("fcf_normalised_total_capex_before_leases",
         "FCF normalizado con todo el capex, antes de arrendamientos", "millions"),
        ("capex", "Capex", "millions"),
        ("maintenance_capex", "Capex de mantenimiento", "millions"), ("fcf", "FCF de caja", "millions"),
        ("fcf_before_leases", "FCF de caja antes de arrendamientos", "millions"),
        ("fcf_simple", "FCF simple", "millions"),
        ("fcf_simple_before_leases", "FCF simple antes de arrendamientos", "millions"),
        ("wc_change", "Variación del circulante (entrada de caja +)", "millions"),
        ("fcf_simple_ex_wc", "FCF simple sin la variación del circulante", "millions"),
        ("fcf_minus_sbc", "FCF de caja menos SBC", "millions"),
        ("cash_conversion", "Conversión en caja", "pct"), ("accruals", "Devengos", "millions"),
        ("capex_revenue", "Capex / ventas", "pct"), ("sbc_revenue", "SBC / ventas", "pct")]),
    "metrics_solidity": ("Solidez", "solidity", [
        ("financial_debt", "Deuda financiera", "millions"), ("liquid", "Liquidez", "millions"),
        ("net_debt", "Deuda financiera neta", "net_millions"),
        ("leases", "Arrendamientos", "millions"), ("net_debt_ebit", "Deuda neta / EBIT", "net_times"),
        ("net_debt_leases_ebit", "(Deuda neta + arrendamientos) / EBIT", "net_times"),
        ("interest_cover", "Cobertura de intereses", "times"),
        ("current_ratio", "Ratio corriente", "times"),
        ("goodwill_equity", "Fondo de comercio / patrimonio", "pct"),
        ("goodwill_assets", "Fondo de comercio / activos", "pct")]),
    "metrics_growth": ("Crecimiento", "growth", [
        ("revenue_yoy", "Ventas, variación anual", "pct"),
        ("ebit_yoy", "EBIT, variación anual", "pct"), ("eps_diluted_yoy", "BPA, variación anual", "pct"),
        ("fcf_normalised_yoy", "FCF normalizado, variación anual", "pct"),
        ("revenue_cagr3", "Ventas, CAGR 3 años", "pct"),
        ("revenue_cagr5", "Ventas, CAGR 5 años", "pct"),
        ("revenue_cagr10", "Ventas, CAGR 10 años", "pct"),
        ("eps_diluted_cagr3", "BPA diluido, CAGR 3 años", "pct"),
        ("eps_diluted_cagr5", "BPA diluido, CAGR 5 años", "pct"),
        ("eps_diluted_cagr10", "BPA diluido, CAGR 10 años", "pct")]),
    "metrics_per_share": ("Por acción", "per_share", [
        ("eps_diluted", "BPA diluido", "plain"),
        ("shares_diluted", "Acciones diluidas (M)", "millions"),
        ("shares_change", "Variación de acciones", "pct"), ("dps", "Dividendo por acción", "plain"),
        ("payout", "Payout", "pct"), ("dps_over_eps", "Dividendo / BPA", "pct")]),
    "metrics_real_estate": ("Inmuebles y su deuda", "real_estate", [
        ("property_operating_result",
         "Resultado operativo sin tasaciones, negocios conjuntos ni ventas de inmovilizado", "millions"),
        ("net_debt_operating_result", "Deuda neta / ese resultado operativo", "net_times"),
        ("interest_cover_property", "Cobertura de intereses, con ese resultado", "times"),
        ("debt_cost", "Coste de la deuda, calculado", "pct"),
        ("debt_due_3y_share", "Deuda que vence en tres años, sobre la deuda total", "pct"),
        ("fair_value_share", "Cambios de valor de los inmuebles sobre el beneficio antes de impuestos",
         "pct"),
        ("diluted_shares_growth", "Acciones diluidas, variación anual media", "pct"),
        ("distributions", "Repartido a los accionistas", "millions"),
        ("payout_epra", "Reparto / beneficio EPRA", "pct"),
        ("result_on_property", "Resultado operativo / inmuebles", "pct"),
        ("rent_yield", "Rentabilidad de los inmuebles alquilados", "pct"),
        ("development_return", "Rentabilidad de la promoción, sin ventas de suelo ni locales", "pct")]),
    "metrics_insurer": ("Asegurar, reservas, inversiones y solvencia", "insurer", [
        ("insurance_revenue", "Ingresos por contratos de seguro", "millions"),
        ("insurance_revenue_growth", "Crecimiento de los ingresos por seguro", "pct"),
        ("gross_written_premiums", "Primas devengadas brutas", "millions"),
        ("written_premiums_growth", "Crecimiento de las primas", "pct"),
        ("underwriting_result", "Resultado técnico, neto de reaseguro", "millions"),
        ("underwriting_margin", "Margen técnico", "pct"),
        ("underwriting_margin_after_other", "Margen técnico tras los gastos de fuera del servicio", "pct"),
        ("combined_ratio", "Ratio combinado, según la empresa", "pct"),
        ("loss_ratio", "Siniestralidad, según la empresa", "pct"),
        ("expense_ratio", "Gastos, según la empresa", "pct"),
        ("float", "Dinero de los asegurados", "millions"),
        ("float_cost", "Coste de ese dinero", "pct"),
        ("past_claims_estimate", "Siniestros de años anteriores: cambio de la estimación", "millions"),
        ("past_claims_points", "Cambio de siniestros anteriores, en puntos de los ingresos", "pct"),
        ("risk_adjustment_service_change", "Ajuste por riesgo: cambio en el resultado", "millions"),
        ("investment_yield", "Rentabilidad de las inversiones", "pct"),
        ("valuation_adjustments",
         "Plusvalías y minusvalías no llevadas a resultados dentro del patrimonio", "millions"),
        ("owners_equity", "Patrimonio de los accionistas", "millions"),
        ("insurer_roe", "Rentabilidad sobre el patrimonio", "pct"),
        ("book_per_share", "Valor contable por acción", "plain"),
        ("tbv_per_share", "Valor contable tangible por acción", "plain"),
        ("insurer_dividends", "Dividendos pagados", "millions"),
        ("insurer_payout", "Pagado en el año / beneficio", "pct"),
        ("shares_outstanding_growth", "Acciones en circulación, variación anual", "pct"),
        ("book_growth_with_dividends", "Valor contable por acción más dividendos, crecimiento", "pct"),
        ("revenue_to_equity", "Ingresos por seguro / patrimonio", "times"),
        ("solvency_ratio", "Ratio de solvencia", "pct"),
        ("solvency_without_deferred_tax", "Solvencia sin el ajuste por impuestos diferidos", "pct"),
        ("solvency_ratio_unadjusted", "Solvencia sin medidas transitorias ni de ajuste", "pct")]),
}


def test_every_row_of_the_metric_tables_is_pinned_by_id_label_and_kind():
    assert METRIC_GROUPS == PINNED_METRICS


def test_every_metric_id_of_the_tables_is_a_series_of_the_engine():
    from valor.analysis import YEARLY

    for _, group, rows in METRIC_GROUPS.values():
        own = {"real_estate": real_estate.SERIES, "insurer": insurer.SERIES}
        if group == "bank":
            series = {f"bank_{k}" for k in bank.SERIES}
        else:
            series = own[group] if group in own else YEARLY[group]
        assert {key for key, _, _ in rows} <= set(series), group


def test_an_ev_ratio_with_no_lag_computed_says_so():
    analysis = market_world()
    for cell_ in analysis["market"]["ev"].values():
        del cell_["detail"]["lag_months"]
    text = market_table(analysis)
    assert "- Balance del 2025-12-31 (desfase respecto al precio no calculado): VE ajustado (M)" in text
    assert "- Balance del 2025-12-31 (desfase de 9,7 meses respecto al precio): VE / EBIT (2023)" in text


# ---- fix round 2 ---------------------------------------------------------------------------------

DIRTY = "x\n  y <!-- z"
CLEAN = "x y &lt;!-- z"


def test_the_summary_carries_one_short_price_line_and_no_balance_date():
    analysis = market_world()
    analysis["market"]["yields"]["fcf_yield_conservative_last5"] = analysis["market"]["yields"][
        "fcf_yield_conservative_last5"] | {"detail": {
            "years_used": [2021, 2022, 2023], "balance_sheet_date": "2025-12-31", "lag_months": "9.7"}}
    analysis["market"]["yields"]["fcf_yield_adjusted_last5"]["detail"]["years_used"] = [2022, 2023]
    analysis["averages"]["roic"]["last5"] = cell("0.12") | {"detail": {"years_used": [2020, 2021, 2022]}}
    analysis["latest_balance"] = {"fiscal_year": 2023}
    lines = summary_figures(analysis).splitlines()
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in lines
    assert not any(line.startswith("- Balance del") for line in lines)
    assert "| ROIC medio (3 años) | 12,0 % |" in lines


def test_the_summary_without_ev_yields_has_no_price_or_balance_line():
    text = summary_figures(analysis_stub())
    assert "- Precio:" not in text and "- Balance del" not in text


def test_net_debt_with_leases_over_ebit_is_net_cash_when_negative():
    stub = metrics_stub()
    stub["series"]["solidity"]["net_debt_leases_ebit"]["2023"] = cell("-0.4")
    assert "| (Deuda neta + arrendamientos) / EBIT | Caja neta 0,4x ✓ |" in (
        metrics_tables(stub)["metrics_solidity"])


def test_an_exact_zero_net_debt_is_not_net_cash():
    stub = metrics_stub()
    stub["series"]["solidity"]["net_debt"]["2023"] = cell(0)
    stub["series"]["solidity"]["net_debt_ebit"]["2023"] = cell(0)
    text = metrics_tables(stub)["metrics_solidity"]
    assert "| Deuda financiera neta | 0,0 ✓ |" in text and "| Deuda neta / EBIT | 0,0x ✓ |" in text


def test_an_assumed_zero_names_each_line_once_whatever_the_years():
    notes = Notes()
    both = cell(0, "✓J") | {"notes": ["assumed_zero:st_debt@2022", "assumed_zero:st_debt@2023"]}
    assert figure(both, "millions", notes) == "0,0 ✓J [1]"
    assert notes.items == ["tratada como 0: Deuda financiera a corto plazo"]


def test_a_valued_window_with_no_years_listed_says_so_never_zero_years():
    empty = cell("1") | {"detail": {"years_used": []}}
    assert window_label("Y", "last5", empty) == "Y (sin años)"
    assert window_label("Y", "full", empty) == "Y (periodo completo, sin años)"
    assert window_label("Y", "judgement", empty) == "Y (ventana por criterio, sin años)"
    assert window_label("Y", "last5", cell(None, reason="r") | {"detail": {"years_used": []}}) == (
        "Y (5 años)")


@pytest.mark.parametrize("note, sentence", [
    ("price_checked", "contrastado con otra fuente"),
    ("price_check_date_inferred", "contrastado con otra fuente, con la fecha inferida"),
    ("price_not_checked", "sin contrastar con otra fuente"),
    ("price_given_by_hand", "precio dado a mano")])
def test_each_price_note_has_its_own_sentence(note, sentence):
    analysis = market_world()
    analysis["market"]["price"]["notes"] = [note]
    assert f"- Precio: cotización del 2026-10-20; {sentence}" in market_table(analysis)


def test_a_gap_ev_cell_with_a_balance_date_adds_no_balance_line():
    analysis = market_world()
    analysis["market"]["ev"] = {"adjusted": cell(None, reason="r") | {
        "detail": {"balance_sheet_date": "2024-12-31", "lag_months": "1.0"}}}
    analysis["market"]["yields"] = {}
    analysis["market"]["ratios"]["ev_ebit"] = cell(None, reason="r")
    assert "2024-12-31" not in market_table(analysis)


def test_the_rounding_of_the_largest_figures_carries_into_a_new_digit():
    assert spanish(D("9" * 30 + ".96"), 1) == "1" + ".000" * 10 + ",0"


def test_every_free_text_from_the_engine_is_one_clean_line():
    notes = Notes()
    assert figure(cell(None, reason=DIRTY), "pct", notes) == "— [1]"
    assert notes.items == [f"motivo del motor: `{CLEAN}`"]
    stub = accounts_stub()
    stub["lines"].append({"line_item": "gone", "label": "Gone", "statement": "bs", "unit": "currency",
                          "values": {"2022": cell(None, reason=DIRTY)}})
    assert f"Gone (motivo del motor: `{CLEAN}`)" in accounts_tables(stub)["accounts_bs"]
    restated = restated_accounts_stub()
    detail = restated["lines"][0]["values"]["2022"]["detail"]
    detail.update(original_document=DIRTY, restated_in=DIRTY)
    assert f"| {CLEAN} | {CLEAN} |" in restated_one(restated)
    metrics = metrics_stub()
    metrics["market"] = {"per_share_guard": DIRTY}
    assert f"- Por acción: motivo del motor: `{CLEAN}`;" in metrics_tables(metrics)["metrics_per_share"]
    pending = market_world()
    pending["xbrl_lag"] = {"form": DIRTY, "filed": DIRTY}
    assert f"el {CLEAN} presentado el {CLEAN} aún" in market_table(pending)
    split = accounts_stub()
    split["share_count_check"] = DIRTY
    assert CLEAN not in accounts_tables(split)["accounts_is"]  # the state is said in words, not copied
    assert ("- Cifras por acción: el recuento de acciones de la portada no está comprobado"
            in accounts_tables(split)["accounts_is"])


def test_the_summary_price_line_does_not_need_an_ev_yield():
    analysis = market_world()
    analysis["market"]["yields"] = {}
    text = summary_figures(analysis)
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in (
        text.splitlines())
    assert "- Balance del" not in text


# ---- fix round 3 ---------------------------------------------------------------------------------


def summary_world(**gaps):
    analysis = market_world()
    analysis["latest_balance"] = {"fiscal_year": 2023}
    analysis["market"]["yields"]["fcf_normalised_yield_adjusted"] = cell("0.05", "Q") | {
        "detail": {"fiscal_year": 2023, "years_used": [2023]}}
    for key in gaps:  # a gap EV yield still carries the balance date of its EV (as KO's does)
        analysis["market"]["yields"][key] = cell(None, reason="r") | {
            "detail": {"balance_sheet_date": "2025-12-31", "lag_months": "9.7"}}
    return analysis


def test_the_summary_notes_come_in_this_order_price_asc_606():
    analysis = summary_world()
    analysis["market"]["yields"]["fcf_normalised_yield_adjusted"]["detail"]["years_used"] = [2017, 2023]
    text = summary_figures(analysis)
    assert text[text.index("- Precio"):] == "\n".join([
        "- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar",
        ASC606_LINE,
        "<!-- /valor-table:summary_figures -->"])


def test_a_shares_original_of_unknown_basis_is_scaled_to_millions():
    stub = restated_accounts_stub()
    stub["lines"].append({"line_item": "shares_basic", "label": "Shares", "statement": "is",
                          "unit": "shares", "values": {"2022": cell(4_272_000_000, "✓R") | {
                              "flags": ["restated"], "detail": {
                                  "original_value": None, "original_basis_unknown": True,
                                  "original_as_printed": "380000000", "original_document": "A2022",
                                  "restated_in": "A2023"}}}})
    assert "| Shares | 2022 | 380,0 ✓S [1] | 4.272,0 ✓R | A2022 | A2023 |" in (
        restated_one(stub))


def interim_cell(value, mark="QJ"):
    out = cell(value, mark)
    out["detail"] = {"balance_sheet_date": "2026-06-27", "lag_months": "3.8"}
    return out


def latest_stub(ytd=True):
    keys = ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo", "capex",
            "fcf_before_split")
    margins = ("gross_profit_margin", "ebit_margin", "net_profit_attrib_margin")
    lines = {k: {"current": cell(120_000_000), "prior": cell(100_000_000), "change": cell("0.2")}
             for k in keys}
    lines.update({k: {"current": cell("0.4"), "prior": cell("0.45")} for k in margins})
    block = {"period": {"months": 3, "start": "2022-07-01", "end": "2022-09-30"},
             "prior_period": {"months": 3, "start": "2021-07-01", "end": "2021-09-30"},
             "lines": lines}
    return {"available": True, "currency": "USD", "xbrl_lag": None,
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": block if ytd else None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell(440_000_000) for k in keys}},
            "balance_sheet": {"date": "2026-06-27", "financial_debt": cell(80_000_000),
                              "liquid": cell(50_000_000), "net_debt": cell(30_000_000),
                              "current_ratio": cell("1.4"), "total_assets": cell(900_000_000)},
            "market": {"per_share_guard": None,
                       "shares": cell(100_000_000, "✓") | {"detail": {"as_of": "2026-07-17"}},
                       "market_cap": cell(1_000_000_000, "Q"), "per_cap_ltm": cell("12.5", "Q"),
                       "adjusted_ev": interim_cell(1_030_000_000),
                       "ev_ebit_ltm": interim_cell("9.5"),
                       "ev_with_leases": interim_cell(1_060_000_000),
                       "fcf_yield_ltm": interim_cell("0.05")}}


def test_the_latest_period_tables_say_which_report_and_that_it_is_unaudited():
    tables = latest_tables(latest_stub())
    assert list(tables) == ["latest_quarter", "latest_ytd", "latest_ltm"]
    assert tables["latest_quarter"].splitlines()[1] == (
        "**Trimestre 2022-07-01..2022-09-30 frente a 2021-07-01..2021-09-30 (informe 10-Q Q3, "
        "presentado 2022-08-01; cifras intermedias no auditadas)**")
    assert tables["latest_ytd"].splitlines()[1].startswith("**Acumulado 2022-07-01..2022-09-30")
    assert "| Ventas | 120,0 ✓ | 100,0 ✓ | 20,0 % ✓ |" in tables["latest_quarter"]
    assert "| Margen bruto | 40,0 % ✓ | 45,0 % ✓ |  |" in tables["latest_quarter"]
    assert tables["latest_ltm"].splitlines()[1] == (
        "**Últimos doce meses 2021-10-01..2022-09-30 (millones de USD)**")
    assert "| Ventas | 440,0 ✓ |" in tables["latest_ltm"]
    assert "| FCF antes de la separación | 440,0 ✓ |" in tables["latest_ltm"]
    assert "Margen" not in tables["latest_ltm"]  # the LTM has no margins
    assert list(latest_tables(latest_stub(ytd=False))) == ["latest_quarter", "latest_ltm"]
    assert latest_tables({"available": False, "note": "no interim"}) == {}


def test_a_latest_figure_that_is_missing_has_its_footnote_and_an_unknown_start_is_said():
    stub = latest_stub()
    stub["quarter"]["lines"]["ebit"]["current"] = cell(None, reason="not_reported_in_period")
    stub["quarter"]["lines"]["ebit"]["change"] = cell(None, reason="input_missing:ebit[quarter]")
    stub["quarter"]["prior_period"] = {"months": 3, "start": None, "end": None}
    text = latest_tables(stub)["latest_quarter"]
    assert "| EBIT | — [1] | 100,0 ✓ | — [2] |" in text
    assert "- [1] el informe intermedio no da esta línea en el periodo" in text
    assert "- [2] motivo del motor: `input_missing:ebit[quarter]`" in text
    assert "frente a ?..?" in text


def test_the_accounts_are_cut_to_the_years_the_metrics_show():
    full = accounts_stub()
    cut = restrict_years(full, [2023])
    assert cut["fiscal_years"] == [2023]
    assert all(set(line["values"]) == {"2023"} for line in cut["lines"])
    assert "2022" not in accounts_tables(cut)["accounts_is"]
    assert full["fiscal_years"] == [2022, 2023] and "2022" in full["lines"][0]["values"]  # intact
    assert restrict_years(full, ["2022", "2023"]) == full


def graham_stub():
    def crit(id_, label, verdict, why=None, years=(), holds=None, **figures):
        if holds is not None:
            figures["holds_in_available_years"] = holds
        return {"id": id_, "label": label, "verdict": verdict, "why": why, "years": list(years),
                "figures": figures}

    short = "insufficient_history:"
    criteria = [
        crit("size", "Tamaño", "pass", years=[2023], revenue_eur=cell(2_500_000_000, "Q")),
        crit("dividends", "Dividendos", "unknown", short + "12_of_20_years", range(2012, 2024),
             holds=True),
        crit("earnings", "Beneficios", "unknown", short + "9_of_10_years", range(2015, 2024),
             holds=True),
        crit("eps_growth", "Crecimiento", "fail", short + "9_of_12_years,fails_in:[2016]",
             range(2015, 2024), holds=False, eps_avg_start=cell("3.2"), eps_avg_end=cell("4.9")),
        crit("liquidity", "Liquidez", "fail", "fails:current_ratio>=2", [2023],
             current_ratio=cell("1.5"), long_term_debt=cell(80_000_000, "✓J"),
             net_current_assets=cell(-17_000_000)),
        crit("price_book", "Valor contable", "fail", "per_x_pb=1886.751508939587470313872631",
             [2023], price_book=cell("49.5", "Q"), per3=cell("38.1", "Q")),
        crit("per", "PER", "unknown", "per_share_refused:share_count_check:jump", [2023],
             per3=cell(None, reason="per_share_refused:share_count_check:jump")),
        crit("gaps", "Huecos", "unknown", short + "4_of_10_years,no_figure_in:[2021]",
             range(2020, 2024), holds=False),
        crit("a", "A", "unknown", "cannot_check:a", [2023]),
        crit("b", "B", "unknown", None, [2023])]
    covered = sum(c["figures"].get("holds_in_available_years") is True for c in criteria)
    count = {v: sum(c["verdict"] == v for c in criteria) for v in ("pass", "fail", "unknown")}
    return {"criteria": criteria, "passed": count["pass"], "covered": covered,
            "failed": count["fail"], "unknown": count["unknown"] - covered, "of": len(criteria),
            "currency": "USD", "price": cell("10", "Q") | {"detail": {"price_date": "2023-12-29"}},
            "xbrl_lag": None}


def test_the_graham_table_lists_the_verdicts_the_figures_and_the_years():
    text = graham_table(graham_stub())
    lines = text.splitlines()
    assert lines[1] == "**Criterios defensivos de Graham**"
    assert lines[3:5] == ["| Criterio | Resultado | Cifras | Motivo | Años |", "|---|---|---|---|---|"]
    assert "| Tamaño | Cumple | Ventas (M EUR) 2.500,0 Q | — | 2023 (1) |" in text
    # only a criterion left unknown by a short history whose years all hold is covered
    assert ("| Dividendos | Cumple (cubierto) | — | hay 12 de los 20 años que se piden "
            "| 2012-2023 (12) |") in text
    assert ("| Beneficios | Cumple (cubierto) | — | hay 9 de los 10 años que se piden "
            "| 2015-2023 (9) |") in text
    assert ("| Huecos | Desconocido | — | hay 4 de los 10 años que se piden; sin cifra en 2021 "
            "| 2020-2023 (4) |") in text
    assert ("| Crecimiento | No cumple | BPA medio inicial 3,20 ✓; BPA medio final 4,90 ✓ "
            "| hay 9 de los 12 años que se piden; no cumple en 2016 | 2015-2023 (9) |") in text
    assert ("| Liquidez | No cumple | Ratio corriente 1,5x ✓; Deuda a largo plazo (M USD) 80,0 ✓J; "
            "Activo corriente neto (M USD) -17,0 ✓ | el ratio corriente es inferior a 2 | 2023 (1) |") in text
    assert ("| PER | Desconocido | PER sobre el BPA medio de 3 años — [1] "
            "| por acción, rechazada: el recuento de acciones no casa con el informe | 2023 (1) |") in text
    assert "| B | Desconocido | — | — | 2023 (1) |" in text
    assert "- [1] por acción, rechazada: el recuento de acciones no casa con el informe" in text
    assert "- Superados 1 de 10; cubiertos 2; no superados 3; desconocidos 4" in text
    empty = graham_stub()
    empty["criteria"][0]["years"] = []
    assert "| Tamaño | Cumple | Ventas (M EUR) 2.500,0 Q | — | — |" in graham_table(empty)


def test_the_graham_figures_take_the_currency_of_the_data_and_the_kind_of_each_figure():
    stub = graham_stub()
    stub["currency"] = "EUR"
    per = next(c for c in stub["criteria"] if c["id"] == "per")
    per["figures"] = {"per3": cell("12.25", "Q")}
    text = graham_table(stub)
    assert "Deuda a largo plazo (M EUR) 80,0 ✓J; Activo corriente neto (M EUR) -17,0 ✓" in text
    assert "USD" not in text
    assert ("| PER | Desconocido | PER sobre el BPA medio de 3 años 12,3x Q "
            "| por acción, rechazada: el recuento de acciones no casa con el informe | 2023 (1) |") in text


def test_the_graham_product_of_per_and_price_book_is_in_spanish_format_never_a_raw_decimal():
    text = graham_table(graham_stub())
    assert ("| Valor contable | No cumple | Precio / valor contable 49,5x Q; PER sobre el BPA medio "
            "de 3 años 38,1x Q | PER por precio / valor contable: 1.886,8 | 2023 (1) |") in text
    assert "1886.75" not in text
    whole = graham_stub()
    next(c for c in whole["criteria"] if c["id"] == "price_book")["why"] = "per_x_pb=30"
    assert "| PER por precio / valor contable: 30,0 |" in graham_table(whole)


def test_a_hand_price_is_said_under_the_graham_table_when_per_or_price_book_use_it():
    stub = graham_stub()
    stub["price"] = cell("10", "Q") | {
        "notes": ["price_given_by_hand", "price_not_checked"],
        "detail": {"price_date": "2023-12-29"}}
    lines = graham_table(stub).splitlines()
    assert ("- Precio: cotización del 2023-12-29; precio dado a mano; sin contrastar con otra "
            "fuente") in lines
    assert lines.index(next(x for x in lines if x.startswith("- Precio"))) < lines.index(
        next(x for x in lines if x.startswith("- Superados")))
    for criterion in stub["criteria"]:  # no figure of those two criteria has a value
        if criterion["id"] in ("per", "price_book"):
            criterion["figures"] = {"per3": cell(None, reason="quote_disagree")}
    assert not any(x.startswith("- Precio") for x in graham_table(stub).splitlines())
    stub["xbrl_lag"] = {"form": "10-K", "filed": "2024-02-01"}  # a pending filing is said anyway
    assert any(x.startswith("- Datos pendientes: el 10-K presentado el 2024-02-01")
               for x in graham_table(stub).splitlines())


def test_the_graham_text_cannot_close_an_anchor_or_break_a_row():
    stub = graham_stub()
    stub["criteria"][0]["label"] = "Ta\nmaño <!-- x"
    stub["criteria"][0]["why"] = "a\nb <!-- y"
    text = graham_table(stub)
    assert "| Ta maño &lt;!-- x | Cumple |" in text and "| motivo del motor: `a b &lt;!-- y` |" in text
    assert text.count("<!--") == 2  # the two anchors only


def test_only_an_unknown_criterion_can_be_covered():
    stub = graham_stub()  # dividends and earnings hold in their years: both carry the figure
    for criterion, verdict in zip(stub["criteria"][1:3], ("fail", "pass"), strict=True):
        criterion["verdict"] = verdict  # a verdict of the engine wins over the figure beside it
    lines = graham_table(stub).splitlines()
    assert next(x for x in lines if x.startswith("| Dividendos")).startswith(
        "| Dividendos | No cumple |")
    assert next(x for x in lines if x.startswith("| Beneficios")).startswith(
        "| Beneficios | Cumple |")


def compare_stub():
    return {"companies": [{"name": "AAA", "period_end": "2023-12-31", "years_with_data": 3},
                          {"name": "BBB", "period_end": "2023-06-30", "years_with_data": 10}],
            "rows": [{"id": "revenue", "label": "Ventas", "kind": "amount",
                      "values": [cell(1_000_000_000, "Q"), cell(1_500_000_000)]},
                     {"id": "roic", "label": "ROIC", "kind": "ratio",
                      "values": [cell("0.12"), cell(None, reason="missing_input:ebit")]},
                     {"id": "per", "label": "PER", "kind": "ratio",
                      "values": [cell("12.5", "Q"), cell("9.5", "Q")]}],
            "not_covered": [{"company": "CCC", "reason": "not_fetched: run `valor fetch CCC`"},
                            {"company": "AAA", "reason": "duplicate"}]}


def test_the_comparison_shows_each_period_end_coverage_and_who_is_not_covered():
    assert compare_tables(compare_stub())["compare"] == "\n".join([
        "<!-- valor-table:compare -->",
        "**Competencia (importes en millones de euros)**",
        "",
        "| Cifra | AAA (2023-12-31; 3 años) | BBB (2023-06-30; 10 años) |",
        "|---|---:|---:|",
        "| Ventas | 1.000,0 Q | 1.500,0 ✓ |",
        "| ROIC | 12,0 % ✓ | — [1] |",
        "| PER | 12,5x Q | 9,5x Q |",
        "",
        "- [1] falta «EBIT (resultado de explotación)»",
        "- No cubierta: CCC (no se ha descargado todavía)",
        "- No cubierta: AAA (ya está en la comparación)",
        "<!-- /valor-table:compare -->"])


def test_the_comparison_shows_net_cash_as_net_cash_and_one_year_as_one_year():
    stub = compare_stub()
    stub["companies"][0]["years_with_data"] = 1
    stub["rows"] = [
        {"id": "net_debt", "label": "Deuda financiera neta", "kind": "amount",
         "values": [cell(-5_000_000_000, "QJ"), cell(2_000_000_000)]},
        {"id": "net_debt_ebit", "label": "Deuda neta / EBIT", "kind": "ratio",
         "values": [cell("-0.4"), cell("0.5")]}]
    text = compare_tables(stub)["compare"]
    assert "| Cifra | AAA (2023-12-31; 1 año) | BBB (2023-06-30; 10 años) |" in text
    assert "| Deuda financiera neta | Caja neta 5.000,0 QJ | 2.000,0 ✓ |" in text
    assert "| Deuda neta / EBIT | Caja neta 0,4x ✓ | 0,5x ✓ |" in text


def windowed_compare_stub():
    stub = compare_stub()
    stub["companies"][0] |= {"last_fiscal_year": 2023,
                             "quote": {"status": "agreed", "price_date": "2023-12-29"}}
    stub["companies"][1] |= {"last_fiscal_year": 2022, "quote": None}

    def ev(value, mark, fiscal=None, lag="9.5"):
        detail = {"balance_sheet_date": "2023-12-31", "lag_months": lag}
        if fiscal is not None:
            detail["fiscal_year"] = fiscal
        return cell(value, mark) | {"detail": detail}

    stub["rows"] = [
        {"id": "roic_avg_last5", "label": "ROIC medio", "kind": "ratio", "window": "last5",
         "values": [cell("0.36", "✓JN") | {"detail": {"years_used": [2022, 2024, 2025, 2026]}},
                    cell("0.12") | {"detail": {"years_used": [2021, 2022, 2023, 2024, 2025]}}]},
        {"id": "per", "label": "PER", "kind": "ratio",
         "values": [cell("12.5", "Q"), cell("9.5", "Q")]},
        {"id": "ev_ebit", "label": "VE / EBIT", "kind": "ratio",
         "values": [ev("5", "Q"), cell(None, reason="missing_input:ebit")]},
        {"id": "fcf_normalised_yield_adjusted", "label": "Rentabilidad FCF normalizado sobre VE ajustado",
         "kind": "ratio",
         "values": [ev("0.143", "QE", 2023), cell(None, reason="missing_input:cfo")]},
        {"id": "fcf_normalised_yield_conservative",
         "label": "Rentabilidad FCF normalizado sobre VE conservador",
         "kind": "ratio", "values": [ev("0.05", "Q", 2023), cell("0.06", "Q")]}]
    return stub


def test_a_window_cell_says_the_years_it_used_and_a_gap_says_none():
    # a figure with no trace of its years shows the window by name, as ``window_label`` does
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "| ROIC medio | 36,0 % ✓JN (4 años) | 12,0 % ✓ (5 años) |" in lines


def test_a_yield_cell_says_its_fiscal_year_when_it_knows_it_and_a_gap_says_none():
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "| Rentabilidad FCF normalizado sobre VE ajustado | 14,3 % QE (ejercicio 2023) | — [2] |" in lines
    # a figure that does not say its year (one from an older analysis) is shown as it is
    assert ("| Rentabilidad FCF normalizado sobre VE conservador | 5,0 % Q (ejercicio 2023) | 6,0 % Q |"
            in lines)


def test_the_per_of_the_comparison_names_the_year_of_the_earnings_it_rests_on():
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "| PER | 12,5x Q (BPA FY2023) | 9,5x Q (BPA FY2022) |" in lines


def test_the_comparison_says_the_quote_date_and_the_balance_lag_of_each_company():
    lines = compare_tables(windowed_compare_stub())["compare"].splitlines()
    assert "- Cotización de AAA: 2023-12-29" in lines
    assert not any(x.startswith("- Cotización de BBB") for x in lines)  # no quote, nothing to say
    assert ("- AAA: Balance del 2023-12-31 (desfase de 9,5 meses respecto al precio): "
            "VE / EBIT; Rentabilidad FCF normalizado sobre VE ajustado; "
            "Rentabilidad FCF normalizado sobre VE conservador") in lines
    assert not any(x.startswith("- BBB: Balance") for x in lines)  # its EV rows have no value


def test_each_row_of_the_comparison_is_shown_in_its_own_kind():
    ids = {"per": "x", "ev_ebit": "x", "price_book": "x", "net_debt_ebit": "x",
           "interest_cover": "x", "current_ratio": "x", "roic": "%", "cash_conversion": "%",
           "fcf_yield_conservative": "%", "ebit_margin": "%", "revenue_cagr5": "%"}
    stub = {"companies": [{"name": "AAA", "period_end": "2023-12-31", "years_with_data": 3}],
            "rows": [{"id": key, "label": key, "kind": "ratio", "values": [cell("1.5")]}
                     for key in ids], "not_covered": []}
    lines = compare_tables(stub)["compare"].splitlines()
    for key, unit in ids.items():
        shown = "1,5x ✓" if unit == "x" else "150,0 % ✓"
        assert f"| {key} | {shown} |" in lines


def test_a_negative_value_of_a_row_that_is_not_net_debt_keeps_its_sign_and_is_not_net_cash():
    ids = ("per", "ev_ebit", "price_book", "interest_cover", "current_ratio")
    rows = [{"id": key, "label": key, "kind": "ratio", "values": [cell("-1.5")]} for key in ids]
    rows += [{"id": key, "label": key, "kind": "amount", "values": [cell(-5_000_000_000)]}
             for key in ("revenue", "fcf", "ebit")]
    rows.append({"id": "roic", "label": "roic", "kind": "ratio", "values": [cell("-0.015")]})
    stub = {"companies": [{"name": "AAA", "period_end": "2023-12-31", "years_with_data": 3}],
            "rows": rows, "not_covered": []}
    lines = compare_tables(stub)["compare"].splitlines()
    for key in ids:
        assert f"| {key} | -1,5x ✓ |" in lines
    for key in ("revenue", "fcf", "ebit"):
        assert f"| {key} | -5.000,0 ✓ |" in lines
    assert "| roic | -1,5 % ✓ |" in lines
    assert "Caja neta" not in "\n".join(lines)


def test_the_text_of_the_comparison_cannot_close_an_anchor_or_break_a_row():
    stub = compare_stub()
    stub["companies"][0]["name"] = "A\nAA <!-- x"
    stub["not_covered"] = [{"company": "C\nCC <!-- y", "reason": "r\nr <!-- z"}]
    text = compare_tables(stub)["compare"]
    assert "| Cifra | A AA &lt;!-- x (2023-12-31; 3 años) |" in text
    assert "- No cubierta: C CC &lt;!-- y (motivo del motor: `r r &lt;!-- z`)" in text
    assert text.count("<!--") == 2  # the two anchors only


def distinct_latest():
    """Every line with a value of its own, so that a swapped label or unit shows."""
    keys = ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo", "capex",
            "fcf_before_split")
    lines = {k: {"current": cell((i + 1) * 10_000_000), "prior": cell((i + 1) * 5_000_000),
                 "change": cell("0.5")} for i, k in enumerate(keys)}
    for i, k in enumerate(("gross_profit_margin", "ebit_margin", "net_profit_attrib_margin")):
        lines[k] = {"current": cell(f"0.{3 - i}"), "prior": cell(f"0.{3 - i}5")}
    block = {"period": {"months": 3, "start": "2022-07-01", "end": "2022-09-30"},
             "prior_period": {"months": 3, "start": "2021-07-01", "end": "2021-09-30"},
             "lines": lines}
    return {"available": True, "currency": "USD",
            "report": {"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"},
            "quarter": block, "year_to_date": None,
            "ltm": {"period": {"start": "2021-10-01", "end": "2022-09-30"},
                    "lines": {k: cell((i + 1) * 100_000_000) for i, k in enumerate(keys)}}}


def test_every_row_of_the_latest_tables_has_its_label_and_its_unit():
    tables = latest_tables(distinct_latest())
    assert tables["latest_quarter"].splitlines()[3:] == [
        "| Línea | Actual | Año anterior | Variación |",
        "|---|---:|---:|---:|",
        "| Ventas | 10,0 ✓ | 5,0 ✓ | 50,0 % ✓ |",
        "| Beneficio bruto | 20,0 ✓ | 10,0 ✓ | 50,0 % ✓ |",
        "| EBIT | 30,0 ✓ | 15,0 ✓ | 50,0 % ✓ |",
        "| Beneficio atribuible | 40,0 ✓ | 20,0 ✓ | 50,0 % ✓ |",
        "| Caja operativa | 50,0 ✓ | 25,0 ✓ | 50,0 % ✓ |",
        "| Capex | 60,0 ✓ | 30,0 ✓ | 50,0 % ✓ |",
        "| FCF antes de la separación | 70,0 ✓ | 35,0 ✓ | 50,0 % ✓ |",
        "| Margen bruto | 30,0 % ✓ | 35,0 % ✓ |  |",
        "| Margen EBIT | 20,0 % ✓ | 25,0 % ✓ |  |",
        "| Margen neto | 10,0 % ✓ | 15,0 % ✓ |  |",
        "<!-- /valor-table:latest_quarter -->"]
    assert tables["latest_ltm"].splitlines()[3:] == [
        "| Línea | LTM |", "|---|---:|",
        "| Ventas | 100,0 ✓ |", "| Beneficio bruto | 200,0 ✓ |", "| EBIT | 300,0 ✓ |",
        "| Beneficio atribuible | 400,0 ✓ |", "| Caja operativa | 500,0 ✓ |",
        "| Capex | 600,0 ✓ |", "| FCF antes de la separación | 700,0 ✓ |",
        "<!-- /valor-table:latest_ltm -->"]


def test_the_report_of_the_latest_period_is_named_with_dashes_for_what_the_record_lacks():
    stub = distinct_latest()
    stub["report"] = {"form": None, "filing_fp": "Q\n3 <!-- x", "filed": "2022\n-08 <!-- y"}
    caption = latest_tables(stub)["latest_quarter"].splitlines()[1]
    assert caption.endswith("(informe — Q 3 &lt;!-- x, presentado 2022 -08 &lt;!-- y; "
                            "cifras intermedias no auditadas)**")
    stub["report"] = {"form": "10\n-Q <!-- z", "filing_fp": "Q3", "filed": "2022-08-01"}
    assert "(informe 10 -Q &lt;!-- z Q3, presentado 2022-08-01;" in latest_tables(
        stub)["latest_quarter"]


def full_analysis():
    market = {"price": cell("10", "Q"), "market_cap": cell(1_000_000_000, "Q"), "ev": {},
              "ratios": {"per": cell("12.5", "Q"), "ev_ebit": cell("9.5", "Q"),
                         "price_book": cell("1.2", "Q")},
              "yields": analysis_stub()["market"]["yields"]}
    bridge = {name: {str(analysis_stub()["fiscal_years"][-1]): cell(1_000_000)}
              for name in ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops",
                           "associates", "lease_principal", "capex", "result")}
    series = {**metrics_stub()["series"], "fcf_bridge": bridge}  # the bridge comes with the engine's series
    return {**analysis_stub(), "series": series, "market": market, "stability": stability_stub()}


# the tables of a property company only, or of one with parts recorded (the sum of the parts)
PROPERTY_TABLES = ("metrics_bank", "metrics_real_estate", "ffo", "printed_measures", "price_discount",
                   "sum_of_parts")
# the tables only an insurer has
INSURER_TABLES = ("metrics_insurer", "old_standard")


def test_the_tables_come_in_report_order_and_are_the_same_every_time():
    args = (full_analysis(), accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    first, second = report_tables(*args), report_tables(*args)
    assert first == second
    # none is restated here and no override is in force; the stubs leave things unknown (Graham, market)
    general = [n for n in TABLE_ORDER if n not in (*PROPERTY_TABLES, *INSURER_TABLES)]
    assert list(first) == [n for n in general if n not in ("restatements", "overrides")]
    assert list(report_tables(*args[:4], None)) == [
        n for n in general if n not in ("compare", "restatements", "overrides")]
    no_interim = report_tables(args[0], args[1], args[2], {"available": False, "note": "x"}, None)
    assert not any(n.startswith("latest_") for n in no_interim)


def test_the_restatements_come_right_after_the_accounts_when_there_are_any():
    args = (full_analysis(), restated_accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    order = list(report_tables(*args))
    assert order == [n for n in TABLE_ORDER if n not in ("overrides", *PROPERTY_TABLES, *INSURER_TABLES)]
    assert order[order.index("accounts_cf") + 1] == "restatements"


def test_a_judgement_mark_is_printed_beside_the_figure_as_it_comes():
    assert figure(cell(3000000, "✓J"), "millions", Notes()) == "3,0 ✓J"
    assert figure(cell("0.0725", "QJ"), "pct", Notes()) == "7,3 % QJ"


BALANCE_PIN = "\n".join([
    "<!-- valor-table:latest_balance -->",
    "**Balance intermedio del 2026-06-27 (millones de USD; cifras intermedias no auditadas)**",
    "",
    "| Línea | Valor |",
    "|---|---:|",
    "| Deuda financiera | 80,0 ✓ |",
    "| Liquidez | 50,0 ✓ |",
    "| Deuda financiera neta | 30,0 ✓ |",
    "| Ratio corriente | 1,4x ✓ |",
    "| Activo total | 900,0 ✓ |",
    "<!-- /valor-table:latest_balance -->"])
LTM_MARKET_PIN = "\n".join([
    "<!-- valor-table:latest_market -->",
    "**Ratios a precio de hoy sobre los últimos doce meses (USD)**",
    "",
    "| Ratio | Valor |",
    "|---|---:|",
    "| Acciones (M) | 100,0 ✓ |",
    "| Capitalización (M) | 1.000,0 Q |",
    "| PER (últimos doce meses) | 12,5x Q |",
    "| VE ajustado, balance intermedio (M) | 1.030,0 QJ |",
    "| VE / EBIT (últimos doce meses) | 9,5x QJ |",
    "| VE con arrendamientos, balance intermedio (M) | 1.060,0 QJ |",
    "| Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses) | 5,0 % QJ |",
    "",
    "- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente",
    "- Acciones: recuento de la portada del 2026-07-17",
    "- Balance del 2026-06-27 (desfase de 3,8 meses respecto al precio): "
    "VE ajustado, balance intermedio (M); "
    "VE / EBIT (últimos doce meses); VE con arrendamientos, balance intermedio (M); "
    "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)",
    "<!-- /valor-table:latest_market -->"])


def test_the_interim_balance_and_the_ltm_ratios_are_two_tables_after_the_ltm_flows():
    tables = latest_market_tables(latest_stub(), market_world())
    assert list(tables) == ["latest_balance", "latest_market"]
    assert tables["latest_balance"] == BALANCE_PIN
    assert tables["latest_market"] == LTM_MARKET_PIN
    order = list(TABLE_ORDER)
    assert order[order.index("latest_ltm") + 1:order.index("latest_ltm") + 3] == [
        "latest_balance", "latest_market"]
    assert latest_market_tables({"available": False, "note": "no interim"}, market_world()) == {}


def test_without_a_cover_share_count_no_count_date_is_printed():
    latest = latest_stub()
    latest["market"]["shares"] = cell(None, "—", "cover_share_count_not_available")
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert "Acciones: recuento" not in text
    assert "None" not in text


def test_a_negative_interim_net_debt_is_net_cash():
    latest = latest_stub()
    latest["balance_sheet"]["net_debt"] = cell(-10_000_000)
    assert "| Deuda financiera neta | Caja neta 10,0 ✓ |" in latest_market_tables(
        latest, market_world())["latest_balance"]


def test_without_an_interim_balance_sheet_every_row_is_a_gap_with_the_one_reason():
    latest = latest_stub()
    latest["balance_sheet"] = {"date": "2026-06-27", "reason": "no_interim_balance_sheet"}
    text = latest_market_tables(latest, market_world())["latest_balance"]
    rows = [x for x in text.splitlines() if x.startswith("| ") and "Línea" not in x]
    assert len(rows) == 5 and all(x.endswith("| — [1] |") for x in rows)
    assert text.count("- [1] no hay balance intermedio posterior al último informe anual") == 1
    assert "[2]" not in text


def test_an_ev_that_is_a_gap_makes_its_ratios_gaps_and_leaves_no_balance_line():
    latest = latest_stub()
    gap = cell(None, reason="missing_input:marketable_current@interim")
    latest["market"].update(adjusted_ev=gap, ev_ebit_ltm=gap, ev_with_leases=gap, fcf_yield_ltm=gap)
    text = latest_market_tables(latest, market_world())["latest_market"]
    for label in ("VE ajustado, balance intermedio (M)", "VE / EBIT (últimos doce meses)",
                  "VE con arrendamientos, balance intermedio (M)",
                  "Rentabilidad FCF antes de la separación sobre VE con arrendamientos (últimos doce meses)"):
        assert f"| {label} | — [1] |" in text
    assert "- [1] falta «Valores negociables, corrientes» del balance intermedio" in text
    assert "| Capitalización (M) | 1.000,0 Q |" in text and "Balance del" not in text


def test_a_price_older_than_the_interim_balance_is_said_under_the_ltm_ratios():
    latest = latest_stub()
    latest["market"]["adjusted_ev"] = interim_cell(1_030_000_000) | {"notes": ["price_before_balance"]}
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert ("- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente; "
            "el precio es anterior al balance") in text


def test_the_ltm_ratios_say_when_the_latest_filing_is_not_in_the_data_yet():
    latest = latest_stub()
    latest["xbrl_lag"] = {"form": "10-Q", "filed": "2026-08-01"}
    assert "- Datos pendientes: el 10-Q presentado el 2026-08-01 aún no está en los datos XBRL" in (
        latest_market_tables(latest, market_world())["latest_market"])


OFFICIAL_SHARES = {"value": "137640289", "status": "pdf_checked_partial", "mark": "P½J",
                   "detail": {"as_of": "2026-08-31", "source": "annual_report_pdf", "pdf_sha256": "ab" * 32,
                              "pdf_page": 345, "share_count_id": 1}}


def test_the_market_table_says_where_an_official_count_comes_from():
    analysis = market_world()
    analysis["market"]["shares"] = OFFICIAL_SHARES
    text = market_table(analysis)
    assert ("- Acciones: recuento a 2026-08-31, leído en el informe publicado por la empresa (PDF, p. 345; "
            "número de acciones leído por el analista, juicio J)") in text
    assert "informe anual" not in text  # the count may come from an interim report


def test_the_latest_market_table_does_not_call_an_annual_report_count_a_cover_one():
    latest = latest_stub()
    latest["market"]["shares"] = OFFICIAL_SHARES
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert "de la portada" not in text and "recuento a 2026-08-31, leído en el informe publicado" in text


def test_the_solidity_table_shows_the_net_float_variant_for_a_company_with_client_funds():
    stub = metrics_stub()
    stub["series"]["solidity"]["client_float"] = {"2023": cell(-2_984_000)}
    solidity = metrics_tables(stub)["metrics_solidity"]
    assert "| Float neto (fondos de clientes − obligaciones) | -3,0 ✓ |" in solidity


def analysis_with_float():
    analysis = analysis_stub()
    analysis["series"]["solidity"]["client_float"] = {"2023": cell(-5)}
    return analysis


def test_the_net_float_variant_is_absent_without_a_client_funds_line_and_never_in_the_summary():
    stub = metrics_stub()
    assert "Float neto" not in metrics_tables(stub)["metrics_solidity"]
    stub["series"]["solidity"]["client_float"] = {
        "2023": cell(None, reason="missing_input:client_funds_assets@2023")}
    assert "Float neto" not in metrics_tables(stub)["metrics_solidity"]
    assert "Float neto" not in summary_figures(analysis_with_float())


def test_net_debt_carries_a_footnote_on_the_client_funds_only_for_a_company_with_them():
    note = ("Deuda neta y VE: los fondos de clientes restringidos quedan fuera de la caja; el motor no "
            "separa la caja ligada al float pero no restringida, así que la caja que se resta puede "
            "incluirla")
    plain, analysis = metrics_stub(), analysis_stub()
    assert note not in metrics_tables(plain)["metrics_solidity"]
    assert note not in summary_figures(analysis)
    with_funds = metrics_stub()
    with_funds["series"]["solidity"]["client_float"] = {"2023": cell(-5_000_000)}
    assert f"\n- {note}\n" in metrics_tables(with_funds)["metrics_solidity"]
    analysis = analysis_with_float()
    assert f"\n- {note}\n" in summary_figures(analysis)
    assert note not in metrics_tables(with_funds)["metrics_cash"]


def test_the_hand_price_line_names_the_source_the_person_said_they_read():
    analysis = analysis_stub()
    analysis["xbrl_lag"] = None
    analysis["market"] = {
        "quote": {"price_date": "2026-10-20"},
        "price": cell("10", "Q") | {"notes": ["price_given_by_hand", "price_not_checked"],
                                    "detail": {"read_from": "Google Finance (cierre)"}}}
    assert ("- Precio: cotización del 2026-10-20; precio dado a mano; sin contrastar con otra fuente; "
            "fuente indicada al darlo: Google Finance (cierre)") in _price_lines(analysis)
    del analysis["market"]["price"]["detail"]
    assert all("fuente indicada" not in line for line in _price_lines(analysis))


def _price_lines(analysis):
    from valor.report import _price_line
    return [f"- {line}" for line in _price_line(analysis, [])]


def test_the_footnote_also_covers_the_ev_of_the_market_table():
    analysis = market_world()
    assert "Deuda neta y VE:" not in market_table(analysis)
    analysis["series"]["solidity"] = {"client_float": {"2023": cell(-5)}}
    assert "\n- Deuda neta y VE: los fondos de clientes restringidos" in market_table(analysis)


ONLY_ASSETS = {"2023": cell(None, reason="missing_input:client_funds_obligations@2023")}


def test_a_company_with_only_the_assets_line_gets_the_note_and_a_net_float_that_is_no_lo_se():
    stub = metrics_stub()
    stub["series"]["solidity"]["client_float"] = ONLY_ASSETS
    solidity = metrics_tables(stub)["metrics_solidity"]
    assert "Deuda neta y VE: los fondos de clientes restringidos" in solidity
    assert "| Float neto" not in solidity  # no figure in any year: named below with its reason
    assert any(line.endswith("Float neto (fondos de clientes − obligaciones)") and "de 2023" in line
               for line in omitted_lines(solidity))
    assert "las obligaciones con clientes no constan: el float neto es «no lo sé»" in solidity
    analysis = analysis_stub()
    analysis["series"]["solidity"]["client_float"] = ONLY_ASSETS
    assert "Deuda neta y VE:" in summary_figures(analysis)


def test_a_company_without_either_line_has_no_float_row_note_or_gap_line():
    stub = metrics_stub()
    stub["series"]["solidity"]["client_float"] = {
        "2023": cell(None, reason="missing_input:client_funds_assets@2023")}
    solidity = metrics_tables(stub)["metrics_solidity"]
    assert "Float neto" not in solidity and "Deuda neta y VE" not in solidity


def test_a_gap_of_the_net_float_reaches_lo_que_no_se():
    from valor.report import unknowns_tables

    analysis = {"series": {"solidity": {"client_float": ONLY_ASSETS}}, "averages": {}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert "Float neto (fondos de clientes − obligaciones)" in block


def test_the_market_table_skips_the_simple_yields_the_engine_now_adds():
    stub = market_world()
    stub["market"]["yields"]["fcf_simple_yield_adjusted_last5"] = cell("0.05", "QJ")
    stub["market"]["yields"]["fcf_simple_yield_conservative_last5"] = cell("0.04", "Q")
    text = market_table(stub)
    assert "simple" not in text and "QJ" not in text


@pytest.mark.parametrize(("key", "label"), [
    ("fcf_yield_adjusted_last5", "Rentabilidad FCF de caja sobre VE ajustado (5 años)"),
    ("fcf_yield_adjusted_with_leases_last5",
     "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años)"),
    ("fcf_yield_adjusted_own_cash_last5", "Rentabilidad FCF de caja sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_adjusted_last5", "Rentabilidad FCF simple sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_conservative_last5", "Rentabilidad FCF simple sobre VE conservador (5 años)"),
    ("fcf_simple_yield_adjusted_own_cash_last5", "Rentabilidad FCF simple sobre VE ajustado (5 años)"),
    ("fcf_simple_yield_conservative_own_cash_last5",
     "Rentabilidad FCF simple sobre VE conservador (5 años)"),
])
def test_the_label_of_every_yield_key_the_engine_writes_exists(key, label):
    assert _yield_label(key, None) == label


def test_a_simple_yield_that_crosses_asc606_adds_no_basis_line_to_the_market_table():
    stub = market_world()
    stub["market"]["yields"] = {k: v | {"detail": v["detail"] | {"years_used": [2021, 2022]}}
                                for k, v in stub["market"]["yields"].items() if v["value"] is not None}
    before = market_table(stub)
    assert ASC606_NOTE not in before
    stub["market"]["yields"]["fcf_simple_yield_adjusted_last5"] = stub["market"]["yields"][
        "fcf_yield_adjusted_last5"] | {"detail": {"years_used": [2016, 2017, 2018, 2019, 2020]}}
    assert market_table(stub) == before  # a row the table does not print adds nothing to its notes


def test_the_normalised_rows_keep_a_negative_sign_and_say_their_year():
    rows = [{"id": "fcf_normalised", "label": "FCF normalizado del año", "kind": "amount",
             "values": [cell(-5_000_000_000, "QE")]},
            {"id": "fcf_normalised_yield_conservative",
             "label": "Rentabilidad FCF normalizado sobre VE conservador", "kind": "ratio",
             "values": [cell("-0.015", "Q") | {"detail": {"fiscal_year": 2022}}]}]
    stub = {"companies": [{"name": "AAA", "period_end": "2023-12-31", "years_with_data": 3}],
            "rows": rows, "not_covered": []}
    lines = compare_tables(stub)["compare"].splitlines()
    assert "| FCF normalizado del año | -5.000,0 QE |" in lines
    assert "| Rentabilidad FCF normalizado sobre VE conservador | -1,5 % Q (ejercicio 2022) |" in lines


def test_a_company_with_client_funds_keeps_its_line_beside_the_normalised_yields():
    stub = windowed_compare_stub()
    stub["companies"][0]["client_funds"] = True
    lines = compare_tables(stub)["compare"].splitlines()
    assert any(x.startswith("- Con fondos de clientes: AAA; su caja incluye dinero de clientes")
               for x in lines)
    assert "| Rentabilidad FCF normalizado sobre VE ajustado | 14,3 % QE (ejercicio 2023) | — [2] |" in lines


DEBT_DATE = ("- Acciones a 2026-08-31 con deuda a 2025-12-31: si entre medias entró dinero por acciones "
             "nuevas, el VE lo exagera")


def dated_world(shares, balance="2025-12-31"):
    analysis = market_world()
    analysis["market"]["shares"] = shares
    analysis["latest_balance"] = {"fiscal_year": 2025, "period_end": balance}
    return analysis


def test_a_recorded_count_after_the_balance_is_said_once_under_the_ratios_on_ev():
    text = market_table(dated_world(OFFICIAL_SHARES))
    assert text.splitlines().count(DEBT_DATE) == 1


@pytest.mark.parametrize("shares,balance", [
    (OFFICIAL_SHARES, "2026-08-31"),  # the count is not after the balance
    ({"value": "5", "detail": {"as_of": "2026-08-31"}}, "2025-12-31"),  # the cover's count
])
def test_the_dates_of_count_and_debt_are_said_only_of_a_later_recorded_count(shares, balance):
    assert "con deuda a" not in market_table(dated_world(shares, balance))


def test_the_dates_of_count_and_debt_need_a_figure_built_on_ev():
    analysis = dated_world(OFFICIAL_SHARES)
    analysis["market"]["ev"] = {"adjusted": cell(None, reason="missing_input:price")}
    analysis["market"]["yields"] = {}
    analysis["market"]["ratios"]["ev_ebit"] = cell(None, reason="missing_input:price")
    assert "con deuda a" not in market_table(analysis)


def solidity_of(gaps, **values):
    """The solidity table of a stub whose rows are all without a figure, for ``gaps``, but ``values``."""
    stub = metrics_stub()
    rows = stub["series"]["solidity"]
    for key in rows:
        rows[key] = {"2023": cell(values[key]) if key in values
                     else cell(None, reason=gaps.get(key, "not_tagged"))}
    return metrics_tables(stub)["metrics_solidity"]


def omitted_lines(text):
    return [line for line in text.splitlines() if line.startswith("- Sin dato en ningún año")]


def said(code):
    return reasons.cell_sentence(code)


def test_a_metric_row_with_no_figure_in_any_year_leaves_the_table_and_is_named_under_its_reason():
    text = solidity_of({"current_ratio": "ambiguous_concept"}, net_debt_ebit="1.25")
    assert "| Deuda neta / EBIT | 1,3x ✓ |" in text
    assert "| —" not in text and "[1]" not in text
    plain, other = omitted_lines(text)  # one line per reason, the reason first; none is dropped as plain
    assert plain.startswith(f"- Sin dato en ningún año ({said('not_tagged')}): Deuda financiera; Liquidez; ")
    assert other == f"- Sin dato en ningún año ({said('ambiguous_concept')}): Ratio corriente"


def test_the_rows_of_one_reason_are_named_once_under_it():
    text = solidity_of({})
    (line,) = omitted_lines(text)
    assert text.count(said("not_tagged")) == 1 and "; Ratio corriente" in line


def test_a_row_with_two_reasons_says_the_years_of_each():
    stub = metrics_stub()
    stub["fiscal_years"] = [2019, 2020, 2021]
    codes = {"2019": "no_filing_for_year", "2020": "not_tagged", "2021": "not_tagged"}
    rows = stub["series"]["solidity"]
    for key in rows:
        rows[key] = {y: cell(None, reason=code) for y, code in codes.items()}
    (line,) = omitted_lines(metrics_tables(stub)["metrics_solidity"])
    assert line.startswith(f"- Sin dato en ningún año (en 2019, {said('no_filing_for_year')}; "
                           f"en 2020-2021, {said('not_tagged')}): ")


def test_a_row_without_a_reason_is_named_without_one():
    stub = metrics_stub()
    rows = stub["series"]["solidity"]
    for key in rows:
        rows[key] = {}
    (line,) = omitted_lines(metrics_tables(stub)["metrics_solidity"])
    assert line.startswith("- Sin dato en ningún año: Deuda financiera; ")


def test_a_metric_table_left_without_rows_prints_its_title_and_lines_and_no_header():
    text = solidity_of({})
    assert "**Solidez" in text and f"({said('not_tagged')}): Deuda financiera; " in text
    assert "| Métrica |" not in text and "|---" not in text


def test_a_metric_row_empty_for_short_history_leaves_even_when_no_row_is_left():
    gaps = dict.fromkeys(metrics_stub()["series"]["solidity"], "insufficient_history:eps_cagr10")
    text = solidity_of(gaps)
    assert "- Sin datos por historia corta (1 ejercicio guardado): Deuda financiera; " in text
    assert "| Métrica |" not in text and "Sin dato en ningún año" not in text


def stability_of(**parts):
    """The stability table with a figure in the rows named, and nothing not tagged in the others."""
    gap = cell(None, reason="not_tagged")
    some = {"stdev": cell("0.1"), "min": cell("0.1"), "max": cell("0.2")}
    rows = {key: some if parts.get(key) else dict.fromkeys(some, gap)
            for key in ("revenue_growth", "ebit_margin", "roic")}
    return stability_table({"stability": rows, "series": {}})


def test_the_stability_table_drops_a_row_with_no_figure_and_names_it():
    text = stability_of(revenue_growth=True)
    assert "| Margen EBIT" not in text
    assert f"- Sin dato en ningún año ({said('not_tagged')}): Margen EBIT; ROIC" in text
    assert "Desviación típica muestral" in text


def test_a_stability_table_with_no_row_says_nothing_of_the_deviation():
    assert "Desviación típica muestral" not in stability_of()


def test_the_untagged_leases_are_said_apart_from_the_other_assumed_zeros():
    notes = Notes()
    assert figure(zero_cell("st_debt", "lease_current", "lease_noncurrent"), "millions", notes) == (
        "0,0 ✓J [1] [2]")
    assert notes.items == ["tratada como 0: Deuda financiera a corto plazo", lease_zeros("2023")]


@pytest.mark.parametrize("zeros", [
    ["assumed_zero:lease_current@2023"],  # the other lease line is tagged
    ["assumed_zero:lease_current@2022", "assumed_zero:lease_noncurrent@2023"],  # in no year both
])
def test_a_company_that_tags_one_lease_line_is_not_said_to_tag_none(zeros):
    notes = Notes()
    figure(cell("5", "✓J") | {"notes": zeros}, "plain", notes)
    assert len(notes.items) == 1 and notes.items[0].startswith("tratada como 0: Pasivos por arrendamiento")


def test_leases_that_are_inside_the_debt_are_not_said_to_be_missing():
    notes = Notes()
    cell_ = zero_cell("lease_current", "lease_noncurrent")
    cell_["notes"] = [*cell_["notes"], "leases_inside_debt"]
    figure(cell_, "millions", notes)
    assert not [n for n in notes.items if "partida de arrendamientos" in n]


def test_the_years_with_no_lease_line_are_said_and_no_other():
    notes = Notes()
    for year in (2019, 2017, 2018):
        figure(cell(0, "✓J") | {"notes": [f"assumed_zero:{line}@{year}"
                                          for line in ("lease_current", "lease_noncurrent")]},
               "millions", notes)
    assert notes.items == [lease_zeros("2017-2019")]


def test_a_year_with_one_lease_line_still_names_it_beside_the_years_with_none():
    notes = Notes()
    figure(cell("5", "✓J") | {"notes": ["assumed_zero:lease_current@2022",
                                        "assumed_zero:lease_current@2023",
                                        "assumed_zero:lease_noncurrent@2023"]}, "plain", notes)
    assert notes.items[0].startswith("tratada como 0: Pasivos por arrendamiento corrientes")
    assert notes.items[1] == lease_zeros("2023") and len(notes.items) == 2


def test_the_leases_of_the_interim_balance_are_said_of_it():
    notes = Notes()
    figure(cell(0, "✓J") | {"notes": ["assumed_zero:lease_current@interim",
                                      "assumed_zero:lease_noncurrent@interim"]}, "millions", notes)
    assert notes.items == [lease_zeros("el balance intermedio")]


def key_world(shares):
    analysis = summary_stub()
    analysis["market"]["shares"] = shares
    analysis["latest_balance"] = {"fiscal_year": 2023, "period_end": "2025-12-31"}
    return analysis


def test_the_first_page_says_once_that_its_yields_on_ev_set_a_later_count_against_the_debt():
    page = summary_figures(key_world(OFFICIAL_SHARES))
    said = DEBT_DATE[2].lower() + DEBT_DATE[3:]
    (number,) = re.findall(rf"- \[(\d+)\] {re.escape(said)}$", page, re.MULTILINE)
    yields = [line for line in page.splitlines() if line.startswith("| Rentabilidad FCF")]
    assert len(yields) == 2
    with_figure, gap = yields  # only the one with a figure has two dates to speak of
    assert f"[{number}]" in with_figure and f"[{number}]" not in gap
    assert f"[{number}]" not in "".join(line for line in page.splitlines()
                                        if line.startswith("| ") and line != with_figure)


def test_the_first_page_says_nothing_of_a_cover_count():
    assert "con deuda a" not in summary_figures(key_world({"value": "5", "detail": {"as_of": "2026-08-31"}}))


def test_the_latest_market_table_says_the_dates_of_count_and_interim_debt():
    latest = latest_stub()
    latest["market"]["shares"] = OFFICIAL_SHARES
    text = latest_market_tables(latest, market_world())["latest_market"]
    assert text.splitlines().count(DEBT_DATE.replace("2025-12-31", "2026-06-27")) == 1
    latest["balance_sheet"]["date"] = "2026-08-31"
    assert "con deuda a" not in latest_market_tables(latest, market_world())["latest_market"]


def test_a_year_of_growth_missing_across_a_change_is_named_in_spanish():
    gap = cell(None, reason="missing_input:revenue_yoy@2023(accounting_break_perimeter:2023)")
    stub = {**analysis_stub(), "stability": {**stability_stub(),
                                             "revenue_growth": {k: gap for k in ("stdev", "min", "max")}}}
    text = stability_table(stub)
    assert "Ventas, variación anual" in text and "revenue_yoy" not in text
