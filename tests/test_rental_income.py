"""Rents as the revenue of a property company that tags no revenue: ``ifrs-full:RentalIncome`` as the last
resort, only for the property kinds and only where no sales of goods stand beside it."""

from __future__ import annotations

import re
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year
from test_kind_cli import run
from test_realestate import END, IP, fetch, register

from valor import latest, reasons
from valor.calc import Grid, Val
from valor.chart import load_ifrs, with_rents
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.http import CachedFetcher, seed_cache
from valor.metrics import growth, returns
from valor.model import Flag, Source, Status

RENTS = "ifrs-full:RentalIncome"
SALES = "ifrs-full:RevenueFromSaleOfGoods"
REVENUE = "ifrs-full:Revenue"
NOTE = "revenue_is_rents"
APART = "rents_and_sales_apart"
ACROSS = "rents_beside_revenue"


def company(tmp_path, *, rents=(), sales=(), revenue=(), owned=60, inventories=0, name="cache",
            more=(), **kw):
    """Years 2024 and 2025 of 1000 million of assets. ``rents``, ``sales`` and ``revenue``: {year: millions};
    a year of ``revenue`` keeps the usual tag, any other has none."""
    rents, sales, revenue = dict(rents), dict(sales), dict(revenue)
    facts = statements(2025, revenue=100, assets=1000, comparative={"revenue": 90, "assets": 900})
    facts = [f for f in facts if f["dimensions"]["concept"] != REVENUE]
    for concept, by_year in ((RENTS, rents), (SALES, sales), (REVENUE, revenue), *dict(more).items()):
        facts += [fact(concept, value * 10**6, year(y)[1], start=year(y)[0]) for y, value in by_year.items()]
    facts += [fact(IP, owned * 10**7, END)]
    if inventories:
        facts += [fact("ifrs-full:Inventories", inventories * 10**7, END)]
    store, _ = fetch(register(tmp_path, facts, name), tmp_path, **kw)
    return store


def revenue_of(store):
    return {f.fiscal_year: f for f in store.facts(f"lei:{LEI}") if f.line_item == "revenue"}


def grid(store):
    return Grid(store.facts(f"lei:{LEI}"))


def test_the_rents_of_a_property_owner_are_its_revenue_and_say_so(tmp_path):
    found = revenue_of(company(tmp_path, rents={2024: 90, 2025: 100}))
    assert [(found[y].value, found[y].concept) for y in (2024, 2025)] == [(90_000_000, RENTS),
                                                                          (100_000_000, RENTS)]
    assert Flag.JUDGEMENT in found[2025].flags
    val = grid(company(tmp_path / "b", rents={2025: 100})).v("revenue", 2025)
    assert NOTE in val.notes
    assert "alquiler" in next(text for prefix, text in reasons.JUDGEMENT_TEXT if prefix == NOTE)


def test_sales_at_zero_are_no_sales_and_sales_beside_the_rents_leave_a_gap(tmp_path):
    found = revenue_of(company(tmp_path, rents={2024: 90, 2025: 100}, sales={2024: 0, 2025: 25}))
    assert (found[2024].value, found[2024].concept) == (90_000_000, RENTS)
    assert (found[2025].value, found[2025].status, found[2025].reason) == (None, Status.MISSING, APART)
    said = reasons.cell_sentence(APART)
    assert "alquiler" in said and "ventas" in said and "suma" in said and "informe" in said


def test_sales_with_no_rents_say_nothing_new(tmp_path):
    found = revenue_of(company(tmp_path, sales={2025: 25}))
    assert (found[2025].value, found[2025].reason) == (None, "not_tagged")


def test_the_usual_tag_wins_and_says_nothing_of_rents(tmp_path):
    store = company(tmp_path, rents={2025: 60}, revenue={2025: 100})
    found = revenue_of(store)[2025]
    assert (found.value, found.concept) == (100_000_000, REVENUE)
    assert NOTE not in grid(store).v("revenue", 2025).notes


@pytest.mark.parametrize("owned", [5, 30])  # a general company, and a candidate that has not been answered
def test_a_company_that_is_no_property_company_reads_no_rents(tmp_path, owned):
    found = revenue_of(company(tmp_path, rents={2025: 100}, owned=owned))
    assert (found[2025].value, found[2025].reason) == (None, "not_tagged")


