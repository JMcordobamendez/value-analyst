"""Golden tests on the numbers a reader sees: the metric series, Graham's criteria, the peer
table in euros and the report tables, for Apple, Coca-Cola and Walmart (frozen SEC data and the
frozen ECB series of tests/golden/quotes).

Every expected figure is a printed cell of tests/golden_tables.py (re-read in the 10-K by
tools/verify_golden_sources.py), a quotient of them done by hand, or the plain average of the
ECB's daily rates read straight from the CSV, never taken from the engine. The share price of
Apple (200 USD) is an input, given by hand.
"""

import contextlib
import csv
import io
import json
import shutil
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import GOLDEN, M, golden_cache
from golden_tables import (
    APPLE,
    APPLE_DEBT,
    APPLE_EPS,
    APPLE_EPS_RECENT,
    APPLE_FY2025,
    COCA_COLA,
    COCA_COLA_DEBT,
    INTERIM,
    KO_FY2025,
    WALMART_FY2026,
)

import valor.quote as market
from valor.cli import main
from valor.fx import parse_ecb
from valor.report import table_base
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
CLOCK = datetime(2026, 10, 21, 10, 0, 0, tzinfo=UTC)
# a different instant and a different time of day: nothing a report prints may depend on it
OTHER_CLOCK = datetime(2026, 10, 21, 15, 42, 7, 123456, tzinfo=UTC)
# the comparison is three pages since the normalised FCF and its yields carry the long list of the assumed
# zeros by name (Task 14); with the reasons in plain Spanish the growth table fits one
TABLE_NAMES = ["summary_figures", "accounts_is", "accounts_bs", "accounts_cf", "restatements",
               "metrics_returns", "metrics_cash", "metrics_solidity", "metrics_growth",
               "metrics_per_share", "metrics_stability", "market_1", "market_2", "latest_quarter",
               "latest_ytd", "latest_ltm", "latest_balance", "latest_market", "graham", "compare_1",
               "compare_2", "compare_3", "fcf_bridge"]


def run_cli(data_dir, *argv) -> dict:
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv), env={"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"})
    assert code == 0, out.getvalue()
    return json.loads(out.getvalue())


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """The three companies fetched into one data directory, the dollar series, a price given by
    hand for Apple, and every answer the tests read (built once for the module)."""
    tmp_path = tmp_path_factory.mktemp("peers")

    def no_network(*args, **kwargs):
        raise AssertionError("the golden peers test touched the network")

    patch = pytest.MonkeyPatch()
    patch.setattr(market, "now", lambda: CLOCK)
    patch.setattr(socket, "socket", no_network)
    patch.setattr(socket, "create_connection", no_network)
    try:
        for ticker in PEERS:
            shutil.rmtree(tmp_path / "cache", ignore_errors=True)  # each index names only its ticker
            shutil.copytree(golden_cache(ticker), tmp_path / "cache")
            run_cli(tmp_path, "fetch", ticker, "--years", "12")
        store = Store(tmp_path / "valor.sqlite")
        try:
            store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-21")
        finally:
            store.close()  # an open handle would hold SQLite's lock until the end of the session
        got: dict = {"compare": run_cli(tmp_path, "compare", "AAPL", "KO", "WMT")}
        for ticker in PEERS:
            got[f"metrics_{ticker}"] = run_cli(tmp_path, "metrics", ticker, "--years", "5")
        # a price given by hand needs its source (`valor quote` refuses it otherwise)
        run_cli(tmp_path, "quote", "AAPL", "--price", str(PRICE), "--date", "2026-10-20",
                "--currency", "USD", "--source", "Google Finance")
        got["graham"] = run_cli(tmp_path, "graham", "AAPL")
        got["tables"] = run_cli(tmp_path, "report-tables", "AAPL", "--peers", "KO", "WMT")
        got["tables_WMT"] = run_cli(tmp_path, "report-tables", "WMT")
        patch.setattr(market, "now", lambda: OTHER_CLOCK)
        got["tables_again"] = run_cli(tmp_path, "report-tables", "AAPL", "--peers", "KO", "WMT")
    finally:
        patch.undo()
    return got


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


def note_number(text: str) -> str | None:
    """The footnote number at the end of a printed cell (`… ✓ [3]`), if it has one."""
    return text[text.rindex("[") + 1:-1] if text.endswith("]") and " [" in text else None


