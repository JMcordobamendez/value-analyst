"""Command line: JSON on stdout (``--table`` for a human table), errors as JSON with an exit code.

Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
import traceback
from collections.abc import Callable, Mapping, Sequence
from contextvars import ContextVar
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from types import SimpleNamespace
from typing import Any
from urllib.parse import unquote, urlsplit

import valor.fx as fx
import valor.quote as market
from valor import __version__, bank, discontinued, docmarks, kinds, parts, realestate
from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
from valor.auditcollect import audit_collect
from valor.auditcopy import AuditCopyError, audit_copy
from valor.auditreturn import append_return, audit_return
from valor.breaks import INSURANCE_RECORD, PERIMETER, conditions, cut_by_kind, published_years
from valor.calc import ASSUMED_ZERO, Grid
from valor.chart import Chart, ChartError, load_chart, load_ifrs, load_us_gaap
from valor.chart import Mapping as ChartMapping
from valor.citations import SourceProblem, load_text, sources_of
from valor.compare import Entry, compare
from valor.config import Config, ConfigError, db_path_of, load_config, require_user_agent
from valor.delivery import FORMAT as DELIVERY_FORMAT
from valor.delivery import check_delivery
from valor.documents import fold_spaces
from valor.esef.client import NOT_INDEXED, ClientError, EsefClient
from valor.esef.client import USER_AGENT as ESEF_USER_AGENT
from valor.esef.pipeline import NotIndexed, fetch_esef
from valor.evidence import VerbatimError, read_manifest
from valor.ffochecks import entry_warnings
from valor.gleif import GleifClient, GleifError
from valor.http import CachedFetcher, FetchError, SourceRefused, guarding
from valor.identifiers import is_isin, is_lei
from valor.imagemeasure import add_image_measure, tagged_in
from valor.imagereturn import save_return
from valor.imagetable import ImageError, page_pictures, scratch
from valor.interrogation import (
    RecordError,
    audited_path,
    check_record,
    interrogation_tables,
    load_record,
    printed_order,
    record_path,
    with_interrogation,
)
from valor.judgebrief import judge_brief
from valor.latest import latest
from valor.marks import NO_VALUE, legend, legend_entries, mark
from valor.metrics import equity
from valor.metrics import parts as parts_metrics
from valor.metrics.blocks import (
    GENERAL_MEASURES,
    client_funds_lines,
    ev_cash_lines,
    ev_cash_val,
    has_client_funds_in,
    other_debt_concepts,
    short_unread_concepts,
    unread_concepts,
)
from valor.metrics.graham import MIN_REVENUE_EUR, graham
from valor.metrics.insurer import acceptance as insurer_acceptance
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, RESTATED_BASIS, Fact, Flag, Source
from valor.normalise import NormaliseError
from valor.notecheck import CHECK_FORMAT, check_note, note_hash
from valor.notes import RenderError, render_note
from valor.overrides import (
    Override,
    OverrideError,
    add_override,
    override_effects,
    overrides_for,
    remove_override,
)
from valor.owncash import OwnCashError, add_own_cash, own_cash_for, remove_own_cash, with_own_cash
from valor.pdf import fetch as pdf_fetch
from valor.pdf import importer as pdf_importer
from valor.pdf import merge as pdf_merge
from valor.pdf import register as pdf_register
from valor.pdf import text as pdf_text
from valor.pdf.candidates import CandidateError
from valor.pdf.candidates import load as load_candidates
from valor.pdf.text import TextError
from valor.pdfcheck import PdfCheckError, check_pdf
from valor.pdfmap import is_valor_pdf, read_page_map
from valor.pdfpages import PAGE_DPI, PagesError, render_pages
from valor.pdfreport import PdfError, render_pdf
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.precedence import merge, relabel_events
from valor.printed import (
    PrintedMeasure,
    PrintedMeasureError,
    add_printed_measure,
    catalogue,
    cross_checks,
    group_of,
    printed_measures_for,
    qualifier_defs,
    remove_printed_measure,
    with_printed,
)
from valor.printrefs import name_problem, same_name
from valor.readings import (
    ReadingError,
    add_reading,
    readings_for,
    remove_reading,
    that_count,
    with_readings,
)
from valor.readings import by_event as readings_by_event
from valor.realestate import Kind, KindError, kind_in
from valor.reasons import kind_candidate_sentence, kind_pending_sentence
from valor.redact import redact
from valor.references import build_references
from valor.report import (
    bank_accounts,
    identity_tables,
    in_spanish,
    label_es,
    report_tables,
    restrict_years,
    with_sources,
    without_sales_lines,
    without_tagged_debt,
    without_tagged_identity,
)
from valor.runfile import (
    RUN_FORMAT,
    RunFileError,
    build_run,
    check_path,
    document_entries,
    document_id,
    load_run,
    read_json_file,
    restated_figures,
    sha256_file,
    snapshots_of,
    source_names_of,
    web_address,
    write_bytes,
    write_json,
    write_text,
)
from valor.sec.client import (
    CompanyMatch,
    SecClient,
    UnsupportedQuery,
    is_financial_sic,
    refuse_isin_shape,
)
from valor.select import LOWER_RANK
from valor.sharecount import (
    DILUTED_BASIS,
    ShareCountError,
    active_share_count,
    add_share_count,
    latest_year,
    remove_share_count,
    share_counts_for,
    with_share_count,
)
from valor.snapshots import (
    TIERS,
    WEB_USER_AGENT,
    SnapshotError,
    check_url,
    entries_of,
    extract,
    locked,
    parse_published,
    refuse_excluded,
    register,
    store,
)
from valor.store import (
    FIRST_SCHEMA_WITH_KINDS,
    AmbiguousCompany,
    Company,
    OlderStore,
    QuoteRow,
    Store,
    StoreError,
)
from valor.template import TemplateVersionError, template_version
from valor.tickers import ticker_key

EXIT_OK, EXIT_ERROR, EXIT_AMBIGUOUS, EXIT_OUT_OF_SCOPE = 0, 1, 2, 3
MAX_YEARS = 100


# The ``error`` field of the JSON line is one vocabulary: snake_case codes, never a class name (a
# renamed class must not break the contract of the skill that reads it). First match wins.
ERROR_CODES: dict[type[BaseException], str] = {
    ConfigError: "config", OverrideError: "override", UnsupportedQuery: "unsupported_query",
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    RunFileError: "run_file",
    sqlite3.Error: "database", OSError: "io",
}
INTERNAL = "internal"
# The codes of ``pdf-fetch``, ``pdf-locate`` and ``pdf-rasterise``. A ``PdfFetchError`` and a ``TextError``
# carry their own code, which ``error_code`` returns (so they are not in ``ERROR_CODES``, one code a class);
# this is the whole list the skill contract names, plus ``page_out_of_range`` of a page outside a PDF.
PDF_ERROR_CODES = ("pdf_refused", "pdf_too_large", "pdf_not_a_pdf", "pdf_offline", "pdf_unreadable",
                   "pages_not_empty")
# The codes of ``pdf-import`` and ``pdf-recheck`` besides those: the candidates file (``CandidateError``), the
# file it names and the company it is of (``PdfImportError``), and a page outside the PDF (``TextError``).
PDF_IMPORT_ERROR_CODES = ("candidates_format", "candidates_shape", "candidates_duplicate_id",
                          "candidates_derived", "candidates_months", "candidates_year", "pdf_hash_differs",
                          "esef_not_fetched", "pdf_country_not_supported", "report_of_another_company",
                          "pdf_unreadable", "pdf_of_parent_accounts",
                          "page_out_of_range", "not_fetched", "ambiguous", "financial_company_not_by_pdf")


def error_code(exc: BaseException) -> str:
    if isinstance(exc, (pdf_text.TextError, pdf_fetch.PdfFetchError)):
        return exc.code
    return next((code for cls, code in ERROR_CODES.items() if isinstance(exc, cls)), INTERNAL)


class CliError(Exception):
    def __init__(self, code: str, message: str, exit_code: int = EXIT_ERROR, **extra: Any):
        super().__init__(message)
        self.code, self.exit_code, self.extra = code, exit_code, extra


@dataclass
class Context:
    config: Config
    store: Store
    fetcher: CachedFetcher
    client: SecClient
    chart: Chart
    mapping: ChartMapping  # US GAAP
    ifrs: ChartMapping | None = None  # IFRS (Plan 5): ESEF reports and SEC 20-F filers
    sec_contact: bool = True  # False: the SEC fetcher reads only its cache (an ESEF-only fetch)

    def mapping_for(self, company: Company) -> ChartMapping:
        """The mapping a company's figures were stored with, by its accounting standard."""
        if company.accounting_standard == "ifrs-full":
            if self.ifrs is None:
                raise CliError("chart", "no IFRS mapping loaded")
            return self.ifrs
        return self.mapping


def build_context(config: Config, *, sec: bool = True, read_only: bool = False) -> Context:
    """``sec=False`` (``fetch``): the SEC contact is asked for only when the SEC is (``_sec_ready``),
    so an ESEF company without a 20-F is fetched without it."""
    chart, mapping = load_us_gaap()
    if config.offline or sec:
        ua = config.sec_user_agent if config.offline else require_user_agent(config)
        fetcher = CachedFetcher(config.cache_dir, user_agent=ua, offline=config.offline)
    else:
        fetcher = CachedFetcher(config.cache_dir, user_agent=config.sec_user_agent, offline=True)
    store = Store(config.db_path, read_only=read_only)
    return Context(config, store, fetcher, SecClient(fetcher), chart, mapping, load_ifrs(chart)[1],
                   sec_contact=config.offline or sec)


def _sec_ready(ctx: Context) -> None:
    """Before the SEC is asked: its fetcher with the contact the SEC requires."""
    if not ctx.sec_contact:
        ctx.fetcher = CachedFetcher(ctx.config.cache_dir, user_agent=require_user_agent(ctx.config),
                                    offline=ctx.config.offline)
        ctx.client, ctx.sec_contact = SecClient(ctx.fetcher), True


def _json_default(value: object) -> Any:
    if isinstance(value, Decimal):
        return format(value, "f")
    raise TypeError(f"not serialisable: {type(value)}")


# When set, _emit appends its JSON here instead of printing it: the read-only library (``run_read_only``)
# answers with what the command would have printed, in the thread that ran it.
_EMITTED: ContextVar[list[str] | None] = ContextVar("valor_emitted", default=None)


def _emit(payload: object) -> None:
    text = json.dumps(payload, indent=2, ensure_ascii=False, default=_json_default)
    sink = _EMITTED.get()
    if sink is None:
        print(text)
    else:
        sink.append(text)


# ---- helpers ---------------------------------------------------------------------------------


def _only(payload: dict[str, Any], wanted: str | None) -> dict[str, Any]:
    """The parts of an answer that ``--only a,b.c`` asks for, each where it is in the whole; all of it
    without the option."""
    if wanted is None:
        return payload
    out: dict[str, Any] = {}
    for path in wanted.split(","):
        keys = path.strip().split(".")
        source, target = payload, out
        for depth, key in enumerate(keys):
            if not isinstance(source, dict) or key not in source:
                there = ", ".join(source) if isinstance(source, dict) else "nothing below it"
                raise CliError("usage", f"--only: no {'.'.join(keys[:depth + 1])!r} in this answer; there "
                                        f"is: {there}")
            if depth == len(keys) - 1:
                target[key] = source[key]
            else:
                source, target = source[key], target.setdefault(key, {})
    return out


def _open_fetcher(ctx: Context) -> CachedFetcher:
    """filings.xbrl.org and GLEIF are asked with their own User-Agent, never the SEC's contact."""
    return CachedFetcher(ctx.config.cache_dir, user_agent=ESEF_USER_AGENT, offline=ctx.config.offline,
                         min_interval=0.5)


def _source_of(company: Company) -> Source:
    return Source((company.detail or {}).get("source", Source.SEC_XBRL.value))


def _own_facts(ctx: Context, company: Company, *, interim: bool = False) -> list[Fact]:
    """The figures of the company's own source, as its fetch stored them. A company only in PDF has
    its short period years left out here: a transition year is never one of the ten years."""
    facts = ctx.store.facts(company.company_id, source=_source_of(company), interim=interim)
    if _source_of(company) == Source.PDF and not interim:
        return pdf_merge.without_short_periods(facts)[0]
    return facts


def _linked(ctx: Context, company: Company) -> Company | None:
    """The company of the cross-check source (a 20-F for an ESEF filer), when one is linked."""
    link = (company.detail or {}).get("sources")
    if not link:
        return None
    other = ctx.store.company(link["cross_check"]["company_id"])
    if other is None:
        raise CliError("not_fetched", f"the cross-check {link['cross_check']['company_id']} of "
                                      f"{company.name} is not stored: fetch the company again")
    return other


def _merged(company: Company, own: list[Fact], theirs: list[Fact], primary: str
            ) -> tuple[list[Fact], dict[str, Any]]:
    """``precedence.merge`` of an ESEF company's figures (``own``) and its 20-F's (``theirs``). The
    ESEF primary's own years are those of its reports: a year it has only as a comparative is not."""
    if primary != _source_of(company).value:
        return merge(theirs, own)
    reports = ((company.detail or {}).get("esef") or {}).get("reports")
    return merge(own, theirs, None if reports is None else [int(y) for y in reports if y.isdigit()])


def _pdf_own_years(company: Company) -> list[int] | None:
    """The years the primary's own reports present (``merge_pdf``): those of an ESEF primary's reports, and
    for any other (the SEC) every year it has a figure for."""
    link = (company.detail or {}).get("sources")
    primary = link["primary"] if link else _source_of(company).value
    reports = ((company.detail or {}).get("esef") or {}).get("reports")
    if primary != _source_of(company).value or reports is None:
        return None
    return [int(y) for y in reports if y.isdigit()]


def _facts_and_pdf(ctx: Context, company: Company) -> tuple[list[Fact], dict[str, Any] | None]:
    """The annual figures the analysis reads and what the PDF added to them: the company's own, or, for a
    company in two sources, the primary source's years cross-checked against the other's
    (``precedence.merge``); then the PDF years and ``note_only`` gaps (``pdf.merge``). A company only in
    PDF reads its PDF figures as they are."""
    own = _own_facts(ctx, company)
    if _source_of(company) == Source.PDF:
        return _unread(ctx, company, own), {"short_periods": pdf_merge.without_short_periods(
            ctx.store.facts(company.company_id, source=Source.PDF))[1], "left_out": []}
    other = _linked(ctx, company)
    primary = own if other is None else _merged(
        company, own, _own_facts(ctx, other), company.detail["sources"]["primary"])[0]
    stored = ctx.store.facts(company.company_id, source=Source.PDF)
    if not stored:
        return primary, None
    facts, summary = pdf_merge.merge_pdf(primary, stored, _pdf_own_years(company),
                                         pdf_merge.facts_currency(primary))
    return _unread(ctx, company, facts), summary


def _unread(ctx: Context, company: Company, facts: list[Fact]) -> list[Fact]:
    """The facts with a gap for each line a PDF year did not give where the year's statement printed a
    row no label read (``pdf_merge.with_unread_gaps``): an absent line there is not a zero."""
    interim = [r.report_id for r in ctx.store.pdf_reports(company.company_id) if r.kind == "interim"]
    unmapped = pdf_merge.unmapped_periods(ctx.store.pdf_quarantine(company.company_id), interim)
    return pdf_merge.with_unread_gaps(facts, unmapped, ctx.chart) if unmapped else facts


def _facts(ctx: Context, company: Company, *, interim: bool = False) -> list[Fact]:
    """The figures the analysis reads: the company's own, or, for a company in two sources, the
    primary source's years cross-checked against the other's (``precedence.merge``), with the years
    and gaps the company's PDF reports add. The interim ones are the company's own and its PDF ones."""
    if interim:
        own = _own_facts(ctx, company, interim=True)
        facts = own if _source_of(company) == Source.PDF else pdf_merge.with_interims(
            own, ctx.store.facts(company.company_id, source=Source.PDF, interim=True))
        return _unread_interim(ctx, company, facts)
    return _facts_and_pdf(ctx, company)[0]


def _unread_interim(ctx: Context, company: Company, facts: list[Fact]) -> list[Fact]:
    """The interim facts with the gaps of ``_unread`` for the interim periods: a line an interim report's
    statement may hold under a row no label read is not a zero (final review, finding 4)."""
    reports = [r for r in ctx.store.pdf_reports(company.company_id) if r.kind == "interim"]
    if not reports:
        return facts
    unmapped = pdf_merge.unmapped_interim_periods(ctx.store.pdf_quarantine(company.company_id), reports)
    return pdf_merge.with_unread_interim_gaps(facts, unmapped, ctx.chart) if unmapped else facts


def _identity(ctx: Context, company: Company, years: Sequence[int]) -> dict[str, Any]:
    """Who the company is and where the figures of ``years`` come from: the Ficha's table."""
    by_source: dict[str, set[int]] = {}
    facts = _facts(ctx, company)
    for f in facts:
        if f.reason != NO_FILING_FOR_YEAR and f.fiscal_year in years:
            by_source.setdefault(str(f.source), set()).add(f.fiscal_year)
    link, own = (company.detail or {}).get("sources"), _source_of(company).value
    check, ids = None, {"lei": company.lei, "isin": company.isin, "cik": company.cik}
    if link:
        other = _linked(ctx, company)
        assert other is not None
        # the ESEF filer's CIK is that of its linked 20-F; only the CIK crosses, never an LEI or an
        # ISIN, which on the twin could belong to another security
        ids["cik"] = ids["cik"] or other.cik
        mine, theirs = _own_facts(ctx, company), _own_facts(ctx, other)
        summary = _merged(company, mine, theirs, link["primary"])[1]
        if link["primary"] == own:
            check = {**link["cross_check"], "summary": summary}
        else:
            check = {"source": own, "company_id": company.company_id, "summary": summary}
    found = {"standard": company.accounting_standard or "us-gaap", **ids,
             "source": link["primary"] if link else own,
             "cross_check": check, "years": {s: sorted(y) for s, y in by_source.items()},
             "currency": company.currency, "sector_code": company.sector_code,
             "fetched_on": company.fetched_on,
             "discontinued": {y: a for y, a in discontinued.years(facts).items() if y in years}}
    if changes := _concept_changes(facts, years):
        found["concept_changes"] = changes
    if years:
        latest = max(years)
        grid = Grid(facts, (company.detail or {}).get("basis_events", ()))
        funds = [[line, grid.v(line, latest).value] for line in client_funds_lines()]
        funded = has_client_funds_in(grid, latest)
        if funded:
            found["client_funds"] = {"year": latest, "lines": funds}
        found["ev_cash"] = {"year": latest, "lines": [_ev_cash_entry(grid, line, latest)
                                                      for line in ev_cash_lines()]}
        if funded and (entry := ((company.detail or {}).get("own_cash") or {}).get(str(latest))):
            found["own_cash"] = {"year": latest, "id": entry["id"], "amount": entry["amount"],
                                 "pdf_page": entry["pdf_page"]}
    if also := _also_reported(ctx, facts, years):
        found["also_reported"] = also
    esef_carve_out = sorted({f.fiscal_year for f in facts if Flag.CARVE_OUT in f.flags
                             and f.source == Source.ESEF_XBRL and f.value is not None
                             and f.fiscal_year in years})
    if esef_carve_out:  # the PDF years' own are in ``pdf``
        found["esef_carve_out"] = esef_carve_out
    if (pdf := _pdf_ficha(ctx, company, facts, years)) is not None:
        found["pdf"] = pdf
    return found


def _ev_cash_entry(grid: Grid, line: str, year: int) -> list[Any]:
    """[line, amount, how] of one term of the cash the EV subtracts, from the figure the EV itself reads
    (``ev_cash_val``): how is None for a figure, ``assumed_zero`` for an untagged line the EV counts as 0,
    and the reason of the gap when the EV has no value."""
    val = ev_cash_val(grid, line, year)
    if val.value is None:
        return [line, None, val.reason or "missing"]
    if any(note.startswith(ASSUMED_ZERO) for note in val.notes):
        return [line, None, "assumed_zero"]
    return [line, val.value, None]


def _concept_changes(facts: Sequence[Fact], years: Sequence[int]) -> dict[str, dict[int, str]]:
    """The lines whose figures of ``years`` come from more than one concept (spec: a concept change
    between years is recorded per year and shown in the Ficha): line -> {year: concept}. A line whose
    concept is the same every year, and a figure with no value or no concept, say nothing."""
    per_line: dict[str, dict[int, str]] = {}
    for f in facts:
        if f.value is not None and f.concept and f.fiscal_year in years:
            per_line.setdefault(f.line_item, {}).setdefault(f.fiscal_year, f.concept)
    return {line: dict(sorted(by_year.items())) for line, by_year in sorted(per_line.items())
            if len(set(by_year.values())) > 1}


def _also_reported(ctx: Context | None, facts: Sequence[Fact], years: Sequence[int]) -> dict[str, Any]:
    """The other measures of a line the filing tags and the figure does not use (spec: «kept in the store
    and listed in the Ficha, never dropped without trace»): line -> {unit, items: [{year, concept, value}]},
    from the ``lower_rank`` entries of ``detail.shadowed`` of the figures of ``years`` that have a value.
    An older filing's concept and an override's rival are not other measures of the year."""
    units = {line.id: line.unit for line in (ctx.chart if ctx is not None else load_chart()).lines}
    found: dict[str, list[dict[str, Any]]] = {}
    for f in facts:
        if f.value is None or f.fiscal_year not in years:
            continue
        for e in (f.detail or {}).get("shadowed", ()):
            if e.get("why") == LOWER_RANK:
                # across a split the value is the one on the basis of the figure shown (None: unknown)
                value = e["on_basis"] if "on_basis" in e else e["value"]
                if "on_basis" not in e and (f.detail or {}).get("split_adjustment") \
                        and units.get(f.line_item) in ("per_share", "shares"):
                    value = None  # an old store: its value is as printed, not on the basis shown
                found.setdefault(f.line_item, []).append(
                    {"year": f.fiscal_year, "concept": e["concept"], "value": value})
    return {line: {"unit": units.get(line, "currency"),
                   "items": sorted(items, key=lambda i: (i["year"], i["concept"]))}
            for line, items in sorted(found.items())}