def test_a_company_that_is_no_property_company_keeps_every_byte(tmp_path):
    def stored(name, rents):
        store = company(tmp_path / name, rents=rents, revenue={2025: 100}, owned=5)
        return ([replace(f, document=None) for f in store.facts(f"lei:{LEI}")],
                store.company(f"lei:{LEI}").detail["mapping_version"])

    facts, version = stored("a", {2024: 90})
    assert revenue_of_list(facts)[2024].value is None and version == load_ifrs()[1].version


def revenue_of_list(facts):
    return {f.fiscal_year: f for f in facts if f.line_item == "revenue"}


def test_the_kind_is_the_one_of_the_balance_with_and_without_rents(tmp_path):
    kinds = [company(tmp_path / str(i), rents=rents).company(f"lei:{LEI}").detail["kind"]
             for i, rents in enumerate(({2025: 100}, {}))]
    assert kinds[0] == kinds[1] and kinds[0]["kind"] == "property_owner"


def test_a_developer_with_rented_property_reads_them_too(tmp_path):
    store = company(tmp_path, rents={2025: 100}, owned=30, inventories=30,
                    kind="developer", also="property_owner", kind_reason="it builds and lets")
    assert store.company(f"lei:{LEI}").detail["kind"]["kind"] == "developer"
    assert revenue_of(store)[2025].value == 100_000_000


def test_the_mapping_of_a_company_with_rents_adds_one_last_candidate():
    chart, mapping = load_ifrs()
    found = with_rents(mapping).for_line("revenue")
    assert found[:-1] == mapping.for_line("revenue") and found[-1].concept == RENTS
    assert found[-1].rank > found[-2].rank
    assert {c.removeprefix("ifrs-full:") for c in found[-1].unless_tagged} == OTHER_SALES
    assert with_rents(mapping).for_line("ebit") == mapping.for_line("ebit")


def series_of(values):
    def series(_, y):
        return values[y]

    series.lines = ("revenue",)
    return series


@pytest.mark.parametrize("middle", [{2022: 400}, {2023: 400}, {2024: 400}])
def test_a_cagr_between_rents_with_a_year_of_sales_between_is_a_gap(tmp_path, middle):
    values = {y: Val("revenue", Decimal(middle.get(y, 100)), Status.OFFICIAL,
                     notes=() if y in middle else (NOTE,)) for y in range(2021, 2026)}
    g = SimpleNamespace(crossed=lambda *_: None)
    found = growth.cagr(g, 2025, 4, series_of(values), "revenue")
    assert (found.value, found.reason) == (None, ACROSS)


def test_a_year_between_with_no_figure_does_not_stop_the_cagr_of_the_rents():
    values = {y: Val("revenue", Decimal(100), Status.OFFICIAL, notes=(NOTE,)) for y in (2023, 2025)}
    values[2024] = Val("revenue", None, Status.MISSING, reason=APART)
    g = SimpleNamespace(crossed=lambda *_: None)
    assert growth.cagr(g, 2025, 2, series_of(values), "revenue").value == 0


def test_a_growth_between_rents_and_revenue_is_a_gap(tmp_path):
    mixed = grid(company(tmp_path / "a", rents={2025: 100}, revenue={2024: 400}))
    for found in (growth.yoy(mixed, 2025, growth.revenue, "revenue"),
                  growth.cagr(mixed, 2025, 1, growth.revenue, "revenue"),
                  growth.falling_years(mixed, [2025], growth.revenue, "falling")):
        assert (found.value, found.reason) == (None, ACROSS), found.name
    averaged = growth.stability("g", [(y, growth.yoy(mixed, y, growth.revenue, "revenue")) for y in (2025,)])
    assert all(val.value is None for val in averaged.values())
    assert "alquileres" in reasons.cell_sentence(ACROSS)
    same = grid(company(tmp_path / "b", rents={2024: 90, 2025: 100}))
    found = growth.yoy(same, 2025, growth.revenue, "revenue")
    assert found.value is not None and NOTE in found.notes


