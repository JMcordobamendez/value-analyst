### Task 13: Citas literales: una cita está donde dice que está

Es la regla 3 de la spec: «dentro de una cita con `[cita: …]`: la cadena citada debe aparecer en el texto almacenado del documento o snapshot citado, dentro de la página o sección citada». Entra en `check_note` (tarea 11) justo antes de los marcadores externos, y usa los textos que guardan `fetch` (documentos de la SEC, en `run.documents`) y `snapshot` (tarea 12, en `run.snapshots`).

Decisiones fuera de la spec:

1. **La sintaxis de una cita textual** es `«texto» [cita: <documento>, <lugar>]`, con comillas angulares, curvas o rectas, y la cita a continuación de las comillas (se admite un `.`, `,` o `;` en medio). La spec no define cómo se delimita lo citado; estas tres formas cubren lo que escribe un redactor en español y la comprobación no tiene que adivinar dónde empieza una cita.
2. **El documento es el id de la corrida**: la accesión de un documento de la SEC (`0000320193-23-000106`), o `web-<12 hex>` de un snapshot. El lugar es `p. N` / `pp. N-M` (si el texto tiene páginas, separadas por `\f`), una sección de un documento (`Item 1A`, `Parte II`, `Nota 5`) o el texto de un encabezado (`Risk Factors`). Para una fuente web el lugar es el propio id (como dice la spec: «el id del snapshot») o se omite; un documento de la SEC exige lugar.
3. **Una sección `Item 1A` va de su línea hasta el siguiente `Item` de otro número**; la línea del índice del documento también cuenta como inicio, pero dura una línea y no contiene citas, así que no oculta la sección real. Un encabezado que no es de esa familia va hasta la siguiente línea con las mismas palabras o 40 000 caracteres; es una cota deliberada, no una afirmación sobre el documento: cuando es floja, la cita falla por el lado seguro con `citation_quote_elsewhere`.
4. **La comparación usa `documents.normalise_for_match` en los dos lados** (mayúsculas, comillas y guiones tipográficos, espacios, saltos de línea): una diferencia tipográfica no es una diferencia; una palabra cambiada o quitada sí. **La raya larga `—` separa palabras** (la comparación la cambia por ` - `), porque los 10-K la escriben sin espacios (`strongly—driven by services`) y el guion que une (`non-GAAP`) no puede volverse un separador: la cita `driven by services` es de esa frase, y `GAAP` no es de `non-GAAP`. Unos puntos suspensivos (`...`, `…`, `[...]`) dentro de la cita permiten que sus trozos estén separados, en orden: es lo que hace cualquiera al citar un párrafo largo. **Cada trozo tiene al menos tres palabras** (`MIN_PIECE_WORDS`; si no, `citation_malformed`): los puntos suspensivos unen frases, no palabras sueltas sacadas de ellas, y con un trozo de una palabra cualquier frase "estaría" en el documento. **Un trozo se busca como palabras enteras:** `8` no está en `8,5 %` ni `GAAP` en `non-GAAP`.
5. **El texto guardado debe ser el que la corrida registró**: si su hash no coincide (`citation_text_changed`) o ya no está (`citation_text_missing`), falla. Una cita no vale contra un fichero que alguien retocó después.
6. **Dos cosas más fallan**: un `[cita: …]` sin comillas delante (`citation_without_quote`) y una cita textual de **cinco palabras o más** sin su `[cita: …]` (`quote_without_citation`; la spec dice que toda cita lleva su cita, y las comillas de una o dos palabras («ventaja competitiva») son énfasis, no citas). Los números de dentro de una cita verificada no necesitan otra fuente; los de una cita sin marcador fallan además como `uncited_number`.
7. **Un comentario HTML no se lee**: una cita dentro de `<!-- … -->` no cuenta ni falla.

**Files:**
- Create: `src/valor/citations.py`, `tests/test_citations.py`, `tests/test_cite_check.py`, `tests/test_citation_cli.py`
- Modify: `src/valor/documents.py`, `src/valor/notecheck.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `documents.normalise_for_match` (que esta tarea ajusta para la raya larga); las entradas `documents` (`id`, `kind`, `text_path`, `text_sha256`) y `snapshots` de la corrida; `notecheck.Finding`, `COMMENT`, `line_of`.
- Produces: `valor.citations`: `CITA`, `QUOTE`, `QUOTED`, `STRAY_CITA`, `QUOTE_WORDS`, `SECTION_CHARS`, `MIN_PIECE_WORDS`, `Source(id, kind, path, sha256)`, `SourceProblem(code)`, `sources_of(run)`, `split_cita(inner) -> (document, locator)`, `load_text(source)`, `occurs(pieces, haystack)`, `verify(quote, source, locator) -> (code, message) | None`. En `notecheck`: `_citations(live, run, result, counts)`, las cuentas `citations` y `citations_verified`, y los hallazgos de regla 3: `citation_unknown_document`, `citation_without_quote`, `citation_malformed`, `quote_without_citation`, `citation_text_missing`, `citation_text_changed`, `citation_locator_unsupported`, `citation_page_missing`, `citation_section_missing`, `citation_quote_elsewhere`, `citation_quote_not_found`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_citations.py`:

