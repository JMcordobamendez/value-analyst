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
from valor.metrics import blocks, equity
from valor.metrics import market as mk
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Status
from valor.numbers import same_value
from valor.owncash import SCALES

FIRST = filed.FIRST_COMPARABLE_YEAR
UNPROVED = "underwriting_result_unproved"
UNSIGNED = "reinsurance_sign_unproved"
NO_REVENUE = "insurance_revenue_not_tagged"
TAG_CONFLICT = "insurance_tag_conflict"
NO_OTHER = "non_attributable_absent"
NOT_SPLIT = "finance_result_not_split"
NOT_SPLIT_MOVED = "finance_result_not_split_and_portfolio_moved"
MOVED = "portfolio_moved"
MOVED_UNKNOWN = "portfolio_unknown"
AGAINST = "insurance_record_against_tag"  # :<line>:<of the tags>:<recorded, or absent>:<currency>
OVER = "insurance_record_over_tag"  # a note, the same parts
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
    if value == 0 and line in ("insurance_assets", "insurance_liabilities"):  # a zero is no presence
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
        return _against_tag(g, line, y, replace(_recorded(g, measure, y), name=f"{line}@{y}"))
    for concept in concepts:
        if (found := _tag(g, line, y, concept)) is not None:
            return found
    return missing(f"{line}@{y}", f"measure_not_recorded:{measure}" if measure else NO_REVENUE)


def _against_tag(g: Grid, line: str, y: int, recorded: Val) -> Val:
    """The recorded figure beside the tag that counts for its line. Of opposite signs, or a record that says
    there is none against a tag that is not zero, neither is taken: which is right nothing here can tell.
    Of one sign and another amount, the record wins and says both."""
    if recorded.value is None:
        return recorded
    measure, concepts = LINES[line]
    found = (_tag(g, line, y, concept) for concept in COMPARED.get(line, concepts))
    tag = next((val for val in found if val is not None), None)
    if tag is None or tag.value is None or tag.value == 0:
        return recorded
    entry = g.recorded(measure, y)
    said = "absent" if entry["effect"] == "absent" else str(recorded.value)
    if blocks.off_scale(recorded.value, [tag.value]):
        return missing(recorded.name, f"{blocks.OFF_SCALE}:{line}")
    both = f"{line}:{tag.value}:{said}:{entry.get('currency') or ''}"
    if recorded.value == 0 or (recorded.value < 0) != (tag.value < 0):
        return missing(recorded.name, f"{AGAINST}:{both}", Status.CONFLICT)
    if abs(recorded.value - tag.value) > abs(tag.value) * TAG_TOLERANCE:
        return replace(recorded, notes=(*recorded.notes, f"{OVER}:{both}"))
    return recorded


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
    for term in terms:  # a contradiction is said as it is: it names the line and both figures
        if (term.reason or "").startswith(f"{AGAINST}:"):
            return missing(name, term.reason, term.status)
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


def portfolio_moved(g: Grid, y: int) -> str | None:
    """Why no result of the year is divided by a mean balance (spec C): ``MOVED`` when contracts were sold,
    bought or set aside for sale, ``MOVED_UNKNOWN`` when what would say it cannot be read (a conflict is not a
    zero), None when nothing moved."""
    moved, unread = False, False
    discontinued = g.v("discontinued_ops", y)
    if discontinued.value is None:
        if discontinued.reason != NOT_TAGGED:  # a conflict is not a zero
            unread = True
    elif discontinued.value != 0:
        moved = True
    for year in (y - 1, y):
        found = g.insurance.get(year, {})
        if filed.HELD_FOR_SALE in found:
            if found[filed.HELD_FOR_SALE] is None:
                unread = True
            elif Decimal(found[filed.HELD_FOR_SALE]) != 0:
                moved = True
    if moved or any(e["id"] == PERIMETER and e["first_fiscal_year"] == y for e in g.events):
        return MOVED
    return MOVED_UNKNOWN if unread else None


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
        return missing(name, NOT_SPLIT_MOVED if moved == MOVED else NOT_SPLIT)
    if moved:
        return missing(name, moved)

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
    if moved := portfolio_moved(g, y):
        return missing(name, moved)
    return calc(name, lambda result, mean: div(result, mean, "invested_assets"),
                _recorded(g, "investment_result", y),
                _mean(g, f"invested_assets_mean@{y}", y, lambda year: _recorded(g, "invested_assets", year),
                      ("investment_yield",)))


