from decimal import Decimal

import pytest

from valor.imageread import (
    cell_at,
    compare,
    figure,
    fold_name,
    parse_reading,
    reading_sha256,
    split_cell,
    table_marks,
)
from valor.imagetable import ImageError


def reading(cells=("(986)", "10,793"), label="Investment properties", columns=("NCI", "Combined"), **more):
    return parse_reading({"title": "Balance December 2025", "unit_text": "In million euros",
                          "columns": list(columns), "rows": [{"label": label, "cells": list(cells)}],
                          "notes": [], **more})


@pytest.mark.parametrize("text, run, negative, percent", [
    ("3.75%", "3.75", False, True), ("(3.2%)", "3.2", True, True), ("(986)", "986", True, False),
    ("−986", "986", True, False), ("11 392", "11\u00a0392", False, False), ("€ 986", "986", False, False),
    ("43.1% [1]", "43.1", False, True),
])
def test_a_cell_is_read_as_printed(text, run, negative, percent):
    found = figure(text)
    assert (found.run, found.negative, found.percent) == (run, negative, percent)


@pytest.mark.parametrize("text", ["-", "–", "—", "na", "n/a", ""])
def test_a_dash_or_na_is_blank(text):
    assert figure(text).blank and figure(text).run is None


@pytest.mark.parametrize("text", ["?", "98?", "see note", "31.12.2025"])
def test_what_is_no_number_is_no_figure(text):
    found = figure(text)
    assert found.under(".") is None and found.under(",") is None


def test_a_mark_is_apart_and_never_a_digit():
    assert split_cell("43.1% [1]") == ("43.1%", "1")
    assert split_cell("43.1% (1)") == ("43.1%", "1")
    assert split_cell("(986) [(2)]") == ("(986)", "2")
    assert split_cell("(1)") == ("(1)", None)  # minus one
    assert fold_name("Non-controlling interest (1)") == ("non controlling interest", "1")
    assert fold_name("EPRA Net Initial Yield²") == ("epra net initial yield", "2")


@pytest.mark.parametrize("text, point, comma", [
    ("1,384", "1384", "1.384"), ("3.75", "3.75", None), ("3,75", None, "3.75"),
    ("1.234.567", None, "1234567"), ("11,938.4", "11938.4", None),
])
def test_each_decimal_mark_gives_its_number(text, point, comma):
    found = figure(text)
    assert found.under(".") == (None if point is None else Decimal(point))
    assert found.under(",") == (None if comma is None else Decimal(comma))


def test_one_unmistakable_cell_settles_the_mark_of_the_table():
    assert table_marks(reading(("3.75%", "1,384"))) == ["."]
    assert table_marks(reading(("3,75%", "1.384"))) == [","]
    assert table_marks(reading(("1,384", "986"))) == [".", ","]
    assert table_marks(reading(("3.75", "3,75"))) == []


@pytest.mark.parametrize("data", [
    None, [], {"title": "t"}, {"title": "t", "unit_text": "", "columns": ["a"], "notes": [],
                               "rows": [{"label": "x", "cells": ["1", "2"]}]},
    {"title": "t", "unit_text": "", "columns": ["a"], "notes": [], "rows": [{"label": "x", "cells": [1]}]},
])
def test_a_return_of_another_shape_is_refused(data):
    with pytest.raises(ImageError) as refused:
        parse_reading(data)
    assert refused.value.code == "image_reading_invalid"


def test_names_are_compared_without_case_blanks_or_dashes():
    compare(reading(), reading(label="Investment  Properties", columns=("nci", "Combined")),
            [("investment properties", "NCI")])
    compare(reading(("-", "1")), reading(("–", "1")), [("Investment properties", "NCI")])


