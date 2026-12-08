"""The scan of the facts that no line reads and whose name may be an adjustment (Plan 9, A1)."""

from dataclasses import replace

import pytest
from rawfacts import CHART, MAPPING, flow, inst

from valor.adjustments import possible_adjustments, term_of
from valor.chart import Candidate, load_ifrs
from valor.periods import build_year_labels

RAW = [
    flow("Revenues", 2021, 100),
    flow("ImpairmentOfOtherAssets", 2021, 7),
    flow("GainLossOnSaleOfBusinessUnit", 2021, 5),
    flow("GainLossOnDisposalOfEquipment", 2021, 3),
    flow("IncomeLossFromDiscontinuedOperationsOther", 2021, -3),
    flow("GoodwillImpairmentLoss", 2021, 9),  # a candidate of a line: the mapping reads it
    flow("ImpairmentOfInventory", 2021, 4),  # a write-down of inventories is a loss of the business
    flow("RestructuringCostsAndAssetImpairmentCharges", 2021, 11),
    flow("ImpairmentOfNothing", 2021, 0),  # tagged zero: nothing to correct
    flow("ImpairmentOfOwnThing", 2021, 8, prefix="co"),  # a company extension is a gap of its own
    flow("ImpairmentOfLateThing", 2021, 6, form="10-Q"),  # not an annual report
    flow("GainLossOnSaleOfAccountsReceivable", 2021, 2),  # the cost of factoring
]


def scan(raw, chart=CHART, mapping=MAPPING):
    return possible_adjustments(raw, chart, mapping, build_year_labels(raw))


def test_the_scan_lists_what_no_line_reads_by_year_term_and_name():
    found = possible_adjustments(RAW, CHART, MAPPING, build_year_labels(RAW))
    assert found == {"2021": [
        {"concept": "IncomeLossFromDiscontinuedOperationsOther", "term": "discontinued"},
        {"concept": "GainLossOnDisposalOfEquipment", "term": "disposal_assets"},
        {"concept": "GainLossOnSaleOfBusinessUnit", "term": "disposal_investments"},
        {"concept": "ImpairmentOfOtherAssets", "term": "impairment"}]}


def test_an_ifrs_concept_of_the_taxonomy_is_scanned_like_a_us_one():
    chart, mapping = load_ifrs()
    raw = [flow("Revenue", 2021, 100, taxonomy="ifrs-full"),
           flow("GainsLossesOnDisposalsOfInvestments", 2021, 66, taxonomy="ifrs-full"),
           flow("AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", 2021, 3, taxonomy="ifrs-full")]
    found = possible_adjustments(raw, chart, mapping, build_year_labels(raw))
    assert found == {"2021": [
        {"concept": "GainsLossesOnDisposalsOfInvestments", "term": "disposal_investments"}]}


def test_the_term_is_read_from_the_name():
    assert term_of("ImpairmentOfLongLivedAssets") == "impairment"
    assert term_of("DisposalGroupNotDiscontinuedOperationGainLossOnDisposal") == "disposal_assets"
    assert term_of("GainLossOnSaleOfSecuritiesNet") == "disposal_investments"
    assert term_of("GainLossOnSaleOfEquityInvestments") == "disposal_investments"
    assert term_of("DepreciationAmortisationAndImpairmentLoss") is None  # bundled with the D&A
    assert term_of("ImpairmentOfInvestmentsAccountedForUsingTheEquityMethod") is None
    assert term_of("Revenues") is None
    assert term_of("IncomeLossFromDiscontinuedOperationsNetOfTaxPerDilutedShare") is None  # per share
    assert term_of("ImpairmentOfLongLivedAssetsPerBasicShare") is None
    assert term_of("CashProvidedByUsedInOperatingActivitiesDiscontinuedOperations") is None
    assert term_of("CashFlowsFromUsedInInvestingActivitiesDiscontinuedOperations") is None
    assert term_of("IncomeLossFromDiscontinuedOperationsNetOfTax") == "discontinued"


