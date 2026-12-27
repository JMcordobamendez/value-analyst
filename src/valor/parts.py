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
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Any

from valor.calc import Grid
from valor.model import Source
from valor.pagequote import (
    MAX_QUOTES,
    PageQuoteError,
    check_on_page,
    check_quotes,
    check_typed,
    printed_values,
)
from valor.printed import (
    BACKS,
    FIGURE,
    Part,
    PrintedMeasureError,
    _check_definition,
    _check_figure,
    _check_typed_text,
    _only_negative,
    _placed,
    _quoted_on,
)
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
    """Whether its figures are SEC XBRL or its accounts US GAAP."""
    filed = (company.detail or {}).get("source", Source.SEC_XBRL.value) == Source.SEC_XBRL.value
    return filed or company.accounting_standard == "us-gaap"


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


def amount(role: str, part: Part) -> Decimal:
    """A figure in units: money and counts by their scale, a share of the capital as a fraction."""
    with localcontext(Context(prec=len(part.figure) + 20)):
        number = Decimal(part.figure.replace(",", ""))
        if role == "share":
            return number / 100
        return number if role == "price" else number * SCALES[part.scale]


def _half_unit(role: str, part: Part) -> Decimal:
    """Half of the last digit printed, in the units of ``amount``."""
    exponent = Decimal(part.figure.replace(",", "")).as_tuple().exponent
    half = Decimal(5).scaleb(exponent - 1)
    if role == "share":
        return half / 100
    return half if role == "price" else half * SCALES[part.scale]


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
    # A typed figure is never guessed (``check_typed``). Money and counts take the comma as the mark of
    # thousands, as --part does, and a price and a percentage the point as the decimal mark: a figure typed
    # with the other mark, as a European report prints it, may be read two ways.
    if ("," if role in TYPED else ".") in part.figure:
        try:
            check_typed(part.figure, option)
        except PageQuoteError as exc:
            raise PartError(exc.code, str(exc)) from exc
    if Decimal(part.figure.replace(",", "")) <= 0:
        raise _usage(f"{option} is more than 0")
    return Part(part.figure, part.page, None if role in TYPED else part.scale)


def _value(figures: Mapping[str, Part]) -> Decimal | None:
    """Shares by price, or issued shares by price by the share owned; a printed value wins when it agrees."""
    roles: tuple[str, ...] = ()
    if "shares" in figures and "price" in figures:
        roles = ("shares", "price")
    elif all(r in figures for r in ("issued", "price", "share")):
        roles = ("issued", "price", "share")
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

_MONTHS = ("january enero januar janvier gennaio jan ene", "february febrero februar février febbraio feb",
           "march marzo märz mars mar", "april abril avril aprile apr abr", "may mayo mai maggio",
           "june junio juni juin giugno jun", "july julio juli juillet luglio jul",
           "august agosto août aug ago", "september septiembre septembre settembre sep sept",
           "october octubre oktober octobre ottobre oct", "november noviembre novembre nov",
           "december diciembre dezember décembre dicembre dec dic")
MONTHS = {name: number for number, names in enumerate(_MONTHS, start=1) for name in names.split()}
_MONTH = "|".join(sorted(MONTHS, key=len, reverse=True))
_ORDINAL = r"(?:st|nd|rd|th|er|\.|º)?"
_DMY = re.compile(rf"\b(\d{{1,2}}){_ORDINAL}(?:-|\s+(?:de\s+)?)({_MONTH})\b\.?"
                  rf"(?:(?:\s*(?:,|de|del|-)?\s*(\d{{4}})|-(\d{{2}}))\b)?")