@pytest.mark.parametrize("other", [
    dict(cells=("(985)", "10,793")), dict(cells=("986", "10,793")), dict(cells=("(98?)", "10,793")),
    dict(cells=("(986) [1]", "10,793")), dict(cells=("(986)", "10.793")), dict(label="Properties"),
    dict(label="Investment properties (1)"), dict(columns=("Minorities", "Combined")),
])
def test_any_difference_in_a_cell_that_counts_records_nothing(other):
    cells = [("Investment properties", "NCI"), ("Investment properties", "Combined")]
    with pytest.raises(ImageError) as refused:
        compare(reading(), reading(**other), cells)
    assert refused.value.code == "image_readings_differ"


def test_two_readers_who_could_not_read_the_same_cell_do_not_agree():
    with pytest.raises(ImageError) as refused:
        compare(reading(("(98?)", "1")), reading(("(98?)", "1")), [("Investment properties", "NCI")])
    assert refused.value.code == "image_readings_differ"


def test_a_cell_neither_reading_has_is_not_a_difference():
    with pytest.raises(ImageError) as refused:
        compare(reading(), reading(), [("Cash", "NCI")])
    assert refused.value.code == "image_cell_not_found"


def test_two_rows_of_one_name_are_no_address():
    twice = parse_reading({"title": "t", "unit_text": "", "columns": ["a"], "notes": [],
                           "rows": [{"label": "Total", "cells": ["1"]}, {"label": "Total", "cells": ["2"]}]})
    with pytest.raises(ImageError) as refused:
        cell_at(twice, "Total", "a")
    assert refused.value.code == "image_cell_ambiguous"


CELL = [("Investment properties", "NCI")]


def differ(one: dict, other: dict, cells=CELL) -> None:
    """Refused whichever reading comes first."""
    for a, b in ((one, other), (other, one)):
        with pytest.raises(ImageError) as refused:
            compare(reading(**a), reading(**b), cells)
        assert refused.value.code == "image_readings_differ"


@pytest.mark.parametrize("one, other", [
    ("1 2", "12"), ("11 392", "11392"), ("9 86", "986"), ("na", "-"), ("", "-"), ("n/a", "n.m."),
    ("986 *", "986"), ("986 †", "986"), ("986*", "986**"), ("986¹", "986²"), ("3.75%", "3.75"),
    ("(986)", "-986"), ("$986", "€986"), ("986", "986."),
])
def test_two_cells_that_are_not_printed_alike_differ(one, other):
    differ({"cells": (one, "1")}, {"cells": (other, "1")})


@pytest.mark.parametrize("one, other", [
    ("3.75 %", "3.75%"), ("( 986 )", "(986)"), ("€ 986", "€986"), ("−986", "-986"), ("NA", "na"),
    ("11\u00a0392", "11 392"), ("986 [(1)]", "986 (1)"), ("986*", "986 *"),
])
def test_the_same_print_in_other_blanks_or_glyphs_is_the_same(one, other):
    compare(reading((one, "1 000")), reading((other, "1 000")), CELL)


@pytest.mark.parametrize("one, other", [
    ("Debt <1 year", "Debt >1 year"), ("Debt ≤1 year", "Debt 1 year"), ("Yield*", "Yield"),
    ("Yield †", "Yield"), ("Yield ‰", "Yield"), ("Yield %", "Yield"), ("Value €m", "Value $m"),
    ("Value + taxes", "Value taxes"), ("Above 1.5 years", "Above 15 years"), ("Yield (a)", "Yield"),
])
def test_two_names_that_say_other_things_differ(one, other):
    # the typed name is the first reader's: the second either has no such cell or another one
    differ({"label": one}, {"label": other}, [(one, "NCI")])
    differ({"columns": (one, "x")}, {"columns": (other, "x")}, [("Investment properties", one)])


@pytest.mark.parametrize("one, other", [
    ("Value €m", "Value € m"), ("Año 2025", "An\u0303o 2025"), ("Group’s share", "Group's share"),
    ("Invest\u00adment properties", "Investment properties"), ("Yield*", "Yield *"),
])
def test_the_same_name_in_other_blanks_or_glyphs_is_the_same(one, other):
    compare(reading(label=one), reading(label=other), [(one, "NCI")])


