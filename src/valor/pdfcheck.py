"""``valor check-pdf``: does the printed report meet what the spec asks of it (spec, "PDF report").

Deterministic and blind to the note: it reads the PDF the way ``pdfmap`` does (the invisible markers
the renderer wrote, the lines of each page, the fonts, the keywords) and says, rule by rule, what is
wrong. Any finding blocks delivery. The rules, with their codes:

* the note: the hash in the PDF is the one ``check.json`` recorded, and that check passed
  (``pdf_without_note_hash``, ``note_not_checked``, ``note_hash_differs``), and the run file is the
  one that check was made against (``run_changed_since_check``);
* the summary: it starts on page 1, ends on page 2 at the latest, and the report starts after it on
  a page of its own (``summary_missing``, ``summary_not_first_page``, ``summary_too_long``,
  ``report_missing``, ``report_not_on_fresh_page``); the marks legend is in it (``legend_missing``);
* the tables: each begins and ends on the same page (``table_split``, ``table_anchor_missing``), but for
  the parts of a long list (``printlook.FLOWING``), which may run on to the next page between two rows;
  and one that needs it, by the run's own text of it (``pdfreport.needs_landscape``), is on a landscape
  page (``wide_table_in_portrait``);
* the pages: fonts embedded (``fonts_not_embedded``), no text outside the margins
  (``text_outside_margins``), no blank page (``blank_page``), no heading as the last line of a page
  (``heading_ends_page``), and in the footer the company, the date of the data and the page number
  (``footer_wrong``);
* the numbers: the page is read back and every number it prints is one that ``check-note`` counted
  among the numbers of the note, as many times (``pdf_number_unowned``), and it holds no picture
  (``pdf_image_found``). This is the second door: whatever way of writing a note ``check-note`` and the
  printer read differently, a figure that nobody read cannot come out in the report.

The markers are trusted only as the renderer writes them (``pdfmap.is_marker_span``: a span of 0.1 pt
that holds nothing but markers): the same text at any other size is page text, it anchors nothing and
its digits are counted like any other.

Known residue, on the safe side (m-10): ``check-note`` counts every digit of a code line wider than
the page, which the page clips (even in the middle of a number). The overcount of ``printed_numbers`` is never
reported (only a number printed *more* often than counted is), so it cannot make a report pass; the line
itself fails with ``text_outside_margins`` and the half number it leaves with ``pdf_number_unowned``, and
the author shortens the line.
"""

from __future__ import annotations

import hashlib
import re
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

from valor.marks import LEGEND_ES_V1
from valor.passages import ANNEX_TITLE
from valor.pdfmap import Line, PageMap, read_lines, read_page_map
from valor.pdfreport import (
    FOOTER_PT,
    HEADING_PT,
    MARGIN_MM,
    columns_of,
    legend_items,
    legend_text,
    masthead_line,
    needs_landscape,
)
from valor.printchart import ANCHOR, chart_text
from valor.printlook import FLOWING
from valor.report import table_base
from valor.template import template_version
from valor.tokens import numeric_tokens

CHECK_FORMAT = "valor-pdfcheck/1"
SUMMARY_PAGES = 2
SPARSE_SHARE = 0.25  # of the text height of a page: under it the summary's second page is nearly empty
MM = 72 / 25.4
TOLERANCE_PT = 1.0  # rounding of the layout engine, not a licence to overflow

# The legend as the renderer writes it (``pdfreport.legend_html``): a line that only says «Marcas.» is not it.
LEGEND_LINE = legend_text(LEGEND_ES_V1.items())


def legend_line(run: dict[str, Any]) -> str:
    """The legend the summary has to carry for this run: the fixed one of a version-1 run, the marks of
    ``run['legend']`` for a version-2 one (``""`` when it has none: nothing is asked for)."""
    return LEGEND_LINE if template_version(run) == 1 else legend_text(legend_items(run))


