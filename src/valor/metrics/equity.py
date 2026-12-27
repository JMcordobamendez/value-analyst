"""Tangible book value and what is returned to the shareholders, for the kinds that are valued on their equity
(spec of banks, D and «Shared with insurers»). One formula each, the same for a bank and for an insurer; a
general company is asked for none of them.

Every figure no tag gives comes from ``valor printed-measure``: without its record it is a gap, never a zero.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import replace
from decimal import Decimal
from typing import Any

from valor import banktags
from valor.calc import Grid, NotMeaningful, Val, calc, div, missing
from valor.metrics import blocks
from valor.metrics import market as mk
from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Status
from valor.numbers import same_value, tolerance
from valor.stakes import DISPUTED, INTANGIBLES_TOTAL

HYBRID_CAPITAL_GAP = "hybrid_capital_not_answered"
HYBRID_COUPON_GAP = "hybrid_coupon_not_answered"
SHARES_GAP = "shares_outstanding_not_answered"
DIVIDENDS_GAP = "dividends_paid_not_answered"
MINORITIES_GAP = "minorities_not_tagged"
MINORITIES_PROFIT_GAP = "minorities_profit_not_tagged"
INTANGIBLES_GAP = "intangibles_not_read"
CONFLICT_GAP = "intangibles_conflict"
DISPUTED_GAP = "intangibles_total_disputed"
NEGATIVE_COUPON_GAP = "hybrid_coupon_negative"
# notes: one of the two lines is not tagged and no total is, so only the other is taken off
ONE_LINE = {"goodwill": "intangibles_without_goodwill", "other_intangibles": "intangibles_without_other"}
OVER_PARTS = "intangibles_total_over_parts"  # a note: the total holds more than the two tagged lines
FROM_TAG = "payout_dividends_from_tag"  # a note: the tagged dividends, whatever they hold
ONLY_DIVIDENDS = "payout_dividends_only"  # a note: no share repurchase is recorded


def _is_hybrid(difference: Decimal, hybrid: Val) -> bool:
    """The total equity less the owners' is the recorded hybrid capital, up to rounding: the two tags and the
    record were each rounded on their own, as the three figures of ``intangibles``."""
    if hybrid.value is None or hybrid.value <= 0:
        return False
    return abs(difference - hybrid.value) <= 3 * tolerance(difference, hybrid.value)


def owners_equity(g: Grid, y: int) -> Val:
    """Total equity less the minorities. The figure is never ``equity_attrib``, which not every filer tags as
    the whole of the owners' part; it only says that minorities no tag gives are not zero, unless what sets it
    apart from the total is the recorded hybrid capital (``_is_hybrid``)."""
    name = f"owners_equity@{y}"
    total = g.v("total_equity", y)
    untagged = g.v("minorities_bs", y).reason
    if untagged in (NOT_TAGGED, NO_FILING_FOR_YEAR):
        attrib = g.v("equity_attrib", y)
        if total.value is not None and attrib.value is not None and not same_value(total.value, attrib.value):
            hybrid = blocks.recorded(g, "hybrid_capital", y, HYBRID_CAPITAL_GAP)
            if _is_hybrid(total.value - attrib.value, hybrid):
                return calc(name, lambda whole, _: whole, total, hybrid)  # no minorities: the hybrid
    if untagged == NOT_TAGGED:
        attrib = g.v("equity_attrib", y)
        if total.value is not None and attrib.value is None and attrib.reason != NOT_TAGGED:
            return calc(name, lambda whole, _: whole, total, attrib)  # nothing to set the total against
        if total.value is not None and attrib.value is not None and not same_value(total.value, attrib.value):
            return missing(name, MINORITIES_GAP)
    return calc(name, lambda whole, minorities: whole - minorities, total, g.opt("minorities_bs", y))


def grid_raw(detail: Mapping[str, Any] | None) -> dict[str, dict[str, str]]:
    """The raw signs a ``Grid`` is given from the detail of a company: those of its property, the tagged
    total of its intangibles and the tagged figures of a bank, with what the fetch said of each."""
    out: dict[str, dict[str, str]] = {}
    for key in ("real_estate", "intangibles_total", "bank"):
        for year, figures in (detail or {}).get(key, {}).items():
            out.setdefault(year, {}).update(figures)
    for year, noted in (detail or {}).get("bank_notes", {}).items():
        said = {f"{banktags.NOTE}{figure}": n["reason"] for figure, n in noted.items()}
        out.setdefault(year, {}).update(said)
    return out


def intangibles(g: Grid, y: int) -> Val:
    """Goodwill and the other intangibles at the close, as one figure. The tagged total of both stands for
    them; without it, the two lines, or the one that is tagged, with a note. Nothing tagged, a line in
    conflict or a line not read is a gap, never a zero."""
    name = f"intangibles@{y}"
    lines = {line: g.v(line, y) for line in ONE_LINE}
    total = g.raw.get(y, {}).get(INTANGIBLES_TOTAL)
    if total == DISPUTED:  # two versions of one report give other totals: neither is read
        return missing(name, DISPUTED_GAP)
    if total is not None:
        whole = Decimal(total)
        valued = [found.value for found in lines.values() if found.value is not None]
        parts = sum(valued, Decimal(0))
        rounding = 3 * tolerance(parts, whole)  # each of the three figures was rounded on its own
        if parts - whole > rounding:
            return missing(name, CONFLICT_GAP)
        over = len(valued) == len(lines) and whole - parts > rounding  # one part alone is expected to be less
        return Val(name, whole, Status.OFFICIAL, notes=(OVER_PARTS,) if over else ())
    untagged = [line for line, found in lines.items() if found.reason == NOT_TAGGED]
    if len(untagged) == len(lines):
        return missing(name, INTANGIBLES_GAP)
    return calc(name, lambda *found: sum(found, Decimal(0)),
                *(found for line, found in lines.items() if line not in untagged),
                notes=[ONE_LINE[line] for line in untagged])


def tangible_equity(g: Grid, y: int) -> Val:
    """The owners' equity less the perpetual instruments booked inside it, goodwill and the other intangibles
    (``intangibles``)."""
    return calc(f"tangible_equity@{y}", lambda owners, hybrid, taken: owners - hybrid - taken,
                owners_equity(g, y), blocks.recorded(g, "hybrid_capital", y, HYBRID_CAPITAL_GAP),
                intangibles(g, y))


def _shares(g: Grid, y: int) -> Val:
    return blocks.recorded(g, "shares_outstanding", y, SHARES_GAP)


def tbv_per_share(g: Grid, y: int) -> Val:
    return calc(f"tbv_per_share@{y}", lambda equity, shares: div(equity, shares, "shares_outstanding"),
                tangible_equity(g, y), _shares(g, y))


def price_tbv(g: Grid, y: int, m: mk.Market) -> Val:
    name = f"price_tbv@{y}"
    if m.guard:
        return missing(name, f"per_share_refused:{m.guard}")
    value = calc(name, lambda price, book: div(price, book, "tangible_equity"), m.price, tbv_per_share(g, y))
    return mk.judged_by_official_count(value, m)


def owners_profit(g: Grid, y: int) -> Val:
    """The profit of the owners of the parent: the tag, or the profit less the minorities' part. With
    minorities in the balance and their part of the profit untagged it is a gap: the whole profit over the
    owners' equity alone would be a ratio of two perimeters."""
    tagged = g.v("net_profit_attrib", y)
    if tagged.reason != NOT_TAGGED:
        return tagged
    if g.v("minorities_pl", y).reason == NOT_TAGGED:
        held = g.v("minorities_bs", y)
        none = held.value == 0 or (held.reason == NOT_TAGGED
                                   and owners_equity(g, y).reason != MINORITIES_GAP)
        if not none:
            return missing(f"net_profit_attrib@{y}", MINORITIES_PROFIT_GAP)
    return calc(f"net_profit_attrib@{y}", lambda profit, minorities: profit - minorities,
                g.v("net_profit", y), g.opt("minorities_pl", y))


