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
from collections.abc import Collection, Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Any

from valor.calc import Grid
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
)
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
from valor.realestate import GENERAL, Kind
from valor.runfile import sha256_file
from valor.sharecount import quoted_marks
from valor.stakes import INVESTMENT_PROPERTY, financial_ceiling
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
# a number of shares below this, under a scale of money, may well be in thousands or millions: it says which
SHORT_COUNT = 10_000_000
# what follows, and what comes before, a price printed in pence. GBp is told from GBP by its small p
_PENCE_AFTER = re.compile(r"\s*\(?(?:[pP](?!\w)|GBp(?!\w)|(?i:gbx|pence|penny)(?!\w))")
_PENCE_BEFORE = re.compile(r"(?<!\w)(?:GBp|(?i:gbx|pence|penny)|[pP](?=\)))\)?\s*:?\s*$")
VALUE_IN_USE = re.compile(r"(?i)\b(?:value[- ]in[- ]use|valor en uso|nutzungswert|valeur d'utilité|"
                          r"valore d'uso)\b")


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


def _check_owner(store: Store, pdf: Path, own: set[str]) -> None:
    """The PDF is not a stored report of a company that has nothing to do with this one."""
    digest = sha256_file(pdf)
    for other in store.companies():
        if other.company_id not in own and (
                any(r.report_id == digest for r in store.pdf_reports(other.company_id))
                or any(d.url == f"pdf:{digest}" for d in store.documents(other.company_id))):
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
        out["figures"] = {role: asdict(part) for role, part in self.figures.items()}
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


def agree(found: Decimal, factors: Sequence[tuple[str, Part]], printed: tuple[str, Part]) -> bool:
    """Whether the product of ``factors``, ``found``, is the ``printed`` figure up to the rounding of the
    digits of all of them."""
    slack = sum((_half_unit(r, p) / amount(r, p) for r, p in factors), Decimal(0)) * abs(found)
    return abs(found - amount(*printed)) <= slack + _half_unit(*printed)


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
    if _number(part) <= 0:
        raise _usage(f"{option} is more than 0")
    if role in ("shares", "issued") and amount(role, part) % 1:
        raise _usage(f"{option} is a whole number of shares, and {text} is not")
    if role == "share" and _number(part) > 100:
        raise _usage(f"{option} is a percentage of the capital: 100 at most")
    kept = "pence" if pence else None if role in TYPED else part.scale
    return Part(part.figure, part.page, kept)


def _check_counts(texts: Mapping[str, str | None], figures: Mapping[str, Part], scale: str | None) -> None:
    """In a record with figures under a scale, a short number of shares may be under it: it says its own."""
    if scale in (None, "units") and all(p.scale in (None, "units", "pence") for p in figures.values()):
        return
    for role in ("shares", "issued"):
        if role in figures and ":" not in texts[role] and _number(figures[role]) < SHORT_COUNT:
            figure, page = figures[role].figure, figures[role].page
            raise _usage(f"--{role} {figure} is a count in units unless it says otherwise, and the record "
                         f"has figures under a scale: say its own, {figure}@{page}:thousands or "
                         f"{figure}@{page}:units")


def _value(figures: Mapping[str, Part]) -> Decimal | None:
    """Shares by price, or issued shares by price by the share owned; a printed value wins when it agrees."""
    roles = _factors(figures)
    computed = None
    if roles:
        computed = Decimal(1)
        for role in roles:
            computed *= amount(role, figures[role])
    printed = figures.get("value")
    if printed is None:
        return computed
    if computed is not None and not agree(computed, [(r, figures[r]) for r in roles], ("value", printed)):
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
DATED = ("value", "price", "shares", "issued", "carrying", "less")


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


# ---- the balance sheet -----------------------------------------------------------------------


def ceiling(grid: Grid, signs: Mapping[str, str], year: int, held: str) -> Decimal | None:
    """What the balance sheet can hold of parts ``held`` that way; ``None`` when nothing says."""
    def line(name: str) -> Decimal:
        return grid.v(name, year).value or Decimal(0)

    if held == "associate" and grid.v("associates_investments", year).value is not None:
        return line("associates_investments")
    if held == "property":  # surplus property may also sit in the plant
        tagged_property = [Decimal(signs[INVESTMENT_PROPERTY])] if INVESTMENT_PROPERTY in signs else []
        plant = grid.v("ppe_net", year).value
        if tagged_property or plant is not None:
            return sum(tagged_property, plant or Decimal(0))
    tagged = financial_ceiling(signs)
    if held == "financial" and tagged is not None:
        return tagged + sum(map(line, ("other_current_financial_assets", "marketable_current",
                                       "marketable_noncurrent")), Decimal(0))
    total = grid.v("total_assets", year).value
    if total is None:
        return None
    not_holders = (*NOT_A_HOLDER, *(("ppe_net",) if held == "financial" else ()))
    return total - sum(map(line, not_holders), Decimal(0))


# ---- the store -------------------------------------------------------------------------------


def _check_kind(kind: Kind) -> None:
    if kind.candidate is not None:
        raise PartError("kind_undecided", "the kind of this company is undecided: answer it first")
    if kind.kind != GENERAL:
        raise PartError("parts_not_for_kind", "the parts are of a general company: a property company or a "
                                              "developer has its own measures")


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
    return sum((_half_unit(r, figures[r]) / amount(r, figures[r]) for r in _factors(figures)),
               Decimal(0)) * abs(total)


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


def _check_once(held: Sequence[GroupPart], name: str, own: bool, figures: Mapping[str, Part], *,
                total: Decimal | None = None) -> None:
    """One part per name, and one per stake."""
    for other in held:
        if (other.name.casefold() == name.casefold() or (own and other.own)
                or _same_stake(other, figures, total)):
            raise PartError("group_part_exists",
                            f"{other.name!r} (id {other.id}) already holds this name or these figures: "
                            "remove it first")


