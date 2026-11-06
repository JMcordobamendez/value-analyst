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
from decimal import Decimal
from typing import Any

from valor.model import Fact, Flag, Status

# Concepts that already hold the capex of the intangibles: adding the separate line would count it twice.
BROAD_CAPEX = frozenset({
    "us-gaap:PaymentsToAcquireProductiveAssets",
    "ifrs-full:PurchaseOfPropertyPlantAndEquipmentIntangibleAssetsOtherThanGoodwillInvestmentPropertyAndOtherNoncurrentAssets",
})
CAPEX_ZERO_AGAINST_INVESTING = "capex_zero_against_investing_outflow"
CAPEX_ZERO_FROM_WIDE = "capex_zero_from_wide_concept"
INVESTING_MATERIAL_SHARE = Decimal("0.05")  # of the revenue of the same period
_PERIOD_KEYS = ("months", "cumulative", "form", "filing_fp", "filed")  # as derive._PERIOD_KEYS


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


def _refused(capex: Fact, why: str) -> Fact:
    detail: dict[str, Any] = {}
    if Flag.INTERIM in capex.flags:
        detail = {key: capex.detail[key] for key in _PERIOD_KEYS if key in capex.detail}
    detail["refused"] = {"value": str(capex.value), "concept": capex.concept,
                         "document": capex.document}
    return Fact(company_id=capex.company_id, line_item=capex.line_item,
                fiscal_year=capex.fiscal_year, period_end=capex.period_end, source=capex.source,
                status=Status.MISSING, period_start=capex.period_start, reason=why,
                flags=tuple(f for f in capex.flags if f == Flag.INTERIM), detail=detail)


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
