"""Fetch pipeline for ESEF/UKSEF companies: the reports of filings.xbrl.org, one per fiscal year,
normalised on the IFRS mapping, checked, and stored with their XHTML report for citations.

The same guarantees as the SEC pipeline: one transaction for every write (a failed fetch leaves the
store as it was), every figure keeps its report (the ``fxo_id``) and concept, nothing fills a gap. What
is particular to ESEF:

* the register is best-effort: a company it does not list is ``source_unavailable:not_indexed``, and
  the skill goes to the national officially appointed mechanism (spec), never another source silently;
* one consolidated report per year (``choose_reports``); a parent-only or untagged report is left out
  and said; twins that disagree on a figure make that figure a conflict with both values;
* a line given only in the notes is ``note_only`` in the years of an ESEF report (mapping_ifrs.toml);
* an unmapped extension is a gap with the evidence of the package: its label, its definition and the
  IFRS element it is anchored to (never applied: the skill proposes an override, the interrogation
  attacks it);
* a financial company is told by its own statements (``scope.py``), not by a sector code, and so is the
  kind of a property company (``realestate.py``), which is stored only when it says something;
* a property company reads the balances its report gives again, when they prove to be whole
  (``restated.py``);
* a second fetch keeps what the first one was told and this one is not (the name, the exchange
  ticker, the ISIN and the link to the 20-F of the cross-check): fetching again after an override never
  loses them.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from datetime import date
from functools import partial
from pathlib import Path
from typing import Any

from valor import banktags, kinds, realestate, stakes
from valor import insurer as filed
from valor.adjustments import possible_adjustments
from valor.basis import basis_coverage, detect_basis_events
from valor.chart import Chart, Mapping, note_only_lines, with_rents
from valor.debtsigns import mark_debt_signs
from valor.derive import derive
from valor.documents import DocumentTooLarge, store_document
from valor.esef import restated
from valor.esef.client import NOT_INDEXED, ClientError, EsefClient, YearChoice, absolute, choose_reports
from valor.esef.combined import ambiguous, combined_reading, names
from valor.esef.package import PackageError, read_package
from valor.esef.report import ReportError, read_report
from valor.esef.scope import financial_kind, insurance_tags, let_through, refusal, small_activity
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.integrity import NOT_CHECKED, PASS, SKIPPED, check_integrity
from valor.model import Fact, Flag, Source, Status
from valor.normalise import NormaliseError, extension_gaps, normalise
from valor.overrides import active_concepts, override_effects, overrides_for
from valor.pipeline import NoAnnualReports, OutOfScope, _passed, _remove_created
from valor.reasons import kind_candidate_sentence, kind_changed_sentence, small_activity_sentence
from valor.store import Company, Store

TWIN_CONFLICT = "conflict:twins"


class NotIndexed(Exception):
    """filings.xbrl.org lists no consolidated report of the company (``source_unavailable:not_indexed``)."""


@dataclass
class EsefFetchReport:
    company_id: str
    name: str
    currency: str
    fiscal_years: list[int]
    facts: int
    counts: dict[str, int]
    restated_years: list[int]
    inconsistent_years: list[int]
    not_checked: int
    reports: dict[str, dict[str, Any]]  # fiscal year -> the report used, its day and its twins
    ignored: list[dict[str, str]]  # filings left out (parent-only, untagged, another entity)
    extension_scan: dict[str, str]  # filing or file -> ok, or why it could not be read (as the SEC report)
    overrides: list[dict[str, Any]]
    dropped_other_currency: int
    fetched_on: str
    documents: int
    source: str = Source.ESEF_XBRL.value
    notes: list[str] = field(default_factory=list)
    pdf: dict[str, Any] | None = None  # the PDF years assembled again (``after_store``), if it has any
    kind: dict[str, Any] | None = None  # a property company, or a candidate or answer (``realestate``)

    def as_dict(self) -> dict[str, Any]:
        out = self.__dict__.copy()
        if self.kind is None:  # a general company answers as before
            del out["kind"]
        return out


def _read_all(client: EsefClient, fetcher: CachedFetcher, lei: str, scan: dict[str, str]):
    """Every filing of the register read as a report; what cannot be read is said in ``scan``."""
    read = []
    rows = client.filings(lei)
    if not rows:
        raise NotIndexed(f"filings.xbrl.org lists no filing for the LEI {lei} ({NOT_INDEXED}): get the "
                         "annual reports from the national officially appointed mechanism")
    for row in sorted(rows, key=lambda r: r.filing_id):
        if row.json_url is None:
            scan[row.filing_id] = "source_unavailable:no xBRL-JSON in the register"
            continue
        try:
            body = fetcher.get(absolute(row.json_url), max_age_days=None).body
            read.append((row, read_report(body, filing_id=row.filing_id)))
            scan[row.filing_id] = "ok"
        except SourceRefused:
            raise  # the source said stop: no further request
        except FetchError as exc:
            scan[row.filing_id] = f"source_unavailable:{exc}"
        except (ReportError, ClientError) as exc:
            scan[row.filing_id] = f"unreadable:{exc.code}:{exc}"
    return read


def _twin_conflicts(facts: list[Fact], chosen: dict[date, YearChoice]) -> list[Fact]:
    """A figure whose concept and period its report's twin gives with another value is a conflict
    with both values (two filings of the same standing disagreeing), never the winner's alone."""
    disagree = {(c.row.filing_id, d["concept"], d["start"], d["end"]): d
                for c in chosen.values() for d in c.disagreements}
    out = []
    for f in facts:
        found = disagree.get((f.document, f.concept, f.period_start, f.period_end))
        if f.value is None or found is None:
            out.append(f)
            continue
        alternatives = [{"document": doc, "value": value, "concept": f.concept}
                        for doc, values in sorted(found["values"].items()) for value in values]
        out.append(replace(f, value=None, status=Status.CONFLICT, reason=TWIN_CONFLICT,
                           detail={**f.detail, "alternatives": alternatives}))
    return out


