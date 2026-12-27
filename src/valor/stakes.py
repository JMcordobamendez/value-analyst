"""When a balance sheet is mostly stakes (spec of the sum of the parts, A): the candidate ``holding``, and the
balance lines no chart line holds, which the sum of the parts needs. A candidate, never a kind: a person
answers it."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from decimal import Decimal

from valor.esef.report import fiscal_year_label
from valor.sec.facts import RawFact

HOLDING = "holding"
STAKE_SHARE = Decimal("0.5")  # of total assets
EQUITY_METHOD = "ifrs-full:InvestmentAccountedForUsingEquityMethod"
OCI_EQUITY = ("ifrs-full:FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOther"
              "ComprehensiveIncome")
# the two overlap (one is the noncurrent part, the other the mandatory part of the same category)
FVTPL = ("ifrs-full:NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss",
         "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue")
STAKES = (EQUITY_METHOD, OCI_EQUITY, *FVTPL)
INVESTMENT_PROPERTY = "ifrs-full:InvestmentProperty"
FINANCIAL_NONCURRENT = ("ifrs-full:NoncurrentFinancialAssets", "ifrs-full:OtherNoncurrentFinancialAssets")
TOTAL_FINANCIAL = FINANCIAL_NONCURRENT[0]
# every line that can hold a part, raw: ``financial_line`` puts them together without counting one twice
BALANCE_SIGNS = (INVESTMENT_PROPERTY, *FINANCIAL_NONCURRENT, OCI_EQUITY, *FVTPL)


def stakes_of(balance: Mapping[str, Decimal]) -> Decimal:
    """The largest sum of the stake tags in which nothing is counted twice."""
    zero = Decimal(0)
    return (balance.get(EQUITY_METHOD, zero) + balance.get(OCI_EQUITY, zero)
            + max(balance.get(concept, zero) for concept in FVTPL))


def financial_line(signs: Mapping[str, str]) -> Decimal | None:
    """What the balance sheet holds in financial assets that can be a part; ``None`` when no tag says. The
    total of the non-current ones already holds the stakes at fair value, so the larger of the two counts;
    "other" non-current financial assets are what is left beside them, so the two are added."""
    fair = [Decimal(signs[c]) for c in FVTPL if c in signs]
    held = [*([Decimal(signs[OCI_EQUITY])] if OCI_EQUITY in signs else []), *([max(fair)] if fair else [])]
    if TOTAL_FINANCIAL in signs:
        return max(Decimal(signs[TOTAL_FINANCIAL]), sum(held, Decimal(0)))
    held += [Decimal(signs[c]) for c in FINANCIAL_NONCURRENT[1:] if c in signs]
    return sum(held, Decimal(0)) if held else None


def balance_signs(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str]]:
    """Fiscal year -> {concept: value} of ``BALANCE_SIGNS`` at the close, zeros left out; the latest close of
    the year wins, and at the same date the newest report."""
    figures: dict[tuple[str, str], Decimal] = {}
    for f in sorted(facts, key=lambda f: (f.end, f.filed)):
        if f.concept in BALANCE_SIGNS and f.unit == currency and f.start is None:
            figures[str(fiscal_year_label(f.end)), f.concept] = f.value
    out: dict[str, dict[str, str]] = {}
    for (year, concept), value in sorted(figures.items()):
        if value != 0:
            out.setdefault(year, {})[concept] = str(value)
    return out
