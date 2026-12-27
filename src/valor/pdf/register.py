"""A report that a register publishes as one tagged web page (the CNMV's), printed to a PDF so that it can be
read and cited by page: one PDF page for each page block of the web page, at the size of the block.

Some groups publish their audited accounts on sites that refuse us, and the register gives the same accounts
as one XHTML file. Its pages are ``div.pageView`` blocks with their own size in points. A page is taken
only if the company asked is the one that files it and the close asked is that of its own period, not of a
comparative; both are read before anything is printed, and what the stylesheet hides counts for nothing.
Nothing is fetched while printing: the page's pictures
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

import cssselect2
import httpx
import tinycss2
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
MAX_DEPTH = 100  # elements inside elements: a real page has a few dozen, and printing recurses on each
SIZE_TOLERANCE = 1  # points between a block and its page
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
# between the name of a statement and its date: a maturity or a period that runs to it, not a close
MATURITY = re.compile(r"\b(?:vencimient|vence|venza|amortiz|matur|hasta|desde|plazo|due)", re.I)
HEADING_START = 60  # a heading names its statement about where it starts
INTERIM = re.compile(r"\b(?:intermedi[oa]s?|semestral(?:es)?|semestre|seis meses|half[- ]year(?:ly)?|interim)"
                     r"\b", re.I)
GROUP = re.compile(r"\b(?:consolidad[oa]s?|consolidated|(?:sociedades|entidades) dependientes)\b", re.I)
SOLO = re.compile(r"\b(?:individual(?:es)?|separad[oa]s?|separate|no consolidad[oa]s?)\b", re.I)
NOT_CONSOLIDATED = re.compile(r"\bno consolidad[oa]s?\b", re.I)
# a legal form: the line that holds one names a company
LEGAL = re.compile(r"(?<![^\W\d_])(?:S\.\s?[AL]\.(?:\s?U\.)?|S[AL]U?(?![^\W\d_])|plc|PLC|N\.V\.)")
# what may stand before the company's name on its line, or on the line before: the words of a report's cover.
# «filial de», «del grupo» or «Nuevo» are none of them.
_REPORT = (r"(?:cuentas anuales|informe(?: anual| de gestion| de auditoria)?(?: de cuentas anuales)?|memoria"
           r"|estados financieros|balances?|accionistas|annual report|annual accounts|financial statements"
           r"|shareholders)(?: (?:intermedios|resumidos|consolidad[oa]s|individuales|consolidated))*"
           r"(?: (?:del |de )?(?:ejercicio )?\d{4})?"
           r"(?: (?:de|del|of|to))?")
BEFORE_NAME = re.compile(rf"(?:^|.*\b{_REPORT}|[\d ]*)")
AFTER_NAME = frozenset(
    "y and a al en nif cif lei sociedades informe cuentas memoria annual consolidated".split())
TAX_NUMBER = re.compile(r"(?<![^\W_])[A-HJNP-SUVW][-\s]?\d{8}(?![^\W_])")  # a Spanish company's NIF
SHOWN = 4  # how many of the things found a refusal names


class RegisterError(Exception):
    """``code`` is ``register_address``, ``register_not_a_page``, ``register_no_blocks``,
    ``register_text_outside_blocks``, ``register_too_deep``, ``register_page_count``, ``register_page_size``,
    ``register_offline``, ``register_unreadable``, ``register_wrong_company``, ``register_close_unknown`` or
    ``register_wrong_close``."""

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
    url: str  # the address that served the page (of a file, the one given): recorded with its figures
    perimeter: str | None  # «group» or «solo» as its cover and headings say; None when it cannot be told


def _get(address: str, file: str | None, offline: bool,
         transport: httpx.BaseTransport | None) -> tuple[bytes, str]:
    """The bytes of the page and the address they are of."""
    if file is not None:
        try:
            path = Path(file)
            if path.stat().st_size > MAX_PAGE_BYTES:
                raise RegisterError("register_unreadable", f"the page is over {MAX_PAGE_BYTES} bytes")
            return path.read_bytes(), address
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


def read_page(address: str, file: str | None, *, offline: bool = False,
              transport: httpx.BaseTransport | None = None) -> bytes:
    """The bytes of the page: of ``file``, or downloaded from ``address`` as a PDF is (``pdf.fetch``), from
    that host alone. A 403 or a 429 raises ``fetch.PdfFetchError`` with ``final`` true: it is not asked again
    nor got another way."""
    return _get(address, file, offline, transport)[0]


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


def _hiding_selectors(rules: list) -> Iterator:
    """The selectors of the rules that hide, ``@media`` for print included."""
    for rule in rules:
        if rule.type == "at-rule" and rule.lower_at_keyword == "media" and rule.content is not None:
            media = tinycss2.serialize(rule.prelude).lower()
            if "print" in media or "all" in media:
                yield from _hiding_selectors(tinycss2.parse_rule_list(rule.content, skip_comments=True,
                                                                      skip_whitespace=True))
        if rule.type != "qualified-rule":
            continue
        declared = tinycss2.parse_declaration_list(rule.content, skip_comments=True, skip_whitespace=True)
        if any(d.type == "declaration" and (d.lower_name, tinycss2.serialize(d.value).strip().lower()) in (
                ("display", "none"), ("visibility", "hidden"), ("visibility", "collapse")) for d in declared):
            try:
                yield from cssselect2.compile_selector_list(rule.prelude)
            except cssselect2.SelectorError:
                continue  # a selector the printer cannot read hides nothing there either


def _hidden(root: etree._Element, style: str) -> set[etree._Element]:
    """The elements the stylesheet hides."""
    matcher = cssselect2.Matcher()
    rules = tinycss2.parse_stylesheet(style, skip_comments=True, skip_whitespace=True)
    for selector in _hiding_selectors(rules):
        if selector.pseudo_element is None:
            matcher.add_selector(selector, True)
    return {element.etree_element for element in cssselect2.ElementWrapper.from_xml_root(root).iter_subtree()
            if matcher.match(element)}


def _printed_text(element: etree._Element, hidden: set[etree._Element]) -> Iterator[str]:
    """The text of ``element`` in order, what is hidden left out."""
    if (not isinstance(element.tag, str) or element in hidden or element.get("hidden") is not None
            or "display:none" in (element.get("style") or "").replace(" ", "")):
        return
    breaks = etree.QName(element).localname in BREAKS
    if breaks:
        yield "\n"
    yield element.text or ""
    for child in element:
        yield from _printed_text(child, hidden)
        yield child.tail or ""
    if breaks:
        yield "\n"


def _check_depth(root: etree._Element) -> None:
    open_ = [(root, 1)]
    while open_:
        element, depth = open_.pop()
        if depth > MAX_DEPTH:
            raise RegisterError("register_too_deep",
                                f"the page nests more than {MAX_DEPTH} elements: it is not printed")
        open_.extend((child, depth + 1) for child in element)


def _read(raw: bytes) -> tuple[etree._Element, str, list[Block]]:
    parser = etree.XMLParser(huge_tree=True, resolve_entities=False, no_network=True)
    try:
        root = etree.fromstring(raw, parser)
    except etree.XMLSyntaxError as exc:
        raise RegisterError("register_not_a_page", f"the file is not an XHTML page ({exc.msg})") from None
    _check_depth(root)
    body = root.find(XHTML + "body")
    if body is None:
        raise RegisterError("register_not_a_page", "the file has no XHTML body")
    if "".join([body.text or "", *(child.tail or "" for child in body)]).strip():
        raise RegisterError("register_text_outside_blocks",
                            "the page has loose text outside its page blocks: it is not printed by halves")
    style_sheet = "".join(s.text or "" for s in root.iter(XHTML + "style"))
    hidden = _hidden(root, style_sheet)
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
        blocks.append(Block(html, sides[0][1], sides[1][1], "".join(_printed_text(child, hidden))))
    if not blocks:
        raise RegisterError("register_no_blocks",
                            "the page has no page blocks (div.pageView): this helper does not print it")
    return root, style_sheet, blocks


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


def _words(text: str) -> str:
    """``text`` as words without case, accents or punctuation; «S. A.» and «S.A.» are «sa»."""
    plain = "".join(c for c in unicodedata.normalize("NFKD", text).casefold() if not unicodedata.combining(c))
    plain = re.sub(r"(?<![^\W\d_])([^\W\d_])\.\s?(?=[^\W\d_]\.)", r"\1", plain)
    return " ".join(re.findall(r"\w+", plain))


def _names(name: str, line: str, above: str = "") -> bool:
    """Whether ``line`` names the company as itself, not as part of a longer name or as the group or parent of
    another. ``above``: the line before."""
    wanted, held = _words(name), _words(line)
    for found in re.finditer(rf"(?<!\w){re.escape(wanted)}(?!\w)", held) if wanted else ():
        before, after = held[:found.start()].strip(), held[found.end():].split()
        before = before or _words(above)
        if not after or after[0] in AFTER_NAME or after[0].isdigit():
            if found.start() == 0 and not re.search(r"\b(?:de|del|of|grupo|group)$", before):
                return True
            if found.start() and BEFORE_NAME.fullmatch(before):
                return True
    return False


def _files(root: etree._Element, blocks: list[Block], name: str) -> bool:
    """Whether the company ``name`` is the one the title or the cover names as filing: the first line of the
    cover that names a company names it; with no such line, the title or any line of the cover does."""
    cover = _lines(blocks[0].text)[:COVER_LINES]
    joined = [(line, cover[at - 1] if at else "") for at, line in enumerate(cover)]
    joined += [(f"{cover[at]} {cover[at + 1]}", cover[at - 1] if at else "") for at in range(len(cover) - 1)]
    for at, line in enumerate(cover):
        if LEGAL.search(line):
            own = [(line, cover[at - 1] if at else "")]
            if at:
                own.append((f"{cover[at - 1]} {line}", cover[at - 2] if at > 1 else ""))
            return any(_names(name, *one) for one in own)
    return _names(name, _title(root)) or any(_names(name, *one) for one in joined)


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
    files = bool(named) and _files(root, blocks, name)
    by_number = bool(numbered) and numbered in key
    if tagged:
        ours = {_key(one) for one in tagged} == {wanted} if wanted else files and by_number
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


def _headings(text: str) -> Iterator[tuple[list[str], str]]:
    """The line that names a statement and those below it, apart and joined, of each heading of ``text``."""
    lines = _lines(text)
    for at, line in enumerate(lines):
        named = STATEMENT.search(line)
        if named and len(line) <= HEADING_LINE and named.start() <= HEADING_START:
            yield lines[at:at + HEADING_REACH], " ".join(lines[at:at + HEADING_REACH])


def _is_dates_alone(line: str) -> bool:
    """A line of a column header: dates and nothing that has a letter."""
    starts = list(_dates(line))
    for pattern in DATE_FORMS:
        line = pattern.sub("", line)
    return bool(starts) and not re.search(r"[^\W\d_]", line)


def _heading_close(text: str) -> date | None:
    """The latest closing date in a heading of a statement: the one printed as current, the comparative's
    being earlier. A heading with no date on its line has it on one of the two below. None when there is
    none, or when a column header under a heading has a later date."""
    found, columns = [], []
    for lines, window in _headings(text):
        found += _closing_dates(lines[0]) or _closing_dates(window)
        columns += [day for line in lines if _is_dates_alone(line) for _, day in _dates(line)]
    own = max(found, default=None)
    return None if own is None or any(day > own for day in columns) else own


def _closing_dates(heading: str) -> list[date]:
    named = STATEMENT.search(heading)
    return [day for start, day in _dates(heading)
            if CLOSING.search(heading[:start]) and not MATURITY.search(heading[named.start():start])]


def _front(root: etree._Element, blocks: list[Block]) -> list[str]:
    """The title, the first lines of the first page and the headings of the statements."""
    text = "\n".join(block.text for block in blocks)
    return [_title(root), *_lines(blocks[0].text)[:COVER_LINES], *(window for _, window in _headings(text))]


def _check_close(root: etree._Element, blocks: list[Block], close: date) -> None:
    """The close asked is that of the page's own period."""
    own = _tagged_close(root)
    if own is None:
        if any(INTERIM.search(line) for line in _front(root, blocks)):
            raise RegisterError("register_close_unknown",
                                "the close of a year cannot be told: the page calls itself "
                                f"an interim report. Asked: {close.isoformat()}")
        own = _heading_close("\n".join(block.text for block in blocks))
    if own is None:
        raise RegisterError("register_close_unknown",
                            "the close of the page's own period cannot be told: it has no tagged period, and "
                            "no heading of a statement with a closing date that its columns do not pass. "
                            f"Asked: {close.isoformat()}")
    if own != close:
        raise RegisterError("register_wrong_close",
                            f"the page is of the period closed on {own.isoformat()}, not of the close asked, "
                            f"{close.isoformat()}")


