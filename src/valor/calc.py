"""Metric values and the one way to combine them.

A ``Val`` is a number or a null with its status, flags, the reason for a null, notes and the
stored figures it came from (``inputs``). ``calc`` is the only place where figures are combined:
a null input gives a null result that names the input, a denominator at or below zero gives
``not_meaningful``, the status is the weakest of the inputs' and the flags are their union. There
is no path that fills a gap with an estimate; the only zero that is assumed is the one the spec
asks for (``Grid.opt``), and it carries a note.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass, field, replace
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from valor.breaks import NAMED, PER_SHARE_LINES, PERIMETER, began, between, events_for, on_new_basis
from valor.chart import Chart, load_chart
from valor.kinds import KindSpec
from valor.kinds import spec as kind_spec
from valor.marks import MARKET, caveats, mark_of
from valor.model import (
    FILING_MISSING,
    INSUFFICIENT_HISTORY,
    NO_FILING_FOR_YEAR,
    NOT_TAGGED,
    RESTATED_BASIS,
    Fact,
    Flag,
    Source,
    Status,
)

if TYPE_CHECKING:
    from valor.realestate import Kind

__all__ = ["ASSUMED_ZERO", "DERIVED_IDENTITY", "DERIVED_SUM", "LABEL_COLLISION", "MARKET", "Grid",
           "NotMeaningful", "Val", "assumed_zero", "calc", "derived_note", "div", "from_fact", "missing",
           "signed", "weakest"]

# year -> measure -> the entry ``printed.PrintedMeasure.as_entry`` gives (``valor printed-measure``)
Printed = Mapping[int | str, Mapping[str, Mapping[str, Any]]]

# The note of a line the filer does not tag, taken as 0 (``Grid.opt``).
ASSUMED_ZERO = "assumed_zero:"
# The notes of a figure the engine computed from the filer's other lines (``detail.derived`` of the
# stored fact): by an accounting identity (total liabilities, gross profit, net profit) or as a sum
# of balance-sheet rows (short-term debt). Every figure built from one inherits the note.
DERIVED_IDENTITY = "derived:identity"
DERIVED_SUM = "derived:sum"

# The year a label collision displaced (Plan 1 leaves it ``missing``/``no_filing_for_year`` with
# ``detail.label_collision``): a hole in the middle of the series, not a short history.
LABEL_COLLISION = "label_collision"

# From the most to the least trusted among the statuses a figure with a value can have.
STRENGTH = (Status.OFFICIAL, Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE,
            Status.OFFICIAL_INCONSISTENT)


def signed(entry: Mapping[str, Any]) -> Decimal:
    """The figure of a recorded measure with the sign ``--effect`` gave it (never the one of a tag or of the
    page): + raises, - lowers, 0 absent. A figure with no effect is itself."""
    if entry["effect"] == "absent":
        return Decimal(0)
    value = Decimal(entry["value"])
    return -value if entry["effect"] == "lowers" else value


def weakest(statuses: Iterable[Status]) -> Status:
    return max(statuses, key=STRENGTH.index)


def mixed(bases: Iterable[tuple[str, int, bool | None, str]]) -> str | None:
    """``accounting_break_<id>:<year>`` when the figures behind one are, or may be, on two standards: those of
    a report nobody knows are on one same standard, whichever it is, and on no other report's for certain."""
    sides: dict[str, list[tuple[int, bool | None, str]]] = {}
    for break_id, year, side, report in bases:
        sides.setdefault(break_id, []).append((year, side, report))
    for break_id, found in sorted(sides.items()):
        known = {side for _, side, _ in found if side is not None}
        unknown = {report for _, side, report in found if side is None}
        if len(known) == 2 or (unknown and (known or len(unknown) > 1)):
            return f"accounting_break_{break_id}:{max(year for year, side, _ in found if not side) + 1}"
    return None


class NotMeaningful(Exception):
    """Raised inside a formula: the figure exists but means nothing (denominator ≤ 0...)."""

    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def div(numerator: Decimal, denominator: Decimal, what: str) -> Decimal:
    if denominator <= 0:
        raise NotMeaningful(f"denominator<=0:{what}")
    return numerator / denominator


def _union(*groups: Iterable[Any]) -> tuple[Any, ...]:
    return tuple(dict.fromkeys(x for group in groups for x in group))


