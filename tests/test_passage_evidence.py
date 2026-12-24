"""What the source has to say of a number before a note may write it as money, a ratio or a count: its
currency, its scale, its unit and its sign (decision 0019). Each refusal here is a false figure that a list of
known units let through."""

import hashlib

import pytest
from test_notecheck import run

from valor.notecheck import check_note

DOC = "0000320193-23-000106"
EN = "Totals 12,345,678 and 98,765,432"  # a page that shows the comma parts thousands
ES = "Totales 12.345.678 y 98.765.432"
FR = "Totaux 12 345 678 et 98 765 432"


def world(tmp_path, *pages):
    data = "\f".join(pages).encode()
    path = tmp_path / "one.txt"
    path.write_bytes(data)
    return {**run(), "documents": [{"id": DOC, "kind": "pdf_report", "text_path": str(path),
                                    "text_sha256": hashlib.sha256(data).hexdigest()}]}


def found(tmp_path, page, figure, printed, scale, passage=None, rest=EN, after=""):
    marker = f"[dato: {DOC}, p. 1; «{passage or page}»; {printed}; {scale}]"
    return check_note(f"Son {figure} {marker}{after}.", world(tmp_path, page, rest)).findings


def codes(*args, **kwargs):
    return [f.code for f in found(*args, **kwargs)]


# ---- the currency, the scale and the unit beside the number ----------------------------------------------

@pytest.mark.parametrize("beside,figure,printed,scale", [
    *[(f"{c} 290.0 million", "290,0 M EUR", "290.0", "millones") for c in (
        "SEK", "NOK", "DKK", "PLN", "CNY", "HKD", "BRL", "CAD", "AUD", "INR", "KRW", "ZAR", "MAD", "COP")],
    *[(f"{c}290.0 million", "290,0 M USD", "290.0", "millones") for c in (
        "A$", "C$", "HK$", "R$", "S$", "NZ$", "MX$", "NT$", "₹", "₩")],
    ("290.0 million pounds", "290,0 M EUR", "290.0", "millones"),
    ("290.0 million euros", "290,0 M USD", "290.0", "millones"),
    ("290.0 million SEK", "290,0 M EUR", "290.0", "millones"),
    ("62.98 pence", "62,98 GBP", "62.98", "unidades"),
    ("62.98p", "62,98 GBP", "62.98", "unidades"),
    ("103.48 cents", "103,48 USD", "103.48", "unidades"),
    ("US cents 103.48", "103,48 USD", "103.48", "unidades"),
    ("€12.5 per sqm", "12,5 m²", "12.5", "unidades"),
    ("290.0", "290,0 M EUR", "290.0", "millones"),
])
def test_the_currency_written_is_the_one_the_source_says(tmp_path, beside, figure, printed, scale):
    assert codes(tmp_path, f"Net sales of {beside} of the year", figure, printed, scale) != []


@pytest.mark.parametrize("beside,figure,printed,scale", [
    ("SEK 290.0 million", "290,0 M SEK", "290.0", "millones"),
    ("A$290.0 million", "290,0 M AUD", "290.0", "millones"),
    ("290.0 million pounds", "290,0 M GBP", "290.0", "millones"),
    ("290.0 million euros", "290,0 millones de euros", "290.0", "millones"),
    ("62.98 pence", "62,98 peniques", "62.98", "unidades"),
    ("103.48 cents", "103,48 centavos", "103.48", "unidades"),
    ("€950,000", "0,95 M EUR", "950,000", "unidades"),
    ("$1.2B", "1,2 mil M USD", "1.2", "miles de millones"),
    ("€m 290.0", "290,0 M EUR", "290.0", "millones"),
    ("EUR million 290.0", "290,0 M EUR", "290.0", "millones"),
    ("290.0 EURm", "290,0 M EUR", "290.0", "millones"),
    ("290 M€", "290 M EUR", "290", "millones"),
    ("€290.0k", "290,0 mil EUR", "290.0", "miles"),
    ("12.5 euros/sqm", "12,5 EUR", "12.5", "unidades"),
])
def test_what_the_source_says_beside_the_number_passes(tmp_path, beside, figure, printed, scale):
    assert codes(tmp_path, f"Net sales of {beside} of the year", figure, printed, scale) == []


@pytest.mark.parametrize("beside", [
    "$1.2B", "$1.2b", "$1.2bn", "$1.2 billion", "1.2 Mrd. $", "1.2 Md$", "1.2 milliards $", "$1.2 trillion",
    "$1.2k", "$1.2 thousand", "$1.2 th.", "$bn 1.2"])
def test_a_scale_that_is_not_the_one_declared_is_refused(tmp_path, beside):
    assert "passage_source_unit" in codes(tmp_path, f"Net sales of {beside} in the year", "1,2 M USD", "1.2",
                                          "millones")


@pytest.mark.parametrize("page,figure,printed,scale", [
    ("Wind farms (in millions of euros) 60 MW in Spain", "60 M EUR", "60", "millones"),
    ("Average headcount 250 employees in millions of euros", "250 M EUR", "250", "millones"),
    ("Average lease term of 12 years, in millions of euros", "12 M EUR", "12", "millones"),
    ("Occupancy (%) offices 94.5 93.2 in millions of euros", "94,5 M EUR", "94.5", "millones"),
    ("Rate of 1.5‰ of value", "1,5 %", "1.5", "%"),
    ("Staff of 60 running 500 MW of wind", "60 MW", "60", "unidades"),
    ("Some 60 leases over 500 sqm each", "60 m²", "60", "unidades"),
    ("Capacity of 60 MWh of battery with MW", "60 MW", "60", "unidades"),
    ("Office area of 1,234 sq ft here", "1.234 m²", "1,234", "unidades"),
    ("Land of 60 thousand hectares there", "60 ha", "60", "unidades"),
])
def test_a_unit_beside_the_number_is_not_another(tmp_path, page, figure, printed, scale):
    assert codes(tmp_path, page, figure, printed, scale) != []


@pytest.mark.parametrize("page,figure,printed,scale", [
    ("Sales grew 5% to 290 in the year", "290 %", "290", "%"),
    ("GROSS PROFIT 22,343 20,762 57.8%", "22.343 %", "22,343", "%"),
    ("Cover 3x and debt 290 at year end", "290x", "290", "veces"),
    ("Up 20 bps and 290 at year end", "290 pb", "290", "puntos básicos"),
])
def test_the_unit_of_another_number_is_not_of_this_one(tmp_path, page, figure, printed, scale):
    assert "passage_source_unit" in codes(tmp_path, page, figure, printed, scale)


def test_a_ratio_of_money_is_refused(tmp_path):
    assert "passage_source_unit" in codes(tmp_path, "Growth in % of rents €290 there", "290 %", "290", "%")


def test_a_scale_goes_with_a_physical_unit(tmp_path):
    page = "The total GLA of 1,234 thousand sqm is let"
    assert codes(tmp_path, page, "1.234 miles de m²", "1,234", "miles") == []
    assert codes(tmp_path, page, "1,234 millones de m²", "1,234", "miles") == []
    assert "passage_source_unit" in codes(tmp_path, page, "1.234 m²", "1,234", "unidades")


def test_the_same_number_with_two_units_is_not_told_apart(tmp_path):
    page = "Rental income 45.0 of the year. Rental income 45.0% of the year"
    assert "passage_source_unit" in codes(tmp_path, page, "45,0 %", "45.0", "%", "Rental income 45.0")
    page = "Rental income 45.0% up. Rental income (45.0%) up"
    assert "passage_sign" in codes(tmp_path, page, "45,0 %", "45.0", "%", page)


# ---- the heading of the place, and the page the marker names -----------------------------------------------

MILLIONS = "(Amounts in millions of euros) (Notes) 2024 2023 Net sales (4) 38,632 35,947"
ROW = "Net sales (4) 38,632"


@pytest.mark.parametrize("heading", [
    "(Amounts in millions of euros)", "(in million euros)", "In millions of EUR Notes", "EUR million",
    "€ million € million € million", "2024 €m 2023 €m", "(€m)", "(Millones de euros)",
    "Cifras en millones de €",
    "(in millions of euros, except per share data in thousands)", "(M€)", "(in millions, euros)",
    "EUR 2024 2023 (million)", "€ 2024 2023 (million)"])
