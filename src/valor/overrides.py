"""Mapping overrides: a judgement the skill applies itself, kept visible and reversible.

An override says "this concept is that chart line for these periods". It outranks every mapped
candidate, so it always takes effect when its concept is reported (and the values it outranks are
listed on the figure). There is no approval gate (Josemi, 2026-10-21): what keeps overrides honest
is that every figure using one carries the judgement flag, ``valor gaps`` lists them all with their
justification, their ``semantic`` flag (set when the override changes what a figure means rather
than its name) and how many figures they changed, the interrogation of plan 4 asks about each of
them, and ``valor override remove`` undoes one. A removed override is kept, marked, so its figures
can say ``missing:no_mapping`` instead of silently looking like an untagged line.
"""

from __future__ import annotations

import sqlite3
from collections import Counter
from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from typing import Any

from valor.chart import Chart
from valor.model import Fact
from valor.select import Selection
from valor.store import Store


class OverrideError(ValueError):
    """The override is invalid, a duplicate, or cannot be removed."""


@dataclass(frozen=True)
class Override:
    id: int
    company_id: str
    key_kind: str  # "concept" (XBRL qualified name) or "label" (PDF printed label)
    key: str
    line_item: str
    from_period: date
    to_period: date
    reason: str  # the justification, with the evidence (anchor, the filing's own label)
    created_at: str
    semantic: bool = False  # changes what the figure means, not just its name
    sign: int = 1  # -1 for a concept tagged positive that is an outflow (capex, buybacks)
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def covers(self, period_end: date) -> bool:
        return self.from_period <= period_end <= self.to_period


def key_kind_of(key: str) -> str:
    """A qualified XBRL name has a prefix ("aapl:Foo"); anything else is a printed label."""
    prefix, colon, name = key.partition(":")
    return "concept" if colon and prefix and name and " " not in key else "label"


