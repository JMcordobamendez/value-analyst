import json
from datetime import date

import pytest

from valor.fixtures import (
    seed_golden,
    trim_companyfacts,
    trim_inline_document,
    trim_submissions,
    trim_submissions_page,
    trim_tickers,
    wanted_pages,
)
from valor.http import CachedFetcher
from valor.sec.client import SecClient
from valor.sec.instance import scan_inline

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
    tickers_payload,
)


def quarterly(concept, filed, end, *, taxonomy="us-gaap", unit="USD", form="10-Q", val=1):
    return dict(taxonomy=taxonomy, concept=concept, unit=unit, end=end, val=val,
                accn=f"q-{filed}", fy=2021, fp="Q1", form=form, filed=filed)


def test_trim_companyfacts_keeps_every_concept_of_the_standard_taxonomies_not_just_mapped_ones():
    # Trimming by today's mapping would hide the very concept a golden failure says is missing.
    rows = acme_rows() + [
        dict(concept="SomethingNotMappedYet", unit="USD", start="2020-10-01", end="2021-09-30",
             val=1, accn="x", fy=2021, filed="2021-11-01"),
        dict(taxonomy="srt", concept="NotRead", unit="USD", start="2020-10-01",
             end="2021-09-30", val=1, accn="x", fy=2021, filed="2021-11-01")]
    trimmed = json.loads(trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", rows),
                                           min_end_year=2020))
    assert "SomethingNotMappedYet" in trimmed["facts"]["us-gaap"] and "Revenues" in trimmed[
        "facts"]["us-gaap"]
    assert "srt" not in trimmed["facts"]
    ends = {r["end"][:4] for r in trimmed["facts"]["us-gaap"]["Revenues"]["units"]["USD"]}
    assert ends == {"2020", "2021"} and trimmed["entityName"] == "Acme Corp"


def test_trim_companyfacts_keeps_quarterly_rows_since_the_second_latest_annual_report():
    # Annual reports were filed 2019-11-01, 2020-11-01 and 2021-11-01: the cut is 2020-11-01.
    rows = acme_rows() + [
        quarterly("Assets", "2019-08-01", "2019-06-30"),  # older than the cut: dropped
        quarterly("Assets", "2021-02-01", "2020-12-31"),  # kept
        quarterly("EntityCommonStockSharesOutstanding", "2022-05-01", "2022-04-20",
                  taxonomy="dei", unit="shares"),  # a later cover count: kept
    ]
    trimmed = json.loads(trim_companyfacts(facts_payload(ACME_CIK, "Acme Corp", rows),
                                           min_end_year=2019))
    q = [r for r in trimmed["facts"]["us-gaap"]["Assets"]["units"]["USD"] if r["form"] == "10-Q"]
    assert [r["filed"] for r in q] == ["2021-02-01"]
    [cover] = trimmed["facts"]["dei"]["EntityCommonStockSharesOutstanding"]["units"]["shares"]
    assert cover["filed"] == "2022-05-01"
    annual = {r["form"] for r in trimmed["facts"]["us-gaap"]["Revenues"]["units"]["USD"]}
    assert annual == {"10-K"}


def test_filed_through_freezes_the_data_as_of_a_day():
    # The FY2021 10-K (filed 2021-11-01) and a later 10-Q appear after the snapshot day.
    rows = acme_rows() + [quarterly("Assets", "2021-02-01", "2020-12-31"),
                          quarterly("Assets", "2022-02-01", "2021-12-31")]
    body = facts_payload(ACME_CIK, "Acme Corp", rows)
    snap = json.loads(trim_companyfacts(body, min_end_year=2019, filed_through="2021-06-30"))
    filed = {r["filed"] for u in snap["facts"]["us-gaap"]["Assets"]["units"].values() for r in u}
    assert max(filed) == "2021-02-01" and "2021-11-01" not in filed and "2022-02-01" not in filed
    subs = submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS)
    recent = json.loads(trim_submissions(subs, min_filed_year=2019,
                                         filed_through="2021-06-30"))["filings"]["recent"]
    assert recent["filingDate"] == ["2019-11-01", "2020-11-01"]


