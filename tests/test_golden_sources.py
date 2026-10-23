"""The golden tables must be traceable to the filings: one SOURCES.md row per cell."""

import json
import os
import re

import pytest
from golden_support import GOLDEN, cached_body, golden_cache
from golden_tables import cells

from valor.fixtures import find_statement_row
from valor.http import CachedFetcher
from valor.sec.client import URL_FACTS, SecClient, pad_cik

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
    return parse_sources(SOURCES.read_text(encoding="utf-8"))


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


def frozen_filings(golden):
    """ticker -> {(accession, period end)} of the 10-Ks in the frozen submissions (offline), and
    "<ticker> 10-Q" -> the same for the 10-Qs. The frozen submissions list annual reports only
    (``trim_submissions``), so a quarterly report is vouched for by the rows of the frozen company
    facts, which keep the 10-Q ones."""
    out = {}
    for ticker, cik in sorted({(c.ticker, c.cik) for c in golden}):
        cache = golden_cache(ticker)
        client = SecClient(CachedFetcher(cache, offline=True))
        out[ticker] = {(f.accession, str(f.report_date)) for f in client.submissions(cik).annual_filings()}
        facts = json.loads(cached_body(cache, URL_FACTS.format(cik=pad_cik(cik))))
        report_date: dict[str, str] = {}  # a 10-Q also tags comparatives: its period is the latest end
        for concept in facts["facts"].get("us-gaap", {}).values():
            for rows in concept["units"].values():
                for row in rows:
                    if row.get("form") == "10-Q":
                        report_date[row["accn"]] = max(report_date.get(row["accn"], ""), row["end"])
        out[f"{ticker} 10-Q"] = set(report_date.items())
    return out


def provenance_problems(rows, golden, filings):
    """What SOURCES.md claims about each cell that can be checked without the network: the filing
    it names exists in the frozen data (a 10-K in the submissions, a ``10-Q`` one in the company
    facts) and is one the verifier may use for that cell (an annual cell: the fiscal year's own
    10-K, or a later one it allows, two years on for a restated figure; a quarterly cell: the 10-Q
    of its period end), the statement is one the line is read from, and the row is the one the
    table expects."""
    by_key = {c.key: c for c in golden}
    out = []
    for key, parts in rows.items():
        cell = by_key.get(key)
        match = re.fullmatch(r"(10-Q )?(\d{10}-\d{2}-\d{6}) \((\d{4}-\d{2}-\d{2})\)", parts[4])
        quarterly = bool(match and match[1])
        known = filings.get(f"{key[0]} 10-Q" if quarterly else key[0], set())
        if not match or (match[2], match[3]) not in known:
            what = ("10-Q {!r} is not in the frozen company facts" if quarterly
                    else "10-K {!r} is not in the frozen submissions")
            out.append(f"{key}: the " + what.format(parts[4]))
        elif cell and bool(cell.period_end) != quarterly:
            out.append(f"{key}: a {'quarterly' if cell.period_end else 'annual'} figure cannot "
                       f"come from a {'10-Q' if quarterly else '10-K'}")
        elif cell and quarterly and match[3] != cell.period_end:
            out.append(f"{key}: the 10-Q of {match[3]} is not the one of {cell.period_end}")
        elif cell and not quarterly and int(match[3][:4]) - cell.year not in cell.offsets:
            out.append(f"{key}: the 10-K of {match[3]} is not one allowed for fiscal year "
                       f"{cell.year} (years after: {cell.offsets})")
        if cell and not re.search(cell.statement_heading, parts[5]):
            out.append(f"{key}: the statement {parts[5]!r} is not one of {cell.statement_heading}")
        if cell and not re.search(cell.row_label, parts[6], re.I):
            out.append(f"{key}: the row {parts[6]!r} is not the expected {cell.row_label}")
    return out


def test_every_sources_row_names_a_10k_that_exists_and_the_row_the_table_expects():
    golden = list(cells())
    assert provenance_problems(sources_rows(), golden, frozen_filings(golden)) == []


