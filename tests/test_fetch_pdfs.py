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


def captured(tmp_path, name, year):
    return sources(tmp_path)[name][f"{year}-annual"]


def run_year(tool, tmp_path, name, year, **kwargs):
    source = tmp_path.parent / f"{tmp_path.name}-in.pdf"
    source.write_bytes(kwargs.get("data", ORIGINAL))
    argv = [name, "--file", str(source), "--year", str(year), "--kind", "annual",
            "--pages", kwargs.get("pages", "1,3"), "--terms", kwargs.get("terms", TERMS)]
    return tool.main(argv + kwargs.get("extra", []), golden_dir=tmp_path)


def test_a_second_year_of_the_same_company_keeps_the_first(tool, tmp_path):
    assert run_year(tool, tmp_path, "ACME", 2024, data=make_pdf([(60, 7), (50, 8)]), pages="1") == 0
    first = captured(tmp_path, "ACME", 2024)
    assert run_year(tool, tmp_path, "ACME", 2025) == 0
    assert captured(tmp_path, "ACME", 2024) == first
    assert set(sources(tmp_path)["ACME"]) == {"2024-annual", "2025-annual"}


def test_capturing_the_same_year_and_kind_again_replaces_only_that_entry(tool, tmp_path):
    assert run_year(tool, tmp_path, "ACME", 2024) == 0
    assert run_year(tool, tmp_path, "ACME", 2025) == 0
    first = captured(tmp_path, "ACME", 2024)
    assert run_year(tool, tmp_path, "ACME", 2025, pages="1", terms="newer terms") == 0
    assert captured(tmp_path, "ACME", 2024) == first
    again = captured(tmp_path, "ACME", 2025)
    assert again["terms"] == "newer terms" and len(again["pages_kept"]) == 1


def test_a_file_may_come_with_its_url_and_a_note_on_why(tool, tmp_path):
    assert run(tool, tmp_path, "--url", "https://example.com/ar.pdf", "--note", "behind a cookie wall") == 0
    entry = captured(tmp_path, "ACME", 2025)
    assert (entry["url"], entry["source"]) == ("https://example.com/ar.pdf", "behind a cookie wall")
    assert run(tool, tmp_path, "--url", "https://example.com/ar.pdf", name="PLAIN") == 0
    assert captured(tmp_path, "PLAIN", 2025)["source"] == MANUAL


def test_without_a_url_or_a_file_nothing_is_asked(tool, tmp_path):
    with pytest.raises(SystemExit) as stop:
        tool.main(["ACME", "--year", "2025", "--kind", "annual", "--pages", "1", "--terms", TERMS],
                  golden_dir=tmp_path)
    assert stop.value.code == 2


def test_control_characters_in_the_terms_still_give_a_readable_sources_file(tool, tmp_path):
    terms = "line\x01 one\x7f and\ttab"
    assert run(tool, tmp_path, terms=terms) == 0
    assert captured(tmp_path, "ACME", 2025)["terms"] == terms


def test_a_sources_file_that_would_not_read_back_is_refused_before_anything_is_written(
        tool, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(tool, "render", lambda sources: "not = [toml")
    assert run(tool, tmp_path) == 1
    assert not list(tmp_path.rglob("*.pdf")) and not (tmp_path / "SOURCES.toml").exists()


def test_a_broken_sources_file_is_reported_not_a_traceback(tool, tmp_path, capsys):
    (tmp_path / "SOURCES.toml").write_text("not = [toml", encoding="utf-8")
    assert run(tool, tmp_path) == 1
    assert "fetch_pdfs:" in capsys.readouterr().err
    assert not list(tmp_path.rglob("ACME"))


def test_the_url_branch_downloads_and_records_the_real_url_hash_and_size(tool, tmp_path):
    held = tmp_path.parent / f"{tmp_path.name}-held.pdf"
    held.write_bytes(ORIGINAL)
    asked = []

    def fake_fetch(url, folder):
        asked.append(url)
        return type("Fetched", (), {"path": held})()

    argv = ["ACME", "--url", "https://example.com/a.pdf", "--year", "2025", "--kind", "annual",
            "--pages", "1,3", "--terms", TERMS]
    assert tool.main(argv, golden_dir=tmp_path, fetch=fake_fetch) == 0
    assert asked == ["https://example.com/a.pdf"]
    entry = captured(tmp_path, "ACME", 2025)
    assert entry["url"] == "https://example.com/a.pdf"
    assert entry["sha256"] == hashlib.sha256(ORIGINAL).hexdigest() and entry["bytes"] == len(ORIGINAL)
    assert entry["source"] != MANUAL and entry["captured"]


def test_a_printed_number_at_the_top_of_the_page_is_found(tool):
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pageCompression=0)
    pdf.drawString(300, 800, "12")
    for row in range(6):  # more than the two lines at each end, so only the header rule finds it
        pdf.drawString(40, 700 - 20 * row, f"body text of the page line {row}")
    pdf.showPage()
    pdf.save()
    assert tool.measure(buffer.getvalue())[0]["printed_page"] == 12


