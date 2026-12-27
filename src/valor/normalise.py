"""Raw XBRL facts -> chart-of-accounts figures with status, provenance and flags."""

from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from typing import Any

from valor.chart import RENTS_NOTE, Candidate, Chart, ChartLine, Mapping
from valor.interim import (
    CURRENCY_UNIT,
    ambiguous_gap,
    balance_anchor_concepts,
    count_other_currency,
    instant_gate_concepts,
    interim_figures,
    signed,
)
from valor.model import (
    NO_FILING_FOR_YEAR,
    NO_MAPPING,
    NOT_TAGGED,
    NOTE_ONLY,
    OTHER_CURRENCY,
    PAID_AS_RECEIPT,
    RENTS_AND_SALES_APART,
    SPLIT_ADJUSTMENT_UNKNOWN,
    Fact,
    Flag,
    Source,
    Status,
)
from valor.numbers import same_value, unit_of
from valor.overrides import Override, conflict_detail
from valor.periods import YearLabels, build_year_labels, is_annual_duration, is_annual_form
from valor.sec.facts import RawFact, is_standard_concept
from valor.select import CONFLICT, LOWER_RANK, RESTATED, Obs, select_value, split_gated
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
    # Currencies with exactly as many monetary facts as the one chosen (the alphabetically first is
    # used): empty when the reporting currency was not a tie.
    currency_tie: tuple[str, ...] = ()


def _shift_year(d: date, years: int) -> date:
    try:
        return d.replace(year=d.year + years)
    except ValueError:  # 29 February
        return d.replace(year=d.year + years, day=28)


def _currency_counts(annual: Iterable[RawFact]) -> Counter[str]:
    counts = Counter(f.unit for f in annual
                     if CURRENCY_UNIT.match(f.unit) and f.concept.startswith(("us-gaap:", "ifrs-full:")))
    if not counts:
        raise NormaliseError("no monetary facts: cannot identify the reporting currency")
    return counts


def reporting_currency(annual: Iterable[RawFact]) -> tuple[str, int]:
    """The currency with most facts (a tie goes to the alphabetically first: see
    ``currency_tie``) and how many facts are in any other."""
    counts = _currency_counts(annual)
    currency = min(counts, key=lambda unit: (-counts[unit], unit))
    return currency, sum(n for unit, n in counts.items() if unit != currency)


def currency_tie(annual: Iterable[RawFact]) -> tuple[str, ...]:
    counts = _currency_counts(annual)
    top = max(counts.values())
    tied = tuple(sorted(unit for unit, n in counts.items() if n == top))
    return tied if len(tied) > 1 else ()


def _matches(f: RawFact, line: ChartLine, unit: str) -> bool:
    if f.unit != unit:
        return False
    if line.kind == "flow":
        return is_annual_duration(f.start, f.end)
    return f.start is None


def _shadowed_on_basis(shadowed: list[dict[str, Any]], usable, splits, shares: bool) -> list[dict[str, Any]]:
    """The other reported values of a per-share or share line, each with ``on_basis``: its printed value
    on the basis of the figure shown, by the split factor of its own filing (``None`` when that filing
    sits in a split's bracket: the basis is unknown, never guessed). ``value`` stays as printed."""
    filed_of = {o.accession: o.filed for _, obs in usable for o in obs}
    out = []
    for entry in shadowed:
        filed = filed_of.get(entry.get("document"))
        if filed is None or entry.get("value") is None:
            out.append(entry)
            continue
        factor, unknown = basis_factor(filed, splits)
        printed = Decimal(entry["value"])
        on_basis = None if unknown else printed if factor == 1 else rebase(printed, factor, shares=shares)
        out.append({**entry, "on_basis": None if on_basis is None else str(on_basis)})
    return out


