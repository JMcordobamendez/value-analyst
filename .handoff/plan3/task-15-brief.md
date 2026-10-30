### Task 15: `valor check-pdf`: el PDF visto rechazar lo que la spec enumera

Es la verificación determinista del PDF (spec, «PDF report», `valor check-pdf`) y los cuatro fallos sembrados de la sección de pruebas: una tabla a caballo entre dos páginas, un resumen una línea más largo que dos páginas, una tabla de diez años en vertical y un PDF de una nota con otro hash. Cada uno se rechaza y la versión arreglada pasa.

Decisiones fuera de la spec:

1. **Reglas y códigos.** La spec enumera las comprobaciones; aquí cada una tiene un código estable que el skill puede ramificar: `note_not_checked`, `pdf_without_note_hash`, `note_hash_differs`, `run_changed_since_check`, `summary_missing`, `summary_not_first_page`, `summary_too_long`, `report_missing`, `report_not_on_fresh_page`, `legend_missing`, `table_split`, `table_anchor_missing`, `wide_table_in_portrait`, `fonts_not_embedded`, `text_outside_margins`, `blank_page`, `heading_ends_page`, `footer_wrong`. Un marcador que falta es un hallazgo, no una excepción (la decisión 0004 avisaba de `KeyError` y `ValueError`). `run_changed_since_check` es el de la corrida: el hash de `<stem>.json` tal como está ahora tiene que ser el que `check-note` guardó (`run_sha256`); si se volvió a escribir la corrida o se registró una instantánea después de comprobar la nota, el PDF puede citar lo que la comprobación no vio.
2. **`wide_table_in_portrait` usa el texto de la tabla en la corrida.** WeasyPrint no desborda una tabla de diez años en vertical: la comprime y parte las celdas en dos líneas, y el resultado cabe en la página. No hay un desbordamiento que medir; lo que sí se sabe es cuántas columnas tiene la tabla, porque `run.tables` guarda su texto. Por eso `check-pdf` recibe la corrida, y por eso la regla es: una tabla de 8 columnas o más (`WIDE_COLUMNS`, importado por nombre en el comprobador, de modo que un renderizador que lo cambie no engaña a quien lo vigila) debe empezar en una página apaisada.
3. **El pie se comprueba.** La spec pide compañía, fecha y número de página en el pie; `footer_wrong` dice qué página no lo cumple. El pie se reconoce por su tamaño (7,5 pt, que ningún otro texto del informe usa) y por estar en el margen inferior.
4. **Un encabezado es una línea en negrita de 9,5 pt o más** (`HEADING_PT`, el h4); los pies de tabla y los títulos de tabla (9 pt) no lo son. El «último renglón» de la página es el de más abajo, sin contar el pie ni los marcadores.
5. **Los márgenes se miden contra los del propio CSS** (`MARGIN_MM`, compartidos con el renderizador) con una tolerancia de 1 pt. El cuerpo del documento tiene 6 pt de margen propio dentro de la página: un desbordamiento real pasa de esa tolerancia de sobra.
6. **El resultado se guarda siempre** en `<informe>.pdfcheck.json` (con el mapa de tablas a páginas, las páginas apaisadas, el resumen, el hash) y el código de salida es 1 si hay algún hallazgo, como `check-note`. La spec dice `<report>.pdfcheck.json`; se toma el nombre del PDF sin la extensión, igual que `<stem>.check.json`.
7. **Un fichero que no es un PDF** (o uno que PyMuPDF no puede abrir) es el error `pdf_unreadable`; uno que falta, `io`. Un PDF recortado que PyMuPDF logra reparar se juzga como cualquier otro, y falla por lo que le falte.
8. **El resultado del `check-note` de la corrida es parte de la entrada.** Si `<stem>.check.json` no existe o dice `ok: false`, es `note_not_checked` en el propio informe de `check-pdf`, no un error aparte: el skill recibe una sola lista de lo que impide entregar.
9. **La segunda puerta: los números de la página.** `check-note` y la impresora leen la nota por separado (uno con sus expresiones regulares, la otra con Markdown), y cada vez que se ha encontrado un hueco ha sido una diferencia entre las dos lecturas: un comentario que abre antes de un ancla, una entidad, una imagen. `check-pdf` ya no se fía de que no haya más: lee el texto del PDF, lo separa en números con el mismo tokenizador que `check-note` y exige que **cada número que la página imprime, tantas veces como lo imprime, esté en `printed_numbers`** del `check.json` (`pdf_number_unowned`, con la página). `printed_numbers` lo calcula `check-note` **a partir de la nota y de la corrida, nunca del PDF**: los números de la nota sin los comentarios que él mismo da por ocultos y sin las etiquetas de ancla y de tabla, con los escapes de Markdown deshechos y contados por sus dígitos (el signo puede salir de la página pegado a la palabra o separado de ella). No cuenta el pie. Cubre los números del motor (tablas y anclas, que están en la nota), los de las referencias, los de la plantilla, los de dentro de una cita verificada y los de un marcador externo, porque todos están escritos en la nota. Un `check.json` sin ese campo (de un `check-note` anterior) es `note_not_checked`. Además, `pdf_image_found` si alguna página lleva una imagen: sus cifras no se leen del texto.
10. **Residuos conocidos de esa puerta, todos del lado seguro (fallan, no pasan).** Una lista ordenada que numera todos sus elementos con `1.` se imprime como 1., 2., 3.: la página tiene números que la nota no escribió y `check-pdf` lo dice (hay que numerar la lista). Una celda tan estrecha que parta una cifra a medias (`overflow-wrap: anywhere`) da una cifra sin dueño. Y un hueco que no es de esta puerta: ni `check-note` ni `check-pdf` pueden saber si la nota usa bien un número que sí está en ella (eso es la regla de la fuente, de `check-note`).
11. **`check_pdf` exige el hash de la corrida y `check-pdf` guarda el hash del PDF.** Quien use `check_pdf` como biblioteca sin pasar `run_sha256` fallaba abierto; ahora es obligatorio. `pdf_sha256` en el `.pdfcheck.json` dice de qué PDF es el veredicto, y `render-pdf` borra el veredicto anterior al imprimir (Task 14), de modo que un `.pdfcheck.json` que sobrevive es siempre de un PDF que existe.

