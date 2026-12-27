"""The cut of a change of standard goes by figure: each one follows the report it comes from."""

from __future__ import annotations

import importlib
import inspect
import json
import pkgutil
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal
from decimal import Decimal as D
from types import SimpleNamespace

import pytest
from esef_support import (
    LEI,
    SEC_CIK,
    fact,
    filing_item,
    page,
    sec_20f_rows,
    seed_esef_world,
    seed_gleif,
    statements,
    xbrl_json,
    year,
)
from metric_support import C, facts_of
from test_equity import YEAR, market
from test_equity import grid as equity_grid
from test_kind_cli import run
from test_realestate import REGISTER
from test_sec_ifrs import rows_for
from test_sec_ifrs import run as sec_run

from valor import breaks, cli, kinds, metrics
from valor import insurer as insurer_filed
from valor.calc import Grid, Val, calc, div
from valor.chart import load_chart
from valor.config import load_config
from valor.esef.client import URL_FILINGS
from valor.esef.scope import insurance_tags
from valor.fx import FxBook
from valor.http import seed_cache
from valor.metrics import blocks, equity, graham, growth
from valor.model import Status
from valor.periods import ESEF_FORM
from valor.realestate import Kind
from valor.reasons import cell_sentence, cell_text
from valor.report import Notes
from valor.sec.facts import RawFact
from valor.store import Company, Document, Store

from factories import ACME_CIK, facts_payload, seed_sec, seed_tickers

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
    assert {(b, y, side) for b, y, side, _ in found.bases} == {("ifrs17", YEAR, True)}


def test_a_recorded_figure_read_in_an_earlier_report_is_on_the_old_standard():
    records = {str(YEAR): {"insurance_liabilities": {"id": 1, "value": "5", "effect": None,
                                                     "pdf_sha256": "old"}}}
    g = Grid(stored("cash", [1, 2, 3, 4], EQUITY_FROM), printed=records, reports={"old": 2022},
             kind=Kind("insurer", None, None, {}, None))
    g.events = breaks.events_for("insurer", YEAR + 1)
    found = blocks.recorded(g, "insurance_liabilities", YEAR, "none")
    assert {(side, report) for _, _, side, report in found.bases} == {(False, "old")}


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
    ("insurer", "ifrs17", 2021, 2023, True), ("insurer", "ifrs17", 2023, None, True),
    ("insurer", "ifrs17", 2022, None, None), ("insurer", "ifrs17", 2021, None, None),
    ("insurer", "ifrs17", 2020, None, False),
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
    assert "2023" in said and "NIIF 17" in said and "NIIF 4" in said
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
            if "ifrs17" not in {b for b, *_ in value.bases}:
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
    # an insurer's fetch drops the figures of the old standard; the cut is asked of a series that has them
    monkeypatch.setattr(insurer_filed, "clean", lambda reports: [f for r in reports for f in r.facts])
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


# ---- the review of 2026-12-27

def test_a_report_nobody_knows_makes_a_gap_and_never_a_mean():
    facts = [replace(f, document={2021: "a", 2022: "a", 2023: "b", 2024: "b"}[f.fiscal_year])
             for f in facts_of({"total_equity": [100, 200, 300, 400]}, years=YEARS)]
    g = Grid(facts, kind=Kind("insurer", None, None, {}, None))  # "b" reaches 2024: it is a new report
    assert mean(g, "total_equity", 2022).value == D(150)  # one same report: one same standard
    assert mean(g, "total_equity", 2023).value is None  # "a" may be either
    assert mean(g, "total_equity", 2024).value == D(350)


def test_the_filings_of_the_sec_are_reports():
    detail = {"filings": {"0000999999-23-000009": "2022-12-31", "0000999999-24-000009": "2023-12-31"}}
    assert breaks.report_years(detail) == {"0000999999-23-000009": 2022, "0000999999-24-000009": 2023}


