"""``check-pdf`` seen to reject: each failure of the spec made on purpose, and the fixed version passing."""

import re
from collections import Counter

import pymupdf
import pytest
from test_notecheck import run as engine_run
from test_pdfreport import RUN, block, note
from weasyprint.urls import URLFetcher

from valor import pdfreport
from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.pdfcheck import CHECK_FORMAT as PDF_CHECK_FORMAT
from valor.pdfcheck import check_pdf
from valor.pdfmap import read_lines
from valor.pdfreport import FONT_DIR as FONTS
from valor.pdfreport import HASH_KEY, render_pdf
from valor.report import Notes, table
from valor.tokens import SIGNS, numeric_tokens

RUN_SHA = "a" * 64


def passed(text):
    """What ``check.json`` says of a note that passed ``check-note``: the hash of the note and of the
    run, and the numbers that the note prints (counted the way ``check-note`` counts them)."""
    return {"format": CHECK_FORMAT, "ok": True, "note_sha256": note_hash(text), "run_sha256": RUN_SHA,
            "printed_numbers": printed_numbers(text), "findings": []}


def judge(pdf, check, run):
    """``check_pdf`` against the run file whose hash ``passed`` carries."""
    return check_pdf(pdf, check, run, RUN_SHA)


def verdict(text, *, printed=None, check="passed"):
    """check-pdf on the PDF of ``printed`` (the note itself unless said otherwise), against the check
    of ``text``. Returns the codes found and the whole result."""
    pdf = render_pdf(text if printed is None else printed, RUN)
    result = judge(pdf, passed(text) if check == "passed" else check, RUN)
    return [f.code for f in result.findings], result


def codes_of(pdf, text="x"):
    return [f.code for f in judge(pdf, passed(text), RUN).findings]


GOOD = note(block("a", 5), block("w", 6, columns=10), block("b", 5), "Texto final.")


def test_a_report_made_from_the_checked_note_passes_and_the_result_says_where_everything_is():
    codes, result = verdict(GOOD)
    assert codes == [] and result.ok and result.as_json()["format"] == PDF_CHECK_FORMAT
    assert result.summary_pages == [1, 1] and result.report_start == 2
    assert set(result.tables) == {"a", "w", "b"} and all(a == b for a, b in result.tables.values())
    assert result.fonts_embedded and result.note_sha256 == note_hash(GOOD)
    assert result.tables["w"][0] in result.landscape_pages and result.pages >= 3


# ---- the failures of the spec's list ----------------------------------------------------------


@pytest.fixture
def tables_may_split(monkeypatch):
    plain = pdfreport.stylesheet
    monkeypatch.setattr(pdfreport, "stylesheet",
                        lambda run, date: plain(run, date).replace("break-inside: avoid; margin", "margin"))


def test_a_table_that_straddles_a_page_break_is_found_and_the_fixed_version_passes(tables_may_split,
                                                                                    monkeypatch):
    text = note(block("a", 30), block("b", 30))
    codes, result = verdict(text)
    # the header of a table that goes on to the next page is repeated there, and its years are printed twice
    assert codes == ["table_split", "pdf_number_unowned", "pdf_number_unowned"]
    finding = result.findings[0]
    assert finding.table == "b" and result.tables["b"][0] != result.tables["b"][1]
    monkeypatch.undo()  # the stylesheet of the engine: the tables move whole
    assert verdict(text)[0] == []


def longest_summary_that_fits(low=5, high=300):
    """The most one-line paragraphs a summary can have and still end on page 2, by search."""
    def fits(n):
        return verdict(note("Informe.", summary="\n\n".join(f"Línea {i} del resumen." for i in range(n))))[1]
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if fits(middle).summary_pages[1] <= 2 else (low, middle)
    return low


