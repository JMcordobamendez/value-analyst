"""The bounded download of a PDF: no network, a fake transport stands in for the server."""

import hashlib
import io

import httpx
import pytest

from valor import snapshots
from valor.pdf import fetch
from valor.pdf.fetch import FetchedPdf, PdfFetchError, fetch_pdf

URL = "https://example.com/report.pdf"
WORDS = " ".join(f"word{i}" for i in range(40))


def make_pdf(pages: list[str | None]) -> bytes:
    """One page per entry: text, or None for a page that holds only an image (no text layer)."""
    from PIL import Image
    from reportlab.lib.utils import ImageReader
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf)
    for text in pages:
        if text is None:
            pdf.drawImage(ImageReader(Image.new("RGB", (60, 60), "grey")), 100, 500, 200, 200)
        else:
            words = text.split()
            for row in range(0, len(words), 8):  # short lines: a long one runs off the page
                pdf.drawString(72, 700 - 14 * (row // 8), " ".join(words[row:row + 8]))
        pdf.showPage()
    pdf.save()
    return buf.getvalue()


class Server:
    """A fake transport: answers from a handler and keeps what it was asked."""

    def __init__(self, handler):
        self.requests: list[httpx.Request] = []
        self._handler = handler
        self.transport = httpx.MockTransport(self._answer)

    def _answer(self, request):
        self.requests.append(request)
        return self._handler(request)


def serving(body: bytes, status: int = 200) -> Server:
    return Server(lambda request: httpx.Response(status, content=body))


def test_a_download_over_the_cap_is_refused_before_it_is_kept(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "MAX_PDF_BYTES", 1000)
    server = serving(make_pdf([WORDS]) + b"\n" * 5000)
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_too_large"
    assert list(tmp_path.iterdir()) == []


def test_a_body_without_the_pdf_magic_is_refused(tmp_path):
    server = serving(b"<html>not a pdf, just a page</html>")
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_not_a_pdf"
    assert list(tmp_path.iterdir()) == []


def test_a_body_with_the_magic_that_pymupdf_cannot_open_is_refused(tmp_path):
    server = serving(b"%PDF-1.7\nthis is not a real document\n")
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_not_a_pdf"
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_is_final_and_never_retried(tmp_path, status):
    server = serving(b"no", status)
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_refused"
    assert len(server.requests) == 1


def test_the_request_carries_the_web_user_agent_and_never_the_sec_contact(tmp_path, monkeypatch):
    monkeypatch.setenv("VALOR_SEC_USER_AGENT", "Someone someone@example.com")
    server = serving(make_pdf([WORDS]))
    fetch_pdf(URL, tmp_path, transport=server.transport)
    assert [r.headers["user-agent"] for r in server.requests] == [snapshots.WEB_USER_AGENT]
    assert "example.com" not in server.requests[0].headers["user-agent"]


def test_a_redirect_to_an_excluded_host_is_refused(tmp_path):
    pdf = make_pdf([WORDS])

    def handler(request):
        if request.url.host == "example.com":
            return httpx.Response(302, headers={"location": "https://chatgpt.com/share/x.pdf"})
        return httpx.Response(200, content=pdf)

    server = Server(handler)
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_refused"
    assert "snapshot_excluded" in str(err.value)
    assert [r.url.host for r in server.requests] == ["example.com"]
    assert list(tmp_path.iterdir()) == []


def test_a_redirect_to_another_host_is_followed(tmp_path):
    pdf = make_pdf([WORDS])

    def handler(request):
        if request.url.host == "example.com":
            return httpx.Response(301, headers={"location": "https://cdn.example.org/a.pdf"})
        return httpx.Response(200, content=pdf)

    got = fetch_pdf(URL, tmp_path, transport=Server(handler).transport)
    assert got.bytes == len(pdf)


@pytest.mark.parametrize("url", ["https://user:pw@example.com/a.pdf", "https://chatgpt.com/a.pdf"])
def test_a_url_with_credentials_or_an_excluded_host_is_refused_before_any_request(tmp_path, url):
    server = serving(make_pdf([WORDS]))
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(url, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_refused"
    assert server.requests == []


def test_the_file_is_named_by_its_sha256_and_the_same_bytes_are_the_same_file(tmp_path):
    pdf = make_pdf([WORDS])
    first = fetch_pdf(URL, tmp_path, transport=serving(pdf).transport)
    again = fetch_pdf("https://example.org/other.pdf", tmp_path, transport=serving(pdf).transport)
    digest = hashlib.sha256(pdf).hexdigest()
    assert first.sha256 == digest
    assert first.path == tmp_path / f"{digest}.pdf"
    assert first.path.read_bytes() == pdf
    assert again.path == first.path
    assert [p.name for p in tmp_path.iterdir()] == [f"{digest}.pdf"]


def test_the_answer_counts_the_pages_and_the_pages_with_a_text_layer(tmp_path):
    pdf = make_pdf([WORDS, None, "too few words"])
    got = fetch_pdf(URL, tmp_path, transport=serving(pdf).transport)
    assert got == FetchedPdf(path=got.path, sha256=hashlib.sha256(pdf).hexdigest(), bytes=len(pdf),
                             url=URL, pages=3, text_layer_pages=1)


def test_a_page_of_exactly_the_minimum_words_has_a_text_layer(tmp_path):
    text = " ".join(f"w{i}" for i in range(fetch.MIN_WORDS))
    got = fetch_pdf(URL, tmp_path, transport=serving(make_pdf([text])).transport)
    assert got.text_layer_pages == 1
    assert fetch.MIN_WORDS == 20 and fetch.MAX_PDF_BYTES == 60_000_000


def test_offline_never_touches_the_network(tmp_path):
    server = serving(make_pdf([WORDS]))
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, offline=True, transport=server.transport)
    assert err.value.code == "pdf_offline"
    assert server.requests == []


@pytest.mark.parametrize("location", ["http://[bad/x.pdf", "https://xn--.org/x"])
def test_a_malformed_location_is_a_refusal_not_a_crash(tmp_path, location):
    server = Server(lambda request: httpx.Response(302, headers={"location": location}))
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_refused"


def test_a_body_of_exactly_the_cap_is_kept_and_one_byte_more_is_refused(tmp_path, monkeypatch):
    pdf = make_pdf([WORDS])
    monkeypatch.setattr(fetch, "MAX_PDF_BYTES", len(pdf))
    assert fetch_pdf(URL, tmp_path, transport=serving(pdf).transport).bytes == len(pdf)
    monkeypatch.setattr(fetch, "MAX_PDF_BYTES", len(pdf) - 1)
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path / "other", transport=serving(pdf).transport)
    assert err.value.code == "pdf_too_large"


def test_the_download_is_cut_when_it_passes_the_cap_not_read_to_the_end(tmp_path, monkeypatch):
    monkeypatch.setattr(fetch, "MAX_PDF_BYTES", 1000)
    monkeypatch.setattr(fetch, "CHUNK", 100)
    served = []

    class Endless(httpx.SyncByteStream):
        def __iter__(self):
            for i in range(10_000):
                served.append(i)
                yield b"x" * 100

    server = Server(lambda request: httpx.Response(200, stream=Endless()))
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_too_large"
    assert len(served) <= 12


def test_more_than_ten_redirect_hops_are_refused(tmp_path):
    server = Server(lambda request: httpx.Response(302, headers={"location": "/next"}))
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=server.transport)
    assert err.value.code == "pdf_refused"
    assert len(server.requests) == fetch.MAX_HOPS + 1


