"""Means over several years: the normalised FCF of the spec.

A window needs all its years. The years before the company's first report (a short history)
shorten it; any other null inside it voids it, naming the input. The years used are always
printed (``detail.years_used``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal

from valor.calc import Val, calc, missing
from valor.model import INSUFFICIENT_HISTORY, Flag

WINDOW_MIN = 7  # years, for a window chosen by judgement (a cyclical)


def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = list(series)
    while used and used[0][1].value is None and (used[0][1].reason or "").startswith(
            INSUFFICIENT_HISTORY):
        used.pop(0)
    if not used:
        return missing(name, f"{INSUFFICIENT_HISTORY}:{name}")
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in used))
    return replace(result, detail={"years_used": [y for y, _ in used]})


def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
               ) -> dict[str, Val]:
    years = sorted(per_year)
    out = {
        "last5": mean_over(f"{name}_last5", [(y, per_year[y]) for y in years[-5:]]),
        "full": mean_over(f"{name}_full", [(y, per_year[y]) for y in years]),
    }
    if judgement is not None:
        if not WINDOW_MIN <= judgement <= len(years):
            raise ValueError(f"a window by judgement must be between {WINDOW_MIN} and "
                             f"{len(years)} years, not {judgement}")
        chosen = mean_over(f"{name}_window{judgement}",
                           [(y, per_year[y]) for y in years[-judgement:]])
        out["judgement"] = replace(chosen, flags=chosen.flags | {Flag.JUDGEMENT})
    return out
