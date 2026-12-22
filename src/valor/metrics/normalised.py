"""FCF normalizado (Plan 9): net profit with only the items the accounts mark as not cash or not the
business undone, per fiscal year.

    net profit + D&A + impairments - gains on disposals - result of discontinued operations
    + dividends from associates - their equity-method result - lease principal - maintenance capex

Every term is built with ``calc``, so a missing input empties the result and names itself. Share-based
pay, the change in working capital, deferred taxes, provisions and restructuring stay as the profit
holds them."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

from valor.calc import ASSUMED_ZERO, Grid, Val, calc, missing
from valor.metrics.blocks import leases_inside_debt
from valor.metrics.capex import lease_principal, maintenance_capex, total_capex
from valor.model import NOT_TAGGED, Flag

# IFRS D&A concept that already holds the impairment losses (a judgement candidate of ``da_total``)
DA_WITH_IMPAIRMENTS = (
    "ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss")
IMPAIRMENT_LINES = ("impairments", "impairment_goodwill", "impairment_intangibles")
# The chart lines the adjustment terms read with ``Grid.opt``: an assumed zero of one of them is a term of
# the bridge the filer does not tag (the tables say it once, not by name)
ADJUSTMENT_LINES = (*IMPAIRMENT_LINES, "disposal_gains_assets", "disposal_gains_investments",
                    "discontinued_ops", "associates_share", "associates_dividends")
RECUR_YEARS, RECUR_MIN = 5, 3  # impairments in three of the last five stored years recur


def _sum(*values: Decimal) -> Decimal:
    return sum(values, Decimal(0))


def _largest(*values: Decimal) -> Decimal:
    return max(values)


def _wide(wide: Decimal, *_: Decimal) -> Decimal:
    return wide


def _zero(*_: Decimal) -> Decimal:
    return Decimal(0)


def impairments(g: Grid, y: int) -> Val:
    """The impairments added back in year ``y``, without counting one twice (A3). The three lines are
    tagged side by side and nothing in the data says whether one holds another, so with several
    positive amounts the largest is taken: what it leaves out stays in the profit as a cost."""
    name = f"impairments_added_back@{y}"
    if g.concept("da_total", y) == DA_WITH_IMPAIRMENTS:  # the D&A already holds them
        return calc(name, _zero, notes=["impairments_inside_da"])
    # IMPAIRMENT_LINES[0] is the wide line and the code below relies on that order
    parts = [g.opt(line, y) for line in IMPAIRMENT_LINES]
    shown = [p for p in parts if p.value is not None and p.value != 0]
    if any(p.value is None for p in parts) or len(shown) < 2:
        return calc(name, _sum, *parts)  # a gap names itself; none or one amount is its own sum
    if all(p.value > 0 for p in shown):
        return calc(name, _largest, *parts, flags=[Flag.JUDGEMENT],
                    notes=["impairments_largest_of_several"])
    if parts[0].value:  # a reversal among them: the wide line alone, the only one that nets them
        return calc(name, _wide, *parts, flags=[Flag.JUDGEMENT], notes=["impairments_wide_line_only"])
    return missing(name, "impairments_mixed_signs")


def recurs(g: Grid, y: int) -> bool:
    """Impairments above zero in three or more of the last five stored years up to ``y``. A year whose
    impairments are a gap counts as a year without impairments."""
    last = [year for year in g.years if year <= y][-RECUR_YEARS:]
    return sum(1 for year in last if (v := impairments(g, year).value) is not None and v > 0) >= RECUR_MIN


def _gap_other_than_untagged(val: Val) -> bool:
    return val.value is None and val.reason != NOT_TAGGED


def associates(g: Grid, y: int) -> Val:
    """The term added in year ``y``: what the associates paid less what the profit holds of them (A4).
    The first rule that applies. A concept for all the dividends received is never read: the dividends
    of plain financial investments are already income in the profit."""
    name = f"associates_adjustment@{y}"
    undistributed = g.v("associates_undistributed", y)
    if undistributed.value is not None or _gap_other_than_untagged(undistributed):
        return calc(name, lambda result: Decimal(0) - result, undistributed)  # rule 1
    share, dividends = g.v("associates_share", y), g.v("associates_dividends", y)
    if _gap_other_than_untagged(share) or _gap_other_than_untagged(dividends):
        return calc(name, _zero, share, dividends)  # the gap names itself
    if share.value is not None and dividends.value is not None:  # rule 2
        return calc(name, lambda result, paid: paid - result, share, dividends)
    if share.value and dividends.value is None:  # rule 3
        return calc(name, lambda result: Decimal(0) - result, share, flags=[Flag.JUDGEMENT],
                    notes=["associates_dividends_not_tagged"])
    if dividends.value and share.value is None:  # rule 4
        return calc(name, _zero, dividends, flags=[Flag.JUDGEMENT], notes=["associates_share_not_tagged"])
    return calc(name, _zero, g.opt("associates_share", y), g.opt("associates_dividends", y))  # rule 5


def _negate(value: Decimal) -> Decimal:
    return Decimal(0) - value


def discontinued_year(g: Grid, y: int) -> bool:
    """The year has a result of discontinued operations that is not zero."""
    value = g.opt("discontinued_ops", y).value
    return value is not None and value != 0


def disposal_gains(g: Grid, y: int) -> Val:
    """Minus the gains on disposals, as they enter the sum (a loss is a negative gain, so it is added)."""
    name = f"disposal_gains_removed@{y}"
    assets = g.opt("disposal_gains_assets", y)
    if discontinued_year(g, y):  # the sale of the business is inside the discontinued result
        return calc(name, _negate, assets)
    return calc(name, lambda a, i: Decimal(0) - a - i, assets, g.opt("disposal_gains_investments", y))


def discontinued_ops(g: Grid, y: int) -> Val:
    """Minus the result of the discontinued operations. It already holds their depreciation, their
    impairment and the gain on their sale, which the other terms may hold too: the year is judged."""
    name = f"discontinued_ops_removed@{y}"
    result = g.opt("discontinued_ops", y)
    if discontinued_year(g, y):
        return calc(name, _negate, result, flags=[Flag.JUDGEMENT], notes=["discontinued_ops_year"])
    return calc(name, _negate, result)


def lease_charge(g: Grid, y: int, *, charged: bool) -> Val:
    """Minus the lease principal, as ``capex.fcf`` charges it. A year whose debt already holds the finance
    leases does not charge it again: judged and noted, and the principal is not read at all."""
    if not charged:
        return calc(f"lease_principal_not_charged@{y}", _zero)
    if leases_inside_debt(g, y):
        return calc(f"lease_principal_charged@{y}", _zero, flags=[Flag.JUDGEMENT],
                    notes=["leases_inside_debt"])
    return calc(f"lease_principal_charged@{y}", _negate, lease_principal(g, y))


def capex_charge(g: Grid, y: int, *, whole: bool) -> Val:
    """Minus the maintenance capex (an estimate, E) or, for the twin, the whole capex."""
    if whole:
        return calc(f"capex_charged@{y}", _negate, total_capex(g, y))
    return calc(f"capex_charged@{y}", _negate, maintenance_capex(g, y))


BRIDGE_ROWS = ("net_profit", "da", "impairments", "disposal_gains", "discontinued_ops", "associates",
               "lease_principal", "capex")
# name -> (whole capex, lease principal charged): the order of the spec (A2)
VARIANTS = {"fcf_normalised": (False, True), "fcf_normalised_before_leases": (False, False),
            "fcf_normalised_total_capex": (True, True),
            "fcf_normalised_total_capex_before_leases": (True, False)}


def rows(g: Grid, y: int, *, whole_capex: bool, charge_lease: bool) -> dict[str, Val]:
    """The terms of the sum, each with the sign it enters with."""
    return {"net_profit": g.v("net_profit", y), "da": g.v("da_total", y),
            "impairments": impairments(g, y), "disposal_gains": disposal_gains(g, y),
            "discontinued_ops": discontinued_ops(g, y), "associates": associates(g, y),
            "lease_principal": lease_charge(g, y, charged=charge_lease),
            "capex": capex_charge(g, y, whole=whole_capex)}


POSSIBLE_NOTE = "possible_untagged_adjustment:"
POSSIBLE_TERMS = (("impairment", IMPAIRMENT_LINES), ("disposal_assets", ("disposal_gains_assets",)),
                  ("disposal_investments", ("disposal_gains_investments",)),
                  ("discontinued", ("discontinued_ops",)))


def possible_untagged(g: Grid, y: int) -> list[str]:
    """One note for each concept of the filing that may hold an adjustment of a term the filer does not tag
    (an assumed zero in every line it reads): the figure is judged and says which concept."""
    notes: list[str] = []
    inside = g.concept("da_total", y) == DA_WITH_IMPAIRMENTS  # the D&A already holds the impairments
    for term, lines in POSSIBLE_TERMS:
        if term == "impairment" and inside:
            continue
        if all(f"{ASSUMED_ZERO}{line}@{y}" in g.opt(line, y).notes for line in lines):
            notes += [f"{POSSIBLE_NOTE}{concept}" for concept in g.possible(y, term)]
    return notes


IMPAIRMENTS_RECUR = "impairments_recur"  # the note of A3: they are added back, and they are habitual


def _figure(g: Grid, y: int, name: str, *, whole_capex: bool, charge_lease: bool) -> Val:
    terms = rows(g, y, whole_capex=whole_capex, charge_lease=charge_lease)
    last = bool(g.years) and y == g.years[-1]  # the note speaks of the last stored year only
    notes = [IMPAIRMENTS_RECUR] if last and recurs(g, y) else []
    possible = possible_untagged(g, y)
    return calc(f"{name}@{y}", _sum, *terms.values(), flags=[Flag.JUDGEMENT] if possible else (),
                notes=[*notes, *possible])


def fcf_normalised(g: Grid, y: int) -> Val:
    """The headline: maintenance capex, lease principal charged (paired with the adjusted EV)."""
    return _figure(g, y, "fcf_normalised", whole_capex=False, charge_lease=True)


# The lines its growth is stopped by when a change of basis restated one (``growth.yoy``).
fcf_normalised.lines = ("net_profit", "da_total", *IMPAIRMENT_LINES, "disposal_gains_assets",
                        "disposal_gains_investments", "discontinued_ops", "associates_share",
                        "associates_dividends", "associates_undistributed", "lease_principal_paid",
                        "capex_ppe", "capex_intangibles", "revenue", "ppe_net", "other_intangibles")


def fcf_normalised_before_leases(g: Grid, y: int) -> Val:
    """The same without the lease principal (paired with the EV with leases and the conservative EV)."""
    return _figure(g, y, "fcf_normalised_before_leases", whole_capex=False, charge_lease=False)


def fcf_normalised_total_capex(g: Grid, y: int) -> Val:
    """The headline with the whole capex: nothing estimated, and never above the headline."""
    return _figure(g, y, "fcf_normalised_total_capex", whole_capex=True, charge_lease=True)


def fcf_normalised_total_capex_before_leases(g: Grid, y: int) -> Val:
    return _figure(g, y, "fcf_normalised_total_capex_before_leases", whole_capex=True, charge_lease=False)


def bridge(g: Grid, y: int) -> dict[str, Val]:
    """The rows of the sum of the first variant that has a figure, and its result (``detail.which`` says
    which variant): the annex follows the figure from the profit with them."""
    which = next((name for name, (whole, charge) in VARIANTS.items()
                  if _figure(g, y, name, whole_capex=whole, charge_lease=charge).value is not None),
                 next(iter(VARIANTS)))
    whole, charge = VARIANTS[which]
    result = replace(_figure(g, y, which, whole_capex=whole, charge_lease=charge),
                     detail={"which": which})
    return {**rows(g, y, whole_capex=whole, charge_lease=charge), "result": result}


def bridge_row(g: Grid, y: int, row: str) -> Val:
    return bridge(g, y)[row]