def note_text(table: str, label: str, column: str) -> str | None:
    """The footnote a cell points to, or ``None`` when the cell has no note."""
    number = note_number(cell(table, label, column))
    if number is None:
        return None
    return next(line.split("] ", 1)[1] for line in table.splitlines()
                if line.startswith(f"- [{number}] "))


def footnote_of(table: str, label: str, column: str) -> str:
    """The text of the footnote an empty cell (`— [n]`) points to."""
    assert cell(table, label, column).startswith("— ["), cell(table, label, column)
    return note_text(table, label, column)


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
    # Coca-Cola's interest expense is in no golden cell (the verifier does not read it), so the
    # quotient cannot be done by hand here: EBIT is a printed cell (13,762) and the interest
    # expense comes from the stored company facts. The band is the 8.32 first seen, kept as a
    # guard against a gross error, not as a derivation.
    cover = D(row(out, "interest_cover", 1)["value"])
    assert D("8.0") < cover < D("8.7")
    assert D(1500) < EBIT["KO"] / cover < D(1800)  # an interest expense of about 1.65 billion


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
    # The balance holds finance leases (1,024 M at the end of 2023) and the principal is not tagged:
    # the zero is a judgement with its note, not a plain official check (decisions/0006).
    assert D(simple["value"]) == (cfo + capex) * M == 99_584 * M and simple["mark"] == "✓J"
    assert "lease_principal_not_tagged" in simple["notes"]
    headline = series(out, "cash", "fcf", 2023)
    assert headline["mark"] == "✓EJ" and "lease_principal_not_tagged" in headline["notes"]
    assert series(out, "cash", "fcf_before_leases", 2023)["mark"] == "✓E"  # charges no principal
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
        # The marks come from how the filing is read, not from a printed number: N, one input is
        # not re-reported by the latest presentation of 2022 (flag not_in_latest_presentation);
        # J, 2023's long-term debt is tagged with the concept that holds the finance leases inside
        # (flag judgement). The values above are the hand sums.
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
    assets = D(APPLE_FY2025["total_current_assets"][2025])  # 147,957
    liabilities = D(APPLE_FY2025["total_current_liabilities"][2025])  # 165,631
    long_term_debt = D(APPLE_FY2025["lt_debt"][2025])  # 78,328
    assert q4(liquidity["figures"]["current_ratio"]) == (assets / liabilities).quantize(
        D("0.0001")) == D("0.8933")
    assert D(liquidity["figures"]["net_current_assets"]["value"]) == (assets - liabilities) * M
    assert D(liquidity["figures"]["long_term_debt"]["value"]) == long_term_debt * M == 78_328 * M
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
    # P/B fails when it is above 1.5 and the product PER x P/B is above 22.5. With a PER of 30.5 the
    # product is above 22.5 as soon as P/B is above 22.5 / 30.5033 = 0.7376 (and a P/B at or below
    # 1.5 cannot hold with that PER); Apple's equity (a few tens of billions, 62,146 M in 2023)
    # against a market value of trillions makes it far above that. The book value per share comes
    # from the cover-page share count, which the verifier does not read, so it is a bound, not a value.
    per3 = PRICE / (sum(eps) / 3)
    assert by_id["price_book"]["verdict"] == "fail"
    assert D(by_id["price_book"]["figures"]["price_book"]["value"]) > D("22.5") / per3


