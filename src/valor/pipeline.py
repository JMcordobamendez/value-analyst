"""Fetch pipeline for SEC companies: facts, filings, normalisation, checks, store."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from typing import Any

from valor.adjustments import possible_adjustments
from valor.basis import basis_coverage, detect_basis_events
from valor.chart import Chart, Mapping
from valor.cover import cover_count, last_annual_report, xbrl_lag
from valor.debtsigns import mark_debt_signs
from valor.derive import derive
from valor.documents import DocumentTooDeep, DocumentTooLarge, store_document
from valor.esef.scope import insurance_tags
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.integrity import NOT_CHECKED, PASS, SKIPPED, check_integrity
from valor.interim import InterimFault
from valor.model import Flag, Source, Status
from valor.normalise import NormaliseError, extension_gaps, normalise
from valor.overrides import active_concepts, override_effects, overrides_for
from valor.periods import YearLabels, build_year_labels
from valor.redact import redact
from valor.sec.client import ANNUAL_FORMS, SecClient, Submissions, document_url, is_financial_sic
from valor.sec.facts import RawFact
from valor.sec.instance import UnreadFact, UnscannableDocument, scan_inline
from valor.store import Company, Store


class OutOfScope(Exception):
    """The company is outside phase 1 (a financial company, a filer of neither US GAAP nor IFRS)."""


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


def _unread_row(u: UnreadFact, accession: str) -> dict[str, str]:
    return {"concept": u.concept, "reason": u.reason, "document": accession}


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
    mapping: Mapping, cik: str, *, years: int = 12, ifrs_mapping: Mapping | None = None,
) -> FetchReport:
    """``mapping`` is the US GAAP table; ``ifrs_mapping`` the IFRS one, for a registrant that reports
    under IFRS (a 20-F, Plan 5). Without it such a registrant is out of scope, as before Plan 5."""
    sub = client.submissions(cik)
    if is_financial_sic(sub.sic):
        raise OutOfScope(
            f"{sub.name} is a financial company (SIC {sub.sic}, {sub.sic_description}): "
            "banks, insurers, asset managers and REITs are out of scope in phase 1")
    _, raw, fetched_on = client.companyfacts(cik)
    standards = Counter(f.concept.split(":", 1)[0] for f in raw
                        if f.concept.startswith(("us-gaap:", "ifrs-full:")))
    standard = "us-gaap"
    if standards["us-gaap"] == 0:
        if standards["ifrs-full"] == 0 or ifrs_mapping is None:
            raise OutOfScope(f"{sub.name} reports neither under US GAAP nor under IFRS that this engine "
                             "maps (IFRS needs the IFRS mapping)" if standards["ifrs-full"] == 0 else
                             f"{sub.name} reports under IFRS in its SEC filings and no IFRS mapping was "
                             "given")
        standard, mapping = "ifrs-full", ifrs_mapping

    labels = build_year_labels(raw)
    if not labels.own:
        raise NoAnnualReports(f"{sub.name} has no annual report (10-K, 20-F or 40-F) with "
                              "financial data yet; nothing to analyse")

    company_id = f"sec:{sub.cik}"
    docs_dir = Path(docs_dir)
    created: list[Path] = []  # what this run newly made under docs_dir, in creation order
    try:
        # One transaction for every write: a fetch that fails leaves the store exactly as it was
        # (the old company, figures, gaps and documents, or nothing at all for a new company).
        with store.atomic():
            store.upsert_company(Company(
                company_id, sub.name, ticker=(sub.tickers or (None,))[0], cik=sub.cik,
                sector_code=sub.sic, accounting_standard=standard))
            return _store_run(store, fetcher, docs_dir, chart, mapping, sub, raw, labels,
                              fetched_on, company_id, years, created, standard)
    except BaseException:
        if not store.committed:  # a fetch that committed keeps its files, whatever comes after
            _remove_created(created)
        raise


def gate_unchecked_note(entries: list[dict[str, Any]]) -> str:
    """The figures whose minorities gate could not be looked up. An interim figure names its
    period (start..end and months): a quarter and the year to date end on the same day."""
    def one(g: dict[str, Any]) -> str:
        if not g.get("interim"):
            return f"{g['line_item']} {g['fiscal_year']}"
        months = f", {g['months']} months" if g.get("months") else ""
        return f"{g['line_item']} {g.get('period_start')}..{g['period_end']} (interim{months})"
    return ", ".join(one(g) for g in entries)


def _said(exc: Exception, fetcher: CachedFetcher) -> str:
    """An error's text as it may be stored and printed: no contact address in it."""
    return redact(str(exc), [fetcher.user_agent])


