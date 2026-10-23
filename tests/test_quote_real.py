"""Shape tests on real quote responses, captured once by tools/capture_quotes.py.

They assert what cannot change from one day to the next; the prices themselves are checked on
hand-built bodies in test_quote.py. The ``demo`` key may serve a frozen sample, so the recency of
the data is not asserted either."""

import os
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

from valor.quote import parse_alphavantage_daily, parse_alphavantage_previous_close

QUOTES = Path(__file__).parent / "golden" / "quotes"


def captured(name):
    path = QUOTES / name
    if not path.is_file():
        message = f"no {name}: run `python tools/capture_quotes.py`"
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    stamps = dict(line.split() for line in (QUOTES / "CAPTURED.txt").read_text().splitlines())
    return path.read_bytes(), date.fromisoformat(stamps[name])


def test_a_real_daily_series_gives_a_positive_close_of_a_past_session():
    body, taken = captured("IBM-alphavantage-daily.json")
    # read as of the day after the capture, so that every bar of the answer is a completed one
    got = parse_alphavantage_daily(body, "USD", datetime.combine(
        taken + timedelta(days=1), datetime.min.time(), tzinfo=UTC), symbol="IBM")
    assert got.detail["symbol"] == "IBM" and got.price > 0 and got.currency == "USD"
    assert got.price_date <= taken and got.detail["endpoint"] == "TIME_SERIES_DAILY"


def test_a_real_global_quote_has_a_positive_previous_close_and_a_trading_day():
    body, taken = captured("IBM-alphavantage-quote.json")
    got = parse_alphavantage_previous_close(body, "USD", symbol="IBM")
    assert got.detail["symbol"] == "IBM" and got.price > Decimal(0)
    assert got.price_date < taken



def test_a_real_ecb_series_is_ascending_positive_and_reads_back_a_closing_rate():
    from valor.fx import FxBook, parse_ecb

    body, _ = captured("USD-ecb.csv")
    rows = parse_ecb(body)
    assert len(rows) > 400 and rows == sorted(rows)
    assert all(rate > 0 for _, rate in rows) and 0.5 < float(rows[-1][1]) < 2
    last_day, last_rate = rows[-1]
    assert FxBook({"USD": rows}).closing("USD", last_day).value == last_rate