def test_the_heading_of_the_place_says_the_scale_and_the_currency(tmp_path, heading):
    page = f"{heading} (Notes) 2024 2023 {ROW} 35,947"
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones", ROW) == []
    assert codes(tmp_path, page, "38,6 mil M EUR", "38,632", "millones", ROW) == []
    assert "passage_source_unit" in codes(tmp_path, page, "38.632 miles de EUR", "38,632", "miles", ROW)
    assert "passage_source_unit" in codes(tmp_path, page, "38.632 EUR", "38,632", "unidades", ROW)
    assert "passage_currency" in codes(tmp_path, page, "38.632 M USD", "38,632", "millones", ROW)


@pytest.mark.parametrize("heading", ["£'000", "(£000)", "(thousands of pounds)", "£ thousand"])
def test_the_ways_to_say_thousands(tmp_path, heading):
    assert codes(tmp_path, f"Year ended {heading} {ROW} 35,947", "38,6 M GBP", "38,632", "miles", ROW) == []


def test_a_scale_that_follows_a_number_is_no_heading(tmp_path):
    page = f"{ROW} 35,947 of which 54 million euros came from abroad"
    message = found(tmp_path, page, "38.632 M EUR", "38,632", "millones", ROW)[0].message
    assert "millones, p. " in message  # it says the form that is accepted


def test_two_headings_that_differ_prove_neither(tmp_path):
    page = f"(in millions of euros) {ROW} 35,947 (in thousands of euros) Rents 12,345"
    assert "passage_source_unit" in codes(tmp_path, page, "38.632 M EUR", "38,632", "millones", ROW)
    longer = f"(in millions of euros) {ROW}"
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones", longer) == []
    page = f"(in millions of euros) {ROW} 35,947 (in millions of dollars) Rents 12,345"
    assert "passage_currency" in codes(tmp_path, page, "38.632 M EUR", "38,632", "millones", ROW)


def test_the_marker_may_name_the_page_that_says_the_scale(tmp_path):
    page = f"{ROW} 35,947 of the year"
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", ROW, rest=MILLIONS) == []
    assert "passage_source_unit" in codes(tmp_path, page, "38.632 miles de EUR", "38,632", "miles, p. 2", ROW,
                                          rest=MILLIONS)
    assert "passage_currency" in codes(tmp_path, page, "38.632 M USD", "38,632", "millones, p. 2", ROW,
                                       rest=MILLIONS)
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 9", ROW) == ["citation_page_missing"]
    # a page that says nothing
    assert "passage_currency" in codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", ROW)


def test_a_figure_per_share_is_not_in_the_scale_of_the_table(tmp_path):
    page = "In millions of CHF Net profit 11,174 Earnings per share (in CHF) Basic earnings per share 15 4.19"
    row = "Basic earnings per share 15 4.19"
    assert codes(tmp_path, page, "4,19 CHF", "4.19", "unidades", row) == []
    assert "passage_source_unit" in codes(tmp_path, page, "4,19 M CHF", "4.19", "millones", row)
    page = f"{MILLIONS} EARNINGS PER SHARE, euros (10) 1.884"
    row = "EARNINGS PER SHARE, euros (10) 1.884"
    assert codes(tmp_path, page, "1,884 EUR", "1.884", "unidades", row) == []


def test_a_figure_in_cents_is_not_in_dollars(tmp_path):
    page = ("$ million $ million Net sales 20,245 20,269 2,271 cents cents cents "
            "Basic earnings per share 105.9 173.2")
    row = "Basic earnings per share 105.9"
    assert "passage_currency" in codes(tmp_path, page, "105,9 USD", "105.9", "unidades", row)
    assert codes(tmp_path, page, "105,9 centavos", "105.9", "unidades", f"cents {row}") == []
    assert codes(tmp_path, page, "20.245 M USD", "20,245", "millones", "Net sales 20,245") == []


def test_prose_that_writes_an_amount_in_full_is_not_scaled_by_the_heading(tmp_path):
    page = "(in thousands of euros) Rents 38,632 and paid fees of €950,000 in the year"
    row = "paid fees of €950,000"
    assert codes(tmp_path, page, "950.000 EUR", "950,000", "unidades", row) == []
    assert "passage_source_unit" in codes(tmp_path, page, "950,0 M EUR", "950,000", "miles", row)
    page = "(in millions of dollars) Net sales $ 383,285 $ 394,328 of the year"  # the first row of a 10-K
    assert codes(tmp_path, page, "383.285 M USD", "383,285", "millones", "Net sales $ 383,285") == []


def test_a_count_is_not_in_the_scale_of_the_money(tmp_path):
    page = "(in millions of euros) Net sales 38,632 and staff of 5,480 at year end"
    assert codes(tmp_path, page, "5.480 empleados", "5,480", "unidades", "and staff of 5,480") == []
    assert codes(tmp_path, page, "5.480", "5,480", "unidades", "and staff of 5,480", after=" empleados") == []
    assert "passage_source_unit" in codes(tmp_path, page, "38.632", "38,632", "unidades", "Net sales 38,632")
    page = "Weighted number of shares million million Shares in issue 2,222 2,234"
    assert codes(tmp_path, page, "2.222 millones de acciones", "2,222", "millones", "in issue 2,222") == []
    assert "passage_source_unit" in codes(tmp_path, page, "2.222 acciones", "2,222", "unidades",
                                          "Shares in issue 2,222")


# ---- comma and point ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("page,rest,right,wrong,printed,scale", [
    ("A coupon of 1.875% due", "end", "1,875 %", "1.875 %", "1.875", "%"),
    ("A margin of 3,125% each year", "end", "3,125 %", "3.125 %", "3,125", "%"),
    ("Interest cover of 1.125x this year", "end", "1,125x", "1.125x", "1.125", "veces"),
    ("Notes of $1.250 billion due", EN, "1,25 mil M USD", "1.250 mil M USD", "1.250", "miles de millones"),
    ("Earnings per share (euros) 1.884", EN, "1,884 EUR", "1.884 EUR", "1.884", "unidades"),
    ("Net sales €289,972 of the year up 3,5% on last", EN, "289.972 EUR", "289,972 EUR", "289,972",
    "unidades"),
    ("Ventas (euros) 289.972 y un euribor del 3.5% medio", ES, "289.972 EUR", "289,972 EUR", "289.972",
     "unidades"),
])
def test_the_document_says_which_mark_parts_the_thousands(tmp_path, page, rest, right, wrong, printed, scale):
    assert codes(tmp_path, page, right, printed, scale, rest=rest) == []
    assert "passage_value" in codes(tmp_path, page, wrong, printed, scale, rest=rest)


def test_a_document_that_shows_both_styles_is_decided_by_the_place_or_refused(tmp_path):
    page = "Rentals (euros) 1.884 y 3,5% y 4,5%"
    even = "Rates 3.5% and 4.5%"
    assert codes(tmp_path, page, "1.884 EUR", "1.884", "unidades", "Rentals (euros) 1.884", rest=even) == []
    page = "Rentals (euros) 1.884 of 3,5% and 4.5%"
    for figure in ("1.884 EUR", "1,884 EUR"):
        got = found(tmp_path, page, figure, "1.884", "unidades", "Rentals (euros) 1.884", rest="end")
        assert got
        assert got[0].code == "passage_value" and "two ways" in got[0].message


# ---- a whole number ------------------------------------------------------------------------------------

@pytest.mark.parametrize("page,figure,printed,scale,rest", [
    ("Staff of 289 972, all told", "289 empleados", "289", "unidades", FR),
    ("Staff of 289 972, all told", "972 empleados", "972", "unidades", FR),
    ("The staff was 289 972. End of it", "289 empleados", "289", "unidades", FR),
    ("Ventes 12 345,6 M€ of the year", "12 M EUR", "12", "millones", FR),
    ("Ventes 12 345,6 M€ of the year", "345,6 M EUR", "345,6", "millones", FR),
    ("Rate of 4 1/2 per cent", "4 %", "4", "%", EN), ("Coupon of 3 ¾ % notes", "3 %", "3", "%", EN),
    ("Vacancy between 5 - 7% of space", "5 %", "5", "%", EN),
    ("Vacancy between 5-7% of space", "7 %", "7", "%", EN),
    ("Tonnes of 1.2 x 10^6 emitted", "1,2x", "1.2", "veces", EN),
    ("Output of 1.2 x 3 units", "1,2x", "1.2", "veces", EN),
    ("Exchange ratio of 1 : 5 shares", "1 acciones", "1", "unidades", EN),
])
def test_half_a_number_is_never_the_number(tmp_path, page, figure, printed, scale, rest):
    assert "passage_number_missing" in codes(tmp_path, page, figure, printed, scale, rest=rest)


