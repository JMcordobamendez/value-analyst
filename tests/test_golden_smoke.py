"""``valor latest`` and ``valor report-tables`` run on every frozen real company, offline.

A figure the engine derives (Walmart's gross profit) used to reach ``latest`` without a field the
interim path reads and raise ``KeyError: 'months'``; no golden test ran either command on Walmart.
This pins only that they run and answer; the figures of ``latest`` are pinned elsewhere."""

import pytest
from golden_support import fetch_and_read, golden_cache, run_offline


@pytest.mark.parametrize("ticker", ["AAPL", "KO", "WMT", "MU"])
def test_latest_and_report_tables_run_on_every_frozen_company(capsys, tmp_path, ticker):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    latest = run_offline(capsys, tmp_path, "latest", ticker)
    assert "error" not in latest and latest["available"] in (True, False)
    tables = run_offline(capsys, tmp_path, "report-tables", ticker)
    assert "error" not in tables and tables
    # a line nobody reports is named by its label in the note of omitted lines, never by its id
    assert "cash_disposal_group" not in str(tables)