def _perimeter(root: etree._Element, blocks: list[Block]) -> str | None:
    """Whose accounts the page says they are: the group's, the parent's alone, or it cannot be told."""
    front = "\n".join(_front(root, blocks))
    group = bool(GROUP.search(NOT_CONSOLIDATED.sub(" ", front)))
    solo = bool(SOLO.search(front))
    return "group" if group and not solo else "solo" if solo and not group else None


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
    # apart: a comment or a brace left open in the page's style must not swallow the sizes of the pages
    css = [CSS(string=sheet, font_config=fonts, url_fetcher=fetcher) for sheet in (style, OVERRIDE + rules)]
    out = pymupdf.open()
    for start in range(0, len(sheets), chunk):
        piece = sheets[start:start + chunk]
        html = ("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"
                + "".join(piece) + "</body></html>")
        part = HTML(string=html, url_fetcher=fetcher).write_pdf(stylesheets=css, font_config=fonts)
        with pymupdf.open(stream=part, filetype="pdf") as pages:
            if pages.page_count != len(piece):
                raise RegisterError("register_page_count",
                                    f"blocks {start + 1}-{start + len(piece)} printed as {pages.page_count} "
                                    "pages: a page would no longer be a block")
            for page, block in zip(pages, blocks[start:start + chunk], strict=True):
                if (abs(page.rect.width - float(block.width)) > SIZE_TOLERANCE
                        or abs(page.rect.height - float(block.height)) > SIZE_TOLERANCE):
                    raise RegisterError("register_page_size",
                                        "a page printed at another size than its block: the style of the "
                                        "page changes it")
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
    raw, served = _get(url, file, offline, transport)
    root, style, blocks = _read(raw)
    _check_company(root, blocks, lei, name, tax_id)
    _check_close(root, blocks, close)
    return Printed(print_blocks(style, blocks), len(blocks), served, _perimeter(root, blocks))
