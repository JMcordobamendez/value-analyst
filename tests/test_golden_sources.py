"""The golden tables must be traceable to the filings: one SOURCES.md row per cell."""

import os

import pytest
from golden_support import GOLDEN
from golden_tables import cells

from valor.fixtures import find_statement_row

SOURCES = GOLDEN / "SOURCES.md"

FILING = b"""<html><body>
<p>The Company's net sales were 99,999 in a year.</p>
<p>CONSOLIDATED STATEMENTS OF OPERATIONS</p>
<table><tr><td>Total net sales</td><td>$</td><td>383,285</td><td>$</td><td>394,328</td></tr>
<tr><td>Diluted</td><td>$</td><td>6.13</td></tr></table>
<p>CONSOLIDATED STATEMENTS OF CASH FLOWS</p>
<table><tr><td>Payments for acquisition of PP&amp;E</td><td>(10,959</td><td>)</td></tr></table>
<p>Note 4 - Other</p>
<table><tr><td>Segment sales</td><td>77,777</td></tr></table>
</body></html>"""


def test_find_statement_row_reads_the_statement_tables_only():
    assert find_statement_row(FILING, "383,285") == (
        "CONSOLIDATED STATEMENTS OF OPERATIONS", "Total net sales")
    assert find_statement_row(FILING, "6.13") == (
        "CONSOLIDATED STATEMENTS OF OPERATIONS", "Diluted")
    assert find_statement_row(FILING, "10,959") == (
        "CONSOLIDATED STATEMENTS OF CASH FLOWS", "Payments for acquisition of PP&E")
    assert find_statement_row(FILING, "99,999") is None  # narrative, not a table
    assert find_statement_row(FILING, "77,777") is None  # a table in a note, after the statements
    assert find_statement_row(FILING, "1,234") is None


def test_find_statement_row_pins_the_row_label_and_the_year_column():
    # 394,328 is in the second column: the figure of the PREVIOUS year in this filing
    assert find_statement_row(FILING, "394,328", column=1) is not None
    assert find_statement_row(FILING, "394,328", column=0) is None
    assert find_statement_row(FILING, "383,285", label=r"^total net sales$", column=0) is not None
    assert find_statement_row(FILING, "383,285", label=r"^net income$", column=0) is None


def sources_rows():
    if not SOURCES.is_file():
        message = "no tests/golden/SOURCES.md: run `python tools/verify_golden_sources.py`"
        if os.environ.get("VALOR_REQUIRE_GOLDEN") == "1":
            pytest.fail(message)
        pytest.skip(message)
    return parse_sources(SOURCES.read_text())


def parse_sources(text):
    rows = {}
    for line in text.splitlines():
        parts = [p.strip() for p in line.strip("|").split("|")]
        if len(parts) == 7 and parts[2].isdigit():
            rows[(parts[0], parts[1], int(parts[2]))] = parts
    return rows


def problems(rows, golden):
    """Everything wrong between SOURCES.md and the golden cells, as readable strings."""
    out = [f"no row for {c.key}" for c in golden if c.key not in rows]
    out += [f"{key} not found in its filing" for key, parts in rows.items()
            if parts[4] in ("NOT FOUND", "TODO", "")]
    out += [f"{c.key}: SOURCES.md has {rows[c.key][3]}, the table says {c.value}"
            for c in golden if c.key in rows and rows[c.key][3] != c.value]
    out += [f"row {key} is for a cell that is no longer golden"
            for key in set(rows) - {c.key for c in golden}]
    return out


def test_every_golden_cell_has_a_sources_row_that_names_a_filing_and_the_same_value():
    assert problems(sources_rows(), list(cells())) == []


def test_a_changed_golden_value_fails_against_sources_md():
    # SOURCES.md records the value the filing was checked against: editing only golden_tables.py
    # (to make a failing engine pass) leaves the two out of step, and this is what catches it.
    golden = list(cells())
    rows = sources_rows()
    changed = golden[0]
    changed.value = str(int(changed.value) + 1)
    assert problems(rows, golden) == [
        f"{changed.key}: SOURCES.md has {int(changed.value) - 1}, the table says {changed.value}"]


def test_a_row_missing_not_found_or_stale_in_sources_md_fails():
    golden = list(cells())
    rows = sources_rows()
    del rows[golden[0].key]
    rows[golden[1].key] = [*rows[golden[1].key][:4], "NOT FOUND", "", ""]
    rows[("ZZZ", "revenue", 1999)] = ["ZZZ", "revenue", "1999", "1", "x", "", ""]
    found = problems(rows, golden)
    assert len(found) == 3 and any("no row" in p for p in found)
    assert any("not found" in p for p in found) and any("no longer golden" in p for p in found)