@pytest.mark.parametrize("passage,figure,printed", [
    ("Notes 2024 2023 Sales 3 91 354", "91.354 M CHF", "91 354"),
    ("2023 Sales 3 91 354 92 998 Other", "91.354 M CHF", "91 354"),
    ("2023 Sales 3 91 354 92 998 Other", "93,0 mil M CHF", "92 998"),
    ("Other revenue 366", "366 M CHF", "366"),
    ("Cost of goods sold (48 670)", "-48.670 M CHF", "48 670"),
    ("Cost of goods sold (48 670)", "-48.670 M CHF", "(48 670)")])
def test_a_document_may_part_its_thousands_with_a_space(tmp_path, passage, figure, printed):
    page = ("In millions of CHF\nNotes\n2024\n2023\nSales\n3\n91 354\n92 998\nOther revenue\n366\n353\n"
            "Cost of goods sold\n(48 670)\n(50 328)")
    assert codes(tmp_path, page, figure, printed, "millones", passage, rest=FR) == []


@pytest.mark.parametrize("passage,figure,printed", [
    ("of euros) Revenue 3 289,972", "290,0 M EUR", "289,972"),
    ("Finance income 5 480 400", "480 mil EUR", "480"),
    ("Operating profit (EBIT) 250 135", "250 mil EUR", "250"),
    ("Operating profit (EBIT) 250 135", "135 mil EUR", "135")])
def test_in_a_document_with_commas_a_space_parts_two_columns(tmp_path, passage, figure, printed):
    page = ("(in thousands of euros) Revenue 3 289,972 271,334 Finance income 5 480 400 "
            "Operating profit (EBIT) 250 135")
    assert codes(tmp_path, page, figure, printed, "miles", passage) == []


# ---- the sign ------------------------------------------------------------------------------------------

@pytest.mark.parametrize("printed", [
    "(SEK 1,234)", "-SEK 1,234", "(SEKm 1,234)", "(SEK 1,234m)", "(SEK 1,234 million)", "SEK (1,234) million",
    "SEK -1,234", "minus SEK 1,234", "SEK \uff0d1,234", "SEK \ufe631,234", "SEK \u27961,234",
    "SEK \u207b1,234", "SEK \uf02d1,234"])
def test_a_negative_is_negative_whatever_stands_between(tmp_path, printed):
    page = f"(in millions of SEK) Net result {printed} there"
    assert codes(tmp_path, page, "-1.234 M SEK", "1,234", "millones") == []
    assert "passage_sign" in codes(tmp_path, page, "1.234 M SEK", "1,234", "millones")


@pytest.mark.parametrize("printed", ["1,234-", "-\n1,234", "- 1,234", "(1,234 of which", "<1,234",
                                     "10 minus 1,234"])
def test_a_sign_that_cannot_be_told_is_refused_both_ways(tmp_path, printed):
    page = f"(in millions of euros) Net result {printed} there"
    for figure in ("1.234 M EUR", "-1.234 M EUR"):
        assert "passage_sign" in codes(tmp_path, page, figure, "1,234", "millones", page.replace("\n", " "))


def test_at_least_is_no_minus(tmp_path):
    assert codes(tmp_path, "Alquila al menos 1.234 viviendas", "1.234 viviendas", "1.234", "unidades",
                 rest=ES) == []


# ---- the value -----------------------------------------------------------------------------------------

@pytest.mark.parametrize("figure,printed,scale,ok", [
    ("1 mil M EUR", "500.0", "millones", False), ("500 M EUR", "500.0", "millones", True),
    ("0,5 mil M EUR", "500.0", "millones", True)])
def test_rounding_moves_a_figure_one_per_cent_at_most(tmp_path, figure, printed, scale, ok):
    got = codes(tmp_path, "Rental income of €500.0 million", figure, printed, scale)
    assert (got == []) is ok and (ok or "passage_value" in got)


def test_a_multiple_is_not_rounded_to_another(tmp_path):
    assert "passage_value" in codes(tmp_path, "Net debt to value 0.5x", "1x", "0.5", "veces")
    assert codes(tmp_path, "Net debt to value 9.96x", "10,0x", "9.96", "veces") == []


def test_a_zero_is_only_a_zero(tmp_path):
    assert codes(tmp_path, "Fees of €0 this year", "0 EUR", "0", "unidades") == []
    assert "passage_value" in codes(tmp_path, "Fees of €0.4 this year", "0 EUR", "0.4", "unidades")


# ---- what stands around the marker of the note ---------------------------------------------------------

def around(tmp_path, before="", after=""):
    page = "Staff of 289,972 people"
    marker = f"[dato: {DOC}, p. 1; «{page}»; 289,972; unidades]"
    return [f.code for f in check_note(f"Son {before}289.972 {marker}{after}.", world(tmp_path, page,
                EN)).findings]


@pytest.mark.parametrize("after", [
    " millares", " millar", " cientos", " docenas", " decenas de miles", " m€", " MM€", " MM", " mill.",
    " mill. de euros", " Mrd", " kEUR", " MEUR", " megavatios", " hectáreas", " metros cuadrados",
    " toneladas",
    " céntimos", " cts", " peniques", " ptas", " ₹", " por mil", " ‰", " p.b.", " p.p.", " coma cinco",
    " de cada cien", " (miles de euros)", ", en millones de euros", " - 5", " × 1.000", " MAD", " PLN"])
def test_a_unit_after_the_marker_is_refused(tmp_path, after):
    assert "passage_unit_after" in around(tmp_path, after=after)


@pytest.mark.parametrize("after", [" empleados", ", tres años después", " en total", " y sigue",
                                   "; lo demás no",
                                   " (la mayoría en Madrid)", " — el resto no", " LTV aparte", " a cierre"])
def test_ordinary_words_after_the_marker_are_fine(tmp_path, after):
    assert around(tmp_path, after=after) == []


@pytest.mark.parametrize("before", [
    "SEK ", "MAD ", "docena ", "millares ", "dos coma ", "cero coma ", "minus ", "negativo de ", "(-) ",
    "(−) ",
    "menos: ", "menos (", "bajo cero ", "▼ ", "↓ ", "euros "])
def test_what_changes_the_figure_before_it_is_refused(tmp_path, before):
    assert "passage_no_figure" in around(tmp_path, before=before)


@pytest.mark.parametrize("figure,rest", [("1.234 cosas", ""), ("60 MVA", "")])
def test_a_unit_the_grammar_does_not_know_is_no_figure(tmp_path, figure, rest):
    assert "passage_no_figure" in codes(tmp_path, "There are 1,234 of them", figure, "1,234", "unidades")


def test_a_short_passage_says_how_to_make_it_longer(tmp_path):
    message = found(tmp_path, "In EUR (17) 196 of the group", "196 M EUR", "196", "millones",
                    "In EUR (17) 196")[0].message
    assert "a word of three letters or more" in message and "the words before or after" in message


# ---- the rules a seeded fault went past -----------------------------------------------------------------

def test_a_heading_far_from_the_number_is_of_another_table(tmp_path):
    far = "Assets (in thousands of euros) " + "of the notes to the accounts " * 300
    row = "Net sales of the group 290.0"
    assert "passage_currency" in codes(tmp_path, far + row, "290,0 mil EUR", "290.0", "miles", row)
    near = far + "(in millions of dollars) Net sales of the group 290.0"
    assert codes(tmp_path, near, "290,0 M USD", "290.0", "millones", "Net sales of the group 290.0") == []


def test_a_remark_in_brackets_is_no_negative(tmp_path):
    page = "It spent 359 million euros in 2024 (358 million euros in 2023)"
    assert codes(tmp_path, page, "358 M EUR", "358", "millones") == []
    assert "passage_sign" in codes(tmp_path, page, "-358 M EUR", "358", "millones")


def test_the_document_decides_how_a_number_reads_and_not_the_page(tmp_path):
    page = "Net sales of €289,972 and growth of 3,5 and 4,25 points"  # two slips of the hand, in one page
    assert codes(tmp_path, page, "289.972 EUR", "289,972", "unidades",
                 rest="Totals 12,345,678 98,765,432 1,234,567 7,654,321") == []


