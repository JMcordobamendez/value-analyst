from decimal import Decimal
from functools import partial

import pytest
from metric_support import C, grid, q

from valor.analysis import GROWTH_SERIES, YEARLY
from valor.calc import Val, missing
from valor.chart import load_chart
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
from valor.model import NO_FILING_FOR_YEAR, Flag, Status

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


def test_a_year_that_means_nothing_is_left_out_of_the_stability_and_listed():
    series = vals([10, 20, 30, 40])
    series[1] = (2021, missing("roic@2021", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    out = stability("roic", series)
    assert q(out["stdev"], 4) == D("15.2753")  # 10, 30, 40: mean 26.67, sqrt(466.67 / 2)
    assert (out["min"].value, out["max"].value) == (10, 40)
    for part in out.values():
        assert part.detail == {"years_used": [2020, 2022, 2023], "years_left_out": [2021]}
        assert Flag.JUDGEMENT in part.flags and part.notes == ("left_out:2021",)
    # nothing left out: no mark, an empty list
    clean = stability("roic", vals([10, 20, 30]))
    assert clean["min"].detail["years_left_out"] == [] and not clean["min"].flags
    # two meaningful years are too few, and the reason says which kind
    thin = vals([10, 20, 30, 40])
    thin[0] = (2020, missing("roic@2020", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    thin[3] = (2023, missing("roic@2023", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    assert stability("roic", thin)["stdev"].reason == "insufficient_history:needs_3_meaningful_values"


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


def test_a_real_gap_among_the_years_is_named_even_when_other_years_mean_nothing():
    series = vals([10, 20, 30, 40])
    series[0] = (2020, missing("roic@2020", "no_data"))
    series[1] = (2021, missing("roic@2021", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    series[2] = (2022, missing("roic@2022", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))
    out = stability("roic", series)
    assert "roic@2020" in out["min"].reason and out["min"].status == Status.MISSING


def test_a_series_in_which_every_year_means_nothing_is_not_meaningful_not_short_of_history():
    series = [(2020 + i, missing(f"roic@{2020 + i}", "denominator<=0:pretax_profit",
                                 Status.NOT_MEANINGFUL)) for i in range(4)]
    out = stability("roic", series)
    for part in out.values():
        assert part.status == Status.NOT_MEANINGFUL and part.value is None
        assert part.reason == "all_years_not_meaningful"
        assert part.detail == {"years_used": []}


def nm(year):
    return (year, missing(f"roic@{year}", "denominator<=0:pretax_profit", Status.NOT_MEANINGFUL))


def test_a_gap_is_named_wherever_it_sits_among_the_remaining_years():
    ok, gap = vals([10])[0], (2021, missing("roic@2021", "no_data"))
    out = stability("roic", [ok, gap, nm(2022), nm(2023)])
    assert out["min"].status == Status.MISSING and "roic@2021" in out["min"].reason


def test_one_meaningful_year_among_the_left_out_ones_is_short_history_not_all_nm():
    out = stability("roic", [vals([10])[0], nm(2021), nm(2022), nm(2023)])
    for part in out.values():
        assert part.status == Status.MISSING
        assert part.reason == "insufficient_history:needs_3_meaningful_values"


def test_an_empty_series_is_short_history_not_all_nm():
    out = stability("roic", [])
    for part in out.values():
        assert part.status == Status.MISSING
        assert part.reason == "insufficient_history:needs_3_values"


def test_the_all_not_meaningful_boundary_in_the_stability_is_one_year_and_no_meaningful_one():
    for count in (1, 2, 3):
        out = stability("roic", [nm(2020 + i) for i in range(count)])
        for part in out.values():
            assert part.status == Status.NOT_MEANINGFUL, count
            assert part.reason == "all_years_not_meaningful", count
    ok = vals([10, 20])
    for series in ([ok[0], nm(2021)], [*ok, nm(2022)], [ok[0], nm(2021), nm(2022), nm(2023)]):
        out = stability("roic", series)
        for part in out.values():
            assert part.status == Status.MISSING
            assert part.reason == "insufficient_history:needs_3_meaningful_values"


def test_a_year_with_no_report_voids_the_count_instead_of_comparing_across_it():
    # 2017 -> 2019 is not "the year before": 2019 fell below 2017 only by skipping a year
    g = grid({"revenue": {2016: 100, 2017: 100, 2018: C(None, reason=NO_FILING_FOR_YEAR),
                          2019: 90, 2020: 95}}, years=[2016, 2017, 2018, 2019, 2020])
    assert g.years == [2016, 2017, 2019, 2020]
    out = falling_years(g, [2017, 2019, 2020], revenue, "falling_revenue_years")
    assert (out.value, out.reason) == (None, "filing_missing:revenue@2018")
    assert out.detail == {"years_used": []}


RESTATED_EVENT = [{"id": "restated_basis", "first_fiscal_year": 2022, "lines": ["ebit"]}]


def test_growth_across_a_restated_basis_is_a_gap_for_its_lines_only():
    g = grid({"ebit": [10, 20, 34, 40], "revenue": [100, 90, 80, 70]},
             years=range(2020, 2024), events=RESTATED_EVENT)
    for found in (yoy(g, 2022, ebit, "ebit"), cagr(g, 2023, 3, ebit, "ebit"),
                  falling_years(g, [2021, 2022, 2023], ebit, "falling_ebit_years")):
        assert (found.value, found.reason) == (None, "restated_basis:2022"), found
    assert yoy(g, 2023, ebit, "ebit").value is not None  # both restated
    assert yoy(g, 2021, ebit, "ebit").value == 1  # both as published
    assert cagr(g, 2023, 3, revenue, "revenue").value is not None
    assert falling_years(g, [2021, 2022, 2023], revenue, "falling_revenue_years").value == 3


def test_every_growth_series_of_the_analysis_declares_its_lines():
    used = [*GROWTH_SERIES.values(),
            *(fn.keywords["series"] for group in YEARLY.values() for fn in group.values()
              if isinstance(fn, partial) and "series" in fn.keywords)]
    chart = set(load_chart().ids())
    for series in used:
        assert series.lines and set(series.lines) <= chart, series.__name__
