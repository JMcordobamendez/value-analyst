"""The arithmetic that lets a figure read in a picture in (spec, printed images §4 and §5): the table's own
printed numbers must bound it within 1 %, an amount must also be tied to the accounts, and the column must be
of the year. The session chooses neither signs nor which rows of a sum to leave out, and whatever may be of
another year or of part of a year is refused. Pure: a reading, what the command names, and the tagged
accounts."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from valor.imageread import Figure, Reading, cell_at, figure, fold_name, index_of, place
from valor.imagetable import ImageError
from valor.pagequote import fold

LIMIT = Decimal("0.01")  # the farthest value the checks let through, over the figure
ANCHOR_DIGITS = 3
HUNDRED = Decimal(100)
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
# the names a report writes its months with: English, Spanish, French, German, Italian, Portuguese
_MONTHS = (
    r"jan(?:uary|uar|vier|v)?|jänner|enero|ene|gennaio|janeiro",
    r"feb(?:ruary|ruar)?|febrero|f[eé]vr(?:ier)?|f[eé]v|febbraio|fevereiro",
    r"mar(?:ch)?|marzo|m[aä]rz|mär|maerz|mars|março",
    r"apr(?:il)?|abril|abr|avr(?:il)?|aprile",
    r"may|mayo|mai|maggio|maio",
    r"june?|junio|juni|juin|giugno|junho",
    r"july?|julio|juli|juil(?:let)?|luglio|julho",
    r"aug(?:ust)?|agosto|ago|ao[uû]t",
    r"sep(?:t(?:ember|embre)?)?|septiembre|settembre|setembro",
    r"oct(?:ober|obre)?|octubre|okt(?:ober)?|ottobre|outubro",
    r"nov(?:ember|embre)?|noviembre|novembre|novembro",
    r"dec(?:ember)?|d[eé]c(?:embre)?|dez(?:ember|embro)?|diciembre|dic(?:embre)?",
)
_NAMES = "|".join(_MONTHS)
_ROMAN = r"(?-i:XII|XI|IX|X|VIII|VII|VI|IV|V|III|II|I)"
MONTH = re.compile(r"(?i)\b(?:" + "|".join(f"({names})" for names in _MONTHS) + r")\b\.?")
# these are words too: a month only beside a number
AMBIGUOUS_MONTHS = {"may", "mar", "march", "mars", "mai", "ago"}
# «Dec 24» is a day of December or December 2024: a heading with it and no year is not saved by the title
MONTH_NUMBER = re.compile(rf"(?i)\b(?:{_NAMES})\b\.?\s*\d{{1,2}}(?!\d)(?!\s*,?\s*(?:19|20)\d\d)")

# A year of two digits is whatever joins two digits to a month, to a mark of a fiscal year or period, or to
# another such number: the forms are never all listed, so what joins them decides, and doubt refuses.
# Whole dates of a year of four digits, taken out first: their days and months are no years
LONG_DATE = re.compile(
    rf"(?i)(?<!\d)(?:\d{{1,2}}(?:st|nd|rd|th)?[\s./-]*(?:de\s+)?)?(?:\b(?:{_NAMES})\b\.?|\b{_ROMAN}\b)"
    rf"[\s./'-]*(?:de\s+)?(?:19|20)\d\d(?!\d)"
    rf"|\b(?:{_NAMES})\b\.?\s*\d{{1,2}}(?:st|nd|rd|th)?\s*,?\s*(?:19|20)\d\d(?!\d)"
    r"|(?<!\d)\d{1,2}\s*[./ -]\s*\d{1,2}\s*[./ -]\s*(?:19|20)\d\d(?!\d)"
    r"|(?<!\d)(?:19|20)\d\d-\d\d-\d\d(?!\d)|(?<!\d)\d{1,2}/(?:19|20)\d\d(?!\d)")
_END = r"(?!\d|[.,]\d|\s?%)"  # the two digits are not the start of a longer number or of a percentage
_DAY = r"(?:3[01]|[12]\d|0?[1-9])"
_MONTH = r"(?:1[0-2]|0?[1-9])"
# day, month and year: «31-12-24», «31 12 24», «31.XII.24», «31 December, 24»; or «12 31 24»
SHORT_DATE = re.compile(
    rf"(?i)(?<![\d.,])(?:{_DAY}(?:st|nd|rd|th)?\s*[-/. ]\s*(?:de\s+)?"
    rf"(?:(?:{_NAMES})\b\.?|{_ROMAN}\b|{_MONTH})|{_MONTH}\s*[-/. ]\s*{_DAY})"
    rf"\s*[-/.', ]\s*(?:de\s+)?(\d\d){_END}")
# a day and a month and no year: «31/12», «31.12»
DAY_MONTH = re.compile(
    r"(?<![\d.,])(3[01]|2\d|1[3-9])\s*[./-]\s*(1[0-2]|0?[1-9])(?!\d|[.,/-]\d|\s?%)")
# joined to these the two digits are a year, however far
SURE_YEAR = re.compile(
    rf"(?i)(?:\b(?:FY|CY|YE)[\s.'/-]*|\bF[.'-]?\s?"
    rf"|\b(?:[HQ][1-4]|[1-4][HQ]|[12]S|\d{{1,2}}M|[HQ])[\s.'/-]*|(?<!\w)'"
    rf"|\b(?:{_NAMES})(?:\.?\s*[-/'.]\s*)?)(\d\d){_END}")
# joined to these, a year if within ten years of the one asked: «12-24», «XII/24», «24A», «Year 24»
NEAR_YEAR = re.compile(
    rf"(?i)(?:(?<![\d.,€$£])(?:1[0-2]|0?[1-9])[-/.']|\b{_ROMAN}\s*[-/.']\s*"
    rf"|\b(?:year|fiscal|exercise|exercice|ejercicio|exercicio|geschäftsjahr)\s*'?)(\d\d){_END}"
    r"|(?<![\d.,])(\d\d)[aef](?![^\W_])")
TWO_YEARS = re.compile(rf"(?<![\d.,])(\d\d)\s*[-/]\s*(\d\d){_END}")  # «24/25»
# a year or something else: a note mark, «Dec, 24», «24-XII», or the number alone
MAY_BE_YEAR = re.compile(
    rf"(?i)[(\[]\s*(\d\d)\s*[)\]]|\b(?:{_NAMES})\b\.?\s*,\s*(\d\d){_END}|^\s*(\d\d)\s*$"
    rf"|(?<![\d.,])([012]\d)\s*[-/.' ]\s*{_ROMAN}\b")
RAISED = re.compile(r"(?<![⁰¹²³⁴⁵⁶⁷⁸⁹])[⁰¹²³⁴⁵⁶⁷⁸⁹]{2}(?![⁰¹²³⁴⁵⁶⁷⁸⁹])")
MONTH_YEAR = re.compile(r"(?<![\d/.,-])(0?[1-9]|1[0-2])/((?:19|20)?\d{2})(?![\d/.,%])")
CHANGE = re.compile(r"(?i)[Δ∆]|\b(?:change|chg|var|variation|variance|vs|versus|variación|variacion|yoy|y/y"
                    r"|diff|difference|delta|evol|evolution|evolución|evolucion)\b")
# a column or a row of another year that names none, an opening balance among them; «current» says no year
# either, but «Current assets» is a row
PREVIOUS = re.compile(r"(?i)\b(?:previous|prior|preceding|comparative|comparison|last year|py|ly|anterior"
                      r"|precedente|comparativ[oa]|opening|beginning|brought forward|b/f"
                      r"|start of (?:the )?(?:year|period)|apertura|saldo inicial|ouverture|anfang\w*"
                      r"|vorjahr\w*|vorperiode\w*|précédente?s?|antérieure?s?|balance forward"
                      r"|(?:al )?(?:inicio|principio) del?|début d[eu']"
                      r"|restated|retraitée?s?|reexpresad[oa]s?"
                      r"|balance at (?:the )?start|(?:initial|starting) balance|solde initial"
                      r"|last (?:fy|financial year|fiscal year|period)|year before|earlier (?:year|period))\b"
                      r"|\b[ny]\s*-\s*1\b")
CURRENT = re.compile(r"(?i)(?<!non-)(?<!non )\b(?:current|corriente)\b")
PART_YEAR = re.compile(
    r"(?i)(?<![a-z0-9])(?:[hsq][1-4]|[1-4][hsqt]|t[1-4]|[1-9]m|1[01]m)(?![a-z])"
    r"|\b(?:interim|intermedi[oa]|hy|half|half-year|semi-?annual|semester|semestre|quarter|quarterly|trimestre"
    r"|trimestral|ltm|ttm|ntm|ytd|last (?:twelve|12) months|(?:three|six|nine|[369]) months)\b")
# a year that has not happened: looked for in headings and titles, and in a row only if it names a year
FORECAST = re.compile(
    r"(?i)(?:(?<!\d)(?:19|20)\d\d|\bfy\s*'?\d\d)\s*\(?[efb]\)?(?![a-z0-9])|(?<![\d.,])\d\d[ef](?![a-z0-9])"
    r"|\b(?:forecast|budget|target|guidance|outlook|projected|projection|expected|provisional|previsión"
    r"|prevision|previsiones|presupuesto|objetivo|objectif|previst[oa]s?|prévisionnel\w*)\b"
    r"|\bestimate[ds]?\b(?!\s+(?:rental|erv))|\bestimad[oa]s?\b")
# not what the company reported, wherever it is said
NOT_REPORTED = re.compile(
    r"(?i)\bpro[\s-]*forma\b|\bplan\s*'?(?:19|20)\d\d\b|\bpf\s*'?(?:(?:19|20)\d\d|\d\d)\b")
# in a title: «and outlook», and the day it was published, say nothing of the table
ASIDE = re.compile(
    r"(?i)(?:\band|&|\by)\s+outlook\b|\b(?:published|publicado)\b[^\d]{0,20}?"
    r"(?:\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|(?:\d{1,2}\s+)?[a-z]+\.?\s+(?:\d{1,2},?\s+)?(?:19|20)\d\d)")
DAY_BEFORE = re.compile(r"(?i)(?<!\d)(\d{1,2})(?:st|nd|rd|th)?[\s-]*(?:de\s+)?$")
DAY_AFTER = re.compile(r"\s*(\d{1,2})(?:st|nd|rd|th)?(?!\d)")
NUMERIC_DATE = re.compile(r"(?<![\d.,])(\d{1,2})([./-])(\d{1,2})\2(?:\d{4}|\d{2})(?![\d.,])")
ISO_DATE = re.compile(r"(?<!\d)(?:19|20)\d\d-(\d\d)-(\d\d)(?!\d)")


@dataclass(frozen=True)
class Check:
    """``row``: columns of the figure's row add up; ``column``: rows of its column; ``ratio``: two rows of
    its column divide."""

    kind: str
    spec: str


@dataclass(frozen=True)
class Asked:
    """What the command says about the picture: which cell, what checks it, what ties it to the accounts."""

    cell: tuple[str, str]
    checks: tuple[Check, ...]
    anchor: tuple[str, str, str] | None  # row, column, chart line


@dataclass(frozen=True)
class Verdict:
    decimal: str
    value: Decimal  # what the cell prints, without sign
    low: Decimal  # the values of the cell the checks also let through, without sign
    high: Decimal
    equations: tuple[str, ...]  # in Spanish figures, for the footnote
    left_out: tuple[str, ...]  # number cells of the checked row or column that no check uses
    anchor_value: Decimal | None  # the tagged figure the anchor equals


def parse_cell_name(text: str, option: str) -> tuple[str, str]:
    parts = [p.strip() for p in text.split("|")]
    if len(parts) != 2 or not all(parts):
        raise ImageError("usage", f"{option} is '<row label>|<column heading>', not {text!r}")
    return parts[0], parts[1]


def parse_anchor(text: str) -> tuple[str, str, str]:
    name, equals, line = text.rpartition("=")
    if not equals or not line.strip():
        raise ImageError("usage", f"--anchor is '<row>|<column>=<chart line>', not {text!r}")
    return (*parse_cell_name(name, "--anchor"), line.strip())


def _terms(spec: str) -> tuple[list[tuple[int, str]], str]:
    sides = spec.split("=")
    if len(sides) != 2 or not all(s.strip() for s in sides):
        raise ImageError("image_check_invalid", f"a sum is '<a>; <b> = <total>', not {spec!r}")
    terms = []
    for part in sides[0].split(";"):
        name = part.strip()
        if name.startswith("-"):
            raise ImageError("image_check_invalid", f"a term has the sign the table prints it with, not one "
                             f"of the command: {spec!r}")
        terms.append((1, name))
    total = sides[1].strip()
    names = [fold_name(n)[0] for _, n in terms] + [fold_name(total)[0]]
    if len(terms) < 2 or not all(names) or len(set(names)) != len(names):
        raise ImageError("image_check_invalid",
                         f"a sum has at least two terms and a total, all different, not {spec!r}")
    return terms, total


def _ratio(spec: str) -> tuple[str, str]:
    parts = [p.strip() for p in spec.split(" / ")]
    if len(parts) != 2 or not all(parts) or fold_name(parts[0])[0] == fold_name(parts[1])[0]:
        raise ImageError("image_check_invalid", f"a ratio is '<row> / <row>', two rows, not {spec!r}")
    return parts[0], parts[1]


def cells_of(asked: Asked) -> list[tuple[str, str]]:
    """Every cell that counts: the figure, each check and the anchor, as (row, column)."""
    row, column = asked.cell
    out = [asked.cell]
    for check in asked.checks:
        if check.kind == "ratio":
            out += [(name, column) for name in _ratio(check.spec)]
        else:
            terms, total = _terms(check.spec)
            names = [*(n for _, n in terms), total]
            out += [(row, n) if check.kind == "row" else (n, column) for n in names]
    if asked.anchor is not None:
        out.append(asked.anchor[:2])
    return out


def short_years(said: str, fiscal_year: int | None = None) -> tuple[set[int], list[str]]:
    """The years of two digits that a text writes, and what in it may be one and may not. Without
    ``fiscal_year`` every one that is joined to something counts."""

    def near(digits: str) -> bool:
        return fiscal_year is None or abs(2000 + int(digits) - fiscal_year) <= 10

    rest = LONG_DATE.sub(" | ", said)
    years = {2000 + int(y) for y in SHORT_DATE.findall(rest)}
    rest = DAY_MONTH.sub(" | ", SHORT_DATE.sub(" | ", rest))
    years |= {2000 + int(y) for y in SURE_YEAR.findall(rest)}
    years |= {2000 + int(y) for found in NEAR_YEAR.findall(rest) for y in found if y and near(y)}
    for one, other in TWO_YEARS.findall(rest):
        if int(other) == int(one) + 1 and near(one):
            years |= {2000 + int(one), 2000 + int(other)}
    maybe = [(m[0].strip(), y) for m in MAY_BE_YEAR.finditer(rest) for y in m.groups() if y]
    maybe += [(m[0], unicodedata.normalize("NFKC", m[0])) for m in RAISED.finditer(rest)]
    doubtful = [what for what, y in maybe
                if fiscal_year is not None and near(y) and 2000 + int(y) != fiscal_year]
    return years, doubtful


def years_in(text: str, fiscal_year: int | None = None) -> set[int]:
    said = fold(text)
    return ({int(y) for y in YEAR.findall(said)}
            | {int(y) if len(y) == 4 else 2000 + int(y) for _, y in MONTH_YEAR.findall(said)}
            | short_years(said, fiscal_year)[0])


def _column(reading: Reading, name: str) -> int:
    """Where the column of this name is: once, or the check fails."""
    found = index_of(reading.columns, name)
    if found is None:
        raise ImageError("image_cell_not_found", f"the readings have no column {name!r}")
    return found


def _row(reading: Reading, name: str) -> int:
    """Where the row of this name is: once, or the check fails."""
    found = index_of([r.label for r in reading.rows], name)
    if found is None:
        raise ImageError("image_cell_not_found", f"the readings have no row {name!r}")
    return found


def _places(reading: Reading, check: Check) -> tuple[list[int], int]:
    """Where the terms and the total of a sum are: columns along the row, or rows down the column."""
    terms, total = _terms(check.spec)
    find = _column if check.kind == "row" else _row
    places = [find(reading, name) for _, name in terms]
    return places, find(reading, total)


def _dated(label: str, fiscal_year: int) -> bool:
    said = fold(label)
    found = years_in(said, fiscal_year) or _days_and_months(said)
    return bool(found or PREVIOUS.search(said) or MONTH_NUMBER.search(said))


def _above(reading: Reading, at: int, fiscal_year: int) -> list[str]:
    """The headings over a row: the rows of no cells above it, up to the first that says a year or a date.
    A row of dashes or a sub-heading does not replace that one."""
    found = []
    for row in reversed(reading.rows[:at]):
        if all(figure(c).blank for c in row.cells):
            found.append(row.label)
            if _dated(row.label, fiscal_year):
                break
    return found


def _block(reading: Reading, at: int) -> list[str]:
    """What heads the block of a row: the nearest run of headings above it, those one under another together.
    A farther one, past a row of figures, heads another block. Any row with no number is read as a heading
    (it may carry the unit or dashes), but only one of empty cells, or ending in «:», closes the run: a row
    of dashes among the figures is a row of the block."""
    found, closed = [], False
    for row in reversed(reading.rows[:at]):
        if any(figure(c).run for c in row.cells):
            if closed:
                break
            continue
        found.append(row.label)
        closed = closed or not any(row.cells) or row.label.endswith(":")
    return found


def _words(text: str) -> str:
    """A name as its words are looked for: no case, accents or punctuation, and «100 %» as «100%»."""
    said = unicodedata.normalize("NFKD", fold(text)).casefold()
    said = "".join(c for c in said if not unicodedata.combining(c))
    said = re.sub(r"[^\w%]+", " ", re.sub(r"[&/+]", " and ", said))  # «NIY & topped-up» is a list
    return " ".join(re.sub(r"(?<=\d) (?=%)", "", said).split())


def _pattern(term: str) -> str:
    stem = term.endswith("*")
    return r"(?<![\w])" + re.escape(term.rstrip("*")) + (r"\w*" if stem else r"(?![\w])")


def _said(terms: Sequence[str], text: str) -> str | None:
    return next((t for t in terms if re.search(_pattern(t), text)), None)


def _lists_it_too(text: str, needs: Sequence[Sequence[str]], siblings: Sequence[str]) -> bool:
    """Whether a title names the figure itself besides its sibling: what is left without «topped up net
    initial yield» (or «net initial yield, topped up») still names it. «… and topped up» joins two."""
    names = [need for group in needs for need in group]
    # «topped up niy» first: in «niy, topped up niy» the first «niy» stays
    for pairs in (((o, n) for o in siblings for n in names), ((n, o) for n in names for o in siblings)):
        for one, two in pairs:
            text = re.sub(_pattern(one) + r"(?: epra)? " + _pattern(two), " ", text)
    return all(_said(group, text) for group in needs)


def check_names(readings: Sequence[Reading], asked: Asked, measure: str,
                needs: Sequence[Sequence[str]], refuses: Sequence[str], title_refuses: Sequence[str],
                siblings: Sequence[str]) -> None:
    """Nothing the table says of the figure makes it another one: its row, the headings of its block, its
    column, and the title and unit of the table, in both readings."""
    for reading in readings:
        row, column = asked.cell
        at = _row(reading, row)
        names = [reading.rows[at].label, *_block(reading, at),
                 reading.columns[_column(reading, column)]]
        for name in names:
            if word := _said(refuses, _words(name)):
                raise ImageError("image_row_refused", f"{measure} is never a {word!r} figure, and the table "
                                 f"says {name!r} of this cell: another cell is not tried until one passes")
        for text in (reading.title, reading.unit_text):
            said = _words(text)
            word = _said(title_refuses, said)
            if word is None and not _lists_it_too(said, needs, siblings):
                word = _said(siblings, said)
            if word:
                raise ImageError("image_row_refused", f"{measure} is never a {word!r} figure, and the table "
                                 f"is headed {text!r}: another cell is not tried until one passes")


def check_needs(readings: Sequence[Reading], asked: Asked, measure: str,
                needs: Sequence[Sequence[str]]) -> None:
    """The row or the column of the figure says what the measure is, in both readings: the arithmetic proves
    that the cell exists and the sums hold, never that it is that figure."""
    for reading in readings:
        row, column = asked.cell
        names = [reading.rows[_row(reading, row)].label, reading.columns[_column(reading, column)]]
        missing = [group for group in needs if not any(_said(group, _words(n)) for n in names)]
        if missing:
            wanted = "; and none of ".join(", ".join(repr(t.rstrip("*")) for t in g) for g in missing)
            raise ImageError("image_row_refused", f"{measure}: neither the row nor the column of "
                             f"{names[0]!r} | {names[1]!r} says any of {wanted}. It may be another figure: "
                             "another cell is not tried until one passes, the figure stays a gap")


def _days_and_months(said: str) -> list[tuple[int | None, int]]:
    """The dates a text writes, whole or in part, as (day, month); numbers as dd/mm, or mm/dd."""
    found: list[tuple[int | None, int]] = []
    for match in MONTH.finditer(said):
        month = next(n for n, g in enumerate(match.groups(), 1) if g)
        before = DAY_BEFORE.search(said, 0, match.start())
        after = DAY_AFTER.match(said, match.end())
        year = re.match(r"\s*[-' ]?\s*\d", said[match.end():])
        if match[month].casefold() in AMBIGUOUS_MONTHS and not (before or year):
            continue
        day = before or (after if after and len(after[1]) <= 2 else None)
        # «Dec-25» is a year, «Dec 24, 2025» a day
        if day is after and after is not None and not years_in(said[after.end():]):
            day = None
        found.append((None if day is None else int(day[1]), month))
    for match in NUMERIC_DATE.finditer(said):
        first, second = int(match[1]), int(match[3])
        found.append((first, second) if second <= 12 else (second, first))
    found += [(int(day), int(month)) for month, day in ISO_DATE.findall(said)]
    found += [(None, int(month)) for month, _ in MONTH_YEAR.findall(said)]
    undated = SHORT_DATE.sub(" ", LONG_DATE.sub(" ", said))
    found += [(int(day), int(month)) for day, month in DAY_MONTH.findall(undated)]
    return found


def _of_the_year(text: str, fiscal_year: int, close: date, what: str, *, one_year: bool = True,
                 forecasts: bool = True) -> None:
    """Nothing in ``text`` names another year (unless ``one_year`` is off: a title may name the year it
    compares with), part of a year, a forecast (unless ``forecasts`` is off) or a date that is not the
    close."""
    said = fold(text)
    if "?" in said:
        raise ImageError("image_year_not_named", f"the {what} {text!r} has a part no reader could read")
    short, doubtful = short_years(said, fiscal_year)
    if (years_in(said, fiscal_year) if one_year else short) - {fiscal_year}:
        raise ImageError("image_year_mismatch", f"the {what} {text!r} is not of fiscal {fiscal_year}")
    if doubtful or MONTH_NUMBER.search(said):
        raise ImageError("image_year_not_named", f"the {what} {text!r} has a number that may be another "
                         "year, a day or a note mark: record nothing from this picture and leave the figure "
                         "as a gap with this reason")
    if NOT_REPORTED.search(said):
        raise ImageError("image_year_mismatch", f"the {what} {text!r} is not what the company reported")
    if PART_YEAR.search(said) or (forecasts and FORECAST.search(said)) or any(
            month != close.month or day not in (None, close.day) for day, month in _days_and_months(said)):
        raise ImageError("image_year_mismatch", f"the {what} {text!r} is not of the year that closes on "
                         f"{close.isoformat()}: part of a year, a forecast or another date")


def _check_columns(asked: Asked) -> list[str]:
    """The columns the checks use: those of each sum across the row, and the figure's own for the others."""
    out = []
    for check in asked.checks:
        if check.kind == "row":
            terms, total = _terms(check.spec)
            out += [*(n for _, n in terms), total]
        else:
            out.append(asked.cell[1])
    return out


