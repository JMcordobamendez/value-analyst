"""The golden cells: where each one is looked up (annual 10-K or quarterly 10-Q) and its key."""

from datetime import date

from golden_tables import INTERIM, ROW_LABELS, Cell, cells

from valor.sec.client import Filing, Submissions


def filing(accession, form, report, filed):
    return Filing(accession, form, date.fromisoformat(filed), date.fromisoformat(report), "d.htm")


SUB = Submissions("320193", "Apple Inc.", ("AAPL",), None, None, (
    filing("K24", "10-K", "2024-09-28", "2024-11-01"),
    filing("K25", "10-K", "2025-09-27", "2025-10-31"),
    filing("K25A", "10-K/A", "2025-09-27", "2025-11-30"),
    filing("Q2", "10-Q", "2026-03-28", "2026-05-01"),
    filing("Q3", "10-Q", "2026-06-27", "2026-07-31")), date(2026, 10, 21))


def found(cell):
    return [(f.accession, column) for f, column in cell.candidates(SUB)]


def test_an_annual_cell_is_looked_up_in_its_own_10k_then_the_two_following_ones():
    cell = Cell("AAPL", "320193", "revenue", 2024, "391035", False)
    assert found(cell) == [("K24", 0), ("K25", 1)]  # the amendment is not an annual report
    restated = Cell("AAPL", "320193", "revenue", 2023, "383285", False, restated=True)
    assert found(restated) == [("K25", 2)]


def test_a_quarterly_cell_is_looked_up_only_in_the_10q_of_its_period_end_and_its_column():
    cell = Cell("AAPL", "320193", "revenue", 2026, "364357", False,
                period_end="2026-06-27", column=2, tag="9M")
    assert found(cell) == [("Q3", 2)]
    other = Cell("AAPL", "320193", "cfo", 2026, "82627", False,
                 period_end="2026-03-28", column=0, tag="6M")
    assert found(other) == [("Q2", 0)]
    nowhere = Cell("AAPL", "320193", "cfo", 2026, "1", False,
                   period_end="2026-01-01", column=0, tag="3M")
    assert found(nowhere) == []


def test_the_key_of_a_quarterly_cell_names_the_period_and_the_column():
    quarterly = Cell("AAPL", "320193", "revenue", 2026, "364357", False,
                     period_end="2026-06-27", column=2, tag="9M")
    assert quarterly.key == ("AAPL", "revenue@2026-06-27/9M", 2026)
    assert quarterly.row_label == ROW_LABELS["revenue"]  # the label is the line's, not the key's
    assert Cell("AAPL", "320193", "revenue", 2024, "1", False).key == ("AAPL", "revenue", 2024)


def test_every_golden_cell_has_its_own_key_and_the_columns_follow_the_printed_order():
    keys = [c.key for c in cells()]
    assert len(keys) == len(set(keys))  # two cells with one key would collapse in SOURCES.md
    nine = next(c for c in cells() if c.key == ("AAPL", "revenue@2026-06-27/9M", 2026))
    assert (nine.column, nine.value) == (2, INTERIM[("AAPL", "2026-06-27")]["revenue"]["9M"])
