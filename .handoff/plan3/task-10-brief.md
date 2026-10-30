### Task 10: `valor render-note`: las referencias se vuelven cifras del motor

La spec (paso 6 y 7 del procedimiento) dice que toda cifra del motor en la prosa se escribe como referencia, nunca como número tecleado, y que `render-note` «sustituye cada referencia por el valor del motor y su marca» dejando un ancla invisible con (línea, año). Esta tarea es ese comando y el primero que trabaja sobre ficheros: no abre el almacén ni pide el User-Agent de la SEC.

Decisiones fuera de la spec:

1. **La ancla es un comentario HTML alrededor del texto**: `<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->` (sin año: `<!--valor:market.per-->`). No se ve en Markdown ni en el PDF, sobrevive a cualquier editor y `check-note` (tarea 11) la lee con una sola expresión regular. Va en una línea: una ancla que cruza un salto no se reconoce.
2. **Se escribe la nota en su sitio**, de forma atómica, y solo si cambia. Es lo que dice la spec (`render-note <note.md> <run.json>` sin salida aparte) y deja un único fichero que el redactor sigue editando: las referencias ya hechas son anclas, y volver a ejecutar el comando **refresca** el texto de cada ancla desde la corrida. Las tablas ya pegadas **no** se refrescan: que una tabla pegada difiera de la del motor es justo lo que `check-note` tiene que ver.
3. **Todo o nada, y todos los errores a la vez.** Si una referencia no se resuelve, la nota no se toca y el error JSON (`render_failed`) trae la lista `issues` con línea, texto, código y mensaje de cada una (códigos de la tarea 9, más `unknown_table` y `malformed_reference`). Una pasada del redactor las arregla todas.
4. **`{{valor-table:<nombre>}}` inserta la tabla de la corrida**, con sus anclas de tabla. La spec dice «tablas del motor pegadas sin cambios»; pegarlas a mano desde la salida de `report-tables` sigue valiendo, el marcador evita el copiar y pegar.
5. **Los comandos sobre ficheros no construyen el contexto** (`on_files=True` en el parser): `render-note`, y después `check-note`, `snapshot`, `render-pdf` y `check-pdf`. Con el contexto, un comando de ficheros habría abierto la base de datos y exigido `VALOR_SEC_USER_AGENT` sin necesitar ninguna de las dos.
6. **Las notas se leen con saltos de línea LF**: una nota guardada por un editor de Windows (la bóveda vive en OneDrive) con `\r\n` se lee igual y se escribe con `\n`. Un solo formato evita que una comparación byte a byte falle por los saltos.

**Files:**
- Create: `src/valor/notes.py`, `tests/test_notes.py`, `tests/test_note_cli.py`
- Modify: `src/valor/cli.py`, `src/valor/runfile.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `references.resolve`, `RefError`; `runfile.load_run`, `write_json`.
- Produces: `valor.notes`: `REFERENCE`, `TABLE_PLACEHOLDER`, `ANCHOR`, `TABLE_BLOCK` (expresiones regulares de la sintaxis; la tarea 11 las reutiliza), `anchor(ref_id, year, text)`, `line_of(text, position)`, `render_note(text, run) -> Rendered(text, references, refreshed, tables)`, `RenderError(issues)`, `RenderIssue(line, text, code, message)`. `runfile.write_text(path, text)` (atómico). En `cli`: `_read_text(path, what)` (LF) y el comando `render-note` con `on_files=True`; el error JSON `run_file` para un fichero de corrida ilegible.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_notes.py`:

