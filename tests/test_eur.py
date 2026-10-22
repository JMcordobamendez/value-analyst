from datetime import date, timedelta
from decimal import Decimal

from metric_support import grid

from valor.fx import FxBook
from valor.metrics.eur import balance_eur, fiscal_span, flow_eur

D = Decimal


def alternating():
    """52 weekly rows from 4 January 2023, rate 1 and 2 in turn: the mean is exactly 1.5 and the
    last one (27 December, row 51) is a 2."""
    rows = [(date(2023, 1, 4) + timedelta(days=7 * k), D(1 + k % 2)) for k in range(52)]
    return FxBook({"USD": rows})


def g():
    return grid({"revenue": [100, 150], "cash": [10, 200]}, years=[2022, 2023])


def test_the_fiscal_span_starts_the_day_after_the_previous_balance_sheet():
    assert fiscal_span(g(), 2023) == (date(2023, 1, 1), date(2023, 12, 31))
    # no previous year: 364 days back from the balance sheet date
    assert fiscal_span(g(), 2022) == (date(2022, 1, 1), date(2022, 12, 31))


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