@pytest.mark.parametrize("page", ["Net loss (1,234) million euros and net loss 1,234 million euros",
                                  "Net loss 1,234 million euros and net loss (1,234) million euros"])
def test_two_places_of_the_passage_with_two_signs_prove_none(tmp_path, page):
    for figure in ("1.234 M EUR", "-1.234 M EUR"):
        assert "passage_sign" in codes(tmp_path, page, figure, "1,234", "millones")


@pytest.mark.parametrize("glued", ["x", "5", "(", "«", "~"])
def test_nothing_is_glued_after_the_marker(tmp_path, glued):
    page = "Net sales of €290.0 million"
    assert codes(tmp_path, page, "290,0 M EUR", "290.0", "millones", after=glued) != []


def test_a_scale_the_source_says_nowhere_is_refused(tmp_path):
    assert "passage_source_unit" in codes(tmp_path, "Net sales €290.0 €280.0", "290,0 M EUR", "290.0",
                                         "millones")


@pytest.mark.parametrize("unit", ["MW", "employees", "%", "years"])
def test_a_heading_in_money_does_not_make_money_of_what_has_a_unit(tmp_path, unit):
    page = f"(in millions of euros) Net sales 290.0 and capacity or staff of 60 {unit}"
    assert "passage_source_unit" in codes(tmp_path, page, "60 M EUR", "60", "millones")


def test_a_sign_that_cannot_be_told_says_so(tmp_path):
    one = found(tmp_path, "Net loss of - €1,234 million", "-1.234 M EUR", "1,234", "millones")[0]
    assert one.code == "passage_sign" and "cannot be told" in one.message


@pytest.mark.parametrize("row", ["Dividend of the year, euros 1.88", "Dividend of the year (euros) 1.88",
                                 "Dividend of the year (euros) 7 1.88"])
def test_a_row_that_names_its_currency_is_in_units_of_it(tmp_path, row):
    page = "(in millions of euros) Net sales 290.0 " + row
    assert codes(tmp_path, page, "1,88 EUR", "1.88", "unidades", row) == []
    assert codes(tmp_path, page, "1,88 M EUR", "1.88", "millones", row) != []


def test_a_sign_between_two_numbers_is_of_the_first(tmp_path):
    page = "Fees of the year 290 € 310 in the next"
    assert codes(tmp_path, page, "290 EUR", "290", "unidades") == []
    assert "passage_currency" in codes(tmp_path, page, "310 EUR", "310", "unidades")


def test_a_word_of_money_in_the_prose_is_no_heading(tmp_path):
    page = "The euro fell in the year. Net sales of 290.0 million"
    assert "passage_currency" in codes(tmp_path, page, "290,0 M EUR", "290.0", "millones")


@pytest.mark.parametrize("page", [
    "(in millions) $ $ $ Net sales 290.0 280.0 270.0 cents cents cents Earnings per share 105.9 103.1 99.2",
    "(in millions of dollars) Net sales 290.0 280.0 Dividend per share (in euros) 1.05 1.03",
    "(in millions of dollars, except the capital, in thousands of euros) Net sales 290.0 280.0"])
def test_another_currency_of_the_page_is_not_of_the_table(tmp_path, page):
    assert codes(tmp_path, page, "290,0 M USD", "290.0", "millones", "Net sales 290.0") == []


@pytest.mark.parametrize("page", ["Fees of the year 290 EUR. Then Fees of the year 290 USD",
                                  "Fees of the year 290 USD. Then Fees of the year 290 EUR"])
def test_two_places_of_the_passage_with_two_units_prove_none(tmp_path, page):
    for currency in ("EUR", "USD"):
        assert "passage_currency" in codes(tmp_path, page, f"290 {currency}", "290", "unidades",
                                           "Fees of the year 290")


# ---- weak or contrary evidence: neither reading passes ---------------------------------------------------

M_EUR, K_EUR = "Income statement\n(In millions of euros)\n2024 2023\n", "(In thousands of euros)\n2024 2023\n"


def told(tmp_path, page, passage, printed, *tries, rest=EN):
    """The codes of each ``(figure, scale)`` for the same number of the same passage."""
    return [codes(tmp_path, page, figure, printed, scale, passage, rest=rest) for figure, scale in tries]


APPLE = ("CONSOLIDATED STATEMENTS OF OPERATIONS\n(In millions, except number of shares, which are "
         "reflected in thousands, and per-share amounts)\nNet sales:\nProducts\n$\n298,085\n$\n316,199\n"
         "Services\n85,200\n"
         "78,129\nTotal net sales\n383,285\n394,328\nOther income/(expense), net\n(565\n)\n(334\n)\n"
         "Earnings per share:\nBasic\n$\n6.16\n$\n6.15\nDiluted\n$\n6.13\n$\n6.11\n"
         "Shares used in computing earnings per share:\nBasic\n15,744,231\n16,215,963\nDiluted\n15,812,547\n"
         "16,325,819\nSee accompanying Notes to Consolidated Financial Statements.")


@pytest.mark.parametrize("passage,printed,right,wrong", [
    ("Shares used in computing earnings per share: Basic 15,744,231", "15,744,231",
     ("15.744.231 miles de acciones", "miles"), ("15.744.231 acciones", "unidades")),
    ("Shares used in computing earnings per share: Basic 15,744,231", "15,744,231",
     ("15.744 M de acciones", "miles"), ("15.744.231 millones de acciones", "millones")),
    ("Basic 15,744,231 16,215,963 Diluted 15,812,547", "15,812,547",
     ("15.812.547 miles de acciones", "miles"),
     ("15.812.547 acciones", "unidades")),
    ("Total net sales 383,285", "383,285", ("383.285 M USD", "millones"), ("383.285 M EUR", "millones")),
    ("Total net sales 383,285", "383,285", ("383,3 mil M USD", "millones"),
     ("383.285 miles de USD", "miles")),
    ("Products $ 298,085 $ 316,199 Services 85,200", "85,200", ("85.200 M USD", "millones"),
     ("85.200 USD", "unidades")),
    ("Net sales: Products $ 298,085 $ 316,199", "316,199", ("316.199 M USD", "millones"),
     ("316.199 USD", "unidades")),
    ("Other income/(expense), net (565 )", "565", ("-565 M USD", "millones"), ("565 M USD", "millones")),
    ("Earnings per share: Basic $ 6.16", "6.16", ("6,16 USD", "unidades"), ("6,16 M USD", "millones")),
    ("Earnings per share: Basic $ 6.16 $ 6.15 Diluted $ 6.13", "6.13", ("6,13 USD", "unidades"),
     ("6,13 miles de USD", "miles")),
])
def test_a_statement_of_the_united_states(tmp_path, passage, printed, right, wrong):
    good, bad = told(tmp_path, APPLE, passage, printed, right, wrong)
    assert good == [] and bad != []


@pytest.mark.parametrize("heading,right,wrong", [
    ("(In millions, except per share data)", "millones", ("miles", "unidades")),
    ("(In thousands, except share and per share data)", "unidades", ("miles", "millones")),
    ("(In millions, except share data in thousands and per share data)", "miles", ("millones", "unidades"))])
def test_the_scale_of_the_shares_is_the_one_its_heading_gives_them(tmp_path, heading, right, wrong):
    page = f"Statement\n{heading}\n2024 2023\nNet sales\n$ 383,285\nWeighted average shares\n15,744 15,812"
    assert codes(tmp_path, page, f"15.744 {right if right != 'unidades' else ''} acciones".replace("  ", " ")
                 .replace("nes a", "nes de a").replace("les a", "les de a"), "15,744", right,
                 "Weighted average shares 15,744") == []
    for scale in wrong:
        unit = {"unidades": "acciones", "miles": "miles de acciones",
                "millones": "millones de acciones"}[scale]
        assert "passage_source_unit" in codes(tmp_path, page, f"15.744 {unit}", "15,744", scale,
                                              "Weighted average shares 15,744")


def test_a_bare_scale_says_nothing_of_what_is_no_money(tmp_path):
    page = "(In millions)\n2024 2023\nNet sales\n$ 383,285\nNumber of people at year end\n161,000 5"
    for figure, scale in (("161.000 empleados", "unidades"), ("161.000 millones de empleados", "millones")):
        got = found(tmp_path, page, figure, "161,000", scale, "Number of people at year end 161,000")
        assert got
        assert got[0].code == "passage_source_unit" and "[cita]" in got[0].message


