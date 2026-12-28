"""A report that a register publishes as one tagged web page (the CNMV's), printed to a PDF so that it can be
read and cited by page: one PDF page for each page block of the web page, at the size of the block.

Some groups publish their audited accounts on sites that refuse us, and the register gives the same accounts
as one XHTML file. Its pages are ``div.pageView`` blocks with their own size in points. A page is taken
only if the company asked is the one that files it and the close asked is that of its own period, not of a
comparative.

The reader does not guess. It reads a block made of the few things it knows (``ELEMENTS``, pictures,
drawings and fonts inside the file) with nothing hidden in it, and it looks at the PDF that comes out: every
letter of a block is on its page, and can be seen. A block that is not so is not read: its page only says so,
no text of it is printed, and the result lists it with the reason. The whole document is refused only for what
makes all of it doubtful (its address, company, close, a rule of style it cannot apply to one block, a script)
or when no block can be read. So the text the checks read is the text that is printed. Nothing is fetched
while printing.

Limits. The reader does not read what a picture or a drawing shows (a table as an image or as outlines looks
like a logo): the result counts them by page so that whoever reads the report looks at them. It does not see
text printed over other text with nothing opaque between them, nor a figure that is wrong where it is written.
Without tagged facts, the close, the company and the perimeter come from the words printed, in Spanish or
English: what it cannot tell it refuses or leaves unsaid, but a page written to deceive may get by."""

from __future__ import annotations

import base64
import binascii
import contextlib
import ctypes
import gc
import hashlib
import os
import re
import unicodedata
import uuid
from collections import Counter
from collections.abc import Collection, Iterator
from dataclasses import dataclass, replace
from datetime import date, timedelta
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
IX = ("http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL")
# the elements of a page it knows how to print whole
ELEMENTS = frozenset("""a abbr address article aside b big blockquote br caption center cite code col colgroup
    dd div dl dt em figcaption figure font footer h1 h2 h3 h4 h5 h6 header hr i img li main mark nav ol p pre
    q s section small span strong style sub sup table tbody td tfoot th thead time tr u ul wbr""".split())
IMAGE = re.compile(r"data:image/(?:png|jpe?g|gif);base64,", re.I)
DRAWING = re.compile(r"data:image/svg\+xml;base64,", re.I)
SVG, XLINK = "http://www.w3.org/2000/svg", "{http://www.w3.org/1999/xlink}"
# what a drawing may hold: shapes, their groups and clips, a style of their paint, another drawing
SVG_SHAPES = frozenset(("path", "line", "rect", "circle", "ellipse", "polygon", "polyline"))
SVG_UNPAINTED = frozenset(("defs", "clipPath", "title", "desc", "style"))
SVG_ELEMENTS = SVG_SHAPES | SVG_UNPAINTED | {"svg", "g", "image"}
PAINT = ("fill", "stroke", "stroke-width", "fill-opacity", "stroke-opacity", "opacity")
SVG_STYLE = frozenset((*PAINT, "pointer-events"))  # what a ``style`` or a style sheet of a drawing may say
NUMBER = re.compile(r"\s*([+-]?(?:\d+(?:\.\d*)?|\.\d+))(?:pt|px|%)?\s*")
WIDEST_STROKE = 2  # points: a rule of a table is one or two
SVG_LEVELS = 2  # a drawing and the one it shows
SIGNATURES = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8")
SIDES = tuple(re.compile(rf"(?<![-\w]){side}:\s*(\d+(?:\.\d+)?)pt") for side in ("width", "height"))
CHUNK = 20  # blocks laid out at a time: a whole report at once does not fit in memory
MAX_PAGE_BYTES = 150_000_000  # a tagged annual report carries its fonts and pictures: Unicaja's is 81 MB
MAX_DEPTH = 100  # elements inside elements: a real page has a few dozen, and printing recurses on each
SIZE_TOLERANCE = 1  # points between a block and its page
SCALE = 2  # pixels to a point when a page is looked at
LEAST_CONTRAST = 1.3  # of a text with what is behind it, as the ratio of their luminances
LEAST_SIZE = 3  # points: a footnote's superscript is about 4
LEAST_ALPHA = 0.2  # what is painted thinner than this hides nothing
PARTLY = 0.03  # of the pixels where a text is: a colour with less is the edge of a letter
POINTS = 0.75  # of a CSS pixel
DRAWN = "data-valor-drawing"  # on a drawing that paints something opaque: its box is looked for
REGISTERS = ("cnmv.es",)  # the registers a page is taken from, each with its subdomains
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
SHORT = {name: number for names in ("ene feb mar abr may jun jul ago sep oct nov dic",
                                    "jan feb mar apr may jun jul aug sep oct nov dec")
         for number, name in enumerate(names.split(), start=1)} | {"sept": 9, "set": 9}
_SHORT = "|".join(sorted(SHORT, key=len, reverse=True))
# A date as a page may print it: its day, its month (a number or a name) and its year.
DATE_FORMS = tuple(re.compile(pattern, re.I) for pattern in (
    rf"(?<!\d)(?P<d>\d{{1,2}})\s*de\s*(?P<month>{_MONTH})\s*del?\s*(?P<y>2\.?\d{{3}})(?!\d)",
    rf"(?<!\d)(?P<d>\d{{1,2}})\s*(?P<month>{_MONTH}),?\s*(?P<y>20\d\d)(?!\d)",
    rf"(?P<month>{_MONTH})\s*(?P<d>\d{{1,2}}),\s*(?P<y>20\d\d)(?!\d)",
    r"(?<!\d)(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>20\d\d)(?!\d)",
    r"(?<![\d.,/-])(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>\d\d)(?![\d/-]|[.,]\d)",
    rf"(?<!\d)(?P<d>\d{{1,2}})[\s.-]*(?:de\s+)?(?<![^\W\d_])(?P<short>{_SHORT})(?![^\W\d_])\.?[\s.-]*"
    r"(?:de\s+)?(?P<y>(?:20)?\d\d)(?![\d/]|[.,]\d)",
    r"(?P<y>20\d\d)-(?P<m>\d\d)-(?P<d>\d\d)(?!\d)"))
ORDINAL = re.compile(r"(?<=\d)(?:st|nd|rd|th)(?![^\W\d_])", re.I)  # «31st December»
MONTH_YEAR = re.compile(rf"(?<![^\W\d_])(?P<month>{_MONTH})\s+(?:de\s+|del\s+)?(?P<y>20\d\d)(?!\d)", re.I)
FINANCIAL_YEAR = re.compile(r"\b(?:ejercicio|financial year|fiscal year|FY)\s*(?P<y>20\d\d)(?!\d)", re.I)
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
HEADING_AREA = 10  # the lines under a statement's name where a later close would be a column of it
WORDS_OF_A_COLUMN = 8  # a line with more words than this beside its dates is a sentence
SIGNING = re.compile(r"\b(?:formula|aprob|aprueb|firm|sign|approv|authori[sz])", re.I)
COVER_LINES = 10  # the lines of the first page that, with the title, say who files
# between the name of a statement and its date: a maturity or a period that runs to it, not a close
MATURITY = re.compile(r"\b(?:vencimient|vence|venza|amortiz|matur|hasta|desde|plazo|due)", re.I)
HEADING_START = 60  # a heading names its statement about where it starts
INTERIM = re.compile(r"\b(?:intermedi[oa]s?|semestral(?:es)?|semestre|seis meses|half[- ]year(?:ly)?|interim)"
                     r"\b", re.I)
