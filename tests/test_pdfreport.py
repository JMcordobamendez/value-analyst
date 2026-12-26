"""The PDF report: where the summary, the tables and the landscape pages land, and what the file says."""

import re

import pytest

from valor import pdfreport
from valor.notecheck import note_hash
from valor.pdfmap import note_hash_of, read_page_map
from valor.pdfreport import (
    PdfError,
    build_html,
    columns_of,
    pieces,
    render_pdf,
    split_summary,
)
from valor.report import BLOCK_BUDGET, Notes, block_lines, table

RUN = {"company": "Acme Corp", "ticker": "ACM", "as_of": "2026-10-22"}


def block(name, rows, columns=3, notes=0, caption="Cuenta de resultados"):
    """An engine table of ``columns`` columns, ``rows`` rows and ``notes`` footnotes."""
    footnotes = Notes()
    for i in range(notes):
        footnotes.ref(f"nota {i}: tratada como 0: concepto_a, concepto_b")
    header = ["Línea", *(str(2016 + c) for c in range(columns - 1))]
    body = [[f"Línea {r}", *["103,9 % ✓J [1]"] * (columns - 1)] for r in range(rows)]
    return table(name, caption, header, body, footnotes)


def note(*parts, summary="Resumen corto de la empresa."):
    return "# Acme Corp (ACM)\n\n## Resumen\n\n" + summary + "\n\n## Informe\n\n" + "\n\n".join(parts) + "\n"


def shown(html):
    """The text of the page, without its tags."""
    return re.sub(r"<[^>]*>", "", html)


def prose(n):
    return "\n\n".join(f"Párrafo {i} del informe con algo de texto que ocupa sitio." for i in range(n))


# ---- the note, cut up ------------------------------------------------------------------------


def test_the_summary_is_the_first_section_up_to_the_next_heading_of_its_level():
    text = "# Acme\n\n## 0. Resumen\n\nUno.\n\n### Detalle\n\nDos.\n\n## Ficha\n\nTres.\n"
    summary, report = split_summary(text)
    assert "Dos." in summary and "Detalle" in summary and "Ficha" not in summary
    assert report.startswith("## Ficha") and "Uno." not in report


@pytest.mark.parametrize("heading", ["# Resumen", "## **Resumen**", "### 0. Resumen", "## RESUMEN"])
def test_the_summary_heading_may_be_numbered_bold_or_in_capitals(heading):
    summary, report = split_summary(f"{heading}\n\nUno.\n\n{heading[:2].replace('#', '#')} Otra\n\nDos.\n")
    assert "Uno." in summary and "Dos." not in summary


def test_a_heading_inside_a_table_block_does_not_end_the_summary():
    inside = "<!-- valor-table:t -->\n# no es un encabezado\n<!-- /valor-table:t -->"
    summary, report = split_summary(f"## Resumen\n\nUno.\n\n{inside}\n\nDos.\n\n## Ficha\n\nTres.\n")
    assert "Dos." in summary and report.startswith("## Ficha")


@pytest.mark.parametrize("text, code", [
    ("", "empty_note"), ("   \n\n", "empty_note"),
    ("# Acme\n\nSin resumen.\n", "note_without_summary"),
    ("## Resumen\n\nSolo el resumen.\n", "note_without_report"),
])
def test_a_note_that_cannot_be_a_report_is_an_error_not_a_crash(text, code):
    with pytest.raises(PdfError) as caught:
        build_html(text, RUN)
    assert caught.value.code == code


def test_a_table_block_is_kept_apart_from_the_prose_around_it():
    text = "Antes.\n\n" + block("t", 3) + "\n\nDespués.\n"
    assert [(p.kind, p.name) for p in pieces(text)] == [("prose", ""), ("table", "t"), ("prose", "")]
    assert columns_of(block("t", 3, columns=10)) == 10 and columns_of("sin tabla") == 0


# ---- the HTML ---------------------------------------------------------------------------------


def test_the_html_has_the_summary_then_the_report_with_the_hash_of_the_note():
    text = note(block("t", 3))
    html = build_html(text, RUN)
    assert html.index("section class=\"summary\"") < html.index("<main>")
    assert html.index("⟦S:summary:start⟧") < html.index("Resumen corto") < html.index("⟦S:summary:end⟧")
    assert html.index("⟦S:summary:end⟧") < html.index("⟦S:report:start⟧")
    assert f"valor-note-sha256={note_hash(text)}" in html
    assert "Marcas." in html[:html.index("⟦S:summary:end⟧")]  # the legend is on the summary page