def test_an_invented_filing_or_row_in_sources_md_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    first, second, third = golden[0], golden[1], golden[2]
    rows[first.key] = [*rows[first.key][:4], "0000000000-00-000000 (2023-09-30)", *rows[first.key][5:]]
    rows[second.key] = [*rows[second.key][:6], "Some other row"]
    rows[third.key] = [*rows[third.key][:4], "", *rows[third.key][5:]]
    found = provenance_problems(rows, golden, filings)
    assert len(found) == 3
    assert any("not in the frozen submissions" in p and str(first.key) in p for p in found)
    assert any("not the expected" in p and str(second.key) in p for p in found)
    assert any(str(third.key) in p for p in found)


def test_a_real_10k_of_the_wrong_year_or_an_invented_statement_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    newest, oldest = golden[0], golden[4]  # Apple revenue 2023 and 2019
    assert (newest.line, oldest.line, newest.ticker) == ("revenue", "revenue", "AAPL")
    rows[newest.key] = [*rows[newest.key][:4], rows[oldest.key][4], *rows[newest.key][5:]]
    rows[golden[1].key] = [*rows[golden[1].key][:5], "CONSOLIDATED BALANCE SHEETS",
                           rows[golden[1].key][6]]
    found = provenance_problems(rows, golden, filings)
    assert len(found) == 2
    assert any("not one allowed" in p and str(newest.key) in p for p in found)
    assert any("statement" in p and str(golden[1].key) in p for p in found)


def test_a_restated_figure_must_come_from_the_report_two_years_on():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    restated = next(c for c in golden if c.restated and c.ticker == "KO")
    accession, period = next(f for f in filings["KO"] if f[1].startswith(str(restated.year)))
    rows[restated.key] = [*rows[restated.key][:4], f"{accession} ({period})",
                          *rows[restated.key][5:]]
    assert any("not one allowed" in p for p in provenance_problems(rows, golden, filings))


STATEMENT_NAMES = {"income": "CONSOLIDATED STATEMENTS OF OPERATIONS",
                   "balance": "CONSOLIDATED BALANCE SHEETS",
                   "cash": "CONSOLIDATED STATEMENTS OF CASH FLOWS"}


@pytest.mark.parametrize("kind", sorted(STATEMENT_NAMES))
def test_each_kind_of_statement_rejects_the_heading_of_another_and_accepts_its_own(kind):
    from golden_tables import STATEMENT_KIND

    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    target = next(c for c in golden if STATEMENT_KIND[c.line] == kind and c.ticker == "AAPL")
    row = rows[target.key]
    assert not [p for p in provenance_problems({target.key: row}, golden, filings)]
    for other, heading in STATEMENT_NAMES.items():
        bad = {target.key: [*row[:5], heading, row[6]]}
        found = provenance_problems(bad, golden, filings)
        assert bool(found) is (other != kind), (kind, other, found)


def filing_of(filings, ticker, year):
    accession, period = next(f for f in sorted(filings[ticker]) if f[1].startswith(str(year)))
    return f"{accession} ({period})"


@pytest.mark.parametrize("offset, allowed", [(-1, False), (0, True), (1, True), (2, True),
                                             (3, False)])
def test_a_plain_cell_accepts_its_own_10k_and_the_next_two_and_nothing_else(offset, allowed):
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    cell = next(c for c in golden if c.key == ("AAPL", "revenue", 2021))
    row = rows[cell.key]
    moved = {cell.key: [*row[:4], filing_of(filings, "AAPL", 2021 + offset), *row[5:]]}
    assert (provenance_problems(moved, golden, filings) == []) is allowed


@pytest.mark.parametrize("offset, allowed", [(0, False), (1, False), (2, True)])
def test_a_restated_cell_accepts_only_the_report_two_years_on(offset, allowed):
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    cell = next(c for c in golden if c.restated and c.ticker == "KO" and c.line == "cfo")
    row = rows[cell.key]
    moved = {cell.key: [*row[:4], filing_of(filings, "KO", cell.year + offset), *row[5:]]}
    assert (provenance_problems(moved, golden, filings) == []) is allowed


LEGACY_FILING = b"""<html><body>
<p><font>The Company's loans and notes payable were 55,555 at the end of the year, as shown in
the CONSOLIDATED BALANCE SHEETS and explained in the notes below.</font></p>
<table><tr><td>Narrative table</td><td>66,666</td></tr></table>
<p><font>CONSOLIDATED BALANCE SHEETS</font></p>
<table><tr><td>Loans and notes payable</td><td>$</td><td>13,205</td></tr></table>
</body></html>"""


