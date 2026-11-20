"""The official share count of a company whose filings carry no cover count (ESEF reports, PDF-only
companies): the ordinary shares issued and the treasury shares, read by the skill in a published annual
report and recorded with ``valor share-count``.

The engine checks what it can: that each quotation is on the cited page of the PDF (its text layer), that
the two numbers are printed in them, that the date is neither in the future nor before the close of the
latest stored fiscal year, and a cross-check: the shares outstanding (ordinary minus treasury) against the
weighted average shares of that year, or the net profit attributable over the basic EPS, within
``TOLERANCE`` (the profit over the EPS only when the printed EPS bounds the average within
``EPS_PRECISION``). Each of the two numbers must be a whole figure, printed inside a quotation as a whole
run of digits (``quoted_figures``). Whether the count is of the ordinary shares
outstanding is a judgement: the run lists it, and the interrogation asks one mandatory question about it.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import ROUND_DOWN, ROUND_UP, Decimal
from pathlib import Path
from typing import Any

from valor.citations import ELLIPSIS, _whole_words, occurs
from valor.documents import normalise_for_match
from valor.model import Fact
from valor.pdf import text as pdf_text
from valor.runfile import sha256_file
from valor.store import Company, Store

TOLERANCE = Decimal("0.15")  # |outstanding / weighted - 1|: buybacks of a year pass, a 3:2 split does not
MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
EPS_PRECISION = Decimal("0.01")  # the printed EPS must bound the implied average shares within this


class ShareCountError(ValueError):
    """A count that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class ShareCount:
    id: int
    company_id: str
    ordinary: int
    treasury: int
    as_of: str
    pdf_sha256: str
    pdf_path: str
    pdf_page: int
    quotes: tuple[str, ...]
    reason: str
    reference: dict[str, Any]
    created_at: str
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    @property
    def outstanding(self) -> int:
        return self.ordinary - self.treasury

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.share_counts``)."""
        return {"id": self.id, "as_of": self.as_of, "ordinary": self.ordinary, "treasury": self.treasury,
                "outstanding": self.outstanding, "pdf_sha256": self.pdf_sha256, "pdf_path": self.pdf_path,
                "pdf_page": self.pdf_page, "quotes": list(self.quotes), "reason": self.reason,
                "cross_check": self.reference}


# digit groups joined by single separators (as normalised), not the tail of a longer run that the span of a
# quotation or the break between two rows cut
RUN = re.compile(r"(?<!\d)(?<!\d[ ,.'])\d+(?:[ ,.']\d+)*")


def _digits(run: str) -> str | None:
    """The digits of a run that reads as a whole number: plain digits, or a group of one to three digits
    and groups of exactly three, all joined by one kind of separator. Any other run (a decimal tail, mixed
    separators, a group of another size) reads as no whole number."""
    groups = re.split(r"[ ,.']", run)
    if len(groups) == 1:
        return run
    one_kind = len(set(re.findall(r"[ ,.']", run))) == 1
    if one_kind and len(groups[0]) <= 3 and all(len(g) == 3 for g in groups[1:]):
        return "".join(groups)
    return None


def quoted_figures(pdf: Path, page: int, quotes: Sequence[str]) -> set[int]:
    """The whole numbers a quotation prints, as the page prints them: inside the span of the page that a
    quotation matched, the maximal runs of digit groups joined by single separators (a space, a comma, a
    dot, an apostrophe) that read as a whole number (``_digits``). Any other character ends a run: a letter,
    a sign, a parenthesis, a ``~``, a ``%``, the punctuation after a figure, the edge of the span and the
    break between two rows. A run that the page continues before the span, or after the end of a row, is the
    piece of a longer number cut by a quotation or a line break, and is not read. ``3 691 345`` is 3691345
    and neither 3 nor 345, and a ``345`` that the page prints elsewhere (a page number) is not the ``345`` of
    the quotation. A figure that a quotation joins to another by the same separator (two columns,
    ``note 7 691 345``) is one run, and reads as that or as nothing."""
    rows = [text for text in (normalise_for_match(row.text) for row in pdf_text.rows(pdf, page)) if text]
    haystack = " ".join(rows)
    bounds: list[tuple[int, int]] = []
    start = 0
    for text in rows:
        bounds.append((start, start + len(text)))
        start += len(text) + 1
    found: set[int] = set()
    for quote in quotes:
        for matched in _whole_words(normalise_for_match(quote)).finditer(haystack):
            for n, (lo, hi) in enumerate(bounds):
                # a row that ends in a digit before a row that starts with one may be one number cut in two
                cut_after = n + 1 < len(rows) and rows[n + 1][0].isdecimal()
                for run in RUN.finditer(haystack, max(matched.start(), lo), min(matched.end(), hi)):
                    if run.end() == hi and cut_after:
                        continue
                    digits = _digits(run.group())
                    if digits is not None and str(int(digits)) == digits:
                        found.add(int(digits))
    return found


def latest_year(facts: Sequence[Fact]) -> tuple[int, str] | None:
    """The latest fiscal year some filing reports, and its period end."""
    known = [f for f in facts if f.value is not None]
    if not known:
        return None
    year = max(f.fiscal_year for f in known)
    return year, max(f.period_end for f in known if f.fiscal_year == year)


def _shown(ratio: Decimal) -> str:
    """The ratio to three decimals, rounded away from 1 when the usual rounding would land inside the
    tolerance: a refusal never shows a ratio that is within it."""
    shown = ratio.quantize(Decimal("0.001"))
    if abs(shown - 1) <= TOLERANCE:
        shown = ratio.quantize(Decimal("0.001"), rounding=ROUND_UP if ratio > 1 else ROUND_DOWN)
    return format(shown, "f")


def _eps_bounds_the_average(eps: Decimal) -> bool:
    """Whether half a unit of the last printed digit of the EPS is at most ``EPS_PRECISION`` of it: the
    profit over a rounded EPS is only as exact as that."""
    half = Decimal(1).scaleb(eps.as_tuple().exponent) / 2
    return half <= abs(eps) * EPS_PRECISION


def cross_check(facts: Sequence[Fact], fiscal_year: int, outstanding: int) -> dict[str, Any]:
    got = {f.line_item: f.value for f in facts if f.fiscal_year == fiscal_year and f.value is not None
           and f.line_item in ("shares_basic", "net_profit_attrib", "eps_basic")}
    if got.get("shares_basic"):
        reference, basis = got["shares_basic"], "shares_basic"
    elif got.get("net_profit_attrib") is not None and got.get("eps_basic"):
        if not _eps_bounds_the_average(got["eps_basic"]):
            raise ShareCountError("share_count_not_cross_checked",
                                  f"the basic EPS of fiscal {fiscal_year} ({got['eps_basic']}) is printed "
                                  "with too few digits to give the average shares: the count cannot be "
                                  "checked")
        reference, basis = got["net_profit_attrib"] / got["eps_basic"], "net_profit_attrib/eps_basic"
    else:
        raise ShareCountError("share_count_not_cross_checked",
                              f"fiscal {fiscal_year} has no weighted average shares and no net profit with "
                              "a basic EPS: the count cannot be checked")
    if reference <= 0:
        raise ShareCountError("share_count_not_cross_checked",
                              f"the {basis} of fiscal {fiscal_year} is not positive: the count cannot be "
                              "checked")
    ratio = Decimal(outstanding) / reference
    entry = {"fiscal_year": fiscal_year, "basis": basis,
             "reference": format(reference.quantize(Decimal(1)), "f"),
             "ratio": format(ratio.quantize(Decimal("0.001")), "f"), "tolerance": format(TOLERANCE, "f")}
    if abs(ratio - 1) > TOLERANCE:
        raise ShareCountError("share_count_cross_check",
                              f"{outstanding} shares outstanding against {entry['reference']} ({basis}, "
                              f"fiscal {fiscal_year}): ratio {_shown(ratio)}, tolerance {TOLERANCE}")
    return entry


def _check_form(page: int, ordinary: int, treasury: int, quotes: Sequence[str], reason: str) -> None:
    if not 1 <= len(quotes) <= MAX_QUOTES:
        raise ShareCountError("usage", f"give from 1 to {MAX_QUOTES} quotations (--quote), not {len(quotes)}")
    for quote in quotes:
        if ELLIPSIS.search(quote):
            raise ShareCountError("usage", "a quotation of a share count is whole: no ellipsis")
        if sum(1 for w in quote.split() if re.search(r"[^\W\d_]", w)) < MIN_QUOTE_WORDS:
            raise ShareCountError("usage", f"each quotation needs at least {MIN_QUOTE_WORDS} words, not only "
                                           f"numbers: {quote!r}")
    if page < 1 or ordinary <= 0 or not 0 <= treasury < ordinary:
        raise ShareCountError("usage", "the page is 1 or more, the ordinary shares more than 0 and the "
                                       "treasury shares from 0 to fewer than the ordinary ones")
    if not reason.strip():
        raise ShareCountError("usage", "a share count needs a justification (--reason)")


def _check_date(as_of: str, today: date, latest: tuple[int, str] | None) -> None:
    try:
        when = date.fromisoformat(as_of)
        canonical = when.isoformat() == as_of  # exactly YYYY-MM-DD: not 20260101, not 2026-W01-1
    except ValueError:
        canonical = False
    if not canonical:
        raise ShareCountError("usage", f"--as-of is a date, YYYY-MM-DD, not {as_of!r}")
    if when > today:
        raise ShareCountError("share_count_future", f"the count is dated {as_of}, after today ({today})")
    if latest is not None and when < date.fromisoformat(latest[1]):
        raise ShareCountError("share_count_older_than_annual",
                              f"the count is dated {as_of}, before the close of fiscal {latest[0]} "
                              f"({latest[1]}): read the count of that report")


def _check_page(pdf: Path, page: int, quotes: Sequence[str], ordinary: int, treasury: int) -> None:
    if not pdf_text.has_text_layer(pdf, page):
        raise ShareCountError("share_count_no_text_layer", f"page {page} of {pdf.name} has no text layer: "
                              "a scanned page cannot back a count")
    haystack = normalise_for_match(pdf_text.page_text(pdf, page))
    for quote in quotes:
        if not occurs([normalise_for_match(quote)], haystack):
            raise ShareCountError("share_count_quote_not_on_page", f"{quote!r} is not on page {page} of "
                                  f"{pdf.name}: quote the words as the page prints them")
    figures = quoted_figures(pdf, page, quotes)
    for what, number in (("ordinary", ordinary), ("treasury", treasury)):
        if number not in figures:
            raise ShareCountError("share_count_number_not_quoted",
                                  f"the {what} shares ({number}) are not printed in any quotation as a whole "
                                  "figure of the page: quote the row that gives them")


def add_share_count(store: Store, *, company_id: str, pdf: Path, page: int, ordinary: int, treasury: int,
                    as_of: str, quotes: Sequence[str], reason: str, facts: Sequence[Fact], today: date,
                    now: datetime | None = None) -> ShareCount:
    """Record a count after every check above; nothing is written if one fails."""
    _check_form(page, ordinary, treasury, quotes, reason)
    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise ShareCountError("share_count_unknown_company", f"no company {company_id!r} in the store")
    latest = latest_year(facts)
    _check_date(as_of, today, latest)
    _check_page(pdf, page, quotes, ordinary, treasury)
    if latest is None:
        raise ShareCountError("share_count_not_cross_checked", "no fiscal year is stored for this company")
    reference = cross_check(facts, latest[0], ordinary - treasury)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            cur = db.execute(
                """INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path,
                       pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                (company_id, ordinary, treasury, as_of, sha256_file(pdf), str(pdf.resolve()), page,
                 json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False), reason.strip(),
                 json.dumps(reference, sort_keys=True), stamp))
    except sqlite3.IntegrityError as exc:
        raise ShareCountError("share_count_exists", "there is already a share count in force for this "
                                                    "company: remove it first (`valor share-count remove "
                                                    "<id>`)") from exc
    assert cur.lastrowid is not None
    return get_share_count(store, cur.lastrowid)


