"""The bounded download of a public PDF (Plan 6, Task 1).

``valor.http`` has no size cap and knows nothing of PDFs, so a PDF comes down by this way: the body is
read in chunks and cut at ``MAX_PDF_BYTES`` before anything is written, the web ``User-Agent`` of
``valor snapshot`` is sent (never the SEC contact), a 403 or a 429 is final (no retry, no way round it:
the skill asks Josemi for the file), and at most ``MAX_HOPS`` redirects are followed. Before the request
the address gets the checks of ``valor snapshot`` (``check_url``: http or https with a host, no user name
or password, not an excluded source, a secret query value hidden). A redirect goes over https, to the same
host (with or without «www.») unless the caller asks for others, never with a user name or password, and no
request goes to an address that is not public. The whole download has ``MAX_SECONDS``. The address kept is the
one that served the body. The body must start with ``%PDF-`` and open as a PDF that
is not encrypted; the pages with a text layer are counted, none is refused for lacking one. The file is
kept as ``<folder>/<sha256>.pdf``: the same bytes are the same file.
"""

from __future__ import annotations

import hashlib
import ipaddress
import os
import socket
import time
import uuid
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx

from valor.http import redact_url_secrets
from valor.snapshots import BENIGN_PARAMETERS, WEB_USER_AGENT, SnapshotError, check_url, refuse_excluded

MAX_PDF_BYTES = 60_000_000
MIN_WORDS = 20  # a page with fewer words than this has no text layer worth reading
MAX_HOPS = 10
MAX_SECONDS = 900  # for the whole download: each read has its own limit, a server that trickles has none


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


def _resolve(host: str) -> list[str]:
    try:
        return [found[4][0] for found in socket.getaddrinfo(host, None, type=socket.SOCK_STREAM)]
    except (OSError, UnicodeError):  # a name this machine cannot resolve: a proxy may, or nothing will
        return []


def _number(host: str) -> str:
    """An address written in one of the short forms («127.1», «2130706433») in its usual one."""
    try:
        return socket.inet_ntoa(socket.inet_aton(host))
    except (OSError, UnicodeError):
        return host


# an IPv4 address inside an IPv6 one, for a translator to take it out (RFC 6052): the last 32 bits
NAT64 = ipaddress.ip_network("64:ff9b::/96")
NAT64_LOCAL = ipaddress.ip_network("64:ff9b:1::/48")  # a site's own translator: never public


def _public(address: str) -> bool:
    try:
        ip = ipaddress.ip_address(address.split("%")[0])
    except ValueError:
        return True  # not an address: a name
    if isinstance(ip, ipaddress.IPv6Address):
        if ip.is_site_local or ip in NAT64_LOCAL:
            return False
        if ip in NAT64:
            ip = ipaddress.IPv4Address(int(ip) & 0xFFFFFFFF)
        else:
            ip = ip.ipv4_mapped or ip.sixtofour or ip
    return ip.is_global and not ip.is_multicast


def _check_public(url: str, resolve: Callable[[str], Sequence[str]]) -> str:
    """The host of ``url``, refused unless it and every address it resolves to are public."""
    host = (urlsplit(url).hostname or "").rstrip(".")
    if (host == "localhost" or host.endswith(".localhost") or not _public(_number(host))
            or not all(map(_public, resolve(host)))):
        raise PdfFetchError("pdf_refused", f"{host} is not a public address")
    return host


def _redirected(url: str, location: str, host: str, cross_host: bool) -> str:
    """The address a redirect of ``url`` (on ``host``) leads to, if it may be followed."""
    url = urljoin(url, location)
    parts = urlsplit(url)
    if parts.scheme != "https":
        raise PdfFetchError("pdf_refused", "a redirect that is not over https is not followed")
    if parts.username is not None or parts.password is not None:
        raise PdfFetchError("pdf_refused", "a redirect with a user name or password in it is not followed")
    to = (parts.hostname or "").rstrip(".")
    if not cross_host and to.removeprefix("www.") != host.removeprefix("www."):
        raise PdfFetchError("pdf_refused", f"a redirect to another host ({to}) is not followed")
    try:
        refuse_excluded(url)
    except SnapshotError as exc:
        raise _refused(exc) from None
    return url


def download(url: str, transport: httpx.BaseTransport | None, *, max_bytes: int | None = None,
             what: str = "PDF", cross_host: bool = False,
             resolve: Callable[[str], Sequence[str]] | None = None) -> tuple[bytes, str]:
    """The body at ``url``, already checked, and the address that served it (its secrets hidden): cut at
    ``max_bytes`` (``MAX_PDF_BYTES``) and at ``MAX_SECONDS``, a 403 or 429 final. ``resolve`` gives the
    addresses of a name; with a fake ``transport`` nothing is connected, so nothing is resolved."""
    max_bytes = MAX_PDF_BYTES if max_bytes is None else max_bytes
    resolve = resolve or (_resolve if transport is None else lambda host: [])
    deadline = time.monotonic() + MAX_SECONDS

    def check_time() -> None:
        if time.monotonic() > deadline:
            raise PdfFetchError("pdf_refused", f"the download took more than {MAX_SECONDS} seconds")

    headers = {"User-Agent": WEB_USER_AGENT}
    with httpx.Client(transport=transport, timeout=60.0, headers=headers) as client:
        host = _check_public(url, resolve)
        for _ in range(MAX_HOPS + 1):
            check_time()
            with client.stream("GET", url) as response:
                if response.is_redirect and (location := response.headers.get("location")):
                    url = _redirected(url, location, host, cross_host)
                    host = _check_public(url, resolve)
                    continue
                if response.status_code in (403, 429):
                    raise PdfFetchError("pdf_refused", f"the server answered {response.status_code}: "
                                                       "ask for the file instead of working round it",
                                        final=True)
                if response.status_code != 200:
                    raise PdfFetchError("pdf_refused", f"the server answered {response.status_code}")
                body = bytearray()
                for piece in response.iter_bytes():  # as they come: a trickle is timed too
                    check_time()
                    body += piece
                    if len(body) > max_bytes:
                        raise PdfFetchError("pdf_too_large", f"the {what} is over {max_bytes} bytes")
                return bytes(body), redact_url_secrets(url, allow=BENIGN_PARAMETERS)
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
        raw, url = download(url, transport, cross_host=True)  # a CDN is another host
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