def test_a_sec_filer_under_ifrs_keeps_the_report_of_each_filing(capsys, tmp_path):
    accn = {y: f"0000999999-{y - 1999:02d}-000009" for y in (2019, 2020)}
    filings = [{"accessionNumber": accn[y], "filingDate": f"{y + 1}-03-01", "reportDate": f"{y}-12-31",
                "form": "20-F", "primaryDocument": "f.htm"} for y in (2019, 2020)]
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="2080", filings=filings,
             facts=facts_payload(ACME_CIK, "Foreign Plc", [*rows_for(2019), *rows_for(2020)]))
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert sec_run(capsys, env, "fetch", "FORE")[0] == 0
    store = Store(tmp_path / "data" / "valor.sqlite")
    try:
        company = store.company("FORE")
    finally:
        store.close()
    assert breaks.report_years(company.detail) == {accn[2019]: 2019, accn[2020]: 2020}


@pytest.mark.parametrize(("kind", "conditions", "cut"), [
    ("insurer", (), True), ("bank", (), False), ("bank", ("insurer_inside",), True),
    ("general", (), False), ("general", ("insurer_inside",), True),
    ("property_owner", ("insurer_inside",), True), ("developer", ("insurer_inside",), True)])
@pytest.mark.parametrize("line_", ["total_assets", "total_liabilities", "ebit", "income_tax"])
def test_ifrs17_cuts_the_balance_sheet_and_the_result_of_an_insurer(kind, conditions, cut, line_):
    g = Grid(stored(line_, [1, 2, 3, 4], PROFIT_FROM), kind=Kind(kind, None, None, {}, None),
             reports=REPORTS, conditions=conditions)
    assert (g.crossed(2022, 2023, [line_]) is not None) is cut


def test_ifrs18_cuts_no_assets():
    for table in breaks.BREAKS.values():
        for b in table:
            if b.id == "ifrs18":
                assert not {"total_assets", "total_liabilities"} & set(b.lines)


def test_a_recorded_figure_is_of_the_standard_of_the_report_it_was_read_in():
    def liabilities(documents, **more):
        records = {str(y): {"insurance_liabilities": {"id": y, "value": "5", "effect": None,
                                                      "pdf_sha256": d}} for y, d in documents.items()}
        g = Grid(stored("cash", [1, 2, 3, 4], EQUITY_FROM), printed=records,
                 kind=Kind("insurer", None, None, {}, None), **more)
        return g.bases("insurance_liabilities", 2022, documents[2022])

    def side(bases):
        return [s for _, _, s, _ in bases]

    assert side(liabilities({2022: "sha22"}, reports={"sha22": 2022})) == [False]
    assert side(liabilities({2022: "sha23"}, reports={"sha23": 2023})) == [True]
    assert side(liabilities({2022: "unknown"})) == [None]
    assert side(liabilities({2022: "sha", 2023: "sha"})) == [True]  # it reaches 2023: a new report


def test_the_publication_date_of_a_recorded_document_says_its_report():
    closes = ["2021-12-31", "2022-12-31", "2023-12-31"]
    assert breaks.published_years({"a": "2023-03-01", "b": None, "c": "2021-06-01"}, closes) == {"a": 2022}


def test_one_footnote_for_each_change_with_one_year():
    g = grid()
    notes = Notes()
    for code in (ratio(g, 2022, 2022).reason, mean(g, "net_profit", 2023).reason,
                 "accounting_break_ifrs17:2022",
                 "missing_input:net_profit@2023(accounting_break_ifrs17:2023)"):
        notes.reason(code)
    (said,) = notes.items
    assert "en 2023 cambia la norma contable (NIIF 17" in said and "2022" not in said


def test_us_gaap_has_no_cut_of_ifrs():
    g = Grid(stored("net_profit", [1, 2, 3, 4], PROFIT_FROM), standard="us-gaap",
             kind=Kind("insurer", None, None, {}, None), reports=REPORTS)
    assert g.crossed(2022, 2023, ["net_profit"]) is None and g.events == []


def tagged(liabilities, assets="1000"):
    return {"insurance_tags": {"2022-12-31": {"liabilities": liabilities, "assets": assets}}}


def recorded(value, effect=None):
    return {"printed_measures": {"2024": {"insurance_liabilities": {"value": value, "effect": effect}}}}


