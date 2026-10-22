from decimal import Decimal

import pytest
from metric_support import C, grid, q

from valor.metrics.returns import (
    ebit_margin,
    gross_margin,
    net_margin,
    roce,
    roe,
    roic,
    tax_rate,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def test_roe_is_net_profit_attributable_over_the_average_equity_attributable():
    g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [80, 100]}, years=Y)
    assert roe(g, 2023).value == D("0.2")  # 18 / ((80 + 100) / 2)
    assert roe(g, 2023).inputs == ("net_profit_attrib@2023", "equity_attrib@2022",
                                   "equity_attrib@2023")


def test_roe_is_not_meaningful_when_the_average_equity_is_zero_or_negative():
    for opening in (-10, -50):
        g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [opening, 10]}, years=Y)
        out = roe(g, 2023)
        assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL), opening
        assert out.reason == "denominator<=0:average_equity_attrib"


def test_roe_of_the_first_year_needs_the_year_before_and_says_so():
    g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [80, 100]}, years=Y, first=2023)
    assert roe(g, 2023).reason == "insufficient_history:equity_attrib@2022"


def test_roce_is_ebit_over_the_average_of_total_assets_less_current_liabilities():
    g = grid({"ebit": [28, 31], "total_assets": [200, 220], "total_current_liabilities": [50, 60]},
             years=Y)
    assert roce(g, 2023).value == D("0.2")  # 31 / ((150 + 160) / 2)


@pytest.mark.parametrize("line", ["total_assets", "total_current_liabilities"])
def test_roce_across_a_basis_break_on_either_of_its_two_balances_is_flagged_with_an_m(line):
    event = {"id": "asc842", "first_fiscal_year": 2023, "lines": [line]}
    g = grid({"ebit": [28, 31], "total_assets": [200, 220], "total_current_liabilities": [50, 60]},
             years=Y, events=[event])
    out = roce(g, 2023)
    assert out.value == D("0.2") and Flag.BASIS_BREAK in out.flags and out.mark == "✓M"


def test_roe_is_marked_by_a_basis_break_on_the_equity_attributable():
    event = {"id": "x", "first_fiscal_year": 2023, "lines": ["equity_attrib"]}
    g = grid({"net_profit_attrib": [15, 18], "equity_attrib": [80, 100]}, years=Y, events=[event])
    assert Flag.BASIS_BREAK in roe(g, 2023).flags


def test_roic_is_marked_by_a_break_on_the_temporary_equity_and_the_lease_variant_by_a_lease_line():
    temp = {"id": "x", "first_fiscal_year": 2023, "lines": ["temporary_equity"]}
    g = roic_lines(temporary_equity=[20, 20], events=[temp])
    assert Flag.BASIS_BREAK in roic(g, 2023).flags
    lease = {"id": "y", "first_fiscal_year": 2023, "lines": ["lease_current"]}
    g = roic_lines(lease_current=[5, 5], lease_noncurrent=[15, 15], events=[lease])
    assert Flag.BASIS_BREAK not in roic(g, 2023).flags
    assert Flag.BASIS_BREAK in roic(g, 2023, with_leases=True).flags


def test_roce_and_roic_of_the_first_year_need_the_year_before_and_say_so():
    g = grid({"ebit": [28, 31], "total_assets": [200, 220], "total_current_liabilities": [50, 60]},
             years=Y, first=2023)
    assert roce(g, 2023).reason == "insufficient_history:total_assets@2022"
    first = grid({"ebit": [90, 100], "income_tax": [25, 25], "pretax_profit": [100, 100],
                  "total_equity": [460, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
                  "cash": [50, 50]}, years=Y, first=2023)
    assert roic(first, 2023).reason == "insufficient_history:total_equity@2022"


def test_an_opening_or_closing_balance_at_or_below_zero_is_a_sign_change_not_a_ratio():
    for equity in ([-50, 200], [200, -50], [0, 200]):
        g = grid({"net_profit_attrib": [15, 18], "equity_attrib": equity}, years=Y)
        out = roe(g, 2023)
        assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL), equity
        assert out.reason == "sign_change_in_average", equity
    for assets in ([100, 220], [270, 50]):  # capital employed -50 / 160 and 120 / -10
        g = grid({"ebit": [28, 31], "total_assets": assets, "total_current_liabilities": [150, 60]},
                 years=Y)
        assert roce(g, 2023).reason == "sign_change_in_average", assets
    for equity in ([-50, 200], [200, -50]):
        g = roic_lines(total_equity=equity, st_debt=[0, 0], lt_debt=[0, 0], cash=[0, 0],
                       liquid_investments=[0, 0])
        assert roic(g, 2023).reason == "sign_change_in_average", equity


def test_the_tax_rate_is_income_tax_over_pretax_profit_and_the_edges_are_valid():
    for tax, expected in ((20, "0.2"), (0, "0"), (100, "1")):
        g = grid({"income_tax": [tax, tax], "pretax_profit": [100, 100]}, years=Y)
        assert tax_rate(g, 2023).value == D(expected), tax


