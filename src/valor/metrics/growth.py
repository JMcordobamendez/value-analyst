"""Growth, falling years and stability: the figures behind the Lynch category and the moat."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal

from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.chart import RENTS_NOTE
from valor.metrics.windows import ALL_NOT_MEANINGFUL, _no_years, trim_history
from valor.model import INSUFFICIENT_HISTORY, Flag, Status

Series = Callable[[Grid, int], Val]
MIN_VALUES = 3  # for a standard deviation
ACROSS_RENTS = "rents_beside_revenue"


def revenue(g: Grid, y: int) -> Val:
    return g.v("revenue", y)


def ebit(g: Grid, y: int) -> Val:
    return g.v("ebit", y)


def eps_diluted(g: Grid, y: int) -> Val:
    return g.v("eps_diluted", y)


def shares_diluted(g: Grid, y: int) -> Val:
    return g.v("shares_diluted", y)


# The chart lines of each series: a growth across a basis that restated one of them is a gap.
revenue.lines, ebit.lines = ("revenue",), ("ebit",)
eps_diluted.lines, shares_diluted.lines = ("eps_diluted",), ("shares_diluted",)


def _across(out: Val, *ends: Val) -> Val:
    """A gap where ``out`` would compare the rents of a year with the revenue of another: not one figure."""
    if out.value is None or len({RENTS_NOTE in end.notes for end in ends}) < 2:
        return out
    return missing(out.name, ACROSS_RENTS)


def yoy(g: Grid, y: int, series: Series, name: str) -> Val:
    if reason := g.crossed(y - 1, y, series.lines):
        return missing(f"{name}_yoy@{y}", reason)
    prior, current = series(g, y - 1), series(g, y)
    return _across(calc(f"{name}_yoy@{y}", lambda old, new: div(new - old, old, f"{name}_prior"),
                        prior, current), prior, current)


def cagr(g: Grid, y: int, years: int, series: Series, name: str) -> Val:
    """Compound annual growth between ``y - years`` and ``y``; meaningless if either end is <= 0."""
    if years <= 0:
        raise ValueError(f"a CAGR needs a positive number of years, not {years}")

    def rate(start: Decimal, end: Decimal) -> Decimal:
        if start <= 0:
            raise NotMeaningful("cagr_start_not_positive")
        if end <= 0:
            raise NotMeaningful("cagr_end_not_positive")
        return ((end / start).ln() / years).exp() - 1

    if reason := g.crossed(y - years, y, series.lines):
        return missing(f"{name}_cagr{years}@{y}", reason)
    first, last = series(g, y - years), series(g, y)
    # a year between with the revenue of another tag shows the rents of the ends are not all of it
    between = [v for t in range(y - years + 1, y) if (v := series(g, t)).value is not None]
    return _across(calc(f"{name}_cagr{years}@{y}", rate, first, last), first, *between, last)


def falling_years(g: Grid, years: Sequence[int], series: Series, name: str) -> Val:
    """How many of ``years`` ended below the year before. Needs every comparison."""
    if not years:
        raise ValueError("falling_years needs at least one year")
    # every calendar year, so a year without a report is a gap that voids the count, never a
    # jump from the year before it to the year after it
    pairs = trim_history([(y, series(g, y)) for y in range(years[0] - 1, years[-1] + 1)])
    if len(pairs) < 2:
        return _no_years(missing(name, f"{INSUFFICIENT_HISTORY}:{name}"))
    used = [y for y, _ in pairs[1:]]
    if reason := g.crossed(pairs[0][0], used[-1], series.lines):
        return _no_years(missing(name, reason))

    def count(*values: Decimal) -> Decimal:
        return Decimal(sum(later < earlier for earlier, later in zip(values, values[1:], strict=False)))

    out = _across(calc(name, count, *(v for _, v in pairs)), *(v for _, v in pairs))
    return replace(out, detail={"years_used": used if out.value is not None else []})


def stability(name: str, pairs: Sequence[tuple[int, Val]]) -> dict[str, Val]:
    """Sample standard deviation, minimum and maximum of a yearly series (at least 3 values).

    A year that is ``not_meaningful`` (a ROIC in a loss year) is left out, listed in
    ``years_left_out`` and the figures get J, like the means of ``windows.mean_meaningful``; a
    real gap (a figure that is missing) still voids them."""
    used = trim_history(pairs)
    left_out = [y for y, v in used if v.status == Status.NOT_MEANINGFUL]
    used = [(y, v) for y, v in used if v.status != Status.NOT_MEANINGFUL]
    # a real gap among the years is named by the figures below, whatever else was left out
    has_gap = any(v.value is None for _, v in used)
    if len(used) < MIN_VALUES and not has_gap:
        if left_out and not used:  # every year of the series means nothing: say that
            gap = _no_years(missing(name, ALL_NOT_MEANINGFUL, Status.NOT_MEANINGFUL))
        else:
            kind = "meaningful_" if left_out else ""
            gap = _no_years(missing(name, f"{INSUFFICIENT_HISTORY}:needs_{MIN_VALUES}_{kind}values"))
        return {"stdev": gap, "min": gap, "max": gap}
    years_used = [y for y, _ in used]
    flags = [Flag.JUDGEMENT] if left_out else ()
    notes = [f"left_out:{y}" for y in left_out]

    def stdev(*values: Decimal) -> Decimal:
        mean = sum(values, Decimal(0)) / len(values)
        return (sum(((v - mean) ** 2 for v in values), Decimal(0)) / (len(values) - 1)).sqrt()

    def stamped(val: Val) -> Val:  # a null figure used no year
        return replace(val, detail={"years_left_out": left_out,
                                    "years_used": years_used if val.value is not None else []})

    vals = [v for _, v in used]
    return {
        "stdev": stamped(calc(f"{name}_stdev", stdev, *vals, flags=flags, notes=notes)),
        "min": stamped(calc(f"{name}_min", lambda *values: min(values), *vals, flags=flags,
                            notes=notes)),
        "max": stamped(calc(f"{name}_max", lambda *values: max(values), *vals, flags=flags,
                            notes=notes)),
    }
