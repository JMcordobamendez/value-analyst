"""No text that reaches a table or the key figures names a command of the engine, an option or an override:
it says in words what is missing or who decided (spec of 2026-12-26, A3). What the analyst must do is in the
skill, or in the answers of the commands, which are not printed."""

from __future__ import annotations

import argparse
import ast
import re
import tomllib
from pathlib import Path

import pytest
from test_reasons import REAL_CODES

from valor import marks, reasons
from valor.cli import build_parser

SRC = Path(reasons.__file__).parent
COMMANDS = sorted(name for action in build_parser()._actions
                  if isinstance(action, argparse._SubParsersAction) for name in action.choices)
# `…`, «valor quote», «--from», «override». «valor» is also the Spanish word: only before a command's name
NAMES_THE_ENGINE = re.compile(
    rf"`|\bvalor (?:{'|'.join(COMMANDS)})(?![\w-])|(?<![\w-])--[a-z]|\boverrides?\b", re.IGNORECASE)
# The modules whose sentences reach the tables of a report
PRINTING = ["analysis.py", "basis.py", "keyfigures.py", "marks.py", "reasons.py", "references.py",
            "report.py", *sorted(f"metrics/{path.name}" for path in (SRC / "metrics").glob("*.py"))]
# Not printed in a report: the answer of the fetch when a kind is to be decided, the usage error of
# ``analyse``, the English legend of `valor accounts`, the legend of version 1 (which the PDFs already printed
# are checked against), the codes the families open with, and the sentence of a code with no family, which
# another test proves never shows (test_no_raw_codes)
NOT_PRINTED = {reasons.KIND_CANDIDATE, *marks.LEGEND.values(), *marks.LEGEND_ES.values(),
               *(family.prefix for family in reasons.FAMILIES), reasons.UNTRANSLATED,
               "--fcf-window needs --lynch, and --lynch needs --fcf-window: a window chosen by judgement is "
               "justified by the Lynch category"}


def test_the_pattern_tells_a_command_from_the_spanish_word():
    assert COMMANDS and "gaps" in COMMANDS and "printed-measure" in COMMANDS
    for said in ["`valor gaps`", "con valor override", "el override que", "usa --from y", "Overrides de"]:
        assert NAMES_THE_ENGINE.search(said), said
    for said in ["el valor neto", "valor en libros", "un valor -- y otro"]:
        assert not NAMES_THE_ENGINE.search(said), said


@pytest.mark.parametrize("family", reasons.FAMILIES, ids=lambda family: family.prefix)
def test_no_sentence_of_the_registry_names_the_engine(family):
    for text in (family.family, family.cell):
        assert not NAMES_THE_ENGINE.search(text), text


@pytest.mark.parametrize("code", [code for code, _ in REAL_CODES])
def test_no_sentence_of_a_real_code_names_the_engine(code):
    for text in (reasons.explain(code), reasons.cell_sentence(code)):
        assert not NAMES_THE_ENGINE.search(text or ""), text


def fixed_texts(module: str) -> list[tuple[int, str]]:
    """The literals of a module that are words (they have a space), without its docstrings."""
    tree = ast.parse((SRC / module).read_text(encoding="utf-8"))
    docstrings = {id(node.body[0].value) for node in ast.walk(tree)
                  if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef))
                  and node.body and isinstance(node.body[0], ast.Expr)}
    return [(node.lineno, node.value) for node in ast.walk(tree)
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in docstrings
            and " " in node.value]


@pytest.mark.parametrize("module", PRINTING)
def test_no_fixed_text_of_the_report_names_the_engine(module):
    found = [f"{module}:{line}: {text}" for line, text in fixed_texts(module)
             if text not in NOT_PRINTED and NAMES_THE_ENGINE.search(text)]
    assert not found, "\n".join(found)


def test_the_legend_of_a_new_report_names_no_command():
    for text in marks.LEGEND_ES_V2.values():
        assert not NAMES_THE_ENGINE.search(text), text


def strings_of(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings_of(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings_of(item)


def test_no_text_of_the_printed_measures_names_the_engine():
    found = tomllib.loads((SRC / "data" / "printed_measures.toml").read_text(encoding="utf-8"))
    said = list(strings_of(found))
    assert said and not [text for text in said if NAMES_THE_ENGINE.search(text)]
