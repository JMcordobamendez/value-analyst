"""The official share count of a company whose filings carry no cover count (ESEF reports, PDF-only
companies): the ordinary shares issued and the treasury shares, read by the skill in a published annual
report and recorded with ``valor share-count``.

The engine checks what it can: that each quotation is on the cited page of the PDF (its text layer), that
the two numbers are printed in them, that the date is neither in the future nor before the close of the
latest stored fiscal year, and a cross-check: the shares outstanding (ordinary minus treasury) against the
weighted average shares of that year, or the net profit attributable over the basic EPS, within
``TOLERANCE`` (the profit over the EPS only when the printed EPS bounds the average within
``EPS_PRECISION``). Each of the two numbers must be a whole figure, printed inside a quotation as a whole
run of digits (``quoted_figures``).

A report that prints its shares in thousands or millions is typed as it prints them, and ``scale`` multiplies
them, as ``valor printed-measure`` does: a figure with a decimal point is then read as that command reads one.
The engine never guesses a scale: a refusal says which one would agree with the accounts. A scaled count
also agrees with the count of a filing's cover of the same date, within the rounding of the scale. Whether
the count is of the ordinary shares
outstanding is a judgement: the run lists it, and the interrogation asks one mandatory question about it.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Callable, Collection, Iterator, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_UP, Context, Decimal, localcontext
from functools import lru_cache
from pathlib import Path
from typing import Any

from valor.citations import ELLIPSIS, _whole_words, occurs, on_page
from valor.documents import normalise_for_match
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.kinds import spec as kind_spec
from valor.model import Fact
from valor.pagequote import PageQuoteError, check_on_page, check_quoted, figure_runs, fold, printed_values
from valor.pdf import text as pdf_text
from valor.realestate import kind_in
from valor.runfile import sha256_file
from valor.store import Company, Document, Store

TOLERANCE = Decimal("0.15")  # |outstanding / weighted - 1|: buybacks of a year pass, a 3:2 split does not
MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
EPS_PRECISION = Decimal("0.01")  # the printed EPS must bound the implied average shares within this
# what a report prints a count in, the smallest first
SHARE_SCALES = {"units": Decimal(1), "thousands": Decimal(1000), "millions": Decimal(1_000_000)}
FIGURE = re.compile(r"\d+(?:\.\d+)?")  # as typed: the separators of thousands are the quotation's business
MARK_NAMES = {",": "comma", ".": "dot"}  # the marks a page or a document may group thousands with
MARKS = frozenset(MARK_NAMES)
TWICE = re.compile(r"\d([.,])\d{3}\1\d{3}")  # what a word holds when its page may prove a mark


class ShareCountError(ValueError):
    """A count that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ShareCount:
    id: int
    company_id: str
    ordinary: int
    treasury: int
    as_of: str
    pdf_sha256: str
    pdf_path: str
    pdf_page: int
    quotes: tuple[str, ...]
    reason: str
    reference: dict[str, Any]
    created_at: str
    removed_at: str | None = None
    treasury_page: int | None = None  # None: the page of the ordinary figure
    scale: str | None = None  # None: the figures are printed in units
    treasury_scale: str | None = None  # None: that of the ordinary shares

    @property
    def active(self) -> bool:
        return self.removed_at is None

    @property
    def outstanding(self) -> int:
        return self.ordinary - self.treasury

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.share_counts``)."""
        return {"id": self.id, "company_id": self.company_id, "as_of": self.as_of,
                "ordinary": self.ordinary, "treasury": self.treasury,
                "outstanding": self.outstanding, "pdf_sha256": self.pdf_sha256, "pdf_path": self.pdf_path,
                "pdf_page": self.pdf_page, "quotes": list(self.quotes), "reason": self.reason,
                "cross_check": self.reference, **_second_page(self), **_as_printed(self)}


def _second_page(count: ShareCount) -> dict[str, int]:
    """The page of the treasury figure, said only when it is not the page of the ordinary one."""
    return {} if count.treasury_page is None else {"treasury_page": count.treasury_page}


def _as_printed(count: ShareCount) -> dict[str, Any]:
    """The scale and the figures as the page prints them, said only of a count that is not in units: an
    auditor reads them on the page."""
    scale, held = count.scale or "units", count.treasury_scale or count.scale or "units"
    if scale == held == "units":
        return {}
    figures = (("ordinary", count.ordinary, scale), ("treasury", count.treasury, held))
    shown = {"scale": scale,
             "printed": {name: format(Decimal(n) / SHARE_SCALES[s], "f") for name, n, s in figures}}
    return shown if held == scale else {**shown, "treasury_scale": held}


# digit groups joined by single separators (as normalised), never after a digit and one other character: not
# the tail of a number that a quotation cut, nor a piece of a token such as 2026-08-31 or 3·691·345
RUN = re.compile(r"(?<!\d)(?<!\d\D)\d+(?:[ ,.']\d+)*")
GLUED = re.compile(r"(\D)(\d+)")  # one character and a digit group, after a run
TWO_GROUPS = re.compile(r"\d{1,3}[.,]\d{3}")  # 3.691: thousands, or three decimals
# «Note 7 493,846», «at 31 562,702»: a number, one plain space and a figure grouped with a comma or a dot
NUMBERED = re.compile(r"\d+ (\d{1,3}([.,])\d{3}(?:\2\d{3})*)")
GROUPED = re.compile(r"\d{1,3}(?:[.,]\d{3})+")
PROOF = re.compile(rf"(?<![^\W\d_])(?<!-){RUN.pattern}")  # a run with no letter or hyphen glued before it


def _digits(run: str) -> str | None:
    """The digits of a run that reads as a whole number: plain digits, or a group of one to three digits
    and groups of exactly three, all joined by one kind of separator. Any other run (a decimal tail, mixed
    separators, a group of another size) reads as no whole number."""
    groups = re.split(r"[ ,.']", run)
    if len(groups) == 1:
        return run
    one_kind = len(set(re.findall(r"[ ,.']", run))) == 1
    if one_kind and len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:]):
        return "".join(groups)
    return None


@dataclass(frozen=True)
class _Stretch:
    """The words of a row between two gaps of at least ``JOIN_GAP_EM`` times the height of the shorter word
    at the gap: a column of a table, which a number never crosses whole. ``start`` is where its text starts
    in the text of the page. ``reach`` is that of its row: a gap shorter than it may still part the groups
    of one number drawn apart (justified prose, groups drawn one by one), so a number at the edge of the
    stretch is a piece if the stretch across such a gap goes on with it. It is the height of the row, or
    twice the narrowest gap between two words of the row when that is wider (a widely justified line)."""

    start: int
    text: str
    x0: float
    x1: float
    reach: float = 0.0


def _stretches(pdf: Path, page: int) -> list[list[_Stretch]]:
    """The stretches of each row, top to bottom: the words normalised one by one and joined by one space
    are the normalised text of the page, so a quotation matched in that text falls on them. A taller word
    elsewhere in the row (a heading) does not join a note to the figure beside it."""
    layout: list[list[_Stretch]] = []
    at = 0
    for row in pdf_text.rows(pdf, page):
        stretches: list[_Stretch] = []
        gaps: list[float] = []
        last = None
        for word in row.words:
            text = normalise_for_match(word.text)
            if not text:
                continue
            apart = True
            if last is not None:
                gap = word.x0 - last.x1
                gaps.append(gap)
                apart = gap >= pdf_text.JOIN_GAP_EM * min(word.y1 - word.y0, last.y1 - last.y0)
            if not apart:
                s = stretches[-1]
                stretches[-1] = _Stretch(s.start, f"{s.text} {text}", s.x0, max(s.x1, word.x1))
            else:
                stretches.append(_Stretch(at, text, word.x0, word.x1))
            at += len(text) + 1
            last = word
        if stretches:
            reach = max(row.height, 2 * min(gaps, default=0.0))
            layout.append([_Stretch(s.start, s.text, s.x0, s.x1, reach) for s in stretches])
    return layout


def _line(row: list[_Stretch], k: int) -> tuple[int, int]:
    """The first and last stretch of the line of stretch ``k``: the stretches its row joins to it by gaps
    shorter than the reach (every word of a widely justified line is a stretch, and they are one line)."""
    lo = hi = k
    while lo > 0 and row[lo].x0 - row[lo - 1].x1 < row[k].reach:
        lo -= 1
    while hi < len(row) - 1 and row[hi + 1].x0 - row[hi].x1 < row[k].reach:
        hi += 1
    return lo, hi


def _lines(row: list[_Stretch]) -> list[tuple[int, int]]:
    """The lines of a row, left to right, as ``_line`` gives them."""
    lines: list[tuple[int, int]] = []
    while not lines or lines[-1][1] < len(row) - 1:
        lines.append(_line(row, lines[-1][1] + 1 if lines else 0))
    return lines


def _onwards(layout: list[list[_Stretch]], n: int, step: int) -> list[list[_Stretch]]:
    """The rows below (``step`` 1) or above (-1) row ``n``, nearest first."""
    return layout[n + step::step] if n + step >= 0 else []


def _neighbours(layout: list[list[_Stretch]], n: int, k: int, step: int) -> list[_Stretch]:
    """The stretches that a number at the end (or the start) of stretch ``k`` of row ``n`` may go on in,
    below (``step`` 1) or above (-1). When the stretch ends (starts) its line: the first (last) stretch of
    each line beside that line (not beside the word: in a widely justified line every word is a stretch) in
    the nearest row that has one (another row may come between: a column whose lines do not line up, a
    note in the margin), and the first (last) stretch of the next (previous) row in reading order when it
    ends (starts) its row. In its own row, the next (previous) stretch when the gap to it is shorter than the
    reach of the row. A number broken over two lines goes on at the start of the next one."""
    row = layout[n]
    near: list[_Stretch] = []
    lo, hi = _line(row, k)
    if k == (hi if step > 0 else lo):
        for other in _onwards(layout, n, step):
            near = [other[a] if step > 0 else other[b] for a, b in _lines(other)
                    if other[a].x0 <= row[hi].x1 and row[lo].x0 <= other[b].x1]
            if near:
                break
    if 0 <= n + step < len(layout) and k == (len(row) - 1 if step > 0 else 0):
        near.append(layout[n + step][0] if step > 0 else layout[n + step][-1])
    if 0 <= k + step < len(row):
        left, right = (row[k], row[k + step]) if step > 0 else (row[k + step], row[k])
        if right.x0 - left.x1 < row[k].reach:
            near.append(row[k + step])
    return near


def _number(run: str) -> bool:
    return _digits(run) is not None


def _piece(run: re.Match[str], layout: list[list[_Stretch]], n: int, k: int) -> bool:
    """Whether the page glues the run to another digit by one character, or can go on with it into another
    number: with the group past the end of the quotation, or with the group that starts a stretch below or
    the next one in its row (ends one above, or the previous one) when the run ends (starts) its own
    (``_neighbours``). A lone group of one to three digits goes on as a number grouped with spaces (``3``
    and ``691``)."""
    stretch = layout[n][k]
    text = run.group()
    after = GLUED.match(stretch.text, run.end())
    if after and (after[1] != " " or _number(f"{text} {after[2]}")):
        return True
    if run.end() == len(stretch.text):
        for below in _neighbours(layout, n, k, 1):
            first = re.match(r"\d+", below.text)
            if first and _number(f"{text} {first[0]}"):
                return True
    if run.start() == 0:
        for above in _neighbours(layout, n, k, -1):
            last = re.search(r"\d+$", above.text)
            if last and _number(f"{last[0]} {text}"):
                return True
    return False


def _proven_marks(layout: list[list[_Stretch]]) -> set[str]:
    """The marks (comma, dot) the page groups thousands with: those it prints twice in one whole number."""
    return {mark for row in layout for s in row for run in PROOF.finditer(s.text) for mark in ",."
            if run.group().count(mark) >= 2 and _number(run.group())}


def page_marks(pdf: Path, page: int) -> set[str]:
    return _proven_marks(_stretches(pdf, page))


@lru_cache(maxsize=8)
def _document_marks(path: str, version: tuple[int, int, int]) -> frozenset[str]:
    """The marks some page of the document proves, read once per version of the file. Only a page with a
    word that may prove a mark not seen yet is read in full, and none once both are proven."""
    proven: set[str] = set()
    for page, words in pdf_text.words_by_page(Path(path)):
        if {found[1] for word in words for found in TWICE.finditer(word)} - proven:
            proven |= page_marks(Path(path), page)
        if proven == MARKS:
            break
    return frozenset(proven)


def document_marks(pdf: Path) -> frozenset[str]:
    stat = Path(pdf).stat()
    return _document_marks(str(pdf), (stat.st_ino, stat.st_mtime_ns, stat.st_size))


def marks_for(pdf: Path, page: int, reads: Callable[[Collection[str]], object]) -> Collection[str]:
    """The marks a page groups thousands with: those it proves, else the one the document proves, if it
    proves exactly one. ``reads(marks)`` is what the caller reads with those marks: the whole document is
    read only when the page proves none and what is read depends on it."""
    own = page_marks(pdf, page)
    if own or reads(frozenset()) == reads(MARKS):
        return own
    document = document_marks(pdf)
    return document if len(document) == 1 else frozenset()


def quoted_marks(pdf: Path, page: int, quotes: Sequence[str]) -> Collection[str]:
    """``marks_for`` the figures of the quotations of a page (``pagequote.figure_runs``)."""
    return marks_for(pdf, page, lambda marks: [list(figure_runs(fold(q), marks)) for q in quotes])


def _why_unproven(pdf: Path, page: int, found: Callable[[Collection[str]], bool]) -> str:
    """What to add to a refusal when the figure would be read if a mark that nobody proves here were
    proven (``found(marks)``): nothing when that is not the reason."""
    mark = next((m for m in MARK_NAMES if found({m})), None)
    if mark is None:
        return ""
    own = page_marks(pdf, page)
    if own:
        return f". Page {page} groups thousands with the {MARK_NAMES[min(own)]}, not with the " \
               f"{MARK_NAMES[mark]}"
    document = document_marks(pdf)
    if not document:
        return (f". The figure is not read because neither page {page} nor the rest of the document proves "
                f"that the {MARK_NAMES[mark]} groups thousands (a number that prints it twice, as in "
                f"1{mark}234{mark}567)")
    if len(document) > 1:
        return f". The figure is not read because page {page} proves no mark of thousands and the " \
               "document prints both"
    return f". The figure is not read because page {page} proves no mark of thousands and the document " \
           f"groups thousands with the {MARK_NAMES[min(document)]}"


def why_unproven(pdf: Path, page: int, printed: str, quotes: Sequence[str]) -> str:
    """``_why_unproven`` for a figure read with ``pagequote.printed_values``."""
    return _why_unproven(pdf, page, lambda marks: any(
        Decimal(printed) in printed_values(q, marks) for q in quotes))


def _why_count_unproven(pdf: Path, page: int, value: int, quotes: Sequence[str]) -> str:
    """``_why_unproven`` for a share count, read as ``quoted_figures`` reads."""
    layout = _stretches(pdf, page)
    return _why_unproven(pdf, page, lambda marks: value in _figures(layout, quotes, marks))


def _after_a_number(stretch: _Stretch, marks: Collection[str], lo: int, hi: int) -> Iterator[re.Match[str]]:
    """The figures of the stretch between ``lo`` and ``hi`` that follow the number of a note or of a day by
    one plain space, on a page that proves the figure's mark groups thousands: the space groups nothing."""
    for run in RUN.finditer(stretch.text):
        numbered = NUMBERED.fullmatch(run.group())
        if numbered and numbered[2] in marks:
            start = run.start() + numbered.start(1)
            if lo <= start and run.end() <= hi:
                figure = GROUPED.match(stretch.text, start, run.end())
                assert figure is not None
                yield figure


