"""What a page of a PDF must show for a figure read on it to be recorded (``owncash``, ``printed``): a
text layer, quotations that are whole passages of the page, and the figure printed in one of them as a whole
number. All of it literal: what the figure means is a judgement, and not one of this module."""

from __future__ import annotations

import re
from collections.abc import Callable, Collection, Iterator, Sequence
from decimal import Decimal
from itertools import pairwise
from pathlib import Path

from valor.citations import ELLIPSIS, on_page, spaced_percent
from valor.documents import normalise_for_match
from valor.pdf import text as pdf_text
from valor.pdf.text import Row

MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
# the spaces a page may print between the groups of a figure: every Unicode space that is not a line or
# paragraph break (no-break, the en/em/figure/thin/hair spaces, narrow no-break, medium mathematical,
# ideographic)
GROUP_SPACE_CHARS = ("\u00a0\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
                     "\u202f\u205f\u3000")
SEPARATORS = ".,'" + GROUP_SPACE_CHARS
_SEP = re.escape(SEPARATORS)
# a run of digit groups joined by single separators (a plain space is not one of them)
RUN = re.compile(rf"\d+(?:[{_SEP}]\d+)*")
# glued to nothing before it: a run after a letter, a digit, a hyphen or a separator is not read
GLUED = re.compile(rf"(?<![\w\-{_SEP}])\d")
# A plain space between two runs may be a mark of thousands only between a head group (1 to 3 digits, no
# separator of its own) and a tail that is a group of three, with at most one decimal part
HEAD_GROUP = re.compile(r"\d{1,3}")
TAIL_GROUP = re.compile(r"\d{3}(?:[.,]\d+)?")
NOTED = re.compile(r"\d{3}([.,])\d{3}")  # a tail that may be a whole figure after the number of a note
WORD_TAIL = re.compile(r"[^\W\d_]-$")  # «nov-26»: the digits end a word and head no figure
# The match folds the spaces of the groups of a figure into plain spaces, which also separate two columns, so
# they are marked before it (those that survive inside a word; the others are marked by their geometry).
GROUP_SPACES = re.compile(rf"(?<=\d)[{GROUP_SPACE_CHARS}](?=\d)")
# what the reader sees as one character, as ``normalise_for_match`` reads it: any white space that is not a
# space of a figure is one plain space, the zero-width space and the soft hyphen are nothing, and the
# typographic apostrophes and dashes are the ASCII ones
OTHER_SPACES = re.compile(rf"[^\S{GROUP_SPACE_CHARS}]+")
INVISIBLE = str.maketrans("", "", "\u200b\u00ad")
# the minus signs of other widths and fonts: read as a minus, never as nothing
OTHER_MINUSES = "\u2043\u207b\u2796\u2e3a\u2e3b\ufe58\ufe63\uff0d\uf02d"
FOLD = str.maketrans({**dict.fromkeys("\u2019\u2018\u02bc\u2032\u00b4", "'"),
                      **dict.fromkeys([*map(chr, range(0x2010, 0x2016)), *OTHER_MINUSES, "\u2212"], "-")})
LAST_GROUP = re.compile(r"(?<!\d)\d{1,3}$")
FIRST_GROUP = re.compile(r"^\d{3}(?!\d)")
JOINED = "\u2063"  # an invisible separator the normalisation leaves alone
COLUMN = "|"  # what stands between two figures the page prints a column apart: they are two
COLUMN_GAP = 1.0  # times the height of the words: no space of thousands, stretched or not, is that wide
# a typed figure with a mark that may be of thousands or of decimals: 42.462, 42,462, 4.967.543
GUESSED = re.compile(r"[1-9][0-9]{0,2}(?:(?:\.[0-9]{3})+|,[0-9]{3})")


