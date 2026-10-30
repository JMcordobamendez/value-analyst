### Task 9: El fichero de la corrida y las cifras que una nota puede citar

Hasta ahora `report-tables` entrega las tablas por la salida estándar y nada más. Las tareas 10 a 15 necesitan, junto a la nota, un fichero que diga **qué dijo el motor en esta corrida**: las tablas tal cual, cada cifra que una frase puede citar con su año, los documentos guardados y las instantáneas web. `render-note`, `check-note`, `render-pdf` y `check-pdf` leen solo ese fichero (la spec: «`<run.json>`»), sin base de datos y sin red, y una nota se comprueba contra las cifras con que se escribió aunque el almacén haya cambiado después. Esta tarea lo crea, define las referencias `{{valor:…}}` y deja listo el mundo de pruebas (Apple desde la caché congelada) que usan todas las tareas siguientes.

Decisiones fuera de la spec:

1. **El fichero de la corrida es `<nota>.json`, a su lado**, y lo escribe `valor report-tables <empresa> --run <ruta>`. La spec dice «el JSON del motor y el resultado de la comprobación junto a la nota (mismo nombre, `.json` y `.check.json`)» y fija `run.json` como argumento de los comandos, pero no dice quién lo crea; `report-tables` es el único comando que ya calcula todo lo que contiene. Sin `--run` no escribe nada y su salida no cambia.
2. **Un fichero de otra empresa en esa ruta no se pisa** (`run_of_another_company`): sería la corrida de otra nota. Un fichero que no es una corrida (basura, formato viejo) se reescribe. Las instantáneas ya registradas (tarea 12) **sobreviven** a una corrida nueva: lo guardado no es del motor para olvidarlo.
3. **Las ids llevan espacio de nombres** (`line.revenue`, `metric.roce`, `avg.roce.last5`, `stability.roic.stdev`, `market.per`, `graham.passed`, `latest.quarter.revenue.current`, `latest.ltm.revenue`, `latest.balance.net_debt`, `latest.market.adjusted_ev`). La spec escribe `{{valor:<line_or_metric>:<FY>}}` sin espacio de nombres, pero una línea del balance y una métrica pueden llamarse igual (`eps_diluted` es las dos). Se acepta también el nombre sin espacio cuando es único (`{{valor:revenue:2023}}`); si no lo es, `ambiguous_reference` con las ids posibles. Una cifra por año exige año (`year_required`) y una de hoy lo rechaza (`year_not_applicable`), que es la distinción de la spec entre `{{valor:<id>:<FY>}}` y `{{valor:<id>}}`.
4. **Citar una cifra sin valor es un error** (`reference_without_value`, con el motivo del motor), no un «—» en la frase: una nota que dice «el margen de 2019 fue —» esconde un hueco; el redactor tiene que decir en la prosa que falta y por qué.
5. **El texto de una cifra en una frase es número, unidad y marca** (`383.285,0 M USD ✓`, `15,3 % ✓`, `Caja neta 12,0 M USD ✓`). Lo que el motor tiene que decir de ella (un cero supuesto, una cifra calculada) va aparte, en `caveats`, para quien redacta; la marca avisa de que hay algo que leer. Meterlo entre paréntesis hacía frases de 200 caracteres.
6. **`documents`**: cada documento guardado de la empresa con su id (el accession de un filing, o `doc-<sha12>` si no lo tiene), su URL, el camino de su texto y el **hash del texto**. `check-note` (tarea 13) lo comprueba antes de buscar una cita, para que un texto cambiado en disco no valide nada.
7. **Toda cifra que una tabla del motor imprime se puede citar.** Las dos tablas de la Task 7 (`latest_balance`, `latest_market`) tienen sus ids (`latest.balance.<fila>`, `latest.market.<fila>`, las mismas filas que imprimen `report.BALANCE_ROWS` y `LATEST_MARKET_ROWS`; las acciones en `shares`, no en dinero); sin ellas una nota que quisiera escribir en la prosa el VE del balance intermedio no tendría cómo y caería en la regla 6. Una prueba fija los doce ids, su texto y el hueco de la fila que el balance no trae.
8. **La corrida dice qué tablas son obligatorias** (`required`: `summary_figures`, y `overrides` si la corrida la tiene). `check-note` (Task 11) falla una nota que no las trae: sin ellas se imprimiría un informe sin las cifras clave o sin la lista de juicios con que se leyeron. Lo decide el motor al escribir la corrida y no la nota.
9. **El mundo de pruebas `aapl_world` es de sesión** (una sola carga de Apple para todas las tareas 9 a 16, unos 3 s) y solo se lee: quien necesite cambiar el fichero lo copia con `World.copy_to`.

