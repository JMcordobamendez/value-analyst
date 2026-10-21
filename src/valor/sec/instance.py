"""Company-extension facts from a filing's inline XBRL.

``companyfacts`` only carries the standard taxonomies, so a line a company tagged with its own
concept would look merely absent. This reads the filing's primary document (inline XBRL)
and returns the numeric, non-dimensional facts that use a company prefix.
"""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal, InvalidOperation

from lxml import etree

from valor.sec.facts import RawFact

IX_NAMESPACES = ("http://www.xbrl.org/2013/inlineXBRL", "http://www.xbrl.org/2008/inlineXBRL")
XBRLI = "http://www.xbrl.org/2003/instance"
STANDARD_PREFIXES = frozenset({
    "us-gaap", "ifrs-full", "dei", "srt", "ecd", "invest", "country", "currency", "stpr",
    "exch", "naics", "sic", "utr",
})
MAX_DOCUMENT_BYTES = 200_000_000
_ZERO_FORMATS = ("zerodash", "fixed-zero", "fixedzero")
_COMMA_DECIMAL = ("numcommadecimal", "num-comma-decimal", "numdotcomma")


def _q(ns: str, name: str) -> str:
    return f"{{{ns}}}{name}"


def _measure(text: str) -> str:
    text = text.strip()
    return text.split(":", 1)[1] if text.startswith("iso4217:") else (
        "shares" if text.endswith("shares") else text)


def _units(root: etree._Element) -> dict[str, str]:
    units: dict[str, str] = {}
    for unit in root.iter(_q(XBRLI, "unit")):
        divide = unit.find(_q(XBRLI, "divide"))
        if divide is not None:
            num = divide.find(f"{_q(XBRLI, 'unitNumerator')}/{_q(XBRLI, 'measure')}")
            den = divide.find(f"{_q(XBRLI, 'unitDenominator')}/{_q(XBRLI, 'measure')}")
            if num is not None and den is not None:
                units[unit.get("id", "")] = f"{_measure(num.text or '')}/{_measure(den.text or '')}"
        else:
            measure = unit.find(_q(XBRLI, "measure"))
            if measure is not None:
                units[unit.get("id", "")] = _measure(measure.text or "")
    return units


def _contexts(root: etree._Element) -> dict[str, tuple[date | None, date]]:
    """Non-dimensional contexts only: (start or None, end)."""
    out: dict[str, tuple[date | None, date]] = {}
    for ctx in root.iter(_q(XBRLI, "context")):
        if ctx.find(f".//{_q(XBRLI, 'segment')}") is not None:
            continue  # a dimensional fact (segment, product...) is not a line of the statements
        period = ctx.find(_q(XBRLI, "period"))
        if period is None:
            continue
        instant = period.find(_q(XBRLI, "instant"))
        if instant is not None and instant.text:
            out[ctx.get("id", "")] = (None, date.fromisoformat(instant.text.strip()))
            continue
        s, e = period.find(_q(XBRLI, "startDate")), period.find(_q(XBRLI, "endDate"))
        if s is not None and e is not None and s.text and e.text:
            out[ctx.get("id", "")] = (date.fromisoformat(s.text.strip()),
                                      date.fromisoformat(e.text.strip()))
    return out


def _number(raw: str, fmt: str, scale: int, negative: bool) -> Decimal | None:
    fmt = fmt.split(":")[-1].lower()
    text = raw.strip().replace(" ", "").replace(" ", "")
    if fmt in _ZERO_FORMATS or text in ("-", "—", "–", ""):
        value = Decimal(0)
    else:
        if fmt in _COMMA_DECIMAL:
            text = text.replace(".", "").replace(",", ".")
        else:
            text = text.replace(",", "")
        try:
            value = Decimal(text)
        except InvalidOperation:
            return None
    value = value.scaleb(scale)
    return -value if negative else value


def parse_inline_facts(html: bytes, *, accession: str, form: str, filed: date,
                       include_standard: bool = False) -> tuple[list[RawFact], bool]:
    """Return (extension facts, document_has_inline_xbrl).

    ``include_standard`` also returns the facts of the standard taxonomies: the engine never
    needs them (``companyfacts`` has them) but a test can check this parser's scale, sign and
    number formats against the figures the SEC publishes for the same filing.
    """
    if len(html) > MAX_DOCUMENT_BYTES:
        return [], False  # too large to scan safely: reported like "no inline XBRL found"
    # Untrusted input: no entity expansion, no network, no huge_tree (keeps libxml2's limits).
    parser = etree.XMLParser(recover=True, resolve_entities=False, no_network=True)
    try:
        root = etree.fromstring(html, parser)
    except etree.XMLSyntaxError:
        return [], False
    if root is None:
        return [], False
    nodes = [n for ns in IX_NAMESPACES for n in root.iter(_q(ns, "nonFraction"))]
    if not nodes:
        return [], False
    units, contexts = _units(root), _contexts(root)
    facts: list[RawFact] = []
    for node in nodes:
        name = node.get("name", "")
        prefix = name.split(":", 1)[0]
        if ":" not in name or (prefix in STANDARD_PREFIXES and not include_standard):
            continue
        if node.get("{http://www.w3.org/2001/XMLSchema-instance}nil") == "true":
            continue
        ctx, unit = contexts.get(node.get("contextRef", "")), units.get(node.get("unitRef", ""))
        if ctx is None or unit is None:
            continue
        value = _number("".join(node.itertext()), node.get("format", ""),
                        int(node.get("scale", "0") or 0), node.get("sign") == "-")
        if value is None:
            continue
        facts.append(RawFact(name, unit, ctx[0], ctx[1], value, accession, form, filed, None, None))
    return facts, True


_TAG = re.compile(rb"<ix:nonFraction", re.I)


def looks_like_inline_xbrl(html: bytes) -> bool:
    """Cheap pre-check used to report which years could not be scanned for extensions."""
    return bool(_TAG.search(html))
