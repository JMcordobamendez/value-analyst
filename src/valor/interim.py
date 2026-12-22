"""Interim (10-Q) figures after the last annual report, kept flagged ``interim``.

The 10-year series never reads them (``Store.facts`` leaves them out unless asked): they are
stored so that the latest-period analysis (``valor latest``, LTM: Plan 2) can be built without
fetching again. Nothing is derived here. A 10-Q for the third quarter tags the quarter (3
months) AND the nine months to date: both are stored as reported, each with its own start,
because year-to-date is what the company reports and a standalone quarter is only ever
subtracted later, and only on one basis.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Iterable
from datetime import date
from decimal import Decimal
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.model import AMBIGUOUS_CONCEPT, NOT_TAGGED, SPLIT_ADJUSTMENT_UNKNOWN, Fact, Flag, Source, Status
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels
from valor.sec.facts import RawFact
from valor.select import CONFLICT, RESTATED, Obs, select_value, split_gated
from valor.splits import CoverJump

BALANCE_ANCHOR = "total_assets"
CURRENCY_UNIT = re.compile(r"^[A-Z]{3}$")
ANNUAL_FILING_FORMS = ("10-K", "10-K405", "10-KT", "20-F", "40-F")
INTERIM_FORMS = ("10-Q", "10-QT")
INTERIM_MIN_DAYS = 55  # a 13-week quarter is 91 days; shorter periods are not reported alone
INTERIM_MAX_DAYS = 300  # nine months is about 273 days; a full year is 350+


class InterimFault(ValueError):
    """An invariant of the interim figures broke: a fault of the program, not of the data."""


def is_interim_form(form: str) -> bool:
    return form.removesuffix("/A") in INTERIM_FORMS


def is_interim_duration(start: date | None, end: date) -> bool:
    return start is not None and INTERIM_MIN_DAYS <= (end - start).days <= INTERIM_MAX_DAYS


def signed(value: Decimal, sign: int) -> Decimal:
    """The value with the line's sign applied; zero stays plain zero (never ``-0``)."""
    out = value * sign
    return out if out else Decimal(0)


def instant_gate_concepts(chart: Chart, mapping: Mapping) -> frozenset[str]:
    """Concepts that are balances (instants), judged by the period-end balance, not by a report."""
    return frozenset(c.concept for line in chart.lines if line.kind == "instant"
                     for c in mapping.for_line(line.id))


def balance_anchor_concepts(mapping: Mapping) -> frozenset[str]:
    """Concepts of the balance sheet's anchor line (total assets): an instant of one of them shows
    a balance sheet exists for that date. Any other instant could come from the statement of
    equity, which covers more dates than the balance sheet does."""
    return frozenset(c.concept for c in mapping.for_line(BALANCE_ANCHOR))


def ambiguous_gap(mapping: Mapping, line_id: str, claimed: frozenset[str],
                  observed: Callable[[str], bool]) -> tuple[str, dict[str, Any]] | None:
    """The reason and detail of a line whose only reported concept is an ambiguous one, or None.
    ``observed(concept)`` says whether the period reports it; a concept an active override maps
    to ANY line is decided (``claimed``): it cannot be mapped twice. Shared by the annual and the
    interim paths so that neither can read what the other refuses."""
    for concept in mapping.ambiguous_for(line_id):
        if concept not in claimed and observed(concept):
            return f"{AMBIGUOUS_CONCEPT}:{concept}", {"concept": concept, "resolve_with": (
                f"valor override <company> {concept} {line_id} --from <date> "
                "--to <date> --reason ...")}
    return None


def months_of(start: date, end: date) -> int:
    return round((end - start).days / 30.44)


def interim_figures(
    company_id: str, raw: list[RawFact], chart: Chart, mapping: Mapping, *, currency: str,
    labels: YearLabels, unit_for: dict[str, str], overrides: Iterable[Override] = (),
    cover_jump: CoverJump | None = None, source: Source = Source.SEC_XBRL,
    cover_check: str = "ok",
) -> list[Fact]:
    scope = _scope(raw, labels)
    if scope is None:
        return []
    reports, last_end, last_label, in_scope = scope
    index: dict[tuple[str, date | None, date], list[RawFact]] = defaultdict(list)
    for f in in_scope:
        index[(f.concept, f.start, f.end)].append(f)
    instant_gates = instant_gate_concepts(chart, mapping)
    anchors = balance_anchor_concepts(mapping)
    balance_ends = frozenset(end for concept, start, end in index
                             if start is None and concept in anchors)
    periods = {(start, end) for _, start, end in index}

    active = [o for o in overrides if o.active and o.key_kind == "concept"]
    facts: list[Fact] = []
    for line in chart.lines:
        for start, end in sorted(periods, key=lambda p: (p[1], p[0] or date.min)):
            if (line.kind == "flow") != (start is not None):
                continue
            fact = _figure(company_id, source, line, start, end, currency, unit_for, index,
                           mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                           reports, labels, last_end, last_label, cover_jump, cover_check,
                           instant_gates, balance_ends,
                           frozenset(o.key for o in active if o.covers(end)))
            if fact:
                facts.append(fact)
    return facts


def _scope(raw: list[RawFact], labels: YearLabels):
    """(10-Q reports after the last annual report, its end, its label, their facts that count)."""
    annual_filings = [f.filed for f in raw if f.form in ANNUAL_FILING_FORMS]
    if not annual_filings or not labels.own:
        return None
    last_filed, last_end = max(annual_filings), max(labels.own)
    reports = {f.accession: f for f in raw if is_interim_form(f.form) and f.filed > last_filed}
    if not reports:
        return None
    in_scope = [f for f in raw if f.accession in reports and (
        (f.start is None and f.end > last_end)  # a balance at an interim date
        or is_interim_duration(f.start, f.end))]
    return reports, last_end, labels.own[last_end], in_scope


