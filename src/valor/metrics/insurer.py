"""A non-life insurer under the premium allocation approach (spec of insurers, B, C and D): the figures of its
insurance account, the float and what it costs, and the ratios on its equity.

A figure comes from the page (``valor printed-measure``) or, where one standard tag holds the whole line, from
the filing. What neither gives is a gap with its reason, never a zero; a zero is only what is recorded as
absent. No result of a year before 2022 is computed: the old standard is another account.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor import insurer as filed
from valor.breaks import PERIMETER
from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.metrics import blocks
from valor.model import NOT_TAGGED, Status

FIRST = filed.FIRST_COMPARABLE_YEAR
UNPROVED = "underwriting_result_unproved"
UNSIGNED = "reinsurance_sign_unproved"
NO_REVENUE = "insurance_revenue_not_tagged"
TAG_CONFLICT = "insurance_tag_conflict"
NO_OTHER = "non_attributable_absent"
NOT_SPLIT = "finance_result_not_split"
NOT_SPLIT_MOVED = "finance_result_not_split_and_portfolio_moved"
MOVED = "portfolio_moved"
FLOAT_NOT_POSITIVE = "float_not_positive"
SPAN_MISSING = "span_year_missing"
SPAN_SHORT = "fewer_than_three_ifrs17_years"
QUALIFIERS_DIFFER = "solvency_qualifiers_differ"
NOT_USED = "solvency_measures_not_used"
MIN_SPAN = 3
CYCLE_YEARS = 5
MINORITY_SHARE = Decimal("0.1")
UNDERWRITING_TERMS = ("insurance_revenue", "insurance_service_expenses", "insurance_service_result",
                      "reinsurance_result")
FLOAT_TERMS = ("insurance_liabilities", "insurance_assets", "reinsurance_assets", "reinsurance_liabilities")
ISSUED_FLOOR = Decimal("0.1")  # the tag of the contracts issued is the whole line only when it is this large
TAG_TOLERANCE = Decimal("0.005")

# line -> (the measure that records it, the standard tags that hold the whole of it, in order)
LINES: dict[str, tuple[str | None, tuple[str, ...]]] = {
    "insurance_revenue": (None, (filed.REVENUE,)),
    "insurance_service_expenses": ("insurance_service_expenses", (filed.EXPENSES,)),
    "insurance_service_result": ("insurance_service_result", (filed.RESULT,)),
    "reinsurance_result": ("reinsurance_result", (filed.REINSURANCE,)),
    "insurance_liabilities": ("insurance_liabilities", (filed.LIABILITIES, filed.ISSUED_LIABILITIES)),
    "insurance_assets": ("insurance_assets", (filed.ASSETS, filed.ISSUED_ASSETS)),
    "reinsurance_assets": ("reinsurance_assets", ()),  # its tag may hold only a part: never used alone
    "reinsurance_liabilities": ("reinsurance_liabilities", ()),
}
# the tag a recorded figure is compared with, where it is not one the line is read from
COMPARED = {"reinsurance_assets": (filed.REINSURANCE_ASSETS,)}


def _recorded(g: Grid, measure: str, y: int) -> Val:
    return blocks.recorded(g, measure, y, f"measure_not_recorded:{measure}")


def _tag(g: Grid, line: str, y: int, concept: str) -> Val | None:
    """The figure the filing tags under ``concept``, or None where it does not count as tagged."""
    found = g.insurance.get(y, {})
    if concept not in found:
        return None
    name = f"{line}@{y}"
    if found[concept] is None:
        return missing(name, TAG_CONFLICT, Status.CONFLICT)
    value = Decimal(found[concept])
    if line == "insurance_assets" and value == 0:  # a tagged zero is not a presence
        return None
    if concept == filed.ISSUED_LIABILITIES:
        total = g.v("total_liabilities", y).value
        if total is None or value < total * ISSUED_FLOOR:  # a few payables, not the liability
            return None
    return Val(name, value, Status.OFFICIAL, inputs=(name,))


def figure(g: Grid, line: str, y: int) -> Val:
    """One line of the insurance account: the record, or the tag."""
    measure, concepts = LINES[line]
    if measure is not None and g.recorded(measure, y) is not None:
        return replace(_recorded(g, measure, y), name=f"{line}@{y}")
    for concept in concepts:
        if (found := _tag(g, line, y, concept)) is not None:
            return found
    return missing(f"{line}@{y}", f"measure_not_recorded:{measure}" if measure else NO_REVENUE)


def tag_differences(g: Grid, years: list[int]) -> list[dict[str, Any]]:
    """Where a recorded figure replaces a tag that says another thing (spec B): the report says both."""
    out = []
    for line, (measure, concepts) in LINES.items():
        for y in years:
            if measure is None or g.recorded(measure, y) is None:
                continue
            recorded = figure(g, line, y).value
            for concept in COMPARED.get(line, concepts):
                found = _tag(g, line, y, concept)  # only a tag the line would have been read from
                if found is None or found.value is None or recorded is None:
                    continue
                if abs(recorded - found.value) > abs(found.value) * TAG_TOLERANCE:
                    out.append({"line": line, "year": str(y), "tagged": str(found.value),
                                "recorded": str(recorded)})
                break
    return out


def underwriting_result(g: Grid, y: int) -> Val:
    """The insurance service result after reinsurance, only where the four figures prove it (spec B).
    Where the service result is before reinsurance no identity holds the sign of the reinsurance: the engine
    asks for ``reinsurance_result`` copied from the page, with its sign and quotation, and that record is the
    proof. A gap says which figure is missing."""
    name = f"underwriting_result@{y}"
    terms = [figure(g, line, y) for line in UNDERWRITING_TERMS]
    if any(term.value is None for term in terms[:3]):
        return missing(name, UNPROVED)
    if terms[3].value is None:
        return missing(name, terms[3].reason)  # says which figure to copy
    read = terms[3].value if g.recorded("reinsurance_result", y) is not None else None
    found = filed.underwriting(*(term.value for term in terms), proof=read)
    if found is None:
        return missing(name, UNPROVED)
    value, before = found
    if value is None:
        return missing(name, UNSIGNED)
    return calc(name, lambda r, e, s, c: s + c if before else s, *terms)


def underwriting_margin(g: Grid, y: int) -> Val:
    return calc(f"underwriting_margin@{y}", lambda revenue, result: div(result, revenue, "insurance_revenue"),
                figure(g, "insurance_revenue", y), underwriting_result(g, y))


def underwriting_margin_after_other(g: Grid, y: int) -> Val:
    """The margin after the costs of insuring the account leaves outside the service result."""
    name = f"underwriting_margin_after_other@{y}"
    entry = g.recorded("non_attributable_expenses", y)
    if entry is not None and entry["effect"] == "absent":
        return missing(name, NO_OTHER)
    return calc(name, lambda revenue, result, other: div(result - other, revenue, "insurance_revenue"),
                figure(g, "insurance_revenue", y), underwriting_result(g, y),
                _recorded(g, "non_attributable_expenses", y))


def margin_span(g: Grid, years: list[int]) -> dict[str, Any]:
    """The margin of all the comparable years together, and the worst one. A year with no margin leaves the
    whole without one: an average over the good years only would be another figure."""
    name = "underwriting_margin_span"
    pairs = {y: (figure(g, "insurance_revenue", y), underwriting_result(g, y)) for y in years}
    margins = {y: underwriting_margin(g, y) for y in years}
    every = range(min(years, default=0), max(years, default=-1) + 1)  # a year the list skips is one too
    gaps = [y for y in every if y not in margins or margins[y].value is None]  # a revenue of zero too
    empty = {"first": None, "last": None, "worst_year": None}
    if len(years) < MIN_SPAN:
        reason = SPAN_SHORT
    elif gaps:
        reason = f"{SPAN_MISSING}:{gaps[0]}"
    else:  # a mean of a window does not look at the breaks: asked here
        reason = g.crossed(years[0], years[-1], ("underwriting_margin",))
    if reason:
        gap = missing(name, reason).as_dict()
        return {**empty, "margin": gap, "worst": gap}

    def together(*v: Decimal) -> Decimal:  # revenue, result, revenue, result...
        return div(sum(v[1::2], Decimal(0)), sum(v[0::2], Decimal(0)), "insurance_revenue")

    margin = calc(name, together, *(val for pair in pairs.values() for val in pair))
    worst_year = min(margins, key=lambda y: margins[y].value)
    return {"first": str(years[0]), "last": str(years[-1]), "worst_year": str(worst_year),
            "margin": margin.as_dict(), "worst": margins[worst_year].as_dict()}


def revenue_growth(g: Grid, y: int) -> Val:
    return _growth(g, "insurance_revenue", y, lambda year: figure(g, "insurance_revenue", year))


def written_growth(g: Grid, y: int) -> Val:
    return _growth(g, "gross_written_premiums", y, lambda year: _recorded(g, "gross_written_premiums", year))


def _growth(g: Grid, line: str, y: int, series: Callable[[int], Val]) -> Val:
    name = f"{'written_premiums' if line == 'gross_written_premiums' else line}_growth@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    if reason := g.crossed(y - 1, y, (line,)):
        return missing(name, reason)
    return calc(name, lambda new, old: div(new, old, "previous_year") - 1, series(y), series(y - 1))


def float_(g: Grid, y: int) -> Val:
    """The money of the policyholders: what is owed to them, less what they and the reinsurers owe."""
    return calc(f"float@{y}", lambda owed, due, ceded, to_reinsurers: owed - due - ceded + to_reinsurers,
                *(figure(g, line, y) for line in FLOAT_TERMS))


def _mean(g: Grid, name: str, y: int, series: Callable[[int], Val], lines: tuple[str, ...], *,
          across_perimeter: bool = False) -> Val:
    """The mean of two closing balances. 2022 has no opening one: the balances of 1 January 2022 are not
    read."""
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    return g.average(name, y, series, lines, across_perimeter=across_perimeter)


def portfolio_moved(g: Grid, y: int) -> bool:
    """Whether contracts were sold, bought or set aside for sale in the year, so that no result of the year is
    divided by a mean balance (spec C)."""
    discontinued = g.v("discontinued_ops", y)
    if discontinued.value is None:
        if discontinued.reason != NOT_TAGGED:  # a conflict is not a zero
            return True
    elif discontinued.value != 0:
        return True
    for year in (y - 1, y):
        found = g.insurance.get(year, {})
        if filed.HELD_FOR_SALE in found and (found[filed.HELD_FOR_SALE] is None
                                             or Decimal(found[filed.HELD_FOR_SALE]) != 0):
            return True
    return any(e["id"] == PERIMETER and e["first_fiscal_year"] == y for e in g.events)


def _joined_rates(g: Grid, y: int) -> bool:
    entry = g.recorded("insurance_finance_result", y)
    return entry is not None and entry.get("qualifiers", {}).get("rates") == "joined"


def float_cost(g: Grid, y: int) -> Val:
    """What the float cost: the loss of underwriting and the interest on the liabilities, over its mean."""
    name = f"float_cost@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    moved = portfolio_moved(g, y)
    if _joined_rates(g, y):
        return missing(name, NOT_SPLIT_MOVED if moved else NOT_SPLIT)
    if moved:
        return missing(name, MOVED)

    def cost(result: Decimal, interest: Decimal, mean: Decimal) -> Decimal:
        if mean <= 0:
            raise NotMeaningful(FLOAT_NOT_POSITIVE)
        return -(result + interest) / mean

    return calc(name, cost, underwriting_result(g, y), _recorded(g, "insurance_finance_result", y),
                _mean(g, f"float_mean@{y}", y, lambda year: float_(g, year), ("float",)))


def past_claims_points(g: Grid, y: int) -> Val:
    """The change of the estimate of the claims of earlier years, in points of the revenue of the year."""
    return calc(f"past_claims_points@{y}", lambda change, revenue: div(change, revenue, "insurance_revenue"),
                _recorded(g, "past_claims_estimate", y), figure(g, "insurance_revenue", y))


def investment_yield(g: Grid, y: int) -> Val:
    name = f"investment_yield@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    if portfolio_moved(g, y):
        return missing(name, MOVED)
    return calc(name, lambda result, mean: div(result, mean, "invested_assets"),
                _recorded(g, "investment_result", y),
                _mean(g, f"invested_assets_mean@{y}", y, lambda year: _recorded(g, "invested_assets", year),
                      ("investment_yield",)))