def test_the_report_tables_are_nineteen_anchored_blocks_and_the_same_every_time(built):
    got, again = built["tables"], built["tables_again"]
    assert got == again
    # the second answer was built under another clock: a date or time stamp would differ
    # the eighteen of every report plus `restatements`, then what the engine does not know (in parts)
    # and the sources a note may cite
    run_only = ("unknowns", "sources", "identity")
    assert [n for n in got["order"] if table_base(n) not in run_only] == TABLE_NAMES
    assert got["order"][1] == "identity"  # the Ficha's table (Plan 5), after the summary
    assert got["order"][-1] == "sources" and "unknowns" in {table_base(n) for n in got["order"]}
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
        assert cell(tables["accounts_is"], "Ingresos", str(year)) == f"{es(APPLE['revenue'][year])} ✓"
    assert cell(tables["accounts_is"], "Ingresos", "2025") == f"{es(APPLE_FY2025['revenue'][2025])} ✓"
    margin = tables["metrics_returns"]
    assert cell(margin, "Margen neto", "2023") == (
        f"{es(D(APPLE['net_profit'][2023]) / D(APPLE['revenue'][2023]) * 100)} % ✓")
    assert cell(margin, "Margen neto", "2025") == (
        f"{es(PROFIT['AAPL'] / REVENUE['AAPL'] * 100)} % ✓")
    # last twelve months to 2026-06-27 = the FY2025 annual + the 9 months of FY2026 - the same 9
    # months a year earlier (the 10-Q's 9M and 9M prior columns); capex is a magnitude
    nine = INTERIM[("AAPL", "2026-06-27")]

    def ltm(line):
        return (D(APPLE_FY2025[line][2025]) + D(nine[line]["9M"]) - D(nine[line]["9M prior"]))

    assert ltm("revenue") == 466_823 and ltm("capex_ppe") == -10_041
    ltm_cells = (("Ventas", ltm("revenue")), ("Beneficio bruto", ltm("gross_profit")),
                 ("EBIT", ltm("ebit")), ("Beneficio atribuible", ltm("net_profit_attrib")),
                 ("Caja operativa", ltm("cfo")), ("Capex", -ltm("capex_ppe")),
                 ("FCF antes de la separación", ltm("cfo") + ltm("capex_ppe")))
    for label, millions in ltm_cells:
        assert cell(tables["latest_ltm"], label, "LTM").split(" [")[0] == f"{es(millions)} ✓", label
        # only the two cells that use the capex of intangibles carry a note: a zero under a mark
        expected = ("tratada como 0: Inversión en intangibles (últimos doce meses)"
                    if label in ("Capex", "FCF antes de la separación") else None)
        assert note_text(tables["latest_ltm"], label, "LTM") == expected, label
    market_text = "\n".join(t for n, t in tables.items() if table_base(n) == "market")
    assert cell(market_text, "PER (BPA 2025)", "Valor") == (
        f"{es(PRICE / D(APPLE_EPS_RECENT[2025]))}x Q")
    summary = tables["summary_figures"]
    assert footnote_of(summary, "Cobertura de intereses", "Valor") == (
        "falta «Gasto por intereses de la deuda financiera» de 2025: el informe no trae esta línea; no se "
        "usa Cobertura de intereses (sobre intereses pagados) porque falta «Intereses pagados» de 2025: el "
        "informe no trae esta línea")
    assert "- Precio: 200,00 USD, cotización del 2026-10-20; precio dado a mano, sin contrastar" in (
        summary.splitlines())
    assert tables["graham"].count("| Cumple (cubierto) |") == 2
    assert "| Desconocido |" in tables["graham"]


def test_the_report_comparison_shows_the_euro_figures_of_the_hand_calculation(built):
    tables = built["tables"]["tables"]

    def part(label):  # the comparison comes in parts, each with its own footnotes
        return next(b for n, b in tables.items() if n.startswith("compare") and f"| {label} |" in b)

    for ticker in PEERS:
        assert cell(part("Ventas"), "Ventas", HEADERS[ticker]) == (
            f"{es(REVENUE[ticker] / mean_rate(ticker))} Q"), ticker
        margin = f"{es(GROSS[ticker] / REVENUE[ticker] * 100)} % ✓"
        shown = cell(part("Margen bruto"), "Margen bruto", HEADERS[ticker])
        if ticker == "WMT":  # Walmart prints no gross profit: the engine computed it
            assert shown.startswith(margin + " ["), ticker
            assert note_text(part("Margen bruto"), "Margen bruto", HEADERS[ticker]) == (
                "usa una cifra calculada por identidad contable")
        else:
            assert shown == margin, ticker
    assert footnote_of(part("PER"), "PER", HEADERS["KO"]) == (
        "falta «Precio»: sin cotización guardada: falta apuntar el precio")


def closing_rate(day: date) -> tuple[date, Decimal]:
    """The last ECB day on or before the balance sheet date and its rate, read from the CSV."""
    with ECB.open(newline="") as handle:
        rates = {date.fromisoformat(r["TIME_PERIOD"]): D(r["OBS_VALUE"])
                 for r in csv.DictReader(handle) if r["OBS_VALUE"]}
    found = max(d for d in rates if d <= day)
    return found, rates[found]


