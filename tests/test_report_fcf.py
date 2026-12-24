"""The cash and market tables with the normalised FCF: labels, rows, ranges and the contrast line."""

import re
from datetime import date
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, stored_company, stored_facts
from metric_support import facts_of
from test_analysis import company, quote
from test_analysis_fcf_yields import ENTRY
from test_analysis_fcf_yields import run as yields_run

from valor.analysis import analyse
from valor.fx import FxBook
from valor.reasons import judgement_sentence
from valor.report import (
    CONTRAST_LINE,
    Notes,
    _yield_label,
    contrast_line,
    market_table,
    metrics_tables,
    range_label,
    range_text,
    table_base,
    unknowns_tables,
)
from valor.store import QuoteRow

D = Decimal
M = 1_000_000
YEARS = list(range(2014, 2024))


def run(**kw):
    lines = {"revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
             "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
             "lease_principal_paid": [-12] * 10, "cfo": [200] * 10, "st_debt": [10] * 10,
             "lt_debt": [90] * 10,
             "cash": [50] * 10, "total_liabilities": [300] * 10, "lease_current": [2] * 10,
             "lease_noncurrent": [8] * 10}
    facts = facts_of({k: [v * M for v in vs] for k, vs in lines.items()}, years=YEARS)
    firm = company(cover_count={"status": "ok", "shares": "100000000", "as_of": "2023-12-15"})
    return analyse(firm, facts, quote(), FxBook({}), today=date(2024, 4, 5), **kw)


def rows(table):
    return [line for line in table.splitlines() if line.startswith("| ")]


def labels(table):
    return [line.split("|")[1].strip() for line in rows(table)[1:]]  # the first row is the header


def last_cell(table, label):
    line = next(x for x in rows(table) if x.startswith(f"| {label} |"))
    return line.split("|")[-2].strip()


def test_the_cash_table_opens_with_the_four_normalised_rows_and_the_cash_family_is_renamed():
    table = metrics_tables(run())["metrics_cash"]
    assert labels(table)[:4] == [
        "FCF normalizado", "FCF normalizado antes de arrendamientos", "FCF normalizado con todo el capex",
        "FCF normalizado con todo el capex, antes de arrendamientos"]
    assert {"FCF de caja", "FCF de caja antes de arrendamientos", "FCF simple",
            "FCF simple antes de arrendamientos"} <= set(labels(table))
    assert "FCF" not in labels(table)
    assert last_cell(table, "FCF normalizado").startswith("198,0")
    assert last_cell(table, "FCF de caja").startswith("158,0")


def test_under_the_cash_table_the_contrast_is_one_line_with_the_sums_and_the_ratio():
    table = metrics_tables(run())["metrics_cash"]
    assert "- En 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD (89 %)." in table


def block(pair, shown, ratio, years=(2021, 2022, 2023)):
    window = {"years": list(years), "cash": {"value": D(100 * M)}, "normalised": {"value": D(125 * M)},
              "ratio": {"value": ratio}, "apart": True}
    return {"fcf_contrast": {"pair": pair, "last5": window, "last3": window, "apart": True, "shown": shown},
            "currency": "EUR"}


def test_the_second_pair_names_its_two_figures_and_the_line_has_no_percentage_when_it_means_nothing():
    text = contrast_line(block("simple_vs_total_capex", "last3", None))[0]
    assert text == ("En 2021-2023 el FCF simple suma 100,0 M EUR y el FCF normalizado con todo el capex "
                    "125,0 M EUR.")
    assert "%" not in text
    assert contrast_line({"currency": "EUR", "fcf_contrast": None}) == []
    assert "{ratio}" in CONTRAST_LINE


def test_the_window_shown_is_the_one_the_block_says():
    data = block("cash_vs_normalised", "last3", D("0.8"), years=(2022, 2023))
    data["fcf_contrast"]["last5"] = {**data["fcf_contrast"]["last5"], "years": [2019, 2020, 2021, 2022, 2023]}
    assert contrast_line(data)[0].startswith("En 2022-2023 el FCF de caja suma")


def test_the_market_table_draws_the_five_new_yields_first_with_the_year_and_the_range_under_four():
    table = market_table(run())
    names = labels(table)
    first = names.index("Rentabilidad FCF normalizado sobre VE ajustado (2023)")
    assert names[first + 1].startswith("Rango en 5 ejercicios")
    assert names.index("Rentabilidad FCF de caja sobre VE ajustado (5 años)") > first
    leases_label = "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos (2023)"
    assert leases_label in names
    with_leases = names.index(leases_label)
    assert not names[with_leases + 1].startswith("Rango")  # that one has no range
    assert last_cell(table, "Rentabilidad FCF normalizado sobre VE ajustado (2023)").startswith("18,9 %")
    assert last_cell(table, "Rentabilidad FCF normalizado sobre VE conservador (2023)").startswith("16,8 %")


def test_the_range_row_has_both_ends_with_their_years():
    table = market_table(run())
    line = next(x for x in rows(table) if x.startswith("| Rango en 5 ejercicios |"))
    assert re.search(r"15,0 %.* \(2019\) – 18,9 %.* \(2023\)", line), line


def test_the_old_cash_yields_keep_their_rows_with_the_new_label():
    names = labels(market_table(run()))
    for label in ("Rentabilidad FCF de caja sobre VE ajustado (5 años)",
                  "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años)",
                  "Rentabilidad FCF de caja sobre VE conservador (5 años)"):
        assert label in names


def test_the_label_of_a_cash_yield_of_today_says_it_is_of_cash():
    assert _yield_label("fcf_yield_adjusted_last5", None) == (
        "Rentabilidad FCF de caja sobre VE ajustado (5 años)")
    assert _yield_label("fcf_yield_conservative_own_cash_last5", None) == (
        "Rentabilidad FCF de caja sobre VE conservador (5 años)")


