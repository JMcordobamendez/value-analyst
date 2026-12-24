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
    assert codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 9", ROW) == ["citation_page_missing",
                                                                                     "uncited_number"]
    # a page that says nothing, and a heading of the cited place that says another thing
    assert "passage_currency" in codes(tmp_path, page, "38.632 M EUR", "38,632", "millones, p. 2", ROW)
    own = f"(in thousands of euros) {ROW} 35,947"
    assert "passage_source_unit" in codes(tmp_path, own, "38.632 M EUR", "38,632", "millones, p. 2", ROW,
                                          rest=MILLIONS)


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
    ("2023 Sales 3 91 354 92 998 Other", "93,0 mil M CHF", "92 998"), ("Other revenue 366", "366 M CHF",
    "366"),
    ("Cost of goods sold (48 670)", "-48.670 M CHF", "48 670"),
    ("Cost of goods sold (48 670)", "-48.670 M CHF", "(48 670)")])
def test_a_document_may_part_its_thousands_with_a_space(tmp_path, passage, figure, printed):
    page = ("In millions of CHF\nNotes\n2024\n2023\nSales\n3\n91 354\n92 998\nOther revenue\n366\n353\n"
            "Cost of goods sold\n(48 670)\n(50 328)")
    assert codes(tmp_path, page, figure, printed, "millones", passage, rest=FR) == []


@pytest.mark.parametrize("passage,figure,printed", [
    ("of euros) Revenue 3 289,972", "290,0 M EUR", "289,972"), ("Finance income 5 480 400", "480 mil EUR",
    "480"),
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
    "SEK \u207b1,234",
    "SEK \uf02d1,234"])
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
    message = found(tmp_path, "Goodwill (17) 196 of the group", "196 M EUR", "196", "millones",
                    "Goodwill (17) 196")[0].message
    assert "the words before or after" in message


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
