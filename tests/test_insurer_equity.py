"""The figures on the equity of the owners, solvency and the combined ratio (spec of insurers, B and C)."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from insurer_support import SOLO, YEARS, grid, record, records
from metric_support import C

from valor import insurer as filed
from valor.metrics import insurer
from valor.model import NO_FILING_FOR_YEAR


def values(fn, years=YEARS, g=None):
    return [round(float(found.value), 4) if found.value is not None else found.reason
            for found in (fn(g or grid(), y) for y in years)]


def test_the_return_the_book_and_what_grows():
    assert values(insurer.roe)[1:] == [-0.0235, 0.1684, 0.1714]
    assert values(insurer.roe)[0] == "first_year_of_standard:2022"
    assert values(insurer.book_per_share) == [4.0, 4.5, 5.0, 5.4455]
    assert values(insurer.book_growth_with_dividends)[1:] == [0.125, 0.2, 0.1782]
    assert values(insurer.revenue_to_equity) == [2.5, 2.4444, 2.4, 2.3636]
    assert values(insurer.share_growth, [2024, 2025]) == [0.0, 0.01]


def test_a_hybrid_nobody_answered_is_no_book_value():
    g = grid(entries=records(without=[("hybrid_capital", 2025)]))
    assert insurer.book_per_share(g, 2025).value is None
    assert insurer.roe(g, 2025).value is None
    held = records(extra=[record("hybrid_capital", 2025, 50)])
    assert insurer.book_equity(grid(entries=held), 2025).value == 500


def test_a_year_only_brought_as_a_comparative_has_no_minorities():
    lines = {"minorities_bs": [C(None, reason=NO_FILING_FOR_YEAR), C(None), 0, 0]}
    assert insurer.owners_equity(grid(lines=lines), 2022).value == 400
    conflict = {"minorities_bs": [C(None, reason=NO_FILING_FOR_YEAR), C(None, reason="conflict"), 0, 0]}
    assert insurer.owners_equity(grid(lines=conflict), 2022).value is None


def test_an_owners_equity_that_differs_from_the_total_is_no_year_without_minorities():
    lines = {"minorities_bs": [C(None, reason=NO_FILING_FOR_YEAR), C(None), 0, 0],
             "equity_attrib": [380, 450, 500, 550]}  # 400 in total: 20 belong to somebody else
    assert insurer.owners_equity(grid(lines=lines), 2022).value is None
    same = {**lines, "equity_attrib": [400, 450, 500, 550]}
    assert insurer.owners_equity(grid(lines=same), 2022).value == 400


def check(**given):
    ratio = given.pop("ratio")
    extra = [record("combined_ratio", 2025, D(ratio) / 100, figure=ratio,
                    **{"reinsurance": "costs", "discounted": "no", "accounts": "ifrs17",
                       "denominator": given.pop("denominator", "own"), "other_expenses": "out"})]
    extra += [record(name, 2025, value) for name, value in given.pop("also", {}).items()]
    return insurer.combined_check(grid(entries=records(extra=extra), **given), 2025)


def test_the_printed_ratio_against_the_three_definitions():
    # T = 120; base 1250: costs 90.4, net of 30 ceded 90.16, gross 88.8
    found = check(ratio="90.4", also={"combined_ratio_base": 1250, "reinsurance_expense": 30})
    assert (found["reproduce"], found["proven"], found["untried"]) == ([filed.COSTS], True, [])
    # without the base D is the revenue of 1300 and only net on both sides fits: not proven
    found = check(ratio="90.6", also={"reinsurance_expense": 30})
    assert (found["reproduce"], found["proven"]) == ([filed.NET], False)
    assert found["declared_differs"]
    both = check(ratio="90.8", denominator="accounts", also={"reinsurance_expense": 1})
    assert (sorted(both["reproduce"]), both["proven"]) == (sorted([filed.NET, filed.COSTS]), False)
    none = check(ratio="80.0", also={"reinsurance_expense": 30})
    assert none["reproduce"] == []


def test_a_definition_with_a_term_missing_is_named_as_not_tried():
    assert check(ratio="90.6")["untried"] == [filed.NET]
    nothing_ceded = check(ratio="90.8", also={"reinsurance_expense": 0},
                          changed={filed.REINSURANCE: {2025: 0}})
    assert (nothing_ceded["tried"], nothing_ceded["proven"]) == ([filed.COSTS], True)
    assert insurer.combined_check(grid(), 2025) is None


def test_solvency_without_the_tax_adjustment_over_one_perimeter_only():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    found = insurer.solvency_without_deferred_tax(grid(entries=records(extra=extra)), 2025)
    assert round(float(found.value), 4) == 1.6667
    extra[1] = record("solvency_requirement", 2025, 150, **{**own, "perimeter": "group"})
    found = insurer.solvency_without_deferred_tax(grid(entries=records(extra=extra)), 2025)
    assert (found.value, found.reason) == (None, insurer.QUALIFIERS_DIFFER)


def test_a_company_without_transitionals_has_no_second_ratio_of_zero():
    absent = records(extra=[record("solvency_ratio_unadjusted", 2025, effect="absent")])
    found = insurer.solvency_ratio_unadjusted(grid(entries=absent), 2025)
    assert (found.value, found.reason) == (None, insurer.NOT_USED)
    given = records(extra=[record("solvency_ratio_unadjusted", 2025, D("1.5"))])
    assert insurer.solvency_ratio_unadjusted(grid(entries=given), 2025).value == D("1.5")


@pytest.mark.parametrize(("own", "figure", "agrees"), [(300, "200", True), (301, "200", False)])
def test_the_printed_solvency_ratio_against_own_funds_over_the_requirement(own, figure, agrees):
    given = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, own, figure=str(own), **given),
             record("solvency_requirement", 2025, 150, figure="150", **given),
             record("solvency_ratio", 2025, D("2"), figure=figure, **given)]
    found = insurer.solvency_check(grid(entries=records(extra=extra)), 2025)
    assert found["agrees"] is agrees


def test_no_solvency_check_across_perimeters_or_without_one_of_the_three():
    given = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("own_funds", 2025, 300, figure="300", **given),
             record("solvency_requirement", 2025, 150, figure="150", **{**given, "perimeter": "group"}),
             record("solvency_ratio", 2025, D("2"), figure="200", **given)]
    assert insurer.solvency_check(grid(entries=records(extra=extra)), 2025) is None
    assert insurer.solvency_check(grid(), 2025) is None


def test_the_coupon_of_a_hybrid_comes_out_of_the_profit_of_the_owners():
    plain = grid()
    paid = grid(entries=records(extra=[record("hybrid_coupon", 2025, 10, effect="raises")]))
    mean = (insurer.book_equity(plain, 2024).value + insurer.book_equity(plain, 2025).value) / 2
    less = insurer.roe(plain, 2025).value - insurer.roe(paid, 2025).value
    assert round(float(less), 6) == round(float(10 / mean), 6) > 0

@pytest.mark.parametrize(("expense", "agrees"), [("21.0", True), ("21.1", True), ("21.2", False)])
def test_the_two_parts_against_the_combined_ratio_within_what_the_three_round(expense, agrees):
    def printed_pct(measure, figure, **qualifiers):
        return record(measure, 2025, D(figure) / 100, figure=figure, **qualifiers)

    parts = [printed_pct("combined_ratio", "92.6", reinsurance="net"), printed_pct("loss_ratio", "71.6"),
             printed_pct("expense_ratio", expense)]
    found = insurer.parts_check(grid(entries=records(extra=parts)), 2025)
    assert (found["agrees"], D(found["printed"])) == (agrees, D("0.926"))
    other = [parts[0], parts[1], printed_pct("expense_ratio", expense, reinsurance="gross")]
    assert insurer.parts_check(grid(entries=records(extra=other)), 2025) is None
    assert insurer.parts_check(grid(entries=records(extra=parts[:2])), 2025) is None
