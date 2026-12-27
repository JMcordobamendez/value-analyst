"""Accounting identities run on every statement of every year.

The same identities are reused for PDF figures later. A year that fails keeps its values
(status ``official_inconsistent``) and the failing identity is listed; an identity with a
missing input is ``not_checked``, never assumed to pass.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import combinations, product
from typing import Any

from valor.chart import RENTS_NOTE, Chart, Mapping
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Status
from valor.numbers import unit_of
from valor.sec.facts import RawFact, is_standard_concept
from valor.select import LOWER_RANK

PASS, FAIL, NOT_CHECKED = "pass", "fail", "not_checked"
# A year no filing reports at all (every figure ``no_filing_for_year``) is not a gap per identity:
# it is recorded once, as a result of this pseudo identity with this outcome.
SKIPPED, SKIPPED_YEARS = "skipped", "skipped_years"
# Other reported values of a line are tested as parts only up to this many (2**12 subsets).
MAX_PARTS = 12
# 52/53-week years end a few days off the calendar: a period "starts the day after" the previous
# one ended within this margin. A longer gap (a change of fiscal year) cannot be paired.
CARRY_MARGIN = timedelta(days=7)


@dataclass(frozen=True)
class Identity:
    id: str
    statement: str  # the statement whose figures are marked when it fails
    description: str
    terms: tuple[tuple[int, str, int], ...]  # (sign, chart line, year offset); sums to zero
    # A filer with no minorities does not tag a total-equity line: tagged-nothing is not missing
    # data, so these two switches pick the variant of the identity that fits the filer.
    skip_if_untagged: tuple[str, ...] = ()  # not applicable when ALL these lines are untagged
    only_if_untagged: tuple[str, ...] = ()  # applicable only when ALL these lines are untagged
    # Lines that most filers do not have (temporary equity): untagged counts as zero, not as a
    # missing input.
    optional: tuple[str, ...] = ()
    # Optional lines whose absence is ASSUMED to be zero on weak evidence (no concept of that kind
    # was recognised): the identity may pass on that assumption but can never fail on it.
    assumed_zero: tuple[str, ...] = ()
    # Lines the filer may report in more parts than the model keeps (``additive_parts``: the
    # mezzanine, of which only the first part is modelled) or on another measure
    # (``alternative_parts``: revenue and cost, where a lower-ranked concept is a different
    # measure the other figures of the identity may be built on). If the identity fails but some
    # combination of their ``lower_rank`` values closes the gap, the sheet may well balance: it is
    # not_checked. Every other line takes no parts: another value reported for it cannot excuse
    # a failure.
    additive_parts: tuple[str, ...] = ()
    alternative_parts: tuple[str, ...] = ()
    # Carry-over identities (offset -1 terms) pair the previous period by DATE with this line's
    # start: the figure of the previous period ends the day before the anchor's period starts.
    anchor: str = ""
    # The variant for a filer that does not tag one of the lines (``fallback_for``): the same
    # identity on the figures it does tag, with its own description. Only a line tagged by nobody
    # triggers it; an unusable one (conflict, other currency) leaves the identity not checked.
    fallback_for: str = ""
    fallback_terms: tuple[tuple[int, str, int], ...] = ()
    fallback_description: str = ""
    # The statement may present a subtotal the chart has no line for (Diageo: Sales - excise duties =
    # net sales): the identity passes if its gap equals exactly one other numeric fact of the same
    # report, period and unit, and says which.
    bridgeable: bool = False


@dataclass(frozen=True)
class IdentityResult:
    identity: str
    fiscal_year: int
    outcome: str
    detail: str

    def as_dict(self) -> dict[str, Any]:
        return {"identity": self.identity, "fiscal_year": self.fiscal_year,
                "outcome": self.outcome, "detail": self.detail}


def identities(mapping: Mapping) -> list[Identity]:
    cash_flow = [(1, "cfo", 0), (1, "cfi", 0), (1, "cff", 0)]
    roll = [(1, "cash_cf", 0), (1, "cash_disposal_group", 0), (-1, "cash_cf", -1),
            (-1, "cash_disposal_group", -1), (-1, "net_change_cash", 0)]
    if mapping.options.get("net_change_cash_includes_fx"):
        cash_flow.append((1, "fx_effect", 0))
    else:  # the net change leaves the FX effect out: opening + net change + FX = closing
        roll.append((-1, "fx_effect", 0))
    return [
        Identity("bs_balance", "bs", "total assets = total liabilities and equity",
                 ((1, "total_assets", 0), (-1, "total_liabilities_and_equity", 0)),
                 optional=("temporary_equity",), additive_parts=("temporary_equity",),
                 fallback_for="total_liabilities_and_equity",
                 fallback_terms=((1, "total_assets", 0), (-1, "total_liabilities", 0),
                                 (-1, "temporary_equity", 0), (-1, "total_equity", 0)),
                 fallback_description="total assets = total liabilities + temporary equity + "
                                      "total equity (no total of liabilities and equity tagged)"),
        Identity("bs_liabilities_equity", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + total equity",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "total_equity", 0)),
                 skip_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",), additive_parts=("temporary_equity",)),
        Identity("bs_liabilities_equity_no_minorities", "bs",
                 "total liabilities and equity = total liabilities + temporary equity + "
                 "attributable equity (no minorities tagged)",
                 ((1, "total_liabilities_and_equity", 0), (-1, "total_liabilities", 0),
                  (-1, "temporary_equity", 0), (-1, "equity_attrib", 0)),
                 only_if_untagged=("total_equity", "minorities_bs"),
                 optional=("temporary_equity",), additive_parts=("temporary_equity",)),
        Identity("bs_equity_split", "bs", "total equity = attributable equity + minorities",
                 ((1, "total_equity", 0), (-1, "equity_attrib", 0), (-1, "minorities_bs", 0)),
                 skip_if_untagged=("minorities_bs",)),
        Identity("is_gross_profit", "is", "gross profit = revenue - cost of sales",
                 ((1, "gross_profit", 0), (-1, "revenue", 0), (1, "cost_of_sales", 0)),
                 alternative_parts=("revenue", "cost_of_sales"), bridgeable=True),
        Identity("cf_net_change", "cf", "net change in cash = CFO + CFI + CFF (+ FX effect)",
                 tuple([(1, "net_change_cash", 0)] + [(-s, line, o) for s, line, o in cash_flow]),
                 # a filer with no FX line has none: zero (it can pass on it, never fail), not unchecked
                 optional=("fx_effect",), assumed_zero=("fx_effect",)),
        Identity("cf_cash_roll", "cf", "closing cash = opening cash + net change in cash",
                 tuple(roll), anchor="net_change_cash", optional=("cash_disposal_group",)),
    ]


# The statuses of a figure an identity may be run on: official ones and the three of a PDF (a PDF figure
# that failed an identity never reaches the store, so ``official_inconsistent`` is still only the
# official ones' mark).
USABLE = (Status.OFFICIAL, Status.OFFICIAL_INCONSISTENT, Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL,
          Status.PDF_SINGLE)


PDF_FIGURE = (Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE)
PDF_IDENTITY_FAILED = "pdf_check_failed:identity"


def _usable(fact: Fact | None) -> bool:
    """A figure an identity may be run on. A net change a PDF printed before an exchange-rate effect that
    nobody read (``detail.not_converted``) is not on the form the identity asks for: it is left out and
    the identity is not checked, never failed for what the figure is not."""
    return (fact is not None and fact.value is not None and fact.status in USABLE
            and not (fact.detail or {}).get("not_converted"))


def _untagged(fact: Fact | None) -> bool:
    return fact is not None and fact.status == Status.MISSING and fact.reason == NOT_TAGGED


def _no_filing(fact: Fact) -> bool:
    return fact.status == Status.MISSING and fact.reason == NO_FILING_FOR_YEAR


def _other_values(fact: Fact) -> list[Decimal]:
    """The values of other concepts the filer reported for this line (``lower_rank``), one per
    concept and never zero: the candidates for another part of it, or another measure of it.
    A concept of an older filing, an override's rival or a gate trace is not one of them."""
    by_concept = {e["concept"]: Decimal(e["value"])
                  for e in (fact.detail or {}).get("shadowed", ()) if e.get("why") == LOWER_RANK}
    return [v for v in by_concept.values() if v != 0]


