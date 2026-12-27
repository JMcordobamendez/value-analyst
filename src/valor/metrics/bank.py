"""The figures of a bank (spec of banks, D). One formula each.

A figure comes from its record (``valor printed-measure``, a figure of the group) or else from its tag
(``company.detail["bank"]``). Without either it is a gap, never a zero, and two tags that disagree count as
neither. ``customer_loans`` is never read from a tag: the tag holds bonds at some banks."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor import banktags
from valor.breaks import PERIMETER
from valor.calc import Grid, Val, calc, div, missing
from valor.metrics import blocks, equity
from valor.model import Status
from valor.printed import place_amounts, unquantified_places

FOR_SALE_GAP = "bank_business_for_sale"
CONFLICT_GAP = "bank_tag_conflict"
NO_TAG_GAP = "bank_tag_missing"
SIGN_GAP = "bank_tag_sign"
AT_LEAST = "bank_charges_at_least"  # notes: a charge with no amount, or no place, is not inside the sum
AT_MOST = "bank_charges_at_most"
TOLD_APART = "bank_charges_not_added"
CHARGED_TO_RATIO = ("in_income", "separate", "in_tax")  # added to the costs; in_costs are already inside
# where a charge with no amount would move each ratio: up the one with charges, down the one without them
RAISES_THE_RATIO = frozenset({*CHARGED_TO_RATIO, "unknown"})
LOWERS_IT_WITHOUT = frozenset({"in_costs", "in_income"})
# netted in income, or maybe: added to costs and income alike, it moves a ratio towards 1 and not always up
MAY_BE_NETTED = frozenset({"in_income", "unknown"})
FOR_SALE_SHARE = Decimal("0.01")
# tags of a charge, added or taken out with their sign: below zero it cannot be told what the filing means
CHARGES_TAGS = frozenset({"loan_impairment", "administrative_expense", "depreciation"})


def _tag(g: Grid, key: str, y: int) -> Val:
    """The tagged figure ``key`` of ``banktags.TAGS``."""
    name = f"{key}@{y}"
    figures = g.raw.get(y, {})
    present = [c for c in banktags.TAGS[key] if c in figures]
    if not present:
        return missing(name, f"{NO_TAG_GAP}:{key}")
    read = present
    if key not in ("loan_impairment", "insurance_liabilities"):
        read = present[:1]
    if any(figures[c] == banktags.CONFLICT for c in read):
        return missing(name, f"{CONFLICT_GAP}:{key}")
    values = [Decimal(figures[c]) for c in read]
    if key == "loan_impairment":
        if len(set(values)) > 1:
            return missing(name, f"{CONFLICT_GAP}:{key}")
    if key in CHARGES_TAGS and values[0] < 0:  # a net release, or an expense tagged the wrong way round
        return missing(name, f"{SIGN_GAP}:{key}")
    return Val(name, max(values), Status.OFFICIAL, inputs=(name,))


def figure(g: Grid, measure: str, y: int) -> Val:
    """The record of ``measure``, else its tag, else a gap."""
    if g.recorded(measure, y) is not None:
        return blocks.recorded(g, measure, y, "")
    if measure in ("net_interest_income", "gross_income", "loan_impairment", "insurance_liabilities"):
        found = _tag(g, measure, y)
        if found.value is not None or not found.reason.startswith(NO_TAG_GAP):
            return found
    name = f"{measure}@{y}"
    if measure == "customer_loans":
        return missing(name, "customer_loans_not_answered")
    return missing(name, f"measure_not_recorded:{measure}")


def deposits(g: Grid, y: int) -> Val:
    return _tag(g, "deposits", y)


def operating_costs(g: Grid, y: int) -> Val:
    """The record, else the administrative expenses and the depreciation the filing tags, both."""
    if g.recorded("operating_costs", y) is not None:
        return figure(g, "operating_costs", y)
    admin, depreciation = _tag(g, "administrative_expense", y), _tag(g, "depreciation", y)
    if admin.value is None or depreciation.value is None:
        gap = admin if admin.value is None else depreciation
        if gap.reason.startswith(NO_TAG_GAP):
            return missing(f"operating_costs@{y}", "measure_not_recorded:operating_costs")
        return replace(gap, name=f"operating_costs@{y}")
    return calc(f"operating_costs@{y}", lambda a, d: a + d, admin, depreciation)


def _for_sale(g: Grid, y: int) -> str | None:
    """Why no income of the continuing business is put over an average balance in ``y``."""
    figures = g.raw.get(y, {})
    for key in ("held_for_sale", "discontinued"):
        concept = banktags.TAGS[key][0]
        if figures.get(concept) == banktags.CONFLICT:
            return f"{CONFLICT_GAP}:{key}"
    if Decimal(figures.get(banktags.TAGS["discontinued"][0], 0)) != 0:
        return FOR_SALE_GAP
    held = Decimal(figures.get(banktags.TAGS["held_for_sale"][0], 0))
    assets = g.v("total_assets", y).value
    if held and (assets is None or held > assets * FOR_SALE_SHARE):
        return FOR_SALE_GAP
    return None


def tangible_equity(g: Grid, y: int) -> Val:
    """Above zero or nothing: no return or leverage is measured on a negative book."""
    found = equity.tangible_equity(g, y)
    if found.value is not None and found.value <= 0:
        return replace(found, value=None, status=Status.NOT_MEANINGFUL,
                       reason="denominator<=0:tangible_equity")
    return found


def _mean(g: Grid, name: str, y: int, series: Callable[[Grid, int], Val], lines: tuple[str, ...]) -> Val:
    return g.average(f"{name}@{y}", y, lambda year: series(g, year), lines)


def _assets(g: Grid, y: int) -> Val:
    return g.v("total_assets", y)


def rote(g: Grid, y: int) -> Val:
    return calc(f"rote@{y}", lambda profit, book: div(profit, book, "tangible_equity"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "tangible_equity", y, tangible_equity, ("total_equity",)))


def return_on_assets(g: Grid, y: int) -> Val:
    return calc(f"return_on_assets@{y}", lambda profit, assets: div(profit, assets, "total_assets"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "total_assets", y, _assets, ("total_assets",)))


def asset_leverage(g: Grid, y: int) -> Val:
    return calc(f"asset_leverage@{y}", lambda assets, book: div(assets, book, "tangible_equity"),
                _mean(g, "total_assets", y, _assets, ("total_assets",)),
                _mean(g, "tangible_equity", y, tangible_equity, ("total_equity",)))


def tbv_growth_with_dividends(g: Grid, y: int) -> Val:
    name = f"tbv_growth_with_dividends@{y}"
    # a merger leaves a figure per share comparable (spec of banks, G); a restatement of the equity does not
    reason = g.crossed(y - 1, y, ("tbv_per_share",))
    restated = g.crossed(y - 1, y, ("total_equity",))
    if restated and not restated.startswith(f"accounting_break_{PERIMETER}:"):
        reason = reason or restated
    if reason:
        return missing(name, reason)

    def growth(now: Decimal, before: Decimal, paid: Decimal, shares: Decimal) -> Decimal:
        return div(now + div(paid, shares, "shares_outstanding"), before, "tbv_per_share") - 1

    return calc(name, growth, equity.tbv_per_share(g, y), equity.tbv_per_share(g, y - 1),
                equity.dividends(g, y), blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP))


def net_interest_on_assets(g: Grid, y: int) -> Val:
    name = f"net_interest_on_assets@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    return calc(name, lambda income, assets: div(income, assets, "total_assets"),
                figure(g, "net_interest_income", y),
                _mean(g, "total_assets", y, _assets, ("total_assets", "net_interest_income")))


def cost_of_risk(g: Grid, y: int) -> Val:
    name = f"cost_of_risk@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    loans = _mean(g, "customer_loans", y, lambda g_, year: figure(g_, "customer_loans", year),
                  ("cost_of_risk", "loan_impairment"))
    return calc(name, lambda losses, mean: div(losses, mean, "customer_loans"),
                figure(g, "loan_impairment", y), loans)


def losses_over_margin(g: Grid, y: int) -> Val:
    return calc(f"losses_over_margin@{y}",
                lambda losses, gross, costs: div(losses, gross - costs, "margin_before_losses"),
                figure(g, "loan_impairment", y), figure(g, "gross_income", y), operating_costs(g, y))


def _entry(g: Grid, measure: str, y: int) -> dict[str, Any] | None:
    """The record of ``measure`` to read more than its figure from: None for one without its perimeter, which
    is no figure (``blocks.unqualified``)."""
    entry = g.recorded(measure, y)
    return None if entry is None or blocks.unqualified(g, entry) else entry


def _charges(g: Grid, y: int) -> tuple[Val, dict[str, Decimal], frozenset[str]]:
    """The record of the levies (or its gap), its amounts by place and the places with no amount."""
    found = figure(g, "regulatory_charges", y)
    entry = _entry(g, "regulatory_charges", y)
    if entry is None:
        return found, {}, frozenset()
    return found, place_amounts(entry), unquantified_places(entry)


def _with_notes(value: Val, *notes: str) -> Val:
    return value if value.value is None else replace(value, notes=(*value.notes, *notes))


def efficiency(g: Grid, y: int) -> Val:
    """Costs and levies over gross income, wherever each levy was booked."""
    record, by_place, unquantified = _charges(g, y)
    # a refund that may belong to the sum and is not in it: «al menos» would be on the wrong side
    parts = (_entry(g, "regulatory_charges", y) or {}).get("printed", ())
    if any(p.get("subtracted") and p.get("place") == "unknown" for p in parts):
        return missing(f"efficiency@{y}", "refund_place_unknown")
    income = by_place.get("in_income", Decimal(0))
    added = sum((by_place.get(p, Decimal(0)) for p in CHARGED_TO_RATIO), Decimal(0))
    value = calc(f"efficiency@{y}",
                 lambda costs, gross, _: div(costs + added, gross + income, "gross_income"),
                 operating_costs(g, y), figure(g, "gross_income", y), record)
    # with costs over the gross income such a charge lowers the ratio: neither «al menos» nor «como mucho»
    netted = unquantified & MAY_BE_NETTED or "unknown" in by_place
    if value.value is not None and value.value > 1 and netted:
        return missing(value.name, "charge_bound_unknown")
    notes = [AT_LEAST] if unquantified & RAISES_THE_RATIO or "unknown" in by_place else []
    if {"in_equity", "unknown"} & by_place.keys():
        notes.append(TOLD_APART)
    return _with_notes(value, *notes)


def efficiency_without_charges(g: Grid, y: int) -> Val:
    name = f"efficiency_without_charges@{y}"
    record, by_place, unquantified = _charges(g, y)
    if "unknown" in by_place or "unknown" in unquantified:
        return missing(name, "charge_place_unknown")
    inside, income = by_place.get("in_costs", Decimal(0)), by_place.get("in_income", Decimal(0))
    costs = operating_costs(g, y)
    if costs.value is not None and inside >= costs.value > 0:  # the record or its place is wrong
        return missing(name, "charges_over_costs")
    value = calc(name, lambda costs, gross, _: div(costs - inside, gross + income, "gross_income"),
                 costs, figure(g, "gross_income", y), record)
    return _with_notes(value, *([AT_MOST] if unquantified & LOWERS_IT_WITHOUT else []))


def loans_to_deposits(g: Grid, y: int) -> Val:
    return calc(f"loans_to_deposits@{y}", lambda loans, held: div(loans, held, "deposits"),
                figure(g, "customer_loans", y), deposits(g, y))


def payout(g: Grid, y: int) -> Val:
    return equity.payout(g, y)


# Task 4c adds bad loans, capital, the crosses and ``block()`` here.


# name -> formula, in the order of the tables
SERIES: dict[str, Callable[[Grid, int], Val]] = {
    "tangible_equity": tangible_equity, "tbv_per_share": equity.tbv_per_share, "rote": rote,
    "return_on_assets": return_on_assets, "asset_leverage": asset_leverage,
    "net_interest_on_assets": net_interest_on_assets, "efficiency": efficiency,
    "efficiency_without_charges": efficiency_without_charges, "cost_of_risk": cost_of_risk,
    "losses_over_margin": losses_over_margin, "loans_to_deposits": loans_to_deposits,
    "tbv_growth_with_dividends": tbv_growth_with_dividends, "payout": payout,
}


def series(g: Grid, years: list[int]) -> dict[str, dict[str, Val]]:
    return {name: {str(y): formula(g, y) for y in years} for name, formula in SERIES.items()}