# ---- on the equity of the owners ------------------------------------------------------------------------


def owners_equity(g: Grid, y: int) -> Val:
    """``equity.owners_equity``, and for a year only brought as a comparative: the filing that brings it tags
    no minorities in either of its two years, so there are none in this one."""
    found = equity.owners_equity(g, y)
    total, attrib = g.v("total_equity", y).value, g.v("equity_attrib", y).value
    others = total is not None and attrib is not None and not same_value(total, attrib)
    if (found.value is None and not others and g.v("minorities_bs", y).reason == NO_FILING_FOR_YEAR
            and g.v("minorities_bs", y + 1).reason == NOT_TAGGED):
        name = f"owners_equity@{y}"
        return calc(name, lambda total: total, g.v("total_equity", y))
    return found


def book_equity(g: Grid, y: int) -> Val:
    """The owners' equity less the perpetual instruments booked inside it."""
    return calc(f"book_equity@{y}", lambda owners, hybrid: owners - hybrid, owners_equity(g, y),
                blocks.recorded(g, "hybrid_capital", y, equity.HYBRID_CAPITAL_GAP))


def roe(g: Grid, y: int) -> Val:
    """Kept over a change of perimeter, flagged: the profit and the equity move together."""
    name = f"insurer_roe@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    return calc(name, lambda profit, mean: div(profit, mean, "book_equity"),
                equity.owners_profit_after_coupon(g, y),
                _mean(g, f"equity_mean@{y}", y, lambda year: book_equity(g, year), ("roe", "total_equity"),
                      across_perimeter=True))


def book_per_share(g: Grid, y: int) -> Val:
    return calc(f"book_per_share@{y}", lambda book, shares: div(book, shares, "shares_outstanding"),
                book_equity(g, y), blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP))


def price_book(g: Grid, y: int, m: mk.Market) -> Val:
    name = f"insurer_price_book@{y}"
    if m.guard:
        return missing(name, f"per_share_refused:{m.guard}")
    value = calc(name, lambda price, book: div(price, book, "book_equity"), m.price, book_per_share(g, y))
    return mk.judged_by_official_count(value, m)


def share_growth(g: Grid, y: int) -> Val:
    return calc(f"shares_outstanding_growth@{y}", lambda new, old: div(new, old, "shares_outstanding") - 1,
                blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP),
                blocks.recorded(g, "shares_outstanding", y - 1, equity.SHARES_GAP))


def book_growth_with_dividends(g: Grid, y: int) -> Val:
    """The change of the book value per share with what was paid out put back."""
    name = f"book_growth_with_dividends@{y}"
    if y <= FIRST:
        return missing(name, f"first_year_of_standard:{y}")
    if reason := g.crossed(y - 1, y, ("total_equity",)):
        return missing(name, reason)
    return calc(name, lambda new, paid, shares, old: div(new + paid / shares, old, "book_per_share") - 1,
                book_per_share(g, y), equity.dividends(g, y),
                blocks.recorded(g, "shares_outstanding", y, equity.SHARES_GAP), book_per_share(g, y - 1))


def revenue_to_equity(g: Grid, y: int) -> Val:
    """Revenue over total equity, both of the whole group: what the capital allows to write."""
    return calc(f"revenue_to_equity@{y}", lambda revenue, total: div(revenue, total, "total_equity"),
                figure(g, "insurance_revenue", y), g.v("total_equity", y))


# ---- solvency ------------------------------------------------------------------------------------------


def _qualifiers(g: Grid, measure: str, y: int) -> dict[str, str]:
    return dict((g.recorded(measure, y) or {}).get("qualifiers", {}))


def _on_its_basis(val: Val, qualifiers: dict[str, str]) -> Val:
    """A solvency figure says the perimeter, the model and the date it is of."""
    return val if val.value is None else replace(val, detail={**val.detail, **qualifiers})