@pytest.mark.parametrize("status", [404, 503])
def test_any_other_failing_status_is_a_refusal(tmp_path, status):
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=serving(b"no", status).transport)
    assert err.value.code == "pdf_refused"


def test_a_transport_error_is_a_refusal(tmp_path):
    def broken(request):
        raise httpx.ConnectError("boom")

    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=Server(broken).transport)
    assert err.value.code == "pdf_refused"


def test_an_encrypted_pdf_is_refused_as_not_a_pdf(tmp_path):
    from reportlab.lib import pdfencrypt
    from reportlab.pdfgen import canvas

    buf = io.BytesIO()
    pdf = canvas.Canvas(buf, encrypt=pdfencrypt.StandardEncryption("secret", canPrint=0))
    pdf.drawString(72, 700, WORDS)
    pdf.save()
    with pytest.raises(PdfFetchError) as err:
        fetch_pdf(URL, tmp_path, transport=serving(buf.getvalue()).transport)
    assert err.value.code == "pdf_not_a_pdf"
    assert "encrypted" in str(err.value)


def test_a_relative_location_is_resolved_against_the_current_address(tmp_path):
    pdf = make_pdf([WORDS])

    def handler(request):
        if request.url.path == "/report.pdf":
            return httpx.Response(302, headers={"location": "files/real.pdf"})
        return httpx.Response(200, content=pdf)

    server = Server(handler)
    fetch_pdf(URL, tmp_path, transport=server.transport)
    assert [str(r.url) for r in server.requests] == [URL, "https://example.com/files/real.pdf"]
