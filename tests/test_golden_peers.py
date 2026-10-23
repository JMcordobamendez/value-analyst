"""Golden tests on the numbers a reader sees: the metric series, Graham's criteria, the peer
table in euros and the report tables, for Apple, Coca-Cola and Walmart (frozen SEC data and the
frozen ECB series of tests/golden/quotes).

Every expected figure is a printed cell of tests/golden_tables.py (re-read in the 10-K by
tools/verify_golden_sources.py), a quotient of them done by hand, or the plain average of the
ECB's daily rates read straight from the CSV, never taken from the engine. The share price of
Apple (200 USD) is an input, given by hand.
"""

import csv
import io
import shutil
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import GOLDEN, M, golden_cache, run_offline
from golden_tables import (
    APPLE,
    APPLE_DEBT,
    APPLE_EPS,
    APPLE_EPS_RECENT,
    APPLE_FY2025,
    COCA_COLA,
    COCA_COLA_DEBT,
    KO_FY2025,
    WALMART_FY2026,
)

import valor.quote as market
from valor.fx import parse_ecb
from valor.store import Store

D = Decimal
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
PRICE = D(200)
SPANS = {"AAPL": (date(2024, 9, 29), date(2025, 9, 27)),
         "KO": (date(2025, 1, 1), date(2025, 12, 31)),
         "WMT": (date(2025, 2, 1), date(2026, 1, 31))}
HEADERS = {"AAPL": "Apple Inc. (2025-09-27; 9 años)", "KO": "COCA COLA CO (2025-12-31; 9 años)",
           "WMT": "Walmart Inc. (2026-01-31; 10 años)"}
PEERS = ("AAPL", "KO", "WMT")
WORLD: dict = {}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 21, 10, 0, 0, tzinfo=UTC))


def world(capsys, tmp_path_factory):
    """Fetch the three companies into one data directory, once for the whole module."""
    if WORLD:
        return WORLD
    tmp_path = tmp_path_factory.mktemp("peers")
    built: dict = {}
    for ticker in PEERS:
        shutil.rmtree(tmp_path / "cache", ignore_errors=True)  # each index names only its ticker
        shutil.copytree(golden_cache(ticker), tmp_path / "cache")
        run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
    store = Store(tmp_path / "valor.sqlite")
    try:
        store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-21")
    finally:
        store.close()
    built["compare"] = run_offline(capsys, tmp_path, "compare", "AAPL", "KO", "WMT")
    for ticker in ("AAPL", "KO"):
        built[f"metrics_{ticker}"] = run_offline(capsys, tmp_path, "metrics", ticker, "--years", "5")
    run_offline(capsys, tmp_path, "quote", "AAPL", "--price", str(PRICE), "--date", "2026-10-20",
                "--currency", "USD", "--source", "Google Finance")
    built["graham"] = run_offline(capsys, tmp_path, "graham", "AAPL")
    built["tables"] = run_offline(capsys, tmp_path, "report-tables", "AAPL", "--peers", "KO", "WMT")
    built["tables_again"] = run_offline(capsys, tmp_path, "report-tables", "AAPL", "--peers", "KO",
                                        "WMT")
    WORLD.update(built)
    return WORLD


@pytest.fixture
def built(capsys, tmp_path_factory):
    return world(capsys, tmp_path_factory)


def mean_rate(ticker: str) -> Decimal:
    """The plain average of the ECB's daily USD per EUR rates over the fiscal year, read from the
    CSV by hand."""
    first, last = SPANS[ticker]
    rates = [D(r["OBS_VALUE"]) for r in csv.DictReader(io.StringIO(ECB.read_text()))
             if r["OBS_VALUE"] and first <= date.fromisoformat(r["TIME_PERIOD"]) <= last]
    return sum(rates, D(0)) / len(rates)


def row(out, line, index):
    return next(r for r in out["rows"] if r["id"] == line)["values"][index]


def series(out, section, name, year):
    return out["series"][section][name][str(year)]


def q4(figure) -> Decimal:
    return D(figure["value"]).quantize(D("0.0001"))


