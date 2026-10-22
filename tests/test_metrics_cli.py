import json
import socket
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, run_offline, stored_facts

import valor.quote as market
from valor.calc import Grid
from valor.cli import main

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


def test_metrics_needs_a_fetched_company(capsys, env):
    code, out = run(capsys, env, "metrics", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_metrics_reads_the_stored_facts_and_the_stored_quote_without_the_network(
        capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "USD",
        "--source", "Google Finance")

    def no_network(*args, **kwargs):
        raise AssertionError("valor metrics touched the network")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    code, out = run(capsys, env, "metrics", "ACME", "--years", "2")
    assert code == 0 and out["fiscal_years"] == [2020, 2021]
    yoy = out["series"]["growth"]["revenue_yoy"]["2021"]
    assert Decimal(yoy["value"]).quantize(Decimal("0.000001")) == Decimal("0.090909")  # 120 / 110
    assert yoy["mark"] == "✓" and yoy["inputs"] == ["revenue@2020", "revenue@2021"]
    assert out["market"]["price"]["mark"] == "Q"
    cap = out["market"]["market_cap"]  # the synthetic company has no cover share count
    assert cap["value"] is None
    assert cap["reason"] == "missing_input:shares(cover_share_count_not_available)"
    assert out["series"]["returns"]["roe"]["2021"]["reason"].startswith("missing_input:")


def test_metrics_shows_the_failed_quote_the_last_fetch_left(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    run(capsys, env, "quote", "ACME")  # offline: the fetch fails and is stored all the same
    _, out = run(capsys, env, "metrics", "ACME")
    assert out["market"]["quote"]["status"] != "agreed"
    assert out["market"]["price"]["value"] is None
    assert out["market"]["price"]["reason"].startswith("quote_")


def test_metrics_takes_the_bounds_of_years_that_the_plan_1_fixed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    for years in ("0", "-1", "101"):  # `[-0:]` would be every year and `[1:]` would drop one
        code, out = run(capsys, env, "metrics", "ACME", "--years", years)
        assert code == 1 and out["error"] == "usage" and "from 1 to 100" in out["message"]


def test_the_judgement_window_options_are_checked(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "8")
    assert code == 1 and out["error"] == "usage" and "--lynch" in out["message"]
    code, out = run(capsys, env, "metrics", "ACME", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "--fcf-window" in out["message"]
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "6", "--lynch", "cyclical")
    assert code == 1 and out["error"] == "usage" and "at least 7" in out["message"]


def test_a_window_longer_than_the_history_is_a_gap_in_the_answer(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "7", "--lynch", "cyclical")
    judged = out["normalised_fcf"]["fcf"]["judgement"]
    assert code == 0 and judged["value"] is None
    assert judged["reason"] == "insufficient_history:fcf_window7"


def test_the_cost_of_capital_is_stated_and_can_be_changed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "metrics", "ACME")
    assert out["cost_of_capital"] == "0.08"
    _, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "0.09")
    assert out["cost_of_capital"] == "0.09"
    code, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "eight")
    assert code == 1 and out["error"] == "usage"


def test_coca_cola_net_debt_is_a_named_gap_until_the_override_and_then_the_stored_sum(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    run_offline(capsys, tmp_path, "quote", "KO", "--price", "60", "--date", "2026-05-01",
                "--currency", "USD", "--source", "Google Finance")
    out = run_offline(capsys, tmp_path, "metrics", "KO", "--years", "5")
    year = str(out["latest_balance"]["fiscal_year"])
    cause = "ambiguous_concept:us-gaap:MarketableSecurities"
    assert cause in out["series"]["solidity"]["liquid"][year]["reason"]
    assert out["market"]["ev"]["adjusted"]["value"] is None
    assert cause in out["market"]["ev"]["adjusted"]["reason"]
    run_offline(capsys, tmp_path, "override", "KO", "us-gaap:MarketableSecurities",
                "marketable_current", "--from", "2020-10-01", "--to", "2025-12-31",
                "--reason", "KO tags its current marketable securities with the generic concept")
    run_offline(capsys, tmp_path, "fetch", "KO", "--years", "12")
    out = run_offline(capsys, tmp_path, "metrics", "KO", "--years", "5")
    g = Grid(stored_facts(tmp_path, "sec:0000021344"))
    y = out["latest_balance"]["fiscal_year"]
    stored = (g.v("cash", y).value + g.v("marketable_current", y).value
              + g.opt("liquid_investments", y).value)
    debt = out["series"]["solidity"]["financial_debt"][str(y)]["value"]
    liquid = out["series"]["solidity"]["liquid"][str(y)]["value"]
    assert Decimal(liquid) == stored
    assert Decimal(out["series"]["solidity"]["net_debt"][str(y)]["value"]) == Decimal(debt) - stored
