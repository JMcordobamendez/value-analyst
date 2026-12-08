"""``valor compare`` on the two frozen real companies: Apple (September year end) against Coca-Cola
(December), offline, with the daily ECB series of the golden captures and two stored quotes.

The expected figures are worked from the numbers of the frozen filings (written here as literals)
and from the ECB file read with the csv module, never from the table the engine prints."""

import contextlib
import csv
import io
import json
import shutil
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import GOLDEN, golden_cache

import valor.quote as market
from valor.cli import main
from valor.compare import AMOUNTS, RATIOS
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

D = Decimal
APPLE, COCA_COLA = "sec:0000320193", "sec:0000021344"
ECB = GOLDEN / "quotes" / "USD-ecb.csv"
PRICE_DATE = date(2026, 10, 20)
AMBIGUOUS = "ambiguous_concept:us-gaap:MarketableSecurities"


def ecb_rates():
    """{date: USD per euro} straight from the captured CSV."""
    with ECB.open(newline="") as handle:
        return {date.fromisoformat(r["TIME_PERIOD"]): D(r["OBS_VALUE"]) for r in csv.DictReader(handle)}


def average(start, end):
    days = [rate for day, rate in ecb_rates().items() if start <= day <= end]
    return sum(days, D(0)) / len(days)


def closing(day):
    return ecb_rates()[day]


