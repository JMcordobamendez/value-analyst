"""Returns and margins. ROE, ROCE and ROIC divide by the average of the opening and closing
balance; a denominator at or below zero is not meaningful, never a number."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.chart import RENTS_NOTE
from valor.metrics.blocks import (
    capital_employed,
    invested_capital,
    invested_capital_lines,
)
from valor.metrics.equity import owners_equity
from valor.model import GROSS_OVER_RENTS


def _ratio(top: Decimal, opening: Decimal, closing: Decimal, average: Decimal, what: str) -> Decimal:
    """``top`` over an average balance: nothing when the average is not positive, nor when either
    end of it is (a balance that changes sign makes the average a meaningless denominator)."""
    if average > 0 and (opening <= 0 or closing <= 0):
        raise NotMeaningful("sign_change_in_average")
    return div(top, average, what)


def roe(g: Grid, y: int) -> Val:
    # a bank that tags total equity alone: the owners' figure, by the rule its ROTE is computed with
    lacking = g.spec.valued_on_equity and any(g.v("equity_attrib", t).value is None for t in (y - 1, y))

    def equity(t: int) -> Val:
        found = g.v("equity_attrib", t)
        return owners_equity(g, t) if found.value is None and g.spec.valued_on_equity else found

    touched = ["equity_attrib", "total_equity", "minorities_bs"] if lacking else ["equity_attrib"]
    average = g.average(f"average_equity_attrib@{y}", y, equity, touched)
    return calc(f"roe@{y}", lambda profit, avg, old, new: _ratio(profit, old, new, avg,
                                                                "average_equity_attrib"),
                g.v("net_profit_attrib", y), average, equity(y - 1), equity(y))


def roce(g: Grid, y: int) -> Val:
    def employed(t: int) -> Val:
        return capital_employed(g, t)

    average = g.average(f"average_capital_employed@{y}", y, employed,
                        ["total_assets", "total_current_liabilities"])
    return calc(f"roce@{y}", lambda ebit, avg, old, new: _ratio(ebit, old, new, avg,
                                                                "average_capital_employed"),
                g.v("ebit", y), average, employed(y - 1), employed(y))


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

    def capital(t: int) -> Val:
        return invested_capital(g, t, with_leases=with_leases)

    average = g.average(f"average_invested_capital@{y}", y, capital,
                        invested_capital_lines(with_leases=with_leases))
    return calc(name, lambda ebit, tax, avg, old, new: _ratio(ebit * (1 - tax), old, new, avg,
                                                               "average_invested_capital"),
                g.v("ebit", y), tax_rate(g, y), average, capital(y - 1), capital(y))


def _margin(g: Grid, y: int, numerator: str, name: str, notes: tuple[str, ...] = ()) -> Val:
    return calc(f"{name}@{y}", lambda top, revenue: div(top, revenue, "revenue"),
                g.v(numerator, y), g.v("revenue", y), notes=notes)


def gross_margin(g: Grid, y: int) -> Val:
    if RENTS_NOTE in g.v("revenue", y).notes:  # the cost of sales is not the cost of the rents
        return missing(f"gross_margin@{y}", GROSS_OVER_RENTS)
    return _margin(g, y, "gross_profit", "gross_margin")


def ebit_margin(g: Grid, y: int) -> Val:
    return _margin(g, y, "ebit", "ebit_margin")


def net_margin(g: Grid, y: int) -> Val:
    """Attributable profit over consolidated revenue: with minorities the two do not cover the
    same perimeter, and the note says so."""
    return _margin(g, y, "net_profit_attrib", "net_margin",
                   ("numerator_attributable_profit_over_consolidated_revenue",))