class PageQuoteError(ValueError):
    """A page or a quotation that backs nothing; the caller gives ``code`` its own prefix."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def check_typed(figure: str, what: str) -> None:
    """A figure typed on the command line is never guessed: a mark that may be of thousands is refused."""
    if not GUESSED.fullmatch(figure):
        return
    ways = f"type {figure.replace('.', '').replace(',', '')} if it marks thousands"
    if figure.count(".") + figure.count(",") == 1:
        ways += f", or {figure.replace(',', '.')}0 if it is a decimal"
    raise PageQuoteError("usage", f"{what} {figure} may be read two ways: {ways}")


def _is_thousands(parts: list[str]) -> bool:
    return (len(parts[0]) <= 3 and not parts[0].startswith("0")
            and all(len(p) == 3 for p in parts[1:]))


def _run_values(run: str) -> set[Decimal]:
    """Every number a run of digit groups can be: all its separators thousands marks (one kind, groups of
    three), or its last separator the decimal mark and the others thousands marks of another kind."""
    seps = re.findall(f"[{_SEP}]", run)
    parts = re.split(f"[{_SEP}]", run)
    if not seps:
        return {Decimal(run)}
    out: set[Decimal] = set()
    if len(set(seps)) == 1 and _is_thousands(parts):
        out.add(Decimal("".join(parts)))
    head = parts[:-1]
    if seps[-1] not in seps[:-1] and len(set(seps[:-1])) <= 1 and (len(head) == 1 or _is_thousands(head)):
        out.add(Decimal("".join(head) + "." + parts[-1]))
    return out


def fold(text: str) -> str:
    """A quotation as its figures are read: the invisible marks gone, one plain space for any white space
    that is no space of a figure, and the ASCII apostrophe and hyphen."""
    return OTHER_SPACES.sub(" ", text.translate(INVISIBLE)).translate(FOLD)


def figure_runs(folded: str, marks: Collection[str] = ()) -> Iterator[tuple[int, int, set[Decimal]]]:
    """Where each figure of a folded quotation starts and ends, and the numbers it can be. Runs joined by a
    plain space that may be a mark of thousands are not read, nor is any run of their chain; but of a number
    and a figure grouped with one of the ``marks`` the page groups thousands with (``note 7 493,846``) the
    figure is read."""
    runs = list(RUN.finditer(folded))
    cut: set[int] = set()
    for left, right in pairwise(runs):
        if (folded[left.end():right.start()] == " " and HEAD_GROUP.fullmatch(left.group())
                and TAIL_GROUP.fullmatch(right.group()) and not WORD_TAIL.search(folded, 0, left.start())):
            grouped = NOTED.fullmatch(right.group())
            noted = grouped is not None and grouped[1] in marks and left.start() not in cut
            cut |= {left.start()} if noted else {left.start(), right.start()}
    for run in runs:
        if run.start() not in cut and GLUED.match(folded, run.start()):
            yield run.start(), run.end(), _run_values(run.group())


def printed_values(text: str, marks: Collection[str] = ()) -> set[Decimal]:
    """The numbers a quotation prints, as whole tokens: ``1,548`` is 1548 or 1.548 and is not 548 nor 1;
    ``548.3`` is 548.3 and is not 548; ``1 548`` (a plain space that may mark thousands) is none, while
    ``2026 42,462`` is two numbers."""
    return {value for _, _, values in figure_runs(fold(text), marks) for value in values}


def _marked_page(rows: Sequence[Row]) -> str:
    """The text of the page as its rows read, with ``JOINED`` between two words of a row a space of
    thousands apart (the geometry ``pdf_text.figures`` uses: a gap under ``JOIN_GAP_EM`` times the height of
    the row) when the left one ends in 1 to 3 digits and the right one starts with exactly 3: PyMuPDF splits
    a figure printed ``548`` + no-break space + ``123`` into two words, and the page text rejoins them with
    a plain space, the one that also separates two columns."""
    out = []
    for row in rows:
        text = ""
        for n, word in enumerate(row.words):
            if n:
                before = row.words[n - 1]
                gap = word.x0 - before.x1
                grouped = (0 <= gap < pdf_text.JOIN_GAP_EM * (word.y1 - word.y0)
                           and pdf_text._same_row(before, word)
                           and LAST_GROUP.search(before.text) and FIRST_GROUP.match(word.text))
                text += JOINED if grouped else " "
            text += word.text
        out.append(text)
    return " ".join(out)


def grouped_row(row: Row) -> str:
    """The text of a row with a no-break space, and no plain one, between the words of one figure that the
    page groups with spaces."""
    return _marked_page([row]).replace(JOINED, "\u00a0")


def parted_columns(pdf: Path, page: int, quote: str) -> str:
    """The quotation with ``COLUMN`` for each plain space between two figures that the page prints
    ``COLUMN_GAP`` apart wherever it prints them side by side: «796 877» of two columns is not 796877. Where
    the page does not say so for certain, the space stays and the two may be one figure."""
    apart: dict[tuple[str, str], bool] = {}
    for row in pdf_text.rows(pdf, page):
        for left, right in pairwise(row.words):
            pair = (fold(left.text), fold(right.text))
            height = max(left.y1 - left.y0, right.y1 - right.y0)
            apart[pair] = apart.get(pair, True) and right.x0 - left.x1 >= COLUMN_GAP * height
    words = quote.split(" ")
    out = words[0]
    for left, right in pairwise(words):
        figures = left[-1:].isdigit() and right[:1].isdigit()
        out += (COLUMN if figures and apart.get((fold(left), fold(right))) else " ") + right
    return out


def _whole_figures(quote: str, marked: str) -> bool:
    """The quotation is on the page (``marked``: ``_marked_page`` after the normalisation) without starting
    or ending inside a figure the page prints in groups: a quotation that ends in ``548`` of ``548 123`` is a
    cut figure. Each space of the quotation matches a plain space or a mark of a group; the match is the
    one of ``occurs`` (it does not start or end inside a word or a number), and the mark of a group is
    neither a space nor an opening or closing mark, so a quotation cannot start right after ``<digit>``
    plus the mark nor end right before the mark plus ``<digit>``: the two boundaries come from that."""
    typed = normalise_for_match(GROUP_SPACES.sub(JOINED, fold(quote)))  # a typed group space is a group only
    words = typed.split(" ")
    tolerant = re.escape(words[0])
    for left, right in pairwise(words):
        # in a quotation that types its groups, a plain space between two digits is between two columns
        column = JOINED in typed and left[-1:].isdigit() and right[:1].isdigit()
        sign = right.startswith("%") and left[-1:].isdigit()  # a space the page may not show
        tolerant += (" " if column else f"[ {JOINED}]") + ("?" if sign else "") + re.escape(right)
    pattern = re.compile(
        r"(?<![^\s(\[\"])" + spaced_percent(tolerant) + r"(?=$|[\s)\]\"]|[.,;:!?](?!\w))")
    return pattern.search(marked) is not None


# the one line ``register-print --blocks`` gives a block not asked for (``pdf.register.NOT_PRINTED``)
NOT_PRINTED_PAGE = re.compile(r"bloque (\d+): no impreso")


def check_quotes(quotes: Sequence[str], what: str, limit: int = MAX_QUOTES) -> None:
    """The form of the quotations of ``what``: how many, whole, and words as well as numbers."""
    if not 1 <= len(quotes) <= limit:
        raise PageQuoteError("usage", f"give from 1 to {limit} quotations (--quote), not {len(quotes)}")
    for quote in quotes:
        if ELLIPSIS.search(quote):
            raise PageQuoteError("usage", f"a quotation of {what} is whole: no ellipsis")
        if sum(1 for w in quote.split() if re.search(r"[^\W\d_]", w)) < MIN_QUOTE_WORDS:
            raise PageQuoteError("usage", f"each quotation needs at least {MIN_QUOTE_WORDS} words, not only "
                                          f"numbers: {quote!r}")


def check_on_page(pdf: Path, page: int, quotes: Sequence[str], backs: str) -> None:
    """The page has a text layer and each quotation is on it, cutting no figure."""
    try:
        has_text = pdf_text.has_text_layer(pdf, page)
    except (pdf_text.TextError, IndexError, ValueError) as exc:
        raise PageQuoteError("page_unreadable",
                             f"page {page} of {pdf.name} cannot be read: {exc}") from exc
    if not has_text and (blank := NOT_PRINTED_PAGE.fullmatch(pdf_text.page_text(pdf, page).strip())):
        raise PageQuoteError("page_no_text_layer", f"page {page} of {pdf.name} is a block that was not "
                             f"printed: print block {blank[1]} (register-print --blocks) and quote it in "
                             "that PDF")
    if not has_text:
        raise PageQuoteError("page_no_text_layer", f"page {page} of {pdf.name} has no text layer: a "
                             f"scanned page cannot back {backs}")
    stored = pdf_text.stored_text(pdf, page)
    marked = normalise_for_match(GROUP_SPACES.sub(JOINED, _marked_page(
        [pdf_text.Row(0, 0, tuple(pdf_text.words(pdf, page)))])))
    for quote in quotes:
        if not on_page(quote, stored):
            raise PageQuoteError("page_quote_not_on_page", f"{quote!r} is not on page {page} of "
                                 f"{pdf.name}: {pdf_text.quote_as_printed(pdf, page)}")
        if not _whole_figures(quote, marked):
            plain = GROUP_SPACES.sub(" ", fold(quote))
            if plain != fold(quote) and _whole_figures(plain, marked):
                raise PageQuoteError("page_figure_not_quoted",
                                     f"{quote!r} types a no-break space (U+00A0) where page {page} of "
                                     f"{pdf.name} does not group figures: type a plain space between "
                                     "separate columns")
            raise PageQuoteError("page_figure_not_quoted", f"{quote!r} starts or ends inside a figure the "
                                 "page prints in groups: quote the whole figure")


def check_quoted(printed: str, quotes: Sequence[str], page: int | None = None,
                 marks: Collection[str] = (), why: Callable[[], str] | None = None) -> None:
    """The figure is printed in one of the quotations, as a whole number. ``why`` is asked, on a refusal,
    what else the message should say."""
    if Decimal(printed) not in {v for quote in quotes for v in printed_values(quote, marks)}:
        where = "" if page is None else f" of page {page}"
        raise PageQuoteError("page_figure_not_quoted",
                             f"{printed} is not printed in any quotation{where} as a whole figure ({printed} "
                             "inside 1,548 or 548.3 does not count, nor part of a figure grouped with a "
                             "plain space): quote the sentence or the row of the page that gives it, and "
                             "type a no-break space (U+00A0) where the page groups a figure with spaces; "
                             "where the figure after it is of another column, cut the quotation after "
                             "the figure"
                             f"{why() if why else ''}")
