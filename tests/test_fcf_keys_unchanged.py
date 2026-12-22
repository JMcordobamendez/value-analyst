"""What keeps its key keeps its figure (Plan 9, Task 17).

The plan changes the headline cash figure and renames what was a mean, and it tightens one rule of the lease
principal (A5). Every other output of ``valor metrics`` that has the same key must say the same thing as
before: one US filer (Apple) and one IFRS filer (Pluxee, whose principal is tagged, so the tightened rule
does not touch it). Each group is condensed to the value or the reason of each cell (never the marks or the
notes, which this plan adds to on purpose, as ``floor_includes_rou``) and pinned by its SHA-256, taken on the
base of the Plan 9 branch (the commit before its Task 1), before any task of this plan; the readable cells
of the cash group are pinned beside it so that a failure says what moved. To read a group that failed, run
``valor metrics`` on the fixture at the commit before the plan and compare cell by cell with ``condensed``.
"""

import hashlib
import io
import json
import shutil
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from golden_support import GOLDEN, golden_cache
from test_pluxee_golden import FETCH as PLUXEE_FETCH
from test_pluxee_golden import OFFICIAL as PLUXEE_OFFICIAL
from test_pluxee_golden import QUOTE as PLUXEE_QUOTE
from test_pluxee_golden import _cache as pluxee_cache

import valor.quote as market
from valor import cli
from valor.fx import parse_ecb
from valor.store import QuoteRow, Store

D = Decimal
M = 10**6
# The keys that went or came with this plan: the growth of the cash figure (C1) and the new series.
NEW_OR_GONE = {"growth": {"fcf_yoy", "fcf_cagr3", "fcf_cagr5", "fcf_cagr10", "fcf_normalised_yoy",
                          "fcf_normalised_cagr3", "fcf_normalised_cagr5", "fcf_normalised_cagr10"},
               "cash": {"fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                        "fcf_normalised_total_capex_before_leases",
                        "wc_change", "fcf_simple_ex_wc"}}  # the last two are of Plan 10
GROUPS = ("returns", "cash", "solidity", "growth", "per_share")
# The yields of the base whose key is still there: the cash ones (the means over the cash FCF) and the ones
# of the simple FCF. The ``fcf_normalised_*_yield_*`` keys of this plan are not among them.
OLD_YIELDS = ("fcf_simple_yield_adjusted_last5", "fcf_simple_yield_conservative_last5",
              "fcf_yield_adjusted_full", "fcf_yield_adjusted_last5", "fcf_yield_adjusted_with_leases_full",
              "fcf_yield_adjusted_with_leases_last5", "fcf_yield_conservative_full",
              "fcf_yield_conservative_last5")
# The stores of the two fixtures hold no quote, and without one every yield is the reason «no quote»: one is
# stored by hand so that the yields have a value (Apple) or the reason of a missing input that is not the
# quote (Pluxee, which also gets the count of shares that its annual report would give, the one the Pluxee
# golden tests use). The clock is fixed so that the age of the quote and of the count is not today's.
NOW = datetime(2026, 11, 19, 10, 0, tzinfo=UTC)
APPLE_QUOTE = QuoteRow("sec:0000320193", "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD", "2026-10-20",
                       None, {"reason": None})


def run_cli(env: dict, *argv: str) -> dict:
    buf = io.StringIO()
    with redirect_stdout(buf):
        code = cli.main(list(argv), env=env)
    out = json.loads(buf.getvalue())
    assert code == 0, out
    return out


def metrics_of(root: Path, cache: Path, ticker: str, *fetch: str, quote: QuoteRow,
               official: dict | None = None, usd: bool = False, extra: tuple[str, ...] = ()) -> dict:
    env = {"VALOR_DATA_DIR": str(root / "data"), "VALOR_OFFLINE": "1"}
    shutil.copytree(cache, root / "data" / "cache")
    run_cli(env, "fetch", *fetch, "--years", "12")
    store = Store(root / "data" / "valor.sqlite")
    if usd:
        store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    if official:
        company = store.company(quote.company_id)
        store.upsert_company(replace(company, detail={**(company.detail or {}), "official_count": official}))
    store.add_quote(quote)
    store.close()
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: NOW)
        return run_cli(env, "metrics", ticker, "--years", "12", *extra)