def test_trim_inline_document_keeps_the_header_and_the_facts_and_drops_the_narrative():
    full = acme_html(2021)
    kept = trim_inline_document(full)
    assert b"Risk Factors" not in kept  # the narrative is gone
    args = dict(accession="a", form="10-K", filed=date(2021, 11, 1))
    assert scan_inline(kept, **args) == scan_inline(full, **args)
    [fact] = scan_inline(kept, **args).facts
    assert fact.concept == "acme:SubscriptionRevenue" and fact.value == 33_000_000


def test_trim_submissions_keeps_annual_filings_from_the_cutoff_and_drops_archive_pages():
    filings = ACME_FILINGS + [
        {"accessionNumber": "q", "filingDate": "2021-08-01", "reportDate": "2021-06-30",
         "form": "10-Q", "primaryDocument": "q.htm"}]
    body = submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", filings)
    data = json.loads(trim_submissions(body, min_filed_year=2020))
    recent = data["filings"]["recent"]
    assert recent["form"] == ["10-K", "10-K"] and recent["filingDate"] == ["2020-11-01", "2021-11-01"]
    assert data["filings"]["files"] == [] and data["sic"] == "3571"


def test_trim_tickers_keeps_every_class_of_one_company():
    body = json.dumps({"0": {"cik_str": 111, "ticker": "GOOGL", "title": "Alphabet"},
                       "1": {"cik_str": 111, "ticker": "GOOG", "title": "Alphabet"},
                       "2": {"cik_str": 2, "ticker": "X", "title": "Other"}}).encode()
    kept = json.loads(trim_tickers(body, 111))
    assert sorted(v["ticker"] for v in kept.values()) == ["GOOG", "GOOGL"]


def kept_filed(body, min_end_year=2019, **kw):
    """(form, filed) of every Assets row left after trimming."""
    trimmed = json.loads(trim_companyfacts(body, min_end_year=min_end_year, **kw))
    rows = trimmed["facts"]["us-gaap"]["Assets"]["units"]["USD"]
    return sorted({(r["form"], r["filed"]) for r in rows})


def test_a_10q_between_the_oldest_and_the_second_latest_annual_report_is_dropped():
    # 10-Ks filed 2019-11-01, 2020-11-01, 2021-11-01: the cut is 2020-11-01.
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2020-02-01", "2019-12-31"),  # between the oldest and the second latest
        quarterly("Assets", "2020-11-01", "2020-09-30"),  # filed exactly on the cut day
        quarterly("Assets", "2020-11-02", "2020-09-30", form="10-Q/A")])
    forms = kept_filed(body)
    assert ("10-Q", "2020-02-01") not in forms
    assert ("10-Q", "2020-11-01") in forms and ("10-Q/A", "2020-11-02") in forms


def test_only_annual_and_quarterly_forms_are_kept():
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2021-12-01", "2021-09-30", form="8-K"),
        quarterly("Assets", "2022-02-01", "2021-12-31", form="10-Q"),
        dict(concept="Assets", unit="USD", end="2020-09-30", val=1, accn="a", fy=2020,
             form="10-K/A", filed="2021-01-15")])
    forms = {form for form, _ in kept_filed(body)}
    assert forms == {"10-K", "10-K/A", "10-Q"}


def test_a_row_filed_exactly_on_the_snapshot_day_is_kept_and_the_next_day_is_not():
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2021-06-30", "2021-03-31"), quarterly("Assets", "2021-07-01", "2021-03-31")])
    filed = {f for _, f in kept_filed(body, filed_through="2021-06-30")}
    assert "2021-06-30" in filed and "2021-07-01" not in filed


def test_the_second_latest_annual_report_is_taken_as_of_the_snapshot_day():
    # As of 2021-06-30 the annual reports are 2019-11-01 and 2020-11-01, so the cut is 2019-11-01
    # and a 10-Q filed in 2020-02 belongs to the snapshot; the cut of today's data (2020-11-01)
    # would lose it.
    body = facts_payload(ACME_CIK, "Acme Corp", acme_rows() + [
        quarterly("Assets", "2020-02-01", "2019-12-31")])
    assert ("10-Q", "2020-02-01") in kept_filed(body, filed_through="2021-06-30")
    assert ("10-Q", "2020-02-01") not in kept_filed(body)


