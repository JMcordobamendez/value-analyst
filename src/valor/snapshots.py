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

import hashlib
import os
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import pymupdf

from valor.documents import DocumentTooLarge, fold_typography, html_to_text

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
    parts = urlsplit(url)
    if parts.scheme not in ("http", "https") or not parts.netloc:
        raise SnapshotError("snapshot_url", f"{url!r} is not an http(s) URL")
    return url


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


def _pdf_text(raw: bytes) -> Extracted:
    try:
        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            if doc.needs_pass:
                raise SnapshotError("snapshot_unreadable", "the PDF is encrypted")
            pages = []
            for page in doc:
                lines = (re.sub(r"[ \t\r\v]+", " ", fold_typography(line)).strip()
                         for line in page.get_text("text").split("\n"))
                pages.append("\n".join(line for line in lines if line))
    except SnapshotError:
        raise
    except Exception as exc:  # pymupdf raises its own family for a broken file
        raise SnapshotError("snapshot_unreadable", f"the PDF cannot be read ({exc})") from exc
    return Extracted("pdf", "\f".join(pages) + "\n", len(pages))


def extract(raw: bytes) -> Extracted:
    """The text of what was fetched, and refuse what has none worth quoting."""
    try:
        found = _pdf_text(raw) if raw.lstrip()[:5] == b"%PDF-" else Extracted("html", html_to_text(raw), None)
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
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    os.replace(tmp, path)


def store(folder: Path, url: str, raw: bytes, found: Extracted, *, tier: str, published: date | None,
          fetched_on: date) -> dict[str, Any]:
    """Write ``<folder>/<id>/raw.<ext>`` and ``text.txt``; the entry to register in the run."""
    ident = snapshot_id(raw)
    where = folder / ident
    _write_bytes(where / f"raw.{'pdf' if found.kind == 'pdf' else 'html'}", raw)
    text = found.text.encode("utf-8")
    _write_bytes(where / "text.txt", text)
    return {"id": ident, "url": url, "tier": tier,
            "published": published.isoformat() if published else None,
            "fetched_on": fetched_on.isoformat(), "kind": found.kind, "pages": found.pages,
            "text_path": str(where / "text.txt"), "text_sha256": hashlib.sha256(text).hexdigest(),
            "text_chars": len(found.text), "stale": is_stale(published, fetched_on)}


def register(run: dict[str, Any], entry: dict[str, Any]) -> dict[str, Any]:
    """The run with ``entry`` in its snapshots: replacing the one with its id, never duplicating."""
    kept = [s for s in run["snapshots"] if s["id"] != entry["id"]]
    return {**run, "snapshots": sorted([*kept, entry], key=lambda s: s["id"])}