**Files:**
- Create: `src/valor/references.py`, `src/valor/runfile.py`, `tests/run_support.py`, `tests/test_references.py`, `tests/test_run_cli.py`
- Modify: `src/valor/cli.py`, `tests/conftest.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.METRIC_GROUPS`, `STABILITY_ROWS`, `LATEST_ROWS`, `BALANCE_ROWS`, `LATEST_MARKET_ROWS`, `KINDS`, `UNIT_KIND`, `Notes`, `figure`, `spanish`; `store.Store.documents`; `report_tables` y `latest` tal como los llama `cmd_report_tables`.
- Produces: `valor.references.build_references(analysis, accounts, graham, latest) -> dict[id, entry]` con `entry = {"label", "kind", "unit", "scale", "series", "values": {año o "current": {"value": str|None, "mark", "text", "caveats", "reason"}}}`; `resolve(references, name, year) -> (id, cell)` o `RefError(code)`; `inline_text(cell, kind, unit, currency)`; `CURRENT = "current"`. `valor.runfile`: `RUN_FORMAT = "valor-run/1"`, `REQUIRED_TABLES`, `build_run(...)` (la corrida lleva `required`), `write_json(path, payload)` (atómico), `load_run(path)` (o `RunFileError`), `snapshots_of(path)`, `document_entries(documents)`, `document_id(doc)`, `check_path(run_path)` (`<stem>.check.json`), `sha256_file`. `valor report-tables ... --run PATH`. En las pruebas: la fixture de sesión `aapl_world` (`World.data_dir`, `.run_path`, `.answer`, `.run`, `.copy_to(folder)`) y `run_support.report_tables(data_dir, *args)`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Primero el mundo de pruebas, que usarán las tareas siguientes:

Fichero `tests/run_support.py`:

```python
"""Apple, fetched once from the frozen cache with a stored quote, and its run file: the world the
note commands (render, check, PDF) are tried in. Offline, at a fixed date, no network."""

from __future__ import annotations

import json
import shutil
import socket
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

APPLE = "sec:0000320193"
NOW = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
PRICE_DATE = date(2026, 10, 20)
NOTE_NAME = "Apple (AAPL) 2026-10-22"


@dataclass(frozen=True)
class World:
    data_dir: Path
    run_path: Path
    answer: dict  # what `valor report-tables` printed
    run: dict  # what it wrote to the run file

    def copy_to(self, folder: Path) -> Path:
        """The run file in another folder, to be changed there; returns its path."""
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / self.run_path.name
        shutil.copy(self.run_path, target)
        return target


def build_world(root: Path) -> World:
    shutil.copytree(golden_cache("AAPL"), root / "cache")
    run_cli(root, "fetch", "AAPL", "--years", "12")
    store = Store(root / "valor.sqlite")
    store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    store.add_quote(QuoteRow(APPLE, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD",
                             PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    run_path = root / "notes" / f"{NOTE_NAME}.json"
    answer = report_tables(root, "--run", str(run_path))
    return World(root, run_path, answer, json.loads(run_path.read_text(encoding="utf-8")))


def report_tables(data_dir: Path, *args: str) -> dict:
    """``valor report-tables AAPL --years 10`` plus ``args``, at the fixed date and offline."""
    def no_network(*a, **k):
        raise AssertionError("a note command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: NOW)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        return run_cli(data_dir, "report-tables", "AAPL", "--years", "10", *args)
```

En `tests/conftest.py`, sustituye:

```python
    _isolate(monkeypatch, tmp_path_factory.mktemp("home"))
```

por:

```python
    _isolate(monkeypatch, tmp_path_factory.mktemp("home"))


@pytest.fixture(scope="session")
def aapl_world(tmp_path_factory):
    """Apple fetched once for the whole session (see ``run_support``): read it, never change it;
    copy the run file (``World.copy_to``) to try a change."""
    from run_support import build_world

    return build_world(tmp_path_factory.mktemp("aapl-world"))
```

Fichero `tests/test_references.py`:

```python
"""The quotable figures of a run: ids, the text a sentence gets, and the refusals."""

from decimal import Decimal

import pytest

from valor.references import (
    CURRENT,
    RefError,
    build_references,
    candidates,
    caveats,
    inline_text,
    resolve,
)
from valor.report import BALANCE_ROWS, LATEST_MARKET_ROWS, METRIC_GROUPS, STABILITY_ROWS

D = Decimal


def cell(value, mark="✓", reason=None, **extra):
    if value is None:
        return {"value": None, "mark": "—", "reason": reason or "not_tagged"}
    return {"value": D(str(value)), "mark": mark, **extra}


@pytest.mark.parametrize("value, kind, unit, text", [
    ("394328000000", "millions", "currency", "394.328,0 M USD ✓"),
    ("0.1534", "pct", "", "15,3 % ✓"),
    ("1.25", "times", "", "1,3x ✓"),
    ("6.11", "plain", "per_share", "6,11 USD ✓"),
    ("15552752000", "millions", "shares", "15.552,8 M acc. ✓"),
    ("-12000000", "net_millions", "currency", "Caja neta 12,0 M USD ✓"),
    ("12000000", "net_millions", "currency", "12,0 M USD ✓"),
    ("0.0004", "pct", "", "<0,1 % ✓"),
])
def test_a_figure_reads_as_number_unit_and_mark(value, kind, unit, text):
    assert inline_text(cell(value), kind, unit, "USD") == text


def test_a_figure_without_a_value_has_no_text():
    assert inline_text(cell(None), "millions", "currency", "USD") is None
    assert inline_text(None, "millions", "currency", "USD") is None


def test_a_count_has_neither_unit_nor_mark():
    assert inline_text({"value": D(3), "mark": ""}, "int", "", "USD") == "3"


def test_what_the_engine_says_about_a_figure_is_beside_it_not_inside_the_sentence():
    zero = cell("5000000", "✓J", notes=["assumed_zero:minorities_bs@2023"])
    assert inline_text(zero, "millions", "currency", "USD") == "5,0 M USD ✓J"
    assert caveats(zero, "millions") == ["tratada como 0: minorities_bs"]
    assert caveats(cell("5000000"), "millions") == []
    assert caveats(cell(None), "millions") == []


def stubs(years=(2022, 2023)):
    ys = [str(y) for y in years]
    accounts = {"currency": "USD", "fiscal_years": list(years), "lines": [
        {"line_item": "revenue", "label": "Ventas", "statement": "is", "unit": "currency",
         "values": {"2022": cell("100000000"), "2023": cell("120000000")}},
        {"line_item": "eps_diluted", "label": "BPA diluido", "statement": "is", "unit": "per_share",
         "values": {"2022": cell("1.5"), "2023": cell(None, reason="not_tagged")}}]}
    series = {group: {key: {y: cell("0.1") for y in ys} for key, _, _ in rows}
              for _, (_, group, rows) in METRIC_GROUPS.items()}
    series["per_share"]["eps_diluted"]["2023"] = cell("1.6")
    analysis = {
        "currency": "USD", "fiscal_years": list(years), "series": series,
        "averages": {"roce": {"last5": cell("0.2"), "full": cell("0.18")},
                     "roic": {"last5": cell("0.15"), "full": cell(None)}},
        "stability": {key: {part: cell("0.05") for part in ("stdev", "min", "max")}
                      for key, _ in STABILITY_ROWS},
        "market": {"price": cell("250", "Q"), "market_cap": cell("3500000000000", "Q"),
                   "ev": {"adjusted": cell("3600000000000", "Q")},
                   "ratios": {"per": cell("30", "Q"), "ev_ebit": cell("25", "Q"),
                              "price_book": cell("40", "Q")},
                   "yields": {"fcf_yield_adjusted_last5": cell("0.03", "Q")}}}
    graham = {"passed": 3, "covered": 1, "failed": 2, "unknown": 1, "of": 7}
    return analysis, accounts, graham, {"available": False}


def test_every_kind_of_figure_has_an_id_with_its_namespace():
    refs = build_references(*stubs())
    assert {"line.revenue", "metric.roce", "avg.roce.last5", "stability.roic.stdev", "market.price",
            "market.ev_adjusted", "market.per", "market.fcf_yield_adjusted_last5",
            "graham.passed", "graham.of"} <= set(refs)
    assert list(refs) == sorted(refs)  # the same data always gives the same file
    assert not [i for i in refs if i.startswith("latest.")]  # no interim report, no latest


def test_a_figure_per_year_has_a_column_for_each_year_and_the_others_one_current_value():
    refs = build_references(*stubs())
    assert refs["line.revenue"]["series"] and list(refs["line.revenue"]["values"]) == ["2022", "2023"]
    assert not refs["market.price"]["series"] and list(refs["market.price"]["values"]) == [CURRENT]
    assert refs["line.revenue"]["values"]["2023"] == {
        "value": "120000000", "mark": "✓", "text": "120,0 M USD ✓", "caveats": [], "reason": None}
    assert refs["line.revenue"]["scale"] == "1000000" and refs["line.revenue"]["unit"] == "M USD"


def test_a_missing_figure_keeps_the_reason_of_the_engine():
    gap = build_references(*stubs())["line.eps_diluted"]["values"]["2023"]
    assert gap["value"] is None and gap["text"] is None and gap["reason"] == "not_tagged"


def test_a_share_count_is_quoted_in_shares_and_not_in_money():
    refs = build_references(*stubs())
    assert refs["metric.shares_diluted"]["unit"] == "M acc."
    assert refs["metric.eps_diluted"]["unit"] == "USD"
    assert refs["metric.shares_change"]["unit"] == "%"


def test_the_metrics_of_the_report_have_one_id_each():
    keys = [key for _, (_, _, rows) in METRIC_GROUPS.items() for key, _, _ in rows]
    assert len(keys) == len(set(keys))  # `metric.<key>` would otherwise hide one of two figures


def test_the_latest_period_is_quotable_when_there_is_one():
    analysis, accounts, graham, _ = stubs()
    line = {"revenue": {"current": cell("109417000000"), "prior": cell("94036000000"),
                        "change": cell("0.1635")}}
    latest = {"available": True, "currency": "USD", "quarter": {"lines": line}, "year_to_date": None,
              "ltm": {"lines": {"revenue": cell("466823000000")}},
              "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.quarter.revenue.current"]["values"][CURRENT]["text"] == "109.417,0 M USD ✓"
    assert refs["latest.quarter.revenue.change"]["values"][CURRENT]["text"] == "16,4 % ✓"
    assert refs["latest.ltm.revenue"]["values"][CURRENT]["value"] == "466823000000"
    assert not [i for i in refs if i.startswith("latest.ytd")]


def test_the_ltm_ratios_and_the_interim_balance_are_quotable_too():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}},
              "balance_sheet": {"date": "2026-06-27", "net_debt": cell("-12000000000"),
                                "liquid": cell("48000000000"), "current_ratio": cell("1.1")},
              "market": {"shares": cell("15000000000"), "market_cap": cell("3700000000000", "Q"),
                         "per_cap_ltm": cell("33", "Q"), "adjusted_ev": cell("3690000000000", "Q"),
                         "ev_ebit_ltm": cell("29", "Q"), "ev_with_leases": cell("3690000000000", "Q"),
                         "fcf_yield_ltm": cell("0.05", "Q")}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.market.fcf_yield_ltm"]["values"][CURRENT]["text"] == "5,0 % Q"
    assert refs["latest.market.shares"]["values"][CURRENT]["text"] == "15.000,0 M acc. ✓"
    assert refs["latest.balance.net_debt"]["values"][CURRENT]["text"] == "Caja neta 12.000,0 M USD ✓"
    gap = refs["latest.balance.financial_debt"]["values"][CURRENT]  # the balance has no such row
    assert gap["value"] is None and gap["reason"] == "not_computed"
    assert {i for i in refs if i.startswith(("latest.balance.", "latest.market."))} == {
        *(f"latest.balance.{key}" for key, _, _ in BALANCE_ROWS),
        *(f"latest.market.{key}" for key, _, _ in LATEST_MARKET_ROWS)}


def test_a_balance_the_record_does_not_have_gives_every_row_its_reason():
    analysis, accounts, graham, _ = stubs()
    latest = {"available": True, "currency": "USD", "quarter": {"lines": {}}, "year_to_date": None,
              "ltm": {"lines": {}}, "balance_sheet": {"date": "2026-06-27", "reason": "no_balance_sheet"},
              "market": {key: cell(None) for key, _, _ in LATEST_MARKET_ROWS}}
    refs = build_references(analysis, accounts, graham, latest)
    assert refs["latest.balance.liquid"]["values"][CURRENT]["reason"] == "no_balance_sheet"


def test_a_name_that_is_unique_without_its_namespace_stands_for_its_id():
    refs = build_references(*stubs())
    assert candidates(refs, "revenue") == ["line.revenue"]
    assert candidates(refs, "line.revenue") == ["line.revenue"]
    assert candidates(refs, "roce.last5") == ["avg.roce.last5"]
    assert candidates(refs, "per") == ["market.per"]
    assert candidates(refs, "nothing") == []
    assert resolve(refs, "revenue", "2023")[0] == "line.revenue"
    assert resolve(refs, "per", None)[1]["text"] == "30,0x Q"


@pytest.mark.parametrize("name, year, code", [
    ("nothing", "2023", "unknown_reference"),
    ("eps_diluted", "2023", "ambiguous_reference"),   # a line and a metric of the same name
    ("line.revenue", None, "year_required"),
    ("market.price", "2023", "year_not_applicable"),
    ("line.revenue", "2031", "year_not_available"),
    ("line.eps_diluted", "2023", "reference_without_value"),
    ("avg.roic.full", None, "reference_without_value"),
])
def test_a_reference_that_cannot_be_resolved_says_why_with_a_code(name, year, code):
    with pytest.raises(RefError) as err:
        resolve(build_references(*stubs()), name, year)
    assert err.value.code == code


def test_the_message_of_an_ambiguous_name_lists_the_ids_and_that_of_a_gap_gives_the_reason():
    refs = build_references(*stubs())
    with pytest.raises(RefError, match=r"line\.eps_diluted, metric\.eps_diluted"):
        resolve(refs, "eps_diluted", "2023")
    with pytest.raises(RefError, match=r"not_tagged.*missing in the text"):
        resolve(refs, "line.eps_diluted", "2023")
```

