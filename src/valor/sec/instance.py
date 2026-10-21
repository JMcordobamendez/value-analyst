"""Company-extension facts from a filing's inline XBRL.

``companyfacts`` only carries the standard taxonomies, so a line a company tagged with its own
concept would look merely absent. This reads the filing's primary document (inline XBRL)
and returns the numeric, non-dimensional facts that use a company namespace.

Three outcomes, never blurred together:

* the document holds no inline XBRL at all: ``([], False)``;
* it holds inline XBRL that cannot be read completely (too large, truncated, over libxml2's
  limits, malformed): ``UnscannableDocument`` with the reason - a partial list is never returned
  as if it were complete;
* it is read, but some facts could not be: those are listed in ``InlineScan.unread`` with the
  concept and the reason; the reader never guesses a number.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, localcontext

from lxml import etree

from valor.sec.facts import STANDARD_NAMESPACE_ROOTS, STANDARD_PREFIXES, RawFact
from valor.text_encoding import bom_codec

IX_NAMESPACES = ("http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL")
XBRLI = "http://www.xbrl.org/2003/instance"
ISO4217 = "http://www.xbrl.org/2003/iso4217"
XSI_NIL = "{http://www.w3.org/2001/XMLSchema-instance}nil"
# Memory cost: lxml holds the whole tree, roughly 10-15x the document (about 1.6 GB for a
# 100 MB document of 700 000 facts, measured), so 200 MB can need 3 GB or more. Real primary
# documents are a few MB; on a small machine lower this.
MAX_DOCUMENT_BYTES = 200_000_000
MAX_SCALE = 30

_ZERO_FORMATS = frozenset({"zerodash", "fixedzero"})
_WORD_FORMATS = frozenset({"numwordsen"})
_NS_MARK = re.compile(b"|".join(re.escape(ns.encode()) for ns in IX_NAMESPACES))


class UnscannableDocument(ValueError):
    """The document has inline XBRL but cannot be read completely; ``reason`` says why."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


@dataclass(frozen=True)
class UnreadFact:
    concept: str
    reason: str  # a short code, optionally ``code:detail``


@dataclass(frozen=True)
class InlineScan:
    facts: list[RawFact]
    has_inline: bool
    unread: list[UnreadFact] = field(default_factory=list)


class _Unread(Exception):
    pass


def _q(ns: str, name: str) -> str:
    return f"{{{ns}}}{name}"


def _measure(el: etree._Element) -> str:
    text = (el.text or "").strip()
    prefix, _, local = text.rpartition(":")
    ns = el.nsmap.get(prefix) if prefix else None
    if ns is None and prefix in ("xbrli", "iso4217"):
        return local  # the prefix is not declared in the document: trust the conventional one
    return local if ns in (XBRLI, ISO4217) else text


def _units(root: etree._Element) -> dict[str, str]:
    """Unit id -> "USD", "shares", "USD/shares"...; ``_BAD`` for a repeated id or odd shape."""
    units: dict[str, str] = {}
    for unit in root.iter(_q(XBRLI, "unit")):
        uid = unit.get("id", "")
        shape = _unit_shape(unit)
        units[uid] = _BAD if uid in units or shape is None else shape
    return units


def _unit_shape(unit: etree._Element) -> str | None:
    measure, divide = _q(XBRLI, "measure"), unit.find(_q(XBRLI, "divide"))
    if divide is None:
        found = unit.findall(measure)
        return _measure(found[0]) if len(found) == 1 else None
    num = divide.findall(f"{_q(XBRLI, 'unitNumerator')}/{measure}")
    den = divide.findall(f"{_q(XBRLI, 'unitDenominator')}/{measure}")
    return f"{_measure(num[0])}/{_measure(den[0])}" if len(num) == len(den) == 1 else None


_DIMENSIONAL = "dimensional"
_BAD = "bad"


def _contexts(root: etree._Element) -> dict[str, tuple[date | None, date] | str]:
    """Context id -> (start or None, end); ``_DIMENSIONAL`` or ``_BAD`` for the unusable ones."""
    out: dict[str, tuple[date | None, date] | str] = {}
    for ctx in root.iter(_q(XBRLI, "context")):
        cid = ctx.get("id", "")
        if cid in out:  # a repeated id: which one a fact means is unknowable
            out[cid] = _BAD
            continue
        if (ctx.find(f".//{_q(XBRLI, 'segment')}") is not None
                or ctx.find(f".//{_q(XBRLI, 'scenario')}") is not None):
            out[cid] = _DIMENSIONAL  # not a line of the consolidated statements
            continue
        period = ctx.find(_q(XBRLI, "period"))
        try:
            if period is None:
                raise ValueError("no period")
            instant = period.find(_q(XBRLI, "instant"))
            if instant is not None:
                out[cid] = (None, date.fromisoformat((instant.text or "").strip()))
                continue
            s, e = period.find(_q(XBRLI, "startDate")), period.find(_q(XBRLI, "endDate"))
            if s is None or e is None:
                raise ValueError("no dates")
            out[cid] = (date.fromisoformat((s.text or "").strip()),
                        date.fromisoformat((e.text or "").strip()))
        except ValueError:
            out[cid] = _BAD
    return out


