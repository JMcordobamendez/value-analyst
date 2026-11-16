"""The row-label table: which chart line a printed PDF label is, in which language, for whom.

A label is compared normalised (``documents.normalise_for_match``, without a trailing ``:`` or
``.``). Precedence: an active label override of the company (by label and period range) outranks
a company entry, which outranks a generic one; an unknown label is ``None`` (the caller says
``unverified:label_not_mapped``). Two active label overrides that match one label and period but
name different lines are a conflict (``label_override_conflict``), never a pick. A label names
ONE line per language and company: two entries that disagree are a load error, never a silent
pick.

A label can sit on the face of more than one statement (a minority share is a profit and an equity
line). The table does not know which statement a row was read in: the caller checks
``chart.line(mapped.line).statement`` against the statement of the row before using a mapping.
"""

from __future__ import annotations

import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from importlib import resources
from typing import Any, Literal

from valor.chart import Chart
from valor.documents import normalise_for_match
from valor.overrides import Override

LANGUAGES = frozenset({"en", "es", "fr", "de"})


class LabelError(ValueError):
    """The label table is inconsistent; ``code`` says how."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class Entry:
    label: str  # normalised
    language: str
    line: str
    sign: int
    company: str = ""
    from_period: date | None = None
    to_period: date | None = None

    def covers(self, period_end: date) -> bool:
        return ((self.from_period is None or self.from_period <= period_end)
                and (self.to_period is None or period_end <= self.to_period))


@dataclass(frozen=True)
class Mapped:
    line: str
    sign: int
    source: Literal["override", "company", "generic"]
    override_id: int | None = None


def normalise(label: str) -> str:
    return normalise_for_match(label).rstrip(":. ").strip()


def _date(raw: Any, where: str) -> date | None:
    if raw in ("", None):
        return None
    if isinstance(raw, datetime):
        raise LabelError("label_table_date", f"{where}: {raw!r} is a datetime, not a date")
    try:
        return raw if isinstance(raw, date) else date.fromisoformat(raw)
    except (TypeError, ValueError) as exc:
        raise LabelError("label_table_date", f"{where}: {raw!r} is not an ISO date") from exc


@dataclass(frozen=True)
class LabelTable:
    version: str
    entries: tuple[Entry, ...]

    @classmethod
    def load(cls, chart: Chart, *, text: str | None = None) -> LabelTable:
        if text is None:
            text = resources.files("valor.data").joinpath("labels_pdf.toml").read_text(
                encoding="utf-8")
        data = tomllib.loads(text)
        ids = set(chart.ids())
        entries: list[Entry] = []
        seen: dict[tuple[str, str, str], str] = {}
        for raw in data.get("label", []):
            where = f"label {raw.get('label')!r}"
            missing = [k for k in ("label", "language", "line") if not isinstance(raw.get(k), str)]
            if missing:
                raise LabelError("label_table_missing", f"entry {raw!r}: no {missing}")
            line, sign = raw["line"], raw.get("sign")
            if raw.get("language") not in LANGUAGES:
                raise LabelError("label_table_language",
                                 f"{where}: language must be one of {sorted(LANGUAGES)}")
            if line not in ids:
                raise LabelError("label_table_line", f"{where}: {line!r} is not a chart line")
            if type(sign) is not int or sign not in (1, -1):  # also a missing sign
                raise LabelError("label_table_sign", f"{where}: sign must be 1 or -1")
            entry = Entry(normalise(raw["label"]), raw["language"], line, sign,
                          raw.get("company", ""), _date(raw.get("from", ""), where),
                          _date(raw.get("to", ""), where))
            key = (entry.label, entry.language, entry.company)
            if seen.setdefault(key, line) != line:
                raise LabelError("label_table_duplicate",
                                 f"{where} ({entry.language}) names {seen[key]!r} and {line!r}")
            entries.append(entry)
        if not isinstance(data.get("version"), str):
            raise LabelError("label_table_missing", "the table has no version")
        return cls(data["version"], tuple(entries))

    def lookup(self, label: str, *, language: str, company_id: str, period_end: date,
               overrides: Sequence[Override]) -> Mapped | None:
        wanted = normalise(label)
        hits = [o for o in overrides
                if (o.active and o.key_kind == "label" and o.company_id == company_id
                    and o.covers(period_end) and normalise(o.key) == wanted)]
        if len({(o.line_item, o.sign) for o in hits}) > 1:
            raise LabelError("label_override_conflict",
                             f"overrides {sorted(o.id for o in hits)} map {label!r} to different "
                             f"lines for {period_end}: remove one")
        if hits:
            o = hits[0]
            return Mapped(o.line_item, o.sign, "override", o.id)
        for source, owner in (("company", company_id), ("generic", "")):
            for e in self.entries:
                if (e.label == wanted and e.language == language and e.company == owner
                        and e.covers(period_end)):
                    return Mapped(e.line, e.sign, source)
        return None
