"""The text layer of a PDF, the number a page prints for itself, and its PNG (Plan 6, Task 5).

This is the reading of the PDF with no rule about what is correct, as ``pdfmap`` is for the output PDF.
PyMuPDF, not ``pdftotext`` (decision 0011): it gives each word its box, so a row is the words whose
vertical centres agree and a column is where a figure ends. Pages are 1-based. What Claude reads is the
PNG; the text layer is what the checks compare that reading with.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterator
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
# a prospectus numbers its financial statements F-1, F-2, ...: a page of its own series, never page 1 or 2
# of the main document; any hyphen or dash the font draws between the letter and the digits reads the same
F_NUMBER = re.compile(r"F[-\u2010\u2011\u2012\u2013\u2212](\d{1,4})")
TITLE_HEIGHT_TOLERANCE = 2.0  # pt: a running title sits at the same height on every page
EDGE_MARGIN = 0.2  # a running title or a pair of numbers sits in the top or bottom fifth of the sheet
SIDEWAYS = 0.1  # a line whose direction leans more than this (sine) from the horizontal runs sideways
BOX_TOLERANCE = 1.0  # pt: a word's box lies within its line's, up to this
MIN_YEAR, MAX_YEAR = 1900, 2100  # a year is never a page number
MIN_TITLE_WORDS = 3  # a running title is a phrase: «Total 17» on two pages is a table row, not a title


Page = int | str  # a plain printed page is its number; an F-page is the text "F-<n>"


def page_label(token: str) -> Page | None:
    """The printed page a token names: ``12`` for «12», ``"F-12"`` for «F-12» (any hyphen), else ``None``.
    The two series never meet: an F-page is not the plain page with the same digits."""
    if LONE_NUMBER.fullmatch(token):
        return int(token)
    match = F_NUMBER.fullmatch(token)
    if match and int(match.group(1)) >= 1:  # there is no page F-0, as there is no page 0
        return f"F-{int(match.group(1))}"
    return None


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
    upright: bool = True  # False for a word of a line that runs sideways as the reader sees it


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

    @property
    def upright(self) -> bool:
        return all(w.upright for w in self.words)


@dataclass(frozen=True)
class Figure:
    text: str
    x0: float
    x1: float


def _open(pdf: Path):
    import pymupdf  # a second to load: only a PDF needs it

    try:
        doc = pymupdf.open(pdf)
    except Exception as exc:  # pymupdf raises its own FileDataError and RuntimeError
        raise TextError("pdf_unreadable", f"cannot open {pdf}: {exc}") from None
    if doc.needs_pass:  # restrictions of an owner alone ask for none
        doc.close()
        raise TextError("pdf_unreadable", f"cannot open {pdf}: it asks for a password")
    return doc


def _page(doc, page: int):
    if not 1 <= page <= len(doc):
        raise TextError("page_out_of_range", f"page {page} of a PDF of {len(doc)} pages")
    return doc[page - 1]


def page_count(pdf: Path) -> int:
    with _open(pdf) as doc:
        return len(doc)


def words_by_page(pdf: Path) -> Iterator[tuple[int, list[str]]]:
    """The text of the words of each page, the file opened once: what a look through the whole document
    reads, without the place of any word."""
    import pymupdf

    with _open(pdf) as doc:
        for n, page in enumerate(doc, 1):
            yield n, [w[4] for w in page.get_text("words", flags=pymupdf.TEXTFLAGS_WORDS)]


def _shown(page) -> list[Word]:
    """The words of a PyMuPDF page where the reader sees them: its word boxes are in the unrotated sheet,
    and ``page.rect`` is the rotated one (a landscape table of a portrait report has ``/Rotate``)."""
    import pymupdf

    matrix = page.rotation_matrix
    # the lines with the words' own flags: the dict's default keeps image blocks, and a logo drawn first
    # would move every block number by one
    lines = {}
    for block in page.get_text("dict", flags=pymupdf.TEXTFLAGS_WORDS)["blocks"]:
        for n, line in enumerate(block.get("lines", ())):
            dx, dy = line["dir"]
            lines[(block["number"], n)] = (line["bbox"], abs(dx * matrix.b + dy * matrix.d) < SIDEWAYS)
    out = []
    for w in page.get_text("words", flags=pymupdf.TEXTFLAGS_WORDS):
        box = pymupdf.Rect(w[:4]) * matrix
        out.append(Word(w[4], box.x0, box.x1, box.y0, box.y1, _upright(w, lines.get((w[5], w[6])))))
    return out


def _upright(word, line) -> bool:
    """A word is upright only when its line is found and holds the word's box: a word whose line is
    unknown, or is some other line, has no direction, and no direction is never upright."""
    if line is None:
        return False
    (lx0, ly0, lx1, ly1), upright = line
    x0, y0, x1, y1 = word[:4]
    t = BOX_TOLERANCE
    inside = x0 >= lx0 - t and y0 >= ly0 - t and x1 <= lx1 + t and y1 <= ly1 + t
    return upright and inside


def _words(pdf: Path, page: int) -> list[Word]:
    """The words of one page, read once per version of the file: checks 0b and 0 ask for the same page
    once per candidate (Task 11 assembles every candidate of every report of a company)."""
    try:
        stat = Path(pdf).stat()
    except OSError:  # _open says why it cannot be read
        return _read_words(pdf, page)
    # the inode and the change time too: a file rewritten in place within one mtime tick, at the same
    # size, is another file (a write always moves ctime, which no utime call can set back)
    version = (stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size)
    return list(_page_words(str(pdf), version, page))


@lru_cache(maxsize=256)
def _page_words(path: str, version: tuple[int, int, int, int], page: int) -> tuple[Word, ...]:
    return tuple(_read_words(Path(path), page))


def _read_words(pdf: Path, page: int) -> list[Word]:
    with _open(pdf) as doc:
        return _shown(_page(doc, page))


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


def page_text(pdf: Path, page: int) -> str:
    """The text of a page as its rows read, top to bottom and left to right: the columns of a page come
    interleaved. For the checks of figures and rows; a quotation is sought in ``stored_text``."""
    return " ".join(row.text for row in rows(pdf, page))


def stored_text(pdf: Path, page: int) -> str:
    """The text of a page as a document stores it (``snapshots.pdf_page_text``): what a quotation is sought
    in."""
    from valor.snapshots import pdf_page_text

    with _open(pdf) as doc:
        return pdf_page_text(_page(doc, page))


def words(pdf: Path, page: int) -> list[Word]:
    """The words of a page in the order of the document."""
    return _words(pdf, page)


def quote_as_printed(pdf: Path, *pages: int) -> str:
    """What a refusal of a quotation that is not on its page asks for, and where to see that page."""
    commands = " and ".join(f'`valor pdf-text "{pdf}" --page {page}`' for page in pages)
    return f"quote the words as the page prints them ({commands}: the text quotations are compared with)"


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
    words: list[Word] = []
    for word in row.words:
        # a fake bold prints a word twice a hair apart: one word, not «354 354»
        if words and word.text == words[-1].text and word.x0 < words[-1].x1:
            continue
        words.append(word)
    i = 0
    while i < len(words):
        text, last = words[i].text, i
        while last + 1 < len(words):
            nxt = words[last + 1]
            gap = nxt.x0 - words[last].x1
            if gap < 0 or gap >= JOIN_GAP_EM * row.height:  # overlapping words are never one number
                break
            joined = f"{text} {nxt.text}"
            if not _reads_as_number(joined, decimal, thousands):
                break
            text, last = joined, last + 1
        if _reads_as_number(text, decimal, thousands):
            out.append(Figure(text, words[i].x0, words[last].x1))
        i = last + 1
    return out


def _printed_candidates(row: Row) -> set[Page]:
    text = row.text.strip()
    if (label := page_label(text)) is not None:
        return {label}
    match = PAGE_WORD.fullmatch(text)
    return {int(match.group(1))} if match else set()


@dataclass(frozen=True)
class _Edge:
    """One of the first or last rows of a page (or of one half of a spread), taken apart."""

    page: int
    row: Row
    tokens: tuple[str, ...]
    key: tuple[str, ...]  # the words that are not page labels (integers or F-n), case-folded, in order
    ints: tuple[tuple[int, int, str], ...]  # (token index, words before it, text)
    margin: bool  # the row sits in the top or the bottom fifth of the sheet


@dataclass(frozen=True)
class _PageEdges:
    spread: bool  # wider than tall
    whole: tuple[_Edge, ...]
    halves: tuple[tuple[_Edge, ...], ...]  # the left and the right half of a spread


def _edge(page: int, row: Row, height: float) -> _Edge:
    tokens = tuple(row.text.split())
    key, ints = [], []
    for i, token in enumerate(tokens):
        if page_label(token) is not None:
            ints.append((i, len(key), token))
        else:
            key.append(token.casefold())
    centre = (row.y0 + row.y1) / 2
    margin = centre <= EDGE_MARGIN * height or centre >= (1 - EDGE_MARGIN) * height
    return _Edge(page, row, tokens, tuple(key), tuple(ints), margin)


def _edges(page: int, layout: list[Row], height: float, *, margin_only: bool = False) -> tuple[_Edge, ...]:
    keep = layout if len(layout) <= 2 * EDGE_ROWS else layout[:EDGE_ROWS] + layout[-EDGE_ROWS:]
    edges = tuple(_edge(page, row, height) for row in keep)
    return tuple(e for e in edges if e.margin) if margin_only else edges


@dataclass(frozen=True)
class _Index:
    pages: tuple[_PageEdges, ...]
    by_key: dict  # words of a running title -> every edge row that has them


@lru_cache(maxsize=8)
def _index(path: str, version: tuple[int, int, int, int]) -> _Index:
    """Every page's edge rows, read once per version of the file (``version`` as for ``_page_words``)."""
    pages, by_key = [], {}
    with _open(Path(path)) as doc:
        for n, page in enumerate(doc, 1):
            words = _shown(page)
            spread = page.rect.width > page.rect.height
            height = page.rect.height
            whole = _edges(n, _group(words), height)
            halves = ()
            if spread:
                middle = page.rect.width / 2
                left = [w for w in words if (w.x0 + w.x1) / 2 < middle]
                right = [w for w in words if (w.x0 + w.x1) / 2 >= middle]
                # a number of a half is a page only in the margin: a cell of a table is not
                halves = (_edges(n, _group(left), height, margin_only=True),
                          _edges(n, _group(right), height, margin_only=True))
            pages.append(_PageEdges(spread, whole, halves))
            for edge in whole + sum(halves, ()):
                by_key.setdefault(edge.key, []).append(edge)
    return _Index(tuple(pages), by_key)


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


