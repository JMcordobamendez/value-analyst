import json
from datetime import date
from decimal import Decimal

import pytest

from valor.http import CachedFetcher, FetchError, cache_key, seed_cache
from valor.sec.client import (
    ANNUAL_FORMS,
    URL_FACTS,
    URL_SUBMISSIONS,
    URL_SUBMISSIONS_PAGE,
    URL_TICKERS,
    Filing,
    SecClient,
    UnsupportedQuery,
    document_url,
    is_financial_sic,
    pad_cik,
)
from valor.sec.facts import RawFact, parse_companyfacts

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


# ---- round 1: wrong shapes, unreadable content, field mapping, pagination, small edges ----

CIK = "0000999999"
PAGE1, PAGE2, PAGE3 = (f"CIK0000999999-submissions-00{i}.json" for i in (1, 2, 3))
DAY = "2026-10-21"
WRONG_ANY = [b"[]", b"null", b'"x"', b"42"]


def _client(tmp_path):
    return SecClient(CachedFetcher(tmp_path, offline=True))


def _sub_json(**over):
    body = {"cik": "999999", "name": "Acme Corp", "tickers": ["ACME"], "sic": "3571",
            "sicDescription": "x", "filings": {"recent": {
                "accessionNumber": [], "filingDate": [], "reportDate": [], "form": [],
                "primaryDocument": []}, "files": []}}
    for key, value in over.items():
        if key == "files":
            body["filings"]["files"] = value
        elif value is ...:
            del body[key]
        else:
            body[key] = value
    return json.dumps(body).encode()


@pytest.mark.parametrize("body", WRONG_ANY + [b'{"a": 1}', b'{"1": []}', b'{"1": {"cik_str": 1}}'])
def test_a_wrongly_shaped_ticker_table_is_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_TICKERS, body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).candidates("acme")


@pytest.mark.parametrize("body", WRONG_ANY + [
    _sub_json(name=...), _sub_json(name=None), _sub_json(files=None), _sub_json(files=[{}]),
    _sub_json(files=["x"]), _sub_json(tickers=None), _sub_json(tickers=[1]),
    b'{"name": "A", "filings": []}', b'{"name": "A", "filings": {"recent": []}}'])
def test_wrongly_shaped_submissions_are_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).submissions("999999")


