import logging
import os
import random
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import quote, unquote

import httpx
import pytest
from secret_urls import LEAKY_URLS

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


# ---- round 4: no encoding, however nested or malformed, lets a secret through ----------------------

def _filtered(line):
    record = logging.LogRecord("httpx", logging.INFO, "", 0, line, (), None)
    valor_http.RedactingFilter().filter(record)
    return record.msg


@pytest.mark.parametrize("url", LEAKY_URLS)
def test_the_log_filter_hides_a_secret_behind_any_encoding(url):
    line = f'HTTP Request: GET {url} "HTTP/1.1 200 OK"'
    shown = _filtered(line)
    assert "SUPERSECRET" not in shown and "<redacted>" in shown
    assert shown.startswith("HTTP Request: GET https://e.com/doc")


@pytest.mark.parametrize("text, expected", [
    ("https://x.test/q?api_key%3DS3%26page%3D2", "https://x.test/q?api_key%3D<redacted>"),
    ("https://x.test/q?a=%zzapi_key=S3&b=2", "https://x.test/q?a=%zzapi_key=<redacted>&b=2"),
    ("https://x.test/q?a%%key=S3", "https://x.test/q?a%%key=<redacted>"),
    ("https://x.test/q?api_key%253DS3&b=2", "https://x.test/q?api_key%253D<redacted>&b=2"),
    ("https://x.test/q?next=%253Fapi_key%25253DS3%252526b%25253D2&c=3",
     "https://x.test/q?next=%253Fapi_key%25253D<redacted>&c=3"),
    ("https://x.test/q?next=%2Fp%3Fpage%3D2&x=1", "https://x.test/q?next=%2Fp%3Fpage%3D2&x=1"),
    ("https://x.test/q?a=%2525253D&b=2", "https://x.test/q?a=%2525253D&b=2"),
    ("https://x.test/q?api_ke%79=S3%26b&c=1", "https://x.test/q?api_ke%79=<redacted>&c=1"),
    ("https://x.test/q?next=%2F%3Fsig%3DS3%26b%3D2&x=1", "https://x.test/q?next=%2F%3Fsig%3D<redacted>&x=1"),
    ("https://x.test/q?api_key%25253DS3%2541&b=2", "https://x.test/q?api_key%25253D<redacted>&b=2"),
    ("https://x.test/q?key=%3Dtoken%253Dx%26a&b=2", "https://x.test/q?key=<redacted>&b=2"),
])
def test_the_rule_hides_exactly_the_value_behind_an_encoding(text, expected):
    assert valor_http.redact_url_secrets(text) == expected


def test_a_delimiter_encoded_too_many_times_to_be_read_hides_the_rest_of_the_text():
    text = "https://x.test/q?a=1&api_key%2525252525253DS3&b=2"
    assert valor_http.redact_url_secrets(text) == "https://x.test/q?a=1&api_key<redacted>"


# M-1 of the round-3 review: names of the closed list and endings not pinned by any test.
@pytest.mark.parametrize("name", ["authorization", "pwd", "passwd", "app_secret", "db_password",
                                  "AppSecret", "x-db-password", "pass", "pw", "passphrase", "passcode",
                                  "jwt", "bearer", "sessionid", "session_id", "credentials", "otp"])
def test_the_log_filter_hides_the_other_secret_names(name):
    assert _filtered(f"https://x.test/q?a=1&{name}=SUPERSECRET&b=2") == (
        f"https://x.test/q?a=1&{name}=<redacted>&b=2")


@pytest.mark.parametrize("line, expected", [
    ('GET https://x.test/q?key=S3 "HTTP/1.1 200 OK"',
     'GET https://x.test/q?key=<redacted> "HTTP/1.1 200 OK"'),
    ('url="https://x.test/q?key=S3" next', 'url="https://x.test/q?key=<redacted>" next'),
    ("url='https://x.test/q?key=S3' next", "url='https://x.test/q?key=<redacted>' next"),
    ("https://x.test/q?key=S3\tnext", "https://x.test/q?key=<redacted>\tnext"),
])
def test_a_hidden_value_ends_at_a_space_or_a_quote(line, expected):
    assert _filtered(line) == expected


# ---- the property: the rule hides at least what the original one did, and any encoding of it -------

ORIGINAL_RULE = re.compile(r"(?i)(key|token)(=|%3d)[^&\s\"']+")
CHUNKS = ["key", "api_key", "token", "Token", "KEY", "a", "x", "page", "=", "%3D", "%3d", "%26", "%25",
          "%", "%z", "%4", "%41", "%2", "?", "#", ";", "&", "/", ".", "-", "_", " ", '"', "'", "%0A",
          "SUPERSECRET", "SUPERSECRET", "%253D", "%5F", "&amp;", "é", "+", ",", "[", "]"]


