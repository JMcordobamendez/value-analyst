"""The yield of one year and the range of the last years, on cells written by hand."""

from decimal import Decimal

from valor.calc import NotMeaningful, calc, missing
from valor.metrics.market import RANGE_MIN, RANGE_YEARS, year_yield, yield_range
from valor.model import Flag, Status

D = Decimal
EV = calc("adjusted_ev@2023", lambda: D(1000))


def flow(year, value):
    return calc(f"f@{year}", lambda: D(value))


def gap(year):
    return missing(f"f@{year}", "missing_input:net_profit")


def flows(**by_year):
    return {int(y[1:]): flow(int(y[1:]), v) if v is not None else gap(int(y[1:]))
            for y, v in by_year.items()}


def test_the_constants_are_the_ones_of_the_spec():
    assert (RANGE_YEARS, RANGE_MIN) == (5, 3)


def test_the_yield_of_a_year_names_the_year():
    got = year_yield("y", flow(2023, 150), 2023, EV)
    assert got.value == D("0.15")
    assert got.detail["fiscal_year"] == 2023 and got.detail["years_used"] == [2023]


def test_the_yield_of_a_flow_without_figure_is_the_gap_and_names_no_year():
    got = year_yield("y", gap(2023), 2023, EV)
    assert got.value is None and "fiscal_year" not in got.detail


def test_the_range_is_the_lowest_and_the_highest_of_the_last_five_years_with_their_years():
    low, high = yield_range("lo", "hi", flows(y2018=1, y2019=100, y2020=150, y2021=120, y2022=80,
                                              y2023=140), EV)
    assert (low.name, high.name) == ("lo", "hi")
    assert (low.value, high.value) == (D("0.08"), D("0.15"))
    assert (low.detail["fiscal_year"], high.detail["fiscal_year"]) == (2022, 2020)
    assert low.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]  # 2018 is outside the five
    assert "window" not in low.detail and Flag.JUDGEMENT not in low.flags


def test_a_judged_window_widens_the_range_marks_it_and_says_its_size():
    values = dict(y2015=10, y2016=10, y2017=100, y2018=150, y2019=120, y2020=80, y2021=140, y2022=90,
                  y2023=110)
    low, high = yield_range("lo", "hi", flows(**values), EV, size=7, judged=True)
    assert (low.value, high.value) == (D("0.08"), D("0.15"))  # the two years of 10 are outside the 7
    assert low.detail["years_used"] == [2017, 2018, 2019, 2020, 2021, 2022, 2023]
    assert low.detail["window"] == 7 and Flag.JUDGEMENT in low.flags and Flag.JUDGEMENT in high.flags


def test_a_year_without_a_figure_is_left_out_and_the_years_used_say_so():
    low, high = yield_range("lo", "hi", flows(y2019=100, y2020=150, y2021=None, y2022=80, y2023=140), EV)
    assert low.detail["years_used"] == [2019, 2020, 2022, 2023]
    assert (low.value, high.value) == (D("0.08"), D("0.15"))


def test_two_years_with_a_figure_are_not_a_range():
    low, high = yield_range("lo", "hi", flows(y2019=None, y2020=None, y2021=None, y2022=80, y2023=140), EV)
    for cell, name in ((low, "lo"), (high, "hi")):
        assert cell.value is None and cell.name == name and cell.detail["years_used"] == []
        assert cell.reason == "insufficient_history:needs_3_meaningful_years"


def test_three_years_with_a_figure_are_a_range():
    low, high = yield_range("lo", "hi", flows(y2019=None, y2020=None, y2021=100, y2022=80, y2023=140), EV)
    assert (low.value, high.value) == (D("0.08"), D("0.14"))


def test_an_ev_that_is_not_positive_is_the_reason_of_the_range_and_not_the_history():
    low, high = yield_range("lo", "hi", flows(y2021=100, y2022=80, y2023=140),
                            calc("adjusted_ev@2023", lambda: D(-5)))
    for cell in (low, high):
        assert cell.value is None and cell.status == Status.NOT_MEANINGFUL
        assert cell.reason == "denominator<=0:adjusted_ev"


def test_an_ev_that_is_a_gap_is_the_reason_of_the_range_and_not_the_history():
    low, _ = yield_range("lo", "hi", flows(y2021=100, y2022=80, y2023=140),
                         missing("adjusted_ev@2023", "missing_input:price"))
    assert low.value is None and not str(low.reason).startswith("insufficient_history")


def meaningless(year):
    def fn():
        raise NotMeaningful("denominator<=0:net_profit")
    return calc(f"f@{year}", fn)


def test_a_negative_flow_is_a_negative_yield_inside_the_range_and_can_be_its_low_end():
    low, high = yield_range("lo", "hi", flows(y2019=-50, y2020=100, y2021=150, y2022=80, y2023=140), EV)
    assert (low.value, high.value) == (D("-0.05"), D("0.15"))
    assert (low.detail["fiscal_year"], high.detail["fiscal_year"]) == (2019, 2021)
    assert low.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]


