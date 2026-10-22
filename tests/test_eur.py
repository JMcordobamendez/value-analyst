from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from metric_support import C, grid

from valor.calc import Grid
from valor.fx import FxBook
from valor.metrics.eur import at_date_eur, balance_eur, fiscal_span, flow_eur
from valor.model import Fact, Flag, Source, Status

D = Decimal


def alternating():
    """52 weekly rows from 4 January 2023, rate 1 and 2 in turn: the mean is exactly 1.5 and the
    last one (27 December, row 51) is a 2."""
    rows = [(date(2023, 1, 4) + timedelta(days=7 * k), D(1 + k % 2)) for k in range(52)]
    return FxBook({"USD": rows})


def g():
    return grid({"revenue": [100, 150], "cash": [10, 200]}, years=[2022, 2023])


def dated(spans, value=100):
    """A grid of one flow line whose years end (and start) on the given ISO dates:
    ``{year: (start or None, end)}``."""
    return Grid([Fact("t", "revenue", y, end, Source.SEC_XBRL, Status.OFFICIAL, value=D(value),
                      unit="USD", currency="USD", period_start=start)
                 for y, (start, end) in spans.items()])


def weekly(first, count, rate=1):
    return FxBook({"USD": [(first + timedelta(days=7 * k), D(rate)) for k in range(count)]})


def test_the_fiscal_span_starts_the_day_after_the_previous_balance_sheet():
    assert fiscal_span(g(), 2023) == (date(2023, 1, 1), date(2023, 12, 31))
    # a leap year is 366 days: the start is the day after the previous date, not end - 364
    leap = dated({2022: (None, "2022-12-31"), 2023: (None, "2023-12-31"),
                  2024: (None, "2024-12-31")})
    assert fiscal_span(leap, 2024) == (date(2024, 1, 1), date(2024, 12, 31))
    # a 52/53 week year: the previous date is the one that counts, not the year before it
    weeks = dated({2021: (None, "2021-03-31"), 2022: (None, "2022-10-02"),
                   2023: (None, "2023-10-01")})
    assert fiscal_span(weeks, 2023) == (date(2022, 10, 3), date(2023, 10, 1))


def test_the_first_year_starts_where_its_own_figures_say_and_otherwise_has_no_span():
    first = dated({2023: ("2023-07-01", "2023-12-31")})
    assert fiscal_span(first, 2023) == (date(2023, 7, 1), date(2023, 12, 31))
    # no previous date and no start in the facts: nothing is guessed
    assert fiscal_span(g(), 2022) is None
    assert fiscal_span(g(), 2030) is None


def test_a_span_that_would_end_before_it_starts_is_no_span():
    same = dated({2022: (None, "2022-12-31"), 2023: (None, "2022-12-31")})
    assert fiscal_span(same, 2023) is None
    one_day = dated({2022: (None, "2022-12-30"), 2023: (None, "2022-12-31")})
    assert fiscal_span(one_day, 2023) == (date(2022, 12, 31), date(2022, 12, 31))


def test_a_flow_is_converted_at_the_average_rate_of_the_fiscal_year():
    got = flow_eur(g(), 2023, g().v("revenue", 2023), "USD", alternating())
    assert got.value == D(100)  # 150 USD / 1.5
    assert got.mark == "Q" and got.name == "revenue@2023_eur"
    assert got.notes == ("fx:USD:average 2023-01-01..2023-12-31",)


def test_a_balance_is_converted_at_the_closing_rate_of_the_balance_sheet_date():
    got = balance_eur(g(), 2023, g().v("cash", 2023), "USD", alternating())
    assert got.value == D(100)  # 200 USD / 2 (the last row, 27 December)
    assert got.notes == ("fx:USD:closing 2023-12-27",)


def test_the_reporting_currency_euro_is_not_converted_or_marked():
    got = flow_eur(g(), 2023, g().v("revenue", 2023), "EUR", FxBook({}))
    assert got.value == D(150) and got.mark == "✓" and got.notes == ()


