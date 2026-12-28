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
    # 85ab361 has ("en FY2023", True); round 1 is stricter: letters glued before make it no year, and
    # the closed list of names frees FY2023 as a label instead (test_the_names_with_digits_are_a_closed_list)
    ("en FY2023", False),
    ("2000\u00a0M€", False), ("2000\u202fM€", False), ("2000\u00a0%", False),  # a no-break space is a space
    ("2000 m€", False), ("2000 MM USD", False), ("2000 mn", False),
    ("2.050 M€", False),                      # an amount: a separator and a unit
    ("1.998", False),                         # an amount with a thousands mark
    ("2050 M€", False), ("2023,5", False), ("-2023", False),
])
def test_only_a_bare_four_digit_integer_between_1990_and_2100_is_a_year(text, year):
    (token,) = numeric_tokens(text)
    assert token.is_year is year


@pytest.mark.parametrize("text", ["el 10-K de 2023", "una 20-F", "el 10-Q", "el trimestre Q3", "COVID-19",
                                  "el FY23", "el FY2024", "el 8-K", "el H1", "el S-1", "el COVID-19 en Q3"])
def test_names_that_contain_digits_are_numbers_that_a_closed_list_frees(text):
    # default deny: the tokenizer sees every run of digits; only the closed list of names frees them
    assert [t.text for t in numeric_tokens(text) if t.text != "2023"]
    assert [n for n in free_numbers(text) if n != "2023"] == []
    assert {kind for _, _, kind in allowed_spans(text)} == {"label"}


@pytest.mark.parametrize("text, found", [
    ("una deuda de 12B USD", ["12"]), ("subió 30bps", ["30"]), ("unos 15pp", ["15"]),
    ("250MM de ventas", ["250"]), ("$12K", ["12"]), ("la red 5G", ["5"]), ("a 30-day", ["30"]),
    ("12B y 7M", ["12", "7"]),
    # the same thing from the other side: what is before the figure does not hide it
    ("_394.328 M€_ de ventas", ["394.328"]), ("__12 %__", ["12"]), ("Deuda USD394 millones", ["394"]),
    # 85ab361 reads "-45" and "-10" here; round 1 takes a dash glued to a word for a hyphen, not a sign.
    # Either way the digits are a number that fails; check-pdf compares digits alone.
    ("ROCE42,7 %", ["42,7"]), ("margen-45 %", ["45"]), ("ROCE-45%", ["45"]), ("top-10 %", ["10"]),
    ("394-MM", ["394"]), ("12-M", ["12"]), ("SP500", ["500"]),
    # 85ab361 frees a short bare number that closes a name (H2O, H-1B, overrides_1); round 1 is default
    # deny: off the closed list of names, those digits are numbers like any other
    ("H2O y H-1B", ["2", "1"]), ("### overrides_1", ["1"]), ("### latest_ltm_2", ["2"]),
    ("http://x.org/a1b2", ["1", "2"]),  # a URL is claimed by check-note, not by the tokenizer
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
    ("Mira 5 empresas y 7 criterios nuevos de Graham.", ["5", "7"]),  # I2: only «de 7» is the template
    ("Apple cumple los 7 criterios defensivos de Graham.", ["7"]),  # the engine's count is graham.passed
    ("Apple supera 7 pruebas de Graham.", ["7"]),
    ("Cumple 1 de 7 criterios.", ["1"]),  # the denominator is the template, the count is not
    ("Ingresos [4500] M€ y [99].", ["4500", "99"]),  # no footnote has those numbers
    ("La parte 40 % del negocio.", ["40"]),  # a label or a page frees no amount: a unit follows it
    ("En la nota 12 M€ de deuda.", ["12"]), ("Sección 87 %.", ["87"]), ("Apartado 3 mil millones.", ["3"]),
    ("En la página 394328 millones.", ["394328"]), ("Mira p. 394328 y págs. 12345.", ["394328", "12345"]),
    ("El ROCE fue [42].", ["42"]),
    ("450. El resto.", ["450"]),
])
def test_a_pattern_of_the_template_frees_its_number_and_no_more(text, left):
    assert free_numbers(text) == left


