"""Web snapshots: a page or document that a note quotes, stored so the quote can be checked.

``valor snapshot <url> --run RUN --tier A|B|C|D`` fetches the URL, keeps the bytes and a normalised
text beside the data folder (``snapshots/<id>/``) and registers the snapshot in the run file, which
is where ``check-note`` finds it (spec, "Snapshots"). The id is ``web-`` and twelve hex digits of the
SHA-256 of the bytes: the same page gives the same id, a page that changed gives a new one, and a
note cites ``[cita: web-1a2b3c4d5e6f, ...]``. A PDF is read page by page, with a form feed
(``\\f``) between pages, so a locator ``p. N`` can be checked against page N. A source that gives no
text (a paywall, a page built by scripts, a scan) is refused: it can be linked, never quoted.
"""

from __future__ import annotations

import functools
import hashlib
import os
import re
import tomllib
import unicodedata
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import date
from importlib import resources
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from valor.documents import DocumentTooLarge, fold_typography, html_to_text
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.runfile import RunFileError
from valor.text_encoding import bom_codec

TIERS = ("A", "B", "C", "D")
MIN_TEXT = 200  # characters: under this there is nothing worth quoting
STALE_YEARS = 3  # spec, "Recency": older than this supporting a current claim is flagged
WEB_USER_AGENT = "Mozilla/5.0 (compatible; valor-snapshot/0.1; personal research)"
ID_PREFIX = "web-"
ID_PATTERN = re.compile(r"web-[0-9a-f]{12}")


