"""Parts that say their place, parts of opposite sign and a percentage with a maximum of its own: the
machinery the catalogue of the banks and of the insurers marks its measures with."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import pytest
from printed_support import COSTS, INCOME, measure, recording

from valor import printed, report


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


PLACES = ("in_income", "in_costs", "treasury")
SHARES = "Acciones emitidas 1.000 y en autocartera (20)"
HEDGE = "Resultado de cobertura 30 y (12) millones"


def test_a_part_says_its_place_and_one_part_alone_is_enough(record):
    made = record(measure(places=PLACES), [INCOME], parts=["29.5@1:millions/in_income"])
    assert made.value == Decimal(29_500_000)
    assert made.as_entry()["printed"] == [
        {"figure": "29.5", "page": 1, "scale": "millions", "place": "in_income"}]


def test_a_part_without_a_place_is_stored_as_before(record):
    made = record(measure(), [INCOME, COSTS], parts=["29.5@1:millions", "4.0@1:millions"])
    assert made.as_entry()["printed"][0] == {"figure": "29.5", "page": 1, "scale": "millions"}
    assert made.value == Decimal(33_500_000)


def test_the_treasury_part_is_subtracted_whatever_its_sign(record):
    made = record(measure(unit="shares", places=("treasury",)), [SHARES],
                  parts=["1000@1:units", "20@1:units/treasury"])
    assert made.value == Decimal(980)


def test_treasury_shares_cannot_take_all_of_them(record):
    with pytest.raises(printed.PrintedMeasureError, match="not fewer than the shares issued"):
        record(measure(unit="shares", places=("treasury",)), [SHARES],
               parts=["20@1:units", "1000@1:units/treasury"])


def test_parts_of_opposite_sign_add_only_where_the_catalogue_says(record):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(measure(), [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert refused.value.code == "printed_measure_negative"
    made = record(measure(signed_parts=True), [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert made.value == Decimal(18_000_000)


def test_signed_parts_with_an_effect_keep_the_size_and_the_effect_says_the_way(record):
    definition = replace(measure(signed_parts=True), effect=True)
    made = record(definition, [HEDGE], parts=["12@1:millions", "30@1:millions"], effect="lowers")
    assert (made.value, made.effect) == (Decimal(18_000_000), "lowers")


def test_signed_parts_with_an_effect_that_sum_below_zero_keep_the_size(record):
    hedge = "Resultado de cobertura 12 y (30) millones"
    made = record(replace(measure(signed_parts=True), effect=True), [hedge],
                  parts=["12@1:millions", "30@1:millions"], effect="raises")
    assert (made.value, made.effect) == (Decimal(18_000_000), "raises")


def test_a_signed_part_takes_no_negative_option(record):
    with pytest.raises(printed.PrintedMeasureError, match="no --negative with --part"):
        record(measure(signed_parts=True, negative=True), [HEDGE], parts=["30@1:millions", "12@1:millions"],
               negative=True)


@pytest.mark.parametrize(("definition", "given", "message"), [
    (measure(), {"parts": ["29.5@1:millions/in_income", "4.0@1:millions"]}, "it takes no place"),
    (measure(places=PLACES), {"parts": ["29.5@1:millions/elsewhere"]}, "the place is one of in_income"),
    (measure(places=PLACES, place_required=True), {"parts": ["29.5@1:millions"]}, "says its place"),
    (measure(places=PLACES, place_required=True), {"value": "29.5", "scale": "millions", "page": 1},
     "--part, not --value"),
    (measure(), {"parts": ["29.5@1:millions"]}, "give from 2 to 8 parts"),
    (measure(), {"later": "4@1:millions/in_costs", "later_quote": COSTS, "later_page": 1,
                 "later_until": 2030, "value": "29.5", "scale": "millions", "page": 1}, "usage")])
def test_a_place_that_cannot_be_is_refused(record, definition, given, message):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME, COSTS], **given)
    assert refused.value.code == "usage"
    assert message == "usage" or message in str(refused.value)


@pytest.mark.parametrize(("maximum", "accepted"), [(300, True), (100, False)])
def test_each_percentage_has_its_own_maximum(record, maximum, accepted):
    definition = measure(unit="fraction", maximum=maximum)
    if accepted:
        made = record(definition, ["Ratio de cobertura 243,5 %"], value="243.5", page=1)
        assert made.value == Decimal("2.435")
        return
    with pytest.raises(printed.PrintedMeasureError, match="243.5 is over 100"):
        record(definition, ["Ratio de cobertura 243,5 %"], value="243.5", page=1)


def test_the_places_of_the_catalogue_are_read_as_a_tuple(tmp_path, monkeypatch):
    path = tmp_path / "m.toml"
    path.write_text('[[measure]]\nid = "x"\nlabel_es = "X"\nunit = "money"\ngroup = "value"\n'
                    'needs_definition = false\neffect = false\nread_by = "t"\nplaces = ["in_tax"]\n',
                    encoding="utf-8")
    monkeypatch.setattr(printed, "CATALOGUE", path)
    printed.catalogue.cache_clear()
    try:
        assert printed.catalogue()["x"].places == ("in_tax",)
    finally:
        printed.catalogue.cache_clear()


@pytest.mark.parametrize("parts", [["1000@1:units", "20@1:units"], ["1000@1:units"],
                                   ["1000@1:units/treasury", "20@1:units/treasury"],
                                   ["1000@1:units", "20@1:units", "20@1:units/treasury"]])
def test_shares_in_parts_are_one_issued_figure_less_the_treasury_ones(record, parts):
    with pytest.raises(printed.PrintedMeasureError, match="one figure of the shares issued") as refused:
        record(measure(unit="shares", places=("treasury",)), [SHARES], parts=parts)
    assert refused.value.code == "usage"


def test_a_signed_part_quoted_with_both_signs_is_refused_until_the_passage_is_narrower(record):
    parts = ["203@1:millions", "46@1:millions"]
    with pytest.raises(printed.PrintedMeasureError, match="both with and without a minus") as refused:
        record(measure(signed_parts=True), ["Importe bruto 203, reaseguro (46), y 46 del año anterior"],
               parts=parts)
    assert refused.value.code == "printed_measure_negative"
    made = record(measure(signed_parts=True), ["Importe bruto 203, reaseguro (46)"], parts=parts)
    assert made.value == Decimal(157_000_000)


def test_signed_parts_below_zero_are_kept_only_where_the_measure_can_be_below_zero(record):
    swapped = "Resultado de cobertura 12 y (30) millones"
    parts = ["12@1:millions", "30@1:millions"]
    with pytest.raises(printed.PrintedMeasureError, match="cannot be below zero") as refused:
        record(measure(signed_parts=True), [swapped], parts=parts)
    assert refused.value.code == "printed_measure_negative"
    made = record(measure(signed_parts=True, negative=True), [swapped], parts=parts)
    assert made.value == Decimal(-18_000_000)


def test_signed_parts_with_an_effect_that_add_up_to_nothing_are_refused(record):
    hedge = "Resultado de cobertura 30, (10) y (20) millones"
    with pytest.raises(printed.PrintedMeasureError, match="add up to nothing"):
        record(replace(measure(signed_parts=True), effect=True), [hedge],
               parts=["30@1:millions", "10@1:millions", "20@1:millions"], effect="lowers")


def shown(made, definition):
    """The cell «En el informe» of the row the report prints for that record."""
    cell = {"entry": made.as_entry(), "mark": "[C]", "value": format(made.value, "f"), "checks": []}
    return report._printed_row({"currency": "EUR"}, definition, "2025", cell)(None)[3]


def test_the_report_reads_the_treasury_shares_as_subtracted(record):
    definition = measure(unit="shares", places=("treasury",))
    made = record(definition, [SHARES], parts=["20@1:units/treasury", "1000@1:units"])
    assert shown(made, definition) == "−20 + 1.000"
    made = record(measure("other", unit="shares", places=("treasury",)), [SHARES],
                  parts=["1000@1:units", "20@1:units/treasury"])
    assert shown(made, definition) == "1.000 − 20"


def test_the_report_reads_a_part_of_the_opposite_sign_as_subtracted(record):
    definition = measure(signed_parts=True)
    made = record(definition, [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert shown(made, definition) == "30 millones − 12 millones"
    assert [p.get("subtracted") for p in made.as_entry()["printed"]] == [None, True]


@pytest.mark.parametrize(("quote", "effect", "cell"), [
    (HEDGE, "raises", "30 millones − 12 millones"),
    ("Resultado de cobertura 12 y (30) millones", "lowers", "30 millones − 12 millones (resta)")])
def test_the_parts_of_a_signed_effect_add_up_to_the_size_the_row_shows(record, quote, effect, cell):
    definition = replace(measure(signed_parts=True), effect=True)
    made = record(definition, [quote], parts=["30@1:millions", "12@1:millions"], effect=effect)
    assert shown(made, definition) == cell


def test_the_parts_that_are_added_read_as_before(record):
    definition = measure()
    made = record(definition, [INCOME, COSTS], parts=["29.5@1:millions", "4.0@1:millions"])
    assert shown(made, definition) == "29,5 millones + 4,0 millones"
    assert all("subtracted" not in p for p in made.as_entry()["printed"])
