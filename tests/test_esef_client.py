"""filings.xbrl.org: entities by name, filings by LEI (every page, refreshed after a week), and one
consolidated report per fiscal year, its twins compared figure by figure."""

import json
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, entity_item, fact, filing_item, page, statements, xbrl_json, year

from valor.esef.client import (
    BASE,
    URL_FILINGS,
    ClientError,
    EsefClient,
    EsefEntity,
    absolute,
    choose_reports,
)
from valor.esef.report import read_report
from valor.http import CachedFetcher, NotJson, SourceRefused
from valor.identifiers import is_isin, is_lei

OTHER_LEI = "529900OTRAENTIDAD094"


@pytest.mark.parametrize("lei", ["549300TTCXZOGZM2EY83", "213800ZVIELEA55JMJ32", "529900EJEMPLOIND0044"])
def test_real_and_invented_leis_with_their_check_digits_are_valid(lei):
    assert is_lei(lei)


@pytest.mark.parametrize("text", ["549300TTCXZOGZM2EY84", "549300TTCXZOGZM2EY8", "549300ttcxzogzm2ey83",
                                  "ES0148396007", ""])
def test_a_mistyped_lei_is_refused(text):
    assert not is_lei(text)


@pytest.mark.parametrize(("isin", "ok"), [("ES0148396007", True), ("GB0002374006", True),
                                          ("US0378331005", True), ("ES0148396008", False),
                                          ("E50148396007", False), ("ES014839600", False)])
def test_an_isin_is_checked_by_its_luhn_digit(isin, ok):
    assert is_isin(isin) is ok


class Site:
    """A fake filings.xbrl.org: URL -> body, and the URLs asked for, in order."""

    def __init__(self, pages: dict[str, bytes]):
        self.pages, self.asked = pages, []

    def __call__(self, url, headers):
        self.asked.append(url)
        return (200, self.pages[url]) if url in self.pages else (404, b"")


def client(tmp_path, site, today=date(2026, 10, 31)):
    return EsefClient(CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: today))


def test_the_filings_of_an_lei_are_read_from_every_page(tmp_path):
    first, second = URL_FILINGS.format(lei=LEI), BASE + "/api/entities/x/filings?page=2"
    site = Site({first: page([filing_item(date(2025, 12, 31))], "/api/entities/x/filings?page=2"),
                 second: page([filing_item(date(2024, 12, 31), published="2025-03-01")])})
    rows = client(tmp_path, site).filings(LEI)
    assert [r.filing_id[-20:] for r in rows] == ["2025-12-31-ESEF-ES-0", "2024-12-31-ESEF-ES-0"]
    assert rows[1].day == "2025-03-01" and rows[0].day == rows[0].date_added[:10]
    assert rows[0].json_url.startswith(f"/{LEI}/2025-12-31/") and site.asked == [first, second]


def test_the_list_is_asked_again_after_a_week_but_a_report_never(tmp_path):
    url = URL_FILINGS.format(lei=LEI)
    site = Site({url: page([filing_item(date(2025, 12, 31))]), BASE + "/r.json": b"{}"})
    client(tmp_path, site, today=date(2026, 10, 1)).filings(LEI)
    client(tmp_path, site, today=date(2026, 10, 7)).filings(LEI)
    assert site.asked.count(url) == 1
    client(tmp_path, site, today=date(2026, 10, 9)).filings(LEI)
    assert site.asked.count(url) == 2
    fetcher = CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: date(2026, 10, 1))
    fetcher.get(BASE + "/r.json", max_age_days=None)
    CachedFetcher(tmp_path, transport=site, min_interval=0, today=lambda: date(2030, 1, 1)).get(
        BASE + "/r.json", max_age_days=None)
    assert site.asked.count(BASE + "/r.json") == 1


def test_an_entity_the_register_does_not_know_has_no_filings_and_a_bad_lei_is_refused(tmp_path):
    assert client(tmp_path, Site({})).filings(LEI) == []
    with pytest.raises(ClientError, match="not a valid LEI"):
        client(tmp_path, Site({})).filings("549300TTCXZOGZM2EY84")


