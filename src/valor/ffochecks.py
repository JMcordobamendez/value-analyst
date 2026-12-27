"""What ``valor printed-measure`` answers when a term of the FFO, or the interest on the insurance
liabilities, looks recorded wrong: for the session that records it, never printed in a report."""

from __future__ import annotations

from collections.abc import Sequence

from valor.calc import Grid
from valor.metrics import ffo
from valor.metrics import real_estate as owners
from valor.printed import PrintedMeasure, typed_above_its_print


def entry_warnings(entry: PrintedMeasure, recorded: Sequence[PrintedMeasure], g: Grid) -> list[str]:
    """What looks wrong in a term just recorded, as sentences; nothing is refused. ``recorded`` are the
    measures in force of the company and ``g`` its tagged accounts."""
    if entry.measure == "insurance_finance_result":
        return _charge_typed_positive(entry)
    adjustments = (*ffo.TERMS, ffo.MARGIN, *ffo.PAIR)
    if entry.measure not in adjustments or entry.value is None:
        return []
    year, pages, found = entry.fiscal_year, {part.page for part in entry.printed}, []
    for other in recorded:
        if (other.fiscal_year == year and other.measure in adjustments and other.measure != entry.measure
                and other.pdf_sha256 == entry.pdf_sha256 and other.value is not None
                and abs(other.value) == abs(entry.value)
                and (shared := pages & {part.page for part in other.printed})):
            found.append(f"the same amount on page {min(shared)} is already recorded as `{other.measure}` of "
                         f"{year} (id {other.id}): a line of the report counts once; if it is the same line, "
                         "remove the one that is over")
    if entry.measure == "minority_adjustments" and owners.no_minorities(g, year):
        found.append(f"the accounts show no minorities in {year}: record `minority_adjustments` with "
                     "`--effect absent` unless the report prints a part of theirs")
    return found


def _charge_typed_positive(entry: PrintedMeasure) -> list[str]:
    """A charge typed as an income turns the cost of the float round; a quotation that prints the figure only
    with a minus is already refused, so this is of one that prints it both ways."""
    if entry.value is None or entry.value <= 0:
        return []
    if not any(typed_above_its_print(part, entry.quotes) for part in entry.printed):
        return []
    return [f"`{entry.measure}` of {entry.fiscal_year} (id {entry.id}) was typed as above zero and the page "
            "prints the figure with a minus or in parentheses: a charge is recorded with `--negative`; if it "
            "is one, remove this record and record it again"]
