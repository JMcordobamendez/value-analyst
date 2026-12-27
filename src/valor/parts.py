"""The parts of a general company (spec of the sum of the parts, A and B), recorded with
``valor group-part``. A part is what the report calls it, with its method, value and what the balance sheet
has for it, each figure read on a page with the passage that prints it, checked as a printed measure is.

That a figure is of this part and of this date is a judgement; the engine checks what is literal: the
passages, the figures in them, that the date quoted is the close, that value, shares and price agree, and that
the carrying amounts fit in their balance line. A multiple, a discounted cash flow or a target is not a
method."""

from __future__ import annotations

import json
import re
import sqlite3
import unicodedata
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field, replace
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from itertools import groupby
from pathlib import Path
from types import MappingProxyType
from typing import Any

from valor.calc import Grid
from valor.kinds import spec as kind_spec
from valor.metrics.blocks import CASH, ev_cash_lines
from valor.model import Source
from valor.pagequote import (
    MAX_QUOTES,
    SEPARATORS,
    PageQuoteError,
    check_on_page,
    check_quotes,
    check_typed,
    figure_runs,
    fold,
    grouped_row,
)
from valor.pdf import text as pdf_text
from valor.printed import (
    BACKS,
    FIGURE,
    MINUS,
    Part,
    PrintedMeasureError,
    _check_definition,
    _check_figure,
    _check_typed_text,
    _only_negative,
    _placed,
    _quoted_on,
)
from valor.quote import PENCE
from valor.realestate import Kind
from valor.runfile import sha256_file
from valor.sharecount import quoted_marks
from valor.stakes import INVESTMENT_PROPERTY, financial_ceiling, financial_line
from valor.store import Company, Store

METHODS = ("market", "appraised", "stated", "book")
VALUED = METHODS[:3]
HELD = ("consolidated", "associate", "financial", "property")
LENDER = ("none", "material", "unknown")
SCALES = {"units": 1, "thousands": 10**3, "millions": 10**6, "billions": 10**9}
MONEY = ("value", "carrying", "less", "group_goodwill", "adjusted")
COUNTS = ("shares", "issued", "treasury")
TYPED = ("price", "share")
# balance lines that cannot hold a part, for the ceiling of one with no line of its own tagged
NOT_A_HOLDER = ("cash", "liquid_investments", "restricted_cash", "client_funds_assets", "trade_receivables",
                "inventories", "rou_assets", "goodwill", "other_intangibles", "associates_investments")
FIT = Decimal("1.005")  # the rounding of several printed figures
# Where the balance sheet has a part that more than one line can hold: asked, never guessed
LINES = {"financial": ("noncurrent", "liquid", "current", "unknown"),
         "property": ("investment_property", "plant", "unknown")}
# a number of shares below this, under a scale of money, may well be in thousands or millions: it says which
SHORT_COUNT = 10_000_000
# what follows, and what comes before, a price printed in pence. GBp is told from GBP by its small p
_PENCE_AFTER = re.compile(r"\s*\(?(?:[pP](?!\w)|GBp(?!\w)|(?i:gbx|pence|penny)(?!\w))")
_PENCE_BEFORE = re.compile(r"(?<!\w)(?:GBp|(?i:gbx|pence|penny)|[pP](?=\)))\)?\s*:?\s*$")
# the codes and symbols a price may be quoted with, and the currencies each may be. A bare «$» is a
# dollar or a peso, «¥» a yen or a yuan
_DOLLARS = frozenset("USD CAD AUD HKD NZD SGD MXN ARS CLP COP".split())
_YUAN = frozenset("CNY CNH".split())
_SYMBOLS = {"US$": {"USD"}, "HK$": {"HKD"}, "CA$": {"CAD"}, "C$": {"CAD"}, "AU$": {"AUD"}, "A$": {"AUD"},
            "NZ$": {"NZD"}, "S$": {"SGD"}, "R$": {"BRL"}, "$": _DOLLARS, "€": {"EUR"}, "£": {"GBP"},
            "¥": {"JPY", *_YUAN}}
_CODES = ("EUR USD GBP CHF SEK NOK DKK ISK JPY CNY CNH RMB HKD CAD AUD NZD SGD BRL MXN ARS CLP COP ZAR INR "
          "KRW TWD PLN CZK HUF RON TRY ILS PHP UYU DOP CUP BOB PEN RUB AED SAR THB IDR MYR VND").split()
_PREFIXED = "|".join(re.escape(s) for s in _SYMBOLS if s[0].isalpha())
# a code as a header writes it, with the scale before or after it: «MSEK», «TEUR», «mUSD», «SEKm», «USDmn»;
# in small letters or with one capital, only the common ones
_CODE_MARK = re.compile(rf"(?:bn|[MTkm])?({'|'.join(_CODES)}|(?:[Uu]sd|[Ee]ur|[Gg]bp|[Cc]hf|[Ss]ek|[Nn]ok|"
                        r"[Dd]kk|[Jj]py|[Cc]ad|[Aa]ud|[Hh]kd|[Cc]ny))(?:mn|bn|[mMk])?")
# the currencies a report may name in words, the longer names first
_WORDS = tuple((re.compile(pattern, re.I), currencies) for pattern, currencies in (
    (r"(?:US|U\.S\.) dollars?|d[óo]lar(?:es)? (?:estadounidenses?|americanos?)", {"USD"}),
    (r"hong kong dollars?|d[óo]lar(?:es)? de hong kong", {"HKD"}),
    (r"canadian dollars?|d[óo]lar(?:es)? canadienses?", {"CAD"}),
    (r"australian dollars?|d[óo]lar(?:es)? australianos?", {"AUD"}),
    (r"new zealand dollars?|d[óo]lar(?:es)? neozelandeses", {"NZD"}),
    (r"singapore dollars?|d[óo]lar(?:es)? de singapur", {"SGD"}),
    (r"dollars?|d[óo]lar(?:es)?", _DOLLARS),
    (r"pounds?(?: sterling)?|libras?(?: esterlinas?)?|sterling", {"GBP"}),
    (r"swiss francs?|francos? suizos?|francs?|francos?", {"CHF"}),
    (r"euros?", {"EUR"}),
    (r"swedish kron(?:or|a)|coronas? suecas?|kronor", {"SEK"}),
    (r"norwegian kron(?:er|e)|coronas? noruegas?", {"NOK"}),
    (r"danish kron(?:er|e)|coronas? danesas?", {"DKK"}),
    (r"kron(?:er|e|a)|coronas?", {"NOK", "DKK", "SEK", "ISK", "CZK"}),
    (r"yen(?:es)?", {"JPY"}),
    (r"yuan(?:es)?|renminbi", _YUAN),
    (r"pesos? (?:mexicanos?|argentinos?|chilenos?|colombianos?)|(?:mexican|argentin(?:e|ian)|chilean|"
     r"colombian) pesos?", {"MXN", "ARS", "CLP", "COP"}),
    (r"reales brasile[ñn]os|brazilian reals?|reais", {"BRL"}),
    (r"icelandic kr[óo]n(?:a|ur)|kr[óo]nur|króna", {"ISK"}),
    (r"(?:philippine|filipino) pesos?|pesos? filipinos?", {"PHP"}),
    (r"rupees?|rupias?", {"INR"}),
    (r"zloty|zlotys|zlotis?", {"PLN"})))
# words that do not say which currency they are of: a record in one of these may carry them, no other. «kr» is
# always a currency; «pesos» and «reales» are also weights and real assets, so only beside a figure or where
# a unit of account is said
_PESO_CURRENCIES = frozenset("MXN ARS CLP COP PHP UYU DOP CUP BOB".split())
_KRONOR = frozenset("SEK NOK DKK ISK".split())
_UNCLEAR = {**dict.fromkeys(("peso", "pesos", "ps."), _PESO_CURRENCIES), "reales": frozenset({"BRL"}),
            **dict.fromkeys(("kr", "tkr", "mkr", "kkr", "skr", "nkr", "dkr"), _KRONOR)}
_COUNTED_IN = "|".join(rf"(?<={words} )" for words in
                       ("en", "in", "millones de", "miles de", "millions of", "thousands of"))
# a peso that is a weight: «peso en cartera 35%», «20.00 peso 35%», «peso of the portfolio»
_PESOS = (r"(?:pesos?|reales)(?!\s*:?\s*\d[\d.,]*\s*%|\s+(?:en|in|of|de)\s+(?:(?:la|el|the)\s+)?"
          r"(?:cartera|portfolio))")
_UNCLEAR_WORDS = (rf"(?:{_COUNTED_IN}|(?<=\d )|(?<=\()){_PESOS}", rf"{_PESOS}(?=\)?\s*:?\s*\d)",
                  r"(?-i:[MTkSND]?[Kk]r)", r"(?-i:Ps\.)")
_MARK = (rf"(?:(?<![A-Za-z])(?:{_PREFIXED}|{_CODE_MARK.pattern}(?![A-Za-z]))|[$€£¥]"
         rf"|(?<![\w$])(?i:{'|'.join([word.pattern for word, _ in _WORDS] + list(_UNCLEAR_WORDS))})(?!\w))")
_A_MARK = re.compile(_MARK)
# what may stand between a figure and its currency: «400 millones de dólares», «USD m 400»
_SCALE = (r"(?:(?i:millones|mill[óo]n|miles|millions?|thousands?|billions?|mn|bn|m|k)(?![A-Za-z])\.?"
          r"\s*(?:(?i:de|of)(?![A-Za-z])\s*)?)?")
