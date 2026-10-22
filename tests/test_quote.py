import json
from datetime import UTC, date, datetime
from decimal import Decimal
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

import valor.quote as quote_module
from valor.quote import (
    MAX_STORED_TEXT,
    PremiumEndpoint,
    QuoteError,
    SourceQuote,
    av_symbol,
    confirm_by_hand,
    decide,
    fetch_quote,
    http_get,
    manual_quote,
    parse_alphavantage_daily,
    parse_alphavantage_previous_close,
    session_is_complete,
    to_major,
)

D = date.fromisoformat
KEY = "SECRETKEY"
# 2026-10-21 is a Wednesday, and New York is on summer time (UTC-4) until 1 November.
AFTER_CLOSE = datetime(2026, 10, 21, 22, 0, tzinfo=UTC)  # 18:00 in New York
MIDSESSION = datetime(2026, 10, 21, 16, 0, tzinfo=UTC)  # 12:00 in New York
TWO_DAYS = (("2026-10-19", "148.00"), ("2026-10-20", "150.25"))
# The wording of the two refusals is recalled from Alpha Vantage's documentation, not captured.
PREMIUM = json.dumps({"Information": "Thank you for using Alpha Vantage! This is a premium "
                      "endpoint. You may subscribe to any of the premium plans at "
                      "https://www.alphavantage.co/premium/ to instantly unlock all premium "
                      "endpoints"}).encode()
RATE_LIMIT = json.dumps({"Information": "Thank you for using Alpha Vantage! Our standard API "
                         "rate limit is 25 requests per day. Please subscribe to any of the "
                         "premium plans at https://www.alphavantage.co/premium/ to instantly "
                         "remove all daily rate limits."}).encode()


def av_daily(*bars, symbol="X"):
    """A TIME_SERIES_DAILY answer (compact, raw as-traded): ``bars`` are (day, close) pairs."""
    series = {day: {"1. open": close, "2. high": close, "3. low": close, "4. close": close,
                    "5. volume": "1"} for day, close in sorted(bars, reverse=True)}
    meta = {"1. Information": "Daily Prices (open, high, low, close) and Volumes",
            "2. Symbol": symbol, "3. Last Refreshed": max(day for day, _ in bars),
            "4. Output Size": "Compact", "5. Time Zone": "US/Eastern"}
    return json.dumps({"Meta Data": meta, "Time Series (Daily)": series}).encode()


def av_quote(latest="2026-10-20", previous="148.00", price="150.25", symbol="X"):
    """A GLOBAL_QUOTE answer: its ``price`` can be intraday and is never the quote."""
    block = {"01. symbol": symbol, "02. open": "1", "05. price": price, "06. volume": "1",
             "07. latest trading day": latest, "08. previous close": previous}
    return json.dumps({"Global Quote": block}).encode()


def q(source, price, currency="USD", day="2026-10-20"):
    return SourceQuote(source, Decimal(price), currency, D(day))


# ---- the daily series: the close of the last completed session ---------------------------------


def test_the_close_of_the_last_completed_session_is_read_with_its_date():
    got = parse_alphavantage_daily(av_daily(*TWO_DAYS), "USD", AFTER_CLOSE)
    assert (got.source, got.price, got.currency, got.price_date) == (
        "alphavantage", Decimal("150.25"), "USD", D("2026-10-20"))
    assert got.detail["endpoint"] == "TIME_SERIES_DAILY" and got.detail["symbol"] == "X"
    assert got.detail["price_kind"] == "close of the last completed session"
    assert got.detail["currency_assumed"] == "US listing" and got.detail["dropped_incomplete"] is None


def test_the_bar_of_a_session_that_is_still_open_is_dropped_and_said():
    bars = (*TWO_DAYS, ("2026-10-21", "151.10"))
    during = parse_alphavantage_daily(av_daily(*bars), "USD", MIDSESSION)
    assert (during.price, during.price_date) == (Decimal("150.25"), D("2026-10-20"))
    assert during.detail["dropped_incomplete"] == "2026-10-21"
    after = parse_alphavantage_daily(av_daily(*bars), "USD", AFTER_CLOSE)
    assert (after.price, after.price_date) == (Decimal("151.10"), D("2026-10-21"))
    assert after.detail["dropped_incomplete"] is None


@pytest.mark.parametrize("minute, complete", [(29, False), (30, True)])
def test_a_session_is_complete_from_half_past_four_in_new_york(minute, complete):
    at = datetime(2026, 10, 21, 20, minute, tzinfo=UTC)  # 16:29 / 16:30 in New York
    assert session_is_complete(D("2026-10-21"), at) is complete


