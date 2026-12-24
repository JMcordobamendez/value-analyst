"""Primary documents of filings, stored with a normalised text for later citation checks."""

from __future__ import annotations

import hashlib
import re
import unicodedata
from pathlib import Path

from lxml import etree
from lxml import html as lxml_html

from valor.http import CachedFetcher
from valor.store import Document, Store
from valor.text_encoding import bom_codec

# Memory cost: the parsed tree is roughly 10-15x the document, so the cap can need several GB.
MAX_DOCUMENT_BYTES = 200_000_000
MAX_NAME = 100
_BLOCK = frozenset({
    "p", "div", "br", "hr", "tr", "li", "table", "h1", "h2", "h3", "h4", "h5", "h6", "section",
    "article", "ul", "ol", "dl", "dt", "dd", "caption", "pre", "center", "blockquote", "main",
    "footer", "header", "address", "nav", "aside", "figure", "figcaption", "form", "fieldset",
})
_DROPPED = ("script", "style", "head", "noscript", "title", "ix:header")
# Not representable in the tree (assigning them raises ValueError): form/line separators read as
# a space, the other C0 controls, DEL and the U+FFFE/U+FFFF non-characters are dropped.
_SEPARATORS = re.compile("[\x0b\x0c\x1c-\x1f]")
_CONTROLS = re.compile("[\x00-\x08\x0e-\x1b\x7f\ufffe\uffff]")
_RESERVED = re.compile(r"(con|prn|aux|nul|com[1-9]|lpt[1-9])(\..*)?", re.IGNORECASE)
# an em dash is a break between words, not a hyphen joining them (``non-GAAP`` stays one word)
_FOLD = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'", "\u2032": "'", "\u00b4": "'",
    "\u02bc": "'", "\u2039": "'", "\u203a": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u201f": '"', "\u2033": '"', "\u00ab": '"',
    "\u00bb": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": " - ", "\u2212": "-",
    "\u00a0": " ", "\u2009": " ", "\u202f": " ", "\u200b": "", "\u00ad": "", "\u2026": "...",
})


class DocumentTooLarge(ValueError):
    """The document is over ``MAX_DOCUMENT_BYTES``: failing is better than a truncated text."""


class DocumentTooDeep(DocumentTooLarge):
    """Nested beyond what the parser can follow even with ``huge_tree`` (2048 levels)."""


def fold_typography(text: str) -> str:
    """Curly quotes, dashes, ellipsis and odd spaces to plain ASCII; accents composed (NFC)."""
    return unicodedata.normalize("NFC", text).translate(_FOLD)


def fold_spaces(text: str) -> str:
    """``normalise_for_match`` without the case folding: what a person is shown of the text compared."""
    return re.sub(r"\s+", " ", fold_typography(text)).strip()


def fold_lines(text: str) -> str:
    """``fold_spaces``, character by character, with a line end where a run of blanks has one."""
    return re.sub(r"\s+", lambda m: "\n" if "\n" in m[0] else " ", fold_typography(text)).strip()


def normalise_for_match(text: str) -> str:
    """The one normalisation applied to BOTH a quote and a stored text before comparing."""
    return fold_spaces(text).casefold()


def _clean(text: str | None) -> str | None:
    return None if text is None else _CONTROLS.sub("", _SEPARATORS.sub(" ", text))


def _decode(raw: bytes) -> str:
    codec = bom_codec(raw)
    if codec:
        text = raw.decode(codec, errors="replace")
    else:
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("cp1252", errors="replace")
    text = _clean(text) or ""
    return re.sub(r"^\s*<\?xml[^>]*\?>", "", text)  # lxml refuses str input that declares an encoding


def _hidden(el: etree._Element) -> bool:
    style = re.sub(r"\s+", "", el.get("style") or "").lower()
    return "display:none" in style


