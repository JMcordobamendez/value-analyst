"""The restated balances of a property company (spec of real estate, D, «The restated balance»).

``report.py`` hands over the balances a report gives again under the restatement axis and proves to be
whole. Here they take the place of what older reports printed for those dates: a concept the restated
column does not bring is a gap, never the figure at the old basis; where no column proves to be whole, the
older figures of the date are gaps all the same. The lines whose figure of an overlapping
year changed enter the basis register (``restated_basis``), and no mean or growth is computed across it.

An ordinary company never comes here: it reads as it did, whatever its file holds.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any

from valor import realestate
from valor.chart import Chart
from valor.esef.report import EsefReport, fiscal_year_label
from valor.model import (
    NO_FILING_FOR_YEAR,
    NOT_IN_RESTATED,
    NOT_TAGGED,
    PROPERTY_NOT_REPEATED,
    RESTATED_BASIS,
    Fact,
    Flag,
)
from valor.numbers import same_value
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

# Payments whose sign is the tag's own convention: the same figure with the other sign restates nothing.
SIGN_ONLY_LINES = ("interest_paid",)
RESTATEMENT_DETAIL = ("original_value", "original_document", "restated_in", "history")


def _given_again(report: EsefReport) -> set[date]:
    """The balance dates ``report`` has a restatement column for, proved or not."""
    return set(report.restated) | report.unproven


def _without_replaced(facts: list[RawFact], report: EsefReport) -> list[RawFact]:
    """The facts less the balances older reports printed for the dates ``report`` gives again: with no
    proved column, those dates keep only what it says plain."""
    return [f for f in facts if not (f.start is None and f.end in _given_again(report)
                                     and f.filed < report.fiscal_end and f.unit != "shares")]


def merged(reports: list[EsefReport]) -> list[RawFact]:
    """The facts of the reports (oldest first), the restated balances in place of the published ones."""
    facts = [f for r in reports for f in r.facts]
    for report in reports:
        facts = _without_replaced(facts, report)
        facts += [f for found in report.restated.values() for f in found]
    return facts


def _not_repeated(reports: list[EsefReport]) -> set[date]:
    """The closes whose property the newest report with the flows of that year does not tag plain: the basis
    of what older reports printed there, nobody says."""
    newest: dict[date, EsefReport] = {}
    for report in reports:  # oldest first
        newest.update({f.end: report for f in report.facts
                       if f.start is not None and is_annual_duration(f.start, f.end)})
    restated = {day for report in reports for day in report.restated}
    return {day for day, report in newest.items() if day not in restated and not any(
        f.concept == realestate.INVESTMENT_PROPERTY and f.start is None and f.end == day
        for f in report.facts)}


def signs(reports: list[EsefReport], currency: str) -> dict[str, dict[str, str | None]]:
    """``realestate.raw_signs`` on the restated basis. The property of a year that was published and is not
    on that basis is never the old figure: ``None`` where a restatement gives the date again, else (the
    newest report of the year does not repeat it) the code of that reason."""
    property_ = realestate.INVESTMENT_PROPERTY
    doubted = _not_repeated(reports)
    facts = [f for f in merged(reports) if not (f.concept == property_ and f.end in doubted)]
    out: dict[str, dict[str, str | None]] = dict(realestate.raw_signs(facts, currency))
    published = realestate.raw_signs((f for r in reports for f in r.facts), currency)
    again = {str(fiscal_year_label(day)) for r in reports for day in _given_again(r)}
    # elsewhere a property not given is what it was
    touched = again | {str(fiscal_year_label(day)) for day in doubted}
    for year, figures in published.items():
        if year in touched and property_ in figures and property_ not in out.get(year, {}):
            out.setdefault(year, {})[property_] = None if year in again else PROPERTY_NOT_REPEATED
    return out


def _events(report: EsefReport, published: dict, facts: list[Fact], old_signs: dict,
            new_signs: dict) -> list[dict[str, Any]]:
    """One event for each first year from which some line, of the balance or of the flows, changed."""
    changed: dict[str, set[tuple[int, str]]] = {}  # line -> (year, end) of each figure that changed
    for f in facts:
        old = published.get((f.line_item, f.fiscal_year))
        if old is None or f.value is None or f.value == old.value:
            continue
        if f.line_item in SIGN_ONLY_LINES and f.value == -old.value:
            continue
        changed.setdefault(f.line_item, set()).add((f.fiscal_year, f.period_end))
    property_ = realestate.INVESTMENT_PROPERTY
    for day in report.restated:
        year = str(fiscal_year_label(day))
        old, new = old_signs.get(year, {}).get(property_), new_signs.get(year, {}).get(property_)
        if old is not None and new is not None and old != new:
            changed.setdefault(property_, set()).add((int(year), day.isoformat()))
    first: dict[tuple[int, str], list[str]] = {}
    for line, years in changed.items():
        first.setdefault(min(years), []).append(line)
    by_year: dict[int, dict[str, Any]] = {}
    for (year, end), lines in sorted(first.items()):
        event = by_year.setdefault(year, {"id": RESTATED_BASIS, "first_fiscal_year": year, "period_end": end,
                                          "lines": [], "evidence": f"restated in {report.filing_id}"})
        event["lines"] = sorted([*event["lines"], *lines])
    return list(by_year.values())


def _marked(f: Fact, old: Fact | None, report: EsefReport) -> Fact:
    """``f`` with the restatement it is, like any other: the older balances are not among its facts, so
    ``normalise`` could not see them. ``old`` is the published figure, which may be a restatement already."""
    if old is None or f.value is None or Flag.RESTATED in f.flags:
        return f
    # a derived figure takes the mark of its components and no history: it is not a restatement of its own
    before = old.detail if Flag.RESTATED in old.flags and "history" in old.detail else None
    if f.value == old.value:
        if before is None:
            return f
        found = {key: before[key] for key in RESTATEMENT_DETAIL if key in before}
    else:
        history = before["history"] if before else [{"value": str(old.value), "document": old.document}]
        found = {"original_value": before["original_value"] if before else str(old.value),
                 "original_document": before["original_document"] if before else old.document,
                 "restated_in": report.filing_id,
                 "history": [*history, {"value": str(f.value), "document": f.document}]}
    return replace(f, flags=(*f.flags, Flag.RESTATED), detail={**f.detail, **found})


def _first_document(old: Fact, older: list[RawFact]) -> str | None:
    """The earliest of the older reports that has the figure of ``old``; a derived one keeps its own."""
    found = [f for f in older if f.concept == old.concept and f.end.isoformat() == old.period_end
             and same_value(f.value, old.value)]
    return min(found, key=lambda f: f.filed).accession if found else old.document


def apply(chart: Chart, reports: list[EsefReport], facts: list[Fact], currency: str,
          normalised: Callable[[list[RawFact]], list[Fact]]) -> tuple[list[Fact], list[dict[str, Any]]]:
    """(the figures with their new gaps named and their changes marked, the events of the basis register).
    ``facts`` are the figures of ``merged``; ``normalised`` gives those of other raw facts, to know what had
    been published."""
    events: list[dict[str, Any]] = []
    balance = {line.id for line in chart.lines if line.kind != "flow"}
    for report in (r for r in reports if _given_again(r) or r.traced):
        older = [f for r in reports for f in r.facts if f.filed < report.fiscal_end]
        if not older:
            continue
        published = {(f.line_item, f.fiscal_year): replace(f, document=_first_document(f, older))
                     for f in normalised(older) if f.value is not None}
        days = {day.isoformat() for day in _given_again(report)}
        facts = [replace(f, reason=NOT_IN_RESTATED)
                 if f.value is None and f.reason in (NOT_TAGGED, NO_FILING_FOR_YEAR) and f.period_end in days
                 and f.line_item in balance and (f.line_item, f.fiscal_year) in published else f
                 for f in facts]
        events += _events(report, published, facts, realestate.raw_signs(older, currency),
                          signs(reports, currency))
        facts = [f if f.period_end not in days else
                 _marked(f, published.get((f.line_item, f.fiscal_year)), report) for f in facts]
    return facts, events