def test_without_a_rate_or_a_currency_the_figure_is_missing_and_says_why():
    nofx = flow_eur(g(), 2023, g().v("revenue", 2023), "USD", FxBook({}))
    assert nofx.value is None and nofx.reason.startswith("fx_unavailable:USD@2023-01-01")
    short = FxBook({"USD": [(date(2023, 1, 4), D(1)), (date(2023, 2, 4), D(1))]})
    assert flow_eur(g(), 2023, g().v("revenue", 2023), "USD", short).reason.startswith("fx_coverage")
    unknown = flow_eur(g(), 2023, g().v("revenue", 2023), None, FxBook({}))
    assert unknown.reason == "reporting_currency_unknown"


def test_a_figure_that_is_already_null_stays_as_it_was():
    absent = grid({"revenue": [100, None]}, years=[2022, 2023]).v("revenue", 2023)
    assert flow_eur(g(), 2023, absent, "USD", alternating()) is absent


def test_a_stale_closing_rate_gives_a_gap_that_says_so():
    old = FxBook({"USD": [(date(2023, 12, 1), D(2))]})
    got = balance_eur(g(), 2023, g().v("cash", 2023), "USD", old)
    assert got.value is None and got.reason == "fx_stale:USD@2023-12-31"


def test_a_year_without_a_balance_sheet_date_gives_a_gap():
    odd = grid({"revenue": [100, 150]}, years=[2022, 2023])
    val = odd.v("revenue", 2023)
    assert fiscal_span(odd, 2030) is None
    assert flow_eur(odd, 2030, val, "USD", alternating()).reason == "no_balance_sheet_date"
    assert balance_eur(odd, 2030, val, "USD", alternating()).reason == "no_balance_sheet_date"


def test_a_converted_figure_keeps_its_status_and_inputs():
    src = g().v("revenue", 2023)
    got = flow_eur(g(), 2023, src, "USD", alternating())
    assert got.status == src.status and got.inputs == src.inputs


def test_a_first_period_of_six_months_is_averaged_over_its_real_window():
    # rate 1 for the first half of the window, 3 in the second half: only the real window
    # (July to December) gives a mean of 2; a year of 364 days back would include earlier rows
    rows = [(date(2023, 1, 4) + timedelta(days=7 * k), D(9)) for k in range(26)]
    rows += [(date(2023, 7, 5) + timedelta(days=7 * k), D(1 if k < 13 else 3)) for k in range(26)]
    first = dated({2023: ("2023-07-01", "2023-12-31")}, value=200)
    got = flow_eur(first, 2023, first.v("revenue", 2023), "USD", FxBook({"USD": rows}))
    assert got.value == D(100)  # 200 USD / 2
    assert got.notes == ("fx:USD:average 2023-07-01..2023-12-31",)


def test_the_first_year_without_a_known_start_is_a_gap_not_an_estimate():
    got = flow_eur(g(), 2022, g().v("revenue", 2022), "USD", alternating())
    assert got.value is None and got.reason == "fiscal_start_unknown:2022"
    assert got.name == "revenue@2022_eur"


def test_an_inverted_span_is_a_gap_with_the_same_reason():
    same = dated({2022: (None, "2022-12-31"), 2023: (None, "2022-12-31")})
    got = flow_eur(same, 2023, same.v("revenue", 2023), "USD", alternating())
    assert got.value is None and got.reason == "fiscal_start_unknown:2023"


def test_a_leap_year_is_averaged_over_its_366_days():
    leap = dated({2023: (None, "2023-12-31"), 2024: (None, "2024-12-31")})
    got = flow_eur(leap, 2024, leap.v("revenue", 2024), "USD", weekly(date(2024, 1, 3), 52, 2))
    assert got.notes == ("fx:USD:average 2024-01-01..2024-12-31",)
    assert got.value == D(50)


def test_the_flags_status_and_notes_of_the_source_travel_with_the_conversion():
    restated = grid({"revenue": [100, C(150, flags=(Flag.RESTATED,))]}, years=[2022, 2023])
    got = flow_eur(restated, 2023, restated.v("revenue", 2023), "USD", alternating())
    assert got.mark == "QR" and got.value == D(100)
    shaky = grid({"revenue": [100, C(150, status=Status.OFFICIAL_INCONSISTENT)]},
                 years=[2022, 2023])
    assert flow_eur(shaky, 2023, shaky.v("revenue", 2023), "USD", alternating()).mark == "Q!"
    noted = replace(g().v("cash", 2023), notes=("assumed_zero:cash@2023",))
    got = balance_eur(g(), 2023, noted, "USD", alternating())
    assert got.notes == ("assumed_zero:cash@2023", "fx:USD:closing 2023-12-27")