def _check_rows(asked: Asked) -> list[str]:
    out = []
    for check in asked.checks:
        if check.kind == "ratio":
            out += _ratio(check.spec)
        elif check.kind == "column":
            terms, total = _terms(check.spec)
            out += [*(n for _, n in terms), total]
    return out


def _no_term(text: str) -> bool:
    """A dash, «na», a blank or a printed zero: nothing a sum has to name."""
    found = figure(text)
    return found.blank or (found.run is not None and not any(c in "123456789" for c in found.run))


def _run(reading: Reading, asked: Asked, check: Check) -> None:
    """The terms and the total of a sum are one run of rows (or columns), the total at one end of it, and no
    cell with a number between them is left out."""
    places, total = _places(reading, check)
    if check.kind == "row":
        cells = reading.rows[_row(reading, asked.cell[0])].cells
    else:
        at = _column(reading, asked.cell[1])
        cells = [r.cells[at] for r in reading.rows]
    used = {*places, total}
    left = [n for n in range(min(used), max(used) + 1) if n not in used and not _no_term(cells[n])]
    if left or total not in (min(used), max(used)):
        raise ImageError("image_check_invalid", f"the sum {check.spec!r} leaves out a part of the table, or "
                         "its total is among its terms: it is one run, with the total at one end")