Fichero `tests/test_run_cli.py`:

```python
"""``valor report-tables --run``: the file of a run, beside the note, on Apple."""

import hashlib
import json
from pathlib import Path

from run_support import report_tables

from valor.cli import main
from valor.runfile import build_run


def test_the_run_file_holds_the_tables_exactly_as_printed(aapl_world):
    run, answer = aapl_world.run, aapl_world.answer
    assert run["format"] == "valor-run/1"
    assert run["tables"] == answer["tables"] and run["order"] == answer["order"]
    assert answer["run"] == str(aapl_world.run_path)
    assert (run["company"], run["ticker"], run["company_id"]) == (
        "Apple Inc.", "AAPL", "sec:0000320193")
    assert run["as_of"] == "2026-10-22"
    assert run["params"] == {"years": 10, "peers": [], "fcf_window": None, "lynch": None,
                             "min_revenue_eur": "2000"}
    assert run["engine"].startswith("valor 0.1.0; chart ")
    assert run["snapshots"] == []


def test_the_engine_figures_of_apple_are_quotable_with_their_year(aapl_world):
    refs = aapl_world.run["references"]
    # the frozen 10-K of fiscal 2023: 383.285 M of net sales, 96.995 M of net income, 6.13 of EPS
    revenue = refs["line.revenue"]["values"]["2023"]
    assert (revenue["value"], revenue["text"]) == ("383285000000", "383.285,0 M USD ✓")
    assert refs["line.net_profit_attrib"]["values"]["2023"]["text"] == "96.995,0 M USD ✓"
    assert refs["line.eps_diluted"]["values"]["2023"]["text"] == "6,13 USD ✓"
    assert refs["market.price"]["values"]["current"]["text"] == "250,00 USD Q"


def test_the_text_of_a_quotable_figure_is_the_cell_of_the_table_plus_its_unit(aapl_world):
    table = aapl_world.run["tables"]["accounts_is"]
    assert "383.285,0 ✓" in table  # the table writes the same number, without the unit
    assert aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"] == "383.285,0 M USD ✓"


def test_the_stored_documents_are_listed_with_the_hash_of_their_text(aapl_world):
    docs = aapl_world.run["documents"]
    assert docs and all(d["id"] and d["kind"] == "sec_filing" for d in docs)
    for doc in docs:
        assert doc["text_sha256"] == hashlib.sha256(Path(doc["text_path"]).read_bytes()).hexdigest()


def test_two_runs_over_the_same_data_write_the_same_bytes(aapl_world, tmp_path):
    again = tmp_path / "again.json"
    report_tables(aapl_world.data_dir, "--run", str(again))
    assert again.read_bytes() == aapl_world.run_path.read_bytes()


def test_the_snapshots_already_in_a_run_file_survive_a_new_run(aapl_world, tmp_path):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["snapshots"] = [{"id": "web-0123456789ab", "url": "https://example.test/a", "tier": "B"}]
    path.write_text(json.dumps(run), encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["snapshots"] == run["snapshots"]


def test_a_run_file_of_another_company_is_not_overwritten(aapl_world, tmp_path, capsys):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["company_id"] = "sec:0000021344"
    path.write_text(json.dumps(run), encoding="utf-8")
    before = path.read_bytes()
    code = main(["report-tables", "AAPL", "--years", "10", "--run", str(path)],
                env={"VALOR_DATA_DIR": str(aapl_world.data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "run_of_another_company"
    assert path.read_bytes() == before


def test_a_file_that_is_not_a_run_is_replaced(aapl_world, tmp_path):
    path = tmp_path / "x.json"
    path.write_text("not json", encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == "valor-run/1"


def test_the_run_names_the_tables_a_note_cannot_go_without(aapl_world):
    assert aapl_world.run["required"] == ["summary_figures"]  # Apple has no overrides: none is required
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                      order=["summary_figures", "overrides", "accounts_is"],
                      tables={"summary_figures": "a", "overrides": "b", "accounts_is": "c"},
                      references={}, documents=[], snapshots=[], engine="test")
    assert built["required"] == ["summary_figures", "overrides"]


def test_without_run_nothing_is_written_and_the_answer_has_no_run_key(aapl_world, tmp_path):
    answer = report_tables(aapl_world.data_dir)
    assert "run" not in answer and answer["tables"] == aapl_world.answer["tables"]
```

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_references.py tests/test_run_cli.py
```

Esperado: `2 errors` de recogida: `ModuleNotFoundError: No module named 'valor.references'` y `No module named 'valor.runfile'`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/references.py`:

```python
"""The figures a note may quote: every one has an id, a year (or none) and the text the engine writes.

A note never types an engine figure: it writes ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a
figure of today, such as a price ratio) and ``valor render-note`` puts in the text kept here, with
its mark. ``valor check-note`` reads the same entries back to see that a number is the one the
engine gave for that line and that year. Pure: it only reads the answers of ``analyse``,
``graham``, ``latest`` and the accounts, the same ones ``report_tables`` reads.

Ids have a namespace (``line.revenue``, ``metric.roce``, ``avg.roce.last5``, ``stability.roic.stdev``,
``market.per``, ``graham.passed``, ``latest.quarter.revenue.current``). The spec writes the id
without it; a name that is unique without its namespace (``{{valor:revenue:2023}}``) also works.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from valor.report import (
    BALANCE_ROWS,
    KINDS,
    LATEST_MARKET_ROWS,
    LATEST_ROWS,
    METRIC_GROUPS,
    NET_CASH,
    STABILITY_ROWS,
    UNIT_KIND,
    Notes,
    figure,
    spanish,
)

CURRENT = "current"  # the key of the only value of a figure that has no year
SHARES_UNIT = " M acc."
LATEST_KIND = {key: kind for key, _, kind in LATEST_ROWS}
LATEST_BLOCKS = (("quarter", "latest.quarter"), ("year_to_date", "latest.ytd"))


class RefError(Exception):
    """A reference that cannot be resolved; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def unit_text(kind: str, unit: str, currency: str) -> str:
    """What follows the number: ``%`` and ``x`` come with the kind; an amount says its currency."""
    suffix = KINDS[kind][2]
    if suffix:
        return suffix
    if unit == "shares":
        return SHARES_UNIT
    if kind in ("millions", "net_millions"):
        return f" M {currency}"
    if kind == "plain":
        return f" {currency}"
    return ""


def inline_text(cell: dict[str, Any] | None, kind: str, unit: str, currency: str) -> str | None:
    """The figure as it reads inside a sentence: number, unit and mark. ``None`` when there is no
    value. What the engine had to say about it (a zero it assumed, a figure it computed) is in
    ``caveats``, for whoever writes the sentence; the mark says there is something to read."""
    if cell is None or cell.get("value") is None:
        return None
    scale, places, _ = KINDS[kind]
    value = Decimal(str(cell["value"])) / scale
    prefix = ""
    if kind.startswith("net_") and value < 0:
        value, prefix = -value, f"{NET_CASH} "
    text = f"{prefix}{spanish(value, places)}{unit_text(kind, unit, currency)}"
    if cell.get("mark"):
        text += f" {cell['mark']}"
    return text


def caveats(cell: dict[str, Any] | None, kind: str) -> list[str]:
    """What the tables would footnote beside this figure, worded as they word it."""
    if cell is None or cell.get("value") is None:
        return []
    notes = Notes()
    figure(cell, kind, notes)
    return notes.items


def _entry(label: str, kind: str, unit: str, currency: str, cells: dict[str, dict[str, Any] | None],
           *, series: bool) -> dict[str, Any]:
    values: dict[str, dict[str, Any]] = {}
    for key, cell in cells.items():
        has = cell is not None and cell.get("value") is not None
        values[key] = {
            "value": format(Decimal(str(cell["value"])), "f") if has else None,
            "mark": cell["mark"] if has and cell.get("mark") else None,
            "text": inline_text(cell, kind, unit, currency), "caveats": caveats(cell, kind),
            "reason": None if has else (cell or {}).get("reason") or "not_computed"}
    return {"label": label, "kind": kind, "unit": unit_text(kind, unit, currency).strip(),
            "scale": format(KINDS[kind][0], "f"), "series": series, "values": values}


def _count(value: int) -> dict[str, Any]:
    return {"value": Decimal(value), "mark": ""}


def build_references(analysis: dict[str, Any], accounts: dict[str, Any], graham: dict[str, Any],
                     latest: dict[str, Any]) -> dict[str, dict[str, Any]]:
    """Every figure of the run a note can quote, by id. Sorted by id, so the same stored data
    always gives the same file."""
    refs: dict[str, dict[str, Any]] = {}
    currency = accounts["currency"]
    years = [str(y) for y in accounts["fiscal_years"]]
    for line in accounts["lines"]:
        refs[f"line.{line['line_item']}"] = _entry(
            line["label"], UNIT_KIND[line["unit"]], line["unit"], currency,
            {y: line["values"].get(y) for y in years}, series=True)
    metric_years = [str(y) for y in analysis["fiscal_years"]]
    for _, (_, group, rows) in METRIC_GROUPS.items():
        for key, label, kind in rows:
            # a share count is the one "millions" row of the metrics that is not money
            unit = ("shares" if key.startswith("shares_") and kind == "millions"
                    else "per_share" if kind == "plain" else "currency")
            refs[f"metric.{key}"] = _entry(
                label, kind, unit, analysis["currency"],
                {y: analysis["series"][group][key].get(y) for y in metric_years}, series=True)
    for name, windows in analysis["averages"].items():
        for window, cell in windows.items():
            refs[f"avg.{name}.{window}"] = _entry(
                f"{name.upper()} medio ({window})", "pct", "", currency, {CURRENT: cell}, series=False)
    for key, label in STABILITY_ROWS:
        for part, cell in analysis["stability"][key].items():
            refs[f"stability.{key}.{part}"] = _entry(
                f"{label}, {part}", "pct", "", currency, {CURRENT: cell}, series=False)
    market = analysis["market"]
    market_rows = [("price", "Precio", "plain", "per_share", market["price"]),
                   ("market_cap", "Capitalización", "millions", "currency", market["market_cap"]),
                   *[(f"ev_{k}", f"VE {k}", "millions", "currency", c) for k, c in market["ev"].items()],
                   *[(k, k, "times", "", c) for k, c in market["ratios"].items()],
                   *[(k, k, "pct", "", c) for k, c in market["yields"].items()]]
    for key, label, kind, unit, cell in market_rows:
        refs[f"market.{key}"] = _entry(label, kind, unit, analysis["currency"], {CURRENT: cell},
                                       series=False)
    for key in ("passed", "covered", "failed", "unknown", "of"):
        refs[f"graham.{key}"] = _entry(f"Graham: {key}", "int", "", currency,
                                       {CURRENT: _count(graham[key])}, series=False)
    if latest.get("available"):
        for block, prefix in LATEST_BLOCKS:
            if latest.get(block):
                for key, cells in latest[block]["lines"].items():
                    for side in ("current", "prior", "change"):
                        if cells.get(side) is not None:
                            kind = "pct" if side == "change" else LATEST_KIND.get(key, "millions")
                            refs[f"{prefix}.{key}.{side}"] = _entry(
                                f"{key} ({prefix}, {side})", kind, "currency", latest["currency"],
                                {CURRENT: cells[side]}, series=False)
        for key, cell in latest["ltm"]["lines"].items():
            refs[f"latest.ltm.{key}"] = _entry(
                f"{key} (últimos doce meses)", LATEST_KIND.get(key, "millions"), "currency",
                latest["currency"], {CURRENT: cell}, series=False)
        balance = latest["balance_sheet"]
        for key, label, kind in BALANCE_ROWS:
            refs[f"latest.balance.{key}"] = _entry(
                f"{label} (balance intermedio)", kind, "currency", latest["currency"],
                {CURRENT: balance.get(key) or {"value": None,
                                               "reason": balance.get("reason", "not_computed")}},
                series=False)
        for key, label, kind in LATEST_MARKET_ROWS:
            refs[f"latest.market.{key}"] = _entry(
                f"{label} (últimos doce meses)", kind, "shares" if key == "shares" else "currency",
                latest["currency"], {CURRENT: latest["market"][key]}, series=False)
    return dict(sorted(refs.items()))


def candidates(references: dict[str, dict[str, Any]], name: str) -> list[str]:
    """The ids a name stands for: the id itself, or the ids that are ``name`` once the namespace
    is taken off."""
    if name in references:
        return [name]
    return [i for i in references if i.partition(".")[2] == name]


def resolve(references: dict[str, dict[str, Any]], name: str, year: str | None) -> tuple[str, dict[str, Any]]:
    """``(id, cell)`` of ``{{valor:name:year}}``. Every refusal is a ``RefError`` with a code
    a caller can branch on; one that cannot be told apart from another is a bug of the caller."""
    found = candidates(references, name)
    if not found:
        raise RefError("unknown_reference", f"{name!r} is not a figure of this run")
    if len(found) > 1:
        raise RefError("ambiguous_reference",
                              f"{name!r} could be {', '.join(found)}: write the namespace")
    entry = references[found[0]]
    if entry["series"] and year is None:
        raise RefError("year_required", f"{found[0]} is a figure per year: "
                                               f"write {{{{valor:{found[0]}:<FY>}}}}")
    if not entry["series"] and year is not None:
        raise RefError("year_not_applicable", f"{found[0]} has no year: write "
                                                     f"{{{{valor:{found[0]}}}}}")
    key = year if entry["series"] else CURRENT
    cell = entry["values"].get(str(key))
    if cell is None:
        raise RefError("year_not_available", f"{found[0]} has no column for {year}: "
                                                    f"{', '.join(entry['values'])}")
    if cell["value"] is None:
        raise RefError("reference_without_value", f"{found[0]} has no value"
                              f"{f' for {year}' if year else ''} ({cell['reason']}): say it is "
                              "missing in the text instead")
    return found[0], cell
```

