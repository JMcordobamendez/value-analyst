"""Hand-built, SEC-shaped payloads for tests (synthetic companies, never real figures)."""

from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

from valor.http import seed_cache
from valor.sec.client import URL_FACTS, URL_SUBMISSIONS, URL_SUBMISSIONS_PAGE, URL_TICKERS


def facts_payload(cik: int, name: str, rows: list[dict[str, Any]]) -> bytes:
    """rows: dicts with taxonomy, concept, unit, start, end, val, accn, form, filed, fy, fp."""
    tree: dict[str, dict[str, dict[str, list]]] = defaultdict(lambda: defaultdict(
        lambda: defaultdict(list)))
    for r in rows:
        entry = {"end": r["end"], "val": r["val"], "accn": r["accn"], "fy": r["fy"],
                 "fp": r.get("fp", "FY"), "form": r.get("form", "10-K"), "filed": r["filed"]}
        if r.get("start"):
            entry["start"] = r["start"]
        tree[r.get("taxonomy", "us-gaap")][r["concept"]][r["unit"]].append(entry)
    facts = {t: {c: {"label": c, "units": dict(u)} for c, u in cs.items()}
             for t, cs in tree.items()}
    return json.dumps({"cik": cik, "entityName": name, "facts": facts}).encode()


def _columns(filings: list[dict[str, str]]) -> dict[str, list[str]]:
    return {k: [f[k] for f in filings] for k in
            ("accessionNumber", "filingDate", "reportDate", "form", "primaryDocument")}


def submissions_payload(cik: int, name: str, ticker: str, sic: str,
                        filings: list[dict[str, str]], archive_pages: tuple[str, ...] = (),
                        extra_tickers: tuple[str, ...] = ()) -> bytes:
    """``archive_pages`` are the names listed under ``filings.files`` (older filings);
    ``extra_tickers`` are the other tickers of the registrant (a second share class)."""
    return json.dumps({"cik": str(cik), "name": name, "tickers": [ticker, *extra_tickers],
                       "sic": sic,
                       "sicDescription": "synthetic",
                       "filings": {"recent": _columns(filings),
                                   "files": [{"name": n} for n in archive_pages]}}).encode()


def tickers_payload(entries: list[tuple[int, str, str]]) -> bytes:
    return json.dumps({str(i): {"cik_str": c, "ticker": t, "title": n}
                       for i, (c, t, n) in enumerate(entries)}).encode()


def seed_sec(cache_dir: Path, *, cik: int, name: str, ticker: str, sic: str,
             facts: bytes, filings: list[dict[str, str]], day: str = "2026-10-21",
             archive: dict[str, list[dict[str, str]] | None] | None = None,
             extra_tickers: tuple[str, ...] = ()) -> None:
    """``archive`` maps an archive page name to its filings, or to None when the page is listed
    but cannot be read (not in the cache)."""
    padded = f"{cik:010d}"
    archive = archive or {}
    seed_cache(cache_dir, URL_FACTS.format(cik=padded), facts, day)
    seed_cache(cache_dir, URL_SUBMISSIONS.format(cik=padded),
               submissions_payload(cik, name, ticker, sic, filings, tuple(archive), extra_tickers),
               day)
    for page, page_filings in archive.items():
        if page_filings is not None:
            seed_cache(cache_dir, URL_SUBMISSIONS_PAGE.format(name=page),
                       json.dumps(_columns(page_filings)).encode(), day)


def seed_tickers(cache_dir: Path, entries: list[tuple[int, str, str]], day: str = "2026-10-21"):
    seed_cache(cache_dir, URL_TICKERS, tickers_payload(entries), day)


# ---- a synthetic company: Acme Corp, fiscal year ending 30 September ----------------------

ACME_CIK = 999999
FY_END = {2019: "2019-09-30", 2020: "2020-09-30", 2021: "2021-09-30"}
FY_START = {2019: "2018-10-01", 2020: "2019-10-01", 2021: "2020-10-01"}
ACCN = {2019: "0000999999-19-000001", 2020: "0000999999-20-000001", 2021: "0000999999-21-000001"}
FILED = {2019: "2019-11-01", 2020: "2020-11-01", 2021: "2021-11-01"}
M = 1_000_000
# year -> (revenue, cost of sales, gross profit, assets, liabilities, equity, CFO, CFI, CFF, fx)
ACME = {
    2019: (100 * M, 60 * M, 40 * M, 500 * M, 300 * M, 200 * M, 30 * M, -10 * M, -15 * M, 0),
    2020: (110 * M, 66 * M, 44 * M, 520 * M, 310 * M, 210 * M, 33 * M, -11 * M, -16 * M, 0),
    2021: (120 * M, 72 * M, 48 * M, 560 * M, 330 * M, 230 * M, 36 * M, -12 * M, -17 * M, 1 * M),
}


