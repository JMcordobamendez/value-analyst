"""A3: impairments added back without counting one twice. Every figure is computed by hand."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.normalised import DA_WITH_IMPAIRMENTS, IMPAIRMENT_LINES, impairments, recurs
from valor.model import Flag

D = Decimal
Y = [2022, 2023]


def world(**lines):
    return grid({"da_total": [100, 100], **lines}, years=Y)


def test_nothing_tagged_adds_nothing_and_says_it_was_assumed():
    out = impairments(world(), 2023)
    assert out.value == D(0)
    assert {f"assumed_zero:{line}@2023" for line in IMPAIRMENT_LINES} <= set(out.notes)


def test_one_tagged_line_is_added_back_whole_and_plain():
    out = impairments(world(impairment_goodwill=[0, 40]), 2023)
    assert out.value == D(40) and Flag.JUDGEMENT not in out.flags
    assert not [n for n in out.notes if n.startswith("impairments_")]


def test_a_net_reversal_alone_lowers_the_figure():
    out = impairments(world(impairments=[0, -223]), 2023)
    assert out.value == D(-223)


def test_several_positive_lines_give_the_largest_judged_and_noted():
    # Coca-Cola 2024: 63, 886 and 6, nothing says whether one holds another
    out = impairments(world(impairments=[0, 63], impairment_intangibles=[0, 886],
                            impairment_goodwill=[0, 6]), 2023)
    assert out.value == D(886)
    assert Flag.JUDGEMENT in out.flags and "impairments_largest_of_several" in out.notes


def test_a_reversal_among_several_takes_the_wide_line_alone():
    out = impairments(world(impairments=[0, 100], impairment_goodwill=[0, -30]), 2023)
    assert out.value == D(100)
    assert Flag.JUDGEMENT in out.flags and "impairments_wide_line_only" in out.notes


def test_a_reversal_among_several_without_the_wide_line_is_a_gap():
    out = impairments(world(impairment_goodwill=[0, 50], impairment_intangibles=[0, -20]), 2023)
    assert out.value is None and out.reason == "impairments_mixed_signs"


def test_a_da_that_already_holds_the_impairments_adds_nothing_whatever_else_is_tagged():
    g = grid({"da_total": [C(100, concept=DA_WITH_IMPAIRMENTS)] * 2, "impairments": [0, 500]}, years=Y)
    out = impairments(g, 2023)
    assert out.value == D(0) and "impairments_inside_da" in out.notes


def test_a_line_that_is_a_gap_makes_the_whole_term_a_gap():
    out = impairments(world(impairments=[0, C(None, reason="conflict")]), 2023)
    assert out.value is None


def amounts(*values):
    years = list(range(2019, 2019 + len(values)))
    return grid({"da_total": [1] * len(values), "impairment_goodwill": list(values)}, years=years)


def test_three_of_the_last_five_years_recur():
    assert recurs(amounts(10, 0, 5, 0, 7), 2023) is True


def test_two_of_the_last_five_years_do_not_recur():
    assert recurs(amounts(10, 0, 0, 0, 7), 2023) is False


def test_only_the_last_five_years_count():
    assert recurs(amounts(5, 5, 5, 0, 0, 0, 0), 2025) is False