def test_the_label_of_a_simple_yield_of_the_year_names_its_fiscal_year_or_the_last_one():
    done = {"value": D("0.05"), "mark": "Q", "detail": {"fiscal_year": 2022, "years_used": [2022]}}
    assert _yield_label("fcf_simple_yield_adjusted_year", done) == (
        "Rentabilidad FCF simple sobre VE ajustado (2022)")
    assert _yield_label("fcf_simple_yield_conservative_year", done, 2023) == (
        "Rentabilidad FCF simple sobre VE conservador (2022)")
    assert _yield_label("fcf_simple_yield_adjusted_own_cash_year", done) == (
        "Rentabilidad FCF simple sobre VE ajustado (2022)")  # the caller adds the basis
    gap = {"value": None, "mark": "—", "reason": "missing_input:price(quote_not_stored)"}
    assert _yield_label("fcf_simple_yield_conservative_year", gap, 2023) == (
        "Rentabilidad FCF simple sobre VE conservador (2023)")
    assert _yield_label("fcf_simple_yield_adjusted_year", gap) == (
        "Rentabilidad FCF simple sobre VE ajustado (último ejercicio)")
    assert _yield_label("fcf_simple_yield_adjusted_year_range_low", done, 2023) == (
        "Rentabilidad FCF simple sobre VE ajustado (2022): extremo bajo del rango")
    assert _yield_label("fcf_simple_yield_conservative_own_cash_year_range_high", done, 2023) == (
        "Rentabilidad FCF simple sobre VE conservador (2022): extremo alto del rango")


def test_the_sentence_of_a_possible_adjustment_names_the_concept_and_the_year_when_it_has_one():
    code = "possible_untagged_adjustment:GainOnSaleOfBusiness"
    assert judgement_sentence(code, 2023) == (
        "La empresa etiqueta GainOnSaleOfBusiness con un concepto que el motor no lee: el FCF normalizado "
        "de 2023 puede incluir una plusvalía o un deterioro sin corregir.")
    assert "de ese año puede incluir" in judgement_sentence(code)
    assert judgement_sentence("assumed_zero:impairment_goodwill@2023") is None
    assert judgement_sentence("possible_untagged_adjustment:") is None


def test_the_unknowns_table_explains_a_possible_adjustment_with_the_concept_it_names():
    analysis = run()
    cell = analysis["series"]["cash"]["fcf_normalised"]["2023"]
    cell["notes"] = [*cell["notes"], "possible_untagged_adjustment:GainOnSaleOfBusiness"]
    text = "\n".join(unknowns_tables(analysis, {"lines": []}).values())  # the table runs over several parts
    assert "La empresa etiqueta GainOnSaleOfBusiness" in text
    assert "puede incluir una plusvalía o un deterioro sin corregir" in text


# ---- the labels, word for word --------------------------------------------------------------------

CASH_ROWS = [
    "FCF normalizado", "FCF normalizado antes de arrendamientos", "FCF normalizado con todo el capex",
    "FCF normalizado con todo el capex, antes de arrendamientos", "Capex", "Capex de mantenimiento",
    "FCF de caja", "FCF de caja antes de arrendamientos", "FCF simple", "FCF simple antes de arrendamientos",
    "FCF de caja menos SBC", "Conversión en caja", "Devengos", "Capex / ventas", "SBC / ventas"]
# the rows of this company with no figure in any year: it tags no share-based pay and no attributable profit
CASH_WITHOUT_FIGURE = ["FCF de caja menos SBC", "Conversión en caja", "SBC / ventas"]
OLD_MARKET_ROWS = [
    "Precio", "Capitalización (M)", "VE ajustado (M)", "VE con arrendamientos (M)",
    "VE con pensiones y asociadas (M)", "VE conservador (M)", "PER (BPA 2023)", "VE / EBIT (2023)",
    "Precio / valor contable (2023)"]
OLD_YIELD_ROWS = [
    "Rentabilidad FCF de caja sobre VE ajustado (5 años)",
    "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años)",
    "Rentabilidad FCF de caja sobre VE conservador (5 años)",
    "Rentabilidad FCF de caja sobre VE ajustado (periodo completo, 9 años)",
    "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (periodo completo, 9 años)",
    "Rentabilidad FCF de caja sobre VE conservador (periodo completo, 9 años)"]


def test_the_cash_table_has_these_rows_in_this_order():
    table = metrics_tables(run())["metrics_cash"]
    assert labels(table) == [r for r in CASH_ROWS if r not in CASH_WITHOUT_FIGURE]
    said = [x for x in table.splitlines() if x.startswith("- Sin dato en ningún año (")]
    assert all(any(name in line.partition("): ")[2] for line in said)
               for name in CASH_WITHOUT_FIGURE)  # each one named, under its reason


def test_the_market_table_has_these_rows_in_this_order():
    assert labels(market_table(run())) == [
        *OLD_MARKET_ROWS,
        "Rentabilidad FCF normalizado sobre VE ajustado (2023)", "Rango en 5 ejercicios",
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos (2023)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023)", "Rango en 5 ejercicios",
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023)", "Rango en 5 ejercicios",
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2023)", "Rango en 5 ejercicios",
        *OLD_YIELD_ROWS]


def test_the_own_cash_rows_and_their_ranges_sit_right_above_their_twins():
    analysis = yields_run(company=company(own_cash={"2023": ENTRY}))
    names = labels(market_table(analysis))
    first = "Rentabilidad FCF normalizado sobre VE ajustado (2023) (solo caja propia)"
    assert names[names.index(first):] == [
        "Rentabilidad FCF normalizado sobre VE ajustado (2023) (solo caja propia)",
        "Rango en 5 ejercicios (solo caja propia)",
        "Rentabilidad FCF normalizado sobre VE ajustado (2023) (toda la caja)",
        "Rango en 5 ejercicios (toda la caja)",
        "Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos (2023)"
        " (toda la caja)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023) (solo caja propia)",
        "Rango en 5 ejercicios (solo caja propia)",
        "Rentabilidad FCF normalizado sobre VE conservador (2023) (toda la caja)",
        "Rango en 5 ejercicios (toda la caja)",
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023) (solo caja propia)",
        "Rango en 5 ejercicios (solo caja propia)",
        "Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2023) (toda la caja)",
        "Rango en 5 ejercicios (toda la caja)",
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2023) (solo caja propia)",
        "Rango en 5 ejercicios (solo caja propia)",
        "Rentabilidad FCF normalizado con todo el capex sobre VE conservador (2023) (toda la caja)",
        "Rango en 5 ejercicios (toda la caja)",
        "Rentabilidad FCF de caja sobre VE ajustado (5 años) (solo caja propia)",
        "Rentabilidad FCF de caja sobre VE ajustado (5 años) (toda la caja)",
        "Rentabilidad FCF de caja sobre VE ajustado con arrendamientos (5 años) (toda la caja)",
        "Rentabilidad FCF de caja sobre VE conservador (5 años) (solo caja propia)",
        "Rentabilidad FCF de caja sobre VE conservador (5 años) (toda la caja)",
        *(f"{label} (toda la caja)" for label in OLD_YIELD_ROWS[3:])]
    line = next(x for x in rows(market_table(analysis)) if x.startswith("| Rango en 5 ejercicios (solo caja"))
    assert re.search(r"14,8 %.* \(2019\) – 18,5 %.* \(2023\)", line), line