def test_a_past_day_is_complete_and_a_future_day_is_not():
    assert session_is_complete(D("2026-10-20"), MIDSESSION) is True
    assert session_is_complete(D("2026-10-22"), AFTER_CLOSE) is False


def test_on_a_weekend_the_friday_bar_is_the_last_completed_one():
    bars = (("2026-10-22", "1.0"), ("2026-10-23", "2.5"))  # Thursday and Friday
    saturday = datetime(2026, 10, 24, 12, 0, tzinfo=UTC)
    got = parse_alphavantage_daily(av_daily(*bars), "USD", saturday)
    assert (got.price, got.price_date) == (Decimal("2.5"), D("2026-10-23"))


@pytest.mark.parametrize("body, why", [
    (b"not json", "not JSON"),
    (b'{"Time Series (Daily)": {}}', "no daily series"),
    (b"{}", "no daily series"),
    (RATE_LIMIT, "information: .*rate limit"),
    (json.dumps({"Error Message": "Invalid API call."}).encode(), "error message: Invalid API"),
    (av_daily(("2026-10-20", "0.0000")), "not positive"),
    (av_daily(("2026-10-20", "NaN")), "not positive"),
    (av_daily(("2026-10-20", "Infinity")), "not positive"),
    (av_daily(("2026-10-20", "abc")), "unreadable"),
    (av_daily(("20-10-2026", "10")), "unreadable"),
    (av_daily(("2026-10-21", "10")), "no completed session")])
def test_an_unreadable_or_refused_answer_is_an_error_not_a_price(body, why):
    with pytest.raises(QuoteError, match=why):
        parse_alphavantage_daily(body, "USD", MIDSESSION)


def test_a_premium_refusal_is_told_apart_from_a_rate_limit():
    with pytest.raises(PremiumEndpoint, match="premium endpoint"):
        parse_alphavantage_daily(PREMIUM, "USD", AFTER_CLOSE)
    with pytest.raises(QuoteError, match="rate limit") as err:
        parse_alphavantage_daily(RATE_LIMIT, "USD", AFTER_CLOSE)
    assert not isinstance(err.value, PremiumEndpoint)


# ---- the fallback: only the previous close of GLOBAL_QUOTE, never its price ---------------------


def test_the_fallback_dates_the_previous_close_as_the_weekday_before_the_latest_trading_day():
    got = parse_alphavantage_previous_close(av_quote(latest="2026-10-20"), "USD")
    assert (got.price, got.price_date, got.currency) == (Decimal("148.00"), D("2026-10-19"), "USD")
    assert got.detail["endpoint"] == "GLOBAL_QUOTE" and got.detail["price_kind"] == "previous close"
    assert got.detail["date_inferred"] is True and "2026-10-20" in got.detail["date_inference"]
    monday = parse_alphavantage_previous_close(av_quote(latest="2026-10-19"), "USD")
    assert monday.price_date == D("2026-10-16")  # the Friday before


def test_the_fallback_never_uses_the_price_that_may_be_intraday():
    got = parse_alphavantage_previous_close(av_quote(price="999"), "USD")
    assert got.price == Decimal("148.00")


@pytest.mark.parametrize("body, why", [
    (b'{"Global Quote": {}}', "no quote"),
    (RATE_LIMIT, "information: .*rate limit"),
    (av_quote(previous="0.0000"), "not positive"),
    (av_quote(previous="NaN"), "not positive"),
    (av_quote(previous="Infinity"), "not positive"),
    (json.dumps({"Global Quote": {"07. latest trading day": "2026-10-20"}}).encode(), "unreadable")])
def test_a_fallback_answer_that_cannot_be_read_is_an_error(body, why):
    with pytest.raises(QuoteError, match=why):
        parse_alphavantage_previous_close(body, "USD")


@pytest.mark.parametrize("ticker, symbol", [("AAPL", "AAPL"), ("KO", "KO"), ("BRK-B", None),
                                            ("BRK.B", None), ("TOOLONG", None), ("aapl", None)])
def test_only_plain_us_tickers_have_a_symbol(ticker, symbol):
    assert av_symbol(ticker) == symbol


# ---- pence, currencies and ADRs --------------------------------------------------------------


@pytest.mark.parametrize("code", ["GBp", "GBX", "GBx"])
def test_pence_become_pounds_before_anything_is_compared(code):
    got = to_major(q("a", "4853", currency=code))
    assert (got.price, got.currency) == (Decimal("48.53"), "GBP")


def test_pounds_and_a_source_without_currency_are_left_alone():
    assert to_major(q("a", "48.5", currency="GBP")).price == Decimal("48.5")
    assert to_major(q("b", "48.5", currency=None)).currency is None