```python
"""A quotation against the stored text it cites: page, section, snapshot, and what makes it fail."""

import hashlib

import pytest

from valor.citations import Source, split_cita, verify

FILING = """Item 1. Business
Apple designs, manufactures and markets smartphones.
Item 1A. Risk Factors
The Company's business, reputation, results of operations, financial condition and stock price can be
affected by a number of factors, whether currently known or unknown.
The Company depends on component and product manufacturing provided by outsourcing partners.
Item 1B. Unresolved Staff Comments
None at this time.
"""
FILING_WITH_CONTENTS = ("Item 1. Business\nItem 1A. Risk Factors\nItem 1B. Unresolved Staff Comments\n\f"
                        + FILING)
PAPER = "Primera pagina: la caja neta crecio.\fSegunda pagina: la deuda bajo.\fTercera: sin cambios."


def source(tmp_path, text, ident="0000320193-23-000106", kind="sec_filing", sha=None):
    path = tmp_path / f"{ident}.txt"
    data = text.encode("utf-8")
    path.write_bytes(data)
    return Source(ident, kind, str(path), sha or hashlib.sha256(data).hexdigest())


def code(result):
    return result[0] if result else None


def test_the_cita_is_a_document_and_a_locator_that_may_have_commas():
    assert split_cita(" 0000320193-23-000106 , Item 1A, Risk Factors ") == (
        "0000320193-23-000106", "Item 1A, Risk Factors")
    assert split_cita("web-0123456789ab") == ("web-0123456789ab", "")
    assert split_cita("") == ("", "")


def test_a_quotation_in_the_cited_section_is_verified(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert verify("results of operations, financial condition", src, "item 1a") is None


def test_typography_case_and_line_breaks_are_not_differences(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company’s business, reputation, RESULTS OF OPERATIONS", src, "Item 1A") is None
    assert verify("stock price can be affected by a number", src, "Item 1A") is None  # across a line end


def test_an_em_dash_without_spaces_separates_words_and_a_hyphen_still_joins_them(tmp_path):
    text = "The company grew sales strongly\u2014driven by services revenue\u2014and margins improved.\n"
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("grew sales strongly", "driven by services revenue", "and margins improved",
                  "sales strongly\u2014driven by services revenue", "sales strongly - driven by services"):
        assert verify(quote, src, "") is None, quote
    hyphen = source(tmp_path, "The non-GAAP measures exclude one-off items.\n", "web-0123456789ac", "web")
    assert code(verify("GAAP measures exclude one-off items", hyphen, "")) == "citation_quote_not_found"


def test_one_word_changed_or_missing_is_not_the_quotation(tmp_path):
    src = source(tmp_path, FILING)
    assert code(verify("whether currently known", src, "Item 1A")) is None
    for altered in ("whether currently unknown or known", "whether not currently known or unknown",
                    "whether currently known and unknown"):
        assert code(verify(altered, src, "Item 1A")) == "citation_quote_not_found", altered


def test_a_quotation_from_another_section_is_there_but_not_where_it_says(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("markets smartphones", src, "Item 1A")
    assert code(result) == "citation_quote_elsewhere" and "Item 1A" in result[1]
    assert code(verify("markets smartphones", src, "Item 1")) is None


def test_an_item_ends_where_the_next_item_begins(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("none at this time", src, "Item 1B") is None
    assert code(verify("none at this time", src, "Item 1A")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 1B")) == "citation_quote_elsewhere"


def test_a_heading_that_is_no_item_covers_a_bounded_stretch(tmp_path):
    far = "Resumen ejecutivo\n" + "relleno de texto. " * 3000 + "\nfrase lejana del final del documento\n"
    src = source(tmp_path, "Resumen ejecutivo\nfrase cercana al principio\n" + far)
    assert verify("frase cercana al principio", src, "Resumen ejecutivo") is None
    assert code(verify("frase lejana del final", source(tmp_path, far), "Resumen ejecutivo")) \
        == "citation_quote_elsewhere"


def test_the_section_of_the_contents_does_not_hide_the_real_one(tmp_path):
    src = source(tmp_path, FILING_WITH_CONTENTS)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert code(verify("markets smartphones", src, "Item 1A")) == "citation_quote_elsewhere"


def test_a_section_may_be_named_by_its_heading(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Risk Factors") is None
    assert code(verify("whether currently known", src, "Business")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 9")) == "citation_section_missing"
    assert code(verify("whether currently known", src, "Legal Proceedings")) == "citation_section_missing"


def test_an_ellipsis_lets_the_pieces_be_apart_but_in_order(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company's business ... whether currently known", src, "Item 1A") is None
    assert verify("The Company's business [...] known or unknown", src, "Item 1A") is None
    assert verify("The Company's business … known or unknown", src, "Item 1A") is None
    assert code(verify("whether currently known ... The Company's business", src, "Item 1A")) \
        == "citation_quote_not_found"


WEB = ("Our net sales increased 8.5% in 2023. The non-GAAP measures exclude one-off items.\n"
       "Employees were 4500 at year end, up from 1,234,567 shares.")


def test_a_quotation_is_found_as_whole_words_not_as_a_piece_of_a_number_or_a_word(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% in 2023", src, "") is None
    assert code(verify("our net sales increased 8", src, "")) == "citation_quote_not_found"
    assert code(verify("net sales increased 8.5% in 20", src, "")) == "citation_quote_not_found"
    assert code(verify("GAAP measures exclude one-off items", src, "")) == "citation_quote_not_found"
    assert code(verify("5% in 2023. The non-GAAP measures", src, "")) == "citation_quote_not_found"
    assert code(verify("ales increased 8.5% in 2023", src, "")) == "citation_quote_not_found"
    assert code(verify("measures exclude one-off ite", src, "")) == "citation_quote_not_found"
    assert code(verify("were 4500 at year end, up from 1,234", src, "")) == "citation_quote_not_found"
    assert verify("the non-GAAP measures exclude one-off items", src, "") is None


def test_the_pieces_around_an_ellipsis_are_sentences_not_words(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% ... employees were 4500 at year end", src, "") is None
    for quote in ("our net sales … 4500", "our net sales increased 8.5% … 1,234,567 shares … in"):
        assert code(verify(quote, src, "")) == "citation_malformed", quote


def test_a_page_is_checked_against_that_page_only(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert verify("la caja neta crecio", src, "p. 1") is None
    assert verify("la deuda bajo", src, "p. 2") is None
    assert code(verify("la deuda bajo", src, "p. 1")) == "citation_quote_elsewhere"
    assert verify("la caja neta crecio. Segunda pagina", src, "pp. 1-2") is None
    assert verify("sin cambios", src, "pág. 3") is None


def test_a_page_that_does_not_exist_or_a_text_without_pages(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert code(verify("la caja", src, "p. 4")) == "citation_page_missing"
    assert code(verify("la caja", src, "p. 0")) == "citation_page_missing"
    assert code(verify("la caja", src, "pp. 3-2")) == "citation_page_missing"
    flat = source(tmp_path, FILING)
    assert code(verify("whether currently known", flat, "p. 3")) == "citation_locator_unsupported"


def test_the_stored_text_must_be_the_one_the_run_recorded(tmp_path):
    src = source(tmp_path, FILING, sha="0" * 64)
    assert code(verify("whether currently known", src, "Item 1A")) == "citation_text_changed"
    gone = Source("0000320193-23-000106", "sec_filing", str(tmp_path / "none.txt"), "0" * 64)
    assert code(verify("whether currently known", gone, "Item 1A")) == "citation_text_missing"
    nothing = Source("x", "sec_filing", None, None)
    assert code(verify("whether currently known", nothing, "Item 1A")) == "citation_text_missing"


def test_a_filing_is_cited_with_a_place_and_a_web_source_with_its_id_or_nothing(tmp_path):
    filing = source(tmp_path, FILING)
    assert code(verify("whether currently known", filing, "")) == "citation_malformed"
    web = source(tmp_path, FILING, "web-0123456789ab", "web")
    assert verify("whether currently known", web, "") is None
    assert verify("whether currently known", web, "web-0123456789ab") is None
    assert verify("markets smartphones", web, "Item 1") is None
    assert code(verify("markets smartphones", web, "Item 1A")) == "citation_quote_elsewhere"


@pytest.mark.parametrize("quote", ["", "...", "[...]", " … "])
def test_a_quotation_with_no_words_is_malformed(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, FILING), "Item 1A")) == "citation_malformed"
```

