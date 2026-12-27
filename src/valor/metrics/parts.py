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
from types import MappingProxyType
from typing import Any

from valor.calc import ASSUMED_ZERO, Grid, NotMeaningful, Val, calc, missing
from valor.fx import FxBook, convert
from valor.metrics.blocks import (
    CASH,
    TOTAL_DEBT,
    TOTAL_LEASES,
    at_most_line,
    ev_cash_lines,
    ev_cash_val,
    financial_debt,
    leases,
    liquid,
    recorded,
)
from valor.metrics.real_estate import MINORITY_LIMIT, _minorities
from valor.model import NOT_READ_IN_PDF, NOT_TAGGED, Flag, Status
from valor.parts import FIT, crowded, line_figure
from valor.stakes import INVESTMENT_PROPERTY, TOTAL_FINANCIAL, financial_line

VALUED = ("market", "appraised", "stated")
PART_NOTE = "group_part"
REST_LIMIT = Decimal("0.05")  # of the sum: above it no discount
ZERO = Decimal(0)
ZERO_OF_SUBSIDIARY = "part_zero_of_subsidiary:"
GOODWILL_LIMIT = Decimal("0.01")  # of the sum: from here the goodwill of a subsidiary of its own is said
MAX_ROWS = 12  # of the table: the smallest parts beyond it are added up in one row


def _read(name: str, value: Decimal) -> Val:
    """A figure of a record: read on a page and quoted by hand."""
    return Val(name, value, Status.PDF_CHECKED_PARTIAL, flags=frozenset({Flag.JUDGEMENT}), notes=(PART_NOTE,))


def _sum(name: str, values: Sequence[Val]) -> Val:
    return calc(name, lambda *found: sum(found, ZERO), *values)


# ---- the balance sheet of the owner or of a subsidiary ----------------------------------------


