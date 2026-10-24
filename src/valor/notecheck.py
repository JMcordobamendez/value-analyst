"""``valor check-note``: every number of a note is one the engine gave, one that is sourced, or one that
needs no source (spec, "Note check").

The note is read once. What the engine rendered is claimed first and blanked out of the text (the
tables, the anchored figures), then what is sourced (a figure marked as external; the quotations with
their citations are Task 13's), and then the note is read as the printer shows it: without its
comments, with the Markdown escapes, entities and link brackets undone, so that nothing the printer
joins can be read apart here. Every numeric token of that reading is classified: inside what was
claimed, allowed by pattern, a bare year, covered by an external marker, or a failure with the token
and its line; a token that runs across what was claimed and what was not (``2000`` typed against an
anchored ``120,0``) is nobody's. Nothing here reaches the store or the network: the note and the run
file are all it reads.

The result also says which numbers the PDF will print of the note (``printed_numbers``, counted by
their digits): the note read the same way, without the comments (the anchor and table tags among
them). ``check-pdf`` reads the printed page back and fails on any number that is not in that count, so
a way of writing a note that ``check-note`` and the printer read differently cannot put a figure in the
report.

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

import bisect
import hashlib
import html
import re
from collections import Counter
from collections.abc import Callable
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
from valor.tokens import Token, allowed_spans, numeric_tokens, parse_number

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
# The body of an external marker is one URL with a dotted host, and nothing else: no room for figures.
EXTERNAL_URL = re.compile(r"https?://[\w-]+(?:\.[\w-]+)+(?::[0-9]+)?(?:[/?#][^\s\]]*)?")
# What the printer undoes before it prints: a backslash escape, a named entity, a link's brackets.
ESCAPE = re.compile(r"\\[!-/:-@\[-`{-~]")
NAMED_ENTITY = re.compile(r"&[A-Za-z][A-Za-z0-9]{1,31};")
INLINE_LINK = re.compile(r"\[([^\[\]\n]*)\]\((?:[^()\s]|\([^()\s]*\))*(?:\s+\"[^\"\n]*\")?\)")
REF_LINK = re.compile(r"\[([^\[\]\n]+)\](?:\[([^\[\]\n]*)\])?")
LINK_LABEL = re.compile(r"(?m)^ {0,3}\[([^\]\n]+)\]:")


def comment_spans(text: str) -> tuple[list[tuple[int, int]], int | None]:
    """The comments of ``text`` paired as the printer pairs them (each ``<!--`` with the first ``-->``
    after it), and where the first ``<!--`` that is never closed starts (``None`` if every one is). One
    pass: a note full of unclosed comments costs what its length costs."""
    spans, at = [], 0
    while (start := text.find("<!--", at)) != -1:
        end = text.find("-->", start + 4)
        if end == -1:
            return spans, start
        spans.append((start, end + 3))
        at = end + 3
    return spans, None


def printed_numbers(text: str, unprinted: list[tuple[int, int]] | None = None) -> dict[str, int]:
    """The numbers the PDF prints of ``text``, each counted: the numeric tokens of the note without the
    spans the printer drops (``unprinted``; by default every comment, paired the way the printer pairs
    them, from each ``<!--`` to the first ``-->``), read the way ``check_note`` reads it (escapes,
    entities and link destinations undone). Counted by the digits alone, because a sign can come out of
    the page glued to a word or apart from it."""
    shown = _Shown(text, comment_spans(text)[0] if unprinted is None else unprinted)
    shown.undo_markdown()
    shown.edit([(m.start(), m.end(), html.unescape(m[0])) for m in ENTITY.finditer(shown.text())])
    counts = Counter(t.text.lstrip("-−+") for t in numeric_tokens(shown.text()))
    return dict(sorted(counts.items()))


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
    printed: dict[str, int] = field(default_factory=dict)  # the numbers the PDF prints of the note

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_dict(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "note_sha256": self.note_sha256,
                "run_sha256": self.run_sha256, "engine": self.engine, "run_as_of": self.as_of,
                "findings": [f.as_dict() for f in self.findings], "counts": self.counts,
                "external_unregistered": self.unregistered_urls,
                "printed_numbers": self.printed,
                "tables": {"matched": self.tables_matched, "missing": self.tables_missing}}


class _Text:
    """The note as it is blanked: a claimed span becomes spaces, so offsets and lines never move, and
    each claimed character remembers which claim took it (``owner``). The comments are found once, as
    the printer pairs them; a ``<!--`` that is never closed is not a comment (the printer shows it), so
    it is blanked at once and hides nothing from the claims that follow."""

    def __init__(self, text: str):
        self.original, self.chars = text, list(text)
        self.owner: list[int | None] = [None] * len(text)
        self.claims = 0
        self.comments, self.unclosed = comment_spans(text)
        self._starts = [start for start, _ in self.comments]
        at = self.unclosed
        while at is not None and at != -1:
            self.blank(at, at + 4)
            at = text.find("<!--", at + 4)

    def live(self) -> str:
        return "".join(self.chars)

    def blank(self, start: int, end: int) -> None:
        self.claims += 1
        for i in range(start, end):
            self.owner[i] = self.claims
            if self.chars[i] != "\n":
                self.chars[i] = " "

    def in_comment(self, position: int) -> bool:
        i = bisect.bisect_right(self._starts, position) - 1
        return i >= 0 and position < self.comments[i][1]


class _Shown:
    """The note as the printer shows it: without what it drops (``unprinted``: the comments), and for
    each character its place in the note (``origin``) and the claim that took it (``owner``; ``None``:
    nobody's yet)."""

    def __init__(self, original: str, unprinted: list[tuple[int, int]], owner: list[int | None] | None = None,
                 claims: int = 0):
        hidden = bytearray(len(original))
        for start, end in unprinted:
            hidden[start:end] = b"\x01" * (end - start)
        self.origin = [i for i, gone in enumerate(hidden) if not gone]
        self.chars = [original[i] for i in self.origin]
        self.owner = [owner[i] if owner is not None else None for i in self.origin]
        self.claims = claims

    def text(self) -> str:
        return "".join(self.chars)

    def claim(self, start: int, end: int) -> None:
        self.claims += 1
        self.owner[start:end] = [self.claims] * (end - start)

    def edit(self, edits: list[tuple[int, int, str]]) -> None:
        """Replace each ``(start, end)`` by its text, which takes the place and the owner of ``start``."""
        chars: list[str] = []
        origin: list[int] = []
        owner: list[int | None] = []
        at = 0
        for start, end, new in sorted(edits):
            if start < at:
                continue
            chars += self.chars[at:start] + list(new)
            origin += self.origin[at:start] + [self.origin[start]] * len(new)
            owner += self.owner[at:start] + [self.owner[start]] * len(new)
            at = end
        self.chars, self.origin, self.owner = (chars + self.chars[at:], origin + self.origin[at:],
                                               owner + self.owner[at:])

    def undo_markdown(self) -> None:
        """What the printer undoes before it prints, so that what it joins is read joined: a backslash
        escape (``2000\\,2000``), a named entity (``2000&comma;2000``), the brackets and the destination
        of a link (``2000[2000](url)``, and ``[2000]`` when the note defines ``[2000]: url``)."""
        self.edit([(m.start(), m.start() + 1, "") for m in ESCAPE.finditer(self.text())])
        self.edit([(m.start(), m.end(), html.unescape(m[0])) for m in NAMED_ENTITY.finditer(self.text())
                   if html.unescape(m[0]) != m[0]])
        self.edit([edit for m in INLINE_LINK.finditer(self.text())
                   for edit in ((m.start(), m.start() + 1, ""), (m.end(1), m.end(), ""))])
        text = self.text()
        labels = {" ".join(m[1].split()).casefold() for m in LINK_LABEL.finditer(text)}
        edits = []
        for m in REF_LINK.finditer(text):
            label = " ".join((m[2] or m[1]).split()).casefold()
            definition = m[2] is None and text.startswith((":", "("), m.end())
            if label in labels and not definition:
                edits += [(m.start(), m.start() + 1, ""), (m.end(1), m.end(), "")]
        self.edit(edits)


def _tolerance(places: int) -> Decimal:
    return Decimal(1).scaleb(-places) / 2


def _expected(entry: dict[str, Any], cell: dict[str, Any]) -> Decimal:
    value = Decimal(cell["value"]) / Decimal(entry["scale"])
    return abs(value) if entry["kind"].startswith("net_") else value


def _shown(entry: dict[str, Any], cell: dict[str, Any], text: str) -> tuple[str | None, Token | None, str]:
    """``(problem, number, bound)`` of an anchored text: what is wrong with its shape (``None`` if
    nothing), the number it shows and, for the ``<0,1`` of a figure too small for its digits, the bound
    as it reads (``"<"``, or ``"-<"`` below zero; ``""`` for any other figure)."""
    tokens = numeric_tokens(text)
    if len(tokens) != 1:
        return f"expected one number, found {len(tokens)}", None, ""
    token = tokens[0]
    prefix = text[:token.start].strip()
    tiny = ""
    if prefix.endswith("<"):
        prefix, tiny = prefix.removesuffix("<").rstrip(), "<"
        if prefix.endswith(("-", "−")):
            prefix, tiny = prefix[:-1].rstrip(), "-<"
    try:
        parse_number(token.text.lstrip("-−+"))
    except ValueError:
        return f"{token.text!r} is not written the way the engine writes a number", token, tiny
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


def _matches(entry: dict[str, Any], cell: dict[str, Any], token: Token, tiny: str) -> bool:
    if cell["value"] is None:
        return False
    expected = _expected(entry, cell)
    if tiny:  # "<0,1": the bound the engine wrote, with its sign, for a value that is not zero
        _, theirs, their_bound = _shown(entry, cell, cell["text"] or "")
        return (theirs is not None and (tiny, token.text) == (their_bound, theirs.text)
                and expected != 0 and abs(expected) < token.value)
    if token.value == 0 and expected != 0:  # never a false zero: the engine writes "<0,1" for it
        return False
    return abs(token.value - expected) <= _tolerance(token.places)


def _elsewhere(references: dict[str, Any], ref_id: str, year: str | None, token: Token) -> tuple[str, str]:
    """When the figure is wrong, whether it is the right one for another year or another line: the
    two mistakes the spec asks to see rejected. ``(code, how it reads in the message)``."""
    entry = references[ref_id]
    for other, cell in entry["values"].items():
        if other != (year or CURRENT) and _matches(entry, cell, token, ""):
            return "anchor_wrong_year", f"; it is the value of {ref_id} in {other}"
    key = year or CURRENT
    same = [i for i, e in references.items() if i != ref_id and e["unit"] == entry["unit"]
            and key in e["values"] and _matches(e, e["values"][key], token, "")]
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
    result = CheckResult(note_hash(text), engine=run.get("engine", ""), as_of=run.get("as_of", ""))
    live = _Text(text)
    counts = {"anchors": 0, "tables": 0, "citations": 0, "citations_verified": 0, "external_markers": 0,
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0}
    _placeholders(live, result)
    _tables(live, run, result, counts)
    _anchors(live, run, result, counts)
    _citations(live, run, result, counts)
    clauses = _externals(live, run, result, counts)
    if live.unclosed is not None:
        result.findings.append(Finding(6, "comment_unterminated", line_of(text, live.unclosed), "<!--",
                                       "a comment that is never closed: the PDF prints it and what follows"))
    for start, end in live.comments:  # the printer ends it at the first -->: what it swallowed is printed
        if "<!--" in text[start + 4:end]:
            result.findings.append(Finding(
                6, "comment_nested", line_of(text, start), text[start:end][:40],
                "a comment holds the opening of another (a reference, a table, an anchor): the PDF "
                "ends it at the first -->, and what follows is printed"))
    # invisible: a comment cannot carry a figure, nor part two runs of digits
    shown = _Shown(live.original, live.comments, live.owner, live.claims)
    _hidden_markup(shown, result, text)
    shown.undo_markdown()
    for url in URL.finditer(shown.text()):
        shown.claim(url.start(), url.end())
    body = shown.text()
    allowed = allowed_spans(body)
    for token in numeric_tokens(body):
        owners = set(shown.owner[token.start:token.end])
        if None not in owners and len(owners) == 1:
            continue  # all of it inside one claim: a table, an anchor, a marker, a URL
        start, end = shown.origin[token.start], shown.origin[token.end - 1] + 1
        if len(owners) > 1:
            message = ("digits that the PDF prints joined to a figure of the engine or of a source, "
                       "with nothing between them: part them, or write the whole figure as a reference")
        elif any(a <= token.start and token.end <= b for a, b, _ in allowed):
            counts["numbers_allowed_by_pattern"] += 1
            continue
        elif token.is_year:
            counts["years"] += 1
            continue
        elif any(a <= start and end <= b for a, b in clauses):
            counts["numbers_in_external"] += 1
            continue
        else:
            message = ("a number with no source: write it as {{valor:<id>:<FY>}}, cite it with "
                       "[cita: <documento>, <lugar>] after its quotation, or mark it "
                       "[externa, no verificada: <URL>]")
        counts["uncited"] += 1
        result.findings.append(Finding(6, "uncited_number", line_of(text, start), token.text, message))
    result.counts = counts
    result.printed = printed_numbers(text, live.comments)
    result.findings.sort(key=lambda f: (f.line, f.rule))
    return result


def _hidden_markup(shown: _Shown, result: CheckResult, note: str) -> None:
    """Rule 6: what the PDF could show without ``check-note`` having read it. A picture may hold a
    number as an image, and a numeric entity writes digits the tokenizer does not see."""
    for pattern, code, message in (
            (IMAGE, "image_not_allowed", "a picture is not part of a report: write the figure as a "
             "reference or a table of the engine"),
            (ENTITY, "entity_not_allowed", "write the character itself, not its numeric code")):
        for m in pattern.finditer(shown.text()):
            if shown.owner[m.start()] is None:
                result.findings.append(Finding(6, code, line_of(note, shown.origin[m.start()]), m[0][:80],
                                               message))
                shown.claim(m.start(), m.end())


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
        elif name not in result.tables_matched:  # pasted twice, it is still one table of the run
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


INLINE_CODE = re.compile(r"(`+)(?!`).+?(?<!`)\1(?!`)")  # `code`: the printer shows what is inside


def _within(spans: list[tuple[int, int]]) -> Callable[[int], bool]:
    """Whether a position is in one of ``spans`` (sorted, not overlapping)."""
    starts = [start for start, _ in spans]

    def inside(position: int) -> bool:
        i = bisect.bisect_right(starts, position) - 1
        return i >= 0 and position < spans[i][1]
    return inside


def _citations(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 3: each quotation with its ``[cita: ...]`` is in the cited page or section of the stored text.
    A quotation that is verified, and long enough, is blanked with its marker: the numbers inside it need
    no other source. One that is not keeps its numbers, which are then uncited like any other; only its
    marker is blanked, so that the failure is reported once. A comment hides what is in it, unless the
    ``<!--`` is written inside a code span (the printer shows that as it is)."""
    sources = sources_of(run)
    text = live.live()
    in_code = _within([(m.start(), m.end()) for m in INLINE_CODE.finditer(live.original)])
    hides = _within([(a, b) for a, b in live.comments if not in_code(a)])
    cache: dict = {}  # what each source needs reading and normalising: once for the whole note
    judged: set[int] = set()  # the quotations that have a citation, whatever came of it

    def visible(position: int) -> bool:
        return not hides(position)

    def report(code: str, position: int, token: str, message: str) -> None:
        result.findings.append(Finding(3, code, line_of(live.original, position), token[:80], message))

    for m in QUOTED.finditer(text):
        if not visible(m.start()):
            continue
        counts["citations"] += 1
        judged.add(m.start("quote"))
        document, locator = split_cita(CITA.fullmatch(m["cita"])[1])
        source = sources.get(document)
        if source is None:
            report("citation_unknown_document", m.start(), m["cita"],
                   f"{document or '(nothing)'!r} is neither a document nor a snapshot of this run")
        elif problem := verify(m["quote"][1:-1], source, locator, cache):
            report(problem[0], m.start(), m["cita"], problem[1])
        else:
            counts["citations_verified"] += 1
            live.blank(m.start(), m.end())
            continue
        live.blank(m.start("cita"), m.end("cita"))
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
        if visible(m.start()) and m.start() not in judged and len(re.findall(r"\w+", m[0])) >= QUOTE_WORDS:
            report("quote_without_citation", m.start(), m[0],
                   "a quotation of five words or more needs its [cita: <documento>, <lugar>]")


def _addresses(snapshot: dict[str, Any]) -> list[Any]:
    """Every address that gave the bytes of a snapshot (``urls``; ``url`` is the first of them)."""
    urls = snapshot.get("urls")
    return urls if isinstance(urls, list) else []


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
               counts: dict[str, int]) -> list[tuple[int, int]]:
    """The spans of the sentences an external marker covers (rule 4). The URL of a marker that no
    snapshot of the run holds is listed in the result, not failed: the tier and the source are for the
    skill to judge, and this is what it needs to see."""
    text, clauses = live.live(), []
    stored = {url for s in run.get("snapshots", []) for url in (s.get("url"), *_addresses(s))}
    for m in EXTERNAL.finditer(text):
        if live.in_comment(m.start()):  # invisible: it covers nothing and is not counted
            continue
        counts["external_markers"] += 1
        url = m[1].strip()  # the whole body: one URL and nothing else, parentheses included
        if "://" not in url:
            result.findings.append(Finding(4, "external_without_url", line_of(text, m.start()),
                                           m[0][:80], "an external figure needs the URL it came from"))
        elif not EXTERNAL_URL.fullmatch(url):
            result.findings.append(Finding(4, "external_malformed", line_of(text, m.start()), m[0][:80],
                                           "the body of an external marker is its URL and nothing else"))
        else:
            if url not in stored and url not in result.unregistered_urls:
                result.unregistered_urls.append(url)
            line_start = text.rfind("\n", 0, m.start()) + 1
            ends = [e.end() for e in SENTENCE_END.finditer(text, line_start, m.start())]
            clauses.append(((ends[-1] if ends else line_start), m.start()))
        live.blank(m.start(), m.end())
    for m in STRAY_EXTERNAL.finditer(live.live()):  # opened and never closed on its line, or misspelt
        if live.in_comment(m.start()):
            continue
        result.findings.append(Finding(4, "external_malformed", line_of(text, m.start()), m[0][:80],
                                       "an external marker is [externa, no verificada: <URL>] on one line"))
        live.blank(m.start(), m.end())
    return clauses
