"""The candidates file: what the skill read off a report's pages, one file per report (Plan 6, Task 4).

Format ``valor-pdf-candidates/1``. This module only checks the shape and the few facts that need no
engine (the year of a column, the months of an interim, no derived row): it reads no number, and the
printed text stays text until ``printed.parse`` meets it with the format the report declares.
``ReportHeader`` carries the comparative period as ``comparative_start`` and ``comparative_end`` (the
file nests them under ``comparative``).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date
from pathlib import Path

from valor.pdf.printed import SCALES

FORMAT = "valor-pdf-candidates/1"
STATEMENTS = ("income", "balance", "cash_flow", "notes")
KINDS = ("annual", "interim", "prospectus")
INTERIM_MONTHS = (3, 6, 9, 12)
SHA256 = re.compile(r"[0-9a-f]{64}")
CURRENCY = re.compile(r"[A-Z]{3}")
COMPANY_KEYS = ("name", "isin", "standard", "currency", "country", "ticker")
THOUSANDS = (" ", ".", ",", "'")
DAYS_PER_MONTH = 30.4375


class CandidateError(Exception):
    """``code`` is one of ``candidates_format``, ``candidates_shape``, ``candidates_duplicate_id``,
    ``candidates_derived``, ``candidates_months`` and ``candidates_year``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class StatementPages:
    printed_page: int
    pdf_page: int


@dataclass(frozen=True)
class ReportHeader:
    file: str
    sha256: str
    url: str | None
    kind: str
    fiscal_year: int
    period_start: date
    period_end: date
    months: int
    comparative_start: date
    comparative_end: date
    balance_comparative_end: date | None
    net_change_includes_fx: bool
    language: str
    decimal: str
    thousands: str
    negative: str
    carve_out: bool
    published: date
    statements: dict[str, StatementPages]
    scale_note_page: int | None
    currency_change_page: int | None


@dataclass(frozen=True)
class Candidate:
    id: str
    statement: str
    label: str
    printed: str
    column: str
    year: int
    page: int  # of the PDF, 1-based
    scale: str
    currency: str
    table: str | None
    role: str | None
    in_total: int
    restatement_page: int | None
    derived: bool


@dataclass(frozen=True)
class CandidateFile:
    company: dict
    report: ReportHeader
    candidates: tuple[Candidate, ...]


def _shape(where: str, field: str, why: str) -> CandidateError:
    return CandidateError("candidates_shape", f"{where}: field {field!r} {why}")


def _get(obj: dict, where: str, field: str, default=...):
    if field not in obj:
        if default is ...:
            raise _shape(where, field, "is missing")
        return default
    return obj[field]


def _text(obj: dict, where: str, field: str, *, optional: bool = False) -> str | None:
    value = _get(obj, where, field, None if optional else ...)
    if value is None and optional:
        return None
    if not isinstance(value, str) or not value.strip():
        raise _shape(where, field, "must be a non-empty text")
    return value


def _int(obj: dict, where: str, field: str, *, optional: bool = False, minimum: int = 1) -> int | None:
    value = _get(obj, where, field, None if optional else ...)
    if value is None and optional:
        return None
    if type(value) is not int or value < minimum:
        raise _shape(where, field, f"must be a whole number of at least {minimum}")
    return value


def _bool(obj: dict, where: str, field: str, default: bool) -> bool:
    value = _get(obj, where, field, default)
    if type(value) is not bool:
        raise _shape(where, field, "must be true or false")
    return value


def _date(obj: dict, where: str, field: str, *, optional: bool = False) -> date | None:
    value = _get(obj, where, field, None if optional else ...)
    if value is None and optional:
        return None
    try:
        if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
            raise ValueError(value)
        return date.fromisoformat(value)
    except ValueError:
        raise _shape(where, field, "must be a date as YYYY-MM-DD") from None


def _choice(obj: dict, where: str, field: str, allowed, *, optional: bool = False):
    value = _get(obj, where, field, None if optional else ...)
    if value is None and optional:
        return None
    if not isinstance(value, str) or value not in allowed:
        raise _shape(where, field, f"must be one of {', '.join(allowed)}")
    return value


def _object(value, where: str, field: str) -> dict:
    if not isinstance(value, dict):
        raise _shape(where, field, "must be an object")
    return value


def _statements(report: dict) -> dict[str, StatementPages]:
    raw = _object(_get(report, "report", "statements"), "report", "statements")
    out = {}
    for name, pages in raw.items():
        if name not in STATEMENTS:
            raise _shape("report", f"statements.{name}", f"is not one of {', '.join(STATEMENTS)}")
        where = f"report.statements.{name}"
        pages = _object(pages, "report", f"statements.{name}")
        out[name] = StatementPages(_int(pages, where, "printed_page"), _int(pages, where, "pdf_page"))
    return out