def quoted_figures(pdf: Path, page: int, quotes: Sequence[str]) -> set[int]:
    """The whole numbers a quotation prints, as the page prints them: inside the span of the page that a
    quotation matched, the maximal runs of digit groups joined by single separators (a space, a comma, a
    dot, an apostrophe) that read as a whole number (``_digits``). Any other character ends a run (a letter,
    a sign, a parenthesis, the punctuation after a figure), and so do the edge of the span, the end of a row
    and a gap between two columns (``_Stretch``). A run that the page can extend into another number is a
    piece and is not read (``_piece``): ``3 691 345`` is 3691345 and neither 3, 3691 nor 345, wherever the
    quotation or the line ends, and a ``345`` that the page prints elsewhere (a page number) is not the
    ``345`` of the quotation. Two groups joined by a comma or a dot (``3.691``) may be three decimals, and
    read only on a page that prints that mark twice in one whole number. A figure that a quotation joins to
    another by one plain space (``note 7 691 345``) is one run, and reads as that or as nothing; but a number
    and a figure grouped with a proven comma or dot (``note 7 493,846``) read as the figure."""
    layout = _stretches(pdf, page)
    marks = marks_for(pdf, page, lambda marks: _figures(layout, quotes, marks))
    return _figures(layout, quotes, marks)


