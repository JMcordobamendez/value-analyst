"""`valor metrics` gives the four normalised figures, the bridge and the mean under its new name."""

from datetime import date
from decimal import Decimal

from metric_support import C, facts_of

from valor.analysis import analyse
from valor.cli import build_parser
from valor.fx import FxBook
from valor.metrics.normalised import BRIDGE_ROWS
from valor.model import Status
from valor.report import METRIC_GROUPS
from valor.store import Company

D = Decimal
YEARS = list(range(2014, 2024))


def run(lines=None, **kw):
    facts = facts_of(lines or {
        "revenue": [1000] * 10, "ppe_net": [360] * 10, "capex_ppe": [-30] * 10, "dep_ppe": [40] * 10,
        "net_profit": [100 + 10 * k for k in range(10)], "da_total": [50] * 10,
        "lease_principal_paid": [-12] * 10}, years=YEARS)
    firm = Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21", detail={})
    return analyse(firm, facts, None, FxBook({}), today=date(2024, 4, 5), **kw)


def value(out, group, name, year):
    return Decimal(out["series"][group][name][str(year)]["value"])


def cell(out, group, name, year):
    return out["series"][group][name][str(year)]


def test_the_cash_group_has_the_four_figures_and_the_old_four_keep_their_keys():
    out = run()
    assert value(out, "cash", "fcf_normalised", 2023) == D(198)  # 190 + 50 - 12 - 30
    assert value(out, "cash", "fcf_normalised_before_leases", 2023) == D(210)
    assert value(out, "cash", "fcf_normalised_total_capex", 2023) == D(198)  # capex 30 = maintenance 30
    assert value(out, "cash", "fcf_normalised_total_capex_before_leases", 2023) == D(210)
    assert {"fcf", "fcf_before_leases", "fcf_simple", "fcf_simple_before_leases", "fcf_minus_sbc",
            "cash_conversion"} <= set(out["series"]["cash"])


def test_the_bridge_group_has_one_key_per_row_and_the_result():
    out = run()
    assert list(out["series"]["fcf_bridge"]) == [*BRIDGE_ROWS, "result"]
    assert value(out, "fcf_bridge", "net_profit", 2023) == D(190)
    assert value(out, "fcf_bridge", "lease_principal", 2023) == D(-12)
    assert value(out, "fcf_bridge", "capex", 2023) == D(-30)
    assert value(out, "fcf_bridge", "result", 2023) == D(198)
    assert out["series"]["fcf_bridge"]["result"]["2023"]["detail"]["which"] == "fcf_normalised"


def test_the_growth_of_the_cash_figure_leaves_and_the_growth_of_the_normalised_one_arrives():
    growth = run()["series"]["growth"]
    assert not {"fcf_yoy", "fcf_cagr3", "fcf_cagr5", "fcf_cagr10"} & set(growth)
    assert {"fcf_normalised_yoy", "fcf_normalised_cagr3", "fcf_normalised_cagr5",
            "fcf_normalised_cagr10"} <= set(growth)
    cell = growth["fcf_normalised_yoy"]["2023"]
    assert cell["value"] is not None, cell  # the cash figure of this world is a gap: it would fail here
    assert Decimal(cell["value"]).quantize(D("0.000001")) == D("0.053191")  # 198 / 188 - 1


def test_the_mean_of_the_cash_figure_is_renamed_and_keeps_its_content():
    out = run(fcf_window=7, lynch="cyclical")
    assert "normalised_fcf" not in out
    means = out["fcf_cash_means"]
    assert set(means) == {"fcf", "fcf_before_leases", "judgement"}
    assert set(means["fcf"]) == {"last5", "full", "judgement"}
    assert means["judgement"] == {"window": 7, "lynch": "cyclical"}


