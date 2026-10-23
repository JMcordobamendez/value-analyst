from decimal import Decimal

from rawfacts import FILED, D, cover, flow

from valor.cover import cover_count, last_annual_report, xbrl_lag
from valor.sec.client import Filing
from valor.sec.facts import RawFact

M = 1_000_000


def test_the_latest_cover_count_wins_and_carries_its_filing_and_date():
    raw = [cover(100 * M, accn="A2020", filed=FILED[2020], fy=2020),
           cover(97 * M, accn="Q2-21", form="10-Q", filed="2022-05-01", fy=2022)]
    assert cover_count(raw) == {
        "status": "ok", "shares": str(97 * M), "as_of": "2022-05-01", "filed": "2022-05-01",
        "accession": "Q2-21", "form": "10-Q"}


def test_a_later_filing_beats_a_larger_accession_number():
    raw = [cover(100 * M, accn="Z-OLD", filed="2021-01-01"),
           cover(90 * M, accn="A-NEW", filed="2022-01-01")]
    assert cover_count(raw)["shares"] == str(90 * M)


def test_two_different_counts_in_the_latest_filing_are_unresolved_classes_not_a_total():
    raw = [cover(60 * M, accn="A1", filed="2022-01-01"), cover(40 * M, accn="A1",
                                                               filed="2022-01-01")]
    found = cover_count(raw)
    assert found["status"] == "unresolved_classes" and "shares" not in found
    assert found["values"] == [str(40 * M), str(60 * M)]


def test_the_same_count_repeated_in_one_filing_is_one_count():
    raw = [cover(5 * M, accn="A1", filed="2022-01-01"), cover(5 * M, accn="A1",
                                                              filed="2022-01-01")]
    assert cover_count(raw)["status"] == "ok"


def test_no_cover_count_is_said_not_guessed():
    assert cover_count([flow("Revenues", 2021, 1)]) == {"status": "not_available"}
    assert cover_count([cover(0, accn="A1", filed="2022-01-01")]) == {"status": "not_available"}


def test_the_last_annual_report_is_the_latest_original_not_an_amendment_or_a_10q():
    raw = [flow("Revenues", 2020, 1), flow("Revenues", 2021, 1),
           flow("Revenues", 2021, 1, accn="A2021/A", form="10-K/A", filed="2022-03-01"),
           flow("Revenues", 2022, 1, accn="Q-22", form="10-Q", filed="2022-05-01",
                start="2021-10-01", end="2022-03-31")]
    assert last_annual_report(raw) == {
        "accession": "A2021", "filed": FILED[2021], "period_end": "2021-09-30", "form": "10-K"}
    assert last_annual_report([raw[2]]) is None


def cover_on(shares, *, accn, filed, end, form="10-Q"):
    """A cover count whose reference date (the cover's own date) differs from the filing date."""
    return RawFact("dei:EntityCommonStockSharesOutstanding", "shares", None, D(end),
                   Decimal(shares), accn, form, D(filed), 2022, "Q2")


def test_as_of_is_the_date_of_the_count_not_the_date_of_the_filing():
    found = cover_count([cover_on(97 * M, accn="Q", filed="2022-05-01", end="2022-04-17")])
    assert found["as_of"] == "2022-04-17" and found["filed"] == "2022-05-01"


def test_two_filings_on_the_same_day_with_different_counts_are_unresolved_not_the_larger_accn():
    raw = [cover(100 * M, accn="A-1", filed="2022-03-01"),
           cover(90 * M, accn="A-2", filed="2022-03-01", form="10-K/A")]
    found = cover_count(raw)
    assert found["status"] == "unresolved_classes"
    assert found["values"] == [str(90 * M), str(100 * M)]
    assert cover_count(raw[::-1]) == found


def test_two_filings_on_the_same_day_with_the_same_count_are_one_count():
    raw = [cover(90 * M, accn="A-1", filed="2022-03-01"),
           cover(90 * M, accn="A-2", filed="2022-03-01")]
    assert cover_count(raw)["status"] == "ok"


def test_a_zero_count_in_the_latest_filing_is_not_available_never_the_older_count():
    raw = [cover(100 * M, accn="A-OLD", filed="2021-01-01"),
           cover(0, accn="A-NEW", filed="2022-01-01")]
    assert cover_count(raw) == {"status": "not_available"}


def test_a_filing_with_a_zero_and_a_real_count_uses_the_real_one():
    raw = [cover(0, accn="A1", filed="2022-01-01"), cover(7 * M, accn="A1", filed="2022-01-01")]
    assert cover_count(raw)["shares"] == str(7 * M)


def test_the_last_annual_report_ignores_the_cover_date_fact_filed_after_the_year_end():
    raw = [flow("Revenues", 2021, 1), flow("Revenues", 2020, 1, fy=2021),
           RawFact("dei:EntityCommonStockSharesOutstanding", "shares", None, D("2021-10-20"),
                   Decimal(5), "A2021", "10-K", D(FILED[2021]), 2021, "FY")]
    assert last_annual_report(raw)["period_end"] == "2021-09-30"


def test_the_last_annual_report_is_the_latest_filed_not_the_largest_accession():
    raw = [flow("Revenues", 2020, 1, accn="Z-2020"), flow("Revenues", 2021, 1, accn="A-2021")]
    found = last_annual_report(raw)
    assert found["accession"] == "A-2021" and found["filed"] == FILED[2021]


def test_a_zero_in_one_accession_next_to_a_real_count_the_same_day_is_not_available():
    raw = [cover(0, accn="A1", filed="2022-01-01"), cover(7 * M, accn="A2", filed="2022-01-01")]
    assert cover_count(raw) == {"status": "not_available"}
    assert cover_count(raw[::-1]) == {"status": "not_available"}


def filing(form, filed, accn="N-1", report="2026-07-03"):
    return Filing(accn, form, D(filed), D(report) if report else None, "doc.htm")


def test_a_10q_in_the_submissions_newer_than_the_facts_is_the_xbrl_lag():
    raw = [cover(97 * M, accn="Q1", form="10-Q", filed="2026-04-30")]
    subs = [filing("10-K", "2026-02-20", "K"), filing("10-Q", "2026-07-29", "N-NEW")]
    assert xbrl_lag(subs, raw) == {"form": "10-Q", "filed": "2026-07-29", "accession": "N-NEW",
                                   "report_date": "2026-07-03"}


def test_the_newest_of_several_later_filings_is_the_lag_and_a_missing_report_date_is_null():
    raw = [flow("Revenues", 2021, 1)]
    subs = [filing("10-K", "2022-03-01", "K1"), filing("10-Q", "2022-08-01", "Q9", report=None)]
    found = xbrl_lag(subs, raw)
    assert found["accession"] == "Q9" and found["report_date"] is None


def test_no_lag_when_the_facts_are_as_recent_as_the_submissions_or_the_form_does_not_count():
    raw = [flow("Revenues", 2021, 1)]  # latest filed in the facts: 2021-11-01
    assert xbrl_lag([filing("10-K", FILED[2021]), filing("10-Q", "2021-10-01")], raw) is None
    assert xbrl_lag([filing("8-K", "2022-06-01"), filing("10-K/A", "2022-06-02")], raw) is None
    assert xbrl_lag([], raw) is None