def test_a_negative_flow_in_the_middle_does_not_move_the_ends():
    low, high = yield_range("lo", "hi", flows(y2019=100, y2020=-30, y2021=150, y2022=80, y2023=140), EV)
    assert (low.value, high.value) == (D("-0.03"), D("0.15"))
    assert low.detail["fiscal_year"] == 2020


def test_a_zero_flow_counts_as_a_year_and_is_a_zero_yield():
    low, high = yield_range("lo", "hi", flows(y2021=0, y2022=80, y2023=140), EV)
    assert (low.value, high.value) == (D("0"), D("0.14"))
    assert low.detail["years_used"] == [2021, 2022, 2023] and low.detail["fiscal_year"] == 2021


def test_a_gap_and_a_figure_without_meaning_are_both_left_out_but_a_zero_is_not():
    cells = {2019: gap(2019), 2020: meaningless(2020), 2021: flow(2021, 0), 2022: flow(2022, 80),
             2023: flow(2023, 140)}
    low, high = yield_range("lo", "hi", cells, EV)
    assert low.detail["years_used"] == [2021, 2022, 2023] and high.detail["years_used"] == [2021, 2022, 2023]
    assert (low.value, high.value) == (D("0"), D("0.14"))


def test_three_years_of_five_make_a_range_and_two_do_not_whatever_the_cause_of_the_others():
    three = {2019: gap(2019), 2020: meaningless(2020), 2021: flow(2021, 100), 2022: flow(2022, 80),
             2023: flow(2023, 140)}
    low, high = yield_range("lo", "hi", three, EV)
    assert (low.value, high.value) == (D("0.08"), D("0.14"))
    two = {**three, 2021: meaningless(2021)}
    for cell in yield_range("lo", "hi", two, EV):
        assert cell.value is None and cell.reason == "insufficient_history:needs_3_meaningful_years"
        assert cell.status == Status.MISSING and cell.detail == {"years_used": []}


def test_fewer_than_five_stored_years_are_all_used_and_say_so():
    low, high = yield_range("lo", "hi", flows(y2021=100, y2022=80, y2023=140), EV)
    assert low.detail["years_used"] == [2021, 2022, 2023] == high.detail["years_used"]
    assert (low.detail["fiscal_year"], high.detail["fiscal_year"]) == (2022, 2023)
    two = yield_range("lo", "hi", flows(y2022=80, y2023=140), EV)
    assert all(c.reason == "insufficient_history:needs_3_meaningful_years" for c in two)


def test_a_judged_window_larger_or_smaller_than_five_marks_both_ends_and_says_its_size():
    values = flows(y2016=60, y2017=100, y2018=150, y2019=120, y2020=80, y2021=140, y2022=90, y2023=110)
    for size, years, lowest, highest in ((3, [2021, 2022, 2023], D("0.09"), D("0.14")),
                                         (8, list(range(2016, 2024)), D("0.06"), D("0.15"))):
        low, high = yield_range("lo", "hi", values, EV, size=size, judged=True)
        assert (low.value, high.value) == (lowest, highest), size
        for cell in (low, high):
            assert cell.detail["window"] == size and Flag.JUDGEMENT in cell.flags, size
            assert cell.detail["years_used"] == years, size


def test_without_a_judged_window_neither_end_is_marked_nor_says_a_window():
    low, high = yield_range("lo", "hi", flows(y2019=100, y2020=150, y2021=120, y2022=80, y2023=140), EV)
    for cell in (low, high):
        assert "window" not in cell.detail and Flag.JUDGEMENT not in cell.flags
        assert cell.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]


def test_a_tie_between_two_years_goes_to_the_earliest():
    low, high = yield_range("lo", "hi", flows(y2019=80, y2020=100, y2021=80, y2022=150, y2023=150), EV)
    assert (low.detail["fiscal_year"], high.detail["fiscal_year"]) == (2019, 2022)


def test_an_ev_that_is_a_gap_or_not_positive_is_the_reason_at_both_ends_even_with_little_history():
    for ev, reason, status in ((missing("adjusted_ev@2023", "missing_input:price"), "missing_input:price",
                                Status.MISSING),
                               (calc("adjusted_ev@2023", lambda: D(0)), "denominator<=0:adjusted_ev",
                                Status.NOT_MEANINGFUL)):
        for cells in (flows(y2021=100, y2022=80, y2023=140), flows(y2022=80, y2023=140)):
            for cell in yield_range("lo", "hi", cells, ev):
                assert cell.value is None and cell.reason == reason and cell.status == status
                assert cell.detail == {"years_used": []}


def test_the_yield_of_a_year_with_a_zero_flow_is_zero_and_names_the_year():
    got = year_yield("y", flow(2023, 0), 2023, EV)
    assert got.value == D("0") and got.detail["fiscal_year"] == 2023


def test_the_yield_of_a_year_over_an_ev_that_is_not_positive_has_no_year():
    got = year_yield("y", flow(2023, 150), 2023, calc("adjusted_ev@2023", lambda: D(-5)))
    assert got.value is None and got.reason == "denominator<=0:adjusted_ev"
    assert "fiscal_year" not in got.detail