def count_other_currency(raw: list[RawFact], labels: YearLabels, currency: str) -> int:
    """Interim monetary facts in a currency other than the reporting one: left out, but counted."""
    scope = _scope(raw, labels)
    if scope is None:
        return 0
    return sum(1 for f in scope[3] if CURRENCY_UNIT.match(f.unit) and f.unit != currency
               and f.concept.startswith(("us-gaap:", "ifrs-full:")))


def _fiscal_year(end: date, labels: YearLabels, last_end: date, last_label: int) -> int:
    """The fiscal year an interim period belongs to: that of the annual end at or after it."""
    if end > last_end:
        return last_label + max(1, round((end - last_end).days / 365.25 + 0.49))
    later = [e for e in labels.annual_ends if e >= end]
    return labels.label(min(later))[0] if later else last_label


def _tagged_in(index: dict[tuple[str, date | None, date], list[RawFact]], start: date | None,
               end: date, instant_gates: frozenset[str]):
    """Is a gate concept tagged for the period? A duration gate is judged against the newest 10-Q
    reporting the period; a balance gate (``MinorityInterest``) against any 10-Q reporting that
    balance at the period end (the newest one may only carry its own quarter-end balance)."""
    def tagged(gate: str, accession: str, *, nonzero: bool = False) -> bool:
        if gate in instant_gates:
            return any(f.value != 0 or not nonzero for f in index.get((gate, None, end), []))
        return any(f.accession == accession and (f.value != 0 or not nonzero)
                   for f in index.get((gate, start, end), []))
    return tagged


def _figure(
    company_id: str, source: Source, line: ChartLine, start: date | None, end: date,
    currency: str, unit_for: dict[str, str], index: dict[tuple[str, date | None, date], list[RawFact]],
    mapping: Mapping, overrides: list[Override], reports: dict[str, RawFact], labels: YearLabels,
    last_end: date, last_label: int, cover_jump: CoverJump | None, cover_check: str = "ok",
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
    claimed: frozenset[str] = frozenset(),
) -> Fact | None:
    unit = unit_for[line.unit]
    overridden = {o.key for o in overrides}
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in overrides] + [
        c for c in mapping.for_line(line.id) if c.concept not in overridden]
    per_candidate = [
        (cand, [Obs(cand.concept, signed(f.value, cand.sign), f.accession, f.filed, f.start,
                    f.form.endswith("/A"))
                for f in index.get((cand.concept, start, end), []) if f.unit == unit])
        for cand in candidates]
    usable, left_out = split_gated(per_candidate, _tagged_in(index, start, end, instant_gates))
    selection = select_value(usable)
    gap = None
    if selection is None and not left_out:
        gap = ambiguous_gap(mapping, line.id, claimed, lambda concept: any(
            f.unit == unit for f in index.get((concept, start, end), [])))
        if gap is None:  # an interim period the filings report for other lines
            return None
    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id,
        fiscal_year=_fiscal_year(end, labels, last_end, last_label),
        period_start=start.isoformat() if start else None, period_end=end.isoformat(),
        source=source)
    detail: dict[str, Any] = {}
    if start is not None:
        months = months_of(start, end)
        detail.update(months=months, cumulative=months > 3)
    if gap is not None:  # reported only under a concept that could be this line or another
        return Fact(**base, status=Status.MISSING, reason=gap[0], flags=(Flag.INTERIM,),
                    detail={**detail, **gap[1]})
    if selection is None:  # reported, but only by a candidate its condition left out
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED, flags=(Flag.INTERIM,),
                    detail={**detail, "shadowed": left_out})
    if selection.shadowed or left_out:
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if selection.status == CONFLICT:
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    flags=(Flag.INTERIM,),
                    detail={**detail, **conflict_detail(selection, overrides)})
    if selection.chosen is None or selection.candidate is None:
        raise InterimFault(f"{line.id} {end}: a selection without a chosen value")
    chosen = selection.chosen
    report = reports[chosen.accession]
    detail.update(form=report.form, filing_fp=report.fp, filed=chosen.filed.isoformat())
    per_unit = line.unit in ("shares", "per_share")
    if per_unit and cover_jump:
        return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN,
                    flags=(Flag.INTERIM,),
                    detail={**detail, "cover_count_jump": cover_jump.as_detail(),
                            "as_printed": str(chosen.value)})
    if per_unit and cover_check == "not_available":
        detail["split_check"] = "cover_count_not_available"  # a later split cannot be ruled out
    gate = selection.candidate.unless_tagged
    if gate:  # a gated candidate was chosen: say which concepts were absent, and which not looked for
        unchecked = [g for g in gate if g in instant_gates and end not in balance_ends]
        detail["none_tagged"] = [g for g in gate if g not in unchecked]
        if unchecked:
            detail["gate_unchecked"] = unchecked
    flags = [Flag.INTERIM]
    if selection.candidate.judgement:
        flags.append(Flag.JUDGEMENT)
    for o in overrides:
        if o.key == selection.candidate.concept:
            detail.update(override_id=o.id, override_semantic=o.semantic)
    if selection.status == RESTATED:
        flags.append(Flag.RESTATED)
        if selection.original is None:
            raise InterimFault(f"{line.id} {end}: a restatement without an original")
        detail.update(original_value=str(selection.original.value),
                      original_document=selection.original.accession, history=selection.history)
    return Fact(
        **base, status=Status.OFFICIAL, value=chosen.value, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=selection.candidate.concept, flags=tuple(flags), detail=detail)