def _remove_created(created: list[Path]) -> None:
    """Undo the files and folders this run made, newest first (never anything it did not make)."""
    for path in reversed(created):
        try:
            path.rmdir() if path.is_dir() else path.unlink()
        except OSError:  # not empty (someone else put something in it) or already gone: leave it
            pass


def _store_run(
    store: Store, fetcher: CachedFetcher, docs_dir, chart: Chart, mapping: Mapping,
    sub: Submissions, raw: list[RawFact], labels: YearLabels, fetched_on: date, company_id: str,
    years: int, created: list[Path], standard: str = "us-gaap",
) -> FetchReport:
    window_ends = sorted(labels.own, reverse=True)[:years]
    scan: dict[str, str] = {}
    documents = 0
    extensions: list[RawFact] = []
    unread: list[dict[str, str]] = []
    refusal: str | None = None
    matched: set[date] = set()
    for filing in sub.annual_filings():
        if filing.report_date not in window_ends:
            continue
        assert filing.report_date is not None
        matched.add(filing.report_date)
        if refusal is not None:  # the source said stop: no further request, and it is said
            scan[filing.accession] = (f"source_unavailable:not requested after the source "
                                      f"refused an earlier document ({refusal})")
            continue
        url = document_url(sub.cik, filing)
        try:
            store_document(store, fetcher, docs_dir, company_id=company_id, kind="sec_filing",
                           url=url, accession=filing.accession, filed=filing.filed.isoformat(),
                           created=created)
            documents += 1
            html = fetcher.get(url, max_age_days=None).body
            scanned = scan_inline(html, accession=filing.accession, form=filing.form,
                                  filed=filing.filed)
        except SourceRefused as exc:
            refusal = _said(exc, fetcher)
            scan[filing.accession] = f"source_unavailable:{refusal}"
            continue
        except FetchError as exc:  # said in the report; no silent fallback
            scan[filing.accession] = f"source_unavailable:{_said(exc, fetcher)}"
            continue
        except UnscannableDocument as exc:  # inline XBRL we cannot read completely
            scan[filing.accession] = f"unscannable:{exc.reason}"
            continue
        except DocumentTooDeep as exc:  # before its parent: both are ValueErrors
            scan[filing.accession] = f"unscannable:too_deep:{_said(exc, fetcher)}"
            continue
        except DocumentTooLarge as exc:
            scan[filing.accession] = f"unscannable:too_large:{_said(exc, fetcher)}"
            continue
        except ValueError as exc:  # whatever else html_to_text refuses: never a guess
            scan[filing.accession] = f"unscannable:{type(exc).__name__}:{_said(exc, fetcher)}"
            continue
        scan[filing.accession] = "ok" if scanned.has_inline else "no_inline_xbrl"
        extensions.extend(scanned.facts)
        unread.extend(_unread_row(u, filing.accession) for u in scanned.unread)
    for end in sorted(set(window_ends) - matched):  # a year of the window with no document to read
        scan[f"period-end-{end.isoformat()}"] = (
            f"source_unavailable:no annual filing in the submissions lists the period ending "
            f"{end.isoformat()} (no reportDate, or its archive page is unreadable)")
    raw_all = raw + extensions

    overrides = overrides_for(store, company_id, include_removed=True)
    try:
        result = normalise(company_id, raw_all, chart, mapping, overrides=overrides, years=years,
                           source=Source.SEC_XBRL)
    except InterimFault as exc:  # interim.py cannot import NormaliseError (import cycle)
        raise NormaliseError(f"an invariant of the interim figures broke ({exc}): a fault of "
                             "the program, not of the data") from exc
    except ValueError as exc:  # e.g. a year out of range: the input, not the program
        raise NormaliseError(f"these facts cannot be normalised ({exc})") from exc
    facts, identity_results = check_integrity(result.facts, chart, mapping, raw_all,
                                              active_concepts(overrides))
    # after the checks: a derived total never counts as passing one
    interim_facts = derive(result.interim, elsewhere=facts)
    facts = derive(facts, elsewhere=result.interim)
    # last: what the read lines hold (a derived short-term debt too) is what a sign is compared with
    facts = mark_debt_signs(facts, raw_all, result.currency, overrides)
    interim_facts = mark_debt_signs(interim_facts, raw_all, result.currency, overrides, interim=True)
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
    if result.currency_tie:
        notes.append(f"the reporting currency was a tie between {', '.join(result.currency_tie)}: "
                     f"{result.currency} (the alphabetically first) was used")
    for label, ends in sorted(result.label_collisions.items()):
        notes.append(f"fiscal-year label {label} is shared by the period ends "
                     f"{', '.join(e.isoformat() for e in ends)}: the latest stands in for it and "
                     "the others are not shown as years of their own")
    gate_unchecked = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year,
                       "gates": list(f.detail["gate_unchecked"])}
                      for f in facts if f.detail.get("gate_unchecked")]
    gate_unchecked += [{"line_item": f.line_item, "fiscal_year": f.fiscal_year,
                        "period_start": f.period_start, "period_end": f.period_end,
                        "months": f.detail.get("months"), "interim": True,
                        "gates": list(f.detail["gate_unchecked"])}
                       for f in result.interim if f.detail.get("gate_unchecked")]
    if gate_unchecked:
        notes.append("minorities gate not checked (no balance sheet at that date to look in; the "
                     "figure is kept, but it may be the parent's share): "
                     + gate_unchecked_note(gate_unchecked))
    if refusal is not None:
        skipped = sum(v.startswith("source_unavailable:not requested") for v in scan.values())
        notes.append(f"the source refused a document request ({refusal}); {skipped} further "
                     "documents were not requested")
    unfetched = sorted(a for a, v in scan.items()
                       if v.startswith("source_unavailable:") and "not requested" not in v)
    if unfetched:
        notes.append(f"{len(unfetched)} filings could not be fetched or matched to a period: "
                     f"company-extension lines were not scanned for those years "
                     f"({', '.join(unfetched)})")
    unscannable = sorted(a for a, v in scan.items() if v.startswith("unscannable:"))
    if unscannable:
        notes.append(f"{len(unscannable)} filings could not be scanned for company-extension "
                     f"lines ({'; '.join(f'{a}: {scan[a]}' for a in unscannable)})")
    for u in unread[:10]:
        notes.append(f"inline fact {u['concept']} in {u['document']} could not be read: "
                     f"{u['reason']}")
    if len(unread) > 10:
        notes.append(f"and {len(unread) - 10} more inline facts could not be read (see gaps)")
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
        sector_code=sub.sic, accounting_standard=standard, currency=result.currency,
        fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "tickers": list(sub.tickers),
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "share_count_check": result.cover_check, "interim": summary,
            "integrity": [r.as_dict() for r in identity_results
                          if r.outcome not in (PASS, SKIPPED)],
            "integrity_passed": _passed(identity_results),
            "submissions_fetched_on": sub.fetched_on.isoformat(),
            "unread_inline": unread, "gate_unchecked": gate_unchecked,
            "label_collisions": {str(k): [e.isoformat() for e in v]
                                 for k, v in sorted(result.label_collisions.items())},
            "currency_tie": list(result.currency_tie),
            "cover_count": cover_count(raw_all), "last_annual": last_annual_report(raw_all),
            "basis_events": detect_basis_events(raw_all, result.labels, facts, standard),
            "possible_adjustments": possible_adjustments(raw_all, chart, mapping, result.labels),
            "basis_coverage": basis_coverage(facts, standard), "xbrl_lag": xbrl_lag(sub.filings, raw),
            # IFRS alone, for the changes of standard (``breaks``): which report each filing is, an amendment
            # as the report it amends, and the insurance liabilities, kept when there are none
            **({"filings": {f.accession: f.report_date.isoformat() for f in sub.filings
                            if f.report_date is not None and f.form.removesuffix("/A") in ANNUAL_FORMS},
                "insurance_tags": insurance_tags(raw_all)} if standard == "ifrs-full" else {}),
        }))
    store.replace_facts(company_id, Source.SEC_XBRL, [*facts, *interim_facts])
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
