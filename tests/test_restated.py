"""Restated balances (spec of real estate, D): read for a property company when they prove to be whole, never
completed with the older figures, and no mean or growth is computed across the change. The companies are
synthetic (two reports, the newer one restating the balance of the older) and the frozen Grupo Insur."""

from __future__ import annotations

import json
import shutil
from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year
from metric_support import grid as grid_of
from realestate_support import MIXED, OWNER, entry, of_kind
from test_realestate import INSUR_LEI, IP, _cache, _frozen, detail, fetch

from valor.analysis import analyse
from valor.calc import Grid
from valor.chart import load_chart
from valor.esef import restated
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.esef.report import EsefReport
from valor.fx import FxBook
from valor.http import CachedFetcher, seed_cache
from valor.metrics import blocks, growth, ratios, returns
from valor.metrics import graham as graham_
from valor.metrics import market as mk
from valor.metrics import real_estate as re_
from valor.model import NOT_TAGGED, Fact, Flag, Source, Status
from valor.realestate import Kind, kind_in
from valor.sec.facts import RawFact

D = Decimal
M = 10**6
AXIS = "ifrs-full:RetrospectiveApplicationAndRetrospectiveRestatementAxis"
POLICY = "ifrs-full:IncreaseDecreaseDueToChangesInAccountingPolicyAndCorrectionsOfPriorPeriodErrorsMember"
CLOSE = date(2024, 12, 31)


def _older() -> list[dict]:
    """The report of 2024, with the property at cost."""
    body = statements(2024, revenue=100, assets=800, comparative={"revenue": 90, "assets": 750})
    for end, owned, stock in ((CLOSE, 500, 100), (date(2023, 12, 31), 480, 90)):
        body += [fact(IP, owned * M, end), fact("ifrs-full:Inventories", stock * M, end)]
    return body


def _newer(*, noncurrent: int = 200, restates: bool = True, extra: list = ()) -> list[dict]:
    """The report of 2025: the flows of 2024 restated and the balance of 2024 under the axis, which gives no
    inventories."""
    start, end = year(2025)
    before, close = year(2024)
    body = statements(2025, revenue=120, assets=1000)
    body += [fact(IP, 650 * M, end), fact("ifrs-full:Inventories", 100 * M, end),
             fact("ifrs-full:Revenue", 110 * M, close, start=before),
             fact("ifrs-full:Equity", 500 * M, close)]
    column = {"CurrentLiabilities": 200, "NoncurrentLiabilities": noncurrent, "Equity": 500, "Assets": 900,
              "InvestmentProperty": 600}
    if restates:
        body += [fact(f"ifrs-full:{name}", value * M, close, **{AXIS: POLICY})
                 for name, value in column.items()]
    return [*body, *extra]


def company(tmp_path, *, noncurrent: int = 200, restates: bool = True, extra=(), store=None, **kw):
    cache = tmp_path / "cache"
    items = [filing_item(CLOSE), filing_item(date(2025, 12, 31))]
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    bodies = (_older(), _newer(noncurrent=noncurrent, restates=restates, extra=extra))
    for item, body in zip(items, bodies, strict=True):
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(body), "2026-10-31")
    fetcher = CachedFetcher(cache, offline=True)
    store, _ = fetch(fetcher, tmp_path, store, **kw)
    return store


def grid(store, lei=LEI) -> Grid:
    stored = store.company(f"lei:{lei}")
    return Grid(store.facts(f"lei:{lei}"), stored.detail.get("basis_events", ()), kind=kind_in(stored),
                raw=stored.detail.get("real_estate"))


def value(g, line, y):
    found = g.v(line, y)
    assert found.value is not None, found
    return found.value / M


def events(store, lei=LEI) -> dict[int, list[str]]:
    out: dict[int, list[str]] = {}
    for e in detail(store, lei)["basis_events"]:
        if e["id"] == "restated_basis":
            out.setdefault(e["first_fiscal_year"], []).extend(e["lines"])
    return out


# ---------------------------------------------------------------- synthetic

def test_a_restated_balance_is_read_in_place_of_the_published_one(tmp_path):
    store = company(tmp_path)
    g = grid(store)
    assert (value(g, "total_assets", 2024), value(g, "total_equity", 2024)) == (900, 500)
    assert value(g, "total_assets", 2023) == 750  # not restated: as published
    assert detail(store)["real_estate"]["2024"][IP] == str(600 * M)
    assert detail(store)["real_estate"]["2023"][IP] == str(480 * M)


