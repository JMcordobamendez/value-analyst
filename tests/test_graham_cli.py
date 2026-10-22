import json
import socket
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.quote as market
from valor.cli import main
from valor.model import Fact, Source, Status
from valor.store import Store

from factories import seed_acme


@pytest.fixture
def env(tmp_path):
    seed_acme(tmp_path / "data" / "cache")
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def store_rates(env, rate="1.2"):
    """A weekly USD series over ACME's fiscal 2021 (1 October 2020 to 30 September 2021)."""
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal(rate)) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")


def test_graham_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "graham", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_graham_reads_the_stored_figures_and_rates_without_the_network(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_rates(env)  # 120 M USD of revenue in 2021 are 100 M EUR at 1.2
    code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100")
    crit = {c["id"]: c for c in out["criteria"]}
    assert code == 0 and out["last_fiscal_year"] == 2021 and out["of"] == 7
    assert crit["size"]["verdict"] == "pass" and crit["size"]["figures"]["revenue_eur"]["mark"] == "Q"
    assert Decimal(crit["size"]["figures"]["revenue_eur"]["value"]) == Decimal(100_000_000)
    # the synthetic company has no cover share count, so its per-share figures are refused
    assert crit["per"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "per_share_refused:share_count_check:not_available"
    assert out["minimum_revenue_eur_millions"] == "100"


def test_the_default_minimum_is_two_thousand_million_and_the_edge_is_exact(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_rates(env)
    _, out = run(capsys, env, "graham", "ACME")
    assert out["minimum_revenue_eur_millions"] == "2000"
    assert out["criteria"][0]["verdict"] == "fail"
    _, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100.0001")
    assert out["criteria"][0]["verdict"] == "fail"


def test_without_stored_rates_the_size_is_unknown_and_says_so(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "graham", "ACME")
    assert out["criteria"][0]["verdict"] == "unknown"
    assert out["criteria"][0]["why"].startswith("fx_unavailable:USD@2020-10-01")


def test_the_minimum_must_be_a_number(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "lots")
    assert code == 1 and out["error"] == "usage"


def test_the_minimum_must_be_above_zero(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    for bad in ("0", "-5", "0.0"):
        code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", bad)
        assert code == 1 and out["error"] == "usage" and "above zero" in out["message"]


def quote_acme(capsys, env, price="10", currency="USD"):
    run(capsys, env, "quote", "ACME", "--price", price, "--date", "2026-10-20", "--currency",
        currency, "--source", "Google Finance")


def test_the_stored_quote_reaches_the_criteria(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    quote_acme(capsys, env)
    code, out = run(capsys, env, "graham", "ACME")
    assert code == 0 and Decimal(out["price"]["value"]) == 10 and out["price"]["mark"] == "Q"
    assert out["ticker"] == "ACME" and out["currency"] == "USD" and out["period_end"] == "2021-09-30"
    assert out["xbrl_lag"] is None and out["warnings"] == []
    # the price is there, but the share count check of the synthetic company is not ok
    assert out["criteria"][5]["why"] == "per_share_refused:share_count_check:not_available"


def test_a_quote_in_another_currency_is_converted_with_the_stored_rates(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    quote_acme(capsys, env, currency="GBP")
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    for currency, rate in (("USD", "1.2"), ("GBP", "0.8")):
        store.replace_fx(currency, [(date(2026, 10, 19), Decimal(rate)),
                                    (date(2026, 10, 20), Decimal(rate))], "2026-10-21")
    _, out = run(capsys, env, "graham", "ACME")
    assert Decimal(out["price"]["value"]) == 15  # 10 GBP are 12.5 EUR, which are 15 USD
    assert any(n.startswith("converted_GBP_to_USD") for n in out["price"]["notes"])


def test_only_the_xbrl_figures_are_read(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    other = Fact(company_id="sec:0000999999", line_item="revenue", fiscal_year=2021,
                 period_start="2020-10-01", period_end="2021-09-30", source=Source.PDF,
                 status=Status.OFFICIAL, value=Decimal(1), unit="USD", currency="USD",
                 document="pdf", concept="x")
    store.replace_facts("sec:0000999999", Source.PDF, [other])
    store_rates(env)
    code, out = run(capsys, env, "graham", "ACME", "--min-revenue-eur", "100")
    assert code == 0 and out["criteria"][0]["verdict"] == "pass"


def test_graham_reads_the_store_without_the_network(capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    quote_acme(capsys, env)

    def no_network(*args, **kwargs):
        raise AssertionError("valor graham touched the network")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    code, out = run(capsys, env, "graham", "ACME")
    assert code == 0 and out["of"] == 7


def test_a_company_without_annual_figures_reports_the_code_of_the_analysis(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store = Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")
    store.replace_facts("sec:0000999999", Source.SEC_XBRL, [])
    code, out = run(capsys, env, "graham", "ACME")
    assert code == 1 and out["error"] == "no_data"