Fichero `src/valor/runfile.py`:

```python
"""The file of a run (``<note>.json``): what the engine said, kept beside the note.

``valor report-tables --run PATH`` writes it; ``render-note``, ``check-note``, ``render-pdf`` and
``check-pdf`` read it and nothing else from the engine, so they need no database and no network, and
a note is checked against the figures it was written from even if the store has moved on since.
The check result sits beside it: ``<stem>.json`` and ``<stem>.check.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from valor.store import Document

RUN_FORMAT = "valor-run/1"
# The tables a note cannot go without: the key figures and the mapping overrides (a judgement, J) the
# figures were read with. ``check-note`` fails a note that lacks one the run has.
REQUIRED_TABLES = ("summary_figures", "overrides")
CHECK_SUFFIX = ".check.json"


class RunFileError(Exception):
    """The run file is missing, is not JSON or is not a run of this engine."""


def document_id(doc: Document) -> str:
    """The name a note cites a stored document by: the accession of a filing, or the folder name the
    document was stored under when it has none."""
    return doc.accession or f"doc-{hashlib.sha256(doc.url.encode()).hexdigest()[:12]}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document_entries(documents: Iterable[Document]) -> list[dict[str, Any]]:
    """What a citation may point at: id, kind, URL, filing date, the stored text and its hash. A
    text that is not on disk any more is listed without a hash, so a citation to it fails loudly."""
    out = []
    for doc in documents:
        path = Path(doc.text_path)
        out.append({"id": document_id(doc), "kind": doc.kind, "url": doc.url, "filed": doc.filed,
                    "text_path": str(path),
                    "text_sha256": sha256_file(path) if path.is_file() else None})
    return sorted(out, key=lambda entry: entry["id"])


def build_run(*, company: str, ticker: str | None, company_id: str, as_of: str,
              params: dict[str, Any], order: list[str], tables: dict[str, str],
              references: dict[str, dict[str, Any]], documents: list[dict[str, Any]],
              snapshots: list[dict[str, Any]], engine: str) -> dict[str, Any]:
    return {"format": RUN_FORMAT, "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "references": references, "documents": documents,
            "snapshots": snapshots}


def write_json(path: Path, payload: object) -> None:
    """Whole or not at all: a reader never sees half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, path)


def load_run(path: Path) -> dict[str, Any]:
    try:
        run = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RunFileError(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    except ValueError as exc:
        raise RunFileError(f"{path}: not valid JSON ({exc})") from exc
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        found = run.get("format") if isinstance(run, dict) else type(run).__name__
        raise RunFileError(f"{path}: not a run file of this engine (format {found!r}, "
                           f"expected {RUN_FORMAT!r}): run `valor report-tables ... --run {path}`")
    return run


def snapshots_of(path: Path) -> list[dict[str, Any]]:
    """The snapshots already registered in the run file at ``path``, if there is one: a new
    ``report-tables --run`` keeps them, because what was stored is not the engine's to forget."""
    try:
        return list(load_run(path)["snapshots"])
    except (RunFileError, KeyError):
        return []


def check_path(run_path: Path) -> Path:
    """``<stem>.check.json`` beside ``<stem>.json``."""
    return run_path.with_name(run_path.stem + CHECK_SUFFIX)
```

