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
from valor.model import NOT_TAGGED, Flag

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