@pytest.mark.parametrize(("detail", "assets", "inside"), [
    ({}, 1000, False),
    (tagged("31"), 1000, True), (tagged("30"), 1000, False),  # over 3 % of the assets, not at it
    (tagged("1", assets=None), 1000, True), (tagged("0"), 1000, False),
    (recorded("31"), 1000, True), (recorded("30"), 1000, False),
    (recorded("1"), None, True), (recorded("0", "absent"), None, False)])
def test_an_insurer_inside_is_insurance_liabilities_over_the_share_of_the_assets(detail, assets, inside):
    facts = [] if assets is None else facts_of({"total_assets": [assets]}, years=[2024])
    assert breaks.conditions(detail, facts) == ({"insurer_inside"} if inside else set())


def held_at(end, liabilities):
    return {"insurance_tags": {end: {"liabilities": liabilities, "assets": None}}}


@pytest.mark.parametrize(("end", "liabilities", "inside"), [
    ("2023-06-30", "1", False), ("2023-06-30", "31", True), ("2022-06-30", "30", False),  # its year's assets
    ("2023-12-31", "1", False), ("2022-01-01", "1", False),  # the first and last days of the stored years
    ("2021-12-31", "1", True), ("2024-06-30", "1", True)])  # a year that is not stored: nothing to compare
def test_a_tag_with_no_assets_of_its_day_is_set_against_those_stored_of_its_year(end, liabilities, inside):
    facts = facts_of({"total_assets": [1000, 1000]}, years=[2022, 2023])
    assert breaks.conditions(held_at(end, liabilities), facts) == ({"insurer_inside"} if inside else set())


@pytest.mark.parametrize(("end", "inside"), [("2023-03-31", False), ("2023-04-01", True)])
def test_the_year_of_a_date_is_told_by_the_close_and_not_by_the_calendar(end, inside):
    facts = [replace(x, period_end="2023-03-31")
             for x in facts_of({"total_assets": [1000]}, years=[2022])]
    assert breaks.conditions(held_at(end, "1"), facts) == ({"insurer_inside"} if inside else set())


def raw_at(concept, unit, value):
    end = date(2023, 12, 31)
    return RawFact(concept, unit, None, end, Decimal(value), "r", ESEF_FORM, end, 2023, "FY")


@pytest.mark.parametrize("units", [("EUR", "USD"), ("USD", "EUR")])
@pytest.mark.parametrize("assets_of_the_smaller", [True, False])
def test_of_two_currencies_on_a_date_the_larger_share_is_kept(units, assets_of_the_smaller):
    large, small = units
    liabilities = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"
    facts = [raw_at(liabilities, large, "500"), raw_at("ifrs-full:Assets", large, "1000"),
             raw_at(liabilities, small, "900")]
    if assets_of_the_smaller:  # 900 of 90000 is 1 %: the larger share, not the larger figure
        facts.append(raw_at("ifrs-full:Assets", small, "90000"))
    assert insurance_tags(facts) == {"2023-12-31": {"liabilities": "500", "assets": "1000"}}
    assert breaks.INSURER_INSIDE_SHARE == D("0.03")


@pytest.mark.parametrize(("liabilities", "inside"), [(50_000_000, True), (20_000_000, False)])
def test_an_insurer_inside_cuts_the_analysis_and_the_run_says_it(capsys, tmp_path, liabilities, inside):
    """The whole path: the tags of a fetch, the store, ``valor metrics`` and the run of a note. The
    liabilities are those of 2022 alone, so the latest balance sheet shows no insurer: an ordinary company."""
    cache, items = tmp_path / "cache", []
    for fy in (2021, 2022, 2023, 2024):
        item = filing_item(year(fy)[1])
        items.append(item)
        end = year(fy)[1]
        extra = ([fact("ifrs-full:InsuranceContractsIssuedThatAreLiabilities", liabilities, end)]
                 if fy == 2022 else None)
        body = statements(fy, revenue=100, assets=1000, extra=extra,
                          comparative={"revenue": 100, "assets": 1000})
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(body), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    code, out = run(capsys, tmp_path, "metrics", LEI)
    assert code == 0, out
    said = json.dumps(out)
    assert ("accounting_break_ifrs17" in said or "first_year_of_standard" in said) is inside
    path = tmp_path / "note.json"
    code, out = run(capsys, tmp_path, "report-tables", LEI, "--run", str(path))
    assert code == 0, out
    written = json.loads(path.read_text(encoding="utf-8"))
    assert written.get("conditions") == (["insurer_inside"] if inside else None)


