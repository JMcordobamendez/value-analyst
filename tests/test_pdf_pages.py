"""``valor pdf-pages``: every page of the report as an image and a contact sheet, and the record of the
visual review that ``check-delivery`` reads (Task 11)."""

import hashlib
import json

import pymupdf
import pytest

from valor.cli import main
from valor.pdfpages import REVIEW_FORMAT, check_review, review_path
from valor.pdfreport import render_pdf

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def report(aapl_world, tmp_path_factory):
    run = aapl_world.run
    names = [n for n in run["order"] if n != "summary_figures"][:4]
    body = "\n\n".join(f"{run['tables'][n]}" for n in names)
    text = f"# Apple\n\n## Resumen\n\n{run['tables']['summary_figures']}\n\n## Informe\n\n{body}\n"
    path = tmp_path_factory.mktemp("pages") / "Apple (AAPL) 2026-10-22.pdf"
    path.write_bytes(render_pdf(text, run))
    return path


def pages_of(path):
    with pymupdf.open(path) as doc:
        return len(doc)


def test_every_page_becomes_a_png_and_there_is_a_contact_sheet(report, tmp_path, capsys):
    out = tmp_path / "pages"
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 0
    made = json.loads(capsys.readouterr().out)
    count = pages_of(report)
    assert made["pages"] == count >= 3 and made["files"] == [f"page-{n:03d}.png" for n in range(1, count + 1)]
    assert all((out / name).read_bytes().startswith(PNG) for name in [*made["files"], "contact.png"])
    assert made["pdf_sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    assert made["review"] == str(review_path(report))
    first = pymupdf.Pixmap(str(out / "page-001.png"))  # A4 portrait at 110 dpi: 909 x 1286 pixels
    assert (abs(first.width - 909) <= 2, abs(first.height - 1286) <= 2) == (True, True)


def test_only_a_report_of_valor_into_an_empty_folder(report, tmp_path, capsys):
    other = tmp_path / "other.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(other)
    assert main(["pdf-pages", str(other), "--out", str(tmp_path / "a")]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "not_a_report"
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x").write_text("x")
    assert main(["pdf-pages", str(report), "--out", str(busy)]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "pages_not_empty"
    assert main(["pdf-pages", str(report), "--out", str(tmp_path / "b"), "--dpi", "1000"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"


def review(pdf: bytes, count: int, **change):
    base = {"format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf).hexdigest(),
            "contact_sheet_seen": True, "ok": True,
            "pages": [{"page": n, "seen": True, "defects": []} for n in range(1, count + 1)]}
    return {**base, **change}


def test_a_review_of_every_page_with_its_defects_fixed_passes():
    pdf = b"%PDF a print"
    fixed = review(pdf, 3)
    fixed["pages"][1]["defects"] = [{"what": "columnas apretadas", "fixed_in": "stylesheet"}]
    assert check_review(fixed, pdf, 3) == []


@pytest.mark.parametrize("change, code", [
    ({"pdf_sha256": "0" * 64}, "review_of_another_pdf"),
    ({"pages": [{"page": 1, "seen": True}, {"page": 3, "seen": True}]}, "review_pages"),
    ({"pages": [{"page": n, "seen": n != 2} for n in (1, 2, 3)]}, "review_pages"),
    ({"contact_sheet_seen": False}, "review_contact_sheet"),
    ({"ok": False}, "review_open_defects"),
    ({"pages": [{"page": 1, "seen": True, "defects": [{"what": "solapado"}]},
                {"page": 2, "seen": True}, {"page": 3, "seen": True}]}, "review_open_defects"),
    ({"format": "notes"}, "review_missing"),
])
def test_a_review_that_skips_a_page_or_is_of_another_pdf_is_a_finding(change, code):
    pdf = b"%PDF a print"
    assert [c for c, _ in check_review(review(pdf, 3, **change), pdf, 3)] == [code]