def test_a_currency_that_is_not_three_capitals_is_refused():
    with pytest.raises(QuoteError, match="unrecognised currency"):
        to_major(q("a", "10", currency="ZAc"))


# ---- the decision ----------------------------------------------------------------------------


def test_two_sources_within_one_percent_agree_and_the_first_price_is_used():
    got = decide([q("alphavantage", "100"), q("second", "100.9", currency=None)])
    assert (got.status, got.price, got.currency, got.price_date) == (
        "agreed", Decimal("100"), "USD", D("2026-10-20"))
    assert got.sources == ("alphavantage", "second") and got.reason is None


def test_two_sources_that_disagree_give_no_price():
    got = decide([q("alphavantage", "100"), q("second", "102", currency=None)])
    assert got.status == "disagree" and got.price is None and got.currency is None
    assert got.reason == "price_mismatch:alphavantage=100,second=102"


def test_the_one_percent_edge_is_inside_and_just_above_it_is_outside():
    # |a - b| / mean: 100 vs 101 is 0.995 %, 100 vs 101.1 is 1.09 %
    assert decide([q("a", "100"), q("b", "101")]).status == "agreed"
    assert decide([q("a", "100"), q("b", "101.1")]).status == "disagree"
    # the gap is taken over the MEAN: 1.004 / 100.502 = 0.999 %, in either order (over either
    # price alone it would be 1.004 % or 0.994 %)
    assert decide([q("a", "100"), q("b", "101.004")]).status == "agreed"
    assert decide([q("a", "101.004"), q("b", "100")]).status == "agreed"


def test_pence_against_pounds_agree_after_the_conversion():
    got = decide([q("a", "4853", currency="GBp"), q("b", "48.6", currency="GBP")])
    assert (got.status, got.price, got.currency) == ("agreed", Decimal("48.53"), "GBP")


def test_pence_read_as_pounds_would_have_been_a_disagreement():
    # the mistake the conversion exists for: 4853 GBP against 48.6 GBP
    got = decide([q("a", "4853", currency="GBP"), q("b", "48.6", currency="GBP")])
    assert got.status == "disagree"


def test_different_currencies_never_agree_even_with_equal_numbers():
    got = decide([q("a", "100", currency="USD"), q("b", "100", currency="EUR")])
    assert got.status == "disagree" and got.reason.startswith("currency_mismatch")


def test_prices_of_days_too_far_apart_do_not_agree():
    near = decide([q("a", "100", day="2026-10-16"), q("b", "100", day="2026-10-19")])
    far = decide([q("a", "100", day="2026-10-15"), q("b", "100", day="2026-10-19")])
    assert near.status == "agreed"  # a weekend apart: three days
    assert far.status == "disagree" and far.reason.startswith("date_mismatch")


def test_an_adr_price_is_divided_by_the_number_of_shares_per_ads():
    got = decide([q("a", "90"), q("b", "90.5", currency=None)], adr_ratio=Decimal(3))
    assert (got.status, got.price, got.adr_ratio) == ("agreed", Decimal(30), Decimal(3))
    # and a fractional ratio: one ADS is a third of a share
    third = decide([q("a", "9"), q("b", "9", currency=None)], adr_ratio=Decimal("0.5"))
    assert third.price == Decimal(18)


@pytest.mark.parametrize("ratio", [Decimal(0), Decimal(-2)])
def test_an_adr_ratio_that_is_not_positive_is_refused(ratio):
    with pytest.raises(QuoteError, match="positive"):
        decide([q("a", "90"), q("b", "90", currency=None)], adr_ratio=ratio)


def test_one_source_alone_gives_no_price_and_none_is_unavailable():
    one = decide([q("alphavantage", "100")])
    assert (one.status, one.price, one.reason) == (
        "single_source", None, "single_source:alphavantage")
    none = decide([])
    assert (none.status, none.price) == ("unavailable", None)


def test_a_manual_price_is_marked_as_josemis_input_and_converts_pence_and_adrs():
    got = manual_quote(Decimal("4853"), D("2026-10-20"), "GBX", Decimal(1))
    assert (got.status, got.price, got.currency, got.sources) == (
        "manual", Decimal("48.53"), "GBP", ("manual",))
    assert manual_quote(Decimal(90), D("2026-10-20"), "USD", Decimal(3)).price == Decimal(30)
    with pytest.raises(QuoteError, match="positive"):
        manual_quote(Decimal(0), D("2026-10-20"), "USD")


# ---- the confirmation by hand: an independent reading, compared with Alpha Vantage -------------

SEEN = {"price": "150.25", "currency": "USD", "price_date": "2026-10-20"}


def confirm(price, *, day="2026-10-20", currency="USD", source="Google Finance", seen=SEEN, adr=None):
    return confirm_by_hand(Decimal(price), D(day), currency, source, seen, adr)


