"""Solidity, cash quality, goodwill weight, per-share payout and the client float."""

from __future__ import annotations

from valor.calc import Grid, Val, calc, div, missing
from valor.metrics.blocks import OWN_CASH_NOT_RECORDED, leases, net_debt, net_debt_own_cash, total_equity
from valor.metrics.capex import fcf, total_capex
from valor.model import NOT_TAGGED, Flag, Status


def _ratio(name: str, y: int, top: Val, bottom: Val, what: str) -> Val:
    """top / bottom, not meaningful when the denominator is not positive (named ``what``)."""
    return calc(f"{name}@{y}", lambda a, b: div(a, b, what), top, bottom)


def net_debt_ebit(g: Grid, y: int) -> Val:
    return _ratio("net_debt_ebit", y, net_debt(g, y), g.v("ebit", y), "ebit")


def net_debt_own_cash_ebit(g: Grid, y: int, entries) -> Val:
    net = net_debt_own_cash(g, y, entries)
    if net.reason == OWN_CASH_NOT_RECORDED:  # keep the reason as it is: not wrapped as a missing input
        return missing(f"net_debt_own_cash_ebit@{y}", OWN_CASH_NOT_RECORDED)
    return _ratio("net_debt_own_cash_ebit", y, net, g.v("ebit", y), "ebit")


def net_debt_leases_ebit(g: Grid, y: int) -> Val:
    with_leases = calc(f"net_debt_leases@{y}", lambda debt, lease: debt + lease,
                       net_debt(g, y), leases(g, y))  # J comes with the leases of a silent filer
    return _ratio("net_debt_leases_ebit", y, with_leases, g.v("ebit", y), "ebit")


def ebit_without_leases(g: Grid, y: int) -> Val:
    """Pre-IFRS 16 approximation: EBIT already bears the right-of-use depreciation, so the rent
    is about that plus the lease interest. Only for filers that tag the lease interest (IFRS 16,
    US GAAP finance leases): a US GAAP operating lease is already in operating expenses."""
    name = f"ebit_without_leases@{y}"
    if g.v("lease_interest", y).reason == NOT_TAGGED:
        return missing(name, "not_applicable:no_lease_interest", Status.NOT_MEANINGFUL)
    return calc(name, lambda ebit, interest: ebit - interest, g.v("ebit", y),
                g.v("lease_interest", y), flags=[Flag.ESTIMATE],
                notes=["approximation:ebit_less_lease_interest"])


def net_debt_ebit_ex_leases(g: Grid, y: int) -> Val:
    return _ratio("net_debt_ebit_ex_leases", y, net_debt(g, y), ebit_without_leases(g, y),
                  "ebit_without_leases")


def interest_cover(g: Grid, y: int) -> Val:
    return _ratio("interest_cover", y, g.v("ebit", y), g.v("interest_expense_debt", y),
                  "interest_expense_debt")


def interest_cover_paid(g: Grid, y: int) -> Val:
    """EBIT over the interest PAID, from the cash-flow statement. ``interest_paid`` is stored as an
    outflow (negative), so the interest paid is its opposite; nothing paid means no cover to
    speak of (not meaningful). Always judged (J): it is cash, and may include more than the
    interest on the financial debt."""
    return calc(f"interest_cover_paid@{y}", lambda ebit, paid: div(ebit, -paid, "interest_paid"),
                g.v("ebit", y), g.v("interest_paid", y), flags=[Flag.JUDGEMENT])


def current_ratio(g: Grid, y: int) -> Val:
    return _ratio("current_ratio", y, g.v("total_current_assets", y),
                  g.v("total_current_liabilities", y), "total_current_liabilities")


def cash_conversion(g: Grid, y: int) -> Val:
    return _ratio("cash_conversion", y, fcf(g, y), g.v("net_profit_attrib", y),
                  "net_profit_attrib")


def accruals(g: Grid, y: int) -> Val:
    """Cash from operations less net profit: the accruals red flag when persistently negative."""
    return calc(f"accruals@{y}", lambda cfo, profit: cfo - profit, g.v("cfo", y),
                g.v("net_profit", y))


def goodwill_equity(g: Grid, y: int) -> Val:
    """Goodwill over equity. An untagged goodwill is a gap, never an assumed zero: a filer that
    stops tagging it has not written it off."""
    return _ratio("goodwill_equity", y, g.v("goodwill", y), total_equity(g, y), "total_equity")


def goodwill_assets(g: Grid, y: int) -> Val:
    return _ratio("goodwill_assets", y, g.v("goodwill", y), g.v("total_assets", y),
                  "total_assets")


def capex_revenue(g: Grid, y: int) -> Val:
    return _ratio("capex_revenue", y, total_capex(g, y), g.v("revenue", y), "revenue")


def sbc_revenue(g: Grid, y: int) -> Val:
    return _ratio("sbc_revenue", y, g.v("sbc", y), g.v("revenue", y), "revenue")


def client_float(g: Grid, y: int) -> Val:
    """Funds held for clients less the obligations to them. Shown labelled, never netted into
    the debt or the EV headline."""
    return calc(f"client_float@{y}", lambda funds, obligations: funds - obligations,
                g.v("client_funds_assets", y), g.v("client_funds_obligations", y))


def payout(g: Grid, y: int) -> Val:
    dividends = calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.opt("dividends_paid", y))
    return _ratio("payout", y, dividends, g.v("net_profit_attrib", y), "net_profit_attrib")


def dps_over_eps(g: Grid, y: int) -> Val:
    return _ratio("dps_over_eps", y, g.v("dps", y), g.v("eps_diluted", y), "eps_diluted")
