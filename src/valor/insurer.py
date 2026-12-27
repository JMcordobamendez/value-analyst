"""What an insurer needs from its filings that the chart does not hold (spec of insurers, B and F).

Nothing here is asked for any other company: an ordinary company reads as it did, byte for byte."""

from __future__ import annotations

from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal
from itertools import product

from valor.esef.report import EsefReport, fiscal_year_label
from valor.periods import is_annual_duration
from valor.sec.facts import RawFact

IFRS17_FROM = date(2023, 1, 1)  # a fiscal year that began before this day is reported under IFRS 4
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
# the line each half of a report is known by: what an account brings, and what a balance sheet does
MAIN_FLOWS = (REVENUE, OLD_PREMIUMS)
MAIN_BALANCES = (LIABILITIES, ISSUED_LIABILITIES, OLD_PROVISIONS)
# The lines that do not break with IFRS 17: an old filing still gives them for 2022 (spec F).
UNBROKEN = ("ifrs-full:DividendsPaid", "ifrs-full:DividendsPaidClassifiedAsFinancingActivities",
            "ifrs-full:DividendsPaidToEquityHoldersOfParentClassifiedAsFinancingActivities")


def _on_ifrs4(report: EsefReport) -> bool:
    """Did the year of the report begin before IFRS 17? Most of its annual figures say when it began (one
    that starts a day early does not; between two starts as frequent, the later one); with none, it is
    taken to have lasted twelve months."""
    starts = Counter(f.start for f in report.facts
                     if f.end == report.fiscal_end and is_annual_duration(f.start, f.end))
    began = max(starts, key=lambda day: (starts[day], day), default=report.fiscal_end - timedelta(days=364))
    return began < IFRS17_FROM


def none_in_ifrs17(reports: Sequence[EsefReport]) -> bool:
    """Is every report one of a year that began before IFRS 17?"""
    return all(_on_ifrs4(report) for report in reports)


def clean(reports: Sequence[EsefReport]) -> list[RawFact]:
    """The facts of the reports (oldest first) with the two rules of the spec, F: nothing an IFRS 4 filing
    says of 2022 or later stays but the lines that do not break, and nothing an IFRS 17 filing says of
    2021 or earlier (its balances of 1 January 2022) is read as a figure of 2021."""
    out: list[RawFact] = []
    for report in reports:
        old = _on_ifrs4(report)
        kept = [f for f in report.facts
                if (fiscal_year_label(f.end) >= FIRST_COMPARABLE_YEAR) != old
                or (old and f.concept in UNBROKEN)]
        # A report is labelled by the latest year it has flows of: one whose own year was cut would give its
        # label to the year before (``periods.build_year_labels``), so it takes the label of what is left.
        latest = max((f.end for f in kept if is_annual_duration(f.start, f.end)), default=None)
        if latest is not None and latest != report.fiscal_end:
            kept = [replace(f, fy=fiscal_year_label(latest)) for f in kept]
        out += kept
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
    """``Liabilities`` left out where no value of it is equity and liabilities less equity, whichever value of
    these two is taken: Alm. Brand tags under it what it prints as "Payables" (4,469 of 22,032). ``derive``
    then reads the total by the identity. A conflict with a value that fits is left to be seen."""
    balance: dict[tuple, dict[str, set[Decimal]]] = {}
    for f in facts:
        if f.start is None and f.concept in ("ifrs-full:EquityAndLiabilities", "ifrs-full:Equity",
                                             "ifrs-full:Liabilities"):
            found = balance.setdefault((f.accession, f.end, f.unit), {})
            found.setdefault(f.concept.split(":")[1], set()).add(f.value)
    wrong = set()
    for key, found in balance.items():
        if len(found) == 3 and not any(
                abs(whole - equity - liabilities) <= 3 * rounding_unit((whole, equity, liabilities))
                for whole, equity, liabilities in product(
                    found["EquityAndLiabilities"], found["Equity"], found["Liabilities"])):
            wrong.add(key)
    return [f for f in facts if not (f.concept == "ifrs-full:Liabilities"
                                     and (f.accession, f.end, f.unit) in wrong)]


