"""Amounts in euros: flows at the average rate of the fiscal year, balances at the closing rate.

Ratios are never converted (they are the same in any currency). A converted figure depends on an
ECB rate, which is market data, so it carries the market flag (mark Q) and a note with the rate
used. A company that already reports in euros is left exactly as it is. A figure that cannot be
converted is a gap named after the euro figure, never a guess.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta

from valor.calc import MARKET, Grid, Val, missing
from valor.fx import FxBook, Rate


def fiscal_span(g: Grid, year: int) -> tuple[date, date] | None:
    """First and last day of a fiscal year: the day after the previous balance sheet date up to
    this balance sheet date; with no previous date, the start its own duration figures give.
    ``None`` when either end is unknown or the span would end before it starts: a window is never
    estimated."""
    end = g.period_end(year)
    if end is None:
        return None
    stop = date.fromisoformat(end)
    before = g.period_end(year - 1)
    begin = date.fromisoformat(before) + timedelta(days=1) if before else None
    if begin is None:
        own = g.period_start(year)
        begin = date.fromisoformat(own) if own else None
    return None if begin is None or begin > stop else (begin, stop)


def _in_euros(val: Val, currency: str | None, rate_of: Callable[[], Rate | str]) -> Val:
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
                   flags=val.flags | {MARKET}, notes=(*val.notes, f"fx:{currency}:{rate.basis}"))


def flow_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        if g.period_end(year) is None:
            return "no_balance_sheet_date"
        span = fiscal_span(g, year)
        return f"fiscal_start_unknown:{year}" if span is None else fx.average(currency or "", *span)

    return _in_euros(val, currency, rate)


def balance_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        end = g.period_end(year)
        return "no_balance_sheet_date" if end is None else fx.closing(
            currency or "", date.fromisoformat(end))

    return _in_euros(val, currency, rate)