def test_a_footnote_mark_is_free_only_when_the_note_has_that_footnote():
    assert free_numbers("Dato [2].\n\n[2] Informe anual, p. 10\n") == []
    assert free_numbers("Dato [2].\n\n- [2] Informe anual\n") == []
    assert free_numbers("Dato [2] y [3].\n\n[2] Informe anual\n") == ["3"]


# ---- round 1: every run of digits is a number; each exemption is narrow ---------------------------


@pytest.mark.parametrize("text, found", [
    ("El ROCE fue _45 %_ ahora.", ["45"]), ("El ROCE fue __45 %__ ahora.", ["45"]), ("(_45_)", ["45"]),
    ("ROCE_45", ["45"]), ("*45 %*", ["45"]), ("`45 %`", ["45"]),
    ("El margen es .5 % ahora.", ["5"]), ("Total.450 M€ ahora.", ["450"]),
    ("Total,450 millones ahora.", ["450"]), ("El margen es ,5 %", ["5"]),
    ("Cotiza a x25 beneficios.", ["25"]), ("Pagó USD450 en total.", ["450"]), ("ROCE45 en total.", ["45"]),
    ("El ROCE-45 % es alto.", ["45"]), ("Deuda de 450-M€.", ["450"]), ("450-MM", ["450"]),
    ("45-B USD", ["45"]), ("Ventas 450-K.", ["450"]), ("el 10-K", ["10"]),
])
def test_no_letter_mark_or_separator_next_to_the_digits_hides_them(text, found):
    assert [t.text for t in numeric_tokens(text)] == found


@pytest.mark.parametrize("text, found", [
    ("Vendió ⁴⁵ unidades.", ["45"]), ("Cayó ¾ del total.", ["3", "4"]), ("Hay ④⑤ casos.", ["45"]),
    ("Hay ❶ caso.", ["1"]), ("Son １２０ M€.", ["120"]), ("Son ١٢٠ M€.", ["120"]),
    ("Vendió 2000​2000 unidades.", ["20002000"]), ("Vendió 2000­2000.", ["20002000"]),
    ("Son 1 234 y 5 678.", ["1", "234", "5", "678"]),
])
def test_digits_in_any_script_or_split_by_an_invisible_character_are_read_as_shown(text, found):
    assert [t.text for t in numeric_tokens(text)] == found


def test_a_token_is_placed_on_the_text_it_was_read_from():
    text = "a ⁴⁵ b 2000​2000 c"
    first, second = numeric_tokens(text)
    assert text[first.start:first.end] == "⁴⁵" and first.value == D(45)
    assert text[second.start:second.end] == "2000​2000" and second.value == D(20002000)


def test_two_years_joined_by_a_comma_are_one_number_and_not_a_year():
    (token,) = numeric_tokens("en 2022,2023")
    assert token.text == "2022,2023" and not token.is_year


def test_the_minus_signs_and_a_dash_inside_a_word_or_a_range():
    assert values("cayó −12,5 % y -3 y +4") == [D("-12.5"), D(-3), D(4)]
    assert values("del 10-12 % y COVID-19") == [D(10), D(12), D(19)]  # a range and a name: no sign


@pytest.mark.parametrize("body", ["1.2.3", "12,5,5", "1,234.5", "1.234,5,6"])
def test_a_number_written_no_known_way_is_still_a_token(body):
    (token,) = numeric_tokens(f"a {body} b")
    assert token.text == body and not token.is_year
    with pytest.raises(ValueError):
        parse_number(body)