En `src/valor/cli.py`, sustituye:

```python
from decimal import Decimal, InvalidOperation
from typing import Any
```

por:

```python
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any
```

En `src/valor/cli.py`, sustituye:

```python
import valor.quote as market
from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
```

por:

```python
import valor.quote as market
from valor import __version__
from valor.analysis import COST_OF_CAPITAL, LYNCH_CATEGORIES, AnalysisError, analyse
```

En `src/valor/cli.py`, sustituye:

```python
from valor.redact import redact
from valor.report import report_tables, restrict_years
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
```

por:

```python
from valor.redact import redact
from valor.references import build_references
from valor.report import report_tables, restrict_years
from valor.runfile import (
    RunFileError,
    build_run,
    document_entries,
    load_run,
    snapshots_of,
    write_json,
)
from valor.sec.client import CompanyMatch, SecClient, UnsupportedQuery, is_financial_sic
```

En `src/valor/cli.py`, sustituye:

```python
        out["latest_note"] = recent["note"]
    _emit(out)
```

por:

```python
        out["latest_note"] = recent["note"]
    if args.run:
        path = Path(args.run)
        _guard_run_path(path, company)
        write_json(path, build_run(
            company=company.name, ticker=company.ticker, company_id=company.company_id,
            as_of=today.isoformat(),
            params={"years": args.years, "peers": list(args.peers), "fcf_window": args.fcf_window,
                    "lynch": args.lynch, "min_revenue_eur": format(minimum, "f")},
            order=list(tables), tables=tables,
            references=build_references(analysis, accounts, defensive, recent),
            documents=document_entries(ctx.store.documents(company.company_id)),
            snapshots=snapshots_of(path),
            engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}"))
        out["run"] = str(path)
    _emit(out)


def _guard_run_path(path: Path, company: Company) -> None:
    """A run file of another company at that path is somebody else's note: never overwritten."""
    if not path.exists():
        return
    try:
        other = load_run(path)["company_id"]
    except (RunFileError, KeyError):
        return  # not a run file (or a broken one): this command writes it afresh
    if other != company.company_id:
        raise CliError("run_of_another_company", f"{path} holds the run of {other}, not of "
                                                 f"{company.company_id}: use another path")
```

