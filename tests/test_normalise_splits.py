from datetime import date
from decimal import Decimal

from rawfacts import FILED, cover, flow, pick, run

from valor.model import Flag, Status

SH = "WeightedAverageNumberOfDilutedSharesOutstanding"
M = 1_000_000


def revenue_and_shares(filing_year, rows):
    """rows: {period year: (diluted shares, diluted EPS)} as printed in that filing."""
    out = []
    for year, (shares, eps) in rows.items():
        out.append(flow("Revenues", year, 100 * M, fy=filing_year))
        out.append(flow(SH, year, shares, unit="shares", fy=filing_year))
        out.append(flow("EarningsPerShareDiluted", year, eps, unit="USD/shares", fy=filing_year))
    return out


# A 4-for-1 split between the FY2019 10-K (filed 2019-11-01) and the FY2020 10-K (2020-11-01).
RAW = (
    revenue_and_shares(2018, {2018: (400 * M, "5.00"), 2017: (380 * M, "4.50")})
    + revenue_and_shares(2019, {2019: (410 * M, "5.50"), 2018: (400 * M, "5.00"),
                                2017: (380 * M, "4.50")})
    + revenue_and_shares(2020, {2020: (1700 * M, "1.60"), 2019: (1640 * M, "1.375"),
                                2018: (1600 * M, "1.25")})
    + revenue_and_shares(2021, {2021: (1720 * M, "1.70"), 2020: (1700 * M, "1.60"),
                                2019: (1640 * M, "1.375")})
)


def test_the_split_is_found_from_the_filings_and_bracketed_by_their_dates():
    [event] = run(RAW, years=5).splits
    assert event.ratio == 4
    assert (event.after.isoformat(), event.before.isoformat()) == (FILED[2019], FILED[2020])


def test_a_period_re_based_by_a_later_filing_is_not_flagged_restated():
    r = run(RAW, years=5)
    f = pick(r, "shares_diluted", 2018)
    assert f.value == Decimal(1600 * M) and Flag.RESTATED not in f.flags
    assert f.detail["split_restated"] is True
    # the original is on the same basis as the value; the printed figures stay available
    assert f.detail["original_value"] == str(1600 * M) and f.detail["original_as_printed"] == str(400 * M)
    eps = pick(r, "eps_diluted", 2019)
    assert eps.value == Decimal("1.375") and Flag.RESTATED not in eps.flags


def test_a_genuine_restatement_across_a_split_compares_values_on_one_basis():
    raw = (revenue_and_shares(2018, {2018: (400 * M, "5.00"), 2017: (380 * M, "4.50")})
           + revenue_and_shares(2019, {2019: (410 * M, "5.50"), 2018: (400 * M, "5.00"),
                                       2017: (380 * M, "4.40")})
           + revenue_and_shares(2020, {2020: (1700 * M, "1.60"), 2019: (1640 * M, "1.375")}))
    f = pick(run(raw, years=5), "eps_diluted", 2017)
    assert Flag.RESTATED in f.flags
    assert (f.value, Decimal(f.detail["original_value"])) == (Decimal("1.10"), Decimal("1.125"))
    assert (f.detail["as_printed"], f.detail["original_as_printed"]) == ("4.40", "4.50")
    assert [Decimal(h["value"]) for h in f.detail["history"]] == [Decimal("1.125"), Decimal("1.10")]
    assert [h["as_printed"] for h in f.detail["history"]] == ["4.50", "4.40"]


