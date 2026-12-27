"""The assembly of a company's PDF figures: check 3, the statuses, carve-out, interims and the quarantine
(Plan 6, Task 11).

``assemble`` is pure: given the stored candidates of a company's reports (and the copy of each PDF under
``pdf_dir/<report_id>.pdf``), it returns the facts, the quarantine and a summary; it touches neither the
store nor the network. The order of the work:

1. Each candidate is mapped to a line (``labels``), parsed (``printed``) and given the sign the plan
   stores; it passes check 0b (consolidated) and check 0 (the text layer shows it) or goes to the
   quarantine. A label with no line is no fact at all: only a quarantine row and a summary entry.
2. A line read twice in one report is one figure when the readings agree within half the coarser unit
   (the twin is a cross-check that passes, kept in ``detail.also_read``); when they disagree every
   reading goes to the quarantine (``duplicate_disagrees``).
3. Check 1 per report (``identities``), the net change of cash into the form of the mapping (printed plus
   the exchange-rate effect of the same report and column, ``detail.as_printed``), check 2 by pairs and
   check 4 over every report (``checks``).
4. A year in several reports is one fact: the figure of the most recent report that presents it (its
   finest reading), the others in ``detail.also_read``. A failure of any reading of the figure leaves it
   ``unverified`` with ``pdf_check_failed:<check>`` and every reading in the quarantine.
5. Check 3: the last year before ESEF that a PDF holds against the comparative that the first ESEF report
   tags for it, line by line; a failure spreads by layout (the same normalised label in the same
   statement), and a pass vouches for the years of the same layout (``design``).
6. The statuses (the table of the plan), then ``derive`` over the PDF facts, annual and interim apart.

A check may refuse a right figure but must never pass a wrong one: where the data does not say, the
figure is refused or left a step lower.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping as Lookup
from collections.abc import Sequence
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor import stakes
from valor.chart import Chart, Mapping
from valor.derive import _refused, derive
from valor.model import NO_FILING_FOR_YEAR, Fact, Flag, Source, Status
from valor.overrides import Override
from valor.pdf import checks, identities, printed
from valor.pdf.candidates import Candidate, CandidateError, ReportHeader, _candidate, _report, check_dates
from valor.pdf.identities import Reading
from valor.pdf.labels import LabelError, LabelTable, Mapped
from valor.pdf.labels import normalise as normalise_label
from valor.store import Company, PdfReport

FORM = "pdf-interim"
# the statements of the chart a row of each statement of a report may be
STATEMENT_OF = {"balance": "bs", "income": "is", "cash_flow": "cf"}
# The only rows a table may give to a line of another statement: the same accounting quantity on both
# (never tax, interest or any pair that differs accrual against cash). One reason each.
CROSSINGS = {
    ("income", "da_total"): "depreciation and amortisation printed on a by-nature income statement is "
                            "the expense the cash flow adds back",
    ("cash_flow", "net_profit"): "the profit for the year that opens an indirect cash flow is the "
                                 "income statement's",
}
# The only lines a row of a note may give: the ones whose figure is printed in the notes (a face line is
# read on the face of its statement: a note may print a wider or narrower figure, e.g. a profit before tax
# that includes discontinued operations). One reason each.
NOTE_LINES = {
    "dep_ppe": "depreciation of PP&E is given in the note on PP&E",
    "dep_rou": "depreciation of right-of-use assets is given in the note on leases",
    "amort_acquired_intangibles": "the amortisation of acquired intangibles is given in the intangibles note",
    "amort_other": "other amortisation is given in the intangibles note",
    "da_total": "the depreciation and amortisation note ties to the cash flow line",
    "ppe_gross": "gross PP&E is given in the note on PP&E",
    "rnd": "research and development expense is given in the notes",
    "sbc": "stock-based compensation is given in the notes",
    "interest_expense_debt": "interest on financial debt is given in the finance costs note",
    "lease_interest": "lease interest is given in the note on leases",
    "dps": "dividends per share are given in the notes",
    "shares_issued": "shares issued are given in the equity note",
    "treasury_shares": "treasury shares are given in the equity note",
    "lease_current": "current lease liabilities are given in the note on leases",
    "lease_noncurrent": "non-current lease liabilities are given in the note on leases",
}
# the order in which the failures of the readings of one figure name it
PRECEDENCE = ("printed", "not_consolidated", "text_lookup", "unit_disagrees", "duplicate_disagrees", "sign",
              "identity", "table_shape", "scale", "currency", "comparative", "esef_overlap", "no_check")
# the statement of each line derive() can fill (a derived figure is refused when that statement of
# the period holds a row with no line)
CHART_STATEMENT = {"st_debt": "bs", "total_liabilities": "bs", "net_profit": "is", "gross_profit": "is"}
PAGE_FAILURES = ("not_consolidated", "text_lookup")  # what checks 0b and 0 say of a reading
VOUCHED = ("direct", "design", "tied_to_official")  # the esef_overlap that lets a figure be pdf_checked


@dataclass(frozen=True)
class QuarantineRow:
    report_id: str
    cid: str | None
    line_item: str | None
    check_failed: str
    why: str
    body: dict


@dataclass
class Assembled:
    facts: list[Fact]
    quarantine: list[QuarantineRow]
    summary: dict
    balance: dict = field(default_factory=dict)  # year -> line -> amount, for the question of stakes


@dataclass
class _Report:
    rid: str
    header: ReportHeader
    order: int  # 0 is the oldest
    pdf: Path


@dataclass
class _Read:
    """One mapped candidate. ``reading`` is ``None`` when its printed text is no figure; ``stored`` is
    the reading in the form the plan stores (the net change after the exchange-rate effect)."""

    report: _Report
    cid: str
    body: dict
    index: int
    candidate: Candidate
    mapped: Mapped
    period_start: date | None
    period_end: date
    months: int
    reading: Reading | None
    stored: Reading | None = None
    failed: tuple[str, str] | None = None
    verdict1: checks.Verdict | None = None
    twin: bool = False
    conversion: dict = field(default_factory=dict)
    cross: list = field(default_factory=list)
    fx: _Read | None = None  # the exchange-rate effect the net change was converted with

    @property
    def line(self) -> str:
        return self.mapped.line

    @property
    def interim(self) -> bool:
        return self.report.header.kind == "interim"

    def fail(self, check: str, why: str) -> None:
        if self.failed is None or PRECEDENCE.index(check) < PRECEDENCE.index(self.failed[0]):
            self.failed = (check, why)


@dataclass(frozen=True)
class _Row:
    """A row of an annual balance sheet as the question of stakes takes it: a reading, or a row with no line
    that its own list knows."""

    rep: _Report
    cand: Candidate
    line: str
    amount: Decimal
    read: bool  # a reading of the label table, not a row of the list
    failed: str | None  # the check a reading failed


@dataclass
class _Group:
    """Every reading of one figure: (interim, line, period_start, period_end), over all reports."""

    reads: list[_Read]
    failed: tuple[str, str] | None = None

    @property
    def chosen(self) -> _Read:
        # the most recent report; in it, the finest reading; then the order of the page
        return min(self.reads, key=lambda r: (-r.report.order,
                                              r.reading.unit if r.reading else Decimal("Infinity"),
                                              r.index))

    @property
    def year(self) -> int:
        return self.chosen.candidate.year

    @property
    def line(self) -> str:
        return self.reads[0].line

    @property
    def interim(self) -> bool:
        return self.reads[0].interim

    def layout(self) -> frozenset[tuple[str, str]]:
        return frozenset((r.candidate.statement, normalise_label(r.candidate.label)) for r in self.reads)


def _iso(value) -> Any:
    return value.isoformat() if isinstance(value, date) else value


def _header(row: PdfReport) -> ReportHeader:
    raw = {k: _iso(v) for k, v in dict(row.header).items()}
    if "comparative" not in raw and "comparative_start" in raw:  # the header as ReportHeader names it
        raw["comparative"] = {"period_start": raw.get("comparative_start"),
                              "period_end": raw.get("comparative_end")}
    header = _report(raw)
    if header.sha256 != row.report_id:
        raise CandidateError("candidates_shape",
                             f"the header says {header.sha256}, the report is {row.report_id}")
    check_dates(header)  # a header stored before the rule (final review, finding 1) is held to it too
    return header


def _why(verdict: checks.Verdict) -> str:
    code = (verdict.why or "").removeprefix("text_lookup:")
    reason = verdict.detail.get("reason")
    return f"{code}: {reason}" if reason else code


def _unit(chart: Chart, line: str, currency: str) -> tuple[str, str | None]:
    kind = chart.line(line).unit
    if kind == "shares":
        return "shares", None
    if kind == "per_share":
        return f"{currency}/shares", currency
    return currency, currency


def _country(company: Company) -> str | None:
    detail = company.detail or {}
    if detail.get("country"):
        return detail["country"]
    for report in ((detail.get("esef") or {}).get("reports") or {}).values():
        if isinstance(report, dict) and report.get("country"):
            return report["country"]
    return company.isin[:2] if company.isin else None


def _esef_years(company: Company, esef_facts: Sequence[Fact]) -> set[int]:
    """The years an ESEF report of the company presents as its own (not as a comparative). A year whose
    lines are only the placeholders of a short history (``no_filing_for_year``) is not one."""
    reports = ((company.detail or {}).get("esef") or {}).get("reports") or {}
    years = {int(y) for y in reports if str(y).isdigit()}
    years |= {f.fiscal_year for f in esef_facts if not (f.detail or {}).get("fiscal_year_derived")
              and f.reason != NO_FILING_FOR_YEAR}
    return years


def _read_report(rep: _Report, bodies, company: Company, labels: LabelTable, chart: Chart,
                 overrides: Sequence[Override], quarantine: list, not_mapped: list,
                 unmapped: set, refused: Lookup[tuple[str, str], tuple[str, str]],
                 listed: list[_Row], sheets: set[int]) -> list[_Read]:
    """Steps 1 and 2 for one report: map, parse, checks 0b and 0, and the readings read twice."""
    header, ids = rep.header, set(chart.ids())
    own: list[_Read] = []
    seen: set[str] = set()
    for index, (cid, body) in enumerate(bodies):
        def refuse(check: str, why: str, *, line: str | None = None, cid=cid, body=body) -> None:
            quarantine.append(QuarantineRow(rep.rid, cid, line, check, why, dict(body)))
            table = body.get("table") if isinstance(body, dict) else None
            if isinstance(table, str):
                unmapped.add((rep.rid, table))  # a sum without this row proves nothing

        try:
            cand = _candidate(body, index)
            want = header.fiscal_year if cand.column == "current" else header.fiscal_year - 1
            if cand.id != cid or cid in seen:
                raise CandidateError("candidates_duplicate_id", f"candidate {cid} is not one id")
            if cand.statement not in header.statements:
                raise CandidateError("candidates_shape", f"candidate {cid}: statement {cand.statement} "
                                                         "is not one of the report's")
            if cand.year != want:
                raise CandidateError("candidates_year", f"candidate {cid}: a {cand.column} column is "
                                                        f"{want} in this report, not {cand.year}")
        except CandidateError as exc:
            refuse(exc.code, str(exc))
            continue
        seen.add(cid)
        if cand.statement == "balance" and header.kind != "interim":
            sheets.add(cand.year)

        def unread(cand=cand, cid=cid) -> None:
            """A row of no known statement: none of its period derives a line without it."""
            not_mapped.extend({"report_id": rep.rid, "cid": cid, "label": cand.label, "refused": True,
                               "period": _row_period(header, replace(cand, statement=statement))}
                              for statement in STATEMENT_OF)

        if (rep.rid, cid) in refused:  # a check of the caller (the page of its statement): never read
            check, why = refused[(rep.rid, cid)]
            refuse(check, why)
            not_mapped.append({"report_id": rep.rid, "cid": cid, "label": cand.label,
                               "period": _row_period(header, cand), "refused": True})
            continue
        # the statement a row names picks its line: a row cited off that statement's pages is refused
        # before any line, unless check 0b refuses its page (a parent's page), which then names it
        pages = checks.statement_pages(header, cand)
        if not pages.ok and checks.consolidated(rep.pdf, header, cand).ok:
            refuse("outside_statement", _why(pages))
            unread(cand)
            continue
        current = cand.column == "current"
        end = header.period_end if current else header.comparative_end
        try:
            mapped = labels.lookup(cand.label, language=header.language, company_id=company.company_id,
                                   statement=cand.statement, period_end=end, overrides=overrides)
        except LabelError as exc:
            refuse(exc.code, str(exc))
            not_mapped.append({"report_id": rep.rid, "cid": cid, "label": cand.label,
                               "period": _row_period(header, cand), "conflict": True})
            continue
        # a label whose line depends on the statement is read only where the page proves that statement,
        # even when the statement it names gives no line: that row may be another statement's, unread there
        if (labels.by_statement(cand.label, language=header.language, company_id=company.company_id,
                                        period_end=end, overrides=overrides)
                and not (proof := checks.statement_proven(header, cand)).ok
                and checks.consolidated(rep.pdf, header, cand).ok):
            refuse("statement_unproven", _why(proof))
            unread(cand)
            continue
        why, marked = None, False
        if mapped is None:
            marked = labels.marked_no_line(cand.label, language=header.language,
                                           company_id=company.company_id, statement=cand.statement,
                                           period_end=end)
            why = (f"the label {cand.label!r} ({header.language}) is marked for this company as no line of "
                   "the chart" if marked else f"no line for the label {cand.label!r} ({header.language})")
        elif mapped.line not in ids:
            why = f"the label {cand.label!r} names {mapped.line!r}, which is no chart line"
        elif (cand.statement in STATEMENT_OF
              and chart.line(mapped.line).statement != STATEMENT_OF[cand.statement]
              and (cand.statement, mapped.line) not in CROSSINGS):
            why = (f"the label {cand.label!r} names {mapped.line!r}, a line of another statement than "
                   f"the {cand.statement} where it was read")
        elif cand.statement == "notes" and mapped.line not in NOTE_LINES:
            why = (f"the label {cand.label!r} names {mapped.line!r}, a line that is read on the face of its "
                   "statement, not in a note")
        if why is not None:
            refuse("label_not_mapped", why)
            not_mapped.append({"report_id": rep.rid, "cid": cid, "label": cand.label,
                               "period": _row_period(header, cand), "marked": marked,
                               "end": end.isoformat()})
            if mapped is None and (row := _listed(rep, cand)) is not None:
                listed.append(row)
            continue
        instant = chart.line(mapped.line).kind == "instant"
        start = header.period_start if current else header.comparative_start
        if instant and not current and header.balance_comparative_end is not None:
            end = header.balance_comparative_end
        read = _Read(rep, cid, dict(body), index, cand, mapped, None if instant else start, end,
                     checks._months(header, cand.column), None)
        own.append(read)
        try:
            shown = printed.parse(cand.printed, decimal=header.decimal, thousands=header.thousands,
                                  negative=header.negative)
        except printed.PrintedError as exc:
            read.fail("printed", exc.code)
            continue
        unit = Decimal(1).scaleb(shown.as_tuple().exponent) * printed.SCALES[cand.scale]
        read.reading = Reading(cand, mapped.line, printed.absolute(shown, cand.scale) * mapped.sign, unit,
                               cand.year, read.period_start, end, cand.column, rep.rid)
        read.stored = read.reading
        verdict = checks.consolidated(rep.pdf, header, cand)
        if not verdict.ok:
            read.fail("not_consolidated" if verdict.why == "not_consolidated" else "text_lookup",
                      _why(verdict))
            continue
        verdict = checks.text_lookup(rep.pdf, header, cand)
        if not verdict.ok:
            read.fail("text_lookup", _why(verdict))
            continue
        # where the page prints the unit of the figures, the declared one must be it (final review, 2 b)
        why = checks.unit_disagreement(checks.printed_units(rep.pdf, header, cand),
                                       chart.line(mapped.line).unit, cand.currency, cand.scale)
        if why is not None:
            read.fail("unit_disagrees", why)
    same: dict[tuple, list[_Read]] = {}
    for r in own:
        if r.failed is None:
            same.setdefault((r.line, r.period_start, r.period_end), []).append(r)
    for rows in same.values():
        if len(rows) < 2:
            continue
        if identities._agree([r.reading for r in rows]):
            for r in rows:  # the same cell read twice is one reading: only another place cross-checks
                r.twin = any(o is not r and _elsewhere(o, r) for o in rows)
        else:
            values = sorted({format(r.reading.value, "f") for r in rows})
            for r in rows:
                r.fail("duplicate_disagrees", f"the report reads {r.line} as {', '.join(values)}")
    for r in own:
        if r.failed is not None and r.candidate.table is not None:
            unmapped.add((rep.rid, r.candidate.table))
    return own


def _listed(rep: _Report, cand: Candidate) -> _Row | None:
    """A row of an annual balance sheet that the table gives no line and that the list of the question of
    stakes knows, for that question alone: it is never a figure."""
    header = rep.header
    line = stakes.question_line(cand.label, language=header.language)
    if line is None or cand.statement != "balance" or header.kind == "interim":
        return None
    try:
        shown = printed.parse(cand.printed, decimal=header.decimal, thousands=header.thousands,
                              negative=header.negative)
    except printed.PrintedError:
        return None
    return _Row(rep, cand, line, abs(printed.absolute(shown, cand.scale)), False, None)


def _borne_out(row: _Row) -> bool:
    """The page says the row is the group's (check 0b) and prints its figure on its label's row (check 0)."""
    return (checks.consolidated(row.rep.pdf, row.rep.header, row.cand).ok
            and checks.text_lookup(row.rep.pdf, row.rep.header, row.cand).ok)


def _unreadable(row: _Row) -> bool:
    """The page fails the row on both counts: a layout the checks cannot read (a spread of two statements),
    which a parent's page or a misread figure does not look like."""
    return not (checks.consolidated(row.rep.pdf, row.rep.header, row.cand).ok
                or checks.text_lookup(row.rep.pdf, row.rep.header, row.cand).ok)