def solvency_ratio(g: Grid, y: int) -> Val:
    return _on_its_basis(_recorded(g, "solvency_ratio", y), _qualifiers(g, "solvency_ratio", y))


def solvency_without_deferred_tax(g: Grid, y: int) -> Val:
    name = f"solvency_without_deferred_tax@{y}"
    own, required = _qualifiers(g, "own_funds", y), _qualifiers(g, "solvency_requirement", y)
    if own and required and own != required:  # a solo figure over a group one is no ratio
        return missing(name, QUALIFIERS_DIFFER)
    found = calc(name, lambda funds, scr, relief: div(funds, scr + relief, "solvency_requirement"),
                 _recorded(g, "own_funds", y), _recorded(g, "solvency_requirement", y),
                 _recorded(g, "scr_deferred_tax_adjustment", y))
    return _on_its_basis(found, own or required)


def solvency_ratio_unadjusted(g: Grid, y: int) -> Val:
    """The ratio without transitionals and adjustments. ``absent`` says the company uses none: there is no
    second ratio then, never one of zero."""
    name = f"solvency_ratio_unadjusted@{y}"
    entry = g.recorded("solvency_ratio_unadjusted", y)
    if entry is not None and entry["effect"] == "absent":
        return missing(name, NOT_USED, Status.NOT_MEANINGFUL)
    return _on_its_basis(_recorded(g, "solvency_ratio_unadjusted", y),
                         _qualifiers(g, "solvency_ratio_unadjusted", y))


def _half_amount(entry: dict[str, Any]) -> Decimal:
    """Half a unit of the last digit of each figure an amount was typed with, at its scale."""
    total = Decimal(0)
    for part in entry["printed"]:
        decimals = len(part["figure"].partition(".")[2])  # a comma separates thousands here
        total += Decimal(5) / Decimal(10) ** (decimals + 1) * SCALES[part["scale"] or "units"]
    return total


def solvency_check(g: Grid, y: int) -> dict[str, Any] | None:
    """The printed ratio against the own funds over the requirement, within the last digit printed and the
    rounding of the two amounts (spec B, «Checks»): 440.4 over 241.4 prints 182 %, and typed in whole millions
    they give 182.6 %. None where one of the three is not recorded, they are not of one perimeter, model and
    date, or the requirement is not above what it was rounded by."""
    entries = [g.recorded(measure, y) for measure in ("solvency_ratio", "own_funds", "solvency_requirement")]
    if any(entry is None or entry["value"] is None or not entry["printed"] for entry in entries):
        return None
    ratio, own, required = entries
    if not ratio.get("qualifiers") == own.get("qualifiers") == required.get("qualifiers"):
        return None
    funds, scr = Decimal(own["value"]), Decimal(required["value"])
    off, scr_off = _half_amount(own), _half_amount(required)
    if scr <= scr_off:
        return None
    bounds = [f / s for f in (funds - off, funds + off) for s in (scr - scr_off, scr + scr_off)]
    half = _half_unit(ratio["printed"][0]["figure"])
    agrees = min(bounds) - half <= Decimal(ratio["value"]) <= max(bounds) + half
    return {"printed": ratio["value"], "computed": str(funds / scr), "agrees": agrees}


# ---- the combined ratio against its definitions ---------------------------------------------------------

DECLARED = {"net": filed.NET, "costs": filed.COSTS, "gross": filed.GROSS}  # --reinsurance -> the definition