def _row(row: sqlite3.Row) -> ShareCount:
    data = dict(row)
    return ShareCount(**{**data, "quotes": tuple(json.loads(data["quotes"])),
                         "reference": json.loads(data["reference"])})


def get_share_count(store: Store, count_id: int) -> ShareCount:
    row = store.conn.execute("SELECT * FROM share_count WHERE id = ?", (count_id,)).fetchone()
    if row is None:
        raise ShareCountError("share_count_not_found", f"no share count with id {count_id}")
    return _row(row)


def remove_share_count(store: Store, count_id: int, *, now: datetime | None = None) -> ShareCount:
    current = get_share_count(store, count_id)
    if not current.active:
        raise ShareCountError("share_count_not_found", f"share count {count_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE share_count SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                   (stamp, count_id))
    return get_share_count(store, count_id)


def share_counts_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[ShareCount]:
    sql = "SELECT * FROM share_count WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(sql + " ORDER BY id", (company_id,))]


def active_share_count(store: Store, company_id: str) -> ShareCount | None:
    found = share_counts_for(store, company_id)
    return found[0] if found else None


def with_share_count(company: Company, count: ShareCount | None, latest_end: str | None) -> Company:
    """The company with its official count in ``detail.official_count``; a count dated before the close of
    the latest fiscal year is kept but not used (``older_than_annual``)."""
    if count is None:
        return company
    status = "ok" if latest_end is None or count.as_of >= latest_end else "older_than_annual"
    official = {"status": status, "shares": str(count.outstanding), "as_of": count.as_of,
                "source": "annual_report_pdf", "pdf_sha256": count.pdf_sha256, "pdf_page": count.pdf_page,
                "share_count_id": count.id, "cross_check": count.reference}
    return replace(company, detail={**(company.detail or {}), "official_count": official})
