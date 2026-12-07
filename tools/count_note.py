"""Count what makes the tables of a note hard to read, by one fixed rule (Plan 8, acceptance).

The input is a delivered note (``.md``: the engine table blocks it holds) or a run file (``.json``: its
``tables``), so that the tables of the Plan 7 engine, those of this branch and the frozen note are all
counted the same way. The rule, fixed here and recorded in decision 0014:

- a *footnote line* is a line of a table block that starts with ``- `` (the numbered ``- [n] text`` of a
  table and its extra lines); the table of the interrogation is not counted, because the record writes it
  after the run and a run never has it;
- a footnote line is a *raw code* line when it holds a token of the C1 pattern (``valor.reasons.RAW_CODE``)
  that is not the id of a line of the chart of accounts, and a *raw line id* line when every such token is
  one: the two kinds never overlap;
- an *empty cell* is a data cell (not the header, not the first column) that is the dash alone or with its
  footnote numbers; an *empty row* is a row whose data cells are all empty.

usage: python tools/count_note.py PATH
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

from valor.chart import load_chart
from valor.reasons import RAW_CODE
from valor.report import table_base
from valor.tablesyntax import table_blocks

KEYS = ("rows", "empty_rows", "empty_cells", "footnote_lines", "raw_code_lines", "raw_id_lines")
EMPTY = re.compile(r"—(?: \[\d+\])*")  # a cell with no figure: the dash and its footnote numbers
SEPARATOR = re.compile(r":?-+:?")
PIPE = re.compile(r"(?<!\\)\|")  # a pipe written inside a cell is escaped
SKIPPED = frozenset({"interrogation"})  # the record writes it after the run: a run never has it


def blocks_of(path: Path) -> list[tuple[str, str]]:
    """``(name, text)`` of each engine table of a note (``.md``) or of a run file (``.json``)."""
    suffix = path.suffix.lower()
    if suffix not in (".md", ".json"):
        raise ValueError("neither a note (.md) nor a run file (.json)")
    text = path.read_text(encoding="utf-8")
    if suffix == ".json":
        run = json.loads(text)
        tables = run.get("tables") if isinstance(run, dict) else None
        if not isinstance(tables, dict) or not all(isinstance(value, str) for value in tables.values()):
            raise ValueError("not a run file: it has no `tables` object of texts")
        blocks = list(tables.items())
    else:
        blocks = [(name, text[start:end]) for start, end, name in table_blocks(text)]
        names = [name for name, _ in blocks]
        for name in names:
            if names.count(name) > 1:
                raise ValueError(f"a table appears twice: {name}")
    if not blocks:
        raise ValueError("no engine table block found (is the note rendered?)")
    return blocks


def count_block(text: str, line_ids: frozenset[str]) -> dict[str, int]:
    counts = dict.fromkeys(KEYS, 0)
    in_rows = False  # after the separator line of a table: before it is the header
    for line in text.split("\n"):
        if not line.startswith("|"):
            in_rows = False
        if line.startswith("- "):
            counts["footnote_lines"] += 1
            tokens = [m[0].rstrip(":") for m in RAW_CODE.finditer(line)]
            if any(token not in line_ids for token in tokens):
                counts["raw_code_lines"] += 1
            elif tokens:
                counts["raw_id_lines"] += 1
        elif line.startswith("|"):
            cells = [cell.strip() for cell in PIPE.split(line.strip().strip("|"))]
            if not in_rows:
                in_rows = all(SEPARATOR.fullmatch(cell) for cell in cells)
            else:
                data = cells[1:]
                counts["rows"] += 1
                counts["empty_cells"] += sum(1 for cell in data if EMPTY.fullmatch(cell))
                if data and all(EMPTY.fullmatch(cell) for cell in data):
                    counts["empty_rows"] += 1
    return counts


def count(path: Path) -> dict[str, Any]:
    line_ids = frozenset(load_chart().ids())
    by_table = {name: count_block(text, line_ids) for name, text in blocks_of(path)
                if table_base(name) not in SKIPPED}
    total = {key: sum(counts[key] for counts in by_table.values()) for key in KEYS}
    return {**total, "tables": len(by_table), "by_table": by_table}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("path", type=Path, help="a note (.md) or a run file (.json)")
    args = parser.parse_args(argv)
    try:
        result = count(args.path)
    except (OSError, ValueError, RecursionError) as exc:
        print(f"count_note: cannot count {args.path}: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
