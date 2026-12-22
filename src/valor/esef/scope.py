"""Is a company outside the SEC a financial company? Read from its own consolidated statements.

The SEC gives a SIC code; ESEF and GLEIF give none. What a bank or an insurer is cannot hide is on the
face of its statements: the IFRS elements of ``data/financial_concepts.toml``. A property company is not
refused: ``realestate.py`` tells its kind.
A false positive stops the analysis with the concept that caused it (said, never silent); a false
negative (a bank tagging only extensions) is what the skill's first look at the business catches.
Known false positive, with no override: an industrial whose captive finance arm tags bank elements
(e.g. LoansAndAdvancesToCustomers) stops as a bank. Only the latest balance sheet date is read, so a
bank line of an old year does not flag a company that no longer has it.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from importlib import resources

from valor.sec.facts import RawFact


def _table() -> dict:
    return tomllib.loads(resources.files("valor.data").joinpath("financial_concepts.toml")
                         .read_text(encoding="utf-8"))


def financial_kind(facts: Iterable[RawFact]) -> tuple[str, str] | None:
    """``(kind, evidence)`` when the facts are those of a financial company (bank, insurer), else None.
    Only plain facts of the standard taxonomy count; a zero is no evidence. Only the latest balance sheet
    date (that of the latest instant Assets fact, else the latest fact) is read."""
    table = _table()
    facts = [f for f in facts if f.concept.startswith("ifrs-full:")]
    if not facts:
        return None
    dates = [f.end for f in facts if f.concept == "ifrs-full:Assets" and f.start is None]
    latest = max(dates or [f.end for f in facts])
    facts = [f for f in facts if f.end == latest]
    for kind in ("bank", "insurer"):
        names = {f"ifrs-full:{c}" for c in table[kind]["concepts"]}
        found = sorted({(f.end, f.concept) for f in facts if f.concept in names and f.value != 0})
        if found:
            end, concept = found[-1]
            return kind, f"{concept} tagged at {end.isoformat()}"
    return None
