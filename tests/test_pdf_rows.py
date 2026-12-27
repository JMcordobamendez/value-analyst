"""Check 0 on rows that carry a note reference, and on a balance sheet printed in two halves side by side."""

import json

import pytest
from pdf_support import Page, _draw_text, _Item, acme_candidates, make_pdf
from reportlab.lib.pagesizes import A4
from reportlab.pdfgen import canvas

from valor.pdf import checks
from valor.pdf.candidates import load


def loaded(tmp_path, pdf):
    path = tmp_path / "cand.json"
    path.write_text(json.dumps(acme_candidates(pdf, 2024)), encoding="utf-8")
    got = load(path)
    return got.report, got.candidates[0]


def looked_up(pdf, header, base, label, printed, *, column="current", statement="income", page=1):
    import dataclasses

    year = 2024 if column == "current" else 2023
    candidate = dataclasses.replace(base, label=label, printed=printed, column=column, year=year,
                                    statement=statement, page=page)
    return checks.text_lookup(pdf, header, candidate), candidate


# ---------------------------------------------------------------------------- note references


def one_row(tmp_path, row_text):
    """A statement whose only row is ``row_text`` and two figures."""
    pdf = make_pdf(tmp_path / "r.pdf", [Page("Consolidated income statement", ((row_text, 348273, 283287),))])
    return pdf, *loaded(tmp_path, pdf)


@pytest.mark.parametrize("note", [
    "18-a", "18-h", "18.a", "18 a)", "Note 18-a", "Nota 18-a", "Notes 12 and 14", "12 and 14", "12 y 14",
    "12 et 14", "12 und 14", "12, 14", "18-a and 18-h", "18-a, 18-h"])
def test_a_note_reference_is_not_part_of_the_label(tmp_path, note):
    pdf, header, base = one_row(tmp_path, f"Revenue {note}")
    verdict, _ = looked_up(pdf, header, base, "Revenue", "348,273")
    assert verdict.ok, verdict
    verdict, _ = looked_up(pdf, header, base, "Revenue", "283,287", column="comparative")
    assert verdict.ok, verdict


@pytest.mark.parametrize("row_text", [
    "Revenue 12 m", "Revenue 18-month", "Revenue of 2018-a", "Revenue and 14", "Revenue 12 and other",
    "Revenue a)", "Revenue 12 a"])
def test_words_that_are_no_note_reference_stay_in_the_label(tmp_path, row_text):
    pdf, header, base = one_row(tmp_path, row_text)
    verdict, _ = looked_up(pdf, header, base, "Revenue", "348,273")
    assert verdict.why == "text_lookup:label_not_on_page", verdict


def test_the_last_note_number_leaves_two_columns_of_figures_after_it(tmp_path):
    rows = (("Revenue 12 and", 14, 500),)  # «14» is a figure of the first column, not a second note
    pdf = make_pdf(tmp_path / "r.pdf", [Page("Consolidated income statement", rows)])
    header, base = loaded(tmp_path, pdf)
    verdict, _ = looked_up(pdf, header, base, "Revenue", "500", column="comparative")
    assert verdict.why == "text_lookup:label_not_on_page", verdict


def test_two_small_figures_are_figures_and_not_a_note(tmp_path):
    pdf = make_pdf(tmp_path / "r.pdf", [Page("Consolidated income statement", (("Provisions", 12, 14),))])
    header, base = loaded(tmp_path, pdf)
    verdict, _ = looked_up(pdf, header, base, "Provisions", "12")
    assert verdict.ok, verdict
    verdict, _ = looked_up(pdf, header, base, "Provisions 12 and", "14")
    assert not verdict.ok


def test_a_row_found_as_it_is_printed_is_not_joined_with_a_row_of_a_note_form(tmp_path):
    rows = (("Revenue", 100, 90), ("Revenue 18-a", 200, 190))
    pdf = make_pdf(tmp_path / "r.pdf", [Page("Consolidated income statement", rows)])
    header, base = loaded(tmp_path, pdf)
    verdict, _ = looked_up(pdf, header, base, "Revenue", "100")
    assert verdict.ok, verdict


# ---------------------------------------------------------------------------- two halves side by side