# searched up to the first digit of the figure, which a word such as «pesos» needs to see
_MARK_BEFORE = re.compile(rf"({_MARK})\)?\s*[:=]?\s*{_SCALE}(?=.\Z)")
_MARK_AFTER = re.compile(rf"\s*{_SCALE}\)?\s*\(?({_MARK})(?!\)?\s*\d)")  # before a figure it is that one's
# a mark stuck to a figure is that figure's: after it or before it
_THEN_A_FIGURE = re.compile(rf"\)?\s*[:=]?\s*{_SCALE}\(?\s*\d")
_AFTER_A_FIGURE = re.compile(rf"\d[\d.,]*\)?\s*{_SCALE}\(?$")
# «20.00 (USD 23.40)», «USD 23.40 / 20.00»: a figure converted beside ours, which is then in another currency
_EQUIVALENT = r"(?i:equivalent(?: to| of)?|equivalente a|equivale a|equal to|corresponding to)"
# the words that may stand before the figure converted, and those that may join it to ours
_ABOUT = r"(?:(?i:approximately|approx\.?|about|circa|ca\.|c\.|i\.e\.,?|aproximadamente|aprox\.?)\s*)?"
_JOINED = rf"(?:{_EQUIVALENT}|(?i:representing|or)(?![A-Za-z]))"
# a figure in millions is a total, not the price converted
_TOTAL = r"(?i:millones|mill[óo]n|millions?|billions?|mn|bn|m)(?![A-Za-z])"
_PRICE = rf"(?!{_TOTAL})\d(?![\d.,]*\s*{_TOTAL})"  # where a figure converted starts, a scale before it or not
_SMALL = r"(?:(?i:miles|thousands?|k)(?![A-Za-z])\.?\s*(?:(?i:de|of)\s*)?)?"
_CONVERTED_AFTER = re.compile(
    rf"\s*[(\[/]\s*{_ABOUT}(?:({_MARK})\s*{_SMALL}{_PRICE}|(?!\d[\d.,]*\s*{_TOTAL})\d[\d.,]*\s*{_SMALL}({_MARK}))"
    rf"|\s*[,;(\[]?\s*(?:{_JOINED}\s*{_ABOUT}|(?=(?i:approximately|approx|circa)){_ABOUT})"
    rf"({_MARK})(?!\s*(?:{_TOTAL}|\d[\d.,]*\s*{_TOTAL}))")
_CONVERTED_BEFORE = re.compile(rf"({_MARK})\s*{_SCALE}\d[\d.,]*\s*[(/]\s*$")
# digits that are no amount: a date, a year, the «000» of a unit and the 1 of «in USD 1»
_NUMBERED = r"(?!\d|[.,]\d)"  # the whole of a short number
_NO_AMOUNT = (r"(?<=[A-Za-z]\()\d{1,2}(?=\))", rf"(?<=\bFY)\d\d{_NUMBERED}",
              rf"(?<=\b(?i:level) )\d{_NUMBERED}", rf"(?<=\b(?i:note) )\d{{1,2}}{_NUMBERED}",
              r"(?<![\d.,])\d{1,2}[./-]\d{1,2}[./-](?:\d{4}|\d\d)(?![\d])",
              r"(?<![\d.,])(?:19|20)\d\d(?!\d|[.,]\d)", r"(?<![\d.,])['’]?000(?!\d|[.,]\d)")
_ONE_OF_A_UNIT = re.compile(rf"(?i:in) (?:{_MARK}) (1)(?=\s*\))")
VALUE_IN_USE = re.compile(r"(?i)\b(?:value[- ]in[- ]use|valor en uso|nutzungswert|valeur d'utilité|"
                          r"valore d'uso)\b")


@dataclass(frozen=True)
class Sub:
    """The listed subsidiary of a consolidated part, already stored."""

    company_id: str
    currency: str | None
    period_end: str | None  # the close of the year of the record; None when it has no accounts of that year
    name: str  # as stored
    # its accounts and the tagged lines of its balance sheet of that year: what it holds is no room for a part
    grid: Grid | None = None
    signs: Mapping[str, str] = field(default_factory=dict)


class PartError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def _usage(message: str) -> PartError:
    return PartError("usage", message)


CHECKS = {"printed_measure_definition_not_text": "group_part_definition_not_text"}


@contextmanager
def _as_a_part() -> Iterator[None]:
    """A refusal of a check of ``printed``, under the codes of this command."""
    try:
        yield
    except PrintedMeasureError as exc:
        raise PartError(CHECKS.get(exc.code, exc.code), str(exc)) from exc


def sec_filer(company: Company) -> bool:
    """Whether the figures the analysis reads are SEC XBRL, or its accounts US GAAP. With a second filing
    linked, the figures are those of the primary one; a company with no stored source is an SEC one."""
    detail = company.detail or {}
    link = detail.get("sources")
    read = link["primary"] if link else detail.get("source", Source.SEC_XBRL.value)
    return read == Source.SEC_XBRL.value or company.accounting_standard == "us-gaap"


def check_filer(company: Company) -> None:
    """The section is not offered to an SEC filer in this design (A, last row)."""
    if sec_filer(company):
        raise PartError("parts_not_for_sec_filer", "the parts of an SEC filer, or of US GAAP accounts, need "
                                                   "a design of their own: not offered")


def _is_report_of(store: Store, company_id: str, digest: str) -> bool:
    return (any(r.report_id == digest for r in store.pdf_reports(company_id))
            or any(d.url == f"pdf:{digest}" for d in store.documents(company_id)))


def _check_owner(store: Store, pdf: Path, own: set[str]) -> None:
    """The PDF is not a stored report of a company that has nothing to do with this one."""
    digest = sha256_file(pdf)
    for other in store.companies():
        if other.company_id not in own and _is_report_of(store, other.company_id, digest):
            raise PartError("group_part_pdf_of_another_company",
                            f"this PDF is a report of {other.company_id}, not of this company")


@dataclass(frozen=True)
class GroupPart:
    id: int
    company_id: str
    fiscal_year: int
    name: str
    own: bool
    method: str
    held: str | None
    line: str | None  # of the balance sheet, for the ways of holding of ``LINES``
    value: Decimal | None
    currency: str
    figures: Mapping[str, Part]
    quotes: tuple[str, ...]
    definition: str | None
    definition_page: int | None
    other_class: str | None
    other_class_page: int | None
    from_company: str | None
    created_by_group: str | None
    created_by_group_page: int | None
    settled_by: Mapping[str, Any] | None
    adjusted_name: str | None
    pdf_sha256: str
    pdf_path: str
    reason: str
    created_at: str
    removed_at: str | None = None

    def as_entry(self) -> dict[str, Any]:
        out = asdict(self)
        del out["created_at"], out["removed_at"]
        out["value"] = None if self.value is None else format(self.value, "f")
        out["figures"] = {role: part.as_dict() for role, part in self.figures.items()}
        out["amounts"] = {role: format(amount(role, part), "f") for role, part in self.figures.items()}
        out["quotes"] = list(self.quotes)
        return out


# ---- figures ---------------------------------------------------------------------------------


def _number(part: Part) -> Decimal:
    return Decimal(part.figure.replace(",", ""))


def _in_units(role: str, part: Part, number: Decimal) -> Decimal:
    """Money and counts by their scale, a share of the capital as a fraction, a price in pence in pounds."""
    if role == "share" or part.scale == "pence":
        return number / 100
    return number if role == "price" else number * SCALES[part.scale]


def amount(role: str, part: Part) -> Decimal:
    """A figure in units."""
    with localcontext(Context(prec=len(part.figure) + 20)):
        return _in_units(role, part, _number(part))


def _half_unit(role: str, part: Part) -> Decimal:
    """Half of the last digit printed, in the units of ``amount``."""
    exponent = _number(part).as_tuple().exponent
    return _in_units(role, part, Decimal(5).scaleb(exponent - 1))


def _runs(part: Part, quotes: Sequence[str], marks: Collection[str]) -> Iterator[tuple[str, int, int]]:
    """Where the quotations print the figure, with a minus or not: the folded quotation, its start and end."""
    wanted = _number(part)
    for quote in quotes:
        folded = fold(quote)
        for start, end, values in figure_runs(MINUS.sub("(", folded), marks):  # as long as the folded one
            if wanted in values:
                yield folded, start, end


def _as_on_the_page(part: Part, quotes: Sequence[str], marks: Collection[str]) -> Part:
    """The figure with the decimals the page prints it with, the most of its printings: its rounding is the
    page's, not that of who types it, and a note number of the same value widens nothing."""
    wanted = _number(part)
    decimals = []
    for folded, start, end in _runs(part, quotes, marks):
        groups = re.split(f"[{re.escape(SEPARATORS)}]", folded[start:end])
        point = len(groups) > 1 and Decimal("".join(groups[:-1]) + "." + groups[-1]) == wanted
        decimals.append(len(groups[-1]) if point else 0)
    if not decimals:
        return part
    places = max(decimals)
    if -places == wanted.as_tuple().exponent:
        return part
    with localcontext(Context(prec=len(part.figure) + 20)):
        number = wanted.quantize(Decimal(1).scaleb(-places))
    return replace(part, figure=format(number, ",f" if "," in part.figure else "f"))


def _factors(figures: Mapping[str, Part]) -> tuple[str, ...]:
    """The figures whose product is the value of a part, if it has them."""
    if "shares" in figures and "price" in figures:
        return ("shares", "price")
    if all(r in figures for r in ("issued", "price", "share")):
        return ("issued", "price", "share")
    return ()


def _is_of(mark: str, currency: str) -> bool:
    if mark.casefold() in _UNCLEAR:
        return currency in _UNCLEAR[mark.casefold()]
    if mark in _SYMBOLS:
        return currency in _SYMBOLS[mark]
    if code := _CODE_MARK.fullmatch(mark):
        said = code[1].upper()
        return currency in (_YUAN if said in ("RMB", *_YUAN) else {said})
    return currency in next(of for word, of in _WORDS if word.fullmatch(mark))


_WITHIN_A_NAME = r"[^\w()$€£¥]*"  # «Franco-Nevada», «Franco Nevada», «Dollar Tree, Inc.»


def _without_other_digits(text: str, start: int, end: int) -> str:
    """``text``, of the same length, without the digits that are no amount, so that a mark beside a date or a
    «000» is not taken as that of another figure. The figure at ``start`` is left as it is."""
    month = rf"(?i:{_MONTH})\b\.?"
    dates = (rf"(?<![\d.,])\d{{1,2}}(?i:st|nd|rd|th|\.|º)?\s+(?:(?i:de|of)\s+)?{month}",
             rf"\b{month}\s+\d{{1,2}}(?![\d.,]),?")
    spans = [m.span() for pattern in (*dates, *_NO_AMOUNT) for m in re.finditer(pattern, text)]
    spans += [m.span(1) for m in _ONE_OF_A_UNIT.finditer(text)]
    for first, last in spans:
        if last <= start or first >= end:
            text = text[:first] + " " * (last - first) + text[last:]
    return text


