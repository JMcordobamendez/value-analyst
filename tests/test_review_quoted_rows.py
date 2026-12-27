"""The reviews of the quoted rows and printed definitions, one table of cases with its verdict each.

A case marked ``limit`` is one the checks still get wrong: it keeps its right verdict, so that the limit is in
sight (``references/writing.md`` tells it) and the case fails the day it is closed."""

from __future__ import annotations

import hashlib

import pytest
from pdf_support import Page, make_pdf, unicode_font
from reportlab.pdfgen import canvas
from test_printed import APM_NET, NOTE, TOTALS_PAGE, add, store  # noqa: F401  (``store`` is a fixture)

from valor.citations import Source, verify
from valor.printed import PrintedMeasureError
from valor.snapshots import _pdf_text

ACCEPTED, REFUSED = "accepted", "refused"
COLUMNS = (50, 330, 420, 500)


def limit(*values, id):
    return pytest.param(*values, id=id, marks=pytest.mark.xfail(strict=True, reason="a limit of the check"))


def case(*values, id):
    return pytest.param(*values, id=id)


def cells(*rows):
    """Each column of a row is a string of its own: the text of the PDF then has a cell a line."""
    return list(rows)


def one_line(*rows):
    return [(" ".join(cell for cell in row if cell),) for row in rows]


def draw(path, rows):
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    y = 780
    for row in rows:
        drawn.setFont(font, 9)
        for x, word in zip(COLUMNS, (row,) if isinstance(row, str) else row, strict=False):
            if word:
                drawn.drawString(x, y, word)
        y -= 14
    drawn.showPage()
    drawn.setFont(font, 9)
    drawn.drawString(50, 780, "end")  # a text of one page has no page to cite
    drawn.showPage()
    drawn.save()


HEADED = [("Concept", "Note", "2025", "2024"), ("Rental income", None, "396", "377")]
PROPERTY = "Investment property"
rows_table = []
BRUTAS_ROW = ("Rentas brutas", "396", "377")
HEAD_ROW = ("Concepto", "2025", "2024")

# ---- 1. the number of a note is no figure --------------------------------------------------------------

FORMS = ["4.1", "(4.1)", "4.1.2", "(Note 4.1)", "4.1*", "Note 4.1", "4.1 and 4.2", "4.1, 4.2", "4-4.1",
         "4.1 (*)"]
for number, note in enumerate(FORMS):
    for size, figures in (("thousands", ("11,415", "11,028")), ("small", ("950", "890"))):
        rows_table.append(case([*HEADED, (PROPERTY, note, *figures)], f"{PROPERTY} {note}", REFUSED,
                               id=f"note{number}-{size}"))
    rows_table.append(case([*HEADED, (f"{PROPERTY} {note} 950 890",)], f"{PROPERTY} {note}", REFUSED,
                           id=f"note{number}-oneline"))

AMOUNTS = {"decimals": ("950.3", "890.1"), "comma-decimals": ("950,3", "890,1"), "two-digits": ("45", "38"),
           "a-bracket": ("950", "(90)"), "a-dash": ("950", "–"), "one-column": ("950", None),
           "percentages": ("5.2%", "4.8%"), "per-share": ("0.45", "0.41"), "millions": ("1.2", "1.1")}
for name, figures in AMOUNTS.items():
    for form in ("4.1", "(Note 4.1)"):
        rows_table.append(case([*HEADED, (PROPERTY, form, *figures)], f"{PROPERTY} {form}", REFUSED,
                               id=f"note-{name}-{'bare' if form == '4.1' else 'named'}"))
rows_table += [
    case([*HEADED, (PROPERTY, "4.1", "11\u202f415", "11\u202f028")], f"{PROPERTY} 4.1", REFUSED,
         id="note-narrow-space-thousands"),
    case([*HEADED, (PROPERTY, "4.1", "1 950", "1 890")], f"{PROPERTY} 4.1", REFUSED,
         id="note-spaced-thousands"),
    case([("Item", "Note", "2025", "2024"), ("Trade receivables", "12.1", "45", "38")],
         "Trade receivables 12.1", REFUSED, id="note-two-digit-section"),
    limit([*HEADED, ("Earnings per share", None, "4.10", "3.90")], "Earnings per share 4.10", ACCEPTED,
          id="per-share-on-a-page-with-notes"),
    case([("Concept", "2025", "2024"), ("Earnings per share", "4.10", "3.90")], "Earnings per share 4.10",
         ACCEPTED, id="per-share"),
    case([*HEADED, (PROPERTY, "101", "950.3", "890.1")], f"{PROPERTY} 101", REFUSED, id="note-whole-101"),
]

