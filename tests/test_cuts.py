"""The cut of a change of standard goes by figure: each one follows the report it comes from."""

from __future__ import annotations

import importlib
import inspect
import pkgutil
from dataclasses import replace
from decimal import Decimal as D

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year
from metric_support import C, facts_of
from test_equity import YEAR, market
from test_equity import grid as equity_grid
from test_kind_cli import run
from test_realestate import REGISTER

from valor import breaks, kinds, metrics
from valor.calc import Grid, Val, calc, div
from valor.chart import load_chart
from valor.esef.client import URL_FILINGS
from valor.http import seed_cache
from valor.metrics import blocks, equity, growth
from valor.model import Status
from valor.realestate import Kind
from valor.reasons import cell_sentence, cell_text
from valor.report import Notes
from valor.store import Store

YEARS = [2021, 2022, 2023, 2024]
REPORTS = {f"r{y}": y for y in (2021, 2022, 2023, 2024, 2025)}
# reports of 2021, 2022 and 2024; the last one opens 2023 with the balances of 31.12.2022
PROFIT_FROM = {2021: "r2022", 2022: "r2022", 2023: "r2024", 2024: "r2024"}
EQUITY_FROM = {2021: "r2022", 2022: "r2024", 2023: "r2024", 2024: "r2024"}


def stored(line, values, documents, years=YEARS):
    return [replace(f, document=documents[f.fiscal_year])
            for f in facts_of({line: values}, years=years)]


def grid(kind="insurer", more=()):
    facts = (stored("net_profit", [10, 20, 30, 40], PROFIT_FROM)
             + stored("total_equity", [100, 200, 300, 400], EQUITY_FROM)
             + stored("cash", [1, 2, 3, 4], EQUITY_FROM))
    return Grid([*facts, *more], kind=Kind(kind, None, None, {}, None), reports=REPORTS)


def line(g, name):
    return lambda y: g.v(name, y)


def mean(g, name, y):
    return g.average(f"m@{y}", y, line(g, name), [name])


def ratio(g, profit_year, equity_year):
    return calc("roe", lambda p, e: p / e, g.v("net_profit", profit_year), g.v("total_equity", equity_year))


def test_a_series_is_cut_where_its_own_figures_change_standard():
    g = grid()
    assert g.crossed(2021, 2022, ["total_equity"]) == "accounting_break_ifrs17:2022"
    assert g.crossed(2021, 2022, ["net_profit"]) is None
    assert g.crossed(2022, 2023, ["total_equity"]) is None
    assert g.crossed(2022, 2023, ["net_profit"]) == "accounting_break_ifrs17:2023"
    assert mean(g, "total_equity", 2023).value == D(250)
    assert mean(g, "net_profit", 2023).value is None
    assert mean(g, "net_profit", 2023).reason == "first_year_of_standard:2023:ifrs17"
    assert mean(g, "net_profit", 2022).value == D(15)


def test_a_formula_that_mixes_two_standards_in_one_year_is_a_gap():
    g = grid()
    mixed = ratio(g, 2022, 2022)
    assert (mixed.value, mixed.reason) == (None, "accounting_break_ifrs17:2023")
    assert ratio(g, 2021, 2021).value == D("0.1") and ratio(g, 2023, 2023).value == D("0.1")


def test_a_mean_and_a_growth_over_figures_of_two_standards_are_gaps():
    g = grid()
    returns = [ratio(g, y, y) for y in (2023, 2024)]
    assert calc("mean", lambda a, b: (a + b) / 2, *returns).value == D("0.1")
    over = calc("mean", lambda a, b: (a + b) / 2, ratio(g, 2021, 2021), ratio(g, 2023, 2023))
    assert (over.value, over.reason) == (None, "accounting_break_ifrs17:2022")
    def profit(g, y):
        return g.v("net_profit", y)

    profit.lines = ("net_profit",)
    assert growth.yoy(g, 2023, profit, "profit").reason == "accounting_break_ifrs17:2023"


def test_a_recorded_figure_that_the_standard_moves_carries_it():
    g = equity_grid(kind="insurer", records={"insurance_liabilities": 5})
    g.events = breaks.events_for("insurer", YEAR)
    found = blocks.recorded(g, "insurance_liabilities", YEAR, "none")
    assert found.bases == {("ifrs17", YEAR, True)}


def test_a_line_the_standard_does_not_move_is_not_touched():
    g = grid()
    assert g.crossed(2021, 2024, ["cash"]) is None and mean(g, "cash", 2022).value == D("1.5")
    assert calc("x", lambda p, c: p / c, g.v("net_profit", 2022), g.v("cash", 2022)).value == D(10)


