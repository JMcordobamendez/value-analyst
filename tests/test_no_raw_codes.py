"""No raw reason code reaches a footnote of any frozen real company (Plan 8, C1).

The companies the command line can fetch offline from tests/golden: Apple, Coca-Cola, Walmart and Micron
from their 10-K, and Pluxee from its ESEF reports, the last one also with an own cash recorded. The count is
that of tools/count_note.py, the rule of the acceptance: a footnote line (of any table but the
interrogation) with an identifier of the engine in it, or with only chart line ids. The column «Código» of
unknowns and the table sources are cells, not footnote lines, and stay as they are.
"""

import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest
from golden_support import golden_cache
from note_support import record_own_cash
from test_analysis_own_cash import ST_DEBT
from test_pluxee_golden import FLOAT, Pluxee, run

from valor.reasons import RAW_CODE

ROOT = Path(__file__).resolve().parent.parent
_spec = importlib.util.spec_from_file_location("count_note", ROOT / "tools" / "count_note.py")
count_note = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(count_note)

SEC = ["AAPL", "KO", "WMT", "MU"]

# What a reader must not meet in a cell, written here and not borrowed from the engine: a snake_case
# identifier, a ``line@year`` id, and a taxonomy-prefixed concept (``us-gaap:``, ``ifrs-full:``, a company
# prefix followed by a CamelCase name).
ENGINE_ID = re.compile(r"\b[a-z][a-z0-9]*_[a-z0-9_]+\b|\b[a-z][a-z0-9_]*@\d{4}\b"
                       r"|\b(?:us-gaap|ifrs-full|[a-z][a-z0-9]*):[A-Z][A-Za-z]+")
TAXONOMY_ID = re.compile(r"\b(?:us-gaap|ifrs-full|[a-z][a-z0-9]*):[A-Z][A-Za-z]+")
# The closed allowance, each entry deliberate: the column «Código» of the unknowns tables (the code is
# what the reader can quote to ask about a gap), and the concept names of the tables ``identity`` (the
# filed concept behind each figure) and ``overrides`` (the concept the user overrode), which are the
# filing's own names, never an engine code.
CODE_COLUMN = ("unknowns", "Código")
CONCEPT_TABLES = ("identity", "overrides")


@pytest.fixture(scope="module", params=[*SEC, "PLUXEE", "PLUXEE_OWN_CASH"])
def tables(request, tmp_path_factory):
    name = request.param
    root = tmp_path_factory.mktemp(name.lower())
    if name in SEC:
        shutil.copytree(golden_cache(name), root / "cache")
        env, ticker = {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"}, name
        assert run(env, "fetch", ticker, "--years", "12")[0] == 0
    else:
        world = Pluxee(root, [*FLOAT, ST_DEBT])
        env, ticker = world.env, "PLX"
        if name == "PLUXEE_OWN_CASH":
            record_own_cash(world, tmp_path_factory.mktemp("own-cash-pdf"))
    code, out = run(env, "report-tables", ticker)
    assert code == 0, out
    return out["tables"]


def footnote_codes(tables: dict[str, str]) -> list[str]:
    """The footnote lines that still name an engine identifier, for the message of a failure."""
    return [f"{name}: {line}" for name, text in tables.items() if not name.startswith("interrogation")
            for line in text.splitlines()
            if line.startswith("- ") and (RAW_CODE.search(line) or ENGINE_ID.search(line))]


def cell_codes(tables: dict[str, str]) -> list[str]:
    """The cells of table rows that carry an engine identifier, outside the closed allowance."""
    found = []
    for name, text in tables.items():
        if name.startswith("interrogation"):
            continue
        header: list[str] = []
        for line in text.splitlines():
            if not line.startswith("| ") or line.startswith("|---"):
                continue
            cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
            if not header:
                header = cells
                continue
            for column, cell in zip(header, cells, strict=False):
                if name.startswith(CODE_COLUMN[0]) and column == CODE_COLUMN[1]:
                    continue
                if name in CONCEPT_TABLES:
                    cell = TAXONOMY_ID.sub("", cell)  # the filing's concept names are allowed, a code is not
                if ENGINE_ID.search(cell):
                    found.append(f"{name} | {cells[0]} | {column}: {cell}")
    return found


def test_the_detectors_see_what_they_are_for():
    for code in ("not_tagged", "fails: x", "missing_input:ebit"):
        assert RAW_CODE.search(code), code
    assert not RAW_CODE.search("cifras: 2024")
    for code in ("dep_ppe", "ebit@2024", "us-gaap:Revenues", "ifrs-full:CashAndCashEquivalents", "plx:Float"):
        assert ENGINE_ID.search(code), code
    assert not ENGINE_ID.search("Ventas, CAGR 5 años 12,0 % ✓J [3]")


def test_no_cell_of_any_table_is_a_raw_code(tables):
    assert cell_codes(tables) == []


def test_no_footnote_of_any_table_is_a_raw_code(tables, tmp_path):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"tables": tables}), encoding="utf-8")
    counted = count_note.count(path)
    assert counted["tables"] >= 10 and counted["footnote_lines"] > 0  # it did count something
    assert counted["raw_code_lines"] == 0 and counted["raw_id_lines"] == 0, footnote_codes(tables)
    assert footnote_codes(tables) == []
    assert "motivo del motor" not in json.dumps(tables, ensure_ascii=False)  # the safety net never showed