**Files:**
- Create: `src/valor/pdfcheck.py`, `tests/test_pdfcheck.py`, `tests/test_check_pdf_cli.py`
- Modify: `src/valor/pdfreport.py` (constantes compartidas), `src/valor/pdfmap.py` (`Line`, `read_lines`), `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notecheck.printed_numbers` (en las pruebas) y el campo `printed_numbers` del `check.json`; `tokens.numeric_tokens`; `pdfmap.read_page_map`, `PageMap`; `pdfreport.WIDE_COLUMNS`, `columns_of`, `FOOTER_PT`, `HEADING_PT`, `LEGEND_TITLE`, `MARGIN_MM`; `runfile.load_run`, `check_path`, `write_json`.
- Produces: `valor.pdfmap.Line(page, x0, y0, x1, y1, size, bold, text)` y `read_lines(pdf) -> (sizes, lines)`. `valor.pdfcheck`: `CHECK_FORMAT = "valor-pdfcheck/1"`, `SUMMARY_PAGES = 2`, `PdfCheckError(code)`, `PdfFinding(code, message, page, table)` con `as_json()`, `PdfCheck` (`findings`, `ok`, `pages`, `landscape_pages`, `summary_pages`, `report_start`, `tables`, `fonts_embedded`, `note_sha256`, `pdf_sha256`, `as_json()`), `check_pdf(pdf: bytes, check: dict | None, run: dict, run_sha256: str) -> PdfCheck` (el comando pasa el hash de la corrida; es obligatorio), y `PdfCheck.pdf_sha256`. `pdfmap.PageMap` gana `images` (las páginas con una imagen). El comando `valor check-pdf <report.pdf> <run.json>`: guarda `<report stem>.pdfcheck.json`, imprime el mismo JSON con `check` (la ruta) y sale con 1 y `error: pdf_check_failed` (más `findings`) si hay algún hallazgo; `pdf_unreadable`, `io` y `run_file` son errores sin resultado guardado.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_pdfcheck.py`:

```python
"""``check-pdf`` seen to reject: each failure of the spec made on purpose, and the fixed version passing."""

import pymupdf
import pytest
from markdown_it import MarkdownIt
from test_notecheck import TABLE
from test_notecheck import run as engine_run
from test_pdfreport import RUN, block, note

from valor import notecheck, pdfreport
from valor.notecheck import CHECK_FORMAT, check_note, note_hash, printed_numbers
from valor.notes import render_note
from valor.pdfcheck import CHECK_FORMAT as PDF_CHECK_FORMAT
from valor.pdfcheck import check_pdf
from valor.pdfmap import read_lines
from valor.pdfreport import FONT_DIR as FONTS
from valor.pdfreport import render_pdf
from valor.report import Notes, table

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
    text = note(block("a", 30), block("b", 30), block("c", 30))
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
    assert codes == ["summary_too_long"] and result.summary_pages == [1, 3]
    assert result.report_start == 4 and result.findings[0].page == 3


def test_a_ten_year_table_printed_in_portrait_is_found_and_in_landscape_passes(monkeypatch):
    wide = block("w", 12, columns=11)
    text, run = note(wide), {**RUN, "tables": {"w": wide}}
    assert judge(render_pdf(text, run), passed(text), run).ok
    monkeypatch.setattr(pdfreport, "WIDE_COLUMNS", 99)  # the renderer forgets that it is wide
    result = judge(render_pdf(text, run), passed(text), run)
    (finding,) = [f for f in result.findings if f.code == "wide_table_in_portrait"]
    assert finding.table == "w" and finding.page == result.tables["w"][0] not in result.landscape_pages


@pytest.mark.parametrize("columns, flagged", [(8, True), (7, False)])
def test_a_table_is_wide_from_eight_columns_on(monkeypatch, columns, flagged):
    table = block("t", 6, columns=columns)
    text, run = note(table), {**RUN, "tables": {"t": table}}
    monkeypatch.setattr(pdfreport, "WIDE_COLUMNS", 99)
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


def blind(monkeypatch):
    """``check-note`` blind to nested comments and to hidden markup, and a renderer that decodes
    entities and draws pictures: the two readings of the note as far apart as they can be."""
    monkeypatch.setattr(notecheck, "_nested_comments", lambda text, result: None)
    monkeypatch.setattr(notecheck, "_hidden_markup", lambda live, result: None)
    monkeypatch.setattr(pdfreport, "_md", lambda: MarkdownIt("commonmark", {"html": False}).enable("table"))


def whole_chain(text):
    """What ``check-note`` says of ``text`` and what ``check-pdf`` says of its PDF, given that answer."""
    checked = check_note(text, ENGINE)
    result = judge(render_pdf(text, ENGINE), {**checked.as_dict(), "run_sha256": RUN_SHA}, ENGINE)
    return checked, result


