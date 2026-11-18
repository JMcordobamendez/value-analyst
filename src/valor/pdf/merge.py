"""The PDF figures next to those of the primary source (Plan 6, Task 12, decision 2 of the plan).

The PDF is one more source of the same company. It adds to the primary source (ESEF or the SEC) only
this, and never replaces a figure the primary has with a value:

* (a) a year the primary does not have (no report of its own and no comparative: the placeholder rows
  ``no_filing_for_year``) and that the PDF reports with at least one figure with a value is taken WHOLE
  from the PDF, never line by line, and only in the primary's currency (in another it is left out and
  said, never converted). The placeholders of that year go: the grid must see one figure per line and
  year. A line the PDF does not read for a year it supplies is absent, as in a company only in PDF;
* (b) a year the primary reports as its own: where the primary's figure of a ``note_only`` line is a gap
  (``reason == note_only``), the PDF figure with a value fills it (``detail.filled_from = "pdf"``), if
  ``NOTE_ONLY_FROM_PDF`` (the ruling of the plan; ``False`` switches it off). A ``not_tagged`` gap of an
  own year is never filled;
* (c) a year the primary has only as the comparative of a later report (not in ``own_years``: the
  FY2019 of a filer whose first ESEF report is the FY2020, though ``precedence.reported_years`` counts it
  as reported) keeps its figures: a figure with a value is never replaced, not even where check 3 failed
  on that line (the PDF figure is then unverified, no value, and the ESEF one stays). The PDF fills only
  the lines that year does not have (``no_filing_for_year``: a comparative tags fewer lines than an own
  report), each with its own state and its ``esef_overlap``, and the figure takes the place of the row
  without a value;
* (d) everything else is the primary's.

A year that is a short period (a transition year, ``detail.short_period``) never enters the series, its
averages or a fill: it is left out and said, not annualised (the ruling of Task 3).

The interim figures are no part of this: they are added to the primary's own interim ones
(``with_interims``), the primary's winning where both have the same period.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from typing import Any

from valor.calc import weakest
from valor.chart import Chart
from valor.esef.report import fiscal_year_label
from valor.latest import SAME_PERIOD_DAYS
from valor.model import NO_FILING_FOR_YEAR, NOTE_ONLY, Fact, Flag, Source, Status
from valor.pdf.assemble import STATEMENT_OF, column_period, header_of
from valor.pdf.candidates import CandidateError
from valor.precedence import reported_years
from valor.store import PdfReport

# The ruling of the plan (decision 2): the ``note_only`` lines of a year the primary reports come from the
# PDF when the figure passes its checks. Josemi can say no; this switches it off whole.
NOTE_ONLY_FROM_PDF: bool = True

PDF_STATES = (Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE)
# What check 3 did not look at, and why (``detail.esef_overlap`` of a figure)
NOT_LOOKED_AT = ("not_compared", "other_layout", "esef_year")
LABEL_COLLISION = "label_collision"


def _valued(f: Fact) -> bool:
    return f.value is not None and f.status in PDF_STATES


def facts_currency(facts: Iterable[Fact]) -> str | None:
    """The one currency of the figures with a value, or ``None`` when there is none or several."""
    found = {f.currency for f in facts if f.value is not None and f.currency}
    return found.pop() if len(found) == 1 else None


def _short(facts: list[Fact]) -> int | None:
    """The months of a short period year (``detail.short_period``), or ``None`` for a normal year."""
    for f in facts:
        if (f.detail or {}).get("short_period"):
            return int((f.detail or {}).get("months") or 0)
    return None


def without_short_periods(facts: list[Fact]) -> tuple[list[Fact], list[dict[str, Any]]]:
    """The annual PDF figures that are not of a short period year, and the short ones said
    (``[{fiscal_year, months}]``): a transition year is never one of the ten years nor in their means."""
    by_year: dict[int, list[Fact]] = {}
    for f in facts:
        by_year.setdefault(f.fiscal_year, []).append(f)
    short = {y: m for y, fs in by_year.items() if (m := _short(fs)) is not None}
    return ([f for f in facts if f.fiscal_year not in short],
            [{"fiscal_year": y, "months": m} for y, m in sorted(short.items())])


def year_currencies(facts: Iterable[Fact]) -> dict[int, set[str]]:
    """The currencies of the figures with a value of each fiscal year (a primary that changed its
    presentation currency has one for each of two years)."""
    found: dict[int, set[str]] = {}
    for f in facts:
        if f.value is not None and f.currency:
            found.setdefault(f.fiscal_year, set()).add(f.currency)
    return found


def _fits(candidate: Fact, row: Fact | None, own_currency: str | None, ends: set[str],
          left_out: list[dict[str, Any]], year_currency: set[str] | None = None) -> bool:
    """Is the PDF figure the same period and currency as the gap it would fill? A figure that is not
    is left out and said: it may be another period, and a currency is never converted. The currency
    that counts is the primary's of that same year; where that is not one currency (none, or two), the
    figure is refused: a currency nobody can name is no currency to match."""
    entry = {"fiscal_year": candidate.fiscal_year, "line_item": candidate.line_item}
    if year_currency is not None:
        if len(year_currency) != 1:
            left_out.append({**entry, "why": "the primary's currency of the year is not one: "
                                             f"{', '.join(sorted(year_currency)) or 'none'}"})
            return False
        [own_currency] = year_currency
    if own_currency is not None and candidate.currency not in (None, own_currency):
        left_out.append({**entry, "why": f"another currency: {candidate.currency}, not {own_currency}"})
        return False
    wanted = {row.period_end} if row is not None else ends
    if candidate.period_end not in wanted:
        left_out.append({**entry, "why": "another period end"})
        return False
    return True


def _filled(candidate: Fact) -> Fact:
    return replace(candidate, detail={**(candidate.detail or {}), "filled_from": "pdf"})


def merge_pdf(primary: list[Fact], pdf: list[Fact], own_years: Iterable[int] | None,
              own_currency: str | None) -> tuple[list[Fact], dict[str, Any]]:
    """``(the facts the analysis reads, what the PDF added)``. ``own_years``: the years the primary's own
    reports present (``None``: every year it has a figure for, a SEC company). The summary: ``pdf_years``
    (years taken whole), ``note_only_filled`` and ``comparative_filled`` (``[{line_item, fiscal_year}]``),
    ``left_out`` (``[{fiscal_year, why}]``, with a ``line_item`` when it is one line) and
    ``short_periods``."""
    summary: dict[str, Any] = {"pdf_years": [], "note_only_filled": [], "comparative_filled": [],
                               "left_out": [], "short_periods": []}
    reported = reported_years(primary)
    own = set(reported) if own_years is None else {int(y) for y in own_years}
    collided = {f.fiscal_year for f in primary if LABEL_COLLISION in (f.detail or {})}
    by_year: dict[int, list[Fact]] = {}
    for f in pdf:
        if f.source == Source.PDF and Flag.INTERIM not in f.flags:
            by_year.setdefault(f.fiscal_year, []).append(f)

    taken: dict[int, list[Fact]] = {}
    usable: dict[tuple[str, int], Fact] = {}
    for year in sorted(by_year):
        facts = by_year[year]
        if wrong := sorted({f.period_end for f in facts
                            if fiscal_year_label(date.fromisoformat(f.period_end)) != year}):
            # a year stored under another label than its end's (as printed, or one year off) would stand
            # where another year's figures go: never merged (final review, finding 1)
            summary["left_out"].append({"fiscal_year": year, "why": (
                f"mislabelled: a period that ends on {wrong[0]} is fiscal year "
                f"{fiscal_year_label(date.fromisoformat(wrong[0]))}, not {year}")})
            continue
        if (months := _short(facts)) is not None:  # a transition year: shown as such, never in the series
            summary["short_periods"].append({"fiscal_year": year, "months": months})
            summary["left_out"].append({"fiscal_year": year, "why": "short_period", "months": months})
            continue
        valued = [f for f in facts if _valued(f)]
        if year in reported:
            usable.update({(f.line_item, year): f for f in valued})
            continue
        if not valued:
            summary["left_out"].append({"fiscal_year": year, "why": "no figure with a value in the PDF"})
        elif year in collided:
            summary["left_out"].append({"fiscal_year": year, "why": "the primary's labels collide there"})
        elif own_currency is None:
            summary["left_out"].append({"fiscal_year": year, "why": (
                "the primary's currency is not one, so no currency can be matched; never converted")})
        elif {f.currency for f in valued if f.currency} - {own_currency}:
            found = sorted({f.currency for f in valued if f.currency})
            summary["left_out"].append({"fiscal_year": year, "why": (
                f"another currency: {', '.join(found)}, not {own_currency}; never converted")})
        elif len({f.currency for f in valued if f.currency}) > 1:
            summary["left_out"].append({"fiscal_year": year, "why": "figures in more than one currency"})
        else:
            taken[year] = facts

    currency_of = year_currencies(primary)
    out: list[Fact] = []
    present = {(f.line_item, f.fiscal_year) for f in primary}
    for f in primary:
        year = f.fiscal_year
        if year in taken:  # the placeholders of a year the PDF supplies
            continue
        candidate = usable.get((f.line_item, year))
        gap = f.status == Status.MISSING
        note_only = gap and f.reason == NOTE_ONLY and year in own
        comparative = (gap and f.reason == NO_FILING_FOR_YEAR and year not in own
                       and LABEL_COLLISION not in (f.detail or {}))
        if candidate is None or not (note_only and NOTE_ONLY_FROM_PDF or comparative) or not _fits(
                candidate, f, own_currency, reported.get(year, set()), summary["left_out"],
                currency_of.get(year, set())):
            out.append(f)
            continue
        out.append(_filled(candidate))
        summary["note_only_filled" if note_only else "comparative_filled"].append(
            {"line_item": f.line_item, "fiscal_year": year})
    for (line, year), candidate in sorted(usable.items()):  # a line the comparative-only year has no row for
        if year not in own and (line, year) not in present and _fits(
                candidate, None, own_currency, reported.get(year, set()), summary["left_out"],
                currency_of.get(year, set())):
            out.append(_filled(candidate))
            summary["comparative_filled"].append({"line_item": line, "fiscal_year": year})
    for year in sorted(taken):
        out.extend(taken[year])
    summary["pdf_years"] = sorted(taken)
    for key in ("note_only_filled", "comparative_filled"):
        summary[key].sort(key=lambda e: (e["fiscal_year"], e["line_item"]))
    return out, summary


def _days(iso: str) -> date:
    return date.fromisoformat(iso)


def with_interims(own: list[Fact], pdf: list[Fact]) -> list[Fact]:
    """The primary's interim figures with the PDF ones added: the primary's wins where both have a
    figure with a value for the same line and a period of the same length ending within
    ``SAME_PERIOD_DAYS`` of each other (a 10-Q is never replaced by a PDF, nor shadowed by a PDF one
    whose end is a day nearer to what ``latest`` looks for)."""
    held: dict[tuple[str, int | None], list[date]] = {}
    for f in own:
        if f.value is not None:
            held.setdefault((f.line_item, _months(f)), []).append(_days(f.period_end))
    return [*own, *(f for f in pdf if not any(
        abs((_days(f.period_end) - end).days) <= SAME_PERIOD_DAYS
        for end in held.get((f.line_item, _months(f)), ())))]


def _months(f: Fact) -> int | None:
    """The length of a figure's period in whole months (``None`` for an instant)."""
    if f.period_start is None:
        return None
    if (f.detail or {}).get("months"):
        return int((f.detail or {})["months"])
    return round((_days(f.period_end) - _days(f.period_start)).days / 30.4375)