# ---- the filters of the scan, each exercised on both sides


def concepts(found, year="2021"):
    return [e["concept"] for e in found.get(year, [])]


def test_an_annual_report_counts_whether_or_not_it_is_an_amendment():
    raw = [flow("ImpairmentOfAmendedThing", 2021, 5, form="10-K/A"),
           flow("ImpairmentOfPlainThing", 2021, 5, form="10-K")]
    assert concepts(scan(raw)) == ["ImpairmentOfAmendedThing", "ImpairmentOfPlainThing"]


def test_a_quarterly_report_is_not_scanned_and_nor_is_a_fact_of_a_short_period():
    raw = [flow("ImpairmentOfYearThing", 2021, 5),
           flow("ImpairmentOfQuarterForm", 2021, 5, form="10-Q"),
           # a three-month duration inside an annual report (the fourth quarter)
           flow("ImpairmentOfQuarterSpan", 2021, 5, start="2021-07-01", end="2021-09-30")]
    assert concepts(scan(raw)) == ["ImpairmentOfYearThing"]


def test_an_instant_is_not_an_adjustment_of_the_year():
    raw = [flow("ImpairmentOfYearThing", 2021, 5), inst("ImpairmentOfBalanceThing", 2021, 5)]
    assert concepts(scan(raw)) == ["ImpairmentOfYearThing"]


def test_an_extension_concept_is_not_scanned_and_a_standard_one_is():
    raw = [flow("ImpairmentOfOwnThing", 2021, 8, prefix="co"),
           flow("ImpairmentOfStandardThing", 2021, 8)]
    assert scan(raw) == {"2021": [{"concept": "ImpairmentOfStandardThing", "term": "impairment"}]}


def test_a_negative_amount_is_an_adjustment_and_a_zero_is_not():
    raw = [flow("ImpairmentReversalThing", 2021, -4), flow("ImpairmentZeroThing", 2021, 0)]
    assert concepts(scan(raw)) == ["ImpairmentReversalThing"]


def test_a_concept_a_line_reads_is_not_a_possible_adjustment():
    raw = [flow("GoodwillImpairmentLoss", 2021, 9), flow("ImpairmentOfOtherAssets", 2021, 7)]
    assert any(c.concept == "us-gaap:GoodwillImpairmentLoss"
               for line in CHART.ids() for c in MAPPING.for_line(line))
    assert concepts(scan(raw)) == ["ImpairmentOfOtherAssets"]


def test_a_concept_used_as_a_gate_is_not_a_possible_adjustment():
    line = next(i for i in CHART.ids() if MAPPING.for_line(i))
    gated = replace(MAPPING.for_line(line)[0], unless_tagged=("us-gaap:ImpairmentOfGateThing",))
    mapping = replace(MAPPING, candidates={**MAPPING.candidates, line: (gated, *MAPPING.for_line(line)[1:])})
    assert isinstance(gated, Candidate)
    raw = [flow("ImpairmentOfGateThing", 2021, 5), flow("ImpairmentOfOtherThing", 2021, 5)]
    assert concepts(scan(raw, CHART, mapping)) == ["ImpairmentOfOtherThing"]
    assert concepts(scan(raw)) == ["ImpairmentOfGateThing", "ImpairmentOfOtherThing"]


def test_the_year_is_the_fiscal_year_of_the_period_and_the_years_come_in_order():
    raw = [flow("ImpairmentOfLaterThing", 2021, 5), flow("ImpairmentOfEarlierThing", 2020, 5)]
    found = scan(raw)
    assert list(found) == ["2020", "2021"]
    assert concepts(found, "2020") == ["ImpairmentOfEarlierThing"]
    assert concepts(found, "2021") == ["ImpairmentOfLaterThing"]


