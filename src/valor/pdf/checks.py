"""Checks 0b and 0 on a PDF candidate: consolidated statements and the text lookup (Plan 6, Task 7).

``Verdict`` is shared with the identity checks of Task 8, so it lands first; Task 7 adds the checks.
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date
from decimal import Decimal
from importlib import resources
from pathlib import Path
from typing import TYPE_CHECKING

from valor.documents import normalise_for_match
from valor.model import Flag
from valor.pdf import labels, printed, text
from valor.pdf.candidates import DAYS_PER_MONTH, Candidate, ReportHeader

if TYPE_CHECKING:  # identities imports Verdict from here, so it is imported where it is used
    from valor.chart import Chart
    from valor.chart import Mapping as ChartMapping
    from valor.pdf.identities import Reading

HEADING_ROWS = 12  # the heading of a page: its first rows of text
# a figure is in a column when it ends at most this far left of the heading's right edge, or this far right
# of it: a subtotal's sub-column ends 30 to 33 pt right of its heading (Diageo)
COLUMN_LEFT_PT = 24
COLUMN_RIGHT_PT = 36
# a group of words that starts right of both headings and ends this far right of them runs on past any
# heading of those columns, even a centred one: it is prose of the next text column, not a heading
PROSE_PAST_PT = 2 * COLUMN_RIGHT_PT
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")


@dataclass(frozen=True)
class Verdict:
    ok: bool
    check: str
    why: str | None
    detail: dict  # compared like the other fields; a Verdict is therefore not hashable


HYPHENS = re.compile("[-\u2010-\u2015\u2212\u00ad]+")  # a hyphen or a dash is a space: "non-consolidated"


def _fold(value: str) -> str:
    """Case, accents and hyphens gone: ``Consolidé`` is ``CONSOLIDE``, ``Non-consolidated`` two words."""
    decomposed = unicodedata.normalize("NFKD", normalise_for_match(value))
    plain = "".join(ch for ch in decomposed if not unicodedata.combining(ch))
    return re.sub(r"\s+", " ", HYPHENS.sub(" ", plain)).strip()


def _markers(language: str) -> tuple[list[re.Pattern], list[re.Pattern], list[re.Pattern]]:
    with resources.files("valor").joinpath("data/pdf_markers.toml").open("rb") as handle:
        table = tomllib.load(handle)
    consolidated, single, combined = [], [], []
    for code in dict.fromkeys((language, "en")):
        for target, key in ((consolidated, "consolidated"), (single, "single"), (combined, "combined")):
            for word in table.get(code, {}).get(key, []):
                target.append(re.compile(rf"(?<!\w){re.escape(_fold(word))}(?!\w)"))
    return consolidated, single, combined


NOTE_REF = re.compile(r"\s+\(?(?:note\s+)?\d{1,2}[a-z]?(?:\s*[,/\-\u2013]\s*\d{1,2}[a-z]?)*\)?$")
# The other forms a note column prints: «18-a», «18.a», «18 a)», «12 and 14», «Nota 18-a». They are asked only
# where no row reads with ``NOTE_REF``. A letter a space apart needs its bracket: «12 m» is a term.
_NOTE = r"\d{1,2}(?:[.\-\u2013]?[a-z]|\s[a-z]\))?"
_NOTE_JOIN = r"(?:\s*[,/\-\u2013]\s*|\s+(?:and|y|e|et|und|&)\s+)"
NOTE_FORMS = re.compile(rf"\s+\(?(?:(?:notes?|notas?)\s+)?{_NOTE}(?:{_NOTE_JOIN}{_NOTE})*\)?$")
# the label of a row stops at the last of several notes, which reads as a figure: «12 and», «12,»
NOTE_OPEN = re.compile(r"\d(?:[a-z]|\s[a-z]\))?(?:\s*,|\s+(?:and|y|e|et|und|&))$")


# A number with one of these letters is a term («30-d», «12-m») unless «Note» is printed before it; with a
# hyphen it is a note too where the statement prints a note of another letter («18-a» beside «18-d»).
_UNIT_LETTERS = "dwmqyk"
_LETTERED = re.compile(r"\d(?:([.\-\u2013])?([a-z])(?![a-z])|\s([a-z])\))")
_HYPHEN_NOTE = re.compile(rf"\d[\-\u2013](?![{_UNIT_LETTERS}])[a-z](?![a-z])")
_NAMED = re.compile(r"\bnot(?:es?|as?)\b")
# A number after «days», «months» or «years» counts them («months 12-a»), unless the period is already said
# («within one year 18-a», «for the year 12», «after five years 14»).
_PERIOD = (r"(?:days?|weeks?|months?|quarters?|years?|días?|semanas?|mes(?:es)?|años?|"
           r"jours?|semaines?|mois|ans?|années?|tage?n?|monat(?:e|en)?|jahr(?:e|en)?)")
_NUMBER = (r"(?:\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
           r"fifteen|eighteen|twenty|thirty|sixty|ninety|un[ae]?|uno|dos|tres|cuatro|cinco|seis|siete|ocho|"
           r"nueve|diez|doce|quince|veinte|treinta|deux|trois|quatre|cinq|sept|huit|neuf|dix|douze|quinze|"
           r"vingt|trente|ein(?:e|em|er|en|es)?|zwei|drei|vier|fünf|sechs|sieben|acht|neun|zehn|zwölf)")
_ARTICLE = r"(?:the|el|del|la|le|les|los|las|der|die|das|des)"
UNSAID = re.compile(rf"(?<!\w){_PERIOD}$")
SAID = re.compile(rf"(?<!\w)(?:(?:{_NUMBER}[\s\-]|{_ARTICLE}\s+(?:(?:financial|fiscal)\s+)?){_PERIOD}|"
                  r"l['’]ann?ée)$")
# What follows a label and makes the row a term of it, when it is no note: «30-d», «over 90 days», «due
# within one year»
_TERM_TAIL = re.compile(
    r"^[\s,:(\-\u2013<>≤≥+]*(?:(?:over|within|under|after|before|up to|less than|more than|due|in|of|from|"
    rf"a|de|en|más|menos|hasta|{_PERIOD})\s+)*(?:[<>≤≥]\s*)?(?:\d|{_NUMBER}[\s\-]{_PERIOD})")


def _term(before: str) -> bool:
    """Whether the number printed after ``before`` counts a period."""
    return UNSAID.search(before) is not None and SAID.search(before) is None


def _is_note(before: str, tail: str, lettered: bool) -> bool:
    """Whether ``tail``, read by ``NOTE_FORMS`` after ``before``, is a note reference; ``lettered``: the
    statement prints a note with a hyphen and a letter that is no unit."""
    if _NAMED.search(tail):
        return True
    for mark, letter, apart in _LETTERED.findall(tail):
        if (letter or apart) in _UNIT_LETTERS and not (lettered and mark in ("-", "\u2013")):
            return False
    return not _term(before)


def _lettered(rows: list, header: ReportHeader) -> bool:
    """Whether a row of ``rows`` carries a note with a hyphen and a letter that is no unit."""
    for row in rows:
        value = normalise_for_match(_with_last_note(row, header))
        found = NOTE_FORMS.search(value)
        if found and _HYPHEN_NOTE.search(found[0]) and not _term(value[:found.start()]):
            return True
    return False


def _heading(rows: list, header: ReportHeader) -> str | None:
    """``consolidated``, ``single``, ``None`` (no marker) or ``no_layer`` for the first rows of a page."""
    if sum(len(row.words) for row in rows) < text.MIN_WORDS:
        return "no_layer"
    heading = _fold(" ".join(row.text for row in rows[:HEADING_ROWS]))
    consolidated, single, combined = _markers(header.language)
    if any(pattern.search(heading) for pattern in single):
        return "single"
    if any(pattern.search(heading) for pattern in consolidated):
        return "consolidated"
    if header.carve_out and any(pattern.search(heading) for pattern in combined):
        return "consolidated"  # the combined statements of a declared carve-out stand for the group's
    return None


def consolidated(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    """Check 0b: the cited page, or the page where its statement starts, says it is the group's."""
    try:
        return _consolidated(pdf, header, candidate)
    except text.TextError as exc:
        return Verdict(False, "0b", exc.code, {"page": candidate.page, "reason": str(exc)})


