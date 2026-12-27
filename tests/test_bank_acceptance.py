"""The other two banks of the spec's acceptance, ING and Unicaja 2025, with the tolerance it sets: 0.1 points
on a ratio, 1 basis point on the cost of risk. Figures from the groups' annual accounts (page = page of the
document: ING's annual report, Unicaja's printed register file). Public figures; no PDF is stored."""

from __future__ import annotations

from decimal import Decimal as D

import pytest
from bank_support import BANK, record
from metric_support import facts_of
from realestate_support import printed

from valor.calc import Grid
from valor.metrics import bank

YEARS = [2024, 2025]
PAIR = (2024, 2025)


def money(measure, pair, scale, **qualifiers):
    """One record per year; ``pair`` in millions (``scale`` 1000) or thousands (``scale`` 1)."""
    return [record(measure, year, thousands=int(D(str(value)) * scale), **qualifiers)
            for year, value in zip(PAIR, pair, strict=True) if value is not None]


def grid(lines, tags, entries, scale):
    chart = {name: [D(str(v)) * scale * 1000 for v in values] for name, values in lines.items()}
    raw = {str(year): {concept: str(D(str(values[i])) * scale * 1000) for concept, values in tags.items()}
           for i, year in enumerate(YEARS)}
    return Grid(facts_of(chart, years=YEARS), (), kind=BANK, printed=printed(*entries), raw=raw)


def ing():
    """Millions. AT1 are liabilities (no hybrid inside equity). No gross profit, administrative expense or
    impairment among the three tags: they are read on p. 28 and 219."""
    base = {"base": "all_exposures"}
    lines = {"total_assets": (1_020_545, 1_054_405),        # p. 218
             "other_intangibles": (1_334, 1_510),           # p. 218, the total with goodwill
             "total_equity": (51_309, 50_953),              # p. 218, 50,314 + 995 and 49,698 + 1,255
             "minorities_bs": (995, 1_255),
             "net_profit_attrib": (6_392, 6_327)}           # p. 219
    tags = {"InterestRevenueExpense": (15_023, 14_681), "DepositsFromCustomers": (691_661, 721_367)}
    entries = [*money("customer_loans", (680_233, 721_705), 1000),
               *money("gross_income", (22_615, 23_035), 1000),
               *money("operating_costs", (12_121, 12_583), 1000),        # p. 28, levies inside
               *money("loan_impairment", (1_194, 1_304), 1000),
               *money("cet1_capital", (45_260, 44_567), 1000, rules="full"),
               *money("risk_weighted_assets", (333_708, 340_739), 1000, rules="full"),
               *money("bonds_book", (50_273, 53_867), 1000),             # p. 290
               *money("bonds_fair_value", (48_303, 52_796), 1000),
               *money("dividends_paid", (None, 3_691), 1000),            # p. 221
               *money("share_repurchases", (None, 3_705), 1000),
               *money("bad_loans", (13_742, 13_590), 1000, **base),      # p. 182
               *money("bad_loan_base", (1_048_574, 1_135_409), 1000, **base),
               record("bad_loan_ratio", 2025, percent="1.2", **base),
               record("cet1_requirement", 2025, percent="11.03"),        # p. 150
               record("lcr", 2025, percent="140", average="twelve_months"),  # p. 203
               record("shares_outstanding", 2024, shares=3_096_291_000),  # p. 257, issued less treasury
               record("shares_outstanding", 2025, shares=2_902_443_000)]
    entries += [record(m, y, absent=True) for m in ("hybrid_capital", "hybrid_coupon") for y in PAIR]
    entries += [record("regulatory_charges", 2024, parts=[("882,000", "in_costs")]),
                record("regulatory_charges", 2025, parts=[("866,000", "in_costs")])]
    return grid(lines, tags, entries, 1000)


def unicaja():
    """Thousands. AT1 inside equity; levies inside gross income (p. 250), in the tax (p. 199) and one with no
    line: the tax on deposits, printed only in a table of taxes paid (p. 559)."""
    base = {"base": "loans_and_guarantees"}
    lines = {"total_assets": (97_365_429, 98_427_639),      # p. 18
             "other_intangibles": (88_838, 104_874),        # p. 18, goodwill included
             "total_equity": (6_740_148, 7_090_804),        # p. 20
             "minorities_bs": (436, 17_394),
             "net_profit_attrib": (573_334, 632_356)}       # p. 21
    tags = {"InterestRevenueExpense": (1_538_082, 1_494_845), "GrossProfit": (2_040_861, 2_094_673),
            "AdministrativeExpense": (818_687, 861_792),
            "DepreciationAndAmortisationExpense": (86_850, 92_209),
            "ImpairmentLossOnFinancialAssets": (110_700, 124_300),
            "DepositsFromCustomers": (75_528_522, 75_430_361)}
    entries = [*money("customer_loans", (47_645_000, 48_278_000), 1),     # p. 344
               *money("bad_loans", (1_292_000, 1_033_000), 1, **base),
               *money("bad_loan_base", (47_645_000, 48_278_000), 1, **base),
               *money("hybrid_capital", (547_360, 547_360), 1),           # p. 20
               *money("hybrid_coupon", (None, 31_225), 1),                # p. 112 and 196: both issues
               *money("cet1_capital", (4_373_610, 4_754_390), 1, rules="full"),
               *money("risk_weighted_assets", (28_894_000, 29_647_000), 1, rules="full"),
               *money("dividends_paid", (286_157, 358_477), 1),           # p. 111
               record("shares_outstanding", 2024, shares=2_569_276_701),  # p. 193 and 196, issued less
               record("shares_outstanding", 2025, shares=2_568_884_506),  # treasury
               record("cet1_requirement", 2025, percent="8.73"),          # p. 45
               record("lcr", 2025, percent="301", average="closing"),     # p. 317
               record("share_repurchases", 2025, absent=True),
               record("regulatory_charges", 2024,
                      parts=[("410", "in_income"), ("88,251", "in_income"), ("21,352", "unknown")]),
               record("regulatory_charges", 2025,
                      parts=[("524", "in_income"), ("20,339", "in_tax"), ("22,716", "unknown")])]
    return grid(lines, tags, entries, 1)


# name: (value, tolerance); a ratio as a fraction, a leverage in times
EXPECTED = {
    ing: {"rote": ("0.130", "0.001"), "return_on_assets": ("0.0061", "0.001"),
          "asset_leverage": ("21.4", "0.1"), "net_interest_on_assets": ("0.0142", "0.001"),
          "cost_of_risk": ("0.0019", "0.0001"), "loans_to_deposits": ("1.00", "0.005"),
          "tbv_growth_with_dividends": ("0.130", "0.001"), "payout": ("1.17", "0.005")},
    unicaja: {"rote": ("0.096", "0.001"), "return_on_assets": ("0.0061", "0.001"),
              "asset_leverage": ("15.6", "0.1"), "net_interest_on_assets": ("0.0153", "0.001"),
              "cost_of_risk": ("0.0026", "0.0001"), "loans_to_deposits": ("0.64", "0.005"),
              "tbv_growth_with_dividends": ("0.111", "0.001"), "payout": ("0.60", "0.005")},
}


@pytest.mark.parametrize(("make", "name"), [(m, n) for m, names in EXPECTED.items() for n in names],
                         ids=lambda x: getattr(x, "__name__", x))
def test_the_figures_of_the_acceptance_case(make, name):
    value, tolerance = EXPECTED[make][name]
    got = bank.SERIES[name](make(), 2025)
    assert got.value is not None and abs(got.value - D(value)) <= D(tolerance), got