def test_what_the_restated_balance_does_not_bring_is_a_gap_and_never_the_old_figure(tmp_path):
    g = grid(company(tmp_path))
    found = g.v("inventories", 2024)
    assert (found.value, found.reason) == (None, "not_in_restated_balance")
    assert g.opt("inventories", 2024).value is None  # never an assumed zero
    assert value(g, "inventories", 2023) == 90


def test_the_change_enters_the_register_with_the_lines_that_changed(tmp_path):
    found = events(company(tmp_path))
    assert list(found) == [2024]
    assert {"revenue", "total_assets", IP} <= set(found[2024])
    assert "net_profit" not in found[2024]  # the newer report gives no profit of 2024: nothing changed


def test_an_ordinary_company_reads_as_it_did_whatever_the_file_holds(tmp_path):
    store = company(tmp_path, kind="general", kind_reason="it is not one")
    g = grid(store)
    assert value(g, "total_assets", 2024) == 800 and value(g, "inventories", 2024) == 100
    assert not events(store)
    company(tmp_path / "again", store=store, kind="auto")
    assert value(grid(store), "total_assets", 2024) == 900


def test_a_restatement_that_cannot_be_proved_leaves_no_mean_of_the_property_across_it(tmp_path):
    store = company(tmp_path, noncurrent=150)
    g = grid(store)
    found = g.v("total_assets", 2024)  # never the published 800
    assert (found.value, found.reason) == (None, "not_in_restated_balance")
    assert value(g, "total_assets", 2023) == 750  # no column at that date
    assert detail(store)["real_estate"]["2024"][IP] is None
    for y in (2024, 2025):
        mean = g.average(f"p@{y}", y, lambda year_: re_._investment_property(g, year_), (IP,))
        assert mean.value is None and "not_in_restated_balance" in mean.reason, mean


def test_the_property_the_newest_report_of_a_year_does_not_repeat_is_not_used(tmp_path):
    # flows of 2024 and no property at its close, restated balance or not: which basis it is on, nobody says
    store = company(tmp_path, restates=False)
    signs = detail(store)["real_estate"]
    assert signs["2024"][IP] == "property_not_repeated"  # nobody restates: the reason says only that
    assert signs["2023"][IP] == str(480 * M)  # the newest report has no flows of 2023
    assert signs["2025"][IP] == str(650 * M)
    found = re_._investment_property(grid(store), 2024)
    assert (found.value, found.reason) == (None, "property_not_repeated")


def test_an_unproved_column_leaves_a_gap_at_a_date_with_no_flows_and_no_property_in_it(tmp_path):
    opening = date(2023, 12, 31)
    extra = [fact(f"ifrs-full:{name}", 1 * M, opening, **{AXIS: POLICY})
             for name in ("Equity", "CurrentLiabilities")]
    store = company(tmp_path, restates=False, extra=extra)
    assert detail(store)["real_estate"]["2023"][IP] is None
    assert grid(store).v("total_assets", 2023).reason == "not_in_restated_balance"


def _trace(opening=date(2023, 12, 31)) -> list[dict]:
    """A column that brings nothing but the equity: the adjustment line of the statement of changes."""
    return [fact("ifrs-full:Equity", 1 * M, opening, **{AXIS: POLICY})]


def test_a_column_of_equity_alone_leaves_its_date_alone_and_the_flows_are_still_compared(tmp_path):
    store = company(tmp_path, noncurrent=150, restates=False, extra=_trace())
    g = grid(store)
    assert value(g, "total_assets", 2023) == 750
    assert detail(store)["real_estate"]["2023"][IP] == str(480 * M)
    found = growth.yoy(g, 2024, growth.revenue, "revenue")
    assert (found.value, found.reason) == (None, "restated_basis:2024")


def test_a_column_of_equity_alone_is_no_trace_beside_a_proved_balance(tmp_path):
    g = grid(company(tmp_path, extra=_trace()))
    assert g.v("total_assets", 2023).reason == "not_in_restated_balance"


