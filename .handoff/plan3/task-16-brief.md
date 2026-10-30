### Task 16: De la nota al PDF sobre dato real, y la documentación del plan

Cierra la cadena de la nota al PDF con la prueba de aceptación que une las piezas y con lo que el Plan 4 (el skill) necesita leer. No añade código de producción: las dos pruebas ejercitan lo que las tareas 9 a 15 construyeron, así que **pasan a la primera** y su valor está en lo que miden. Por eso el paso de mutaciones no es de relleno: es la prueba de que muerden.

1. **Cuatro empresas reales, no una.** Apple (con Coca-Cola y Walmart como pares, que da las tablas comparativas), Coca-Cola, Walmart y Micron (cíclica, con pérdidas) salen de la caché congelada de `tests/golden/`. Cada una pasa por `render-note`, `check-note`, `render-pdf` y `check-pdf` con **todas** las tablas de su corrida en una sola nota. Es lo que dice la spec (los cuatro fallos sembrados se rechazan, y la versión buena pasa) aplicado al dato que el planificador no controla: las tablas que el motor produce para Micron y Walmart tienen formas que no hay en Apple.
2. **Cada tabla de la corrida está en el PDF y ninguna está partida**, y toda tabla de ocho columnas o más (calculado sobre el texto de la corrida, no sobre una lista escrita a mano) está en una página apaisada. Si el presupuesto del motor, el ancho que se considera «ancho» o la regla `break-inside` se estropean, esta prueba lo ve; no hay ningún número de página escrito en ella, porque cambia con cada tabla nueva del motor.
3. **El contrato de lo que lee el skill.** La prueba de extremo a extremo fija los campos del JSON de `check-note`, `render-pdf` y `check-pdf` que el Plan 4 va a leer, de modo que renombrar uno rompa una prueba y no el skill. También prueba el camino con una cifra, una cita y una tabla (la cifra de las ventas y la frase citada aparecen en el texto del PDF) y que una nota cambiada después de comprobarse se rechaza en cada paso.
4. **La decisión 0007** deja escrito lo que el Plan 3 midió y decidió sobre el PDF y que 0004 dejó abierto: dónde se parten las tablas, qué se queda en el fichero entregado, qué se empaqueta. El README pone al día los comandos (hasta ahora no mencionaba ninguno de los del plan) y avisa de que WeasyPrint necesita Pango en la máquina.

**Files:**
- Create: `tests/test_pdf_golden.py`, `tests/test_report_e2e.py`, `docs/decisions/0007-pdf-report-contract.md`
- Modify: `README.md`, `tools/mutations.toml`

**Interfaces:**
- Consumes: todo lo anterior; `golden_support.golden_cache`, `test_compare_golden.run_cli`, `run_support.World`, `test_citation_cli.PAGE` y `QUOTE`.
- Produces: nada que otra tarea use; los dos ficheros de pruebas son lo que el Plan 4 amplía al añadir el skill.

- [ ] **Step 1: Escribir las pruebas**

Fichero `tests/test_pdf_golden.py`:

