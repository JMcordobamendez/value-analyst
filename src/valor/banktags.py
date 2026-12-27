"""The tagged figures of a bank that no line of the chart holds (spec of banks, B «Tagged»), as the fetch
keeps them in ``company.detail["bank"]``: year -> concept -> figure. A closed list, so that no other
company's accounts change."""

from __future__ import annotations

from collections.abc import Collection, Iterable, Sequence
from datetime import date
from decimal import Decimal

from valor.esef.report import fiscal_year_label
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
    "depreciation": ("DepreciationAndAmortisationExpense", "AmortisationExpense"),
    "loan_impairment": IMPAIRMENT,
    "loans": ("LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost"),
    "deposits": ("DepositsFromCustomers", "DepositsFromCustomersAtAmortisedCost"),
    "insurance_liabilities": INSURANCE,
    "held_for_sale": (HELD_FOR_SALE,),
    "discontinued": ("ProfitLossFromDiscontinuedOperations",),
}
CONCEPTS = frozenset(c for concepts in TAGS.values() for c in concepts)


def tagged(reports: Iterable[Sequence[RawFact]], currency: str,
           disputed: Collection[tuple[str, str, str | None, str]] = ()) -> dict[str, dict[str, str]]:
    """``reports`` are the facts of each filing, oldest first. For a year and a concept the newest filing that
    gives it wins, at its latest close; two different values in that filing are ``conflict``. Zeros are kept:
    a discontinued result of zero is an answer. ``disputed`` are the figures a twin of a filing gives with
    another value, as ``(filing, concept, start, end)`` with the dates written: a conflict too."""
    disputed = frozenset(disputed)
    found: dict[tuple[int, str], str] = {}
    for facts in reports:
        here: dict[tuple[int, str], dict[date, set[Decimal | str]]] = {}
        for f in facts:
            prefix, _, concept = f.concept.partition(":")
            if (prefix == "ifrs-full" and concept in CONCEPTS and f.unit == currency
                    and (f.start is None or is_annual_duration(f.start, f.end))):
                key = (f.accession, f.concept, f.start and f.start.isoformat(), f.end.isoformat())
                here.setdefault((fiscal_year_label(f.end), concept), {}).setdefault(f.end, set()).add(
                    CONFLICT if key in disputed else f.value)
        for key, by_end in here.items():
            values = by_end[max(by_end)]
            found[key] = str(values.pop()) if len(values) == 1 else CONFLICT
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(found.items()):
        out.setdefault(str(year), {})[concept] = value
    return out