def check_blocks(readings: Sequence[Reading], asked: Asked) -> None:
    """Each sum is a whole block of the table (``_run``), in both readings: a cell that one of them reads as a
    dash and the other as a number is a term left out."""
    for reading in readings:
        for check in asked.checks:
            if check.kind != "ratio":
                _run(reading, asked, check)


def _title(reading: Reading) -> str:
    """The title without what says nothing of the table."""
    return ASIDE.sub(" ", fold(reading.title))


def check_year(readings: Sequence[Reading], asked: Asked, fiscal_year: int, close: date) -> None:
    """The figure is of the year that closes on ``close``, in both readings. Nothing used (title, unit,
    columns, rows and their headings) may be of another year or period. A column with no year takes it:
    down it, from the title, if no column of the table has a year and the title has this one alone; along a
    row, from the total of the sum, or else from the title, with the anchor in the sum. Of several columns,
    such a one holds only a term of a sum."""
    column = asked.cell[1]
    anchor = asked.anchor
    columns = [column, *_check_columns(asked), *(() if anchor is None else (anchor[1],))]
    rows = [asked.cell[0], *_check_rows(asked), *(() if anchor is None else (anchor[0],))]
    for reading in readings:
        _of_the_year(_title(reading), fiscal_year, close, "title", one_year=False)
        _of_the_year(reading.unit_text, fiscal_year, close, "unit")
        for name in columns:
            heading = reading.columns[_column(reading, name)]
            if PREVIOUS.search(heading) or CURRENT.search(heading):
                raise ImageError("image_year_mismatch", f"the column {heading!r} is not the year reported")
            if CHANGE.search(heading) and not years_in(heading, fiscal_year) - {fiscal_year}:
                raise ImageError("image_column_is_change", f"the column {heading!r} is a change")
            _of_the_year(heading, fiscal_year, close, "column")
        for name in rows:
            at = _row(reading, name)
            for n, label in enumerate([reading.rows[at].label, *_above(reading, at, fiscal_year)]):
                if PREVIOUS.search(label):
                    raise ImageError("image_year_mismatch", f"the row {label!r} is not the year reported")
                dated = bool(n or years_in(label, fiscal_year))
                _of_the_year(label, fiscal_year, close, "row", forecasts=dated)
        _column_year(reading, asked, fiscal_year)