def inline_doc(namespace, body_extra="", header=True):
    head = ("<ix:header><ix:resources><xbrli:context id=\"FY\"><xbrli:entity><xbrli:identifier "
            "scheme=\"x\">1</xbrli:identifier></xbrli:entity><xbrli:period><xbrli:startDate>"
            "2020-10-01</xbrli:startDate><xbrli:endDate>2021-09-30</xbrli:endDate></xbrli:period>"
            "</xbrli:context><xbrli:unit id=\"usd\"><xbrli:measure>iso4217:USD</xbrli:measure>"
            "</xbrli:unit></ix:resources></ix:header>") if header else ""
    return (f'<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
            f'xmlns:ix="{namespace}" xmlns:xbrli="http://www.xbrl.org/2003/instance" '
            f'xmlns:acme="http://acme.example/x"><body>{head}<h2>Risk Factors</h2>{body_extra}'
            "</body></html>").encode()


FACT = ('<p><ix:nonFraction name="acme:Thing" contextRef="FY" unitRef="usd" scale="6">33'
        "</ix:nonFraction> trailing prose</p>")
ARGS = dict(accession="a", form="10-K", filed=date(2021, 11, 1))


@pytest.mark.parametrize("namespace", ["http://www.xbrl.org/2008/inlineXBRL",
                                       "http://www.xbrl.org/2013/inlineXBRL"])
def test_trim_inline_document_knows_both_inline_xbrl_namespaces(namespace):
    full = inline_doc(namespace, FACT)
    kept = trim_inline_document(full)
    assert scan_inline(kept, **ARGS) == scan_inline(full, **ARGS)
    [fact] = scan_inline(kept, **ARGS).facts
    assert fact.value == 33_000_000


def test_trim_inline_document_keeps_a_nested_fact_once_and_drops_the_text_around_it():
    nested = ('<p><ix:nonFraction name="acme:Outer" contextRef="FY" unitRef="usd">'
              '<ix:nonFraction name="acme:Inner" contextRef="FY" unitRef="usd">5</ix:nonFraction>'
              "</ix:nonFraction> trailing prose</p>")
    kept = trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", nested))
    assert kept.count(b"acme:Inner") == 1 and kept.count(b"acme:Outer") == 1
    assert b"trailing prose" not in kept


def test_trim_inline_document_refuses_what_the_strict_parse_would_refuse():
    # recover=True used to repair this, so a capture could never see that the real filing fails.
    broken = inline_doc("http://www.xbrl.org/2013/inlineXBRL", FACT + "<p>a&nbsp;b</p>")
    with pytest.raises(ValueError, match="xml_error"):
        trim_inline_document(broken)
    with pytest.raises(ValueError, match="xml_error"):
        trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", FACT + "<p>"))


def test_trim_inline_document_with_no_inline_facts_is_an_error_not_an_empty_body():
    with pytest.raises(ValueError, match="no inline XBRL facts"):
        trim_inline_document(inline_doc("http://www.xbrl.org/2013/inlineXBRL", "<p>none</p>"))


def with_pages(body, pages):
    data = json.loads(body)
    data["filings"]["files"] = pages
    return json.dumps(data).encode()


PAGES = [{"name": "old.json", "filingFrom": "2001-01-01", "filingTo": "2016-12-31"},
         {"name": "mid.json", "filingFrom": "2017-01-01", "filingTo": "2019-12-31"},
         {"name": "future.json", "filingFrom": "2022-01-01", "filingTo": "2023-12-31"}]


def test_archive_pages_are_chosen_by_the_years_they_cover():
    body = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS), PAGES)
    assert wanted_pages(body, min_filed_year=2017) == ["mid.json", "future.json"]
    assert wanted_pages(body, min_filed_year=2017, filed_through="2021-06-30") == ["mid.json"]
    kept = json.loads(trim_submissions(body, min_filed_year=2017, filed_through="2021-06-30"))
    assert [f["name"] for f in kept["filings"]["files"]] == ["mid.json"]


