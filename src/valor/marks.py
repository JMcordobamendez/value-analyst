"""The marks printed beside every figure (XBRL-era subset plus the market mark; PDF marks come later)."""

from __future__ import annotations

from collections.abc import Collection, Iterable
from decimal import Decimal

from valor.model import Fact, Flag, Status

NO_VALUE = "—"
MARKET = "market"  # the flag of a figure that depends on a quote or a rate (not a ``Flag``)
GATE_UNCHECKED = "gate_unchecked"  # the flag G travels in, from ``detail.gate_unchecked``
BASIS_UNKNOWN = "basis_unknown"  # the flag S travels in, from ``_basis_unknown``
# What each mark says, in the order the legend prints them (``valor accounts --table``).
LEGEND = {
    "✓": "official XBRL", "✓!": "official, its statement fails an identity",
    "Q": "market data (a quote, a rate, or a figure computed with one)", "E": "estimate",
    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
    "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
    "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
         "it may now sit inside another line, or be tagged under another concept",
    "M": "average across a change of accounting basis (the opening balance is on the old basis)",
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}

# The same legend in Spanish, as the PDF report prints it on its summary page (the report is in Spanish;
# ``valor accounts --table`` keeps the English one). Same keys, same order.
LEGEND_ES = {
    "✓": "XBRL oficial", "✓!": "oficial, su estado no cumple una identidad contable",
    "Q": "dato de mercado (una cotización, un tipo de cambio o una cifra calculada con ellos)",
    "E": "estimación", "J": "juicio (override o mapeo por criterio)",
    "R": "reexpresada por un informe posterior", "G": "puerta de minoritarios sin comprobar",
    "S": "base por acción de una reexpresión desconocida",
    "N": "no vuelta a informar, con los conceptos de esta línea, por el último informe que presenta "
         "el año: puede estar ahora dentro de otra línea o con otro concepto",
    "M": "media a caballo de un cambio de base contable (el saldo inicial está en la base anterior)",
    NO_VALUE: "sin valor (el motivo, en la nota al pie)",
}


def _basis_unknown(fact: Fact) -> bool:
    """A restatement whose original (or an intermediate value) sits in a split's bracket: its
    per-share basis could not be told, so it is shown as printed and never guessed."""
    detail = fact.detail or {}
    return bool(detail.get("original_basis_unknown")
                or any(h.get("basis_unknown") for h in detail.get("history", ())))


def caveats(fact: Fact) -> frozenset[str]:
    """What a figure carries toward whatever is computed from it: its flags, and the two caveats
    that Plan 1 keeps in ``detail`` (G, S) as flags of their own."""
    out: set[str] = set(fact.flags)
    if (fact.detail or {}).get("gate_unchecked"):
        out.add(GATE_UNCHECKED)
    if _basis_unknown(fact):
        out.add(BASIS_UNKNOWN)
    return frozenset(out)


# The letters after the base, in this order (the order the legend prints them): E estimate · J
# judgement · R restated · G minorities gate not checked · S per-share basis unknown · N not in the
# latest presentation · M average across a basis break.
_SUFFIX = ((Flag.ESTIMATE, "E"), (Flag.JUDGEMENT, "J"), (Flag.RESTATED, "R"),
           (GATE_UNCHECKED, "G"), (BASIS_UNKNOWN, "S"), (Flag.NOT_IN_LATEST_PRESENTATION, "N"),
           (Flag.BASIS_BREAK, "M"))


def mark_of(value: Decimal | None, status: Status, flags: Collection[str]) -> str:
    """The mark of a figure or of a metric: the base (✓ · ✓! · Q · Q! for a figure that depends on a
    quote) then the letters its flags ask for. A metric's flags are the union of its inputs'."""
    if value is None:
        return NO_VALUE
    inconsistent = status == Status.OFFICIAL_INCONSISTENT
    if MARKET in flags:
        base = "Q!" if inconsistent else "Q"
    else:
        base = {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(status, NO_VALUE)
    return base + "".join(letter for flag, letter in _SUFFIX if flag in flags)


def mark(fact: Fact) -> str:
    """The mark of a stored figure (see ``mark_of``)."""
    return mark_of(fact.value, fact.status, caveats(fact))


def legend(marks: Iterable[str]) -> str:
    """One line explaining only the marks that appear in ``marks`` (nothing if there are none)."""
    used: set[str] = set()
    for m in marks:
        if m == NO_VALUE:
            used.add(NO_VALUE)
            continue
        inconsistent = m[1:2] == "!"
        used.add("Q" if m[0] == "Q" else ("✓!" if inconsistent else "✓"))
        if m[0] == "Q" and inconsistent:
            used.add("✓!")  # a quote on a statement that fails an identity: explain both
        used.update(m[2:] if inconsistent else m[1:])
    if not used:
        return ""
    return "Marks: " + " · ".join(f"{k} {v}" for k, v in LEGEND.items() if k in used)
