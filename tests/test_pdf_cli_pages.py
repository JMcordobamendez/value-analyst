"""``valor pdf-fetch``, ``pdf-locate`` and ``pdf-rasterise``: a PDF on disk and its pages as PNG files, with
no store and no network (a fake transport stands in for the server)."""

import functools
import hashlib
import json
import re

import httpx
import pymupdf
import pytest
from pdf_support import TITLE, Page, running_title_pages
from test_pdf_fetch import URL, WORDS, make_pdf, serving

import valor.cli
from valor import snapshots
from valor.cli import main
from valor.documents import normalise_for_match
from valor.pdf import text

PNG = b"\x89PNG\r\n\x1a\n"
ROWS = tuple((f"Line {i}", i, i + 1) for i in range(1, 8))  # enough words for a text layer
SEC_CONTACT = "Someone someone@example.com"


def env(tmp_path):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_SEC_USER_AGENT": SEC_CONTACT}


def run(capsys, tmp_path, *argv):
    code = main(list(argv), env=env(tmp_path))
    return code, json.loads(capsys.readouterr().out)


@pytest.fixture
def server(monkeypatch):
    """``pdf-fetch`` goes through ``fetch_pdf``; the test hands it the transport of a fake server."""
    box = {}

    def serve(body: bytes, status: int = 200):
        box["server"] = serving(body, status)
        fetch = functools.partial(valor.cli.pdf_fetch.fetch_pdf, transport=box["server"].transport)
        monkeypatch.setattr(valor.cli.pdf_fetch, "fetch_pdf", fetch)
        return box["server"]

    return serve


@pytest.fixture
def report(tmp_path):
    """Pages printed 5 to 10 (PDF pages 1 to 6), every one with a text layer."""
    from pdf_support import make_pdf as draw

    return draw(tmp_path / "report.pdf", running_title_pages(5, 6, extra=ROWS))


@pytest.fixture
def scan(tmp_path):
    from pdf_support import make_pdf as draw

    return draw(tmp_path / "scan.pdf", [Page("Scan", ROWS, text_layer=False) for _ in range(3)])


def test_pdf_fetch_stores_the_pdf_under_its_sha256_and_answers_path_pages_and_text_layer(
        server, tmp_path, capsys):
    body = make_pdf([WORDS, WORDS, None])
    server(body)
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    digest = hashlib.sha256(body).hexdigest()
    target = tmp_path / "data" / "documents" / "pdf" / f"{digest}.pdf"
    assert code == 0
    assert out == {"path": str(target), "sha256": digest, "bytes": len(body), "pages": 3,
                   "text_layer_pages": 2, "url": URL}
    assert target.read_bytes() == body


@pytest.mark.parametrize("status", [403, 429])
def test_pdf_fetch_refuses_a_403_and_a_429_and_says_to_ask_for_the_file(server, tmp_path, capsys, status):
    fake = server(b"no", status)
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    assert code == 1 and out["error"] == "pdf_refused"
    assert "ask Josemi for the file" in out["message"] and "stop" in out["message"]
    assert len(fake.requests) == 1  # final: never retried


def test_pdf_fetch_does_not_say_stop_for_a_refusal_that_is_not_final(server, tmp_path, capsys, monkeypatch):
    server(b"gone", 404)
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    assert (code, out["error"]) == (1, "pdf_refused") and "404" in out["message"]
    assert "Josemi" not in out["message"] and "stop" not in out["message"]

    def times_out(request):
        raise httpx.ConnectTimeout("slow", request=request)

    slow = functools.partial(valor.cli.pdf_fetch.fetch_pdf, transport=httpx.MockTransport(times_out))
    monkeypatch.setattr(valor.cli.pdf_fetch, "fetch_pdf", slow)  # a later transport wins over the earlier
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    assert (code, out["error"]) == (1, "pdf_refused") and "ConnectTimeout" in out["message"]
    assert "Josemi" not in out["message"]