def unowned_by(result):
    """The numbers that the findings of ``pdf_number_unowned`` name, and nothing else found."""
    assert {f.code for f in result.findings} == {"pdf_number_unowned"}
    return sorted(f.message.split("'")[1] for f in result.findings)


MISREAD = [
    # (what the author writes, what an honest check-note says of it, what the PDF prints that nobody read)
    ("<!-- draft: {{valor:line.revenue:2023}}; ROCE del 87,3 % -->\n", {"comment_nested"}, ["120,0", "87,3"]),
    (f"<!-- borrador\n\n{TABLE}\n\ncon un ROCE del 87,3 % -->\n", {"comment_nested"},
     ["120,0", "30,0", "87,3"]),  # the table opens with the comment's end: its rows are printed
    ("El ROCE medio fue &#x34;&#x32;,7 % [externa, no verificada: https://example.com/x].\n",
     {"entity_not_allowed"}, ["42,7"]),
]


@pytest.mark.parametrize("source, honest, unowned", MISREAD)
def test_what_check_note_misread_is_stopped_at_the_pdf_even_when_check_note_is_blind(
        monkeypatch, source, honest, unowned):
    text = engine_note(source)
    assert honest <= {f.code for f in check_note(text, ENGINE).findings}  # as it is, it refuses the note
    blind(monkeypatch)
    checked, result = whole_chain(text)
    assert checked.ok  # blind, it lets the note through...
    assert unowned_by(result) == unowned  # ...and the page gives the numbers away


HONESTLY_PASSED = [
    ("Cuota 1<!-- x -->2 % [externa, no verificada: https://example.com/x].\n", ["12"]),
    ("1. Uno\n1. Dos\n1. Tres\n", ["2", "3"]),
]


@pytest.mark.parametrize("source, unowned", HONESTLY_PASSED)
def test_what_the_printer_reads_otherwise_than_check_note_is_found_with_check_note_as_it_is(source, unowned):
    checked, result = whole_chain(engine_note(source))
    assert checked.ok
    assert unowned_by(result) == unowned


def test_a_picture_is_found_in_the_pdf_even_when_check_note_let_it_through(monkeypatch, tmp_path):
    folder = tmp_path / "base"  # the renderer resolves a relative address against its fonts folder
    folder.mkdir()
    for font in FONTS.iterdir():
        (folder / font.name).symlink_to(font)
    pixels = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 40, 20))
    pixels.clear_with(180)
    pixels.save(str(folder / "grafico.png"))
    monkeypatch.setattr(pdfreport, "FONT_DIR", folder)
    text = engine_note("![gráfico](grafico.png)\n")
    assert "image_not_allowed" in {f.code for f in check_note(text, ENGINE).findings}
    blind(monkeypatch)
    checked, result = whole_chain(text)
    (found,) = [f for f in result.findings if f.code == "pdf_image_found"]
    assert checked.ok and found.page == 2 and not result.ok


# ---- the rest of the rules --------------------------------------------------------------------


def test_with_no_check_or_a_failed_one_nothing_is_delivered():
    assert verdict(GOOD, check=None)[0] == ["note_not_checked"]
    failed = {**passed(GOOD), "ok": False}
    assert verdict(GOOD, check=failed)[0] == ["note_not_checked"]
    assert verdict(GOOD, check={"ok": True})[0] == ["note_not_checked"]


def synthetic(pages, *, core=False):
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
    row = ["Depreciation and amortisation (combined)", "2017", "8.200,0 ✓", "10.157,0 ✓R",
           "0000320193-17-000070", "0000320193-19-000119"]
    header = ["Línea", "Año", "Original", "Vigente", "Informe original", "Reexpresado en"]
    text = note(table("restatements", "Cifras", header, [row], Notes()))
    _, lines = read_lines(render_pdf(text, RUN))
    assert any(line.text.endswith("✓R 0000320193-17-000070 0000320193-19-000119") for line in lines)
    assert verdict(text)[0] == []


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


def test_the_legend_of_the_marks_must_be_on_the_summary_pages(monkeypatch):
    monkeypatch.setattr(pdfreport, "legend_html", lambda: "")
    assert "legend_missing" in verdict(GOOD)[0]
```

Fichero `tests/test_check_pdf_cli.py`:

```python
"""``valor check-pdf`` on Apple: the PDF that ``render-pdf`` makes passes; each way to spoil it is refused."""

import hashlib
import json

from run_support import World
from test_render_pdf_cli import env, prepare, render

from valor.cli import main
from valor.pdfreport import render_pdf


def printed(world: World, tmp_path, capsys, text=None):
    note, run = prepare(world, tmp_path, text)
    assert render(note, run, tmp_path, capsys)[0] == 0
    return note, run, note.with_suffix(".pdf")


