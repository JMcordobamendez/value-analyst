"""The PDF report: the checked note, printed (spec, "PDF report").

``render_pdf(text, run)`` turns the note into HTML with a fixed stylesheet and prints it with
WeasyPrint (decision 0004). What the spec asks of the page is built in, and ``check-pdf`` reads it
back:

* the first section of the note, «Resumen», is the summary: pages 1-2, followed by a page break, with
  the marks legend at its end; the rest of the report starts on a fresh page;
* every engine table (a block of ``tablesyntax``: ``<!-- valor-table:NAME -->`` to its closing tag) is one
  ``div.tbl`` with its caption and footnotes, never broken across pages (``break-inside: avoid``);
  the engine already cut the ones that would not fit a page (``report.BLOCK_BUDGET``);
* a table of ``WIDE_COLUMNS`` columns or more (the ten-year tables) goes on landscape pages, with the
  headings that introduce it;
* an invisible marker ``⟦T:<name>:start⟧`` / ``⟦T:<name>:end⟧`` is written inside each table's wrapper,
  and ``⟦S:summary:start/end⟧`` and ``⟦S:report:start⟧`` around the summary and the report, so
  PyMuPDF can say on which page each begins and ends;
* the hash of the note travels in the PDF's keywords, so ``check-pdf`` can tell the PDF was made from
  the note the check saw.
"""

from __future__ import annotations

import html
import re
from bisect import bisect_left
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from valor import __version__
from valor.marks import LEGEND_ES_V1
from valor.notecheck import comment_spans, note_hash
from valor.passages import annex_html, inline, read
from valor.printchart import ANCHOR, GAP_PT, charts_html
from valor.printlook import (
    FLOWING,
    cards_html,
    dress,
    dress_cells,
    dress_summary,
    flow_html,
    numbered_headings,
    tiles,
)
from valor.printrefs import Label, labels_of
from valor.report import OLD_PRICE, table_base
from valor.tablesyntax import TABLE_CLOSE, TABLE_OPEN, table_blocks
from valor.template import template_version
from valor.tokens import BLANKS

if TYPE_CHECKING:
    from markdown_it import MarkdownIt

FONT_DIR = Path(__file__).parent / "data" / "fonts"
WIDE_COLUMNS = 8  # a table with fewer columns (label + six years) never goes landscape
WIDE_TABLE_PT = 7  # their type size: a landscape page holds 43 lines of it (see report.BLOCK_BUDGET)
LONG_WORD = 30  # a word this long, with no digit in it, may break anywhere: no column can hold it
HASH_WORD = re.compile(rf"(?<![0-9A-Za-z])[0-9a-f]{{{LONG_WORD},}}(?![0-9A-Za-z])")  # a file hash
BREAK_POINT = re.compile(r"(?<=[a-f])(?=[0-9a-f])|(?<=[0-9])(?=[a-f])")  # anywhere but between two digits
CELL = re.compile(r"<(t[dh])([^>]*)>(.*?)</\1>")
HASH_KEY = "valor-note-sha256="
# (file, family, weight, style). The text is set in Noto; a sign it has not (✓, the brackets of the markers)
# comes from DejaVu, which was the only family before.
FONTS = (("NotoSans-Regular.ttf", "ValorText", "normal", "normal"),
         ("NotoSans-Bold.ttf", "ValorText", "bold", "normal"),
         ("NotoSans-Italic.ttf", "ValorText", "normal", "italic"),
         ("NotoSerif-Bold.ttf", "ValorSerif", "bold", "normal"),
         ("DejaVuSans.ttf", "ValorSans", "normal", "normal"),
         ("DejaVuSans-Bold.ttf", "ValorSans", "bold", "normal"))
SANS, SERIF = '"ValorText", "ValorSans"', '"ValorSerif", "ValorSans"'
INK, MUTED, FAINT, RULE = "#1f2733", "#5a6472", "#7b8492", "#d5dae1"
ACCENT, PALE, WARM, LINK, WASH = "#1b3a5c", "#9db3cb", "#a8501f", "#3f638c", "#f4f6f9"
MARGIN_MM = (18, 16, 20, 16)  # top, right, bottom, left: ``check-pdf`` measures against the same
PAGE_MARGIN = " ".join(f"{m}mm" for m in MARGIN_MM)
FOOTER_PT = 7.5  # no other text of the report is this size, which is how ``check-pdf`` finds the footer
HEADING_PT = 9.5  # the smallest heading; body text is 9 pt and table captions 9 pt bold
LEGEND_TITLE = "Marcas."
MARKER_PT = 0.1  # the size the markers are printed at: ``check-pdf`` trusts a marker only at this size
MARKER = re.compile(r"⟦([TS]):([a-z0-9_]+):(start|end)⟧")
FENCE = re.compile(r"^ {0,3}(`{3,}|~{3,})(.*)$")  # a backtick fence carries no backtick in its info
HEADING_OPEN = re.compile(r"(#{1,6})[ \t]+")
HEADING_ELEMENT = re.compile(r"<h([1-6])>.*?</h\1>", re.S)