def test_pdf_fetch_needs_no_sec_contact_and_sends_the_web_user_agent(server, tmp_path, capsys):
    fake = server(make_pdf([WORDS]))
    code = main(["pdf-fetch", URL], env={"VALOR_DATA_DIR": str(tmp_path / "data")})  # no SEC contact
    assert code == 0
    capsys.readouterr()
    assert [r.headers["user-agent"] for r in fake.requests] == [snapshots.WEB_USER_AGENT]
    fake = server(make_pdf([WORDS + " again"]))
    assert main(["pdf-fetch", URL], env=env(tmp_path)) == 0  # with one, it still never leaves the machine
    assert "example.com" not in fake.requests[0].headers["user-agent"]


def test_pdf_fetch_codes_for_a_big_a_wrong_and_an_offline_download(server, tmp_path, capsys, monkeypatch):
    server(b"<html>not a pdf</html>")
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    assert (code, out["error"]) == (1, "pdf_not_a_pdf")
    monkeypatch.setattr(valor.cli.pdf_fetch, "MAX_PDF_BYTES", 100)
    server(make_pdf([WORDS]))
    code, out = run(capsys, tmp_path, "pdf-fetch", URL)
    assert (code, out["error"]) == (1, "pdf_too_large")
    code = main(["pdf-fetch", URL], env={**env(tmp_path), "VALOR_OFFLINE": "1"})
    assert (code, json.loads(capsys.readouterr().out)["error"]) == (1, "pdf_offline")


def test_pdf_locate_answers_the_pdf_pages_of_a_printed_page_and_the_sha256(report, tmp_path, capsys):
    code, out = run(capsys, tmp_path, "pdf-locate", str(report), "7")
    assert code == 0
    assert out == {"pdf_pages": [3], "text_layer": True,
                   "pdf_sha256": hashlib.sha256(report.read_bytes()).hexdigest()}
    assert out["pdf_pages"] == text.locate(report, 7)
    code, out = run(capsys, tmp_path, "pdf-locate", str(report), "99")
    assert (code, out["pdf_pages"]) == (0, [])


def test_pdf_locate_of_a_scanned_pdf_says_there_is_no_text_layer(scan, tmp_path, capsys):
    code, out = run(capsys, tmp_path, "pdf-locate", str(scan), "1")
    assert (code, out["pdf_pages"], out["text_layer"]) == (0, [], False)
    assert out["pdf_sha256"] == hashlib.sha256(scan.read_bytes()).hexdigest()


def test_pdf_rasterise_writes_one_png_per_page_at_200_dpi_and_a_record_and_refuses_a_folder_with_files(
        report, tmp_path, capsys):
    out_dir = tmp_path / "pages"
    code, out = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "2-4", str(out_dir))
    assert code == 0 and out["pages"] == [2, 3, 4] and out["dpi"] == 200
    assert sorted(p.name for p in out_dir.iterdir()) == [
        "page-002.png", "page-003.png", "page-004.png", "rasterised.json"]
    first = out_dir / "page-002.png"
    assert first.read_bytes().startswith(PNG)
    assert first.read_bytes() == text.rasterise(report, 2, 200)
    shot = pymupdf.Pixmap(str(first))  # A4 portrait at 200 dpi: 1654 x 2339
    assert abs(shot.width - 1654) <= 2 and abs(shot.height - 2339) <= 2
    kept = json.loads((out_dir / "rasterised.json").read_text(encoding="utf-8"))
    assert kept == {"pdf_sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
                    "pages": [2, 3, 4], "dpi": 200}
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "notes.txt").write_text("x")
    code, err = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "1", str(busy))
    assert (code, err.get("error")) == (1, "pages_not_empty")
    assert [p.name for p in busy.iterdir()] == ["notes.txt"]
    code, err = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "2-4", str(out_dir))
    assert (code, err.get("error")) == (1, "pages_not_empty")  # not even the folder of an earlier pass