def test_with_the_whole_cash_every_new_row_and_every_range_says_so():
    analysis = run()
    analysis["series"]["solidity"] = {"client_float": {"2023": {"value": D(-5), "mark": "Q", "notes": []}}}
    names = labels(market_table(analysis))
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023) (toda la caja)" in names
    assert "Rango en 5 ejercicios (toda la caja)" in names
    assert ("Rentabilidad FCF normalizado antes de arrendamientos sobre VE + arrendamientos (2023) "
            "(toda la caja)") in names
    assert "Rentabilidad FCF de caja sobre VE ajustado (5 años) (toda la caja)" in names
    assert [n for n in names if n.startswith(("Rango", "Rentabilidad")) and "caja)" not in n] == []


def test_a_market_without_the_new_keys_gets_no_row_from_them():
    analysis = run()
    yields = analysis["market"]["yields"]
    analysis["market"]["yields"] = {k: v for k, v in yields.items() if k.startswith("fcf_yield_")}
    assert labels(market_table(analysis)) == [*OLD_MARKET_ROWS, *OLD_YIELD_ROWS]


def test_a_range_whose_key_is_missing_draws_no_range_row():
    analysis = run()
    yields = analysis["market"]["yields"]
    del yields["fcf_normalised_yield_adjusted_range_high"]
    del yields["fcf_normalised_total_capex_yield_conservative_range_low"]
    names = labels(market_table(analysis))
    assert names.count("Rango en 5 ejercicios") == 2


def test_the_old_cash_labels_say_cash_and_the_bare_label_is_gone_from_every_table():
    tables = {**metrics_tables(run()), "market": market_table(run())}
    for text in tables.values():
        assert "| FCF |" not in text and "FCF menos SBC" not in text.replace("FCF de caja menos SBC", "")
        assert "Rentabilidad FCF sobre VE" not in text


# ---- range_label and range_text ---------------------------------------------------------------------

def end(value, mark, year, notes=(), **detail):
    return {"value": D(value), "mark": mark, "notes": list(notes), "detail": {"fiscal_year": year, **detail}}


def test_the_range_label_counts_the_years_used_and_says_when_a_window_was_judged():
    years = list(range(2019, 2024))
    assert range_label({"detail": {"years_used": years}}) == "Rango en 5 ejercicios"
    assert range_label({"detail": {"years_used": years[1:]}}) == "Rango en 4 ejercicios"
    assert range_label({"detail": {"years_used": years[2:]}}) == "Rango en 3 ejercicios"
    assert range_label({"detail": {"years_used": list(range(2017, 2024)), "window": 7}}) == (
        "Rango en 7 ejercicios (ventana por criterio)")
    assert range_label({"detail": {"window": 7}}) == "Rango en los últimos ejercicios (ventana por criterio)"
    assert range_label({"detail": {}}) == "Rango en los últimos ejercicios"
    assert range_label({"value": None, "reason": "insufficient_history"}) == "Rango en los últimos ejercicios"
    assert range_label(None) == "Rango en los últimos ejercicios"


def test_the_range_text_has_each_end_with_its_mark_its_year_and_its_own_footnote():
    notes = Notes(2014)
    low = end("0.05", "QE", 2019, ["assumed_zero:impairments@2019"])
    high = end("0.075", "QEJ", 2023, ["assumed_zero:capex_intangibles@2023"])
    assert range_text(low, high, notes) == "5,0 % QE [1] (2019) – 7,5 % QEJ [2] (2023)"
    assert notes.items == ["tratada como 0: Deterioros de activos no corrientes (cifra amplia)",
                           "tratada como 0: Inversión en intangibles"]


def test_two_ends_with_the_same_value_are_both_printed():
    same = end("0.05", "Q", 2023)
    assert range_text(same, dict(same), Notes(2014)) == "5,0 % Q (2023) – 5,0 % Q (2023)"


def test_a_range_without_value_is_the_cell_of_its_reason_and_never_one_lonely_end():
    gap = {"value": None, "reason": "insufficient_history:needs_3_meaningful_years", "notes": []}
    notes = Notes(2014)
    assert range_text(gap, dict(gap), notes) == "— [1]"
    assert notes.items == ["hacen falta al menos 3 años con significado"]
    lone = Notes(2014)
    assert range_text(end("0.05", "Q", 2023), gap, lone) == "— [1]"  # the gap, never the lone figure
    assert range_text(gap, end("0.05", "Q", 2023), Notes(2014)) == "— [1]"


def test_the_market_table_with_too_little_history_prints_the_gap_row_of_the_range():
    table = market_table(yields_run(years=[2021, 2022, 2023]))
    assert "| Rango en los últimos ejercicios | — [8] |" in table
    assert "- [8] hacen falta al menos 3 años con significado" in table
    assert "| Rango en 3 ejercicios | 17,0 % Q [7] (2021) – 18,9 % Q [7] (2023) |" in table


# ---- the contrast line -------------------------------------------------------------------------------

def test_the_contrast_line_goes_after_the_notes_and_before_the_accounting_basis_line():
    lines = metrics_tables(run())["metrics_cash"].splitlines()
    contrast = lines.index("- En 2019-2023 el FCF de caja suma 790,0 M USD y el FCF normalizado 890,0 M USD "
                           "(89 %).")
    assert lines[contrast - 1].startswith("- Sin dato en ningún año (")
    before = [line for line in lines[:contrast] if not line.startswith("- Sin dato en ningún año (")]
    assert before[-1].startswith("- [")
    assert lines[contrast + 1].startswith("- ASC 606")


