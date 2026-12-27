"""The pictures of a PDF page, and the one an image table is read from (spec, printed images §2). The engine
chooses the rectangle: the box of a raster picture placed whole on the page, with no word of the text layer
in it (a layer that is off counts) and no other picture close along one of its sides. It names the reader's
folder and remembers each cut in the data folder. Nothing here reads what a picture says."""

from __future__ import annotations

import hashlib
import json
import math
import secrets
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
TOUCH = 1.0  # pt: two boxes this close are one place
NEAR = 4.0  # pt: a picture this close to a side may be the rest of the table
MOST = 0.5  # of the shorter of two sides: more than this, the two share it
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
    pixels_sha256: str  # of the cut
    page_text_sha256: str
    picture_sha256: str  # of the picture the document holds, however it is placed


def _words_inside(words: Sequence[pdf_text.Word], box) -> bool:
    x0, y0, x1, y1 = box
    return any(x0 <= (w.x0 + w.x1) / 2 <= x1 and y0 <= (w.y0 + w.y1) / 2 <= y1 for w in words)


def _holds(outer, box) -> bool:
    return (outer[0] <= box[0] + TOUCH and outer[1] <= box[1] + TOUCH
            and outer[2] >= box[2] - TOUCH and outer[3] >= box[3] - TOUCH)


def _continues(box, other) -> bool:
    """Whether ``other`` may be a piece of what ``box`` shows: a few points away or over it, along most of
    one side. A picture that holds the whole box is its background, or the same one drawn twice."""
    if _holds(other, box):
        return False
    for low, high, across_low, across_high in ((0, 2, 1, 3), (1, 3, 0, 2)):
        shared = min(box[high], other[high]) - max(box[low], other[low])
        apart = max(other[across_low] - box[across_high], box[across_low] - other[across_high])
        if apart <= NEAR and shared > MOST * min(box[high] - box[low], other[high] - other[low]):
            return True
    return False


def _placed(page, words: Sequence[pdf_text.Word]) -> list[tuple[Picture, Any, dict]]:
    """Each picture of the page, the box of it that is seen and what MuPDF says of it."""
    import pymupdf

    # get_image_info gives the unrotated sheet; page.rect and the words are what the reader sees
    infos = [(info, pymupdf.Rect(info["bbox"]) * page.rotation_matrix)
             for info in page.get_image_info(hashes=True)]
    out = []
    for n, (info, whole) in enumerate(infos, 1):
        box = whole & page.rect
        share = 0.0 if box.is_empty else box.get_area() / page.rect.get_area()
        refused = None
        if any(_continues(whole, other) for _, other in infos):
            refused = "image_in_pieces"  # before the size: a strip alone is often small
        elif not _holds(page.rect, whole):
            refused = "image_off_page"
        elif not MIN_SHARE <= share <= MAX_SHARE or min(info["width"], info["height"]) < MIN_PIXELS:
            refused = "image_size_out_of_range"
        elif _words_inside(words, box):
            refused = "image_has_text"
        out.append((Picture(n, tuple(round(v, 2) for v in box), round(share, 4), info["width"],
                            info["height"], refused), box, info))
    return out


def _hidden_words(pdf: Path, page: int) -> list[pdf_text.Word]:
    """The words of the layers that are off: the file is opened apart and told it has no layers."""
    with pdf_text._open(pdf) as doc:
        if not doc.is_pdf:
            raise pdf_text.TextError("pdf_unreadable", f"{pdf} is not a PDF")
        if doc.xref_get_key(doc.pdf_catalog(), "OCProperties")[0] == "null":  # before anything reads them
            return []
        doc.xref_set_key(doc.pdf_catalog(), "OCProperties", "null")
        return pdf_text._shown(pdf_text._page(doc, page))


def _picture_sha256(shown, info: dict) -> str:
    """The picture the document holds, with its mask: the same on another page, at another size or in the
    file saved again. ``get_image_info`` gives pictures that differ in their mask alone one digest."""
    import pymupdf

    found = hashlib.sha256()
    blocks = shown.get_text("dict", flags=pymupdf.TEXT_PRESERVE_IMAGES)["blocks"]
    same = [b for b in blocks if b["type"] == 1
            and all(abs(x - y) < 0.01 for x, y in zip(b["transform"], info["transform"], strict=True))]
    for block in same:
        for part in (block["image"], block.get("mask") or b""):
            found.update(f"{len(part)}\n".encode() + part)
    if not same:
        found.update(info["digest"])
    return found.hexdigest()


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
            words = pdf_text._words(pdf, page) + _hidden_words(pdf, page)
            with pdf_text._open(pdf) as doc:
                shown = pdf_text._page(doc, page)
                return read(shown, _placed(shown, words))
    except (ImageError, pdf_text.TextError):
        raise
    except Exception as exc:  # MuPDF raises several of its own on a broken object
        raise pdf_text.TextError("pdf_unreadable", f"cannot read page {page} of {pdf}: {exc}") from None


