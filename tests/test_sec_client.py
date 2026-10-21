from datetime import date

import pytest

from valor.http import CachedFetcher
from valor.sec.client import (
    URL_SUBMISSIONS_PAGE,
    SecClient,
    UnsupportedQuery,
    document_url,
    is_financial_sic,
    pad_cik,
)
from valor.sec.facts import parse_companyfacts

from factories import facts_payload, seed_sec, seed_tickers

FILINGS = [
    {"accessionNumber": "0000999999-23-000001", "filingDate": "2023-11-01",
     "reportDate": "2023-09-30", "form": "10-K", "primaryDocument": "acme-20230930.htm"},
    {"accessionNumber": "0000999999-23-000002", "filingDate": "2023-11-15",
     "reportDate": "2023-09-30", "form": "10-K/A", "primaryDocument": "acme-20230930a.htm"},
    {"accessionNumber": "0000999999-23-000003", "filingDate": "2023-08-01",
     "reportDate": "2023-06-30", "form": "10-Q", "primaryDocument": "q.htm"},
]


@pytest.fixture
def client(tmp_path):
    seed_tickers(tmp_path, [(999999, "ACME", "Acme Corp"), (111, "GOOGL", "Alphabet Inc."),
                            (111, "GOOG", "Alphabet Inc."), (222, "ACMEB", "Acme Bank Holdings")])
    rows = [{"concept": "Revenues", "unit": "USD", "start": "2022-10-01", "end": "2023-09-30",
             "val": 1000, "accn": "0000999999-23-000001", "fy": 2023, "filed": "2023-11-01"}]
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", rows), filings=FILINGS)
    return SecClient(CachedFetcher(tmp_path, offline=True))


def test_exact_ticker_wins_over_name_matches(client):
    [c] = client.candidates("acme")
    assert (c.cik, c.name) == ("0000999999", "Acme Corp")


def test_a_name_shared_by_two_companies_returns_both_and_picks_neither(tmp_path):
    seed_tickers(tmp_path, [(1, "AAA", "Northern Holdings One"), (2, "BBB", "Northern Holdings Two"),
                            (3, "CCC", "Southern Mining")])
    client = SecClient(CachedFetcher(tmp_path, offline=True))
    assert [c.cik for c in client.candidates("northern holdings")] == ["0000000001", "0000000002"]
    assert [c.name for c in client.candidates("holdings two")] == ["Northern Holdings Two"]
    assert client.candidates("zzz") == []


def test_a_ticker_that_is_also_part_of_another_name_is_still_the_exact_ticker(client):
    assert [c.name for c in client.candidates("ACME")] == ["Acme Corp"]  # not Acme Bank Holdings


def test_share_class_tickers_resolve_whatever_way_the_class_is_written(tmp_path):
    # The SEC writes Berkshire's classes as BRK-A and BRK-B; people type BRK.B.
    seed_tickers(tmp_path, [(1067983, "BRK-B", "BERKSHIRE HATHAWAY INC"),
                            (1067983, "BRK-A", "BERKSHIRE HATHAWAY INC"),
                            (5, "BRK", "Brook Holdings")])
    client = SecClient(CachedFetcher(tmp_path, offline=True))
    for typed in ("BRK.B", "brk.b", "BRK-B", "BRK B", "BRK/B", "BRK.A"):
        [c] = client.candidates(typed)
        assert (c.cik, set(c.tickers)) == ("0001067983", {"BRK-A", "BRK-B"}), typed
    assert [c.cik for c in client.candidates("BRK")] == ["0000000005"]


def test_a_cik_is_accepted_padded_or_not(client):
    assert [c.cik for c in client.candidates("999999")] == ["0000999999"]
    assert [c.cik for c in client.candidates("0000999999")] == ["0000999999"]


def test_one_candidate_per_cik_with_all_its_tickers(client):
    [c] = client.candidates("alphabet")
    assert c.tickers == ("GOOGL", "GOOG")


def test_isin_is_refused_with_a_clear_message(client):
    with pytest.raises(UnsupportedQuery, match="ISIN"):
        client.candidates("ES0148396007")


def test_submissions_annual_filings_exclude_amendments_and_quarterlies(client):
    sub = client.submissions("999999")
    assert sub.sic == "3571" and sub.name == "Acme Corp"
    [f] = sub.annual_filings()
    assert f.accession == "0000999999-23-000001" and f.report_date == date(2023, 9, 30)
    assert document_url(sub.cik, f) == (
        "https://www.sec.gov/Archives/edgar/data/999999/000099999923000001/acme-20230930.htm")


ARCHIVED = [{"accessionNumber": "0000999999-15-000001", "filingDate": "2015-11-01",
             "reportDate": "2015-09-30", "form": "10-K", "primaryDocument": "acme-20150930.htm"}]


def test_submissions_follow_the_archive_pages_to_older_annual_reports(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={"CIK0000999999-submissions-001.json": ARCHIVED})
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    assert sub.unavailable == ()


def test_an_archive_page_that_cannot_be_read_is_reported_and_the_recent_filings_still_count(
        tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={"CIK0000999999-submissions-001.json": None})
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2023]
    [why] = sub.unavailable
    assert why.startswith("source_unavailable:") and "submissions-001" in why


def test_pad_cik_and_financial_sic():
    assert pad_cik(320193) == "0000320193"
    assert is_financial_sic("6021") and is_financial_sic(6798) and is_financial_sic("6331")
    assert not is_financial_sic("3571") and not is_financial_sic(None) and not is_financial_sic("")
    assert not is_financial_sic("5999") and not is_financial_sic("6800")


def test_parse_companyfacts_keeps_filing_attributes_and_exact_decimals(client):
    name, facts, fetched_on = client.companyfacts("999999")
    assert fetched_on == date(2026, 10, 21)
    assert name == "Acme Corp" and len(facts) == 1
    f = facts[0]
    assert f.concept == "us-gaap:Revenues" and str(f.value) == "1000"
    assert f.fy == 2023 and f.form == "10-K" and f.start == date(2022, 10, 1)


def test_parse_companyfacts_ignores_non_standard_taxonomies():
    body = (b'{"entityName":"X","facts":{"srt":{"A":{"units":{"USD":[{"end":"2023-09-30",'
            b'"val":1,"accn":"a","fy":2023,"fp":"FY","form":"10-K","filed":"2023-11-01"}]}}}}}')
    assert parse_companyfacts(body)[1] == []


def test_a_refusal_on_an_archive_page_stops_the_pagination(tmp_path):
    pages = [f"CIK0000999999-submissions-00{i}.json" for i in (1, 2, 3)]
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={p: None for p in pages})
    calls = []

    def transport(url, headers):
        calls.append(url)
        return 403, b"denied"

    fetcher = CachedFetcher(tmp_path, transport=transport, today=lambda: date(2026, 10, 21),
                            sleep=lambda s: None)
    sub = SecClient(fetcher).submissions("999999")
    assert calls == [URL_SUBMISSIONS_PAGE.format(name=pages[0])]
    assert [f.report_date.year for f in sub.annual_filings()] == [2023]
    assert len(sub.unavailable) == 3
    assert all(u.startswith("source_unavailable:") for u in sub.unavailable)
    assert [any(p in u for u in sub.unavailable) for p in pages] == [True] * 3
