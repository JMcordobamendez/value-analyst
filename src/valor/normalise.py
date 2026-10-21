"""Raw XBRL facts -> chart-of-accounts figures with status, provenance and flags."""

from __future__ import annotations

import re
from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from typing import Any

from valor.chart import Candidate, Chart, ChartLine, Mapping
from valor.interim import interim_figures
from valor.model import (
    NO_FILING_FOR_YEAR,
    NO_MAPPING,
    NOT_TAGGED,
    SPLIT_ADJUSTMENT_UNKNOWN,
    Fact,
    Flag,
    Source,
    Status,
)
from valor.numbers import same_value
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels, build_year_labels, is_annual_duration, is_annual_form
from valor.sec.facts import TAXONOMIES, RawFact
from valor.select import CONFLICT, RESTATED, Obs, select_value, split_gated
from valor.splits import (
    COVER_CONCEPT,
    CoverJump,
    SplitEvent,
    basis_factor,
    cover_count_jump,
    detect_splits,
    explained_by_split,
    rebase,
    share_count_jumps,
)

_CURRENCY = re.compile(r"^[A-Z]{3}$")
_STANDARD_PREFIXES = tuple(f"{t}:" for t in TAXONOMIES)


class NormaliseError(Exception):
    """The raw facts cannot be normalised at all (e.g. no currency can be identified)."""


@dataclass(frozen=True)
class NormaliseResult:
    facts: list[Fact]
    currency: str
    labels: YearLabels
    dropped_other_currency: int  # facts in another currency, left out and reported
    splits: list[SplitEvent]  # stock splits found in the filings
    # What the cover-page share counts say about a split after the last annual report:
    # "ok", "jump" (per-share lines are left missing) or "not_available" (cannot be ruled out).
    cover_check: str = "not_available"
    cover_jump: CoverJump | None = None
    # Quarterly figures after the last annual report, flagged ``interim``; the 10-year series
    # (``facts``) never contains them.
    interim: tuple[Fact, ...] = ()
    # Fiscal-year labels that two of the issuer's own period ends share (the issuer mis-set ``fy``):
    # label -> those ends. The latest end stands in for the label; each of its figures says so in
    # ``detail.label_collision``, so a year is never dropped without a trace.
    label_collisions: dict[int, tuple[date, ...]] = field(default_factory=dict)