class PdfError(Exception):
    """The note cannot be printed; ``code`` is the vocabulary of the JSON error, ``at`` the place in
    the note, when there is one."""

    def __init__(self, code: str, message: str, at: int = 0):
        super().__init__(message)
        self.code, self.at = code, at


def marker(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟧</span>'


def css_string(text: str) -> str:
    """``text`` as a CSS string that cannot end early: quotes, backslashes, line ends and ``<`` (so
    that no ``</style>`` can be written in it) are escaped."""
    out = text.replace("\\", "\\\\").replace('"', '\\"').replace("<", "\\3C ")
    return '"' + re.sub(r"[\r\n\f]", " ", out) + '"'


def font_faces() -> str:
    return "\n".join(f'@font-face {{ font-family: "{family}"; font-weight: {weight}; font-style: {style}; '
                     f'src: url("{(FONT_DIR / name).as_uri()}"); }}' for name, family, weight, style in FONTS)


def stylesheet(run: dict[str, Any], footer_date: str) -> str:
    left = f"{run['company']}" + (f" ({run['ticker']})" if run.get("ticker") else "")
    footer = f'font: {FOOTER_PT}pt {SANS}; color: {MUTED}; ' \
             "vertical-align: top; padding-top: 14pt"
    return f"""
{font_faces()}
@page {{ size: A4; margin: {PAGE_MARGIN};
        @bottom-left {{ content: {css_string(left)}; {footer}; }}
        @bottom-center {{ content: {css_string(footer_date)}; {footer}; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages); {footer}; }} }}
@page wide {{ size: A4 landscape; margin: {PAGE_MARGIN}; }}
@page port {{ size: A4; margin: {PAGE_MARGIN}; }}
body {{ font-family: {SANS}; font-size: 9pt; line-height: 1.5; color: {INK}; }}
h1 {{ font: bold 24pt/1.15 {SERIF}; color: {ACCENT}; margin: 0; }}
h2 {{ font: bold 15pt/1.2 {SERIF}; color: {ACCENT}; margin: 20pt 0 7pt; padding-top: 7pt;
      border-top: 1.2pt solid {ACCENT}; }}
h3 {{ font-size: 11pt; line-height: 1.3; color: {ACCENT}; margin: 13pt 0 4pt; }}
h4, h5, h6 {{ font-size: {HEADING_PT}pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
h2 .n {{ color: {WARM}; margin-right: 3pt; }}
p {{ margin: 0 0 6pt; orphans: 2; widows: 2; }}
ul, ol {{ margin: 0 0 6pt; padding-left: 14pt; }}
li {{ margin-bottom: 1.5pt; }}
blockquote {{ margin: 0 0 5pt 8pt; padding-left: 8pt; border-left: 1.5pt solid {RULE}; color: {MUTED}; }}
code {{ font-family: {SANS}; background: {WASH}; }}
a {{ color: inherit; text-decoration: none; }}
section.summary {{ break-after: page; }}
section.summary h2 {{ font: bold 7pt/1.3 {SANS}; letter-spacing: 1.2pt; text-transform: uppercase;
  color: {WARM};
                      border: 0; padding: 0; margin: 10pt 0 3pt; }}
.masthead {{ border-bottom: 1.6pt solid {ACCENT}; padding-bottom: 7pt; }}
.over {{ font-size: 7pt; letter-spacing: 1.2pt; text-transform: uppercase;
  color: {MUTED}; margin-bottom: 2pt; }}
.lede {{ font-size: 10pt; line-height: 1.5; margin-bottom: 9pt; }}
.runin {{ color: {ACCENT}; }}
.legend {{ margin-top: 9pt; padding-top: 5pt; border-top: 0.5pt solid {RULE}; font-size: 6.5pt;
           line-height: 1.35; color: {MUTED}; }}
.anchor {{ font: normal {MARKER_PT}pt/1 "ValorSans"; color: transparent; display: block; }}
.cite, .src {{ font-size: 7pt; color: {LINK}; }}
.jud {{ display: block; break-before: avoid; font-size: 7pt; line-height: 1.4; color: {MUTED};
  margin: 1.5pt 0 3.5pt; }}
.aside {{ font-size: 7pt; color: {MUTED}; }}
.fig {{ white-space: nowrap; }}
.mk {{ font-size: 5.5pt; color: {FAINT}; }}
.fn {{ font-size: 5.5pt; color: {MUTED}; }}
.nil {{ color: {FAINT}; }}
.t-ffo tr:has(td:first-child strong) > td {{ font-weight: bold; border-top: 0.9pt solid {ACCENT}; }}
.t-ffo td .mk, .t-ffo td .fn {{ font-weight: normal; }}
.figs {{ font-size: 7.8pt; color: {MUTED}; }}
div.tbl {{ break-inside: avoid; margin: 4pt 0 11pt; }}
div.keep {{ break-inside: avoid; }}
main > div.wide {{ page: wide; }}
main > div.port {{ page: port; }}
div.tbl > p:first-of-type, p.cap {{ font-weight: bold; color: {ACCENT}; margin: 0 0 3pt;
  break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8pt; line-height: 1.3; }}
div.wide table, table.dense {{ font-size: {WIDE_TABLE_PT}pt; }}
div.wide table {{ line-height: 1.2; }}
th, td {{ padding: 2pt 3pt; border-bottom: 0.4pt solid {RULE}; vertical-align: top; }}
div.wide th, div.wide td {{ padding: 1pt 2pt; }}
div.tbl:not(.t-graham) > table.dense, .t-identity table {{ line-height: 1.2; }}
table.dense td, table.dense th, .t-identity td {{ padding: 1.2pt 3pt; }}
td.long, th.long {{ overflow-wrap: anywhere; }}
th {{ border-bottom: 0.9pt solid {ACCENT}; color: {ACCENT}; text-align: left; vertical-align: bottom; }}
thead {{ break-after: avoid; }}
tr {{ break-inside: avoid; }}
div.tbl ul, ul.notes {{ list-style: none; margin: 4pt 0 0; padding: 0; font-size: 6.8pt; line-height: 1.35;
                       color: {MUTED}; }}
div.tbl li, ul.notes li {{ margin: 0 0 1pt; }}
div.wide .tbl ul {{ line-height: 1.2; margin-top: 3pt; }}
div.flow {{ margin: 4pt 0 11pt; }}
td.partnotes {{ border-bottom: 0.9pt solid {RULE}; background: {WASH}; }}
td.partnotes ul.notes {{ margin: 0; }}
.q {{ break-inside: avoid; border-left: 2pt solid {RULE}; padding: 0 0 0 8pt; margin: 0 0 9pt;
  overflow-wrap: anywhere; }}
.q .qh {{ font-size: 7pt; color: {MUTED}; margin-bottom: 1.5pt; }}
.q .qh b {{ color: {WARM}; font-size: 9pt; margin-right: 4pt; }}
.q p {{ font-size: 8.5pt; line-height: 1.45; margin: 0 0 2pt; }}
.q p.ask {{ font-size: 8pt; color: {MUTED}; }}
.q ul.notes {{ margin-top: 2pt; }}
.q.moved {{ border-left-color: {WARM}; background: {WASH}; padding-top: 3pt; padding-bottom: 2pt; }}
.theses p {{ font-size: 8.5pt; background: {WASH}; padding: 5pt 7pt; margin: 0 0 5pt; break-inside: avoid; }}
.tiles {{ display: grid; grid-template-columns: 1fr 1fr 1fr; gap: 5pt; margin: 2pt 0 5pt; }}
.t-summary_figures ul.notes {{ columns: 2; column-gap: 12pt; }}
.tile {{ background: {WASH}; border-top: 1.4pt solid {ACCENT}; padding: 3.5pt 7pt 4pt; }}
.tile .v {{ font-size: 15pt; line-height: 1.2; font-weight: bold; color: {ACCENT}; }}
.tile .v .mk, .tile .v .fn {{ font-size: 6pt; font-weight: normal; }}
.tile .v.none {{ color: {FAINT}; }}
.tile .l {{ font-size: 7pt; line-height: 1.3; color: {INK}; }}
.t-unknowns table, .t-sources table, .t-printed_measures table, .t-graham table
  {{ table-layout: fixed; font-size: 7.3pt; line-height: 1.25; }}
.t-restatements table {{ font-size: 7.3pt; line-height: 1.25; }}
.t-unknowns td:nth-child(4), .t-sources td:nth-child(4) {{ overflow-wrap: anywhere; }}
.t-unknowns td:nth-child(4) {{ font-size: 6pt; color: {MUTED}; }}
.t-unknowns th:nth-child(1) {{ width: 34%; }} .t-unknowns th:nth-child(3) {{ width: 12%; }}
.t-unknowns th:nth-child(4) {{ width: 17%; }}
.t-sources th:nth-child(1) {{ width: 26.5%; }} .t-sources th:nth-child(2) {{ width: 6%; }}
.t-sources th:nth-child(3) {{ width: 11%; }} .t-sources th:nth-child(4) {{ width: 20.5%; }}
.t-printed_measures th:nth-child(1) {{ width: 22%; }} .t-printed_measures th:nth-child(2) {{ width: 6%; }}
.t-printed_measures th:nth-child(3) {{ width: 13%; }} .t-printed_measures th:nth-child(4) {{ width: 13%; }}
.t-printed_measures th:nth-child(6) {{ width: 8%; }}
.t-printed_measures th:nth-child(5):last-child {{ width: 8%; }}
.t-graham th:nth-child(1) {{ width: 31%; }} .t-graham th:nth-child(2) {{ width: 13%; }}
.t-graham th:nth-child(5) {{ width: 12%; }}
.theses + ul.notes {{ margin-bottom: 8pt; }}
.two {{ display: grid; grid-template-columns: 2fr 3fr; gap: 8pt; margin: 0 0 7pt; break-inside: avoid; }}
.two p {{ margin: 0; padding: 6pt 8pt; background: {WASH}; border-left: 2pt solid {ACCENT};
  font-size: 8.5pt; }}
.two p + p {{ border-left-color: {WARM}; }}
.charts {{ break-inside: avoid; margin: 5pt 0 13pt; }}
.charts .row {{ display: flex; gap: {GAP_PT}pt; }}
.chart {{ flex: 1 1 0; min-width: 0; }}
.ct {{ font-size: 8pt; font-weight: bold; color: {ACCENT}; line-height: 1.25; }}
.cu, .cn {{ font-size: 6.5pt; color: {MUTED}; line-height: 1.3; }}
.plot {{ position: relative; margin-top: 3pt; }}
.plot div {{ position: absolute; }}
.zero {{ left: 0; right: 0; border-top: 0.5pt solid {FAINT}; }}
.bar {{ background: {ACCENT}; }}
.bar.up {{ border-radius: 1.5pt 1.5pt 0 0; }}
.bar.down {{ border-radius: 0 0 1.5pt 1.5pt; }}
.bar.old {{ background: {PALE}; }}
.val, .yr {{ font-size: 6.2pt; line-height: 1.3; text-align: center; white-space: nowrap; }}
.yr {{ font-size: 5.5pt; color: {MUTED}; }}
"""


def _md() -> MarkdownIt:
    """The Markdown of the note: CommonMark with tables, and nothing that shows what ``check-note`` did
    not read. Raw HTML is off; a picture (``![](url)``) is not drawn, because a number painted in it
    would be one nobody read; an entity (``&#x34;``) is not decoded, because it could write a digit
    that the tokenizer did not see. Both come out as the text that was typed."""
    from markdown_it import MarkdownIt  # 0.25 s: the commands that do not print never load it

    return MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image", "entity"])


def url_fetcher():
    """The PDF reads the bundled fonts of its stylesheet, by their exact addresses, and nothing
    else: no other ``file:`` URL, no network."""
    from weasyprint.urls import URLFetcher

    allowed = {(FONT_DIR / name).as_uri() for name, *_ in FONTS}

    class FontsOnly(URLFetcher):
        def fetch(self, url, headers=None):
            if url not in allowed:
                raise ValueError(f"the PDF fetches nothing but its own fonts: {url}")
            return super().fetch(url, headers)

    return FontsOnly(allowed_protocols=("file",))


def strip_comments(text: str) -> str:
    """The note without its HTML comments: the table blocks (the engine's ``<!-- valor-table:NAME -->``
    ... ``<!-- /valor-table:NAME -->``) are set aside first, then each comment runs from its ``<!--``
    to the first ``-->``. What is left of ``<!--valor:...-->120 M USD ✓<!--/valor-->`` is the text
    between its two comments. Refused with a ``PdfError``: a comment that holds a table block
    (``table_in_comment``: the table would vanish from the report without a word) and a ``<!--``
    that is never closed (``unclosed_comment``: the rest of the note would be invisible to a reader
    of the source and visible on the page). Applying it twice gives the same text. The printer uses
    only this to drop comments, from the whole note, before it cuts it into summary, report and
    tables, and ``check-note`` asks it what the printer would refuse. Time proportional to the
    note."""
    blocks = list(table_blocks(text))
    parts, last = [], 0
    for start, end, _ in blocks:
        parts.append(text[last:start])
        parts.append(" " * (end - start))
        last = end
    parts.append(text[last:])
    blanked = "".join(parts)
    kept, outside, last = [], [], 0
    for a, b in comment_spans(blanked)[0]:  # one pairing of <!-- and -->, the checker's too
        if _blocks_between(blocks, a, b - 3):
            raise PdfError("table_in_comment", "a comment (<!-- ... -->) holds an engine table: the "
                           "table would be missing from the report; remove the comment or the table", a)
        kept.append(text[last:a])
        outside.append(blanked[last:a])
        last = b
    kept.append(text[last:])
    outside.append(blanked[last:])
    if "<!--" in "".join(outside):
        raise PdfError("unclosed_comment", "the note has a comment (<!--) that is never closed (-->): "
                       "close it or remove it before printing")
    return "".join(kept)


def _blocks_between(blocks: list[tuple[int, int, str]], a: int, b: int) -> list[tuple[int, int, str]]:
    """The table blocks that start inside ``blanked[a:b]``."""
    first = bisect_left(blocks, (a, -1, ""))
    last = bisect_left(blocks, (b, -1, ""))
    return blocks[first:last]


def prose_html(markdown: str, labels: Mapping[str, Label] | None = None) -> str:
    """A piece of the note as HTML (the comments are already gone: ``strip_comments``)."""
    return dress(_md().render(markdown), labels or {})


def columns_of(block: str) -> int:
    for line in block.splitlines():
        if line.startswith("|"):
            return len(line.strip().strip("|").split("|"))
    return 0


# The least a label takes, a character of 7 pt, the sides of a cell.
LABEL_PT, DIGIT_PT, CELL_PT = 118, 4.05, 8
PORTRAIT_PT = (210 - MARGIN_MM[1] - MARGIN_MM[3]) * 72 / 25.4


def needs_landscape(block: str) -> bool:
    """Whether a table goes on a landscape page: one of ``WIDE_COLUMNS`` columns or more whose figures, at
    the type size of a wide table, leave no room for the labels on a portrait one. Read from the text of
    the table alone, so ``check-pdf`` asks the same of the run."""
    rows = [[c.strip() for c in line.strip().strip("|").split("|")]
            for line in block.splitlines() if line.startswith("|") and not re.fullmatch(r"[|:\- ]+", line)]
    if not rows or len(rows[0]) < WIDE_COLUMNS:
        return False
    widths = [max(len(c) for c in column) for column in zip(*rows, strict=False)][1:]
    return LABEL_PT + sum(w * DIGIT_PT + CELL_PT for w in widths) > PORTRAIT_PT


def mark_long_cells(rendered: str) -> str:
    """A cell that holds a word of ``LONG_WORD`` characters or more and no digit gets ``class="long"``,
    and only in those may a word break anywhere (the stylesheet). A figure never breaks, however narrow
    its column, and neither does a word that has one inside (``insufficient_history:9_of_10_years``, in
    the comparison table): ``check-pdf`` reads the numbers back from the page, and half a number is not
    the number.

    A bare hexadecimal hash of that length (the id of a prospectus) is the exception, because it has
    digits and cannot be left to overflow: it gets a place to break between any two characters but two
    digits, so that no run of digits is ever cut in half and ``check-pdf`` still finds the same numbers."""
    def breakable(text: str) -> str:
        return HASH_WORD.sub(lambda word: BREAK_POINT.sub("<wbr>", word[0]), text)

    def mark(match: re.Match[str]) -> str:
        inner = "".join(part if part.startswith("<") else breakable(part)  # the text, never a tag
                        for part in re.split(r"(<[^>]*>)", match[3]))
        words = html.unescape(re.sub(r"<[^>]*>", "", match[3])).split()
        long = any(len(word) >= LONG_WORD and not re.search(r"\d", word) for word in words)
        if inner == match[3] and not long:
            return match[0]
        mark_as = ' class="long"' if long else ""
        return f"<{match[1]}{match[2]}{mark_as}>{inner}</{match[1]}>"

    return CELL.sub(mark, rendered)


def _inner(block: str, labels: Mapping[str, Label]) -> str:
    """The table of a block as HTML: its caption, its rows and its footnotes, without the two tags."""
    rendered = dress(_md().render("\n".join(block.splitlines()[1:-1])), labels)
    return dress_cells(mark_long_cells(rendered))


def _anchors(name: str) -> tuple[str, str]:
    return marker("T", name, "start"), marker("T", name, "end")


def table_html(name: str, block: str, labels: Mapping[str, Label] | None = None) -> str:
    inner, (start, end) = _inner(block, labels or {}), _anchors(name)
    if name == "summary_figures" and (cards := tiles(inner, (start, end))):
        return cards
    if columns_of(block) >= WIDE_COLUMNS and not needs_landscape(block):
        inner = inner.replace("<table>", '<table class="dense">', 1)
    return f'<div class="tbl t-{table_base(name)}">{start}{inner}{end}</div>'


@dataclass(frozen=True)
class Piece:
    kind: str  # "prose" | "table" | "flow" (the parts of a long list, printed as one)
    text: str  # the Markdown, or the table block
    name: str = ""
    parts: tuple[Piece, ...] = ()


def pieces(text: str) -> list[Piece]:
    out, last = [], 0
    for start, end, name in table_blocks(text):
        if text[last:start].strip():
            out.append(Piece("prose", text[last:start]))
        out.append(Piece("table", text[start:end], name))
        last = end
    if text[last:].strip():
        out.append(Piece("prose", text[last:]))
    return out


def joined(parts: list[Piece]) -> list[Piece]:
    """``parts`` with each run of tables of one long list (``FLOWING``) as a single piece."""
    out: list[Piece] = []
    for piece in parts:
        base = table_base(piece.name)
        if piece.kind != "table" or base not in FLOWING:
            out.append(piece)
        elif out and out[-1].kind == "flow" and out[-1].name == base:
            out[-1] = Piece("flow", out[-1].text, base, (*out[-1].parts, piece))
        else:
            out.append(Piece("flow", piece.text, base, (piece,)))
    return out


def list_html(piece: Piece, labels: Mapping[str, Label]) -> str:
    """A long list, or its parts one by one when it has not the shape of one."""
    inner = [_inner(part.text, labels) for part in piece.parts]
    anchors = [_anchors(part.name) for part in piece.parts]
    made = (cards_html(inner, anchors) if piece.name == "interrogation"
            else flow_html(piece.name, inner, anchors))
    return made or "".join(table_html(part.name, part.text, labels) for part in piece.parts)


def trailing_headings_start(rendered: str) -> int | None:
    """Where the run of headings that closes ``rendered`` begins (only white space between them), or None."""
    end, start = len(rendered.rstrip()), None
    for m in reversed(list(HEADING_ELEMENT.finditer(rendered))):
        if rendered[m.end():end].strip():
            break
        start = end = m.start()
    return start


def body_html(text: str, *, allow_wide: bool, lead: str = "", labels: Mapping[str, Label] | None = None,
              charts: str = "") -> str:
    """The pieces of a part of the note as HTML, in runs: a run of wide tables (and the headings that
    introduce them) is one ``div.wide``, on landscape pages, and everything else one ``div.port``.
    The headings that end a prose piece go with the table that follows: left alone at the foot of a
    page they would be its last line. Before a wide table they open its landscape run; before a portrait
    one they go with it in a ``div.keep``, which is never broken; before a long list they stay right above
    it. ``lead`` (the marker where the report starts) goes inside the first run: outside it, it would be a
    page of its own. ``charts`` go before the first table of ``printchart.ANCHOR``, under its headings."""
    labels = labels or {}
    parts = joined(pieces(text))
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    held = ""  # the headings that close a prose piece, waiting for the table they introduce
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text, labels)
            cut = trailing_headings_start(rendered) if nxt and nxt.kind != "prose" else None
            if cut is not None:
                rendered, held = rendered[:cut], rendered[cut:]
            chunks.append(("port", rendered))
            continue
        if charts and piece.kind == "table" and table_base(piece.name) == ANCHOR:
            chunks.append(("port", f'<div class="keep">{held}{charts}</div>'))
            held, charts = "", ""
        if piece.kind == "flow":
            chunks.append(("port", held + list_html(piece, labels)))
        else:
            made = table_html(piece.name, piece.text, labels)
            if allow_wide and needs_landscape(piece.text):
                chunks.append(("wide", held + made))
            else:
                chunks.append(("port", f'<div class="keep">{held}{made}</div>' if held else made))
        held = ""
    runs: list[list[Any]] = []
    for orientation, chunk in chunks:
        if runs and runs[-1][0] == orientation:
            runs[-1][1] += chunk
        elif chunk.strip():
            runs.append([orientation, chunk])
    if not allow_wide:
        return lead + "".join(chunk for _, chunk in runs)
    if not runs:
        runs.append(["port", ""])
    runs[0][1] = lead + runs[0][1]
    return "".join(f'<div class="{orientation}">{numbered_headings(chunk)}</div>'
                   for orientation, chunk in runs)