def _figures(layout: list[list[_Stretch]], quotes: Sequence[str], marks: Collection[str]) -> set[int]:
    haystack = " ".join(s.text for row in layout for s in row)
    found: set[int] = set()
    for quote in quotes:
        for matched in _whole_words(normalise_for_match(quote)).finditer(haystack):
            for n, row in enumerate(layout):
                for k, stretch in enumerate(row):
                    lo = max(matched.start(), stretch.start) - stretch.start
                    hi = min(matched.end(), stretch.start + len(stretch.text)) - stretch.start
                    runs = RUN.finditer(stretch.text, lo, hi)  # none when hi <= lo
                    for run in (*runs, *_after_a_number(stretch, marks, lo, hi)):
                        digits = _digits(run.group())
                        if digits is None or str(int(digits)) != digits or _piece(run, layout, n, k):
                            continue
                        if TWO_GROUPS.fullmatch(run.group()) and run.group()[-4] not in marks:
                            continue
                        found.add(int(digits))
    return found


def latest_year(facts: Sequence[Fact]) -> tuple[int, str] | None:
    """The latest fiscal year some filing reports, and its period end."""
    known = [f for f in facts if f.value is not None]
    if not known:
        return None
    year = max(f.fiscal_year for f in known)
    return year, max(f.period_end for f in known if f.fiscal_year == year)


