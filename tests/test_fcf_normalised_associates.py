"""A4: what the associates paid, not what they were accounted for. Figures by hand."""

from decimal import Decimal

import pytest
from metric_support import C, grid

from valor.metrics.normalised import associates
from valor.model import Flag
from valor.reasons import cell_sentence, explain, name_es

D = Decimal
Y = [2022, 2023]


def world(**lines):
    return grid({"revenue": [1, 1], **lines}, years=Y)


def test_rule_1_the_undistributed_result_is_the_whole_adjustment_ignoring_the_other_values():
    g = world(associates_undistributed=[0, 800], associates_share=[0, 999], associates_dividends=[0, 1])
    out = associates(g, 2023)
    assert out.value == D(-800) and Flag.JUDGEMENT not in out.flags


def test_rule_2_dividends_less_result_when_both_are_tagged():
    out = associates(world(associates_share=[0, 300], associates_dividends=[0, 120]), 2023)
    assert out.value == D(-180)


def test_rule_2_with_a_zero_result_and_a_dividend_adds_the_dividend():
    out = associates(world(associates_share=[0, 0], associates_dividends=[0, 50]), 2023)
    assert out.value == D(50)


def test_rule_3_a_result_without_dividends_takes_the_whole_result_out_judged():
    out = associates(world(associates_share=[0, 300]), 2023)
    assert out.value == D(-300)
    assert Flag.JUDGEMENT in out.flags and "associates_dividends_not_tagged" in out.notes


def test_rule_4_dividends_without_the_result_adjust_nothing_judged():
    out = associates(world(associates_dividends=[0, 50]), 2023)
    assert out.value == D(0)
    assert Flag.JUDGEMENT in out.flags and "associates_share_not_tagged" in out.notes


def test_rule_5_nothing_tagged_is_a_plain_assumed_zero():
    out = associates(world(), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags
    assert {"assumed_zero:associates_share@2023", "assumed_zero:associates_dividends@2023"} <= set(out.notes)


def test_rule_5_a_tagged_zero_result_without_dividends_is_not_judged():
    out = associates(world(associates_share=[0, 0]), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags


def test_a_gap_in_the_undistributed_result_is_a_gap_of_the_term():
    out = associates(world(associates_undistributed=[0, C(None, reason="conflict")]), 2023)
    assert out.value is None


def test_a_conflict_gap_in_the_share_names_the_term_and_says_why():
    gap = C(None, reason="conflict")
    out = associates(world(associates_share=[0, gap], associates_dividends=[0, 5]), 2023)
    assert out.value is None
    assert out.name == "associates_adjustment@2023"
    assert out.reason == "missing_input:associates_share@2023(conflict)"


@pytest.mark.parametrize("reason", ["conflict", "no_mapping", "not_read_in_pdf", "label_collision"])
def test_a_share_that_is_a_gap_of_any_reason_is_a_gap_of_the_term(reason):
    out = associates(world(associates_share=[0, C(None, reason=reason)], associates_dividends=[0, 5]), 2023)
    assert out.value is None


@pytest.mark.parametrize("reason", ["conflict", "no_mapping", "not_read_in_pdf", "label_collision"])
def test_dividends_that_are_a_gap_of_any_reason_are_a_gap_of_the_term(reason):
    out = associates(world(associates_share=[0, 5], associates_dividends=[0, C(None, reason=reason)]), 2023)
    assert out.value is None


def test_rule_1_does_not_read_the_other_two_even_when_they_are_gaps():
    gap = C(None, reason="conflict")
    out = associates(world(associates_undistributed=[0, 800], associates_share=[0, gap],
                           associates_dividends=[0, gap]), 2023)
    assert out.value == D(-800)


def test_rule_1_undistributed_alone_with_the_others_untagged():
    out = associates(world(associates_undistributed=[0, 500]), 2023)
    assert out.value == D(-500) and Flag.JUDGEMENT not in out.flags


def test_rule_1_a_loss_of_the_associates_is_added_back():
    assert associates(world(associates_undistributed=[0, -80]), 2023).value == D(80)


def test_rule_3_a_loss_without_dividends_is_added_back_judged():
    out = associates(world(associates_share=[0, -300]), 2023)
    assert out.value == D(300) and Flag.JUDGEMENT in out.flags


def test_rule_2_a_loss_with_a_dividend_adds_both():
    out = associates(world(associates_share=[0, -100], associates_dividends=[0, 20]), 2023)
    assert out.value == D(120)


def test_rule_2_a_tagged_zero_dividend_is_a_dividend_not_a_missing_one():
    out = associates(world(associates_share=[0, 300], associates_dividends=[0, 0]), 2023)
    assert out.value == D(-300) and Flag.JUDGEMENT not in out.flags


def test_a_tagged_zero_undistributed_result_is_rule_1_and_adds_nothing():
    out = associates(world(associates_undistributed=[0, 0], associates_share=[0, 300],
                           associates_dividends=[0, 120]), 2023)
    assert out.value == D(0)


def test_the_term_is_named_by_year_and_has_a_spanish_name():
    out = associates(world(associates_share=[0, 300], associates_dividends=[0, 120]), 2023)
    assert out.name == "associates_adjustment@2023"
    assert name_es(out.name) == "Ajuste por participadas"


def test_a_tagged_zero_dividend_without_a_result_is_a_plain_zero():
    out = associates(world(associates_dividends=[0, 0]), 2023)
    assert out.value == D(0) and Flag.JUDGEMENT not in out.flags


def test_the_two_notes_and_the_name_say_what_the_rule_did():
    said = {
        "associates_dividends_not_tagged": "la empresa no etiqueta los dividendos cobrados de sus "
                                           "participadas: el FCF normalizado quita su resultado por "
                                           "puesta en equivalencia y no suma ninguno",
        "associates_share_not_tagged": "la empresa etiqueta dividendos cobrados de participadas pero no "
                                       "su resultado por puesta en equivalencia: el FCF normalizado no "
                                       "ajusta ninguno de los dos",
    }
    for code, text in said.items():
        assert explain(code) == text and cell_sentence(code) == text
    assert name_es("associates_adjustment") == "Ajuste por participadas"