def test_trim_submissions_page_applies_the_same_cut_as_the_recent_block():
    page = json.dumps({
        "accessionNumber": ["a", "b", "c", "d"], "filingDate": ["2016-05-01", "2018-02-01",
                                                                 "2018-06-01", "2019-02-01"],
        "reportDate": ["2015-12-31", "2017-12-31", "2018-03-31", "2018-12-31"],
        "form": ["10-K", "10-K", "10-Q", "10-K"], "primaryDocument": ["a", "b", "c", "d"]}).encode()
    kept = json.loads(trim_submissions_page(page, min_filed_year=2017, filed_through="2018-12-31"))
    assert kept["accessionNumber"] == ["b"]


def test_seed_golden_writes_the_archive_pages_where_the_client_reads_them(tmp_path):
    page = json.dumps({"accessionNumber": ["old"], "filingDate": ["2018-02-01"],
                       "reportDate": ["2017-12-31"], "form": ["10-K"],
                       "primaryDocument": ["old.htm"]}).encode()
    subs = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
                      [{"name": "mid.json", "filingFrom": "2017-01-01", "filingTo": "2019-12-31"}])
    seed_golden(tmp_path, cik=ACME_CIK, tickers=tickers_payload([(ACME_CIK, "ACME", "Acme Corp")]),
                submissions=subs, facts=facts_payload(ACME_CIK, "Acme Corp", acme_rows()),
                pages={"mid.json": page}, fetched_on="2026-10-21")
    sub = SecClient(CachedFetcher(tmp_path, offline=True)).submissions(str(ACME_CIK))
    assert "old" in {f.accession for f in sub.filings} and sub.unavailable == ()


def test_the_capture_and_the_engine_parse_an_inline_document_with_the_same_function():
    import valor.fixtures as fixtures
    import valor.sec.instance as instance

    assert fixtures.parse_inline_document is instance.parse_inline_document
    assert instance.INLINE_PARSER_OPTIONS == {"resolve_entities": False, "no_network": True}


def test_the_shared_parse_refuses_what_scan_inline_refuses_and_expands_nothing():
    from lxml import etree

    from valor.sec.instance import UnscannableDocument, parse_inline_document

    with pytest.raises(UnscannableDocument, match="xml_error"):
        parse_inline_document(b"<html><p>unclosed</html>")  # no recovery
    with pytest.raises(UnscannableDocument, match="unsupported_encoding"):
        parse_inline_document("﻿<html/>".encode("utf-16"))  # BOM the declaration cannot match
    bomb = b'<?xml version="1.0"?><!DOCTYPE h [<!ENTITY big "AAAA">]><h>&big;</h>'
    root = parse_inline_document(bomb)
    assert list(root)[0].tag is etree.Entity and "AAAA" not in "".join(root.itertext())


@pytest.mark.parametrize("entry, through, wanted", [
    ({"filingFrom": "2015-01-01", "filingTo": "2016-12-31"}, None, False),  # ends before the window
    ({"filingFrom": "2015-01-01", "filingTo": "2017-01-01"}, None, True),   # ends in its first year
    ({"filingFrom": "2021-06-30", "filingTo": "2021-12-31"}, "2021-06-30", True),   # starts that day
    ({"filingFrom": "2021-07-01", "filingTo": "2021-12-31"}, "2021-06-30", False),  # the next day
    ({"filingFrom": "2021-07-01", "filingTo": "2021-12-31"}, None, True),   # no snapshot: all
    ({}, "2021-06-30", True),                                               # undated: cannot tell
])
def test_an_archive_page_is_wanted_by_the_years_it_covers_to_the_day(entry, through, wanted):
    body = with_pages(submissions_payload(ACME_CIK, "Acme Corp", "ACME", "3571", ACME_FILINGS),
                      [{"name": "p.json", **entry}])
    assert (wanted_pages(body, min_filed_year=2017, filed_through=through) == ["p.json"]) is wanted
