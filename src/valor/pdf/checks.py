"""Checks 0b and 0 on a PDF candidate: consolidated statements and the text lookup (Plan 6, Task 7).

``Verdict`` is shared with the identity checks of Task 8, so it lands first; Task 7 adds the checks.
"""

from __future__ import annotations

import re
import tomllib
import unicodedata
from dataclasses import dataclass
from importlib import resources
from pathlib import Path

from valor.documents import normalise_for_match
from valor.pdf import labels, printed, text
from valor.pdf.candidates import Candidate, ReportHeader

HEADING_ROWS = 12  # the heading of a page: its first rows of text
HEADER_SEARCH_ROWS = 25  # how far above a row its year header may sit
COLUMN_TOLERANCE_PT = 24  # a figure is in a column when it ends this close to the heading's right edge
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


def _markers(language: str) -> tuple[list[re.Pattern], list[re.Pattern]]:
    with resources.files("valor").joinpath("data/pdf_markers.toml").open("rb") as handle:
        table = tomllib.load(handle)
    consolidated, single = [], []
    for code in dict.fromkeys((language, "en")):
        for target, key in ((consolidated, "consolidated"), (single, "single")):
            for word in table.get(code, {}).get(key, []):
                target.append(re.compile(rf"(?<!\w){re.escape(_fold(word))}(?!\w)"))
    return consolidated, single


NOTE_REF = re.compile(r"\s+\(?(?:note\s+)?\d{1,2}[a-z]?(?:\s*[,\-\u2013]\s*\d{1,2}[a-z]?)*\)?$")


def _heading(rows: list, header: ReportHeader) -> str | None:
    """``consolidated``, ``single``, ``None`` (no marker) or ``no_layer`` for the first rows of a page."""
    if sum(len(row.words) for row in rows) < text.MIN_WORDS:
        return "no_layer"
    heading = _fold(" ".join(row.text for row in rows[:HEADING_ROWS]))
    consolidated, single = _markers(header.language)
    if any(pattern.search(heading) for pattern in single):
        return "single"
    if any(pattern.search(heading) for pattern in consolidated):
        return "consolidated"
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


def _years(word: str) -> list[int]:
    return [int(year) for year in YEAR.findall(word)]


def _column_edges(rows: list, at: int, header: ReportHeader) -> dict[str, float] | None:
    """The right edges of the two year headings above row ``at``. The nearest row with two years in
    two different words is the heading; a row whose years are more than two, or repeated, is
    ambiguous (a quarter beside a half-year, three dates) and gives no column at all."""
    current = {header.fiscal_year, header.period_end.year}
    comparative = {header.fiscal_year - 1, header.period_end.year - 1, header.comparative_end.year}
    for row in reversed(rows[max(0, at - HEADER_SEARCH_ROWS):at]):
        # every year of the heading counts, accepted or not: a third year is a third column
        found = [(year, word) for word in row.words for year in _years(word.text)]
        if len(found) < 2:
            continue
        if len(found) > 2:
            return None
        (first, one), (second, two) = found
        if first == second or one is two:
            return None
        (late, head), (early, tail) = sorted(found, key=lambda pair: -pair[0])
        if late in current and early in comparative:
            return {"current": head.x1, "comparative": tail.x1}
    return None


DASHES = {"\u2014", "\u2013", "-", "\u2212"}


def _label_of(row, header: ReportHeader) -> str:
    """The words of the row less the trailing run of figures and dashes: a number inside a label
    (``Trade receivables 3 months overdue``) stays in it."""
    figures = _row_figures(row, header)

    def tail(word) -> bool:
        return any(f.x0 <= word.x0 and word.x1 <= f.x1 for f in figures) or word.text in DASHES

    words = list(row.words)
    while words and tail(words[-1]):
        words.pop()
    return " ".join(w.text for w in words)


def _label_rows(rows: list, label: str, header: ReportHeader) -> list[int]:
    """Indices of the rows whose figures belong to ``label``: the words of the row less its trailing
    figures (and a trailing note reference) are the label, or the row before (which has no figure) and
    this one together are it (a label wrapped onto two rows)."""
    want = labels.normalise(label)

    def is_label(value: str) -> bool:
        value = normalise_for_match(value)
        return value == want or normalise_for_match(NOTE_REF.sub("", value)) == want

    found = []
    for i, row in enumerate(rows):
        own = _label_of(row, header)
        if is_label(own):
            found.append(i)
        elif i and not _row_figures(rows[i - 1], header) and is_label(f"{rows[i - 1].text} {own}"):
            found.append(i)
    return found


def _row_figures(row, header: ReportHeader):
    return text.figures(row, decimal=header.decimal, thousands=header.thousands)


def text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    """Check 0: the cited printed value is on the label's row, in the cited column, of the text layer."""
    try:
        return _text_lookup(pdf, header, candidate)
    except text.TextError as exc:
        return Verdict(False, "0", exc.code, {"page": candidate.page, "reason": str(exc)})


def _text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    def refuse(reason: str, **more) -> Verdict:
        return Verdict(False, "0", f"text_lookup:{reason}", {"page": candidate.page, **more})

    if not text.has_text_layer(pdf, candidate.page):
        return refuse("no_text_layer")
    rows = text.rows(pdf, candidate.page)
    indices = _label_rows(rows, candidate.label, header)
    if not indices:
        return refuse("label_not_on_page", label=candidate.label)
    want = printed.normalise(candidate.printed, thousands=header.thousands)
    other_column = "comparative" if candidate.column == "current" else "current"
    in_column: list[tuple[int, object]] = []  # (row, figure) in the cited column
    elsewhere: list[tuple[int, object]] = []  # a figure of the row in no cited column
    unknown = None
    for i in indices:
        edges = _column_edges(rows, i, header)
        if edges is None:
            unknown = unknown or rows[i].text
            continue
        edge, away = edges[candidate.column], edges[other_column]
        for figure in _row_figures(rows[i], header):
            near = abs(figure.x1 - edge)
            if near <= COLUMN_TOLERANCE_PT and near < abs(figure.x1 - away):
                in_column.append((i, figure))
            else:
                elsewhere.append((i, figure))
    if not in_column and not elsewhere:
        if unknown is not None:
            return refuse("column_unknown", row=unknown)
        return refuse("value_not_in_row", row=rows[indices[0]].text, column=candidate.column)

    def same(figure) -> bool:
        return printed.normalise(figure.text, thousands=header.thousands) == want

    if unknown is not None:  # another row of the label has columns that cannot be read
        return refuse("label_ambiguous", rows=[rows[i].text for i in indices], column=candidate.column)
    shown = {printed.normalise(f.text, thousands=header.thousands) for _, f in in_column}
    if len({i for i, _ in in_column}) > 1 and len(shown) > 1:
        return refuse("label_ambiguous", rows=[rows[i].text for i in indices], column=candidate.column)
    for i, figure in in_column:
        if same(figure):
            return Verdict(True, "0", None, {"page": candidate.page, "row": rows[i].text,
                                             "column": candidate.column, "figure_edge": figure.x1})
    for i, figure in elsewhere:
        if same(figure):
            return refuse("value_in_other_column", row=rows[i].text, column=candidate.column,
                          figure_edge=figure.x1)
    return refuse("value_not_in_row", row=rows[indices[0]].text, column=candidate.column)
