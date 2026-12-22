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
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING, Any

from valor import __version__
from valor.marks import LEGEND_ES
from valor.notecheck import comment_spans, note_hash
from valor.report import OLD_PRICE
from valor.tablesyntax import TABLE_CLOSE, TABLE_OPEN, table_blocks
from valor.template import template_version
from valor.tokens import BLANKS

if TYPE_CHECKING:
    from markdown_it import MarkdownIt

FONT_DIR = Path(__file__).parent / "data" / "fonts"
WIDE_COLUMNS = 8  # a table with this many columns or more (label + seven years) goes landscape
WIDE_TABLE_PT = 7  # their type size: a landscape page holds 43 lines of it (see report.BLOCK_BUDGET)
LONG_WORD = 30  # a word this long, with no digit in it, may break anywhere: no column can hold it
HASH_WORD = re.compile(rf"(?<![0-9A-Za-z])[0-9a-f]{{{LONG_WORD},}}(?![0-9A-Za-z])")  # a file hash
BREAK_POINT = re.compile(r"(?<=[a-f])(?=[0-9a-f])|(?<=[0-9])(?=[a-f])")  # anywhere but between two digits
CELL = re.compile(r"<(t[dh])([^>]*)>(.*?)</\1>")
HASH_KEY = "valor-note-sha256="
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


def stylesheet(run: dict[str, Any], footer_date: str) -> str:
    left = f"{run['company']}" + (f" ({run['ticker']})" if run.get("ticker") else "")
    return f"""
@font-face {{ font-family: "ValorSans"; src: url("{(FONT_DIR / 'DejaVuSans.ttf').as_uri()}"); }}
@font-face {{ font-family: "ValorSans"; font-weight: bold;
              src: url("{(FONT_DIR / 'DejaVuSans-Bold.ttf').as_uri()}"); }}
@page {{ size: A4; margin: {PAGE_MARGIN};
        @bottom-left {{ content: {css_string(left)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-center {{ content: {css_string(footer_date)}; font: {FOOTER_PT}pt "ValorSans"; color: #555; }}
        @bottom-right {{ content: "pág. " counter(page) " de " counter(pages);
                         font: {FOOTER_PT}pt "ValorSans"; color: #555; }} }}
@page wide {{ size: A4 landscape; margin: {PAGE_MARGIN}; }}
@page port {{ size: A4; margin: {PAGE_MARGIN}; }}
body {{ font-family: "ValorSans"; font-size: 9pt; line-height: 1.4; color: #111; }}
h1 {{ font-size: 16pt; margin: 0 0 6pt; }}
h2 {{ font-size: 13pt; margin: 14pt 0 5pt; }}
h3 {{ font-size: 11pt; margin: 11pt 0 4pt; }}
h4, h5, h6 {{ font-size: {HEADING_PT}pt; margin: 9pt 0 3pt; }}
h1, h2, h3, h4, h5, h6 {{ break-after: avoid; break-inside: avoid; }}
p {{ margin: 0 0 5pt; orphans: 2; widows: 2; }}
ul, ol {{ margin: 0 0 5pt; padding-left: 14pt; }}
blockquote {{ margin: 0 0 5pt 8pt; padding-left: 8pt; border-left: 1.5pt solid #bbb; color: #333; }}
code {{ font-family: "ValorSans"; background: #f2f2f2; }}
a {{ color: inherit; text-decoration: none; }}
section.summary {{ break-after: page; }}
.legend {{ margin-top: 8pt; font-size: 7pt; line-height: 1.3; color: #444; }}
.anchor {{ font-size: {MARKER_PT}pt; color: transparent; }}
div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}
div.keep {{ break-inside: avoid; }}
main > div.wide {{ page: wide; }}
div.tbl > p:first-of-type {{ font-weight: bold; margin: 0 0 3pt; break-after: avoid; }}
table {{ border-collapse: collapse; width: 100%; font-size: 8pt; line-height: 1.2; }}
div.wide table {{ font-size: {WIDE_TABLE_PT}pt; }}
th, td {{ padding: 1pt 2pt; border-bottom: 0.4pt solid #bbb; }}
td.long, th.long {{ overflow-wrap: anywhere; }}
th {{ border-bottom: 0.8pt solid #444; text-align: left; }}
div.tbl ul {{ margin: 3pt 0 0; padding-left: 10pt; font-size: 7pt; line-height: 1.2; color: #333; }}
main > div.port {{ page: port; }}
"""


def _md() -> MarkdownIt:
    """The Markdown of the note: CommonMark with tables, and nothing that shows what ``check-note`` did
    not read. Raw HTML is off; a picture (``![](url)``) is not drawn, because a number painted in it
    would be one nobody read; an entity (``&#x34;``) is not decoded, because it could write a digit
    that the tokenizer did not see. Both come out as the text that was typed."""
    from markdown_it import MarkdownIt  # 0.25 s: the commands that do not print never load it

    return MarkdownIt("commonmark", {"html": False}).enable("table").disable(["image", "entity"])