def _report(raw: dict) -> ReportHeader:
    where = "report"
    comparative = _object(_get(raw, where, "comparative"), where, "comparative")
    thousands = _get(raw, where, "thousands")  # a space is a valid value, so no strip() check
    if thousands in ("\u00a0", "\u2009", "\u202f"):
        thousands = " "
    elif thousands == "\u2019":
        thousands = "'"
    if not isinstance(thousands, str) or thousands not in THOUSANDS:
        raise _shape(where, "thousands", "must be a space, '.', ',' or an apostrophe")
    decimal = _choice(raw, where, "decimal", (".", ","))
    if decimal == thousands:
        raise _shape(where, "thousands", "must differ from the decimal separator")
    return ReportHeader(
        file=_text(raw, where, "file"),
        sha256=_sha(raw),
        url=_text(raw, where, "url", optional=True),
        kind=_choice(raw, where, "kind", KINDS),
        fiscal_year=_int(raw, where, "fiscal_year"),
        period_start=_date(raw, where, "period_start"),
        period_end=_date(raw, where, "period_end"),
        months=_int(raw, where, "months"),
        comparative_start=_date(comparative, "report.comparative", "period_start"),
        comparative_end=_date(comparative, "report.comparative", "period_end"),
        balance_comparative_end=_date(raw, where, "balance_comparative_end", optional=True),
        net_change_includes_fx=_bool(raw, where, "net_change_includes_fx", False),
        language=_text(raw, where, "language"),
        decimal=decimal,
        thousands=thousands,
        negative=_choice(raw, where, "negative", ("parentheses", "minus")),
        carve_out=_bool(raw, where, "carve_out", False),
        published=_date(raw, where, "published"),
        statements=_statements(raw),
        scale_note_page=_int(raw, where, "scale_note_page", optional=True),
        currency_change_page=_int(raw, where, "currency_change_page", optional=True),
    )


def _sha(raw: dict) -> str:
    value = _get(raw, "report", "sha256")
    if not isinstance(value, str) or not SHA256.fullmatch(value):
        raise _shape("report", "sha256", "must be 64 lower-case hex digits")
    return value


def _currency(obj: dict, where: str) -> str:
    value = _text(obj, where, "currency")
    if not CURRENCY.fullmatch(value):
        raise _shape(where, "currency", "must be a three-letter ISO code in capitals")
    return value


def _company(raw: dict) -> dict:
    for key in COMPANY_KEYS:
        _text(raw, "company", key)
    if not CURRENCY.fullmatch(raw["currency"]):
        raise _shape("company", "currency", "must be a three-letter ISO code in capitals")
    return raw


def _candidate(raw, index: int) -> Candidate:
    obj = _object(raw, f"candidates[{index}]", "(the entry)")
    ident = obj.get("id")
    if not isinstance(ident, str) or not ident.strip():
        raise _shape(f"candidates[{index}]", "id", "must be a non-empty text")
    where = f"candidate {ident}"
    in_total = _get(obj, where, "in_total", 1)
    if type(in_total) is not int or in_total not in (1, -1):
        raise _shape(where, "in_total", "must be 1 or -1")
    table = _text(obj, where, "table", optional=True)
    role = _choice(obj, where, "role", ("part", "total"), optional=True)
    if (table is None) != (role is None):
        raise _shape(where, "table", "and 'role' must both be given or both left out")
    return Candidate(
        id=ident,
        statement=_choice(obj, where, "statement", STATEMENTS),
        label=_text(obj, where, "label"),
        printed=_text(obj, where, "printed"),
        column=_choice(obj, where, "column", ("current", "comparative")),
        year=_int(obj, where, "year"),
        page=_int(obj, where, "page"),
        scale=_choice(obj, where, "scale", tuple(SCALES)),
        currency=_currency(obj, where),
        table=table,
        role=role,
        in_total=in_total,
        restatement_page=_int(obj, where, "restatement_page", optional=True),
        derived=_bool(obj, where, "derived", False),
    )


def _periods(report: ReportHeader) -> None:
    """The months the report says are the months its dates span; the comparative ends first."""
    for start, end, what in ((report.period_start, report.period_end, "period"),
                             (report.comparative_start, report.comparative_end, "comparative")):
        if start >= end:
            raise CandidateError("candidates_months", f"the {what} starts on {start}, not before {end}")
    if report.comparative_end >= report.period_start:
        raise CandidateError("candidates_months", "the comparative must end before the period starts")
    spanned = round(((report.period_end - report.period_start).days + 1) / DAYS_PER_MONTH)
    if spanned != report.months:
        raise CandidateError(
            "candidates_months",
            f"the report says {report.months} months but its dates span {spanned}",
        )


def load(path: Path) -> CandidateFile:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError) as exc:
        raise CandidateError("candidates_format", f"cannot read {path}: {exc}") from None
    if not isinstance(doc, dict) or doc.get("format") != FORMAT:
        raise CandidateError("candidates_format", f"the file is not {FORMAT}")
    company = _company(_object(_get(doc, "file", "company"), "file", "company"))
    report = _report(_object(_get(doc, "file", "report"), "file", "report"))
    entries = _get(doc, "file", "candidates")
    if not isinstance(entries, list):
        raise _shape("file", "candidates", "must be a list")
    if not entries:
        raise _shape("file", "candidates", "must not be empty")
    candidates = tuple(_candidate(raw, i) for i, raw in enumerate(entries))
    for cand in candidates:
        if cand.statement not in report.statements:
            raise _shape(f"candidate {cand.id}", "statement", "is not one of the report's statements")
    seen = set()
    for cand in candidates:
        if cand.id in seen:
            raise CandidateError("candidates_duplicate_id", f"candidate {cand.id} appears twice")
        seen.add(cand.id)
    for cand in candidates:
        if cand.derived:
            raise CandidateError(
                "candidates_derived",
                f"candidate {cand.id} is derived: true; a figure the page does not print is not a candidate",
            )
    if report.kind == "interim" and report.months not in INTERIM_MONTHS:
        raise CandidateError(
            "candidates_months", f"an interim report covers 3, 6, 9 or 12 months, not {report.months}"
        )
    _periods(report)
    for cand in candidates:
        want = report.fiscal_year if cand.column == "current" else report.fiscal_year - 1
        if cand.year != want:
            raise CandidateError(
                "candidates_year",
                f"candidate {cand.id}: a {cand.column} column is {want} in this report, not {cand.year}",
            )
    return CandidateFile(company, report, candidates)
