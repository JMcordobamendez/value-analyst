"""The FFO of a European property owner, computed by the engine from the profit (spec of 2026-12-27).

It is the profit of the parent's shareholders without everything that is not the year's rents, costs,
interest or tax. It is not cash, and no depreciation is added back. Every term is read from the report and
recorded from its page, or recorded as absent with its passage: a term that is needed and missing is a gap,
and no partial sum is shown. A mixed company gets the same figure with the development inside it, and no
multiple of it.
"""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor.calc import Grid, Val, calc, div, missing
from valor.metrics import market as mk
from valor.metrics import real_estate as owners
from valor.model import NOT_TAGGED, Status
from valor.printed import PrintedMeasure

# The recorded figures the profit is taken through, in the order of the table: each says by its effect
# whether the profit stands higher (taken off) or lower (put back) because of it.
TERMS = ("fair_value_change", "disposal_and_bargain_gains", "impairments", "financial_value_change",
         "tax_on_adjustments", "jv_adjustments", "minority_adjustments", "hybrid_coupon")
MARGIN = "trading_margin"
PAIR = ("trading_sales", "trading_cost")  # the other way a margin is recorded: sales less their cost
COMPANY = "company_ffo"
# a measure that is also the id of a chart line: its gap is named as the term, not as the line
NAMED_APART = ("impairments",)
YEARS_SHOWN = 5  # columns of the table, at most
# an FFO further than this from the EPRA Earnings of the report is worth a second look at what was recorded
EPRA_APART = Decimal("0.05")
# why a term is 0 without a record
MINORITIES_IN_PARENT = "ffo_minorities_in_parent"
NO_ASSOCIATES = "ffo_no_associates"
NO_TRADING = "ffo_no_trading"


def _adjustment(found: Val) -> Val:
    """What a recorded figure adds to the profit: taken off when the profit stands higher because of it."""
    return found if found.value is None else replace(found, value=Decimal(0) - found.value)


def _term(g: Grid, measure: str, y: int) -> Val:
    found = owners._item(g, measure, y)
    if measure in NAMED_APART:
        found = replace(found, name=f"ffo_{measure}@{y}")
    return _adjustment(found)


def _profit(g: Grid, y: int) -> Val:
    """The profit of the parent's shareholders; the consolidated one only where the balance shows that
    there are no others."""
    own = g.v("net_profit_attrib", y)
    held = owners._minorities(g, y)
    if own.value is None and held is not None and not held[0]:
        whole = g.v("net_profit", y)
        if whole.value is not None:
            return whole
    return own


def _value_change(g: Grid, y: int) -> Val:
    entry = g.recorded("fair_value_change", y)
    if entry and entry["effect"] == "absent":  # the property may be at cost, with its depreciation inside
        return missing(f"fair_value_change@{y}", "valuation_basis_not_shown")
    return _term(g, "fair_value_change", y)


def _zero_or_untagged(found: Val) -> bool:
    """A tagged 0, or a line the filer does not tag: never a conflict or a year with no report."""
    return found.value == 0 or (found.value is None and found.reason == NOT_TAGGED)


def _no_ventures(g: Grid, y: int) -> bool:
    """The accounts show no joint ventures: their balance is tagged 0, and the result of the year too or,
    with that not tagged, the balance of the close before (they may have been sold in the year). A recorded
    result of theirs inside the operating one says there were."""
    inside = g.recorded("jv_result_in_operating_result", y)
    if (inside and inside["effect"] != "absent") or g.v("associates_investments", y).value != 0:
        return False
    share = g.v("associates_share", y)
    if share.value is None and share.reason == NOT_TAGGED:
        return g.v("associates_investments", y - 1).value == 0
    return share.value == 0


def _ventures(g: Grid, y: int) -> Val:
    if g.recorded("jv_adjustments", y) is None and _no_ventures(g, y):
        return Val(f"jv_adjustments@{y}", Decimal(0), Status.OFFICIAL, notes=(NO_ASSOCIATES,))
    return _term(g, "jv_adjustments", y)


