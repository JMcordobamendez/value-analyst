"""A quotation is judged by one text, when a figure is recorded and when the note quotes it (two findings of
the first real bank: a register page printed to PDF, two columns)."""

from __future__ import annotations

import argparse
import hashlib
import json

import pytest
from pdf_support import unicode_font
from reportlab.pdfgen import canvas
from test_printed import add, store  # noqa: F401  (``store`` is a fixture)

from valor.cli import cmd_pdf_text
from valor.notecheck import _recorded_quotes, check_note
from valor.pagequote import check_on_page
from valor.printed import PrintedMeasureError
from valor.snapshots import _pdf_text

ROW = "Capital de Nivel 1 Ordinario (CET 1) 5.781.431 5.272.237"
CROSSING = "Grupo Bankinter " + ROW  # the end of a line of the left column, then a row of the right one
WRAPPED = "Los fondos propios computables del grupo se calculan cada trimestre"
SHORT = "ratio CET1 fue 12,72 %"  # three words: enough for a record, not for a note
LEFT = [
    "Información de solvencia del registro",
    "Grupo Bankinter",
    "Los fondos propios computables del",
    "grupo se calculan cada trimestre",
    "y se comunican al supervisor en plazo.",
    "Al cierre, la ratio CET1 fue 12,72 % según",
    "los estados remitidos por la entidad.",
]
RIGHT = [
    "Recursos propios en miles de euros",
    ROW,
    "Capital de nivel 2 1.000.431 990.237",
    "Exposición total por riesgo 40.100.431 39.000.237",
    "Fuente: estados financieros de la entidad",
    "Datos no auditados del ejercicio",
    "Cifras a cierre de cada periodo",
]
REFUSED = "printed_measure_quote_not_on_page"


@pytest.fixture(scope="module")
def pdf(tmp_path_factory):
    """Two columns drawn one after the other, as a browser prints them, their lines at the same heights."""
    path = tmp_path_factory.mktemp("two") / "register.pdf"
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    for x, lines in ((40, LEFT), (300, RIGHT)):
        drawn.setFont(font, 8)
        for n, line in enumerate(lines):
            drawn.drawString(x, 780 - 14 * n, line)
    drawn.showPage()
    drawn.setFont(font, 8)
    drawn.drawString(40, 780, "Fin del documento")
    drawn.showPage()
    drawn.save()
    return path


def recorded(store, pdf, quote, figure):  # noqa: F811
    """The record of ``figure`` with ``quote``, or the code that refuses it."""
    try:
        return add(store, pdf, value=figure, scale="thousands", page=1, quotes=[quote])
    except PrintedMeasureError as exc:
        return exc.code