F_ALONE = re.compile(r"F[-\u2010-\u2013\u2212]?", re.IGNORECASE)
DASH_ALONE = re.compile(r"[-\u2010-\u2013\u2212]")


def _after_an_f(tokens: tuple[str, ...], i: int) -> bool:
    """The token before ``tokens[i]`` is an F (with or without its hyphen), or a lone hyphen after an F."""
    if i >= 1 and F_ALONE.fullmatch(tokens[i - 1]):
        return True
    return i >= 2 and DASH_ALONE.fullmatch(tokens[i - 1]) is not None and tokens[i - 2].casefold() == "f"


SPLIT_F = object()  # a row that reads as a page number split from its F: the page is then ambiguous


def _title_number(edge: _Edge, index: _Index) -> Page | object | None:
    """The page number of a row that is a running title with a number at one end, or ``None``.

    Another page has a row with the same words; the integers the two rows share, at the same place among
    the words (a year of the title), are the title's; exactly one other integer must remain, at the start
    or the end of the row; every page that has the same words must agree on which one."""
    if len(edge.key) < MIN_TITLE_WORDS or not edge.ints or not edge.margin:
        return None
    remainders = set()
    for other in index.by_key.get(edge.key, ()):
        if (other.page == edge.page or not other.margin
                or abs(other.row.y0 - edge.row.y0) > TITLE_HEIGHT_TOLERANCE):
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
    if _after_an_f(edge.tokens, left[0]):
        return SPLIT_F  # «F- 12», «F - 12»: an F-page whose label the text layer split, never the plain 12
    return page_label(edge.tokens[left[0]])