def normalise(
    company_id: str,
    raw: list[RawFact],
    chart: Chart,
    mapping: Mapping,
    *,
    overrides: Iterable[Override] = (),
    years: int = 12,
    source: Source = Source.SEC_XBRL,
    note_only: frozenset[str] = frozenset(),
) -> NormaliseResult:
    """``note_only``: the lines a report gives only in its notes (ESEF: block-tagged text); an own year
    that does not tag one of them is missing with the reason ``note_only``, not ``not_tagged``."""
    annual = [f for f in raw if is_annual_form(f.form)]
    labels = build_year_labels(raw)
    currency, dropped = reporting_currency(annual)
    tie = currency_tie(annual)
    dropped += count_other_currency(raw, labels, currency)
    unit_for = {"currency": currency, "shares": "shares", "per_share": f"{currency}/shares"}

    index: dict[tuple[str, date], list[RawFact]] = defaultdict(list)
    for f in annual:
        if f.end in labels.annual_ends:
            index[(f.concept, f.end)].append(f)

    # fiscal-year label -> period end (own annual filing preferred, else the latest end)
    ends_by_label: dict[int, list[date]] = defaultdict(list)
    for end in sorted(labels.annual_ends):
        ends_by_label[labels.label(end)[0]].append(end)
    if not ends_by_label:
        raise NormaliseError("no annual-duration flow in any annual report: no fiscal year to anchor")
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
    # A year no filing reports is placed by shifting the latest end. Where the filer's labels drift
    # against the calendar that date can be the end of ANOTHER year (or of another missing one): it
    # moves back until it is nobody's, so the year stays missing and its row has a key of its own.
    taken = set(labels.annual_ends) | set(window.values())
    for label in range(latest_label, latest_label - years, -1):
        if label not in window:
            end = _shift_year(latest_end, label - latest_label)
            while end in taken:
                end = _shift_year(end, -1)
            window[label] = end
            taken.add(end)

    instant_gates = instant_gate_concepts(chart, mapping)
    anchors = balance_anchor_concepts(mapping)
    balance_ends = frozenset(end for (concept, end), fs in index.items()
                             if concept in anchors and any(f.start is None for f in fs))
    splits = _find_splits(index, chart, mapping, unit_for, sorted(labels.annual_ends))
    cover_check, cover_jump = _cover_check(raw)

    fx_unmapped = _unmapped_fx_effects(annual, labels, mapping)
    newest = _newest_presentations(annual, chart, mapping, unit_for)
    filed_of = {f.accession: f.filed for f in annual}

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
                frozenset(o.key for o in active if o.covers(end)),
                cover_jump, cover_check, instant_gates, balance_ends, note_only,
            )
            if line.id == "fx_effect" and fact.status == Status.MISSING and fx_unmapped.get(end):
                fact = replace(fact, detail={**fact.detail,
                                             "unmapped_fx_concepts": fx_unmapped[end]})
            fact = _flag_withdrawn(fact, line, end, unit, index, mapping, newest, filed_of)
            if label in collisions:
                note = {"ends": [e.isoformat() for e in collisions[label]], "used": end.isoformat()}
                fact = replace(fact, detail={**fact.detail, "label_collision": note})
            elif fact.reason == NO_FILING_FOR_YEAR and (label + 1) in collisions:
                # the year whose end was displaced by a label collision: not simply "no filing"
                note = {"ends": [e.isoformat() for e in collisions[label + 1]],
                        "displaced_by": label + 1}
                fact = replace(fact, detail={**fact.detail, "label_collision": note})
            facts.append(fact)
    facts = _close_untied_parts(facts, mapping)
    interim = interim_figures(
        company_id, raw, chart, mapping, currency=currency, labels=labels, unit_for=unit_for,
        overrides=overrides_list, cover_jump=cover_jump, cover_check=cover_check, source=source)
    return NormaliseResult(facts, currency, labels, dropped, splits, cover_check, cover_jump,
                           tuple(interim), collisions, tie)


def _unmapped_fx_effects(annual: list[RawFact], labels: YearLabels,
                         mapping: Mapping) -> dict[date, list[str]]:
    """period end -> exchange-rate-effect concepts an annual filing tags that no line maps: any
    us-gaap ``EffectOfExchangeRate...``, or an extension whose name has ``ExchangeRate`` and
    ``Cash``. A filer that tags none has no such effect (zero); one that tags such a concept under
    a name nobody maps has an effect the net-change identity cannot see."""
    mapped = {c.concept for c in mapping.for_line("fx_effect")}
    found: dict[date, set[str]] = defaultdict(set)
    for f in annual:
        if f.end not in labels.annual_ends or f.concept in mapped or f.start is None:
            continue
        if not is_annual_duration(f.start, f.end):
            continue
        prefix, _, local = f.concept.partition(":")
        if (prefix in ("us-gaap", "ifrs-full") and local.startswith("EffectOfExchangeRate")) or (
                not is_standard_concept(f.concept) and "ExchangeRate" in local and "Cash" in local):
            found[f.end].add(f.concept)
    return {end: sorted(names) for end, names in found.items()}


