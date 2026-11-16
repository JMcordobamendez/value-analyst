"""Check 1 on PDF figures: identities, tables that sum and cross-checks (Plan 6, Task 8).

A line is *covered* when it takes part in at least one identity, sum or cross-check that passes; a line
no check names cannot be ``pdf_checked``. The evaluator is strict on purpose: it reads the data of
``integrity.identities`` but none of the leniencies of the XBRL check (``bridgeable``, ``additive_parts``,
``alternative_parts``, ``assumed_zero``, combinations of other values), it never derives a figure, and the
tolerance is one unit of the last printed digit per summed line, which the PDF knows exactly
(``Reading.unit``), never ``numbers.unit_of``, which guesses it from trailing zeros.

Coverage is kept per reading (``covered_cids``) as well as per line (``covered``): a line covered in the
current column says nothing about the comparative one, and ``verdicts`` answers for each reading.
"""

from __future__ import annotations

import tomllib
from collections.abc import Collection, Sequence
from collections.abc import Mapping as MappingABC
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from functools import cache
from importlib import resources

from valor import integrity
from valor.chart import Chart, Mapping
from valor.pdf.candidates import Candidate
from valor.pdf.checks import Verdict

Key = tuple[str, str]  # (report_id, candidate id)
HALF = Decimal("0.5")


@dataclass(frozen=True)
class Reading:
    """One figure read off a report: absolute, with the sign the plan stores, and the unit of its last
    printed digit (``10^-decimals x SCALES[scale]``). ``column`` is ``current`` or ``comparative``."""

    candidate: Candidate
    line_item: str
    value: Decimal
    unit: Decimal
    fiscal_year: int
    period_start: date | None
    period_end: date
    column: str
    report_id: str

    @property
    def key(self) -> Key:
        return (self.report_id, self.candidate.id)


@dataclass(frozen=True)
class Failure:
    """A check that does not hold. ``why`` is the verdict code: ``sign``, ``identity`` or ``table_shape``."""

    check_id: str
    lines: tuple[str, ...]
    why: str
    cids: tuple[Key, ...] = ()
    detail: str = ""


@dataclass(frozen=True)
class CrossFlag:
    """A warning of a cross-check that only warns: it never takes cover away."""

    check_id: str
    lines: tuple[str, ...]
    why: str
    cids: tuple[Key, ...] = ()


@dataclass
class Coverage:
    covered: dict[str, list[str]] = field(default_factory=dict)  # line -> checks that cover it and pass
    failed: list[Failure] = field(default_factory=list)
    not_checked: list[tuple[str, str, str]] = field(default_factory=list)  # (report_id, column, check_id)
    flags: list[CrossFlag] = field(default_factory=list)
    covered_cids: dict[Key, list[str]] = field(default_factory=dict)
    assumed_absent: dict[Key, list[str]] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------
# The checks file


