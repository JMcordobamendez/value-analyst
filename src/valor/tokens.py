"""The numbers in a text, read the way a Spanish note writes them, and the few that need no source.

``check-note`` classifies every numeric token of a note; this module finds them and says which ones
are allowed by pattern (spec, rule 5): dates, page numbers, the numbers of the template, and a
year, which is only a bare four-digit integer between 1990 and 2100 with no separator and no unit
(``2.050 M€`` and ``1.998`` are amounts, not years).

The reading is default-deny. The text is first read as a reader sees its digits (``normalise``):
superscripts, circled digits, fractions and digits of other scripts become plain digits, every kind of
space becomes a space, and the invisible characters (zero-width space, soft hyphen, word joiner) are
dropped. Then every maximal run of digits, with the ``.`` and ``,`` between them and the emphasis and
code marks the printer drops (``*``, ``_``, `````), is a number, whatever touches it: a letter
(``12B``, ``x25``, ``USD450``), an underscore, a dot or a dash. Nothing next to the digits hides them.
The names that hold digits (``10-K``, ``Q3``, ``COVID-19``) are numbers to the tokenizer and are freed
by a closed list, like every other exemption: each pattern frees the number it names, only when the
value is one it could be (a real date, a page of a report, a list that counts in order), and nothing
else of its phrase or of its line.
"""

from __future__ import annotations

import calendar
import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

from valor.kinds import SPECS

YEAR_MIN, YEAR_MAX = 1990, 2100
MONTHS = ("enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|setiembre|octubre|noviembre|"
          "diciembre")
MONTH_NUMBER = {name: number for number, name in enumerate(
    ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
     "noviembre", "diciembre"), start=1)} | {"setiembre": 9}
MAX_HEADING = 20  # the sections of the template

# What turns a number into an amount, a count or a rate rather than a bare year: every spelling of a
# unit, a currency or a magnitude, compared without case. One spelling per entry, so that dropping one
# is seen (``tests/test_tokens.py`` lists them all again, literally).
UNITS = (
    "%", "‰", "€", "$", "£", "¥", "×", "°", "x", "m", "mm", "mn", "mill", "k", "b", "bn",
    "m€", "k€", "mm€", "bn€", "m$", "us$", "usd", "eur", "gbp", "chf", "jpy", "gbx", "cny",
    "euro", "euros", "dólar", "dólares", "dolar", "dolares", "dollar", "dollars", "libra", "libras",
    "yen", "yenes", "mil", "miles", "millar", "millares", "millón", "millon", "millones", "million",
    "millions", "billón", "billon", "billones", "billion", "billions", "trillion", "trillions",
    "thousand", "thousands", "veces", "pb", "pbs", "bp", "bps", "pp", "punto", "puntos", "por ciento",
    "percent", "acciones", "títulos", "empleados", "unidades", "tiendas", "clientes",
)


def _units(units: tuple[str, ...]) -> str:
    """One alternative per unit, longest first; a unit that ends in a letter ends a word."""
    out = []
    for unit in sorted(units, key=len, reverse=True):
        alternative = r"\s+".join(re.escape(part) for part in unit.split(" "))
        out.append(alternative + (r"(?![^\W\d_])" if unit[-1].isalpha() else ""))
    return "(?:" + "|".join(out) + ")"


UNIT = re.compile(_units(UNITS), re.I)
# Before the number a lone letter is too common a word to be a unit (``a) 2023``); glued, it counts.
UNIT_BEFORE = re.compile(r"(?<![^\W\d_])" + _units(tuple(u for u in UNITS if len(u) > 1 or not u.isalpha()))
                         + r"$", re.I)
