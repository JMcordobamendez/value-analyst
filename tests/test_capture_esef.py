"""tools/capture_esef.py against a fake filings.xbrl.org and GLEIF (no network): what it keeps, what it
trims, what it refuses, and that the engine fetches the frozen world offline."""

import io
import json
import zipfile
from datetime import date

import pytest
from esef_support import (
    LEI,
    REPORT_TEXT,
    filing_item,
    isin_items,
    lei_record,
    package_zip,
    page,
    statements,
    xbrl_json,
)
from golden_support import load_tool

from valor.chart import load_ifrs
from valor.esef.client import BASE, URL_FILINGS, USER_AGENT, EsefClient, absolute
from valor.esef.fixtures import trim_package, trim_report, trim_xbrl_json
from valor.esef.pipeline import fetch_esef
from valor.gleif import URL_ISINS, URL_RECORD
from valor.http import CachedFetcher, FetchError
from valor.store import Store

TERMS = "terms read on the day of the capture"


@pytest.fixture
def capture():
    return load_tool("capture_esef")


def big_report(fy):
    """A report with a block-tagged note (text) beside its figures."""
    start = date(fy, 1, 1)
    note = {"value": "<div>" + "texto de la nota " * 2000 + "</div>",
            "dimensions": {"concept": "ifrs-full:DisclosureOfLeasesExplanatory", "entity": f"lei:{LEI}",
                           "period": f"{start}T00:00:00/{date(fy + 1, 1, 1)}T00:00:00", "language": "es"}}
    return xbrl_json([*statements(fy, revenue=100 * fy % 7 + 100, assets=1000), note])


def site(late=False):
    items = [filing_item(date(2024, 12, 31), date_added="2025-03-01 10:00:00"),
             filing_item(date(2025, 12, 31), date_added="2026-03-01 10:00:00")]
    if late:
        items.append(filing_item(date(2026, 12, 31), date_added="2027-03-01 10:00:00"))
    pages = {URL_FILINGS.format(lei=LEI): page(items[:1], "/api/next"),
             BASE + "/api/next": page(items[1:]),
             URL_RECORD.format(lei=LEI): json.dumps({"data": lei_record()}).encode(),
             URL_ISINS.format(lei=LEI): json.dumps({"data": isin_items("ES0000EJEMP5")}).encode()}
    for item in items:
        a, fy = item["attributes"], int(item["attributes"]["period_end"][:4])
        pages[BASE + a["json_url"]] = big_report(fy)
        pages[BASE + a["package_url"]] = package_zip(fy)
        pages[BASE + a["report_url"]] = ("<html><body><img src='data:image/png;base64," + "A" * 50000
                                         + "'/>" + REPORT_TEXT[12:]).encode()
    asked = []

    def transport(url, headers):
        asked.append((url, headers.get("User-Agent")))
        return (200, pages[url]) if url in pages else (404, b"")
    transport.asked = asked
    return transport


def test_the_capture_freezes_a_world_the_engine_fetches_offline(capture, tmp_path):
    transport = site()
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 0
    cache = tmp_path / "EJEMPLO" / "cache"
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "v.sqlite")
    report = fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "docs", *load_ifrs(), LEI)
    assert report.fiscal_years[-2:] == [2024, 2025] and report.documents == 1
    captured = (tmp_path / "EJEMPLO" / "CAPTURED.txt").read_text(encoding="utf-8")
    assert "as of 2026-10-31" in captured and f"terms as read: {TERMS}" in captured
    assert captured.count("sha256 ") == 2
    assert {ua for _, ua in transport.asked} == {USER_AGENT} and "@" not in USER_AGENT
    # packages and GLEIF are frozen too, and the engine reads the package offline
    for item in EsefClient(fetcher).filings(LEI):
        assert fetcher.get(absolute(item.package_url), max_age_days=None).body
    assert fetcher.get(URL_ISINS.format(lei=LEI)).body and fetcher.get(URL_RECORD.format(lei=LEI)).body
    assert {k: v for k, v in report.extension_scan.items() if k.endswith(":package")} == {
        f"{r.filing_id}:package": "ok" for r in EsefClient(fetcher).filings(LEI)}


def test_nothing_added_after_the_as_of_day_is_kept(capture, tmp_path):
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS],
                        transport=site(late=True), golden_dir=tmp_path, min_interval=0) == 0
    fetcher = CachedFetcher(tmp_path / "EJEMPLO" / "cache", offline=True)
    rows = EsefClient(fetcher).filings(LEI)
    assert [r.filing_id[21:31] for r in rows] == ["2024-12-31", "2025-12-31"]