Fichero `tests/test_cite_check.py`:

```python
"""Rule 3 of ``check-note``: a quotation is where its citation says it is."""

import hashlib

from test_notecheck import run as engine_run

from valor.notecheck import check_note

DOC = "0000320193-23-000106"
TEXT = """Item 1. Business
The Company designs smartphones.
Item 1A. Risk Factors
The Company expects to spend $1.2 billion in 2024 on new facilities, and 45 days of inventory.
Item 1B. Unresolved Staff Comments
None.
"""


def run_with(tmp_path, text=TEXT):
    path = tmp_path / "doc.txt"
    path.write_text(text, encoding="utf-8")
    run = engine_run()
    run["documents"] = [{"id": DOC, "kind": "sec_filing", "url": "https://x", "filed": "2023-11-03",
                         "text_path": str(path), "text_sha256": hashlib.sha256(text.encode()).hexdigest()}]
    run["snapshots"] = []
    return run


def codes(note, run):
    return [(f.rule, f.code, f.line) for f in check_note(note, run).findings]


QUOTE = "The Company expects to spend $1.2 billion in 2024 on new facilities"


def test_a_quotation_in_its_section_passes_and_its_numbers_need_no_other_source(tmp_path):
    run = run_with(tmp_path)
    result = check_note(f"Dice la empresa: «{QUOTE}» [cita: {DOC}, Item 1A].\n", run)
    assert result.ok and result.counts["citations"] == 1 and result.counts["citations_verified"] == 1
    assert result.counts["uncited"] == 0


def test_the_three_kinds_of_quotation_marks_are_quotations(tmp_path):
    run = run_with(tmp_path)
    for left, right in (("«", "»"), ("“", "”"), ('"', '"')):
        note = f"{left}{QUOTE}{right} [cita: {DOC}, Item 1A]\n"
        assert codes(note, run) == [], left


def test_a_quotation_that_is_not_in_the_cited_section_fails_on_its_line(tmp_path):
    run = run_with(tmp_path)
    note = f"Intro.\n\n«{QUOTE}» [cita: {DOC}, Item 1]\n"
    assert codes(note, run) == [(3, "citation_quote_elsewhere", 3)]


def test_a_quotation_with_a_changed_figure_fails_even_if_the_citation_is_right(tmp_path):
    run = run_with(tmp_path)
    altered = QUOTE.replace("$1.2 billion", "$1.5 billion")
    assert codes(f"«{altered}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_quote_not_found", 1)]


def test_a_citation_of_a_document_the_run_does_not_have_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: 0000000000-00-000000, Item 1A]\n", run) == [
        (3, "citation_unknown_document", 1)]
    assert codes(f"«{QUOTE}» [cita: , Item 1A]\n", run) == [(3, "citation_unknown_document", 1)]


def test_a_citation_without_its_quotation_fails(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"Cierto [cita: {DOC}, Item 1A].\n", run) == [(3, "citation_without_quote", 1)]


def test_a_citation_that_is_not_closed_is_malformed(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A\n", run)[0][1] == "citation_malformed"


def test_a_long_quotation_without_citation_fails_and_a_short_one_does_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Su «ventaja competitiva» es amplia.\n", run) == []
    assert codes("Dijo «la empresa gasta mucho en nuevas fábricas».\n", run) == [
        (3, "quote_without_citation", 1)]


def test_five_words_is_a_quotation_that_needs_its_citation_and_four_is_not(tmp_path):
    run = run_with(tmp_path)
    assert codes("Es «una empresa muy bien gestionada».\n", run) == [(3, "quote_without_citation", 1)]
    assert codes("Es «una empresa bien gestionada».\n", run) == []


def test_a_quotation_with_a_number_and_no_citation_fails_twice(tmp_path):
    run = run_with(tmp_path)
    found = codes("Dijo «gastará 1,2 mil millones en nuevas instalaciones».\n", run)
    assert sorted(f[1] for f in found) == ["quote_without_citation", "uncited_number"]


def test_a_quotation_inside_a_comment_is_not_read(tmp_path):
    run = run_with(tmp_path)
    assert codes(f"<!-- «{QUOTE}» sin cita -->\nTexto.\n", run) == []


def test_the_text_the_run_recorded_must_still_be_the_stored_one(tmp_path):
    run = run_with(tmp_path)
    (tmp_path / "doc.txt").write_text(TEXT + "Item 2.\n", encoding="utf-8")
    assert codes(f"«{QUOTE}» [cita: {DOC}, Item 1A]\n", run) == [(3, "citation_text_changed", 1)]


def test_a_snapshot_is_cited_by_its_id(tmp_path):
    run = run_with(tmp_path)
    run["snapshots"] = [{"id": "web-0123456789ab", "text_path": run["documents"][0]["text_path"],
                         "text_sha256": run["documents"][0]["text_sha256"]}]
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab]\n", run) == []
    assert codes(f"«{QUOTE}» [cita: web-0123456789ab, web-0123456789ab]\n", run) == []
```

