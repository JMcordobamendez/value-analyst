import json
from decimal import Decimal

import httpx
import pytest
import quotes_probe
from quotes_probe import (
    QuotaError,
    Quote,
    agree,
    alphavantage_symbol,
    collect,
    decide,
    parse_alphavantage,
    parse_nasdaq,
    parse_twelvedata,
    parse_yahoo,
    to_major,
    twelvedata_params,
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


def test_a_missing_currency_is_not_a_currency_mismatch():
    # the real Nasdaq/Yahoo case: Nasdaq says nothing, Yahoo says USD
    assert agree(Quote("nasdaq", Decimal("339.50"), None, None),
                 Quote("yahoo", Decimal("339.5"), "USD", None))


def test_tolerance_boundary_is_inclusive_at_exactly_one_percent():
    q = lambda p: Quote("x", Decimal(p), "USD", None)  # noqa: E731
    assert agree(q("199"), q("201"))  # |2| / 200 == 1 % exactly
    assert not agree(q("199"), q("201.01"))


def test_nasdaq_off_hours_without_secondary_data_uses_primary():
    body = json.dumps({"data": {"symbol": "AAPL", "marketStatus": "Closed", "primaryData": {
        "lastSalePrice": "$337.42", "lastTradeTimestamp": "Oct 21, 2026 4:28 AM ET",
        "currency": None}, "secondaryData": None}}).encode()
    assert parse_nasdaq(body).price == Decimal("337.42")


def test_dissent_names_a_source_that_agrees_with_only_one_of_the_pair():
    a, b, c = (Quote("a", Decimal(100), "USD", None), Quote("b", Decimal("100.9"), "USD", None),
               Quote("c", Decimal("99.5"), "USD", None))  # c is within 1 % of a, not of b
    assert agree(a, c) and not agree(b, c)
    assert decide([a, b, c])["dissent"] == ["c"]


def test_alphavantage_quota_message_is_a_quota_error_not_a_keyerror():
    msg = "Thank you for using Alpha Vantage! Our standard API rate limit is 25 requests per day."
    for field in ("Information", "Note"):
        with pytest.raises(QuotaError, match="rate limit"):
            parse_alphavantage(json.dumps({field: msg}).encode())


def test_provider_symbols_follow_each_providers_documented_scheme():
    assert alphavantage_symbol("AAPL") == "AAPL"
    assert alphavantage_symbol("ULVR.L") == "ULVR.LON"
    assert alphavantage_symbol("SAP.DE") == "SAP.DEX"
    for undocumented in ("ITX.MC", "MC.PA", "ASML.AS"):  # no suffix in Alpha Vantage's docs
        assert alphavantage_symbol(undocumented) is None
    assert twelvedata_params("AAPL") == {"symbol": "AAPL"}
    assert twelvedata_params("ITX.MC") == {"symbol": "ITX", "mic_code": "XMAD"}
    assert twelvedata_params("MC.PA") == {"symbol": "MC", "mic_code": "XPAR"}
    assert twelvedata_params("ASML.AS") == {"symbol": "ASML", "mic_code": "XAMS"}
    assert twelvedata_params("SAP.DE") == {"symbol": "SAP", "mic_code": "XETR"}
    assert twelvedata_params("ULVR.L") == {"symbol": "ULVR", "mic_code": "XLON"}


def test_an_http_error_never_leaks_the_api_key_into_the_output(monkeypatch):
    def fake_get(url):
        request = httpx.Request("GET", url)
        httpx.Response(429, request=request).raise_for_status()

    monkeypatch.setattr(quotes_probe, "_get", fake_get)
    monkeypatch.setenv("VALOR_ALPHAVANTAGE_KEY", "SECRET")
    monkeypatch.setenv("VALOR_TWELVEDATA_KEY", "SECRET")
    out = json.dumps(collect("AAPL", "AAPL", "US"))
    assert "SECRET" not in out
    assert "429" in out  # the status is kept: that is the useful part


def test_an_unknown_suffix_has_no_twelvedata_mapping_instead_of_a_guess():
    assert twelvedata_params("NESN.SW") is None


def _leak_check(monkeypatch, fake_get):
    monkeypatch.setattr(quotes_probe, "_get", fake_get)
    monkeypatch.setenv("VALOR_ALPHAVANTAGE_KEY", "SECRET")
    monkeypatch.setenv("VALOR_TWELVEDATA_KEY", "SECRET")
    return json.dumps(collect("AAPL", "AAPL", "US"))


def test_a_generic_exception_message_with_the_key_is_redacted(monkeypatch):
    def fake_get(url):
        raise RuntimeError(f"connection reset while calling {url}")

    out = _leak_check(monkeypatch, fake_get)
    assert "SECRET" not in out and "RuntimeError" in out


def test_a_quota_message_with_the_key_is_redacted(monkeypatch):
    def fake_get(url):
        return json.dumps({"Information": f"limit reached for {url}"}).encode()

    out = _leak_check(monkeypatch, fake_get)
    assert "SECRET" not in out and "limit reached" in out