GROUP = re.compile(r"\b(?:consolidad[oa]s?|consolidated)\b", re.I)
SOLO = re.compile(r"\b(?:individual(?:es)?|separad[oa]s?|separate|no consolidad[oa]s?)\b", re.I)
NOT_CONSOLIDATED = re.compile(r"\bno consolidad[oa]s?\b", re.I)
# the title of a statement: a short line that starts with its name and is not a sentence about it
TITLE = re.compile(rf"(?:[\d.\s]*)(?:(?:consolidated|consolidad[oa]s?|individual|separate)\s+)?"
                   rf"(?:{STATEMENT.pattern})", re.I)
TITLE_LINE = 150
NOT_DRAWN_UP = re.compile(r"\b(?:no (?:se )?formul|v[eé]ase|v[eé]anse|see )", re.I)
AXIS = "ConsolidatedAndSeparateFinancialStatementsAxis"
MEMBERS = {"SeparateMember": "solo", "ConsolidatedMember": "group"}
XBRLDI = "{http://xbrl.org/2006/xbrldi}"
ANNUAL = range(350, 381)  # the days of a financial year, 52 or 53 weeks included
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
# what may follow the company's whole name on its line: its legal form, its subsidiaries, a year, its
# numbers, or the words of a report. «en Portugal» or «y Asociados» make it the name of another.
# A loose number before the legal form, or with none, makes it the name of another: «Inventado 2000».
_SUBSIDIARIES = (r"(?: (?:y (?:sus )?(?:sociedades|entidades) (?:dependientes|filiales)|and (?:its )?"
                 r"subsidiaries)(?: que (?:componen|integran|forman) .*)?)?")
AFTER_NAME = re.compile(
    r"(?: (?P<form>sa|sau|sl|slu|plc|nv)(?P<year> 20\d\d)?)?" + _SUBSIDIARIES
    + r"(?: (?:[a-z] ?\d{8}|nif|cif|lei|informe|cuentas|memoria|annual|consolidated|en adelante)(?: .*)?)?"
    r"(?: al? \d{1,2} de [a-z]+ de 20\d\d)?")
FORM = re.compile(r" (sa|sau|sl|slu|plc|nv)$")  # of a name as words
SAME_FORM = {"sau": "sa", "slu": "sl"}  # a company with one shareholder keeps its form
# a cover that says whose report it is: «Informe anual de X»
COVER_OF = re.compile(r"\b(?:informe (?:anual|de gestion|de auditoria(?: de cuentas anuales)?)"
                      r"|cuentas anuales(?: consolidadas| individuales)?|memoria(?: anual)?"
                      r"|annual (?:report|accounts))"
                      r" (?:de la|de|del|of) (.+)")
# what follows «de» in those words and is no company
NOT_A_FILER = re.compile(r"(?:ejercicio|periodo|ano|gestion|cuentas|auditoria|sociedad y|the year|year|\d)\b"
                         r"|\d")
TAX_NUMBER = re.compile(r"(?<![^\W_])[A-HJNP-SUVW][-\s]?\d{8}(?![^\W_])")  # a Spanish company's NIF
SHOWN = 4  # how many of the things found a refusal names
CONTEXT = 160  # the letters of the line given with a block found
# the first blocks of a real report are images, with no name: the tagged LEI says who files
NO_LEI = ". If it is the report you asked for, try again with --lei and the LEI of the company"
NOT_PRINTED = "bloque {}: no impreso"  # the one line of a page not asked for: page = block all the same