def test_find_statement_row_reads_a_heading_set_in_a_font_element():
    # Pre-2019 filings are not inline XBRL: their headings sit in <font>, not in p/div/span
    assert find_statement_row(LEGACY_FILING, "13,205") == (
        "CONSOLIDATED BALANCE SHEETS", "Loans and notes payable")


def test_find_statement_row_ignores_a_font_sentence_that_only_mentions_a_statement():
    # a long narrative sentence in <font> is not a heading, so the table after it is not read
    assert find_statement_row(LEGACY_FILING, "66,666") is None


def test_find_statement_row_reads_a_heading_wrapped_in_bold_inside_a_font_element():
    bold = (b"<html><body><p><font><b>CONSOLIDATED BALANCE SHEETS</b></font></p>"
            b"<table><tr><td>Loans and notes payable</td><td>13,205</td></tr></table>"
            b"</body></html>")
    assert find_statement_row(bold, "13,205") == (
        "CONSOLIDATED BALANCE SHEETS", "Loans and notes payable")
    long_sentence = bold.replace(b"CONSOLIDATED BALANCE SHEETS", b"As shown in the CONSOLIDATED "
                                 b"BALANCE SHEETS and explained at length in the notes "
                                 b"to the statements that follow it")
    assert find_statement_row(long_sentence, "13,205") is None


def test_a_statement_heading_matches_whatever_its_case_or_a_condensed_prefix():
    from golden_tables import STATEMENT_HEADINGS

    for kind, printed in (("income", "Consolidated Statements of Income"),
                          ("income", "CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)"),
                          ("balance", "Condensed Consolidated Balance Sheets (Unaudited)"),
                          ("cash", "Consolidated Statements of Cash Flows")):
        assert re.search(STATEMENT_HEADINGS[kind], printed), (kind, printed)
    for printed in ("CONSOLIDATED STATEMENTS OF COMPREHENSIVE INCOME",
                    "CONSOLIDATED STATEMENTS OF STOCKHOLDERS EQUITY"):
        assert not any(re.search(pattern, printed) for pattern in STATEMENT_HEADINGS.values())
    assert not re.search(STATEMENT_HEADINGS["cash"], "CONSOLIDATED BALANCE SHEETS")


def test_every_line_of_the_golden_tables_has_a_statement_to_be_read_from():
    from golden_tables import STATEMENT_KIND

    assert {c.line for c in cells()} <= set(STATEMENT_KIND)


def test_an_invented_or_misplaced_10q_in_sources_md_is_caught():
    golden = list(cells())
    rows = sources_rows()
    filings = frozen_filings(golden)
    apple_q = {c.period_end: c for c in golden if c.period_end and c.ticker == "AAPL"
               and c.line == "cfo"}
    third, second = apple_q["2026-06-27"], apple_q["2026-03-28"]
    assert rows[third.key][4].startswith("10-Q ")
    assert provenance_problems({third.key: rows[third.key]}, golden, filings) == []
    # a 10-Q that does not exist, the 10-Q of another period, and an annual report as a quarterly
    # source are three different mistakes, each caught
    invented = {third.key: [*rows[third.key][:4], f"10-Q 0000000000-00-000000 ({third.period_end})",
                            *rows[third.key][5:]]}
    assert any("not in the frozen company facts" in p
               for p in provenance_problems(invented, golden, filings))
    other = {second.key: [*rows[second.key][:4], rows[third.key][4], *rows[second.key][5:]]}
    assert any("is not the one of" in p for p in provenance_problems(other, golden, filings))
    annual = {third.key: [*rows[third.key][:4], filing_of(filings, "AAPL", 2025),
                          *rows[third.key][5:]]}
    assert any("cannot come from a 10-K" in p for p in provenance_problems(annual, golden, filings))
    # ...and a 10-Q cannot vouch for an annual figure
    plain = next(c for c in golden if c.key == ("AAPL", "revenue", 2021))
    wrong = {plain.key: [*rows[plain.key][:4], rows[third.key][4], *rows[plain.key][5:]]}
    assert any("cannot come from a 10-Q" in p for p in provenance_problems(wrong, golden, filings))
