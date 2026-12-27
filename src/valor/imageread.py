"""What a blind reader returned of a picture, and how two returns are compared (spec, printed images §3 and
§5). Rows and columns are found by their names, never by position; anything that differs in a cell that
counts records nothing. Two readings that agree on a wrong thing are the danger, so only what cannot change
a meaning is folded: the kind of blank or of dash, and in names case and the punctuation that is no minus
and stands between no digits. Pure: no store, no PDF."""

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
BLANK = {"", "-", "--", "na", "n/a", "n.a.", "n.a", "nm", "n.m.", "n.m", "n.d.", "n.d", "n.s.", "n.s", "x",
         "*", "-%"}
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
# in a name: a minus right before a number (not the hyphen of «Dec-25»), or set apart from one that is no
# year; brackets round a number; a mark between two digits
MINUS = re.compile(r"(?<![^\W_])-\s*(?!(?<=- )(?:19|20)\d\d\b)(?<!\d-)(?=\d)|(?<![^\W_])-(?=\d)")
BRACKETED = re.compile(r"\(\s*-?\s*\d[\d.,]*\s*%?\s*\)")
BETWEEN_DIGITS = re.compile(r"(?<=\d)\s*[^\w\s%‰]\s*(?=\d)")
# a blank, a point, a comma or an apostrophe with three digits after it: how thousands are grouped
MARKED_GROUP = re.compile(r"\d[.,']\d{3}(?!\d)")
BLANK_GROUP = "\u00a0"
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


def _meaningful(said: str) -> set[int]:
    """Where the punctuation of a name says something: its place in ``said``."""
    kept = {found.start() for found in MINUS.finditer(said)}
    for found in BETWEEN_DIGITS.finditer(said):
        kept |= {n for n in range(*found.span()) if not said[n].isspace()}
    for found in BRACKETED.finditer(said):
        kept |= {found.start(), found.end() - 1}
    return kept


def fold_name(name: str) -> tuple[str, str | None]:
    """A row label or a column heading as two readers are compared on it (case, blanks and punctuation
    apart; a symbol such as <, €, + or %, a minus, brackets round a number and a mark between digits say
    something and stay), and its note mark, apart."""
    said = fold(name).strip()
    mark = NAME_MARK.search(said)
    if mark and mark.start():
        said, found = said[:mark.start()], next(g for g in mark.groups() if g).translate(_SUPER)
    else:
        found = None
    said = said.casefold()
    kept = _meaningful(said)
    words = "".join(c if c.isalnum() or n in kept
                    else f" {c} " if c in "%‰" or unicodedata.category(c)[0] == "S" else " "
                    for n, c in enumerate(said))
    words = " ".join(words.split())
    words = re.sub(r"(?<![^\W_])- (?=\d)", "-", words)  # «- 25» is «-25»
    return re.sub(r"(?<=\d) ?([^\w\s%‰]) ?(?=\d)", r"\1", words), found


def split_cell(text: str) -> tuple[str, str | None]:
    """A cell without its note mark, and the mark: ``43.1% [1]`` is 43.1% with note 1, never a digit."""
    said = fold(text).strip()
    mark = CELL_MARK.search(said)
    if mark is None:
        return said, None
    return said[:mark.start()].strip(), next(g for g in mark.groups() if g).translate(_SUPER)


def figure(text: str) -> Figure:
    said, _ = split_cell(text)
    if said.replace(" ", "").casefold() in BLANK:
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


def _named(printed: str, typed: str) -> bool:
    (name, mark), (want, want_mark) = fold_name(printed), fold_name(typed)
    return name == want and want_mark in (None, mark)


def index_of(names: Sequence[str], name: str) -> int | None:
    """Which of ``names`` is ``name``, note mark included (``_named``): None if none, and
    ``image_cell_ambiguous`` if two. The one way a typed name is found."""
    return _only([n for n, x in enumerate(names) if _named(x, name)], name)


def place(reading: Reading, row: str, column: str) -> tuple[int, int] | None:
    """Where the cell of these names is, or None. A note mark that is typed must be the one printed."""
    r = index_of([x.label for x in reading.rows], row)
    c = index_of(reading.columns, column)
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


def _blank_is_thousands(reading: Reading, row: str, column: str) -> bool:
    """A cell such as «986 387» is one number only if the table groups with blanks elsewhere and with no
    other mark: else it may be two columns read as one."""
    at = place(reading, row, column)
    if at is None or BLANK_GROUP not in (figure(reading.rows[at[0]].cells[at[1]]).run or ""):
        return True
    runs = {(r, c): figure(cell).run or "" for r, x in enumerate(reading.rows)
            for c, cell in enumerate(x.cells)}
    return (any(BLANK_GROUP in run for where, run in runs.items() if where != at)
            and not any(MARKED_GROUP.search(run) for run in runs.values()))


def _differ(what: str) -> ImageError:
    return ImageError("image_readings_differ", f"the two readings do not give the same {what}: nothing is "
                      "recorded")


def compare(a: Reading, b: Reading, cells: Sequence[tuple[str, str]]) -> None:
    """``image_readings_differ`` unless both readings have every cell, the same, under the same title and
    unit and with a decimal mark that serves both: no third vote."""
    for row, column in cells:
        one, two = _seen(a, row, column), _seen(b, row, column)
        if one is None and two is None:
            raise ImageError("image_cell_not_found", f"the readings have no cell {row!r} | {column!r}")
        if one != two or _doubted(a, row, column) or _doubted(b, row, column):
            raise _differ(f"cell {row!r} | {column!r}")
        if not (_blank_is_thousands(a, row, column) and _blank_is_thousands(b, row, column)):
            raise ImageError("image_cell_ambiguous", f"the cell {row!r} | {column!r} has a blank that may "
                             "part thousands or two columns")
    for what, one, two in (("title", a.title, b.title), ("unit", a.unit_text, b.unit_text)):
        if fold_name(one) != fold_name(two) or UNREADABLE in one + two:
            raise _differ(what)
    marks, others = table_marks(a), table_marks(b)
    if marks != others and not set(marks) & set(others):
        raise _differ("decimal mark")
