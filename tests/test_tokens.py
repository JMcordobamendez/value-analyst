"""The numbers of a text as a Spanish note writes them, and the few that need no source."""

from decimal import Decimal

import pytest

from valor.tokens import allowed_spans, numeric_tokens, parse_number

D = Decimal


def values(text):
    return [t.value for t in numeric_tokens(text)]


@pytest.mark.parametrize("body, value, places, grouped", [
    ("12", D(12), 0, False),
    ("12,5", D("12.5"), 1, False),
    ("12.5", D("12.5"), 1, False),            # an English decimal: a dot after other than 3 digits
    ("1.998", D(1998), 0, True),              # a dot before exactly three digits is a thousands mark
    ("1.234.567,80", D("1234567.80"), 2, True),
])
def test_a_number_is_read_the_spanish_way(body, value, places, grouped):
    assert parse_number(body) == (value, places, grouped)


def test_a_sign_a_unit_and_the_digits_after_the_comma_are_kept():
    (token,) = numeric_tokens("cayó un -12,5 % en el año")
    assert (token.value, token.places, token.unit, token.is_year) == (D("-12.5"), 1, "%", False)
    assert [t.unit for t in numeric_tokens("5x, 10 M€ y 3 veces")] == ["x", "M€", "veces"]


@pytest.mark.parametrize("text, year", [
    ("en 2050", True), ("en 2023", True), ("en 1990", True), ("en 2100", True),
    ("en 1989", False), ("en 2101", False),
    ("2.050 M€", False),                      # an amount: a separator and a unit
    ("1.998", False),                         # an amount with a thousands mark
    ("2050 M€", False), ("2023,5", False), ("-2023", False),
])
def test_only_a_bare_four_digit_integer_between_1990_and_2100_is_a_year(text, year):
    (token,) = numeric_tokens(text)
    assert token.is_year is year


@pytest.mark.parametrize("text", ["el 10-K de 2023", "una 20-F", "el trimestre Q3", "COVID-19",
                                  "http://x.org/a1b2"])
def test_names_that_contain_digits_are_not_numbers(text):
    assert [t.text for t in numeric_tokens(text) if t.text != "2023"] == []


@pytest.mark.parametrize("text, found", [
    ("una deuda de 12B USD", ["12"]), ("subió 30bps", ["30"]), ("unos 15pp", ["15"]),
    ("250MM de ventas", ["250"]), ("$12K", ["12"]), ("la red 5G", ["5"]), ("a 30-day", ["30"]),
    ("12B y 7M", ["12", "7"]),
])
def test_digits_touching_letters_are_still_a_number(text, found):
    assert [t.text for t in numeric_tokens(text)] == found


def free_numbers(text):
    """The numeric tokens of ``text`` that no pattern frees."""
    spans = allowed_spans(text)
    return [t.text for t in numeric_tokens(text)
            if not any(a <= t.start and t.end <= b for a, b, _ in spans)]


def test_dates_pages_and_the_numbers_of_the_template_need_no_source():
    text = ("Cierre el 2023-09-30 y el 22 de octubre de 2026 (30/09/2023), p. 45 y págs. 3-4.\n"
            "## 2. Foso\nEl negocio cumple 3 de 7 pruebas; mira 5 fuentes y 15 puntos de Fisher.\n"
            "## Cifras de 10 años\n1. Primero\nSegún la fuente [3].\n[3] Memoria anual\n")
    # left over: the year of the long date (a year needs no source on its own) and the engine's count
    # of "cumple 3 de 7", which must be a reference
    assert free_numbers(text) == ["2026", "3"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"date", "page", "template"}


def test_a_number_outside_those_patterns_is_not_allowed():
    assert free_numbers("Compraron 120 acciones el 3 de marzo.") == ["120"]


def test_a_place_or_an_order_is_not_an_amount_but_only_up_to_two_digits():
    text = "Ver la clase 1A, el Item 1A y la Nota 12; el 1.º trimestre y el 3.er año; la sección 450."
    assert free_numbers(text) == ["450"]
    assert {kind for _, _, kind in allowed_spans(text)} == {"label"}


@pytest.mark.parametrize("text, left", [
    ("## Ingresos de 394.328 M€ y ROCE 45 % en 10 años", ["394.328", "45"]),  # only the 10 is freed
    ("El ROCE medio es de 7 %.", ["7"]),
    ("La deuda es de 7 M€.", ["7"]),
    ("El margen subió 15 puntos.", ["15"]),
    ("Mira 5 empresas y 7 criterios nuevos de Graham.", ["5"]),
    ("Ingresos [4500] M€ y [99].", ["4500", "99"]),  # no footnote has those numbers
    ("El ROCE fue [42].", ["42"]),
    ("450. El resto.", ["450"]),
])
def test_a_pattern_of_the_template_frees_its_number_and_no_more(text, left):
    assert free_numbers(text) == left


def test_a_footnote_mark_is_free_only_when_the_note_has_that_footnote():
    assert free_numbers("Dato [2].\n\n[2] Informe anual, p. 10\n") == []
    assert free_numbers("Dato [2].\n\n- [2] Informe anual\n") == []
    assert free_numbers("Dato [2] y [3].\n\n[2] Informe anual\n") == ["3"]
