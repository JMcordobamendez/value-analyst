import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.fx as fx_module
import valor.quote as market
from valor.cli import main
from valor.fx import (
    URL_ECB,
    FxBook,
    FxError,
    FxRefused,
    Rate,
    convert,
    default_start,
    fetch_fx,
    parse_ecb,
)
from valor.http import CachedFetcher, seed_cache
from valor.store import Store

from factories import seed_acme

D = date.fromisoformat
HEADER = "KEY,FREQ,CURRENCY,CURRENCY_DENOM,EXR_TYPE,EXR_SUFFIX,TIME_PERIOD,OBS_VALUE\n"


def ecb_csv(currency, rows):
    return (HEADER + "".join(
        f"EXR.D.{currency}.EUR.SP00.A,D,{currency},EUR,SP00,A,{day},{rate}\n"
        for day, rate in rows)).encode()


def daily(currency, start, end, rate_of):
    """A row for every calendar day, which keeps the hand calculation simple."""
    day, rows = D(start), []
    while day <= D(end):
        rows.append((day, Decimal(rate_of(day))))
        day += timedelta(days=1)
    return rows


# ---- the parser ------------------------------------------------------------------------------


def test_parse_ecb_reads_dates_and_rates_in_order_and_skips_empty_observations():
    body = ecb_csv("USD", [("2026-10-19", "1.1225"), ("2026-10-16", "1.1100"),
                           ("2026-10-17", "")])
    assert parse_ecb(body) == [(D("2026-10-16"), Decimal("1.1100")),
                               (D("2026-10-19"), Decimal("1.1225"))]


@pytest.mark.parametrize("body", [b"", b"<html>no</html>", HEADER.encode(),
                                  b"KEY,TIME_PERIOD\nx,2026-10-19\n"])
def test_a_series_without_rates_is_an_error_not_an_empty_list(body):
    with pytest.raises(FxError):
        parse_ecb(body)


@pytest.mark.parametrize("rate", ["0", "-1.2", "NaN", "Infinity", "abc"])
def test_a_rate_that_cannot_be_divided_by_is_an_error_not_a_row(rate):
    with pytest.raises(FxError):
        parse_ecb(ecb_csv("USD", [("2026-10-19", "1.1"), ("2026-10-20", rate)]))


@pytest.mark.parametrize("day", ["19/10/2026", "2026-13-40", "2026-10"])
def test_a_malformed_date_is_an_error_not_a_crash(day):
    with pytest.raises(FxError):
        parse_ecb(ecb_csv("USD", [(day, "1.1")]))


def test_a_body_that_is_not_text_is_an_error():
    with pytest.raises(FxError):
        parse_ecb(b"\xff\xfe\x00 not utf-8 \x80")


# ---- the three rates -------------------------------------------------------------------------


def book(**series):
    return FxBook({ccy: rows for ccy, rows in series.items()})


def test_the_closing_rate_is_the_last_one_published_on_or_before_the_date():
    fx = book(USD=[(D("2026-10-16"), Decimal("1.10")), (D("2026-10-19"), Decimal("1.20"))])
    assert fx.closing("USD", D("2026-10-19")).value == Decimal("1.20")
    saturday = fx.closing("USD", D("2026-10-17"))
    assert (saturday.value, saturday.basis) == (Decimal("1.10"), "closing 2026-10-16")
    assert fx.closing("USD", D("2026-10-21")).value == Decimal("1.20")


def test_a_closing_rate_older_than_a_week_is_stale_and_one_before_the_series_is_missing():
    fx = book(USD=[(D("2026-10-01"), Decimal("1.10"))])
    stale = fx.closing("USD", D("2026-10-09"))
    assert stale.value is None and stale.reason == "fx_stale:USD@2026-10-09"
    assert fx.closing("USD", D("2026-10-08")).value == Decimal("1.10")  # seven days: still fine
    assert fx.closing("USD", D("2026-09-30")).reason == "fx_unavailable:USD@2026-09-30"