@dataclass(frozen=True)
class Val:
    name: str  # e.g. "roce@2023"
    value: Decimal | None
    status: Status
    reason: str | None = None
    flags: frozenset[str] = frozenset()
    notes: tuple[str, ...] = ()
    inputs: tuple[str, ...] = ()
    detail: Mapping[str, Any] = field(default_factory=dict)
    # (change of standard, fiscal year, on the new basis or None: not known, report) of every stored figure
    # behind this one; not printed
    bases: frozenset[tuple[str, int, bool | None, str]] = frozenset()

    @property
    def mark(self) -> str:
        return mark_of(self.value, self.status, self.flags)

    def as_dict(self) -> dict[str, Any]:
        out: dict[str, Any] = {"value": self.value, "status": str(self.status), "mark": self.mark}
        if self.reason:
            out["reason"] = self.reason
        if self.flags:
            out["flags"] = sorted(str(f) for f in self.flags)
        if self.notes:
            out["notes"] = list(self.notes)
        if self.inputs:
            out["inputs"] = list(self.inputs)
        if self.detail:
            out["detail"] = dict(self.detail)
        return out


def _displaced(fact: Fact) -> bool:
    return fact.reason == NO_FILING_FOR_YEAR and LABEL_COLLISION in (fact.detail or {})


def from_fact(fact: Fact, name: str | None = None) -> Val:
    name = name or f"{fact.line_item}@{fact.fiscal_year}"
    if _displaced(fact):
        return Val(name, None, fact.status, LABEL_COLLISION, caveats(fact),
                   detail={LABEL_COLLISION: fact.detail[LABEL_COLLISION]})
    how = (fact.detail or {}).get("derived")
    derived = (derived_note(str(how)),) if how and fact.value is not None else ()
    netted = (fact.detail or {}).get("debt_note")  # debtsigns: an overridden total less its current debt
    if netted and fact.value is not None:
        derived = (*derived, str(netted))
    said = (fact.detail or {}).get("candidate_note")  # what the concept the figure was read from is
    if said and fact.value is not None:
        derived = (*derived, str(said))
    return Val(name, fact.value, fact.status, fact.reason, caveats(fact), notes=derived,
               inputs=(f"{fact.line_item}@{fact.fiscal_year}",) if fact.value is not None else ())


def missing(name: str, reason: str, status: Status = Status.MISSING) -> Val:
    return Val(name, None, status, reason)


def assumed_zero(name: str, what: str, status: Status = Status.OFFICIAL) -> Val:
    """A zero the engine puts in where the filer gave nothing. In a year only a PDF reports, the zero is
    no stronger than the year's weakest figure (``Grid.opt``): it is never an official one."""
    return Val(name, Decimal(0), status, notes=(f"{ASSUMED_ZERO}{what}",))


def derived_note(how: str) -> str:
    """The note of a derived figure, from how the engine derived it. A derivation this does not know is
    an error, not a guess: it would be printed as something it is not."""
    if how.startswith("accounting identity"):
        return DERIVED_IDENTITY
    if how.startswith("sum of "):
        return DERIVED_SUM
    raise ValueError(f"unknown derivation: {how!r}")


def _null_from(name: str, culprit: Val) -> Val:
    """The null result of a formula one of whose inputs is null: the root cause, named once."""
    reason = culprit.reason or ""
    if culprit.status == Status.NOT_MEANINGFUL:
        if reason.startswith("input_not_meaningful:"):
            return Val(name, None, Status.NOT_MEANINGFUL, reason)
        return Val(name, None, Status.NOT_MEANINGFUL,
                   f"input_not_meaningful:{culprit.name}({reason})")
    if reason.startswith((INSUFFICIENT_HISTORY, "missing_input:", f"{LABEL_COLLISION}:",
                          f"{FILING_MISSING}:")):
        return Val(name, None, Status.MISSING, reason)
    if reason == LABEL_COLLISION:
        return Val(name, None, Status.MISSING, f"{LABEL_COLLISION}:{culprit.name}")
    if reason == FILING_MISSING:
        return Val(name, None, Status.MISSING, f"{FILING_MISSING}:{culprit.name}")
    if reason == NO_FILING_FOR_YEAR:
        return Val(name, None, Status.MISSING, f"{INSUFFICIENT_HISTORY}:{culprit.name}")
    return Val(name, None, Status.MISSING, f"missing_input:{culprit.name}({reason})")