def _scale(text: str | None) -> int:
    text = (text or "0").strip() or "0"
    if not re.fullmatch(r"-?[0-9]{1,6}", text) or abs(int(text)) > MAX_SCALE:
        raise _Unread("bad_scale")
    return int(text)


# format -> (thousands separator or None, decimal separator); the ixt names without "-"
_FORMATS = {
    "": (None, "."), "numdotdecimal": (",", "."), "numcommadot": (",", "."),
    "numspacedot": (" ", "."), "numcommadecimal": (".", ","), "numdotcomma": (".", ","),
    "numspacecomma": (" ", ","),
}
_EMPTY = ("", "-", "\u2014", "\u2013")
_ZERO_TEXT = re.compile("[-\u2014\u2013]*|0+(?:[.,]0+)?")
_GROUPS: dict[tuple[str | None, str], re.Pattern[str]] = {}


def _shape(group: str | None, decimal: str) -> re.Pattern[str]:
    """ASCII digits only, thousands groups of exactly three after a first group of 1-3."""
    if (group, decimal) not in _GROUPS:
        whole = rf"[0-9]{{1,3}}(?:{re.escape(group)}[0-9]{{3}})*|[0-9]+" if group else "[0-9]+"
        frac = rf"{re.escape(decimal)}[0-9]+"
        _GROUPS[(group, decimal)] = re.compile(rf"(?:{whole})(?:{frac})?|{frac}")
    return _GROUPS[(group, decimal)]


# Registry 4 (the hyphenated names): the lexical pattern is ``[, \u00a0 0-9]*(\.[ \u00a0 0-9]+)?``
# (``.`` and ``,`` swapped for the comma-decimal one); the value is the text without separators.
# The unhyphenated ixt v3 names follow their own patterns (``_V3``); the rest go through ``_FORMATS``.
_LAX = {
    "num-dot-decimal": re.compile("[, \u00a00-9]*(?:\\.[ \u00a00-9]+)?", re.ASCII),
    "num-comma-decimal": re.compile("[. \u00a00-9]*(?:,[ \u00a00-9]+)?", re.ASCII),
}
# ixt v3 (REC 2015-02-26): thousands separators are optional per group, groups of three enforced.
_SEP_DOT, _SEP_COMMA = "[, \u00a0]", "[. \u00a0]"
_V3 = {
    "numdotdecimal": (re.compile(
        rf"[0-9]{{1,3}}(?:{_SEP_DOT}?[0-9]{{3}})*(?:\.[0-9]+)?", re.ASCII), ".", _SEP_DOT),
    "numcommadecimal": (re.compile(
        rf"[0-9]{{1,3}}(?:{_SEP_COMMA}?[0-9]{{3}})*(?:,[0-9]+)?", re.ASCII), ",", _SEP_COMMA),
    "numdotdecimalin": (re.compile(
        rf"[0-9]{{1,3}}|(?:[0-9]{{1,2}}{_SEP_DOT})?(?:[0-9]{{2}}{_SEP_DOT})*[0-9]{{3}}"
        r"(?:\.[0-9]+)?|[0-9]+(?:\.[0-9]+)?", re.ASCII), ".", _SEP_DOT),
}
_LAX_VALUE = re.compile(r"(?=[0-9]|\.[0-9])[0-9]*(?:\.[0-9]+)?", re.ASCII)


def _number(raw: str, fmt: str, scale: int, negative: bool) -> Decimal:
    name = fmt.split(":")[-1].lower()
    key = name.replace("-", "")
    text = raw.replace("\u200b", "").strip()
    squeezed = "".join(text.split())
    if key in _ZERO_FORMATS:  # the transform ignores the text; we still refuse a text that is not zero
        if not _ZERO_TEXT.fullmatch(squeezed):
            raise _Unread("bad_zero")
        value = Decimal(0)
    else:
        if key in _WORD_FORMATS:
            raise _Unread("words_format")
        if key not in _FORMATS and name not in _V3:
            raise _Unread(f"unknown_format:{fmt}")
        if squeezed in _EMPTY:
            raise _Unread("empty_value")
        group, decimal = _FORMATS.get(key, (None, "."))
        if name in _V3:
            shape, decimal, seps = _V3[name]
            if not shape.fullmatch(text):
                raise _Unread("bad_number")
            value = Decimal(re.sub(seps, "", text).replace(decimal, "."))
        elif name in _LAX:
            if not _LAX[name].fullmatch(text):
                raise _Unread("bad_number")
            digits = re.sub("[, \u00a0]" if decimal == "." else "[. \u00a0]", "", text)
            if not _LAX_VALUE.fullmatch(digits.replace(decimal, ".")):
                raise _Unread("bad_number")
            value = Decimal(digits.replace(decimal, "."))
        else:
            if group == " ":  # NBSP, thin space... all count as the separator; other formats
                text = re.sub(r"\s+", " ", text)  # have none, so interior whitespace fails
            if not _shape(group, decimal).fullmatch(text):
                raise _Unread("bad_number")
            value = Decimal(text.replace(group or "\0", "").replace(decimal, "."))
    with localcontext() as ctx:
        ctx.prec = len(value.as_tuple().digits) + MAX_SCALE + 5  # exact: no digit is rounded
        value = value.scaleb(scale)
    return -value if negative else value


