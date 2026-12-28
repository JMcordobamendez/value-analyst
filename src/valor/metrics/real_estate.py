"""The metrics of a company that owns property, alone or beside development (spec of real estate, D).

A gap in any term is a gap: nothing is assumed zero here. An item of the income statement is recorded from
the page or recorded as absent; a figure of a segment is recorded; the investment property is the tagged
one, kept raw in ``company.detail["real_estate"]``. Each function takes the grid, whose kind, records and
raw figures it reads, and a fiscal year.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.kinds import PROPERTY_RULE_OUT, RuleOut
from valor.metrics import blocks
from valor.metrics import market as mk
from valor.model import (
    INSUFFICIENT_HISTORY,
    NOT_IN_RESTATED,
    NOT_TAGGED,
    PROPERTY_NOT_REPEATED,
    RESTATED_BASIS,
    Status,
)
from valor.numbers import same_value
from valor.printed import cross_checks
from valor.realestate import INVESTMENT_PROPERTY
from valor.splits import is_jump

MINORITY_PROPERTY = "minority_property"
MINORITY_LIMIT = Decimal("0.05")  # of total equity
MINORITY_FLOOR = Decimal("0.1")  # of their equity: under it the recorded property is of another scale
# the figures of the company that the discount takes
DISCOUNT_MEASURES = ("nav", "nav_per_share", "net_initial_yield")
ITEMS = ("fair_value_change", "jv_result_in_operating_result", "disposal_and_bargain_gains")
KIND_RULE = PROPERTY_RULE_OUT.reason
OTHER_DISTRIBUTIONS = "ifrs-full:PaymentsOfOtherEquityInstruments"
# what is not shown for these kinds, by rule and not for lack of data (``valor.kinds``)
RULED_OUT = PROPERTY_RULE_OUT.measures
# the three fixed steps of the required yield in «Qué descuenta el precio»: printed as such, none chosen
YIELD_STEPS = (("nav_yield_up_025", Decimal("0.0025")), ("nav_yield_up_050", Decimal("0.005")),
               ("nav_yield_up_100", Decimal("0.01")))
# its computed figures, in the order of its rows
DISCOUNT_FIGURES = ("paid_over_property", "implied_yield", *(name for name, _ in YIELD_STEPS))


def _item(g: Grid, measure: str, y: int) -> Val:
    return blocks.recorded(g, measure, y, f"item_not_recorded:{measure}")


def _measure(g: Grid, measure: str, y: int) -> Val:
    return blocks.recorded(g, measure, y, f"measure_not_recorded:{measure}")


def _total_debt(g: Grid, y: int) -> Val:
    return blocks.recorded(g, blocks.TOTAL_DEBT, y, blocks.TOTAL_DEBT_NOT_RECORDED)


def _not_meaningful(name: str, reason: str) -> Val:
    return missing(name, reason, Status.NOT_MEANINGFUL)


def _owner_only(g: Grid, name: str) -> Val | None:
    """The whole's result over the property means nothing where part of the result is development."""
    return _not_meaningful(name, "mixed_company") if g.kind.also is not None else None


def _mixed_only(g: Grid, name: str) -> Val | None:
    return _not_meaningful(name, "not_mixed_company") if g.kind.also is None else None


def _investment_property(g: Grid, y: int) -> Val:
    name = f"investment_property@{y}"
    figures = g.raw.get(y, {})
    value = figures.get(INVESTMENT_PROPERTY)
    if value == PROPERTY_NOT_REPEATED:
        return missing(name, PROPERTY_NOT_REPEATED)
    if value is None:  # stored as null: published on the old basis of a restatement, so not used
        return missing(name, NOT_IN_RESTATED if INVESTMENT_PROPERTY in figures else NOT_TAGGED)
    return Val(name, Decimal(value), Status.OFFICIAL, inputs=(name,))


def _average_property(g: Grid, y: int) -> Val:
    return g.average(f"average_investment_property@{y}", y, lambda year: _investment_property(g, year),
                     (INVESTMENT_PROPERTY,))


def _basis_not_shown(g: Grid, y: int) -> bool:
    """With no change of value recorded in the year, nothing says the property is carried at fair value."""
    entry = g.recorded("fair_value_change", y)
    return entry is None or entry["effect"] == "absent"