def check(pdf, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["check-pdf", str(pdf), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_the_report_that_render_pdf_made_passes_and_the_page_map_is_saved_beside_it(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    saved = tmp_path / "Apple (AAPL) 2026-10-22.pdfcheck.json"
    assert code == 0 and out["ok"] is True and out["check"] == str(saved) and out["findings"] == []
    assert json.loads(saved.read_text(encoding="utf-8")) == {k: v for k, v in out.items() if k != "check"}
    assert out["format"] == "valor-pdfcheck/1" and out["summary_pages"] == [1, 1] and out["report_start"] == 2
    assert set(out["tables"]) == set(aapl_world.run["order"])
    assert all(start == end for start, end in out["tables"].values())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):
        assert out["tables"][name][0] in out["landscape_pages"]
    assert not (tmp_path / "no-store").exists()


def test_the_result_names_the_pdf_it_judged(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 0 and out["pdf_sha256"] == hashlib.sha256(pdf.read_bytes()).hexdigest()


def test_a_check_that_does_not_count_the_printed_numbers_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    saved = json.loads(check_json.read_text(encoding="utf-8"))
    assert saved["printed_numbers"]  # check-note counted them
    del saved["printed_numbers"]  # a check made by a check-note that did not
    check_json.write_text(json.dumps(saved), encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and [f["code"] for f in out["findings"]] == ["note_not_checked"]


def test_a_pdf_printed_from_another_note_than_the_checked_one_is_refused_and_the_result_is_saved(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    other = note.read_text(encoding="utf-8").replace("## Informe", "## Informe\n\nUna frase añadida.")
    pdf.write_bytes(render_pdf(other, aapl_world.run))  # what the gate of render-pdf would not allow
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "pdf_check_failed"
    assert [f["code"] for f in out["findings"]] == ["note_hash_differs"]
    saved = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_run_file_changed_after_the_check_blocks_the_delivery(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = check(pdf, run, tmp_path, capsys)
    assert code == 1 and "run_changed_since_check" in [f["code"] for f in out["findings"]]


def test_with_the_note_check_failed_or_missing_no_report_is_delivered(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    check_json = tmp_path / f"{run.stem}.check.json"
    good = check_json.read_text(encoding="utf-8")
    check_json.write_text(good.replace('"ok": true', '"ok": false'), encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.unlink()
    assert check(pdf, run, tmp_path, capsys)[1]["findings"][0]["code"] == "note_not_checked"
    check_json.write_text(good, encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[0] == 0


def test_a_wide_table_the_run_says_is_wide_must_be_on_a_landscape_page(aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    portrait = tmp_path / "portrait.pdf"
    import valor.pdfreport as renderer

    wide = renderer.WIDE_COLUMNS
    renderer.WIDE_COLUMNS = 99
    try:
        portrait.write_bytes(render_pdf(note.read_text(encoding="utf-8"), aapl_world.run))
    finally:
        renderer.WIDE_COLUMNS = wide
    code, out = check(portrait, run, tmp_path, capsys)
    found = {f["table"] for f in out["findings"] if f["code"] == "wide_table_in_portrait"}
    assert code == 1 and {"accounts_is", "accounts_bs", "accounts_cf"} <= found


def test_a_file_that_is_not_a_pdf_a_missing_file_and_a_bad_run_are_errors_with_a_name(
        aapl_world, tmp_path, capsys):
    note, run, pdf = printed(aapl_world, tmp_path, capsys)
    junk = tmp_path / "junk.pdf"
    junk.write_bytes(b"this is not a pdf")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    junk.write_bytes(b"%PDF-1.7\nnot really")
    assert check(junk, run, tmp_path, capsys)[1]["error"] == "pdf_unreadable"
    assert check(tmp_path / "nothing.pdf", run, tmp_path, capsys)[1]["error"] == "io"
    run.write_text("[]", encoding="utf-8")
    assert check(pdf, run, tmp_path, capsys)[1]["error"] == "run_file"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfcheck.py tests/test_check_pdf_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.pdfcheck'`.

- [ ] **Step 3: Implementar**

Las constantes que el renderizador y el comprobador deben compartir, y la lectura de líneas:

En `src/valor/pdfreport.py`, sustituye:

```python
HASH_KEY = "valor-note-sha256="
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
```

por:

```python
HASH_KEY = "valor-note-sha256="
MARGIN_MM = (18, 16, 20, 16)  # top, right, bottom, left: ``check-pdf`` measures against the same
PAGE_MARGIN = " ".join(f"{m}mm" for m in MARGIN_MM)
FOOTER_PT = 7.5  # no other text of the report is this size, which is how ``check-pdf`` finds the footer
HEADING_PT = 9.5  # the smallest heading; body text is 9 pt and table captions 9 pt bold
LEGEND_TITLE = "Marcas."
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
```

En `src/valor/pdfreport.py`, sustituye:

```python
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-left {{ content: {css_string(left)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: 7.5pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: 18mm 16mm 20mm 16mm; }}
@page port {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
```

por:

```python
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: {PAGE_MARGIN};
        @bottom-left {{ content: {css_string(left)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: {FOOTER_PT}pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: {PAGE_MARGIN}; }}
@page port {{ size: A4; margin: {PAGE_MARGIN}; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
```

En `src/valor/pdfreport.py`, sustituye:

```python
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: 9.5pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
```

por:

```python
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: {HEADING_PT}pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
```

En `src/valor/pdfreport.py`, sustituye:

```python
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>Marcas.</b> {items}</div>'
```

por:

```python
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>{LEGEND_TITLE}</b> {items}</div>'
```

En `src/valor/pdfmap.py`, sustituye:

```python
from valor.pdfreport import HASH_KEY, MARKER
```

por:

```python
from valor.pdfreport import HASH_KEY, MARKER

MIN_VISIBLE_PT = 1.0  # the markers are printed at 0.1 pt
BOLD_FLAG = 16  # PyMuPDF's span flags


@dataclass(frozen=True)
class Line:
    """A line of text of a page, as PyMuPDF lays it out; the invisible markers are not lines."""

    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    size: float  # of its largest span
    bold: bool  # all its spans are
    text: str
```

En `src/valor/pdfmap.py`, sustituye:

```python
    fonts_embedded: bool
    note_sha256: str | None
```

por:

```python
    fonts_embedded: bool
    note_sha256: str | None
    images: tuple[int, ...] = ()  # the pages that hold a picture
```

En `src/valor/pdfmap.py`, sustituye:

```python
        embedded = True
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
```

por:

```python
        embedded = True
        images: list[int] = []
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
            if page.get_image_info():  # the pictures drawn on it, not the resources it lists
                images.append(number)
```

En `src/valor/pdfmap.py`, sustituye:

```python
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")))
```

por:

```python
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")),
                       tuple(images))


def read_lines(pdf: bytes) -> tuple[list[tuple[float, float]], list[Line]]:
    """``(sizes, lines)``: the width and height of each page, and every visible line of text."""
    import pymupdf

    sizes: list[tuple[float, float]] = []
    lines: list[Line] = []
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            sizes.append((page.rect.width, page.rect.height))
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [s for s in line["spans"] if s["size"] >= MIN_VISIBLE_PT]
                    shown = [s for s in spans if s["text"].strip()]  # the blank spans between two cells stay
                    if shown:
                        x0, y0, x1, y1 = line["bbox"]
                        lines.append(Line(number, x0, y0, x1, y1, max(s["size"] for s in shown),
                                          all(s["flags"] & BOLD_FLAG for s in shown),
                                          "".join(s["text"] for s in spans).strip()))
    return sizes, lines
```

Fichero `src/valor/pdfcheck.py`:

```python
"""``valor check-pdf``: does the printed report meet what the spec asks of it (spec, "PDF report").

Deterministic and blind to the note: it reads the PDF the way ``pdfmap`` does (the invisible markers
the renderer wrote, the lines of each page, the fonts, the keywords) and says, rule by rule, what is
wrong. Any finding blocks delivery. The rules, with their codes:

* the note: the hash in the PDF is the one ``check.json`` recorded, and that check passed
  (``pdf_without_note_hash``, ``note_not_checked``, ``note_hash_differs``), and the run file is the
  one that check was made against (``run_changed_since_check``);
* the summary: it starts on page 1, ends on page 2 at the latest, and the report starts after it on
  a page of its own (``summary_missing``, ``summary_not_first_page``, ``summary_too_long``,
  ``report_missing``, ``report_not_on_fresh_page``); the marks legend is in it (``legend_missing``);
* the tables: each begins and ends on the same page (``table_split``, ``table_anchor_missing``), and
  one of ``WIDE_COLUMNS`` columns or more, by the run's own text of it, is on a landscape page
  (``wide_table_in_portrait``);
* the pages: fonts embedded (``fonts_not_embedded``), no text outside the margins
  (``text_outside_margins``), no blank page (``blank_page``), no heading as the last line of a page
  (``heading_ends_page``), and in the footer the company, the date of the data and the page number
  (``footer_wrong``);
* the numbers: the page is read back and every number it prints is one that ``check-note`` counted
  among the numbers of the note, as many times (``pdf_number_unowned``), and it holds no picture
  (``pdf_image_found``). This is the second door: whatever way of writing a note ``check-note`` and the
  printer read differently, a figure that nobody read cannot come out in the report.
"""

from __future__ import annotations

import hashlib
from dataclasses import dataclass, field
from typing import Any

from valor.pdfmap import Line, PageMap, read_lines, read_page_map
from valor.pdfreport import FOOTER_PT, HEADING_PT, LEGEND_TITLE, MARGIN_MM, WIDE_COLUMNS, columns_of
from valor.tokens import numeric_tokens

CHECK_FORMAT = "valor-pdfcheck/1"
SUMMARY_PAGES = 2
MM = 72 / 25.4
TOLERANCE_PT = 1.0  # rounding of the layout engine, not a licence to overflow


class PdfCheckError(Exception):
    """The file cannot be checked at all; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PdfFinding:
    code: str
    message: str
    page: int | None = None
    table: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {key: value for key, value in (("code", self.code), ("page", self.page),
                                              ("table", self.table), ("message", self.message))
                if value is not None}


@dataclass
class PdfCheck:
    findings: list[PdfFinding] = field(default_factory=list)
    pages: int = 0
    landscape_pages: list[int] = field(default_factory=list)
    summary_pages: list[int] | None = None  # [first, last]
    report_start: int | None = None
    tables: dict[str, list[int]] = field(default_factory=dict)  # name -> [start page, end page]
    fonts_embedded: bool = False
    note_sha256: str | None = None
    pdf_sha256: str = ""  # of the file judged: a verdict that is not of the PDF in hand proves nothing

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_json(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "pages": self.pages,
                "landscape_pages": self.landscape_pages, "summary_pages": self.summary_pages,
                "report_start": self.report_start, "tables": self.tables,
                "fonts_embedded": self.fonts_embedded, "note_sha256": self.note_sha256,
                "pdf_sha256": self.pdf_sha256, "findings": [f.as_json() for f in self.findings]}


def _note_findings(pages: PageMap, check: dict[str, Any] | None, run_sha256: str) -> list[PdfFinding]:
    if (not isinstance(check, dict) or not check.get("ok") or not check.get("note_sha256")
            or not isinstance(check.get("printed_numbers"), dict)):
        return [PdfFinding("note_not_checked", "there is no passing check-note result for this run (one "
                           "that does not count the printed numbers is from an older check-note): the "
                           "PDF cannot be delivered until the note it prints has passed it")]
    if pages.note_sha256 is None:
        return [PdfFinding("pdf_without_note_hash", "the PDF does not say which note it was made from "
                           "(render it with `valor render-pdf`)")]
    if pages.note_sha256 != check["note_sha256"]:
        return [PdfFinding("note_hash_differs", "the PDF was made from another note than the one "
                           f"check-note passed (PDF {pages.note_sha256[:12]}, "
                           f"check {check['note_sha256'][:12]})")]
    if check.get("run_sha256") != run_sha256:
        return [PdfFinding("run_changed_since_check", "the run file is not the one check-note checked the "
                           "note against (its hash differs): run check-note again and print again")]
    return []


def _summary_findings(pages: PageMap, lines: list[Line]) -> list[PdfFinding]:
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    report = pages.page_of("S", "report", "start")
    out = []
    if first is None or last is None:
        out.append(PdfFinding("summary_missing", "the PDF has no summary: its start or end marker is "
                              "not there"))
    else:
        if first != 1:
            out.append(PdfFinding("summary_not_first_page", f"the summary starts on page {first}, not "
                                  "on page 1", page=first))
        if last > SUMMARY_PAGES:
            out.append(PdfFinding("summary_too_long", f"the summary runs to page {last}: it has to fit "
                                  f"pages 1-{SUMMARY_PAGES}; shorten it, never the font", page=last))
        if report is not None and report <= last:
            out.append(PdfFinding("report_not_on_fresh_page", f"the report starts on page {report}, "
                                  f"where the summary ends (page {last})", page=report))
        if not any(LEGEND_TITLE in line.text for line in lines if first <= line.page <= last):
            out.append(PdfFinding("legend_missing", "the marks legend is not on the summary pages"))
    if report is None:
        out.append(PdfFinding("report_missing", "the PDF has no report: its start marker is not there"))
    return out


def _table_findings(pages: PageMap, run: dict[str, Any]) -> tuple[dict[str, list[int]], list[PdfFinding]]:
    names = sorted({name for kind, name, _ in pages.anchors if kind == "T"})
    tables, out = {}, []
    for name in names:
        start, end = pages.page_of("T", name, "start"), pages.page_of("T", name, "end")
        if start is None or end is None:
            out.append(PdfFinding("table_anchor_missing", f"table {name}: its "
                                  f"{'start' if start is None else 'end'} marker is not in the PDF",
                                  page=start or end, table=name))
        else:
            tables[name] = [start, end]
            if start != end:
                out.append(PdfFinding("table_split", f"table {name} begins on page {start} and ends on "
                                      f"page {end}", page=start, table=name))
            columns = columns_of(run.get("tables", {}).get(name, ""))
            if columns >= WIDE_COLUMNS and start not in pages.landscape:
                out.append(PdfFinding("wide_table_in_portrait", f"table {name} has {columns} columns and is "
                                      f"on portrait page {start}: it goes on a landscape page",
                                      page=start, table=name))
    return tables, out


def _is_footer(line: Line, height: float) -> bool:
    return abs(line.size - FOOTER_PT) < 0.05 and line.y0 >= height - MARGIN_MM[2] * MM


def _page_findings(pages: PageMap, lines: list[Line], sizes: list[tuple[float, float]],
                   run: dict[str, Any]) -> list[PdfFinding]:
    top, right, bottom, left = (m * MM for m in MARGIN_MM)
    out: list[PdfFinding] = []
    for number, (width, height) in enumerate(sizes, start=1):
        mine = [line for line in lines if line.page == number]
        footer = [line for line in mine if _is_footer(line, height)]
        body = [line for line in mine if line not in footer]
        out += _margins(number, width, height, body, footer, (top, right, bottom, left))
        if not body:
            out.append(PdfFinding("blank_page", f"page {number} has no text", page=number))
        else:
            last = max(body, key=lambda line: (line.y1, line.x0))
            if last.bold and last.size >= HEADING_PT:
                out.append(PdfFinding("heading_ends_page", f"page {number} ends with the heading "
                                      f"«{last.text[:60]}», away from what it introduces", page=number))
        text = " ".join(line.text for line in sorted(footer, key=lambda line: line.x0))
        wanted = [run["company"], f"datos a {run['as_of']}", f"pág. {number} de {pages.pages}"]
        if not all(piece in text for piece in wanted):
            out.append(PdfFinding("footer_wrong", f"the footer of page {number} should say "
                                  f"{' / '.join(wanted)}; it says «{text}»", page=number))
    return out


def _margins(number: int, width: float, height: float, body: list[Line], footer: list[Line],
             margins: tuple[float, float, float, float]) -> list[PdfFinding]:
    top, right, bottom, left = margins
    limits = (left - TOLERANCE_PT, top - TOLERANCE_PT, width - right + TOLERANCE_PT,
              height - bottom + TOLERANCE_PT)
    out = []
    for line in body:
        if line.x0 < limits[0] or line.y0 < limits[1] or line.x1 > limits[2] or line.y1 > limits[3]:
            out.append(PdfFinding("text_outside_margins", f"page {number}: «{line.text[:60]}» lies outside "
                                  "the margins", page=number))
            break
    for line in footer:
        if line.x0 < limits[0] or line.x1 > limits[2] or line.y1 > height:
            out.append(PdfFinding("text_outside_margins", f"page {number}: the footer «{line.text[:60]}» "
                                  "lies outside the page", page=number))
            break
    return out


def _number_findings(lines: list[Line], sizes: list[tuple[float, float]],
                     printed: dict[str, int]) -> list[PdfFinding]:
    """The second door. The numbers of the page, read back from the PDF with the tokenizer of
    ``check-note``, against ``printed`` (what ``check-note`` counted among the numbers the printer
    prints, from the note and the run alone, not from the PDF): a number the page prints more often
    than that is a figure no one read. The footer is left out; the digits are compared without their
    sign, because a sign can come out of the page glued to a word or apart from it."""
    left, seen, out = dict(printed), set(), []
    for number, (_, height) in enumerate(sizes, start=1):
        page = "\n".join(line.text for line in lines if line.page == number and not _is_footer(line, height))
        for token in numeric_tokens(page):
            digits = token.text.lstrip("-−+")
            if left.get(digits, 0) > 0:
                left[digits] -= 1
            elif digits not in seen:
                seen.add(digits)
                out.append(PdfFinding(
                    "pdf_number_unowned", f"page {number} prints {digits!r} more often than the note shows "
                    "it, as check-note read it: the printer and the checker read the note differently "
                    "(a comment that holds an anchor, a numeric entity, a list that renumbers itself, "
                    "digits split by a comment)", page=number))
    return out


def _image_findings(pages: PageMap) -> list[PdfFinding]:
    return [PdfFinding("pdf_image_found", f"page {number} holds a picture: a report is text and the tables "
                       "of the engine, and the digits of a picture are ones nobody read", page=number)
            for number in pages.images]


def check_pdf(pdf: bytes, check: dict[str, Any] | None, run: dict[str, Any],
              run_sha256: str) -> PdfCheck:
    """The verdict on ``pdf`` against ``check`` (the content of ``<stem>.check.json``, or ``None`` if
    there is none) and ``run`` (the company and date that the footer has to say). ``run_sha256`` is the
    hash of the run file as it is now: the check must have been made against that very file."""
    if not pdf.startswith(b"%PDF-"):
        raise PdfCheckError("pdf_unreadable", "the file is not a PDF")
    try:
        pages = read_page_map(pdf)
        sizes, lines = read_lines(pdf)
    except (RuntimeError, ValueError) as exc:  # PyMuPDF's errors for a damaged file
        raise PdfCheckError("pdf_unreadable", f"the PDF cannot be read ({exc})") from exc
    result = PdfCheck(pages=pages.pages, landscape_pages=list(pages.landscape),
                      fonts_embedded=pages.fonts_embedded, note_sha256=pages.note_sha256,
                      pdf_sha256=hashlib.sha256(pdf).hexdigest(),
                      report_start=pages.page_of("S", "report", "start"))
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    if first is not None and last is not None:
        result.summary_pages = [first, last]
    note_findings = _note_findings(pages, check, run_sha256)
    result.findings += note_findings
    result.findings += _summary_findings(pages, lines)
    result.tables, table_findings = _table_findings(pages, run)
    result.findings += table_findings
    if not pages.fonts_embedded:
        result.findings.append(PdfFinding("fonts_not_embedded", "some font of the PDF is not embedded"))
    result.findings += _page_findings(pages, lines, sizes, run)
    if not note_findings:  # with no valid check there is nothing to compare the page with
        assert check is not None
        result.findings += _number_findings(lines, sizes, check["printed_numbers"])
    result.findings += _image_findings(pages)
    return result
```

En `src/valor/cli.py`, sustituye:

```python
)
from valor.pdfmap import read_page_map
```

por:

```python
)
from valor.pdfcheck import PdfCheckError, check_pdf
from valor.pdfmap import read_page_map
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def cmd_check_pdf(config: Config, args: argparse.Namespace) -> None:
    """Check a printed report (spec, "PDF report"). The result is saved beside it
    (``<stem>.pdfcheck.json``) whether it passes or not; any finding is exit code 1 and blocks delivery."""
    report, run_path = Path(args.report), Path(args.run)
    run = load_run(run_path)
    try:
        pdf = report.read_bytes()
    except OSError as exc:
        raise CliError("io", f"the report {report} cannot be read ({exc.strerror or exc})") from exc
    try:
        checked = json.loads(check_path(run_path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        checked = None  # check_pdf says it: there is no check-note result to compare with
    try:
        result = check_pdf(pdf, checked, run, sha256_file(run_path))
    except PdfCheckError as exc:
        raise CliError(exc.code, str(exc)) from exc
    saved = report.with_name(report.stem + ".pdfcheck.json")
    write_json(saved, result.as_json())
    if not result.ok:
        first = result.findings[0]
        raise CliError("pdf_check_failed", f"{len(result.findings)} problem(s) in the PDF; the first: "
                       f"{first.message}", check=str(saved), findings=[f.as_json() for f in result.findings])
    _emit({**result.as_json(), "check": str(saved)})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-pdf", help="check the printed report: tables whole, summary on pages 1-2")
    s.add_argument("report", help="the PDF written by render-pdf")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfcheck.py tests/test_check_pdf_cli.py tests/test_pdfreport.py tests/test_render_pdf_cli.py
.venv/bin/ruff check -q .
```

Esperado: las 39 pruebas nuevas pasan, las de la tarea 14 siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if first != 1:"
new = "        if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a summary that starts after page 1 passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if last > SUMMARY_PAGES:"
new = "        if last > SUMMARY_PAGES + 1:"
tests = ["tests/test_pdfcheck.py"]
note = "a summary of three pages passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if report is not None and report <= last:"
new = "if report is not None and report < last:"
tests = ["tests/test_pdfcheck.py"]
note = "the report may start on the last page of the summary"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        out.append(PdfFinding(\"report_missing\""
new = "        out.append(PdfFinding(\"report_missing_\""
tests = ["tests/test_pdfcheck.py"]
note = "a PDF with no report start is not reported"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "            if start != end:"
new = "            if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a table cut across two pages passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if columns >= WIDE_COLUMNS and start not in pages.landscape:"
new = "if columns > WIDE_COLUMNS and start not in pages.landscape:"
tests = ["tests/test_pdfcheck.py"]
note = "a table of exactly eight columns may stay in portrait"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if start is None or end is None:"
new = "if start is None and end is None:"
tests = ["tests/test_pdfcheck.py"]
note = "a table with one marker missing is not reported"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    return abs(line.size - FOOTER_PT) < 0.05 and line.y0 >= height - MARGIN_MM[2] * MM"
new = "    return False"
tests = ["tests/test_pdfcheck.py"]
note = "the footer is checked as if it were the body"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "line.y0 < limits[1] or line.x1 > limits[2]"
new = "line.y0 < limits[1] or False"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the right margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "or line.y1 > limits[3]"
new = "or False"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the bottom margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if line.x0 < limits[0] or line.y0"
new = "if False or line.y0"
tests = ["tests/test_pdfcheck.py"]
note = "text beyond the left margin passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "        if not body:"
new = "        if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a blank page passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if last.bold and last.size >= HEADING_PT:"
new = "if last.size >= HEADING_PT:"
tests = ["tests/test_pdfcheck.py"]
note = "any large last line is taken for a heading"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if last.bold and last.size >= HEADING_PT:"
new = "if last.bold and last.size > HEADING_PT:"
tests = ["tests/test_pdfcheck.py"]
note = "a heading of the smallest size may end a page"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "f\"pág. {number} de {pages.pages}\""
new = "f\"pág. {number}\""
tests = ["tests/test_pdfcheck.py"]
note = "the page number of the footer is not read"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if not any(LEGEND_TITLE in line.text"
new = "if not any(LEGEND_TITLE not in line.text"
tests = ["tests/test_pdfcheck.py"]
note = "the legend is not looked for"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if pages.note_sha256 is None:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a PDF with no hash of its note passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if pages.note_sha256 != check[\"note_sha256\"]:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a PDF of another note passes"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "not check.get(\"ok\")"
new = "False"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a failed note check does not stop the PDF"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "except (RuntimeError, ValueError) as exc:"
new = "except ValueError as exc:"
tests = ["tests/test_check_pdf_cli.py"]
note = "a damaged PDF is a crash"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "s[\"size\"] >= MIN_VISIBLE_PT"
new = "True"
tests = ["tests/test_pdfcheck.py"]
note = "the invisible markers are lines of the page"

[[mutation]]
task = "p3-15"
file = "src/valor/cli.py"
old = "saved = report.with_name(report.stem + \".pdfcheck.json\")"
new = "saved = report.with_name(\"pdfcheck.json\")"
tests = ["tests/test_check_pdf_cli.py"]
note = "the result is not beside the report under its name"

[[mutation]]
task = "p3-15"
file = "src/valor/cli.py"
old = "check_pdf(pdf, checked, run, sha256_file(run_path))"
new = "check_pdf(pdf, checked, run)"
tests = ["tests/test_check_pdf_cli.py"]
note = "check-pdf does not look at the run file"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if check.get(\"run_sha256\") != run_sha256:"
new = "if False:"
tests = ["tests/test_pdfcheck.py", "tests/test_check_pdf_cli.py"]
note = "a PDF is delivered for a check made against another run file"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if not note_findings:"
new = "    if False:"
tests = ["tests/test_pdfcheck.py"]
note = "the numbers of the page are never compared with the check"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "    if not note_findings:"
new = "    if True:"
tests = ["tests/test_pdfcheck.py"]
note = "the numbers of the page are compared with a check that does not exist"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "if left.get(digits, 0) > 0:"
new = "if digits in left:"
tests = ["tests/test_pdfcheck.py"]
note = "a number may be printed any number of times if the note shows it once"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "digits = token.text.lstrip(\"-−+\")"
new = "digits = token.text"
tests = ["tests/test_pdfcheck.py"]
note = "the sign of a number on the page is part of the number"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = " and not _is_footer(line, height))"
new = ")"
tests = ["tests/test_pdfcheck.py"]
note = "the footer is read as numbers of the note"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = " or not isinstance(check.get(\"printed_numbers\"), dict)"
new = ""
tests = ["tests/test_pdfcheck.py"]
note = "a check that counts no printed numbers is accepted"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "if page.get_image_info():"
new = "if False:"
tests = ["tests/test_pdfcheck.py"]
note = "a picture in the PDF is not looked for"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfmap.py"
old = "\"\".join(s[\"text\"] for s in spans).strip()"
new = "\"\".join(s[\"text\"] for s in shown).strip()"
tests = ["tests/test_pdfcheck.py"]
note = "the blank span between two cells is dropped and their numbers run together"

[[mutation]]
task = "p3-15"
file = "src/valor/pdfcheck.py"
old = "pdf_sha256=hashlib.sha256(pdf).hexdigest(),"
new = "pdf_sha256=\"\","
tests = ["tests/test_check_pdf_cli.py"]
note = "the result does not say which PDF it judged"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-15
```

Esperado: treinta y tres líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 28, by error 5, unknown 0`. Cinco dicen `error:` (`ValueError`, `ValueError`, `ValueError`, `TypeError`, `KeyError`): quitan una guarda (la tabla con un solo marcador, la página en blanco, la imagen que el PDF lleva, el PDF sin hash, el `check.json` sin `printed_numbers`) y el código que queda falla sobre el dato que la guarda apartaba.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): check-pdf rejects split tables, long summaries, wide tables in portrait and foreign notes"
```

Esperado: ningún `failed` y `ruff` sin salida.