Fichero `tests/test_citation_cli.py`:

```python
"""Snapshot, cite, check: the whole path of a web source, offline, on the run file of Apple."""

import json

import pymupdf
from run_support import World

from valor.cli import main
from valor.http import seed_cache

PAGE = ("<html><body><h1>Resultados del trimestre</h1><p>La compañía publicó unos resultados récord "
        "y anunció un programa de recompra de acciones por valor de diez mil millones. "
        "Los ingresos crecieron con fuerza en todas las regiones del grupo.</p></body></html>")
QUOTE = "anunció un programa de recompra de acciones"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def snapshot(world: World, tmp_path, url, body, run=None):
    seed_cache(tmp_path / "data" / "cache", url, body, "2026-10-22")
    run = run or world.copy_to(tmp_path)
    assert main(["snapshot", url, "--run", str(run), "--tier", "B"], env=env(tmp_path)) == 0
    return run


def check(tmp_path, run, text, capsys):
    note = tmp_path / "nota.md"
    note.write_text("{{valor-table:summary_figures}}\n\n" + text, encoding="utf-8")  # a note carries it
    assert main(["render-note", str(note), str(run)], env=env(tmp_path)) == 0
    capsys.readouterr()
    code = main(["check-note", str(note), str(run)], env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


def snapshot_id(run):
    return json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["id"]


def test_a_quotation_of_a_stored_page_is_checked_against_the_snapshot(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    capsys.readouterr()
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 0 and out["ok"] and out["counts"]["citations_verified"] == 1
    code, out = check(tmp_path, run, f"«{QUOTE.replace('recompra', 'venta')}» [cita: {ident}]\n", capsys)
    assert code == 1 and [(f["rule"], f["code"]) for f in out["findings"]] == [
        (3, "citation_quote_not_found")]


def test_a_page_of_a_stored_pdf_is_the_page_of_the_pdf(aapl_world, tmp_path, capsys):
    doc = pymupdf.open()
    for text in ("Primera pagina. La caja neta crecio durante el ejercicio de forma sostenida. " * 3,
                 "Segunda pagina. La deuda financiera bajo durante el ejercicio de forma clara. " * 3):
        doc.new_page().insert_textbox(pymupdf.Rect(40, 40, 555, 800), text, fontsize=9)
    run = snapshot(aapl_world, tmp_path, "https://example.com/r.pdf", doc.tobytes())
    ident = snapshot_id(run)
    where = f"[cita: {ident}, p. "
    code, _ = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}2]\n", capsys)
    assert code == 0
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}1]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_quote_elsewhere"
    code, out = check(tmp_path, run, f"«La deuda financiera bajo durante el ejercicio» {where}7]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_page_missing"


def test_a_snapshot_whose_file_was_edited_after_the_run_is_caught(aapl_world, tmp_path, capsys):
    run = snapshot(aapl_world, tmp_path, "https://example.com/r", PAGE.encode())
    ident = snapshot_id(run)
    text_file = tmp_path / "data" / "snapshots" / ident / "text.txt"
    text_file.write_text(text_file.read_text(encoding="utf-8") + "Un parrafo añadido a mano.\n",
                         encoding="utf-8")
    code, out = check(tmp_path, run, f"«{QUOTE}» [cita: {ident}]\n", capsys)
    assert code == 1 and out["findings"][0]["code"] == "citation_text_changed"
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_citations.py tests/test_cite_check.py tests/test_citation_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.citations'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/citations.py`:

```python
"""Citations: a quotation in a note, the document it says it comes from, and whether it is there.

A quotation is written ``«text» [cita: <document>, <locator>]`` (curly or straight double quotes
work too). ``<document>`` is the id of a filing in the run (``documents``: its accession number) or
of a web snapshot (``snapshots``: ``web-...``). ``<locator>`` is ``p. N`` (or ``pp. N-M``) for a
text with pages, a section for a filing (``Item 1A``, or the text of its heading), or, for a web
source, the snapshot id again or nothing at all. ``check-note`` calls ``verify`` for each one: the
quoted words must occur, in order, in the text the engine stored, inside the cited page or section.
Both sides go through ``normalise_for_match`` (case, quotes, dashes, spaces), so a typographic
difference is not a difference; a missing word is. An ellipsis (``...``, ``…``, ``[...]``) inside a
quotation lets its pieces be apart, in order; each piece has at least ``MIN_PIECE_WORDS`` words, so
that the ellipsis joins sentences and not words picked out of them. A piece is found as whole words:
``8`` is not in ``8.5 %`` and ``GAAP`` is not in ``non-GAAP``.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.documents import normalise_for_match

CITA = re.compile(r"\[cita:([^\]\n]*)\]")
_PARAGRAPH = r"(?:(?!\n[ \t]*\n)[^%s])+"
QUOTE = re.compile(rf'«{_PARAGRAPH % "»"}»|“{_PARAGRAPH % "”"}”|"[^"\n]+"')
QUOTED = re.compile(rf"(?P<quote>{QUOTE.pattern})[ \t]*[.,;]?[ \t]*(?P<cita>{CITA.pattern})")
STRAY_CITA = re.compile(r"\[cita\b[^\]\n]*(?:\]|$)", re.M)
QUOTE_WORDS = 5  # a quotation of this many words or more must carry its citation
MIN_PIECE_WORDS = 3  # the pieces of a quotation with an ellipsis
SECTION_CHARS = 40_000  # a section named by a heading of its own runs this far at most
PAGE = re.compile(r"(?:pp?|págs?)\.?\s*(\d+)(?:\s*[-–]\s*(\d+))?", re.I)
FAMILY = re.compile(r"(item|part|section|chapter|note|article|parte|sección|capítulo|nota|artículo)"
                    r"\s+([0-9]+[a-z]?|[ivxlc]+)\b")
ELLIPSIS = re.compile(r"\[?\s*(?:\.\.\.|…)\s*\]?")


def split_cita(inner: str) -> tuple[str, str]:
    """``(document, locator)`` of what is inside ``[cita: ...]``; the locator may be empty."""
    document, _, locator = inner.partition(",")
    return document.strip(), locator.strip()


@dataclass(frozen=True)
class Source:
    id: str
    kind: str  # the kind of document, or "web"
    path: str | None
    sha256: str | None


class SourceProblem(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sources_of(run: dict[str, Any]) -> dict[str, Source]:
    found = {d["id"]: Source(d["id"], d.get("kind", "document"), d.get("text_path"), d.get("text_sha256"))
             for d in run.get("documents", [])}
    for s in run.get("snapshots", []):
        found[s["id"]] = Source(s["id"], "web", s.get("text_path"), s.get("text_sha256"))
    return found


def load_text(source: Source) -> str:
    """The stored text, or the reason it cannot be trusted: it is gone, or it is not the text the run
    was made with."""
    if not source.path or not source.sha256:
        raise SourceProblem("citation_text_missing", f"{source.id} has no stored text in this run")
    try:
        data = Path(source.path).read_bytes()
    except OSError as exc:
        raise SourceProblem("citation_text_missing",
                            f"{source.id}: the stored text cannot be read ({exc.strerror or exc})") from exc
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise SourceProblem("citation_text_changed", f"{source.id}: the stored text is not the one the run "
                            "recorded (its hash differs); fetch the document again and rerun report-tables")
    return data.decode("utf-8")


def _pieces(quote: str) -> list[str]:
    return [p for p in (normalise_for_match(part) for part in ELLIPSIS.split(quote)) if p]


def occurs(pieces: list[str], haystack: str) -> bool:
    """Every piece in ``haystack`` (already normalised), each after the end of the one before. A piece
    does not start inside a word or a number and does not end inside one (``8`` is not in ``8.5``)."""
    position = 0
    for piece in pieces:
        found = re.compile(r"(?<![\w.,-])" + re.escape(piece) + r"(?!\w|[.,]\d)").search(haystack, position)
        if found is None:
            return False
        position = found.end()
    return True


def _pages(text: str, locator: str) -> str | None:
    """The normalised text of the cited pages; ``None`` if the locator is not a page."""
    m = PAGE.fullmatch(locator)
    if not m:
        return None
    pages = text.split("\f")
    if len(pages) == 1:
        raise SourceProblem("citation_locator_unsupported",
                            "this text has no page breaks: cite the section instead of a page")
    first, last = int(m[1]), int(m[2] or m[1])
    if not 1 <= first <= last <= len(pages):
        raise SourceProblem("citation_page_missing", f"{locator}: the text has {len(pages)} pages")
    return normalise_for_match(" ".join(pages[first - 1:last]))


def _section(text: str, locator: str) -> str:
    """The normalised text of the cited section. ``Item 1A`` (or ``Part``, ``Nota``...) is the line that
    starts so; a heading (``Risk Factors``) is a short line that holds those words. A section that
    starts at ``Item 1A`` runs to the next ``Item`` of another number; one that starts at a line with
    no such number runs to the next line with the same words, or ``SECTION_CHARS`` at most. When the
    heading is also in the table of contents, every occurrence counts: the one of the contents is a
    line long and holds no quotation."""
    wanted = normalise_for_match(locator)
    flat = text.replace("\f", "\n")
    family = FAMILY.fullmatch(wanted)
    found: list[tuple[int, Any]] = []  # (offset, the family match of that line, if any)
    others: list[tuple[int, Any]] = []
    offset = 0
    for line in flat.split("\n"):
        norm = normalise_for_match(line)
        own = FAMILY.match(norm)
        if family:
            if own and own[1] == family[1]:
                (found if own[2] == family[2] else others).append((offset, own))
        elif norm and wanted in norm and len(norm) <= len(wanted) + 15:
            found.append((offset, own))
        elif own:
            others.append((offset, own))
        offset += len(line) + 1
    if not found:
        raise SourceProblem("citation_section_missing",
                            f"{locator!r} is not the start of a line of this text")
    spans = []
    for start, own in found:
        if own:  # the line says "Item 1A": the section is the item
            stops = [o for o, m in [*others, *found] if o > start and m and m[1] == own[1] and m[2] != own[2]]
            limit = len(flat)
        else:
            stops = [o for o, _ in found if o > start]
            limit = min(len(flat), start + SECTION_CHARS)
        spans.append(flat[start:min([*stops, limit])])
    return normalise_for_match("\n".join(spans))


def verify(quote: str, source: Source, locator: str) -> tuple[str, str] | None:
    """``None`` if the quotation is in the cited place; otherwise ``(code, message)``."""
    pieces = _pieces(quote)
    if not pieces:
        return "citation_malformed", "the quotation has no words"
    short = [p for p in pieces if len(p.split()) < MIN_PIECE_WORDS]
    if len(pieces) > 1 and short:
        return "citation_malformed", (f"each piece around an ellipsis needs {MIN_PIECE_WORDS} words at "
                                      f"least ({short[0]!r} has fewer): quote the sentence, not words "
                                      "picked out of it")
    try:
        text = load_text(source)
        whole = normalise_for_match(text.replace("\f", " "))
        if not locator or locator == source.id:
            if source.kind != "web":
                return "citation_malformed", f"{source.id}: a filing is cited with a page or a section"
            place = whole
        else:
            place = _pages(text, locator)
            if place is None:
                place = _section(text, locator)
    except SourceProblem as exc:
        return exc.code, str(exc)
    if occurs(pieces, place):
        return None
    if occurs(pieces, whole):
        return ("citation_quote_elsewhere",
                f"the quotation is in {source.id}, but not in {locator}: cite where it is")
    return "citation_quote_not_found", f"the quotation does not occur in {source.id}"
```