def heading_of(line: str) -> tuple[str, str] | None:
    """``(hashes, title)`` of an ATX heading line, as ``^(#{1,6})[ \\t]+(.+?)[ \\t]*#*[ \\t]*$``
    gave them: the title is the rest of the line without the closing run (blanks, hashes, blanks) and
    never empty. Linear."""
    m = HEADING_OPEN.match(line)
    if not m:
        return None
    rest = line[m.end():]
    if not rest:  # only blanks after the hashes: the old pattern gave back the last blank as the title
        return (m[1], line[-1]) if m.end() - len(m[1]) >= 2 else None
    cut = len(rest.rstrip(" \t").rstrip("#").rstrip(" \t"))
    return m[1], rest[:max(cut, 1)]


def title_of(line: str) -> str:
    return re.sub(r"^[\d.\s)-]+", "", re.sub(r"[*_`]", "", line)).strip().casefold()


def split_summary(text: str) -> tuple[str, str]:
    """``(summary, report)``: the note up to the end of its «Resumen» section, and the rest. The
    headings inside a table block are not headings of the note."""
    lines = strip_comments(text).split("\n")
    inside, fence, start, level, end = False, None, None, 0, len(lines)
    for i, line in enumerate(lines):
        if fence is not None:  # inside a fenced code block: it ends on a line of the same fence
            closing = FENCE.match(line)
            if closing and closing[1][0] == fence[0] and len(closing[1]) >= len(fence) \
                    and not closing[2].strip():
                fence = None
        elif TABLE_OPEN.match(line):
            inside = True
        elif TABLE_CLOSE.match(line):
            inside = False
        elif not inside and (f := FENCE.match(line)) and not (f[1][0] == "`" and "`" in f[2]):
            fence = f[1]
        elif not inside and (m := heading_of(line)):
            if start is None:
                if title_of(m[1]) == "resumen":
                    start, level = i, len(m[0])
            elif len(m[0]) <= level:
                end = i
                break
    if start is None:
        raise PdfError("note_without_summary", "the note has no «Resumen» section: its first section "
                       "is the summary, pages 1-2 of the report")
    return "\n".join(lines[:end]), "\n".join(lines[end:])