def test_a_close_read_elsewhere_within_one_percent_confirms_and_what_was_typed_is_kept():
    got, check = confirm("150.80")
    assert (got.status, got.price, got.currency, got.price_date) == (
        "manual", Decimal("150.80"), "USD", D("2026-10-20"))
    assert check["checked_against"] == "alphavantage" and check["read_from"] == "Google Finance"
    assert (check["typed_price"], check["alphavantage_price"]) == ("150.8", "150.25")


def test_the_edge_of_the_tolerance_is_inside_and_just_above_it_is_outside():
    seen = {**SEEN, "price": "100"}
    assert confirm("101", seen=seen)[0].status == "manual"  # 0.995 %
    got, check = confirm("101.1", seen=seen)  # 1.09 %
    assert (got.status, got.price) == ("disagree", None)
    assert got.reason == "price_mismatch:alphavantage=100,manual=101.1"
    assert check["checked_against"] == "alphavantage"
    # also taken over the mean: 0.999 % whichever of the two is the larger
    assert confirm("100", seen={**SEEN, "price": "101.004"})[0].status == "manual"
    assert confirm("101.004", seen={**SEEN, "price": "100"})[0].status == "manual"


@pytest.mark.parametrize("day, currency", [("2026-10-19", "USD"), ("2026-10-21", "USD"),
                                           ("2026-10-20", "EUR")])
def test_a_figure_of_another_day_or_currency_is_not_compared_and_is_the_users_own(day, currency):
    got, check = confirm("12", day=day, currency=currency)  # far from 150.25 on purpose
    assert (got.status, got.price) == ("manual", Decimal(12))
    assert check["checked_against"] is None and check["why"].startswith("not_comparable")


def test_without_a_stored_alphavantage_figure_the_price_is_the_users_own():
    got, check = confirm("12", seen=None)
    assert got.status == "manual"
    assert check == {"checked_against": None, "read_from": "Google Finance",
                     "why": "no_alphavantage_figure_stored"}


def test_the_source_where_the_price_was_read_must_be_named():
    for blank in ("", "  ", None):
        with pytest.raises(QuoteError, match="source"):
            confirm("150", source=blank)


def test_the_comparison_is_made_before_the_adr_ratio_is_applied():
    got, _ = confirm("90", seen={**SEEN, "price": "90.5"}, adr=Decimal(3))
    assert (got.status, got.price, got.adr_ratio) == ("manual", Decimal(30), Decimal(3))


# ---- the fetch -------------------------------------------------------------------------------


class Net:
    """A fake network: function -> body (or an exception to raise); records the URLs asked."""

    def __init__(self, **answers):
        self.answers = answers
        self.urls = []

    def __call__(self, url):
        self.urls.append(url)
        answer = self.answers[parse_qs(urlparse(url).query)["function"][0]]
        if isinstance(answer, Exception):
            raise answer
        return answer

    def functions(self):
        return [parse_qs(urlparse(u).query)["function"][0] for u in self.urls]


def fetch(net, ticker="X", **kw):
    return fetch_quote(ticker, KEY, get=net, at=AFTER_CLOSE, **kw)