class RegisterError(Exception):
    """``code`` is ``register_address``, ``register_not_a_page``, ``register_no_blocks``,
    ``register_text_outside_blocks``, ``register_not_understood``, ``register_hidden``,
    ``register_not_printed``, ``register_too_deep``, ``register_page_count``, ``register_page_size``,
    ``register_offline``, ``register_unreadable``, ``register_wrong_company``, ``register_close_unknown``,
    ``register_wrong_close`` or ``register_no_words``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class Block:
    html: str
    width: str
    height: str
    text: str  # what the block prints, one run of text on each line
    images: int = 0  # the pictures it prints
    unread: int = 0  # its pictures and the drawings that paint something: nothing of what they show is read
    not_read: tuple[str, str] | None = None  # why it is not read: the code and the reason


@dataclass(frozen=True)
class Printed:
    pdf: bytes
    pages: int
    url: str  # the address that served the page (of a file, the one given): recorded with its figures
    perimeter: str | None  # «group» or «solo» as its cover and headings say; None when it cannot be told
    not_read: tuple[tuple[int, str, str], ...] = ()  # the page of each block not read, the code, the reason
    unread: tuple[tuple[int, int], ...] = ()  # the page and how many drawings or images it has, of those read


@dataclass(frozen=True)
class Found:
    blocks: int  # of the page
    found: tuple[tuple[int, str], ...]  # the number of each that holds the words, and a line of it
    not_read: tuple[int, ...]  # not looked in: they are not read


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


def _printed_media(query: str) -> bool:
    """Whether a rule for the media ``query`` holds on paper: ``print`` or ``all``. One only for the screen
    does not. Any other, one under a condition included, is not understood."""
    queries = [one.strip().removeprefix("only ").strip() for one in query.lower().split(",")]
    if any(one in ("print", "all") for one in queries):
        return True
    if all(one == "screen" or one.startswith("screen ") for one in queries):
        return False
    raise _unknown(f"the style has a rule only for «{query[:60]}»")


def _rules(rules: list) -> Iterator:
    """The style rules of a sheet. A rule that does not hold for every medium, or that brings in something
    from outside, is not understood."""
    for rule in rules:
        if rule.type == "qualified-rule":
            yield rule
        elif rule.type == "at-rule":
            keyword, prelude = rule.lower_at_keyword, tinycss2.serialize(rule.prelude).strip()
            if keyword == "media":
                if _printed_media(prelude):  # what is only for the screen is not printed
                    yield from _rules(tinycss2.parse_rule_list(rule.content or [], skip_comments=True,
                                                               skip_whitespace=True))
            elif keyword not in ("font-face", "page", "charset", "namespace"):
                raise _unknown(f"the style has an @{keyword} rule")


def _unknown(what: str) -> RegisterError:
    return RegisterError("register_not_understood", f"{what}: the page is not printed")


def _check_values(tokens: list, where: str) -> None:
    """No address but one inside the file, and no text written by the style."""
    for token in tokens:
        address = None
        if token.type == "url":
            address = token.value
        elif token.type == "function" and token.lower_name == "url":
            address = next((t.value for t in token.arguments if t.type == "string"), "")
        elif token.type == "error" and token.kind == "bad-url":
            address = ""
        if address is not None and not address.startswith(("data:", "#")):
            raise _unknown(f"{where} uses «{address[:60]}», which is not inside the file")
        for inner in (getattr(token, "content", None), getattr(token, "arguments", None)):
            if isinstance(inner, list):
                _check_values(inner, where)


def _check_declarations(content: list | str, where: str) -> set[tuple[str, str]]:
    """The declarations of a rule or of a ``style`` attribute, checked; of what they say, what hides or
    draws. No value is written out unless asked: a font in base64 is megabytes."""
    declared = set()
    for d in tinycss2.parse_declaration_list(content, skip_comments=True, skip_whitespace=True):
        if d.type == "at-rule":
            raise _unknown(f"{where} has an @{d.lower_at_keyword} inside")
        if d.type != "declaration":
            continue
        _check_values(d.value, where)
        if d.lower_name == "content" and not all(
                t.type in ("whitespace", "comment") or t.type == "string" and not t.value
                or t.type == "ident" and t.lower_value in ("none", "normal")
                or t.type == "error" and t.kind == "eof-in-string" for t in d.value):
            written = tinycss2.serialize(d.value).strip()
            raise _unknown(f"{where} adds text of its own (content: {written[:40]})")
        if d.lower_name in ("display", "visibility"):
            declared.add((d.lower_name, tinycss2.serialize(d.value).strip().lower()))
        elif d.lower_name.startswith("background") and any(
                t.type == "url" or t.type == "function" and t.lower_name == "url" for t in d.value):
            declared.add(("background", "url"))
    return declared


HIDES = {("display", "none"), ("visibility", "hidden"), ("visibility", "collapse")}
# a ``style`` attribute with none of these words (an escape may spell any) has nothing to check: a page has
# one on almost every element
MATTERS = re.compile(r"url|content|display|visib|@|\\", re.I)


def _styled(root: etree._Element, style: str) -> tuple[set, set, dict]:
    """The elements the stylesheet or their own attributes hide, those the stylesheet puts a picture on, and
    those a declaration it does not understand applies to, with what it says. A rule like that which cannot be
    tied to elements refuses the page."""
    matcher = cssselect2.Matcher()
    wrong: list[RegisterError] = []
    for rule in _rules(tinycss2.parse_stylesheet(style, skip_comments=True, skip_whitespace=True)):
        fault = None
        try:
            declared = _check_declarations(rule.content, "the style")
        except RegisterError as exc:
            declared, fault = set(), len(wrong)
            wrong.append(exc)
        hides = bool(declared & HIDES)
        draws = ("background", "url") in declared
        if not (hides or draws or fault is not None):
            continue
        try:
            selectors = cssselect2.compile_selector_list(rule.prelude)
        except cssselect2.SelectorError:
            if fault is not None:
                raise wrong[fault] from None
            continue  # a selector the printer cannot read hides nothing there either
        for selector in selectors:
            if fault is not None or selector.pseudo_element is None:
                matcher.add_selector(selector, (hides, draws, fault))
    found, pictured, faulty, matched_faults = set(), set(), {}, set()
    for wrapper in cssselect2.ElementWrapper.from_xml_root(root).iter_subtree():
        element = wrapper.etree_element
        own = element.get("style")
        if own and MATTERS.search(own):
            try:
                if _check_declarations(own, "a style attribute") & HIDES:
                    found.add(element)
            except RegisterError as exc:
                faulty[element] = exc
        if element.get("hidden") is not None:
            found.add(element)
        for match in matcher.match(wrapper):
            hides, draws, fault = match[-1]
            if hides and match[2] is None:
                found.add(element)
            if draws and match[2] is None:
                pictured.add(element)
            if fault is not None:
                faulty[element] = wrong[fault]
                matched_faults.add(fault)
    if len(matched_faults) < len(wrong):  # a rule that touches no element the reader can name
        raise next(exc for at, exc in enumerate(wrong) if at not in matched_faults)
    return found, pictured, faulty


def _name(element: etree._Element) -> str:
    return etree.QName(element).localname


def _is_ix(element: etree._Element, *names: str) -> bool:
    tag = etree.QName(element)
    return (tag.namespace or "") in IX and (not names or tag.localname in names)


def _walk(element: etree._Element) -> Iterator[etree._Element]:
    """The element and those inside it, without comments and without the header of the inline XBRL."""
    if isinstance(element.tag, str) and not _is_ix(element, "header"):
        yield element
        for child in element:
            yield from _walk(child)


def _carries(element: etree._Element, pictured: set[etree._Element] = frozenset()) -> str | None:
    """What of content ``element`` holds, if anything: a word of its text, or what it is. ``pictured``: the
    elements the stylesheet puts a picture on."""
    for one in _walk(element):
        # its own text and what follows each of its children, the hidden header included
        text = " ".join(" ".join([one.text or "", *(child.tail or "" for child in one)]).split())
        if text:
            return f"the text «{text[:40]}»"
        if _name(one) not in ("div", "span", "p", "br") and not _is_ix(one):
            return "an image" if _name(one) in ("img", "svg") else f"a <{_name(one)}>"
        if "url(" in (one.get("style") or "") or one in pictured:
            return "an image"
    return None


def _decoded(source: str, form: re.Pattern) -> bytes:
    """What a ``data:`` address of ``form`` holds; nothing if it is not of that form or not base64."""
    if not (found := form.match(source)):
        return b""
    try:
        return base64.b64decode(source[found.end():], validate=False)
    except (binascii.Error, ValueError):
        return b""


def _paint_of(element: etree._Element) -> dict[str, str] | None:
    """What an element says of its paint, its ``style`` winning over its attributes; None if its ``style``
    says anything else."""
    said = {name: element.get(name) for name in PAINT if element.get(name) is not None}
    for d in tinycss2.parse_declaration_list(element.get("style") or "", skip_comments=True,
                                             skip_whitespace=True):
        if d.type != "declaration" or d.lower_name not in SVG_STYLE:
            return None
        said[d.lower_name] = tinycss2.serialize(d.value).strip()
    said = {name: value.strip().lower() for name, value in said.items()}
    return None if any("url(" in value for value in said.values()) else said


def _plain_style(css: str) -> bool:
    """Whether the style sheet of a drawing only says how its shapes are painted."""
    for rule in tinycss2.parse_stylesheet(css, skip_comments=True, skip_whitespace=True):
        if rule.type != "qualified-rule" or "url(" in tinycss2.serialize(rule.prelude).lower():
            return False
        for d in tinycss2.parse_declaration_list(rule.content, skip_comments=True, skip_whitespace=True):
            if (d.type != "declaration" or d.lower_name not in PAINT
                    or "url(" in tinycss2.serialize(d.value).lower()):
                return False
    return True


def _zero(value: str | None) -> bool:
    found = NUMBER.fullmatch(value or "")
    return found is not None and float(found[1]) <= 0


def _opaque_paint(shape: str, said: dict[str, str], scaled: bool) -> bool:
    """Whether a shape paints a fill, or a stroke too wide to be a rule, that can be seen through nothing.
    In doubt it does. ``scaled``: its widths are not those of the page."""
    if _zero(said.get("opacity")):
        return False
    fill = said.get("fill", "black")
    if shape != "line" and fill not in ("none", "transparent") and not _zero(said.get("fill-opacity")):
        return True
    stroke = said.get("stroke", "none")
    if stroke in ("none", "transparent") or _zero(said.get("stroke-opacity")):
        return False
    width = NUMBER.fullmatch(said.get("stroke-width", "1"))
    return scaled or width is None or float(width[1]) > WIDEST_STROKE


def _drawing(raw: bytes, level: int = 1) -> bool | None:
    """Whether the SVG paints something opaque that could cover a figure; None if it is not a drawing the
    reader takes: it has text, a script, a picture that is no such drawing, a link outside or a filter."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    try:
        root = etree.fromstring(raw, parser)
    except (etree.XMLSyntaxError, ValueError):
        return None
    info = root.getroottree().docinfo
    if info.internalDTD is not None and any(True for _ in info.internalDTD.iterentities()):
        return None
    if any(isinstance(e, etree._ProcessingInstruction) for e in (root.getprevious(), root.getnext())):
        return None
    if root.tag != f"{{{SVG}}}svg":
        return None
    styled = scaled = False
    elements = []
    for element in root.iter():
        if isinstance(element, etree._Comment):
            continue
        if not isinstance(element.tag, str):
            return None
        tag = etree.QName(element)
        name = tag.localname
        if tag.namespace != SVG or name not in SVG_ELEMENTS:
            return None
        for key, value in element.attrib.items():
            local = key.rpartition("}")[2].lower()
            if (local.startswith("on") or local in ("filter", "mask")
                    or local == "href" and name != "image"
                    or "url(" in value.lower() and not value.strip().lower().startswith("url(#")):
                return None
        if name == "style":
            if len(element) or not _plain_style(element.text or ""):
                return None
            styled = True
        elif name not in ("title", "desc") and (element.text or "").strip():
            return None
        if element is not root and (element.tail or "").strip():
            return None
        scaled = scaled or element.get("viewBox") is not None or element.get("transform") is not None
        elements.append((name, element))
    opaque = False
    images = 0
    said: dict[etree._Element, dict[str, str]] = {}
    for name, element in elements:
        own = _paint_of(element)
        if own is None:
            return None
        parent = element.getparent()
        said[element] = {**said.get(parent, {}), **own}
        if parent is not None and "opacity" in said.get(parent, {}) and _zero(said[parent]["opacity"]):
            said[element]["opacity"] = "0"
        if name == "image":
            images += 1
            inner = element.get("href") or element.get(XLINK + "href") or ""
            found = (None if images > 1 or level >= SVG_LEVELS
                     else _drawing(_decoded(inner, DRAWING), level + 1))
            if found is None:
                return None
            opaque = opaque or found
        elif name in SVG_SHAPES and not any(etree.QName(a).localname in SVG_UNPAINTED
                                            for a in element.iterancestors()):
            opaque = opaque or styled or _opaque_paint(name, said[element], scaled)
    return opaque