def test_a_summary_one_line_too_long_is_found_and_one_line_shorter_passes():
    n = longest_summary_that_fits()
    def with_lines(count):
        return note("Informe.", summary="\n\n".join(f"Línea {i} del resumen." for i in range(count)))
    assert verdict(with_lines(n))[0] == []
    codes, result = verdict(with_lines(n + 1))
    # the line that no longer fits can leave only the end marker of the summary on page 3, and then that
    # page is found blank besides
    assert codes[0] == "summary_too_long" and set(codes) <= {"summary_too_long", "blank_page"}
    assert result.summary_pages == [1, 3]
    assert result.report_start == 4 and result.findings[0].page == 3


def test_a_ten_year_table_printed_in_portrait_is_found_and_in_landscape_passes(monkeypatch):
    wide = block("w", 12, columns=11)
    text, run = note(wide), {**RUN, "tables": {"w": wide}}
    assert judge(render_pdf(text, run), passed(text), run).ok
    monkeypatch.setattr(pdfreport, "needs_landscape", lambda block: False)  # the renderer forgets it
    result = judge(render_pdf(text, run), passed(text), run)
    (finding,) = [f for f in result.findings if f.code == "wide_table_in_portrait"]
    assert finding.table == "w" and finding.page == result.tables["w"][0] not in result.landscape_pages


@pytest.mark.parametrize("columns, flagged", [(8, True), (7, False)])
def test_a_table_is_wide_from_eight_columns_on(monkeypatch, columns, flagged):
    table = block("t", 6, columns=columns)
    text, run = note(table), {**RUN, "tables": {"t": table}}
    monkeypatch.setattr(pdfreport, "needs_landscape", lambda block: False)
    codes = [f.code for f in judge(render_pdf(text, run), passed(text), run).findings]
    assert ("wide_table_in_portrait" in codes) is flagged


def test_a_check_made_against_another_run_file_is_found():
    pdf = render_pdf(GOOD, RUN)
    assert check_pdf(pdf, passed(GOOD), RUN, RUN_SHA).ok
    assert [f.code for f in check_pdf(pdf, passed(GOOD), RUN, "b" * 64).findings] \
        == ["run_changed_since_check"]
    unsaid = {key: value for key, value in passed(GOOD).items() if key != "run_sha256"}
    assert [f.code for f in check_pdf(pdf, unsaid, RUN, RUN_SHA).findings] \
        == ["run_changed_since_check"]  # a check that does not say which run it saw
    with pytest.raises(TypeError):  # the hash of the run is not optional: nothing fails open
        check_pdf(pdf, passed(GOOD), RUN)


def test_a_pdf_made_from_another_note_than_the_checked_one_is_found():
    other = GOOD.replace("Texto final.", "Texto final, cambiado.")
    codes, result = verdict(GOOD, printed=other)
    assert codes == ["note_hash_differs"] and result.note_sha256 == note_hash(other)
    assert verdict(GOOD)[0] == []


# ---- the second door: the numbers of the page ---------------------------------------------------

PROSE = """Un párrafo con **FY2023**, _p. 7_ y `10-K`, y una nota [3]. Ver https://example.com/a/12345 y el
[enlace](https://example.com/p/678).

> Una cita: nada de 99.

- Primero: 2024.
- Segundo: 15 de marzo.

1. Uno
2. Dos
3. Tres

### 3. Riesgos

| Autor | Línea |
| --- | --- |
| Equipo | un margen de -45 % y 3\\.5 |
"""


def test_ordinary_markdown_is_not_a_false_positive():
    assert verdict(note(PROSE))[0] == []


def test_a_number_printed_more_often_than_the_check_counted_it_is_found_once_per_number():
    text = note("Margen 45 % y de nuevo 45 %; también 77 y 77 y 77.")
    assert verdict(text)[0] == []
    short = {**passed(text), "printed_numbers": {"45": 1, "77": 3}}
    codes, result = verdict(text, check=short)
    assert codes == ["pdf_number_unowned"] and "'45'" in result.findings[0].message
    assert result.findings[0].page == 2  # the report starts on a fresh page
    none = {**passed(text), "printed_numbers": {}}
    assert verdict(text, check=none)[0] == ["pdf_number_unowned"] * 2
    # the sign is not part of the key: a minus comes out of the page glued to a word or apart from it
    signed = note("Margen -45 % y 45 %.")
    assert verdict(signed, check={**passed(signed), "printed_numbers": {"45": 2}})[0] == []


