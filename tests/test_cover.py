from rawfacts import FILED, cover, flow

from valor.cover import cover_count, last_annual_report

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