# A world where the four figures differ and the profit rises, falls and turns negative. Revenue grows
# 100 a year on a PP&E of 0.35 of revenue, so the growth capex is 35 and the maintenance capex of a year
# is 100 - 35 = 65 (the floor, 20, never binds); the whole capex is 100; the lease principal is 12.
#   fcf_normalised                          = profit + 50 - 12 - 65 = profit - 27
#   fcf_normalised_before_leases            = profit + 50 - 65      = profit - 15
#   fcf_normalised_total_capex              = profit + 50 - 12 - 100 = profit - 62
#   fcf_normalised_total_capex_before_leases = profit + 50 - 100     = profit - 50
PROFIT = [100, 120, 0 + 27, 160, 180, 200, -120, 150, 100, 60]  # 2016: the headline is exactly 0
FOUR_WORLD = {
    "revenue": [1000 + 100 * k for k in range(10)], "ppe_net": [350 + 35 * k for k in range(10)],
    "capex_ppe": [-100] * 10, "dep_ppe": [40] * 10, "net_profit": PROFIT, "da_total": [50] * 10,
    "lease_principal_paid": [-12] * 10}


def four_run(**changes):
    return run({**FOUR_WORLD, **changes})


def test_each_of_the_four_figures_is_wired_to_its_own_function_in_every_year():
    out = four_run()
    expected = {  # year: (headline, before leases, total capex, total capex before leases)
        2023: (33, 45, -2, 10), 2022: (73, 85, 38, 50), 2021: (123, 135, 88, 100),
        2020: (-147, -135, -182, -170), 2019: (173, 185, 138, 150), 2016: (0, 12, -35, -23)}
    names = ("fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
             "fcf_normalised_total_capex_before_leases")
    for year, figures in expected.items():
        for name, number in zip(names, figures, strict=True):
            assert value(out, "cash", name, year) == D(number), (name, year)


def test_the_first_year_has_no_maintenance_capex_so_only_the_total_capex_figures_exist():
    out = four_run()
    for name in ("fcf_normalised", "fcf_normalised_before_leases"):
        assert cell(out, "cash", name, 2014)["value"] is None
    assert value(out, "cash", "fcf_normalised_total_capex", 2014) == D(38)  # 100 + 50 - 12 - 100
    assert value(out, "cash", "fcf_normalised_total_capex_before_leases", 2014) == D(50)


def test_the_old_cash_figures_keep_their_key_and_their_value():
    cash = four_run()["series"]["cash"]
    assert set(cash) == {
        "capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases", "fcf_simple",
        "fcf_simple_before_leases", "fcf_minus_sbc", "cash_conversion", "accruals", "capex_revenue",
        "sbc_revenue", "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
        "fcf_normalised_total_capex_before_leases",
        "wc_change", "fcf_simple_ex_wc"}
    assert D(cash["capex"]["2023"]["value"]) == D(100)
    assert D(cash["growth_capex"]["2023"]["value"]) == D(35)
    assert D(cash["maintenance_capex"]["2023"]["value"]) == D(65)
    assert cash["fcf"]["2023"]["value"] is None  # no cash from operations in this world: still a gap
    assert cash["fcf"]["2023"]["status"] == "missing"


def test_the_growth_group_has_exactly_these_keys():
    growth = four_run()["series"]["growth"]
    assert set(growth) == {
        "revenue_yoy", "ebit_yoy", "eps_diluted_yoy", "fcf_normalised_yoy",
        "revenue_cagr3", "revenue_cagr5", "revenue_cagr10", "ebit_cagr3", "ebit_cagr5", "ebit_cagr10",
        "eps_diluted_cagr3", "eps_diluted_cagr5", "eps_diluted_cagr10",
        "fcf_normalised_cagr3", "fcf_normalised_cagr5", "fcf_normalised_cagr10"}