def add_override(
    store: Store, chart: Chart, *, company_id: str, key: str, line_item: str,
    from_period: str, to_period: str, reason: str, semantic: bool = False, sign: int | None = None,
    concept_sign: Callable[[str], int] | None = None, now: datetime | None = None,
) -> Override:
    """Store a new override. It applies from the next ``fetch`` of the company. Without ``sign``, a
    concept takes ``concept_sign(line_item)`` (the mapping's default sign, which turns its XBRL value
    into the chart's) and a printed label 1, read as printed, its brackets already its sign (final
    review, finding 3); decided on the stripped key, the one stored (final re-review, M-1)."""
    key = key.strip()
    if not key:
        raise OverrideError("a key (the concept or printed label) is required")
    if line_item not in chart.ids():
        raise OverrideError(f"unknown chart line: {line_item}")
    if sign is None:
        sign = concept_sign(line_item) if concept_sign and key_kind_of(key) == "concept" else 1
    try:
        start, end = date.fromisoformat(from_period), date.fromisoformat(to_period)
    except ValueError as exc:
        raise OverrideError(f"--from and --to must be dates like 2019-01-01 ({exc})") from exc
    if start > end:
        raise OverrideError("from-period is after to-period")
    if not reason.strip():
        raise OverrideError("a justification is required")
    if sign not in (1, -1):
        raise OverrideError("sign must be 1 or -1")
    from valor.pdf.labels import continuing_to_net  # the label table imports this module
    if key_kind_of(key) == "label" and continuing_to_net(key, line_item):
        raise OverrideError(f"{key!r} is a profit of the continuing operations alone: it is never "
                            f"{line_item} (the profit for the year or its attribution)")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            clash = db.execute(
                """SELECT id, from_period, to_period FROM override WHERE company_id = ? AND key = ?
                   AND removed_at IS NULL AND from_period <= ? AND to_period >= ? ORDER BY id""",
                (company_id, key, end.isoformat(), start.isoformat()),
            ).fetchone()
            if clash is not None:
                span = f"{clash['from_period']} to {clash['to_period']}"
                if (clash["from_period"], clash["to_period"]) == (start.isoformat(),
                                                                 end.isoformat()):
                    raise OverrideError(f"an active override with this company, key and periods "
                                        f"already exists: override {clash['id']}")
                raise OverrideError(f"overlaps override {clash['id']} ({span}): remove it first")
            cur = db.execute(
                """INSERT INTO override (company_id, key_kind, key, line_item, sign, from_period,
                       to_period, reason, semantic, created_at) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (company_id, key_kind_of(key), key, line_item, sign, start.isoformat(),
                 end.isoformat(), reason.strip(), int(semantic), stamp),
            )
    except sqlite3.IntegrityError as exc:
        if "UNIQUE" in str(exc):
            raise OverrideError("an active override with this company, key and periods already "
                                "exists") from exc
        raise OverrideError(f"unknown company {company_id!r} (or invalid override): {exc}") from exc
    assert cur.lastrowid is not None
    return get_override(store, cur.lastrowid)


def get_override(store: Store, override_id: int) -> Override:
    row = store.conn.execute("SELECT * FROM override WHERE id = ?", (override_id,)).fetchone()
    if row is None:
        raise OverrideError(f"no override with id {override_id}")
    return _override(row)


def remove_override(store: Store, override_id: int, *, now: datetime | None = None) -> Override:
    """Undo an override (for instance one the interrogation ruled unsupported)."""
    current = get_override(store, override_id)
    if not current.active:
        raise OverrideError(f"override {override_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        cur = db.execute("UPDATE override SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                         (stamp, override_id))
    if cur.rowcount != 1:
        raise OverrideError(f"override {override_id} was already removed")
    return get_override(store, override_id)


def overrides_for(store: Store, company_id: str, *, include_removed: bool = False
                  ) -> list[Override]:
    sql = "SELECT * FROM override WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    rows = store.conn.execute(sql + " ORDER BY id", (company_id,)).fetchall()
    return [_override(r) for r in rows]


def _override(row: sqlite3.Row) -> Override:
    d = dict(row)
    d["from_period"] = date.fromisoformat(d["from_period"])
    d["to_period"] = date.fromisoformat(d["to_period"])
    d["semantic"] = bool(d["semantic"])
    return Override(**d)


def conflict_detail(selection: Selection, active: Iterable[Override]) -> dict[str, Any]:
    """The detail of a figure left in conflict. When the conflicting concepts include the key of
    active overrides (two overrides of different keys on one line), their ids are listed in
    ``override_ids`` so that ``override_effects`` can say they did change the figure."""
    detail: dict[str, Any] = {"alternatives": selection.alternatives}
    concepts = {a["concept"] for a in selection.alternatives}
    ids = sorted(o.id for o in active if o.key in concepts)
    if ids:
        detail["override_ids"] = ids
    return detail


def active_concepts(overrides: Iterable[Override]) -> list[str]:
    """The concepts the active concept overrides read for a line (normalise treats them as candidates)."""
    return [o.key for o in overrides if o.active and o.key_kind == "concept"]


_NO_EFFECT = {
    "concept": "no figure uses it: the concept is not reported for this line, unit and range of "
               "years (check its spelling and --from/--to), or the company has not been fetched "
               "since",
    "label": "no PDF figure uses this label: check its spelling, the language and the "
             "--from/--to range, or that the report has been imported",
}


_REFUSED_TOTAL = ("refused: the concept is below the current debt of its date, so it is not a total that "
                  "holds it")


def override_effects(overrides: Iterable[Override], facts: Iterable[Fact]) -> dict[int, dict[str, Any]]:
    """What each override did to the stored figures: how many carry it, or why none does.

    An override that changes nothing must say so (a typo in the concept, a range with no report,
    a printed-label key no PDF figure reads): "applied" is never claimed without a figure.
    A figure left in ``conflict:concepts`` by two colliding overrides lists both in
    ``detail.override_ids`` and counts for each: they did change it. A gap a removed override left
    (``detail.removed``) is not a figure carrying it.
    """
    used: Counter[int] = Counter()
    refused: set[int] = set()
    for f in facts:
        if not f.detail:
            continue
        if f.value is None and str(f.reason).startswith("override_total_"):  # debtsigns.py
            refused.add(f.detail["override_id"])
        elif "override_id" in f.detail and not f.detail.get("removed"):  # a removal's gap carries nothing
            used[f.detail["override_id"]] += 1
        for oid in f.detail.get("override_ids", ()):  # figures in conflict between overrides
            used[oid] += 1
    out: dict[int, dict[str, Any]] = {}
    for o in overrides:
        figures = used.get(o.id, 0)
        if not o.active:
            out[o.id] = {"figures": 0, "effect": "removed",
                         "why": "undone: its figures revert to the mapped value, or to "
                                "missing:no_mapping if no mapped concept is reported"}
        elif figures:
            out[o.id] = {"figures": figures, "effect": "applied", "why": None}
        elif o.id in refused:
            out[o.id] = {"figures": 0, "effect": "no_effect", "why": _REFUSED_TOTAL}
        else:
            out[o.id] = {"figures": 0, "effect": "no_effect", "why": _NO_EFFECT[o.key_kind]}
    return out