def test_net_debt_is_converted_at_the_closing_rate_and_free_cash_flow_at_the_average(built):
    out = built["compare"]
    # the last fiscal year of each company, as the metrics series key it
    last = {"AAPL": 2025, "KO": 2025, "WMT": 2026}
    # The dollar net debt and free cash flow are the engine's own series (no golden cell holds the
    # cash, the securities and the lease lines of the last year): what is checked by hand is the
    # conversion, a stock at the rate of the balance sheet date and a flow at the year's mean.
    for index, ticker in enumerate(PEERS):
        stored = built[f"metrics_{ticker}"]["series"]
        year = last[ticker]
        net_debt = row(out, "net_debt", index)
        if net_debt["value"] is None:  # Coca-Cola: its marketable securities are ambiguous
            assert ticker == "KO" and "ambiguous_concept" in net_debt["reason"]
        else:
            balance_day = SPANS[ticker][1]
            usd = D(series({"series": stored}, "solidity", "net_debt", year)["value"])
            rate_day, rate = closing_rate(balance_day)  # Saturday 27-09-2025: the Friday's rate
            assert abs(D(net_debt["value"]) - usd / rate) < 1, ticker
            assert net_debt["notes"][-1] == f"fx:USD:closing {rate_day}", ticker
        fcf = row(out, "fcf_normalised", index)
        usd = D(series({"series": stored}, "cash", "fcf_normalised", year)["value"])
        assert abs(D(fcf["value"]) - usd / mean_rate(ticker)) < 1, ticker
    # the simple free cash flow is cash from operations less capex less the lease principal paid:
    # Apple's and Coca-Cola's leases are not tagged, so for them it is the printed cells alone
    for ticker, base, year in (("AAPL", APPLE_FY2025, 2025), ("KO", KO_FY2025, 2025)):
        simple = series({"series": built[f"metrics_{ticker}"]["series"]}, "cash", "fcf_simple", year)
        assert D(simple["value"]) == (D(base["cfo"][year]) + D(base["capex_ppe"][year])) * M, ticker
    # Walmart tags the principal of its finance leases (about 0.9 billion, in a note no golden cell
    # holds): the simple figure is below cash from operations less capex by that amount
    simple = series({"series": built["metrics_WMT"]["series"]}, "cash", "fcf_simple", 2026)
    before_leases = (D(WALMART_FY2026["cfo"][2026]) + D(WALMART_FY2026["capex_ppe"][2026])) * M
    assert "lease_principal_paid@2026" in simple["inputs"]
    assert before_leases - 2_000 * M < D(simple["value"]) < before_leases


def test_walmarts_gross_profit_of_the_interim_tables_is_the_derived_line_and_says_it_is_computed(built):
    """Walmart prints no gross profit: the cells of the quarter and the year to date ARE the figure
    the engine computed, while what rests on them (change, margin) only uses it."""
    tables = built["tables_WMT"]["tables"]
    for name in ("latest_quarter", "latest_ytd"):
        table = tables[name]
        header = [c.strip() for c in table.splitlines()[3].strip("|").split("|")]
        for column in header[1:3]:  # the current and the prior period
            assert note_text(table, "Beneficio bruto", column) == (
                "calculada por identidad contable"), (name, column)
        assert note_text(table, "Beneficio bruto", header[3]) == (
            "usa una cifra calculada por identidad contable"), name
        assert note_text(table, "Margen bruto", header[1]) == (
            "usa una cifra calculada por identidad contable"), name


def test_no_line_of_the_tables_of_the_frozen_companies_carries_a_raw_engine_code(built):
    from valor.reasons import RAW_CODE

    raw = []
    for answer in (built["tables"], built["tables_WMT"]):
        for name, text in answer["tables"].items():
            for line in text.splitlines():
                if line.startswith("<!--"):
                    continue  # the anchors of the tables are names, not prose
                if table_base(name) == "unknowns" and line.startswith("| "):
                    line = line.rsplit("|", 2)[0]  # its last cell, «Código», is the engine code on purpose
                raw += [(name, found[0], line[:100]) for found in [RAW_CODE.search(line)] if found]
    assert not raw, raw