def _shows(text):
    """The secret, at any depth of percent-decoding."""
    for _ in range(8):
        if "SUPERSECRET" in text:
            return True
        text = unquote(text)
    return "SUPERSECRET" in text


def test_whatever_the_original_rule_hid_stays_hidden():
    rng = random.Random(20261024)
    for _ in range(4000):
        text = "".join(rng.choice(CHUNKS) for _ in range(rng.randint(1, 14)))
        if "SUPERSECRET" in ORIGINAL_RULE.sub("<redacted>", text):
            continue
        assert "SUPERSECRET" not in valor_http.redact_url_secrets(text), text
        assert "SUPERSECRET" not in _filtered(text), text


SECRET_NAMES = ["key", "api_key", "token", "x-api-key", "private_token", "subscription_key", "password",
                "secret", "sig", "signature", "auth", "pwd", "passwd", "tokenid", "authorization",
                "app_secret", "Key", "API_KEY"]  # none starts with two hex digits: a lone '%' stays lone
PREFIXES = ["https://e.com/q?", "https://e.com/q?a=1&", "https://e.com/q?next=%3F", "https://e.com/q#",
            "https://e.com/q?a=100%", "https://e.com/q?a%%", "https://e.com/q?a=1;", "", "%",
            "https://e.com/q?next=https%3A%2F%2Fx.com%2Fcb%3F"]
# A malformed escape glues its characters to the name (``%zzpwd`` is no ``pwd`` for any server): only
# the floor, a name that ends in key or token, is still a secret behind it.
GLUING_PREFIXES = ["https://e.com/q?a=%zz", "GET https://e.com/q?a=%G1", "https://e.com/q?a=%4",
                   "https://e.com/q?a=%2"]
FLOOR_NAMES = ["key", "api_key", "token", "x-api-key", "private_token", "subscription_key", "API_KEY"]
DELIMITERS = ["=", "%3D", "%3d", "%253D", "%25253D"]
SUFFIXES = ["", "&b=2", "%26b%3D2", "%3D%3D", "=", " \"HTTP/1.1 200 OK\"", "'", "#x", "%2526b%253D2", "&"]


def _encode(text, rng):
    """``text`` with some of its characters percent-encoded once or twice."""
    out = []
    for c in text:
        roll = rng.random()
        if roll < 0.15:
            out.append(f"%{ord(c):02X}")
        elif roll < 0.2:
            out.append(f"%25{ord(c):02X}")
        else:
            out.append(c)
    return "".join(out)


@pytest.mark.parametrize("allow", [frozenset(), valor_http.BENIGN_PARAMETERS])
def test_no_encoding_of_a_secret_parameter_lets_its_value_through(allow):
    rng = random.Random(4242)
    for _ in range(3000):
        prefix = rng.choice(PREFIXES + GLUING_PREFIXES)
        name = rng.choice(FLOOR_NAMES if prefix in GLUING_PREFIXES else SECRET_NAMES)
        if rng.random() < 0.3:
            name = _encode(name, rng)
        value = _encode("SUPERSECRET", rng) if rng.random() < 0.3 else "SUPERSECRET"
        assignment = f"{name}{rng.choice(DELIMITERS)}{value}{rng.choice(SUFFIXES)}"
        for _ in range(rng.choice([0, 0, 1, 2])):  # a whole nested URL, encoded as a parameter value
            assignment = quote(assignment, safe="")
        text = prefix + assignment
        assert not _shows(valor_http.redact_url_secrets(text, allow=allow)), text
        if not allow:
            assert not _shows(_filtered(text)), text


@pytest.mark.parametrize("filler", ["key=", "%3D", "a%3D", "key%3D", "a%253D", "%25", "%2525", "%",
                                    "key=&", "%41%4", "a=", "%253Fkey%253D", "a[", "k[a]", "[a]="])