def test_only_the_cash_table_has_the_contrast_line_and_a_run_without_contrast_has_none():
    tables = metrics_tables(run())
    assert [name for name, text in tables.items() if " suma " in text] == ["metrics_cash"]
    analysis = run()
    analysis["fcf_contrast"] = None
    assert " suma " not in metrics_tables(analysis)["metrics_cash"]
    del analysis["fcf_contrast"]  # an analysis from before the plan
    assert " suma " not in metrics_tables(analysis)["metrics_cash"]
    assert contrast_line(analysis) == []


def test_the_two_windows_the_two_pairs_and_a_negative_sum():
    data = block("cash_vs_normalised", "last5", D("0.8"), years=(2019, 2020, 2021, 2022, 2023))
    assert contrast_line(data) == [
        "En 2019-2023 el FCF de caja suma 100,0 M EUR y el FCF normalizado 125,0 M EUR (80 %)."]
    data = block("simple_vs_total_capex", "last3", D("0.8"))
    assert contrast_line(data) == [
        "En 2021-2023 el FCF simple suma 100,0 M EUR y el FCF normalizado con todo el capex 125,0 M EUR "
        "(80 %)."]
    negative = block("cash_vs_normalised", "last3", D("-0.125"))
    negative["fcf_contrast"]["last3"]["cash"] = {"value": D(-10 * M)}
    assert contrast_line(negative) == [
        "En 2021-2023 el FCF de caja suma -10,0 M EUR y el FCF normalizado 125,0 M EUR (-13 %)."]


def test_a_ratio_that_is_not_meaningful_or_missing_has_no_percentage():
    for ratio in (None, {"value": None, "reason": "not_meaningful"}):
        data = block("cash_vs_normalised", "last5", None)
        data["fcf_contrast"]["last5"]["ratio"] = ratio
        assert contrast_line(data) == [
            "En 2021-2023 el FCF de caja suma 100,0 M EUR y el FCF normalizado 125,0 M EUR."]


# ---- the sentence of a possible adjustment ---------------------------------------------------------

def test_the_sentence_of_a_possible_adjustment_for_other_codes_and_without_a_year():
    assert judgement_sentence("possible_untagged_adjustment:Foo") == (
        "La empresa etiqueta Foo con un concepto que el motor no lee: el FCF normalizado de ese año puede "
        "incluir una plusvalía o un deterioro sin corregir.")
    assert judgement_sentence("possible_untagged_adjustment") is None
    assert judgement_sentence("floor_binds") is None
    assert judgement_sentence("possible_untagged_adjustment:Foo", 2019).startswith(
        "La empresa etiqueta Foo con un concepto que el motor no lee: el FCF normalizado de 2019 puede")


def test_the_unknowns_table_says_the_sentence_once_for_every_year_it_touches():
    analysis = run()
    for year in ("2022", "2023"):
        cell = analysis["series"]["cash"]["fcf_normalised"][year]
        cell["notes"] = [*cell["notes"], "possible_untagged_adjustment:GainOnSaleOfBusiness"]
    text = "\n".join(unknowns_tables(analysis, {"lines": []}).values())
    rows_of = [x for x in text.splitlines() if "GainOnSaleOfBusiness" in x]
    assert len(rows_of) == 1
    assert rows_of[0].endswith("| FCF normalizado | 2022-2023 | possible_untagged_adjustment |")
    assert "de ese año puede incluir" in rows_of[0]  # no year in the sentence: the column has them


# ---- ranges that are gaps, in the unknowns table ---------------------------------------------------------

SHORT = [2021, 2022, 2023]


def cell_of(table, label):
    line = next(x for x in table.splitlines() if f"| {label}" in x or f"; {label}" in x)
    return line


def unknowns_text(analysis):
    return "\n".join(unknowns_tables(analysis, {"lines": []}).values())


def test_two_ends_that_are_gaps_for_the_same_reason_are_listed_as_one_label():
    text = unknowns_text(yields_run(years=SHORT))
    assert "extremo" not in text
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): rango;" in text
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): rango |" in text
    assert text.count("Rentabilidad FCF normalizado sobre VE ajustado (2023): rango") == 1


def test_the_label_of_a_range_gap_has_the_basis_after_the_word_range():
    analysis = yields_run(years=SHORT, company=company(own_cash={"2023": ENTRY}))
    text = unknowns_text(analysis)
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): rango (solo caja propia)" in text
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): rango (solo caja propia)" in text
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): extremo" not in text
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): extremo" not in text
    analysis["series"]["solidity"] = {"client_float": {"2023": {"value": D(-5), "mark": "Q", "notes": []}}}
    assert ("Rentabilidad FCF normalizado sobre VE ajustado (2023): rango (toda la caja)"
            in unknowns_text(analysis))


def test_ends_that_are_gaps_for_different_reasons_or_that_are_not_gaps_stay_two_labels():
    analysis = yields_run(years=SHORT)
    yields = analysis["market"]["yields"]
    yields["fcf_normalised_yield_adjusted_range_high"] = {
        **yields["fcf_normalised_yield_adjusted_range_high"], "reason": "missing_input:capex_ppe@2022"}
    text = unknowns_text(analysis)
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): extremo bajo del rango" in text
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): extremo alto del rango" in text
    assert "Rentabilidad FCF normalizado sobre VE ajustado (2023): rango" not in text
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): rango" in text  # the other one is whole
    yields["fcf_normalised_yield_conservative_range_high"] = {
        **yields["fcf_normalised_total_capex_yield_adjusted_range_high"]}  # a figure with a value
    text = unknowns_text(analysis)
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): extremo bajo del rango" in text
    assert "Rentabilidad FCF normalizado sobre VE conservador (2023): rango" not in text


# ---- the production path: report-tables on the frozen Apple -------------------------------------------