MARKS = "*_`"  # emphasis and code: the printer drops them, so they cannot part two runs of digits
RUN = re.compile(r"[0-9](?:[*_`]*(?:[.,][*_`]*)?[0-9])*")
GAP_AFTER = re.compile(r"[ \t*_`]*\n?[ \t*_`]*")  # what may stand between a number and its unit
LETTERS = re.compile(r"[^\W\d_]+")
SIGNS = "-−+–—"  # the hyphen, the minus, the plus and the two dashes a sign may be typed with
NEGATIVE = "-−–—"
THOUSANDS = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
KEEP = frozenset("ºª")  # the ordinal marks: NFKC would make them the letters o and a
# Default_Ignorable_Code_Point (Unicode DerivedCoreProperties) beyond the format characters: nothing is
# drawn for them, so the digits on either side are printed side by side. The Hangul fillers are not here:
# the PDF draws them as a blank (m-11).
IGNORABLE = ((0x00AD, 0x00AD), (0x034F, 0x034F), (0x061C, 0x061C), (0x17B4, 0x17B5),
             (0x180B, 0x180F), (0x200B, 0x200F), (0x202A, 0x202E), (0x2060, 0x206F),
             (0xFE00, 0xFE0F), (0xFEFF, 0xFEFF), (0xFFF0, 0xFFF8), (0x1BCA0, 0x1BCA3),
             (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))
# What the PDF draws between two digits and so parts them: a Hangul filler is a blank (m-11).
BLANKS = frozenset("\u115f\u1160\u3164\uffa0")
# What may follow a year: the end of its line, a closing mark, a range to another number, or one of these
# words. Anything else after four bare digits (``2050 pesos``, ``2050 filiales``) leaves them a number.
CLOSERS = frozenset(".,;:)]}!?»”’\"'…")
FOLLOWERS = frozenset("""y e o u ni a al de del en hasta desde frente vs contra con sin se el la los las lo
    un una unos unas su sus fue fueron era eran es son será serán ha han había habían hubo que cuando
    para por según sobre tras entre como durante mientras no ya""".split())


def _ignorable(c: str) -> bool:
    code = ord(c)
    return any(low <= code <= high for low, high in IGNORABLE)


def normalise(text: str) -> tuple[str, list[int]]:
    """``text`` as a reader sees its digits, and for each character of it the index of ``text`` it comes
    from. NFKC (``⁴⁵``, ``④``, ``１２`` are digits; ``½`` is ``1⁄2``), any other digit or numeric
    character as its digit, every space as a space, a carriage return as a line end, and no invisible
    character: no format character, nothing that Unicode says is ignorable by default. The printer draws
    those as nothing, so the digits around them are read joined, as the page shows them
    (``2000\u034f2000`` is 20002000). A control character (C0, DEL, C1), a line or paragraph separator
    and a Hangul filler are a space: the PDF draws a box, a line break or a blank there, so
    ``20\x0130`` is 20 and 30, as the page shows them (m-11)."""
    out: list[str] = []
    origin: list[int] = []
    for i, c in enumerate(text):
        if c.isascii():
            if c == "\r":
                c = "\n"
            elif c < " " and c not in "\t\n" or c == "\x7f":
                c = " "
            out.append(c)
            origin.append(i)
            continue
        if _ignorable(c):
            continue
        for ch in c if c in KEEP else unicodedata.normalize("NFKC", c):
            category = unicodedata.category(ch)
            if category == "Cf" or _ignorable(ch):
                continue
            if category in ("Zs", "Cc", "Zl", "Zp") or ch in BLANKS:
                ch = " "
            elif category == "Nd":
                ch = str(unicodedata.decimal(ch))
            elif category in ("No", "Nl"):
                digit = unicodedata.digit(ch, None)
                number = unicodedata.numeric(ch, 0)
                ch = str(digit) if digit is not None else str(int(number)) if number == int(number) else "0"
            for piece in ch:
                out.append(piece)
                origin.append(i)
    return "".join(out), origin


@dataclass(frozen=True)
class Token:
    start: int
    end: int
    text: str
    value: Decimal
    places: int  # digits after the decimal comma, as written
    grouped: bool  # written with thousands separators
    unit: str  # the unit that follows it, "" if none
    before: str = ""  # a currency, a unit or letters right before it, "" if none
    after: str | None = None  # what follows it (``followed``): "" when that frees a year; None: unknown

    @property
    def is_year(self) -> bool:
        """A bare four-digit integer between 1990 and 2100: no sign, separator, decimals or unit, no
        currency, unit or letter before it, and followed by what may follow a year (``FOLLOWERS``)."""
        body = self.text.lstrip(SIGNS)
        return (body == self.text and re.fullmatch(r"[0-9]{4}", body) is not None
                and YEAR_MIN <= int(body) <= YEAR_MAX and not self.unit and not self.before
                and (self.after == "" or self.after in FOLLOWERS))


