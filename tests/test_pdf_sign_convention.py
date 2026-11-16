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


@pytest.mark.parametrize("name", sorted(COMPANIES))
def test_the_stored_signs_hold_in_the_esef_golden_facts(tmp_path, name):
    world = World(name, tmp_path)
    values = [(line, year, fact.value) for (line, year), fact in world.facts.items()
              if fact.value is not None and fact.status.value in ("official", "official_inconsistent")]
    assert values
    assert _violations(values) == []