def url_fetcher():
    """The PDF reads the two bundled fonts of its stylesheet, by their exact addresses, and nothing
    else: no other ``file:`` URL, no network."""
    from weasyprint.urls import URLFetcher

    allowed = {(FONT_DIR / name).as_uri() for name in ("DejaVuSans.ttf", "DejaVuSans-Bold.ttf")}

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


def prose_html(markdown: str) -> str:
    """A piece of the note as HTML (the comments are already gone: ``strip_comments``)."""
    return _md().render(markdown)


def columns_of(block: str) -> int:
    for line in block.splitlines():
        if line.startswith("|"):
            return len(line.strip().strip("|").split("|"))
    return 0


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


def table_html(name: str, block: str) -> str:
    inner = "\n".join(block.splitlines()[1:-1])
    return (f'<div class="tbl">{marker("T", name, "start")}'
            f'{mark_long_cells(_md().render(inner))}{marker("T", name, "end")}</div>')


@dataclass(frozen=True)
class Piece:
    kind: str  # "prose" | "table"
    text: str  # the Markdown, or the table block
    name: str = ""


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


def trailing_headings_start(rendered: str) -> int | None:
    """Where the run of headings that closes ``rendered`` begins (only white space between them), or None."""
    end, start = len(rendered.rstrip()), None
    for m in reversed(list(HEADING_ELEMENT.finditer(rendered))):
        if rendered[m.end():end].strip():
            break
        start = end = m.start()
    return start


def body_html(text: str, *, allow_wide: bool, lead: str = "") -> str:
    """The pieces of a part of the note as HTML, in runs: a run of wide tables (and the headings that
    introduce them) is one ``div.wide``, on landscape pages, and everything else one ``div.port``.
    The headings that end a prose piece go with the table that follows: left alone at the foot of a
    page they would be its last line. Before a wide table they open its landscape run; before a portrait
    one they go with it in a ``div.keep``, which is never broken. ``lead`` (the marker where the report
    starts) goes inside the first run: outside it, it would be a page of its own."""
    parts = pieces(text)
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    held = ""  # the headings that close a prose piece, waiting for the portrait table they introduce
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text)
            cut = trailing_headings_start(rendered) if nxt and nxt.kind == "table" else None
            if cut is not None and allow_wide and columns_of(nxt.text) >= WIDE_COLUMNS:
                chunks += [("port", rendered[:cut]), ("wide", rendered[cut:])]
                continue
            if cut is not None:
                rendered, held = rendered[:cut], rendered[cut:]
            chunks.append(("port", rendered))
        else:
            wide = allow_wide and columns_of(piece.text) >= WIDE_COLUMNS
            html = table_html(piece.name, piece.text)
            if held and not wide:
                html = f'<div class="keep">{held}{html}</div>'
            held = ""
            chunks.append(("wide" if wide else "port", html))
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
    return "".join(f'<div class="{orientation}">{chunk}</div>' for orientation, chunk in runs)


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
    pairs = LEGEND_ES.items() if marks is None else marks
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


_PRICE_ROW = re.compile(r"^- Precio: .*?" + OLD_PRICE.pattern, re.M)


def build_html(text: str, run: dict[str, Any]) -> str:
    summary, report = preflight(text)
    footer = f"{run['company']} {run.get('ticker') or ''} {run['as_of']}"
    if "⟦" in footer or "⟧" in footer:  # the footer is on every page: it would forge an anchor too
        raise PdfError("reserved_marker", "the company, ticker or date of the run contains ⟦ or ⟧, which the "
                       "PDF keeps for its own marks")
    title = f"{run['company']} ({run['ticker']}) {run['as_of']}" if run.get("ticker") else \
        f"{run['company']} {run['as_of']}"
    # the data are of the run's day; an older price says its own, as the price row of a table prints it
    old = next(filter(None, map(_PRICE_ROW.search, run.get("tables", {}).values())), None)
    css = stylesheet(run, f"datos a {run['as_of']}" + (f", precio del {old[1]}" if old else ""))
    return (f'<!doctype html><html lang="es"><head><meta charset="utf-8"><title>{html.escape(title)}</title>'
            f'<meta name="keywords" content="{HASH_KEY}{note_hash(text)}">'
            f'<meta name="generator" content="valor {__version__}"><style>{css}</style></head><body>'
            f'<section class="summary">{marker("S", "summary", "start")}'
            f'{body_html(summary, allow_wide=False)}{legend_for(run)}'
            f'{marker("S", "summary", "end")}</section>'
            f'<main>{body_html(report, allow_wide=True, lead=marker("S", "report", "start"))}</main>'
            "</body></html>")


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