def combined_check(g: Grid, y: int) -> dict[str, Any] | None:
    """Which of the three definitions gives the printed ratio (spec B, «Checks»). None without a printed
    ratio. It is ``proven`` only when every definition could be tried, exactly one gives the figure and the
    denominator is known; ``reason`` says which of these fails."""
    entry = g.recorded("combined_ratio", y)
    if entry is None or not entry["printed"]:
        return None
    qualifiers = entry.get("qualifiers", {})
    revenue = figure(g, "insurance_revenue", y)
    base = (_recorded(g, "combined_ratio_base", y) if g.recorded("combined_ratio_base", y) else revenue).value
    result = underwriting_result(g, y).value
    if qualifiers.get("other_expenses") == "in" and result is not None:
        other = _recorded(g, "non_attributable_expenses", y).value
        result = None if other is None else result - other
    ceded = _recorded(g, "reinsurance_expense", y).value
    reinsurance = figure(g, "reinsurance_result", y).value
    names = (filed.NET, filed.COSTS, filed.GROSS)
    if ceded == 0 and reinsurance == 0:  # with no reinsurance the three definitions are one
        names = (filed.COSTS,)
    formulas = {}
    if base is not None and result is not None and base > 0:
        every = filed.combined_formulas(result, base, ceded, reinsurance)
        formulas = {name: value for name, value in every.items() if name in names}
    printed = entry["printed"][0]["figure"]
    reproduce = filed.reproduces(Decimal(entry["value"]), printed, formulas)
    declared = DECLARED.get(qualifiers.get("reinsurance"))
    untried = [n for n in names if n not in formulas]
    based = (len(names) == 1 or qualifiers.get("denominator") == "accounts"
             or g.recorded("combined_ratio_base", y) is not None)  # another base could give another one
    reason = ("combined_untried" if untried else "combined_none" if not reproduce
              else "combined_several" if len(reproduce) > 1
              else None if based else "combined_denominator_unknown")
    return {"reproduce": reproduce, "untried": untried, "tried": list(formulas), "proven": reason is None,
            "reason": reason,
            "declared_differs": bool(reproduce) and declared is not None and len(names) > 1
            and declared not in reproduce}


PARTS = ("loss_ratio", "expense_ratio")


def _half_unit(printed: str) -> Decimal:
    """Half a unit of the last digit of a percentage as it was typed, as a fraction."""
    text = printed.strip().rstrip("%").strip().replace(",", ".")
    decimals = len(text.split(".")[1]) if "." in text else 0
    return Decimal(5) / Decimal(10) ** (decimals + 3)


def parts_check(g: Grid, y: int) -> dict[str, Any] | None:
    """The two printed parts against the printed combined ratio, within the rounding of the three (spec of
    insurers, B: «they must add up to it»). None where one of the three is not recorded, or a part says a
    qualifier that is not the combined ratio's. A difference is said, and no figure is corrected."""
    entries = [g.recorded(measure, y) for measure in ("combined_ratio", *PARTS)]
    if any(entry is None or entry["value"] is None or not entry["printed"] for entry in entries):
        return None
    combined, *parts = entries
    said = combined.get("qualifiers", {})
    if any(said.get(key) != value for part in parts for key, value in part.get("qualifiers", {}).items()):
        return None
    total = sum(Decimal(part["value"]) for part in parts)
    allowed = sum(_half_unit(entry["printed"][0]["figure"]) for entry in entries)
    return {"sum": str(total), "printed": combined["value"],
            "agrees": abs(total - Decimal(combined["value"])) <= allowed}


# ---- the block of the analysis ---------------------------------------------------------------------------

SERIES: dict[str, Callable[[Grid, int], Val]] = {
    "insurance_revenue": lambda g, y: figure(g, "insurance_revenue", y),
    "insurance_revenue_growth": revenue_growth,
    "gross_written_premiums": lambda g, y: _recorded(g, "gross_written_premiums", y),
    "written_premiums_growth": written_growth,
    "underwriting_result": underwriting_result,
    "underwriting_margin": underwriting_margin,
    "underwriting_margin_after_other": underwriting_margin_after_other,
    "combined_ratio": lambda g, y: _recorded(g, "combined_ratio", y),
    "loss_ratio": lambda g, y: _recorded(g, "loss_ratio", y),
    "expense_ratio": lambda g, y: _recorded(g, "expense_ratio", y),
    "float": float_,
    "float_cost": float_cost,
    "past_claims_estimate": lambda g, y: _recorded(g, "past_claims_estimate", y),
    "past_claims_points": past_claims_points,
    "risk_adjustment_service_change": lambda g, y: _recorded(g, "risk_adjustment_service_change", y),
    "investment_yield": investment_yield,
    "owners_equity": owners_equity,
    "insurer_roe": roe,
    "book_per_share": book_per_share,
    "tbv_per_share": equity.tbv_per_share,
    "insurer_dividends": equity.dividends,
    "insurer_payout": equity.payout,
    "shares_outstanding_growth": share_growth,
    "book_growth_with_dividends": book_growth_with_dividends,
    "revenue_to_equity": revenue_to_equity,
    "solvency_ratio": solvency_ratio,
    "solvency_ratio_unadjusted": solvency_ratio_unadjusted,
    "solvency_without_deferred_tax": solvency_without_deferred_tax,
    "valuation_adjustments": lambda g, y: _recorded(g, "valuation_adjustments", y),
}
# the rows that say their own basis: own_funds stands for the ratio without the adjustment by deferred taxes
QUALIFIED = ("combined_ratio", "loss_ratio", "expense_ratio", "past_claims_estimate", "solvency_ratio",
             "solvency_ratio_unadjusted", "own_funds")


