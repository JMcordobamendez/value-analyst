from datetime import date, timedelta

import pytest

from valor.http import CachedFetcher, FetchError, OfflineMiss, SourceRefused, seed_cache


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
