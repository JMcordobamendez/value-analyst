from datetime import date
from decimal import Decimal

from valor.chart import Candidate
from valor.select import (
    CONFLICT,
    OK,
    OVERRIDDEN,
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


def _both_orders(pairs):
    return select_value(pairs), select_value(list(reversed(pairs)))


def test_a_sibling_measure_beside_the_abandoned_concept_is_not_history():
    # Revenues (rank 1) and SalesRevenueGoodsNet (rank 4) were both tagged in the old 10-Ks with
    # their own values; the new 10-K only tags the preferred concept. The narrower measure was
    # never an earlier version of the figure: listed, not folded into a fake restatement.
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    mid = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "1000000000", "K18", "2019-02-15")]),
             (mid, [obs(mid.concept, "1000000000", "K16", "2017-02-15"),
                    obs(mid.concept, "1000000000", "K17", "2018-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K16", "2017-02-15"),
                       obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    for sel in _both_orders(pairs):
        assert sel.status == OK and sel.candidate == new and sel.history == []
        assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(narrow.concept, "older_filing")]


def test_of_two_abandoned_concepts_in_one_old_filing_only_the_best_ranked_is_history():
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    mid = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (mid, [obs(mid.concept, "1000000000", "K17", "2018-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    for sel in _both_orders(pairs):
        assert sel.status == RESTATED and sel.original.value == Decimal("1000000000")
        assert [(h["concept"], h["document"]) for h in sel.history] == [
            (mid.concept, "K17"), (new.concept, "K18")]
        assert [(s["concept"], s["why"]) for s in sel.shadowed] == [(narrow.concept, "older_filing")]


def test_tied_concepts_pool_their_reports_whatever_the_input_order():
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "B", "2021-11-01")]),
             (cap, [obs(cap.concept, "4000000", "A", "2020-11-01"),
                    obs(cap.concept, "5000000", "B", "2021-11-01")])]
    first, second = _both_orders(pairs)
    for sel in (first, second):
        assert sel.status == RESTATED and sel.chosen.value == Decimal("5000000")
        assert sel.original.value == Decimal("4000000")
    assert first == second


def test_an_override_stays_in_force_when_a_newer_filing_reports_another_concept():
    override = Candidate("acme:SubscriptionRevenue", judgement=True, rank=-1)
    gross = Candidate("us-gaap:GrossProfit", rank=0)
    pairs = [(gross, [obs(gross.concept, "31000000", "A21", "2021-11-01")]),
             (override, [obs(override.concept, "33000000", "A20", "2020-11-01")])]
    for sel in _both_orders(pairs):
        assert sel.status == OK and sel.candidate == override and sel.candidate.judgement
        assert sel.chosen.value == Decimal("33000000") and sel.history == []
        assert sel.shadowed == [{"concept": gross.concept, "value": "31000000",
                                 "document": "A21", "why": OVERRIDDEN}]


def test_the_gate_is_judged_in_the_newest_filing_overall_not_the_candidates_own():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    other = Candidate("us-gaap:ProfitLoss", rank=0)
    pairs = [(income, [obs(income.concept, "20000000", "A", "2020-11-01")]),
             (other, [obs(other.concept, "25000000", "B", "2021-11-01")])]
    usable, dropped = split_gated(pairs, lambda gate, accn: accn == "B")
    assert dropped == [{"concept": income.concept, "value": "20000000", "document": "A",
                        "why": "gate:us-gaap:MinorityInterest"}]
    assert [c.concept for c, o in usable if o] == [other.concept]


def test_the_gate_trace_reports_the_newest_value_the_condition_dropped():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    pairs = [(income, [obs(income.concept, "20000000", "A", "2020-11-01"),
                       obs(income.concept, "21000000", "B", "2021-11-01")])]
    _, dropped = split_gated(pairs, lambda gate, accn: True)
    assert [(d["value"], d["document"]) for d in dropped] == [("21000000", "B")]


def test_a_later_amendment_supersedes_even_when_its_accession_sorts_lower():
    r = resolve_filings([obs("c", "100000000", "Z", "2021-11-01"),
                         obs("c", "90000000", "A", "2021-11-01", amendment=True)])
    assert r.status == RESTATED and r.latest.accession == "A" and r.original.accession == "Z"


