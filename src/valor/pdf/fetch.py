"""The bounded download of a public PDF (Plan 6, Task 1).

``valor.http`` has no size cap and knows nothing of PDFs, so a PDF comes down by this way: the body is
read in chunks and cut at ``MAX_PDF_BYTES`` before anything is written, the web ``User-Agent`` of
``valor snapshot`` is sent (never the SEC contact), a 403 or a 429 is final (no retry, no way round it:
the skill asks Josemi for the file), and at most ``MAX_HOPS`` redirects are followed. Before the request
the address gets the checks of ``valor snapshot`` (``check_url``: http or https with a host, no user name
or password, not an excluded source, a secret query value hidden); each redirect hop is checked against
the excluded sources only (``refuse_excluded``). The body must start with ``%PDF-`` and open as a PDF that
is not encrypted; the pages with a text layer are counted, none is refused for lacking one. The file is
kept as ``<folder>/<sha256>.pdf``: the same bytes are the same file.
"""

from __future__ import annotations

import hashlib
import os
import uuid
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin

import httpx

from valor.snapshots import WEB_USER_AGENT, SnapshotError, check_url, refuse_excluded

MAX_PDF_BYTES = 60_000_000
MIN_WORDS = 20  # a page with fewer words than this has no text layer worth reading
MAX_HOPS = 10
CHUNK = 64 * 1024


class PdfFetchError(Exception):
    """``code`` is one of ``pdf_refused``, ``pdf_too_large``, ``pdf_not_a_pdf``, ``pdf_offline``.
    ``final`` is true only for a 403 or a 429: the site said no, and the skill asks for the file."""

    def __init__(self, code: str, message: str, *, final: bool = False):
        super().__init__(message)
        self.code = code
        self.final = final


@dataclass(frozen=True)
class FetchedPdf:
    path: Path
    sha256: str
    bytes: int
    url: str
    pages: int
    text_layer_pages: int


def _refused(exc: SnapshotError) -> PdfFetchError:
    return PdfFetchError("pdf_refused", f"{exc.code}: {exc}")


def download(url: str, transport: httpx.BaseTransport | None, *, max_bytes: int | None = None,
             what: str = "PDF") -> bytes:
    """The body at ``url``, already checked: cut at ``max_bytes`` (``MAX_PDF_BYTES``), a 403 or 429 final."""
    max_bytes = MAX_PDF_BYTES if max_bytes is None else max_bytes
    headers = {"User-Agent": WEB_USER_AGENT}
    with httpx.Client(transport=transport, timeout=60.0, headers=headers) as client:
        for _ in range(MAX_HOPS + 1):
            with client.stream("GET", url) as response:
                if response.is_redirect and (location := response.headers.get("location")):
                    url = urljoin(url, location)
                    try:
                        refuse_excluded(url)
                    except SnapshotError as exc:
                        raise _refused(exc) from None
                    continue
                if response.status_code in (403, 429):
                    raise PdfFetchError("pdf_refused", f"the server answered {response.status_code}: "
                                                       "ask for the file instead of working round it",
                                        final=True)
                if response.status_code != 200:
                    raise PdfFetchError("pdf_refused", f"the server answered {response.status_code}")
                body = bytearray()
                for chunk in response.iter_bytes(CHUNK):
                    body += chunk
                    if len(body) > max_bytes:
                        raise PdfFetchError("pdf_too_large", f"the {what} is over {max_bytes} bytes")
                return bytes(body)
    raise PdfFetchError("pdf_refused", f"more than {MAX_HOPS} redirects")


def _count_pages(raw: bytes) -> tuple[int, int]:
    import pymupdf  # a second to load: only a PDF needs it

    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise PdfFetchError("pdf_not_a_pdf", "the PDF is encrypted")
            layered = sum(len(page.get_text("words")) >= MIN_WORDS for page in doc)
            return doc.page_count, layered
    except PdfFetchError:
        raise
    except Exception as exc:  # pymupdf raises its own family for a broken file
        raise PdfFetchError("pdf_not_a_pdf", f"the body cannot be read as a PDF ({exc})") from exc


def fetch_pdf(url: str, folder: Path, *, offline: bool = False,
              transport: httpx.BaseTransport | None = None) -> FetchedPdf:
    if offline:
        raise PdfFetchError("pdf_offline", "offline: a PDF is not downloaded")
    try:
        url = check_url(url)
    except SnapshotError as exc:
        raise _refused(exc) from None
    try:
        raw = download(url, transport)
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:  # ValueError: a malformed Location
        raise PdfFetchError("pdf_refused", f"the download failed ({type(exc).__name__})") from None
    if not raw.startswith(b"%PDF-"):
        raise PdfFetchError("pdf_not_a_pdf", "the body does not start with %PDF-")
    pages, layered = _count_pages(raw)
    digest = hashlib.sha256(raw).hexdigest()
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{digest}.pdf"
    temp = folder / f".{digest}.{uuid.uuid4().hex}.part"
    try:
        temp.write_bytes(raw)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return FetchedPdf(path=path, sha256=digest, bytes=len(raw), url=url, pages=pages,
                      text_layer_pages=layered)
