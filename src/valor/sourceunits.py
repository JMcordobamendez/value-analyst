"""What a source says of a number it prints: its value, its sign, its currency, its scale and its unit.

One rule, and everything that is not evidence is refused (decision 0019). A unit is *attached* to a number
when only blanks part them («€290.0 million», «SEK 5», «60 MW»); any other is of the text around: of a
heading when it has the shape of one («in millions of euros», «$ million» repeated over its columns, «(in
euro)»), and of nothing in the prose. A figure takes its currency and its scale from what is attached to its
number; else from the headings in the passage; else from those of the page the marker names; else from those
of the cited place. The first of these that says something decides, and two different things there prove
neither. A row that speaks of a share, or names a ratio or a count, is not in the scale of its table.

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
SHORT_SCALES = {"m": 6, "mm": 6, "k": 3, "t": 3, "th": 3, "b": 9, "md": 9, "mds": 9, "tn": 12}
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

_CAPITALS = frozenset(("IRR", "ALL", "TOP"))  # codes that a source in capitals prints as words

_L = r"(?<![^\W\d_])"  # no letter before
_R = r"(?![\w²³])"
_WORDY = rf"(?i:{any_of(w for words in CURRENCY_WORDS.values() for w in words)})"
_SYMBOL = rf"(?:{any_of(SYMBOLS)}|[\u20a0-\u20c0])"
_CODE = rf"(?:{any_of(ISO)})"
_READ = rf"(?!(?:{any_of(_CAPITALS)}){_R})"  # what the source writes: a note never writes them
_SHORT = r"(?i:mm|mds?|th\.?|tn|[mkb])"
CURRENCY = rf"(?:{_WORDY}{_R}|{_CODE}{_R}|{_SYMBOL})"  # as either side writes one
PHYSICAL_WORDS = rf"(?:{any_of(w for s, _ in PHYSICAL.values() for w in s)}|" \
                 rf"(?i:{any_of(w for _, words in PHYSICAL.values() for w in words)}))"
UNIT = re.compile(
    rf"{_L}{_READ}(?:(?P<lead>{_SHORT}|T(?=EUR|€))[ ]?"  # M€, kEUR, TEUR, Md €
    rf"(?P<leadcur>{_CODE}{_R}|{_SYMBOL}|euros?{_R})"
    rf"|{_L}(?P<cur>{_CODE}|{_SYMBOL})(?:[ ]?(?P<tail>{_SHORT}|'?000(?:,000|s)?){_R})"  # €m, EURm, £'000
    rf"|{_L}(?P<money>{CURRENCY}))"
    rf"|{_L}(?P<other>[A-Z]{{1,3}}\$)"  # a dollar of a country that is not listed
    r"|(?P<thousands>(?<![0-9])'000(?:,000|s)?(?!\w))"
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
_DATE = re.compile(rf"(?:[0-9]{{1,2}}\.[0-9]{{1,2}}\.)?(?:{YEAR.pattern})")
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
_ROW_GOES_ON = re.compile(r" [^\W\d_]")
_BEFORE_ONLY = re.compile(r"[A-Z]{0,3}[$£]")  # it is always of the number after it
_LEFT_GAP = re.compile(r"\s?[(-]?\s?")
_IN = re.compile(r"(?i)(?<![^\W\d_])(?:in|en)\s$")
_OPENS = re.compile(r"(?i)\(\s?(?:(?:in|en)\s)?$"
                    r"|(?<![^\W\d_])(?:cifras|importes|amounts?|figures|"
                    r"expresad[oa]s?|expressed|stated|presented)\s(?:in|en)\s$")
_CLOSES = re.compile(r"\s?(?:[),;(\n0-9]|$)|\s(?:per|por)\s")
_ROW_CURRENCY = re.compile(r"\s?(?:[)(\n0-9]|$)")  # «EARNINGS PER SHARE, euros (10) 1.884»
_OF_A_NOUN = re.compile(r"\s(?:of|de)\s[^\W\d_]")  # «in thousands of homes»
# «twenty million euros», «varios millones de euros»: an amount in words, not a heading.
_AMOUNT = re.compile(r"(?i)(?<![^\W\d_])(?:an?|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
                     r"twelve|\w+teen|\w+ty|hundreds?|several|some|few|many|half|un|dos|tres|cuatro|cinco|seis|siete|ocho|"
                     r"nueve|diez|once|doce|\w+nta|\w+nte|cien|\w*cientos|varios|algunos|unos|pocos|muchos|medio)$")
_EXCEPT = re.compile(r"(?i)(?<![^\W\d_])(?:except|excepto|salvo)(?P<what>[^()]*)$")
_EXCEPTS = re.compile(r"(?i)^[^()\n]*?(?<![^\W\d_])(?:except|excepto|salvo)(?P<what>[^()]*)")
_PER_SHARE = re.compile(r"(?i)(?<![^\W\d_])(?:(?:per|por)[\s-](?:\w+[\s-]){0,2}(?:share|acción|unit|"
                        r"rsu|option|opción|right|derecho|ads|título|participación)"
                        r"|(?-i:EPS|BPA))(?![^\W\d_])")
_OF_A_NUMBER = re.compile(rf"(?<!{YEAR.pattern})(?<=[0-9])[ ]?(?:{CURRENCY})?[ ]$")  # «0.50 euros per share»
_SHARES = re.compile(r"(?i)(?<![^\W\d_])(?:shares?|acciones|títulos|rsus)(?![^\W\d_])")
# «417,456 treasury shares»: with no word between, ``THINGS`` has it.
_SHARES_AFTER = re.compile(r"(?i)\s(?:(?:treasury|own|new|ordinary|common|preferred|preference|existing)"
                           r"\s){1,3}shares(?![^\W\d_])")
# The words of a row that is one more of the title above it («Earnings per share / Basic 0.93 / Diluted»).
_SAME_TITLE = re.compile(
    r"(?i)(?:\w{1,2}|basic|diluted|undiluted|básic[oa]|diluid[oa]|reported|underlying|adjusted|ajustad[oa]|from|for|"
    r"and|continuing|discontinued|operations|operaciones|actividades|continuadas|interrumpidas|notes?|notas?|"
    r"euros?|eur|usd|gbp|chf|dollars?|cents?|year|years|ended|ejercicio|january|february|march|april|may|june|"
    r"july|august|september|october|november|december|enero|febrero|marzo|abril|mayo|junio|julio|agosto|"
    r"septiembre|octubre|noviembre|diciembre)")
# A row whose number is a ratio, if it is as small as one, or a count.
_RATIO_ROW = re.compile(r"(?i)(?<![^\W\d_])(?:ltv|ratio|margin|margen|rate|tasa|tipo|yield|occupancy|"
                        r"ocupación|percentage|porcentaje|roe|roce|roic|price|precio|cotización|nominal|par\svalue)(?![^\W\d_])")
_DERIVATIVE = re.compile(r"(?i)deriva|swap|hedg|cobertura")
_COUNT_ROW = re.compile(r"(?i)^\W*(?:(?:average|total|media|weighted\saverage)\s)*(?:number\sof|"
                        r"número\s(?:medio\s(?:ponderado\s)?)?de|n[.º°]+\sde|rsus|employees|empleados|"
                        r"shares\sin\sissue|headcount|plantilla|weighted\saverage)(?![^\W\d_])")
_IN_PROSE = re.compile(r"(?i)(?<![^\W\d_])(?:of|to|by|for|from|at|was|were|is|than|de|a|por|en|fue|fueron"
                       r"|son)\s$")
_GOES_ON_IN_PROSE = re.compile(r"[,.;]?\s[a-záéíóúñ]")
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
    shaped: bool  # it reads as a heading
    excepted: bool  # «(in millions, except shares, in thousands)»: the second
    of_share: bool  # «earnings per share (in euro)»
    thing: bool  # «in thousands of shares»
    shares: bool | None  # what «except» says of the shares: True, their scale is this one; False, it is not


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
                said.add(("scale", 3 * word.count("000") or _SCALE[word]))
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

    def __init__(self, text: str, spaced: bool = False, hollow: bool = False):
        self.text = text.translate(MINUSES)
        self.hollow = hollow  # its lone dash is an empty cell
        self.units = _units(self.text)
        self.numbers = [Number(m.start(), m.end(), not _GOES_ON.match(self.text, m.end())
                               and not _COMES_FROM.search(self.text[max(0, m.start() - 4):m.start()]))
                        for m in _NUMBER[spaced].finditer(self.text) if m[0] not in ("000", "000,000")]
        self._attach()

    def _attach(self) -> None:
        """Which units belong to which number (see the module). A year or a date has none, and the same unit
        twice in a row is the heading of two columns."""
        numbers = [n for n in self.numbers if not _DATE.fullmatch(self.text[n.start:n.end])]
        items = sorted([*self.units, *numbers], key=lambda i: i.start)
        at = 0
        while at < len(items):
            run: list[Unit] = []
            number = items[at] if isinstance(items[at], Number) else None
            end = items[at].end
            i = at + 1 if number else at
            while i < len(items) and isinstance(items[i], Unit):
                gap = self.text[end:items[i].start]
                if not (_RIGHT_GAP.fullmatch(gap) if number or run else True) \
                        or number and not run and "\n" in gap and _ROW_GOES_ON.match(self.text, items[i].end):
                    break  # «35,947 / % of net sales»: the next row
                run.append(items[i])
                end = items[i].end
                i += 1
            after = items[i] if i < len(items) and isinstance(items[i], Number) and run \
                and _LEFT_GAP.fullmatch(self.text[end:items[i].start]) else None
            if len({u.said for u in run}) == len(run):
                mine = self._own_left(run) if after else []
                if number and mine and not (
                        any(u.has("currency") for u in number.left)
                        or self.text[mine[0].start - 1].isspace() and mine[-1].end == after.start
                        or _BEFORE_ONLY.match(self.text, mine[0].start)):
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
            left, right = self.text[max(0, run[0].start - 160):run[0].start], self.text[run[-1].end:][:200]
            excepted, excepts = _EXCEPT.search(left), _EXCEPTS.search(right)
            about = excepted or excepts
            shares = bool(excepted) if about and _SHARES.search(_PER_SHARE.sub("", about["what"])) else None
            out.append(Group(run[0].start, run[-1].end, currency, sum(scales) if scales else None,
                             any(id(u) in same for u in run) or self._heads(run, left, right),
                             bool(excepted), bool(_PER_SHARE.search(re.split(r"[0-9)]", left)[-1])
                                                  or _PER_SHARE.match(right.lstrip())),
                             any(k in ("thing", "physical") for k, _ in said) and not currency, shares))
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
        between = r"(?i)\s?(?:(?:of|de)\s|d')?"
        if a.has("currency") and b.has("scale") and not b.has("currency"):
            between += r"|\s(?:in|en)\s"  # «dollars in millions»
        return bool(re.fullmatch(between, self.text[a.end:b.start]))

    def _heads(self, run: list[Unit], left: str, right: str) -> bool:
        """Whether units that no number has read as a heading: «in millions», «(euros)», «Miles de euros»,
        «EUR 2024 2023». In the prose («denominated in US dollars», «several million euros») they do not."""
        currency, scale = (any(u.has(kind) for u in run) for kind in ("currency", "scale"))
        if currency and _YEARS.match(right):
            return True
        if not scale:
            return bool(_OPENS.search(left) and _CLOSES.match(right)
                        or re.search(r",\s?$", left) and _ROW_CURRENCY.match(right))
        if _IN.search(left):
            return not _OF_A_NOUN.match(right)
        if re.search(r"[(,]\s?$", left):
            return True
        first, sign = self.text[run[0].start], run[0].has("currency") and not run[0].wordy
        before = re.search(r"[^\W\d_]+(?=\s*$)", left)
        if not currency and not right.startswith(")") or before and _AMOUNT.search(before[0]):
            return False
        # «€ million» is no prose; «million euros» is, after a word in small letters
        return not before or sign or first.isupper() or not before[0].islower()

    @cached_property
    def of_rows(self) -> str | None:
        """The currency that the numbers of the place have, if it is one and a table prints it («$ 298,085»,
        in the first row of a statement): the rows without a sign are in it too."""
        tables, found = False, set()
        for n in self.numbers:
            money = {v for u in (*n.left, *n.right) for k, v in u.said if k == "currency"} - MINOR
            found |= money
            tables = tables or bool(money) and not n.right and not in_full(self.text, n) \
                and not any(u.has("scale") for u in n.left)
        return found.pop() if tables and len(found) == 1 else None


# ---- comma, point and blank ----------------------------------------------------------------------------

@dataclass(frozen=True)
class Style:
    decimal: str | None  # the decimal mark, "." or ","; ``None``: it cannot be told
    spaced: bool  # a blank parts the thousands
    hollow: bool = False  # its negatives are in brackets, and a lone dash is an empty cell


_NEGATIVE = re.compile(r"\([^\W\d_€$£¥]{0,3}[€$£¥]?\s?[0-9]{1,3}(?:[., ][0-9]{3})+(?:[.,][0-9]+)?\s?\)")
_GLUED_MINUS = re.compile(r"(?<![\w)%/.-])-[0-9]")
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
    """How the numbers are written: as the cited place writes them if it is clear (three numbers or more, and
    none against); else as most of the document does, unless all the place shows is against it."""
    decimal, spaced = None, False
    here = _votes(place)
    for votes, lead in (here, _votes(document)):
        if votes["."] != votes[","]:
            decimal = "." if votes["."] > votes[","] else ","
        if lead:
            spaced = lead > 0
    if len(here[0]) == 1:
        (own, count), = here[0].items()
        decimal = own if count >= 3 or own == decimal else None
    plain = document.translate(MINUSES)
    return Style(decimal, spaced, bool(_NEGATIVE.search(plain)) and not _GLUED_MINUS.search(plain))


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
    scale: int | None  # attached to it; 0 when its unit is and it is written in full
    alone: bool  # its currency is, and no more: in full unless something else is said
    passage: tuple[Group, ...]
    around: tuple[Group, ...]
    loose: frozenset[tuple[str, str | int]]  # units of the passage that no number of it has
    ratio: bool  # the passage has a «%» before the number, of no number
    share: int | None  # where its row or the title above speaks of a share, from the start of the passage
    odd: bool  # its row names a ratio, a price or a count, or it alone has decimals: no unit says which
    shares: bool  # it counts shares, says the word after it, and no scale does
    of_rows: str | None  # the currency of the other numbers of the place


def in_full(text: str, number: Number) -> bool:
    """Whether the prose writes the amount in full: «12,5 euros», «fees of €950,000»."""
    first = number.left[0].start if number.left else number.start
    return any(u.wordy for u in number.right) \
        or bool(number.left or number.right) and bool(_IN_PROSE.search(text[max(0, first - 12):first]))


def _labels(text: str, end: int) -> Iterable[tuple[int, int]]:
    """The stretches of words before ``end`` that numbers part, the nearest first."""
    low = max(0, end - 400)
    while last := re.search(r"[^\W\d_][\W\d_]*$", text[low:end]):
        stop = low + last.start() + 1
        digit = re.search(r"[0-9][^0-9]*$", text[low:stop])
        end = low + digit.start() + 1 if digit else low
        yield end, stop


def _share_title(text: str, end: int) -> int | None:
    """Where the row of the number at ``end``, or the title it is a row of, speaks of a share."""
    for start, stop in _labels(text, end):
        for m in reversed([*_PER_SHARE.finditer(text, start, stop)]):
            before = text[max(0, m.start() - 160):m.start()]
            if not _EXCEPT.search(before) and not (m[0][0] in "pP" and _OF_A_NUMBER.search(before)) \
                    and not re.match(r"[^\W\d_]*[.;]\s", text[m.end():stop + 2]):
                return m.start()
        if not all(_SAME_TITLE.fullmatch(w) for w in re.findall(r"[^\W\d_]+", text[start:stop])):
            return None
    return None


def _odd(text: str, number: Number) -> bool:
    """Whether the row of the number names a ratio or a count."""
    label = next((text[a:b] for a, b in _labels(text, number.start) if b - a > 2), "")
    row = next((line for line in reversed(label.split("\n")) if re.search(r"[^\W\d_]", line)), "")
    small = re.fullmatch(r"[0-9]{1,3}(?:[.,][0-9]{1,2})?", text[number.start:number.end])
    return bool(small and _RATIO_ROW.search(row) and not _DERIVATIVE.search(row) or _COUNT_ROW.search(row))


def _lone_decimals(place: Place, number: Number) -> bool:
    """Whether it has one or two decimals among amounts in groups of thousands that have none: a price in a
    table of totals («379.093 2 9,64 3.656»)."""
    if not re.search(r"[.,][0-9]{1,2}$", place.text[number.start:number.end]):
        return False
    near = (place.text[n.start:n.end] for n in place.numbers if abs(n.start - number.start) <= NEAR)
    totals = [body for body in near if re.match(r"[0-9]{1,3}[., ][0-9]{3}(?![0-9])", body)]
    return len(totals) > 1 and not any(re.search(r"[.,][0-9]{1,2}$", body) for body in totals)


def _sign(text: str, number: Number, hollow: bool) -> bool | None:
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
        if re.search(r"[^\W\d_]-\s+$", before + inside):
            return False  # «Changes in working capital- 113,519»: the dash ends the label
        if hollow and re.search(r"(?:^|\s)-\s$", text[max(0, start - 3):start]):
            return False
        glued = before.endswith("-") or text[number.start - 1] == "-"
        return True if glued and (len(bare) == 1 or not re.search(r"[^\s(]-$", bare) or
                                  bool(inside.strip())) else None
    if word := re.search(r"(?i)(?<![^\W\d_])(minus|menos|less|negative|negativ[oa](?:s?\sde)?)$", bare):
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
    after = number.right[-1].end if number.right else number.end
    full = any(k != "currency" for k, _ in units) or in_full(text, number) \
        or bool(_PER_SHARE.match(text, after + text.startswith(" ", after)))  # «EUR 9.80 per share»
    inside = [n for n in place.numbers if start <= n.start and n.end <= end]
    taken = {pair for n in inside for u in (*n.left, *n.right) for pair in u.said}
    has = {id(u) for n in place.numbers for u in (*n.left, *n.right)}
    within = [u for u in place.units if start <= u.start and u.end <= end]
    share = _share_title(text, number.start)
    shares = any(pair in units for pair in (("thing", "shares"), ("thing", "acciones"), ("thing", "títulos")))
    return Said(_sign(text, number, place.hollow), units, sum(scales) if scales else 0 if full else None,
                any(k == "currency" for k, _ in units) and
                bool(number.right or _GOES_ON_IN_PROSE.match(text, after)),
                tuple(g for g in place.groups if start <= g.start and g.end <= end and g.shaped),
                tuple(g for g in place.groups if g.shaped and abs(g.start - number.start) <= NEAR),
                frozenset({pair for u in within for pair in u.said} - taken),
                any(u.has("percent") and id(u) not in has and u.end <= number.start for u in within),
                None if share is None else share - start, _odd(text, number) or _lone_decimals(place, number),
                not scales and (shares or bool(_SHARES_AFTER.match(text, after))), place.of_rows)


def currencies(groups: Iterable[Group], scaled: bool, share: bool) -> set[str]:
    """The currencies ``groups`` give an amount: those of an amount per share only to one, and no cents for an
    amount in thousands or more."""
    groups = [g for g in groups if g.currency and not (scaled and (g.excepted or g.currency in MINOR))]
    return {g.currency for g in groups if share or not g.of_share}


def scales(groups: Iterable[Group]) -> set[int]:
    """The scales ``groups`` give an amount of money. A currency and no scale says that it is in units."""
    groups = [g for g in groups if not g.excepted and not g.thing]
    return {g.scale for g in groups if g.scale is not None} \
        or {0 for g in groups if g.currency and not g.of_share}


def scales_of_things(groups: Iterable[Group], shares: bool) -> set[int]:
    """The scales ``groups`` give a count or a physical unit: «in millions of euros» is not of the staff, and
    «in millions, except number of shares, in thousands» says the one of the shares."""
    out: set[int] = set()
    but = False
    for g in groups:
        if g.scale is None:
            continue
        if g.excepted:
            if shares and g.shares:
                out.add(g.scale)
        elif shares and g.shares is False:
            but = True
        elif not g.currency:
            out.add(g.scale)
    return out or ({0} if but else set())