# ---- 2. good rows --------------------------------------------------------------------------------------

YEARS = ("", "2025", "2024")
RENT = ("Rental income", "396", "377")
INCOME, QUOTE = ("Rental income", None, "396", "377"), "Rental income 396"
rows_table += [
    case([("Item", "2025"), ("Other income", "45"), ("Rental income", "396")], QUOTE, ACCEPTED,
         id="under-a-small-figure"),
    limit(["2025", "Other income 45", "Rental income 396"], QUOTE, ACCEPTED, id="under-a-small-figure-line"),
    limit([HEADED[0], ("Of which:",), INCOME], QUOTE, ACCEPTED, id="first-under-a-subheading"),
    limit([*HEADED[:1], INCOME, ("(Losses) on disposals", None, "(45)", "38")], QUOTE, ACCEPTED,
         id="noted-over-a-bracket-label-small"),
    limit([*HEADED[:1], INCOME, ("(Losses) on disposals", None, "(450)", "380")], QUOTE, ACCEPTED,
         id="noted-over-a-bracket-label-large"),
    limit([*HEADED[:1], INCOME, ("(Losses) on disposals", None, "–", "–")], QUOTE, ACCEPTED,
         id="noted-over-a-bracket-label-dashes"),
    case([HEAD_ROW, BRUTAS_ROW, ("(Losses) on disposals", "(45)", "38")], "Rentas brutas 396", ACCEPTED,
         id="over-a-bracket-label-small"),
    case([HEAD_ROW, BRUTAS_ROW, ("(Losses) on disposals", "(450)", "380")], "Rentas brutas 396", ACCEPTED,
         id="over-a-bracket-label-large"),
    case([HEAD_ROW, BRUTAS_ROW, ("(Losses) on disposals", "–", "–")], "Rentas brutas 396", ACCEPTED,
         id="over-a-bracket-label-dashes"),
    limit([*HEADED[:1], INCOME, ("of which: Spain", None, "200", "190")], QUOTE, ACCEPTED,
          id="over-a-small-letter-row"),
    limit([YEARS, ("(EUR million)",), RENT], QUOTE, ACCEPTED, id="first-under-a-unit"),
    limit([("", "2025", "2024"), ("En millones de euros",), ("Rentas brutas", "396", "377")],
          "Rentas brutas 396", ACCEPTED, id="first-under-a-unit-es"),
    limit([HEADED[0], ("Rental income from investment",), ("property", None, "396", "377"),
           ("Other", None, "45", "38")], "Other 45", ACCEPTED, id="two-digit-figure"),
    case([*HEADED, ("Inversiones inmobiliarias", "4.1", "11.415", "11.028")],
         "Inversiones inmobiliarias 4.1 11.415", ACCEPTED, id="note-and-figure"),
    case([HEADED[0], ("Rentas brutas", "4.1", "4 700", "4 500")], "Rentas brutas 4.1 4 700", ACCEPTED,
         id="note-and-spaced-figure"),
    case([YEARS, ("Rentas brutas", "4 700", "4 500")], "Rentas brutas 4 700", ACCEPTED, id="spaced"),
    case([YEARS, ("Rentas brutas", "4\u2009700", "4\u2009500")], "Rentas brutas 4 700", ACCEPTED,
         id="thin-spaced"),
    case(["2025 2024", "Rentas brutas 4\u00a0700 4\u00a0500"], "Rentas brutas 4 700", ACCEPTED,
         id="hard-spaced"),
    case([("Concept", "2025", "2024"), ("Rentas brutas", "396", "377"), ("Otros ingresos", "120", "110")],
         "Rentas brutas 396 377 Otros ingresos 120 110", ACCEPTED, id="two-whole-rows"),
    case([("Concept", "2024", "2025"), ("Rentas brutas", "396", "377")], "Rentas brutas 396", ACCEPTED,
         id="the-first-column"),
]

# ---- 3. the line below or above says that it is excluded -----------------------------------------------

BRUTAS = ("Rentas brutas", "396", "377")
HEAD = ("Concepto", "2025", "2024")
OTHERS = ("Otros ingresos", "120", "110")
BELOW = ["se excluye el ingreso de Francia.", "(se excluye el ingreso de Francia)",
         "- se excluye el ingreso de Francia", "– excluding the French income",
         "— excluding France", "• excluding France", "* se excluye el ingreso de Francia",
         "(*) Se excluye Francia", "¹ excluding the French income", "«se excluye Francia»",
         '"excluding France"', "excluding France"]