LEFT_LABEL, LEFT_FIGURES = 30.0, (225.0, 285.0)
RIGHT_LABEL, RIGHT_FIGURES = 300.0, (505.0, 565.0)
ASSETS = (("Goodwill", "11", "1,000", "900"), ("Cash and cash equivalents", "13", "68,293", "104,601"),
          ("Deferred taxes", None, "50", "40"), ("TOTAL ASSETS", None, "69,343", "105,541"))
CLAIMS = (("Bonds issued", "15-a", "20,000", "30,000"), ("Deferred taxes", None, "70", "60"),
          ("Share capital", None, "49,273", "75,481"),
          ("TOTAL LIABILITIES AND EQUITY", None, "69,343", "105,541"))


def halves(tmp_path, left=ASSETS, right=CLAIMS, *, title="Consolidated balance sheet (EUR thousand)",
           years=(("2024", "2023"), ("2024", "2023")), unit=None, extra=()):
    items = [_Item(LEFT_LABEL, 800, title, 9, "l", True),
             _Item(LEFT_LABEL, 770, "ASSETS", 8, "l"), _Item(RIGHT_LABEL, 770, "LIABILITIES", 8, "l")]
    if unit:
        items.append(_Item(120, 770, unit, 8, "l"))
    for edges, pair in zip((LEFT_FIGURES, RIGHT_FIGURES), years, strict=True):
        items += [_Item(x, 770, year, 8, "r", True) for x, year in zip(edges, pair, strict=True)]
    for x_label, edges, rows in ((LEFT_LABEL, LEFT_FIGURES, left), (RIGHT_LABEL, RIGHT_FIGURES, right)):
        y = 750.0
        for label, note, *figures in rows:
            items.append(_Item(x_label, y, label, 7, "l"))
            if note:
                items.append(_Item(edges[0] - 45, y, note, 7, "r"))
            items += [_Item(x, y, figure, 7, "r") for x, figure in zip(edges, figures, strict=True)]
            y -= 14
    items += [_Item(x, y, words, 7, "l") for x, y, words in extra]
    path = tmp_path / "halves.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    _draw_text(c, items, invisible=False)
    c.save()
    return path, *loaded(tmp_path, path)


def on_balance(built, label, printed, **given):
    pdf, header, base = built
    return looked_up(pdf, header, base, label, printed, statement="balance", **given)[0]


@pytest.mark.parametrize(("label", "current", "comparative"), [
    ("Goodwill", "1,000", "900"), ("Cash and cash equivalents", "68,293", "104,601"),
    ("TOTAL ASSETS", "69,343", "105,541"), ("Bonds issued", "20,000", "30,000"),
    ("Share capital", "49,273", "75,481"), ("TOTAL LIABILITIES AND EQUITY", "69,343", "105,541")])
def test_each_half_of_a_balance_is_read_in_its_own_columns(tmp_path, label, current, comparative):
    built = halves(tmp_path)
    for column, figure in (("current", current), ("comparative", comparative)):
        verdict = on_balance(built, label, figure, column=column)
        assert verdict.ok, verdict
        assert "Bonds" not in verdict.detail["row"] or "Goodwill" not in verdict.detail["row"]


@pytest.mark.parametrize(("label", "printed", "why"), [
    ("Goodwill", "20,000", "value_not_in_row"),  # the figure of the right half on the same line
    ("Goodwill", "900", "value_in_other_column"),
    ("Bonds issued", "1,000", "value_not_in_row"),
    ("Deferred taxes", "50", "label_ambiguous"),  # one row in each half: which is the reader's?
    ("Deferred taxes", "70", "label_ambiguous")])
def test_a_figure_of_one_half_is_never_read_as_of_the_other(tmp_path, label, printed, why):
    verdict = on_balance(halves(tmp_path), label, printed)
    assert verdict.why == f"text_lookup:{why}", verdict


def test_two_tables_that_do_not_balance_are_not_split(tmp_path):
    other = (("Revenue", None, "500", "400"), ("Profit", None, "60", "50"))
    built = halves(tmp_path, right=other)
    assert not on_balance(built, "Goodwill", "1,000").ok
    assert not on_balance(built, "Revenue", "500").ok


def test_an_equal_row_that_is_not_the_last_of_both_halves_splits_nothing(tmp_path):
    left = (("Revenue", None, "500", "400"), ("Profit", None, "60", "50"))
    right = (("Profit", None, "60", "50"), ("Total comprehensive income", None, "65", "55"))
    built = halves(tmp_path, left=left, right=right)
    assert not on_balance(built, "Revenue", "500").ok