def _pdf_ficha(ctx: Context | None, company: Company, facts: list[Fact], years: Sequence[int]
               ) -> dict[str, Any] | None:
    """What the Ficha says of the company's PDF reports (``pdf_merge.pdf_identity``), or ``None`` when it
    has none. ``facts`` are the ones the analysis reads (the PDF's own are among them)."""
    if ctx is None:  # a Ficha built from facts alone has no store to ask what the PDF left out
        return None
    added = _facts_and_pdf(ctx, company)[1]
    if added is None:
        return None
    halves = ctx.store.facts(company.company_id, source=Source.PDF, interim=True)
    return pdf_merge.pdf_identity(facts, halves, added, years)


def _documents(ctx: Context, company: Company):
    """The stored documents of the company and of its cross-check, which a figure may come from."""
    other = _linked(ctx, company)
    return [*ctx.store.documents(company.company_id),
            *(ctx.store.documents(other.company_id) if other is not None else [])]


def _with_count_pdfs(documents: list[dict[str, Any]], counts: Sequence[Any]) -> list[dict[str, Any]]:
    """The documents with the PDF each share count or own cash rests on, unless the store lists it already:
    a figure of the run must trace to a source of the table. The PDF has no stored text here (the count
    cites its page), so a citation to it fails loudly, as with any document whose text is gone."""
    listed = {d["id"] for d in documents}
    extra = []
    for count in counts:
        if count.pdf_sha256 not in listed:
            listed.add(count.pdf_sha256)
            extra.append({"id": count.pdf_sha256, "kind": "pdf_report", "url": f"pdf:{count.pdf_sha256}",
                          "filed": None, "text_path": None, "text_sha256": None})
    return sorted([*documents, *extra], key=lambda entry: entry["id"])


def _resolve_stored(ctx: Context, ref: str) -> Company:
    try:
        company = ctx.store.company(ref)
    except AmbiguousCompany as exc:
        raise CliError("ambiguous", f"{exc}", EXIT_AMBIGUOUS, candidates=[
            {"company_id": c.company_id, "name": c.name, "ticker": c.ticker}
            for c in exc.matches]) from exc
    if company is None:
        raise CliError("not_fetched", f"{ref!r} has not been fetched yet: run `valor fetch {ref}`")
    return company


def _with_record_reports(ctx: Context, company: Company, records: Sequence[PrintedMeasure]) -> Company:
    """The company with the report of each document a figure a standard moves was recorded from, where its
    publication date says it (``detail.record_reports``)."""
    digests = {r.pdf_sha256 for r in records if r.measure == INSURANCE_RECORD}
    if not digests:
        return company
    rows = ctx.store.conn.execute(
        f"SELECT sha256, filed FROM document WHERE sha256 IN ({','.join('?' * len(digests))})",
        sorted(digests)).fetchall()
    interim = {r.report_id for r in ctx.store.pdf_reports(company.company_id) if r.kind == "interim"}
    closes = {f.period_end for f in _facts(ctx, company)}
    found = published_years({r["sha256"]: r["filed"] for r in rows if r["sha256"] not in interim}, closes)
    return replace(company, detail={**(company.detail or {}), "record_reports": found}) if found else company


def _analysable(ctx: Context, ref: str) -> Company:
    """A stored company whose figures were stored by the chart and the mapping running now. Data
    stored by another version would be read against this chart: a line it did not have is taken
    as not tagged, i.e. an assumed zero, without anything telling the reader to fetch again."""
    company = _resolve_stored(ctx, ref)
    stored = (company.detail or {}).get("chart_version"), (company.detail or {}).get("mapping_version")
    mapping = ctx.mapping_for(company)
    other = _linked(ctx, company)
    others = (other.detail or {}) if other is not None else None
    pdf_only = _source_of(company) == Source.PDF  # its chart is the one its PDF figures were assembled by
    if not pdf_only and (stored != (ctx.chart.version, mapping.version) or (others is not None and (
            others.get("chart_version"), others.get("mapping_version"))
            != (ctx.chart.version, ctx.mapping_for(other).version))):
        raise CliError("stale_data", f"run valor fetch {ref} again (data stored by chart {stored[0]} "
                                     f"/ mapping {stored[1]}; running chart {ctx.chart.version} "
                                     f"/ mapping {mapping.version})")
    kind = realestate.kind_in(company)  # a bank or an insurer is read from no PDF: nothing to assemble
    financial = kinds.spec(kind.kind).pending_code or kinds.pending(kind.candidate)
    if not financial and (pdf_only or ctx.store.pdf_reports(company.company_id)):
        made = (company.detail or {}).get("pdf") or {}
        running = pdf_importer.versions(ctx, company)
        if any(made.get(k) != v for k, v in running.items()):
            said = " / ".join(f"{k.removesuffix('_version')} {made.get(k) or 'none'}" for k in running)
            now = " / ".join(f"{k.removesuffix('_version')} {v}" for k, v in running.items())
            raise CliError("stale_data", f"run valor pdf-recheck {ref} (its PDF figures were assembled by "
                                         f"{said}; running {now})")
    if other is not None:  # the 20-F's years carry their own basis events (IFRS 16 before ESEF began)
        detail = company.detail or {}
        mine, theirs = _own_facts(ctx, company), _own_facts(ctx, other)
        if detail["sources"]["primary"] == _source_of(company).value:  # the events in the primary's labels
            events = [*detail.get("basis_events", ()),
                      *relabel_events(mine, theirs, others.get("basis_events", ()))]
        else:
            events = [*relabel_events(theirs, mine, detail.get("basis_events", ())),
                      *others.get("basis_events", ())]
            company = replace(company, currency=other.currency or company.currency)
        first: dict[str, dict[str, Any]] = {}
        for event in events:
            key = (event["id"], event["first_fiscal_year"] if event["id"] == RESTATED_BASIS else None)
            known = first.get(key)
            if known is None or event["first_fiscal_year"] < known["first_fiscal_year"]:
                first[key] = event  # the adoption is the first year either source shows it
        company = replace(company, detail={**detail, "basis_events": list(first.values())})
        for key in ("filings", "insurance_tags"):  # the reports and the insurance of either source
            if key in detail or key in others:
                both = {**others.get(key, {}), **detail.get(key, {})}
                company = replace(company, detail={**company.detail, key: both})
    company = with_readings(company, readings_for(ctx.store, company.company_id))
    count = active_share_count(ctx.store, company.company_id)
    if count is not None:
        latest = latest_year(_facts(ctx, company))
        company = with_share_count(company, count, latest[1] if latest else None)
    records = printed_measures_for(ctx.store, company.company_id)
    company = _with_record_reports(ctx, with_printed(company, records), records)
    company = with_own_cash(company, own_cash_for(ctx.store, company.company_id))
    return company


# What a candidate bank or insurer still has to answer: the plan of each kind puts its check here. It takes
# the company as ``_analysable`` gives it and says what is missing, in Spanish; nothing missing accepts it.
KIND_CHECKS: dict[str, Callable[[Context, Company], list[str]]] = kinds.KIND_CHECKS


def _check_bank(ctx: Context, company: Company) -> list[str]:
    """What a candidate bank still has to answer: the four figures and the two closings (``valor.bank``)."""
    try:
        asked = bank.check(_bank_grid(ctx, company), _looked_at(company))
        return [phrase.replace("<empresa>", company.company_id) for phrase in asked]
    except bank.Refused as exc:
        raise CliError(exc.code, str(exc)) from exc


KIND_CHECKS[kinds.BANK] = _check_bank
# the kinds whose check asks about figures a person may look at (``fetch --checked``)
KIND_LOOKS = {kinds.BANK}


def _bank_grid(ctx: Context, company: Company) -> Grid:
    """The figures of a candidate bank, read as a bank's."""
    detail = company.detail or {}
    return Grid(_facts(ctx, company), detail.get("basis_events", ()),
                kind=replace(kind_in(company), kind=kinds.BANK, candidate=None),
                printed=detail.get("printed_measures"), raw=equity.grid_raw(detail))


def _looked_at(company: Company) -> list[dict[str, Any]]:
    """What a person said was looked at (``fetch --checked``), kept with their answer of the kind."""
    return (kind_in(company).set_by_hand or {}).get("looked_at", [])


CHECKED_WORDS = 5  # fewer say nothing of what was looked at


def _checked_words(args: argparse.Namespace) -> tuple[str, set[str]] | None:
    """The words of ``--checked`` and the ids of ``--lift``, refused before anything is read when they say
    too little."""
    if args.checked is None:
        if args.lift is not None:
            raise CliError("usage", "--lift goes with --checked: say what was looked at")
        return None
    if args.kind not in KIND_LOOKS:
        raise CliError("usage", "--checked goes with --kind bank: it is said of the figures of its check")
    words = " ".join(args.checked.split())
    if len(words.split()) < CHECKED_WORDS:
        raise CliError("usage", f"--checked says what was looked at and why it is right, in at least "
                                f"{CHECKED_WORDS} words")
    ids = {one for one in re.split(r"[\s,\[\]]+", " ".join(args.lift or [])) if one}
    if not ids:
        raise CliError("usage", "--checked takes --lift with the ids of what was looked at, as the check "
                                "prints them")
    return words, ids


def _look_at(ctx: Context, company_id: str, words: str, ids: set[str]) -> list[str]:
    """Store that a person looked at what the check of the bank asks now, and nothing else; what it was."""
    company = _analysable(ctx, company_id)
    held = bank.still_holds(_bank_grid(ctx, company), _looked_at(company))
    pending = {look.id: look.as_item() for look in bank.looks(_bank_grid(ctx, company))
               if not look.never and not any(look.as_item() in entry["items"] for entry in held)}
    if unknown := ids - pending.keys():
        raise CliError("usage", f"--lift: nothing is asked with the id {', '.join(sorted(unknown))}; what "
                                f"can be lifted now is {', '.join(pending) or 'nothing'}")
    items = [item for ident, item in pending.items() if ident in ids]
    if items:
        stored = ctx.store.company(company_id)
        kind = kind_in(stored)
        entry = {"reason": words, "at": date.today().isoformat(), "items": items}
        answer = {**kind.set_by_hand, "looked_at": [*held, entry]}
        ctx.store.upsert_company(replace(stored, detail={
            **stored.detail, "kind": replace(kind, set_by_hand=answer).as_dict()}))
    return [item["what"] for item in items]


def _check_insurer(ctx: Context, company: Company) -> list[str]:
    """The acceptance test of an insurer: what is missing, or its refusal as the error it is."""
    detail = company.detail or {}
    g = Grid(_facts(ctx, company), printed=detail.get("printed_measures"), insurance=detail.get("insurance"))
    if not g.years:
        return ["las cifras anuales de la empresa"]
    missing, refusal = insurer_acceptance(g)
    if refusal is not None:
        code, message, extra = refusal
        raise CliError(code, message, **extra)
    return missing


KIND_CHECKS[kinds.INSURER] = _check_insurer


def _answered(ctx: Context, company: Company) -> Company:
    """The company as figures may be computed for it: a candidate bank or insurer has none until its check
    misses nothing, and then it is of that kind."""
    kind = kind_in(company)
    waiting = kinds.pending(kind.candidate)
    if waiting is None:
        return company
    check = KIND_CHECKS.get(waiting)
    missing = None if check is None else check(ctx, company)  # no check: it cannot be accepted
    if missing is None or missing:
        raise CliError(kinds.spec(waiting).pending_code, kind_pending_sentence(waiting, missing or ()))
    if waiting in KIND_LOOKS and _looked_at(company):  # only what is still so is said
        held = bank.still_holds(_bank_grid(ctx, company), _looked_at(company))
        kind = replace(kind, set_by_hand={**kind.set_by_hand, "looked_at": held})
    accepted = replace(kind, kind=waiting, candidate=None).as_dict()
    return replace(company, detail={**(company.detail or {}), "kind": accepted})


def _insurance_read(ctx: Context, ref: str, company: Company) -> None:
    """A company stored before its insurance liabilities were read cannot be compared across IFRS 17: whether
    it has an insurer inside is not known. Nothing is missing where that changes nothing: an insurer is cut by
    its kind, one that its records already show inside needs no tag, and one with no year on each side of the
    change has nothing to set against it."""
    stored = [_resolve_stored(ctx, ref), _linked(ctx, company)]
    if _source_of(company) == Source.PDF or all(
            one is None or one.accounting_standard != "ifrs-full" or "insurance_tags" in (one.detail or {})
            for one in stored):
        return
    facts = _facts(ctx, company)
    years = [f.fiscal_year for f in facts if f.value is not None]
    if (cut_by_kind(kind_in(company).kind) or conditions(company.detail, facts)
            or not years or not min(years) < 2023 <= max(years)):
        return
    raise CliError("stale_data", f"run valor fetch {ref} again: what is stored was read before the engine "
                                 "looked for insurance contracts, and without that it cannot tell whether "
                                 "the figures of 2022 and of 2023 may be compared (IFRS 17)")


def _figures(ctx: Context, ref: str, *, compares: bool = True) -> Company:
    """A company whose figures may be computed: what ``metrics``, ``latest``, ``graham``, ``compare``,
    ``report-tables`` and each of their peers take. Recording and document commands take ``_analysable``.
    ``compares``: whether it sets figures of one year against those of another, over a change of standard."""
    company = _answered(ctx, _analysable(ctx, ref))
    if compares:
        _insurance_read(ctx, ref, company)
    return company


def _resolve_remote(ctx: Context, ref: str) -> CompanyMatch:
    matches = ctx.client.candidates(ref)
    if not matches:
        raise CliError("not_found", f"no SEC registrant matches {ref!r}")
    if len(matches) > 1:
        raise CliError("ambiguous", f"{len(matches)} companies match {ref!r}; ask Josemi which",
                       EXIT_AMBIGUOUS,
                       candidates=[{"cik": c.cik, "name": c.name, "tickers": list(c.tickers)}
                                   for c in matches[:10]])
    return matches[0]


# ---- commands --------------------------------------------------------------------------------


def _esef_row(ctx: Context, lei: str, name: str | None, **extra: Any) -> dict[str, Any]:
    """A candidate of the ESEF register: how many filings it lists (none: not indexed, said)."""
    filings = EsefClient(_open_fetcher(ctx)).filings(lei)
    return {"lei": lei, "name": name, "source": "esef", **extra, "esef_filings": len(filings),
            "reason": None if filings else NOT_INDEXED}


def _find_identifier(ctx: Context, code: str) -> dict[str, Any]:
    """An ISIN leads to its LEI through GLEIF; an LEI is looked up in GLEIF and in the register."""
    gleif = GleifClient(_open_fetcher(ctx))
    if is_isin(code):
        records = gleif.by_isin(code)
        more = records.more  # read before slicing: a slice is a plain list, and loses it
        rows = [_esef_row(ctx, r.lei, r.name, country=r.country, isin=code) for r in records[:10]]
        out: dict[str, Any] = {"query": code, "ambiguous": len(records) > 1 or more, "candidates": rows,
                               "total": len(records)}
        if more:
            out["more"] = True
            out["note"] = "GLEIF has more candidates than these: the list is not whole"
        return out
    out = {"query": code, "ambiguous": False}
    try:
        record = gleif.record(code)
    except SourceRefused:  # asked to be left alone: stop, never go on asking
        raise
    except FetchError as exc:  # GLEIF down: the register can still be asked, and it is said
        record, out["gleif"] = None, f"source_unavailable:{exc}"
    row = _esef_row(ctx, code, record.name if record else None,
                    country=record.country if record else None)
    return {**out, "candidates": [row], "total": 1}


def cmd_find(ctx: Context, args: argparse.Namespace) -> None:
    code = args.query.strip().upper()
    if is_isin(code) or is_lei(code):
        _emit(_find_identifier(ctx, code))
        return
    refuse_isin_shape(code)  # a mistyped ISIN is no ticker, and needs no SEC contact to say so
    _sec_ready(ctx)  # a ticker or a name is asked of the SEC, which needs its contact
    matches = ctx.client.candidates(args.query)
    rows = []
    for c in matches[:10]:
        row: dict[str, Any] = {"cik": c.cik, "name": c.name, "tickers": list(c.tickers), "source": "sec"}
        if len(matches) <= 3:
            sub = ctx.client.submissions(c.cik)
            row.update(sic=sub.sic, sic_description=sub.sic_description,
                       in_scope=not is_financial_sic(sub.sic))
        rows.append(row)
    out: dict[str, Any] = {}
    try:  # the ESEF register by name: its answer, or why there is none, never a silent gap
        found = EsefClient(_open_fetcher(ctx)).search(args.query)
    except SourceRefused:  # asked to be left alone: stop, never go on asking
        raise
    except (FetchError, ClientError) as exc:
        found, out["esef_search"] = [], f"source_unavailable:{exc}"
    rows += [{"lei": e.lei, "name": e.name, "source": "esef"} for e in found[:10]]
    total = len(matches) + len(found)
    _emit({"query": args.query, "ambiguous": total > 1, "candidates": rows, "total": total, **out})


ESEF_ONLY = ("--sec", "--primary", "--isin", "--ticker", "--kind", "--also", "--kind-reason",
             "--checked", "--lift")


def _fetch_esef(ctx: Context, args: argparse.Namespace, code: str) -> dict[str, Any]:
    """An ESEF company, by its LEI or an ISIN of it; with ``--sec`` its 20-F as the cross-check."""
    if args.primary and not args.sec:
        raise CliError("usage", "--primary goes with --sec: it says which of the two sources is the "
                                "primary one")
    gleif, name = GleifClient(_open_fetcher(ctx)), None
    isin = code if is_isin(code) else (args.isin.strip().upper() if args.isin else None)
    if is_isin(code):
        records = gleif.by_isin(code)
        if not records:
            raise CliError("not_found", f"GLEIF links no LEI to the ISIN {code}")
        if len(records) > 1 or records.more:
            raise CliError("ambiguous", f"{len(records)}{'+' if records.more else ''} LEIs for the ISIN "
                                        f"{code}; ask Josemi which",
                           EXIT_AMBIGUOUS, candidates=[{"lei": r.lei, "name": r.name} for r in records])
        lei, name = records[0].lei, records[0].name
    else:
        lei = code
        try:
            record = gleif.record(lei)
        except SourceRefused:  # asked to be left alone: stop, never go on asking
            raise
        except FetchError:  # the name is only a label: without GLEIF the company is its LEI
            record = None
        name = record.name if record else None
        if isin is not None and isin not in gleif.isins(lei):
            raise CliError("isin_not_of_lei", f"GLEIF does not link the ISIN {isin} to the LEI {lei}")
    _no_pdf_company(ctx, gleif, lei, isin)
    fetcher = _open_fetcher(ctx)
    try:
        report = fetch_esef(ctx.store, EsefClient(fetcher), fetcher, ctx.config.docs_dir, ctx.chart,
                            ctx.ifrs, lei, name=name, isin=isin, ticker=args.ticker, years=args.years,
                            kind=args.kind, also=args.also, kind_reason=args.kind_reason,
                            after_store=_pdf_after_fetch(ctx))
    except NotIndexed as exc:
        raise CliError("not_indexed", str(exc), reason=NOT_INDEXED) from exc
    out = report.as_dict()
    stored = ctx.store.company(report.company_id)
    kept = (stored.detail or {}).get("sources") if stored and not args.sec else None
    if kept:  # the link of an earlier fetch: compared again with the 20-F as stored
        other = ctx.store.company(kept["cross_check"]["company_id"])
        if other is not None:
            own, theirs = _own_facts(ctx, stored), ctx.store.facts(other.company_id,
                                                                   source=Source.SEC_XBRL)
            _, summary = _merged(stored, own, theirs, kept["primary"])
            kept = {**kept, "summary": summary}
            ctx.store.upsert_company(replace(stored, detail={**(stored.detail or {}), "sources": kept}))
        out["cross_check"] = kept
        out["notes"] = [*out.get("notes", []),
                        f"the cross-check {kept['cross_check']['company_id']} of the last fetch is "
                        "kept as it was stored: `--sec` fetches its 20-F again"]
    if args.sec:
        _sec_ready(ctx)
        candidate = _resolve_remote(ctx, args.sec)
        sec = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart, ctx.mapping,
                        candidate.cik, years=args.years, ifrs_mapping=ctx.ifrs)
        company = ctx.store.company(report.company_id)
        assert company is not None
        earlier = ((company.detail or {}).get("sources") or {})  # a fetch keeps what the last was given
        if args.primary:
            primary, chosen_by = Source.SEC_XBRL if args.primary == "sec" else Source.ESEF_XBRL, \
                "the option --primary"
        elif earlier.get("primary"):
            was = str(earlier.get("chosen_by"))  # the first reason, said once however often it is kept
            primary, chosen_by = Source(earlier["primary"]), (
                was if was.startswith("kept from the earlier fetch")
                else f"kept from the earlier fetch ({was})")
        else:
            primary, chosen_by = Source.ESEF_XBRL, "default: the ESEF report of the home listing"
        own, theirs = _own_facts(ctx, company), ctx.store.facts(sec.company_id, source=Source.SEC_XBRL)
        _, summary = _merged(company, own, theirs, primary.value)
        link = {"primary": primary.value, "chosen_by": chosen_by,
                "cross_check": {"source": Source.SEC_XBRL.value, "company_id": sec.company_id},
                "summary": summary}
        ctx.store.upsert_company(replace(company, detail={**(company.detail or {}), "sources": link}))
        out["cross_check"] = {**link, "fetch": {"company_id": sec.company_id,
                                                "fiscal_years": sec.fiscal_years, "notes": sec.notes}}
    if checked := _checked_words(args):
        out["looked_at"] = _look_at(ctx, report.company_id, *checked)
    return out


def _no_pdf_company(ctx: Context, gleif: GleifClient, lei: str, isin: str | None) -> None:
    """An ESEF fetch is refused while a PDF-only company holds the issuer (by its LEI, or an ISIN GLEIF links
    to it): the fetch would store a second company of the same issuer. Nothing is merged or moved."""
    pdf_only = [c for c in ctx.store.companies() if _source_of(c) == Source.PDF]
    if not pdf_only:
        return
    stored = ctx.store.company(f"lei:{lei}")
    isins = {i for i in (isin, stored.isin if stored else None) if i}
    if not any(c.lei == lei or c.isin in isins for c in pdf_only):
        isins |= set(gleif.isins(lei))  # fetched by its LEI: the ISINs GLEIF links to it
    for c in pdf_only:
        if c.lei == lei or c.isin in isins:
            raise CliError("pdf_company_exists",
                           f"{c.company_id} ({c.name}) holds PDF reports of this issuer (ISIN {c.isin}): a "
                           f"fetch would store a second company beside it. valor merges nothing: ask Josemi "
                           f"to remove {c.company_id} from the store, then fetch the ESEF company and import "
                           "its reports into it again with `valor pdf-import <ISIN> <candidates>`")


