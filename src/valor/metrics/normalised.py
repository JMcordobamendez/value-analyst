"""FCF normalizado (Plan 9): net profit with only the items the accounts mark as not cash or not the
business undone, per fiscal year.

    net profit + D&A + impairments - gains on disposals - result of discontinued operations
    + dividends from associates - their equity-method result - lease principal - maintenance capex

Every term is built with ``calc``, so a missing input empties the result and names itself. Share-based
pay, the change in working capital, deferred taxes, provisions and restructuring stay as the profit
holds them."""

from __future__ import annotations

from decimal import Decimal

from valor.calc import Grid, Val, calc, missing
from valor.model import Flag

# IFRS D&A concept that already holds the impairment losses (a judgement candidate of ``da_total``)
DA_WITH_IMPAIRMENTS = (
    "ifrs-full:DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss")
IMPAIRMENT_LINES = ("impairments", "impairment_goodwill", "impairment_intangibles")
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
    parts = [g.opt(line, y) for line in IMPAIRMENT_LINES]
    shown = [p for p in parts if p.value is not None and p.value != 0]
    if any(p.value is None for p in parts) or len(shown) < 2:
        return calc(name, _sum, *parts)  # a gap names itself; none or one amount is its own sum
    if all(p.value > 0 for p in shown if p.value is not None):
        return calc(name, _largest, *parts, flags=[Flag.JUDGEMENT],
                    notes=["impairments_largest_of_several"])
    if parts[0].value:  # a reversal among them: the wide line alone, the only one that nets them
        return calc(name, _wide, *parts, flags=[Flag.JUDGEMENT], notes=["impairments_wide_line_only"])
    return missing(name, "impairments_mixed_signs")


def recurs(g: Grid, y: int) -> bool:
    """Impairments above zero in three or more of the last five stored years up to ``y``."""
    last = [year for year in g.years if year <= y][-RECUR_YEARS:]
    return sum(1 for year in last if (v := impairments(g, year).value) is not None and v > 0) >= RECUR_MIN