rows_table += [case([HEAD, BRUTAS, (line,)], "Rentas brutas 396", REFUSED, id=f"below{number}")
               for number, line in enumerate(BELOW)]
rows_table += [
    case([HEAD, ("Rentas brutas",), ("396",), ("377",), ("se excluye Francia.",)], "Rentas brutas 396",
         REFUSED, id="below-after-cells"),
    case([HEAD, BRUTAS, ("Se excluye el ingreso de Francia.",)], "Rentas brutas 396", REFUSED,
          id="below-capital"),
    case([HEAD, BRUTAS, ("1) excluding France",)], "Rentas brutas 396", REFUSED, id="below-numbered"),
]
ABOVE = ["Se excluye de la cifra siguiente:", "The following excludes France in 2025 and 2024:",
         "Excluding disposals of 950 million in 2024"]
rows_table += [case([HEAD, OTHERS, (line,), BRUTAS], "Rentas brutas 396", REFUSED, id=f"above{number}")
               for number, line in enumerate(ABOVE)]
rows_table += [
    case([HEAD, OTHERS, ("Se excluyen de la cifra siguiente los 1.200",), BRUTAS], "Rentas brutas 396",
          REFUSED, id="above-ends-in-a-figure"),
    case([HEAD, OTHERS, ("No se incluye, por un importe de 12,5%",), BRUTAS], "Rentas brutas 396", REFUSED,
          id="above-ends-in-a-percentage"),
]

# ---- an income statement, in English and Spanish, with a cell a line and a row a line -------------------

STATEMENTS = {
    "en": [("Consolidated income statement",), ("(EUR thousand)",), ("", "Note", "2025", "2024"),
           ("Gross rental income", "5", "396,512", "377,104"),
           ("Net operating expenses", "5", "(38,201)", "(35,008)"),
           ("Net rental income", "", "358,311", "342,096"), ("Other income", "", "812", "–"),
           ("Overheads", "18", "(51,330)", "(49,212)"),
           ("(Losses)/gains on asset disposals", "", "(12)", "45"),
           ("Operating profit", "", "307,781", "292,929"), ("Profit attributable to:",),
           ("Owners of the parent", "", "201,455", "(1,016,000)"),
           ("Non-controlling interests", "", "14,002", "9,115")],
    "es": [("Cuenta de resultados consolidada",), ("(Miles de euros)",), ("", "Nota", "2025", "2024"),
           ("Ingresos por rentas", "5", "396.512", "377.104"),
           ("Gastos de explotación netos", "5", "(38.201)", "(35.008)"),
           ("Rentas netas", "", "358.311", "342.096"), ("Otros ingresos", "", "812", "–"),
           ("Gastos generales", "18", "(51.330)", "(49.212)"),
           ("(Pérdidas)/ganancias por venta de activos", "", "(12)", "45"),
           ("Beneficio de explotación", "", "307.781", "292.929"), ("Resultado atribuible a:",),
           ("La sociedad dominante", "", "201.455", "(1.016.000)"),
           ("Intereses minoritarios", "", "14.002", "9.115")],
}
for language, statement in STATEMENTS.items():
    for number, row in enumerate(statement):
        if len(row) < 4 or row[2] == "2025":
            continue
        quote = " ".join(cell for cell in row[:3] if cell)
        # limits: the first row under a heading in words, and a figure of two digits in a short quotation
        under_heading = len(statement[number - 1]) == 1
        short = language == "en" and row[2] == "(12)"
        noted = row[2] == "812"  # a short whole figure before others, on a page with a column of notes
        mark = limit if under_heading or short or noted else case
        for layout, laid in (("cells", cells), ("line", one_line)):
            rows_table.append(mark(laid(*statement), quote, ACCEPTED,
                                   id=f"statement-{language}-{layout}-{number}"))


# ---- the second reviewer -------------------------------------------------------------------------------

NOTED = (("decimals", "Margin", "4.1", ("35.2", "33.0")),
         ("percentages", "Margin", "4.1", ("35.2%", "33.0%")),
         ("comma", "Ocupación", "12.1", ("94,5", "93,0")), ("levels", "Margin", "4.1.2", ("35.2", "33.0")),
         ("starred", "Revenue", "4.1*", ("9500", "8700")))
