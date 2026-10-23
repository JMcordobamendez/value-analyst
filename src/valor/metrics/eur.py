"""Amounts in euros: flows at the average rate of the fiscal year, balances at the closing rate.

Ratios are never converted (they are the same in any currency). A converted figure depends on an
ECB rate, which is market data, so it carries the market flag (mark Q) and a note with the rate
used (a flow over a year whose start disagrees with the previous balance sheet date also says
so). A company that already reports in euros is left exactly as it is. A figure that cannot be
converted is a gap named after the euro figure, never a guess.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

from valor.calc import MARKET, Grid, Val, missing
from valor.fx import FxBook, Rate


def _after_previous(g: Grid, year: int) -> date | None:
    before = g.period_end(year - 1)
    return date.fromisoformat(before) + timedelta(days=1) if before else None


def _measured_start(g: Grid, year: int) -> date | None:
    own = g.period_start(year)
    return date.fromisoformat(own) if own else None


def fiscal_span(g: Grid, year: int) -> tuple[date, date] | None:
    """First and last day of a fiscal year: the start its own duration figures give (measured),
    or, when they give none, the day after the previous balance sheet date, up to this balance
    sheet date. ``None`` when either end is unknown or the span would end before it starts: a
    window is never estimated."""
    end = g.period_end(year)
    if end is None:
        return None
    stop = date.fromisoformat(end)
    begin = _measured_start(g, year) or _after_previous(g, year)
    return None if begin is None or begin > stop else (begin, stop)


def fiscal_year_changed(g: Grid, year: int) -> bool:
    """The measured start and the day after the previous balance sheet date both exist and
    differ: the year-end moved, or a period is missing between the two reports."""
    measured, inferred = _measured_start(g, year), _after_previous(g, year)
    return measured is not None and inferred is not None and measured != inferred


def _in_euros(val: Val, currency: str | None, rate_of: Callable[[], Rate | str],
              extra: tuple[str, ...] = ()) -> Val:
    if val.value is None:
        return val
    if currency is None:
        return missing(f"{val.name}_eur", "reporting_currency_unknown")
    if currency == "EUR":
        return val
    rate = rate_of()
    if isinstance(rate, str):  # no dates to ask the rate for
        return missing(f"{val.name}_eur", rate)
    if rate.value is None:
        return missing(f"{val.name}_eur", rate.reason or "fx_unavailable")
    return replace(val, name=f"{val.name}_eur", value=val.value / rate.value,
                   flags=val.flags | {MARKET}, notes=(*val.notes, f"fx:{currency}:{rate.basis}", *extra))


def flow_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        if g.period_end(year) is None:
            return "no_balance_sheet_date"
        span = fiscal_span(g, year)
        return f"fiscal_start_unknown:{year}" if span is None else fx.average(currency or "", *span)

    change = (f"fiscal_year_change:{year}",) if fiscal_year_changed(g, year) else ()
    return _in_euros(val, currency, rate, change)


def balance_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        end = g.period_end(year)
        return "no_balance_sheet_date" if end is None else fx.closing(
            currency or "", date.fromisoformat(end))

    return _in_euros(val, currency, rate)


def at_date_eur(val: Val, currency: str | None, on: date | None, fx: FxBook) -> Val:
    """A market amount (capitalisation, enterprise value) at the closing rate of the price date."""
    def rate() -> Rate | str:
        return "no_price_date" if on is None else fx.closing(currency or "", on)

    return _in_euros(val, currency, rate)
