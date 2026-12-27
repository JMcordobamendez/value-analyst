import json
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from golden_support import fetch_and_read, golden_cache, run_offline, stored_facts

import valor.quote as market
from valor.calc import Grid
from valor.cli import build_context, main
from valor.config import load_config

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
    judged = out["fcf_cash_means"]["fcf"]["judgement"]
    assert code == 0 and judged["value"] is None
    assert judged["reason"] == "insufficient_history:fcf_window7"


def test_an_error_of_the_analysis_keeps_its_own_code(capsys, env, monkeypatch):
    import valor.cli as cli
    from valor.analysis import AnalysisError

    run(capsys, env, "fetch", "ACME", "--years", "3")

    def refuse(*args, **kwargs):
        raise AnalysisError("no_data", "nothing to analyse")

    monkeypatch.setattr(cli, "analyse", refuse)
    code, out = run(capsys, env, "metrics", "ACME")
    assert code == 1 and out["error"] == "no_data" and out["message"] == "nothing to analyse"


def test_the_cost_of_capital_is_stated_and_can_be_changed(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, out = run(capsys, env, "metrics", "ACME")
    assert out["cost_of_capital"] == "0.08"
    _, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "0.09")
    assert out["cost_of_capital"] == "0.09"
    code, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", "eight")
    assert code == 1 and out["error"] == "usage" and "must be a number" in out["message"]
    for bad in ("0", "1", "-0.1", "8"):
        code, out = run(capsys, env, "metrics", "ACME", "--cost-of-capital", bad)
        assert code == 1 and out["error"] == "usage" and "between 0 and 1" in out["message"]


def test_the_lynch_category_must_be_one_of_the_six(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "7", "--lynch", "growthy")
    assert code == 1 and out["error"] == "usage" and "not a Lynch category" in out["message"]
    for category in ("slow_grower", "asset_play"):
        code, out = run(capsys, env, "metrics", "ACME", "--fcf-window", "7", "--lynch", category)
        assert code == 0 and out["fcf_cash_means"]["judgement"]["lynch"] == category


def test_the_day_given_to_the_metrics_is_the_exchange_day_not_the_utc_one(
        capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    seen = []
    import valor.cli as cli

    real = cli.analyse
    monkeypatch.setattr(cli, "analyse", lambda *a, **kw: (seen.append(kw["today"]), real(*a, **kw))[1])
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 2, 0, tzinfo=UTC))
    run(capsys, env, "metrics", "ACME")
    assert seen == [date(2026, 10, 21)]  # 02:00 UTC is still the evening before in New York


def test_a_quote_in_another_currency_is_converted_with_the_stored_rates(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")  # reported in USD
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "GBP",
        "--source", "Google Finance")
    ctx = build_context(load_config(env))
    try:
        for currency, rate in (("USD", "1.25"), ("GBP", "0.80")):
            ctx.store.replace_fx(currency, [(date(2026, 10, 20), Decimal(rate))], "2026-10-21")
    finally:
        ctx.store.close()
    _, out = run(capsys, env, "metrics", "ACME")
    price = out["market"]["price"]
    assert price["value"] is not None  # FxBook({}) would give a gap, not a TypeError below
    assert Decimal(price["value"]) == Decimal("15.625")  # 10 GBP / 0.80 * 1.25 USD per EUR
    assert price["notes"][0] == "converted_GBP_to_USD:closing 2026-10-20|closing 2026-10-20"
    assert out["market"]["quote"]["currency"] == "GBP"


def test_coca_cola_net_debt_is_a_named_gap_until_the_override_and_then_the_stored_sum(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    run_offline(capsys, tmp_path, "quote", "KO", "--price", "60", "--date", "2026-05-01",
                "--currency", "USD", "--source", "Google Finance")
    default = run_offline(capsys, tmp_path, "metrics", "KO")
    assert default["fiscal_years"] == list(range(2017, 2026))  # no --years: every stored year (< 10)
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


def test_only_gives_the_parts_of_metrics_that_are_asked_for(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, whole = run(capsys, env, "metrics", "ACME")
    code, out = run(capsys, env, "metrics", "ACME", "--only", "fiscal_years,series.growth.revenue_yoy")
    assert code == 0 and out == {
        "fiscal_years": whole["fiscal_years"],
        "series": {"growth": {"revenue_yoy": whole["series"]["growth"]["revenue_yoy"]}}}
    _, out = run(capsys, env, "metrics", "ACME", "--only", "series.growth.revenue_yoy, series.returns,series")
    assert out == {"series": whole["series"]}


@pytest.mark.parametrize("asked, there", [
    ("serie", "series"), ("series.growht", "growth"), ("company.name", "nothing"), ("", "series"),
    ("series,,market", "series"),
])
def test_a_part_that_metrics_does_not_have_is_refused_with_those_it_has(capsys, env, asked, there):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "metrics", "ACME", "--only", asked)
    assert code == 1 and out["error"] == "usage" and there in out["message"], out
    assert out["message"].startswith("--only: "), out


def test_only_gives_the_parts_of_gaps_that_are_asked_for(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, whole = run(capsys, env, "gaps", "ACME")
    code, out = run(capsys, env, "gaps", "ACME", "--only", "not_tagged_by_line,overrides")
    assert code == 0 and out == {"not_tagged_by_line": whole["not_tagged_by_line"], "overrides": []}
    # the two lists that the full answer leaves out when empty are asked for all the same
    assert "printed_measures" not in whole and "debt_concepts_unread" not in whole
    _, out = run(capsys, env, "gaps", "ACME", "--only", "printed_measures,debt_concepts_unread")
    assert out == {"printed_measures": [], "debt_concepts_unread": []}
