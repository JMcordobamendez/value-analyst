"""Fetch pipeline for SEC companies: facts, filings, normalisation, checks, store."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from valor.chart import Chart, Mapping
from valor.documents import store_document
from valor.http import CachedFetcher, FetchError
from valor.integrity import NOT_CHECKED, PASS, check_integrity
from valor.model import Flag, Source, Status
from valor.normalise import extension_gaps, normalise
from valor.overrides import override_effects, overrides_for
from valor.periods import build_year_labels
from valor.sec.client import SecClient, document_url, is_financial_sic
from valor.sec.facts import RawFact
from valor.sec.instance import parse_inline_facts
from valor.store import Company, Store


class OutOfScope(Exception):
    """The company is outside phase 1 (financial company, IFRS filer before the ESEF plan)."""


class NoAnnualReports(Exception):
    """The registrant has no annual report with financial data yet (new listing, shell)."""


@dataclass
class FetchReport:
    company_id: str
    name: str
    currency: str
    fiscal_years: list[int]
    facts: int
    counts: dict[str, int]
    restated_years: list[int]
    inconsistent_years: list[int]
    not_checked: int
    extension_scan: dict[str, str]
    share_count_check: str  # ok | jump | not_available: a split after the last annual report?
    interim: dict[str, Any]  # quarterly figures kept apart from the 10 years (valor latest, Plan 2)
    overrides: list[dict[str, Any]]  # each active override and the figures it changed (or why none)
    dropped_other_currency: int
    fetched_on: str
    documents: int
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


def _passed(results: list) -> dict[str, list[int]]:
    """Identity -> the years where it actually held (not merely 'was not reported failing')."""
    passed: dict[str, list[int]] = {}
    for r in results:
        if r.outcome == PASS:
            passed.setdefault(r.identity, []).append(r.fiscal_year)
    return {k: sorted(v) for k, v in sorted(passed.items())}


def _interim_summary(interim) -> dict[str, Any]:
    """What was kept apart from the annual series: the latest interim balance/period, by months."""
    if not interim:
        return {"figures": 0, "note": "no interim report after the last annual report"}
    latest = max(f.period_end for f in interim)
    months = sorted({f.detail["months"] for f in interim
                     if f.period_end == latest and "months" in f.detail})
    return {"figures": len(interim), "latest_period_end": latest, "months_to_date": months,
            "fiscal_year": max(f.fiscal_year for f in interim)}


def fetch_sec(
    store: Store, client: SecClient, fetcher: CachedFetcher, docs_dir, chart: Chart,
    mapping: Mapping, cik: str, *, years: int = 12,
) -> FetchReport:
    sub = client.submissions(cik)
    if is_financial_sic(sub.sic):
        raise OutOfScope(
            f"{sub.name} is a financial company (SIC {sub.sic}, {sub.sic_description}): "
            "banks, insurers, asset managers and REITs are out of scope in phase 1")
    _, raw, fetched_on = client.companyfacts(cik)
    standards = Counter(f.concept.split(":", 1)[0] for f in raw
                        if f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if standards["us-gaap"] == 0:
        raise OutOfScope(f"{sub.name} reports under IFRS in its SEC filings; the IFRS mapping "
                         "arrives with the ESEF plan")

    labels = build_year_labels(raw)
    if not labels.own:
        raise NoAnnualReports(f"{sub.name} has no annual report (10-K, 20-F or 40-F) with "
                              "financial data yet; nothing to analyse")

    company_id = f"sec:{sub.cik}"
    store.upsert_company(Company(company_id, sub.name, ticker=(sub.tickers or (None,))[0],
                                 cik=sub.cik, sector_code=sub.sic, accounting_standard="us-gaap"))

    window_ends = sorted(labels.own, reverse=True)[:years]
    scan: dict[str, str] = {}
    documents = 0
    extensions: list[RawFact] = []
    for filing in sub.annual_filings():
        if filing.report_date not in window_ends:
            continue
        url = document_url(sub.cik, filing)
        try:
            store_document(store, fetcher, docs_dir, company_id=company_id, kind="sec_filing",
                           url=url, accession=filing.accession, filed=filing.filed.isoformat())
            documents += 1
            html = fetcher.get(url, max_age_days=None).body
        except FetchError as exc:  # said in the report; no silent fallback
            scan[filing.accession] = f"source_unavailable:{exc}"
            continue
        found, inline = parse_inline_facts(html, accession=filing.accession, form=filing.form,
                                           filed=filing.filed)
        scan[filing.accession] = "ok" if inline else "no_inline_xbrl"
        extensions.extend(found)
    raw_all = raw + extensions

    overrides = overrides_for(store, company_id, include_removed=True)
    result = normalise(company_id, raw_all, chart, mapping, overrides=overrides, years=years,
                       source=Source.SEC_XBRL)
    facts, identity_results = check_integrity(result.facts, chart, mapping)
    gaps = extension_gaps(raw_all, overrides)

    fiscal_years = sorted({f.fiscal_year for f in facts})
    counts = Counter(str(f.status) for f in facts)
    restated = sorted({f.fiscal_year for f in facts if Flag.RESTATED in f.flags})
    inconsistent = sorted({f.fiscal_year for f in facts
                           if f.status == Status.OFFICIAL_INCONSISTENT})
    notes = []
    if result.dropped_other_currency:
        notes.append(f"{result.dropped_other_currency} facts in a currency other than "
                     f"{result.currency} were left out")
    notes.extend(sub.unavailable)  # archive pages of older filings that could not be read
    if result.cover_check == "jump":
        j = result.cover_jump
        assert j is not None
        notes.append(
            f"the share count on the cover of {j.latest.accession} ({j.latest.filed}) is "
            f"{j.ratio:.2f} times that of the last annual report: per-share lines are missing "
            "(split_adjustment_unknown) because a split after that report cannot be told apart "
            "from other changes")
    elif result.cover_check == "not_available":
        notes.append("no cover-page share count: a split after the last annual report cannot be "
                     "ruled out for the per-share lines")
    if any(v == "no_inline_xbrl" for v in scan.values()):
        notes.append("some filings have no inline XBRL: company-extension lines could not be "
                     "scanned for those years")

    effects = override_effects(overrides, [*facts, *result.interim])
    applied = [{"id": o.id, "key": o.key, "line_item": o.line_item, **effects[o.id]}
               for o in overrides if o.active]
    for row in applied:
        if row["effect"] != "applied":
            notes.append(f"override {row['id']} ({row['key']} -> {row['line_item']}) changed no "
                         f"figure: {row['why']}")

    summary = _interim_summary(result.interim)
    store.upsert_company(Company(
        company_id, sub.name, ticker=(sub.tickers or (None,))[0], cik=sub.cik,
        sector_code=sub.sic, accounting_standard="us-gaap", currency=result.currency,
        fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "tickers": list(sub.tickers),
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "share_count_check": result.cover_check, "interim": summary,
            "integrity": [r.as_dict() for r in identity_results if r.outcome != "pass"],
            "integrity_passed": _passed(identity_results),
            "submissions_fetched_on": sub.fetched_on.isoformat(),
        }))
    store.replace_facts(company_id, Source.SEC_XBRL, [*facts, *result.interim])
    store.replace_gaps(company_id, gaps)
    return FetchReport(
        company_id=company_id, name=sub.name, currency=result.currency, fiscal_years=fiscal_years,
        facts=len(facts), counts=dict(counts), restated_years=restated,
        inconsistent_years=inconsistent,
        not_checked=sum(r.outcome == NOT_CHECKED for r in identity_results),
        extension_scan=scan, share_count_check=result.cover_check, interim=summary,
        overrides=applied,
        dropped_other_currency=result.dropped_other_currency,
        fetched_on=fetched_on.isoformat(), documents=documents, notes=notes,
    )