def test_report_tables_prints_the_new_rows_the_ranges_and_the_contrast_for_apple(aapl_world):
    tables = aapl_world.run["tables"]
    cash = [text for name, text in tables.items() if name.startswith("metrics_cash")]
    assert labels(cash[0])[:4] == CASH_ROWS[:4]
    assert "FCF de caja" in labels("\n".join(cash))
    for text in cash:  # every part is read alone: the contrast closes each of them
        # the spec's probe: Apple's cash FCF is 102 % of the normalised one over its last five years
        assert re.search(r"^- En 2021-2025 el FCF de caja suma [\d.]+,\d M USD y el FCF normalizado "
                         r"[\d.]+,\d M USD \(102 %\)\.$", text, re.M), text
    market = "\n".join(t for n, t in tables.items() if table_base(n) == "market")
    names = labels(market)
    first = names.index("Rentabilidad FCF normalizado sobre VE ajustado (2025)")
    assert names[first + 1] == "Rango en 5 ejercicios"
    assert names.index("Rentabilidad FCF de caja sobre VE ajustado (5 años)") > first
    assert [n for n in names if n.startswith("Rentabilidad FCF sobre")] == []
    line = next(x for x in rows(market) if x.startswith("| Rango en 5 ejercicios |"))
    assert re.search(r"\d,\d %.* \(20(21|22|23|24|25)\) – \d+,\d %.* \(20(21|22|23|24|25)\)", line)


# the spec's probe on the frozen data: Coca-Cola is apart over the last three years (72 %) and not over five,
# Walmart over both (133 % and 139 %): the line prints the window the contrast says to show
@pytest.mark.parametrize(("ticker", "ref", "years", "percent"), [
    ("KO", "sec:0000021344", "2023-2025", "72"), ("WMT", "sec:0000104169", "2022-2026", "133")])
def test_the_contrast_line_of_the_frozen_companies_prints_the_window_the_contrast_shows(
        capsys, tmp_path, ticker, ref, years, percent):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    firm = stored_company(tmp_path, ref)
    price = QuoteRow(firm.company_id, "2026-10-22T09:00:00", "agreed", D("100"), firm.currency,
                     "2026-10-21", None, {"reason": None})
    analysis = analyse(firm, stored_facts(tmp_path, firm.company_id), price, FxBook({}),
                       today=date(2026, 10, 22))
    (line,) = contrast_line(analysis)
    assert re.fullmatch(rf"En {years} el FCF de caja suma [\d.]+,\d M USD y el FCF normalizado "
                        rf"[\d.]+,\d M USD \({percent} %\)\.", line), line


# ---- the two branches a mutation found unguarded ------------------------------------------------------

def test_the_years_of_a_range_row_count_for_the_basis_lines_of_the_market_table(monkeypatch):
    import valor.report as report

    analysis = yields_run()
    ends = [cell for key, cell in analysis["market"]["yields"].items()
            if key.endswith(("_range_low", "_range_high"))]
    assert ends
    monkeypatch.setattr(report, "cell_years", lambda cell: set())
    assert "ASC 606" not in market_table(analysis)
    ids = {id(cell) for cell in ends}
    monkeypatch.setattr(report, "cell_years", lambda cell: {2017, 2018} if id(cell) in ids else set())
    assert "ASC 606" in market_table(analysis)


def test_a_gap_end_next_to_an_end_with_a_figure_is_not_merged_even_for_the_same_reason():
    import valor.report as report

    gap = {"value": None, "reason": "same", "notes": [], "flags": [], "inputs": [], "detail": {}}
    valued = {"value": D("0.05"), "reason": "same", "notes": [], "flags": [], "inputs": [],
              "detail": {"fiscal_year": 2022}}
    yields = {"fcf_normalised_yield_adjusted_range_low": gap,
              "fcf_normalised_yield_adjusted_range_high": valued}
    seen = []
    report._read_yields(yields, 2023, "", lambda label, note, cell: seen.append((label, cell)))
    assert len(seen) == 2
    assert all(": rango" not in label for label, _ in seen)


# ---- the assumed zeros of the bridge terms are one footnote on the four normalised rows ---------------

BRIDGE_NOTE = ("ajustes que la empresa no etiqueta, tomados como 0: la tabla «Del beneficio al FCF "
               "normalizado» del anexo dice cuáles, año a año")


def zero_cell(*lines, year=2020, value=168 * M):
    return {"value": D(value), "mark": "✓E", "notes": [f"assumed_zero:{line}@{year}" for line in lines],
            "detail": {}}


def test_a_normalised_cell_with_two_bridge_zeros_and_one_other_prints_the_fixed_note_and_the_other_apart():
    from valor.report import figure

    notes = Notes(2014)
    text = figure(zero_cell("impairments", "discontinued_ops", "capex_intangibles"), "millions", notes,
                  bridge=True)
    assert text == "168,0 ✓E [1] [2]"
    assert notes.items == [BRIDGE_NOTE, "tratada como 0: Inversión en intangibles"]


def test_two_years_with_different_bridge_zeros_share_one_footnote_number():
    from valor.report import figure

    notes = Notes(2014)
    first = figure(zero_cell("impairments", year=2019), "millions", notes, bridge=True)
    second = figure(zero_cell("disposal_gains_assets", "associates_share", year=2020), "millions", notes,
                    bridge=True)
    assert (first, second) == ("168,0 ✓E [1]", "168,0 ✓E [1]")
    assert notes.items == [BRIDGE_NOTE]


def test_a_row_that_is_not_normalised_lists_the_same_zeros_by_name():
    from valor.report import figure

    notes = Notes(2014)
    text = figure(zero_cell("impairments", "discontinued_ops", "capex_intangibles"), "millions", notes)
    assert text == "168,0 ✓E [1]"
    assert notes.items == ["tratada como 0: Deterioros de activos no corrientes (cifra amplia); "
                           "Operaciones interrumpidas; Inversión en intangibles"]


def test_a_normalised_cell_with_no_bridge_zero_has_no_fixed_note():
    from valor.report import figure

    notes = Notes(2014)
    assert figure(zero_cell("capex_intangibles"), "millions", notes, bridge=True) == "168,0 ✓E [1]"
    assert notes.items == ["tratada como 0: Inversión en intangibles"]
    assert figure(zero_cell(), "millions", notes, bridge=True) == "168,0 ✓E"