def test_a_name_typed_never_takes_one_of_two_rows_that_differ_in_a_sign():
    both = parse_reading({"title": "t", "unit_text": "", "columns": ["a"], "notes": [],
                          "rows": [{"label": "<1 year", "cells": ["1"]},
                                   {"label": ">1 year", "cells": ["2"]}]})
    assert cell_at(both, "<1 year", "a") == "1" and cell_at(both, ">1 year", "a") == "2"
    with pytest.raises(ImageError) as refused:
        cell_at(both, "1 year", "a")
    assert refused.value.code == "image_cell_not_found"


@pytest.mark.parametrize("change", [
    {"label": "Investment propert?es"}, {"columns": ("NC?", "Combined")},
    {"label": "Investment properties [?]"},
])
def test_two_readers_who_doubt_the_same_name_do_not_agree(change):
    cells = [(change.get("label", "Investment properties"), change.get("columns", ("NCI",))[0])]
    with pytest.raises(ImageError) as refused:
        compare(reading(**change), reading(**change), cells)
    assert refused.value.code == "image_readings_differ"


@pytest.mark.parametrize("one, other", [
    ("Shift -25 bp", "Shift 25 bp"), ("Shift - 25 bp", "Shift 25 bp"), ("Shift −25 bp", "Shift +25 bp"),
    ("1-5 years", "1.5 years"), ("1-5 years", "1 5 years"), ("Shift (25) bp", "Shift 25 bp"),
    ("Margin (-3%) case", "Margin 3% case"), ("31/12 2025", "31.12 2025"),
])
def test_a_minus_and_the_mark_between_digits_stay_in_a_name(one, other):
    differ({"label": one}, {"label": other}, [(one, "NCI")])


@pytest.mark.parametrize("one, other", [
    ("Shift −25 bp", "Shift -25 bp"), ("Shift - 25 bp", "Shift -25 bp"), ("1–5 years", "1 - 5 years"),
    ("Group - 2025", "Group 2025"), ("Dec-25", "Dec 25"), ("Non-controlling", "Non controlling"),
])
def test_a_dash_that_is_no_minus_still_folds(one, other):
    compare(reading(label=one), reading(label=other), [(one, "NCI")])


def test_one_decimal_mark_serves_both_readings():
    one = reading(("1,384", "3.75%"))
    two = reading(("1,384", "3,75%"))
    for a, b in ((one, two), (two, one)):
        with pytest.raises(ImageError) as refused:
            compare(a, b, CELL)
        assert refused.value.code == "image_readings_differ"
    compare(reading(("1,384", "3.75%")), reading(("1,384", "-")), CELL)  # one of them says nothing of it


@pytest.mark.parametrize("change", [
    {"unit_text": "In thousand euros"}, {"unit_text": ""}, {"title": "Balance December 2024"},
    {"title": "Balance December 2025 and 2024"}, {"unit_text": "In million dollars"},
])
def test_the_unit_and_the_title_are_compared(change):
    differ({}, change)


def test_a_doubt_in_the_title_or_the_unit_is_no_agreement():
    for change in ({"unit_text": "In ? euros"}, {"title": "Balance December 202?"}):
        with pytest.raises(ImageError) as refused:
            compare(reading(**change), reading(**change), CELL)
        assert refused.value.code == "image_readings_differ"


def test_a_mark_that_is_typed_must_be_the_one_of_the_row():
    table = reading(label="Net debt (25)", columns=("2025 (1)", "x"))
    assert cell_at(table, "Net debt", "2025") == cell_at(table, "Net debt (25)", "2025 (1)") == "(986)"
    for row, column in (("Net debt (24)", "2025"), ("Net debt", "2025 (2)")):
        with pytest.raises(ImageError) as refused:
            cell_at(table, row, column)
        assert refused.value.code == "image_cell_not_found"


