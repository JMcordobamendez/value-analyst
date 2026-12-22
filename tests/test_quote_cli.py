import json
import sqlite3
from datetime import UTC, date, datetime
from functools import partial
from pathlib import Path

import pytest
from test_quote import KEY, PREMIUM, Net, av_daily, av_quote

import valor.cli
import valor.quote as market
from valor.cli import main
from valor.http import CachedFetcher
from valor.store import Store

from factories import seed_acme

BARS = (("2026-10-19", "12.10"), ("2026-10-20", "12.50"))
HAND = ("--date", "2026-10-20", "--currency", "USD", "--source", "Google Finance")


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture
def online(env, monkeypatch):
    """The same data directory, with the network allowed (the fake below), a key and the contact
    address that every online command demands (``build_context``); ``fetch`` is served by the
    seeded cache, so nothing leaves the machine."""
    # the seeded cache keeps its date: on a later real day it would be stale and go to the real site
    monkeypatch.setattr(valor.cli, "CachedFetcher", partial(CachedFetcher, today=lambda: date(2026, 10, 21)))
    return {**env, "VALOR_OFFLINE": "0", "VALOR_ALPHAVANTAGE_KEY": KEY,
            "VALOR_SEC_USER_AGENT": "Test Suite test@example.com"}  # online needs a contact


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    # 06:00 in New York on a Wednesday: both bars of BARS are completed sessions
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


@pytest.fixture(autouse=True)
def no_network(monkeypatch):
    def refuse(url):
        raise AssertionError("a test reached the network")

    monkeypatch.setattr(market, "http_get", refuse)


def answer(monkeypatch, **answers):
    net = Net(**answers)
    monkeypatch.setattr(market, "http_get", net)
    return net


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, capsys.readouterr().out


def run_json(capsys, env, *argv):
    code, out = run(capsys, env, *argv)
    return code, json.loads(out)


def stored(env):
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        return store.latest_quote("sec:0000999999")
    finally:
        store.close()


def net_functions():
    return market.http_get.functions()


def fetched_and_asked(capsys, online, monkeypatch, **answers):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, **(answers or {"TIME_SERIES_DAILY": av_daily(*BARS, symbol="ACME")}))
    return run(capsys, online, "quote", "ACME")