def test_a_single_source_keeps_the_unchecked_close_but_gives_no_quote():
    net = Net(TIME_SERIES_DAILY=av_daily(*TWO_DAYS))
    decision, detail = fetch(net)
    assert (decision.status, decision.price, decision.reason) == (
        "single_source", None, "single_source:alphavantage")
    seen = detail["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["currency"]) == ("150.25", "2026-10-20", "USD")
    assert seen["price_kind"] == "close of the last completed session"
    assert detail["errors"] == {} and detail["notes"] == [] and "splits" not in detail
    assert net.functions() == ["TIME_SERIES_DAILY"] and "symbol=X" in net.urls[0]
    assert "outputsize" not in net.urls[0]  # compact is the documented default; the demo key
    # refuses it spelled out, so production, the documentation example and the fixture agree
    assert KEY in net.urls[0] and KEY not in json.dumps(detail)


def test_the_key_never_reaches_an_error_even_when_the_source_echoes_it():
    echo = json.dumps({"Information": f"the key {KEY} is invalid"}).encode()
    _, detail = fetch(Net(TIME_SERIES_DAILY=echo))
    assert "REDACTED" in detail["errors"]["alphavantage"] and KEY not in json.dumps(detail)
    _, detail = fetch(Net(TIME_SERIES_DAILY=QuoteError(f"network error at ?apikey={KEY}")))
    assert KEY not in json.dumps(detail)


def test_the_key_is_redacted_from_the_note_of_a_premium_refusal_too():
    echo = json.dumps({"Information": f"the key {KEY} is on a plan without this premium endpoint"})
    net = Net(TIME_SERIES_DAILY=echo.encode(), GLOBAL_QUOTE=av_quote())
    _, detail = fetch(net)
    assert "REDACTED" in detail["notes"][0] and KEY not in json.dumps(detail)


def test_a_rate_limit_is_unavailable_and_does_not_try_the_fallback():
    net = Net(TIME_SERIES_DAILY=RATE_LIMIT, GLOBAL_QUOTE=av_quote())
    decision, detail = fetch(net)
    assert (decision.status, decision.price) == ("unavailable", None)
    assert "rate limit" in detail["errors"]["alphavantage"] and net.functions() == ["TIME_SERIES_DAILY"]


def test_a_premium_refusal_falls_back_to_the_previous_close_and_says_so():
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote(latest="2026-10-20", price="999"))
    decision, detail = fetch(net)
    assert (decision.status, decision.price) == ("single_source", None)
    seen = detail["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["price_kind"]) == ("148", "2026-10-19", "previous close")
    assert net.functions() == ["TIME_SERIES_DAILY", "GLOBAL_QUOTE"]
    assert len(detail["notes"]) == 1 and "premium" in detail["notes"][0] and detail["errors"] == {}
    assert "999" not in json.dumps(detail)


def test_when_the_fallback_fails_too_the_quote_is_unavailable_with_both_reasons():
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=QuoteError("HTTP 500"))
    decision, detail = fetch(net)
    assert decision.status == "unavailable" and detail["errors"] == {"alphavantage": "HTTP 500"}
    assert "premium" in detail["notes"][0]


def test_without_a_key_or_offline_or_for_an_unmapped_ticker_nothing_is_asked():
    net = Net()
    for kwargs, ticker, why in (({"offline": True}, "X", "offline"), ({}, "BRK-B", "symbol_not_mapped"),
                                ({}, "BRK.B", "symbol_not_mapped")):
        decision, detail = fetch_quote(ticker, KEY, get=net, **kwargs)
        assert (decision.status, decision.price) == ("unavailable", None)
        assert detail["errors"]["alphavantage"].startswith(why)
    decision, detail = fetch_quote("X", None, get=net)
    assert decision.status == "unavailable"
    assert detail["errors"]["alphavantage"].startswith("no_api_key")
    assert net.urls == []


def test_http_get_reports_the_kind_of_failure_and_never_the_url(monkeypatch):
    def refuse(url, **kwargs):
        raise httpx.ConnectError(f"cannot reach {url}")

    monkeypatch.setattr(httpx, "get", refuse)
    with pytest.raises(QuoteError) as err:
        http_get(f"https://example.test/query?apikey={KEY}")
    assert str(err.value) == "network error (ConnectError)"
    monkeypatch.setattr(httpx, "get", lambda url, **kw: SimpleNamespace(status_code=429, content=b""))
    with pytest.raises(QuoteError) as err:
        http_get(f"https://example.test/query?apikey={KEY}")
    assert str(err.value) == "HTTP 429"


# ---- fix round 1 (review of Task 4B) -----------------------------------------------------------

WINTER_OPEN = datetime(2026, 12, 15, 16, 0, tzinfo=UTC)  # 11:00 in New York (EST, UTC-5)


def raw_daily(value, day="2026-10-20"):
    """A daily answer whose only close is ``value`` as JSON would carry it (any type)."""
    bar = {"4. close": value}
    return json.dumps({"Meta Data": {"2. Symbol": "X"}, "Time Series (Daily)": {day: bar}}).encode()


# I-1: the exact 1 % edge is inside
def test_the_exact_one_percent_gap_is_inside_in_decide_and_in_the_confirmation():
    assert decide([q("a", "199"), q("b", "201")]).status == "agreed"  # |2| / 200 = 0.01
    assert decide([q("a", "201"), q("b", "199")]).status == "agreed"
    got, check = confirm("201", seen={**SEEN, "price": "199"})
    assert got.status == "manual" and check["checked_against"].startswith("alphavantage")


# I-2: the open-session drop, end to end through fetch_quote
def test_fetch_drops_the_bar_of_a_session_still_open_and_says_so():
    bars = (*TWO_DAYS, ("2026-10-21", "151.10"))
    decision, detail = fetch_quote("X", KEY, get=Net(TIME_SERIES_DAILY=av_daily(*bars)), at=MIDSESSION)
    seen = detail["sources"]["alphavantage"]
    assert decision.status == "single_source"
    assert (seen["price"], seen["price_date"]) == ("150.25", "2026-10-20")
    assert seen["dropped_incomplete"] == "2026-10-21"


