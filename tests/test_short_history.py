from test_report import analysis_stub, cell, metrics_stub, stability_stub

from valor import reasons
from valor.report import (
    SHORT_HISTORY_LINE,
    history_years_text,
    metrics_tables,
    short_history,
    stability_table,
)

SHORT = "insufficient_history:needs_3_values"
MEANINGLESS = "insufficient_history:needs_3_meaningful_values"


def with_short_row(group, key):
    stub = metrics_stub()
    stub["fiscal_years"] = [2023, 2024]
    for k, series in stub["series"][group].items():
        stub["series"][group][k] = {"2023": series.get("2023"),
                                    "2024": series.get("2024") or series.get("2023")}
    stub["series"][group][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    stub["history"] = {"first_year": 2021, "years_with_data": 4}
    return stub


def test_a_row_empty_for_short_history_leaves_the_table_and_the_closing_line_says_so():
    stub = with_short_row("growth", "revenue_cagr10")
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años |" not in text
    assert "[1]" not in text  # the dropped row leaves no footnote behind
    assert "- Sin datos por historia corta (4 ejercicios guardados): Ventas, CAGR 10 años" in text


def test_the_closing_line_names_every_dropped_row_in_table_order_joined_by_semicolons():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["eps_diluted_cagr10"] = {"2023": cell(None, reason=SHORT),
                                                      "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert ("- Sin datos por historia corta (4 ejercicios guardados): Ventas, CAGR 10 años; "
            "BPA diluido, CAGR 10 años") in text


def test_a_row_empty_for_another_reason_leaves_under_its_own_reason_not_the_short_history():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["revenue_cagr5"] = {"2023": cell(None, reason="cagr_end_not_positive"),
                                                 "2024": cell(None, reason="cagr_end_not_positive")}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 5 años" not in text
    why = reasons.cell_sentence("cagr_end_not_positive")
    assert f"- Sin dato en ningún año ({why}): Ventas, CAGR 5 años" in text
    assert "Sin datos por historia corta (4 ejercicios guardados): Ventas, CAGR 10 años" in text
    short_line = text.split("Sin datos por historia corta")[1].splitlines()[0]
    assert "CAGR 5 años" not in short_line


def test_a_row_with_one_value_stays_even_if_the_rest_is_short_history():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["revenue_cagr10"]["2024"] = cell("0.05")
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años | — [1] | 5,0 % ✓ |" in text
    assert "Sin datos por historia corta" not in text


def test_a_cell_that_is_not_there_is_no_proof_of_short_history():
    assert short_history([cell(None, reason=SHORT), None]) is False
    assert short_history([]) is False
    assert short_history([cell(None, reason=SHORT), cell(None, reason=SHORT)]) is True
    assert short_history([cell(None, reason="not_tagged")]) is False


def test_a_table_whose_every_row_is_short_history_names_them_all_and_prints_no_header():
    stub = with_short_row("growth", "revenue_cagr10")
    for key in stub["series"]["growth"]:
        stub["series"]["growth"][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Métrica |" not in text
    (line,) = [x for x in text.splitlines() if x.startswith("- Sin datos por historia corta (4 ejercicios")]
    assert "Ventas, CAGR 10 años" in line and "BPA diluido, CAGR 3 años" in line


def test_the_history_is_said_in_exercises_with_its_singular():
    def said(n):
        return history_years_text({"history": {"years_with_data": n}, "fiscal_years": [2023]})

    assert said(1) == "1 ejercicio guardado"
    assert said(4) == "4 ejercicios guardados"
    assert history_years_text({"fiscal_years": [2022, 2023]}) == "2 ejercicios guardados"
    assert SHORT_HISTORY_LINE == "Sin datos por historia corta ({years}): {rows}"


def test_the_stability_row_with_three_short_cells_leaves_and_is_named():
    analysis = {**analysis_stub(), "stability": stability_stub(),
                "history": {"first_year": 2020, "years_with_data": 4}}
    text = stability_table(analysis)
    assert "| ROIC |" not in text
    assert "- Sin datos por historia corta (4 ejercicios guardados): ROIC" in text
    assert "| Crecimiento de ventas | 5,2 % ✓ |" in text


def test_a_row_short_of_meaningful_years_is_not_said_to_be_short_of_history():
    assert short_history([cell(None, reason=MEANINGLESS)] * 3) is False
    assert short_history([cell(None, reason="insufficient_history:needs_3_meaningful_years")]) is False
    analysis = {**analysis_stub(), "history": {"first_year": 2014, "years_with_data": 10},
                "stability": {**stability_stub(), "roic": {part: cell(None, reason=MEANINGLESS)
                                                           for part in ("stdev", "min", "max")}}}
    text = stability_table(analysis)
    assert "| ROIC |" not in text
    assert f"- Sin dato en ningún año ({reasons.cell_text(MEANINGLESS)[0]}): ROIC" in text
    assert "Sin datos por historia corta" not in text


def test_a_stability_table_whose_three_rows_are_short_names_them_all():
    short = {part: cell(None, reason=SHORT) for part in ("stdev", "min", "max")}
    analysis = {**analysis_stub(), "history": {"years_with_data": 2},
                "stability": {"revenue_growth": short, "ebit_margin": short, "roic": short}}
    text = stability_table(analysis)
    assert "| Métrica |" not in text and "Desviación típica muestral" not in text
    said = "- Sin datos por historia corta (2 ejercicios guardados): Crecimiento de ventas; Margen EBIT; ROIC"
    assert said in text


def test_the_stability_row_dropped_leaves_no_footnote():
    analysis = {**analysis_stub(), "stability": stability_stub(),
                "history": {"years_with_data": 4}}
    assert "[1]" not in stability_table(analysis)


def test_a_table_with_a_single_row_alive_still_drops_the_others():
    stub = with_short_row("growth", "revenue_cagr10")
    for key in stub["series"]["growth"]:
        if key != "revenue_cagr5":
            stub["series"]["growth"][key] = {"2023": cell(None, reason=SHORT),
                                             "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 5 años |" in text and "| Ventas, CAGR 10 años |" not in text
    assert "Sin datos por historia corta (4 ejercicios guardados): " in text


def test_the_closing_line_comes_before_the_accounting_basis_lines():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["fiscal_years"] = [2017, 2018]
    for series in stub["series"]["growth"].values():
        series["2017"], series["2018"] = series.pop("2023"), series.pop("2024")
    text = metrics_tables(stub)["metrics_growth"]
    assert "ASC 606" in text
    assert text.index("Sin datos por historia corta") < text.index("ASC 606")
