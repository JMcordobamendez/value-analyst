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
from valor.citations import ELLIPSIS, occurs
from valor.documents import normalise_for_match
from valor.http import BENIGN_PARAMETERS, redact_url_secrets
from valor.metrics.blocks import client_funds_lines, liquid
from valor.model import Fact
from valor.pdf import text as pdf_text
from valor.pdf.text import Row
from valor.runfile import sha256_file
from valor.sharecount import ShareCountError, _document, _stored_document
from valor.store import Company, Store

SCALES = {"units": 1, "thousands": 1_000, "millions": 1_000_000, "billions": 1_000_000_000}
MAX_QUOTES = 3
MIN_QUOTE_WORDS = 3
AMOUNT = re.compile(r"\d+(?:\.\d+)?")
# the spaces a page may print between the groups of a figure: every Unicode space that is not a line or
# paragraph break (no-break, the en/em/figure/thin/hair spaces, narrow no-break, medium mathematical,
# ideographic)
GROUP_SPACE_CHARS = ("\u00a0\u2000\u2001\u2002\u2003\u2004\u2005\u2006\u2007\u2008\u2009\u200a"
                     "\u202f\u205f\u3000")
SEPARATORS = ".,'" + GROUP_SPACE_CHARS
_SEP = re.escape(SEPARATORS)
# a run of digit groups joined by single separators, glued to nothing before it (a letter, a digit, a hyphen,
# a separator, or a digit and a plain space) nor followed by a digit group after a plain space
RUN = re.compile(rf"(?<![\w\-{_SEP}])(?<!\d )\d+(?:[{_SEP}]\d+)*(?![\d])(?! \d)(?![{_SEP}]\d)")
# The match folds the spaces of the groups of a figure into plain spaces, which also separate two columns, so
# they are marked before it (those that survive inside a word; the others are marked by their geometry).
GROUP_SPACES = re.compile(rf"(?<=\d)[{GROUP_SPACE_CHARS}](?=\d)")
# what the reader sees as one character, as ``normalise_for_match`` reads it: any white space that is not a
# space of a figure is one plain space, the zero-width space and the soft hyphen are nothing, and the
# typographic apostrophes and dashes are the ASCII ones
OTHER_SPACES = re.compile(rf"[^\S{GROUP_SPACE_CHARS}]+")
INVISIBLE = str.maketrans("", "", "\u200b\u00ad")
FOLD = str.maketrans({**dict.fromkeys("\u2019\u2018\u02bc\u2032\u00b4", "'"),
                      **dict.fromkeys([*map(chr, range(0x2010, 0x2016)), "\u2212"], "-")})
LAST_GROUP = re.compile(r"(?<!\d)\d{1,3}$")
FIRST_GROUP = re.compile(r"^\d{3}(?!\d)")
JOINED = "\u2063"  # an invisible separator the normalisation leaves alone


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


def _is_thousands(parts: list[str]) -> bool:
    return (len(parts[0]) <= 3 and not parts[0].startswith("0")
            and all(len(p) == 3 for p in parts[1:]))


def _run_values(run: str) -> set[Decimal]:
    """Every number a run of digit groups can be: all its separators thousands marks (one kind, groups of
    three), or its last separator the decimal mark and the others thousands marks of another kind."""
    seps = re.findall(f"[{_SEP}]", run)
    parts = re.split(f"[{_SEP}]", run)
    if not seps:
        return {Decimal(run)}
    out: set[Decimal] = set()
    if len(set(seps)) == 1 and _is_thousands(parts):
        out.add(Decimal("".join(parts)))
    head = parts[:-1]
    if seps[-1] not in seps[:-1] and len(set(seps[:-1])) <= 1 and (len(head) == 1 or _is_thousands(head)):
        out.add(Decimal("".join(head) + "." + parts[-1]))
    return out


def printed_values(text: str) -> set[Decimal]:
    """The numbers a quotation prints, as whole tokens: ``1,548`` is 1548 or 1.548 and is not 548 nor 1;
    ``548.3`` is 548.3 and is not 548; ``1 548`` (a plain space between digits) is none."""
    folded = OTHER_SPACES.sub(" ", text.translate(INVISIBLE)).translate(FOLD)
    return {value for run in RUN.finditer(folded) for value in _run_values(run.group())}


# The codes of the share-count helpers this module reuses, under its own prefix. Spelled out: the contract
# of the skill checks that each code it lists is written in the module that gives it.
TRANSLATED = {"share_count_no_folder": "own_cash_no_folder",
              "share_count_pdf_of_another_company": "own_cash_pdf_of_another_company",
              "share_count_document_conflict": "own_cash_document_conflict",
              "share_count_pdf_unreadable": "own_cash_pdf_unreadable"}