def _closed_by_other_values(
    identity: Identity, terms: list[tuple[int, str, Fact, Decimal]], total: Decimal,
    tolerance: Decimal,
) -> tuple[bool | None, list[str]]:
    """Would the identity hold if the figures it takes were not the ones the model kept?

    True when some combination of the other reported values of its part-taking lines closes the
    gap; False when none does; None when there are too many to try. A part adds to its term (one
    more piece, one more unit of rounding); another measure replaces it. Also returns the lines
    that reported other values."""
    choices: list[list[tuple[Decimal, Decimal]]] = []  # per line: (change in total, extra unit)
    count = 0
    with_others: list[str] = []
    for sign, line, fact, value in terms:
        additive, alternative = line in identity.additive_parts, line in identity.alternative_parts
        others = _other_values(fact) if additive or alternative else []
        count += len(others)
        if others:
            with_others.append(line)
        if additive:
            choices.append([(sign * sum(subset, Decimal(0)), sum((unit_of(v) for v in subset),
                                                                   Decimal(0)))
                            for n in range(len(others) + 1) for subset in combinations(others, n)]
                           if count <= MAX_PARTS else [])
        elif alternative:
            choices.append([(Decimal(0), Decimal(0))] + [
                (sign * (v - value), max(Decimal(0), unit_of(v) - unit_of(value)))
                for v in others])
    if count > MAX_PARTS:
        return None, with_others
    return any(abs(total + sum(c[0] for c in combo)) <= tolerance + sum(c[1] for c in combo)
               for combo in product(*choices)) if count else False, with_others