def test_the_pages_kept_are_numbered_as_in_the_original_not_in_the_extract(tool, tmp_path):
    assert run(tool, tmp_path, "--pages", "2,3", data=make_pdf([(60, 7), (50, 8), (40, 9)])) == 0
    entry = captured(tmp_path, "ACME", 2025)
    assert entry["pages_kept"] == [{"pdf_page": 2, "printed_page": 8}, {"pdf_page": 3, "printed_page": 9}]
    assert [p["pdf_page"] for p in entry["text_layer"]] == [2, 3]


def test_trim_keeps_the_order_asked(tool):
    trimmed = tool.trim(ORIGINAL, (3, 1))
    assert "w3x79" in page_text(trimmed, 1) and "w1x59" in page_text(trimmed, 2)


def test_by_default_an_extract_of_over_600_kb_is_refused(tool, tmp_path, capsys):
    import random

    rng = random.Random(1)
    words = [f"{rng.getrandbits(40):010x}" for _ in range(100_000)]
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer)
    for start in range(0, len(words), 500):
        text = pdf.beginText(10, 800)
        text.setFont("Helvetica", 4)
        for row in range(start, start + 500, 25):
            text.textLine(" ".join(words[row:row + 25]))
        pdf.drawText(text)
        pdf.showPage()
    pdf.save()
    assert run(tool, tmp_path, "--pages", "1-200", data=buffer.getvalue()) == 2
    assert "budget of 600 KB" in capsys.readouterr().err


def test_hand_corrected_printed_pages_survive_a_later_capture(tool, tmp_path):
    assert run(tool, tmp_path) == 0
    text = (tmp_path / "SOURCES.toml").read_text(encoding="utf-8")
    first = '{ pdf_page = 1, printed_page = 7 }'
    assert first in text
    marked = ('{ pdf_page = 1, printed_page = 7, printed_by_hand = true, printed_page_tool = 17 }')
    (tmp_path / "SOURCES.toml").write_text(text.replace(first, marked), encoding="utf-8")
    assert run(tool, tmp_path, name="OTHER") == 0
    kept = captured(tmp_path, "ACME", 2025)["pages_kept"]
    assert kept[0] == {"pdf_page": 1, "printed_page": 7, "printed_by_hand": True, "printed_page_tool": 17}
    assert "printed_by_hand = true" in (tmp_path / "SOURCES.toml").read_text(encoding="utf-8")


def test_the_committed_sources_file_marks_the_five_hand_corrections(tool):
    import tomllib as toml

    sources = toml.loads((tool.GOLDEN_DIR / "SOURCES.toml").read_text(encoding="utf-8"))
    marked = {(name, report, item["pdf_page"]): (item["printed_page"], item["printed_page_tool"])
              for name, reports in sources.items() for report, body in reports.items()
              for item in body["pages_kept"] if item.get("printed_by_hand") and not item.get("spread")}
    assert marked == {
        ("INDITEX", "2018-annual", 331): (331, 17), ("INDITEX", "2018-annual", 334): (334, 436),
        ("NESTLE", "2022-consolidated-fs", 4): (70, 184), ("NESTLE", "2023-consolidated-fs", 4): (74, 188),
        ("NESTLE", "2024-consolidated-fs", 4): (78, 188)}
    assert tool.render(sources) == (tool.GOLDEN_DIR / "SOURCES.toml").read_text(encoding="utf-8")


# --rebuild: the extracts are rebuilt from the record, never from a copy kept in git

def sha(data):
    return hashlib.sha256(data).hexdigest()