ROW_STATEMENT = {"balance": "bs", "income": "is", "cash_flow": "cf"}  # a note is no statement's


def column_period(header: ReportHeader, statement: str, column: str) -> tuple[str | None, str]:
    """(period_start, period_end) of a column of a chart statement (``bs``, ``is``, ``cf``) of the
    report: a balance at its date alone (``period_start`` ``None``), its comparative at
    ``balance_comparative_end`` where the header gives one."""
    current = column == "current"
    start = header.period_start if current else header.comparative_start
    end = header.period_end if current else header.comparative_end
    if statement == "bs":
        start = None
        if not current and header.balance_comparative_end is not None:
            end = header.balance_comparative_end
    return _iso(start), _iso(end)


def _row_period(header: ReportHeader, cand: Candidate) -> tuple | None:
    """(interim, chart statement, period_start, period_end) of a row with no line, as a derived figure
    of that statement and period is keyed; ``None`` for a note."""
    statement = ROW_STATEMENT.get(cand.statement)
    if statement is None:
        return None
    return (header.kind == "interim", statement, *column_period(header, statement, cand.column))


def header_of(row: PdfReport) -> ReportHeader:
    """The header of a stored report, held to the rules of ``candidates.load``."""
    return _header(row)


def _elsewhere(a: _Read, b: _Read) -> bool:
    """Two readings from two places of the report: another statement, or another page under another
    label. Check 0 accepts a repeated row with the same figure, so a page and label repeated prove
    nothing."""
    if a.candidate.statement != b.candidate.statement:
        return True
    return (a.candidate.page != b.candidate.page
            and normalise_label(a.candidate.label) != normalise_label(b.candidate.label))