for name, label, note, figures in NOTED:
    rows_table.append(case([HEAD, (label, note, *figures)], f"{label} {note}", REFUSED,
                           id=f"note-no-column-{name}"))
rows_table += [
    case([HEAD, ("Net initial yield", "4.1", "3.9")], "Net initial yield 4.1", ACCEPTED,
         id="yield-two-years"),
    case([("Net initial yield", "4.1", "3.9")], "Net initial yield 4.1", REFUSED,
         id="yield-with-nothing-to-tell-by"),
    case([HEAD, ("Margin", "4.1.2")], "Margin 4.1.2", REFUSED, id="three-levels-alone"),
    case([HEAD, ("Revenue", "4.1*")], "Revenue 4.1*", REFUSED, id="starred-alone"),
    # figures on other lines are not the thousands of one another
    case([("Concept", "2025", "2024", "2023"), ("Net rental income", "950", "870", "810")],
         "Net rental income 950", ACCEPTED, id="three-years"),
    case([("Concepto", "2025", "2024", "2023"), ("Rentas netas", "377", "330", "310")], "Rentas netas 377",
         ACCEPTED, id="three-years-es"),
    limit(["2025 2024 2023", "Rentas netas 377 330 310"], "Rentas netas 377", ACCEPTED,
          id="three-years-line"),
    case([HEAD, ("Revenue", "5", "950")], "Revenue 5 950", REFUSED, id="two-cells-read-as-one"),
    case([HEAD, ("Trade debtors", "4", "700", "650")], "Trade debtors 4 700", REFUSED,
         id="two-cells-read-as-one-of-three"),
]
YIELD = ("Net initial yield", "3.75%", "3.60%")
for number, line in enumerate(["(se excluyen activos en curso por 1.200)",
                               "(excluding assets that yield below 3.5%)",
                               "* Excluding assets that yield below 3.5%",
                               "¹ Excluye activos en curso por 1.200"]):
    rows_table.append(case([HEAD, YIELD, (line,)], "Net initial yield 3.75%", REFUSED,
                           id=f"aside-with-figures{number}"))
# good rows that ask for the line beside them; ``main`` accepts no short quotation at all
BESIDE = (("unit-and-year", "€m 2025", None), ("unit-and-year-es", "Millones de euros 2025", None),
          ("restated", None, "(1) Restated."), ("of-which", None, "of which: offices"),
          ("not-available", None, "n.a."),
          ("row-in-brackets-below", None, "(Increase)/decrease in working capital 5"))
for name, above, below in BESIDE:
    laid = [(above,) if above else HEAD, ("Rental income", "396")]
    rows_table.append(limit(laid + ([(below,)] if below else []), "Rental income 396", ACCEPTED, id=name))
rows_table.append(case([HEAD, ("Rentas brutas", None, "377")], "Rentas brutas 377", REFUSED,
                        id="empty-cell-of-the-year"))


# ---- what the mutations of the branch asked for --------------------------------------------------------

NOTES = ("Concept", "Note", "2025", "2024")
for name, note in (("levels", "4.1.2"), ("starred", "4.1*")):  # never a figure, after another note too
    rows_table.append(case([NOTES, ("Investment property", "7", note, "950")],
                           f"Investment property 7 {note}", REFUSED, id=f"second-note-{name}"))
for name, note in (("bare", "101"), ("bracketed", "(101)"), ("starred", "101*")):
    rows_table.append(case([HEAD, ("Rentas brutas", note, "4 700", "4 500")], f"Rentas brutas {note}",
                           REFUSED, id=f"three-digit-note-{name}-spaced"))
rows_table += [
    case([NOTES, ("Margin", "5", "35.2", "33.0")], "Margin 5 35.2", ACCEPTED, id="figure-after-its-note"),
    case([HEAD, BRUTAS, ("(Losses) on disposals (450) (380)",)], "Rentas brutas 396", ACCEPTED,
         id="over-a-row-that-opens-and-closes-with-brackets"),
]


# ---- in doubt, as before: a longer quotation or a look at the page --------------------------------------