def test_the_shares_of_an_older_report_are_not_replaced_by_a_restated_balance():
    report = EsefReport("x", LEI, date(2025, 12, 31), 2025, "consolidated", [], restated={CLOSE: ()})
    shares, money = (RawFact(concept="ifrs-full:X", unit=unit, start=None, end=CLOSE, value=D(1),
                             accession="old", form="annual", filed=CLOSE, fy=2024, fp="FY")
                     for unit in ("shares", "EUR"))
    assert restated._without_replaced([shares, money], report) == [shares]


def _figure(line, day, value=None) -> Fact:
    return Fact("c", line, day.year, day.isoformat(), Source.ESEF_XBRL,
                Status.MISSING if value is None else Status.OFFICIAL,
                value=value, reason=NOT_TAGGED if value is None else None, document="older")


def test_only_a_balance_line_of_a_date_given_again_is_a_gap_of_the_restated_balance():
    older = RawFact(concept="ifrs-full:Assets", unit="EUR", start=None, end=CLOSE, value=D(1),
                    accession="old", form="annual", filed=CLOSE, fy=2024, fp="FY")
    reports = [EsefReport("old", LEI, CLOSE, 2024, "consolidated", [older]),
               EsefReport("new", LEI, date(2025, 12, 31), 2025, "consolidated", [], restated={CLOSE: ()})]
    before = date(2023, 12, 31)
    keys = [("total_assets", CLOSE), ("total_assets", before), ("revenue", CLOSE)]
    facts, _ = restated.apply(load_chart(), reports, [_figure(line, day) for line, day in keys], "EUR",
                              lambda raw: [_figure(line, day, D(5)) for line, day in keys])
    assert [f.reason for f in facts] == ["not_in_restated_balance", NOT_TAGGED, NOT_TAGGED]


def test_a_figure_already_marked_keeps_its_own_history():
    old = _figure("total_assets", CLOSE, D(5))
    found = replace(_figure("total_assets", CLOSE, D(7)), flags=(Flag.RESTATED,), detail={"history": []})
    report = EsefReport("new", LEI, date(2025, 12, 31), 2025, "consolidated", [])
    assert restated._marked(found, old, report) is found


def test_the_flows_of_a_change_that_no_balance_proves_are_still_not_compared(tmp_path):
    g = grid(company(tmp_path, noncurrent=150))
    found = growth.yoy(g, 2024, growth.revenue, "revenue")  # 90 as published against 110 restated
    assert (found.value, found.reason) == (None, "restated_basis:2024")


# ---------------------------------------------------------------- Insur, frozen

@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    root = tmp_path_factory.mktemp("insur")
    store, _, fetcher = _frozen("INSUR", INSUR_LEI, root)
    return store, fetcher, root


def test_the_restated_balances_of_insur(insur):
    g = grid(insur[0], INSUR_LEI)
    assert value(g, "equity_attrib", 2025) == D("275.306")  # millions
    assert value(g, "total_current_liabilities", 2025) == D("181.806")
    assert value(g, "total_equity", 2023) == D("235.728")  # the plain fact, not the column's 235,727
    assert value(g, "total_assets", 2023) == D("603.384")
    assert value(g, "total_assets", 2024) == D("633.226")  # at cost it was 507.793
    assert value(g, "total_equity", 2024) == D("252.356")
    assert g.v("provisions", 2024).reason == "not_in_restated_balance"


def test_the_balances_of_insur_add_up(insur):
    g = grid(insur[0], INSUR_LEI)
    for y in (2023, 2024, 2025):
        assert value(g, "total_assets", y) == value(g, "total_equity", y) + value(g, "total_liabilities", y)


def test_the_register_of_insur_has_the_balance_from_2023_and_the_flows_from_2024(insur):
    found = events(insur[0], INSUR_LEI)
    assert list(found) == [2023, 2024]
    assert {"total_assets", "total_equity", "equity_attrib", IP} <= set(found[2023])
    assert {"ebit", "net_profit", "pretax_profit", "da_total"} <= set(found[2024])
    assert not {"revenue", "cfo", "cash", "inventories"} & {*found[2023], *found[2024]}