def test_twelve_months_are_not_built_of_rents_and_half_years_of_another_line(tmp_path):
    rents = revenue_of(company(tmp_path, rents={2025: 100}))[2025]
    half = replace(rents, source=Source.PDF, concept=None, flags=frozenset(), detail={})
    assert latest._basis_difference(rents, half) == "rents"
    assert latest._basis_difference(half, half) is None
    assert "alquiler" in reasons.cell_sentence("ltm_basis_differs:rents")


@pytest.mark.parametrize(("sales", "said"), [({}, "son los ingresos por alquiler"),
                                             ({2025: 25}, "la cifra de ventas es su suma")])
def test_the_report_says_it(capsys, tmp_path, sales, said):
    company(tmp_path, rents={2024: 90, 2025: 100}, sales=sales, name="cache")
    code, out = run(capsys, tmp_path, "fetch", LEI)
    assert code == 0, out
    code, out = run(capsys, tmp_path, "report-tables", LEI)
    assert code == 0, out
    assert said in "".join(text for text in out.get("tables", out).values() if isinstance(text, str))


# ---------------------------------------------------------------- no gross profit nor margin over rents

COST, GROSS = "ifrs-full:CostOfSales", "ifrs-full:GrossProfit"
NO_GROSS = "gross_over_rents"


def test_a_tagged_gross_profit_is_not_checked_against_the_rents(tmp_path):
    store = company(tmp_path, rents={2025: 100}, more={COST: {2025: 30}, GROSS: {2025: 90}})
    found = {f.line_item: f for f in store.facts(f"lei:{LEI}") if f.fiscal_year == 2025}
    assert {found[line].status for line in ("revenue", "cost_of_sales", "gross_profit")} == {Status.OFFICIAL}
    assert found["gross_profit"].value == 90_000_000
    margin = returns.gross_margin(grid(store), 2025)
    assert (margin.value, margin.reason) == (None, NO_GROSS)


def test_no_gross_profit_is_derived_from_the_rents(tmp_path):
    store = company(tmp_path, rents={2025: 20}, more={COST: {2025: 60}})
    found = {f.line_item: f for f in store.facts(f"lei:{LEI}") if f.fiscal_year == 2025}
    assert (found["gross_profit"].value, found["gross_profit"].reason) == (None, NO_GROSS)
    margin = returns.gross_margin(grid(store), 2025)
    assert (margin.value, margin.reason) == (None, NO_GROSS)
    assert "alquiler" in reasons.cell_sentence(NO_GROSS)


def test_the_gross_margin_of_twelve_months_of_rents_is_a_gap():
    rents = Val("revenue", Decimal(100), Status.OFFICIAL, notes=(NOTE,))
    gross = Val("gross_profit", Decimal(60), Status.OFFICIAL)
    shown = {"revenue": rents, "gross_profit": gross, "ebit": gross, "net_profit_attrib": gross}
    found = latest.margins(SimpleNamespace(kind="ltm", side="current"), shown)
    assert (found["gross_profit_margin"].value, found["gross_profit_margin"].reason) == (None, NO_GROSS)
    assert found["ebit_margin"].value is not None  # ruled out by the kind, not here


# ---------------------------------------------------------------- other sales, in this report or another

@pytest.mark.parametrize("concept", ["ifrs-full:RevenueFromRenderingOfServices",
                                     "ifrs-full:RevenueFromConstructionContracts"])
def test_services_and_works_beside_the_rents_leave_a_gap(tmp_path, concept):
    found = revenue_of(company(tmp_path, rents={2025: 20}, more={concept: {2025: 80}}))
    assert (found[2025].value, found[2025].reason) == (None, APART)