```python
"""The whole path, note to checked PDF, on the frozen real data of four companies: Apple with two peers,
Coca-Cola, Walmart and Micron (a cyclical, with losses). No table of any of them is cut across pages."""

import json
import shutil
import socket
from datetime import UTC, datetime

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.cli import main
from valor.fx import parse_ecb
from valor.pdfreport import WIDE_COLUMNS, columns_of
from valor.store import Store

CLOCK = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
SCENARIOS = {"aapl": ("AAPL", ("KO", "WMT")), "ko": ("KO", ()), "wmt": ("WMT", ()), "mu": ("MU", ())}


def build(root, ticker, peers):
    """Fetch the companies from the frozen cache, give the main one a price, write its run file."""
    def no_network(*args, **kwargs):
        raise AssertionError("a report command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: CLOCK)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        for each in (ticker, *peers):
            shutil.rmtree(root / "cache", ignore_errors=True)  # each index names only its ticker
            shutil.copytree(golden_cache(each), root / "cache")
            run_cli(root, "fetch", each, "--years", "12")
        store = Store(root / "valor.sqlite")
        try:
            store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
        finally:
            store.close()
        run_cli(root, "quote", ticker, "--price", "100", "--date", "2026-10-20", "--currency", "USD",
                "--source", "Google Finance")
        run = root / "notes" / f"{ticker} 2026-10-22.json"
        run_cli(root, "report-tables", ticker, "--years", "10", *(["--peers", *peers] if peers else []),
                "--run", str(run))
    return run


@pytest.fixture(scope="module", params=sorted(SCENARIOS))
def printed(request, tmp_path_factory):
    ticker, peers = SCENARIOS[request.param]
    root = tmp_path_factory.mktemp(request.param)
    run = build(root, ticker, peers)
    tables = json.loads(run.read_text(encoding="utf-8"))["tables"]
    order = list(tables)
    summary = "summary_figures"
    body = "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in order if name != summary)
    note = root / "notes" / f"{ticker} 2026-10-22.md"
    note.write_text(f"# {ticker}\n\n## Resumen\n\n{{{{valor-table:{summary}}}}}\n\n## Informe\n\n{body}\n",
                    encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(root / "none"), "VALOR_OFFLINE": "1"}
    for command in ("render-note", "check-note", "render-pdf"):
        assert main([command, str(note), str(run)], env=env) == 0, command
    pdf = note.with_suffix(".pdf")
    assert main(["check-pdf", str(pdf), str(run)], env=env) == 0
    return {"order": order, "tables": tables, "pdf": pdf, "check": json.loads(
        pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))}


def test_the_checked_report_of_each_company_passes_check_pdf(printed):
    check = printed["check"]
    assert check["ok"] is True and check["findings"] == [] and check["fonts_embedded"] is True


def test_every_table_of_the_run_is_in_the_pdf_and_none_is_cut(printed):
    tables = printed["check"]["tables"]
    assert list(tables) and set(tables) == set(printed["order"])
    assert all(start == end for start, end in tables.values())


def test_the_summary_is_the_first_page_and_every_wide_table_is_on_a_landscape_page(printed):
    check = printed["check"]
    assert check["summary_pages"] == [1, 1] and check["report_start"] == 2
    assert check["landscape_pages"] and check["pages"] <= 60
    wide = [name for name, block in printed["tables"].items() if columns_of(block) >= WIDE_COLUMNS]
    assert wide and all(check["tables"][name][0] in check["landscape_pages"] for name in wide)
```

Fichero `tests/test_report_e2e.py`:

```python
"""The commands the skill calls, one after another on Apple, and the JSON it reads from each."""

import json

import pymupdf
from run_support import World
from test_citation_cli import PAGE, QUOTE

from valor.cli import main
from valor.http import seed_cache

URL = "https://example.com/resultados"
NOTE = f"""# Apple (AAPL)

## Resumen

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}} y el PER actual es {{{{valor:market.per}}}}.

{{{{valor-table:summary_figures}}}}

## Informe

La dirección dijo que «{QUOTE}» [cita: __ID__].

{{{{valor-table:accounts_is}}}}
"""


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def call(tmp_path, capsys, *argv):
    capsys.readouterr()
    code = main([*map(str, argv)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def flow(world: World, tmp_path, capsys):
    """Snapshot, render, check, print, check the print. Returns the files and each command's answer."""
    seed_cache(tmp_path / "data" / "cache", URL, PAGE.encode(), "2026-10-22")
    run = world.copy_to(tmp_path)
    _, shot = call(tmp_path, capsys, "snapshot", URL, "--run", run, "--tier", "B")
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(NOTE.replace("__ID__", shot["id"]), encoding="utf-8")
    answers = {name: call(tmp_path, capsys, name, note, run)
               for name in ("render-note", "check-note", "render-pdf")}
    pdf = note.with_suffix(".pdf")
    answers["check-pdf"] = call(tmp_path, capsys, "check-pdf", pdf, run)
    return note, run, pdf, answers


def test_a_note_with_a_figure_a_quotation_and_a_table_goes_all_the_way_to_a_checked_pdf(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    assert {name: code for name, (code, _) in answers.items()} == {
        "render-note": 0, "check-note": 0, "render-pdf": 0, "check-pdf": 0}
    revenue = aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"]
    with pymupdf.open(pdf) as doc:
        text = " ".join(" ".join(page.get_text().split()) for page in doc)
    assert revenue in text and QUOTE in text and "Marcas." in text and "pág. 1 de" in text


def test_the_json_the_skill_reads_from_each_command_has_the_fields_it_relies_on(
        aapl_world, tmp_path, capsys):
    note, run, pdf, answers = flow(aapl_world, tmp_path, capsys)
    checked = answers["check-note"][1]
    assert {"ok", "findings", "counts", "tables", "note_sha256", "check"} <= set(checked)
    printed = answers["render-pdf"][1]
    assert {"pdf", "pages", "landscape_pages", "tables", "note_sha256"} <= set(printed)
    assert printed["note_sha256"] == checked["note_sha256"] and printed["pdf"] == str(pdf)
    final = answers["check-pdf"][1]
    assert {"ok", "findings", "pages", "tables", "summary_pages", "report_start", "check"} <= set(final)
    assert final["check"] == str(pdf.with_name(pdf.stem + ".pdfcheck.json"))


def test_the_pdf_is_refused_at_each_step_for_the_note_that_changed(aapl_world, tmp_path, capsys):
    note, run, pdf, _ = flow(aapl_world, tmp_path, capsys)
    note.write_text(note.read_text(encoding="utf-8").replace(QUOTE, QUOTE.replace("recompra", "venta")),
                    encoding="utf-8")
    assert call(tmp_path, capsys, "check-note", note, run)[1]["error"] == "note_check_failed"
    assert call(tmp_path, capsys, "render-pdf", note, run)[1]["error"] == "note_not_checked"
    code, out = call(tmp_path, capsys, "check-pdf", pdf, run)  # the old PDF, against the failed check
    assert code == 1 and "note_not_checked" in [f["code"] for f in out["findings"]]
```

- [ ] **Step 2: Ejecutarlas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdf_golden.py tests/test_report_e2e.py
.venv/bin/ruff check -q .
```

Esperado: `15 passed` (doce de las cuatro empresas, tres de extremo a extremo) en medio minuto, con el aviso de `HarfBuzz-Subset` de WeasyPrint, y `ruff` sin salida. Pasan a la primera, como se dice arriba: lo que prueban está hecho. El paso 4 enseña que no pasarían si estuviera mal.

- [ ] **Step 3: La documentación**

Fichero `docs/decisions/0007-pdf-report-contract.md`:

```markdown
# 0007 — What the PDF report promises, and how `check-pdf` knows

Date: 2026-10-23. Question left open by 0004 for Plan 3: how are the renderer and the checker tied
together, who cuts the long tables, do the anchors stay in the delivered file, and what has to be
bundled so that page counts do not depend on the machine? (Plan 3, tasks 14 and 15.)

## Evidence

Measured with WeasyPrint 70.0, PyMuPDF 2.0 and DejaVu Sans 2.37 (Python 3.14), on A4 landscape with
the stylesheet of `pdfreport.py` (7 pt tables, 18 mm top and 20 mm bottom margins):

- A wide table holds 43 lines: 37 rows plus the caption, the header and 3 footnotes fit
  (`tests/test_pdfreport.py::test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`);
  with 38 rows and 3 footnotes the table is 44 lines, fits no page and the pagination cuts it. That
  is why the engine cuts first (`report.BLOCK_BUDGET = 40`: three lines of margin, for a footnote that
  wraps).
- The same budget at the edges, `34 rows + 3 notes` and `27 rows + 10 notes` (both 40 lines), stays on
  one page. With the budget raised to 60, the golden report of Coca-Cola fails `check-pdf`
  (`tests/test_pdf_golden.py`), so that test does guard the number.
- WeasyPrint hands a named page (`page: wide`) to the following siblings that have none, so the
  report body is always `div.wide` or `div.port`; with only the first, a landscape table dragged all the
  text after it onto landscape pages. An anchor placed before the first run, outside
  any wrapper, made a blank page: the marker of the start of the report goes inside the first run.
- A ten-year table printed in portrait is not an overflow: the table is squeezed to the width of the
  page and its cells wrap. Nothing in the geometry says «too wide»; the number of columns of the table
  in the run does (`columns >= WIDE_COLUMNS = 8`).
