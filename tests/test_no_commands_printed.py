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

from valor import marks, reasons, report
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
NOT_PRINTED = {reasons.KIND_CANDIDATE, reasons.KIND_CANDIDATE_HOLDING, *marks.LEGEND.values(),
               *marks.LEGEND_ES.values(),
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


# ---- no word of the code -------------------------------------------------------------------------

# a name with underscores (not the field of a format string), or a word all in capitals
CODE_WORD = re.compile(r"(?<![\w{.:-])[a-z]+(?:_[a-z0-9]+)+(?![\w}])|\b[A-Z][A-Z0-9_]{2,}\b")
# the words all in capitals that are Spanish accounting or names of the trade, one by one
ACRONYMS = {
    "AT1": "additional tier 1, the perpetual instruments of a bank",
    "CET1": "the core capital of a bank",
    "EBITDA": "the profit before interest, tax and depreciation, as the trade writes it",
    "LCR": "the liquidity coverage ratio",
    "NSFR": "the net stable funding ratio",
    "ROTE": "return on tangible equity",
    "ASC": "the US revenue standard, ASC 606",
    "BPA": "earnings per share, in Spanish",
    "CAGR": "compound annual growth, as the trade writes it",
    "EBIT": "operating result, as the trade writes it",
    "EPRA": "the European property association and its measures",
    "ESEF": "the European electronic format of the annual report",
    "EUR": "the currency",
    "FCF": "free cash flow, as the trade writes it",
    "FFO": "funds from operations, as the trade writes it",
    "GAAP": "US GAAP, the accounting standard",
    "IFRS": "the accounting standard, beside its Spanish name",
    "NIIF": "IFRS, in Spanish",
    "PDF": "the file format",
    "PER": "price to earnings, in Spanish",
    "ROCE": "return on capital employed",
    "ROE": "return on equity",
    "ROIC": "return on invested capital",
    "SBC": "share-based compensation, as the trade writes it",
    "SEC": "the US supervisor",
    "UKSEF": "the British electronic format of the annual report",
    "XBRL": "the tagging language of the electronic filings",
}
# literals with such a word that no page prints, one by one
NEVER_SHOWN = {
    "falling_years needs at least one year": "a programming error, raised",
    "row_extra has lines for ": "a programming error, raised",
    r"^non_contiguous_years:[^(]*\(([\d, ]*)\)$": "the pattern that reads a code",
}


def code_words(text):
    return [word for word in CODE_WORD.findall(text) if word not in ACRONYMS]


def test_the_pattern_tells_a_name_of_the_code():
    for said in ["los huecos note_only", "(CROSSINGS)", "según NOTE_LINES", "net_initial_yield sin copiar"]:
        assert code_words(said), said
    for said in ["El valor neto, P½ y J.", "de {first_year} a {last}", "carve-out de 2024"]:
        assert not code_words(said), said


@pytest.mark.parametrize("family", reasons.FAMILIES, ids=lambda family: family.prefix)
def test_no_sentence_of_the_registry_says_a_word_of_the_code(family):
    for text in (family.family, family.cell):
        assert not code_words(text), text


@pytest.mark.parametrize("code", [code for code, _ in REAL_CODES])
def test_no_sentence_of_a_real_code_says_a_word_of_the_code(code):
    for text in (reasons.explain(code), reasons.cell_sentence(code)):
        assert not code_words(text or ""), text


@pytest.mark.parametrize("module", PRINTING)
def test_no_fixed_text_of_the_report_says_a_word_of_the_code(module):
    found = [f"{module}:{line}: {code_words(text)} in {text}" for line, text in fixed_texts(module)
             if text not in NOT_PRINTED and text not in NEVER_SHOWN and code_words(text)]
    assert not found, "\n".join(found)


def test_no_label_or_legend_says_a_word_of_the_code():
    found = tomllib.loads((SRC / "data" / "printed_measures.toml").read_text(encoding="utf-8"))
    said = [m["label_es"] for m in found["measure"]] + list(marks.LEGEND_ES_V2.values())
    said += [text for m in found["measure"] for text in m.get("place_labels", {}).values()]
    said += [text for q in found["qualifier"] for text in q.get("choices", {}).values()]
    assert not [text for text in said if code_words(text)]


def pdf_years():
    """What the analysis of a company with years from a PDF holds, with every row and note of the Ficha."""
    line = {"line_item": "lease_interest", "fiscal_year": 2016}
    whys = ("mislabelled: a period that ends on 2016-03-31 is fiscal year 2015, not 2016", "short_period")
    return {"years": {key: [2016] for key, _ in report.PDF_STATE_TEXT},
            "esef_overlap": {"year": 2018, "direct": False},
            "not_looked": [{**line, "why": why} for why in report.NOT_LOOKED_TEXT],
            "short_periods": [{"fiscal_year": 2015, "months": 9}],
            "left_out": [{"fiscal_year": 2014, "why": why, "line_item": "revenue"} for why in whys],
            "filled": {"note_only": [line], "comparative": [line]},
            "derived": True, "check2_is_check3": [2018], "interim": True}


def test_the_ficha_of_years_from_a_pdf_names_nothing_of_the_engine():
    rows, notes = report._pdf_ficha(pdf_years(), [2016])
    said = [cell for row in rows for cell in row] + notes
    assert len(rows) == 8 and len(notes) == 7
    assert not [(code_words(text), text) for text in said
                if code_words(text) or NAMES_THE_ENGINE.search(text)]
    assert not [text for text in said if re.search(r"comprobaci(?:ón|ones) \d", text)]
