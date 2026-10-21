"""Run `valor fetch` + `valor accounts` offline on a frozen cache and compare with a table."""

from __future__ import annotations

import json
import os
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main

GOLDEN = Path(__file__).parent / "golden"
M = Decimal(10**6)


def golden_cache(ticker: str) -> Path:
    cache = GOLDEN / ticker / "cache"
    if not cache.is_dir():
        message = (f"no frozen fixture for {ticker}: run `python tools/capture_golden.py {ticker}` "
                   "with VALOR_SEC_USER_AGENT set")
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return cache


def run_offline(capsys, data_dir: Path, *argv: str) -> dict:
    code = main(list(argv), env={"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    return out


def fetch_and_read(capsys, tmp_path: Path, cache: Path, ticker: str):
    shutil.copytree(cache, tmp_path / "cache")
    report = run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
    accounts = run_offline(capsys, tmp_path, "accounts", ticker, "--years", "12")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    return report, accounts, lines


def gaps_of(capsys, data_dir: Path, ticker: str) -> dict:
    return run_offline(capsys, data_dir, "gaps", ticker)


def stored_facts(data_dir: Path, company_id: str, *, interim: bool = False):
    from valor.cli import build_context
    from valor.config import load_config

    ctx = build_context(load_config({"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"}))
    try:
        return ctx.store.facts(company_id, interim=interim)
    finally:
        ctx.store.close()


def cached_body(cache: Path, url: str) -> bytes:
    from valor.http import CachedFetcher

    return CachedFetcher(cache, user_agent="golden", offline=True).get(url, max_age_days=None).body


def assert_identities_passed(gaps: dict, expected: dict[str, range]) -> None:
    """The identities that must have actually held, year by year: 'not reported failing' is not
    enough, because an identity whose input is missing is skipped, not passed."""
    passed = gaps["identities_passed"]
    for identity, years in expected.items():
        held = set(passed.get(identity, []))
        assert set(years) <= held, (identity, sorted(set(years) - held), gaps[
            "identities_not_checked_or_failed"])


def assert_table(lines, expected: dict[str, dict[int, str]], *, millions: bool = True) -> None:
    """expected: line_item -> fiscal year -> exact value (millions, or raw for per-share lines)."""
    for line, by_year in expected.items():
        for year, want in by_year.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official", (line, year, cell)
            got = Decimal(cell["value"])
            assert got == (Decimal(want) * M if millions else Decimal(want)), (line, year, got)


def assert_restated(lines, expected: dict[str, dict[int, str]]) -> None:
    """Figures a later report corrected: the latest value, official, flagged restated, with the
    history of the earlier values kept (never a conflict, never silently the original)."""
    for line, by_year in expected.items():
        for year, want in by_year.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official", (line, year, cell)
            assert Decimal(cell["value"]) == Decimal(want) * M, (line, year, cell["value"])
            assert "restated" in cell["flags"], (line, year, cell)
            history = cell["detail"]["history"]
            assert len(history) >= 2 and history[-1]["value"] == str(Decimal(want) * M), (
                line, year, history)