def comparable(years: list[int]) -> list[int]:
    return [y for y in years if y >= FIRST]


def _old_tag(name: str, found: dict[str, str | None], concept: str) -> Val:
    if concept not in found:
        return missing(name, NOT_TAGGED)
    if found[concept] is None:  # two different figures: a conflict, not an untagged one
        return missing(name, TAG_CONFLICT, Status.CONFLICT)
    return Val(name, Decimal(found[concept]), Status.OFFICIAL)


def _old_standard(g: Grid) -> dict[str, dict[str, Any]]:
    """The years before the new standard, each figure as it was published then."""
    out = {}
    for y in (y for y in g.years if y < FIRST):
        found = g.insurance.get(y, {})
        if (not {filed.OLD_PREMIUMS, filed.OLD_PROVISIONS} & set(found)  # a conflict is something to say
                and g.v("total_equity", y).value is None and g.v("net_profit", y).value is None):
            continue  # a year with none of the four: nothing to say of it
        tag = {name: _old_tag(f"{name}@{y}", found, concept)
               for name, concept in (("earned_premiums", filed.OLD_PREMIUMS),
                                     ("technical_provisions", filed.OLD_PROVISIONS))}
        ratio = g.recorded("combined_ratio", y)
        # one of the local rules is of the old standard too; only one of IFRS 17 is not
        new = ratio is not None and ratio.get("qualifiers", {}).get("accounts") == "ifrs17"
        old = ratio is not None and not new
        out[str(y)] = {
            "earned_premiums": tag["earned_premiums"].as_dict(),
            "combined_ratio": (_recorded(g, "combined_ratio", y) if old else missing(
                f"combined_ratio@{y}", "combined_ratio_of_the_new_standard" if new
                else "measure_not_recorded:combined_ratio")).as_dict(),
            "technical_provisions": tag["technical_provisions"].as_dict(),
            # total equity and consolidated profit: the split with the minorities is not read back there
            "equity": g.v("total_equity", y).as_dict(),
            "profit": g.v("net_profit", y).as_dict()}
        if old and out[str(y)]["combined_ratio"]["value"] is not None:
            # what the ratio is and where it is printed: it is in no other table
            out[str(y)]["combined_ratio_record"] = {
                "qualifiers": dict(ratio.get("qualifiers", {})), "definition": ratio.get("definition"),
                "definition_page": ratio.get("definition_page"),
                "page": next((p["page"] for p in ratio.get("printed", ())), None)}
    return out


def _minorities(g: Grid, y: int) -> bool:
    total, owners = g.v("net_profit", y).value, equity.owners_profit(g, y).value
    if total is None or owners is None or total <= 0:
        return False
    return total - owners > total * MINORITY_SHARE


def _assets_for_sale(g: Grid, y: int) -> bool:
    """Assets for sale at the closing; two filings that differ are not a zero."""
    found = g.insurance.get(y, {})
    name = filed.ASSETS_HELD_FOR_SALE
    return name in found and (found[name] is None or Decimal(found[name]) != 0)


BASIS = ("perimeter", "model", "as_of")