def test_a_tax_rate_outside_zero_to_one_or_on_a_loss_is_not_meaningful():
    for tax, pretax, why in ((120, 100, "tax_rate_outside_0_1"), (-5, 100, "tax_rate_outside_0_1"),
                             (5, 0, "denominator<=0:pretax_profit"),
                             (-5, -100, "denominator<=0:pretax_profit")):
        g = grid({"income_tax": [tax, tax], "pretax_profit": [pretax, pretax]}, years=Y)
        out = tax_rate(g, 2023)
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL, why), tax


def roic_lines(events=(), **extra):
    lines = {"ebit": [90, 100], "income_tax": [25, 25], "pretax_profit": [100, 100],
             "total_equity": [460, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
             "cash": [50, 50], "liquid_investments": [30, 30], **extra}
    return grid(lines, years=Y, events=events)


def test_roic_is_the_after_tax_ebit_over_the_average_invested_capital():
    out = roic(roic_lines(), 2023)
    assert out.value == D("0.15")  # 100 x (1 - 0.25) / ((480 + 520) / 2)


def test_roic_counts_the_temporary_equity_as_invested_capital():
    out = roic(roic_lines(temporary_equity=[20, 20]), 2023)
    assert q(out) == D("0.144231")  # 75 / ((500 + 540) / 2)


def test_the_leases_variant_adds_the_lease_liabilities_to_the_invested_capital():
    g = roic_lines(lease_current=[5, 5], lease_noncurrent=[15, 15])
    assert q(roic(g, 2023, with_leases=True)) == D("0.144231")  # 75 / ((500 + 540) / 2)
    assert roic(g, 2023).value == D("0.15")


def test_the_leases_variant_without_any_lease_line_is_judged_so_it_is_not_the_headline_in_disguise():
    out = roic(roic_lines(), 2023, with_leases=True)
    assert out.value == D("0.15") and Flag.JUDGEMENT in out.flags
    assert Flag.JUDGEMENT not in roic(roic_lines(), 2023).flags


def test_roic_is_not_meaningful_in_a_year_whose_tax_rate_is_not():
    g = grid({"ebit": [90, 100], "income_tax": [25, 150], "pretax_profit": [100, 100],
              "total_equity": [460, 500], "st_debt": [20, 20], "lt_debt": [80, 80],
              "cash": [50, 50], "liquid_investments": [30, 30]}, years=Y)
    out = roic(g, 2023)
    assert out.status == Status.NOT_MEANINGFUL
    assert out.reason == "input_not_meaningful:tax_rate@2023(tax_rate_outside_0_1)"


def test_roic_is_not_meaningful_when_the_average_invested_capital_is_not_positive():
    g = grid({"ebit": [90, 100], "income_tax": [25, 25], "pretax_profit": [100, 100],
              "total_equity": [-50, 10], "st_debt": [0, 0], "lt_debt": [0, 0],
              "cash": [30, 30]}, years=Y)
    out = roic(g, 2023)
    assert out.reason == "denominator<=0:average_invested_capital"


def test_the_three_margins_divide_by_revenue():
    g = grid({"revenue": [200, 400], "gross_profit": [80, 160], "ebit": [20, 60],
              "net_profit_attrib": [10, 40]}, years=Y)
    assert gross_margin(g, 2023).value == D("0.4")
    assert ebit_margin(g, 2023).value == D("0.15")
    assert net_margin(g, 2023).value == D("0.1")


def test_the_net_margin_says_its_numerator_is_the_attributable_profit():
    g = grid({"revenue": [200, 400], "net_profit_attrib": [10, 40]}, years=Y)
    assert net_margin(g, 2023).notes == ("numerator_attributable_profit_over_consolidated_revenue",)
    assert not ebit_margin(grid({"revenue": [1, 1], "ebit": [1, 1]}, years=Y), 2023).notes


def test_a_margin_over_a_revenue_of_zero_or_less_is_not_meaningful():
    g = grid({"revenue": [0, -1], "gross_profit": [0, 5], "ebit": [0, 1],
              "net_profit_attrib": [0, 1]}, years=Y)
    assert ebit_margin(g, 2022).reason == "denominator<=0:revenue"
    assert net_margin(g, 2023).status == Status.NOT_MEANINGFUL


def test_a_margin_whose_numerator_is_not_tagged_names_it():
    g = grid({"revenue": [200, 400], "gross_profit": [None, None]}, years=Y)
    assert gross_margin(g, 2023).reason == "missing_input:gross_profit@2023(not_tagged)"
    other = grid({"revenue": [200, C(None, Status.CONFLICT, reason="conflict:concepts")],
                  "ebit": [1, 1]}, years=Y)
    assert ebit_margin(other, 2023).reason == "missing_input:revenue@2023(conflict:concepts)"
