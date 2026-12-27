"""The share of a client-funds company's cash that is its own: a figure the company itself states apart from
the cash it holds for its clients, read by the skill in a published annual report and recorded with
``valor own-cash``.

The engine checks what it can, all of it literal: the company has client funds that fiscal year, the year is
stored, the page has a text layer, one to three whole quotations (no ellipsis, at least three words) are on
the page, and the amount is printed in a quotation as a whole number (``printed_values``). It compares the
amount with the cash the EV subtracts and, if it is more, accepts it and says so (``exceeds_liquid``). Whether
that is really the company's own cash is a judgement: the run lists it and the interrogation asks one question
about it."""

from __future__ import annotations

import json
import re
import sqlite3
from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Context, Decimal, localcontext
from pathlib import Path
from typing import Any

from valor.calc import Grid
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.metrics.blocks import has_client_funds_in, liquid
from valor.model import Fact
from valor.pagequote import (
    PageQuoteError,
    _marked_page,  # noqa: F401  (its tests reach it here)
    _whole_figures,  # noqa: F401
    check_on_page,
    check_quoted,
    check_quotes,
    check_typed,
    parted_columns,
    printed_values,  # noqa: F401  (part of this module's surface)
)
from valor.pdf import text as pdf_text  # noqa: F401  (its tests patch it here)
from valor.runfile import sha256_file
from valor.sharecount import ShareCountError, _document, _stored_document, quoted_marks, why_unproven
from valor.store import Company, Store

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
AMOUNT = re.compile(r"\d+(?:\.\d+)?")


class OwnCashError(ValueError):
    """An own cash that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class OwnCash:
    id: int
    company_id: str
    fiscal_year: int
    amount: Decimal  # in currency units
    printed: str  # as the command was given, in the scale
    scale: str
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

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.own_cash``)."""
        return {"id": self.id, "fiscal_year": self.fiscal_year, "amount": format(self.amount, "f"),
                "printed": self.printed, "scale": self.scale, "pdf_sha256": self.pdf_sha256,
                "pdf_path": self.pdf_path, "pdf_page": self.pdf_page, "quotes": list(self.quotes),
                "reason": self.reason, "cross_check": self.reference}


# The codes of the helpers this module reuses (share count, page and quotations), under its own prefix.
# Spelled out: the skill contract checks that each code it lists is written in the module that gives it.
TRANSLATED = {"share_count_no_folder": "own_cash_no_folder",
              "share_count_pdf_of_another_company": "own_cash_pdf_of_another_company",
              "share_count_document_conflict": "own_cash_document_conflict",
              "share_count_pdf_unreadable": "own_cash_pdf_unreadable",
              "page_unreadable": "own_cash_pdf_unreadable", "page_no_text_layer": "own_cash_no_text_layer",
              "page_quote_not_on_page": "own_cash_quote_not_on_page",
              "page_figure_not_quoted": "own_cash_amount_not_quoted"}


@contextmanager
def _as_own_cash() -> Iterator[None]:
    """The errors of the helpers this module reuses, under this module's codes."""
    from valor.pdf.importer import PdfImportError

    try:
        yield
    except (ShareCountError, PageQuoteError) as exc:
        raise OwnCashError(TRANSLATED.get(exc.code, exc.code), str(exc)) from exc  # none else is expected
    except PdfImportError as exc:  # the copy changed while it was made: a PDF that cannot be stored as read
        raise OwnCashError("own_cash_pdf_unreadable", str(exc)) from exc


def _amount_units(amount: str, scale: str) -> Decimal:
    if scale not in SCALES:
        raise OwnCashError("usage", f"--scale is one of {', '.join(SCALES)}, not {scale!r}")
    with _as_own_cash():
        check_typed(amount, "--amount")
    if not (amount.isascii() and AMOUNT.fullmatch(amount)):
        raise OwnCashError("usage", f"--amount {amount!r} is digits with at most a decimal point "
                                    "(548, 1.2): the separators of thousands are the quotation's business")
    with localcontext(Context(prec=len(amount) + 20)):  # the product is exact, whatever its digits
        units = Decimal(amount) * SCALES[scale]
    if units <= 0:
        raise OwnCashError("usage", "the amount of own cash is more than 0")
    if units != units.to_integral_value():
        raise OwnCashError("usage", f"{amount} {scale} is not a whole number of currency units")
    return units.to_integral_value()  # 1.2 millions is 1200000, not 1200000.0


def _check_form(fiscal_year: int, page: int, quotes: Sequence[str], reason: str) -> None:
    with _as_own_cash():
        check_quotes(quotes, "own cash")
    if page < 1 or fiscal_year < 1900:
        raise OwnCashError("usage", "the page is 1 or more and the fiscal year a year")
    if not reason.strip():
        raise OwnCashError("usage", "an own cash needs a justification (--reason)")


def _check_page(pdf: Path, page: int, quotes: Sequence[str], printed: str) -> None:
    with _as_own_cash():
        check_on_page(pdf, page, quotes, "an own cash")
        quotes = [parted_columns(pdf, page, q) for q in quotes]
        check_quoted(printed, quotes, marks=quoted_marks(pdf, page, quotes),
                     why=lambda: why_unproven(pdf, page, printed, quotes))


def _cross_check(facts: Sequence[Fact], basis_events: Sequence[Any], year: int,
                 amount: Decimal) -> dict[str, Any]:
    """The amount against the cash the EV subtracts that year. More than that is accepted and said."""
    total = liquid(Grid(list(facts), basis_events), year)
    if total.value is None:
        return {"liquid": None, "exceeds_liquid": False}
    return {"liquid": format(total.value, "f"), "exceeds_liquid": amount > total.value}


