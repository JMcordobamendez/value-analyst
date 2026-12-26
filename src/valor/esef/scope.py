"""Is a company outside the SEC a financial company? Read from its own consolidated statements.

The SEC gives a SIC code; ESEF and GLEIF give none. What a bank or an insurer is cannot hide is on the
face of its statements: the IFRS elements of ``data/financial_concepts.toml``. A property company is not
refused: ``realestate.py`` tells its kind.
Some banks tag only the ``...AtAmortisedCost`` names of their customers' deposits and loans, which are
not on that list because other companies tag them too: they are told by the share of those lines in
``Assets`` (``bank_by_share``).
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


def bank_by_share(facts: Iterable[RawFact]) -> str | None:
    """The evidence when the customers' deposits or loans are a large enough share of ``Assets`` to name a
    bank, else None. Deposits are asked first. Of the two tags of a line the larger share counts, and the
    first one listed when they agree. Only the ``ifrs-full`` figures of the latest ``Assets`` date count, a
    zero is no evidence, and a share is taken between figures of one unit."""
    facts = [f for f in facts if f.value != 0]
    totals = [f for f in facts if f.concept == "ifrs-full:Assets" and f.start is None]
    if not totals:
        return None
    latest = max(f.end for f in totals)
    for line in _table()["bank"]["share"]:
        names = [f"ifrs-full:{c}" for c in line["concepts"]]
        found = [(f.value / total.value, -names.index(f.concept), f.concept, f.value, total.value)
                 for total in totals if total.end == latest
                 for f in facts if f.end == latest and f.concept in names and f.unit == total.unit]
        if found:
            *_, concept, value, assets = max(found)
            part, whole = line["at_least"]
            if value * whole >= assets * part:  # exact: a third has no decimal writing
                return f"{concept} is {value * 100 / assets:.1f} % of Assets at {latest.isoformat()}"
    return None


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
        if kind == "bank" and (share := bank_by_share(facts)):
            return kind, share
    return None
