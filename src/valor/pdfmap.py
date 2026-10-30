"""What a printed report says about itself: its pages, where each marker landed, its fonts, its note.

``pdfreport`` writes invisible markers into the PDF (``⟦T:<table>:start⟧``, ``⟦S:summary:end⟧``...) and
the hash of the note into its keywords; this module reads them back with PyMuPDF. ``check-pdf`` builds
its verdict on it and the tests of the renderer use it to see where things landed. Pure reading: no
rule about what is right lives here.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from valor.pdfreport import HASH_KEY, MARKER, MARKER_PT

BOLD_FLAG = 16  # PyMuPDF's span flags
ONLY_MARKERS = re.compile(rf"\s*(?:{MARKER.pattern}\s*)+")


@dataclass(frozen=True)
class Line:
    """A line of text of a page, as PyMuPDF lays it out; the markers the renderer wrote are not lines."""

    page: int  # 1-based
    x0: float
    y0: float
    x1: float
    y1: float
    size: float  # of its largest span
    bold: bool  # all its spans are
    text: str


def is_marker_span(span: dict) -> bool:
    """Is ``span`` a marker as the renderer writes it: at ``MARKER_PT`` and nothing else in it? Text that
    looks like a marker but is drawn at any other size is page text, and its digits are counted as
    any other."""
    return abs(span["size"] - MARKER_PT) < 0.05 and ONLY_MARKERS.fullmatch(span["text"]) is not None


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape: tuple[int, ...]
    fonts_embedded: bool
    note_sha256: str | None
    images: tuple[int, ...] = ()  # the pages that hold a picture

    def page_of(self, kind: str, name: str, edge: str) -> int | None:
        return self.anchors.get((kind, name, edge))

    def tables(self) -> list[str]:
        """The tables that have a start marker, in order of the page they start on."""
        starts = [(page, name) for (kind, name, edge), page in self.anchors.items()
                  if kind == "T" and edge == "start"]
        return [name for _, name in sorted(starts)]


def note_hash_of(keywords: str | None) -> str | None:
    for word in (keywords or "").replace(",", " ").split():
        if word.startswith(HASH_KEY):
            return word[len(HASH_KEY):] or None
    return None


def read_page_map(pdf: bytes) -> PageMap:
    import pymupdf  # a second to load: only the commands that read a PDF need it

    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        anchors: dict[tuple[str, str, str], int] = {}
        landscape: list[int] = []
        embedded = True
        images: list[int] = []
        for number, page in enumerate(doc, start=1):
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    for span in line["spans"]:
                        if is_marker_span(span):  # a marker is trusted only as the renderer writes it
                            for kind, name, edge in MARKER.findall(span["text"]):
                                anchors.setdefault((kind, name, edge), number)
            if page.get_image_info():  # the pictures drawn on it, not the resources it lists
                images.append(number)
            if page.rect.width > page.rect.height:
                landscape.append(number)
            for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
                if font[0] == 0 or not font[1] or font[1] == "n/a":
                    embedded = False
        meta = doc.metadata or {}
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")),
                       tuple(images))


def read_lines(pdf: bytes) -> tuple[list[tuple[float, float]], list[Line]]:
    """``(sizes, lines)``: the width and height of each page, and every line of text but the markers."""
    import pymupdf

    sizes: list[tuple[float, float]] = []
    lines: list[Line] = []
    with pymupdf.open(stream=pdf, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            sizes.append((page.rect.width, page.rect.height))
            for block in page.get_text("dict")["blocks"]:
                for line in block.get("lines", []):
                    spans = [s for s in line["spans"] if not is_marker_span(s)]
                    shown = [s for s in spans if s["text"].strip()]  # the blank spans between two cells stay
                    if shown:
                        x0, y0, x1, y1 = line["bbox"]
                        lines.append(Line(number, x0, y0, x1, y1, max(s["size"] for s in shown),
                                          all(s["flags"] & BOLD_FLAG for s in shown),
                                          "".join(s["text"] for s in spans).strip()))
    return sizes, lines


def is_valor_pdf(path: Path) -> bool:
    """Is ``path`` a regular file that opens as a PDF and carries the hash of a note in its keywords,
    that is, one that ``render-pdf`` wrote? Anything else (a PDF of someone else, a damaged file, a
    folder, a link to any of them) is not."""
    import pymupdf

    if path.is_symlink() or not path.is_file():
        return False
    try:
        with pymupdf.open(path) as doc:
            return note_hash_of((doc.metadata or {}).get("keywords")) is not None
    except Exception:  # pymupdf raises its own errors for what is not a PDF
        return False
