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


def _fold(value: str) -> str:
    """Case and accents gone, so ``Consolidé`` and ``CONSOLIDE`` are one word."""
    decomposed = unicodedata.normalize("NFKD", normalise_for_match(value))
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def _markers(language: str) -> tuple[list[re.Pattern], list[re.Pattern]]:
    with resources.files("valor").joinpath("data/pdf_markers.toml").open("rb") as handle:
        table = tomllib.load(handle)
    consolidated, single = [], []
    for code in dict.fromkeys((language, "en")):
        for target, key in ((consolidated, "consolidated"), (single, "single")):
            for word in table.get(code, {}).get(key, []):
                target.append(re.compile(rf"(?<!\w){re.escape(_fold(word))}(?!\w)"))
    return consolidated, single


def _heading(pdf: Path, page: int, header: ReportHeader) -> str | None:
    """``consolidated``, ``single`` or ``None`` (no marker) for the first rows of a page."""
    rows = text.rows(pdf, page)[:HEADING_ROWS]
    heading = _fold(" ".join(row.text for row in rows))
    consolidated, single = _markers(header.language)
    if any(pattern.search(heading) for pattern in single):
        return "single"
    if any(pattern.search(heading) for pattern in consolidated):
        return "consolidated"
    return None


def consolidated(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    """Check 0b: the cited page, or the page where its statement starts, says it is the group's."""
    pages = header.statements.get(candidate.statement)
    start = pages.pdf_page if pages else None
    detail = {"page": candidate.page, "statement_page": start, "inherited_from": None}

    def refuse(why: str) -> Verdict:
        return Verdict(False, "0b", "not_consolidated", {**detail, "reason": why})

    own = _heading(pdf, candidate.page, header)
    detail["marker"] = own
    if own == "single":
        return refuse("the page heading names the parent or the entity alone")
    if own == "consolidated":
        return Verdict(True, "0b", None, detail)
    if start is None or candidate.page <= start:
        return refuse("the page heading carries no marker and no statement starts above it")
    for page in range(start, candidate.page):
        marker = _heading(pdf, page, header)
        if marker == "single":
            return refuse(f"page {page}, between the statement and the cited page, names the parent alone")
        if page == start and marker is None:
            return refuse("the page where the statement starts carries no marker")
    detail["inherited_from"] = start
    return Verdict(True, "0b", None, detail)


def _years(word: str) -> list[int]:
    return [int(year) for year in YEAR.findall(word)]


def _column_edges(rows: list, at: int, header: ReportHeader) -> dict[str, float] | None:
    """The right edges of the two year headings above row ``at``: the nearest row that carries both."""
    current = {header.fiscal_year, header.period_end.year}
    comparative = {header.fiscal_year - 1, header.period_end.year - 1, header.comparative_end.year}
    for row in reversed(rows[max(0, at - HEADER_SEARCH_ROWS):at]):
        edge: dict[int, float] = {}
        for word in row.words:
            for year in _years(word.text):
                if year in current | comparative:
                    edge.setdefault(year, word.x1)
        if len(edge) >= 2:
            # the later year heads the current column; the one before it, the comparative
            late, early = max(edge), min(edge)
            if late in current and early in comparative:
                return {"current": edge[late], "comparative": edge[early]}
    return None


def _label_rows(rows: list, label: str, header: ReportHeader) -> list[int]:
    """Indices of the rows whose figures belong to ``label``: the row starts with it, or the row before
    (which has no figure) and this one together do (a label wrapped onto two rows)."""
    want = labels.normalise(label)

    def starts(value: str) -> bool:
        value = normalise_for_match(value)
        return value == want or value.startswith(want + " ")

    found = []
    for i, row in enumerate(rows):
        if starts(row.text):
            found.append(i)
        elif i and starts(f"{rows[i - 1].text} {row.text}") and not _row_figures(rows[i - 1], header):
            found.append(i)
    return found


def _row_figures(row, header: ReportHeader):
    return text.figures(row, decimal=header.decimal, thousands=header.thousands)


def text_lookup(pdf: Path, header: ReportHeader, candidate: Candidate) -> Verdict:
    """Check 0: the cited printed value is on the label's row, in the cited column, of the text layer."""

    def refuse(reason: str, **more) -> Verdict:
        return Verdict(False, "0", f"text_lookup:{reason}", {"page": candidate.page, **more})

    if not text.has_text_layer(pdf, candidate.page):
        return refuse("no_text_layer")
    rows = text.rows(pdf, candidate.page)
    indices = _label_rows(rows, candidate.label, header)
    if not indices:
        return refuse("label_not_on_page", label=candidate.label)
    seen = None
    other = None
    unknown = None
    for i in indices:
        edges = _column_edges(rows, i, header)
        if edges is None:
            unknown = unknown or rows[i].text
            continue
        want = printed.normalise(candidate.printed, thousands=header.thousands)
        edge = edges[candidate.column]
        for figure in _row_figures(rows[i], header):
            if printed.normalise(figure.text, thousands=header.thousands) != want:
                continue
            detail = {"page": candidate.page, "row": rows[i].text, "column": candidate.column,
                      "column_edge": edge, "figure_edge": figure.x1}
            if abs(figure.x1 - edge) <= COLUMN_TOLERANCE_PT:
                return Verdict(True, "0", None, detail)
            other = other or detail
        seen = seen or rows[i].text
    if other is not None:
        return Verdict(False, "0", "text_lookup:value_in_other_column", other)
    if seen is None:
        return refuse("column_unknown", row=unknown)
    return refuse("value_not_in_row", row=seen, column=candidate.column)
