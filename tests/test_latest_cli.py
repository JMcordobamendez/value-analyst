import json
import socket
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest

import valor.quote as market
from valor.cli import main

from factories import seed_acme


@pytest.fixture(autouse=True)
def clock(monkeypatch):
    ticks = iter(range(1, 100))
    monkeypatch.setattr(market, "now",
                        lambda: datetime(2026, 10, 21, 10, 0, next(ticks), tzinfo=UTC))


def env_for(tmp_path, *, interim):
    seed_acme(tmp_path / "data" / "cache", interim=interim)
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def run(capsys, env, *argv):
    code = main(list(argv), env=env)
    return code, json.loads(capsys.readouterr().out)


def test_latest_needs_a_fetched_company(capsys, tmp_path):
    code, out = run(capsys, env_for(tmp_path, interim=True), "latest", "ACME")
    assert code == 1 and out["error"] == "not_fetched"


def test_latest_says_in_one_line_when_there_is_no_interim_report(capsys, tmp_path):
    env = env_for(tmp_path, interim=False)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "latest", "ACME")
    assert code == 0 and out["available"] is False
    assert out["note"] == "no interim report after the last annual report"


def test_latest_reads_the_stored_quarters_of_the_synthetic_company(capsys, tmp_path):
    env = env_for(tmp_path, interim=True)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "latest", "ACME")
    assert code == 0 and out["available"] is True
    assert out["report"]["period_end"] == "2022-06-30" and out["report"]["filing_fp"] == "Q3"
    revenue = out["quarter"]["lines"]["revenue"]
    assert (Decimal(revenue["current"]["value"]), Decimal(revenue["prior"]["value"])) == (
        Decimal(33_000_000), Decimal(30_000_000))
    ytd = out["year_to_date"]["lines"]["revenue"]
    assert (Decimal(ytd["current"]["value"]), Decimal(ytd["prior"]["value"])) == (
        Decimal(94_000_000), Decimal(85_000_000))
    # 120 M of the last fiscal year + 94 M - 85 M; nothing is annualised
    assert Decimal(out["ltm"]["lines"]["revenue"]["value"]) == Decimal(129_000_000)
    assert out["ltm"]["lines"]["ebit"]["reason"].startswith("ltm_needs:")
    assert Decimal(out["balance_sheet"]["total_assets"]["value"]) == Decimal(600_000_000)
    assert out["balance_sheet"]["total_assets"]["flags"] == ["interim"]


def test_latest_never_touches_the_network(capsys, tmp_path, monkeypatch):
    env = env_for(tmp_path, interim=True)
    run(capsys, env, "fetch", "ACME", "--years", "3")

    def no_network(*args, **kwargs):
        raise AssertionError("valor latest touched the network")

    monkeypatch.setattr(socket, "socket", no_network)
    monkeypatch.setattr(socket, "create_connection", no_network)
    code, out = run(capsys, env, "latest", "ACME")
    assert code == 0 and out["available"] is True


def test_latest_reads_the_stored_quote_into_the_market_figures(capsys, tmp_path):
    env = env_for(tmp_path, interim=True)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    _, before = run(capsys, env, "latest", "ACME")
    assert before["market"]["market_cap"]["reason"] == "missing_input:price(quote_not_stored)"
    run(capsys, env, "quote", "ACME", "--price", "10", "--date", "2026-10-20", "--currency", "USD",
        "--source", "Google Finance")
    _, after = run(capsys, env, "latest", "ACME")
    # the price is there now: the cap waits for the share count, which the synthetic company lacks
    assert after["market"]["market_cap"]["reason"] == (
        "missing_input:shares(cover_share_count_not_available)")


def test_latest_without_a_company_is_a_usage_error(capsys, tmp_path):
    code, out = run(capsys, env_for(tmp_path, interim=True), "latest")
    assert code == 1 and out["error"] == "usage"


def test_latest_lists_an_ambiguous_stored_ticker_with_exit_code_2(capsys, tmp_path):
    from valor.store import Company, Store
    env = env_for(tmp_path, interim=True)
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_company(Company("sec:1", "One Inc", ticker="DUP"))
    store.upsert_company(Company("sec:2", "Two Inc", ticker="DUP"))
    store.close()
    code, out = run(capsys, env, "latest", "DUP")
    assert code == 2 and out["error"] == "ambiguous"


def test_the_day_given_to_latest_is_the_exchange_day_not_the_utc_one(capsys, tmp_path, monkeypatch):
    env = env_for(tmp_path, interim=True)
    run(capsys, env, "fetch", "ACME", "--years", "3")
    seen = []
    import valor.cli as cli

    real = cli.latest
    monkeypatch.setattr(cli, "latest", lambda *a, **kw: (seen.append(kw["today"]), real(*a, **kw))[1])
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 2, 0, tzinfo=UTC))
    run(capsys, env, "latest", "ACME")
    assert seen == [date(2026, 10, 21)]  # 02:00 UTC is still the evening before in New York
