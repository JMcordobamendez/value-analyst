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
from valor.metrics import market as mk
from valor.model import Status
from valor.printed import half_unit, place_amounts, unquantified_places

FOR_SALE_GAP = "bank_business_for_sale"
CONFLICT_GAP = "bank_tag_conflict"
NO_TAG_GAP = "bank_tag_missing"
SIGN_GAP = "bank_tag_sign"
NO_AVERAGE_GAP = "no_average"  # the two balances are there and cannot be averaged
CUTS = ("accounting_break_", "first_year_of_standard", "restated_basis")
AT_LEAST = "bank_charges_at_least"  # notes: a charge with no amount, or no place, is not inside the sum
AT_MOST = "bank_charges_at_most"
TOLD_APART = "bank_charges_not_added"
TWO_PERIMETERS = "bank_two_perimeters"  # a note: prudential capital over the accounting balance
REFUND_APART = "bank_refunds_not_added"
UNCHECKED = "bank_ratio_unchecked"  # the published ratio, with no two amounts to check it against
COMPUTED = "bank_coverage_computed"  # a coverage of ours, not of the bank
BASE_CHANGED = "bank_base_changed"  # over another base, or other capital rules, than the year before
RULES_CHANGED = "bank_rules_changed"
NET_RELEASE = "bank_net_release"  # impairment below zero: more was released than provided
ACROSS_PERIMETER = "bank_across_perimeter"  # a note: a merger, a purchase or a sale in the year
CHARGED_TO_RATIO = ("in_income", "separate", "in_tax")  # added to the costs; in_costs are already inside
# where a charge with no amount would move each ratio: up the one with charges, down the one without them
RAISES_THE_RATIO = frozenset({*CHARGED_TO_RATIO, "unknown"})
LOWERS_IT_WITHOUT = frozenset({"in_costs", "in_income"})
# netted in income, or maybe: added to costs and income alike, it moves a ratio towards 1 and not always up
MAY_BE_NETTED = frozenset({"in_income", "unknown"})
FOR_SALE_SHARE = Decimal("0.01")
# tags of a cost, added up with their sign: below zero it cannot be told what the filing means. Impairment
# is not one: below zero it is a net release, as its record is (``blocks.against_tag``)
CHARGES_TAGS = frozenset({"administrative_expense", "depreciation"})


def _tag(g: Grid, key: str, y: int) -> Val:
    """The tagged figure ``key`` of ``banktags.TAGS``."""
    name = f"{key}@{y}"
    figures = g.raw.get(y, {})
    present = [c for c in banktags.TAGS[key] if c in figures]
    note = figures.get(f"{banktags.NOTE}{key}")
    if not present:
        if note == banktags.OTHER_CLOSE:  # the filing tags it, to another day than the balance sheet's
            return missing(name, banktags.OTHER_CLOSE)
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
    if key == "insurance_liabilities" and min(values) < 0:  # a liability is never below zero
        return missing(name, f"{SIGN_GAP}:{key}")
    if key in CHARGES_TAGS and values[0] < 0:  # a net release, or an expense tagged the wrong way round
        return missing(name, f"{SIGN_GAP}:{key}")
    notes = (banktags.PART_ONLY,) if note == banktags.PART_ONLY else ()
    if key == "loan_impairment" and values[0] < 0:
        notes = (*notes, NET_RELEASE)
    return Val(name, max(values), Status.OFFICIAL, inputs=(name,), notes=notes)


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


def tag(g: Grid, measure: str, y: int) -> Val:
    """The tag of ``measure`` alone, whatever is recorded."""
    return _tag(g, measure, y)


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
    for key, year in (("held_for_sale", y - 1), ("held_for_sale", y), ("discontinued", y)):
        concept = banktags.TAGS[key][0]
        figures = g.raw.get(year, {})
        if figures.get(concept) == banktags.CONFLICT:
            return f"{CONFLICT_GAP}:{key}"
    if Decimal(figures.get(banktags.TAGS["discontinued"][0], 0)) != 0:
        return FOR_SALE_GAP
    for year in (y - 1, y):  # an average has two ends
        held = Decimal(g.raw.get(year, {}).get(banktags.TAGS["held_for_sale"][0], 0))
        assets = g.v("total_assets", year).value
        if held and assets is None and year < y:  # say what is missing: nothing is known to be large
            return f"missing_input:total_assets@{year}({g.v('total_assets', year).reason})"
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