def test_a_restatement_filed_inside_a_split_bracket_does_not_mix_bases_silently():
    # A 10-K/A filed between the two filings that bracket the split: its basis is unknown.
    raw = RAW + [flow("EarningsPerShareDiluted", 2017, "4.40", unit="USD/shares", accn="AX",
                      form="10-K/A", fy=2019, filed="2020-03-01"),
                 flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    assert f.value == Decimal("1.05")
    [first, middle, last] = f.detail["history"]
    assert (Decimal(first["value"]), first["as_printed"]) == (Decimal("1.125"), "4.50")
    assert (middle["value"], middle["as_printed"], middle["basis_unknown"]) == (None, "4.40", True)
    assert last["document"] == "A2021" and "basis_unknown" not in last


def test_an_original_filed_inside_a_split_bracket_has_no_basis_and_says_so():
    # The first report of 2017 is a 10-K/A filed between the filings that bracket the split.
    without_2017 = [x for x in RAW if x.end != date(2017, 9, 30)]
    raw = without_2017 + [
        flow("EarningsPerShareDiluted", 2017, "4.40", unit="USD/shares", accn="AX",
             form="10-K/A", fy=2019, filed="2020-03-01"),
        flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    assert f.value == Decimal("1.05") and Flag.RESTATED in f.flags
    assert f.detail["original_value"] is None
    assert (f.detail["original_as_printed"], f.detail["original_basis_unknown"]) == ("4.40", True)


def test_each_history_entry_is_rebased_by_the_basis_of_its_own_filing():
    # Two 2-for-1 splits: the same year's EPS printed in 2017 (4.44), 2019 (2.02) and 2021 (1.26).
    raw = (revenue_and_shares(2017, {2017: (100 * M, "4.44")})
           + revenue_and_shares(2018, {2017: (200 * M, "2.28")})
           + revenue_and_shares(2019, {2017: (200 * M, "2.02")})
           + revenue_and_shares(2020, {2017: (400 * M, "1.13")})
           + revenue_and_shares(2021, {2017: (400 * M, "1.26")}))
    f = pick(run(raw, years=5), "eps_diluted", 2017)
    by_doc = {h["document"]: Decimal(h["value"]) for h in f.detail["history"]}
    assert by_doc["A2017"] == Decimal("1.11") and by_doc["A2019"] == Decimal("1.01")
    assert by_doc["A2021"] == Decimal("1.26")


def test_a_period_only_in_pre_split_filings_is_adjusted_by_the_engine_and_says_so():
    r = run(RAW, years=5)
    shares, eps = pick(r, "shares_diluted", 2017), pick(r, "eps_diluted", 2017)
    assert shares.value == Decimal(1520 * M) and eps.value == Decimal("1.125")
    assert shares.detail["split_adjustment"] == {
        "factor": "4", "from_value": str(380 * M), "latest_filing": "A2019"}
    assert eps.status == Status.OFFICIAL and eps.unit == "USD/shares"


def test_post_split_periods_are_left_alone():
    r = run(RAW, years=5)
    assert pick(r, "shares_diluted", 2021).value == Decimal(1720 * M)
    assert "split_adjustment" not in pick(r, "shares_diluted", 2021).detail


def test_a_period_whose_only_filing_sits_between_the_brackets_is_unknown():
    # one extra annual filing dated inside the bracket (after FY2019's 10-K, before FY2020's)
    odd = RAW + [flow(SH, 2016, 300 * M, unit="shares", accn="AX", fy=2016, filed="2020-03-01"),
                 flow("Revenues", 2016, 90 * M, accn="AX", fy=2016, filed="2020-03-01")]
    f = pick(run(odd, years=6), "shares_diluted", 2016)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "split_adjustment_unknown", None)


def test_a_genuine_restatement_of_per_share_data_is_still_flagged():
    raw = RAW + [flow("EarningsPerShareDiluted", 2021, "1.50", unit="USD/shares", accn="AFIX",
                      fy=2021, filed="2022-02-01")]
    f = pick(run(raw, years=5), "eps_diluted", 2021)
    assert f.value == Decimal("1.50") and Flag.RESTATED in f.flags


def test_no_split_means_no_adjustment():
    plain = (revenue_and_shares(2020, {2020: (100 * M, "1.00")})
             + revenue_and_shares(2021, {2021: (101 * M, "1.10"), 2020: (100 * M, "1.00")}))
    r = run(plain, years=2)
    assert r.splits == []
    assert pick(r, "shares_diluted", 2020).value == Decimal(100 * M)


# ---- a split after the last annual report: only the cover page of a later filing shows it ----

PLAIN = (revenue_and_shares(2020, {2020: (100 * M, "1.00")})
         + revenue_and_shares(2021, {2021: (101 * M, "1.10"), 2020: (100 * M, "1.00")})
         + [cover(100 * M, accn="A2020", filed=FILED[2020], fy=2020),
            cover(101 * M, accn="A2021", filed=FILED[2021])])
PER_SHARE = ("shares_diluted", "eps_diluted")


def test_a_split_after_the_last_annual_report_leaves_per_share_lines_unknown():
    raw = PLAIN + [cover(404 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "jump" and r.splits == []  # the annual filings alone cannot see it
    assert str(r.cover_jump.ratio.quantize(Decimal("0.1"))) == "4.0"
    for line in PER_SHARE:
        for year in (2020, 2021):
            f = pick(r, line, year)
            assert (f.status, f.reason, f.value) == (Status.MISSING, "split_adjustment_unknown",
                                                     None), (line, year)
            assert f.detail["cover_count_jump"]["latest_filing"] == "Q2-22"
    assert pick(r, "eps_diluted", 2021).detail["as_printed"] == "1.10"  # kept, but not a figure
    assert pick(r, "revenue", 2021).status == Status.OFFICIAL  # money amounts are unaffected


def test_a_reverse_split_after_the_last_annual_report_is_caught_too():
    raw = PLAIN + [cover(10 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "jump"
    assert pick(r, "eps_diluted", 2021).reason == "split_adjustment_unknown"


def test_ordinary_buybacks_and_issuance_on_the_cover_are_not_a_split():
    raw = PLAIN + [cover(97 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    r = run(raw, years=2)
    assert r.cover_check == "ok" and r.cover_jump is None
    assert pick(r, "eps_diluted", 2021).status == Status.OFFICIAL


def test_a_cover_count_in_the_annual_report_itself_is_not_compared_with_itself():
    r = run(PLAIN, years=2)
    assert r.cover_check == "ok" and pick(r, "eps_diluted", 2021).status == Status.OFFICIAL


def test_without_any_cover_count_the_check_says_it_could_not_be_made():
    r = run([x for x in PLAIN if not x.concept.startswith("dei:")], years=2)
    assert r.cover_check == "not_available"
    f = pick(r, "eps_diluted", 2021)  # not hidden, but each figure says what was not checked
    assert f.status == Status.OFFICIAL and f.detail["split_check"] == "cover_count_not_available"


# ---- the cover check: what it can and cannot see ---------------------------------------------


def cover_after(count, base=100 * M):
    raw = PLAIN[:-2] + [cover(base, accn="A2020", filed=FILED[2020], fy=2020),
                        cover(base, accn="A2021", filed=FILED[2021]),
                        cover(count, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    return run(raw, years=2)


def test_the_cover_check_threshold_catches_three_for_two_and_ignores_five_for_four():
    assert cover_after(150 * M).cover_check == "jump"  # 3-for-2: 1.5
    assert cover_after(139 * M).cover_check == "ok"  # below the 1.4 threshold
    assert cover_after(125 * M).cover_check == "ok"  # 5-for-4 is a known limit, declared
    assert cover_after(66 * M).cover_check == "jump"  # 2-for-3 reverse: 0.66
    assert cover_after(72 * M).cover_check == "ok"  # 0.72 is inside the threshold


def test_the_baseline_is_the_last_annual_reports_own_cover_not_an_older_ones():
    # The FY2021 report has no cover count: the FY2020 one must not stand in for it, or a split
    # between the two reports would be blamed on the quarter.
    raw = [x for x in PLAIN if not (x.concept.startswith("dei:") and x.accession == "A2021")]
    raw += [cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    assert run(raw, years=2).cover_check == "not_available"


def test_two_different_cover_counts_in_the_last_report_are_not_a_baseline():
    # Two classes of shares on one cover: the declared multi-class limit.
    raw = PLAIN + [cover(60 * M, accn="A2021", filed=FILED[2021]),
                   cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    assert run(raw, years=2).cover_check == "not_available"


def test_the_cover_check_does_not_depend_on_the_order_of_the_covers_of_one_filing():
    # Two different counts on the cover of the same later filing (two classes): the larger one
    # decides, always, whatever order the facts arrive in.
    later = [cover(400 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022),
             cover(100 * M, accn="Q2-22", form="10-Q", filed="2022-05-01", fy=2022)]
    for order in (later, later[::-1]):
        assert run(PLAIN + order, years=2).cover_check == "jump"


def _with_other_measure(printed, filing_year=2019, **kw):
    """The 2017 diluted EPS as the pre-split filing prints it, plus a lower-ranked concept beside it."""
    return RAW + [flow("EarningsPerShareBasicAndDiluted", 2017, printed, unit="USD/shares",
                       fy=filing_year, **kw)]


def test_a_shadowed_per_share_value_carries_its_own_filings_basis_and_keeps_the_printed_one():
    f = pick(run(_with_other_measure("4.80"), years=6), "eps_diluted", 2017)
    assert f.value == Decimal("1.125")
    [other] = [e for e in f.detail["shadowed"] if e["why"] == "lower_rank"]
    assert other["value"] == "4.80"  # as printed, kept in the store
    assert Decimal(other["on_basis"]) == Decimal("1.20")  # the 4-for-1 split of its own filing's bracket


def test_a_shadowed_value_of_an_older_filing_is_rebased_with_that_filings_own_basis():
    raw = RAW + [flow("EarningsPerShareBasicAndDiluted", 2017, "4.80", unit="USD/shares", fy=2019),
                 flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    [other] = f.detail["shadowed"]
    assert (other["why"], other["document"], other["value"]) == ("older_filing", "A2019", "4.80")
    assert Decimal(other["on_basis"]) == Decimal("1.20")


def test_a_shared_count_shadowed_value_is_rebased_like_a_per_share_one():
    raw = RAW + [flow("WeightedAverageNumberOfShareOutstandingBasicAndDiluted", 2017, 390 * M,
                      unit="shares", fy=2019)]
    f = pick(run(raw, years=6), "shares_diluted", 2017)
    [other] = [e for e in f.detail["shadowed"] if e["why"] == "lower_rank"]
    assert other["value"] == str(390 * M) and Decimal(other["on_basis"]) == Decimal(1560 * M)


def test_a_shadowed_value_of_a_line_that_is_not_per_unit_has_no_basis_key():
    raw = RAW + [flow("SalesRevenueNet", 2018, 90 * M, fy=2019)]
    f = pick(run(raw, years=6), "revenue", 2018)
    assert f.detail.get("shadowed") and all("on_basis" not in e for e in f.detail["shadowed"])


def test_a_shadowed_value_of_a_filing_inside_a_split_bracket_has_no_basis_and_keeps_the_printed_one():
    without = [x for x in RAW if x.end.year != 2017]
    raw = without + [
        flow("EarningsPerShareDiluted", 2017, "4.40", unit="USD/shares", accn="AX", form="10-K/A",
             fy=2019, filed="2020-03-01"),
        flow("EarningsPerShareBasicAndDiluted", 2017, "4.30", unit="USD/shares", accn="AX",
             form="10-K/A", fy=2019, filed="2020-03-01"),
        flow("EarningsPerShareDiluted", 2017, "1.05", unit="USD/shares", fy=2021)]
    f = pick(run(raw, years=6), "eps_diluted", 2017)
    [other] = f.detail["shadowed"]
    assert (other["document"], other["value"], other["on_basis"]) == ("AX", "4.30", None)