LONG = "Rentas brutas de la cartera de oficinas"  # words enough to be quoted with no rule for rows
rows_table += [
    case([NOTES[::2], OTHERS, ("Rentas brutas", None, "377")], "Rentas brutas 377", REFUSED,
         id="empty-cell-under-one-year-heading"),
    case([("Concept",), OTHERS, ("Gastos", "500", "450"), ("Rentas brutas", None, "377")],
         "Rentas brutas 377", REFUSED, id="empty-cell-with-no-years"),
    case([NOTES, ("Rentas brutas", "5", "377")], "Rentas brutas 5 377", REFUSED, id="empty-cell-after-note"),
    limit([HEAD, OTHERS, (LONG, None, "377")], f"{LONG} 377", REFUSED, id="empty-cell-long-quotation"),
    case([HEAD, OTHERS, (LONG, "396", "377")], f"{LONG} 396", ACCEPTED, id="full-row-long-quotation"),
    case([HEAD, ("Rentas brutas (1)", "396", "377"), ("(1) Cifra reexpresada",)], "Rentas brutas (1) 396",
         REFUSED, id="footnote-of-the-mark-of-the-row"),
    case([HEAD, ("Rentas brutas*", "396", "377"), ("* Restated",)], "Rentas brutas* 396", REFUSED,
         id="footnote-of-the-star-of-the-row"),
]
for number, line in enumerate(["Excluye el ingreso de Francia", "Net of disposals in France",
                               "Salvo la cartera francesa", "Sin incluir Francia", "Except in France"]):
    rows_table.append(case([HEAD, BRUTAS, (line,)], "Rentas brutas 396", REFUSED, id=f"exclusion{number}"))


# ---- one case that each rule alone decides ------------------------------------------------------------

for name, line in (("small-letter", "y otros ingresos de la cartera."),
                   ("footnote", "* Importe antes de impuestos por 1.200"),
                   ("bracketed", "(importe antes de impuestos por 1.200)"),
                   ("dash", "- importe antes de impuestos")):
    rows_table.append(case([HEAD, BRUTAS, (line,)], "Rentas brutas 396", REFUSED, id=f"alone-below-{name}"))
for name, line in (("sentence", "Se presentan a continuación las rentas:"),
                   ("year", "Cifras reexpresadas en 2024"), ("figures-with-no-label", "1.200")):
    rows_table.append(case([(line,), BRUTAS], "Rentas brutas 396", REFUSED, id=f"alone-above-{name}"))
rows_table += [
    case([HEAD, ("Rentas brutas (1)", "396", "377"), ("1) Cifra reexpresada",)], "Rentas brutas (1) 396",
         REFUSED, id="alone-footnote-of-the-row"),
    case([NOTES, ("Margin", "4.1", "38%")], "Margin 4.1", REFUSED, id="alone-note-on-a-page-with-notes"),
    case([HEAD, ("Rentas brutas", None, "4 700")], "Rentas brutas 4 700", REFUSED,
         id="empty-cell-spaced-thousands"),
    case([HEAD, ("Rentas brutas", "(1)", "377")], "Rentas brutas (1) 377", REFUSED,
         id="empty-cell-footnote-mark"),
    case([NOTES, ("Rentas brutas", "5", "1.377")], "Rentas brutas 5 1.377", REFUSED,
         id="empty-cell-note-and-thousands"),
]


@pytest.mark.parametrize("rows, quote, verdict", rows_table)
def test_a_quoted_row(tmp_path, rows, quote, verdict):
    draw(tmp_path / "page.pdf", rows)
    text = _pdf_text((tmp_path / "page.pdf").read_bytes()).text
    path = tmp_path / "page.txt"
    path.write_text(text, encoding="utf-8")
    source = Source("web-page", "web", str(path), hashlib.sha256(path.read_bytes()).hexdigest())
    problem = verify(quote, source, "p. 1", {})
    assert problem is None or problem[0] == "citation_quote_too_short", problem
    assert (ACCEPTED if problem is None else REFUSED) == verdict, text


# ---- 4. a definition, or a row of a table --------------------------------------------------------------

def beside(*lines):
    """The lines of a definition with the figures of another table at their right."""
    return tuple((line, "5,100", "5,300") for line in lines)


def alone(line):
    return ((line, None, None),)


def definition(rows, typed, verdict, *, id, mark=case):
    return mark(rows, typed, verdict, id=id)


