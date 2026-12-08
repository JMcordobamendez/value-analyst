"""Means of the cash FCF over several years (``fcf_cash_means``).

A window needs all its years. The years before the company's first report (a short history)
shorten it; any other null inside it voids it, naming the input. The years used are always
printed (``detail.years_used``).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from decimal import Decimal

from valor.calc import Val, calc, missing
from valor.model import INSUFFICIENT_HISTORY, NO_FILING_FOR_YEAR, Flag, Status

ALL_NOT_MEANINGFUL = "all_years_not_meaningful"
WINDOW_MIN = 7  # years, for a window chosen by judgement (a cyclical)


def _no_years(val: Val) -> Val:
    return replace(val, detail={"years_used": []})


def _is_history(val: Val) -> bool:
    reason = val.reason or ""
    return reason.startswith(INSUFFICIENT_HISTORY) or reason == NO_FILING_FOR_YEAR


def trim_history(series: Sequence[tuple[int, Val]]) -> list[tuple[int, Val]]:
    """Drop the leading years that are null only because the company has no report that early."""
    used = list(series)
    while used and used[0][1].value is None and _is_history(used[0][1]):
        used.pop(0)
    return used


def mean_over(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    used = trim_history(series)
    if not used:
        return _no_years(missing(name, f"{INSUFFICIENT_HISTORY}:{name}"))
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in used))
    if result.value is None:  # a voided window used no year
        return _no_years(result)
    return replace(result, detail={"years_used": [y for y, _ in used]})


def _window(label: str, per_year: Mapping[int, Val], ys: list[int]) -> Val:
    """The mean over ``ys``, void when a fiscal year between its first and last is missing."""
    holes = sorted(set(range(ys[0], ys[-1] + 1)) - set(ys)) if ys else []
    if holes:
        return _no_years(missing(
            label, f"non_contiguous_years:{label}({','.join(map(str, holes))})"))
    return mean_over(label, [(y, per_year[y]) for y in ys])


def _judgement(name: str, per_year: Mapping[int, Val], years: list[int], size: int) -> Val:
    label = f"{name}_window{size}"
    if len(years) < size:
        return _no_years(missing(label, f"{INSUFFICIENT_HISTORY}:{label}"))
    chosen = _window(label, per_year, years[-size:])
    if chosen.value is None:
        return chosen
    if len(chosen.detail["years_used"]) < size:  # years without a report shortened it
        return _no_years(missing(label, f"{INSUFFICIENT_HISTORY}:{label}"))
    return replace(chosen, flags=chosen.flags | {Flag.JUDGEMENT})


def mean_meaningful(name: str, series: Sequence[tuple[int, Val]]) -> Val:
    """Mean of a ratio over the years in which it means something. A year that is
    ``not_meaningful`` (a ROIC in a loss year) is left out, listed, and the figure gets J; a real
    gap still voids it, and at least three years are needed."""
    used = trim_history(series)
    kept = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]
    left_out = [y for y, v in used if v.status == Status.NOT_MEANINGFUL]
    gap = next((v for _, v in kept if v.value is None), None)
    if gap is None and len(kept) < 3:
        if left_out and not kept:  # every year of the series means nothing: say that
            return _no_years(missing(name, ALL_NOT_MEANINGFUL, Status.NOT_MEANINGFUL))
        return _no_years(missing(name, f"{INSUFFICIENT_HISTORY}:needs_3_meaningful_years"))
    result = calc(name, lambda *values: sum(values, Decimal(0)) / len(values),
                  *(v for _, v in kept), flags=[Flag.JUDGEMENT] if left_out else (),
                  notes=[f"left_out:{y}" for y in left_out])
    if result.value is None:
        return _no_years(result)
    return replace(result, detail={"years_used": [y for y, _ in kept], "years_left_out": left_out})


def normalised(name: str, per_year: Mapping[int, Val], *, judgement: int | None = None
               ) -> dict[str, Val]:
    """``last5``, ``full`` and, when asked, a window chosen by judgement (at least 7 years, J only
    when the whole window was used). A window needs consecutive fiscal years: a year missing from
    the keys inside it voids that window (and only that one), naming the window."""
    if judgement is not None and judgement < WINDOW_MIN:
        raise ValueError(f"a window by judgement must be at least {WINDOW_MIN} years, "
                         f"not {judgement}")
    years = sorted(per_year)
    out = {
        "last5": _window(f"{name}_last5", per_year, years[-5:]),
        "full": _window(f"{name}_full", per_year, years),
    }
    if judgement is not None:
        out["judgement"] = _judgement(name, per_year, years, judgement)
    return out
