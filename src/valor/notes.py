"""The syntax of a note and ``render-note``: references in, anchors and tables out.

A note is Markdown written in Spanish. The engine's figures never appear in it as typed numbers:

* ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a figure of today) becomes
  ``<!--valor:<id>@<FY>-->383.285,0 M USD ✓<!--/valor-->``: the text is the engine's, the comment
  is the invisible anchor ``check-note`` reads back (which line, which year);
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``; the syntax is
  ``tablesyntax``'s); a table the engine cut into parts (``accounts_bs_1``, ``accounts_bs_2``) is
  named by its base (``accounts_bs``) and becomes all its parts, in order.

Rendering again is harmless: an anchor already there is refreshed from the run, a table already
pasted is left as it is (``check-note`` compares it byte for byte), but for the table of sources,
which changes as sources are stored (``_sources_again``).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import pairwise
from typing import Any

from valor.references import RefError, resolve
from valor.report import table_base
from valor.tablesyntax import NAME as TABLE_NAME
from valor.tablesyntax import TABLE_OPEN, table_blocks

ID = r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*"
REFERENCE = re.compile(r"(?<!\{)\{\{valor:(" + ID + r")(?::(\d{4}))?\}\}(?!\})")
TABLE_PLACEHOLDER = re.compile(r"\{\{valor-table:(" + TABLE_NAME + r")\}\}")
# The text of an anchor holds no comment: it ends at the first <!--, which is its closing tag or not an
# anchor at all; and a long line of unclosed anchors costs what its length costs.
ANCHOR = re.compile(r"<!--valor:(" + ID + r")(?:@(\d{4}))?-->((?:(?!<!--).)*?)<!--/valor-->")
ANCHOR_OPEN = "<!--valor:{id}{at}-->"
ANCHOR_CLOSE = "<!--/valor-->"
# anything that looks like a placeholder or an anchor, however badly typed: braces, case, no close
STRAY = re.compile(r"\{\{+\s*valor[^}\n]*\}*|\{\s*valor[^}\n]*\}*|\{\{|\}\}"
                   r"|<!--/?valor[^\n]*?(?:-->|$)", re.I | re.M)


@dataclass(frozen=True)
class RenderIssue:
    line: int
    text: str
    code: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"line": self.line, "text": self.text, "code": self.code, "message": self.message}


class RenderError(Exception):
    """Nothing was rendered: ``issues`` says why, all of them, so one pass fixes the note."""

    def __init__(self, issues: list[RenderIssue]):
        super().__init__(f"{len(issues)} reference(s) cannot be rendered: "
                         + "; ".join(f"line {i.line}: {i.text} ({i.code})" for i in issues))
        self.issues = issues


@dataclass(frozen=True)
class Rendered:
    text: str
    references: int  # placeholders turned into anchors
    refreshed: int  # anchors that were already there, written again from the run
    tables: list[str]  # the tables inserted, by name


def anchor(ref_id: str, year: str | None, text: str) -> str:
    at = f"@{year}" if year else ""
    return ANCHOR_OPEN.format(id=ref_id, at=at) + text + ANCHOR_CLOSE


def line_of(text: str, position: int) -> int:
    return text.count("\n", 0, position) + 1


def render_note(text: str, run: dict[str, Any]) -> Rendered:
    """The note with every reference an anchor, every anchor fresh and every table placeholder the
    table of the run. The passes that keep the number of lines come first, so every issue is
    reported on the line it has in the note as it was written."""
    issues: list[RenderIssue] = []
    references, tables = run["references"], run["tables"]
    done = {"references": 0, "refreshed": 0}
    inserted: list[str] = []

    def figure(kind: str):
        def handle(match: re.Match[str], line: int) -> str:
            try:
                ref_id, cell = resolve(references, match[1], match[2])
            except RefError as exc:
                issues.append(RenderIssue(line, match[0], exc.code, str(exc)))
                return match[0]
            done[kind] += 1
            return anchor(ref_id, match[2], cell["text"])
        return handle

    def table(match: re.Match[str], line: int) -> str:
        parts = [match[1]] if match[1] in tables else [
            name for name in run["order"] if name in tables and table_base(name) == match[1]]
        if not parts:
            issues.append(RenderIssue(line, match[0], "unknown_table",
                                      f"{match[1]!r} is not a table of this run: "
                                      f"{', '.join(run['order'])}"))
            return match[0]
        text, start, end = match.string, match.start(), match.end()
        if not ((start == 0 or text[start - 1] == "\n") and (end == len(text) or text[end] == "\n")):
            issues.append(RenderIssue(line, match[0], "table_not_alone",
                                      "a table marker goes alone on its line, with nothing before or "
                                      "after it on that line (no trailing spaces)"))
        inserted.extend(parts)
        return "\n\n".join(tables[name] for name in parts)  # a table the engine cut: all its parts

    out = _pass(ANCHOR, text, figure("refreshed"))  # before the new ones: those are fresh already
    out = _pass(REFERENCE, out, figure("references"))
    bare = ANCHOR.sub("", out)  # the anchors that are whole are not strays; the lines stay
    for stray in STRAY.finditer(bare):
        if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):
            issues.append(RenderIssue(line_of(bare, stray.start()), stray[0], "malformed_reference",
                                      _MALFORMED_ANCHOR if stray[0].startswith("<!--") else _MALFORMED))
    _tables_once(out, issues)
    out = _pass(TABLE_PLACEHOLDER, out, table)
    if issues:
        raise RenderError(sorted(issues, key=lambda i: i.line))
    out, again = _sources_again(out, run)
    inserted.extend(again)
    return Rendered(out, done["references"], done["refreshed"], inserted)


def _pass(pattern: re.Pattern[str], text: str, handle) -> str:
    return pattern.sub(lambda m: handle(m, line_of(text, m.start())), text)


_MALFORMED = ("a reference is {{valor:<id>:<FY>}}, {{valor:<id>}} or {{valor-table:<name>}}, "
              "all in lower case and with both braces at each end")
_MALFORMED_ANCHOR = ("an anchor is <!--valor:<id>@<FY>-->text<!--/valor--> on a single line: "
                     "one of its two ends is missing or damaged")


def _sources_again(text: str, run: dict[str, Any]) -> tuple[str, list[str]]:
    """The table of sources already pasted, written again if the run's is another: a source stored after
    the note was rendered changes it. Its parts go together; with text between them the note is left as it
    is, and check-note says where it differs."""
    pasted = [(start, end) for start, end, name in table_blocks(text) if table_base(name) == "sources"]
    names = [n for n in run["order"] if n in run["tables"] and table_base(n) == "sources"]
    if not pasted or not names or any(text[a[1]:b[0]].strip() for a, b in pairwise(pasted)):
        return text, []
    start, end = pasted[0][0], pasted[-1][1]
    block = "\n\n".join(run["tables"][n] for n in names)
    if text[start:end] == block:
        return text, []
    return text[:start] + block + text[end:], names


def _tables_once(text: str, issues: list[RenderIssue]) -> None:
    """A table is in the note once: a marker twice, a marker beside the table already pasted and a
    table pasted twice would all give two blocks with the same anchors, and ``check-pdf`` finds a
    table by its anchor."""
    seen: set[str] = set()
    found = [*TABLE_PLACEHOLDER.finditer(text), *TABLE_OPEN.finditer(text)]
    for match in sorted(found, key=lambda m: m.start()):
        if match[1] in seen:
            issues.append(RenderIssue(line_of(text, match.start()), match[0], "duplicate_table",
                                      f"the table {match[1]} is in the note more than once"))
        seen.add(match[1])
