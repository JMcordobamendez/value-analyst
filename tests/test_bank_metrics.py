"""The formulas of a bank against the figures of the spec (Bankinter 2025 and 2024)."""

from __future__ import annotations

from datetime import date
from decimal import ROUND_HALF_UP
from decimal import Decimal as D

import pytest
from bank_support import bank_grid, qualifiers_of, record, records, tagged
from pdf_support import Page, make_pdf

from valor import printed as printed_command
from valor.banktags import HELD_FOR_SALE
from valor.metrics import bank, equity
from valor.metrics import market as mk
from valor.model import Fact, Source, Status
from valor.store import Company, Store

LEI = "lei:959800TEST0000000000"

# name: (2024, 2025, scale, places), as the spec prints them
ACCEPTANCE = {
    "tbv_per_share": ("6.18", "6.72", 1, 2), "rote": ("17.4", "18.1", 100, 1),
    "return_on_assets": ("0.78", "0.83", 100, 2), "asset_leverage": ("22.2", "21.8", 1, 1),
    "net_interest_on_assets": ("1.94", "1.77", 100, 2), "cost_of_risk": ("0.47", "0.40", 100, 2),
    "efficiency": ("38.4", "36.2", 100, 1), "efficiency_without_charges": ("35.1", "36.0", 100, 1),
    "loans_to_deposits": ("89", "84", 100, 0), "payout": ("50", "49", 100, 0),
    "tbv_growth_with_dividends": (None, "18.0", 100, 1),
    "bad_loan_ratio": ("2.11", "1.94", 100, 2), "cet1_ratio": ("12.4", "12.7", 100, 1),
    "cet1_headroom": ("4.4", "4.4", 100, 1), "bond_gap": ("-5.4", "-0.8", 100, 1),
    "lcr": (None, "181", 100, 0),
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
     ("efficiency", "efficiency_without_charges")),
    ("cet1_requirement", "measure_not_recorded:cet1_requirement", ("cet1_headroom",))])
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


def test_a_printed_ratio_that_does_not_follow_from_its_amounts():
    entries = [*records(without=(("bad_loan_ratio", 2025),)),
               record("bad_loan_ratio", 2025, percent="1.95", base="loans_and_guarantees")]
    g = bank_grid(entries=entries)
    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loans_disagree"
    assert bank.bad_loans(g, 2025).reason == "bad_loans_disagree"
    assert bank.uncovered_bad_loans(g, 2025).value is None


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


def instead(measure, year, **said):
    """The records with that of ``measure`` and ``year`` replaced by one that says ``said``."""
    said = {**qualifiers_of(measure, year), **said}
    return bank_grid(entries=[*records(without=((measure, year),)), record(measure, year, **said)])


def test_the_grid_of_a_company_holds_the_tags_of_a_bank():
    detail = {"bank": {"2025": {"GrossProfit": "1"}}, "intangibles_total": {"2025": {"Total": "2"}}}
    assert equity.grid_raw(detail) == {"2025": {"GrossProfit": "1", "Total": "2"}}


def test_costs_without_the_depreciation_tag_are_a_gap_not_the_expenses_alone():
    g = bank_grid(raw=tagged(DepreciationAndAmortisationExpense=(None, None, None)))
    assert bank.operating_costs(g, 2025).reason == "measure_not_recorded:operating_costs"


def test_a_held_for_sale_figure_in_conflict_stops_the_ratio():
    g = bank_grid(raw=tagged(**{HELD_FOR_SALE: (None, None, "conflict")}))
    assert bank.cost_of_risk(g, 2025).reason == "bank_tag_conflict:held_for_sale"


def test_a_ratio_and_a_base_on_different_exposures():
    g = instead("bad_loan_base", 2025, thousands=93_184_129, base="loans")
    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loan_bases_differ"
    assert bank.bad_loans(g, 2025).reason == "bad_loan_bases_differ"


def test_a_base_of_zero_agrees_with_no_ratio():
    g = instead("bad_loan_base", 2025, thousands=0)
    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loans_disagree"