def es(number, places=1) -> str:
    """A figure the way the Spanish tables print it: dot for thousands, comma for decimals."""
    return f"{D(number):,.{places}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def cell(table: str, label: str, column: str) -> str:
    """The text of one cell of a Markdown table, by row label and column header."""
    lines = [line for line in table.splitlines() if line.startswith("|")]
    header = [c.strip() for c in lines[0].strip("|").split("|")]
    body = next(line for line in lines[2:] if line.startswith(f"| {label} |"))
    return [c.strip() for c in body.strip().strip("|").split("|")][header.index(column)]


def footnote_of(table: str, label: str, column: str) -> str:
    """The text of the footnote an empty cell (`— [n]`) points to."""
    text = cell(table, label, column)
    assert text.startswith("— [") and text.endswith("]"), text
    number = text[3:-1]
    return next(line.split("] ", 1)[1] for line in table.splitlines()
                if line.startswith(f"- [{number}] "))


# USD millions of the last fiscal year, from the 10-K tables
REVENUE = {"AAPL": D(APPLE_FY2025["revenue"][2025]), "KO": D(KO_FY2025["revenue"][2025]),
           "WMT": D(WALMART_FY2026["revenue"][2026])}
EBIT = {"AAPL": D(APPLE_FY2025["ebit"][2025]), "KO": D(KO_FY2025["ebit"][2025]),
        "WMT": D(WALMART_FY2026["ebit"][2026])}
PROFIT = {"AAPL": D(APPLE_FY2025["net_profit_attrib"][2025]),
          "KO": D(KO_FY2025["net_profit_attrib"][2025]),
          "WMT": D(WALMART_FY2026["net_profit_attrib"][2026])}
# Walmart prints no gross profit: it is revenue less cost of sales
GROSS = {"AAPL": D(APPLE_FY2025["gross_profit"][2025]), "KO": D(KO_FY2025["gross_profit"][2025]),
         "WMT": REVENUE["WMT"] - D(WALMART_FY2026["cost_of_sales"][2026])}


def test_the_peer_table_converts_each_flow_at_the_average_rate_of_that_companys_fiscal_year(built):
    out = built["compare"]
    for index, ticker in enumerate(PEERS):
        first, last = SPANS[ticker]
        for line, table in (("revenue", REVENUE), ("ebit", EBIT), ("net_profit_attrib", PROFIT)):
            got = row(out, line, index)
            assert abs(D(got["value"]) - table[ticker] * M / mean_rate(ticker)) < 1, (ticker, line)
            assert got["mark"] == "Q" and got["notes"] == [f"fx:USD:average {first}..{last}"], (
                ticker, line)
    assert [(c["ticker"], c["last_fiscal_year"], c["period_end"]) for c in out["companies"]] == [
        ("AAPL", 2025, "2025-09-27"), ("KO", 2025, "2025-12-31"), ("WMT", 2026, "2026-01-31")]
    assert out["not_covered"] == [] and out["currency"] == "EUR"


def test_the_ratios_of_the_peer_table_are_the_dollar_ones_not_converted(built):
    out = built["compare"]
    for index, ticker in enumerate(PEERS):
        for line, top in (("gross_margin", GROSS[ticker]), ("ebit_margin", EBIT[ticker]),
                          ("net_margin", PROFIT[ticker])):
            got = row(out, line, index)
            assert q4(got) == (top / REVENUE[ticker]).quantize(D("0.0001")), (ticker, line)
            assert got["mark"] == "✓", (ticker, line)


def test_without_a_stored_price_the_market_rows_are_empty_and_say_why(built):
    out = built["compare"]
    for line in ("market_cap", "adjusted_ev", "per", "price_book"):
        for index in range(3):
            got = row(out, line, index)
            assert got["value"] is None and got["mark"] == "—", (line, index)
            assert got["reason"] == "missing_input:price(quote_not_stored)", (line, index)


def test_a_figure_the_filer_stopped_tagging_is_empty_with_its_reason_not_zero(built):
    out = built["compare"]
    apple = row(out, "interest_cover", 0)
    assert apple["value"] is None and apple["mark"] == "—"
    assert apple["reason"] == "missing_input:interest_expense_debt@2025(not_tagged)"
    assert row(out, "interest_cover", 1)["mark"] == "✓"
    assert D(row(out, "interest_cover", 1)["value"]) > 8


