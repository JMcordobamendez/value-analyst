"""The underwriting figures of an insurer (spec of insurers, B and C), by hand."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from insurer_support import YEARS, grid, record, records

from valor import insurer as filed
from valor.metrics import insurer
from valor.model import Status
from valor.reasons import cell_sentence, name_es


def value(found):
    assert found.value is not None, found.reason
    return round(float(found.value), 4)


def test_the_result_the_margin_and_the_span_of_four_years():
    g = grid()
    assert [insurer.underwriting_result(g, y).value for y in YEARS] == [80, -70, 100, 120]
    assert [value(insurer.underwriting_margin(g, y)) for y in YEARS] == [0.08, -0.0636, 0.0833, 0.0923]
    span = insurer.margin_span(g, YEARS)
    assert (span["first"], span["last"], span["worst_year"]) == ("2022", "2025", "2023")
    assert D(span["margin"]["value"]) == D("0.05")  # 230 over 4600


def test_two_years_are_no_span_and_a_missing_year_is_no_mean_of_the_others():
    assert insurer.margin_span(grid(), [2024, 2025])["margin"]["reason"] == insurer.SPAN_SHORT
    g = grid(changed={filed.REINSURANCE: {2023: "drop"}})
    span = insurer.margin_span(g, YEARS)
    assert (span["margin"]["value"], span["margin"]["reason"], span["worst_year"]) == (
        None, "span_year_missing:2023", None)


def test_a_year_the_list_skips_is_a_missing_year_too():
    span = insurer.margin_span(grid(), [2022, 2024, 2025])
    assert (span["margin"]["value"], span["margin"]["reason"], span["worst_year"]) == (
        None, "span_year_missing:2023", None)


def test_a_year_with_no_revenue_leaves_the_span_without_a_mean():
    span = insurer.margin_span(grid(changed={filed.REVENUE: {2024: 0}, filed.EXPENSES: {2024: -100},
                                             filed.RESULT: {2024: 100}}), YEARS)
    assert (span["margin"]["value"], span["margin"]["reason"]) == (None, "span_year_missing:2024")


def test_a_missing_or_conflicting_figure_is_never_a_zero():
    for changed in ({filed.EXPENSES: {2025: None}}, {filed.RESULT: {2025: 50}}):
        found = insurer.underwriting_result(grid(changed=changed), 2025)
        assert (found.value, found.reason) == (None, insurer.UNPROVED), changed
    found = insurer.underwriting_result(grid(changed={filed.REINSURANCE: {2025: None}}), 2025)
    assert (found.value, found.reason) == (None, insurer.TAG_CONFLICT)
    assert insurer.figure(grid(changed={filed.LIABILITIES: {2025: None}}), "insurance_liabilities",
                          2025).reason == insurer.TAG_CONFLICT


def test_a_result_already_after_reinsurance_is_not_reduced_twice():
    g = grid(changed={filed.RESULT: {2025: 120}})
    assert insurer.underwriting_result(g, 2025).value == 120


def test_a_result_before_reinsurance_counts_only_with_a_reinsurance_sign_somebody_read():
    before = {filed.RESULT: {2025: 140}}  # revenue less expenses: the reinsurance is not in it
    found = insurer.underwriting_result(grid(changed=before), 2025)
    assert (found.value, found.reason) == (None, insurer.UNSIGNED)
    entries = records(extra=[record("reinsurance_result", 2025, -20)])
    assert insurer.underwriting_result(grid(entries=entries, changed=before), 2025).value == 120


def test_the_unproved_sign_never_comes_back():
    """``filed.underwriting`` answers ``(None, True)``: adding the tag anyway would give 160 here."""
    g = grid(changed={filed.RESULT: {2025: 140}, filed.REINSURANCE: {2025: 20}})
    for found in (insurer.underwriting_result(g, 2025), insurer.underwriting_margin(g, 2025)):
        assert found.value is None and insurer.UNSIGNED in found.reason
    assert insurer.margin_span(g, YEARS)["margin"]["reason"] == "span_year_missing:2025"


def test_with_no_reinsurance_at_all_the_gap_names_the_figure_to_copy():
    found = insurer.underwriting_result(grid(changed={filed.REINSURANCE: {2025: "drop"}}), 2025)
    assert (found.value, found.reason) == (None, "measure_not_recorded:reinsurance_result")


def test_a_year_the_page_shows_without_reinsurance_has_nothing_to_add():
    entries = records(extra=[record("reinsurance_result", 2025, effect="absent")])
    for tagged in ("drop", 0):
        changed = {filed.RESULT: {2025: 140}, filed.REINSURANCE: {2025: tagged}}
        found = insurer.underwriting_result(grid(entries=entries, changed=changed), 2025)
        assert (found.value, found.reason) == (140, None), tagged


@pytest.mark.parametrize("given", [{"value": 20}, {"effect": "absent"}, {"value": 0}])
def test_a_record_against_the_tag_is_a_conflict_that_names_both_figures(given):
    """The tag says -20: a record of the other sign, or one that says there is none, is not believed."""
    entries = records(extra=[record("reinsurance_result", 2025, **given)])
    g = grid(entries=entries, changed={filed.RESULT: {2025: 140}})
    recorded = "absent" if "effect" in given else str(given["value"])
    reason = f"insurance_record_against_tag:reinsurance_result:-20:{recorded}:EUR"
    found = insurer.figure(g, "reinsurance_result", 2025)
    assert (found.value, found.reason, found.status) == (None, reason, Status.CONFLICT)
    result = insurer.underwriting_result(g, 2025)
    assert (result.value, result.reason) == (None, reason)
    assert reason in insurer.underwriting_margin(g, 2025).reason


def test_a_record_against_the_tag_of_a_term_the_identity_needs_says_so_too():
    entries = records(extra=[record("insurance_service_result", 2025, -120)])
    found = insurer.underwriting_result(grid(entries=entries), 2025)
    assert found.reason == "insurance_record_against_tag:insurance_service_result:120:-120:EUR"


def test_a_record_of_the_same_sign_and_another_amount_wins_and_says_both():
    entries = records(extra=[record("reinsurance_result", 2025, -25)])
    g = grid(entries=entries, changed={filed.RESULT: {2025: 140}})
    note = "insurance_record_over_tag:reinsurance_result:-20:-25:EUR"
    found = insurer.underwriting_result(g, 2025)
    assert found.value == 115 and note in found.notes
    close = records(extra=[record("reinsurance_result", 2025, D("-20.05"))])  # within the rounding
    same = insurer.figure(grid(entries=close), "reinsurance_result", 2025)
    assert not [n for n in same.notes if n.startswith("insurance_record")]


def test_the_two_sentences_of_a_record_that_differs_from_the_tag_name_both_figures():
    against = cell_sentence("insurance_record_against_tag:reinsurance_result:-20000000:20000000:EUR")
    assert "-20,0 M EUR" in against and "(20,0 M EUR)" in against and "reaseguro" in against.lower()
    none = cell_sentence("insurance_record_against_tag:reinsurance_result:-20000000:absent:")
    assert "-20,0 M" in none and "no hay" in none
    over = cell_sentence("insurance_record_over_tag:insurance_assets:20000000:25000000:EUR")
    assert "20,0 M EUR" in over and "25,0 M EUR" in over


def test_one_tag_with_two_values_is_not_said_to_be_two_tags():
    assert "dos etiquetas" not in cell_sentence(insurer.TAG_CONFLICT)


def test_the_written_premiums_grow_as_recorded():
    entries = records(extra=[record("gross_written_premiums", y, v) for y, v in ((2023, 1000), (2024, 1100))])
    g = grid(entries=entries)
    assert insurer.written_growth(g, 2024).value == D("0.1")
    assert insurer.written_growth(g, 2025).value is None
    assert insurer.written_growth(g, 2022).reason == "first_year_of_standard:2022"


def test_revenue_comes_from_its_tag_or_from_nowhere():
    g = grid(changed={filed.REVENUE: {2025: "drop"}},
             entries=records(extra=[record("gross_written_premiums", 2025, 1400)]))
    assert insurer.figure(g, "insurance_revenue", 2025).reason == insurer.NO_REVENUE
    assert insurer.underwriting_margin(g, 2025).value is None


def test_a_record_replaces_the_tag_and_the_difference_is_said():
    entries = records(extra=[record("insurance_service_expenses", 2025, 1200)])
    g = grid(entries=entries, changed={filed.RESULT: {2025: 80}})
    assert insurer.underwriting_result(g, 2025).value == 80
    assert insurer.tag_differences(g, [2025]) == [
        {"line": "insurance_service_expenses", "year": "2025", "tagged": "1160", "recorded": "1200"}]


def test_a_few_payables_are_not_the_insurance_liability():
    """Línea Directa tags under this name 2,752 thousand of payables to policyholders, where the liability is
    853.5 million; the total liabilities of this test are invented."""
    total = {"total_liabilities": [1_000_000_000] * 4}
    changed = {filed.LIABILITIES: {2025: "drop"}, filed.ISSUED_LIABILITIES: {2025: 2_752_000}}
    g = grid(lines=total, changed=changed)
    assert insurer.figure(g, "insurance_liabilities", 2025).value is None
    assert insurer.tag_differences(g, [2025]) == []
    whole = grid(lines=total, changed={**changed, filed.ISSUED_LIABILITIES: {2025: 853_500_000}})
    assert insurer.figure(whole, "insurance_liabilities", 2025).value == 853_500_000


def test_a_service_result_that_holds_the_investments_proves_nothing():
    """The label of p. 18 of Línea Directa covers insurance and investments: typed as the result of the
    service, no identity closes. The 41,785 of investments is invented."""
    revenue, expenses, reinsurance = D(1_076_705_000), D(985_120_000), D(-14_163_000)
    assert filed.underwriting(revenue, expenses, D(77_422_000 + 41_785_000), reinsurance) is None
    assert filed.underwriting(revenue, expenses, D(77_422_000), reinsurance) == (D(77_422_000), False)


def test_the_first_year_of_the_standard_has_no_growth_and_the_next_one_has():
    g = grid()
    assert insurer.revenue_growth(g, 2022).reason == "first_year_of_standard:2022"
    assert value(insurer.revenue_growth(g, 2023)) == 0.1


def test_the_margin_after_the_costs_outside_the_service_result():
    g = grid()
    assert insurer.underwriting_margin_after_other(g, 2025).reason == insurer.NO_OTHER
    entries = records(extra=[record("non_attributable_expenses", 2025, 16)])
    assert value(insurer.underwriting_margin_after_other(grid(entries=entries), 2025)) == 0.08  # 104 / 1300
    silent = records(without=[("non_attributable_expenses", 2025)])
    found = insurer.underwriting_margin_after_other(grid(entries=silent), 2025)
    assert found.value is None and "non_attributable_expenses" in found.reason


def test_a_merger_cuts_the_growth_and_the_mean_of_the_years_around_it():
    merger = [{"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}]
    g = grid(events=merger)
    assert insurer.revenue_growth(g, 2024).reason == "accounting_break_perimeter:2024"
    # the year of a change of perimeter is cut on both its sides (``breaks.between``)
    assert insurer.revenue_growth(g, 2025).reason == "accounting_break_perimeter:2024"
    assert insurer.revenue_growth(g, 2023).value is not None
    assert insurer.revenue_growth(grid(), 2025).value is not None
    found = insurer.margin_span(g, list(YEARS))
    assert found["margin"]["value"] is None and found["margin"]["reason"] == "accounting_break_perimeter:2024"
    assert found["worst_year"] is None
    assert insurer.margin_span(grid(), list(YEARS))["margin"]["value"] is not None


def test_a_measure_of_the_catalogue_is_named_in_spanish_wherever_a_gap_names_it():
    for measure in ("investment_result", "own_funds", "non_attributable_expenses", "insurance_finance_result",
                    "past_claims_estimate", "gross_written_premiums", "hybrid_capital"):
        assert name_es(measure) != measure and "_" not in name_es(measure), measure
