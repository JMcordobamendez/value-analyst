"""Primary documents of filings, stored with a normalised text for later citation checks."""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

from lxml import html as lxml_html

from valor.http import CachedFetcher
from valor.store import Document, Store

_BLOCK = {"p", "div", "br", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6", "section",
          "article", "ul", "ol", "dt", "dd", "caption", "pre"}
_FOLD = str.maketrans({
    "‘": "'", "’": "'", "‚": "'", "‛": "'", "′": "'",
    "“": '"', "”": '"', "„": '"', "″": '"',
    "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
    " ": " ", " ": " ", " ": " ", "​": "",
})


def fold_typography(text: str) -> str:
    """Curly quotes, dashes and non-breaking spaces to plain ASCII equivalents."""
    return text.translate(_FOLD)


def normalise_for_match(text: str) -> str:
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip().casefold()


def _decode(raw: bytes) -> str:
    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError:
        text = raw.decode("cp1252", errors="replace")
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text)  # lxml refuses str input that declares an encoding


def html_to_text(raw: bytes) -> str:
    """Readable text, one block per line, without scripts, styles or inline-XBRL headers."""
    text = _decode(raw)
    if not text.strip():
        return ""
    doc = lxml_html.fromstring(text)
    for bad in doc.xpath("//script|//style|//head|//*[name()='ix:header']"):
        parent = bad.getparent()
        if parent is None:
            continue
        if bad.tail:  # keep the text that follows the removed element
            prev = bad.getprevious()
            if prev is not None:
                prev.tail = (prev.tail or "") + bad.tail
            else:
                parent.text = (parent.text or "") + bad.tail
        parent.remove(bad)
    for el in doc.iter():
        if not isinstance(el.tag, str):
            continue
        tag = el.tag.lower()
        if tag in _BLOCK:
            el.tail = "\n" + (el.tail or "")
        elif tag in ("td", "th"):
            el.tail = " " + (el.tail or "")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", fold_typography(line)).strip()
             for line in doc.text_content().split("\n"))
    return "\n".join(line for line in lines if line) + "\n"


def _safe_name(text: str, fallback: str) -> str:
    """One path component: no separators and never "." / ".." (it cannot leave the folder)."""
    return re.sub(r"[^A-Za-z0-9._-]+", "_", text).lstrip(".") or fallback


def store_document(
    store: Store, fetcher: CachedFetcher, docs_dir: Path, *, company_id: str, kind: str,
    url: str, accession: str | None, filed: str | None,
) -> Document:
    """Fetch (never stale: filings are immutable), keep the raw bytes and the normalised text."""
    got = fetcher.get(url, max_age_days=None)
    folder = docs_dir / _safe_name(company_id, "company") / _safe_name(accession or "", "doc")
    folder.mkdir(parents=True, exist_ok=True)
    stem = _safe_name(url.rsplit("/", 1)[-1], "document")
    raw_path, text_path = folder / stem, folder / f"{stem}.txt"
    raw_path.write_bytes(got.body)
    text_path.write_text(html_to_text(got.body), encoding="utf-8")
    doc = Document(
        url=url, company_id=company_id, kind=kind, raw_path=str(raw_path),
        text_path=str(text_path), sha256=hashlib.sha256(got.body).hexdigest(),
        fetched_on=got.fetched_on.isoformat(), accession=accession, filed=filed,
    )
    store.upsert_document(doc)
    return doc