def property_operating_result(g: Grid, y: int) -> Val:
    """The operating result less what is not the business: the revaluation, the share of the joint ventures
    in it and the gains of sales and purchases, with depreciation added back."""
    return calc(f"property_operating_result@{y}",
                lambda ebit, da, value, ventures, gains: ebit + da - value - ventures - gains,
                g.v("ebit", y), g.v("da_total", y), *(_item(g, measure, y) for measure in ITEMS))


def net_debt_operating_result(g: Grid, y: int) -> Val:
    return calc(f"net_debt_operating_result@{y}",
                lambda debt, result: div(debt, result, "property_operating_result"),
                blocks.net_debt(g, y), property_operating_result(g, y))


def interest_cover_property(g: Grid, y: int) -> Val:
    return calc(f"interest_cover_property@{y}",
                lambda result, interest: div(result, interest, "interest_expense_debt"),
                property_operating_result(g, y), g.v("interest_expense_debt", y))


def debt_cost(g: Grid, y: int) -> Val:
    """The interest of the debt over its mean, only where the company does not print its average cost."""
    name = f"debt_cost@{y}"
    if g.recorded("average_debt_cost", y) is not None:
        return _not_meaningful(name, "average_debt_cost_printed")
    mean = g.average(f"average_total_debt@{y}", y, lambda year: _total_debt(g, year), blocks.DEBT_LINES)
    return calc(name, lambda interest, debt: div(interest, debt, "average_total_debt"),
                g.v("interest_expense_debt", y), mean)


def debt_due_3y_share(g: Grid, y: int) -> Val:
    return calc(f"debt_due_3y_share@{y}", lambda due, debt: div(due, debt, "total_debt"),
                _measure(g, "debt_due_3y", y), _total_debt(g, y))


def fair_value_share(g: Grid, y: int) -> Val:
    entry = g.recorded("fair_value_change", y)
    if entry and entry["effect"] == "absent":  # not zero: it may be below the operating result
        return missing(f"fair_value_share@{y}", "change_not_in_operating_result")
    return calc(f"fair_value_share@{y}", lambda value, profit: div(value, profit, "pretax_profit"),
                _item(g, "fair_value_change", y), g.v("pretax_profit", y))


def diluted_shares_growth(g: Grid, y: int) -> Val:
    """The mean yearly change of the recorded diluted shares, from the first recorded year to ``y``."""
    name = f"diluted_shares_growth@{y}"
    end = _measure(g, "diluted_shares", y)
    if end.value is None:
        return replace(end, name=name)
    first = min(year for year in range(min(g.years, default=y), y + 1)
                if g.recorded("diluted_shares", year) is not None or year == y)
    if first == y:
        return missing(name, f"{INSUFFICIENT_HISTORY}:needs_2_recorded_years")

    def rate(start: Decimal, last: Decimal) -> Decimal:
        return (div(last, start, "diluted_shares").ln() / (y - first)).exp() - 1

    return calc(name, rate, _measure(g, "diluted_shares", first), end,
                detail={"first_year": first, "last_year": y})


def distributions(g: Grid, y: int) -> Val:
    """What the shareholders received: the recorded figure; without it the dividends paid, unless the filer
    also tags another distribution, which would be left out, or may have had minorities in the year or at
    the close before, whose dividends the tagged cash includes."""
    name = f"distributions@{y}"
    if g.recorded("shareholder_distributions", y) is not None:
        return replace(_measure(g, "shareholder_distributions", y), name=name)
    if OTHER_DISTRIBUTIONS in g.raw.get(y, {}):
        return missing(name, f"other_distributions_tagged:{OTHER_DISTRIBUTIONS.split(':')[-1]}")
    before = _minorities(g, y - 1)
    if not no_minorities(g, y) or (before is not None and before[0] > 0):
        return missing(name, "dividends_may_hold_minorities")
    return calc(name, lambda paid: -paid, g.v("dividends_paid", y))


def payout_epra(g: Grid, y: int) -> Val:
    return calc(f"payout_epra@{y}", lambda paid, earnings: div(paid, earnings, "epra_earnings"),
                distributions(g, y), _measure(g, "epra_earnings", y))


def result_on_property(g: Grid, y: int) -> Val:
    name = f"result_on_property@{y}"
    if refused := _owner_only(g, name):
        return refused
    if _basis_not_shown(g, y):
        return missing(name, "valuation_basis_not_shown")
    return calc(name, lambda result, value: div(result, value, "investment_property"),
                property_operating_result(g, y), _average_property(g, y))


