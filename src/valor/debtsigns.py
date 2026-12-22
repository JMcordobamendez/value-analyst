"""The signs of a debt the chart does not read, kept with the company at ingestion.

A filer may tag its long-term debt with a concept no line reads (``SeniorNotes``, ``Borrowings``...). An
untagged ``lt_debt`` is otherwise taken as zero, so the debt came out as zero or as its short-term part. Here
the raw facts are searched for the concepts of ``data/debt_signs.toml`` and what is found goes into
``detail.debt_signs`` of the missing ``lt_debt`` figure: ``metrics.blocks.unread_debt`` turns it into a gap
that names them. A tagged ``lt_debt`` can hold a part of the debt only: the totals the filing also tags go
into its ``detail.debt_totals``, and a total above what is read is a gap too. No figure is built from them.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from dataclasses import replace
from datetime import date
from functools import cache
from importlib import resources

from valor.model import NOT_TAGGED, Fact, Status
from valor.overrides import Override
from valor.periods import is_annual_duration, is_annual_form
from valor.sec.facts import RawFact

BALANCE, INTEREST = "balance", "interest"
TOTAL = "total"
DETAIL_KEY = "debt_signs"
TOTALS_KEY = "debt_totals"
# An interim balance sheet silent on the totals inherits the verdict of the last annual one (latest.py).
CARRIED_KEY = "debt_partial_carried"
# The lines of the debt that are read: a balance concept with the same amount as one of them is that line.
_READ_DEBT = ("st_debt", "lt_debt_current", "st_borrowings_total", "st_borrowings_other", "commercial_paper")
# Interest paid that is the interest of the leases is no sign of borrowings.
_READ_INTEREST = ("lease_interest",)


def _listed() -> list[tuple[str, str]]:
    data = tomllib.loads(resources.files("valor.data").joinpath("debt_signs.toml").read_text("utf-8"))
    return [(f"{taxonomy}:{name}", kind) for taxonomy, kinds in data.items()
            for kind, names in kinds.items() for name in names]


@cache
def load_signs() -> dict[str, str]:
    """concept (qualified) -> ``balance`` or ``interest``."""
    return {concept: kind for concept, kind in _listed() if kind != "totals"}


@cache
def load_totals() -> frozenset[str]:
    return frozenset(concept for concept, kind in _listed() if kind == "totals")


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
    return [{"concept": c, "value": str(f.value), "kind": known[c]}
            for c, f in sorted(newest.items())
            if (f.start is None) == (known[c] == BALANCE) and f.value != 0 and f.value not in read[known[c]]]


def _totals_at(raw: list[RawFact], end: date, **where) -> list[dict[str, str]]:
    newest = _newest_at(raw, load_totals(), end, **where)
    return [{"concept": c, "value": str(f.value), "kind": TOTAL}
            for c, f in sorted(newest.items()) if f.start is None and f.value != 0]


def _with(fact: Fact, key: str, found: list[dict[str, str]]) -> Fact:
    return replace(fact, detail={**fact.detail, key: found})


def mark_debt_signs(facts: Iterable[Fact], raw: list[RawFact], currency: str,
                    overrides: Iterable[Override] = (), *, interim: bool = False) -> list[Fact]:
    """``facts`` with the signs on each untagged ``lt_debt`` and the totals on each tagged one. An interim
    balance sheet need not have a row for an untagged line: it gets one when its date has a sign."""
    facts, overrides = list(facts), list(overrides)
    at: dict[str, list[Fact]] = {}
    for f in facts:
        if f.period_start is None or f.line_item in _READ_INTEREST:
            at.setdefault(f.period_end, []).append(f)
    found: dict[str, list[dict[str, str]]] = {}
    totals: dict[str, list[dict[str, str]]] = {}
    where = dict(interim=interim, currency=currency, overrides=overrides)
    for end, rows in at.items():
        read = {kind: {f.value for f in rows if f.line_item in lines and f.value is not None}
                for kind, lines in ((BALANCE, _READ_DEBT), (INTEREST, _READ_INTEREST))}
        found[end] = _signs_at(raw, date.fromisoformat(end), read=read, **where)
        totals[end] = _totals_at(raw, date.fromisoformat(end), **where)
    out = []
    for f in facts:
        if f.line_item == "lt_debt" and f.value is not None and totals.get(f.period_end):
            f = _with(f, TOTALS_KEY, totals[f.period_end])
        elif f.line_item == "lt_debt" and f.reason == NOT_TAGGED and found.get(f.period_end):
            f = _with(f, DETAIL_KEY, found[f.period_end])
        out.append(f)
    if interim:
        for end, rows in at.items():
            balance = [f for f in rows if f.period_start is None]
            if found[end] and balance and not any(f.line_item == "lt_debt" for f in balance):
                row = balance[0]
                out.append(Fact(row.company_id, "lt_debt", row.fiscal_year, end, row.source, Status.MISSING,
                                reason=NOT_TAGGED, flags=row.flags, detail={DETAIL_KEY: found[end]}))
    return out