def _minority(g: Grid, y: int) -> Val:
    """Asked over ``real_estate.MINORITY_LIMIT`` of the total equity, and where the accounts do not say
    whether there are minorities; at or under the limit the whole adjustment is the parent's, and that is
    said with the part of the equity they hold."""
    if g.recorded("minority_adjustments", y) is None:
        held, name = owners._minorities(g, y), f"minority_adjustments@{y}"
        if owners.no_minorities(g, y):
            return Val(name, Decimal(0), Status.OFFICIAL)
        if held is not None and held[0] and not owners._large(held):
            share = (abs(held[0]) / held[1]).quantize(Decimal("0.000001"))
            return Val(name, Decimal(0), Status.OFFICIAL, notes=(f"{MINORITIES_IN_PARENT}:{share}",))
    return _term(g, "minority_adjustments", y)


def _no_buildings(g: Grid, y: int) -> bool:
    """The accounts show no buildings in inventories: a tagged 0 at the close before, and a tagged 0 or no
    figure at the close of the year."""
    return g.v("inventories", y - 1).value == 0 and _zero_or_untagged(g.v("inventories", y))


def _margin(g: Grid, y: int) -> Val:
    """The margin on the buildings sold from inventories, whole or as sales less cost: the whole of it,
    before tax and with its write-down, as the income statement has it."""
    name = f"{MARGIN}@{y}"
    whole = g.recorded(MARGIN, y)
    pair = any(g.recorded(measure, y) for measure in PAIR)
    if whole and pair:
        return missing(name, "trading_margin_twice")
    if pair:
        return calc(name, lambda sales, cost: cost - sales, *(owners._item(g, m, y) for m in PAIR))
    if not whole and _no_buildings(g, y):
        return Val(name, Decimal(0), Status.OFFICIAL, notes=(NO_TRADING,))
    return _term(g, MARGIN, y)


def _owner(g: Grid) -> bool:
    return g.kind.kind == "property_owner" and g.kind.also is None


def _year(g: Grid, y: int) -> dict[str, Val]:
    """The figures of one year, by the name of their series: the profit, what each term adds to it, the FFO
    and what stands beside it."""
    profit = _profit(g, y)
    terms = {measure: _term(g, measure, y) for measure in TERMS}
    terms |= {"fair_value_change": _value_change(g, y), "jv_adjustments": _ventures(g, y),
              "minority_adjustments": _minority(g, y)}
    if _owner(g):  # for a mixed company the buildings it sells are its development
        terms[MARGIN] = _margin(g, y)
    ffo = calc(f"ffo@{y}", lambda *parts: sum(parts, Decimal(0)), profit, *terms.values())
    epra = owners._measure(g, "epra_earnings", y)
    company = owners._measure(g, COMPANY, y)

    def less(name: str, ours: Val, theirs: Val) -> Val:
        return calc(f"{name}@{y}", lambda a, b: a - b, ours, theirs)

    def share(name: str, theirs: Val, what: str) -> Val:  # no percentage on a base of 0 or below
        return calc(f"{name}@{y}", lambda a, b: div(a - b, b, what), ffo, theirs)

    return {
        "profit": profit, **terms, "ffo": ffo,
        "ffo_per_share": calc(f"ffo_per_share@{y}", lambda a, n: div(a, n, "diluted_shares"), ffo,
                              owners._measure(g, "diluted_shares", y)),
        # the tax expense of the year that the adjustments did not take out
        "ffo_tax_inside": calc(f"ffo_tax_inside@{y}", lambda tax, added: tax - added,
                               g.v("income_tax", y), terms["tax_on_adjustments"]),
        "epra_earnings": epra, "vs_epra": less("vs_epra", ffo, epra),
        "vs_epra_pct": share("vs_epra_pct", epra, "epra_earnings"),
        COMPANY: company, "vs_company": less("vs_company", ffo, company),
        "vs_company_pct": share("vs_company_pct", company, COMPANY),
        "company_over_epra": less("company_over_epra", company, epra),
    }