# every element of the IFRS taxonomy (2023 to 2025) that says sales of another kind than the rents
OTHER_SALES = {
    "OtherRevenue", "RevenueFromConstructionContracts", "RevenueFromHotelOperations",
    "RevenueFromRoomOccupancyServices", "RevenueFromRoyalties",
    *(f"RevenueFromSaleOf{what}" for what in (
        "Goods", "GoodsRelatedPartyTransactions", "AgriculturalProduce", "AlcoholAndAlcoholicDrinks",
        "Books", "Copper", "CrudeOil", "Electricity", "FoodAndBeverage",
        "Gold", "NaturalGas", "OilAndGasProducts",
        "PetroleumAndPetrochemicalProducts", "Publications", "Silver", "Sugar",
        "TelecommunicationEquipment")),
    *(f"RevenueFromRenderingOf{what}" for what in (
        "Services", "ServicesRelatedPartyTransactions", "AdvertisingServices",
        "CargoAndMailTransportServices", "DataServices", "GamingServices",
        "InformationTechnologyConsultingServices",
        "InformationTechnologyMaintenanceAndSupportServices", "InformationTechnologyServices",
        "InterconnectionServices", "InternetAndDataServices", "InternetServices", "LandLineTelephoneServices",
        "MobileTelephoneServices", "OtherTelecommunicationServices", "PassengerTransportServices",
        "PrintingServices", "TelecommunicationServices", "TelephoneServices", "TransportServices")),
}


@pytest.mark.parametrize("concept", sorted(OTHER_SALES))
def test_any_other_sales_beside_the_rents_leave_a_gap_however_small(tmp_path, concept):
    found = revenue_of(company(tmp_path, rents={2025: 100}, more={f"ifrs-full:{concept}": {2025: 1}}))
    assert (found[2025].value, found[2025].reason) == (None, APART)


@pytest.mark.parametrize("concept", ["RevenueFromContractsWithCustomers", "RevenueFromInterest",
                                     "RevenueFromDividends", "RevenueFromGovernmentGrants"])
def test_what_is_no_sale_of_another_kind_is_no_gate(tmp_path, concept):
    found = with_rents(load_ifrs()[1]).for_line("revenue")[-1]
    assert f"ifrs-full:{concept}" not in found.unless_tagged


def test_sales_of_an_earlier_report_are_not_lost_by_a_comparative_of_rents_alone(tmp_path):
    cache = tmp_path / "cache"
    reports = []
    for fy, sold in ((2024, 300), (2025, None)):
        facts = [f for f in statements(fy, revenue=100, assets=1000,
                                       comparative={"revenue": 90, "assets": 900})
                 if f["dimensions"]["concept"] != REVENUE]
        start, end = year(2024)
        facts += [fact(RENTS, 90 * 10**6, end, start=start), fact(IP, 600 * 10**6, year(fy)[1])]
        if sold:
            facts.append(fact(SALES, sold * 10**6, end, start=start))
        item = filing_item(year(fy)[1])
        reports.append(item)
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(facts), "2026-10-31")
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(reports), "2026-10-31")
    store, _ = fetch(CachedFetcher(cache, offline=True), tmp_path)
    found = revenue_of(store)[2024]
    assert (found.value, found.reason) == (None, APART)


def test_the_note_says_that_the_engine_reads_no_other_revenue_tag():
    said = reasons.cell_sentence(NOTE)
    assert "ninguna otra etiqueta de ingresos que el motor lea" in said


# ---------------------------------------------------------------- beside every figure that prints it

def test_every_table_that_prints_the_rents_says_so_beside_the_figure(capsys, tmp_path):
    company(tmp_path, rents={2024: 90, 2025: 100}, name="cache")
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    code, out = run(capsys, tmp_path, "report-tables", LEI)
    assert code == 0, out
    seen = []
    for name, text in out.get("tables", out).items():
        if not isinstance(text, str):
            continue
        calls = {line.split("]")[0].split("[")[1] for line in text.splitlines()
                 if line.startswith("- [") and "ingresos por alquiler" in line}
        for row in text.splitlines():
            cells = [c.strip() for c in row.split("|")[1:-1]]
            if not cells or cells[0] not in ("Ingresos", "Ventas"):
                continue
            seen.append(name)
            for cell in cells[1:]:
                if not cell.startswith("—"):
                    assert calls & set(re.findall(r"\[(\d+)\]", cell)), (name, row, text)
    assert seen


def test_the_reference_of_a_property_owner_says_it():
    references = Path(__file__).parents[1] / "plugin/skills/value-analyst/references"
    text = (references / "property-owner.md").read_text()
    assert "RentalIncome" in text
