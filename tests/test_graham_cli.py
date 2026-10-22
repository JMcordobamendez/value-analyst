import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.quote as market
from valor.cli import main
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