- With the invisible markers at `0.1 pt` inside the wrappers, the 18 tables of Apple in one note take
  21 pages, none is cut, and two renders give the same page map. The markers stay in the text layer of the delivered
  PDF (searchable, and copied with the text): 0004 asked whether to strip them, and `check-pdf` has
  to read the file that is delivered, not a twin of it.
- `check-pdf <report.pdf> <run.json>` has no argument for the note. The hash of the note the PDF was
  printed from therefore travels in the PDF itself (keyword `valor-note-sha256=<hash>`) and is
  compared with `check.json`.
- DejaVu Sans normal and bold are bundled (`src/valor/data/fonts/`, with their licence): sha256
  `b4c632e3…419c` and `e1d733af…7d23`. Without them the page counts follow the fonts of the machine.

## Decision

- The renderer and the checker share their constants (`WIDE_COLUMNS`, `MARGIN_MM`, `FOOTER_PT`,
  `HEADING_PT`, `LEGEND_TITLE`) and the marker syntax (`⟦T:<table>:start|end⟧`, `⟦S:summary:start|end⟧`,
  `⟦S:report:start⟧`); the checker imports them by name, so a renderer that changes one cannot hide it
  from the check (`tests/test_check_pdf_cli.py` seeds exactly that).
- `render-pdf` refuses a note `check-note` has not passed (`note_not_checked`), that changed since
  (`note_changed_since_check`), or whose run file is not the one the check was made against
  (`run_changed_since_check`: `check.json` keeps the hash of the run); `check-pdf` repeats the
  comparison on the PDF (`note_hash_differs`, `run_changed_since_check`). Two gates, because the first
  stops a bad PDF being made and the second stops a bad one being delivered.
- Nothing the check did not read reaches the page: the Markdown is rendered without raw HTML, without
  pictures and without numeric entities, and WeasyPrint is given a fetcher that only reads the bundled
  fonts, so a URL in a note is text and never a download. A comment ends at its first `-->`, which is
  where the printer ends it, and `check-note` refuses a comment that holds another `<!--` (an anchor,
  a table) so that both read the note the same way.
- `check-pdf` does not trust that. `check-note` saves in `check.json` the numbers the note prints
  (`printed_numbers`, counted by their digits, from the note and the run alone), and `check-pdf` reads
  the numbers of the PDF text back with the tokenizer of `check-note` and fails (`pdf_number_unowned`)
  with any that the note does not show, as many times as it shows it. The footer is left out, and so are
  the comments and the tags of anchors and tables that never reach the page. A picture in the PDF is
  `pdf_image_found`. Known false positives, all on the safe side: an ordered list numbered `1. 1. 1.`
  (the printer writes 1. 2. 3.), a table of the engine cut between pages (its header is repeated) and a
  number that a narrow cell splits over two lines.
- `check-pdf` needs the hash of the run file (it is not optional) and saves the hash of the PDF it
  judged; `render-pdf` removes the verdict of the PDF it replaces.
- The engine cuts the tables (spec; 0004 said the renderer would), the PDF keeps each whole
  (`break-inside: avoid`), and the check reports a table that was cut anyway.
- DejaVu Sans is part of the package. WeasyPrint and PyMuPDF are loaded when a PDF is made or read,
  not when the command line starts.

## Changes in later plans

- Plan 4 (the skill) calls `render-note`, `check-note`, `render-pdf`, `check-pdf` in that order, reads
  the findings by `code`, and fixes the note, never the PDF. A defect found in the visual review is
  fixed in the stylesheet or in the table layout and the report is printed and checked again.
- A new company with other table shapes (IFRS in Plan 5) is covered by the same rules; if a table
  does not fit, the engine's budget or the cut points are what change, not the checker.
- WeasyPrint needs Pango on the machine (`libpango-1.0-0`, `libpangoft2-1.0-0`); it warns that
  HarfBuzz-Subset (`libharfbuzz-subset0`) will be required by a future version.
```

En `README.md`, sustituye:

```markdown
    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it