def _shown(ratio: Decimal) -> str:
    """The ratio to three decimals, rounded away from 1 when the usual rounding would land inside the
    tolerance: a refusal never shows a ratio that is within it."""
    shown = ratio.quantize(Decimal("0.001"))
    if abs(shown - 1) <= TOLERANCE:
        shown = ratio.quantize(Decimal("0.001"), rounding=ROUND_UP if ratio > 1 else ROUND_DOWN)
    return format(shown, "f")


# The third base of the cross-check, a measure ``valor printed-measure`` recorded
DILUTED_BASIS = "printed:diluted_shares"
WAY_OUT = ("; of a property company, record diluted_shares of {year} first (valor printed-measure "
           "<company> --measure diluted_shares --fiscal-year {year})")


def _recorded_diluted(store: Store, company_id: str, fiscal_year: int) -> Decimal | None:
    row = store.conn.execute(
        "SELECT value FROM printed_measure WHERE company_id = ? AND measure = 'diluted_shares' "
        "AND fiscal_year = ? AND removed_at IS NULL", (company_id, fiscal_year)).fetchone()
    return None if row is None else Decimal(row["value"])


def _eps_bounds_the_average(eps: Decimal) -> bool:
    """Whether half a unit of the last printed digit of the EPS is at most ``EPS_PRECISION`` of it: the
    profit over a rounded EPS is only as exact as that."""
    half = Decimal(1).scaleb(eps.as_tuple().exponent) / 2
    return half <= abs(eps) * EPS_PRECISION