def _over(name: str, fn: Callable[..., Decimal], *inputs: Val) -> Val:
    """``calc`` for a ratio over an average: an average that a change of the accounts forbids is said as
    such, not as a balance that is missing."""
    for mean in inputs:
        if mean.value is None and (mean.reason or "").startswith(CUTS):
            return missing(name, f"{NO_AVERAGE_GAP}:{mean.reason}")
    return calc(name, fn, *inputs)


def _assets(g: Grid, y: int) -> Val:
    return g.v("total_assets", y)


def rote(g: Grid, y: int) -> Val:
    return _over(f"rote@{y}", lambda profit, book: div(profit, book, "tangible_equity"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "tangible_equity", y, tangible_equity, ("total_equity",)))


def return_on_assets(g: Grid, y: int) -> Val:
    return _over(f"return_on_assets@{y}", lambda profit, assets: div(profit, assets, "total_assets"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, "total_assets", y, _assets, ("total_assets",)))


def asset_leverage(g: Grid, y: int) -> Val:
    return _over(f"asset_leverage@{y}", lambda assets, book: div(assets, book, "tangible_equity"),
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

    def growth(_: Decimal, __: Decimal, now: Decimal, before: Decimal, paid: Decimal,
               shares: Decimal) -> Decimal:
        return div(now + div(paid, shares, "shares_outstanding"), before, "tbv_per_share") - 1

    # a book at or below zero grows by no percentage: the two tangible equities say so before anything else
    value = calc(name, growth, tangible_equity(g, y), tangible_equity(g, y - 1),
                 equity.tbv_per_share(g, y), equity.tbv_per_share(g, y - 1),
                 equity.dividends(g, y), blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP))
    # the figure stays (spec of banks, G), and says that the company of the two ends is not the same
    return _with_notes(value, *([ACROSS_PERIMETER] if restated else []))


def net_interest_on_assets(g: Grid, y: int) -> Val:
    name = f"net_interest_on_assets@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    return _over(name, lambda income, assets: div(income, assets, "total_assets"),
                 figure(g, "net_interest_income", y),
                 _mean(g, "total_assets", y, _assets, ("total_assets",)))


