"""What the PDF prints of a note, read with the printer's own Markdown.

``check-note`` must see the note as ``render-pdf`` prints it, so this module does not model Markdown: it
cuts the note the way ``pdfreport`` cuts it (the «Resumen», the engine tables, the prose between them),
takes out of each piece what the printer takes out (its comments; a table is printed with them) and
parses it with the very ``MarkdownIt`` the printer uses (``pdfreport._md``). The text of that token
stream is the printed view: links, link definitions, entities, autolinks, code spans and escapes are
whatever that parser makes of them. An ordered list is numbered as the PDF numbers it, from 1 whatever
the note writes (WeasyPrint ignores ``start``); those numbers are kept apart (``markers``), because they
are the printer's, not the note's.

The token stream says what is printed but not where in the note each printed character comes from, and
``check-note`` needs that for each digit: whose claim it is (an anchor, a verified quotation, a table)
and on which line it is. So each piece is parsed twice: once as it is, and once with each digit (and
each position in ``probes``) replaced by a tag of two private-use characters that spells its place in
the note. Digits are not Markdown syntax, except as the number of a list item, which is left as it is;
so both readings make the same tokens, and each printed digit of the first is the tagged one of the
second, at the same place. Where the two disagree (a link label with digits in it, an address whose
digits are percent-escaped), the characters of that block are placed nowhere (``unplaced``): no claim
covers them, so they fail closed.
"""

from __future__ import annotations

import bisect
import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field

from valor.printrefs import Label, plain
from valor.tablesyntax import table_blocks
from valor.tokens import SIGNS, numeric_tokens

TAG0 = 0xE000  # the private use area of the BMP, U+E000-U+F8FF
TAGS = 0x1900  # 6400 code points: two of them tag 40 960 000 places
CELL, BLOCK = "\n", "\n\n"  # what parts two cells of a table, and two blocks, in the view
# The number of a list item, at the start of a line after the marks of the containers it is in: left
# untagged, so that both readings see the same list.
CONTAINER = re.compile(r"[ \t]*(?:>[ \t]?|[-+*][ \t]+|[0-9]{1,9}[.)][ \t]+)")
ITEM_NUMBER = re.compile(r"[ \t]*([0-9]{1,9})[.)](?=[ \t\n]|\Z)")
DIGIT = re.compile(r"[0-9]|[^\x00-\x7f]")


@dataclass(frozen=True)
class Marker:
    printed: int  # the number the PDF prints for this item: its place in its list, from 1
    written: int | None  # the number the note writes
    line: int  # of the note


@dataclass
class View:
    text: str = ""
    origin: list[int | None] = field(default_factory=list)  # the place in the note of each tagged character
    line: list[int] = field(default_factory=list)  # the line of the note of each character
    markers: list[Marker] = field(default_factory=list)
    unplaced: list[int] = field(default_factory=list)  # lines whose characters could not be placed
    autolinks: list[tuple[int, int]] = field(default_factory=list)  # spans of the view
    prose: list[tuple[int, int]] = field(default_factory=list)  # spans of plain text, code and fences
    printed: set[int] = field(default_factory=set)  # the places of the note that the view shows
    leaves: list[tuple[int, int]] = field(default_factory=list)  # the blocks of text of the view
    barred: list[tuple[int, int]] = field(default_factory=list)  # headings, cells, links and code
    cuts: list[int] = field(default_factory=list)  # where a tag of the page parts its text

    def numbers(self, labels: Mapping[str, Label] | None = None) -> dict[str, int]:
        """The numbers the PDF prints, by their digits, and the numbers of the list items. ``labels``: the
        names of the sources of the run, which the page prints in place of their ids (``printrefs``)."""
        edges = [0, *self.cuts, len(self.text)]  # the printer reads its references tag by tag
        parts = (self.text[a:b] for a, b in zip(edges, edges[1:], strict=False))
        text = "".join(plain(part, labels or {}) for part in parts)
        counts = Counter(t.text.lstrip(SIGNS) for t in numeric_tokens(text))
        counts.update(str(m.printed) for m in self.markers)
        return dict(sorted(counts.items()))


class _Lines:
    def __init__(self, text: str):
        self.starts = [0] + [m.end() for m in re.finditer("\n", text)]

    def of(self, position: int) -> int:
        return bisect.bisect_right(self.starts, position)


def numeric(c: str) -> bool:
    return "0" <= c <= "9" or (not c.isascii() and unicodedata.category(c)[0] == "N")


def _item_numbers(text: str) -> set[int]:
    """The places of ``text`` that may be the number of a list item."""
    out: set[int] = set()
    for start in [0] + [m.end() for m in re.finditer("\n", text)]:
        at = start
        while True:
            number = ITEM_NUMBER.match(text, at)
            if number:
                out.update(range(*number.span(1)))
            container = CONTAINER.match(text, at)
            if not container or container.end() == at:
                break
            at = container.end()
    return out