En `src/valor/cli.py`, sustituye:

```python
                   help="as in `valor graham`")
    s.set_defaults(func=cmd_report_tables)
```

por:

```python
                   help="as in `valor graham`")
    s.add_argument("--run", metavar="PATH",
                   help="also write the run file (<note>.json) the note commands read: tables, "
                        "quotable figures and stored documents")
    s.set_defaults(func=cmd_report_tables)
```

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_references.py tests/test_run_cli.py tests/test_report_cli.py tests/test_report_golden.py
.venv/bin/ruff check -q .
```

Esperado: todas pasan (38 pruebas nuevas) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if entry[\"series\"] and year is None:"
new = "if False:"
tests = ["tests/test_references.py"]
note = "a figure per year can be quoted without a year"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if not entry[\"series\"] and year is not None:"
new = "if False:"
tests = ["tests/test_references.py"]
note = "a figure of today can be quoted with a year"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "return [i for i in references if i.partition(\".\")[2] == name]"
new = "return [i for i in references if name in i]"
tests = ["tests/test_references.py"]
note = "a name matches every id that contains it"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if len(found) > 1:"
new = "if len(found) > 5:"
tests = ["tests/test_references.py"]
note = "an ambiguous name picks the first id"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "    if cell.get(\"mark\"):\n        text += f\" {cell['mark']}\"\n    return text"
new = "    return text"
tests = ["tests/test_references.py"]
note = "the text of a figure has no mark"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if kind.startswith(\"net_\") and value < 0:"
new = "if False and value < 0:"
tests = ["tests/test_references.py"]
note = "a net cash is shown as a negative debt"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "return dict(sorted(refs.items()))"
new = "return refs"
tests = ["tests/test_references.py"]
note = "the ids are not in a fixed order"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "if cell[\"value\"] is None:\n        raise"
new = "if False:\n        raise"
tests = ["tests/test_references.py"]
note = "a figure with no value is quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "return list(load_run(path)[\"snapshots\"])"
new = "return []"
tests = ["tests/test_run_cli.py"]
note = "a new run forgets the stored snapshots"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "\"text_sha256\": sha256_file(path) if path.is_file() else None"
new = "\"text_sha256\": None"
tests = ["tests/test_run_cli.py"]
note = "a document is listed without the hash of its text"

[[mutation]]
task = "p3-9"
file = "src/valor/cli.py"
old = "if other != company.company_id:"
new = "if False:"
tests = ["tests/test_run_cli.py"]
note = "a run file of another company is overwritten"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "            unit = (\"shares\" if key.startswith(\"shares_\") and kind == \"millions\""
new = "            unit = (\"shares\" if False"
tests = ["tests/test_references.py"]
note = "a share count is quoted in money"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "for key, label, kind in BALANCE_ROWS:\n            refs[f\"latest.balance.{key}\"]"
new = "for key, label, kind in ():\n            refs[f\"latest.balance.{key}\"]"
tests = ["tests/test_references.py"]
note = "the interim balance cannot be quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "for key, label, kind in LATEST_MARKET_ROWS:\n            refs[f\"latest.market.{key}\"]"
new = "for key, label, kind in ():\n            refs[f\"latest.market.{key}\"]"
tests = ["tests/test_references.py"]
note = "the ratios over the last twelve months cannot be quoted"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "\"shares\" if key == \"shares\" else \"currency\""
new = "\"currency\""
tests = ["tests/test_references.py"]
note = "the share count of the last twelve months is quoted in money"

[[mutation]]
task = "p3-9"
file = "src/valor/references.py"
old = "\"reason\": balance.get(\"reason\", \"not_computed\")}"
new = "\"reason\": \"not_computed\"}"
tests = ["tests/test_references.py"]
note = "a balance sheet the record lacks loses its reason"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "\"required\": [name for name in REQUIRED_TABLES if name in tables],"
new = "\"required\": [],"
tests = ["tests/test_run_cli.py"]
note = "a run that names no required table lets a note without its figures through"

[[mutation]]
task = "p3-9"
file = "src/valor/runfile.py"
old = "REQUIRED_TABLES = (\"summary_figures\", \"overrides\")"
new = "REQUIRED_TABLES = (\"summary_figures\",)"
tests = ["tests/test_run_cli.py"]
note = "the overrides table is not required: a note may leave out the judgements"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p3-9
```

Esperado: dieciocho líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`. Dos salen `KILLED (error: KeyError)`: las del balance intermedio y las de los ratios de los últimos doce meses, cuyo mutante quita las referencias y la prueba que las cita pide una que ya no está. El final dice `KILLS by assertion 16, by error 2, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/references.py src/valor/runfile.py src/valor/cli.py tests tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): report-tables --run writes the run file with the figures a note can cite"
```

Esperado: ningún `failed` y `ruff` sin salida.