def _column_year(reading: Reading, asked: Asked, fiscal_year: int) -> None:
    """Where the column of the figure takes its year from, if it names none."""
    heading = reading.columns[_column(reading, asked.cell[1])]
    if years_in(heading, fiscal_year):
        return
    # a check that does not use the figure is refused by ``judge``, which says that and not something else
    about = [check for check in asked.checks if _about(reading, asked, check)]
    if not about and asked.anchor is not None:
        return
    unnamed = ImageError("image_year_not_named", f"nothing that may says the column {heading!r} is of "
                         f"{fiscal_year}")
    down = bool(about) and all(check.kind != "row" for check in about)
    titled = years_in(_title(reading), fiscal_year) == {fiscal_year}
    if not (down and titled and not any(years_in(c, fiscal_year) for c in reading.columns)):
        if asked.anchor is None or not about or any(check.kind != "row" for check in about):
            raise unnamed
        _year_of_the_sum(reading, asked, about, fiscal_year)
    figures = sum(1 for n in range(len(reading.columns))
                  if any(not _no_term(row.cells[n]) and figure(row.cells[n]).run for row in reading.rows))
    if figures > 1 and not any(_is_term(reading, asked, check) for check in about):
        raise unnamed


def _is_term(reading: Reading, asked: Asked, check: Check) -> bool:
    """Whether the figure is a term of the sum, not its total."""
    if check.kind == "ratio":
        return False
    own = (_column(reading, asked.cell[1]) if check.kind == "row" else _row(reading, asked.cell[0]))
    return own in _places(reading, check)[0]


