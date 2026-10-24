import logging
import os
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

import httpx
import pytest

from valor import http as valor_http
from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache
from valor.quote import http_get


class FakeNet:
    def __init__(self, status=200, body=b'{"a": 1}'):
        self.calls = []
        self.status, self.body = status, body

    def __call__(self, url, headers):
        self.calls.append((url, headers))
        return self.status, self.body


def make(tmp_path, net, today, **kw):
    return CachedFetcher(tmp_path, user_agent="Jane jane@example.com", transport=net,
                         today=lambda: today, sleep=lambda s: None, **kw)


def test_download_then_cache_hit(tmp_path):
    net, day = FakeNet(), date(2026, 10, 21)
    f = make(tmp_path, net, day)
    first = f.get("https://x/a")
    second = f.get("https://x/a")
    assert (first.from_cache, second.from_cache) == (False, True)
    assert len(net.calls) == 1
    assert net.calls[0][1]["User-Agent"] == "Jane jane@example.com"
    assert f.get_json("https://x/a") == {"a": 1}


def test_stale_entry_is_refreshed_after_seven_days(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    later = make(tmp_path, net, date(2026, 10, 9))  # 8 days
    assert later.get("https://x/a").from_cache is False
    assert len(net.calls) == 2


def test_entry_exactly_seven_days_old_is_still_fresh(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2026, 10, 1)).get("https://x/a")
    same = make(tmp_path, net, date(2026, 10, 1) + timedelta(days=7))
    assert same.get("https://x/a").from_cache is True


def test_immutable_entries_never_go_stale(tmp_path):
    net = FakeNet()
    make(tmp_path, net, date(2020, 1, 1)).get("https://x/doc", max_age_days=None)
    assert make(tmp_path, net, date(2026, 1, 1)).get("https://x/doc", max_age_days=None).from_cache


def test_offline_never_touches_the_network_and_serves_stale(tmp_path):
    net = FakeNet()
    seed_cache(tmp_path, "https://x/a", b"{}", "2020-01-01")
    f = make(tmp_path, net, date(2026, 10, 21), offline=True)
    assert f.get("https://x/a").from_cache is True  # stale but offline: frozen fixture
    with pytest.raises(OfflineMiss):
        f.get("https://x/missing")
    assert net.calls == []


def test_http_error_is_not_cached_and_raises(tmp_path):
    net = FakeNet(status=503)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="HTTP 503"):
        f.get("https://x/a")
    net.status = 200
    assert f.get("https://x/a").from_cache is False


def test_rate_limit_spaces_network_calls(tmp_path):
    sleeps, clock = [], [0.0]
    f = CachedFetcher(tmp_path, transport=FakeNet(), today=lambda: date(2026, 10, 21),
                      sleep=sleeps.append, monotonic=lambda: clock[0], min_interval=0.1)
    f.get("https://x/1")
    clock[0] = 0.03
    f.get("https://x/2")
    assert sleeps == [pytest.approx(0.07)]


def test_an_offline_miss_is_a_fetch_error(tmp_path):
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(FetchError):
        f.get("https://x/missing")


def test_a_truncated_cache_entry_is_a_clear_fetch_error_not_a_traceback(tmp_path):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))
    with pytest.raises(FetchError, match="not valid JSON"):
        f.get_json("https://x/a")


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_points_at_the_user_agent_and_is_not_cached(tmp_path, status):
    net = FakeNet(status=status)
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="VALOR_SEC_USER_AGENT"):
        f.get("https://x/a")
    with pytest.raises(FetchError):
        f.get("https://x/a")
    assert len(net.calls) == 2  # nothing cached, nothing hidden


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_is_a_source_refused_which_is_still_a_fetch_error(tmp_path, status):
    f = make(tmp_path, FakeNet(status=status), date(2026, 10, 21))
    with pytest.raises(SourceRefused, match=f"HTTP {status}") as info:
        f.get("https://x/a")
    assert isinstance(info.value, FetchError)


