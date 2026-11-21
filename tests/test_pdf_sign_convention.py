"""The stored-sign list of data/pdf_checks.toml against the official facts of the golden fixtures."""

import pytest
from golden_support import fetch_and_read, golden_cache
from test_esef_golden import COMPANIES, World

from valor.chart import load_ifrs
from valor.pdf.identities import load_checks

SIGNS = load_checks(load_ifrs()[0]).signs


def _violations(values):
    """(line, year, value) of the official figures with the sign the list says the plan never stores."""
    return sorted((line, year, str(value)) for line, year, value in values
                  if line in SIGNS and value != 0 and (value > 0) != (SIGNS[line] > 0))


@pytest.mark.parametrize("ticker", ["AAPL", "KO", "WMT", "MU", "DEO", "UL"])
def test_the_stored_signs_hold_in_the_sec_golden_facts(capsys, tmp_path, ticker):
    from decimal import Decimal

    _, _, lines = fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    values = [(line, year, Decimal(cell["value"])) for line, by_year in lines.items()
              for year, cell in by_year.items()
              if cell.get("value") is not None and cell["status"] in ("official", "official_inconsistent")]
    assert values
    assert _violations(values) == []


# Exact (line, year, stored value) a company's ESEF reports with the sign the list never stores, and that is
# right. PLUXEE acquisitions 2024: a real net inflow. Pluxee's 2024 annual report (sha256
# 8ae06b28041c8e00c97156c8d0ab14b9c402507f6e877ca5fe2bd0c927f5792e), consolidated cash flow statement,
# pdf page 94 (printed 92), prints "Business combinations (net of cash acquired)(2) 4.1 62 -". Its footnote 2
# says: "Including 65 million euros corresponding to cash and cash equivalents held by Ben (Santander's
# Employee Benefits activity in Brazil), acquired on June 2024". So the net 62 is an inflow: the cash
# acquired exceeded the price paid (checked by the controller, Plan 7 Task 9, fix round 1). The engine stores
# +62,000,000 and is right. Never a skip of a line, a year or a company.
SIGN_EXCEPTIONS = {"PLUXEE": (("acquisitions", 2024, "62000000.0"),)}


@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_the_stored_signs_hold_in_the_esef_golden_facts(tmp_path, name):
    world = World(name, tmp_path)
    values = [(line, year, fact.value) for (line, year), fact in world.facts.items()
              if fact.value is not None and fact.status.value in ("official", "official_inconsistent")]
    assert values
    violations = _violations(values)
    for line, year, value in SIGN_EXCEPTIONS.get(name, ()):
        # A dead exception must not hide: the exact fact has to be there, or the test says so.
        assert (line, year, str(value)) in violations, f"{name}: the sign exception {line} {year} is dead"
        violations.remove((line, year, str(value)))
    assert violations == []