def test_only_a_balance_is_split(tmp_path):
    pdf, header, base = halves(tmp_path)
    verdict, _ = looked_up(pdf, header, base, "Goodwill", "1,000", statement="income")
    assert not verdict.ok, verdict


@pytest.mark.parametrize("years", [(("2024", "2023"), ("2023", "2024")),
                                   (("2024", "2023"), ("2022", "2021"))])
def test_halves_whose_years_differ_are_not_split(tmp_path, years):
    assert not on_balance(halves(tmp_path, years=years), "Goodwill", "1,000").ok


def test_a_footnote_across_both_halves_is_left_out(tmp_path):
    foot = "The accompanying notes 1 to 25 are an integral part of the consolidated balance sheet at 31"
    built = halves(tmp_path, extra=((285, 600, foot),))  # its first word lies across the two halves
    assert on_balance(built, "Goodwill", "1,000").ok
    assert on_balance(built, "Share capital", "49,273").ok


def test_a_row_of_columns_across_both_halves_splits_nothing(tmp_path):
    # a word lies across the two halves, and the row has a figure in a column: it is no prose
    built = halves(tmp_path, extra=((270, 600, "accompanying"), (540, 600, "5,000")))
    assert not on_balance(built, "Goodwill", "1,000").ok


def test_prose_does_not_say_where_the_right_half_starts(tmp_path):
    built = halves(tmp_path, extra=((285.2, 600, "accompanying notes"),))  # just past the left figures
    assert on_balance(built, "Goodwill", "1,000").ok


@pytest.mark.parametrize("title", ["Consolidated balance sheet (EUR thousand)", "Consolidated balance sheet"])
def test_a_half_keeps_the_unit_the_page_prints(tmp_path, title):
    """The unit over the page, or in the heading of the other half: a half is not read as if none were."""
    unit = None if "EUR" in title else "(EUR thousand)"
    pdf, header, base = halves(tmp_path, title=title, unit=unit)
    for label, figure in (("Goodwill", "1,000"), ("Bonds issued", "20,000")):
        _, candidate = looked_up(pdf, header, base, label, figure, statement="balance")
        currencies, scales = checks.printed_units(pdf, header, candidate)
        assert (currencies, scales) == ({"eur"}, {"thousand"})


def test_the_figures_of_a_spanish_report_in_halves(tmp_path):
    left = (("Inmovilizado", "5-a", "1.000", "900"), ("TOTAL ACTIVO", None, "1.000", "900"))
    right = (("Capital", "12 y 14", "1.000", "900"), ("TOTAL PATRIMONIO NETO Y PASIVO", None, "1.000", "900"))
    pdf = halves(tmp_path, left=left, right=right)[0]
    doc = acme_candidates(pdf, 2024)
    doc["report"].update(decimal=",", thousands=".", negative="minus", language="es")
    path = tmp_path / "es.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    got = load(path)
    for label in ("Inmovilizado", "Capital"):
        verdict, _ = looked_up(pdf, got.report, got.candidates[0], label, "1.000", statement="balance")
        assert verdict.ok, verdict


def test_a_page_number_under_a_column_is_not_the_last_row_of_a_half(tmp_path):
    built = halves(tmp_path, extra=((555, 60, "47"),))
    assert on_balance(built, "Goodwill", "1,000").ok


# ---------------------------------------------------------------------------- empty on one side


def empty_on_one_side(tmp_path, layout):
    """A balance with «Derivatives» twice, each row empty in the column the other fills."""
    assets, claims = ("-", "7"), ("300", "-")
    if layout == "halves":
        left = (("Derivatives", None, *assets), ("TOTAL ASSETS", None, "950", "947"))
        right = (("Derivatives", None, *claims), ("TOTAL LIABILITIES AND EQUITY", None, "950", "947"))
        return halves(tmp_path, left=left, right=right)
    rows = (("Derivatives", *assets), ("Total assets", 950, 947), ("Derivatives", *claims))
    pdf = make_pdf(tmp_path / "v.pdf", [Page("Consolidated balance sheet", rows)])
    return pdf, *loaded(tmp_path, pdf)