def test_a_capture_over_the_budget_writes_nothing_and_keeps_the_previous_one(capture, tmp_path):
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS, "--max-mb", "0.001"],
                        transport=site(), golden_dir=tmp_path, min_interval=0)
    assert code == 1 and (old / "keep.txt").exists()


def test_the_terms_and_the_as_of_day_are_required(capture, tmp_path):
    with pytest.raises(SystemExit):
        capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31"], transport=site(), golden_dir=tmp_path)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "31-10-2026", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path) == 1


@pytest.mark.parametrize("terms", ["", "   ", "<what the terms of filings.xbrl.org and GLEIF say>"])
def test_terms_left_empty_or_as_the_placeholder_are_refused(capture, tmp_path, capsys, terms):
    transport = site()
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", terms], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 1
    assert "--terms" in capsys.readouterr().err
    assert transport.asked == [] and not (tmp_path / "EJEMPLO").exists()


def test_a_capture_that_fails_while_writing_keeps_the_previous_one_whole(capture, tmp_path, monkeypatch):
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    written = []

    def failing(cache, url, body, fetched_on):
        if written:
            raise OSError("disk full")
        written.append(url)
        capture_seed(cache, url, body, fetched_on)
    capture_seed = capture.seed_cache
    monkeypatch.setattr(capture, "seed_cache", failing)
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and [p.name for p in old.iterdir()] == ["keep.txt"]
    assert sorted(p.name for p in (tmp_path / "EJEMPLO").iterdir()) == ["cache"]  # no half capture


@pytest.mark.parametrize("had_record", [True, False])
def test_a_capture_that_fails_while_swapping_puts_the_previous_one_back(capture, tmp_path, monkeypatch,
                                                                        had_record):
    from pathlib import Path
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    if had_record:
        (tmp_path / "EJEMPLO" / "CAPTURED.txt").write_text("previous record", encoding="utf-8")
    rename = Path.rename

    def failing(self, target):
        if self.name == "cache" and Path(target) == old:  # the new capture into the place of the old
            raise OSError("device busy")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", failing)
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and [p.name for p in old.iterdir()] == ["keep.txt"]
    record = tmp_path / "EJEMPLO" / "CAPTURED.txt"
    assert (record.read_text() == "previous record") if had_record else not record.exists()


def test_trimming_keeps_every_numeric_fact_and_drops_the_text():
    body = big_report(2025)
    trimmed = trim_xbrl_json(body)
    assert len(trimmed) < len(body) / 5
    kept = json.loads(trimmed)["facts"].values()
    assert all("unit" in f["dimensions"] for f in kept) and len(kept) == len(statements(
        2025, revenue=1, assets=1))


def test_the_package_keeps_its_taxonomy_and_loses_its_report_and_is_the_same_bytes_twice():
    trimmed = trim_package(package_zip(2025))
    names = zipfile.ZipFile(io.BytesIO(trimmed)).namelist()
    assert names and all(n.endswith((".xsd", ".xml")) for n in names)
    assert trim_package(package_zip(2025)) == trimmed


def test_the_report_keeps_the_text_the_engine_stores():
    from valor.documents import html_to_text
    original = ("<html><body><img src='data:,x'/>" + REPORT_TEXT[12:]).encode()
    assert html_to_text(trim_report(original)) == html_to_text(original)


def cached_urls(cache):
    return {json.loads(p.read_text(encoding="utf-8"))["url"] for p in cache.glob("*.meta.json")}


def test_the_late_filing_is_not_even_downloaded_into_the_capture(capture, tmp_path):
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS],
                        transport=site(late=True), golden_dir=tmp_path, min_interval=0) == 0
    assert not [u for u in cached_urls(tmp_path / "EJEMPLO" / "cache") if "2026-12-31" in u]


def test_every_entry_is_stamped_with_the_as_of_day_not_with_today(capture, tmp_path):
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-06-30", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0) == 0
    metas = list((tmp_path / "EJEMPLO" / "cache").glob("*.meta.json"))
    stamps = {json.loads(p.read_text(encoding="utf-8"))["fetched_on"] for p in metas}
    assert metas and stamps == {"2026-06-30"}


def test_the_requests_are_spaced_by_the_interval_given(capture, tmp_path, monkeypatch):
    seen = []

    def spy(*args, **kwargs):
        seen.append(kwargs.get("min_interval"))
        return CachedFetcher(*args, **kwargs)
    monkeypatch.setattr(capture, "CachedFetcher", spy)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0.37) == 0
    assert seen == [0.37]