@pytest.mark.parametrize(("percent", "agrees"), [("67.89", True), ("70.00", False)])
def test_the_printed_coverage_against_its_amounts(percent, agrees):
    g = bank_grid(entries=[*records(), record("coverage_printed", 2025, percent=percent,
                                          base="loans_and_guarantees")])
    for formula in (bank.coverage, bank.credit_provisions):
        got = formula(g, 2025)
        assert (got.value is not None) is agrees, got
        assert agrees or got.reason == "coverage_disagrees", got


def test_capital_and_weighted_assets_of_two_sets_of_rules():
    g = instead("risk_weighted_assets", 2025, thousands=45_453_891, rules="transitional")
    assert bank.cet1_ratio(g, 2025).reason == "cet1_bases_differ"


def test_a_printed_capital_ratio_that_does_not_follow_from_its_amounts():
    g = instead("cet1_ratio_printed", 2025, percent="13.00")
    assert bank.cet1_ratio(g, 2025).reason == "cet1_disagrees"


@pytest.mark.parametrize("measure", ["bad_loans", "bad_loan_base", "bad_loan_ratio"])
def test_any_of_the_three_bad_loan_figures_on_another_exposure(measure):
    said = {"percent": "1.94"} if measure == "bad_loan_ratio" else {"thousands": 1_811_685}
    g = instead(measure, 2025, base="loans", **said)
    assert bank.bad_loan_ratio(g, 2025).reason == "bad_loan_bases_differ"


def test_the_coverage_of_a_bank_that_prints_none_comes_from_its_amounts():
    got = bank.coverage(bank_grid(), 2025)
    assert got.value.quantize(D("0.001")) == D("0.679")  # 1,230,032 / 1,811,685
    assert bank.coverage(bank_grid(entries=records(without=(("credit_provisions", 2025),))), 2025).value \
        is None


def without_the_printed_ratio(rules, capital_rules=None):
    """2025 with capital and weighted assets recorded and no printed CET1 ratio."""
    said = {"as_of": "2025-12-31"}
    return bank_grid(entries=[
        *records(without=(("cet1_ratio_printed", 2025), ("cet1_capital", 2025),
                          ("risk_weighted_assets", 2025))),
        record("cet1_capital", 2025, thousands=5_781_431, rules=capital_rules or rules, **said),
        record("risk_weighted_assets", 2025, thousands=45_453_891, rules=rules, **said)])


def sentences(g):
    value = mk.Val("price", D(10), Status.OFFICIAL)
    return bank.block(g, [2024, 2025], mk.Market(value, value, value, None, None))["sentences"]


def test_transitional_capital_is_said_even_with_no_printed_ratio():
    said = sentences(without_the_printed_ratio("transitional"))
    assert (said["rules"], said["capital_date"]) == ("transitional", "2025-12-31")


def test_two_sets_of_rules_say_neither_and_give_no_ratio():
    g = without_the_printed_ratio("transitional", capital_rules="full")
    assert sentences(g)["rules"] is None
    assert bank.cet1_ratio(g, 2025).reason == "cet1_bases_differ"


def test_the_command_takes_a_liquidity_ratio_of_958_per_cent(tmp_path):
    """FinecoBank prints 958 %: a percentage over 100 is not an error for this measure."""
    line = "The liquidity coverage ratio of the group was 958% at the close"
    pages = [Page(title="Liquidity", years=None, note="Invented.",
                  rows=((line, None, None), ("The accounts were drawn up by the board and audited", None,
                                             None)))]
    facts = [Fact(LEI, "revenue", 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=D(1))]
    store = Store(tmp_path / "valor.sqlite")
    try:
        store.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
        held = printed_command.add_printed_measure(
            store, company_id=LEI, measure="lcr", fiscal_year=2025, value="958", scale=None, page=1,
            pdf=make_pdf(tmp_path / "annual.pdf", pages), quotes=[line], reason="printed in the report",
            definition=None, definition_page=None, facts=facts, today=date(2026, 12, 27),
            reporting_currency="EUR", kind="bank",
            qualifiers={"perimeter": "group", "average": "closing"})
    finally:
        store.close()
    assert held.value == D("9.58")


@pytest.mark.parametrize(("group", "said"), [(True, True), (False, False)])
def test_hedges_are_said_only_from_a_record_of_the_group(group, said):
    hedges = record("bond_hedges", 2025, thousands=-366_800, group=group)
    assert sentences(bank_grid(entries=[*records(), hedges]))["hedges"] is said
