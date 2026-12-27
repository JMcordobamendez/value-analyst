"""The sum of the parts of a general company (spec, C): the equity of the owners plus, for each part with a
value from outside, that value less what the books have for it. Pure arithmetic over the grids and the records
of ``valor.parts``.

A debt or a lease that nobody tagged, and an equity or a goodwill that nobody gave, are gaps and never a zero:
each leaves as a gap the figures that are computed from it, with its own reason, and no other."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from decimal import Decimal
from typing import Any

from valor.calc import Grid, NotMeaningful, Val, calc, missing
from valor.fx import FxBook, convert
from valor.metrics.blocks import (
    TOTAL_DEBT,
    TOTAL_LEASES,
    _leases_untagged,
    financial_debt,
    leases,
    liquid,
    recorded,
)
from valor.metrics.real_estate import MINORITY_LIMIT, _minorities
from valor.model import NOT_TAGGED, Flag, Status

VALUED = ("market", "appraised", "stated")
PART_NOTE = "group_part"
REST_LIMIT = Decimal("0.05")  # of the sum: above it no discount
ZERO = Decimal(0)


def _read(name: str, value: Decimal) -> Val:
    """A figure of a record: read on a page and quoted by hand."""
    return Val(name, value, Status.PDF_CHECKED_PARTIAL, flags=frozenset({Flag.JUDGEMENT}), notes=(PART_NOTE,))


def _sum(name: str, values: Sequence[Val]) -> Val:
    return calc(name, lambda *found: sum(found, ZERO), *values)


# ---- the balance sheet of the owner or of a subsidiary ----------------------------------------


def _debt(g: Grid, y: int) -> Val:
    """The financial debt; unlike the other figures of the engine, half of it untagged is a gap."""
    found = financial_debt(g, y)
    if found.value is None or g.recorded(TOTAL_DEBT, y) is not None or g.real_estate:
        return found
    for line in ("st_debt", "lt_debt"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_debt@{y}", f"part_debt_not_tagged:{line}@{y}")
    return found


def _bound(g: Grid, y: int) -> Decimal:
    """The line of an ``--at-most`` record that counts as zero in this year; 0 without one. Such a record says
    that the report prints no amount of its own: with a lease line tagged it does, and the record says
    nothing."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is None or "at_most" not in entry or not _leases_untagged(g, y):
        return ZERO
    return Decimal(entry["at_most"])


