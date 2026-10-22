"""Amounts in euros: flows at the average rate of the fiscal year, balances at the closing rate.

Ratios are never converted (they are the same in any currency). A converted figure depends on an
ECB rate, which is market data, so it carries the market flag (mark Q) and a note with the rate
used. A company that already reports in euros is left exactly as it is.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from valor.calc import MARKET, Grid, Val, missing
from valor.fx import FxBook, Rate

EURO = Rate(Decimal(1), None, "EUR")


def fiscal_span(g: Grid, year: int) -> tuple[date, date] | None:
    """First and last day of a fiscal year: the day after the previous balance sheet date (or 364
    days back when there is no previous report) up to the balance sheet date."""
    end = g.period_end(year)
    if end is None:
        return None
    stop = date.fromisoformat(end)
    before = g.period_end(year - 1)
    start = date.fromisoformat(before) + timedelta(days=1) if before else stop - timedelta(days=364)
    return start, stop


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
        span = fiscal_span(g, year)
        return "no_balance_sheet_date" if span is None else fx.average(currency or "", *span)

    return _in_euros(val, currency, rate)


def balance_eur(g: Grid, year: int, val: Val, currency: str | None, fx: FxBook) -> Val:
    def rate() -> Rate | str:
        end = g.period_end(year)
        return "no_balance_sheet_date" if end is None else fx.closing(
            currency or "", date.fromisoformat(end))

    return _in_euros(val, currency, rate)
