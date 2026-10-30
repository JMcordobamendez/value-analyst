### Task 17: La lista de overrides en vigor para la Ficha: la tabla `overrides`

La plantilla de la spec (sección 1, «Ficha») pide los «overrides used (with justification, semantic flag and interrogation verdict)», y la hoja de ruta del Plan 1 le asigna a este plan «la lista de overrides con su justificación y su marca `semantic` en la Ficha». El motor la tiene (`valor accounts` la imprime en JSON) pero no sale en `report-tables`: quien redacta la Ficha tendría que teclearla, y sus números (el id de cada override, cuántas cifras tocó) caerían en la regla 6 de `check-note` o se quedarían fuera de la Ficha. Una tabla del motor, pegada sin cambios, lo resuelve con las mismas garantías que las demás.

Decisiones fuera de la spec:

1. **Los overrides en vigor y, mientras sus cifras sigan guardadas, los retirados.** La spec dice «the Ficha lists them all». `valor override remove` solo surte efecto en el siguiente `valor fetch`: hasta entonces las cifras guardadas llevan el valor que dio el override, con su marca `J`, y la Ficha no puede callarlo. Un retirado cuyas cifras aún lo llevan sale como `retirado: N cifras lo llevan aún`, con una nota que manda volver a bajar los datos antes de imprimir; desaparece solo cuando el `fetch` las devuelve al valor mapeado. Lo que cada uno hizo a las cifras guardadas viene de `overrides.override_effects`, el mismo cálculo que ya usa `valor accounts`: `aplicado en N cifras`, o `sin efecto` con el motivo exacto del motor en una nota al pie (una errata en el concepto, un rango sin informes, un `fetch` pendiente). Nunca se dice «aplicado» sin una cifra que lo use.
2. **El veredicto del interrogatorio no está en la tabla.** Es de la skill (Plan 4) y se escribe en la nota; la tabla lo dice en su última línea para que nadie lo busque aquí.
3. **La tabla va entre `summary_figures` y las cuentas** (la Ficha es la sección 1) y solo existe si hay algún override: ninguna salida de las que ya hay cambia, y las tablas doradas de Apple, Coca-Cola, Walmart y Micron no se tocan. Lleva siete columnas, así que va en vertical, y pasa por `paged` como las demás (una lista muy larga se corta por filas en tablas completas).
4. **La justificación es texto libre de una persona:** una barra vertical rompería la tabla (`\|`) y un `<!--` abriría un comentario HTML (lo neutraliza `clean`, como en las demás tablas). Una prueba imprime la tabla con una barra y comprueba que sale en una sola celda.
5. **Una justificación larga se pesa por las líneas que ocupa** (`OVERRIDE_WRAP`, 28 caracteres por línea en la columna): `paged` corta la tabla por líneas impresas y no por filas, o una lista de justificaciones largas se desbordaría de la página aunque tuviera pocas filas. Una prueba lo fija con sesenta overrides y otra con una justificación de tres líneas.
6. **Las columnas de texto van alineadas a la izquierda** y las celdas no llevan marcas: no son cifras. El título lleva la `J`, que es lo que son.

**Files:**
- Create: `tests/test_report_overrides.py`, `tests/test_overrides_table_cli.py`
- Modify: `src/valor/report.py`, `src/valor/cli.py`, `tests/test_report.py`, `tests/test_report_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `overrides.overrides_for`, `override_effects`, `Override`; `report.paged`, `Row`, `Notes`, `clean`; `run_support.build_world`, `report_tables`; `pdfreport.build_html` (Task 14); `render-note` y `check-note` (Tasks 10 y 11).
- Produces: `report.overrides_tables(overrides: Sequence[dict]) -> dict[str, str]` (vacío sin overrides; los elementos llevan `id`, `key`, `line`, `from`, `to`, `semantic`, `reason`, `figures`, `effect`, `why`), `report.cell_text`, `EFFECT_TEXT` (con `removed`), `OVERRIDE_WRAP`, `report.row_lines` y el parámetro `wrap` de `paged` y `block_lines` (la Task 8 los dejó sin él), el nombre `overrides` en `TABLE_ORDER` (segundo) y un parámetro `overrides=()` en `report_tables`; `cli._overrides_in_force(ctx, company, facts)`. `report-tables` y su fichero de corrida llevan la tabla `overrides` cuando hay alguno.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Las tres pruebas (dos en `tests/test_report.py` y una en `tests/test_report_cli.py`) que comparan el orden con `TABLE_ORDER` aceptan ya que `overrides` falte cuando no hay ninguno (siguen pasando; son las que dejarían de pasar con el cambio del paso 3).

En `tests/test_report.py`, sustituye:

```python
    assert first == second
    assert list(first) == [n for n in TABLE_ORDER if n != "restatements"]  # none is restated here
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    no_interim = report_tables(args[0], args[1], args[2], {"available": False, "note": "x"}, None)
```

por:

```python
    assert first == second
    # none is restated here and no override is in force
    assert list(first) == [n for n in TABLE_ORDER if n not in ("restatements", "overrides")]
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    no_interim = report_tables(args[0], args[1], args[2], {"available": False, "note": "x"}, None)
```

En `tests/test_report.py`, sustituye:

```python
    order = list(report_tables(*args))
    assert order == list(TABLE_ORDER)
    assert order[order.index("accounts_cf") + 1] == "restatements"
```

por:

```python
    order = list(report_tables(*args))
    assert order == [n for n in TABLE_ORDER if n != "overrides"]
    assert order[order.index("accounts_cf") + 1] == "restatements"
```

En `tests/test_report_cli.py`, sustituye:

```python
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements")]
    assert first["company"] == "Acme Corp"