def test_other_http_errors_are_not_a_refusal(tmp_path):
    f = make(tmp_path, FakeNet(status=500), date(2026, 10, 21))
    with pytest.raises(FetchError) as info:
        f.get("https://x/a")
    assert not isinstance(info.value, SourceRefused)


def test_default_min_interval_is_the_sec_courtesy_gap(tmp_path):
    sleeps, clock = [], [0.0]
    f = CachedFetcher(tmp_path, transport=FakeNet(), today=lambda: date(2026, 10, 21),
                      sleep=sleeps.append, monotonic=lambda: clock[0])
    f.get("https://x/1")
    f.get("https://x/2")
    assert sleeps == [pytest.approx(0.11)]


def test_unreadable_meta_is_a_miss_online_and_heals(tmp_path):
    net = FakeNet()
    f = make(tmp_path, net, date(2026, 10, 21))
    f.get("https://x/a")
    (meta,) = tmp_path.glob("*.meta.json")
    meta.write_text('{"fetched_on": ')
    assert f.get("https://x/a").from_cache is False
    assert f.get("https://x/a").from_cache is True
    assert len(net.calls) == 2


@pytest.mark.parametrize("junk", ['{"fetched_on": ', "", '{"fetched_on": "not-a-date"}'])
def test_unreadable_meta_offline_is_a_fetch_error_naming_the_path(tmp_path, junk):
    seed_cache(tmp_path, "https://x/a", b"{}", "2020-01-01")
    (meta,) = tmp_path.glob("*.meta.json")
    meta.write_text(junk)
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(OfflineMiss, match=meta.name):
        f.get("https://x/a")


def test_writes_leave_no_temp_files(tmp_path):
    make(tmp_path, FakeNet(), date(2026, 10, 21)).get("https://x/a")
    assert sorted(p.suffix for p in tmp_path.iterdir()) == [".body", ".json"]


def test_an_empty_body_is_rejected_and_not_cached(tmp_path):
    net = FakeNet(body=b"")
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match="empty"):
        f.get("https://x/a")
    assert list(tmp_path.iterdir()) == []


def test_unparseable_json_evicts_the_entry_and_names_it(tmp_path):
    net = FakeNet(body=b'{"a": ')
    f = make(tmp_path, net, date(2026, 10, 21))
    with pytest.raises(FetchError, match=r"\.body"):
        f.get_json("https://x/a")
    assert list(tmp_path.iterdir()) == []
    net.body = b'{"a": 1}'
    assert f.get_json("https://x/a") == {"a": 1}


def test_offline_json_failure_keeps_the_frozen_entry(tmp_path):
    seed_cache(tmp_path, "https://x/a", b'{"a": ', "2020-01-01")
    f = make(tmp_path, FakeNet(), date(2026, 10, 21), offline=True)
    with pytest.raises(FetchError, match=r"\.body"):
        f.get_json("https://x/a")
    assert len(list(tmp_path.iterdir())) == 2


def test_eviction_failure_does_not_mask_the_fetch_error(tmp_path, monkeypatch):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))

    def deny(self, missing_ok=False):
        raise PermissionError("read-only cache")

    monkeypatch.setattr("pathlib.Path.unlink", deny)
    with pytest.raises(FetchError, match=r"\.body") as err:
        f.get_json("https://x/a")
    assert "could not be removed" in str(err.value)
    assert "PermissionError" in str(err.value) and "by hand" in str(err.value)
    assert "evicted" not in str(err.value)


def test_successful_eviction_says_so(tmp_path):
    f = make(tmp_path, FakeNet(body=b'{"a": '), date(2026, 10, 21))
    with pytest.raises(FetchError, match="evicted"):
        f.get_json("https://x/a")


def _fail_nth_replace(monkeypatch, nth):
    import os
    real, count = os.replace, [0]

    def replace(src, dst):
        count[0] += 1
        if count[0] == nth:
            raise OSError("disk full")
        real(src, dst)

    monkeypatch.setattr("valor.http.os.replace", replace)


