from decimal import Decimal

from metric_support import C, grid, q

from valor.metrics.ratios import (
    accruals,
    capex_revenue,
    cash_conversion,
    client_float,
    current_ratio,
    dps_over_eps,
    ebit_without_leases,
    goodwill_assets,
    goodwill_equity,
    interest_cover,
    interest_cover_paid,
    net_debt_ebit,
    net_debt_ebit_ex_leases,
    net_debt_leases_ebit,
    payout,
    sbc_revenue,
)
from valor.model import Flag, Status

D = Decimal
Y = [2022, 2023]


def lines(**extra):
    """Net debt 10 (debt 100 - liquid 90), leases 20, EBIT 100, FCF 111 (see the capex tests)."""
    base = {"revenue": [800, 1000], "ppe_net": [280, 360], "capex_ppe": [-90, -100],
            "dep_ppe": [45, 50], "cfo": [140, 150], "lease_principal_paid": [-8, -10],
            "sbc": [10, 12], "net_profit": [110, 120], "net_profit_attrib": [70, 74],
            "st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60],
            "liquid_investments": [20, 30], "ebit": [90, 100], "interest_expense_debt": [3, 4],
            "lease_interest": [3, 4], "lease_current": [5, 5], "lease_noncurrent": [15, 15],
            "total_current_assets": [280, 300], "total_current_liabilities": [140, 150],
            "goodwill": [40, 50], "total_assets": [900, 1000], "total_equity": [180, 200],
            "dividends_paid": [-30, -37], "dps": ["1.0", "1.2"], "eps_diluted": ["3.5", "4.0"]}
    return grid({**base, **extra}, years=Y)


def test_net_debt_over_ebit_with_and_without_the_lease_liabilities():
    g = lines()
    assert net_debt_ebit(g, 2023).value == D("0.1")  # 10 / 100
    assert net_debt_leases_ebit(g, 2023).value == D("0.3")  # (10 + 20) / 100


def test_a_net_cash_company_has_a_negative_ratio_and_a_loss_making_one_has_none():
    rich = lines(cash=[50, 160], liquid_investments=[20, 40])
    assert net_debt_ebit(rich, 2023).value == D("-1")  # (100 - 200) / 100
    for bad in (0, -5):
        out = net_debt_ebit(lines(ebit=[90, bad]), 2023)
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL,
                                                       "denominator<=0:ebit")


def test_ebit_without_leases_is_ebit_less_the_lease_interest_and_is_an_approximation():
    g = lines()
    out = ebit_without_leases(g, 2023)
    assert out.value == 96 and Flag.ESTIMATE in out.flags and out.mark == "✓E"
    assert "approximation:ebit_less_lease_interest" in out.notes
    ratio = net_debt_ebit_ex_leases(g, 2023)
    assert q(ratio) == D("0.104167") and ratio.mark == "✓E"  # 10 / 96


def test_without_lease_interest_the_ebit_without_leases_does_not_apply():
    g = lines(lease_interest=[None, None])
    out = ebit_without_leases(g, 2023)
    assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL)
    assert out.reason == "not_applicable:no_lease_interest"
    assert net_debt_ebit_ex_leases(g, 2023).status == Status.NOT_MEANINGFUL


def test_the_interest_cover_is_ebit_over_the_interest_on_financial_debt():
    assert interest_cover(lines(), 2023).value == 25
    none = interest_cover(lines(interest_expense_debt=[3, 0]), 2023)
    assert none.reason == "denominator<=0:interest_expense_debt"


def test_the_current_ratio_is_current_assets_over_current_liabilities():
    assert current_ratio(lines(), 2023).value == 2
    assert current_ratio(lines(total_current_liabilities=[140, 0]), 2023).status == (
        Status.NOT_MEANINGFUL)


def test_cash_conversion_is_fcf_over_net_profit_attributable_and_accruals_are_the_difference():
    g = lines()
    assert cash_conversion(g, 2023).value == D("1.5")  # 111 / 74
    assert cash_conversion(g, 2023).mark == "✓E"  # FCF is an estimate
    assert accruals(g, 2023).value == 30  # cash from operations 150 - net profit 120
    assert accruals(lines(cfo=[140, 100]), 2023).value == -20  # a negative figure is kept
    loss = cash_conversion(lines(net_profit_attrib=[70, -5]), 2023)
    assert loss.reason == "denominator<=0:net_profit_attrib"


def test_the_goodwill_weight_against_equity_and_against_assets():
    g = lines()
    assert goodwill_equity(g, 2023).value == D("0.25")
    assert goodwill_assets(g, 2023).value == D("0.05")
    assert goodwill_equity(lines(total_equity=[180, -10]), 2023).status == Status.NOT_MEANINGFUL
    for ratio in (goodwill_assets, goodwill_equity):  # untagged is a gap, never an assumed zero
        none = ratio(lines(goodwill=[None, None]), 2023)
        assert (none.value, none.status, none.mark) == (None, Status.MISSING, "—")
        assert "goodwill@2023" in none.reason and "not_tagged" in none.reason


def test_the_goodwill_weight_uses_the_equity_identity_when_the_total_is_not_tagged():
    g = lines(total_equity=[None, None], equity_attrib=[170, 190], minorities_bs=[10, 10])
    assert goodwill_equity(g, 2023).value == D("0.25")  # 50 / (190 + 10)


def test_capex_and_sbc_over_revenue():
    g = lines()
    assert capex_revenue(g, 2023).value == D("0.1")
    assert sbc_revenue(g, 2023).value == D("0.012")