def legend_html(marks: Iterable[tuple[str, str]] | None = None) -> str:
    """The legend of the summary: the marks given, as ``(mark, text)``, or the whole fixed one (version 1)."""
    pairs = LEGEND_ES_V1.items() if marks is None else marks
    items = " · ".join(f"<b>{html.escape(k)}</b> {html.escape(v)}" for k, v in pairs)
    return f'<div class="legend"><b>{LEGEND_TITLE}</b> {items}</div>'


def legend_items(run: dict[str, Any]) -> list[tuple[str, str]]:
    """The marks of the legend of a version-2 run, in its order."""
    return [(e["mark"], e["text"]) for e in run.get("legend", ())]


def legend_text(items: Iterable[tuple[str, str]]) -> str:
    """The legend as a line of text, as ``check-pdf`` looks for it on the summary page (``""`` for none)."""
    pairs = list(items)
    return f"{LEGEND_TITLE} " + " · ".join(f"{k} {v}" for k, v in pairs) if pairs else ""


def legend_for(run: dict[str, Any]) -> str:
    """What the summary prints as its legend: the whole fixed one for a version-1 run, the marks of the
    run's tables for a version-2 one, and nothing for a version-2 run that prints no mark."""
    if template_version(run) == 1:
        return legend_html()
    items = legend_items(run)
    return legend_html(items) if items else ""


