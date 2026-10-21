from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.select import (
    CONFLICT,
    OK,
    RESTATED,
    Obs,
    resolve_filings,
    select_value,
    split_gated,
)

D = date.fromisoformat


def obs(concept, value, accn, filed, amendment=False):
    return Obs(concept, Decimal(value), accn, D(filed), amendment=amendment)


RFCC = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
REV = Candidate("us-gaap:Revenues", rank=1)  # a lower rank: a different, wider measure
REV_TIED = Candidate("us-gaap:Revenues", rank=0)  # the same rank: a synonym


def test_same_value_in_every_filing_is_ok_and_uses_the_latest_filing():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "100000000", "B", "2021-11-01")])
    assert r.status == OK and r.latest.accession == "B"


def test_rounding_between_filings_is_not_a_restatement():
    # thousands in one filing, millions in the next
    r = resolve_filings([obs("c", "365817400000", "A", "2020-11-01"),
                         obs("c", "365817000000", "B", "2021-11-01")])
    assert r.status == OK


def test_a_later_filing_with_a_different_value_is_a_restatement_keeping_the_original():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01")])
    assert r.status == RESTATED
    assert (r.latest.value, r.original.value) == (Decimal("90000000"), Decimal("100000000"))
    assert (r.latest.accession, r.original.accession) == ("B", "A")


def test_successive_restatements_are_restated_with_the_whole_chain_not_a_conflict():
    # Coca-Cola 2017 cost of sales: 13,256 then 13,255 then 13,721, each report correcting the last
    r = resolve_filings([obs("c", "13256000000", "A", "2018-02-01"),
                         obs("c", "13255000000", "B", "2019-02-01"),
                         obs("c", "13721000000", "C", "2020-02-01")])
    assert r.status == RESTATED and r.distinct == 3
    assert (r.latest.accession, r.latest.value) == ("C", Decimal("13721000000"))
    assert [(o.accession, o.value) for o in r.values] == [
        ("A", Decimal("13256000000")), ("B", Decimal("13255000000")),
        ("C", Decimal("13721000000"))]


def test_a_value_that_reverts_is_still_two_distinct_values():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "100000000", "C", "2022-11-01")])
    assert r.status == RESTATED and r.latest.value == Decimal("100000000") and r.distinct == 2


def test_filings_of_the_same_standing_that_disagree_are_a_conflict():
    r = resolve_filings([obs("c", "100000000", "A", "2020-11-01"),
                         obs("c", "90000000", "B", "2021-11-01"),
                         obs("c", "80000000", "C", "2021-11-01")])  # B and C: same day, both 10-K
    assert r.status == CONFLICT and r.distinct == 2
    assert [o.accession for o in r.values] == ["B", "C"]  # the two that disagree, not the history


def test_an_amendment_supersedes_the_filing_it_amends_even_on_the_same_day():
    r = resolve_filings([obs("c", "100000000", "A", "2021-11-01"),
                         obs("c", "90000000", "A/A", "2021-11-01", amendment=True)])
    assert r.status == RESTATED and r.latest.accession == "A/A"
    assert r.original.accession == "A"


def test_two_concepts_of_equal_rank_with_different_values_conflict_and_list_both():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "A", "2021-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts" and sel.chosen is None
    assert {a["concept"] for a in sel.alternatives} == {RFCC.concept, REV.concept}


def test_a_lower_ranked_concept_with_another_value_is_listed_never_a_conflict():
    # Walmart: Revenues (with membership income) is larger than the contract revenue
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "120000000", "A", "2021-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC and sel.chosen.value == Decimal("100000000")
    assert sel.shadowed == [{"concept": REV.concept, "value": "120000000", "document": "A",
                             "why": "lower_rank"}]


def test_a_lower_ranked_concept_with_the_same_value_is_not_worth_listing():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV, [obs(REV.concept, "100000000", "A", "2021-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC and sel.shadowed == []


def test_only_the_second_candidate_reported_is_used():
    sel = select_value([(RFCC, []), (REV, [obs(REV.concept, "5000000", "A", "2021-11-01")])])
    assert sel.candidate == REV and sel.shadowed == []


def test_nothing_reported_is_none():
    assert select_value([(RFCC, []), (REV, [])]) is None
    assert select_value([]) is None


def test_a_conflict_inside_the_winning_concept_is_reported_before_anything_else():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("100000000", "A"), ("90000000", "B"), ("80000000", "C")]]
    sel = select_value([(REV_TIED, many)])
    assert sel.status == CONFLICT and sel.reason == "conflict:filings:us-gaap:Revenues"


def test_a_conflict_across_filings_lists_every_value_that_disagrees_with_its_filing():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("100000000", "A"), ("90000000", "B"), ("80000000", "C")]]
    sel = select_value([(REV, many)])
    assert [(a["value"], a["document"]) for a in sel.alternatives] == [
        ("100000000", "A"), ("90000000", "B"), ("80000000", "C")]


def test_a_conflict_in_a_lower_ranked_concept_does_not_touch_the_winner():
    many = [obs(REV.concept, v, a, "2021-11-01") for v, a in
            [("110000000", "A"), ("120000000", "B")]]
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]), (REV, many)])
    assert sel.status == OK and sel.candidate == RFCC


