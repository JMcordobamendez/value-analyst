"""A report that a register publishes as one tagged web page (the CNMV's), printed to a PDF so that it can be
read and cited by page: one PDF page for each page block of the web page, at the size of the block.

Some groups publish their audited accounts on sites that refuse us, and the register gives the same accounts
as one XHTML file. Its pages are ``div.pageView`` blocks with their own size in points. A page is taken
only if the company asked is the one that files it and the close asked is that of its own period, not of a
comparative; both are read before anything is printed. Nothing is fetched while printing: the page's pictures
and fonts are ``data:`` addresses, and any other address is refused."""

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
    rf"(?P<d>\d{{1,2}})\s*de\s*(?P<month>{_MONTH})\s*del?\s*(?P<y>2\.?\d{{3}})(?!\d)",
    rf"(?P<d>\d{{1,2}})\s*(?P<month>{_MONTH}),?\s*(?P<y>20\d\d)(?!\d)",
    rf"(?P<month>{_MONTH})\s*(?P<d>\d{{1,2}}),\s*(?P<y>20\d\d)(?!\d)",
    r"(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>20\d\d)(?!\d)",
    r"(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d)(?!\d)"))
# A statement's heading: the line that names one, short, with the date on it or on one of the two lines below,
# after the words that introduce a closing date. A signing date or a balance carried forward is not one.
STATEMENT = re.compile(
    r"\b(?:balances?|balance sheets?|income statements?|(?:annual|financial) (?:accounts|statements)"
    r"|cuentas? (?:anuales|de (?:p[eé]rdidas y ganancias|resultados))"
    r"|estados? (?:consolidados? )?(?:financieros?|de (?:situaci[oó]n financiera|ingresos y gastos"
    r"|flujos de efectivo|(?:total )?de cambios en el patrimonio|cambios en el patrimonio))"
    r"|statements? of (?:financial position|profit|income|comprehensive|changes in equity|cash flows))"
    r"(?![^\W\d_])", re.I)
CLOSING = re.compile(r"\b(?:al?|at|as of|ended|(?:terminad|finalizad|cerrad)os? el)\s*$", re.I)
HEADING_LINE = 200  # a longer line is a paragraph
HEADING_REACH = 3  # the line that names the statement and the two below it
COVER_LINES = 10  # the lines of the first page that, with the title, say who files
TAX_NUMBER = re.compile(r"(?<![^\W_])[A-HJNP-SUVW][-\s]?\d{8}(?![^\W_])")  # a Spanish company's NIF
SHOWN = 4  # how many of the things found a refusal names


class RegisterError(Exception):
    """``code`` is ``register_address``, ``register_not_a_page``, ``register_no_blocks``,
    ``register_text_outside_blocks``, ``register_page_count``, ``register_offline``, ``register_unreadable``,
    ``register_wrong_company``, ``register_close_unknown`` or ``register_wrong_close``."""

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


def _dates(text: str) -> Iterator[tuple[int, date]]:
    """Each date printed in ``text``, with where it starts."""
    for pattern in DATE_FORMS:
        for m in pattern.finditer(text):
            parts = m.groupdict()
            month = MONTHS[parts["month"].casefold()] if parts.get("month") else int(parts["m"])
            if day := _day(parts["y"], month, parts["d"]):
                yield m.start(), day


def _listed(found: list[str]) -> str:
    return ", ".join(found[:SHOWN]) or "none"


def _title(root: etree._Element) -> str:
    return " ".join((root.findtext(f"{XHTML}head/{XHTML}title") or "").split())


def _lines(text: str) -> list[str]:
    return [line for line in (" ".join(part.split()) for part in text.split("\n")) if line]


def _check_company(root: etree._Element, blocks: list[Block], lei: str | None, name: str | None,
                   tax_id: str | None) -> None:
    """The company asked is the one that files. With tagged figures, their LEI says who does: a page of
    another LEI is of another company, whatever it prints. Without tags, its name is in the title or in the
    heading of the first page, and its LEI or tax number is printed: a parent's report names its
    subsidiaries with both, further in."""
    tagged = sorted({(e.text or "").strip() for e in root.iter(XBRLI + "identifier")
                     if LEI_SCHEME in (e.get("scheme") or "")} - {""})
    title = _title(root)
    text = "\n".join(block.text for block in blocks)
    key, wanted = _key(text), _key(lei or "")
    named, numbered = _key(name or ""), _key(tax_id or "")
    heading = _key(title + " " + " ".join(_lines(blocks[0].text)[:COVER_LINES]))
    files = bool(named) and named in heading
    by_number = bool(numbered) and numbered in key
    if tagged:
        ours = wanted in map(_key, tagged) if wanted else files and by_number
    else:
        ours = files and (by_number or bool(wanted) and wanted in key)
    if ours:
        return
    numbers = list(dict.fromkeys(TAX_NUMBER.findall(text)))
    says = [f"the title «{title[:120]}»" if title else "no title",
            f"tagged figures of the LEI {_listed(tagged)}",
            f"the name asked {'in' if files else 'not in'} the title or the heading",
            f"tax numbers printed: {_listed(numbers)}"]
    raise RegisterError("register_wrong_company",
                        f"the page is not shown to be filed by the company asked (LEI {lei or 'not given'}; "
                        f"name {name or 'not given'}; tax number {tax_id or 'not given'}). It has "
                        f"{'; '.join(says)}")


def _tagged_close(root: etree._Element) -> date | None:
    """The end of the latest tagged period; with no period, the latest tagged instant. An instant after the
    periods (an event after the close) does not move it."""
    for tag in ("endDate", "instant"):
        found = [day for element in root.iter(XBRLI + tag) for _, day in _dates((element.text or "").strip())]
        if found:
            return max(found)
    return None


def _heading_close(text: str) -> date | None:
    """The latest closing date in a heading of a statement: the one printed as current, the comparative's
    being earlier."""
    lines = _lines(text)
    found = []
    for at, line in enumerate(lines):
        if len(line) <= HEADING_LINE and STATEMENT.search(line):
            window = " ".join(lines[at:at + HEADING_REACH])
            found += [day for start, day in _dates(window) if CLOSING.search(window[:start])]
    return max(found, default=None)


def _check_close(root: etree._Element, text: str, close: date) -> None:
    """The close asked is that of the page's own period."""
    own = _tagged_close(root) or _heading_close(text)
    if own is None:
        raise RegisterError("register_close_unknown",
                            "the close of the page's own period cannot be told: it has no tagged period and "
                            f"no heading of a statement with a closing date. Asked: {close.isoformat()}")
    if own != close:
        raise RegisterError("register_wrong_close",
                            f"the page is of the period closed on {own.isoformat()}, not of the close asked, "
                            f"{close.isoformat()}")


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
    """The page at ``address`` (or saved in ``file``) printed to a PDF, if the company with ``lei`` (bare) or
    ``name`` and ``tax_id`` files it (``_check_company``) and ``close`` closes its own period. Nothing is
    written to disk."""
    try:
        url = check_url(address)
    except SnapshotError as exc:
        raise RegisterError("register_address", f"{exc.code}: {exc}") from None
    root, style, blocks = _read(read_page(address, file, offline=offline, transport=transport))
    _check_company(root, blocks, lei, name, tax_id)
    _check_close(root, "\n".join(block.text for block in blocks), close)
    return Printed(print_blocks(style, blocks), len(blocks), url)