def test_with_a_work_folder_a_second_run_goes_on_after_a_cut_connection(capture, tmp_path, capsys):
    inner, cut = site(), []
    second = BASE + filing_item(date(2025, 12, 31))["attributes"]["package_url"]

    def transport(url, headers):
        if url == second and not cut:
            cut.append(url)
            raise FetchError(url, "the connection was cut")
        return inner(url, headers)
    argv = ["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS, "--work", str(tmp_path / "work")]
    out = tmp_path / "golden"
    assert capture.main(argv, transport=transport, golden_dir=out, min_interval=0) == 1
    assert "the connection was cut" in capsys.readouterr().err and not (out / "EJEMPLO").exists()
    before = [u for u, _ in inner.asked]
    assert capture.main(argv, transport=transport, golden_dir=out, min_interval=0) == 0
    again = [u for u, _ in inner.asked[len(before):]]
    assert second in again and not [u for u in again if u in before]  # nothing downloaded twice
    assert (out / "EJEMPLO" / "CAPTURED.txt").exists()


@pytest.mark.parametrize("status", [403, 429])
def test_a_refusal_stops_the_capture_at_once_and_keeps_the_previous_one(capture, tmp_path, capsys, status):
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    inner = site()
    refused = BASE + filing_item(date(2024, 12, 31))["attributes"]["package_url"]

    def transport(url, headers):
        answer = inner(url, headers)
        return (status, b"") if url == refused else answer
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=transport,
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and "capture_esef:" in capsys.readouterr().err
    assert [u for u, _ in inner.asked].count(refused) == 1 and inner.asked[-1][0] == refused  # no more asked
    assert sorted(p.name for p in (tmp_path / "EJEMPLO").iterdir()) == ["cache"]
    assert [p.name for p in old.iterdir()] == ["keep.txt"]


def test_a_trim_that_changes_what_the_engine_reads_is_a_finding_and_writes_nothing(
        capture, tmp_path, capsys, monkeypatch):
    def lossy(body):
        data = json.loads(body)
        data["facts"] = dict(list(data["facts"].items())[1:])
        return json.dumps(data).encode()
    monkeypatch.setattr(capture, "trim_xbrl_json", lossy)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0) == 1
    assert "FINDING" in capsys.readouterr().err and not (tmp_path / "EJEMPLO").exists()


def test_no_consolidated_report_to_freeze_is_refused(capture, tmp_path, capsys, monkeypatch):
    monkeypatch.setattr(capture, "choose_reports", lambda read, lei: ({}, {"x": "y"}))
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0) == 1
    assert "no consolidated report" in capsys.readouterr().err and not (tmp_path / "EJEMPLO").exists()


def test_a_bad_package_names_the_filing_and_exits_without_a_traceback(capture, tmp_path, capsys):
    inner = site()

    def transport(url, headers):
        return (200, b"not a zip") if url.endswith(".zip") else inner(url, headers)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 1
    err = capsys.readouterr().err
    assert "BadZipFile" in err and f"{LEI}-2024-12-31" in err and not (tmp_path / "EJEMPLO").exists()


def test_a_report_of_an_unexpected_shape_names_the_filing_and_exits(capture, tmp_path, capsys, monkeypatch):
    def broken(body):
        raise AttributeError("'list' object has no attribute 'items'")
    monkeypatch.setattr(capture, "trim_xbrl_json", broken)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0) == 1
    err = capsys.readouterr().err
    assert "AttributeError" in err and f"{LEI}-2024-12-31" in err and not (tmp_path / "EJEMPLO").exists()


@pytest.mark.parametrize("as_of", ["20261031", "2026-W44-1", "2026-10-31T00:00"])
def test_the_as_of_day_is_a_calendar_day_as_yyyy_mm_dd_only(capture, tmp_path, as_of):
    transport = site()
    assert capture.main(["EJEMPLO", LEI, "--as-of", as_of, "--terms", TERMS], transport=transport,
                        golden_dir=tmp_path, min_interval=0) == 1
    assert transport.asked == []


def test_the_frozen_text_splits_lines_exactly_as_the_engine_does():
    from valor.documents import html_to_text
    original = ("<html><body><p>uno\u2028dos\u0085tres</p><p>cuatro\x0bcinco</p></body></html>").encode()
    assert html_to_text(trim_report(original)) == html_to_text(original)


def test_a_failure_putting_the_record_in_place_leaves_the_previous_capture_and_its_record(
        capture, tmp_path, monkeypatch):
    from pathlib import Path
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    record = tmp_path / "EJEMPLO" / "CAPTURED.txt"
    record.write_text("previous record", encoding="utf-8")
    rename = Path.rename

    def failing(self, target):
        if self.name == "CAPTURED.txt" and Path(target) == record:
            raise OSError("read-only")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", failing)
    assert capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0) == 1
    assert [p.name for p in old.iterdir()] == ["keep.txt"] and record.read_text() == "previous record"