def test_fetch_without_an_explicit_clock_uses_the_module_clock(monkeypatch):
    monkeypatch.setattr(quote_module, "now", lambda: MIDSESSION)
    bars = (*TWO_DAYS, ("2026-10-21", "151.10"))
    _, detail = fetch_quote("X", KEY, get=Net(TIME_SERIES_DAILY=av_daily(*bars)))
    assert detail["sources"]["alphavantage"]["price_date"] == "2026-10-20"
    assert detail["sources"]["alphavantage"]["dropped_incomplete"] == "2026-10-21"


# I-3: winter time (EST)
@pytest.mark.parametrize("minute, complete", [(29, False), (30, True)])
def test_in_winter_a_session_is_complete_from_half_past_four_est(minute, complete):
    at = datetime(2026, 12, 15, 21, minute, tzinfo=UTC)  # 16:29 / 16:30 in New York (UTC-5)
    assert session_is_complete(D("2026-12-15"), at) is complete


def test_in_winter_a_bar_of_the_morning_is_dropped():
    bars = (("2026-12-14", "10"), ("2026-12-15", "11"))
    got = parse_alphavantage_daily(av_daily(*bars), "USD", WINTER_OPEN)
    assert got.price_date == D("2026-12-14") and got.detail["dropped_incomplete"] == "2026-12-15"


# M-1: non-finite typed figures
@pytest.mark.parametrize("bad", ["Infinity", "-Infinity", "NaN"])
def test_a_non_finite_typed_price_or_ratio_is_a_quote_error(bad):
    with pytest.raises(QuoteError, match="positive"):
        manual_quote(Decimal(bad), D("2026-10-20"), "USD")
    with pytest.raises(QuoteError, match="positive"):
        confirm(bad)
    with pytest.raises(QuoteError, match="positive"):
        manual_quote(Decimal(10), D("2026-10-20"), "USD", Decimal(bad))
    with pytest.raises(QuoteError, match="positive"):
        decide([q("a", "10"), q("b", "10")], adr_ratio=Decimal(bad))


# M-2: strict reading of prices; malformed JSON is an error, never a made-up price
@pytest.mark.parametrize("value", [True, [0, [1, 5], 0], "1_5", 0.1, 5, None, "1E+999999", " ",
                                   "0x10", {"a": 1}])
def test_a_close_that_is_not_a_plain_decimal_string_is_unreadable(value):
    with pytest.raises(QuoteError, match="unreadable"):
        parse_alphavantage_daily(raw_daily(value), "USD", AFTER_CLOSE)


def test_a_negative_close_is_not_positive_and_a_padded_one_is_read():
    with pytest.raises(QuoteError, match="not positive"):
        parse_alphavantage_daily(raw_daily("-3.5"), "USD", AFTER_CLOSE)
    assert parse_alphavantage_daily(raw_daily(" 12.50 "), "USD", AFTER_CLOSE).price == Decimal("12.50")


@pytest.mark.parametrize("value", [True, [1], "1_5", 0.1, "1E+9"])
def test_a_previous_close_that_is_not_a_plain_decimal_string_is_unreadable(value):
    block = {"07. latest trading day": "2026-10-20", "08. previous close": value}
    with pytest.raises(QuoteError, match="unreadable"):
        parse_alphavantage_previous_close(json.dumps({"Global Quote": block}).encode(), "USD")


def test_a_very_deep_body_is_an_error_and_a_stored_null_quote_not_a_crash():
    deep = b"[" * 200_000 + b"]" * 200_000
    with pytest.raises(QuoteError):
        parse_alphavantage_daily(deep, "USD", AFTER_CLOSE)
    decision, detail = fetch(Net(TIME_SERIES_DAILY=deep))
    assert decision.status == "unavailable" and "alphavantage" in detail["errors"]


# M-3: the key is redacted BEFORE the text is cut
PREFIX = "alphavantage: information: "  # what _document puts before the source's text


def straddling(filler_end, tail=" tail"):
    """A source text that puts the key across the cut: the key starts ``filler_end`` characters
    before the cut of MAX_STORED_TEXT in the whole stored message (prefix included)."""
    return "x" * (MAX_STORED_TEXT - len(PREFIX) - filler_end) + KEY + tail


@pytest.mark.parametrize("before_cut", range(1, len(KEY)))
def test_a_key_straddling_the_cut_does_not_leak_its_prefix(before_cut):
    text = straddling(before_cut)
    assert (PREFIX + text).index(KEY) < MAX_STORED_TEXT < (PREFIX + text).index(KEY) + len(KEY)
    _, detail = fetch(Net(TIME_SERIES_DAILY=json.dumps({"Information": text}).encode()))
    stored = json.dumps(detail)
    assert "SECR" not in stored and "KEY" not in stored.replace("REDACTED", "")


