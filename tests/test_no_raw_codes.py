"""No raw reason code reaches a footnote of any frozen real company (Plan 8, C1).

The companies the command line can fetch offline from tests/golden: Apple, Coca-Cola, Walmart and Micron
from their 10-K, and Pluxee from its ESEF reports, the last one also with an own cash recorded. The count is
that of tools/count_note.py, the rule of the acceptance: a footnote line (of any table but the
interrogation) with an identifier of the engine in it, or with only chart line ids. The column «Código» of
unknowns and the table sources are cells, not footnote lines, and stay as they are.
"""

import importlib.util
import json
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
            for line in text.splitlines() if line.startswith("- ") and RAW_CODE.search(line)]


def test_no_footnote_of_any_table_is_a_raw_code(tables, tmp_path):
    path = tmp_path / "run.json"
    path.write_text(json.dumps({"tables": tables}), encoding="utf-8")
    counted = count_note.count(path)
    assert counted["tables"] >= 10 and counted["footnote_lines"] > 0  # it did count something
    assert counted["raw_code_lines"] == 0 and counted["raw_id_lines"] == 0, footnote_codes(tables)
    assert footnote_codes(tables) == []
    assert "motivo del motor" not in json.dumps(tables, ensure_ascii=False)  # the safety net never showed
