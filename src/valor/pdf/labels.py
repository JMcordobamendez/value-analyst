"""The row-label table: which chart line a printed PDF label is, in which language, for whom, and on which
statement.

A label is compared normalised (``documents.normalise_for_match``, without a trailing ``:`` or
``.``). Precedence: an active label override of the company (by label and period range) outranks
a company entry, which outranks a generic one; an unknown label is ``None`` (the caller says
``unverified:label_not_mapped``). Two active label overrides that match one label and period but
name different lines are a conflict (``label_override_conflict``), never a pick. A label names
ONE line per language, company and statement: two entries that disagree are a load error, never a
silent pick.

A label can sit on the face of more than one statement and mean another line on each (a minority share
is a profit and an equity line; a depreciation is a cost in brackets and a cash-flow add-back). An entry
may carry the ``statement`` it applies to (one of the candidates' statements): it is used only for a row
read in that statement, and on that statement it outranks the entry of the same owner without one,
which applies everywhere. The caller still checks ``chart.line(mapped.line).statement`` against the
statement of the row before using a mapping.

A company entry with ``unmapped = true`` (and no line or sign) says the label is no line for that
company: its reading is ``None`` and the generic entry is never used for it. A profit label that says
it is of the continuing operations alone never names the profit for the year or its attribution
(``NET_PROFIT_LINES``): the cross-checks of ``net_profit`` rely on it, so such an entry is a load error
and such a label override is refused.
"""

from __future__ import annotations

import re
import tomllib
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from importlib import resources
from typing import Any, Literal

from valor.chart import Chart
from valor.documents import normalise_for_match
from valor.overrides import Override
from valor.pdf.candidates import STATEMENTS

LANGUAGES = frozenset({"en", "es", "fr", "de"})
# the profit for the year and its two attributions: a continuing-only profit is none of them
NET_PROFIT_LINES = frozenset({"net_profit", "net_profit_attrib", "minorities_pl"})
# «continuing» (en, «continued» too) and «ongoing», «continuadas» and «que continúan» (es), «continues»,
# «poursuivies» and «maintenues» (fr), «fortgeführten» and «fortzuführenden» (de, «ue» for «ü» too); at a
# word start, so «discontinued» and «interrumpidas» never match. Then the profit before, without or
# excluding the discontinued (or sold) operations, with any words between: «before the impact of
# discontinued», «excl. discontinued», «hors / sans / avant ... abandonnées, cédées, en cours de cession»,
# «antes de / sin ... interrumpidas», «vor / ohne ... aufgegebenen». The words between stop at «including»
# (incl., y compris, incluidas, einschließlich, inklusive; whole words, so «included» and «inclus» do not
# stop it): «excluding exceptional items, including discontinued operations» is the whole profit
CONTINUING = re.compile(
    r"\b(?:contin[uú]|ongoing|poursuivi|maintenu|fortgef(?:ü|ue)hrt|fortzuf(?:ü|ue)hrend)\w*"
    r"|\b(?:before|excluding|excl\b|hors|sans|avant|antes de|sin|vor|ohne)\b"
    r"(?:(?!\b(?:including|incl\b|y compris|incluidas?\b|einschlie\w*|inklusive)).)*?"
    r"\b(?:discontinued|abandonn|interrumpid|aufgegeben|c[eé]d|cession)")


