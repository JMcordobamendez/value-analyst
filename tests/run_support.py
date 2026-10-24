"""Apple, fetched once from the frozen cache with a stored quote, and its run file: the world the
note commands (render, check, PDF) are tried in. Offline, at a fixed date, no network."""

from __future__ import annotations

import json
import shutil
import socket
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

APPLE = "sec:0000320193"
NOW = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
PRICE_DATE = date(2026, 10, 20)
NOTE_NAME = "Apple (AAPL) 2026-10-22"


@dataclass(frozen=True)
class World:
    data_dir: Path
    run_path: Path
    answer: dict  # what `valor report-tables` printed
    run: dict  # what it wrote to the run file

    def copy_to(self, folder: Path) -> Path:
        """The run file in another folder, to be changed there; returns its path."""
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / self.run_path.name
        shutil.copy(self.run_path, target)
        return target


def build_world(root: Path) -> World:
    shutil.copytree(golden_cache("AAPL"), root / "cache")
    run_cli(root, "fetch", "AAPL", "--years", "12")
    store = Store(root / "valor.sqlite")
    store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    store.add_quote(QuoteRow(APPLE, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD",
                             PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    run_path = root / "notes" / f"{NOTE_NAME}.json"
    answer = report_tables(root, "--run", str(run_path))
    return World(root, run_path, answer, json.loads(run_path.read_text(encoding="utf-8")))


def report_tables(data_dir: Path, *args: str) -> dict:
    """``valor report-tables AAPL --years 10`` plus ``args``, at the fixed date and offline."""
    def no_network(*a, **k):
        raise AssertionError("a note command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: NOW)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        return run_cli(data_dir, "report-tables", "AAPL", "--years", "10", *args)
