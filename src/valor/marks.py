"""The marks printed beside every figure (XBRL-era subset; PDF and market marks come later)."""

from __future__ import annotations

from valor.model import Fact, Flag, Status

NO_VALUE = "—"


def _basis_unknown(fact: Fact) -> bool:
    """A restatement whose original (or an intermediate value) sits in a split's bracket: its
    per-share basis could not be told, so it is shown as printed and never guessed."""
    detail = fact.detail or {}
    return bool(detail.get("original_basis_unknown")
                or any(h.get("basis_unknown") for h in detail.get("history", ())))


def mark(fact: Fact) -> str:
    """✓ official XBRL · ✓! official but its statement fails an identity · — no value.

    Letters after it say what the figure carries, in this order: E estimate · J judgement (an
    override, or a mapping that is itself a judgement) · R restated by a later filing · G a
    minorities gate that could not be looked up for the year (``detail.gate_unchecked``: most
    filers have no minorities, so the figure is kept, but it may be the parent's share) · B a
    restatement whose per-share basis is unknown (``detail.history``)."""
    if fact.value is None:
        return NO_VALUE
    base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(fact.status, NO_VALUE)
    suffix = ""
    if Flag.ESTIMATE in fact.flags:
        suffix += "E"
    if Flag.JUDGEMENT in fact.flags:
        suffix += "J"
    if Flag.RESTATED in fact.flags:
        suffix += "R"
    if (fact.detail or {}).get("gate_unchecked"):
        suffix += "G"
    if _basis_unknown(fact):
        suffix += "B"
    return base + suffix
