import json
from decimal import Decimal

import pytest
from quotes_probe import (
    Quote,
    agree,
    decide,
    parse_alphavantage,
    parse_nasdaq,
    parse_twelvedata,
    parse_yahoo,
    to_major,
)

YAHOO = json.dumps({"chart": {"result": [{"meta": {
    "currency": "GBp", "symbol": "ULVR.L", "regularMarketTime": 1792570431,
    "regularMarketPrice": 4853.0, "exchangeName": "LSE"}}]}}).encode()
NASDAQ = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Market Open", "primaryData": {
    "lastSalePrice": "$1,337.42", "lastTradeTimestamp": "Oct 21, 2026 11:28 AM ET",
    "currency": None}, "secondaryData": None}}).encode()
NASDAQ_PREMARKET = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Pre-Market",
    "primaryData": {"lastSalePrice": "$337.42", "lastTradeTimestamp": "Oct 21, 2026 4:28 AM ET",
                    "currency": None},
    "secondaryData": {"lastSalePrice": "$339.50",
                      "lastTradeTimestamp": "Closed at Oct 20, 2026 4:00 PM ET"}}}).encode()
ALPHA = json.dumps({"Global Quote": {"01. symbol": "IBM", "05. price": "241.9200",
                                     "07. latest trading day": "2026-10-20"}}).encode()
TWELVE = json.dumps({"price": "339.73001"}).encode()


def test_parsers_read_the_shapes_seen_on_2026_10_21():
    y = parse_yahoo(YAHOO)
    assert (y.price, y.currency, y.as_of) == (Decimal("4853.0"), "GBp", "2026-10-21T08:13:51+00:00")
    n = parse_nasdaq(NASDAQ)
    assert (n.price, n.currency) == (Decimal("1337.42"), None)
    assert parse_nasdaq(NASDAQ_PREMARKET).price == Decimal("339.50")  # the close, not pre-market
    assert parse_alphavantage(ALPHA).as_of == "2026-10-20"
    t = parse_twelvedata(TWELVE)
    assert (t.price, t.currency, t.as_of) == (Decimal("339.73001"), None, None)


def test_pence_are_brought_to_pounds_before_comparing():
    assert to_major(parse_yahoo(YAHOO)).price == Decimal("48.53")
    pence, pounds = Quote("a", Decimal("4853"), "GBp", None), Quote("b", Decimal("48.6"), "GBP", None)
    assert agree(pence, pounds)


@pytest.mark.parametrize("a,b,ok", [("100", "100.9", True), ("100", "102", False),
                                    ("100", "101", True)])
def test_agreement_is_within_one_percent(a, b, ok):
    assert agree(Quote("x", Decimal(a), "USD", None), Quote("y", Decimal(b), "USD", None)) is ok


def test_different_currencies_never_agree():
    assert not agree(Quote("x", Decimal(100), "USD", None), Quote("y", Decimal(100), "EUR", None))


def test_decide_gives_a_price_only_when_two_sources_agree():
    a, b, c = (Quote("a", Decimal(100), "USD", None), Quote("b", Decimal("100.5"), "USD", None),
               Quote("c", Decimal(120), "USD", None))
    assert decide([a, b])["status"] == "agreed" and decide([a, b])["price"] == "100"
    assert decide([a, c])["status"] == "disagree" and decide([a, c])["price"] is None
    assert decide([a])["status"] == "single_source"
    assert decide([a, c, b])["status"] == "agreed"  # the third rescues the pair
    assert decide([a, c, b])["dissent"] == ["c"]  # but the one that disagrees is named
    assert decide([a, b])["dissent"] == []