def _about(reading: Reading, asked: Asked, check: Check) -> bool:
    """Whether the check uses the cell of the figure."""
    if check.kind == "ratio":
        return True
    own = (_column(reading, asked.cell[1]) if check.kind == "row" else _row(reading, asked.cell[0]))
    places, total = _places(reading, check)
    return own in (*places, total)


def _year_of_the_sum(reading: Reading, asked: Asked, checks: Sequence[Check], fiscal_year: int) -> None:
    """The year a column with none takes from the sums along its row."""
    title = years_in(_title(reading), fiscal_year)
    for check in checks:
        total = reading.columns[_places(reading, check)[1]]
        if title - {fiscal_year} or not years_in(total, fiscal_year) and not title:
            raise ImageError("image_year_not_named", f"neither the total {total!r} nor the title says the "
                             f"year is {fiscal_year} and no other")


def _half(value: Decimal) -> Decimal:
    """Half a unit of the last printed digit: what rounding may have moved the number."""
    return Decimal(5).scaleb(value.as_tuple().exponent - 1)


def _number(reading: Reading, row: str, column: str, decimal: str) -> tuple[Decimal, Figure]:
    found = figure(cell_at(reading, row, column))
    if found.blank or found.run is None:
        raise ImageError("image_check_term_blank",
                         f"the cell {row!r} | {column!r} prints no number: it is no term of a check")
    value = found.under(decimal)
    if value is None:
        raise ImageError("image_figure_two_ways", f"{found.text!r} is no number with {decimal!r} as the "
                         "decimal mark")
    return value, found


