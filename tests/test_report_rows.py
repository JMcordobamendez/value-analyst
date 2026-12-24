from decimal import Decimal as D

from test_report import ASC606_LINE, analysis_stub, cell, market_world, metrics_stub, stability_stub

from valor import keyfigures as kf
from valor.report import market_table, metrics_tables, note_yields, stability_table, summary_figures

GAP = "missing_input:interest_expense_debt@2023(note_only)"


def test_the_growth_table_has_the_three_year_rows_before_the_five_year_ones():
    text = metrics_tables(metrics_stub())["metrics_growth"]
    rows = [line.split(" | ")[0].lstrip("| ") for line in text.splitlines() if line.startswith("| ")]
    assert rows.index("Ventas, CAGR 3 años") < rows.index("Ventas, CAGR 5 años")
    assert rows.index("BPA diluido, CAGR 3 años") < rows.index("BPA diluido, CAGR 5 años")


def test_the_cash_table_has_the_simple_fcf_before_leases_right_after_the_simple_fcf():
    text = metrics_tables(metrics_stub())["metrics_cash"]
    rows = [line.split(" | ")[0].lstrip("| ") for line in text.splitlines() if line.startswith("| ")]
    assert rows.index("FCF simple antes de arrendamientos") == rows.index("FCF simple") + 1


def test_the_paid_interest_cover_row_shows_only_when_todays_cover_misses_a_year():
    stub = metrics_stub()
    stub["fiscal_years"] = [2022, 2023]
    for key in stub["series"]["solidity"]:
        stub["series"]["solidity"][key] = {"2022": cell("2.5"), "2023": cell("2.5")}
    stub["series"]["solidity"]["interest_cover_paid"] = {"2022": cell("7", "✓J"),
                                                          "2023": cell("8", "✓J")}
    assert "sobre intereses pagados" not in metrics_tables(stub)["metrics_solidity"]
    stub["series"]["solidity"]["interest_cover"]["2022"] = cell(None, reason=GAP)
    text = metrics_tables(stub)["metrics_solidity"]
    assert "| Cobertura de intereses (sobre intereses pagados) | 7,0x ✓J | 8,0x ✓J |" in text
    assert f"- {kf.INTEREST_PAID_BASE}" in text


def test_a_company_whose_series_has_no_paid_cover_shows_no_row_and_no_error():
    stub = metrics_stub()
    stub["series"]["solidity"]["interest_cover"]["2023"] = cell(None, reason=GAP)
    assert "sobre intereses pagados" not in metrics_tables(stub)["metrics_solidity"]


def simple_world(adjusted=None, conservative=None, funds=False):
    analysis = market_world()
    yields = analysis["market"]["yields"]
    yields["fcf_simple_yield_adjusted_last5"] = (
        cell("0.05", "QJ") | {"detail": {"years_used": [2022, 2023]}})
    yields["fcf_simple_yield_conservative_last5"] = cell("0.04", "Q") | {"detail": {"years_used": [2023]}}
    no_dep = cell(None, reason="missing_input:dep_ppe@2024(note_only)")
    if adjusted:
        yields["fcf_yield_adjusted_last5"] = no_dep
    if conservative:
        yields["fcf_yield_conservative_last5"] = no_dep
    if funds:
        analysis["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    return analysis


def test_the_simple_yields_are_absent_from_the_market_table_while_todays_have_a_value():
    assert "simple" not in market_table(simple_world())


def test_the_simple_adjusted_yield_shows_alone_when_only_todays_adjusted_is_missing():
    text = market_table(simple_world(adjusted=True))
    assert "| Rentabilidad FCF simple sobre VE ajustado (2 años) | 5,0 % QJ [" in text
    assert "Rentabilidad FCF simple sobre VE conservador" not in text
    assert ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, sin "
            "estimar el capex de mantenimiento: se muestra porque el FCF de caja no está disponible "
            "(falta «Depreciación del inmovilizado material»") in text


def test_the_simple_conservative_yield_shows_when_only_the_conservative_one_is_missing():
    text = market_table(simple_world(conservative=True))
    assert "| Rentabilidad FCF simple sobre VE conservador (1 año) | 4,0 % Q [" in text
    assert "Rentabilidad FCF simple sobre VE ajustado" not in text


