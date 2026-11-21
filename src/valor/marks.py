"""The marks printed beside every figure: the XBRL ones, the market mark and the PDF ones (Plan 6)."""

from __future__ import annotations

import re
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
    "Q": "market data (a quote, a rate, or a figure computed with one)",
    "P": "PDF figure, checked: the identities, the comparative of the next report and the overlap "
         "with ESEF",
    "P½": "PDF figure, partly checked: a check could not look at it (no overlap with ESEF to "
          "compare, or an interim report)",
    "P¹": "PDF figure read once: no later report confirms it yet",
    "E": "estimate",
    "J": "judgement (override or judged mapping)", "R": "restated by a later filing",
    "G": "minorities gate not checked", "S": "per-share basis of a restatement unknown",
    "N": "not re-reported, under this line's concepts, by the latest filing that presents this year: "
         "it may now sit inside another line, or be tagged under another concept",
    "M": "average across a change of accounting basis (the opening balance is on the old basis)",
    "C": "carve-out: a year from combined (carve-out) statements, from before the separation, "
         "not a standalone year",
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}

# The same legend in Spanish, as the PDF report prints it on its summary page (the report is in Spanish;
# ``valor accounts --table`` keeps the English one). Same keys, same order.
LEGEND_ES = {
    "✓": "XBRL oficial", "✓!": "oficial, su estado no cumple una identidad contable",
    "Q": "dato de mercado (una cotización, un tipo de cambio o una cifra calculada con ellos)",
    "P": "cifra de PDF comprobada: identidades, comparativo del informe siguiente y solapamiento con ESEF",
    "P½": "cifra de PDF comprobada en parte: una comprobación no pudo mirarla (sin solapamiento con ESEF "
          "o informe intermedio)",
    "P¹": "cifra de PDF leída una sola vez: ningún informe posterior la confirma todavía",
    "E": "estimación", "J": "juicio (override o mapeo por criterio)",
    "R": "reexpresada por un informe posterior", "G": "puerta de minoritarios sin comprobar",
    "S": "base por acción de una reexpresión desconocida",
    "N": "no vuelta a informar, con los conceptos de esta línea, por el último informe que presenta "
         "el año: puede estar ahora dentro de otra línea o con otro concepto",
    "M": "media a caballo de un cambio de base contable (el saldo inicial está en la base anterior)",
    "C": "carve-out: un año de cuentas combinadas (carve-out), anteriores a la separación, "
         "no de un año independiente",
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


# What a PDF figure's status prints in place of ✓: P checked · P½ partly checked · P¹ read once. After a
# quote's Q the state stays (``QP½``: a market ratio over a PDF balance is no stronger than it).
PDF_MARK = {Status.PDF_CHECKED: "P", Status.PDF_CHECKED_PARTIAL: "P½", Status.PDF_SINGLE: "P¹"}

# The letters after the base, in this order (the order the legend prints them): E estimate · J
# judgement · R restated · G minorities gate not checked · S per-share basis unknown · N not in the
# latest presentation · M average across a basis break · C carve-out.
_SUFFIX = ((Flag.ESTIMATE, "E"), (Flag.JUDGEMENT, "J"), (Flag.RESTATED, "R"),
           (GATE_UNCHECKED, "G"), (BASIS_UNKNOWN, "S"), (Flag.NOT_IN_LATEST_PRESENTATION, "N"),
           (Flag.BASIS_BREAK, "M"), (Flag.CARVE_OUT, "C"))
# One mark apart: ``Q!`` and ``✓!`` carry their bang, ``P½`` and ``P¹`` their second character.
_MARK_PART = re.compile(r"Q!?|✓!?|P[½¹]?|—|[EJRGSNMC]")


def mark_of(value: Decimal | None, status: Status, flags: Collection[str]) -> str:
    """The mark of a figure or of a metric: the base (✓ · ✓! · P · P½ · P¹ · Q · Q! for a figure that
    depends on a quote, and then the state of a PDF one: ``QP½``) then the letters its flags ask for.
    A metric's flags are the union of its inputs'."""
    if value is None:
        return NO_VALUE
    inconsistent = status == Status.OFFICIAL_INCONSISTENT
    pdf = PDF_MARK.get(status, "")
    if MARKET in flags:
        base = ("Q!" if inconsistent else "Q") + pdf
    else:
        base = pdf or {Status.OFFICIAL: "✓", Status.OFFICIAL_INCONSISTENT: "✓!"}.get(status, NO_VALUE)
    return base + "".join(letter for flag, letter in _SUFFIX if flag in flags)


def split_mark(mark: str) -> list[str]:
    """The marks of a figure one by one (``QP½`` is Q and P½, not Q, P and a stray ½)."""
    return _MARK_PART.findall(mark)


def mark(fact: Fact) -> str:
    """The mark of a stored figure (see ``mark_of``)."""
    return mark_of(fact.value, fact.status, caveats(fact))


def legend(marks: Iterable[str]) -> str:
    """One line explaining only the marks that appear in ``marks`` (nothing if there are none)."""
    used: set[str] = set()
    for m in marks:
        for part in split_mark(m):
            used.add(part)
            if part == "Q!":  # a quote on a statement that fails an identity: explain both
                used.update({"Q", "✓!"})
    if not used:
        return ""
    return "Marks: " + " · ".join(f"{k} {v}" for k, v in LEGEND.items() if k in used)