def _disputed(chosen: dict[date, YearChoice]) -> set[tuple[str, str, str]]:
    """(filing, concept, closing day) of every balance a report's twin gives with another value."""
    return {(c.row.filing_id, d["concept"], d["end"]) for c in chosen.values() for d in c.disagreements
            if d["start"] is None}


def _carve_out(facts: list[Fact], combined: dict[str, tuple[set[tuple[str, int]], int]],
               chosen: dict[date, YearChoice], unreadable: list[str]
               ) -> tuple[list[Fact], list[int], list[str]]:
    """``carve_out`` on the valued figures of a year that (a) no report of its own covers (it is only ever
    the comparative of the report after it) and (b) the text of that report calls combined financial
    statements. A year with a report of its own is a standalone year however often an auditor names it next
    to the phrase (said, not marked: an engine that cannot tell does not guess); a later report giving the
    year again as a normal one does not clear it (any read of the year from a combined source keeps the
    flag, as in ``pdf.assemble._flags``). If a filing of the register could not be read, whether a year has
    a report of its own is not known: nothing is marked and it is said. A report whose comparative could
    be one and whose text speaks of combined statements without a readable year is said too."""
    own = {c.report.fiscal_year for c in chosen.values()}
    marked: dict[int, set[tuple[str, int]]] = {}
    notes: list[str] = []
    for c in chosen.values():
        before = c.report.fiscal_year - 1
        years, unread = combined.get(c.row.filing_id, (set(), 0))
        hit = any(names(f, years) for f in facts if f.fiscal_year == before and f.value is not None)
        if hit and before in own:
            notes.append(f"{c.row.filing_id}: its text calls fiscal year {before} combined "
                         "financial statements but that year has a report of its own: "
                         "not marked, check by hand")
        elif hit and unreadable:
            notes.append(f"{c.row.filing_id}: its text calls fiscal year {before} combined "
                         f"financial statements, but {', '.join(unreadable)} could not be read, so whether "
                         "that year has a report of its own is not known: not marked, check by hand")
        elif hit:
            marked.setdefault(before, set()).update(years)
        elif before not in own and any(ambiguous(f, years) for f in facts
                                       if f.fiscal_year == before and f.value is not None):
            notes.append(f"{c.row.filing_id}: its text calls a year combined financial statements with a "
                         f"bare year label, which in a January-March year-end may name fiscal year "
                         f"{before} or the year that starts after it: label ambiguous, not marked, "
                         "check by hand")
        elif unread and before not in own:
            notes.append(f"{c.row.filing_id}: its text speaks of combined financial statements with no "
                         f"year I can read next to it ({unread} place(s)): if fiscal year {before} is a "
                         "combined year the C mark is missing, check by hand")
    out = [replace(f, flags=(*f.flags, Flag.CARVE_OUT))
           if f.value is not None and f.fiscal_year in marked and names(f, marked[f.fiscal_year])
           and Flag.CARVE_OUT not in f.flags else f for f in facts]
    return out, sorted({f.fiscal_year for f in out if Flag.CARVE_OUT in f.flags}), notes