_MDY = re.compile(rf"\b({_MONTH})\.?\s+(\d{{1,2}}){_ORDINAL}(?!\d)(?:\s*,?\s*(\d{{4}})\b)?")
_MY = re.compile(rf"\b({_MONTH})(?:\.?\s+(?:de\s+|del\s+)?(\d{{4}})|-(\d{{4}}|\d{{2}}))\b")
_NUMERIC = re.compile(r"\b(\d{1,2})[./-](\d{1,2})[./-](\d{4})\b")
_SHORT = re.compile(r"\b(\d{1,2})([./-])(\d{1,2})\2(\d{2})\b")
_ISO = re.compile(r"\b(\d{4})-(\d{2})-(\d{2})\b")
# with the year printed beside them, if any: the year-end of another year is another day
CLOSE_WORDS = re.compile(r"(?:\b(20\d\d)\s+)?\b(?:year[- ]end|cierre del ejercicio|fecha de cierre|"
                         r"balance[- ]sheet date)\b(?:\s+(?:of\s+|de\s+|del\s+)?(20\d\d)\b)?")
OTHER_DAY = re.compile(r"\b(?:date of (?:exercise|grant|acquisition|signing|approval|the transaction|issue)|"
                       r"fecha de (?:ejercicio|concesión|adquisición|firma|formulación))\b")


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


def _dates(text: str) -> list[tuple[int | None, int, int | None]]:
    """(day, month, year) of every date of a quotation, the parts it does not give as ``None``."""
    found: list[tuple[int | None, int, int | None]] = []
    rest = text.casefold()

    def take(pattern: re.Pattern, read) -> None:
        nonlocal rest
        for m in pattern.finditer(rest):
            found.append(read(m))
        rest = pattern.sub(" ", rest)

    take(_ISO, lambda m: (int(m[3]), int(m[2]), int(m[1])))
    take(_NUMERIC, lambda m: _numeric(m[1], m[2], m[3]))
    take(_SHORT, lambda m: _numeric(m[1], m[3], m[4]))
    take(_DMY, lambda m: (int(m[1]), MONTHS[m[2]], _year(m[3] or m[4])))
    take(_MDY, lambda m: (int(m[2]), MONTHS[m[1]], _year(m[3])))
    take(_MY, lambda m: (None, MONTHS[m[1]], _year(m[2] or m[3])))
    return found


def _is_close(found: tuple[int | None, int, int | None], end: date) -> bool:
    day, month, year = found
    return month == end.month and day in (None, end.day) and year in (None, end.year)


def _close_words(text: str, end: date) -> list[bool]:
    """For each «year-end» and the like of a quotation, whether it is the one of the close."""
    return [all(int(y) == end.year for y in m.groups() if y) for m in CLOSE_WORDS.finditer(text.casefold())]


def names_close(text: str, end: date) -> bool:
    return any(_close_words(text, end)) or any(_is_close(d, end) for d in _dates(text))


def other_date(text: str, end: date) -> bool:
    return (bool(OTHER_DAY.search(text.casefold())) or not all(_close_words(text, end))
            or any(not _is_close(d, end) for d in _dates(text)))


def _check_date(figures: Mapping[str, Part], held: Mapping[int, Sequence[str]], marks: Mapping,
                end: date) -> None:
    """The quotation that prints the price, or the value, names no other day, and a quotation of its page
    names the close."""
    for part in (figures[role] for role in ("price", "value") if role in figures):
        wanted = Decimal(part.figure.replace(",", ""))
        printing = [q for q in held[part.page] if wanted in printed_values(q, marks[part.page])]
        if not (any(names_close(q, end) for q in held[part.page])
                and any(not other_date(q, end) for q in printing)):
            raise PartError("group_part_date_not_close",
                            f"the figure of a part is of {end.isoformat()}: quote a passage of page "
                            f"{part.page} that names that day, and the one that prints the figure names no "
                            "other")


# ---- the balance sheet -----------------------------------------------------------------------


