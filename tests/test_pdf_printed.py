"""The printed number: read with the format the report declares, never guessed."""

from decimal import Decimal

import pytest

from valor.pdf.printed import SCALES, PrintedError, absolute, normalise, parse


@pytest.mark.parametrize(
    "text, decimal, thousands, negative, expected",
    [
        ("1.234", ",", ".", "minus", Decimal("1234")),  # Spanish: dot for thousands
        ("1,234", ".", ",", "minus", Decimal("1234")),  # English: comma for thousands
        ("1.234,5", ",", ".", "minus", Decimal("1234.5")),
        ("91 354", ".", " ", "minus", Decimal("91354")),  # Nestle
        ("91 354", ".", " ", "minus", Decimal("91354")),
        ("(210)", ".", ",", "parentheses", Decimal("-210")),
        ("(1 234,5)", ",", " ", "parentheses", Decimal("-1234.5")),
        ("-1,100.25", ".", ",", "minus", Decimal("-1100.25")),
        ("−5", ".", ",", "minus", Decimal("-5")),
        ("1234", ".", ",", "minus", Decimal("1234")),
        ("0.5", ".", ",", "minus", Decimal("0.5")),
    ],
)
def test_a_printed_number_is_read_with_the_format_the_report_declares(
    text, decimal, thousands, negative, expected
):
    got = parse(text, decimal=decimal, thousands=thousands, negative=negative)
    assert got == expected
    assert isinstance(got, Decimal)
    assert got.as_tuple() == expected.as_tuple()  # the printed digits, nothing added


def test_the_same_text_reads_differently_under_the_two_formats():
    assert parse("1.234", decimal=",", thousands=".", negative="minus") == Decimal("1234")
    assert parse("1.234", decimal=".", thousands=",", negative="minus") == Decimal("1.234")


@pytest.mark.parametrize("text", ["—", "–", "-", "n/a", "N/A", "", "  ", "\u2011"])  # U+2011: Inditex 2018
def test_a_dash_is_no_figure_never_a_zero(text):
    with pytest.raises(PrintedError) as raised:
        parse(text, decimal=".", thousands=",", negative="minus")
    assert raised.value.code == "printed_dash"
    assert raised.value.text == text


@pytest.mark.parametrize("negative", ["minus", "parentheses"])
def test_a_non_breaking_hyphen_before_digits_is_neither_a_dash_nor_a_minus(negative):
    # a dash is the whole cell: U+2011 followed by digits is not a nil, and it is no declared minus either,
    # so it is refused, never read as -12 or as a dash
    with pytest.raises(PrintedError) as raised:
        parse("\u201112", decimal=".", thousands=",", negative=negative)
    assert raised.value.code == "printed_unparseable"


def test_a_separator_the_report_does_not_declare_is_refused():
    with pytest.raises(PrintedError) as raised:
        parse("1;234", decimal=".", thousands=",", negative="minus")
    assert raised.value.code == "printed_separator"
    with pytest.raises(PrintedError) as raised:  # a comma where the report declares a space
        parse("91,354", decimal=".", thousands=" ", negative="minus")
    assert raised.value.code == "printed_separator"


def test_a_thousands_group_that_is_not_three_digits_is_refused():
    for text in ("12,34", "1,2345", "1234,567"):
        with pytest.raises(PrintedError) as raised:
            parse(text, decimal=".", thousands=",", negative="minus")
        assert raised.value.code == "printed_separator", text


@pytest.mark.parametrize("text", ["abc", "12a", "1.2.3", "5.", "(5", "--5", "$5", "(-5)"])
def test_text_that_is_not_a_number_is_unparseable(text):
    with pytest.raises(PrintedError) as raised:
        parse(text, decimal=".", thousands=",", negative="parentheses")
    assert raised.value.code == "printed_unparseable", text


def test_a_negative_form_the_report_does_not_declare_is_unparseable():
    with pytest.raises(PrintedError) as raised:
        parse("(210)", decimal=".", thousands=",", negative="minus")
    assert raised.value.code == "printed_unparseable"
    with pytest.raises(PrintedError) as raised:
        parse("-210", decimal=".", thousands=",", negative="parentheses")
    assert raised.value.code == "printed_unparseable"


def test_scales_are_exact():
    assert SCALES == {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}
    assert absolute(Decimal("39.864"), "millions") == Decimal("39864000")
    assert absolute(Decimal("-5"), "units") == Decimal("-5")
    assert absolute(Decimal("0.001"), "billions") == Decimal("1000000")
    with pytest.raises(ValueError):
        absolute(Decimal("1"), "dozens")


def test_every_space_variant_is_the_same_thousands_separator():
    for space in (" ", " ", " ", " "):
        got = parse(f"91{space}354", decimal=".", thousands=" ", negative="minus")
        assert got == Decimal("91354"), repr(space)


def test_the_swiss_apostrophe_in_both_forms_is_one_thousands_separator():
    for apostrophe in ("'", "’"):
        got = parse(f"1{apostrophe}234", decimal=".", thousands="'", negative="minus")
        assert got == Decimal("1234"), repr(apostrophe)


def test_normalise_gives_one_canonical_text_for_one_printed_number():
    assert normalise("(1 234)", thousands=" ") == normalise("(1 234)", thousands=" ")
    assert normalise("1 234", thousands=" ") == "1 234"
    assert normalise("1 234", thousands=" ") == "1 234"
    assert normalise("1’234", thousands="'") == "1'234"
    assert normalise("1 234", thousands=",") == "1 234"  # not this report's separator


@pytest.mark.parametrize("text", ["0,123", "012,345", "00,001"])
def test_a_first_thousands_group_that_starts_with_zero_is_refused(text):
    with pytest.raises(PrintedError) as raised:
        parse(text, decimal=".", thousands=",", negative="minus")
    assert raised.value.code == "printed_separator"


def test_a_zero_before_the_decimal_mark_is_still_a_number():
    assert parse("0,123", decimal=",", thousands=".", negative="minus") == Decimal("0.123")
    assert parse("0.5", decimal=".", thousands=",", negative="minus") == Decimal("0.5")


@pytest.mark.parametrize("thousands", ["", "  ", "\u00a0\u2009", ",,"])
def test_a_thousands_declaration_that_is_not_one_character_is_not_read(thousands):
    with pytest.raises(ValueError):
        parse("91 354", decimal=".", thousands=thousands, negative="minus")