def test_every_table_is_one_wrapper_with_its_markers_inside():
    html = build_html(note(block("t", 3), block("u", 4)), RUN)
    for name in ("t", "u"):
        start, end = html.index(f"⟦T:{name}:start⟧"), html.index(f"⟦T:{name}:end⟧")
        opening = html.rindex(f'<div class="tbl t-{name}">', 0, start)
        assert opening < start < end < html.index("</div>", end) and "<table>" in html[start:end]


def test_a_wide_table_and_the_headings_before_it_go_on_a_landscape_run():
    text = note(block("p", 3), "Texto.\n\n### Cuenta\n\n#### Detalle", block("w", 5, columns=10),
                block("n", 5), summary="Resumen.")
    html = build_html(text, RUN)
    run = html.index('<div class="wide">')
    assert html.index("⟦T:p:end⟧") < html.index("Texto.") < run
    assert run < html.index("<h3>Cuenta</h3>") < html.index("<h4>Detalle</h4>") < html.index("⟦T:w:start⟧")
    back = html.index('<div class="port">', html.index("⟦T:w:end⟧"))
    assert back < html.index("⟦T:n:start⟧")


def test_a_wide_table_inside_the_summary_stays_on_the_portrait_page():
    html = build_html(note("Informe.", summary=block("s", 3, columns=10)), RUN)
    assert 'class="wide"' not in html


def test_raw_html_in_a_note_is_text_not_markup():
    html = build_html(note("<script>alert(1)</script> y <b>negrita</b>"), RUN)
    assert "<script>" not in html and "&lt;script&gt;" in html


def test_a_picture_and_an_entity_of_the_note_reach_the_page_as_the_text_that_was_typed():
    html = build_html(note("Ver ![gráfico](http://127.0.0.1:9/c.png) y &#x34;&#x32;,7 % de AT&amp;T."), RUN)
    assert "<img" not in html and "&amp;#x34;&amp;#x32;,7 %" in html and "AT&amp;amp;T" in html
    assert "<a href=" in html  # the picture is a link to nothing that is fetched


def test_the_pdf_takes_nothing_from_the_network():
    from valor.pdfreport import url_fetcher
    for url in ("http://127.0.0.1:9/chart.png", "https://example.com/a.css", "data:image/png;base64,AAAA"):
        with pytest.raises(ValueError):
            url_fetcher().fetch(url)


def test_render_pdf_goes_through_the_fetcher_that_refuses_the_network(monkeypatch):
    from weasyprint.urls import URLFetcher

    seen = []

    class Spy(URLFetcher):
        def fetch(self, url, headers=None):
            seen.append(url)
            return super().fetch(url, headers)

    monkeypatch.setattr(pdfreport, "url_fetcher", lambda: Spy(allowed_protocols=("file",)))
    render_pdf(note("Un texto."), RUN)
    assert seen and all(url.startswith("file:") for url in seen)  # the fonts, and nothing else


def test_anchors_and_comments_of_the_note_are_not_printed_but_their_text_is():
    text = note("Ventas <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> y <!-- nota -->más.")
    html = build_html(text, RUN)
    assert "120,0 M USD ✓" in shown(html) and "valor:line" not in html and "nota -->" not in html


def test_a_comment_ends_at_its_first_closing_mark_and_what_follows_is_printed():
    """What ``check-note`` forbids (``comment_nested``): the printer pairs each ``<!--`` with the first
    ``-->``, so a comment that holds an anchor leaves its tail on the page."""
    html = build_html(note("<!-- borrador: <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->; "
                           "ROCE 87,3 % -->"), RUN)
    assert "120,0 M USD ✓" in shown(html) and "87,3 %" in html and "borrador" not in html


# ---- the PDF ----------------------------------------------------------------------------------


def test_the_summary_is_page_one_and_the_report_starts_on_a_fresh_page():
    pages = read_page_map(render_pdf(note(block("t", 5)), RUN))
    assert pages.page_of("S", "summary", "start") == 1 == pages.page_of("S", "summary", "end")
    assert pages.page_of("S", "report", "start") == 2 and pages.page_of("T", "t", "start") == 2