def _consolidated(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    pages = header.statements.get(candidate.statement)
    start = pages.pdf_page if pages else None
    detail = {"page": candidate.page, "statement_page": start, "inherited_from": None}

    def refuse(why: str, code: str = "not_consolidated") -> Verdict:
        return Verdict(False, "0b", code, {**detail, "reason": why})

    own = _heading(text.rows(pdf, candidate.page), header)
    detail["marker"] = own
    if own == "no_layer":
        return refuse("the cited page has no text layer: its heading is unknown", "no_text_layer")
    if own == "single":
        return refuse("the page heading names the parent or the entity alone")
    if own == "consolidated":
        return Verdict(True, "0b", None, detail)
    if start is None or candidate.page <= start:
        return refuse("the page heading carries no marker and no statement starts above it")
    for page in range(start, candidate.page):
        marker = _heading(text.rows(pdf, page), header)
        if marker == "no_layer":
            return refuse(f"page {page}, between the statement and the cited page, has no text layer",
                          "no_text_layer")
        if marker == "single":
            return refuse(f"page {page}, between the statement and the cited page, names the parent alone")
        if page == start and marker is None:
            return refuse("the page where the statement starts carries no marker")
    detail["inherited_from"] = start
    return Verdict(True, "0b", None, detail)


def statement_pages(header: ReportHeader, candidate: Candidate) -> Verdict:
    """The cited page is one of the pages of the statement the candidate names (Task 18a, fix round 1).

    The candidates file says on which PDF page each statement starts, never where it ends: a statement runs
    from its start to the page before the next start of another statement, and the last one to the end of
    the report. The notes are bounded the same way: from their first page on, so a note row cited on a
    statement's page is refused (a line printed on the face of a statement is read as that statement's).
    Two statements that start on one page share it, and neither bounds the other. The statement a row names
    picks its line (``labels.lookup`` keys on it), so a row of the balance sheet that says ``income`` would
    be read as an income line: this is the check that stops it, whatever heading the page carries."""
    first = header.statements[candidate.statement].pdf_page
    later = [p.pdf_page for p in header.statements.values() if p.pdf_page > first]
    last = min(later) - 1 if later else None
    detail = {"page": candidate.page, "statement": candidate.statement, "first": first, "last": last}
    if first <= candidate.page and (last is None or candidate.page <= last):
        return Verdict(True, "pages", None, detail)
    span = f"{first} on" if last is None else f"{first} to {last}"
    why = (f"the cited page {candidate.page} is not a page of the {candidate.statement} (PDF pages {span}, "
           "from where it starts to where the next one does)")
    return Verdict(False, "pages", "outside_statement", {**detail, "reason": why})


def statement_proven(header: ReportHeader, candidate: Candidate) -> Verdict:
    """The cited page proves the statement the candidate names (Task 18a, fix round 2): it is the page where
    that statement starts, no other declared statement starts on it, and a later one starts after it.

    Asked only of a label whose line depends on the statement (``LabelTable.by_statement``). The declared
    starts close a statement's span on both sides only at its own first page. Any later page of the span may
    hold a statement the file does not declare (a statement of changes in equity, the notes when they are
    not declared), and a span with no later start runs open to the end of the report. A page where two
    statements start is a spread of both. None of these proves the statement."""
    first = header.statements[candidate.statement].pdf_page
    sharing = sorted(n for n, p in header.statements.items() if p.pdf_page == candidate.page)
    later = [p.pdf_page for p in header.statements.values() if p.pdf_page > first]
    detail = {"page": candidate.page, "statement": candidate.statement, "first": first,
              "next": min(later) if later else None}
    if candidate.page != first:
        why = (f"page {candidate.page} is not where the {candidate.statement} starts (page {first}): an "
               "undeclared statement may begin before it")
    elif len(sharing) > 1:
        why = f"page {candidate.page} is where {' and '.join(sharing)} start: a spread of both"
    elif not later:
        why = (f"no statement starts after the {candidate.statement} (page {first}): its span runs open "
               "to the end of the report")
    else:
        return Verdict(True, "pages", None, detail)
    reason = (f"the label maps to a different line on each statement, and the {candidate.statement} is not "
              f"proven: {why}")
    return Verdict(False, "pages", "statement_unproven", {**detail, "reason": reason})


def _years(word: str) -> list[int]:
    return [int(year) for year in YEAR.findall(word)]


# ---- the year end a page prints in full (final re-review, the one-year shift) ------------------------
# For a period_end in January to March the years a page prints do not tell the two conventions apart: the
# year to 31 January 2019 is «2018» at Inditex and «2019» in a March close's report, and check 0 accepts
# either year (the fiscal year or the year of period_end). A header with every date a year off passed it.
SHIFT_MONTHS = (1, 2, 3)
_MONTHS = ("january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
           "november", "december")
MONTH_NUMBER = {**{m: n for n, m in enumerate(_MONTHS, 1)}, **{m[:3]: n for n, m in enumerate(_MONTHS, 1)},
                "sept": 9}
_Y = r"((?:19|20)\d{2})"
FULL_DATES = (  # «31 January 2019», «31 Jan 2019»; «January 31, 2019»; «31/01/2019», «31.01.2019»; ISO
    (re.compile(rf"(?<![\w/.])(\d{{1,2}})\s+([A-Za-z]{{3,9}})\.?,?\s+{_Y}(?!\d)"), "dmy"),
    (re.compile(rf"(?<![\w/.])([A-Za-z]{{3,9}})\.?\s+(\d{{1,2}}),?\s+{_Y}(?!\d)"), "mdy"),
    (re.compile(rf"(?<![\w/.])(\d{{1,2}})([/.])(\d{{1,2}})\2{_Y}(?!\d)"), "num"),
    (re.compile(rf"(?<![\w/.-]){_Y}-(\d{{2}})-(\d{{2}})(?![\d-])"), "iso"),
)


def printed_dates(words: str) -> set[date]:
    """The full dates (day, month and year) a text prints, in the common English and numeric formats; a
    numeric date is read day first (31/01/2019)."""
    out: set[date] = set()
    for pattern, kind in FULL_DATES:
        for m in pattern.finditer(words):
            try:
                if kind == "dmy":
                    out.add(date(int(m[3]), MONTH_NUMBER[m[2].lower()], int(m[1])))
                elif kind == "mdy":
                    out.add(date(int(m[3]), MONTH_NUMBER[m[1].lower()], int(m[2])))
                elif kind == "num":
                    out.add(date(int(m[4]), int(m[3]), int(m[1])))
                else:
                    out.add(date(int(m[1]), int(m[2]), int(m[3])))
            except (KeyError, ValueError):
                continue  # not a month, or no such day
    return out


def date_unproven(pdf: Path, header: ReportHeader) -> str | None:
    """Why the report's period_end, in January to March, is not proven by its pages, or ``None``; every
    candidate of the report is then refused (``date_unproven``). It is proven when a statement page of
    the header prints it as a full date and none prints a close a year after it: a balance sheet prints
    both its closes («31/01/2019 31/01/2018»), and a header a year early finds its own period_end there
    as the comparative's. Other months need no full date: their two conventions print the same year."""
    end = header.period_end
    if end.month not in SHIFT_MONTHS:
        return None
    pages = sorted({p.pdf_page for p in header.statements.values()})
    found: set[date] = set()
    for page in pages:
        try:
            for row in text.rows(pdf, page):  # within a row: a stacked heading joined reads across rows
                found |= printed_dates(row.text)  # (final re-check, m-1)
        except text.TextError:
            continue  # the page check refuses an unreadable statement page on its own
    later = sorted(d for d in found if abs((d - end).days - 365) <= YEAR_GAP_DAYS)
    shown = ", ".join(map(str, pages))
    if later:
        return (f"the statement pages ({shown}) print the close {later[-1].isoformat()}, a year after the "
                f"period_end {end.isoformat()} the header gives: every date of the header may be a year "
                "early")
    if end not in found:
        return (f"the period ends {end.isoformat()}, in {_MONTHS[end.month - 1].capitalize()}, where the "
                f"years a page prints do not say which year they label, and no statement page ({shown}) "
                "prints that date in full (31 January 2019, January 31, 2019, 31/01/2019, 2019-01-31)")
    return None


# a unit word over the figures: a currency (a symbol, a code or a name), a scale, or both («$ million»,
# «EURm», «'000»); a symbol is a currency of its own, since «$» names several (US$, A$, C$)
CURRENCIES = {"chf": "chf", "eur": "eur", "usd": "usd", "gbp": "gbp", "euro": "eur", "euros": "eur",
              "dollar": "dollar", "dollars": "dollar", "franc": "franc", "francs": "franc", "pound": "pound",
              "pounds": "pound"}
SCALES = {"m": "million", "mn": "million", "million": "million", "millions": "million", "k": "thousand",
          "'000": "thousand", "000": "thousand", "thousand": "thousand", "thousands": "thousand",
          "bn": "billion", "billion": "billion", "billions": "billion"}
CONNECTIVES = {"in", "of", "us", ""}  # «(in millions of US dollars)»; "" is a bracket alone
UNIT = re.compile(r"((?:us)?[$\u20ac\u00a3\u00a5])?(chf|eur|usd|gbp)?(.*)")
PERCENTAGE = re.compile(r"[(+\-\u2212]?\d*(?:[.,]\d+)?%\)?")


def _groups(row) -> list[list]:
    """The words of a row in runs a space apart (``text.JOIN_GAP_EM``): «31 December 2024», «Level 1»,
    «Within 1 year» are one group each; two columns are never one."""
    gap = text.JOIN_GAP_EM * row.height
    groups: list[list] = []
    for word in row.words:
        if groups and 0 <= word.x0 - groups[-1][-1].x1 < gap:
            groups[-1].append(word)
        else:
            groups.append([word])
    return groups


def _unit_names(word: str) -> tuple[set[str], set[str]] | None:
    """The currencies and the scales a unit word names («€m» names € and million, «in» nothing), or
    ``None`` for a word that is no unit."""
    word = word.strip("()[]").lower()
    if word in CONNECTIVES:
        return set(), set()
    if word in CURRENCIES:
        return {CURRENCIES[word]}, set()
    symbol, code, rest = UNIT.fullmatch(word).groups()
    if rest and rest not in SCALES:
        return None
    return {name for name in (symbol, code) if name}, ({SCALES[rest]} if rest else set())


def _row_units(row, header: ReportHeader, edges: tuple[float, float],
               reach: float) -> tuple[set[str], set[str], list[tuple[float, float]]] | None:
    """The currencies and the scales a row prints in the figures band of ``edges``, with the span of
    each unit group, or ``None`` when a group there is neither figures, dashes and percentages, nor a
    unit, nor prose starting right of ``reach`` (see ``_plain_data_rows``)."""
    low, high = min(edges) - COLUMN_LEFT_PT, max(edges) + COLUMN_RIGHT_PT
    currencies: set[str] = set()
    scales: set[str] = set()
    spans = []
    # a year alone is no figure («2019» heads a column), nor is «000» or «(000)» (thousands)
    figures = [f for f in _row_figures(row, header)
               if not (YEAR.fullmatch(f.text) or f.text.strip("()") in SCALES)]
    for group in _groups(row):
        if group[-1].x1 < low or group[0].x0 > high:
            continue  # outside the figures band
        if group[0].x0 > reach and group[-1].x1 > max(edges) + PROSE_PAST_PT:
            continue  # prose of the next text column
        named = []
        for word in group:
            covered = any(f.x0 <= word.x0 and word.x1 <= f.x1 for f in figures)
            if covered or word.text in DASHES or word.text == "n/a" or PERCENTAGE.fullmatch(word.text):
                continue
            unit = _unit_names(word.text)
            if unit is None:
                return None
            named.append(unit)
        if named and not any(c or s for c, s in named):
            return None  # only words that name no unit: «In», «of»
        if named:
            spans.append((group[0].x0, group[-1].x1))
        for c, s in named:
            currencies |= c
            scales |= s
    return currencies, scales, spans


def _plain_data_rows(between: list, above: list, cited, header: ReportHeader,
                     edges: tuple[float, float]) -> bool:
    """Whether the walk up from the ``cited`` row may cross the rows ``between`` it and the heading.
    Each group of words that overlaps the figures band (from ``COLUMN_LEFT_PT`` left of the leftmost
    heading to ``COLUMN_RIGHT_PT`` right of the rightmost, between the columns too) must be one of:
    figures, dashes and percentages; a unit, whose words name a currency or a scale («in», «of», «US»
    alone name nothing); or prose of the next text column, which starts right of both headings and of
    every figure the cited row prints in the band, and runs on more than ``PROSE_PAST_PT`` past them
    (Inditex 2024 p9). A row's units reach the window of every heading: a unit over one column only, or
    between them, heads a table of its own (a single-period table under the comparative). The units of
    all the rows crossed, and of the unit rows right ``above`` the heading, name one currency and one
    scale at most: «$ million» over «million», as Diageo prints, but never «EUR m» and «USD m», «€m»
    and «$m», or «thousand» and «million». Any other group («Level 1», «Group», «Fair value through
    OCI» over the figures) heads a table of its own."""
    low, high = min(edges) - COLUMN_LEFT_PT, max(edges) + COLUMN_RIGHT_PT
    reach = max([*edges, *(f.x1 for f in _row_figures(cited, header) if low <= f.x1 <= high)])
    currencies: set[str] = set()
    scales: set[str] = set()
    for row in between:
        units = _row_units(row, header, edges, reach)
        if units is None:
            return False
        row_currencies, row_scales, spans = units
        if spans and not all(any(x1 >= e - COLUMN_LEFT_PT and x0 <= e + COLUMN_RIGHT_PT for x0, x1 in spans)
                             for e in edges):
            return False  # a unit over one column only, or between them
        currencies |= row_currencies
        scales |= row_scales
    for row in above:  # the statement's own unit, printed over the years
        units = _row_units(row, header, edges, reach)
        if units is None or not units[2]:
            break
        currencies |= units[0]
        scales |= units[1]
    return len(currencies) <= 1 and len(scales) <= 1


def _away_words(row, found: list, edges: tuple[float, float]) -> tuple[float, ...]:
    """The right edges of the words of the heading row that head a column of their own («%»,
    «Change»): in the figures zone and not part of a year's heading, whose date words («31 December»)
    are printed a space apart from the year."""
    years = {id(word) for _, word in found}
    words = [word for group in _groups(row) if not any(id(w) in years for w in group) for word in group]
    return tuple(word.x1 for word in words if word.x1 > min(edges) - COLUMN_LEFT_PT)


def _column_edges(rows: list, at: int, header: ReportHeader,
                  column: str) -> tuple[float, tuple[float, ...]] | None:
    """The right edge of the cited column's year heading above row ``at``, and those of the other
    headings of that row. The heading is the nearest row above, anywhere on the page, with two or more
    years in as many words: its latest year is the current column, the next one the comparative, and
    any other year (Diageo prints three) or word in the figures zone («%») a column away from both. The
    walk ends with no column at a row whose years repeat or share a word (a quarter beside a half-year,
    three dates), at a row of years that are not the report's, and below the heading at any row that
    is not a plain data row (a table's own heading): the rows below either are that table's. With
    three or more years, the cited column's years must name one heading alone."""
    current = {header.fiscal_year, header.period_end.year}
    comparative = {header.fiscal_year - 1, header.period_end.year - 1, header.comparative_end.year}
    between = []  # the rows walked up, from row ``at`` to the heading
    for h in range(at - 1, -1, -1):
        row = rows[h]
        # every year of the heading counts, accepted or not: a third year is a third column
        found = [(year, word) for word in row.words for year in _years(word.text)]
        if len(found) < 2:
            between.append(row)
            continue
        years = [year for year, _ in found]
        if len(set(years)) != len(years) or len({id(word) for _, word in found}) != len(found):
            return None
        order = sorted(found, key=lambda pair: -pair[0])
        (late, head), (early, tail) = order[0], order[1]
        if not (late in current and early in comparative):
            return None
        cited = current if column == "current" else comparative
        if len(found) > 2 and sum(year in cited for year in years) != 1:
            return None
        above = rows[h - 1::-1] if h else []  # nearest first
        if not _plain_data_rows(between, above, rows[at], header, (head.x1, tail.x1)):
            return None
        edge, other = (head.x1, tail.x1) if column == "current" else (tail.x1, head.x1)
        away = _away_words(row, found, (head.x1, tail.x1))
        return edge, (other, *(word.x1 for _, word in order[2:]), *away)
    return None


DASHES = {"\u2014", "\u2013", "-", "\u2212", "\u2011"}  # U+2011, the non-breaking hyphen: Inditex 2018


def _label_words(row, header: ReportHeader) -> int:
    """How many words of the row come before its trailing run of figures and dashes."""
    figures = _row_figures(row, header)

    def tail(word) -> bool:
        return any(f.x0 <= word.x0 and word.x1 <= f.x1 for f in figures) or word.text in DASHES

    n = len(row.words)
    while n and tail(row.words[n - 1]):
        n -= 1
    return n


def _label_of(row, header: ReportHeader) -> str:
    """The words of the row less the trailing run of figures and dashes: a number inside a label
    (``Trade receivables 3 months overdue``) stays in it."""
    return " ".join(w.text for w in row.words[:_label_words(row, header)])


def _with_last_note(row, header: ReportHeader) -> str:
    """The label of the row, with the last of its note numbers where the label stops right before it
    («Revenue 12 and» + «14»). Two columns of figures must still follow: else that number is a figure."""
    n = _label_words(row, header)
    own = _label_of(row, header)
    if n + 2 < len(row.words) and NOTE_OPEN.search(normalise_for_match(own)):
        return f"{own} {row.words[n].text}"
    return own


def _rows_that(rows: list, header: ReportHeader, own_of, says) -> list[int]:
    """Indices of the rows ``says`` accepts: by their own label, or, after a row with no figure, by that row
    and this one together (a label wrapped onto two rows)."""
    found = []
    for i, row in enumerate(rows):
        own = own_of(row, header)
        if says(own) or (i and not _row_figures(rows[i - 1], header) and says(f"{rows[i - 1].text} {own}")):
            found.append(i)
    return found


def _label_rows(rows: list, label: str, header: ReportHeader, lettered: bool = False) -> list[int]:
    """Indices of the rows whose figures belong to ``label``: the words of the row less its trailing
    figures (and a trailing note reference) are the label, or the row before (which has no figure) and
    this one together are it (a label wrapped onto two rows). The note forms of ``NOTE_FORMS`` are read
    only where no row is the label without them, so a row read before them is read the same."""
    want = labels.normalise(label)

    def plain(value: str) -> bool:
        value = normalise_for_match(value)
        return value == want or normalise_for_match(NOTE_REF.sub("", value)) == want

    def formed(value: str) -> bool:
        value = normalise_for_match(value)
        found = NOTE_FORMS.search(value)
        if value == want or found is None:
            return value == want
        before = value[:found.start()]
        return normalise_for_match(before) == want and _is_note(before, found[0], lettered)

    return (_rows_that(rows, header, _label_of, plain)
            or _rows_that(rows, header, _with_last_note, formed))


def _term_rows(rows: list, label: str, header: ReportHeader, lettered: bool) -> list[int]:
    """Indices of the rows with figures that print ``label`` followed by a term, or by another suffix that
    is no note: «Loans 30-d», «Loans over 90 days»."""
    want = labels.normalise(label)

    def says(value: str) -> bool:
        value = normalise_for_match(value)
        if not value.startswith(want) or value[len(want):len(want) + 1].isalnum():
            return False
        if NOTE_REF.fullmatch(value[len(want):]):
            return False
        found = NOTE_FORMS.fullmatch(value[len(want):])
        if found and _is_note(want, found[0], lettered):
            return False
        return _TERM_TAIL.match(value[len(want):]) is not None

    return [i for i in _rows_that(rows, header, _label_of, says) if _row_figures(rows[i], header)]


def _row_figures(row, header: ReportHeader):
    return text.figures(row, decimal=header.decimal, thousands=header.thousands)


# ---- a balance sheet printed in two halves side by side ----------------------------------------------
HALF_CLEAR_PT = 0.5  # a word of one half ends, or starts, at least this far from the other


@dataclass(frozen=True)
class _Halves:
    at: int  # the index of the heading row, in the page's rows and in each half's
    sides: tuple[list, list]  # the rows of the page, each half from the heading down


def _column_figures(row, header: ReportHeader, edge: float, other: float) -> list[str]:
    """The figures of the row in the column of ``edge``, as ``_text_lookup`` places them."""
    return [printed.normalise(f.text, thousands=header.thousands) for f in _row_figures(row, header)
            if -COLUMN_LEFT_PT <= f.x1 - edge <= COLUMN_RIGHT_PT and abs(f.x1 - edge) < abs(f.x1 - other)]


def _last_pair(rows: list, header: ReportHeader, edges: tuple[float, float]) -> list | None:
    """The figures, earlier column first, of the last row that gives one in each of the two columns: a row
    with one alone, as the page number under a column, is not a total."""
    for row in reversed(rows):
        pair = [_column_figures(row, header, edges[0], edges[1]),
                _column_figures(row, header, edges[1], edges[0])]
        if all(len(column) == 1 for column in pair):
            return pair
    return None


def _halves(rows: list, header: ReportHeader) -> _Halves | None:
    """The two halves of a balance sheet, or ``None`` when the page does not prove it is one. The proof: one
    heading row prints the same two years twice, and the last figures of each half are the same two numbers
    (total assets, total liabilities and equity). The right half starts where its first word starts; a row
    of columns with a word across that line leaves the page unsplit, and prose across it is left out."""
    headings = []
    for h, row in enumerate(rows):
        heads = [(year, word) for word in row.words for year in _years(word.text)]
        if len(heads) == 4 and len({id(word) for _, word in heads}) == 4:
            years = [year for year, _ in heads]
            if years[0] != years[1] and years[:2] == years[2:]:
                headings.append((h, [word for _, word in heads]))
    if len(headings) != 1:
        return None
    at, years = headings[0]
    # prose is one run of words a space apart: it holds no column, and does not say where a half starts
    starts = [w.x0 for row in rows[at + 1:] if len(_groups(row)) > 1 for w in row.words
              if w.x0 > years[1].x1 and any(c.isalpha() for c in w.text)]
    if not starts or min(starts) >= years[2].x0:
        return None
    cut = min(starts) - HALF_CLEAR_PT
    sides: tuple[list, list] = (list(rows[:at]), list(rows[:at]))
    for row in rows[at:]:
        if len(_groups(row)) == 1 and row.words[0].x0 < cut < row.words[-1].x1:
            continue  # prose across both halves
        left = tuple(w for w in row.words if w.x1 <= cut)
        right = tuple(w for w in row.words if w.x0 >= cut)
        if len(left) + len(right) != len(row.words):
            if row is rows[at] or _row_figures(row, header):
                return None
            continue
        for side, words in zip(sides, (left, right), strict=True):
            if words:
                side.append(replace(row, words=words))
    edges = ((years[0].x1, years[1].x1), (years[2].x1, years[3].x1))
    pairs = [_last_pair(side[at + 1:], header, pair) for side, pair in zip(sides, edges, strict=True)]
    if pairs[0] is None or pairs[0] != pairs[1]:
        return None
    return _Halves(at, sides)


def _places(rows: list, header: ReportHeader, candidate: Candidate,
            halves: _Halves | None) -> tuple[list[tuple[list, int]], list[str]]:
    """Where the label is (the rows it is read among, and its row) and the rows that print it with a term.
    With ``halves``, those of either half; a note of either half is a note of the statement."""
    sides = [(rows, -1)] if halves is None else [(side, halves.at) for side in halves.sides]
    lettered = any(_lettered(side, header) for side, _ in sides)
    places = [(side, i) for side, at in sides
              for i in _label_rows(side, candidate.label, header, lettered) if i > at]
    terms = [side[i].text for side, at in sides
             for i in _term_rows(side, candidate.label, header, lettered)
             if i > at and (side, i) not in places]
    return places, terms


def _read(rows: list, header: ReportHeader,
          candidate: Candidate) -> tuple[Verdict, list[tuple[list, int]], _Halves | None]:
    """Check 0 on the rows of the page; where that fails, on the halves of a balance sheet that has them.
    A figure the whole rows give is given as before."""
    places, terms = _places(rows, header, candidate, None)
    whole = _judge(places, header, candidate, terms)
    if whole.ok or candidate.statement != "balance":
        return whole, places, None
    halves = _halves(rows, header)
    if halves is None:
        return whole, places, None
    split, terms = _places(rows, header, candidate, halves)
    if not split and len(terms) < 2:
        return whole, places, None
    return _judge(split, header, candidate, terms), split, halves


def text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    """Check 0: the cited printed value is on the label's row, in the cited column, of the text layer."""
    try:
        return _text_lookup(pdf, header, candidate)
    except text.TextError as exc:
        return Verdict(False, "0", exc.code, {"page": candidate.page, "reason": str(exc)})


def _text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    if not text.has_text_layer(pdf, candidate.page):
        return Verdict(False, "0", "text_lookup:no_text_layer", {"page": candidate.page})
    return _read(text.rows(pdf, candidate.page), header, candidate)[0]


def _judge(places: list[tuple[list, int]], header: ReportHeader, candidate: Candidate,
           terms: Sequence[str] = ()) -> Verdict:
    """The verdict of check 0 on the rows that bear the label."""
    def refuse(reason: str, **more) -> Verdict:
        return Verdict(False, "0", f"text_lookup:{reason}", {"page": candidate.page, **more})

    labelled = [rows[i].text for rows, i in places]
    if terms and len(places) + len(terms) > 1:  # the label alone does not say which term is meant
        return refuse("label_ambiguous", rows=[*labelled, *terms], column=candidate.column)
    if not places:
        return refuse("label_not_on_page", label=candidate.label)
    want = printed.normalise(candidate.printed, thousands=header.thousands)
    in_column: list[tuple[str, object]] = []  # (row, figure) in the cited column
    elsewhere: list[tuple[str, object]] = []  # a figure of the row in no cited column
    unknown = None
    filled = empty = False  # a row with a figure in the column, and one with it empty
    for rows, i in places:
        edges = _column_edges(rows, i, header, candidate.column)
        if edges is None:
            unknown = unknown or rows[i].text
            continue
        edge, others = edges
        here = amounts = False
        for figure in _row_figures(rows[i], header):
            offset = figure.x1 - edge
            nearest = all(abs(offset) < abs(figure.x1 - x) for x in others)  # never another heading's
            if -COLUMN_LEFT_PT <= offset <= COLUMN_RIGHT_PT and nearest:
                in_column.append((rows[i].text, figure))
                here = True
            else:
                elsewhere.append((rows[i].text, figure))
                amounts = amounts or -COLUMN_LEFT_PT <= figure.x1 - others[0] <= COLUMN_RIGHT_PT
        filled = filled or here
        # a row of amounts (a figure of the other year, or a dash) with none in this column
        empty = empty or (not here and (amounts or any(
            w.text in DASHES for w in rows[i].words[_label_words(rows[i], header):])))
    if not in_column and not elsewhere:
        if unknown is not None:
            return refuse("column_unknown", row=unknown)
        return refuse("value_not_in_row", row=labelled[0], column=candidate.column)

    def same(figure) -> bool:
        return printed.normalise(figure.text, thousands=header.thousands) == want

    if unknown is not None:  # another row of the label has columns that cannot be read
        return refuse("label_ambiguous", rows=labelled, column=candidate.column)
    if candidate.statement == "balance" and filled and empty:  # as the assets' row and the claims' row
        return refuse("label_ambiguous", rows=labelled, column=candidate.column)
    shown = {printed.normalise(f.text, thousands=header.thousands) for _, f in in_column}
    if len(shown) > 1:  # two figures of one row, or of two rows, in the window: which is the reader's?
        return refuse("label_ambiguous", rows=labelled, column=candidate.column)
    for row, figure in in_column:
        if same(figure):
            return Verdict(True, "0", None, {"page": candidate.page, "row": row,
                                             "column": candidate.column, "figure_edge": figure.x1})
    for row, figure in elsewhere:
        if same(figure):
            return refuse("value_in_other_column", row=row, column=candidate.column,
                          figure_edge=figure.x1)
    return refuse("value_not_in_row", row=labelled[0], column=candidate.column)


# ---------------------------------------------------------------------------------------------------
# The unit the page prints (final review, finding 2 (b)): where the cited row's table, the heading of its
# columns or the heading of the page says in what the figures are, the candidate's declared scale and
# currency must be that. A page that prints no unit the engine can read is accepted as before (decision
# 0011, «Known limits»): only English unit words are read, and a unit phrase with any other word in it
# («in millions of CHF, except per share data») is no unit.

# what a currency name of a page may be: «$» and «dollars» are any dollar, «¥» the yen or the yuan
DOLLARS = {"USD", "AUD", "CAD", "NZD", "HKD", "SGD"}
CURRENCY_ISO = {"eur": {"EUR"}, "\u20ac": {"EUR"}, "usd": {"USD"}, "us$": {"USD"}, "gbp": {"GBP"},
                "\u00a3": {"GBP"}, "pound": {"GBP"}, "chf": {"CHF"}, "franc": {"CHF"}, "$": DOLLARS,
                "dollar": DOLLARS, "\u00a5": {"JPY", "CNY"}}
SCALE_DECLARED = {"thousand": "thousands", "million": "millions", "billion": "billions"}
UNIT_FILLERS = {"amounts", "amount", "figures", "expressed", "stated", "all", "are", "presented"}
UNIT_SPAN = re.compile(r"\(([^()]*)\)")
UNIT_ROWS_ABOVE = 2  # the rows right above a year heading that may print its unit alone


def _phrase_units(words: Sequence[str]) -> tuple[set[str], set[str]] | None:
    """The currencies and scales a phrase names when every word of it is a unit word, a connective
    or a filler («Amounts in millions of euros»), and it names one at least; ``None`` otherwise."""
    currencies: set[str] = set()
    scales: set[str] = set()
    for raw in words:
        word = raw.strip(",;:.").lower()
        if word in UNIT_FILLERS:
            continue
        unit = _unit_names(word)
        if unit is None:
            return None
        currencies |= unit[0]
        scales |= unit[1]
    return (currencies, scales) if currencies or scales else None


def _heading_units(row) -> tuple[set[str], set[str]]:
    """The units a heading row prints: each bracketed phrase that is a unit phrase, or the whole row."""
    currencies: set[str] = set()
    scales: set[str] = set()
    whole = _phrase_units([w for w in row.text.split() if not YEAR.fullmatch(w.strip("()"))])
    phrases = [whole] if whole else [_phrase_units(m.group(1).split()) for m in UNIT_SPAN.finditer(row.text)]
    for found in phrases:
        if found:
            currencies |= found[0]
            scales |= found[1]
    return currencies, scales


def printed_units(pdf: Path, header: ReportHeader, candidate: Candidate) -> tuple[set[str], set[str]]:
    """The currency and scale names the page prints for the cited row (``_unit_names``'s names), from
    the nearest place that prints any: the unit words between the row and its year heading or right
    over that heading in the figures band (Diageo's «$ million»), the year heading row itself
    (Inditex's «(Amounts in millions of euros) 2018 2017»), a unit row right above it (Nestlé's «In
    millions of CHF»), then the heading of the page (Acme's «(EUR million)» in its title). Empty sets
    when none prints one. Run after check 0 passed, so the year heading is the nearest row above with
    two years."""
    page = text.rows(pdf, candidate.page)
    _, places, halves = _read(page, header, candidate)  # the rows check 0 read
    for rows, i in places:
        h = next((h for h in range(i - 1, -1, -1)
                  if len([y for w in rows[h].words for y in _years(w.text)]) >= 2), None)
        if h is None:
            continue
        found = sorted(((y, w) for w in rows[h].words for y in _years(w.text)), key=lambda p: -p[0])
        edges = (found[0][1].x1, found[1][1].x1)
        reach = max(edges)
        currencies: set[str] = set()
        scales: set[str] = set()
        for row in [*rows[h + 1:i], *rows[h - 1::-1][:UNIT_ROWS_ABOVE]] if h else rows[h + 1:i]:
            units = _row_units(row, header, edges, reach)
            if units is not None and units[2]:
                currencies |= units[0]
                scales |= units[1]
        if currencies or scales:
            return currencies, scales
        for row in [rows[h], *rows[h - 1::-1][:UNIT_ROWS_ABOVE]] if h else [rows[h]]:
            currencies, scales = _heading_units(row)
            if currencies or scales:
                return currencies, scales
        above = rows[:min(h, HEADING_ROWS)]
        if halves is not None:  # a unit printed once, in the heading of the other half, is the page's
            above = [*above, page[halves.at], *(side[halves.at] for side in halves.sides)]
        for row in above:
            more = _heading_units(row)
            currencies |= more[0]
            scales |= more[1]
        return currencies, scales
    return set(), set()


def unit_disagreement(names: tuple[set[str], set[str]], line_unit: str, currency: str,
                      scale: str) -> str | None:
    """Why the declared ``currency`` and ``scale`` are not the unit the page prints, or ``None``. The
    currency names printed are held together: the currencies all of them can be (``CURRENCY_ISO``), so
    «€» and «euros» on one page are EUR (final re-review, M-2). A unit printed ambiguously (two
    currencies no name shares, two scales) says nothing; a per-share line is held to the currency only,
    and a count of shares to nothing: «in millions of CHF» heads the EPS and the shares of the same page."""
    currencies, scales = names
    if line_unit == "shares":
        return None
    isos = [CURRENCY_ISO.get(name) for name in currencies]
    printed = set.intersection(*isos) if isos and None not in isos else set()
    if printed and currency not in printed:
        shown = " and ".join(sorted(currencies))
        return f"the page prints the figures in {shown}, the candidate declares {currency}"
    if line_unit != "currency" or len(scales) != 1:
        return None
    printed_scale = SCALE_DECLARED[next(iter(scales))]
    if scale != printed_scale:
        return f"the page prints the figures in {printed_scale}, the candidate declares {scale}"
    return None


# ---------------------------------------------------------------------------------------------------
# Checks 2 and 4 (Plan 6, Task 9): the comparative column, and the continuity of scale and currency.
# Pure functions over readings; a verdict is keyed by (line, period_end, months), so that the half-year
# and the year of one close never share one. A check may refuse a right figure but must never pass a
# wrong one: wherever the data does not say, the answer is a refusal.

VerdictKey = tuple[str, date, int]
YEAR_GAP_DAYS = 10  # consecutive years close 365 days apart, give or take a leap day or a 52/53-week year
SCALE_POWERS = (3, 6, 9, -3, -6, -9)  # a figure read in the wrong unit is off by one of these powers of ten
SCALE_BAND = Decimal("0.4")  # within 40 % of such a power is a scale error


@dataclass(frozen=True)
class Pair:
    """One figure of report N and its comparative in report N+1 (``second`` is ``None`` when the next
    report does not repeat the line); each side is the reading with the finest unit of its column."""

    line_item: str
    period_end: date
    months: int
    first: Reading
    second: Reading | None


def _months(header: ReportHeader, column: str) -> int:
    if column == "current":
        return header.months
    return round(((header.comparative_end - header.comparative_start).days + 1) / DAYS_PER_MONTH)


def _headers(readings: Sequence[Reading], reports: Sequence[ReportHeader]) -> dict[str, ReportHeader]:
    headers = {h.sha256: h for h in reports}
    for r in readings:
        if r.report_id not in headers:
            raise ValueError(
                f"the reading {r.candidate.id} is of report {r.report_id}, which is not declared")
    return headers


def _agree(rows: Sequence[Reading]) -> bool:
    """Readings of one line agree when every two are within half a unit of the coarser one: the rule of
    check 1, which is where it lives (``Reading.unit`` is the unit of the last printed digit)."""
    from valor.pdf import identities  # here, not at the top: identities imports Verdict from this module

    return identities._agree(rows)


def _finest(rows: Sequence[Reading]) -> Reading:
    return min(rows, key=lambda r: r.unit)


def _ids(rows: Sequence[Reading]) -> list[tuple[str, str]]:
    return [(r.report_id, r.candidate.id) for r in rows]


def _follows(a: ReportHeader, b: ReportHeader) -> bool:
    """``b`` is the report whose comparative column is the period ``a`` reports: the same kind of
    report (a half-year is never matched with a full year) and the same length."""
    return (a.sha256 != b.sha256 and (a.kind == "interim") == (b.kind == "interim")
            and b.comparative_end == a.period_end and _months(b, "comparative") == a.months)


def _restated_statement_balances(b: ReportHeader, rows: Sequence[Reading], figure: Reading,
                                 chart: Chart, mapping: ChartMapping, cache: dict, **rest) -> bool:
    """The restated statement adds up in full: check 1 on the comparative readings of ``b`` alone finds
    no failure and leaves no check it could not run (``not_checked``), and every figure of the cited
    statement is covered by a check that passes (the readings of a line agree, so one stands for them).
    A statement thinner than it should be, or with a line nothing ties, proves nothing."""
    from valor.pdf import identities  # here, not at the top: identities imports Verdict from this module

    if b.sha256 not in cache:
        own = [r for r in rows if r.report_id == b.sha256 and r.column == "comparative"]
        layouts = {b.sha256: b.net_change_includes_fx}
        coverage = identities.covering(own, chart, mapping, layouts=layouts, **rest)
        cache[b.sha256] = (not coverage.failed and not coverage.not_checked, own,
                           identities.verdicts(own, coverage))
    clean, own, checked = cache[b.sha256]
    if not clean:
        return False
    statement: dict[str, list[Reading]] = {}
    for r in own:
        if r.candidate.statement == figure.candidate.statement and not r.candidate.derived:
            statement.setdefault(r.line_item, []).append(r)
    return all(checked[_finest(rows).candidate.id].ok for rows in statement.values())


def _compare(a: ReportHeader, b: ReportHeader, pair: Pair, first: Sequence[Reading],
             second: Sequence[Reading], balances) -> Verdict:
    detail = {"restated": False, "original": None, "used": "first", "first": pair.first.value,
              "first_report": a.sha256, "second_report": b.sha256, "readings": _ids([*first, *second])}
    if pair.second is None:
        return Verdict(False, "2", "line_not_in_next_report", {**detail, "line_not_in_next_report": True})
    detail["second"] = pair.second.value
    currencies = list(dict.fromkeys(r.candidate.currency for r in [*first, *second]))
    if len(currencies) > 1:  # never converted: a restatement is not a change of currency
        return Verdict(False, "2", "comparative", {**detail, "currencies": currencies})
    if not (_agree(first) and _agree(second)):  # a report that says two things about one line
        return Verdict(False, "2", "comparative", {**detail, "conflict": True})
    if _agree([pair.first, pair.second]):  # equal up to the rounding of the coarser of the two
        return Verdict(True, "2", None, detail)
    cited = all(r.candidate.restatement_page is not None for r in second)
    if cited and balances(pair.second):
        return Verdict(True, "2", None, {**detail, "restated": True, "flag": Flag.RESTATED,
                                         "used": "second", "original": pair.first.value,
                                         "original_report": a.sha256})
    return Verdict(False, "2", "comparative", {**detail, "cited": cited})


def _vouched_by_comparative(verdict: Verdict) -> Verdict:
    """What a pair that matches gives the current readings of the newer interim report: the check
    passes, with nothing restated (the restatement is of the older report's figure)."""
    if not verdict.ok:
        return verdict
    keep = ("first_report", "second_report", "readings")
    return Verdict(True, "2", None, {"restated": False, "original": None, "used": "second",
                                     **{k: verdict.detail[k] for k in keep}})


def _combine(outcomes: Sequence[tuple[str, Verdict]]) -> Verdict:
    """One verdict for a key that several pairs speak about: a failure wins over everything, a pair of
    the key's own report over one that vouches for it from the next, and any pass over a line the next
    report does not repeat. Two newer reports that tell two things about one figure refuse it."""
    failed = [v for _, v in outcomes if not v.ok and v.why == "comparative"]
    if failed:
        return failed[0]
    own = [v for side, v in outcomes if side == "own" and v.ok]
    restated = [v for v in own if v.detail["restated"]]
    if restated and (len(restated) != len(own) or len({v.detail["second"] for v in restated}) > 1):
        return Verdict(False, "2", "comparative", {
            "restated": False, "original": None, "used": "first", "conflict": True,
            "readings": [x for v in own for x in v.detail["readings"]]})
    if own:
        return (restated or own)[0]
    vouched = [v for _, v in outcomes if v.ok]
    return vouched[0] if vouched else outcomes[0][1]


def comparative(readings: Sequence[Reading], reports: Sequence[ReportHeader], chart: Chart,
                mapping: ChartMapping, *, unmapped_tables: Collection[tuple[str, str]] = (),
                official: Mapping[tuple[str, date], Decimal] = {}) -> dict[VerdictKey, Verdict]:
    """Check 2: the figures of a report against the comparative column of the report that follows it.

    A ``current`` reading of the report that closes on ``E`` meets the ``comparative`` reading of the
    line in the report whose comparative column is that period (for an annual or a prospectus the report
    of the next year; for an interim the report of the same period of the next year). Equal values
    pass: they agree within half a unit of the coarser one (``Reading.unit``, as check 1 does), not
    ``numbers.same_value``, which guesses the unit from trailing zeros. A change of currency between the
    two sides, or inside one, fails (never converted). Different values are a restatement only when
    every comparative reading cites a restatement page *and* check 1 finds the restated statement adding
    up in full, with every one of its figures covered and no check it could not run
    (``detail.original`` keeps the old figure, the new one is used, ``detail.flag`` is ``Flag.RESTATED``);
    otherwise ``comparative`` fails. A line the next report does not repeat is ``line_not_in_next_report``.
    A period nothing follows has no verdict at all. Between two interim reports a pair that matches also
    gives the check to the current readings of the newer report, and one that fails fails them too.
    Derived readings are not printed figures and take no part."""
    _headers(readings, reports)  # a reading of an undeclared report is a bug of the caller
    cells: dict[tuple[str, str], dict[tuple[str, date], list[Reading]]] = {}
    for r in readings:
        if not r.candidate.derived:
            column = cells.setdefault((r.report_id, r.column), {})
            column.setdefault((r.line_item, r.period_end), []).append(r)
    cache: dict = {}
    outcomes: dict[VerdictKey, list[tuple[str, Verdict]]] = {}
    for a in reports:
        for b in reports:
            if not _follows(a, b):
                continue
            for (line, end), first in cells.get((a.sha256, "current"), {}).items():
                second = cells.get((b.sha256, "comparative"), {}).get((line, end), [])
                pair = Pair(line, end, a.months, _finest(first), _finest(second) if second else None)

                def balances(figure, b=b):
                    return _restated_statement_balances(b, readings, figure, chart, mapping, cache,
                                                        unmapped_tables=unmapped_tables, official=official)

                verdict = _compare(a, b, pair, first, second, balances)
                outcomes.setdefault((line, end, a.months), []).append(("own", verdict))
                if a.kind == "interim" and second:  # the newer report is vouched by the same pair
                    for (other, other_end), _ in cells.get((b.sha256, "current"), {}).items():
                        if other == line:
                            outcomes.setdefault((line, other_end, b.months), []).append(
                                ("next", _vouched_by_comparative(verdict)))
    return {k: _combine(v) for k, v in outcomes.items()}


def continuity(readings: Sequence[Reading], reports: Sequence[ReportHeader]) -> dict[VerdictKey, Verdict]:
    """Check 4: scale and currency are continuous from year to year, per line.

    Two periods of the same length that close a year apart are compared (readings of every report and
    column, so a report that reprints a year in another unit is caught), skipping zeros. A ratio within
    40 % of 10^3, 10^6, 10^-3 or 10^-6 fails as ``scale``. A reading is already in absolute units, so a
    jump that remains is a misread: ``scale_note_page`` never excuses it (it is recorded in the detail
    for the reader). A change of currency fails as ``currency`` unless the report of the later reading
    carries ``currency_change_page``; a figure is never converted, and two currencies are not compared
    for scale. Both keys of a failing pair fail: nothing says which of the two is wrong. A period with
    no scale comparison made (a single year, zeros, another length, an excused currency change) has no
    verdict, as in check 2. Derived readings take no part."""
    headers = _headers(readings, reports)
    periods: dict[str, dict[tuple[date, int], list[Reading]]] = {}
    for r in readings:
        if not r.candidate.derived:
            months = _months(headers[r.report_id], r.column)
            periods.setdefault(r.line_item, {}).setdefault((r.period_end, months), []).append(r)
    compared: dict[VerdictKey, int] = {}  # scale comparisons made
    found: dict[VerdictKey, list[tuple[str, dict]]] = {}
    for line, by_period in periods.items():
        for (later_end, months), later in by_period.items():
            for (earlier_end, earlier_months), earlier in by_period.items():
                if earlier_months != months or abs((later_end - earlier_end).days - 365) > YEAR_GAP_DAYS:
                    continue
                for before in earlier:
                    for after in later:
                        if before.value == 0 or after.value == 0:
                            continue
                        made_scale_comparison, problem = _discontinuity(before, after,
                                                                        headers[after.report_id])
                        for k in ((line, later_end, months), (line, earlier_end, earlier_months)):
                            compared[k] = compared.get(k, 0) + made_scale_comparison
                            found.setdefault(k, [])
                            if problem is not None:
                                why, detail = problem
                                found[k].append((why, {**detail, "earlier": earlier_end, "later": later_end,
                                                       "readings": _ids([before, after])}))
    out = {}
    for k, problems in found.items():
        if not problems:
            if compared[k]:
                out[k] = Verdict(True, "4", None, {"compared": compared[k]})
            continue
        why = "currency" if any(w == "currency" for w, _ in problems) else "scale"
        detail = next(d for w, d in problems if w == why)
        out[k] = Verdict(False, "4", why, {**detail, "readings": sorted({x for _, d in problems
                                                                         for x in d["readings"]})})
    return out


def _discontinuity(before: Reading, after: Reading,
                   later_report: ReportHeader) -> tuple[bool, tuple[str, dict] | None]:
    """``(a scale comparison was made, why the later figure does not follow from the earlier one)``."""
    if before.candidate.currency != after.candidate.currency:
        if later_report.currency_change_page is not None:
            return False, None  # explained; in two currencies there is no scale to compare either
        return False, ("currency", {"currencies": [before.candidate.currency, after.candidate.currency]})
    ratio = abs(after.value / before.value)
    for power in SCALE_POWERS:
        if abs(ratio / Decimal(10) ** power - 1) <= SCALE_BAND:
            return True, ("scale", {"ratio": ratio, "power": power,
                                    "scale_note_page": later_report.scale_note_page})
    return True, None