def _carried(
    line: str, label_year: int, anchor: Fact | None, by_key: dict[tuple[str, int], Fact],
    by_line: dict[str, list[Fact]],
) -> tuple[Fact | None, str | None]:
    """The figure of the previous period of a carry-over: the one that ends the day before the
    anchor's period starts, whatever its year label. ``(label figure, why)`` when the figures exist
    but none ends there (a change of fiscal year); ``(fact, None)`` otherwise, the fact being the
    figure of ``label_year`` when nothing pairs by date (it is reported as missing or unusable)."""
    label = by_key.get((line, label_year))
    if not _usable(anchor) or anchor is None:
        return label, None  # the anchor itself is reported as the missing input
    if anchor.period_start is None:
        return label, f"{anchor.line_item} has no period start to pair the previous period with"
    wanted = date.fromisoformat(anchor.period_start) - timedelta(days=1)
    near = [(abs(date.fromisoformat(f.period_end) - wanted), f) for f in by_line.get(line, [])
            if _usable(f) and abs(date.fromisoformat(f.period_end) - wanted) <= CARRY_MARGIN]
    if near:
        return min(near, key=lambda x: (x[0], x[1].period_end))[1], None
    if label is not None and _usable(label):
        return label, (f"{line} of the previous period ends {label.period_end}, "
                      f"not the day before {anchor.period_start}: fiscal-year change")
    return label, None


def _unmarked(fact: Fact) -> Fact:
    """The figure as it was before any identity check: a mark left by an earlier run is dropped,
    so a re-check of corrected inputs never keeps a stale ``official_inconsistent``."""
    if fact.status != Status.OFFICIAL_INCONSISTENT:
        return fact
    detail = {k: v for k, v in fact.detail.items() if k != "failed_identities"}
    return replace(fact, status=Status.OFFICIAL, detail=detail)