def cross_check(facts: Sequence[Fact], fiscal_year: int, outstanding: int,
                diluted: Decimal | None = None, way_out: bool = False) -> dict[str, Any]:
    """The count against the average shares of ``fiscal_year``: the tagged ones, the net profit over the
    basic EPS, and, where the tags give neither, the ``diluted`` shares recorded from the report (a property
    company tags no average). ``way_out``: a refusal for lack of a base says that they can be recorded."""
    got = {f.line_item: f.value for f in facts if f.fiscal_year == fiscal_year and f.value is not None
           and f.line_item in ("shares_basic", "net_profit_attrib", "eps_basic")}
    profit, eps = got.get("net_profit_attrib"), got.get("eps_basic")
    short = profit is not None and bool(eps) and not _eps_bounds_the_average(eps)
    if got.get("shares_basic"):
        reference, basis = got["shares_basic"], "shares_basic"
    elif profit is not None and eps and not short:
        reference, basis = profit / eps, "net_profit_attrib/eps_basic"
    elif diluted is not None:
        reference, basis = diluted, DILUTED_BASIS
    elif short:
        raise ShareCountError("share_count_not_cross_checked",
                              f"the basic EPS of fiscal {fiscal_year} ({eps}) is printed with too few digits "
                              "to give the average shares: the count cannot be checked"
                              + (WAY_OUT.format(year=fiscal_year) if way_out else ""))
    else:
        raise ShareCountError("share_count_not_cross_checked",
                              f"fiscal {fiscal_year} has no weighted average shares and no net profit with "
                              "a basic EPS: the count cannot be checked"
                              + (WAY_OUT.format(year=fiscal_year) if way_out else ""))
    if reference <= 0:
        raise ShareCountError("share_count_not_cross_checked",
                              f"the {basis} of fiscal {fiscal_year} is not positive: the count cannot be "
                              "checked")
    ratio = Decimal(outstanding) / reference
    entry = {"fiscal_year": fiscal_year, "basis": basis,
             "reference": format(reference.quantize(Decimal(1)), "f"),
             "ratio": format(ratio.quantize(Decimal("0.001")), "f"), "tolerance": format(TOLERANCE, "f")}
    if abs(ratio - 1) > TOLERANCE:
        raise ShareCountError("share_count_cross_check",
                              f"{outstanding} shares outstanding against {entry['reference']} ({basis}, "
                              f"fiscal {fiscal_year}): ratio {_shown(ratio)}, tolerance {TOLERANCE}")
    return entry


def _units(figure: str, scale: str, option: str) -> int:
    """A figure as typed, in shares: a whole number of them; with no decimal point in units."""
    fits = figure.isascii() and len(figure) <= 18 and FIGURE.fullmatch(figure)
    if not fits or (scale == "units" and "." in figure):
        raise ShareCountError("usage", f"{option} {figure!r} is not a whole number of shares: ASCII digits "
                                       "only, no separators; a decimal point only with --scale")
    with localcontext(Context(prec=len(figure) + 20)):
        units = Decimal(figure) * SHARE_SCALES[scale]
    if units != units.to_integral_value():
        raise ShareCountError("usage", f"{option} {figure} {scale} is not a whole number of shares")
    return int(units)


def _printed_so(pdf: Path, page: int, quotes: Sequence[str], value: int, scale: str,
                option: str = "--scale") -> str:
    """What to add when the figure is refused and the quotations print it in a larger scale."""
    for name in list(SHARE_SCALES)[1:]:
        step = int(SHARE_SCALES[name])
        if scale == "units" and value % step == 0 and value // step in _read_figures(pdf, page, quotes):
            return (f". The quotation prints {value // step}: if the report states its shares in {name}, "
                    f"type the figure as printed ({value // step}) and give {option} {name}")
    return ""


def _check_cover(cover: Mapping[str, Any], as_of: str, outstanding: int, figures: Sequence[str],
                 scales: Sequence[str]) -> None:
    """A count rounded to thousands or millions against the exact one of a filing's cover, of the same date:
    each figure that is not zero is rounded to half a unit of its last printed digit."""
    if set(scales) == {"units"} or cover.get("status") != "ok" or cover.get("as_of") != as_of:
        return
    rounding = sum((Decimal(1).scaleb(Decimal(f).as_tuple().exponent) * SHARE_SCALES[s] / 2
                    for f, s in zip(figures, scales, strict=True) if Decimal(f)), Decimal(0))
    if abs(outstanding - Decimal(cover["shares"])) > rounding:
        raise ShareCountError("share_count_cover_mismatch",
                              f"{outstanding} shares outstanding against {cover['shares']} on the cover of "
                              f"the filing, of the same date ({as_of}): they differ by more than the "
                              f"rounding of the scales given ({rounding}). Check the figures and the scales")


