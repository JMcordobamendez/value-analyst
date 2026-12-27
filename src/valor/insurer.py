"""What an insurer needs from its filings that the chart does not hold (spec of insurers, B and F).

Nothing here is asked for any other company: an ordinary company reads as it did, byte for byte."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from decimal import Decimal

from valor.esef.report import EsefReport, fiscal_year_label
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

FIRST_IFRS17_FILING = 2023  # a filing of an earlier fiscal year is on IFRS 4
FIRST_COMPARABLE_YEAR = 2022  # the first year the new standard gives (spec F)

REVENUE = "ifrs-full:InsuranceRevenue"
EXPENSES = "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued"
RESULT = "ifrs-full:InsuranceServiceResult"
REINSURANCE = "ifrs-full:IncomeExpensesFromReinsuranceContractsHeldOtherThanFinanceIncomeExpenses"
LIABILITIES = "ifrs-full:InsuranceContractsThatAreLiabilities"
ISSUED_LIABILITIES = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"
ASSETS = "ifrs-full:InsuranceContractsThatAreAssets"
ISSUED_ASSETS = "ifrs-full:InsuranceContractsIssuedThatAreAssets"
REINSURANCE_ASSETS = "ifrs-full:ReinsuranceContractsHeldThatAreAssets"
HELD_FOR_SALE = "ifrs-full:LiabilitiesIncludedInDisposalGroupsClassifiedAsHeldForSale"
# what is in there is not on the balance lines: the intangibles of a business for sale are not subtracted
ASSETS_HELD_FOR_SALE = "ifrs-full:NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSale"
OLD_PREMIUMS = "ifrs-full:NetEarnedPremium"
OLD_PROVISIONS = "ifrs-full:LiabilitiesArisingFromInsuranceContracts"
FLOWS = (REVENUE, EXPENSES, RESULT, REINSURANCE, OLD_PREMIUMS)
INSTANTS = (LIABILITIES, ISSUED_LIABILITIES, ASSETS, ISSUED_ASSETS, REINSURANCE_ASSETS, HELD_FOR_SALE,
            ASSETS_HELD_FOR_SALE, OLD_PROVISIONS)
# The lines that do not break with IFRS 17: an old filing still gives them for 2022 (spec F).
UNBROKEN = ("ifrs-full:DividendsPaid", "ifrs-full:DividendsPaidClassifiedAsFinancingActivities",
            "ifrs-full:DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities")


def clean(reports: Sequence[EsefReport]) -> list[RawFact]:
    """The facts of the reports (oldest first) with the two rules of the spec, F: nothing an IFRS 4 filing
    says of 2022 or later stays but the lines that do not break, and nothing an IFRS 17 filing says of
    2021 or earlier (its balances of 1 January 2022) is read as a figure of 2021."""
    out: list[RawFact] = []
    for report in reports:
        old = report.fiscal_year < FIRST_IFRS17_FILING
        for f in report.facts:
            comparable = fiscal_year_label(f.end) >= FIRST_COMPARABLE_YEAR
            if comparable != old or (old and f.concept in UNBROKEN):
                out.append(f)
    return out


def rounding_unit(values: Iterable[Decimal]) -> Decimal:
    """The unit the filing rounds to, read from the figures: the finest power of ten any of them needs,
    a million at most. A raw fact keeps no ``decimals``."""
    places = [6]
    places += [v.normalize().as_tuple().exponent for v in values if v]
    return Decimal(10) ** max(0, min(places))


def one_value(values: set[Decimal]) -> Decimal | None:
    """The one figure the values of a concept in one report say, the finest of them, or ``None`` when two
    differ by more than half of the last digit of the rounder one. A raw fact keeps no ``decimals``, so the
    last digit is read from the figure, and only as thousands or more, what reports round to: below that,
    and for a zero, two values agree only when they are the same."""
    steps = {v: unit if v and (unit := rounding_unit((v,))) >= 1000 else Decimal(0) for v in values}
    best = min(values, key=lambda v: (steps[v], v))
    return best if all(abs(v - best) <= steps[v] / 2 for v in values) else None


def fit_liabilities(facts: Sequence[RawFact]) -> list[RawFact]:
    """``Liabilities`` left out where it is not equity and liabilities less equity: Alm. Brand tags under it
    what it prints as "Payables" (4,469 of 22,032). ``derive`` then reads the total by the identity. A
    balance with two figures of one of the three is left as it is: the conflict has to be seen."""
    balance: dict[tuple, dict[str, set[Decimal]]] = {}
    for f in facts:
        if f.start is None and f.concept in ("ifrs-full:EquityAndLiabilities", "ifrs-full:Equity",
                                             "ifrs-full:Liabilities"):
            found = balance.setdefault((f.accession, f.end, f.unit), {})
            found.setdefault(f.concept.split(":")[1], set()).add(f.value)
    wrong = set()
    for key, found in balance.items():
        one = {name: one_value(values) for name, values in found.items()}
        if len(one) == 3 and None not in one.values():
            gap = one["EquityAndLiabilities"] - one["Equity"] - one["Liabilities"]
            if abs(gap) > 3 * rounding_unit(one.values()):
                wrong.add(key)
    return [f for f in facts if not (f.concept == "ifrs-full:Liabilities"
                                     and (f.accession, f.end, f.unit) in wrong)]


def tagged(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str | None]]:
    """Fiscal year -> {concept: value}: the latest close of the year and, at the same date, the newest
    filing, so a restated comparative stands. ``None`` where that filing gives two different figures
    (``one_value``): a figure in conflict is absent."""
    found: dict[tuple[str, str], dict[tuple, set[Decimal]]] = {}
    for f in facts:
        flow = f.concept in FLOWS and is_annual_duration(f.start, f.end)
        if f.unit != currency or not (flow or (f.concept in INSTANTS and f.start is None)):
            continue
        key = (str(fiscal_year_label(f.end)), f.concept)
        found.setdefault(key, {}).setdefault((f.end, f.filed, f.accession), set()).add(f.value)
    out: dict[str, dict[str, str | None]] = {}
    for (year, concept), filings in sorted(found.items()):
        value = one_value(filings[max(filings)])
        out.setdefault(year, {})[concept] = None if value is None else str(value)
    return out


def underwriting(revenue: Decimal, expenses: Decimal, result: Decimal,
                 reinsurance: Decimal) -> tuple[Decimal, bool] | None:
    """(the underwriting result after reinsurance, whether the printed service result is before it), or
    ``None`` when neither identity holds within one unit of rounding per term (spec B)."""
    tolerance = 4 * rounding_unit((revenue, expenses, result, reinsurance))
    before = abs(revenue - expenses - result)
    after = abs(revenue - expenses + reinsurance - result)
    if min(before, after) > tolerance:
        return None
    return (result + reinsurance, True) if before <= after else (result, False)


# The three definitions of a combined ratio the report tries (spec B, «Checks»).
NET, COSTS, GROSS = "neto en los dos lados", "reaseguro solo en los costes", "bruto"


def combined_formulas(t: Decimal, base: Decimal, expense: Decimal | None,
                      result: Decimal | None) -> dict[str, Decimal]:
    """The ratio each definition gives: ``t`` the underwriting result (less the non-attributable expenses
    when they are in), ``base`` the denominator, ``expense`` the premiums ceded, ``result`` the
    reinsurance result. A definition with a term missing, or with a denominator of zero or less, is left
    out."""
    if base <= 0:
        return {}
    out = {COSTS: 1 - t / base}
    if expense is not None and base > expense:
        out[NET] = 1 - t / (base - expense)
    if result is not None:
        out[GROSS] = 1 - (t - result) / base
    return out


def reproduces(ratio: Decimal, printed: str, formulas: dict[str, Decimal]) -> list[str]:
    """The definitions that give ``ratio`` within half a unit of the last digit printed (``printed`` is the
    percentage as typed)."""
    text = printed.strip().rstrip("%").strip().replace(",", ".")
    decimals = len(text.split(".")[1]) if "." in text else 0
    half = Decimal(5) / Decimal(10) ** (decimals + 3)
    return [name for name, value in formulas.items() if abs(value - ratio) <= half]