def calc(name: str, fn: Callable[..., Decimal], *inputs: Val, flags: Iterable[str] = (),
         notes: Iterable[str] = (), detail: Mapping[str, Any] | None = None) -> Val:
    for v in inputs:
        if v.value is None:
            return _null_from(name, v)
    shared: dict[str, Any] = {
        "flags": frozenset(flags).union(*(v.flags for v in inputs)),
        "notes": _union(*(v.notes for v in inputs), notes),
        "inputs": _union(*(v.inputs for v in inputs)),
    }
    bases = frozenset().union(*(v.bases for v in inputs))
    if reason := mixed(bases):  # never a mean, a growth or a ratio over figures of two standards
        return Val(name, None, Status.MISSING, reason, shared["flags"], inputs=shared["inputs"])
    try:
        value = fn(*(v.value for v in inputs))
    except NotMeaningful as exc:
        return Val(name, None, Status.NOT_MEANINGFUL, exc.reason, **shared)
    if not isinstance(value, Decimal) or not value.is_finite():
        # a float, an int or a NaN would print as a checked figure: a bug in the formula, not a gap
        raise TypeError(f"{name}: the formula must give a finite Decimal, not {value!r}")
    status = weakest(v.status for v in inputs) if inputs else Status.OFFICIAL
    return Val(name, value, status, detail=dict(detail or {}), bases=bases, **shared)


