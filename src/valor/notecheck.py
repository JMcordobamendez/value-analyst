"""``valor check-note``: every number of a note is one the engine gave, one that is sourced, or one that
needs no source (spec, "Note check").

The note is read once. What the engine rendered is claimed first and blanked out of the text (the
tables, the anchored figures), then what is sourced (the quotations with their citations, a figure
marked as external), and then the note is read as the printer prints it: the view of
``printview``, made with the printer's own Markdown (``pdfreport._md``), so that links, definitions,
entities, autolinks and lists are what the printer makes of them and nothing the printer joins can be
read apart here. Every numeric token of that view is classified: inside what was claimed, allowed by
pattern, a bare year, covered by an external marker, or a failure with the token and its line; a token
that runs across what was claimed and what was not (``2000`` typed against an anchored ``120,0``) is
nobody's, and so is one whose digits the view could not place on the note. Nothing here reaches the
store or the network: the note and the run file are all it reads.

The result also says which numbers the PDF will print of the note (``printed_numbers``, counted by
their digits, and the numbers of the ordered lists as the PDF numbers them): the same view, so the
count is what the printer prints by construction. ``check-pdf`` reads the printed page back and fails
on any number that is not in that count.

The rules, numbered as the spec numbers them:

1. a table between its anchors equals the table of the run, byte for byte;
2. an anchored figure (``render-note``) carries the value the engine gave for that line and year,
   within the rounding of the digits shown, and the unit and the mark of the engine;
3. a quotation with ``[cita: ...]`` occurs in the cited page or section of the stored text of a
   document or snapshot of the run (``citations``); each that is not in Spanish (``language``) is a
   warning, and more than twelve of them an error;
4. ``[externa, no verificada: <URL>]`` covers the numbers of its sentence, and is counted;
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails;
7. a judgement marker ``[juicio: <key>=<value>; fuentes: ...]`` names sources of the run whose tiers
   allow what it states (``judgements``; Plan 4).
8. what the note of a financial company may not say, by the kind of the run: a bank's (``banknote``), an
   insurer's (``insurernote``), and an anchor of a figure ruled out for a bank.
"""

from __future__ import annotations

import bisect
import hashlib
import html.entities
import re
import unicodedata
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from valor import banknote, insurernote, kinds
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
from valor.documents import normalise_for_match
from valor.judgements import PARTS_KEYS, tiers_of
from valor.judgements import check as check_judgements
from valor.language import not_spanish
from valor.notes import ANCHOR
from valor.passages import STRAY, Seen, counted, figure_in, problem_of, read
from valor.printlook import ROW_NUMBERS
from valor.printrefs import labels_of
from valor.printview import View, numeric
from valor.references import CURRENT
from valor.runfile import judgements_of
from valor.tablesyntax import TABLE_CLOSE, TABLE_OPEN
from valor.tokens import (
    MARKS,
    SIGNS,
    YEAR_MAX,
    YEAR_MIN,
    Token,
    allowed_spans,
    numeric_tokens,
    parse_number,
)