def test_a_superseded_concept_is_history_not_a_rival():
    # FY2017 revenue: the old filing used SalesRevenueGoodsNet, the later ones switched tag
    # and restated. The old concept's last report is older than the new one's: restatement.
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "36212000000", "C", "2020-02-01")]),
                        (old, [obs(old.concept, "35410000000", "A", "2018-02-01")])])
    assert sel.status == RESTATED and sel.candidate == RFCC and sel.shadowed == []
    assert (sel.chosen.value, sel.original.value) == (Decimal("36212000000"), Decimal("35410000000"))


def test_a_superseded_concept_plus_two_values_of_the_new_one_is_a_restatement_chain():
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "36000000000", "B", "2019-02-01"),
                                obs(RFCC.concept, "37000000000", "C", "2020-02-01")]),
                        (old, [obs(old.concept, "35000000000", "A", "2018-02-01")])])
    assert sel.status == RESTATED and sel.chosen.value == Decimal("37000000000")
    assert [(h["value"], h["document"]) for h in sel.history] == [
        ("35000000000", "A"), ("36000000000", "B"), ("37000000000", "C")]


def test_equal_rank_concepts_reported_by_the_newest_filing_conflict_even_with_old_history():
    old = Candidate("us-gaap:SalesRevenueGoodsNet", rank=1)
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "C", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "C", "2021-11-01")]),
                        (old, [obs(old.concept, "90000000", "A", "2019-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts"


def test_a_wider_concept_an_older_filing_reported_beside_the_chosen_one_is_not_its_history():
    # The old 10-K tagged both concepts (100 and 110); the new one only the first. 110 was never
    # an earlier version of the 100: it is listed, and the figure is not "restated".
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2020-11-01"),
                                obs(RFCC.concept, "100000000", "B", "2021-11-01")]),
                        (REV, [obs(REV.concept, "110000000", "A", "2020-11-01")])])
    assert sel.status == OK and sel.candidate == RFCC
    assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(REV.concept, "older_filing")]


def test_a_condition_left_out_reports_the_value_it_dropped():
    profit = Candidate("us-gaap:ProfitLoss", rank=0)
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pair = [(profit, []), (income, [obs(income.concept, "20000000", "A", "2021-11-01")])]
    usable, dropped = split_gated(pair, lambda gate, accn: gate == "us-gaap:MinorityInterest")
    assert [c.concept for c, o in usable if o] == [] and dropped == [
        {"concept": income.concept, "value": "20000000", "document": "A",
         "why": "gate:us-gaap:MinorityInterest"}]
    usable, dropped = split_gated(pair, lambda gate, accn: False)
    assert [c.concept for c, o in usable if o] == [income.concept] and dropped == []


def test_a_condition_is_judged_in_the_newest_filing_that_reports_the_period():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pair = [(income, [obs(income.concept, "20000000", "A", "2020-11-01"),
                      obs(income.concept, "20000000", "B", "2021-11-01")])]
    # minorities were tagged in the old filing only: the newest one says there are none
    usable, dropped = split_gated(pair, lambda gate, accn: accn == "A")
    assert dropped == [] and len(usable) == 1
    usable, dropped = split_gated(pair, lambda gate, accn: accn == "B")
    assert len(dropped) == 1 and not [o for _, o in usable if o]


def test_concepts_reported_by_two_filings_of_the_same_standing_are_both_current():
    # two 10-Ks filed the same day (a dual registrant): neither is "newer" than the other
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "120000000", "B", "2021-11-01")])])
    assert sel.status == CONFLICT and sel.reason == "conflict:concepts"


def test_a_renamed_gate_is_judged_in_the_newest_filing_not_in_any_filing():
    # FY2020 dividends: the old 10-K tagged PaymentsOfDividends (100); the later 10-K restates the
    # comparative under PaymentsOfDividendsCommonStock (95) and no longer tags PaymentsOfDividends.
    # The gate on the new concept is "unless PaymentsOfDividends is tagged".
    old = Candidate("us-gaap:PaymentsOfDividends", rank=1)
    new = Candidate("us-gaap:PaymentsOfDividendsCommonStock", rank=0,
                    unless_tagged=("us-gaap:PaymentsOfDividends",))
    per_candidate = [(new, [obs(new.concept, "95000000", "N", "2022-11-01")]),
                     (old, [obs(old.concept, "100000000", "O", "2021-11-01")])]
    # Judged against ANY filing the gate would fire (tagged in O) and 95 would be dropped.
    tagged = {("us-gaap:PaymentsOfDividends", "O")}
    usable, dropped = split_gated(per_candidate, lambda gate, accn: (gate, accn) in tagged)
    assert dropped == []
    sel = select_value(usable)
    assert sel.status == RESTATED and sel.candidate == new
    assert sel.chosen.value == Decimal("95000000")
    assert [(h["value"], h["document"]) for h in sel.history] == [
        ("100000000", "O"), ("95000000", "N")]