def shown(cell: dict) -> str | None:
    """The value of a cell, or its reason when it has none: what the cell says, without marks or notes."""
    return cell["value"] if cell.get("value") is not None else cell.get("reason")


def condensed(out: dict) -> dict[str, dict]:
    """Per group, the value (or the reason) of every cell of every key that keeps its formula."""
    result: dict[str, dict] = {}
    for group in GROUPS:
        result[group] = {key: {year: shown(cell) for year, cell in cells.items()}
                         for key, cells in out["series"][group].items()
                         if key not in NEW_OR_GONE.get(group, ())}
    # the yields that kept their key, and the means of the cash FCF (``normalised_fcf`` before this plan: the
    # same content under another name, with the judgement of the window beside it)
    yields = out["market"]["yields"]
    result["yields"] = {key: shown(yields[key]) for key in OLD_YIELDS}
    means = out["fcf_cash_means"]
    result["fcf_cash_means"] = {name: {window: shown(cell) for window, cell in means[name].items()}
                                for name in ("fcf", "fcf_before_leases")} | {"judgement": means["judgement"]}
    for block in ("averages", "stability"):
        result[block] = {key: {name: shown(cell) for name, cell in cells.items()}
                         for key, cells in out[block].items()}
    return result


def digest(group: dict) -> str:
    return hashlib.sha256(json.dumps(group, sort_keys=True).encode()).hexdigest()


def cash_millions(out: dict, key: str, years) -> dict[int, Decimal]:
    return {y: D(out["series"]["cash"][key][str(y)]["value"]) / M for y in years}


# The «yields» and «fcf_cash_means» groups were read on the base too (``ec17b50``, where the means are called
# ``normalised_fcf``), with the quote of the fixtures above, and are the same on this branch.
# SHA-256 of each condensed group, read on the base of the Plan 9 branch (the commit before its Task 1; the
# fixtures of 2026-10-21 and 2026-11-18, ``valor metrics --years 12``). The values below were read on the
# tree of the Plan 8 before its final fix (``0acb74c``): at execution time they are recomputed on the base
# that the branch really has (Task 17, step 2) and replaced here if they differ.
DIGESTS = {
    "AAPL": {
        "returns": "f1b7d214259f047799d1d6cac91e7651f3f376d21d2614a86cfd3a5d12cfcfd6",
        "cash": "d42ecda503baadd47ea15fb5f8fc7acaeb692de699797f7bbc71ce79bc85352a",
        "solidity": "7af4a31725ea4810cb67d6eb93b18ee2dde7015038b150446e802448ae2fd608",
        "growth": "70f06498442e94534be19f983faf40299e68985ceb9c7d2142f8edc572e4c128",
        "per_share": "a1a5b0c4d580622dbde25cf40fcf550a1f80e599c1f41d4cdd4dc231a294565c",
        "yields": "a6f6e542095445cfacecadc8b371bb1d844147141d481f222ef3fdd493a0be6b",
        "fcf_cash_means": "4afd67a2c611d5cab65aa2b9014e3efc2c663817b51c55d5275e7bcedf0a3839",
        "averages": "71795470ffaf1f616d47de2a8f8b398c1732fe7c4c1e494701e56f174b8dc703",
        "stability": "733bd67eb49ea5bd895489e4b13e6eda8203c28f5b9bc78fb0bb6f39f55e9bde",
    },
    "PLX": {
        "returns": "9f21374b6229d69fd5a995f5a6292ed43133a954d6d2e5b7dabfa398ec842790",
        "cash": "5fa19e7599099d911dc987c10b15f327303094756f2f2ea681a895245edd6945",
        "solidity": "0a9e6d7cab299503308ad927ac99ad2ab4595654e8d29acb82041d811837cfb7",
        "growth": "cd73b85cfb489cf3ff7f864a4b2d800e2cd959eee85d442885c588165b641423",
        "per_share": "1f96b58b559eaf09e4e9a505dd934e127fc99ed11bf0f6d75918b5fd9ed2cd5c",
        "yields": "fd62755bffab2631d2bb7fa57ed6e1914bda149fa08eeaa5c6b19af2bd3df986",
        "fcf_cash_means": "532f235181484823703fe9e2eef04752a4fb931655767a0e48631ce579d703da",
        "averages": "e942ed0a3576fe02a7c70387d15645ede204811b7f75e56c27f00d8d6d761042",
        "stability": "08e5480252ee24f11d96435527dbd05f13a0b695bf6c43de520285295f40a9fd",
    },
}