CHECK_FORMAT = "valor-check/1"
# rule 8: one module for each kind of financial company
RULE_OF_KIND = {kinds.BANK: banknote, kinds.INSURER: insurernote}
PARTS_HEADING = re.compile(r"(?m)^### +Las partes y lo que paga el precio[ \t]*$")
FOREIGN_QUOTATIONS = 12  # a note may quote no more than these in another language (spec 2026-12-26)
STRAY_ANCHOR = re.compile(r"<!--/?valor:?[^>]*-->")
PLACEHOLDER = re.compile(r"\{\{\s*valor[^}\n]*\}?\}?")
EXTERNAL = "[externa, no verificada:"  # closed by the first ] of its line
STRAY_EXTERNAL = re.compile(r"\[externa\b[^\]\n]*(?:\]|$)", re.M)
# A plain URL is printable ASCII: it ends at the first other character, so nothing the PDF draws blank
# (U+2800, the Hangul fillers) or as nothing can stretch it over the figure after it.
URL = re.compile(r"https?://(?:(?![)\]>])[!-~])+")
AUTOLINK_URL = re.compile(URL.pattern, re.I)  # an autolink's scheme may be in capitals
SENTENCE_END = re.compile(r"[.!?](?=\s)")
NET_PREFIX = "Caja neta"
IMAGE = re.compile(r"!\[[^\]\n]*\](?:\(|\[)")  # ![alt](url) and ![alt][ref]
# A character reference, numeric or named: the printer does not decode it (``entity`` is off), so it
# prints what was typed, ``&#52;`` and ``&blk14;`` with their digits, and that is never what was meant.
# A named one is one of HTML's names (``&P500;`` of «S&P500;» names nothing: it is text, read as text).
NAMED_ENTITIES = sorted(name[:-1] for name in html.entities.html5 if name.endswith(";"))
ENTITY = re.compile(r"&(?:#[0-9]+|#[xX][0-9a-fA-F]+|(?:" + "|".join(NAMED_ENTITIES) + "));")
BIDI = re.compile("[\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")  # they reorder what the PDF shows
# So does a right-to-left character (a Hebrew or Arabic letter, an Arabic digit): next to it the PDF's
# bidi algorithm prints the digits on either side together. A report in Spanish holds none.
RTL = frozenset({"R", "AL", "AN", "LRE", "LRO", "RLE", "RLO", "PDF", "LRI", "RLI", "FSI", "PDI"})
# The body of an external marker is one URL with a dotted host, and nothing else: no room for figures.
EXTERNAL_URL = re.compile(r"https?://[\w-]+(?:\.[\w-]+)+(?::[0-9]+)?(?:[/?#][^\s\]]*)?")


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
    """The numbers the PDF prints of ``text``, each counted: the numeric tokens of the printed view of
    the note (``printview``) without the spans the printer drops (``unprinted``; by default every
    comment, paired the way the printer pairs them, from each ``<!--`` to the first ``-->``), the numbers
    of its ordered lists as the PDF numbers them, and those of the annex of passages (``passages``).
    Counted by the digits alone, because a sign can come out of the page glued to a word or apart from it."""
    view, seen = read(text, comment_spans(text)[0] if unprinted is None else unprinted)
    return counted(view, seen, {})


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
    warnings: list[Finding] = field(default_factory=list)  # to mend, and no reason to fail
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
                "warnings": [w.as_dict() for w in self.warnings],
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
        self._lines = [m.start() for m in re.finditer("\n", text)]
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

    def line_of(self, position: int) -> int:
        """The line of the note ``position`` is on: one search, however many findings a note has."""
        return bisect.bisect_left(self._lines, position) + 1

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
    if bound := cell.get("bound"):  # «al menos»: the number is never read without it
        if prefix != bound and not prefix.startswith(f"{bound} "):
            return f"expected {bound!r} before the number", token, tiny
        prefix = prefix.removeprefix(bound).lstrip()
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
    if cell["value"] is None and cell.get("reason") == "bank_rule":
        return Finding(8, "metric_ruled_out", line, token_text,
                       f"{ref_id} means nothing for a bank: it is ruled out, not missing")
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
    run = {"tables": {}, "order": [], "references": {}, **run}  # a run without a part has none of it
    result = CheckResult(note_hash(text), engine=run.get("engine", ""), as_of=run.get("as_of", ""))
    live = _Text(text)
    counts = {"anchors": 0, "tables": 0, "citations": 0, "citations_verified": 0, "external_markers": 0,
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0,
              "judgements": 0, "passages": 0, "passages_verified": 0}
    external = [start + 1 for start, _, _ in _closed_markers(text)]
    view, seen = read(text, live.comments, external)
    _placeholders(live, result)
    _tables(live, run, result, counts)
    _anchors(live, run, result, counts)
    passages = _passages(live, run, result, counts, view, seen)
    _citations(live, run, result, counts)
    _judgements(live, run, result, counts, passages)
    _parts_heading(live, run, result)
    _of_its_kind(live, run, result, passages)
    markers = _externals(live, run, result, counts)
    if live.unclosed is not None:
        result.findings.append(Finding(6, "comment_unterminated", live.line_of(live.unclosed), "<!--",
                                       "a comment that is never closed: the PDF prints it and what follows"))
    for start, end in live.comments:  # the printer ends it at the first -->: what it swallowed is printed
        if "<!--" in text[start + 4:end]:
            result.findings.append(Finding(
                6, "comment_nested", live.line_of(start), text[start:end][:40],
                "a comment holds the opening of another (a reference, a table, an anchor): the PDF "
                "ends it at the first -->, and what follows is printed"))
    _printer_refusal(text, live, result)
    # invisible: a comment cannot carry a figure, nor part two runs of digits
    _hidden_markup(_Shown(live.original, live.comments, live.owner, live.claims), live, result)
    clauses = []
    for start, end, probe in markers:  # a marker the page does not show covers nothing
        if probe in view.printed:
            clauses.append((start, end))
        else:
            result.findings.append(Finding(4, "external_not_printed", live.line_of(probe), EXTERNAL,
                                           "the PDF does not print this external marker (it is inside a "
                                           "link's address or title): write it in the text"))
    _printing(view, live, result)
    _scan(view, live, run, result, counts, clauses)
    _number_words(live, result, counts, clauses)
    result.counts = counts
    result.printed = counted(view, seen, labels_of(run))
    result.findings.sort(key=lambda f: (f.line, f.rule))
    return result


