"""What a blind reader returned of a picture, and how two returns are compared (spec, printed images §3 and
§5). Rows and columns are found by their names, never by position; anything that differs in a cell that
counts records nothing. Two readings that agree on a wrong thing are the danger, so only what cannot change
a meaning is folded: the kind of blank or of dash, and in names case and punctuation. Pure: no store, no
PDF."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections.abc import Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.imagetable import ImageError
from valor.pagequote import RUN, _run_values, fold

UNREADABLE = "?"
# the ways a table prints no figure
BLANK = {"", "-", "--", "na", "n/a", "n.a.", "n.a", "nm", "n.m.", "n.m"}
# a note mark after a name or a figure: [1], [(1)], (1), a superscript digit, an asterisk or a dagger
_SUPER = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
NAME_MARK = re.compile(r"\s*(?:\[\(?(\d{1,2})\)?\]|\((\d{1,2})\)|([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2})|(\*{1,3}|[†‡]))$")
# in a cell a mark follows a figure: ``(1)`` alone is minus one
CELL_MARK = re.compile(r"(?<=[\d%)])\s*(?:\[\(?(\d{1,2})\)?\]|([⁰¹²³⁴⁵⁶⁷⁸⁹]{1,2})|(\*{1,3}|[†‡]))$"
                       r"|(?<=[\d%)])\s+\((\d{1,2})\)$")
CURRENCY = "€$£"
# the blanks of a cell that are layout: after an opening sign, before a closing one. Any other, above all
# between two digits, is something the reader saw
LAYOUT_BLANK = re.compile(r"(?<=[(€$£+\-]) | (?=[)%€$£])")
DIGIT_GROUPS = re.compile(r"(?<=\d) (?=\d{3}(?!\d))")  # inside one cell a space only groups thousands


@dataclass(frozen=True)
class Row:
    label: str
    cells: tuple[str, ...]


@dataclass(frozen=True)
class Reading:
    title: str
    unit_text: str
    columns: tuple[str, ...]
    rows: tuple[Row, ...]
    notes: tuple[str, ...]


@dataclass(frozen=True)
class Figure:
    """A cell as printed: ``run`` is None when it holds no number; ``blank`` a dash or the like."""

    text: str
    run: str | None
    negative: bool
    percent: bool
    blank: bool

    def under(self, decimal: str) -> Decimal | None:
        """The number, signed, if ``decimal`` is the table's decimal mark; None if it cannot be read so."""
        if self.run is None:
            return None
        head, mark, tail = self.run.rpartition(decimal) if decimal in self.run else (self.run, "", "")
        if decimal in head or not tail.isdigit() and mark:
            return None
        separators = set(re.findall(r"\D", head))
        if separators:
            groups = re.split(r"\D", head)
            if len(separators) > 1 or len(groups[0]) > 3 or groups[0].startswith("0") \
                    or any(len(g) != 3 for g in groups[1:]):
                return None
        value = Decimal("".join(re.findall(r"\d", head)) + ("." + tail if mark else ""))
        return -value if self.negative else value

    def meanings(self) -> set[Decimal]:
        """Every number the cell can be, without its sign (``pagequote``)."""
        return set() if self.run is None else _run_values(self.run)


def _text(value: object, what: str) -> str:
    if not isinstance(value, str) or len(value) > 500:
        raise ImageError("image_reading_invalid", f"{what} is a short string")
    return " ".join(unicodedata.normalize("NFC", value).split())


def _list(value: object, what: str, limit: int) -> list:
    if not isinstance(value, list) or len(value) > limit:
        raise ImageError("image_reading_invalid", f"{what} is a list of at most {limit}")
    return value


def parse_reading(data: object) -> Reading:
    keys = {"title", "unit_text", "columns", "rows", "notes"}
    if not isinstance(data, dict) or set(data) != keys:
        raise ImageError("image_reading_invalid", f"a return has exactly {', '.join(sorted(keys))}")
    columns = tuple(_text(c, "a column heading") for c in _list(data["columns"], "columns", 30))
    rows = []
    for row in _list(data["rows"], "rows", 200):
        if not isinstance(row, dict) or set(row) != {"label", "cells"}:
            raise ImageError("image_reading_invalid", "a row has a label and cells")
        cells = tuple(_text(c, "a cell") for c in _list(row["cells"], "cells", 30))
        if len(cells) != len(columns):
            raise ImageError("image_reading_invalid",
                             f"row {row['label']!r} has {len(cells)} cells for {len(columns)} columns")
        rows.append(Row(_text(row["label"], "a row label"), cells))
    return Reading(_text(data["title"], "title"), _text(data["unit_text"], "unit_text"), columns, tuple(rows),
                   tuple(_text(n, "a note") for n in _list(data["notes"], "notes", 40)))


