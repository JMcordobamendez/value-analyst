"""A capex of exactly 0 that the same filing's other figures contradict is not a figure.

Golar LNG 2015-16: the wide concept PaymentsToAcquireProductiveAssets was tagged on a dash row
("Additions to other long-term assets") and read as ``capex_ppe`` = 0, giving the only free cash
flow in the tables (-115 M, equal to the operating cash flow) while the statement printed 234 M of
additions. Such a zero becomes a gap with its own reason, in ONE place: ``Store.facts`` hands every
consumer (accounts table, references, metrics, ``valor latest`` and its last twelve months) the
refused fact, so no consumer carries a copy of the rule. A gap is the safe failure.

Two rules, for a capex of exactly 0 of one period:
- read from a wide concept (``BROAD_CAPEX``): a genuine zero from a wide concept becomes a gap ON
  PURPOSE. The filer may have used the umbrella for one narrow line, and an investing flow netted by
  disposals (Golar 2016: +3.9 M against 234 M of additions) cannot disprove it;
- else, the investing cash flow of the same period is negative by more than 5 % of the revenue.
  5 % because the investing flow is a NET figure (it understates the gross outlay), so the bar is
  low, yet above rounding and the odd small purchase that a company with no capex still makes. With
  no revenue to size it any outflow counts; with no investing flow the zero cannot be judged and
  stays.
"""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import replace
from decimal import Decimal

from valor.derive import _refused as derive_refused
from valor.model import Fact, Flag

# Concepts that already hold the capex of the intangibles: adding the separate line would count it twice.
BROAD_CAPEX = frozenset({
    "us-gaap:PaymentsToAcquireProductiveAssets",
    "ifrs-full:PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets",
})
CAPEX_ZERO_AGAINST_INVESTING = "capex_zero_against_investing_outflow"
CAPEX_ZERO_FROM_WIDE = "capex_zero_from_wide_concept"
INVESTING_MATERIAL_SHARE = Decimal("0.05")  # of the revenue of the same period


def zero_capex_reason(capex: Fact, cfi: Fact | None, revenue: Fact | None) -> str | None:
    """Why this capex fact cannot stand as the period's capex, or ``None`` when it can."""
    if capex.value != 0:
        return None
    if capex.concept in BROAD_CAPEX:
        return CAPEX_ZERO_FROM_WIDE
    if cfi is None or cfi.value is None or cfi.value >= 0:
        return None
    if revenue is None or revenue.value is None or -cfi.value > INVESTING_MATERIAL_SHARE * revenue.value:
        return CAPEX_ZERO_AGAINST_INVESTING
    return None


# What of the refused zero's detail the gap keeps: the override that produced it (so that
# ``override_effects`` does not call the override a no-op), the values it shadowed and the filing
# that no longer presents it (rule N, shown by ``valor gaps``).
_KEPT = ("override_id", "override_ids", "override_semantic", "shadowed", "latest_presentation", "filed")


def _refused(capex: Fact, why: str) -> Fact:
    gap = derive_refused(capex.line_item, capex, why)  # the period detail of an interim figure
    kept = {key: capex.detail[key] for key in _KEPT if key in capex.detail}
    refused = {"value": str(capex.value), "concept": capex.concept, "document": capex.document}
    flags = (*gap.flags, *(f for f in capex.flags if f == Flag.NOT_IN_LATEST_PRESENTATION))
    return replace(gap, flags=flags, detail={**gap.detail, **kept, "refused": refused})


def refuse_contradicted_zero_capex(facts: Iterable[Fact]) -> list[Fact]:
    """The same facts, in the same order, with each contradicted capex zero replaced by a gap."""
    facts = list(facts)
    by_period: dict[tuple[bool, str | None, str, str], Fact] = {
        (Flag.INTERIM in f.flags, f.period_start, f.period_end, f.line_item): f for f in facts
        if f.line_item in ("capex_ppe", "cfi", "revenue")}
    out = []
    for f in facts:
        if f.line_item == "capex_ppe":
            key = (Flag.INTERIM in f.flags, f.period_start, f.period_end)
            why = zero_capex_reason(f, by_period.get((*key, "cfi")), by_period.get((*key, "revenue")))
            if why:
                f = _refused(f, why)
        out.append(f)
    return out
