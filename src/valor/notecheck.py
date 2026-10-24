"""``valor check-note``: every number of a note is one the engine gave, one that is sourced, or one that
needs no source (spec, "Note check").

The note is read once. What the engine rendered is claimed first and blanked out of the text (the
tables, the anchored figures), then what is sourced (a quotation with its citation, a figure marked as
external), and every numeric token still left is classified: allowed by pattern, a bare year, or a
failure with the token and its line. Nothing here reaches the store or the network: the note and the
run file are all it reads.

The rules, numbered as the spec numbers them:

1. a table between its anchors equals the table of the run, byte for byte;
2. an anchored figure (``render-note``) carries the value the engine gave for that line and year,
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited page or section of the stored text of a
   document or snapshot of the run (``citations``);
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from valor.citations import (
    CITA,
    QUOTE,
    QUOTE_WORDS,
    QUOTED,
    STRAY_CITA,
    sources_of,
    split_cita,
    verify,
)
from valor.notes import ANCHOR, line_of
from valor.references import CURRENT
from valor.tokens import Token, allowed_spans, numeric_tokens

CHECK_FORMAT = "valor-check/1"
TABLE_OPEN = re.compile(r"<!-- valor-table:([a-z0-9_]+) -->")
TABLE_CLOSE = re.compile(r"<!-- /valor-table:([a-z0-9_]+) -->")
STRAY_ANCHOR = re.compile(r"<!--/?valor:?[^>]*-->")
PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}?\}?")
EXTERNAL = re.compile(r"\[externa, no verificada:([^\]\n]*)\]")
STRAY_EXTERNAL = re.compile(r"\[externa\b[^\]\n]*(?:\]|$)", re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
URL = re.compile(r"https?://[^\s)\]>]+")
SENTENCE_END = re.compile(r"[.!?](?=\s)")
NET_PREFIX = "Caja neta"
IMAGE = re.compile(r"!\[[^\]\n]*\](?:\(|\[)")  # ![alt](url) and ![alt][ref]
ENTITY = re.compile(r"&#(?:[0-9]+|[xX][0-9a-fA-F]+);")  # a numeric character reference


def note_hash(text: str) -> str:
    """The hash the check and the PDF agree on: of the note as text with LF line ends."""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


@dataclass(frozen=True)
class Finding:
    rule: int
    code: str
    line: int
    token: str
    message: str

    def as_dict(self) -> dict[str, Any]:
        return {"rule": self.rule, "code": self.code, "line": self.line, "token": self.token,
                "message": self.message}


@dataclass
class CheckResult:
    note_sha256: str
    findings: list[Finding] = field(default_factory=list)
    counts: dict[str, int] = field(default_factory=dict)
    tables_matched: list[str] = field(default_factory=list)
    tables_missing: list[str] = field(default_factory=list)
    engine: str = ""
    as_of: str = ""
    run_sha256: str = ""  # of the run file the check was made against (the command fills it)
    unregistered_urls: list[str] = field(default_factory=list)  # external URLs no snapshot holds

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "note_sha256": self.note_sha256,
                "run_sha256": self.run_sha256, "engine": self.engine, "run_as_of": self.as_of,
                "findings": [f.as_dict() for f in self.findings], "counts": self.counts,
                "external_unregistered": self.unregistered_urls,
                "tables": {"matched": self.tables_matched, "missing": self.tables_missing}}


class _Text:
    """The note as it is blanked: a claimed span becomes spaces, so offsets and lines never move."""

    def __init__(self, text: str):
        self.original, self.chars = text, list(text)

    def live(self) -> str:
        return "".join(self.chars)

    def blank(self, start: int, end: int) -> None:
        for i in range(start, end):
            if self.chars[i] != "\n":
                self.chars[i] = " "


def _tolerance(places: int) -> Decimal:
    return Decimal(1).scaleb(-places) / 2


def _expected(entry: dict[str, Any], cell: dict[str, Any]) -> Decimal:
    value = Decimal(cell["value"]) / Decimal(entry["scale"])
    return abs(value) if entry["kind"].startswith("net_") else value


def _shown(entry: dict[str, Any], cell: dict[str, Any], text: str) -> tuple[str | None, Token | None, bool]:
    """``(problem, number, tiny)`` of an anchored text: what is wrong with its shape (``None`` if
    nothing), the number it shows and whether it is the ``<0,1`` of a figure too small for its digits."""
    tokens = numeric_tokens(text)
    if len(tokens) != 1:
        return f"expected one number, found {len(tokens)}", None, False
    token = tokens[0]
    prefix = text[:token.start].strip()
    tiny = prefix.endswith("<")
    if tiny:
        prefix = prefix.removesuffix("<").removesuffix("-").strip()
    net = entry["kind"].startswith("net_") and Decimal(cell["value"]) < 0
    if prefix != (NET_PREFIX if net else ""):
        return f"unexpected text {prefix!r} before the number", token, tiny
    rest = text[token.end:].lstrip()
    unit = entry["unit"]
    if unit and not rest.startswith(unit):
        return f"expected the unit {unit!r} after the number", token, tiny
    after = rest[len(unit):].strip()
    if after != (cell["mark"] or ""):
        return f"expected the mark {cell['mark'] or '(none)'!r}, found {after or '(none)'!r}", token, tiny
    return None, token, tiny


def _matches(entry: dict[str, Any], cell: dict[str, Any], token: Token, tiny: bool) -> bool:
    if cell["value"] is None:
        return False
    expected = _expected(entry, cell)
    if tiny:  # "<0,1": the engine's value is not zero and is below the digit shown
        return expected != 0 and abs(expected) < Decimal(1).scaleb(-token.places)
    return abs(token.value - expected) <= _tolerance(token.places)


def _elsewhere(references: dict[str, Any], ref_id: str, year: str | None, token: Token) -> tuple[str, str]:
    """When the figure is wrong, whether it is the right one for another year or another line: the
    two mistakes the spec asks to see rejected. ``(code, how it reads in the message)``."""
    entry = references[ref_id]
    for other, cell in entry["values"].items():
        if other != (year or CURRENT) and _matches(entry, cell, token, False):
            return "anchor_wrong_year", f"; it is the value of {ref_id} in {other}"
    key = year or CURRENT
    same = [i for i, e in references.items() if i != ref_id and e["unit"] == entry["unit"]
            and key in e["values"] and _matches(e, e["values"][key], token, False)]
    if same:
        return "anchor_wrong_line", f"; it is the value of {', '.join(same[:3])}"
    return "anchor_value", ""


def check_anchor(references: dict[str, Any], ref_id: str, year: str | None, shown: str, line: int,
                 token_text: str) -> Finding | None:
    entry = references.get(ref_id)
    if entry is None:
        return Finding(2, "anchor_unknown", line, token_text, f"{ref_id!r} is not a figure of this run")
    key = year if entry["series"] else CURRENT
    if entry["series"] != (year is not None) or key not in entry["values"]:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} in this run")
    cell = entry["values"][key]
    if cell["value"] is None:
        return Finding(2, "anchor_unknown", line, token_text,
                       f"{ref_id} has no value for {year or 'today'} ({cell['reason']})")
    if shown == cell["text"]:
        return None
    problem, token, tiny = _shown(entry, cell, shown)
    if problem is None and token is not None and _matches(entry, cell, token, tiny):
        return None
    where = f"{ref_id}{'@' + year if year else ''}"
    if problem is not None:
        return Finding(2, "anchor_shape", line, token_text,
                       f"{where}: {problem}; the engine's text is {cell['text']!r}")
    assert token is not None
    code, hint = _elsewhere(references, ref_id, year, token)
    return Finding(2, code, line, token_text,
                   f"{where}: the note shows {shown!r}, the engine's value is {cell['text']!r}{hint}")


def check_note(text: str, run: dict[str, Any]) -> CheckResult:
    result = CheckResult(note_hash(text), engine=run["engine"], as_of=run["as_of"])
    live = _Text(text)
    counts = {"anchors": 0, "tables": 0, "citations": 0, "citations_verified": 0, "external_markers": 0,
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0}
    _placeholders(live, result)
    _tables(live, run, result, counts)
    _anchors(live, run, result, counts)
    _citations(live, run, result, counts)
    clauses = _externals(live, run, result, counts)
    for comment in COMMENT.finditer(live.live()):  # invisible: it cannot carry a figure
        live.blank(comment.start(), comment.end())
    _hidden_markup(live, result)
    for url in URL.finditer(live.live()):
        live.blank(url.start(), url.end())
    body = live.live()
    allowed = allowed_spans(body)
    for token in numeric_tokens(body):
        if any(a <= token.start and token.end <= b for a, b, _ in allowed):
            counts["numbers_allowed_by_pattern"] += 1
        elif token.is_year:
            counts["years"] += 1
        elif any(a <= token.start and token.end <= b for a, b in clauses):
            counts["numbers_in_external"] += 1
        else:
            counts["uncited"] += 1
            line = line_of(text, token.start)
            result.findings.append(Finding(
                6, "uncited_number", line, token.text,
                "a number with no source: write it as {{valor:<id>:<FY>}}, cite it with "
                "[cita: <documento>, <lugar>] after its quotation, or mark it "
                "[externa, no verificada: <URL>]"))
    result.counts = counts
    result.findings.sort(key=lambda f: (f.line, f.rule))
    return result


def _hidden_markup(live: _Text, result: CheckResult) -> None:
    """Rule 6: what the PDF could show without ``check-note`` having read it. A picture may hold a
    number as an image, and a numeric entity writes digits the tokenizer does not see."""
    for pattern, code, message in (
            (IMAGE, "image_not_allowed", "a picture is not part of a report: write the figure as a "
             "reference or a table of the engine"),
            (ENTITY, "entity_not_allowed", "write the character itself, not its numeric code")):
        for m in pattern.finditer(live.live()):
            result.findings.append(Finding(6, code, line_of(live.original, m.start()), m[0][:80], message))
            live.blank(m.start(), m.end())


def _placeholders(live: _Text, result: CheckResult) -> None:
    for m in PLACEHOLDER.finditer(live.live()):
        result.findings.append(Finding(2, "unrendered_reference", line_of(live.original, m.start()),
                                       m[0], "a reference that render-note has not rendered"))
        live.blank(m.start(), m.end())


def _tables(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.original
    opens, closes = list(TABLE_OPEN.finditer(text)), list(TABLE_CLOSE.finditer(text))
    used: set[int] = set()
    for opener in opens:
        name = opener[1]
        line = line_of(text, opener.start())
        closer = next((c for c in closes if c.start() > opener.end() and c[1] == name
                       and c.start() not in used), None)
        nxt = next((o for o in opens if o.start() > opener.start()), None)
        if closer is None or (nxt is not None and nxt.start() < closer.start()):
            result.findings.append(Finding(1, "table_unterminated", line, opener[0],
                                           f"the table {name} is never closed"))
            continue
        used.add(closer.start())
        block = text[opener.start():closer.end()]
        live.blank(opener.start(), closer.end())
        counts["tables"] += 1
        expected = run["tables"].get(name)
        if expected is None:
            result.findings.append(Finding(1, "table_unknown", line, name,
                                           f"{name!r} is not a table of this run"))
        elif block != expected:
            result.findings.append(_table_difference(name, block, expected, line))
        else:
            result.tables_matched.append(name)
    for closer in closes:
        if closer.start() not in used:
            result.findings.append(Finding(1, "table_unterminated", line_of(text, closer.start()),
                                           closer[0], f"the table {closer[1]} is closed, never opened"))
    result.tables_missing = [n for n in run["order"] if n not in result.tables_matched]
    named = {o[1] for o in opens}
    for name in run.get("required", []):  # the note may be short, but not without these tables
        if name not in named:
            result.findings.append(Finding(1, "table_required", 1, name,
                                           f"the note must carry the table {name} of the run"))


def _table_difference(name: str, block: str, expected: str, line: int) -> Finding:
    """The first line where the pasted table departs from the engine's."""
    mine, theirs = block.split("\n"), expected.split("\n")
    for i, (a, b) in enumerate(zip(mine, theirs, strict=False)):
        if a != b:
            return Finding(1, "table_changed", line + i, a[:120],
                           f"table {name}, line {i + 1} of the table: the engine's is {b[:120]!r}")
    longer = "more" if len(mine) > len(theirs) else "fewer"
    return Finding(1, "table_changed", line, name, f"table {name} has {longer} lines than the engine's")


