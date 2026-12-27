"""The common chart of accounts and the versioned concept mapping onto it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field, replace
from importlib import resources
from typing import Any

STATEMENTS = ("is", "bs", "cf")
KINDS = ("flow", "instant")
UNITS = ("currency", "shares", "per_share")


class ChartError(ValueError):
    """The chart or a mapping table is inconsistent."""


@dataclass(frozen=True)
class ChartLine:
    id: str
    statement: str
    kind: str
    unit: str
    label: str
    liquid: bool = False
    # Restricted cash, funds held for clients and the obligations that match them: reported next to
    # cash, never cash, never subtracted in an EV or a net debt; the obligations are not debt.
    client_funds: bool = False


@dataclass(frozen=True)
class Candidate:
    concept: str  # qualified, e.g. "us-gaap:Revenues"
    sign: int = 1
    judgement: bool = False
    # The candidate is usable for a period only when NONE of these concepts is tagged for it (in
    # the newest filing that reports the period). Used where a concept means two things:
    # NetIncomeLoss is "profit" only for a filer with no noncontrolling interest, and "profit
    # attributable to the parent" otherwise. The gate concepts are never candidates of the line.
    unless_tagged: tuple[str, ...] = ()
    # Lower is preferred. The highest-ranked concept a filing tags wins; a lower-ranked one with a
    # different value is a different measure, listed and never a conflict. Only candidates of EQUAL
    # rank (``tied = true`` in the mapping) disagreeing are a conflict. An override ranks -1.
    rank: int = 0
    # ``part = true``: the concept is only a part of the line (the continuing operations of a total). It is
    # never used where any filing tags a better-ranked concept for the period, its gates ignore a zero,
    # and the flows of a year that do not tie with the net change in cash are not used (normalise).
    part: bool = False
    # A code the figure says beside itself when this candidate gives it (``revenue_is_rents``).
    note: str | None = None


@dataclass(frozen=True)
class Chart:
    version: str
    lines: tuple[ChartLine, ...]

    def __post_init__(self) -> None:
        ids = [line.id for line in self.lines]
        if len(ids) != len(set(ids)):
            raise ChartError("duplicate chart line ids")
        for line in self.lines:
            if line.client_funds and line.liquid:
                raise ChartError(f"{line.id}: client funds can never be highly liquid")
            if line.statement not in STATEMENTS or line.kind not in KINDS or line.unit not in UNITS:
                raise ChartError(f"invalid attributes on chart line {line.id}")

    def line(self, line_id: str) -> ChartLine:
        for line in self.lines:
            if line.id == line_id:
                return line
        raise KeyError(line_id)

    def ids(self) -> list[str]:
        return [line.id for line in self.lines]


@dataclass(frozen=True)
class Mapping:
    version: str
    taxonomy: str
    options: dict[str, Any]
    candidates: dict[str, tuple[Candidate, ...]]
    # Concepts that might be this line but might as well be another (a total, a sibling line):
    # never a figure by themselves. A year that reports one and none of the line's candidates is a
    # named gap (``ambiguous_concept:<concept>``), not a line the filer "does not tag".
    ambiguous: dict[str, tuple[str, ...]] = field(default_factory=dict)

    def ambiguous_for(self, line_id: str) -> tuple[str, ...]:
        return self.ambiguous.get(line_id, ())

    def for_line(self, line_id: str) -> tuple[Candidate, ...]:
        """The ranked candidates of a mapped line (empty for a line declared without any)."""
        return self.candidates[line_id]

    def default_sign(self, line_id: str) -> int:
        """The sign convention of a line: that of its first candidate (-1 for cash payments)."""
        found = self.for_line(line_id)
        return found[0].sign if found else 1


def _read(name: str) -> dict[str, Any]:
    text = resources.files("valor.data").joinpath(name).read_text(encoding="utf-8")
    return tomllib.loads(text)


RENTS_NOTE = "revenue_is_rents"
_LINE_KEYS = {"id", "statement", "kind", "unit", "label", "liquid", "client_funds"}
_LINE_REQUIRED = ("id", "statement", "kind", "unit", "label")
_CANDIDATE_KEYS = {"concept", "sign", "judgement", "unless_tagged", "tied", "part"}


def _require(data: dict[str, Any], key: str, where: str) -> Any:
    if key not in data:
        raise ChartError(f"{where}: missing {key!r}")
    return data[key]


def _chart_line(raw: Any) -> ChartLine:
    if not isinstance(raw, dict):
        raise ChartError(f"chart line must be a table, got {raw!r}")
    unknown = set(raw) - _LINE_KEYS
    if unknown:
        raise ChartError(f"chart line {raw.get('id')}: unknown keys {sorted(unknown)}")
    for key in _LINE_REQUIRED:
        if not isinstance(_require(raw, key, f"chart line {raw.get('id')}"), str):
            raise ChartError(f"chart line {raw.get('id')}: {key} must be a string")
    for key in ("liquid", "client_funds"):
        if not isinstance(raw.get(key, False), bool):
            raise ChartError(f"chart line {raw['id']}: {key} must be a boolean")
    return ChartLine(**raw)


def load_chart() -> Chart:
    data = _read("chart.toml")
    raw_lines = _require(data, "lines", "chart")
    if not isinstance(raw_lines, list):
        raise ChartError("chart: lines must be a list")
    return Chart(version=_require(data, "version", "chart"),
                 lines=tuple(_chart_line(raw) for raw in raw_lines))


def _candidate_flag(raw: dict[str, Any], key: str, concept: str) -> bool:
    value = raw.get(key, False)
    if not isinstance(value, bool):
        raise ChartError(f"{concept}: {key} must be a boolean")
    return value


def load_mapping(name: str, chart: Chart) -> Mapping:
    data = _read(name)
    taxonomy = _require(data, "taxonomy", name)
    version = _require(data, "version", name)
    lines = _require(data, "line", name)
    if not isinstance(lines, dict):
        raise ChartError(f"{name}: [line] must be a table")
    candidates: dict[str, tuple[Candidate, ...]] = {}
    ambiguous: dict[str, tuple[str, ...]] = {}
    for line_id, spec in lines.items():
        if line_id not in chart.ids():
            raise ChartError(f"mapping {name} targets unknown chart line {line_id}")
        raw_candidates = spec.get("candidates") if isinstance(spec, dict) else None
        if not isinstance(raw_candidates, list):
            raise ChartError(f"{line_id}: candidates must be a list")
        seen: set[str] = set()
        built: list[Candidate] = []
        for raw in raw_candidates:
            if not isinstance(raw, dict):
                raise ChartError(f"{line_id}: a candidate must be a table, got {raw!r}")
            unknown = set(raw) - _CANDIDATE_KEYS
            if unknown:
                raise ChartError(f"{line_id}: unknown candidate keys {sorted(unknown)}")
            if not isinstance(raw.get("concept"), str):
                raise ChartError(f"{line_id}: a candidate needs a string concept")
            concept = f"{taxonomy}:{raw['concept']}"
            if concept in seen:
                raise ChartError(f"{concept} listed twice for {line_id}")
            seen.add(concept)
            sign = raw.get("sign", 1)
            if isinstance(sign, bool) or sign not in (1, -1):
                raise ChartError(f"{concept}: sign must be 1 or -1")
            judgement = _candidate_flag(raw, "judgement", concept)
            tied = _candidate_flag(raw, "tied", concept)
            part = _candidate_flag(raw, "part", concept)
            names = raw.get("unless_tagged", [])
            if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                raise ChartError(f"{concept}: unless_tagged must be a list of strings")
            gate = tuple(f"{taxonomy}:{n}" for n in names)
            if tied and not built:
                raise ChartError(f"{concept}: the first candidate of {line_id} cannot be tied")
            rank = (built[-1].rank if tied else built[-1].rank + 1) if built else 0
            built.append(Candidate(concept, sign, judgement, gate, rank, part))
        names = spec.get("ambiguous", [])
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise ChartError(f"{line_id}: ambiguous must be a list of strings")
        vague = tuple(f"{taxonomy}:{n}" for n in names)
        if set(vague) & seen:
            raise ChartError(f"{line_id}: an ambiguous concept cannot also be a candidate")
        if vague:
            ambiguous[line_id] = vague
        gated = {g for c in built for g in c.unless_tagged}
        if gated & seen:
            raise ChartError(f"{line_id}: a candidate is gated by another candidate of the same "
                             "line; rank them instead")
        candidates[line_id] = tuple(built)
    options = {k: v for k, v in data.items() if k not in ("line", "version", "taxonomy")}
    for line_id in chart.ids():
        candidates.setdefault(line_id, ())  # a line the file omits has no candidates
    return Mapping(version, taxonomy, options, candidates, ambiguous)


def load_us_gaap(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_us_gaap.toml", chart)


# The accounting standard of a company (``Company.accounting_standard``) -> its mapping table.
MAPPING_FILES = {"us-gaap": "mapping_us_gaap.toml", "ifrs-full": "mapping_ifrs.toml"}


def load_ifrs(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_ifrs.toml", chart)


def load_for(standard: str, chart: Chart | None = None) -> tuple[Chart, Mapping]:
    """The chart and the mapping of an accounting standard; an unknown one is an error, never the
    US GAAP table by default."""
    if standard not in MAPPING_FILES:
        raise ChartError(f"no mapping for the accounting standard {standard!r}: one of "
                         f"{', '.join(MAPPING_FILES)}")
    chart = chart or load_chart()
    return chart, load_mapping(MAPPING_FILES[standard], chart)


def with_rents(mapping: Mapping) -> Mapping:
    """The mapping of a property company: the rents as the last candidate of its revenue. A ``part``: any
    better-ranked concept of any filing wins over it, and its gate ignores a zero of sales."""
    found = mapping.options["rents_as_revenue"]
    ranked = mapping.for_line(found["line"])
    rents = Candidate(f"{mapping.taxonomy}:{found['concept']}", judgement=True,
                      unless_tagged=tuple(f"{mapping.taxonomy}:{c}" for c in found["unless_tagged"]),
                      rank=ranked[-1].rank + 1, part=True, note=RENTS_NOTE)
    return replace(mapping, candidates={**mapping.candidates, found["line"]: (*ranked, rents)})


def note_only_lines(mapping: Mapping, chart: Chart) -> frozenset[str]:
    """The lines the mapping says a report gives only in its notes (``note_only``): chart lines, each
    once. A table without the option has none."""
    names = mapping.options.get("note_only", [])
    if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
        raise ChartError(f"{mapping.taxonomy}: note_only must be a list of chart line ids")
    unknown = sorted(set(names) - set(chart.ids()))
    if unknown or len(names) != len(set(names)):
        raise ChartError(f"{mapping.taxonomy}: note_only names unknown or repeated lines {unknown}")
    return frozenset(names)