@pytest.mark.parametrize("title,row", [
    ("Earnings per share", "Basic 0.91"), ("Earnings per share\n2024 2023", "Basic 0.91"),
    ("Earnings per share\nBasic\n0.93 0.85", "Diluted 0.91"),
    ("Beneficio por acción (euros)", "Básico 0.91"),
    ("Earnings per share\nBasic\n0.93 0.85", "Diluted from continuing operations 0.91")])
def test_a_row_under_a_title_per_share_is_not_in_millions(tmp_path, title, row):
    page = f"{M_EUR}Net sales\n38,632 35,947\n{title}\n{row} 0.85\nTotal"
    long = " ".join(f"{title} {row}".split())
    for figure, scale in (("0,91 EUR", "unidades"), ("0,91 M EUR", "millones")):
        got = found(tmp_path, page, figure, "0.91", scale, f"{row} 0.85 Total")
        assert got
        assert got[0].code == "passage_source_unit" and "per share" in got[0].message
        assert "declare" not in got[0].message
    # a page that says «millions» is of the table, not of the share
    assert "passage_source_unit" in codes(tmp_path, page, "0,91 M EUR", "0.91", "millones, p. 1",
                                          f"{row} 0.85 Total")
    good, bad = told(tmp_path, page, long, "0.91", ("0,91 EUR", "unidades"), ("0,91 M EUR", "millones"))
    assert good == [] and "passage_source_unit" in bad


@pytest.mark.parametrize("row", ["EPS diluted 0.91", "BPA básico 0.91", "Diluted EPS 0.91",
                                 "Earnings per diluted ordinary share 0.91", "Earnings per-share basic 0.91",
                                 "Dividendo por acción ordinaria 0.91"])
def test_a_row_that_speaks_of_a_share_is_in_units(tmp_path, row):
    good, bad = told(tmp_path, f"{M_EUR}Net sales\n38,632 35,947\n{row} 0.85", row, "0.91",
                     ("0,91 EUR", "unidades"), ("0,91 M EUR", "millones"))
    assert good == [] and "passage_source_unit" in bad


@pytest.mark.parametrize("before", ["Earnings per share\n0.91 0.85\n",
                                    "(except earnings per share)\n",
                                    "The dividend was of 0.5 euros per share.\n"])
def test_the_row_after_the_one_of_the_share_is_in_the_scale_of_the_table(tmp_path, before):
    page = f"{M_EUR}{before}Dividends paid\n2,501 2,400"
    good, bad = told(tmp_path, page, "Dividends paid 2,501", "2,501", ("2.501 M EUR", "millones"),
                     ("2.501 EUR", "unidades"))
    assert good == [] and "passage_source_unit" in bad
    before = " ".join(before.split())
    assert codes(tmp_path, page, "2.501 EUR", "2,501", "unidades", f"{before} Dividends paid 2,501") != []


@pytest.mark.parametrize("prose", [
    "The bonds are denominated in US dollars and mature soon.", "It holds dollars, euros and other money.",
    "The bank lends in dollars", "Its (US dollar bonds) mature soon."])
def test_a_currency_in_the_prose_is_no_heading(tmp_path, prose):
    page = f"Notes\n{prose}\nNet sales in stores\n38,632 35,947"
    row = "Net sales in stores 38,632"
    for scale in ("millones", "miles", "unidades"):
        assert "passage_currency" in codes(tmp_path, page, "38.632 M USD", "38,632", scale, row)
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", row, rest=MILLIONS) == []
    assert "passage_currency" in codes(tmp_path, page, "38.632 M USD", "38,632", "millones, p. 2", row,
                                       rest=MILLIONS)


@pytest.mark.parametrize("prose", [
    "It has a loan of twenty million euros.", "Several million euros were spent.",
    "It lends several million euros.", "Twenty million euros were lent.",
    "deudas de hasta un millón de euros",
    "Un millón de euros se ha pagado.", "Varios millones de euros se han pagado.",
    "unos millones de euros (varios millones de euros)", "The rents rose by a few million euros"])
def test_an_amount_in_words_is_no_heading(tmp_path, prose):
    page = f"{K_EUR}Rent of the offices\n4,321 4,100\nNotes\n{prose}"
    good, bad = told(tmp_path, page, "Rent of the offices 4,321", "4,321", ("4.321 miles de EUR", "miles"),
                     ("4.321 M EUR", "millones"))
    assert good == [] and "passage_source_unit" in bad
    page = page.replace(K_EUR, "")
    for figure, scale in (("4.321 miles de EUR", "miles"), ("4.321 M EUR", "millones"),
                          ("4.321 EUR", "unidades")):
        assert codes(tmp_path, page, figure, "4,321", scale, "Rent of the offices 4,321") != []


@pytest.mark.parametrize("heading", ["MILES DE EUROS", "Miles de euros", "TEUR", "T€", "Thousands of euros",
                                     "Thousand euros", "IMPORTES EN MILES DE EUROS",
                                     "Importes, miles de euros",
                                     "(Euros in thousands)", "(EUR in thousands, except per share data)",
                                     "31.12.2024 Miles de euros"])
def test_a_heading_of_thousands(tmp_path, heading):
    good, bad = told(tmp_path, f"Balance\n{heading}\nRental income\n289,972 271,334", "Rental income 289,972",
                     "289,972", ("290,0 M EUR", "miles"), ("289.972 M EUR", "millones"))
    assert good == [] and "passage_source_unit" in bad


def test_a_heading_of_things_is_not_of_the_money(tmp_path):
    page = "Homes let, in thousands of units\n12 11\n(in millions of euros)\nRental income\n289,972 271,334"
    good, bad = told(tmp_path, page, "Rental income 289,972", "289,972", ("289.972 M EUR", "millones"),
                     ("289.972 miles de EUR", "miles"))
    assert good == [] and "passage_source_unit" in bad


def test_the_page_named_decides_between_the_headings_of_the_place(tmp_path):
    page = "(in millions of euros)\nSites\n12.5 13.1\n(in thousands of euros)\nRent of the tenants\n4,321 4,1"
    row, own = "Rent of the tenants 4,321", "(in thousands of euros) Rents"
    for figure, scale in (("4.321 miles de EUR", "miles"), ("4.321 M EUR", "millones")):
        got = found(tmp_path, page, figure, "4,321", scale, row)
        assert got
        assert got[0].code == "passage_source_unit" and "«miles» and «millones»" in got[0].message
    good, bad = told(tmp_path, page, row, "4,321", ("4.321 miles de EUR", "miles, p. 2"),
                     ("4.321 M EUR", "millones, p. 2"), rest=own)
    assert good == [] and "passage_source_unit" in bad
    # never over what stands beside the number, nor over the passage
    beside = "Rent of the tenants of €4,321 million in the year"
    assert "passage_source_unit" in codes(tmp_path, beside, "4.321 miles de EUR", "4,321", "miles, p. 2",
                                          rest=own)
    assert "passage_source_unit" in codes(tmp_path, page, "12,5 miles de EUR", "12.5", "miles, p. 2",
                                          "(in millions of euros) Sites 12.5", rest=own)