def _printer_refusal(text: str, live: _Text, result: CheckResult) -> None:
    """Rule 6: what the printer refuses of the note, from the printer's own ``preflight``, with the
    printer's code and a line: a comment that holds a table or is never closed (that one was already
    reported, with its line), the brackets of the PDF marks, a «Resumen» with nothing after it, and a
    summary heading that is not «Resumen» (``## Resumen ejecutivo``). A note with no summary heading
    at all, or an empty one, is left to ``render-pdf``: the check reads notes of any shape, and the
    printer refuses those on its own, with the same code."""
    from valor.pdfreport import PdfError, heading_of, preflight, title_of  # pdfreport imports this module

    try:
        preflight(text)
    except PdfError as exc:
        at: int | None = exc.at
        if exc.code == "unclosed_comment" and live.unclosed is not None or exc.code == "empty_note":
            return
        if exc.code == "note_without_summary":
            at = _summary_variant(text, heading_of, title_of)
            if at is None:
                return
        token = {"reserved_marker": text[at:at + 1], "note_without_summary": "",
                 "note_without_report": ""}.get(exc.code, "<!--")
        result.findings.append(Finding(6, exc.code, live.line_of(at), token, str(exc)))


def _summary_variant(text: str, heading_of, title_of) -> int | None:
    """Where the first heading whose title starts with «Resumen» but is not «Resumen» is, or None."""
    at = 0
    for line in text.split("\n"):
        found = heading_of(line)
        if found and title_of(found[1]).startswith("resumen"):
            return at
        at += len(line) + 1
    return None


def _printing(view: View, live: _Text, result: CheckResult) -> None:
    """Rule 6: what the printer prints that ``check-note`` cannot vouch for: a part of the note the two
    readings of ``printview`` place differently, a bidi control, and an ordered list whose numbers the PDF
    does not print as the note writes them."""
    for line in dict.fromkeys(view.unplaced):
        result.findings.append(Finding(
            6, "markup_unplaced", line, "", "check-note cannot tell which figure of this part of the note "
            "the PDF prints where (a link label or an address with digits?): its numbers have no owner; "
            "write it without that Markdown"))
    for at, c in enumerate(view.text):
        if BIDI.match(c) or not c.isascii() and unicodedata.bidirectional(c) in RTL:
            result.findings.append(Finding(6, "bidi_control", view.line[at], f"U+{ord(c):04X}",
                                           "a bidi control or a right-to-left character changes the order "
                                           "in which the PDF shows what is around it, digits included: "
                                           "take it out"))
    for marker in view.markers:
        if marker.written not in (None, 1, marker.printed):
            result.findings.append(Finding(
                6, "list_numbering", marker.line, str(marker.written),
                f"the PDF numbers every list from 1 and prints {marker.printed} here, not "
                f"{marker.written}: number the list from 1, or write the number in the text"))


# A magnitude written in words is a figure too (final review I-2): Spanish number words followed by a unit
# (per cent, points, a currency, «veces») or a scale with a number before it («mil millones», «un millón»).
# A closed list; a counting word alone («tres auditores», «millones de clientes») stays free.
_CARDINAL = (r"uno|una|dos|tres|cuatro|cinco|seis|siete|ocho|nueve|diez|once|doce|trece|catorce|quince"
             r"|diecis[eé]is|diecisiete|dieciocho|diecinueve|veinte|veinti[a-zé]+|treinta|cuarenta|cincuenta"
             r"|sesenta|setenta|ochenta|noventa|cien|ciento|(?:dos|tres|cuatro|seis|sete|ocho|nove)cient[oa]s"
             r"|quinient[oa]s|miles|cientos|centenares|decenas|medio|media")
_SCALE = r"mil|mill[oó]n|millones|bill[oó]n|billones|millardos?"
_GAP = r"[\s*_]+"  # a space, or the emphasis around a word: «**cuarenta** por ciento» prints as words
_WORD = rf"(?:{_CARDINAL}|{_SCALE}|un(?=\s+(?:{_SCALE})\b))"
NUMBER_WORDS = re.compile(
    rf"(?i)(?<!\w)(?P<number>{_WORD}(?:(?:{_GAP}y{_GAP}|{_GAP}de{_GAP}|{_GAP}){_WORD})*)"
    rf"(?P<unit>{_GAP}?%|{_GAP}(?:de{_GAP})?(?:por\s+cien(?:to)?|puntos?\s+porcentuales|d[oó]lares|euros|libras"
    r"|yenes|francos|veces)(?!\w))?(?!\w)")