@pytest.mark.parametrize("layout", ["halves", "vertical"])
@pytest.mark.parametrize(("printed", "column"), [("300", "current"), ("7", "comparative")])
def test_a_label_of_two_rows_empty_on_one_side_gives_no_figure(tmp_path, layout, printed, column):
    verdict = on_balance(empty_on_one_side(tmp_path, layout), "Derivatives", printed, column=column)
    assert verdict.why == "text_lookup:label_ambiguous", verdict


@pytest.mark.parametrize("cells", [(None, "7"), ("-", "-")])
def test_an_empty_cell_with_no_dash_or_two_dashes_counts_as_empty(tmp_path, cells):
    rows = (("Derivatives", *cells), ("Total assets", 950, 947), ("Derivatives", 300, 200))
    pdf = make_pdf(tmp_path / "v.pdf", [Page("Consolidated balance sheet", rows)])
    built = pdf, *loaded(tmp_path, pdf)
    assert on_balance(built, "Derivatives", "300").why == "text_lookup:label_ambiguous"


def test_a_heading_that_bears_the_label_and_no_amount_is_no_empty_row(tmp_path):
    rows = (("Derivatives", None, None), ("Forwards", 100, 90), ("Derivatives", 300, 200))
    pdf = make_pdf(tmp_path / "v.pdf", [Page("Consolidated balance sheet", rows)])
    built = pdf, *loaded(tmp_path, pdf)
    assert on_balance(built, "Derivatives", "300").ok


def test_one_row_with_a_dash_still_gives_its_figure(tmp_path):
    rows = (("Derivatives", "-", 7), ("Total assets", 950, 947))
    pdf = make_pdf(tmp_path / "v.pdf", [Page("Consolidated balance sheet", rows)])
    built = pdf, *loaded(tmp_path, pdf)
    assert on_balance(built, "Derivatives", "7", column="comparative").ok


def test_the_rule_of_the_empty_cell_is_of_the_balance(tmp_path):
    rows = (("Derivatives", "-", 7), ("Derivatives", 300, "-"))
    pdf = make_pdf(tmp_path / "v.pdf", [Page("Consolidated income statement", rows)])
    header, base = loaded(tmp_path, pdf)
    assert looked_up(pdf, header, base, "Derivatives", "300")[0].ok


# ---------------------------------------------------------------------------- terms that look like notes


@pytest.mark.parametrize("row_text", [
    "Revenue 12-m", "Revenue 12.m", "Revenue 12 m)", "Revenue 5-y", "Revenue 10-k"])
def test_a_term_is_not_a_note(tmp_path, row_text):
    pdf, header, base = one_row(tmp_path, row_text)
    verdict, _ = looked_up(pdf, header, base, "Revenue", "348,273")
    assert verdict.why == "text_lookup:label_not_on_page", verdict


@pytest.mark.parametrize(("row_text", "label"), [
    ("Losses over months 12-a", "Losses over months"), ("Losses of year 3-b", "Losses of year"),
    ("Pérdidas en meses 12-a", "Pérdidas en meses"), ("Saldo de años 3-b", "Saldo de años")])
def test_a_number_after_a_word_of_months_or_years_is_no_note(tmp_path, row_text, label):
    pdf, header, base = one_row(tmp_path, row_text)
    verdict, _ = looked_up(pdf, header, base, label, "348,273")
    assert verdict.why == "text_lookup:label_not_on_page", verdict


@pytest.mark.parametrize(("row_text", "label"), [
    ("Due within one year 18-a", "Due within one year"),
    ("Due after more than 1 year 15-b", "Due after more than 1 year"),
    ("Deposits over 12 months 12 and 14", "Deposits over 12 months"),
    ("Deudas a más de un año 18-a", "Deudas a más de un año")])
def test_a_note_after_a_period_already_counted_is_a_note(tmp_path, row_text, label):
    pdf, header, base = one_row(tmp_path, row_text)
    verdict, _ = looked_up(pdf, header, base, label, "348,273")
    assert verdict.ok, verdict


# ---------------------------------------------------------------------------- the table of the review
# Each case: the rows of a statement (label, this year, the year before), the label asked, and what check 0
# says: "read" (the figures of the first row) or the reason of the refusal.
OTHER = ("Other assets", 7, 6)
AMBIGUOUS, ABSENT = "label_ambiguous", "label_not_on_page"