def rent_yield(g: Grid, y: int) -> Val:
    name = f"rent_yield@{y}"
    if refused := _mixed_only(g, name):
        return refused
    if _basis_not_shown(g, y):
        return missing(name, "valuation_basis_not_shown")
    return calc(name, lambda rent, value: div(rent, value, "investment_property"),
                _measure(g, "rent_result", y), _average_property(g, y))


def development_return(g: Grid, y: int) -> Val:
    """The result of development, without the sales the company calls one-off, over its mean inventory."""
    name = f"development_return@{y}"
    if refused := _mixed_only(g, name):
        return refused
    mean = g.average(f"average_development_inventory@{y}", y,
                     lambda year: _measure(g, "development_inventory", year), ())
    return calc(name, lambda result, one_off, stock: div(result - one_off, stock, "development_inventory"),
                _measure(g, "development_result", y), _item(g, "development_one_off_sales", y), mean)


def price_nav(g: Grid, y: int, m: mk.Market) -> Val:
    """The price against the net asset value. With the value per share of the company recorded for the year,
    of the same basis, holders and appraiser as its total (or with no total), it is the price over it: that
    sets one share against one share. The total over the market capitalisation mixes the shares of today with
    the value of the balance, so it is used only when there is no such figure, and kept in ``detail`` with
    both dates so the page can say what it would give."""
    total = g.recorded("nav", y)
    share = g.recorded("nav_per_share", y)
    dates = {"nav_date": g.period_end(y), "count_date": (m.shares.detail or {}).get("as_of")}
    by_total = calc(f"price_nav@{y}", lambda cap, nav: div(cap, nav, "nav"), m.cap, _measure(g, "nav", y),
                    notes=("nav_includes_minorities",) if total and total["holders"] == "all" else (),
                    detail={**{k: total[k] for k in ("basis", "appraiser", "holders")}, **dates}
                    if total else {})
    if share is None:
        return by_total
    split = m.guard == "share_count_check:jump"  # a split or bonus issue it knows of and does not adjust
    unused = [*(_differences(total, share) if total else []), *(["split"] if split else [])]
    if unused and total:  # the page says why the recorded value per share is left aside
        return replace(by_total, detail={**by_total.detail, "per_share_unused": unused})
    if split:
        return missing(f"price_nav@{y}", f"per_share_refused:{m.guard}")
    if m.shares.value is None:  # nothing says both count the same shares, or the price is one class's
        return by_total
    detail: dict[str, Any] = {**{k: share[k] for k in ("basis", "appraiser", "holders")}, **dates,
                              "per_share": True}
    per = _measure(g, "nav_per_share", y)
    if by_total.value is not None and per.value:
        implied = _measure(g, "nav", y).value / per.value
        detail |= {"total": {"value": str(by_total.value), "mark": by_total.mark, "shares": str(implied)},
                   "count": str(m.shares.value)}
    return calc(f"price_nav@{y}", lambda price, nav: div(price, nav, "nav"), m.price,
                _measure(g, "nav_per_share", y), detail=detail)


def _differences(total: dict[str, Any], share: dict[str, Any]) -> list[str]:
    """Why a value per share is another measure than its total, so not the one to set against the price; a
    value per share is the owners' of the parent, so a total with the minorities is another measure."""
    def name(entry: dict[str, Any]) -> str:
        return " ".join(str(entry["appraiser"]).split()).casefold()

    found = (("basis", total["basis"] != share["basis"]), ("appraiser", name(total) != name(share)),
             ("minorities", total["holders"] != "parent"))
    return [cause for cause, differs in found if differs]


def operating_yield(g: Grid, y: int, m: mk.Market) -> Val:
    """The operating result over the adjusted EV without the joint ventures, whose result it leaves out."""
    name = f"operating_yield@{y}"
    if refused := _owner_only(g, name):
        return refused
    return calc(name, lambda result, ev, ventures: div(result, ev - ventures, "adjusted_ev_less_associates"),
                property_operating_result(g, y), mk.adjusted_ev(g, y, m), g.v("associates_investments", y))


