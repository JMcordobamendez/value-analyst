### Task 14: El informe en PDF: `valor render-pdf`

Es la parte de impresión de la spec («PDF report») y de la decisión 0004: el informe, la nota ya comprobada, impresa con WeasyPrint. Esta tarea escribe el maquetador y el comando; la verificación de las páginas (`check-pdf`) es la tarea 15 y lee lo que aquí se deja escrito en el PDF.

Decisiones fuera de la spec:

1. **El resumen es la primera sección «Resumen» de la nota** (con o sin número o negrita en el encabezado: `## 0. Resumen`, `## **Resumen**`), hasta el siguiente encabezado de su nivel o superior; los encabezados dentro de un bloque de tabla no cuentan. Va primero, con la leyenda de las marcas al final, y el informe empieza en una página nueva. La spec dice «páginas 1-2» pero no cómo se reconoce; sin «Resumen» el comando falla con `note_without_summary`, con la nota vacía con `empty_note` y con solo el resumen con `note_without_report`: un error con nombre en vez de una traza. (Una nota vacía ni siquiera llega: `check-note` la rechaza por falta de las tablas obligatorias; el error es del propio maquetador, que se prueba llamándolo directamente.)
2. **Una tabla de 8 columnas o más (etiqueta y siete años) va en páginas apaisadas, a 7 pt; las demás, en vertical a 8 pt.** La spec manda «tablas anchas en páginas apaisadas» sin decir cuánto es ancha; las tablas de diez años del motor son las que no caben en vertical. Los encabezados que cierran un trozo de prosa se van con la tabla ancha que sigue: solos al pie de una página vertical serían su última línea, justo lo que `check-pdf` rechaza.
3. **El presupuesto del motor deja holgura.** Medido con DejaVu Sans, una página apaisada a 7 pt admite 43 líneas de tabla (37 filas, la cabecera, el título y tres notas caben; con 38 filas ya se parte). `report.BLOCK_BUDGET` es 40: tres líneas de margen, que es lo que aguanta que una nota de pie se ajuste a más de una línea. Las pruebas fijan los dos extremos.
4. **Los marcadores son texto invisible del PDF**: `⟦T:<tabla>:start⟧` y `⟦T:<tabla>:end⟧` dentro del envoltorio de cada tabla, `⟦S:summary:start/end⟧` y `⟦S:report:start⟧` alrededor del resumen y del informe. PyMuPDF los lee con `get_text()`; es lo que la decisión 0004 pide («anclas dentro del envoltorio apaisado») y evita comparar bytes: se comparan mapas de páginas.
5. **El hash de la nota viaja en las palabras clave del PDF** (`valor-note-sha256=<hash>`). `check-pdf <report.pdf> <run.json>` no recibe la nota, y la spec quiere que el PDF sea de la nota comprobada; así `check-pdf` compara ese valor con el de `<stem>.check.json` sin tener que abrir el Markdown.
6. **`render-pdf` se niega a imprimir una nota que no ha pasado `check-note`**: `note_not_checked` si falta el resultado, no es de este motor o dice `ok: false`; `note_changed_since_check` si el hash de la nota no es el que se comprobó, y `run_changed_since_check` si el fichero de la corrida no es el contra el que se comprobó (`check.json` guarda su `run_sha256`): una corrida nueva, o una instantánea registrada después, cambian lo que la nota puede citar, y la comprobación ya no vale. La spec dice que el PDF sale de la nota comprobada; aquí se hace cumplir. El maquetador (`render_pdf`) no tiene la puerta, para que las pruebas puedan imprimir cualquier nota y `check-pdf` se pruebe contra PDF de otra nota.
7. **La tipografía va dentro del paquete** (`src/valor/data/fonts/`: DejaVu Sans normal y negrita, con su licencia), porque el número de páginas depende de las métricas de la letra (decisión 0004) y no puede depender de las fuentes de la máquina. WeasyPrint (`>=70,<71`) y `markdown-it-py` pasan a ser dependencias de ejecución; `spikes` queda vacío para no romper el comando de instalación de la fase 1.
8. **WeasyPrint y PyMuPDF se importan al usarlos** (~2 s y ~1 s): `import valor.cli` sigue costando 0,25 s y los comandos que no imprimen no los cargan; una prueba lo fija con un subproceso. Para que `snapshots.py` no los cargue al importarse, su `import pymupdf` baja a `_pdf_text`.
9. **El HTML de la nota no se interpreta**: un `<script>` o una etiqueta suelta en el Markdown sale como texto, y tampoco se dibujan las imágenes ni se decodifican las entidades numéricas (`check-note` ya las rechaza; el maquetador no las hace posibles aunque se le llame con otra nota). Los comentarios (y con ellos los dos de cada ancla `<!--valor:...-->`) se quitan: lo que queda es la cifra.
10. **El PDF no toca la red.** WeasyPrint recibe un `URLFetcher(allowed_protocols=("file",))`: solo lee las fuentes de su hoja de estilos. Una URL en la nota sale como texto y nunca se descarga (una imagen remota sería una cifra que nadie leyó).
11. **WeasyPrint propaga el nombre de página a los hermanos sin nombre**, así que todo el informe va en `div.wide` (`page: wide`) o `div.port` (`page: port`); sin los dos, una tabla apaisada arrastraba el texto siguiente y el pie de la página vertical.
12. **Una palabra más ancha que su columna se parte, pero solo esa celda** (`td.long`, `overflow-wrap: anywhere`): la clave de un override del motor (`us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`, 59 caracteres) no tiene dónde cortarse, y sin esto la Ficha de overrides se sale por la derecha y `check-pdf` bloquea la entrega de toda la nota. El arreglo obvio (`anywhere` en todas las celdas) se probó y es peor: deja la anchura mínima de cada columna en un carácter, la maquetación automática las aprieta y parte `2017` en `201` y `7` y los números de registro de la SEC de la tabla de reexpresiones; con la puerta de los números de la Task 15 serían cifras sin dueño en el informe de Apple. Por eso `mark_long_cells` marca solo las celdas con una palabra de 30 caracteres o más (`LONG_WORD`) **sin ninguna cifra**: ni una cifra ni un número de registro (20 caracteres) ni `insufficient_history:9_of_10_years` (34, de la tabla `compare` de Apple, Coca-Cola y Walmart, donde una primera versión de este arreglo partía el `10` en `1` y `0` y `check-pdf` lo veía como una cifra sin dueño). Una palabra larga con cifras en una celda estrecha no se parte y puede salirse de la página: `text_outside_margins`, que bloquea la entrega, que es el lado seguro.