class SnapshotError(Exception):
    """A source that cannot be stored; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Extracted:
    kind: str  # "html" | "pdf"
    text: str
    pages: int | None


def snapshot_id(raw: bytes) -> str:
    return ID_PREFIX + hashlib.sha256(raw).hexdigest()[:12]


def check_url(url: str) -> str:
    """The URL to fetch and to keep: http(s) with a host, no credentials in it, and the value of a
    query parameter named like a key or a token hidden (the repo's one rule for such a secret: any name
    that ends in ``key`` or ``token``, except the few benign ones of ``BENIGN_PARAMETERS``). A page
    that needs a key in its address cannot be snapshotted: the key would be stored with it. No error
    repeats the URL: what a person mistyped may well be the secret."""
    if any(c.isspace() or ord(c) < 32 or ord(c) == 127 for c in url):
        raise SnapshotError("usage", "the URL has a space or a control character in it (a line break from "
                                     "an e-mail?)")
    try:
        url.encode("utf-8")  # a lone surrogate (bytes that are not UTF-8 on the command line) cannot
    except UnicodeEncodeError:
        raise SnapshotError("usage", "the URL has characters that are not valid text (bytes that are "
                                     "not UTF-8?)") from None
    try:
        parts = urlsplit(url)
        parts.port  # noqa: B018  (raises ValueError for 'e.com:abc' and for a port over 65535)
    except ValueError:  # its message repeats what was typed: a password missing its '@host' is a "port"
        raise SnapshotError("usage", "the URL is not well formed (a port that is not a number, an "
                                     "unclosed '[', ...)") from None
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise SnapshotError("snapshot_url", "the URL is not an http(s) URL with a host")
    if parts.username is not None or parts.password is not None:
        raise SnapshotError("snapshot_url", "the URL carries a user name or password: leave them out")
    refuse_excluded(url)
    return redact_url_secrets(url, allow=BENIGN_PARAMETERS)


@functools.cache
def _excluded_data() -> dict[str, Any]:
    text = resources.files("valor.data").joinpath("excluded_sources.toml").read_text(encoding="utf-8")
    return tomllib.loads(text)


def excluded_hosts() -> dict[str, str]:
    """``host -> reason`` of ``data/excluded_sources.toml``."""
    return dict(_excluded_data()["hosts"])


def normal_host(host: str) -> str:
    """The host as the client will resolve it: percent-decoded, NFKC (full-width letters), the dots of
    other scripts as dots, lower case, no trailing dot, and in IDNA form when it is not ASCII."""
    host = unicodedata.normalize("NFKC", unquote(host)).replace("。", ".").replace("｡", ".").lower()
    host = host.rstrip(".")
    try:
        return host.encode("idna").decode("ascii")
    except UnicodeError:
        return host


def excluded(host: str) -> str | None:
    """Why a host is never a source (it, or a domain it belongs to, is listed), or ``None``."""
    labels = normal_host(host).split(".")
    for i in range(len(labels) - 1):
        if (why := excluded_hosts().get(".".join(labels[i:]))) is not None:
            return why
    return None


def _under(path: str, prefix: str) -> bool:
    return path == prefix or path.startswith(prefix + "/")


def excluded_url(url: str) -> str | None:
    """Why a URL is never a source: its host is an assistant's, or it is under the assistant path of a
    mixed host, or under a path every assistant uses."""
    try:
        parts = urlsplit(url)
        host = parts.hostname or ""
    except ValueError:
        return None
    if why := excluded(host):
        return why
    path = unquote(parts.path).lower()
    labels = normal_host(host).split(".")
    for i in range(len(labels) - 1):
        for prefix in _excluded_data().get("paths", {}).get(".".join(labels[i:]), ()):
            if _under(path, prefix):
                return "ai_assistant_page"
    if any(_under(path, prefix) for prefix in _excluded_data()["anywhere"]["paths"]):
        return "ai_assistant_page"
    return None


def refuse_excluded(url: str) -> None:
    """Raise ``snapshot_excluded`` for an excluded URL (also used on the address a redirect ended in)."""
    if why := excluded_url(url):
        raise SnapshotError("snapshot_excluded", f"{urlsplit(url).hostname} is an excluded source ({why}): "
                            "an AI-generated summary is never a source; find the page it summarises")


def parse_published(text: str | None) -> date | None:
    if text is None:
        return None
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise SnapshotError("usage", f"--published must be YYYY-MM-DD, not {text!r}") from None


def is_stale(published: date | None, fetched_on: date) -> bool | None:
    """``None`` when the page states no date: the note must say so, not guess."""
    if published is None:
        return None
    try:
        limit = published.replace(year=published.year + STALE_YEARS)
    except ValueError:  # 29 February
        limit = published.replace(year=published.year + STALE_YEARS, day=28)
    return fetched_on > limit


def pdf_page_text(page) -> str:
    """The text of one page of an open PDF as it is stored: in the order of the document, so that the
    columns of a page stay apart. What a quotation of the page is compared with, here and in every check."""
    lines = (re.sub(r"[ \t\r\v]+", " ", fold_typography(line)).strip()
             for line in page.get_text("text").split("\n"))
    return "\n".join(line for line in lines if line)


def _pdf_text(raw: bytes) -> Extracted:
    import pymupdf  # a second to load: only a PDF needs it, not every command

    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise SnapshotError("snapshot_unreadable", "the PDF is encrypted")
            pages = [pdf_page_text(page) for page in doc]
    except SnapshotError:
        raise
    except Exception as exc:  # pymupdf raises its own family for a broken file
        raise SnapshotError("snapshot_unreadable", f"the PDF cannot be read ({exc})") from exc
    return Extracted("pdf", "\f".join(pages) + "\n", len(pages))


def extract(raw: bytes) -> Extracted:
    """The text of what was fetched, and refuse what has none worth quoting."""
    is_pdf = raw.lstrip()[:5] == b"%PDF-"
    if not is_pdf and not bom_codec(raw) and b"\x00" in raw[:8192]:
        raise SnapshotError("snapshot_unreadable", "binary content (not text or PDF)")
    try:
        found = _pdf_text(raw) if is_pdf else Extracted("html", html_to_text(raw), None)
    except DocumentTooLarge as exc:
        raise SnapshotError("snapshot_not_storable", f"the document is too large to store ({exc})") from exc
    if len(found.text.replace("\f", "").strip()) < MIN_TEXT:
        raise SnapshotError(
            "snapshot_not_storable",
            f"only {len(found.text.strip())} characters of text: a paywall, a page built by scripts or "
            "a scan. It cannot be quoted; link it as context instead")
    return found


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    # two writers (two processes on the same page) never share a temporary file
    tmp = path.with_name(f"{path.name}.{os.getpid()}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        tmp.write_bytes(data)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def store(folder: Path, url: str, raw: bytes, found: Extracted, *, tier: str, published: date | None,
          fetched_on: date) -> dict[str, Any]:
    """Write ``<folder>/<id>/raw.<ext>`` and ``text.txt``; the entry to register in the run."""
    if published is not None and published > fetched_on:
        raise SnapshotError("usage", f"--published {published.isoformat()} is after the day of the fetch "
                                     f"({fetched_on.isoformat()})")
    ident = snapshot_id(raw)
    where = (folder / ident).resolve()
    _write_bytes(where / f"raw.{'pdf' if found.kind == 'pdf' else 'html'}", raw)
    text = found.text.encode("utf-8")
    _write_bytes(where / "text.txt", text)
    return {"id": ident, "url": url, "urls": [url], "tier": tier,
            "published": published.isoformat() if published else None,
            "fetched_on": fetched_on.isoformat(), "kind": found.kind, "pages": found.pages,
            "text_path": str(where / "text.txt"), "text_sha256": hashlib.sha256(text).hexdigest(),
            "text_chars": len(found.text), "stale": is_stale(published, fetched_on)}


def entries_of(run: dict[str, Any]) -> list[dict[str, Any]]:
    """The snapshots of a run file, which must be a list of entries that each have an id."""
    entries = run.get("snapshots")
    if not isinstance(entries, list) or not all(isinstance(e, dict) and isinstance(e.get("id"), str)
                                                for e in entries):
        raise RunFileError("the run file has no 'snapshots' list of entries with an id: run "
                           "`valor report-tables ... --run` again, or fix it by hand")
    return entries


def _merged(old: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    """The entry for a page registered before: what is new wins, but not what the new command did not
    say (the publication date) and every address that gave these bytes is kept."""
    before = old.get("urls") or [old.get("url")]
    now = entry.get("urls") or [entry.get("url")]
    merged = {**entry, "url": old.get("url"), "urls": [*before, *(u for u in now if u not in before)]}
    if entry.get("published") is None and old.get("published"):
        merged["published"] = old["published"]
        merged["stale"] = is_stale(date.fromisoformat(old["published"]),
                                   date.fromisoformat(entry["fetched_on"]))
    return merged


def register(run: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    """The run with ``entry`` in its snapshots: replacing the one with its id, never duplicating."""
    entries = entries_of(run)
    old = next((s for s in entries if s["id"] == entry["id"]), None)
    kept = [s for s in entries if s["id"] != entry["id"]]
    return {**run, "snapshots": sorted([*kept, _merged(old, entry) if old else entry], key=lambda s: s["id"])}


def lock_path(run_path: Path) -> Path:
    """The lock file of a run: beside the file the run path leads to (a symbolic link is followed, so
    two paths to the same run share one lock). ``<run>.lock`` stays there after use: it is empty and
    harmless, and removing it while somebody waits on it would split the lock in two."""
    return run_path.resolve().with_suffix(".lock")


@contextmanager
def locked(run_path: Path) -> Iterator[None]:
    """Hold the lock of a run file (``lock_path``) while its snapshots are read, changed and written
    back, so that several ``valor snapshot`` at once cannot overwrite one another's entry."""
    import fcntl  # POSIX only: imported here so that the rest of valor still imports elsewhere

    with open(lock_path(run_path), "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(handle, fcntl.LOCK_UN)