def test_pdf_rasterise_answers_the_pdf_sha256_the_skill_copies_into_the_report(report, tmp_path, capsys):
    code, out = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "1,3", str(tmp_path / "p"))
    assert code == 0 and out["pages"] == [1, 3]
    assert out["pdf_sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    assert re.fullmatch(r"[0-9a-f]{64}", out["pdf_sha256"])
    assert out["files"] == ["page-001.png", "page-003.png"] and out["folder"] == str(tmp_path / "p")


def test_pdf_rasterise_records_its_pages_in_the_store_and_a_second_call_adds_to_them(
        report, tmp_path, capsys):
    digest = hashlib.sha256(report.read_bytes()).hexdigest()
    record = tmp_path / "data" / "documents" / "pdf" / f"{digest}.rasterised.json"
    run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "4-5", str(tmp_path / "a"))
    assert json.loads(record.read_text(encoding="utf-8")) == {
        "pdf_sha256": digest, "pages": [4, 5], "dpi": 200}
    code, out = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "2,5-6", str(tmp_path / "b"))
    assert code == 0 and out["pages"] == [2, 5, 6]  # this call's pages
    assert json.loads(record.read_text(encoding="utf-8")) == {
        "pdf_sha256": digest, "pages": [2, 4, 5, 6], "dpi": 200}  # the union, not the last batch
    kept = json.loads((tmp_path / "b" / "rasterised.json").read_text(encoding="utf-8"))
    assert kept["pages"] == [2, 5, 6]  # the folder says what is in it


def test_pdf_rasterise_refuses_a_page_that_is_not_there_and_leaves_nothing(report, tmp_path, capsys):
    for pages in ("7", "0", "3-9", "2-", "b", "4-2"):
        code, err = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", pages, str(tmp_path / "x"))
        assert code == 1 and err["error"] in ("usage", "page_out_of_range"), pages
        assert not (tmp_path / "x").exists() and not (tmp_path / "data").exists()


def test_a_pdf_that_does_not_open_is_pdf_unreadable(tmp_path, capsys):
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"%PDF-1.7\nnot a document\n")
    for argv in (("pdf-locate", str(broken), "1"), ("pdf-locate", str(tmp_path / "missing.pdf"), "1"),
                 ("pdf-rasterise", str(broken), "--pages", "1", str(tmp_path / "o")),
                 ("pdf-rasterise", str(tmp_path / "missing.pdf"), "--pages", "1", str(tmp_path / "o"))):
        code, err = run(capsys, tmp_path, *argv)
        assert (code, err["error"]) == (1, "pdf_unreadable"), argv
    assert not (tmp_path / "o").exists()


def test_every_error_code_of_these_commands_is_in_the_error_vocabulary():
    codes = {"pdf_refused", "pdf_too_large", "pdf_not_a_pdf", "pdf_offline", "pdf_unreadable",
             "pages_not_empty"}
    assert codes <= set(valor.cli.PDF_ERROR_CODES)
    assert all(re.fullmatch(r"[a-z]+(_[a-z]+)*", c) for c in valor.cli.PDF_ERROR_CODES)
    assert valor.cli.error_code(text.TextError("pdf_unreadable", "x")) == "pdf_unreadable"


def test_pdf_locate_says_text_layer_only_if_every_located_page_has_one(tmp_path, capsys):
    from pdf_support import make_pdf as draw

    page = Page("Notes", (), footer=f"{TITLE} 2022 7", note=None, years=None)  # a footer and a title only
    pages = [*running_title_pages(5, 2, extra=ROWS), page]
    thin = draw(tmp_path / "thin.pdf", pages)
    assert text.locate(thin, 7) == [3] and text.locate(thin, 5) == [1]
    assert not text.has_text_layer(thin, 3) and text.has_text_layer(thin, 1)
    assert run(capsys, tmp_path, "pdf-locate", str(thin), "7")[1]["text_layer"] is False
    assert run(capsys, tmp_path, "pdf-locate", str(thin), "5")[1]["text_layer"] is True
    assert run(capsys, tmp_path, "pdf-locate", str(thin), "99")[1]["text_layer"] is False


def test_a_text_error_that_escapes_a_command_keeps_its_own_code(report, tmp_path, capsys, monkeypatch):
    def out_of_range(pdf, printed):
        raise text.TextError("page_out_of_range", "page 9 of a PDF of 6 pages")

    monkeypatch.setattr(valor.cli.pdf_text, "locate", out_of_range)
    code, err = run(capsys, tmp_path, "pdf-locate", str(report), "7")
    assert (code, err["error"]) == (1, "page_out_of_range")


