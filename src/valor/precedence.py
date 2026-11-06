"""A company in two sources (an ESEF report and a SEC 20-F): which figures the analysis reads.

The spec: "the primary source is the one of the primary listing, configurable per company; the other
is a cross-check, and a disagreement beyond rounding gives status conflict with both values". Each
source is normalised and checked on its own (its own identities, restatements and overrides); this
module only reads the two stored series and puts them together, year by year, never line by line
across sources within one year (a balance sheet is never half from each; a comparative is only
compared, never used in place of the other source's figure):

* a year the primary source reports is the primary's; each of its figures is compared with the
  cross-check's figure of the same line, year and period end: the same value within rounding is kept
  (``detail.cross_check`` says so), another value is a conflict with both values and both documents;
* a year the primary has only as the comparative of a later report is not its own: where the cross-check
  reports it as its own, that year is the cross-check's whole (a gap of it stays a gap) and the
  comparative figures are only compared with it;
* a year only the cross-check reports (a 20-F before the first ESEF report) is the cross-check's, with
  its own source on every figure, when it is in the same currency; in another currency it is left out
  and said, never converted;
* the years are paired by their period end, not by their label: a year to March is 2024 in an ESEF
  report (decision 0002) and may be 2025 at the SEC; a year only the cross-check has takes the label
  the primary gives its neighbours (``detail.fiscal_year_in_source`` keeps its own);
* a year with the same label but another period end in each source is not compared, and said.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable
from decimal import Decimal
from typing import Any

from valor.model import NO_FILING_FOR_YEAR, Fact, Status
from valor.numbers import same_value

SOURCES_CONFLICT = "conflict:sources"


def _compared(f: Fact) -> Decimal | None:
    """The value a source stands for in the cross-check: its figure, or the zero that
    ``capexzero`` refused (a refused zero is a gap for the reader, not a silence in the other
    source's eyes: the two sources still disagree)."""
    if f.value is not None or "refused" not in (f.detail or {}):
        return f.value
    return Decimal(f.detail["refused"]["value"])


def _reported(facts: Iterable[Fact]) -> dict[int, set[str]]:
    """fiscal year -> its period ends, for the years some figure of the source reports."""
    out: dict[int, set[str]] = {}
    for f in facts:
        if f.reason != NO_FILING_FOR_YEAR:
            out.setdefault(f.fiscal_year, set()).add(f.period_end)
    return out


def _currency(facts: Iterable[Fact]) -> str | None:
    found = {f.currency for f in facts if f.value is not None and f.currency}
    return found.pop() if len(found) == 1 else None


def _relabel(mine: dict[int, set[str]], theirs: dict[int, set[str]]) -> dict[int, int]:
    """The cross-check's fiscal years in the primary's labels: by the period end both give; a year
    whose end the primary does not have moves by the shift the shared ends show (none: no shift)."""
    label_of = {end: year for year, ends in mine.items() for end in ends}
    paired = {year: label_of[end] for year, ends in theirs.items() for end in sorted(ends) if end in label_of}
    shift = Counter(m - t for t, m in paired.items()).most_common(1)
    return {year: paired.get(year, year + (shift[0][0] if shift else 0)) for year in theirs}


def relabel_events(primary: list[Fact], secondary: list[Fact],
                   events: Iterable[dict[str, Any]]) -> list[dict[str, Any]]:
    """The basis events of the secondary source with the primary's year labels: by the period end
    the event carries, else by the shift ``_relabel`` finds. The secondary's own label may be a year
    off (a year to March), and the analysis reads the primary's labels."""
    mine, theirs = _reported(primary), _reported(secondary)
    label, label_of = _relabel(mine, theirs), {e: y for y, ends in mine.items() for e in ends}
    return [{**event, "first_fiscal_year": label_of.get(
        event.get("period_end"), label.get(event["first_fiscal_year"], event["first_fiscal_year"]))}
        for event in events]


def _from_comparative(f: Fact, twin: Fact, year: int, summary: dict[str, Any]) -> Fact:
    """A year the primary has only as a comparative and the cross-check as its own: the year is the
    cross-check's whole, each line its fact as it is (a gap keeps its own reason). The comparative is
    only compared, where both have a value; where only the comparative has one, it is not used."""
    if f.value is not None and twin.value is not None and year not in summary["compared_years"]:
        summary["compared_years"].append(year)
    if f.value is not None and twin.value is not None and not same_value(f.value, twin.value):
        alternatives = [{"source": str(x.source), "document": x.document, "concept": x.concept,
                         "value": format(x.value, "f")} for x in (f, twin)]
        summary["conflicts"].append({"line_item": f.line_item, "fiscal_year": year,
                                     "values": alternatives})
        return Fact(f.company_id, f.line_item, year, f.period_end, f.source, Status.CONFLICT,
                    unit=f.unit, period_start=f.period_start, currency=f.currency,
                    document=f.document, concept=f.concept,
                    reason=SOURCES_CONFLICT, detail={"alternatives": alternatives})
    detail = dict(twin.detail)
    if twin.fiscal_year != year:
        detail["fiscal_year_in_source"] = twin.fiscal_year
    if f.value is not None and twin.value is not None:
        summary["agreed"] += 1
        detail["cross_check"] = {"source": str(f.source), "document": f.document, "agrees": True}
    return Fact(**{**twin.__dict__, "fiscal_year": year, "detail": detail})


def merge(primary: list[Fact], secondary: list[Fact], own_years: Iterable[int] | None = None
          ) -> tuple[list[Fact], dict[str, Any]]:
    """(the facts the analysis reads, what was compared and with what result). ``own_years``: the
    years the primary's own reports present (default: every year it has a figure for). A year the
    primary has only as the comparative of a later report is not its own: where the cross-check
    reports it as its own, its figures are taken, and the comparative ones are still compared."""
    mine, theirs = _reported(primary), _reported(secondary)
    own = set(mine) if own_years is None else set(own_years)
    label = _relabel(mine, theirs)
    clash = {y for y, n in Counter(label.values()).items() if n > 1}  # two cross-check years, one label
    theirs = {label[year]: ends for year, ends in theirs.items() if label[year] not in clash}
    other = {(f.line_item, label.get(f.fiscal_year, f.fiscal_year)): f for f in secondary
             if label.get(f.fiscal_year, f.fiscal_year) not in clash}
    same_currency = _currency(primary) == _currency(secondary) or not secondary or not primary
    summary: dict[str, Any] = {"primary_years": sorted(mine), "cross_check_years": [], "compared_years": [],
                               "not_compared": [], "agreed": 0, "conflicts": []}
    for year in sorted(clash):
        summary["not_compared"].append({"fiscal_year": year,
                                        "why": "two cross-check years fall on one label"})
    out: list[Fact] = []
    taken: set[int] = set()
    for f in primary:
        year = f.fiscal_year
        if year not in mine:  # padding: a year only the other source may have
            if year in theirs and same_currency and (f.line_item, year) in other:
                taken_fact = other[(f.line_item, year)]
                if taken_fact.fiscal_year != year:
                    taken_fact = Fact(**{**taken_fact.__dict__, "fiscal_year": year, "detail": {
                        **taken_fact.detail, "fiscal_year_in_source": taken_fact.fiscal_year}})
                out.append(taken_fact)
                taken.add(year)
            else:
                out.append(f)
            continue
        twin = other.get((f.line_item, year))
        if (year not in own and year in theirs and same_currency and theirs[year] == mine[year]
                and twin is not None and twin.reason != NO_FILING_FOR_YEAR):
            out.append(_from_comparative(f, twin, year, summary))  # a comparative-only year
            taken.add(year)
            continue
        if year not in theirs or twin is None or twin.reason == NO_FILING_FOR_YEAR:
            out.append(f)
            continue
        if theirs[year] != mine[year] or not same_currency:
            why = "another period end" if same_currency else "another currency"
            entry = {"fiscal_year": year, "why": why}
            if entry not in summary["not_compared"]:
                summary["not_compared"].append(entry)
            out.append(f)
            continue
        if year not in summary["compared_years"]:
            summary["compared_years"].append(year)
        mine_value, their_value = _compared(f), _compared(twin)
        if mine_value is None or their_value is None:
            out.append(f)
            continue
        agree = same_value(mine_value, their_value)
        alternatives = [{"source": str(x.source), "document": x.document, "concept": x.concept,
                         "value": format(v, "f")} for x, v in ((f, mine_value), (twin, their_value))]
        if f.value is None or twin.value is None:  # a refused zero (capexzero): no figure to agree on
            if not agree:  # the sources still disagree, and the gap keeps its own reason
                summary["conflicts"].append({"line_item": f.line_item, "fiscal_year": year,
                                             "values": alternatives})
            out.append(f)
        elif agree:
            summary["agreed"] += 1
            out.append(Fact(**{**f.__dict__, "detail": {**f.detail, "cross_check": {
                "source": str(twin.source), "document": twin.document, "agrees": True}}}))
        else:
            summary["conflicts"].append({"line_item": f.line_item, "fiscal_year": year,
                                         "values": alternatives})
            out.append(Fact(f.company_id, f.line_item, year, f.period_end, f.source, Status.CONFLICT,
                            unit=f.unit, currency=f.currency, period_start=f.period_start,
                            document=f.document, concept=f.concept,
                            reason=SOURCES_CONFLICT, detail={"alternatives": alternatives}))
    summary["cross_check_years"] = sorted(taken)
    rows = {f.fiscal_year for f in primary}
    if same_currency:
        for year in sorted(theirs):
            if year not in mine and year not in rows:
                summary["not_compared"].append({"fiscal_year": year,
                                                "why": "the primary has no row for this year"})
    if not same_currency and any(y not in mine for y in theirs):
        summary["not_compared"].append({"fiscal_year": None, "why": "the cross-check is in another "
                                        "currency: its own years are left out, never converted"})
    return out, summary