def cost_of_risk(g: Grid, y: int) -> Val:
    name = f"cost_of_risk@{y}"
    if reason := _for_sale(g, y):
        return missing(name, reason)
    loans = _mean(g, "customer_loans", y, lambda g_, year: figure(g_, "customer_loans", year),
                  ("cost_of_risk", "loan_impairment"))
    return _over(name, lambda losses, mean: div(losses, mean, "customer_loans"),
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
    # what is left out of the ratio is told, with an amount or without one: a charge or a refund
    apart = [p for p in parts if p.get("place") == "in_equity"  # with no place and no amount: «al menos»
             or p.get("place") == "unknown" and p.get("figure")]
    if any(not p.get("subtracted") for p in apart):
        notes.append(TOLD_APART)
    if any(p.get("subtracted") for p in apart):
        notes.append(REFUND_APART)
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


def _qualifiers(g: Grid, y: int, measures: tuple[str, ...], keys: tuple[str, ...]) -> bool:
    """Whether the records there are of ``measures`` in ``y`` agree on the qualifiers ``keys``."""
    said = {tuple((entry.get("qualifiers") or {}).get(k) for k in keys)
            for m in measures if (entry := _entry(g, m, y)) is not None}
    return len(said) <= 1


def _agree(g: Grid, y: int, ratio: str, part: str, whole: str) -> bool:
    """Whether the printed ratio and the division of its two printed amounts can be the same figure, given the
    rounding of the three. True when one of them is not recorded: there is nothing to check."""
    entries = [_entry(g, m, y) for m in (ratio, part, whole)]
    if any(e is None for e in entries):
        return True
    r, a, b = (Decimal(e["value"]) for e in entries)
    dr, da, db = (half_unit(e) for e in entries)
    if b - db <= 0:
        return False
    return (a - da) / (b + db) <= r + dr and (a + da) / (b - db) >= r - dr


def bad_loan_ratio(g: Grid, y: int) -> Val:
    name = f"bad_loan_ratio@{y}"
    if not _qualifiers(g, y, ("bad_loan_ratio", "bad_loans", "bad_loan_base"), ("base",)):
        return missing(name, "bad_loan_bases_differ")
    if not _agree(g, y, "bad_loan_ratio", "bad_loans", "bad_loan_base"):
        return missing(name, "bad_loans_disagree")
    return replace(figure(g, "bad_loan_ratio", y), name=name)


def bad_loans(g: Grid, y: int) -> Val:
    ratio = bad_loan_ratio(g, y)
    if ratio.reason in ("bad_loan_bases_differ", "bad_loans_disagree"):
        return missing(f"bad_loans@{y}", ratio.reason)
    return figure(g, "bad_loans", y)


def _provisions_agree(g: Grid, y: int) -> bool:
    return _agree(g, y, "coverage_printed", "credit_provisions", "bad_loans")


COVERED = ("bad_loans", "credit_provisions", "coverage_printed")


def _coverage_gap(g: Grid, y: int) -> str | None:
    """Why the provisions and the bad loans of ``y`` cannot be set one against the other: each record of the
    three says its base, the same one, and the figures agree."""
    entries = {m: entry for m in COVERED if (entry := _entry(g, m, y)) is not None}
    if not entries.keys() - {"bad_loans"}:
        return None
    bases = [(entry.get("qualifiers") or {}).get("base") for entry in entries.values()]
    if None in bases:
        return "coverage_base_missing"
    if len(set(bases)) > 1:
        return "coverage_bases_differ"
    return None if _provisions_agree(g, y) else "coverage_disagrees"


def coverage(g: Grid, y: int) -> Val:
    """The printed one, or else that of the two amounts, which says that it is ours."""
    name = f"coverage@{y}"
    if reason := _coverage_gap(g, y):
        return missing(name, reason)
    if g.recorded("coverage_printed", y) is not None:
        return replace(figure(g, "coverage_printed", y), name=name)
    return calc(name, lambda held, bad: div(held, bad, "bad_loans"), figure(g, "credit_provisions", y),
                bad_loans(g, y), notes=[COMPUTED])


def credit_provisions(g: Grid, y: int) -> Val:
    if reason := _coverage_gap(g, y):
        return missing(f"credit_provisions@{y}", reason)
    return figure(g, "credit_provisions", y)


def uncovered_bad_loans(g: Grid, y: int) -> Val:
    def uncovered(bad: Decimal, provisions: Decimal, foreclosed: Decimal, book: Decimal) -> Decimal:
        return div(bad - provisions + foreclosed, book, "tangible_equity")

    return calc(f"uncovered_bad_loans@{y}", uncovered, bad_loans(g, y), credit_provisions(g, y),
                figure(g, "foreclosed_net", y), tangible_equity(g, y))


CAPITAL = ("cet1_capital", "risk_weighted_assets", "cet1_ratio_printed")


def _cet1_gap(g: Grid, y: int) -> str | None:
    """Why the capital and the weighted assets of ``y`` cannot be read: no ratio over either of them."""
    if not _qualifiers(g, y, CAPITAL, ("rules", "as_of")):
        return "cet1_bases_differ"
    return None if _agree(g, y, "cet1_ratio_printed", "cet1_capital", "risk_weighted_assets") \
        else "cet1_disagrees"


def _capital(g: Grid, measure: str, y: int) -> Val:
    if reason := _cet1_gap(g, y):
        return missing(f"{measure}@{y}", reason)
    return figure(g, measure, y)


def cet1_ratio(g: Grid, y: int) -> Val:
    """That of the two amounts; with one of them missing, the published one, which says it is unchecked."""
    name = f"cet1_ratio@{y}"
    if reason := _cet1_gap(g, y):
        return missing(name, reason)
    capital, rwa = figure(g, "cet1_capital", y), figure(g, "risk_weighted_assets", y)
    if None in (capital.value, rwa.value) and g.recorded("cet1_ratio_printed", y) is not None:
        printed = figure(g, "cet1_ratio_printed", y)
        return _with_notes(replace(printed, name=name), UNCHECKED)
    return calc(name, lambda capital, rwa: div(capital, rwa, "risk_weighted_assets"), capital, rwa)


def cet1_headroom(g: Grid, y: int) -> Val:
    """In points over the requirement."""
    return calc(f"cet1_headroom@{y}", lambda ratio, required: ratio - required, cet1_ratio(g, y),
                figure(g, "cet1_requirement", y))


def cet1_headroom_amount(g: Grid, y: int) -> Val:
    return calc(f"cet1_headroom_amount@{y}", lambda headroom, rwa: headroom * rwa, cet1_headroom(g, y),
                _capital(g, "risk_weighted_assets", y))


def rwa_density(g: Grid, y: int) -> Val:
    return calc(f"rwa_density@{y}", lambda rwa, assets: div(rwa, assets, "total_assets"),
                _capital(g, "risk_weighted_assets", y), _assets(g, y), notes=[TWO_PERIMETERS])


def loans_to_deposits(g: Grid, y: int) -> Val:
    return calc(f"loans_to_deposits@{y}", lambda loans, held: div(loans, held, "deposits"),
                figure(g, "customer_loans", y), deposits(g, y))


def bond_gap(g: Grid, y: int) -> Val:
    return calc(f"bond_gap@{y}", lambda fair, book, capital: div(fair - book, capital, "cet1_capital"),
                figure(g, "bonds_fair_value", y), figure(g, "bonds_book", y), _capital(g, "cet1_capital", y))


def payout(g: Grid, y: int) -> Val:
    return equity.payout(g, y)


def lcr(g: Grid, y: int) -> Val:
    return figure(g, "lcr", y)


# name -> formula, in the order of the tables
SERIES: dict[str, Callable[[Grid, int], Val]] = {
    "tangible_equity": tangible_equity, "tbv_per_share": equity.tbv_per_share, "rote": rote,
    "return_on_assets": return_on_assets, "asset_leverage": asset_leverage,
    "net_interest_on_assets": net_interest_on_assets, "efficiency": efficiency,
    "efficiency_without_charges": efficiency_without_charges, "cost_of_risk": cost_of_risk,
    "losses_over_margin": losses_over_margin, "bad_loan_ratio": bad_loan_ratio, "coverage": coverage,
    "uncovered_bad_loans": uncovered_bad_loans, "cet1_ratio": cet1_ratio, "cet1_headroom": cet1_headroom,
    "cet1_headroom_amount": cet1_headroom_amount, "rwa_density": rwa_density, "lcr": lcr,
    "loans_to_deposits": loans_to_deposits, "bond_gap": bond_gap,
    "tbv_growth_with_dividends": tbv_growth_with_dividends, "payout": payout,
}


def _said(g: Grid, measures: tuple[str, ...], y: int, key: str) -> str | None:
    """The qualifier ``key`` of the records of ``measures``: None where none says it or two say otherwise."""
    said = {value for m in measures
            if (value := ((_entry(g, m, y) or {}).get("qualifiers") or {}).get(key)) is not None}
    return said.pop() if len(said) == 1 else None


BAD_LOANS = ("bad_loan_ratio", "bad_loans", "bad_loan_base")
# the qualifier that may change from a year to the next, where it is said, what it moves and the note
CHANGES = (
    (BAD_LOANS, "base", ("bad_loan_ratio", "coverage", "uncovered_bad_loans"), BASE_CHANGED),
    (CAPITAL, "rules", ("cet1_ratio", "cet1_headroom", "cet1_headroom_amount", "rwa_density", "bond_gap"),
     RULES_CHANGED))


def _changed(g: Grid, measures: tuple[str, ...], y: int, key: str) -> bool:
    """Whether ``y`` says another ``key`` than the last year before it that says one."""
    now = _said(g, measures, y, key)
    before = next((said for year in range(y - 1, g.first_year - 1, -1)
                   if (said := _said(g, measures, year, key)) is not None), None)
    return None not in (now, before) and now != before


def series(g: Grid, years: list[int]) -> dict[str, dict[str, Val]]:
    out = {name: {str(y): formula(g, y) for y in years} for name, formula in SERIES.items()}
    for measures, key, moved, note in CHANGES:
        for y in years:
            if _changed(g, measures, y, key):
                for name in moved:
                    out[name][str(y)] = _with_notes(out[name][str(y)], note)
    return out


def _worst_cost_of_risk(g: Grid, shown: list[int]) -> dict[str, str | None]:
    """The year of the highest cost of risk among those that compare with the last one, how many those are,
    and the first of them when a change (a merger, a standard) leaves older years out."""
    compared: list[tuple[Decimal, int]] = []
    cut = False
    for y in shown:
        if g.crossed(y, shown[-1], ("cost_of_risk", "loan_impairment")):
            cut = True
            continue
        if (value := cost_of_risk(g, y).value) is not None:
            compared.append((value, y))
    if not compared:
        return {"year": None, "since": None, "years": None}
    return {"year": str(max(compared)[1]), "since": str(compared[0][1]) if cut else None,
            "years": str(len(compared))}


def _sentence_facts(g: Grid, y: int) -> dict[str, Any]:
    """What the fixed sentences of the report need of the last year and no series says."""
    figures = g.raw.get(y, {})

    def tagged_amount(key: str) -> str | None:
        value = figures.get(banktags.TAGS[key][0])
        return None if value in (None, banktags.CONFLICT) else value

    held, assets = tagged_amount("held_for_sale"), g.v("total_assets", y)
    tag = _tag(g, "held_for_sale", y)
    if tag.value is None:  # no tag means nothing held (ruling 4 of the plan); any other gap, unknown
        unknown = None if tag.reason.startswith(NO_TAG_GAP) else tag.reason
    else:
        unknown = f"missing_input:total_assets@{y}({assets.reason})" if tag.value and assets.value is None \
            else None
    in_equity, hedges = _charges(g, y)[1].get("in_equity"), _entry(g, "bond_hedges", y)
    return {"compares_years": g.crossed(y - 1, y, ("efficiency", "bonds_book")) is None,
            "discontinued": tagged_amount("discontinued"),
            "held_over_limit": None if unknown else bool(
                held and Decimal(held) > (assets.value or 0) * FOR_SALE_SHARE),
            "held_over_limit_reason": unknown,
            "coverage": (None if coverage(g, y).value is None
                         else "computed" if COMPUTED in coverage(g, y).notes else "published"),
            "equity_charges": str(in_equity) if in_equity is not None and in_equity > 0 else None,
            "rules": _said(g, CAPITAL, y, "rules"),
            "average": _said(g, ("lcr",), y, "average"),
            "base": _said(g, BAD_LOANS, y, "base"),
            "capital_date": _said(g, CAPITAL, y, "as_of"),
            "hedges": hedges is not None and hedges["effect"] != "absent"}


def _base_said(g: Grid, prefix: str, measures: tuple[str, ...], y: int, key: str) -> str | None:
    """What the records say a series is measured on; nothing of the coverage where there is none."""
    return None if prefix == "coverage" and coverage(g, y).value is None else _said(g, measures, y, key)


def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
    """The ``bank`` block of ``valor metrics``: the yearly series, the two figures at today's price and what
    the fixed sentences of the report ask."""
    last = shown[-1]
    return {"series": {name: {year: value.as_dict() for year, value in by_year.items()}
                       for name, by_year in series(g, shown).items()},
            "market": {"price_tbv": equity.price_tbv(g, last, m).as_dict(),
                       "per": equity.per(g, last, m).as_dict()},
            "by_year": {f"{prefix}_{key}": {str(y): _base_said(g, prefix, measures, y, key) for y in shown}
                        for prefix, key, measures in (("bad_loan", "base", BAD_LOANS),
                                                      ("cet1", "rules", CAPITAL),
                                                      ("coverage", "base", COVERED[1:]),
                                                      ("lcr", "average", ("lcr",)))},
            "worst_cost_of_risk": _worst_cost_of_risk(g, shown),
            # the line of its income statement that the chart of accounts does not have
            "accounts": {"net_interest_income": {str(y): figure(g, "net_interest_income", y).as_dict()
                                                 for y in shown}},
            "first_year": g.first_year, "sentences": _sentence_facts(g, last)}
