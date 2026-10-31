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
import re
from collections import Counter
from pathlib import Path
from typing import Any

PAGE_DPI = 110  # legible for a reader of the page, small enough to look at forty of them
SHEET_COLUMNS = 4
SHEET_DPI = 60
REVIEW_FORMAT = "valor-review/1"
OWN_FILE = re.compile(r"page-\d{3}\.png|contact\.png")  # what render_pages writes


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

    if not report.is_file():
        raise PagesError("io", f"{report} does not exist or is not a file")
    if not is_valor_pdf(report):
        raise PagesError("not_a_report", f"{report} is not a report render-pdf wrote")
    if out.exists() and not out.is_dir():
        raise PagesError("pages_not_empty", f"{out} exists and is not a folder of pages")
    old = list(out.iterdir()) if out.is_dir() else []
    if any(not (f.is_file() and OWN_FILE.fullmatch(f.name)) for f in old):
        raise PagesError("pages_not_empty", f"{out} holds files that are not pages of this command: use "
                                            "an empty folder, or the one of an earlier pass")
    if not 30 <= dpi <= 300:
        raise PagesError("usage", "--dpi goes from 30 to 300")
    out.mkdir(parents=True, exist_ok=True)
    for f in old:  # the pages of an earlier pass: only what this command wrote is replaced
        f.unlink()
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


def _shape_problem(review: dict[str, Any]) -> str | None:
    """What is malformed in the record (the skill writes it by hand), or ``None``."""
    pages = review.get("pages")
    if not isinstance(pages, list) or not all(isinstance(p, dict) for p in pages):
        return "'pages' is a list with one object per page"
    for p in pages:
        if type(p.get("page")) is not int:
            return f"each page entry has 'page', a whole number (found {p.get('page')!r})"
        if not isinstance(p.get("seen"), bool):
            return f"page {p['page']}: 'seen' is true or false"
        defects = p.get("defects", [])
        if not isinstance(defects, list):
            return f"page {p['page']}: 'defects' is a list of objects {{what, fixed_in?}}"
        for d in defects:
            if not isinstance(d, dict) or not isinstance(d.get("what"), str) or not d["what"].strip():
                return f"page {p['page']}: a defect is an object with 'what' (text), not {d!r}"
            fixed = d.get("fixed_in")
            if fixed is not None and (not isinstance(fixed, str) or not fixed.strip()):
                return (f"page {p['page']}: 'fixed_in' names the later render that fixed the defect "
                        f"(text), not {fixed!r}")
    return None


def check_review(review: Any, pdf: bytes, pages: int) -> list[tuple[str, str]]:
    """``(code, message)`` for each thing wrong with the review of a PDF of ``pages`` pages: it is
    malformed (``review_shape``), it is of another PDF, a page was not looked at (or twice, or does not
    exist), the contact sheet was not, or a defect is still open (it names no ``fixed_in``)."""
    if not isinstance(review, dict) or review.get("format") != REVIEW_FORMAT:
        return [("review_missing", f"the visual review is not a record of format {REVIEW_FORMAT}")]
    wrong = _shape_problem(review)
    if wrong is not None:
        return [("review_shape", f"the visual review is malformed: {wrong}")]
    out = []
    if review.get("pdf_sha256") != hashlib.sha256(pdf).hexdigest():
        out.append(("review_of_another_pdf", "the review is of another print of the report: look at "
                                             "the pages of this one"))
    seen = Counter(p["page"] for p in review["pages"] if p["seen"])
    wanted = range(1, pages + 1)
    missing = [n for n in wanted if n not in seen]
    twice = sorted(n for n, times in seen.items() if times > 1)
    beyond = sorted(n for n in seen if n not in wanted)
    if missing or twice or beyond:
        out.append(("review_pages", f"every page is looked at once: {pages} pages; missing "
                                    f"{missing[:10]}, listed twice {twice[:10]}, "
                                    f"not in the PDF {beyond[:10]}"))
    if review.get("contact_sheet_seen") is not True:
        out.append(("review_contact_sheet", "the contact sheet of all the pages is looked at too"))
    open_defects = [d for p in review["pages"] for d in p.get("defects", []) if not d.get("fixed_in")]
    if open_defects or review.get("ok") is not True:
        out.append(("review_open_defects", "the review ends with every defect fixed in a later render "
                                           "(fixed_in names it; never the figures; a defect of "
                                           "the stylesheet or of a table is a change of the engine "
                                           "and stays open) and ok: true"))
    return out


def read_review(report: Path) -> Any:
    try:
        return json.loads(review_path(report).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
