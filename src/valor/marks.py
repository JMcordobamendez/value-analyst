"""The marks printed beside every figure (XBRL-era subset; PDF and market marks come later)."""

from __future__ import annotations

from collections.abc import Iterable

from valor.model import Fact, Flag, Status

NO_VALUE = "—"
# What each mark says, in the order the legend prints them (``valor accounts --table``).
LEGEND = {
    "✓": "official XBRL", "✓!": "official, its statement fails an identity", "E": "estimate",
    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
    "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
    "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
         "it may now sit inside another line, or be tagged under another concept",
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}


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
    filers have no minorities, so the figure is kept, but it may be the parent's share) · S a
    restatement whose per-share basis is unknown (``detail.history``) · N the newest annual filing
    that presents the year no longer reports the line (it may now sit inside another line)."""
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
        suffix += "S"
    if Flag.NOT_IN_LATEST_PRESENTATION in fact.flags:
        suffix += "N"
    return base + suffix


def legend(marks: Iterable[str]) -> str:
    """One line explaining only the marks that appear in ``marks`` (nothing if there are none)."""
    used: set[str] = set()
    for m in marks:
        if m == NO_VALUE:
            used.add(NO_VALUE)
            continue
        base = "✓!" if m.startswith("✓!") else "✓"
        used.add(base)
        used.update(m[len(base):])
    if not used:
        return ""
    return "Marks: " + " · ".join(f"{k} {v}" for k, v in LEGEND.items() if k in used)
