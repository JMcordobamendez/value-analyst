"""The seven lines of Plan 9: what each one is and which concepts feed it."""

import pytest

from valor.chart import load_ifrs, load_us_gaap

NEW = ("impairments", "impairment_goodwill", "impairment_intangibles", "disposal_gains_assets",
       "disposal_gains_investments", "associates_dividends", "associates_undistributed")

US = {
    "impairments": [("us-gaap:AssetImpairmentCharges", 1, True),
                    ("us-gaap:OtherAssetImpairmentCharges", 1, True)],
    "impairment_goodwill": [("us-gaap:GoodwillImpairmentLoss", 1, False)],
    "impairment_intangibles": [("us-gaap:ImpairmentOfIntangibleAssetsExcludingGoodwill", 1, False)],
    "disposal_gains_assets": [("us-gaap:GainLossOnDispositionOfAssets", 1, False),
                              ("us-gaap:GainLossOnSaleOfPropertyPlantEquipment", 1, False),
                              ("us-gaap:GainLossOnSaleOfOtherAssets", 1, False)],
    "disposal_gains_investments": [("us-gaap:GainLossOnSaleOfBusiness", 1, True),
                                   ("us-gaap:GainLossOnSaleOfEquityInvestments", 1, True)],
    "associates_dividends": [
        ("us-gaap:ProceedsFromEquityMethodInvestmentDividendsOrDistributions", 1, False)],
    "associates_undistributed": [
        ("us-gaap:IncomeLossFromEquityMethodInvestmentsNetOfDividendsOrDistributions", 1, False)],
}
# the IFRS concepts a frozen fixture carries: each one is read there, with the sign and the scope below
IFRS_SEEN = {
    "impairments": [
        ("ifrs-full:AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss", 1, True),
        ("ifrs-full:ImpairmentLoss", 1, True)],
    "impairment_goodwill": [("ifrs-full:ImpairmentLossRecognisedInProfitOrLossGoodwill", 1, False)],
    "disposal_gains_assets": [("ifrs-full:AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets", -1, False)],
    "associates_undistributed": [
        ("ifrs-full:AdjustmentsForUndistributedProfitsOfInvestmentsAccountedForUsingEquityMethod", 1, False)],
}
# the IFRS concepts of the mapping that NO frozen fixture carries: written from the taxonomy and from memory,
# unverified. Step 2 moves one to IFRS_SEEN when a fixture proves it, and the rest go to docs/PENDIENTES.md.
IFRS_UNSEEN = {
    "impairment_intangibles": [
        ("ifrs-full:ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill", 1, False)],
}


def test_the_chart_has_99_lines_at_version_2026_6():
    chart, us = load_us_gaap()
    _, ifrs = load_ifrs()
    assert len(chart.lines) == 99
    assert chart.version == "2026.6" and us.version == "2026.7"
    assert ifrs.version == "2026.12"


@pytest.mark.parametrize("line", NEW)
def test_each_new_line_is_a_currency_flow_of_the_cash_flow(line):
    got = load_us_gaap()[0].line(line)
    assert (got.statement, got.kind, got.unit) == ("cf", "flow", "currency")


def test_the_us_candidates_of_the_new_lines_in_order():
    _, us = load_us_gaap()
    seen = {line: [(c.concept, c.sign, c.judgement) for c in us.for_line(line)] for line in NEW}
    assert seen == US


def test_the_ifrs_candidates_a_fixture_carries_are_there_with_their_sign_and_scope():
    _, ifrs = load_ifrs()
    for line, wanted in IFRS_SEEN.items():
        got = [(c.concept, c.sign, c.judgement) for c in ifrs.for_line(line)]
        assert all(w in got for w in wanted), (line, got)


def test_every_ifrs_candidate_of_the_new_lines_is_either_seen_in_a_fixture_or_listed_as_unverified():
    _, ifrs = load_ifrs()
    known = {(line, *w) for table in (IFRS_SEEN, IFRS_UNSEEN)
             for line, wanted in table.items() for w in wanted}
    got = {(line, c.concept, c.sign, c.judgement) for line in NEW for c in ifrs.for_line(line)}
    assert got == known, sorted(got ^ known)  # a name nobody listed is a name nobody checked


def test_the_ifrs_candidates_of_the_new_lines_in_order():
    _, ifrs = load_ifrs()
    seen = {line: [(c.concept, c.sign, c.judgement) for c in ifrs.for_line(line)] for line in NEW}
    # the first candidate with a fact wins: the order is part of the mapping
    assert seen == {line: IFRS_SEEN.get(line, []) + IFRS_UNSEEN.get(line, []) for line in NEW}


def test_the_ifrs_line_of_investments_has_no_candidate_and_says_why():
    _, ifrs = load_ifrs()
    assert ifrs.for_line("disposal_gains_investments") == ()  # Pluxee's 66 millions are not a gain


def test_a_concept_belongs_to_one_line_only():
    for load in (load_us_gaap, load_ifrs):
        chart, mapping = load()
        owners: dict[str, set[str]] = {}
        for line in chart.lines:
            for c in mapping.for_line(line.id):
                owners.setdefault(c.concept, set()).add(line.id)
        for line in NEW:
            for c in mapping.for_line(line):
                assert owners[c.concept] == {line}, c.concept


def test_no_candidate_of_the_new_lines_is_one_the_spec_forbids():
    never = ("RestructuringCostsAndAssetImpairmentCharges", "RestructuringSettlementAndImpairmentProvisions",
             "EquityMethodInvestmentOtherThanTemporaryImpairment", "InventoryWriteDown",
             "GainLossOnSaleOfAccountsReceivable", "ProceedsFromDividendsReceived",
             "AdjustmentsForDepreciationAndAmortisationExpenseAndImpairmentLoss"
             "ReversalOfImpairmentLossRecognisedInProfitOrLoss")
    for load in (load_us_gaap, load_ifrs):
        _, mapping = load()
        found = {c.concept.split(":")[1] for line in NEW for c in mapping.for_line(line)}
        assert not found & set(never)