# The line whose presence in a filing means "this filing presents that statement for the period".
# Any other line is not enough: a 10-K also repeats opening balances (the cash a cash-flow
# statement starts from, the equity an equity statement starts from) for years it does not present.
# Lines a filer may report in several additive parts of which the model keeps one (see integrity).
PARTS_LINES = frozenset({"temporary_equity"})
ANCHOR_LINES = {"bs": "total_assets", "is": "net_profit", "cf": "cfo"}


# How many of its most recent dates a filing presents for a statement: the balance sheet shows two
# balance dates, the income statement and the cash flow three years. The anchor tagged for an older
# date (assets by segment in a note, say) presents nothing.
PRESENTED_DATES = {"bs": 2, "is": 3, "cf": 3}


def _newest_presentations(
    annual: Iterable[RawFact], chart: Chart, mapping: Mapping, unit_for: dict[str, str],
) -> dict[tuple[str, date], tuple[date, str]]:
    """(statement, period end) -> (filed, accession) of the newest annual filing (10-K or 10-K/A)
    that PRESENTS that statement for that period: it reports the statement's ANCHOR
    (``ANCHOR_LINES``, found through the chart's own candidate concepts) for it, and the period is
    among the most recent ones that filing reports the anchor for (``PRESENTED_DATES``). Where no
    filing does there is no entry: the engine cannot tell, and says nothing.

    Annual figures only: the interim figures are out of scope of rule N (a 10-Q is not a
    presentation of a fiscal year, and they are never part of the 10-year series).
    """
    annual = list(annual)
    newest: dict[tuple[str, date], tuple[date, str]] = {}
    for statement, anchor in ANCHOR_LINES.items():
        line = chart.line(anchor)
        concepts = {c.concept for c in mapping.for_line(anchor)}
        ends: dict[tuple[date, str], set[date]] = defaultdict(set)  # (filed, accession) -> dates
        for f in annual:
            if f.concept in concepts and _matches(f, line, unit_for[line.unit]):
                ends[(f.filed, f.accession)].add(f.end)
        for filing, dates in ends.items():
            for end in sorted(dates, reverse=True)[:PRESENTED_DATES[statement]]:
                key = (statement, end)
                newest[key] = max(newest.get(key, filing), filing)
    return newest


def _flag_withdrawn(
    fact: Fact, line: ChartLine, end: date, unit: str,
    index: dict[tuple[str, date], list[RawFact]], mapping: Mapping,
    newest: dict[tuple[str, date], tuple[date, str]], filed_of: dict[str, date],
) -> Fact:
    """Rule N. An official figure from an older filing, when the newest annual filing that presents
    the same statement for the same period no longer reports ANY concept of the line, keeps its
    value and status but says so (``not_in_latest_presentation``, mark N): the line may now sit
    inside another line of that presentation, so a column that adds it to the rest can count it
    twice. Never dropped, summed or re-allocated."""
    if fact.status != Status.OFFICIAL or fact.document is None:
        return fact
    latest = newest.get((line.statement, end))
    own = (filed_of[fact.document], fact.document) if fact.document in filed_of else None
    if latest is None or own is None or own >= latest:
        return fact  # it IS (or is as new as) the newest presentation of its year
    # Every candidate of the line, not only the figure's own concept. An override's concept needs no
    # entry: a newer filing that reports it would itself have been the figure's source.
    concepts = {c.concept for c in mapping.for_line(line.id)}
    if any(f.accession == latest[1] and _matches(f, line, unit)
           for concept in concepts for f in index.get((concept, end), [])):
        return fact
    return replace(
        fact, flags=(*fact.flags, Flag.NOT_IN_LATEST_PRESENTATION),
        detail={**fact.detail, "latest_presentation": latest[1], "filed": latest[0].isoformat()})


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
    # Several different counts on one later cover (two classes): the larger decides, whatever the
    # order the facts arrive in.
    covers.sort(key=lambda o: (o.filed, o.accession, -o.value))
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


def _tagged_in(index: dict[tuple[str, date], list[RawFact]], end: date,
               instant_gates: frozenset[str]):
    """Is a gate concept tagged for the period?

    A duration gate (the minorities' share of profit) is judged against the newest filing that
    reports the period. A balance gate (``MinorityInterest``) against the newest filing that
    reports that balance at the period end: a 10-K omits the old balance sheets its income
    statements still cover, so the newest filing of the period would read "untagged" for them.
    """
    def tagged(gate: str, accession: str, *, nonzero: bool = False) -> bool:
        if gate in instant_gates:
            return any(f.start is None for f in index.get((gate, end), []))
        return any(f.accession == accession and (f.start is None or is_annual_duration(f.start, f.end))
                   and (f.value != 0 or not nonzero) for f in index.get((gate, end), []))
    return tagged


