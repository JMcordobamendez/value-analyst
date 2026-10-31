"""GLEIF: an ISIN leads to its LEI, a name to candidates (never one picked), an LEI to its record and
to every ISIN linked to it."""

import json

import pytest
from esef_support import LEI, isin_items, lei_record

from valor.gleif import (
    API,
    URL_BY_ISIN,
    URL_ISINS,
    URL_RECORD,
    URL_SEARCH,
    GleifClient,
    GleifError,
    LeiRecord,
)
from valor.http import CachedFetcher

ISIN = "ES0000EJEMP5"  # invented, with a valid check digit


class Site:
    def __init__(self, pages):
        self.pages, self.asked = pages, []

    def __call__(self, url, headers):
        self.asked.append(url)
        return (200, self.pages[url]) if url in self.pages else (404, b"")


def gleif(tmp_path, pages):
    return GleifClient(CachedFetcher(tmp_path, transport=Site(pages), min_interval=0))


def body(data, next_url=None):
    return json.dumps({"data": data, "links": {"next": next_url} if next_url else {}}).encode()


def test_an_isin_leads_to_the_record_of_its_lei(tmp_path):
    client = gleif(tmp_path, {URL_BY_ISIN.format(isin=ISIN): body([lei_record()])})
    assert client.by_isin(ISIN) == [LeiRecord(LEI, "EJEMPLO INDUSTRIAL, S.A.", "ES", "ACTIVE")]


def test_a_mistyped_isin_or_lei_is_refused_before_asking(tmp_path):
    client = gleif(tmp_path, {})
    with pytest.raises(GleifError, match="not a valid ISIN"):
        client.by_isin("ES0000EJEMP4")
    with pytest.raises(GleifError, match="not a valid LEI"):
        client.record("529900EJEMPLOIND0045")


def test_a_name_gives_every_candidate_and_none_is_picked(tmp_path):
    other = "529900OTRAENTIDAD094"
    url = URL_SEARCH.format(name="ejemplo%20industrial")
    client = gleif(tmp_path, {url: body([lei_record(), lei_record(other, "EJEMPLO INDUSTRIAL HOLDING")])})
    assert [r.lei for r in client.search("  ejemplo   industrial ")] == [LEI, other]
    assert client.search(" ") == []


def test_an_lei_gives_its_record_or_none_when_gleif_does_not_know_it(tmp_path):
    client = gleif(tmp_path, {URL_RECORD.format(lei=LEI): body(lei_record())})
    assert client.record(LEI).name == "EJEMPLO INDUSTRIAL, S.A."
    assert client.record("529900OTRAENTIDAD094") is None


def test_every_isin_of_an_lei_is_read_from_every_page_and_only_valid_ones(tmp_path):
    second = API + f"/lei-records/{LEI}/isins?page%5Bnumber%5D=2"
    client = gleif(tmp_path, {URL_ISINS.format(lei=LEI): body(isin_items(ISIN, "XS-NOT-AN-ISIN"), second),
                              second: body(isin_items("ES0148396007", ISIN))})
    assert client.isins(LEI) == ["ES0000EJEMP5", "ES0148396007"]


def test_a_next_page_off_the_api_or_a_broken_answer_is_an_error(tmp_path):
    client = gleif(tmp_path, {URL_ISINS.format(lei=LEI): body([], "https://example.com/next"),
                              URL_BY_ISIN.format(isin=ISIN): b"<html>maintenance</html>"})
    with pytest.raises(GleifError, match="off the GLEIF API"):
        client.isins(LEI)
    with pytest.raises(GleifError, match="not a GLEIF answer") as caught:
        client.by_isin(ISIN)
    assert caught.value.code == "gleif_unreadable"


def test_a_record_whose_lei_fails_its_check_is_unreadable_not_a_candidate(tmp_path):
    client = gleif(tmp_path, {URL_BY_ISIN.format(isin=ISIN): body([lei_record("549300TTCXZOGZM2EY84")])})
    with pytest.raises(GleifError, match="a record cannot be read"):
        client.by_isin(ISIN)


def test_a_refused_request_is_not_read_as_an_unknown_lei(tmp_path):
    from valor.http import SourceRefused

    client = gleif(tmp_path, {})
    client.fetcher._transport = lambda url, headers: (429, b"")
    with pytest.raises(SourceRefused):
        client.record(LEI)


def _with_address(address):
    item = lei_record()
    item["attributes"]["entity"]["legalAddress"] = address
    return item


@pytest.mark.parametrize("record", [
    {"type": "lei-records", "id": LEI},  # no attributes
    {"type": "lei-records", "attributes": [1]},
    _with_address("Madrid"),
    "text",
])
def test_a_malformed_record_is_gleif_unreadable_never_a_type_error(tmp_path, record):
    client = gleif(tmp_path, {URL_BY_ISIN.format(isin=ISIN): body([record]),
                              URL_RECORD.format(lei=LEI): body(record)})
    with pytest.raises(GleifError) as caught:
        client.by_isin(ISIN)
    assert caught.value.code == "gleif_unreadable"
    with pytest.raises(GleifError):
        client.record(LEI)


@pytest.mark.parametrize("answer", [
    json.dumps({"data": "text"}).encode(),
    json.dumps({"data": None}).encode(),
    json.dumps({"data": [], "links": [1]}).encode(),
    json.dumps({"data": [], "links": {"next": 5}}).encode(),
])
def test_a_malformed_answer_shape_is_gleif_unreadable(tmp_path, answer):
    client = gleif(tmp_path, {URL_ISINS.format(lei=LEI): answer,
                              URL_BY_ISIN.format(isin=ISIN): answer})
    with pytest.raises(GleifError) as caught:
        client.isins(LEI)
    assert caught.value.code == "gleif_unreadable"
    with pytest.raises(GleifError):
        client.by_isin(ISIN)


def test_a_search_cut_at_its_cap_says_there_are_more(tmp_path):
    url = URL_SEARCH.format(name="ejemplo")
    more = gleif(tmp_path / "a", {url: body([lei_record()], API + "/lei-records?page%5Bnumber%5D=2")})
    found = more.search("ejemplo")
    assert found == [LeiRecord(LEI, "EJEMPLO INDUSTRIAL, S.A.", "ES", "ACTIVE")]
    assert found.more is True
    whole = gleif(tmp_path / "b", {url: body([lei_record()])})
    assert whole.search("ejemplo").more is False
    assert whole.search(" ").more is False
