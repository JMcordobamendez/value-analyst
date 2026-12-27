"""Citations: a quotation in a note, the document it says it comes from, and whether it is there.

A quotation is written ``«text» [cita: <document>, <locator>]`` (curly or straight double quotes
work too). ``<document>`` is the id of a filing in the run (``documents``: its accession number) or
of a web snapshot (``snapshots``: ``web-...``). ``<locator>`` is ``p. N`` (or ``pp. N-M``) for a
text with pages, a section for a filing (``Item 1A``, or the text of its heading), or, for a web
source, the snapshot id again or nothing at all. ``check-note`` calls ``verify`` for each one: the
quoted words must occur, in order, in the text the engine stored, inside the cited page or section;
a quotation has at least ``MIN_QUOTE_WORDS`` words of text, and a number alone is not a quotation; a
whole row of a table, its label and figure, cited with its page, needs none (``_row_on``).
Both sides go through ``normalise_for_match`` (case, quotes, dashes, spaces), so a typographic
difference is not a difference; a missing word is. An ellipsis (``...``, ``…``, ``[...]``) inside a
quotation lets its pieces be apart, in order, each starting at most ``GAP_CHARS`` characters after the
one before, in the same section; each piece has at least ``MIN_PIECE_WORDS`` words, so that the
ellipsis joins sentences and not words picked out of them. A piece is found as whole words: ``8`` is
not in ``8.5 %``, ``GAAP`` is not in ``non-GAAP`` and ``can`` is not in ``can't``. An em dash
separates words (the stored text and the quotation both have it as `` - ``).
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from itertools import accumulate, groupby, takewhile
from operator import itemgetter
from pathlib import Path
from typing import Any

from valor.documents import fold_lines, fold_typography, normalise_for_match

CITA = re.compile(r"\[cita:([^\]\n]*)\]")
_PARAGRAPH = r"(?:(?!\n[ \t]*\n)[^%s])+"
QUOTE = re.compile(rf'«{_PARAGRAPH % "»"}»|“{_PARAGRAPH % "”"}”|"[^"\n]+"')
QUOTED = re.compile(rf"(?P<quote>{QUOTE.pattern})[ \t]*[.,;]?[ \t]*(?P<cita>{CITA.pattern})")
STRAY_CITA = re.compile(r"\[cita\b[^\]\n]*(?:\]|$)", re.M)
QUOTE_WORDS = 5  # a quotation of this many words or more must carry its citation
MIN_PIECE_WORDS = 3  # the pieces of a quotation with an ellipsis
MIN_QUOTE_WORDS = 5  # words with a letter in them, in all the pieces: a number is not a quotation
GAP_CHARS = 400  # a piece after an ellipsis starts this far at most from the end of the one before
HEADING_CHARS = 200  # a line longer than this is prose, not a heading (Item 5 of a 10-K has 116)
MIN_HEADING_CHARS = 4  # a heading named by its words has at least this many characters
PAGES_NAMED = 5  # of those that hold a refused quotation
FOLLOWS_CHARS = 80  # of what follows the part of a refused quotation that was found
SECTION_CHARS = 40_000  # a section named by a heading of its own runs this far at most
PAGE = re.compile(r"(?:pp?|págs?)\.?\s*(\d{1,6})(?:\s*[-–]\s*(\d{1,6}))?", re.I)
_KIND = r"(item|part|section|chapter|note|article|parte|sección|capítulo|nota|artículo)"
_NUMBER = r"([0-9]+[a-z]?|[ivxlc]+)"
# the place asked for: "Item 1A", "Item 1A.", "Item 1A: Risk Factors", "Item 1A, Risk Factors" (and, for an
# item only, "Item 1A Risk Factors")
FAMILY = re.compile(rf"{_KIND}\s+{_NUMBER}\b(?:\s*[.:,-]\s*(.*)|\s+(.+))?$")
# a line of the text: "Item 1A." or "Item 1A - Risk Factors" (no comma: ``Item 1A, "Risk Factors," of this
# report`` is a sentence), or with no punctuation at all: "Item 1A Risk Factors"
HEADING = re.compile(rf"{_KIND}\s+{_NUMBER}\b(?:\s*[.:-]\s*(.*)|\s+(.+))?$")
# "Part I, Item 1. Business" and "PART II Item 7 ...": the part is a prefix of the heading of the item
PART_PREFIX = re.compile(r"(?i:parte?)\s+(?i:[ivxlc]+|[0-9]+)\s*[,.:-]?\s+(?=(?i:item)\b)")
CAPITALISED = re.compile(rf"(?i:{_KIND})\s+(?i:{_NUMBER})\b\s+[A-Z0-9]")
NUMBERED = re.compile(rf"(?i:{_KIND})\s+(?i:{_NUMBER})\b")
# the small words a title keeps in lower case ("Disagreements with Accountants", "Disclosures about Market
# Risk", "Jurisdictions that Prevent Inspections"): they do not make a sentence of it
TITLE_CONNECTORS = ("with|about|from|into|onto|upon|over|under|between|through|throughout|without|within|"
                    "that|among|against|during|regarding|including|concerning|toward|towards|across|after|"
                    "before|since|than|versus")
# a sentence has words like "described"
LOWERCASE_WORD = re.compile(r"(?<![\w'])(?!(?:" + TITLE_CONNECTORS + r")(?![\w']))[^\W\d_A-Z]{4,}(?![\w'])")
ELLIPSIS = re.compile(r"\[?\s*(?:\.\.\.|…)\s*\]?")


# a figure of a column of a table, without the signs, the currency and the brackets around it
COLUMN_FIGURE = re.compile(r"\d(?:[\d.,']*\d)?")
AROUND_FIGURE = "()[]%€$£+-*"
NOTE_LIKE = re.compile(r"\d{1,3}(?:[.,]\d{1,2})?")  # the number of a note (4, 4.1), or a small figure
AROUND_NOTE = "()[]*"  # ``(4.1)``, ``4.1*``, ``(note 4.1)``
NOTE_WORDS = frozenset({"note", "notes", "nota", "notas"})  # the heading of a column of notes, or a mention
SECTION = re.compile(r"\d{1,2}(?:[.,]\d{1,2})+")  # ``4.1``, the number of a section of the notes
# a year or a date that heads a column of figures
YEAR_HEAD = re.compile(r"(?:fy)?(?:19|20)\d\d[ae]?|\d{1,2}[./-]\d{1,2}[./-](?:19|20)\d\d")
FOOTNOTE = "*¹²³"  # what opens a footnote
# words that say a figure leaves something out: beside a row, the short quotation of it is in doubt
EXCLUDES = re.compile(r"(?<!\w)(?:exclu\w+|sin incluir|no (?:se )?incluyen?|not includ\w+|net of|neto de|"
                      r"except\w*|salvo)(?!\w)", re.IGNORECASE)
# the mark that ties a footnote to a row: ``(1)``, ``(a)``, ``*``, ``¹``, or ``1)`` opening the footnote
ROW_MARK = re.compile(r"\((\d|[a-z])\)|(\*+)|([¹²³])")
NOTE_MARK = re.compile(r"\s*(?:\((\d|[a-z])\)|(\d)\)|(\*+)|([¹²³]))")
NOTE_REF = re.compile(r"\d{1,2}(?:[.,]\d{1,2})*\*?")  # a cell that may be the number of a note
WINDOW_ROWS = 6  # the rows of a table looked at on each side of one
SENTENCE_WORDS = 7  # a line this long that ends in a figure is taken for a sentence
# what opens a line that comments on the one above: a bracket, a dash, a bullet, a footnote mark, a quote
ASIDE = "([-–—*•▪●◦¹²³«“‘\"'"
MARKED_THOUSANDS = re.compile(r"\d[.,']\d{3}(?!\d)")
THOUSANDS = re.compile(r"(?<![\d.,'])\d{1,3}(?:[ .,']\d{3})+(?!\d)")


def split_cita(inner: str) -> tuple[str, str]:
    """``(document, locator)`` of what is inside ``[cita: ...]``; the locator may be empty."""
    document, _, locator = inner.partition(",")
    return document.strip(), locator.strip()


@dataclass(frozen=True)
class Source:
    id: str
    kind: str  # the kind of document, or "web"
    path: str | None
    sha256: str | None


class SourceProblem(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def sources_of(run: dict[str, Any]) -> dict[str, Source]:
    found = {d["id"]: Source(d["id"], d.get("kind", "document"), d.get("text_path"), d.get("text_sha256"))
             for d in run.get("documents", [])}
    for s in run.get("snapshots", []):
        found[s["id"]] = Source(s["id"], "web", s.get("text_path"), s.get("text_sha256"))
    return found


def load_text(source: Source) -> str:
    """The stored text, or the reason it cannot be trusted: it is gone, or it is not the text the run
    was made with."""
    if not source.path or not source.sha256:
        raise SourceProblem("citation_text_missing", f"{source.id} has no stored text in this run")
    try:
        data = Path(source.path).read_bytes()
    except OSError as exc:
        raise SourceProblem("citation_text_missing",
                            f"{source.id}: the stored text cannot be read ({exc.strerror or exc})") from exc
    if hashlib.sha256(data).hexdigest() != source.sha256:
        raise SourceProblem("citation_text_changed", f"{source.id}: the stored text is not the one the run "
                            "recorded (its hash differs); fetch the document again and rerun report-tables")
    return data.decode("utf-8")


def _pieces(quote: str) -> list[str]:
    return [p for p in (normalise_for_match(part) for part in ELLIPSIS.split(quote)) if p]


def _text_words(pieces: list[str]) -> int:
    """The words of a quotation that have a letter in them: ``45`` and ``$1.2`` are not words of text."""
    return sum(1 for piece in pieces for word in piece.split() if re.search(r"[^\W\d_]", word))


# a percent sign after a digit, in an escaped pattern: the text of a PDF often puts a space before it where
# the page shows none, and the other way round
PERCENT_SIGN = re.compile(r"(?<=\d)(?:\\ )?%")


def spaced_percent(pattern: str) -> str:
    """The pattern of an escaped quotation that matches ``1.875%`` and ``1.875 %`` alike."""
    return PERCENT_SIGN.sub(" ?%", pattern)


def _whole_words(piece: str) -> re.Pattern[str]:
    return re.compile(r"(?<![^\s(\[\"])" + spaced_percent(re.escape(piece))
                      + r"(?=$|[\s)\]\"]|[.,;:!?](?!\w))")


def occurs(pieces: list[str], haystack: str) -> bool:
    """Every piece in ``haystack`` (already normalised), in order, each starting after the end of the one
    before and at most ``GAP_CHARS`` from it. A piece starts after a space or an opening mark and ends
    before a space or a closing mark: it does not start or end inside a word or a number (``8`` is not
    in ``8.5``, ``8%`` or ``$8``, ``can`` is not in ``can't`` or ``and/or``, ``non`` is not in
    ``non-GAAP``, ``U`` is not in ``U.S.``). A piece may occur more than once: any of its readings that
    lets the rest follow will do. The search for each piece is bounded to its window, so a phrase that
    occurs a thousand times costs a thousand windows, not a thousand passes over the text."""
    patterns = [_whole_words(piece) for piece in pieces]
    readings = [patterns[0].finditer(haystack)]
    limits = [len(haystack)]
    chosen: list[re.Match[str]] = []  # the match taken at each level below the last reading
    failed: set[tuple[int, int]] = set()  # (level, start) of a match after which the rest cannot follow
    while readings:
        level = len(readings) - 1
        found = next(readings[-1], None)
        if found is None or found.start() > limits[-1]:
            readings.pop()
            limits.pop()
            if chosen:  # every reading after it failed: so does this one, wherever it was reached from
                failed.add((level - 1, chosen.pop().start()))
            continue
        if level + 1 == len(patterns):
            return True
        if (level, found.start()) in failed:
            continue
        # what follows a match depends only on its level and where it ends, so each (level, start) is
        # tried once: the search costs at most pieces x starts x window, not starts ** pieces
        chosen.append(found)
        # +2: the look ahead of the match at the end of the window reads the two characters after it
        # and one for each space a percent sign may take that the piece does not
        window = found.end() + GAP_CHARS + len(pieces[level + 1]) + pieces[level + 1].count("%") + 2
        readings.append(patterns[level + 1].finditer(haystack, found.end(), window))
        limits.append(found.end() + GAP_CHARS)
    return False


def in_order(pieces: list[str], haystack: str) -> bool:
    """Every piece in ``haystack``, in order and however far apart (the first reading of each will do)."""
    position = 0
    for piece in pieces:
        found = _whole_words(piece).search(haystack, position)
        if found is None:
            return False
        position = found.end()
    return True


def _pages(text: str, locator: str) -> list[str] | None:
    """The text of the cited pages (``fold_lines``); ``None`` if the locator is not a page."""
    m = PAGE.fullmatch(locator)
    if not m:
        return None
    pages = text.split("\f")
    if len(pages) == 1:
        raise SourceProblem("citation_locator_unsupported",
                            "this text has no page breaks: cite the section instead of a page")
    first, last = int(m[1]), int(m[2] or m[1])
    if not 1 <= first <= last <= len(pages):
        raise SourceProblem("citation_page_missing", f"{locator}: the text has {len(pages)} pages")
    return [fold_lines("\n".join(pages[first - 1:last]))]


def _heading(line: str) -> tuple[tuple[str, str, str] | None, str]:
    """``((kind, number, title) or None, words)`` of a line of the text. It is a heading if it is short
    (``HEADING_CHARS``), opens with ``Item 1A`` (or ``Part``, ``Nota``...) and goes on with a separator
    and a title, or with a title that begins in a capital, or with nothing; and does not end as a
    sentence does. ``Item 1A of this report describes...``, ``Item 1A, "Risk Factors," of this report``
    and ``Item 1A. See the risk factors described here.`` are not. ``words`` is the title of a heading,
    or the whole normalised line."""
    # the spaces first: a long run of them would make the prefix pattern quadratic
    line = PART_PREFIX.sub("", re.sub(r"\s+", " ", fold_typography(line)).strip(), count=1)
    norm = normalise_for_match(line)
    if len(norm) > HEADING_CHARS:
        return None, norm
    m = HEADING.match(norm)
    if m and m[4] and (m[1] != "item" or not CAPITALISED.match(line)):
        m = None  # a title with no separator: only after "Item N", and it must begin in a capital
    if not m:
        return None, norm
    title = m[3] or m[4] or ""
    if title and norm[-1] in ".;:,":
        # a sentence; but a title in capitals that ends in a period ("Legal Proceedings.") is not
        if norm[-1] != "." or LOWERCASE_WORD.search(NUMBERED.sub("", line)):
            return None, norm
    return (m[1], m[2], title), title


def _starts_with_words(title: str, wanted: str) -> bool:
    """``title`` begins with ``wanted`` and does not go on in the same word."""
    return title.startswith(wanted) and not title[len(wanted):len(wanted) + 1].isalnum()


def _section(text: str, locator: str) -> list[str]:
    """The text of the cited section (``fold_lines``), one string for each place where it starts. ``Item 1A``
    (or ``Part``, ``Nota``..., with its title or not) is the heading line that starts so; a heading
    (``Risk Factors``) is a short line that begins with those words, after its ``Item N`` if it has one.
    A section that starts at ``Item 1A`` runs to the next ``Item`` of another number; one that starts
    at a line with no such number runs to the next line with the same words, or ``SECTION_CHARS`` at
    most. When the heading is also in the table of contents, every occurrence counts: the one of the
    contents is a line long and holds no quotation. Only a heading-shaped line starts or ends an item:
    a paragraph that begins ``Item 1A of this report`` does neither."""
    wanted = normalise_for_match(locator)
    flat = text.replace("\f", "\n")
    # the part of the place is dropped unchecked: in a 10-Q, whose Items repeat across parts,
    # "Part II, Item 2" would also take a quote of Part I, Item 2 (parked: only 10-Ks are stored; M-H)
    asked = FAMILY.match(PART_PREFIX.sub("", wanted, count=1))
    if asked and asked[4] and asked[1] != "item":
        asked = None  # a title with no separator: only after "Item N"
    family = (asked[1], asked[2], asked[3] or asked[4] or "") if asked else None
    if not family and len(wanted) < MIN_HEADING_CHARS:
        raise SourceProblem("citation_section_missing", f"{locator!r} is too short to be a heading: "
                            f"name an Item or a heading of {MIN_HEADING_CHARS} characters at least")
    raw = flat.split("\n")
    rows = [_heading(line) for line in raw]
    lines, offset = [], 0
    for i, line in enumerate(raw):
        own, title = rows[i]
        if own and not own[2] and i + 1 < len(rows) and not rows[i + 1][0] \
                and len(rows[i + 1][1]) <= HEADING_CHARS:
            title = rows[i + 1][1]  # "Item 1A." and its title on the next line
        lines.append((offset, own, title))
        offset += len(line) + 1
    # a text with Item headings names a section by them: a line of two words in the middle of an item
    # (a bullet, a reference to "Risk Factors") is not the heading of one
    itemised = any(own and own[0] == "item" for _, own, _ in lines)
    found: list[tuple[int, Any]] = []  # (offset, the (kind, number, title) of that line, if any)
    others: list[tuple[int, Any]] = []
    other_title = False
    for offset, own, title in lines:
        if family:
            if own and own[0] == family[0]:
                if own[1] != family[1]:
                    others.append((offset, own))
                elif not family[2] or _starts_with_words(title, family[2]):
                    found.append((offset, own))
                else:
                    other_title = True
        elif (own or not itemised) and title and _starts_with_words(title, wanted) \
                and len(title) <= len(wanted) + 15:
            found.append((offset, own))
        elif own:
            others.append((offset, own))
    if not found and other_title:
        raise SourceProblem("citation_section_missing", f"{locator!r}: the text has {family[0]} "
                            f"{family[1]}, but under another title: cite it by its number alone")
    if not found and itemised and not family:
        raise SourceProblem("citation_section_missing", f"{locator!r}: this text is divided in Items, and "
                            "a title is found only after its Item: cite the Item (Item 1A, Risk Factors)")
    if not found:
        raise SourceProblem("citation_section_missing",
                            f"{locator!r} is not the start of a line of this text")
    spans = []
    for start, own in found:
        if own:  # the line says "Item 1A": the section is the item
            stops = [o for o, m in [*others, *found] if o > start and m and m[0] == own[0] and m[1] != own[1]]
            limit = len(flat)
        else:
            stops = [o for o, _ in found if o > start]
            limit = min(len(flat), start + SECTION_CHARS)
        spans.append(fold_lines(flat[start:min([*stops, limit])]))
    return spans


def _cached(cache: dict | None, key: tuple, make: Callable[[], Any]) -> Any:
    """``make()``, once for each key if there is a ``cache``; a problem is kept too, and raised again."""
    if cache is None:
        return make()
    if key not in cache:
        try:
            cache[key] = (True, make())
        except SourceProblem as exc:
            cache[key] = (False, exc)
    ok, value = cache[key]
    if not ok:
        raise value
    return value


def _document(source: Source) -> tuple[str, str]:
    text = load_text(source)
    return text, normalise_for_match(text.replace("\f", " "))


def _place(text: str, locator: str) -> list[str]:
    places = _pages(text, locator)
    return _section(text, locator) if places is None else places


def as_matched(printed: str) -> str:
    """A text of ``printed_places`` as quotations are compared with it (``normalise_for_match``)."""
    return printed.replace("\n", " ").casefold()


def places(source: Source, locator: str, cache: dict | None = None) -> list[str]:
    """The normalised text of the cited place: one string for each place where it starts."""
    return _cached(cache, ("matched", source, locator),
                   lambda: [as_matched(span) for span in printed_places(source, locator, cache)])


def printed_places(source: Source, locator: str, cache: dict | None = None) -> list[str]:
    """``places`` with the capitals and the line ends of the source."""
    text, _ = _cached(cache, ("document", source), lambda: _document(source))
    if not locator or locator == source.id:
        if source.kind != "web":
            raise SourceProblem("citation_malformed",
                                f"{source.id}: a filing is cited with a page or a section")
        return [fold_lines(text.replace("\f", "\n"))]
    return _cached(cache, ("place", source, locator), lambda: _place(text, locator))


def _on_pages(source: Source, pieces: list[str], cache: dict) -> list[int]:
    """The pages that hold the quotation, for the message that refuses it (none for a text without them)."""
    text, _ = _cached(cache, ("document", source), lambda: _document(source))
    pages = text.split("\f")
    if len(pages) == 1:
        return []
    normal = _cached(cache, ("pages", source), lambda: [normalise_for_match(page) for page in pages])
    return [number for number, page in enumerate(normal, 1) if occurs(pieces, page)]


def _named(pages: list[int]) -> str:
    """The first of the pages that hold a quotation, and how many more do."""
    more = f" and {len(pages) - PAGES_NAMED} more" if len(pages) > PAGES_NAMED else ""
    return f"p. {', '.join(map(str, pages[:PAGES_NAMED]))}{more}"


def _as_far_as(pieces: list[str], place: list[str]) -> str:
    """The longest beginning of a quotation that the cited place holds and what the source says next: the
    word that differs is then in sight. Two words at least, or nothing: one is found anywhere."""
    missing = next((p for p in pieces if not any(occurs([p], span) for span in place)), pieces[0])
    words = missing.split()
    for count in range(len(words) - 1, 1, -1):
        start = " ".join(words[:count])
        for span in place:
            if found := _whole_words(start).search(span):
                follows = span[found.end():].strip()[:FOLLOWS_CHARS]
                return f"; the place has it up to «{start}», and there the text goes on: «{follows}»"
    return ""


def _row_tokens(line: str) -> list[str]:
    return re.sub(r"(?<=\d) %", "%", normalise_for_match(line)).split()


def _cell(token: str) -> bool:
    """What a cell of a row of figures holds: a figure, a dash or a lone sign."""
    core = token.strip(AROUND_FIGURE)
    return not core or COLUMN_FIGURE.fullmatch(core) is not None


def _ends_a_row(token: str) -> bool:
    """The figure a quoted row ends in: three digits or more, a separator or a percentage, and no year."""
    core = token.strip(AROUND_FIGURE)
    if not COLUMN_FIGURE.fullmatch(core):
        return False
    if core.isdigit() and len(core) == 4 and 1900 <= int(core) <= 2100:
        return False
    return len(core) >= 3 or "%" in token


def _runs_on(line: str) -> bool:
    """A line that carries a sentence on from the one above opens with a small letter (not a name such as
    iPad)."""
    return line[:1].islower() and not line[1:2].isupper()


def _table_line(tokens: list[str]) -> bool:
    """A row or a heading of a table, not a sentence that ends in a number: cells only, two or more at its
    end (comparative columns, a heading of years), or one that is a dash or the figure of a row (no year)."""
    cells = sum(1 for _ in takewhile(_cell, reversed(tokens)))
    if cells == len(tokens) or cells >= 2:
        return True
    return cells == 1 and (not tokens[-1].strip(AROUND_FIGURE) or _ends_a_row(tokens[-1]))


def _bracketed(line: str) -> bool:
    """The whole line is one remark in brackets: the bracket it opens with is the one it closes with."""
    body = line.rstrip(" .;:")
    if body[:1] not in ("(", "[") or body[-1:] not in (")", "]"):
        return False
    depth = accumulate((char in "([") - (char in ")]") for char in body)
    return next((n for n, level in enumerate(depth) if not level), None) == len(body) - 1


def _years_above(flat: list[tuple[str, int]], start: int) -> int:
    """How many columns of years head the figures: the nearest two or more years that stand together above
    the row, or nothing."""
    together = 0
    for token, _ in reversed(flat[:start]):
        if YEAR_HEAD.fullmatch(token.strip(AROUND_FIGURE)):
            together += 1
            continue
        if together > 1:
            return together
        together = 0
    return together if together > 1 else 0


def _note_not_figure(cells: int, years: int, notes: bool) -> str:
    """Why ``4.1``, followed by ``cells`` minus one other cells, may be the number of a note; or nothing."""
    if notes:
        return "the page speaks of notes"
    if not years:
        return "no heading of years tells how many columns of figures the table has"
    return "the row has more cells than the heading has years" if cells > years else ""


def _figure_runs(flat: list[tuple[str, int]]) -> list[tuple[int, int]]:
    """Where the cells that close a line start and stop: the figures of a row, or of a heading of years. A
    number in the middle of a label closes none."""
    runs, start = [], 0
    while start < len(flat):
        stop = start
        while stop < len(flat) and _cell(flat[stop][0]):
            stop += 1
        closed = stop
        while closed > start and closed < len(flat) and flat[closed][1] == flat[closed - 1][1]:
            closed -= 1
        if closed > start:
            runs.append((start, closed))
        start = max(stop, start + 1)
    return runs


def _years_only(cells: list[str]) -> bool:
    return all(YEAR_HEAD.fullmatch(cell.strip(AROUND_FIGURE)) for cell in cells)


def _figures(row: list[tuple[str, int]], notes: bool) -> int:
    """How many columns of figures a row fills: one for a figure with spaced thousands (``4 700``, ``100
    000``), none for a lone sign, a footnote mark or, on a page that speaks of notes, the number of a note."""
    cells, grouped, last = [], False, None
    for cell, line in row:
        group = re.fullmatch(r"\d{3}(?:[.,]\d{1,2})?%?\)?", cell) if line == last and cells else None
        if group and (grouped and cells[-1][-1:].isdigit() or re.fullmatch(r"\(?\d{1,2}", cells[-1])
                      or re.fullmatch(r"\(?\d{1,3}", cells[-1]) and cell.startswith("0")):
            cells[-1], grouped = f"{cells[-1]} {cell}", True
        elif any(map(str.isdigit, cell)) or cell.strip("()[]€$£%+*") == "-":
            cells.append(cell)
            grouped = False
        last = line
    if len(cells) > 1 and re.fullmatch(r"\(\d\)", cells[0]):
        cells = cells[1:]
    if notes and len(cells) > 1 and NOTE_REF.fullmatch(cells[0].strip("()[]")):
        if re.search(r"\d{3}|\d[.,]\d", cells[1]):
            cells = cells[1:]
    return len(cells)


def _short_row(flat: list[tuple[str, int]], runs: list[tuple[int, int]], k: int, notes: bool) -> bool:
    """The row ``runs[k]`` has fewer figures than most rows of its table, or than the years that head it: a
    cell is empty, and the text of a PDF keeps no gap to tell which."""
    rows = [flat[start:stop] for start, stop in runs]
    near = Counter(_figures(row, notes) for row in rows[max(k - WINDOW_ROWS, 0):k + WINDOW_ROWS + 1]
                   if not _years_only([token for token, _ in row]))
    usual = max((n for n, times in near.items() if times == max(near.values())), default=0)
    return _figures(rows[k], notes) < max(usual, _years_above(flat, runs[k][0]))


def _doubt_above(lines: list[tuple[list[str], str]], first: int, flat: list[tuple[str, int]],
                 runs: list[tuple[int, int]], notes: bool) -> bool:
    """The line above the row ends in a figure or a percentage and is no row: it has no label, or it is a
    sentence (a word of exclusion, or many words and not the figures of a row of the table)."""
    if not first or not any(char.isdigit() for char in lines[first - 1][0][-1]):
        return False
    end = max(n for n, (_, line) in enumerate(flat) if line == first - 1) + 1
    k = next((k for k, (start, stop) in enumerate(runs) if start < end <= stop), None)
    if k is None:
        return False
    start, stop = runs[k]
    years = _years_only([token for token, _ in flat[start:stop]])  # a heading of the table, or a sentence
    if not start:
        return not years  # figures with no label
    tokens, text = lines[flat[start - 1][1]]
    if EXCLUDES.search(text):
        return True
    words = sum(1 for token in tokens if not _cell(token))
    return words >= SENTENCE_WORDS and (years or _short_row(flat, runs, k, notes))


def _marks(match: re.Match) -> str:
    return next(group for group in match.groups() if group).translate(str.maketrans("¹²³", "123"))


def _doubt_below(lines: list[tuple[list[str], str]], first: int, last: int) -> str:
    """The line below the row, if it holds a word of exclusion or is the footnote of a mark of the row."""
    under = next((n for n in range(last + 1, len(lines)) if not all(map(_cell, lines[n][0]))), None)
    if under is None:
        return ""
    text = lines[under][1]
    if EXCLUDES.search(text):
        return text
    opens = NOTE_MARK.match(text)
    row = " ".join(line for _, line in lines[first:last + 1])
    return text if opens and _marks(opens) in {_marks(m) for m in ROW_MARK.finditer(row)} else ""


def _empty_cell(pieces: list[str], source: Source, locator: str, cache: dict) -> bool:
    """A longer quotation of a page that quotes a row with a cell missing, wherever the page has it."""
    if not PAGE.fullmatch(locator):
        return False
    for piece in pieces:
        words = _row_tokens(piece)
        ends_in_a_figure = words and _cell(words[-1]) and any(map(str.isdigit, words[-1]))
        if not ends_in_a_figure or _years_only(words[-1:]):
            continue
        short = []
        for page in printed_places(source, locator, cache):
            lines = [(tokens, line.strip()) for line in page.split("\n") if (tokens := _row_tokens(line))]
            flat = [(token, n) for n, (tokens, _) in enumerate(lines) for token in tokens]
            runs, notes = _figure_runs(flat), _speaks_of_notes(flat)
            for at in range(len(flat) - len(words) + 1):
                if [token for token, _ in flat[at:at + len(words)]] != words:
                    continue
                end = at + len(words) - 1
                k = next((k for k, (start, stop) in enumerate(runs) if start <= end < stop), None)
                short.append(k is not None and runs[k][0] > at and _short_row(flat, runs, k, notes))
        if short and all(short):
            return True
    return False


def _speaks_of_notes(flat: list[tuple[str, int]]) -> bool:
    return any(token.strip(AROUND_NOTE + ".,:;") in NOTE_WORDS for token, _ in flat)


def _goes_on_below(lines: list[tuple[list[str], str]], last: int) -> str:
    """The line under line ``last`` that carries on a sentence of it, or nothing: the next one with words,
    if it opens with a small letter or as a footnote (``FOOTNOTE``), if it is all in brackets, or if it opens
    with a mark of ``ASIDE`` and is no row of the table."""
    under = next((n for n in range(last + 1, len(lines)) if not all(map(_cell, lines[n][0]))), None)
    if under is None:
        return ""
    tokens, text = lines[under]
    if _runs_on(text) or text[:1] in tuple(FOOTNOTE) or _bracketed(text):
        return text
    if text[:1] not in ASIDE:
        return ""
    # each cell on its own line: the figures of the row follow its label
    cells = takewhile(lambda line: all(map(_cell, line[0])), lines[under + 1:])
    return "" if _table_line(tokens + [token for line in cells for token in line[0]]) else text


def _row_on(words: list[str], row: int, page: str) -> bool | str:
    """``words[:row]`` are a row of a table of ``page``, and any words after it the whole lines taken in from
    below: the row opens a line, after the figures of the row before (so not the end of a label that wraps,
    nor a label of a text read column by column), only figures follow on its last line, and no sentence of
    the line above or below goes on with it. ``False`` if it is no row; the line of that sentence, if the
    quotation has to take it in, or why it is refused, for the message."""
    lines = [(tokens, line.strip()) for line in page.split("\n") if (tokens := _row_tokens(line))]
    flat = [(token, n) for n, (tokens, _) in enumerate(lines) for token in tokens]
    held: bool | str = False
    notes, runs = _speaks_of_notes(flat), _figure_runs(flat)
    for start in range(len(flat) - len(words) + 1):
        if [token for token, _ in flat[start:start + len(words)]] != words:
            continue
        first, last = flat[start][1], flat[start + row - 1][1]
        end = flat[start + len(words) - 1][1]
        if start and (flat[start - 1][1] == first or not _cell(flat[start - 1][0])):
            continue
        if _runs_on(lines[first][1]):
            continue
        rest = [token for token, n in flat[start + row:] if n == last]
        if not all(_cell(token) for token in rest):
            continue
        cut_short = start + len(words) < len(flat) and flat[start + len(words)][1] == end
        if row < len(words) and (rest or cut_short):
            continue  # what is taken in from below is whole lines
        figure = words[row - 1]
        head = figure.lstrip(AROUND_FIGURE)
        if rest and head.isdigit() and len(head) <= 3 and re.match(r"\d{3}(?!\d)", rest[0]):
            continue  # ``548 123``: the first group of a figure, whatever follows it
        follow = list(takewhile(lambda cell: _cell(cell[0]), flat[start + row:]))  # on whatever line
        after = [token.strip(AROUND_FIGURE) for token, _ in follow]
        # ``4 700`` is one figure of spaced thousands, unless what follows marks them otherwise
        spaced = (row > 1 and re.fullmatch(r"\d{3}", figure) is not None
                  and re.fullmatch(r"\d{1,3}", words[row - 2].lstrip(AROUND_FIGURE)) is not None
                  and not any(map(MARKED_THOUSANDS.search, after)))
        noted = not spaced and NOTE_LIKE.fullmatch(figure.strip(AROUND_NOTE)) is not None
        # the thousands of a figure are on its line: ``870`` and ``810`` of two lines are two figures
        if noted and any(THOUSANDS.search(" ".join(token.strip(AROUND_FIGURE) for token, _ in line))
                         for _, line in groupby(follow, key=itemgetter(1))):
            continue  # ``4.1 4,700``: the number of a note before the figures of its row
        before = words[row - 2] if row > 1 else ""
        if (row > 2 and re.fullmatch(r"\d{3}", figure) and re.fullmatch(r"\d{1,2}", before)
                and flat[start + row - 2][1] != flat[start + row - 1][1] and not _cell(words[row - 3])):
            held = held or (f"; here «{before}» and «{figure}» are two cells, not one figure: quote the "
                            "sentence")
            continue
        core = figure.strip("()[]")
        if SECTION.fullmatch(core.rstrip("*")):
            why = ""
            if core.endswith("*") or len(re.findall(r"[.,]", core)) > 1:  # ``4.1*``, ``4.1.2``: never one
                why = "it is written as the number of a section"
            elif after and not _cell(before):  # no note number stands before it
                why = _note_not_figure(1 + len(after), _years_above(flat, start), notes)
            if why:
                held = held or (f"; here «{figure}» may be the number of a note and not a figure of the row "
                                f"({why}): quote the sentence")
                continue
        above = "" if not first or _table_line(lines[first - 1][0]) else lines[first - 1][1]
        if not above and _doubt_above(lines, first, flat, runs, notes):
            above = lines[first - 1][1]
        if beside := above or _goes_on_below(lines, end) or _doubt_below(lines, first, end):
            held = _take_in(beside)
            continue
        grouped = spaced and flat[start + row - 2][1] == flat[start + row - 1][1]  # the ``700`` of ``4 700``
        if notes and after and not grouped and re.fullmatch(r"\d{1,3}\*?", figure.strip("()[]")):
            held = held or (f"; here «{figure}» may be the number of a note and not a figure of the row (the "
                            "page speaks of notes): quote the sentence")
            continue
        if any(_short_row(flat, runs, k, notes) for k, (begin, stop) in enumerate(runs)
               if begin < start + len(words) and stop > start + row - 1):
            held = held or ("; here the row has fewer figures than its table, so a cell is empty and the "
                            "figure may be of another year: look at the page")
            continue
        return True
    return held


def _quoted_row(pieces: list[str], source: Source, locator: str, cache: dict) -> bool | str:
    """A row of a table needs no words of text: its label and its figure, together, on the cited page,
    with whatever line below it the quotation takes in. As ``_row_on`` answers."""
    if len(pieces) != 1 or not PAGE.fullmatch(locator):
        return False
    words = _row_tokens(pieces[0])
    if not any(re.search(r"[^\W\d_]{2}", word) for word in words):
        return False
    ends = [n for n in range(len(words), 0, -1) if _ends_a_row(words[n - 1])]
    if ends[:1] == [len(words)]:
        ends = ends[:1]
    held: bool | str = False
    for page in printed_places(source, locator, cache):
        for row in ends:
            found = _row_on(words, row, page)
            if found is True:
                return True
            held = held or found
    return held


def _row_elsewhere(pieces: list[str], source: Source, cache: dict) -> str:
    """For the refusal of a short quotation: the pages where it is a whole row, if it is one somewhere."""
    pages = [n for n in _on_pages(source, pieces, cache)
             if _quoted_row(pieces, source, f"p. {n}", cache) is True]
    return f"; that row is on {_named(pages)}: cite it there" if pages else ""


def _take_in(line: str) -> str:
    return (f"; here the line «{line[:FOLLOWS_CHARS]}» may go on with it: the row is accepted only if the "
            "quotation takes that line in too")


def verify(quote: str, source: Source, locator: str, cache: dict | None = None, *,
           min_words: int = MIN_QUOTE_WORDS) -> tuple[str, str] | None:
    """``None`` if the quotation is in the cited place; otherwise ``(code, message)``. ``cache`` (any
    dict, one for a whole check) keeps what was read and normalised of each source, which is the cost."""
    cache = {} if cache is None else cache
    pieces = _pieces(quote)
    if not pieces:
        return "citation_malformed", "the quotation has no words"
    short = [p for p in pieces if sum(1 for word in p.split() if word != "-") < MIN_PIECE_WORDS]
    if len(pieces) > 1 and short:
        return "citation_malformed", (f"each piece around an ellipsis needs {MIN_PIECE_WORDS} words at "
                                      f"least ({short[0]!r} has fewer): quote the sentence, not words "
                                      "picked out of it")
    try:
        short_of_words = _text_words(pieces) < min_words
        row = _quoted_row(pieces, source, locator, cache) if short_of_words else True
        if row is not True:
            return "citation_quote_too_short", (
                f"a quotation has {MIN_QUOTE_WORDS} words of text at least, not counting figures: a short "
                "phrase is found anywhere and proves nothing about the figure next to it (a row of a table "
                "is quoted whole, its label and figure as the page prints them, with p. N)"
                + (row or _row_elsewhere(pieces, source, cache)))
        place = places(source, locator, cache)
        _, whole = _cached(cache, ("document", source), lambda: _document(source))
    except SourceProblem as exc:
        return exc.code, str(exc)
    if any(occurs(pieces, span) for span in place):
        if row is True and short_of_words:
            return None
        try:
            if _empty_cell(pieces, source, locator, cache):
                return "citation_quote_too_short", (
                    "the quotation is a row of a table with fewer figures than the others: a cell is empty "
                    "and the figure may be of another year: look at the page, and quote the sentence or "
                    "the whole table rows that show it")
        except SourceProblem as exc:
            return exc.code, str(exc)
        return None
    if occurs(pieces, whole):
        pages = _on_pages(source, pieces, cache)
        said = f" (it is on {_named(pages)})" if pages else ""
        return ("citation_quote_elsewhere",
                f"the quotation is in {source.id}, but not in {locator}: cite where it is{said}")
    if len(pieces) > 1 and in_order(pieces, whole):
        return ("citation_pieces_far_apart",
                f"every piece of the quotation is in {source.id}, but not within {GAP_CHARS} characters "
                "of the one before: quote one passage, or make one citation for each")
    return "citation_quote_not_found", (f"the quotation does not occur in {source.id}"
                                       + _as_far_as(pieces, place))