def reading_sha256(data: Any) -> str:
    return hashlib.sha256(json.dumps(data, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def fold_name(name: str) -> tuple[str, str | None]:
    """A row label or a column heading as two readers are compared on it (case, blanks and punctuation
    apart; a symbol such as <, €, + or % says something and stays), and its note mark, apart."""
    said = fold(name).strip()
    mark = NAME_MARK.search(said)
    if mark and mark.start():
        said, found = said[:mark.start()], next(g for g in mark.groups() if g).translate(_SUPER)
    else:
        found = None
    words = "".join(c if c.isalnum() else f" {c} " if c in "%‰" or unicodedata.category(c)[0] == "S" else " "
                    for c in said.casefold())
    return " ".join(words.split()), found


def split_cell(text: str) -> tuple[str, str | None]:
    """A cell without its note mark, and the mark: ``43.1% [1]`` is 43.1% with note 1, never a digit."""
    said = fold(text).strip()
    mark = CELL_MARK.search(said)
    if mark is None:
        return said, None
    return said[:mark.start()].strip(), next(g for g in mark.groups() if g).translate(_SUPER)


def figure(text: str) -> Figure:
    said, _ = split_cell(text)
    if said.casefold() in BLANK:
        return Figure(said, None, False, False, True)
    body = said.strip(CURRENCY).strip()
    negative = percent = False
    if body.endswith("%"):
        percent, body = True, body[:-1].strip()
    if body.startswith("(") and body.endswith(")"):
        negative, body = True, body[1:-1].strip()
    elif body.startswith("-"):
        negative, body = True, body[1:].strip()
    if body.endswith("%"):
        percent, body = True, body[:-1].strip()
    body = DIGIT_GROUPS.sub("\u00a0", body.strip(CURRENCY).strip())
    return Figure(said, body if RUN.fullmatch(body) else None, negative, percent, False)


def table_marks(reading: Reading) -> list[str]:
    """The decimal marks every number cell of the table can be read with: ``3.75%`` leaves only the
    point. Two cells that each demand the other mark leave none."""
    found = [f for row in reading.rows for c in row.cells if (f := figure(c)).run is not None]
    marks = [".", ","]
    for one, other in ((".", ","), (",", ".")):
        if any(f.under(one) is not None and f.under(other) is None for f in found) and other in marks:
            marks.remove(other)
    return marks


def _only(found: Sequence[int], name: str) -> int | None:
    if len(found) > 1:
        raise ImageError("image_cell_ambiguous", f"two rows or columns are named {name!r}")
    return found[0] if found else None


def place(reading: Reading, row: str, column: str) -> tuple[int, int] | None:
    """Where the cell of these names is, or None."""
    r = _only([n for n, x in enumerate(reading.rows) if fold_name(x.label)[0] == fold_name(row)[0]], row)
    c = _only([n for n, x in enumerate(reading.columns) if fold_name(x)[0] == fold_name(column)[0]], column)
    return None if r is None or c is None else (r, c)


def cell_at(reading: Reading, row: str, column: str) -> str:
    at = place(reading, row, column)
    if at is None:
        raise ImageError("image_cell_not_found", f"the readings have no cell {row!r} | {column!r}")
    return reading.rows[at[0]].cells[at[1]]


def _seen(reading: Reading, row: str, column: str) -> tuple | None:
    """What two readers must agree on about a cell: its names, their note marks and what it prints."""
    at = place(reading, row, column)
    if at is None:
        return None
    said, mark = split_cell(reading.rows[at[0]].cells[at[1]])
    return (fold_name(reading.rows[at[0]].label), fold_name(reading.columns[at[1]]),
            LAYOUT_BLANK.sub("", said).casefold(), mark)


def _doubted(reading: Reading, row: str, column: str) -> bool:
    """Whether the reader could not read the cell or one of its names."""
    at = place(reading, row, column)
    if at is None:
        return False
    found = reading.rows[at[0]]
    return any(UNREADABLE in text for text in (found.label, reading.columns[at[1]], found.cells[at[1]]))


def compare(a: Reading, b: Reading, cells: Sequence[tuple[str, str]]) -> None:
    """``image_readings_differ`` unless both readings have every cell, the same: no third vote."""
    for row, column in cells:
        one, two = _seen(a, row, column), _seen(b, row, column)
        if one is None and two is None:
            raise ImageError("image_cell_not_found", f"the readings have no cell {row!r} | {column!r}")
        if one != two or _doubted(a, row, column) or _doubted(b, row, column):
            raise ImageError("image_readings_differ",
                             f"the two readings do not give the same cell {row!r} | {column!r}: "
                             "nothing is recorded")