def _property_per_share(g: Grid, y: int) -> Val:
    """The property of the balance that the shares of the parent hold (less the recorded property of the
    minorities), over the count the company itself used, ``nav`` / ``nav_per_share``."""

    def per_share(value: Decimal, total: Decimal, share: Decimal, others: Decimal = Decimal(0)) -> Decimal:
        if value <= 0:
            raise NotMeaningful("denominator<=0:property_per_share")
        if others >= value:
            raise NotMeaningful("minority_property_not_below_property")
        return div((value - others) * share, total, "nav")

    recorded = g.recorded(MINORITY_PROPERTY, y)
    return calc(f"property_per_share@{y}", per_share, _investment_property(g, y), _measure(g, "nav", y),
                _measure(g, "nav_per_share", y),
                *([_measure(g, "minority_property", y)] if recorded else []))


def _minorities(g: Grid, y: int) -> tuple[Decimal, Decimal | None] | None:
    """The equity of the minorities and the total equity of the balance, from tagged lines only: nothing is
    taken as 0. None when the lines do not say whether there are minorities."""
    total, own, others = (g.v(line, y).value for line in ("total_equity", "equity_attrib", "minorities_bs"))
    if others is None:
        if total is None or own is None:
            return None
        others = total - own
    if total is None and own is not None:
        total = own + others
    return others, total


def no_minorities(g: Grid, y: int) -> bool:
    """Whether the accounts show that nobody but the parent has a share: a balance with none, or, where its
    lines do not say, a consolidated profit tagged the same as the attributable one. Two profits apart by
    more than rounding are a share of others whatever the close says: they may have been bought out. With no
    two profits to compare, minorities at the close before leave it unknown."""
    whole, own = g.v("net_profit", y).value, g.v("net_profit_attrib", y).value
    tagged = whole is not None and own is not None
    if tagged and not same_value(whole, own):
        return False
    held, before = _minorities(g, y), _minorities(g, y - 1)
    if not tagged and before is not None and before[0]:
        return False
    return tagged if held is None else not held[0]


def _large(minorities: tuple[Decimal, Decimal | None] | None) -> bool:
    """Too large to leave their property inside that of the shares: over ``MINORITY_LIMIT`` of the total
    equity, or with no total equity to set them against."""
    if minorities is None or not minorities[0]:
        return False
    others, total = minorities
    return total is None or total <= 0 or abs(others) > MINORITY_LIMIT * total


def _too_small(g: Grid, y: int, minorities: tuple[Decimal, Decimal | None] | None) -> bool:
    """A recorded property of the minorities far below their equity: copied at another scale."""
    taken = _measure(g, "minority_property", y).value
    return minorities is not None and taken is not None and taken < MINORITY_FLOOR * abs(minorities[0])


def _known_count(g: Grid, y: int, m: mk.Market) -> Decimal | None:
    """The count of shares of the company, or with none the diluted shares recorded."""
    known = m.shares.value
    return _measure(g, "diluted_shares", y).value if known is None else known


def _other_scale(g: Grid, y: int, m: mk.Market) -> bool:
    """``nav`` over ``nav_per_share`` is the count the company used. When it is a jump away from the count of
    shares (or, with none, from the diluted shares recorded), one of the two was copied at another scale. The
    step is that of the guard of the count; the count enters no formula."""
    total, per = _measure(g, "nav", y).value, _measure(g, "nav_per_share", y).value
    known = _known_count(g, y, m)
    if total is None or not per or not known:
        return False
    return is_jump(total / per / known)


def _positive_yield(y0: Decimal) -> Decimal:
    if y0 <= 0:
        raise NotMeaningful("yield_not_positive")
    return y0


def _paid_over_property(price: Val, per: Val, property_: Val) -> Val:
    return calc("paid_over_property",
                lambda paid, net, value: div(paid - net, value, "property_per_share"), price, per, property_)


def _implied_yield(price: Val, per: Val, property_: Val, yield_: Val) -> Val:
    def implied(paid: Decimal, net: Decimal, value: Decimal, y0: Decimal) -> Decimal:
        _positive_yield(y0)
        paid_property = 1 + div(paid - net, value, "property_per_share")
        if paid_property <= 0:  # the discount is larger than all the property
            raise NotMeaningful("price_leaves_no_property")
        return y0 / paid_property

    return calc("implied_yield", implied, price, per, property_, yield_)