def _tag(place: int) -> str:
    return chr(TAG0 + place // TAGS) + chr(TAG0 + place % TAGS)


def _tagged(text: str, probes: Iterable[int]) -> str:
    keep = _item_numbers(text)
    wanted = {m.start() for m in DIGIT.finditer(text) if numeric(m[0])} | set(probes)
    out, last = [], 0
    for place in sorted(wanted - keep):
        out += [text[last:place], _tag(place)]
        last = place + 1
    out.append(text[last:])
    return "".join(out)


def _untag(text: str, source: str) -> tuple[str, list[int | None]] | None:
    """``text`` with its tags read back as the characters of ``source`` they stand for, and the place of
    each; ``None`` if a tag is broken."""
    out: list[str] = []
    origin: list[int | None] = []
    i = 0
    while i < len(text):
        code = ord(text[i])
        if TAG0 <= code < TAG0 + TAGS:
            if i + 1 == len(text) or not TAG0 <= ord(text[i + 1]) < TAG0 + TAGS:
                return None
            place = (code - TAG0) * TAGS + ord(text[i + 1]) - TAG0
            if place >= len(source):
                return None
            out.append(source[place])
            origin.append(place)
            i += 2
        else:
            out.append(text[i])
            origin.append(None)
            i += 1
    return "".join(out), origin


@dataclass
class _Leaf:
    text: str
    line: int  # of the piece, 0-based
    joiner: str  # what parts it from the leaf before it
    spans: list[tuple[int, int, str]]  # (start, end, kind) of its children: "text", "code", "autolink"
    kind: str  # the token type, to tell that both readings agree
    barred: list[tuple[int, int]] = field(default_factory=list)  # of its text: no passage marker there
    cuts: list[int] = field(default_factory=list)  # of its text: where a tag stands


def _leaves(tokens) -> tuple[list[_Leaf], list[tuple[int, int | None, int]]]:
    """The printed leaves of a token stream, in order, and the items of its ordered lists:
    ``(printed number, written number, line of the piece)``."""
    leaves: list[_Leaf] = []
    items: list[tuple[int, int | None, int]] = []
    lists: list[list[int]] = []  # [ordered?, count] of each open list
    level, in_cell = 0, False
    for token in tokens:
        kind = token.type
        if kind in ("ordered_list_open", "bullet_list_open"):
            lists.append([kind == "ordered_list_open", 0])
        elif kind in ("ordered_list_close", "bullet_list_close"):
            lists.pop()
        elif kind == "list_item_open" and lists and lists[-1][0]:
            lists[-1][1] += 1
            written = int(token.info) if token.info.isdigit() else None
            items.append((lists[-1][1], written, token.map[0] if token.map else 0))
        elif kind == "heading_open":
            level = int(token.tag[1])
        elif kind in ("th_open", "td_open"):
            in_cell = True
        elif kind == "inline":
            text, spans, autolink = [], [], False
            barred, cuts, linked = [], [], False
            at = 0
            if level:
                text.append("#" * level + " ")
                at = level + 1
            for child in token.children or []:
                if child.type not in ("text", "softbreak"):
                    cuts.append(at)
                if child.type == "link_open":
                    # <ab:4500> is text the PDF prints, not an address: only http and https are addresses
                    href = str(child.attrGet("href") or "").lower()
                    autolink = child.markup == "autolink" and href.startswith(("http://", "https://"))
                    linked = True
                elif child.type == "link_close":
                    autolink = linked = False
                elif child.type in ("text", "code_inline"):
                    piece = child.content
                    spans.append((at, at + len(piece), "autolink" if autolink else
                                  "code" if child.type == "code_inline" else "text"))
                    text.append(piece)
                    if linked or child.type == "code_inline":
                        barred.append((at, at + len(piece)))
                    at += len(piece)
                    if child.type == "code_inline":
                        cuts.append(at)
                elif child.type in ("softbreak", "hardbreak"):
                    text.append("\n")
                    at += 1
            if level or in_cell:
                barred.append((0, len("".join(text))))
            leaves.append(_Leaf("".join(text), token.map[0] if token.map else 0, CELL if in_cell else BLOCK,
                                spans, kind, barred, cuts))
            level, in_cell = 0, False
        elif kind in ("fence", "code_block"):
            content = token.content.removesuffix("\n")
            leaves.append(_Leaf(content, token.map[0] + (kind == "fence"), BLOCK,
                                [(0, len(content), "code")], kind, [(0, len(content))]))
    return leaves, items


def _pieces(note: str) -> list[tuple[str, int, int, str]]:
    """``(kind, start, end, text)`` of each piece the printer renders apart, placed on the note: the
    prose between the tables, and each table without its two tag lines (printed as they are)."""
    from valor.pdfreport import PdfError, pieces, split_summary

    try:
        summary, report = split_summary(note)
        parts = [(0, summary)] + ([(len(summary) + 1, report)] if len(summary) < len(note) else [])
    except PdfError:
        parts = [(0, note)]
    out = []
    for offset, part in parts:
        cursor = 0
        for piece in pieces(part):
            at = part.find(piece.text, cursor)
            cursor = at + len(piece.text)
            start = offset + at
            if piece.kind == "table":
                inner = "\n".join(piece.text.splitlines()[1:-1])
                first, last = piece.text.find("\n") + 1, piece.text.rfind("\n")
                exact = piece.text[first:last] == inner
                out.append(("table", start + first if exact else -1, start + last, inner))
            else:
                out.append(("prose", start, start + len(piece.text), piece.text))
    return out


def printed_view(note: str, unprinted: list[tuple[int, int]], probes: Iterable[int] = ()) -> View:
    """The view of ``note`` that the PDF prints (see the module). ``unprinted``: the comments, paired
    as the printer pairs them; ``probes``: places of the note to tell whether the page shows."""
    from valor.pdfreport import _md

    builder = _Builder(_md(), _Lines(note), sorted(set(probes)))
    # the printer drops the comments from the whole note first (``strip_comments``), table blocks apart,
    # and cuts what is left into pieces: a comment crosses no piece, and neither may this reading
    blocks = list(table_blocks(note))
    starts = [start for start, _, _ in blocks]
    hidden = bytearray(len(note))
    for a, b in unprinted:
        i = bisect.bisect_right(starts, a) - 1
        if i < 0 or a >= blocks[i][1]:  # the two tags of a table are printed with it, and cut off there
            hidden[a:b] = b"\x01" * (b - a)
    origin = [i for i, gone in enumerate(hidden) if not gone]
    stripped = "".join(note[i] for i in origin)
    for _kind, start, end, text in _pieces(stripped):
        places = [None] * len(text) if start < 0 else origin[start:end]
        builder.add(text, places)
    return builder.view()


class _Builder:
    def __init__(self, md, lines: _Lines, probes: list[int]):
        self.md, self.lines, self.probes = md, lines, probes
        self.chars: list[str] = []
        self.origin: list[int | None] = []
        self.line: list[int] = []
        self.out = View()

    def view(self) -> View:
        self.out.text, self.out.origin, self.out.line = "".join(self.chars), self.origin, self.line
        return self.out

    def add(self, source: str, places: list[int | None]) -> None:
        """The leaves of one piece (``source``, each character at ``places`` of the note), read both
        ways (see the module)."""
        local = []
        if None not in places:
            for probe in self.probes:
                i = bisect.bisect_left(places, probe)
                if i < len(places) and places[i] == probe:
                    local.append(i)
        plain, items = _leaves(self.md.parse(source))
        tagged, _ = _leaves(self.md.parse(_tagged(source, local)))
        same_shape = [leaf.kind for leaf in plain] == [leaf.kind for leaf in tagged]
        starts = [0] + [m.end() for m in re.finditer("\n", source)]
        known = [p for p in places if p is not None]

        def note_line(piece_line: int) -> int:
            at = starts[min(piece_line, len(starts) - 1)]
            while at < len(places) and places[at] is None:
                at += 1
            if at < len(places):
                return self.lines.of(places[at])
            return self.lines.of(known[-1]) if known else 1

        for printed, written, line in items:
            self.out.markers.append(Marker(printed, written, note_line(line)))
        for k, leaf in enumerate(plain):
            read = _untag(tagged[k].text, source) if same_shape else None
            placed = read is not None and read[0] == leaf.text
            line, row = note_line(leaf.line), leaf.line
            if self.chars:
                self._extend(leaf.joiner, line)
            base = len(self.chars)
            if not placed and any(numeric(c) for c in leaf.text):
                self.out.unplaced.append(line)
            origin = read[1] if placed else [None] * len(leaf.text)
            for c, at in zip(leaf.text, origin, strict=True):
                where = places[at] if at is not None else None
                self.chars.append(c)
                self.origin.append(where)
                self.line.append(self.lines.of(where) if where is not None else line)
                if where is not None:
                    self.out.printed.add(where)
                if c == "\n":
                    row += 1
                    line = note_line(row)
            self.out.leaves.append((base, base + len(leaf.text)))
            self.out.cuts += [base, *(base + at for at in leaf.cuts), base + len(leaf.text)]
            self.out.barred += [(base + a, base + b) for a, b in leaf.barred]
            for a, b, kind in leaf.spans:
                (self.out.autolinks if kind == "autolink" else self.out.prose).append((base + a, base + b))

    def _extend(self, text: str, line: int) -> None:
        self.chars += text
        self.origin += [None] * len(text)
        self.line += [line] * len(text)