def _check_form(page: int, treasury_page: int | None, ordinary: int, treasury: int, quotes: Sequence[str],
                reason: str) -> None:
    if not 1 <= len(quotes) <= MAX_QUOTES:
        raise ShareCountError("usage", f"give from 1 to {MAX_QUOTES} quotations (--quote), not {len(quotes)}")
    for quote in quotes:
        if ELLIPSIS.search(quote):
            raise ShareCountError("usage", "a quotation of a share count is whole: no ellipsis")
        if sum(1 for w in quote.split() if re.search(r"[^\W\d_]", w)) < MIN_QUOTE_WORDS:
            raise ShareCountError("usage", f"each quotation needs at least {MIN_QUOTE_WORDS} words, not only "
                                           f"numbers: {quote!r}")
    if min(page, page if treasury_page is None else treasury_page) < 1 or ordinary <= 0 \
            or not 0 <= treasury < ordinary:
        raise ShareCountError("usage", "the page is 1 or more, the ordinary shares more than 0 and the "
                                       "treasury shares from 0 to fewer than the ordinary ones")
    if not reason.strip():
        raise ShareCountError("usage", "a share count needs a justification (--reason)")


def _check_date(as_of: str, today: date, latest: tuple[int, str] | None) -> None:
    try:
        when = date.fromisoformat(as_of)
        canonical = when.isoformat() == as_of  # exactly YYYY-MM-DD: not 20260101, not 2026-W01-1
    except ValueError:
        canonical = False
    if not canonical:
        raise ShareCountError("usage", f"--as-of is a date, YYYY-MM-DD, not {as_of!r}")
    if when > today:
        raise ShareCountError("share_count_future", f"the count is dated {as_of}, after today ({today})")
    if latest is not None and when < date.fromisoformat(latest[1]):
        raise ShareCountError("share_count_older_than_annual",
                              f"the count is dated {as_of}, before the close of fiscal {latest[0]} "
                              f"({latest[1]}): read the count of that report")


def _check_page(pdf: Path, page: int, treasury_page: int | None, quotes: Sequence[str],
                typed: tuple[str, str], scales: tuple[str, str]) -> None:
    """Every quotation is on the page of one of the two figures, and each figure is printed by a quotation
    of its own page."""
    treasury_page = page if treasury_page is None else treasury_page
    pages = dict.fromkeys((page, treasury_page))  # the two of them, or the one
    for number in pages:
        if not pdf_text.has_text_layer(pdf, number):
            raise ShareCountError("share_count_no_text_layer", f"page {number} of {pdf.name} has no text "
                                  "layer: a scanned page cannot back a count")
    held: dict[int, list[str]] = {number: [] for number in pages}
    stored = {number: pdf_text.stored_text(pdf, number) for number in pages}  # as ``printed-measure``
    where = " nor ".join(f"page {number}" for number in pages)
    for quote in quotes:
        found = [n for n, text in stored.items() if on_page(quote, text)]
        if not found:
            said = f"on neither {where}" if len(pages) > 1 else f"not on {where}"
            raise ShareCountError("share_count_quote_not_on_page", f"{quote!r} is {said} of {pdf.name}: "
                                  f"{pdf_text.quote_as_printed(pdf, *pages)}")
        for number in found:
            held[number].append(quote)
    figures = {number: _read_figures(pdf, number, held[number]) for number in pages}
    for what, figure, number, scale, option in (("ordinary", typed[0], page, scales[0], "--scale"),
                                                ("treasury", typed[1], treasury_page, scales[1],
                                                 "--treasury-scale")):
        if "." in figure:  # with a scale: read as ``printed-measure`` reads a figure
            _check_decimal(pdf, number, held[number], what, figure)
        elif (value := int(figure)) not in figures[number]:
            why = _why_count_unproven(pdf, number, value, held[number]) \
                + _printed_so(pdf, number, held[number], value, scale, option)
            raise ShareCountError("share_count_number_not_quoted",
                                  f"the {what} shares ({value}), read on page {number}, are not printed in "
                                  "any quotation as a whole figure that no figure beside, above or below "
                                  f"carries on: quote a sentence of the text that gives them{why}")


def _read_figures(pdf: Path, page: int, quotes: Sequence[str]) -> set[int]:
    """The whole numbers of the quotations: ``quoted_figures``, by the rows of the page. A quotation the rows
    read side by side do not hold (it wraps in one column of two) is read as ``printed-measure`` reads it,
    when it cuts no figure."""
    found = quoted_figures(pdf, page, quotes)
    rows = normalise_for_match(pdf_text.page_text(pdf, page))
    for quote in quotes:
        if occurs([normalise_for_match(quote)], rows):
            continue
        try:
            check_on_page(pdf, page, [quote], "a share count")
        except PageQuoteError:
            continue
        marks = quoted_marks(pdf, page, [quote])
        found |= {int(v) for v in printed_values(quote, marks) if v == int(v)}
    return found