def _check_image(element: etree._Element, where: str) -> tuple[int, int]:
    """Whether the element is a picture inside the file or a drawing the reader takes: the pictures it prints
    as such, and those whose content is not read. A drawing that paints something opaque is marked."""
    source = element.get("src") or ""
    element.attrib.pop(DRAWN, None)
    if element.get("srcset") is not None:
        raise _unknown(f"{where} has an image with srcset, which may be one from outside")
    if DRAWING.match(source):
        paints = _drawing(_decoded(source, DRAWING))
        if paints is None:
            raise _unknown(f"{where} has a drawing with something a drawing has not (text, a script, a "
                           "picture, a link outside or a filter)")
        if paints:
            element.set(DRAWN, "1")
        return 0, int(paints)
    if not _decoded(source, IMAGE).startswith(SIGNATURES):
        raise _unknown(f"{where} has an image that is not inside the file as a PNG, JPEG, GIF or a drawing "
                       f"(«{source[:40]}»)")
    return 1, 1


def _empty(element: etree._Element, pictured: set[etree._Element]) -> bool:
    """Whether hiding ``element`` hides nothing: it is no picture and no tagged figure, and has no text,
    picture, tag or drawing inside."""
    if _name(element) == "img" or _is_ix(element) or "url(" in (element.get("style") or ""):
        return False
    if element in pictured or " ".join([element.text or "", *(c.tail or "" for c in element)]).strip():
        return False
    return not any(_carries(child, pictured) or any(map(_is_ix, _walk(child))) for child in element
                   if isinstance(child.tag, str))


def _check_elements(block: etree._Element, hidden: set[etree._Element], pictured: set[etree._Element],
                    where: str) -> tuple[int, int]:
    """Only elements it knows, nothing hidden that holds content, pictures inside the file. How many pictures
    it prints, and how many pictures and drawings are not read."""
    images = unread = 0
    for element in _walk(block):
        if not (_is_ix(element) or etree.QName(element).namespace == XHTML[1:-1]
                and _name(element) in ELEMENTS):
            raise _unknown(f"{where} has a <{_name(element)}> element, which it does not know")
        if element in hidden and not _empty(element, pictured):
            held = _carries(element, pictured) or "an image"
            raise RegisterError("register_hidden",
                                f"{where} hides {held}: a page is not printed by halves")
        if _name(element) == "img":
            printed, shown = _check_image(element, where)
            images, unread = images + printed, unread + shown
    return images, unread


