"""The official share count of a company whose filings carry no cover count (ESEF reports, PDF-only
companies): the ordinary shares issued and the treasury shares, read by the skill in a published annual
report and recorded with ``valor share-count``.

The engine checks what it can: that each quotation is on the cited page of the PDF (its text layer), that
the two numbers are printed in them, that the date is neither in the future nor before the close of the
latest stored fiscal year, and a cross-check: the shares outstanding (ordinary minus treasury) against the
weighted average shares of that year, or the net profit attributable over the basic EPS, within
``TOLERANCE``. Whether the count is of the ordinary shares outstanding is a
judgement: the run lists it, and the interrogation asks one mandatory question about it.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Sequence
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.citations import ELLIPSIS, occurs
from valor.documents import normalise_for_match
from valor.model import Fact
from valor.pdf import text as pdf_text
from valor.runfile import sha256_file
from valor.store import Company, Store

TOLERANCE = Decimal("0.15")  # |outstanding / weighted - 1|: buybacks of a year pass, a 3:2 split does not
MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
SEPARATORS = (",", ".", " ", " ", " ", " ", "'", "’")
NO_FILING_FOR_YEAR = "no_filing_for_year"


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


def _grouped(n: int, separator: str) -> str:
    return f"{n:,}".replace(",", separator)


def quotes_number(quotes: Sequence[str], n: int) -> bool:
    """Whether a quotation prints ``n``, with or without a thousands separator, and not inside a longer
    number (``1,141,331,634``) or before decimals (``141,331,634.5``)."""
    forms = {str(n), *(_grouped(n, s) for s in SEPARATORS)}
    for quote in quotes:
        for form in forms:
            if re.search(rf"(?<!\d)(?<!\d[,.]){re.escape(form)}(?!\d)(?![,.]\d)", quote):
                return True
    return False


def latest_year(facts: Sequence[Fact]) -> tuple[int, str] | None:
    """The latest fiscal year some filing reports, and its period end."""
    known = [f for f in facts if f.value is not None and f.reason != NO_FILING_FOR_YEAR]
    if not known:
        return None
    year = max(f.fiscal_year for f in known)
    return year, max(f.period_end for f in known if f.fiscal_year == year)


def cross_check(facts: Sequence[Fact], fiscal_year: int, outstanding: int) -> dict[str, Any]:
    got = {f.line_item: f.value for f in facts if f.fiscal_year == fiscal_year and f.value is not None
           and f.line_item in ("shares_basic", "net_profit_attrib", "eps_basic")}
    if got.get("shares_basic"):
        reference, basis = got["shares_basic"], "shares_basic"
    elif got.get("net_profit_attrib") is not None and got.get("eps_basic"):
        reference, basis = got["net_profit_attrib"] / got["eps_basic"], "net_profit_attrib/eps_basic"
    else:
        raise ShareCountError("share_count_not_cross_checked",
                              f"fiscal {fiscal_year} has no weighted average shares and no net profit with "
                              "a basic EPS: the count cannot be checked")
    if reference <= 0:
        raise ShareCountError("share_count_not_cross_checked", f"the {basis} of fiscal {fiscal_year} is not "
                                                               "positive: the count cannot be checked")
    ratio = Decimal(outstanding) / reference
    entry = {"fiscal_year": fiscal_year, "basis": basis,
             "reference": format(reference.quantize(Decimal(1)), "f"),
             "ratio": format(ratio.quantize(Decimal("0.001")), "f"), "tolerance": format(TOLERANCE, "f")}
    if abs(ratio - 1) > TOLERANCE:
        raise ShareCountError("share_count_cross_check",
                              f"{outstanding} shares outstanding are {entry['ratio']} times the {basis} of "
                              f"fiscal {fiscal_year} ({entry['reference']}): more than {TOLERANCE} apart: is "
                              "it the count of the ordinary shares outstanding at that date?")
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


def _check_date(as_of: str, today: date, latest: tuple[int, str] | None) -> date:
    try:
        when = date.fromisoformat(as_of)
    except ValueError:
        raise ShareCountError("usage", f"--as-of is a date, YYYY-MM-DD, not {as_of!r}") from None
    if when > today:
        raise ShareCountError("share_count_future", f"the count is dated {as_of}, after today ({today})")
    if latest is not None and as_of < latest[1]:
        raise ShareCountError("share_count_older_than_annual",
                              f"the count is dated {as_of}, before the close of fiscal {latest[0]} "
                              f"({latest[1]}): read the count of that report")
    return when


def _check_page(pdf: Path, page: int, quotes: Sequence[str], ordinary: int, treasury: int) -> None:
    if not pdf_text.has_text_layer(pdf, page):
        raise ShareCountError("share_count_no_text_layer", f"page {page} of {pdf.name} has no text layer: "
                              "a scanned page cannot back a count")
    haystack = normalise_for_match(pdf_text.page_text(pdf, page))
    for quote in quotes:
        if not occurs([normalise_for_match(quote)], haystack):
            raise ShareCountError("share_count_quote_not_on_page", f"{quote!r} is not on page {page} of "
                                  f"{pdf.name}: quote the words as the page prints them")
    for what, number in (("ordinary", ordinary), ("treasury", treasury)):
        if not quotes_number(quotes, number):
            raise ShareCountError("share_count_number_not_quoted", f"the {what} shares ({number}) are not "
                                  "printed in any quotation: quote the row that gives them")


def add_share_count(store: Store, *, company_id: str, pdf: Path, page: int, ordinary: int, treasury: int,
                    as_of: str, quotes: Sequence[str], reason: str, facts: Sequence[Fact], today: date,
                    now: datetime | None = None) -> ShareCount:
    """Record a count after every check above; nothing is written if one fails."""
    _check_form(page, ordinary, treasury, quotes, reason)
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