def _is_said_as_currency(text: str, m: re.Match, figure: tuple[int, int] | None) -> bool:
    """Whether one word, also a word of a name, is here the currency: a code, in brackets, after «in», «en»,
    «of», «de» or «British», before «per share», or stuck to the figure."""
    first, last = m.span()
    word, before = text[first:last], text[:first].rstrip()
    if word.isupper() and word in _CODES:
        return True
    if re.match(r"\s*,?\s*(?i:per|por)\s+(?i:share|acci[óo]n)", text[last:]):
        return True
    if before.endswith("(") or re.search(r"(?i)\b(?:in|en|of|de|british)$", before):
        return True
    if figure is None:
        return False
    start, end = figure
    return bool((last <= start and re.fullmatch(rf"\s*[:=(]?\s*{_SCALE}", text[last:start]))
                or (first >= end and re.fullmatch(rf"\)?\s*{_SCALE}\(?", text[end:first])))


def _without_names(text: str, names: Sequence[str], figure: tuple[int, int] | None = None) -> str:
    """``text``, of the same length, with the letters of the proper names blanked: «Sterling Capital» and
    «Franco-Nevada» name no currency. A name is looked for as it is given, without its legal form and by its
    first two words or more. One word alone is the name only with a capital and where it is not said as the
    currency of ``figure``, the place of the figure in the text."""
    plain = "".join(unicodedata.normalize("NFKD", c)[0].lower()[:1] for c in text)
    for name in names:
        words = re.findall(r"[^\W_]+", _plain(name))
        core = list(words)
        while core and (core[-1] in LEGAL or len(core[-1]) == 1):
            core.pop()
        for run in (words, core, *(core[:n] for n in range(len(core) - 1, 1, -1))):
            if not run:
                continue
            for m in re.finditer(rf"(?<!\w){_WITHIN_A_NAME.join(map(re.escape, run))}(?!\w)", plain):
                if len(run) == 1 and (not text[m.start()].isupper()
                                      or _is_said_as_currency(text, m, figure)):
                    continue
                text = text[:m.start()] + re.sub(r"[^\W\d_]", "x", text[m.start():m.end()]) + text[m.end():]
    return text


def _stuck_elsewhere(mark: re.Match) -> bool:
    """Whether a mark of a quotation, not beside the figure looked at, is that of another figure."""
    text = mark.string
    return bool(_THEN_A_FIGURE.match(text, mark.end()) or _AFTER_A_FIGURE.search(text, 0, mark.start()))


def _in_another_currency(role: str, figures: Mapping[str, Part], held: Mapping[int, Sequence[str]],
                         marks: Mapping, currency: str, reporting: str,
                         names: Sequence[str]) -> str | None:
    """The code, symbol or name of a currency other than ``currency`` that the quotations give the figure of
    ``role``, or ``None``. A mark of the figure's own, beside it, decides. With none, every currency of its
    quotation has to be ``currency``: of several, nothing says which is the figure's. With none in it, the
    same of the other quotations of its page that print no figure, a header. A page that names another
    currency elsewhere says nothing.

    A mark stuck to another figure is that figure's: it never shows that this one is in ``currency``, so a
    record in another currency than the accounts (``reporting``) is not taken on it, and a conversion beside
    the figure says it is not in the currency of the conversion. No currency is read inside ``names``.

    Known limit: a currency named only in a passage that is not quoted is not seen."""
    figure = figures[role]
    of_ours = False
    for folded, start, end in _runs(figure, held[figure.page], marks[figure.page]):
        folded = _without_names(_without_other_digits(folded, start, end), names, (start, end))
        before, after = _MARK_BEFORE.search(folded, 0, start + 1), _MARK_AFTER.match(folded, end)
        beside = [m[1] for m in (before, after) if m]
        if beside:
            if not any(_is_of(mark, currency) for mark in beside):
                return beside[0]
        else:
            found = list(_A_MARK.finditer(folded))
            if other := [m[0] for m in found if not _is_of(m[0], currency)]:
                return other[0]
            converted = (_CONVERTED_AFTER.match(folded, end), _CONVERTED_BEFORE.search(folded, 0, start))
            if said := [mark for m in converted if m for mark in m.groups() if mark]:
                return said[0]
            if found and currency != reporting and all(map(_stuck_elsewhere, found)):
                return found[0][0]
        # a mark of another figure is none of ours: a header may still say the currency
        of_ours = of_ours or bool(beside) or any(not _stuck_elsewhere(m) for m in _A_MARK.finditer(folded))
    if of_ours:
        return None
    others = [p for p in figures.values() if p.page == figure.page]
    return next((mark for quote in held[figure.page]
                 if not any(any(_runs(p, [quote], marks[p.page])) for p in others)
                 for m in _A_MARK.finditer(_without_names(fold(quote), names))
                 if not _is_of(mark := m[0], currency)), None)


def agree(found: Decimal, figures: Mapping[str, Part], roles: Sequence[str], printed: str) -> bool:
    """Whether ``found``, computed from the figures of ``roles``, is the ``printed`` one up to the rounding
    of the digits of all of them."""
    part = figures[printed]
    return abs(found - amount(printed, part)) <= (_rounding(figures, roles) * abs(found)
                                                  + _half_unit(printed, part))


def _figure(role: str, text: str, page: int | None, scale: str | None) -> Part:
    """``<N>`` on ``--page``, or ``<N>@<page>[:<scale>]``. ``--scale`` is of the money figures; a count is in
    units unless it says otherwise; a price and a percentage have no scale."""
    option = f"--{role.replace('_', '-')}"
    default = scale if role in MONEY else "units"
    pence = role == "price" and text.endswith(":pence")
    if pence:
        text = text.removesuffix(":pence")
    if "@" in text:
        try:
            part, _ = _placed(text, default, option)
        except PrintedMeasureError as exc:
            raise PartError(exc.code, str(exc)) from exc
    else:
        if page is None or page < 1:
            raise _usage(f"{option} needs its page: --page, or <figure>@<page>")
        if default not in SCALES:
            raise _usage(f"--scale is one of {', '.join(SCALES)}, not {default!r}")
        if not (text.isascii() and FIGURE.fullmatch(text)):
            raise _usage(f"{option} is a figure as printed, not {text!r}")
        part = Part(text, page, default)
    if role == "price" and part.scale != "units":
        raise _usage(f"{option} has no scale: <N>@<page>:pence for a price printed in pence")
    # A typed figure is never guessed (``check_typed``). Money and counts take the comma as the mark of
    # thousands, as --part does, and a price and a percentage the point as the decimal mark: a figure typed
    # with the other mark, as a European report prints it, may be read two ways.
    if ("," if role in TYPED else ".") in part.figure:
        try:
            check_typed(part.figure, option)
        except PageQuoteError as exc:
            raise PartError(exc.code, str(exc)) from exc
    # no shares in treasury is a figure the report may print: recorded as such, with its passage
    if _number(part) <= 0 and not (role == "treasury" and _number(part) == 0):
        raise _usage(f"{option} is more than 0")
    if role in COUNTS and amount(role, part) % 1:
        raise _usage(f"{option} is a whole number of shares, and {text} is not")
    if role == "share" and _number(part) > 100:
        raise _usage(f"{option} is a percentage of the capital: 100 at most")
    kept = "pence" if pence else None if role in TYPED else part.scale
    return Part(part.figure, part.page, kept)


def _check_counts(texts: Mapping[str, str | None], figures: Mapping[str, Part], scale: str | None) -> None:
    """In a record with figures under a scale, a short number of shares may be under it: it says its own."""
    if scale in (None, "units") and all(p.scale in (None, "units", "pence") for p in figures.values()):
        return
    for role in COUNTS:
        if role in figures and ":" not in texts[role] and 0 < _number(figures[role]) < SHORT_COUNT:
            figure, page = figures[role].figure, figures[role].page
            raise _usage(f"--{role} {figure} is a count in units unless it says otherwise, and the record "
                         f"has figures under a scale: say its own, {figure}@{page}:thousands or "
                         f"{figure}@{page}:units")


def _factor(role: str, figures: Mapping[str, Part]) -> tuple[Decimal, Decimal]:
    """A factor of the value of a part and its rounding. The shares are those in circulation, net of the
    treasury ones, and both roundings count."""
    number, half = amount(role, figures[role]), _half_unit(role, figures[role])
    if role == "shares" and "treasury" in figures:
        number -= amount("treasury", figures["treasury"])
        half += _half_unit("treasury", figures["treasury"])
    return number, half


def _rounding(figures: Mapping[str, Part], roles: Sequence[str]) -> Decimal:
    """The rounding of the product of ``roles``, relative to it."""
    return sum((half / number for number, half in (_factor(r, figures) for r in roles)), Decimal(0))


def _value(figures: Mapping[str, Part]) -> Decimal | None:
    """Shares by price, or issued shares by price by the share owned; a printed value wins when it agrees."""
    roles = _factors(figures)
    computed = None
    if roles:
        computed = Decimal(1)
        for role in roles:
            computed *= _factor(role, figures)[0]
    printed = figures.get("value")
    if printed is None:
        return computed
    if computed is not None and not agree(computed, figures, roles, "value"):
        raise PartError("group_part_figures_disagree",
                        f"{' x '.join(roles)} is {computed}, and --value says {amount('value', printed)}")
    return amount("value", printed)


# ---- dates -----------------------------------------------------------------------------------