def fetch_esef(store: Store, client: EsefClient, fetcher: CachedFetcher, docs_dir, chart: Chart,
               mapping: Mapping, lei: str, *, name: str | None = None, isin: str | None = None,
               ticker: str | None = None, years: int = 12, fetched_on: date | None = None,
               kind: str | None = None, also: str | None = None, kind_reason: str | None = None,
               after_store: Callable[[str], tuple[list[Fact], dict[str, Any] | None]] | None = None
               ) -> EsefFetchReport:
    """``after_store(company_id)`` runs in the same transaction once the ESEF figures are stored: it
    assembles the company's PDF years again (check 3 compares them with these figures) and gives their
    figures, which the label overrides are counted over too, and what it says (``report.pdf``).
    ``kind``, ``also`` and ``kind_reason`` answer or correct the kind of the company (``realestate.choose``,
    which raises ``KindError`` before anything is read)."""
    choice = realestate.choose(kind, also, kind_reason)
    scan: dict[str, str] = {}
    chosen, ignored = choose_reports(_read_all(client, fetcher, lei, scan), lei)
    if not chosen:
        raise NoAnnualReports(f"filings.xbrl.org holds no consolidated report of {lei} that can be "
                              f"read ({', '.join(sorted(set(scan.values()))) or 'none'})")
    window = sorted(chosen)[-years:]
    latest = chosen[window[-1]].report.facts
    company_id = f"lei:{lei}"
    before = store.company(company_id)
    kept = before.detail.get("sources") if before is not None and before.detail else None
    stored = realestate.kind_in(before) if before is not None else None
    # what a person answers, now or in an earlier fetch, lets in the financial company the tags show
    financial = financial_kind(latest)
    beside = None  # the tags of another kind that a person's answer lets through, in words
    recorded_as = None if stored is None else kinds.record_kind(stored.kind, stored.candidate)
    asked = choice.kind if choice is not None else recorded_as
    if financial is not None and not let_through(financial[0], None if choice is None else choice.kind,
                                                 recorded_as):
        shown, evidence = financial
        insurer = asked in kinds.SPECS and kinds.SPECS[asked].insurance  # then the filing says bank
        # a small activity is let through only for what a person says: an insurer, or a general company
        # with the tags of an insurer (a captive)
        general = shown in kinds.SPECS and kinds.SPECS[shown].insurance
        answered = insurer or (general and realestate.said_general(choice, stored))
        tags = small_activity(latest, shown) if answered else None
        if tags is None and insurer:
            raise realestate.KindError(
                "kind_refused", f"{name or lei} is a bank too: its filing tags {evidence.split()[0]}, which "
                f"here only banks tag ({evidence}), so it is not analysed as an insurer. That goes through "
                "only with no customers' deposits and each such tag under 5 % of the total assets. `valor "
                "fetch <company> --kind auto` drops a kept answer", reason="insurer_with_bank")
        if tags is None:
            hints = ""
            if general and small_activity(latest, shown) is not None:
                hints += (". If it is no insurer, say so: `valor fetch <company> --kind general "
                          '--kind-reason "why"`')
            if general and kinds.is_open(shown):
                hints += ('. If it is one, `valor fetch <company> --kind insurer --kind-reason "why"` '
                          "analyses it")
            raise OutOfScope(refusal(name or lei, shown, evidence) + hints)
        beside = small_activity_sentence(shown, tags)
    found = realestate.resolve(realestate.kind_of(latest), choice, stored,
                               (fetched_on or date.today()).isoformat())
    # The kind the rule gave before and gives no more, or a candidate that went without an answer: asked by
    # nobody, so it has to be said.
    moved = (stored if stored is not None and choice is None and stored.set_by_hand is None
             and (stored.kind != found.kind or (stored.candidate and not found.candidate)) else None)
    if before is not None:  # what this fetch is not told, the last one was
        name = name or (before.name if before.name != lei else None)
        ticker = ticker or before.ticker
        isin = isin or before.isin
    if (kinds.spec(kinds.record_kind(found.kind, found.candidate)).insurance
            and filed.none_in_ifrs17([chosen[end].report for end in window])):
        raise realestate.KindError(
            "no_ifrs17_report", f"no report of {name or lei} at filings.xbrl.org is in IFRS 17 (every one "
            "is of a year that began before 2023): an insurer is analysed from 2022 as IFRS 17 gives it")
    docs_dir = Path(docs_dir)
    created: list[Path] = []
    try:
        with store.atomic():
            store.upsert_company(Company(company_id, name or lei, ticker=ticker, lei=lei, isin=isin,
                                         accounting_standard="ifrs-full"))
            return _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored, scan,
                              company_id, name or lei, isin, ticker, lei, years, created,
                              fetched_on or date.today(), found, moved, kept, after_store, beside)
    except BaseException:
        if not store.committed:
            _remove_created(created)
        raise


