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
from typing import Any

from valor.select import Obs

_BASE = [Decimal(x) for x in ("1.5", "2", "2.5", "3", "4", "5", "6", "7", "8", "10", "20")]
SPLIT_RATIOS = sorted(_BASE + [1 / r for r in _BASE])
SHARE_TOLERANCE = Decimal("0.01")  # share counts are exact integers
PER_SHARE_TOLERANCE = Decimal("0.03")  # per-share figures carry two-decimal rounding

# Share count on the cover page of a filing (10-K or 10-Q): the only place a split that happened
# after the last annual report shows up in the data. A jump of this size between the last 10-K
# and the latest cover is never ordinary buy-back or issuance; whether it is a split or something
# else, the per-share history cannot be put on the current basis, so it is not offered as such.
COVER_CONCEPT = "dei:EntityCommonStockSharesOutstanding"
COVER_JUMP = Decimal("1.4")  # 3-for-2 (1.5) and anything bigger is caught; 5-for-4 is not


@dataclass(frozen=True)
class SplitEvent:
    ratio: Decimal  # new shares per old share: 4 for a 4-for-1 split, 0.1 for 1-for-10 reverse
    after: date  # a filing known to be on the old basis
    before: date  # a filing known to be on the new basis


def nearest_ratio(value: Decimal, tolerance: Decimal = SHARE_TOLERANCE) -> Decimal | None:
    for candidate in SPLIT_RATIOS:
        if abs(value / candidate - 1) <= tolerance:
            return candidate
    return None


def share_count_jumps(observations: list[Obs]) -> list[tuple[Decimal, date, date]]:
    """(ratio, earlier filing, later filing) wherever consecutive filings jump by a split ratio."""
    ordered = sorted(observations, key=lambda o: (o.filed, o.accession))
    jumps = []
    for a, b in zip(ordered, ordered[1:], strict=False):
        if a.filed == b.filed or a.value == 0 or b.value == 0:
            continue
        ratio = nearest_ratio(b.value / a.value)
        if ratio is not None:
            jumps.append((ratio, a.filed, b.filed))
    return jumps


def detect_splits(jumps: list[tuple[Decimal, date, date]]) -> list[SplitEvent]:
    """Merge the jumps seen on many periods and lines into one event per split."""
    events: list[SplitEvent] = []
    for ratio in sorted({j[0] for j in jumps}):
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
    return sorted(events, key=lambda e: e.after)


def basis_factor(filed: date, events: list[SplitEvent]) -> tuple[Decimal, bool]:
    """(factor to bring a figure to the latest basis, adjustment_unknown)."""
    factor, unknown = Decimal(1), False
    for event in events:
        if filed <= event.after:
            factor *= event.ratio
        elif filed < event.before:
            unknown = True
    return factor, unknown


def explained_by_split(original: Decimal, latest: Decimal, *, per_share: bool,
                       events: list[SplitEvent]) -> bool:
    """True when a later filing differs from the earlier one by exactly a known split."""
    if original == 0 or latest == 0:
        return False
    ratio = original / latest if per_share else latest / original
    tolerance = PER_SHARE_TOLERANCE if per_share else SHARE_TOLERANCE
    return any(abs(ratio / e.ratio - 1) <= tolerance for e in events)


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


def cover_count_jump(baseline: Obs, later: list[Obs]) -> CoverJump | None:
    """The latest cover count filed after the baseline, if it is a jump (up or down)."""
    newer = [o for o in later if o.filed > baseline.filed and o.value > 0]
    if baseline.value <= 0 or not newer:
        return None
    latest = max(newer, key=lambda o: (o.filed, o.accession))
    ratio = latest.value / baseline.value
    if ratio >= COVER_JUMP or ratio <= 1 / COVER_JUMP:
        return CoverJump(ratio, baseline, latest)
    return None