def test_the_footer_and_the_legend_are_not_numbers_of_the_note():
    codes, result = verdict(note("Sin ninguna cifra."))
    assert codes == [] and result.ok


def test_a_check_that_does_not_count_the_printed_numbers_is_not_a_check():
    old = {key: value for key, value in passed(GOOD).items() if key != "printed_numbers"}
    assert verdict(GOOD, check=old)[0] == ["note_not_checked"]
    assert verdict(GOOD, check={**old, "printed_numbers": []})[0] == ["note_not_checked"]


ENGINE = {**engine_run(), "company": "Acme Corp", "ticker": "ACM"}


def engine_note(source):
    """A note as the engine leaves it: the references resolved into anchors, the tables pasted in."""
    return render_note(note(source), ENGINE).text


def legacy_numbers(text):
    """The numbers a checker that reads the note its own way counts: the comments nest (an outer one
    hides the inner ones), the entities and the pictures are text. The second door exists for the day a
    checker reads like this and the printer does not."""
    plain = text
    while (cut := re.sub(r"<!--(?:(?!<!--).)*?-->", "", plain, flags=re.S)) != plain:
        plain = cut
    plain = re.sub(r"<!-- /?valor-table:[a-z0-9_]+ -->", "", plain)
    counts = Counter(t.text.lstrip(SIGNS) for t in numeric_tokens(plain))
    return dict(sorted(counts.items()))


def lax_printer(monkeypatch, *, pictures=False):
    """A printer that decodes entities (and draws pictures if asked): the renderer as it was before it
    was hardened, which is what the second door has to catch if it ever loosens again."""
    from markdown_it import MarkdownIt

    def lax():
        md = MarkdownIt("commonmark", {"html": False}).enable("table")
        return md if pictures else md.disable("image")

    monkeypatch.setattr(pdfreport, "_md", lax)


def whole_chain(text, *, blind=False):
    """What ``check-note`` says of ``text`` and what ``check-pdf`` says of its PDF, given that answer.
    ``blind``: the check is the one of a checker that reads the note otherwise (``legacy_numbers``) and
    finds nothing wrong."""
    checked = check_note(text, ENGINE)
    saved = {**checked.as_dict(), "run_sha256": RUN_SHA}
    if blind:
        saved = {**saved, "ok": True, "findings": [], "printed_numbers": legacy_numbers(text)}
    return checked, judge(render_pdf(text, ENGINE), saved, ENGINE)


def unowned_by(result):
    """The numbers that the findings of ``pdf_number_unowned`` name, and nothing else found."""
    assert {f.code for f in result.findings} == {"pdf_number_unowned"}
    return sorted(f.message.split("'")[1] for f in result.findings)


MISREAD = [
    # (what the author writes, what an honest check-note says of it, what the PDF prints that nobody read)
    ("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", {"comment_nested"}, ["120,0", "87,3"]),
    ("El ROCE medio fue &#x34;&#x32;,7 % [externa, no verificada: https://example.com/x].\n",
     {"entity_not_allowed"}, ["42,7"]),
]


@pytest.mark.parametrize("source, honest, unowned", MISREAD)
def test_what_check_note_misread_is_stopped_at_the_pdf_even_when_check_note_is_blind(
        monkeypatch, source, honest, unowned):
    lax_printer(monkeypatch)
    text = engine_note(source)
    assert honest <= {f.code for f in check_note(text, ENGINE).findings}  # as it is, it refuses the note
    _, result = whole_chain(text, blind=True)  # blind, it lets the note through...
    assert unowned_by(result) == unowned  # ...and the page gives the numbers away


AGREED = [
    "Cuota 1<!-- x -->2 % [externa, no verificada: https://example.com/x].\n",  # digits split by a comment
    "1. Uno\n1. Dos\n1. Tres\n",  # a list that numbers all its items 1. is printed 1. 2. 3.
]