# the months in English, Spanish, French, German and Italian, whole and cut short
_MONTHS = ("january enero januar jänner janvier gennaio jan jän ene janv gen genn",
           "february febrero februar février fevrier febbraio feb febr févr fevr febbr",
           "march marzo märz maerz mars mar mär mrz",
           "april abril avril aprile apr abr avr",
           "may mayo mai maggio mag",
           "june junio juni juin giugno jun giu",
           "july julio juli juillet luglio jul juil lug",
           "august agosto août aout aug ago",
           "september septiembre setiembre septembre settembre sep sept set sett",
           "october octubre oktober octobre ottobre oct okt ott",
           "november noviembre novembre nov",
           "december diciembre dezember décembre decembre dicembre dec dic dez déc")
MONTHS = {name: number for number, names in enumerate(_MONTHS, start=1) for name in names.split()}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
_ORDINAL = r"(?:st|nd|rd|th|er|ère|ème|e|\.|º|°)?"
_OF = r"(?:(?:of|de|del|di)\s+)?"
_DMY = re.compile(rf"(?<![\d.,])(\d{{1,2}}){_ORDINAL}(?:-|\s+{_OF})({_MONTH})\b\.?"
                  rf"(?:(?:\s*(?:,|of|de|del|-)?\s*(\d{{4}})|\s*'\s*(\d{{2}})|-(\d{{2}}))\b)?")
_MDY = re.compile(rf"\b({_MONTH})\.?\s+(\d{{1,2}}){_ORDINAL}(?![.,]?\d)"
                  rf"(?:\s*,?\s*(?:(\d{{4}})|'\s*(\d{{2}}))\b)?")
_MY = re.compile(rf"\b({_MONTH})(?:\.?\s*{_OF}((?:19|20)\d\d)(?![.,]?\d)|\.?\s*'\s*(\d{{2}})\b"
                 rf"|-(\d{{4}}|\d{{2}})\b)")
_NUMERIC = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
_SHORT = re.compile(r"\b(\d{1,2})([./-])(\d{1,2})\2(\d{2})\b")
_ISO = re.compile(r"(?<![\d.,/-])((?:19|20)\d\d)([./-])(\d{1,2})\2(\d{1,2})(?!\d)")
_MONTH_YEAR = re.compile(r"(?<![\d.,/-])(0?[1-9]|1[0-2])/((?:19|20)\d\d)(?![\d/])")
# a day and a month with no year
_DAY_MONTH = re.compile(r"(?<![\d.,/-])(\d{1,2})/(\d{1,2})(?![\d/]|[.,]\d)")
# quarters and halves with their year: Q1 2025, 2T25, S1 2025, 1HJ 2025
_CODE = re.compile(r"\b(?:(q|t|hj|h|s)([1-4])|([1-4])(q|t|hj|h|s))\s*[-/']?\s*(?:fy\s*'?)?"
                   r"((?:19|20)\d\d|\d\d)\b")
# the months to date, 9M 2025: a capital M, a small one is millions
_TO_DATE = re.compile(r"(?<![\w.,£€$¥])(3|6|9|12)M\s*[-/']?\s*(?:(?i:fy)\s*'?)?"
                      r"((?:19|20)\d\d|\d\d)(?!\w|[.,]\d)")
_ORDINALS = (r"first|1st|primer|primero|premier|1er|erste[sn]?|primo|1|i",
             r"second|2nd|segundo|deuxième|2ème|2e|zweite[sn]?|secondo|2|ii",
             r"third|3rd|tercer|tercero|troisième|3ème|3e|dritte[sn]?|terzo|3|iii",
             r"fourth|4th|cuarto|quatrième|4ème|4e|vierte[sn]?|quarto|4|iv")
_PERIOD = re.compile(rf"(?<![\w.,])(?:{'|'.join(f'({names})' for names in _ORDINALS)})[.º°]?[\s-]+"
                     r"(?:(quarter|trimestre|quartal|trimester)|half(?:[\s-]year)?|semestre|halbjahr|hj|"
                     rf"semester)\s*{_OF}(?:fy\s*'?)?((?:19|20)\d\d|'\s*\d\d)\b")
_MONTHS_OF = re.compile(r"(?<![\w.,])(?:(three|tres|trois|drei|tre|3)|(six|seis|sechs|sei|6)|"
                        r"(nine|nueve|neuf|neun|nove|9))[\s-]+(?:months?|meses|mois|monaten?|mesi)\s*"
                        rf"{_OF}((?:19|20)\d\d)\b")
# a month with no day and no year, after a word that makes it one: whole names only, «a set» is no month
_WHOLE_MONTHS = ("january february march april may june july august september october november december "
                 "enero febrero marzo abril mayo junio julio agosto septiembre setiembre octubre noviembre "
                 "diciembre januar jänner februar märz maerz mai juni juli oktober dezember janvier février "
                 "fevrier mars avril juin juillet août aout septembre octobre novembre décembre decembre "
                 "gennaio febbraio aprile maggio giugno luglio settembre ottobre dicembre").split()
_AFTER_A_WORD = re.compile(
    r"\b(?:mid|early|late|end|beginning|since|until|till|by|from|in|at|to|of|finales|final|mediados|principios|"
    r"fines|desde|hasta|en|a|de|del|fin|début|mi|à|au|depuis|im|ende|anfang|mitte|seit|bis|zum|per|fine|"
    rf"inizio|metà|da|di)(?:\s*-\s*|\s+)(?:(?:of|de|del|di)\s+)?({'|'.join(_WHOLE_MONTHS)})\b")
# a span of two years is the financial year that ends in the second
_SPAN = re.compile(r"(?<![\d.,/-])((?:19|20)\d\d)\s?/\s?((?:19|20)?\d\d)(?![\d/])")
# the year of a financial year may be that of the record when it ends in the next one
_FISCAL = re.compile(r"\b(?:fy\s*'?\s*((?:19|20)\d\d|\d\d)(?:/(\d\d))?|"
                     r"(?:fiscal year|ejercicio(?: de)?)\s+((?:19|20)\d\d))(?!\d)")
# a year of four digits that is no part of a larger or grouped number
_LOOSE_YEAR = re.compile(rf"(?<!\d)(?<!\d[{re.escape(SEPARATORS)}])((?:19|20)\d\d)(?!\d)"
                         rf"(?![{re.escape(SEPARATORS)}]\d)")
# with the year printed beside them, if any: the year-end of another year is another day
CLOSE_WORDS = re.compile(r"(?:\b(20\d\d)\s+)?\b(?:year[- ]end|cierre del ejercicio|fecha de cierre|"
                         r"balance[- ]sheet date)\b(?:\s+(?:of\s+|de\s+|del\s+)?(20\d\d)\b)?")
# words of a figure that is not of the close: of another event, an average, or the price of when it is read.
# «medio» and «mean» count only beside what is averaged: they are also words of company names
OTHER_DAY = re.compile(
    r"\b(?:date of (?:exercise|grant|acquisition|signing|signature|approval|the transaction|issue|this)|"
    r"fecha de (?:ejercicio|concesión|adquisición|firma|formulación)|a la fecha de este informe|"
    r"a fecha de hoy|today|at the time of writing|precio actual|cotización actual|cours actuel|"
    r"quotazione attuale|aktuell\w* (?:\w+[- ])?kurs\w*|"
    r"(?:current|latest) (?:(?:share|stock|market|closing) )?price|"
    r"average\w*|vwap|ø|promedio|\w*durchschnitt\w*|\w*mittel(?:kurs|preis|wert)\w*|moyen(?:ne)?|"
    r"(?:precio|cotización|cambio|valor|prezzo|quotazione)(?:es|s)?(?: de (?:cierre|la acción))? medi[oa]s?|"
    r"medi[oa]s? (?:de |del )(?:la |los )?(?:precio|cotización|cambio|valor)\w*|"
    r"mean (?:(?:share|stock|market|closing) )?(?:price|value)\w*)\b")


def _year(text: str | None) -> int | None:
    return None if text is None else int(text) + (2000 if len(text) == 2 else 0)


def _numeric(first: str, second: str, year: str) -> tuple[int | None, int, int | None]:
    """A date in numbers is day first, unless only the second can be the day. Where both could be the month
    and they differ, it is of month 0: no day can be told, so it is never the close."""
    day, month = int(first), int(second)
    if day <= 12 and month > 12:
        day, month = month, day
    elif day <= 12 and month <= 12 and day != month:
        return (None, 0, _year(year))
    return (day, month, _year(year))


def _day_month(first: str, second: str) -> tuple[int | None, int, int | None] | None:
    low, high = sorted((int(first), int(second)))
    return _numeric(first, second, None) if 0 < low <= 12 and high <= 31 else None


def _code(m: re.Match) -> tuple[None, int, int | None] | None:
    letter, number = m[1] or m[4], int(m[2] or m[3])
    months = 3 if letter in ("q", "t") else 6
    return (None, months * number, _year(m[5])) if months * number <= 12 else None


def _period(m: re.Match) -> tuple[None, int, int | None] | None:
    number = next(n for n in range(1, 5) if m[n])
    month = (3 if m[5] else 6) * number
    return (None, month, _year(m[6].strip("' "))) if month <= 12 else None


def _read(text: str) -> tuple[list[tuple[int | None, int, int | None]], str]:
    """(day, month, year) of every date of a quotation, the parts it does not give as ``None``, and what is
    left of the quotation. A period is its last month."""
    found: list[tuple[int | None, int, int | None]] = []
    rest = fold(text)

    def take(pattern: re.Pattern, read) -> None:
        nonlocal rest
        for m in pattern.finditer(rest):
            if (day := read(m)) is not None:
                found.append(day)
        rest = pattern.sub(" ", rest)

    take(_TO_DATE, lambda m: (None, int(m[1]), _year(m[2])))  # before the capitals are gone
    rest = rest.casefold()
    take(_ISO, lambda m: (int(m[4]), int(m[3]), int(m[1])))
    take(_NUMERIC, lambda m: _numeric(m[1], m[2], m[3]))
    take(_SHORT, lambda m: _numeric(m[1], m[3], m[4]))
    take(_CODE, _code)
    take(_PERIOD, _period)
    take(_MONTHS_OF, lambda m: (None, 3 if m[1] else 6 if m[2] else 9, int(m[4])))
    take(_DMY, lambda m: (int(m[1]), MONTHS[m[2]], _year(m[3] or m[4] or m[5])))
    take(_MDY, lambda m: (int(m[2]), MONTHS[m[1]], _year(m[3] or m[4])))
    take(_MY, lambda m: (None, MONTHS[m[1]], _year(m[2] or m[3] or m[4])))
    take(_MONTH_YEAR, lambda m: (None, int(m[1]), int(m[2])))
    take(_DAY_MONTH, lambda m: _day_month(m[1], m[2]))
    return found, rest


