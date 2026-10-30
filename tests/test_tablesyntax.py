"""``valor.tablesyntax``: the one definition of an engine table block, and every module reads it."""

import random
import re

import pytest

from valor import notecheck, notes, pdfreport, printview, report, tablesyntax
from valor.tablesyntax import (
    BLOCK_CLOSE,
    BLOCK_OPEN,
    TABLE_CLOSE,
    TABLE_OPEN,
    close_tag,
    open_tag,
    table_blocks,
)

# The patterns each module carried before the syntax had one home (F7): the oracle of the tests.
TABLE_BLOCK = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->\n.*?\n<!-- /valor-table:\1 -->", re.S)
OLD_OPEN = r"<!-- valor-table:([a-z0-9_]+) -->"
OLD_CLOSE = r"<!-- /valor-table:([a-z0-9_]+) -->"


def by_regex(text):
    return [(m.start(), m.end(), m[1]) for m in TABLE_BLOCK.finditer(text)]


def test_the_tags_are_the_ones_every_module_had():
    assert TABLE_OPEN.pattern == OLD_OPEN and TABLE_CLOSE.pattern == OLD_CLOSE
    assert BLOCK_OPEN.pattern == OLD_OPEN + "\n" and BLOCK_CLOSE.pattern == "\n" + OLD_CLOSE
    assert open_tag("accounts_bs_2") == "<!-- valor-table:accounts_bs_2 -->"
    assert close_tag("accounts_bs_2") == "<!-- /valor-table:accounts_bs_2 -->"
    assert notes.TABLE_PLACEHOLDER.pattern == r"\{\{valor-table:([a-z0-9_]+)\}\}"


def test_every_module_reads_the_syntax_from_one_place():
    assert notes.TABLE_OPEN is notecheck.TABLE_OPEN is pdfreport.TABLE_OPEN is TABLE_OPEN
    assert notecheck.TABLE_CLOSE is pdfreport.TABLE_CLOSE is TABLE_CLOSE
    assert pdfreport.table_blocks is printview.table_blocks is table_blocks
    assert report.open_tag is open_tag and report.close_tag is close_tag
    assert not hasattr(notes, "TABLE_BLOCK")  # the dead copy is gone


def test_the_table_the_engine_writes_is_one_block_of_its_name():
    block = report.table("accounts_bs_2", "Balance", ["", "2023"], [["Caja", "1,0"]], report.Notes())
    assert list(table_blocks(block)) == [(0, len(block), "accounts_bs_2")]
    assert block.startswith(open_tag("accounts_bs_2") + "\n")
    assert block.endswith("\n" + close_tag("accounts_bs_2"))


def test_table_blocks_finds_what_the_regular_expression_found():
    rng = random.Random(20261030)
    pieces = ["<!-- valor-table:a -->", "<!-- /valor-table:a -->", "<!-- valor-table:b -->",
              "<!-- /valor-table:b -->", "<!-- valor-table:a_1 -->", "<!-- /valor-table:a_1 -->",
              "\n", "\n", "\n", "x", " ", "| 1 |", "<!--", "-->", "<!-- valor-table:A -->"]
    for _ in range(20000):
        text = "".join(rng.choice(pieces) for _ in range(rng.randrange(0, 20)))
        assert list(table_blocks(text)) == by_regex(text), text


@pytest.mark.parametrize("text", [
    "<!-- valor-table:a -->\n| 1 |\n<!-- /valor-table:a -->",
    "<!-- valor-table:a --><!-- /valor-table:a -->",  # no line between: not a block
    "<!-- valor-table:a -->\n<!-- /valor-table:a -->",  # the opening's line end is the closing's line start
    "<!-- valor-table:a -->\n\n<!-- /valor-table:a -->",
    "<!-- valor-table:a -->\nx\n<!-- /valor-table:b -->\n<!-- /valor-table:a -->",
    "<!-- valor-table:a -->\nx <!-- /valor-table:a -->",  # a closing tag in mid line closes nothing
])
def test_the_edges_of_a_block(text):
    assert list(table_blocks(text)) == by_regex(text)


def test_the_module_is_a_leaf():
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(tablesyntax))
    imported = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
    imported += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
    assert not [m for m in imported if m.startswith("valor")]