```

por:

```python
    assert code == 0 and first == second
    # `restatements` exists only if some figure was restated: it may or may not be there; `overrides`
    # only if one is in force (none here)
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    assert first["company"] == "Acme Corp"
```

Fichero `tests/test_report_overrides.py`:

```python
"""The ``overrides`` table: the judgement the sheet of the note lists, with what each one did."""

import re

from test_report import accounts_stub, compare_stub, full_analysis, graham_stub, latest_stub

from valor.report import (
    BLOCK_BUDGET,
    OVERRIDE_WRAP,
    TABLE_ORDER,
    block_lines,
    overrides_tables,
    report_tables,
)

APPLIED = {"id": 3, "key": "acme:SubscriptionRevenue", "line": "Revenue", "from": "2019-09-30",
           "to": "2023-09-30", "semantic": False, "reason": "Tagged as an extension of us-gaap",
           "figures": 5, "effect": "applied", "why": None}
IDLE = {**APPLIED, "id": 4, "key": "acme:Typo", "semantic": True, "figures": 0, "effect": "no_effect",
        "why": "no figure uses it: check its spelling", "reason": "Wrong spelling"}
CELL_SPLIT = re.compile(r"(?<!\\)\|")

PINNED = "\n".join([
    "<!-- valor-table:overrides -->",
    "**Overrides de mapeo (J)**",
    "",
    "| Id | Clave | Línea | Periodo | Semántico | Efecto | Justificación |",
    "|---|---|---|---|---|---|---|",
    "| 3 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no | aplicado en 5 cifras "
    "| Tagged as an extension of us-gaap |",
    "| 4 | acme:Typo | Revenue | 2019-09-30 a 2023-09-30 | sí | sin efecto [1] | Wrong spelling |",
    "",
    "- [1] no figure uses it: check its spelling",
    "- Los overrides vigentes y, hasta el siguiente `valor fetch`, los retirados cuyas cifras aún los "
    "llevan; «semántico» es el que cambia lo que significa la cifra, no solo su nombre; el veredicto "
    "del interrogatorio va en la nota, no aquí",
    "<!-- /valor-table:overrides -->"])


def test_no_override_in_force_means_no_table():
    assert overrides_tables([]) == {}


def test_an_override_is_a_row_with_its_range_its_effect_and_its_justification():
    assert overrides_tables([APPLIED, IDLE]) == {"overrides": PINNED}


RETIRED = {**APPLIED, "id": 5, "figures": 3, "effect": "removed",
           "why": "undone, but the stored figures keep the value it gave"}


def test_a_retired_override_whose_figures_still_carry_it_is_listed_as_retired():
    table = overrides_tables([APPLIED, RETIRED])["overrides"]
    assert "| 5 | acme:SubscriptionRevenue | Revenue | 2019-09-30 a 2023-09-30 | no " \
           "| retirado: 3 cifras lo llevan aún [1] | Tagged as an extension of us-gaap |" in table
    assert "- [1] undone, but the stored figures keep the value it gave" in table
    one = overrides_tables([{**RETIRED, "figures": 1}])["overrides"]
    assert "retirado: 1 cifra lo lleva aún [1]" in one


def test_one_figure_is_not_written_in_the_plural():
    table = overrides_tables([{**APPLIED, "figures": 1}])["overrides"]
    assert "aplicado en 1 cifra |" in table and "en 1 cifras" not in table


def test_a_pipe_in_the_justification_does_not_add_a_column():
    text = overrides_tables([{**APPLIED, "reason": "a | b"}])["overrides"]
    rows = [line for line in text.splitlines() if line.startswith("| ")]
    assert "a \\| b" in rows[1]
    assert {len(CELL_SPLIT.split(line)) for line in rows} == {9}  # 7 cells between 8 bars + the ends


def test_a_justification_cannot_open_an_html_comment():
    text = overrides_tables([{**APPLIED, "reason": "see <!-- valor-table:x -->"}])["overrides"]
    assert text.count("<!--") == 2  # the opening and closing anchors of the table, nothing else


def test_a_long_list_is_cut_into_complete_tables_that_fit_a_page():
    many = [{**APPLIED, "id": n} for n in range(1, 61)]
    tables = overrides_tables(many)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3", "overrides_4"]  # two lines a row
    assert all(block_lines(block, OVERRIDE_WRAP) <= BLOCK_BUDGET for block in tables.values())
    assert sum(block.count("| acme:SubscriptionRevenue |") for block in tables.values()) == 60
    assert all(block.count("| Id |") == 1 for block in tables.values())  # each part has its header


def test_a_long_justification_weighs_by_the_lines_it_takes_and_cuts_the_table_before_a_page_overflows():
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters
    items = [{**APPLIED, "id": n, "reason": long} for n in range(1, 4)]
    tables = overrides_tables(items)
    assert list(tables) == ["overrides_1", "overrides_2", "overrides_3"]  # one each: 50 lines apiece
    assert all(block.count("| acme:SubscriptionRevenue |") == 1 for block in tables.values())
    short = overrides_tables([{**APPLIED, "id": n, "reason": "corta"} for n in range(1, 4)])
    assert list(short) == ["overrides"]  # a short one is a row, as before
    one = tables["overrides_1"]
    assert block_lines(one) < BLOCK_BUDGET < block_lines(one, OVERRIDE_WRAP)  # the old count saw a row


def test_the_table_comes_right_after_the_summary_figures_when_there_are_overrides():
    args = (full_analysis(), accounts_stub(), graham_stub(), latest_stub(), compare_stub())
    assert list(report_tables(*args, [APPLIED]))[:2] == ["summary_figures", "overrides"]
    assert "overrides" not in report_tables(*args)  # none in force, no table
    assert TABLE_ORDER[:2] == ("summary_figures", "overrides")
