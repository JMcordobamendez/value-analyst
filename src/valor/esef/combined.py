"""The years an ESEF report's own text calls combined (carve-out) financial statements.

The first report after a spin-off gives the year before the listing as its comparative, and says in
its text that those figures come from «combined financial statements» drawn up from the former
parent's books. The XBRL says nothing of it, so the text is the only evidence. A year is told combined
only when the phrase and a year sit in the same clause, a few words apart: the phrase alone also turns
up in passing («as included in the listing prospectus dated 10 January»), «combined» alone is
everywhere («combined ratio», «the combined effect») and an auditor names the report's own year next
to the phrase when comparing it with the prospectus. Which of those years is a combined one is not
decided here but by the pipeline (only a year that is nothing but a comparative can be).
"""

from __future__ import annotations

import re
from bisect import bisect_left, bisect_right

from valor.model import Fact

# What the report calls them: «combined financial statements» (also «combined and consolidated»), «combined
# accounts» (but not the receivables and payables of a balance sheet) or a carve-out form.
_PHRASE = re.compile(
    r"\b(?:combined\s+(?:and\s+consolidated\s+)?(?:financial\s+statements|accounts(?!\s+(?:receivable|payable)))"
    r"|carve-?d?[\s-]?out\s+financial\s+statements)\b", re.IGNORECASE)
# A year the way a report names its own: «fiscal year 2023», «Fiscal 2023», «FY2023», «FY23», «financial
# year 2023», or «year(s) ended August 31, 2023» / «years ended 31 August 2023 and 2022». A bare year is
# never a token: it is the year of a filing date, of a prospectus, of anything.
_DATE = r"(?:[A-Za-z]+\s+\d{1,2},?\s+|\d{1,2}\s+[A-Za-z]+\s+)"
_FISCAL = re.compile(r"\b(?:fiscal(?:\s+year)?|financial\s+year|FY)\s*(20\d\d)\b", re.IGNORECASE)
_FISCAL_SHORT = re.compile(r"\bFY\s*(\d\d)\b", re.IGNORECASE)
_ENDED = re.compile(rf"\byears?\s+ended\s+{_DATE}(20\d\d)\b(?:\s+and\s+(?:{_DATE})?(20\d\d)\b)?",
                    re.IGNORECASE)
# A full stop or a semicolon after a word or a number closes the clause; «N.V. prepared» does not.
_CLAUSE_END = re.compile(r"(?<=[a-z0-9]{3})[.;]\s", re.IGNORECASE)
_NEAR = 100  # characters between the phrase and the year: one clause
_BEHIND = 3  # characters of the phrase or the year the clause-end test looks back over


def _tokens(flat: str) -> list[tuple[int, int, list[tuple[str, int]]]]:
    found = []
    for m in _FISCAL.finditer(flat):
        found.append((m.start(), m.end(), [("fiscal", int(m.group(1)))]))
    for m in _FISCAL_SHORT.finditer(flat):
        found.append((m.start(), m.end(), [("fiscal", 2000 + int(m.group(1)))]))
    for m in _ENDED.finditer(flat):
        found.append((m.start(), m.end(), [("ended", int(g)) for g in m.groups() if g]))
    return found


def combined_reading(text: str) -> tuple[set[tuple[str, int]], int]:
    """``({("fiscal", 2023), ("ended", 2023)}, unread)``: the years named in the same clause as a phrase,
    and how many phrases have no year read next to them (the reader is told, never guessed for)."""
    flat = re.sub(r"\s+", " ", text)
    phrases = [(m.start(), m.end()) for m in _PHRASE.finditer(flat)]
    starts, ends = [s for s, _ in phrases], [e for _, e in phrases]
    years: set[tuple[str, int]] = set()
    read: set[int] = set()

    def clause(a: int, b: int) -> bool:  # flat[a:b] is within one clause (the nearest phrase is enough:
        return b - a <= _NEAR and not _CLAUSE_END.search(flat[max(a - _BEHIND, 0):b])  # a farther one
        # has the gap of a nearer one inside its own)

    for start, end, named in _tokens(flat):
        i = bisect_right(ends, start) - 1  # the last phrase that ends before the year
        j = bisect_left(starts, end)  # the first phrase that starts after it
        for index, ok in ((i, i >= 0 and clause(ends[i], start)),
                          (j, j < len(phrases) and clause(end, starts[j]))):
            if ok:
                read.add(index)
                years.update(named)
    return years, len(phrases) - len(read)


def names(fact: Fact, years: set[tuple[str, int]]) -> bool:
    """The text names the year of ``fact`` by the engine's fiscal-year label (decision 0002) or by the
    calendar year its period ends in: a company with a year-end from January to March may use either,
    and the candidate is only ever the one comparative, so the other reading cannot reach another year."""
    return any(n in (fact.fiscal_year, int(fact.period_end[:4])) for _, n in years)