class PdfChecksError(ValueError):
    """``data/pdf_checks.toml`` is wrong; ``code`` is one of ``pdf_checks_missing``,
    ``pdf_checks_syntax``, ``pdf_checks_id``, ``pdf_checks_unknown``, ``pdf_checks_line``,
    ``pdf_checks_number``, ``pdf_checks_sign`` and ``pdf_checks_duplicate``."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(f"{code}: {message}")
        self.code = code


@dataclass(frozen=True)
class EpsCheck:
    id: str
    eps: str
    profit: str
    shares: str
    relative: Decimal
    why: str


@dataclass(frozen=True)
class DividendCheck:
    id: str
    paid: str
    per_share: str
    shares: str
    relative: Decimal
    why: str


@dataclass(frozen=True)
class Checks:
    version: str
    eps: tuple[EpsCheck, ...]
    dividends: DividendCheck
    ties: frozenset[str]
    signs: dict[str, int]  # line -> +1 (stored positive) or -1 (stored negative)


_EPS_KEYS = ("id", "eps", "profit", "shares", "relative", "why")
_DIVIDEND_KEYS = ("id", "paid", "per_share", "shares", "relative", "why")
_LINE_KEYS = {"eps": ("eps", "profit", "shares"), "dividends": ("paid", "per_share", "shares"),
              "tie": ("line",), "sign": ("line",)}


def _entry(raw, where: str, keys: Sequence[str]) -> dict:
    if not isinstance(raw, dict):
        raise PdfChecksError("pdf_checks_missing", f"{where} must be a table")
    for key in keys:
        if key not in raw:
            raise PdfChecksError("pdf_checks_missing", f"{where}: missing {key!r}")
    unknown = sorted(set(raw) - set(keys))
    if unknown:
        raise PdfChecksError("pdf_checks_unknown", f"{where}: unknown keys {unknown}")
    return raw


MAX_RELATIVE = Decimal("0.05")  # the loosest gap the file ships: a typo for 1 % must not pass anything


def _number(raw: dict, where: str) -> Decimal:
    try:
        value = Decimal(raw["relative"]) if isinstance(raw["relative"], str) else None
    except ArithmeticError:
        value = None
    if value is None or not value.is_finite() or value <= 0 or value > MAX_RELATIVE:
        raise PdfChecksError("pdf_checks_number", f"{where}: 'relative' must be a decimal in quotes "
                                                  f"above 0 and up to {MAX_RELATIVE}, not "
                                                  f"{raw['relative']!r}")
    return value


def _lines(raw: dict, where: str, kind: str, ids: set[str]) -> None:
    for key in _LINE_KEYS[kind]:
        if raw[key] not in ids:
            raise PdfChecksError("pdf_checks_line", f"{where}: {raw[key]!r} is not a chart line")


_RESERVED = ("table:", "tie:", "tie_official:", "sign:", "conflict:")


def _check_ids(ids: Sequence) -> None:
    """The ids of the cross-checks are check ids in the coverage: text, unique, and no other check's."""
    taken = {i.id for i in integrity.identities(Mapping("", "", {}, {}))} | {"table_shape"}
    for each in ids:
        if not isinstance(each, str) or not each.strip():
            raise PdfChecksError("pdf_checks_id", f"a check id must be a non-empty text, not {each!r}")
        if each in taken or each.startswith(_RESERVED):
            raise PdfChecksError("pdf_checks_id", f"the check id {each!r} is another check's")
    if len(set(ids)) != len(ids):
        raise PdfChecksError("pdf_checks_duplicate", "two cross-checks share an id")


def load_checks(chart: Chart, *, text: str | None = None) -> Checks:
    """The cross-checks file, validated: every key present and known, every line a chart line, every
    number a decimal, every line named once."""
    if text is None:
        text = resources.files("valor.data").joinpath("pdf_checks.toml").read_text(encoding="utf-8")
    try:
        data = tomllib.loads(text)
    except tomllib.TOMLDecodeError as exc:
        raise PdfChecksError("pdf_checks_syntax", f"the file is not valid TOML: {exc}") from None
    unknown = sorted(set(data) - {"version", "eps", "dividends", "tie", "sign"})
    if unknown:
        raise PdfChecksError("pdf_checks_unknown", f"unknown sections {unknown}")
    for key in ("version", "eps", "dividends", "tie", "sign"):
        if key not in data:
            raise PdfChecksError("pdf_checks_missing", f"the file has no {key!r}")
    if not isinstance(data["version"], str) or not data["version"]:
        raise PdfChecksError("pdf_checks_missing", "'version' must be a text")
    for key in ("eps", "sign"):
        if not isinstance(data[key], list) or not data[key]:
            raise PdfChecksError("pdf_checks_missing", f"{key!r} must be a non-empty list of tables")
    ids = set(chart.ids())
    eps = []
    for i, raw in enumerate(data["eps"]):
        where = f"eps[{i}]"
        raw = _entry(raw, where, _EPS_KEYS)
        _lines(raw, where, "eps", ids)
        eps.append(EpsCheck(raw["id"], raw["eps"], raw["profit"], raw["shares"], _number(raw, where),
                            raw["why"]))
    raw = _entry(data["dividends"], "dividends", _DIVIDEND_KEYS)
    _lines(raw, "dividends", "dividends", ids)
    _check_ids([e.id for e in eps] + [raw["id"]])
    dividends = DividendCheck(raw["id"], raw["paid"], raw["per_share"], raw["shares"],
                              _number(raw, "dividends"), raw["why"])
    if not isinstance(data["tie"], list) or not data["tie"]:
        raise PdfChecksError("pdf_checks_missing", "'tie' must be a non-empty list of tables")
    ties = []
    for i, raw in enumerate(data["tie"]):
        raw = _entry(raw, f"tie[{i}]", ("line", "why"))
        _lines(raw, f"tie[{i}]", "tie", ids)
        ties.append(raw["line"])
    signs: dict[str, int] = {}
    for i, raw in enumerate(data["sign"]):
        where = f"sign[{i}]"
        raw = _entry(raw, where, ("line", "stored"))
        _lines(raw, where, "sign", ids)
        if raw["stored"] not in ("positive", "negative"):
            raise PdfChecksError("pdf_checks_sign", f"{where}: 'stored' must be positive or negative")
        signs[raw["line"]] = 1 if raw["stored"] == "positive" else -1
    if len(set(ties)) != len(ties) or len(signs) != len(data["sign"]):
        raise PdfChecksError("pdf_checks_duplicate", "a line is named twice in 'tie' or in 'sign'")
    return Checks(data["version"], tuple(eps), dividends, frozenset(ties), signs)