# ---- a line the PDF did not read, in a year that has no other source ----------------------------------

NOT_READ_IN_PDF = "not_read_in_pdf"
# the checks of pdf.assemble that refuse a row whose statement is not known: it may be any statement's
UNKNOWN_STATEMENT = frozenset({"outside_statement", "statement_unproven"})


def unmapped_periods(quarantine: Iterable[dict[str, Any]], interim_reports: Iterable[str] = ()
                     ) -> set[tuple[str, int]]:
    """``(chart statement, fiscal year)`` of every printed row of an annual report that no chart line
    claimed: a row refused before any line was known (``label_not_mapped``, ``label_override_*``,
    ``candidates_*``) has no ``line_item``. These are the periods whose statement may hold a figure nobody
    read. A note has no statement, and the rows of an interim report are not an annual year's. A row cited off
    the pages of the statement it names (``outside_statement``), or on a page that does not prove it
    (``statement_unproven``), may be a row of any statement, a note's too: it counts in each of them."""
    skip = set(interim_reports)
    found: set[tuple[str, int]] = set()
    for row in quarantine:
        body = row.get("body") or {}
        if row.get("line_item") is not None or row.get("report_id") in skip or body.get("year") is None:
            continue
        if row.get("check_failed") in UNKNOWN_STATEMENT:
            found |= {(statement, int(body["year"])) for statement in STATEMENT_OF.values()}
        elif (statement := STATEMENT_OF.get(body.get("statement"))) is not None:
            found.add((statement, int(body["year"])))
    return found