# The scale words after a number in digits or an anchored figure are part of that figure («1,2 mil
# millones»): the figure is read, or failed, on its own.
SCALED = ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "<!--/valor-->")
_SCALE_WORD = re.compile(rf"(?i)^(?:{_SCALE})$")


def _magnitude(m: re.Match[str]) -> bool:
    """Whether a run of number words is a figure: it has a unit, or a scale with a number before it."""
    words = [w for w in re.split(_GAP, m["number"]) if w.lower() not in ("y", "de")]
    return bool(m["unit"]) or len(words) > 1 and any(_SCALE_WORD.match(w) for w in words)


def figures_in_words(text: str) -> list[str]:
    """The magnitudes ``text`` states in words («un diez por ciento»)."""
    return [m[0] for m in NUMBER_WORDS.finditer(text) if _magnitude(m)]


YEAR_HINT = ("; if it is a year, follow it with a comma, a full stop or a word like «de», «y», «en» "
             "(see tokens.FOLLOWERS)")


def _of_its_kind(live: _Text, run: dict[str, Any], result: CheckResult, passages: list[int]) -> None:
    """Rule 8: what the note of a financial company may not say, by the module of its kind; it blanks
    nothing."""
    module = RULE_OF_KIND.get((run.get("kind") or {}).get("kind"))
    if module is None:
        return
    for problem in module.problems(live.original, lambda at: not live.in_comment(at), run, passages):
        result.findings.append(Finding(8, problem.code, live.line_of(problem.at), problem.token,
                                       problem.message))


def _scan(view: View, live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int],
          clauses: list[tuple[int, int]]) -> None:
    """Every numeric token of the printed view: whose it is, or what frees it, or a finding."""
    body = view.text
    owner = [live.owner[at] if at is not None else None for at in view.origin]
    claims = live.claims
    for a, b in view.autolinks:  # the digits of an address are not a figure (check-pdf reads them)
        for url in AUTOLINK_URL.finditer(body, a, b):  # as much of it as a plain URL would hold (N4-1)
            claims += 1
            owner[url.start():url.end()] = [claims] * (url.end() - url.start())
    for a, b in view.prose:
        for url in URL.finditer(body, a, b):
            claims += 1
            owner[url.start():url.end()] = [claims] * (url.end() - url.start())
    kind = (run.get("kind") or {}).get("kind") or "general"
    allowed = _Spans((a, b) for a, b, _ in allowed_spans(body, kind)
                     + _machine_ids(body, run))
    covered = _Spans(clauses)
    for token in numeric_tokens(body):
        digits = [i for i in range(token.start, token.end) if _prints_digits(body[i])]
        owners = {owner[i] for i in digits}
        if None not in owners and len(owners) == 1:
            continue  # all of it inside one claim: a table, an anchor, a marker, a URL
        places = [view.origin[i] for i in digits]
        line = view.line[digits[0]]
        if len(owners) > 1:
            message = ("digits that the PDF prints joined to a figure of the engine or of a source, "
                       "with nothing between them: part them, or write the whole figure as a reference")
        elif allowed.holds(token.start, token.end):
            counts["numbers_allowed_by_pattern"] += 1
            continue
        elif token.is_year:
            counts["years"] += 1
            continue
        elif None not in places and covered.holds(min(places), max(places) + 1):
            counts["numbers_in_external"] += 1
            continue
        else:
            message = ("a number with no source: write it as {{valor:<id>:<FY>}}, cite it with "
                       "[cita: <documento>, <lugar>] after its quotation, or mark it "
                       "[externa, no verificada: <URL>]")
            if re.fullmatch(r"[0-9]{4}", token.text) and YEAR_MIN <= int(token.text) <= YEAR_MAX:
                message += YEAR_HINT
        counts["uncited"] += 1
        result.findings.append(Finding(6, "uncited_number", line, token.text, message))


def _number_words(live: _Text, result: CheckResult, counts: dict[str, int],
                  clauses: list[tuple[int, int]]) -> None:
    """Rule 6: a magnitude written in words (``NUMBER_WORDS``) in what no claim took: the tables, the
    anchors, the quotations with their citations and the markers are blanked already, a comment is not
    printed, and the sentence of an external marker is covered."""
    covered = _Spans(clauses)
    for m in NUMBER_WORDS.finditer(live.live()):
        before = live.original[:m.start()].rstrip(" ")
        if not _magnitude(m) or live.in_comment(m.start()) or before.endswith(SCALED):
            continue  # a counting word, a comment, or the scale of a figure written before it
        if covered.holds(m.start(), m.end()):
            counts["numbers_in_external"] += 1
            continue
        counts["uncited"] += 1
        result.findings.append(Finding(
            6, "number_in_words", live.line_of(m.start()), m[0], "a figure written in words is still a "
            "figure: write it as {{valor:<id>:<FY>}}, cite it with [cita: <documento>, <lugar>] after its "
            "quotation, or mark it [externa, no verificada: <URL>]; or leave it out"))


