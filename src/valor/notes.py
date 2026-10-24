"""The syntax of a note and ``render-note``: references in, anchors and tables out.

A note is Markdown written in Spanish. The engine's figures never appear in it as typed numbers:

* ``{{valor:<id>:<FY>}}`` (``{{valor:<id>}}`` for a figure of today) becomes
  ``<!--valor:<id>@<FY>-->383.285,0 M USD ✓<!--/valor-->``: the text is the engine's, the comment
  is the invisible anchor ``check-note`` reads back (which line, which year);
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``).

Rendering again is harmless: an anchor already there is refreshed from the run, a table already
pasted is left as it is (``check-note`` compares it byte for byte).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from valor.references import RefError, resolve

ID = r"[a-z][a-z0-9_]*(?:\.[a-z0-9_]+)*"
REFERENCE = re.compile(r"\{\{valor:(" + ID + r")(?::(\d{4}))?\}\}")
TABLE_PLACEHOLDER = re.compile(r"\{\{valor-table:([a-z0-9_]+)\}\}")
ANCHOR = re.compile(r"<!--valor:(" + ID + r")(?:@(\d{4}))?-->(.*?)<!--/valor-->")
ANCHOR_OPEN = "<!--valor:{id}{at}-->"
ANCHOR_CLOSE = "<!--/valor-->"
TABLE_BLOCK = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->\n.*?\n<!-- /valor-table:\1 -->", re.S)
ANY_PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}\}?")  # anything that looks like one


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
        if match[1] not in tables:
            issues.append(RenderIssue(line, match[0], "unknown_table",
                                      f"{match[1]!r} is not a table of this run: "
                                      f"{', '.join(run['order'])}"))
            return match[0]
        inserted.append(match[1])
        return tables[match[1]]

    out = _pass(ANCHOR, text, figure("refreshed"))  # before the new ones: those are fresh already
    out = _pass(REFERENCE, out, figure("references"))
    for stray in ANY_PLACEHOLDER.finditer(out):
        if not (REFERENCE.fullmatch(stray[0]) or TABLE_PLACEHOLDER.fullmatch(stray[0])):
            issues.append(RenderIssue(line_of(out, stray.start()), stray[0], "malformed_reference",
                                      "a reference is {{valor:<id>:<FY>}}, {{valor:<id>}} or "
                                      "{{valor-table:<name>}}, all in lower case"))
    out = _pass(TABLE_PLACEHOLDER, out, table)
    if issues:
        raise RenderError(sorted(issues, key=lambda i: i.line))
    return Rendered(out, done["references"], done["refreshed"], inserted)


def _pass(pattern: re.Pattern[str], text: str, handle) -> str:
    return pattern.sub(lambda m: handle(m, line_of(text, m.start())), text)