def _bridges(terms: list[tuple[int, str, Fact, Decimal]], total: Decimal, tolerance: Decimal,
             report_facts: Sequence[RawFact], mapped: frozenset[str]
             ) -> tuple[list[RawFact], list[tuple[RawFact, RawFact]]]:
    """The facts of the report that bridge the gap: ``(bridges, pairs)``.

    A bridge is a fact of the same document, period and unit as the figures of the identity, a
    company-extension concept (a standard element is a coincidence, not a presentation subtotal) that
    no line of the mapping reads and none of the figures is read from, with a value equal to the gap
    (``-total``) within the rounding; one per concept. One bridge alone is a coincidence: a pair
    ``(bridge, subtotal)`` is corroborated by a second fact of the same kind equal to the revenue less
    the bridge, the subtotal the statement prints between the lines (net sales)."""
    kept = [f for _, _, f, _ in terms]
    anchor = kept[0]
    taken = {f.concept for f in kept}
    revenue = next(v for _, line, _, v in terms if line == "revenue")
    candidates: dict[str, RawFact] = {}
    for r in report_facts:
        if (r.accession == anchor.document and r.unit == anchor.unit
                and (r.start.isoformat() if r.start else None) == anchor.period_start
                and r.end.isoformat() == anchor.period_end and r.concept not in taken
                and not is_standard_concept(r.concept) and r.concept not in mapped):
            candidates.setdefault(r.concept, r)
    bridges = [r for r in candidates.values() if abs(r.value + total) <= tolerance]
    # a subtotal and a bridge that are nil, or as large as the revenue, corroborate nothing: a bridge
    # of about 0 leaves "revenue" as its subtotal, one of about the revenue leaves 0
    pairs = [(x, sub) for x in bridges for sub in candidates.values()
             if sub is not x and abs(sub.value - (revenue - x.value)) <= tolerance
             and abs(x.value) > tolerance and abs(sub.value) > tolerance
             and abs(revenue - sub.value) > tolerance]
    return bridges, pairs