def parse_number(body: str) -> tuple[Decimal, int, bool]:
    """``(value, places, grouped)`` of a number written Spanish style: a dot before exactly three
    digits is a thousands separator (``1.998`` is 1998), the comma is the decimal mark, and a dot
    after other digits (``12.5``) is an English decimal. Any other arrangement (``1.2.3``, ``1,234.5``)
    is not a number a note writes: ``ValueError``."""
    if THOUSANDS.fullmatch(body):
        whole, _, fraction = body.partition(",")
        return Decimal(whole.replace(".", "") + ("." + fraction if fraction else "")), len(fraction), True
    if re.fullmatch(r"[0-9]+,[0-9]+", body):
        fraction = body.partition(",")[2]
        return Decimal(body.replace(",", ".")), len(fraction), False
    if re.fullmatch(r"[0-9]+\.[0-9]+", body):
        return Decimal(body), len(body.partition(".")[2]), False
    if re.fullmatch(r"[0-9]+", body):
        return Decimal(body), 0, False
    raise ValueError(f"{body!r} is not a number written the way a note writes one")


def unit_after(text: str, end: int) -> str:
    """The unit that follows position ``end`` of a normalised text: across spaces, one line end and
    emphasis, or letters glued to it (``12B``, ``2023a``). ``""`` if none."""
    gap = GAP_AFTER.match(text, end)
    found = UNIT.match(text, gap.end())
    if found:
        return found[0]
    if not any(c.isspace() for c in gap[0]):
        letters = LETTERS.match(text, gap.end())
        if letters:
            return letters[0]
    return ""


def followed(text: str, end: int) -> str:
    """What follows position ``end`` of a normalised text, across spaces and emphasis: ``""`` for the end
    of the line, a closing mark, a dash or slash to another number or an aside that opens with a figure;
    else the word that follows, in lower case, or the character."""
    p = end
    while p < len(text) and text[p] in " \t" + MARKS:
        p += 1
    if p == len(text) or text[p] == "\n" or text[p] in CLOSERS:
        return ""
    if text[p] in "-–—/":
        q = p + 1
        while q < len(text) and text[q] == " ":
            q += 1
        return "" if q < len(text) and text[q].isdigit() else text[p]
    if text[p] == "(":  # an aside that opens with a figure: the figure is read on its own
        q = p + 1
        while q < len(text) and text[q] == " ":
            q += 1
        if q < len(text) and text[q].isdigit():
            return ""
    word = LETTERS.match(text, p)
    return word[0].casefold() if word else text[p]


def free_after(text: str, end: int) -> bool:
    """Whether what follows ``end`` lets a year or a page stand alone (``followed``)."""
    after = followed(text, end)
    return after == "" or after in FOLLOWERS


def _before(text: str, start: int) -> str:
    """What stands right before the number at ``start``: a currency or a unit (across spaces, one line
    end and emphasis), letters glued to it (``x25``, ``USD-2000``) or a glued ``.`` or ``,``."""
    p = start
    while p > 0 and text[p - 1] in " \t" + MARKS:
        p -= 1
    if p > 0 and text[p - 1] == "\n":
        p -= 1
        while p > 0 and text[p - 1] in " \t" + MARKS:
            p -= 1
    found = UNIT_BEFORE.search(text, max(0, p - 16), p)
    if found:
        return found[0]
    q = start
    while q > 0 and text[q - 1] in MARKS:
        q -= 1
    if q > 1 and text[q - 1] in "-–—" and text[q - 2].isalpha():
        q -= 1
    if q > 0 and text[q - 1] in ".,":
        return text[q - 1]
    if q > 0 and text[q - 1].isalpha():
        p = q
        while p > 0 and text[p - 1].isalpha():
            p -= 1
        return text[p:q]
    return ""