@pytest.fixture(scope="module")
def apple(tmp_path_factory):
    return metrics_of(tmp_path_factory.mktemp("apple"), golden_cache("AAPL"), "AAPL", "AAPL",
                      quote=APPLE_QUOTE, usd=True)


@pytest.fixture(scope="module")
def pluxee(tmp_path_factory):
    return metrics_of(tmp_path_factory.mktemp("pluxee"), pluxee_cache(), "PLX", *PLUXEE_FETCH,
                      quote=PLUXEE_QUOTE, official=PLUXEE_OFFICIAL)


@pytest.fixture(scope="module")
def apple_judged(tmp_path_factory):
    return metrics_of(tmp_path_factory.mktemp("apple-judged"), golden_cache("AAPL"), "AAPL", "AAPL",
                      quote=APPLE_QUOTE, usd=True, extra=("--fcf-window", "7", "--lynch", "cyclical"))


def test_the_means_say_the_judgement_of_the_window_and_its_mean_is_that_of_the_cash_fcf_of_those_years(
        apple, apple_judged):
    assert apple["fcf_cash_means"]["judgement"] is None
    assert "judgement" not in apple["fcf_cash_means"]["fcf"]  # no window by judgement, no such mean
    assert apple_judged["fcf_cash_means"]["judgement"] == {"window": 7, "lynch": "cyclical"}
    cash = apple_judged["series"]["cash"]["fcf"]
    last7 = sorted(cash)[-7:]
    mean = sum(D(cash[y]["value"]) for y in last7) / 7
    got = D(apple_judged["fcf_cash_means"]["fcf"]["judgement"]["value"])
    assert abs(got - mean) <= D("0.001") and len(last7) == 7, (got, mean)
    # the means of the windows that keep their key are the ones of before, with or without the judgement
    for name in ("last5", "full"):
        assert (apple_judged["fcf_cash_means"]["fcf"][name]["value"]
                == apple["fcf_cash_means"]["fcf"][name]["value"]), name


def test_the_simple_yields_of_pluxee_have_their_figure_and_the_cash_yields_their_reason(pluxee):
    yields = pluxee["market"]["yields"]
    assert abs(D(yields["fcf_simple_yield_adjusted_last5"]["value"]) - D("0.130439")) < D("1e-6")
    assert abs(D(yields["fcf_simple_yield_conservative_last5"]["value"]) - D("0.047716")) < D("1e-6")
    for key in OLD_YIELDS:
        if not key.startswith("fcf_simple_yield_"):
            assert yields[key]["value"] is None and yields[key]["reason"] == (
                "missing_input:dep_ppe@2024(note_only)"), key


def test_the_cash_fcf_of_apple_and_the_simple_fcf_of_pluxee_are_the_figures_of_before(apple, pluxee):
    # the cash FCF of the spec's table, the contrast (millions; 2022 and 2024 and 2025 carry the estimate)
    got = cash_millions(apple, "fcf", range(2021, 2026))
    want = {2021: D("99288"), 2022: D("114502.522"), 2023: D("99584"), 2024: D("109701.628"),
            2025: D("101738.968")}
    assert all(abs(got[y] - want[y]) <= D("0.0006") for y in want), got
    simple = cash_millions(pluxee, "fcf_simple", range(2024, 2027))
    assert simple == {2024: D(312), 2025: D(397), 2026: D(324)}


@pytest.mark.parametrize("name,group", [(n, g) for n in DIGESTS for g in DIGESTS[n]])
def test_every_output_that_keeps_its_key_keeps_its_figure(apple, pluxee, name, group):
    got = condensed({"AAPL": apple, "PLX": pluxee}[name])[group]
    assert digest(got) == DIGESTS[name][group], (
        f"{name} {group}: a key that keeps its name changed its value or its reason (digest {digest(got)}); "
        "compare `valor metrics` with the one of the commit before this plan, cell by cell")
