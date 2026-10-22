from decimal import Decimal

import pytest
from metric_support import grid, q

from valor.calc import Val, missing
from valor.metrics.growth import (
    cagr,
    ebit,
    eps_diluted,
    falling_years,
    revenue,
    shares_diluted,
    stability,
    yoy,
)
from valor.metrics.windows import trim_history
from valor.model import Status

D = Decimal


def vals(numbers, start=2020):
    return [(start + i, Val(f"x@{start + i}", D(str(n)), Status.OFFICIAL)) for i, n in enumerate(numbers)]


def test_year_on_year_growth_is_the_change_over_the_prior_year():
    g = grid({"revenue": [100, 120]}, years=[2022, 2023])
    assert yoy(g, 2023, revenue, "revenue").value == D("0.2")
    assert yoy(g, 2023, revenue, "revenue").inputs == ("revenue@2022", "revenue@2023")


def test_growth_over_a_prior_year_of_zero_or_less_is_not_meaningful():
    for prior in (0, -50):
        g = grid({"revenue": [prior, 120]}, years=[2022, 2023])
        out = yoy(g, 2023, revenue, "revenue")
        assert (out.value, out.status) == (None, Status.NOT_MEANINGFUL), prior
        assert out.reason == "denominator<=0:revenue_prior"


def test_the_cagr_over_three_years_is_the_cube_root_of_the_ratio_less_one():
    g = grid({"revenue": [100, 110, 150, 200]}, years=[2020, 2021, 2022, 2023])
    out = cagr(g, 2023, 3, revenue, "revenue")
    assert q(out) == D("0.259921")  # 2 ** (1/3) - 1
    assert out.inputs == ("revenue@2020", "revenue@2023")


def test_the_cagr_over_five_years_of_a_ten_percent_grower_is_ten_percent():
    g = grid({"revenue": ["100", "110", "121", "133.1", "146.41", "161.051"]},
             years=list(range(2018, 2024)))
    assert q(cagr(g, 2023, 5, revenue, "revenue")) == D("0.100000")


def test_the_cagr_is_not_meaningful_when_either_end_is_not_positive():
    for values, why in (([100, 50, 20, -10], "cagr_end_not_positive"),
                        ([-100, 50, 20, 10], "cagr_start_not_positive"),
                        ([0, 50, 20, 10], "cagr_start_not_positive"),
                        ([100, 50, 20, 0], "cagr_end_not_positive")):
        g = grid({"revenue": values}, years=[2020, 2021, 2022, 2023])
        out = cagr(g, 2023, 3, revenue, "revenue")
        assert (out.value, out.status, out.reason) == (None, Status.NOT_MEANINGFUL, why), values


def test_a_cagr_that_needs_years_before_the_first_report_is_a_short_history():
    g = grid({"revenue": [100, 110, 150]}, years=[2020, 2021, 2022])
    out = cagr(g, 2022, 3, revenue, "revenue")
    assert (out.value, out.status) == (None, Status.MISSING)
    assert out.reason == "insufficient_history:revenue@2019"


def test_the_years_with_falling_revenue_are_counted_against_the_year_before():
    g = grid({"revenue": [100, 90, 95, 80, 120], "eps_diluted": ["1", "1", "0.5", "-1", "2"]},
             years=list(range(2019, 2024)))
    out = falling_years(g, [2020, 2021, 2022, 2023], revenue, "falling_revenue_years")
    assert out.value == 2 and out.detail.get("years_used") == [2020, 2021, 2022, 2023]
    eps = falling_years(g, [2020, 2021, 2022, 2023], eps_diluted, "falling_eps_years")
    assert eps.value == 2  # 1 -> 0.5 and 0.5 -> -1; 1 -> 1 is not a fall


def test_the_count_starts_where_the_reports_start():
    g = grid({"revenue": [0, 100, 90, 95]}, years=[2019, 2020, 2021, 2022], first=2020)
    out = falling_years(g, [2020, 2021, 2022], revenue, "falling_revenue_years")
    assert out.value == 1 and out.detail.get("years_used") == [2021, 2022]