def _number_of(edges: tuple[_Edge, ...], index: _Index) -> Page | None:
    """The page number among these edge rows: a lone number or a page word, or a running title with a
    number. The two kinds must agree; two different numbers give ``None``."""
    found: set[Page] = set()
    for edge in edges:
        if not edge.row.upright:  # sideways text: a column of a table turned on its side
            continue
        marked = _printed_candidates(edge.row)
        if marked:
            found |= marked
        else:
            number = _title_number(edge, index)
            if number is SPLIT_F:
                return None  # the row is refused, and the page with it: another number must not win
            if number is not None:
                found.add(number)
    found.discard(0)
    found = {n for n in found if not (type(n) is int and MIN_YEAR <= n <= MAX_YEAR)}
    return found.pop() if len(found) == 1 else None


def _page_numbers(info: _PageEdges, index: _Index) -> tuple[Page, ...]:
    single = _number_of(info.whole, index)
    if not info.spread:
        return (single,) if single else ()
    left, right = (_number_of(half, index) for half in info.halves)
    if left is not None and right is not None:
        # a spread prints consecutive plain pages; an F-page is no pair, so two F-pages are no spread
        if type(left) is int and type(right) is int and right == left + 1:
            return (left, right) if single is None else ()
        return (single,) if single else ()
    return (single,) if single else ()