def test_twenty_thousand_characters_of_any_shape_take_no_time(filler):
    import time

    text = "https://x.test/q?" + filler * (20_000 // len(filler))
    start = time.perf_counter()
    valor_http.redact_url_secrets(text)
    assert time.perf_counter() - start < 2.0


def test_the_ends_of_the_values_are_looked_for_once_not_once_per_name(monkeypatch):
    real = valor_http._VALUE_END
    scans = []

    class Counting:
        def search(self, text, *pos):
            scans.append("search")
            return real.search(text, *pos)

        def finditer(self, text, *pos):
            scans.append("finditer")
            return real.finditer(text, *pos)

    monkeypatch.setattr(valor_http, "_VALUE_END", Counting())
    text = "https://x.test/q?" + "key=" * 5_000 + "&b=2"  # 5,000 names, one value: linear, not quadratic
    assert valor_http.redact_url_secrets(text) == "https://x.test/q?key=<redacted>&b=2"
    assert scans == ["finditer"]


@pytest.mark.parametrize("url", LEAKY_URLS)
def test_the_real_httpx_log_line_hides_a_secret_behind_any_encoding(caplog, url):
    valor_http.silence_http_logging()
    with caplog.at_level(logging.INFO, logger="httpx"):
        _get(url)
    assert "HTTP Request: GET https://e.com/doc" in caplog.text
    assert "SUPERSECRET" not in caplog.text


# ---- round 5: a value ends at the first delimiter AS WRITTEN, whatever reading showed its name ------

@pytest.mark.parametrize("text, expected", [
    ("https://x.test/q?api_key%253Dab%20S3&z=1", "https://x.test/q?api_key%253D<redacted>&z=1"),
    ("https://x.test/q?api_ke%2579=ab%22S3", "https://x.test/q?api_ke%2579=<redacted>"),
    ("https://x.test/q?sig%253D%0AS3&z=1", "https://x.test/q?sig%253D<redacted>&z=1"),
    ("https://x.test/q?key%253D&z=1", "https://x.test/q?key%253D&z=1"),  # empty: nothing to hide
    ("https://x.test/q?a=%252525256bS3", "https://x.test/q?a=<redacted>"),  # lower-case hex, too deep
])
def test_a_value_ends_at_a_delimiter_as_written(text, expected):
    assert valor_http.redact_url_secrets(text) == expected


@pytest.mark.parametrize("text, expected", [
    ("https://x.test/q?token[]=S3&z=1", "https://x.test/q?token[]=<redacted>&z=1"),
    ("https://x.test/q?filter[api_key]=S3&z=1", "https://x.test/q?filter[api_key]=<redacted>&z=1"),
    ("https://x.test/q?filter[name]=S3&z=1", "https://x.test/q?filter[name]=S3&z=1"),
    ("https://x.test/q?token[a]bc&z=1", "https://x.test/q?token[a]bc&z=1"),  # no '=': no assignment
    ("https://x.test/q?filter%5Bapi_key%5D=S3&z=1", "https://x.test/q?filter%5Bapi_key%5D=<redacted>&z=1"),
    ("https://x.test/q?a[key]%3DS3&z=1", "https://x.test/q?a[key]%3D<redacted>&z=1"),
])
def test_a_bracketed_name_is_a_secret_if_its_base_or_a_part_is(text, expected):
    assert valor_http.redact_url_secrets(text) == expected


def test_a_shallow_value_after_a_too_deep_escape_does_not_cut_its_hiding_short():
    text = "https://x.test/q?a=%252525256b&key=S3&next=%25252525253Fapi_key%25252525253DSUPERSECRET"
    assert valor_http.redact_url_secrets(text) == "https://x.test/q?a=<redacted>"


def _escaped(c, depth, rng):
    """``c`` percent-encoded ``depth`` times, the last escape in upper- or lower-case hex."""
    hexa = f"{ord(c):02X}" if rng.random() < 0.5 else f"{ord(c):02x}"
    return c if depth == 0 else "%" + "25" * (depth - 1) + hexa


@pytest.mark.parametrize("allow", [frozenset(), valor_http.BENIGN_PARAMETERS])
def test_no_mix_of_encoding_depths_lets_a_secret_through(allow):
    rng = random.Random(51)
    for _ in range(4000):
        name = "".join(_escaped(c, rng.randint(0, 4), rng) for c in rng.choice(SECRET_NAMES))
        if rng.random() < 0.2:
            name += rng.choice(["[]", "[0]", "%5B%5D", "%255B0%255D"])
        equals = _escaped("=", rng.randint(0, 3), rng)
        delimiter = _escaped(rng.choice(" &\"'\n\xa0#"), rng.randint(1, 4), rng)
        value = rng.choice(["", "ab"]) + delimiter + "SUPERSECRET"
        text = rng.choice(["https://e.com/q?", "https://e.com/q?next=", "https://e.com/q?x=1&"])
        text += name + equals + value + rng.choice(["", "&z=1", " \"HTTP/1.1 200 OK\""])
        assert not _shows(valor_http.redact_url_secrets(text, allow=allow)), text
        if not allow:
            assert not _shows(_filtered(text)), text