def _check_1(rep: _Report, own: list[_Read], chart: Chart, mapping: Mapping, unmapped: set,
             official: dict) -> None:
    good = [r for r in own if r.failed is None]
    readings = [r.reading for r in good]
    coverage = identities.covering(readings, chart, mapping,
                                   layouts={rep.rid: rep.header.net_change_includes_fx},
                                   unmapped_tables=unmapped, official=official)
    verdicts = identities.verdicts(readings, coverage)
    by_key = {r.reading.key: r for r in good}
    ties = identities._default(chart).ties
    for r in good:
        r.verdict1 = verdicts[r.cid]
        if not r.verdict1.ok and r.verdict1.why != "no_check":
            r.fail(r.verdict1.why, "; ".join(r.verdict1.detail.get("messages", [])))
        elif r.candidate.statement == "notes" and r.line in ties and not _tied(r):
            # a note may print a wider total (an impairment row with no line): only its tie says it is
            # the figure of the face, and checks 2 and 4 compare it only with itself
            r.fail("no_check", f"the {r.line} of a note is tied to neither the face of the report nor the "
                               "official figure: nothing says it is the line's")
    for flag in coverage.flags:
        for key in flag.cids:
            if key in by_key:
                by_key[key].cross.append({"check": flag.check_id, "why": flag.why})