def test_a_long_summary_runs_over_to_a_second_page_and_the_report_still_starts_after_it():
    pages = read_page_map(render_pdf(note(block("t", 5), summary=prose(60)), RUN))
    assert pages.page_of("S", "summary", "end") == 2 and pages.page_of("S", "report", "start") == 3


def test_a_ten_year_table_is_on_a_landscape_page_and_the_text_before_it_is_not():
    text = note("Un texto de introducción.", block("w", 6, columns=10))
    pages = read_page_map(render_pdf(text, RUN))
    assert pages.page_of("T", "w", "start") in pages.landscape and 1 not in pages.landscape
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def _page_texts(pdf):
    import pymupdf
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        return [page.get_text() for page in doc]


def test_text_between_headings_stays_on_the_portrait_page_and_only_the_closing_headings_go_wide():
    text = note("Texto de introducción.\n\n#### Detalle", block("w", 5, columns=10), summary="Resumen.")
    html = build_html(text, RUN)
    wide = html.index('<div class="wide">')
    assert html.index("Texto de introducción.") < wide < html.index("<h4>Detalle</h4>")
    pdf = render_pdf(text, RUN)
    pages = read_page_map(pdf)
    texts = _page_texts(pdf)
    first = pages.page_of("S", "report", "start")
    assert first not in pages.landscape and "Texto de introducción." in texts[first - 1]
    wide_page = pages.page_of("T", "w", "start")
    assert wide_page in pages.landscape and "Detalle" in texts[wide_page - 1]
    assert "Texto de introducción." not in texts[wide_page - 1]


def test_two_closing_headings_without_text_between_them_both_go_wide():
    from valor.pdfreport import trailing_headings_start
    assert trailing_headings_start("<p>a</p><h3>x</h3> <h4>y</h4>\n") == len("<p>a</p>")
    assert trailing_headings_start("<h3>x</h3><p>a</p><h4>y</h4>") == len("<h3>x</h3><p>a</p>")
    assert trailing_headings_start("<h3>x</h3><p>a</p>") is None
    assert trailing_headings_start("<p>a</p>") is None


def test_prose_after_a_landscape_table_goes_back_to_a_portrait_page():
    text = note(block("w", 6, columns=10), "Texto final del informe.\n\n" + block("n", 4))
    pages = read_page_map(render_pdf(text, RUN))
    assert pages.page_of("T", "n", "start") not in pages.landscape and pages.pages >= 3


@pytest.mark.parametrize("rows, notes", [(BLOCK_BUDGET - 1 - 2 - 3, 3), (BLOCK_BUDGET - 1 - 2 - 10, 10)])
def test_a_table_at_the_engines_page_budget_fits_one_landscape_page(rows, notes):
    wide = block("w", rows, columns=10, notes=notes)
    assert block_lines(wide) == BLOCK_BUDGET
    pages = read_page_map(render_pdf(note("Texto.", wide), RUN))
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with():
    wide = block("w", 37, columns=10, notes=3)  # 2 + 38 + 3 = 43 lines
    assert block_lines(wide) == 43
    pages = read_page_map(render_pdf(note("Texto.", wide), RUN))
    assert pages.page_of("T", "w", "start") == pages.page_of("T", "w", "end")


def test_a_table_that_would_straddle_a_page_moves_whole_to_the_next_one():
    pages = read_page_map(render_pdf(note(block("a", 30), block("b", 30), block("c", 30)), RUN))
    for name in "abc":
        assert pages.page_of("T", name, "start") == pages.page_of("T", name, "end")
    assert [pages.page_of("T", name, "start") for name in "abc"] == [2, 3, 4]


def test_a_word_wider_than_its_column_breaks_instead_of_leaving_the_page():
    """The key of a mapping override is 59 characters without a place to cut it: in a table of seven
    columns it used to push the table out of the right margin."""
    import pymupdf

    key = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    row = ["1", key, "revenue", "2019-2023", "no", "ventas sube",
           "Aumentado tras revisar el contrato marco de servicios con el principal cliente"]
    header = ["Id", "Clave", "Línea", "Periodo", "Semántico", "Efecto", "Justificación"]
    text = note(table("ficha", "Ficha", header, [row], Notes()))
    with pymupdf.open(stream=render_pdf(text, RUN), filetype="pdf") as doc:
        right = max(block[2] for page in doc for block in page.get_text("blocks"))
        assert right <= doc[1].rect.width - 16 * 72 / 25.4 + 1, right  # the right margin of the page, 16 mm
        page = doc[1].get_text()
        assert key in "".join(page.split())  # broken over lines, none of it lost
        assert {"Línea", "Semántico", "Periodo"} <= set(page.split())  # the other cells keep theirs