def _check_decimal(pdf: Path, page: int, quotes: Sequence[str], what: str, figure: str) -> None:
    try:
        check_on_page(pdf, page, quotes, "a share count")
        check_quoted(figure, quotes, page, quoted_marks(pdf, page, quotes),
                     lambda: why_unproven(pdf, page, figure, quotes))
    except PageQuoteError as exc:
        raise ShareCountError("share_count_number_not_quoted", f"the {what} shares: {exc}") from exc


def _stored_document(store: Store, digest: str, address: str | None, published: str | None,
                     own: set[str]) -> bool:
    """Whether the PDF has a document in the store that stays as it is. Another company's is an error (as
    ``pdf-import`` refuses it); one of ours with another address or date is an error, never overwritten."""
    row = store.conn.execute("SELECT company_id, filed, detail FROM document WHERE url = ?",
                             (f"pdf:{digest}",)).fetchone()
    if row is None:
        return False
    if row["company_id"] not in own:
        raise ShareCountError("share_count_pdf_of_another_company",
                              f"this PDF (sha256 {digest}) is a document of {row['company_id']} already, "
                              "not of this company or its cross-check")
    stored = json.loads(row["detail"]).get("url")
    said = []  # what disagrees: the address, and the date only when one was given
    if stored != address:
        shown = redact_url_secrets(stored, allow=BENIGN_PARAMETERS) if stored else None
        said.append((f"the address {shown!r}, not {address!r}" if stored else
                     f"no address (not {address!r})", stored is None))
    if published is not None and row["filed"] != published:
        said.append((f"the date {row['filed']!r}, not {published!r}" if row["filed"] else
                     f"no date (not {published!r})", row["filed"] is None))
    if said:
        way = "leave out --url" if any(empty for _, empty in said) else "give those, or leave out --url"
        raise ShareCountError("share_count_document_conflict",
                              "this PDF is stored already with " + " and ".join(t for t, _ in said)
                              + f": {way}")
    return True


def _document(pdf: Path, digest: str, company_id: str, url: str, published: str | None,
              folder: Path | None, today: date) -> Document:
    """The row ``pdf-import`` would write for this PDF: its copy and its text layer in ``folder``, the
    address in its detail, the publication date as ``filed``."""
    from valor.pdf.importer import _keep, _text_layer
    from valor.runfile import write_text

    if folder is None:
        raise ShareCountError("share_count_no_folder",
                              "a PDF stored with its address needs the store's folder")
    try:
        kept = _keep(pdf, folder, digest)
        layer, pages = _text_layer(kept)
    except (pdf_text.TextError, OSError) as exc:
        raise ShareCountError("share_count_pdf_unreadable",
                              f"{pdf.name}: its text cannot be stored: {exc}") from exc
    text_path = folder / f"{digest}.txt"
    write_text(text_path, layer)
    return Document(f"pdf:{digest}", company_id, "pdf_report", str(kept), str(text_path), digest,
                    today.isoformat(), accession=digest, filed=published,
                    detail={"file": pdf.name, "pages": pages, "url": url})


def _other_scale(facts: Sequence[Fact], fiscal_year: int, typed: tuple[str, str],
                 scales: tuple[str, str], diluted: Decimal | None) -> str:
    """What to add to a failed cross-check when the figures typed would agree under other scales: one for
    both first."""
    pairs = sorted(((a, b) for a in SHARE_SCALES for b in SHARE_SCALES), key=lambda p: p[0] != p[1])
    for first, second in pairs:
        if (first, second) == scales:
            continue
        shares = Decimal(typed[0]) * SHARE_SCALES[first] - Decimal(typed[1]) * SHARE_SCALES[second]
        try:
            cross_check(facts, fiscal_year, int(shares), diluted)
        except ShareCountError:
            continue
        both = first if first == second else f"{first} and {second}"
        options = f"--scale {first}" + ("" if first == second else f" --treasury-scale {second}")
        return (f". The figures typed, read in {both}, are what the accounts tag: if the report states "
                f"them so, give {options}")
    return ""