def test_the_report_of_a_recorded_document_is_told_by_its_publication_date(monkeypatch, tmp_path):
    company = Company("lei:x", "X", detail={})
    store = Store(tmp_path / "v.sqlite")
    try:
        store.upsert_company(company)
        store.upsert_document(Document("pdf:ab", company.company_id, "pdf", "r", "t", "ab", "2024-01-01",
                                       filed="2023-03-01"))
        monkeypatch.setattr(cli, "_facts", lambda ctx, c: stored("total_assets", [1, 2, 3, 4], EQUITY_FROM))
        records = [SimpleNamespace(pdf_sha256="ab", measure="insurance_liabilities")]
        found = cli._with_record_reports(SimpleNamespace(store=store), company, records)
    finally:
        store.close()
    assert found.detail["record_reports"] == {"ab": 2022}


# ---- the review of aff33f7

CLOSES = ["2021-12-31", "2022-12-31"]


def test_only_an_annual_report_published_soon_after_its_close_is_given_a_year():
    published = {"annual": "2023-04-28", "half_year": "2023-08-30", "of_a_year_not_stored": "2024-03-01"}
    assert breaks.published_years(published, CLOSES) == {"annual": 2022}


def test_an_imported_interim_report_is_no_annual_report(monkeypatch, tmp_path):
    company = Company("lei:x", "X", detail={})
    store = Store(tmp_path / "v.sqlite")
    try:
        store.upsert_company(company)
        store.upsert_document(Document("pdf:q1", company.company_id, "pdf", "r", "t", "q1", "2024-01-01",
                                       filed="2023-04-28"))
        monkeypatch.setattr(cli, "_facts", lambda ctx, c: stored("total_assets", [1, 2, 3, 4], EQUITY_FROM))
        held = SimpleNamespace(conn=store.conn,
                               pdf_reports=lambda ident: [SimpleNamespace(report_id="q1", kind="interim")])
        records = [SimpleNamespace(pdf_sha256="q1", measure="insurance_liabilities")]
        found = cli._with_record_reports(SimpleNamespace(store=held), company, records)
    finally:
        store.close()
    assert "record_reports" not in found.detail


def liabilities_recorded(documents, reports):
    records = {str(y): {"insurance_liabilities": {"id": y, "value": "5", "effect": None, "pdf_sha256": d}}
               for y, d in documents.items()}
    return Grid(stored("cash", [1, 2, 3, 4], EQUITY_FROM), printed=records, reports=reports,
                kind=Kind("insurer", None, None, {}, None))


@pytest.mark.parametrize(("documents", "cut"), [
    ({2021: "new", 2022: "new"}, False), ({2021: "old", 2022: "new"}, True)])
def test_two_recorded_figures_are_cut_by_their_documents(documents, cut):
    g = liabilities_recorded(documents, {"old": 2021, "new": 2023})
    assert (g.crossed(2021, 2022, ["insurance_liabilities"]) is not None) is cut


def test_a_line_with_no_figure_is_missing_and_not_a_change_of_standard():
    g = grid()
    assert g.crossed(2021, 2022, ["ebit"]) is None
    assert "standard" not in mean(g, "ebit", 2022).reason
    assert g.crossed(2021, 2022, ["tbv_per_share"]) is not None  # the name of a metric goes by the years


def test_the_sentence_of_each_change_says_one_year():
    for break_id in ("ifrs9", "ifrs17", "crr3", "ifrs18", "solvency2_review"):
        said = cell_sentence(f"accounting_break_{break_id}:2030")
        assert len(re.findall(r"\b\d{4}\b", said)) == 1, said


def tags_at(*ends):
    return {"insurance_tags": {end: {"liabilities": "50", "assets": "1000"} for end in ends}}


@pytest.mark.parametrize(("end", "inside"), [
    ("2020-12-31", False), ("2021-12-31", True), ("2021-06-30", False), ("2022-06-30", True)])