def _is_close(found: tuple[int | None, int, int | None], end: date) -> bool:
    day, month, year = found
    return month == end.month and day in (None, end.day) and year in (None, end.year)


def _close_words(text: str, end: date) -> list[bool]:
    """For each «year-end» and the like of a quotation, whether it is the one of the close."""
    return [all(int(y) == end.year for y in m.groups() if y)
            for m in CLOSE_WORDS.finditer(fold(text).casefold())]


def _loose_years(text: str, figure: str) -> tuple[set[int], set[int]]:
    """The years a quotation prints by themselves, and those it prints as financial years, the figure it is
    quoted for aside."""
    rest = _SPAN.sub(lambda m: str(int(m[1]) + 1) if int(m[2]) % 100 == (int(m[1]) + 1) % 100 else m[0],
                     fold(text).casefold())
    fiscal = {_year(m[2] or m[1] or m[3]) for m in _FISCAL.finditer(rest)}
    plain = {int(y) for y in _LOOSE_YEAR.findall(_FISCAL.sub(" ", rest))}
    typed = Decimal(figure.replace(",", ""))
    return {y for y in plain if y != typed}, {y for y in fiscal if y != typed}


def names_close(text: str, end: date) -> bool:
    return any(_close_words(text, end)) or any(_is_close(d, end) for d in _read(text)[0])


def other_date(text: str, end: date, figure: str | None = None, fiscal_year: int | None = None) -> bool:
    """Whether the quotation tells of another day than the close. With ``figure``, the one it is quoted for,
    any other year printed beside it is another day; a financial year may also be ``fiscal_year``."""
    found, rest = _read(text)
    if (OTHER_DAY.search(fold(text).casefold()) or not all(_close_words(text, end))
            or any(not _is_close(d, end) for d in found)
            or any(MONTHS[m[1]] != end.month for m in _AFTER_A_WORD.finditer(rest))):
        return True
    if figure is None:
        return False
    plain, fiscal = _loose_years(text, figure)
    return bool(plain - {end.year} or fiscal - {end.year, fiscal_year})


# what is dated, and those of them that must also name the close
CLOSING = ("price", "value")
DATED = ("value", "price", "shares", "issued", "share", "treasury", "carrying", "less", "group_goodwill",
         "adjusted")


def _printing(part: Part, held: Mapping[int, Sequence[str]], marks: Mapping) -> list[str]:
    """The quotations of its page that print the figure."""
    return [q for q in held[part.page] if any(_runs(part, [q], marks[part.page]))]


def _check_date(figures: Mapping[str, Part], held: Mapping[int, Sequence[str]], marks: Mapping,
                end: date, fiscal_year: int | None = None) -> None:
    """No quotation that prints a figure tells of another day, and a quotation of the page of the price and
    of the value names the close.

    Known limit: under a heading of two dates, a row «3.488 4.10» does not say which column is that of the
    close, and either figure passes."""
    for role in (r for r in DATED if r in figures):
        part = figures[role]
        if role in CLOSING and not any(names_close(q, end) for q in held[part.page]):
            why = f"quote a passage of page {part.page} that names that day"
        elif any(other_date(q, end, part.figure, fiscal_year) for q in _printing(part, held, marks)):
            why = (f"a quotation of page {part.page} that prints {part.figure} tells of another day or of an "
                   "average: if it names two dates, a shorter quotation with the figure alone will do")
        else:
            continue
        raise PartError("group_part_date_not_close", f"--{role} is of {end.isoformat()}: {why}")


# ---- swapped names ---------------------------------------------------------------------------

# words of a row that name no company: of a table of holdings, of a note on the shares and of the prose
# around them, without accents
GENERIC = frozenset("""
    share shares number class classes clase clases classe klass klasse series serie serien
    total totals subtotal sum ordinary preference voting votes capital stock
    holding holdings shareholding shareholdings held holds hold owned owns own stake interest ownership
    percentage per cent treasury weighted average diluted basic earnings
    issued outstanding registered fully paid balance opening closing beginning end year period date
    the and in on at as to for by with or from of is are was were we our its their this that
    note notes table page company group parent investment investments listed securities instruments equity
    amount quantity units
    value values market fair carrying book cost costs
    valor valores mercado coste costo razonable contable libros
    wert werte marktwert buchwert zeitwert markt kosten anschaffungskosten beizulegender beizulegenden
    valeur valeurs marche juste comptable cout boursiere valore mercato equo contabile
    varde marknadsvarde marknad verkligt verkliga bokfort redovisat anskaffningsvarde kostnad
    accion acciones numero suma saldo inicial final cierre ejercicio cartera propia propias participacion
    porcentaje emitidas circulacion sociedad titulos en del de la el los las al por
    anzahl aktie aktien summe gesamt bestand stuck eigene anteile
    nombre titres detenus detenues au azioni totale antal aktier andel summa
    """.split()) | frozenset(
    "".join(c for c in unicodedata.normalize("NFKD", month) if not unicodedata.combining(c))
    for month in MONTHS)
# the words of a legal form tell no company from another
LEGAL = frozenset("sa ab ag se nv plc ltd inc spa asa oyj corp co company corporation limited gmbh kgaa publ "
                  "group grupo groupe gruppo holding holdings sociedad anonima aktiengesellschaft".split())
# the legal forms proper: «Porsche AG» is not «Porsche SE», while «group» or «holding» name no other company
_FORMS = LEGAL - frozenset("group grupo groupe gruppo holding holdings co company corporation publ "
                           "sociedad anonima".split())
_JOINING = frozenset("de del la of and the y und et".split())
# the words a sentence, not a name in a table, ends with before a figure ("a total of")
_PROSE_END = frozenset("de del of von".split())
_CURRENCY_CODES = frozenset("eur usd gbp chf sek nok dkk jpy".split())
# digits: a shorter number of shares (one in millions) coincides with amounts all over a report
SOUGHT = 5
# a company's registration number (556000-4615): what follows it in its row is still of that company
REGISTRATION = re.compile(r"(?<![\d,.])\d{6,8}-\d{1,4}(?![\d,.])")
# shares paid for in cash or in kind, in a note on the capital: "Cash" names no company there
CONTRIBUTION = re.compile(r"(?i)\b(?:cash|in[ -]kind)\s+(?=share capital)")


def _plain(text: str) -> str:
    """Without accents or capitals."""
    return "".join(c for c in unicodedata.normalize("NFKD", text) if not unicodedata.combining(c)).casefold()


def _words(text: str) -> set[str]:
    """The words of a label: runs of two letters or more, and an abbreviation with its marks gone
    (B.B.V.A., H&M)."""
    found: set[str] = set()
    for token in _plain(text).split():
        runs = re.findall(r"[^\W\d_]{2,}", token)
        compact = "".join(c for c in token if c.isalpha())
        found.update(runs or ([compact] if len(compact) >= 2 else []))
    return found


def _initials(text: str) -> str:
    return "".join(w[0] for w in re.findall(r"[^\W\d_]{2,}", _plain(text)) if w not in LEGAL | _JOINING)


def _same_company(label: str, name: str) -> bool:
    """Whether the words of one that are its own are all among those of the other, or one is the initials of
    the other. A name made of generic words only is compared by them.

    Known limit: «Volvo» and «Volvo Cars» pass as one company."""
    telling = LEGAL | GENERIC if _words(name) - LEGAL - GENERIC else LEGAL
    mine, theirs = _words(name) - telling, _words(label) - telling
    within = bool(mine and theirs) and (mine <= theirs or theirs <= mine)
    return within or _initials(name) in theirs or _initials(label) in mine


def _label_before(text: str) -> str:
    """The words before a figure: the last stretch between figures with a word that may name a company."""
    text = CONTRIBUTION.sub("", REGISTRATION.sub(" ", text))
    return next((s for s in reversed(re.split(r"\d+", text))
                 if _words(s) - _CURRENCY_CODES - GENERIC - LEGAL), "")


def _other_form(text: str, owner: str) -> bool:
    """Whether ``text`` and ``owner`` both carry a legal form, and that of ``text`` is none of the owner's."""
    theirs, ours = _words(text) & _FORMS, _words(owner) & _FORMS
    return bool(theirs and ours) and not theirs <= ours


def _names_another(label: str, name: str, owner: str) -> bool:
    """A short label with a capitalised word of its own, that is not of ``name`` nor of the owner. The words
    of the owner are not its own beside a legal form that is another."""
    tokens = label.split()
    if len(tokens) > 8 or (tokens and tokens[-1].casefold() in _PROSE_END):
        return False  # a sentence, no row of a table
    capitals = " ".join(t for t in label.split() if any(c.isupper() for c in t))
    owners = set() if _other_form(label, owner) else _words(owner)
    return bool(_words(capitals) - GENERIC - LEGAL - owners) and not _same_company(label, name)


def _names(text: str, company: str) -> bool:
    """Whether a name of the text, a run of capitalised words between marks, is ``company``, with no legal
    form that is another."""
    for segment in re.split(r"[,;:()]", text):
        for capital, tokens in groupby(segment.split(), key=lambda t: any(c.isupper() for c in t)):
            named = " ".join(tokens)
            if capital and not _other_form(named, company) and _same_company(named, company):
                return True
    return False


def _sought(figure: str) -> bool:
    """Whether a number of shares is long enough to be looked for in the rows of a report."""
    return len(str(int(Decimal(figure.replace(",", ""))))) >= SOUGHT