def test_insur_as_an_ordinary_company_recovers_nothing_until_it_is_answered(tmp_path):
    store, _, fetcher = _frozen("INSUR", INSUR_LEI, tmp_path, kind="general", kind_reason="for the test")
    assert value(grid(store, INSUR_LEI), "total_assets", 2024) == D("507.793")
    assert not events(store, INSUR_LEI)
    fetch(fetcher, tmp_path, store, INSUR_LEI, kind="developer", also="property_owner", kind_reason="homes")
    assert value(grid(store, INSUR_LEI), "total_assets", 2024) == D("633.226")


def test_without_a_recorded_total_the_net_debt_of_2025_is_still_a_gap(insur):
    found = blocks.net_debt(grid(insur[0], INSUR_LEI), 2025)
    assert found.value is None and "total_debt_not_recorded" in found.reason, found


def test_no_growth_and_no_mean_of_insur_crosses_the_change(insur):
    g = grid(insur[0], INSUR_LEI)
    ebit = growth.yoy(g, 2024, growth.ebit, "ebit")
    assert (ebit.value, ebit.reason) == (None, "restated_basis:2024")  # not +69 %: at cost it grew 45 %
    assert growth.yoy(g, 2025, growth.ebit, "ebit").value is not None
    assert growth.yoy(g, 2024, growth.revenue, "revenue").value is not None  # revenue did not change
    assert returns.roe(g, 2023).reason.endswith("restated_basis:2023)"), returns.roe(g, 2023)
    assert returns.roe(g, 2025).value is not None
    assert "restated_basis:2023" in str(re_.rent_yield(grid_with_rent(insur[0]), 2023).reason)


def test_the_property_of_insur_with_no_balance_proved_is_a_gap_in_2023_and_2024(tmp_path, monkeypatch):
    monkeypatch.setattr("valor.esef.report._whole_balance", lambda column, plain: False)
    store, _, _ = _frozen("INSUR", INSUR_LEI, tmp_path)
    signs = detail(store, INSUR_LEI)["real_estate"]
    assert [year for year in map(str, range(2019, 2026)) if signs[year][IP] is None] == ["2023", "2024"]


def _owner_with_entries(store) -> Grid:
    entries = [entry("fair_value_change", 2025, 14_322, effect="raises"),
               entry("jv_result_in_operating_result", 2025, 8_003, effect="raises"),
               entry("disposal_and_bargain_gains", 2025, 96, effect="raises"),
               entry("fair_value_change", 2024, 8_587, effect="raises"),
               entry("jv_result_in_operating_result", 2024, 3_167, effect="raises"),
               entry("disposal_and_bargain_gains", 2024, 406, effect="lowers"),
               entry("total_debt", 2025, 235_110)]
    stored = of_kind(store.company(f"lei:{INSUR_LEI}"), OWNER, entries)
    return Grid(store.facts(f"lei:{INSUR_LEI}"), stored.detail["basis_events"], kind=OWNER,
                printed=stored.detail["printed_measures"], raw=stored.detail["real_estate"])


@pytest.mark.parametrize(("y", "result", "opening", "closing", "percent"), [
    (2025, 34_058, "320000", "371170", "9.86"),  # at cost, 194,567 at the opening: 12.04
    (2024, 27_406, "325510", "320000", "8.49"),  # at cost, 205,511 and 194,567: 13.70
])
def test_the_result_on_property_of_insur_as_an_owner_is_at_fair_value(insur, y, result, opening, closing,
                                                                      percent):
    g = _owner_with_entries(insur[0])
    signs = detail(insur[0], INSUR_LEI)["real_estate"]
    assert (D(signs[str(y - 1)][IP]), D(signs[str(y)][IP])) == (D(opening) * 1000, D(closing) * 1000)
    assert re_.property_operating_result(g, y).value == result * 1000
    found = re_.result_on_property(g, y)
    assert found.value is not None, found
    assert (found.value * 100).quantize(D("0.01")) == D(percent)


def test_the_operating_yield_of_insur_counts_the_restated_minorities(insur):
    cap = mk.Val("market_cap", D(100_000_000), Status.OFFICIAL)
    found = re_.operating_yield(_owner_with_entries(insur[0]), 2025, mk.Market(cap, cap, cap, None, None))
    # 100,000 + 235,110 debt + 3,723 minorities - 83,795 cash - 27,970 joint ventures, thousands
    assert found.value == D(34_058_000) / D(227_068_000), found


