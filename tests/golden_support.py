"""Run `valor fetch` + `valor accounts` offline on a frozen cache and compare with a table."""

from __future__ import annotations

import importlib.util
import io
import json
import os
import shutil
from decimal import Decimal
from pathlib import Path

import pytest

from valor.cli import main

ROOT = Path(__file__).resolve().parent.parent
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


def assert_restated(lines, expected: dict[str, dict[int, str]],
                    chains: dict[str, list[str]] | None = None, *, year: int | None = None) -> None:
    """Figures a later report corrected: the latest value, official, flagged restated, with the
    whole chain of the earlier values kept (never a conflict, never silently the original).
    ``chains`` (line -> values in millions, oldest first) pins the chain exactly, for ``year``."""
    for line, by_year in expected.items():
        for fiscal_year, want in by_year.items():
            cell = lines[line][str(fiscal_year)]
            assert cell["status"] == "official", (line, fiscal_year, cell)
            assert Decimal(cell["value"]) == Decimal(want) * M, (line, fiscal_year, cell["value"])
            assert "restated" in cell["flags"], (line, fiscal_year, cell)
            assert "R" in cell["mark"], (line, fiscal_year, cell)  # the mark the reader sees
            history = cell["detail"]["history"]
            assert len(history) >= 3 and history[-1]["value"] == str(Decimal(want) * M), (
                line, fiscal_year, history)
            if chains is not None and fiscal_year == year:
                assert [h["value"] for h in history] == [str(Decimal(v) * M) for v in chains[line]], (
                    line, fiscal_year, history)


def assert_no_conflict_and_no_inconsistency(lines, inconsistency_years) -> None:
    """A conflict on ANY line is a failure (successive restatements are `restated`, so what is
    left in conflict would be a real disagreement between filings), and so is an inconsistent
    year among ``inconsistency_years``."""
    inconsistent = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                    if int(y) in inconsistency_years and cell["status"] == "official_inconsistent"]
    conflicts = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                 if cell["status"] == "conflict"]
    assert inconsistent == [] and conflicts == []


def load_tool(name: str):
    """Import ``tools/<name>.py`` (a script, not a package) so its ``main`` can be run in-process."""
    spec = importlib.util.spec_from_file_location(f"tool_{name}", ROOT / "tools" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def ascii_locale(monkeypatch) -> None:
    """Make a file opened WITHOUT an explicit encoding use ASCII, as on a machine whose locale is
    not UTF-8 (Windows cp1252, a bare `C` locale with UTF-8 mode off). A tool that forgets
    ``encoding="utf-8"`` then fails on the first non-ASCII character it writes or reads."""
    real_open = io.open

    def locale_open(file, mode="r", buffering=-1, encoding=None, *args, **kwargs):
        if "b" not in mode and encoding in (None, "locale"):
            encoding = "ascii"
        return real_open(file, mode, buffering, encoding, *args, **kwargs)

    monkeypatch.setattr(io, "open", locale_open)


def stored_company(data_dir: Path, ref: str):
    from valor.cli import build_context
    from valor.config import load_config

    ctx = build_context(load_config({"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"}))
    try:
        return ctx.store.company(ref)
    finally:
        ctx.store.close()