def _nav_if_yield_rises(name: str, step: Decimal, per: Val, property_: Val, yield_: Val) -> Val:
    return calc(name, lambda net, value, y0: net - value * (1 - _positive_yield(y0) / (y0 + step)),
                per, property_, yield_)


def price_discount(g: Grid, y: int, m: mk.Market) -> dict[str, Any] | None:
    """What today's price discounts, for an owner that does not develop: arithmetic on the figures of the
    company and a price, never a value of the share. None for any other company. With two values that are
    not one measure there is no count of shares, and after a split the price is of other shares than the
    values: then none of the five figures is computed."""
    if g.kind.kind != "property_owner" or g.kind.also is not None:
        return None
    total, share = g.recorded("nav", y), g.recorded("nav_per_share", y)
    refused = None
    if m.guard == "share_count_check:jump":
        refused = f"per_share_refused:{m.guard}"
    elif total and share and (causes := _differences(total, share)):
        refused = f"nav_measures_differ:{','.join(causes)}"
    elif _other_scale(g, y, m):
        refused = "nav_scale_against_shares"
    recorded, minorities = g.recorded(MINORITY_PROPERTY, y), _minorities(g, y)
    if not refused and not recorded and _large(minorities):
        refused = "minority_property_not_recorded"
    elif not refused and recorded and _too_small(g, y, minorities):
        refused = "minority_property_scale"
    per, yield_ = _measure(g, "nav_per_share", y), _measure(g, "net_initial_yield", y)
    if refused:
        found = {name: missing(name, refused) for name in DISCOUNT_FIGURES}
    else:
        property_ = _property_per_share(g, y)
        found = {"paid_over_property": _paid_over_property(m.price, per, property_),
                 "implied_yield": _implied_yield(m.price, per, property_, yield_),
                 **{name: _nav_if_yield_rises(name, step, per, property_, yield_)
                    for name, step in YIELD_STEPS}}
        # as ``price_nav``: with no count of shares nothing says the price and the value per share are of
        # the same shares (several classes: the price is one class's). The count enters no formula
        if m.price.value is not None and m.shares.value is None:
            found |= {name: missing(name, m.shares.reason) for name in DISCOUNT_FIGURES[:2]}
    cells = {"nav_per_share": per, "price": m.price, "net_initial_yield": yield_, **found}
    found_block = {"balance_date": g.period_end(y),
                   "cells": {name: cell.as_dict() for name, cell in cells.items()},
                   "not_recorded": [name for name in DISCOUNT_MEASURES if not g.recorded(name, y)]}
    if not refused and not _known_count(g, y, m):
        found_block["scale_unchecked"] = True
    if not refused and recorded:
        taken, whole = _measure(g, "minority_property", y).value, _investment_property(g, y).value
        if whole and taken is not None:  # a broken anchor takes the figure away, not the table
            found_block["minorities_removed"] = {"amount": str(taken), "share": str(taken / whole),
                                                  **({"image": True} if recorded.get("image") else {})}
    if not refused and not recorded and (minorities is None or minorities[0]):
        # computed with their property inside: the table says so, with what is known of them
        others, equity = minorities or (None, None)
        found_block["minorities"] = {"amount": None if others is None else str(others),
                                     "share": None if others is None or not equity else str(others / equity)}
    return found_block


SERIES: dict[str, Callable[[Grid, int], Val]] = {f.__name__: f for f in (
    property_operating_result, net_debt_operating_result, interest_cover_property, debt_cost,
    debt_due_3y_share, fair_value_share, diluted_shares_growth, distributions, payout_epra,
    result_on_property, rent_yield, development_return)}


def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
    """The ``real_estate`` block of ``valor metrics``: the yearly series and, for the last year, what needs
    today's price, the kind, the restated balances and the results and cash that the fixed sentences of the
    report name."""
    from valor.metrics import ffo  # it reads the helpers of this module: imported here, not at the top

    last = shown[-1]
    evidence, cash, liquid = g.kind.evidence, g.v(blocks.CASH, last), blocks.liquid(g, last)
    discount = price_discount(g, last, m)
    return {**({"discount": discount} if discount else {}),
            "mixed": g.kind.also is not None,  # not which of the two is first: no figure depends on it
            # an untagged investment property is "0.0000" in the evidence: not a share of the assets
            "owned": evidence.get("owned") if INVESTMENT_PROPERTY in evidence.get("concepts", {}) else None,
            "restated": [dict(e) for e in g.events if e["id"] == RESTATED_BASIS],
            "pretax_profit": g.v("pretax_profit", last).as_dict(),
            "ebit": g.v("ebit", last).as_dict(),
            # the net debt takes off more than cash
            "liquid_investments": liquid.value is not None and liquid.value != cash.value,
            "series": {name: {str(y): fn(g, y).as_dict() for y in shown} for name, fn in SERIES.items()},
            "market": {"price_nav": price_nav(g, last, m).as_dict(),
                       "operating_yield": operating_yield(g, last, m).as_dict()},
            "ffo": ffo.block(g, shown, m)}