def test_tied_concepts_within_rounding_of_each_other_do_not_conflict():
    sel = select_value([(RFCC, [obs(RFCC.concept, "365817400000", "A", "2021-11-01")]),
                        (REV_TIED, [obs(REV.concept, "365817000000", "A", "2021-11-01")])])
    assert sel.status == OK


def test_an_abandoned_concept_with_the_same_value_beside_the_chosen_one_is_not_listed():
    sel = select_value([(RFCC, [obs(RFCC.concept, "100000000", "A", "2020-11-01"),
                                obs(RFCC.concept, "100000000", "B", "2021-11-01")]),
                        (REV, [obs(REV.concept, "100000000", "A", "2020-11-01")])])
    assert sel.status == OK and sel.shadowed == [] and sel.history == []


def test_a_current_wider_concept_tagged_in_the_old_filing_keeps_the_narrow_one_out_of_history():
    # Revenues (rank 1) is still tagged in the newest 10-K; SalesRevenueGoodsNet (rank 4), tagged
    # only in the old one, is a component measure: never an earlier version of the figure.
    new = Candidate("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax", rank=0)
    wide = Candidate("us-gaap:Revenues", rank=1)
    narrow = Candidate("us-gaap:SalesRevenueGoodsNet", rank=4)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (wide, [obs(wide.concept, "1000000000", "K17", "2018-02-15"),
                     obs(wide.concept, "1000000000", "K18", "2019-02-15")]),
             (narrow, [obs(narrow.concept, "800000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second
    assert first.status == OK and first.history == []
    assert [(s["concept"], s["why"]) for s in first.shadowed] == [
        (wide.concept, "lower_rank"), (narrow.concept, "older_filing")]


def test_same_rank_abandoned_concepts_that_disagree_in_one_old_filing_are_listed_not_folded():
    new = Candidate("us-gaap:New", rank=0)
    x = Candidate("us-gaap:AbandonedX", rank=1)
    y = Candidate("us-gaap:AbandonedY", rank=1)
    pairs = [(new, [obs(new.concept, "900000000", "K18", "2019-02-15")]),
             (x, [obs(x.concept, "1000000000", "K17", "2018-02-15")]),
             (y, [obs(y.concept, "1100000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == OK and first.history == []
    assert [(s["concept"], s["why"]) for s in first.shadowed] == [
        (x.concept, "older_filing"), (y.concept, "older_filing")]


def test_a_concept_ever_reported_beside_the_chosen_one_is_never_history():
    # Revenues 466 alone in K13, then 466 beside RFCC 460 in K14, RFCC alone in K15: Revenues is a
    # different measure all along, so even its K13 report stays out of the restatement chain.
    sel = select_value([
        (REV, [obs(REV.concept, "466000000000", "K13", "2014-03-01"),
               obs(REV.concept, "466000000000", "K14", "2015-03-01")]),
        (RFCC, [obs(RFCC.concept, "460000000000", "K14", "2015-03-01"),
                obs(RFCC.concept, "460000000000", "K15", "2016-03-01")])])
    assert sel.status == OK and sel.history == []
    assert sel.shadowed == [{"concept": REV.concept, "value": "466000000000", "document": "K14",
                             "why": "older_filing"}]


def test_a_gated_candidate_with_no_values_is_simply_unusable():
    income = Candidate("us-gaap:NetIncomeLoss", rank=1, unless_tagged=("us-gaap:MinorityInterest",))
    other = Candidate("us-gaap:ProfitLoss", rank=0)
    pairs = [(income, []), (other, [obs(other.concept, "25000000", "B", "2021-11-01")])]
    usable, dropped = split_gated(pairs, lambda gate, accn: True)
    assert dropped == [] and [c.concept for c, o in usable if o] == [other.concept]


def test_the_pooled_chain_may_live_in_the_concept_that_sorts_last():
    a = Candidate("us-gaap:ATied", rank=0)
    z = Candidate("us-gaap:ZTied", rank=0)
    pairs = [(a, [obs(a.concept, "5000000", "B", "2021-11-01")]),
             (z, [obs(z.concept, "4000000", "A", "2020-11-01"),
                  obs(z.concept, "5000000", "B", "2021-11-01")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == RESTATED
    assert first.original.value == Decimal("4000000")


def test_the_selection_does_not_depend_on_the_input_order():
    a = Candidate("us-gaap:ATied", rank=0)
    z = Candidate("us-gaap:ZTied", rank=0)
    conflicted = [(a, [obs(a.concept, "100000000", "A1", "2021-11-01"),
                       obs(a.concept, "90000000", "A2", "2021-11-01")]),
                  (z, [obs(z.concept, "70000000", "Z1", "2021-11-01"),
                       obs(z.concept, "60000000", "Z2", "2021-11-01")])]
    first, second = _both_orders(conflicted)
    assert first == second and first.reason == "conflict:filings:us-gaap:ATied"
    w1 = Candidate("us-gaap:Wide1", rank=2)
    w2 = Candidate("us-gaap:Wide2", rank=2)
    shadows = [(RFCC, [obs(RFCC.concept, "100000000", "A", "2021-11-01")]),
               (w1, [obs(w1.concept, "110000000", "A", "2021-11-01")]),
               (w2, [obs(w2.concept, "120000000", "A", "2021-11-01")])]
    first, second = _both_orders(shadows)
    assert first == second and [s["concept"] for s in first.shadowed] == [w1.concept, w2.concept]


def test_tied_concepts_that_agree_pairwise_but_not_all_together_conflict_across_concepts():
    # 99.6M ~ 100.0M and 100.0M ~ 100.4M, but 99.6M !~ 100.4M (same_value is not transitive)
    a = Candidate("us-gaap:A", rank=0)
    b = Candidate("us-gaap:B", rank=0)
    c = Candidate("us-gaap:C", rank=0)
    pairs = [(a, [obs(a.concept, "100000000", "Z", "2021-11-01")]),
             (b, [obs(b.concept, "100400000", "X", "2021-11-01")]),
             (c, [obs(c.concept, "99600000", "Y", "2021-11-01")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == CONFLICT and first.chosen is None
    assert first.reason == "conflict:concepts"
    assert {alt["concept"] for alt in first.alternatives} == {b.concept, c.concept}


def test_a_tied_synonym_that_agrees_where_they_overlap_keeps_its_place_in_the_chain():
    # CapitalLease K16=4M, K17=5M; FinanceLease (the chosen one) K17=5M, K18=5M. Same rank and
    # the same value in the filing they share: one figure, restated from 4M to 5M.
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "K17", "2018-02-15"),
                    obs(fin.concept, "5000000", "K18", "2019-02-15")]),
             (cap, [obs(cap.concept, "4000000", "K16", "2017-02-15"),
                    obs(cap.concept, "5000000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == RESTATED
    assert (first.original.value, first.chosen.value) == (Decimal("4000000"), Decimal("5000000"))


def test_a_tied_synonym_that_disagrees_in_a_shared_filing_is_listed_not_folded():
    cap = Candidate("us-gaap:CapitalLeaseObligationsCurrent", rank=0)
    fin = Candidate("us-gaap:FinanceLeaseLiabilityCurrent", rank=0)
    pairs = [(fin, [obs(fin.concept, "5000000", "K17", "2018-02-15"),
                    obs(fin.concept, "5000000", "K18", "2019-02-15")]),
             (cap, [obs(cap.concept, "4000000", "K16", "2017-02-15"),
                    obs(cap.concept, "4500000", "K17", "2018-02-15")])]
    first, second = _both_orders(pairs)
    assert first == second and first.status == OK and first.history == []
    assert [(s["concept"], s["value"], s["why"]) for s in first.shadowed] == [
        (cap.concept, "4500000", "older_filing")]


def test_alternatives_come_out_sorted_by_concept():
    z = Candidate("us-gaap:ZTied", rank=0)
    a = Candidate("us-gaap:ATied", rank=0)
    sel = select_value([(z, [obs(z.concept, "100000000", "A", "2021-11-01")]),
                        (a, [obs(a.concept, "120000000", "A", "2021-11-01")])])
    assert [alt["concept"] for alt in sel.alternatives] == [a.concept, z.concept]