CASH_FLOWS = ("cfo", "cfi", "cff")
UNTIED = "net_change_does_not_tie"


def _close_untied_parts(facts: list[Fact], mapping: Mapping) -> list[Fact]:
    """A cash-flow total filled from a ``part`` candidate (the continuing operations) is not used when the
    three flows, plus the exchange-rate effect the net change holds, do not tie with the net change in
    cash of the year: what is left over is what the part left out. A year that cannot be checked (a figure
    missing or disputed, an exchange-rate effect tagged under a name nobody maps) keeps its figures, marked J.
    A figure an override sets is never dropped.
    """
    parts = {line: {c.concept for c in mapping.for_line(line) if c.part} for line in CASH_FLOWS}
    by_key = {(f.line_item, f.fiscal_year): f for f in facts}
    closed: dict[tuple[str, int], Fact] = {}
    for year in sorted({f.fiscal_year for f in facts}):
        flows = [by_key.get((line, year)) for line in CASH_FLOWS]
        taken = [f for f in flows
                 if f is not None and f.value is not None and f.concept in parts[f.line_item]
                 and "override_id" not in f.detail]  # an override always sets its figure
        net = by_key.get(("net_change_cash", year))
        if not taken or net is None or net.value is None or any(f is None or f.value is None for f in flows):
            continue
        terms = [f.value for f in flows if f is not None and f.value is not None]
        if mapping.options.get("net_change_cash_includes_fx"):
            fx = by_key.get(("fx_effect", year))
            if fx is not None and fx.value is not None:
                terms.append(fx.value)
            elif fx is not None and (fx.reason != NOT_TAGGED or fx.detail.get("unmapped_fx_concepts")):
                continue
        if abs(sum(terms, Decimal(0)) - net.value) <= sum((unit_of(v) for v in [*terms, net.value]),
                                                          Decimal(0)):
            continue
        for f in taken:
            entry = {"concept": f.concept, "value": str(f.value), "document": f.document, "why": UNTIED}
            closed[f.line_item, year] = Fact(
                company_id=f.company_id, line_item=f.line_item, fiscal_year=year, period_end=f.period_end,
                source=f.source, status=Status.MISSING, reason=NOT_TAGGED,
                detail={"shadowed": [entry, *f.detail.get("shadowed", [])]})
    return [closed.get((f.line_item, f.fiscal_year), f) for f in facts]


def _other_units(index: dict[tuple[str, date], list[RawFact]], candidates: list[Candidate],
                 end: date, line: ChartLine, unit: str) -> list[str]:
    """The other currencies (or per-share units) a candidate of a money line is tagged in for the
    period, with the right kind of period: what makes an untagged-looking line a currency change."""
    if line.unit == "shares":
        return []
    found = {f.unit for c in candidates for f in index.get((c.concept, end), [])
             if f.unit != unit and _matches(f, line, f.unit)
             and (CURRENCY_UNIT.match(f.unit) or f.unit.endswith("/shares"))}
    return sorted(found)


def _observations(index: dict[tuple[str, date], list[RawFact]], cand: Candidate, end: date,
                  line: ChartLine, unit: str) -> list[Obs]:
    return [Obs(cand.concept, signed(f.value, cand.sign), f.accession, f.filed, f.start,
                f.form.endswith("/A"))
            for f in index.get((cand.concept, end), []) if _matches(f, line, unit)]


def _rents_apart(per_candidate: list[tuple[Candidate, list[Obs]]],
                 index: dict[tuple[str, date], list[RawFact]], end: date, line: ChartLine, unit: str,
                 ) -> tuple[list[tuple[Candidate, list[Obs]]], list[dict[str, str]]]:
    """Takes the rents out where ANY report of the period tags other sales, not the newest one alone: a later
    report whose comparative repeats only the rents has not undone them. Returns the candidates and the trace
    of the rents left out; no trace where the rents are 0 or not tagged."""
    out, left_out = [], []
    for cand, obs in per_candidate:
        if cand.note == RENTS_NOTE:
            other = next((g for g in cand.unless_tagged for o in _observations(
                index, Candidate(g), end, line, unit) if o.value != 0), None)
            if other is not None:
                if latest := max(obs, key=lambda o: (o.filed, o.accession), default=None):
                    if latest.value != 0:
                        left_out.append({"concept": latest.concept, "value": str(latest.value),
                                         "document": latest.accession, "why": f"gate:{other}"})
                obs = []
        out.append((cand, obs))
    return out, left_out


