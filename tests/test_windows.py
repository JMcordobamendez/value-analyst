from decimal import Decimal

import pytest
from metric_support import C, facts_of

from valor.calc import Grid, Val, calc, missing
from valor.metrics import growth
from valor.metrics.windows import WINDOW_MIN, mean_meaningful, mean_over, normalised
from valor.model import NO_FILING_FOR_YEAR, Flag, Status

D = Decimal


def series(values: dict[int, object]) -> dict[int, Val]:
    out = {}
    for year, value in values.items():
        name = f"fcf@{year}"
        out[year] = (value if isinstance(value, Val) else
                     Val(name, D(value), Status.OFFICIAL, inputs=(name,)))
    return out


def test_the_mean_over_a_window_prints_the_years_it_used():
    out = mean_over("m", list(series({2021: 10, 2022: 20, 2023: 30}).items()))
    assert out.value == 20 and out.detail["years_used"] == [2021, 2022, 2023]


def test_the_last_five_years_and_the_full_period_are_both_given():
    per_year = series({y: (y - 2013) * 10 for y in range(2014, 2024)})  # 10, 20 ... 100
    out = normalised("fcf", per_year)
    assert out["last5"].value == 80  # 60, 70, 80, 90, 100
    assert out["last5"].detail["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert out["full"].value == 55 and len(out["full"].detail["years_used"]) == 10
    assert "judgement" not in out


def test_with_fewer_than_five_years_the_last_five_are_all_there_are():
    out = normalised("fcf", series({2021: 10, 2022: 20, 2023: 60}))
    assert out["last5"].value == 30 and out["last5"].detail["years_used"] == [2021, 2022, 2023]


def test_years_before_the_first_report_shorten_the_window_but_a_gap_in_the_middle_voids_it():
    short = {2019: missing("fcf@2019", "insufficient_history:ppe_net@2018"), 2020: 10, 2021: 20,
             2022: 30, 2023: 40}
    out = normalised("fcf", series(short))
    assert out["full"].value == 25 and out["full"].detail["years_used"] == [2020, 2021, 2022, 2023]
    hole = {2019: 10, 2020: missing("fcf@2020", "missing_input:cfo@2020(not_tagged)"),
            2021: 20, 2022: 30, 2023: 40}
    voided = normalised("fcf", series(hole))
    assert voided["last5"].value is None
    assert voided["last5"].reason == "missing_input:cfo@2020(not_tagged)"


def test_a_series_with_no_year_at_all_is_a_short_history():
    out = mean_over("m", [(2023, missing("fcf@2023", "insufficient_history:ppe_net@2022"))])
    assert out.value is None and out.reason.startswith("insufficient_history")


def test_the_judgement_window_is_flagged_and_has_a_minimum_of_seven_years():
    per_year = series({y: (y - 2013) * 10 for y in range(2014, 2024)})
    out = normalised("fcf", per_year, judgement=8)
    assert out["judgement"].value == 65 and Flag.JUDGEMENT in out["judgement"].flags
    assert out["judgement"].detail["years_used"] == list(range(2016, 2024))
    assert WINDOW_MIN == 7
    with pytest.raises(ValueError, match="at least 7"):
        normalised("fcf", per_year, judgement=6)


def test_a_judgement_window_of_exactly_seven_or_of_every_year_is_accepted():
    per_year = series({y: (y - 2013) * 10 for y in range(2014, 2024)})
    assert normalised("fcf", per_year, judgement=7)["judgement"].value == 70
    whole = normalised("fcf", per_year, judgement=10)["judgement"]
    assert whole.value == 55 and Flag.JUDGEMENT in whole.flags


def test_a_history_too_short_for_the_judgement_window_is_a_gap_not_an_error():
    per_year = series({y: 10 for y in range(2014, 2024)})
    out = normalised("fcf", per_year, judgement=11)["judgement"]
    assert out.value is None and out.reason.startswith("insufficient_history")
    assert Flag.JUDGEMENT not in out.flags and out.detail.get("years_used") == []
    five = series({y: 10 for y in range(2019, 2024)})
    assert normalised("fcf", five, judgement=7)["judgement"].value is None


def test_a_judgement_window_shortened_by_years_without_report_is_a_gap():
    keys = {y: missing(f"fcf@{y}", "insufficient_history:ppe_net@2017") for y in range(2014, 2018)}
    keys.update(series({y: 10 for y in range(2018, 2024)}))  # 6 real years, 10 keys
    out = normalised("fcf", keys, judgement=8)["judgement"]
    assert out.value is None and out.reason.startswith("insufficient_history")
    assert Flag.JUDGEMENT not in out.flags and out.detail.get("years_used") == []


def test_the_years_used_of_a_voided_window_are_none():
    hole = {2019: 10, 2020: missing("fcf@2020", "missing_input:cfo@2020(not_tagged)"),
            2021: 20, 2022: 30, 2023: 40}
    assert normalised("fcf", series(hole))["last5"].detail["years_used"] == []


def test_a_window_with_a_missing_fiscal_year_inside_is_a_named_gap():
    gappy = series({y: 10 for y in range(2012, 2024) if y not in (2015, 2020)})
    out = normalised("fcf", gappy, judgement=10)
    assert out["last5"].reason == "non_contiguous_years:fcf_last5(2020)"
    assert out["full"].reason == "non_contiguous_years:fcf_full(2015,2020)"
    assert out["judgement"].reason == "non_contiguous_years:fcf_window10(2015,2020)"
    for key in ("last5", "full", "judgement"):
        assert out[key].value is None and out[key].detail["years_used"] == []
        assert out[key].name == out[key].reason.split(":")[1].split("(")[0]


def test_exactly_one_missing_year_voids_the_windows_that_contain_it():
    one = series({y: 10 for y in range(2018, 2024) if y != 2020})
    out = normalised("fcf", one)
    assert out["last5"].value is None and out["full"].value is None
    assert out["last5"].reason == "non_contiguous_years:fcf_last5(2020)"


def test_a_missing_year_outside_a_window_does_not_void_it():
    outside = series({y: 10 for y in range(2012, 2024) if y != 2015})
    out = normalised("fcf", outside, judgement=7)
    assert out["last5"].value == 10 and out["last5"].detail["years_used"] == list(range(2019, 2024))
    assert out["judgement"].value == 10 and Flag.JUDGEMENT in out["judgement"].flags
    assert out["full"].value is None and out["full"].reason == "non_contiguous_years:fcf_full(2015)"


def test_the_gap_reads_downstream_under_the_name_of_its_window():
    gappy = series({y: 10 for y in range(2012, 2024) if y != 2015})
    downstream = calc("x", lambda a: a, normalised("fcf", gappy)["full"])
    assert downstream.reason.startswith("missing_input:fcf_full(non_contiguous_years:")


def test_a_null_inside_a_judgement_window_keeps_its_own_reason():
    hole = {y: 10 for y in range(2014, 2024)}
    hole[2018] = missing("fcf@2018", "missing_input:cfo@2018(not_tagged)")
    out = normalised("fcf", series(hole), judgement=8)["judgement"]
    assert out.value is None and out.reason == "missing_input:cfo@2018(not_tagged)"
    assert out.detail["years_used"] == []


def test_a_series_that_is_all_short_history_used_no_year():
    out = mean_over("m", [(2023, missing("fcf@2023", "insufficient_history:ppe_net@2022"))])
    assert out.detail.get("years_used") == []


def test_a_judgement_window_over_no_years_at_all_is_a_gap_that_prints_no_years():
    out = normalised("fcf", {}, judgement=7)
    assert out["judgement"].value is None
    assert out["judgement"].reason == "insufficient_history:fcf_window7"
    assert out["judgement"].detail["years_used"] == []
    assert out["last5"].reason == "insufficient_history:fcf_last5"
    assert out["last5"].detail["years_used"] == []


def test_a_mean_of_a_ratio_leaves_out_the_years_in_which_it_means_nothing_and_says_so():
    nm = Val("roic@2021", None, Status.NOT_MEANINGFUL, "input_not_meaningful:tax_rate@2021(x)")
    pairs = [(2019, Val("roic@2019", D("0.10"), Status.OFFICIAL)),
             (2020, Val("roic@2020", D("0.20"), Status.OFFICIAL)), (2021, nm),
             (2022, Val("roic@2022", D("0.30"), Status.OFFICIAL))]
    out = mean_meaningful("roic_avg", pairs)
    assert out.value == D("0.2") and Flag.JUDGEMENT in out.flags
    assert out.detail == {"years_used": [2019, 2020, 2022], "years_left_out": [2021]}
    assert out.notes == ("left_out:2021",)


def test_a_mean_of_a_ratio_is_still_voided_by_a_real_gap_and_needs_three_years():
    ok = [(y, Val(f"r@{y}", D(y - 2018), Status.OFFICIAL)) for y in (2019, 2020, 2021)]
    clean = mean_meaningful("r", ok)
    assert clean.value == 2 and not clean.flags and clean.detail["years_left_out"] == []
    gap = [*ok[:2], (2021, missing("r@2021", "missing_input:ebit@2021(not_tagged)"))]
    voided = mean_meaningful("r", gap)
    assert voided.reason == "missing_input:ebit@2021(not_tagged)"
    assert voided.detail.get("years_used") == []
    short = mean_meaningful("r", ok[:2])
    assert short.reason == "insufficient_history:needs_3_meaningful_years"
    assert short.detail.get("years_used") == []


def test_a_mean_of_a_ratio_ignores_the_years_before_the_first_report():
    early = missing("r@2018", "insufficient_history:r@2018")
    pairs = [(2018, early)] + [(y, Val(f"r@{y}", D(y - 2018), Status.OFFICIAL))
                               for y in (2019, 2020, 2021)]
    out = mean_meaningful("r", pairs)
    assert out.value == 2 and out.detail == {"years_used": [2019, 2020, 2021],
                                             "years_left_out": []}


def test_a_real_gap_names_itself_before_the_count_of_years_is_judged():
    ok = (2019, Val("r@2019", D(1), Status.OFFICIAL))
    gap = (2020, missing("r@2020", "missing_input:ebit@2020(not_tagged)"))
    out = mean_meaningful("r", [ok, gap])
    assert out.reason == "missing_input:ebit@2020(not_tagged)"


def test_a_mean_of_a_ratio_whose_every_year_means_nothing_says_so():
    nm = [(2019 + i, Val(f"r@{2019 + i}", None, Status.NOT_MEANINGFUL, "denominator<=0:pretax"))
          for i in range(4)]
    out = mean_meaningful("roic_avg", nm)
    assert out.status == Status.NOT_MEANINGFUL and out.value is None
    assert out.reason == "all_years_not_meaningful" and out.detail == {"years_used": []}
    # one meaningful year among them is a shortage of years; an empty series likewise
    one = [(2018, Val("r@2018", D(1), Status.OFFICIAL)), *nm]
    assert mean_meaningful("roic_avg", one).reason == "insufficient_history:needs_3_meaningful_years"
    assert mean_meaningful("roic_avg", []).reason == "insufficient_history:needs_3_meaningful_years"


def test_the_all_not_meaningful_boundary_in_a_mean_is_one_year_and_no_meaningful_one():
    def nm(start, count):
        return [(y, Val(f"r@{y}", None, Status.NOT_MEANINGFUL, "denominator<=0:pretax"))
                for y in range(start, start + count)]
    ok = [(y, Val(f"r@{y}", D(1), Status.OFFICIAL)) for y in (2019, 2020)]
    for count in (1, 2, 3):
        out = mean_meaningful("m", nm(2019, count))
        assert out.status == Status.NOT_MEANINGFUL and out.reason == "all_years_not_meaningful", count
    for series in ([*ok[:1], *nm(2020, 1)], [*ok, *nm(2021, 1)], [*ok[:1], *nm(2020, 3)]):
        out = mean_meaningful("m", series)
        assert out.status == Status.MISSING
        assert out.reason == "insufficient_history:needs_3_meaningful_years"


def growth_pairs():
    """Revenue growth 2019-2023 of a company with no filing for 2021: 2019 has no prior year at
    all (a short history), 2022 would need the filing that is missing."""
    lines = {"revenue": {2018: C(None, reason=NO_FILING_FOR_YEAR), 2019: 10, 2020: 11,
                         2021: C(None, reason=NO_FILING_FOR_YEAR), 2022: 13, 2023: 14}}
    g = Grid(facts_of(lines, years=[2018, 2019, 2020, 2021, 2022, 2023]))
    assert g.years == [2019, 2020, 2022, 2023]
    return [(y, growth.yoy(g, y, growth.revenue, "revenue")) for y in g.years]


def test_a_missing_filing_in_the_middle_of_a_window_is_named_not_called_a_short_history():
    pairs = growth_pairs()
    assert pairs[0][1].reason == "insufficient_history:revenue@2018"  # 2019: truly no history
    out = mean_over("growth_mean", pairs)
    assert out.value is None and out.reason == "filing_missing:revenue@2021"
    assert out.detail == {"years_used": []}


def test_a_missing_filing_voids_an_average_of_a_ratio_too():
    out = mean_meaningful("growth_avg", growth_pairs())
    assert out.value is None and out.reason == "filing_missing:revenue@2021"


def test_a_missing_filing_right_after_the_short_history_is_not_trimmed_away():
    lines = {"revenue": {2018: C(None, reason=NO_FILING_FOR_YEAR), 2019: 10,
                         2020: C(None, reason=NO_FILING_FOR_YEAR), 2021: 12, 2022: 13, 2023: 14}}
    g = Grid(facts_of(lines, years=[2018, 2019, 2020, 2021, 2022, 2023]))
    pairs = [(y, growth.yoy(g, y, growth.revenue, "revenue")) for y in g.years]
    assert g.years == [2019, 2021, 2022, 2023]
    assert pairs[0][1].reason == "insufficient_history:revenue@2018"  # trimmed: a short history
    assert pairs[1][1].reason == "filing_missing:revenue@2020"  # kept: it voids the window
    out = mean_over("growth_mean", pairs)
    assert out.value is None and out.reason == "filing_missing:revenue@2020"