def test_quote_needs_a_fetched_company(capsys, env):
    code, out = run_json(capsys, env, "quote", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_one_source_is_a_null_quote_and_the_hint_does_not_repeat_its_figure(
        capsys, online, monkeypatch):
    code, text = fetched_and_asked(capsys, online, monkeypatch)
    out = json.loads(text)
    assert code == 0 and out["quote"]["status"] == "single_source" and out["quote"]["price"] is None
    assert out["quote"]["detail"]["sources"]["alphavantage"]["price"] == "12.5"
    hint = out["hint"]
    assert "12.5" not in hint and "12.1" not in hint  # confirming must not be copying
    assert "<close Josemi gives>" in hint and "--date 2026-10-20 --currency <its currency>" in hint
    assert '--source "<where he read it>"' in hint
    row = stored(online)
    assert row.price is None and row.fetched_at.startswith("2026-10-21T10:00:01")
    assert KEY not in text and KEY not in json.dumps(row.detail)


def test_the_close_read_on_an_independent_source_is_the_quote_and_what_was_typed_is_stored(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    assert code == 0 and out["quote"]["status"] == "manual" and out["quote"]["price"] == "12.52"
    assert "hint" not in out
    row = stored(online)
    assert str(row.price) == "12.52" and row.detail["given_by"] == "Josemi"
    check = row.detail["confirmation"]
    assert (check["checked_against"], check["read_from"]) == ("alphavantage", "Google Finance")
    assert (check["typed_price"], check["alphavantage_price"]) == ("12.52", "12.5")
    assert row.detail["sources"]["alphavantage"]["price"] == "12.5"  # what Alpha Vantage said stays


def test_a_close_that_differs_from_alphavantage_is_not_a_quote_and_can_be_retried(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "13.50", *HAND)
    assert code == 0 and out["quote"]["status"] == "disagree" and out["quote"]["price"] is None
    assert stored(online).price is None and "intraday" in out["hint"]
    assert "12.5" not in out["hint"] and "12.50" not in out["hint"]  # no echo of Alpha Vantage
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.50", *HAND)
    assert out["quote"]["status"] == "manual"  # Alpha Vantage's figure was kept for the retry


def test_a_figure_of_another_day_is_stored_as_the_users_own_and_not_called_checked(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.50", "--date", "2026-10-19",
                         "--currency", "USD", "--source", "Broker")
    assert code == 0 and out["quote"]["status"] == "manual"
    assert out["quote"]["detail"]["confirmation"]["checked_against"] is None
    assert "not checked" in out["hint"] and "not_comparable" in out["hint"]


def test_a_premium_refusal_still_gives_a_single_source_and_the_hint_says_which_close(
        capsys, online, monkeypatch):
    code, text = fetched_and_asked(capsys, online, monkeypatch, TIME_SERIES_DAILY=PREMIUM,
                                   GLOBAL_QUOTE=av_quote(latest="2026-10-20", price="999", symbol="ACME"))
    out = json.loads(text)
    assert net_functions() == ["TIME_SERIES_DAILY", "GLOBAL_QUOTE"]  # 999 was served
    seen = out["quote"]["detail"]["sources"]["alphavantage"]
    assert (seen["price"], seen["price_date"], seen["price_kind"]) == (
        "148", "2026-10-19", "previous close")
    assert "previous close" in out["hint"] and "--date 2026-10-19" in out["hint"]
    assert "premium endpoint" in out["hint"]  # the note about the fallback reaches the reader
    assert "148" not in out["hint"] and "999" not in json.dumps(out["quote"]["detail"])


def test_offline_and_without_a_key_the_command_asks_nothing_and_says_why(capsys, env, online):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME")  # offline: the autouse guard would fail
    assert code == 0 and out["quote"]["status"] == "unavailable"
    assert out["quote"]["detail"]["errors"]["alphavantage"].startswith("offline")
    keyless = {k: v for k, v in online.items() if k != "VALOR_ALPHAVANTAGE_KEY"}
    code, out = run_json(capsys, keyless, "quote", "ACME")
    assert out["quote"]["detail"]["errors"]["alphavantage"].startswith("no_api_key")


def test_a_price_given_by_hand_with_nothing_to_compare_is_stored_as_unchecked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME", "--price", "4853", "--date", "2026-10-20",
                         "--currency", "GBp", "--source", "Broker")
    assert code == 0 and out["quote"]["status"] == "manual"
    assert (out["quote"]["price"], out["quote"]["currency"]) == ("48.53", "GBP")
    assert out["quote"]["detail"]["confirmation"]["why"] == "no_alphavantage_figure_stored"
    assert "not checked" in out["hint"]


def test_a_price_given_by_hand_needs_its_date_currency_and_source(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    for args, missing in ((("--price", "10", "--date", "2026-10-20", "--currency", "USD"), "--source"),
                          (("--price", "10", "--currency", "USD", "--source", "B"), "--date"),
                          (("--price", "10", "--date", "2026-10-20", "--source", "B"), "--currency")):
        code, err = run_json(capsys, env, "quote", "ACME", *args)
        assert code == 1 and err["error"] == "usage"
        assert err["message"].startswith(f"a price given by hand also needs {missing} (")
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "ten", *HAND)
    assert code == 1 and err["error"] == "usage"
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "10", "--date", "20-10-2026",
                         "--currency", "USD", "--source", "B")
    assert code == 1 and err["error"] == "usage" and "YYYY-MM-DD" in err["message"]


