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


def page(n, **extra):
    return {"page": n, "seen": True, "defects": [], **extra}


@pytest.mark.parametrize("pages", [
    5, "x", [3], [{"page": "1", "seen": True}], [{"page": True, "seen": True}], [{"page": 1.0, "seen": True}],
    [{"page": 1, "seen": "yes"}], [{"page": 1, "seen": True, "defects": None}],
    [{"page": 1, "seen": True, "defects": "overlap"}],
    [{"page": 1, "seen": True, "defects": ["solapado en la tabla"]}],
    [{"page": 1, "seen": True, "defects": [{"what": "x", "fixed_in": True}]}],
    [{"page": 1, "seen": True, "defects": [{"what": "x", "fixed_in": ""}]}],
    [{"page": 1, "seen": True, "defects": [{"fixed_in": "render 2"}]}],
])
def test_a_malformed_record_is_its_own_finding_and_never_a_pass(pages):
    pdf = b"%PDF a print"
    assert [c for c, _ in check_review(review(pdf, 1, pages=pages), pdf, 1)] == ["review_shape"]


def test_a_page_listed_twice_or_beyond_the_pdf_says_so():
    pdf = b"%PDF a print"
    ((code, message),) = check_review(review(pdf, 2, pages=[page(1), page(1), page(2), page(3)]), pdf, 2)
    assert code == "review_pages" and "listed twice [1]" in message and "not in the PDF [3]" in message


def test_a_defect_that_names_the_render_that_fixed_it_passes():
    pdf = b"%PDF a print"
    fixed = review(pdf, 1, pages=[page(1, defects=[{"what": "solapado", "fixed_in": "impresión 2"}])])
    assert check_review(fixed, pdf, 1) == []


def test_the_contact_sheet_holds_every_page_four_to_a_row(report, tmp_path, capsys):
    out = tmp_path / "pages"
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 0
    count = json.loads(capsys.readouterr().out)["pages"]
    sheet = pymupdf.Pixmap(str(out / "contact.png"))
    rows = -(-count // 4)
    assert (sheet.width, sheet.height) == (round(595 * 4 / 2 * 60 / 72), round(842 * rows / 2 * 60 / 72))
    cell_w, cell_h = sheet.width // 4, sheet.height // rows
    for i in range(count):  # every page has left something on its cell of the sheet
        x, y = (i % 4) * cell_w, (i // 4) * cell_h
        box = pymupdf.IRect(x, y, x + cell_w, y + cell_h)
        region = sheet.samples_mv
        stride = sheet.stride
        n = sheet.n
        dark = sum(1 for yy in range(box.y0, box.y1, 3) for xx in range(box.x0, box.x1, 3)
                   if min(region[yy * stride + xx * n:yy * stride + xx * n + 3]) < 200)
        assert dark > 20, i


def test_a_missing_pdf_is_an_io_error_and_a_file_is_no_folder(report, tmp_path, capsys):
    assert main(["pdf-pages", str(tmp_path / "no-such.pdf"), "--out", str(tmp_path / "a")]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "io"
    a_file = tmp_path / "file"
    a_file.write_text("x")
    assert main(["pdf-pages", str(report), "--out", str(a_file)]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "pages_not_empty"


def test_a_second_pass_replaces_only_the_pages_it_wrote(report, tmp_path, capsys):
    out = tmp_path / "pages"
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 0
    capsys.readouterr()
    (out / "page-099.png").write_bytes(b"old")  # a page of an earlier, longer print
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 0
    capsys.readouterr()
    assert not (out / "page-099.png").exists() and (out / "contact.png").is_file()
    (out / "notes.txt").write_text("mine")
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "pages_not_empty"
    assert (out / "notes.txt").read_text() == "mine" and (out / "page-001.png").is_file()  # nothing touched