def names_unchecked(part: GroupPart) -> bool:
    """Whether nothing has checked under which names the report prints the shares of ``part``: a stake at a
    market price, consolidated or not, not settled by another document, with no number of shares that
    ``other_rows`` seeks as the report prints it. A count recorded under a scale is not checked: a table may
    print it otherwise."""
    shares = part.figures.get("shares")
    sought = shares is not None and shares.scale == "units" and _sought(shares.figure)
    return part.method == "market" and not part.own and part.settled_by is None and not sought


def other_rows(pdf: Path, figure: str, name: str, marks: Collection[str],
               owner: str = "") -> tuple[list[int], list[str]]:
    """The pages where the number of shares ``figure`` is in a row that names something else than ``name``
    (nor ``owner``, whose prose says what it holds), and the names found there. A figure of fewer than
    ``SOUGHT`` digits is not sought.

    Known limits: a name on the line above, a name in small letters and a label of more than 8 words are not
    seen."""
    if not _sought(figure):
        return [], []
    wanted = Decimal(figure.replace(",", ""))
    digits = str(int(wanted))
    pages, others = set(), set()
    for page, words in pdf_text.words_by_page(pdf):
        if digits not in re.sub(r"\D", "", "".join(words)):  # cheap: most pages do not print it
            continue
        for row in pdf_text.rows(pdf, page):
            # as a page that groups thousands with spaces prints it, and as its words read
            for text in (fold(grouped_row(row)), fold(row.text)):
                for start, _, values in figure_runs(text, marks):
                    if wanted in values and _names_another(label := _label_before(text[:start]), name, owner):
                        pages.add(page)
                        others.add(label.strip())
    return sorted(pages), sorted(others)


def _check_whose(pdf: Path, name: str, others: Sequence[str]) -> None:
    """The document of --settled-by is the part's: it names ``name``, and on more pages than each of
    ``others``, the names under which the report also prints the number."""
    texts = [" ".join(words) for _, words in pdf_text.words_by_page(pdf)]

    def pages(company: str) -> int:
        return sum(_names(text, company) for text in texts)

    mine = pages(name)
    rival, theirs = max(((other, pages(other)) for other in others), key=lambda found: found[1],
                        default=(None, 0))
    if mine <= theirs:
        against = f" and {rival!r} on {theirs}" if rival else ""
        raise PartError("group_part_settled_by_other_company",
                        f"{pdf.name} names {name!r} on {mine} pages{against}: it seems to be the document of "
                        "the other company; settle with the part's own report or its exchange")


# ---- the balance sheet -----------------------------------------------------------------------


def _line_ceiling(grid: Grid, signs: Mapping[str, str], year: int, line: str) -> Decimal | None:
    """What that line of the balance sheet holds; ``None`` when no figure says."""
    def found(*names: str) -> list[Decimal]:
        return [v for v in (grid.v(name, year).value for name in names) if v is not None]

    if line == "noncurrent":
        of_tags = financial_ceiling(signs)
        return None if of_tags is None else sum(found("marketable_noncurrent"), of_tags)
    if line == "investment_property":
        return Decimal(signs[INVESTMENT_PROPERTY]) if INVESTMENT_PROPERTY in signs else None
    if line == "liquid":  # what the net debt reads as liquid besides cash
        held = found(*(x for x in ev_cash_lines() if x != CASH))
    else:  # in the plant, or among the current financial assets the net debt does not take off
        held = found("ppe_net" if line == "plant" else "other_current_financial_assets")
    return sum(held, Decimal(0)) if held else None


def line_figure(grid: Grid | None, signs: Mapping[str, str], year: int, line: str) -> Decimal | None:
    """What the accounts give for that line; ``None`` when they give no figure. Of the tagged financial
    assets the prudent reading (``financial_line``): it is what a consolidated subsidiary holds there for
    sure, and a part is refused only when it surely does not fit. A bank or an insurer has no grid: none of
    its figures is read."""
    if grid is None:
        return None
    if line == "associates":
        return grid.v("associates_investments", year).value
    if line == "noncurrent":
        tagged = financial_line(signs)
        return None if tagged is None else tagged + (grid.v("marketable_noncurrent", year).value or 0)
    return _line_ceiling(grid, signs, year, line)


def crowded(grid: Grid, signs: Mapping[str, str], year: int, held: str, line: str | None, carried: Decimal,
            theirs: Sequence[tuple[str, Grid, Mapping[str, str]]]) -> list[str]:
    """The subsidiaries with whose own lines counted the ``carried`` of the parts held that way would not fit
    in that line of the group (``_check_fits`` lets it pass outside the equity method)."""
    most, lines = _ceiling_in(grid, signs, year, held, line or "unknown")
    inside = [(name, sum((line_figure(sub, sub_signs, year, one) or 0 for one in lines), Decimal(0)))
              for name, sub, sub_signs in theirs]
    if most is None or carried + sum(found for _, found in inside) <= most * FIT:
        return []
    return [name for name, found in inside if found]


def ceiling(grid: Grid, signs: Mapping[str, str], year: int, held: str,
            line_of_balance: str = "unknown") -> Decimal | None:
    """What the balance sheet can hold of parts ``held`` that way: in the line they are said to be in, or in
    all that could hold them when that is not known or says nothing; ``None`` when nothing does."""
    return _ceiling_in(grid, signs, year, held, line_of_balance)[0]


def _ceiling_in(grid: Grid, signs: Mapping[str, str], year: int, held: str,
                line_of_balance: str) -> tuple[Decimal | None, tuple[str, ...]]:
    """``ceiling``, and the lines it is taken from, as ``line_figure`` names them."""
    financial = ("noncurrent", "current", "liquid")
    of_kind = {"associate": ("associates",), "financial": financial,
               "property": ("investment_property", "plant")}[held]

    def line(name: str) -> Decimal:
        return grid.v(name, year).value or Decimal(0)

    if line_of_balance != "unknown":
        most = _line_ceiling(grid, signs, year, line_of_balance)
        if most is not None:
            return most, (line_of_balance,)
    if held == "associate" and grid.v("associates_investments", year).value is not None:
        return line("associates_investments"), of_kind
    if held == "property":  # surplus property may also sit in the plant
        tagged_property = [Decimal(signs[INVESTMENT_PROPERTY])] if INVESTMENT_PROPERTY in signs else []
        plant = grid.v("ppe_net", year).value
        if tagged_property or plant is not None:
            return sum(tagged_property, plant or Decimal(0)), of_kind
    tagged = financial_ceiling(signs)
    if held == "financial" and tagged is not None:
        return tagged + sum(map(line, ("other_current_financial_assets", "liquid_investments",
                                       "marketable_current", "marketable_noncurrent")), Decimal(0)), of_kind
    total = grid.v("total_assets", year).value
    if total is None:
        return None, of_kind
    # deposits and money market funds may hold a financial part, never a property
    not_holders = NOT_A_HOLDER if held == "property" else (
        *(x for x in NOT_A_HOLDER if x != "liquid_investments"), "ppe_net")
    return total - sum(map(line, not_holders), Decimal(0)), of_kind


# ---- the store -------------------------------------------------------------------------------


def _check_kind(kind: Kind) -> None:
    if kind.candidate is not None:
        raise PartError("kind_undecided", "the kind of this company is undecided: answer it first")
    if not kind_spec(kind.kind).has_parts:
        raise PartError("parts_not_for_kind", "the parts are of a general company: this one has measures "
                                              "of its own")


def lender_for(store: Store, company_id: str) -> dict[str, Any] | None:
    row = store.conn.execute("SELECT * FROM group_lender WHERE company_id = ?", (company_id,)).fetchone()
    return None if row is None else dict(row)


def _check_lender(store: Store, company_id: str) -> None:
    lender = lender_for(store, company_id)
    if lender is None:
        raise PartError("lender_not_answered", "answer about lenders first: valor group-part <company> "
                                               "lender none|material|unknown --pdf --page --quote")
    if lender["answer"] == "material":
        raise PartError("financial_part_consolidated", "the company consolidates a material lending business")


def set_lender(store: Store, *, company_id: str, answer: str, pdf: Path, page: int, quote: str, kind: Kind,
               own_companies: Sequence[str] = (), now: datetime | None = None) -> dict[str, Any]:
    """The answer about lenders (A), with its passage; a later answer replaces it."""
    if answer not in LENDER:
        raise _usage(f"lender is {'|'.join(LENDER)}")
    _check_kind(kind)
    _check_owner(store, pdf, {company_id, *own_companies})
    try:
        check_quotes([quote], BACKS)
        check_on_page(pdf, page, [quote], BACKS)
    except PageQuoteError as exc:
        raise PartError(exc.code, str(exc)) from exc
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    row = (company_id, answer, " ".join(quote.split()), page, sha256_file(pdf), str(pdf.resolve()), stamp)
    with store.atomic() as db:  # the write lock before reading the parts in force
        if answer == "material" and group_parts_for(store, company_id):
            raise PartError("financial_part_consolidated",
                            "with a material lending business consolidated there are no parts: remove them "
                            "first")
        db.execute("INSERT OR REPLACE INTO group_lender (company_id, answer, quote, page, pdf_sha256, "
                   "pdf_path, created_at) VALUES (?,?,?,?,?,?,?)", row)
    return lender_for(store, company_id)


def _row(row: sqlite3.Row) -> GroupPart:
    data = dict(row)
    return GroupPart(**{
        **data, "own": bool(data["own"]),
        "value": None if data["value"] is None else Decimal(data["value"]),
        "figures": {role: Part(**p) for role, p in json.loads(data["figures"]).items()},
        "quotes": tuple(json.loads(data["quotes"])),
        "settled_by": None if data["settled_by"] is None else json.loads(data["settled_by"])})


def group_parts_for(store: Store, company_id: str, include_removed: bool = False) -> list[GroupPart]:
    query = "SELECT * FROM group_part WHERE company_id = ?"
    if not include_removed:
        query += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(query + " ORDER BY id", (company_id,))]