def test_the_same_concept_twice_in_a_year_is_listed_once_and_entries_come_sorted_by_term_then_name():
    raw = [flow("ImpairmentOfZThing", 2021, 5), flow("ImpairmentOfAThing", 2021, 5),
           flow("ImpairmentOfAThing", 2021, 5, accn="A2022", fy=2022, filed="2021-11-02"),
           flow("GainLossOnDisposalOfBThing", 2021, 5),
           flow("IncomeLossFromDiscontinuedOperationsCThing", 2021, 5)]
    assert scan(raw) == {"2021": [
        {"concept": "IncomeLossFromDiscontinuedOperationsCThing", "term": "discontinued"},
        {"concept": "GainLossOnDisposalOfBThing", "term": "disposal_assets"},
        {"concept": "ImpairmentOfAThing", "term": "impairment"},
        {"concept": "ImpairmentOfZThing", "term": "impairment"}]}


def test_nothing_to_report_is_an_empty_scan():
    assert scan([flow("Revenues", 2021, 100)]) == {}
    assert scan([]) == {}


# ---- the names that are never a candidate, each by itself


@pytest.mark.parametrize("name", [
    "RestructuringCostsAndAssetImpairmentCharges", "RestructuringSettlementAndImpairmentProvisions",
    "EquityMethodInvestmentOtherThanTemporaryImpairment", "InventoryWriteDown",
    "EquitySecuritiesWithoutReadilyDeterminableFairValueImpairmentLossAnnualAmount",
    "GainLossOnSaleOfAccountsReceivable"])
def test_an_exact_name_that_is_never_a_candidate(name):
    assert term_of(name) is None


@pytest.mark.parametrize("name", [
    "ImpairmentOfInventory", "ImpairmentOfInventories", "ImpairmentOfTradeReceivables",
    "ImpairmentOfCreditLossThing", "ImpairmentOfFinancialInstruments", "ImpairmentOfFinancialAssets",
    "ImpairmentRestructuringThing", "ImpairmentOfEquityMethodThing", "ImpairmentOfEquitySecuritiesThing",
    "DepreciationAndAmortisationImpairmentThing", "DepreciationAmortisationImpairmentThing",
    "DepreciationAndAmortizationImpairmentThing", "ImpairmentPerShareThing", "ImpairmentPerBasicThing",
    "ImpairmentPerDilutedThing", "DiscontinuedOperationsCashProvidedByThing",
    "DiscontinuedOperationsCashFlowsThing", "DiscontinuedOperationsOperatingActivitiesThing",
    "DiscontinuedOperationsInvestingActivitiesThing", "DiscontinuedOperationsFinancingActivitiesThing"])
def test_a_word_that_makes_a_name_never_a_candidate(name):
    assert term_of(name) is None


@pytest.mark.parametrize(("name", "term"), [
    ("ImpairmentOfThing", "impairment"),
    ("IncomeLossFromDiscontinuedOperationsThing", "discontinued"),
    ("IncomeLossFromDiscontinuedOperationsGainLossOnDisposal", "discontinued"),  # discontinued wins
    ("ImpairmentOfDiscontinuedThing", "impairment"),  # impairment wins
    ("DisposalGroupNotDiscontinuedOperationGainLossOnDisposal", "disposal_assets"),
    ("GainLossOnDisposalOfThing", "disposal_assets"),
    ("GainLossOnSaleOfEquipmentThing", "disposal_assets"),
    ("GainsLossesOnSaleOfEquipmentThing", "disposal_assets"),
    ("GainLossOnDisposalOfInvestmentThing", "disposal_investments"),
    ("GainLossOnSaleOfBusinessThing", "disposal_investments"),
    ("GainLossOnSaleOfSecuritiesThing", "disposal_investments"),
    ("GainLossOnSaleOfSubsidiaryThing", "disposal_investments"),
    ("GainsLossesOnSaleOfSubsidiaryThing", "disposal_investments")])
def test_the_term_of_each_branch(name, term):
    assert term_of(name) == term


@pytest.mark.parametrize("name", ["Revenues", "SaleOfStockThing", "ProceedsFromSaleOfThing",
                                  "NetIncomeLoss", "GainOnSomethingElse"])
def test_a_name_with_no_hint_has_no_term(name):
    assert term_of(name) is None