def test_a_page_named_that_says_nothing_is_refused(tmp_path):
    page = f"{M_EUR}Net sales in stores\n38,632 35,947"
    got = found(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", "Net sales in stores 38,632")
    assert got
    assert got[0].code == "passage_source_unit" and "p. 2" in got[0].message
    # it gives the currency, and the place the scale
    page = page.replace(" of euros", "")
    row = "Net sales in stores 38,632"
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", row, rest=MILLIONS) == []
    assert "passage_currency" in codes(tmp_path, page, "38.632 M EUR", "38,632", "millones", row)


def test_a_message_tells_to_declare_only_what_stands_beside_or_in_the_passage(tmp_path):
    page = f"{M_EUR}Net sales in stores\n38,632 35,947 and it lent €12 million"
    row = "Net sales in stores 38,632"
    heading = found(tmp_path, page, "38.632 EUR", "38,632", "unidades", row)[0].message
    assert "a heading of p. 1 says «millones»" in heading and "declare" not in heading
    assert "per share" in heading and "p. 3" in heading
    beside = found(tmp_path, page, "12 EUR", "12", "unidades", "it lent €12 million")[0].message
    assert "«millones»" in beside and "declare" in beside
    currency = found(tmp_path, page, "38.632 M USD", "38,632", "millones", row)[0].message
    assert "a heading of p. 1 says EUR" in currency and "write the one" not in currency
    named = found(tmp_path, f"{row} 35,947", "38.632 miles de EUR", "38,632", "miles, p. 2", row,
                  rest=MILLIONS)[0].message
    assert "a heading of p. 2 says «millones»" in named and "declare" not in named


def test_a_column_in_another_currency_makes_the_currency_doubtful(tmp_path):
    page = "(in millions of euros)\n2025 2024 2025 (USD, translated)\nNet sales\n38,632 35,9 41,800"
    row = "Net sales 38,632 35,9 41,800"
    for figure, printed in (("41.800 M EUR", "41,800"), ("41.800 M USD", "41,800"),
                            ("38.632 M EUR", "38,632")):
        assert "passage_currency" in codes(tmp_path, page, figure, printed, "millones", row)
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", row, rest=MILLIONS) == []


@pytest.mark.parametrize("row,printed,figure", [
    ("% of net sales 28.3", "28.3", "28,3 M EUR"), ("LTV of the group 28.3", "28.3", "28,3 M EUR"),
    ("Gross margin 57.8", "57.8", "57,8 M EUR"), ("Occupancy rate 94.2", "94.2", "94,2 M EUR"),
    ("Tasa de ocupación 94.2", "94.2", "94,2 M EUR"),
    ("Employees at year end 162,083", "162,083", "162.083 M EUR"),
    ("Number of stores 5,460", "5,460", "5.460 M EUR"),
    ("Plantilla media 162,083", "162,083", "162.083 M EUR")])
def test_a_ratio_or_a_count_with_no_unit_is_not_money_by_the_heading(tmp_path, row, printed, figure):
    page = f"{M_EUR}Net sales\n38,632 35,947\n{row} 12"
    got = found(tmp_path, page, figure, printed, "millones", row)
    assert got
    assert got[0].code == "passage_source_unit" and "declare" not in got[0].message


@pytest.mark.parametrize("row", ["Liability interest rate 8,260", "Gross margin 22,343",
                                 "Receivables from employees 1,234"])
def test_an_amount_whose_row_names_a_rate_is_still_money(tmp_path, row):
    printed = row.split()[-1]
    assert codes(tmp_path, f"{M_EUR}{row} 1,200", f"{printed.replace(',', '.')} M EUR", printed, "millones",
                 row) == []


def test_a_word_in_capitals_is_not_the_rial(tmp_path):
    page = f"{K_EUR}Increase in IRR\n(209,144) (196,2)\nINCREASE IN ALL AND TOP\n12,345 1,2"
    assert codes(tmp_path, page, "-209,1 M EUR", "209,144", "miles", "Increase in IRR (209,144)") == []
    assert codes(tmp_path, page, "12,3 M EUR", "12,345", "miles", "INCREASE IN ALL AND TOP 12,345") == []


@pytest.mark.parametrize("page,passage,figure", [
    ("Net sales\n$ 383,285 $ 394,328", "Net sales $ 383,285", "383.285 USD"),
    ("Net sales\n€383,285\nCosts\n€394,328", "Net sales €383,285", "383.285 EUR")])
def test_a_sign_in_a_table_with_no_heading_does_not_say_units(tmp_path, page, passage, figure):
    got = found(tmp_path, page, figure, "383,285", "unidades", passage)
    assert got
    assert got[0].code == "passage_source_unit" and "p. 3" in got[0].message
    assert codes(tmp_path, "It paid €383,285 in fees", figure.replace("USD", "EUR"), "383,285",
                 "unidades") == []


@pytest.mark.parametrize("beside", ["It lent $5 million to it.", "Its loan of USD 12,000 was paid.",
                                    "Net sales\n$ 5,000\nand a loan of €5,000 here"])
def test_a_currency_of_the_prose_or_two_are_not_of_a_bare_row(tmp_path, beside):
    page = f"(In millions)\n{beside}\nTotal of the assets\n383,285 394,328"
    assert "passage_currency" in codes(tmp_path, page, "383.285 M USD", "383,285", "millones",
                                       "Total of the assets 383,285")


def test_a_page_in_the_other_style_is_read_as_it_is_written_or_not_at_all(tmp_path):
    clear = f"{K_EUR}Net income\n289,972 251,884\nRevenue\n1,884,972 1,701,555"
    row = "Net income 289,972"
    good, bad = told(tmp_path, clear, row, "289,972", ("290,0 M EUR", "miles"), ("290 mil EUR", "miles"),
                     rest=ES)
    assert good == [] and "passage_value" in bad
    weak = f"{K_EUR}Net income\n289,972"  # one number against the document
    for figure in ("290,0 M EUR", "290 mil EUR"):
        got = found(tmp_path, weak, figure, "289,972", "miles", row, rest=ES)
        assert got
        assert got[0].code == "passage_value" and "two ways" in got[0].message


BRACKETS = "Costs (12,345) and (98,765) of 12,345,678"


@pytest.mark.parametrize("page,passage,figure,printed", [
    ("NET PROFIT\n-\n6,220 5,877", "NET PROFIT - 6,220", "6.220 M EUR", "6,220"),
    ("Income tax\n-\n(1,220) (5,877)", "Income tax - (1,220)", "-1.220 M EUR", "1,220")])
def test_a_dash_of_an_empty_cell_is_no_minus(tmp_path, page, passage, figure, printed):
    other = figure[1:] if figure[0] == "-" else f"-{figure}"
    right, wrong = told(tmp_path, M_EUR + page, passage, printed, (figure, "millones"), (other, "millones"),
                        rest=BRACKETS)
    assert right == [] and "passage_sign" in wrong
    for rest in (EN, f"{BRACKETS} and -4,321 there"):  # no brackets, or a minus glued to its number
        if figure[0] != "-":
            assert "passage_sign" in codes(tmp_path, M_EUR + page, figure, printed, "millones", passage,
                                           rest=rest)


def test_a_row_of_negative_things_is_no_minus(tmp_path):
    page = f"{K_EUR}Bases imponibles negativas\n21,468 20,294"
    right, wrong = told(tmp_path, page, "Bases imponibles negativas 21,468", "21,468",
                        ("21,5 M EUR", "miles"),
                        ("-21,5 M EUR", "miles"))
    assert right == [] and "passage_sign" in wrong
    page = "un flujo negativo de 45 millones de euros"
    assert "passage_sign" in codes(tmp_path, page, "45 M EUR", "45", "millones")


@pytest.mark.parametrize("row", ["Interest rate derivatives 351", "Derivados de tipo de interés 351"])
def test_a_derivative_on_rates_is_an_amount(tmp_path, row):
    assert codes(tmp_path, f"{K_EUR}{row}", "351 mil EUR", "351", "miles", row) == []


@pytest.mark.parametrize("label", ["Dividends paid (EUR 0.50 per share)",
                                   "Dividends paid (0.50 euros per share)",
                                   "Dividends paid, 50 cents per share,"])
def test_an_amount_per_share_in_the_label_is_not_of_the_row(tmp_path, label):
    """The mention is of the number before it, not of the total of the row."""
    good, bad = told(tmp_path, f"{M_EUR}{label}\n1,540 1,300", f"{label} 1,540", "1,540",
                     ("1.540 M EUR", "millones"), ("1.540 EUR", "unidades"))
    assert good == [] and "passage_source_unit" in bad


@pytest.mark.parametrize("heading", ["€'000,000", "£'000,000", "€000,000"])
def test_six_zeros_are_millions(tmp_path, heading):
    unit = "GBP" if "£" in heading else "EUR"
    good, bad = told(tmp_path, f"{heading}\n2024 2023\nNet sales of goods\n38,632 35,9",
                     "Net sales of goods 38,632", "38,632", (f"38.632 M {unit}", "millones"),
                     (f"38.632 miles de {unit}", "miles"))
    assert good == [] and "passage_source_unit" in bad


@pytest.mark.parametrize("n", ["1,540", "540"])
def test_a_total_whose_row_speaks_of_a_share_is_in_no_scale(tmp_path, n):
    """«Profit used in earnings per share 1,540» is a total, and no other row says so."""
    row = f"Profit used in earnings per share {n}"
    es = n.replace(",", ".")
    page = f"{M_EUR}{row} 1,300"
    for figure, scale in ((f"{es} M EUR", "millones"), (f"{es} EUR", "unidades")):
        got = found(tmp_path, page, figure, n, scale, row)
        assert got
        assert got[0].code == "passage_source_unit" and "p. 3" in got[0].message
        assert "declare the scale" not in got[0].message
    assert codes(tmp_path, page, f"{es} M EUR", n, "millones, p. 1", row) == []
    assert "passage_source_unit" in codes(tmp_path, page, f"{es} EUR", n, "unidades, p. 1", row)
    assert codes(tmp_path, page, f"{es} M EUR", n, "millones", f"{M_EUR}{row}".replace("\n", " ")) == []
    won = "(In millions of KRW)\nBasic earnings per share (in KRW) 1,540"
    assert codes(tmp_path, won, "1.540 KRW", "1,540", "unidades", won.split("\n")[1]) == []


def test_a_currency_in_the_row_under_a_bare_scale_says_no_units(tmp_path):
    """«Net sales (€)» under «(In millions)»: units or millions, the page has to be named."""
    row = "Net sales (€) 38,632"
    page = f"(In millions)\n2024 2023\n{row} 35,9"
    right, wrong = told(tmp_path, page, row, "38,632", ("38.632 M EUR", "millones"),
                        ("38.632 EUR", "unidades"))
    assert "passage_source_unit" in right and "passage_source_unit" in wrong
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 1", row) == []


def test_an_exception_that_names_no_share_is_not_of_the_shares(tmp_path):
    page = "(In millions, except staff, in thousands)\n2024 2023\nNumber of shares outstanding\n15,812 15,700"
    right, wrong = told(tmp_path, page, "Number of shares outstanding 15,812", "15,812",
                        ("15.812 M de acciones", "millones"), ("15.812 miles de acciones", "miles"))
    assert right == [] and "passage_source_unit" in wrong


@pytest.mark.parametrize("after", [" de inmuebles", " de acciones", " en acciones", ""])
def test_an_amount_of_money_spent_on_things_is_money(tmp_path, after):
    """«6.153,6 M EUR [dato] de inmuebles»: the noun after the marker says what the money is of."""
    page = "Thousands of euros\nRental income\n%\nMadrid\n247,639\n46%\n6,153,629\n51%"
    row = "Madrid 247,639 46% 6,153,629 51%"
    assert codes(tmp_path, page, "6.153,6 M EUR", "6,153,629", "miles", row, after=after) == []
    assert "passage_source_unit" in codes(tmp_path, page, "6.153.629 M EUR", "6,153,629", "millones", row,
                                          after=after)


@pytest.mark.parametrize("row,printed,written", [
    ("Número medio ponderado de acciones en circulación 18.392.117", "18.392.117", "18.392.117"),
    ("Número medio de acciones propias 156.789", "156.789", "156.789")])
def test_an_average_number_of_shares_is_not_money_of_its_table(tmp_path, row, printed, written):
    page = f"(Miles de euros)\n2024 2023\nResultado neto 23.541 20.100\n{row}"
    money, shares = told(tmp_path, page, row, printed, (f"{written} miles de EUR", "miles"),
                         (f"{written} acciones", "unidades"), rest=ES)
    assert "passage_source_unit" in money and shares == []


def test_shares_left_out_of_the_scale_are_in_units_whatever_another_table_says(tmp_path):
    page = "(In millions, except share data)\nNumber of shares 15,812,547\n(In thousands)\nHomes 1,204"
    right, wrong = told(tmp_path, page, "(In millions, except share data) Number of shares 15,812,547",
                        "15,812,547", ("15.812.547 acciones", "unidades"),
                        ("15.812.547 miles de acciones", "miles"))
    assert right == [] and "passage_source_unit" in wrong


@pytest.mark.parametrize("prose", ["Deliveries in thousands of pallets",
                                   "The company still owes thousand dollars"])
def test_a_scale_of_something_else_is_not_of_the_money(tmp_path, prose):
    page = f"{prose}\nNet sales of goods $ 38,632"
    assert "passage_source_unit" in codes(tmp_path, page, "38,6 M USD", "38,632", "miles",
                                          "Net sales of goods $ 38,632")


# ---- a share beside a total, and the headings of two places ----------------------------------------------

BALANCE = ("CONSOLIDATED BALANCE SHEETS\n(In millions, except number of shares, which are reflected in "
           "thousands, and par value)\n")
SHARES = "15,550,061 and 15,943,425 shares issued and outstanding"
BOTH = (("15.943.425 acciones", "unidades"), ("15.943.425 miles de acciones", "miles"),
        ("15.943.425", "unidades"))


def test_shares_beside_the_number_under_a_heading_in_thousands_prove_neither(tmp_path):
    page = f"{BALANCE}Total liabilities\n290,437\nCommon stock: {SHARES}\n73,812"
    for figure, scale in BOTH:
        got = found(tmp_path, page, figure, "15,943,425", scale, SHARES)
        assert [f.code for f in got] == ["passage_source_unit"]
        assert "another scale («miles»)" in got[0].message and "declare the scale" not in got[0].message
    # the money of the row is still in millions
    row = "15,943,425 shares issued and outstanding 73,812"
    assert told(tmp_path, page, row, "73,812", ("73.812 M USD", "millones")) == [["passage_currency"]]
    assert told(tmp_path, page.replace("290,437", "$ 290,437"), row, "73,812",
                ("73.812 M USD", "millones")) == [[]]


def test_the_heading_in_the_passage_or_the_page_named_decides_the_scale_of_the_shares(tmp_path):
    page = f"{BALANCE}Common stock: {SHARES}\n73,812"
    whole = " ".join(f"{BALANCE}Common stock: {SHARES}".split()).removeprefix("CONSOLIDATED BALANCE SHEETS ")
    in_full, thousands, _ = told(tmp_path, page, whole, "15,943,425", *BOTH)
    assert "passage_source_unit" in in_full and thousands == []
    tries = [(figure, f"{scale}, p. 2") for figure, scale in BOTH]
    in_full, thousands, _ = told(tmp_path, page, SHARES, "15,943,425", *tries, rest=f"{BALANCE}{EN}")
    assert "passage_source_unit" in in_full and thousands == []


@pytest.mark.parametrize("which", ["treasury shares", "own shares", "ordinary shares", "new ordinary shares",
                                   "shares"])
def test_shares_in_the_prose_under_the_heading_of_a_table_prove_neither(tmp_path, which):
    page = f"(thousands of shares)\nAdditions\n29,471\nThe disposals of 417,456 {which} relate"
    row = f"The disposals of 417,456 {which}"
    for tried in told(tmp_path, page, row, "417,456", ("417.456 acciones", "unidades"),
                      ("417.456 miles de acciones", "miles")):
        assert tried == ["passage_source_unit"]
    assert codes(tmp_path, page, "417.456 miles de EUR", "417,456", "miles", row) == ["passage_source_unit"]
    # with no heading of them, they are what the prose says
    good, bad = told(tmp_path, f"In 2025 the disposals of 417,456 {which} relate", row.lower(), "417,456",
                     ("417.456 acciones", "unidades"), ("417.456 miles de acciones", "miles"))
    assert good == [] and "passage_source_unit" in bad


@pytest.mark.parametrize("prose,printed,figure", [
    ("Issue price: EUR 9.80 per share, of which", "9.80", "9,80 {}EUR"),
    ("The company paid dividends of $14.9 billion, or $0.94 per share, in the year", "0.94", "0,94 {}USD"),
    ("It declared, in May, $0.24 per share", "0.24", "0,24 {}USD"),
    ("The interim one, EUR 0.75 per share", "0.75", "0,75 {}EUR"),
    ("It earned a record $6.13 per diluted share", "6.13", "6,13 {}USD"),
    ("Grant value: $150.87 per RSU", "150.87", "150,87 {}USD"),
    ("Precio de emisión: EUR 9.80 por acción", "9.80", "9,80 {}EUR")])
def test_an_amount_followed_by_per_share_is_in_units(tmp_path, prose, printed, figure):
    page = f"(In millions, except per share amounts)\nNet income\n96,995.1 99,803.2\n{prose}"
    good, thousands, millions = told(
        tmp_path, page, prose, printed, (figure.format(""), "unidades"),
        (figure.format("miles de "), "miles"), (figure.format("M "), "millones"))
    assert good == [] and "passage_source_unit" in thousands and "passage_source_unit" in millions


RSU = ("A summary of RSU activity (in millions, except number of RSUs, which are reflected in thousands, and "
       "per-RSU amounts):\nRSUs granted\n88,768\n{0}\n150.87\nRSUs vested\n101,878\n{0}\n97.31")


@pytest.mark.parametrize("sign,currency", [("$", "USD"), ("£", "GBP"), ("A$", "AUD")])
def test_the_sign_of_a_dollar_or_a_pound_is_of_the_number_after_it(tmp_path, sign, currency):
    page, row = RSU.format(sign), f"RSUs granted 88,768 {sign} 150.87"
    count, money = told(tmp_path, page, row, "88,768", ("88.768 miles de acciones", "miles"),
                        (f"88.768 M {currency}", "millones"))
    assert count == [] and money != []
    good, bad = told(tmp_path, page, row, "150.87", (f"150,87 {currency}", "unidades"),
                     (f"150,87 M {currency}", "millones"))
    assert bad != [] and "passage_currency" not in good


@pytest.mark.parametrize("row,printed,figure", [
    ("Acciones propias al cierre del ejercicio 2025 379,093 2 9.64", "9.64", "9,64"),
    ("Share price at 31 December 45.10", "45.10", "45,10"),
    ("Exercise price of the options 12.30", "12.30", "12,30")])
def test_a_number_with_decimals_among_whole_thousands_is_not_in_their_scale(tmp_path, row, printed, figure):
    page = f"(in thousands of euros)\nRents\n4,321\n5,678\n{row}\n3,656"
    for unit, scale in (("", "unidades"), ("miles de ", "miles")):
        got = found(tmp_path, page, f"{figure} {unit}EUR", printed, scale, row)
        assert [f.code for f in got] == ["passage_source_unit"]
        assert "declare the scale" not in got[0].message
    # nor with the headings of all the columns in the passage
    page = f"Average price (euros) Total cost (thousands of euros)\n{row}\n3,656 4,321"
    whole = page.split("\n3,656")[0].replace("\n", " ")
    for unit, scale in (("", "unidades"), ("miles de ", "miles")):
        assert codes(tmp_path, page, f"{figure} {unit}EUR", printed, scale, whole) == ["passage_source_unit"]
    page = f"(in thousands of euros)\nRents\n4,321\n5,678\n{row}\n3,656"
    # the amount of the same row is in thousands, and so is one with decimals where all have them
    assert codes(tmp_path, page, "3.656 miles de EUR", "3,656", "miles", f"{row} 3,656") == []
    page = "(in thousands of euros)\nRents\n4,321.10\n5,678.20\nOther income\n45.10"
    assert codes(tmp_path, page, "45,10 miles de EUR", "45.10", "miles", "Other income 45.10") == []


def test_a_page_named_against_the_one_heading_of_the_place_proves_neither(tmp_path):
    own = f"(in thousands of euros) {ROW} 35,947"
    for figure, scale in (("38.632 M EUR", "millones, p. 2"), ("38.632 EUR", "unidades, p. 2")):
        got = found(tmp_path, own, figure, "38,632", scale, ROW, rest=MILLIONS)
        assert [f.code for f in got] == ["passage_source_unit"]
        assert "a heading of p. 1 says «miles»" in got[0].message
        assert "one of p. 2 says «millones»" in got[0].message
        assert "quote from the heading of its own table to the row" in got[0].message
        assert "declare" not in got[0].message
    assert codes(tmp_path, own, "38.632 miles de EUR", "38,632", "miles, p. 2", ROW, rest=MILLIONS) != []
    # the passage that holds the heading is the way out
    assert codes(tmp_path, own, "38.632 miles de EUR", "38,632", "miles",
                 f"(in thousands of euros) {ROW}") == []
    dollars = "(in thousands of dollars) Rents"
    for figure in ("38.632 miles de USD", "38.632 miles de EUR"):
        got = found(tmp_path, own, figure, "38,632", "miles, p. 2", ROW, rest=dollars)
        assert [f.code for f in got] == ["passage_currency"]
        assert "a heading of p. 1 says EUR" in got[0].message and "one of p. 2 says USD" in got[0].message
    # the two agree
    assert codes(tmp_path, own, "38.632 miles de EUR", "38,632", "miles, p. 2", ROW,
                 rest="(in thousands of euros) Rents") == []


def test_an_amount_per_right_is_in_units(tmp_path):
    row = "Fair value per right 18.42"
    page = f"(in thousands of euros)\nRents\n4,321\n5,678\n{row}"
    good, bad = told(tmp_path, page, row, "18.42", ("18,42 EUR", "unidades"), ("18,42 miles de EUR", "miles"))
    assert good == [] and bad == ["passage_source_unit"]


# ---- a short row, a dash of the label ------------------------------------------------------------------

@pytest.mark.parametrize("passage,printed,figure,scale", [
    ("Madrid 247,639 46% 6,153,629 51%", "247,639", "247.639 miles de EUR", "miles"),
    ("Madrid 247,639 46% 6,153,629 51%", "46", "46 %", "%"),
    ("Catalonia 98,238 18%", "98,238", "98,2 M EUR", "miles"),
    ("Goodwill 196", "196", "196 mil EUR", "miles"),
    ("EBITDA 1,234", "1,234", "1.234 mil EUR", "miles")])
def test_a_row_of_one_word_names_itself(tmp_path, passage, printed, figure, scale):
    page = f"(in thousands of euros)\nCatalonia and others\n12,345\n{passage}"
    assert codes(tmp_path, page, figure, printed, scale, passage) == []


@pytest.mark.parametrize("passage", ["1,234 5,678", "EUR 1,234", "1,234 million euros", "€m 1,234",
                                     "in thousands of euros 1,234", "1,234 sqm", "46% 1,234", "II 1,234"])
def test_a_unit_does_not_name_a_row(tmp_path, passage):
    assert codes(tmp_path, f"Rents {passage} there", "1.234 mil EUR", "1,234", "miles",
                 passage) == ["passage_too_short"]


@pytest.mark.parametrize("rest", [EN, "Costs (12,345) and (98,765) of 12,345,678"])
def test_a_dash_glued_to_the_label_is_no_minus(tmp_path, rest):
    page = ("(in thousands of euros)\nChanges in working capital-\n113,519\n31,825\nInventories\n(1,625)\n"
            "(3,029)")
    good, bad = told(tmp_path, page, "Changes in working capital- 113,519 31,825 Inventories (1,625) (3,029)",
                     "113,519", ("113.519 miles de EUR", "miles"), ("-113.519 miles de EUR", "miles"),
                     rest=rest)
    assert good == [] and bad == ["passage_sign"]
    # one glued to both sides still cannot be told
    page = page.replace("capital-\n", "capital-")
    for sign in ("", "-"):
        assert codes(tmp_path, page, f"{sign}113.519 miles de EUR", "113,519", "miles",
                     "working capital-113,519") == ["passage_sign"]


# ---- one fault, one message ----------------------------------------------------------------------------

def test_a_refused_marker_is_the_only_message_of_its_figure(tmp_path):
    page = f"{MILLIONS} there"
    note = check_note(f"Son 38.632 M USD [dato: {DOC}, p. 1; «{ROW}»; 38,632; millones].",
                      world(tmp_path, page, EN))
    assert [f.code for f in note.findings] == ["passage_currency"]
    assert note.counts["passages"] == 1 and note.counts["passages_verified"] == 0


def test_the_other_figures_of_a_refused_marker_are_still_reported(tmp_path):
    page = f"{MILLIONS} there"
    refused = f"[dato: {DOC}, p. 1; «{ROW}»; 38,632; millones]"
    for text, rest in ((f"Son 290 y 38.632 M USD {refused}.", ["290"]),
                       (f"Son 38.632 M USD {refused}, y 38.632 M USD.", ["38.632"]),
                       (f"Son 38.632 de otra cosa {refused}.", ["38.632"]),  # no figure right before it
                       (f"Son 290 [dato: {DOC}, p. 1; «{ROW} 111»].", ["290"])):  # it is of the sentence
        got = check_note(text, world(tmp_path, page, EN)).findings
        assert len([f for f in got if f.code != "uncited_number"]) == 1
        assert [f.token for f in got if f.code == "uncited_number"] == rest
