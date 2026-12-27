"""Rents as the revenue of a property company that tags no revenue: ``ifrs-full:RentalIncome`` as the last
resort, only for the property kinds and only where no sales of goods stand beside it."""

from __future__ import annotations

from dataclasses import replace

import pytest
from esef_support import LEI, fact, statements, year
from test_kind_cli import run
from test_realestate import END, IP, fetch, register

from valor import latest, reasons
from valor.calc import Grid
from valor.chart import load_ifrs, with_rents
from valor.metrics import growth
from valor.model import Flag, Source, Status

RENTS = "ifrs-full:RentalIncome"
SALES = "ifrs-full:RevenueFromSaleOfGoods"
REVENUE = "ifrs-full:Revenue"
NOTE = "revenue_is_rents"
APART = "rents_and_sales_apart"
ACROSS = "rents_beside_revenue"


def company(tmp_path, *, rents=(), sales=(), revenue=(), owned=60, inventories=0, name="cache", **kw):
    """Years 2024 and 2025 of 1000 million of assets. ``rents``, ``sales`` and ``revenue``: {year: millions};
    a year of ``revenue`` keeps the usual tag, any other has none."""
    rents, sales, revenue = dict(rents), dict(sales), dict(revenue)
    facts = statements(2025, revenue=100, assets=1000, comparative={"revenue": 90, "assets": 900})
    facts = [f for f in facts if f["dimensions"]["concept"] != REVENUE]
    for concept, by_year in ((RENTS, rents), (SALES, sales), (REVENUE, revenue)):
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
    assert found[-1].rank > found[-2].rank and found[-1].unless_tagged == (SALES,)
    assert with_rents(mapping).for_line("ebit") == mapping.for_line("ebit")


def test_a_growth_between_rents_and_revenue_says_it(tmp_path):
    mixed = grid(company(tmp_path / "a", rents={2025: 100}, revenue={2024: 130}))
    for found in (growth.yoy(mixed, 2025, growth.revenue, "revenue"),
                  growth.cagr(mixed, 2025, 1, growth.revenue, "revenue"),
                  growth.falling_years(mixed, [2025], growth.revenue, "falling")):
        assert found.value is not None and ACROSS in found.notes, found.name
    same = grid(company(tmp_path / "b", rents={2024: 90, 2025: 100}))
    found = growth.yoy(same, 2025, growth.revenue, "revenue")
    assert NOTE in found.notes and ACROSS not in found.notes
    assert "alquileres" in next(text for prefix, text in reasons.JUDGEMENT_TEXT if prefix == ACROSS)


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
