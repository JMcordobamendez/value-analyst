"""tools/count_note.py: the fixed counting rule of the acceptance of Plan 8 (footnote lines, raw codes, raw
line ids, empty cells and empty rows), on a note and on a run file."""

import importlib.util
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
TOOL = ROOT / "tools" / "count_note.py"
_spec = importlib.util.spec_from_file_location("count_note", TOOL)
count_note = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(count_note)

IDS = frozenset({"liquid_investments", "st_debt"})
KEY = """**Cifras clave (ejercicio 2024)**

| Cifra | Valor |
|---|---:|
| ROCE medio (5 años) | 12,0 % ✓ |
| ROIC medio (5 años) | — [1] |
| Cobertura de intereses | — [2] [3] |

- [1] no se puede calcular
- [2] falta la cifra
- [3] fails:cobertura"""
ACCOUNTS = """**Cuenta de resultados**

| Línea | 2023 | 2024 |
|---|---:|---:|
| Ingresos | 10,0 M ✓ | — [1] |
| Gastos | — [2] | — [1] [3] |

- [1] falta «ebit» de 2024: missing_input:ebit@2024(not_tagged)
- [2] tratada como 0: liquid_investments, st_debt
- [3] la cifra no se puede calcular: faltan datos del informe
- precio: 12,50 EUR"""
INTERROGATION = """| Pregunta | Respuesta |
|---|---|
| a | — |

- Tesis contraria de A (opus): not_tagged"""


def block(name: str, body: str) -> str:
    return f"<!-- valor-table:{name} -->\n{body}\n<!-- /valor-table:{name} -->"


TABLES = {"summary_figures": KEY, "accounts_is": ACCOUNTS, "interrogation": INTERROGATION}
NOTE = "\n\n".join(["# Nota", *(block(name, body) for name, body in TABLES.items()), "Fin."])
KEY_COUNTS = {"rows": 3, "empty_rows": 2, "empty_cells": 2, "footnote_lines": 3, "raw_code_lines": 1,
              "raw_id_lines": 0}
ACCOUNTS_COUNTS = {"rows": 2, "empty_rows": 1, "empty_cells": 3, "footnote_lines": 4, "raw_code_lines": 1,
                   "raw_id_lines": 1}


def write(tmp_path: Path, name: str, text: str) -> Path:
    path = tmp_path / name
    path.write_text(text, encoding="utf-8")
    return path


def test_a_note_is_counted_by_the_fixed_rule_table_by_table(tmp_path):
    got = count_note.count(write(tmp_path, "note.md", NOTE))
    assert got["by_table"] == {"summary_figures": KEY_COUNTS, "accounts_is": ACCOUNTS_COUNTS}
    assert got["tables"] == 2
    assert {key: got[key] for key in count_note.KEYS} == {
        key: KEY_COUNTS[key] + ACCOUNTS_COUNTS[key] for key in count_note.KEYS}


def test_the_table_of_the_interrogation_is_not_counted_even_when_split_in_parts(tmp_path):
    text = block("interrogation_2", INTERROGATION)
    assert count_note.count(write(tmp_path, "note.md", text))["tables"] == 0


def test_a_run_file_is_counted_like_the_note_it_would_become(tmp_path):
    run = {"tables": {name: block(name, body) for name, body in TABLES.items()}}
    from_run = count_note.count(write(tmp_path, "run.json", json.dumps(run)))
    assert from_run == count_note.count(write(tmp_path, "note.md", NOTE))


@pytest.mark.parametrize(("line", "kind"), [
    ("- [1] falta: missing_input:ebit@2024(not_tagged)", "raw_code_lines"),
    ("- [1] tratada como 0: liquid_investments, st_debt", "raw_id_lines"),
    ("- [1] tratada como 0: liquid_investments; y not_tagged", "raw_code_lines"),  # the two never overlap
    ("- [1] fails:no_data", "raw_code_lines"),
    ("- [1] la cifra no se puede calcular", None),
    ("- precio dado a mano, sin contrastar", None),
])
def test_a_footnote_line_is_a_raw_code_or_a_raw_line_id_or_neither(line, kind):
    got = count_note.count_block(line, IDS)
    assert got["footnote_lines"] == 1
    assert [key for key in ("raw_code_lines", "raw_id_lines") if got[key]] == ([kind] if kind else [])


def test_a_table_row_and_a_paragraph_are_not_footnote_lines():
    text = "| a | b |\n|---|---|\n| x_y_z | not_tagged |\nUn párrafo: not_tagged"
    assert count_note.count_block(text, IDS)["footnote_lines"] == 0


def test_an_empty_cell_is_the_dash_with_or_without_its_numbers_in_a_data_column_of_a_row():
    text = "\n".join(["| — | 2024 [1] |", "|---|---:|", "| — | — |", "| Ingresos | — [1] [2] |",
                       "| Gastos | — sin dato |", "| Otros | 10,0 M ✓ [1] |", "| A \\| B | — |"])
    got = count_note.count_block(text, IDS)
    assert got["rows"] == 5 and got["empty_cells"] == 3 and got["empty_rows"] == 3


def test_a_header_before_the_separator_is_never_counted():
    text = "| Cifra | — |\n|---|---:|\n| ROCE | 1,0 % ✓ |"
    assert count_note.count_block(text, IDS)["empty_cells"] == 0