```

Fichero `tests/test_overrides_table_cli.py`:

```python
"""``valor report-tables --run`` lists the overrides in force, and a note can paste that table."""

import json
import re

import pytest
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.cli import main
from valor.notecheck import CHECK_FORMAT, note_hash, printed_numbers
from valor.pdfcheck import check_pdf
from valor.pdfreport import build_html, render_pdf
from valor.report import overrides_tables

NO_STORE = "no-store"
RUN_SHA = "a" * 64


def passing(text):
    """What ``check.json`` says of a note that passed ``check-note``, as ``check-pdf`` reads it."""
    return {"format": CHECK_FORMAT, "ok": True, "note_sha256": note_hash(text), "run_sha256": RUN_SHA,
            "printed_numbers": printed_numbers(text), "findings": []}


@pytest.fixture(scope="module")
def with_override(tmp_path_factory):
    """Apple fetched, then an override that no figure uses (the concept does not exist), then its
    run file: built once for the module."""
    root = tmp_path_factory.mktemp("override-world")
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "Typo | in the concept", "--semantic")
    path = root / "notes" / "with.json"
    answer = report_tables(root, "--run", str(path))
    return answer, json.loads(path.read_text(encoding="utf-8")), path


def test_a_company_without_overrides_has_no_overrides_table(aapl_world):
    assert "overrides" not in aapl_world.run["tables"]
    assert "overrides" not in aapl_world.answer["order"]


def test_the_override_in_force_is_listed_with_its_effect_and_its_justification(with_override):
    answer, run, _ = with_override
    assert answer["order"][:2] == ["summary_figures", "overrides"] == run["order"][:2]
    table = run["tables"]["overrides"]
    assert answer["tables"]["overrides"] == table
    assert "| 1 | us-gaap:NoSuchConcept | Revenue | 2019-09-28 a 2023-09-30 | sí | sin efecto [1] " \
           "| Typo \\| in the concept |" in table
    assert "- [1] no figure uses it" in table