def test_apple_metric_series_follow_from_the_printed_figures(built):
    out = built["metrics_AAPL"]
    revenue, cost = D(APPLE["revenue"][2023]), D(APPLE["cost_of_sales"][2023])
    profit = D(APPLE["net_profit"][2023])
    assert q4(series(out, "returns", "gross_margin", 2023)) == ((revenue - cost) / revenue).quantize(
        D("0.0001")) == D("0.4413")
    assert q4(series(out, "returns", "net_margin", 2023)) == (profit / revenue).quantize(
        D("0.0001")) == D("0.2531")
    average_equity = (D(APPLE["equity_attrib"][2023]) + D(APPLE["equity_attrib"][2022])) / 2
    assert q4(series(out, "returns", "roe", 2023)) == (profit / average_equity).quantize(
        D("0.0001")) == D("1.7195")
    cfo, capex = D(APPLE["cfo"][2023]), D(APPLE["capex_ppe"][2023])
    assert q4(series(out, "cash", "capex_revenue", 2023)) == (-capex / revenue).quantize(
        D("0.0001")) == D("0.0286")
    assert q4(series(out, "growth", "revenue_yoy", 2023)) == (
        revenue / D(APPLE["revenue"][2022]) - 1).quantize(D("0.0001")) == D("-0.0280")
    assert D(series(out, "cash", "accruals", 2023)["value"]) == (cfo - profit) * M == 13_548 * M
    simple = series(out, "cash", "fcf_simple", 2023)
    assert D(simple["value"]) == (cfo + capex) * M == 99_584 * M and simple["mark"] == "✓"
    assert q4(series(out, "growth", "revenue_cagr3", 2023)) == (
        (revenue / D(APPLE["revenue"][2020])) ** (D(1) / 3) - 1).quantize(D("0.0001")) == D("0.1177")
    debt = sum(D(APPLE_DEBT[name][2023]) for name in
               ("commercial_paper", "term_debt_current", "term_debt_noncurrent"))
    assert debt == 111_088
    assert D(series(out, "solidity", "financial_debt", 2023)["value"]) == debt * M
    assert q4(series(out, "growth", "eps_diluted_yoy", 2025)) == (
        D(APPLE_EPS_RECENT[2025]) / D(APPLE_EPS_RECENT[2024]) - 1).quantize(D("0.0001")) == D("0.2270")


def test_coca_cola_metric_series_follow_from_the_printed_figures(built):
    out = built["metrics_KO"]
    assert q4(series(out, "returns", "net_margin", 2023)) == (
        D(COCA_COLA["net_profit_attrib"][2023]) / D(COCA_COLA["revenue"][2023])).quantize(
        D("0.0001")) == D("0.2342")
    assert q4(series(out, "growth", "revenue_yoy", 2023)) == (
        D(COCA_COLA["revenue"][2023]) / D(COCA_COLA["revenue"][2022]) - 1).quantize(
        D("0.0001")) == D("0.0639")
    for year, mark in ((2022, "✓N"), (2023, "✓J")):
        debt = sum(D(COCA_COLA_DEBT[name][year]) for name in
                   ("loans_and_notes_payable", "current_maturities", "long_term_debt"))
        got = series(out, "solidity", "financial_debt", year)
        assert D(got["value"]) == debt * M, year
        assert got["mark"] == mark, year