def preflight(text: str) -> tuple[str, str]:
    """What the printer refuses of the note itself, before anything is printed, and ``(summary,
    report)`` when it refuses nothing: an empty note, the brackets of the PDF marks, a note without its
    «Resumen» or with nothing after it. ``check-note`` asks the same function, so a note it passes is
    not refused here for its shape."""
    if not text.strip():
        raise PdfError("empty_note", "the note is empty")
    reserved = [at for at in (text.find("⟦"), text.find("⟧")) if at != -1]
    if reserved:
        raise PdfError("reserved_marker", "the note contains ⟦ or ⟧, the brackets of the marks the PDF "
                       "writes to say where things landed: remove them", min(reserved))
    summary, report = split_summary(text)
    if not report.strip():
        raise PdfError("note_without_report", "the note is only its «Resumen»: the report starts after it")
    return summary, report


MONTHS = ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
          "noviembre", "diciembre")


def masthead_line(run: dict[str, Any]) -> str:
    """The line under the name of the company: its registered name and the day of the data, in words."""
    year, month, day = str(run["as_of"]).split("-")
    return f"{run['company']} · Datos a {int(day)} de {MONTHS[int(month) - 1]} de {year}"


_PRICE_ROW = re.compile(r"^- Precio: .*?" + OLD_PRICE.pattern, re.M)