def test_a_failed_meta_write_leaves_no_readable_entry(tmp_path, monkeypatch):
    net = FakeNet()
    f = make(tmp_path, net, date(2026, 10, 21))
    _fail_nth_replace(monkeypatch, 2)  # body lands, meta does not
    with pytest.raises(OSError):
        f.get("https://x/a")
    monkeypatch.undo()
    with pytest.raises(OfflineMiss):
        make(tmp_path, net, date(2026, 10, 21), offline=True).get("https://x/a")
    assert f.get("https://x/a").from_cache is False


def test_the_meta_is_written_last_so_a_failure_keeps_the_old_date(tmp_path, monkeypatch):
    net = FakeNet(body=b'{"v": 1}')
    seed_cache(tmp_path, "https://x/a", b'{"v": 0}', "2020-01-01")
    f = make(tmp_path, net, date(2026, 10, 21))
    _fail_nth_replace(monkeypatch, 2)
    with pytest.raises(OSError):
        f.get("https://x/a")
    monkeypatch.undo()
    got = make(tmp_path, net, date(2026, 10, 21), offline=True).get("https://x/a")
    assert got.fetched_on == date(2020, 1, 1)  # never a new date over an old body


def test_a_transport_error_never_carries_the_user_agent_out_of_the_fetcher(tmp_path):
    ua = "Jane jane@example.com"

    def leaky(url, headers):
        raise FetchError(f"{url}: Illegal header value {headers['User-Agent']!r}")

    f = CachedFetcher(tmp_path, user_agent=ua, transport=leaky, sleep=lambda s: None)
    with pytest.raises(FetchError) as caught:
        f.get("https://x/a")
    assert "jane" not in str(caught.value).lower() and "<redacted>" in str(caught.value)
    assert str(caught.value).startswith("https://x/a: Illegal header value")


def test_the_real_transport_strips_the_user_agent_from_httpx_errors(monkeypatch):
    import httpx

    from valor.http import _httpx_transport

    def bad(url, headers, **kw):
        raise httpx.LocalProtocolError(f"Illegal header value {headers['User-Agent']!r}")

    monkeypatch.setattr(httpx, "get", bad)
    with pytest.raises(FetchError) as caught:
        _httpx_transport("https://x/a", {"User-Agent": "Jane jane@example.com"})
    assert "jane" not in str(caught.value).lower()


def test_a_refusal_raised_by_the_transport_stays_a_source_refused(tmp_path):
    def refusing(url, headers):
        raise SourceRefused(f"{url}: refused for {headers['User-Agent']}")

    f = make(tmp_path, refusing, date(2026, 10, 21))
    with pytest.raises(SourceRefused) as info:  # the pipeline stops on the class, not the text
        f.get("https://x/a")
    assert "jane@example.com" not in str(info.value) and "<redacted>" in str(info.value)


@pytest.fixture(autouse=True)
def _restore_http_loggers():
    """These tests lower and raise the levels of the global ``httpx``/``httpcore`` loggers; whatever
    happens, the next test finds them as they were."""
    saved = {name: (logging.getLogger(name).level, list(logging.getLogger(name).filters))
             for name in ("httpx", "httpcore")}
    yield
    for name, (level, filters) in saved.items():
        log = logging.getLogger(name)
        log.setLevel(level)
        log.filters[:] = filters


def _mock_client():
    return httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(200, content=b"x")))


def _get(url):
    with _mock_client() as client:
        client.get(url)


_SRC = str(Path(__file__).resolve().parent.parent / "src")


def _fresh_process(module, after_import=""):
    """Run a new interpreter that configures logging at INFO (what a library user or the Plan 4 skill
    may do), imports ONLY ``module`` and makes one request carrying a key; return its stderr."""
    code = ("import logging; logging.basicConfig(level=logging.INFO)\n"
            f"import {module}\n"
            f"{after_import}\n"
            "import httpx\n"
            "c = httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200)))\n"
            "c.get('https://example.test/q?apikey=SECRET123')\n")
    env = {**os.environ, "PYTHONPATH": _SRC}
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True, env=env)
    return done.stderr


