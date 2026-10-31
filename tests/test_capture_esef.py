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
from valor.esef.client import BASE, URL_FILINGS, EsefClient
from valor.esef.fixtures import trim_package, trim_report, trim_xbrl_json
from valor.esef.pipeline import fetch_esef
from valor.gleif import URL_ISINS, URL_RECORD
from valor.http import CachedFetcher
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
    assert all("@" not in (ua or "") for _, ua in transport.asked)  # never a contact address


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


def test_a_capture_that_fails_while_swapping_puts_the_previous_one_back(capture, tmp_path, monkeypatch):
    from pathlib import Path
    old = tmp_path / "EJEMPLO" / "cache"
    old.mkdir(parents=True)
    (old / "keep.txt").write_text("previous capture", encoding="utf-8")
    rename = Path.rename

    def failing(self, target):
        if self.name == "cache" and Path(target) == old:  # the new capture into the place of the old
            raise OSError("device busy")
        return rename(self, target)
    monkeypatch.setattr(Path, "rename", failing)
    code = capture.main(["EJEMPLO", LEI, "--as-of", "2026-10-31", "--terms", TERMS], transport=site(),
                        golden_dir=tmp_path, min_interval=0)
    assert code == 1 and [p.name for p in old.iterdir()] == ["keep.txt"]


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