def grid_with_rent(store) -> Grid:
    stored = of_kind(store.company(f"lei:{INSUR_LEI}"), MIXED,
                     [entry("rent_result", 2023, 1), entry("fair_value_change", 2023, 1, effect="raises")])
    return Grid(store.facts(f"lei:{INSUR_LEI}"), stored.detail["basis_events"], kind=MIXED,
                printed=stored.detail["printed_measures"], raw=stored.detail["real_estate"])


def test_the_analysis_of_insur_leaves_the_figures_across_the_change_as_gaps(insur):
    store = insur[0]
    stored = store.company(f"lei:{INSUR_LEI}")
    out = analyse(stored, store.facts(f"lei:{INSUR_LEI}"), None, FxBook({}), today=date(2026, 12, 22))
    # a property company shows no change of its EBIT and no EBIT margin: they are asked of the same accounts
    # as an ordinary company
    assert out["series"]["growth"]["ebit_yoy"]["2024"]["reason"] == "kind_rule"
    assert out["series"]["growth"]["ebit_cagr3"]["2025"]["reason"] == "kind_rule"
    assert {v.get("reason") for v in out["stability"]["ebit_margin"].values()} == {"kind_rule"}
    ordinary = analyse(of_kind(stored, Kind("general", None, None, {}, None)),
                       store.facts(f"lei:{INSUR_LEI}"), None, FxBook({}), today=date(2026, 12, 22))
    assert ordinary["series"]["growth"]["ebit_yoy"]["2024"]["reason"] == "restated_basis:2024"
    assert ordinary["series"]["growth"]["ebit_cagr3"]["2025"]["reason"] == "restated_basis:2024"
    margins = ordinary["stability"]["ebit_margin"].values()
    assert {v.get("reason") for v in margins} == {"restated_basis:2024"}


def test_the_mean_and_growth_of_eps_that_graham_reads_do_not_cross_the_change():
    event = [{"id": "restated_basis", "first_fiscal_year": 2024, "lines": ["eps_diluted"]}]
    g = grid_of({"eps_diluted": [1] * 12}, years=range(2014, 2026), events=event)
    assert graham_._sum3("eps_sum", g, 2025).reason == "restated_basis:2024"
    assert graham_._sum3("eps_sum", g, 2023).value == 3
    found = graham_.eps_growth(g, 2025)
    assert (found["verdict"], found["why"]) == ("unknown", "restated_basis:2024")


# ---------------------------------------------------------------- Insur with balances that cannot be proved


def _perturbed(tmp_path, *days: str):
    """Insur with its 2025 report adding two units to the restated non-current liabilities at ``days``."""
    shutil.copytree(_cache("INSUR"), tmp_path / "cache")
    body = tmp_path / "cache" / "1024bc5fd4797dd0d0078378fe8c4af89f57bcbd.body"
    data = json.loads(body.read_bytes())
    changed = 0
    for item in data["facts"].values():
        dims = item["dimensions"]
        if (dims.get("concept") == "ifrs-full:NoncurrentLiabilities" and AXIS in dims
                and any(dims["period"].startswith(_next(day)) for day in days)):
            item["value"] = str(D(item["value"]) + 2000)
            changed += 1
    assert changed == len(days)
    body.write_text(json.dumps(data))
    store, _ = fetch(CachedFetcher(tmp_path / "cache", offline=True), tmp_path, lei=INSUR_LEI)
    return store


def _next(day: str) -> str:
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def test_a_date_that_cannot_be_proved_among_proved_ones_is_a_gap(tmp_path):
    g = grid(_perturbed(tmp_path, "2024-12-31"), INSUR_LEI)
    for line in ("equity_attrib", "total_assets", "total_liabilities"):
        assert g.v(line, 2024).value is None, line
    for y in (2024, 2025):
        assert returns.roe(g, y).value is None, returns.roe(g, y)


def test_with_no_balance_proved_the_ebit_of_insur_still_does_not_grow_69_percent(tmp_path):
    g = grid(_perturbed(tmp_path, "2023-12-31", "2024-12-31", "2025-12-31"), INSUR_LEI)
    found = growth.yoy(g, 2024, growth.ebit, "ebit")
    assert (found.value, found.reason) == (None, "restated_basis:2024")
    for y in (2024, 2025):
        assert growth.cagr(g, y, 3, growth.ebit, "ebit").reason == "restated_basis:2024"