def _round_in(low: Decimal, high: Decimal, unit: Decimal) -> tuple[Decimal, Decimal]:
    """The multiples of ``unit`` in the interval."""
    return ((low / unit).to_integral_value(ROUND_CEILING) * unit,
            (high / unit).to_integral_value(ROUND_FLOOR) * unit)


def spanish_printed(value: Decimal) -> str:
    """A cell as the note writes it: thousands with a point, decimals with a comma, the digits printed."""
    places = max(0, -value.as_tuple().exponent)
    return f"{abs(value):,.{places}f}".translate(str.maketrans(",.", ".,"))


def _sum(reading: Reading, asked: Asked, check: Check, decimal: str) -> tuple[Decimal, Decimal, str]:
    row, column = asked.cell
    terms, total = _terms(check.spec)
    named = [*terms, (-1, total)]
    places, last = _places(reading, check)
    own = _column(reading, column) if check.kind == "row" else _row(reading, row)
    mine = [n for n, at in enumerate([*places, last]) if at == own]
    if not mine:
        raise ImageError("image_check_not_about_figure",
                         f"the check {check.spec!r} does not use the cell of the figure")
    numbers = [_number(reading, *((row, name) if check.kind == "row" else (name, column)), decimal)
               for _, name in named]
    values = [value for value, _ in numbers]
    if len({printed.percent for _, printed in numbers}) > 1:
        raise ImageError("image_check_invalid", f"a sum of percentages and amounts is none: {check.spec!r}")
    if not all(values):
        raise ImageError("image_check_invalid", f"a sum with a term or a total of zero may be a copy of the "
                         f"figure, not a check: {check.spec!r}")
    k = mine[0]
    c, target = named[k][0], values[k]
    others = sum(s * v for n, ((s, _), v) in enumerate(zip(named, values, strict=True)) if n != k)
    slack = sum(_half(v) for v in values)
    text = _equation(named, values)
    if abs(others + c * target) > slack:
        raise ImageError("image_check_fails", f"the printed numbers do not add up: {text}")
    centre = -others * c  # c is 1 or -1
    sign = -1 if target < 0 else 1
    low, high = sorted((sign * (centre - slack), sign * (centre + slack)))
    low, high = _round_in(max(low, Decimal(0)), high, _unit(target))
    return low, high, text