def test_no_simple_row_when_the_simple_yield_has_no_value_either():
    """A company with no stored quote: every yield is a gap, and «se usa» would be said of nothing."""
    analysis = simple_world(adjusted=True, conservative=True)
    for key in ("fcf_simple_yield_adjusted_last5", "fcf_simple_yield_conservative_last5"):
        analysis["market"]["yields"][key] = cell(None, reason="missing_input:price(quote_not_stored)")
    text = market_table(analysis)
    assert "simple" not in text and "se muestra porque" not in text


def test_a_simple_yield_is_in_the_note_only_when_the_table_draws_it():
    plain, drawn = simple_world(), simple_world(adjusted=True)
    assert [k for k in note_yields(plain["market"]["yields"]) if "simple" in k] == []
    assert [k for k in note_yields(drawn["market"]["yields"]) if "simple" in k] == [
        "fcf_simple_yield_adjusted_last5"]


def test_the_rule_is_the_same_for_the_own_cash_yields():
    own = {"fcf_yield_adjusted_own_cash_last5": cell(None, reason="insufficient_history:eps_cagr10"),
           "fcf_yield_conservative_own_cash_last5": cell("0.07"),
           "fcf_simple_yield_adjusted_own_cash_last5": cell("0.09"),
           "fcf_simple_yield_conservative_own_cash_last5": cell("0.08")}
    assert [k for k in note_yields(own) if "simple" in k] == ["fcf_simple_yield_adjusted_own_cash_last5"]


def test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note():
    assert kf.CFO_CLIENT_FUNDS_NOTE in market_table(simple_world(adjusted=True, funds=True))
    assert kf.CFO_CLIENT_FUNDS_NOTE not in market_table(simple_world(adjusted=True))


def test_the_years_of_a_drawn_simple_yield_reach_the_asc_606_note_of_the_market_table():
    drawn, plain = simple_world(adjusted=True), simple_world()
    for analysis in (drawn, plain):
        for twin in analysis["market"]["yields"].values():  # no other yield crosses 2018
            if twin.get("detail"):
                twin["detail"]["years_used"] = [2023]
        analysis["market"]["yields"]["fcf_simple_yield_adjusted_last5"]["detail"]["years_used"] = [2017, 2023]
    assert ASC606_LINE in market_table(drawn)
    assert ASC606_LINE not in market_table(plain)


def test_the_balance_line_of_the_market_table_names_a_drawn_simple_yield():
    analysis = simple_world(adjusted=True)
    analysis["market"]["yields"]["fcf_simple_yield_adjusted_last5"]["detail"] |= {
        "balance_sheet_date": "2025-12-31", "lag_months": "9.7"}
    line = next(line for line in market_table(analysis).splitlines()
                if line.startswith("- Balance del 2025-12-31 (desfase de 9,7 meses respecto al precio): "))
    assert "Rentabilidad FCF simple sobre VE ajustado (2 años)" in line