def _printed_text(element: etree._Element) -> Iterator[str]:
    """The text of ``element`` in order."""
    if not isinstance(element.tag, str) or _is_ix(element, "header") or _name(element) == "style":
        return
    breaks = _name(element) in BREAKS
    if breaks:
        yield "\n"
    yield element.text or ""
    for child in element:
        yield from _printed_text(child)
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
    for element in root.iter(XHTML + "script", XHTML + "link", XHTML + "base"):
        raise _unknown(f"the page has a <{_name(element)}> element")
    style_sheet = "".join(s.text or "" for s in root.iter(XHTML + "style")
                          if _printed_media(s.get("media") or "all"))
    hidden, pictured, faulty = _styled(root, style_sheet)
    for element in (root, body):
        if element in faulty:
            raise faulty[element]
    if any(isinstance(c.tag, str) and c.tag not in (XHTML + "head", XHTML + "body") for c in root) or any(
            (c.tail or "").strip() for c in root):
        raise RegisterError("register_text_outside_blocks",
                            "the page has content outside its head and body: it is not printed by halves")
    blocks: list[Block] = []
    for child in body:
        if not isinstance(child.tag, str) or _is_ix(child, "header"):
            continue  # a comment
        if BLOCK_CLASS not in (child.get("class") or "").split():
            if held := _carries(child, pictured):  # the hidden header of the XBRL carries nothing but it
                raise RegisterError("register_text_outside_blocks",
                                    f"the page has {held} outside its page blocks: it is not printed by "
                                    "halves")
            continue
        where = f"block {len(blocks) + 1}"
        if {body, root} & hidden:
            raise RegisterError("register_hidden", f"{where} is hidden: a page is not printed by halves")
        style = child.get("style") or ""
        sides = [side.search(style) for side in SIDES]
        if not all(sides):
            raise RegisterError("register_no_blocks", "a page block does not say its size in points")
        width, height = sides[0][1], sides[1][1]
        text = "".join(_printed_text(child))
        try:
            if child in hidden:
                raise RegisterError("register_hidden", f"{where} is hidden")
            for element in _walk(child):
                if element in faulty:
                    raise faulty[element]
            images, unread = _check_elements(child, hidden, pictured, where)
        except RegisterError as exc:
            blocks.append(Block("", width, height, text, not_read=(exc.code, str(exc))))
            continue
        html = etree.tostring(child, encoding="unicode", method="html", with_tail=False)
        blocks.append(Block(html, width, height, text, images, unread))
    if not blocks:
        raise RegisterError("register_no_blocks",
                            "the page has no page blocks (div.pageView): this helper does not print it")
    if all(block.not_read for block in blocks):
        raise RegisterError(*blocks[0].not_read)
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
            if parts.get("month"):
                month = MONTHS[parts["month"].casefold()]
            else:
                month = SHORT[parts["short"].casefold()] if parts.get("short") else int(parts["m"])
            year = f"20{parts['y']}" if len(parts["y"]) == 2 else parts["y"]
            if day := _day(year, month, parts["d"]):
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
    """Whether ``line`` names the company by its whole name: not as part of a longer one, nor as the group or
    parent of another. ``above``: the line before."""
    wanted, held = _words(name), _words(line)
    form = FORM.search(wanted)  # the legal form is read apart
    wanted = FORM.sub("", wanted)
    for found in re.finditer(rf"(?<!\w){re.escape(wanted)}(?!\w)", held) if wanted else ():
        before = held[:found.start()].strip() or _words(above)
        after = AFTER_NAME.fullmatch(held[found.end():])
        said = after and after["form"]
        if after and not (form and said and SAME_FORM.get(said, said) != SAME_FORM.get(form[1], form[1])):
            if found.start() == 0 and not re.search(r"\b(?:de|del|of|grupo|group)$", before):
                return True
            if found.start() and BEFORE_NAME.fullmatch(before):
                return True
    return False


def _of_another(name: str, lines: list[str]) -> bool:
    """Whether the title or the cover says the report is of a company that is not ``name``."""
    for line in lines:
        if found := COVER_OF.search(_words(line)):
            whose = found[1]
            if not NOT_A_FILER.match(whose) and not _names(name, whose):
                return True
    return False


def _files(root: etree._Element, blocks: list[Block], name: str) -> bool:
    """Whether the company ``name`` is the one the title or the cover names as filing: the first line of the
    cover that names a company names it; with no such line, the title or any line of the cover does."""
    cover = _lines(blocks[0].text)[:COVER_LINES]
    if _of_another(name, [_title(root), *cover]):
        return False
    if blocks[0].not_read:  # a cover that is not read may only deny
        return _names(name, _title(root))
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
    text = "\n".join(block.text for block in blocks if not block.not_read)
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
                        f"{'; '.join(says)}" + ("" if lei else NO_LEI))


def _tagged(element: etree._Element | None) -> date | None:
    return next((day for _, day in _dates((element.text or "").strip() if element is not None else "")), None)


def _tagged_close(root: etree._Element) -> tuple[bool, date | None]:
    """Whether the page tags any period, and the close its tags say: the end of the latest tagged year. A
    period of another length (what happened after the close) says none. With no period at all, the latest
    tagged instant."""
    periods = [(_tagged(p.find(XBRLI + "startDate")), _tagged(p.find(XBRLI + "endDate")))
               for p in root.iter(XBRLI + "period")]
    ends = [(start, end) for start, end in periods if start and end]
    if ends:
        return True, max((end for start, end in ends if (end - start).days + 1 in ANNUAL), default=None)
    instants = [day for e in root.iter(XBRLI + "instant") if (day := _tagged(e))]
    return bool(instants), max(instants, default=None)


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


def _heading_close(text: str, everything: str) -> date | None:
    """The latest closing date in a heading of a statement: the one printed as current, the comparative's
    being earlier. A heading with no date on its line has it on one of the two below. None when there is
    none, or when a column header under a heading has a later date, in ``everything``: the blocks not read
    too."""
    found, columns = [], []
    for lines, window in _headings(text):
        found += _closing_dates(lines[0]) or _closing_dates(window)
        columns += [day for line in lines if _is_dates_alone(line) for _, day in _dates(line)]
    own = max(found, default=None)
    if own is None or any(day > own for day in columns + _later_closes(_lines(everything))):
        return None
    return own


def _words_beside_dates(line: str) -> int:
    for pattern in DATE_FORMS:
        line = pattern.sub(" ", line)
    return len(re.findall(r"[^\W\d_]+", line))


def _later_closes(lines: list[str]) -> list[date]:
    """The dates under the name of a statement that may close a period: the last day of a month, one after
    words that say so, a month with its year or a financial year by its number. A signing date, the date of a
    place and a maturity are none of these."""
    found = []
    for at, line in enumerate(lines):
        named = STATEMENT.search(line)
        if not (named and len(line) <= HEADING_LINE and named.start() <= HEADING_START):
            continue
        for below in lines[at:at + HEADING_AREA]:
            if len(below) > HEADING_LINE or SIGNING.search(below) or MATURITY.search(below):
                continue
            if not TITLE.match(below) and _words_beside_dates(below) > WORDS_OF_A_COLUMN:
                continue  # a sentence: not a heading nor the head of a column
            below = ORDINAL.sub("", below)
            found += [day for start, day in _dates(below)
                      if (day + timedelta(days=1)).day == 1 or CLOSING.search(below[:start])]
            found += _periods(below)
    return found


