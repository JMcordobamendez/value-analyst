"""What a source says of a number it prints: its value, its sign, its currency, its scale and its unit.

One rule, and everything that is not evidence is refused (decision 0019). A unit is *attached* to a number
when only blanks part them («€290.0 million», «SEK 5», «60 MW»); any other is of the text around: of a
heading when it has the shape of one («in millions of euros», «$ million» repeated over its columns, «(in
euro)»). A figure takes its currency and its scale from what is attached to its number; else from the
passage; else from the headings of the cited place; else from those of the page the marker names. The first
of these that says something decides, and two different things there prove neither.

The currencies, scales and units are listed once, for the note (``passages``) and for the source.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from decimal import Decimal
from functools import cached_property


def any_of(words: Iterable[str]) -> str:
    """One alternative for each word, the longest first; a blank in it is any blank."""
    return "|".join(re.escape(w).replace(r"\ ", r"\s+") for w in sorted(words, key=len, reverse=True))


# ---- the one table -------------------------------------------------------------------------------------

ISO = frozenset("""AED AFN ALL AMD AOA ARS AUD AWG AZN BAM BBD BDT BGN BHD BIF BMD BND BOB BRL BSD BTN BWP
    BYN BZD CAD CDF CHF CLF CLP CNH CNY COP CRC CUP CVE CZK DEM DJF DKK DOP DZD EGP ERN ESP ETB EUR FJD FKP
    FRF GBP GBX GEL GHS GIP GMD GNF GTQ GYD HKD HNL HRK HTG HUF IDR ILS INR IQD IRR ISK ITL JMD JOD JPY KES
    KGS KHR KMF KPW KRW KWD KYD KZT LAK LBP LKR LRD LSL LYD MAD MDL MGA MKD MMK MNT MOP MRU MUR MVR MWK MXN
    MYR MZN NAD NGN NIO NLG NOK NPR NZD OMR PAB PEN PGK PHP PKR PLN PTE PYG QAR RON RSD RUB RWF SAR SBD SCR
    SDG SEK SGD SHP SLE SOS SRD SSP STN SVC SYP SZL THB TJS TMT TND TOP TRY TTD TWD TZS UAH UGX USD UYU UZS
    VES VND VUV WST XAF XCD XOF XPF YER ZAR ZMW ZWL""".split())
SYMBOLS = {"€": "EUR", "£": "GBP", "¥": "JPY", "₹": "INR", "₩": "KRW", "₺": "TRY", "₽": "RUB", "₪": "ILS",
           "¢": "cent", "$": "USD", "US$": "USD", "A$": "AUD", "AU$": "AUD", "C$": "CAD", "CA$": "CAD",
           "HK$": "HKD", "R$": "BRL", "S$": "SGD", "NZ$": "NZD", "MX$": "MXN", "NT$": "TWD"}
# «cent» and «GBX» are money of their own: a figure in cents is not one in dollars.
CURRENCY_WORDS = {
    "EUR": ("euro", "euros"), "JPY": ("yen", "yens", "yenes"), "PLN": ("zloty", "zlotys", "zł"),
    "USD": ("dólar", "dólares", "dollar", "dollars", "us dollars", "u.s. dollars"),
    "GBP": ("libra", "libras", "libras esterlinas", "pound", "pounds", "pounds sterling", "sterling"),
    "GBX": ("penny", "pence", "penique", "peniques"), "INR": ("rupee", "rupees", "rupias"),
    "cent": ("cent", "cents", "us cents", "euro cents", "céntimo", "céntimos", "centavo", "centavos", "cts"),
    "CHF": ("francos suizos", "swiss francs", "francs", "francos"),
    "CNY": ("yuan", "yuanes", "renminbi", "RMB"),
    "CAD": ("canadian dollars", "dólares canadienses"), "BRL": ("reales", "reais"), "ZAR": ("rand",),
    "AUD": ("australian dollars", "dólares australianos"), "HKD": ("hong kong dollars",),
    "SGD": ("singapore dollars",), "ESP": ("peseta", "pesetas", "ptas"), "pesos": ("peso", "pesos"),
    "kr": ("kr", "krone", "kroner", "krona", "kronor", "corona", "coronas"),
    "SEK": ("coronas suecas",), "NOK": ("coronas noruegas",), "DKK": ("coronas danesas",)}
MINOR = frozenset(("cent", "GBX"))
SCALE_WORDS = {
    18: ("trillón", "trillones"), 12: ("trillion", "trillions", "billón", "billones"),
    9: ("miles de millones", "mil millones", "billion", "billions", "bn", "millardo", "millardos", "milliard",
        "milliards", "miliardi", "mrd"),
    7: ("crore", "crores"), 5: ("lakh", "lakhs"),
    6: ("million", "millions", "millón", "millones", "mill", "mln", "mio", "mn", "milioni"),
    3: ("thousand", "thousands", "mil", "miles", "millar", "millares", "milliers", "migliaia", "tsd"),
    2: ("cientos", "centenar", "centenares", "hundred", "hundreds"),
    1: ("decena", "decenas", "docena", "docenas", "dozen", "dozens")}
# Read as a scale only beside a number or a currency.
SHORT_SCALES = {"m": 6, "mm": 6, "k": 3, "th": 3, "b": 9, "md": 9, "mds": 9, "tn": 12}
# A physical unit: how it is written short (its case tells: MW, not mw) and in words.
PHYSICAL = {
    "MW": (("MW",), ("megavatio", "megavatios", "megawatts")), "MWp": (("MWp",), ()), "MWh": (("MWh",), ()),
    "GW": (("GW",), ("gigavatios", "gigawatts")), "GWp": (("GWp",), ()), "GWh": (("GWh",), ()),
    "kW": (("kW",), ("kilovatios",)), "kWh": (("kWh",), ()), "TWh": (("TWh",), ()),
    "ha": (("ha",), ("hectárea", "hectáreas", "hectare", "hectares")),
    "km²": (("km²", "km2", "sq km"), ()), "km": (("km",), ("kilómetro", "kilómetros", "kilometres")),
    "m²": (("m²", "m2", "sqm", "sq m", "sq.m", "sq. m"),
           ("metros cuadrados", "square metres", "square meters")),
    "ft²": (("sq ft", "sq.ft", "sq. ft", "sqft", "ft²"), ("square feet", "pies cuadrados")),
    "Mt": (("Mt",), ()), "kt": (("kt",), ()),
    "t": (("t",), ("tonelada", "toneladas", "tonne", "tonnes", "tons")),
    "kg": (("kg",), ("kilos",)), "l": ((), ("litros", "litres")), "bbl": (("bbl",), ("barriles", "barrels")),
    "m³": (("m³", "m3"), ()), "metros": ((), ("metro", "metros", "metres")),
    "acres": ((), ("acre", "acres"))}
THINGS = (
    "acciones", "títulos", "empleados", "trabajadores", "personas", "unidades", "tiendas", "clientes",
    "viviendas", "pisos", "habitaciones", "hoteles", "centros", "edificios", "locales", "inmuebles",
    "contratos", "inquilinos", "países", "años", "meses", "días", "horas", "shares", "employees", "people",
    "persons", "workers", "units", "stores", "shops", "customers", "clients", "homes", "dwellings",
    "apartments", "flats", "rooms", "hotels", "buildings", "properties", "contracts", "tenants", "leases",
    "countries", "years", "months", "days", "hours")
RATIOS = {"percent": ("%", "per cent", "percent", "por ciento", "por cien"),
          "times": ("times", "veces", "multiple"),
          "points": ("bp", "bps", "pb", "pbs", "p.b.", "basis point", "basis points", "puntos básicos"),
          "pp": ("pp", "p.p.", "percentage point", "percentage points", "puntos porcentuales"),
          "permille": ("‰", "por mil", "per mille")}

_CURRENCY = {**{c.casefold(): c for c in ISO}, **{s.casefold(): c for s, c in SYMBOLS.items()},
             **{w.casefold(): code for code, words in CURRENCY_WORDS.items() for w in words}}
_SCALE = {**{w: e for e, words in SCALE_WORDS.items() for w in words}, **SHORT_SCALES}
_UNIT = {**{w.casefold(): (kind, kind) for kind, words in RATIOS.items() for w in words},
         **{w: ("thing", w) for w in THINGS},
         **{w.casefold(): ("physical", unit) for unit, (_, words) in PHYSICAL.items() for w in words},
         **{w: ("physical", unit) for unit, (short, _) in PHYSICAL.items() for w in short}}

_L = r"(?<![^\W\d_])"  # no letter before
_R = r"(?![\w²³])"
_WORDY = rf"(?i:{any_of(w for words in CURRENCY_WORDS.values() for w in words)})"
_SYMBOL = rf"(?:{any_of(SYMBOLS)}|[\u20a0-\u20c0])"
_CODE = rf"(?:{any_of(ISO)})"
_SHORT = r"(?i:mm|mds?|th\.?|tn|[mkb])"
CURRENCY = rf"(?:{_WORDY}{_R}|{_CODE}{_R}|{_SYMBOL})"  # as either side writes one
PHYSICAL_WORDS = rf"(?:{any_of(w for s, _ in PHYSICAL.values() for w in s)}|" \
                 rf"(?i:{any_of(w for _, words in PHYSICAL.values() for w in words)}))"
UNIT = re.compile(
    rf"{_L}(?P<lead>{_SHORT})[ ]?(?P<leadcur>{_CODE}{_R}|{_SYMBOL}|euros?{_R})"  # M€, kEUR, Md €
    rf"|{_L}(?P<cur>{_CODE}|{_SYMBOL})(?:[ ]?(?P<tail>{_SHORT}|'?000s?){_R})"  # €m, EURm, £'000
    rf"|{_L}(?P<money>{CURRENCY})"
    rf"|{_L}(?P<other>[A-Z]{{1,3}}\$)"  # a dollar of a country that is not listed
    r"|(?P<thousands>(?<![0-9])'000s?(?!\w))"
    rf"|(?P<ratio>[%‰]|(?<=[0-9])x{_R}|(?<=[0-9][ ])x{_R}|(?<=\()x(?=\))"
    rf"|{_L}(?i:{any_of(w for words in RATIOS.values() for w in words if w not in '%‰')}){_R})"
    rf"|{_L}(?P<physical>{PHYSICAL_WORDS}){_R}"
    rf"|{_L}(?P<scale>(?i:{any_of(w for words in SCALE_WORDS.values() for w in words)}))\.?{_R}"
    rf"|(?P<short>(?<=[0-9)]){_SHORT}{_R}|(?<=[0-9)][ ])(?:MM|mm|Md|th\.?|[MKBmk]){_R})"
    rf"|(?P<pence>(?<=[0-9])p(?!\w))"
    rf"|{_L}(?P<thing>{any_of(THINGS)}){_R}")


def currency_of(text: str) -> str:
    """The code of a currency as either side writes it (itself, if it is one that is not listed)."""
    key = " ".join(text.split())
    return _CURRENCY.get(key.casefold(), key)


def physical_of(text: str) -> str:
    key = " ".join(text.split())
    return _UNIT.get(key, _UNIT.get(key.casefold(), ("", key)))[1]


# ---- the text of a place ---------------------------------------------------------------------------------

YEAR = re.compile(r"199[0-9]|20[0-9][0-9]|2100")
_YEARS = re.compile(rf"(?:\s(?:{YEAR.pattern})(?![\w.,])){{2}}")  # the columns of a table, under its currency
MINUSES = str.maketrans(dict.fromkeys("\uff0d\ufe63\u2796\u207b\uf02d\u2212\u2013", "-"))
_SPACED = r"[1-9][0-9]{0,2}(?:[ ][0-9]{3}(?![0-9]))+(?:[.,][0-9]+)?"
_MARKED = r"[0-9]+(?:[.,][0-9]+)*"
_NUMBER = {spaced: re.compile(rf"(?<![\w.,'])(?:{body})(?![0-9]|[.,'][0-9])")
           for spaced, body in ((False, _MARKED), (True, f"{_SPACED}|{_MARKED}"))}
# A number that is part of an expression: a fraction, a range, a product, a proportion. (Two columns are
# parted by a line end or by one blank.)
_GOES_ON = re.compile(r" [0-9]{1,2}/[0-9]| ?[¼-¾⅐-⅞]| x [0-9]|x[0-9]| ?× ?[0-9]| : [0-9]|:[0-9]"
                      r"| - [0-9]|-[0-9]|/[0-9]|\^")
_COMES_FROM = re.compile(r"(?:[0-9](?: x |x| ?× ?| : |:| - |-|/)|\^)$")
_RIGHT_GAP = re.compile(r"\)?\s?\)?\s?(?:(?:of|de)\s|d')?")
_LEFT_GAP = re.compile(r"\s?[(-]?\s?")
_HEADS = re.compile(r"(?:(?<![^\W\d_])(?:in|en)|[(,])\s?$", re.I)
_LONE = re.compile(r"[(,]\s?(?:(?:in|en)\s)?$", re.I)
_EXCEPT = re.compile(r"(?i)(?<![^\W\d_])(?:except|excepto|salvo)[^()]*$")
_PER_SHARE = re.compile(r"(?i)(?<![^\W\d_])(?:per|por)\s(?:\w+\s)?(?:share|acción|unit)(?![^\W\d_])")
_IN_PROSE = re.compile(r"(?i)(?<![^\W\d_])(?:of|to|by|for|from|at|was|were|is|than|de|a|por|en|fue|fueron"
                       r"|son)\s$")
NEAR = 6000  # characters around a number where a heading is of its table: a page; a section may be a book


@dataclass(frozen=True)
class Unit:
    start: int
    end: int
    said: frozenset[tuple[str, str | int]]  # ("currency", "EUR"), ("scale", 6), ("percent", ...)...
    wordy: bool  # a word («euros»), not a sign or a code («€», «EUR»)

    def has(self, kind: str) -> bool:
        return any(k == kind for k, _ in self.said)


@dataclass(frozen=True)
class Group:
    """Units of the text that belong to no number, one after another."""

    start: int
    end: int
    currency: str | None
    scale: int | None
    ratio: bool
    lone: bool  # «(euros)», «, euros»: a currency that says its row is in units of it
    shaped: bool  # it reads as a heading
    excepted: bool  # «(in millions, except shares, in thousands)»


@dataclass
class Number:
    start: int
    end: int
    whole: bool
    left: list[Unit] = field(default_factory=list)
    right: list[Unit] = field(default_factory=list)


def _units(text: str) -> list[Unit]:
    out = []
    for m in UNIT.finditer(text):
        said: set[tuple[str, str | int]] = set()
        for name in ("leadcur", "cur", "money", "other"):
            if m[name]:
                said.add(("currency", currency_of(m[name])))
        for name in ("lead", "tail", "short", "scale", "thousands"):
            if m[name]:
                word = " ".join(m[name].casefold().split()).rstrip(".")
                said.add(("scale", 3 if "000" in word else _SCALE[word]))
        if m["pence"]:
            said.add(("currency", "GBX"))
        if m["ratio"]:
            said.add(_UNIT.get(" ".join(m["ratio"].casefold().split()), ("times", "times")))
        if m["physical"]:
            said.add(("physical", physical_of(m["physical"])))
        if m["thing"]:
            said.add(("thing", m["thing"]))
        wordy = m["money"] is not None and bool(re.fullmatch(_WORDY, m["money"]))
        out.append(Unit(m.start(), m.end(), frozenset(said), wordy))
    return out


class Place:
    """A cited place, read once: ``text`` keeps its case and its line ends."""

    def __init__(self, text: str, spaced: bool = False):
        self.text = text.translate(MINUSES)
        self.units = _units(self.text)
        self.numbers = [Number(m.start(), m.end(), not _GOES_ON.match(self.text, m.end())
                               and not _COMES_FROM.search(self.text[max(0, m.start() - 4):m.start()]))
                        for m in _NUMBER[spaced].finditer(self.text) if m[0] != "000"]
        self._attach()

    def _attach(self) -> None:
        """Which units belong to which number (see the module). A bare year has none, and the same unit
        twice in a row is the heading of two columns."""
        numbers = [n for n in self.numbers if not YEAR.fullmatch(self.text[n.start:n.end])]
        items = sorted([*self.units, *numbers], key=lambda i: i.start)
        at = 0
        while at < len(items):
            run: list[Unit] = []
            number = items[at] if isinstance(items[at], Number) else None
            end = items[at].end
            i = at + 1 if number else at
            while i < len(items) and isinstance(items[i], Unit):
                gap = self.text[end:items[i].start]
                if not (_RIGHT_GAP.fullmatch(gap) if number or run else True):
                    break
                run.append(items[i])
                end = items[i].end
                i += 1
            after = items[i] if i < len(items) and isinstance(items[i], Number) and run \
                and _LEFT_GAP.fullmatch(self.text[end:items[i].start]) else None
            if len({u.said for u in run}) == len(run):
                mine = self._own_left(run) if after else []
                if number and mine and not (
                        any(u.has("currency") for u in number.left)
                        or self.text[mine[0].start - 1].isspace() and mine[-1].end == after.start):
                    mine = []  # «5 € 6»: the unit is of the first, unless it has its own or «€6» is one word
                if after:
                    after.left = mine
                if number:
                    number.right = run[:len(run) - len(mine)]
            at = max(i, at + 1)

    @staticmethod
    def _own_left(run: list[Unit]) -> list[Unit]:
        """The end of ``run`` that can stand before its number: a sign or a code of a currency, with its
        scale after it («€ 5», «EUR million 5»), never a word («(euros) 5» is the heading of a row)."""
        for i in range(len(run) - 1, -1, -1):
            if run[i].has("currency"):
                return [] if run[i].wordy else run[i:]
            if not run[i].has("scale"):
                return []
        return []

    @cached_property
    def groups(self) -> list[Group]:
        taken = {id(u) for n in self.numbers for u in (*n.left, *n.right)}
        out: list[Group] = []
        run: list[Unit] = []
        same: set[int] = set()
        free = [u for u in self.units if id(u) not in taken]
        for a, b in zip(free, free[1:], strict=False):  # the same words over two columns
            if a.said == b.said and self._near(a, b):
                same.update((id(a), id(b)))
        for a, b, c in zip(free, free[1:], free[2:], strict=False):  # «$ million $ million»
            if a.said == c.said and self._near(a, b) and self._near(b, c):
                same.update((id(a), id(b), id(c)))

        def close() -> None:
            if not run:
                return
            said = [pair for u in run for pair in u.said]
            currency = next((v for k, v in said if k == "currency"), None)
            scales = [v for k, v in said if k == "scale"]
            left, right = self.text[max(0, run[0].start - 120):run[0].start], self.text[run[-1].end:][:1]
            heads = bool(_HEADS.search(left)) or right == ")" or any(id(u) in same for u in run) \
                or currency is not None and bool(_YEARS.match(self.text, run[-1].end))
            out.append(Group(run[0].start, run[-1].end, currency, sum(scales) if scales else None,
                             any(k == "percent" for k, _ in said), bool(_LONE.search(left)),
                             heads or currency is not None and bool(scales), bool(_EXCEPT.search(left))))
            run.clear()

        for unit in free:
            kinds = {k for u in run for k, _ in u.said}
            if run and (not self._near(run[-1], unit) or "currency" in kinds and unit.has("currency")
                        or "scale" in kinds and unit.has("scale")):
                close()
            run.append(unit)
        close()
        return out

    def _near(self, a: Unit, b: Unit) -> bool:
        return bool(re.fullmatch(r"\s?(?:(?:of|de)\s|d')?", self.text[a.end:b.start]))


# ---- comma, point and blank ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Style:
    decimal: str | None  # the decimal mark, "." or ","; ``None``: it cannot be told
    spaced: bool  # a blank parts the thousands


_VOTER = re.compile(r"(?<![\w.,'/-])([0-9]+(?:[.,][0-9]+)+)(?![0-9/]|[.,'][0-9])(\s?(?:%|x(?!\w)|bps))?")
_SPACE_GROUPS = re.compile(rf"(?<![\w.,']){_SPACED}(?![0-9]|[.,'][0-9])")


def _votes(text: str) -> tuple[Counter, int]:
    """The decimal mark each number of ``text`` shows, and by how many the thousands parted with a blank
    outnumber those parted with a mark. «1.884» shows nothing, nor does a ratio of three decimals."""
    votes: Counter = Counter()
    marked = 0
    for m in _VOTER.finditer(text):
        for decimal, thousands in ((".", ","), (",", ".")):
            d, t = re.escape(decimal), re.escape(thousands)
            grouped = re.fullmatch(rf"[0-9]{{1,3}}(?:{t}[0-9]{{3}})+(?:{d}[0-9]+)?", m[1])
            marked += bool(grouped)
            if re.fullmatch(rf"[0-9]{{1,3}}(?:{t}[0-9]{{3}})+{d}[0-9]+|[0-9]{{1,3}}(?:{t}[0-9]{{3}}){{2,}}"
                            rf"|(?:0|[0-9]{{4,}}){d}[0-9]+|[0-9]+{d}(?:[0-9]{{1,2}}|[0-9]{{4,}})", m[1]) \
                    or not m[2] and re.fullmatch(rf"[1-9][0-9]{{1,2}}{t}[0-9]{{3}}", m[1]):
                votes[decimal] += 1
    return votes, len(_SPACE_GROUPS.findall(text)) - marked


def style_of(document: str, place: str) -> Style:
    """How the numbers are written: as most of the document writes them, and the cited place if it is even."""
    decimal, spaced = None, False
    for votes, lead in (_votes(place), _votes(document)):  # the document last: it decides
        if votes["."] != votes[","]:
            decimal = "." if votes["."] > votes[","] else ","
        if lead:
            spaced = lead > 0
    return Style(decimal, spaced)


def readings(body: str) -> list[tuple[Decimal, int, str, str]]:
    """``(value, decimals, thousands mark, decimal mark)`` of each way ``body`` reads (a mark the reading
    does not use is ``""``): the comma parts thousands and the point is the decimal mark, or the other way."""
    body = body.replace(" ", "")
    out: list[tuple[Decimal, int, str, str]] = []
    for thousands, decimal in ((",", "."), (".", ",")):
        t, d = re.escape(thousands), re.escape(decimal)
        if not re.fullmatch(rf"(?:[1-9][0-9]{{0,2}}(?:{t}[0-9]{{3}})+|[0-9]+)(?:{d}[0-9]+)?", body):
            continue
        plain = body.replace(thousands, "").replace(decimal, ".")
        value = Decimal(plain)
        if value not in [o[0] for o in out]:
            out.append((value, len(plain.partition(".")[2]), thousands if thousands in body else "",
                        decimal if decimal in body else ""))
    return out


def values(body: str, style: Style, ratio: bool) -> list[tuple[Decimal, int]]:
    """The readings of ``body`` (value, decimals) its document allows: more than one only when nothing
    says which mark parts the thousands. A ratio is then read with decimals: 1.875 % is no 1875 %."""
    found = readings(body)
    if len(found) > 1 and (style.decimal or ratio):
        found = [r for r in found if (r[3] == style.decimal if style.decimal and r[3] else
                                      r[2] != style.decimal if style.decimal else r[3])]
    return [(value, places) for value, places, _, _ in found]


# ---- the evidence --------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Said:
    """What the source says of a number, by where it says it: beside it, in the passage, in the headings."""

    negative: bool | None  # ``None``: it cannot be told
    units: frozenset[tuple[str, str | int]]  # attached to the number, its scale apart
    scale: int | None  # attached to it; 0 when its unit is and no scale is
    passage: tuple[Group, ...]
    before: int  # where the number starts: a row is named before its numbers
    per_share: bool
    around: tuple[Group, ...]
    loose: frozenset[tuple[str, str | int]]  # units of the passage that no number of it has


def _sign(text: str, number: Number) -> bool | None:
    start = number.left[0].start if number.left else number.start
    end = number.right[-1].end if number.right else number.end
    inside = "".join(" " if any(u.start <= i < u.end for u in number.left) else text[i]
                     for i in range(start, number.start))
    before = text[max(0, start - 24):start]
    bare = (before + inside).rstrip()
    if bare.endswith(("<", ">", "~", "≤", "≥", "±", "≈")):  # a bound: it would be lost
        return None
    if bare.endswith("("):
        closed = text[number.end:].lstrip()[:1] == ")" or text[end:].lstrip()[:1] == ")"
        if not closed and number.right and re.match(r"[^()]*[^\W\d_][^()]*\)", text[end:]):
            return False  # «(358 million euros in 2023)»: a remark in brackets, not a negative
        return True if closed else None
    if bare.endswith("-"):
        glued = before.endswith("-") or text[number.start - 1] == "-"
        return True if glued and (len(bare) == 1 or not re.search(r"[^\s(]-$", bare) or
                                  bool(inside.strip())) else None
    if word := re.search(r"(?i)(?<![^\W\d_])(minus|menos|less|negative|negativ[oa]s?(?:\sde)?)$", bare):
        rest = bare[:word.start()].rstrip()
        if re.search(r"(?i)(?<![^\W\d_])(?:al|lo|cuando|no)$", rest):
            return False
        return True if word[1].casefold() in ("minus", "menos") and not rest[-1:].isdigit() else None
    if re.match(r"-(?![A-Za-z])", text[number.end:number.end + 2]):
        return None
    return False


def said_of(place: Place, number: Number, start: int, end: int) -> Said:
    """What ``place`` says of ``number``, cited in the passage ``place.text[start:end]``."""
    text = place.text
    attached = [pair for u in (*number.left, *number.right) for pair in u.said]
    units = frozenset(pair for pair in attached if pair[0] != "scale")
    scales = {v for k, v in attached if k == "scale"}
    first = number.left[0].start if number.left else number.start
    # «60 MW», «12,5 euros», «fees of €950,000»: the amount is written in full
    in_full = any(k != "currency" for k, _ in units) or any(u.wordy for u in number.right) \
        or bool(units) and bool(_IN_PROSE.search(text[max(0, first - 12):first]))
    scale = sum(scales) if scales else 0 if in_full else None
    inside = [n for n in place.numbers if start <= n.start and n.end <= end]
    taken = {pair for n in inside for u in (*n.left, *n.right) for pair in u.said}
    loose = {pair for u in place.units if start <= u.start and u.end <= end for pair in u.said} - taken
    return Said(_sign(text, number), units, scale,
                tuple(g for g in place.groups if start <= g.start and g.end <= end and g.shaped),
                number.start, bool(_PER_SHARE.search(text[start:number.start])),
                tuple(g for g in place.groups if g.shaped and abs(g.start - number.start) <= NEAR),
                frozenset(loose))


def currencies(groups: Iterable[Group], scaled: bool) -> set[str]:
    """The currencies ``groups`` give an amount: the one of a scale before a currency alone, and no cents
    for an amount in thousands or more."""
    groups = [g for g in groups if g.currency and not (scaled and (g.excepted or g.currency in MINOR))]
    if scaled and any(g.scale for g in groups):
        groups = [g for g in groups if g.scale]
    return {g.currency for g in groups}


def scales(groups: Iterable[Group], count: bool) -> set[int]:
    """The scales ``groups`` give an amount of money, or a count: «in millions of euros» is not of the staff,
    and «except shares, in thousands» is not of the money."""
    return {g.scale for g in groups if g.scale is not None and not (g.currency if count else g.excepted)}


def scales_in_passage(said: Said, count: bool) -> set[int]:
    lone = any(g.lone and g.scale is None and g.currency and g.end <= said.before for g in said.passage)
    found = scales(said.passage, count)
    return found | ({0} if said.per_share or lone and not found else set())