def with_unread_gaps(facts: list[Fact], unmapped: Iterable[tuple[str, int]], chart: Chart
                     ) -> list[Fact]:
    """The facts, with a gap ``not_read_in_pdf`` for each line of a PDF year that the PDF gave no figure
    for, where that year's statement holds a printed row nobody read. A PDF year is one whose figures
    with a value are all the PDF's. The row may well be the absent line (a debt printed under a name no
    label knows): the engine cannot tell it from a line the report does not have, so it must not read
    it as a zero (``Grid.opt``), only as a figure it did not read."""
    wanted: dict[int, set[str]] = {}
    for statement, year in unmapped:
        wanted.setdefault(year, set()).add(statement)
    sources: dict[int, set[Source]] = {}
    for f in facts:
        if f.value is not None and Flag.INTERIM not in f.flags:
            sources.setdefault(f.fiscal_year, set()).add(f.source)
    have = {(f.line_item, f.fiscal_year) for f in facts if Flag.INTERIM not in f.flags}
    ends = {f.fiscal_year: f.period_end for f in facts
            if Flag.INTERIM not in f.flags and f.value is not None}
    company = next((f.company_id for f in facts), "")
    added: list[Fact] = []
    for year, statements in sorted(wanted.items()):
        if sources.get(year) != {Source.PDF}:
            continue
        added += [Fact(company, line.id, year, ends[year], Source.PDF, Status.MISSING,
                       reason=NOT_READ_IN_PDF, document=None)
                  for line in chart.lines if line.statement in statements and (line.id, year) not in have]
    return [*facts, *added]


