"""The pictures of a PDF page, and the one an image table is read from (spec, printed images §2). The engine
chooses the rectangle: the box of a raster picture placed on the page, with no word of the text layer in it
and no other picture that continues it. Nothing here reads what a picture says."""

from __future__ import annotations

import hashlib
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.pdf import text as pdf_text

# the share of the page a picture covers: less is a logo, more is a scanned page
MIN_SHARE = 0.05
MAX_SHARE = 0.60
ZOOM = 2  # twice the picture's own resolution
MIN_PIXELS = 50  # the shortest side of the picture itself: less is a coloured band, not a table
TOUCH = 1.0  # pt: two pictures this close, with the same sides, are pieces of one
MAX_SIDE = 4000  # pixels of the longest side of the cut
TABLE = "table.png"  # the one file of a reader's folder


class ImageError(ValueError):
    """A picture, a reading or a check that records nothing; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Picture:
    number: int  # 1-based, in the order the page places them
    box: tuple[float, float, float, float]  # where the reader sees it, in points
    share: float  # of the page
    width: int  # its own pixels
    height: int
    refused: str | None  # the code ``cut`` would give, or None


@dataclass(frozen=True)
class Cut:
    picture: Picture
    png: bytes
    pixels_sha256: str
    page_text_sha256: str


def _words_inside(words: Sequence[pdf_text.Word], box) -> bool:
    x0, y0, x1, y1 = box
    return any(x0 <= (w.x0 + w.x1) / 2 <= x1 and y0 <= (w.y0 + w.y1) / 2 <= y1 for w in words)


def _continues(box, other) -> bool:
    """Whether ``other`` is a strip of the same picture: the two share their sides in one direction, and
    touch or lap in the other. The same box twice is one picture drawn twice, not two pieces."""
    if all(abs(a - b) <= TOUCH for a, b in zip(box, other, strict=True)):
        return False
    for low, high, across_low, across_high in ((0, 2, 1, 3), (1, 3, 0, 2)):
        same_sides = abs(box[low] - other[low]) <= TOUCH and abs(box[high] - other[high]) <= TOUCH
        if same_sides and (other[across_low] <= box[across_high] + TOUCH
                           and box[across_low] <= other[across_high] + TOUCH):
            return True
    return False


def _placed(page, words: Sequence[pdf_text.Word]) -> list[tuple[Picture, Any]]:
    """Each picture of the page and its exact box."""
    import pymupdf

    # get_image_info gives the unrotated sheet; page.rect and the words are what the reader sees
    infos = [(info, (pymupdf.Rect(info["bbox"]) * page.rotation_matrix) & page.rect)
             for info in page.get_image_info()]
    out = []
    for n, (info, box) in enumerate(infos, 1):
        share = 0.0 if box.is_empty else box.get_area() / page.rect.get_area()
        refused = None
        if any(_continues(box, other) for _, other in infos):
            refused = "image_in_pieces"  # before the size: a strip alone is often small
        elif not MIN_SHARE <= share <= MAX_SHARE or min(info["width"], info["height"]) < MIN_PIXELS:
            refused = "image_size_out_of_range"
        elif _words_inside(words, box):
            refused = "image_has_text"
        out.append((Picture(n, tuple(round(v, 2) for v in box), round(share, 4), info["width"],
                            info["height"], refused), box))
    return out


@contextmanager
def _quiet() -> Iterator[None]:
    """MuPDF writes what it finds broken in a file to the standard output, where the answer goes."""
    import pymupdf

    tools = pymupdf.TOOLS
    errors, warnings = tools.mupdf_display_errors(), tools.mupdf_display_warnings()
    tools.mupdf_display_errors(False)
    tools.mupdf_display_warnings(False)
    try:
        yield
    finally:
        tools.mupdf_display_errors(errors)
        tools.mupdf_display_warnings(warnings)


def _look(pdf: Path, page: int, read):
    """``read(page, its pictures)`` on the open file; whatever a damaged one raises is ``pdf_unreadable``."""
    try:
        with _quiet():
            words = pdf_text._words(pdf, page)
            with pdf_text._open(pdf) as doc:
                if not doc.is_pdf:
                    raise pdf_text.TextError("pdf_unreadable", f"{pdf} is not a PDF")
                shown = pdf_text._page(doc, page)
                return read(shown, _placed(shown, words))
    except (ImageError, pdf_text.TextError):
        raise
    except Exception as exc:  # MuPDF raises several of its own on a broken object
        raise pdf_text.TextError("pdf_unreadable", f"cannot read page {page} of {pdf}: {exc}") from None


def page_pictures(pdf: Path, page: int) -> list[Picture]:
    return _look(pdf, page, lambda shown, placed: [picture for picture, _ in placed])


def cut(pdf: Path, page: int, number: int) -> Cut:
    """The picture as the page shows it, at twice its own resolution: the page's content, without the
    notes a viewer pins on it."""
    import pymupdf

    def draw(shown, placed) -> Cut:
        found = [(p, box) for p, box in placed if p.number == number]
        if not found:
            raise ImageError("image_not_found", f"page {page} places no picture {number}")
        picture, box = found[0]
        if picture.refused == "image_has_text":
            raise ImageError("image_has_text", f"picture {number} of page {page} has text of the document "
                             "over it: record the figure from the text (--quote)")
        if picture.refused == "image_in_pieces":
            raise ImageError("image_in_pieces", f"picture {number} of page {page} goes on in another "
                             "picture beside it: a piece alone may lack a heading or a note")
        if picture.refused:
            raise ImageError(picture.refused, f"picture {number} covers {picture.share:.0%} of the page and "
                             f"has {picture.width}x{picture.height} pixels: a table covers from "
                             f"{MIN_SHARE:.0%} to {MAX_SHARE:.0%} and no side is under {MIN_PIXELS} pixels")
        zoom = ZOOM * (picture.width * picture.height / box.get_area()) ** 0.5
        zoom = min(zoom, MAX_SIDE / max(box.width, box.height))
        # the corner of the box on a whole pixel: the same picture placed elsewhere gives the same pixels
        matrix = pymupdf.Matrix(1, 0, 0, 1, -box.x0, -box.y0) * pymupdf.Matrix(zoom, zoom)
        pix = shown.get_pixmap(matrix=matrix, clip=box, alpha=False, annots=False)
        pixels = f"{pix.width}x{pix.height}x{pix.n}\n".encode() + pix.samples
        text = shown.get_text()
        return Cut(picture, pix.tobytes("png"), hashlib.sha256(pixels).hexdigest(),
                   hashlib.sha256(text.encode("utf-8")).hexdigest())

    return _look(pdf, page, draw)


def scratch(pdf: Path, page: int, number: int, folder: Path) -> dict[str, Any]:
    """The folder one blind reader gets: the picture and nothing else."""
    found = cut(pdf, page, number)
    try:
        folder.mkdir(parents=True, exist_ok=True)
        if any(folder.iterdir()):
            raise ImageError("image_folder_not_empty", f"{folder} holds files already: a reader's folder "
                             "starts with the picture alone")
        with (folder / TABLE).open("xb") as out:  # never over a file that is there
            out.write(found.png)
    except OSError as exc:
        raise ImageError("image_folder_unusable", f"cannot write in {folder}: {exc}") from None
    return {"page": page, "image": number, "folder": str(folder),
            "png_sha256": hashlib.sha256(found.png).hexdigest()}