def _periods(line: str) -> list[date]:
    """What a line says of a period with no day: the end of «junio 2025», and of «ejercicio 2025» its first
    day, which is later than a close of an earlier year only."""
    found = [date(int(m["y"]), 1, 1) for m in FINANCIAL_YEAR.finditer(line)]
    for pattern in DATE_FORMS:
        line = pattern.sub(" | ", line)
    for m in MONTH_YEAR.finditer(line):
        if "," not in line[:m.start()]:  # «Madrid, febrero 2025» is where and when it was signed
            month, year = MONTHS[m["month"].casefold()], int(m["y"])
            found.append(date(year + month // 12, month % 12 + 1, 1) - timedelta(days=1))
    return found


def _closing_dates(heading: str) -> list[date]:
    named = STATEMENT.search(heading)
    return [day for start, day in _dates(heading)
            if CLOSING.search(heading[:start]) and not MATURITY.search(heading[named.start():start])]


def _front(root: etree._Element, blocks: list[Block]) -> list[str]:
    """The title, the first lines of the first page and the headings of the statements."""
    text = "\n".join(block.text for block in blocks if not block.not_read)
    cover = "" if blocks[0].not_read else blocks[0].text
    return [_title(root), *_lines(cover)[:COVER_LINES], *(window for _, window in _headings(text))]


def _check_close(root: etree._Element, blocks: list[Block], close: date) -> None:
    """The close asked is that of the page's own period."""
    tagged, own = _tagged_close(root)
    if tagged and own is None:
        raise RegisterError("register_close_unknown",
                            "the close of a year cannot be told: the tagged periods are not of a year. "
                            f"Asked: {close.isoformat()}")
    if own is None:
        if any(INTERIM.search(line) for line in _front(root, blocks)):
            raise RegisterError("register_close_unknown",
                                "the close of a year cannot be told: the page calls itself "
                                f"an interim report. Asked: {close.isoformat()}")
        own = _heading_close("\n".join(block.text for block in blocks if not block.not_read),
                             "\n".join(block.text for block in blocks))
    if own is None:
        raise RegisterError("register_close_unknown",
                            "the close of the page's own period cannot be told: it has no tagged period, and "
                            "no heading of a statement with a closing date that its columns do not pass. "
                            f"Asked: {close.isoformat()}")
    if own != close:
        raise RegisterError("register_wrong_close",
                            f"the page is of the period closed on {own.isoformat()}, not of the close asked, "
                            f"{close.isoformat()}")


def _dated_title(lines: list[str], at: int) -> bool:
    """Whether the line is the title of a statement with its date: it starts with the statement's name, with a
    capital, and the date is on it or on one of the two lines below, before another statement is named. A line
    of a sentence that wraps is not one."""
    line = lines[at]
    sentence = line.endswith(".") and not LEGAL.search(line[-8:])
    first = next((c for c in line if c.isalpha()), "")
    if not (len(line) <= TITLE_LINE and TITLE.match(line) and first.isupper() and not sentence
            and not NOT_DRAWN_UP.search(line)):
        return False
    if any(_dates(line)):
        return True
    for below in lines[at + 1:at + HEADING_REACH]:
        if STATEMENT.search(below):
            return False
        if any(_dates(below)):
            return _words_beside_dates(below) <= WORDS_OF_A_COLUMN
    return False


def _perimeter(root: etree._Element, blocks: list[Block]) -> str | None:
    """Whose accounts the page says they are, by its tags and by the titles of its statements: the group's,
    the parent's alone, or it cannot be told. In doubt it cannot."""
    said = {MEMBERS.get((e.text or "").strip().rpartition(":")[2])
            for e in root.iter(XBRLDI + "explicitMember") if (e.get("dimension") or "").endswith(AXIS)}
    for block in blocks:
        lines = _lines("" if block.not_read else block.text)
        for at, line in enumerate(lines):
            if not _dated_title(lines, at):
                continue
            if GROUP.search(NOT_CONSOLIDATED.sub(" ", line)):
                said.add("group")
            if SOLO.search(line):
                said.add("solo")
    said.discard(None)
    return said.pop() if len(said) == 1 else None


def _sheets(blocks: list[Block]) -> tuple[str, list[str]]:
    """The ``@page`` rules of the sizes of ``blocks`` and the name of each block's."""
    names: dict[tuple[str, str], str] = {}
    sheets = [names.setdefault((block.width, block.height), f"valor-p{len(names)}") for block in blocks]
    rules = "".join(f"@page {name} {{ size: {w}pt {h}pt; margin: 0 }}" for (w, h), name in names.items())
    return rules, sheets


def _give_back() -> None:
    """Give freed memory back to the system where the C library can: a page of 80 MB leaves hundreds."""
    gc.collect()
    with contextlib.suppress(AttributeError, OSError, TypeError):
        ctypes.CDLL(None).malloc_trim(0)


def _seen(pixels, rect, page) -> bool:
    """Whether anything shows where ``rect`` is: one colour all over is nothing to read. ``pixels``: the page
    drawn at ``SCALE``."""
    box = (rect * SCALE).irect & pixels.irect
    return not box.is_empty and pixels.color_count(clip=box) > 1


def _inside(rect, page) -> bool:
    return (rect.x0 >= -SIZE_TOLERANCE and rect.y0 >= -SIZE_TOLERANCE
            and rect.x1 <= page.width + SIZE_TOLERANCE and rect.y1 <= page.height + SIZE_TOLERANCE)


def _touches(rect, words) -> bool:
    return any(_key(word[4]) and rect.intersects(word[:4]) for word in words)


def _luminance(rgb: bytes) -> float:
    red, green, blue = (c / 3294.6 if c <= 10 else ((c / 255 + 0.055) / 1.055) ** 2.4 for c in rgb[:3])
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def _contrast(pixels, rect) -> float:
    """The contrast between the lightest and the darkest of the colours that fill some part of ``rect``."""
    box = (rect * SCALE).irect & pixels.irect
    if box.is_empty:
        return 1
    colours = sorted((_luminance(colour), n) for colour, n in
                     pixels.color_count(clip=box, colors=True).items())
    least = PARTLY * sum(n for _, n in colours)
    ends = []
    for side in (colours, colours[::-1]):
        counted = 0
        for luminance, n in side:
            counted += n
            if counted >= least:
                ends.append(luminance)
                break
    return (ends[1] + 0.05) / (ends[0] + 0.05)


def _band(box):
    """The band of the letters of a box of text, not the room of the line around them."""
    import pymupdf

    x0, y0, x1, y1 = box
    return pymupdf.Rect(x0, y0 + (y1 - y0) * 0.25, x1, y1 - (y1 - y0) * 0.15)


def _covers(page) -> list:
    """What is painted that hides what was painted before it, with its place in the order of painting: a fill,
    a shade, a picture, and a stroke that is wide or light."""
    import pymupdf

    paths, groups = {}, []  # a group may paint all it holds more faintly: an element with an opacity
    for path in page.get_drawings(extended=True):
        level = path.get("level", 0)
        del groups[sum(1 for at, _ in groups if at < level):]
        if path["type"] == "group":
            groups.append((level, path.get("opacity", 1)))
        elif "seqno" in path:
            alpha = 1
            for _, opacity in groups:
                alpha *= opacity
            for key in ("fill_opacity", "stroke_opacity"):
                if path.get(key) is not None:
                    path[key] *= alpha
            paths[path["seqno"]] = path
    found = []
    for at, (kind, box) in enumerate(page.get_bboxlog()):
        path = paths.get(at)
        rect = pymupdf.Rect(box)
        if kind == "fill-path":
            if path and (path.get("fill_opacity") or 0) < LEAST_ALPHA:
                continue
        elif kind == "stroke-path":
            if not path or (path.get("stroke_opacity") or 0) < LEAST_ALPHA:
                continue
            colour = path.get("color") or (0, 0, 0)
            light = sum(colour) / len(colour) > 0.7 and len(colour) != 4
            if (path.get("width") or 0) <= WIDEST_STROKE / 2 and not light:
                continue  # a thin dark rule: an underline, a struck figure that is still read
        elif kind not in ("fill-image", "fill-shade", "fill-imgmask"):
            continue
        found.append((at, rect))
    return found


def _covered(span, covers) -> bool:
    """Whether something painted after ``span`` lies on one of its letters or digits."""
    import pymupdf

    over = [rect for at, rect in covers if at > span["seqno"] and rect.intersects(span["bbox"])]
    for code, _, _, box in span["chars"] if over else ():
        letter = _band(box)
        for rect in over if chr(code).isalnum() else ():
            common = pymupdf.Rect(letter) & rect
            if common.width > 0.5 and common.height > 0.5:
                return True
    return False


def _letters(text: str) -> Counter:
    return Counter(_key(text))


def _check_printed(doc, page, block: Block, number: int, drawings: list) -> None:
    """Every letter and picture of the block is on its page, and shows; no drawing that paints something
    opaque lies where there is text. ``drawings``: the box of each of those, None when it cannot be told."""
    import pymupdf

    def refuse(what: str):
        raise RegisterError("register_not_printed", f"block {number}: {what}; it is not read")

    flags = pymupdf.TEXT_PRESERVE_LIGATURES | pymupdf.TEXT_PRESERVE_WHITESPACE  # what is off the page too
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), alpha=False)
    words = page.get_text("words", flags=flags)
    printed = " ".join(word[4] for word in words)
    if missing := _letters(block.text) - _letters(printed):
        whole = _key(printed)
        sharing = [line for line in _lines(block.text) if set(_key(line)) & set(missing)]
        lost = next((line for line in sharing if _key(line) not in whole), next(iter(sharing), ""))
        refuse(f"some text did not come out, or is outside the page (in «{lost[:40]}»)")
    images = page.get_image_info(xrefs=True)
    if len(images) < block.images:
        refuse("an image did not come out")
    for box in drawings:
        if _touches(page.rect if box is None else pymupdf.Rect(box), words):
            refuse("a drawing that paints something opaque lies on its text")
    boxes = [(image, pymupdf.Rect(image["bbox"])) for image in images]
    for _, rect in boxes:  # cut at the edge, as a browser does; outside, not drawn
        if not _inside(rect, page.rect) and _touches(rect & page.rect, words):
            refuse("an image that sticks out of the page lies on its text")
    for x0, y0, x1, y1, word, *_ in words:
        if not _key(word):
            continue
        if not _seen(pixels, _band((x0, y0, x1, y1)), page):
            refuse(f"«{word[:40]}» cannot be seen (cut, covered, transparent or of the colour of the paper)")
        if _contrast(pixels, _band((x0, y0, x1, y1))) < LEAST_CONTRAST:
            refuse(f"«{word[:40]}» can hardly be seen (too close to the colour behind it)")
    covers = _covers(page)
    for span in page.get_texttrace():
        text = "".join(chr(c[0]) for c in span["chars"])
        if not _key(text):
            continue
        if _covered(span, covers):
            refuse(f"«{text[:40]}» is covered by something painted over it")
        if span["size"] < LEAST_SIZE:
            refuse(f"«{text[:40]}» can hardly be seen (too small)")
    for image, rect in boxes:
        if _inside(rect, page.rect) and not _seen(pixels, rect, page) and (
                not image["xref"] or pymupdf.Pixmap(doc, image["xref"]).color_count() > 1):
            refuse("an image cannot be seen")