def test_the_minorities_move_with_the_equity_that_holds_them():
    g = grid(more=stored("minorities_bs", [1, 2, 3, 4], PROFIT_FROM))
    found = equity.owners_equity(g, 2022)
    assert (found.value, found.reason) == (None, "accounting_break_ifrs17:2023")


def test_a_bank_with_an_insurer_inside_is_cut_on_its_profit_too():
    moved = next(b for b in breaks.BREAKS["bank"] if b.id == "ifrs17").lines
    assert {"net_profit", "net_profit_attrib", "total_equity", "minorities_bs"} <= set(moved)


@pytest.mark.parametrize(("kind", "break_id", "figure_year", "begun", "new"), [
    ("insurer", "ifrs17", 2022, 2022, False), ("insurer", "ifrs17", 2022, 2023, True),
    ("insurer", "ifrs17", 2021, 2023, True), ("insurer", "ifrs17", 2022, None, True),
    ("insurer", "ifrs17", 2021, None, False),
    # a change that restates no earlier year goes by the year of the figure, whoever prints it
    ("bank", "ifrs9", 2017, 2018, False), ("bank", "crr3", 2024, 2025, False),
    ("bank", "crr3", 2025, 2025, True)])
def test_the_standard_of_a_figure(kind, break_id, figure_year, begun, new):
    b = next(b for b in breaks.BREAKS[kind] if b.id == break_id)
    assert breaks.on_new_basis(b, figure_year, begun) is new


def test_a_report_is_of_the_standard_of_the_day_its_year_begins():
    detail = {"esef": {"reports": {
        "2023": {"filing": "june", "period_end": "2023-06-30"},
        "2024": {"filing": "december", "period_end": "2024-12-31"},
        "2025": {"filing": "march", "period_end": "2026-03-31"}}},
        "pdf": {"years": {"2021": {"reports": ["p21", "p22"]}, "2022": {"reports": ["p22"]}}}}
    assert breaks.report_years(detail) == {"june": 2022, "december": 2024, "march": 2025,
                                           "p21": 2021, "p22": 2022}


def test_a_figure_derived_from_two_standards_is_a_gap():
    g = grid(more=stored("net_profit_attrib", [1, 2, 3, 4], {y: "r2022, r2024" for y in YEARS}))
    found = g.v("net_profit_attrib", 2022)
    assert (found.value, found.reason) == (None, "accounting_break_ifrs17:2023")


def test_one_footnote_in_a_table_says_which_year_changes_and_why():
    g = grid()
    notes = Notes()
    cells = [ratio(g, 2022, 2022), mean(g, "net_profit", 2023)]
    assert notes.reason(cells[0].reason) == notes.reason("accounting_break_ifrs17:2022")
    (said,) = notes.items
    assert "2022" in said and "2023" in said and "NIIF 17" in said and "NIIF 4" in said
    text = cell_sentence(cells[1].reason)
    assert "2023" in text and "NIIF 17" in text
    assert "NIIF 17" in cell_text("missing_input:net_profit@2023(accounting_break_ifrs17:2023)")[0]
    for table in breaks.BREAKS.values():
        for b in table:
            assert "cambio de norma o de perímetro" not in cell_sentence(f"accounting_break_{b.id}:2025")


def test_the_owners_equity_in_conflict_is_no_licence_to_take_the_total():
    conflict = C(None, status="conflict", reason="conflict:twins")
    g = equity_grid(lines={"minorities_bs": [C(None)], "equity_attrib": [conflict]})
    found = equity.owners_equity(g, YEAR)
    assert found.value is None and "conflict:twins" in found.reason


def test_an_override_of_the_minorities_closes_the_gap_and_the_gap_says_so(capsys, tmp_path, monkeypatch):
    cache, end = tmp_path / "cache", year(2025)[1]
    item = filing_item(end)
    body = statements(2025, revenue=100, assets=1000,
                      extra=[fact("ejm:OtherOwnersInSubsidiaries", 20_000_000, end)])
    for f in body:
        if f["dimensions"]["concept"] == "ifrs-full:EquityAttributableToOwnersOfParent":
            f["value"] = "480000000"
    seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(body), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page([item]), "2026-10-31")
    monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")

    def owners():
        assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
        store = Store(tmp_path / "valor.sqlite")
        try:
            facts = store.facts(f"lei:{LEI}")
        finally:
            store.close()
        return equity.owners_equity(Grid(facts), 2025)

    before = owners()
    assert (before.value, before.reason) == (None, "minorities_not_tagged")
    assert "a mano" in cell_sentence(before.reason)
    code, out = run(capsys, tmp_path, "override", LEI, "ejm:OtherOwnersInSubsidiaries", "minorities_bs",
                    "--from", "2025-01-01", "--to", "2025-12-31", "--reason", "owners outside the parent")
    assert code == 0, out
    assert owners().value == D(480_000_000)