**Files:**
- Create: `src/valor/pdfreport.py`, `src/valor/pdfmap.py`, `src/valor/data/fonts/DejaVuSans.ttf`, `src/valor/data/fonts/DejaVuSans-Bold.ttf`, `src/valor/data/fonts/DejaVu-LICENSE.txt`, `tests/test_pdfreport.py`, `tests/test_render_pdf_cli.py`
- Modify: `pyproject.toml`, `src/valor/runfile.py`, `src/valor/snapshots.py`, `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `notecheck.CHECK_FORMAT`, `notecheck.note_hash`; `notes.TABLE_BLOCK`; `marks.LEGEND`; `runfile.load_run`, `check_path`; la corrida (`company`, `ticker`, `as_of`).
- Produces: `valor.pdfreport`: `PdfError(code)`, `render_pdf(text, run) -> bytes`, `url_fetcher()`, `build_html(text, run) -> str`, `split_summary(text) -> (summary, report)`, `pieces`, `columns_of`, las constantes `WIDE_COLUMNS`, `WIDE_TABLE_PT`, `HASH_KEY`, `MARKER`. `valor.pdfmap`: `PageMap(pages, anchors, landscape, fonts_embedded, note_sha256)` con `page_of(kind, name, edge)` y `tables()`, `read_page_map(pdf: bytes)`, `note_hash_of(keywords)`. `runfile.write_bytes`. El comando `valor render-pdf <note.md> <run.json>`: escribe `<note>.pdf` y devuelve `pdf`, `pages`, `landscape_pages`, `tables` (tabla a página de inicio) y `note_sha256`; errores `note_not_checked`, `note_changed_since_check`, `run_changed_since_check`, `empty_note`, `note_without_summary`, `note_without_report`, `run_file`, `io`.

- [ ] **Step 1: Instalar las dependencias nuevas y copiar la tipografía**

Edita `pyproject.toml` (paso 3) antes de instalar. La tipografía es DejaVu Sans 2.37, la del paquete `fonts-dejavu-core` de Debian y Ubuntu.

```bash
mkdir -p src/valor/data/fonts
cp /usr/share/fonts/truetype/dejavu/DejaVuSans.ttf /usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf src/valor/data/fonts/
cp /usr/share/doc/fonts-dejavu-core/copyright src/valor/data/fonts/DejaVu-LICENSE.txt
sha256sum src/valor/data/fonts/*
```

Esperado: tres líneas; las de las dos `.ttf` acaban en `b4c632e3…419c` (normal) y `e1d733af…7d23` (negrita). Si la máquina no tiene el paquete, `sudo apt install fonts-dejavu-core`; con otra versión de la letra las pruebas de página pueden dar otro resultado y hay que repetir la medición del presupuesto (prueba `test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`).

- [ ] **Step 2: Escribir las pruebas, que fallan**

Fichero `tests/test_pdfreport.py`:

```python
"""The PDF report: where the summary, the tables and the landscape pages land, and what the file says."""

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
    footnotes.items.extend(f"nota {i}: tratada como 0: concepto_a, concepto_b" for i in range(notes))
    header = ["Línea", *(str(2016 + c) for c in range(columns - 1))]
    body = [[f"Línea {r}", *["103,9 % ✓J [1]"] * (columns - 1)] for r in range(rows)]
    return table(name, caption, header, body, footnotes)


def note(*parts, summary="Resumen corto de la empresa."):
    return "# Acme Corp (ACM)\n\n## Resumen\n\n" + summary + "\n\n## Informe\n\n" + "\n\n".join(parts) + "\n"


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
        opening = html.rindex('<div class="tbl">', 0, start)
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
    assert "120,0 M USD ✓" in html and "valor:line" not in html and "nota -->" not in html


def test_a_comment_ends_at_its_first_closing_mark_and_what_follows_is_printed():
    """What ``check-note`` forbids (``comment_nested``): the printer pairs each ``<!--`` with the first
    ``-->``, so a comment that holds an anchor leaves its tail on the page."""
    html = build_html(note("<!-- borrador: <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->; "
                           "ROCE 87,3 % -->"), RUN)
    assert "120,0 M USD ✓" in html and "87,3 %" in html and "borrador" not in html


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


def test_a_figure_with_a_mark_prints_only_in_the_bundled_font():
    import pymupdf

    doc = pymupdf.open(stream=render_pdf(note(block("t", 2)), RUN), filetype="pdf")
    names = {font[3] for page in doc for font in page.get_fonts()}
    assert all(name.endswith(("ValorSans", "ValorSans-Bold")) for name in names), names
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
```

Fichero `tests/test_render_pdf_cli.py`:

```python
"""``valor render-pdf`` on Apple: only a checked note is printed, and the tables land whole."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
from run_support import World

import valor
from valor.cli import main
from valor.notecheck import note_hash
from valor.pdfmap import read_page_map
from valor.pdfreport import PdfError, render_pdf

NO_STORE = "no-store"
SUMMARY = ("# Apple (AAPL)\n\n## Resumen\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
           "{{valor-table:summary_figures}}\n\n## Informe\n\n")


def full_note(world: World) -> str:
    """The summary and then every other table of the run, each under its own heading."""
    names = [name for name in world.run["order"] if name != "summary_figures"]
    return SUMMARY + "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in names) + "\n"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}


def prepare(world: World, tmp_path, text=None, *, check=True):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(full_note(world) if text is None else text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    if check:
        assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 0
    return note, run


def render(note, run, tmp_path, capsys):
    capsys.readouterr()
    code = main(["render-pdf", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def test_a_checked_note_is_printed_beside_itself_and_the_output_says_where_the_tables_are(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    code, out = render(note, run, tmp_path, capsys)
    pdf = note.with_suffix(".pdf")
    assert code == 0 and out["pdf"] == str(pdf) and pdf.is_file() and not list(tmp_path.glob("*.tmp"))
    assert out["note_sha256"] == note_hash(note.read_text(encoding="utf-8"))
    assert out["tables"]["summary_figures"] == 1 and out["pages"] >= 5
    assert set(out["tables"]) == set(aapl_world.run["order"]) and out["landscape_pages"]
    assert not (tmp_path / NO_STORE).exists()  # the note, the check and the run are enough


def test_printing_again_removes_the_verdict_on_the_pdf_it_replaces(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    old_verdict = note.with_name(note.stem + ".pdfcheck.json")
    old_verdict.write_text('{"ok": true}', encoding="utf-8")  # what check-pdf left for the first PDF
    assert render(note, run, tmp_path, capsys)[0] == 0
    assert note.with_suffix(".pdf").is_file() and not old_verdict.exists()


def test_no_table_of_apple_is_cut_across_two_pages(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    assert render(note, run, tmp_path, capsys)[0] == 0
    pages = read_page_map(note.with_suffix(".pdf").read_bytes())
    assert pages.tables() and all(pages.page_of("T", name, "start") == pages.page_of("T", name, "end")
                                  for name in pages.tables())
    for name in ("accounts_is", "accounts_bs", "accounts_cf"):  # ten years: landscape
        assert pages.page_of("T", name, "start") in pages.landscape


def test_a_note_never_checked_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, check=False)
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_whose_check_failed_is_not_printed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_not_checked" and not note.with_suffix(".pdf").exists()


def test_a_note_edited_after_its_check_is_not_printed_even_if_the_edit_is_harmless(
        aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nUna frase más.\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "note_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_run_file_made_again_after_the_check_is_not_printed(aapl_world, tmp_path, capsys):
    """A new `report-tables --run` (other data, other date) or a `snapshot` changes the run file; the
    note would be printed with the footer of the new run and the tables of the old one."""
    note, run = prepare(aapl_world, tmp_path)
    again = json.loads(run.read_text(encoding="utf-8"))
    again["as_of"] = "2026-11-30"
    run.write_text(json.dumps(again, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    code, out = render(note, run, tmp_path, capsys)
    assert code == 1 and out["error"] == "run_changed_since_check"
    assert not note.with_suffix(".pdf").exists()


def test_a_check_result_that_is_not_one_is_the_same_as_none(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    (tmp_path / f"{run.stem}.check.json").write_text("[1, 2]", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"


def test_a_note_without_a_summary_or_without_a_report_is_an_error_not_a_crash(
        aapl_world, tmp_path, capsys):
    table = "{{valor-table:summary_figures}}\n"
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\nSolo texto, sin resumen.\n\n" + table)
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_without_summary"
    note, run = prepare(aapl_world, tmp_path, "# Apple\n\n## Resumen\n\nSolo el resumen.\n\n" + table)
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_without_report"


def test_an_empty_note_never_reaches_the_printer(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path, "\n", check=False)
    capsys.readouterr()
    assert main(["check-note", str(note), str(run)], env=env(tmp_path)) == 1  # it lacks the key figures
    assert render(note, run, tmp_path, capsys)[1]["error"] == "note_not_checked"
    with pytest.raises(PdfError) as raised:  # and the printer would refuse it on its own
        render_pdf("\n", aapl_world.run)
    assert raised.value.code == "empty_note"


def test_a_run_file_that_is_not_one_is_an_error(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    run.write_text("{}", encoding="utf-8")
    assert render(note, run, tmp_path, capsys)[1]["error"] == "run_file"


def test_the_heavy_libraries_load_only_when_a_pdf_is_made():
    code = ("import sys, valor.cli; print('weasyprint' in sys.modules, 'pymupdf' in sys.modules)")
    here = {**os.environ, "PYTHONPATH": str(Path(valor.__file__).parents[1])}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=here)
    assert done.stdout.split() == ["False", "False"]
```

- [ ] **Step 3: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfreport.py tests/test_render_pdf_cli.py
```

Esperado: `2 errors` de recogida: `ImportError: cannot import name 'pdfreport' from 'valor'` y `ModuleNotFoundError: No module named 'valor.pdfmap'`.

- [ ] **Step 4: Implementar**

Las dependencias y los datos del paquete:

En `pyproject.toml`, sustituye:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "pymupdf>=1.24"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = ["weasyprint>=62"]
```

por:

```toml
requires-python = ">=3.11"
dependencies = ["httpx>=0.27", "lxml>=6", "markdown-it-py>=3", "pymupdf>=2,<3", "weasyprint>=70,<71"]

[project.optional-dependencies]
dev = ["pytest>=8", "ruff>=0.6", "pypdf>=4", "reportlab>=4", "pillow>=10.1"]
spikes = []
```

En `pyproject.toml`, sustituye:

```toml
[tool.setuptools.package-data]
valor = ["data/*.toml"]
```

por:

```toml
[tool.setuptools.package-data]
valor = ["data/*.toml", "data/fonts/*"]
```

```bash
.venv/bin/pip install -q -e ".[dev]"
.venv/bin/python -c "import weasyprint, pymupdf, markdown_it; print(weasyprint.__version__)"
```

Esperado: `70.x`.

Fichero `src/valor/pdfreport.py`:

```python
"""The PDF report: the checked note, printed (spec, "PDF report").

``render_pdf(text, run)`` turns the note into HTML with a fixed stylesheet and prints it with
WeasyPrint (decision 0004). What the spec asks of the page is built in, and ``check-pdf`` (tarea 15)
reads it back:

* the first section of the note, «Resumen», is the summary: pages 1-2, followed by a page break, with
  the marks legend at its end; the rest of the report starts on a fresh page;
* every engine table (the block between ``<!-- valor-table:NAME -->`` and its closing comment) is one
  ``div.tbl`` with its caption and footnotes, never broken across pages (``break-inside: avoid``);
  the engine already cut the ones that would not fit a page (``report.BLOCK_BUDGET``);
* a table of ``WIDE_COLUMNS`` columns or more (the ten-year tables) goes on landscape pages, with the
  headings that introduce it;
* an invisible marker ``⟦T:<name>:start⟧`` / ``⟦T:<name>:end⟧`` is written inside each table's wrapper,
  and ``⟦S:summary:start/end⟧`` and ``⟦S:report:start⟧`` around the summary and the report, so
  PyMuPDF can say on which page each begins and ends;
* the hash of the note travels in the PDF's keywords, so ``check-pdf`` can tell the PDF was made from
  the note the check saw.
"""

from __future__ import annotations

import html
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from markdown_it import MarkdownIt

from valor import __version__
from valor.marks import LEGEND
from valor.notecheck import note_hash
from valor.notes import TABLE_BLOCK

FONT_DIR = Path(__file__).parent / "data" / "fonts"
WIDE_COLUMNS = 8  # a table with this many columns or more (label + seven years) goes landscape
WIDE_TABLE_PT = 7  # their type size: a landscape page holds 43 lines of it (see report.BLOCK_BUDGET)
LONG_WORD = 30  # a word this long, with no digit in it, may break anywhere: no column can hold it
CELL = re.compile(r"<(t[dh])([^>]*)>(.*?)</\1>")
HASH_KEY = "valor-note-sha256="
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
HEADING = re.compile(r"^(#{1,6})[ \t]+(.+?)[ \t]*#*[ \t]*$")
TRAILING_HEADINGS = re.compile(r"(?:<h[1-6]>.*?</h[1-6]>\s*)+\Z", re.S)
COMMENT = re.compile(r"<!--.*?-->", re.S)
TABLE_OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->")
TABLE_CLOSE = re.compile(r"<!-- /valor-table:([a-z0-9_]+) -->")


class PdfError(Exception):
    """The note cannot be printed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def marker(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟧</span>'


def css_string(text: str) -> str:
    return '"' + text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", " ") + '"'


def stylesheet(run: dict[str, Any], footer_date: str) -> str:
    left = f"{run['company']}" + (f" ({run['ticker']})" if run.get("ticker") else "")
    return f"""
@font-face {{ font-family: "ValorSans"; src: url("{(FONT_DIR / 'DejaVuSans.ttf').as_uri()}"); }}
@font-face {{ font-family: "ValorSans"; font-weight: bold;
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-left {{ content: {css_string(left)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: 7.5pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: 7.5pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: 18mm 16mm 20mm 16mm; }}
@page port {{ size: A4; margin: 18mm 16mm 20mm 16mm; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
h1 {{ font-size: 16pt; margin: 0 0 6pt; }}
h2 {{ font-size: 13pt; margin: 14pt 0 5pt; }}
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: 9.5pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
p {{ margin: 0 0 5pt; orphans: 2; widows: 2; }}
ul, ol {{ margin: 0 0 5pt; padding-left: 14pt; }}
blockquote {{ margin: 0 0 5pt 8pt; padding-left: 8pt; border-left: 1.5pt solid #bbb; color: #333; }}
code {{ font-family: "ValorSans"; background: #f2f2f2; }}
a {{ color: inherit; text-decoration: none; }}
section.summary {{ break-after: page; }}
.legend {{ margin-top: 8pt; font-size: 7pt; line-height: 1.3; color: #444; }}
.anchor {{ font-size: 0.1pt; color: transparent; }}
div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}
main > div.wide {{ page: wide; }}
div.tbl > p:first-of-type {{ font-weight: bold; margin: 0 0 3pt; break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8pt; line-height: 1.2; }}
div.wide table {{ font-size: {WIDE_TABLE_PT}pt; }}
th, td {{ padding: 1pt 2pt; border-bottom: 0.4pt solid #bbb; }}
td.long, th.long {{ overflow-wrap: anywhere; }}
th {{ border-bottom: 0.8pt solid #444; text-align: left; }}
div.tbl ul {{ margin: 3pt 0 0; padding-left: 10pt; font-size: 7pt; line-height: 1.2; color: #333; }}
main > div.port {{ page: port; }}
"""


def _md() -> MarkdownIt:
    """The Markdown of the note: CommonMark with tables, and nothing that shows what ``check-note`` did
    not read. Raw HTML is off; a picture (``![](url)``) is not drawn, because a number painted in it
    would be one nobody read; an entity (``&#x34;``) is not decoded, because it could write a digit
    that the tokenizer did not see. Both come out as the text that was typed."""
    return MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image", "entity"])


def url_fetcher():
    """The PDF reads files (the bundled fonts of its stylesheet) and takes nothing from the network."""
    from weasyprint.urls import URLFetcher

    return URLFetcher(allowed_protocols=("file",))


def prose_html(markdown: str) -> str:
    """A piece of the note as HTML. The comments go, and with them the two that make an anchor, so what
    is left of ``<!--valor:...-->120 M USD ✓<!--/valor-->`` is the text between them."""
    return _md().render(COMMENT.sub("", markdown))


def columns_of(block: str) -> int:
    for line in block.splitlines():
        if line.startswith("|"):
            return len(line.strip().strip("|").split("|"))
    return 0


def mark_long_cells(rendered: str) -> str:
    """A cell that holds a word of ``LONG_WORD`` characters or more and no digit gets ``class="long"``,
    and only in those may a word break anywhere (the stylesheet). A figure never breaks, however narrow
    its column, and neither does a word that has one inside (``insufficient_history:9_of_10_years``, in
    the comparison table): ``check-pdf`` reads the numbers back from the page, and half a number is not
    the number."""
    def mark(match: re.Match[str]) -> str:
        words = html.unescape(re.sub(r"<[^>]*>", "", match[3])).split()
        if any(len(word) >= LONG_WORD and not re.search(r"\d", word) for word in words):
            return f'<{match[1]}{match[2]} class="long">{match[3]}</{match[1]}>'
        return match[0]

    return CELL.sub(mark, rendered)


def table_html(name: str, block: str) -> str:
    inner = "\n".join(block.splitlines()[1:-1])
    return (f'<div class="tbl">{marker("T", name, "start")}'
            f'{mark_long_cells(_md().render(inner))}{marker("T", name, "end")}</div>')


@dataclass(frozen=True)
class Piece:
    kind: str  # "prose" | "table"
    text: str  # the Markdown, or the table block
    name: str = ""


def pieces(text: str) -> list[Piece]:
    out, last = [], 0
    for m in TABLE_BLOCK.finditer(text):
        if text[last:m.start()].strip():
            out.append(Piece("prose", text[last:m.start()]))
        out.append(Piece("table", m[0], m[1]))
        last = m.end()
    if text[last:].strip():
        out.append(Piece("prose", text[last:]))
    return out


def body_html(text: str, *, allow_wide: bool, lead: str = "") -> str:
    """The pieces of a part of the note as HTML, in runs: a run of wide tables (and the headings that
    introduce them) is one ``div.wide``, on landscape pages, and everything else one ``div.port``.
    The headings that end a prose piece go with a wide table that follows: left alone at the foot
    of a portrait page they would be its last line. ``lead`` (the marker where the report starts) goes
    inside the first run: outside it, it would be a page of its own."""
    parts = pieces(text)
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text)
            if allow_wide and nxt and nxt.kind == "table" and columns_of(nxt.text) >= WIDE_COLUMNS:
                tail = TRAILING_HEADINGS.search(rendered)
                if tail:
                    chunks += [("port", rendered[:tail.start()]), ("wide", tail[0])]
                    continue
            chunks.append(("port", rendered))
        else:
            wide = allow_wide and columns_of(piece.text) >= WIDE_COLUMNS
            chunks.append(("wide" if wide else "port", table_html(piece.name, piece.text)))
    runs: list[list[Any]] = []
    for orientation, chunk in chunks:
        if runs and runs[-1][0] == orientation:
            runs[-1][1] += chunk
        elif chunk.strip():
            runs.append([orientation, chunk])
    if not allow_wide:
        return lead + "".join(chunk for _, chunk in runs)
    if not runs:
        runs.append(["port", ""])
    runs[0][1] = lead + runs[0][1]
    return "".join(f'<div class="{orientation}">{chunk}</div>' for orientation, chunk in runs)


def title_of(line: str) -> str:
    return re.sub(r"^[\d.\s)-]+", "", re.sub(r"[*_`]", "", line)).strip().casefold()


def split_summary(text: str) -> tuple[str, str]:
    """``(summary, report)``: the note up to the end of its «Resumen» section, and the rest. The
    headings inside a table block are not headings of the note."""
    lines = text.split("\n")
    inside, start, level, end = False, None, 0, len(lines)
    for i, line in enumerate(lines):
        if TABLE_OPEN.match(line):
            inside = True
        elif TABLE_CLOSE.match(line):
            inside = False
        elif not inside and (m := HEADING.match(line)):
            if start is None:
                if title_of(m[2]) == "resumen":
                    start, level = i, len(m[1])
            elif len(m[1]) <= level:
                end = i
                break
    if start is None:
        raise PdfError("note_without_summary", "the note has no «Resumen» section: its first section "
                       "is the summary, pages 1-2 of the report")
    return "\n".join(lines[:end]), "\n".join(lines[end:])


def legend_html() -> str:
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in LEGEND.items())
    return f'<div class="legend"><b>Marcas.</b> {items}</div>'


def build_html(text: str, run: dict[str, Any]) -> str:
    if not text.strip():
        raise PdfError("empty_note", "the note is empty")
    summary, report = split_summary(text)
    if not report.strip():
        raise PdfError("note_without_report", "the note is only its «Resumen»: the report starts after it")
    title = f"{run['company']} ({run['ticker']}) {run['as_of']}" if run.get("ticker") else \
        f"{run['company']} {run['as_of']}"
    css = stylesheet(run, f"datos a {run['as_of']}")
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<meta name="keywords" content="{HASH_KEY}{note_hash(text)}">'
            f'<meta name="generator" content="valor {__version__}"><style>{css}</style></head><body>'
            f'<section class="summary">{marker("S", "summary", "start")}'
            f'{body_html(summary, allow_wide=False)}{legend_html()}{marker("S", "summary", "end")}</section>'
            f'<main>{body_html(report, allow_wide=True, lead=marker("S", "report", "start"))}</main>'
            "</body></html>")


def render_pdf(text: str, run: dict[str, Any]) -> bytes:
    """The PDF of ``text`` (LF line ends). No gate here: ``render-pdf`` refuses a note that has not
    passed ``check-note``; this function only prints, so a test can print a note that was changed."""
    from weasyprint import HTML  # two seconds to load: only this command needs it
    from weasyprint.text.fonts import FontConfiguration

    return HTML(string=build_html(text, run), base_url=str(FONT_DIR), url_fetcher=url_fetcher()).write_pdf(
        font_config=FontConfiguration())
```

Fichero `src/valor/pdfmap.py`:

```python
"""What a printed report says about itself: its pages, where each marker landed, its fonts, its note.

``pdfreport`` writes invisible markers into the PDF (``⟦T:<table>:start⟧``, ``⟦S:summary:end⟧``...) and
the hash of the note into its keywords; this module reads them back with PyMuPDF. ``check-pdf`` builds
its verdict on it and the tests of the renderer use it to see where things landed. Pure reading: no
rule about what is right lives here.
"""

from __future__ import annotations

from dataclasses import dataclass

from valor.pdfreport import HASH_KEY, MARKER


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape: tuple[int, ...]
    fonts_embedded: bool
    note_sha256: str | None

    def page_of(self, kind: str, name: str, edge: str) -> int | None:
        return self.anchors.get((kind, name, edge))

    def tables(self) -> list[str]:
        """The tables that have a start marker, in order of the page they start on."""
        starts = [(page, name) for (kind, name, edge), page in self.anchors.items()
                  if kind == "T" and edge == "start"]
        return [name for _, name in sorted(starts)]


def note_hash_of(keywords: str | None) -> str | None:
    for word in (keywords or "").replace(",", " ").split():
        if word.startswith(HASH_KEY):
            return word[len(HASH_KEY):] or None
    return None


def read_page_map(pdf: bytes) -> PageMap:
    import pymupdf  # a second to load: only the commands that read a PDF need it

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        anchors: dict[tuple[str, str, str], int] = {}
        landscape: list[int] = []
        embedded = True
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
            if page.rect.width > page.rect.height:
                landscape.append(number)
            for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
                if font[0] == 0 or not font[1] or font[1] == "n/a":
                    embedded = False
        meta = doc.metadata or {}
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")))
```

En `src/valor/runfile.py`, sustituye:

```python

def write_json(path: Path, payload: object) -> None:
```

por:

```python

def write_bytes(path: Path, data: bytes) -> None:
    """Whole or not at all, for a file that is not text (the PDF)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def write_json(path: Path, payload: object) -> None:
```

En `src/valor/snapshots.py`, sustituye:

```python
from urllib.parse import urlsplit

import pymupdf
```

por:

```python
from urllib.parse import urlsplit
```

En `src/valor/snapshots.py`, sustituye:

```python
def _pdf_text(raw: bytes) -> Extracted:
    try:
```

por:

```python
def _pdf_text(raw: bytes) -> Extracted:
    import pymupdf  # a second to load: only a PDF needs it, not every command

    try:
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.notecheck import check_note
from valor.notes import RenderError, render_note
```

por:

```python
from valor.normalise import NormaliseError
from valor.notecheck import CHECK_FORMAT, check_note, note_hash
from valor.notes import RenderError, render_note
```

En `src/valor/cli.py`, sustituye:

```python
)
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
```

por:

```python
)
from valor.pdfmap import read_page_map
from valor.pdfreport import PdfError, render_pdf
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
```

En `src/valor/cli.py`, sustituye:

```python
    snapshots_of,
    write_json,
```

por:

```python
    snapshots_of,
    write_bytes,
    write_json,
```

En `src/valor/cli.py`, sustituye:

```python

def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

por:

```python

def _checked(run_path: Path, text: str) -> None:
    """The gate of the PDF: the note in hand is the one ``check-note`` passed."""
    saved = check_path(run_path)
    try:
        result = json.loads(saved.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        result = None
    if not isinstance(result, dict) or result.get("format") != CHECK_FORMAT:
        raise CliError("note_not_checked", f"{saved} is missing or is not a check result: run "
                       "`valor check-note <note> <run>` first")
    if not result.get("ok"):
        raise CliError("note_not_checked", f"the last check-note of this run failed ({saved}): fix the "
                       "note, run check-note again and print only when it passes")
    if result.get("note_sha256") != note_hash(text):
        raise CliError("note_changed_since_check", "the note is not the one check-note passed (its hash "
                       "differs): run check-note again before printing")
    if result.get("run_sha256") != sha256_file(run_path):
        raise CliError("run_changed_since_check", "the run file is not the one check-note checked the "
                       "note against (its hash differs, as after a new `report-tables --run` or a "
                       "`snapshot`): run check-note again before printing")


def cmd_render_pdf(config: Config, args: argparse.Namespace) -> None:
    """Print the note as a PDF beside it, only if it is the one ``check-note`` passed. The result
    says where the tables landed, so the skill can look at the pages; ``check-pdf`` decides."""
    note, run_path = Path(args.note), Path(args.run)
    run = load_run(run_path)
    text = _read_text(note, "the note")
    _checked(run_path, text)
    try:
        pdf = render_pdf(text, run)
    except PdfError as exc:
        raise CliError(exc.code, str(exc)) from exc
    target = note.with_suffix(".pdf")
    write_bytes(target, pdf)
    target.with_name(target.stem + ".pdfcheck.json").unlink(missing_ok=True)  # it judged the old PDF
    pages = read_page_map(pdf)
    _emit({"pdf": str(target), "pages": pages.pages, "landscape_pages": list(pages.landscape),
           "tables": {name: pages.page_of("T", name, "start") for name in pages.tables()},
           "note_sha256": pages.note_sha256})


def cmd_check_note(config: Config, args: argparse.Namespace) -> None:
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

por:

```python
    s.set_defaults(func=cmd_snapshot, on_files=True)
    s = sub.add_parser("render-pdf", help="print the checked note as the PDF report")
    s.add_argument("note", help="the note, as check-note passed it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_pdf, on_files=True)
    s = sub.add_parser("check-note", help="check every number of a rendered note against the run")
```

- [ ] **Step 5: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdfreport.py tests/test_render_pdf_cli.py tests/test_snapshots.py
.venv/bin/ruff check -q .
```

Esperado: las 48 pruebas nuevas pasan (con un aviso de WeasyPrint sobre `HarfBuzz-Subset`, que es de la instalación y no afecta al resultado), las de `snapshots` siguen pasando y `ruff` sin salida.

- [ ] **Step 6: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "WIDE_COLUMNS = 8"
new = "WIDE_COLUMNS = 99"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a ten-year table is printed in portrait"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}"
new = "div.tbl {{ margin: 0 0 8pt; }}"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a table may be cut across two pages"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "elif not inside and (m := HEADING.match(line)):"
new = "elif (m := HEADING.match(line)):"
tests = ["tests/test_pdfreport.py"]
note = "a heading inside a table block ends the summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "elif len(m[1]) <= level:"
new = "elif len(m[1]) < level:"
tests = ["tests/test_pdfreport.py"]
note = "the summary runs through the next section of its own level"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "{\"html\": False}"
new = "{\"html\": True}"
tests = ["tests/test_pdfreport.py"]
note = "raw HTML of the note reaches the page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "chunks += [(\"port\", rendered[:tail.start()]), (\"wide\", tail[0])]"
new = "chunks += [(\"port\", rendered)]"
tests = ["tests/test_pdfreport.py"]
note = "a heading is left at the foot of a portrait page, away from its landscape table"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "runs[0][1] = lead + runs[0][1]"
new = "pass"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the marker of the start of the report is lost"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "if not report.strip():"
new = "if False:"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "a note that is only its summary is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "    if not text.strip():\n        raise PdfError(\"empty_note\""
new = "    if False:\n        raise PdfError(\"empty_note\""
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "an empty note is reported as having no summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "content=\"{HASH_KEY}{note_hash(text)}\""
new = "content=\"{HASH_KEY}{note_hash(report)}\""
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the PDF carries the hash of a part of the note"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "{legend_html()}{marker(\"S\", \"summary\", \"end\")}"
new = "{marker(\"S\", \"summary\", \"end\")}{legend_html()}"
tests = ["tests/test_pdfreport.py"]
note = "the legend of the marks is outside the summary"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "(FONT_DIR / 'DejaVuSans.ttf').as_uri()"
new = "(FONT_DIR / 'Missing.ttf').as_uri()"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "the page falls back to a font of the machine"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "WIDE_TABLE_PT = 7"
new = "WIDE_TABLE_PT = 9"
tests = ["tests/test_pdfreport.py"]
note = "a wide table at the budget no longer fits one page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "main > div.wide {{ page: wide; }}"
new = "main > div.wide {{ page: auto; }}"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "wide tables stay on portrait pages"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "if page.rect.width > page.rect.height:"
new = "if False:"
tests = ["tests/test_pdfreport.py", "tests/test_render_pdf_cli.py"]
note = "no page is ever landscape"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "if font[0] == 0 or not font[1] or font[1] == \"n/a\":"
new = "if False:"
tests = ["tests/test_pdfreport.py"]
note = "a font that is not embedded is not noticed"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfmap.py"
old = "(keywords or \"\").replace(\",\", \" \").split()"
new = "(keywords or \"\").split()"
tests = ["tests/test_pdfreport.py"]
note = "a hash after a comma is not found"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "if result.get(\"note_sha256\") != note_hash(text):"
new = "if False:"
tests = ["tests/test_render_pdf_cli.py"]
note = "a note edited after its check is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "    if not result.get(\"ok\"):\n        raise CliError(\"note_not_checked\""
new = "    if False:\n        raise CliError(\"note_not_checked\""
tests = ["tests/test_render_pdf_cli.py"]
note = "a note whose check failed is printed"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "target = note.with_suffix(\".pdf\")"
new = "target = note.with_name(\"report.pdf\")"
tests = ["tests/test_render_pdf_cli.py"]
note = "the PDF is not beside the note under its name"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "if result.get(\"run_sha256\") != sha256_file(run_path):"
new = "if False:"
tests = ["tests/test_render_pdf_cli.py"]
note = "a note is printed against a run file made after its check"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ".enable(\"table\").disable([\"image\", \"entity\"])"
new = ".enable(\"table\").disable([\"entity\"])"
tests = ["tests/test_pdfreport.py"]
note = "a picture of the note is drawn in the PDF"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ".enable(\"table\").disable([\"image\", \"entity\"])"
new = ".enable(\"table\").disable([\"image\"])"
tests = ["tests/test_pdfreport.py"]
note = "a numeric entity of the note is decoded in the PDF"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "URLFetcher(allowed_protocols=(\"file\",))"
new = "URLFetcher()"
tests = ["tests/test_pdfreport.py"]
note = "the PDF may fetch from the network"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = ", url_fetcher=url_fetcher()"
new = ""
tests = ["tests/test_pdfreport.py"]
note = "the PDF is made with the default fetcher"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "td.long, th.long {{ overflow-wrap: anywhere; }}"
new = ""
tests = ["tests/test_pdfreport.py"]
note = "a word wider than its column leaves the page"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "LONG_WORD = 30"
new = "LONG_WORD = 99"
tests = ["tests/test_pdfreport.py"]
note = "the key of an override is not long enough to be allowed to break"

[[mutation]]
task = "p3-14"
file = "src/valor/pdfreport.py"
old = "        if any(len(word) >= LONG_WORD and not re.search(r\"\\d\", word) for word in words):\n"
new = "        if True:\n"
tests = ["tests/test_pdfreport.py"]
note = "every cell may break its words, the figures of the narrow ones too"

[[mutation]]
task = "p3-14"
file = "src/valor/cli.py"
old = "    target.with_name(target.stem + \".pdfcheck.json\").unlink(missing_ok=True)  # it judged the old PDF\n"
new = ""
tests = ["tests/test_render_pdf_cli.py"]
note = "the verdict on a PDF outlives the PDF it judged"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-14
```

Esperado: veintinueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: URLError)`: la que deja al PDF pedir recursos a la red: la prueba pone una imagen en `http://127.0.0.1:9/…`, donde no escucha nadie, y la petición que el mutante deja pasar lanza `URLError`; es la prueba de que lo intentó. Tardan unos cuatro minutos: cada una imprime varios PDF.

- [ ] **Step 7: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add pyproject.toml src/valor tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): render-pdf prints the checked note with WeasyPrint and DejaVu Sans"
```

Esperado: ningún `failed` y `ruff` sin salida.