def _is_standard(node: etree._Element, name: str) -> bool:
    prefix = name.split(":", 1)[0]
    ns = node.nsmap.get(prefix)
    if ns is None:
        return prefix in STANDARD_PREFIXES
    return ns.startswith(STANDARD_NAMESPACE_ROOTS)


def looks_like_inline_xbrl(html: bytes) -> bool:
    """True when the document declares the inline XBRL namespace (whatever its prefix)."""
    codec = bom_codec(html)
    if codec:  # UTF-16/32 with a BOM: the byte search would never match
        html = html.decode(codec, errors="replace").encode()
    return _NS_MARK.search(html) is not None


# Untrusted input: no entity expansion, no network, no huge_tree (libxml2 keeps its limits)
# and no recovery, so any limit hit or malformation is an error instead of a quiet truncation.
INLINE_PARSER_OPTIONS = {"resolve_entities": False, "no_network": True}


def parse_inline_document(html: bytes) -> etree._Element:
    """The one strict parse of an inline XBRL document: ``scan_inline`` reads with it and the
    golden capture checks a real filing with it, so a filing refused here is refused there."""
    if codec := bom_codec(html):  # lxml would need the declaration to match: say so instead
        raise UnscannableDocument(f"unsupported_encoding:{codec}")
    if len(html) > MAX_DOCUMENT_BYTES:
        raise UnscannableDocument(f"too_large:{len(html)} bytes")
    try:
        return etree.fromstring(html, etree.XMLParser(**INLINE_PARSER_OPTIONS))
    except etree.XMLSyntaxError as exc:
        raise UnscannableDocument(f"xml_error:{exc}"[:300]) from exc


def scan_inline(html: bytes, *, accession: str, form: str, filed: date,
                include_standard: bool = False) -> InlineScan:
    """Extension facts of one document, plus what could not be read (see the module doc).

    ``include_standard`` also returns the facts of the standard taxonomies: the engine never
    needs them (``companyfacts`` has them) but a test can check this parser's scale, sign and
    number formats against the figures the SEC publishes for the same filing.

    A document that declares the inline namespace but has no ``ix:nonFraction`` (only text
    blocks, say) has no numeric facts to read, so it reports ``has_inline`` False.
    """
    if not looks_like_inline_xbrl(html):
        return InlineScan([], False)
    root = parse_inline_document(html)
    nodes = [n for ns in IX_NAMESPACES for n in root.iter(_q(ns, "nonFraction"))]
    if not nodes:
        return InlineScan([], False)
    units, contexts = _units(root), _contexts(root)
    facts: list[RawFact] = []
    unread: list[UnreadFact] = []
    for node in nodes:
        name = node.get("name", "")
        try:
            if ":" not in name:
                raise _Unread("unqualified_name")
            if not include_standard and _is_standard(node, name):
                continue
            if node.get(XSI_NIL, "").strip() in ("true", "1"):
                if "".join(node.itertext()).strip():
                    raise _Unread("nil_with_content")  # the schema forbids it: do not pick a side
                continue  # declared valueless: nothing to read, nothing lost
            ctx = contexts.get(node.get("contextRef", ""))
            if ctx == _DIMENSIONAL:
                continue
            if ctx is None:
                raise _Unread("unknown_context")
            if ctx == _BAD:
                raise _Unread("bad_context")
            unit = units.get(node.get("unitRef", ""))
            if unit is None:
                raise _Unread("unknown_unit")
            if unit == _BAD:
                raise _Unread("bad_unit")
            value = _number("".join(node.itertext()), node.get("format", ""),
                            _scale(node.get("scale")), node.get("sign") == "-")
        except _Unread as why:
            unread.append(UnreadFact(name, str(why)))
            continue
        start, end = ctx  # type: ignore[misc]
        facts.append(RawFact(name, unit, start, end, value, accession, form, filed, None, None))
    return InlineScan(facts, True, unread)


def parse_inline_facts(html: bytes, *, accession: str, form: str, filed: date,
                       include_standard: bool = False) -> tuple[list[RawFact], bool]:
    """Return (extension facts, document_has_inline_xbrl); see ``scan_inline`` for the rest."""
    scan = scan_inline(html, accession=accession, form=form, filed=filed,
                       include_standard=include_standard)
    return scan.facts, scan.has_inline