# Every spelling of a unit, currency or magnitude that turns a four-digit number into an amount. The
# list is literal on purpose: dropping one spelling from ``tokens.UNITS`` must fail here.
UNIT_SPELLINGS = [
    "%", "‰", "€", "$", "£", "¥", "×", "°", "x", "X", "m", "M", "mm", "MM", "mn", "Mn", "mill", "k",
    "K", "b", "B", "bn", "BN", "M€", "m€", "k€", "MM€", "bn€", "M$", "US$", "USD", "EUR", "GBP",
    "CHF", "JPY", "GBX", "CNY", "euro", "euros", "dólar", "dólares", "dolar", "dolares", "dollar",
    "dollars", "libra", "libras", "yen", "yenes", "mil", "miles", "millar", "millares", "millón",
    "millon", "millones", "Millones", "million", "millions", "billón", "billon", "billones",
    "billion", "billions", "trillion", "trillions", "thousand", "thousands", "veces", "pb", "pbs",
    "bp", "bps", "pp", "punto", "puntos", "por ciento", "percent", "acciones", "títulos",
    "empleados", "unidades", "tiendas", "clientes",
]


@pytest.mark.parametrize("unit", UNIT_SPELLINGS)
def test_a_four_digit_number_with_a_unit_after_it_is_not_a_year(unit):
    (token,) = numeric_tokens(f"Deuda de 2050 {unit} ahora.")
    assert not token.is_year and token.unit.casefold() == unit.casefold()


@pytest.mark.parametrize("unit", [u for u in UNIT_SPELLINGS if not u[0].isalpha() or len(u) > 1])
def test_a_four_digit_number_with_a_currency_or_a_unit_before_it_is_not_a_year(unit):
    (token,) = numeric_tokens(f"Pagó {unit} 2050 ahora.")
    assert not token.is_year


@pytest.mark.parametrize("text", [
    "Deuda de 2050 M€.", "Deuda de 2050 M€.", "Deuda de 2050  M€.", "Deuda de 2050\nM€.",
    "Deuda de 2050\tM€.", "Deuda de 2050 **M€**.", "Deuda de **2050** M€.", "Deuda de _2050_ M€.",
    "Deuda de 2000K.", "Deuda de 2000B.", "Deuda de 2000MM.", "Deuda de 2000bps.", "Deuda de 2000×.",
    "Deuda de 2000%.", "Deuda de 2000€.", "Pagó $2000.", "Pagó €2050.", "Pagó EUR 2000.", "Pagó USD2000.",
    "Cotiza a x2025.", "El ROCE2023.", "Un .2023 raro.", "Un ,2023 raro.", "Son 2023a.",
    "Deuda de 2050\u1680M€.", "Pagó USD-2000.", "Pagó USD \n2050 ahora.",
])
def test_a_four_digit_number_touching_a_unit_a_currency_or_a_letter_is_not_a_year(text):
    (token,) = numeric_tokens(text)
    assert not token.is_year


@pytest.mark.parametrize("text", [
    "en 2023, el año", "(2023)", "entre 2022 y 2023.", "## 2023\n", "**2023**",
    "_2023_", "del 2022-2023", "el 2022/2023", "Ventas 2023: buenas.", "año 2100.", "en 1990.",
    "Lo dijo Philipp 2023.", "El plan B 2023.", "Las ventas de 2023 fueron buenas.", "En 2023 la empresa",
    "de 2023 a 2024", "del 2022 al 2023", "en 2023 y en 2024", "En 2023 se vendió", "«en 2023»",
    "en 2019 – 2023", "En 2023", "en 2023\nel año",
])
def test_a_bare_year_followed_by_punctuation_the_end_or_a_closed_list_of_words_is_a_year(text):
    assert all(t.is_year for t in numeric_tokens(text))


