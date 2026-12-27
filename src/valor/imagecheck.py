"""The arithmetic that lets a figure read in a picture in (spec, printed images §4 and §5): the table's own
printed numbers must bound it within 1 %, an amount must also be tied to the accounts, and the column must be
of the year. The session chooses neither signs nor which rows of a sum to leave out, and whatever may be of
another year or of part of a year is refused. Pure: a reading, what the command names, and the tagged
accounts."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_CEILING, ROUND_FLOOR, Decimal

from valor.imageread import Figure, Reading, cell_at, figure, fold_name, place
from valor.imagetable import ImageError
from valor.pagequote import fold

LIMIT = Decimal("0.01")  # the farthest value the checks let through, over the figure
ANCHOR_DIGITS = 3
HUNDRED = Decimal(100)
YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
# a year of two digits: FY25, H1 25, 2S25, 9M25, '25, Dec-25, Dec'25, 31/12/25, 31.12.25
SHORT_YEAR = re.compile(
    r"(?i)(?:\bFY\s*'?|\b[HQ][1-4]\s*'?|\b[1-4][HQ]\s*'?|\b[12]S\s*'?|\b\d{1,2}M\s*'?|(?<!\w)'|\b\d{1,2}/\d{1,2}/|\b\d{1,2}\.\d{1,2}\."
    r"|\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec|ene|abr|ago|dic)[a-z]*\.?\s*[-'])(\d{2})(?!\d)")
# «Dec 24» is a day of December or December 2024: a heading with it and no year is not saved by the title
MONTH_NUMBER = re.compile(
    r"(?i)\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|sep(?:t(?:ember)?)?"
    r"|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?|enero|ene|febrero|marzo|abril|abr|mayo|junio|julio|agosto"
    r"|ago|septiembre|octubre|noviembre|diciembre|dic)\b\.?\s*\d{1,2}(?!\d)")
CHANGE = re.compile(r"(?i)[Δ∆]|\b(?:change|chg|var|variation|variance|vs|versus|variación|variacion|yoy|y/y"
                    r"|diff|difference|delta|evol|evolution|evolución|evolucion)\b")
# a column of another year that names none; «current» says no year either, but «Current assets» is a row
PREVIOUS = re.compile(r"(?i)\b(?:previous|prior|preceding|comparative|comparison|last year|py|anterior"
                      r"|precedente|comparativ[oa])\b|\b[ny]\s*-\s*1\b")
CURRENT = re.compile(r"(?i)(?<!non-)(?<!non )\b(?:current|corriente)\b")
# part of a year, or a year that has not happened
NOT_ANNUAL = re.compile(
    r"(?i)(?<![a-z0-9])(?:[hsq][1-4]|[1-4][hsqt]|t[1-4]|[1-9]m|1[01]m)(?![a-z])"
    r"|(?:(?<!\d)(?:19|20)\d\d|\bfy\s*'?\d\d)\s*\(?[efb]\)?(?![a-z0-9])"
    r"|\b(?:interim|intermedi[oa]|half|half-year|semi-?annual|semester|semestre|quarter|quarterly|trimestre"
    r"|trimestral|ltm|ttm|ntm|ytd|last (?:twelve|12) months|(?:three|six|nine|[369]) months|forecast|budget"
    r"|guidance|outlook|projected|projection|expected|provisional|previsión|prevision|presupuesto)\b"
    r"|\bestimate[ds]?\b(?!\s+(?:rental|erv))|\bestimad[oa]s?\b")
_MONTHS = (("jan(?:uary)?", "enero", "ene"), ("feb(?:ruary)?", "febrero"), ("mar(?:ch)?", "marzo"),
           ("apr(?:il)?", "abril", "abr"), ("may", "mayo"), ("june?", "junio"), ("july?", "julio"),
           ("aug(?:ust)?", "agosto", "ago"), ("sep(?:t(?:ember)?)?", "septiembre"),
           ("oct(?:ober)?", "octubre"),
           ("nov(?:ember)?", "noviembre"), ("dec(?:ember)?", "diciembre", "dic"))
MONTH = re.compile(r"(?i)\b(?:" + "|".join(f"({'|'.join(names)})" for names in _MONTHS) + r")\b\.?")
# these are words too: a month only beside a number
AMBIGUOUS_MONTHS = {"may", "mar", "march", "ago"}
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


def years_in(text: str) -> set[int]:
    said = fold(text)
    return ({int(y) for y in YEAR.findall(said)}
            | {2000 + int(y) for y in SHORT_YEAR.findall(said)})


def _heading(reading: Reading, name: str) -> str:
    """The column as the reading writes it, or the command's own name if the reading has none."""
    return next((c for c in reading.columns if fold_name(c)[0] == fold_name(name)[0]), name)