def formulas():
    """(name, function) of every public formula ``(g, y)`` or ``(g, y, m)`` of ``valor.metrics``."""
    for info in pkgutil.iter_modules(metrics.__path__):
        module = importlib.import_module(f"valor.metrics.{info.name}")
        for name, function in inspect.getmembers(module, inspect.isfunction):
            params = list(inspect.signature(function).parameters)
            if (function.__module__ == module.__name__ and not name.startswith("_")
                    and params[:2] == ["g", "y"] and params[2:] in ([], ["m"])):
                yield f"{info.name}.{name}", function


@pytest.mark.parametrize("kind", ["insurer", "bank"])
def test_every_formula_that_reads_a_moved_line_carries_its_standard(kind, monkeypatch):
    conditions = ("insurer_inside",)
    moved = {name for b in breaks.BREAKS[kind] if b.id == "ifrs17" for name in b.lines}
    chart = load_chart().ids()
    facts = facts_of({name: [100, 100] for name in chart}, years=[YEAR - 1, YEAR])
    g = Grid(facts, kind=Kind(kind, None, None, {}, None), conditions=conditions)
    read, plain = set(), Grid.v

    def spy(self, name, y):
        read.add(name)
        return plain(self, name, y)

    monkeypatch.setattr(Grid, "v", spy)
    checked, forgot = set(), []
    for name, function in [*formulas(), ("test_equity", None)]:
        if function is None:
            continue
        more = (market(),) if "m" in inspect.signature(function).parameters else ()
        records = equity_grid(kind=kind)  # its bank has no insurer inside: give it the same conditions
        records.events = breaks.events_for(kind, YEAR, conditions)
        for found, source in ((g, "tags"), (records, "records")):
            read.clear()
            value = function(found, YEAR, *more)
            if not isinstance(value, Val) or value.value is None or not read & moved:
                continue
            checked.add(name)
            if name == "blocks.leases":  # reads the assets only to see that there is a balance sheet
                continue
            if "ifrs17" not in {b for b, _, _ in value.bases}:
                forgot.append((name, source, sorted(read & moved)))
    assert forgot == []
    assert {"equity.owners_equity", "equity.per", "returns.roe", "returns.net_margin",
            "ratios.goodwill_equity", "growth.eps_diluted"} <= checked


def test_a_mixed_ratio_that_would_mean_nothing_is_still_the_cut():
    g = grid(more=stored("revenue", [0, 0, 0, 0], PROFIT_FROM))
    found = calc("m", lambda p, e, r: div(p / e, r, "revenue"), g.v("net_profit", 2022),
                 g.v("total_equity", 2022), g.v("revenue", 2022))
    assert (found.status, found.reason) == (Status.MISSING, "accounting_break_ifrs17:2023")


def test_the_balances_that_a_later_report_opens_with_do_not_move_the_cut_of_the_results(
        capsys, tmp_path, monkeypatch):
    """Reports of 2021, 2022 and 2024, none of 2023; that of 2024 gives the balances of 31.12.2022."""
    cache, items = tmp_path / "cache", []
    opening = [fact("ifrs-full:Equity", 800_000_000, year(2022)[1]),
               fact("ifrs-full:CashAndCashEquivalents", 90_000_000, year(2022)[1])]
    for fy, assets, extra in ((2021, 1100, None), (2022, 1200, None), (2024, 1400, opening)):
        item = filing_item(year(fy)[1])
        items.append(item)
        body = statements(fy, revenue=100, assets=assets,
                          comparative={"revenue": 100, "assets": assets - 100}, extra=extra)
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(body), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    monkeypatch.setattr(kinds, "record_kind", lambda kind, candidate: "insurer")
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    store = Store(tmp_path / "valor.sqlite")
    try:
        company, facts = store.company(f"lei:{LEI}"), store.facts(f"lei:{LEI}")
    finally:
        store.close()
    g = Grid(facts, kind=Kind("insurer", None, None, {}, None),
             reports=breaks.report_years(company.detail))
    assert g.crossed(2022, 2023, ["net_profit"]) == "accounting_break_ifrs17:2023"
    assert mean(g, "net_profit", 2023).reason == "first_year_of_standard:2023:ifrs17"
    assert mean(g, "total_equity", 2023).value is not None
    assert ratio(g, 2022, 2022).reason == "accounting_break_ifrs17:2023"