def test_a_removed_override_is_no_longer_listed(with_override, tmp_path):
    _, _, path = with_override
    root = path.parent.parent
    run_cli(root, "override", "AAPL", "us-gaap:SecondTry", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "A second attempt")
    both = report_tables(root, "--run", str(tmp_path / "both.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" in both and "us-gaap:NoSuchConcept" in both
    run_cli(root, "override", "remove", "2")
    one = report_tables(root, "--run", str(tmp_path / "one.json"))["tables"]["overrides"]
    assert "us-gaap:SecondTry" not in one and "us-gaap:NoSuchConcept" in one


def test_a_retired_override_is_not_hidden_while_figures_still_carry_it(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    run_cli(root, "fetch", "AAPL", "--years", "12")  # the figures are read with the override
    run_cli(root, "override", "remove", "1")  # taken back, but nothing has been fetched again
    kept = report_tables(root, "--run", str(tmp_path / "kept.json"))["tables"]["overrides"]
    assert re.search(r"\| retirado: [1-9]\d* cifras lo llevan aún \[1\] \|", kept)
    assert "- [1] undone, but the stored figures keep the value it gave" in kept
    run_cli(root, "fetch", "AAPL", "--years", "12")  # now the figures are back to the mapped value
    assert "overrides" not in report_tables(root, "--run", str(tmp_path / "gone.json"))["tables"]


def test_the_table_pasted_in_a_note_passes_check_note_and_a_changed_one_does_not(
        with_override, tmp_path, capsys):
    _, run, path = with_override
    env = {"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}
    note, copy = tmp_path / "Apple (AAPL) 2026-10-22.md", tmp_path / "with.json"
    copy.write_bytes(path.read_bytes())
    both = "# Apple\n\n{{valor-table:summary_figures}}\n\n{{valor-table:overrides}}\n"
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 0
    assert json.loads(capsys.readouterr().out)["tables"]["matched"] == ["summary_figures", "overrides"]
    note.write_text(both.replace("\n\n{{valor-table:overrides}}", ""), encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    assert main(["check-note", str(note), str(copy)], env=env) == 1  # the judgements cannot be left out
    (missing,) = json.loads(capsys.readouterr().out)["findings"]
    assert (missing["code"], missing["token"]) == ("table_required", "overrides")
    note.write_text(both, encoding="utf-8")
    assert main(["render-note", str(note), str(copy)], env=env) == 0
    capsys.readouterr()
    note.write_text(note.read_text(encoding="utf-8").replace("2019-09-28", "2019-09-27"), encoding="utf-8")
    assert main(["check-note", str(note), str(copy)], env=env) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed")


def test_an_override_that_a_figure_uses_says_how_many_after_the_next_fetch(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "revenue", "--from", "2019-09-28", "--to", "2023-09-30", "--reason", "Same concept, pinned")
    before = report_tables(root, "--run", str(tmp_path / "before.json"))["tables"]["overrides"]
    assert "sin efecto [1]" in before  # stored, but no figure was read with it yet
    run_cli(root, "fetch", "AAPL", "--years", "12")
    after = report_tables(root, "--run", str(tmp_path / "after.json"))["tables"]["overrides"]
    assert re.search(r"\| aplicado en [1-9]\d* cifras? \|", after) and "sin efecto" not in after


def test_long_justifications_are_printed_in_tables_that_each_fit_their_page(with_override):
    _, run, _ = with_override
    long = " ".join(f"palabra{n:03d}" for n in range(140))  # 1.400 characters a justification
    item = {"id": 1, "key": "acme:Revenue", "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30",
            "semantic": True, "reason": long, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, 4)])
    assert len(tables) == 3
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


@pytest.mark.parametrize("count, length", [(1, 100), (12, 200), (6, 600)])
def test_the_real_key_of_the_engine_does_not_take_the_table_off_the_page(with_override, count, length):
    """``us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax`` is 59 characters with nowhere to
    cut: it is the key of Apple's revenue, and the tests above only used a short one."""
    _, run, _ = with_override
    reason = " ".join(["Se ajusta la línea de ingresos porque el contrato marco lo pide así."] * 9)[:length]
    item = {"id": 1, "key": "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
            "line": "Revenue", "from": "2019-09-30", "to": "2023-09-30", "semantic": True,
            "reason": reason, "figures": 5, "effect": "applied", "why": None}
    tables = overrides_tables([{**item, "id": n} for n in range(1, count + 1)])
    text = "## Resumen\n\nx\n\n## Ficha\n\n" + "\n\n".join(tables.values()) + "\n"
    printed = {**run, "tables": {**run["tables"], **tables}}
    result = check_pdf(render_pdf(text, printed), passing(text), printed, RUN_SHA)
    assert result.ok, [(f.code, f.message) for f in result.findings]


def test_a_pipe_in_the_justification_is_one_cell_of_the_printed_page(with_override):
    _, run, _ = with_override
    html = build_html("## Resumen\n\nx\n\n## Ficha\n\n" + run["tables"]["overrides"] + "\n", run)
    assert "<td>Typo | in the concept</td>" in html
    assert html.count("<tr>") == 2  # the header and the one override
```

- [ ] **Step 2: Ejecutarlas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report_overrides.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'OVERRIDE_WRAP' from 'valor.report'`.

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_overrides_table_cli.py
```

Esperado: `1 error` de recogida: `ImportError: cannot import name 'overrides_tables' from 'valor.report'`. Una vez escrita la tabla, estas pruebas comprueban que una empresa sin overrides no tiene tabla `overrides` y que las demás la tienen. (Tardan unos seis segundos: Apple se carga de la caché congelada.)

- [ ] **Step 3: La tabla y su conexión con el comando**

En `src/valor/report.py`, sustituye:

```python

# ``restatements``, ``latest_*`` and ``compare`` exist only when there is something to show.
TABLE_ORDER = (
    "summary_figures", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
```

por:

```python

# ``overrides``, ``restatements``, ``latest_*`` and ``compare`` exist only when there is something
# to show.
TABLE_ORDER = (
    "summary_figures", "overrides", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
    "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth", "metrics_per_share",
```

En `src/valor/report.py`, sustituye:

```python
                 rows, extra, ends, text_columns=(4, 5))
```

por:

```python
                 rows, extra, ends, text_columns=(4, 5))


# ---- the overrides in use, for the sheet of the note ------------------------------------------

EFFECT_TEXT = {"applied": "aplicado", "no_effect": "sin efecto", "inactive": "inactivo",
               "removed": "retirado"}
# Characters of a justification per printed line of its column, measured on the portrait page (30):
# the table is cut by the lines the text takes, not by the rows, or a long justification overflows.
OVERRIDE_WRAP = 28


def cell_text(text: str) -> str:
    """Free text (a justification the person typed) as one cell: a ``|`` would add a column."""
    return clean(text).replace("|", "\\|")


def _override_row(item: dict[str, Any]) -> Row:
    def row(notes: Notes) -> list[str]:
        effect = EFFECT_TEXT.get(item["effect"], cell_text(item["effect"]))
        count = f"{item['figures']} {'cifra' if item['figures'] == 1 else 'cifras'}"
        if item["effect"] == "applied":
            effect = f"{effect} en {count}"
        elif item["effect"] == "removed":  # taken back, but figures not fetched again still carry it
            carry = "lo lleva" if item["figures"] == 1 else "lo llevan"
            effect = f"{effect}: {count} {carry} aún [{notes.ref(item['why'])}]"
        elif item.get("why"):
            effect = f"{effect} [{notes.ref(item['why'])}]"
        return [str(item["id"]), cell_text(item["key"]), cell_text(item["line"]),
                f"{item['from']} a {item['to']}", "sí" if item["semantic"] else "no", effect,
                cell_text(item["reason"])]
    return row


def overrides_tables(overrides: Sequence[dict[str, Any]]) -> dict[str, str]:
    """The mapping overrides in force (a judgement, J), one row each with its key, line, range of
    periods, whether it changes what the figure means, what it did to the stored figures and the
    justification the person gave; and a retired one while the stored figures still carry it (it
    stops mattering at the next ``fetch``). Nothing if there are none. A long list is cut between rows."""
    if not overrides:
        return {}
    extra = ["Los overrides vigentes y, hasta el siguiente `valor fetch`, los retirados cuyas cifras aún los "
             "llevan; «semántico» es el que cambia lo que significa la cifra, no solo su nombre; el "
             "veredicto del interrogatorio va en la nota, no aquí"]
    return paged("overrides", "Overrides de mapeo (J)",
                 ["Id", "Clave", "Línea", "Periodo", "Semántico", "Efecto", "Justificación"],
                 [_override_row(item) for item in overrides], extra, text_columns=range(1, 7),
                 wrap=OVERRIDE_WRAP)
```

En `src/valor/report.py`, sustituye:

```python
def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None) -> dict[str, str]:
    """Every table of the report by name, in report order."""
```

por:

```python
def report_tables(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                  latest: dict[str, Any], comparison: dict[str, Any] | None,
                  overrides: Sequence[dict[str, Any]] = ()) -> dict[str, str]:
    """Every table of the report by name, in report order."""
```

En `src/valor/report.py`, sustituye:

```python
    built.update(restatements_tables(accounts))
    if comparison is not None:
```

por:

```python
    built.update(restatements_tables(accounts))
    built.update(overrides_tables(overrides))
    if comparison is not None:
```

En `src/valor/cli.py`, sustituye:

```python
from valor.metrics.graham import MIN_REVENUE_EUR, graham
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Flag, Source
from valor.normalise import NormaliseError
```

por:

```python
from valor.metrics.graham import MIN_REVENUE_EUR, graham
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Source
from valor.normalise import NormaliseError
```

En `src/valor/cli.py`, sustituye:

```python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison)
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
```

por:

```python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison,
                           _overrides_in_force(ctx, company, [*main_entry.facts, *interim]))
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
```

En `src/valor/cli.py`, sustituye:

```python
        out["run"] = str(path)
    _emit(out)
