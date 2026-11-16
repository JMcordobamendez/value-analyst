"""The text layer of a PDF, the number a page prints for itself, and its PNG (Plan 6, Task 5).

This is the reading of the PDF with no rule about what is correct, as ``pdfmap`` is for the output PDF.
PyMuPDF, not ``pdftotext`` (decision 0011): it gives each word its box, so a row is the words whose
vertical centres agree and a column is where a figure ends. Pages are 1-based. What Claude reads is the
PNG; the text layer is what the checks compare that reading with.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from valor.pdf import printed as reading

MIN_WORDS = 20  # a page with fewer words than this has no text layer worth reading
JOIN_GAP_EM = 0.45  # a space is ~0.25 to 0.3 em; the gap between two columns is much wider
RASTER_DPI = 200  # not pdfpages.PAGE_DPI (110): that one is for looking at forty pages, this for reading
EDGE_ROWS = 3  # the printed page number is one of the first or last rows
PAGE_WORD = re.compile(r"(?:page|p[aá]gina|seite|s\.)\s*(\d{1,4})", re.IGNORECASE)
LONE_NUMBER = re.compile(r"\d{1,4}")
MIN_TITLE_WORDS = 3  # a running title is a phrase: «Total 17» on two pages is a table row, not a title


class TextError(Exception):
    """``code`` is ``page_out_of_range`` or ``pdf_unreadable``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Word:
    text: str
    x0: float
    x1: float
    y0: float
    y1: float


@dataclass(frozen=True)
class Row:
    y0: float
    y1: float
    words: tuple[Word, ...]

    @property
    def text(self) -> str:
        return " ".join(w.text for w in self.words)

    @property
    def height(self) -> float:
        return self.y1 - self.y0


@dataclass(frozen=True)
class Figure:
    text: str
    x0: float
    x1: float


def _open(pdf: Path):
    import pymupdf  # a second to load: only a PDF needs it

    try:
        return pymupdf.open(pdf)
    except Exception as exc:  # pymupdf raises its own FileDataError and RuntimeError
        raise TextError("pdf_unreadable", f"cannot open {pdf}: {exc}") from None


def _page(doc, page: int):
    if not 1 <= page <= len(doc):
        raise TextError("page_out_of_range", f"page {page} of a PDF of {len(doc)} pages")
    return doc[page - 1]


def page_count(pdf: Path) -> int:
    with _open(pdf) as doc:
        return len(doc)


def _words(pdf: Path, page: int) -> list[Word]:
    with _open(pdf) as doc:
        raw = _page(doc, page).get_text("words")
    return [Word(w[4], w[0], w[2], w[1], w[3]) for w in raw]


def has_text_layer(pdf: Path, page: int) -> bool:
    return len(_words(pdf, page)) >= MIN_WORDS


def _same_row(word: Word, other: Word) -> bool:
    """The vertical centres differ by less than half the height of the lower (smaller) of the two."""
    centre = (word.y0 + word.y1) / 2 - (other.y0 + other.y1) / 2
    lower = min(word.y1 - word.y0, other.y1 - other.y0)
    return abs(centre) < lower / 2


def rows(pdf: Path, page: int) -> list[Row]:
    """The rows of the page from top to bottom, each read left to right."""
    return _group(_words(pdf, page))


def _group(words: list[Word]) -> list[Row]:
    grouped: list[list[Word]] = []
    for word in sorted(words, key=lambda w: ((w.y0 + w.y1) / 2, w.x0)):
        if grouped and any(_same_row(word, other) for other in grouped[-1]):
            grouped[-1].append(word)
        else:
            grouped.append([word])
    out = []
    for group in grouped:
        group.sort(key=lambda w: w.x0)
        out.append(Row(min(w.y0 for w in group), max(w.y1 for w in group), tuple(group)))
    return out


def _reads_as_number(text: str, decimal: str, thousands: str) -> bool:
    for negative in ("parentheses", "minus"):
        try:
            reading.parse(text, decimal=decimal, thousands=thousands, negative=negative)
            return True
        except reading.PrintedError:
            continue
    return False


def figures(row: Row, *, decimal: str, thousands: str) -> list[Figure]:
    """The numbers of a row. Contiguous words join when the gap is under ``JOIN_GAP_EM`` times the row's
    height (a space of thousands) and the joined text reads as a number in the report's format: the gap
    decides and the reading confirms, so a year header and the figure beside it stay apart."""
    out: list[Figure] = []
    words = list(row.words)
    i = 0
    while i < len(words):
        text, last = words[i].text, i
        while last + 1 < len(words):
            nxt = words[last + 1]
            if nxt.x0 - words[last].x1 >= JOIN_GAP_EM * row.height:
                break
            joined = f"{text} {nxt.text}"
            if not _reads_as_number(joined, decimal, thousands):
                break
            text, last = joined, last + 1
        if _reads_as_number(text, decimal, thousands):
            out.append(Figure(text, words[i].x0, words[last].x1))
        i = last + 1
    return out


def _printed_candidates(row: Row) -> set[int]:
    text = row.text.strip()
    if LONE_NUMBER.fullmatch(text):
        return {int(text)}
    match = PAGE_WORD.fullmatch(text)
    return {int(match.group(1))} if match else set()


@dataclass(frozen=True)
class _Edge:
    """One of the first or last rows of a page (or of one half of a spread), taken apart."""

    page: int
    row: Row
    tokens: tuple[str, ...]
    key: tuple[str, ...]  # the words that are not integers, case-folded, in order
    ints: tuple[tuple[int, int, str], ...]  # (token index, words before it, text)


