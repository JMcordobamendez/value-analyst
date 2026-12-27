"""The answer of ``valor metrics``: every yearly series, the windows and the market block.

Pure: it takes the stored company, its annual facts, the latest stored quote and the stored
exchange rates, and returns a JSON-ready dict of ``Val`` records. It never touches the network.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import partial
from typing import Any

from valor import discontinued
from valor.breaks import grid_inputs
from valor.calc import Grid, Val, missing
from valor.fx import FxBook
from valor.metrics import (
    bank,
    blocks,
    capex,
    contrast,
    equity,
    ffo,
    growth,
    insurer,
    ratios,
    real_estate,
    returns,
)
from valor.metrics import market as mk
from valor.metrics import normalised as figures
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, normalised
from valor.model import Fact
from valor.realestate import kind_in
from valor.store import Company, QuoteRow

COST_OF_CAPITAL = Decimal("0.08")  # the fixed rate of the moat evidence; --cost-of-capital changes it
Yearly = Callable[[Grid, int], Val]
# The six categories of the spec (Lynch), as the command line spells them.
LYNCH_CATEGORIES = ("slow_grower", "stalwart", "fast_grower", "cyclical", "turnaround",
                    "asset_play")


class AnalysisError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _line(name: str) -> Yearly:
    return lambda g, y: g.v(name, y)


GROWTH_SERIES: dict[str, growth.Series] = {
    "revenue": growth.revenue, "ebit": growth.ebit, "eps_diluted": growth.eps_diluted,
    "fcf_normalised": figures.fcf_normalised}

YEARLY: dict[str, dict[str, Yearly]] = {
    "returns": {
        "roe": returns.roe, "roce": returns.roce, "roic": returns.roic,
        "roic_with_leases": partial(returns.roic, with_leases=True),
        "tax_rate": returns.tax_rate, "gross_margin": returns.gross_margin,
        "ebit_margin": returns.ebit_margin, "net_margin": returns.net_margin},
    "cash": {
        "capex": capex.total_capex, "growth_capex": capex.growth_capex,
        "maintenance_capex": capex.maintenance_capex, "fcf": capex.fcf,
        "fcf_before_leases": capex.fcf_before_leases, "fcf_simple": capex.fcf_simple,
        "fcf_simple_before_leases": capex.fcf_simple_before_leases,
        "wc_change": capex.wc_change, "fcf_simple_ex_wc": capex.fcf_simple_ex_wc,
        "fcf_minus_sbc": capex.fcf_minus_sbc, "cash_conversion": ratios.cash_conversion,
        "fcf_normalised": figures.fcf_normalised,
        "fcf_normalised_before_leases": figures.fcf_normalised_before_leases,
        "fcf_normalised_total_capex": figures.fcf_normalised_total_capex,
        "fcf_normalised_total_capex_before_leases": figures.fcf_normalised_total_capex_before_leases,
        "accruals": ratios.accruals, "capex_revenue": ratios.capex_revenue,
        "sbc_revenue": ratios.sbc_revenue},
    "fcf_bridge": {row: partial(figures.bridge_row, row=row) for row in (*figures.BRIDGE_ROWS, "result")},
    "solidity": {
        "financial_debt": blocks.financial_debt, "liquid": blocks.liquid,
        "net_debt": blocks.net_debt,
        "net_debt_with_noncurrent_securities": blocks.net_debt_with_noncurrent_securities,
        "leases": blocks.leases, "net_debt_ebit": ratios.net_debt_ebit,
        "net_debt_leases_ebit": ratios.net_debt_leases_ebit,
        "ebit_without_leases": ratios.ebit_without_leases,
        "net_debt_ebit_ex_leases": ratios.net_debt_ebit_ex_leases,
        "interest_cover": ratios.interest_cover, "interest_cover_paid": ratios.interest_cover_paid,
        "current_ratio": ratios.current_ratio,
        "goodwill_equity": ratios.goodwill_equity, "goodwill_assets": ratios.goodwill_assets,
        "client_float": ratios.client_float},
    "growth": {
        **{f"{name}_yoy": partial(growth.yoy, series=series, name=name)
           for name, series in GROWTH_SERIES.items()},
        **{f"{name}_cagr{n}": partial(growth.cagr, years=n, series=series, name=name)
           for name, series in GROWTH_SERIES.items() for n in (3, 5, 10)}},
    "per_share": {
        "eps_diluted": growth.eps_diluted, "shares_diluted": growth.shares_diluted,
        "shares_change": partial(growth.yoy, series=growth.shares_diluted, name="shares"),
        "dps": _line("dps"), "payout": ratios.payout, "dps_over_eps": ratios.dps_over_eps},
}


UNCONFIRMED = ("single_source", "disagree")


def xbrl_lag_warnings(lag: dict[str, str] | None) -> list[str]:
    """The sentence a command prints when the latest filing is not in the XBRL facts yet."""
    return ([f"data from the latest filing are missing: the {lag['form']} filed on "
             f"{lag['filed']} is not in the XBRL facts yet"] if lag else [])


def _d(val: Val) -> dict[str, Any]:
    return val.as_dict()


def _quote_block(quote: QuoteRow | None) -> dict[str, Any] | None:
    if quote is None:
        return None
    sources = quote.detail.get("sources") or {}
    check = quote.detail.get("confirmation") or {}
    # one source's close, two that disagree, or a hand price nothing was compared with: the
    # Alpha Vantage close is not confirmed, so it is not a price to show
    if quote.status in UNCONFIRMED or (quote.status == "manual" and not check.get("checked_against")):
        sources = {name: {k: v for k, v in found.items() if k != "price"}
                   for name, found in sources.items()}
    return {"status": quote.status, "price": quote.price, "currency": quote.currency,
            # a row stored again for a new figure of the source keeps the day the price was given
            "price_date": quote.price_date, "fetched_at": quote.detail.get("given_at") or quote.fetched_at,
            "adr_ratio": quote.adr_ratio,
            "reason": mk.shown_reason(quote.status, quote.detail.get("reason")),
            "errors": quote.detail.get("errors") or {}, "notes": quote.detail.get("notes") or [],
            "sources": sources}


# The yields of the last fiscal year: (key, the flow of each year, the EV it is over, whether it has a range)
YEAR_YIELDS: tuple[tuple[str, Yearly, str, bool], ...] = (
    ("fcf_normalised_yield_adjusted", figures.fcf_normalised, "adjusted", True),
    ("fcf_normalised_yield_adjusted_with_leases", figures.fcf_normalised_before_leases,
     "with_leases", False),
    ("fcf_normalised_yield_conservative", figures.fcf_normalised_before_leases, "conservative", True),
    ("fcf_normalised_total_capex_yield_adjusted", figures.fcf_normalised_total_capex, "adjusted", True),
    ("fcf_normalised_total_capex_yield_conservative",
     figures.fcf_normalised_total_capex_before_leases, "conservative", True),
    ("fcf_simple_yield_adjusted_year", capex.fcf_simple_flow, "adjusted", True),
    ("fcf_simple_yield_conservative_year", capex.fcf_simple_before_leases, "conservative", True))


def _own_key(key: str) -> str:
    """``fcf_normalised_yield_adjusted`` -> ``..._own_cash``; ``fcf_simple_yield_adjusted_year`` ->
    ``fcf_simple_yield_adjusted_own_cash_year``."""
    if key.endswith("_year"):
        return f"{key.removesuffix('_year')}_own_cash_year"
    return f"{key}_own_cash"


def _year_yields(g: Grid, stored: list[int], last: int, evs: Mapping[str, Val], window: int | None,
                 *, own: bool = False) -> dict[str, Val]:
    """The yields of ``YEAR_YIELDS`` over the EVs in ``evs`` (the ones a second basis lacks are skipped), and
    the ranges of those that have one, over the last five stored years or the ``window`` judged."""
    size, out = window or mk.RANGE_YEARS, {}
    for base, flow, which, ranged in YEAR_YIELDS:
        if which not in evs:
            continue
        key = _own_key(base) if own else base
        flows = {y: flow(g, y) for y in stored}
        out[key] = mk.year_yield(key, flows[last], last, evs[which])
        if ranged:
            out[f"{key}_range_low"], out[f"{key}_range_high"] = mk.yield_range(
                f"{key}_range_low", f"{key}_range_high", flows, evs[which], size=size,
                judged=window is not None)
    return out


def _own_cash_market(g: Grid, last: int, m: mk.Market, own: Mapping[str, Mapping[str, Any]],
                     norm: dict[str, dict[str, Val]],
                     simple: dict[str, dict[str, Val]], stored: list[int],
                     window: int | None) -> dict[str, Any] | None:
    """The market block on the second basis (the company's own cash instead of all its cash), for the last
    year only: the EV is of today's balance sheet. None when that year has no record."""
    entry = own.get(str(last))
    if entry is None:
        return None
    adjusted = mk.adjusted_ev_own_cash(g, last, m, own)
    conservative = mk.conservative_ev_own_cash(g, last, m, own)
    yields = {
        "fcf_yield_adjusted_own_cash_last5": mk.fcf_yield(
            "fcf_yield_adjusted_own_cash_last5", norm["fcf"]["last5"], adjusted),
        "fcf_yield_conservative_own_cash_last5": mk.fcf_yield(
            "fcf_yield_conservative_own_cash_last5", norm["fcf_before_leases"]["last5"], conservative),
        "fcf_simple_yield_adjusted_own_cash_last5": mk.fcf_yield(
            "fcf_simple_yield_adjusted_own_cash_last5", simple["flow"]["last5"], adjusted),
        "fcf_simple_yield_conservative_own_cash_last5": mk.fcf_yield(
            "fcf_simple_yield_conservative_own_cash_last5", simple["before_leases"]["last5"], conservative)}
    yields |= _year_yields(g, stored, last, {"adjusted": adjusted, "conservative": conservative}, window,
                           own=True)
    return {"fiscal_year": last, "entry": dict(entry), "cash": _d(blocks.own_cash(own, last)),
            "ev": {"adjusted": _d(adjusted), "conservative": _d(conservative)},
            "ratios": {"ev_ebit": _d(mk.ev_ebit(g, last, adjusted))},
            "yields": {k: _d(v) for k, v in yields.items()}}


CASH_LINES = ("cfo", "capex_ppe", "capex_intangibles", "lease_principal_paid")  # of the simple FCF


def _across(g: Grid, vals: Mapping[str, Val], years: Mapping[str, list[int]],
            lines: tuple[str, ...]) -> dict[str, Val]:
    """``vals``, each made a gap when the years it is over cross a restated basis of ``lines``."""
    out = {}
    for key, val in vals.items():
        span = years[key]
        reason = g.crossed(span[0], span[-1], lines) if span else None
        out[key] = replace(missing(val.name, reason), detail={"years_used": []}) if reason else val
    return out


def analyse(company: Company, facts: list[Fact], quote: QuoteRow | None, fx: FxBook, *,
            years: int = 10, today: date, fcf_window: int | None = None,
            lynch: str | None = None, cost_of_capital: Decimal = COST_OF_CAPITAL) -> dict[str, Any]:
    if years < 1:
        raise AnalysisError("usage", f"years must be at least 1, not {years}")
    if not 0 < cost_of_capital < 1:
        raise AnalysisError("usage", f"the cost of capital must be between 0 and 1 (0.08 is 8 %), "
                                     f"not {cost_of_capital}")
    if (fcf_window is None) != (lynch is None):
        raise AnalysisError("usage", "--fcf-window needs --lynch, and --lynch needs --fcf-window: "
                            "a window chosen by judgement is justified by the Lynch category")
    if lynch is not None and lynch not in LYNCH_CATEGORIES:
        raise AnalysisError("usage", f"{lynch!r} is not a Lynch category: "
                                     + ", ".join(LYNCH_CATEGORIES))
    if fcf_window is not None and fcf_window < WINDOW_MIN:
        raise AnalysisError("usage", f"a window by judgement must be at least {WINDOW_MIN} years, "
                                     f"not {fcf_window}")
    g = Grid(facts, (company.detail or {}).get("basis_events", ()),
             standard=company.accounting_standard,
             possible_adjustments=(company.detail or {}).get("possible_adjustments"),
             kind=kind_in(company), printed=(company.detail or {}).get("printed_measures"),
             **grid_inputs(company.detail, facts),
             raw=equity.grid_raw(company.detail),
             insurance=(company.detail or {}).get("insurance"))
    stored = g.years  # the windows, means, counts and stability look at all of them
    if not stored:
        raise AnalysisError("no_data", f"{company.name} has no annual figures stored")
    insured = g.spec.insurance
    # an insurer has no year before the new standard among its columns: those go to a table of their own
    shown = (insurer.comparable(stored) if insured else stored)[-years:]  # --years only trims what is shown
    if not shown:
        raise AnalysisError("no_data", f"{company.name} has no year on the new insurance standard")
    last = shown[-1]
    lag = (company.detail or {}).get("xbrl_lag")

    series = {group: {name: {str(y): _d(fn(g, y)) for y in shown} for name, fn in metrics.items()}
              for group, metrics in YEARLY.items()}
    # an own cash counts only for a year in which the company has client funds (the record-time rule)
    own = {year: entry for year, entry in ((company.detail or {}).get("own_cash") or {}).items()
           if blocks.has_client_funds_in(g, int(year))}
    if own:  # a second basis, only where one was recorded: nothing changes for a company without it
        series["solidity"]["net_debt_own_cash"] = {
            str(y): _d(blocks.net_debt_own_cash(g, y, own)) for y in shown}
        series["solidity"]["net_debt_own_cash_ebit"] = {
            str(y): _d(ratios.net_debt_own_cash_ebit(g, y, own)) for y in shown}

    def per_year(fn: Yearly) -> dict[int, Val]:
        return {y: fn(g, y) for y in stored}

    norm = {"fcf": normalised("fcf", per_year(capex.fcf), judgement=fcf_window),
            "fcf_before_leases": normalised("fcf_before_leases", per_year(capex.fcf_before_leases),
                                            judgement=fcf_window)}
    cash_contrast = contrast.fcf_contrast(stored, [
        ("cash_vs_normalised", per_year(capex.fcf), per_year(figures.fcf_normalised)),
        ("simple_vs_total_capex", per_year(capex.fcf_simple_flow),
         per_year(figures.fcf_normalised_total_capex))])
    averages = {}
    for name, fn in (("roce", returns.roce), ("roic", returns.roic)):
        pairs = sorted(per_year(fn).items())
        averages[name] = {
            "last5": _d(mean_meaningful(f"{name}_avg_last5", pairs[-5:])),
            "full": _d(mean_meaningful(f"{name}_avg_full", pairs))}

    m = mk.build_market(company, quote, fx, today)
    evs = {"adjusted": mk.adjusted_ev(g, last, m), "with_leases": mk.ev_with_leases(g, last, m),
           "pension_associates": mk.ev_pension_associates(g, last, m),
           "conservative": mk.conservative_ev(g, last, m)}
    yields: dict[str, Val] = {}
    for key in norm["fcf"]:
        yields[f"fcf_yield_adjusted_{key}"] = mk.fcf_yield(
            f"fcf_yield_adjusted_{key}", norm["fcf"][key], evs["adjusted"])
        yields[f"fcf_yield_adjusted_with_leases_{key}"] = mk.fcf_yield(
            f"fcf_yield_adjusted_with_leases_{key}", norm["fcf_before_leases"][key],
            evs["with_leases"])
        yields[f"fcf_yield_conservative_{key}"] = mk.fcf_yield(
            f"fcf_yield_conservative_{key}", norm["fcf_before_leases"][key], evs["conservative"])
    simple = {"flow": normalised("fcf_simple_flow", per_year(capex.fcf_simple_flow)),
              "before_leases": normalised("fcf_simple_before_leases",
                                          per_year(capex.fcf_simple_before_leases))}
    spans = {"last5": stored[-5:], "full": stored}
    simple = {name: _across(g, windows, spans, CASH_LINES) for name, windows in simple.items()}
    yields["fcf_simple_yield_adjusted_last5"] = mk.fcf_yield(
        "fcf_simple_yield_adjusted_last5", simple["flow"]["last5"], evs["adjusted"])
    yields["fcf_simple_yield_conservative_last5"] = mk.fcf_yield(
        "fcf_simple_yield_conservative_last5", simple["before_leases"]["last5"],
        evs["conservative"])
    yields |= _year_yields(g, stored, last, evs, fcf_window)
    own_market = _own_cash_market(g, last, m, own, norm, simple, stored, fcf_window)
    unread = blocks.material_unread_assets(g, last)
    # with an own cash of any year the company has client funds, so restricted cash counts too
    funded = [y for y in shown
              if blocks.client_money_in(g, y) or (own and blocks.has_client_funds_in(g, y))]

    out = {
        "company": company.name, "ticker": company.ticker, "currency": company.currency,
        "fetched_on": company.fetched_on, "fiscal_years": shown,
        "history": {"first_year": g.first_year, "years_with_data": len(g.years)},
        "latest_balance": {"fiscal_year": last, "period_end": g.period_end(last)},
        "series": series,
        **({"unread_financial_assets": _d(unread)} if unread else {}),
        **({"client_funds_years": funded} if funded else {}),
        "counts": {
            "falling_revenue_years": _d(growth.falling_years(
                g, stored, growth.revenue, "falling_revenue_years")),
            "falling_eps_years": _d(growth.falling_years(
                g, stored, equity.eps_after_coupon if g.spec.valued_on_equity else growth.eps_diluted,
                "falling_eps_years"))},
        "stability": {
            "revenue_growth": {k: _d(v) for k, v in growth.stability("revenue_growth", [
                (y, growth.yoy(g, y, growth.revenue, "revenue")) for y in stored]).items()},
            "ebit_margin": {k: _d(v) for k, v in _across(
                g, growth.stability("ebit_margin", [(y, returns.ebit_margin(g, y)) for y in stored]),
                dict.fromkeys(("stdev", "min", "max"), stored), ("ebit", "revenue")).items()},
            "roic": {k: _d(v) for k, v in growth.stability("roic", [
                (y, returns.roic(g, y)) for y in stored]).items()}},
        "averages": averages,
        "fcf_cash_means": {
            **{name: {k: _d(v) for k, v in windows.items()} for name, windows in norm.items()},
            "judgement": ({"window": fcf_window, "lynch": lynch} if fcf_window else None)},
        "fcf_contrast": cash_contrast,
        "market": {
            "quote": _quote_block(quote), "price": _d(m.price), "shares": _d(m.shares),
            "market_cap": _d(m.cap), "per_share_guard": m.guard,
            "ev": {k: _d(v) for k, v in evs.items()},
            "yields": {k: _d(v) for k, v in yields.items()},
            "ratios": {"per": _d(mk.per(g, last, m)),
                       "ev_ebit": _d(mk.ev_ebit(g, last, evs["adjusted"])),
                       "price_book": _d(mk.price_book(g, last, m))},
            **({"own_cash": own_market} if own_market else {})},
        "xbrl_lag": lag,
        "warnings": xbrl_lag_warnings(lag) + discontinued.warnings(
            f for f in facts if f.fiscal_year in stored),  # as the means and counts, all years
        "cost_of_capital": format(cost_of_capital, "f"),
        "window_minimum_years": WINDOW_MIN,
    }
    if g.spec.rule_out is not None:
        real_estate.rule_out(out, g.spec.rule_out)
    if g.spec.valued_on_equity:  # after the rule: these two are the ones such a company is priced on
        out["market"]["ratios"]["per"] = _d(equity.per(g, last, m))
        out["market"]["ratios"]["price_book"] = _d(equity.price_tbv(g, last, m))
    if build := {"real_estate": real_estate.block, "bank": bank.block}.get(g.spec.block):
        out[g.spec.block] = build(g, shown, m)
    if g.spec.block == "real_estate":
        out["warnings"] += ffo.epra_warnings(out["real_estate"])
    if insured:
        out["insurer"] = insurer.block(g, shown, m)
        out["market"]["ratios"].update({k: out["insurer"]["price"][k] for k in ("per", "price_book")})
    # a tag of a bank or an insurer that a person's answer let through (``esef.scope.small_activity``)
    if note := ((company.detail or {}).get("sector") or {}).get("note"):
        out["small_activity"] = note
        out["warnings"].append(note)
    printed = (company.detail or {}).get("printed_measures") or {}
    if recorded := real_estate.recorded_figures(g, printed, shown):
        out["recorded"] = recorded
    return out