@pytest.mark.parametrize("module", ["valor.http", "valor.quote"])
def test_importing_the_module_keeps_the_http_libraries_quiet(module):
    err = _fresh_process(module)
    assert "SECRET123" not in err and "HTTP Request" not in err


@pytest.mark.parametrize("module", ["valor.http", "valor.quote"])
def test_importing_the_module_installs_the_filter_that_survives_a_raised_level(module):
    err = _fresh_process(module, "logging.getLogger('httpx').setLevel(logging.INFO)")
    assert "HTTP Request: GET https://example.test/q" in err  # it did log the request
    assert "SECRET123" not in err
    assert "apikey=<redacted>" in err


def test_silencing_sets_the_levels_of_both_libraries():
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.DEBUG)  # what a verbose configuration does
    valor_http.silence_http_logging()
    assert logging.getLogger("httpx").level == logging.WARNING
    assert logging.getLogger("httpcore").level == logging.WARNING


def test_a_real_request_resets_the_level_somebody_lowered(monkeypatch):
    monkeypatch.setattr(httpx, "get", lambda *a, **k: httpx.Response(200, content=b"x"))
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    valor_http._httpx_transport("https://example.test/q", {})
    assert logging.getLogger("httpx").level == logging.WARNING


def test_the_quote_request_resets_the_level_too(monkeypatch):
    """``fetch_quote`` can be used without the CLI, hence without anyone having imported the fetcher
    first: the request that carries the key keeps the libraries quiet on its own."""
    seen = []

    def get(url, **kwargs):
        seen.append(logging.getLogger("httpx").level)
        return httpx.Response(200, content=b"x")

    monkeypatch.setattr(httpx, "get", get)
    logging.getLogger("httpx").setLevel(logging.DEBUG)
    assert http_get("https://example.test/query?apikey=SECRET123") == b"x"
    assert seen == [logging.WARNING]


def test_httpx_log_lines_never_carry_the_api_key_even_if_the_level_is_raised(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):  # raises the level: the filter is the barrier
        _get("https://example.test/q?function=X&apikey=SECRET123&symbol=KO")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "SECRET123" not in caplog.text
    assert "apikey=<redacted>&symbol=KO" in caplog.text  # the rest of the line stays readable


def test_httpx_log_lines_never_carry_an_email(caplog):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _get("https://example.test/q?contact=jane@example.com")
    assert "HTTP Request: GET https://example.test/q" in caplog.text  # it did log the request
    assert "jane@example.com" not in caplog.text


def test_silencing_twice_does_not_stack_filters():
    valor_http.silence_http_logging()
    valor_http.silence_http_logging()
    mine = [f for f in logging.getLogger("httpx").filters
            if isinstance(f, valor_http.RedactingFilter)]
    assert len(mine) == 1


@pytest.mark.parametrize("param", [
    "apikey", "APIKEY", "api_key", "api-key", "x_apikey", "key", "token", "Token", "access_token",
])
def test_httpx_log_lines_hide_the_value_of_any_key_or_token_parameter(caplog, param):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _get(f"https://example.test/q?a=1&{param}=SECRET123&b=2")
    assert "HTTP Request: GET https://example.test/q" in caplog.text
    assert "SECRET123" not in caplog.text
    assert "a=1&" in caplog.text and "&b=2" in caplog.text  # the rest of the line stays readable


@pytest.mark.parametrize("separator", ["%3D", "%3d"])
def test_httpx_log_lines_hide_a_percent_encoded_key(caplog, separator):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _get(f"https://example.test/q?next=/p?apikey{separator}SECRET123")
    assert "HTTP Request: GET https://example.test/q" in caplog.text
    assert "SECRET123" not in caplog.text


# ---- the one rule for a secret in a URL, shared by the log filter and by `valor snapshot` ------------