def case(label, *rows, asked="Loans", says="read"):
    return pytest.param(rows or ((label, 100, 90),), asked, says, id=label)


def one(row_label, asked, says="read"):
    return pytest.param(((row_label, 100, 90),), asked, says, id=row_label)


CASES = [
    # a term beside the label asked makes it ambiguous, never ignored
    case("30-d beside 12-m", ("Loans 30-d", 100, 90), ("Loans 12-m", 200, 190), says=AMBIGUOUS),
    case("the label beside 12-m", ("Loans", 100, 90), ("Loans 12-m", 200, 190), says=AMBIGUOUS),
    case("the label beside 30-d", ("Loans", 100, 90), ("Loans 30-d", 200, 190), says=AMBIGUOUS),
    case("18-a beside 12-m", ("Loans 18-a", 100, 90), ("Loans 12-m", 200, 190), says=AMBIGUOUS),
    case("the label beside over days", ("Loans", 100, 90), ("Loans over days 30-a", 200, 190),
         says=AMBIGUOUS),
    case("the label beside a counted term", ("Loans", 100, 90), ("Loans due within one year", 200, 190),
         says=AMBIGUOUS),
    case("the label beside over 90 days", ("Loans", 100, 90), ("Loans over 90 days", 200, 190),
         says=AMBIGUOUS),
    case("a heading with a term and no figure", ("Loans", 100, 90), ("Loans 30-d", None, None)),
    case("the label beside a longer name", ("Loans", 100, 90), ("Loans to associates", 200, 190)),
    case("the label beside for the year", ("Profit", 100, 90), ("Profit for the year", 200, 190),
         asked="Profit"),
    # a hyphen with d, w, m, q, y or k: a note only with «Note», or beside a note of another letter
    *(one(f"Loans 30-{letter}", "Loans", ABSENT) for letter in "dwmqyk"),
    one("Loans over days 30-a", "Loans", ABSENT),
    case("18-d beside 18-a", ("Loans 18-d", 100, 90), ("Goodwill 18-a", 7, 6)),
    case("18-m beside 18-l", ("Loans 18-l and 18-m", 100, 90), OTHER),
    case("18-d beside a term only", ("Loans 18-d", 100, 90), ("Debt over days 30-a", 7, 6), says=ABSENT),
    one("Loans 12-m and 14-a", "Loans"),
    one("Loans Nota 18-m", "Loans"), one("Loans Note 30-d", "Loans"), one("Loans Note 5 y)", "Loans"),
    one("Loans Nota 18-d and 18-k", "Loans"),
    # a period already said: what follows is a note
    one("Profit for the year 12 and 14", "Profit for the year"),
    one("Profit for the year 18-a", "Profit for the year"),
    one("Depreciation for the year 8-a", "Depreciation for the year"),
    one("Resultado del año 12 y 14", "Resultado del año"),
    one("Résultat de l'année 12 et 14", "Résultat de l'année"),
    one("Debt after five years 18-a", "Debt after five years"),
    one("Deudas a más de cinco años 18-a", "Deudas a más de cinco años"),
    one("Deposits within twelve months 12 and 14", "Deposits within twelve months"),
    one("Due within one year 18-a", "Due within one year"),
    one("Losses over months 12-a", "Losses over months", ABSENT),
]


@pytest.mark.parametrize(("rows", "asked", "says"), CASES)
def test_the_table_of_note_references_and_terms(tmp_path, rows, asked, says):
    pdf = make_pdf(tmp_path / "t.pdf", [Page("Consolidated balance sheet", rows)])
    header, base = loaded(tmp_path, pdf)
    figure = str(next(current for _, current, _ in rows if current is not None))
    verdict, _ = looked_up(pdf, header, base, asked, figure, statement="balance")
    assert verdict.why == (None if says == "read" else f"text_lookup:{says}"), verdict


def test_a_term_in_the_other_half_makes_the_label_ambiguous(tmp_path):
    left = (("Loans", None, "100", "90"), ("TOTAL ASSETS", None, "950", "947"))
    right = (("Loans 30-d", None, "200", "190"), ("TOTAL LIABILITIES AND EQUITY", None, "950", "947"))
    verdict = on_balance(halves(tmp_path, left=left, right=right), "Loans", "100")
    assert verdict.why == "text_lookup:label_ambiguous", verdict