# The lines no sum reads, there so that the report can say what is left out: a concept an override moves to
# another line leaves them (an override only replaces the concept on its own line), or it would be told twice.
MEMO_LINES = frozenset({"other_current_financial_assets"})


# The payment an ESEF filer is known to tag with the wrong sign: it is never read as money received.
PAID_INTEREST = "interest_paid"


def _without_sign_flips(
    per_candidate: list[tuple[Candidate, list[Obs]]],
) -> tuple[list[tuple[Candidate, list[Obs]]], list[dict[str, str]]]:
    """The observations less each receipt whose exact negation another report, older or newer, gives as an
    outflow of the same concept: the outflow stands, and nothing was restated. Returns them and their trace.
    """
    out: list[tuple[Candidate, list[Obs]]] = []
    left_out: list[dict[str, str]] = []
    for cand, obs in per_candidate:
        outflows = [o for o in obs if o.value < 0]
        kept: list[Obs] = []
        for o in obs:
            if any(o.value == -paid.value and o.accession != paid.accession for paid in outflows):
                left_out.append({"concept": o.concept, "value": str(o.value), "document": o.accession,
                                 "why": PAID_AS_RECEIPT})
            else:
                kept.append(o)
        out.append((cand, kept))
    return out, left_out


def _figure(
    company_id: str, source: Source, line: ChartLine, label: int, end: date, unit: str,
    currency: str, labels: YearLabels, index: dict[tuple[str, date], list[RawFact]],
    mapping: Mapping, active: list[Override], removed: list[Override], splits: list[SplitEvent],
    claimed: frozenset[str] = frozenset(), cover_jump: CoverJump | None = None,
    cover_check: str = "ok",
    instant_gates: frozenset[str] = frozenset(), balance_ends: frozenset[date] = frozenset(),
    note_only: frozenset[str] = frozenset(),
) -> Fact:
    override_for = {o.key: o for o in active}
    # An override is the skill's explicit judgement for these periods: it outranks every mapped
    # candidate (including the same concept, which it replaces), so it always takes effect when
    # its concept is reported, and the values it outranks are listed in detail.shadowed.
    candidates = [Candidate(o.key, o.sign, judgement=True, rank=-1) for o in active] + [
        c for c in mapping.for_line(line.id) if c.concept not in override_for]
    if line.id in MEMO_LINES:
        candidates = [c for c in candidates if c.concept not in claimed - override_for.keys()]
    observed = [(c, _observations(index, c, end, line, unit)) for c in candidates]
    # the sign of a payment is proven only where ESEF filers are concerned: an SEC figure reads as it did
    payment = source == Source.ESEF_XBRL and line.id == PAID_INTEREST
    flipped: list[dict[str, str]] = []
    if payment:
        observed, flipped = _without_sign_flips(observed)
    observed, apart = _rents_apart(observed, index, end, line, unit)
    usable, left_out = split_gated(observed, _tagged_in(index, end, instant_gates))
    left_out += [*flipped, *apart]
    selection = select_value(usable)

    base: dict[str, Any] = dict(
        company_id=company_id, line_item=line.id, fiscal_year=label,
        period_end=end.isoformat(), source=source,
    )
    own = end in labels.own
    if selection is None:
        if apart:  # rents and other sales tagged apart: their sum is in no tag
            return Fact(**base, status=Status.MISSING, reason=RENTS_AND_SALES_APART,
                        detail={"shadowed": left_out})
        for o in removed:  # the concept is reported but nothing maps it any more
            if _observations(index, Candidate(o.key), end, line, unit):
                return Fact(**base, status=Status.MISSING, reason=NO_MAPPING,
                            detail={"override_id": o.id, "removed": True, "concept": o.key})
        gap = ambiguous_gap(mapping, line.id, claimed, lambda concept: bool(
            _observations(index, Candidate(concept), end, line, unit))) if own else None
        if gap is not None:
            return Fact(**base, status=Status.MISSING, reason=gap[0], detail=gap[1])
        others = _other_units(index, candidates, end, line, unit) if own else []
        if others:  # tagged, in another currency: a change of presentation currency, never a zero
            return Fact(**base, status=Status.MISSING,
                        reason=f"{OTHER_CURRENCY}:{','.join(others)}",
                        detail={"reporting_currency": currency})
        if own and line.id in note_only:
            return Fact(**base, status=Status.MISSING, reason=NOTE_ONLY,
                        detail={"shadowed": left_out} if left_out else {})
        return Fact(**base, status=Status.MISSING, reason=NOT_TAGGED if own else NO_FILING_FOR_YEAR,
                    detail={"shadowed": left_out} if left_out else {})
    if selection.status == CONFLICT:
        detail = conflict_detail(selection, active)
        if left_out:
            detail["shadowed"] = left_out
        return Fact(**base, status=Status.CONFLICT, reason=selection.reason or "conflict",
                    detail=detail)

    if selection.chosen is None or selection.candidate is None:
        raise NormaliseError(f"{line.id} {end}: a selection without a chosen value")
    chosen, cand = selection.chosen, selection.candidate
    if payment and chosen.value > 0:  # which sign is the true one nobody has proved: it is not flipped
        receipt = {"concept": cand.concept, "value": str(chosen.value), "document": chosen.accession,
                   "why": PAID_AS_RECEIPT}
        return Fact(**base, status=Status.MISSING, reason=PAID_AS_RECEIPT,
                    detail={"shadowed": [receipt, *selection.shadowed, *left_out]})
    flags: list[Flag] = []
    detail: dict[str, Any] = {}
    value = chosen.value
    per_unit = line.unit in ("shares", "per_share")
    if cand.judgement:
        flags.append(Flag.JUDGEMENT)
    if cand.note:
        detail["candidate_note"] = cand.note
    if cand.concept in override_for:
        detail["override_id"] = override_for[cand.concept].id
        detail["override_semantic"] = override_for[cand.concept].semantic
    if cand.unless_tagged:  # a gated candidate was chosen: say which concepts were absent
        # a balance gate is only "absent" if the year has a balance sheet to look in
        unchecked = [g for g in cand.unless_tagged if g in instant_gates and end not in balance_ends]
        detail["none_tagged"] = [g for g in cand.unless_tagged if g not in unchecked]
        if unchecked:
            detail["gate_unchecked"] = unchecked
    if selection.shadowed or left_out:  # other reported values that are not this figure
        detail["shadowed"] = [*selection.shadowed, *left_out]
    if line.id in PARTS_LINES and Flag.JUDGEMENT not in flags and any(
            e.get("why") == LOWER_RANK and Decimal(e["value"]) != 0 for e in selection.shadowed):
        flags.append(Flag.JUDGEMENT)  # built from part of the parts the filer reported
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
    if per_unit and splits and detail.get("shadowed"):
        detail["shadowed"] = _shadowed_on_basis(detail["shadowed"], usable, splits, line.unit == "shares")
    if value != chosen.value:
        detail["as_printed"] = str(chosen.value)
    if selection.status == RESTATED:
        if selection.original is None:
            raise NormaliseError(f"{line.id} {end}: a restatement without an original")
        filed_of = {o.accession: o.filed for _, obs in usable for o in obs}

        def on_basis(printed: Decimal, filed: date) -> Decimal | None:
            """A printed per-share/share figure on the basis of ``value``; None when its filing
            sits in a split's bracket (the basis is unknown, never guessed)."""
            if not (per_unit and splits):
                return printed
            factor, unknown = basis_factor(filed, splits)
            if unknown:
                return None
            return printed if factor == 1 else rebase(printed, factor, shares=line.unit == "shares")

        original = on_basis(selection.original.value, selection.original.filed)
        history = []
        for h in selection.history:
            rebased = on_basis(Decimal(h["value"]), filed_of.get(h["document"], chosen.filed))
            entry = {**h, "value": None if rebased is None else str(rebased)}
            if rebased is None:
                entry.update(as_printed=h["value"], basis_unknown=True)
            elif rebased != Decimal(h["value"]):
                entry["as_printed"] = h["value"]
            history.append(entry)
        detail.update(original_value=None if original is None else str(original),
                      original_document=selection.original.accession,
                      restated_in=chosen.accession, history=history)
        if original is None:
            detail.update(original_as_printed=str(selection.original.value),
                          original_basis_unknown=True)
        elif original != selection.original.value:
            detail["original_as_printed"] = str(selection.original.value)
        if same_value(selection.original.value, chosen.value):  # as printed: a split is no return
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
        if is_standard_concept(f.concept) or not is_annual_form(f.form):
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
