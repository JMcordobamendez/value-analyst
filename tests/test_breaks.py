"""Changes of standard and of perimeter: where a series of a bank or an insurer is cut."""

from __future__ import annotations

import inspect
from dataclasses import replace
from decimal import Decimal

import pytest
from metric_support import facts_of
from test_equity import YEAR, market
from test_equity import grid as equity_grid

from valor import analysis, breaks
from valor.calc import Grid
from valor.chart import load_chart
from valor.metrics import equity, graham
from valor.model import Flag
from valor.printed import catalogue
from valor.realestate import Kind
from valor.store import Company

PERIMETER = {"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}
EQUITY = ["equity_attrib"]


def grid(kind, events=(), **more):
    """2021 from the report of 2022; 2022, restated, and 2023 from that of 2023."""
    facts = facts_of({"equity_attrib": [100, 200, 300, 400]}, years=[2021, 2022, 2023, 2024])
    of = {2021: "r2022", 2022: "r2023", 2023: "r2023", 2024: "r2024"}
    reports = {f"r{y}": y for y in (2022, 2023, 2024)}
    return Grid([replace(f, document=of[f.fiscal_year]) for f in facts], events,
                kind=Kind(kind, None, None, {}, None), reports=reports, **more)


def mean(g, year, **more):
    return g.average(f"m@{year}", year, lambda y: g.v("equity_attrib", y), EQUITY, **more)


def ids(events):
    return [e["id"] for e in events]


def test_every_line_of_a_break_is_known():
    known = set(load_chart().ids()) | set(catalogue())
    named = {line for table in breaks.BREAKS.values() for b in table for line in b.lines}
    assert named - known - breaks.PLANNED == set()
    assert breaks.PLANNED <= named and not breaks.PLANNED & known


@pytest.mark.parametrize(("kind", "latest", "expected"), [
    ("general", 2027, []), ("property_owner", 2027, []), ("developer", 2027, []),
    ("bank", 2024, ["ifrs9"]),
    ("bank", 2026, ["ifrs9", "crr3"]),
    ("bank", 2027, ["ifrs9", "crr3", "ifrs18"]),
    ("insurer", 2022, []),
    ("insurer", 2025, ["ifrs17"]),
    ("insurer", 2027, ["ifrs17", "ifrs18", "solvency2_review"])])
def test_a_break_applies_once_a_report_is_on_the_new_basis(kind, latest, expected):
    assert ids(breaks.events_for(kind, latest)) == expected


def test_ifrs17_moves_a_bank_only_with_an_insurer_inside():
    assert "ifrs17" not in ids(breaks.events_for("bank", 2025))
    assert "ifrs17" in ids(breaks.events_for("bank", 2025, ("insurer_inside",)))
    assert "ifrs17" in ids(grid("bank", conditions=("insurer_inside",)).events)


def test_no_mean_or_growth_crosses_a_change_of_standard():
    g = grid("insurer")
    assert g.crossed(2021, 2022, EQUITY) == "accounting_break_ifrs17:2022"
    assert g.crossed(2022, 2024, EQUITY) is None
    assert g.crossed(2021, 2024, ["cash"]) is None
    assert (mean(g, 2022).value, mean(g, 2022).reason) == (None, "first_year_of_standard:2022:ifrs17")
    assert mean(g, 2023).value == Decimal(250)
    assert mean(g, 2022, across_perimeter=True).value is None


@pytest.mark.parametrize("kind", ["general", "property_owner", "developer"])
def test_the_other_kinds_have_no_break(kind):
    g = grid(kind)
    assert g.events == [] and mean(g, 2022).value == Decimal(150)


def test_a_change_of_perimeter_cuts_every_total_and_no_figure_per_share():
    g = grid("bank", [PERIMETER])
    assert g.crossed(2023, 2024, EQUITY) == "accounting_break_perimeter:2024"
    assert g.crossed(2023, 2024, ["eps_diluted"]) is None
    assert g.crossed(2022, 2023, EQUITY) is None
    mid = grid("bank", [{**PERIMETER, "first_fiscal_year": 2022}])  # the other bank was in for a part of 2022
    assert [mid.crossed(y, y + 1, EQUITY) for y in (2021, 2022, 2023)] == [
        "accounting_break_perimeter:2022", "accounting_break_perimeter:2022", None]
    assert (mean(g, 2024).value, mean(g, 2024).reason) == (None, "accounting_break_perimeter:2024")
    kept = mean(g, 2024, across_perimeter=True)
    assert kept.value == Decimal(350) and Flag.BASIS_BREAK in kept.flags
    assert "basis_break:perimeter@2024" in kept.notes


def test_a_change_of_standard_wins_over_the_kept_mean_of_a_change_of_perimeter():
    both = grid("insurer", [{**PERIMETER, "first_fiscal_year": 2022}])
    found = mean(both, 2022, across_perimeter=True)
    assert (found.value, found.reason) == (None, "first_year_of_standard:2022:ifrs17")
    assert both.crossed(2021, 2022, ["tbv_per_share"]) == "accounting_break_ifrs17:2022"


def from_reports(documents):
    """The equity of 2021 to 2024, each year's figure read in the report named for it."""
    facts = facts_of({"equity_attrib": [100, 200, 300, 400]}, years=[2021, 2022, 2023, 2024])
    return [replace(f, document=documents[f.fiscal_year]) for f in facts]


@pytest.mark.parametrize(("documents", "cut"), [
    # no report of 2023: the figure of 2022 is the one first published, that of 2023 the comparative of 2024
    ({2021: "r2022", 2022: "r2022", 2023: "r2024", 2024: "r2024"}, 2023),
    # every report stored: the figure of 2022 is the restated one of the report of 2023
    ({2021: "r2022", 2022: "r2023", 2023: "r2024", 2024: "r2024"}, 2022),
    # a report nobody knows that reaches 2023 is a report on the new standard
    ({2021: "r2022", 2022: "DOC", 2023: "DOC", 2024: "r2024"}, 2022)])
def test_the_cut_follows_the_basis_of_the_report_each_figure_comes_from(documents, cut):
    reports = {f"r{y}": y for y in (2021, 2022, 2023, 2024)}
    g = Grid(from_reports(documents), kind=Kind("insurer", None, None, {}, None), reports=reports)
    for year in (2022, 2023):
        expected = f"accounting_break_ifrs17:{year}" if year == cut else None
        assert g.crossed(year - 1, year, EQUITY) == expected
    assert mean(g, cut).reason == f"first_year_of_standard:{cut}:ifrs17"


DETAIL = {"esef": {"reports": {"2022": {"filing": "r2022"}, "2024": {"filing": "r2024"}}}}


@pytest.mark.parametrize("module", [analysis, graham])
def test_the_analysis_and_graham_say_which_report_each_figure_is_from(module, monkeypatch):
    seen = {}

    class Spy(Grid):
        def __init__(self, *args, **kwargs):
            seen.update(kwargs)
            raise LookupError

    monkeypatch.setattr(module, "Grid", Spy)
    company = Company("c", "Synth", currency="EUR", detail=DETAIL)
    with pytest.raises(LookupError):
        if module is analysis:
            analysis.analyse(company, [], None, None, today=None)
        else:
            graham.graham(company, [], None, None, today=None)
    assert seen["reports"] == {"r2022": 2022, "r2024": 2024}


PROFIT = {"net_profit", "net_profit_attrib", "minorities_pl"}
EQUITY_LINES = {"total_equity", "equity_attrib", "minorities_bs"}
# Printed measures that IFRS 17 does not move in an insurer: a new measure is put here or in the table
NOT_MOVED = frozenset("""total_debt total_leases company_net_debt debt_due_3y average_debt_cost ltv
    jv_net_debt_share fair_value_change jv_result_in_operating_result disposal_and_bargain_gains epra_earnings
    shareholder_distributions rent_result development_result development_one_off_sales development_margin
    impairments financial_value_change tax_on_adjustments jv_adjustments minority_adjustments hybrid_coupon
    trading_margin trading_sales trading_cost company_ffo nav nav_per_share minority_property
    net_initial_yield diluted_shares occupancy development_inventory order_book hybrid_capital
    shares_outstanding dividends_paid share_repurchases
    gross_written_premiums invested_assets investment_result solvency_ratio own_funds solvency_requirement
    solvency_ratio_unadjusted scr_deferred_tax_adjustment
    customer_loans net_interest_income gross_income loan_impairment operating_costs regulatory_charges
    rote_printed efficiency_printed bad_loans bad_loan_base bad_loan_ratio credit_provisions coverage_printed
    refinanced_loans foreclosed_net cet1_capital risk_weighted_assets cet1_ratio_printed cet1_requirement lcr
    nsfr insured_deposits bonds_book bonds_fair_value bond_hedges""".split())


def moved(kind):
    return set(next(b for b in breaks.BREAKS[kind] if b.id == "ifrs17").lines)


def formulas_of_equity():
    """(name, the chart lines behind it) of every public formula of ``metrics/equity.py``."""
    g = equity_grid()
    for name, function in inspect.getmembers(equity, inspect.isfunction):
        if function.__module__ != equity.__name__ or name.startswith("_") or name == "grid_raw":
            continue
        more = (market(),) if "m" in inspect.signature(function).parameters else ()
        found = function(g, YEAR, *more)
        assert found.value is not None, name  # a gap would hide what the formula reads
        yield name, {ref.split("@")[0] for ref in found.inputs}


@pytest.mark.parametrize(("kind", "sources"), [("insurer", PROFIT | EQUITY_LINES), ("bank", EQUITY_LINES)])
def test_ifrs17_cuts_every_formula_of_equity_that_it_moves(kind, sources):
    needed = {name for name, read in formulas_of_equity() if read & sources}
    assert needed and needed - moved(kind) == set()


def test_ifrs17_cuts_the_figures_per_share_that_rest_on_profit_or_equity():
    assert {"book_per_share", "eps_basic", "eps_diluted"} <= moved("insurer")
    assert "book_per_share" in moved("bank")


def test_every_printed_measure_says_whether_ifrs17_moves_it():
    assert set(catalogue()) - moved("insurer") - NOT_MOVED == set()


@pytest.mark.parametrize("kind", ["general", "insurer"])
def test_a_mistyped_line_raises_and_never_reads_as_no_cut(kind):
    g = grid(kind)
    with pytest.raises(KeyError, match="equity_atrib"):
        g.crossed(2021, 2022, ["equity_atrib"])
    with pytest.raises(KeyError, match="equity_atrib"):
        g.average("m@2023", 2023, lambda y: g.v("equity_attrib", y), ["equity_atrib"])
    # a figure of a formula, of the catalogue or still to come is a name
    named = ["tbv_per_share", "nav", "insurance_liabilities", "shares_outstanding",
             "ifrs-full:InvestmentProperty"]
    assert g.crossed(2023, 2024, named) is None