@pytest.mark.parametrize("cells", [
    ("986 387", "10,793"), ("986 387", "154"), ("986 387", "1,5"), ("(11 392)", "1.000"),
    ("986 387", "-"),
])
def test_a_figure_with_a_blank_may_be_two_columns(cells):
    other = ("1 000", cells[1]) if cells[1] in ("10,793", "1.000") else None
    extra = [{"label": "Other", "cells": list(other or cells[1:] + cells[1:])}]
    rows = [{"label": "Investment properties", "cells": list(cells)}, *extra]
    table = parse_reading({"title": "t", "unit_text": "", "columns": ["NCI", "Combined"], "rows": rows,
                           "notes": []})
    with pytest.raises(ImageError) as refused:
        compare(table, table, CELL)
    assert refused.value.code == "image_cell_ambiguous"


def test_a_table_that_groups_with_blanks_elsewhere_is_read():
    compare(reading(("986 387", "11 000")), reading(("986 387", "11 000")), CELL)
    compare(reading(("986 387", "1 000")), reading(("986 387", "1 000")),
            [*CELL, ("Investment properties", "Combined")])


def test_a_number_keeps_its_sign_and_its_marks():
    assert figure("(986)").under(".") == Decimal(-986) and figure("-3,5%").under(",") == Decimal("-3.5")
    assert figure("1.234 567").under(",") is None and figure("1.234 567").under(".") is None
    assert figure("0,384").under(".") is None and figure("0,384").under(",") == Decimal("0.384")


def test_a_row_with_fewer_cells_than_columns_is_refused():
    with pytest.raises(ImageError) as refused:
        reading(("1",))
    assert refused.value.code == "image_reading_invalid"


def test_the_fingerprint_of_a_reading_is_of_what_it_says():
    one = {"title": "a", "notes": []}
    assert reading_sha256(one) == reading_sha256({"notes": [], "title": "a"})
    assert reading_sha256(one) != reading_sha256({"title": "b", "notes": []})


@pytest.mark.parametrize("one, two", [
    (("Balance sheet 2025 (€m)", ""), ("Balance sheet 2025", "€m")),
    (("Balance sheet 2025", "In million euros"), ("Balance sheet 2025 (EURm)", "")),
    (("Balance sheet 2025", "€000"), ("Balance sheet 2025", "Thousand euros")),
    (("Balance sheet 2025 (1)", "€m"), ("Balance sheet 2025¹", "m€")),
])
def test_the_same_year_currency_and_scale_said_otherwise_are_the_same(one, two):
    a, b = (reading(title=title, unit_text=unit) for title, unit in (one, two))
    compare(a, b, CELL)


@pytest.mark.parametrize("one, two", [
    ({"title": "Balance December 2025"}, {"title": "Balance June 2025"}),
    ({"title": "Balance 31 December 2025"}, {"title": "Balance 30 December 2025"}),
    ({"unit_text": "€m"}, {"unit_text": "€bn"}),
    ({"unit_text": "€ million"}, {"unit_text": "US$ million"}),
    ({"unit_text": "US$ million"}, {"unit_text": "A$ million"}),
    ({"unit_text": "€m"}, {"unit_text": "€m per share"}),
    ({"unit_text": "€ / sq m"}, {"unit_text": "€ m"}),
    ({"unit_text": "miles de millones de euros"}, {"unit_text": "millones de euros"}),
    ({"unit_text": "%"}, {"unit_text": ""}),
])
def test_another_date_currency_or_scale_is_a_difference(one, two):
    with pytest.raises(ImageError) as refused:
        compare(reading(**one), reading(**two), CELL)
    assert refused.value.code == "image_readings_differ"


def test_other_words_of_the_heading_that_differ_are_given_back():
    a = reading(title="Proportionate balance sheet December 2025")
    b = reading(title="Balance sheet December 2025")
    assert compare(a, b, CELL) == ["proportionate"]
    assert compare(a, a, CELL) == []