@pytest.mark.parametrize("header", [["Por qué", "Cifras", "Años"],
                                    ["Por qué", "Cifras", "Años", "Código"]])  # a run stored before
def test_the_table_of_what_is_not_known_gives_the_room_of_the_codes_to_the_words(header):
    import pymupdf

    row = ["cifra sin copiar del informe anual", "Precio", "2014-2025", "measure_not_recorded"]
    text = note(table("unknowns", "Lo que no sé", header, [row[:len(header)]], Notes(),
                      text_columns=range(1, len(header))))
    with pymupdf.open(stream=render_pdf(text, RUN), filetype="pdf") as doc:
        page = doc[1]
        words = page.get_text("words")
        margin = 16 * 72 / 25.4
        assert max(w[2] for w in words) <= page.rect.width - margin + 1
        figures = next(w[0] for w in words if w[4] == "Cifras")
        assert (figures - margin) / (page.rect.width - 2 * margin) == pytest.approx(0.35, abs=0.02)
        assert {"2014-2025", *header[-1].split()} <= {w[4] for w in words}  # the years are not broken


def test_only_a_cell_with_a_long_word_that_has_no_digit_may_break_it():
    marked = pdfreport.mark_long_cells(
        "<tr><td>us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax</td>"
        "<td>insufficient_history:9_of_10_years</td><td style=\"text-align:right\">103,9 %</td>"
        "<td>una <em>justificación</em> normal</td></tr>")
    assert marked.count('class="long"') == 1 and marked.startswith('<tr><td class="long">us-gaap')


def test_the_pdf_carries_its_note_its_fonts_and_the_same_page_map_every_time():
    text = note(block("t", 5), block("w", 6, columns=10))
    first, second = read_page_map(render_pdf(text, RUN)), read_page_map(render_pdf(text, RUN))
    assert first == second and first.fonts_embedded and first.note_sha256 == note_hash(text)


def test_a_figure_with_a_mark_prints_only_in_the_bundled_fonts():
    import pymupdf

    doc = pymupdf.open(stream=render_pdf(note(block("t", 2)), RUN), filetype="pdf")
    names = {font[3] for page in doc for font in page.get_fonts()}
    families = {name.partition("+")[2].partition("-")[0] for name in names}
    assert families == {"ValorText", "ValorSerif", "ValorSans"}, names
    assert any(name.endswith("+ValorSans") for name in names), names  # the regular face, not only the bold
    assert "✓" in doc[1].get_text()


def test_the_footer_has_the_company_the_date_and_the_page_number():
    import pymupdf

    doc = pymupdf.open(stream=render_pdf(note(block("t", 2)), RUN), filetype="pdf")
    text = doc[0].get_text()
    assert "Acme Corp (ACM)" in text and "2026-10-22" in text and "pág. 1 de 2" in text


# ---- reading a PDF back -----------------------------------------------------------------------


def test_the_hash_is_found_among_other_keywords_and_absent_when_there_is_none():
    assert note_hash_of("informe,valor-note-sha256=abc123 otra") == "abc123"
    assert note_hash_of("informe") is None and note_hash_of("valor-note-sha256=") is None
    assert note_hash_of(None) is None


def test_a_font_that_is_not_embedded_is_seen_as_such():
    import pymupdf

    doc = pymupdf.open()
    doc.new_page().insert_text((72, 72), "sin fuente propia", fontname="helv")
    assert read_page_map(doc.tobytes()).fonts_embedded is False
    assert read_page_map(doc.tobytes()).pages == 1 and read_page_map(doc.tobytes()).anchors == {}


# ---- round 1 of the review: comments, markers, fetcher, summary -------------------------------


