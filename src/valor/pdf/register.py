"""A report that a register publishes as one tagged web page (the CNMV's), printed to a PDF so that it can be
read and cited by page: one PDF page for each page block of the web page, at the size of the block.

Some groups publish their audited accounts on sites that refuse us, and the register gives the same accounts
as one XHTML file. Its pages are ``div.pageView`` blocks with their own size in points. A page is taken
only if the company asked is the one that files it and the close asked is that of its own period, not of a
comparative.

The reader does not guess. It takes a page made of the few things it knows (``ELEMENTS``, pictures and fonts
inside the file, rules that hold for every medium) with nothing hidden in it, and it looks at the PDF that
comes out: every letter and picture of a block is on its page, and can be seen. Anything else refuses the
page, with the reason and the place. So the text the checks read is the text that is printed. Nothing is
fetched while printing."""

from __future__ import annotations

import base64
import binascii
import hashlib
import os
import re
import unicodedata
import uuid
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass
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
STROKED = frozenset(("style", "fill", "stroke", "stroke-width"))
# what a drawing of lines may hold, element by element. No ``viewBox`` nor ``transform``: either would
# make a thin line wide enough to cover a figure
SVG_ATTRIBUTES = {"svg": {"style", "width", "height", "preserveAspectRatio", "version"},
                  "image": {"x", "y", "width", "height", "preserveAspectRatio", "href", XLINK + "href"},
                  "path": STROKED | {"d"}, "line": STROKED | {"x1", "y1", "x2", "y2"},
                  "rect": STROKED | {"x", "y", "width", "height"}}
SVG_STYLE = frozenset(("fill", "stroke", "stroke-width", "pointer-events"))
STROKE_WIDTH = re.compile(r"(\d+(?:\.\d+)?)(?:pt|px)?")
WIDEST_STROKE = 4  # points: a rule of a table is one or two
SVG_LEVELS = 2  # a drawing and the one it shows
SIGNATURES = (b"\x89PNG", b"\xff\xd8\xff", b"GIF8")
SIDES = tuple(re.compile(rf"(?<![-\w]){side}:\s*(\d+(?:\.\d+)?)pt") for side in ("width", "height"))
CHUNK = 20  # blocks laid out at a time: a whole report at once does not fit in memory
MAX_PAGE_BYTES = 150_000_000  # a tagged annual report carries its fonts and pictures: Unicaja's is 81 MB
MAX_DEPTH = 100  # elements inside elements: a real page has a few dozen, and printing recurses on each
SIZE_TOLERANCE = 1  # points between a block and its page
SCALE = 2  # pixels to a point when a page is looked at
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
    rf"(?P<d>\d{{1,2}})\s*de\s*(?P<month>{_MONTH})\s*del?\s*(?P<y>2\.?\d{{3}})(?!\d)",
    rf"(?P<d>\d{{1,2}})\s*(?P<month>{_MONTH}),?\s*(?P<y>20\d\d)(?!\d)",
    rf"(?P<month>{_MONTH})\s*(?P<d>\d{{1,2}}),\s*(?P<y>20\d\d)(?!\d)",
    r"(?<!\d)(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>20\d\d)(?!\d)",
    r"(?<![\d.,/-])(?P<d>\d{1,2})(?P<sep>[/.-])(?P<m>\d{1,2})(?P=sep)(?P<y>\d\d)(?![\d/-]|[.,]\d)",
    rf"(?<!\d)(?P<d>\d{{1,2}})[\s.-]*(?:de\s+)?(?<![^\W\d_])(?P<short>{_SHORT})(?![^\W\d_])\.?[\s.-]*"
    r"(?:de\s+)?(?P<y>(?:20)?\d\d)(?![\d/]|[.,]\d)",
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
AFTER_NAME = re.compile(
    r"(?: (?:sa|sau|sl|slu|plc|nv))?"
    r"(?: (?:y (?:sus )?(?:sociedades|entidades) (?:dependientes|filiales)|and (?:its )?subsidiaries))?"
    r"(?: (?:\d+|[a-z] ?\d{8}|nif|cif|lei|informe|cuentas|memoria|annual|consolidated)(?: .*)?)?")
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


