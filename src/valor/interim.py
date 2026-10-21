"""Interim (10-Q) figures after the last annual report, kept flagged ``interim``.

The 10-year series never reads them (``Store.facts`` leaves them out unless asked): they are
stored so that the latest-period analysis (``valor latest``, LTM: Plan 2) can be built without
fetching again. Nothing is derived here. A 10-Q for the third quarter tags the quarter (3
months) AND the nine months to date: both are stored as reported, each with its own start,
because year-to-date is what the company reports and a standalone quarter is only ever
subtracted later, and only on one basis.
"""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Iterable
from datetime import date
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.model import NOT_TAGGED, SPLIT_ADJUSTMENT_UNKNOWN, Fact, Flag, Source, Status
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels
from valor.sec.facts import RawFact
from valor.select import CONFLICT, RESTATED, Obs, select_value, split_gated
from valor.splits import CoverJump

INTERIM_FORMS = ("10-Q", "10-QT")
INTERIM_MIN_DAYS = 55  # a 13-week quarter is 91 days; shorter periods are not reported alone
INTERIM_MAX_DAYS = 300  # nine months is about 273 days; a full year is 350+


def is_interim_form(form: str) -> bool:
    return form.removesuffix("/A") in INTERIM_FORMS


def is_interim_duration(start: date | None, end: date) -> bool:
    return start is not None and INTERIM_MIN_DAYS <= (end - start).days <= INTERIM_MAX_DAYS


def months_of(start: date, end: date) -> int:
    return round((end - start).days / 30.44)


def interim_figures(
    company_id: str, raw: list[RawFact], chart: Chart, mapping: Mapping, *, currency: str,
    labels: YearLabels, unit_for: dict[str, str], overrides: Iterable[Override] = (),
    cover_jump: CoverJump | None = None, source: Source = Source.SEC_XBRL,
) -> list[Fact]:
    annual_filings = [f.filed for f in raw if f.form in ("10-K", "10-K405", "10-KT", "20-F", "40-F")]
    if not annual_filings or not labels.own:
        return []
    last_filed, last_end = max(annual_filings), max(labels.own)
    last_label = labels.own[last_end]
    reports = {f.accession: f for f in raw
               if is_interim_form(f.form) and f.filed > last_filed}
    if not reports:
        return []

    index: dict[tuple[str, date | None, date], list[RawFact]] = defaultdict(list)
    for f in raw:
        if f.accession not in reports:
            continue
        if f.start is None and f.end > last_end:  # a balance at an interim date
            index[(f.concept, None, f.end)].append(f)
        elif is_interim_duration(f.start, f.end):
            index[(f.concept, f.start, f.end)].append(f)
    periods = {(start, end) for _, start, end in index}

    active = [o for o in overrides if o.active and o.key_kind == "concept"]
    facts: list[Fact] = []
    for line in chart.lines:
        for start, end in sorted(periods, key=lambda p: (p[1], p[0] or date.min)):
            if (line.kind == "flow") != (start is not None):
                continue
            fact = _figure(company_id, source, line, start, end, currency, unit_for, index,
                           mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                           reports, labels, last_end, last_label, cover_jump)
            if fact:
                facts.append(fact)
    return facts


def _fiscal_year(end: date, labels: YearLabels, last_end: date, last_label: int) -> int:
    """The fiscal year an interim period belongs to: that of the annual end at or after it."""
    if end > last_end:
        return last_label + max(1, round((end - last_end).days / 365.25 + 0.49))
    later = [e for e in labels.annual_ends if e >= end]
    return labels.label(min(later))[0] if later else last_label


def _tagged_in(index: dict[tuple[str, date | None, date], list[RawFact]], start: date | None,
               end: date):
    """Is a gate concept tagged for the period in a given 10-Q? A balance (``MinorityInterest``)
    is an instant while the profit it qualifies is a duration, so both are looked up."""
    def tagged(gate: str, accession: str) -> bool:
        return any(f.accession == accession
                   for key in ((gate, start, end), (gate, None, end)) for f in index.get(key, []))
    return tagged


def _figure(
    company_id: str, source: Source, line: ChartLine, start: date | None, end: date,
    currency: str, unit_for: dict[str, str], index: dict[tuple[str, date | None, date], list[RawFact]],
    mapping: Mapping, overrides: list[Override], reports: dict[str, RawFact], labels: YearLabels,
    last_end: date, last_label: int, cover_jump: CoverJump | None,
) -> Fact | None:
    unit = unit_for[line.unit]
    overridden = {o.key for o in overrides}
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in overrides] + [
        c for c in mapping.for_line(line.id) if c.concept not in overridden]
    per_candidate = [
        (cand, [Obs(cand.concept, f.value * cand.sign, f.accession, f.filed, f.start,
                    f.form.endswith("/A"))
                for f in index.get((cand.concept, start, end), []) if f.unit == unit])
        for cand in candidates]
    usable, left_out = split_gated(per_candidate, _tagged_in(index, start, end))
    selection = select_value(usable)
    if selection is None and not left_out:  # an interim period the filings report for other lines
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
    if selection is None:  # reported, but only by a candidate its condition left out
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED, flags=(Flag.INTERIM,),
                    detail={**detail, "shadowed": left_out})
    if selection.shadowed or left_out:
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if selection.status == CONFLICT:
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    flags=(Flag.INTERIM,),
                    detail={**detail, **conflict_detail(selection, overrides)})
    assert selection.chosen is not None and selection.candidate is not None
    chosen = selection.chosen
    report = reports[chosen.accession]
    detail.update(form=report.form, filing_fp=report.fp, filed=chosen.filed.isoformat())
    if line.unit in ("shares", "per_share") and cover_jump:
        return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN,
                    flags=(Flag.INTERIM,), detail=detail)
    flags = [Flag.INTERIM]
    if selection.candidate.judgement:
        flags.append(Flag.JUDGEMENT)
    for o in overrides:
        if o.key == selection.candidate.concept:
            detail.update(override_id=o.id, override_semantic=o.semantic)
    if selection.status == RESTATED:
        flags.append(Flag.RESTATED)
        assert selection.original is not None
        detail.update(original_value=str(selection.original.value),
                      original_document=selection.original.accession, history=selection.history)
    return Fact(
        **base, status=Status.OFFICIAL, value=chosen.value, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=selection.candidate.concept, flags=tuple(flags), detail=detail)