def test_an_insurer_inside_counts_from_the_close_before_ifrs17(end, inside):
    assert breaks.conditions(tags_at(end), []) == ({"insurer_inside"} if inside else set())


@pytest.mark.parametrize(("year_", "inside"), [(2020, False), (2021, True)])
def test_a_record_of_a_year_before_ifrs17_cuts_nothing(year_, inside):
    detail = {"printed_measures": {str(year_): {"insurance_liabilities": {"value": "50", "effect": None}}}}
    facts = facts_of({"total_assets": [1000]}, years=[year_])
    assert breaks.conditions(detail, facts) == ({"insurer_inside"} if inside else set())


def test_a_june_year_begun_in_2022_of_a_report_nobody_knows_is_not_taken_as_new():
    facts = [replace(f, period_end=f"{f.fiscal_year}-06-30", document="unknown")
             for f in facts_of({"total_equity": [1, 2]}, years=[2022, 2023])]
    g = Grid(facts, kind=Kind("insurer", None, None, {}, None))
    g.events = breaks.events_for("insurer", 2024)
    assert {side for _, _, side, _ in g.bases("total_equity", 2023, "unknown")} == {None}


@pytest.mark.parametrize("line_", ["revenue", "pretax_profit"])
def test_an_insurer_inside_cuts_the_revenue_and_the_profit_before_tax(line_):
    g = Grid(stored(line_, [1, 2, 3, 4], PROFIT_FROM), kind=Kind("general", None, None, {}, None),
             reports=REPORTS, conditions=("insurer_inside",))
    assert g.crossed(2022, 2023, [line_]) is not None
    assert line_ in next(b for b in breaks.BREAKS["insurer"] if b.id == "ifrs17").lines


def stored_of(tmp_path, ref):
    store = Store(tmp_path / "data" / "valor.sqlite")
    try:
        return store.company(ref)
    finally:
        store.close()


def seed_foreign(tmp_path, rows, filings=()):
    cache = tmp_path / "data" / "cache"
    seed_tickers(cache, [(ACME_CIK, "FORE", "Foreign Plc")])
    seed_sec(cache, cik=ACME_CIK, name="Foreign Plc", ticker="FORE", sic="2080", filings=list(filings),
             facts=facts_payload(ACME_CIK, "Foreign Plc", rows))
    return {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}


def filing(accn, year_, form):
    return {"accessionNumber": accn, "filingDate": f"{year_ + 1}-03-01", "reportDate": f"{year_}-12-31",
            "form": form, "primaryDocument": "f.htm"}


def test_a_sec_filer_keeps_its_insurance_and_counts_an_amendment_as_its_report(capsys, tmp_path):
    held = dict(rows_for(2020)[-1], concept="InsuranceContractsIssuedThatAreLiabilities", val=40_000_000)
    env = seed_foreign(tmp_path, [*rows_for(2019), *rows_for(2020), held],
                       [filing("a-19", 2019, "20-F/A"), filing("a-20", 2020, "20-F")])
    assert sec_run(capsys, env, "fetch", "FORE")[0] == 0
    company = stored_of(tmp_path, "FORE")
    assert company.detail["insurance_tags"] == {
        "2020-12-31": {"liabilities": "40000000", "assets": "500000000"}}
    assert breaks.report_years(company.detail) == {"a-19": 2019, "a-20": 2020}


def stored_before(capsys, tmp_path, years):
    """An IFRS company as an earlier engine stored it: with no figure of insurance."""
    env = seed_foreign(tmp_path, [row for y in years for row in rows_for(y)])
    assert sec_run(capsys, env, "fetch", "FORE")[0] == 0
    company = stored_of(tmp_path, "FORE")
    assert company.detail["insurance_tags"] == {}  # kept when there is none
    del company.detail["insurance_tags"]
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_company(company)
    store.close()
    return env


@pytest.mark.parametrize("command", ["metrics", "graham", "compare", "report-tables"])
def test_a_company_with_no_figure_of_insurance_is_not_compared_across_ifrs17(capsys, tmp_path, command):
    env = stored_before(capsys, tmp_path, (2021, 2022, 2023))
    code, out = sec_run(capsys, env, command, "FORE", *(["NONE"] if command == "compare" else []))
    assert code == 1 and out["error"] == "stale_data"
    assert out["message"].startswith("run valor fetch FORE again: ") and "IFRS 17" in out["message"]