```

por:

```python
        out["run"] = str(path)
    _emit(out)


RETIRED_WHY = ("undone, but the stored figures keep the value it gave until the next `valor fetch`: "
               "fetch again before the report is printed")


def _overrides_in_force(ctx: Context, company: Company, facts: Sequence[Fact]) -> list[dict[str, Any]]:
    """The overrides not removed, with what each did to the stored figures, and the removed ones whose
    figures still carry them (``valor override remove`` takes effect at the next ``fetch``): the rows of
    the ``overrides`` table of the report. A retired override is never hidden while it shows."""
    every = overrides_for(ctx.store, company.company_id, include_removed=True)
    effects = override_effects([o for o in every if o.active], facts)
    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], facts)
    rows = []
    for o in every:
        if o.active:
            effect = effects[o.id]
        elif pending[o.id]["figures"]:
            effect = {"figures": pending[o.id]["figures"], "effect": "removed", "why": RETIRED_WHY}
        else:
            continue
        rows.append({"id": o.id, "key": o.key, "line": ctx.chart.line(o.line_item).label,
                     "from": str(o.from_period), "to": str(o.to_period), "semantic": o.semantic,
                     "reason": o.reason, **effect})
    return rows
```

En `src/valor/report.py`, sustituye:

```python
def block_lines(block: str) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row, and each
    note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(1 if line.startswith("| ") else text_lines(line) if line.startswith("- ")
                                else 0 for line in block.splitlines())