En `src/valor/documents.py`, sustituye:

```python
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip().casefold()
```

por:

```python
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    # an em dash is a break between words, not a hyphen joining them (``non-GAAP`` stays one word); only
    # the comparison does this: ``fold_typography`` also cleans the text that is stored
    return re.sub(r"\s+", " ", fold_typography(text.replace("\u2014", " - "))).strip().casefold()
```

En `src/valor/notecheck.py`, sustituye:

```python
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited text (``citations``, when the run has any);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
```

por:

```python
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited page or section of the stored text of a
   document or snapshot of the run (``citations``);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
```

En `src/valor/notecheck.py`, sustituye:

```python

from valor.notes import ANCHOR, line_of
```

por:

```python

from valor.citations import (
    CITA,
    QUOTE,
    QUOTE_WORDS,
    QUOTED,
    STRAY_CITA,
    sources_of,
    split_cita,
    verify,
)
from valor.notes import ANCHOR, line_of
```

En `src/valor/notecheck.py`, sustituye:

```python
    counts = {"anchors": 0, "tables": 0, "external_markers": 0, "numbers_allowed_by_pattern": 0,
              "years": 0, "numbers_in_external": 0, "uncited": 0}
```

por:

```python
    counts = {"anchors": 0, "tables": 0, "citations": 0, "citations_verified": 0, "external_markers": 0,
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0}
```