@dataclass(frozen=True)
class _PageEdges:
    spread: bool  # wider than tall
    whole: tuple[_Edge, ...]
    halves: tuple[tuple[_Edge, ...], ...]  # the left and the right half of a spread


def _edge(page: int, row: Row) -> _Edge:
    tokens = tuple(row.text.split())
    key, ints = [], []
    for i, token in enumerate(tokens):
        if LONE_NUMBER.fullmatch(token):
            ints.append((i, len(key), token))
        else:
            key.append(token.casefold())
    return _Edge(page, row, tokens, tuple(key), tuple(ints))


def _edges(page: int, layout: list[Row]) -> tuple[_Edge, ...]:
    keep = layout if len(layout) <= 2 * EDGE_ROWS else layout[:EDGE_ROWS] + layout[-EDGE_ROWS:]
    return tuple(_edge(page, row) for row in keep)


@dataclass(frozen=True)
class _Index:
    pages: tuple[_PageEdges, ...]
    by_key: dict  # words of a running title -> every edge row that has them


@lru_cache(maxsize=8)
def _index(path: str, mtime_ns: int, size: int) -> _Index:
    pages, by_key = [], {}
    with _open(Path(path)) as doc:
        for n, page in enumerate(doc, 1):
            words = [Word(w[4], w[0], w[2], w[1], w[3]) for w in page.get_text("words")]
            spread = page.rect.width > page.rect.height
            whole = _edges(n, _group(words))
            halves = ()
            if spread:
                middle = page.rect.width / 2
                left = [w for w in words if (w.x0 + w.x1) / 2 < middle]
                right = [w for w in words if (w.x0 + w.x1) / 2 >= middle]
                halves = (_edges(n, _group(left)), _edges(n, _group(right)))
            pages.append(_PageEdges(spread, whole, halves))
            for edge in whole + sum(halves, ()):
                by_key.setdefault(edge.key, []).append(edge)
    return _Index(tuple(pages), by_key)


def _indexed(pdf: Path) -> _Index:
    stat = Path(pdf).stat()
    return _index(str(pdf), stat.st_mtime_ns, stat.st_size)


def _unshared(edge: _Edge, other: _Edge) -> list[int]:
    """The token indices of the integers of ``edge`` that ``other`` does not have at the same place."""
    shared = Counter((gap, text) for _, gap, text in other.ints)
    left = []
    for i, gap, text in edge.ints:
        if shared[(gap, text)] > 0:
            shared[(gap, text)] -= 1
        else:
            left.append(i)
    return left


def _title_number(edge: _Edge, index: _Index) -> int | None:
    """The page number of a row that is a running title with a number at one end, or ``None``.

    Another page has a row with the same words; the integers the two rows share, at the same place among
    the words (a year of the title), are the title's; exactly one other integer must remain, at the start
    or the end of the row; every page that has the same words must agree on which one."""
    if len(edge.key) < MIN_TITLE_WORDS or not edge.ints:
        return None
    remainders = set()
    for other in index.by_key.get(edge.key, ()):
        if other.page == edge.page:
            continue
        mine, theirs = _unshared(edge, other), _unshared(other, edge)
        # the other row must read the same way: one number at an end, the rest the title's
        if len(theirs) == 1 and theirs[0] in (0, len(other.tokens) - 1):
            remainders.add(tuple(mine))
    if len(remainders) != 1:
        return None
    (left,) = remainders
    if len(left) != 1 or left[0] not in (0, len(edge.tokens) - 1):
        return None
    return int(edge.tokens[left[0]])


def _number_of(edges: tuple[_Edge, ...], index: _Index) -> int | None:
    """The page number among these edge rows: a lone number or a page word, or a running title with a
    number. The two kinds must agree; two different numbers give ``None``."""
    found: set[int] = set()
    for edge in edges:
        marked = _printed_candidates(edge.row)
        if marked:
            found |= marked
        else:
            number = _title_number(edge, index)
            if number is not None:
                found.add(number)
    found.discard(0)
    return found.pop() if len(found) == 1 else None


def printed_numbers(pdf: Path, page: int) -> tuple[int, ...]:
    """The numbers the page prints for itself: ``()`` when unknown, ``(n,)`` for a page and
    ``(left, right)`` for a spread (wider than tall, a number at the foot of each half, right = left + 1)."""
    index = _indexed(pdf)
    with _open(pdf) as doc:
        _page(doc, page)
    info = index.pages[page - 1]
    single = _number_of(info.whole, index)
    if not info.spread:
        return (single,) if single else ()
    left, right = (_number_of(half, index) for half in info.halves)
    pair = left is not None and right is not None and right == left + 1
    if pair and single is None:
        return (left, right)
    return (single,) if single and not pair else ()


def printed_page(pdf: Path, page: int) -> int | None:
    """The one number the page prints for itself, or ``None`` when it is unknown, ambiguous or a spread
    (which prints two): never a guess. See ``printed_numbers``."""
    numbers = printed_numbers(pdf, page)
    return numbers[0] if len(numbers) == 1 else None


def locate(pdf: Path, printed: int) -> list[int]:
    """The PDF pages that print the number (either half of a spread); several when two pages claim it."""
    return [p for p in range(1, page_count(pdf) + 1) if printed in printed_numbers(pdf, p)]


def rasterise(pdf: Path, page: int, dpi: int = RASTER_DPI) -> bytes:
    with _open(pdf) as doc:
        return _page(doc, page).get_pixmap(dpi=dpi).tobytes("png")