def test_stability_is_the_sample_standard_deviation_with_the_minimum_and_the_maximum():
    out = stability("revenue_growth", vals([10, 20, 30, 40]))
    assert q(out["stdev"], 4) == D("12.9099")  # sqrt(500 / 3): n - 1 in the denominator
    assert q(out["stdev"], 4) != D("11.1803")  # sqrt(500 / 4): the population one is not used
    assert (out["min"].value, out["max"].value) == (10, 40)
    assert out["stdev"].detail.get("years_used") == [2020, 2021, 2022, 2023]
    assert out["min"].detail.get("years_used") == [2020, 2021, 2022, 2023]
    assert out["max"].detail.get("years_used") == [2020, 2021, 2022, 2023]


def test_stability_needs_three_values_and_all_of_them():
    few = stability("roic", vals([10, 20]))
    assert few["stdev"].reason == "insufficient_history:needs_3_values"
    hole = vals([10, 20, 30, 40])
    hole[1] = (2021, missing("roic@2021", "denominator<=0:average_invested_capital"))
    voided = stability("roic", hole)
    assert voided["min"].value is None and "roic@2021" in voided["min"].reason
    for gap in (*few.values(), *voided.values()):  # a gap used no year
        assert gap.detail.get("years_used") == []


def test_the_shares_trend_is_the_growth_of_the_diluted_weighted_shares():
    g = grid({"shares_diluted": [1000, 950]}, years=[2022, 2023])
    assert yoy(g, 2023, shares_diluted, "shares").value == D("-0.05")


def test_trim_history_drops_only_the_leading_years_without_a_report():
    short = missing("a", "insufficient_history:x@2018")
    keep = missing("b", "not_tagged")
    series = [(2019, short), (2020, Val("c", D(1), Status.OFFICIAL)), (2021, keep)]
    assert [y for y, _ in trim_history(series)] == [2020, 2021]
    assert [y for y, _ in trim_history([(2019, keep), (2020, short)])] == [2019, 2020]
    leaf = missing("c", "no_filing_for_year")  # a figure of a year before the first report
    assert [y for y, _ in trim_history([(2018, leaf), (2019, short), (2020, keep)])] == [2020]


def test_a_falling_count_that_cannot_be_made_prints_no_years():
    g = grid({"revenue": [100, 90, None, 80, 120]}, years=list(range(2019, 2024)))
    out = falling_years(g, [2020, 2021, 2022, 2023], revenue, "falling_revenue_years")
    assert out.value is None and out.detail.get("years_used") == []
    one = grid({"revenue": [0, 100]}, years=[2019, 2020], first=2020)
    gap = falling_years(one, [2020], revenue, "falling_revenue_years")
    assert (gap.value, gap.status) == (None, Status.MISSING)
    assert gap.reason == "insufficient_history:falling_revenue_years"
    assert gap.detail.get("years_used") == []


def test_stability_from_exactly_three_values_is_computed():
    assert stability("x", vals([10, 20, 30]))["stdev"].value == 10


def test_stability_drops_the_leading_years_without_a_report():
    short = missing("x", "insufficient_history:x@2018")
    series = [(2018, short), (2019, short), *vals([10, 11, 12], start=2020)]
    out = stability("x", series)
    assert out["stdev"].value == 1 and out["stdev"].detail.get("years_used") == [2020, 2021, 2022]


def test_the_ebit_series_reads_the_ebit():
    g = grid({"ebit": [100, 150]}, years=[2022, 2023])
    assert yoy(g, 2023, ebit, "ebit").value == D("0.5")


def test_a_count_over_no_years_or_a_cagr_over_no_span_is_a_usage_error():
    g = grid({"revenue": [100, 110]}, years=[2022, 2023])
    with pytest.raises(ValueError, match="at least one year"):
        falling_years(g, [], revenue, "falling_revenue_years")
    with pytest.raises(ValueError, match="positive"):
        cagr(g, 2023, 0, revenue, "revenue")


def test_the_cagr_over_one_year_is_the_growth_and_a_negative_span_is_refused():
    g = grid({"revenue": [100, 110]}, years=[2022, 2023])
    assert q(cagr(g, 2023, 1, revenue, "revenue")) == D("0.1")
    with pytest.raises(ValueError, match="positive"):
        cagr(g, 2023, -1, revenue, "revenue")


def test_a_falling_count_over_exactly_one_comparison_is_a_figure():
    g = grid({"revenue": [100, 90]}, years=[2022, 2023])
    out = falling_years(g, [2023], revenue, "falling_revenue_years")
    assert out.value == 1 and out.detail.get("years_used") == [2023]