@pytest.mark.parametrize("source", AGREED)
def test_what_the_printer_reads_in_its_own_way_is_counted_alike_by_check_note(source):
    checked, result = whole_chain(engine_note(source))
    assert checked.ok and result.ok, [f.message for f in result.findings]


def test_a_picture_is_found_in_the_pdf_even_when_check_note_let_it_through(monkeypatch, tmp_path):
    folder = tmp_path / "base"  # the renderer resolves a relative address against its fonts folder
    folder.mkdir()
    for font in FONTS.iterdir():
        (folder / font.name).symlink_to(font)
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20))
    pixels.clear_with(180)
    pixels.save(str(folder / "grafico.png"))
    monkeypatch.setattr(pdfreport, "FONT_DIR", folder)
    lax_printer(monkeypatch, pictures=True)
    monkeypatch.setattr(pdfreport, "url_fetcher", lambda: URLFetcher(allowed_protocols=("file",)))
    text = engine_note("![gráfico](grafico.png)\n")
    assert "image_not_allowed" in {f.code for f in check_note(text, ENGINE).findings}
    _, result = whole_chain(text, blind=True)
    (found,) = [f for f in result.findings if f.code == "pdf_image_found"]
    assert found.page == 2 and not result.ok


# ---- the rest of the rules --------------------------------------------------------------------


def test_with_no_check_or_a_failed_one_nothing_is_delivered():
    assert verdict(GOOD, check=None)[0] == ["note_not_checked"]
    failed = {**passed(GOOD), "ok": False}
    assert verdict(GOOD, check=failed)[0] == ["note_not_checked"]
    assert verdict(GOOD, check={"ok": True})[0] == ["note_not_checked"]


def synthetic(pages, *, core=False, note_text=None):
    """A PDF with the given text lines per page: (text, size, bold, x, y). For what the renderer will
    not do by itself. The text is in DejaVu (embedded, and it has the glyphs of the markers); with
    ``core`` it is in Helvetica, one of the fonts a PDF does not embed."""
    doc = pymupdf.open()
    for lines in pages:
        page = doc.new_page()
        page.insert_font("dj", str(FONTS / "DejaVuSans.ttf"))
        page.insert_font("djb", str(FONTS / "DejaVuSans-Bold.ttf"))
        for text, size, bold, x, y in lines:
            name = ("hebo" if bold else "helv") if core else ("djb" if bold else "dj")
            page.insert_text((x, y), text, fontsize=size, fontname=name)
    if note_text is not None:  # as render-pdf leaves it: the hash of the note in the keywords
        doc.set_metadata({"keywords": f"{HASH_KEY}{note_hash(note_text)}"})
    return doc.tobytes()


BODY = ("Texto del cuerpo.", 9, False, 60, 100)
FOOT = ("pie", 7.5, False, 60, 820)
MARKS = [("⟦S:summary:start⟧", 0.1, False, 60, 70), ("⟦S:summary:end⟧", 0.1, False, 60, 71),
         ("⟦S:report:start⟧", 0.1, False, 60, 72)]


def test_the_lines_read_from_a_report_are_the_visible_ones():
    sizes, lines = read_lines(render_pdf(GOOD, RUN))
    assert len(sizes) == max(line.page for line in lines) and all(line.size > 5 for line in lines)
    assert not [line for line in lines if "⟦" in line.text]
    assert {"Acme Corp (ACM)", "Resumen corto de la empresa."} <= {line.text for line in lines}


def test_two_cells_of_a_row_are_not_run_together():
    """PyMuPDF puts the next cell on the line of the last one, and a blank span between them: if that
    were dropped, the end of one registry number and the start of the next would read as one number."""
    row = ["Depreciation and amortisation (combined), as first reported", "2017", "8.200,0 ✓", "10.157,0 ✓R",
           "0000320193-17-000070", "0000320193-19-000119"]
    header = ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"]
    text = note(table("t", "Cifras", header, [row], Notes()))
    _, lines = read_lines(render_pdf(text, RUN))
    assert any(line.text.endswith("✓R 0000320193-17-000070 0000320193-19-000119") for line in lines)
    assert verdict(text)[0] == []