```python
"""``render-note``: references in, anchors and tables out."""

import pytest
from test_references import stubs

from valor.notes import ANCHOR, RenderError, render_note
from valor.references import build_references

TABLE = "<!-- valor-table:summary_figures -->\n**Cifras**\n\n| a | b |\n<!-- /valor-table:summary_figures -->"


def run():
    return {"references": build_references(*stubs()), "tables": {"summary_figures": TABLE},
            "order": ["summary_figures"]}


def test_a_reference_becomes_an_anchor_with_the_text_of_the_engine():
    out = render_note("Las ventas fueron {{valor:line.revenue:2023}} en 2023.", run())
    assert out.text == ("Las ventas fueron <!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor--> "
                        "en 2023.")
    assert (out.references, out.refreshed, out.tables) == (1, 0, [])


def test_a_figure_of_today_has_no_year_in_its_anchor():
    out = render_note("PER {{valor:market.per}}.", run())
    assert out.text == "PER <!--valor:market.per-->30,0x Q<!--/valor-->."


def test_the_name_without_namespace_is_written_in_full_in_the_anchor():
    out = render_note("{{valor:revenue:2022}}", run())
    assert out.text == "<!--valor:line.revenue@2022-->100,0 M USD ✓<!--/valor-->"


def test_a_table_placeholder_is_the_table_of_the_run_to_the_letter():
    out = render_note("Antes\n\n{{valor-table:summary_figures}}\n\nDespués", run())
    assert out.text == f"Antes\n\n{TABLE}\n\nDespués" and out.tables == ["summary_figures"]


def test_rendering_a_rendered_note_changes_nothing():
    once = render_note("{{valor:line.revenue:2023}} y {{valor:market.per}}\n{{valor-table:summary_figures}}",
                       run())
    twice = render_note(once.text, run())
    assert twice.text == once.text and twice.references == 0 and twice.refreshed == 2


def test_an_anchor_that_went_stale_is_written_again_from_the_run():
    stale = "<!--valor:line.revenue@2023-->999,0 M USD ✓<!--/valor-->"
    out = render_note(stale, run())
    assert out.text == "<!--valor:line.revenue@2023-->120,0 M USD ✓<!--/valor-->" and out.refreshed == 1


def test_a_pasted_table_is_not_touched_even_if_it_is_not_the_one_of_the_run():
    pasted = TABLE.replace("| a | b |", "| a | c |")
    assert render_note(pasted, run()).text == pasted  # check-note is the one that compares it


def test_every_problem_is_reported_on_its_line_and_none_is_rendered():
    note = ("uno {{valor:line.revenue:2023}}\n"
            "dos {{valor:nothing:2023}}\n"
            "tres {{valor:line.revenue}}\n"
            "cuatro {{valor:line.eps_diluted:2023}}\n"
            "cinco {{valor-table:nope}}\n"
            "seis {{valor:Revenue:2023}}\n"
            "siete {{ valor:line.revenue:2023 }}\n")
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    got = [(i.line, i.code) for i in err.value.issues]
    assert got == [(2, "unknown_reference"), (3, "year_required"), (4, "reference_without_value"),
                   (5, "unknown_table"), (6, "malformed_reference"), (7, "malformed_reference")]
    assert "line 2" in str(err.value)


def test_the_lines_reported_are_those_of_the_note_even_after_a_table_was_inserted():
    note = "{{valor-table:summary_figures}}\n{{valor:nothing:2023}}"
    with pytest.raises(RenderError) as err:
        render_note(note, run())
    assert [i.line for i in err.value.issues] == [2]


def test_an_anchor_is_a_single_line_so_a_stray_close_cannot_swallow_a_paragraph():
    text = "<!--valor:line.revenue@2023-->\n120,0 M USD ✓<!--/valor-->"
    assert not ANCHOR.search(text)
```

Fichero `tests/test_note_cli.py`:

```python
"""``valor render-note`` on Apple: in place, all or nothing, and without the store."""

import json

from run_support import World

from valor.cli import main

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
        "{{valor-table:summary_figures}}\n")


def render(world: World, tmp_path, note_text=NOTE, run_path=None, env=None):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(note_text, encoding="utf-8")
    run = run_path or world.copy_to(tmp_path)
    env = env or {"VALOR_DATA_DIR": str(tmp_path / "nowhere")}
    return note, main(["render-note", str(note), str(run)], env=env)


def test_the_note_is_rewritten_in_place_with_the_figures_and_tables_of_the_run(aapl_world, tmp_path, capsys):
    note, code = render(aapl_world, tmp_path)
    out = json.loads(capsys.readouterr().out)
    text = note.read_text(encoding="utf-8")
    assert code == 0 and out == {"note": str(note), "references_rendered": 1, "anchors_refreshed": 0,
                                 "tables_inserted": ["summary_figures"]}
    assert "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->" in text
    assert aapl_world.run["tables"]["summary_figures"] in text
    assert "{{" not in text and not (tmp_path / "Apple (AAPL) 2026-10-22.md.tmp").exists()


def test_it_needs_neither_the_store_nor_the_sec_user_agent(aapl_world, tmp_path, capsys):
    _, code = render(aapl_world, tmp_path, env={"VALOR_DATA_DIR": str(tmp_path / "no-data")})
    capsys.readouterr()
    assert code == 0 and not (tmp_path / "no-data").exists()  # not even the folder of the database


def test_a_note_with_a_bad_reference_is_left_exactly_as_it_was(aapl_world, tmp_path, capsys):
    text = NOTE + "y {{valor:line.revenue:1999}}\n"
    note, code = render(aapl_world, tmp_path, text)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "render_failed"
    assert out["issues"] == [{"line": 6, "text": "{{valor:line.revenue:1999}}",
                              "code": "year_not_available", "message": out["issues"][0]["message"]}]
    assert note.read_text(encoding="utf-8") == text


def test_a_run_file_that_is_not_one_is_said_so(aapl_world, tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text('{"format": "other"}', encoding="utf-8")
    _, code = render(aapl_world, tmp_path, run_path=bad)
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    _, code = render(aapl_world, tmp_path, run_path=tmp_path / "missing.json")
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"


def test_a_note_that_does_not_exist_is_an_io_error(aapl_world, tmp_path, capsys):
    code = main(["render-note", str(tmp_path / "none.md"), str(aapl_world.run_path)],
                env={"VALOR_DATA_DIR": str(tmp_path)})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "io"


def test_a_note_saved_with_windows_line_ends_is_read_and_written_with_unix_ones(aapl_world, tmp_path, capsys):
    note = tmp_path / "n.md"
    note.write_bytes(b"uno {{valor:line.revenue:2023}}\r\ndos\r\n")
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    capsys.readouterr()
    assert code == 0 and b"\r" not in note.read_bytes()


def test_rendering_twice_writes_nothing_the_second_time(aapl_world, tmp_path, capsys):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()
    first = note.stat().st_mtime_ns
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and (out["references_rendered"], out["anchors_refreshed"]) == (0, 1)
    assert note.stat().st_mtime_ns == first
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_notes.py tests/test_note_cli.py
```

Esperado: `1 error` de recogida: `ModuleNotFoundError: No module named 'valor.notes'`; `pytest` se detiene ahí y no corre las del comando.

- [ ] **Step 3: Implementar**

Fichero `src/valor/notes.py`:

```python
"""The syntax of a note and ``render-note``: references in, anchors and tables out.

A note is Markdown written in Spanish. The engine's figures never appear in it as typed numbers:

* ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a figure of today) becomes
  ``<!--valor:<id>@<FY>-->383.285,0 M USD ✓<!--/valor-->``: the text is the engine's, the comment
  is the invisible anchor ``check-note`` reads back (which line, which year);
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``).

Rendering again is harmless: an anchor already there is refreshed from the run, a table already
pasted is left as it is (``check-note`` compares it byte for byte).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from valor.references import RefError, resolve

ID = r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*"
REFERENCE = re.compile(r"\{\{valor:(" + ID + r")(?::(\d{4}))?\}\}")
TABLE_PLACEHOLDER = re.compile(r"\{\{valor-table:([a-z0-9_]+)\}\}")
ANCHOR = re.compile(r"<!--valor:(" + ID + r")(?:@(\d{4}))?-->(.*?)<!--/valor-->")
ANCHOR_OPEN = "<!--valor:{id}{at}-->"
ANCHOR_CLOSE = "<!--/valor-->"
TABLE_BLOCK = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->\n.*?\n<!-- /valor-table:\1 -->", re.S)
ANY_PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}\}?")  # anything that looks like one


@dataclass(frozen=True)
class RenderIssue:
    line: int
    text: str
    code: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"line": self.line, "text": self.text, "code": self.code, "message": self.message}


class RenderError(Exception):
    """Nothing was rendered: ``issues`` says why, all of them, so one pass fixes the note."""

    def __init__(self, issues: list[RenderIssue]):
        super().__init__(f"{len(issues)} reference(s) cannot be rendered: "
                         + "; ".join(f"line {i.line}: {i.text} ({i.code})" for i in issues))
        self.issues = issues


@dataclass(frozen=True)
class Rendered:
    text: str
    references: int  # placeholders turned into anchors
    refreshed: int  # anchors that were already there, written again from the run
    tables: list[str]  # the tables inserted, by name


def anchor(ref_id: str, year: str | None, text: str) -> str:
    at = f"@{year}" if year else ""
    return ANCHOR_OPEN.format(id=ref_id, at=at) + text + ANCHOR_CLOSE


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def render_note(text: str, run: dict[str, Any]) -> Rendered:
    """The note with every reference an anchor, every anchor fresh and every table placeholder the
    table of the run. The passes that keep the number of lines come first, so every issue is
    reported on the line it has in the note as it was written."""
    issues: list[RenderIssue] = []
    references, tables = run["references"], run["tables"]
    done = {"references": 0, "refreshed": 0}
    inserted: list[str] = []

    def figure(kind: str):
        def handle(match: re.Match[str], line: int) -> str:
            try:
                ref_id, cell = resolve(references, match[1], match[2])
            except RefError as exc:
                issues.append(RenderIssue(line, match[0], exc.code, str(exc)))
                return match[0]
            done[kind] += 1
            return anchor(ref_id, match[2], cell["text"])
        return handle

    def table(match: re.Match[str], line: int) -> str:
        if match[1] not in tables:
            issues.append(RenderIssue(line, match[0], "unknown_table",
                                      f"{match[1]!r} is not a table of this run: "
                                      f"{', '.join(run['order'])}"))
            return match[0]
        inserted.append(match[1])
        return tables[match[1]]

    out = _pass(ANCHOR, text, figure("refreshed"))  # before the new ones: those are fresh already
    out = _pass(REFERENCE, out, figure("references"))
    for stray in ANY_PLACEHOLDER.finditer(out):
        if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):
            issues.append(RenderIssue(line_of(out, stray.start()), stray[0], "malformed_reference",
                                      "a reference is {{valor:<id>:<FY>}}, {{valor:<id>}} or "
                                      "{{valor-table:<name>}}, all in lower case"))
    out = _pass(TABLE_PLACEHOLDER, out, table)
    if issues:
        raise RenderError(sorted(issues, key=lambda i: i.line))
    return Rendered(out, done["references"], done["refreshed"], inserted)


def _pass(pattern: re.Pattern[str], text: str, handle) -> str:
    return pattern.sub(lambda m: handle(m, line_of(text, m.start())), text)
```

En `src/valor/runfile.py`, sustituye:

```python

def write_json(path: Path, payload: object) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)
```

por:

```python

def write_text(path: Path, text: str) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    os.replace(tmp, path)


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")
```

En `src/valor/cli.py`, sustituye:

```python
from valor.normalise import NormaliseError
from valor.overrides import (
```

por:

```python
from valor.normalise import NormaliseError
from valor.notes import RenderError, render_note
from valor.overrides import (
```

En `src/valor/cli.py`, sustituye:

```python
    write_json,
)
```

por:

```python
    write_json,
    write_text,
)
```

En `src/valor/cli.py`, sustituye:

```python
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    sqlite3.Error: "database", OSError: "io",
```

por:

```python
    FetchError: "fetch", NormaliseError: "normalise", StoreError: "store", ChartError: "chart",
    RunFileError: "run_file",
    sqlite3.Error: "database", OSError: "io",
```

En `src/valor/cli.py`, sustituye:

```python

# ---- entry point -----------------------------------------------------------------------------
```

por:

```python

# ---- the commands on files: the note and the run file, no store, no network -------------------


def _read_text(path: Path, what: str) -> str:
    """A note or a run file as text with LF line ends, whatever editor saved it."""
    try:
        return path.read_bytes().decode("utf-8").replace("\r\n", "\n")
    except OSError as exc:
        raise CliError("io", f"{what} {path} cannot be read ({exc.strerror or exc})") from exc
    except UnicodeDecodeError as exc:
        raise CliError("io", f"{what} {path} is not UTF-8 text ({exc.reason})") from exc


def cmd_render_note(config: Config, args: argparse.Namespace) -> None:
    """Write the note again with every ``{{valor:...}}`` reference an anchor and the engine's text,
    every anchor refreshed from the run and every ``{{valor-table:...}}`` the table of the run.
    All or nothing: if one reference cannot be resolved the note is not touched."""
    note, run = Path(args.note), load_run(Path(args.run))
    text = _read_text(note, "the note")
    try:
        rendered = render_note(text, run)
    except RenderError as exc:
        raise CliError("render_failed", str(exc), issues=[i.as_dict() for i in exc.issues]) from exc
    if rendered.text != text:
        write_text(note, rendered.text)
    _emit({"note": str(note), "references_rendered": rendered.references,
           "anchors_refreshed": rendered.refreshed, "tables_inserted": rendered.tables})


# ---- entry point -----------------------------------------------------------------------------
```