def test_the_figures_of_insur_that_changed_are_marked_as_restated(insur):
    facts = {(f.line_item, f.fiscal_year): f for f in insur[0].facts(f"lei:{INSUR_LEI}")}
    for year_, before, after in ((2023, 145, 235_728), (2024, 158_281, 252_356)):
        found = facts["total_equity", year_]
        assert Flag.RESTATED in found.flags and found.value == after * 1000, found
        original = D(found.detail["original_value"])
        assert original // (1000 if before > 1000 else 10**6) == before
        assert found.detail["original_document"] != found.detail["restated_in"]
        assert [h["value"] for h in found.detail["history"]] == [str(original), str(found.value)]
    for line in ("total_liabilities", "trade_receivables", "trade_payables"):
        assert Flag.RESTATED in facts[line, 2023].flags, line
    found = facts["trade_payables", 2023]  # restated in 2024 already: the first figure stays the original
    assert (D(found.detail["original_value"]), found.value) == (50_951_000, 35_092_000), found.detail
    assert Flag.RESTATED not in facts["total_assets", 2022].flags
    assert Flag.RESTATED not in facts["cash", 2023].flags  # the same in both reports


def test_a_change_of_sign_of_the_interest_paid_is_not_a_restatement_event(insur):
    lines = {line for found in events(insur[0], INSUR_LEI).values() for line in found}
    assert "interest_paid" not in lines and "ebit" in lines


def test_insur_is_fetched_when_its_older_reports_disagree_on_a_figure_of_a_derived_one(tmp_path):
    shutil.copytree(_cache("INSUR"), tmp_path / "cache")
    body = next((tmp_path / "cache").glob("32ae11f5*.body"))
    data = json.loads(body.read_bytes())
    found = [item for item in data["facts"].values()
             if item["dimensions"].get("concept") == "ifrs-full:Equity" and len(item["dimensions"]) == 4
             and item["dimensions"]["period"].startswith("2024-01-01")]
    assert found
    for item in found:
        item["value"] = str(D(item["value"]) + 1000)
    body.write_text(json.dumps(data))
    store, _ = fetch(CachedFetcher(tmp_path / "cache", offline=True), tmp_path, lei=INSUR_LEI,
                     kind="developer", also="property_owner", kind_reason="for the test")
    assert grid(store, INSUR_LEI).v("total_liabilities", 2023).value is not None


def test_the_original_document_is_the_first_report_that_has_the_figure(insur):
    facts = {(f.line_item, f.fiscal_year): f for f in insur[0].facts(f"lei:{INSUR_LEI}")}
    for line in ("total_assets", "total_equity", "equity_attrib", "minorities_bs",
                 "total_liabilities_and_equity"):
        detail_ = facts[line, 2023].detail
        assert "2023-12-31" in detail_["original_document"], (line, detail_)
        assert detail_["history"][0]["document"] == detail_["original_document"], line


def test_the_paid_interest_of_insur_tagged_as_a_receipt_is_a_gap_or_the_outflow_first_reported(insur):
    g = grid(insur[0], INSUR_LEI)
    assert value(g, "interest_paid", 2024) == D("-16.731")
    facts = {(f.line_item, f.fiscal_year): f for f in insur[0].facts(f"lei:{INSUR_LEI}")}
    assert value(g, "interest_paid", 2020) == D("-6.435")  # the older report is the one with the receipt
    for y in (2020, 2024):
        assert Flag.RESTATED not in facts["interest_paid", y].flags, y
    for y in (2019, 2025):
        assert (g.v("interest_paid", y).value, g.v("interest_paid", y).reason) == (
            None, "paid_tagged_as_receipt"), y
        assert ratios.interest_cover_paid(g, y).reason == (
            f"missing_input:interest_paid@{y}(paid_tagged_as_receipt)"), y


def test_a_bank_keeps_the_balances_as_they_were_published(tmp_path, monkeypatch):
    bank = Kind("bank", None, None, {}, None)
    monkeypatch.setattr("valor.realestate.resolve", lambda *args, **kwargs: bank)
    store = company(tmp_path)
    assert kind_in(store.company(f"lei:{LEI}")).kind == "bank"
    assert value(grid(store), "total_assets", 2024) == 800  # the report of 2024, not the column of 2025's
    assert events(store) == {}