class Grid:
    """The annual figures of one company: lookups by chart line and fiscal year."""

    def __init__(self, facts: Iterable[Fact], basis_events: Sequence[Mapping[str, Any]] = (),
                 chart: Chart | None = None, *, standard: str | None = None,
                 possible_adjustments: Mapping[str, Sequence[Mapping[str, str]]] | None = None,
                 kind: Kind | None = None, printed: Printed | None = None,
                 raw: Mapping[str, Mapping[str, str]] | None = None, conditions: Collection[str] = (),
                 reports: Mapping[str, int] | None = None,
                 insurance: Mapping[str, Mapping[str, str | None]] | None = None):
        annual = [f for f in facts if Flag.INTERIM not in f.flags]
        self._facts: dict[tuple[str, int], Fact] = {}
        for f in annual:
            key = (f.line_item, f.fiscal_year)
            if key in self._facts:  # which of two figures wins must never depend on the order given
                raise ValueError(f"two figures for {f.line_item}@{f.fiscal_year}")
            self._facts[key] = f
        self._chart = chart
        self.standard = standard  # "ifrs-full", "us-gaap" or None: the company's, not a line's
        self.kind = kind  # ``realestate.kind_in``; None reads as general
        self._printed = {int(year): entries for year, entries in (printed or {}).items()}
        # ``company.detail["real_estate"]``: year -> concept -> figure, tags no chart line holds
        self.raw = {int(year): figures for year, figures in (raw or {}).items()}
        # ``company.detail["insurance"]``: year -> concept -> figure; None: two figures that differ
        self.insurance = {int(year): figures for year, figures in (insurance or {}).items()}
        # fiscal year -> the concepts of its filings no line reads whose name may be an adjustment (A1)
        self._possible = {int(year): [dict(e) for e in entries]
                          for year, entries in (possible_adjustments or {}).items()}
        # a year only a PDF reports: the weakest state of its figures, which an assumed zero takes
        self._pdf_years: dict[int, Status] = {}
        by_year: dict[int, list[Fact]] = {}
        for f in annual:
            if f.value is not None:
                by_year.setdefault(f.fiscal_year, []).append(f)
        for year, valued in by_year.items():
            if all(f.source == Source.PDF for f in valued):
                self._pdf_years[year] = weakest(f.status for f in valued)
        covered = {f.fiscal_year for f in annual
                   if f.reason != NO_FILING_FOR_YEAR or _displaced(f)}
        self.years: list[int] = sorted(covered)  # the years with a report
        self.first_year: int | None = self.years[0] if self.years else None
        self.events = [dict(e) for e in basis_events]
        self._reports = dict(reports or {})  # report -> the year its fiscal year began (``breaks``)
        if self.years and kind is not None:  # ``conditions``: what of the company a change needs to move it
            self.events += [e for e in events_for(kind.kind, self.years[-1], conditions)
                            # a filer under US GAAP has none of the changes of IFRS
                            if not (standard == "us-gaap" and e["id"].startswith("ifrs"))]
        self._ends: dict[int, str] = {}
        self._starts: dict[int, str] = {}
        for f in annual:  # a year displaced by a label collision has no figure, hence no date
            if f.reason != NO_FILING_FOR_YEAR:
                self._ends[f.fiscal_year] = max(self._ends.get(f.fiscal_year, f.period_end),
                                                f.period_end)
            if f.period_start is not None:
                self._starts[f.fiscal_year] = min(self._starts.get(f.fiscal_year, f.period_start),
                                                  f.period_start)
        self._reaches: dict[str, int] = {}  # report -> when the last of its years began
        read = [(f.document, f.fiscal_year) for f in annual if f.value is not None]
        read += [(entry.get("pdf_sha256"), year) for year, entries in self._printed.items()
                 for entry in entries.values()]
        for document, year in read:
            opened = self._opened(year)
            for report in (document or "").split(", "):
                self._reaches[report] = max(opened, self._reaches.get(report, opened))

    def _absent(self, line: str, year: int) -> Val:
        outside = self.first_year is None or not self.years[0] <= year <= self.years[-1]
        return missing(f"{line}@{year}", NO_FILING_FOR_YEAR if outside else NOT_TAGGED)

    def has_row(self, line: str, year: int) -> bool:
        """A figure or a gap is stored for this line and year."""
        return (line, year) in self._facts

    def v(self, line: str, year: int) -> Val:
        if self._chart is None:
            self._chart = load_chart()
        if line not in self._chart.ids():  # a typo must fail loudly, never read as a gap or a zero
            raise KeyError(f"unknown chart line: {line}")
        fact = self._facts.get((line, year))
        if fact is None:
            return self._absent(line, year)
        found = from_fact(fact)
        if found.reason == NO_FILING_FOR_YEAR and self.years and self.years[0] < year < self.years[-1]:
            # no report for a year between two that have one: a report is missing, not a short history
            return Val(found.name, None, found.status, FILING_MISSING)
        if found.value is None:
            return found
        bases = self.bases(line, year, fact.document)
        if reason := mixed(bases):  # derived from figures of two reports on two standards
            return missing(found.name, reason)
        return replace(found, bases=bases)

    def _opened(self, year: int) -> int:
        """The year in which the fiscal year ``year`` began: its label, unless its close says otherwise."""
        end = self._ends.get(year)
        return year if end is None else began(end)

    def bases(self, line: str, year: int, document: str | None = None
              ) -> frozenset[tuple[str, int, bool | None, str]]:
        """On which side of each change of standard that moves ``line`` a figure read in ``document`` is. A
        derived figure names several reports."""
        reports = document.split(", ") if document else [f"{line}@{year}"]
        moved = [e for e in self.events if "standard" in e and line in e["lines"]]
        begun, reaches = self._reports.get, self._reaches.get
        opened = self._opened(year)
        return frozenset(
            (e["id"], year, on_new_basis(e["standard"], year, begun(of), reaches(of), opened), of)
            for e in moved for of in reports)

    def period_end(self, year: int) -> str | None:
        """The balance sheet date of a fiscal year, as the filer's own label gives it."""
        return self._ends.get(year)

    def period_start(self, year: int) -> str | None:
        """The first day of a fiscal year as its duration figures give it (the earliest start
        among them), or ``None`` when it has none."""
        return self._starts.get(year)

    def tagged(self, line: str, year: int) -> bool:
        return self.v(line, year).value is not None

    def alternatives(self, line: str, year: int) -> list[Decimal]:
        """The values a figure in conflict chose between (none for any other figure)."""
        self.v(line, year)  # a typo must fail loudly
        fact = self._facts.get((line, year))
        found = (fact.detail or {}).get("alternatives", []) if fact is not None else []
        return [Decimal(a["value"]) for a in found]

    def concept(self, line: str, year: int) -> str | None:
        """The concept a figure was read from; None when there is no fact (a gap has no concept)."""
        self.v(line, year)  # a typo must fail loudly, never read as "no concept" (see ``v``)
        fact = self._facts.get((line, year))
        return None if fact is None else fact.concept

    def detail(self, line: str, year: int) -> Mapping[str, Any]:
        """The stored detail of a figure (empty when there is no fact)."""
        self.v(line, year)  # a typo must fail loudly
        fact = self._facts.get((line, year))
        return {} if fact is None else fact.detail or {}

    @property
    def spec(self) -> KindSpec:
        """What the kind of the company answers (``valor.kinds``); without one, a general company's."""
        return kind_spec(self.kind.kind if self.kind is not None else None)

    def recorded(self, measure: str, year: int) -> Mapping[str, Any] | None:
        """The entry in force of a printed measure for a year, or None."""
        return self._printed.get(year, {}).get(measure)

    def possible(self, y: int, term: str) -> list[str]:
        """The concepts of year ``y`` that no line reads and whose name says they may be of ``term``."""
        return [e["concept"] for e in self._possible.get(y, ()) if e["term"] == term]

    def opt(self, line: str, year: int) -> Val:
        """The figure, or 0 for a line the filer does not tag (the spec: "tratada como 0").
        A year with no filing, a conflict or an unmapped concept is still a gap, never a zero. A
        line that is not in the chart is a typo and raises ``KeyError`` (so does ``v``)."""
        found = self.v(line, year)
        if found.value is None and found.reason == NOT_TAGGED:
            return assumed_zero(found.name, f"{line}@{year}", self._pdf_years.get(year, Status.OFFICIAL))
        return found

    def _known(self, lines: Sequence[str]) -> None:
        """A mistyped name must fail loudly, as in ``v``: here it would read as a series nothing cuts."""
        from valor.printed import catalogue  # both import this module
        from valor.realestate import RAW_SIGNS  # the tags a restatement may name, with no chart line

        if self._chart is None:
            self._chart = load_chart()
        if unknown := set(lines) - set(self._chart.ids()) - NAMED - set(catalogue()) - RAW_SIGNS:
            raise KeyError(f"unknown line: {', '.join(sorted(unknown))}")

    def crossed(self, start: int, end: int, lines: Sequence[str]) -> str | None:
        """``restated_basis:<year>`` when a change that restated ``lines`` leaves the figure of ``start`` as
        it was published and that of ``end`` restated, and ``accounting_break_<id>:<year>`` when a change of
        ``valor.breaks`` does: no mean or growth is computed between the two."""
        self._known(lines)
        for e in self.events:
            if (e["id"] == RESTATED_BASIS and start < e["first_fiscal_year"] <= end
                    and set(lines) & set(e["lines"])):
                return f"{RESTATED_BASIS}:{e['first_fiscal_year']}"
        for e, first in self._cuts(start, end, lines):
            return f"accounting_break_{e['id']}:{first}"
        return None

    def _read(self, line: str, year: int) -> tuple[bool, str | None]:
        """Whether ``line`` has a figure of ``year``, recorded or stored, and the document it was read in."""
        if (entry := self.recorded(line, year)) is not None:
            return True, entry.get("pdf_sha256")
        fact = self._facts.get((line, year))
        given = fact is not None and fact.value is not None
        return given, fact.document if given else None

    def _storable(self, line: str) -> bool:
        """A line of the chart or a printed measure, as against the name of a metric."""
        from valor.printed import catalogue  # imports this module

        return line in set(self._chart.ids()) | set(catalogue())

    def _cuts(self, start: int, end: int, lines: Sequence[str]) -> list[tuple[dict[str, Any], int]]:
        """The events that leave the figures of ``start`` to ``end`` on two bases, each with the first year
        that is all on the new one. A change of standard is asked of every stored figure of ``lines``; a name
        nothing is stored under goes by the years."""
        touched = set(lines)
        out = []
        for e in self.events:
            if not e.get("cut"):
                continue
            if "standard" in e:
                sides: set[tuple[str, int, bool | None, str]] = set()
                for line in touched & set(e["lines"]):
                    read = [(y, document) for y in range(start, end + 1)
                            for given, document in [self._read(line, y)] if given]
                    for y, document in read:
                        sides |= {s for s in self.bases(line, y, document) if s[0] == e["id"]}
                    # a name no figure is stored under goes by the years; a line with no figure is missing,
                    # which its own reason says
                    if not read and not self._storable(line):
                        sides |= {(e["id"], y, y >= e["first_fiscal_year"], "") for y in (start, end)}
                if reason := mixed(sides):
                    out.append((e, int(reason.rpartition(":")[2])))
            elif between(e, start, end) and (
                    touched & set(e["lines"]) or (e.get("every_total") and touched - PER_SHARE_LINES)):
                out.append((e, e["first_fiscal_year"]))
        return out

    def average(self, name: str, year: int, series: Callable[[int], Val],
                lines: Sequence[str], *, across_perimeter: bool = False) -> Val:
        """Mean of the closing balances of ``year - 1`` and ``year``. Flagged ``basis_break``
        when an accounting-basis event that touches ``lines`` starts in ``year``: the opening
        balance is then on the old basis. Across a restated basis or a change that cuts there is no mean: a
        gap. ``across_perimeter`` keeps the mean over a change of perimeter, flagged: the return on equity of
        an insurer alone."""
        self._known(lines)
        cuts = [e for e, _ in self._cuts(year - 1, year, lines)]
        for e in cuts:
            if e["id"] != PERIMETER:
                return missing(name, f"first_year_of_standard:{year}:{e['id']}")
        reason = self.crossed(year - 1, year, lines)
        if reason and not (across_perimeter and reason.startswith(f"accounting_break_{PERIMETER}:")):
            return missing(name, reason)
        crossed = [e for e in self.events
                   if "standard" not in e
                   and (e in cuts or (e["first_fiscal_year"] == year and set(lines) & set(e["lines"])))]
        return calc(name, lambda a, b: (a + b) / 2, series(year - 1), series(year),
                    flags=[Flag.BASIS_BREAK] if crossed else (),
                    notes=[f"basis_break:{e['id']}@{year}" for e in crossed])
