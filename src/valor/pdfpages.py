"""``valor pdf-pages``: the pages of a printed report as images, for the visual review the skill does
(spec, "PDF report": «The skill renders every page to PNG and looks at each one (and a contact sheet of
all pages), checking what code cannot»), and the record that review leaves beside the report.

The images come from PyMuPDF at a fixed resolution, so they do not depend on the tools of the machine:
``page-001.png`` and on, and ``contact.png``, every page small on one sheet, four to a row. The
review record (``<report>.review.json``, ``valor-review/1``) says, for every page of the PDF, that it
was looked at and what was found; it holds the hash of the PDF it reviewed, so a review of an earlier
print does not count for a new one. ``check-delivery`` reads it (``check_review``).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

PAGE_DPI = 110  # legible for a reader of the page, small enough to look at forty of them
SHEET_COLUMNS = 4
SHEET_DPI = 60
REVIEW_FORMAT = "valor-review/1"


class PagesError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def review_path(report: Path) -> Path:
    return report.with_name(report.stem + ".review.json")


def render_pages(report: Path, out: Path, *, dpi: int = PAGE_DPI) -> dict[str, Any]:
    """One PNG per page and the contact sheet, in ``out`` (new or empty); what was written."""
    import pymupdf  # loaded only when a PDF is read

    from valor.pdfmap import is_valor_pdf

    if not is_valor_pdf(report):
        raise PagesError("not_a_report", f"{report} is not a report render-pdf wrote")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise PagesError("pages_not_empty", f"{out} exists and is not an empty folder")
    if not 30 <= dpi <= 300:
        raise PagesError("usage", "--dpi goes from 30 to 300")
    out.mkdir(parents=True, exist_ok=True)
    data = report.read_bytes()
    files = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            target = out / f"page-{number:03d}.png"
            page.get_pixmap(dpi=dpi).save(target)
            files.append(target.name)
        width, height = 595, 842  # every page drawn in an A4 portrait cell, landscape ones scaled in
        rows = -(-len(doc) // SHEET_COLUMNS)
        with pymupdf.open() as sheet:
            canvas = sheet.new_page(width=width * SHEET_COLUMNS / 2, height=height * rows / 2)
            for i in range(len(doc)):
                x, y = (i % SHEET_COLUMNS) * width / 2, (i // SHEET_COLUMNS) * height / 2
                cell = pymupdf.Rect(x + 4, y + 4, x + width / 2 - 4, y + height / 2 - 4)
                canvas.show_pdf_page(cell, doc, i)
            canvas.get_pixmap(dpi=SHEET_DPI).save(out / "contact.png")
        pages = len(doc)
    return {"pdf": str(report), "pdf_sha256": hashlib.sha256(data).hexdigest(), "pages": pages,
            "files": files, "contact": "contact.png", "folder": str(out), "dpi": dpi,
            "review": str(review_path(report))}


def check_review(review: Any, pdf: bytes, pages: int) -> list[tuple[str, str]]:
    """``(code, message)`` for each thing wrong with the review of a PDF of ``pages`` pages: it is of
    another PDF, a page was not looked at, the contact sheet was not, or a defect is still open."""
    if not isinstance(review, dict) or review.get("format") != REVIEW_FORMAT:
        return [("review_missing", f"the visual review is not a record of format {REVIEW_FORMAT}")]
    out = []
    if review.get("pdf_sha256") != hashlib.sha256(pdf).hexdigest():
        out.append(("review_of_another_pdf", "the review is of another print of the report: look at "
                                             "the pages of this one"))
    seen = [p.get("page") for p in review.get("pages", []) if isinstance(p, dict) and p.get("seen") is True]
    if sorted(seen) != list(range(1, pages + 1)):
        missing = sorted(set(range(1, pages + 1)) - set(seen))
        out.append(("review_pages", f"every page is looked at once: {pages} pages, missing {missing[:10]}"))
    if review.get("contact_sheet_seen") is not True:
        out.append(("review_contact_sheet", "the contact sheet of all the pages is looked at too"))
    open_defects = [d for p in review.get("pages", []) if isinstance(p, dict)
                    for d in p.get("defects", []) if isinstance(d, dict) and not d.get("fixed_in")]
    if open_defects or review.get("ok") is not True:
        out.append(("review_open_defects", "the review ends with every defect fixed in the stylesheet or "
                                           "the layout of a table (never in the figures) and ok: true"))
    return out


def read_review(report: Path) -> Any:
    try:
        return json.loads(review_path(report).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