def _tied(r: _Read) -> bool:
    """A note figure of a line ``pdf_checks.toml`` ties stands only on a tie that ran and passed."""
    passed = r.verdict1.detail.get("checks", []) if r.verdict1 is not None and r.verdict1.ok else []
    return any(c in (f"tie:{r.line}", f"tie_official:{r.line}") for c in passed)


def _convert(rep: _Report, own: list[_Read], want_fx: bool) -> None:
    """The net change of cash into the form of the mapping: printed plus (or less) the exchange-rate
    effect of the same report and column. Without a usable effect the figure stays as printed and
    says so (``not_converted``): check 3 never compares it."""
    if rep.header.net_change_includes_fx == want_fx:
        return
    live = [r for r in own if r.failed is None]
    for r in live:
        if r.line != "net_change_cash":
            continue
        r.conversion = {"net_change_includes_fx": rep.header.net_change_includes_fx}
        fx = [x.reading for x in live if x.line == "fx_effect" and x.candidate.column == r.candidate.column]
        if not fx or not identities._agree(fx):
            r.conversion["not_converted"] = "no_fx_effect"
            continue
        effect = min(fx, key=lambda x: x.unit)
        r.fx = next(x for x in live if x.reading is effect)
        value = r.reading.value + effect.value if want_fx else r.reading.value - effect.value
        r.stored = replace(r.reading, value=value, unit=max(r.reading.unit, effect.unit))
        r.conversion.update(as_printed=format(r.reading.value, "f"), fx_effect=format(effect.value, "f"),
                            fx_cid=r.fx.cid)


def _fx_failed(reads: list[_Read]) -> None:
    """A net change converted with an exchange-rate effect that failed a check fails it too."""
    for r in reads:
        if r.fx is not None and r.fx.failed is not None and r.failed is None:
            r.fail(r.fx.failed[0], f"converted with an exchange-rate effect that failed: {r.fx.failed[1]}")


FX_REFUSED = "converted with an exchange-rate effect that failed"


def _fx_groups(groups: list[_Group]) -> None:
    """A net change converted with an effect whose figure failed fails with it, under its check."""
    group_of = {id(r): g for g in groups for r in g.reads}
    for g in groups:
        effects = [group_of[id(r.fx)] for r in g.reads if r.fx is not None and id(r.fx) in group_of]
        failed = next((e.failed for e in effects if e.failed), None)
        if failed is not None and not g.failed:
            g.failed = (failed[0], f"{FX_REFUSED}: {failed[1]}")


def _fx_refusal(g: _Group, group_of: dict, outcome: dict) -> str | None:
    """Why the net change of the overlap year stands refused through its effect, if it does: the
    effect's figure failed before check 3, or the effect itself fails check 3."""
    for r in g.reads:
        effect = group_of.get(id(r.fx)) if r.fx is not None else None
        if effect is None:
            continue
        if effect.failed:
            return f"{FX_REFUSED}: {effect.failed[1]}"
        result, why = outcome.get(effect.line, (None, None)) if effect.year == g.year else (None, None)
        if result == "fail":
            return f"{FX_REFUSED} check 3: {why}"
    return None


def _agreement_key(g: _Group) -> tuple:
    """What must agree across reports: a flow with its own start and end (a half-year is never a year),
    a balance by its date alone, interim or annual (the close of a year is one figure)."""
    c = g.chosen
    if c.period_start is None:
        return ("balance", g.line, c.period_end)
    return ("flow", g.interim, g.line, c.period_start, c.period_end)