En `src/valor/notecheck.py`, sustituye:

```python
        live.blank(comment.start(), comment.end())
    clauses = _externals(live, run, result, counts)
```

por:

```python
        live.blank(comment.start(), comment.end())
    # after the comments (a quotation in one is not read) and before the marks
    _citations(live, run, result, counts)
    clauses = _externals(live, run, result, counts)
```

En `src/valor/notecheck.py`, sustituye:

```python

def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
```

por:

```python

def _citations(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 3: each quotation with its ``[cita: ...]`` is in the cited page or section of the stored text.
    A claimed quotation is blanked, with its marker, so the numbers inside it need no other source."""
    sources = sources_of(run)
    text = live.live()

    def report(code: str, position: int, token: str, message: str) -> None:
        result.findings.append(Finding(3, code, line_of(live.original, position), token[:80], message))

    for m in QUOTED.finditer(text):
        counts["citations"] += 1
        document, locator = split_cita(CITA.fullmatch(m["cita"])[1])
        source = sources.get(document)
        if source is None:
            report("citation_unknown_document", m.start(), m["cita"],
                   f"{document or '(nothing)'!r} is neither a document nor a snapshot of this run")
        elif problem := verify(m["quote"][1:-1], source, locator):
            report(problem[0], m.start(), m["cita"], problem[1])
        else:
            counts["citations_verified"] += 1
        live.blank(m.start(), m.end())
    text = live.live()
    for m in CITA.finditer(text):
        report("citation_without_quote", m.start(), m[0],
               "a [cita: ...] must come right after the quotation it supports, in «...»")
        live.blank(m.start(), m.end())
    text = live.live()
    for m in STRAY_CITA.finditer(text):
        report("citation_malformed", m.start(), m[0],
               "a citation is [cita: <documento>, <lugar>] on one line")
        live.blank(m.start(), m.end())
    text = live.live()
    for m in QUOTE.finditer(text):
        if len(re.findall(r"\w+", m[0])) >= QUOTE_WORDS:
            report("quote_without_citation", m.start(), m[0],
                   "a quotation of five words or more needs its [cita: <documento>, <lugar>]")


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_citations.py tests/test_cite_check.py tests/test_citation_cli.py tests/test_notecheck.py tests/test_check_cli.py
.venv/bin/ruff check -q .
```