@cache
def _default(chart: Chart) -> Checks:
    return load_checks(chart)


class _Acc:
    """What the checks found, kept in one place and turned into a ``Coverage`` at the end."""

    def __init__(self, checks: Checks) -> None:
        self.cov = Coverage()
        self.checks = checks
        self.line_of: dict[Key, str] = {}
        self.bad_sign: set[Key] = set()  # readings stored with the wrong sign: nothing they are in covers
        self.scope: tuple[str, str] = ("", "")  # (report_id, column) of the checks being run

    def cover(self, check_id: str, readings: Sequence[Reading], assumed: Sequence[str] = ()) -> None:
        if any(r.key in self.bad_sign for r in readings):
            return
        for r in readings:
            self.line_of[r.key] = r.line_item
            checks = self.cov.covered_cids.setdefault(r.key, [])
            if check_id not in checks:
                checks.append(check_id)
            if assumed:
                self.cov.assumed_absent.setdefault(r.key, []).extend(
                    a for a in assumed if a not in self.cov.assumed_absent.get(r.key, []))

    def fail(self, check_id: str, readings: Sequence[Reading], why: str, detail: str) -> None:
        self.cov.failed.append(Failure(check_id, tuple(sorted({r.line_item for r in readings})), why,
                                       tuple(r.key for r in readings), detail))

    def not_checked(self, check_id: str) -> None:
        entry = (*self.scope, check_id)
        if entry not in self.cov.not_checked:
            self.cov.not_checked.append(entry)

    def done(self) -> Coverage:
        for key, checks in self.cov.covered_cids.items():
            line = self.cov.covered.setdefault(self.line_of[key], [])
            line.extend(c for c in checks if c not in line)
        return self.cov


def _agree(rows: Sequence[Reading]) -> bool:
    """Readings of one line agree when every two of them are within half a unit of the coarser reading."""
    return all(abs(a.value - b.value) <= max(a.unit, b.unit) * HALF
               for i, a in enumerate(rows) for b in rows[i + 1:])


def _single(rows: Sequence[Reading]) -> Reading | None:
    """The one figure of a line in a column (the reading with the finest unit when it is read twice);
    ``None`` when the report reads two different values: the conflict is a failure of its own."""
    if not rows or not _agree(rows):
        return None
    return min(rows, key=lambda r: r.unit)


def _printed(r: Reading) -> Decimal:
    """The value as the page prints it, sign included: the plan's sign convention is not the page's."""
    negative = r.candidate.printed.strip()[:1] in ("(", "-", "−")
    return -abs(r.value) if negative else abs(r.value)


def _lines_of(rows: Sequence[Reading]) -> str:
    return ", ".join(sorted({r.line_item for r in rows}))


# The identities of the chart ------------------------------------------------------------------------


def _carried(line: str, anchor: Reading | None, previous: dict[str, list[Reading]] | None) -> list[Reading]:
    """The figures of the previous period of a carry-over: those that end the day before the anchor's
    period starts, within the margin of a 52/53-week year (``integrity.CARRY_MARGIN``)."""
    if anchor is None or anchor.period_start is None or previous is None:
        return []
    wanted = anchor.period_start - timedelta(days=1)
    return [r for r in previous.get(line, []) if abs(r.period_end - wanted) <= integrity.CARRY_MARGIN]