def test_graham_on_apple_is_honest_about_a_short_history(built):
    out = built["graham"]
    by_id = {c["id"]: c for c in out["criteria"]}
    assert (out["passed"], out["covered"], out["failed"], out["unknown"], out["of"]) == (1, 2, 3, 1, 7)
    assert by_id["size"]["verdict"] == "pass"
    revenue_eur = D(by_id["size"]["figures"]["revenue_eur"]["value"])
    assert abs(revenue_eur - REVENUE["AAPL"] * M / mean_rate("AAPL")) < 1
    liquidity = by_id["liquidity"]
    assert liquidity["verdict"] == "fail"
    assert liquidity["why"] == "fails:current_ratio>=2,long_term_debt<=net_current_assets"
    assert q4(liquidity["figures"]["current_ratio"]) == (D(147_957) / D(165_631)).quantize(
        D("0.0001")) == D("0.8933")
    assert D(liquidity["figures"]["net_current_assets"]["value"]) == (147_957 - 165_631) * M
    assert D(liquidity["figures"]["long_term_debt"]["value"]) == 78_328 * M
    # "covered" is an unknown verdict whose figures hold in the years there are (never a bare yes)
    for name, why in (("earnings", "insufficient_history:9_of_10_years"),
                      ("dividends", "insufficient_history:9_of_20_years")):
        assert by_id[name]["verdict"] == "unknown", name
        assert by_id[name]["why"] == why, name
        assert by_id[name]["figures"]["holds_in_available_years"] is True, name
    assert by_id["earnings"]["years"] == list(range(2017, 2026))
    assert by_id["eps_growth"]["verdict"] == "unknown"
    assert by_id["eps_growth"]["why"] == "insufficient_history:9_of_12_years"
    eps = [D(APPLE_EPS[2023]), D(APPLE_EPS_RECENT[2024]), D(APPLE_EPS_RECENT[2025])]
    assert by_id["per"]["verdict"] == "fail"
    assert q4(by_id["per"]["figures"]["per3"]) == (PRICE / (sum(eps) / 3)).quantize(
        D("0.0001")) == D("30.5033")
    assert by_id["price_book"]["verdict"] == "fail"


def test_the_report_tables_are_seventeen_anchored_blocks_and_the_same_every_time(built):
    got, again = built["tables"], built["tables_again"]
    assert got["markdown"] == again["markdown"]
    assert "restatements" in got["order"] and len(got["order"]) == 17
    assert list(got["tables"]) == got["order"]
    at = -1
    for name in got["order"]:
        opening, closing = f"<!-- valor-table:{name} -->", f"<!-- /valor-table:{name} -->"
        assert got["markdown"].count(opening) == got["markdown"].count(closing) == 1, name
        assert at < got["markdown"].index(opening) < got["markdown"].index(closing), name
        at = got["markdown"].index(closing)
        assert got["tables"][name].startswith(opening) and got["tables"][name].rstrip().endswith(
            closing), name


def test_the_report_tables_print_the_hand_figures_the_way_a_spanish_reader_expects(built):
    tables = built["tables"]["tables"]
    for year in range(2019, 2024):
        assert cell(tables["accounts_is"], "Revenue", str(year)) == f"{es(APPLE['revenue'][year])} ✓"
    assert cell(tables["accounts_is"], "Revenue", "2025") == f"{es(APPLE_FY2025['revenue'][2025])} ✓"
    margin = tables["metrics_returns"]
    assert cell(margin, "Margen neto", "2023") == (
        f"{es(D(APPLE['net_profit'][2023]) / D(APPLE['revenue'][2023]) * 100)} % ✓")
    assert cell(margin, "Margen neto", "2025") == (
        f"{es(PROFIT['AAPL'] / REVENUE['AAPL'] * 100)} % ✓")
    for label, millions in (("Ventas", 466_823), ("Beneficio bruto", 227_123),
                            ("EBIT", 154_859), ("Beneficio atribuible", 128_930),
                            ("Caja operativa", 146_724), ("Capex", 10_041),
                            ("FCF antes de la separación", 136_683)):
        # Capex and the free cash flow carry a note (intangibles capex treated as 0): its number
        # follows the mark
        assert cell(tables["latest_ltm"], label, "LTM").split(" [")[0] == f"{es(millions)} ✓", label
    assert cell(tables["market"], "PER (BPA 2025)", "Valor") == (
        f"{es(PRICE / D(APPLE_EPS_RECENT[2025]))}x Q")
    summary = tables["summary_figures"]
    assert footnote_of(summary, "Cobertura de intereses", "Valor") == (
        "missing_input:interest_expense_debt@2025(not_tagged)")
    assert tables["graham"].count("| Cumple (cubierto) |") == 2
    assert "| Desconocido |" in tables["graham"]


def test_the_report_comparison_shows_the_euro_figures_of_the_hand_calculation(built):
    compare = built["tables"]["tables"]["compare"]
    for ticker in PEERS:
        assert cell(compare, "Ventas", HEADERS[ticker]) == (
            f"{es(REVENUE[ticker] / mean_rate(ticker))} Q"), ticker
        assert cell(compare, "Margen bruto", HEADERS[ticker]) == (
            f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"), ticker
    assert footnote_of(compare, "PER", HEADERS["KO"]) == "missing_input:price(quote_not_stored)"
