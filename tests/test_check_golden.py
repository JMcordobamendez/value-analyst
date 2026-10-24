"""``check-note`` on the notes the plan's own templates write for the four frozen companies (round 3,
N-6): a heading per table, ``### accounts_bs_1``, names a table of the run, and the digits of that name
are the run's, not a figure. Apple, Coca-Cola, Walmart and Micron, offline, at a fixed date."""

import json
import shutil
import socket
from datetime import UTC, datetime

import pytest
from golden_support import GOLDEN, golden_cache
from test_compare_golden import run_cli

import valor.quote as market
from valor.cli import main
from valor.fx import parse_ecb
from valor.notecheck import check_note
from valor.store import Store

CLOCK = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
SCENARIOS = {"aapl": ("AAPL", ("KO", "WMT")), "ko": ("KO", ()), "wmt": ("WMT", ()), "mu": ("MU", ())}


def build(root, ticker, peers):
    """Fetch the companies from the frozen cache, give the main one a price, write its run file."""
    def no_network(*args, **kwargs):
        raise AssertionError("a report command touched the network")

    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: CLOCK)
        patch.setattr(socket, "socket", no_network)
        patch.setattr(socket, "create_connection", no_network)
        for each in (ticker, *peers):
            shutil.rmtree(root / "cache", ignore_errors=True)  # each index names only its ticker
            shutil.copytree(golden_cache(each), root / "cache")
            run_cli(root, "fetch", each, "--years", "12")
        store = Store(root / "valor.sqlite")
        try:
            store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
        finally:
            store.close()
        run_cli(root, "quote", ticker, "--price", "100", "--date", "2026-10-20", "--currency", "USD",
                "--source", "Google Finance")
        run = root / "notes" / f"{ticker} 2026-10-22.json"
        run_cli(root, "report-tables", ticker, "--years", "10", *(["--peers", *peers] if peers else []),
                "--run", str(run))
    return run


@pytest.fixture(scope="module", params=sorted(SCENARIOS))
def company(request, tmp_path_factory):
    ticker, peers = SCENARIOS[request.param]
    root = tmp_path_factory.mktemp(request.param)
    return ticker, root, build(root, ticker, peers)


def head(ticker):
    return f"# {ticker}\n\n## Resumen\n\n{{{{valor-table:summary_figures}}}}\n\n## Informe\n\n"


def rendered(root, ticker, run, text):
    note = root / "notes" / f"{ticker} 2026-10-22.md"
    note.write_text(text, encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(root / "none")}) == 0
    return note.read_text(encoding="utf-8"), json.loads(run.read_text(encoding="utf-8"))


def test_a_heading_per_table_as_the_plan_writes_it_passes_check_note(company):
    ticker, root, run = company
    tables = json.loads(run.read_text(encoding="utf-8"))["tables"]
    body = "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in tables
                       if name != "summary_figures")
    text, held = rendered(root, ticker, run, f"{head(ticker)}{body}\n")
    result = check_note(text, held)
    assert [(f.code, f.token) for f in result.findings] == []
    paged = [name for name in tables if any(c.isdigit() for c in name)]
    if ticker != "AAPL":  # the companies whose tables come in parts, the case N-6 found
        assert paged


def test_a_name_with_digits_off_the_run_is_still_a_number(company):
    ticker, root, run = company
    text, held = rendered(root, ticker, run, f"{head(ticker)}### accounts_bs_9\n\nTexto.\n")
    assert [(f.code, f.token) for f in check_note(text, held).findings] == [("uncited_number", "9")]