def _identity(identity: integrity.Identity, group: dict[str, list[Reading]],
              previous: dict[str, list[Reading]] | None, acc: _Acc) -> None:
    absent = [line not in group for line in identity.skip_if_untagged]
    if identity.skip_if_untagged and all(absent):
        return
    if identity.only_if_untagged and not all(line not in group for line in identity.only_if_untagged):
        return
    terms = identity.terms
    if identity.fallback_for and identity.fallback_for not in group:
        terms = identity.fallback_terms
    anchor = _single(group.get(identity.anchor, [])) if identity.anchor else None
    used: list[tuple[int, Reading]] = []
    every: list[Reading] = []  # every reading of every term line: a failure names them all
    assumed: list[str] = []
    missing = False
    for sign, line, offset in terms:
        rows = group.get(line, []) if offset == 0 else _carried(line, anchor, previous)
        every.extend(rows)
        if not rows and line in identity.optional:
            assumed.append(line)
            continue
        found = _single(rows)
        if found is None:
            missing = True
        else:
            used.append((sign, found))
    required = [r for _, r in used if r.line_item not in identity.optional]
    if missing:
        if required:  # an identity none of whose lines is read is not applicable, not unchecked
            acc.not_checked(identity.id)
        return
    total = sum((sign * r.value for sign, r in used), Decimal(0))
    tolerance = sum((r.unit for _, r in used), Decimal(0))
    rows = [r for _, r in used]
    if abs(total) <= tolerance:
        acc.cover(identity.id, rows, assumed)
    else:
        acc.fail(identity.id, every, "identity",
                 f"{identity.description}: off by {total} (tolerance {tolerance})")


# Tables that sum ------------------------------------------------------------------------------------


def _table(name: str, rows: list[Reading], group: dict[str, list[Reading]], official: MappingABC,
           acc: _Acc) -> None:
    parts = [r for r in rows if r.candidate.role == "part"]
    totals = [r for r in rows if r.candidate.role == "total"]
    if len(totals) != 1 or not parts:
        acc.fail("table_shape", rows, "table_shape",
                 f"table {name} has {len(parts)} parts and {len(totals)} totals")
        return
    total = totals[0]
    summed = sum((r.candidate.in_total * _printed(r) for r in parts), Decimal(0))
    gap = summed - _printed(total)
    tolerance = sum((r.unit for r in rows), Decimal(0))
    if abs(gap) <= tolerance:
        acc.cover(f"table:{name}", rows)
    else:
        acc.fail(f"table:{name}", rows, "identity", f"table {name} is off by {gap} (tolerance {tolerance})")
    _tie(name, rows, total, group, official, acc)


def _tie(name: str, rows: list[Reading], total: Reading, group: dict[str, list[Reading]],
         official: MappingABC, acc: _Acc) -> None:
    """A table of a note that ties to a line of the plan: to the official figure of an ESEF year when
    given, else to the same line on the face of the same report."""
    if total.candidate.statement != "notes" or total.line_item not in acc.checks.ties:
        return
    line = total.line_item
    if (line, total.period_end) in official:
        gap = total.value - official[line, total.period_end]
        check_id, others, tolerance = f"tie_official:{line}", [], total.unit
    else:
        face = _single([r for r in group.get(line, []) if r.candidate.statement != "notes"])
        if face is None:
            acc.not_checked(f"tie:{line}")
            return
        gap = total.value - face.value
        check_id, others, tolerance = f"tie:{line}", [face], total.unit + face.unit
    if abs(gap) <= tolerance:
        acc.cover(check_id, rows + others)
    else:
        acc.fail(check_id, rows + others, "identity", f"{line} of table {name} is off by {gap}")


# Cross-checks ---------------------------------------------------------------------------------------


def _eps(group: dict[str, list[Reading]], acc: _Acc) -> None:
    """EPS against profit and weighted shares. A gap makes no verdict on the profit or the shares (the
    profit may be after a hybrid coupon): the EPS just stays uncovered and the gap is a flag. Profit and
    shares are covered only when the figures agree within the relative gap, not by the half-digit."""
    for spec in acc.checks.eps:
        rows = [_single(group.get(line, [])) for line in (spec.eps, spec.profit, spec.shares)]
        if all(r is None for r in rows):
            continue
        eps, profit, shares = rows if None not in rows else (None, None, None)
        if eps is None or shares.value == 0 or any(r.key in acc.bad_sign for r in rows):
            acc.not_checked(spec.id)
            continue
        computed = profit.value / shares.value
        gap = abs(computed - eps.value)
        close = spec.relative * abs(eps.value)
        if gap <= max(close, eps.unit * HALF):
            acc.cover(spec.id, [eps])
            if gap <= close:
                acc.cover(spec.id, [profit, shares])
        else:
            acc.cov.flags.append(CrossFlag(spec.id, (eps.line_item,),
                                           f"{spec.why}: {computed} against {eps.value}", (eps.key,)))


