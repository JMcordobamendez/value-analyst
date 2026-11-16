"""tools/fetch_pdfs.py without a network: it trims a PDF to the pages asked, measures the text layer and
the printed page number of each, refuses what is over the budget or has no terms, and records the
SHA-256 of the whole original (a file given by hand is read instead of downloaded)."""

import hashlib
import io
import tomllib

import pymupdf
import pytest
from golden_support import load_tool
from reportlab.pdfgen import canvas

TERMS = "terms read on the day of the capture"
MANUAL = "descarga manual: 403 a clientes automáticos"


@pytest.fixture
def tool():
    return load_tool("fetch_pdfs")


def make_pdf(pages):
    """One page per ``(body_words, printed)``; the printed number goes alone at the foot."""
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pageCompression=0)
    for index, (words, printed) in enumerate(pages, start=1):
        text = pdf.beginText(40, 780)
        for row in range(0, words, 10):
            text.textLine(" ".join(f"w{index}x{n}" for n in range(row, min(row + 10, words))))
        pdf.drawText(text)
        if printed is not None:
            pdf.drawString(300, 30, str(printed))
        pdf.showPage()
    pdf.save()
    return buffer.getvalue()


ORIGINAL = make_pdf([(60, 7), (5, None), (80, 9)])


def page_text(raw, number):
    with pymupdf.open(stream=raw, filetype="pdf") as doc:
        return doc[number - 1].get_text()


def sources(tmp_path):
    with (tmp_path / "SOURCES.toml").open("rb") as fh:
        return tomllib.load(fh)


def run(tool, tmp_path, *extra, name="ACME", data=ORIGINAL, terms=TERMS):
    source = tmp_path.parent / f"{tmp_path.name}-in.pdf"  # beside the golden folder, never inside it
    source.write_bytes(data)
    argv = [name, "--file", str(source), "--year", "2025", "--kind", "annual", "--pages", "1,3",
            "--terms", terms]
    if "--pages" in extra:  # the caller's list replaces the default one
        at = extra.index("--pages")
        argv[argv.index("--pages") + 1] = extra[at + 1]
        extra = extra[:at] + extra[at + 2:]
    argv += extra
    return tool.main(argv, golden_dir=tmp_path)


def test_trim_keeps_only_the_pages_asked_and_their_text_layer(tool):
    trimmed = tool.trim(ORIGINAL, (1, 3))
    with pymupdf.open(stream=trimmed, filetype="pdf") as doc:
        assert doc.page_count == 2
    assert "w3x79" in page_text(trimmed, 2)
    assert "w3x79" not in page_text(trimmed, 1)


def test_measure_says_how_many_words_each_page_has_and_its_printed_number(tool):
    rows = tool.measure(ORIGINAL)
    assert [(r["pdf_page"], r["printed_page"], r["words"]) for r in rows] == [
        (1, 7, 61), (2, None, 5), (3, 9, 81)]


def test_a_page_with_fewer_than_20_words_is_reported_without_a_text_layer(tool, tmp_path, capsys):
    data = make_pdf([(19, None), (20, None)])
    assert run(tool, tmp_path, "--pages", "1,2", data=data) == 0
    assert "text layer on 1 of 2" in capsys.readouterr().out
    entry = sources(tmp_path)["ACME"]["2025-annual"]
    assert [p["words"] for p in entry["text_layer"]] == [19, 20]


def test_a_trimmed_file_over_the_budget_is_refused(tool, tmp_path, capsys):
    assert run(tool, tmp_path, "--max-kb", "1") == 2
    assert not list(tmp_path.rglob("*.pdf")) and not (tmp_path / "SOURCES.toml").exists()
    assert "over the budget" in capsys.readouterr().err


@pytest.mark.parametrize("terms", ["", "   ", "<what the terms say>"])
def test_empty_or_placeholder_terms_are_refused(tool, tmp_path, terms):
    assert run(tool, tmp_path, terms=terms) == 1
    assert not list(tmp_path.rglob("*.pdf")) and not (tmp_path / "SOURCES.toml").exists()


def test_the_entry_keeps_the_sha256_of_the_whole_original_not_of_the_extract(tool, tmp_path):
    assert run(tool, tmp_path) == 0
    entry = sources(tmp_path)["ACME"]["2025-annual"]
    assert entry["sha256"] == hashlib.sha256(ORIGINAL).hexdigest()
    assert entry["bytes"] == len(ORIGINAL)
    written = (tmp_path / "ACME" / "2025-annual.pdf").read_bytes()
    assert hashlib.sha256(written).hexdigest() != entry["sha256"]
    assert entry["pages_kept"] == [{"pdf_page": 1, "printed_page": 7}, {"pdf_page": 3, "printed_page": 9}]
    assert entry["terms"] == TERMS


def test_a_file_given_by_hand_is_read_instead_of_downloaded_and_the_source_says_so(tool, tmp_path):
    assert run(tool, tmp_path) == 0
    entry = sources(tmp_path)["ACME"]["2025-annual"]
    assert entry["source"] == MANUAL and entry["url"] == ""


def test_a_second_capture_is_added_beside_the_first(tool, tmp_path):
    assert run(tool, tmp_path) == 0
    assert run(tool, tmp_path, name="OTHER") == 0
    assert set(sources(tmp_path)) == {"ACME", "OTHER"}