def run_cli(data_dir, *argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = main(list(argv), env={"VALOR_DATA_DIR": str(data_dir), "VALOR_OFFLINE": "1"})
    assert code == 0, out.getvalue()
    return json.loads(out.getvalue())


@pytest.fixture(scope="module")
def table(tmp_path_factory):
    """Apple fetched, then Coca-Cola (their company_tickers files collide, so one cache at a
    time), the dollar series, one agreed quote each, and the answer of ``valor compare AAPL KO``
    (built once for the module: two real fetches are slow)."""
    tmp_path = tmp_path_factory.mktemp("compare")
    shutil.copytree(golden_cache("AAPL"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "AAPL", "--years", "12")
    shutil.rmtree(tmp_path / "cache")
    shutil.copytree(golden_cache("KO"), tmp_path / "cache")
    run_cli(tmp_path, "fetch", "KO", "--years", "12")
    store = Store(tmp_path / "valor.sqlite")
    store.replace_fx("USD", parse_ecb(ECB.read_bytes()), "2026-10-22")
    for company_id, price in ((APPLE, "250"), (COCA_COLA, "70")):
        store.add_quote(QuoteRow(company_id, "2026-10-22T09:00:00", "agreed", D(price), "USD",
                                 PRICE_DATE.isoformat(), None, {"reason": None}))
    store.close()

    def no_network(*args, **kwargs):
        raise AssertionError("valor compare touched the network")

    patch = pytest.MonkeyPatch()
    patch.setattr(market, "now", lambda: datetime(2026, 10, 22, 10, 0, tzinfo=UTC))
    patch.setattr(socket, "socket", no_network)
    patch.setattr(socket, "create_connection", no_network)
    try:
        out = run_cli(tmp_path, "compare", "AAPL", "KO")
        metrics = {ref: run_cli(tmp_path, "metrics", ref) for ref in ("AAPL", "KO")}
    finally:
        patch.undo()
    return out, {row["id"]: row for row in out["rows"]}, metrics


def raw(rows, key, column):
    return rows[key]["values"][column]


def cell(rows, key, column):
    """The printed cell with its value read back as a number (the answer is JSON text)."""
    found = dict(raw(rows, key, column))
    if found["value"] is not None:
        found["value"] = D(found["value"])
    return found


def test_the_headers_show_each_company_at_its_own_period_end_with_its_coverage(table):
    out, _, _ = table
    apple, coca = out["companies"]
    assert (apple["name"], apple["ticker"], apple["currency"]) == ("Apple Inc.", "AAPL", "USD")
    assert (apple["last_fiscal_year"], apple["period_end"]) == (2025, "2025-09-27")
    assert (coca["name"], coca["ticker"]) == ("COCA COLA CO", "KO")
    assert (coca["last_fiscal_year"], coca["period_end"]) == (2025, "2025-12-31")
    for header in (apple, coca):
        assert (header["first_year"], header["years_with_data"]) == (2017, 9)
        assert header["quote"] == {"status": "agreed", "price_date": "2026-10-20"}
        assert header["lines_with_value"] > 40
    assert out["currency"] == "EUR" and out["not_covered"] == []
    assert [r["id"] for r in out["rows"]] == [k for k, _ in AMOUNTS] + [r[0] for r in RATIOS]


def test_apple_revenue_is_converted_at_the_average_of_its_own_fiscal_year(table):
    _, rows, _ = table
    revenue = cell(rows, "revenue", 0)
    rate = average(date(2024, 9, 29), date(2025, 9, 27))  # 52 weeks to the last Saturday of September
    assert D(416_161_000_000) / rate == revenue["value"]
    assert revenue["mark"] == "Q"
    assert revenue["notes"] == ["fx:USD:average 2024-09-29..2025-09-27"]
    ebit = cell(rows, "ebit", 0)
    assert D(133_050_000_000) / rate == ebit["value"]


def test_coca_cola_revenue_is_converted_at_the_average_of_the_calendar_year(table):
    _, rows, _ = table
    revenue = cell(rows, "revenue", 1)
    assert D(47_941_000_000) / average(date(2025, 1, 1), date(2025, 12, 31)) == revenue["value"]
    assert revenue["notes"] == ["fx:USD:average 2025-01-01..2025-12-31"]
    assert cell(rows, "net_profit_attrib", 1)["value"] == (
        D(13_107_000_000) / average(date(2025, 1, 1), date(2025, 12, 31)))


def test_apple_net_debt_is_converted_at_the_close_of_its_balance_sheet_day(table):
    """Debt 20,329 + 78,328 less cash 35,934 and current securities 18,763 (millions of dollars),
    at the rate of Friday 26 September 2025: the last one published before Saturday the 27th."""
    _, rows, _ = table
    net_debt = cell(rows, "net_debt", 0)
    assert D(43_960_000_000) / closing(date(2025, 9, 26)) == net_debt["value"]
    assert net_debt["notes"][-1] == "fx:USD:closing 2025-09-26"


def test_the_market_amounts_are_converted_at_the_close_of_the_price_date(table):
    _, rows, _ = table
    rate = closing(PRICE_DATE)
    apple, coca = cell(rows, "market_cap", 0), cell(rows, "market_cap", 1)
    assert D(250) * D(14_594_180_000) / rate == apple["value"]  # the share count of the 10-Q cover
    assert D(70) * D(4_302_482_418) / rate == coca["value"]
    assert apple["notes"] == coca["notes"] == ["fx:USD:closing 2026-10-20"]
    assert apple["mark"] == "Q"
    # Apple's enterprise value is the cap plus debt (98,657) less cash and current securities
    # (54,697), minorities and temporary equity being absent: 44,0 thousand million of net debt
    assert (D(250) * D(14_594_180_000) + D(43_960_000_000)) / rate == (
        cell(rows, "adjusted_ev", 0)["value"])


def test_coca_cola_has_nine_named_gaps_while_the_rest_of_its_column_carries_values(table):
    _, rows, _ = table
    gaps = ["net_debt", "adjusted_ev", "roic", "roic_avg_last5", "net_debt_ebit", "ev_ebit",
            "fcf_normalised_yield_adjusted", "fcf_normalised_yield_adjusted_with_leases",
            "fcf_normalised_yield_conservative"]
    for key in gaps:
        found = cell(rows, key, 1)
        assert found["value"] is None and AMBIGUOUS in found["reason"], key
    held = [key for key in rows if key not in gaps]
    assert set(held) == {"revenue", "ebit", "net_profit_attrib", "fcf_normalised", "market_cap",
                         "roce",
                         "gross_margin", "ebit_margin", "net_margin", "revenue_cagr5",
                         "interest_cover", "current_ratio", "cash_conversion", "per",
                         "price_book"}
    for key in held:
        assert cell(rows, key, 1)["value"] is not None, key


def test_the_margins_are_the_ratios_of_the_filing_figures_and_are_not_converted(table):
    _, rows, _ = table
    six = lambda value: value.quantize(D("0.000001"))  # noqa: E731
    assert six(cell(rows, "gross_margin", 0)["value"]) == six(D(195_201) / D(416_161))
    assert six(cell(rows, "ebit_margin", 0)["value"]) == six(D(133_050) / D(416_161))
    assert six(cell(rows, "gross_margin", 1)["value"]) == six(D(29_544) / D(47_941))
    assert six(cell(rows, "ebit_margin", 1)["value"]) == six(D(13_762) / D(47_941))
    assert six(cell(rows, "net_margin", 1)["value"]) == six(D(13_107) / D(47_941))


def test_apple_does_not_tag_its_interest_expense_so_the_cover_is_a_gap_not_a_zero(table):
    _, rows, _ = table
    found = cell(rows, "interest_cover", 0)
    assert found["value"] is None
    assert found["reason"] == "missing_input:interest_expense_debt@2025(not_tagged)"
    assert cell(rows, "interest_cover", 1)["value"] is not None  # Coca-Cola does tag it


METRIC_PATHS = {
    "roic": ("series", "returns", "roic", "2025"), "roce": ("series", "returns", "roce", "2025"),
    "roic_avg_last5": ("averages", "roic", "last5"),
    "gross_margin": ("series", "returns", "gross_margin", "2025"),
    "ebit_margin": ("series", "returns", "ebit_margin", "2025"),
    "net_margin": ("series", "returns", "net_margin", "2025"),
    "revenue_cagr5": ("series", "growth", "revenue_cagr5", "2025"),
    "net_debt_ebit": ("series", "solidity", "net_debt_ebit", "2025"),
    "interest_cover": ("series", "solidity", "interest_cover", "2025"),
    "current_ratio": ("series", "solidity", "current_ratio", "2025"),
    "cash_conversion": ("series", "cash", "cash_conversion", "2025"),
    "per": ("market", "ratios", "per"), "ev_ebit": ("market", "ratios", "ev_ebit"),
    "price_book": ("market", "ratios", "price_book"),
    "fcf_normalised_yield_adjusted": ("market", "yields", "fcf_normalised_yield_adjusted"),
    "fcf_normalised_yield_adjusted_with_leases": (
        "market", "yields", "fcf_normalised_yield_adjusted_with_leases"),
    "fcf_normalised_yield_conservative": ("market", "yields", "fcf_normalised_yield_conservative")}


def test_every_ratio_of_the_table_is_the_cell_valor_metrics_prints_for_that_company(table):
    _, rows, metrics = table
    assert set(METRIC_PATHS) == {r[0] for r in RATIOS}
    for column, ref in enumerate(("AAPL", "KO")):
        for key, path in METRIC_PATHS.items():
            expected = metrics[ref]
            for step in path:
                expected = expected[step]
            assert raw(rows, key, column) == expected, (ref, key)


def test_the_normalised_fcf_of_the_year_is_the_figure_valor_metrics_prints_at_the_average_rate(table):
    _, rows, metrics = table
    apple = D(metrics["AAPL"]["series"]["cash"]["fcf_normalised"]["2025"]["value"])
    coca = D(metrics["KO"]["series"]["cash"]["fcf_normalised"]["2025"]["value"])
    assert apple / average(date(2024, 9, 29), date(2025, 9, 27)) == cell(rows, "fcf_normalised", 0)["value"]
    assert coca / average(date(2025, 1, 1), date(2025, 12, 31)) == cell(rows, "fcf_normalised", 1)["value"]