def _boxes(box, turned: bool = False) -> Iterator[tuple | None]:
    """Where each marked drawing of a laid out page is, in points; None if a transformation or a fit of its
    picture may put it elsewhere."""
    style = getattr(box, "style", None)
    turned = turned or bool(style and style["transform"])
    element = getattr(box, "element", None)
    if element is not None and element.get(DRAWN) and getattr(box, "element_tag", "") == "img":
        if turned or style["object_fit"] not in ("fill", "contain"):
            yield None
        else:
            x, y = box.content_box_x(), box.content_box_y()
            yield tuple(v * POINTS for v in (x, y, x + box.width, y + box.height))
    for child in getattr(box, "children", ()):
        yield from _boxes(child, turned)


def _not_read_page(doc, at: int, number: int, block: Block) -> None:
    """The page of a block that is not read, at its size: it says so and nothing of the block."""
    page = doc.new_page(at, width=float(block.width), height=float(block.height))
    page.insert_text((36, 48), f"Bloque {number} no leído.", fontsize=11)
    page.insert_text((36, 64), "Ninguna cifra se toma de esta página.", fontsize=11)


@contextlib.contextmanager
def _undated() -> Iterator[None]:
    """No time of day in the fonts written, so that the same page printed twice gives the same bytes."""
    before = os.environ.get("SOURCE_DATE_EPOCH")
    os.environ["SOURCE_DATE_EPOCH"] = "0"
    try:
        yield
    finally:
        if before is None:
            del os.environ["SOURCE_DATE_EPOCH"]
        else:
            os.environ["SOURCE_DATE_EPOCH"] = before


def _not_printed_page(doc, at: int, number: int, block: Block) -> None:
    page = doc.new_page(at, width=float(block.width), height=float(block.height))
    page.insert_text((36, 48), NOT_PRINTED.format(number), fontsize=11)


