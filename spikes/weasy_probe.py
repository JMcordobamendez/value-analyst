"""Spike 4: can WeasyPrint + PyMuPDF give the deterministic PDF the spec needs? (docs/decisions/0004)

Questions, each with a test in tests/test_weasy_probe.py:
  * is a table with ``break-inside: avoid`` ever split across pages;
  * can an invisible anchor mark where a table starts and ends, and PyMuPDF read it back;
  * does a named ``@page`` give a landscape page for a 10-year table;
  * does a summary of at most two pages followed by a forced page break let the checker tell a
    summary of N pages from one of N+1;
  * are the fonts embedded, and is the text/page map identical across two renders.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

import pymupdf
from weasyprint import HTML

CSS = """
@page { size: A4; margin: 18mm 16mm 20mm 16mm;
        @bottom-center { content: "Acme Corp - 2026-10-21 - page " counter(page); font-size: 8pt; } }
@page wide { size: A4 landscape; }
body { font-family: "DejaVu Sans", sans-serif; font-size: 10pt; line-height: 1.35; }
section.summary { page-break-after: always; }
table { border-collapse: collapse; width: 100%; }
caption { caption-side: top; font-weight: bold; break-after: avoid; }
td, th { border: 0.5pt solid #444; padding: 2pt 4pt; }
div.tbl.wide { page: wide; }
h2 { break-after: avoid; }
span.anchor { font-size: 0.1pt; color: transparent; }
"""

# The rule under test, kept apart so a test can render with and without it.
KEEP_TABLES_WHOLE = "table { break-inside: avoid; } div.tbl { break-inside: avoid; }"

ANCHOR = re.compile(r"⟦([A-Z]+):([a-z0-9_]+):(start|end)⟦")


def anchor(kind: str, name: str, edge: str) -> str:
    return f'<span class="anchor">⟦{kind}:{name}:{edge}⟦</span>'


def table(name: str, rows: int, cols: int = 3, *, wide: bool = False) -> str:
    """The anchors sit INSIDE a wrapper div, so a page break (or a landscape page) never
    separates an anchor from its table: an anchor outside the wrapper stays on the old page."""
    head = "".join(f"<th>FY{2016 + c}</th>" for c in range(cols))
    cells = "<td>1,234.5</td>" * cols
    body = "".join(f"<tr><td>line {r}</td>{cells}</tr>" for r in range(rows))
    return (f"<div class=\"tbl{' wide' if wide else ''}\">{anchor('T', name, 'start')}<table>"
            f"<caption>{name}</caption><tr><th></th>{head}</tr>{body}</table>"
            f"{anchor('T', name, 'end')}</div>")


def summary(lines: int) -> str:
    items = "".join(f"<p>Summary line {i}: engine figures and conclusions.</p>" for i in range(lines))
    return (f"<section class='summary'>{anchor('S', 'summary', 'start')}<h1>Resumen</h1>{items}"
            f"{anchor('S', 'summary', 'end')}</section>")


def render(body_html: str, *, keep_tables_whole: bool = True) -> bytes:
    css = CSS + (KEEP_TABLES_WHOLE if keep_tables_whole else "")
    html = f"<html><head><meta charset='utf-8'><style>{css}</style></head><body>{body_html}</body></html>"
    return HTML(string=html).write_pdf()


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape_pages: tuple[int, ...]
    fonts_all_embedded: bool


def read(pdf: bytes) -> PageMap:
    doc = pymupdf.open(stream=pdf, filetype="pdf")
    anchors: dict[tuple[str, str, str], int] = {}
    landscape = []
    embedded = True
    for number, page in enumerate(doc, start=1):
        for kind, name, edge in ANCHOR.findall(page.get_text()):
            anchors[(kind, name, edge)] = number
        if page.rect.width > page.rect.height:
            landscape.append(number)
        for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
            if font[0] == 0 or not font[1] or font[1] == "n/a":
                embedded = False
    return PageMap(len(doc), anchors, tuple(landscape), embedded)


def split_tables(page_map: PageMap) -> list[str]:
    names = {n for (k, n, _) in page_map.anchors if k == "T"}
    return sorted(n for n in names
                  if page_map.anchors[("T", n, "start")] != page_map.anchors[("T", n, "end")])


def summary_fits(page_map: PageMap, max_pages: int = 2) -> bool:
    """The summary ends within ``max_pages`` and the report proper starts on a later page."""
    end = page_map.anchors[("S", "summary", "end")]
    first_table = min(p for (k, _, e), p in page_map.anchors.items() if k == "T" and e == "start")
    return end <= max_pages and first_table > end
