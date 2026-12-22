"""Maintenance capex (Greenwald) and the free cash flow built on it.

Growth capex = average of (net stock / revenue) over the opening and closing year x the increase
in revenue (0 when revenue falls). Maintenance capex = capex - growth capex, with a floor of
half the depreciation of PP&E, and never more than the capex itself. Always an estimate.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal

from valor.calc import ASSUMED_ZERO, Grid, NotMeaningful, Val, calc, div, missing
from valor.capexzero import BROAD_CAPEX
from valor.metrics.blocks import leases_inside_debt
from valor.model import NOT_TAGGED, Flag
from valor.numbers import unit_of

FLOOR_SHARE = Decimal("0.5")  # of the depreciation of PP&E
CAPEX_DOUBLE_COUNT = "capex_ppe_includes_intangibles"
# The floor of a year whose D&A is read as a whole holds the right-of-use depreciation (the rent is
# charged again where the floor binds): the figure is not changed, the floor says so.
FLOOR_INCLUDES_ROU = "floor_includes_rou"


def double_counts(ppe_concepts: Iterable[str | None], intangibles: Val) -> bool:
    """True when adding the capex of the intangibles to the PP&E capex would count it twice: the
    PP&E capex was read (in every piece of the figure) from a concept that already holds the
    intangibles, and the intangibles capex is a real, non-zero figure (a tagged 0 adds nothing).
    Pieces on different concepts are not this case: the figure is a gap on its own, with the exact
    basis reason (``derived_basis_differs`` / ``ltm_basis_differs``), which this must not hide.
    Shared by the annual series and by ``valor latest``."""
    concepts = list(ppe_concepts)
    return bool(concepts) and all(c in BROAD_CAPEX for c in concepts) and bool(intangibles.value)


def _plain(amount: Decimal) -> str:
    return format(amount.normalize(), "f")


def _flagged(val: Val, note: str) -> Val:
    return replace(val, flags=val.flags | {Flag.JUDGEMENT}, notes=(*val.notes, note))


def total_capex(g: Grid, y: int) -> Val:
    """PP&E plus capitalised intangibles, as a positive amount (the chart stores outflows < 0)."""
    if double_counts([g.concept("capex_ppe", y)], g.v("capex_intangibles", y)):
        return missing(f"capex@{y}", CAPEX_DOUBLE_COUNT)
    return calc(f"capex@{y}", lambda ppe, intangibles: -ppe - intangibles,
                g.v("capex_ppe", y), g.opt("capex_intangibles", y))


def _growth_on(g: Grid, y: int, stock: str, name: str) -> Val:
    def growth(stock0: Decimal, stock1: Decimal, revenue0: Decimal, revenue1: Decimal) -> Decimal:
        ratio = (div(stock0, revenue0, "revenue") + div(stock1, revenue1, "revenue")) / 2
        return ratio * max(revenue1 - revenue0, Decimal(0))

    return calc(f"{name}@{y}", growth, g.v(stock, y - 1), g.v(stock, y),
                g.v("revenue", y - 1), g.v("revenue", y))


def growth_capex(g: Grid, y: int) -> Val:
    """Growth capex. A closing (or opening) revenue <= 0 makes the ratio meaningless, so the result
    is ``not_meaningful`` even when the revenue fall would cap the growth capex at 0."""
    ppe = _growth_on(g, y, "ppe_net", "growth_capex")
    if not g.tagged("capex_intangibles", y):
        return ppe
    if g.tagged("other_intangibles", y - 1) and g.tagged("other_intangibles", y):
        return calc(f"growth_capex@{y}", lambda a, b: a + b, ppe,
                    _growth_on(g, y, "other_intangibles", "growth_capex_intangibles"))
    return _flagged(ppe, "growth_capex_on_total_capex_with_ppe_ratio")


def _half(depreciation: Decimal) -> Decimal:
    if depreciation <= 0:  # a floor of zero or less is no floor
        raise NotMeaningful("non_positive_depreciation")
    return FLOOR_SHARE * depreciation


def capex_floor(g: Grid, y: int) -> Val:
    name = f"capex_floor@{y}"
    if g.v("dep_ppe", y).reason == NOT_TAGGED:
        rou = g.opt("dep_rou", y)
        notes = ["floor_from_da_total"]
        if f"{ASSUMED_ZERO}dep_rou@{y}" in rou.notes and (_ifrs_filer(g, y) or _holds_finance_leases(g, y)):
            notes.append(FLOOR_INCLUDES_ROU)
        return calc(name, lambda total, acquired, other, depreciation: _half(
                        total - acquired - other - depreciation),
                    g.v("da_total", y), g.opt("amort_acquired_intangibles", y),
                    g.opt("amort_other", y), rou, flags=[Flag.JUDGEMENT], notes=notes)
    return calc(name, _half, g.v("dep_ppe", y))


def _maintenance(capex: Decimal, growth: Decimal, floor: Decimal) -> Decimal:
    if capex < 0:  # a net refund is not an outlay to maintain anything with
        raise NotMeaningful("negative_capex")
    return min(capex, max(capex - growth, floor))


def maintenance_capex(g: Grid, y: int) -> Val:
    capex, growth, floor = total_capex(g, y), growth_capex(g, y), capex_floor(g, y)
    result = calc(f"maintenance_capex@{y}", _maintenance, capex, growth, floor,
                  flags=[Flag.ESTIMATE])
    if result.value is None:
        return result
    assert capex.value is not None and growth.value is not None and floor.value is not None
    flags, notes = result.flags, result.notes
    if floor.value > capex.value:
        binding, flags, notes = "capex", flags | {Flag.JUDGEMENT}, (*notes, "floor_exceeds_capex")
    elif capex.value - growth.value >= floor.value:
        binding = "growth"
    else:
        binding, notes = "floor", (*notes, "floor_binds")
    detail = {"capex": _plain(capex.value), "growth": _plain(growth.value),
              "floor": _plain(floor.value), "binding": binding}
    return replace(result, flags=flags, notes=notes, detail=detail)


LEASE_PRINCIPAL_NOT_TAGGED = "lease_principal_not_tagged"
_FINANCE_LEASE_LINES = ("lease_current", "lease_noncurrent")
# An IFRS 16 lessee pays the principal of ALL its leases in financing activities: a principal it does
# not tag is unknown, never zero (the FCF would ignore the rent).
IFRS16_PRINCIPAL_UNKNOWN = "not_tagged_but_ifrs16_lease_liabilities_reported"

# An IFRS filer's lease principal that is not tagged is a gap from the date IFRS 16 became mandatory
# (periods ending on or after 2019-12-31 are all within or after the first mandatory year), whether or not the
# tagged balance sheet shows lease liabilities: a filer that tags neither with a standard concept
# (Unilever in ESEF) would otherwise lose its whole rent from every FCF.
IFRS_FILER_PRINCIPAL_UNKNOWN = "not_tagged_ifrs_filer"
IFRS16_FROM = "2019-12-31"


def _ifrs_filer(g: Grid, y: int) -> bool:
    """The company reports under IFRS and the year ends on or after the date IFRS 16 is in force. A fact
    of the company, not of a line: a year whose profit has no concept (Diageo's 20-F) is no exception."""
    return g.standard == "ifrs-full" and (g.period_end(y) or "") >= IFRS16_FROM


def _ifrs16_leases(g: Grid, y: int) -> bool:
    """The year's balance sheet shows IFRS 16 lease liabilities (read from an ifrs-full concept)."""
    return any((value := g.v(line, y).value) is not None and value > 0
               and (g.concept(line, y) or "").startswith("ifrs-full:") for line in _FINANCE_LEASE_LINES)


def _holds_finance_leases(g: Grid, y: int) -> bool:
    """The year's balance sheet shows lease liabilities (the chart's lease lines are the finance
    leases of a US GAAP filer: its operating leases are costs, not debt). A line in conflict
    counts when any of its alternatives is above zero (Walmart 2019: 0 or 729 M)."""
    return any(((value := g.v(line, y).value) is not None and value > 0)
               or any(alt > 0 for alt in g.alternatives(line, y))
               for line in _FINANCE_LEASE_LINES)


def lease_principal(g: Grid, y: int) -> Val:
    """Principal paid on leases, a positive amount. 0 for a filer that does not tag it, because
    under US GAAP the principal of operating leases is not in financing activities. That reason
    holds only while the balance sheet has no finance leases: with them and no principal tagged,
    the zero is a judgement (J) with the note ``lease_principal_not_tagged``, not a plain ✓
    (decisions/0006). An IFRS 16 lessee is not that case: under IFRS 16 every lease's principal is
    a financing payment, so with lease liabilities and no principal tagged the figure is a gap. So it
    is, with or without liabilities tagged, for any IFRS filer (``Grid.standard``) whose year ends on or
    after 2019-12-31 (``IFRS16_FROM``): reason ``not_tagged_ifrs_filer``. Earlier years keep the zero."""
    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs16_leases(g, y):
        return missing(f"lease_principal@{y}", f"missing_input:lease_principal_paid@{y}"
                                               f"({IFRS16_PRINCIPAL_UNKNOWN})")
    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _ifrs_filer(g, y):
        return missing(f"lease_principal@{y}", f"missing_input:lease_principal_paid@{y}"
                                               f"({IFRS_FILER_PRINCIPAL_UNKNOWN})")
    out = calc(f"lease_principal@{y}", lambda paid: -paid, g.opt("lease_principal_paid", y))
    if g.v("lease_principal_paid", y).reason == NOT_TAGGED and _holds_finance_leases(g, y):
        return _flagged(out, LEASE_PRINCIPAL_NOT_TAGGED)
    return out


def fcf(g: Grid, y: int) -> Val:
    """Cash from operations - lease principal paid - maintenance capex (an estimate).

    The spec pairs this headline (leases charged) with an EV that keeps leases out of the debt.
    When the filer's debt already holds its finance leases (``blocks.leases``) the pair is the
    other one: the principal is not charged again, judged (J) and noted."""
    if leases_inside_debt(g, y):  # the principal is not an input at all: no mark, no gap from it
        return calc(f"fcf@{y}", lambda cfo, maintenance: cfo - maintenance,
                    g.v("cfo", y), maintenance_capex(g, y),
                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return calc(f"fcf@{y}", lambda cfo, lease, maintenance: cfo - lease - maintenance,
                g.v("cfo", y), lease_principal(g, y), maintenance_capex(g, y))


def fcf_before_leases(g: Grid, y: int) -> Val:
    return calc(f"fcf_before_leases@{y}", lambda cfo, maintenance: cfo - maintenance,
                g.v("cfo", y), maintenance_capex(g, y))


def fcf_simple(g: Grid, y: int) -> Val:
    """Cash from operations - total capex - lease principal: nothing estimated."""
    return calc(f"fcf_simple@{y}", lambda cfo, capex, lease: cfo - capex - lease,
                g.v("cfo", y), total_capex(g, y), lease_principal(g, y))


def fcf_simple_before_leases(g: Grid, y: int) -> Val:
    """Cash from operations - total capex: nothing estimated, no lease principal charged."""
    return calc(f"fcf_simple_before_leases@{y}", lambda cfo, capex: cfo - capex,
                g.v("cfo", y), total_capex(g, y))


def fcf_simple_flow(g: Grid, y: int) -> Val:
    """The flow of the simple yield over the adjusted EV, which subtracts a debt that may already
    hold the finance leases. In a ``leases_inside_debt`` year the principal is not charged again
    (as in ``fcf``): cash from operations - total capex, judged (J) and noted."""
    if leases_inside_debt(g, y):
        return calc(f"fcf_simple_flow@{y}", lambda cfo, capex: cfo - capex,
                    g.v("cfo", y), total_capex(g, y),
                    flags=[Flag.JUDGEMENT], notes=["leases_inside_debt"])
    return fcf_simple(g, y)


WC_NOT_RECONCILED = "wc_change_does_not_reconcile"


def wc_change(g: Grid, y: int) -> Val:
    """The change in working capital, cash in positive: cash from operations less the same before it. Used
    only when its size is the one the filer tags, within the rounding of the accounting identities (one unit
    of the last digit of each figure): many subtotals are before tax and interest paid, and the tag comes
    with either sign, so the sign is never read from it."""
    cfo, before, tagged = (g.v(line, y) for line in ("cfo", "cfo_before_wc", "wc_change_tagged"))
    out = calc(f"wc_change@{y}", lambda flow, subtotal, _: flow - subtotal, cfo, before, tagged)
    if cfo.value is None or before.value is None or tagged.value is None:
        return out
    rounding = unit_of(cfo.value) + unit_of(before.value) + unit_of(tagged.value)
    if abs(abs(cfo.value - before.value) - abs(tagged.value)) > rounding:
        return missing(out.name, WC_NOT_RECONCILED)
    return out


def fcf_simple_ex_wc(g: Grid, y: int) -> Val:
    """The simple FCF less the change in working capital."""
    return calc(f"fcf_simple_ex_wc@{y}", lambda free, change: free - change, fcf_simple(g, y),
                wc_change(g, y))


def fcf_minus_sbc(g: Grid, y: int) -> Val:
    return calc(f"fcf_minus_sbc@{y}", lambda free, sbc: free - sbc, fcf(g, y), g.v("sbc", y))
