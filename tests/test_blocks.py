from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, grid

from valor.chart import load_chart, load_us_gaap
from valor.latest import SYNTHETIC_YEAR, _balance
from valor.metrics.blocks import (
    capital_employed,
    debt_interest_reported,
    financial_debt,
    invested_capital,
    leases,
    liquid,
    net_debt,
    net_debt_with_noncurrent_securities,
    total_equity,
)
from valor.metrics.graham import _long_term_debt
from valor.model import Fact, Flag, Source, Status

Y = [2022, 2023]


def test_financial_debt_is_short_plus_long_term_loans_and_bonds():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 100 and debt.inputs == ("st_debt@2023", "lt_debt@2023")
    assert not debt.flags and not debt.notes


def test_neither_leases_nor_client_fund_obligations_are_financial_debt():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "lease_current": [5, 5],
              "lease_noncurrent": [15, 15], "client_funds_obligations": [900, 900]}, years=Y)
    assert financial_debt(g, 2023).value == 100


def test_a_debt_component_the_filer_does_not_tag_is_zero_with_a_judgement_and_a_note():
    g = grid({"st_debt": [None, None], "lt_debt": [80, 70]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 70 and Flag.JUDGEMENT in debt.flags
    assert debt.notes == ("assumed_zero:st_debt@2023",)


def test_the_long_term_component_the_filer_does_not_tag_is_zero_with_a_judgement_and_a_note():
    g = grid({"st_debt": [20, 30], "lt_debt": [None, None]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 30 and Flag.JUDGEMENT in debt.flags
    assert debt.notes == ("assumed_zero:lt_debt@2023",)


def test_no_debt_tagged_and_no_interest_expense_is_zero_debt_with_a_judgement():
    for interest in ({}, {"interest_expense_debt": [0, 0]}):
        g = grid({"revenue": [1, 1], **interest}, years=Y)
        debt = financial_debt(g, 2023)
        assert debt.value == 0 and Flag.JUDGEMENT in debt.flags, interest


def test_no_debt_tagged_but_interest_expense_reported_is_a_gap_not_a_zero():
    g = grid({"interest_expense_debt": [4, 5]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value is None and debt.status == Status.MISSING
    assert debt.reason == ("missing_input:st_debt+lt_debt@2023"
                           "(not_tagged_but_interest_expense_reported)")


def test_one_component_tagged_and_interest_reported_is_still_a_sum_with_a_judgement():
    g = grid({"st_debt": [5, 5], "lt_debt": [None, None], "interest_expense_debt": [400, 400]},
             years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 5 and Flag.JUDGEMENT in debt.flags


def test_an_interest_expense_that_is_unusable_is_not_taken_as_no_interest():
    g = grid({"revenue": [1, 1],
              "interest_expense_debt": [4, C(None, Status.CONFLICT, reason="conflict:concepts")]},
             years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value is None and debt.status == Status.MISSING
    assert debt.reason == ("missing_input:st_debt+lt_debt@2023"
                           "(not_tagged_but_interest_expense_reported)")


def test_a_debt_component_in_conflict_or_before_the_first_report_is_never_a_zero():
    g = grid({"st_debt": [20, C(None, Status.CONFLICT, reason="conflict:concepts")],
              "lt_debt": [80, 70]}, years=Y)
    assert financial_debt(g, 2023).reason == "missing_input:st_debt@2023(conflict:concepts)"
    short = grid({"st_debt": [None, 30], "lt_debt": [None, 70]}, years=Y, first=2023)
    assert financial_debt(short, 2022).reason == "insufficient_history:st_debt@2022"


def test_liquid_assets_are_cash_plus_the_classified_lines_never_the_noncurrent_securities():
    g = grid({"cash": [100, 100], "liquid_investments": [20, 20], "marketable_current": [30, 30],
              "marketable_noncurrent": [500, 500], "restricted_cash": [70, 70],
              "client_funds_assets": [800, 800]}, years=Y)
    assert liquid(g, 2023).value == 150


def test_a_liquid_line_the_filer_does_not_give_is_zero_with_a_note_and_no_flag():
    g = grid({"cash": [100, 100]}, years=Y)
    total = liquid(g, 2023)
    assert total.value == 100 and not total.flags
    assert total.notes == ("assumed_zero:liquid_investments@2023", "assumed_zero:marketable_current@2023")


def test_cash_itself_is_never_assumed():
    g = grid({"liquid_investments": [20, 20]}, years=Y)
    assert liquid(g, 2023).reason == "missing_input:cash@2023(not_tagged)"


def test_the_judgement_on_a_broad_label_reaches_the_liquid_total():
    g = grid({"cash": [100, 100], "marketable_current": [C(30, flags=(Flag.JUDGEMENT,))] * 2},
             years=Y)
    assert Flag.JUDGEMENT in liquid(g, 2023).flags


def test_net_debt_subtracts_the_same_liquid_total_and_a_negative_figure_is_net_cash():
    g = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "cash": [40, 60],
              "liquid_investments": [10, 30]}, years=Y)
    assert net_debt(g, 2023).value == 10  # 100 - (60 + 30)
    rich = grid({"st_debt": [20, 30], "lt_debt": [80, 70], "cash": [40, 200]}, years=Y)
    assert net_debt(rich, 2023).value == -100


def test_the_noncurrent_securities_variant_is_apart_from_the_headline_net_debt():
    g = grid({"st_debt": [0, 0], "lt_debt": [80, 70], "cash": [40, 60],
              "marketable_noncurrent": [5, 25]}, years=Y)
    assert net_debt(g, 2023).value == 10
    assert net_debt_with_noncurrent_securities(g, 2023).value == -15


def test_leases_are_the_current_plus_the_noncurrent_liability_and_zero_when_not_given():
    g = grid({"lease_current": [5, 6], "lease_noncurrent": [15, 14]}, years=Y)
    assert leases(g, 2023).value == 20
    assert leases(grid({"revenue": [1, 1]}, years=Y), 2023).value == 0


def test_leases_of_a_filer_that_gives_neither_lease_line_are_a_judged_zero_with_a_note():
    none = leases(grid({"revenue": [1, 1]}, years=Y), 2023)
    assert none.value == 0 and Flag.JUDGEMENT in none.flags
    assert none.notes == ("assumed_zero:lease_current@2023", "assumed_zero:lease_noncurrent@2023")
    one = leases(grid({"lease_current": [5, 5]}, years=Y), 2023)
    assert one.value == 5 and Flag.JUDGEMENT not in one.flags


def test_the_capital_employed_is_total_assets_less_current_liabilities():
    g = grid({"total_assets": [200, 220], "total_current_liabilities": [50, 60]}, years=Y)
    assert capital_employed(g, 2023).value == 160


def test_total_equity_is_the_tagged_one_or_the_attributable_plus_the_minorities():
    tagged = grid({"total_equity": [100, 110], "equity_attrib": [90, 99]}, years=Y)
    assert total_equity(tagged, 2023).value == 110
    derived = grid({"equity_attrib": [90, 99], "minorities_bs": [4, 5]}, years=Y)
    eq = total_equity(derived, 2023)
    assert eq.value == 104 and eq.notes == ("total_equity=equity_attrib+minorities_bs",)
    no_minorities = grid({"equity_attrib": [90, 99]}, years=Y)
    assert total_equity(no_minorities, 2023).value == 99
    assert total_equity(grid({"revenue": [1, 1]}, years=Y), 2023).value is None


def test_a_total_equity_in_conflict_is_a_gap_never_replaced_by_the_identity():
    g = grid({"total_equity": [100, C(None, Status.CONFLICT, reason="conflict:concepts")],
              "equity_attrib": [90, 99], "minorities_bs": [4, 5]}, years=Y)
    out = total_equity(g, 2023)
    assert out.value is None and out.status == Status.CONFLICT
    short = grid({"total_equity": [None, 110], "equity_attrib": [None, 99]}, years=Y, first=2023)
    assert total_equity(short, 2022).reason == "no_filing_for_year"


def test_the_liquid_lines_are_the_ones_the_chart_flags_as_liquid():
    flagged = [line.id for line in load_chart().lines if line.liquid]
    others = {"cash": [1, 1], **{line: [10, 10] for line in flagged}}
    assert liquid(grid(others, years=Y), 2023).value == 1 + 10 * len(flagged)


def test_invested_capital_is_equity_plus_debt_plus_temporary_equity_less_liquid_assets():
    g = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
              "cash": [50, 50], "liquid_investments": [30, 30], "temporary_equity": [20, 20],
              "lease_current": [5, 5], "lease_noncurrent": [15, 15]}, years=Y)
    assert invested_capital(g, 2023).value == 540  # 500 + 100 + 20 - 80
    assert invested_capital(g, 2023, with_leases=True).value == 560
    no_temporary = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
                         "cash": [50, 50]}, years=Y)
    assert invested_capital(no_temporary, 2023).value == 550  # an absent line counts as 0


def test_the_leases_variant_is_judged_when_the_filer_gives_neither_lease_line():
    g = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
              "cash": [50, 50]}, years=Y)
    assert Flag.JUDGEMENT in invested_capital(g, 2023, with_leases=True).flags
    assert Flag.JUDGEMENT not in invested_capital(g, 2023).flags
    one = grid({"total_equity": [400, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
                "cash": [50, 50], "lease_current": [5, 5]}, years=Y)
    assert Flag.JUDGEMENT not in invested_capital(one, 2023, with_leases=True).flags


def test_leases_already_inside_the_debt_are_not_added_a_second_time():
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    g = grid({"total_equity": [400, 500], "cash": [50, 50], "st_debt": [20, 30],
              "lt_debt": [80, inside], "lease_current": [5, 6], "lease_noncurrent": [15, 14]},
             years=Y)
    got = leases(g, 2023)
    assert got.value == 0 and Flag.JUDGEMENT in got.flags and got.notes == ("leases_inside_debt",)
    assert got.inputs == ("lease_current@2023", "lease_noncurrent@2023")
    # so the variant with leases is the headline one: 500 + (30 + 70) - 50
    assert invested_capital(g, 2023, with_leases=True).value == 550
    assert invested_capital(g, 2023).value == 550
    # the debt concept of THAT year decides: 2022 was tagged the usual way
    assert leases(g, 2022).value == 20 and not leases(g, 2022).flags
    # a filer that tags no lease line has nothing to leave out: the old judged zero, no new note
    bare = grid({"lt_debt": [80, inside]}, years=Y)
    nothing = leases(bare, 2023)
    assert nothing.value == 0 and "leases_inside_debt" not in nothing.notes
    assert nothing.notes == ("assumed_zero:lease_current@2023", "assumed_zero:lease_noncurrent@2023")


def test_one_lease_line_tagged_is_enough_to_know_the_leases_sit_inside_the_debt():
    inside = C(70, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    for lines in ({"lease_current": [5, 6]}, {"lease_noncurrent": [15, 14]},
                  {"lease_current": [0, 0], "lease_noncurrent": [0, 0]}):
        got = leases(grid({"lt_debt": [80, inside], **lines}, years=Y), 2023)
        assert got.value == 0 and Flag.JUDGEMENT in got.flags, lines
        assert "leases_inside_debt" in got.notes, lines
    # the same lease line with the usual debt concept is summed, with no mark
    usual = leases(grid({"lt_debt": [80, 70], "lease_current": [5, 6]}, years=Y), 2023)
    assert usual.value == 6 and not usual.flags


def test_the_current_debt_that_holds_the_leases_also_keeps_them_from_being_added_twice():
    current = C(30, concept="us-gaap:LongTermDebtAndCapitalLeaseObligationsCurrent")
    g = grid({"lt_debt": [80, 70], "lt_debt_current": [20, current],
              "lease_current": [5, 6], "lease_noncurrent": [15, 14]}, years=Y)
    got = leases(g, 2023)
    assert got.value == 0 and "leases_inside_debt" in got.notes and Flag.JUDGEMENT in got.flags
    assert leases(g, 2022).value == 20  # the year before, the usual concept


def test_a_derived_debt_component_is_not_a_judgement_but_an_assumed_zero_still_is():
    sum_of_rows = "sum of the reported short-term debt rows of the balance sheet"
    g = grid({"st_debt": {2023: C(20, detail={"derived": sum_of_rows})}, "lt_debt": {2023: C(80)}},
             years=[2023])
    debt = financial_debt(g, 2023)
    assert debt.value == 100 and Flag.JUDGEMENT not in debt.flags
    assert debt.notes == ("derived:sum",)  # said, but it is no guess
    zero = grid({"st_debt": {2023: C(None)}, "lt_debt": {2023: C(80)}}, years=[2023])
    assert Flag.JUDGEMENT in financial_debt(zero, 2023).flags


# interest on debt: a positive amount, a zero, not tagged at all, tagged but unusable (a conflict)
INTEREST_CASES = [
    pytest.param(C(7), True, id="interest paid"),
    pytest.param(C(0), False, id="zero interest"),
    pytest.param(C(-3), False, id="negative interest"),
    pytest.param(C(None), False, id="not tagged"),
    pytest.param(C(None, Status.CONFLICT, reason="conflict:concepts"), True, id="unusable"),
]


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_the_filer_reports_interest_on_debt_when_it_is_paid_or_cannot_be_read(interest, reported):
    g = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert debt_interest_reported(g, 2023) is reported


def interim_financial_debt(interest):
    """The debt of an interim balance sheet that tags none, with the last fiscal year's interest."""
    end = date(2022, 9, 30)
    at = [Fact("c", "cash", 2022, end.isoformat(), Source.SEC_XBRL, Status.OFFICIAL,
               value=Decimal(5), unit="USD", currency="USD", concept="us-gaap:Cash",
               flags=(Flag.INTERIM,))]
    last_year = {}
    if interest.value is not None or interest.status != Status.OFFICIAL:
        last_year["interest_expense_debt"] = Fact(
            "c", "interest_expense_debt", 2021, "2021-12-31", Source.SEC_XBRL, interest.status,
            value=None if interest.value is None else Decimal(str(interest.value)),
            reason=interest.reason, unit="USD", currency="USD")
    grid_ = _balance(at, end, load_us_gaap()[0], 9, last_year)
    return financial_debt(grid_, SYNTHETIC_YEAR)


@pytest.mark.parametrize("interest, reported", INTEREST_CASES)
def test_annual_interim_and_graham_debt_agree_on_whether_untagged_debt_is_a_gap(interest, reported):
    annual = grid({"revenue": [1, 1], "interest_expense_debt": [interest, interest]}, years=Y)
    assert (financial_debt(annual, 2023).value is None) is reported
    assert (_long_term_debt(annual, 2023).value is None) is reported
    assert (interim_financial_debt(interest).value is None) is reported


def test_the_financial_debt_guard_only_fires_when_both_debt_lines_are_untagged():
    g = grid({"st_debt": [None, None], "lt_debt": [80, 70], "interest_expense_debt": [5, 5]}, years=Y)
    debt = financial_debt(g, 2023)
    assert debt.value == 70 and Flag.JUDGEMENT in debt.flags  # the missing line is a judged zero


def test_liquid_reads_the_chart_at_most_once_however_many_lines_it_adds(monkeypatch):
    import valor.metrics.blocks as blocks

    calls = []
    real = blocks.load_chart
    monkeypatch.setattr(blocks, "load_chart", lambda *a, **k: calls.append(1) or real(*a, **k))
    g = grid({"cash": [50, 60], "liquid_investments": [1, 2], "marketable_current": [3, 4]}, years=Y)
    calls.clear()
    assert liquid(g, 2023).value == 66
    assert len(calls) <= 1