class RegisterError(Exception):
    """``code`` is ``register_address``, ``register_not_a_page``, ``register_no_blocks``,
    ``register_text_outside_blocks``, ``register_not_understood``, ``register_hidden``,
    ``register_not_printed``, ``register_too_deep``, ``register_page_count``, ``register_page_size``,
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
    images: int = 0  # the pictures it prints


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


def _rules(rules: list) -> Iterator:
    """The style rules of a sheet. A rule that does not hold for every medium, or that brings in something
    from outside, is not understood."""
    for rule in rules:
        if rule.type == "qualified-rule":
            yield rule
        elif rule.type == "at-rule":
            keyword, prelude = rule.lower_at_keyword, tinycss2.serialize(rule.prelude).strip()
            if keyword == "media":
                inside = tinycss2.parse_rule_list(rule.content or [], skip_comments=True,
                                                  skip_whitespace=True)
                if inside and prelude.lower() != "all":
                    raise _unknown(f"the style has a rule only for «{prelude[:60]}»: screen and print would "
                                   "not show the same")
                yield from _rules(inside)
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


def _styled(root: etree._Element, style: str) -> tuple[set[etree._Element], set[etree._Element]]:
    """The elements the stylesheet or their own attributes hide, and those the stylesheet puts a picture on.
    The whole stylesheet is checked."""
    matcher = cssselect2.Matcher()
    for rule in _rules(tinycss2.parse_stylesheet(style, skip_comments=True, skip_whitespace=True)):
        declared = _check_declarations(rule.content, "the style")
        hides = bool(declared & HIDES)
        draws = ("background", "url") in declared
        if not (hides or draws):
            continue
        try:
            selectors = cssselect2.compile_selector_list(rule.prelude)
        except cssselect2.SelectorError:
            continue  # a selector the printer cannot read hides nothing there either
        for selector in selectors:
            if selector.pseudo_element is None:
                matcher.add_selector(selector, (hides, draws))
    found, pictured = set(), set()
    for wrapper in cssselect2.ElementWrapper.from_xml_root(root).iter_subtree():
        element = wrapper.etree_element
        own = element.get("style")
        matched = [match[-1] for match in matcher.match(wrapper)]
        if (any(hides for hides, _ in matched) or element.get("hidden") is not None
                or own and MATTERS.search(own)
                and _check_declarations(own, "a style attribute") & HIDES):
            found.add(element)
        if any(draws for _, draws in matched):
            pictured.add(element)
    return found, pictured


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


def _strokes(element: etree._Element) -> bool:
    """Whether a shape is a thin line and nothing else: no fill, and a stroke. What its ``style`` says wins
    over its attributes."""
    said = {name: element.get(name) for name in ("fill", "stroke", "stroke-width") if element.get(name)}
    for d in tinycss2.parse_declaration_list(element.get("style") or "", skip_comments=True,
                                             skip_whitespace=True):
        if d.type != "declaration" or d.lower_name not in SVG_STYLE:
            return False
        said[d.lower_name] = tinycss2.serialize(d.value).strip()
    said = {name: value.strip().lower() for name, value in said.items()}
    width = STROKE_WIDTH.fullmatch(said.get("stroke-width", "1"))
    return (said.get("fill") in ("none", "transparent") and said.get("stroke", "none") != "none"
            and "url(" not in said["stroke"] and width is not None and float(width[1]) <= WIDEST_STROKE)


def _only_lines(raw: bytes, level: int = 1) -> bool:
    """Whether the SVG is a drawing of lines: ``svg``, at most one ``image`` of another such drawing, and
    shapes that are only their stroke. No text, style sheet, script, link outside, or anything else."""
    parser = etree.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    try:
        root = etree.fromstring(raw, parser)
    except (etree.XMLSyntaxError, ValueError):
        return False
    if root.getroottree().docinfo.doctype or root.getprevious() is not None or root.getnext() is not None:
        return False  # a declaration of entities or a processing instruction
    if root.tag != f"{{{SVG}}}svg" or any((e.text or "").strip() or (e.tail or "").strip()
                                          for e in root.iter()):
        return False
    images = 0
    for element in root.iter():
        if not isinstance(element.tag, str):
            return False  # a comment or an instruction: none is needed to draw a line
        tag = etree.QName(element)
        name = tag.localname
        if (tag.namespace != SVG or name not in SVG_ATTRIBUTES or (name == "svg") != (element is root)
                or not set(element.attrib) <= SVG_ATTRIBUTES[name]):
            return False
        if name == "svg" and element.get("style", "").replace(" ", "") not in ("", "pointer-events:none"):
            return False
        if name == "image":
            images += 1
            inner = element.get("href") or element.get(XLINK + "href") or ""
            if images > 1 or level >= SVG_LEVELS or not _only_lines(_decoded(inner, DRAWING), level + 1):
                return False
        if name in ("path", "line", "rect") and (len(element) or not _strokes(element)):
            return False
    return True


def _check_image(element: etree._Element, where: str) -> bool:
    """Whether the picture is one that prints as such in the PDF: a drawing of lines prints as lines."""
    source = element.get("src") or ""
    if element.get("srcset") is not None:
        raise _unknown(f"{where} has an image with srcset, which may be one from outside")
    if DRAWING.match(source):
        if not _only_lines(_decoded(source, DRAWING)):
            raise _unknown(f"{where} has a drawing that is not only thin lines with no fill")
        return False
    if not _decoded(source, IMAGE).startswith(SIGNATURES):
        raise _unknown(f"{where} has an image that is not inside the file as a PNG, JPEG, GIF or a drawing "
                       f"of lines («{source[:40]}»)")
    return True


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
                    where: str) -> int:
    """Only elements it knows, nothing hidden that holds content, pictures inside the file. How many
    pictures."""
    images = 0
    for element in _walk(block):
        if not (_is_ix(element) or etree.QName(element).namespace == XHTML[1:-1]
                and _name(element) in ELEMENTS):
            raise _unknown(f"{where} has a <{_name(element)}> element, which it does not know")
        if element in hidden and not _empty(element, pictured):
            held = _carries(element, pictured) or "an image"
            raise RegisterError("register_hidden",
                                f"{where} hides {held}: a page is not printed by halves")
        if _name(element) == "img":
            images += _check_image(element, where)
    return images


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
    if any((s.get("media") or "all").strip().lower() != "all" for s in root.iter(XHTML + "style")):
        raise _unknown("a style of the page is only for some medium")
    style_sheet = "".join(s.text or "" for s in root.iter(XHTML + "style"))
    hidden, pictured = _styled(root, style_sheet)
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
        if {child, body, root} & hidden:
            raise RegisterError("register_hidden", f"{where} is hidden: a page is not printed by halves")
        images = _check_elements(child, hidden, pictured, where)
        style = child.get("style") or ""
        sides = [side.search(style) for side in SIDES]
        if not all(sides):
            raise RegisterError("register_no_blocks", "a page block does not say its size in points")
        html = etree.tostring(child, encoding="unicode", method="html", with_tail=False)
        blocks.append(Block(html, sides[0][1], sides[1][1], "".join(_printed_text(child)), images))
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
    wanted = re.sub(r" (?:sa|sau|sl|slu|plc|nv)$", "", wanted)  # the legal form is read apart
    for found in re.finditer(rf"(?<!\w){re.escape(wanted)}(?!\w)", held) if wanted else ():
        before = held[:found.start()].strip() or _words(above)
        if AFTER_NAME.fullmatch(held[found.end():]):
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


def _heading_close(text: str) -> date | None:
    """The latest closing date in a heading of a statement: the one printed as current, the comparative's
    being earlier. A heading with no date on its line has it on one of the two below. None when there is
    none, or when a column header under a heading has a later date."""
    found, columns = [], []
    for lines, window in _headings(text):
        found += _closing_dates(lines[0]) or _closing_dates(window)
        columns += [day for line in lines if _is_dates_alone(line) for _, day in _dates(line)]
    own = max(found, default=None)
    if own is None or any(day > own for day in columns + _later_closes(_lines(text))):
        return None
    return own


def _words_beside_dates(line: str) -> int:
    for pattern in DATE_FORMS:
        line = pattern.sub(" ", line)
    return len(re.findall(r"[^\W\d_]+", line))


def _later_closes(lines: list[str]) -> list[date]:
    """The dates under the name of a statement that may close a period: the last day of a month, or one after
    words that say so. A signing date and a maturity are neither."""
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
            found += [day for start, day in _dates(below)
                      if (day + timedelta(days=1)).day == 1 or CLOSING.search(below[:start])]
    return found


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
    """Whose accounts the page says they are, by its tags and by the titles of its statements: the group's,
    the parent's alone, or it cannot be told. In doubt it cannot."""
    said = {MEMBERS.get((e.text or "").strip().rpartition(":")[2])
            for e in root.iter(XBRLDI + "explicitMember") if (e.get("dimension") or "").endswith(AXIS)}
    for block in blocks:
        for line in _lines(block.text):
            sentence = line.endswith(".") and not LEGAL.search(line[-8:])
            if (len(line) <= TITLE_LINE and TITLE.match(line) and not sentence
                    and not NOT_DRAWN_UP.search(line)):
                if GROUP.search(NOT_CONSOLIDATED.sub(" ", line)):
                    said.add("group")
                if SOLO.search(line):
                    said.add("solo")
    said.discard(None)
    return said.pop() if len(said) == 1 else None