def test_the_paid_cover_row_comes_right_after_todays_cover_and_its_note_before_the_funds_note():
    stub = metrics_stub()
    stub["fiscal_years"] = [2022, 2023]  # today's cover needs a figure in one year to stay in the table
    stub["series"]["solidity"]["interest_cover"] = {"2022": cell("2.5"), "2023": cell(None, reason=GAP)}
    stub["series"]["solidity"]["interest_cover_paid"] = {"2023": cell("7", "✓J")}
    stub["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    text = metrics_tables(stub)["metrics_solidity"]
    rows = [line.split(" | ")[0].lstrip("| ") for line in text.splitlines() if line.startswith("| ")]
    assert rows.index("Cobertura de intereses (sobre intereses pagados)") == rows.index(
        "Cobertura de intereses") + 1
    assert text.index(kf.INTEREST_PAID_BASE) < text.index("Deuda neta y VE: los fondos de clientes")


def test_a_paid_cover_row_the_short_history_rule_drops_leaves_no_note_behind():
    stub = metrics_stub()
    stub["fiscal_years"] = [2022, 2023]
    for key in stub["series"]["solidity"]:
        stub["series"]["solidity"][key] = {"2022": cell("2.5"), "2023": cell("2.5")}
    short = cell(None, reason="insufficient_history:interest_paid@2020")
    stub["series"]["solidity"]["interest_cover_paid"] = {"2022": short, "2023": short}
    stub["series"]["solidity"]["interest_cover"]["2022"] = cell(None, reason=GAP)
    text = metrics_tables(stub)["metrics_solidity"]
    assert kf.INTEREST_PAID_BASE not in text


def test_the_price_is_printed_in_the_currency_the_market_table_prints_it_in():
    """The engine converts a quote in another currency: 10 GBP of a USD company is 15,63 USD."""
    analysis = market_world()
    analysis["market"]["quote"]["currency"] = "GBP"
    analysis["market"]["price"]["value"] = D("15.625")
    analysis["market"]["price"]["detail"] = {"currency": "USD"}
    assert "- Precio: 15,63 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in (
        summary_figures(analysis).splitlines())


def test_the_summary_price_line_is_one_short_line_with_the_price_its_date_and_what_is_doubtful():
    lines = summary_figures(market_world()).splitlines()
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in lines
    assert not any(line.startswith("- Balance del") for line in lines)
    assert sum(line.startswith("- Precio") for line in lines) == 1


def test_a_price_that_was_checked_and_not_given_by_hand_says_no_doubt():
    analysis = market_world()
    analysis["market"]["price"]["notes"] = ["price_checked"]
    assert "- Precio: 10,00 USD, cotización del 2026-10-20" in summary_figures(analysis).splitlines()


def test_only_not_checked_says_only_that():
    analysis = market_world()
    analysis["market"]["price"]["notes"] = ["price_not_checked"]
    assert "- Precio: 10,00 USD, cotización del 2026-10-20; sin contrastar" in (
        summary_figures(analysis).splitlines())


def test_the_summary_keeps_the_pending_filing_line_and_no_price_line_without_a_price():
    analysis = market_world()
    analysis["xbrl_lag"] = {"form": "10-K", "filed": "2026-10-01"}
    assert any(line.startswith("- Datos pendientes:") for line in summary_figures(analysis).splitlines())
    analysis["market"]["price"] = cell(None, reason="missing_input:price(quote_not_stored)")
    lines = summary_figures(analysis).splitlines()
    assert "- Precio:" not in "\n".join(lines)
    assert any(line.startswith("- Datos pendientes:") for line in lines)


BEFORE = "no hay cuentas de 2022: la historia guardada es más corta"
FROM_FIRST = "no están guardadas todas las líneas de 2023: la historia guardada es más corta"


def test_the_stability_table_says_cuentas_before_the_first_stored_year_and_not_all_lines_from_it():
    analysis = {**analysis_stub(), "stability": stability_stub(), "history": {"first_year": 2023}}
    analysis["stability"]["revenue_growth"]["stdev"] = cell(None, reason="insufficient_history:revenue@2022")
    analysis["stability"]["ebit_margin"]["min"] = cell(None, reason="insufficient_history:ebit@2023")
    text = stability_table(analysis)
    assert f"- [1] {BEFORE}" in text and f"- [2] {FROM_FIRST}" in text


def test_the_market_table_notes_and_its_simple_yield_note_use_the_first_stored_year():
    analysis = simple_world(adjusted=True)
    analysis["history"] = {"first_year": 2023}
    yields = analysis["market"]["yields"]
    yields["fcf_yield_adjusted_last5"] = cell(None, reason="insufficient_history:dep_ppe@2022")
    yields["fcf_yield_conservative_last5"] = cell(None, reason="insufficient_history:dep_ppe@2023")
    lines = market_table(analysis).splitlines()
    simple_note = "(no hay cuentas de 2022: la historia guardada es más corta)"
    assert any(simple_note in line for line in lines)
    assert any(line.endswith(f"] {BEFORE}") for line in lines)
    assert any(line.endswith(f"] {FROM_FIRST}") for line in lines)