def test_a_comment_that_swallows_an_engine_table_is_refused_not_printed_without_it():
    from valor.pdfreport import strip_comments
    text = note("Antes.\n\n<!-- nota privada con 99,9 M USD\n\n" + block("t", 2) + "\n\nfin -->\n\nDespués.")
    for call in (strip_comments, lambda t: build_html(t, RUN)):
        with pytest.raises(PdfError) as raised:
            call(text)
        assert raised.value.code == "table_in_comment"


def test_a_comment_that_crosses_the_summary_report_boundary_prints_nothing_of_it():
    text = ("# Acme\n\n## Resumen\n\nTexto. <!-- borrador con 66,6 M USD\n\n## Informe\n\n"
            "fin --> Fin del resumen.\n\n## Informe\n\nResto del informe.\n")
    html = build_html(text, RUN)
    assert "66,6" not in html and "borrador" not in html and "Resto del informe." in html
    assert "Fin del resumen." in html


def test_a_comment_without_its_closing_mark_is_refused_not_printed():
    from valor.pdfreport import strip_comments
    for text in (note("Hola <!-- 77,7 M USD sin cierre"), note("a <!-- b --> c <!-- d")):
        with pytest.raises(PdfError) as raised:
            strip_comments(text)
        assert raised.value.code == "unclosed_comment"
        with pytest.raises(PdfError):
            build_html(text, RUN)


def test_strip_comments_keeps_the_table_blocks_that_are_not_inside_a_comment():
    from valor.pdfreport import strip_comments
    text = note(block("u", 2) + "\n\nVa <!-- fuera --> bien.\n\n" + block("t", 2))
    stripped = strip_comments(text)
    assert "<!-- valor-table:t -->" in stripped and "<!-- valor-table:u -->" in stripped
    assert "fuera" not in stripped
    assert strip_comments(stripped) == stripped


def test_a_literal_table_marker_in_the_note_is_refused_because_it_would_forge_an_anchor():
    for forged in ("⟦T:t:start⟧ ⟦T:t:end⟧", "⟦S:report:start⟧"):
        with pytest.raises(PdfError) as raised:
            build_html(note(forged), RUN)
        assert raised.value.code == "reserved_marker"


@pytest.mark.parametrize("key", ["company", "ticker", "as_of"])
@pytest.mark.parametrize("value", ["A⟦T:t:start⟧", "A⟦", "A⟧"])
def test_a_marker_in_the_run_values_is_refused_because_the_footer_would_forge_an_anchor(key, value):
    with pytest.raises(PdfError) as raised:
        build_html(note("Texto."), {**RUN, key: value})
    assert raised.value.code == "reserved_marker"


def test_the_summary_ignores_headings_inside_comments_and_code_blocks():
    text = ("# Acme\n\n<!--\n## Resumen\nviejo\n-->\n\n## Resumen\n\nbueno\n\n```\n## Ejemplo\n```\n\n"
            "~~~~\n## Otro\n~~~\n## aún dentro\n~~~~\n\nfin del resumen\n\n## Informe\n\ncuerpo\n")
    summary, report = split_summary(text)
    assert "bueno" in summary and "fin del resumen" in summary and "aún dentro" in summary
    assert "viejo" not in summary and report.startswith("## Informe")


def test_the_fetcher_serves_only_the_two_bundled_fonts():
    from valor.pdfreport import FONT_DIR, url_fetcher
    for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf"):
        assert url_fetcher().fetch((FONT_DIR / name).as_uri()) is not None
    for url in ("file:///etc/hostname", (FONT_DIR / "LICENSE").as_uri(),
                (FONT_DIR / ".." / "fonts" / "DejaVuSans.ttf").as_uri() + "x",
                "http://127.0.0.1:9/x", "data:text/plain,hi"):
        with pytest.raises(ValueError):
            url_fetcher().fetch(url)


def test_a_company_name_cannot_break_out_of_the_stylesheet_or_fetch_a_file(monkeypatch):
    from weasyprint.urls import URLFetcher
    seen = []

    class Spy(pdfreport.url_fetcher().__class__):
        def fetch(self, url, headers=None):
            seen.append(url)
            return super().fetch(url, headers)

    monkeypatch.setattr(pdfreport, "url_fetcher", lambda: Spy())
    assert isinstance(Spy(), URLFetcher)
    run = {**RUN, "company": 'A"B\\C</style><img src=file:///etc/hostname>'}
    html = build_html(note("Texto."), run)
    assert "</style><img" not in html and "<img" not in html.split("</style>")[1]
    pdf = render_pdf(note("Texto."), run)
    assert seen and all(url.rsplit("/", 1)[-1] in {font[0] for font in pdfreport.FONTS} for url in seen)
    import pymupdf
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        assert 'A"B\\C</style><img src=file:///etc/hostname>' in doc[0].get_text().replace("\n", "")
        assert not doc[0].get_images()


