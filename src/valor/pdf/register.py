"""A report that a register publishes as one tagged web page (the CNMV's), printed to a PDF so that it can be
read and cited by page: one PDF page for each page block of the web page, at the size of the block.

Some groups publish their audited accounts on sites that refuse us, and the register gives the same accounts
as one XHTML file. Its pages are ``div.pageView`` blocks with their own size in points. A page is taken
only if it is of the company asked and holds the close of the fiscal year asked; that is read before anything
is printed. Nothing is fetched while printing: the page's pictures and fonts are ``data:`` addresses, and any
other address is refused."""

from __future__ import annotations

import hashlib
import os
import re
import unicodedata
import uuid
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from pathlib import Path

import httpx
from lxml import etree

from valor.pdf import fetch
from valor.snapshots import SnapshotError, check_url

XHTML = "{http://www.w3.org/1999/xhtml}"
XBRLI = "{http://www.xbrl.org/2003/instance}"
LEI_SCHEME = "17442"  # the ISO standard of the LEI, as the scheme of an entity identifier names it
BLOCK_CLASS = "pageView"
SIDES = tuple(re.compile(rf"(?<![-\w]){side}:\s*(\d+(?:\.\d+)?)pt") for side in ("width", "height"))
CHUNK = 20  # blocks laid out at a time: a whole report at once does not fit in memory
MAX_PAGE_BYTES = 150_000_000  # a tagged annual report carries its fonts and pictures: Unicaja's is 81 MB
MARK = "valor:printed-from-tagged-page"  # in the PDF's keywords: we printed it, the company did not
OVERRIDE = ("html,body{margin:0;padding:0;background:none !important}"
            ".valor-sheet{break-before:page}"
            ".valor-sheet > div.pageView{margin:0 !important;border:0 !important;"
            "content-visibility:visible !important}")
# The elements that end a run of text: inside any other (a ``span``), the letters of a word stay joined.
BREAKS = frozenset("""address article br caption dd div dl dt figure footer h1 h2 h3 h4 h5 h6 header hr li ol
    p pre section table tbody td tfoot th thead tr ul""".split())
MONTHS = {name: number for names in (
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre",
    "january february march april may june july august september october november december")
    for number, name in enumerate(names.split(), start=1)} | {"setiembre": 9}
_MONTH = "|".join(MONTHS)
# A date as a page may print it: day, month and year in the order of ``_ORDER``.
DATE_FORMS = tuple(re.compile(pattern, re.I) for pattern in (
    rf"(?<!\d)(?P<d>\d{{1,2}})\s*de\s*(?P<month>{_MONTH})\s*del?\s*(?P<y>2\.?\d{{3}})(?!\d)",
    rf"(?<!\d)(?P<d>\d{{1,2}})\s*(?P<month>{_MONTH}),?\s*(?P<y>20\d\d)(?!\d)",
    rf"(?P<month>{_MONTH})\s*(?P<d>\d{{1,2}}),\s*(?P<y>20\d\d)(?!\d)",
    r"(?<![\d.,])(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>20\d\d)(?!\d)",
    r"(?<![\d.,])(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d)(?!\d)"))
TAX_NUMBER = re.compile(r"(?<![^\W_])[A-HJNP-SUVW][-\s]?\d{8}(?![^\W_])")  # a Spanish company's NIF
SHOWN = 4  # how many of the things found a refusal names