@lru_cache(maxsize=8)
def _numbers(path: str, version: tuple[int, int, int, int]) -> tuple[tuple[Page, ...], ...]:
    """The printed numbers of every page of the file, in one pass over it."""
    index = _index(path, version)
    return tuple(_page_numbers(info, index) for info in index.pages)


def _all_numbers(pdf: Path) -> tuple[tuple[Page, ...], ...]:
    try:
        stat = Path(pdf).stat()
    except OSError as exc:
        raise TextError("pdf_unreadable", f"cannot open {pdf}: {exc}") from None
    # keyed as the page cache is (final review, A8): a file rewritten within one mtime tick at the same
    # size, or another file renamed over it, is read again
    return _numbers(str(pdf), (stat.st_ino, stat.st_mtime_ns, stat.st_ctime_ns, stat.st_size))


def printed_numbers(pdf: Path, page: int) -> tuple[Page, ...]:
    """The numbers the page prints for itself: ``()`` when unknown, ``(n,)`` for a page and
    ``(left, right)`` for a spread (wider than tall, a number at the foot of each half, right = left + 1).
    A spread of which only one half reads is the whole sheet's single number or ``()``."""
    numbers = _all_numbers(pdf)
    if not 1 <= page <= len(numbers):
        raise TextError("page_out_of_range", f"page {page} of a PDF of {len(numbers)} pages")
    return numbers[page - 1]


def printed_page(pdf: Path, page: int) -> Page | None:
    """The one number the page prints for itself, or ``None`` when it is unknown, ambiguous or a spread
    with both halves read (which prints two): never a guess. See ``printed_numbers``."""
    numbers = printed_numbers(pdf, page)
    return numbers[0] if len(numbers) == 1 else None


def locate(pdf: Path, printed: Page) -> list[int]:
    """The PDF pages that print the number (either half of a spread); several when two pages claim it."""
    return [p for p, numbers in enumerate(_all_numbers(pdf), 1) if printed in numbers]


def rasterise(pdf: Path, page: int, dpi: int = RASTER_DPI) -> bytes:
    with _open(pdf) as doc:
        return _page(doc, page).get_pixmap(dpi=dpi).tobytes("png")