def _anchors(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.live()
    for m in ANCHOR.finditer(text):
        counts["anchors"] += 1
        found = check_anchor(run["references"], m[1], m[2], m[3], line_of(live.original, m.start()), m[3])
        if found:
            result.findings.append(found)
        live.blank(m.start(), m.end())
    for m in STRAY_ANCHOR.finditer(live.live()):
        result.findings.append(Finding(2, "anchor_malformed", line_of(live.original, m.start()), m[0],
                                       "an anchor that is not <!--valor:id@year-->text<!--/valor--> "
                                       "on one line"))
        live.blank(m.start(), m.end())


def _citations(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 3: each quotation with its ``[cita: ...]`` is in the cited page or section of the stored text.
    A claimed quotation is blanked, with its marker, so the numbers inside it need no other source."""
    sources = sources_of(run)
    text = live.live()
    hidden = [(c.start(), c.end()) for c in COMMENT.finditer(text)]

    def visible(position: int) -> bool:
        return not any(a <= position < b for a, b in hidden)

    def report(code: str, position: int, token: str, message: str) -> None:
        result.findings.append(Finding(3, code, line_of(live.original, position), token[:80], message))

    for m in QUOTED.finditer(text):
        if not visible(m.start()):
            continue
        counts["citations"] += 1
        document, locator = split_cita(CITA.fullmatch(m["cita"])[1])
        source = sources.get(document)
        if source is None:
            report("citation_unknown_document", m.start(), m["cita"],
                   f"{document or '(nothing)'!r} is neither a document nor a snapshot of this run")
        elif problem := verify(m["quote"][1:-1], source, locator):
            report(problem[0], m.start(), m["cita"], problem[1])
        else:
            counts["citations_verified"] += 1
        live.blank(m.start(), m.end())
    text = live.live()
    for m in CITA.finditer(text):
        if visible(m.start()):
            report("citation_without_quote", m.start(), m[0],
                   "a [cita: ...] must come right after the quotation it supports, in «...»")
            live.blank(m.start(), m.end())
    text = live.live()
    for m in STRAY_CITA.finditer(text):
        if visible(m.start()):
            report("citation_malformed", m.start(), m[0],
                   "a citation is [cita: <documento>, <lugar>] on one line")
            live.blank(m.start(), m.end())
    text = live.live()
    for m in QUOTE.finditer(text):
        if visible(m.start()) and len(re.findall(r"\w+", m[0])) >= QUOTE_WORDS:
            report("quote_without_citation", m.start(), m[0],
                   "a quotation of five words or more needs its [cita: <documento>, <lugar>]")


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
               counts: dict[str, int]) -> list[tuple[int, int]]:
    """The spans of the sentences an external marker covers (rule 4). The URL of a marker that no
    snapshot of the run holds is listed in the result, not failed: the tier and the source are for the
    skill to judge, and this is what it needs to see."""
    text, clauses = live.live(), []
    stored = {s.get("url") for s in run.get("snapshots", [])}
    for m in EXTERNAL.finditer(text):
        counts["external_markers"] += 1
        url = URL.search(m[1])
        if not url:
            result.findings.append(Finding(4, "external_without_url", line_of(text, m.start()),
                                           m[0][:80], "an external figure needs the URL it came from"))
        elif url[0] not in stored and url[0] not in result.unregistered_urls:
            result.unregistered_urls.append(url[0])
        line_start = text.rfind("\n", 0, m.start()) + 1
        ends = [e.end() for e in SENTENCE_END.finditer(text, line_start, m.start())]
        clauses.append(((ends[-1] if ends else line_start), m.start()))
        live.blank(m.start(), m.end())
    for m in STRAY_EXTERNAL.finditer(live.live()):  # opened and never closed on its line, or misspelt
        result.findings.append(Finding(4, "external_malformed", line_of(text, m.start()), m[0][:80],
                                       "an external marker is [externa, no verificada: <URL>] on one line"))
        live.blank(m.start(), m.end())
    return clauses