@pytest.mark.parametrize("body", WRONG_ANY + [b'{"accessionNumber": []}'])
def test_a_wrongly_shaped_archive_page_is_reported_not_raised(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    seed_cache(tmp_path, URL_SUBMISSIONS_PAGE.format(name=PAGE1), body, DAY)
    sub = _client(tmp_path).submissions("999999")
    [why] = sub.unavailable
    assert why.startswith("source_unavailable:") and PAGE1 in why


@pytest.mark.parametrize("body", WRONG_ANY + [
    b'{"facts": []}', b'{"facts": null}', b'{"facts": {"us-gaap": []}}',
    b'{"facts": {"us-gaap": {"A": []}}}', b'{"facts": {"us-gaap": {"A": {"units": []}}}}',
    b'{"facts": {"us-gaap": {"A": {"units": {"USD": [{}]}}}}}',
    b'{"facts": {"us-gaap": {"A": {"units": {"USD": [1]}}}}}'])
def test_wrongly_shaped_companyfacts_are_a_fetch_error(tmp_path, body):
    seed_cache(tmp_path, URL_FACTS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).companyfacts("999999")


KINDS = {
    "tickers": (URL_TICKERS, lambda c: c.candidates("acme")),
    "submissions": (URL_SUBMISSIONS.format(cik=CIK), lambda c: c.submissions("999999")),
    "facts": (URL_FACTS.format(cik=CIK), lambda c: c.companyfacts("999999")),
}


@pytest.mark.parametrize("kind", KINDS)
def test_a_truncated_body_names_the_url_and_the_frozen_entry_offline(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    with pytest.raises(FetchError) as info:
        call(_client(tmp_path))
    message = str(info.value)
    assert url in message and "cache entry" in message and str(tmp_path) in message
    assert "frozen" in message and "retry" not in message


@pytest.mark.parametrize("kind", KINDS)
def test_a_truncated_body_online_advises_deleting_the_entry(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    fetcher = CachedFetcher(tmp_path, today=lambda: date(2026, 10, 21))
    with pytest.raises(FetchError) as info:
        call(SecClient(fetcher))
    message = str(info.value)
    assert url in message and "cache entry" in message and str(tmp_path) in message
    assert "delete" in message and "retry" in message and "frozen" not in message


def test_a_truncated_archive_page_is_reported_with_its_cache_entry(tmp_path):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    seed_cache(tmp_path, URL_SUBMISSIONS_PAGE.format(name=PAGE1), b'{"a": ', DAY)
    [why] = _client(tmp_path).submissions("999999").unavailable
    assert PAGE1 in why and "cache entry" in why


def test_decimal_values_keep_their_exact_text():
    body = (b'{"entityName":"X","facts":{"us-gaap":{"A":{"units":{"USD":[{"end":"2023-09-30",'
            b'"val":0.07,"accn":"a","fy":2023,"fp":"FY","form":"10-K","filed":"2023-11-01"}]}}}}}')
    [fact] = parse_companyfacts(body)[1]
    assert str(fact.value) == "0.07"


def test_every_raw_fact_field_is_mapped_and_fy_is_the_reports_not_the_end_year():
    body = json.dumps({"entityName": "X", "facts": {
        "ifrs-full": {"Revenue": {"units": {"EUR": [
            {"start": "2021-01-01", "end": "2021-12-31", "val": 5, "accn": "0001-22-000001",
             "fy": 2022, "fp": "FY", "form": "20-F", "filed": "2022-03-01"}]}}},
        "dei": {"EntityPublicFloat": {"units": {"shares": [
            {"end": "2021-06-30", "val": 7, "accn": "0001-22-000002", "fy": 2022, "fp": "Q2",
             "form": "10-Q", "filed": "2022-02-02"}]}}}}}).encode()
    name, facts = parse_companyfacts(body)
    assert name == "X"
    assert facts == [
        RawFact("ifrs-full:Revenue", "EUR", date(2021, 1, 1), date(2021, 12, 31), Decimal(5),
                "0001-22-000001", "20-F", date(2022, 3, 1), 2022, "FY"),
        RawFact("dei:EntityPublicFloat", "shares", None, date(2021, 6, 30), Decimal(7),
                "0001-22-000002", "10-Q", date(2022, 2, 2), 2022, "Q2")]


def test_fetched_on_is_the_cache_entry_date_not_today(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS, day="2026-09-15")
    assert _client(tmp_path).submissions("999999").fetched_on == date(2026, 9, 15)


def test_an_unreadable_archive_page_does_not_hide_the_next_one(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={PAGE1: None, PAGE2: ARCHIVED})
    sub = _client(tmp_path).submissions("999999")
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    [why] = sub.unavailable
    assert PAGE1 in why


def test_a_refusal_on_the_second_page_keeps_the_first_and_does_not_request_the_third(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             archive={PAGE1: ARCHIVED, PAGE2: None, PAGE3: None})
    calls = []

    def transport(url, headers):
        calls.append(url)
        return 429, b""

    fetcher = CachedFetcher(tmp_path, transport=transport, today=lambda: date(2026, 10, 21),
                            sleep=lambda s: None)
    sub = SecClient(fetcher).submissions("999999")
    assert calls == [URL_SUBMISSIONS_PAGE.format(name=PAGE2)]
    assert [f.report_date.year for f in sub.annual_filings()] == [2015, 2023]
    assert len(sub.unavailable) == 2
    assert PAGE2 in sub.unavailable[0] and PAGE3 in sub.unavailable[1]


@pytest.mark.parametrize("sic", ["6000", "6512", "6799", 6000, 6799])
def test_financial_sic_inside_the_block(sic):
    assert is_financial_sic(sic)


@pytest.mark.parametrize("sic", ["5999", "6800", 6800])
def test_financial_sic_outside_the_block(sic):
    assert not is_financial_sic(sic)


def test_the_annual_forms_are_exactly_these():
    assert ANNUAL_FORMS == ("10-K", "10-K405", "10-KT", "20-F", "40-F")


@pytest.mark.parametrize("form,annual", [
    ("10-K", True), ("10-K405", True), ("10-KT", True), ("20-F", True), ("40-F", True),
    ("10-K/A", False), ("10-Q", False), ("8-K", False), ("20-F/A", False)])
def test_which_forms_are_annual_reports(form, annual):
    assert Filing("a", form, date(2023, 1, 1), None, "d.htm").is_annual is annual


def test_a_superscript_digit_is_not_a_cik_and_does_not_crash(client):
    assert client.candidates("\u00b2") == []


def test_a_lowercase_isin_is_refused_too(client):
    with pytest.raises(UnsupportedQuery, match="ISIN"):
        client.candidates("es0148396007")


# ---- round 2: leaf types, exact paths, column lengths, small edges ----

def _sub_obj(**over):
    return json.loads(_sub_json(**over))


def _with_recent(**cols):
    base = {"accessionNumber": ["a-1"], "filingDate": ["2023-11-01"], "reportDate": ["2023-09-30"],
            "form": ["10-K"], "primaryDocument": ["a.htm"]}
    base.update(cols)
    body = _sub_obj()
    body["filings"]["recent"] = base
    return json.dumps(body).encode()


@pytest.mark.parametrize("body", [
    b'{"1": {"cik_str": 1, "ticker": null, "title": "A"}}',
    b'{"1": {"cik_str": 1, "ticker": 5, "title": "A"}}',
    b'{"1": {"cik_str": 1, "ticker": "A", "title": null}}',
    b'{"1": {"cik_str": 1, "ticker": "A", "title": 7}}'])
def test_ticker_table_leaves_must_be_text(tmp_path, body):
    seed_cache(tmp_path, URL_TICKERS, body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).candidates("acme")


@pytest.mark.parametrize("body", [
    _with_recent(accessionNumber=[None]), _with_recent(accessionNumber=[5]),
    _with_recent(form=[None]), _with_recent(form=[10]),
    _with_recent(primaryDocument=[None]), _with_recent(primaryDocument=[3]),
    _sub_json(sic=3571), _sub_json(sic="abc"), _sub_json(sic=["3571"]),
    _sub_json(files=[{"name": None}]), _sub_json(files={}), _sub_json(files=""),
    _sub_json(tickers="ACME")])
def test_submissions_leaves_must_have_the_right_type(tmp_path, body):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).submissions("999999")


@pytest.mark.parametrize("column", ["filingDate", "reportDate", "form", "primaryDocument"])
def test_a_column_of_another_length_is_a_fetch_error(tmp_path, column):
    cols = {"filingDate": ["2023-11-01"] * 2, "reportDate": ["2023-09-30"] * 2,
            "form": ["10-K"] * 2, "primaryDocument": ["a.htm"] * 2}
    cols = {column: cols[column]}
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _with_recent(**cols), DAY)
    with pytest.raises(FetchError, match="differ in length"):
        _client(tmp_path).submissions("999999")


def _fact(**over):
    row = {"end": "2023-09-30", "val": 1, "accn": "a", "fy": 2023, "fp": "FY", "form": "10-K",
           "filed": "2023-11-01"}
    row.update(over)
    return json.dumps({"entityName": "X", "facts": {"us-gaap": {"A": {"units": {
        "USD": [row]}}}}}).encode()


@pytest.mark.parametrize("body", [
    _fact(accn=None), _fact(accn=5), _fact(form=None), _fact(form=10), _fact(val="abc"),
    json.dumps({"entityName": None, "facts": {}}).encode(),
    json.dumps({"entityName": 5, "facts": {}}).encode()])
def test_companyfacts_leaves_must_have_the_right_type(tmp_path, body):
    seed_cache(tmp_path, URL_FACTS.format(cik=CIK), body, DAY)
    with pytest.raises(FetchError, match="cache entry"):
        _client(tmp_path).companyfacts("999999")


@pytest.mark.parametrize("kind", KINDS)
def test_the_unusable_message_carries_the_exact_cache_body_path(tmp_path, kind):
    url, call = KINDS[kind]
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    with pytest.raises(FetchError) as info:
        call(_client(tmp_path))
    assert str(tmp_path / f"{cache_key(url)}.body") in str(info.value)


def test_the_archive_page_message_carries_the_exact_cache_body_path(tmp_path):
    seed_cache(tmp_path, URL_SUBMISSIONS.format(cik=CIK), _sub_json(files=[{"name": PAGE1}]), DAY)
    url = URL_SUBMISSIONS_PAGE.format(name=PAGE1)
    seed_cache(tmp_path, url, b'{"a": ', DAY)
    [why] = _client(tmp_path).submissions("999999").unavailable
    assert str(tmp_path / f"{cache_key(url)}.body") in why


def test_an_arabic_indic_digit_is_not_a_cik(tmp_path):
    seed_tickers(tmp_path, [(3, "THREE", "Three Co")])
    assert _client(tmp_path).candidates("\u0663") == []


def test_submissions_keep_the_registrants_tickers_and_sic_description(tmp_path):
    seed_sec(tmp_path, cik=999999, name="Acme Corp", ticker="ACME", sic="3571",
             facts=facts_payload(999999, "Acme Corp", []), filings=FILINGS,
             extra_tickers=("ACMEB",))
    sub = _client(tmp_path).submissions("999999")
    assert sub.tickers == ("ACME", "ACMEB") and sub.sic_description == "synthetic"