def _print(style: str, blocks: list[Block], chunk: int,
           only: frozenset[int] | None = None) -> tuple[bytes, dict[int, tuple[str, str]]]:
    """One PDF page per block, in order, and the blocks that are not read, by their number. Laid out ``chunk``
    blocks at a time and joined. With ``only``, the other blocks are pages that say they are not printed."""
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

    def laid_out(numbers: list[int]):
        html = ("<!DOCTYPE html><html><head><meta charset='utf-8'></head><body>"
                + "".join(f'<div class="valor-sheet" style="page:{sheets[n - 1]}">{blocks[n - 1].html}</div>'
                          for n in numbers) + "</body></html>")
        return HTML(string=html, url_fetcher=fetcher).render(stylesheets=css, font_config=fonts)

    asked = only if only is not None else range(1, len(blocks) + 1)
    not_read = {n: block.not_read for n, block in enumerate(blocks, start=1) if block.not_read and n in asked}
    out = pymupdf.open()

    def take(numbers: list[int], document) -> None:
        drawings = [list(_boxes(page._page_box)) for page in document.pages]
        with _undated(), pymupdf.open(stream=document.write_pdf(), filetype="pdf") as pages:
            for at, number in enumerate(numbers):
                page, block = pages[at], blocks[number - 1]
                try:
                    if (abs(page.rect.width - float(block.width)) > SIZE_TOLERANCE
                            or abs(page.rect.height - float(block.height)) > SIZE_TOLERANCE):
                        raise RegisterError("register_page_size", f"block {number} printed at another size "
                                            "than its own: the style of the page changes it")
                    _check_printed(pages, page, block, number, drawings[at])
                except RegisterError as exc:
                    not_read[number] = (exc.code, str(exc))
                    pages.delete_page(at)
                    _not_read_page(pages, at, number, block)
            out.insert_pdf(pages)

    for start in range(1, len(blocks) + 1, chunk):
        span = range(start, min(start + chunk, len(blocks) + 1))
        wanted = [n for n in span if n in asked and n not in not_read]
        document = laid_out(wanted) if wanted else None
        if document is not None and len(wanted) == len(span) == len(document.pages):
            take(wanted, document)
            continue
        for number in span:  # one by one: a page is put where its block is
            if number not in asked:
                _not_printed_page(out, -1, number, blocks[number - 1])
                continue
            alone = None if number in not_read else laid_out([number])
            if alone is not None and len(alone.pages) == 1:
                take([number], alone)
                continue
            if alone is not None:
                not_read[number] = ("register_page_count",
                                    f"block {number} printed as {len(alone.pages)} pages")
            _not_read_page(out, -1, number, blocks[number - 1])
    if len(not_read) == len(asked):
        raise RegisterError(*not_read[min(not_read)])
    out.set_metadata({"keywords": MARK})
    return out.tobytes(garbage=4, deflate=True, no_new_id=True), not_read


def print_blocks(style: str, blocks: list[Block], *, chunk: int = CHUNK) -> bytes:
    """One PDF page per block, in order; the page of a block not read only says so."""
    return _print(style, blocks, chunk)[0]


def _unquoted(reason: str) -> str:
    """``reason`` without what it quotes of the block: nothing is quoted from a block not read."""
    return re.sub(r" ?\(?«[^»]*»\)?", "", reason)


def _register_address(address: str) -> str:
    """``address``, refused unless it is an https address of a listed register: the page is recorded as the
    register's, so a file is no way round it. The host is compared whole, as ``httpx`` reads it to ask."""
    try:
        url = check_url(address)
        parsed = httpx.URL(url)
    except SnapshotError as exc:
        raise RegisterError("register_address", f"{exc.code}: {exc}") from None
    except (httpx.InvalidURL, ValueError):
        raise RegisterError("register_address", "the address cannot be read") from None
    host = parsed.host.rstrip(".")
    if parsed.scheme != "https" or not any(host == one or host.endswith(f".{one}") for one in REGISTERS):
        raise RegisterError("register_address",
                            f"a page is taken only from an https address of {', '.join(REGISTERS)}")
    return url


def print_page(address: str, file: str | None, *, close: date, lei: str | None = None,
               name: str | None = None, tax_id: str | None = None, offline: bool = False,
               transport: httpx.BaseTransport | None = None, only: Collection[int] | None = None) -> Printed:
    """The page at ``address`` (or saved in ``file``) printed to a PDF, if the company with ``lei`` (bare) or
    ``name`` and ``tax_id`` files it (``_check_company``) and ``close`` closes its own period. Nothing is
    written to disk. ``only``: the blocks to print, by number; the PDF has a page for every block all the
    same, so that its pages stay the numbers of the blocks."""
    url = _register_address(address)
    raw, served = _get(url, file, offline, transport)  # redirections: over https, to the same host only
    _register_address(served)
    root, style, blocks = _read(raw)
    _check_company(root, blocks, lei, name, tax_id)
    _check_close(root, blocks, close)
    if only is not None:
        only = frozenset(only)
        if not only or not only <= set(range(1, len(blocks) + 1)):
            raise RegisterError("register_no_blocks",
                                f"the blocks asked are not all among its {len(blocks)}")
        # nor their pictures are held while the others are printed
        blocks = [block if n in only else replace(block, html="") for n, block in enumerate(blocks, start=1)]
    perimeter = _perimeter(root, blocks)
    del root, raw  # the tree of a page of 80 MB is not held while it is printed
    _give_back()
    pdf, not_read = _print(style, blocks, CHUNK, only)
    return Printed(pdf, len(blocks), served, perimeter,
                   not_read=tuple((n, code, _unquoted(why)) for n, (code, why) in sorted(not_read.items())),
                   unread=tuple((n, block.unread) for n, block in enumerate(blocks, start=1)
                                if block.unread and n not in not_read and (only is None or n in only)))


def _searched(text: str) -> str:
    """``text`` as the words to look in: a figure is one word, with or without its separators."""
    return _words(re.sub(r"(?<=\d)[.,](?=\d)", "", text))


def _context(text: str, wanted: list[str]) -> str:
    """A line of the block that holds the first of the words, or the lines they run across, cut around
    them."""
    lines = _lines(text)
    for size in (1, 2, len(lines)):
        for at in range(len(lines)):
            line = " ".join(lines[at:at + size])
            if wanted[0] in f" {_searched(line)} ":
                first = re.search(re.escape(wanted[0].split()[0][:3]), line, re.I)
                start = max(0, (first.start() if first else 0) - CONTEXT // 2)
                return line[start:start + CONTEXT].strip()
    return ""


def find_blocks(address: str, file: str | None, words: Collection[str], *, offline: bool = False,
                transport: httpx.BaseTransport | None = None) -> Found:
    """The blocks that hold every one of ``words`` (each a word or words as they follow each other), without
    case or accents, with a line of each. No PDF is made."""
    wanted = [f" {plain} " for plain in map(_searched, words) if plain]
    if not wanted or len(wanted) < len(words):
        raise RegisterError("register_no_words", "say the words to look for")
    url = _register_address(address)
    raw, served = _get(url, file, offline, transport)
    _register_address(served)
    _, _, blocks = _read(raw)
    held = [(n, block.text) for n, block in enumerate(blocks, start=1) if not block.not_read
            and all(one in f" {_searched(block.text)} " for one in wanted)]
    return Found(len(blocks), tuple((n, _context(text, wanted)) for n, text in held),
                 tuple(n for n, block in enumerate(blocks, start=1) if block.not_read))