def add_share_count(store: Store, *, company_id: str, pdf: Path, page: int, ordinary: int | str,
                    treasury: int | str,
                    as_of: str, quotes: Sequence[str], reason: str, facts: Sequence[Fact], today: date,
                    now: datetime | None = None, url: str | None = None, published: str | None = None,
                    folder: Path | None = None, own_companies: Sequence[str] = (),
                    report: dict[str, str] | None = None,
                    treasury_page: int | None = None, scale: str | None = None,
                    treasury_scale: str | None = None, cover: Mapping[str, Any] | None = None) -> ShareCount:
    """Record a count after every check above; nothing is written if one fails. With ``url`` (and
    ``folder``, the store's PDF folder) the PDF is also stored as a ``pdf_report`` document with its
    address, its publication date and its text, as ``pdf-import`` stores one (spec: every document cited
    is stored with its URL, fetch date and normalised text). A document of that PDF stored before is kept
    (``report["document"] = "already stored"``) when it is of this company or of ``own_companies`` (its
    cross-check) and agrees with the address and date given; another company's, or one that disagrees, is
    refused."""
    treasury_page = None if treasury_page == page else treasury_page
    scale = scale or "units"
    held_scale = treasury_scale or scale
    for option, name in (("--scale", scale), ("--treasury-scale", held_scale)):
        if name not in SHARE_SCALES:
            raise ShareCountError("usage", f"{option} is one of {', '.join(SHARE_SCALES)}, not {name!r}")
    scales = (scale, held_scale)
    typed = (str(ordinary), str(treasury))
    ordinary, treasury = _units(typed[0], scale, "--ordinary"), _units(typed[1], held_scale, "--treasury")
    if treasury_scale is None and scale != "units" and treasury >= ordinary > 0:
        raise ShareCountError("usage", f"the treasury shares read in {scale} are not fewer than the ordinary "
                                       "shares: if the report states them in another scale, give "
                                       "--treasury-scale")
    _check_form(page, treasury_page, ordinary, treasury, quotes, reason)
    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise ShareCountError("share_count_unknown_company", f"no company {company_id!r} in the store")
    latest = latest_year(facts)
    _check_date(as_of, today, latest)
    _check_page(pdf, page, treasury_page, quotes, typed, scales)
    if latest is None:
        raise ShareCountError("share_count_not_cross_checked", "no fiscal year is stored for this company")
    company = store.company(company_id)
    assert company is not None
    # no auditor is asked about the diluted shares of an ordinary company: not a base of its cross-check
    lets = kind_spec(kind_in(company).kind).diluted_shares
    diluted = _recorded_diluted(store, company_id, latest[0]) if lets else None
    try:
        reference = cross_check(facts, latest[0], ordinary - treasury, diluted, way_out=lets)
    except ShareCountError as exc:
        if exc.code != "share_count_cross_check":
            raise
        said = _other_scale(facts, latest[0], typed, scales, diluted)
        raise ShareCountError(exc.code, f"{exc}{said}") from exc
    _check_cover(cover or {}, as_of, ordinary - treasury, typed, scales)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    digest = sha256_file(pdf)
    address = redact_url_secrets(url, allow=BENIGN_PARAMETERS) if url else None
    kept = _stored_document(store, digest, address, published, {company_id, *own_companies}) if url else None
    document = _document(pdf, digest, company_id, address, published, folder, today) \
        if address and not kept else None
    try:
        with store.atomic() as db:
            if document is not None:
                store.upsert_document(document)
            cur = db.execute(
                """INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path,
                       pdf_page, treasury_page, quotes, reason, reference, created_at, scale,
                       treasury_scale)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (company_id, ordinary, treasury, as_of, digest, str(pdf.resolve()), page, treasury_page,
                 json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False), reason.strip(),
                 json.dumps(reference, sort_keys=True), stamp, None if scale == "units" else scale,
                 None if held_scale == scale else held_scale))
    except sqlite3.IntegrityError as exc:
        raise ShareCountError("share_count_exists", "there is already a share count in force for this "
                                                    "company: remove it first (`valor share-count remove "
                                                    "<id>`)") from exc
    assert cur.lastrowid is not None
    if report is not None and url:
        report["document"] = "already stored" if kept else "stored"
    return get_share_count(store, cur.lastrowid)


def _row(row: sqlite3.Row) -> ShareCount:
    data = dict(row)
    return ShareCount(**{**data, "quotes": tuple(json.loads(data["quotes"])),
                         "reference": json.loads(data["reference"])})


def get_share_count(store: Store, count_id: int) -> ShareCount:
    row = store.conn.execute("SELECT * FROM share_count WHERE id = ?", (count_id,)).fetchone()
    if row is None:
        raise ShareCountError("share_count_not_found", f"no share count with id {count_id}")
    return _row(row)


def remove_share_count(store: Store, count_id: int, *, now: datetime | None = None) -> ShareCount:
    current = get_share_count(store, count_id)
    if not current.active:
        raise ShareCountError("share_count_not_found", f"share count {count_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE share_count SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                   (stamp, count_id))
    return get_share_count(store, count_id)


def share_counts_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[ShareCount]:
    sql = "SELECT * FROM share_count WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(sql + " ORDER BY id", (company_id,))]


def active_share_count(store: Store, company_id: str) -> ShareCount | None:
    found = share_counts_for(store, company_id)
    return found[0] if found else None


def with_share_count(company: Company, count: ShareCount | None, latest_end: str | None) -> Company:
    """The company with its official count in ``detail.official_count``; a count dated before the close of
    the latest fiscal year is kept but not used (``older_than_annual``)."""
    if count is None:
        return company
    status = "ok" if latest_end is None or count.as_of >= latest_end else "older_than_annual"
    official = {"status": status, "shares": str(count.outstanding), "as_of": count.as_of,
                "source": "annual_report_pdf", "pdf_sha256": count.pdf_sha256, "pdf_page": count.pdf_page,
                "share_count_id": count.id, "cross_check": count.reference, **_second_page(count)}
    return replace(company, detail={**(company.detail or {}), "official_count": official})
