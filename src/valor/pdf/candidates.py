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
from datetime import date, timedelta
from pathlib import Path

from valor.esef.report import fiscal_year_label
from valor.pdf import text as pdf_text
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
# how far the declared dates may stray from where the report's own dates put them: a 52 or 53 week year
# closes a few days from the last day of a month, and its comparative the same
CLOSE_DAYS = 7


class CandidateError(Exception):
    """``code`` is one of ``candidates_format``, ``candidates_shape``, ``candidates_duplicate_id``,
    ``candidates_derived``, ``candidates_months``, ``candidates_year`` and ``candidates_invalid``."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class StatementPages:
    printed_page: int | str  # a number, or "F-<n>" for the financial pages of a prospectus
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


def _printed_page(obj: dict, where: str) -> int | str:
    """A printed page: a whole number, or ``"F-<n>"`` (a prospectus's financial pages: a series of its own,
    never the plain page with the same digits)."""
    value = _get(obj, where, "printed_page")
    if isinstance(value, str):
        label = pdf_text.page_label(value)
        if isinstance(label, str):  # «12» as text is no page: a number is a JSON number
            return label
    elif type(value) is int and value >= 1:
        return value
    raise _shape(where, "printed_page", 'must be a whole number of at least 1, or "F-<n>" for the '
                                        "financial pages of a prospectus")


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
        out[name] = StatementPages(_printed_page(pages, where), _int(pages, where, "pdf_page"))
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
    spanned = _span(report.period_start, report.period_end)
    if spanned != report.months:
        raise CandidateError(
            "candidates_months",
            f"the report says {report.months} months but its dates span {spanned}",
        )


def _span(start: date, end: date) -> int:
    return round(((end - start).days + 1) / DAYS_PER_MONTH)


def _year_before(day: date) -> date:
    return day.replace(year=day.year - 1, day=min(day.day, 28 if day.month == 2 else day.day))


def check_dates(report: ReportHeader) -> None:
    """The years and the comparative the header declares are where its own dates put them, or
    ``candidates_invalid`` (final review, findings 1 and 5).

    ``fiscal_year`` is the engine's label of the period end, whatever the page prints (decision 0002,
    ``fiscal_year_label``), and the comparative's end carries the label of the year before. An interim
    is labelled as the engine labels one (``interim._fiscal_year``): the fiscal year of the annual close
    at or after its end, which the header does not give, so the label of its end or the one after. An
    annual report's comparative (and a prospectus's) ends within ``CLOSE_DAYS`` of the day before the
    period starts and covers as many months, or twelve beside a transition year (the ruling of Task 3);
    its ``balance_comparative_end`` is within ``CLOSE_DAYS`` of the comparative's end. An interim's
    comparative is the same period of the year before (the plan's rule of check 2), ending within
    ``CLOSE_DAYS`` of a year before the period end, and its balance sheet is that of the year end between
    the two periods: after the comparative ends and before the period starts."""
    def invalid(why: str) -> CandidateError:
        return CandidateError("candidates_invalid", why)

    if report.carve_out and report.kind != "prospectus":  # a stored header is held to it too (recheck)
        raise invalid(
            f"carve_out is true on a report of kind {report.kind!r}: the combined statements of a spun-off "
            "company come from its listing prospectus, so declare kind 'prospectus' or carve_out false")
    interim = report.kind == "interim"
    label = fiscal_year_label(report.period_end)
    labels = (label, label + 1) if interim else (label,)
    if report.fiscal_year not in labels:
        named = " or ".join(map(str, labels))
        raise invalid(
            f"fiscal_year is {report.fiscal_year}, but a period that ends on {report.period_end} is "
            f"fiscal year {named} (the year of its end, less one when it ends in January to March"
            + ("; an interim, that of the year end at or after it" if interim else "")
            + f"): declare {named} whatever the page prints, and the years of the candidates with it")
    before = fiscal_year_label(report.comparative_end)
    if report.fiscal_year - 1 not in ((before, before + 1) if interim else (before,)):
        raise invalid(f"the comparative ends on {report.comparative_end}, which is fiscal year {before}, "
                      f"not {report.fiscal_year - 1}, the year before the report's {report.fiscal_year}")
    months = _span(report.comparative_start, report.comparative_end)
    wanted = report.months if interim or report.months == 12 else 12
    if months != wanted:
        raise invalid(f"the comparative spans {months} months, not the {wanted} of the report's "
                      f"comparative column (the report spans {report.months})")
    if interim:
        due, what = _year_before(report.period_end), "a year before the period end"
    else:
        due, what = report.period_start - timedelta(days=1), "the day before the period starts"
    if abs((report.comparative_end - due).days) > CLOSE_DAYS:
        raise invalid(f"the comparative ends on {report.comparative_end}, not within {CLOSE_DAYS} days of "
                      f"{due}, {what}: it is not the report's comparative period")
    balance = report.balance_comparative_end
    if balance is None:
        return
    if interim and not report.comparative_end <= balance < report.period_start:
        raise invalid(f"balance_comparative_end is {balance}: an interim's comparative balance sheet is "
                      f"that of the year end between its comparative ({report.comparative_end}) and its "
                      f"period ({report.period_start})")
    if not interim and abs((balance - report.comparative_end).days) > CLOSE_DAYS:
        raise invalid(f"balance_comparative_end is {balance}, not within {CLOSE_DAYS} days of the "
                      f"comparative's end ({report.comparative_end})")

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
    check_dates(report)
    for cand in candidates:
        want = report.fiscal_year if cand.column == "current" else report.fiscal_year - 1
        if cand.year != want:
            raise CandidateError(
                "candidates_year",
                f"candidate {cand.id}: a {cand.column} column is {want} in this report, not {cand.year}",
            )
    return CandidateFile(company, report, candidates)