def _prints_digits(c: str) -> bool:
    """Whether ``c`` is read as digits: a digit, or a symbol whose NFKC holds one (``㎡`` is m2)."""
    return numeric(c) or any(d.isdecimal() for d in unicodedata.normalize("NFKC", c))


class _Spans:
    """Whether a span is inside one of a set of spans: one search each, however many there are."""

    def __init__(self, spans):
        ordered = sorted(spans)
        self.starts = [a for a, _ in ordered]
        self.reach, furthest = [], -1
        for _, b in ordered:
            furthest = max(furthest, b)
            self.reach.append(furthest)

    def holds(self, start: int, end: int) -> bool:
        i = bisect.bisect_right(self.starts, start) - 1
        return i >= 0 and self.reach[i] >= end


def _machine_ids(body: str, run: dict[str, Any]) -> list[tuple[int, int, str]]:
    """The names of the run's tables and references that hold digits (``accounts_bs_1``,
    ``avg.roce.last5``), wherever the view prints them whole: words of the engine, not figures. A closed
    list, taken from the run itself; any other word with digits is a number."""
    names = {*run["order"], *run["tables"], *run["references"]}
    names = sorted((n for n in names if isinstance(n, str) and re.search(r"[0-9]", n)), key=len, reverse=True)
    if not names:
        return []
    pattern = re.compile(r"(?<![\w.])(?:" + "|".join(map(re.escape, names)) + r")(?![\w]|\.\w)")
    return [(*m.span(), "name") for m in pattern.finditer(body)]


def _hidden_markup(shown: _Shown, live: _Text, result: CheckResult) -> None:
    """Rule 6: what the PDF could show without ``check-note`` having read it. A picture may hold a
    number as an image, and an entity is printed as typed, digits and all."""
    for pattern, code, message in (
            (IMAGE, "image_not_allowed", "a picture is not part of a report: write the figure as a "
             "reference or a table of the engine"),
            (ENTITY, "entity_not_allowed", "write the character itself, not its code: the PDF prints "
             "the code as it is typed")):
        for m in pattern.finditer(shown.text()):
            if shown.owner[m.start()] is None:
                start = shown.origin[m.start()]
                result.findings.append(Finding(6, code, live.line_of(start), m[0][:80], message))
                live.blank(start, shown.origin[m.end() - 1] + 1)  # what it holds is reported once, here
                shown.claim(m.start(), m.end())


def _placeholders(live: _Text, result: CheckResult) -> None:
    for m in PLACEHOLDER.finditer(live.live()):
        result.findings.append(Finding(2, "unrendered_reference", live.line_of(m.start()),
                                       m[0], "a reference that render-note has not rendered"))
        live.blank(m.start(), m.end())