def _equation(named: Sequence[tuple[int, str]], values: Sequence[Decimal]) -> str:
    out = ""
    for n, ((sign, _), value) in enumerate(zip(named[:-1], values[:-1], strict=True)):
        below = (sign < 0) != (value < 0)
        if n == 0:
            out = ("−" if below else "") + spanish_printed(value)
        else:
            out += (" − " if below else " + ") + spanish_printed(value)
    return f"{out} = {'−' if values[-1] < 0 else ''}{spanish_printed(values[-1])}"


def _unit(value: Decimal) -> Decimal:
    """One unit of the last printed digit."""
    return Decimal(1).scaleb(value.as_tuple().exponent)


def _divide(reading: Reading, asked: Asked, check: Check, decimal: str) -> tuple[Decimal, Decimal, str]:
    row, column = asked.cell
    names = _ratio(check.spec)
    result, printed = _number(reading, row, column, decimal)
    operands = [_number(reading, name, column, decimal) for name in names]
    if _row(reading, row) in [_row(reading, name) for name in names]:
        raise ImageError("image_check_not_about_figure",
                         f"the operands of {check.spec!r} are other rows than the figure's")
    if any(found.percent for _, found in operands):
        raise ImageError("image_check_invalid",
                         f"the operands of a ratio are not percentages: {check.spec!r}")
    if not printed.percent and "%" not in f"{row} {column} {reading.unit_text}":
        raise ImageError("image_check_not_about_figure",
                         "a ratio checks a percentage, the cell of the figure")
    above, below = (value for value, _ in operands)
    top, bottom = abs(above), abs(below)
    if bottom <= _half(below):
        raise ImageError("image_check_invalid", "a ratio over zero checks nothing")
    least = (top - _half(above)) / (bottom + _half(below)) * HUNDRED
    most = (top + _half(above)) / (bottom - _half(below)) * HUNDRED
    text = (f"{spanish_printed(above)} / {spanish_printed(below)} = "
            f"{spanish_printed((top / bottom * HUNDRED).quantize(_half(result) * 2))} %")
    half = _half(result)
    if least > abs(result) + half or most < abs(result) - half:
        raise ImageError("image_check_fails", f"the printed numbers do not divide to it: {text}")
    low, high = _round_in(least - half, most + half, _unit(result))
    return low, high, text


