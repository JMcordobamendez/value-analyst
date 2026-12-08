"""Facts a filing tags with a standard concept that no chart line reads and whose name says they may be
an adjustment of the normalised FCF (Plan 9, A1): an impairment, a disposal result or a discontinued
operation the engine does not subtract. A hint by name, never a measure: it only judges a figure."""

from __future__ import annotations

from collections import defaultdict

from valor.chart import Chart, Mapping
from valor.periods import YearLabels, is_annual_duration, is_annual_form
from valor.sec.facts import RawFact, is_standard_concept

# Never a candidate (Part B of the spec): bundles of D&A or restructuring, the impairment of the
# investees and of the financial investments, the write-downs of the business, the factoring cost.
NEVER_NAMES = frozenset({
    "RestructuringCostsAndAssetImpairmentCharges", "RestructuringSettlementAndImpairmentProvisions",
    "EquityMethodInvestmentOtherThanTemporaryImpairment", "InventoryWriteDown",
    "EquitySecuritiesWithoutReadilyDeterminableFairValueImpairmentLossAnnualAmount",
    "GainLossOnSaleOfAccountsReceivable"})
NEVER_WORDS = ("Inventory", "Inventories", "Receivable", "CreditLoss", "FinancialInstrument",
               "FinancialAsset", "Restructuring", "EquityMethod", "EquitySecurities",
               "DepreciationAndAmortisation", "DepreciationAmortisation", "DepreciationAndAmortization",
               "PerShare", "PerBasic", "PerDiluted",  # a per-share figure is never an amount of the year
               "CashProvidedBy", "CashFlows", "OperatingActivities", "InvestingActivities",
               "FinancingActivities")  # the cash flows of the discontinued operations are not a result
INVESTMENT_WORDS = ("Investment", "Business", "Securities", "Subsidiar")


def term_of(name: str) -> str | None:
    """The term of the sum a concept name may belong to, or ``None`` when it is not a hint."""
    if name in NEVER_NAMES or any(word in name for word in NEVER_WORDS):
        return None
    if "Impairment" in name:
        return "impairment"
    if "Discontinued" in name and "NotDiscontinued" not in name:
        return "discontinued"
    if "Disposal" in name or ("Sale" in name and ("GainLoss" in name or "GainsLosses" in name)):
        return "disposal_investments" if any(w in name for w in INVESTMENT_WORDS) else "disposal_assets"
    return None


def possible_adjustments(raw: list[RawFact], chart: Chart, mapping: Mapping,
                         labels: YearLabels) -> dict[str, list[dict[str, str]]]:
    """Fiscal year -> the concepts of its annual filings that may hide an adjustment the mapping leaves in."""
    read = {c.concept for line in chart.ids() for c in mapping.for_line(line)}
    gates = {gate for line in chart.ids() for c in mapping.for_line(line) for gate in c.unless_tagged}
    found: dict[int, set[tuple[str, str]]] = defaultdict(set)
    for f in raw:
        if not is_standard_concept(f.concept) or not is_annual_form(f.form):
            continue
        if f.start is None or not is_annual_duration(f.start, f.end) or f.value == 0:
            continue
        if f.concept in read or f.concept in gates:
            continue
        name = f.concept.split(":", 1)[1]
        term = term_of(name)
        if term is not None:
            found[labels.label(f.end)[0]].add((term, name))
    return {str(year): [{"concept": name, "term": term} for term, name in sorted(entries)]
            for year, entries in sorted(found.items())}
