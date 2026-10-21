"""The common chart of accounts and the versioned concept mapping onto it."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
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

    def for_line(self, line_id: str) -> tuple[Candidate, ...]:
        return self.candidates.get(line_id, ())

    def default_sign(self, line_id: str) -> int:
        """The sign convention of a line: that of its first candidate (-1 for cash payments)."""
        found = self.for_line(line_id)
        return found[0].sign if found else 1


def _read(name: str) -> dict[str, Any]:
    text = resources.files("valor.data").joinpath(name).read_text(encoding="utf-8")
    return tomllib.loads(text)


def load_chart() -> Chart:
    data = _read("chart.toml")
    lines = tuple(ChartLine(**raw) for raw in data["lines"])
    return Chart(version=data["version"], lines=lines)


def load_mapping(name: str, chart: Chart) -> Mapping:
    data = _read(name)
    taxonomy = data["taxonomy"]
    candidates: dict[str, tuple[Candidate, ...]] = {}
    for line_id, spec in data["line"].items():
        if line_id not in chart.ids():
            raise ChartError(f"mapping {name} targets unknown chart line {line_id}")
        seen: set[str] = set()
        built: list[Candidate] = []
        for raw in spec["candidates"]:
            concept = f"{taxonomy}:{raw['concept']}"
            if concept in seen:
                raise ChartError(f"{concept} listed twice for {line_id}")
            seen.add(concept)
            sign = raw.get("sign", 1)
            if sign not in (1, -1):
                raise ChartError(f"{concept}: sign must be 1 or -1")
            gate = tuple(f"{taxonomy}:{name}" for name in raw.get("unless_tagged", ()))
            if raw.get("tied") and not built:
                raise ChartError(f"{concept}: the first candidate of {line_id} cannot be tied")
            rank = (built[-1].rank if raw.get("tied") else built[-1].rank + 1) if built else 0
            built.append(Candidate(concept, sign, bool(raw.get("judgement", False)), gate, rank))
        gated = {g for c in built for g in c.unless_tagged}
        if gated & seen:
            raise ChartError(f"{line_id}: a candidate is gated by another candidate of the same "
                             "line; rank them instead")
        candidates[line_id] = tuple(built)
    options = {k: v for k, v in data.items() if k not in ("line", "version", "taxonomy")}
    return Mapping(data["version"], taxonomy, options, candidates)


def load_us_gaap(chart: Chart | None = None) -> tuple[Chart, Mapping]:
    chart = chart or load_chart()
    return chart, load_mapping("mapping_us_gaap.toml", chart)