def numeric_tokens(text: str) -> list[Token]:
    """Every number of ``text``, placed on ``text`` itself (``start``, ``end``) but read from its
    normalised form (``text``, ``value``)."""
    shown, origin = normalise(text)
    found = []
    for m in RUN.finditer(shown):
        start, end = m.span()
        sign = ""
        if start and shown[start - 1] in SIGNS and (start == 1 or not (shown[start - 2].isalnum()
                                                                         or shown[start - 2] == "_")):
            sign, start = shown[start - 1], start - 1
        body = "".join(c for c in m[0] if c not in MARKS)
        try:
            value, places, grouped = parse_number(body)
        except ValueError:
            value, places, grouped = Decimal("".join(c for c in body if c.isdigit())), 0, True
        found.append(Token(origin[start], origin[end - 1] + 1, sign + body,
                           -value if sign and sign in NEGATIVE else value, places, grouped,
                           unit_after(shown, end), _before(shown, start), followed(shown, end)))
    return found


# ---- what needs no source -----------------------------------------------------------------------

# The numbers of the template: the Graham criteria, the five sources of a moat, Fisher's points and
# the ten years of the two headings. Each pattern is the exact phrase of the template and its group
# marks the number alone: «subió 15 puntos» or «un 7 %» are not the template, and a heading that ends
# in «10 años» frees that 10 and not the other figures of its line. Anything else the template says is
# a word. The seven of Graham is free only as the denominator of «N de 7 criterios»: «cumple los 7
# criterios» states a count the engine gives (``graham.passed``), so it needs that reference (I2).
TEMPLATE_NUMBERS = (r"\bde (7) (?:criterios|pruebas)\b",
                    r"\b(5) fuentes\b", r"\b(15) puntos de Fisher\b",
                    r"(?m)^#{1,6} [^\n]*?\b(10) años\b")
# The numbers that name a place or an order, not an amount: «Item 1A», «clase 1A», «1.º», «3.er».
LABELS = (r"(?i)\b(?:clase|class|[ií]tem|item|parte|part|nota|note|apartado|secci[oó]n|section|"
          r"art[ií]culo|article|cap[ií]tulo|chapter|anexo|exhibit)[ \t]+(\d{1,2}(?-i:[A-C])?)(?![^\W_])",
          r"(?<![0-9.,])(\d{1,2})(\.?[ºª]|\.?er)(?![^\W_])")
# What may part the words of a name: blanks, or the line end of a wrapped paragraph, never an empty line.
_SPACE = r"(?=\s)[ \t]*\n?[ \t]*"
# The names of the capital and accounting rules of banks and insurers that hold digits, free in their notes
# alone: a drug maker's «fase 3» is a figure. «Solvencia II» has
# none: it is written in Roman numerals.
FINANCIAL_NAMES = (r"\bCET(1)\b", r"\bAT(1)\b", rf"\b(?:NIIF|IFRS){_SPACE}(9|17)\b", r"\bCRR(3)\b",
                   rf"\b(?:[Ff]ase|[Ss]tage|[Pp]ilar){_SPACE}([123])\b", r"\b(?:KM|CR|LIQ|IRRBB|CC)(1)\b",
                   rf"\bTier{_SPACE}([12])\b")
# The names that hold digits, a closed list: the SEC forms, the quarters and halves, the fiscal year, the
# pandemic. Anything else with digits in its name (``S&P 500``, ``3M``, ``7203.T``) is a
# number.
NAMES = (r"\b(10)-[KQ]\b", r"\b(20|40)-F\b", r"\b([68])-K\b", r"\b[SF]-(1)\b", r"\b[QT]([1-4])\b",
         r"\bH([12])\b", r"\bCOVID-(19)\b", r"\bFY ?(\d{2}|199\d|20\d\d|2100)\b",
         # the accounting standards and the tiers of capital a financial company names
         r"\b(?:NIIF|IFRS)[ \t]+(9|17|18)\b", r"\bTier[ \t]+([12])\b")
PAGES = (  # up to three digits: no report a note cites has a thousand pages
         r"\b(?:pp?|págs?)\. ?(\d{1,3})(?:[-–](\d{1,3}))?(?![0-9])",
         r"\bpáginas? (\d{1,3})(?:[-–](\d{1,3}))?(?![0-9])")
DATES = (r"(?<![0-9.,])(\d{4})-(\d{2})-(\d{2})(?![0-9])",
         r"(?<![0-9.,/])(\d{1,2})/(\d{1,2})/(\d{4}|\d{2})(?![0-9/])",
         rf"(?i)(?<![0-9.,])(\d{{1,2}}) de ({MONTHS})\b")