def _exists(fiscal_year: int) -> OwnCashError:
    return OwnCashError("own_cash_exists", f"there is already an own cash in force for fiscal {fiscal_year}: "
                                           "remove it first (`valor own-cash <company> remove <id>`)")


def add_own_cash(store: Store, *, company_id: str, fiscal_year: int, amount: str, scale: str, pdf: Path,
                 page: int, quotes: Sequence[str], reason: str, facts: Sequence[Fact], today: date,
                 basis_events: Sequence[Any] = (), now: datetime | None = None, url: str | None = None,
                 published: str | None = None, folder: Path | None = None,
                 own_companies: Sequence[str] = (), report: dict[str, str] | None = None) -> OwnCash:
    """Record an own cash after every check above; nothing is written if one fails (a refused command leaves
    no row, no document and no file)."""
    units = _amount_units(amount, scale)
    _check_form(fiscal_year, page, quotes, reason)
    if store.conn.execute("SELECT 1 FROM company WHERE company_id = ?", (company_id,)).fetchone() is None:
        raise OwnCashError("own_cash_unknown_company", f"no company {company_id!r} in the store")
    grid = Grid(list(facts), basis_events)
    if fiscal_year not in grid.years:
        raise OwnCashError("own_cash_year_not_stored", f"fiscal year {fiscal_year} is not stored for this "
                                                       f"company (stored: {', '.join(map(str, grid.years))})")
    if not has_client_funds_in(grid, fiscal_year):
        raise OwnCashError("own_cash_no_client_funds", f"the company has no client funds in fiscal "
                                                       f"{fiscal_year}: it has no own cash to split")
    if store.conn.execute("SELECT 1 FROM own_cash WHERE company_id = ? AND fiscal_year = ? "
                          "AND removed_at IS NULL", (company_id, fiscal_year)).fetchone():
        raise _exists(fiscal_year)  # before any document is written: the unique index stays the net of a race
    _check_page(pdf, page, quotes, amount)
    reference = _cross_check(facts, basis_events, fiscal_year, units)
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    digest = sha256_file(pdf)
    address = redact_url_secrets(url, allow=BENIGN_PARAMETERS) if url else None
    ours = [] if folder is None else [folder / f"{digest}.pdf", folder / f"{digest}.txt"]
    before = {path for path in ours if path.exists()}  # what was there is not ours to delete
    committed = False
    try:
        with _as_own_cash():
            kept = (_stored_document(store, digest, address, published, {company_id, *own_companies})
                    if url else None)
            document = (_document(pdf, digest, company_id, address, published, folder, today)
                        if address and not kept else None)
        try:
            with store.atomic() as db:
                if document is not None:
                    store.upsert_document(document)
                cur = db.execute(
                    """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256,
                           pdf_path, pdf_page, quotes, reason, reference, created_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (company_id, fiscal_year, format(units, "f"), amount, scale, digest, str(pdf.resolve()),
                     page, json.dumps([" ".join(q.split()) for q in quotes], ensure_ascii=False),
                     reason.strip(), json.dumps(reference, sort_keys=True), stamp))
        except sqlite3.IntegrityError as exc:
            raise _exists(fiscal_year) from exc
        committed = True
        assert cur.lastrowid is not None
        if report is not None and url:
            report["document"] = "already stored" if kept else "stored"
        return _get(store, cur.lastrowid)
    except BaseException:  # an interrupt too, as ``runfile.write_text`` does
        if not committed:
            for path in ours:  # a refused command leaves no file it wrote: only those this call created
                if path not in before and not _pointed_at(store, path):
                    path.unlink(missing_ok=True)
        raise


def _pointed_at(store: Store, path: Path) -> bool:
    """Whether a document row of the store points at the file (another command stored it meanwhile). When
    that cannot be told the file stays: an orphan is better than a row pointing at nothing."""
    try:
        return store.conn.execute("SELECT 1 FROM document WHERE raw_path = ? OR text_path = ?",
                                  (str(path), str(path))).fetchone() is not None
    except sqlite3.Error:
        return True


def _row(row: sqlite3.Row) -> OwnCash:
    data = dict(row)
    return OwnCash(**{**data, "amount": Decimal(data["amount"]), "quotes": tuple(json.loads(data["quotes"])),
                      "reference": json.loads(data["reference"])})


def _get(store: Store, own_id: int) -> OwnCash:
    return _row(store.conn.execute("SELECT * FROM own_cash WHERE id = ?", (own_id,)).fetchone())


def remove_own_cash(store: Store, company_id: str, own_id: int, *, now: datetime | None = None) -> OwnCash:
    found = store.conn.execute("SELECT * FROM own_cash WHERE id = ? AND company_id = ?",
                               (own_id, company_id)).fetchone()
    if found is None or found["removed_at"] is not None:
        raise OwnCashError("own_cash_not_found", f"no own cash {own_id} in force for this company")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE own_cash SET removed_at = ? WHERE id = ? AND removed_at IS NULL", (stamp, own_id))
    return _get(store, own_id)


def own_cash_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[OwnCash]:
    sql = "SELECT * FROM own_cash WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [_row(r) for r in store.conn.execute(sql + " ORDER BY fiscal_year, id", (company_id,))]


def with_own_cash(company: Company, rows: Sequence[OwnCash]) -> Company:
    """The company with its own cash by fiscal year in ``detail.own_cash`` (nothing when there is none)."""
    if not rows:
        return company
    entries = {str(r.fiscal_year): {
        "id": r.id, "amount": format(r.amount, "f"), "printed": r.printed, "scale": r.scale,
        "pdf_sha256": r.pdf_sha256, "pdf_page": r.pdf_page,
        "exceeds_liquid": bool(r.reference.get("exceeds_liquid"))} for r in rows}
    return replace(company, detail={**(company.detail or {}), "own_cash": entries})