@pytest.mark.parametrize("command", ["accounts", "latest", "gaps"])
def test_a_command_that_compares_nothing_across_ifrs17_is_not_stopped(capsys, tmp_path, command):
    env = stored_before(capsys, tmp_path, (2021, 2022, 2023))
    code, out = sec_run(capsys, env, command, "FORE")
    assert code == 0, out


@pytest.mark.parametrize("years", [(2019, 2020, 2021), (2023, 2024, 2025)])
def test_a_company_with_no_year_on_each_side_of_ifrs17_is_not_stale(capsys, tmp_path, years):
    env = stored_before(capsys, tmp_path, years)
    code, out = sec_run(capsys, env, "metrics", "FORE")
    assert code == 0, out


@pytest.mark.parametrize("command", ["check-note", "render-pdf", "check-delivery"])
def test_a_delivered_note_is_read_from_its_own_data(capsys, tmp_path, command):
    """The run holds what the note needs: the store, stale by now, is not opened."""
    env = seed_foreign(tmp_path, [row for y in (2021, 2022, 2023) for row in rows_for(y)])
    assert sec_run(capsys, env, "fetch", "FORE")[0] == 0
    path, note = tmp_path / "note.json", tmp_path / "note.md"
    assert sec_run(capsys, env, "report-tables", "FORE", "--run", str(path))[0] == 0
    note.write_text("# Foreign Plc\n", encoding="utf-8")
    company = stored_of(tmp_path, "FORE")
    del company.detail["insurance_tags"]
    store = Store(tmp_path / "data" / "valor.sqlite")
    store.upsert_company(company)
    store.close()
    _, out = sec_run(capsys, env, command, str(note), str(path))
    assert out.get("error") not in ("stale_data", "usage"), out


def test_the_insurance_of_the_20f_counts_for_a_company_of_two_sources(capsys, tmp_path):
    env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    seed_esef_world(tmp_path / "data" / "cache")
    seed_gleif(tmp_path / "data" / "cache")
    seed_tickers(tmp_path / "data" / "cache", [(SEC_CIK, "EJM", "Ejemplo Industrial SA")])
    rows = sec_20f_rows()
    held = dict(next(r for r in rows if r["concept"] == "Assets" and r["fy"] == 2022),
                concept="InsuranceContractsIssuedThatAreLiabilities", val=900_000_000)
    seed_sec(tmp_path / "data" / "cache", cik=SEC_CIK, name="Ejemplo Industrial SA", ticker="EJM",
             sic="2300", filings=[], facts=facts_payload(SEC_CIK, "Ejemplo Industrial SA", [*rows, held]))
    code, out = sec_run(capsys, env, "fetch", LEI, "--sec", "EJM")
    assert code == 0, out
    ctx = cli.build_context(load_config(env))
    try:
        company = cli._analysable(ctx, f"lei:{LEI}")
    finally:
        ctx.store.close()
    assert "2022-12-31" in company.detail["insurance_tags"]
    assert breaks.conditions(company.detail, []) == {"insurer_inside"}


@pytest.mark.parametrize(("standard", "cut"), [("ifrs-full", True), ("us-gaap", False)])
def test_graham_is_given_the_standard(monkeypatch, standard, cut):
    company = Company("x", "X", accounting_standard=standard, currency="USD", detail=tags_at("2022-12-31"))
    made = []

    class Seen(Grid):
        def __init__(self, *args, **kw):
            super().__init__(*args, **kw)
            made.append(self)

    monkeypatch.setattr(graham, "Grid", Seen)
    facts = facts_of({"eps_diluted": [1, 2, 3, 4]}, years=YEARS)
    graham.graham(company, facts, None, FxBook({}), today=date(2025, 4, 5))
    assert bool(made[0].events) is cut


def test_only_an_insurer_is_cut_whatever_it_holds():
    assert [k for k in ("general", "property_owner", "developer", "bank", "insurer")
            if breaks.cut_by_kind(k)] == ["insurer"]