def tagged(facts: Iterable[RawFact], currency: str) -> dict[str, dict[str, str | None]]:
    """Fiscal year -> {concept: value}. The flows of a year come from one report and its balances from one
    report: of each, the newest that brings its main line, so a restated comparative stands and a report
    that repeats a balance alone does not take the account with it (with no main line anywhere, the
    newest that gives any of them). What that report does not give is a gap: an older figure beside the
    restated ones would be another base. The latest close of the year is read, and ``None`` stands where
    the report gives two different figures (``one_value``)."""
    found: dict[str, dict[bool, dict[tuple, dict[str, dict[date, set[Decimal]]]]]] = {}
    for f in facts:
        flow = f.concept in FLOWS and is_annual_duration(f.start, f.end)
        if f.unit != currency or not (flow or (f.concept in INSTANTS and f.start is None)):
            continue
        reports = found.setdefault(str(fiscal_year_label(f.end)), {}).setdefault(flow, {})
        concepts = reports.setdefault((f.filed, f.accession), {})  # filed: the close of the report's year
        concepts.setdefault(f.concept, {}).setdefault(f.end, set()).add(f.value)
    out: dict[str, dict[str, str | None]] = {}
    for year, halves in sorted(found.items()):
        read: dict[str, dict[date, set[Decimal]]] = {}
        for is_flow, reports in halves.items():
            main = MAIN_FLOWS if is_flow else MAIN_BALANCES
            bringing = [key for key, concepts in reports.items() if any(c in concepts for c in main)]
            read.update(reports[max(bringing or reports)])
        for concept, closes in sorted(read.items()):
            value = one_value(closes[max(closes)])
            out.setdefault(year, {})[concept] = None if value is None else str(value)
    return out


def underwriting(revenue: Decimal, expenses: Decimal, result: Decimal, reinsurance: Decimal,
                 proof: Decimal | None = None) -> tuple[Decimal | None, bool] | None:
    """(the underwriting result after reinsurance, whether the printed service result is before it), or
    ``None`` when neither identity holds within one unit of rounding per term (spec B). Where the result is
    before reinsurance no identity has the reinsurance in it, so nothing tagged proves its sign: there is a
    figure after it only with ``proof``, or when there is none to add. ``proof`` is the reinsurance result
    with a sign that can be trusted, usually the record ``reinsurance_result`` typed from the page with its
    quotation; it wins over ``reinsurance`` when the two differ, and the caller says so in a note."""
    if proof is not None:
        reinsurance = proof
    tolerance = 4 * rounding_unit((revenue, expenses, result, reinsurance))
    before = abs(revenue - expenses - result)
    after = abs(revenue - expenses + reinsurance - result)
    if min(before, after) > tolerance:
        return None
    if before > after:
        return result, False
    proved = proof is not None or not reinsurance
    return (result + reinsurance if proved else None), True


# The three definitions of a combined ratio the report tries (spec B, «Checks»).
NET, COSTS, GROSS = "neto en los dos lados", "reaseguro solo en los costes", "bruto"


def combined_formulas(t: Decimal, base: Decimal, expense: Decimal | None,
                      result: Decimal | None, *, expense_proof: Decimal | None = None) -> dict[str, Decimal]:
    """The ratio each definition gives: ``t`` the underwriting result (less the non-attributable expenses
    when they are in), ``base`` the denominator, ``expense`` the premiums ceded, ``result`` the
    reinsurance result. A definition with a term missing, or with a denominator of zero or less, is left
    out. Negative premiums ceded have a sign nothing proves and give no net one, unless they are
    ``expense_proof``: the record ``reinsurance_expense`` typed from the page, which wins over ``expense``."""
    if expense_proof is not None:
        expense = expense_proof
    if base <= 0:
        return {}
    out = {COSTS: 1 - t / base}
    if expense is not None and (expense >= 0 or expense_proof is not None) and expense < base:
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