def remove_group_part(store: Store, company_id: str, ident: int, *,
                      now: datetime | None = None) -> GroupPart:
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.atomic() as db:
        cur = db.execute("UPDATE group_part SET removed_at = ? WHERE id = ? AND company_id = ? AND "
                         "removed_at IS NULL", (stamp, ident, company_id))
    if cur.rowcount != 1:
        raise PartError("group_part_not_found", f"no part {ident} in force for this company")
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (ident,)).fetchone())


def _slack(figures: Mapping[str, Part], total: Decimal) -> Decimal:
    """The rounding of the value of a part: of the printed one, or of the product of its factors."""
    if "value" in figures:
        return _half_unit("value", figures["value"])
    return _rounding(figures, _factors(figures)) * abs(total)


def _near(role: str, one: Part, two: Part) -> bool:
    return abs(amount(role, one) - amount(role, two)) < _half_unit(role, one) + _half_unit(role, two)


def _same_stake(other: GroupPart, figures: Mapping[str, Part], total: Decimal | None) -> bool:
    """Whether the figures are those of ``other``: the same carrying amount, and the same shares or value, up
    to their rounding, however they are typed and wherever they are printed. Where one of the two has no value
    or no carrying amount, the same figure on the same page."""
    both = [r for r in ("value", "shares", "issued") if r in figures and r in other.figures]
    if (total is not None and other.value is not None
            and "carrying" in figures and "carrying" in other.figures):
        return _near("carrying", other.figures["carrying"], figures["carrying"]) and (
            any(_near(r, other.figures[r], figures[r]) for r in both if r != "value")
            or abs(other.value - total) < _slack(other.figures, other.value) + _slack(figures, total))
    mine = {r: (amount(r, figures[r]), figures[r].page) for r in both}
    return any((amount(r, other.figures[r]), other.figures[r].page) == mine[r] for r in both)


def _check_once(held: Sequence[GroupPart], name: str, own: bool, figures: Mapping[str, Part],
                from_company: str | None = None, *, total: Decimal | None = None) -> None:
    """One part per name, one per stake, one per subsidiary and one own value. The own value is no stake: its
    figures clash with those of no part. A subsidiary taken out whole is no other part under its name, in
    either order."""
    for other in held:
        twice = from_company is not None and other.from_company == from_company
        stake = not own and not other.own and _same_stake(other, figures, total)
        apart = (not own and not other.own and (other.from_company is None) != (from_company is None)
                 and _same_company(other.name, name))
        if other.name.casefold() == name.casefold() or (own and other.own) or twice or stake or apart:
            raise PartError("group_part_exists",
                            f"{other.name!r} (id {other.id}) already holds this name, these figures or this "
                            "subsidiary: remove it first")


def _read_figures(pdf: Path, figures: Mapping[str, Part], quotes: Sequence[str]
                  ) -> tuple[dict[str, Part], dict[int, list[str]], dict]:
    """The figures as their page prints them, each found in a quotation of it; and, by page, the quotations
    and the marks of thousands."""
    held_on = _quoted_on(pdf, quotes, [p.page for p in figures.values()])
    marks = {p: quoted_marks(pdf, p, held_on[p]) for p in held_on}
    for role, part in figures.items():
        _check_figure(pdf, part, held_on, marks[part.page])
        # what is taken away (--less, --treasury) may well be printed in parentheses
        taken_away = role in ("less", "treasury")
        if not taken_away and _only_negative(part.figure, held_on[part.page], marks[part.page]):
            raise PartError("group_part_negative",
                            f"{part.figure} is printed only with a minus or in parentheses: a part is "
                            "recorded with a figure above 0")
    read = {r: _as_on_the_page(p, held_on[p.page], marks[p.page]) for r, p in figures.items()}
    return read, held_on, marks


def _booked(figures: Mapping[str, Part]) -> Decimal:
    """What the books have of a part: its carrying amount less what is taken off it."""
    return amount("carrying", figures["carrying"]) - (
        amount("less", figures["less"]) if "less" in figures else 0)


def _check_fits(grid: Grid, signs: Mapping[str, str], year: int, held: str, line: str | None,
                figures: Mapping[str, Part] | None, in_year: Sequence[GroupPart],
                theirs: Sequence[Sub] = ()) -> None:
    """The parts held one way fit in the line each is said to be in, and all of them in the lines that could
    hold them: whatever the order they are recorded in. ``theirs``: the consolidated subsidiaries with a value
    of their own. What they hold by the equity method, whole, leaves less of that line for a part; in the
    financial assets and the property it does not, since what a company of the group holds there may be of
    another one of it (a loan), which goes away consolidating: there the block says so (``crowded``). With
    ``figures`` as ``None``, the check is of the parts already recorded alone."""
    others = [(p.line, _booked(p.figures)) for p in in_year if p.held == held and "carrying" in p.figures]
    new = [] if figures is None else [_booked(figures)]
    every = [*new, *(booked for _, booked in others)]
    checks = [("unknown", sum(every), f"the {held} parts would carry {{}} in all and the balance sheet holds "
                                      "{} in the lines that could hold them")]
    if line not in (None, "unknown"):
        in_line = [*new, *(booked for where, booked in others if where == line)]
        checks.insert(0, (line, sum(in_line), f"the {held} parts of the {line} line would carry {{}} and "
                                              "the balance sheet holds {}"))
    for where, carried, said in checks:
        most, lines = _ceiling_in(grid, signs, year, held, where)
        inside = Decimal(0) if held != "associate" else sum(
            (line_figure(sub.grid, sub.signs, year, one) or 0
             for sub in theirs if sub.grid is not None for one in lines), Decimal(0))
        if most is not None and carried + inside > most * FIT:
            raise PartError("group_part_too_large", said.format(carried, most) + (
                f", {inside} of it in the accounts of the subsidiaries of --from, which are consolidated in "
                "full" if inside else ""))


