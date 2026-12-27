"""The IFRS mapping (ifrs-full): every chart line has candidates or says why it has none, cash
payments are stored negative, the wider concepts are judgements and the note-only lines are named."""

import tomllib
from importlib import resources

import pytest

from valor.chart import MAPPING_FILES, ChartError, load_for, load_ifrs, load_us_gaap, note_only_lines


def _raw():
    return tomllib.loads(resources.files("valor.data").joinpath("mapping_ifrs.toml")
                        .read_text(encoding="utf-8"))


def test_the_ifrs_table_maps_onto_the_same_chart_with_qualified_concepts():
    chart, mapping = load_ifrs()
    assert mapping.taxonomy == "ifrs-full" and mapping.version == "2026.13"
    assert set(mapping.candidates) == set(chart.ids())
    assert mapping.for_line("revenue")[0].concept == "ifrs-full:Revenue"
    assert mapping.for_line("ebit")[0].concept == "ifrs-full:ProfitLossFromOperatingActivities"
    assert mapping.options["net_change_cash_includes_fx"] is True
    assert load_us_gaap()[0] == chart  # one chart for both standards


def test_every_line_is_written_in_the_table_and_an_empty_one_says_why():
    chart, _ = load_ifrs()
    raw = _raw()
    assert set(raw["line"]) == set(chart.ids())
    text = resources.files("valor.data").joinpath("mapping_ifrs.toml").read_text(encoding="utf-8")
    blocks = text.split("[line.")[1:]
    empty = [b.split("]")[0] for b in blocks if "candidates = []" in b]
    assert empty and all(b.splitlines()[1].startswith("#") for b in blocks
                         if b.split("]")[0] in empty), "an empty IFRS line needs its reason first"


def test_cash_payments_are_stored_negative_and_receipts_positive():
    _, mapping = load_ifrs()
    for line in ("capex_ppe", "capex_intangibles", "acquisitions", "dividends_paid", "buybacks",
                 "debt_repaid", "lease_principal_paid", "interest_paid"):
        assert {c.sign for c in mapping.for_line(line)} == {-1}, line
    for line in ("cfo", "cfi", "cff", "disposals", "share_issuance", "debt_issued", "revenue"):
        assert {c.sign for c in mapping.for_line(line)} == {1}, line


def test_the_wider_concepts_are_judgements_and_rank_below_the_exact_ones():
    _, mapping = load_ifrs()
    interest = [(c.concept, c.judgement) for c in mapping.for_line("interest_expense_debt")]
    assert interest == [("ifrs-full:InterestExpenseOnBorrowings", False),
                        ("ifrs-full:InterestExpense", True), ("ifrs-full:FinanceCosts", True)]
    for line in ("trade_receivables", "trade_payables", "ppe_net", "lt_debt", "provisions"):
        first, *rest = mapping.for_line(line)
        assert not first.judgement and rest and all(c.judgement for c in rest), line
    assert [c.judgement for c in mapping.for_line("liquid_investments")] == [False, True]
    # a narrower fallback is a judgement too: a part of the line stands for all of it
    for line in ("revenue", "dividends_paid", "buybacks", "debt_issued", "debt_repaid"):
        assert [c.judgement for c in mapping.for_line(line)] == [False, True], line


def test_the_ifrs_16_lines_are_the_lease_elements_and_the_ias_17_name_is_the_fallback():
    _, mapping = load_ifrs()
    assert [c.concept for c in mapping.for_line("lease_principal_paid")] == [
        "ifrs-full:PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities",
        "ifrs-full:PaymentsOfFinanceLeaseLiabilitiesClassifiedAsFinancingActivities"]
    assert mapping.for_line("lease_current")[0].concept == "ifrs-full:CurrentLeaseLiabilities"
    assert mapping.for_line("rou_assets")[0].concept == "ifrs-full:RightofuseAssets"
    assert mapping.for_line("lease_interest")[0].concept == "ifrs-full:InterestExpenseOnLeaseLiabilities"