@pytest.mark.parametrize("before_cut", range(1, len(KEY)))
def test_a_key_straddling_the_cut_does_not_leak_from_a_premium_note_either(before_cut):
    text = straddling(before_cut, " premium endpoint")
    net = Net(TIME_SERIES_DAILY=json.dumps({"Information": text}).encode(), GLOBAL_QUOTE=av_quote())
    _, detail = fetch(net)
    assert "SECR" not in json.dumps(detail) and "KEY" not in json.dumps(detail).replace("REDACTED", "")


def test_a_stored_error_or_note_is_never_longer_than_the_cap():
    text = "y" * 100_000 + " premium endpoint"
    net = Net(TIME_SERIES_DAILY=json.dumps({"Information": text}).encode(), GLOBAL_QUOTE=QuoteError("x"))
    _, detail = fetch(net)
    assert len(detail["notes"][0].split(" -> ")[0]) <= MAX_STORED_TEXT
    long = json.dumps({"Information": "y" * 100_000}).encode()
    _, detail = fetch(Net(TIME_SERIES_DAILY=long))
    assert 0 < len(detail["errors"]["alphavantage"]) <= MAX_STORED_TEXT


# M-4: no trailing newline passes as a symbol or a currency
def test_a_trailing_newline_is_not_a_symbol_or_a_currency():
    assert av_symbol("AAPL\n") is None
    with pytest.raises(QuoteError, match="unrecognised currency"):
        to_major(q("a", "10", currency="USD\n"))


# M-5: a bad ADR ratio costs no request
def test_a_bad_adr_ratio_is_refused_before_any_request():
    net = Net()
    with pytest.raises(QuoteError, match="positive"):
        fetch_quote("X", KEY, adr_ratio=Decimal(0), get=net, at=AFTER_CLOSE)
    assert net.urls == []


# M-6: the remaining gaps
def test_a_note_refusal_is_named_as_such():
    body = json.dumps({"Note": "Thank you for using Alpha Vantage! call frequency"}).encode()
    with pytest.raises(QuoteError, match="note: Thank you"):
        parse_alphavantage_daily(body, "USD", AFTER_CLOSE)


@pytest.mark.parametrize("body", [b"[]", b"null", b"1", b'"text"'])
def test_an_answer_that_is_not_a_json_object_is_an_error(body):
    with pytest.raises(QuoteError, match="not a JSON object"):
        parse_alphavantage_daily(body, "USD", AFTER_CLOSE)
    with pytest.raises(QuoteError, match="not a JSON object"):
        parse_alphavantage_previous_close(body, "USD")


def test_the_fallback_row_says_us_dollars():
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote())
    _, detail = fetch(net)
    assert detail["sources"]["alphavantage"]["currency"] == "USD"


def test_a_ticker_of_six_letters_has_no_symbol():
    assert av_symbol("ABCDE") == "ABCDE" and av_symbol("ABCDEF") is None


# M-7: the symbol that comes back must be the one asked for
def test_an_answer_for_another_symbol_is_an_error_not_a_quote():
    decision, detail = fetch(Net(TIME_SERIES_DAILY=av_daily(*TWO_DAYS, symbol="OTHER")), ticker="X")
    assert decision.status == "unavailable" and "symbol" in detail["errors"]["alphavantage"]
    assert detail["sources"] == {}
    net = Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote(symbol="OTHER"))
    decision, detail = fetch(net, ticker="X")
    assert decision.status == "unavailable" and "symbol" in detail["errors"]["alphavantage"]


# M-8
def test_a_naive_clock_is_refused_not_read_as_local_time():
    naive = datetime(2026, 10, 21, 20, 30)
    with pytest.raises(QuoteError, match="timezone"):
        session_is_complete(D("2026-10-21"), naive)
    net = Net()
    with pytest.raises(QuoteError, match="timezone"):
        fetch_quote("X", KEY, get=net, at=naive)
    assert net.urls == []


def test_the_stored_gap_keeps_enough_digits_to_tell_a_disagreement_from_the_edge():
    got, check = confirm("101.0051", seen={**SEEN, "price": "100"})  # 1.00005 %
    assert got.status == "disagree" and float(check["gap"]) > 0.01


# Obs-3: the fallback date is inferred, and a confirmation says so
def test_a_confirmation_against_an_inferred_date_records_that_fact():
    seen = {**SEEN, "price_date": "2026-10-19", "date_inferred": True}
    got, check = confirm("150.30", day="2026-10-19", seen=seen)
    assert got.status == "manual" and got.price == Decimal("150.30")
    assert check["date_inferred"] is True and "inferred" in check["checked_against"]
    other, check = confirm("150.30", day="2026-10-18", seen=seen)
    assert check["checked_against"] is None and check["date_inferred"] is True


