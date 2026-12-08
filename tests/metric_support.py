"""Hand-built annual figures for the metric tests: chart lines by fiscal year, in plain units."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import Any

from valor.calc import Grid
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Flag, Source, Status


@dataclass(frozen=True)
class C:
    """A figure that is not a plain official one: another status, flags, or a reason for a null."""

    value: Any
    status: Status = Status.OFFICIAL
    flags: tuple[Flag, ...] = ()
    reason: str | None = None
    concept: str | None = None  # the concept it was read from; by default ``us-gaap:<line>``
    detail: Any = None  # the fact's detail (a conflict keeps its ``alternatives`` here)


def one_fact(line: str, year: int, cell: Any, first: int) -> Fact:
    end = f"{year}-12-31"
    if year < first:
        return Fact("t", line, year, end, Source.SEC_XBRL, Status.MISSING, reason=NO_FILING_FOR_YEAR)
    c = cell if isinstance(cell, C) else C(cell)
    if c.value is None:
        status = Status.MISSING if c.status == Status.OFFICIAL else c.status
        return Fact("t", line, year, end, Source.SEC_XBRL, status, reason=c.reason or NOT_TAGGED,
                    flags=c.flags, detail=c.detail)
    return Fact("t", line, year, end, Source.SEC_XBRL, c.status, value=Decimal(str(c.value)),
                unit="USD", currency="USD", document="DOC", concept=c.concept or f"us-gaap:{line}",
                flags=c.flags, detail=c.detail)


def facts_of(lines: Mapping[str, Mapping[int, Any] | Sequence[Any]], *,
             years: Sequence[int] | None = None, first: int | None = None) -> list[Fact]:
    """``lines``: line -> {year: figure} or a list aligned with ``years``. A year of ``years``
    that a line does not give is a line the filer does not tag; a year before ``first`` is a year
    with no filing (a short history)."""
    if years is None:
        keys = sorted({y for v in lines.values() if isinstance(v, Mapping) for y in v})
        years = range(keys[0], keys[-1] + 1)
    first = years[0] if first is None else first
    out = []
    for line, series in lines.items():
        by_year = series if isinstance(series, Mapping) else dict(zip(years, series, strict=True))
        out.extend(one_fact(line, y, by_year.get(y), first) for y in years)
    return out


def grid(lines: Mapping[str, Mapping[int, Any] | Sequence[Any]], *, years: Sequence[int] | None = None,
         first: int | None = None, events: Sequence[Mapping[str, Any]] = (),
         standard: str | None = None,
         possible: Mapping[str, Sequence[Mapping[str, str]]] | None = None) -> Grid:
    return Grid(facts_of(lines, years=years, first=first), events, standard=standard,
                possible_adjustments=possible)


def q(val, places: int = 6) -> Decimal:
    """A metric's value rounded for a hand-computed comparison (divisions that do not end)."""
    assert val.value is not None, val
    return val.value.quantize(Decimal(1).scaleb(-places))