def _dividends(group: dict[str, list[Reading]], previous_year: dict[str, list[Reading]],
               acc: _Acc) -> None:
    spec = acc.checks.dividends
    paid, shares = (_single(group.get(line, [])) for line in (spec.paid, spec.shares))
    dps = _single(previous_year.get(spec.per_share, []))
    rows = [paid, dps, shares]
    if all(r is None for r in rows):
        return
    if any(r is None for r in rows):
        acc.not_checked(spec.id)
        return
    expected = dps.value * shares.value
    if abs(abs(paid.value) - expected) <= spec.relative * expected:
        acc.cover(spec.id, [paid, dps])
    else:  # it only warns: the line keeps whatever cover another check gives it
        acc.cov.flags.append(CrossFlag(spec.id, (paid.line_item, dps.line_item),
                                       f"{spec.why}: {abs(paid.value)} against {expected}",
                                       (paid.key, dps.key)))


# ---------------------------------------------------------------------------------------------------


def covering(
    readings: Sequence[Reading], chart: Chart, mapping: Mapping, *,
    layouts: MappingABC[str, bool] = {}, unmapped_tables: Collection[tuple[str, str]] = (),
    official: MappingABC[tuple[str, date], Decimal] = {},
) -> Coverage:
    """Which readings are covered by a check that passes, which fail, and which could not be checked.

    ``layouts`` maps a report to its ``net_change_includes_fx`` (``False`` when missing); the identity
    of the cash flow takes only the form the report declares. ``unmapped_tables`` are the
    ``(report_id, table)`` that hold a row with no line: a sum without it proves nothing."""
    checks = _default(chart)
    acc = _Acc(checks)
    groups: dict[tuple[str, str], dict[str, list[Reading]]] = {}
    tables: dict[tuple[str, str, str], list[Reading]] = {}
    for r in readings:
        chart.line(r.line_item)  # an unknown line is a bug of the caller, not a gap
        if r.candidate.derived:  # a figure the page does not print never closes anything
            continue
        groups.setdefault((r.report_id, r.column), {}).setdefault(r.line_item, []).append(r)
        if r.candidate.table is not None:
            tables.setdefault((r.report_id, r.column, r.candidate.table), []).append(r)
        want = checks.signs.get(r.line_item)
        if want is not None and r.value != 0 and (r.value > 0) != (want > 0):
            acc.bad_sign.add(r.key)
            acc.fail(f"sign:{r.line_item}", [r], "sign",
                     f"{r.line_item} is stored {r.value}, and the plan stores it "
                     f"{'positive' if want > 0 else 'negative'}")
    for (report, column), group in groups.items():
        for line, rows in group.items():
            if not _agree(rows):  # the report says two things about one line
                acc.fail(f"conflict:{line}", rows, "identity",
                         f"{line} is read as {sorted({r.value for r in rows})}")
        acc.scope = (report, column)
        # the options of the mapping are never read: only the form the report declares
        shape = Mapping("", "", {"net_change_cash_includes_fx": bool(layouts.get(report, False))}, {})
        previous = groups.get((report, "comparative")) if column == "current" else None
        for identity in integrity.identities(shape):
            _identity(identity, group, previous, acc)
        _eps(group, acc)
        if column == "current" and (report, "comparative") in groups:
            _dividends(group, groups[report, "comparative"], acc)
    for (report, column, name), rows in tables.items():
        acc.scope = (report, column)
        if (report, name) in unmapped_tables:
            acc.not_checked(f"table:{name}")
        else:
            _table(name, rows, groups[report, column], official, acc)
    return acc.done()


def verdicts(readings: Sequence[Reading], coverage: Coverage) -> dict[str, Verdict]:
    """Check 1 per candidate id: it passes when something covers the reading and nothing that names it
    fails; ``sign``, ``identity`` or ``table_shape`` when a check that names it fails; ``no_check``
    otherwise."""
    ids = [r.key for r in readings]
    if len({cid for _, cid in ids}) != len(ids):
        raise ValueError("candidate ids repeat across the reports: ask for the verdicts of one report")
    failures: dict[Key, list[Failure]] = {}
    for failure in coverage.failed:
        for key in failure.cids:
            failures.setdefault(key, []).append(failure)
    out = {}
    for r in readings:
        failed = failures.get(r.key, [])
        if failed:
            whys = [f.why for f in failed]
            why = next(w for w in ("sign", "identity", "table_shape") if w in whys)
            out[r.candidate.id] = Verdict(False, "1", why, {
                "failed": [f.check_id for f in failed], "messages": [f.detail for f in failed]})
        elif r.key in coverage.covered_cids:
            out[r.candidate.id] = Verdict(True, "1", None, {
                "checks": list(coverage.covered_cids[r.key]),
                "assumed_absent": list(coverage.assumed_absent.get(r.key, []))})
        else:
            out[r.candidate.id] = Verdict(False, "1", "no_check", {})
    return out