class PdfCheckError(Exception):
    """The file cannot be checked at all; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class PdfFinding:
    code: str
    message: str
    page: int | None = None
    table: str | None = None

    def as_json(self) -> dict[str, Any]:
        return {key: value for key, value in (("code", self.code), ("page", self.page),
                                              ("table", self.table), ("message", self.message))
                if value is not None}


@dataclass
class PdfCheck:
    findings: list[PdfFinding] = field(default_factory=list)
    warnings: list[PdfFinding] = field(default_factory=list)  # to look at: they block nothing
    pages: int = 0
    landscape_pages: list[int] = field(default_factory=list)
    summary_pages: list[int] | None = None  # [first, last]
    report_start: int | None = None
    tables: dict[str, list[int]] = field(default_factory=dict)  # name -> [start page, end page]
    fonts_embedded: bool = False
    note_sha256: str | None = None
    pdf_sha256: str = ""  # of the file judged: a verdict that is not of the PDF in hand proves nothing

    @property
    def ok(self) -> bool:
        return not self.findings

    def as_json(self) -> dict[str, Any]:
        return {"format": CHECK_FORMAT, "ok": self.ok, "pages": self.pages,
                "landscape_pages": self.landscape_pages, "summary_pages": self.summary_pages,
                "report_start": self.report_start, "tables": self.tables,
                "fonts_embedded": self.fonts_embedded, "note_sha256": self.note_sha256,
                "pdf_sha256": self.pdf_sha256, "findings": [f.as_json() for f in self.findings],
                "warnings": [w.as_json() for w in self.warnings]}


def _note_findings(pages: PageMap, check: dict[str, Any] | None, run_sha256: str) -> list[PdfFinding]:
    if (not isinstance(check, dict) or not check.get("ok") or not check.get("note_sha256")
            or not isinstance(check.get("printed_numbers"), dict)):
        return [PdfFinding("note_not_checked", "there is no passing check-note result for this run (one "
                           "that does not count the printed numbers is from an older check-note): the "
                           "PDF cannot be delivered until the note it prints has passed it")]
    if pages.note_sha256 is None:
        return [PdfFinding("pdf_without_note_hash", "the PDF does not say which note it was made from "
                           "(render it with `valor render-pdf`)")]
    if pages.note_sha256 != check["note_sha256"]:
        return [PdfFinding("note_hash_differs", "the PDF was made from another note than the one "
                           f"check-note passed (PDF {pages.note_sha256[:12]}, "
                           f"check {check['note_sha256'][:12]})")]
    if check.get("run_sha256") != run_sha256:
        return [PdfFinding("run_changed_since_check", "the run file is not the one check-note checked the "
                           "note against (its hash differs): run check-note again and print again")]
    return []


def _summary_findings(pages: PageMap, lines: list[Line], legend: str = LEGEND_LINE) -> list[PdfFinding]:
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    report = pages.page_of("S", "report", "start")
    out = []
    if first is None or last is None:
        out.append(PdfFinding("summary_missing", "the PDF has no summary: its start or end marker is "
                              "not there"))
    else:
        if first != 1:
            out.append(PdfFinding("summary_not_first_page", f"the summary starts on page {first}, not "
                                  "on page 1", page=first))
        if last > SUMMARY_PAGES:
            out.append(PdfFinding("summary_too_long", f"the summary runs to page {last}: it has to fit "
                                  f"pages 1-{SUMMARY_PAGES}; shorten it, never the font", page=last))
        if report is not None and report <= last:
            out.append(PdfFinding("report_not_on_fresh_page", f"the report starts on page {report}, "
                                  f"where the summary ends (page {last})", page=report))
        shown = " ".join(line.text for line in sorted(lines, key=lambda line: (line.page, line.y0, line.x0))
                         if first <= line.page <= last and abs(line.size - FOOTER_PT) > 0.05)
        if legend and " ".join(legend.split()) not in " ".join(shown.split()):  # however wrapped
            out.append(PdfFinding("legend_missing", "the marks legend is not on the summary pages"))
    if report is None:
        out.append(PdfFinding("report_missing", "the PDF has no report: its start marker is not there"))
    return out


def _summary_warnings(pages: PageMap, lines: list[Line],
                      sizes: list[tuple[float, float]]) -> list[PdfFinding]:
    """A summary may take two pages, but one that goes over by little leaves the second nearly empty."""
    last = pages.page_of("S", "summary", "end")
    if pages.page_of("S", "summary", "start") != 1 or last != SUMMARY_PAGES:
        return []
    height = sizes[last - 1][1]
    reach = max((line.y1 for line in lines if line.page == last and not _is_footer(line, height)),
                default=0.0)
    if reach - MARGIN_MM[0] * MM >= SPARSE_SHARE * (height - (MARGIN_MM[0] + MARGIN_MM[2]) * MM):
        return []
    return [PdfFinding("summary_page_two_sparse", f"page {last} holds only the last few lines of the "
                       "summary and is nearly empty: shorten the summary so that it ends on page 1",
                       page=last)]


def _table_findings(pages: PageMap, run: dict[str, Any]) -> tuple[dict[str, list[int]], list[PdfFinding]]:
    names = sorted({name for kind, name, _ in pages.anchors if kind == "T"})
    tables, out = {}, []
    for name in names:
        start, end = pages.page_of("T", name, "start"), pages.page_of("T", name, "end")
        if start is None or end is None:
            out.append(PdfFinding("table_anchor_missing", f"table {name}: its "
                                  f"{'start' if start is None else 'end'} marker is not in the PDF",
                                  page=start or end, table=name))
        else:
            tables[name] = [start, end]
            if start != end and table_base(name) not in FLOWING:
                out.append(PdfFinding("table_split", f"table {name} begins on page {start} and ends on "
                                      f"page {end}", page=start, table=name))
            tables_of_run = run.get("tables", {})  # a paged table (compare_1) may be kept as its base
            block = tables_of_run.get(name, tables_of_run.get(table_base(name), ""))
            if needs_landscape(block) and start not in pages.landscape:
                out.append(PdfFinding("wide_table_in_portrait",
                                      f"table {name} has {columns_of(block)} columns "
                                      f"and is on portrait page {start}: it goes on a landscape page",
                                      page=start, table=name))
    return tables, out


def _is_footer(line: Line, height: float) -> bool:
    return abs(line.size - FOOTER_PT) < 0.05 and line.y0 >= height - MARGIN_MM[2] * MM


def _footer_text(lines: list[Line]) -> str:
    """The footer as it is read: one margin box after another, from the left, each from its first line to
    its last (a long name wraps a box). The boxes sit side by side, so the lines whose widths overlap are
    those of one box."""
    boxes: list[list[Line]] = []
    edge = 0.0
    for line in sorted(lines, key=lambda line: line.x0):
        if not boxes or line.x0 >= edge:
            boxes.append([])
        boxes[-1].append(line)
        edge = max(edge, line.x1)
    return "\n".join(line.text for box in boxes for line in sorted(box, key=lambda line: (line.y0, line.x0)))


def _says(text: str, piece: str) -> bool:
    """Whether ``text`` holds ``piece`` whole (no digit before or after it), however its lines break: at a
    space, or inside a word after a hyphen or a slash."""
    words = (re.sub(r"(\\-|[/‐–—])", "\\1\n?", re.escape(word)) for word in piece.split())
    pattern = r"\s+".join(words)
    return re.search(rf"(?<!\d){pattern}(?!\d)", text) is not None


def _page_findings(pages: PageMap, lines: list[Line], sizes: list[tuple[float, float]],
                   run: dict[str, Any]) -> list[PdfFinding]:
    top, right, bottom, left = (m * MM for m in MARGIN_MM)
    out: list[PdfFinding] = []
    for number, (width, height) in enumerate(sizes, start=1):
        mine = [line for line in lines if line.page == number]
        footer = [line for line in mine if _is_footer(line, height)]
        body = [line for line in mine if line not in footer]
        out += _margins(number, width, height, body, footer, (top, right, bottom, left))
        if not body:
            out.append(PdfFinding("blank_page", f"page {number} has no text", page=number))
        else:
            last = max(body, key=lambda line: (line.y1, line.x0))
            if last.bold and last.size >= HEADING_PT:
                out.append(PdfFinding("heading_ends_page", f"page {number} ends with the heading "
                                      f"«{last.text[:60]}», away from what it introduces", page=number))
        text = _footer_text(footer)
        wanted = [run["company"], f"datos a {run['as_of']}", f"pág. {number} de {pages.pages}"]
        if not all(_says(text, piece) for piece in wanted):
            out.append(PdfFinding("footer_wrong", f"the footer of page {number} should say "
                                  f"{' / '.join(wanted)}; it says «{' '.join(text.split())}»", page=number))
    return out


def _margins(number: int, width: float, height: float, body: list[Line], footer: list[Line],
             margins: tuple[float, float, float, float]) -> list[PdfFinding]:
    top, right, bottom, left = margins
    limits = (left - TOLERANCE_PT, top - TOLERANCE_PT, width - right + TOLERANCE_PT,
              height - bottom + TOLERANCE_PT)
    out = []
    for line in body:
        if line.x0 < limits[0] or line.y0 < limits[1] or line.x1 > limits[2] or line.y1 > limits[3]:
            out.append(PdfFinding("text_outside_margins", f"page {number}: «{line.text[:60]}» lies outside "
                                  "the margins", page=number))
            break
    for line in footer:
        if line.x0 < limits[0] or line.x1 > limits[2] or line.y1 > height:
            out.append(PdfFinding("text_outside_margins", f"page {number}: the footer «{line.text[:60]}» "
                                  "lies outside the page", page=number))
            break
    return out


def _legend_lines(lines: list[Line], sizes: list[tuple[float, float]],
                  legend: str = LEGEND_LINE) -> set[int]:
    """The indexes of the lines that hold the marks legend, as ``legend_missing`` finds it (the whole of
    ``legend``, the line the run asks for, however wrapped). The legend is the engine's own text, taken
    from the run, not the note's: its digits (the ``1`` of ``P¹``) are no figure of the note, and
    ``check-note`` never counted them. A legend that is not there is ``legend_missing``'s to say, and
    nothing is left out. They are compared without spaces: a line that breaks after a hyphen has none
    there."""
    heights = {number: height for number, (_, height) in enumerate(sizes, start=1)}
    order = sorted((i for i, line in enumerate(lines) if not _is_footer(line, heights.get(line.page, 0.0))),
                   key=lambda i: (lines[i].page, lines[i].y0, lines[i].x0))
    flat, spans = "", []
    for i in order:
        text = "".join(lines[i].text.split())
        if not text:
            continue
        spans.append((i, len(flat), len(flat) + len(text)))
        flat += text
    wanted = "".join(legend.split())
    if not wanted:
        return set()
    at = flat.find(wanted)
    if at < 0:
        return set()
    end = at + len(wanted)
    return {i for i, start, stop in spans if start >= at and stop <= end}


def _number_findings(lines: list[Line], sizes: list[tuple[float, float]],
                     printed: dict[str, int], legend: str = LEGEND_LINE, own: str = "",
                     masthead: str = "") -> list[PdfFinding]:
    """The second door. The numbers of the page, read back from the PDF with the tokenizer of
    ``check-note``, against ``printed`` (what ``check-note`` counted among the numbers the printer
    prints, from the note and the run alone, not from the PDF): a number the page prints more often
    than that is a figure no one read. The footer is left out, and so is the line under the title, which
    is the run's (``masthead_line``) and is found like the legend; the digits are compared without their
    sign, because a sign can come out of the page glued to a word or apart from it. ``own``: the words of the
    charts, when the page has them, whose numbers are the engine's."""
    left, seen, out = Counter(printed), set(), []
    left.update(t.text.lstrip("-−+") for t in numeric_tokens(own))
    legend_at = _legend_lines(lines, sizes, legend) | _legend_lines(lines, sizes, masthead)
    for number, (_, height) in enumerate(sizes, start=1):
        page = "\n".join(line.text for i, line in enumerate(lines)
                         if line.page == number and not _is_footer(line, height) and i not in legend_at)
        for token in numeric_tokens(page):
            digits = token.text.lstrip("-−+")
            if left.get(digits, 0) > 0:
                left[digits] -= 1
            elif digits not in seen:
                seen.add(digits)
                out.append(PdfFinding(
                    "pdf_number_unowned", f"page {number} prints {digits!r} more often than the note shows "
                    "it, as check-note read it: the printer and the checker read the note differently "
                    "(a comment that holds an anchor, a numeric entity, a list that renumbers itself, "
                    "digits split by a comment)", page=number))
    return out