En `src/valor/cli.py`, sustituye:

```python
    s.set_defaults(func=cmd_status)
    return p
```

por:

```python
    s.set_defaults(func=cmd_status)
    s = sub.add_parser("render-note", help="put the engine's figures and tables into a note")
    s.add_argument("note", help="the Markdown note, rewritten in place")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_render_note, on_files=True)
    return p
```

En `src/valor/cli.py`, sustituye:

```python
        tokens.append(config.alpha_vantage_key)  # a key has no "@": replaced whatever its length
        ctx = build_context(config)
        try:
            args.func(ctx, args)
        finally:
            ctx.store.close()
    except CliError as exc:
```

por:

```python
        tokens.append(config.alpha_vantage_key)  # a key has no "@": replaced whatever its length
        if getattr(args, "on_files", False):  # a note and a run file: no store, no network
            args.func(config, args)
        else:
            ctx = build_context(config)
            try:
                args.func(ctx, args)
            finally:
                ctx.store.close()
    except CliError as exc:
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_notes.py tests/test_note_cli.py tests/test_run_cli.py tests/test_references.py
.venv/bin/ruff check -q .
```

Esperado: 17 pruebas nuevas pasan, las anteriores siguen pasando y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "out = _pass(ANCHOR, text, figure(\"refreshed\"))"
new = "out = text"
tests = ["tests/test_notes.py"]
note = "an anchor that went stale is never refreshed"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "    out = _pass(ANCHOR, text, figure(\"refreshed\"))  # before the new ones: those are fresh already\n    out = _pass(REFERENCE, out, figure(\"references\"))"
new = "    out = _pass(REFERENCE, text, figure(\"references\"))\n    out = _pass(ANCHOR, out, figure(\"refreshed\"))"
tests = ["tests/test_notes.py"]
note = "the anchors just written are counted as refreshed"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "raise RenderError(sorted(issues, key=lambda i: i.line))"
new = "raise RenderError(issues)"
tests = ["tests/test_notes.py"]
note = "the issues are not in the order of the note"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):"
new = "if False:"
tests = ["tests/test_notes.py"]
note = "a malformed reference is left in the note"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "return text.count(\"\\n\", 0, position) + 1"
new = "return text.count(\"\\n\", 0, position)"
tests = ["tests/test_notes.py"]
note = "the lines are counted from zero"

[[mutation]]
task = "p3-10"
file = "src/valor/notes.py"
old = "if match[1] not in tables:"
new = "if match[1] not in tables and False:"
tests = ["tests/test_notes.py"]
note = "an unknown table placeholder fails with a KeyError"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = "if rendered.text != text:\n        write_text(note, rendered.text)"
new = "if True:\n        write_text(note, rendered.text)"
tests = ["tests/test_note_cli.py"]
note = "a note that did not change is written again"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = "if getattr(args, \"on_files\", False):"
new = "if False:"
tests = ["tests/test_note_cli.py"]
note = "render-note opens the store and asks for the SEC user agent"

[[mutation]]
task = "p3-10"
file = "src/valor/cli.py"
old = ".decode(\"utf-8\").replace(\"\\r\\n\", \"\\n\")"
new = ".decode(\"utf-8\")"
tests = ["tests/test_note_cli.py"]
note = "a note with Windows line ends keeps them"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-10
```

Esperado: nueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. La de la tabla desconocida sale `KILLED (error: KeyError)`: el mutante hace que el camino de error lance una excepción, que es lo que la prueba del error pone a prueba.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/notes.py src/valor/runfile.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(notes): render-note puts the engine's figures and tables into a note"
```

Esperado: ningún `failed` y `ruff` sin salida.