def test_a_stored_fallback_row_carries_date_inferred_for_the_confirmation():
    _, detail = fetch(Net(TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote()))
    seen = detail["sources"]["alphavantage"]
    assert seen["date_inferred"] is True
    _, check = confirm_by_hand(Decimal("148.1"), D("2026-10-19"), "USD", "Google Finance", seen)
    assert check["date_inferred"] is True


def test_a_series_row_is_not_marked_as_inferred():
    _, detail = fetch(Net(TIME_SERIES_DAILY=av_daily(*TWO_DAYS)))
    assert "date_inferred" not in detail["sources"]["alphavantage"]
    _, check = confirm("150.3")
    assert "date_inferred" not in check


def _capture_tool():
    import importlib.util
    from pathlib import Path

    path = Path(__file__).resolve().parent.parent / "tools" / "capture_quotes.py"
    spec = importlib.util.spec_from_file_location("capture_quotes", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("body", [b'{"Information": "x"}', b'{"Note": "x"}', b'{"Error Message": "x"}',
                                  b"not json", b"[]"])
def test_the_capture_tool_refuses_what_is_not_a_clean_json_object(body):
    assert _capture_tool().is_refusal(body) is True


def test_the_capture_tool_keeps_a_normal_answer():
    assert _capture_tool().is_refusal(av_daily(*TWO_DAYS)) is False


def test_an_answer_without_a_symbol_is_refused_with_a_clear_reason():
    no_meta = json.dumps({"Time Series (Daily)": {"2026-10-20": {"4. close": "5"}}}).encode()
    with pytest.raises(QuoteError, match="carries no symbol"):
        parse_alphavantage_daily(no_meta, "USD", AFTER_CLOSE, "X")
    no_symbol = json.dumps({"Global Quote": {"07. latest trading day": "2026-10-20",
                                            "08. previous close": "5"}}).encode()
    with pytest.raises(QuoteError, match="carries no symbol"):
        parse_alphavantage_previous_close(no_symbol, "USD", "X")
    with pytest.raises(QuoteError, match="another symbol"):
        parse_alphavantage_daily(av_daily(*TWO_DAYS, symbol="OTHER"), "USD", AFTER_CLOSE, "X")


ECB_CSV = (b"KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"
           b"EXR.D.USD.EUR.SP00.A,D,USD,EUR,SP00,A,2024-01-02,1.0956\n")


def test_the_capture_tool_accepts_a_real_shaped_ecb_csv():
    assert _capture_tool().is_refusal_for("USD-ecb.csv", ECB_CSV) is False


@pytest.mark.parametrize("body", [b"<html>Service unavailable</html>", b"", b"KEY,TIME_PERIOD,OBS_VALUE\n"])
def test_the_capture_tool_refuses_an_ecb_answer_that_is_not_a_csv_with_rates(body):
    assert _capture_tool().is_refusal_for("USD-ecb.csv", body) is True


def test_the_capture_tool_still_judges_json_cases_as_json():
    tool = _capture_tool()
    assert tool.is_refusal_for("IBM-alphavantage-daily.json", ECB_CSV) is True
    assert tool.is_refusal_for("IBM-alphavantage-daily.json", av_daily(*TWO_DAYS)) is False


class _Answer:
    def __init__(self, content, status=200):
        self.content, self.status_code = content, status


def _run_capture_main(tmp_path, monkeypatch, content):
    tool = _capture_tool()
    monkeypatch.setattr(tool, "OUT", tmp_path)
    monkeypatch.setattr(tool, "CAPTURED", tmp_path / "CAPTURED.txt")
    monkeypatch.setattr(tool, "CASES", {"USD-ecb.csv": "https://example.invalid/ecb"})
    monkeypatch.setattr(tool.httpx, "get", lambda *a, **k: _Answer(content))
    return tool.main([])


def test_the_capture_tool_writes_a_good_ecb_csv_when_it_runs(tmp_path, monkeypatch):
    assert _run_capture_main(tmp_path, monkeypatch, ECB_CSV) == 0
    assert (tmp_path / "USD-ecb.csv").read_bytes() == ECB_CSV


@pytest.mark.parametrize("body", [b"<html>Service unavailable</html>", b""])
def test_the_capture_tool_writes_nothing_for_an_ecb_answer_without_rates(
        tmp_path, monkeypatch, body):
    assert _run_capture_main(tmp_path, monkeypatch, body) == 1
    assert not (tmp_path / "USD-ecb.csv").exists()