def test_a_currency_never_fetched_or_not_published_is_not_convertible():
    got = book().closing("CLP", D("2026-10-19"))
    assert got.value is None and got.reason == "fx_unavailable:CLP@2026-10-19"
    assert book().average("CLP", D("2025-01-01"), D("2025-12-31")).reason == (
        "fx_unavailable:CLP@2025-01-01..2025-12-31")


def test_the_euro_needs_no_series():
    fx = book()
    assert fx.closing("EUR", D("2026-10-19")) == Rate(Decimal(1), None, "EUR")
    assert fx.average("EUR", D("2025-01-01"), D("2025-12-31")).value == Decimal(1)


def test_the_annual_average_is_the_mean_of_the_published_rates():
    # 181 days at 1.00 (1 Jan - 30 Jun) and 184 days at 2.00 (1 Jul - 31 Dec): (181 + 368) / 365
    rows = daily("USD", "2025-01-01", "2025-12-31",
                 lambda d: "1.00" if d < D("2025-07-01") else "2.00")
    got = book(USD=rows).average("USD", D("2025-01-01"), D("2025-12-31"))
    assert got.value == Decimal(549) / Decimal(365)
    assert got.basis == "average 2025-01-01..2025-12-31"


def test_the_average_ignores_rates_outside_the_period():
    rows = daily("USD", "2024-12-01", "2026-01-31", lambda d: "9.00")
    rows = [(d, Decimal(1) if D("2025-01-01") <= d <= D("2025-12-31") else r) for d, r in rows]
    assert book(USD=rows).average("USD", D("2025-01-01"), D("2025-12-31")).value == Decimal(1)


def test_a_period_the_series_does_not_cover_has_no_average():
    late = daily("USD", "2025-03-01", "2025-12-31", lambda d: "1.00")
    assert book(USD=late).average("USD", D("2025-01-01"), D("2025-12-31")).reason == (
        "fx_coverage:USD@2025-01-01..2025-12-31")
    early = daily("USD", "2025-01-01", "2025-09-30", lambda d: "1.00")
    assert book(USD=early).average("USD", D("2025-01-01"), D("2025-12-31")).value is None
    gap = (daily("USD", "2025-01-01", "2025-05-31", lambda d: "1.00")
           + daily("USD", "2025-06-15", "2025-12-31", lambda d: "1.00"))
    assert book(USD=gap).average("USD", D("2025-01-01"), D("2025-12-31")).value is None
    edge = (daily("USD", "2025-01-01", "2025-05-31", lambda d: "1.00")
            + daily("USD", "2025-06-10", "2025-12-31", lambda d: "1.00"))  # a ten-day jump
    assert book(USD=edge).average("USD", D("2025-01-01"), D("2025-12-31")).value == 1


def test_converting_divides_by_the_rate_and_crosses_through_the_euro():
    usd, gbp = Rate(Decimal("1.10"), None, "x"), Rate(Decimal("0.85"), None, "x")
    assert convert(Decimal(110), usd, Rate(Decimal(1), None, "EUR")) == Decimal(100)
    # 100 GBP is 100 / 0.85 EUR, which is 100 / 0.85 * 1.10 USD
    assert convert(Decimal(100), gbp, usd) == Decimal(100) / Decimal("0.85") * Decimal("1.10")
    assert convert(Decimal(5), Rate(None, "fx_stale:USD@d", ""), usd) is None


# ---- the fetch -------------------------------------------------------------------------------


class Net:
    def __init__(self, answers):
        self.answers = answers
        self.calls = []

    def __call__(self, url, headers):
        self.calls.append(url)
        return self.answers.get(url, (404, b""))


def fetcher(tmp_path, net):
    return CachedFetcher(tmp_path / "cache", transport=net, min_interval=0,
                         today=lambda: D("2026-10-21"))