def test_a_second_table_in_a_block_has_its_own_header():
    text = "| a | — |\n|---|---|\n| x | 1 |\n\n| b | — |\n|---|---|\n| y | — |"
    got = count_note.count_block(text, IDS)
    assert got["rows"] == 2 and got["empty_cells"] == 1


def run_tool(*args: str) -> subprocess.CompletedProcess[str]:
    """The child process reads the ``valor`` of this checkout, not whichever the environment has installed."""
    env = {**os.environ, "PYTHONPATH": str(ROOT / "src")}
    return subprocess.run([sys.executable, str(TOOL), *args], env=env, capture_output=True, text=True,
                          timeout=60)


def test_the_command_prints_the_counts_as_json(tmp_path):
    done = run_tool(str(write(tmp_path, "note.md", NOTE)))
    assert done.returncode == 0 and done.stderr == ""
    got = json.loads(done.stdout)
    assert got["footnote_lines"] == 7 and got["empty_cells"] == 5
    assert got["by_table"]["accounts_is"]["rows"] == 2


@pytest.mark.parametrize("name, text", [("absent.md", None), ("broken.json", "{"), ("other.json", "{}")])
def test_a_file_it_cannot_count_is_exit_1_with_one_line_on_stderr(tmp_path, name, text):
    path = tmp_path / name if text is None else write(tmp_path, name, text)
    done = run_tool(str(path))
    assert done.returncode == 1 and done.stdout == ""
    assert done.stderr.startswith("count_note: cannot count ") and "Traceback" not in done.stderr


def test_help_prints_usage_and_a_missing_path_is_exit_2(tmp_path):
    assert "usage" in run_tool("--help").stdout.lower()
    assert run_tool().returncode == 2


REFUSED = [
    ("empty.md", ""),
    ("unrendered.md", "# Nota\n\n{{valor-table:summary_figures}}\n"),
    ("empty-run.json", '{"tables": {}}'),
    ("note.txt", NOTE),
    ("note", NOTE),
    ("list.json", "[]"),
    ("null.json", "null"),
    ("number.json", "1"),
    ("string.json", '"x"'),
    ("list-tables.json", '{"tables": []}'),
    ("not-text.json", '{"tables": {"a": 1}}'),
    ("twice.md", "\n\n".join([block("accounts_is", ACCOUNTS), block("accounts_is", ACCOUNTS)])),
]


@pytest.mark.parametrize("name, text", REFUSED)
def test_a_file_that_was_not_counted_is_never_zeros_with_exit_0(tmp_path, name, text):
    done = run_tool(str(write(tmp_path, name, text)))
    assert done.returncode == 1 and done.stdout == ""
    lines = done.stderr.splitlines()
    assert len(lines) == 1 and lines[0].startswith("count_note: cannot count ")
    assert "Traceback" not in done.stderr


@pytest.mark.parametrize("name, text, message", [
    ("note.txt", NOTE, "neither a note (.md) nor a run file (.json)"),
    ("empty.md", "", "no engine table block found (is the note rendered?)"),
    ("empty-run.json", '{"tables": {}}', "no engine table block found (is the note rendered?)"),
    ("list.json", "[]", "not a run file: it has no `tables` object of texts"),
    ("not-text.json", '{"tables": {"a": 1}}', "not a run file: it has no `tables` object of texts"),
    ("twice.md", "\n\n".join([block("accounts_is", ACCOUNTS), block("accounts_is", ACCOUNTS)]),
     "a table appears twice: accounts_is"),
])
def test_the_refusal_says_why(tmp_path, name, text, message):
    with pytest.raises(ValueError) as caught:
        count_note.count(write(tmp_path, name, text))
    assert str(caught.value) == message


def test_a_note_whose_only_block_is_the_interrogation_counts_zero_tables(tmp_path):
    got = count_note.count(write(tmp_path, "note.md", block("interrogation", INTERROGATION)))
    assert got["tables"] == 0 and got["rows"] == 0


def test_a_cell_with_a_two_digit_footnote_number_is_empty():
    got = count_note.count_block("| a | b |\n|---|---|\n| x | — [12] |", IDS)
    assert got["empty_cells"] == 1 and got["empty_rows"] == 1


def test_an_upper_case_suffix_is_read_like_the_lower_case_one(tmp_path):
    run = {"tables": {name: block(name, body) for name, body in TABLES.items()}}
    done = run_tool(str(write(tmp_path, "RUN.JSON", json.dumps(run))))
    assert done.returncode == 0 and json.loads(done.stdout)["tables"] == 2


def test_a_one_column_table_has_rows_and_no_empty_rows():
    got = count_note.count_block("| a |\n|---|\n| x |\n| — |", IDS)
    assert got["rows"] == 2 and got["empty_rows"] == 0 and got["empty_cells"] == 0


def test_a_crlf_note_counts_like_its_lf_twin(tmp_path):
    crlf = write(tmp_path, "crlf.md", NOTE.replace("\n", "\r\n"))
    assert count_note.count(crlf) == count_note.count(write(tmp_path, "lf.md", NOTE))


def test_a_json_nested_too_deep_is_one_line_not_a_traceback(tmp_path):
    # not a parameter: the text would travel in the test id that pytest puts in the child's environment
    done = run_tool(str(write(tmp_path, "deep.json", "[" * 100000 + "]" * 100000)))
    assert done.returncode == 1 and done.stdout == ""
    assert len(done.stderr.splitlines()) == 1 and done.stderr.startswith("count_note: cannot count ")