def build_html(text: str, run: dict[str, Any]) -> str:
    summary, report = (inline(part) for part in preflight(text))
    _, seen = read(text, comment_spans(text)[0])
    footer = f"{run['company']} {run.get('ticker') or ''} {run['as_of']}"
    if "⟦" in footer or "⟧" in footer:  # the footer is on every page: it would forge an anchor too
        raise PdfError("reserved_marker", "the company, ticker or date of the run contains ⟦ or ⟧, which the "
                       "PDF keeps for its own marks")
    title = f"{run['company']} ({run['ticker']}) {run['as_of']}" if run.get("ticker") else \
        f"{run['company']} {run['as_of']}"
    # the data are of the run's day; an older price says its own, as the price row of a table prints it
    old = next(filter(None, map(_PRICE_ROW.search, run.get("tables", {}).values())), None)
    css = stylesheet(run, f"datos a {run['as_of']}" + (f", precio del {old[1]}" if old else ""))
    labels = labels_of(run)
    masthead = f'<div class="over">Análisis de valor</div>{{h1}}<div>{html.escape(masthead_line(run))}</div>'
    first = dress_summary(body_html(summary, allow_wide=False, labels=labels), masthead)
    rest = body_html(report, allow_wide=True, lead=marker("S", "report", "start"), labels=labels,
                     charts=charts_html(run))
    passages = annex_html(seen, labels)
    rest += f'<div class="port">{passages}</div>' if passages else ""
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<meta name="keywords" content="{HASH_KEY}{note_hash(text)}">'
            f'<meta name="generator" content="valor {__version__}"><style>{css}</style></head><body>'
            f'<section class="summary">{marker("S", "summary", "start")}{first}{legend_for(run)}'
            f'{marker("S", "summary", "end")}</section><main>{rest}</main></body></html>')


# A Hangul filler is a blank to the checker (m-11), but a system font may draw it with no width at all, so
# two digits around it would print glued: the page gets a plain space there, whatever fonts the machine has.
FILLERS = str.maketrans(dict.fromkeys(BLANKS, " "))


def render_pdf(text: str, run: dict[str, Any]) -> bytes:
    """The PDF of ``text`` (LF line ends). No gate here: ``render-pdf`` refuses a note that has not
    passed ``check-note``; this function only prints, so a test can print a note that was changed."""
    from weasyprint import HTML  # two seconds to load: only this command needs it
    from weasyprint.text.fonts import FontConfiguration

    page = build_html(text, run).translate(FILLERS)
    return HTML(string=page, base_url=str(FONT_DIR), url_fetcher=url_fetcher()).write_pdf(
        font_config=FontConfiguration())
