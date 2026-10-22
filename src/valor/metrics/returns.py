"""Returns and margins. ROE, ROCE and ROIC divide by the average of the opening and closing
balance; a denominator at or below zero is not meaningful, never a number."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, NotMeaningful, Val, calc, div
from valor.metrics.blocks import (
    INVESTED_CAPITAL_LINES,
    capital_employed,
    invested_capital,
)


def roe(g: Grid, y: int) -> Val:
    average = g.average(f"average_equity_attrib@{y}", y, lambda t: g.v("equity_attrib", t),
                        ["equity_attrib"])
    return calc(f"roe@{y}", lambda profit, equity: div(profit, equity, "average_equity_attrib"),
                g.v("net_profit_attrib", y), average)


def roce(g: Grid, y: int) -> Val:
    average = g.average(f"average_capital_employed@{y}", y, lambda t: capital_employed(g, t),
                        ["total_assets", "total_current_liabilities"])
    return calc(f"roce@{y}", lambda ebit, capital: div(ebit, capital, "average_capital_employed"),
                g.v("ebit", y), average)


def tax_rate(g: Grid, y: int) -> Val:
    """Income tax over pre-tax profit; outside [0, 1] it means nothing (a credit, a loss)."""
    def rate(tax: Decimal, pretax: Decimal) -> Decimal:
        value = div(tax, pretax, "pretax_profit")
        if not 0 <= value <= 1:
            raise NotMeaningful("tax_rate_outside_0_1")
        return value

    return calc(f"tax_rate@{y}", rate, g.v("income_tax", y), g.v("pretax_profit", y))


def roic(g: Grid, y: int, *, with_leases: bool = False) -> Val:
    name = f"roic_with_leases@{y}" if with_leases else f"roic@{y}"
    average = g.average(f"average_invested_capital@{y}", y,
                        lambda t: invested_capital(g, t, with_leases=with_leases),
                        INVESTED_CAPITAL_LINES)
    return calc(name, lambda ebit, tax, capital: div(ebit * (1 - tax), capital,
                                                      "average_invested_capital"),
                g.v("ebit", y), tax_rate(g, y), average)


def _margin(g: Grid, y: int, numerator: str, name: str) -> Val:
    return calc(f"{name}@{y}", lambda top, revenue: div(top, revenue, "revenue"),
                g.v(numerator, y), g.v("revenue", y))


def gross_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "gross_profit", "gross_margin")


def ebit_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "ebit", "ebit_margin")


def net_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "net_profit_attrib", "net_margin")
