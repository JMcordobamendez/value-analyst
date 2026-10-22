from decimal import Decimal

import pytest

from valor.calc import Val, missing
from valor.metrics.windows import WINDOW_MIN, mean_over, normalised
from valor.model import Flag, Status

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
    assert Flag.JUDGEMENT not in out.flags and out.detail["years_used"] == []
    five = series({y: 10 for y in range(2019, 2024)})
    assert normalised("fcf", five, judgement=7)["judgement"].value is None


def test_a_judgement_window_shortened_by_years_without_report_is_a_gap():
    keys = {y: missing(f"fcf@{y}", "insufficient_history:ppe_net@2017") for y in range(2014, 2018)}
    keys.update(series({y: 10 for y in range(2018, 2024)}))  # 6 real years, 10 keys
    out = normalised("fcf", keys, judgement=8)["judgement"]
    assert out.value is None and out.reason.startswith("insufficient_history")
    assert Flag.JUDGEMENT not in out.flags


def test_the_years_used_of_a_voided_window_are_none():
    hole = {2019: 10, 2020: missing("fcf@2020", "missing_input:cfo@2020(not_tagged)"),
            2021: 20, 2022: 30, 2023: 40}
    assert normalised("fcf", series(hole))["last5"].detail["years_used"] == []


def test_the_windows_need_consecutive_fiscal_years():
    gappy = series({2015: 10, 2017: 10, 2019: 10, 2021: 10, 2022: 10, 2023: 10})
    out = normalised("fcf", gappy, judgement=7)
    for key in ("last5", "full", "judgement"):
        assert out[key].value is None
        assert out[key].reason == "non_contiguous_years:fcf(2016,2018,2020)"
        assert out[key].detail["years_used"] == []