def seed(tool, tmp_path, *, original=ORIGINAL, source="download", url="https://example.com/a.pdf",
         sha256=None, name="ACME", pages=(1, 3)):
    """A SOURCES.toml with one entry for ``original``, as the capture would have written it."""
    rows = tool.measure(tool.trim(original, pages))
    record = tool.entry(url=url, source=source, original=original, pages=pages, rows=rows,
                        captured="2026-11-16", terms=TERMS)
    if sha256:
        record["sha256"] = sha256
    record_file = tmp_path / "SOURCES.toml"
    known = tomllib.loads(record_file.read_text(encoding="utf-8")) if record_file.exists() else {}
    known.setdefault(name, {})["2025-annual"] = record
    record_file.write_text(tool.render(known), encoding="utf-8")
    return record


def fetcher(tmp_path, data, asked):
    held = tmp_path.parent / f"{tmp_path.name}-held.pdf"
    held.write_bytes(data)

    def fake_fetch(url, folder):
        asked.append(url)
        return type("Fetched", (), {"path": held})()

    return fake_fetch


def test_rebuild_writes_the_same_pages_the_capture_kept(tool, tmp_path, capsys):
    seed(tool, tmp_path)
    asked = []
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, asked)) == 0
    assert asked == ["https://example.com/a.pdf"]
    rebuilt = (tmp_path / "ACME" / "2025-annual.pdf").read_bytes()
    assert page_text(rebuilt, 1) == page_text(ORIGINAL, 1) and page_text(rebuilt, 2) == page_text(ORIGINAL, 3)
    assert pymupdf.open(stream=rebuilt, filetype="pdf").page_count == 2
    assert "rebuilt ACME 2025-annual" in capsys.readouterr().out


def test_rebuild_refuses_an_original_that_changed_and_writes_nothing_for_it(tool, tmp_path, capsys):
    seed(tool, tmp_path)
    changed = make_pdf([(60, 7), (5, None), (81, 9)])
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, changed, [])) == 1
    assert not list(tmp_path.rglob("*.pdf"))
    err = capsys.readouterr().err
    assert "ACME 2025-annual" in err and "SHA-256" in err and "changed" in err


def test_rebuild_never_edits_sources_toml(tool, tmp_path):
    seed(tool, tmp_path)
    before = (tmp_path / "SOURCES.toml").read_bytes()
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, [])) == 0
    changed = make_pdf([(1, 1)])
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, changed, [])) == 1
    assert (tmp_path / "SOURCES.toml").read_bytes() == before


def test_rebuild_skips_an_entry_given_by_hand_and_says_so(tool, tmp_path, capsys):
    seed(tool, tmp_path, source=MANUAL, url="")
    asked = []
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, asked)) == 0
    assert asked == [] and not list(tmp_path.rglob("*.pdf"))
    assert "needs the file by hand" in capsys.readouterr().out


def test_rebuild_reads_a_file_given_for_a_manual_entry(tool, tmp_path):
    seed(tool, tmp_path, source=MANUAL, url="")
    given = tmp_path.parent / f"{tmp_path.name}-given.pdf"
    given.write_bytes(ORIGINAL)
    argv = ["--rebuild", "ACME", "--file", "ACME", "2025-annual", str(given)]
    assert tool.main(argv, golden_dir=tmp_path, fetch=fetcher(tmp_path, b"", [])) == 0
    assert (tmp_path / "ACME" / "2025-annual.pdf").exists()


def test_rebuild_of_a_file_given_by_hand_is_refused_when_its_hash_differs(tool, tmp_path, capsys):
    seed(tool, tmp_path, source=MANUAL, url="")
    given = tmp_path.parent / f"{tmp_path.name}-given.pdf"
    given.write_bytes(make_pdf([(9, 1)]))
    argv = ["--rebuild", "--file", "ACME", "2025-annual", str(given)]
    assert tool.main(argv, golden_dir=tmp_path) == 1
    assert not list(tmp_path.rglob("*.pdf")) and "SHA-256" in capsys.readouterr().err


def test_rebuild_only_the_names_asked(tool, tmp_path):
    seed(tool, tmp_path)
    text = (tmp_path / "SOURCES.toml").read_text(encoding="utf-8")
    other = text.replace("[ACME.", "[OTHER.")
    (tmp_path / "SOURCES.toml").write_text(text + other.split("\n", 1)[1], encoding="utf-8")
    assert tool.main(["--rebuild", "OTHER"], golden_dir=tmp_path,
                     fetch=fetcher(tmp_path, ORIGINAL, [])) == 0
    assert (tmp_path / "OTHER" / "2025-annual.pdf").exists() and not (tmp_path / "ACME").exists()