def test_a_page_that_is_not_a_json_api_list_is_an_error_that_names_it(tmp_path):
    url = URL_FILINGS.format(lei=LEI)
    with pytest.raises(ClientError, match="not a JSON:API list") as caught:
        client(tmp_path, Site({url: b'{"errors": []}'})).filings(LEI)
    assert caught.value.code == "esef_unreadable"


def search_url(val: str) -> str:
    from urllib.parse import quote
    flt = json.dumps([{"name": "name", "op": "ilike", "val": val}], separators=(",", ":"))
    return BASE + f"/api/entities?filter={quote(flt)}&page%5Bsize%5D=20"


def test_entities_are_searched_by_every_word_of_the_name_in_any_order(tmp_path):
    """One request, by the longest word; every word must then be in the name, in any order."""
    site = Site({search_url("%industrial%"): page([entity_item(LEI, "EJEMPLO INDUSTRIAL SA"),
                                                   entity_item("not-a-lei", "BROKEN"),
                                                   entity_item(LEI, "EJEMPLO INDUSTRIAL SA"),
                                                   entity_item(OTHER_LEI, "OTRA INDUSTRIAL SA")])})
    expected = [EsefEntity(LEI, "EJEMPLO INDUSTRIAL SA")]
    assert client(tmp_path, site).search("Ejemplo  INDUSTRIAL") == expected
    assert client(tmp_path, site).search("industrial ejemplo") == expected
    assert client(tmp_path, site).search("  ") == []


def test_a_wildcard_typed_in_the_name_is_a_character_not_a_wildcard(tmp_path):
    site = Site({search_url("%100\\%\\_ejemplo%"): page([entity_item(LEI, "100%_EJEMPLO SA"),
                                                         entity_item(OTHER_LEI, "100X EJEMPLO SA")])})
    assert client(tmp_path, site).search("100%_ejemplo") == [EsefEntity(LEI, "100%_EJEMPLO SA")]


def test_only_files_of_the_register_are_fetched():
    assert absolute("/a/b.json") == BASE + "/a/b.json"
    assert absolute(BASE + "/a/b.json") == BASE + "/a/b.json"
    with pytest.raises(ClientError, match="not a file of filings.xbrl.org"):
        absolute("https://example.com/a.json")


def _read(item, facts):
    from valor.esef.client import _row
    row = _row(item)
    return row, read_report(xbrl_json(facts), filing_id=row.filing_id)


def test_one_report_per_fiscal_year_the_highest_variant_wins_and_twins_are_compared():
    end = date(2025, 12, 31)
    english = _read(filing_item(end, variant=0, date_added="2026-04-02 10:00:00"),
                    statements(2025, revenue=1000, assets=5000))
    spanish = _read(filing_item(end, variant=1, date_added="2026-04-01 10:00:00"),  # added earlier
                    statements(2025, revenue=1000, assets=5000))
    chosen, ignored = choose_reports([spanish, english], LEI)
    assert list(chosen) == [end] and ignored == []
    assert chosen[end].row.variant == 1 and chosen[end].twins == [english[0].filing_id]
    assert chosen[end].disagreements == []


def test_jurisdiction_twins_with_a_wrong_api_date_are_one_year_and_a_disagreement_is_listed():
    """Of two filings with the same re-submission number the latest upload wins (here GB, which its
    filing id would put first)."""
    end = date(2025, 12, 31)
    gb = _read(filing_item(end, country="GB", api_period_end=date(2026, 2, 12),
                           date_added="2026-03-02 10:00:00"), statements(2025, revenue=1000, assets=5000))
    start, _ = year(2025)
    nl = _read(filing_item(end, country="NL", api_period_end=date(2026, 2, 12),
                           date_added="2026-03-01 10:00:00"),
               [f for f in statements(2025, revenue=1000, assets=5000)
                if f["dimensions"]["concept"] != "ifrs-full:Revenue"]
               + [fact("ifrs-full:Revenue", 1001 * 10**6, end, start=start)])
    chosen, _ = choose_reports([gb, nl], LEI)
    [choice] = chosen.values()
    assert choice.row.country == "GB" and choice.twins == [nl[0].filing_id]
    assert len(choice.disagreements) == 1
    diff = choice.disagreements[0]
    assert (diff["concept"], diff["end"]) == ("ifrs-full:Revenue", "2025-12-31")
    assert diff["values"] == {gb[0].filing_id: ["1000000000"], nl[0].filing_id: ["1001000000"]}