@pytest.mark.parametrize("last", ["959800WGUAJ7RBWZRY77-2024-12-31-ESEF-ES-0", "—"])
def test_a_report_the_run_has_no_name_for_fits_in_its_column(last):
    """A report whose file could not be stored is not in ``documents``, so the table prints its whole id."""
    first = "959800WGUAJ7RBWZRY77-2023-12-31-ESEF-ES-0"
    row = ["Total pasivo y patrimonio neto de la sociedad", "2023", "8.200,0 ✓", "10.157,0 ✓R", first, last]
    header = ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"]
    text = note(table("restatements", "Cifras", header, [row], Notes()))
    assert verdict(text)[0] == []
    page = pymupdf.open(stream=render_pdf(text, RUN))[1]
    one = max(r.x1 for r in page.search_for("959800WGUAJ7RBWZRY77-2023"))
    two = min(r.x0 for r in page.search_for("Reexpresado en"))
    assert one <= two


def test_text_outside_the_margins_is_found():
    codes = codes_of(synthetic([[BODY, ("Se sale por la derecha.", 9, False, 540, 200), FOOT]]))
    assert codes.count("text_outside_margins") == 1
    codes = codes_of(synthetic([[BODY, ("Se sale por abajo.", 9, False, 60, 805), FOOT]]))
    assert "text_outside_margins" in codes
    codes = codes_of(synthetic([[BODY, ("Se sale por la izquierda.", 9, False, 20, 200), FOOT]]))
    assert "text_outside_margins" in codes
    assert "text_outside_margins" not in codes_of(synthetic([[BODY, ("Dentro.", 9, False, 52, 200), FOOT]]))


def test_a_blank_page_is_found():
    codes = codes_of(synthetic([[BODY, FOOT], [FOOT], [BODY, FOOT]]))
    assert codes.count("blank_page") == 1


def test_a_heading_as_the_last_line_of_a_page_is_found_and_text_after_it_fixes_it():
    heading = ("Un encabezado", 13, True, 60, 700)
    assert "heading_ends_page" in codes_of(synthetic([[BODY, heading, FOOT]]))
    after = ("Y su texto.", 9, False, 60, 720)
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, heading, after, FOOT]]))
    caption = ("Cuenta de resultados", 9, True, 60, 700)  # a table caption is not a heading
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, caption, FOOT]]))
    big = ("1.234", 13, False, 60, 700)  # large but not bold: a figure, not a heading
    assert "heading_ends_page" not in codes_of(synthetic([[BODY, big, FOOT]]))
    smallest = ("Un encabezado menor", 9.5, True, 60, 700)  # the size of an h4
    assert "heading_ends_page" in codes_of(synthetic([[BODY, smallest, FOOT]]))


def test_a_font_that_is_not_embedded_is_found():
    assert "fonts_not_embedded" in codes_of(synthetic([[BODY, FOOT]], core=True))
    assert "fonts_not_embedded" not in codes_of(synthetic([[BODY, FOOT]]))


def test_a_pdf_that_the_renderer_did_not_make_has_no_summary_and_no_note():
    codes = codes_of(synthetic([[BODY, FOOT]]))
    assert {"summary_missing", "report_missing", "pdf_without_note_hash"} <= set(codes)


def test_a_summary_that_does_not_start_on_page_one_or_shares_its_page_with_the_report_is_found():
    first = [[BODY, FOOT], [MARKS[0], MARKS[1], BODY, FOOT]]
    assert "summary_not_first_page" in codes_of(synthetic(first))
    shared = [[MARKS[0], MARKS[1], MARKS[2], BODY, FOOT]]
    assert "report_not_on_fresh_page" in codes_of(synthetic(shared))


