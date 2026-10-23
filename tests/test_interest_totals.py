"""The two totals of finance costs (InterestExpenseNonoperating, InterestAndDebtExpense), read from
the raw facts through the mapping and the normaliser, as a real filer would reach the metrics.

They are judgement candidates of ``interest_expense_debt``. Besides the interest cover (``✓J``), they
count as evidence that the filer pays interest on debt: an untagged debt line is then a gap, never
an assumed zero (a total that may hold debt interest cannot rule debt out; saying "no lo sé" beats
a ``✓J`` zero). The cost, accepted on purpose: a debt-free filer whose total holds other finance
costs shows a gap for its net debt instead of a zero."""

import pytest
from rawfacts import flow, run

from valor.calc import Grid
from valor.metrics.blocks import financial_debt, net_debt
from valor.metrics.graham import _long_term_debt
from valor.metrics.ratios import interest_cover

TOTALS = ["InterestExpenseNonoperating", "InterestAndDebtExpense"]
NOT_DEBT = "missing_input:{}@2021(not_tagged_but_interest_expense_reported)"


def world(concept):
    raw = [flow("OperatingIncomeLoss", 2021, 100), flow("OperatingIncomeLoss", 2020, 90),
           flow(concept, 2021, 4), flow(concept, 2020, 3)]
    return Grid(run(raw).facts)


@pytest.mark.parametrize("concept", TOTALS)
def test_a_filer_that_tags_only_a_total_of_finance_costs_gets_a_covered_interest_with_the_mark(concept):
    cover = interest_cover(world(concept), 2021)
    assert cover.value == 25 and cover.mark == "✓J"  # 100 / 4, and the mark says it is a total


def test_a_filer_that_tags_interest_expense_itself_keeps_a_plain_cover():
    cover = interest_cover(world("InterestExpense"), 2021)
    assert cover.value == 25 and cover.mark == "✓"


@pytest.mark.parametrize("concept", TOTALS + ["InterestExpense"])
def test_untagged_debt_with_only_that_interest_reported_is_a_gap_not_an_assumed_zero(concept):
    g = world(concept)
    debt = financial_debt(g, 2021)
    assert debt.value is None and debt.reason == NOT_DEBT.format("st_debt+lt_debt")
    assert net_debt(g, 2021).value is None
    long_term = _long_term_debt(g, 2021)  # the Graham liquidity test reads the same evidence
    assert long_term.value is None and long_term.reason == NOT_DEBT.format("lt_debt")
