"""The numbers in a text, read the way a Spanish note writes them, and the few that need no source.

``check-note`` classifies every numeric token of a note; this module finds them and says which ones
are allowed by pattern (spec, rule 5): dates, page numbers, the numbers of the template, and a
year, which is only a bare four-digit integer between 1990 and 2100 with no separator and no unit
(``2.050 M€`` and ``1.998`` are amounts, not years).

A run of digits is a number whatever letters touch it (``12B``, ``30bps``, ``250MM``, ``$12K``): the
names that hold digits are told apart by what is before them (``Q3``, ``COVID-19``), by the form they
close (``10-K``) or by a pattern that names them (``Item 1A``, ``1.º``). Every allowed pattern frees
the number it names and nothing else of its phrase or of its line.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

YEAR_MIN, YEAR_MAX = 1990, 2100
MONTHS = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|"
          "diciembre")
# What may follow a number to make it an amount (a unit) rather than a bare count or year.
UNIT = (r"(?:%|x(?![A-Za-z])|M€|M(?![A-Za-z])|mm(?![A-Za-z])|bn(?![A-Za-z])|k(?![A-Za-z])|€|\$|£|"
        r"USD|EUR|GBP|CHF|GBX|JPY|millones|miles|mil(?![A-Za-z])|veces)")
NUMBER = re.compile(
    r"""
    (?<![\w.,])(?<![A-Za-z]-)           # not inside a word, another number or COVID-19
    (?P<sign>[-−+]?)
    (?P<body>\d{1,3}(?:\.\d{3})+(?:,\d+)?   # 1.234.567,8 and 1.998
            |\d+,\d+                            # 12,5
            |\d+\.\d+                           # 12.5
            |\d+)
    (?!-[A-Z]{1,2}\b)                    # 10-K, 20-F: a form, not an amount
    (?!\d)                              # the whole run of digits, whatever letters follow it
    """, re.X)
THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
UNIT_AFTER = re.compile(rf"[ \t]?({UNIT})")


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    text: str
    value: Decimal
    places: int  # digits after the decimal comma, as written
    grouped: bool  # written with thousands separators
    unit: str  # the unit that follows it, "" if none

    @property
    def is_year(self) -> bool:
        """A bare four-digit integer between 1990 and 2100: no sign, separator, decimals or unit."""
        body = self.text.lstrip("-−+")
        return (body == self.text and re.fullmatch(r"\d{4}", body) is not None
                and YEAR_MIN <= int(body) <= YEAR_MAX and not self.unit)


def parse_number(body: str) -> tuple[Decimal, int, bool]:
    """``(value, places, grouped)`` of a number written Spanish style: a dot before exactly three
    digits is a thousands separator (``1.998`` is 1998), the comma is the decimal mark, and a dot
    after other digits (``12.5``) is an English decimal."""
    if THOUSANDS.fullmatch(body):
        whole, _, fraction = body.partition(",")
        return Decimal(whole.replace(".", "") + ("." + fraction if fraction else "")), len(fraction), True
    if "," in body:
        fraction = body.partition(",")[2]
        return Decimal(body.replace(",", ".")), len(fraction), False
    if "." in body:
        return Decimal(body), len(body.partition(".")[2]), False
    return Decimal(body), 0, False


def numeric_tokens(text: str) -> list[Token]:
    found = []
    for m in NUMBER.finditer(text):
        value, places, grouped = parse_number(m["body"])
        unit = UNIT_AFTER.match(text, m.end())
        negative = m["sign"] in ("-", "−")
        found.append(Token(m.start(), m.end(), m[0], -value if negative else value, places, grouped,
                           unit[1] if unit else ""))
    return found


# ---- what needs no source -----------------------------------------------------------------------

# The numbers of the template: the Graham criteria, the five sources of a moat, Fisher's points and
# the ten years of the two headings. Each pattern is the exact phrase of the template and its group
# marks the number alone: «subió 15 puntos» or «un 7 %» are not the template, and a heading that ends
# in «10 años» frees that 10 and not the other figures of its line. Anything else the template says is
# a word.
TEMPLATE_NUMBERS = (r"\bde (7) (?:criterios|pruebas)\b", r"\b(7) (?:criterios|pruebas)\b",
                    r"\b(5) fuentes\b", r"\b(15) puntos de Fisher\b",
                    r"(?m)^#{1,6} [^\n]*?\b(10) años\b")
# The numbers that name a place or an order, not an amount: «Item 1A», «clase 1A», «1.º», «3.er».
LABELS = (r"(?i)\b(?:clase|class|[ií]tem|item|parte|part|nota|note|apartado|secci[oó]n|section|"
          r"art[ií]culo|article|cap[ií]tulo|chapter|anexo|exhibit)[ \t]+(\d{1,2}[A-Za-z]?)\b",
          r"\b(\d{1,2})(?:\.?[ºª]|\.?er\b)")
ALLOWED = {
    "date": [r"\b\d{4}-\d{2}-\d{2}\b", r"\b\d{1,2}/\d{1,2}/\d{2,4}\b",
             rf"\b\d{{1,2}} de (?:{MONTHS})\b"],
    "page": [r"\bpp?\. ?(\d+(?:[-–]\d+)?)", r"\bpágs?\. ?(\d+(?:[-–]\d+)?)", r"\bpágina (\d+)"],
    "template": [*TEMPLATE_NUMBERS, r"(?m)^#{1,6} +(\d{1,2})\.", r"(?m)^[ \t]*(\d{1,2})[.)] "],
    "label": [*LABELS],
}
ALLOWED_RE = {kind: [re.compile(p) for p in patterns] for kind, patterns in ALLOWED.items()}
# A footnote mark ``[3]`` is a number only if the note has the line of that footnote (``[3] ...``).
FOOTNOTE = re.compile(r"\[(\d{1,2})\]")
FOOTNOTE_LINE = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?\[(\d{1,2})\]")


def allowed_spans(text: str) -> list[tuple[int, int, str]]:
    """``(start, end, kind)`` of what needs no source. A pattern with a group frees that group only."""
    found = [(*m.span(1 if p.groups else 0), kind)
             for kind, patterns in ALLOWED_RE.items() for p in patterns for m in p.finditer(text)]
    defined = {m[1] for m in FOOTNOTE_LINE.finditer(text)}
    found += [(*m.span(1), "template") for m in FOOTNOTE.finditer(text) if m[1] in defined]
    return sorted(found)