def test_only_the_four_normalised_rows_of_the_cash_table_say_the_fixed_note():
    tables = metrics_tables(run())
    cash = tables["metrics_cash"]
    rows_ = {line.split("|")[1].strip(): line for line in rows(cash)[1:]}
    item = {int(n): text for n, text in re.findall(r"^- \[(\d+)\] (.*)$", cash, re.M)}
    fixed = [n for n, text in item.items() if text == BRIDGE_NOTE]
    assert len(fixed) == 1
    for name in CASH_ROWS[:4]:
        assert f"[{fixed[0]}]" in rows_[name].split("|", 2)[2]
    assert not [text for text in item.values() if text.startswith("tratada como 0: Deterioros")]
    for table in (name for name in tables if name != "metrics_cash"):
        assert BRIDGE_NOTE not in tables[table]
    assert BRIDGE_NOTE not in market_table(run())


# ---- the three branches whose mutants only made the code raise: now checked by what they print ---------

def outcome(call):
    """What a call returns, or the name of what it raised: the tests below compare it, so a crash is an
    assertion that failed and not an error."""
    try:
        return call()
    except Exception as exc:  # noqa: BLE001
        return f"raised {type(exc).__name__}"


def test_a_contrast_without_ratio_prints_the_sums_and_no_percentage():
    got = outcome(lambda: contrast_line(block("cash_vs_normalised", "last5", None)))
    assert got == ["En 2021-2023 el FCF de caja suma 100,0 M EUR y el FCF normalizado 125,0 M EUR."]


def test_an_analysis_without_the_normalised_yields_draws_the_old_rows_and_no_range():
    analysis = run()
    for key in [k for k in analysis["market"]["yields"] if k.startswith("fcf_normalised_")]:
        del analysis["market"]["yields"][key]
    got = outcome(lambda: labels(market_table(analysis)))
    assert isinstance(got, list), got
    assert [x for x in got if "normalizado" in x or x.startswith("Rango")] == []
    assert "Rentabilidad FCF de caja sobre VE ajustado (5 años)" in got


def test_a_range_with_one_end_a_gap_prints_the_gap_and_never_reads_the_year_of_an_end_without_figure():
    gap = {"value": None, "reason": "missing_input:capex_ppe@2020", "notes": [], "flags": [], "inputs": [],
           "detail": {}, "mark": "—"}
    low = {"value": D("0.05"), "mark": "✓", "notes": [], "flags": [], "inputs": [],
           "detail": {"fiscal_year": 2021}}
    for ends in ((gap, low), (low, gap)):
        got = outcome(lambda ends=ends: range_text(*ends, Notes(2014)))
        assert got.startswith("— ["), got


@pytest.mark.parametrize("line", ["impairments", "impairment_goodwill", "impairment_intangibles",
                                  "disposal_gains_assets", "disposal_gains_investments", "discontinued_ops",
                                  "associates_share", "associates_dividends"])
def test_every_line_the_adjustment_terms_read_is_said_by_the_fixed_note(line):
    from valor.report import figure

    notes = Notes(2014)
    assert figure(zero_cell(line), "millions", notes, bridge=True) == "168,0 ✓E [1]"
    assert notes.items == [BRIDGE_NOTE]


@pytest.mark.parametrize("line", ["lease_principal_paid", "capex_intangibles"])
def test_a_zero_that_is_not_an_adjustment_term_is_listed_by_name_even_on_a_normalised_row(line):
    from valor.report import figure

    notes = Notes(2014)
    assert figure(zero_cell(line), "millions", notes, bridge=True) == "168,0 ✓E [1]"
    assert notes.items[0].startswith("tratada como 0: ")


# ---- Diageo's 20-F: the cash table is two parts on purpose -------------------------------------------