def html_to_text(raw: bytes) -> str:
    """Readable text, one block per line, without scripts, styles or inline-XBRL headers."""
    if len(raw) > MAX_DOCUMENT_BYTES:
        raise DocumentTooLarge(f"{len(raw)} bytes")
    text = _decode(raw)
    if not text.strip():
        return ""
    try:
        # huge_tree: otherwise libxml2 silently drops everything after a 10 MB text node or
        # past 256 nested levels, and a genuine quote from that part would look absent. HTML has
        # no entity expansion, so this opens no XXE or entity-bomb vector.
        parser = lxml_html.HTMLParser(huge_tree=True)
        doc = lxml_html.fromstring(text, parser=parser)
    except etree.ParserError:  # comments or a doctype only: no document
        return ""
    for entry in parser.error_log:
        deep = "depth" in entry.message  # whatever the level libxml2 gives it in this version
        if deep or entry.level == etree.ErrorLevels.FATAL:  # the parser stopped: text incomplete
            raise (DocumentTooDeep if deep else DocumentTooLarge)(entry.message)
    for el in doc.iter():  # numeric references (&#12;, &#xFFFE;) only appear after parsing
        el.tail = _clean(el.tail)  # also after a comment or an instruction
        if isinstance(el.tag, str):
            el.text = _clean(el.text)
    for bad in [el for el in doc.iter() if isinstance(el.tag, str)
                and (el.tag.lower() in _DROPPED or _hidden(el))]:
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
        if tag in _BLOCK:  # a break before and after, so nested blocks never glue their text
            el.text = "\n" + (el.text or "")
            el.tail = "\n" + (el.tail or "")
        elif tag in ("td", "th"):
            el.tail = " " + (el.tail or "")
    lines = (re.sub(r"[ \t\r\f\v]+", " ", fold_typography(line)).strip()
             for line in doc.text_content().split("\n"))
    return "\n".join(line for line in lines if line) + "\n"


def _safe_name(text: str, fallback: str) -> str:
    """One path component: no separators, never "." / "..", no Windows device name, bounded."""
    name = re.sub(r"[^A-Za-z0-9._-]+", "_", text).lstrip(".").rstrip(".") or fallback
    if _RESERVED.fullmatch(name):
        name = f"_{name}"
    if len(name) > MAX_NAME:
        name = f"{name[:MAX_NAME - 13]}-{hashlib.sha256(text.encode()).hexdigest()[:12]}"
    return name


def store_document(
    store: Store, fetcher: CachedFetcher, docs_dir: Path, *, company_id: str, kind: str,
    url: str, accession: str | None, filed: str | None, created: list[Path] | None = None,
) -> Document:
    """Fetch (never stale: filings are immutable), keep the raw bytes and the normalised text.

    ``created`` collects every folder and file this call newly made (not the ones it found), so a
    caller that has to undo its run removes exactly those and never what someone else wrote."""
    got = fetcher.get(url, max_age_days=None)
    text = html_to_text(got.body)  # may raise before anything is written
    # Without an accession the URL names the folder, so two documents never share (and overwrite) it.
    bucket = accession if accession else f"doc-{hashlib.sha256(url.encode()).hexdigest()[:12]}"
    folder = docs_dir / _safe_name(company_id, "company") / _safe_name(bucket, "doc")
    if created is not None:
        missing = [d for d in (folder, *folder.parents) if not d.exists()][::-1]  # outermost first
        created.extend(d for d in missing if d == docs_dir or docs_dir in d.parents)
    folder.mkdir(parents=True, exist_ok=True)
    stem = _safe_name(url.rsplit("/", 1)[-1], "document")
    raw_path, text_path = folder / stem, folder / f"{stem}.txt"
    if created is not None:
        created.extend(f for f in (raw_path, text_path) if not f.exists())
    raw_path.write_bytes(got.body)
    text_path.write_text(text, encoding="utf-8")
    doc = Document(
        url=url, company_id=company_id, kind=kind, raw_path=str(raw_path),
        text_path=str(text_path), sha256=hashlib.sha256(got.body).hexdigest(),
        fetched_on=got.fetched_on.isoformat(), accession=accession, filed=filed,
    )
    store.upsert_document(doc)
    return doc
