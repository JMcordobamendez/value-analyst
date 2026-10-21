from datetime import date
from decimal import Decimal
from fractions import Fraction

from valor.select import Obs
from valor.splits import (
    COVER_CONCEPT,
    SplitEvent,
    basis_factor,
    cover_count_jump,
    detect_splits,
    explained_by_split,
    nearest_ratio,
    rebase,
    share_count_jumps,
)

D = date.fromisoformat


def obs(value, accn, filed):
    return Obs("us-gaap:WeightedAverageNumberOfDilutedSharesOutstanding", Decimal(value), accn,
               D(filed))


def cover(value, accn, filed):
    return Obs(COVER_CONCEPT, Decimal(value), accn, D(filed))


def test_nearest_ratio_recognises_round_splits_and_reverse_splits():
    assert nearest_ratio(Decimal("3.9999")) == 4
    assert nearest_ratio(Decimal("1.5")) == Decimal("1.5")
    assert nearest_ratio(Decimal("0.1001")) == Decimal(1) / 10  # 1-for-10 reverse split
    assert nearest_ratio(Decimal("1.05")) is None  # ordinary change, not a split
    assert nearest_ratio(Decimal("1.0")) is None


def test_jumps_are_found_between_consecutive_filings_only():
    jumps = share_count_jumps([
        obs("4648913000", "A18", "2018-11-05"), obs("4648913000", "A19", "2019-10-31"),
        obs("18595652000", "A20", "2020-10-30")])
    assert jumps == [(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_same_day_filings_and_zero_values_are_ignored():
    assert share_count_jumps([obs("100", "A", "2020-01-01"), obs("400", "B", "2020-01-01")]) == []
    assert share_count_jumps([obs("0", "A", "2020-01-01"), obs("400", "B", "2020-02-01")]) == []


def test_jumps_of_several_periods_merge_into_one_event_with_the_tightest_bracket():
    jumps = [(Decimal(4), D("2018-11-05"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2020-10-30")),
             (Decimal(4), D("2019-10-31"), D("2021-10-29"))]
    assert detect_splits(jumps) == [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]


def test_two_splits_with_the_same_ratio_stay_separate():
    jumps = [(Decimal(2), D("2010-01-01"), D("2011-01-01")),
             (Decimal(2), D("2018-01-01"), D("2019-01-01"))]
    assert [e.after.year for e in detect_splits(jumps)] == [2010, 2018]


def test_basis_factor_old_new_and_unplaceable_filings():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    assert basis_factor(D("2019-10-31"), events) == (Decimal(4), False)  # old basis
    assert basis_factor(D("2019-01-01"), events) == (Decimal(4), False)
    assert basis_factor(D("2020-10-30"), events) == (Decimal(1), False)  # new basis
    assert basis_factor(D("2020-03-01"), events) == (Decimal(1), True)  # in between: unknown
    two = events + [SplitEvent(Fraction(7), D("2013-06-01"), D("2014-10-01"))]
    assert basis_factor(D("2013-01-01"), two) == (Decimal(28), False)


def test_explained_by_split_for_share_counts_and_rounded_per_share_values():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"original_filed": D("2019-10-31"), "latest_filed": D("2020-10-30"), "events": events}
    assert explained_by_split(Decimal("4648913"), Decimal("18595652"), per_share=False, **span)
    assert explained_by_split(Decimal("11.89"), Decimal("2.97"), per_share=True, **span)
    assert not explained_by_split(Decimal("3.00"), Decimal("2.97"), per_share=True, **span)
    assert not explained_by_split(Decimal("5"), Decimal("5"), per_share=False, **span)


def test_an_old_split_does_not_explain_a_later_restatement():
    events = [SplitEvent(Fraction("1.5"), D("2010-01-01"), D("2011-01-01"))]
    # EPS restated by exactly 1.5 in 2022, long after the split: a genuine restatement
    assert not explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                                  original_filed=D("2021-02-01"), latest_filed=D("2022-02-01"))
    assert explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                              original_filed=D("2010-01-01"),
                              latest_filed=D("2011-06-01"))
    # a filing inside the bracket is not on either basis: not explained
    assert not explained_by_split(Decimal("3.00"), Decimal("2.00"), per_share=True, events=events,
                                  original_filed=D("2010-06-01"), latest_filed=D("2011-06-01"))


def test_explained_by_split_needs_the_combined_ratio_of_every_split_straddled():
    events = [SplitEvent(Fraction(7), D("2013-06-01"), D("2014-10-01")),
              SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"per_share": False, "events": events, "original_filed": D("2013-01-01"),
            "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal("100"), Decimal("2800"), **span)  # 7 x 4
    assert not explained_by_split(Decimal("100"), Decimal("700"), **span)  # only one of them
    one = {"per_share": False, "events": events, "original_filed": D("2015-01-01"),
           "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal("100"), Decimal("400"), **one)  # 7:1 is behind both
    assert not explained_by_split(Decimal("100"), Decimal("2800"), **one)


def test_explained_by_split_with_zero_values_or_an_ambiguous_event_is_false():
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    span = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert not explained_by_split(Decimal(0), Decimal("4"), per_share=False, **span)
    assert not explained_by_split(Decimal("4"), Decimal(0), per_share=True, **span)
    unknown = [SplitEvent(Fraction(1), D("2018-01-01"), D("2020-01-01"), ambiguous=True)]
    assert not explained_by_split(Decimal("1"), Decimal("1"), per_share=False, events=unknown,
                                  original_filed=D("2017-01-01"), latest_filed=D("2021-01-01"))


def test_conflicting_events_of_different_ratios_make_the_span_unknown():
    for jumps in ([(Decimal(2), D("2019-01-01"), D("2020-01-01")),
                   (Decimal(4), D("2019-01-01"), D("2020-01-01"))],
                  [(Decimal(3), D("2018-11-05"), D("2020-10-30")),
                   (Decimal("1.5"), D("2018-11-05"), D("2019-10-31")),
                   (Decimal(2), D("2019-10-31"), D("2020-10-30"))]):
        events = detect_splits(jumps)
        assert len(events) == 1 and events[0].ambiguous
        first, last = events[0].after, events[0].before
        assert basis_factor(first - (last - first), events)[1] is True  # before the span too
        assert basis_factor(first, events)[1] is True
        assert basis_factor(last, events) == (1, False)  # after it, the new basis is certain


def test_apple_has_two_separate_splits_and_composes_them():
    events = detect_splits([(Decimal(4), D("2019-10-31"), D("2020-10-30")),
                            (Decimal(7), D("2013-10-30"), D("2014-10-27"))])
    assert [e.ratio for e in events] == [7, 4] and not any(e.ambiguous for e in events)
    assert basis_factor(D("2013-01-01"), events) == (28, False)
    assert basis_factor(D("2015-01-01"), events) == (4, False)
    assert basis_factor(D("2021-01-01"), events) == (1, False)


def test_adjacent_intervals_of_the_same_ratio_stay_two_events():
    events = detect_splits([(Decimal(2), D("2018-01-01"), D("2019-01-01")),
                            (Decimal(2), D("2019-01-01"), D("2020-01-01"))])
    assert len(events) == 2
    assert len(detect_splits([(Decimal(2), D("2018-01-01"), D("2019-01-01")),
                              (Decimal(3), D("2019-01-01"), D("2020-01-01"))])) == 2


def test_detect_splits_does_not_depend_on_input_order():
    jumps = [(Decimal(4), D("2019-10-31"), D("2021-10-29")),
             (Decimal(4), D("2019-10-31"), D("2020-10-30")),
             (Decimal(7), D("2013-06-01"), D("2014-10-01")),
             (Decimal(4), D("2018-11-05"), D("2020-10-30"))]
    assert detect_splits(jumps) == detect_splits(list(reversed(jumps)))


def test_ratios_are_exact_so_a_split_and_its_reverse_cancel():
    events = [SplitEvent(Fraction(3), D("2010-01-01"), D("2011-01-01")),
              SplitEvent(Fraction(1, 3), D("2015-01-01"), D("2016-01-01"))]
    factor, unknown = basis_factor(D("2009-01-01"), events)
    assert factor == 1 and not unknown
    assert rebase(Decimal("1.00"), factor, shares=False) == Decimal("1.00")
    reverse = [SplitEvent(Fraction(1, 7), D("2010-01-01"), D("2011-01-01"))]
    factor, _ = basis_factor(D("2009-01-01"), reverse)
    assert rebase(Decimal("1.00"), factor, shares=False) == Decimal("7.00")
    assert rebase(Decimal("700"), factor, shares=True) == Decimal("100")
    four = basis_factor(D("2009-01-01"), [SplitEvent(Fraction(4), D("2010-01-01"), D("2011-01-01"))])[0]
    assert rebase(Decimal("100"), four, shares=True) == Decimal("400")
    assert rebase(Decimal("2.00"), four, shares=False) == Decimal("0.50")


def test_nearest_ratio_knows_the_larger_round_ratios_and_their_inverses():
    for r in (12, 15, 25, 30, 50, 100):
        assert nearest_ratio(Decimal(r)) == r
        assert nearest_ratio(Decimal(1) / r) == Fraction(1, r)
    assert nearest_ratio(Decimal("50.2")) == 50


def test_share_count_jumps_ignore_a_filing_date_with_conflicting_values():
    early, late = obs("100", "A", "2020-01-01"), obs("400", "Z", "2021-01-01")
    a, b = obs("100", "A2", "2020-06-01"), obs("999", "B2", "2020-06-01")
    assert share_count_jumps([early, a, b, late]) == share_count_jumps([early, b, a, late])
    # the ambiguous day is skipped: the two clean filings are compared directly
    assert share_count_jumps([early, a, b, late]) == [(4, D("2020-01-01"), D("2021-01-01"))]
    # a day whose filings agree is fine
    assert share_count_jumps([early, obs("400", "L1", "2021-01-01"), late]) == [
        (4, D("2020-01-01"), D("2021-01-01"))]


def test_share_count_jumps_accept_unordered_input():
    jumps = share_count_jumps([obs("18595652000", "A20", "2020-10-30"),
                               obs("4648913000", "A18", "2018-11-05"),
                               obs("4648913000", "A19", "2019-10-31")])
    assert jumps == [(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_cover_jump_flags_a_split_after_the_last_annual_report():
    baseline = cover("1000", "K", "2024-02-01")
    jump = cover_count_jump(baseline, [cover("1000", "Q1", "2024-05-01"),
                                       cover("4000", "Q2", "2024-08-01")])
    assert jump is not None and jump.ratio == 4 and jump.latest.accession == "Q2"
    assert jump.as_detail() == {"ratio": "4.000", "last_annual_shares": "1000",
                                "last_annual_filing": "K", "latest_shares": "4000",
                                "latest_filing": "Q2", "latest_filed": "2024-08-01"}
    assert cover_count_jump(baseline, [cover("1500", "Q", "2024-05-01")]) is not None  # 3 for 2
    assert cover_count_jump(baseline, [cover("100", "Q", "2024-05-01")]) is not None  # 1 for 10


def test_cover_jump_stops_at_ordinary_buybacks_issuance_and_five_for_four():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("1250", "Q", "2024-05-01")]) is None  # 5 for 4
    assert cover_count_jump(baseline, [cover("970", "Q", "2024-05-01")]) is None  # buy-back
    assert cover_count_jump(baseline, [cover("1100", "Q", "2024-05-01")]) is None  # issuance
    assert cover_count_jump(baseline, []) is None
    # counts filed before the baseline, or on the same day, are not "later"
    assert cover_count_jump(baseline, [cover("4000", "Q", "2024-02-01")]) is None
    assert cover_count_jump(cover("0", "K", "2024-02-01"), [cover("4000", "Q", "2024-05-01")]) is None


def test_cover_jump_uses_the_latest_by_date_even_if_it_is_lower_than_an_earlier_count():
    baseline = cover("1000", "K", "2024-02-01")
    later = [cover("4000", "Q2", "2024-05-01"), cover("1000", "Q3", "2024-08-01")]
    assert cover_count_jump(baseline, later) is None  # the latest count is back at the baseline
    assert cover_count_jump(baseline, list(reversed(later))) is None


def test_cover_jump_ignores_counts_of_zero_or_below():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("0", "Q", "2024-05-01")]) is None
    assert cover_count_jump(baseline, [cover("-4000", "Q", "2024-05-01")]) is None
    jump = cover_count_jump(baseline, [cover("4000", "Q1", "2024-05-01"), cover("0", "Q2", "2024-08-01")])
    assert jump is not None and jump.latest.accession == "Q1"


def test_cover_jump_boundary_is_inclusive_at_one_point_four():
    baseline = cover("1000", "K", "2024-02-01")
    assert cover_count_jump(baseline, [cover("1400", "Q", "2024-05-01")]) is not None
    assert cover_count_jump(baseline, [cover("1399", "Q", "2024-05-01")]) is None
    big = cover("1400", "K", "2024-02-01")
    assert cover_count_jump(big, [cover("1000", "Q", "2024-05-01")]) is not None  # 1/1.4
    assert cover_count_jump(big, [cover("1001", "Q", "2024-05-01")]) is None


def test_explained_by_split_needs_a_split_whose_bracket_lies_between_the_filings():
    none = {"events": [], "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert not explained_by_split(Decimal("1.00"), Decimal("1.02"), per_share=True, **none)
    assert not explained_by_split(Decimal("100"), Decimal("101"), per_share=False, **none)
    events = [SplitEvent(Fraction(4), D("2019-10-31"), D("2020-10-30"))]
    inside = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2020-06-01")}
    assert not explained_by_split(Decimal("100"), Decimal("400"), per_share=False, **inside)
    edge = {"events": events, "original_filed": D("2019-01-01"), "latest_filed": D("2020-10-30")}
    assert explained_by_split(Decimal("100"), Decimal("400"), per_share=False, **edge)


def test_ambiguous_span_runs_from_the_earliest_start_to_the_latest_end():
    jumps = [(Fraction(2), D("2019-01-01"), D("2020-01-01")),
             (Fraction(4), D("2019-06-01"), D("2021-01-01"))]
    events = detect_splits(jumps)
    assert events == [SplitEvent(Fraction(1), D("2019-01-01"), D("2021-01-01"), ambiguous=True)]
    assert basis_factor(D("2020-06-01"), events)[1] is True  # inside the longer bracket
    assert basis_factor(D("2021-01-01"), events) == (1, False)


def test_three_touching_events_become_one_ambiguous_span():
    events = detect_splits([(Fraction(2), D("2019-01-01"), D("2019-07-01")),
                            (Fraction(4), D("2019-06-01"), D("2020-03-01")),
                            (Fraction(3), D("2020-01-01"), D("2020-07-01"))])
    assert events == [SplitEvent(Fraction(1), D("2019-01-01"), D("2020-07-01"), ambiguous=True)]


def test_an_unknown_adjustment_is_not_cleared_by_a_later_ambiguous_event():
    events = [SplitEvent(Fraction(4), D("2010-01-01"), D("2012-01-01")),
              SplitEvent(Fraction(1), D("2000-01-01"), D("2001-01-01"), ambiguous=True)]
    assert basis_factor(D("2011-01-01"), events)[1] is True


def test_tolerances_hold_at_their_boundaries():
    counts = {"per_share": False, "events": [SplitEvent(Fraction(4), D("2019-10-31"),
                                                         D("2020-10-30"))],
              "original_filed": D("2019-01-01"), "latest_filed": D("2021-01-01")}
    assert explained_by_split(Decimal(100), Decimal(404), **counts)  # +1% exactly
    assert explained_by_split(Decimal(100), Decimal(396), **counts)  # -1% exactly
    assert not explained_by_split(Decimal(100), Decimal(405), **counts)
    assert not explained_by_split(Decimal(100), Decimal(395), **counts)
    per_share = {**counts, "per_share": True}
    assert explained_by_split(Decimal("4.12"), Decimal("1.00"), **per_share)  # +3% exactly
    assert explained_by_split(Decimal("3.88"), Decimal("1.00"), **per_share)  # -3% exactly
    assert not explained_by_split(Decimal("4.13"), Decimal("1.00"), **per_share)
    assert not explained_by_split(Decimal("3.87"), Decimal("1.00"), **per_share)
    assert nearest_ratio(Decimal("4.04")) == 4 and nearest_ratio(Decimal("3.96")) == 4
    assert nearest_ratio(Decimal("4.05")) is None and nearest_ratio(Decimal("3.95")) is None


def test_nearest_ratio_knows_seven_and_twenty():
    assert nearest_ratio(Decimal(7)) == 7 and nearest_ratio(Decimal(20)) == 20
    assert nearest_ratio(Decimal(1) / 7) == Fraction(1, 7)
    assert nearest_ratio(Decimal(1) / 20) == Fraction(1, 20)
