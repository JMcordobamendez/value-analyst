"""Parts that say their place, parts of opposite sign and a percentage with a maximum of its own: the
machinery the catalogue of the banks and of the insurers marks its measures with."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal

import printed_support
import pytest
from printed_support import COSTS, INCOME, measure, recording

from valor import printed, report
from valor.interrogation import _listed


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
    (measure(), {"parts": ["29.5@1:millions"]}, "give from 2 to 8 parts")])
def test_a_place_that_cannot_be_is_refused(record, definition, given, message):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME, COSTS], **given)
    assert refused.value.code == "usage"
    assert message in str(refused.value), str(refused.value)


def test_the_later_figure_takes_no_place(record):
    with pytest.raises(printed.PrintedMeasureError, match="it takes no place") as refused:
        record(measure("debt_due_3y"), [INCOME, COSTS], value="29.5", scale="millions", page=1,
               later="4@1:millions/in_costs", later_quote=COSTS, later_page=1, later_until=2030)
    assert refused.value.code == "usage"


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


# 30 and a second figure of 12 printed with a sign: 18, or a refusal; never 42
MINUS_FORMS = ["-12", "\u201312", "(12)", "(EUR 12)", "(\u20ac12)", "(12 millones)", "(12 millones de euros)",
               "-\u20ac12", "\u20ac -12"]
# a dash with a space after it may only separate the figure from its words
SPACED = ["- 12", "\u2013 12", "\u2212 12", "\u2013 EUR 12", "- \u20ac12", "-\u20ac 12"]
UNSURE = ["12-", "[12]", "(12", "12)", "(de 12)", "(12 en 2024)", "2024 - 12", "2024 -12", "(4) - 12",
          "neto- 12",
          "-(12)", "- (12", "12 - neto", "5 % - 12", *SPACED]


@pytest.fixture
def signed_record(tmp_path, monkeypatch):
    """``record`` on a page that prints the line asked for."""
    def run(second, sign="", line=None):
        line = line or f"Cobertura bruta 30 millones y ajuste {second} fin"
        monkeypatch.setattr(printed_support, "PAGE", printed_support.page_of((line,)))
        made = recording(tmp_path, monkeypatch)
        record = next(made)
        try:
            return record(measure(signed_parts=True), [line], parts=["30@1:millions", f"{sign}12@1:millions"])
        finally:
            made.close()
    return run


@pytest.mark.parametrize("form", MINUS_FORMS)
def test_a_negative_part_that_is_certain_is_subtracted(signed_record, form):
    assert signed_record(form).value == Decimal(18_000_000)


@pytest.mark.parametrize("form", UNSURE)
def test_a_sign_that_is_not_certain_is_refused_and_never_guessed(signed_record, form):
    with pytest.raises(printed.PrintedMeasureError, match="its sign cannot be told") as refused:
        signed_record(form)
    assert refused.value.code == "printed_measure_negative"


@pytest.mark.parametrize("form", ["2024-12", "IFRS-12"])
def test_a_dash_that_joins_the_figure_to_what_is_before_leaves_no_whole_figure(signed_record, form):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        signed_record(form)
    assert refused.value.code == "printed_measure_figure_not_quoted"


@pytest.mark.parametrize("text", ["12", "12 millones", "en la sociedad no-vida 12", "(neto) 12",
                                  "12 millones (nota 4)", "coste-beneficio de 12"])
def test_a_part_with_no_sign_near_it_is_added(signed_record, text):
    assert signed_record(text).value == Decimal(42_000_000)


TREASURY_MONEY = measure(places=("treasury",))


@pytest.mark.parametrize(("definition", "kept"), [(TREASURY_MONEY, None),
                                                  (measure(places=("treasury",), negative=True), -15)])
def test_the_treasury_part_of_money_can_leave_it_below_zero_only_if_the_measure_can(record, definition, kept):
    parts = ["5@1:millions", "20@1:millions/treasury"]
    quotes = ["Importe de 5 y en autocartera 20 millones"]
    if kept is None:
        with pytest.raises(printed.PrintedMeasureError, match="below zero") as refused:
            record(definition, quotes, parts=parts)
        assert refused.value.code == "printed_measure_negative"
        return
    assert record(definition, quotes, parts=parts).value == Decimal(kept * 1_000_000)


@pytest.mark.parametrize(("definition", "accepted"), [
    (measure(signed_parts=True), False), (TREASURY_MONEY, False),
    (measure(signed_parts=True, zero=True), True), (measure(signed_parts=True, negative=True), True)])
def test_parts_that_add_up_to_nothing_are_kept_only_where_nothing_can_be(record, definition, accepted):
    signed = definition.signed_parts
    quote = "Ajuste de 30, (10) y (20) millones"
    parts = (["30@1:millions", "10@1:millions", "20@1:millions"] if signed
             else ["20@1:millions", "20@1:millions/treasury"])
    if not signed:
        quote = "Ajuste de 20 millones y en autocartera 20 millones"
    if accepted:
        assert record(definition, [quote], parts=parts).value == 0
        return
    with pytest.raises(printed.PrintedMeasureError, match="more than 0") as refused:
        record(definition, [quote], parts=parts)
    assert refused.value.code == "usage"


@pytest.mark.parametrize("form", SPACED)
def test_a_dash_that_may_separate_never_subtracts_and_the_message_says_how_to_say_it(signed_record, form):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        signed_record(form)
    assert "--part=-12@1:millions" in str(refused.value) and "--part=+12@1:millions" in str(refused.value)


def test_a_dash_at_the_start_of_the_quotation_does_not_subtract_either(signed_record):
    with pytest.raises(printed.PrintedMeasureError, match="its sign cannot be told"):
        signed_record("- 12", line="Cobertura bruta 30 millones, y la linea de ajuste - 12")


@pytest.mark.parametrize(("form", "sign", "value"), [
    ("- 12", "-", 18), ("- 12", "+", 42), ("12-", "-", 18), ("[12]", "+", 42), ("(12)", "-", 18),
    ("12", "+", 42)])
def test_the_sign_typed_with_a_part_settles_what_the_quotation_does_not(signed_record, form, sign, value):
    made = signed_record(form, sign)
    assert made.value == Decimal(value * 1_000_000)
    assert made.printed[1].figure == "12" and made.printed[1].subtracted == (sign == "-")


@pytest.mark.parametrize(("form", "sign"), [("(12)", "+"), ("-12", "+")])
def test_a_typed_sign_cannot_go_against_a_certain_one(signed_record, form, sign):
    with pytest.raises(printed.PrintedMeasureError, match="the other way") as refused:
        signed_record(form, sign)
    assert refused.value.code == "printed_measure_negative"


@pytest.mark.parametrize(("definition", "parts"), [
    (measure(), ["29.5@1:millions", "-4.0@1:millions"]),
    (measure(signed_parts=True, places=("treasury",)), ["29.5@1:millions", "-4.0@1:millions/treasury"])])
def test_a_sign_is_typed_only_with_a_part_that_can_have_either(record, definition, parts):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME, COSTS], parts=parts)
    assert refused.value.code == "usage"


# a dash or a bracket that looks like a sign and is none that can be read
@pytest.mark.parametrize("form", ["500% -120", "(1) -120", "-(120)", "- (120)", "-120)", "x(120)",
                                  "neto-\u20ac120"])
def test_what_only_looks_like_a_sign_is_refused(record, monkeypatch, tmp_path, form):
    line = f"Cobertura bruta 700 millones y ajuste {form} fin"
    with pytest.raises(printed.PrintedMeasureError, match="its sign cannot be told"):
        on_page(tmp_path, monkeypatch, line, parts=["700@1:millions", "120@1:millions"])


def test_a_dash_after_a_word_and_stuck_to_the_figure_leaves_no_whole_figure(monkeypatch, tmp_path):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        on_page(tmp_path, monkeypatch, "Cobertura bruta 700 millones y ajuste Sub-120 fin",
                parts=["700@1:millions", "120@1:millions"])
    assert refused.value.code == "printed_measure_figure_not_quoted"


def on_page(tmp_path, monkeypatch, line, definition=None, **given):
    """``made_up`` recorded from a page that prints ``line``."""
    monkeypatch.setattr(printed_support, "PAGE", printed_support.page_of((line,)))
    made = recording(tmp_path, monkeypatch)
    try:
        return next(made)(definition or measure(signed_parts=True), [line], **given)
    finally:
        made.close()


OTHER_DASHES = ["\u2010", "\u2011", "\u2043", "\u207b", "\u2796", "\u2e3a", "\u2e3b", "\ufe58",
                "\ufe63", "\uff0d", "\uf02d"]


@pytest.mark.parametrize("dash", OTHER_DASHES)
def test_a_minus_of_another_width_is_read_or_refused_and_never_taken_as_positive(dash):
    stuck, spaced = [f"ajuste {dash}120 fin"], [f"ajuste {dash} 120 fin"]
    assert printed._certain_signs("120", stuck, ()) == {True}
    assert printed._only_negative("120", stuck, ())
    assert printed._certain_signs("120", spaced, ()) == {None}
    assert printed._minus_unread("120", spaced, ())


def test_a_sign_typed_by_hand_stays_in_the_record_and_is_shown(monkeypatch, tmp_path):
    made = on_page(tmp_path, monkeypatch, "Cobertura bruta 500 millones y ajuste - 120 millones",
                   parts=["500@1:millions", "+120@1:millions"])
    assert made.value == Decimal(620_000_000)
    entry = made.as_entry()
    assert [p.get("typed_sign") for p in entry["printed"]] == [None, "+"]
    said = "signo puesto a mano al registrar: +120 millones"
    cell = {"entry": entry, "mark": "[C]", "value": entry["value"], "checks": []}
    notes = report.Notes()
    report._printed_row({"currency": "EUR"}, measure(), "2025", cell)(notes)
    assert said in notes.items
    assert said in _listed({**entry, "label_es": "Inventada", "unit": "money"})


def test_a_record_with_no_sign_typed_says_nothing_of_one(record):
    made = record(measure(signed_parts=True), [HEDGE], parts=["30@1:millions", "12@1:millions"])
    assert all("typed_sign" not in p for p in made.as_entry()["printed"])
    assert report.typed_signs_es(made.as_entry()) == ""


@pytest.mark.parametrize(("as_of", "accepted"), [("2025-01-01", True), ("2026-12-27", True),
                                                 ("2024-12-31", False), ("2026-12-28", False)])
def test_as_of_is_between_the_first_year_of_the_report_and_today(record, as_of, accepted):
    definition = measure(qualifiers=("as_of",))
    given = {"value": "29.5", "scale": "millions", "page": 1, "qualifiers": {"as_of": as_of}}
    if accepted:
        assert record(definition, [INCOME], **given).qualifiers == {"as_of": as_of}
        return
    with pytest.raises(printed.PrintedMeasureError, match="--as-of is from") as refused:
        record(definition, [INCOME], **given)
    assert refused.value.code == "usage"


@pytest.mark.parametrize("dash", OTHER_DASHES)
def test_a_minus_of_another_width_is_taken_out_of_a_quotation_as_the_hyphen_is(dash):
    assert printed.MINUS.sub("(", f"ajuste {dash}120") == "ajuste (120"


# ---- a sign the page prints wins: one is typed only where the page prints none ------------------------


def noticed(tmp_path, monkeypatch, form, signed=True):
    """500 recorded as one --value from a line that prints it as ``form``: the value and the notice."""
    report_: dict[str, str] = {}
    made = on_page(tmp_path, monkeypatch, f"Cobertura bruta {form} millones fin",
                   measure(signed_parts=signed, negative=True), value="500", scale="millions", page=1,
                   report=report_)
    return made.value, report_.get("minus")


@pytest.mark.parametrize("signed", [True, False])
@pytest.mark.parametrize("form", ["- 500", "500-", "-EUR 500", "-\u20ac 500", "(500 MEUR)", "(500 mEUR)"])
def test_one_value_next_to_what_may_be_a_minus_is_noticed(tmp_path, monkeypatch, form, signed):
    if form == "(500 MEUR)" or form == "(500 mEUR)":
        line = f"Cobertura bruta {form} fin"
        report_: dict[str, str] = {}
        made = on_page(tmp_path, monkeypatch, line, measure(signed_parts=signed, negative=True),
                       value="500", scale="millions", page=1, report=report_)
        value, said = made.value, report_.get("minus")
    else:
        value, said = noticed(tmp_path, monkeypatch, form, signed)
    assert value == Decimal(500_000_000) and "next to 500" in said


@pytest.mark.parametrize("signed", [True, False])
def test_a_figure_with_nothing_near_it_is_not_noticed(tmp_path, monkeypatch, signed):
    assert noticed(tmp_path, monkeypatch, "de 500", signed) == (Decimal(500_000_000), None)


@pytest.mark.parametrize("signed", [True, False])
@pytest.mark.parametrize("form", ["+500", "+ 500", "+EUR 500", "(+500)"])
def test_a_loss_is_not_said_of_a_figure_printed_with_a_plus(tmp_path, monkeypatch, form, signed):
    with pytest.raises(printed.PrintedMeasureError, match="a plus") as refused:
        on_page(tmp_path, monkeypatch, f"Cobertura bruta {form} millones fin",
                measure(signed_parts=signed, negative=True), value="500", scale="millions", page=1,
                negative=True)
    assert refused.value.code == "printed_measure_negative"


def test_a_loss_is_not_said_of_parts_printed_with_a_plus(tmp_path, monkeypatch):
    with pytest.raises(printed.PrintedMeasureError, match="a plus"):
        on_page(tmp_path, monkeypatch, "Cobertura bruta +700 millones y ajuste +120 fin",
                measure(negative=True), parts=["700@1:millions", "120@1:millions"], negative=True)


def test_the_plus_of_a_sum_is_no_sign(tmp_path, monkeypatch):
    made = on_page(tmp_path, monkeypatch, "Cobertura bruta de 30 + 500 millones fin",
                   measure(negative=True), value="500", scale="millions", page=1, negative=True)
    assert made.value == Decimal(-500_000_000)


@pytest.mark.parametrize("form", ["(-12)", "+12"])
def test_a_typed_sign_does_not_go_against_a_minus_in_brackets_nor_a_plus(signed_record, form):
    with pytest.raises(printed.PrintedMeasureError, match="the other way"):
        signed_record(form, "+" if form == "(-12)" else "-")