# Round 3 (N-1): a year is told by what follows it, not by the absence of a known unit. A word off the
# closed list after it (a currency nobody listed, a count of anything) leaves it a number.
@pytest.mark.parametrize("text", [
    "En 2050 pesos.", "En 2050 reales.", "En 2050 francos.", "En 2050 rublos.", "En 2050 coronas.",
    "En 2050 won.", "Tiene 2050 filiales.", "Abrió 2050 sucursales.", "En 2023 kilos de papel",
    "En 2050 veremos.", "En 2023 Mercadona ganó.", "En 2023 bajó.", "Ventas 2023 450 M€",
    "Ventas 2050-M€.", "Ventas 2050&euro;.",
])
def test_a_four_digit_number_followed_by_a_word_off_the_list_is_not_a_year(text):
    assert not numeric_tokens(text)[0].is_year


# An aside after a year that opens with a figure (a date, an amount) is a year's aside: the figure in it
# is read on its own. An aside that opens with anything else may be the year's unit, and frees nothing.
@pytest.mark.parametrize("text, year", [
    ("de octubre de 2026 (2026-10-22), según", True), ("en 2023 (12 M€)", True), ("en 2023 ( 45 %)", True),
    ("Vendió 2026 (M€).", False), ("Vendió 2026 (pesos).", False), ("Vendió 2026 (", False),
])
def test_a_year_may_be_followed_by_an_aside_that_opens_with_a_figure(text, year):
    assert numeric_tokens(text)[0].is_year is year


@pytest.mark.parametrize("separator", ["\r", "\x0c", "\x0b", "\x85", "\u2028", "\u2029", "\x1c", "\x00",
                                       "\x7f", "\u3164", "\uffa0"])
def test_a_line_separator_or_a_control_character_does_not_part_a_number_from_its_unit(separator):
    (token,) = numeric_tokens(f"Deuda 2050{separator}M€.")
    assert not token.is_year and token.unit == "M€"


# m-11: the PDF draws a control character as a .notdef box wider than a space, a line or paragraph
# separator as a line break, and a Hangul filler as a blank: the digits on either side are two numbers
@pytest.mark.parametrize("separator", ["\x01", "\x0c", "\x0b", "\x1c", "\x1f", "\x7f", "\x85", "\x9f",
                                       "\u2028", "\u2029", "\u115f", "\u1160", "\u3164", "\uffa0"])
def test_a_character_the_pdf_draws_as_a_box_a_break_or_a_blank_parts_the_digits(separator):
    assert [t.text for t in numeric_tokens(f"Ventas 2000{separator}2000 hoy.")] == ["2000", "2000"]


def test_a_carriage_return_is_a_line_end():
    assert [t.is_year for t in numeric_tokens("En 2022\r2023.")] == [True, True]


@pytest.mark.parametrize("dash", ["–", "—"])
def test_an_en_or_em_dash_before_a_number_is_its_sign(dash):
    (token,) = numeric_tokens(f"Deuda {dash}2050.")
    assert token.text == dash + "2050" and token.value == D(-2050) and not token.is_year


@pytest.mark.parametrize("ignorable", ["\u034f", "\ufe00", "\ufe0f", "\u180b", "\u180d", "\u17b4",
                                       "\u17b5", "\U000e0100", "\u2065",
                                       "\u202e", "\u2066", "\u2069", "\u200e", "\u200f", "\u061c"])
def test_a_default_ignorable_or_bidi_character_between_digits_glues_them(ignorable):
    assert [t.text for t in numeric_tokens(f"Ventas 2000{ignorable}2000 hoy.")] == ["20002000"]


def test_a_numeric_letter_is_a_number():
    assert [t.text for t in numeric_tokens("Ventas 〇 y 〡 y 〩.")] == ["0", "1", "9"]  # category Nl


def test_a_year_inside_a_range_keeps_both_ends_as_years_and_a_sign_still_breaks_one():
    assert [t.is_year for t in numeric_tokens("del 2022-2023 y −2023 y +2023")] == [True, True, False, False]


# ---- the exemptions, each with the near miss that must stay a number ------------------------------


