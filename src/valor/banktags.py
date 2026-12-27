"""The tagged figures of a bank that no line of the chart holds (spec of banks, B «Tagged»), as the fetch
keeps them in ``company.detail["bank"]``: year -> concept -> figure, with the filing of each in
``detail["bank_reports"]``, by which the cuts tell its standard. A closed list, so that no other
company's accounts change."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from datetime import date
from decimal import Decimal

from valor.esef.report import fiscal_year_label
from valor.numbers import same_value, unit_of
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

CONFLICT = "conflict"  # one filing gives two figures: it counts as none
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
Tagged = tuple[dict[str, dict[str, str]], dict[str, dict[str, str]]]


def _one(values: set[Decimal | str]) -> str:
    """The figure that one report gives, said once or rounded in several ways: as in the lines of the
    accounts, the finest stays, and a difference beyond the rounding of the coarser one is a conflict."""
    if CONFLICT in values:
        return CONFLICT
    numbers = sorted(v for v in values if isinstance(v, Decimal))
    finest = min(numbers, key=unit_of)
    return str(finest) if all(same_value(v, finest) for v in numbers) else CONFLICT


def tagged(reports: Iterable[Sequence[RawFact]], currency: str,
           disputed: Collection[tuple[str, str, str | None, str]] = ()) -> Tagged:
    """``(figures, the filing each one comes from)``, both year -> concept. ``reports`` are the facts of
    each filing, oldest first. A filing that gives a figure of ``TAGS`` for a year, under whichever of its
    tags, replaces what an earlier filing gave under any of them, unless its latest date is before theirs: a
    balance of the middle of a year never takes the place of its close. Within a filing only the tags at its
    latest date count. Zeros are kept: a discontinued result of zero is an answer. ``disputed`` are the
    figures a twin of a filing gives with another value, as ``(filing, concept, start, end)`` with the dates
    written: a conflict too."""
    disputed = frozenset(disputed)
    found: dict[tuple[int, str], tuple[date, str, dict[str, str]]] = {}
    for facts in reports:
        here: dict[tuple[int, str], dict[date, set[Decimal | str]]] = {}
        filing = ""
        for f in facts:
            prefix, _, concept = f.concept.partition(":")
            if (prefix == "ifrs-full" and concept in CONCEPTS and f.unit == currency
                    and (f.start is None or is_annual_duration(f.start, f.end))):
                filing = f.accession
                key = (f.accession, f.concept, f.start and f.start.isoformat(), f.end.isoformat())
                here.setdefault((fiscal_year_label(f.end), concept), {}).setdefault(f.end, set()).add(
                    CONFLICT if key in disputed else f.value)
        given: dict[tuple[int, str], dict[str, tuple[date, str]]] = {}
        for (year, concept), by_end in here.items():
            end = max(by_end)
            given.setdefault((year, FIGURE[concept]), {})[concept] = (end, _one(by_end[end]))
        for key, tags in given.items():
            end = max(day for day, _ in tags.values())
            if key not in found or end >= found[key][0]:
                found[key] = (end, filing, {c: value for c, (day, value) in tags.items() if day == end})
    figures: dict[str, dict[str, str]] = {}
    sources: dict[str, dict[str, str]] = {}
    for (year, _), (_, filing, tags) in sorted(found.items()):
        for concept, value in sorted(tags.items()):
            figures.setdefault(str(year), {})[concept] = value
            sources.setdefault(str(year), {})[concept] = filing
    return figures, sources