def _pdf_after_fetch(ctx: Context):
    """The hook of ``fetch_esef``: the company's PDF years assembled again against the ESEF figures just
    stored (``pdf_importer.after_fetch``), and the PDF figures, for the effects of the label overrides."""
    def after(company_id: str) -> tuple[list[Fact], dict[str, Any] | None]:
        box: dict[str, Any] = {}
        pdf_importer.after_fetch(ctx, company_id, box)
        return pdf_importer.stored_facts(ctx.store, company_id), box.get("pdf")
    return after


def cmd_fetch(ctx: Context, args: argparse.Namespace) -> None:
    code = args.company.strip().upper()
    realestate.choose(args.kind, args.also, args.kind_reason)  # a bad answer asks nothing of the network
    _checked_words(args)
    if is_isin(code) or is_lei(code):
        _emit(_fetch_esef(ctx, args, code))
        return
    refuse_isin_shape(code)  # a mistyped ISIN is no ticker, and needs no SEC contact to say so
    wanted = ticker_key(args.company)  # an ESEF company is fetched again by the ticker it was given
    esef = [c for c in ctx.store.companies() if c.lei and c.ticker and ticker_key(c.ticker) == wanted
            and _source_of(c) == Source.ESEF_XBRL]
    if len(esef) > 1:
        raise CliError("ambiguous", f"{len(esef)} ESEF companies hold the ticker {args.company!r}: "
                                    "fetch the one wanted by its LEI", EXIT_AMBIGUOUS,
                       candidates=[{"lei": c.lei, "name": c.name} for c in esef])
    if len(esef) == 1:
        _emit(_fetch_esef(ctx, args, esef[0].lei))
        return
    given = [flag for flag in ESEF_ONLY if getattr(args, flag[2:].replace("-", "_")) is not None]
    if given:
        raise CliError("usage", f"{', '.join(given)} go with an ESEF company: fetch it by its LEI or ISIN "
                                "(`valor find <name>` lists them)")
    _sec_ready(ctx)
    candidate = _resolve_remote(ctx, args.company)
    report = fetch_sec(ctx.store, ctx.client, ctx.fetcher, ctx.config.docs_dir, ctx.chart,
                       ctx.mapping, candidate.cik, years=args.years, ifrs_mapping=ctx.ifrs)
    _emit(report.as_dict())


def _accounts(ctx: Context, company: Company, years: int) -> dict[str, Any]:
    facts = _facts(ctx, company)
    two_sources = _linked(ctx, company) is not None
    all_years = sorted({f.fiscal_year for f in facts})[-years:]
    by_line: dict[str, dict[int, Any]] = {}
    for f in facts:
        if f.fiscal_year not in all_years:
            continue
        by_line.setdefault(f.line_item, {})[f.fiscal_year] = {
            "value": f.value, "status": str(f.status), "mark": mark(f), "reason": f.reason,
            "concept": f.concept, "document": f.document, "period_end": f.period_end,
            "flags": [str(x) for x in f.flags], "detail": f.detail or None,
            **({"source": str(f.source)} if two_sources else {}),
        }
    lines = []
    for line in ctx.chart.lines:
        if line.id in by_line:
            lines.append({"line_item": line.id, "label": line.label, "statement": line.statement,
                          "unit": line.unit, "values": {str(y): v for y, v in
                                                         sorted(by_line[line.id].items())}})
    with_report = sorted({f.fiscal_year for f in facts
                          if f.reason != NO_FILING_FOR_YEAR and f.fiscal_year in all_years})
    return {"company": company.name, "company_id": company.company_id, "ticker": company.ticker,
            "currency": company.currency, "fetched_on": company.fetched_on,
            "share_count_check": (company.detail or {}).get("share_count_check"),
            "fiscal_years": all_years, "lines": lines,
            # A short history is said, never padded (spin-offs, recent listings).
            "history": {"requested": years, "with_data": len(with_report),
                        "first": with_report[0] if with_report else None,
                        "short": len(with_report) < years}}


def _table(data: dict[str, Any]) -> str:
    years = data["fiscal_years"]
    out = [f"{data['company']} ({data['currency']}, millions unless per share)  "
           f"fetched {data['fetched_on']}",
           f"{'':34}" + "".join(f"{y:>14}" for y in years)]
    marks: list[str] = []
    for line in data["lines"]:
        cells = []
        for y in years:
            cell = line["values"].get(str(y))
            if not cell or cell["value"] is None:
                cells.append(f"{NO_VALUE:>14}")
                marks.append(NO_VALUE)
                continue
            marks.append(cell["mark"])
            v = Decimal(cell["value"])
            shown = f"{v:,.2f}" if line["unit"] == "per_share" else f"{v / Decimal(10**6):,.1f}"
            cells.append(f"{shown + ' ' + cell['mark']:>14}")
        out.append(f"{line['label'][:33]:34}" + "".join(cells))
    if data.get("share_count_check") != "ok":  # the ✓ of a per-share line would overstate it
        out.append(f"Per-share lines: split check {data.get('share_count_check')} (the cover-page "
                   "share count cannot rule out a split after the last annual report)")
    if marks:
        out.append(legend(marks))
    return "\n".join(out)


def cmd_accounts(ctx: Context, args: argparse.Namespace) -> None:
    data = _accounts(ctx, _analysable(ctx, args.company), args.years)
    print(_table(data)) if args.table else _emit(data)


def cmd_gaps(ctx: Context, args: argparse.Namespace) -> None:
    company = _resolve_stored(ctx, args.company)
    link = (company.detail or {}).get("sources")
    facts = _own_facts(ctx, company)
    interim = _own_facts(ctx, company, interim=True)
    problems = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "status": str(f.status),
                 "reason": f.reason, "detail": f.detail or None}
                for f in facts if f.value is None and f.reason != NOT_TAGGED]
    not_tagged: dict[str, list[int]] = {}
    for f in facts:
        if f.reason == NOT_TAGGED:
            not_tagged.setdefault(f.line_item, []).append(f.fiscal_year)
    inconsistent = sorted({(f.fiscal_year, tuple((f.detail or {}).get("failed_identities", ())))
                           for f in facts if str(f.status) == "official_inconsistent"})
    # Values the figure did not use: a higher-ranked concept won, or a condition left them out.
    shadowed = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "concept": f.concept,
                 "value": f.value, "also_reported": f.detail["shadowed"]}
                for f in [*facts, *interim] if f.detail and f.detail.get("shadowed")]
    # Rule N: the value is kept as the older filing printed it, but the newest filing that presents
    # the year no longer reports the line (it may now sit inside another line).
    not_in_latest = [{"line_item": f.line_item, "fiscal_year": f.fiscal_year, "value": f.value,
                      "document": f.document,
                      "latest_presentation": f.detail["latest_presentation"],
                      "filed": f.detail["filed"]}
                     for f in facts if Flag.NOT_IN_LATEST_PRESENTATION in f.flags]
    # a label override maps PDF figures: they are counted too when the company's own source is another
    pdf_facts = (pdf_importer.stored_facts(ctx.store, company.company_id)
                 if _source_of(company) != Source.PDF else [])
    effects = override_effects(overrides_for(ctx.store, company.company_id, include_removed=True),
                               [*facts, *interim, *pdf_facts])
    # Debt the filing shows in concepts no line reads: why the debt is a gap, and what an override needs.
    ends = sorted({f.period_end for f in interim if f.period_start is None})
    years = sorted({f.fiscal_year for f in facts})
    balances = [[f for f in facts if f.fiscal_year == year] for year in years]
    balances += [[f for f in interim if f.period_start is None and f.period_end == end] for end in ends]
    unread = []
    for rows in balances:  # where they make the debt a gap, or an override leaves debt unread
        lt = next((f for f in rows if f.line_item == "lt_debt"), None)
        if lt is None:
            continue
        # A grid drops interim figures: here they are what is being asked about.
        grid = Grid([replace(f, flags=tuple(x for x in f.flags if x != Flag.INTERIM)) for f in rows],
                    chart=ctx.chart)
        year = lt.fiscal_year
        if found := (unread_concepts(grid, year) or short_unread_concepts(grid, year)
                     or other_debt_concepts(grid, year)):
            unread.append({"fiscal_year": lt.fiscal_year, "period_end": lt.period_end, "concepts": found})
    unread.sort(key=lambda u: u["period_end"])
    printed = [m.as_entry() | {"removed_at": m.removed_at} for m in printed_measures_for(
        ctx.store, company.company_id, include_removed=True)]
    signs = (company.detail or {}).get("balance_signs", {})
    of_parts: dict[str, Any] = {}
    latest = latest_year(_facts(ctx, company))
    lines = {}
    if latest is not None:
        grid = Grid(_facts(ctx, company))
        year = latest[0]  # ``(fiscal year, period end)``
        held = grid.v("associates_investments", year).value
        tagged = {tag: value for tag, value in signs.get(str(year), {}).items() if Decimal(value)}
        lines = {**({"associates_investments": str(held)} if held else {}), **tagged}
    kind = realestate.kind_in(company)
    records_as = kinds.record_kind(kind.kind, kind.candidate)  # a candidate bank records no part
    if lines and not parts.sec_filer(company) and kinds.spec(records_as).has_parts:
        of_parts["may_hold_a_part"] = lines
    if recorded := parts.group_parts_for(ctx.store, company.company_id):
        of_parts["group_parts"] = [p.as_entry() for p in recorded]
    if lender := parts.lender_for(ctx.store, company.company_id):
        of_parts["lender"] = lender["answer"]
    answer = {
        "company": company.name,
        "unavailable_or_disputed": problems,
        "interim_unavailable_or_disputed": [
            {"line_item": f.line_item, "period_start": f.period_start, "period_end": f.period_end,
             "status": str(f.status), "reason": f.reason, "detail": f.detail or None}
            for f in interim if f.value is None and f.reason != NOT_TAGGED],
        "also_reported_not_used": shadowed,
        "not_in_latest_presentation": not_in_latest,
        "not_tagged_by_line": not_tagged,
        **({"debt_concepts_unread": unread} if unread else {}),
        "unmapped_extensions": ctx.store.gaps(company.company_id),
        "official_inconsistent": [{"fiscal_year": y, "failed_identities": list(i)}
                                  for y, i in inconsistent],
        "identities_not_checked_or_failed": (company.detail or {}).get("integrity", []),
        "identities_passed": (company.detail or {}).get("integrity_passed", {}),
        "extension_scan": (company.detail or {}).get("extension_scan", {}),
        "unread_inline_facts": (company.detail or {}).get("unread_inline", []),
        "gate_unchecked": (company.detail or {}).get("gate_unchecked", []),
        "label_collisions": (company.detail or {}).get("label_collisions", {}),
        "currency_tie": (company.detail or {}).get("currency_tie", []),
        "overrides": [_override_row(o, effects[o.id]) for o in overrides_for(
            ctx.store, company.company_id, include_removed=True)],
        "basis_readings": [r.as_row() for r in readings_for(ctx.store, company.company_id,
                                                                 include_removed=True)],
        "share_counts": [c.as_entry() | {"removed_at": c.removed_at} for c in share_counts_for(
            ctx.store, company.company_id, include_removed=True)],
        "own_cash": [c.as_entry() | {"removed_at": c.removed_at} for c in own_cash_for(
            ctx.store, company.company_id, include_removed=True)],
        **({"printed_measures": printed} if printed else {}),
        **of_parts,
        "source": _source_of(company).value,
        "cross_check": (company.detail or {}).get("sources"),
        # with the SEC as primary the analysis reads the 20-F: its gaps and overrides are asked there
        "primary_gaps": (link["cross_check"]["company_id"]
                         if link and link["primary"] != _source_of(company).value else None),
        "pdf": pdf_importer.gaps(ctx.store, company),
    }
    if args.only is not None:  # the two lists left out when empty are there to be asked for
        answer = {"debt_concepts_unread": [], "printed_measures": [], **answer}
    _emit(_only(answer, args.only))


def _refetch_command(ctx: Context, company: Company) -> str | None:
    """The fetch that normalises a 20-F again when an ESEF company is linked to it: a fetch by the
    shared ticker would only re-merge the stored 20-F, so an override on it would never apply."""
    for esef in ctx.store.companies():
        link = (esef.detail or {}).get("sources")
        if esef.lei and link and link["cross_check"]["company_id"] == company.company_id:
            return f"valor fetch {esef.lei} --sec {company.ticker or company.cik}"
    return None


def cmd_override(ctx: Context, args: argparse.Namespace) -> None:
    rest = args.rest
    if rest and rest[0] == "remove":
        if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal()
                                  and len(rest[1]) <= 18):
            raise CliError("usage", "usage: valor override remove <id>")
        removed = remove_override(ctx.store, int(rest[1]))
        company = ctx.store.company(removed.company_id)
        ref = company.ticker or company.company_id if company else removed.company_id
        refetch = (company and _refetch_command(ctx, company)) or f"valor fetch {ref}"
        if removed.key_kind == "label":
            nxt = (f"removed; after `valor pdf-recheck {ref}` the PDF figures it mapped go back to the "
                   "label table, or to the quarantine (label_not_mapped) if no label of it names a line")
        else:
            nxt = (f"removed; after `{refetch}` its figures revert to the mapped value, "
                   "or to missing:no_mapping if no mapped concept is reported")
        _emit({**_override_row(removed), "next": nxt})
        return
    if len(rest) != 3 or not (args.from_period and args.to_period and args.reason):
        raise CliError("usage", "usage: valor override <company> <concept|label> <line_item> "
                       '--from <date> --to <date> --reason "<text>" [--semantic] [--sign 1|-1]; '
                       "or: valor override remove <id>")
    company = _resolve_stored(ctx, rest[0])
    # without --sign, add_override takes a concept's sign from the mapping and gives a label 1
    created = add_override(ctx.store, ctx.chart, company_id=company.company_id, key=rest[1],
                           line_item=rest[2], from_period=args.from_period,
                           to_period=args.to_period, reason=args.reason, semantic=args.semantic,
                           sign=args.sign,
                           concept_sign=lambda line: ctx.mapping_for(company).default_sign(line))
    ref = company.ticker or company.company_id
    refetch = _refetch_command(ctx, company) or f"valor fetch {ref}"
    if created.key_kind == "label":
        note = (f"stored; a printed-label key maps PDF figures: run `valor pdf-recheck {ref}` "
                "to apply it")
    else:
        note = (f"stored; it takes effect at the next `{refetch}`, whose report (and "
                f"`valor gaps {ref}`) says how many figures it changed, or why none; every figure "
                "using it carries J")
    _emit({**_override_row(created), "next": f"{note}; undo with `valor override remove "
                                              f"{created.id}`"})


BASIS_READING_USAGE = ('usage: valor basis-reading <company> asc606|ifrs15|ifrs9 --first-year <FY> --method '
                       'full_retrospective|modified_retrospective|not_material --document <id> '
                       '--section "<section>" --quote "<text>" --reason "<text>"; '
                       'or: valor basis-reading <company> perimeter --first-year <FY> --name "<other>" '
                       '--document <id> --section "<section>" --quote "<text>" --reason "<text>"; '
                       'or: valor basis-reading remove <id>')