def test_the_growth_of_the_normalised_figure_in_several_years_with_a_falling_one():
    growth = four_run()["series"]["growth"]

    def at(name, year):
        return Decimal(growth[name][str(year)]["value"]).quantize(D("0.000001"))

    assert at("fcf_normalised_yoy", 2023) == D("-0.547945")  # 33 / 73 - 1
    assert at("fcf_normalised_yoy", 2022) == D("-0.406504")  # 73 / 123 - 1
    assert at("fcf_normalised_yoy", 2020) == D("-1.849711")  # -147 / 173 - 1: a positive base
    assert at("fcf_normalised_yoy", 2016) == D("-1.000000")  # 0 / 93 - 1: a zero end is a figure
    assert at("fcf_normalised_cagr3", 2022) == D("-0.249946")  # (73 / 173) ^ (1/3) - 1
    assert at("fcf_normalised_cagr3", 2021) == D("-0.070168")  # (123 / 153) ^ (1/3) - 1
    assert at("fcf_normalised_cagr5", 2023) == D("-0.264192")  # (33 / 153) ^ (1/5) - 1
    assert at("fcf_normalised_cagr5", 2022) == D("-0.113060")  # (73 / 133) ^ (1/5) - 1


def test_growth_from_a_negative_or_zero_base_is_a_gap_with_its_reason():
    growth = four_run()["series"]["growth"]
    for year, base in ((2021, "-147"), (2017, "0")):  # the year before has -147 / 0
        got = growth["fcf_normalised_yoy"][str(year)]
        assert got["value"] is None and got["status"] == "not_meaningful", (year, base)
        assert got["reason"] == "denominator<=0:fcf_normalised_prior"
    assert growth["fcf_normalised_cagr3"]["2023"]["reason"] == "cagr_start_not_positive"  # 2020: -147
    assert growth["fcf_normalised_cagr3"]["2019"]["reason"] == "cagr_start_not_positive"  # 2016: 0
    assert growth["fcf_normalised_cagr3"]["2020"]["reason"] == "cagr_end_not_positive"  # 2020: -147


def test_a_short_history_is_a_gap_with_its_reason_in_the_growth():
    growth = four_run()["series"]["growth"]
    assert growth["fcf_normalised_cagr10"]["2023"]["value"] is None
    assert growth["fcf_normalised_cagr10"]["2023"]["reason"] == "insufficient_history:net_profit@2013"
    assert growth["fcf_normalised_cagr5"]["2018"]["reason"] == "insufficient_history:net_profit@2013"
    assert growth["fcf_normalised_yoy"]["2015"]["value"] is None  # the year before is the first, a gap


def bridge_of(out, year):
    return {row: cell(out, "fcf_bridge", row, year) for row in (*BRIDGE_ROWS, "result")}


def test_each_bridge_row_of_the_output_is_a_hand_computed_figure():
    rows = bridge_of(four_run(), 2023)
    got = {row: Decimal(c["value"]) for row, c in rows.items()}
    assert got == {"net_profit": D(60), "da": D(50), "impairments": D(0), "disposal_gains": D(0),
                   "discontinued_ops": D(0), "associates": D(0), "lease_principal": D(-12),
                   "capex": D(-65), "result": D(33)}
    assert sum(got[row] for row in BRIDGE_ROWS) == got["result"]
    other = bridge_of(four_run(), 2020)
    assert (D(other["net_profit"]["value"]), D(other["result"]["value"])) == (D(-120), D(-147))


def test_every_row_of_the_bridge_reads_its_own_term_when_all_eight_are_different():
    out = four_run(impairments=[11] * 10, disposal_gains_assets=[7] * 10, discontinued_ops=[None] * 9 + [9],
                   associates_share=[20] * 10, associates_dividends=[5] * 10)
    rows = bridge_of(out, 2023)
    got = {row: Decimal(c["value"]) for row, c in rows.items()}
    assert got == {"net_profit": D(60), "da": D(50), "impairments": D(11), "disposal_gains": D(-7),
                   "discontinued_ops": D(-9), "associates": D(-15), "lease_principal": D(-12),
                   "capex": D(-65), "result": D(13)}  # 60 + 50 + 11 - 7 - 9 - 15 - 12 - 65
    assert Decimal(cell(out, "cash", "fcf_normalised", 2023)["value"]) == D(13)