def cited(tmp_path, pdf, quote, *, page=1, document=None, records=()):
    """The codes of ``check-note`` for one quotation of the stored text of ``pdf``."""
    path = tmp_path / "register.txt"
    path.write_text(_pdf_text(pdf.read_bytes()).text, encoding="utf-8")
    digest = hashlib.sha256(pdf.read_bytes()).hexdigest()
    entry = {"id": digest, "kind": "pdf_report", "text_path": str(path),
             "text_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}
    run = {"documents": [entry, {**entry, "id": "another"}],
           "judgements": {"printed_measures": [r.as_entry() for r in records]}}
    note = f"Dice «{quote}» [cita: {document or digest}, p. {page}].\n"
    return [f.code for f in check_note(note, run).findings if f.code.startswith("citation_")]


@pytest.mark.parametrize("quote, held", [
    (ROW, True),        # a row of one column
    (CROSSING, False),  # a row that crosses the two columns
])
def test_the_record_and_the_note_judge_a_row_alike(store, pdf, tmp_path, quote, held):  # noqa: F811
    record = recorded(store, pdf, quote, "5781431")
    noted = cited(tmp_path, pdf, quote)
    assert (noted == [], not isinstance(record, str)) == (held, held), (noted, record)
    assert held or record == REFUSED


def test_a_sentence_of_one_column_is_quoted_in_the_note(pdf, tmp_path):
    assert cited(tmp_path, pdf, WRAPPED) == []


def test_a_sentence_of_one_column_backs_a_definition(store, pdf):  # noqa: F811
    made = add(store, pdf, "company_net_debt", value="5781431", scale="thousands", page=1, quotes=[ROW],
               definition=WRAPPED, definition_page=1)
    assert made.definition == WRAPPED


def test_the_quotation_of_a_record_is_accepted_in_the_note_as_it_is(store, pdf, tmp_path):  # noqa: F811
    record = add(store, pdf, value="5781431", scale="thousands", page=1, quotes=[ROW, SHORT])
    assert cited(tmp_path, pdf, SHORT, records=[record]) == []
    assert cited(tmp_path, pdf, SHORT) == ["citation_quote_too_short"]  # with no record
    short = ["citation_quote_too_short"]
    assert cited(tmp_path, pdf, "CET1 fue 12,72 %", records=[record]) == short  # other words
    assert cited(tmp_path, pdf, SHORT, document="another", records=[record]) == short
    assert cited(tmp_path, pdf, SHORT, page=2, records=[record]) == short


@pytest.mark.parametrize("kind, record, page", [
    ("printed_measures", {"printed": [{"page": 3}]}, 3),
    ("printed_measures", {"definition_page": 4}, 4),
    ("printed_measures", {"later": {"page": 5}}, 5),
    ("group_parts", {"figures": {"value": {"page": 6}}}, 6),
    ("group_parts", {"other_class_page": 7}, 7),
    ("group_parts", {"created_by_group_page": 8}, 8),
    ("own_cash", {"pdf_page": 9, "printed": "1.234"}, 9),  # here the figure as printed, a string
    ("share_counts", {"pdf_page": 1, "treasury_page": 10}, 10),
])
def test_every_record_of_the_run_gives_its_quotations_and_pages(kind, record, page):
    entry = {"pdf_sha256": "a" * 64, "quotes": ["Ratio  CET1 fue 12,72 %"], **record}
    found = _recorded_quotes({"judgements": {kind: [entry]}})
    assert (page, "ratio cet1 fue 12,72 %") in found["a" * 64]


def test_the_passages_quoted_apart_are_of_a_record_too():
    later = {"page": 2, "quote": "Deuda pagada en enero", "quote_page": 3}
    lender = {"quote": "No hay financiación a filiales", "page": 4, "pdf_sha256": "b" * 64}
    found = _recorded_quotes({"judgements": {
        "printed_measures": [{"pdf_sha256": "a" * 64, "quotes": [], "later": later}],
        "group_parts": [{"pdf_sha256": "a" * 64, "quotes": [], "lender_passage": lender}]}})
    assert found["a" * 64] == {(3, "deuda pagada en enero")}
    assert found["b" * 64] == {(4, "no hay financiación a filiales")}


def test_pdf_text_prints_what_a_quotation_is_compared_with(pdf, capsys):
    cmd_pdf_text(None, argparse.Namespace(pdf=str(pdf), page=1))
    printed = json.loads(capsys.readouterr().out)["text"]
    assert WRAPPED in printed and CROSSING not in printed


def test_two_figures_of_different_lines_are_not_one(tmp_path):
    """The last line of a column ends in ``12`` and the next one drawn, higher and to the right, starts with
    ``500``: no figure is cut by a quotation that ends in ``12``."""
    path = tmp_path / "columns.pdf"
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    drawn.setFont(font, 8)
    filler = "Texto de relleno para que la página tenga capa de texto suficiente para leerla bien"
    drawn.drawString(40, 700, filler + " y además otras palabras de la misma línea de texto")
    drawn.drawString(40, 600, "El número de oficinas fue 12")
    width = drawn.stringWidth("El número de oficinas fue 12", font, 8)
    drawn.drawString(40 + width + 1, 780, "500 empleados más que el año anterior en la red")
    drawn.showPage()
    drawn.save()
    check_on_page(path, 1, ["El número de oficinas fue 12"], "a test")


def columns(tmp_path, *rows):
    """A page of rows of two figures, each with its gap in points between them (none: typed with a space)."""
    path = tmp_path / "offices.pdf"
    drawn = canvas.Canvas(str(path))
    font = unicode_font()
    drawn.setFont(font, 8)
    for n, (label, left, gap, right) in enumerate(rows):
        line, y = f"{label} {left}", 780 - 14 * n
        if gap is None:
            drawn.drawString(40, y, f"{line} {right}")
        else:
            drawn.drawString(40, y, line)
            drawn.drawString(40 + drawn.stringWidth(line, font, 8) + gap, y, right)
    drawn.drawString(40, 100, "Datos de la red de oficinas al cierre del ejercicio según la entidad")
    drawn.showPage()
    drawn.save()
    return path


OFFICES = "Oficinas de la red en España"
BOTH = f"{OFFICES} 796 877"


def figure(store, path, quote):  # noqa: F811
    try:
        add(store, path, value="796", scale="units", page=1, quotes=[quote])
    except PrintedMeasureError as exc:
        return exc.code, str(exc)
    return None


def test_two_columns_of_three_figures_are_two_numbers(store, tmp_path):  # noqa: F811
    assert figure(store, columns(tmp_path, (OFFICES, "796", 30, "877")), BOTH) is None


@pytest.mark.parametrize("rows", [
    [(OFFICES, "796", None, "877")],  # typed with a space: may be 796877
    [(OFFICES, "796", 7, "877")],  # too close to say
    [(OFFICES, "796", 30, "877"), ("Cajeros de la red", "796", None, "877")],  # the page prints it both ways
    [("Cajeros de la red", "796", None, "877"), (OFFICES, "796", 30, "877")],  # in either order
])
def test_two_figures_that_may_be_one_are_refused_and_the_message_says_what_to_do(store, tmp_path, rows):  # noqa: F811
    code, message = figure(store, columns(tmp_path, *rows), BOTH)
    assert code == "printed_measure_figure_not_quoted"
    assert "cut the quotation after the figure" in message


def test_the_quotation_cut_after_the_figure_is_accepted(store, tmp_path):  # noqa: F811
    assert figure(store, columns(tmp_path, (OFFICES, "796", 7, "877")), f"{OFFICES} 796") is None


def test_the_record_keeps_the_quotation_as_typed(store, tmp_path):  # noqa: F811
    path = columns(tmp_path, (OFFICES, "796", 30, "877"))
    made = add(store, path, value="796", scale="units", page=1, quotes=[BOTH])
    assert made.quotes == (BOTH,)


def test_the_note_may_repeat_the_group_passage_of_a_record():
    record = {"pdf_sha256": "d", "printed": [{"page": 3}], "group_page": 7, "quotes": ["a b", "of the group"]}
    run = {"judgements": {"printed_measures": [record]}}
    assert (7, "of the group") in _recorded_quotes(run)["d"]