def unmapped_interim_periods(quarantine: Iterable[dict[str, Any]], reports: Iterable[PdfReport]
                             ) -> set[tuple[str, str | None, str]]:
    """``(chart statement, period_start, period_end)`` of every printed row of an interim report that no
    chart line claimed, the rows ``unmapped_periods`` counts for an annual year, at the period of the
    column it was read in: the interim's own or its comparative, a balance at its date alone
    (``period_start`` ``None``). A report whose stored header no longer loads places no row."""
    headers = {}
    for report in reports:
        if report.kind == "interim":
            try:
                headers[report.report_id] = header_of(report)
            except CandidateError:
                continue
    found: set[tuple[str, str | None, str]] = set()
    for row in quarantine:
        body = row.get("body") or {}
        header = headers.get(row.get("report_id"))
        if header is None or row.get("line_item") is not None or body.get("year") is None:
            continue
        column = body.get("column")
        if column not in ("current", "comparative"):  # a row refused before its column was known
            column = "current" if str(body["year"]) == str(header.fiscal_year) else "comparative"
        statements = (STATEMENT_OF.values() if row.get("check_failed") in UNKNOWN_STATEMENT
                      else [STATEMENT_OF.get(body.get("statement"))])
        found |= {(statement, *column_period(header, statement, column))
                  for statement in statements if statement is not None}
    return found