def test_the_lines_without_an_ifrs_element_are_these_and_nothing_else():
    chart, mapping = load_ifrs()
    empty = {line.id for line in chart.lines if not mapping.for_line(line.id)}
    assert empty == {"amort_acquired_intangibles", "other_finance_costs", "client_funds_assets",
                     "client_funds_obligations", "marketable_current", "marketable_noncurrent",
                     "ppe_gross", "commercial_paper", "st_borrowings_other", "temporary_equity",
                     "treasury_shares", "cash_disposal_group", "disposal_gains_investments",
                     "associates_dividends"}


def test_the_depreciation_by_nature_is_ambiguous_and_never_a_figure_of_its_own():
    _, mapping = load_ifrs()
    assert mapping.ambiguous_for("dep_ppe") == ("ifrs-full:DepreciationExpense",)
    assert all(c.concept != "ifrs-full:DepreciationExpense" for line in mapping.candidates
               for c in mapping.for_line(line))


def test_the_note_only_lines_are_chart_lines_and_us_gaap_has_none():
    chart, mapping = load_ifrs()
    assert note_only_lines(mapping, chart) == frozenset(
        {"dep_ppe", "dep_rou", "amort_other", "ppe_gross", "rnd", "sbc", "interest_expense_debt",
         "lease_interest", "dps", "shares_issued", "treasury_shares"})
    assert note_only_lines(load_us_gaap()[1], chart) == frozenset()


@pytest.mark.parametrize("value", [["no_such_line"], "dps", ["dps", "dps"]])
def test_a_note_only_list_that_is_not_a_list_of_chart_lines_is_an_error(value):
    chart, mapping = load_ifrs()
    broken = type(mapping)(mapping.version, mapping.taxonomy, {**mapping.options, "note_only": value},
                           mapping.candidates, mapping.ambiguous)
    with pytest.raises(ChartError, match="note_only"):
        note_only_lines(broken, chart)


def test_the_mapping_of_a_standard_is_chosen_by_name_and_an_unknown_one_is_refused():
    assert set(MAPPING_FILES) == {"us-gaap", "ifrs-full"}
    assert load_for("ifrs-full")[1].taxonomy == "ifrs-full"
    assert load_for("us-gaap")[1].taxonomy == "us-gaap"
    with pytest.raises(ChartError, match="no mapping for the accounting standard"):
        load_for("hgb")


def test_the_judgement_marks_of_the_wider_fallbacks_are_pinned_line_by_line():
    _, mapping = load_ifrs()
    flags = {line: [c.judgement for c in mapping.for_line(line)]
             for line in ("amort_other", "restricted_cash", "capex_ppe", "da_total", "pension_deficit",
                          "sbc", "dps")}
    assert flags == {"amort_other": [True], "restricted_cash": [False, True],
                     "capex_ppe": [False, True], "da_total": [False, False, True],
                     "pension_deficit": [False, True], "sbc": [False, True],
                     "dps": [False, True, True]}


def test_the_dividend_per_share_is_the_all_owners_element_first_and_the_parent_one_a_fallback():
    _, mapping = load_ifrs()
    assert [c.concept for c in mapping.for_line("dps")][:2] == [
        "ifrs-full:DividendsRecognisedAsDistributionsToOwnersPerShare",
        "ifrs-full:DividendsRecognisedAsDistributionsToOwnersOfParentPerShare"]


def test_the_attributable_profit_falls_back_to_the_ordinary_holders_element_as_a_judgement():
    # Diageo (ESEF 2022-2026) tags its attributable profit only with the ordinary-holders element:
    # a part of the owners of the parent (no preference shares), so it is a judgement, ranked second
    _, mapping = load_ifrs()
    assert [(c.concept, c.judgement) for c in mapping.for_line("net_profit_attrib")] == [
        ("ifrs-full:ProfitLossAttributableToOwnersOfParent", False),
        ("ifrs-full:ProfitLossAttributableToOrdinaryEquityHoldersOfParentEntity", True)]


def test_cash_cf_is_the_statements_own_closing_concept_then_the_balance_sheets_in_that_order():
    from valor.chart import load_ifrs

    _, mapping = load_ifrs()
    assert [(c.concept, c.rank) for c in mapping.for_line("cash_cf")] == [
        ("ifrs-full:CashAndCashEquivalentsIfDifferentFromStatementOfFinancialPosition", 0),
        ("ifrs-full:CashAndCashEquivalents", 1)]