def test_a_table_with_one_marker_missing_is_a_finding_not_a_crash():
    start = ("⟦T:lost:start⟧", 0.1, False, 60, 90)
    (finding,) = [f for f in judge(synthetic([[start, BODY, FOOT]]), passed("x"), RUN).findings
                  if f.code == "table_anchor_missing"]
    assert finding.table == "lost" and finding.page == 1


def test_the_footer_must_name_the_company_the_date_and_the_page():
    codes, _ = verdict(GOOD)
    assert "footer_wrong" not in codes
    pdf = render_pdf(GOOD, {**RUN, "company": "Otra SA"})
    assert "footer_wrong" in [f.code for f in judge(pdf, passed(GOOD), RUN).findings]
    pdf = render_pdf(GOOD, {**RUN, "as_of": "2020-01-01"})
    assert "footer_wrong" in [f.code for f in judge(pdf, passed(GOOD), RUN).findings]


def test_the_page_number_of_the_footer_must_be_the_page_and_the_total():
    def footer(page, total):
        return [("Acme Corp (ACM)", 7.5, False, 50, 820), ("datos a 2026-10-22", 7.5, False, 260, 820),
                (f"pág. {page} de {total}", 7.5, False, 500, 820)]
    assert "footer_wrong" not in codes_of(synthetic([[BODY, *footer(1, 2)], [BODY, *footer(2, 2)]]))
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(1, 2)], [BODY, *footer(1, 2)]]))
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(1, 3)], [BODY, *footer(2, 3)]]))
    # "pág. 1 de 2" is inside "pág. 1 de 20" and "pág. 11 de 2": the numbers must be whole
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(1, 20)], [BODY, *footer(2, 20)]]))
    assert "footer_wrong" in codes_of(synthetic([[BODY, *footer(11, 2)], [BODY, *footer(12, 2)]]))


IBM = "INTERNATIONAL BUSINESS MACHINES CORPORATION"
LONG_NAME = "THE VERY LONG AND EXTRAORDINARILY DIVERSIFIED INTERNATIONAL HOLDINGS COMPANY OF AMERICA INC"
HYPHENATED = "CONSOLIDATED TRANSCONTINENTAL-PHARMACEUTICAL-BIOTECHNOLOGICAL-MANUFACTURING CORPORATION"
AGED = "- Precio: 12,32 EUR, cotización del 2024-03-29 (de hace 7 días; ha habido sesiones después)"
SLASHED = "THE CONSOLIDATED TRANSCONTINENTAL/PHARMACEUTICAL/BIOTECHNOLOGICAL/MANUFACTURING CORP"
SMALL = note(block("a", 3), block("w", 3, columns=10))  # a portrait page and a landscape one


def footer_findings(printed_as, judged_as):
    """The pages whose footer ``check-pdf`` refuses, of a report printed for one run and judged by another."""
    result = judge(render_pdf(SMALL, printed_as), passed(SMALL), judged_as)
    assert result.landscape_pages and result.pages >= 3
    return [f.page for f in result.findings if f.code == "footer_wrong"], result.pages


@pytest.mark.parametrize("tables", [{}, {"market": AGED}], ids=["one_date", "price_date_too"])
@pytest.mark.parametrize("company", ["Acme Corp", IBM, LONG_NAME, HYPHENATED, SLASHED],
                         ids=["fits", "ibm", "long", "hyphenated", "slashed"])
def test_a_footer_whose_boxes_wrap_is_read_box_by_box(company, tables):
    run = {**RUN, "company": company, "tables": tables}
    assert footer_findings(run, run)[0] == []


@pytest.mark.parametrize("wrong", [
    {"company": LONG_NAME.removesuffix(" OF AMERICA INC")}, {"company": LONG_NAME.removesuffix(" INC")},
    {"company": LONG_NAME.replace("DIVERSIFIED", "CONCENTRATED")}, {"company": IBM},
    {"as_of": "2026-10-21"}], ids=["last_words", "last_word", "another_word", "another_company", "date"])