@pytest.mark.parametrize("text, expected", [
    ("GET https://x.test/q?apikey=S3&symbol=KO", "GET https://x.test/q?apikey=<redacted>&symbol=KO"),
    ("GET https://x.test/q?api_ke%79=S3", "GET https://x.test/q?api_ke%79=<redacted>"),
    ("GET https://x.test/q?keyword=date&author=abc", "GET https://x.test/q?keyword=date&author=abc"),
    ("https://x.test/q?password=S3&Signature=S4&x=1", "https://x.test/q?password=<redacted>&Signature=<redacted>&x=1"),
    ("https://x.test/q?next=%2F%3Fkey%3DS3", "https://x.test/q?next=%2F%3Fkey%3D<redacted>"),
    ("https://x.test/q?next=%2F%3Fsig%3DS3&x=1", "https://x.test/q?next=%2F%3Fsig%3D<redacted>&x=1"),
    ("https://x.test/q?API_KEY=S3&Token=S4", "https://x.test/q?API_KEY=<redacted>&Token=<redacted>"),
    ("https://x.test/q?key=&x=1", "https://x.test/q?key=&x=1"),  # nothing to hide
    ("https://x.test/q?token=key=S3&x=1", "https://x.test/q?token=<redacted>&x=1"),
    ("https://x.test/q?key=S3&token=S4", "https://x.test/q?key=<redacted>&token=<redacted>"),
])
def test_one_rule_hides_the_secrets_of_a_url(text, expected):
    assert valor_http.redact_url_secrets(text) == expected


def test_the_log_filter_uses_that_rule():
    line = "GET https://x.test/q?%6Bey=S3&keyword=a"
    record = logging.LogRecord("httpx", logging.INFO, "", 0, line, (), None)
    valor_http.RedactingFilter().filter(record)
    assert record.msg == "GET https://x.test/q?%6Bey=<redacted>&keyword=a"


def test_a_url_httpx_calls_invalid_is_a_fetch_error_not_a_crash():
    with pytest.raises(FetchError):
        valor_http._httpx_transport("http://example.com/a\nb", {})


# ---- round 3: the floor is any name that ends in key or token --------------------------------------

LEAKED_BY_ROUND_2 = ["api_token", "bearer_token", "private_key", "subscription_key", "app_key",
                     "consumer_key", "csrf_token", "x-session-token", "private_token", "sas_token",
                     "authkey", "x-functions-key", "apikey"]


@pytest.mark.parametrize("name", LEAKED_BY_ROUND_2)
def test_the_log_filter_hides_any_name_that_ends_in_key_or_token(name):
    line = f"HTTP Request: GET https://x.test/q?a=1&{name}=SUPERSECRET&b=2"
    record = logging.LogRecord("httpx", logging.INFO, "", 0, line, (), None)
    valor_http.RedactingFilter().filter(record)
    assert record.msg == f"HTTP Request: GET https://x.test/q?a=1&{name}=<redacted>&b=2"


@pytest.mark.parametrize("name", ["sortkey", "monkey", "pageToken", "nextPageToken", "next_page_token",
                                  "page_token", "continuation_token", "cursor_token"])
def test_the_rule_hides_them_all_unless_a_listed_name_is_allowed(name):
    text = f"https://x.test/q?{name}=abc"
    assert valor_http.redact_url_secrets(text) == f"https://x.test/q?{name}=<redacted>"
    assert valor_http.redact_url_secrets(text, allow=valor_http.BENIGN_PARAMETERS) == text


def test_the_log_filter_has_no_exceptions():
    record = logging.LogRecord("httpx", logging.INFO, "", 0, "https://x.test/?sortkey=abc", (), None)
    valor_http.RedactingFilter().filter(record)
    assert record.msg == "https://x.test/?sortkey=<redacted>"


@pytest.mark.parametrize("filler", ["a", "%41"])
def test_twenty_thousand_characters_without_an_equals_sign_take_no_time(filler):
    import time

    text = "https://x.test/q?" + filler * 20_000
    start = time.perf_counter()
    assert valor_http.redact_url_secrets(text) == text
    assert time.perf_counter() - start < 2.0