def _agree_across(pairs: Sequence[tuple[_Group, Any]]) -> None:
    """Readings of one period from several reports must agree within half the coarser unit, as two
    readings of one report must: two reports that say two things of a year are not one figure. Only a
    restatement that check 2 accepted explains a difference (the original report is set aside)."""
    live = []
    for g, v2 in pairs:
        rows = [r for r in g.reads if r.failed is None]
        if v2 is not None and v2.ok and v2.detail.get("restated"):
            rows = [r for r in rows if r.report.rid != v2.detail.get("original_report")]
        live.extend(rows)
    if len({r.report.rid for r in live}) < 2 or identities._agree([r.stored for r in live]):
        return
    values = sorted({format(r.stored.value, "f") for r in live})
    for r in live:
        r.fail("duplicate_disagrees", f"the reports read {r.line} as {', '.join(values)}")


def _readings_why(verdict: checks.Verdict) -> str:
    d = verdict.detail
    if "first" in d and "second" in d:
        return (f"{format(d['first'], 'f')} in report {d.get('first_report')} against "
                f"{format(d['second'], 'f')} in the comparative of {d.get('second_report')}")
    return verdict.why or ""


def assemble(company: Company, reports: Sequence[tuple[PdfReport, Sequence[tuple[str, dict]]]],
             pdf_dir: Path, *, labels: LabelTable, chart: Chart, mapping: Mapping,
             overrides: Sequence[Override], esef_facts: Sequence[Fact] = (),
             refused: Lookup[tuple[str, str], tuple[str, str]] | None = None) -> Assembled:
    """``refused`` maps ``(report_id, cid)`` to ``(check_failed, why)``: candidates a check of the caller
    refused before this one reads them (``pdf-import``'s page check). Each goes to the quarantine with
    that check, and the derived lines of its period are refused as for an unmapped label."""
    refused = dict(refused or {})
    quarantine: list[QuarantineRow] = []
    not_mapped: list[dict] = []
    unmapped: set[tuple[str, str]] = set()
    own_years = _esef_years(company, esef_facts)
    official = {(f.line_item, date.fromisoformat(f.period_end)): f.value for f in esef_facts
                if f.value is not None and f.fiscal_year in own_years
                and not (f.detail or {}).get("fiscal_year_derived")}

    parsed = []
    ids = [row.report_id for row, _ in reports]
    if len(set(ids)) != len(ids):
        raise ValueError("a report is given twice")
    for row, bodies in reports:
        try:
            header = _header(row)
        except CandidateError as exc:
            for cid, body in bodies:
                quarantine.append(QuarantineRow(row.report_id, cid, None, exc.code, str(exc), dict(body)))
            continue
        parsed.append((row, header, bodies))
    parsed.sort(key=lambda t: (t[1].period_end, t[1].published, t[0].report_id))
    reps = [_Report(row.report_id, header, n, Path(pdf_dir) / f"{row.report_id}.pdf")
            for n, (row, header, _) in enumerate(parsed)]
    headers = {rep.rid: rep.header for rep in reps}

    # steps 1-3 ----------------------------------------------------------------------------------
    reads: list[_Read] = []
    per_report = []
    listed: list[_Row] = []  # rows with no line that the list of the question of stakes knows
    sheets: set[int] = set()  # the years of the annual balance sheets
    for rep, (_, _, bodies) in zip(reps, parsed, strict=True):
        own = _read_report(rep, bodies, company, labels, chart, overrides, quarantine, not_mapped,
                           unmapped, refused, listed, sheets)
        per_report.append((rep, own))
        reads.extend(own)
    want_fx = bool(mapping.options.get("net_change_cash_includes_fx", False))
    for rep, own in per_report:
        _check_1(rep, own, chart, mapping, unmapped, official)
        _convert(rep, own, want_fx)
    by_key = {(r.report.rid, r.cid): r for r in reads}
    live = [r for r in reads if r.failed is None]
    all_headers = [rep.header for rep in reps]
    as_printed = checks.comparative([r.reading for r in live], all_headers, chart, mapping,
                                    unmapped_tables=unmapped, official=official)
    converted = (checks.comparative([r.stored for r in live], all_headers, chart, mapping,
                                    unmapped_tables=unmapped, official=official)
                 if any(r.stored is not r.reading for r in live) else as_printed)
    second: dict = {}
    for key, verdict in as_printed.items():  # the net change must agree as printed and as stored
        if key[0] == "net_change_cash" and verdict.ok and key in converted:
            verdict = converted[key]
        second[key] = verdict
    for verdict in second.values():
        if not verdict.ok and verdict.why == "comparative":
            for k in verdict.detail.get("readings", []):
                if tuple(k) in by_key:
                    by_key[tuple(k)].fail("comparative", _readings_why(verdict))
    fourth = checks.continuity([r.stored for r in live], all_headers)
    tainted: dict[tuple[str, str, str], str] = {}  # (report, scale | currency, declared) -> the jump
    for verdict in fourth.values():
        if not verdict.ok:
            for k in verdict.detail.get("readings", []):
                if tuple(k) in by_key:
                    r = by_key[tuple(k)]
                    jump = (f"the {verdict.why} jumps between {verdict.detail.get('earlier')} and "
                            f"{verdict.detail.get('later')}")
                    r.fail(verdict.why, jump)
                    tainted.setdefault((r.report.rid, verdict.why, getattr(r.candidate, verdict.why)),
                                       f"{jump} ({r.line})")
    for r in live:  # a jump says the declaration is wrong, not the line: the report's readings under it go
        for why in ("scale", "currency"):
            declared = getattr(r.candidate, why)
            jump = tainted.get((r.report.rid, why, declared))
            if jump is not None:
                r.fail(why, f"another figure of the report declared in {declared} failed check 4: {jump}")

    _fx_failed(reads)

    # step 4: one figure per period ---------------------------------------------------------------
    grouped: dict[tuple, list[_Read]] = {}
    for r in reads:
        grouped.setdefault((r.interim, r.line, r.period_start, r.period_end), []).append(r)
    groups = [_Group(rows) for _, rows in sorted(grouped.items(), key=lambda kv: _sort_key(kv[0]))]

    def key_of(g: _Group) -> tuple:
        c = g.chosen
        return (g.line, c.period_end, c.months)

    buckets: dict[tuple, list] = {}
    for g in groups:
        buckets.setdefault(_agreement_key(g), []).append((g, second.get(key_of(g))))
    for pairs in buckets.values():
        _agree_across(pairs)
    uncovered: list[_Group] = []  # failed with no_check after check 3, which still compares them
    for g in groups:
        failures = [r.failed for r in g.reads if r.failed]
        v2, v4 = second.get(key_of(g)), fourth.get(key_of(g))
        if v2 is not None and not v2.ok and v2.why == "comparative":
            failures.append(("comparative", _readings_why(v2)))
        if v4 is not None and not v4.ok:
            failures.append((v4.why, f"the {v4.why} of the line jumps from one year to the next"))
        if not failures and _checks_1(g.chosen) == "no_check":
            # only check 0 vouches for it: nothing says it is the line's figure, so it is never stored
            # (final review, finding 6). Check 3 compares it first: its failure spreads to the other years of
            # the layout (final re-review, I-1), and its pass saves nothing
            uncovered.append(g)
        if failures:
            g.failed = min(failures, key=lambda f: PRECEDENCE.index(f[0]))

    _fx_groups(groups)

    # step 5: check 3 -----------------------------------------------------------------------------
    country = _country(company)
    first_esef = min(own_years) if own_years else None
    mode = "not_applicable" if country == "CH" else ("no_esef_report" if first_esef is None else None)
    annual = [g for g in groups if not g.interim]
    overlap_year = None
    if mode is None:
        before = [g.year for g in annual if g.year < first_esef]
        if before and max(before) == first_esef - 1:
            overlap_year = first_esef - 1
    outcome: dict[str, tuple[str, str | None]] = {}  # line -> (pass | fail | not_compared, reason)
    layout_at: dict[str, frozenset] = {}
    if overlap_year is not None:
        tagged: dict[tuple[str, str], list[Fact]] = {}
        for f in esef_facts:
            if f.fiscal_year == overlap_year and f.value is not None:
                tagged.setdefault((f.line_item, f.period_end), []).append(f)
        for g in annual:
            if g.year != overlap_year or g.failed:
                continue
            result = _check_3(g, tagged)
            previous = outcome.get(g.line)
            rank = ("fail", "not_compared", "pass")
            if previous is None or rank.index(result[0]) < rank.index(previous[0]):
                outcome[g.line] = result
            layout_at[g.line] = layout_at.get(g.line, frozenset()) | g.layout()
        group_of = {id(r): g for g in groups for r in g.reads}
        for g in annual:  # a net change refused through its effect fails check 3 itself: it spreads
            if g.year != overlap_year:
                continue
            why = _fx_refusal(g, group_of, outcome)
            if why is not None and (not g.failed or g.failed[1].startswith(FX_REFUSED)):
                outcome[g.line] = ("fail", why)
                layout_at[g.line] = layout_at.get(g.line, frozenset()) | g.layout()
                g.failed = ("esef_overlap", why)  # and the same layout of the line, below
        for line, (result, why) in outcome.items():
            if result != "fail":
                continue
            shape = layout_at[line]
            for g in groups:
                if g.line == line and not g.failed and (len(shape) != 1 or g.layout() & shape):
                    g.failed = ("esef_overlap", why)
    for g in uncovered:
        if not g.failed:
            g.failed = ("no_check", NO_CHECK_WHY)
    _fx_groups(groups)

    def overlap(g: _Group) -> str:
        if g.chosen.conversion.get("not_converted"):
            return "not_compared"  # the figure is not in the form the ESEF one is: nothing compared it
        if mode is not None:
            return mode
        if g.year >= first_esef:
            return "tied_to_official" if any(str(c).startswith("tie_official:")
                                             for c in _checks_1(g.chosen) or ()) else "esef_year"
        if overlap_year is None:
            return "no_overlap_year"
        result = outcome.get(g.line, ("not_compared", None))[0]
        if g.year == overlap_year:
            return "direct" if result == "pass" else "not_compared"
        if result == "pass":
            shape = layout_at[g.line]
            return "design" if len(shape) == 1 and g.layout() == shape else "other_layout"
        return "other_layout" if result == "fail" else "not_compared"

    # step 6: the facts ---------------------------------------------------------------------------
    facts: list[Fact] = []
    for g in groups:
        if g.failed:
            facts.append(_unverified(company, g, chart))
            for r in g.reads:
                check, why = r.failed or (g.failed[0], f"another reading of the figure failed: {g.failed[1]}")
                quarantine.append(QuarantineRow(r.report.rid, r.cid, r.line, check, why, r.body))
            continue
        facts.append(_fact(company, g, chart, headers, second.get(key_of(g)), fourth.get(key_of(g)),
                           overlap, overlap_year, outcome))

    facts = _derived(facts, not_mapped)
    facts.sort(key=lambda f: (f.fiscal_year, f.line_item, f.period_end, f.period_start or "",
                              Flag.INTERIM in f.flags, f.document or ""))
    quarantine.sort(key=lambda q: (q.report_id, q.cid or "", q.check_failed, q.why))
    summary = _summary(facts, groups, reps, not_mapped, mode, first_esef, overlap_year, outcome)
    return Assembled(facts, quarantine, summary, _balance(reads, listed, sheets))