def _multiples(g: Grid, y: int, m: mk.Market, ffo: Val) -> dict[str, Val]:
    """Price and payout over the FFO of the last year, with today's price; only where it is positive."""

    def over(name: str, amount: Val) -> Val:
        return calc(name, lambda a, b: div(a, b, "ffo_calculated"), amount, ffo)

    paid = owners.distributions(g, y)
    return {"price_ffo": over("price_ffo", m.cap), "payout_ffo": over("payout_ffo", paid)}


def _columns(shown: list[int], complete: Callable[[int], bool]) -> tuple[list[int], list[int]]:
    """The years of the table (the two last always, and before them the nearest ones with every term, up to
    ``YEARS_SHOWN``) and the years left out between them."""
    chosen = shown[-2:]
    for y in reversed(shown[:-2]):
        if len(chosen) < YEARS_SHOWN and complete(y):
            chosen = [y, *chosen]
    return chosen, [y for y in shown if chosen[0] < y < chosen[-1] and y not in chosen]


def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
    """``real_estate.ffo`` of ``valor metrics``: every figure by year, the years its table takes and, for an
    owner that does not develop, the multiples of the last year."""
    by_year = {y: _year(g, y) for y in shown}
    years, skipped = _columns(shown, lambda y: by_year[y]["ffo"].value is not None)
    market = _multiples(g, shown[-1], m, by_year[shown[-1]]["ffo"]) if _owner(g) else {}
    return {"years": [str(y) for y in years], "skipped": skipped,
            "series": {name: {str(y): by_year[y][name].as_dict() for y in shown}
                       for name in by_year[shown[-1]]},
            "market": {name: found.as_dict() for name, found in market.items()}}


def epra_warnings(block: dict[str, Any]) -> list[str]:
    """For the warnings of ``valor metrics``: the years an owner's FFO is far from the EPRA Earnings. None
    for a company that also develops, whose figure holds its development."""
    if block["mixed"]:
        return []
    return [f"{year}: the FFO computed is {abs(cell['value']) * 100:.1f} % "
            f"{'over' if cell['value'] > 0 else 'under'} the EPRA Earnings of the report: check the sign and "
            "the year of each recorded term, and that no figure is recorded twice; a difference that stands "
            "is often the coupon of the hybrids"
            for year, cell in block["ffo"]["series"]["vs_epra_pct"].items()
            if cell["value"] is not None and abs(cell["value"]) > EPRA_APART]


def entry_warnings(entry: PrintedMeasure, recorded: Sequence[PrintedMeasure], g: Grid) -> list[str]:
    """What looks wrong in a term just recorded, as sentences; nothing is refused. ``recorded`` are the
    measures in force of the company and ``g`` its tagged accounts."""
    adjustments = (*TERMS, MARGIN, *PAIR)
    if entry.measure not in adjustments or entry.value is None:
        return []
    year, pages, found = entry.fiscal_year, {part.page for part in entry.printed}, []
    for other in recorded:
        if (other.fiscal_year == year and other.measure in adjustments and other.measure != entry.measure
                and other.pdf_sha256 == entry.pdf_sha256 and other.value is not None
                and abs(other.value) == abs(entry.value)
                and (shared := pages & {part.page for part in other.printed})):
            found.append(f"the same amount on page {min(shared)} is already recorded as `{other.measure}` of "
                         f"{year} (id {other.id}): a line of the report counts once; if it is the same line, "
                         "remove the one that is over")
    if entry.measure == "minority_adjustments" and owners.no_minorities(g, year):
        found.append(f"the accounts show no minorities in {year}: record `minority_adjustments` with "
                     "`--effect absent` unless the report prints a part of theirs")
    return found