def owners_profit_after_coupon(g: Grid, y: int) -> Val:
    """Less the coupon of the perpetual instruments, which the accounts charge to equity and not to the profit
    (``hybrid_coupon``, recorded as ``--effect raises`` like for the FFO)."""
    name = f"owners_profit_after_coupon@{y}"
    coupon = blocks.recorded(g, "hybrid_coupon", y, HYBRID_COUPON_GAP)
    if coupon.value is not None and coupon.value < 0:  # ``--effect lowers``: a coupon is never added
        return missing(name, NEGATIVE_COUPON_GAP)
    return calc(name, lambda profit, paid: profit - paid, owners_profit(g, y), coupon)


def _positive(profit: Decimal) -> Decimal:
    if profit <= 0:  # a loss year gives «no aplicable»
        raise NotMeaningful("denominator<=0:owners_profit_after_coupon")
    return profit


def per(g: Grid, y: int, m: mk.Market) -> Val:
    """Price over the profit after the coupon per share outstanding at the close of the year."""
    name = f"per@{y}"
    if m.guard:
        return missing(name, f"per_share_refused:{m.guard}")
    value = calc(name, lambda price, profit, shares: price * shares / _positive(profit), m.price,
                 owners_profit_after_coupon(g, y), _shares(g, y))
    return mk.judged_by_official_count(value, m)


def eps_after_coupon(g: Grid, y: int) -> Val:
    """The earnings per share a kind valued on its equity is judged on: not the tagged one."""
    return calc(f"eps_after_coupon@{y}", lambda profit, shares: div(profit, shares, "shares_outstanding"),
                owners_profit_after_coupon(g, y), _shares(g, y))


eps_after_coupon.lines = ("eps_diluted",)  # read by ``growth.falling_years``: what a restated basis moves


def dividends(g: Grid, y: int) -> Val:
    """The cash dividends to the owners' shares: the record, or for an insurer without one the tag."""
    if g.recorded("dividends_paid", y) is None and g.spec.dividends_from_tag:
        return calc(f"dividends_paid_amount@{y}", lambda paid: -paid, g.v("dividends_paid", y),
                    notes=[FROM_TAG])
    return blocks.recorded(g, "dividends_paid", y, DIVIDENDS_GAP)


def payout(g: Grid, y: int) -> Val:
    """Dividends and share repurchases over the profit after the coupon. With no repurchase recorded it is of
    the dividends only, and says so."""
    bought = ([] if g.recorded("share_repurchases", y) is None
              else [blocks.recorded(g, "share_repurchases", y, "")])

    def ratio(paid: Decimal, profit: Decimal, *repurchased: Decimal) -> Decimal:
        return (paid + sum(repurchased, Decimal(0))) / _positive(profit)

    value = calc(f"payout@{y}", ratio, dividends(g, y), owners_profit_after_coupon(g, y), *bought)
    if bought or value.value is None:
        return value
    return replace(value, notes=(*value.notes, ONLY_DIVIDENDS))