def test_the_title_and_the_footer_are_escaped():
    html = build_html(note("Texto."), {**RUN, "company": "A&B <i>"})
    assert "<title>A&amp;B &lt;i&gt; (ACM) 2026-10-22</title>" in html


def test_the_first_appearance_of_a_marker_is_the_page_it_is_on():
    import pymupdf
    doc = pymupdf.open()
    for _ in range(2):
        doc.new_page().insert_text((72, 72), "⟦T:t:start⟧", fontname="dv", fontsize=pdfreport.MARKER_PT,
                                   fontfile=str(pdfreport.FONT_DIR / "DejaVuSans.ttf"))
    pdf = doc.tobytes()
    doc.close()
    assert read_page_map(pdf).anchors[("T", "t", "start")] == 1


# ---- round 2 of the review ---------------------------------------------------------------------


@pytest.mark.parametrize("forged", ["⟦**T**:t:start⟧", "⟦*T*:t:end⟧", "⟦T<!-- x -->:t:start⟧", "⟧", "⟦"])
def test_the_anchor_brackets_are_refused_wherever_and_however_they_are_written(forged):
    with pytest.raises(PdfError) as raised:
        build_html(note(f"Texto {forged} más."), RUN)
    assert raised.value.code == "reserved_marker"


def test_inline_code_made_of_three_backticks_is_not_a_fence():
    text = "# Acme\n\n## Resumen\n\n```x``` aquí.\n\n## Informe\n\ncuerpo\n"
    summary, report = split_summary(text)
    assert "```x```" in summary and report.startswith("## Informe")


def test_a_fence_is_closed_only_by_its_own_kind_bare_and_at_most_three_spaces_in():
    def split(*lines):
        return split_summary("## Resumen\n\n" + "\n".join(lines) + "\n\nfin\n\n## Informe\n\ncuerpo\n")

    for fence_lines in (
            ("```", "~~~", "## dentro", "```"),            # tildes do not close backticks
            ("```", "```python", "## dentro", "```"),      # a closing fence has no info string
            ("```", "    ```", "## dentro", "```")):       # four spaces in is code, not a fence
        summary, report = split(*fence_lines)
        assert "## dentro" in summary and report.startswith("## Informe"), fence_lines
    summary, report = split("    ```", "## fuera")  # four spaces in does not open one either
    assert report.startswith("## fuera")


def test_css_strings_lose_every_line_end():
    from valor.pdfreport import css_string
    assert css_string("A\rB\fC\nD") == '"A B C D"'


def test_a_hostile_note_does_not_take_quadratic_time():
    import time

    from valor.pdfreport import strip_comments
    for hostile in ("<!-- valor-table:a -->\n" * 20000, "<!-- 5\n" * 20000):
        start = time.perf_counter()
        try:
            strip_comments(hostile)
        except PdfError:
            pass
        assert len(pieces(hostile)) <= 1
        assert time.perf_counter() - start < 5  # the quadratic version took half a minute


def _old_blocks(text):
    from test_tablesyntax import TABLE_BLOCK  # the regular expression the syntax was first written as
    return [(m.start(), m.end(), m[1]) for m in TABLE_BLOCK.finditer(text)]


def _old_strip(text):
    """The first version: regular expressions, quadratic on hostile notes, the same on any other."""
    import re
    live = list(text)
    blocks = _old_blocks(text)
    for start, end, _ in blocks:
        for i in range(start, end):
            live[i] = " "
    blanked = "".join(live)
    comment = re.compile(r"<!--.*?-->", re.S)
    out, last = [], 0
    for c in comment.finditer(blanked):
        if any(c.start() <= s and e <= c.end() for s, e, _ in blocks):
            return "table_in_comment"
        out.append(text[last:c.start()])
        last = c.end()
    out.append(text[last:])
    if "<!--" in comment.sub("", blanked):
        return "unclosed_comment"
    return "".join(out)