def acme_rows(*, break_balance: bool = False, lease_conflict: bool = False
              ) -> list[dict[str, Any]]:
    """Every 10-K reports its own year and the earlier comparatives, all stamped with its fy."""
    rows: list[dict[str, Any]] = []
    for filing_year in (2019, 2020, 2021):
        for year in (y for y in (2019, 2020, 2021) if y <= filing_year):
            rev, cos, gp, assets, liab, eq, cfo, cfi, cff, fx = ACME[year]
            if break_balance and year == 2021 and filing_year == 2021:
                eq -= 25 * M  # the balance sheet no longer balances
            common = dict(accn=ACCN[filing_year], fy=filing_year, filed=FILED[filing_year])
            flows = {"Revenues": rev, "CostOfRevenue": cos, "GrossProfit": gp,
                     "NetCashProvidedByUsedInOperatingActivities": cfo,
                     "NetCashProvidedByUsedInInvestingActivities": cfi,
                     "NetCashProvidedByUsedInFinancingActivities": cff,
                     "PaymentsToAcquirePropertyPlantAndEquipment": 8 * M}
            for concept, val in flows.items():
                rows.append(dict(concept=concept, unit="USD", start=FY_START[year],
                                 end=FY_END[year], val=val, **common))
            instants = {"Assets": assets, "Liabilities": liab, "StockholdersEquity": eq,
                        "LiabilitiesAndStockholdersEquity": assets}
            for concept, val in instants.items():
                rows.append(dict(concept=concept, unit="USD", end=FY_END[year], val=val,
                                 **common))
    if lease_conflict:  # two synonyms of the same rank disagree in the last report
        for concept, val in (("CapitalLeaseObligationsCurrent", 10 * M),
                             ("FinanceLeaseLiabilityCurrent", 12 * M)):
            rows.append(dict(concept=concept, unit="USD", end=FY_END[2021], val=val,
                             accn=ACCN[2021], fy=2021, filed=FILED[2021]))
    return rows


def acme_interim_rows() -> list[dict[str, Any]]:
    """Two 10-Qs of fiscal 2022, filed after the FY2021 10-K: Q1, and Q3 (which tags the quarter
    AND the nine months, each against its prior-year period). Never real figures."""
    rows = []

    def add(concept, start, end, val, accn, filed, fp):
        rows.append(dict(concept=concept, unit="USD", end=end, val=val, accn=accn, fy=2022,
                         filed=filed, fp=fp, form="10-Q", **({"start": start} if start else {})))

    q1 = ("0000999999-22-000001", "2022-02-01", "Q1")
    add("Revenues", "2021-10-01", "2021-12-31", 31 * M, *q1)
    add("Revenues", "2020-10-01", "2020-12-31", 28 * M, *q1)
    add("Assets", None, "2021-12-31", 570 * M, *q1)
    add("Assets", None, "2021-09-30", 560 * M, *q1)  # the year-end balance, repeated: not interim
    q3 = ("0000999999-22-000003", "2022-08-01", "Q3")
    add("Revenues", "2022-04-01", "2022-06-30", 33 * M, *q3)
    add("Revenues", "2021-10-01", "2022-06-30", 94 * M, *q3)
    add("Revenues", "2021-04-01", "2021-06-30", 30 * M, *q3)
    add("Revenues", "2020-10-01", "2021-06-30", 85 * M, *q3)
    add("Assets", None, "2022-06-30", 600 * M, *q3)
    return rows


ACME_FILINGS = [
    {"accessionNumber": ACCN[y], "filingDate": FILED[y], "reportDate": FY_END[y], "form": "10-K",
     "primaryDocument": f"acme-{FY_END[y].replace('-', '')}.htm"} for y in (2019, 2020, 2021)]


def acme_document_url(year: int) -> str:
    return (f"https://www.sec.gov/Archives/edgar/data/{ACME_CIK}/"
            f"{ACCN[year].replace('-', '')}/acme-{FY_END[year].replace('-', '')}.htm")


def acme_html(year: int, *, inline: bool = True) -> bytes:
    """A tiny 10-K: one section heading and, in inline XBRL, one extension fact (FY2021 only)."""
    ext = ""
    if inline:  # every inline filing tags standard facts too; only FY2021 has an extension
        ext = '<ix:nonFraction name="us-gaap:Revenues" contextRef="FY" unitRef="usd">1</ix:nonFraction>'
    if inline and year == 2021:
        ext += ('<ix:nonFraction name="acme:SubscriptionRevenue" contextRef="FY" unitRef="usd" '
                'scale="6">33</ix:nonFraction>')
    resources = ""
    if inline:
        resources = (
            '<ix:header><ix:resources><xbrli:context id="FY"><xbrli:entity>'
            '<xbrli:identifier scheme="x">1</xbrli:identifier></xbrli:entity><xbrli:period>'
            f'<xbrli:startDate>{FY_START[year]}</xbrli:startDate><xbrli:endDate>{FY_END[year]}'
            '</xbrli:endDate></xbrli:period></xbrli:context><xbrli:unit id="usd"><xbrli:measure>'
            'iso4217:USD</xbrli:measure></xbrli:unit></ix:resources></ix:header>')
    return (
        '<?xml version="1.0" encoding="utf-8"?><html xmlns="http://www.w3.org/1999/xhtml" '
        'xmlns:ix="http://www.xbrl.org/2013/inlineXBRL" xmlns:xbrli="http://www.xbrl.org/2003/'
        'instance" xmlns:acme="http://acme.example/x"><body>' + resources +
        f"<h2>Item 1A. Risk Factors</h2><p>Fiscal {year}. {ext}</p></body></html>").encode()


def seed_acme(cache_dir: Path, *, break_balance: bool = False, inline: bool = True,
              sic: str = "3571", interim: bool = False, lease_conflict: bool = False,
              ticker: str = "ACME", extra_tickers: tuple[str, ...] = ()) -> None:
    seed_tickers(cache_dir, [(ACME_CIK, ticker, "Acme Corp"),
                             *((ACME_CIK, t, "Acme Corp") for t in extra_tickers),
                             (111, "OTHR", "Other Co")])
    seed_sec(cache_dir, cik=ACME_CIK, name="Acme Corp", ticker=ticker, sic=sic,
             facts=facts_payload(ACME_CIK, "Acme Corp",
                                 acme_rows(break_balance=break_balance,
                                           lease_conflict=lease_conflict)
                                 + (acme_interim_rows() if interim else [])),
             filings=ACME_FILINGS, extra_tickers=extra_tickers)
    for year in (2019, 2020, 2021):
        seed_cache(cache_dir, acme_document_url(year), acme_html(year, inline=inline),
                   "2026-10-21")