def _balance(reads: list[_Read], listed: list[_Row], sheets: set[int]) -> dict[int, dict]:
    """The lines of each annual balance sheet for the question of stakes: the total of assets and the lines
    that are not stakes, from the readings and from the rows of the list. A year of ``sheets`` with no total
    keeps an empty entry, so that it can be said it was not checked."""
    wanted = ("total_assets", *stakes.NOT_STAKES)
    rows = [_Row(r.report, r.candidate, r.line, abs(r.reading.value), True, r.failed[0] if r.failed else None)
            for r in reads if r.reading is not None and not r.interim and r.line in wanted]
    rows += listed
    return {year: _sheet([row for row in rows if row.cand.year == year])
            for year in sheets | {row.cand.year for row in rows}}


def _sheet(rows: list[_Row]) -> dict[str, Decimal]:
    """One balance sheet of ``_balance``. The total is the one the page bears out, whatever the order of the
    candidates. A line that is not a stake counts only if its row fails nothing the total passes; unless the
    page cannot be read at all, it must bear the row out, so a parent's page or a misread figure takes
    nothing away and the question is asked too often rather than too little; a total its page denies takes
    nothing away either. A reading of a line outranks the
    rows of the list, which count only in the unit and currency of the total and, of one line, the largest
    alone, so that a total and its breakdown are not taken away twice.

    A limit: where one line holds another that the balance sheet prints too (intangible assets with the
    goodwill inside), both are taken away; the sheet does not say which holds which, and some (Nestlé) print
    them apart."""
    totals = [r for r in rows if r.line == "total_assets"]
    if not totals:
        return {}
    total = max(totals, key=lambda r: (_borne_out(r), r.failed is None, r.read, r.rep.order, r.amount))
    unreadable, sound = _unreadable(total), _borne_out(total)
    counted = [r for r in rows if r.line != "total_assets"
               and r.failed in (None, total.failed, *PAGE_FAILURES)
               and (unreadable or (sound and _borne_out(r)))
               and (r.read or (r.cand.scale, r.cand.currency) == (total.cand.scale, total.cand.currency))]
    sheet = {"total_assets": total.amount}
    for line in {r.line for r in counted}:
        same = [r for r in counted if r.line == line]
        if read := [r for r in same if r.read]:
            sheet[line] = min(read, key=lambda r: (-r.rep.order, r.amount)).amount
        else:
            sheet[line] = max(r.amount for r in same)
    return sheet


