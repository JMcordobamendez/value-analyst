"""The signs of a debt the chart does not read, kept with the company at ingestion.

A filer may tag its long-term debt with a concept no line reads (``SeniorNotes``, ``Borrowings``...). An
untagged ``lt_debt`` is otherwise taken as zero, so the debt came out as zero or as its short-term part. Here
the raw facts are searched for the concepts of ``data/debt_signs.toml`` and what is found goes into
``detail.debt_signs`` of the missing ``lt_debt`` figure: ``metrics.blocks.unread_debt`` turns it into a gap
that names them. A tagged ``lt_debt`` can hold a part of the debt only: the totals the filing also tags go
into its ``detail.debt_totals``, and a total above what is read is a gap too. So are the short-term borrowings
no line reads and that do not fit in the short-term debt read, which a tagged ``lt_debt`` does not hold: they
go into its ``detail.debt_current_signs``. No figure is built from them.

Where neither lease line is tagged, the total of the lease liabilities and the property that includes the
right-of-use assets go into ``detail.lease_signs`` of ``lease_noncurrent`` (``metrics.blocks.unread_leases``).

An override that puts one of those totals on ``lt_debt`` does change a figure: the total holds the current
portion, which ``st_debt`` already reads, so it is taken off (none tagged: nothing to take off; a total below
it: the override is refused). An override of a part of the debt keeps its figure and says that the other debt
the filing tags is not read.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from decimal import Decimal
from functools import cache
from importlib import resources
from typing import Any

from valor.model import NOT_TAGGED, Fact, Flag, Status
from valor.overrides import Override
from valor.periods import is_annual_duration, is_annual_form
from valor.sec.facts import RawFact

BALANCE, INTEREST, INTEREST_PAID, PRINCIPAL = "balance", "interest", "interest_paid", "principal"
TOTAL, DISCOUNT = "total", "discount"
DETAIL_KEY = "debt_signs"
TOTALS_KEY = "debt_totals"
DISCOUNTS_KEY = "debt_discounts"
SHORT_KEY = "debt_current_signs"
LEASE_KEY = "lease_signs"
LEASE_TOTAL = "lease_total"
LEASE_LINES = ("lease_current", "lease_noncurrent")
NOTE_KEY = "debt_note"
# An interim balance sheet that cannot judge its debt inherits the reason of the last annual one (latest.py).
CARRIED_KEY = "debt_gap_carried"
NETTED_NOTE = "total_less_current_debt"
NO_CURRENT_NOTE = "total_without_current_debt"
OTHER_DEBT_NOTE = "debt_other_concepts_unread"
BELOW_CURRENT = "override_total_below_current_debt"
# Short-term borrowings that are not inside us-gaap:LongTermDebt.
_SHORT_BORROWINGS = ("st_borrowings_total", "st_borrowings_other", "commercial_paper")
# The lines of the debt that are read: a balance concept with the same amount as one of them is that line.
_READ_DEBT = ("st_debt", "lt_debt_current", "st_borrowings_total", "st_borrowings_other", "commercial_paper")
# The lines of the debt the tags give, which a property owner or a mixed company may tag in part only: left
# out of every table, restatement and reference of its report (spec of real estate, C7).
TAGGED_DEBT = ("st_debt", "lt_debt", "lt_debt_current", "st_borrowings_total", "st_borrowings_other",
               "commercial_paper")
# A total less than this share above the debt read is principal against carrying amount, or rounding.
TOTAL_TOLERANCE = Decimal("0.02")
_SCHEDULE = "us-gaap:LongTermDebtMaturitiesRepaymentsOfPrincipal"
_NOTES = "ifrs-full:NotesAndDebenturesIssued"  # netted as a total, but it holds the notes only
# Interest paid that is the interest of the leases is no sign of borrowings.
_READ_INTEREST = ("lease_interest",)


def _data() -> dict[str, Any]:
    return tomllib.loads(resources.files("valor.data").joinpath("debt_signs.toml").read_text("utf-8"))


def _listed() -> list[tuple[str, str]]:
    return [(f"{taxonomy}:{name}", kind) for taxonomy, kinds in _data().items()
            if taxonomy != "one_borrowing" for kind, names in kinds.items() for name in names]


@cache
def load_signs() -> dict[str, str]:
    """concept (qualified) -> ``balance``, ``principal``, ``interest`` or ``interest_paid``."""
    return {concept: kind for concept, kind in _listed()
            if kind not in ("totals", "current", "split")
            and not kind.startswith(("netted_", "discounts_", "lease_"))}


@cache
def load_current() -> frozenset[str]:
    return frozenset(concept for concept, kind in _listed() if kind == "current")


@cache
def load_split() -> frozenset[str]:
    return frozenset(concept for concept, kind in _listed() if kind == "split")


@cache
def load_lease_signs() -> dict[str, str]:
    """concept -> ``lease_total`` or ``lease_asset``."""
    return {concept: kind for concept, kind in _listed() if kind.startswith("lease_")}


@cache
def load_one_borrowing() -> frozenset[frozenset[str]]:
    """The pairs of concepts that can be one borrowing tagged twice."""
    return frozenset(frozenset({f"ifrs-full:{a}", f"ifrs-full:{b}"})
                     for entry in _data()["one_borrowing"] for a in entry["either"] for b in entry["or"])


def current_fit(signs: Iterable[dict[str, str]], read: Decimal) -> bool:
    """Do the short-term ``signs`` fit in the short-term debt ``read``, which may then be their total? Two
    signs of one amount whose concepts can name the same borrowing (``one_borrowing``) count once."""
    total, single = Decimal(0), []  # single: the counted signs that have no twin yet
    for sign in sorted(signs, key=lambda s: s["concept"]):
        value = Decimal(sign["value"])
        twin = next((s for s in single if s[1] == value
                     and frozenset({s[0], sign["concept"]}) in load_one_borrowing()), None)
        if twin is None:
            total += value
            single.append((sign["concept"], value))
        else:
            single.remove(twin)
    return total <= read * (1 + TOTAL_TOLERANCE)


@cache
def load_totals() -> frozenset[str]:
    return frozenset(concept for concept, kind in _listed() if kind == "totals")


@cache
def load_discounts() -> frozenset[str]:
    return frozenset(concept for concept, kind in _listed() if kind.startswith("discounts_"))


@cache
def load_netted() -> dict[str, str]:
    """concept that holds the current debt too -> ``netted_whole`` or ``netted_current``."""
    return {concept: kind for concept, kind in _listed() if kind.startswith("netted_")}


def discount_allowance(entries: Iterable[dict[str, str]]) -> Decimal:
    """What can lie between a principal and its carrying amount: the discount plus the issue costs, or the one
    concept that holds both. Positive amounts only (a premium separates them the other way), and the concepts
    of one kind overlap: the largest of each."""
    kinds = dict(_listed())
    largest: dict[str, Decimal] = {}
    for entry in entries:
        kind = kinds[entry["concept"]]
        largest[kind] = max(largest.get(kind, Decimal(0)), Decimal(entry["value"]))
    parts = largest.get("discounts_price", Decimal(0)) + largest.get("discounts_costs", Decimal(0))
    return max(parts, largest.get("discounts_combined", Decimal(0)))


def _newest_at(raw: list[RawFact], concepts, end: date, *, interim: bool, currency: str,
               overrides: list[Override]) -> dict[str, RawFact]:
    """Of each of ``concepts``, the fact of one balance sheet date: an instant at it, or the period that ends
    on it (a year; any length in an interim report), in the value of the newest filing."""
    claimed = {o.key for o in overrides if o.active and o.covers(end)}
    newest: dict[str, RawFact] = {}
    for f in raw:
        if (f.concept not in concepts or f.end != end or f.unit != currency or f.concept in claimed
                or is_annual_form(f.form) == interim
                or f.start is not None and not (interim or is_annual_duration(f.start, f.end))):
            continue
        if f.concept not in newest or (f.filed, f.accession) > (newest[f.concept].filed,
                                                                newest[f.concept].accession):
            newest[f.concept] = f
    return newest


def _signs_at(raw: list[RawFact], end: date, *, read: dict[str, set], **where) -> list[dict[str, str]]:
    """The signs of one balance sheet date: balances are instants, interest is of a period."""
    known = load_signs()
    newest = _newest_at(raw, known, end, **where)
    out = []
    for c, f in sorted(newest.items()):
        flow = known[c] in (INTEREST, INTEREST_PAID)
        lines = read[INTEREST if flow else BALANCE]
        if (f.start is not None) == flow and f.value != 0 and f.value not in lines:
            out.append({"concept": c, "value": str(f.value), "kind": known[c]})
    return out


def _instants_at(raw: list[RawFact], concepts, kind: str, end: date, **where) -> list[dict[str, str]]:
    newest = _newest_at(raw, concepts, end, **where)
    return [{"concept": c, "value": str(f.value), "kind": kind}
            for c, f in sorted(newest.items()) if f.start is None and f.value != 0]


def _other_debt(found: list[dict[str, str]], part: Decimal) -> list[dict[str, str]]:
    """The signs beside an overridden ``part`` that show debt the figure may not hold: no unread debt larger
    than what is shown goes without a note. The repayment schedule slices the same debt while it fits in the
    part (within the tolerance: it is principal); a total is judged on its own
    (``blocks._excess_over_read``) while it is not below it. The notes are a total of the notes only: they
    never excuse the rest."""
    balance = [s for s in found if s["kind"] == BALANCE]
    repaid = sum(Decimal(s["value"]) for s in balance if s["concept"].startswith(_SCHEDULE))

    def shows(sign: dict[str, str]) -> bool:
        if sign["concept"].startswith(_SCHEDULE):
            return repaid > part * (1 + TOTAL_TOLERANCE)
        if sign["concept"] in load_totals() and sign["concept"] != _NOTES:
            return Decimal(sign["value"]) < part
        return True

    return [s for s in balance if shows(s)]


def _short_unread(found: list[dict[str, str]], totals: list[dict[str, str]], long_: Decimal,
                  short: Fact | None) -> list[dict[str, str]]:
    """The short-term borrowings no line reads that leave a read long-term debt, ``long_``, short of the debt:
    those that do not fit in the short-term debt read (it may be their total), unless a tagged total of all
    the borrowings is reached by the debt read.
    Nothing is said while the short-term debt is a gap for a reason of its own."""
    if short is not None and short.value is None and short.reason != NOT_TAGGED:
        return []
    signs = [s for s in found if s["concept"] in load_current()]
    read = Decimal(0) if short is None or short.value is None else short.value
    fit = current_fit(signs, read)
    reached = any(load_netted().get(t["concept"]) == "netted_whole"
                  and Decimal(t["value"]) <= (long_ + read) * (1 + TOTAL_TOLERANCE) for t in totals)
    return [] if fit or reached else signs


def _net_total(fact: Fact, lines: dict[str, Fact]) -> Fact:
    """An overridden ``lt_debt`` that is a total, less the current debt it holds: all of ``st_debt``
    (``netted_whole``), or the current maturities only (``netted_current``), since the short-term borrowings
    of ``st_debt`` are not inside it. With no current part tagged there is nothing to take off."""
    kind = load_netted().get(fact.concept) if "override_id" in fact.detail else None
    if kind is None or fact.value is None:
        return fact

    def amount(line: str) -> Decimal | None:
        return lines[line].value if line in lines else None

    current = amount("st_debt")
    if kind == "netted_current":
        if amount("lt_debt_current") is not None:
            current = amount("lt_debt_current")
        elif any(amount(line) for line in _SHORT_BORROWINGS):
            current = None  # st_debt is short-term borrowings: no current maturities are tagged
    if current is not None and current > fact.value:
        return replace(fact, value=None, status=Status.MISSING, reason=BELOW_CURRENT)
    note = NO_CURRENT_NOTE if current is None else NETTED_NOTE
    current = current or Decimal(0)
    judged = tuple(dict.fromkeys((*fact.flags, Flag.JUDGEMENT)))
    return replace(fact, value=fact.value - current, flags=judged,
                   detail={**fact.detail, NOTE_KEY: note, "total": str(fact.value),
                           "current_debt": str(current)})


def _with(fact: Fact, key: str, found: list[dict[str, str]]) -> Fact:
    return replace(fact, detail={**fact.detail, key: found})


def _lease_signs_at(raw: list[RawFact], end: date, lines: dict[str, Fact], **where) -> list[dict[str, str]]:
    """The lease signs of one balance sheet date; none where a lease line says something."""
    if any(line in lines and lines[line].reason != NOT_TAGGED for line in LEASE_LINES):
        return []
    known = load_lease_signs()
    newest = _newest_at(raw, known, end, **where)
    return [{"concept": c, "value": str(f.value), "kind": known[c]}
            for c, f in sorted(newest.items()) if f.start is None and f.value != 0]


def mark_debt_signs(facts: Iterable[Fact], raw: list[RawFact], currency: str,
                    overrides: Iterable[Override] = (), *, interim: bool = False) -> list[Fact]:
    """``facts`` with the signs on each untagged ``lt_debt`` and the totals on each tagged one, an overridden
    total netted of its current portion and an overridden part marked when other balance concepts are unread.
    An interim balance sheet need not have a row for an untagged line: it gets one when its date has a
    sign."""
    facts, overrides = list(facts), list(overrides)
    at: dict[str, list[Fact]] = {}
    for f in facts:
        if f.period_start is None or f.line_item in _READ_INTEREST:
            at.setdefault(f.period_end, []).append(f)
    lines = {end: {f.line_item: f for f in rows if f.period_start is None} for end, rows in at.items()}
    facts = [_net_total(f, lines[f.period_end]) if f.line_item == "lt_debt" else f for f in facts]
    found: dict[str, list[dict[str, str]]] = {}
    totals: dict[str, list[dict[str, str]]] = {}
    discounts: dict[str, list[dict[str, str]]] = {}
    where = dict(interim=interim, currency=currency, overrides=overrides)
    lease: dict[str, list[dict[str, str]]] = {}
    for end, rows in at.items():
        read = {kind: {f.value for f in rows if f.line_item in lines and f.value is not None}
                for kind, lines in ((BALANCE, _READ_DEBT), (INTEREST, _READ_INTEREST))}
        found[end] = _signs_at(raw, date.fromisoformat(end), read=read, **where)
        day = date.fromisoformat(end)
        totals[end] = _instants_at(raw, load_totals(), TOTAL, day, **where)
        discounts[end] = _instants_at(raw, load_discounts(), DISCOUNT, day, **where)
        lease[end] = _lease_signs_at(raw, day, lines[end], **where)
    out = []
    for f in facts:
        overridden = f.value is not None and "override_id" in f.detail and (
            f.concept not in load_netted() or f.concept == _NOTES)
        if f.line_item == "lt_debt" and overridden:
            if other := _other_debt(found.get(f.period_end, []), f.value):
                judged = tuple(dict.fromkeys((*f.flags, Flag.JUDGEMENT)))
                said = {DETAIL_KEY: other, NOTE_KEY: OTHER_DEBT_NOTE}
                f = replace(f, flags=judged, detail={**f.detail, **said})
        if f.line_item == "lt_debt" and f.value is not None and totals.get(f.period_end):
            f = _with(f, TOTALS_KEY, totals[f.period_end])
            if discounts.get(f.period_end):
                f = _with(f, DISCOUNTS_KEY, discounts[f.period_end])
        elif f.line_item == "lt_debt" and f.reason == NOT_TAGGED and found.get(f.period_end):
            f = _with(f, DETAIL_KEY, found[f.period_end])
        # An override of a total holds its current portion: the short-term parts of it are not apart.
        netted = "override_id" in f.detail and not overridden
        if f.line_item == "lt_debt" and f.value is not None and not netted:
            st_debt = lines[f.period_end].get("st_debt")
            if short := _short_unread(found.get(f.period_end, []), totals.get(f.period_end, []), f.value,
                                      st_debt):
                f = _with(f, SHORT_KEY, short)
        if f.line_item == "lease_noncurrent" and lease.get(f.period_end):
            f = _with(f, LEASE_KEY, lease[f.period_end])
        out.append(f)
    if interim:
        for end, rows in at.items():
            balance = [f for f in rows if f.period_start is None]
            for line, key, signs in (("lt_debt", DETAIL_KEY, found[end]),
                                     ("lease_noncurrent", LEASE_KEY, lease[end])):
                if signs and balance and not any(f.line_item == line for f in balance):
                    row = balance[0]
                    out.append(Fact(row.company_id, line, row.fiscal_year, end, row.source, Status.MISSING,
                                    reason=NOT_TAGGED, flags=row.flags, detail={key: signs}))
    return out