def _basis_differs(series: dict[str, dict[str, Any]]) -> dict[str, dict[str, dict[str, str]]]:
    """The years whose solvency figures are not all of one perimeter, model and date: what each is of."""
    names = ("solvency_ratio", "solvency_without_deferred_tax", "solvency_ratio_unadjusted")
    out = {}
    for year in series[names[0]]:
        said = {name: {key: cell["detail"][key] for key in BASIS if key in cell["detail"]}
                for name in names if "value" in (cell := series[name][year]) and cell["value"] is not None}
        if any(one != other for one in said.values() for other in said.values()):
            out[year] = said
    return out


def block(g: Grid, shown: list[int], m: mk.Market) -> dict[str, Any]:
    """``analysis["insurer"]``. ``shown``: the comparable years the report shows."""
    every = comparable(g.years)
    last = shown[-1]
    checks = {str(y): found for y in shown if (found := combined_check(g, y)) is not None}
    before, now = (g.recorded("risk_adjustment_confidence", y) for y in (last - 1, last))
    fell = before is not None and now is not None and Decimal(now["value"]) < Decimal(before["value"])
    series = {name: {str(y): fn(g, y).as_dict() for y in shown} for name, fn in SERIES.items()}
    return {
        "years": [str(y) for y in shown],
        "series": series,
        "solvency_basis_differs": _basis_differs(series),
        "span": margin_span(g, every),
        "closes": {str(y): g.period_end(y) for y in shown},
        "qualifiers": {measure: {str(y): _qualifiers(g, measure, y) for y in shown} for measure in QUALIFIED},
        "combined_checks": checks,
        "solvency_checks": {str(y): found for y in shown if (found := solvency_check(g, y)) is not None},
        "parts_checks": {str(y): found for y in shown if (found := parts_check(g, y)) is not None},
        "tag_differences": tag_differences(g, shown),
        "price": {"per": equity.per(g, last, m).as_dict(), "price_book": price_book(g, last, m).as_dict(),
                  "price_tbv": equity.price_tbv(g, last, m).as_dict()},
        "confidence_fall": {"from": before["value"], "to": now["value"]} if fell else None,
        "comparable_years": len(every),
        "minorities": _minorities(g, last),
        "assets_held_for_sale": _assets_for_sale(g, last),
        "old_standard": _old_standard(g),
    }


# ---- the acceptance test ---------------------------------------------------------------------------------

LIMIT_MIXED = Decimal("0.5")  # insurance liabilities over all liabilities
LIMIT_PAA = Decimal("0.9")  # of them, under the premium allocation approach


def acceptance(g: Grid) -> tuple[list[str], tuple[str, str, dict[str, str]] | None]:
    """The test of an insurer over its latest balance (spec A): what is missing to answer it, as phrases, and
    the refusal (code, message, extra) once a limit is failed. A figure in conflict is a missing one."""
    y = g.years[-1]
    total = g.v("total_liabilities", y).value
    owed = figure(g, "insurance_liabilities", y).value
    paa = _recorded(g, "paa_liabilities", y).value
    missing = []
    if total is None or total <= 0:
        missing.append(f"el total del pasivo de {y}")
        total = None
    if owed is None:
        missing.append(f"los pasivos por contratos de seguro de {y}")
    elif total is not None and owed > total:
        missing.append(f"unos pasivos por contratos de seguro de {y} que no superen el total del pasivo")
        owed = None
    if paa is None:
        missing.append(f"los pasivos de {y} medidos por el método de asignación de la prima")
    elif owed is not None and paa > owed * (1 + TAG_TOLERANCE):
        missing.append(f"unos pasivos por asignación de la prima de {y} que no superen los pasivos por "
                       "contratos de seguro")
        paa = None
    if owed is not None and total is not None and owed < total * LIMIT_MIXED:
        return missing, ("kind_refused", f"insurance liabilities are {owed / total:.0%} of all liabilities, "
                         "under half: a mixed company is not analysed as an insurer",
                         {"reason": "insurer_mixed"})
    if owed is not None and owed > 0 and paa is not None and paa < owed * LIMIT_PAA:
        return missing, ("kind_not_ready", f"{paa / owed:.0%} of the insurance liabilities are under the "
                         "premium allocation approach, under 90%: life and composite insurers are not "
                         "analysed", {})
    return missing, None