def test_an_adr_ratio_divides_the_price_given_by_hand(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME", "--price", "12.5", "--adr-ratio", "2", *HAND)
    assert code == 0 and out["quote"]["price"] == "6.25" and out["quote"]["adr_ratio"] == "2"
    code, err = run_json(capsys, env, "quote", "ACME", "--adr-ratio", "0")
    assert code == 1 and err["error"] == "usage" and "positive" in err["message"]


@pytest.mark.parametrize(("option", "text"), [("--price", "Infinity"), ("--price", "NaN"),
                                              ("--adr-ratio", "Infinity"), ("--adr-ratio", "NaN")])
def test_a_figure_that_is_not_a_finite_number_is_a_usage_error_not_a_stored_price(
        capsys, env, option, text):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run_json(capsys, env, "quote", "ACME", option, text, *HAND)
    assert code == 1 and err["error"] == "usage" and "finite number" in err["message"]
    assert stored(env) is None  # nothing was written


def test_a_company_without_a_ticker_is_told_so_instead_of_failing_inside(capsys, online):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    db = sqlite3.connect(Path(online["VALOR_DATA_DIR"]) / "valor.sqlite")
    db.execute("UPDATE company SET ticker = NULL")
    db.commit()
    db.close()
    code, err = run_json(capsys, online, "quote", "sec:0000999999")
    assert code == 1 and err["error"] == "no_ticker"


def test_the_key_is_redacted_from_an_unexpected_error_that_echoes_the_url(
        capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")

    def boom(url):
        raise RuntimeError(f"unexpected failure while asking {url}")

    monkeypatch.setattr(market, "http_get", boom)
    code, text = run(capsys, online, "quote", "ACME")
    assert code == 1 and json.loads(text)["error"] == "internal"
    assert KEY not in text and "<redacted>" in text


def test_two_quotes_in_the_same_second_both_get_stored(capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 21, 10, 0, 5, 123456, tzinfo=UTC))
    monkeypatch.setattr(market, "http_get", Net(TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME")))
    first, _ = run(capsys, online, "quote", "ACME")
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 21, 10, 0, 5, 654321, tzinfo=UTC))
    second, out = run(capsys, online, "quote", "ACME")
    assert (first, second) == (0, 0) and "error" not in json.loads(out)
    db = sqlite3.connect(Path(online["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        assert db.execute("SELECT COUNT(*) FROM quote").fetchone()[0] == 2
    finally:
        db.close()


def inferred(capsys, online, monkeypatch):
    return fetched_and_asked(capsys, online, monkeypatch, TIME_SERIES_DAILY=PREMIUM,
                             GLOBAL_QUOTE=av_quote(latest="2026-10-20", symbol="ACME"))


def test_an_inferred_date_is_called_inferred_in_the_hint_before_a_close_is_typed(
        capsys, online, monkeypatch):
    out = json.loads(inferred(capsys, online, monkeypatch)[1])
    hint = out["hint"]
    assert out["quote"]["detail"]["sources"]["alphavantage"]["date_inferred"] is True
    assert "inferred" in hint.lower() and "holiday" in hint and "trading day" in hint


def test_a_confirmation_against_an_inferred_date_says_so_in_the_output(
        capsys, online, monkeypatch):
    inferred(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "148.00",
                         "--date", "2026-10-19", "--currency", "USD", "--source", "Google Finance")
    check = out["quote"]["detail"]["confirmation"]
    assert out["quote"]["status"] == "manual" and check["date_inferred"] is True
    assert check["checked_against"].startswith("alphavantage (date inferred")
    assert "inferred" in out["hint"].lower() and "holiday" in out["hint"]
    assert "148" not in out["hint"]


def test_a_confirmed_price_and_an_unchecked_one_read_differently(capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    _, checked = run_json(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    _, own = run_json(capsys, online, "quote", "ACME", "--price", "12.5", "--date", "2026-10-19",
                      "--currency", "USD", "--source", "Broker")
    assert "hint" not in checked and "not checked" in own["hint"]


# ---- fix round 1 -----------------------------------------------------------------------------


def test_the_adr_ratio_of_the_first_step_is_kept_and_put_in_the_hint(capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    code, out = run_json(capsys, online, "quote", "ACME", "--adr-ratio", "2")
    assert out["quote"]["adr_ratio"] == "2" and "--adr-ratio 2" in out["hint"]
    assert str(stored(online).adr_ratio) == "2"


def test_step_two_without_the_ratio_of_step_one_is_refused_and_with_it_divides(
        capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    run(capsys, online, "quote", "ACME", "--adr-ratio", "2")
    code, err = run_json(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    assert code == 1 and err["error"] == "usage" and "--adr-ratio 2" in err["message"]
    code, err = run_json(capsys, online, "quote", "ACME", "--price", "12.5", "--adr-ratio", "3",
                         *HAND)
    assert code == 1 and err["error"] == "usage"
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.5", "--adr-ratio", "2",
                         *HAND)
    assert code == 0 and out["quote"]["price"] == "6.25" and out["quote"]["adr_ratio"] == "2"


def test_a_disagreement_keeps_the_ratio_for_the_retry(capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    run(capsys, online, "quote", "ACME", "--adr-ratio", "2")
    _, out = run_json(capsys, online, "quote", "ACME", "--price", "20", "--adr-ratio", "2", *HAND)
    assert out["quote"]["status"] == "disagree" and out["quote"]["adr_ratio"] == "2"
    code, err = run_json(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    assert code == 1 and err["error"] == "usage"


def test_the_disagree_hint_says_when_the_date_was_inferred(capsys, online, monkeypatch):
    inferred(capsys, online, monkeypatch)
    _, out = run_json(capsys, online, "quote", "ACME", "--price", "160", "--date", "2026-10-19",
                      "--currency", "USD", "--source", "Google Finance")
    assert out["quote"]["status"] == "disagree"
    assert "inferred" in out["hint"].lower() and "holiday" in out["hint"]


@pytest.mark.parametrize("text", ["1e999999999", "12_5", "1e3", "0x10", "1" * 40, "\u0661\u0662"])
@pytest.mark.parametrize("option", ["--price", "--adr-ratio"])
def test_an_absurd_or_oddly_spelled_figure_is_a_usage_error(capsys, env, option, text):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run_json(capsys, env, "quote", "ACME", option, text, *HAND)
    assert code == 1 and err["error"] == "usage" and stored(env) is None


@pytest.mark.parametrize("flag", [("--date", "2026-10-20"), ("--currency", "USD"),
                                  ("--source", "Google Finance")])
def test_the_hand_options_without_a_price_are_a_usage_error_and_ask_nothing(
        capsys, online, monkeypatch, flag):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    net = answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    code, err = run_json(capsys, online, "quote", "ACME", *flag)
    assert code == 1 and err["error"] == "usage" and "--price" in err["message"]
    assert net.urls == [] and stored(online) is None


def test_a_date_in_the_future_is_refused(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "10", "--date", "2030-01-01",
                         "--currency", "USD", "--source", "Broker")
    assert code == 1 and err["error"] == "usage" and "future" in err["message"]
    assert stored(env) is None


@pytest.mark.parametrize("name", ["Alpha Vantage", "alphavantage", "ALPHA  VANTAGE", "AlphaVantage.co"])
def test_alpha_vantage_is_not_an_independent_source(capsys, env, name):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, err = run_json(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20",
                         "--currency", "USD", "--source", name)
    assert code == 1 and err["error"] == "usage" and "independent" in err["message"]
    assert stored(env) is None


# keys: a malformed one is a config error that never echoes it ...
@pytest.mark.parametrize("key", ["abc123", "A/B+C=D1EFGH23", '"ABCD1234EFGH5678"', "AB CD1234EFGH",
                                 "x" * 65])
def test_a_key_of_the_wrong_shape_is_a_config_error_that_does_not_echo_it(
        capsys, online, monkeypatch, key):
    code, text = run(capsys, {**online, "VALOR_ALPHAVANTAGE_KEY": key}, "quote", "ACME")
    assert code == 1 and json.loads(text)["error"] == "config"
    assert key.strip() not in text and "ABCD1234EFGH5678" not in text


# ... and redact() covers exact tokens whatever their length or spelling in a URL
@pytest.mark.parametrize("key", ["abc123", "demo", "A/B+C=D1EFGH23", '"ABCD1234EFGH5678"',
                                 "AB CD1234EFGH"])
def test_redact_covers_exact_tokens_in_their_url_spellings(key):
    from urllib.parse import quote, quote_plus, urlencode

    from valor.redact import redact
    for spelling in (key, quote(key, safe=""), quote_plus(key), urlencode({"apikey": key})):
        out = redact(f"failed asking https://x/query?apikey={spelling}&a=b", [], tokens=[key])
        assert "<redacted>" in out
        assert key not in out and quote(key, safe="") not in out and quote_plus(key) not in out


def test_tokens_leave_other_text_alone_and_the_old_floor_stays_for_secrets():
    from valor.redact import redact
    assert redact("a demo of valor", ["demo"]) == "a demo of valor"  # secrets keep the floor
    assert redact("a demo of valor", [], tokens=["demo"]) == "a <redacted> of valor"
    assert redact("nothing here", [], tokens=[None, " "]) == "nothing here"


@pytest.mark.parametrize("debug", ["0", "1"])
def test_a_key_in_the_environment_is_hidden_even_when_the_config_load_blows_up(
        capsys, online, monkeypatch, debug):
    import valor.cli as cli

    def boom(env=None, config_file=None):
        raise RuntimeError("cannot load, key abc123 / abc123 in apikey=abc123")

    monkeypatch.setattr(cli, "load_config", boom)
    code = main(["quote", "ACME"], env={**online, "VALOR_ALPHAVANTAGE_KEY": "abc123",
                                        "VALOR_DEBUG": debug})
    seen = capsys.readouterr()
    assert code == 1 and "abc123" not in seen.out + seen.err and "<redacted>" in seen.out


# ---- fix round 2 -----------------------------------------------------------------------------


def test_a_key_only_in_the_config_file_is_hidden_when_an_error_echoes_the_url(
        capsys, online, monkeypatch):
    file_key = "FILEKEY1234ABCD"
    run(capsys, online, "fetch", "ACME", "--years", "3")
    config = Path.home() / ".config" / "valor" / "config.toml"  # HOME is isolated by conftest
    config.parent.mkdir(parents=True)
    config.write_text(f'alpha_vantage_key = "{file_key}"\n')
    env = {k: v for k, v in online.items() if k != "VALOR_ALPHAVANTAGE_KEY"}
    env["VALOR_DEBUG"] = "1"

    def boom(url):
        raise RuntimeError(f"unexpected failure while asking {url}")

    monkeypatch.setattr(market, "http_get", boom)
    code = main(["quote", "ACME"], env=env)
    seen = capsys.readouterr()
    assert code == 1 and "<redacted>" in seen.out
    assert file_key not in seen.out + seen.err


def ratio_step_one(capsys, online, monkeypatch, **answers):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    answer(monkeypatch, **(answers or {"TIME_SERIES_DAILY": av_daily(*BARS, symbol="ACME")}))
    return run_json(capsys, online, "quote", "ACME", "--adr-ratio", "2")


def test_the_ratio_guard_also_covers_a_previous_unavailable_row(capsys, online, monkeypatch):
    limit = json.dumps({"Information": "Our standard API rate limit is 25 requests per day."})
    _, out = ratio_step_one(capsys, online, monkeypatch, TIME_SERIES_DAILY=limit.encode())
    assert out["quote"]["status"] == "unavailable" and out["quote"]["adr_ratio"] == "2"
    code, err = run_json(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    assert code == 1 and err["error"] == "usage" and "--adr-ratio 2" in err["message"]


def test_the_ratio_guard_also_covers_a_previous_manual_row_with_a_ratio(
        capsys, online, monkeypatch):
    ratio_step_one(capsys, online, monkeypatch)
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.5", "--adr-ratio", "2",
                         *HAND)
    assert code == 0 and out["quote"]["status"] == "manual" and out["quote"]["adr_ratio"] == "2"
    code, err = run_json(capsys, online, "quote", "ACME", "--price", "12.5", *HAND)
    assert code == 1 and err["error"] == "usage" and "--adr-ratio 2" in err["message"]


def test_a_ratio_given_only_at_step_two_is_accepted(capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)  # step 1 without a ratio
    code, out = run_json(capsys, online, "quote", "ACME", "--price", "12.5", "--adr-ratio", "2",
                         *HAND)
    assert code == 0 and out["quote"]["price"] == "6.25"


def test_the_future_check_uses_the_new_york_date(capsys, env, monkeypatch):
    # 01:00 UTC on 21 October is 21:00 on 20 October in New York: today there is the 20th
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 21, 1, 0, 0, tzinfo=UTC))
    run(capsys, env, "fetch", "ACME", "--years", "3")
    args = ("--price", "10", "--currency", "USD", "--source", "Broker")
    code, out = run_json(capsys, env, "quote", "ACME", *args, "--date", "2026-10-20")
    assert code == 0 and out["quote"]["price_date"] == "2026-10-20"
    code, err = run_json(capsys, env, "quote", "ACME", *args, "--date", "2026-10-21")
    assert code == 1 and err["error"] == "usage" and "future" in err["message"]


def test_an_empty_hand_option_without_a_price_is_a_usage_error_and_asks_nothing(
        capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    net = answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    code, err = run_json(capsys, online, "quote", "ACME", "--source", "")
    assert code == 1 and err["error"] == "usage" and net.urls == []


def test_a_padded_figure_is_read(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run_json(capsys, env, "quote", "ACME", "--price", " 12.5 ", *HAND)
    assert code == 0 and out["quote"]["price"] == "12.5"


@pytest.mark.parametrize(("length", "accepted"), [(7, False), (8, True), (63, True), (64, True),
                                                  (65, False)])
def test_the_key_length_limits_are_eight_and_sixty_four(tmp_path, length, accepted):
    from valor.config import ConfigError, load_config
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_ALPHAVANTAGE_KEY": "k" * length}
    if accepted:
        assert load_config(env).alpha_vantage_key == "k" * length
    else:
        with pytest.raises(ConfigError):
            load_config(env)


def test_redact_strips_the_tokens_it_is_given():
    from valor.redact import redact
    assert redact("key abc123 here", [], tokens=["  abc123\n"]) == "key <redacted> here"


def test_the_single_source_hint_asks_josemi_and_never_tells_the_session_to_type_a_close_it_read(
        capsys, online, monkeypatch):
    hint = json.loads(fetched_and_asked(capsys, online, monkeypatch)[1])["hint"]
    assert "Ask Josemi" in hint and "never types a close it read itself" in hint
    assert "type what it shows" not in hint and "Google Finance" not in hint


def test_the_unavailable_hint_asks_josemi_and_says_that_without_his_close_there_is_no_price(
        capsys, online, monkeypatch):
    run(capsys, online, "fetch", "ACME", "--years", "3")
    limit = json.dumps({"Information": "Our standard API rate limit is 25 requests per day."})
    answer(monkeypatch, TIME_SERIES_DAILY=limit.encode())
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["quote"]["status"] == "unavailable"
    assert "Ask Josemi" in out["hint"] and "no lo sé" in out["hint"]


def test_a_fetch_with_no_price_does_not_hide_a_price_josemi_gave_for_that_session(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    before = stored(online)
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    code, out = run_json(capsys, online, "quote", "ACME")
    assert code == 0 and out["quote"]["status"] == "manual" and out["quote"]["price"] == "12.52"
    assert "kept" in out["hint"]
    assert stored(online) == before  # nothing was stored over it


# ---- a fetch with no price never hides Josemi's -------------------------------------------------

LIMIT = json.dumps({"Information": "Our standard API rate limit is 25 requests per day."}).encode()
NEWER = (*BARS, ("2026-10-26", "14.75"))


def on(monkeypatch, day, hour=10):
    """The clock of the next commands (``hour`` is UTC: 10 is 06:00 in New York)."""
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, day, hour, 0, next(ticks), tzinfo=UTC))


def rows(env):
    db = sqlite3.connect(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    try:
        return db.execute("SELECT COUNT(*) FROM quote").fetchone()[0]
    finally:
        db.close()


def given(capsys, env, *extra, price="12.52"):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    return run_json(capsys, env, "quote", "ACME", "--price", price, *HAND, *extra)


def test_days_later_a_source_that_answers_nothing_returns_the_hand_price_and_says_its_age(
        capsys, online, monkeypatch):
    given(capsys, online)
    before = stored(online)
    on(monkeypatch, 30)
    answer(monkeypatch, TIME_SERIES_DAILY=LIMIT)
    code, out = run_json(capsys, online, "quote", "ACME")
    assert code == 0 and (out["quote"]["status"], out["quote"]["price"]) == ("manual", "12.52")
    kept = out["kept"]
    assert (kept["price_date"], kept["days_old"], kept["later_sessions"]) == ("2026-10-20", 10, True)
    assert kept["fetch_status"] == "unavailable" and "rate limit" in kept["errors"]["alphavantage"]
    hint = out["hint"]
    assert "kept" in hint and "price of 2026-10-20" in hint and "later sessions exist" in hint
    assert "Ask Josemi for a newer close" in hint and "--price <close Josemi gives>" in hint
    assert "--date <its date>" in hint and "not checked against Alpha Vantage" in hint
    assert stored(online) == before and rows(online) == 1


def test_offline_keeps_the_hand_price_and_the_tables_print_its_date(capsys, env, monkeypatch):
    given(capsys, env)
    on(monkeypatch, 30)
    code, out = run_json(capsys, env, "quote", "ACME")
    assert out["quote"]["status"] == "manual" and out["kept"]["later_sessions"] is True
    assert stored(env).price is not None and rows(env) == 1
    code, text = run(capsys, env, "report-tables", "ACME")
    assert code == 0 and "cotización del 2026-10-20 (de hace 10 días; ha habido sesiones después)" in text
    assert "precio de hoy" not in text and "Ratios al precio del 2026-10-20" in text


@pytest.mark.parametrize(("day", "hour", "later"), [(23, 22, False), (25, 22, False), (26, 10, False),
                                                    (26, 22, False), (27, 10, True)],
                         ids=["same_evening", "sunday", "monday_morning", "monday_close", "tuesday"])
def test_a_later_session_is_a_weekday_that_has_passed_since(capsys, env, monkeypatch, day, hour, later):
    on(monkeypatch, 24)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "quote", "ACME", "--price", "12", "--date", "2026-10-23", "--currency", "USD",
        "--source", "Broker")  # a Friday
    on(monkeypatch, day, hour)
    out = run_json(capsys, env, "quote", "ACME")[1]
    assert out["kept"]["later_sessions"] is later
    assert ("later sessions exist" in out["hint"]) is later


def test_a_newer_close_with_nothing_to_compare_keeps_the_hand_price_and_stores_the_figure_for_the_next_step(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    on(monkeypatch, 27)
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*NEWER, symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert (out["quote"]["status"], out["quote"]["price"]) == ("manual", "12.52")
    assert out["quote"]["price_date"] == "2026-10-20" and out["kept"]["fetch_status"] == "single_source"
    assert out["kept"]["later_sessions"] is True and "--date 2026-10-26" in out["hint"]
    assert "14.75" not in out["hint"]
    row = stored(online)
    assert str(row.price) == "12.52" and row.price_date == "2026-10-20"
    assert row.detail["sources"]["alphavantage"]["price"] == "12.5"  # what the price was checked against
    assert row.detail["figures"]["2026-10-26"]["price"] == "14.75"
    count = rows(online)
    run(capsys, online, "quote", "ACME")  # the same figure again: nothing to add
    assert rows(online) == count
    out = run_json(capsys, online, "quote", "ACME", "--price", "14.75", "--date", "2026-10-26",
                   "--currency", "USD", "--source", "Google Finance")[1]
    check = out["quote"]["detail"]["confirmation"]
    assert (check["checked_against"], check["alphavantage_price"]) == ("alphavantage", "14.75")
    assert out["quote"]["detail"]["sources"]["alphavantage"]["price"] == "14.75"  # what it was compared with


def test_a_newer_session_is_said_even_if_the_calendar_shows_none(capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.10", "--date", "2026-10-19", "--currency", "USD",
        "--source", "Google Finance")
    on(monkeypatch, 19, 23)  # a clock behind the source
    answer(monkeypatch, TIME_SERIES_DAILY=PREMIUM,
           GLOBAL_QUOTE=av_quote(latest="2026-10-22", symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["quote"]["status"] == "manual" and out["kept"]["later_sessions"] is True
    assert "inferred" in out["hint"].lower()


def test_the_figure_of_the_same_session_is_kept_for_a_price_given_before_any_fetch(
        capsys, online, monkeypatch):
    given(capsys, online)  # nothing to compare with
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["quote"]["status"] == "manual" and out["kept"]["later_sessions"] is False
    out = run_json(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)[1]
    assert out["quote"]["detail"]["confirmation"]["checked_against"] == "alphavantage"


def test_a_figure_of_an_older_session_is_kept_beside_the_newer_one(capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(("2026-10-19", "12.10"), symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["quote"]["status"] == "manual" and out["kept"]["later_sessions"] is False
    assert sorted(stored(online).detail["figures"]) == ["2026-10-19", "2026-10-20"]
    assert stored(online).detail["sources"]["alphavantage"]["price_date"] == "2026-10-20"


def test_a_fetch_with_another_ads_ratio_is_stored_so_the_ratio_can_be_changed(
        capsys, online, monkeypatch):
    given(capsys, online, "--adr-ratio", "2")
    answer(monkeypatch, TIME_SERIES_DAILY=LIMIT)
    out = run_json(capsys, online, "quote", "ACME", "--adr-ratio", "2")[1]
    assert out["quote"]["status"] == "manual" and rows(online) == 1
    out = run_json(capsys, online, "quote", "ACME", "--adr-ratio", "3")[1]
    assert out["quote"]["status"] == "unavailable" and out["quote"]["adr_ratio"] == "3"


def test_a_fetch_whose_sources_disagree_is_stored_as_before(capsys, online, monkeypatch):
    given(capsys, online)
    monkeypatch.setattr(market, "fetch_quote", lambda *a, **kw: (
        market.Decision("disagree", None, None, None, ("a", "b"), "price_mismatch:a=1,b=2"),
        {"sources": {}, "errors": {}, "notes": [], "reason": "price_mismatch:a=1,b=2"}))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["quote"]["status"] == "disagree" and stored(online).price is None


# ---- the review of the kept price ---------------------------------------------------------------


def newer_fetch(capsys, env, monkeypatch, day=27, *bars):
    on(monkeypatch, day)
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*(bars or NEWER), symbol="ACME"))
    return run_json(capsys, env, "quote", "ACME")[1]


def test_an_earlier_day_typed_again_is_still_compared_with_the_figure_of_that_day(
        capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    newer_fetch(capsys, online, monkeypatch)
    out = run_json(capsys, online, "quote", "ACME", "--price", "125.20", *HAND)[1]
    assert out["quote"]["status"] == "disagree"
    newer_fetch(capsys, online, monkeypatch, 28)  # a fetch after a disagreement does not drop the figures
    out = run_json(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)[1]
    assert out["quote"]["detail"]["confirmation"].get("alphavantage_price") == "12.5"
    assert out["quote"]["detail"]["sources"]["alphavantage"]["price_date"] == "2026-10-20"


def test_a_kept_price_that_the_figure_of_its_own_day_contradicts_is_warned(capsys, online, monkeypatch):
    given(capsys, online, price="125.20")
    out = newer_fetch(capsys, online, monkeypatch, 22, *BARS)
    assert out["quote"]["price"] == "125.20" and out["kept"]["disagrees_with_source"] is True
    assert "WARNING" in out["hint"] and "differs from Alpha Vantage's close of 2026-10-20" in out["hint"]
    assert "12.5 " not in out["hint"] and "12.50" not in out["hint"]


def test_a_kept_price_that_agrees_or_has_no_figure_of_its_day_is_not_warned(capsys, online, monkeypatch):
    given(capsys, online, "--adr-ratio", "2", price="12.52")
    answer(monkeypatch, TIME_SERIES_DAILY=LIMIT)
    out = run_json(capsys, online, "quote", "ACME", "--adr-ratio", "2")[1]  # no figure
    assert out["kept"]["disagrees_with_source"] is False and "WARNING" not in out["hint"]
    on(monkeypatch, 22)
    answer(monkeypatch, TIME_SERIES_DAILY=av_daily(*BARS, symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert out["kept"]["disagrees_with_source"] is False and "WARNING" not in out["hint"]


def test_the_first_step_without_a_ratio_keeps_the_price_of_an_ads_and_names_its_ratio(
        capsys, online, monkeypatch):
    given(capsys, online, "--adr-ratio", "2")
    on(monkeypatch, 27)
    answer(monkeypatch, TIME_SERIES_DAILY=PREMIUM, GLOBAL_QUOTE=av_quote(latest="2026-10-27", symbol="ACME"))
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert (out["quote"]["status"], out["quote"]["price"]) == ("manual", "6.26")
    assert "--adr-ratio 2" in out["hint"]
    assert any("premium endpoint" in note for note in out["kept"]["notes"])


def test_a_failed_fetch_still_names_the_day_already_seen(capsys, online, monkeypatch):
    fetched_and_asked(capsys, online, monkeypatch)
    run(capsys, online, "quote", "ACME", "--price", "12.52", *HAND)
    newer_fetch(capsys, online, monkeypatch)
    answer(monkeypatch, TIME_SERIES_DAILY=LIMIT)
    out = run_json(capsys, online, "quote", "ACME")[1]
    assert "--date 2026-10-26" in out["hint"] and out["kept"]["later_sessions"] is True


def test_the_row_stored_for_a_new_figure_keeps_the_day_the_price_was_given(capsys, online, monkeypatch):
    given(capsys, online)
    at = stored(online).fetched_at
    out = newer_fetch(capsys, online, monkeypatch)
    assert rows(online) == 2 and out["quote"]["fetched_at"] == at
    out = newer_fetch(capsys, online, monkeypatch, 29, *NEWER, ("2026-10-28", "15.00"))
    assert rows(online) == 3 and out["quote"]["fetched_at"] == at
    metrics = run_json(capsys, online, "metrics", "ACME")[1]
    assert metrics["market"]["quote"]["fetched_at"] == at
