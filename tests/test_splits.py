from datetime import date
from decimal import Decimal

from valor.select import Obs
from valor.splits import (
    COVER_CONCEPT,
    SplitEvent,
    basis_factor,
    cover_count_jump,
    detect_splits,
    explained_by_split,
    nearest_ratio,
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
    assert detect_splits(jumps) == [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]


def test_two_splits_with_the_same_ratio_stay_separate():
    jumps = [(Decimal(2), D("2010-01-01"), D("2011-01-01")),
             (Decimal(2), D("2018-01-01"), D("2019-01-01"))]
    assert [e.after.year for e in detect_splits(jumps)] == [2010, 2018]


def test_basis_factor_old_new_and_unplaceable_filings():
    events = [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]
    assert basis_factor(D("2019-10-31"), events) == (Decimal(4), False)  # old basis
    assert basis_factor(D("2019-01-01"), events) == (Decimal(4), False)
    assert basis_factor(D("2020-10-30"), events) == (Decimal(1), False)  # new basis
    assert basis_factor(D("2020-03-01"), events) == (Decimal(1), True)  # in between: unknown
    two = events + [SplitEvent(Decimal(7), D("2013-06-01"), D("2014-10-01"))]
    assert basis_factor(D("2013-01-01"), two) == (Decimal(28), False)


def test_explained_by_split_for_share_counts_and_rounded_per_share_values():
    events = [SplitEvent(Decimal(4), D("2019-10-31"), D("2020-10-30"))]
    assert explained_by_split(Decimal("4648913"), Decimal("18595652"), per_share=False,
                              events=events)
    assert explained_by_split(Decimal("11.89"), Decimal("2.97"), per_share=True, events=events)
    assert not explained_by_split(Decimal("3.00"), Decimal("2.97"), per_share=True, events=events)
    assert not explained_by_split(Decimal("5"), Decimal("5"), per_share=False, events=events)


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