def _sheets(blocks: list[Block]) -> tuple[str, list[str]]:
    """The ``@page`` rules of the sizes of ``blocks`` and each block wrapped in a sheet of its size."""
    names: dict[tuple[str, str], str] = {}
    sheets = []
    for block in blocks:
        name = names.setdefault((block.width, block.height), f"valor-p{len(names)}")
        sheets.append(f'<div class="valor-sheet" style="page:{name}">{block.html}</div>')
    rules = "".join(f"@page {name} {{ size: {w}pt {h}pt; margin: 0 }}" for (w, h), name in names.items())
    return rules, sheets


def _seen(pixels, rect, page) -> bool:
    """Whether anything shows where ``rect`` is: one colour all over is nothing to read. ``pixels``: the page
    drawn at ``SCALE``."""
    box = (rect * SCALE).irect & pixels.irect
    return not box.is_empty and pixels.color_count(clip=box) > 1


def _inside(rect, page) -> bool:
    return (rect.x0 >= -SIZE_TOLERANCE and rect.y0 >= -SIZE_TOLERANCE
            and rect.x1 <= page.width + SIZE_TOLERANCE and rect.y1 <= page.height + SIZE_TOLERANCE)


def _letters(text: str) -> Counter:
    return Counter(_key(text))


def _check_printed(doc, page, block: Block, number: int) -> None:
    """Every letter and picture of the block is on its page, and shows."""
    import pymupdf

    def refuse(what: str):
        raise RegisterError("register_not_printed",
                            f"block {number}: {what}; the page would be read by halves and is not printed")

    flags = pymupdf.TEXT_PRESERVE_LIGATURES | pymupdf.TEXT_PRESERVE_WHITESPACE  # what is off the page too
    pixels = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), alpha=False)
    words = page.get_text("words", flags=flags)
    printed = " ".join(word[4] for word in words)
    if missing := _letters(block.text) - _letters(printed):
        whole = _key(printed)
        sharing = [line for line in _lines(block.text) if set(_key(line)) & set(missing)]
        lost = next((line for line in sharing if _key(line) not in whole), next(iter(sharing), ""))
        refuse(f"some text did not come out, or is outside the page (in «{lost[:40]}»)")
    for x0, y0, x1, y1, word, *_ in words:
        if not _key(word):
            continue
        height = y1 - y0  # the band of the letters, not the room of the line around them
        middle = pymupdf.Rect(x0, y0 + height * 0.25, x1, y1 - height * 0.15)
        if not _seen(pixels, middle, page):
            refuse(f"«{word[:40]}» cannot be seen (cut, covered, transparent or of the colour of the paper)")
    images = page.get_image_info(xrefs=True)
    if len(images) < block.images:
        refuse("an image did not come out")
    for image in images:
        rect = pymupdf.Rect(image["bbox"])
        if not _inside(rect, page.rect):
            refuse("an image is outside the page")
        if not _seen(pixels, rect, page) and (not image["xref"]
                                              or pymupdf.Pixmap(doc, image["xref"]).color_count() > 1):
            refuse("an image cannot be seen")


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
            for number, (page, block) in enumerate(zip(pages, blocks[start:start + chunk], strict=True),
                                                   start=start + 1):
                if (abs(page.rect.width - float(block.width)) > SIZE_TOLERANCE
                        or abs(page.rect.height - float(block.height)) > SIZE_TOLERANCE):
                    raise RegisterError("register_page_size",
                                        "a page printed at another size than its block: the style of the "
                                        "page changes it")
                _check_printed(pages, page, block, number)
            out.insert_pdf(pages)
    out.set_metadata({"keywords": MARK})
    return out.tobytes(garbage=4, deflate=True)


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
               transport: httpx.BaseTransport | None = None) -> Printed:
    """The page at ``address`` (or saved in ``file``) printed to a PDF, if the company with ``lei`` (bare) or
    ``name`` and ``tax_id`` files it (``_check_company``) and ``close`` closes its own period. Nothing is
    written to disk."""
    url = _register_address(address)
    raw, served = _get(url, file, offline, transport)  # redirections: over https, to the same host only
    _register_address(served)
    root, style, blocks = _read(raw)
    _check_company(root, blocks, lei, name, tax_id)
    _check_close(root, blocks, close)
    return Printed(print_blocks(style, blocks), len(blocks), served, _perimeter(root, blocks))
