"""The restated balances of a property company (spec of real estate, D, «The restated balance»).

``report.py`` hands over the balances a report gives again under the restatement axis and proves to be
whole. Here they take the place of what older reports printed for those dates: a concept the restated
column does not bring is a gap, never the figure at the old basis. The lines whose figure of an overlapping
year changed enter the basis register (``restated_basis``), and no mean or growth is computed across it.

An ordinary company never comes here: it reads as it did, whatever its file holds.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from typing import Any

from valor import realestate
from valor.chart import Chart
from valor.esef.report import EsefReport, fiscal_year_label
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact
from valor.sec.facts import RawFact

EVENT = "restated_basis"
NOT_IN_RESTATED = "not_in_restated_balance"


def _without_replaced(facts: list[RawFact], report: EsefReport) -> list[RawFact]:
    """The facts less the balances older reports printed for the dates ``report`` restates."""
    return [f for f in facts if not (f.start is None and f.end in report.restated
                                     and f.filed < report.fiscal_end and f.unit != "shares")]


def merged(reports: list[EsefReport]) -> list[RawFact]:
    """The facts of the reports (oldest first), the restated balances in place of the published ones."""
    facts = [f for r in reports for f in r.facts]
    for report in reports:
        if report.restated:
            facts = _without_replaced(facts, report)
            facts += [f for found in report.restated.values() for f in found]
    return facts


def signs(reports: list[EsefReport], currency: str) -> dict[str, dict[str, str | None]]:
    """``realestate.raw_signs`` on the restated basis. The property of a year that was published and is not
    on that basis (the restated balance does not bring it, or the restatement cannot be proved) is ``None``:
    a gap with that reason, never the old figure."""
    property_ = realestate.INVESTMENT_PROPERTY
    facts = merged(reports)
    for report in reports:
        given = {f.end for f in report.facts if f.concept == property_}
        doubted = report.unproven - given
        facts = [f for f in facts if not (f.concept == property_ and f.end in doubted
                                          and f.filed < report.fiscal_end)]
    out: dict[str, dict[str, str | None]] = dict(realestate.raw_signs(facts, currency))
    published = realestate.raw_signs((f for r in reports for f in r.facts), currency)
    # the years a restatement touches: elsewhere a property not given is what it was
    touched = {str(fiscal_year_label(day)) for r in reports for day in (*r.restated, *r.unproven)}
    for year, figures in published.items():
        if year in touched and property_ in figures and property_ not in out.get(year, {}):
            out.setdefault(year, {})[property_] = None
    return out


def _events(chart: Chart, report: EsefReport, published: dict, facts: list[Fact],
            old_signs: dict, new_signs: dict) -> list[dict[str, Any]]:
    """One event for the balance and one for the flows, from the first year of each that changed."""
    changed: dict[bool, dict[str, set[tuple[int, str]]]] = {True: {}, False: {}}  # is a flow -> line
    flow = {line.id: line.kind == "flow" for line in chart.lines}
    for f in facts:
        old = published.get((f.line_item, f.fiscal_year))
        if old is not None and f.value is not None and f.value != old.value:
            changed[flow[f.line_item]].setdefault(f.line_item, set()).add((f.fiscal_year, f.period_end))
    ends = {str(fiscal_year_label(day)): day.isoformat() for day in report.restated}
    property_ = realestate.INVESTMENT_PROPERTY
    for year, end in ends.items():
        old, new = old_signs.get(year, {}).get(property_), new_signs.get(year, {}).get(property_)
        if old is not None and new is not None and old != new:
            changed[False].setdefault(property_, set()).add((int(year), end))
    events = []
    for lines in (changed[False], changed[True]):
        if lines:
            year, end = min(found for years in lines.values() for found in years)
            events.append({"id": EVENT, "first_fiscal_year": year, "period_end": end,
                           "lines": sorted(lines), "evidence": f"restated in {report.filing_id}"})
    return events


def apply(chart: Chart, reports: list[EsefReport], facts: list[Fact], currency: str,
          normalised: Callable[[list[RawFact]], list[Fact]]) -> tuple[list[Fact], list[dict[str, Any]]]:
    """(the figures with their new gaps named, the events of the basis register). ``facts`` are the figures
    of ``merged``; ``normalised`` gives those of other raw facts, to know what had been published."""
    events: list[dict[str, Any]] = []
    balance = {line.id for line in chart.lines if line.kind != "flow"}
    for report in (r for r in reports if r.restated):
        older = [f for r in reports for f in r.facts if f.filed < report.fiscal_end]
        if not older:
            continue
        published = {(f.line_item, f.fiscal_year): f for f in normalised(older) if f.value is not None}
        days = {day.isoformat() for day in report.restated}
        facts = [replace(f, reason=NOT_IN_RESTATED)
                 if f.value is None and f.reason in (NOT_TAGGED, NO_FILING_FOR_YEAR) and f.period_end in days
                 and f.line_item in balance and (f.line_item, f.fiscal_year) in published else f
                 for f in facts]
        events += _events(chart, report, published, facts, realestate.raw_signs(older, currency),
                          signs(reports, currency))
    return facts, events