```

por:

```markdown
    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    sudo apt install libpango-1.0-0 libpangoft2-1.0-0         # WeasyPrint prints the PDF report with them
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it
```

En `README.md`, sustituye:

```markdown

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
```

por:

```markdown

    valor report-tables AAPL --run notes/AAPL.json      # also writes the run file the next commands read
    valor snapshot https://example.com/page --run notes/AAPL.json --tier B   # store a web source to cite
    valor render-note notes/AAPL.md notes/AAPL.json     # {{valor:...}} references -> the engine's figures
    valor check-note notes/AAPL.md notes/AAPL.json      # every number has an owner; writes AAPL.check.json
    valor render-pdf notes/AAPL.md notes/AAPL.json      # only a note that passed check-note; writes AAPL.pdf
    valor check-pdf notes/AAPL.pdf notes/AAPL.json      # tables whole, summary on pages 1-2; writes AAPL.pdfcheck.json

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
```

En `README.md`, sustituye:

```markdown
`symbol_not_mapped`): market ratios say `missing_input:price`, they are never filled in.
```

por:

```markdown
`symbol_not_mapped`): market ratios say `missing_input:price`, they are never filled in.

The report. A note is Markdown with the engine's figures written as `{{valor:<line_or_metric>:<FY>}}`
(or `{{valor:<id>}}` for a figure of today) and its tables as `{{valor-table:<name>}}`; `render-note`
turns them into anchors `<!--valor:ID@YEAR-->text<!--/valor-->` and the tables of the run, and
`check-note` finds every number that has no owner (an engine figure, a quotation checked against the
stored text of the filing or snapshot it cites with `«...» [cita: <document>, <place>]`, a date, a page,
a year) and every figure typed in by hand. The run file `report-tables --run` writes (`valor-run/1`)
holds what the checks compare with, so none of these commands needs the database or the network.
A note cannot go without the key figures (`summary_figures`) or, when the run has any, the list of
overrides (`overrides`, the judgements the figures were read with). After upgrading from an earlier
version run `valor fetch` again: a derived figure now records the concepts of its components, and a
store downloaded before cannot tell that the basis of a quarterly figure changed.
`render-pdf` prints the note with WeasyPrint only if it is the one `check-note` passed (errors
`note_not_checked`, `note_changed_since_check`, `run_changed_since_check`): the first section, «Resumen», is the summary (pages
1-2, with the marks legend), the report starts on a new page, a table is never cut across pages, and
tables of eight columns or more go on landscape pages. `check-pdf` reads the PDF back (invisible
markers, fonts, margins, footer) and lists what is wrong by `code`; any finding is exit code 1. See
`docs/decisions/0007-pdf-report-contract.md`.
```

En `README.md`, sustituye:

```markdown
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3: `render-note`, `check-note`, web snapshots, the PDF
report. Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

por:

```markdown
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3 is done for SEC companies (`render-note`, `check-note`, web snapshots, quotations checked
against the stored text, the PDF report). Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

- [ ] **Step 4: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-16"
file = "src/valor/report.py"
old = "BLOCK_BUDGET = 40"
new = "BLOCK_BUDGET = 60"
tests = ["tests/test_pdf_golden.py"]
note = "the engine lets a table grow past the page of the PDF"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "WIDE_COLUMNS = 8"
new = "WIDE_COLUMNS = 99"
tests = ["tests/test_pdf_golden.py"]
note = "the ten-year tables of real companies are printed in portrait"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}"
new = "div.tbl {{ margin: 0 0 8pt; }}"
tests = ["tests/test_pdf_golden.py"]
note = "a real table is cut across two pages"

[[mutation]]
task = "p3-16"
file = "src/valor/pdfreport.py"
old = "WIDE_TABLE_PT = 7"
new = "WIDE_TABLE_PT = 10"
tests = ["tests/test_pdf_golden.py"]
note = "wide tables of real companies no longer fit a landscape page"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-16
```

Esperado: cuatro líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`; las cuatro mueren por aserción (la del `fixture`, donde el `check-pdf` de la empresa falla antes de que corra ningún test). Tarda unos dos minutos.

- [ ] **Step 5: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add tests docs README.md tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(report): note to checked PDF on four real companies; decision 0007 and README"
```

Esperado: ningún `failed` y `ruff` sin salida.