def _sort_key(key: tuple) -> tuple:
    interim, line, start, end = key
    return (end, start or date.min, line, interim)


def _check_3(g: _Group, tagged: dict) -> tuple[str, str | None]:
    """The figure of the last pre-ESEF year against the comparative the first ESEF report tags for it."""
    c = g.chosen
    if c.conversion.get("not_converted"):
        return "not_compared", "not_converted"
    found = [f for f in tagged.get((g.line, c.period_end.isoformat()), [])
             if f.period_start is None or c.period_start is None
             or f.period_start == c.period_start.isoformat()]
    if not found:
        return "not_compared", "untagged"
    if len({f.value for f in found}) > 1:
        return "not_compared", "esef_disagrees"
    esef = found[0]
    if esef.currency and esef.currency != c.candidate.currency:
        return "not_compared", "other_currency"
    gap = c.stored.value - esef.value
    if abs(gap) <= c.stored.unit / 2:
        return "pass", None
    return "fail", (f"{format(c.stored.value, 'f')} against {format(esef.value, 'f')} in the comparative "
                    f"of the first ESEF report ({esef.document})")


NO_CHECK_WHY = ("no identity, table, tie or twin covers the figure (check 1), so nothing but check 0 says it "
                "is the line's: group the rows of its section as a table if the page prints a subtotal")


def _checks_1(r: _Read) -> list[str] | str:
    """What check 1 says of the reading: the checks that cover it (and its twin), or ``no_check``."""
    covered = list(r.verdict1.detail.get("checks", [])) if r.verdict1 and r.verdict1.ok else []
    if r.twin:
        covered.append("twin")
    return covered or "no_check"


def _flags(g: _Group) -> list[Flag]:
    flags = []
    if g.interim:
        flags.append(Flag.INTERIM)
    if any(r.report.header.carve_out for r in g.reads):
        flags.append(Flag.CARVE_OUT)
    if any(r.mapped.override_id is not None for r in g.reads):
        flags.append(Flag.JUDGEMENT)
    return flags


def _period_detail(g: _Group) -> dict:
    c = g.chosen
    header = c.report.header
    if g.interim:
        return {"months": c.months, "filed": header.published.isoformat(), "form": FORM,
                "fiscal_year": c.candidate.year}
    if c.months != 12:  # a transition year: shown as a short period, never one of the ten years
        return {"months": c.months, "short_period": True}
    return {}


def _base(r: _Read) -> dict:
    return {"report": r.report.rid, "column": r.candidate.column, "statement": r.candidate.statement,
            "printed": r.candidate.printed, "scale": r.candidate.scale}


def _also_read(g: _Group) -> list[dict]:
    chosen = g.chosen
    others = sorted((r for r in g.reads if r is not chosen), key=lambda r: (-r.report.order, r.index))
    return [{**_base(r), "cid": r.cid, "label": r.candidate.label, "page": r.candidate.page}
            for r in others]


def _unverified(company: Company, g: _Group, chart: Chart) -> Fact:
    c = g.chosen
    unit, currency = _unit(chart, g.line, c.candidate.currency)
    check, why = g.failed
    detail = {**_period_detail(g), **_base(c), "check_failed": check, "why": why,
              "also_read": _also_read(g)}
    return Fact(company.company_id, g.line, c.candidate.year, c.period_end.isoformat(), Source.PDF,
                Status.UNVERIFIED, period_start=c.period_start.isoformat() if c.period_start else None,
                unit=unit, currency=currency, document=c.report.rid, page=c.candidate.page,
                label=c.candidate.label, reason=f"pdf_check_failed:{check}",
                flags=tuple(_flags(g)), detail=detail)