def test_the_bridge_of_the_first_year_takes_the_first_variant_that_has_a_figure():
    rows = bridge_of(four_run(), 2014)  # no prior year: no maintenance capex, the whole capex remains
    assert rows["result"]["detail"] == {"which": "fcf_normalised_total_capex"}
    assert D(rows["capex"]["value"]) == D(-100) and D(rows["result"]["value"]) == D(38)


def test_a_bridge_row_that_is_a_gap_names_its_reason_and_empties_the_result():
    stale = C(None, Status.CONFLICT, reason="conflict:filings")
    rows = bridge_of(four_run(net_profit=[*PROFIT[:9], stale]), 2023)
    assert rows["net_profit"]["value"] is None and rows["net_profit"]["status"] == "conflict"
    assert rows["net_profit"]["reason"] == "conflict:filings"
    assert rows["result"]["value"] is None
    assert rows["result"]["detail"] == {"which": "fcf_normalised"}  # no variant has a value: the headline
    assert D(rows["da"]["value"]) == D(50) and D(rows["capex"]["value"]) == D(-65)


def test_a_tagged_zero_is_a_zero_and_an_untagged_term_is_an_assumed_zero():
    tagged = bridge_of(four_run(impairment_goodwill=[0] * 10), 2023)
    assert D(tagged["impairments"]["value"]) == D(0)
    assert not any(n.startswith("assumed_zero:impairment_goodwill") for n in
                   tagged["impairments"].get("notes", []))
    plain = bridge_of(four_run(), 2023)
    assert D(plain["impairments"]["value"]) == D(0)
    assert "assumed_zero:impairment_goodwill@2023" in plain["impairments"]["notes"]
    assert D(tagged["result"]["value"]) == D(33)


def test_the_result_row_is_the_first_variant_that_has_a_figure():
    stale = C(None, Status.CONFLICT, reason="conflict:filings")
    rows = bridge_of(four_run(lease_principal_paid=[-12] * 9 + [stale]), 2023)
    assert D(rows["result"]["value"]) == D(45)  # the headline needs the principal: the next one does not
    assert rows["result"]["detail"] == {"which": "fcf_normalised_before_leases"}
    assert D(rows["lease_principal"]["value"]) == D(0)  # that variant charges none
    assert D(rows["capex"]["value"]) == D(-65)
    out = four_run(lease_principal_paid=[-12] * 9 + [stale])
    assert cell(out, "cash", "fcf_normalised", 2023)["value"] is None
    assert D(cell(out, "cash", "fcf_normalised_before_leases", 2023)["value"]) == D(45)


def test_the_result_row_is_the_total_capex_variant_when_only_it_has_a_figure():
    # the maintenance capex of 2023 is a gap (a net refund), the whole capex is not
    out = four_run(capex_ppe=[-100] * 9 + [40])
    rows = bridge_of(out, 2023)
    assert rows["result"]["detail"] == {"which": "fcf_normalised_total_capex"}
    assert D(rows["capex"]["value"]) == D(40)
    assert D(rows["result"]["value"]) == D(60 + 50 - 12 + 40)


def test_the_means_block_is_under_the_new_key_only():
    out = run()
    assert "fcf_cash_means" in out and "normalised_fcf" not in out
    assert set(out["fcf_cash_means"]["fcf"]) == {"last5", "full"}
    assert out["fcf_cash_means"]["judgement"] is None


def test_the_help_of_the_window_names_the_cash_figure():
    parser = build_parser()
    sub = next(a for a in parser._actions if hasattr(a, "choices") and a.choices and "metrics" in a.choices)
    action = next(a for a in sub.choices["metrics"]._actions if "--fcf-window" in a.option_strings)
    assert action.help == "years of the cash FCF mean chosen by judgement (7 or more); needs --lynch"


def test_the_growth_row_of_the_report_is_the_normalised_one():
    rows = dict((name, label) for name, label, _ in METRIC_GROUPS["metrics_growth"][2])
    assert rows["fcf_normalised_yoy"] == "FCF normalizado, variación anual"
    assert "fcf_yoy" not in rows
