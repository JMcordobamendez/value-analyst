"""The marks printed beside every figure (XBRL-era subset; PDF and market marks come later)."""

from __future__ import annotations

from valor.model import Fact, Flag, Status

NO_VALUE = "—"


def mark(fact: Fact) -> str:
    """✓ official XBRL · ✓! official but its statement fails an identity · J judgement · —."""
    if fact.value is None:
        return NO_VALUE
    base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(fact.status, NO_VALUE)
    suffix = ""
    if Flag.ESTIMATE in fact.flags:
        suffix += "E"
    if Flag.JUDGEMENT in fact.flags:
        suffix += "J"
    return base + suffix
