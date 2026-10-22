"""Balance-sheet building blocks shared by the metrics: debt, liquidity, capital.

Financial debt is short-term plus long-term loans and bonds. Lease liabilities and the
obligations for client funds are NOT in it (they have their own lines). The liquid assets are
cash plus the lines the chart marks as highly liquid; the non-current marketable securities are
a variant, never the headline; restricted cash and client funds are never subtracted.
"""

from __future__ import annotations

from dataclasses import replace

from valor.calc import Grid, Val, calc, missing
from valor.model import NOT_TAGGED, Flag

INVESTED_CAPITAL_LINES = ("total_equity", "equity_attrib", "minorities_bs", "temporary_equity",
                          "st_debt", "lt_debt", "cash", "liquid_investments", "marketable_current",
                          "lease_current", "lease_noncurrent")


def _judged(part: Val) -> Val:
    return replace(part, flags=part.flags | {Flag.JUDGEMENT}) if part.notes else part


def financial_debt(g: Grid, y: int) -> Val:
    """A component the filer does not tag is taken as 0 with a judgement flag and a note; with
    no component tagged at all and interest expense on debt reported, it is a gap, not a zero."""
    name = f"financial_debt@{y}"
    short, long_ = g.v("st_debt", y), g.v("lt_debt", y)
    if short.reason == NOT_TAGGED and long_.reason == NOT_TAGGED:
        interest = g.v("interest_expense_debt", y)
        if interest.value is not None and interest.value > 0:
            return missing(name, f"missing_input:st_debt+lt_debt@{y}"
                                 "(not_tagged_but_interest_expense_reported)")
    return calc(name, lambda a, b: a + b, _judged(g.opt("st_debt", y)),
                _judged(g.opt("lt_debt", y)))


def liquid(g: Grid, y: int) -> Val:
    return calc(f"liquid@{y}", lambda cash, inv, mkt: cash + inv + mkt, g.v("cash", y),
                g.opt("liquid_investments", y), g.opt("marketable_current", y))


def net_debt(g: Grid, y: int) -> Val:
    return calc(f"net_debt@{y}", lambda debt, cash: debt - cash, financial_debt(g, y), liquid(g, y))


def net_debt_with_noncurrent_securities(g: Grid, y: int) -> Val:
    return calc(f"net_debt_with_noncurrent_securities@{y}", lambda nd, sec: nd - sec,
                net_debt(g, y), g.opt("marketable_noncurrent", y))


def leases(g: Grid, y: int) -> Val:
    return calc(f"leases@{y}", lambda cur, non: cur + non, g.opt("lease_current", y),
                g.opt("lease_noncurrent", y))


def total_equity(g: Grid, y: int) -> Val:
    """The tagged total equity, or (an accounting identity) the attributable plus the minorities."""
    tagged = g.v("total_equity", y)
    if tagged.value is not None or tagged.reason != NOT_TAGGED:
        return tagged
    return calc(f"total_equity@{y}", lambda attributable, minorities: attributable + minorities,
                g.v("equity_attrib", y), g.opt("minorities_bs", y),
                notes=["total_equity=equity_attrib+minorities_bs"])


def capital_employed(g: Grid, y: int) -> Val:
    return calc(f"capital_employed@{y}", lambda assets, current: assets - current,
                g.v("total_assets", y), g.v("total_current_liabilities", y))


def invested_capital(g: Grid, y: int, *, with_leases: bool = False) -> Val:
    """Equity + financial debt + temporary equity - liquid assets (+ leases in the variant)."""
    name = f"invested_capital_with_leases@{y}" if with_leases else f"invested_capital@{y}"
    base = calc(name, lambda eq, debt, temp, cash: eq + debt + temp - cash, total_equity(g, y),
                financial_debt(g, y), g.opt("temporary_equity", y), liquid(g, y))
    if not with_leases:
        return base
    return calc(name, lambda cap, lease: cap + lease, base, leases(g, y))
