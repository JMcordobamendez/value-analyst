"""The formulas of a bank against the figures of the spec (Bankinter 2025 and 2024)."""

from __future__ import annotations

from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest
from bank_support import bank_grid, record, records, tagged

from valor.banktags import HELD_FOR_SALE
from valor.metrics import bank, equity

# name: (2024, 2025, scale, places), as the spec prints them
ACCEPTANCE = {
    "tbv_per_share": ("6.18", "6.72", 1, 2), "rote": ("17.4", "18.1", 100, 1),
    "return_on_assets": ("0.78", "0.83", 100, 2), "asset_leverage": ("22.2", "21.8", 1, 1),
    "net_interest_on_assets": ("1.94", "1.77", 100, 2), "cost_of_risk": ("0.47", "0.40", 100, 2),
    "efficiency": ("38.4", "36.2", 100, 1), "efficiency_without_charges": ("35.1", "36.0", 100, 1),
    "loans_to_deposits": ("89", "84", 100, 0), "payout": ("50", "49", 100, 0),
    "tbv_growth_with_dividends": (None, "18.0", 100, 1),
}


def shown(val, scale, places):
    assert val.value is not None, val
    return str((val.value * scale).quantize(D(1).scaleb(-places), rounding=ROUND_HALF_UP))


@pytest.mark.parametrize("name", ACCEPTANCE)
def test_the_figures_of_the_acceptance_case(name):
    before, last, scale, places = ACCEPTANCE[name]
    g = bank_grid()
    for year, expected in ((2024, before), (2025, last)):
        if expected is not None:
            assert shown(bank.SERIES[name](g, year), scale, places) == expected, (name, year)


@pytest.mark.parametrize(("gone", "gap", "blocked"), [
    ("customer_loans", "customer_loans_not_answered", ("cost_of_risk", "loans_to_deposits")),
    ("regulatory_charges", "measure_not_recorded:regulatory_charges",
     ("efficiency", "efficiency_without_charges"))])
def test_a_missing_record_is_a_gap(gone, gap, blocked):
    g = bank_grid(entries=records(without=(gone,)))
    for name in blocked:
        val = bank.SERIES[name](g, 2025)
        assert val.value is None and gap in val.reason, val  # wrapped: missing_input:x@y(gap)


def test_a_closing_without_an_answer_is_never_averaged():
    g = bank_grid(entries=records(without=(("customer_loans", 2024),)))
    assert bank.cost_of_risk(g, 2025).value is None
    assert "customer_loans_not_answered" in bank.cost_of_risk(g, 2025).reason


def test_a_record_without_perimeter_is_not_read():
    g = bank_grid(entries=[record("customer_loans", 2025, thousands=1, group=False)])
    got = bank.figure(g, "customer_loans", 2025)
    assert (got.value, got.reason) == (None, "record_without_qualifier:perimeter")


def test_two_tags_that_disagree_are_a_gap():
    raw = tagged(ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9=(
        None, 1, 1))
    val = bank.figure(bank_grid(raw=raw), "loan_impairment", 2025)
    assert (val.value, val.reason) == (None, "bank_tag_conflict:loan_impairment")


def test_a_tag_in_conflict_is_a_gap():
    g = bank_grid(raw=tagged(GrossProfit=(None, "conflict", "conflict")))
    assert "bank_tag_conflict:gross_income" in bank.losses_over_margin(g, 2025).reason


def test_a_tagged_impairment_below_zero_is_a_gap():
    g = bank_grid(raw=tagged(ImpairmentLossOnFinancialAssets=(None, 359_100, -312_500)))
    val = bank.figure(g, "loan_impairment", 2025)
    assert (val.value, val.reason) == (None, "bank_tag_sign:loan_impairment")
    assert "bank_tag_sign" in bank.cost_of_risk(g, 2025).reason
    assert bank.figure(g, "loan_impairment", 2024).value == D(359_100_000)


@pytest.mark.parametrize(("assets_share", "expected"), [("0.0099", True), ("0.0101", False)])
def test_a_business_for_sale(assets_share, expected):
    held = int(D(131_018_892) * D(assets_share))
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, held)}))
    assert (bank.cost_of_risk(g, 2025).value is not None) is expected
    assert bank.rote(g, 2025).value is not None


def test_a_discontinued_result():
    g = bank_grid(raw=tagged(ProfitLossFromDiscontinuedOperations=(None, None, 5)))
    assert bank.net_interest_on_assets(g, 2025).reason == bank.FOR_SALE_GAP
    assert bank.return_on_assets(g, 2025).value is not None


def test_the_grid_of_a_company_holds_the_tags_of_a_bank():
    detail = {"bank": {"2025": {"GrossProfit": "1"}}, "intangibles_total": {"2025": {"Total": "2"}}}
    assert equity.grid_raw(detail) == {"2025": {"GrossProfit": "1", "Total": "2"}}


def test_costs_without_the_depreciation_tag_are_a_gap_not_the_expenses_alone():
    g = bank_grid(raw=tagged(DepreciationAndAmortisationExpense=(None, None, None)))
    assert bank.operating_costs(g, 2025).reason == "measure_not_recorded:operating_costs"


def test_a_held_for_sale_figure_in_conflict_stops_the_ratio():
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, "conflict")}))
    assert bank.cost_of_risk(g, 2025).reason == "bank_tag_conflict:held_for_sale"