class RegisterError(Exception):
    """``code`` is ``register_address``, ``register_not_a_page``, ``register_no_blocks``,
    ``register_text_outside_blocks``, ``register_page_count``, ``register_offline``, ``register_unreadable``,
    ``register_wrong_company`` or ``register_wrong_close``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Block:
    html: str
    width: str
    height: str
    text: str  # what the block prints, one run of text on each line


@dataclass(frozen=True)
class Printed:
    pdf: bytes
    pages: int
    url: str  # the address of the page, as it is to be recorded with its figures


def read_page(address: str, file: str | None, *, offline: bool = False,
              transport: httpx.BaseTransport | None = None) -> bytes:
    """The bytes of the page: of ``file``, or downloaded from ``address`` as a PDF is (``pdf.fetch``). A 403
    or a 429 raises ``fetch.PdfFetchError`` with ``final`` true: it is not asked again nor got another way."""
    if file is not None:
        try:
            path = Path(file)
            if path.stat().st_size > MAX_PAGE_BYTES:
                raise RegisterError("register_unreadable", f"the page is over {MAX_PAGE_BYTES} bytes")
            return path.read_bytes()
        except OSError as exc:
            raise RegisterError("register_unreadable", f"the file cannot be read ({exc.strerror})") from None
    if offline:
        raise RegisterError("register_offline", "offline: a page is not downloaded")
    try:
        return fetch.download(check_url(address), transport, max_bytes=MAX_PAGE_BYTES, what="page")
    except SnapshotError as exc:
        raise RegisterError("register_unreadable", f"{exc.code}: {exc}") from None
    except (httpx.HTTPError, httpx.InvalidURL, ValueError) as exc:
        raise RegisterError("register_unreadable", f"the download failed ({type(exc).__name__})") from None


def store_pdf(raw: bytes, folder: Path) -> Path:
    """``<folder>/<sha256>.pdf``, written whole or not at all."""
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{hashlib.sha256(raw).hexdigest()}.pdf"
    temp = folder / f".{path.stem}.{uuid.uuid4().hex}.part"
    try:
        temp.write_bytes(raw)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)
    return path


def _printed_text(element: etree._Element) -> Iterator[str]:
    """The text of ``element`` in order, what an inline style hides left out."""
    if not isinstance(element.tag, str) or "display:none" in (element.get("style") or "").replace(" ", ""):
        return
    breaks = etree.QName(element).localname in BREAKS
    if breaks:
        yield "\n"
    yield element.text or ""
    for child in element:
        yield from _printed_text(child)
        yield child.tail or ""
    if breaks:
        yield "\n"


def _read(raw: bytes) -> tuple[etree._Element, str, list[Block]]:
    parser = etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
    try:
        root = etree.fromstring(raw, parser)
    except etree.XMLSyntaxError as exc:
        raise RegisterError("register_not_a_page", f"the file is not an XHTML page ({exc.msg})") from None
    body = root.find(XHTML + "body")
    if body is None:
        raise RegisterError("register_not_a_page", "the file has no XHTML body")
    blocks: list[Block] = []
    for child in body:
        style = (child.get("style") or "") if isinstance(child.tag, str) else ""
        if not isinstance(child.tag, str) or "display:none" in style.replace(" ", ""):
            continue  # a comment, or the hidden header of the inline XBRL
        if BLOCK_CLASS not in (child.get("class") or "").split():
            if "".join(child.itertext()).strip():
                raise RegisterError("register_text_outside_blocks",
                                    "the page has text outside its page blocks: it is not printed by halves")
            continue
        sides = [side.search(style) for side in SIDES]
        if not all(sides):
            raise RegisterError("register_no_blocks", "a page block does not say its size in points")
        html = etree.tostring(child, encoding="unicode", method="html", with_tail=False)
        blocks.append(Block(html, sides[0][1], sides[1][1], "".join(_printed_text(child))))
    if not blocks:
        raise RegisterError("register_no_blocks",
                            "the page has no page blocks (div.pageView): this helper does not print it")
    return root, "".join(s.text or "" for s in root.iter(XHTML + "style")), blocks


def page_blocks(raw: bytes) -> tuple[str, list[Block]]:
    """The stylesheet of the page and its page blocks, in order."""
    _, style, blocks = _read(raw)
    return style, blocks


def _key(text: str) -> str:
    """The letters and digits of ``text``, without case, accents, blanks or punctuation: «S.A.» is «SA»."""
    return "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if c.isalnum())


def _day(year: str, month: int, day: str) -> date | None:
    try:
        return date(int(year.replace(".", "")), month, int(day))
    except ValueError:
        return None


def _dates(text: str) -> set[date]:
    found = set()
    for pattern in DATE_FORMS:
        for m in pattern.finditer(text):
            parts = m.groupdict()
            month = MONTHS[parts["month"].casefold()] if parts.get("month") else int(parts["m"])
            found.add(_day(parts["y"], month, parts["d"]))
    return found - {None}


def _listed(found: list[str]) -> str:
    return ", ".join(found[:SHOWN]) or "none"


def _check_company(root: etree._Element, text: str, lei: str | None, name: str | None,
                   tax_id: str | None) -> None:
    """The company asked: its LEI, tagged or printed, or its registered name and its tax number as printed.
    A page whose tagged figures are of another LEI is of another company, whatever it prints."""
    tagged = sorted({(e.text or "").strip() for e in root.iter(XBRLI + "identifier")
                     if LEI_SCHEME in (e.get("scheme") or "")} - {""})
    wanted = _key(lei or "")
    key = _key(text)
    named, numbered = _key(name or ""), _key(tax_id or "")
    by_name = bool(named and numbered) and named in key and numbered in key
    if tagged:
        ours = wanted in map(_key, tagged) if wanted else by_name
    else:
        ours = bool(wanted) and wanted in key or by_name
    if ours:
        return
    title = " ".join((root.findtext(f"{XHTML}head/{XHTML}title") or "").split())
    numbers = list(dict.fromkeys(TAX_NUMBER.findall(text)))
    says = [f"the title «{title[:120]}»" if title else "no title",
            f"tagged figures of the LEI {_listed(tagged)}",
            f"the name asked {'printed' if named and named in key else 'not printed'}",
            f"tax numbers printed: {_listed(numbers)}"]
    raise RegisterError("register_wrong_company",
                        f"the page is not shown to be of the company asked (LEI {lei or 'not given'}; "
                        f"name {name or 'not given'}; tax number {tax_id or 'not given'}). It has "
                        f"{'; '.join(says)}")


def _check_close(root: etree._Element, text: str, close: date) -> None:
    """The close asked, printed in a page block or tagged as the date of a figure."""
    found = _dates(text)
    for tag in ("instant", "endDate"):
        for element in root.iter(XBRLI + tag):
            found |= _dates((element.text or "").strip())
    if close not in found:
        latest = [day.isoformat() for day in sorted(found, reverse=True)]
        raise RegisterError("register_wrong_close",
                            f"the page does not hold the close asked, {close.isoformat()}. The latest dates "
                            f"in it: {_listed(latest)}")


def _sheets(blocks: list[Block]) -> tuple[str, list[str]]:
    """The ``@page`` rules of the sizes of ``blocks`` and each block wrapped in a sheet of its size."""
    names: dict[tuple[str, str], str] = {}
    sheets = []
    for block in blocks:
        name = names.setdefault((block.width, block.height), f"valor-p{len(names)}")
        sheets.append(f'<div class="valor-sheet" style="page:{name}">{block.html}</div>')
    rules = "".join(f"@page {name} {{ size: {w}pt {h}pt; margin: 0 }}" for (w, h), name in names.items())
    return rules, sheets


def print_blocks(style: str, blocks: list[Block], *, chunk: int = CHUNK) -> bytes:
    """One PDF page per block, in order. Laid out ``chunk`` blocks at a time and joined."""
    import pymupdf  # a second or two to load each: only this helper needs them
    from weasyprint import CSS, HTML
    from weasyprint.text.fonts import FontConfiguration
    from weasyprint.urls import URLFetcher

    class DataOnly(URLFetcher):
        def fetch(self, url, headers=None):
            if not url.startswith("data:"):
                raise ValueError(f"printing a page fetches nothing: {url[:80]}")
            return super().fetch(url, headers)

    fetcher = DataOnly(allowed_protocols=("data",))
    fonts = FontConfiguration()
    rules, sheets = _sheets(blocks)
    css = CSS(string=style + OVERRIDE + rules, font_config=fonts, url_fetcher=fetcher)
    out = pymupdf.open()
    for start in range(0, len(sheets), chunk):
        piece = sheets[start:start + chunk]
        html = ("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"
                + "".join(piece) + "</body></html>")
        part = HTML(string=html, url_fetcher=fetcher).write_pdf(stylesheets=[css], font_config=fonts)
        with pymupdf.open(stream=part, filetype="pdf") as pages:
            if pages.page_count != len(piece):
                raise RegisterError("register_page_count",
                                    f"blocks {start + 1}-{start + len(piece)} printed as {pages.page_count} "
                                    "pages: a page would no longer be a block")
            out.insert_pdf(pages)
    out.set_metadata({"keywords": MARK})
    return out.tobytes(garbage=4, deflate=True)


def print_page(address: str, file: str | None, *, close: date, lei: str | None = None,
               name: str | None = None, tax_id: str | None = None, offline: bool = False,
               transport: httpx.BaseTransport | None = None) -> Printed:
    """The page at ``address`` (or saved in ``file``) printed to a PDF, if it is of the company with ``lei``
    (bare), or with ``name`` and ``tax_id``, and holds ``close``. Nothing is written to disk."""
    try:
        url = check_url(address)
    except SnapshotError as exc:
        raise RegisterError("register_address", f"{exc.code}: {exc}") from None
    root, style, blocks = _read(read_page(address, file, offline=offline, transport=transport))
    text = "\n".join(block.text for block in blocks)
    _check_company(root, text, lei, name, tax_id)
    _check_close(root, text, close)
    return Printed(print_blocks(style, blocks), len(blocks), url)