def check_integrity(
    facts: list[Fact], chart: Chart, mapping: Mapping, report_facts: Sequence[RawFact] = (),
    extra_mapped: Iterable[str] = (),
) -> tuple[list[Fact], list[IdentityResult]]:
    facts = [_unmarked(f) for f in facts]
    # the concepts some line reads: the mapping's candidates and the concepts of active overrides
    mapped = frozenset(extra_mapped) | frozenset(
        c.concept for line in chart.lines for c in mapping.for_line(line.id))
    by_key = {(f.line_item, f.fiscal_year): f for f in facts}
    by_line: dict[str, list[Fact]] = {}
    for f in facts:
        by_line.setdefault(f.line_item, []).append(f)
    years = sorted({f.fiscal_year for f in facts})
    skipped = [y for y in years
               if all(_no_filing(f) for f in facts if f.fiscal_year == y)]
    results: list[IdentityResult] = []
    failed: dict[tuple[str, int], list[str]] = {}  # (statement, year) -> identity ids

    for identity in identities(mapping):
        for year in years:
            if year in skipped:
                continue
            if identity.skip_if_untagged and all(
                    _untagged(by_key.get((line, year))) for line in identity.skip_if_untagged):
                continue
            if identity.only_if_untagged and not all(
                    _untagged(by_key.get((line, year))) for line in identity.only_if_untagged):
                continue
            anchor = by_key.get((identity.anchor, year))
            found: list[tuple[int, str, int, Fact | None]] = []
            why: str | None = None
            spec, description = identity.terms, identity.description
            if identity.fallback_for and _untagged(by_key.get((identity.fallback_for, year))):
                spec, description = identity.fallback_terms, identity.fallback_description
            for sign, line, off in spec:
                if off == 0:
                    found.append((sign, line, year, by_key.get((line, year))))
                else:
                    prior, why_not = _carried(line, year + off, anchor, by_key, by_line)
                    found.append((sign, line, year + off, prior))
                    why = why or why_not
            hidden = sorted({c for _, line, _, f in found if line in identity.optional
                             and f is not None and _untagged(f)
                             for c in f.detail.get("unmapped_fx_concepts", ())})
            if hidden:  # a part the filer tagged under a concept nobody maps: not a zero
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    "an exchange-rate effect is tagged but not mapped: " + ", ".join(hidden)))
                continue
            assumed = [line for _, line, _, f in found if line in identity.assumed_zero
                       and (f is None or _untagged(f))]
            found = [t for t in found if not (t[1] in identity.optional
                                              and (t[3] is None or _untagged(t[3])))]
            unusable = sorted({(line, label) for _, line, label, f in found if not _usable(f)})
            reasons: dict[tuple[str, int], str] = {}
            if unusable and spec is not identity.terms:
                # the variant cannot run: the missing total is the gap, and so is whatever made a
                # part unusable (another currency, a conflict); a part nobody tagged is not a cause
                reasons = {(line, label): str(f.reason or f.status) for _, line, label, f in found
                           if f is not None and not _usable(f) and not _untagged(f)}
                unusable = sorted({(identity.fallback_for, year), *reasons})
            if unusable:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED, "missing input: " + ", ".join(
                        f"{line} ({label}: {reasons[line, label]})" if (line, label) in reasons
                        else f"{line} ({label})" for line, label in unusable)))
                continue
            if why:
                results.append(IdentityResult(identity.id, year, NOT_CHECKED, why))
                continue
            if identity.id == "is_gross_profit" and any(
                    f.detail.get("candidate_note") == RENTS_NOTE for _, _, _, f in found):
                results.append(IdentityResult(identity.id, year, NOT_CHECKED, "the revenue is the rents"))
                continue
            terms = [(s, line, f, f.value) for s, line, _, f in found
                     if f is not None and f.value is not None]
            total = sum((Decimal(s) * v for s, _, _, v in terms), Decimal(0))
            tolerance = sum((unit_of(v) for _, _, _, v in terms), Decimal(0))
            if abs(total) <= tolerance:
                results.append(IdentityResult(
                    identity.id, year, PASS,
                    f"difference {total}" + (f" ({description})" if description != identity.description
                                              else "")))
                continue
            closed, with_others = _closed_by_other_values(identity, terms, total, tolerance)
            bridges, pairs = (_bridges(terms, total, tolerance, report_facts, mapped)
                              if identity.bridgeable else ([], []))
            if closed is None:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"too many parts to test ({', '.join(with_others)}): off by {total} "
                    f"(tolerance {tolerance})"))
            elif closed:
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"other values reported for {', '.join(with_others)} would close the gap "
                    f"and only one is modelled: off by {total} (tolerance {tolerance})"))
            elif len(bridges) == 1 and len(pairs) == 1:
                (bridge, subtotal), = pairs
                results.append(IdentityResult(
                    identity.id, year, PASS,
                    f"difference {total}, bridged by {bridge.concept} ({bridge.value}) and the "
                    f"printed subtotal {subtotal.concept} ({subtotal.value}): the statement "
                    "presents a subtotal between the lines"))
            elif assumed:  # never accuse the statement of what an assumed zero cannot support
                results.append(IdentityResult(
                    identity.id, year, NOT_CHECKED,
                    f"{', '.join(assumed)} is not tagged and was assumed zero; with it zero the "
                    f"identity is off by {total} (tolerance {tolerance}), which could be "
                    "an effect tagged under a name nobody maps"))
            else:
                results.append(IdentityResult(
                    identity.id, year, FAIL,
                    f"{description}: off by {total} (tolerance {tolerance})"))
                failed.setdefault((identity.statement, year), []).append(identity.id)

    results += [IdentityResult(SKIPPED_YEARS, y, SKIPPED, f"no filing reports {y}")
                for y in skipped]
    marked: list[Fact] = []
    for f in facts:
        ids = failed.get((chart.line(f.line_item).statement, f.fiscal_year))
        if ids and f.status == Status.OFFICIAL:
            marked.append(replace(f, status=Status.OFFICIAL_INCONSISTENT,
                                  detail={**f.detail, "failed_identities": list(ids)}))
        elif ids and f.status in PDF_FIGURE and f.value is not None:
            # a PDF figure of a statement that fails an identity is no longer vouched for: it goes to the
            # quarantine as the assembly does (unverified, no value, the failed check named)
            marked.append(replace(f, status=Status.UNVERIFIED, value=None, reason=PDF_IDENTITY_FAILED,
                                  detail={**(f.detail or {}), "check_failed": "identity",
                                          "failed_identities": list(ids),
                                          "value_before": format(f.value, "f")}))
        else:
            marked.append(f)
    return marked, results
