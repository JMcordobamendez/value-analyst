"""Changes of standard and of perimeter: where a series of a bank or an insurer is cut."""

from __future__ import annotations

from decimal import Decimal

import pytest
from metric_support import facts_of

from valor import breaks
from valor.calc import Grid
from valor.chart import load_chart
from valor.model import Flag
from valor.printed import catalogue
from valor.realestate import Kind

PERIMETER = {"id": "perimeter", "first_fiscal_year": 2024, "lines": [], "cut": True, "every_total": True}
EQUITY = ["equity_attrib"]


def grid(kind, events=(), **more):
    facts = facts_of({"equity_attrib": [100, 200, 300, 400]}, years=[2021, 2022, 2023, 2024])
    return Grid(facts, events, kind=Kind(kind, None, None, {}, None), **more)


def mean(g, year, **more):
    return g.average(f"m@{year}", year, lambda y: g.v("equity_attrib", y), EQUITY, **more)


def ids(events):
    return [e["id"] for e in events]


def test_every_line_of_a_break_is_known():
    # ``insurance_liabilities`` is a shared figure: its own task brings it into the catalogue, before or after
    known = set(load_chart().ids()) | set(catalogue()) | {"insurance_liabilities"}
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
    assert (mean(g, 2022).value, mean(g, 2022).reason) == (None, "first_year_of_standard:2022")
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
    assert (found.value, found.reason) == (None, "first_year_of_standard:2022")
    assert both.crossed(2021, 2022, ["eps_diluted"]) == "accounting_break_ifrs17:2022"