def test_the_cash_table_of_diageo_20f_is_two_parts_because_its_gaps_have_their_own_notes(tmp_path):
    import json
    import shutil

    from golden_support import golden_cache
    from test_compare_golden import run_cli

    shutil.copytree(golden_cache("DEO"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "DEO", "--years", "12")
    run_cli(tmp_path, "quote", "DEO", "--price", "100", "--date", "2026-10-20", "--currency", "USD",
            "--source", "Google Finance")
    path = tmp_path / "notes" / "DEO.json"
    run_cli(tmp_path, "report-tables", "DEO", "--years", "10", "--run", str(path))
    tables = json.loads(path.read_text(encoding="utf-8"))["tables"]
    cash = sorted(name for name in tables if name.startswith("metrics_cash"))
    # a whole table would not be a page: paging is the answer
    assert cash == ["metrics_cash_1", "metrics_cash_2"]
    assert labels(tables["metrics_cash_1"])[:4] == CASH_ROWS[:4]
    assert labels(tables["metrics_cash_2"]) == [
        "Conversión en caja", "Devengos", "Capex / ventas", "SBC / ventas"]
    # the 20-F has no contrast between the cash and the normalised figure: no line, in neither part
    assert not any("suma" in line for name in cash for line in tables[name].splitlines())
    assert "parte 1 de 2" in tables["metrics_cash_1"] and "parte 2 de 2" in tables["metrics_cash_2"]


@pytest.mark.parametrize("line", ["dep_rou", "amort_acquired_intangibles", "amort_other"])
def test_the_parts_of_the_depreciation_stay_named_on_a_normalised_row(line):
    from valor.report import figure

    notes = Notes(2014)
    assert figure(zero_cell(line), "millions", notes, bridge=True) == "168,0 ✓E [1]"
    assert notes.items[0].startswith("tratada como 0: ") and BRIDGE_NOTE not in notes.items


# ---- the third link of the first page is a figure of the market table (Task 13, finding 4) ------------


def third_link(base):
    """The analysis of ``base`` (a run) with the first two links of every yield row a gap and the simple FCF
    of the year at figures that tell the adjusted row from the conservative one and the whole cash from the
    own cash."""
    def gap(reason):
        return {"value": None, "mark": "—", "status": "missing", "reason": reason}

    def end(figure, year):
        return {"value": D(figure), "mark": "Q", "status": "official",
                "detail": {"fiscal_year": year, "years_used": YEARS[-5:]}}

    whole = {"adjusted": ("0.0641", "0.0731", "0.0797"), "conservative": ("0.0502", "0.0613", "0.0688")}
    own = {"adjusted": ("0.0701", "0.0829", "0.0913"), "conservative": ("0.0559", "0.0677", "0.0741")}
    own_yields = (base["market"].get("own_cash") or {}).get("yields", {})
    reasons = {"": "missing_input:dep_ppe@2023(note_only)",
               "_own_cash": "missing_input:capex_ppe@2022(note_only)"}
    for source, suffix, figures in ((base["market"]["yields"], "", whole), (own_yields, "_own_cash", own)):
        if not source:
            continue
        for tag, (low, value, high) in figures.items():
            for first in (f"fcf_normalised_yield_{tag}", f"fcf_normalised_total_capex_yield_{tag}"):
                for key in (f"{first}{suffix}", f"{first}{suffix}_range_low", f"{first}{suffix}_range_high"):
                    source[key] = gap(reasons[suffix])
            simple = f"fcf_simple_yield_{tag}{suffix}_year"
            source[simple] = end(value, 2023) | {"detail": {"fiscal_year": 2023, "years_used": [2023]}}
            source[f"{simple}_range_low"], source[f"{simple}_range_high"] = end(low, 2019), end(high, 2022)
    return base


def test_the_market_table_draws_the_simple_yield_of_the_year_when_it_stands_in_on_the_first_page():
    from valor.report import summary_figures

    analysis = third_link(run())
    page = summary_figures(analysis)
    assert ("| Rentabilidad FCF simple sobre VE ajustado (2023) | 7,3 % Q (entre 6,4 % y 8,0 % en "
            "2019-2023) [3] |") in page
    table = market_table(analysis)
    line = next(x for x in rows(table)
                if x.startswith("| Rentabilidad FCF simple sobre VE ajustado (2023) |"))
    assert line.startswith("| Rentabilidad FCF simple sobre VE ajustado (2023) | 7,3 % Q [")
    names = labels(table)
    here = names.index("Rentabilidad FCF simple sobre VE ajustado (2023)")
    assert names[here + 1] == "Rango en 5 ejercicios"
    assert last_cell(table, "Rango en 5 ejercicios").startswith("6,4 % Q (2019) – 8,0 % Q (2022)")
    conservative = next(x for x in rows(table)
                        if x.startswith("| Rentabilidad FCF simple sobre VE conservador (2023) |"))
    assert "6,1 % Q" in conservative
    assert any(x.startswith("- [1] FCF simple = caja de las operaciones − capex total − principal de "
                            "arrendamientos, sin estimar el capex de mantenimiento: se muestra porque el "
                            "FCF normalizado no está disponible") for x in table.splitlines())
    assert any("FCF simple antes de arrendamientos = caja de las operaciones − capex total" in x
               and "el FCF normalizado no está disponible" in x for x in table.splitlines())


def test_the_own_cash_twin_of_the_simple_yield_of_the_year_is_drawn_with_its_range_before_it():
    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    table = market_table(analysis)
    names = labels(table)
    assert "Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)" in names
    own = names.index("Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)")
    assert names[own + 1] == "Rango en 5 ejercicios (solo caja propia)"
    assert names[own + 2] == "Rentabilidad FCF simple sobre VE ajustado (2023) (toda la caja)"
    assert last_cell(table, "Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)").startswith(
        "8,3 % Q")
    assert last_cell(table, "Rango en 5 ejercicios (solo caja propia)").startswith("7,0 % Q (2019) – 9,1 % Q")


def test_the_simple_yield_of_the_year_is_not_drawn_while_the_first_page_shows_another_link():
    from valor.report import drawn_simple

    analysis = run()  # the first link has a figure: the simple one is not the page's
    assert drawn_simple(analysis["market"]["yields"]) == set()
    assert "Rentabilidad FCF simple" not in market_table(analysis)
    whole_capex = third_link(run())
    whole_capex["market"]["yields"]["fcf_normalised_total_capex_yield_adjusted"] = run()["market"]["yields"][
        "fcf_normalised_total_capex_yield_adjusted"]  # the second link has a figure for the adjusted row
    assert drawn_simple(whole_capex["market"]["yields"]) == {"fcf_simple_yield_conservative_year"}
    figure_only = third_link(run())  # the first link has a figure and the second has none
    figure_only["market"]["yields"]["fcf_normalised_yield_adjusted"] = run()["market"]["yields"][
        "fcf_normalised_yield_adjusted"]
    assert drawn_simple(figure_only["market"]["yields"]) == {"fcf_simple_yield_conservative_year"}
    rule = third_link(run())
    rule["market"]["yields"]["fcf_normalised_yield_conservative"] = {
        "value": None, "mark": "—", "status": "not_meaningful",
        "reason": "denominator<=0:conservative_ev"}  # a rule has no fallback: the page shows a gap
    assert drawn_simple(rule["market"]["yields"]) == {"fcf_simple_yield_adjusted_year"}


def test_the_simple_yield_of_the_year_is_quotable_and_its_range_ends_are_quotable_too():
    from valor.report import note_yields

    analysis = third_link(run())
    kept = note_yields(analysis["market"]["yields"])
    for tag in ("adjusted", "conservative"):
        for suffix in ("", "_range_low", "_range_high"):
            assert f"fcf_simple_yield_{tag}_year{suffix}" in kept
    assert "fcf_simple_yield_adjusted_year" not in note_yields(run()["market"]["yields"])
    assert not [k for k in note_yields(run()["market"]["yields"]) if k.startswith("fcf_simple_yield_")
                and k.endswith(("_range_low", "_range_high"))]


def test_the_range_ends_of_the_simple_yield_of_the_year_are_quotable_only_as_a_pair_and_with_their_year():
    from valor.report import note_yields

    analysis = third_link(run())
    yields = analysis["market"]["yields"]
    yields["fcf_simple_yield_adjusted_year_range_high"] = {
        "value": None, "mark": "—", "status": "missing",
        "reason": "insufficient_history:needs_3_meaningful_years"}
    kept = note_yields(yields)
    assert "fcf_simple_yield_adjusted_year" in kept
    assert "fcf_simple_yield_adjusted_year_range_low" not in kept
    assert "fcf_simple_yield_adjusted_year_range_high" not in kept
    assert "fcf_simple_yield_conservative_year_range_low" in kept
    stale = third_link(run())["market"]["yields"]  # the ends of a simple yield that is not drawn
    stale["fcf_normalised_yield_adjusted"] = run()["market"]["yields"]["fcf_normalised_yield_adjusted"]
    kept = note_yields(stale)
    assert "fcf_simple_yield_adjusted_year" not in kept
    assert "fcf_simple_yield_adjusted_year_range_low" not in kept
    assert "fcf_simple_yield_adjusted_year_range_high" not in kept


def test_a_second_link_refused_for_its_combined_accounts_leaves_the_third_in_the_table():
    analysis = third_link(run())
    analysis["market"]["yields"]["fcf_normalised_total_capex_yield_adjusted"] = {
        "value": D("0.0555"), "mark": "QC", "status": "official", "detail": {"fiscal_year": 2023}}
    names = labels(market_table(analysis))
    assert "Rentabilidad FCF simple sobre VE ajustado (2023)" in names  # the page refuses the second link
    clean = third_link(run())
    clean["market"]["yields"]["fcf_normalised_total_capex_yield_adjusted"] = {
        "value": D("0.0555"), "mark": "Q", "status": "official", "detail": {"fiscal_year": 2023}}
    assert "Rentabilidad FCF simple sobre VE ajustado (2023)" not in labels(market_table(clean))


def test_a_third_link_marked_c_is_refused_in_the_market_table_and_the_references_like_on_the_first_page():
    from test_references import stubs

    from valor.references import build_references

    marked = third_link(run())
    without = third_link(run())
    for tag in ("adjusted", "conservative"):
        key = f"fcf_simple_yield_{tag}_year"
        marked["market"]["yields"][key]["mark"] = "QC"
        for suffix in ("", "_range_low", "_range_high"):
            del without["market"]["yields"][key + suffix]
    assert "Rentabilidad FCF simple" not in market_table(marked)
    assert market_table(marked) == market_table(without)
    _, accounts, graham, latest = stubs()
    refs = build_references(marked, accounts, graham, latest)
    assert not [i for i in refs if "fcf_simple_yield" in i]


def test_an_own_cash_twin_whose_second_link_has_a_figure_does_not_draw_its_third_rung():
    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    own = analysis["market"]["own_cash"]["yields"]
    own["fcf_normalised_total_capex_yield_adjusted_own_cash"] = {
        "value": D("0.0555"), "mark": "Q", "status": "official", "detail": {"fiscal_year": 2023}}
    names = labels(market_table(analysis))
    assert "Rentabilidad FCF simple sobre VE ajustado (2023) (toda la caja)" in names  # it has gaps
    assert "Rentabilidad FCF simple sobre VE ajustado (2023) (solo caja propia)" not in names
    assert "Rentabilidad FCF simple sobre VE conservador (2023) (solo caja propia)" in names


def test_the_third_rung_is_one_of_the_rows_of_the_balance_line():
    analysis = third_link(run())
    for tag in ("adjusted", "conservative"):
        analysis["market"]["yields"][f"fcf_simple_yield_{tag}_year"]["detail"].update(
            {"balance_sheet_date": "2023-12-31", "lag_months": "3.0"})
    line = next(x for x in market_table(analysis).splitlines() if x.startswith("- Balance del 2023-12-31"))
    assert "Rentabilidad FCF simple sobre VE ajustado (2023)" in line
    assert "Rentabilidad FCF simple sobre VE conservador (2023)" in line


@pytest.mark.parametrize("budget", [36, 40, 44, 48, 52, 56])
def test_no_part_of_a_market_with_the_third_rung_starts_with_a_range_row(
        monkeypatch, budget):
    from valor import report

    monkeypatch.setattr(report, "MARKET_BUDGET", budget)
    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    tables = report.market_tables(analysis)
    assert len(tables) > 1
    for part in tables.values():
        first = labels(part)[0]
        assert not first.startswith("Rango"), first
    assert [x for part in tables.values() for x in labels(part)] == labels(market_table(analysis))


@pytest.mark.parametrize("budget", [36, 40, 44, 48, 49, 50, 56, 57, 58, 59, 61])
def test_no_part_of_a_market_with_the_third_rung_splits_a_row_from_its_own_cash_one(monkeypatch, budget):
    from valor import report

    monkeypatch.setattr(report, "MARKET_BUDGET", budget)
    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    tables = report.market_tables(analysis)
    assert len(tables) > 1
    names = labels(market_table(analysis))
    assert [x for part in tables.values() for x in labels(part)] == names
    for part in tables.values():
        first = labels(part)[0]
        before = [n for n in names[:names.index(first)] if not n.startswith("Rango")]
        own = f"{first.removesuffix(' (toda la caja)')} (solo caja propia)"
        assert not before or before[-1] != own, (budget, first)


def test_a_range_with_one_end_a_gap_is_not_written_on_the_first_page():
    from valor.report import range_suffix

    gap = {"value": None, "reason": "missing_input:capex_ppe@2020", "notes": [], "flags": [], "inputs": [],
           "detail": {}, "mark": "—"}
    low = {"value": D("0.05"), "mark": "✓", "notes": [], "flags": [], "inputs": [],
           "detail": {"fiscal_year": 2021, "years_used": [2019, 2020, 2021]}}
    for ends in ((gap, low), (low, gap), (gap, gap), None):
        assert outcome(lambda ends=ends: range_suffix(ends, Notes(2014))) == ""
    assert outcome(lambda: range_suffix((low, low), Notes(2014))) == " (entre 5,0 % y 5,0 % en 2019-2021)"


def test_the_simple_yield_of_the_year_has_no_range_row_when_the_page_prints_no_range():
    analysis = third_link(run())
    for key in ("fcf_simple_yield_adjusted_year_range_low", "fcf_simple_yield_adjusted_year_range_high"):
        analysis["market"]["yields"][key] = {"value": None, "mark": "—", "status": "missing",
                                             "reason": "insufficient_history:needs_3_meaningful_years"}
    names = labels(market_table(analysis))
    here = names.index("Rentabilidad FCF simple sobre VE ajustado (2023)")
    assert not names[here + 1].startswith("Rango")
    assert names.count("Rango en 5 ejercicios") == 1  # the conservative row keeps its own


def test_each_simple_yield_of_the_year_says_why_its_own_first_link_is_missing():
    analysis = third_link(yields_run(company=company(own_cash={"2023": ENTRY})))
    text = market_table(analysis)
    whole = "se muestra porque el FCF normalizado no está disponible (falta «Depreciación del inmovilizado"
    own = "se muestra porque el FCF normalizado no está disponible (falta «Inversión en inmovilizado"
    assert whole in text and own in text