def test_textual_differences_of_one_number_are_no_disagreement():
    end = date(2025, 12, 31)
    start, _ = year(2025)
    base = [f for f in statements(2025, revenue=1000, assets=5000)]
    a = _read(filing_item(end, variant=0), [*base, fact("ifrs-full:BasicEarningsLossPerShare", "1.20", end,
                                                       start=start, unit="iso4217:EUR/xbrli:shares")])
    b = _read(filing_item(end, variant=1), [*base, fact("ifrs-full:BasicEarningsLossPerShare", "1.2", end,
                                                       start=start, unit="iso4217:EUR/xbrli:shares")])
    chosen, _ = choose_reports([a, b], LEI)
    assert chosen[end].disagreements == []
    assert {f.value for f in b[1].facts if "Basic" in f.concept} == {Decimal("1.2")}


def test_parent_only_untagged_and_other_entity_reports_are_left_out_with_why():
    end = date(2025, 12, 31)
    start, _ = year(2025)
    separate = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
    parent = _read(filing_item(end, variant=2), [fact("ifrs-full:Revenue", 5, end, start=start, **separate),
                                                 fact("ifrs-full:Assets", 5, end, **separate)])
    group = _read(filing_item(end, variant=0), statements(2025, revenue=1000, assets=5000))
    stranger = _read(filing_item(end, variant=3),
                     statements(2025, revenue=1, assets=1, extra=[]))
    stranger = (stranger[0], type(stranger[1])(**{**stranger[1].__dict__, "lei": "529900OTRAENTIDAD094"}))
    chosen, ignored = choose_reports([parent, group, stranger], LEI)
    assert chosen[end].row.variant == 0 and chosen[end].twins == []
    assert ignored == [{"filing": parent[0].filing_id, "why": "parent_only"},
                       {"filing": stranger[0].filing_id, "why": "other_entity:529900OTRAENTIDAD094"}]


def test_a_failed_page_after_the_first_is_an_error_never_the_pages_read_so_far(tmp_path):
    first, second = URL_FILINGS.format(lei=LEI), BASE + "/api/entities/x/filings?page=2"
    body = page([filing_item(date(2025, 12, 31))], "/api/entities/x/filings?page=2")
    with pytest.raises(ClientError) as caught:  # 404 on page 2
        client(tmp_path / "a", Site({first: body})).filings(LEI)
    assert caught.value.code == "esef_unreadable" and "page=2" in str(caught.value)

    def broken(url, headers):
        return (200, body) if url == first else (500, b"")

    with pytest.raises(ClientError) as caught:  # any other failure on page 2
        client(tmp_path / "b", broken).filings(LEI)
    assert caught.value.code == "esef_unreadable"
    assert second in str(caught.value)


def test_a_200_that_is_not_json_is_an_unreadable_page_and_does_not_stay_cached(tmp_path):
    url = URL_FILINGS.format(lei=LEI)
    site = Site({url: b"<html>maintenance</html>"})
    with pytest.raises(ClientError) as caught:
        client(tmp_path, site).filings(LEI)
    assert caught.value.code == "esef_unreadable"
    site.pages[url] = page([filing_item(date(2025, 12, 31))])
    assert len(client(tmp_path, site).filings(LEI)) == 1  # fetched again, not served from the cache
    assert site.asked.count(url) == 2


def test_a_refusal_on_a_later_page_propagates_unchanged_and_a_non_json_page_is_typed(tmp_path):
    first = URL_FILINGS.format(lei=LEI)
    body = page([filing_item(date(2025, 12, 31))], "/api/entities/x/filings?page=2")

    def refusing(url, headers):
        return (200, body) if url == first else (429, b"")

    with pytest.raises(SourceRefused):
        client(tmp_path / "a", refusing).filings(LEI)

    def html(url, headers):
        return (200, body) if url == first else (200, b"<html></html>")

    with pytest.raises(ClientError) as caught:
        client(tmp_path / "b", html).filings(LEI)
    assert isinstance(caught.value.__cause__, NotJson) and caught.value.code == "esef_unreadable"
