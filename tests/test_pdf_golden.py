"""The whole path, note to checked PDF, on the frozen real data of four companies: Apple with two peers,
Coca-Cola, Walmart and Micron (a cyclical, with losses). No table of any of them is cut across pages."""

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
from valor.pdfreport import needs_landscape
from valor.printlook import FLOWING
from valor.report import table_base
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
def printed(request, tmp_path_factory):
    ticker, peers = SCENARIOS[request.param]
    root = tmp_path_factory.mktemp(request.param)
    run = build(root, ticker, peers)
    tables = json.loads(run.read_text(encoding="utf-8"))["tables"]
    order = list(tables)
    summary = "summary_figures"
    body = "\n\n".join(f"### {name}\n\n{{{{valor-table:{name}}}}}" for name in order if name != summary)
    note = root / "notes" / f"{ticker} 2026-10-22.md"
    note.write_text(f"# {ticker}\n\n## Resumen\n\n{{{{valor-table:{summary}}}}}\n\n## Informe\n\n{body}\n",
                    encoding="utf-8")
    env = {"VALOR_DATA_DIR": str(root / "none"), "VALOR_OFFLINE": "1"}
    for command in ("render-note", "check-note", "render-pdf"):
        assert main([command, str(note), str(run)], env=env) == 0, command
    pdf = note.with_suffix(".pdf")
    assert main(["check-pdf", str(pdf), str(run)], env=env) == 0
    return {"order": order, "tables": tables, "pdf": pdf, "check": json.loads(
        pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))}


def test_the_checked_report_of_each_company_passes_check_pdf(printed):
    check = printed["check"]
    assert check["ok"] is True and check["findings"] == [] and check["fonts_embedded"] is True


def test_every_table_of_the_run_is_in_the_pdf_and_only_a_long_list_runs_on(printed):
    tables = printed["check"]["tables"]
    assert list(tables) and set(tables) == set(printed["order"])
    assert all(start == end for name, (start, end) in tables.items() if table_base(name) not in FLOWING)


def test_the_summary_is_the_first_page_and_every_wide_table_is_on_a_landscape_page(printed):
    check = printed["check"]
    assert check["summary_pages"] == [1, 1] and check["report_start"] == 2
    assert check["landscape_pages"] and check["pages"] <= 60
    wide = [name for name, block in printed["tables"].items() if needs_landscape(block)]
    assert wide and all(check["tables"][name][0] in check["landscape_pages"] for name in wide)