def recorded_figures(g: Grid, printed: Mapping[str, Mapping[str, Any]],
                     shown: list[int]) -> dict[str, dict[str, Any]]:
    """The recorded figures of the shown years as cells, by measure and year, each with its entry and what
    it says against the tags. A general company has only its debt and its leases here: nothing else of it is
    read. An at-most record has no amount of its own: its cell is a gap, never the 0 it is stored with."""
    found: dict[str, dict[str, Any]] = {}
    for y in shown:
        for measure, entry in printed.get(str(y), {}).items():
            if (g.spec.all_records or measure in blocks.GENERAL_MEASURES) and g.recorded(measure, y):
                cell = blocks.recorded(g, measure, y, "")
                left_out = blocks.unqualified(g, entry)
                if "at_most" in entry and not left_out:  # only bounded: no reader may print or quote a zero
                    cell = missing(cell.name, blocks.TOTAL_LEASES_NO_AMOUNT)
                found.setdefault(measure, {})[str(y)] = {
                    **cell.as_dict(), "entry": entry, "checks": [] if left_out else cross_checks(entry, g)}
    return found


def _ruled(cells: dict[str, Any], key: str, reason: str) -> None:
    cells[key] = _not_meaningful(key, reason).as_dict()


def rule_out(out: dict[str, Any], table: RuleOut = PROPERTY_RULE_OUT) -> None:
    """Replaces, in the answer of ``analyse``, every figure ``table`` rules out and whatever is built on one:
    the bridge and growth of the normalised FCF, their means, the windows of ROCE and ROIC, the stability of
    what is refused and every yield but the ones the table keeps (a property company: the simple one over the
    flow after leases)."""
    series = out["series"]
    for group in series:
        for name, by_year in series[group].items():
            if group == "fcf_bridge" or name in table.measures or name.startswith("fcf_normalised"):
                for year in by_year:
                    _ruled(by_year, year, table.reason)
    market = out["market"]
    groups = [*out["averages"].values(),
              *(cells for name, cells in out["stability"].items() if name in table.measures),
              *(windows for name, windows in out["fcf_cash_means"].items() if name in table.measures)]
    for name in table.measures & out["counts"].keys():
        _ruled(out["counts"], name, table.reason)
    own = market.get("own_cash")
    for block_ in (market, own) if own else (market,):
        for ratio in table.ratios:
            _ruled(block_["ratios"], ratio, table.reason)
        for key in block_["ev"] if table.evs else ():
            _ruled(block_["ev"], key, table.reason)
        for key in block_["yields"]:
            kept = table.yields_kept is not None and key.startswith(table.yields_kept) and not (
                table.yields_ruled is not None and key.startswith(table.yields_ruled))
            if not kept:
                _ruled(block_["yields"], key, table.reason)
    for cells in groups:
        for key in cells:
            _ruled(cells, key, table.reason)
    if table.evs:
        for block_ in (market, own) if own else (market,):
            for key in block_["ev"]:
                _ruled(block_["ev"], key, table.reason)
        out.pop("unread_financial_assets", None)
    out["fcf_contrast"] = None


def rule_out_lines(lines: dict[str, dict[str, Any]], table: RuleOut = PROPERTY_RULE_OUT) -> None:
    """The same rule over the lines of a latest period (``latest.comparison``): its margins, and the change of
    its EBIT, whose two amounts stay."""
    if "ebit" in lines:
        _ruled(lines["ebit"], "change", table.reason)
    for name, cells in lines.items():
        # a margin goes with the line it divides: no rule list has to name both
        if name in table.measures or name.removesuffix("_margin") in table.measures:
            for side in cells:
                _ruled(cells, side, table.reason)
