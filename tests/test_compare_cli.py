import json
from dataclasses import replace
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from metric_support import facts_of

import valor.cli as cli
import valor.quote as market
from valor.chart import load_us_gaap
from valor.cli import EXIT_AMBIGUOUS, CliError, main
from valor.model import Source
from valor.store import Company, QuoteRow, Store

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


def test_compare_has_no_years_flag_because_it_would_change_nothing(capsys, env):
    code, out = run(capsys, env, "compare", "ACME", "PEER", "--years", "3")
    assert code == 1 and out["error"] == "usage" and "--years" in out["message"]


def test_compare_needs_at_least_one_peer(capsys, env):
    code, out = run(capsys, env, "compare", "ACME")
    assert code == 1 and out["error"] == "usage" and "peers" in out["message"]


def store_of(env):
    return Store(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite")


def daily_usd(store, rate="1.25"):
    first = date(2020, 9, 1)
    rows = [(first + timedelta(days=k), Decimal(rate)) for k in range((date(2026, 10, 21) - first).days + 1)]
    store.replace_fx("USD", rows, "2026-10-21")


def store_beta(env, *, facts=True, quote=True):
    """A second company straight in the store: dollars, three years ending in December, a share
    count and a quote of 10 dollars on 20 October 2026."""
    store = store_of(env)
    company = Company("beta", "Beta Inc", ticker="BETA", currency="USD", fetched_on="2026-10-21",
                      detail={"chart_version": load_us_gaap()[0].version,
                              "mapping_version": load_us_gaap()[1].version,
                              "cover_count": {"status": "ok", "shares": "100",
                                              "as_of": "2026-09-30"}, "share_count_check": "ok"})
    store.upsert_company(company)
    if facts:
        store.replace_facts("beta", Source.SEC_XBRL, [replace(f, company_id="beta") for f in facts_of(
            {"revenue": [1400, 1450, 1500], "ebit": [280, 290, 300], "equity_attrib": [900] * 3,
             "cash": [50] * 3, "lt_debt": [100] * 3, "st_debt": [0] * 3, "cfo": [200] * 3,
             "capex_ppe": [-50] * 3, "ppe_net": [0] * 3, "dep_ppe": [60] * 3,
             "net_profit_attrib": [150] * 3}, years=[2021, 2022, 2023])])
    if quote:
        store.add_quote(QuoteRow("beta", "2026-10-21T09:00:00", "agreed", Decimal(10), "USD",
                                 "2026-10-20", None, {"reason": None}))
    daily_usd(store)
    return store


def test_a_stored_peer_is_resolved_appended_and_read_with_its_stored_quote_and_rates(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_beta(env)
    code, out = run(capsys, env, "compare", "ACME", "BETA")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp", "Beta Inc"]
    assert out["not_covered"] == []
    rows = {row["id"]: row["values"] for row in out["rows"]}
    assert Decimal(rows["revenue"][1]["value"]) == Decimal(1200)  # 1500 USD at 1.25 per euro
    assert Decimal(rows["revenue"][0]["value"]) == Decimal(96_000_000)  # 120 M USD
    assert Decimal(rows["market_cap"][1]["value"]) == Decimal(800)  # 10 x 100 USD at 1.25
    assert rows["market_cap"][0]["value"] is None  # ACME has no share count nor quote stored
    assert out["companies"][1]["quote"] == {"status": "agreed", "price_date": "2026-10-20"}
    assert out["companies"][1]["period_end"] == "2023-12-31"


def test_the_quote_that_a_peer_stored_is_read_not_dropped(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_beta(env, quote=False)
    _, out = run(capsys, env, "compare", "ACME", "BETA")
    assert out["companies"][1]["quote"] is None
    cap = next(r for r in out["rows"] if r["id"] == "market_cap")["values"][1]
    assert cap["value"] is None and "quote_not_stored" in cap["reason"]


def test_a_peer_repeated_or_the_company_itself_as_a_peer_is_listed_once_as_duplicate(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_beta(env)
    code, out = run(capsys, env, "compare", "ACME", "BETA", "ACME", "beta", "999999")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp", "Beta Inc"]
    assert out["not_covered"] == [{"company": ref, "reason": "duplicate"}
                                  for ref in ("ACME", "beta", "999999")]
    assert all(len(row["values"]) == 2 for row in out["rows"])


def test_the_company_under_study_without_annual_data_is_an_error_like_metrics(capsys, env):
    store_beta(env, facts=False)
    code, out = run(capsys, env, "compare", "BETA", "ACME")
    assert code == 1 and out["error"] == "no_data" and "Beta Inc" in out["message"]
    _, metrics = run(capsys, env, "metrics", "BETA")
    assert metrics["error"] == "no_data"


def test_a_peer_that_is_stored_without_annual_data_is_not_covered_with_the_reason(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    store_beta(env, facts=False)
    code, out = run(capsys, env, "compare", "ACME", "BETA")
    assert code == 0 and [c["name"] for c in out["companies"]] == ["Acme Corp"]
    assert out["not_covered"][0]["company"] == "Beta Inc"
    assert out["not_covered"][0]["reason"].startswith("no_data:")


def test_a_ref_that_cannot_be_resolved_is_listed_once_however_often_it_is_given(capsys, env):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    code, out = run(capsys, env, "compare", "ACME", "NOPE", "NOPE")
    assert code == 0 and [n["company"] for n in out["not_covered"]] == ["NOPE"]


def test_the_day_given_to_compare_is_the_exchange_day_not_the_utc_one(capsys, env, monkeypatch):
    run(capsys, env, "fetch", "ACME", "--years", "3")
    seen = []
    real = cli.compare
    monkeypatch.setattr(cli, "compare", lambda *a, **kw: (seen.append(kw["today"]), real(*a, **kw))[1])
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 2, 0, tzinfo=UTC))
    run(capsys, env, "compare", "ACME", "NOPE")
    assert seen == [date(2026, 10, 21)]  # 02:00 UTC is still the evening before in New York
