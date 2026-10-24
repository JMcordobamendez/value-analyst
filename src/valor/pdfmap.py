"""What a printed report says about itself: its pages, where each marker landed, its fonts, its note.

``pdfreport`` writes invisible markers into the PDF (``⟦T:<table>:start⟧``, ``⟦S:summary:end⟧``...) and
the hash of the note into its keywords; this module reads them back with PyMuPDF. ``check-pdf`` builds
its verdict on it and the tests of the renderer use it to see where things landed. Pure reading: no
rule about what is right lives here.
"""

from __future__ import annotations

from dataclasses import dataclass

from valor.pdfreport import HASH_KEY, MARKER


@dataclass(frozen=True)
class PageMap:
    pages: int
    anchors: dict[tuple[str, str, str], int]  # (kind, name, edge) -> 1-based page
    landscape: tuple[int, ...]
    fonts_embedded: bool
    note_sha256: str | None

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
        for number, page in enumerate(doc, start=1):
            for kind, name, edge in MARKER.findall(page.get_text()):
                anchors.setdefault((kind, name, edge), number)
            if page.rect.width > page.rect.height:
                landscape.append(number)
            for font in page.get_fonts():  # (xref, ext, type, basefont, name, encoding)
                if font[0] == 0 or not font[1] or font[1] == "n/a":
                    embedded = False
        meta = doc.metadata or {}
        return PageMap(len(doc), anchors, tuple(landscape), embedded, note_hash_of(meta.get("keywords")))