def with_unread_interim_gaps(facts: list[Fact], unmapped: Iterable[tuple[str, str | None, str]],
                             chart: Chart) -> list[Fact]:
    """The interim facts, with a gap ``not_read_in_pdf`` for each line of an interim period that the PDF
    gave no figure for, where that period's statement holds a printed row nobody read: the rule of
    ``with_unread_gaps`` for an annual year. A period is the PDF's when its figures with a value are all
    the PDF's; a period another source gives keeps that source's reading of an absent line."""
    interim = [f for f in facts if Flag.INTERIM in f.flags]
    added: list[Fact] = []
    for statement, start, end in sorted(unmapped, key=lambda p: (p[2], p[1] or "", p[0])):
        here = [f for f in interim if f.period_end == end and f.period_start == start]
        valued = [f for f in here if f.value is not None]
        if not valued or {f.source for f in valued} != {Source.PDF}:
            continue
        model, have = valued[0], {f.line_item for f in here}
        detail = {k: model.detail[k] for k in ("months", "filed", "form", "fiscal_year") if k in model.detail}
        added += [Fact(model.company_id, line.id, model.fiscal_year, end, Source.PDF, Status.MISSING,
                       period_start=start, reason=NOT_READ_IN_PDF, document=None, flags=(Flag.INTERIM,),
                       detail=detail)
                  for line in chart.lines if line.statement == statement and line.id not in have
                  and (line.kind == "instant") == (start is None)]
    return [*facts, *added]


# ---- what the Ficha says about the PDF ----------------------------------------------------------------


def pdf_identity(facts: list[Fact], interim: list[Fact], summary: dict[str, Any],
                 years: Iterable[int] | None = None) -> dict[str, Any] | None:
    """The PDF part of the Ficha: the years by state, what check 3 did and did not look at, the carve-out
    years, the derived lines, the interims and what was left out. ``None`` when the PDF gave nothing."""
    wanted = None if years is None else set(years)
    mine = [f for f in facts if f.source == Source.PDF and (wanted is None or f.fiscal_year in wanted)]
    halves = [f for f in interim if f.source == Source.PDF]
    if not mine and not halves and not summary.get("left_out") and not summary.get("short_periods"):
        return None
    by_year: dict[int, list[Fact]] = {}
    for f in mine:
        if f.value is not None:
            by_year.setdefault(f.fiscal_year, []).append(f)
    state = {year: weakest(f.status for f in fs) for year, fs in by_year.items()}
    vouched = next((f.detail["esef_vouched"] for f in sorted(mine, key=lambda f: f.fiscal_year)
                    if (f.detail or {}).get("esef_vouched")), None)
    out: dict[str, Any] = {
        "years": {str(s): sorted(y for y, st in state.items() if st == s) for s in PDF_STATES},
        "not_looked": sorted(({"line_item": f.line_item, "fiscal_year": f.fiscal_year,
                               "why": f.detail["esef_overlap"]}
                              for f in mine if f.value is not None
                              and (f.detail or {}).get("esef_overlap") in NOT_LOOKED_AT),
                             key=lambda e: (e["why"], e["line_item"], e["fiscal_year"])),
        "check2_is_check3": sorted({f.fiscal_year for f in mine if (f.detail or {}).get("check2_is_check3")}),
        "carve_out": sorted({f.fiscal_year for f in mine if Flag.CARVE_OUT in f.flags}),
        "derived": sorted(({"line_item": f.line_item, "fiscal_year": f.fiscal_year, "status": str(f.status)}
                           for f in mine if f.value is not None and (f.detail or {}).get("derived")),
                          key=lambda e: (e["line_item"], e["fiscal_year"])),
        "interim": sorted({f.fiscal_year for f in halves if f.value is not None}),
        "short_periods": list(summary.get("short_periods", ())),
        "left_out": list(summary.get("left_out", ())),
        "filled": {"note_only": list(summary.get("note_only_filled", ())),
                   "comparative": list(summary.get("comparative_filled", ()))},
    }
    if vouched:
        out["esef_overlap"] = {"year": vouched["year"], "direct": bool(vouched.get("direct"))}
    return out