@pytest.mark.parametrize("text, left", [
    ("Ver p. 45 del informe.", []), ("Ver pp. 45-47.", []), ("Ver págs. 3–4.", []), ("Ver pág. 999.", []),
    ("Ver página 12.", []), ("Ver p.45.", []),
    ("Vendió p. 450 unidades.", ["450"]),       # a count after the page number
    ("Ver p. 1000.", ["1000"]),                  # no report has a thousand pages
    ("Ver p. 0.", ["0"]),
    ("Ver pp. 47-45.", ["47", "45"]),           # a range runs forwards
    ("Ver p. 45,5 %.", ["45,5"]), ("Ver p. 4.500.", ["4.500"]),
    ("Ver página 45 %.", ["45"]),
])
def test_a_page_number_is_free_only_when_it_could_be_a_page(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("Cierre el 2023-09-30.", []), ("Cierre el 2024-02-29.", []), ("Cierre el 30/09/2023.", []),
    ("Cierre el 1/1/24.", []), ("El 31 de marzo.", []), ("El 29 de febrero.", []), ("El 1 de enero.", []),
    ("Ganó 99/99/9999.", ["99", "99", "9999"]), ("Ganó 4500-12-34.", ["4500", "12", "34"]),
    ("Cierre el 2023-02-30.", ["2023", "02", "30"]), ("Cierre el 2023-13-01.", ["2023", "13", "01"]),
    ("Cierre el 31/02/2023.", ["31", "02", "2023"]), ("Cierre el 30/13/2023.", ["30", "13", "2023"]),
    ("El 99 de marzo.", ["99"]), ("El 31 de abril.", ["31"]), ("El 30 de febrero.", ["30"]),
    ("El 0 de mayo.", ["0"]),
])
def test_a_date_is_free_only_when_it_is_a_real_date(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("Ver la Nota 12.", []), ("El Item 1A y el Item 7A.", []), ("La parte 2 del informe.", []),
    ("Una parte 45 % más.", ["45"]), ("La nota 45 % más.", ["45"]), ("La Nota 12 M€.", ["12"]),
    ("La Nota 12M.", ["12"]), ("La sección 450.", ["450"]), ("El Item 1Z.", ["1"]),
])
def test_a_label_frees_its_number_only_when_no_unit_follows(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("El 1.º trimestre.", []), ("El 2º año.", []), ("La 3.ª vez.", []), ("El 3.er año.", []),
    ("El 1er año.", []), ("El 21.er puesto.", []),
    ("Subió 30º grados.", ["30"]), ("Hace 30º C.", ["30"]), ("Subió 45er.", ["45"]), ("El 2er año.", ["2"]),
    ("Subió 30° grados.", ["30"]), ("El 100.º día.", ["100"]), ("El 0.º puesto.", ["0"]),
])
def test_an_ordinal_is_free_only_when_it_is_written_as_one(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("1. Primero\n2. Segundo\n3) Tercero", ["3"]),   # a list keeps its own delimiter
    ("1. Primero\n2. Segundo\n3. Tercero", []),
    ("1) Primero\n2) Segundo", []),
    ("  1. Dentro\n  2. Dentro", []),
    ("42. Vendió algo.", ["42"]), ("99) Vendió algo.", ["99"]),
    ("1. Primero\n3. Tercero", ["3"]),
    ("1. Primero\n  2. Otra sangría", ["2"]),
    ("## 2. Foso\n", []), ("## 12. Riesgos\n", []), ("## 45. Ventas\n", ["45"]),
    ("## 2.5 % de margen\n", ["2.5"]),
])
def test_a_list_or_heading_number_is_free_only_when_it_counts_in_order(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("el 10-K", []), ("el 10-Q", []), ("el 20-F", []), ("el 40-F", []), ("el 8-K", []), ("el 6-K", []),
    ("el S-1", []), ("el F-1", []), ("Q1 y Q4", []), ("T2", []), ("H2", []), ("COVID-19", []), ("FY24", []),
    ("FY2024", []),
    ("el 10-M", ["10"]), ("el 30-K", ["30"]), ("Q5", ["5"]), ("H3", ["3"]), ("COVID-20", ["20"]),
    ("FY2200", ["2200"]), ("FY123", ["123"]), ("Q12", ["12"]), ("10-KK", ["10"]),
])
def test_the_names_with_digits_are_a_closed_list(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, left", [
    ("la NIIF 17", []), ("la NIIF 9", []), ("la NIIF 18", []), ("la IFRS 17", []), ("Tier 1", []),
    ("Tier 2", []), ("capital Tier 1 y Tier 2.", []), ("la NIIF 17, la NIIF 9 y la NIIF 18.", []),
    ("la NIIF 16", ["16"]), ("Tier 3", ["3"]), ("NIIF 170", ["170"]), ("Tier 1,5", ["1,5"]),
    ("NIIF 9.5", ["9.5"]), ("Tier 2 %", ["2"]), ("NIIF 17 millones", ["17"]), ("17 NIIF", ["17"]),
])
def test_the_standards_and_tiers_of_a_financial_company_are_names(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text, token", [("Son 2*0*00 unidades.", "2000"), ("Son 12`3`4,5 M€.", "1234,5"),
                                         ("Son 4_5_,2 %.", "45,2")])
