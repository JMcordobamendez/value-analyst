"""The years an ESEF report's own text calls combined (carve-out) financial statements.

The first report after a spin-off gives the year before the listing as its comparative, and says in
its text that those figures come from «combined financial statements» drawn up from the former
parent's books. The XBRL says nothing of it, so the text is the only evidence. A year is told combined
only when the phrase and a year of that very report sit in the same sentence, a few words apart: the
phrase alone also turns up in passing («as included in the listing prospectus filed on 10 January»,
«IFRS 1, Fiscal 2021 combined statements») and «combined» alone is everywhere («combined ratio», «the
combined effect»). A year the text does not name is never guessed: the flag is a mark, and a missing
one is the safe error only if the phrase is read tightly, never loosely.
"""

from __future__ import annotations

import re
from collections.abc import Iterable

from valor.model import Fact

# What the report calls them: «combined financial statements» (the standard word) or the carve-out forms.
_PHRASE = re.compile(
    r"\b(?:combined\s+(?:financial\s+statements|accounts)|carve-?d?[\s-]?out\s+financial\s+statements)\b",
    re.IGNORECASE)
# A year the way a report names its own: «fiscal year 2023», «Fiscal 2023», «FY2023», «financial year 2023»
# (the company's label, matched on the fiscal year) or «year ended August 31, 2023» / «year ended
# 31 August 2023» (the date, matched on the year the period ends). A bare year is never a token: it is
# the year of a filing date, of a prospectus, of anything.
_FISCAL = re.compile(r"\b(?:fiscal(?:\s+year)?|financial\s+year|FY)\s*(20\d\d)\b", re.IGNORECASE)
_ENDED = re.compile(r"\byear\s+ended\s+(?:[A-Za-z]+\s+\d{1,2},?\s+|\d{1,2}\s+[A-Za-z]+\s+)(20\d\d)\b",
                    re.IGNORECASE)
_SENTENCE_END = re.compile(r"(?<=[a-z0-9]{3})\.\s")
_NEAR = 100  # characters between the phrase and the year: one clause


def combined_years(text: str) -> set[tuple[str, int]]:
    """``{("fiscal", 2023), ("ended", 2023)}``: the years named in the same clause as a phrase."""
    flat = re.sub(r"\s+", " ", text)
    phrases = [(m.start(), m.end()) for m in _PHRASE.finditer(flat)]
    found: set[tuple[str, int]] = set()
    for kind, pattern in (("fiscal", _FISCAL), ("ended", _ENDED)):
        for token in pattern.finditer(flat):
            for start, end in phrases:
                gap = flat[end:token.start()] if token.start() >= end else flat[token.end():start]
                if len(gap) <= _NEAR and not _SENTENCE_END.search(gap):
                    found.add((kind, int(token.group(1))))
    return found


def is_combined(fact: Fact, years: Iterable[tuple[str, int]]) -> bool:
    return any((fact.fiscal_year == n) if kind == "fiscal" else (int(fact.period_end[:4]) == n)
               for kind, n in years)
