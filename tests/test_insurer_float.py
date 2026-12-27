"""The money of the policyholders, what it costs, past claims and investments (spec of insurers, C)."""

from __future__ import annotations

from insurer_support import YEARS, grid, record, records
from metric_support import C

from valor import insurer as filed
from valor.metrics import insurer
from valor.model import Status
from valor.reasons import cell_sentence, name_es


def values(fn, g, years=YEARS):
    return [round(float(found.value), 4) if found.value is not None else found.reason
            for found in (fn(g, y) for y in years)]


def test_the_float_and_what_it_cost():
    g = grid()
    assert values(insurer.float_, g) == [450, 540, 630, 720]
    # 75 over 495, then a profit of underwriting larger than the interest: a negative cost
    assert values(insurer.float_cost, g) == ["first_year_of_standard:2022", 0.1515, -0.1624, -0.1704]


def test_a_part_nobody_answered_is_a_gap_and_a_tagged_zero_is_no_answer():
    g = grid(entries=records(without=[("insurance_assets", 2025)]), changed={filed.ASSETS: {2025: 0}})
    found = insurer.float_(g, 2025)
    assert found.value is None and "insurance_assets" in found.reason
    no_reinsurance = grid(entries=records(without=[("reinsurance_assets", 2025)]),
                          changed={filed.REINSURANCE_ASSETS: {2025: 80}})
    assert insurer.float_(no_reinsurance, 2025).value is None  # its tag may hold only a part


def test_what_is_owed_to_the_company_is_taken_off_and_what_it_owes_the_reinsurers_is_added():
    extra = [record("insurance_assets", 2025, 10), record("reinsurance_liabilities", 2025, 7)]
    assert insurer.float_(grid(entries=records(extra=extra)), 2025).value == 800 - 10 - 80 + 7


def test_none_recorded_against_a_tag_above_zero_is_a_conflict_too():
    """``records()`` says there are no insurance assets; here the filing tags 9."""
    found = insurer.float_(grid(changed={filed.ASSETS: {2025: 9}}), 2025)
    assert found.value is None and "insurance_record_against_tag:insurance_assets:9:absent" in found.reason
    part = insurer.figure(grid(entries=records(extra=[record("reinsurance_assets", 2025, effect="absent")]),
                               changed={filed.REINSURANCE_ASSETS: {2025: 9}}), "reinsurance_assets", 2025)
    assert part.status == Status.CONFLICT  # a tag that holds only a part says there is something


def test_a_liability_tagged_at_zero_is_not_the_liability():
    changed = {filed.LIABILITIES: {2025: 0}, filed.ISSUED_LIABILITIES: {2025: 800}}
    assert insurer.float_(grid(changed=changed), 2025).value == 720
    assert insurer.float_(grid(changed={filed.LIABILITIES: {2025: 0}}), 2025).value is None


def test_a_mean_float_of_exactly_zero_has_no_cost():
    owed = [record("reinsurance_assets", y, value) for y, value in ((2024, 700), (2025, 800))]
    entries = records(extra=owed)
    assert insurer.float_cost(grid(entries=entries), 2025).reason == insurer.FLOAT_NOT_POSITIVE


def test_what_cannot_be_read_is_not_said_to_have_moved():
    conflict = C(None, status=Status.CONFLICT, reason="two_values")
    for given in ({"lines": {"discontinued_ops": [0, 0, 0, conflict]}},
                  {"changed": {filed.HELD_FOR_SALE: {2024: None}}}):
        g = grid(**given)
        for found in (insurer.float_cost(g, 2025), insurer.investment_yield(g, 2025)):
            assert (found.value, found.reason) == (None, insurer.MOVED_UNKNOWN), given
        joined = records(extra=[record("insurance_finance_result", 2025, -5, rates="joined")])
        assert insurer.float_cost(grid(entries=joined, **given), 2025).reason == insurer.NOT_SPLIT
    assert "cartera movida" not in cell_sentence(insurer.MOVED_UNKNOWN)
    both = {"lines": {"discontinued_ops": [0, 0, 0, conflict]}, "changed": {filed.HELD_FOR_SALE: {2025: 9}}}
    assert insurer.float_cost(grid(**both), 2025).reason == insurer.MOVED  # one of the two says it did


def test_the_name_of_the_past_claims_in_points_says_which_sign_is_a_gain():
    assert "+" in name_es("past_claims_points") and "mejora" in name_es("past_claims_points")


def test_no_cost_when_rates_are_joined_or_a_portfolio_moved():
    joined = records(extra=[record("insurance_finance_result", 2025, -5, rates="joined")])
    assert insurer.float_cost(grid(entries=joined), 2025).reason == insurer.NOT_SPLIT
    for moved in ({"discontinued_ops": [0, 0, 0, 7]},):
        assert insurer.float_cost(grid(lines=moved), 2025).reason == insurer.MOVED
        assert insurer.float_cost(grid(lines=moved, entries=joined), 2025).reason == insurer.NOT_SPLIT_MOVED
        assert insurer.investment_yield(grid(lines=moved), 2025).reason == insurer.MOVED
    for_sale = grid(changed={filed.HELD_FOR_SALE: {2024: 9}})
    assert insurer.float_cost(for_sale, 2025).reason == insurer.MOVED
    perimeter = [{"id": "perimeter", "first_fiscal_year": 2025, "lines": []}]
    assert insurer.float_cost(grid(events=perimeter), 2025).reason == insurer.MOVED


def test_a_float_that_is_not_positive_has_no_cost():
    entries = records(extra=[record("reinsurance_assets", y, 900) for y in (2024, 2025)])
    assert insurer.float_cost(grid(entries=entries), 2025).reason == insurer.FLOAT_NOT_POSITIVE


def test_past_claims_keep_their_sign_and_an_absent_year_is_its_own_zero():
    g = grid()
    assert values(insurer.past_claims_points, g) == [0.01, -0.0182, 0.025, 0.0308]
    absent = grid(entries=records(extra=[record("past_claims_estimate", 2025, effect="absent")]))
    assert insurer.past_claims_points(absent, 2025).value == 0  # not the figure of the year before
    silent = grid(entries=records(without=[("past_claims_estimate", 2025)]))
    assert insurer.past_claims_points(silent, 2025).value is None


def test_the_yield_over_the_mean_invested():
    assert values(insurer.investment_yield, grid()) == ["first_year_of_standard:2022", 0.0314, 0.0313, 0.0312]
    g = grid(entries=records(without=[("invested_assets", 2024)]))
    assert insurer.investment_yield(g, 2025).value is None


def test_tryg_the_float_cost_with_the_interest_only():
    """Tryg 2025, typed by hand (spec of insurers, «Acceptance»): a result of 7,945, a finance result of the
    insurance contracts of -1,016 and +42, and a float of 44,959 at the close and 44,477 on average."""
    extra = [record("insurance_finance_result", 2025, -1016 + 42, rates="excluded")]
    extra += [record("reinsurance_assets", y, effect="absent") for y in (2024, 2025)]
    changed = {filed.LIABILITIES: {2024: 43995, 2025: 44959}, filed.REVENUE: {2025: 41515},
               filed.EXPENSES: {2025: 32795}, filed.RESULT: {2025: 7945}, filed.REINSURANCE: {2025: -775}}
    g = grid(entries=records(extra=extra), changed=changed)
    assert insurer.float_(g, 2025).value == 44959
    assert f"{insurer.float_cost(g, 2025).value * 100:.1f}" == "-15.7"