def _leases(g: Grid, y: int) -> Val:
    """The lease liabilities: the recorded total; else both tagged lines. A line nobody tagged and nobody
    recorded is a gap. An ``--at-most`` record gives its zero only with neither line tagged (``_bound``), and
    ``compute`` takes it back where the line it names would decide."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is not None and ("at_most" not in entry or _leases_untagged(g, y)):
        return replace(recorded(g, TOTAL_LEASES, y, ""), name=f"part_leases@{y}")
    for line in ("lease_current", "lease_noncurrent"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_leases@{y}", f"part_leases_not_tagged:{line}@{y}")
    return leases(g, y)


def _net_debt(g: Grid, y: int) -> Val:
    return calc(f"part_net_debt@{y}", lambda debt, lease, cash: debt + lease - cash,
                _debt(g, y), _leases(g, y), liquid(g, y))


def _equity(g: Grid, y: int) -> tuple[Val, bool]:
    """The equity of the owners, and whether it is the total equity: only when the filer tags no minority
    in any year."""
    own = g.v("equity_attrib", y)
    if own.value is not None or own.reason != NOT_TAGGED:
        return own, False
    if all(g.v(line, year).reason == NOT_TAGGED
           for line in ("minorities_bs", "minorities_pl") for year in g.years):
        return calc(f"part_equity@{y}", lambda total: total, g.v("total_equity", y),
                    flags=[Flag.JUDGEMENT]), True
    return missing(f"part_equity@{y}", f"part_equity_not_tagged@{y}"), False


def _minority(g: Grid, y: int, from_total: bool) -> Val:
    """The minorities of the balance sheet (``real_estate._minorities``), with the state and the flags of the
    lines they are read from."""
    name = f"part_minorities@{y}"
    if from_total:  # none in any year: a zero of the same judgement as the equity
        return calc(name, lambda total: ZERO, g.v("total_equity", y), flags=[Flag.JUDGEMENT])
    if _minorities(g, y) is None:
        return missing(name, f"part_minorities_unknown@{y}")
    others = g.v("minorities_bs", y)
    if others.value is not None:
        return calc(name, lambda found: found, others)
    return calc(name, lambda total, own: total - own, g.v("total_equity", y), g.v("equity_attrib", y))


# ---- the records -----------------------------------------------------------------------------


def _converted(name: str, entry: Mapping[str, Any], currency: str, end: date, fx: FxBook) -> Val:
    """The value of a record in the currency of the accounts, at the rate of the close."""
    value = Decimal(entry["value"])
    if entry["currency"] == currency:
        return _read(name, value)
    source, target = fx.closing(entry["currency"], end), fx.closing(currency, end)
    found = convert(value, source, target)
    if found is None:
        return missing(name, source.reason or target.reason)
    return _read(name, found)


def _consolidated_book(entry: Mapping[str, Any], share: Val, sub: Grid, sub_equity: Val, y: int) -> Val:
    """The share of the subsidiary's equity, plus the goodwill the group carries above the subsidiary's
    own books."""
    name = "part_book"
    if entry.get("created_by_group"):
        return calc(name, lambda eq, owned: owned * eq, sub_equity, share, flags=[Flag.JUDGEMENT])
    goodwill = entry["amounts"].get("group_goodwill")
    own = sub.v("goodwill", y)  # untagged is not zero: added on top it would be counted twice
    if goodwill is None or own.value is None:
        return missing(name, f"part_goodwill_not_known@{y}")
    return calc(name, lambda eq, owned, carried, inside: owned * eq + carried - inside, sub_equity, share,
                _read("part_goodwill", Decimal(goodwill)), own, flags=[Flag.JUDGEMENT])


# ---- the figures of the block ----------------------------------------------------------------


def _times(paid: Decimal, profit: Decimal) -> Decimal:
    if profit <= 0:
        raise NotMeaningful("part_rest_profit_not_positive")
    if paid < 0:
        raise NotMeaningful("part_rest_price_negative")
    return paid / profit


def _over(total: Decimal, cap: Decimal) -> Decimal:
    """Below 0 a discount, above it a premium."""
    if total <= 0:
        raise NotMeaningful("part_sum_not_positive")
    return cap / total - 1


def _discount(cap: Val, total: Val, book_rest: Val) -> Val:
    """Only over a sum above 0 and a small rest; otherwise the gap says which of the two it is, or what is
    missing to tell."""
    name = "parts_discount"
    if total.value is not None and total.value > 0:
        if book_rest.value is None:
            return missing(name, book_rest.reason)
        if abs(book_rest.value) > REST_LIMIT * total.value:
            return missing(name, "part_rest_not_small")
    return calc(name, _over, total, cap)


def _adjusted(own: Mapping[str, Any] | None, consolidated: Sequence[Mapping[str, Any]]) -> dict | None:
    """The adjusted profit of the rest, when the group and every subsidiary taken out print the same one."""
    if own is None or "adjusted" not in own["amounts"]:
        return None
    name = own["adjusted_name"]
    if any("adjusted" not in e["amounts"] or e["adjusted_name"] != name for e in consolidated):
        return None
    value = Decimal(own["amounts"]["adjusted"]) - sum((Decimal(e["amounts"]["adjusted"])
                                                      for e in consolidated), ZERO)
    return {"name": name, "value": format(value, "f")}


def compute(g: Grid, y: int, entries: Sequence[Mapping[str, Any]], subs: Mapping[str, Grid], fx: FxBook,
            currency: str) -> dict[str, Any] | None:
    """The block of year ``y``, or ``None`` when no part has a value from outside. A part recorded at book
    enters nothing: it stays in the rest, with its debt and its profit if it is a subsidiary."""
    year = [e for e in entries if e["fiscal_year"] == y]
    valued = [e for e in year if not e["own"] and e["method"] in VALUED]
    if not valued:
        return None
    end = date.fromisoformat(g.period_end(y))
    own = next((e for e in year if e["own"]), None)
    equity, from_total = _equity(g, y)
    debt, minority, profit = _net_debt(g, y), _minority(g, y, from_total), g.v("ebit", y)
    low, high = ZERO, _bound(g, y)  # how far the rest may be below or above, by the leases nobody printed
    values, books, rows = [], [], []
    for entry in valued:
        amounts = entry["amounts"]
        value = _converted("part_value", entry, currency, end, fx)
        if entry["held"] == "consolidated":
            sub = subs[entry["from_company"]]
            share = _read("part_share", Decimal(amounts["share"]))
            sub_equity, sub_total = _equity(sub, y)
            book = _consolidated_book(entry, share, sub, sub_equity, y)
            debt = calc("part_debt_outside", lambda group, inside: group - inside, debt, _net_debt(sub, y))
            minority = calc("part_minorities_outside",
                            lambda group, inside, eq, owned: group - inside - (1 - owned) * eq,
                            minority, _minority(sub, y, sub_total), sub_equity, share)
            profit = calc("part_rest_profit", lambda group, inside: group - inside, profit, sub.v("ebit", y))
            low += _bound(sub, y)
        else:
            less = Decimal(amounts.get("less", "0"))
            book = _read("part_book", Decimal(amounts["carrying"]) - less)
        values.append(value)
        books.append(book)
        rows.append({"id": entry["id"], "name": entry["name"], "method": entry["method"],
                     "held": entry["held"], "share": amounts.get("share"), "price": amounts.get("price"),
                     "price_currency": entry["currency"], "value": value.as_dict(), "book": book.as_dict(),
                     "other_class": bool(entry.get("other_class"))})

    parts_value, parts_book = _sum("parts_value", values), _sum("parts_book", books)
    cap = (missing("parts_cap", "part_own_value_missing") if own is None
           else _converted("parts_cap", own, currency, end, fx))
    total = calc("parts_sum", lambda e, v, b: e + v - b, equity, parts_value, parts_book)
    outside = calc("parts_debt_minorities", lambda d, m: d + m, debt, minority)
    paid = calc("parts_paid", lambda c, o, v: c + o - v, cap, outside, parts_value)
    book_rest = calc("parts_book_rest", lambda e, o, b: e + o - b, equity, outside, parts_book)

    found = _minorities(g, y)
    # with no minority line in any year (``from_total``) the total equity is still what M is set against
    whole = g.v("total_equity", y).value if found is None else found[1]
    if minority.value and (whole is None or whole <= 0 or abs(minority.value) > MINORITY_LIMIT * whole):
        why = equity.reason if whole is None else "rest_minorities_too_large"
        paid, book_rest = missing("parts_paid", why), missing("parts_book_rest", why)
    if (low or high) and book_rest.value is not None and total.value is not None:
        # the leases nobody printed lie between 0 and their line: both ends must decide the same
        limit = REST_LIMIT * total.value
        least, most = book_rest.value - low, book_rest.value + high
        inside = total.value > 0 and max(abs(least), abs(most)) <= limit
        beyond = total.value <= 0 or least > limit or most < -limit
        if not inside and not beyond:  # they do not count as zero: the net debt is not known
            outside, paid, book_rest = (missing(name, "total_leases_at_most_decides")
                                        for name in ("parts_debt_minorities", "parts_paid",
                                                     "parts_book_rest"))

    small = (total.value is not None and book_rest.value is not None and total.value > 0
             and abs(book_rest.value) <= REST_LIMIT * total.value)
    consolidated = [e for e in valued if e["held"] == "consolidated"]
    figures = {"parts_value": parts_value, "parts_book": parts_book, "cap": cap, "debt_minorities": outside,
               "paid": paid, "book_rest": book_rest, "profit": profit,
               "times": calc("parts_times", _times, paid, profit), "sum": total,
               "discount": _discount(cap, total, book_rest)}
    return {"fiscal_year": y, "date": end.isoformat(), "currency": currency, "parts": rows,
            "rows": {name: value.as_dict() for name, value in figures.items()},
            "shows_discount": small, "equity_from_total": from_total,
            "adjusted": _adjusted(own, consolidated)}