def _fact(company: Company, g: _Group, chart: Chart, headers: dict, v2, v4, overlap, overlap_year,
          outcome) -> Fact:
    c = g.chosen
    flags = _flags(g)
    if v2 is not None and v2.ok and Flag.CARVE_OUT in flags:
        # the check 2 of a carve-out year is the comparative of the first standalone annual report
        follower = headers.get(v2.detail.get("second_report"))
        if headers.get(v2.detail.get("first_report")).carve_out and (follower is None
                                                                     or follower.kind != "annual"):
            v2 = None
    passed2 = v2 is not None and v2.ok
    check1 = _checks_1(c)
    detail: dict[str, Any] = {**_period_detail(g), **_base(c)}
    esef = None
    is_check3 = False
    if g.interim:
        status = Status.PDF_CHECKED_PARTIAL if passed2 else Status.PDF_SINGLE
        esef = "not_applicable_interim" if passed2 else None
        check2 = "pass" if passed2 else _no_check_2(g, v2)
    elif passed2:
        esef = overlap(g)
        status = Status.PDF_CHECKED if esef in VOUCHED else Status.PDF_CHECKED_PARTIAL
        check2 = "restated" if v2.detail.get("restated") else "pass"
    elif g.year == overlap_year and g.line in outcome:
        # the first ESEF report is report N+1 of this year: its comparative is check 2 and check 3
        result, reason = outcome[g.line]
        if result == "pass":
            status, esef, check2, is_check3 = Status.PDF_CHECKED, "direct", "esef_comparative", True
        else:
            status = Status.PDF_SINGLE
            check2 = f"esef_comparative_{reason}" if reason != "untagged" else "esef_comparative_untagged"
    else:
        status, check2 = Status.PDF_SINGLE, _no_check_2(g, v2)
    checked4 = v4 is not None and v4.ok
    if status == Status.PDF_CHECKED and (check1 == "no_check" or (not checked4 and c.stored.value != 0)):
        status = Status.PDF_CHECKED_PARTIAL  # what check 1 or 4 could not look at is not vouched
    if is_check3:
        detail["check2_is_check3"] = True
    if v2 is not None and v2.ok and v2.detail.get("restated"):
        flags.append(Flag.RESTATED)
        detail.update(restated=True, original=format(v2.detail["original"], "f"),
                      original_report=v2.detail.get("original_report"))
    detail.update(
        checks={"0b": "pass", "0": "pass", "1": check1, "2": check2, "3": esef,
                "4": "pass" if checked4 else "not_compared"},
        esef_overlap=esef, check2=check2, also_read=_also_read(g))
    if esef in ("direct", "design"):
        detail["esef_vouched"] = {"year": overlap_year, "direct": esef == "direct"}
    override = next((r.mapped.override_id for r in [c, *g.reads] if r.mapped.override_id is not None),
                    None)
    if override is not None:
        detail["override_id"] = override
    if c.cross:
        detail["cross_check_flag"] = c.cross
    detail.update(c.conversion)
    unit, currency = _unit(chart, g.line, c.candidate.currency)
    return Fact(company.company_id, g.line, c.candidate.year, c.period_end.isoformat(), Source.PDF, status,
                period_start=c.period_start.isoformat() if c.period_start else None, value=c.stored.value,
                unit=unit, currency=currency, document=c.report.rid, page=c.candidate.page,
                label=c.candidate.label, flags=tuple(flags), detail=detail)


def _no_check_2(g: _Group, v2) -> str:
    if v2 is not None and v2.why == "line_not_in_next_report":
        return "line_not_in_next_report"
    if v2 is not None and v2.ok:  # a pass from a report that is not the first standalone one
        return "no_standalone_report"
    if not any(r.candidate.column == "current" for r in g.reads):
        return "comparative_only"
    return "no_next_report"


def _derived(facts: list[Fact], not_mapped: list[dict]) -> list[Fact]:
    """The lines ``derive`` fills in the PDF years, annual and interim apart, with the ``esef_overlap``
    and the report of the component that gives the derived figure its status. A derived figure whose
    statement and period hold a row with no line is refused (``component_unmapped``): that row may be
    one of its components, and a sum without it would be taken for the whole."""
    unmapped: dict[tuple, list[str]] = {}
    for entry in not_mapped:
        if entry.get("period") is not None:
            unmapped.setdefault(entry["period"], []).append(entry["label"])
    annual = [f for f in facts if Flag.INTERIM not in f.flags]
    interim = [f for f in facts if Flag.INTERIM in f.flags]
    index = {(Flag.INTERIM in f.flags, f.line_item, f.period_start, f.period_end): f for f in facts}
    out = []
    for f in [*derive(annual, elsewhere=interim), *derive(interim, elsewhere=annual)]:
        where = (Flag.INTERIM in f.flags, CHART_STATEMENT.get(f.line_item), f.period_start, f.period_end)
        if f.detail.get("derived") and where in unmapped:
            refused = _refused(f.line_item, f, "component_unmapped")
            f = replace(refused, detail={**refused.detail, "unmapped": sorted(set(unmapped[where]))})
        elif f.detail.get("derived"):
            parts = [index.get((Flag.INTERIM in f.flags, name, f.period_start, f.period_end))
                     for name in f.detail.get("components", {})]
            source = next((p for p in parts if p is not None and p.status == f.status), None)
            if source is not None:
                extra = {k: source.detail[k] for k in ("esef_overlap", "esef_vouched", "report")
                         if k in source.detail}
                f = replace(f, detail={**f.detail, **extra})
        out.append(f)
    return out


def _summary(facts, groups, reps, not_mapped, mode, first_esef, overlap_year, outcome) -> dict:
    years: dict[str, dict] = {}
    interims: dict[str, dict] = {}
    for f in facts:
        target = interims if Flag.INTERIM in f.flags else years
        entry = target.setdefault(str(f.fiscal_year), {"reports": [], "statuses": Counter(),
                                                       "esef_overlap": Counter(), "carve_out": False,
                                                       "check2_is_check3": False})
        entry["statuses"][str(f.status)] += 1
        if f.detail.get("esef_overlap"):
            entry["esef_overlap"][f.detail["esef_overlap"]] += 1
        entry["carve_out"] = entry["carve_out"] or Flag.CARVE_OUT in f.flags
        entry["check2_is_check3"] = entry["check2_is_check3"] or bool(f.detail.get("check2_is_check3"))
    for g in groups:
        target = interims if g.interim else years
        entry = target.get(str(g.year))
        if entry is not None:
            entry["reports"] = sorted(set(entry["reports"]) | {r.report.rid for r in g.reads})
    for target in (years, interims):
        for entry in target.values():
            entry["statuses"] = dict(sorted(entry["statuses"].items()))
            entry["esef_overlap"] = dict(sorted(entry["esef_overlap"].items()))
    return {
        "reports": [rep.rid for rep in reps],
        "years": dict(sorted(years.items())),
        "interim": dict(sorted(interims.items())),
        "check3": {"mode": mode, "first_esef_year": first_esef, "year": overlap_year,
                   "lines": {line: result for line, (result, _) in sorted(outcome.items())}},
        "label_not_mapped": sorted(({k: e[k] for k in ("report_id", "cid", "label")}
                                    for e in not_mapped
                                    if not e.get("conflict") and not e.get("refused")),
                                   key=lambda e: (e["report_id"], e["cid"])),
        "unmapped_rows": [{k: e[k] for k in ("report_id", "label", "end", "marked")} for e in not_mapped
                          if not e.get("conflict") and not e.get("refused")],
    }
