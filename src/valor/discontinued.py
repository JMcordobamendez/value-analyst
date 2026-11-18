"""The years that mix continuing and discontinued operations (decision 11 of Plan 6).

Not a base event (those are permanent changes with a first year): a warning about one year. It
reads the ``discontinued_ops`` line only where the company tags a non-zero figure; a year without a
value (not tagged, note only, a gap) says nothing, because the engine does not claim what it does
not see. It touches no figure and no ratio.
"""

from __future__ import annotations

from collections.abc import Iterable
from decimal import Decimal

from valor.model import Fact

LINE = "discontinued_ops"
REASON = ("revenue, EBIT and capex of this year may be those of the continuing operations only "
          "while net profit and operating cash flow may include the discontinued ones: do not mix "
          "them in one ratio without reading the note")


def years(facts: Iterable[Fact]) -> dict[int, Decimal]:
    """The fiscal years whose ``discontinued_ops`` line has a value other than zero."""
    found: dict[int, Decimal] = {}
    for f in facts:
        if f.line_item == LINE and f.value is not None and f.value != 0:
            found[f.fiscal_year] = f.value
    return dict(sorted(found.items()))


def warnings(facts: Iterable[Fact]) -> list[str]:
    """One sentence per year, in the order of the years."""
    return [f"{year}: discontinued operations of {format(amount, 'f')} in the year; {REASON}"
            for year, amount in years(facts).items()]