def cmd_basis_reading(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record what the skill read of an accounting-basis change in a stored filing (the
    quotation is checked against it), or remove a reading. No approval step, like an override: it is
    listed in the run and attacked by the interrogation."""
    rest = args.rest
    try:
        if rest and rest[0] == "remove":
            if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal() and len(rest[1]) <= 18):
                raise CliError("usage", "usage: valor basis-reading remove <id>")
            removed = remove_reading(ctx.store, int(rest[1]))
            _emit({**removed.as_row(), "next": "removed; the next `valor report-tables ... --run` no "
                                               "longer uses it"})
            return
        perimeter = len(rest) == 2 and rest[1] == PERIMETER
        given = (args.first_year, args.name if perimeter else args.method, args.document, args.section,
                 args.quote, args.reason)
        if len(rest) != 2 or any(v is None for v in given):
            raise CliError("usage", BASIS_READING_USAGE)
        company = _resolve_stored(ctx, rest[0])
        stored = _documents(ctx, company)
        sources = sources_of({"documents": document_entries(stored)})
        filed = next((d.filed for d in stored if document_id(d) == args.document), None)
        kind = realestate.kind_in(company)
        created = add_reading(ctx.store, sources, company_id=company.company_id, event=rest[1],
                              first_fiscal_year=args.first_year, method=args.method,
                              document=args.document, section=args.section, quote=args.quote,
                              reason=args.reason, filed=filed,
                              standard=company.accounting_standard or "us-gaap", name=args.name,
                              kind=kinds.record_kind(kind.kind, kind.candidate))
    except ReadingError as exc:
        raise CliError(exc.code, str(exc)) from exc
    ref = company.ticker or company.company_id
    _emit({**created.as_row(), "next": f"recorded; it takes effect at the next `valor report-tables {ref} "
                                       f"--run ...`; undo with `valor basis-reading remove {created.id}`"})


SHARE_COUNT_USAGE = ('usage: valor share-count <company> --pdf <path> --page <N> [--treasury-page <N>] '
                     '--ordinary <N> '
                     '--treasury <N> [--scale units|thousands|millions] '
                     '[--treasury-scale <s>] --as-of YYYY-MM-DD '
                     '--quote "<text>" [--quote ...] --reason "<text>" '
                     '[--url <address> [--published YYYY-MM-DD]]; '
                     'or: valor share-count remove <id>')


def _count_pdf_origin(url: str | None, published: str | None, today: date) -> tuple[str | None, str | None]:
    """The address and publication date given with ``--url`` and ``--published``, checked: an http(s)
    address, and a date that is not after today. A date with no address is refused (nothing to attach it
    to)."""
    if url is None:
        if published is not None:
            raise CliError("usage", "--published goes with --url: the address the PDF came from")
        return None, None
    if web_address(url) is None:
        raise CliError("usage", "--url is not an http or https address")
    parts = urlsplit(url)
    if parts.username is not None or parts.password is not None:
        raise CliError("usage", "--url carries a user name or password: leave them out")
    if published is not None:
        try:
            day = date.fromisoformat(published)
        except ValueError:
            raise CliError("usage", f"--published {published!r} is not a date YYYY-MM-DD") from None
        if day > today or published != day.isoformat():
            raise CliError("usage", f"--published {published!r} is not a past date written YYYY-MM-DD")
    return url, published


def _cover_of(company: Company, other: Company | None) -> dict[str, Any] | None:
    """The count on the cover of the company's filings, or of those of its cross-check."""
    for one in (company, other):
        cover = (one.detail or {}).get("cover_count") if one is not None else None
        if cover and cover.get("status") == "ok":
            return cover
    return None


def cmd_share_count(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record the official share count the skill read in a published annual report (every
    quotation is checked against the PDF page), or remove one. No approval step, like a basis reading."""
    rest = args.rest
    try:
        if rest and rest[0] == "remove":
            if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal() and len(rest[1]) <= 18):
                raise CliError("usage", "usage: valor share-count remove <id>")
            removed = remove_share_count(ctx.store, int(rest[1]))
            _emit({**removed.as_entry(), "next": "removed; the next `valor metrics` or `valor report-tables` "
                                                 "no longer uses it"})
            return
        given = (args.pdf, args.page, args.ordinary, args.treasury, args.as_of, args.quote, args.reason)
        if len(rest) != 1 or any(v is None for v in given):
            raise CliError("usage", SHARE_COUNT_USAGE)
        company = _resolve_stored(ctx, rest[0])
        today = market.now().astimezone(market.EXCHANGE_TZ).date()
        url, published = _count_pdf_origin(args.url, args.published, today)
        other = _linked(ctx, company)
        report: dict[str, str] = {}
        created = add_share_count(ctx.store, company_id=company.company_id, pdf=Path(args.pdf),
                                  page=args.page, ordinary=args.ordinary, treasury=args.treasury,
                                  as_of=args.as_of, quotes=args.quote, reason=args.reason,
                                  facts=_facts(ctx, company), today=today, url=url, published=published,
                                  folder=ctx.config.docs_dir / "pdf",
                                  own_companies=[other.company_id] if other is not None else [],
                                  report=report, treasury_page=args.treasury_page, scale=args.scale,
                                  treasury_scale=args.treasury_scale,
                                  cover=_cover_of(company, other))
    except ShareCountError as exc:
        raise CliError(exc.code, str(exc)) from exc
    _emit({**created.as_entry(), **report, "next": "recorded; it takes effect at the next `valor metrics` or "
                                         f"`valor report-tables`; undo with `valor share-count remove "
                                         f"{created.id}`"})


OWN_CASH_USAGE = ('usage: valor own-cash <company> --fiscal-year <Y> --amount <N> --scale '
                  '{units,thousands,millions,billions} --pdf <path> --page <N> --quote "<text>" '
                  '[--quote ...] --reason "<text>" [--url <address> [--published YYYY-MM-DD]]; '
                  'or: valor own-cash <company> remove <id>')


def cmd_own_cash(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record the part of a client-funds company's cash that is its own, as the company
    states it in a published annual report (every quotation is checked against the PDF page), or remove one.
    No approval step, like a share count."""
    rest = args.rest
    try:
        if len(rest) == 3 and rest[1] == "remove":
            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18):
                raise CliError("usage", OWN_CASH_USAGE)
            if any(v is not None for v in (args.fiscal_year, args.amount, args.scale, args.pdf, args.page,
                                           args.quote, args.reason, args.url, args.published)):
                raise CliError("usage", OWN_CASH_USAGE)
            company = _resolve_stored(ctx, rest[0])
            removed = remove_own_cash(ctx.store, company.company_id, int(rest[2]))
            _emit({**removed.as_entry(), "removed_at": removed.removed_at,
                   "next": "removed; the next `valor metrics` or `valor report-tables` no longer uses it"})
            return
        given = (args.fiscal_year, args.amount, args.scale, args.pdf, args.page, args.quote, args.reason)
        if len(rest) != 1 or any(v is None for v in given):
            raise CliError("usage", OWN_CASH_USAGE)
        company = _resolve_stored(ctx, rest[0])
        today = market.now().astimezone(market.EXCHANGE_TZ).date()
        url, published = _count_pdf_origin(args.url, args.published, today)
        other = _linked(ctx, company)
        report: dict[str, str] = {}
        created = add_own_cash(
            ctx.store, company_id=company.company_id, fiscal_year=args.fiscal_year, amount=args.amount,
            scale=args.scale, pdf=Path(args.pdf), page=args.page, quotes=args.quote, reason=args.reason,
            facts=_facts(ctx, company), today=today,
            basis_events=(company.detail or {}).get("basis_events", ()), url=url, published=published,
            folder=ctx.config.docs_dir / "pdf",
            own_companies=[other.company_id] if other is not None else [], report=report)
    except OwnCashError as exc:
        raise CliError(exc.code, str(exc)) from exc
    ref = company.ticker or company.company_id
    _emit({**created.as_entry(), **report,
           "next": "recorded; it takes effect at the next `valor metrics` or `valor report-tables`; undo "
                   f"with `valor own-cash {ref} remove {created.id}`"})


PRINTED_USAGE = ('usage: valor printed-measure <company> --measure <id> --fiscal-year <Y> '
                 '(--value <N> --page <N> | --at-most <N> --page <N> | --part "<N>@<page>[:<scale>]" ... | '
                 '--effect absent --page <N>) '
                 '[--scale {units,thousands,millions,billions}] [--effect raises|lowers] [--negative] '
                 '--pdf <path> '
                 '--quote "<text>" [...] --reason "<text>" [--definition "<text>" --definition-page <N>] '
                 '[--basis nta|nrv|ndv|assets_less_debt --appraiser "<name>"] [--holders parent|all] '
                 '[--later "<N>@<page>" --later-quote "<text>" --later-page <N> --later-until <year>] '
                 '[--unquantified <place>@<page>] [--group-quote "<text>" --group-page <N>] '
                 '[--currency <code>] [--url <address> [--published YYYY-MM-DD]]; '
                 'a figure read in a picture: --readings <folder> <folder> --cell "<row>|<column>" '
                 '[--sum-row|--sum-column|--ratio "<check>"] [--anchor "<row>|<column>=<line>"] in place '
                 'of --quote; '
                 'or: valor printed-measure <company> remove <id>')
# the options of the command that are arguments of ``add_printed_measure`` under the same name
PRINTED_OPTIONS = ("measure", "fiscal_year", "value", "at_most", "scale", "page", "effect", "currency",
                   "reason", "definition", "definition_page", "basis", "appraiser", "holders", "later",
                   "later_quote", "later_page", "later_until", "negative", "absent")

# the options of ``printed-measure`` that only a figure read in a picture takes
IMAGE_OPTIONS = ("readings", "cell", "sum_row", "sum_column", "ratio", "anchor")
IMAGE_SHARED = ("measure", "fiscal_year", "value", "scale", "page", "currency", "reason", "definition",
                "definition_page")
# what a figure read in a picture cannot take
NOT_OF_AN_IMAGE = ("at_most", "effect", "basis", "appraiser", "holders", "later", "later_quote",
                   "later_page", "later_until", "negative", "absent")


def cmd_image_table(config: Config, args: argparse.Namespace) -> None:
    """The pictures of a page and, with ``--image`` and ``--out``, the folder one blind reader gets."""
    try:
        if (args.image is None) != (args.out is None):
            raise CliError("usage", "--image and --out go together")
        if args.image is None:
            _emit({"page": args.page,
                   "pictures": [asdict(p) for p in page_pictures(Path(args.pdf), args.page)]})
            return
        _emit(scratch(Path(args.pdf), args.page, args.image, Path(args.out), config.data_dir))
    except (ImageError, TextError) as exc:
        raise CliError(exc.code, str(exc)) from exc


def cmd_image_return(config: Config, args: argparse.Namespace) -> None:
    """A blind reader's answer (stdin), saved as it came in its own folder."""
    try:
        _emit(save_return(Path(args.copy), sys.stdin.buffer.read(), args.model, config.data_dir))
    except ImageError as exc:
        raise CliError(exc.code, str(exc)) from exc


def cmd_printed_measure(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record a figure a company prints and no tag gives, read on a page of a filed document
    (every figure and quotation is checked against the PDF), or remove one."""
    rest = args.rest
    given = {name: getattr(args, name) for name in PRINTED_OPTIONS}
    answers = {name: value for name in qualifier_defs() if (value := getattr(args, name)) is not None}
    try:
        removing = len(rest) == 3 and rest[1] == "remove"
        if removing:
            others = (args.pdf, args.part, args.unquantified, args.quote, args.url, args.published,
                      args.group_quote, args.group_page,
                      *given.values(), *answers.values())
            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18) or any(
                    v is not None for v in others):
                raise CliError("usage", PRINTED_USAGE)
            company = _resolve_stored(ctx, rest[0])
            removed = remove_printed_measure(ctx.store, company.company_id, int(rest[2]))
            _emit({**removed.as_entry(), "removed_at": removed.removed_at,
                   "next": "removed; the next `valor metrics` or `valor report-tables` no longer uses it"})
            return
        image = [getattr(args, name) for name in IMAGE_OPTIONS]
        read = args.readings is not None
        # a figure of a picture has --readings and --cell in place of --quote, and none of what only the
        # text gives
        refused = ([args.quote, args.part, args.unquantified, args.group_quote, args.group_page,
                    *(given[n] for n in NOT_OF_AN_IMAGE)] if read else image)
        needed = (args.measure, args.fiscal_year, args.pdf, args.reason,
                  args.cell if read else args.quote)
        if len(rest) != 1 or any(v is None for v in needed) or any(v is not None for v in refused):
            raise CliError("usage", PRINTED_USAGE)
        company = _resolve_stored(ctx, rest[0])
        today = market.now().astimezone(market.EXCHANGE_TZ).date()
        url, published = _count_pdf_origin(args.url, args.published, today)
        other = _linked(ctx, company)
        currency = company.currency
        detail = company.detail or {}
        if other is not None and detail["sources"]["primary"] != _source_of(company).value:
            currency = other.currency or currency  # the analysis reads the other source: its currency
        report: dict[str, str] = {}
        kind = kind_in(company)
        if read:
            created = add_image_measure(
                ctx.store, company_id=company.company_id, pdf=Path(args.pdf), facts=_facts(ctx, company),
                today=today, reporting_currency=currency, basis_events=detail.get("basis_events", ()),
                url=url, published=published, folder=ctx.config.docs_dir / "pdf",
                own_companies=[other.company_id] if other is not None else [],
                report=report, data_dir=ctx.config.data_dir, readings=[Path(p) for p in args.readings],
                cell=args.cell, sum_rows=args.sum_row or (), sum_columns=args.sum_column or (),
                ratios=args.ratio or (), anchor=args.anchor, qualifiers=answers,
                kind=kinds.record_kind(kind.kind, kind.candidate),
                **{n: given[n] for n in IMAGE_SHARED})
        else:
            created = add_printed_measure(
                ctx.store, company_id=company.company_id, pdf=Path(args.pdf), quotes=args.quote,
                parts=args.part or (), unquantified=args.unquantified or (),
                group_quote=args.group_quote, group_page=args.group_page,
                facts=_facts(ctx, company), today=today, reporting_currency=currency,
                basis_events=detail.get("basis_events", ()), url=url, published=published,
                own_companies=[other.company_id] if other is not None else [],
                folder=ctx.config.docs_dir / "pdf", report=report,
                kind=kinds.record_kind(kind.kind, kind.candidate), qualifiers=answers, **given)
    except (PrintedMeasureError, ImageError, TextError) as exc:
        raise CliError(exc.code, str(exc)) from exc
    name = company.ticker or company.company_id
    g = Grid(_facts(ctx, company), raw=equity.grid_raw(detail))
    checks = cross_checks(created.as_entry(), g)
    warnings = entry_warnings(created, printed_measures_for(ctx.store, company.company_id), g)
    if minus := report.pop("minus", None):
        warnings = [*warnings, minus]
    _emit({**created.as_entry(), **report, **({"checks": checks} if checks else {}),
           **({"warnings": warnings} if warnings else {}),
           "next": "recorded; it takes effect at the next `valor metrics` or `valor report-tables`; undo "
                   f"with `valor printed-measure {name} remove {created.id}`"})


GROUP_PART_USAGE = ('usage: valor group-part <company> --name "<name>" --fiscal-year <Y> '
                    '--method market|appraised|stated|book --held consolidated|associate|financial|property '
                    '[--line noncurrent|liquid|current|unknown (financial) | '
                    'investment_property|plant|unknown (property)] '
                    '[--value <N>] [--shares <N> --price <N>] [--issued <N>] [--share <N>] --carrying <N> '
                    '[--less <N>] --page <N> [--scale <s>] [--currency <code>] --pdf <path> --quote "<text>" '
                    '[...] '
                    '--reason "<text>" [--definition "<text>" --definition-page <N>] '
                    '[--other-class "<text>" --other-class-page <N>]; a figure of another page or scale is '
                    '<N>@<page>[:<scale>] (a number of shares is in units: under another --scale one below '
                    '10,000,000 says <N>@<page>:thousands or :units) and a price in pence <N>@<page>:pence; '
                    'A consolidated part takes, instead of --carrying, --from <subsidiary> --share <N> '
                    '[--group-goodwill <N> | --created-by-group "<text>" --created-by-group-page <N>]. '
                    '--share is of the capital, not of the votes; a subsidiary held for sale whose debt, '
                    'cash and result have left the lines of the group is not taken with --from. The '
                    'own market value: --self --method market --shares <N> [--treasury <N>] --price <N> (or '
                    '--value <N>; --treasury 0 when the report prints that there are none), '
                    'with no --held nor --carrying. With --self or consolidated, '
                    '[--adjusted <N> --adjusted-name "<text>"]. For shares under two names, '
                    '--settled-by <pdf> --settled-quote "<text>" with either --issued <N>@<page> '
                    '--share <N>, or --settled-page <N> and no --issued. '
                    'or: valor group-part <company> lender none|material|unknown --pdf <path> --page <N> '
                    '--quote "<text>"; or: valor group-part <company> remove <id>')
GROUP_PART_OPTIONS = ("name", "method", "held", "line", "value", "shares", "price", "share", "carrying",
                      "less", "scale", "page", "currency", "definition", "definition_page", "other_class",
                      "other_class_page", "own", "issued", "treasury", "group_goodwill", "adjusted",
                      "adjusted_name", "created_by_group", "created_by_group_page", "settled_quote",
                      "settled_page")


def _financial(company: Company) -> str | None:
    """A bank or an insurer, candidate or accepted: the sum of the parts reads none of its figures."""
    kind = kind_in(company)
    return kinds.financial(kind.kind, kind.candidate)


def _how_to_undo_kind(company: Company) -> str:
    """The way out of a refusal for being a bank or an insurer. Only an ESEF company is named one: by LEI."""
    return (f"If it is neither, say so with `valor fetch {company.lei or company.company_id} --kind general "
            '--kind-reason "why"`')


def _subsidiary(ctx: Context, ref: str, fiscal_year: int) -> parts.Sub:
    """The stored subsidiary of a consolidated part: its name, its currency and the close of its accounts
    of the year."""
    try:
        stored = _resolve_stored(ctx, ref)
        parts.check_filer(stored)  # before any stale_data
        if _financial(stored):
            code = "group_part_from_financial"  # accepted by its check: it still gives nothing to a parent
            try:
                _figures(ctx, ref)
            except CliError as exc:
                if exc.code == "stale_data":  # that comes first, and says itself what to do
                    raise
                code = exc.code  # a candidate with something missing
            raise CliError(code, (
                f"{stored.name} is a bank or an insurer: its accounts give no figure to its parent, so "
                "--from does not read them. Record the part by hand, without --from, with its market value, "
                "appraisal or book value; a subsidiary the group consolidates has no such form yet: record "
                f"nothing and it stays in the rest, at its book value. {_how_to_undo_kind(stored)}"))
        found = _analysable(ctx, ref)
    except CliError as exc:
        if exc.code != "not_fetched":
            raise
        raise CliError("group_part_from_not_stored",
                       f"fetch {ref} first: --from reads its accounts") from exc
    grid = Grid(_facts(ctx, found), (found.detail or {}).get("basis_events", ()))
    signs = (found.detail or {}).get("balance_signs", {}).get(str(fiscal_year), {})
    return parts.Sub(found.company_id, found.currency, grid.period_end(fiscal_year), found.name, grid, signs)


def cmd_group_part(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record a part of the sum of the parts, the answer about lenders, or remove a part."""
    rest = args.rest
    given = {name: getattr(args, name) for name in GROUP_PART_OPTIONS}
    try:
        company = _resolve_stored(ctx, rest[0])
        if len(rest) == 3 and rest[1] == "remove":
            if not (rest[2].isascii() and rest[2].isdecimal() and len(rest[2]) <= 18):
                raise CliError("usage", GROUP_PART_USAGE)
            removed = parts.remove_group_part(ctx.store, company.company_id, int(rest[2]))
            _emit({**removed.as_entry(), "removed_at": removed.removed_at})
            return
        parts.check_filer(company)
        # figures of an older mapping would be read against this chart; a candidate bank or insurer records
        # no part, and one its check accepts has none either (``parts._check_kind``)
        company = _figures(ctx, rest[0], compares=False)
        kind = realestate.kind_in(company)
        other = _linked(ctx, company)
        linked = [other.company_id] if other is not None else []
        if len(rest) == 3 and rest[1] == "lender":
            if args.pdf is None or args.page is None or args.quote is None or len(args.quote) != 1:
                raise CliError("usage", GROUP_PART_USAGE)
            _emit(parts.set_lender(ctx.store, company_id=company.company_id, answer=rest[2],
                                   pdf=Path(args.pdf), page=args.page, quote=args.quote[0], kind=kind,
                                   own_companies=linked))
            return
        needed = (args.fiscal_year, args.pdf, args.quote, args.reason)
        if len(rest) != 1 or any(v is None for v in needed):
            raise CliError("usage", GROUP_PART_USAGE)
        detail = company.detail or {}
        given["name"] = args.name or (company.name if args.own else None)  # the own value bears its name
        subsidiary = (None if args.from_company is None
                      else _subsidiary(ctx, args.from_company, args.fiscal_year))
        # those already taken out whole: what they hold leaves less room in the lines of the group
        taken = {p.from_company: _subsidiary(ctx, p.from_company, p.fiscal_year)
                 for p in parts.group_parts_for(ctx.store, company.company_id)
                 if not args.own and p.fiscal_year == args.fiscal_year and p.from_company is not None
                 and p.method in parts.VALUED}
        created = parts.add_group_part(
            ctx.store, company_id=company.company_id, fiscal_year=args.fiscal_year, pdf=Path(args.pdf),
            quotes=args.quote, reason=args.reason, kind=kind, reporting_currency=company.currency,
            grid=Grid(_facts(ctx, company), detail.get("basis_events", ())),
            signs=detail.get("balance_signs", {}).get(str(args.fiscal_year), {}), own_companies=linked,
            sub=subsidiary, taken=taken, **given,
            settled_by=None if args.settled_by is None else Path(args.settled_by))
    except parts.PartError as exc:
        raise CliError(exc.code, str(exc)) from exc
    name = company.ticker or company.company_id
    _emit({**created.as_entry(), "next": "recorded; `valor report-tables` uses it; undo with "
                                         f"`valor group-part {name} remove {created.id}`"})


def _override_row(o: Override, effect: dict[str, Any] | None = None) -> dict[str, Any]:
    row = dict(o.__dict__)
    row["from_period"], row["to_period"] = str(o.from_period), str(o.to_period)
    return {**row, **(effect or {})}


def cmd_status(ctx: Context, args: argparse.Namespace) -> None:
    rows = []
    for c in ctx.store.companies():
        # only the years some filing reports: `fetch --years 12` pads a short history with empty ones
        years = sorted({f.fiscal_year for f in ctx.store.facts(c.company_id)
                        if f.reason != NO_FILING_FOR_YEAR})
        rows.append({"company_id": c.company_id, "name": c.name, "ticker": c.ticker,
                     "currency": c.currency, "fiscal_years": years, "fetched_on": c.fetched_on})
    _emit({"companies": rows})


_PLAIN_DECIMAL = re.compile(r"[+-]?[0-9]+(\.[0-9]+)?")  # ASCII digits only: no exponent, no "_"
_MAX_FIGURE_CHARS = 24  # a share price or a ratio never needs more


def _decimal_arg(text: str, option: str) -> Decimal:
    text = text.strip()
    if len(text) > _MAX_FIGURE_CHARS:
        raise CliError("usage", f"{option} is too long to be a price or a ratio")
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise CliError("usage", f"{option} must be a number, not {text!r}") from None
    if not value.is_finite():  # Infinity would poison every ratio that divides by the price
        raise CliError("usage", f"{option} must be a finite number, not {text!r}")
    if not _PLAIN_DECIMAL.fullmatch(text):  # 1e999999999 would hang or overflow downstream
        raise CliError("usage", f"{option} must be a plain decimal (digits and one point), "
                                f"not {text!r}")
    return value


def _inferred_note(inference: str) -> str:
    return (f" The date was INFERRED ({inference}): check that day really was a trading day (a "
            "holiday is possible) before trusting it, and use the date of the close you read.")


def _hand_price_to_keep(ctx: Context, company: Company, decision: market.Decision,
                        adr: Decimal | None) -> QuoteRow | None:
    """The stored price Josemi gave, when a fetch that gives no price would hide it. A disagreement is stored,
    and so is a fetch run with another ADS ratio: the price per ordinary share was made with the old one."""
    previous = ctx.store.latest_quote(company.company_id)
    if (decision.price is None and decision.status in ("single_source", "unavailable")
            and previous is not None and previous.status == "manual" and previous.price is not None
            and previous.price_date and (adr is None or adr == previous.adr_ratio)):
        return previous
    return None


def _contradicted(kept: QuoteRow, figure: dict[str, Any] | None) -> str | None:
    """By how much the kept price differs from the figure of the source for its own day, when it is more
    than a confirmation would accept."""
    if figure is None:
        return None
    ratio = kept.adr_ratio or Decimal(1)
    decision, check = market.confirm_by_hand(
        kept.price * ratio, date.fromisoformat(kept.price_date), kept.currency, "the stored price", figure,
        kept.adr_ratio)
    return f"{Decimal(check['gap']) * 100:.1f}" if decision.status == "disagree" else None


def _keep_hand_price(ctx: Context, company: Company, kept: QuoteRow, decision: market.Decision,
                     detail: dict[str, Any], stamp: datetime) -> dict[str, Any]:
    """The answer of a fetch that leaves Josemi's price in place: his quote, since which date it is, and what
    to do. A new figure of Alpha Vantage is stored with his price, so that the next --price is compared with
    it."""
    figures = market.figures_by_session(kept.detail)
    seen = detail["sources"].get("alphavantage")
    if seen and figures.get(seen["price_date"]) != seen:
        figures[seen["price_date"]] = seen
        given_at = kept.detail.get("given_at") or kept.fetched_at
        row = replace(kept, fetched_at=stamp.isoformat(timespec="microseconds"),
                      detail={**kept.detail, "figures": figures, "given_at": given_at})
        ctx.store.add_quote(row)  # quotes are never updated: a new row, that says when the price was given
        kept = row
    kept = replace(kept, fetched_at=kept.detail.get("given_at") or kept.fetched_at)
    when = date.fromisoformat(kept.price_date)
    today = stamp.astimezone(market.EXCHANGE_TZ).date()
    newer = max((day for day in figures if day > kept.price_date), default=None)
    later = newer is not None or market.later_sessions(when, today)
    if later:
        hint = (f"kept: Josemi's price of {kept.price_date} stays, as this fetch gave none; later sessions "
                f"exist, so every valuation is at the price of {kept.price_date}, not at today's (weekdays "
                "before today are counted; holidays are not known). Ask Josemi for a newer close and its "
                f"date: valor quote {company.ticker} --price <close Josemi gives> "
                f"--date {newer or '<its date>'} --currency <its currency> --source \"<where he read it>\""
                + (f" --adr-ratio {kept.adr_ratio:f}" if kept.adr_ratio else ""))
        if newer and figures[newer].get("date_inferred"):
            hint += _inferred_note(figures[newer]["date_inference"])
    else:
        hint = (f"kept: Josemi's price of {kept.price_date} is stored and this fetch gave no price for a "
                "later session, so it is not stored over it")
    if not (kept.detail.get("confirmation") or {}).get("checked_against"):
        hint += " (it is his own reading, not checked against Alpha Vantage)"
    gap = _contradicted(kept, figures.get(kept.price_date))
    if gap:
        hint += (f". WARNING: it differs from Alpha Vantage's close of {kept.price_date} by {gap} %: ask "
                 "Josemi to check it and to give that close again with --price (the figure is not repeated)")
    return {"company": company.name, "reporting_currency": company.currency, "quote": asdict(kept),
            "kept": {"price_date": kept.price_date, "days_old": (today - when).days,
                     "later_sessions": later, "disagrees_with_source": gap is not None,
                     "fetch_status": decision.status, "errors": detail["errors"], "notes": detail["notes"]},
            "hint": hint}


def _quote_hint(company: Company, decision: market.Decision, detail: dict[str, Any],
                check: dict[str, Any], adr: Decimal | None) -> str | None:
    """What to do next. It never repeats Alpha Vantage's figure: to confirm a price is to read it
    somewhere else, not to copy it."""
    seen = detail["sources"].get("alphavantage")
    if decision.status == "single_source" and seen:
        hint = (f"one source only, so no quote yet: Alpha Vantage gave the {seen['price_kind']} of "
                f"{seen['price_date']} ({seen['currency']}); the figure is not repeated here on "
                "purpose. Ask Josemi for that day's close, in the currency of the company's own exchange "
                "(a US symbol of the same name may be another company): the session never types a close "
                "it read itself. If he gives it: "
                f"valor quote {company.ticker} --price <close Josemi gives> --date {seen['price_date']} "
                f"--currency <its currency> --source \"<where he read it>\""
                + (f" --adr-ratio {adr:f}" if adr else "")
                + ". If he gives none (or no one can be asked) there is no quote and every figure that "
                  "needs the price is «no lo sé»")
        if seen.get("date_inferred"):
            hint += _inferred_note(seen["date_inference"])
        return hint + "".join(f" ({note})" for note in detail["notes"])
    if decision.status == "disagree" and check:
        gap = Decimal(check["gap"]) * 100
        hint = (f"what you typed differs from Alpha Vantage's close of that day by {gap:.1f} %: check "
                "that you read the close of that day (not today's intraday price) in the same "
                "currency, then repeat the command; Alpha Vantage's figure stays stored")
        if check.get("date_inferred"):
            hint += _inferred_note("the weekday before Alpha Vantage's latest trading day")
        return hint
    if decision.status == "unavailable":
        return (f"no source answered ({decision.reason}): Ask Josemi for the close and its date; the session "
                "never types a close it read itself. Without his close there is no quote and every figure "
                "that needs the price is «no lo sé»")
    if decision.status == "manual" and check.get("date_inferred") and check.get("checked_against"):
        return ("checked against an INFERRED date (Alpha Vantage did not date its previous close): "
                "make sure that day was a trading day (a holiday is possible); otherwise treat the "
                "price as not confirmed")
    if decision.status == "manual" and check.get("checked_against") is None:
        return (f"stored as your own reading, not checked against Alpha Vantage ({check['why']}): "
                "it is a price of yours, not a confirmed quote")
    return None


def _ecb_fetcher(ctx: Context, today: date) -> CachedFetcher:
    """The ECB data API needs no key: it is asked with its own User-Agent, not the SEC's (the global
    check of the contact address still runs once in ``main``). The cache's day is the command's."""
    return CachedFetcher(ctx.config.cache_dir, user_agent=fx.USER_AGENT,
                         offline=ctx.config.offline, today=lambda: today)


def cmd_fx(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: fetch the ECB daily series of the currencies and store them."""
    today = market.now().astimezone(market.EXCHANGE_TZ).date()  # the one clock of this command
    try:
        start = date.fromisoformat(args.start) if args.start else fx.default_start(today)
    except ValueError:
        raise CliError("usage", f"--from must be YYYY-MM-DD, not {args.start!r}") from None
    if start > today:
        raise CliError("usage", f"--from {start.isoformat()} is in the future")
    codes = list(dict.fromkeys(c.upper() for c in args.currencies))
    for code in codes:  # before any request: a typo must not leave half the list stored
        if not fx.CURRENCY_CODE.fullmatch(code):
            raise CliError("usage", f"{code!r} is not a three-letter currency code")
    fetcher, results, failed, refused = _ecb_fetcher(ctx, today), [], False, False
    for currency in codes:
        if refused:  # the source said no: the rest are not asked, and the output says so
            results.append({"currency": currency, "error": "source_unavailable:skipped after the "
                                                           "source refused an earlier request"})
            continue
        try:
            stored = fx.fetch_fx(fetcher, ctx.store, currency, start, today.isoformat())
        except fx.FxError as exc:
            results.append({"currency": currency, "error": str(exc)})
            failed = True
            refused = isinstance(exc, fx.FxRefused)
            continue
        window = (today - start).days
        if stored.rows == 0 and currency != "EUR" and window > fx.STALE_DAYS:
            # a window longer than a week always holds a publication: an empty answer is an outage
            results.append({"currency": currency, "error": "source_unavailable:empty answer from "
                                                           f"the ECB for a window of {window} days"})
            failed = True
            continue
        rows = ctx.store.fx_rates(currency)
        results.append({"currency": currency, "rows": len(rows),
                        "first": rows[0][0].isoformat() if rows else None,
                        "last": rows[-1][0].isoformat() if rows else None,
                        "revised": [{"date": d.isoformat(), "old": f"{o:f}", "new": f"{n:f}"}
                                    for d, o, n in stored.revised]})
    if failed:
        raise CliError("fx_failed", "some currencies could not be fetched: "
                       + ", ".join(r["currency"] for r in results if "error" in r),
                       currencies=results)
    _emit({"currencies": results})


def cmd_quote(ctx: Context, args: argparse.Namespace) -> None:
    """Write command. Without --price: ask Alpha Vantage for the close of the last completed session
    and store it UNCHECKED (one source is not a quote), never over a price Josemi gave. With --price:
    Josemi's own reading of that close on an independent source, compared with the stored Alpha Vantage
    figure; if they agree it is the quote. The read commands only read the latest stored quote."""
    company = _resolve_stored(ctx, args.company)
    adr = _decimal_arg(args.adr_ratio, "--adr-ratio") if args.adr_ratio is not None else None
    stamp = market.now()
    check: dict[str, Any] = {}
    if args.price is None and any(v is not None for v in (args.date, args.currency, args.source)):
        raise CliError("usage", "--date, --currency and --source only go with --price (the close "
                                "you read on an independent source)")
    try:
        if args.price is not None:
            absent = [o for o, v in (("--date", args.date), ("--currency", args.currency),
                                     ("--source", args.source)) if not v]
            if absent:
                raise CliError("usage", "a price given by hand also needs " + ", ".join(absent)
                               + " (--source is where you read it)")
            try:
                when = date.fromisoformat(args.date)
            except ValueError:
                raise CliError("usage", f"--date must be YYYY-MM-DD, not {args.date!r}") from None
            if when > stamp.astimezone(market.EXCHANGE_TZ).date():
                raise CliError("usage", f"--date {args.date} is in the future")
            if re.sub(r"[^a-z]", "", args.source.lower()).find("alphavantage") >= 0:
                raise CliError("usage", "Alpha Vantage is the source already stored: name an "
                                        "independent one (Google Finance, your broker...)")
            previous = ctx.store.latest_quote(company.company_id)
            if (previous and previous.status in ("single_source", "disagree", "unavailable", "manual")
                    and previous.adr_ratio is not None and adr != previous.adr_ratio):
                raise CliError("usage", f"the previous step asked for --adr-ratio "
                                        f"{previous.adr_ratio:f}: repeat it here (the close you read "
                                        "is per ADS, and the price must be per ordinary share); "
                                        "to change the ratio, run the first step again with it")
            figures = market.figures_by_session(previous.detail) if previous else {}
            # the figure of the session typed; without one, the last, which says it is of another day
            seen = figures.get(when.isoformat()) or (figures[max(figures)] if figures else None)
            sources = dict(previous.detail.get("sources") or {}) if previous else {}
            if seen:
                sources["alphavantage"] = seen
            decision, check = market.confirm_by_hand(
                _decimal_arg(args.price, "--price"), when, args.currency, args.source, seen, adr)
            detail: dict[str, Any] = {"reason": decision.reason, "errors": {}, "notes": [],
                                      "sources": sources, "given_by": "Josemi",
                                      "confirmation": check, **({"figures": figures} if figures else {})}
        else:
            if not company.ticker:
                raise CliError("no_ticker", f"{company.name} has no ticker to ask the source")
            decision, detail = market.fetch_quote(
                company.ticker, ctx.config.alpha_vantage_key, adr_ratio=adr,
                offline=ctx.config.offline, at=stamp)
    except market.QuoteError as exc:
        raise CliError("usage", str(exc)) from exc
    if args.price is None and (kept := _hand_price_to_keep(ctx, company, decision, adr)) is not None:
        _emit(_keep_hand_price(ctx, company, kept, decision, detail, stamp))
        return
    if args.price is None and (previous := ctx.store.latest_quote(company.company_id)):
        figures = market.figures_by_session(previous.detail)
        figures |= market.figures_by_session(detail)
        if figures:  # carried on, so that an earlier day typed again is still compared with its own figure
            detail["figures"] = figures
    # microseconds: two runs within one second must not collide on the (company, fetched_at) key
    row = QuoteRow(
        company.company_id, stamp.isoformat(timespec="microseconds"), decision.status,
        decision.price, decision.currency,
        decision.price_date.isoformat() if decision.price_date else None,
        decision.adr_ratio or adr,  # kept even without a price: the next step must repeat it
        detail)
    ctx.store.add_quote(row)
    out: dict[str, Any] = {"company": company.name, "reporting_currency": company.currency,
                           "quote": asdict(row)}
    hint = _quote_hint(company, decision, detail, check, adr)
    if hint:
        out["hint"] = hint
    _emit(out)


def _fx_book(ctx: Context, company: Company, quote: QuoteRow | None) -> fx.FxBook:
    wanted = {company.currency, quote.currency if quote else None} - {None}
    return fx.FxBook.load(ctx.store, sorted(c for c in wanted if c))


def cmd_metrics(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: every metric of the spec from the stored facts and the latest stored quote."""
    company = _figures(ctx, args.company)
    facts = _facts(ctx, company)
    quote = ctx.store.latest_quote(company.company_id)
    today = market.now().astimezone(market.EXCHANGE_TZ).date()
    try:
        answer = analyse(company, facts, quote, _fx_book(ctx, company, quote), years=args.years,
                         today=today, fcf_window=args.fcf_window, lynch=args.lynch,
                         cost_of_capital=_decimal_arg(args.cost_of_capital, "--cost-of-capital"))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc
    _emit(_only(answer, args.only))


def cmd_latest(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the latest interim period of a fetched company, from stored data only."""
    company = _figures(ctx, args.company, compares=False)
    annual = _facts(ctx, company)
    interim = _facts(ctx, company, interim=True)
    quote = ctx.store.latest_quote(company.company_id)
    try:
        _emit(latest(company, annual, interim, quote, _fx_book(ctx, company, quote), ctx.chart,
                     ctx.mapping_for(company), today=market.now().astimezone(market.EXCHANGE_TZ).date()))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


def _entry(ctx: Context, company: Company) -> Entry:
    quote = ctx.store.latest_quote(company.company_id)
    return Entry(company, _facts(ctx, company), quote,
                 _fx_book(ctx, company, quote))


def _peers(ctx: Context, own: Company, refs: Sequence[str]) -> tuple[list[Entry], list[dict[str, str]]]:
    """The peers that are in the store and, for the others, the reason they are not covered. A peer
    that is the company itself or is named twice is a duplicate; a ref given twice is listed once."""
    entries: list[Entry] = []
    not_covered: list[dict[str, str]] = []
    seen = {own.company_id}
    for ref in refs:
        try:
            peer = _figures(ctx, ref)
        except CliError as exc:
            if exc.code == "ambiguous":  # a question for the user (exit code 2), not a gap
                raise
            if all(n["company"] != ref for n in not_covered):
                not_covered.append({"company": ref, "reason": f"{exc.code}: {exc}"})
            continue
        if peer.company_id in seen:
            not_covered.append({"company": ref, "reason": "duplicate"})
            continue
        seen.add(peer.company_id)
        entries.append(_entry(ctx, peer))
    return entries, not_covered


def cmd_compare(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the company and its peers side by side, from stored data only. A peer that
    was never fetched (or that no stored data covers) appears as not covered, with the reason."""
    own = _figures(ctx, args.company)
    peers, not_covered = _peers(ctx, own, args.peers)
    today = market.now().astimezone(market.EXCHANGE_TZ).date()
    try:
        _emit(compare([_entry(ctx, own), *peers], not_covered, today=today))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


def _min_revenue(args: argparse.Namespace) -> Decimal:
    minimum = _decimal_arg(args.min_revenue_eur, "--min-revenue-eur")
    if minimum <= 0:
        raise CliError("usage", f"--min-revenue-eur must be above zero, not {args.min_revenue_eur!r}")
    return minimum


def cmd_graham(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: the seven defensive criteria of Graham from the stored figures, quote and
    exchange rates. It never touches the network."""
    company = _figures(ctx, args.company)
    minimum = _min_revenue(args)
    facts = _facts(ctx, company)
    quote = ctx.store.latest_quote(company.company_id)
    today = market.now().astimezone(market.EXCHANGE_TZ).date()
    try:
        _emit(graham(company, facts, quote, _fx_book(ctx, company, quote), today=today,
                     min_revenue_eur=minimum))
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc


def _kind_judgement(kind: Kind) -> list[dict[str, Any]]:
    """The kind a person answered, as the judgement of the run (spec of real estate, B3): its id is 1."""
    if not kind.set_by_hand:
        return []
    return [{"id": 1, "kind": kind.kind, "also": kind.also, **kind.set_by_hand, "evidence": kind.evidence}]


def _measure_judgement(record: PrintedMeasure, kind: str) -> dict[str, Any]:
    """A record as the auditors read it in the run: with the group it is asked by, what it is called and,
    where the name could be read two ways, what it holds."""
    definition = catalogue()[record.measure]
    return {**record.as_entry(), "group": group_of(definition, kind), "label_es": definition.label_es,
            "unit": definition.unit, **({"scope": definition.scope} if definition.scope else {})}


def _part_judgement(record: parts.GroupPart, lender: dict[str, Any] | None) -> dict[str, Any]:
    """A part as the auditors read it in the run: with the passage of the answer about lenders."""
    passage = ({} if lender is None
               else {"lender_passage": {k: lender[k] for k in ("quote", "page", "pdf_sha256", "pdf_path")}})
    return {**record.as_entry(), **passage}


def _grid(ctx: Context, company: Company) -> Grid:
    detail = company.detail or {}
    return Grid(_facts(ctx, company), detail.get("basis_events", ()), standard=company.accounting_standard,
                kind=kind_in(company), printed=detail.get("printed_measures", {}),
                raw=detail.get("real_estate"))


def _parts_block(ctx: Context, company: Company, analysis: dict[str, Any],
                 records: Sequence[parts.GroupPart]) -> dict[str, Any] | None:
    """The sum of the parts of the latest year, or ``None``: the block of ``metrics.parts``, with what only
    the records say (the parts whose shares no row was checked for, the answer on lending)."""
    y = max(analysis["fiscal_years"])
    used = [r for r in records if r.fiscal_year == y]
    if not used:
        return None
    subs = {ref: None if _financial(_resolve_stored(ctx, ref)) else _grid(ctx, _analysable(ctx, ref))
            for ref in sorted({r.from_company for r in used if r.from_company})}
    currency = analysis["currency"]
    fx_book = fx.FxBook.load(ctx.store, sorted({currency, *(r.currency for r in used)}))
    sub_signs = {ref: (_resolve_stored(ctx, ref).detail or {}).get("balance_signs", {}).get(str(y), {})
                 for ref in subs}
    block = parts_metrics.compute(
        _grid(ctx, company), y, [r.as_entry() for r in used], subs, fx_book, currency,
        signs=(company.detail or {}).get("balance_signs", {}).get(str(y), {}), sub_signs=sub_signs,
        financial=_financial(company))
    if block is None:
        return None
    lender = parts.lender_for(ctx.store, company.company_id)
    return {**block, "unchecked": [r.name for r in used if parts.names_unchecked(r)],
            "lender": lender["answer"] if lender else None}


def cmd_report_tables(ctx: Context, args: argparse.Namespace) -> None:
    """Read command: every table of the report as Markdown, from the same calls as ``metrics``,
    ``graham``, ``latest`` and ``compare``, so that the note can be checked against it."""
    company = _figures(ctx, args.company)
    minimum = _min_revenue(args)
    main_entry = _entry(ctx, company)
    kind = kind_in(company)
    if kind.candidate:  # nothing is written until a person has said what the company is
        raise CliError("kind_undecided", kind_candidate_sentence(kind.evidence, kind.candidate))
    kept_params = _kept_params(args, company)
    interim = _facts(ctx, company, interim=True)
    peers, not_covered = _peers(ctx, company, args.peers)
    today = market.now().astimezone(market.EXCHANGE_TZ).date()
    try:
        analysis = analyse(company, main_entry.facts, main_entry.quote, main_entry.fx,
                           years=args.years, today=today, fcf_window=args.fcf_window,
                           lynch=args.lynch)
        defensive = graham(company, main_entry.facts, main_entry.quote, main_entry.fx, today=today,
                           min_revenue_eur=minimum)
        recent = latest(company, main_entry.facts, interim, main_entry.quote, main_entry.fx,
                        ctx.chart, ctx.mapping_for(company), today=today)
        comparison = (compare([main_entry, *peers], not_covered, today=today)
                      if args.peers else None)
    except AnalysisError as exc:
        raise CliError(exc.code, str(exc)) from exc
    accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))
    # a property company's tagged debt is in no table, reference or restatement
    accounts = without_tagged_debt(accounts, kind, (company.detail or {}).get("printed_measures", {}))
    accounts = without_sales_lines(accounts, kind)  # an insurer's revenue is in the table of the insurer
    accounts = bank_accounts(accounts, analysis)
    readings = [r.as_entry() for r in that_count(company, readings_for(ctx.store, company.company_id))]
    asc606 = next((r for r in readings if r["event"] == "asc606"), None)
    if asc606 is not None:  # the ASC 606 line of the tables says what the skill read
        analysis["asc606"] = accounts["asc606"] = asc606
    # which basis notes the tables carry: the standard's, with the register and the readings (Plan 5)
    analysis["basis"] = accounts["basis"] = {
        "standard": company.accounting_standard or "us-gaap",
        "events": list((company.detail or {}).get("basis_events", ())),
        "readings": readings_by_event(readings)}
    every_part = parts.group_parts_for(ctx.store, company.company_id, include_removed=True)
    active = [r for r in every_part if r.removed_at is None]
    if block := _parts_block(ctx, company, analysis, active):
        analysis["parts"] = block
    # those of the year of the table: a judgement of the run, and their PDF a source; every other record,
    # removed or left out of the table, is kept apart: an answer already judged may stand on it
    group_parts = [r for r in active if block and r.fiscal_year == block["fiscal_year"]]
    gone_parts = [r for r in every_part if r not in group_parts]
    lender = parts.lender_for(ctx.store, company.company_id) if group_parts or gone_parts else None
    # the subsidiaries of all of them: their filings are sources, and their overrides and the debt and leases
    # recorded for them, which the sum reads, are judgements as those of the company
    subsidiaries = [_resolve_stored(ctx, ref) for ref in sorted(
        {r.from_company for r in (*group_parts, *gone_parts) if r.from_company})]
    listed_apart = {company.company_id, *(peer.company.company_id for peer in peers)}
    # what a bank or an insurer had recorded or overridden is in no figure: of it, only the filings are kept
    read = [sub for sub in subsidiaries if not _financial(sub)]
    read_ids = {sub.company_id for sub in read}
    in_force = sorted(
        [*_overrides_in_force(ctx, company, [*main_entry.facts, *interim]),
         *(row for peer in peers for row in _overrides_in_force(ctx, peer.company, peer.facts)),
         *(row for sub in read if sub.company_id not in listed_apart
           for row in _overrides_in_force(ctx, sub, _facts(ctx, sub)))],
        key=lambda row: row["id"])  # the figures of the peers' table carry theirs too
    counts = sorted(  # the count of a competitor gives its shares in the table: a judgement of the run too
        [*share_counts_for(ctx.store, company.company_id),
         *(c for peer in peers for c in share_counts_for(ctx.store, peer.company.company_id))],
        key=lambda c: c.id)
    owns = own_cash_for(ctx.store, company.company_id)  # the main company's, not a peer's
    records = printed_measures_for(ctx.store, company.company_id, include_removed=True)
    # any company but a property one can quote its debt and its leases alone
    every = kinds.spec(kind.kind).all_records
    record_kind = kinds.record_kind(kind.kind, kind.candidate)  # its groups are those the auditors ask by
    printed = [r for r in records if r.active and (every or r.measure in GENERAL_MEASURES)]
    theirs = [(sub.name, r) for sub in subsidiaries
              for r in printed_measures_for(ctx.store, sub.company_id, include_removed=True)
              if r.measure in GENERAL_MEASURES]
    their_printed = [(name, r) for name, r in theirs
                     if r.company_id in read_ids
                     and r.active and block and r.fiscal_year == block["fiscal_year"]]
    documents = document_entries(_documents(ctx, company))
    # the filings of the subsidiaries of the parts, removed ones too: a source the auditors have and the note
    # can cite (before the PDFs below, so that one the store holds keeps its text)
    listed = {d["id"] for d in documents}
    for sub in subsidiaries:
        for found in document_entries(_documents(ctx, sub)):
            if found["id"] not in listed:
                listed.add(found["id"])
                documents.append(found)
    # the other PDFs a part cites: the one that settles its number of shares and that of the lenders
    others = [r.settled_by["pdf_sha256"] for r in group_parts if r.settled_by]
    if group_parts and lender:
        others.append(lender["pdf_sha256"])
    others += [r.pdf_sha256 for _, r in their_printed]
    documents = _with_count_pdfs(documents, [*counts, *owns, *printed, *group_parts])
    documents = _with_count_pdfs(documents, [SimpleNamespace(pdf_sha256=digest) for digest in others])
    made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
    identity = _identity(ctx, company, analysis["fiscal_years"])
    made.update(identity_tables(without_tagged_identity(identity, kind), kind))
    tables = with_sources(made, documents, [])  # without a run there are no snapshots to list
    run_path = None
    if args.run:
        path = run_path = Path(args.run)
        path.parent.mkdir(parents=True, exist_ok=True)
        with locked(path):  # a `valor snapshot` at the same time must not lose its entry
            _guard_run_path(path, company)
            kept = snapshots_of(path)
            references = build_references(analysis, accounts, defensive, recent)
            parts_shown = _parts_shown(_guard_run_path(path, company), references)
            tables = with_sources(made, documents, kept)
            made_run = build_run(
                company=company.name, ticker=company.ticker, company_id=company.company_id,
                as_of=today.isoformat(),
                params={"years": args.years, "peers": list(args.peers), "fcf_window": args.fcf_window,
                        "lynch": args.lynch, "min_revenue_eur": format(minimum, "f")},
                order=list(tables), tables=tables,
                references=references, parts_shown=parts_shown,
                documents=documents, snapshots=kept,
                engine=f"valor {__version__}; chart {ctx.chart.version}; "
                       f"mapping {ctx.mapping_for(company).version}",
                judgements={"overrides": in_force, "restatements": restated_figures(accounts),
                            "basis_readings": readings,
                            "share_counts": [c.as_entry() for c in counts],
                            "own_cash": [o.as_entry() for o in owns],
                            "company_kind": _kind_judgement(kind),
                            "printed_measures": [
                                *(_measure_judgement(r, record_kind) for r in printed),
                                *({**_measure_judgement(r, record_kind), "company": name}
                                  for name, r in their_printed)],
                            "group_parts": [{**_part_judgement(r, lender), "lender": block["lender"]}
                                            for r in group_parts]},
                kind=kind.as_dict() if not kinds.spec(kind.kind).plain or kind.set_by_hand else None,
                removed_measures=[
                    *(_measure_judgement(r, record_kind) for r in records if r not in printed),
                    *({**_measure_judgement(r, record_kind), "company": name} for name, r in theirs
                      if (name, r) not in their_printed)],
                removed_group_parts=[_part_judgement(r, lender) for r in gone_parts],
                financial=sorted({found.company_id for found in (
                    company, *(_stored(ctx.store, ref) for ref in args.peers), *subsidiaries)
                    if found is not None and _financial(found)}),
                conditions=sorted(conditions(company.detail, _facts(ctx, company))),
                removed_share_counts=[
                    {"id": c.id, "cross_check": c.reference}
                    for c in share_counts_for(ctx.store, company.company_id, include_removed=True)
                    if not c.active and c.reference["basis"] == DILUTED_BASIS])
            ids = {e["id"] for e in (*documents, *kept)}
            if names := {i: name for i, name in source_names_of(path).items() if i in ids}:
                made_run["source_names"] = names
            write_json(path, made_run)
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
                           "markdown": "\n\n".join(tables.values()),
                           "legend": legend_entries(tables.values())}
    if not recent["available"]:
        out["latest_note"] = recent["note"]
    if run_path is not None:
        out["run"] = str(run_path)
    if kept_params:
        out["kept_from_run"] = kept_params
    _emit(out)


# The choices of step 5 that a new `report-tables --run` over the same run keeps when they are not given
# again: the peers, the window of a cyclical and its category (a value given is used, `--peers` alone
# drops the peers).
KEPT_PARAMS = ("peers", "fcf_window", "lynch")


def _parts_shown(found: dict[str, Any] | None, references: Mapping[str, Any]) -> list[str]:
    """The figures of the sum of the parts that a table of this run file has printed, now or before: an
    answer may stand on one that a removal has since taken."""
    before = (found or {}).get("parts_shown")
    shown = set(before) if isinstance(before, list) else set()
    for run_references in ((found or {}).get("references"), references):
        for name, entry in (run_references if isinstance(run_references, dict) else {}).items():
            if (name.startswith("parts.") and isinstance(entry, dict)
                    and any(cell.get("value") is not None for cell in entry.get("values", {}).values())):
                shown.add(name.removeprefix("parts."))
    return sorted(shown)


def _kept_params(args: argparse.Namespace, company: Company) -> dict[str, Any]:
    """The choices the run file at ``--run`` already holds and this call does not give, set on ``args``
    and returned, so the answer says what was kept. Without a run of this company, nothing is kept."""
    if args.peers is None:
        args.peers = []
        omitted = ["peers"]
    else:
        omitted = []
    omitted += [name for name in KEPT_PARAMS[1:] if getattr(args, name) is None]
    if not args.run:
        return {}
    found = _guard_run_path(Path(args.run), company)
    params = found.get("params") if found is not None else None
    if not isinstance(params, dict):
        return {}
    kept = {}
    for name in omitted:
        value = params.get(name)
        if value is None:
            continue
        if not (isinstance(value, list) and all(isinstance(v, str) for v in value) if name == "peers"
                else isinstance(value, int) and not isinstance(value, bool) if name == "fcf_window"
                else isinstance(value, str)):
            raise CliError("run_file", f"{args.run}: its params.{name} is damaged ({value!r}): give "
                                       f"--{name.replace('_', '-')} or use another path")
        setattr(args, name, value)
        kept[name] = value
    return kept


RETIRED_WHY = ("undone, but the stored figures keep the value it gave until the next `valor fetch`: "
               "fetch again before the report is printed")
RETIRED_WHY_LABEL = ("undone, but the stored PDF figures keep the line it gave until the next `valor "
                     "pdf-recheck`: recheck before the report is printed")


def _overrides_in_force(ctx: Context, company: Company, facts: Sequence[Fact]) -> list[dict[str, Any]]:
    """The overrides not removed, with what each did to the stored figures, and the removed ones whose
    figures still carry them (``valor override remove`` takes effect at the next ``fetch``): the rows of
    the ``overrides`` table of the report. A retired override is never hidden while it shows."""
    every = overrides_for(ctx.store, company.company_id, include_removed=True)
    effects = override_effects([o for o in every if o.active], facts)
    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], facts)
    rows = []
    for o in every:
        if o.active:
            effect = effects[o.id]
        elif pending[o.id]["figures"]:
            effect = {"figures": pending[o.id]["figures"], "effect": "removed", "why": RETIRED_WHY}
            if o.key_kind == "label":
                effect["why"] = RETIRED_WHY_LABEL
        else:
            continue
        rows.append({"id": o.id, "company": company.name, "key": o.key, "line_item": o.line_item,
                     "line": label_es(o.line_item, ctx.chart.line(o.line_item).label),
                     "from": str(o.from_period), "to": str(o.to_period), "semantic": o.semantic,
                     "reason": o.reason, **effect})
    return rows


def _guard_run_path(path: Path, company: Company) -> dict[str, Any] | None:
    """``--run`` writes ``<note>.json`` beside the note: a path that is not a ``.json`` is a mistake
    (it could be the note itself), and a file that is not JSON is somebody's text, never replaced. A
    JSON that is not a run of this engine (an old format) is written afresh; the run of another
    company is somebody else's note. Returns the run already there, if it is one of this company."""
    if path.suffix.lower() != ".json":
        raise CliError("usage", f"--run must be a .json file (the run file, beside the note), not "
                                f"{path}: the note is not touched")
    try:
        found = read_json_file(path)
    except RunFileError as exc:
        if path.is_dir() or not path.exists():
            return None  # a folder is the write's own error; nothing at all is nothing to protect
        raise CliError("run_file", f"{path} is not a valor run file (not readable JSON): it is not "
                                   "overwritten; use another path") from exc
    if not isinstance(found, dict) or found.get("format") != RUN_FORMAT:
        return None  # JSON of another format: this command writes it afresh
    if found.get("company_id") != company.company_id:
        raise CliError("run_of_another_company", f"{path} holds the run of {found.get('company_id')}, "
                                                 f"not of {company.company_id}: use another path")
    return found


# ---- the commands on files: the note and the run file, no store, no network -------------------


def _read_text(path: Path, what: str) -> str:
    """A note or a run file as text with LF line ends, whatever editor saved it."""
    try:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except OSError as exc:
        raise CliError("io", f"{what} {path} cannot be read ({exc.strerror or exc})") from exc
    except UnicodeDecodeError as exc:
        raise CliError("io", f"{what} {path} is not UTF-8 text ({exc.reason})") from exc


def cmd_render_note(config: Config | None, args: argparse.Namespace) -> None:
    """Write the note again with every ``{{valor:...}}`` reference an anchor and the engine's text,
    every anchor refreshed from the run and every ``{{valor-table:...}}`` the table of the run.
    All or nothing: if one reference cannot be resolved the note is not touched."""
    note, run = Path(args.note), load_run(Path(args.run))
    _named_since(args.db_path, run)
    text = _read_text(note, "the note")
    try:
        rendered = render_note(text, run)
    except RenderError as exc:
        raise CliError("render_failed", str(exc), issues=[i.as_dict() for i in exc.issues]) from exc
    if rendered.text != text:
        write_text(note, rendered.text)
    _emit({"note": str(note), "references_rendered": rendered.references,
           "anchors_refreshed": rendered.refreshed, "tables_inserted": rendered.tables})


def cmd_snapshot(config: Config, args: argparse.Namespace) -> None:
    """Fetch a web page or document, keep it, and register it in the run file so a note can quote
    it with ``[cita: <id>, ...]``. The run file is read first: nothing is fetched or stored for a
    run that is not one."""
    if args.tier not in TIERS:
        raise CliError("usage", f"--tier must be one of {', '.join(TIERS)}, not {args.tier!r}")
    run_path = Path(args.run)
    run = load_run(run_path)
    entries_of(run)  # fail before downloading anything
    try:
        published = parse_published(args.published)
        url = check_url(args.url)
        fetcher = CachedFetcher(config.cache_dir, user_agent=WEB_USER_AGENT, offline=config.offline)
        try:
            with guarding(refuse_excluded):  # a redirect to an excluded host is refused too
                got = fetcher.get(url, max_age_days=0)
        except SourceRefused as exc:
            raise SnapshotError(
                "snapshot_refused", f"{url}: the site refused the request (HTTP 403 or 429); it cannot "
                "be stored, so it cannot be quoted: link it as context") from exc
        entry = store(config.snapshots_dir, url, got.body, extract(got.body), tier=args.tier,
                      published=published, fetched_on=got.fetched_on)
    except SnapshotError as exc:
        raise CliError(exc.code, str(exc)) from exc
    with locked(run_path):  # read again under the lock: a download takes a while
        registered = register(load_run(run_path), entry)
        tables = with_sources(registered["tables"], registered.get("documents", []), registered["snapshots"])
        registered = {**registered, "tables": tables, "order": list(tables)}
        write_json(run_path, registered)
    _emit({**next(s for s in registered["snapshots"] if s["id"] == entry["id"]), "run": str(run_path)})


def cmd_name_source(config: Config | None, args: argparse.Namespace) -> None:
    """Give a source of the run the name the PDF prints for it in place of its id. A number in the name has
    to be in the source (its address, its dates or its stored text): the page would print it as a fact."""
    run_path = Path(args.run)
    if not run_path.is_file():
        load_run(run_path)  # says why, without leaving a lock file behind
    with locked(run_path):  # a `valor snapshot` at the same time must not lose its entry
        run = load_run(run_path, naming=True)
        entry = next((e for e in (*run.get("documents", ()), *run.get("snapshots", ()))
                      if e["id"] == args.source), None)
        if entry is None:
            raise CliError("source_unknown", f"the run has no source {args.source!r}: give the id of its "
                           "`documents` or `snapshots`")
        said = [unquote(str(entry.get(k) or "")) for k in ("address", "url", "filed", "published")]
        try:
            said.append(load_text(sources_of(run)[args.source]))
        except SourceProblem:  # no stored text: only its address and dates vouch for a number
            pass
        if problem := name_problem(args.name, "\n".join(said)):
            raise CliError("source_name_invalid", f"{args.name!r}: {problem}")
        names = {**(run.get("source_names") or {}), args.source: args.name}
        others = [i for i, n in names.items() if same_name(n, args.name) and i != args.source]
        if others:
            raise CliError("source_name_taken", f"{args.name!r} already names {others[0]}: a name stands for "
                           "one source")
        write_json(run_path, {**run, "source_names": names})
    _emit({"ok": True, "id": args.source, "name": args.name, "run": str(run_path),
           "next": "the run changed: check-note, render-pdf and check-pdf again"})


def _stored(store: Store, ref: str) -> Company | None:
    """The stored company of a ref, or ``None``: a peer of a run may never have been fetched."""
    try:
        return store.company(ref)
    except AmbiguousCompany:
        return None


def _named_since(db_path: Path, run: Mapping[str, Any]) -> None:
    """Refuse a run with figures of a company that was named a bank or an insurer after it was made: they
    were computed as an ordinary company's. The companies of a run are its own, its peers and the
    subsidiaries of its parts."""
    if not db_path.exists():
        return
    refs = [run.get("company_id"), *(run.get("params") or {}).get("peers", ()),
            *(part.get("from_company") for part in (run.get("judgements") or {}).get("group_parts", ()))]
    try:
        store = Store(db_path, read_only=True)
    except OlderStore as exc:
        if exc.version < FIRST_SCHEMA_WITH_KINDS:  # nothing in it was ever named either
            return
        raise
    try:
        for ref in filter(None, refs):
            found = _stored(store, ref)
            if found is not None and (kind := _financial(found)) and found.company_id not in run.get(
                    "financial", ()):
                raise CliError(kinds.spec(kind).pending_code, (
                    f"this run was made before {found.name} was named a bank or an insurer: its figures "
                    "were computed as an ordinary company's and are not delivered. Run valor report-tables "
                    f"again. {_how_to_undo_kind(found)}"))
    finally:
        store.close()


def _checked(run_path: Path, text: str) -> None:
    """The gate of the PDF: the note in hand is the one ``check-note`` passed."""
    saved = check_path(run_path)
    try:
        result = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):  # not JSON, or nested past what the parser reads
        result = None
    if not isinstance(result, dict) or result.get("format") != CHECK_FORMAT:
        raise CliError("note_not_checked", f"{saved} is missing or is not a check result: run "
                       "`valor check-note <note> <run>` first")
    if result.get("ok") is not True:  # JSON true and nothing else: "false" and 1 are not a pass
        raise CliError("note_not_checked", f"the last check-note of this run failed ({saved}): fix the "
                       "note, run check-note again and print only when it passes")
    if result.get("note_sha256") != note_hash(text):
        raise CliError("note_changed_since_check", "the note is not the one check-note passed (its hash "
                       "differs): run check-note again before printing")
    if result.get("run_sha256") != sha256_file(run_path):
        raise CliError("run_changed_since_check", "the run file is not the one check-note checked the "
                       "note against (its hash differs, as after a new `report-tables --run` or a "
                       "`snapshot`): run check-note again before printing")


def _pdf_of(note: Path) -> Path:
    """Where the PDF of a note goes: beside it, ``Name.md`` -> ``Name.pdf``; any other name gets
    ``.pdf`` added (``Apple Inc. 2026`` -> ``Apple Inc. 2026.pdf``, not ``Apple Inc.pdf``)."""
    if note.suffix.lower() == ".md":
        return note.with_suffix(".pdf")
    return note.with_name(note.name + ".pdf")


def _is_note(target: Path, note: Path) -> bool:
    """Would ``target`` be the note itself: the same file (a link, a hard link). A name alone never is:
    ``_pdf_of`` always ends the name in ``.pdf`` added to or put in place of ``.md``."""
    return target.exists() and note.exists() and os.path.samefile(target, note)


def _is_valor_verdict(path: Path) -> bool:
    """Is ``path`` a verdict ``check-pdf`` wrote: a plain file (not a link) holding a JSON object whose
    ``format`` is valor's. Anything else beside the note is someone else's and is never removed."""
    if path.is_symlink() or not path.is_file():
        return False
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):  # not JSON, or nested past the parser
        return False
    return isinstance(saved, dict) and str(saved.get("format", "")).startswith("valor-pdfcheck/")


def _known_template(run: dict[str, Any]) -> dict[str, Any]:
    """The run itself, when its template version is one this engine reads: the commands that judge a note
    (check-note, render-pdf, check-pdf, check-delivery) ask before they read anything else."""
    try:
        template_version(run)
    except TemplateVersionError as exc:
        raise CliError("template_version_unknown", str(exc)) from exc
    return run


def cmd_render_pdf(config: Config | None, args: argparse.Namespace) -> None:
    """Print the note as a PDF beside it, only if it is the one ``check-note`` passed. The result
    says where the tables landed, so the skill can look at the pages; ``check-pdf`` decides."""
    note, run_path = Path(args.note), Path(args.run)
    run = _known_template(load_run(run_path))
    text = _read_text(note, "the note")
    target = _pdf_of(note)
    if _is_note(target, note):
        raise CliError("output_is_note", f"{target} is the note itself: it would be replaced by its own "
                       "PDF; rename the note")
    verdict = target.with_name(target.stem + ".pdfcheck.json")
    if target.is_symlink() or (target.exists() and not is_valor_pdf(target)):
        raise CliError("output_not_ours", f"{target} exists and is not a PDF that render-pdf wrote: move "
                       "it or rename the note; nothing was touched")
    if (verdict.is_symlink() or verdict.exists()) and not _is_valor_verdict(verdict):
        raise CliError("output_not_ours", f"{verdict} exists and is not a verdict that check-pdf wrote: "
                       "move it or rename the note; nothing was touched")
    # A PDF of valor's own (and the verdict on it) from an earlier print never stays beside a note
    # that is refused, and the verdict never outlives the PDF it judged.
    target.unlink(missing_ok=True)
    verdict.unlink(missing_ok=True)
    _named_since(args.db_path, run)
    _checked(run_path, text)
    try:
        pdf = render_pdf(text, run)
    except PdfError as exc:
        raise CliError(exc.code, str(exc)) from exc
    write_bytes(target, pdf)
    pages = read_page_map(pdf)
    _emit({"pdf": str(target), "pages": pages.pages, "landscape_pages": list(pages.landscape),
           "tables": {name: pages.page_of("T", name, "start") for name in pages.tables()},
           "note_sha256": pages.note_sha256})


def cmd_check_pdf(config: Config | None, args: argparse.Namespace) -> None:
    """Check a printed report (spec, "PDF report"). The result is saved beside it
    (``<stem>.pdfcheck.json``) whether it passes or not; any finding is exit code 1 and blocks delivery."""
    report, run_path = Path(args.report), Path(args.run)
    run = _known_template(load_run(run_path))
    try:
        pdf = report.read_bytes()
    except OSError as exc:
        raise CliError("io", f"the report {report} cannot be read ({exc.strerror or exc})") from exc
    saved = report.with_name(report.stem + ".pdfcheck.json")
    if (saved.is_symlink() or saved.exists()) and not _is_valor_verdict(saved):  # render-pdf's guard
        raise CliError("output_not_ours", f"{saved} exists and is not a verdict that check-pdf wrote: "
                       "move it; nothing was touched")
    try:
        checked = json.loads(check_path(run_path).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):  # not JSON, or nested past what the parser reads
        checked = None  # check_pdf says it: there is no check-note result to compare with
    try:
        result = check_pdf(pdf, checked, run, sha256_file(run_path))
    except PdfCheckError as exc:
        raise CliError(exc.code, str(exc)) from exc
    write_json(saved, result.as_json())
    if not result.ok:
        first = result.findings[0]
        raise CliError("pdf_check_failed", f"{len(result.findings)} problem(s) in the PDF; the first: "
                       f"{first.message}", check=str(saved), findings=[f.as_json() for f in result.findings])
    _emit({**result.as_json(), "check": str(saved)})


def cmd_audit_copy(config: Config | None, args: argparse.Namespace) -> None:
    """The copy of the run the auditors work on: the note, the run with its stored texts, the check
    result and, with ``--store``, a copy of the database. Never the configuration."""
    tagged = None
    if args.store:
        try:
            run = load_run(Path(args.run))
        except RunFileError:
            run = {}  # the copy says it, after what it says first
        tagged = _picture_tags(args.store, run)
    try:
        made = audit_copy(Path(args.note), Path(args.run), Path(args.out),
                          Path(args.store) if args.store else None, args.follow_up, tagged,
                          args.db_path.parent)
    except AuditCopyError as exc:
        raise CliError(exc.code, str(exc)) from exc
    _emit(made)


def cmd_audit_return(config: Config | None, args: argparse.Namespace) -> None:
    """The auditor saves its own JSON object (on stdin) as ``returned.json`` in its copy, byte for byte,
    after the rules the record will apply to it; with ``--append``, the questions on stdin go after those
    already saved."""
    try:
        save = append_return if args.append else audit_return
        _emit(save(Path(args.copy), sys.stdin.buffer.read()))
    except VerbatimError as exc:
        raise CliError(exc.code, str(exc), **exc.extra) from exc


def cmd_audit_collect(config: Config | None, args: argparse.Namespace) -> None:
    """The analyst takes an auditor's ``returned.json`` as it is into ``evidence/auditor-<id>.json``."""
    try:
        _emit(audit_collect(Path(args.returned), args.auditor, Path(args.note)))
    except VerbatimError as exc:
        raise CliError(exc.code, str(exc), **exc.extra) from exc


def cmd_judge_brief(config: Config | None, args: argparse.Namespace) -> None:
    """The engine builds from the record what the judge of one round reads, and writes it in the judge's
    copy and in ``evidence/``."""
    note = Path(args.note)
    try:
        record = load_record(record_path(note))
        _emit(judge_brief(note, record, args.question, args.round, Path(args.copy)))
    except RecordError as exc:
        raise CliError(exc.code, str(exc)) from exc
    except VerbatimError as exc:
        raise CliError(exc.code, str(exc), **exc.extra) from exc


def cmd_pdf_pages(config: Config | None, args: argparse.Namespace) -> None:
    """The pages of the report as PNG files and a contact sheet, for the visual review."""
    try:
        _emit(render_pages(Path(args.report), Path(args.out), dpi=args.dpi))
    except PagesError as exc:
        raise CliError(exc.code, str(exc)) from exc


def cmd_pdf_fetch(config: Config, args: argparse.Namespace) -> None:
    """Put a public PDF on disk as ``<docs_dir>/pdf/<sha256>.pdf``: the only way to get one under
    ``Bash(valor:*)``. A 403 or a 429 is final: the skill stops and asks Josemi for the file."""
    try:
        got = pdf_fetch.fetch_pdf(args.url, config.docs_dir / "pdf", offline=config.offline)
    except pdf_fetch.PdfFetchError as exc:
        if not exc.final:  # a 404, a timeout, a bad address: said as it is
            raise
        raise CliError(exc.code, f"{exc}; stop here: do not try another way to the PDF, ask Josemi for the "
                                 "file and import the one he gives you") from exc
    if args.accounts == "parent":
        _mark(config, got.sha256, docmarks.PARENT_ONLY)
    _emit({"path": str(got.path), "sha256": got.sha256, "bytes": got.bytes, "pages": got.pages,
           "text_layer_pages": got.text_layer_pages, "url": got.url})


# what to do after a refusal of ``register-print``
SAVE_IT = "save the page and give it with --file"
LOOK_AT_IT = "look at the address and at --close"
REGISTER_TODO = {"register_unreadable": SAVE_IT, "register_offline": SAVE_IT,
                 "register_address": "look at the address: it is the one the register gives the page at",
                 "register_wrong_company": f"{LOOK_AT_IT}, and at --lei or --name with --tax-id",
                 "register_wrong_close": LOOK_AT_IT, "register_close_unknown": LOOK_AT_IT}


def cmd_register_print(config: Config, args: argparse.Namespace) -> None:
    """Print the tagged page a register publishes (the CNMV's) to ``<docs_dir>/pdf/<sha256>.pdf``, one PDF
    page for each page block, only if the company asked files it and the close asked closes its period. The
    PDF is marked as ours, with the address of the page, before it is written. A 403 or a 429 is final."""
    if args.find is not None:
        if args.blocks is not None:
            raise CliError("usage", "--find lists blocks and --blocks prints them: give one")
    elif not (args.lei or (args.name and args.tax_id)):
        raise CliError("usage", "say whose page it is: --lei, or --name with --tax-id")
    elif args.close is None:
        raise CliError("usage", "say the close the page must be of: --close YYYY-MM-DD")
    only = None if args.blocks is None else _page_numbers(args.blocks, MOST_BLOCKS, "--blocks")
    try:
        if args.find is not None:
            found = pdf_register.find_blocks(args.address, args.file, args.find, offline=config.offline)
            _emit({"blocks": found.blocks, "found": [{"block": n, "line": line} for n, line in found.found],
                   "not_read": list(found.not_read)})
            return
        printed = pdf_register.print_page(args.address, args.file, close=args.close, lei=args.lei,
                                          name=args.name, tax_id=args.tax_id, offline=config.offline,
                                          only=only)
    except pdf_register.RegisterError as exc:
        todo = REGISTER_TODO.get(exc.code)
        raise CliError(exc.code, str(exc) if todo is None else f"{exc}; {todo}") from exc
    except pdf_fetch.PdfFetchError as exc:
        todo = SAVE_IT
        if exc.final:
            todo = ("stop here: do not try another way to the page, ask Josemi for the file and give it "
                    "with --file")
        raise CliError(exc.code, f"{exc}; {todo}") from exc
    if printed.perimeter == "solo" and args.accounts != "parent":
        raise CliError("register_solo", "the page says its accounts are the parent company's own, not the "
                                        "group's: repeat it with --accounts parent")
    digest = hashlib.sha256(printed.pdf).hexdigest()
    store = Store(config.db_path)
    try:
        parent = args.accounts == "parent" or docmarks.parents_page(store, printed.url)
        docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE, printed.url)
        if parent:
            docmarks.add_mark(store, digest, docmarks.PARENT_ONLY)
    finally:
        store.close()
    path = pdf_register.store_pdf(printed.pdf, config.docs_dir / "pdf")
    _emit({"path": str(path), "sha256": digest, "bytes": len(printed.pdf), "pages": printed.pages,
           "url": printed.url, "perimeter": printed.perimeter,
           "not_read": [{"block": n, "code": code, "why": why} for n, code, why in printed.not_read],
           "unread": [{"block": n, "drawings": count} for n, count in printed.unread]})


def _mark(config: Config, digest: str, mark: str) -> None:
    store = Store(config.db_path)
    try:
        docmarks.add_mark(store, digest, mark)
    finally:
        store.close()


def cmd_pdf_mark(config: Config, args: argparse.Namespace) -> None:
    """Say of a PDF on disk that it holds the parent company's own accounts, or that a later version has
    replaced it, or take that back (``--remove``). Every figure recorded from a marked document says so, and
    one of a parent's document with no passage saying it is the group's is no longer used."""
    pdf = Path(args.pdf)
    digest = sha256_file(pdf)
    try:
        pdf_text.page_count(pdf)
        with pdf.open("rb") as held:
            is_pdf = b"%PDF-" in held.read(1024)
    except pdf_text.TextError:
        is_pdf = False
    if not is_pdf:
        raise CliError("pdf_not_a_pdf", f"{pdf.name} cannot be read as a PDF")
    mark = {"parent": docmarks.PARENT_ONLY, "replaced": docmarks.REPLACED}[args.mark]
    out: dict[str, object] = {"sha256": digest, "mark": mark, "to_record_again": []}
    store = Store(config.db_path)
    try:
        if args.remove:
            if (stamp := docmarks.remove_mark(store, digest, mark)) is None:
                raise CliError("document_mark_not_found", "the document has no such mark in force")
            out["removed_at"] = stamp
        else:
            docmarks.add_mark(store, digest, mark)
            again = docmarks.unproven if mark == docmarks.PARENT_ONLY else docmarks.records_of
            out["to_record_again"] = again(store, digest)
    finally:
        store.close()
    _emit(out)


def _printed_page_arg(value: str) -> pdf_text.Page:
    """``12`` is the plain page 12 and ``F-12`` the prospectus's page F-12: two pages that never meet."""
    label = pdf_text.page_label(value.strip())
    if label is None:
        raise argparse.ArgumentTypeError(f"{value!r} is not a printed page: a number, or F-<n>")
    return label


def cmd_pdf_locate(config: Config, args: argparse.Namespace) -> None:
    """The PDF pages that print a page number of the report (``text.locate``: either half of a spread)."""
    pdf = Path(args.pdf)
    found = pdf_text.locate(pdf, args.printed)
    # every located page must read as text, or the skill looks at its image (none located: nothing to read)
    layer = bool(found) and all(pdf_text.has_text_layer(pdf, p) for p in found)
    _emit({"pdf_pages": found, "text_layer": layer, "pdf_sha256": sha256_file(pdf)})


def cmd_pdf_text(config: Config, args: argparse.Namespace) -> None:
    """The text of one page as a quotation of it is compared: as the document stores it, so the columns of
    a page come one after the other; a scanned page has none."""
    pdf = Path(args.pdf)
    layer = pdf_text.has_text_layer(pdf, args.page)
    _emit({"pdf_page": args.page, "text_layer": layer, "pdf_sha256": sha256_file(pdf),
           "text": fold_spaces(pdf_text.stored_text(pdf, args.page)) if layer else ""})


def cmd_pdf_import(ctx: Context, args: argparse.Namespace) -> None:
    """A report's candidates (the JSON the skill wrote) into the store, and every PDF figure of its company
    assembled again: check 2 and check 3 cross reports, so the state of report N changes with report N+1."""
    if args.kind in kinds.SPECS and not kinds.SPECS[args.kind].by_pdf:  # they need tagged figures
        raise CliError("kind_refused", "a PDF-only company is answered general, holding or auto")
    choice = realestate.choose(args.kind, None, args.kind_reason)  # a bad answer reads nothing
    if (args.listed_quote is None) != (args.listed_page is None):
        raise CliError("usage", "--listed-quote and --listed-page go together")
    listed = None if args.listed_quote is None else (args.listed_quote, args.listed_page)
    path = Path(args.candidates)
    try:
        cand = load_candidates(path)
        _emit(pdf_importer.import_report(ctx, args.company, cand, no_esef=args.no_esef,
                                         base=path.parent, choice=choice, listed=listed))
    except CandidateError as exc:
        raise CliError(exc.code, str(exc)) from exc
    except pdf_importer.PdfImportError as exc:
        raise CliError(exc.code, str(exc)) from exc
    except AmbiguousCompany as exc:
        raise CliError("ambiguous", f"{exc}", EXIT_AMBIGUOUS, candidates=[
            {"company_id": c.company_id, "name": c.name, "ticker": c.ticker}
            for c in exc.matches]) from exc


def cmd_pdf_recheck(ctx: Context, args: argparse.Namespace) -> None:
    """The company's PDF figures assembled again from the stored candidates: after a label override, a new
    label table or chart. Needs no network."""
    try:
        _emit(pdf_importer.recheck(ctx, _resolve_stored(ctx, args.company)))
    except pdf_importer.PdfImportError as exc:
        raise CliError(exc.code, str(exc)) from exc


MOST_BLOCKS = 100_000  # more than any page has: whether a block is of this one is said once it is read


def _page_numbers(spec: str, count: int, option: str = "--pages") -> list[int]:
    """``5-7``, ``2,5-6``: the pages of a PDF of ``count`` pages, sorted and each once."""
    pages: set[int] = set()
    for part in spec.split(","):
        match = re.fullmatch(r"\s*(\d+)\s*(?:-\s*(\d+)\s*)?", part)
        if match is None:
            raise CliError("usage", f"{option} is a list of pages and ranges such as 5-7 or 2,5-6, "
                                    f"not {spec!r}")
        first = int(match[1])
        last = int(match[2]) if match[2] else first
        if last < first:
            raise CliError("usage", f"{option}: the range {part.strip()} runs backwards")
        if first < 1 or last > count:
            raise CliError("page_out_of_range",
                           f"{option}: {part.strip()} is outside the {count} pages of the PDF")
        pages.update(range(first, last + 1))
    return sorted(pages)


def cmd_pdf_rasterise(config: Config, args: argparse.Namespace) -> None:
    """The pages asked for as PNG files at ``RASTER_DPI``, for the skill to read the figures it cannot
    take from the text. ``rasterised.json`` (this call's pages) goes in the folder, and the pages of every
    call add up in ``<docs_dir>/pdf/<sha256>.rasterised.json``, which ``pdf-import`` finds by the hash."""
    pdf, out = Path(args.pdf), Path(args.folder)
    count = pdf_text.page_count(pdf)
    pages = _page_numbers(args.pages, count)
    digest = sha256_file(pdf)
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise CliError("pages_not_empty", f"{out} is not an empty folder: use a new one for each batch")
    made = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    record = {"pdf_sha256": digest, "pages": pages, "dpi": pdf_text.RASTER_DPI}
    written: list[Path] = []
    try:  # the record goes last: a cut halfway leaves no record of pages that are not there
        for page in pages:
            try:
                png = pdf_text.rasterise(pdf, page)
            except pdf_text.TextError:
                raise
            except Exception as exc:  # pymupdf raises its own family for a page it cannot draw
                raise pdf_text.TextError("pdf_unreadable", f"cannot draw page {page}: {exc}") from None
            written.append(out / f"page-{page:03d}.png")
            write_bytes(written[-1], png)
        written.append(out / "rasterised.json")
        write_json(written[-1], record)
    except BaseException:  # leave the folder as it was found, so the batch can be asked again
        for f in written:
            f.unlink(missing_ok=True)
        if made:
            try:
                out.rmdir()
            except OSError:
                pass
        raise
    _remember_rasterised(config.docs_dir / "pdf" / f"{digest}.rasterised.json", record, count)
    _emit({**record, "files": [f.name for f in written[:-1]], "folder": str(out)})


def _remember_rasterised(path: Path, record: dict[str, Any], count: int) -> None:
    """Add the pages of a batch to those the store already knows for the PDF (the skill rasterises by
    batches). An earlier record that cannot be read, is of another PDF or of another resolution is dropped,
    and so is any page of it outside the PDF: fewer pages recorded is the safe side."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with locked(path):
        try:
            before = json.loads(path.read_text(encoding="utf-8"))
            same = before["pdf_sha256"] == record["pdf_sha256"] and before["dpi"] == record["dpi"]
            known = [p for p in before["pages"] if type(p) is int and 1 <= p <= count] if same else []
        except (OSError, ValueError, KeyError, TypeError):
            known = []
        write_json(path, {**record, "pages": sorted({*known, *record["pages"]})})


def _tagged_of_run(store_path: Path, run: Mapping[str, Any]) -> Callable[[str, int], Decimal | None]:
    """The accounts of the run's company as the store at ``store_path`` holds them today, opened read-only."""
    chart, mapping = load_us_gaap()
    store = Store(store_path, read_only=True)
    try:
        company = store.company(str(run.get("company_id")))
        if company is None:
            raise CliError("not_fetched", f"{store_path} does not hold the company of the run")
        facts = _facts(Context(None, store, None, None, chart, mapping, load_ifrs(chart)[1]), company)
    finally:
        store.close()
    return tagged_in(facts, (company.detail or {}).get("basis_events", ()), None)


def _picture_tags(store: str | Path | None,
                  run: Mapping[str, Any]) -> Callable[[str, int], Decimal | None] | None:
    """``_tagged_of_run``, only for a run that has a figure read in a picture, in force or removed (the
    company's own), and a database that exists."""
    entries = [*(run.get("judgements") or {}).get("printed_measures", []),
               *(e for e in run.get("removed_measures", []) if not e.get("company"))]
    if store is None or not any(e.get("image") for e in entries) or not Path(store).exists():
        return None
    return _tagged_of_run(Path(store), run)


def cmd_check_delivery(config: Config | None, args: argparse.Namespace) -> None:
    """Whether the analysis can be delivered: what each step left, read back; every gap by code."""
    note, run_path = Path(args.note), Path(args.run)
    text = _read_text(note, "the note")
    run = _known_template(load_run(run_path))
    _named_since(args.db_path, run)
    result = check_delivery(note, text, run_path, run, _picture_tags(args.db_path, run), args.db_path.parent)
    if not result.ok:
        raise CliError("not_deliverable", f"{len(result.findings)} thing(s) missing before delivery; the "
                       f"first: {result.findings[0]['message']}", findings=result.findings)
    _emit({"format": DELIVERY_FORMAT, "ok": True, "note": str(note), "run": str(run_path),
           "notes": result.notes})


def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
    """Check the record of the interrogation (``<note>.interrogation.json``) against the note, the copy
    the auditors read (``<note>.audited.md``) and the run, and write section 11 into the run as the table
    ``interrogation``. Nothing is written if a rule is broken: the answer lists every problem (a field of
    the wrong shape is the problem ``record_shape``; any other exception is an internal error, not hidden)."""
    note, run_path = Path(args.note), Path(args.run)
    text = _read_text(note, "the note")
    saved = record_path(note)
    try:
        record = load_record(saved)
    except RecordError as exc:
        raise CliError(exc.code, str(exc)) from exc
    kept = audited_path(note)
    audited = _read_text(kept, "the audited note") if kept.exists() else None
    if not run_path.is_file():
        load_run(run_path)  # says why, without leaving a lock file behind
    with locked(run_path):  # a `valor snapshot` at the same time must not lose its entry
        run = load_run(run_path)
        finals, problems = check_record(record, run, text, audited, saved.parent)
        if problems:
            raise CliError("interrogation_invalid", f"{len(problems)} problem(s) in the interrogation; the "
                           f"first, at {problems[0].where}: {problems[0].message}",
                           record=str(saved), problems=[p.as_dict() for p in problems])
        tables = interrogation_tables(record, finals, run)
        written = with_interrogation(run, tables, sha256_file(saved), finals)
        write_json(run_path, written)
    numbers = {str(n): q["id"] for n, q in enumerate(printed_order(record, finals), start=1)}
    _emit({"ok": True, "record": str(saved), "run": str(run_path), "tables": list(tables),
           **written["interrogation"], "numbers": numbers,
           "next": f"render-note {note} {run_path}, then check-note: the note carries "
                   "{{valor-table:interrogation}} in its section 11"})


def cmd_check_note(config: Config | None, args: argparse.Namespace) -> None:
    """Check every number of a rendered note against the run (spec, "Note check"). The result is
    saved beside the run file (``<stem>.check.json``) whether it passes or not; the exit code is 1
    when it does not, with the findings in the JSON line."""
    run_path = Path(args.run)
    try:
        read = sha256_file(run_path)
    except OSError:
        read = None  # load_run says why it cannot be read
    run = _known_template(load_run(run_path))
    missing = [key for key in ("engine", "as_of", "tables", "order", "references") if key not in run]
    if missing:
        raise CliError("run_file", f"{run_path}: a run file without {', '.join(missing)}: run "
                       f"`valor report-tables ... --run {run_path}` again")
    result = check_note(_read_text(Path(args.note), "the note"), run)
    result.run_sha256 = sha256_file(run_path)
    if result.run_sha256 != read:  # the hash saved must be of the run that was read
        raise CliError("run_file", f"{run_path} changed while the note was checked against it: check again")
    saved = check_path(run_path)
    write_json(saved, result.as_dict())
    if not result.ok:
        raise CliError("note_check_failed", f"{len(result.findings)} problem(s) in the note; "
                       f"the first, on line {result.findings[0].line}: {result.findings[0].message}",
                       check=str(saved), findings=[f.as_dict() for f in result.findings],
                       warnings=[w.as_dict() for w in result.warnings])
    _emit({**result.as_dict(), "check": str(saved)})


# ---- entry point -----------------------------------------------------------------------------


class _Parser(argparse.ArgumentParser):
    """A usage mistake is a JSON error with exit code 1, not argparse's text and code 2 (which
    this contract reserves for 'ambiguous company')."""

    def error(self, message: str):  # type: ignore[override]
        raise CliError("usage", message)


def _years(text: str) -> int:
    try:
        n = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"{text!r} is not a whole number") from None
    if not 1 <= n <= MAX_YEARS:
        raise argparse.ArgumentTypeError(f"--years must be from 1 to {MAX_YEARS}")
    return n


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="valor", description="value-analyst engine")
    p.add_argument("--copy", dest="audit_copy", metavar="AUDIT_COPY",
                   help="work on an audit copy that has a store: its data folder, offline, and never the "
                        "configuration file (the environment is ignored); goes before the command")
    sub = p.add_subparsers(dest="command", required=True)
    s = sub.add_parser("find", help="resolve a ticker, a name, an ISIN or an LEI to SEC registrants "
                                    "and ESEF filers")
    s.add_argument("query")
    s.set_defaults(func=cmd_find)
    s = sub.add_parser("fetch", help="fetch, normalise, check and store a company (an ESEF one by "
                                     "its LEI or ISIN)")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=12)
    s.add_argument("--sec", help="ESEF only: the SEC registrant (ticker or CIK) of the same company, "
                                 "whose 20-F is the cross-check")
    s.add_argument("--primary", choices=("esef", "sec"),
                   help="ESEF only, with --sec: the source of the primary listing (default esef)")
    s.add_argument("--isin", help="ESEF only, fetched by LEI: the ISIN of its share (checked in GLEIF)")
    s.add_argument("--ticker", help="ESEF only: the exchange ticker of its share, a name for the report")
    # no choices: the engine judges the three (``realestate.choose``), so that a wrong one has its own code
    s.add_argument("--kind", help="ESEF only: general, property_owner, developer, bank, insurer, holding "
                                  "(not ready) or auto (back to the rule)")
    s.add_argument("--also", help="ESEF only, with --kind: the second business (property_owner, developer "
                                  "or none)")
    s.add_argument("--kind-reason", help="ESEF only, with --kind: why (a judgement, kept by later fetches)")
    s.add_argument("--checked", help="ESEF only, with --kind bank: what was looked at of the figures its "
                                     "check asks about, and why they are right")
    s.add_argument("--lift", action="append",
                   help="with --checked: the ids of what was looked at, as the check prints them")
    s.set_defaults(func=cmd_fetch)
    s = sub.add_parser("accounts", help="the stored chart of accounts, line items x years")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--table", action="store_true")
    s.set_defaults(func=cmd_accounts)
    s = sub.add_parser("gaps", help="what is missing, disputed or unmapped")
    s.add_argument("company")
    s.add_argument("--only", metavar="KEY[,KEY.SUB]", help="only these parts of the answer")
    s.set_defaults(func=cmd_gaps)
    s = sub.add_parser("override", help="apply a mapping override, or `override remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--from", dest="from_period")
    s.add_argument("--to", dest="to_period")
    s.add_argument("--reason")
    s.add_argument("--semantic", action="store_true",
                   help="the override changes what the figure means, not just its name")
    s.add_argument("--sign", type=int, choices=(1, -1),
                   help="-1 when the concept is tagged positive but is an outflow; default: the "
                        "sign convention of the chart line")
    s.set_defaults(func=cmd_override)
    s = sub.add_parser("fx", help="fetch and store the ECB daily rates of some currencies")
    s.add_argument("currencies", nargs="+")
    s.add_argument("--from", dest="start", help="first day to fetch (default: eleven years back)")
    s.set_defaults(func=cmd_fx)
    s = sub.add_parser("quote", help="fetch and store the share price (one permitted source "
                                     "today: confirm it with --price)")
    s.add_argument("company")
    s.add_argument("--price", help="the close you read on an independent source "
                                   "(needs --date, --currency and --source)")
    s.add_argument("--date", help="the date of that close, YYYY-MM-DD")
    s.add_argument("--currency", help="its currency; GBp/GBX are read as pence")
    s.add_argument("--source", help="where you read it, e.g. 'Google Finance' or your broker")
    s.add_argument("--adr-ratio", help="ordinary shares per ADS: the price is divided by it")
    s.set_defaults(func=cmd_quote)
    s = sub.add_parser("metrics", help="the metrics of the spec, year by year, from stored data")
    s.add_argument("company")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--fcf-window", type=int,
                   help="years of the cash FCF mean chosen by judgement (7 or more); needs --lynch")
    s.add_argument("--lynch", help="the Lynch category that justifies the window: "
                                   + ", ".join(LYNCH_CATEGORIES))
    s.add_argument("--cost-of-capital", default=format(COST_OF_CAPITAL, "f"),
                   help=f"the rate the moat evidence is compared with, between 0 and 1 "
                        f"(default {COST_OF_CAPITAL})")
    s.add_argument("--only", metavar="KEY[,KEY.SUB]",
                   help="only these parts of the answer, e.g. market,series.returns")
    s.set_defaults(func=cmd_metrics)
    s = sub.add_parser("latest", help="the latest quarter, year to date and last twelve months")
    s.add_argument("company")
    s.set_defaults(func=cmd_latest)
    s = sub.add_parser("compare", help="the company and its peers side by side, in euros")
    s.add_argument("company")
    s.add_argument("peers", nargs="+", help="companies already fetched")
    s.set_defaults(func=cmd_compare)
    s = sub.add_parser("graham", help="the seven defensive criteria of Graham, from stored data")
    s.add_argument("company")
    s.add_argument("--min-revenue-eur", default=format(MIN_REVENUE_EUR, "f"),
                   help="the size criterion, in millions of euros (default 2000)")
    s.set_defaults(func=cmd_graham)
    s = sub.add_parser("report-tables", help="every table of the report as deterministic Markdown")
    s.add_argument("company")
    s.add_argument("--peers", nargs="*", default=None,
                   help="companies already fetched (an option here; `valor compare` takes them "
                        "as arguments); with --run, the run's own when not given")
    s.add_argument("--years", type=_years, default=10)
    s.add_argument("--fcf-window", type=int, help="as in `valor metrics`; with --run, the run's own when "
                                                  "not given")
    s.add_argument("--lynch", help="as in `valor metrics`; with --run, the run's own when not given")
    s.add_argument("--min-revenue-eur", default=format(MIN_REVENUE_EUR, "f"),
                   help="as in `valor graham`")
    s.add_argument("--run", metavar="PATH",
                   help="also write the run file (<note>.json) the note commands read: tables, "
                        "quotable figures and stored documents")
    s.set_defaults(func=cmd_report_tables)
    s = sub.add_parser("basis-reading", help="record what a filing says of an accounting-basis change "
                                             "(ASC 606, IFRS 15, IFRS 9) or of a change of perimeter, or "
                                             "`basis-reading remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--first-year", type=int, help="the first fiscal year on the new basis; with perimeter, "
                                                      "the year of the change")
    s.add_argument("--method", help="full_retrospective, modified_retrospective or not_material")
    s.add_argument("--name", help="with perimeter: the other company or business, as the quotation names it")
    s.add_argument("--document", help="the stored filing it was read in (its accession)")
    s.add_argument("--section", help="where in that filing (Item 8, Note 1...)")
    s.add_argument("--quote", help="the passage that says it, as the filing prints it")
    s.add_argument("--reason", help="why this reading")
    s.set_defaults(func=cmd_basis_reading)
    s = sub.add_parser("share-count", help="record the official share count read in a published annual "
                                           "report (PDF page and quotations), or `share-count remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--pdf", help="the annual report, a PDF with a text layer")
    s.add_argument("--page", type=int, help="the page of the PDF that prints the count")
    s.add_argument("--treasury-page", type=int, help="the page that prints the treasury shares, when it "
                                                     "is not that of --page")
    s.add_argument("--ordinary", help="the ordinary shares issued, as the report prints them (no separators "
                                      "of thousands; with --scale, a decimal point if it prints one)")
    s.add_argument("--treasury", help="the treasury shares, as the report prints them")
    s.add_argument("--scale", help="units (default), thousands or millions: what the report states its "
                                   "shares in; it multiplies both figures")
    s.add_argument("--treasury-scale", help="that of the treasury shares, when the report states them in "
                                            "another: by default that of --scale")
    s.add_argument("--as-of", help="the date of the count, YYYY-MM-DD")
    s.add_argument("--quote", action="append", help="a passage of the page that prints the figures; "
                                                      "repeat for each")
    s.add_argument("--reason", help="why this count")
    s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
    s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
    s.set_defaults(func=cmd_share_count)
    s = sub.add_parser("own-cash", help="record the part of a client-funds company's cash that is its "
                                        "own, read in a published annual report (PDF page and quotations), "
                                        "or `own-cash <company> remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--fiscal-year", type=int, help="the fiscal year the figure is of")
    s.add_argument("--amount", help="the amount in the scale (548, 1.2): digits and at most a decimal point, "
                                    "no marks of thousands; a figure the page groups with spaces (1 548) "
                                    "is quoted with a no-break space (U+00A0) between its groups")
    s.add_argument("--scale", help="units, thousands, millions or billions")
    s.add_argument("--pdf", help="the annual report, a PDF with a text layer")
    s.add_argument("--page", type=int, help="the page of the PDF that prints the figure")
    s.add_argument("--quote", action="append", help="a passage of the page that prints it; repeat for each "
                                                      "(1 to 3)")
    s.add_argument("--reason", help="why this is the company's own cash")
    s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
    s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
    s.set_defaults(func=cmd_own_cash)
    s = sub.add_parser("printed-measure", help="record a figure a company prints and no tag gives, read "
                                                "on a page of a filed document, or `printed-measure "
                                                "<company> remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--measure", help="an id of the closed catalogue; total_debt is "
                                     f"{catalogue()['total_debt'].scope}")
    s.add_argument("--fiscal-year", type=int, help="the fiscal year the figure is of")
    s.add_argument("--value", help="the figure in the scale, without marks of thousands (235110, not "
                                   "235.110); a percentage in per cent (2.69); never a sign")
    s.add_argument("--at-most", help="total_leases with no amount of its own: the figure of the line that "
                                     "holds it, in place of --value (counts as zero in the sum of the parts "
                                     "when the whole of it changes nothing)")
    s.add_argument("--scale", help="units, thousands, millions or billions (money and shares)")
    s.add_argument("--part", action="append", help="<N>@<page>[:<scale>], 2 to 8, added up, in place of "
                                                   "--value and --page")
    s.add_argument("--unquantified", action="append", metavar="PLACE@PAGE",
                   help="regulatory_charges: a place that holds part of it with no amount of its own")
    s.add_argument("--effect", help="raises, lowers or absent: what the item did to the result")
    s.add_argument("--negative", action="store_const", const=True,
                   help="the figure is a loss or a net cash (only the measures that can be below zero)")
    for qualifier in qualifier_defs().values():
        s.add_argument(qualifier.option, help=qualifier.help)
    s.add_argument("--absent", action="store_const", const=True,
                   help="there is none in that year: --page and the --quote that shows it, and no figure "
                        "(only the measures the catalogue marks)")
    s.add_argument("--currency", help="the currency the figure is printed in (default: the reporting one)")
    s.add_argument("--pdf", help="the filed document, a PDF with a text layer")
    s.add_argument("--page", type=int, help="the page of the PDF that prints the figure")
    s.add_argument("--quote", action="append", help="a passage that prints a figure; repeat for each")
    s.add_argument("--reason", help="why this figure; if the report prints another, say it and its page")
    s.add_argument("--definition", help="the passage where the company defines the measure")
    s.add_argument("--definition-page", type=int, help="the page of that passage")
    s.add_argument("--group-quote",
                   help="a group figure in the parent's document: the passage that says it is the group's")
    s.add_argument("--group-page", type=int, help="the page of the --group-quote passage")
    s.add_argument("--basis", help="nta, nrv, ndv or assets_less_debt (nav and nav_per_share)")
    s.add_argument("--appraiser", help="who valued the assets (nav and nav_per_share)")
    s.add_argument("--holders", help="parent or all (nav)")
    s.add_argument("--later", help="<N>@<page>: the debt of debt_due_3y extended after the close")
    s.add_argument("--later-quote", help="the passage of that event")
    s.add_argument("--later-page", type=int, help="its page")
    s.add_argument("--later-until", type=int, help="the year it now falls due")
    s.add_argument("--url", help="the address the PDF came from (http or https): stored with its text")
    s.add_argument("--published", help="the date the report was published, YYYY-MM-DD (with --url)")
    s.add_argument("--readings", nargs=2, help="the folders of the two blind readers of a picture, in place "
                                               "of --quote")
    s.add_argument("--cell", help="'<row label>|<column heading>' of the figure in the picture")
    s.add_argument("--sum-row", action="append", help="'<column>; <column> = <column>' of the figure's row")
    s.add_argument("--sum-column", action="append", help="'<row>; <row> = <row>' of the figure's column")
    s.add_argument("--ratio", action="append", help="'<row> / <row>' of the figure's column")
    s.add_argument("--anchor", help="'<row>|<column>=<chart line>': a cell that is a tagged figure of the "
                                    "year")
    s.set_defaults(func=cmd_printed_measure)
    s = sub.add_parser("image-table", help="list the pictures of a page, or cut one for a blind reader")
    s.add_argument("pdf", help="the filed document")
    s.add_argument("--page", type=int, required=True)
    s.add_argument("--image", type=int, help="the number of the picture on the page")
    s.add_argument("--out", help="a folder in which the engine makes the reader's own")
    s.set_defaults(func=cmd_image_table, on_files=True)
    s = sub.add_parser("image-return", help="a blind reader saves its JSON object (stdin) in its folder")
    s.add_argument("--copy", required=True, help="the folder the reader was given")
    s.add_argument("--model", required=True, help="the model that read: sonnet or opus")
    s.set_defaults(func=cmd_image_return, on_files=True)
    s = sub.add_parser("group-part", help="record a part of the sum of the parts, read on a page")
    s.add_argument("rest", nargs="+",
                   help="<company> | <company> lender none|material|unknown | <company> remove <id>")
    for option in ("--name", "--method", "--held", "--line", "--value", "--share", "--carrying", "--less",
                   "--scale", "--definition", "--other-class", "--reason", "--pdf"):
        s.add_argument(option)
    for option, says in (
            ("--shares", "shares held, a whole number; under a --scale, one below 10,000,000 says "
                         "<N>@<page>:thousands or :units"),
            ("--price", "price of a share at the close; <N>@<page>:pence if printed in pence"),
            ("--issued", "shares issued by the part; a whole number, with the scale rule of --shares"),
            ("--treasury", "treasury shares, taken off --shares with --self; with the rules of --shares"),
            ("--group-goodwill", "goodwill the group carries for the --from subsidiary"),
            ("--adjusted", "the company's adjusted profit, with --adjusted-name; of --self or consolidated"),
            ("--adjusted-name", "what the company calls the --adjusted profit"),
            ("--created-by-group", "the passage that says the group created or floated the subsidiary"),
            ("--settled-by", "another document (the part's report or exchange) that names the part most"),
            ("--settled-quote", "passage of --settled-by that prints --issued, or the number of --shares")):
        s.add_argument(option, help=says)
    s.add_argument("--created-by-group-page", type=int, help="the page of the --created-by-group passage")
    s.add_argument("--settled-page", type=int,
                   help="page of --settled-by with the same --shares beside the group; no --issued")
    s.add_argument("--from", dest="from_company",
                   help="the stored subsidiary of a consolidated part: same close and currency")
    s.add_argument("--self", dest="own", action="store_true",
                   help="the own market value of the company: nothing of the balance sheet")
    s.add_argument("--currency", help="of --value and --price, when not that of the accounts; --carrying, "
                                      "--less and --adjusted are always in the reporting currency")
    for option in ("--fiscal-year", "--page", "--definition-page", "--other-class-page"):
        s.add_argument(option, type=int)
    s.add_argument("--quote", action="append")
    s.set_defaults(func=cmd_group_part)
    s = sub.add_parser("status", help="which companies and years are already fetched")
    s.set_defaults(func=cmd_status)
    s = sub.add_parser("render-note", help="put the engine's figures and tables into a note")
    s.add_argument("note", help="the Markdown note, rewritten in place")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_note, on_files=True, no_config=True)
    s = sub.add_parser("snapshot", help="store a web page or document so a note can quote it")
    s.add_argument("url", help="the page or document to fetch and store")
    s.add_argument("--run", required=True, help="the run file written by `report-tables --run`")
    s.add_argument("--tier", required=True, help="source tier: A official, B company, C independent, "
                                                  "D voices of customers and employees")
    s.add_argument("--published", help="publication date, YYYY-MM-DD, when the page states it")
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("name-source", help="the name the PDF prints for a source instead of its id")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.add_argument("source", help="the id of the document or snapshot, as the run has it")
    s.add_argument("name", help="a short name, in Spanish, that says which document it is")
    s.set_defaults(func=cmd_name_source, on_files=True, no_config=True)
    s = sub.add_parser("render-pdf", help="print the checked note as the PDF report")
    s.add_argument("note", help="the note, as check-note passed it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_pdf, on_files=True, no_config=True)
    s = sub.add_parser("check-pdf", help="check the printed report: tables whole, summary on pages 1-2")
    s.add_argument("report", help="the PDF written by render-pdf")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_pdf, on_files=True, no_config=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
    s.add_argument("note", help="the rendered Markdown note")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_note, on_files=True, no_config=True)
    s = sub.add_parser("interrogation", help="check the record of the interrogation and write section 11 "
                                             "into the run")
    s.add_argument("note", help="the note; its record is <note>.interrogation.json beside it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_interrogation, on_files=True, no_config=True)
    s = sub.add_parser("audit-copy", help="copy the note, the run and its sources for the auditors")
    s.add_argument("note", help="the note, as check-note passed it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.add_argument("--out", required=True, help="a new or empty folder for the copy")
    s.add_argument("--store", help="the database (valor.sqlite) to copy for the read-only commands; "
                                   "without it, a judge's copy: the only kind judge-brief takes")
    s.add_argument("--follow-up", action="store_true",
                   help="for what was recorded or answered after the panel: the note the auditors read, "
                        "with the run as it is now")
    s.set_defaults(func=cmd_audit_copy, on_files=True, no_config=True)
    s = sub.add_parser("audit-return", help="an auditor saves its JSON object (stdin) in its own copy")
    s.add_argument("--copy", required=True, help="the auditor's own copy (the folder it was given)")
    s.add_argument("--append", action="store_true",
                   help="stdin is {\"questions\": [...]}: add them after the questions already saved")
    s.set_defaults(func=cmd_audit_return, on_files=True, no_config=True)
    s = sub.add_parser("audit-collect", help="take an auditor's returned.json, as it is, into evidence/")
    s.add_argument("returned", help="the returned.json in the auditor's copy")
    s.add_argument("--auditor", required=True, help="the id of the auditor in the record (A, B, C)")
    s.add_argument("--note", required=True, help="the note; evidence/ goes in its folder")
    s.set_defaults(func=cmd_audit_collect, on_files=True, no_config=True)
    s = sub.add_parser("judge-brief", help="build what the judge of one round reads, from the record")
    s.add_argument("note", help="the note; its record is <note>.interrogation.json beside it")
    s.add_argument("--question", required=True, help="the id of the question in the record")
    s.add_argument("--round", required=True, type=int, help="the round (1 or 2)")
    s.add_argument("--copy", required=True, help="the judge's copy; the brief goes in its briefs/")
    s.set_defaults(func=cmd_judge_brief, on_files=True, no_config=True)
    s = sub.add_parser("pdf-pages", help="the pages of the report as PNG files, for the visual review")
    s.add_argument("report", help="the PDF written by render-pdf")
    s.add_argument("--out", required=True, help="a new or empty folder for the images")
    s.add_argument("--dpi", type=int, default=PAGE_DPI, help=f"resolution (default {PAGE_DPI})")
    s.set_defaults(func=cmd_pdf_pages, on_files=True, no_config=True)
    s = sub.add_parser("pdf-fetch", help="download a public PDF into the document store")
    s.add_argument("url", help="the address of the PDF (a 403 or a 429 is final: ask Josemi for the file)")
    s.add_argument("--accounts", choices=["parent"],
                   help="the PDF holds the parent company's own accounts, not the group's")
    s.set_defaults(func=cmd_pdf_fetch, on_files=True)
    s = sub.add_parser("register-print", help="print the tagged page of a register to a PDF, by page blocks")
    s.add_argument("address", help="the address the register gives the page at (recorded with its figures)")
    s.add_argument("--close", type=date.fromisoformat,
                   help="the close of the year the page must be of (YYYY-MM-DD); needed to print")
    s.add_argument("--lei", help="the LEI of the company that files it (or --name with --tax-id)")
    s.add_argument("--name", help="its registered name, as the page prints it (with --tax-id)")
    s.add_argument("--tax-id", help="its tax number, as the page prints it")
    s.add_argument("--file", help="the page already on disk: nothing is downloaded")
    s.add_argument("--accounts", choices=["parent"],
                   help="the page holds the parent company's own accounts, not the group's")
    s.add_argument("--blocks", help="print these blocks alone, such as 12,144-146: the others are blank "
                                    "pages, so that the page of a block is its number")
    s.add_argument("--find", action="append", metavar="WORDS",
                   help="list the blocks that hold the words (each --find must be held), with no PDF")
    s.set_defaults(func=cmd_register_print, on_files=True)
    s = sub.add_parser("pdf-mark", help="say that a PDF holds the parent's accounts or was replaced")
    s.add_argument("pdf", help="the PDF")
    s.add_argument("mark", choices=["parent", "replaced"], help="what it is")
    s.add_argument("--remove", action="store_true", help="take the mark back (kept with its date)")
    s.set_defaults(func=cmd_pdf_mark, on_files=True)
    s = sub.add_parser("pdf-locate", help="the PDF pages that print a page number of the report")
    s.add_argument("pdf", help="the PDF")
    s.add_argument("printed", type=_printed_page_arg,
                   help="the number printed on the page; F-<n> for a financial page of a prospectus")
    s.set_defaults(func=cmd_pdf_locate, on_files=True)
    s = sub.add_parser("pdf-text", help="the text of a PDF page as quotations are compared with it")
    s.add_argument("pdf", help="the PDF")
    s.add_argument("--page", type=int, required=True, help="the PDF page")
    s.set_defaults(func=cmd_pdf_text, on_files=True)
    s = sub.add_parser("pdf-rasterise", help="pages of a PDF as PNG files, for reading what text cannot give")
    s.add_argument("pdf", help="the PDF")
    s.add_argument("--pages", required=True, help="PDF pages, such as 5-7 or 2,5-6")
    s.add_argument("folder", help="a new or empty folder for the images")
    s.set_defaults(func=cmd_pdf_rasterise, on_files=True)
    s = sub.add_parser("pdf-import", help="a report's candidates into the store; its company's PDF years "
                                          "assembled again")
    s.add_argument("company", help="the stored company, or the ISIN or ticker of a new PDF-only one")
    s.add_argument("candidates", help="the candidates file (JSON) the skill wrote")
    s.add_argument("--no-esef", action="store_true",
                   help="an issuer of the ESEF regime with no ESEF report at all: a PDF-only company")
    s.add_argument("--kind", help="a PDF-only company that is mostly stakes: general, holding (not ready) or "
                                  "auto")
    s.add_argument("--kind-reason", help="why: it is a judgement")
    s.add_argument("--listed-quote", help="an offshore seat only: the passage naming the European market")
    s.add_argument("--listed-page", type=int, help="its page of the PDF")
    s.set_defaults(func=cmd_pdf_import)
    s = sub.add_parser("pdf-recheck", help="the PDF years of a company assembled again from what is stored")
    s.add_argument("company")
    s.set_defaults(func=cmd_pdf_recheck)
    s = sub.add_parser("check-delivery", help="whether the analysis can be delivered: every step, read back")
    s.add_argument("note", help="the final note")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_delivery, on_files=True, no_config=True)
    return p


def _is_on(value: str | None) -> bool:
    return value is not None and value.strip().lower() in ("1", "true", "yes", "on")


def _fail(code: str, message: str, exit_code: int, secrets: Sequence[str | None],
          tokens: Sequence[str | None] = (), **extra: Any) -> int:
    _emit({"error": code, "message": redact(message, secrets, tokens), **extra})
    return exit_code


def _copy_config(folder: str, online: bool = False) -> Config:
    """The configuration of ``valor --copy <folder>``: the store of that audit copy and nothing from the
    environment or the configuration file (the copy wins over both). Offline, except for ``snapshot``
    (``online``), which exists to download a page and always has: it uses its own web user agent."""
    if not folder.strip():
        raise CliError("copy_option_not_copy", "--copy needs the audit copy `valor audit-copy` made for you")
    path = Path(folder)
    manifest = read_manifest(path)
    if manifest is None:
        raise CliError("copy_option_not_copy", f"{path} is not an audit copy (no MANIFEST.json of format "
                       "valor-audit-copy/1): it is the folder `valor audit-copy` made for you")
    if manifest.get("store") is None:
        raise CliError("copy_option_not_copy", f"{path} has no store (it was made without --store, as the "
                       "copy of a judge is): there is nothing for the commands to read")
    return Config(data_dir=path / "data", offline=not online)


# The commands the read-only library (and so the MCP server) may run: they read the store, or a note and its
# run file, and never write the store (spec, «Interfaces»: the write operations are CLI-only).
READ_ONLY_COMMANDS = ("status", "find", "accounts", "gaps", "metrics", "latest", "graham", "compare",
                      "report-tables", "render-note", "check-note")
# Options a read-only call may not pass: another store (``--copy``), text instead of JSON (``--table``),
# the help (``--help`` or ``-h``: printed, then ``SystemExit``).
NOT_IN_READ_ONLY = ("--copy", "--table", "--help")


def _forbidden(arg: str) -> bool:
    """An option of ``NOT_IN_READ_ONLY`` or ``-h``, also abbreviated (argparse takes ``--tab`` for
    ``--table``) or with its value glued on (``--copy=X``)."""
    head = arg.split("=", 1)[0]
    if head.startswith("-") and not head.startswith("--"):
        return "h" in head[1:]  # -h, alone or among other short options; -1 is a number
    return len(head) > 2 and any(option.startswith(head) for option in NOT_IN_READ_ONLY)


@dataclass(frozen=True)
class Answer:
    exit_code: int
    payload: dict[str, Any]


def run_read_only(argv: Sequence[str], env: Mapping[str, str]) -> Answer:
    """Run a read command as ``valor`` would, offline and on a read-only store, and answer with the JSON
    it would have printed (a list is wrapped as ``{"result": [...]}``)."""
    argv = list(argv)
    if not argv or argv[0] not in READ_ONLY_COMMANDS or any(_forbidden(a) for a in argv):
        shown = argv[0] if argv else "(none)"
        return Answer(EXIT_ERROR, {"error": "not_read_only",
                                   "message": f"`valor {shown}` is not a read command, or an option of it "
                                              "writes or prints text: use the command line"})
    sink: list[str] = []
    token = _EMITTED.set(sink)
    try:
        code = main(argv, env={**env, "VALOR_OFFLINE": "1"}, read_only=True)
    finally:
        _EMITTED.reset(token)
    if len(sink) != 1:
        return Answer(EXIT_ERROR, {"error": INTERNAL, "message": f"the command answered {len(sink)} times"})
    payload = json.loads(sink[0])
    return Answer(code, payload if isinstance(payload, dict) else {"result": payload})


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None, *,
         read_only: bool = False) -> int:
    environ = os.environ if env is None else env
    secrets: list[str | None] = [environ.get("VALOR_SEC_USER_AGENT")]
    # exact tokens: seeded before the config is read, so an error raised while loading cannot leak
    tokens: list[str | None] = [environ.get("VALOR_ALPHAVANTAGE_KEY")]
    try:
        args = build_parser().parse_args(argv)
        if read_only and (args.command not in READ_ONLY_COMMANDS or args.audit_copy is not None
                          or getattr(args, "table", False)):
            raise CliError("not_read_only", f"`valor {args.command}` is not a read command: use the "
                                            "command line")
        copied = (_copy_config(args.audit_copy, online=args.func is cmd_snapshot)
                  if args.audit_copy is not None else None)
        if getattr(args, "no_config", False):  # only files: not even the configuration is read
            # the delivery commands ask the store what each company of the run is (``_named_since``)
            args.db_path = copied.db_path if copied else db_path_of(env)
            args.func(None, args)
            return EXIT_OK
        config = copied or load_config(env)
        secrets.append(config.sec_user_agent)
        tokens.append(config.alpha_vantage_key)  # a key has no "@": replaced whatever its length
        if getattr(args, "on_files", False):  # a note and a run file: no store, no network
            args.func(config, args)
        else:
            ctx = build_context(config, sec=args.func not in (cmd_fetch, cmd_find, cmd_pdf_import,
                                                              cmd_pdf_recheck),
                               read_only=read_only)
            try:
                args.func(ctx, args)
            finally:
                ctx.store.close()
    except CliError as exc:
        return _fail(exc.code, str(exc), exc.exit_code, secrets, tokens, **exc.extra)
    except OutOfScope as exc:
        return _fail("out_of_scope", str(exc), EXIT_OUT_OF_SCOPE, secrets, tokens)
    except NoAnnualReports as exc:
        return _fail("no_annual_reports", str(exc), EXIT_ERROR, secrets, tokens)
    except (ClientError, GleifError, KindError) as exc:  # filings.xbrl.org, GLEIF or --kind, by its code
        return _fail(exc.code, str(exc), EXIT_ERROR, secrets, tokens, **getattr(exc, "extra", {}))
    except (*ERROR_CODES, pdf_text.TextError, pdf_fetch.PdfFetchError) as exc:
        return _fail(error_code(exc), str(exc), EXIT_ERROR, secrets, tokens)
    except Exception as exc:  # a fault of the program: one redacted line, a traceback on request
        if _is_on(environ.get("VALOR_DEBUG")):  # the usual JSON line, and the traceback beside it
            print(redact(traceback.format_exc(), secrets, tokens), file=sys.stderr)
        return _fail(INTERNAL, str(exc), EXIT_ERROR, secrets, tokens)
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