def _left_out(reading: Reading, asked: Asked) -> tuple[str, ...]:
    used = {(_row(reading, r), _column(reading, c)) for r, c in cells_of(asked)}
    r, c = place(reading, *asked.cell)
    out = []
    kinds = {check.kind for check in asked.checks}
    if "row" in kinds:
        out += [reading.columns[n] for n, text in enumerate(reading.rows[r].cells)
                if figure(text).run is not None and (r, n) not in used]
    if kinds - {"row"}:
        out += [x.label for n, x in enumerate(reading.rows)
                if figure(x.cells[c]).run is not None and (n, c) not in used]
    return tuple(out)


def _anchor(reading: Reading, asked: Asked, decimal: str, scale: int, fiscal_year: int,
            tagged: Callable[[str, int], Decimal | None]) -> Decimal:
    row, column, line = asked.anchor
    at = _row(reading, row), _column(reading, column)
    if at == (_row(reading, asked.cell[0]), _column(reading, asked.cell[1])):
        raise ImageError("image_anchor_is_figure", "the anchor is another cell than the figure's")
    if at[1] not in {_column(reading, name) for name in _check_columns(asked)}:
        raise ImageError("image_check_not_about_figure",
                         f"the anchor is in a column of the check, not in {column!r}")
    value, found = _number(reading, row, column, decimal)
    if found.percent:
        raise ImageError("image_anchor_differs", "the anchor is an amount, not a percentage")
    if len(value.as_tuple().digits) < ANCHOR_DIGITS:
        raise ImageError("image_anchor_too_short", f"the anchor has at least {ANCHOR_DIGITS} digits: a "
                         f"shorter number ({found.text}) equals too many things")
    fact = tagged(line, fiscal_year)
    if fact is None:
        raise ImageError("image_anchor_not_tagged", f"the accounts have no {line} for {fiscal_year}")
    slack = _half(value) * scale
    if abs(abs(value) * scale - abs(fact)) > slack:
        raise ImageError("image_anchor_differs", f"{found.text} at that scale is not the {line} of "
                         f"{fiscal_year} in the accounts ({fact})")
    before = tagged(line, fiscal_year - 1)
    if before is not None and abs(abs(value) * scale - abs(before)) <= slack:
        raise ImageError("image_anchor_ambiguous_year", f"{found.text} is also the {line} of "
                         f"{fiscal_year - 1}: it does not say which year the column is")
    return fact


def _holds(reading: Reading, asked: Asked, decimal: str, scale: int, fiscal_year: int,
           tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """What the checks and the accounts say under one decimal mark, without looking at what was typed."""
    value = abs(_number(reading, *asked.cell, decimal)[0])
    lows, highs, equations = [], [], []
    for check in asked.checks:
        low, high, text = (_divide if check.kind == "ratio" else _sum)(reading, asked, check, decimal)
        lows.append(low)
        highs.append(high)
        equations.append(text)
    low, high = max(lows), min(highs)  # each check that passed holds the value, so they overlap
    anchored = None if asked.anchor is None else _anchor(reading, asked, decimal, scale, fiscal_year, tagged)
    return Verdict(decimal, value, low, high, tuple(equations), _left_out(reading, asked), anchored)


def judge(reading: Reading, asked: Asked, *, marks: Sequence[str], typed: Decimal, scale: int,
          fiscal_year: int, tagged: Callable[[str, int], Decimal | None]) -> Verdict:
    """The verdict under the one decimal mark that holds, and why none does otherwise. What was typed never
    chooses between two meanings. ``typed`` is without sign; ``marks`` as ``imageread.table_marks`` of
    both readings."""
    if not asked.checks:
        raise ImageError("image_needs_check", "a figure of a picture needs a check of its table "
                         "(--sum-row, --sum-column or --ratio)")
    if not marks:
        raise ImageError("image_figure_two_ways", "the table prints both marks as the decimal one")
    found, failed = [], []
    for mark in marks:
        try:
            found.append(_holds(reading, asked, mark, scale, fiscal_year, tagged))
        except ImageError as exc:
            failed.append(exc)
    if not found:
        raise failed[0]
    if len({v.value for v in found}) > 1:
        raise ImageError("image_figure_two_ways", "the checks hold with the comma and with the point as the "
                         "decimal mark: tie the figure to the accounts (--anchor)")
    verdict = found[0]
    if typed != verdict.value:
        raise ImageError("image_value_not_cell", f"the cell {asked.cell[0]!r} | {asked.cell[1]!r} prints "
                         f"{cell_at(reading, *asked.cell)!r}, not {typed}")
    if max(typed - verdict.low, verdict.high - typed) > LIMIT * typed:
        raise ImageError("image_check_too_weak", f"the checks also pass with anything from {verdict.low} to "
                         f"{verdict.high}: they must hold the figure within 1 %")
    return verdict
