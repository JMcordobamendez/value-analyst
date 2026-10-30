"""The syntax of an engine table block in a note, defined once.

``report`` writes a table of the run between ``<!-- valor-table:<name> -->`` and
``<!-- /valor-table:<name> -->``, each on a line of its own; ``render-note`` pastes it, ``check-note``
compares it byte for byte, and the printer and the printed view find it with ``table_blocks``. All of
them read the tags from here. A leaf module (it imports nothing of valor), because ``report`` cannot
import ``notes`` (``notes`` imports ``references``, which imports ``report``).
"""

from __future__ import annotations

import bisect
import re
from collections.abc import Iterator

NAME = r"[a-z0-9_]+"  # the name of a table of the run (``accounts_bs_2``)
TABLE_OPEN = re.compile(rf"<!-- valor-table:({NAME}) -->")
TABLE_CLOSE = re.compile(rf"<!-- /valor-table:({NAME}) -->")
BLOCK_OPEN = re.compile(TABLE_OPEN.pattern + "\n")  # a block's opening tag ends its line
BLOCK_CLOSE = re.compile("\n" + TABLE_CLOSE.pattern)  # and its closing tag starts one


def open_tag(name: str) -> str:
    return f"<!-- valor-table:{name} -->"


def close_tag(name: str) -> str:
    return f"<!-- /valor-table:{name} -->"


def table_blocks(text: str) -> Iterator[tuple[int, int, str]]:
    """``(start, end, name)`` of each engine table block, in order: an opening tag at the end of its
    line, the lines of the table, and the first closing tag of the same name at the start of a line
    after it (what ``<!-- valor-table:(NAME) -->\\n.*?\\n<!-- /valor-table:\\1 -->`` finds, with
    ``re.S``), without the regular expression's quadratic time on a hostile note: each opening
    looks up its first closing of the same name with one search."""
    closings: dict[str, tuple[list[int], list[int]]] = {}  # name -> (starts, ends), in order
    for close in BLOCK_CLOSE.finditer(text):
        starts, ends = closings.setdefault(close[1], ([], []))
        starts.append(close.start())
        ends.append(close.end())
    pos = 0
    while opening := BLOCK_OPEN.search(text, pos):
        starts, ends = closings.get(opening[1], ([], []))
        at = bisect.bisect_left(starts, opening.end())  # its first closing after it: one search
        if at == len(starts):  # nothing closes it: not a block
            pos = opening.start() + 1
            continue
        yield opening.start(), ends[at], opening[1]
        pos = ends[at]