def test_every_gap_is_named_after_the_euro_figure():
    val = g().v("revenue", 2023)
    assert flow_eur(g(), 2023, val, None, FxBook({})).name == "revenue@2023_eur"
    assert flow_eur(g(), 2023, val, "USD", FxBook({})).name == "revenue@2023_eur"
    assert balance_eur(g(), 2030, val, "USD", FxBook({})).name == "revenue@2023_eur"
    assert balance_eur(g(), 2023, val, "USD", FxBook({})).reason == "fx_unavailable:USD@2023-12-31"


def test_the_measured_start_wins_over_the_previous_balance_date():
    # the year-end moved from March to December: 2023 starts on 1 January, not after the old date
    moved = dated({2022: (None, "2022-03-31"), 2023: ("2023-01-01", "2023-12-31")}, value=200)
    assert fiscal_span(moved, 2023) == (date(2023, 1, 1), date(2023, 12, 31))
    rows = [(date(2022, 4, 6) + timedelta(days=7 * k), D(9)) for k in range(39)]
    rows += [(date(2023, 1, 4) + timedelta(days=7 * k), D(2)) for k in range(52)]
    got = flow_eur(moved, 2023, moved.v("revenue", 2023), "USD", FxBook({"USD": rows}))
    assert got.value == D(100) and got.mark == "Q"
    assert got.notes == ("fx:USD:average 2023-01-01..2023-12-31", "fiscal_year_change:2023")


def test_a_measured_start_that_agrees_with_the_previous_date_adds_no_note():
    same = dated({2022: (None, "2022-12-31"), 2023: ("2023-01-01", "2023-12-31")}, value=150)
    got = flow_eur(same, 2023, same.v("revenue", 2023), "USD", alternating())
    assert got.value == D(100)
    assert got.notes == ("fx:USD:average 2023-01-01..2023-12-31",)


def test_the_guard_holds_on_every_path():
    # measured start after the end: a gap, not a window
    late = dated({2023: ("2024-01-01", "2023-12-31")})
    assert fiscal_span(late, 2023) is None
    got = flow_eur(late, 2023, late.v("revenue", 2023), "USD", alternating())
    assert got.reason == "fiscal_start_unknown:2023"
    # the previous date is not before this one, but the year's own start is known: it is used
    odd = dated({2022: (None, "2023-12-31"), 2023: ("2023-01-01", "2023-12-31")})
    assert fiscal_span(odd, 2023) == (date(2023, 1, 1), date(2023, 12, 31))
    got = flow_eur(odd, 2023, odd.v("revenue", 2023), "USD", alternating())
    assert got.notes[-1] == "fiscal_year_change:2023"


def test_the_change_note_is_only_for_a_conversion_that_used_a_window():
    moved = dated({2022: (None, "2022-03-31"), 2023: ("2023-01-01", "2023-12-31")})
    assert flow_eur(moved, 2023, moved.v("revenue", 2023), "EUR", FxBook({})).notes == ()
    assert balance_eur(moved, 2023, moved.v("revenue", 2023), "USD", alternating()).notes == (
        "fx:USD:closing 2023-12-27",)


def test_a_market_amount_uses_the_closing_rate_of_the_date_it_is_given():
    revenue = g().v("revenue", 2023)  # 150 USD
    got = at_date_eur(revenue, "USD", date(2023, 12, 20), alternating())
    assert got.value == D(150) and got.mark == "Q"  # the rate that day is 1
    assert got.notes == ("fx:USD:closing 2023-12-20",)
    assert at_date_eur(revenue, "USD", date(2023, 12, 27), alternating()).value == D(75)
    assert at_date_eur(revenue, "USD", None, alternating()).reason == "no_price_date"


def test_a_market_amount_that_is_already_a_gap_stays_that_gap_and_euros_are_left_alone():
    gap = g().v("revenue", 2030)
    assert at_date_eur(gap, "USD", date(2023, 12, 20), alternating()) is gap
    assert at_date_eur(gap, "USD", None, alternating()) is gap
    revenue = g().v("revenue", 2023)
    assert at_date_eur(revenue, "EUR", None, alternating()) is revenue
    assert at_date_eur(revenue, None, date(2023, 12, 20), alternating()).reason == \
        "reporting_currency_unknown"