class LabelError(ValueError):
    """The label table is inconsistent; ``code`` says how."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class Entry:
    label: str  # normalised
    language: str
    line: str | None  # None: the label is unmapped for the company
    sign: int | None
    company: str = ""
    from_period: date | None = None
    to_period: date | None = None
    statement: str = ""  # empty: every statement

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


def continuing_to_net(label: str, line: str) -> bool:
    """A label of the continuing operations alone named as the profit for the year (or a part of it)."""
    return line in NET_PROFIT_LINES and CONTINUING.search(normalise(label)) is not None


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
        seen: dict[tuple[str, str, str, str], tuple[str | None, int | None]] = {}
        for raw in data.get("label", []):
            where = f"label {raw.get('label')!r}"
            unmapped = "unmapped" in raw
            if unmapped and (raw["unmapped"] is not True or "line" in raw or "sign" in raw
                             or not raw.get("company")):
                raise LabelError("label_table_unmapped",
                                 f"{where}: an unmapped entry is `unmapped = true` of a company, with no "
                                 "line and no sign")
            needed = ("label", "language") if unmapped else ("label", "language", "line")
            missing = [k for k in needed if not isinstance(raw.get(k), str)]
            if missing:
                raise LabelError("label_table_missing", f"entry {raw!r}: no {missing}")
            line, sign = raw.get("line"), raw.get("sign")
            if raw.get("language") not in LANGUAGES:
                raise LabelError("label_table_language",
                                 f"{where}: language must be one of {sorted(LANGUAGES)}")
            statement = raw.get("statement", "")
            if "statement" in raw and statement not in STATEMENTS:
                raise LabelError("label_table_statement",
                                 f"{where}: statement must be one of {', '.join(STATEMENTS)}")
            if not unmapped:
                if line not in ids:
                    raise LabelError("label_table_line", f"{where}: {line!r} is not a chart line")
                if type(sign) is not int or sign not in (1, -1):  # also a missing sign
                    raise LabelError("label_table_sign", f"{where}: sign must be 1 or -1")
                if continuing_to_net(raw["label"], line):
                    raise LabelError("label_table_continuing",
                                     f"{where}: a profit of the continuing operations alone is never "
                                     f"{line!r}")
            entry = Entry(normalise(raw["label"]), raw["language"], line, sign,
                          raw.get("company", ""), _date(raw.get("from", ""), where),
                          _date(raw.get("to", ""), where), statement)
            key = (entry.label, entry.language, entry.company, entry.statement)
            if seen.setdefault(key, (line, sign)) != (line, sign):
                raise LabelError("label_table_duplicate",
                                 f"{where} ({entry.language}{', ' + statement if statement else ''}) names "
                                 f"{_named(seen[key])} and {_named((line, sign))}")
            entries.append(entry)
        if not isinstance(data.get("version"), str):
            raise LabelError("label_table_missing", "the table has no version")
        return cls(data["version"], tuple(entries))

    def lookup(self, label: str, *, language: str, company_id: str, statement: str, period_end: date,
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
            if continuing_to_net(label, o.line_item):
                raise LabelError("label_override_continuing",
                                 f"override {o.id} maps {label!r}, a profit of the continuing operations "
                                 f"alone, to {o.line_item!r}: remove it")
            return Mapped(o.line_item, o.sign, "override", o.id)
        for source, owner in (("company", company_id), ("generic", "")):
            if (e := self._entry(wanted, language, owner, statement, period_end)) is not None:
                return None if e.line is None else Mapped(e.line, e.sign, source)
        return None

    def marked_no_line(self, label: str, *, language: str, company_id: str, statement: str,
                       period_end: date) -> bool:
        """Whether the entry of the company for ``label`` says ``unmapped = true``."""
        found = self._entry(normalise(label), language, company_id, statement, period_end)
        return found is not None and found.line is None

    def _entry(self, wanted: str, language: str, owner: str, statement: str, period_end: date
               ) -> Entry | None:
        """The entry of one tier (a company's, or the generic one) for a row of ``statement``."""
        for scope in (statement, ""):  # the entry of the row's statement first
            for e in self.entries:
                if (e.label == wanted and e.language == language and e.company == owner
                        and e.statement == scope and e.covers(period_end)):
                    return e
        return None

    def by_statement(self, label: str, *, language: str, company_id: str, period_end: date,
                     overrides: Sequence[Override]) -> bool:
        """Whether the line (or sign) of ``label`` depends on the statement a row names: some tier, taken on
        its own, answers differently on two statements (a line, a sign, or no line on one of them). Then the
        statement must be proven by the page (``checks.statement_proven``); a label with one mapping on every
        statement needs no proof (a line of another statement is refused anyway).

        Each tier is asked on its own, not the answer that wins: a statement-free override or company entry
        over a tier keyed by statement says only that the higher tier ignores the statement, not that the
        row is of the statement it names. Overrides carry no statement, so they never differ."""
        wanted = normalise(label)
        answers = [{(e.line, e.sign) if e is not None and e.line is not None else None
                    for e in (self._entry(wanted, language, owner, statement, period_end)
                              for statement in STATEMENTS)}
                   for owner in (company_id, "")]
        return any(len(found) > 1 for found in answers)


def _named(mapping: tuple[str | None, int | None]) -> str:
    line, sign = mapping
    return "no line (unmapped)" if line is None else f"{line!r} (sign {sign})"