def test_emphasis_or_code_marks_between_digits_do_not_part_the_number(text, token):
    assert [t.text for t in numeric_tokens(text)] == [token]


# ---- round 3 (N-2): every name, footnote and page exemption looks at what follows it ----------------


@pytest.mark.parametrize("text, left", [
    ("El ROCE fue FY 45 %.", ["45"]), ("Margen T3%.", ["3"]), ("Margen Q3 M€.", ["3"]), ("El H1 %.", ["1"]),
    ("El 10-K %.", ["10"]), ("La COVID-19 %.", ["19"]), ("El FY23 M€.", ["23"]),
    ("Margen[45] %.\n\n[45] Informe anual\n", ["45"]), ("Margen[45]x.\n\n[45] Informe anual\n", ["45"]),
    ("Ver p. 12 filiales.", ["12"]), ("Ver página 12 tiendas nuevas.", ["12"]),
    ("Ver págs. 3-4 sucursales.", ["3", "4"]),
])
def test_a_name_a_footnote_or_a_page_frees_nothing_that_a_unit_or_a_noun_follows(text, left):
    assert free_numbers(text) == left


@pytest.mark.parametrize("text", ["En el Q3, ventas.", "En el T3 2023.", "Ver p. 12 del 10-K.", "(p. 7)",
                                  "[cita: 10-K, p. 12]", "Dato[2], x.\n\n[2] y\n", "Ver p. 12 y la 14.",
                                  "Margen[45].\n\n[45] Informe anual\n"])
def test_a_name_a_footnote_or_a_page_followed_by_punctuation_or_a_short_word_is_still_free(text):
    assert [n for n in free_numbers(text) if n not in ("2023", "14")] == []


# Round 3: with a year told by what follows it, these guards are what still tells the case apart.
def test_a_space_nfkc_keeps_as_it_is_still_parts_a_year_from_the_word_after_it():
    assert numeric_tokens("En 2023 de marzo")[0].is_year


@pytest.mark.parametrize("text", ["Pagó USD \n 2050.", "Pagó USD**\n**2050."])
def test_a_currency_at_the_end_of_the_line_before_keeps_a_number_from_being_a_year(text):
    assert not numeric_tokens(text)[0].is_year


def test_a_glued_dot_before_four_digits_keeps_them_from_being_a_year():
    assert not numeric_tokens("Ver .2023.")[0].is_year


def test_a_page_number_with_a_unit_on_the_next_line_is_an_amount():
    from valor.tokens import allowed_spans
    assert [kind for *_, kind in allowed_spans("Ver p. 12\nM€.")] == []