def _debt(g: Grid, y: int) -> Val:
    """The financial debt; unlike the other figures of the engine, half of it untagged is a gap."""
    found = financial_debt(g, y)
    if found.value is None or g.recorded(TOTAL_DEBT, y) is not None:
        return found
    for line in ("st_debt", "lt_debt"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_debt@{y}", f"part_debt_not_tagged:{line}@{y}")
    return found


def _leases(g: Grid, y: int) -> Val:
    """The lease liabilities: the recorded total; else both tagged lines. A line nobody tagged and nobody
    recorded is a gap. An ``--at-most`` record gives its zero only where it stands (``at_most_line``), and
    ``compute`` takes it back where the line it names would decide."""
    entry = g.recorded(TOTAL_LEASES, y)
    if entry is not None and ("at_most" not in entry or at_most_line(g, y) is not None):
        return replace(recorded(g, TOTAL_LEASES, y, ""), name=f"part_leases@{y}")
    for line in ("lease_current", "lease_noncurrent"):
        if g.v(line, y).reason == NOT_TAGGED:
            return missing(f"part_leases@{y}", f"part_leases_not_tagged:{line}@{y}")
    return leases(g, y)


def _net_debt(g: Grid, y: int) -> Val:
    return calc(f"part_net_debt@{y}", lambda debt, lease, cash: debt + lease - cash,
                _debt(g, y), _leases(g, y), liquid(g, y))


def _liquid_beside_cash(g: Grid, y: int) -> Val:
    """The lines ``liquid`` reads besides the cash, deposits and securities: a listed stake may sit there."""
    return _sum(f"part_liquid@{y}", [ev_cash_val(g, line, y) for line in ev_cash_lines() if line != CASH])


def _without_the_stakes(debt: Val, g: Grid, y: int, valued: Sequence[Mapping[str, Any]],
                        books: Sequence[Val], theirs: Sequence[Grid]) -> Val:
    """The net debt of the rest when a stake with a value of its own is among the liquid assets it
    subtracts: there and as a part, it would be taken from the price twice. A stake said to be there comes out
    of them, up to what their lines hold; one of no known line leaves the figure unknown if those lines could
    hold it whole. ``theirs``: the consolidated subsidiaries, whose liquid assets are in no figure of the
    rest."""
    def of(line: str) -> list[Val]:
        return [book for e, book in zip(valued, books, strict=True)
                if e["held"] == "financial" and e["line"] == line]

    said, unsaid = of("liquid"), of("unknown")
    if not (said or unsaid) or debt.value is None:
        return debt
    liquid_outside = calc("part_liquid_outside",
                          lambda own, *inside: max(own - sum(inside, ZERO), ZERO),
                          _liquid_beside_cash(g, y), *(_liquid_beside_cash(sub, y) for sub in theirs))
    if liquid_outside.value > 0 and any(book.value <= liquid_outside.value * FIT for book in unsaid):
        return missing("part_debt_outside", "part_liquid_may_hold")
    if not said or liquid_outside.value == 0:
        return debt
    return calc("part_debt_outside", lambda net, held, *booked: net + min(held, sum(booked, ZERO)),
                debt, liquid_outside, *said)


def _where_it_says(entry: Mapping[str, Any], g: Grid, y: int, signs: Mapping[str, str]) -> Mapping[str, Any]:
    """The record, with its line as ``unknown`` when the accounts give no figure for the one it declares:
    nothing can be taken off a line that is not there, and the stake may be among the liquid assets."""
    if (entry["held"] != "financial" or entry["line"] not in ("current", "noncurrent")
            or line_figure(g, signs, y, entry["line"]) is not None):
        return entry
    return {**entry, "line": "unknown"}


def _of_subsidiary(found: Val, name: str) -> Val:
    """The same figure, whose gap says which subsidiary it is of."""
    if found.value is not None:
        return found
    return replace(found, reason=f"part_of_subsidiary:{found.reason}||{name}")


def _marked_theirs(found: Val) -> Val:
    """The same figure, saying which of its zeros are of a subsidiary: what such a line held would move the
    net debt outside them the other way."""
    zeros = [note.removeprefix(ASSUMED_ZERO).partition("@")[0] for note in found.notes
             if note.startswith(ASSUMED_ZERO)]
    return replace(found, notes=(*found.notes, *(f"{ZERO_OF_SUBSIDIARY}{line}" for line in zeros)))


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


def _others_in_subsidiaries(year: Sequence[Mapping[str, Any]], subs: Mapping[str, Grid], y: int) -> bool:
    """Whether a consolidated subsidiary of the year, kept at book or not, has owners other than the group:
    it is not owned whole, or it has minorities of its own, or none of this can be told."""
    for entry in year:
        if entry["own"] or entry["held"] != "consolidated":
            continue
        sub = subs.get(entry["from_company"])
        if (sub is None or Decimal(entry["amounts"]["share"]) < 1
                or _minority(sub, y, _equity(sub, y)[1]).value != 0):
            return True
    return False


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
    """The adjusted profit of the rest, when the group and every subsidiary taken out print the same one:
    its name and its figure, marked as copied."""
    if own is None or "adjusted" not in own["amounts"]:
        return None
    name = own["adjusted_name"]
    if any("adjusted" not in e["amounts"] or e["adjusted_name"] != name for e in consolidated):
        return None
    printed = [_read("part_adjusted", Decimal(e["amounts"]["adjusted"])) for e in (own, *consolidated)]
    value = calc("parts_adjusted", lambda of_all, *inside: of_all - sum(inside, ZERO), *printed)
    return {"name": name, "value": value.as_dict()}


# ---- what the closing lines say --------------------------------------------------------------


def _by_method(valued: Sequence[Mapping[str, Any]], values: Sequence[Val], total: Val) -> dict | None:
    """The fraction of the value of the parts that rests on each method."""
    if not total.value:
        return None
    return {method: format(sum((v.value for e, v in zip(valued, values, strict=True)
                                if e["method"] == method), ZERO) / total.value, "f") for method in VALUED}


def _left(g: Grid, y: int, valued: Sequence[Mapping[str, Any]], signs: Mapping[str, str],
          theirs: Sequence[tuple[str, Grid, Mapping[str, str]]] = ()) -> list[dict]:
    """What the balance sheet holds in lines a part may come from, beyond what the parts said to be in each
    one cover: it stays in the rest, at its book value. A part of no known line is taken off none, and the
    line says it may be inside (``maybe``). What a consolidated subsidiary holds in the line is inside its own
    value: by the equity method it is taken off too; in the other lines, where it may be with another company
    of the group, and where its accounts give no figure, the line says whose may be inside (``of_subs``). A
    remainder within the rounding of what is taken off is no remainder."""
    associates = g.v("associates_investments", y)
    held = Decimal(signs[INVESTMENT_PROPERTY]) if INVESTMENT_PROPERTY in signs else None
    left = []
    if associates.value is None and (associates.reason == NOT_READ_IN_PDF
                                     or associates.reason.startswith("conflict:")):
        left.append({"line": "associates", "amount": None})
    for line, kind, where, total in (("associates", "associate", None, associates.value),
                                     ("financial", "financial", "noncurrent", financial_line(signs)),
                                     ("property", "property", "investment_property", held)):
        of_kind = [e for e in valued if e["held"] == kind]
        covered = sum((Decimal(e["amounts"]["carrying"]) - Decimal(e["amounts"].get("less", "0"))
                       for e in of_kind if e["line"] == where), ZERO)
        held_by = [(name, financial_line(sub_signs) if where == "noncurrent"
                    else line_figure(sub, sub_signs, y, where or "associates"))
                   for name, sub, sub_signs in theirs]
        # by the equity method what a subsidiary holds comes off the line; in the financial assets and the
        # property it may be with another company of the group (a loan), gone consolidating: named, with whose
        # it may be
        apart = line == "associates"
        covered_by = covered + (sum((found or ZERO for _, found in held_by), ZERO) if apart else ZERO)
        if total is None or total - covered_by <= covered_by * (FIT - 1):
            continue
        entry = {"line": line, "amount": format(total - covered_by, "f")}
        if unsaid := [name for name, found in held_by if found is None or (found and not apart)]:
            entry["of_subs"] = unsaid
        if any(e["line"] == "unknown" for e in of_kind):
            entry["maybe"] = True
            if covered:
                entry["taken"] = True
        if (line == "financial" and associates.value and total >= associates.value
                and TOTAL_FINANCIAL in signs and total == Decimal(signs[TOTAL_FINANCIAL])):
            entry["with_associates"] = True
        left.append(entry)
    return left


def _maybe_theirs(valued: Sequence[Mapping[str, Any]], theirs: Sequence[tuple[str, Grid, Mapping]],
                  y: int) -> list[dict]:
    """The parts in a line a consolidated subsidiary gives no figure for: they may be its own, and so inside
    its value already."""
    found = []
    for entry in valued:
        if entry["held"] == "consolidated":
            continue
        unsaid = {"financial": "noncurrent", "property": "investment_property"}.get(entry["held"])
        line = ("associates" if entry["held"] == "associate"
                else unsaid if entry["line"] in (None, "unknown") else entry["line"])
        if of := [name for name, sub, signs in theirs if line_figure(sub, signs, y, line) is None]:
            found.append({"part": entry["name"], "of": of})
    return found


def _crowded(g: Grid, y: int, year: Sequence[Mapping[str, Any]], valued: Sequence[Mapping[str, Any]],
             signs: Mapping[str, str], theirs: Sequence[tuple[str, Grid, Mapping]]) -> list[dict]:
    """The stakes and properties that fit in their line of the group only if what the subsidiaries hold there
    is not counted: they may be theirs, or theirs may be between companies of the group."""
    found = []
    for entry in valued:
        if entry["held"] not in ("financial", "property"):
            continue
        for where in dict.fromkeys((entry["line"] or "unknown", "unknown")):
            carried = sum((Decimal(e["amounts"]["carrying"]) - Decimal(e["amounts"].get("less", "0"))
                           for e in year if e["held"] == entry["held"] and "carrying" in e["amounts"]
                           and where in ("unknown", e["line"])), ZERO)
            if of := crowded(g, signs, y, entry["held"], where, carried, theirs):
                found.append({"part": entry["name"], "of": of})
                break
    return found


def _own_goodwill(valued: Sequence[Mapping[str, Any]], books: Sequence[Val], subs: Mapping[str, Grid], y: int,
                  total: Val) -> list[dict]:
    """The subsidiaries whose book value takes off, whole, a goodwill of their own that a share of less than
    100 % may not all be in the group's: the formula supposes it is. Had the subsidiary it before it was
    bought, its book value would be higher by the share of others in it. Said when that is over 1 % of the
    sum, or when the sum is not known to compare."""
    found = []
    for entry, book in zip(valued, books, strict=True):
        if entry["held"] != "consolidated" or entry.get("created_by_group") or book.value is None:
            continue
        inside = subs[entry["from_company"]].v("goodwill", y).value or ZERO
        others = (1 - Decimal(entry["amounts"]["share"])) * inside
        if others > 0 and (total.value is None or others > GOODWILL_LIMIT * total.value):
            found.append({"of": entry["name"], "amount": format(others, "f")})
    return found


def _joined(rows: list[dict], values: Sequence[Val], books: Sequence[Val]) -> list[dict]:
    """``MAX_ROWS`` rows at most: every part with no value or no book value and the largest of the others, in
    the order of the records, then the rest added up. With more of those than that the table is longer: none
    of them is hidden in a sum."""
    if len(rows) <= MAX_ROWS:
        return rows
    unknown = [i for i, value in enumerate(values) if value.value is None or books[i].value is None]
    known = sorted((i for i in range(len(values)) if i not in unknown),
                   key=lambda i: values[i].value, reverse=True)
    slots = max(MAX_ROWS - 1 - len(unknown), 0)
    keep, rest = sorted([*unknown, *known[:slots]]), sorted(known[slots:])
    if len(rest) < 2:  # one part is no sum of others
        return rows
    methods = {rows[i]["method"] for i in rest}
    other = {"id": None, "name": f"Otras partes ({len(rest)})",
             "method": methods.pop() if len(methods) == 1 else "several", "held": None,
             "share": None, "price": None, "price_currency": None,
             "value": _sum("part_value", [values[i] for i in rest]).as_dict(),
             "book": _sum("part_book", [books[i] for i in rest]).as_dict(),
             "other_class": any(rows[i]["other_class"] for i in rest)}
    return [*(rows[i] for i in keep), other]


# ---- the block -------------------------------------------------------------------------------


def compute(g: Grid, y: int, entries: Sequence[Mapping[str, Any]], subs: Mapping[str, Grid | None],
            fx: FxBook, currency: str, signs: Mapping[str, str] = MappingProxyType({}),
            sub_signs: Mapping[str, Mapping[str, str]] = MappingProxyType({}), *,
            financial: bool = False) -> dict[str, Any] | None:
    """The block of year ``y``, or ``None`` when no part has a value from outside. A part recorded at book
    enters nothing: it stays in the rest, with its debt and its profit if it is a subsidiary. ``signs``: the
    tagged lines of the year's balance sheet (``stakes.balance_signs``); ``sub_signs``, those of each
    subsidiary. A subsidiary with no grid is a bank or an insurer, and ``financial`` says the company is one:
    none of its figures is read, and every figure that would hold one is a gap."""
    year = [e for e in entries if e["fiscal_year"] == y]
    valued = [_where_it_says(e, g, y, signs) for e in year if not e["own"] and e["method"] in VALUED]
    if not valued:
        return None
    end = date.fromisoformat(g.period_end(y))
    own = next((e for e in year if e["own"]), None)
    equity, from_total = _equity(g, y)
    if from_total and _others_in_subsidiaries(year, subs, y):
        # their minorities are inside that total and the group tags none: neither figure is known
        equity, from_total = missing(f"part_equity@{y}", f"part_equity_not_tagged@{y}"), False
    debt, minority, profit = _net_debt(g, y), _minority(g, y, from_total), g.v("ebit", y)
    unprinted = at_most_line(g, y)  # the group's line, when its leases are unknown and count as zero
    low, high = ZERO, ZERO  # how far the rest may be below or above, by the leases nobody printed
    inside_leases = ZERO  # what the subsidiaries tag or record as theirs
    theirs_unprinted = []  # the subsidiaries whose own leases count as zero, with the line that holds them
    values, books, rows = [], [], []
    closed = "parts_of_financial_company" if financial else None
    for entry in valued:
        amounts = entry["amounts"]
        value = _converted("part_value", entry, currency, end, fx)
        if entry["held"] == "consolidated" and subs[entry["from_company"]] is None:
            book = _of_subsidiary(missing("part_book", "part_of_financial"), entry["name"])
            closed = closed or book.reason
        elif entry["held"] == "consolidated":
            sub = subs[entry["from_company"]]
            share = _read("part_share", Decimal(amounts["share"]))
            sub_equity, sub_total = _equity(sub, y)
            book = _consolidated_book(entry, share, sub, sub_equity, y)
            lease = _leases(sub, y)
            inside_leases += lease.value or ZERO
            if (bound := at_most_line(sub, y)) is not None:
                theirs_unprinted.append({"of": entry["name"], "amount": format(bound, "f")})
                low += bound
            # with the group's leases unknown none is counted outside: the subsidiary's are not taken off
            added = ZERO if unprinted is None else Decimal(1)
            debt = calc("part_debt_outside",
                        lambda group, inside, theirs, added=added: group - inside + added * theirs,
                        debt, _of_subsidiary(_marked_theirs(_net_debt(sub, y)), entry["name"]), lease)
            minority = calc("part_minorities_outside",
                            lambda group, inside, eq, owned: group - inside - (1 - owned) * eq,
                            minority, _minority(sub, y, sub_total), sub_equity, share)
            profit = calc("part_rest_profit", lambda group, inside: group - inside, profit, sub.v("ebit", y))
        else:
            less = Decimal(amounts.get("less", "0"))
            book = _read("part_book", Decimal(amounts["carrying"]) - less)
        values.append(value)
        books.append(book)
        rows.append({"id": entry["id"], "name": entry["name"], "method": entry["method"],
                     "held": entry["held"], "share": amounts.get("share"), "price": amounts.get("price"),
                     "price_currency": entry["currency"], "value": value.as_dict(), "book": book.as_dict(),
                     "other_class": bool(entry.get("other_class"))})

    if unprinted is not None:
        # outside they lie between 0 and the group's line less what the subsidiaries give as theirs
        low, high = ZERO, unprinted - inside_leases
        if high < 0 and debt.value is not None:
            debt = missing("part_debt_outside", "part_leases_below_subsidiaries")

    debt = _without_the_stakes(debt, g, y, valued, books,
                              [found for e in valued if e["held"] == "consolidated"
                               and (found := subs[e["from_company"]]) is not None])
    parts_value, parts_book = _sum("parts_value", values), _sum("parts_book", books)
    cap = (missing("parts_cap", "part_own_value_missing") if own is None
           else _converted("parts_cap", own, currency, end, fx))
    total = calc("parts_sum", lambda e, v, b: e + v - b, equity, parts_value, parts_book)
    outside = calc("parts_debt_minorities", lambda d, m: d + m, debt, minority)
    paid = calc("parts_paid", lambda c, o, v: c + o - v, cap, outside, parts_value)
    book_rest = calc("parts_book_rest", lambda e, o, b: e + o - b, equity, outside, parts_book)

    found = _minorities(g, y)
    whole = None if found is None else found[1]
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
    theirs = [(e["name"], sub, {} if sub is None else sub_signs.get(e["from_company"], {}))
              for e in consolidated for sub in (subs[e["from_company"]],)]
    # the line of the group holds the leases of every subsidiary: with it, it is the only one to give
    lines = theirs_unprinted if unprinted is None else [{"of": None, "amount": format(unprinted, "f")}]
    # nothing is said of them where they leave the net debt unknown: no figure counts them as zero then
    at_most = ({"lines": lines, "decided": book_rest.value is not None and total.value is not None}
               if lines and outside.value is not None else None)
    other = sum((v.value or ZERO for e, v in zip(valued, values, strict=True) if e.get("other_class")), ZERO)
    figures = {"parts_value": parts_value, "parts_book": parts_book, "cap": cap, "debt_minorities": outside,
               "paid": paid, "book_rest": book_rest, "profit": profit,
               "times": calc("parts_times", _times, paid, profit), "sum": total,
               "discount": _discount(cap, total, book_rest)}
    adjusted, price = _adjusted(own, consolidated), None if own is None else own["amounts"].get("price")
    if closed is not None:
        # what was recorded from outside stays; a company that is one itself gives not even that
        recorded = () if financial else ("parts_value", "cap")
        figures = {name: value if name in recorded else missing(value.name, closed)
                   for name, value in figures.items()}
        small, at_most, adjusted = False, None, None
        price = None if financial else price
    return {"fiscal_year": y, "date": end.isoformat(), "currency": currency,
            "parts": _joined(rows, values, books),
            "rows": {name: value.as_dict() for name, value in figures.items()},
            "shows_discount": small, "equity_from_total": from_total and equity.value is not None,
            "adjusted": adjusted,
            "by_method": _by_method(valued, values, parts_value),
            "other_class_share": (format(other / parts_value.value, "f")
                                  if other and parts_value.value else None),
            # with no total to give a percentage of, the parts are named
            "other_class_parts": ([e["name"] for e, v in zip(valued, values, strict=True)
                                   if e.get("other_class") and v.value is not None]
                                  if parts_value.value is None else []),
            "own_price": price,
            "own_currency": None if own is None else own["currency"],
            "own_other_class": bool(own and own.get("other_class")),
            # shares with no count of those in treasury: they count in the market value as if there were none
            "no_treasury": bool(own and "shares" in own["amounts"] and "treasury" not in own["amounts"]),
            "outside": [e["name"] for e in consolidated],
            "left": _left(g, y, valued, signs, theirs),
            "maybe_theirs": _maybe_theirs(valued, theirs, y),
            "crowded": _crowded(g, y, year, valued, signs, theirs),
            "own_goodwill": _own_goodwill(valued, books, subs, y, total),
            # neither a line of financial assets nor one of investment property: nothing to name them by
            "unnamed": financial_line(signs) is None and INVESTMENT_PROPERTY not in signs,
            # a result nobody gave may be inside the profit of the rest as well as one that was read
            "associates_in_rest": g.v("associates_share", y).value != 0
                                  and any(e["held"] == "associate" for e in valued),
            "at_most": at_most}