def add_group_part(
        store: Store, *, company_id: str, fiscal_year: int, pdf: Path, quotes: Sequence[str], reason: str,
        grid: Grid, signs: Mapping[str, str], kind: Kind, reporting_currency: str | None, name: str | None,
        method: str | None, held: str | None = None, line: str | None = None, value: str | None = None,
        shares: str | None = None,
        price: str | None = None, share: str | None = None, carrying: str | None = None,
        less: str | None = None, scale: str | None = None, page: int | None = None,
        currency: str | None = None, definition: str | None = None, definition_page: int | None = None,
        other_class: str | None = None, other_class_page: int | None = None, own: bool = False,
        issued: str | None = None, treasury: str | None = None, group_goodwill: str | None = None,
        adjusted: str | None = None, adjusted_name: str | None = None, sub: Sub | None = None,
        taken: Mapping[str, Sub] = MappingProxyType({}),
        created_by_group: str | None = None, created_by_group_page: int | None = None,
        settled_by: Path | None = None, settled_quote: str | None = None, settled_page: int | None = None,
        own_companies: Sequence[str] = (), now: datetime | None = None) -> GroupPart:
    """Record a part after every check; nothing is written if one fails. ``own`` is the market value of the
    company itself; ``sub``, the subsidiary of a consolidated part; ``taken``, those of the consolidated
    parts already recorded, by company id; ``settled_by``, the document that says
    how many shares the part has issued, or, with ``settled_page``, prints the same number of shares beside
    the name of the group. That document names the part, and on more pages than any other name of the
    warning (``_check_whose``).

    Known limit: where the printed stake is net of the subsidiary's treasury shares and the shares issued are
    not, ``group_part_shares_against_stake`` may refuse figures that are right."""
    name = " ".join((name or "").split())
    if not name or not reason.strip():
        raise _usage("a part needs --name and --reason")
    with _as_a_part():
        for option, text in (("--name", name), ("--reason", reason), ("--definition", definition),
                             ("--adjusted-name", adjusted_name)):
            _check_typed_text(option, text)
    if method not in METHODS:
        raise _usage(f"--method is {'|'.join(METHODS)}: a multiple, a discounted cash flow or a target is "
                     "no value of a part")
    if own:
        stake = (held, carrying, less, sub, share, issued)
        if method != "market" or any(v is not None for v in stake):
            raise _usage("--self takes --shares and --price, or --value: nothing of the balance sheet, nor "
                         "--share or --issued")
    elif held not in HELD:
        raise _usage(f"--held is {'|'.join(HELD)}")
    if line not in LINES.get(held, (None,)):
        raise _usage("--line says where the balance sheet has the part: noncurrent|liquid|current|unknown "
                     "with --held financial, investment_property|plant|unknown with --held property, and "
                     "none otherwise")
    _check_kind(kind)
    _check_lender(store, company_id)  # said first; read again under the write lock
    subsidiary = None if sub is None else sub.company_id
    _check_owner(store, pdf, {company_id, *own_companies, *([subsidiary] if subsidiary else [])})

    texts = {"value": value, "shares": shares, "price": price, "share": share, "carrying": carrying,
             "less": less, "issued": issued, "treasury": treasury, "group_goodwill": group_goodwill,
             "adjusted": adjusted}
    figures = {role: _figure(role, text, page, scale) for role, text in texts.items() if text is not None}
    _check_counts(texts, figures, scale)
    if held == "consolidated":
        if sub is None or share is None:
            raise _usage("a consolidated part takes --from, the subsidiary already fetched, and --share")
        if carrying is not None or less is not None:
            raise _usage("the carrying amount of a consolidated part is computed: no --carrying, no --less")
        if subsidiary in (company_id, *own_companies):
            raise _usage("--from is the subsidiary, not the company itself")
        if name.casefold() != " ".join(sub.name.split()).casefold() and not _same_company(name, sub.name):
            raise _usage(f"--name of a consolidated part is that of the --from company, {sub.name!r}")
    elif sub is not None or group_goodwill is not None or created_by_group is not None:
        raise _usage("--from, --group-goodwill and --created-by-group are of --held consolidated")
    elif not own and carrying is None:
        raise _usage("--carrying is what the balance sheet has for the part, with its page")
    if group_goodwill is not None and created_by_group is not None:
        raise _usage("--group-goodwill or --created-by-group, not both")
    if treasury is not None:
        if not own or shares is None:
            raise _usage("--treasury is of --self, with --shares")
        if amount("treasury", figures["treasury"]) >= amount("shares", figures["shares"]):
            raise _usage("--treasury is fewer than --shares: the shares held by the company are among those "
                         "issued")
    if method == "book" and {"value", "shares", "price", "issued"} & set(figures):
        raise _usage("--method book records the carrying amount only")
    priced = {"shares", "price"} <= set(figures) or {"issued", "price", "share"} <= set(figures)
    if method == "market" and "value" not in figures and not priced:
        raise _usage("--method market takes --shares and --price, --issued with --price and --share, or "
                     "--value")
    if method in ("appraised", "stated"):
        if "value" not in figures or definition is None or definition_page is None:
            raise _usage(f"--method {method} takes --value, --definition and --definition-page")
    if "less" in figures and amount("less", figures["less"]) >= amount("carrying", figures["carrying"]):
        raise _usage("--less takes something off the carrying amount: it is smaller than --carrying")
    if ((definition is None) != (definition_page is None)
            or (other_class is None) != (other_class_page is None)
            or (created_by_group is None) != (created_by_group_page is None)):
        raise _usage("a passage and its page go together")
    if (adjusted is None) != (not (adjusted_name or "").strip()):
        raise _usage("--adjusted and --adjusted-name go together")
    if adjusted is not None and not own and held != "consolidated":
        raise _usage("--adjusted is of --self or of a consolidated part")
    if settled_by is not None:
        if settled_page is None:
            if settled_quote is None or "issued" not in figures or not {"shares", "share"} <= set(figures):
                raise _usage("--settled-by takes --settled-quote, --shares, --issued and --share; or "
                             "--settled-quote, --shares and --settled-page")
        elif settled_quote is None or "shares" not in figures or "issued" in figures or own:
            raise _usage("--settled-page goes with --settled-quote and the --shares of a stake, and with no "
                         "--issued")
        if sha256_file(settled_by) == sha256_file(pdf):
            raise _usage("--settled-by is another document: the part's own report, or its exchange")
    elif settled_quote is not None or settled_page is not None:
        raise _usage("--settled-quote and --settled-page are of --settled-by")

    currency = currency or reporting_currency
    if currency in PENCE:
        raise PartError("group_part_currency", f"{currency} is pence and no currency of its own: "
                                               "--price <N>@<page>:pence, with --currency GBP")
    if "price" in figures and figures["price"].scale == "pence" and currency != "GBP":
        raise PartError("group_part_currency", "<N>@<page>:pence is a price in pence: --currency GBP")
    if reporting_currency is None or not (currency and len(currency) == 3 and currency.isupper()):
        raise PartError("group_part_currency", "the company needs a stored currency, and --currency is a "
                                               "three letter code")
    years = grid.years
    if fiscal_year not in years:
        raise PartError("group_part_year_not_stored",
                        f"fiscal year {fiscal_year} is not stored (stored: {', '.join(map(str, years))})")
    end = date.fromisoformat(grid.period_end(fiscal_year))
    if sub is not None:
        if sub.period_end != end.isoformat():
            closes = (f"closes on {sub.period_end}" if sub.period_end is not None
                      else "has no accounts of that year")
            raise PartError("group_part_from_other_date",
                            f"the subsidiary {closes}, the group closes on {end.isoformat()}")
        if sub.currency != reporting_currency:
            raise PartError("group_part_from_other_currency",
                            f"the subsidiary reports in {sub.currency}, the group in {reporting_currency}")

    # the figures of the report of the part, and what the document of --settled-by prints: the shares issued,
    # or (--settled-page) the same number of shares
    of_report, theirs = dict(figures), {}
    if settled_by is not None and settled_page is None:
        theirs = {"issued": of_report.pop("issued")}
    elif settled_by is not None:
        theirs = {"shares": replace(figures["shares"], page=settled_page)}
    settled = None
    try:
        check_quotes(quotes, BACKS, max(MAX_QUOTES, len(of_report) + 1))
        of_report, held_on, marks = _read_figures(pdf, of_report, quotes)
        if settled_by is not None:
            check_quotes([settled_quote], BACKS)
            theirs, settled_on, settled_marks = _read_figures(settled_by, theirs, [settled_quote])
            group = store.company(company_id).name
            if settled_page is not None and not _names(settled_quote, group):
                raise PartError("group_part_settled_without_group",
                                f"{settled_quote!r} does not name {group}: quote a passage that prints the "
                                "number beside its name")
            settled = {"form": "issued" if settled_page is None else "shares",
                       "pdf_sha256": sha256_file(settled_by), "pdf_path": str(settled_by.resolve()),
                       "quote": " ".join(settled_quote.split()),
                       "page": theirs["issued"].page if settled_page is None else settled_page}
        figures = {r: of_report[r] if r in of_report else theirs[r] for r in figures}
        if price is not None and not price.endswith(":pence") and any(
                _PENCE_AFTER.match(folded, stop) or _PENCE_BEFORE.search(folded, 0, start)
                for folded, start, stop in _runs(figures["price"], held_on[figures["price"].page],
                                                 marks[figures["price"].page])):
            raise _usage("the quotation prints the price in pence: --price <N>@<page>:pence, with "
                         "--currency GBP")
        names = [name, store.company(company_id).name, *([sub.name] if sub else [])]
        for role in ("price", "value"):  # --carrying is of the books; a count has no currency
            if role in figures and (other := _in_another_currency(
                    role, figures, held_on, marks, currency, reporting_currency, names)):
                unclear = ", which does not say which currency" if other.casefold() in _UNCLEAR else ""
                raise PartError("group_part_price_currency",
                                f"the quotation of --{role} says {other!r}{unclear}, and does not show that "
                                f"the figure is in {currency}: quote the --{role} with its own currency "
                                "beside it, in a passage without that of another figure; only if the report "
                                f"prints it in another currency, give --currency <code> of the --{role}")
        if definition is not None:
            with _as_a_part():
                _check_definition(definition, quotes, [p.figure for p in figures.values()])
        for passage, on in ((definition, definition_page), (other_class, other_class_page),
                            (created_by_group, created_by_group_page)):
            if passage is not None:
                check_quotes([passage], BACKS)
                check_on_page(pdf, on, [passage], BACKS)
    except PageQuoteError as exc:
        raise PartError(exc.code, str(exc)) from exc
    if method in ("appraised", "stated") and any(VALUE_IN_USE.search(t) for t in (*quotes, definition)):
        raise PartError("group_part_value_in_use", "a value in use is no market value of a part")
    _check_date(of_report, held_on, marks, end, fiscal_year)
    if settled is not None:
        _check_date(theirs, settled_on, settled_marks, end, fiscal_year)
    total = None if method == "book" else _value(figures)
    if {"shares", "issued", "share"} <= set(figures):
        fraction = amount("shares", figures["shares"]) / amount("issued", figures["issued"])
        if not agree(fraction, figures, ("shares", "issued"), "share"):
            raise PartError("group_part_shares_against_stake",
                            f"{figures['shares'].figure} of {figures['issued'].figure} shares is "
                            f"{fraction:.4%}, and the stake printed is {figures['share'].figure} %")
    others = []
    if not own and "shares" in figures:
        part = figures["shares"]
        found, others = other_rows(pdf, part.figure, name, marks[part.page], store.company(company_id).name)
        if found and settled is None:
            raise PartError("shares_under_two_names",
                            f"{part.figure} is also in the row of another name (pages "
                            f"{', '.join(map(str, found))}). Settle it with another document, the part's own "
                            "report or its exchange, in one of two ways: --settled-by <pdf> --settled-quote "
                            '"<text>" --issued <N>@<page> --share <N>, its shares issued, which must give '
                            'the stake; or --settled-by <pdf> --settled-quote "<text>" --settled-page <N>, a '
                            "passage that prints this number of shares beside the name of the group")
    if settled is not None:
        _check_whose(settled_by, name, others)

    row = dict(
        company_id=company_id, fiscal_year=fiscal_year, name=name, own=int(own), method=method, held=held,
        line=line,
        value=None if total is None else format(total, "f"), currency=currency,
        figures=json.dumps({r: p.as_dict() for r, p in figures.items()}),
        quotes=json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
        definition=None if definition is None else " ".join(definition.split()),
        definition_page=definition_page,
        other_class=None if other_class is None else " ".join(other_class.split()),
        other_class_page=other_class_page, from_company=subsidiary,
        created_by_group=None if created_by_group is None else " ".join(created_by_group.split()),
        created_by_group_page=created_by_group_page,
        settled_by=None if settled is None else json.dumps(settled, ensure_ascii=False),
        adjusted_name=None if adjusted_name is None else " ".join(adjusted_name.split()),
        pdf_sha256=sha256_file(pdf), pdf_path=str(pdf.resolve()),
        reason=reason.strip(), created_at=(now or datetime.now()).isoformat(timespec="seconds"))
    with store.atomic() as db:  # the write lock first: what is checked is what is written beside
        _check_lender(store, company_id)
        in_year = [p for p in group_parts_for(store, company_id) if p.fiscal_year == fiscal_year]
        _check_once(in_year, name, own, figures, subsidiary, total=total)
        if settled is not None and any(_is_report_of(store, c, settled["pdf_sha256"])
                                       for c in (company_id, *own_companies)):
            raise _usage("--settled-by is a report of this company: give the part's own report, or its "
                         "exchange")
        theirs = [taken[p.from_company] for p in in_year
                  if p.held == "consolidated" and p.method in VALUED and p.from_company in taken]
        if not own and held != "consolidated":
            _check_fits(grid, signs, fiscal_year, held, line, figures, in_year, theirs)
        elif held == "consolidated" and method in VALUED:  # the parts recorded before it, against it too
            for where in sorted({(p.held, p.line) for p in in_year if "carrying" in p.figures},
                                key=str):
                _check_fits(grid, signs, fiscal_year, *where, None, in_year, [*theirs, sub])
        cur = db.execute(f"INSERT INTO group_part ({', '.join(row)}) VALUES "
                         f"({', '.join('?' * len(row))})", tuple(row.values()))
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (cur.lastrowid,)).fetchone())