def test_the_linear_scanners_give_what_the_regular_expressions_gave():
    import random

    from valor.pdfreport import strip_comments
    rng = random.Random(20261024)
    tokens = ["<!--", "-->", "\n", "\n", "<!-- valor-table:a -->", "<!-- /valor-table:a -->",
              "<!-- valor-table:b -->", "<!-- /valor-table:b -->", "<!-- valor-table:ab -->", "x", " ",
              "<!---->", "<!--valor:x-->", "<!--/valor-->", "<!--->", "<!", "--", "-->", "->"]
    for _ in range(4000):
        text = "".join(rng.choice(tokens) for _ in range(rng.randrange(0, 26)))
        assert [(p.kind, p.name, p.text) for p in pieces(text)] == _expected_pieces(text), text
        try:
            got = strip_comments(text)
        except PdfError as exc:
            got = exc.code
        assert got == _old_strip(text), text


def _expected_pieces(text):
    out, last = [], 0
    for start, end, name in _old_blocks(text):
        if text[last:start].strip():
            out.append(("prose", "", text[last:start]))
        out.append(("table", name, text[start:end]))
        last = end
    if text[last:].strip():
        out.append(("prose", "", text[last:]))
    return out


def test_heading_of_gives_what_the_heading_pattern_gave_and_takes_linear_time():
    import random
    import re
    import time

    from valor.pdfreport import heading_of
    old = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
    rng = random.Random(20261030)
    tokens = ["#", "##", "######", "#######", " ", "  ", "\t", "\r", "\x0b", "\u00a0", "\u3000", "a",
              "Resumen", "*", "1."]
    for _ in range(20000):
        line = "".join(rng.choice(tokens) for _ in range(rng.randrange(0, 14)))
        m = old.match(line)
        assert heading_of(line) == ((m[1], m[2]) if m else None), repr(line)
    for hostile in ("## a" + " " * 50000 + "b", "##" + "\t " * 25000, "# a" + " #" * 25000 + "x"):
        start = time.perf_counter()
        heading_of(hostile)
        assert time.perf_counter() - start < 1


def test_a_comment_cannot_close_on_the_dashes_it_opens_with():
    from valor.pdfreport import strip_comments
    assert strip_comments("Hola <!---> 55,5 M USD -->") == "Hola "


def test_removing_a_comment_cannot_make_a_new_unclosed_one():
    from valor.pdfreport import strip_comments
    with pytest.raises(PdfError) as err:
        strip_comments("Hola <!<!-- c -->-- 55,5 M USD -->")
    assert err.value.code == "unclosed_comment"


def test_a_tilde_fence_may_have_a_backtick_in_its_info_string():
    summary, report = split_summary("## Resumen\n\n~~~ a`b\n## dentro\n~~~\n\n## Informe\n\ncuerpo\n")
    assert "## dentro" in summary and report.startswith("## Informe")


def test_a_file_hash_may_break_anywhere_but_between_two_digits():
    cell = "<tr><td>15eef35d3d2b4476f049cc21273e4869580f803de8af2a367cc57050cb2f08b9</td></tr>"
    marked = pdfreport.mark_long_cells(cell)
    assert "<wbr>" in marked and "class=" not in marked
    assert marked.replace("<wbr>", "") == cell  # nothing but break points added
    assert not re.search(r"\d<wbr>\d", marked)


def test_a_break_point_is_never_written_inside_a_tag():
    h = "15eef35d3d2b4476f049cc21273e4869580f803de8af2a367cc57050cb2f08b9"
    cell = f'<tr><td><a href="https://example.com/doc/{h}">{h}</a></td></tr>'
    marked = pdfreport.mark_long_cells(cell)
    assert f'href="https://example.com/doc/{h}"' in marked and "<wbr>" in marked.split(">", 3)[-1]


def test_a_hash_does_not_stop_another_long_word_of_the_cell_from_breaking():
    h = "15eef35d3d2b4476f049cc21273e4869580f803de8af2a367cc57050cb2f08b9"
    word = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    marked = pdfreport.mark_long_cells(f"<tr><td>{h} {word}</td></tr>")
    assert 'class="long"' in marked and "<wbr>" in marked
