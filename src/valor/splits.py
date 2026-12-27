"""Stock splits, found in the filings themselves, and the per-share adjustment they imply.

A split shows up as the same period's share count jumping by a round ratio between two
consecutive filings (weighted shares 4,648,913 then 18,595,652). The two filing dates bracket
the split: a figure whose latest filing is on or before the earlier date is on the old basis,
one on or after the later date is on the new basis, and one in between cannot be placed (its
adjustment is unknown, never guessed).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from fractions import Fraction
from typing import Any

from valor.numbers import same_value
from valor.select import Obs

_BASE = [Fraction(x) for x in ("3/2", "2", "5/2", "3", "4", "5", "6", "7", "8", "10", "12", "15",
                               "20", "25", "30", "50", "100")]
SPLIT_RATIOS = sorted(_BASE + [1 / r for r in _BASE])
SHARE_TOLERANCE = Decimal("0.01")  # share counts are exact integers
PER_SHARE_TOLERANCE = Decimal("0.03")  # per-share figures carry two-decimal rounding

# Share count on the cover page of a filing (10-K or 10-Q): the only place a split that happened
# after the last annual report shows up in the data. A jump of this size between the last 10-K
# and the latest cover is never ordinary buy-back or issuance; whether it is a split or something
# else, the per-share history cannot be put on the current basis, so it is not offered as such.
COVER_CONCEPT = "dei:EntityCommonStockSharesOutstanding"
COVER_JUMP = Decimal("1.4")  # 3-for-2 (1.5) and anything bigger is caught; 5-for-4 is not


def _decimal(ratio: Fraction) -> Decimal:
    return Decimal(ratio.numerator) / Decimal(ratio.denominator)


@dataclass(frozen=True)
class SplitEvent:
    ratio: Fraction  # new shares per old share: 4 for a 4-for-1 split, 1/10 for 1-for-10 reverse
    after: date  # a filing known to be on the old basis
    before: date  # a filing known to be on the new basis
    # Several different ratios fit the same stretch of filings (a 3-for-1 that is also 1.5 then 2):
    # which one happened is not known, so everything up to ``before`` is unplaceable.
    ambiguous: bool = False


def nearest_ratio(value: Decimal, tolerance: Decimal = SHARE_TOLERANCE) -> Fraction | None:
    for candidate in SPLIT_RATIOS:
        if abs(value / _decimal(candidate) - 1) <= tolerance:
            return candidate
    return None


def share_count_jumps(observations: list[Obs]) -> list[tuple[Fraction, date, date]]:
    """(ratio, earlier filing, later filing) wherever consecutive filings jump by a split ratio.

    A filing date on which the filings disagree about the count is skipped: which of them is
    "the" count of that day would otherwise be decided by accession order.
    """
    by_day: dict[date, list[Decimal]] = {}
    for o in observations:
        by_day.setdefault(o.filed, []).append(o.value)
    days = sorted((d, v[0]) for d, v in by_day.items() if all(same_value(v[0], x) for x in v))
    jumps = []
    for (earlier, a), (later, b) in zip(days, days[1:], strict=False):
        if a == 0 or b == 0:
            continue
        ratio = nearest_ratio(b / a)
        if ratio is not None:
            jumps.append((ratio, earlier, later))
    return jumps


def detect_splits(jumps: list[tuple[Fraction, date, date]]) -> list[SplitEvent]:
    """Merge the jumps seen on many periods and lines into one event per split.

    Events of different ratios whose brackets overlap cannot both be right: the whole stretch they
    cover becomes one ambiguous event instead of being compounded or having one picked.
    """
    events: list[SplitEvent] = []
    for ratio in sorted({Fraction(j[0]) for j in jumps}):
        current: tuple[date, date] | None = None
        for _, a, b in sorted((j for j in jumps if j[0] == ratio), key=lambda j: (j[1], j[2])):
            if current is not None and max(current[0], a) < min(current[1], b):
                current = (max(current[0], a), min(current[1], b))
                continue
            if current is not None:
                events.append(SplitEvent(ratio, *current))
            current = (a, b)
        if current is not None:
            events.append(SplitEvent(ratio, *current))
    return _resolve_conflicts(events)


def _resolve_conflicts(events: list[SplitEvent]) -> list[SplitEvent]:
    groups: list[list[SplitEvent]] = []
    for event in sorted(events, key=lambda e: (e.after, e.before, e.ratio)):
        touching = [g for g in groups if any(
            e.ratio != event.ratio and event.after < e.before and e.after < event.before for e in g)]
        merged = [event]
        for g in touching:
            groups.remove(g)
            merged.extend(g)
        groups.append(merged)
    resolved = [g[0] if len(g) == 1 else SplitEvent(
        Fraction(1), min(e.after for e in g), max(e.before for e in g), ambiguous=True)
        for g in groups]
    return sorted(resolved, key=lambda e: (e.after, e.before, e.ratio))


def basis_factor(filed: date, events: list[SplitEvent]) -> tuple[Fraction, bool]:
    """(factor to bring a figure to the latest basis, adjustment_unknown)."""
    factor, unknown = Fraction(1), False
    for event in events:
        if event.ambiguous:
            unknown = unknown or filed < event.before
        elif filed <= event.after:
            factor *= event.ratio
        elif filed < event.before:
            unknown = True
    return factor, unknown


def rebase(value: Decimal, factor: Fraction, *, shares: bool) -> Decimal:
    """A share count is multiplied by the factor, a per-share figure divided by it (exactly)."""
    if shares:
        return value * factor.numerator / factor.denominator
    return value * factor.denominator / factor.numerator


def explained_by_split(original: Decimal, latest: Decimal, *, per_share: bool,
                       events: list[SplitEvent], original_filed: date,
                       latest_filed: date) -> bool:
    """True when a later filing differs from the earlier one by exactly the splits between them.

    Only splits whose bracket lies between the two filings count: an old split cannot explain a
    restatement made years later, and the combined ratio of all of them is what must match.
    """
    if original == 0 or latest == 0:
        return False
    between = [e for e in events if original_filed <= e.after and latest_filed >= e.before]
    if not between or any(e.ambiguous for e in between):
        return False
    combined = Fraction(1)
    for e in between:
        combined *= e.ratio
    ratio = original / latest if per_share else latest / original
    tolerance = PER_SHARE_TOLERANCE if per_share else SHARE_TOLERANCE
    return abs(ratio / _decimal(combined) - 1) <= tolerance


@dataclass(frozen=True)
class CoverJump:
    ratio: Decimal  # latest cover count / cover count of the last annual report
    baseline: Obs  # the last annual report's cover count
    latest: Obs  # the latest cover count, filed after the baseline

    def as_detail(self) -> dict[str, Any]:
        return {"ratio": str(self.ratio.quantize(Decimal("0.001"))),
                "last_annual_shares": str(self.baseline.value),
                "last_annual_filing": self.baseline.accession,
                "latest_shares": str(self.latest.value),
                "latest_filing": self.latest.accession, "latest_filed": self.latest.filed.isoformat()}


def is_jump(ratio: Decimal) -> bool:
    """Whether two counts of shares whose ratio is this are not the same shares give or take."""
    return ratio >= COVER_JUMP or ratio <= 1 / COVER_JUMP


def cover_count_jump(baseline: Obs, later: list[Obs]) -> CoverJump | None:
    """The latest cover count filed after the baseline, if it is a jump (up or down)."""
    newer = [o for o in later if o.filed > baseline.filed and o.value > 0]
    if baseline.value <= 0 or not newer:
        return None
    latest = max(newer, key=lambda o: (o.filed, o.accession))
    ratio = latest.value / baseline.value
    if is_jump(ratio):
        return CoverJump(ratio, baseline, latest)
    return None
