import json
from datetime import date

from valor.fixtures import trim_companyfacts, trim_inline_document, trim_submissions, trim_tickers
from valor.sec.instance import scan_inline

from factories import (
    ACME_CIK,
    ACME_FILINGS,
    acme_html,
    acme_rows,
    facts_payload,
    submissions_payload,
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
    assert b"Risk Factors" not in kept and len(kept) < len(full) * 2  # narrative is gone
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
