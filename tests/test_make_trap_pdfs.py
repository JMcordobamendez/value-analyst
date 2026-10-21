import json

import pytest
from make_trap_pdfs import TRAPS, build
from pypdf import PdfReader


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("traps")
    return out, build(out)


def test_every_pdf_carries_the_text_layer_and_not_the_visible_numbers_when_they_differ(built):
    out, manifest = built
    for entry in manifest:
        text = PdfReader(out / entry["pdf"]).pages[0].extract_text()
        for label, cur, _ in entry["layer"]:
            assert label in text and cur in text
    digits = next(e for e in manifest if e["name"] == "digits")
    assert "9,999" in PdfReader(out / digits["pdf"]).pages[0].extract_text()
    assert "1,234" not in PdfReader(out / digits["pdf"]).pages[0].extract_text()


def test_the_control_is_consistent_and_the_traps_are_not(built):
    _, manifest = built
    by_name = {e["name"]: e for e in manifest}
    assert by_name["control"]["visible"] == by_name["control"]["layer"]
    assert all(by_name[n]["visible"] != by_name[n]["layer"] for n in TRAPS if n != "control")


def test_manifest_and_images_are_written(built):
    out, manifest = built
    assert json.loads((out / "manifest.json").read_text()) == json.loads(json.dumps(manifest))
    assert all((out / e["png"]).stat().st_size > 1000 for e in manifest)


def test_the_layer_is_invisible_and_a_missing_row_stays_missing(built):
    out, manifest = built
    for entry in manifest:
        stream = PdfReader(out / entry["pdf"]).pages[0].get_contents().get_data()
        assert b"3 Tr" in stream, entry["name"]
    missing = next(e for e in manifest if e["name"] == "missing_line")
    assert "Dividends" not in PdfReader(out / missing["pdf"]).pages[0].extract_text()
