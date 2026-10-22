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


def _no_years(val: Val) -> Val:
    return replace(val, detail={"years_used": []})


def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = list(series)
    while used and used[0][1].value is None and (used[0][1].reason or "").startswith(
            INSUFFICIENT_HISTORY):
        used.pop(0)
    if not used:
        return _no_years(missing(name, f"{INSUFFICIENT_HISTORY}:{name}"))
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in used))
    if result.value is None:  # a voided window used no year
        return _no_years(result)
    return replace(result, detail={"years_used": [y for y, _ in used]})


def _judgement(name: str, per_year: Mapping[int, Val], years: list[int], size: int) -> Val:
    label = f"{name}_window{size}"
    if len(years) < size:
        return _no_years(missing(label, f"{INSUFFICIENT_HISTORY}:{label}"))
    chosen = mean_over(label, [(y, per_year[y]) for y in years[-size:]])
    if chosen.value is None:
        return chosen
    if len(chosen.detail["years_used"]) < size:  # years without a report shortened it
        return _no_years(missing(label, f"{INSUFFICIENT_HISTORY}:{label}"))
    return replace(chosen, flags=chosen.flags | {Flag.JUDGEMENT})


def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
               ) -> dict[str, Val]:
    """``last5``, ``full`` and, when asked, a window chosen by judgement (at least 7 years, J only
    when the whole window was used). The fiscal years must be consecutive: a hole in the keys
    voids every window."""
    if judgement is not None and judgement < WINDOW_MIN:
        raise ValueError(f"a window by judgement must be at least {WINDOW_MIN} years, "
                         f"not {judgement}")
    years = sorted(per_year)
    holes = sorted(set(range(years[0], years[-1] + 1)) - set(years)) if years else []
    if holes:
        gap = _no_years(missing(name, "non_contiguous_years:" + f"{name}(" +
                               ",".join(map(str, holes)) + ")"))
        out = {"last5": gap, "full": gap}
        if judgement is not None:
            out["judgement"] = gap
        return out
    out = {
        "last5": mean_over(f"{name}_last5", [(y, per_year[y]) for y in years[-5:]]),
        "full": mean_over(f"{name}_full", [(y, per_year[y]) for y in years]),
    }
    if judgement is not None:
        out["judgement"] = _judgement(name, per_year, years, judgement)
    return out