def ceiling(grid: Grid, signs: Mapping[str, str], year: int, held: str) -> Decimal | None:
    """What the balance sheet can hold of parts ``held`` that way; ``None`` when nothing says."""
    def line(name: str) -> Decimal:
        return grid.v(name, year).value or Decimal(0)

    if held == "associate" and grid.v("associates_investments", year).value is not None:
        return line("associates_investments")
    if held == "property" and INVESTMENT_PROPERTY in signs:
        return Decimal(signs[INVESTMENT_PROPERTY])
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
    if answer == "material" and group_parts_for(store, company_id):
        raise PartError("financial_part_consolidated",
                        "with a material lending business consolidated there are no parts: remove them first")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.atomic() as db:
        db.execute("INSERT OR REPLACE INTO group_lender (company_id, answer, quote, page, pdf_sha256, "
                   "pdf_path, created_at) VALUES (?,?,?,?,?,?,?)",
                   (company_id, answer, " ".join(quote.split()), page, sha256_file(pdf), str(pdf.resolve()),
                    stamp))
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


def _check_once(held: Sequence[GroupPart], name: str, own: bool, figures: Mapping[str, Part]) -> None:
    """One part per name, and one name per figure: the value, or the shares, of one part is of no other."""
    for other in held:
        same = [r for r in ("value", "shares", "issued") if r in figures and r in other.figures
                and (amount(r, other.figures[r]), other.figures[r].page)
                == (amount(r, figures[r]), figures[r].page)]
        if other.name.casefold() == name.casefold() or (own and other.own) or same:
            raise PartError("group_part_exists",
                            f"{other.name!r} (id {other.id}) already holds this name or figure: remove it "
                            "first")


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
    lender = lender_for(store, company_id)
    if lender is None:
        raise PartError("lender_not_answered", "answer about lenders first: valor group-part <company> "
                                               "lender none|material|unknown --pdf --page --quote")
    if lender["answer"] == "material":
        raise PartError("financial_part_consolidated", "the company consolidates a material lending business")
    _check_owner(store, pdf, {company_id, *own_companies})

    texts = {"value": value, "shares": shares, "price": price, "share": share, "carrying": carrying,
             "less": less}
    figures = {role: _figure(role, text, page, scale) for role, text in texts.items() if text is not None}
    if carrying is None:
        raise _usage("--carrying is what the balance sheet has for the part, with its page")
    if method == "book" and {"value", "shares", "price"} & set(figures):
        raise _usage("--method book records the carrying amount only")
    if method == "market" and "value" not in figures and not {"shares", "price"} <= set(figures):
        raise _usage("--method market takes --shares and --price, or --value")
    if method in ("appraised", "stated"):
        if "value" not in figures or definition is None or definition_page is None:
            raise _usage(f"--method {method} takes --value, --definition and --definition-page")
    if ((definition is None) != (definition_page is None)
            or (other_class is None) != (other_class_page is None)):
        raise _usage("a passage and its page go together")

    currency = currency or reporting_currency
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
    if method != "book":
        _check_date(figures, held_on, marks, end)
    total = None if method == "book" else _value(figures)

    in_year = [p for p in group_parts_for(store, company_id) if p.fiscal_year == fiscal_year]
    _check_once(in_year, name, False, figures)
    if held != "consolidated":
        booked = [amount("carrying", p.figures["carrying"])
                  - (amount("less", p.figures["less"]) if "less" in p.figures else 0)
                  for p in in_year if p.held == held and "carrying" in p.figures]
        mine = amount("carrying", figures["carrying"]) - (
            amount("less", figures["less"]) if "less" in figures else 0)
        most = ceiling(grid, signs, fiscal_year, held)
        if most is not None and sum(booked, mine) > most * FIT:
            raise PartError("group_part_too_large",
                            f"the {held} parts would carry {sum(booked, mine)} and the balance sheet holds "
                            f"{most}")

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
    return _insert(store, row)


def _insert(store: Store, row: Mapping[str, Any]) -> GroupPart:
    columns = ", ".join(row)
    marks = ", ".join("?" * len(row))
    try:
        with store.atomic() as db:
            cur = db.execute(f"INSERT INTO group_part ({columns}) VALUES ({marks})", tuple(row.values()))
    except sqlite3.IntegrityError as exc:
        raise PartError("group_part_exists", "there is already a part of that name in force") from exc
    return _row(store.conn.execute("SELECT * FROM group_part WHERE id = ?", (cur.lastrowid,)).fetchone())
