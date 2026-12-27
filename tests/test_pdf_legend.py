"""What the PDF prints as its legend and what check-pdf asks for, by template version (Plan 8, C5)."""

import pymupdf
from test_pdfcheck import judge, passed
from test_pdfreport import RUN, block, note

from valor.marks import LEGEND_ES_V1, LEGEND_ES_V2
from valor.pdfcheck import LEGEND_LINE, _legend_lines, legend_line
from valor.pdfmap import Line
from valor.pdfreport import legend_html, legend_text, render_pdf

SHORT = [{"mark": "✓", "text": "XBRL oficial"},
         {"mark": "J", "text": "juicio (override o mapeo por criterio)"},
         {"mark": "P¹",
          "text": "cifra de PDF leída una sola vez: ningún informe posterior la confirma todavía"}]
RUN2 = {**RUN, "template_version": 2, "legend": SHORT}
TEXT = note(block("a", 5), "Texto final.")


def page_one(pdf):
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return " ".join(doc[0].get_text().split())


def codes(pdf, run, text=TEXT):
    return [f.code for f in judge(pdf, passed(text), run).findings]


def test_a_version_2_pdf_prints_only_the_marks_of_its_run_and_passes_check_pdf():
    pdf = render_pdf(TEXT, RUN2)
    page = page_one(pdf)
    assert " ".join(legend_line(RUN2).split()) in page
    assert "puerta de minoritarios" not in page and "estimación" not in page
    assert codes(pdf, RUN2) == []


def test_a_version_1_run_keeps_the_full_legend_and_its_check_to_the_letter():
    assert legend_line(RUN) == LEGEND_LINE
    assert legend_text(LEGEND_ES_V1.items()) == LEGEND_LINE
    pdf = render_pdf(TEXT, RUN)
    assert " ".join(LEGEND_LINE.split()) in page_one(pdf)
    assert codes(pdf, RUN) == []


def test_each_version_refuses_the_legend_of_the_other():
    full, short = render_pdf(TEXT, RUN), render_pdf(TEXT, RUN2)
    assert "legend_missing" in codes(short, RUN)
    assert "legend_missing" in codes(full, RUN2)


def test_a_version_2_run_with_no_marks_prints_no_legend_and_asks_for_none():
    run = {**RUN, "template_version": 2, "legend": []}
    pdf = render_pdf(TEXT, run)
    assert "Marcas." not in page_one(pdf) and legend_line(run) == ""
    assert "legend_missing" not in codes(pdf, run)


def test_the_fixed_legend_html_is_what_it_was_and_a_given_list_replaces_it():
    assert legend_html().count("<b>") == 1 + len(LEGEND_ES_V1)
    assert legend_html([("✓", "XBRL oficial")]) == (
        '<div class="legend"><b>Marcas.</b> <b>✓</b> XBRL oficial</div>')


def test_the_digit_of_p1_in_a_short_legend_is_no_number_of_the_note():
    words = legend_line(RUN2).split(" ")
    half = len(words) // 2
    rows = [" ".join(words[:half]), " ".join(words[half:])]
    lines = [Line(1, 50.0, 100.0 + 10 * k, 500.0, 108.0 + 10 * k, 7.0, False, text)
             for k, text in enumerate(rows)]
    sizes = [(595.0, 842.0)]
    assert _legend_lines(lines, sizes, legend_line(RUN2)) == {0, 1}
    assert _legend_lines(lines, sizes) == set()  # the fixed legend is not what this page prints
    assert _legend_lines(lines, sizes, "") == set()


def test_a_summary_with_eleven_rows_the_two_readings_and_the_whole_legend_ends_on_page_2():
    """The longest summary the version 2 asks for: 8 rows and up to 3 of own cash, a price line, the
    paragraph «Dos lecturas», the three unknowns, the latest period, and every mark of the legend."""
    run = {**RUN, "template_version": 2,
           "legend": [{"mark": k, "text": v} for k, v in LEGEND_ES_V2.items()]}
    reading = " ".join(["La lectura favorable cabe en dos frases con un hecho que la decidiría."] * 2)
    contrary = [f"En contra, según el auditor {x}: una tesis de dos líneas, y el hecho que la zanjaría "
                "sería la nota del informe sobre el cliente principal." for x in "ABC"]
    summary = "\n\n".join([
        "Acme fabrica piezas de precisión y gana dinero cobrando por pieza y por mantenimiento; vende a "
        "la industria del automóvil y a la aeronáutica, con contratos de varios años.",
        "Precio: 250,0 USD a 20 de octubre de 2026 (precio dado a mano, sin contrastar).",
        block("summary_figures", 11, columns=2, notes=3, caption="Cifras clave"),
        "Clasificación de Lynch: estable. Graham: cumple 5 de 7 criterios. Foso: estrecho, confianza media.",
        f"Dos lecturas. A favor: {reading}", *contrary,
        "Último periodo: las ventas del último trimestre crecen y el EBIT se mantiene.",
        "Lo que no sé, lo más importante: la cuota de mercado; el peso del cliente principal; la deuda.",
        "Sin precio objetivo ni veredicto: la decisión es tuya."])
    text = note("Informe.", summary=summary)
    pdf = render_pdf(text, run)
    found = [f.code for f in judge(pdf, passed(text), run).findings]
    assert "summary_too_long" not in found and "legend_missing" not in found