def test_rebuild_of_an_unknown_name_is_reported(tool, tmp_path, capsys):
    seed(tool, tmp_path)
    assert tool.main(["--rebuild", "NOPE"], golden_dir=tmp_path) == 1
    assert "NOPE" in capsys.readouterr().err


def test_rebuild_reports_a_refused_download_and_goes_on(tool, tmp_path, capsys):
    seed(tool, tmp_path)

    def refusing(url, folder):
        raise tool.PdfFetchError("pdf_refused", "the server answered 403")

    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=refusing) == 1
    assert "403" in capsys.readouterr().err and not list(tmp_path.rglob("*.pdf"))


def test_spread_pages_keep_their_marks_through_a_later_capture(tool, tmp_path):
    assert run(tool, tmp_path) == 0
    text = (tmp_path / "SOURCES.toml").read_text(encoding="utf-8")
    first = "{ pdf_page = 1, printed_page = 7 }"
    marked = ("{ pdf_page = 1, printed_page = 6, printed_by_hand = true, printed_page_tool = 7, "
              "spread = true }")
    (tmp_path / "SOURCES.toml").write_text(text.replace(first, marked), encoding="utf-8")
    assert run(tool, tmp_path, name="OTHER") == 0
    assert captured(tmp_path, "ACME", 2025)["pages_kept"][0] == {
        "pdf_page": 1, "printed_page": 6, "printed_by_hand": True, "printed_page_tool": 7, "spread": True}


def test_the_committed_sources_file_gives_diageo_2025_the_half_that_holds_the_statement(tool):
    import tomllib as toml

    sources = toml.loads((tool.GOLDEN_DIR / "SOURCES.toml").read_text(encoding="utf-8"))
    kept = {item["pdf_page"]: item for item in sources["DIAGEO"]["2025-financial-statements"]["pages_kept"]}
    assert kept[1] == {"pdf_page": 1, "printed_page": 139}  # the contents page is not a spread
    assert [(n, kept[n]["printed_page"], kept[n].get("printed_page_tool"), kept[n].get("printed_by_hand"),
             kept[n]["spread"]) for n in (6, 7, 8, 10, 19)] == [
        (6, 148, 149, True, True), (7, 150, 151, True, True), (8, 152, 153, True, True),
        (10, 157, None, None, True), (19, 174, 175, True, True)]


def test_rebuild_skips_a_manual_entry_that_has_a_url_too(tool, tmp_path, capsys):
    seed(tool, tmp_path, source=MANUAL)  # the Unilever shape: a recorded url, but given by hand
    asked = []
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, asked)) == 0
    assert asked == [] and not list(tmp_path.rglob("*.pdf"))
    assert "needs the file by hand" in capsys.readouterr().out


def test_rebuild_goes_on_after_a_refused_entry(tool, tmp_path, capsys):
    seed(tool, tmp_path, url="https://example.com/changed.pdf")  # ACME comes first and is refused
    seed(tool, tmp_path, name="ZED", url="https://example.com/same.pdf")
    held = {"https://example.com/changed.pdf": make_pdf([(9, 1), (9, 2), (9, 3)]),
            "https://example.com/same.pdf": ORIGINAL}

    def fake_fetch(url, folder):
        path = tmp_path.parent / f"{tmp_path.name}-{hashlib.sha256(url.encode()).hexdigest()[:8]}.pdf"
        path.write_bytes(held[url])
        return type("Fetched", (), {"path": path})()

    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fake_fetch) == 1
    assert not (tmp_path / "ACME").exists() and (tmp_path / "ZED" / "2025-annual.pdf").exists()
    assert "ACME 2025-annual" in capsys.readouterr().err


def test_rebuild_keeps_the_order_of_pages_kept(tool, tmp_path):
    seed(tool, tmp_path, pages=(3, 1))
    assert tool.main(["--rebuild"], golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, [])) == 0
    rebuilt = (tmp_path / "ACME" / "2025-annual.pdf").read_bytes()
    assert "w3x79" in page_text(rebuilt, 1) and "w1x59" in page_text(rebuilt, 2)


def test_rebuild_reports_a_file_whose_key_matches_no_entry(tool, tmp_path, capsys):
    seed(tool, tmp_path)
    argv = ["--rebuild", "--file", "ACME", "2030-annual", "/nowhere.pdf"]
    assert tool.main(argv, golden_dir=tmp_path, fetch=fetcher(tmp_path, ORIGINAL, [])) == 1
    assert "ACME 2030-annual" in capsys.readouterr().err