def page_pictures(pdf: Path, page: int) -> list[Picture]:
    return _look(pdf, page, lambda shown, placed: [picture for picture, _, _ in placed])


def cut(pdf: Path, page: int, number: int) -> Cut:
    """The picture as the page shows it, at twice its own resolution: the page's content, without the
    notes a viewer pins on it."""
    import pymupdf

    def draw(shown, placed) -> Cut:
        found = [(p, box, info) for p, box, info in placed if p.number == number]
        if not found:
            raise ImageError("image_not_found", f"page {page} places no picture {number}")
        picture, box, info = found[0]
        if picture.refused == "image_has_text":
            raise ImageError("image_has_text", f"picture {number} of page {page} has text of the document "
                             "over it: record the figure from the text (--quote)")
        if picture.refused == "image_in_pieces":
            raise ImageError("image_in_pieces", f"picture {number} of page {page} has another picture "
                             "along one of its sides: a piece alone may lack a heading or a note")
        if picture.refused == "image_off_page":
            raise ImageError("image_off_page", f"picture {number} goes out of page {page}: part of it is "
                             "not seen")
        if picture.refused:
            raise ImageError(picture.refused, f"picture {number} covers {picture.share:.0%} of the page and "
                             f"has {picture.width}x{picture.height} pixels: a table covers from "
                             f"{MIN_SHARE:.0%} to {MAX_SHARE:.0%} and no side is under {MIN_PIXELS} pixels")
        a, b, c, d = info["transform"][:4]  # where the picture's width and height go, in points
        zoom = ZOOM * max(picture.width / math.hypot(a, b), picture.height / math.hypot(c, d))
        zoom = min(zoom, MAX_SIDE / max(box.width, box.height))
        # the corner of the box on a whole pixel: the same picture placed elsewhere gives the same pixels
        matrix = pymupdf.Matrix(1, 0, 0, 1, -box.x0, -box.y0) * pymupdf.Matrix(zoom, zoom)
        pix = shown.get_pixmap(matrix=matrix, clip=box, alpha=False, annots=False)
        pixels = f"{pix.width}x{pix.height}x{pix.n}\n".encode() + pix.samples
        text = shown.get_text()
        return Cut(picture, pix.tobytes("png"), hashlib.sha256(pixels).hexdigest(),
                   hashlib.sha256(text.encode("utf-8")).hexdigest(), _picture_sha256(shown, info))

    return _look(pdf, page, draw)


def cut_record(data_dir: Path, name: str) -> Path:
    """Where the engine remembers the cut whose reader's folder has ``name``."""
    return data_dir / "images" / "cuts" / f"{name}.json"


def scratch(pdf: Path, page: int, number: int, out: Path, data_dir: Path) -> dict[str, Any]:
    """A new folder in ``out`` for one blind reader, named by the engine, with the picture and nothing
    else; the cut is remembered in the data folder."""
    if out.is_symlink():
        raise ImageError("image_folder_unusable", f"{out} is a link: give the folder itself")
    found = cut(pdf, page, number)
    name = f"read-{secrets.token_hex(8)}"
    folder, record = out / name, cut_record(data_dir, name)
    try:
        folder.mkdir(parents=True)
        (folder / TABLE).write_bytes(found.png)
        png = hashlib.sha256(found.png).hexdigest()
        record.parent.mkdir(parents=True, exist_ok=True)
        with record.open("x", encoding="utf-8") as handle:
            json.dump({"folder": str(folder.resolve()), "png_sha256": png,
                       "pixels_sha256": found.pixels_sha256, "picture_sha256": found.picture_sha256,
                       "page_text_sha256": found.page_text_sha256,
                       "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(), "page": page,
                       "image": number}, handle)
    except OSError as exc:
        raise ImageError("image_folder_unusable", f"cannot write in {out}: {exc}") from None
    return {"page": page, "image": number, "folder": str(folder), "png_sha256": png}
