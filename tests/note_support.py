"""What the tests that read the tables of a note share (Plan 8, Task 16): the rows and the footnotes of a
table block, and the Pluxee data folder with its own cash recorded through the real command."""

import re
from pathlib import Path

from pdf_support import Page, make_pdf
from test_pluxee_golden import Pluxee, run

NOTE = re.compile(r"^- (?:\[(\d+)\] )?(.*)$")
REF = re.compile(r"\[(\d+)\]")


def table_rows(block: str) -> list[tuple[str, list[str]]]:
    """The rows of the table of a block, each as (label, the cells after it), the header left out."""
    lines = block.splitlines()
    start = next(i for i, line in enumerate(lines) if line.startswith("|---")) + 1
    rows = []
    for line in lines[start:]:
        if not line.startswith("| "):
            break
        label, *cells = [cell.strip() for cell in line.strip().strip("|").split(" | ")]
        rows.append((label, cells))
    return rows


def labels(block: str) -> list[str]:
    return [label for label, _ in table_rows(block)]


def values(block: str) -> dict[str, str]:
    """The first cell after the label of every row: the whole value column of a two-column table."""
    return {label: cells[0] for label, cells in table_rows(block)}


def note_lines(block: str) -> list[tuple[int | None, str]]:
    """The footnote lines of a block: (their number or None for a line without one, their text)."""
    return [(int(found[1]) if found[1] else None, found[2])
            for line in block.splitlines() if (found := NOTE.match(line))]


def refs(cell: str) -> list[int]:
    return [int(number) for number in REF.findall(cell)]


OWN_PAGE = Page(
    title="Cash and cash equivalents",
    years=(2026, 2025),
    note="Amounts in millions of euros, as presented in the consolidated statement of financial position.",
    rows=(("Own cash excluding restricted cash for clients", "548", "512"),
          ("Restricted cash related to the float", "922", "854")))
OWN_QUOTE = "Own cash excluding restricted cash for clients 548"
OWN_REASON = "the company states its own cash apart from the cash held for its clients"


def record_own_cash(pluxee: Pluxee, folder: Path) -> dict:
    """The own cash of 2026 (548 million) recorded on a fabricated page, by the command itself."""
    pdf = make_pdf(folder / "annual-report.pdf", [OWN_PAGE])
    code, out = run(pluxee.env, "own-cash", "PLX", "--fiscal-year", "2026", "--amount", "548", "--scale",
                    "millions", "--pdf", str(pdf), "--page", "1", "--quote", OWN_QUOTE, "--reason",
                    OWN_REASON)
    assert code == 0, out
    return out
