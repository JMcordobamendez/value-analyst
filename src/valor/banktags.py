"""The tagged figures of a bank that no line of the chart holds (spec of banks, B «Tagged»), as the fetch
keeps them in ``company.detail["bank"]``: year -> concept -> figure, with the filing of each in
``detail["bank_reports"]``, by which the cuts tell its standard, and what has to be said of a figure in
``detail["bank_notes"]``. A closed list, so that no other
company's accounts change."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Mapping, Sequence
from datetime import date
from decimal import Decimal
from typing import Any

from valor.esef.report import fiscal_year_label
from valor.model import Fact
from valor.numbers import same_value, unit_of
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

CONFLICT = "conflict"  # one filing and its twins give two figures: it counts as none
IMPAIRMENT = ("ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9",
              "ImpairmentLossOnFinancialAssets",
              "AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets")
INSURANCE = ("InsuranceContractsThatAreLiabilities", "InsuranceContractsIssuedThatAreLiabilities")
HELD_FOR_SALE = "NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners"
# figure -> the concepts that may hold it, the first one found first
TAGS: dict[str, tuple[str, ...]] = {
    "net_interest_income": ("InterestRevenueExpense",),
    "gross_income": ("GrossProfit",),  # ``Revenue`` is total income at some: it is recorded from the page
    "administrative_expense": ("AdministrativeExpense",),
    "depreciation": ("DepreciationAndAmortisationExpense",),  # amortisation alone is too short a cost
    "loan_impairment": IMPAIRMENT,
    "loans": ("LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost"),
    "deposits": ("DepositsFromCustomers", "DepositsFromCustomersAtAmortisedCost"),
    "insurance_liabilities": INSURANCE,
    "held_for_sale": (HELD_FOR_SALE,),
    "discontinued": ("ProfitLossFromDiscontinuedOperations",),
}
FIGURE = {concept: figure for figure, concepts in TAGS.items() for concept in concepts}
CONCEPTS = frozenset(FIGURE)
# a tag that holds part of what another holds -> that other one
PART_OF = {"LoansAndAdvancesToCustomersAtAmortisedCost": "LoansAndAdvancesToCustomers",
           "DepositsFromCustomersAtAmortisedCost": "DepositsFromCustomers"}
OTHER_CLOSE = "bank_tag_other_close"  # a flow of the year ends on a day that is not that of the balances
NOTE = "bank_note:"  # how a note of a figure is named among the raw signs of a ``Grid``
PART_ONLY = "bank_tag_part_only"  # the newest report gives a part where an earlier one gave the whole


class Tagged(tuple):
    """``(figures, the filing each one comes from)``, both year -> concept, and apart ``notes``: year ->
    figure of ``TAGS`` -> ``{"reason": ..., ...}``."""

    notes: dict[str, dict[str, dict[str, str]]]

    def __new__(cls, figures: dict[str, dict[str, str]], sources: dict[str, dict[str, str]],
                notes: dict[str, dict[str, dict[str, str]]]) -> Tagged:
        out = super().__new__(cls, (figures, sources))
        out.notes = notes
        return out


def _one(values: set[Decimal | str]) -> str:
    """The figure that one report and its twins give, said once or rounded in several ways: as in the lines
    of the accounts, the finest stays, and a difference beyond the rounding of the coarser one is a
    conflict."""
    numbers = sorted(v for v in values if isinstance(v, Decimal))
    finest = min(numbers, key=unit_of)
    return str(finest) if all(same_value(v, finest) for v in numbers) else CONFLICT


def _said(facts: Sequence[RawFact], currency: str) -> dict[tuple[str, date], tuple[bool, set[Decimal | str]]]:
    """(concept, last day) -> (is it a flow, the values) of the closed list: balances and whole years."""
    out: dict[tuple[str, date], tuple[bool, set[Decimal | str]]] = {}
    for f in facts:
        prefix, _, concept = f.concept.partition(":")
        if (prefix == "ifrs-full" and concept in CONCEPTS and f.unit == currency
                and (f.start is None or is_annual_duration(f.start, f.end))):
            out.setdefault((concept, f.end), (f.start is not None, set()))[1].add(f.value)
    return out


def _figure(tags: dict[str, str]) -> bool:
    """Is any of these a figure that is not zero? A conflict counts as none."""
    return any(v != CONFLICT and Decimal(v) != 0 for v in tags.values())


def _zeros(tags: dict[str, str]) -> bool:
    return all(v != CONFLICT and Decimal(v) == 0 for v in tags.values())


def closes(facts: Iterable[Fact]) -> dict[date, int]:
    """The day each fiscal year of the accounts closes -> that year, read from their total assets."""
    return {date.fromisoformat(f.period_end): f.fiscal_year
            for f in facts if f.line_item == "total_assets" and f.period_end}


def tagged(reports: Iterable[Sequence[RawFact]], currency: str, closes: Mapping[date, int],
           twins: Mapping[str, Sequence[Sequence[RawFact]]] | None = None) -> Tagged:
    """``reports`` are the facts of each filing, in the order of the day their year closes, and ``twins`` the
    facts of the other filings of that same close, by the filing used. ``closes`` is the day each fiscal year
    of the accounts closes -> that year: only what ends on one of those days is read, so an opening balance or
    one of the middle of a year is never taken for a close. A twin's value of the same tag counts as said
    twice (``_one``); a twin that gives the figure only under another tag, with another value, is a conflict.

    A filing that gives a figure of ``TAGS`` for a year, under whichever of its tags, replaces what an earlier
    filing gave under any of them, except that a tagged zero never takes the place of a figure that is not
    zero."""
    years = set(closes.values())
    found: dict[tuple[int, str], tuple[str, dict[str, str]]] = {}
    whole: dict[tuple[int, str], tuple[str, str]] = {}  # the last total given: value, filing
    elsewhere: dict[tuple[int, str], date] = {}
    for facts in reports:
        if not facts:
            continue
        filing = facts[0].accession
        others = [_said(t, currency) for t in (twins or {}).get(filing, ())]
        given: dict[tuple[int, str], dict[str, str]] = {}
        for (concept, end), (flow, values) in _said(facts, currency).items():
            if end not in closes:
                if flow and fiscal_year_label(end) in years:
                    elsewhere[fiscal_year_label(end), FIGURE[concept]] = end
                continue
            every = values.union(*(o[concept, end][1] for o in others if (concept, end) in o))
            given.setdefault((closes[end], FIGURE[concept]), {})[concept] = _one(every)
        for (year, figure), tags in given.items():
            for other in others:
                theirs = {c: v for (c, end), (_, v) in other.items()
                          if closes.get(end) == year and FIGURE[c] == figure}
                if theirs and not theirs.keys() & tags.keys() and any(
                        _one({Decimal(mine), *values}) == CONFLICT
                        for mine in tags.values() if mine != CONFLICT for values in theirs.values()):
                    tags.update(dict.fromkeys(tags, CONFLICT))
        for key, tags in given.items():
            if key in found and _zeros(tags) and _figure(found[key][1]):
                continue
            found[key] = (filing, tags)
            for concept, value in tags.items():
                if concept in PART_OF.values() and _figure({concept: value}):
                    whole[key] = (value, filing)
    figures: dict[str, dict[str, str]] = {}
    sources: dict[str, dict[str, str]] = {}
    notes: dict[str, dict[str, dict[str, str]]] = {}
    for (year, figure), (filing, tags) in sorted(found.items()):
        for concept, value in sorted(tags.items()):
            figures.setdefault(str(year), {})[concept] = value
            sources.setdefault(str(year), {})[concept] = filing
            total = PART_OF.get(concept)
            if total and total not in tags and (year, figure) in whole and value != CONFLICT:
                amount, report = whole[year, figure]
                if not same_value(Decimal(value), Decimal(amount)):
                    notes.setdefault(str(year), {})[figure] = {
                        "reason": PART_ONLY, "read": value, "total": amount, "report": report}
    for (year, figure), end in sorted(elsewhere.items()):
        if (year, figure) not in found:
            notes.setdefault(str(year), {})[figure] = {"reason": OTHER_CLOSE, "end": end.isoformat()}
    return Tagged(figures, sources, notes)


def only_rounding(disagreement: Mapping[str, Any], currency: str, charted: Collection[str]) -> bool:
    """Is this difference of twins one that makes no figure a conflict: a tag of a bank that no line of the
    chart reads, whose values are roundings of one?"""
    prefix, _, concept = disagreement["concept"].partition(":")
    if (prefix != "ifrs-full" or concept not in CONCEPTS or disagreement["concept"] in charted
            or disagreement["unit"] != currency):
        return False
    return _one({Decimal(v) for values in disagreement["values"].values() for v in values}) != CONFLICT


def sentences(read: Tagged) -> list[str]:
    """What the fetch says of the notes of ``read``."""
    out = []
    for year, notes in read.notes.items():
        for figure, note in notes.items():
            if note["reason"] == PART_ONLY:
                out.append(f"fiscal year {year}, {figure}: the newest report gives only a part, "
                           f"{note['read']} (at amortised cost); filing {note['report']} gave "
                           f"{note['total']} in total")
            else:
                out.append(f"fiscal year {year}, {figure}: tagged to {note['end']}, another day than the "
                           "balance sheet's: not read")
    return out