def _store_run(store, fetcher, docs_dir, chart, mapping, chosen, window, ignored, scan, company_id,
               name, isin, ticker, lei, years, created, fetched_on, kind, moved=None, kept=None,
               after_store=None, beside=None
               ) -> EsefFetchReport:
    reports_read = [chosen[end].report for end in window]
    if kinds.spec(kind.kind).rents_are_revenue:
        mapping = with_rents(mapping)
    # decided from the plain facts: only a property company reads the restated balances
    restates = kinds.spec(kind.kind).restates
    insurer = kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).insurance
    if insurer:  # one basis per year, and a total of liabilities that adds up (spec of insurers, B and F)
        raw = filed.fit_liabilities(filed.clean(reports_read))
    else:
        raw = restated.merged(reports_read) if restates else [f for r in reports_read for f in r.facts]
    evidence: dict[str, dict[str, Any]] = {}
    documents = 0
    combined: dict[str, tuple[set[tuple[str, int]], int]] = {}  # filing -> its combined years, phrases unread
    for end in window:  # oldest first: the newest report's evidence is the one kept
        choice = chosen[end]
        row = choice.row
        if row.package_url:
            try:
                body = fetcher.get(absolute(row.package_url), max_age_days=None).body
                info = read_package(body, choice.report.prefixes)
                evidence.update({c: info.evidence(c) for c in
                                 {*info.anchors, *info.labels, *info.definitions}})
                scan[f"{row.filing_id}:package"] = "ok"
            except SourceRefused:
                raise  # the source said stop: no further request
            except (FetchError, ClientError, PackageError) as exc:
                scan[f"{row.filing_id}:package"] = f"source_unavailable:{exc}"
        else:
            scan[f"{row.filing_id}:package"] = "source_unavailable:no package in the register"
        if row.report_url:
            try:
                doc = store_document(store, fetcher, docs_dir, company_id=company_id, kind="esef_report",
                                     url=absolute(row.report_url), accession=row.filing_id,
                                     filed=row.day, created=created)
                combined[row.filing_id] = combined_reading(Path(doc.text_path).read_text(encoding="utf-8"))
                documents += 1
                scan[f"{row.filing_id}:report"] = "ok"
            except SourceRefused:
                raise  # the source said stop: no further request
            except (FetchError, ClientError) as exc:
                scan[f"{row.filing_id}:report"] = f"source_unavailable:{exc}"
            except DocumentTooLarge as exc:  # DocumentTooDeep is one; any other error is a bug and rises
                scan[f"{row.filing_id}:report"] = f"unscannable:{type(exc).__name__}:{exc}"

    overrides = overrides_for(store, company_id, include_removed=True)
    normalising = partial(normalise, company_id, chart=chart, mapping=mapping, overrides=overrides,
                          years=years, source=Source.ESEF_XBRL, note_only=note_only_lines(mapping, chart))
    try:
        result = normalising(raw=raw)
    except ValueError as exc:
        raise NormaliseError(f"these facts cannot be normalised ({exc})") from exc
    facts = _twin_conflicts(result.facts, chosen)
    unreadable = sorted(k for k, v in scan.items() if ":" not in k and v != "ok")  # filings, not their files
    facts, carve_out_years, carve_notes = _carve_out(facts, combined, chosen, unreadable)
    facts, identity_results = check_integrity(facts, chart, mapping, raw, active_concepts(overrides))
    facts = mark_debt_signs(derive(facts), raw, result.currency, overrides)
    changes: list[dict[str, Any]] = []
    if restates:
        facts, changes = restated.apply(chart, reports_read, facts, result.currency,
                                        lambda older: derive(normalising(raw=older).facts))
    gaps = [{**g, "detail": evidence.get(g["concept"], {"label": None, "definition": None,
                                                        "anchors": []})}
            for g in extension_gaps(raw, overrides)]

    counts = Counter(str(f.status) for f in facts)
    notes = [f"filing {i['filing']} left out: {i['why']}" for i in ignored]
    bank_tags = kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).bank_tags
    charted = {c.concept for line in chart.lines for c in mapping.for_line(line.id)}
    for end in window:
        c = chosen[end]
        said = [d for d in c.disagreements
                if not (bank_tags and banktags.only_rounding(d, result.currency, charted))]
        if said:
            notes.append(f"{c.row.filing_id} and its twin(s) {', '.join(c.twins)} disagree on "
                         f"{len(said)} figure(s): those figures are conflicts")
    if result.dropped_other_currency:
        notes.append(f"{result.dropped_other_currency} facts in a currency other than {result.currency} "
                     "were left out")
    if carve_out_years:
        notes.append(f"fiscal year(s) {', '.join(map(str, carve_out_years))}: a report calls them combined "
                     "(carve-out) financial statements, so their figures carry the C mark")
    notes += carve_notes
    if beside is not None:
        notes.append(beside)
    unread = sorted(k for k, v in scan.items() if v != "ok")
    if unread:
        notes.append(f"{len(unread)} files could not be read: {'; '.join(f'{k}: {scan[k]}' for k in unread)}")
    # A general company with nothing to say keeps the detail it had before there were kinds.
    said = not kinds.spec(kind.kind).plain or kind.candidate is not None or kind.set_by_hand is not None
    signs = kinds.keeps_property_signs(kind.kind, kind.candidate)
    # a bank and an insurer are valued on their tangible equity, at every close that has figures
    intangibles = (stakes.balance_signs(raw, result.currency,
                                        {date.fromisoformat(f.period_end) for f in facts},
                                        (stakes.INTANGIBLES_TOTAL,), zeros=True,
                                        disputed=_disputed(chosen))
                   if kinds.spec(kinds.record_kind(kind.kind, kind.candidate)).intangibles_total else {})
    if moved is not None:
        # a candidate of ``also`` alone leaves the kind taken: only the second business is open
        open_now = "kind" in (kind.candidate or {})
        open_before = bool(moved.candidate) and not open_now and (
            "kind" in moved.candidate or (not kind.candidate and moved.kind == kind.kind))
        notes.append(kind_changed_sentence(None if open_before else moved.kind, moved.evidence,
                                           None if open_now else kind.kind, kind.evidence))
    if kind.candidate is not None:
        notes.append(kind_candidate_sentence(kind.evidence, kind.candidate))
    reports: dict[str, dict[str, Any]] = {}
    for end in reversed(window):
        year = str(chosen[end].report.fiscal_year)
        if year in reports:  # a change of fiscal year: two reports of one year
            if not bank_tags:
                continue
            year = f"{year} {end.isoformat()}"  # the latest keeps the year; the other one is kept too
        reports[year] = {
            "filing": chosen[end].row.filing_id, "period_end": end.isoformat(), "day": chosen[end].row.day,
            "country": chosen[end].row.country, "twins": chosen[end].twins,
            "disagreements": len(chosen[end].disagreements)}
    reports = dict(reversed(reports.items()))
    bank: dict[str, Any] = {}
    if bank_tags:  # only what closes on the day of the total assets of the accounts is read
        read = banktags.tagged([r.facts for r in reports_read], result.currency, banktags.closes(facts),
                               {chosen[end].row.filing_id: [t.facts for t in chosen[end].others]
                                for end in window})
        bank = {"bank": read[0], "bank_reports": read[1], "bank_notes": read.notes}
        notes += banktags.sentences(read)
    newest = chosen[window[-1]]
    store.upsert_company(Company(
        company_id, name, ticker=ticker, lei=lei, isin=isin, accounting_standard="ifrs-full",
        currency=result.currency, fetched_on=fetched_on.isoformat(),
        detail={
            "chart_version": chart.version, "mapping_version": mapping.version,
            "tickers": [ticker] if ticker else [], "source": Source.ESEF_XBRL.value,
            "extension_scan": scan, "dropped_other_currency": result.dropped_other_currency,
            "share_count_check": result.cover_check, "interim": {"figures": 0, "note": "ESEF: annual only"},
            "integrity": [r.as_dict() for r in identity_results if r.outcome not in (PASS, SKIPPED)],
            "integrity_passed": _passed(identity_results), "gate_unchecked": [],
            "label_collisions": {str(k): [e.isoformat() for e in v]
                                 for k, v in sorted(result.label_collisions.items())},
            "currency_tie": list(result.currency_tie), "cover_count": {"status": "not_available"},
            "last_annual": {"accession": newest.row.filing_id, "form": "ESEF", "filed": newest.row.day,
                            "period_end": window[-1].isoformat()},
            "basis_events": [*detect_basis_events(raw, result.labels, facts, "ifrs-full"), *changes],
            "possible_adjustments": possible_adjustments(raw, chart, mapping, result.labels),
            "basis_coverage": basis_coverage(facts, "ifrs-full"), "xbrl_lag": None,
            **bank,
            "esef": {"register": "filings.xbrl.org", "reports": reports, "ignored": ignored,
                     "carve_out": carve_out_years},
            "sector": {"source": "the IFRS elements of the statements (data/financial_concepts.toml)",
                       "financial": insurer, **({"note": beside} if beside else {})},
            **({"insurance": filed.tagged(raw, result.currency)} if insurer else {}),
            **({"sources": kept} if kept else {}),
            **({"kind": kind.as_dict()} if said else {}),
            **({"real_estate": restated.signs(reports_read, result.currency) if restates
                else realestate.raw_signs(raw, result.currency)} if signs else {}),
            **({"balance_signs": held}
               if (held := stakes.balance_signs(raw, result.currency, window)) else {}),
            **({"intangibles_total": intangibles} if intangibles else {}),
            "insurance_tags": insurance_tags(raw),  # kept when empty: absent says stale
        }))
    store.replace_facts(company_id, Source.ESEF_XBRL, facts)
    store.replace_gaps(company_id, gaps)
    pdf_facts, pdf = after_store(company_id) if after_store is not None else ([], None)
    effects = override_effects(overrides, [*facts, *pdf_facts])  # a label override acts on the PDF years
    applied = [{"id": o.id, "key": o.key, "line_item": o.line_item, **effects[o.id]}
               for o in overrides if o.active]
    return EsefFetchReport(
        company_id=company_id, name=name, currency=result.currency,
        fiscal_years=sorted({f.fiscal_year for f in facts}), facts=len(facts), counts=dict(counts),
        restated_years=sorted({f.fiscal_year for f in facts if Flag.RESTATED in f.flags}),
        inconsistent_years=sorted({f.fiscal_year for f in facts
                                   if f.status == Status.OFFICIAL_INCONSISTENT}),
        not_checked=sum(r.outcome == NOT_CHECKED for r in identity_results),
        reports=reports, ignored=ignored, extension_scan=scan, overrides=applied,
        dropped_other_currency=result.dropped_other_currency, fetched_on=fetched_on.isoformat(),
        documents=documents, notes=notes, pdf=pdf, kind=kind.as_dict() if said else None)

