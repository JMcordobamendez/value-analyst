import json
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest

import valor.cli as cli
import valor.quote as market
from valor.cli import EXIT_AMBIGUOUS, CliError, main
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


def test_compare_needs_the_company_under_study_to_be_fetched(capsys, env):
    code, out = run(capsys, env, "compare", "ACME", "PEER")
    assert code == 1 and out["error"] == "not_fetched"


def test_a_peer_that_was_never_fetched_is_not_covered_and_the_table_goes_on(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    rows = [(date(2020, 10, 4) + timedelta(days=7 * k), Decimal("1.2")) for k in range(52)]
    Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite").replace_fx("USD", rows, "2026-10-21")
    code, out = run(capsys, env, "compare", "ACME", "NOPE")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp"]
    assert out["not_covered"][0]["company"] == "NOPE"
    assert out["not_covered"][0]["reason"].startswith("not_fetched:")
    revenue = next(r for r in out["rows"] if r["id"] == "revenue")["values"][0]
    assert Decimal(revenue["value"]) == Decimal(100_000_000)  # 120 M USD at 1.2
    assert out["companies"][0]["period_end"] == "2021-09-30"


def test_an_ambiguous_peer_is_asked_about_and_not_reported_as_not_covered(capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    resolve = cli._resolve_stored

    def twin(ctx, ref):
        if ref == "TWIN":
            raise CliError("ambiguous", "two stored companies match TWIN", EXIT_AMBIGUOUS,
                           candidates=["Twin A", "Twin B"])
        return resolve(ctx, ref)

    monkeypatch.setattr(cli, "_resolve_stored", twin)
    code, out = run(capsys, env, "compare", "ACME", "TWIN")
    assert code == EXIT_AMBIGUOUS == 2  # the exit code the Plan 1 reserves for asking the user
    assert out["error"] == "ambiguous" and out["candidates"] == ["Twin A", "Twin B"]


def test_compare_takes_the_bounds_of_years_that_the_plan_1_fixed(capsys, env):
    for years in ("0", "101"):
        code, out = run(capsys, env, "compare", "ACME", "PEER", "--years", years)
        assert code == 1 and out["error"] == "usage" and "from 1 to 100" in out["message"]


def test_compare_needs_at_least_one_peer(capsys, env):
    code, out = run(capsys, env, "compare", "ACME")
    assert code == 1 and out["error"] == "usage" and "peers" in out["message"]