def add_group_part(
        store: Store, *, company_id: str, fiscal_year: int, pdf: Path, quotes: Sequence[str], reason: str,
        grid: Grid, signs: Mapping[str, str], kind: Kind, reporting_currency: str | None, name: str | None,
        method: str | None, held: str | None = None, value: str | None = None, shares: str | None = None,
        price: str | None = None, share: str | None = None, carrying: str | None = None,
        less: str | None = None, scale: str | None = None, page: int | None = None,
        currency: str | None = None, definition: str | None = None, definition_page: int | None = None,
        other_class: str | None = None, other_class_page: int | None = None,
        own_companies: Sequence[str] = (), now: datetime | None = None) -> GroupPart:
    """Record a part after every check; nothing is written if one fails."""
    name = " ".join((name or "").split())
    if not name or not reason.strip():
        raise _usage("a part needs --name and --reason")
    with _as_a_part():
        for option, text in (("--name", name), ("--reason", reason), ("--definition", definition)):
            _check_typed_text(option, text)
    if method not in METHODS:
        raise _usage(f"--method is {'|'.join(METHODS)}: a multiple, a discounted cash flow or a target is "
                     "no value of a part")
    if held not in HELD:
        raise _usage(f"--held is {'|'.join(HELD)}")
    _check_kind(kind)
    _check_lender(store, company_id)  # said first; read again under the write lock
    _check_owner(store, pdf, {company_id, *own_companies})

    texts = {"value": value, "shares": shares, "price": price, "share": share, "carrying": carrying,
             "less": less}
    figures = {role: _figure(role, text, page, scale) for role, text in texts.items() if text is not None}
    _check_counts(texts, figures, scale)
    if carrying is None:
        raise _usage("--carrying is what the balance sheet has for the part, with its page")
    if method == "book" and {"value", "shares", "price"} & set(figures):
        raise _usage("--method book records the carrying amount only")
    if method == "market" and "value" not in figures and not {"shares", "price"} <= set(figures):
        raise _usage("--method market takes --shares and --price, or --value")
    if method in ("appraised", "stated"):
        if "value" not in figures or definition is None or definition_page is None:
            raise _usage(f"--method {method} takes --value, --definition and --definition-page")
    if "less" in figures and amount("less", figures["less"]) >= amount("carrying", figures["carrying"]):
        raise _usage("--less takes something off the carrying amount: it is smaller than --carrying")
    if ((definition is None) != (definition_page is None)
            or (other_class is None) != (other_class_page is None)):
        raise _usage("a passage and its page go together")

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

    try:
        check_quotes(quotes, BACKS, max(MAX_QUOTES, len(figures) + 1))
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
        figures = {r: _as_on_the_page(p, held_on[p.page], marks[p.page]) for r, p in figures.items()}
        if price is not None and not price.endswith(":pence") and any(
                _PENCE_AFTER.match(folded, stop) or _PENCE_BEFORE.search(folded, 0, start)
                for folded, start, stop in _runs(figures["price"], held_on[figures["price"].page],
                                                 marks[figures["price"].page])):
            raise _usage("the quotation prints the price in pence: --price <N>@<page>:pence, with "
                         "--currency GBP")
        if definition is not None:
            with _as_a_part():
                _check_definition(definition, quotes, [p.figure for p in figures.values()])
        for passage, on in ((definition, definition_page), (other_class, other_class_page)):
            if passage is not None:
                check_quotes([passage], BACKS)
                check_on_page(pdf, on, [passage], BACKS)
    except PageQuoteError as exc:
        raise PartError(exc.code, str(exc)) from exc
    if method in ("appraised", "stated") and any(VALUE_IN_USE.search(t) for t in (*quotes, definition)):
        raise PartError("group_part_value_in_use", "a value in use is no market value of a part")
    _check_date(figures, held_on, marks, end, fiscal_year)
    total = None if method == "book" else _value(figures)

    row = dict(
        company_id=company_id, fiscal_year=fiscal_year, name=name, own=0, method=method, held=held,
        value=None if total is None else format(total, "f"), currency=currency,
        figures=json.dumps({r: asdict(p) for r, p in figures.items()}),
        quotes=json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
        definition=None if definition is None else " ".join(definition.split()),
        definition_page=definition_page,
        other_class=None if other_class is None else " ".join(other_class.split()),
        other_class_page=other_class_page, pdf_sha256=sha256_file(pdf), pdf_path=str(pdf.resolve()),
        reason=reason.strip(), created_at=(now or datetime.now()).isoformat(timespec="seconds"))
    with store.atomic() as db:  # the write lock first: what is checked is what is written beside
        _check_lender(store, company_id)
        in_year = [p for p in group_parts_for(store, company_id) if p.fiscal_year == fiscal_year]
        _check_once(in_year, name, False, figures, total=total)
        if held != "consolidated":
            booked = [amount("carrying", p.figures["carrying"])
                      - (amount("less", p.figures["less"]) if "less" in p.figures else 0)
                      for p in in_year if p.held == held and "carrying" in p.figures]
            mine = amount("carrying", figures["carrying"]) - (
                amount("less", figures["less"]) if "less" in figures else 0)
            most = ceiling(grid, signs, fiscal_year, held)
            if most is not None and sum(booked, mine) > most * FIT:
                raise PartError("group_part_too_large",
                                f"the {held} parts would carry {sum(booked, mine)} and the balance sheet "
                                f"holds {most}")
        cur = db.execute(f"INSERT INTO group_part ({', '.join(row)}) VALUES "
                         f"({', '.join('?' * len(row))})", tuple(row.values()))
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (cur.lastrowid,)).fetchone())