@contextmanager
def _as_own_cash() -> Iterator[None]:
    """The errors of the share-count helpers this module reuses, under this module's codes."""
    from valor.pdf.importer import PdfImportError

    try:
        yield
    except ShareCountError as exc:
        raise OwnCashError(TRANSLATED.get(exc.code, exc.code), str(exc)) from exc  # none else is expected
    except PdfImportError as exc:  # the copy changed while it was made: a PDF that cannot be stored as read
        raise OwnCashError("own_cash_pdf_unreadable", str(exc)) from exc


def _amount_units(amount: str, scale: str) -> Decimal:
    if scale not in SCALES:
        raise OwnCashError("usage", f"--scale is one of {', '.join(SCALES)}, not {scale!r}")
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
    if not 1 <= len(quotes) <= MAX_QUOTES:
        raise OwnCashError("usage", f"give from 1 to {MAX_QUOTES} quotations (--quote), not {len(quotes)}")
    for quote in quotes:
        if ELLIPSIS.search(quote):
            raise OwnCashError("usage", "a quotation of own cash is whole: no ellipsis")
        if sum(1 for w in quote.split() if re.search(r"[^\W\d_]", w)) < MIN_QUOTE_WORDS:
            raise OwnCashError("usage", f"each quotation needs at least {MIN_QUOTE_WORDS} words, not only "
                                        f"numbers: {quote!r}")
    if page < 1 or fiscal_year < 1900:
        raise OwnCashError("usage", "the page is 1 or more and the fiscal year a year")
    if not reason.strip():
        raise OwnCashError("usage", "an own cash needs a justification (--reason)")


def _marked_page(rows: Sequence[Row]) -> str:
    """The text of the page as its rows read, with ``JOINED`` between two words of a row a space of
    thousands apart (the geometry ``pdf_text.figures`` uses: a gap under ``JOIN_GAP_EM`` times the height of
    the row) when the left one ends in 1 to 3 digits and the right one starts with exactly 3: PyMuPDF splits
    a figure printed ``548`` + no-break space + ``123`` into two words, and the page text rejoins them with
    a plain space, the one that also separates two columns."""
    out = []
    for row in rows:
        text = ""
        for n, word in enumerate(row.words):
            if n:
                gap = word.x0 - row.words[n - 1].x1
                grouped = (0 <= gap < pdf_text.JOIN_GAP_EM * row.height
                           and LAST_GROUP.search(row.words[n - 1].text) and FIRST_GROUP.match(word.text))
                text += JOINED if grouped else " "
            text += word.text
        out.append(text)
    return " ".join(out)


def _whole_figures(quote: str, marked: str) -> bool:
    """The quotation is on the page (``marked``: ``_marked_page`` after the normalisation) without starting
    or ending inside a figure the page prints in groups: a quotation that ends in ``548`` of ``548 123`` is a
    cut figure. Each space of the quotation matches a plain space or a mark of a group; the match is the
    one of ``occurs`` (it does not start or end inside a word or a number), and the mark of a group is
    neither a space nor an opening or closing mark, so a quotation cannot start right after ``<digit>``
    plus the mark nor end right before the mark plus ``<digit>``: the two boundaries come from that."""
    tolerant = re.escape(normalise_for_match(quote)).replace("\\ ", f"[ {JOINED}]")
    pattern = re.compile(
        r"(?<![^\s(\[\"])" + tolerant + r"(?=$|[\s)\]\"]|[.,;:!?](?!\w))")
    return pattern.search(marked) is not None


def _check_page(pdf: Path, page: int, quotes: Sequence[str], printed: str) -> None:
    try:
        has_text = pdf_text.has_text_layer(pdf, page)
        text = pdf_text.page_text(pdf, page) if has_text else ""
    except (pdf_text.TextError, IndexError, ValueError) as exc:
        raise OwnCashError("own_cash_pdf_unreadable",
                           f"page {page} of {pdf.name} cannot be read: {exc}") from exc
    if not has_text:
        raise OwnCashError("own_cash_no_text_layer", f"page {page} of {pdf.name} has no text layer: a "
                                                     "scanned page cannot back an own cash")
    haystack = normalise_for_match(text)
    marked = normalise_for_match(GROUP_SPACES.sub(JOINED, _marked_page(pdf_text.rows(pdf, page))))
    for quote in quotes:
        if not occurs([normalise_for_match(quote)], haystack):
            raise OwnCashError("own_cash_quote_not_on_page", f"{quote!r} is not on page {page} of "
                                                              f"{pdf.name}: quote the words as the page "
                                                              "prints them")
        if not _whole_figures(quote, marked):
            raise OwnCashError("own_cash_amount_not_quoted", f"{quote!r} starts or ends inside a figure the "
                                                             "page prints in groups: quote the whole figure")
    if Decimal(printed) not in {v for quote in quotes for v in printed_values(quote)}:
        raise OwnCashError("own_cash_amount_not_quoted",
                           f"{printed} is not printed in any quotation as a whole figure ({printed} inside "
                           "1,548 or 548.3 does not count, nor a figure split by a plain space): quote the "
                           "sentence or the row of the page that gives it")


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
    if not any(grid.v(line, fiscal_year).value is not None for line in client_funds_lines()):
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