def test_fetch_fx_stores_every_row_and_a_second_fetch_does_not_duplicate(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    net = Net({url: (200, ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")]))})
    store = Store(":memory:")
    assert fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "2026-10-21").rows == 2
    fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "2026-10-21")
    assert store.fx_rates("USD") == [(D("2026-10-01"), Decimal("1.1298")),
                                     (D("2026-10-02"), Decimal("1.1225"))]
    assert FxBook.load(store, ["USD", "EUR"]).closing("USD", D("2026-10-02")).value == Decimal(
        "1.1225")
    store.close()


def test_a_currency_the_ecb_does_not_publish_is_not_convertible(tmp_path):
    with pytest.raises(FxError, match="not_convertible:CLP"):
        fetch_fx(fetcher(tmp_path, Net({})), Store(":memory:"), "CLP", D("2026-10-01"), "x")


def test_a_failing_source_is_said_not_hidden_and_stores_nothing(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    store = Store(":memory:")
    with pytest.raises(FxError, match="source_unavailable"):
        fetch_fx(fetcher(tmp_path, Net({url: (500, b"")})), store, "USD", D("2026-10-01"), "x")
    assert store.fx_rates("USD") == []


@pytest.mark.parametrize("status", [403, 429])
def test_a_source_that_refuses_is_a_refusal_not_just_an_unavailable_source(tmp_path, status):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    store = Store(":memory:")
    with pytest.raises(FxRefused, match="source_refused"):
        fetch_fx(fetcher(tmp_path, Net({url: (status, b"")})), store, "USD", D("2026-10-01"), "x")
    assert issubclass(FxRefused, FxError) and store.fx_rates("USD") == []


def test_the_euro_is_not_fetched(tmp_path):
    net = Net({})
    assert fetch_fx(fetcher(tmp_path, net), Store(":memory:"), "EUR", D("2026-10-01"),
                    "x").rows == 0
    assert net.calls == []


@pytest.mark.parametrize("code", ["USD+GBP", "USD/..", "us", "DOLLAR", ""])
def test_a_currency_code_that_is_not_three_capital_letters_never_reaches_the_url(tmp_path, code):
    net = Net({})
    with pytest.raises(FxError, match="not_convertible"):
        fetch_fx(fetcher(tmp_path, net), Store(":memory:"), code, D("2026-10-01"), "x")
    assert net.calls == []


def test_an_unreadable_answer_is_not_kept_in_the_cache_for_the_rest_of_the_day(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    net = Net({url: (200, b"<html>maintenance</html>")})
    store = Store(":memory:")
    with pytest.raises(FxError):
        fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "x")
    net.answers[url] = (200, ecb_csv("USD", [("2026-10-01", "1.1298")]))
    assert fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "x").rows == 1
    assert len(net.calls) == 2  # the bad body was evicted, so the second run asked again
    store.close()


def test_the_default_start_is_about_eleven_years_back_and_a_leap_day_does_not_break_it():
    assert default_start(D("2026-10-21")) == D("2015-10-21")
    assert default_start(D("2028-02-29")) == D("2017-02-28")


# ---- the command -----------------------------------------------------------------------------


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_valor_fx_stores_the_series_and_reports_each_currency(capsys, tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    seed_cache(cache, URL_ECB.format(currency="USD", start="2026-10-01"),
               ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")]), "2026-10-21")
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    assert code == 0 and out["currencies"] == [
        {"currency": "USD", "rows": 2, "first": "2026-10-01", "last": "2026-10-02", "revised": []}]
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    assert len(store.fx_rates("USD")) == 2
    store.close()


def test_valor_fx_stops_asking_after_a_refusal_and_says_which_currencies_were_skipped(
        capsys, tmp_path, monkeypatch):
    asked = []

    def refuse(fetcher, store, currency, start, fetched_on):
        asked.append(currency)
        raise FxRefused(f"source_refused:{currency}")

    monkeypatch.setattr(fx_module, "fetch_fx", refuse)
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "USD", "GBP", "JPY", "--from", "2026-10-01")
    assert code == 1 and out["error"] == "fx_failed" and asked == ["USD"]
    assert [c["currency"] for c in out["currencies"]] == ["USD", "GBP", "JPY"]
    assert out["currencies"][0]["error"] == "source_refused:USD"
    assert all(c["error"].startswith("source_unavailable:skipped") for c in out["currencies"][1:])


def test_valor_fx_reports_the_currency_that_failed_and_exits_with_an_error(capsys, tmp_path):
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    code, out = run(capsys, env, "fx", "CLP", "--from", "2026-10-01")
    assert code == 1 and out["error"] == "fx_failed" and "CLP" in out["message"]
    assert out["currencies"][0]["error"].startswith("source_unavailable")


# ---- fix round 1 -------------------------------------------------------------------------------


@pytest.mark.parametrize("rate", ["1E+999999999", "1_1", "1e3", " 1.1", "1.1 ", "+1.1", "1.",
                                  ".5", "\u0661.\u0665", "1" * 13, "0.0", "0.0000000000000000001"])
def test_a_rate_that_is_not_a_plain_ascii_decimal_is_an_error(rate):
    with pytest.raises(FxError):
        parse_ecb(ecb_csv("USD", [("2026-10-19", rate)]))


def test_a_short_row_is_an_fx_error_not_a_type_error():
    with pytest.raises(FxError):
        parse_ecb(b"KEY,OBS_VALUE,TIME_PERIOD\nx,1.1\n")


def test_a_plain_decimal_with_the_digits_the_ecb_prints_is_read():
    assert parse_ecb(ecb_csv("JPY", [("2026-10-19", "162.5400"), ("2026-10-20", "7")])) == [
        (D("2026-10-19"), Decimal("162.5400")), (D("2026-10-20"), Decimal(7))]


def test_an_fx_book_sorts_the_series_it_is_given():
    fx = book(USD=[(D("2026-10-19"), Decimal("1.20")), (D("2026-10-16"), Decimal("1.10"))])
    assert fx.closing("USD", D("2026-10-17")).basis == "closing 2026-10-16"
    assert fx.closing("USD", D("2026-10-21")).value == Decimal("1.20")


def _flat(start, end):
    return daily("USD", start, end, lambda d: "1.00")


def test_the_average_tolerates_a_first_or_last_row_a_week_from_the_edge_and_not_eight_days():
    year = (D("2025-01-01"), D("2025-12-31"))
    assert book(USD=_flat("2025-01-08", "2025-12-31")).average("USD", *year).value == 1
    assert book(USD=_flat("2025-01-09", "2025-12-31")).average("USD", *year).value is None
    assert book(USD=_flat("2025-01-01", "2025-12-24")).average("USD", *year).value == 1
    assert book(USD=_flat("2025-01-01", "2025-12-23")).average("USD", *year).value is None


def test_the_average_tolerates_a_hole_of_ten_days_and_not_eleven():
    first, second = _flat("2025-01-01", "2025-05-31"), _flat("2025-06-11", "2025-12-31")  # 11 days
    assert book(USD=first + second).average(
        "USD", D("2025-01-01"), D("2025-12-31")).reason == "fx_coverage:USD@2025-01-01..2025-12-31"


def test_a_real_ecb_series_is_listed_in_ascending_order_in_the_file_itself():
    import csv
    import io

    from test_quote_real import captured

    body, _ = captured("USD-ecb.csv")
    days = [r["TIME_PERIOD"] for r in csv.DictReader(io.StringIO(body.decode())) if r["OBS_VALUE"]]
    assert days == sorted(set(days)) and len(days) == len(parse_ecb(body))


# ---- fix round 1: the fetch ------------------------------------------------------------------


def test_a_frozen_cache_entry_with_a_bad_body_is_reported_and_never_deleted(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    cache = tmp_path / "cache"
    seed_cache(cache, url, b"<html>maintenance</html>", "2026-10-21")
    frozen = CachedFetcher(cache, offline=True, today=lambda: D("2026-10-21"))
    with pytest.raises(FxError):
        fetch_fx(frozen, Store(":memory:"), "USD", D("2026-10-01"), "x")
    assert len(list(cache.iterdir())) == 2  # body and meta are still there


def test_an_answer_without_a_publication_in_the_window_is_zero_new_rows_not_an_error(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-17")  # a weekend: the ECB answers 200, empty
    net = Net({url: (200, b"")})
    store = Store(":memory:")
    store.replace_fx("USD", [(D("2026-10-16"), Decimal("1.10"))], "2026-10-20")
    got = fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-17"), "2026-10-21")
    assert (got.rows, got.revised) == (0, [])
    assert store.fx_rates("USD") == [(D("2026-10-16"), Decimal("1.10"))]
    assert not (tmp_path / "cache").exists() or list((tmp_path / "cache").iterdir()) == []


def test_a_400_for_a_start_in_the_future_stays_an_unavailable_source(tmp_path):
    url = URL_ECB.format(currency="USD", start="2099-01-01")
    with pytest.raises(FxError, match="source_unavailable"):
        fetch_fx(fetcher(tmp_path, Net({url: (400, b"<html>Bad Request</html>")})),
                 Store(":memory:"), "USD", D("2099-01-01"), "x")


def test_a_changed_rate_is_reported_as_revised_and_an_unchanged_one_keeps_its_stamp(tmp_path):
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    store = Store(":memory:")
    first = ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")])
    net = Net({url: (200, first)})
    got = fetch_fx(fetcher(tmp_path, net), store, "USD", D("2026-10-01"), "2026-10-21")
    assert (got.rows, got.revised) == (2, [])
    other = CachedFetcher(  # another cache dir: the second answer is a fresh download
        tmp_path / "cache2", transport=Net({url: (200, ecb_csv("USD", [
        ("2026-10-01", "1.12980"), ("2026-10-02", "1.1999")]))}), min_interval=0,
        today=lambda: D("2026-10-22"))
    again = fetch_fx(other, store, "USD", D("2026-10-01"), "2026-10-22")
    assert again.rows == 2
    assert again.revised == [(D("2026-10-02"), Decimal("1.1225"), Decimal("1.1999"))]
    stamps = dict(store.conn.execute(
        "SELECT rate_date, fetched_on FROM fx_rate WHERE currency = 'USD'").fetchall())
    assert stamps == {"2026-10-01": "2026-10-21", "2026-10-02": "2026-10-22"}
    store.close()


# ---- fix round 1: the command ----------------------------------------------------------------


@pytest.fixture
def fx_env(tmp_path, monkeypatch):
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 2, 0, tzinfo=UTC))
    cache = tmp_path / "data" / "cache"
    seed_acme(cache)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}, cache


def spy_on_fetch(monkeypatch):
    asked = []

    def record(fetcher, store, currency, start, fetched_on):
        asked.append((currency, start, fetched_on))
        return fx_module.FxStored(0, [])

    monkeypatch.setattr(fx_module, "fetch_fx", record)
    return asked


def test_valor_fx_names_the_rates_that_the_source_changed(capsys, fx_env):
    env, cache = fx_env
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    seed_cache(cache, url, ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1225")]),
               "2026-10-21")
    _, out = run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    assert out["currencies"][0]["revised"] == []
    seed_cache(cache, url, ecb_csv("USD", [("2026-10-01", "1.1298"), ("2026-10-02", "1.1999")]),
               "2026-10-21")
    code, out = run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    assert code == 0 and out["currencies"][0]["revised"] == [
        {"date": "2026-10-02", "old": "1.1225", "new": "1.1999"}]
    _, out = run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    assert out["currencies"][0]["revised"] == []


def test_a_start_later_than_the_new_york_date_is_a_usage_error_before_any_request(
        capsys, fx_env, monkeypatch):
    env, _ = fx_env  # 02:00 UTC on the 22nd is still the 21st in New York
    asked = spy_on_fetch(monkeypatch)
    code, out = run(capsys, env, "fx", "USD", "--from", "2026-10-22")
    assert code != 0 and out["error"] == "usage" and "future" in out["message"] and asked == []
    run(capsys, env, "fx", "USD", "--from", "2026-10-21")
    assert [a[1] for a in asked] == [D("2026-10-21")]


def test_a_start_that_is_not_a_date_is_a_usage_error(capsys, fx_env, monkeypatch):
    env, _ = fx_env
    asked = spy_on_fetch(monkeypatch)
    code, out = run(capsys, env, "fx", "USD", "--from", "garbage")
    assert code != 0 and out["error"] == "usage" and asked == []


def test_a_bad_currency_code_stops_everything_before_any_fetch_or_store(
        capsys, fx_env, monkeypatch):
    env, _ = fx_env
    asked = spy_on_fetch(monkeypatch)
    code, out = run(capsys, env, "fx", "USD", "us1")
    assert code != 0 and out["error"] == "usage" and "US1" in out["message"] and asked == []


def test_currencies_are_upper_cased_and_asked_once(capsys, fx_env, monkeypatch):
    env, _ = fx_env
    asked = spy_on_fetch(monkeypatch)
    run(capsys, env, "fx", "usd", "USD", "gbp")
    assert [a[0] for a in asked] == ["USD", "GBP"]


def test_one_clock_reading_stamps_the_rows_and_dates_the_cache(capsys, fx_env, monkeypatch):
    import valor.cli as cli

    env, cache = fx_env
    url = URL_ECB.format(currency="USD", start="2026-10-01")
    seed_cache(cache, url, ecb_csv("USD", [("2026-10-01", "1.1298")]), "2020-01-01")
    seen = {}
    real = cli.CachedFetcher

    def spy(*args, **kwargs):
        seen.update(kwargs)
        return real(*args, **kwargs)

    monkeypatch.setattr(cli, "CachedFetcher", spy)
    run(capsys, env, "fx", "USD", "--from", "2026-10-01")
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    # the day valor read the data (New York), not the day the cache entry was fetched
    assert store.conn.execute("SELECT fetched_on FROM fx_rate").fetchall()[0][0] == "2026-10-21"
    store.close()
    assert seen["today"]() == D("2026-10-21")


# ---- fix round 2 -----------------------------------------------------------------------------


def test_a_body_with_the_same_date_twice_is_an_error():
    with pytest.raises(FxError, match="twice"):
        parse_ecb(ecb_csv("USD", [("2026-10-19", "1.1"), ("2026-10-19", "1.2")]))


@pytest.mark.parametrize("start, ok", [("2026-10-14", True), ("2026-10-13", False)])
def test_an_empty_answer_is_only_a_success_for_a_window_of_a_week_or_less(
        capsys, fx_env, monkeypatch, start, ok):
    env, _ = fx_env  # the New York date is 2026-10-21: seven days back is the 14th
    spy_on_fetch(monkeypatch)
    code, out = run(capsys, env, "fx", "USD", "--from", start)
    if ok:
        assert code == 0 and out["currencies"][0]["rows"] == 0
    else:
        assert code == 1 and out["error"] == "fx_failed"
        assert out["currencies"][0]["error"].startswith(
            "source_unavailable:empty answer from the ECB for a window of 8 days")


def test_an_empty_answer_for_the_default_window_on_an_empty_store_is_not_a_success(
        capsys, fx_env, monkeypatch):
    env, _ = fx_env
    spy_on_fetch(monkeypatch)
    code, out = run(capsys, env, "fx", "USD")
    assert code == 1 and "window of 4018 days" in out["currencies"][0]["error"]


def test_the_euro_is_not_an_empty_answer(capsys, fx_env, monkeypatch):
    env, _ = fx_env
    spy_on_fetch(monkeypatch)
    code, _ = run(capsys, env, "fx", "EUR")
    assert code == 0
