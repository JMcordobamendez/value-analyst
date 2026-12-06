from test_report import analysis_stub, cell, metrics_stub, stability_stub

from valor.report import (
    SHORT_HISTORY_LINE,
    history_years_text,
    metrics_tables,
    short_history,
    stability_table,
)

SHORT = "insufficient_history:needs_3_meaningful_years"


def with_short_row(group, key, **extra):
    stub = metrics_stub()
    stub["fiscal_years"] = [2023, 2024]
    for k, series in stub["series"][group].items():
        stub["series"][group][k] = {"2023": series.get("2023"),
                                    "2024": series.get("2024") or series.get("2023")}
    stub["series"][group][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    stub["history"] = {"first_year": 2021, "years_with_data": 4}
    return {**stub, **extra}


def test_a_row_empty_for_short_history_leaves_the_table_and_the_closing_line_says_so():
    stub = with_short_row("growth", "revenue_cagr10")
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años |" not in text
    assert "- Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años" in text


def test_the_closing_line_names_every_dropped_row_in_table_order_joined_by_semicolons():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["eps_diluted_cagr10"] = {"2023": cell(None, reason=SHORT),
                                                      "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert ("- Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años; "
            "BPA, CAGR 10 años") in text


def test_a_row_empty_for_another_reason_stays():
    stub = with_short_row("growth", "revenue_cagr10")
    stub["series"]["growth"]["revenue_cagr5"] = {"2023": cell(None, reason="cagr_end_not_positive"),
                                                 "2024": cell(None, reason="cagr_end_not_positive")}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 5 años | — [1] | — [1] |" in text
    assert "Sin datos por historia corta (4 ejercicios): Ventas, CAGR 10 años" in text
    assert "CAGR 5 años" not in text.split("Sin datos por historia corta")[1]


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


def test_a_table_whose_every_row_is_short_history_keeps_its_rows():
    stub = with_short_row("growth", "revenue_cagr10")
    for key in stub["series"]["growth"]:
        stub["series"]["growth"][key] = {"2023": cell(None, reason=SHORT), "2024": cell(None, reason=SHORT)}
    text = metrics_tables(stub)["metrics_growth"]
    assert "| Ventas, CAGR 10 años |" in text and "Sin datos por historia corta" not in text


def test_the_history_is_said_in_exercises_with_its_singular():
    assert history_years_text({"history": {"years_with_data": 1}, "fiscal_years": [2023]}) == "1 ejercicio"
    assert history_years_text({"history": {"years_with_data": 4}, "fiscal_years": [2023]}) == "4 ejercicios"
    assert history_years_text({"fiscal_years": [2022, 2023]}) == "2 ejercicios"
    assert SHORT_HISTORY_LINE == "Sin datos por historia corta ({years}): {rows}"


def test_the_stability_row_with_three_short_cells_leaves_and_is_named():
    analysis = {**analysis_stub(), "stability": stability_stub(),
                "history": {"first_year": 2020, "years_with_data": 4}}
    text = stability_table(analysis)
    assert "| ROIC |" not in text
    assert "- Sin datos por historia corta (4 ejercicios): ROIC" in text
    assert "| Crecimiento de ventas | 5,2 % ✓ |" in text