def _tables(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    text = live.original
    opens, closes = list(TABLE_OPEN.finditer(text)), list(TABLE_CLOSE.finditer(text))
    by_name: dict[str, list[re.Match[str]]] = {}
    for closer in closes:
        by_name.setdefault(closer[1], []).append(closer)
    used: set[int] = set()
    pasted: set[str] = set()
    for i, opener in enumerate(opens):
        name = opener[1]
        line = live.line_of(opener.start())
        mine = by_name.get(name, [])  # its first closing after it: one search, not a walk of the note
        at = bisect.bisect_right([c.start() for c in mine], opener.end()) if mine else 0
        closer = mine[at] if at < len(mine) else None
        nxt = opens[i + 1] if i + 1 < len(opens) else None
        if closer is None or (nxt is not None and nxt.start() < closer.start()):
            result.findings.append(Finding(1, "table_unterminated", line, opener[0],
                                           f"the table {name} is never closed"))
            continue
        used.add(closer.start())
        block = text[opener.start():closer.end()]
        live.blank(opener.start(), closer.end())
        counts["tables"] += 1
        expected = run["tables"].get(name)
        if name in pasted:  # check-pdf finds a table by its anchor: it would see the first copy only
            result.findings.append(Finding(1, "duplicate_table", line, name,
                                           f"the table {name} is in the note more than once"))
        pasted.add(name)
        if expected is None:
            result.findings.append(Finding(1, "table_unknown", line, name,
                                           f"{name!r} is not a table of this run"))
        elif block != expected:
            result.findings.append(_table_difference(name, block, expected, line))
        elif name not in result.tables_matched:  # pasted twice, it is still one table of the run
            result.tables_matched.append(name)
    for closer in closes:
        if closer.start() not in used:
            result.findings.append(Finding(1, "table_unterminated", live.line_of(closer.start()),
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
        found = check_anchor(run["references"], m[1], m[2], m[3], live.line_of(m.start()), m[3])
        if found:
            result.findings.append(found)
        elif sign := _sign_before(live.original, m.start()):
            result.findings.append(Finding(2, "anchor_signed", live.line_of(m.start()), sign + m[3],
                                           "a sign typed against an engine figure changes it on the page "
                                           "(and check-pdf compares digits alone): take it out; the "
                                           "engine writes the sign itself"))
        live.blank(m.start(), m.end())
    for m in STRAY_ANCHOR.finditer(live.live()):
        result.findings.append(Finding(2, "anchor_malformed", live.line_of(m.start()), m[0],
                                       "an anchor that is not <!--valor:id@year-->text<!--/valor--> "
                                       "on one line"))
        live.blank(m.start(), m.end())


def _sign_before(text: str, start: int) -> str:
    """The sign typed right before ``text[start]`` (emphasis and code marks between them are dropped by
    the printer), or ``""``. The rule of ``numeric_tokens``: a sign stands after something that is not
    a letter, a digit or ``_`` once NFKC-normalised, so ``2020-`` is a range, not a sign."""
    at = start
    while at and text[at - 1] in MARKS:
        at -= 1
    if not at or text[at - 1] not in SIGNS:
        return ""
    before = unicodedata.normalize("NFKC", text[at - 2]) if at >= 2 else ""
    return "" if before[-1:].isalnum() or before[-1:] == "_" else text[at - 1]


# the judgements of a run whose records quote a page of a PDF
RECORDS_WITH_QUOTES = ("printed_measures", "group_parts", "own_cash", "share_counts")


def _recorded_quotes(run: dict[str, Any]) -> dict[str, set[tuple[int, str]]]:
    """For each document, the pages and words of the quotations its records in the run were made with: a
    record admits a shorter quotation than a note, and the note may repeat it as it is."""
    found: dict[str, set[tuple[int, str]]] = {}
    judged = judgements_of(run)
    for record in (r for kind in RECORDS_WITH_QUOTES for r in judged.get(kind, ())):
        later = record.get("later") or {}
        printed = record.get("printed")  # of an own cash, the figure as printed: a string
        pages = [*(p.get("page") for p in (printed if isinstance(printed, list) else ())),
                 *(p.get("page") for p in (record.get("figures") or {}).values()),
                 *(record.get(key) for key in ("pdf_page", "treasury_page", "definition_page",
                                               "other_class_page", "created_by_group_page", "group_page")),
                 later.get("page")]
        quotes = [(page, quote) for page in pages for quote in record.get("quotes") or ()]
        quotes.append((later.get("quote_page"), later.get("quote")))
        if lender := record.get("lender_passage"):
            found.setdefault(lender["pdf_sha256"], set()).add(
                (lender["page"], normalise_for_match(lender["quote"])))
        found.setdefault(record.get("pdf_sha256"), set()).update(
            (page, normalise_for_match(quote)) for page, quote in quotes if page and quote)
    return found


def _citations(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 3: each quotation with its ``[cita: ...]`` is in the cited page or section of the stored text.
    A quotation that is verified, and long enough, is blanked with its marker: the numbers inside it need
    no other source. One that is not keeps its numbers, which are then uncited like any other; only its
    marker is blanked, so that the failure is reported once. A comment hides what is in it, written
    inside a code span or not: the printer drops the comments of the whole note first."""
    sources = sources_of(run)
    recorded = _recorded_quotes(run)
    text = live.live()
    cache: dict = {}  # what each source needs reading and normalising: once for the whole note
    judged: set[int] = set()  # the quotations that have a citation, whatever came of it

    foreign: list[re.Match[str]] = []  # the quotations with a citation that are not in Spanish

    def visible(position: int) -> bool:
        return not live.in_comment(position)

    def report(code: str, position: int, token: str, message: str) -> None:
        result.findings.append(Finding(3, code, live.line_of(position), token[:80], message))

    for m in QUOTED.finditer(text):
        if not visible(m.start()):
            continue
        counts["citations"] += 1
        judged.add(m.start("quote"))
        if not_spanish(m["quote"]):
            foreign.append(m)
        document, locator = split_cita(CITA.fullmatch(m["cita"])[1])
        source = sources.get(document)
        if source is None:
            report("citation_unknown_document", m.start(), m["cita"],
                   f"{document or '(nothing)'!r} is neither a document nor a snapshot of this run")
        elif problem := verify(m["quote"][1:-1], source, locator, cache,
                               recorded=recorded.get(document, ())):
            report(problem[0], m.start(), m["cita"], problem[1])
        else:
            counts["citations_verified"] += 1
            if len(numeric_tokens(m["quote"])) >= ROW_NUMBERS:
                result.warnings.append(Finding(
                    3, "quotation_is_a_row", live.line_of(m.start()), m["quote"][:80],
                    "this quotation is a row of a table: say the figure in the prose and give the row in "
                    "[dato: <documento>, <lugar>; «<pasaje>»; <cifra impresa>; <escala>]"))
            live.blank(m.start(), m.end())
            continue
        live.blank(m.start("cita"), m.end("cita"))
    for m in foreign:
        result.warnings.append(Finding(
            3, "quotation_not_in_spanish", live.line_of(m.start()), m["quote"][:80],
            "this quotation is not in Spanish: say the sentence in Spanish and give the passage in "
            "[dato: <documento>, <lugar>; «<pasaje>»]; keep the literal words only when they are what is "
            "being judged"))
    if len(foreign) > FOREIGN_QUOTATIONS:
        report("too_many_foreign_quotations", foreign[FOREIGN_QUOTATIONS].start(), str(len(foreign)),
               f"{len(foreign)} quotations of this note are not in Spanish and {FOREIGN_QUOTATIONS} at most "
               "may be: say the others in Spanish (each quotation_not_in_spanish says how)")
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


def _passages(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int], view: View,
              seen: list[Seen]) -> list[int]:
    """Rule 3 for a ``[dato: ...]`` (``passages``): the figure it verifies is claimed, and the marker is
    blanked, so that its passage is read by no other rule. The figure of a marker that fails is claimed too:
    the failure is reported once, by the marker, and the note does not pass with it. Returns where each
    marker whose passage is verified starts."""
    sources, tiers, cache = sources_of(run), tiers_of(run), {}
    verified = []
    for one in seen:
        marker = one.marker
        counts["passages"] += 1
        problem, figure = problem_of(one, sources, tiers, cache)
        if problem:
            result.findings.append(Finding(3, problem.code, live.line_of(marker.start),
                                           live.original[marker.start:marker.end][:80], problem.message))
            figure = figure_in(one.before)[0] if marker.printed is not None else None
        else:
            counts["passages_verified"] += 1
            verified.append(marker.start)
        if figure:
            first = one.at + figure.start
            digits = [view.origin[i] for i in range(first, first + len(figure.text))
                      if numeric(view.text[i])]
            if None not in digits:
                live.blank(digits[0], digits[-1] + 1)
        live.blank(marker.start, marker.end)
    for m in STRAY.finditer(live.live()):
        if not live.in_comment(m.start()):
            result.findings.append(Finding(
                3, "passage_malformed", live.line_of(m.start()), m[0][:80],
                "a passage is [dato: <documento>, <lugar>; «<pasaje>»; <cifra impresa>; <escala>] or "
                "[dato: <documento>, <lugar>; «<pasaje>»], on one line, with no «, », [ or ] inside it"))
            live.blank(m.start(), m.end())
    return verified


def _judgements(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int],
                passages: list[int]) -> None:
    """Rule 7: each judgement marker the reader sees, with the tiers of its sources (``judgements``);
    a marker is blanked, so the digits of the ids it names are not figures."""
    markers, problems = check_judgements(live.original, run, lambda at: not live.in_comment(at), passages)
    for problem in problems:
        result.findings.append(Finding(7, problem.code, live.line_of(problem.at), problem.token,
                                       problem.message))
    for marker in markers:
        counts["judgements"] += 1
        live.blank(marker.start, marker.end)
    if (run.get("judgements") or {}).get("group_parts") and any(
            found[1] == "sum_of_parts" for found in TABLE_OPEN.finditer(live.original)):
        said = {marker.key for marker in markers}
        for key in PARTS_KEYS:
            if key not in said:
                result.findings.append(Finding(7, "judgement_missing", 1, key,
                                               f"a note with the table of the parts marks the judgement "
                                               f"{key}: [juicio: {key}=...]"))
    for problem in problems:
        if problem.code == "judgement_malformed":  # its numbers are reported once, as the marker's
            end = live.original.find("]", problem.at)
            line_end = live.original.find("\n", problem.at)
            stop = end + 1 if end != -1 and (line_end == -1 or end < line_end) else (
                line_end if line_end != -1 else len(live.original))
            live.blank(problem.at, stop)


def _prints_parts_heading(live: _Text) -> bool:
    """Is the heading of the parts on the page: neither in a comment nor in a fenced code block?"""
    from valor.pdfreport import FENCE  # pdfreport imports this module

    fence, at = None, 0
    for line in live.original.split("\n"):
        if not live.in_comment(at):
            found = FENCE.match(line)
            if fence is not None:  # it ends on a line of the same fence
                if found and found[1][0] == fence[0] and len(found[1]) >= len(fence) and not found[2].strip():
                    fence = None
            elif found and not (found[1][0] == "`" and "`" in found[2]):
                fence = found[1]
            elif PARTS_HEADING.match(line):
                return True
        at += len(line) + 1
    return False


def _parts_heading(live: _Text, run: dict[str, Any], result: CheckResult) -> None:
    """Rule 1: a run with parts has a heading of their own in the note, one the page prints."""
    if not (run.get("judgements") or {}).get("group_parts"):
        return
    if not _prints_parts_heading(live):
        result.findings.append(Finding(1, "parts_heading_missing", 1, "###",
                                       "a run with parts puts its table under «### Las partes y lo que "
                                       "paga el precio», in section 4"))


def _addresses(snapshot: dict[str, Any]) -> list[Any]:
    """Every address that gave the bytes of a snapshot (``urls``; ``url`` is the first of them)."""
    urls = snapshot.get("urls")
    return urls if isinstance(urls, list) else []


def _closed_markers(text: str):
    """Each ``[externa, no verificada: ...]`` closed on its line: ``(start, end, body)``. One pass: the
    next ``]`` and the next line end are looked for once and kept, so a line full of markers that are
    never closed costs what its length costs."""
    close = end_of_line = -2  # where the last search found them; -1: nowhere after it
    at = 0
    while (start := text.find(EXTERNAL, at)) != -1:
        body = start + len(EXTERNAL)
        if close != -1 and close < body:
            close = text.find("]", body)
        if end_of_line != -1 and end_of_line < body:
            end_of_line = text.find("\n", body)
        if close != -1 and (end_of_line == -1 or close < end_of_line):
            yield start, close + 1, text[body:close]
            at = close + 1
        else:
            at = body


def _externals(live: _Text, run: dict[str, Any], result: CheckResult,
               counts: dict[str, int]) -> list[tuple[int, int, int]]:
    """The spans of the sentences an external marker covers (rule 4), each with the place of its marker
    (``check_note`` covers nothing with a marker the page does not print). The URL of a marker that no
    snapshot of the run holds is listed in the result, not failed: the tier and the source are for the
    skill to judge, and this is what it needs to see."""
    text, clauses = live.live(), []
    stored = {url for s in run.get("snapshots", []) for url in (s.get("url"), *_addresses(s))}
    line_start, scanned, last_end = 0, 0, None  # the sentence ends of the line, read once
    for start, end, body in _closed_markers(text):
        if live.in_comment(start):  # invisible: it covers nothing and is not counted
            continue
        counts["external_markers"] += 1
        marker = text[start:end]
        url = body.strip()  # the whole body: one URL and nothing else, parentheses included
        if "://" not in url:
            result.findings.append(Finding(4, "external_without_url", live.line_of(start),
                                           marker[:80], "an external figure needs the URL it came from"))
        elif not EXTERNAL_URL.fullmatch(url):
            result.findings.append(Finding(4, "external_malformed", live.line_of(start), marker[:80],
                                           "the body of an external marker is its URL and nothing else"))
        else:
            if url not in stored and url not in result.unregistered_urls:
                result.unregistered_urls.append(url)
            newline = text.rfind("\n", scanned, start)
            if newline != -1:  # a line after the last marker's: its sentences are read from its start
                line_start = scanned = newline + 1
                last_end = None
            for e in SENTENCE_END.finditer(text, scanned, start):
                last_end = e.end()
            scanned = start
            clauses.append(((last_end if last_end is not None else line_start), start, start + 1))
        live.blank(start, end)
    for m in STRAY_EXTERNAL.finditer(live.live()):  # opened and never closed on its line, or misspelt
        if live.in_comment(m.start()):
            continue
        result.findings.append(Finding(4, "external_malformed", live.line_of(m.start()), m[0][:80],
                                       "an external marker is [externa, no verificada: <URL>] on one line"))
        live.blank(m.start(), m.end())
    return clauses