def _shift_year(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def reporting_currency(annual: Iterable[RawFact]) -> tuple[str, int]:
    counts = Counter(f.unit for f in annual
                     if _CURRENCY.match(f.unit) and f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if not counts:
        raise NormaliseError("no monetary facts: cannot identify the reporting currency")
    currency = counts.most_common(1)[0][0]
    return currency, sum(n for unit, n in counts.items() if unit != currency)


def _matches(f: RawFact, line: ChartLine, unit: str) -> bool:
    if f.unit != unit:
        return False
    if line.kind == "flow":
        return is_annual_duration(f.start, f.end)
    return f.start is None


def normalise(
    company_id: str,
    raw: list[RawFact],
    chart: Chart,
    mapping: Mapping,
    *,
    overrides: Iterable[Override] = (),
    years: int = 12,
    source: Source = Source.SEC_XBRL,
) -> NormaliseResult:
    annual = [f for f in raw if is_annual_form(f.form)]
    labels = build_year_labels(raw)
    currency, dropped = reporting_currency(annual)
    unit_for = {"currency": currency, "shares": "shares", "per_share": f"{currency}/shares"}

    index: dict[tuple[str, date], list[RawFact]] = defaultdict(list)
    for f in annual:
        if f.end in labels.annual_ends:
            index[(f.concept, f.end)].append(f)

    # fiscal-year label -> period end (own annual filing preferred, else the latest end)
    ends_by_label: dict[int, list[date]] = defaultdict(list)
    for end in labels.annual_ends:
        ends_by_label[labels.label(end)[0]].append(end)
    latest_label = max(ends_by_label)
    latest_end = max(ends_by_label[latest_label])
    window: dict[int, date] = {}
    collisions: dict[int, tuple[date, ...]] = {}
    for label in range(latest_label - years + 1, latest_label + 1):
        ends = ends_by_label.get(label)
        if ends:
            owned = [e for e in ends if e in labels.own]
            window[label] = max(owned or ends)
            if len(owned) > 1:
                collisions[label] = tuple(sorted(owned))
        else:
            window[label] = _shift_year(latest_end, label - latest_label)

    splits = _find_splits(index, chart, mapping, unit_for, sorted(labels.annual_ends))
    cover_check, cover_jump = _cover_check(raw)

    overrides_list = list(overrides)
    concept_overrides = [o for o in overrides_list if o.key_kind == "concept"]
    active = [o for o in concept_overrides if o.active]
    removed = [o for o in concept_overrides if not o.active]

    facts: list[Fact] = []
    for line in chart.lines:
        unit = unit_for[line.unit]
        for label, end in sorted(window.items()):
            fact = _figure(
                company_id, source, line, label, end, unit, currency, labels, index,
                mapping, [o for o in active if o.line_item == line.id and o.covers(end)],
                [o for o in removed if o.line_item == line.id and o.covers(end)], splits,
                cover_jump, cover_check,
            )
            if label in collisions:
                note = {"ends": [e.isoformat() for e in collisions[label]], "used": end.isoformat()}
                fact = replace(fact, detail={**fact.detail, "label_collision": note})
            facts.append(fact)
    interim = interim_figures(
        company_id, raw, chart, mapping, currency=currency, labels=labels, unit_for=unit_for,
        overrides=overrides_list, cover_jump=cover_jump, source=source)
    return NormaliseResult(facts, currency, labels, dropped, splits, cover_check, cover_jump,
                           tuple(interim), collisions)


def _cover_check(raw: list[RawFact]) -> tuple[str, CoverJump | None]:
    """Compare the latest cover-page share count with the one of the LAST annual report.

    Only that report's own cover is a baseline: if it has none (or several different ones, as with
    classes of shares), comparing with an older report's cover would blame the years in between.
    """
    annual = [f for f in raw if is_annual_form(f.form)]
    if not annual:
        return "not_available", None
    last = max(annual, key=lambda f: (f.filed, f.accession))
    covers = [Obs(f.concept, f.value, f.accession, f.filed, None, f.form.endswith("/A"))
              for f in raw if f.concept == COVER_CONCEPT and f.unit == "shares"]
    baseline = {o.value: o for o in covers if o.accession == last.accession}
    if len(baseline) != 1:
        return "not_available", None
    jump = cover_count_jump(next(iter(baseline.values())), covers)
    return ("jump", jump) if jump else ("ok", None)


def _find_splits(index: dict[tuple[str, date], list[RawFact]], chart: Chart, mapping: Mapping,
                 unit_for: dict[str, str], ends: list[date]) -> list[SplitEvent]:
    jumps = []
    for line in chart.lines:
        if line.unit != "shares":
            continue
        for end in ends:
            for cand in mapping.for_line(line.id):
                jumps.extend(share_count_jumps(
                    _observations(index, cand, end, line, unit_for[line.unit])))
    return detect_splits(jumps)


def _tagged_in(index: dict[tuple[str, date], list[RawFact]], end: date):
    """Is a gate concept tagged for the period in a given filing?"""
    def tagged(gate: str, accession: str) -> bool:
        return any(f.accession == accession and (f.start is None or is_annual_duration(f.start, f.end))
                   for f in index.get((gate, end), []))
    return tagged


def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
                  line: ChartLine, unit: str) -> list[Obs]:
    return [Obs(cand.concept, f.value * cand.sign, f.accession, f.filed, f.start,
                f.form.endswith("/A"))
            for f in index.get((cand.concept, end), []) if _matches(f, line, unit)]


def _figure(
    company_id: str, source: Source, line: ChartLine, label: int, end: date, unit: str,
    currency: str, labels: YearLabels, index: dict[tuple[str, date], list[RawFact]],
    mapping: Mapping, active: list[Override], removed: list[Override], splits: list[SplitEvent],
    cover_jump: CoverJump | None = None, cover_check: str = "ok",
) -> Fact:
    override_for = {o.key: o for o in active}
    # An override is the skill's explicit judgement for these periods: it outranks every mapped
    # candidate (including the same concept, which it replaces), so it always takes effect when
    # its concept is reported, and the values it outranks are listed in detail.shadowed.
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in active] + [
        c for c in mapping.for_line(line.id) if c.concept not in override_for]
    usable, left_out = split_gated(
        [(c, _observations(index, c, end, line, unit)) for c in candidates],
        _tagged_in(index, end))
    selection = select_value(usable)

    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id, fiscal_year=label,
        period_end=end.isoformat(), source=source,
    )
    own = end in labels.own
    if selection is None:
        for o in removed:  # the concept is reported but nothing maps it any more
            if _observations(index, Candidate(o.key), end, line, unit):
                return Fact(**base, status=Status.MISSING, reason=NO_MAPPING,
                            detail={"override_id": o.id, "removed": True, "concept": o.key})
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED if own else NO_FILING_FOR_YEAR,
                    detail={"shadowed": left_out} if left_out else {})
    if selection.status == CONFLICT:
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    detail=conflict_detail(selection, active))

    assert selection.chosen is not None and selection.candidate is not None
    chosen, cand = selection.chosen, selection.candidate
    flags: list[Flag] = []
    detail: dict[str, Any] = {}
    value = chosen.value
    per_unit = line.unit in ("shares", "per_share")
    if cand.judgement:
        flags.append(Flag.JUDGEMENT)
    if cand.concept in override_for:
        detail["override_id"] = override_for[cand.concept].id
        detail["override_semantic"] = override_for[cand.concept].semantic
    if cand.unless_tagged:  # a gated candidate was chosen: say which concepts were absent
        detail["none_tagged"] = list(cand.unless_tagged)
    if selection.shadowed or left_out:  # other reported values that are not this figure
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if per_unit and cover_jump:  # a split (or something as big) after the last annual report
        return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN,
                    detail={"cover_count_jump": cover_jump.as_detail(),
                            "as_printed": str(chosen.value), "document": chosen.accession})
    if per_unit and cover_check == "not_available":
        detail["split_check"] = "cover_count_not_available"  # a later split cannot be ruled out
    if per_unit and splits:
        factor, unknown = basis_factor(chosen.filed, splits)
        if unknown:  # between the filings that bracket a split: never guess the basis
            return Fact(**base, status=Status.MISSING, reason=SPLIT_ADJUSTMENT_UNKNOWN)
        if factor != 1:
            value = rebase(value, factor, shares=line.unit == "shares")
            detail["split_adjustment"] = {"factor": str(factor), "from_value": str(chosen.value),
                                          "latest_filing": chosen.accession}
    if selection.status == RESTATED:
        assert selection.original is not None
        detail.update(original_value=str(selection.original.value),
                      original_document=selection.original.accession,
                      restated_in=chosen.accession, history=selection.history)
        if same_value(selection.original.value, chosen.value):
            detail["reverted"] = True  # A, then B, then A again: restated twice, back to the start
        if per_unit and explained_by_split(
                selection.original.value, chosen.value, per_share=line.unit == "per_share",
                events=splits, original_filed=selection.original.filed,
                latest_filed=chosen.filed):
            detail["split_restated"] = True  # the later filing only re-based a split
        else:
            flags.append(Flag.RESTATED)
    if not own:
        detail["fiscal_year_derived"] = True
    return Fact(
        **base, status=Status.OFFICIAL, value=value,
        period_start=chosen.start.isoformat() if chosen.start else None, unit=unit,
        currency=None if line.unit == "shares" else currency, document=chosen.accession,
        concept=cand.concept, flags=tuple(flags), detail=detail,
    )


def extension_gaps(raw: list[RawFact], overrides: Iterable[Override] = ()) -> list[dict[str, Any]]:
    """Company-extension concepts nobody mapped: shown as gaps, never guessed into a line."""
    targeted = [o for o in overrides if o.active and o.key_kind == "concept"]
    gaps: dict[tuple[str, date, str], dict[str, Any]] = {}
    for f in raw:
        if f.concept.startswith(_STANDARD_PREFIXES) or not is_annual_form(f.form):
            continue
        if f.start is not None and not is_annual_duration(f.start, f.end):
            continue
        if any(o.key == f.concept and o.covers(f.end) for o in targeted):
            continue
        gaps[(f.concept, f.end, f.accession)] = {
            "concept": f.concept, "period_end": f.end.isoformat(),
            "period_start": f.start.isoformat() if f.start else None, "value": f.value,
            "unit": f.unit, "document": f.accession, "reason": NO_MAPPING}
    return sorted(gaps.values(), key=lambda g: (g["concept"], g["period_end"]))