def test_a_wrapped_footer_that_says_something_else_is_still_found_on_every_page(wrong):
    run = {**RUN, "company": LONG_NAME, "tables": {"market": AGED}}
    bad, pages = footer_findings({**run, **wrong}, run)
    assert bad == list(range(1, pages + 1))


def test_the_page_number_is_still_checked_under_a_name_that_wraps():
    def page(number, shown):
        return [BODY, ("Acme Holdings of the", 7.5, False, 50, 812), ("Americas (ACM)", 7.5, False, 50, 821),
                ("datos a", 7.5, False, 270, 812), ("2026-10-22", 7.5, False, 262, 821),
                (f"pág. {shown} de 2", 7.5, False, 500, 816)]
    run = {**RUN, "company": "Acme Holdings of the Americas"}

    def pages_refused(*shown):
        pdf = synthetic([page(i, n) for i, n in enumerate(shown, start=1)])
        return [f.page for f in judge(pdf, passed("x"), run).findings if f.code == "footer_wrong"]

    assert pages_refused(1, 2) == []
    assert pages_refused(1, 1) == [2]


def test_the_legend_of_the_marks_must_be_on_the_summary_pages(monkeypatch):
    monkeypatch.setattr(pdfreport, "legend_html", lambda: "")
    assert "legend_missing" in verdict(GOOD)[0]


def test_a_line_that_only_says_marcas_is_not_the_legend(monkeypatch):
    monkeypatch.setattr(pdfreport, "legend_html", lambda: f"<p>{pdfreport.LEGEND_TITLE} Ninguna.</p>")
    assert "legend_missing" in verdict(GOOD)[0]


# ---- the markers are trusted only as the renderer writes them (m-7), the paged tables (compare) ------


def test_a_marker_written_in_the_text_of_a_page_anchors_nothing_and_its_digits_are_counted():
    forged = [("⟦S:summary:start⟧", 9, False, 60, 70), ("⟦S:summary:end⟧", 9, False, 60, 80),
              ("⟦S:report:start⟧", 9, False, 60, 90), ("⟦T:77:start⟧", 9, False, 60, 100), FOOT]
    result = judge(synthetic([forged], note_text="x"), passed("x"), RUN)
    codes = [f.code for f in result.findings]
    assert {"summary_missing", "report_missing"} <= set(codes) and result.summary_pages is None
    assert "table_anchor_missing" not in codes and result.tables == {}
    unowned = [f for f in result.findings if f.code == "pdf_number_unowned"]
    assert [f.message.split("'")[1] for f in unowned] == ["77"]
    # the same text at the size of the markers, with more than a marker in it, is page text too
    mixed = [("⟦S:summary:start⟧ 55", 0.1, False, 60, 70), BODY, FOOT]
    assert "summary_missing" in codes_of(synthetic([mixed]))


def test_the_digits_of_the_markers_the_renderer_writes_are_not_page_numbers():
    text = note(block("t2024", 5), block("w9", 6, columns=10))
    codes, result = verdict(text)
    assert codes == [] and set(result.tables) == {"t2024", "w9"}


def test_a_table_the_renderer_pages_is_matched_to_the_table_of_the_run_by_its_base_name(monkeypatch):
    wide = block("compare_1", 6, columns=10)
    monkeypatch.setattr(pdfreport, "needs_landscape", lambda block: False)  # the renderer forgets it
    text = note(wide)
    for key in ("compare_1", "compare"):  # the run keeps the part under its own name, or only its base
        run = {**RUN, "tables": {key: wide}}
        found = [f for f in judge(render_pdf(text, run), passed(text), run).findings
                 if f.code == "wide_table_in_portrait"]
        assert [f.table for f in found] == ["compare_1"], key


