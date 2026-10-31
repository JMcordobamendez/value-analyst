"""Is a company outside the SEC a financial company? Read from its own consolidated statements.

The SEC gives a SIC code; ESEF and GLEIF give none. What a bank, an insurer or a property company is
cannot hide is on the face of its statements: the IFRS elements of ``data/financial_concepts.toml``.
A false positive stops the analysis with the concept that caused it (said, never silent); a false
negative (a bank tagging only extensions) is what the skill's first look at the business catches.
"""

from __future__ import annotations

import tomllib
from collections.abc import Iterable
from decimal import Decimal
from importlib import resources

from valor.sec.facts import RawFact


def _table() -> dict:
    return tomllib.loads(resources.files("valor.data").joinpath("financial_concepts.toml")
                         .read_text(encoding="utf-8"))


def financial_kind(facts: Iterable[RawFact]) -> tuple[str, str] | None:
    """``(kind, evidence)`` when the facts are those of a financial company (bank, insurer,
    real_estate), else None. Only plain facts of the standard taxonomy count; a zero is no evidence."""
    table = _table()
    facts = [f for f in facts if f.concept.startswith("ifrs-full:")]
    for kind in ("bank", "insurer"):
        names = {f"ifrs-full:{c}" for c in table[kind]["concepts"]}
        found = sorted({(f.concept, f.end) for f in facts if f.concept in names and f.value != 0})
        if found:
            concept, end = found[-1]
            return kind, f"{concept} tagged at {end.isoformat()}"
    rule = table["real_estate"]
    share = Decimal(rule["min_share_of_assets"])
    assets = {f.end: f.value for f in facts if f.concept == "ifrs-full:Assets" and f.start is None}
    for f in sorted(facts, key=lambda f: f.end, reverse=True):
        if (f.concept == f"ifrs-full:{rule['concept']}" and f.start is None
                and assets.get(f.end, 0) > 0 and f.value / assets[f.end] >= share):
            return "real_estate", (f"{f.concept} is {f.value / assets[f.end]:.0%} of total assets at "
                                   f"{f.end.isoformat()}")
    return None