def test_a_page_that_cannot_be_drawn_leaves_no_png_and_the_batch_can_be_asked_again(
        report, tmp_path, capsys, monkeypatch):
    real = text.rasterise

    def fails_on_the_second(pdf, page, dpi=text.RASTER_DPI):
        if page == 3:
            raise RuntimeError("cannot draw")
        return real(pdf, page, dpi)

    monkeypatch.setattr(valor.cli.pdf_text, "rasterise", fails_on_the_second)
    fresh, empty = tmp_path / "fresh", tmp_path / "empty"
    empty.mkdir()
    for folder in (fresh, empty):
        code, err = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "2-4", str(folder))
        assert (code, err.get("error")) == (1, "pdf_unreadable") and "page 3" in err["message"]
    assert not fresh.exists()  # the folder this call made goes too
    assert list(empty.iterdir()) == []  # the one it was given stays, as it was
    assert not list((tmp_path / "data").rglob("*.rasterised.json"))
    monkeypatch.setattr(valor.cli.pdf_text, "rasterise", real)
    code, out = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "2-4", str(empty))
    assert (code, out["pages"]) == (0, [2, 3, 4])


def test_the_store_record_keeps_only_pages_of_this_pdf_at_this_resolution(report, tmp_path, capsys):
    digest = hashlib.sha256(report.read_bytes()).hexdigest()
    record = tmp_path / "data" / "documents" / "pdf" / f"{digest}.rasterised.json"
    record.parent.mkdir(parents=True)

    def batch(name):
        code, _ = run(capsys, tmp_path, "pdf-rasterise", str(report), "--pages", "1", str(tmp_path / name))
        assert code == 0
        return json.loads(record.read_text(encoding="utf-8"))

    def earlier(**fields):
        record.write_text(json.dumps({"pdf_sha256": digest, "pages": [4], "dpi": 200, **fields}))

    earlier(pages=[0, 4, 6, 7, 99, "5", True, 2.0])  # only 4 and 6 are pages of a PDF of six
    assert batch("a")["pages"] == [1, 4, 6]
    earlier(pdf_sha256="0" * 64)
    assert batch("b")["pages"] == [1]  # another PDF's record
    earlier(dpi=110)
    assert batch("c") == {"pdf_sha256": digest, "pages": [1], "dpi": 200}  # another resolution
    record.write_text("{ not json")
    assert batch("d")["pages"] == [1]
    record.write_text("[1, 2]")
    assert batch("e")["pages"] == [1]
    earlier(pages="4")  # not a list
    assert batch("f")["pages"] == [1]


def test_pdf_locate_finds_an_f_page_of_a_prospectus_and_not_the_plain_page(tmp_path, capsys):
    from pdf_support import make_pdf as draw

    pdf = draw(tmp_path / "prospectus.pdf", [Page("Risk factors", ROWS, footer="12"),
                                             Page("Income statement", ROWS, footer="F-12")])
    code, out = run(capsys, tmp_path, "pdf-locate", str(pdf), "F-12")
    assert (code, out["pdf_pages"]) == (0, [2])
    code, out = run(capsys, tmp_path, "pdf-locate", str(pdf), "12")
    assert (code, out["pdf_pages"]) == (0, [1])


def test_pdf_text_prints_the_page_as_quotations_are_compared_with_it(tmp_path, capsys):
    from pdf_support import make_pdf as draw

    pdf = draw(tmp_path / "t.pdf", [Page("Borrowings", (("Loans  falling due", "42,462", "1,313"),))])
    code, out = run(capsys, tmp_path, "pdf-text", str(pdf), "--page", "1")
    assert (code, out["pdf_page"], out["text_layer"]) == (0, 1, True)
    assert "Loans falling due 42,462 1,313" in out["text"] and "  " not in out["text"]
    assert normalise_for_match(out["text"]) == normalise_for_match(text.page_text(pdf, 1))
    code, out = run(capsys, tmp_path, "pdf-text", str(pdf), "--page", "2")
    assert (code, out["error"]) == (1, "page_out_of_range")


def test_pdf_text_of_a_scanned_page_says_there_is_no_text_layer(scan, tmp_path, capsys):
    code, out = run(capsys, tmp_path, "pdf-text", str(scan), "--page", "1")
    assert (code, out["text_layer"], out["text"]) == (0, False, "")