Esperado: las 37 pruebas nuevas pasan, las de las tareas 11 y 12 siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "    if len(pages) == 1:"
new = "    if False:"
tests = ["tests/test_citations.py"]
note = "a page is cited in a text that has no pages"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if not 1 <= first <= last <= len(pages):"
new = "if not first <= last:"
tests = ["tests/test_citations.py"]
note = "a page that does not exist is an empty page"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if hashlib.sha256(data).hexdigest() != source.sha256:"
new = "if False:"
tests = ["tests/test_citations.py", "tests/test_citation_cli.py"]
note = "a stored text that changed is trusted"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "pages[first - 1:last]"
new = "pages[first - 1:]"
tests = ["tests/test_citations.py"]
note = "a page citation covers every page after it"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "        position = found.end()"
new = "        position = 0"
tests = ["tests/test_citations.py"]
note = "the pieces of an elided quotation may come in any order"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "    if occurs(pieces, whole):"
new = "    if False:"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation from elsewhere is reported as missing"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "m[1] == own[1] and m[2] != own[2]]"
new = "False]"
tests = ["tests/test_citations.py"]
note = "an item runs to the end of the document"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "limit = min(len(flat), start + SECTION_CHARS)"
new = "limit = len(flat)"
tests = ["tests/test_citations.py"]
note = "a heading's section has no bound"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "len(norm) <= len(wanted) + 15"
new = "len(norm) <= len(wanted) + 1500"
tests = ["tests/test_citations.py"]
note = "any long line that mentions the heading starts a section"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "            counts[\"citations_verified\"] += 1\n        live.blank(m.start(), m.end())"
new = "            counts[\"citations_verified\"] += 1"
tests = ["tests/test_cite_check.py"]
note = "the numbers of a verified quotation need another source"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "len(re.findall(r\"\\w+\", m[0])) >= QUOTE_WORDS"
new = "len(re.findall(r\"\\w+\", m[0])) > QUOTE_WORDS"
tests = ["tests/test_cite_check.py"]
note = "five words is not yet a quotation"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "for m in STRAY_CITA.finditer(text):"
new = "for m in []:"
tests = ["tests/test_cite_check.py"]
note = "an unclosed citation is ignored"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "        if source is None:\n            report(\"citation_unknown_document\""
new = "        if False:\n            report(\"citation_unknown_document\""
tests = ["tests/test_cite_check.py"]
note = "a citation of an unknown document passes"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "    for comment in COMMENT.finditer(live.live()):  # invisible: it carries no figure and no marker\n"
new = "    for comment in []:\n"
tests = ["tests/test_cite_check.py"]
note = "a quotation inside a comment is read"

[[mutation]]
task = "p3-13"
file = "src/valor/notecheck.py"
old = "    _citations(live, run, result, counts)\n"
new = ""
tests = ["tests/test_cite_check.py", "tests/test_citation_cli.py"]
note = "citations are not checked"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "+ r\"(?!\\w|[.,]\\d)\")"
new = "+ \"\")"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation may end in the middle of a word or of a number"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "r\"(?<![\\w.,-])\" + "
new = ""
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a quotation may start in the middle of a word or of a number"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "MIN_PIECE_WORDS = 3"
new = "MIN_PIECE_WORDS = 1"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "an ellipsis may join words picked out of a text"

[[mutation]]
task = "p3-13"
file = "src/valor/citations.py"
old = "if len(pieces) > 1 and short:"
new = "if False:"
tests = ["tests/test_citations.py", "tests/test_cite_check.py"]
note = "a short piece around an ellipsis passes"

[[mutation]]
task = "p3-13"
file = "src/valor/documents.py"
old = "fold_typography(text.replace(\"\\u2014\", \" - \"))"
new = "fold_typography(text)"
tests = ["tests/test_citations.py"]
note = "an em dash without spaces glues the words it separates"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-13
```

Esperado: veinte líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Una sale `KILLED (error: AttributeError)`: sin la rama del documento desconocido, el código intenta usar `None` como fuente.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/citations.py src/valor/notecheck.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): check-note verifies each quotation in the page or section it cites"
```

Esperado: ningún `failed` y `ruff` sin salida.