def test_the_client_float_is_the_funds_less_the_obligations_and_never_enters_the_debt():
    g = lines(client_funds_assets=[780, 800], client_funds_obligations=[730, 750])
    assert client_float(g, 2023).value == 50
    assert net_debt_ebit(g, 2023).value == D("0.1")
    assert client_float(lines(), 2023).value is None


def test_payout_is_dividends_paid_over_net_profit_and_dps_over_eps_is_its_complement():
    g = lines()
    assert payout(g, 2023).value == D("0.5")  # 37 / 74
    assert dps_over_eps(g, 2023).value == D("0.3")  # 1.2 / 4.0
    assert payout(lines(net_profit_attrib=[70, 0]), 2023).status == Status.NOT_MEANINGFUL
    assert dps_over_eps(lines(eps_diluted=["3.5", "-1"]), 2023).status == Status.NOT_MEANINGFUL
    nopay = payout(lines(dividends_paid=[None, None]), 2023)
    assert nopay.value == 0 and nopay.notes == ("assumed_zero:dividends_paid@2023",)


def test_a_lease_interest_that_is_in_conflict_is_a_gap_not_a_non_applicable():
    g = lines(lease_interest=[3, C(None, Status.CONFLICT, reason="conflict:x")])
    out = ebit_without_leases(g, 2023)
    assert out.status == Status.MISSING and "lease_interest@2023" in out.reason


def test_the_denominator_is_named_in_each_ratio():
    assert current_ratio(lines(total_current_liabilities=[140, 0]), 2023).reason == (
        "denominator<=0:total_current_liabilities")
    assert payout(lines(net_profit_attrib=[70, 0]), 2023).reason == (
        "denominator<=0:net_profit_attrib")
    assert dps_over_eps(lines(eps_diluted=["3.5", "-1"]), 2023).reason == (
        "denominator<=0:eps_diluted")
    assert goodwill_equity(lines(total_equity=[180, -10]), 2023).reason == (
        "denominator<=0:total_equity")
    for ratio in (capex_revenue, sbc_revenue):
        assert ratio(lines(revenue=[800, 0]), 2023).reason == "denominator<=0:revenue"
    assert goodwill_assets(lines(total_assets=[900, 0]), 2023).reason == (
        "denominator<=0:total_assets")


def test_untagged_interest_makes_the_cover_a_gap_not_a_zero():
    out = interest_cover(lines(interest_expense_debt=[3, None]), 2023)
    assert (out.value, out.status) == (None, Status.MISSING)
    assert "interest_expense_debt@2023" in out.reason


def test_net_debt_with_leases_is_judged_when_the_filer_gives_no_lease_line():
    plain = net_debt_leases_ebit(lines(lease_current=[None, None], lease_noncurrent=[None, None]),
                                 2023)
    assert plain.value == D("0.1") and Flag.JUDGEMENT in plain.flags
    one = net_debt_leases_ebit(lines(lease_current=[None, None]), 2023)
    assert one.value == D("0.25") and Flag.JUDGEMENT not in one.flags


def test_the_lease_judgement_flag_needs_both_lease_lines_to_be_untagged():
    only_current = net_debt_leases_ebit(lines(lease_noncurrent=[None, None]), 2023)
    only_noncurrent = net_debt_leases_ebit(lines(lease_current=[None, None]), 2023)
    assert only_current.value == D("0.15") and Flag.JUDGEMENT not in only_current.flags
    assert only_noncurrent.value == D("0.25") and Flag.JUDGEMENT not in only_noncurrent.flags


def test_the_ex_leases_ratio_names_its_denominator():
    out = net_debt_ebit_ex_leases(lines(lease_interest=[3, 100]), 2023)  # 100 - 100 = 0
    assert out.reason == "denominator<=0:ebit_without_leases"


def test_an_interest_cover_built_on_a_total_of_finance_costs_is_a_judgement():
    total = [C(3, flags=(Flag.JUDGEMENT,)), C(4, flags=(Flag.JUDGEMENT,))]
    out = interest_cover(lines(interest_expense_debt=total), 2023)
    assert out.value == 25 and out.mark == "✓J"  # 100 / 4, and the mark says it is a total
    assert interest_cover(lines(), 2023).mark == "✓"  # InterestExpense itself stays plain


def paid(**extra):
    return grid({"ebit": [90, 100], "interest_paid": [-3, -4], **extra}, years=Y)


def test_interest_cover_paid_is_ebit_over_the_interest_paid_as_a_positive_amount():
    out = interest_cover_paid(paid(), 2023)
    assert out.value == 25 and out.mark == "✓J" and Flag.JUDGEMENT in out.flags
    assert out.inputs == ("ebit@2023", "interest_paid@2023")


def test_interest_cover_paid_is_not_meaningful_when_no_interest_was_paid():
    for amount in (0, 4):  # nothing paid, or a refund the chart stores as an inflow
        out = interest_cover_paid(paid(interest_paid=[-3, amount]), 2023)
        assert out.value is None and out.status == Status.NOT_MEANINGFUL
        assert out.reason == "denominator<=0:interest_paid"


def test_interest_cover_paid_of_a_company_that_does_not_tag_it_is_a_gap():
    out = interest_cover_paid(paid(interest_paid=[None, None]), 2023)
    assert out.value is None and out.status == Status.MISSING
    assert out.reason.startswith("missing_input:interest_paid@2023")