def _label(reading: Reading, name: str) -> str:
    """The row as the reading writes it, or the command's own name if the reading has none."""
    return next((r.label for r in reading.rows if fold_name(r.label)[0] == fold_name(name)[0]), name)


def _above(reading: Reading, name: str) -> list[str]:
    """The nearest row of no cells over a row: the heading of its block, which may name the year."""
    heading: list[str] = []
    for row in reading.rows:
        if fold_name(row.label)[0] == fold_name(name)[0]:
            return heading
        if all(figure(c).blank for c in row.cells):
            heading = [row.label]
    return []


def names_of_figure(reading: Reading, asked: Asked) -> list[str]:
    """What the table says the figure is: its row, the heading of its block and its column."""
    row, column = asked.cell
    return [_label(reading, row), *_above(reading, row), _heading(reading, column)]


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
    return found


def _of_the_year(text: str, fiscal_year: int, close: date, what: str, *, one_year: bool = True) -> None:
    """Nothing in ``text`` names another year (unless ``one_year`` is off: a title may name the year it
    compares with), part of a year, or a date that is not the close."""
    said = fold(text)
    if "?" in said:
        raise ImageError("image_year_not_named", f"the {what} {text!r} has a part no reader could read")
    if one_year and years_in(said) - {fiscal_year}:
        raise ImageError("image_year_mismatch", f"the {what} {text!r} is not of fiscal {fiscal_year}")
    if NOT_ANNUAL.search(said) or any(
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
    terms, total = _terms(check.spec)
    names = [fold_name(n)[0] for n in (reading.columns if check.kind == "row"
                                       else [r.label for r in reading.rows])]
    wanted = [fold_name(n)[0] for n in [*(n for _, n in terms), total]]
    own = asked.cell[0] if check.kind == "row" else asked.cell[1]
    across = [fold_name(n)[0] for n in ([r.label for r in reading.rows] if check.kind == "row"
                                        else reading.columns)]
    if any(names.count(name) != 1 for name in wanted) or across.count(fold_name(own)[0]) != 1:
        return  # a cell that is not there, or two of one name: said where the cell is looked up
    at = across.index(fold_name(own)[0])
    cells = reading.rows[at].cells if check.kind == "row" else [r.cells[at] for r in reading.rows]
    places = [names.index(name) for name in wanted]
    left = [n for n in range(min(places), max(places) + 1) if n not in places and not _no_term(cells[n])]
    if left or places[-1] not in (min(places), max(places)):
        raise ImageError("image_check_invalid", f"the sum {check.spec!r} leaves out a part of the table, or "
                         "its total is among its terms: it is one run, with the total at one end")


def check_blocks(readings: Sequence[Reading], asked: Asked) -> None:
    """Each sum of the figure is a whole block of the table (``_run``), in both readings: a cell that one of
    them reads as a dash and the other as a number is a term left out."""
    for reading in readings:
        for check in asked.checks:
            if check.kind != "ratio" and _about(asked, check):
                _run(reading, asked, check)


def check_year(readings: Sequence[Reading], asked: Asked, fiscal_year: int, close: date) -> None:
    """The figure is of the year that closes on ``close``, in both readings. Nothing used (title, columns,
    rows) may be of another year or period. Down a column, the column says the year itself; along a row, a
    column with none takes it from the total of the sum, or else from the title, with the anchor in the
    sum."""
    column = asked.cell[1]
    anchor = asked.anchor
    columns = [column, *_check_columns(asked), *(() if anchor is None else (anchor[1],))]
    rows = [asked.cell[0], *_check_rows(asked), *(() if anchor is None else (anchor[0],))]
    # a check that does not use the figure is refused by ``judge``, which says that and not something else
    about = [check for check in asked.checks if _about(asked, check)]
    for reading in readings:
        _of_the_year(reading.title, fiscal_year, close, "title", one_year=False)
        for name in columns:
            heading = _heading(reading, name)
            if PREVIOUS.search(heading) or CURRENT.search(heading):
                raise ImageError("image_year_not_named", f"the column {heading!r} says no year")
            if CHANGE.search(heading) and not years_in(heading) - {fiscal_year}:
                raise ImageError("image_column_is_change", f"the column {heading!r} is a change")
            _of_the_year(heading, fiscal_year, close, "column")
        for name in rows:
            for label in [_label(reading, name), *_above(reading, name)]:
                if PREVIOUS.search(label):
                    raise ImageError("image_year_not_named", f"the row {label!r} says no year")
                _of_the_year(label, fiscal_year, close, "row")
        heading = _heading(reading, column)
        if years_in(heading):
            continue
        if MONTH_NUMBER.search(heading):
            raise ImageError("image_year_not_named", f"the column {heading!r} may be a day or another year")
        if anchor is None or any(check.kind != "row" for check in about):
            raise ImageError("image_year_not_named", f"the column {heading!r} does not say the figure is of "
                             f"{fiscal_year}: only a sum along the row, with its anchor, can say it for it")
        if about:  # with no check of the figure ``judge`` refuses
            _year_of_the_sum(reading, asked, about, fiscal_year)


def _about(asked: Asked, check: Check) -> bool:
    """Whether the check uses the cell of the figure."""
    if check.kind == "ratio":
        return True
    terms, total = _terms(check.spec)
    own = fold_name(asked.cell[1] if check.kind == "row" else asked.cell[0])[0]
    return own in {fold_name(n)[0] for n in [*(n for _, n in terms), total]}


def _year_of_the_sum(reading: Reading, asked: Asked, checks: Sequence[Check], fiscal_year: int) -> None:
    """The year a column with none takes from the sums along its row."""
    if years_in(reading.title) - {fiscal_year}:
        raise ImageError("image_year_mismatch", f"the title {reading.title!r} names another year")
    for check in checks:
        total = _heading(reading, _terms(check.spec)[1])
        if not years_in(total) and not years_in(reading.title):
            raise ImageError("image_year_not_named", f"neither the total {total!r} nor the title says the "
                             f"year {fiscal_year}")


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
    own = fold_name(column if check.kind == "row" else row)[0]
    mine = [n for n, (_, name) in enumerate(named) if fold_name(name)[0] == own]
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
    percentages = any("%" in _label(reading, name) or any(
        figure(c).percent for r in reading.rows if fold_name(r.label)[0] == fold_name(name)[0]
        for c in r.cells) for name in names)
    if percentages or fold_name(row)[0] in {fold_name(name)[0] for name in names}:
        raise ImageError("image_check_invalid",
                         f"the operands of a ratio are two amounts, neither the figure's row: {check.spec!r}")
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
    used = {(fold_name(r)[0], fold_name(c)[0]) for r, c in cells_of(asked)}
    r, c = place(reading, *asked.cell)
    out = []
    kinds = {check.kind for check in asked.checks}
    if "row" in kinds:
        out += [reading.columns[n] for n, text in enumerate(reading.rows[r].cells)
                if figure(text).run is not None
                and (fold_name(asked.cell[0])[0], fold_name(reading.columns[n])[0]) not in used]
    if kinds - {"row"}:
        out += [x.label for x in reading.rows if figure(x.cells[c]).run is not None
                and (fold_name(x.label)[0], fold_name(asked.cell[1])[0]) not in used]
    return tuple(out)


def _anchor(reading: Reading, asked: Asked, decimal: str, scale: int, fiscal_year: int,
            tagged: Callable[[str, int], Decimal | None]) -> Decimal:
    row, column, line = asked.anchor
    if (fold_name(row)[0], fold_name(column)[0]) == tuple(fold_name(n)[0] for n in asked.cell):
        raise ImageError("image_anchor_is_figure", "the anchor is another cell than the figure's")
    if fold_name(column)[0] not in {fold_name(n)[0] for n in _check_columns(asked)}:
        raise ImageError("image_check_invalid",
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