```

por:

```python
def row_lines(row: str, wrap: int | None) -> int:
    """The lines a table row takes: one, or with ``wrap`` (the characters of a cell per printed line)
    as many as its longest cell needs. Only a table that holds free text asks for it."""
    if wrap is None:
        return 1
    cells = re.split(r"(?<!\\)\|", row)[1:-1]
    return max([1, *(-(-len(cell.strip()) // wrap) for cell in cells)])


def block_lines(block: str, wrap: int | None = None) -> int:
    """The lines a rendered table takes on a page: the caption, the header, one per row (more if its
    text wraps, see ``row_lines``), and each note or extra line at the length it is printed at."""
    return BLOCK_OVERHEAD + sum(row_lines(line, wrap) if line.startswith("| ")
                                else text_lines(line) if line.startswith("- ") else 0
                                for line in block.splitlines())
```

En `src/valor/report.py`, sustituye:

```python
          text_columns: Collection[int] = ()) -> dict[str, str]:
    """The table, or its parts when it would not fit one page:
```

por:

```python
          text_columns: Collection[int] = (), wrap: int | None = None) -> dict[str, str]:
    """The table, or its parts when it would not fit one page:
```

En `src/valor/report.py`, sustituye:

```python
        return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET
```

por:

```python
        return block_lines(render(part, name, caption, extra), wrap) <= BLOCK_BUDGET
```

En `src/valor/cli.py`, sustituye:

```python
from dataclasses import asdict, dataclass
```

por:

```python
from dataclasses import asdict, dataclass, replace
```

- [ ] **Step 4: Ejecutar las pruebas**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_report.py tests/test_report_cli.py tests/test_report_overrides.py tests/test_overrides_table_cli.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (20 pruebas nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "    if not overrides:\n        return {}\n"
new = "    if False:\n        return {}\n"
tests = ["tests/test_report_overrides.py"]
note = "an empty list of overrides still prints a table"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return clean(text).replace(\"|\", \"\\\\|\")"
new = "return clean(text)"
tests = ["tests/test_report_overrides.py"]
note = "a pipe in a justification adds a column"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "{'cifra' if item['figures'] == 1 else 'cifras'}"
new = "{'cifras'}"
tests = ["tests/test_report_overrides.py"]
note = "one figure is written in the plural"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "\"sí\" if item[\"semantic\"] else \"no\""
new = "\"no\""
tests = ["tests/test_report_overrides.py"]
note = "a semantic override is shown as not semantic"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "        elif item.get(\"why\"):\n"
new = "        elif False:\n"
tests = ["tests/test_report_overrides.py"]
note = "an override with no effect does not say why"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "    \"summary_figures\", \"overrides\", \"accounts_is\","
new = "    \"summary_figures\", \"accounts_is\", \"overrides\","
tests = ["tests/test_report_overrides.py"]
note = "the overrides come after the accounts, not before them"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "extra, text_columns=range(1, 7),"
new = "extra,"
tests = ["tests/test_report_overrides.py"]
note = "the text columns are right-aligned like figures"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "text_columns=range(1, 7),\n                 wrap=OVERRIDE_WRAP)"
new = "text_columns=range(1, 7))"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "the overrides table is cut by rows, whatever its justifications take"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "OVERRIDE_WRAP = 28"
new = "OVERRIDE_WRAP = 1000"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "a long justification weighs one line"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return max([1, *(-(-len(cell.strip()) // wrap) for cell in cells)])"
new = "return 1"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "a row weighs one line whatever its cells hold"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "return block_lines(render(part, name, caption, extra), wrap) <= BLOCK_BUDGET"
new = "return block_lines(render(part, name, caption, extra)) <= BLOCK_BUDGET"
tests = ["tests/test_report_overrides.py", "tests/test_overrides_table_cli.py"]
note = "paged() does not pass the wrap on"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "        elif pending[o.id][\"figures\"]:\n"
new = "        elif False:\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override whose figures still carry it is left out of the Ficha"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "\"effect\": \"removed\", \"why\": RETIRED_WHY}"
new = "\"effect\": \"applied\", \"why\": RETIRED_WHY}"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override is listed as if it were in force"

[[mutation]]
task = "p3-17"
file = "src/valor/report.py"
old = "            carry = \"lo lleva\" if item[\"figures\"] == 1 else \"lo llevan\"\n"
new = "            carry = \"lo llevan\"\n"
tests = ["tests/test_report_overrides.py"]
note = "a retired override with one figure is said in the plural"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    effects = override_effects([o for o in every if o.active], facts)\n"
new = "    effects = override_effects([o for o in every if o.active], [])\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the effect of an override is computed over no figures"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    every = overrides_for(ctx.store, company.company_id, include_removed=True)\n"
new = "    every = overrides_for(ctx.store, company.company_id)\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the retired overrides are not even asked for"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "        elif pending[o.id][\"figures\"]:\n"
new = "        elif True:\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "a retired override that no figure carries any more is still listed"

[[mutation]]
task = "p3-17"
file = "src/valor/cli.py"
old = "    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], facts)\n"
new = "    pending = override_effects([replace(o, removed_at=None) for o in every if not o.active], [])\n"
tests = ["tests/test_overrides_table_cli.py"]
note = "the figures a retired override still touches are looked for in no figures"

[[mutation]]
task = "p3-17"
file = "src/valor/pdfreport.py"
old = "td.long, th.long {{ overflow-wrap: anywhere; }}"
new = ""
tests = ["tests/test_overrides_table_cli.py"]
note = "the real key of an override takes the table off the page"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-17
```

Esperado: diecinueve líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y el final `KILLS by assertion 16, by error 3, unknown 0`. Tres salen `KILLED (error: KeyError)`: las que hacen desaparecer de la Ficha al override retirado que aún llevan las cifras (no se pide, se omite o se busca en cero cifras); la prueba pide la tabla `overrides` y, sin ese override, la empresa de la prueba no tiene ninguna (`KeyError: 'overrides'`), que es justo lo que el mutante esconde.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the overrides in force as a table of the report, for the sheet of the note"
```

Esperado: ningún `failed` y `ruff` sin salida.


---

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Quién lo recoge |
|---|---|
| La skill: redactar la nota con referencias `{{valor:…}}`, la plantilla en español, la investigación cualitativa, el interrogatorio, «Lo que no sé» y el veredicto de cada override. Este plan deja los comandos con las interfaces de la spec; la skill los llama. | Plan 4 |
| La revisión visual del PDF (renderizar cada página a PNG, mirarla, arreglar la hoja de estilos o la tabla y volver a imprimir). `check-pdf` hace lo que el código puede ver; la legibilidad no. | Plan 4 (la skill) |
| Explicar bajo un `✓J` las notas de juicio del motor (`floor_binds`, `left_out:AAAA`, `basis_break:…`): cambiaría los bytes de todas las tablas ya fijadas (Task 7, decisión 4). | Plan 4, dentro de «Lo que no sé», sin tocar las tablas |
| El nivel 3-4 de la fuente en `[externa, no verificada: …]`: la spec lo pide, `check-note` solo exige una URL (Task 11, decisión 5). El nivel lo registra `snapshot`; juzgar la fuente es de la skill. | Plan 4 |
| La cobertura de intereses de la tabla de ocho cifras del resumen: el motor la calcula anual, no LTM, y sobre Apple sale «—»; los CAGR a diez años de ingresos y BPA también salen «—» cuando faltan años. La spec no pide inventarlos. | Plan 4 al escribir el resumen (lo que no hay se dice), o un plan de métricas si Josemi quiere la cobertura LTM |
| La leyenda de las marcas (`marks.LEGEND`) está en inglés y el informe va en español; el PDF la imprime tal cual. Traducirla cambia la salida de `valor accounts --table` y las pruebas que la fijan. | Plan 4 (decide con la plantilla) |
| Una tabla acotada (`summary_figures`, `market`, `graham`, `latest_*`, `compare`, `metrics_stability`) que algún día no cupiera en una página: hoy `check-pdf` la rechazaría con `table_split` y el motor no la parte (Task 8, decisión 4). | Quien la ensanche, con su prueba de `block_lines` |
| WeasyPrint distinto de la 70.x o una tipografía distinta de DejaVu Sans 2.37: hay que volver a medir las 43 líneas por página apaisada y el `BLOCK_BUDGET` (Task 14, decisión 3). | Quien suba la versión (la decisión 0007 dice cómo) |
| Empresas fuera de la SEC (IFRS, ESEF, páginas de un informe en PDF de la UE, `snapshot` de fuentes europeas), la moneda que no es USD en el informe. | Planes 5 y 6 |
| El servidor MCP de solo lectura (`render-note` y `check-note` entre sus operaciones) y Pluxee como prueba final con la comparación ciega. | Plan 7 |
| Hermes (fase 2): usa solo `check-pdf`; su revisión visual es de su propia spec. | Fase 2 |
| Tres punteros del libro del Plan 2 que no son de los siete: si las series de ganancias y dividendos de Graham se muestran, que la nota lea `latest_note` (`report-tables` ya la emite y nada la traslada a la nota) y que `leases_inside_debt` tiene dos significados. | Plan 4, al escribir la plantilla |
| Un año suelto (`Emplea a 2000 empleados`, `El beneficio fue 2050`) pasa como año: es lo que define la spec (un entero de cuatro cifras entre 1990 y 2100 sin unidad). Se podría exigir una preposición de fecha delante. | Plan 4 (la revisión de la skill mira los años que no son fechas) |
| Un número de página (`p. 1200`) no se acota con el número de páginas del documento citado. | Plan 4 |
| `_section` toma como principio de sección cualquier línea que empiece por «Item N»: una referencia cruzada («Item 1A. Risk Factors») en mitad del Item 7 abre una sección falsa. El efecto es pequeño (la cita sí está en el documento) y la sección citada puede ser la equivocada. | Quien endurezca la regla 3 (exigir que el encabezado sea la línea entera) |
| Las tablas escritas a mano en la prosa (sin cifras, que las cifras no pasarían) no se protegen: ni van enteras ni se ponen apaisadas por ancho, así que una de 30 filas puede partirse entre páginas. Envolverlas exige decidir cómo se agrupan los encabezados en las páginas apaisadas, que hoy solo sabe hacer el motor con las suyas. | Plan 4 (la skill no las escribe: las tablas son del motor) |
| `snapshot` guarda la URL pedida, no la final tras las redirecciones, y no pone tope al tamaño de lo que descarga; arreglarlo toca `http.py`, que usa también la SEC. | El plan que toque `http.py` (Plan 5) |
| La Task 3 cambia los bytes de seis tablas de Apple y de Coca-Cola (solo notas y pies), y la suite no las fija celda a celda: una aserción dorada sobre la nota de «ROIC medio» y de «Deuda financiera neta / EBIT» la dejaría fija. | Quien toque `summary_figures` |
| Los números de la plantilla (`5 fuentes`, `7 pruebas`, `7 criterios`, `15 puntos de Fisher`) se liberan en cualquier contexto: `Los 5 fuentes de ingresos crecieron` pasa (Task 11, decisión 4). Atarlos a las líneas exactas de la plantilla exige que la skill las fije. | Plan 4 (la plantilla) |
| `check-note` y `check-pdf` leen la corrida dos veces (`load_run` y `sha256_file`): si el fichero cambia entre las dos lecturas, el hash no es el de lo que se comprobó. No es del modelo de amenazas (el siguiente `render-pdf` y el siguiente `check-pdf` vuelven a calcular el hash y lo comparan), pero se arregla calculándolo sobre los bytes que se parsearon. | Quien toque `runfile.py` |
| Las cifras de una URL desnuda (`Ver https://example.com/ventas-394328-M`) no se comprueban, porque `check-note` blanquea las URL, pero se imprimen: entran en `printed_numbers`. Es la regla de las URL, no un hueco de `check-pdf`. | Plan 4 (decide si la plantilla prohíbe las URL desnudas) |
| Las entidades con nombre (`&amp;`) salen en el PDF como se teclean, sin decodificar: es el precio de no decodificar las numéricas (Task 14, `_md()`). No llevan cifras. | Plan 4: que la plantilla le diga a la skill que escriba el carácter |
| Un nombre que lleva una o dos cifras tras una letra (`ROCE45`, `top-10`, `USD39`) no es un número para `check-note` ni para `check-pdf`; tres o más (`USD394`) sí lo son. Un año seguido de una unidad que no está en la lista pasa como año. | Plan 4 (la revisión de la skill mira estas frases) |
| `check-pdf` da falsos positivos, del lado seguro, en tres casos que ninguna nota del plan produce: una lista ordenada que numera todos sus elementos con `1.` (la impresora escribe 1., 2., 3.: hay que numerarla), una tabla del motor que se parte entre páginas (WeasyPrint repite el encabezado y sus años salen dos veces; ya es `table_split`) y una cifra que una celda estrecha parta en dos líneas (`overflow-wrap`; solo las palabras largas sin cifras pueden partirse). | Quien los encuentre en una nota real |
| Una palabra larga en un párrafo (una URL de 120 caracteres) se sale del margen derecho: es `text_outside_margins`, no un número sin dueño. | Plan 4 (la skill la pone en un enlace) |

## Autorrevisión

**1. Cobertura de la spec.** Cada requisito de las secciones que este plan implementa tiene tarea:

| Spec | Tarea |
|---|---|
| Note check, regla 1 (tabla del motor, byte a byte) | 9 (la corrida guarda las tablas), 11 (`table_changed`) |
| Regla 2 (referencia → ancla (línea, año), cifra dentro del redondeo; el número correcto de la línea o el año equivocado falla; sin ancla cae en la regla 6) | 9, 10, 11 (`anchor_wrong_year`, `anchor_wrong_line`, `anchor_value`) |
| Regla 3 (cita literal en la página o sección citada) | 12 (snapshots), 13 |
| Regla 4 (`[externa, no verificada: …]` permitida y contada) | 11 (el nivel de la fuente queda fuera: «Lo que este plan deja fuera») |
| Regla 5 (fechas, páginas, números de la plantilla; un año es un entero de cuatro cifras entre 1990 y 2100) | 11 (`tokens.py`) |
| Regla 6 (todo lo demás falla, con el token y su línea); sin imágenes ni entidades que escriban cifras sin leerse, y con las tablas obligatorias | 11 |
| El resultado se guarda junto a la nota y cuenta cuando se ha visto rechazar | 11 (`<nota>.check.json`, notas sembradas), 13, 16 |
| `render-note`: sustituir cada referencia por el valor y la marca, dejando un ancla | 10 |
| Instantáneas web («Snapshots»: texto normalizado, URL, fecha, fecha de publicación, nivel; lo no almacenable no se cita) | 12 |
| PDF: se genera solo de la nota final comprobada; `check-pdf` compara el hash con `check.json` | 14 (`note_not_checked`, `note_changed_since_check`, hash en las palabras clave), 15 |
| PDF: A4, tipografía incrustada, número de página, compañía y fecha en el pie, leyenda de las marcas en el resumen | 14 (maqueta), 15 (`fonts_not_embedded`, `footer_wrong`, `legend_missing`) |
| El resumen: como mucho dos páginas, primera sección «Resumen», el informe empieza en página nueva | 14, 15 (`summary_too_long`, `summary_not_first_page`, `report_not_on_fresh_page`) |
| Ninguna tabla se parte; las de diez años, apaisadas; la que no cabe, partida por el motor en límites contables, cada parte completa | 8 (el motor), 14 (CSS y páginas apaisadas), 15 (`table_split`, `wide_table_in_portrait`), 16 (sobre cuatro empresas reales) |
| `check-pdf`: anclas de inicio y fin en la misma página; nada fuera de márgenes; ninguna página en blanco; ningún encabezado como última línea; el mapa tabla → página en `.pdfcheck.json` | 14 (anclas), 15 |
| Los cuatro fallos sembrados del PDF (tabla a caballo, resumen una línea de más, tabla de diez años en vertical, PDF de otra nota) y su versión arreglada | 15 |
| La segunda puerta: `check-pdf` falla con un número del PDF que `check-note` no contó (`pdf_number_unowned`), aunque `check-note` esté ciego | 11 (`printed_numbers`), 15 |
| Los siete fallos sembrados de la nota (número inventado, el correcto en otro año o en otra línea, un dígito traspuesto, cita que no está, número sin citar, «2.050 M€» como año) | 11 y 13 |
| Interfaces (`render-note`, `check-note`, `render-pdf`, `check-pdf` con esos argumentos) | 10, 11, 14, 15 (más `snapshot` y `report-tables --run`, que la spec no lista: 9 y 12) |
| La Ficha: overrides usados con su justificación y su marca `semantic` (también los retirados cuyas cifras aún los llevan) | 17 |
| Último periodo en el informe (spec «Latest period») | 7 (`latest_balance`, `latest_market`; el resto ya estaba) |
| Los siete pendientes del Plan 2 | 1 a 8 |

**2. Búsqueda de huecos.** Sobre el texto ensamblado se buscaron las marcas de relleno habituales (pendientes sin rellenar, «igual que la tarea N», los huecos de cifras que dejaba esta redacción) y no queda ninguna; ningún paso dice «escribe las pruebas» sin el código, y cada bloque de código de cada tarea se aplicó con un programa estricto (un ancla que no aparece exactamente una vez es un error) sobre el árbol que dejan las anteriores. La única parte que una persona hace a mano es copiar los dos `.ttf` del paquete `fonts-dejavu-core` (Task 14, paso 3), con su `sha256sum` para comprobarlos: un binario no cabe en un plan.

**3. Coherencia de nombres y tipos entre tareas.** Cada nombre que una tarea consume lo define una anterior y aparece una sola vez como definición: `paged`, `block_lines`, `BLOCK_BUDGET` (8) → `overrides_tables` (17) y las pruebas de la 16; `load_run`, `write_json`, `check_path`, `RUN_FORMAT` (9) → 10 a 15; `ANCHOR`, `TABLE_BLOCK`, `line_of` (10) → 11, 13, 14; `CHECK_FORMAT`, `note_hash`, `Finding` (11) → 13, 14, 15; `Source`, `occurs`, `verify` (13) → `notecheck._citations`; `PageMap`, `read_page_map`, `Line`, `read_lines` (14) → 15; `WIDE_COLUMNS`, `columns_of` (14) → 15; `FOOTER_PT`, `HEADING_PT`, `MARGIN_MM`, `LEGEND_TITLE` (15, en `pdfreport`); `printed_numbers` y `numeric_tokens` (11) → 15 (y el campo `printed_numbers` de `check.json`); `mark_long_cells` (14), que la prueba de la clave real de la 17 ejerce a través de `render_pdf`; `build_html` (14) → 17; `REQUIRED_TABLES` (9) → `notecheck` (11); `run_sha256` (11) → `_checked` (14) y `check_pdf` (15). Los códigos de error y de hallazgo que una tarea cita de otra están en la tabla de su tarea. Como cada tarea se reejecutó sobre el código de las anteriores y la suite completa quedó en verde al final, un nombre mal escrito entre tareas habría roto una importación.

**4. Review Focus.** Las siete entradas tienen su prueba en la tarea que posee el código, con el nombre exacto de la función (comprobado: existen en los fragmentos de las Tasks 9, 11, 12, 13, 14, 15 y 17). Seis de las siete tienen además una fila de mutación que las hace morir: la 1, «a note edited after its check is printed» y «a note whose check failed is printed» (Task 14); la 3, «an empty note is reported as having no summary» y «a note that is only its summary is printed» (Task 14); la 4, «the SEC contact address goes to any website» (Task 12); la 5, «a run file of another company is overwritten» (Task 9); la 6, «a picture of the note is drawn in the PDF», «a numeric entity of the note is decoded in the PDF», «the PDF may fetch from the network» y «a note is printed against a run file made after its check» (Tasks 11 y 14); la 7, «a retired override whose figures still carry it is left out of the Ficha» (Task 17) y «a note without a required table passes» (Task 11). La 2 (tipografía de una cita) la fijan las pruebas de la Task 13 y sus quince filas de mutación cubren el resto de la regla 3 (documento desconocido, página inexistente, texto cambiado, secciones, comentarios).