def _image_findings(pages: PageMap) -> list[PdfFinding]:
    return [PdfFinding("pdf_image_found", f"page {number} holds a picture: a report is text and the tables "
                       "of the engine, and the digits of a picture are ones nobody read", page=number)
            for number in pages.images]


def check_pdf(pdf: bytes, check: dict[str, Any] | None, run: dict[str, Any],
              run_sha256: str) -> PdfCheck:
    """The verdict on ``pdf`` against ``check`` (the content of ``<stem>.check.json``, or ``None`` if
    there is none) and ``run`` (the company and date that the footer has to say). ``run_sha256`` is the
    hash of the run file as it is now: the check must have been made against that very file."""
    if not pdf.startswith(b"%PDF-"):
        raise PdfCheckError("pdf_unreadable", "the file is not a PDF")
    try:
        pages = read_page_map(pdf)
        sizes, lines = read_lines(pdf)
    except (RuntimeError, ValueError) as exc:  # PyMuPDF's errors for a damaged file
        raise PdfCheckError("pdf_unreadable", f"the PDF cannot be read ({exc})") from exc
    result = PdfCheck(pages=pages.pages, landscape_pages=list(pages.landscape),
                      fonts_embedded=pages.fonts_embedded, note_sha256=pages.note_sha256,
                      pdf_sha256=hashlib.sha256(pdf).hexdigest(),
                      report_start=pages.page_of("S", "report", "start"))
    first, last = pages.page_of("S", "summary", "start"), pages.page_of("S", "summary", "end")
    if first is not None and last is not None:
        result.summary_pages = [first, last]
    legend = legend_line(run)
    note_findings = _note_findings(pages, check, run_sha256)
    result.findings += note_findings
    result.findings += _summary_findings(pages, lines, legend)
    result.warnings = _summary_warnings(pages, lines, sizes)
    result.tables, table_findings = _table_findings(pages, run)
    result.findings += table_findings
    if not pages.fonts_embedded:
        result.findings.append(PdfFinding("fonts_not_embedded", "some font of the PDF is not embedded"))
    result.findings += _page_findings(pages, lines, sizes, run)
    if not note_findings:  # with no valid check there is nothing to compare the page with
        assert check is not None
        # The charts go before the first of these tables in the report; the summary has none.
        drawn = result.report_start is not None and any(
            table_base(name) == ANCHOR and at[0] >= result.report_start for name, at in result.tables.items())
        cited = check.get("counts", {}).get("passages")
        if cited and not any(ANNEX_TITLE in line.text for line in lines):
            result.findings.append(PdfFinding(
                "passages_annex_missing",
                f"the note has passages and the PDF does not print «{ANNEX_TITLE}», "
                "where they go: print it again with render-pdf"))
        result.findings += _number_findings(lines, sizes, check["printed_numbers"], legend,
                                            chart_text(run) if drawn else "", masthead_line(run))
    result.findings += _image_findings(pages)
    return result