def test_a_code_line_wider_than_the_page_is_refused_and_never_passed():
    """``check-note`` counts every digit of a code line and the page clips what does not fit, even in the
    middle of a number: the overcount of the check is never reported, but the overflow is, and so is the
    half number the clip can leave (both on the safe side: they fail, they never pass)."""
    long = " ".join(str(1000 + i) for i in range(60))
    codes, result = verdict(note(f"```\n{long}\n```"))
    assert codes[0] == "text_outside_margins" and result.findings[0].page == 2
    assert set(codes) <= {"text_outside_margins", "pdf_number_unowned"}
    short = " ".join(str(1000 + i) for i in range(6))
    assert verdict(note(f"```\n{short}\n```"))[0] == []


def test_tiny_text_that_is_not_a_marker_is_page_text_and_its_digits_are_counted():
    hidden = [BODY, ("cifra escondida 88", 0.1, False, 60, 120), FOOT]
    result = judge(synthetic([hidden], note_text="x"), passed("x"), RUN)
    unowned = [f.message.split("'")[1] for f in result.findings if f.code == "pdf_number_unowned"]
    assert unowned == ["88"]


# ---- the digits of the marks legend are the engine's own, not the note's (Plan 6, Task 12) -------------


def test_the_digit_of_the_pdf_mark_in_the_legend_is_no_number_of_the_note():
    from valor.marks import LEGEND_ES
    from valor.pdfcheck import LEGEND_LINE, _legend_lines
    from valor.pdfmap import Line

    assert "P¹" in LEGEND_ES  # its ¹ reads as the number 1 to the tokenizer of check-note
    words = LEGEND_LINE.split(" ")
    half = len(words) // 2
    rows = [" ".join(words[:half]), " ".join(words[half:])]  # the legend, wrapped in two lines
    lines = [Line(1, 50.0, 100.0 + 10 * k, 500.0, 108.0 + 10 * k, 7.0, False, text)
             for k, text in enumerate(rows)]
    lines.append(Line(1, 50.0, 300.0, 500.0, 310.0, 9.0, False, "Una cifra 12 del resumen"))
    assert _legend_lines(lines, [(595.0, 842.0)]) == {0, 1}  # the two lines of the legend, nothing else
    assert _legend_lines(lines[:1] + lines[2:], [(595.0, 842.0)]) == set()  # half a legend is no legend


def test_a_document_hash_in_the_sources_table_breaks_instead_of_leaving_the_margin():
    """The id of a prospectus is the 64-character hash of its file: it has digits, so it was never allowed
    to break, and it pushed the last columns of the sources table out of the right margin. Several ids, so
    that a break between two digits (half a number on the page) would show up too."""
    import random

    from valor.report import sources_tables

    rng = random.Random(7)
    documents = [{"id": "15eef35d3d2b4476f049cc21273e4869580f803de8af2a367cc57050cb2f08b9",
                  "kind": "pdf_report", "url": None, "filed": "2023-12-15"}]
    documents += [{"id": "".join(rng.choice("0123456789abcdef") for _ in range(64)),
                   "kind": "pdf_report", "url": None, "filed": "2023-12-15"} for _ in range(8)]
    tables = sources_tables(documents, [])
    codes, result = verdict(note(tables["sources"]))
    assert codes == [] and result.ok


def test_a_second_page_that_holds_a_few_lines_of_the_summary_is_warned_and_does_not_fail():
    def with_lines(count):
        return note("Informe.", summary="\n\n".join(f"Línea {i} del resumen." for i in range(count)))
    low, high = 5, 300  # the most lines that end on page 1
    while high - low > 1:
        middle = (low + high) // 2
        low, high = (middle, high) if verdict(with_lines(middle))[1].summary_pages[1] == 1 else (low, middle)
    codes, result = verdict(with_lines(low + 3))
    assert codes == [] and result.ok and result.summary_pages == [1, 2]
    (warning,) = result.as_json()["warnings"]
    assert (warning["code"], warning["page"]) == ("summary_page_two_sparse", 2)
    assert verdict(with_lines(low))[1].as_json()["warnings"] == []
    assert verdict(GOOD)[1].warnings == []  # a short summary on page 1
    assert verdict(with_lines(longest_summary_that_fits()))[1].as_json()["warnings"] == []