HEADING = re.compile(r"(?m)^#{1,6} +(\d{1,2})\.(?= )")
LIST_ITEM = re.compile(r"(?m)^([ \t]*)(\d{1,2})([.)]) ")
DEGREES = re.compile(r"\s*(?:[CF]\b|grados?\b)")
# A footnote mark ``[3]`` is a number only if the note has the line of that footnote (``[3] ...``).
FOOTNOTE = re.compile(r"\[(\d{1,2})\]")
FOOTNOTE_LINE = re.compile(r"(?m)^[ \t]*(?:[-*][ \t]+)?\[(\d{1,2})\]")


def _real_date(year: int, month: int, day: int) -> bool:
    return 1900 <= year <= 2100 and 1 <= month <= 12 and 1 <= day <= calendar.monthrange(year, month)[1]


def _date(m: re.Match[str], index: int) -> bool:
    if index == 0:
        return _real_date(int(m[1]), int(m[2]), int(m[3]))
    if index == 1:
        year = int(m[3]) + (2000 if len(m[3]) == 2 else 0)
        return _real_date(year, int(m[2]), int(m[1]))
    return 1 <= int(m[1]) <= calendar.monthrange(2024, MONTH_NUMBER[m[2].lower()])[1]  # a leap year


def _page(m: re.Match[str], text: str) -> bool:
    first, last = int(m[1]), int(m[2]) if m[2] else None
    return 1 <= first and (last is None or first < last) and not unit_after(text, m.end()) \
        and free_after(text, m.end())


def _label(m: re.Match[str], text: str, index: int) -> bool:
    if index == 0:
        return not unit_after(text, m.end())
    number, mark = int(m[1]), m[2]
    if number < 1 or DEGREES.match(text, m.end()):
        return False
    return number % 10 in (1, 3) if mark.endswith("er") else True


def _list_items(text: str) -> list[tuple[int, int]]:
    """The numbers of an ordered list that count in order: the first item is 1, or the one after the
    last item of the same indent and delimiter."""
    last: dict[tuple[str, str], int] = {}
    out = []
    for m in LIST_ITEM.finditer(text):
        key, number = (m[1], m[3]), int(m[2])
        if number == 1 or last.get(key) == number - 1:
            last[key] = number
            out.append(m.span(2))
    return out


def allowed_spans(text: str, kind: str = "general") -> list[tuple[int, int, str]]:
    """``(start, end, kind)`` of what needs no source, placed on ``text``. A pattern with a group frees
    that group only, and only when its value is one it could be."""
    shown, origin = normalise(text)
    found: list[tuple[int, int, str]] = []
    for pattern in TEMPLATE_NUMBERS:
        found += [(*m.span(1), "template") for m in re.finditer(pattern, shown)]
    found += [(*m.span(1), "template") for m in HEADING.finditer(shown) if 1 <= int(m[1]) <= MAX_HEADING]
    found += [(*span, "template") for span in _list_items(shown)]
    defined = {m[1] for m in FOOTNOTE_LINE.finditer(shown)}
    found += [(*m.span(1), "template") for m in FOOTNOTE.finditer(shown) if m[1] in defined
              and not unit_after(shown, m.end())]
    for index, pattern in enumerate(LABELS):
        found += [(*m.span(1), "label") for m in re.finditer(pattern, shown) if _label(m, shown, index)]
    spec = SPECS.get(kind)
    names = NAMES + (FINANCIAL_NAMES if spec is not None and spec.capital_names else ())
    for pattern in names:  # a name frees nothing a unit follows: «FY 45 %» and «T3%» are amounts
        found += [(*m.span(1), "label") for m in re.finditer(pattern, shown)
                  if not unit_after(shown, m.end())]
    for pattern in PAGES:
        found += [(m.start(1), m.end(2) if m[2] else m.end(1), "page") for m in re.finditer(pattern, shown)
                  if _page(m, shown)]
    for index, pattern in enumerate(DATES):
        found += [(*m.span(), "date") for m in re.finditer(pattern, shown) if _date(m, index)]
    return sorted((origin[a], origin[b - 1] + 1, kind) for a, b, kind in found)