LEADERS = " .........."
definitions_table = [
    definition(beside("Net rental income of the portfolio"), "Net rental income of the portfolio", REFUSED,
               id="a-label"),
    definition(alone("Net rental income of the portfolio" + LEADERS + " 5,100 5,300"),
               "Net rental income of the portfolio", REFUSED, id="leaders"),
    definition(alone("Net rental income of the portfolio . . . . . 5,100 5,300"),
               "Net rental income of the portfolio", REFUSED, id="spaced-leaders"),
    definition(alone("Ingresos por rentas netas de la cartera" + LEADERS + " 5.100 5.300"),
               "Ingresos por rentas netas de la cartera", REFUSED, id="leaders-es"),
    definition(beside("Net rental income of portfolio adj."), "Net rental income of portfolio adj.", REFUSED,
               id="abbreviation"),
    definition(beside("Rentas netas de gastos no recup."), "Rentas netas de gastos no recup.", REFUSED,
               id="abbreviation-es"),
    definition(alone("Net rental income of portfolio 4.1 5,100 5,300"), "Net rental income of portfolio",
               REFUSED, id="a-note-column"),
    definition(beside("Ingresos por rentas brutas excl. IFRS16"), "Ingresos por rentas brutas excl",
               REFUSED, id="abbreviation-inside", mark=limit),
    definition(beside("EPRA earnings exclude changes in the value of investment property."),
               "EPRA earnings exclude changes in the value of investment property.", ACCEPTED,
               id="long-sentence"),
    definition(beside("EPRA earnings exclude changes in the value of investment property."),
               "EPRA earnings exclude changes in the value of investment property", ACCEPTED,
               id="long-sentence-stop-not-typed"),
    definition(beside("Net debt is gross debt less cash and deposits."),
               "Net debt is gross debt less cash and deposits", ACCEPTED, id="stop-not-typed"),
    definition(beside("Net debt is gross debt less cash, as agreed"), "Net debt is gross debt less cash",
               ACCEPTED, id="comma-after"),
    definition(alone("Net debt excludes the 4 500 of leases."), "Net debt excludes the 4 500 of leases.",
               ACCEPTED, id="spaced-figure-inside"),
    definition(alone("Net debt is gross debt less cash, that is 4 500 thousand euros"),
               "Net debt is gross debt less cash", ACCEPTED, id="spaced-figure-after"),
    definition(alone("The EPRA net tangible assets measure as in 2025 2024"),
               "The EPRA net tangible assets measure", ACCEPTED, id="years-after"),
    # short ones of a real report, beside the figures of another table
    definition(beside("EBITDA: beneficio de explotación antes de amortizaciones."),
               "EBITDA: beneficio de explotación antes de amortizaciones.", ACCEPTED, id="colon-es"),
    definition(beside("EPRA NTA: net assets less goodwill."), "EPRA NTA: net assets less goodwill.",
               ACCEPTED, id="colon"),
    definition(beside("La deuda neta excluye los arrendamientos."),
               "La deuda neta excluye los arrendamientos.", ACCEPTED, id="verb-es"),
    definition(beside("El EBITDA no incluye las revalorizaciones."),
               "El EBITDA no incluye las revalorizaciones.", ACCEPTED, id="verb-es-negated"),
    definition(beside("Net debt excludes all lease liabilities."), "Net debt excludes all lease liabilities.",
               ACCEPTED, id="verb"),
    definition(beside("LTV is net debt over assets."), "LTV is net debt over assets.", ACCEPTED,
               id="verb-is"),
    definition(beside("Deuda financiera bruta menos la caja."), "Deuda financiera bruta menos la caja.",
               ACCEPTED, id="short-with-no-verb", mark=limit),
    definition(beside("Of which: Spanish offices of the portfolio."),
               "Of which: Spanish offices of the portfolio.", REFUSED, id="label-with-a-colon", mark=limit),
    definition(beside("EPRA earnings exclude changes in the value of", "investment property."),
               "EPRA earnings exclude changes in the value of investment property.", ACCEPTED,
               id="two-lines-beside-a-table", mark=limit),
    definition(beside("Net debt is gross debt less cash and deposits"),
               "Net debt is gross debt less cash and deposits", ACCEPTED, id="no-full-stop", mark=limit),
]


@pytest.mark.parametrize("rows, typed, verdict", definitions_table)
def test_a_definition_or_a_row(store, tmp_path, rows, typed, verdict):  # noqa: F811
    page = Page(title="Alternative measures", years=None, note=NOTE, rows=((APM_NET, None, None), *rows))
    pdf = make_pdf(tmp_path / "apm.pdf", [page, TOTALS_PAGE])
    try:
        add(store, pdf, "company_net_debt", value="4500", scale="thousands", page=1, quotes=[APM_NET],
            definition=typed, definition_page=1)
        found = ACCEPTED
    except PrintedMeasureError as exc:
        assert exc.code in ("printed_measure_definition_not_text", "printed_measure_quote_not_on_page"), exc
        found = REFUSED
    assert found == verdict
