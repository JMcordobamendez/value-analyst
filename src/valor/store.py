"""SQLite store: companies, normalised facts, extension gaps, documents and overrides."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Iterable, Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.capexzero import refuse_contradicted_zero_capex
from valor.model import Fact, Flag, Source, Status
from valor.tickers import ticker_key

# The database carries its schema version in ``PRAGMA user_version``. ``MIGRATIONS[i]`` takes a
# database from version i to i + 1; later plans append their tables and columns here, never edit
# an entry that has shipped (``CREATE TABLE IF NOT EXISTS`` alone would silently skip a new column
# on a database created by an earlier plan).
SCHEMA_V1 = """
CREATE TABLE IF NOT EXISTS company (
    company_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    ticker TEXT,
    cik TEXT,
    lei TEXT,
    isin TEXT,
    sector_code TEXT,
    accounting_standard TEXT,
    currency TEXT,
    fetched_on TEXT,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS fact (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    line_item TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_start TEXT,
    period_end TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    value TEXT,
    unit TEXT,
    currency TEXT,
    scale INTEGER NOT NULL DEFAULT 1,
    document TEXT,
    concept TEXT,
    page INTEGER,
    label TEXT,
    reason TEXT,
    flags TEXT NOT NULL DEFAULT '[]',
    detail TEXT NOT NULL DEFAULT '{}',
    interim INTEGER NOT NULL DEFAULT 0
);
-- One row per (company, line item, period, source, document). ``source`` is the kind of source
-- (sec_xbrl, pdf...) and ``document`` the filing or file it came from, so two documents of the
-- same kind can each hold their own row, and a 10-Q's quarter and its nine months to date (same
-- end, different start) can both be kept. A restated figure is one row whose detail keeps the
-- original value and document.
CREATE UNIQUE INDEX IF NOT EXISTS fact_key
    ON fact (company_id, line_item, COALESCE(period_start, ''), period_end, source,
             COALESCE(document, ''));
CREATE TABLE IF NOT EXISTS gap (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    concept TEXT NOT NULL,
    period_end TEXT NOT NULL,
    period_start TEXT,
    value TEXT NOT NULL,
    unit TEXT,
    document TEXT NOT NULL,
    reason TEXT NOT NULL,
    PRIMARY KEY (company_id, concept, period_end, document)
);
CREATE TABLE IF NOT EXISTS document (
    url TEXT PRIMARY KEY,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    kind TEXT NOT NULL,
    accession TEXT,
    filed TEXT,
    raw_path TEXT NOT NULL,
    text_path TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    fetched_on TEXT NOT NULL,
    detail TEXT NOT NULL DEFAULT '{}'
);
CREATE TABLE IF NOT EXISTS override (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    key_kind TEXT NOT NULL CHECK (key_kind IN ('concept', 'label')),
    key TEXT NOT NULL,
    line_item TEXT NOT NULL,
    sign INTEGER NOT NULL DEFAULT 1 CHECK (sign IN (1, -1)),
    from_period TEXT NOT NULL,
    to_period TEXT NOT NULL,
    reason TEXT NOT NULL,
    semantic INTEGER NOT NULL DEFAULT 0 CHECK (semantic IN (0, 1)),
    created_at TEXT NOT NULL,
    removed_at TEXT
);
-- Keyed by (company, concept, first and last period). A removed override frees its key.
CREATE UNIQUE INDEX IF NOT EXISTS override_key
    ON override (company_id, key, from_period, to_period) WHERE removed_at IS NULL;
"""


# Plan 2: market data, written by `valor quote` and `valor fx` and read by the metrics. A quote row
# is never updated: the latest fetch is the current quote, even when it failed (price NULL).
SCHEMA_V2 = """
CREATE TABLE IF NOT EXISTS quote (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    fetched_at TEXT NOT NULL,
    status TEXT NOT NULL,
    price TEXT,
    currency TEXT,
    price_date TEXT,
    adr_ratio TEXT,
    detail TEXT NOT NULL DEFAULT '{}',
    PRIMARY KEY (company_id, fetched_at)
);
-- ECB reference rates: units of ``currency`` per 1 EUR, one row per business day.
CREATE TABLE IF NOT EXISTS fx_rate (
    currency TEXT NOT NULL,
    rate_date TEXT NOT NULL,
    rate TEXT NOT NULL,
    fetched_on TEXT NOT NULL,
    PRIMARY KEY (currency, rate_date)
);
"""

# Plan 4: the skill's reading of an accounting-basis change the tags do not show (ASC 606), with the
# filing, the section and the quotation it was read in (``valor basis-reading``). One in force per event.
SCHEMA_V3 = """
CREATE TABLE IF NOT EXISTS basis_reading (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    event TEXT NOT NULL,
    first_fiscal_year INTEGER NOT NULL,
    method TEXT NOT NULL,
    document TEXT NOT NULL,
    section TEXT NOT NULL,
    quote TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS basis_reading_event
    ON basis_reading (company_id, event) WHERE removed_at IS NULL;
"""

# Plan 5: what an unmapped extension of an ESEF report says of itself (its label, its definition and
# the IFRS element it is anchored to), kept with its gap as the evidence of an override.
SCHEMA_V4 = """
ALTER TABLE gap ADD COLUMN detail TEXT NOT NULL DEFAULT '{}';
"""

# Plan 6: the PDF reports imported for a company, the candidate figures read from each (kept as they
# arrived, JSON) and the quarantine, where a rejected candidate waits with the check it failed so it
# can be re-audited. The quarantine is derived and never read by a metric.
SCHEMA_V5 = """
CREATE TABLE IF NOT EXISTS pdf_report (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    report_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    period_end TEXT NOT NULL,
    months INTEGER NOT NULL,
    language TEXT NOT NULL,
    carve_out INTEGER NOT NULL,
    url TEXT NOT NULL,
    file_name TEXT NOT NULL,
    published TEXT,
    header TEXT NOT NULL,
    imported_at TEXT NOT NULL,
    PRIMARY KEY (company_id, report_id)
);
CREATE TABLE IF NOT EXISTS pdf_candidate (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    report_id TEXT NOT NULL,
    cid TEXT NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (company_id, report_id, cid)
);
CREATE TABLE IF NOT EXISTS pdf_quarantine (
    company_id TEXT NOT NULL REFERENCES company(company_id),
    report_id TEXT NOT NULL,
    cid TEXT NOT NULL,
    line_item TEXT,
    check_failed TEXT NOT NULL,
    why TEXT NOT NULL,
    body TEXT NOT NULL,
    PRIMARY KEY (company_id, report_id, cid)
);
"""

# Plan 7: the official share count of a company whose filings carry no cover count (ESEF, PDF), read by the
# skill in an annual report and checked by the engine (``valor share-count``). One in force per company.
SCHEMA_V6 = """
CREATE TABLE IF NOT EXISTS share_count (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    ordinary INTEGER NOT NULL,
    treasury INTEGER NOT NULL,
    as_of TEXT NOT NULL,
    pdf_sha256 TEXT NOT NULL,
    pdf_path TEXT NOT NULL,
    pdf_page INTEGER NOT NULL,
    quotes TEXT NOT NULL,
    reason TEXT NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS share_count_active ON share_count (company_id) WHERE removed_at IS NULL;
"""

# Plan 8: the share of a client-funds company's cash that is its own, read by the skill in an annual report
# and checked by the engine (``valor own-cash``). One in force per company and fiscal year.
SCHEMA_V7 = """
CREATE TABLE IF NOT EXISTS own_cash (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    fiscal_year INTEGER NOT NULL,
    amount TEXT NOT NULL,
    printed TEXT NOT NULL,
    scale TEXT NOT NULL,
    pdf_sha256 TEXT NOT NULL,
    pdf_path TEXT NOT NULL,
    pdf_page INTEGER NOT NULL,
    quotes TEXT NOT NULL,
    reason TEXT NOT NULL,
    reference TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS own_cash_active ON own_cash (company_id, fiscal_year)
    WHERE removed_at IS NULL;
"""

# Real estate: a figure the company prints and no tag gives, read by the skill on a page of a filed document
# (``valor printed-measure``). One in force per company, measure and fiscal year.
SCHEMA_V8 = """
CREATE TABLE IF NOT EXISTS printed_measure (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    measure TEXT NOT NULL,
    fiscal_year INTEGER NOT NULL,
    value TEXT,
    effect TEXT CHECK (effect IN ('raises', 'lowers', 'absent')),
    currency TEXT,
    printed TEXT NOT NULL,
    quotes TEXT NOT NULL,
    definition TEXT,
    definition_page INTEGER,
    basis TEXT,
    appraiser TEXT,
    holders TEXT,
    later TEXT,
    pdf_sha256 TEXT NOT NULL,
    pdf_path TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS printed_measure_active ON printed_measure (company_id, measure, fiscal_year)
    WHERE removed_at IS NULL;
"""

# The treasury shares are often printed on another page than the ordinary ones. NULL: the same page.
SCHEMA_V9 = """
ALTER TABLE share_count ADD COLUMN treasury_page INTEGER;
"""

# Leases with no amount of their own: the line that holds them, which counts as zero only where the whole of
# it would change nothing (the sum of the parts). NULL: the value is the figure.
SCHEMA_V10 = """
ALTER TABLE printed_measure ADD COLUMN at_most TEXT;
"""

# The parts of a general company (sum of the parts, B): one row per part and year, plus the owner's own market
# value (own = 1), and the answer about lenders (A). The columns Task 6 fills are here from the start.
SCHEMA_V11 = """
CREATE TABLE IF NOT EXISTS group_part (
    id INTEGER PRIMARY KEY AUTOINCREMENT, company_id TEXT NOT NULL REFERENCES company(company_id),
    fiscal_year INTEGER NOT NULL, name TEXT NOT NULL, own INTEGER NOT NULL DEFAULT 0,
    method TEXT NOT NULL CHECK (method IN ('market','appraised','stated','book')),
    held TEXT CHECK (held IN ('consolidated','associate','financial','property')),
    line TEXT CHECK (line IN ('noncurrent','liquid','current','investment_property','plant','unknown')),
    value TEXT, currency TEXT NOT NULL, figures TEXT NOT NULL, quotes TEXT NOT NULL,
    definition TEXT, definition_page INTEGER, other_class TEXT, other_class_page INTEGER,
    from_company TEXT REFERENCES company(company_id), created_by_group TEXT, created_by_group_page INTEGER,
    settled_by TEXT, adjusted_name TEXT, pdf_sha256 TEXT NOT NULL, pdf_path TEXT NOT NULL,
    reason TEXT NOT NULL, created_at TEXT NOT NULL, removed_at TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS group_part_active ON group_part (company_id, fiscal_year, name)
    WHERE removed_at IS NULL;
CREATE UNIQUE INDEX IF NOT EXISTS group_part_own ON group_part (company_id, fiscal_year)
    WHERE own = 1 AND removed_at IS NULL;
CREATE TABLE IF NOT EXISTS group_lender (
    company_id TEXT PRIMARY KEY REFERENCES company(company_id),
    answer TEXT NOT NULL CHECK (answer IN ('none','material','unknown')),
    quote TEXT NOT NULL, page INTEGER NOT NULL, pdf_sha256 TEXT NOT NULL, pdf_path TEXT NOT NULL,
    created_at TEXT NOT NULL);
"""

# what a recorded figure says of itself (perimeter, date, what it leaves out), as JSON
SCHEMA_V12 = """
ALTER TABLE printed_measure ADD COLUMN qualifiers TEXT;
"""

# A change of perimeter is a reading that names the other company: one in force per name and first year, while
# a change of standard stays one in force per event.
SCHEMA_V13 = """
ALTER TABLE basis_reading ADD COLUMN other_name TEXT;
DROP INDEX basis_reading_event;
CREATE UNIQUE INDEX basis_reading_event ON basis_reading (company_id, event,
    lower(coalesce(other_name, '')), CASE WHEN event = 'perimeter' THEN first_fiscal_year ELSE 0 END)
    WHERE removed_at IS NULL;
"""

# what is said of a document by its bytes: we printed it, it holds the parent's accounts, it was replaced
# Its version is its place in ``MIGRATIONS``, written nowhere else: a step merged first goes before it.
SCHEMA_DOCUMENT_MARKS = """
CREATE TABLE document_mark (
    pdf_sha256 TEXT NOT NULL,
    mark TEXT NOT NULL CHECK (mark IN ('register_page', 'parent_only', 'replaced')),
    address TEXT,  -- of a page we printed: where the register gives it
    created_at TEXT NOT NULL,
    PRIMARY KEY (pdf_sha256, mark));
ALTER TABLE printed_measure ADD COLUMN group_page INTEGER;
"""

# Figures printed as images: what a recorded figure was read from, and the pictures whose two readings
# disagreed (no second try).
SCHEMA_IMAGES = """
ALTER TABLE printed_measure ADD COLUMN image TEXT;
CREATE TABLE IF NOT EXISTS image_refusal (
    company_id TEXT NOT NULL REFERENCES company(company_id), pixels_sha256 TEXT NOT NULL,
    picture_sha256 TEXT NOT NULL, pdf_sha256 TEXT NOT NULL, page INTEGER NOT NULL, created_at TEXT NOT NULL,
    PRIMARY KEY (company_id, pixels_sha256));
"""

# a mark is withdrawn, not deleted: one active mark of each name, and the withdrawn ones kept. The step of the
# marks existed without ``removed_at`` when this one was written; a store of the banks' own branch may have
# the table already in this form, and ``_migrate`` then leaves it as it is, with what it has withdrawn.
SCHEMA_MARKS_WITHDRAWN = """
CREATE TABLE document_mark_new (
    pdf_sha256 TEXT NOT NULL,
    mark TEXT NOT NULL CHECK (mark IN ('register_page', 'parent_only', 'replaced')),
    address TEXT,  -- of a page we printed: where the register gives it
    created_at TEXT NOT NULL,
    removed_at TEXT);
INSERT INTO document_mark_new (pdf_sha256, mark, address, created_at)
    SELECT pdf_sha256, mark, address, created_at FROM document_mark;
DROP TABLE document_mark;
ALTER TABLE document_mark_new RENAME TO document_mark;
CREATE UNIQUE INDEX document_mark_active ON document_mark (pdf_sha256, mark) WHERE removed_at IS NULL;
"""

# The scale a share count was printed in. NULL: units. The figures stored are always in shares.
SCHEMA_SHARE_SCALE = """
ALTER TABLE share_count ADD COLUMN scale TEXT;
"""

# The scale of the treasury shares when the report prints it apart. NULL: that of the ordinary shares.
SCHEMA_TREASURY_SCALE = """
ALTER TABLE share_count ADD COLUMN treasury_scale TEXT;
"""

MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3, SCHEMA_V4, SCHEMA_V5, SCHEMA_V6, SCHEMA_V7,
                         SCHEMA_V8, SCHEMA_V9, SCHEMA_V10, SCHEMA_V11,
                         SCHEMA_V12, SCHEMA_V13, SCHEMA_DOCUMENT_MARKS, SCHEMA_IMAGES,
                         SCHEMA_MARKS_WITHDRAWN, SCHEMA_SHARE_SCALE,
                         SCHEMA_TREASURY_SCALE]


# The first schema whose stores can hold a company named a bank or an insurer: 11 is that of the engine
# before the kinds.
FIRST_SCHEMA_WITH_KINDS = 12


def _code(value: str | None) -> str | None:
    """An LEI or ISIN as it is stored and compared: trimmed, upper case, ``None`` when blank."""
    return (value or "").strip().upper() or None


class StoreError(Exception):
    """The store cannot do what was asked: the database is from a newer valor, a ticker is
    ambiguous, or a transaction was nested."""


class OlderStore(StoreError):
    """A read-only store of an earlier schema, ``version``, which only a write command migrates."""

    def __init__(self, message: str, version: int):
        super().__init__(message)
        self.version = version


class AmbiguousCompany(StoreError):
    """A ticker, LEI or ISIN matches more than one stored company: ``matches`` lists them, none is picked."""

    def __init__(self, message: str, matches: list[Company]):
        super().__init__(message)
        self.matches = matches


@dataclass(frozen=True)
class Document:
    url: str
    company_id: str
    kind: str  # sec_filing | esef_report | pdf | web
    raw_path: str
    text_path: str
    sha256: str
    fetched_on: str
    accession: str | None = None
    filed: str | None = None
    detail: dict[str, Any] | None = None


@dataclass(frozen=True)
class Company:
    company_id: str
    name: str
    ticker: str | None = None
    cik: str | None = None
    lei: str | None = None
    isin: str | None = None
    sector_code: str | None = None
    accounting_standard: str | None = None
    currency: str | None = None
    fetched_on: str | None = None
    detail: dict[str, Any] | None = None


@dataclass(frozen=True)
class PdfReport:
    """One imported PDF report; ``report_id`` is the sha256 of the file."""
    company_id: str
    report_id: str
    kind: str
    fiscal_year: int
    period_end: str
    months: int
    language: str
    carve_out: bool
    url: str
    file_name: str
    published: str | None
    header: dict[str, Any]
    imported_at: str


BUSY_TIMEOUT = 5.0  # seconds a writer waits for another one before giving up


def _open_read_only(path: str) -> sqlite3.Connection:
    """The database as it is: never created, migrated or written (``mode=ro``, and ``query_only`` too, so
    that a platform where the URI flag is ignored still refuses a write)."""
    file = Path(path)
    if path == ":memory:" or not file.is_file():
        raise StoreError(f"there is no store at {path}: fetch a company with the valor command line first")
    conn = sqlite3.connect(f"{file.resolve().as_uri()}?mode=ro", uri=True, timeout=BUSY_TIMEOUT)
    conn.execute("PRAGMA query_only = ON")
    return conn


@contextmanager
def _writing() -> Iterator[None]:
    """Turn sqlite's bare "database is locked" into a sentence the user can act on."""
    try:
        yield
    except sqlite3.OperationalError as exc:
        if "locked" in str(exc):
            raise StoreError("another valor command is writing; try again in a moment") from exc
        raise


@dataclass(frozen=True)
class QuoteRow:
    """One fetch of a share price. ``price`` is per ordinary share, in major currency units
    (pounds, not pence), after the ADR ratio; it is None when the fetch gave no checked price."""

    company_id: str
    fetched_at: str  # ISO timestamp, UTC
    status: str  # agreed | manual | disagree | single_source | unavailable
    price: Decimal | None = None
    currency: str | None = None
    price_date: str | None = None
    adr_ratio: Decimal | None = None
    detail: dict[str, Any] = field(default_factory=dict)


class Store:
    def __init__(self, path: Path | str, *, read_only: bool = False):
        self.path = str(path)
        self.read_only = read_only
        if read_only:
            try:
                self.conn = _open_read_only(self.path)
            except sqlite3.Error as exc:  # locked, unreadable, hot journal, not a database
                raise StoreError(f"the store at {self.path} cannot be read: {exc}") from exc
        else:
            if self.path != ":memory:":
                Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            self.conn = sqlite3.connect(self.path, timeout=BUSY_TIMEOUT)
        self.conn.row_factory = sqlite3.Row
        self.conn.execute("PRAGMA foreign_keys = ON")
        self._in_transaction = False
        self._atomic = False
        self.committed = False
        try:
            self._check_version() if read_only else self._migrate()
        except BaseException as exc:
            if self.conn.in_transaction:
                self.conn.rollback()
            self.conn.close()
            if read_only and isinstance(exc, sqlite3.Error):
                raise StoreError(f"the store at {self.path} cannot be read: {exc}") from exc
            raise

    def _newer(self, version: int) -> StoreError:
        return StoreError(
            f"{self.path} has schema version {version} but this valor only knows "
            f"{len(MIGRATIONS)}: it was written by a newer valor; upgrade the program, do "
            "not point an old one at that file")

    def _check_version(self) -> None:
        """A read-only store is used as it is: another schema version is an error, never a migration."""
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise self._newer(version)
        if version < len(MIGRATIONS):
            raise OlderStore(f"{self.path} has schema version {version} and this valor reads "
                             f"{len(MIGRATIONS)}: run any valor command from the command line once to "
                             "migrate it (a read-only store never migrates)", version)

    def _migrate(self) -> None:
        version = self.conn.execute("PRAGMA user_version").fetchone()[0]
        if version > len(MIGRATIONS):
            raise self._newer(version)
        tables = {r[0] for r in self.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        if "image_refusal" in tables and "document_mark" not in tables:
            # a store of the pictures' branch: its step of the pictures had the place of the marks'
            self.conn.executescript(
                f"BEGIN;\n{SCHEMA_DOCUMENT_MARKS}\nPRAGMA user_version = {version + 1};\nCOMMIT;")
            version += 1
        scaled = "scale" in {r[1] for r in self.conn.execute("PRAGMA table_info(share_count)")}
        if scaled and "document_mark" not in tables:
            version -= 1  # a store of the scale's branch: its step had the place of the marks'
        for number in range(version, len(MIGRATIONS)):
            step = MIGRATIONS[number]
            if step is SCHEMA_MARKS_WITHDRAWN and "removed_at" in {
                    r[1] for r in self.conn.execute("PRAGMA table_info(document_mark)")}:
                step = ""  # already in the new form: copying it would bring a withdrawn mark back
            if step is SCHEMA_SHARE_SCALE and scaled:
                step = ""
            self.conn.executescript(f"BEGIN;\n{step}\nPRAGMA user_version = {number + 1};\nCOMMIT;")

    @property
    def schema_version(self) -> int:
        return self.conn.execute("PRAGMA user_version").fetchone()[0]

    def close(self) -> None:
        self.conn.close()

    @contextmanager
    def atomic(self) -> Iterator[sqlite3.Connection]:
        """Several store calls as one: inside it every ``transaction()`` joins this one, which
        commits on exit and rolls everything back if anything raises."""
        if self._in_transaction or self._atomic:
            raise StoreError("nested transaction: atomic() cannot be entered inside another")
        self._atomic = True
        self.committed = False
        try:
            with _writing():
                self.conn.execute("BEGIN IMMEDIATE")  # the write lock now, not at the first write
                with self.conn:
                    yield self.conn
            self.committed = True
        finally:
            self._atomic = False

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        if self._atomic:  # joins the enclosing atomic(): it commits or rolls back for all
            yield self.conn
            return
        if self._in_transaction:
            raise StoreError("nested transaction: transaction() cannot be entered twice")
        self._in_transaction = True
        try:
            with _writing(), self.conn:
                yield self.conn
        finally:
            self._in_transaction = False

    # ---- companies -------------------------------------------------------------------------

    def upsert_company(self, c: Company) -> None:
        cik = c.cik.zfill(10) if c.cik and c.cik.isdigit() else c.cik
        lei, isin = _code(c.lei), _code(c.isin)
        with self.transaction() as db:
            db.execute(
                """INSERT INTO company (company_id, name, ticker, cik, lei, isin, sector_code,
                       accounting_standard, currency, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(company_id) DO UPDATE SET name=excluded.name,
                       ticker=excluded.ticker, cik=excluded.cik, lei=excluded.lei,
                       isin=excluded.isin, sector_code=excluded.sector_code,
                       accounting_standard=excluded.accounting_standard,
                       currency=excluded.currency, fetched_on=excluded.fetched_on,
                       detail=excluded.detail""",
                (c.company_id, c.name, c.ticker, cik, lei, isin, c.sector_code,
                 c.accounting_standard, c.currency, c.fetched_on, json.dumps(c.detail or {})),
            )

    def company(self, ref: str) -> Company | None:
        """Look a company up by company_id, CIK (stored padded to 10 digits; either spelling finds
        it), LEI or ISIN (Plan 5) or ticker. A ticker is compared the
        way the SEC adapter compares it (``BRK.B``, ``brk b`` and ``BRK-B`` are one), against every
        ticker the company has, so a name that fetched a company also finds it afterwards."""
        cik = ref.zfill(10) if ref.isdigit() else ref
        row = self.conn.execute("SELECT * FROM company WHERE company_id = ? OR cik = ? "
                                "ORDER BY company_id = ? DESC LIMIT 1", (ref, cik, ref)).fetchone()
        if row is not None:
            return _company(row)
        code = _code(ref)
        if code is not None:
            found = self.conn.execute(
                "SELECT * FROM company WHERE lei = ? OR isin = ? ORDER BY company_id",
                (code, code)).fetchall()
            if len(found) > 1:
                matches = [_company(f) for f in found]
                ids = ", ".join(m.company_id for m in matches)
                raise AmbiguousCompany(
                    f"{code!r} is the LEI or ISIN of more than one company: {ids}; use a company id",
                    matches)
            if found:
                return _company(found[0])
        wanted = ticker_key(ref)
        matches = []
        for candidate in self.companies():
            tickers = [candidate.ticker, *((candidate.detail or {}).get("tickers") or [])]
            if wanted in {ticker_key(t) for t in tickers if t}:
                matches.append(candidate)
        if len(matches) > 1:
            ids = ", ".join(m.company_id for m in matches)
            raise AmbiguousCompany(
                f"ticker {ref!r} is ambiguous: it matches {ids}; use a company id", matches)
        return matches[0] if matches else None

    def companies(self) -> list[Company]:
        rows = self.conn.execute("SELECT * FROM company ORDER BY name").fetchall()
        return [_company(r) for r in rows]

    # ---- facts -----------------------------------------------------------------------------

    def replace_facts(self, company_id: str, source: Source, facts: Iterable[Fact]) -> int:
        """Replace every fact of one company and source (a fetch is idempotent)."""
        facts = list(facts)
        for f in facts:
            if f.source != source:
                raise ValueError(f"fact source {f.source!s} differs from replaced source {source!s}")
        rows = [_fact_row(f) for f in facts]
        with self.transaction() as db:
            db.execute("DELETE FROM fact WHERE company_id = ? AND source = ?",
                       (company_id, str(source)))
            db.executemany(
                """INSERT INTO fact (company_id, line_item, fiscal_year, period_start, period_end,
                       source, status, value, unit, currency, scale, document, concept, page,
                       label, reason, flags, detail, interim)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def facts(self, company_id: str, *, source: Source | None = None,
              interim: bool = False) -> list[Fact]:
        """The annual figures; ``interim=True`` asks for the quarterly ones instead, never both:
        an interim figure must not slip into a 10-year series by accident. A capex of 0 that the
        period's other figures contradict is handed out as a gap (``valor.capexzero``)."""
        sql = "SELECT * FROM fact WHERE company_id = ? AND interim = ?"
        args: list[Any] = [company_id, int(interim)]
        if source is not None:
            sql += " AND source = ?"
            args.append(str(source))
        sql += " ORDER BY line_item, fiscal_year, period_end, period_start"
        return refuse_contradicted_zero_capex(_fact(r) for r in self.conn.execute(sql, args).fetchall())

    # ---- documents -------------------------------------------------------------------------

    def upsert_document(self, d: Document) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT OR REPLACE INTO document (url, company_id, kind, accession, filed,
                       raw_path, text_path, sha256, fetched_on, detail)
                   VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (d.url, d.company_id, d.kind, d.accession, d.filed, d.raw_path, d.text_path,
                 d.sha256, d.fetched_on, json.dumps(d.detail or {})),
            )

    def documents(self, company_id: str, *, kind: str | None = None) -> list[Document]:
        sql, args = "SELECT * FROM document WHERE company_id = ?", [company_id]
        if kind:
            sql += " AND kind = ?"
            args.append(kind)
        rows = self.conn.execute(sql + " ORDER BY filed, url", args).fetchall()
        return [Document(**{**dict(r), "detail": json.loads(r["detail"])}) for r in rows]

    # ---- extension gaps --------------------------------------------------------------------

    def replace_gaps(self, company_id: str, gaps: Iterable[dict[str, Any]]) -> int:
        rows = [(company_id, g["concept"], g["period_end"], g.get("period_start"),
                 format(Decimal(g["value"]), "f"), g.get("unit"), g["document"], g["reason"],
                 json.dumps(g.get("detail") or {}, sort_keys=True)) for g in gaps]
        with self.transaction() as db:
            db.execute("DELETE FROM gap WHERE company_id = ?", (company_id,))
            db.executemany(
                """INSERT OR REPLACE INTO gap (company_id, concept, period_end, period_start,
                       value, unit, document, reason, detail) VALUES (?,?,?,?,?,?,?,?,?)""",
                rows,
            )
        return len(rows)

    def gaps(self, company_id: str) -> list[dict[str, Any]]:
        """The unmapped extensions, each with its ``detail`` (an ESEF extension's label, definition
        and anchors; empty for a SEC filing, whose extensions say nothing of themselves here)."""
        rows = self.conn.execute(
            "SELECT * FROM gap WHERE company_id = ? ORDER BY concept, period_end", (company_id,)
        ).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    # ---- PDF reports, candidates and quarantine --------------------------------------------

    def put_pdf_report(self, report: PdfReport, candidates: Sequence[tuple[str, dict[str, Any]]]) -> None:
        """Store a report and replace the candidates of that report (and only of it)."""
        r = report
        try:
            with self.transaction() as db:
                db.execute(
                    """INSERT OR REPLACE INTO pdf_report (company_id, report_id, kind, fiscal_year,
                           period_end, months, language, carve_out, url, file_name, published,
                           header, imported_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                    (r.company_id, r.report_id, r.kind, r.fiscal_year, r.period_end, r.months,
                     r.language, int(r.carve_out), r.url, r.file_name, r.published,
                     json.dumps(r.header, sort_keys=True), r.imported_at))
                db.execute("DELETE FROM pdf_candidate WHERE company_id = ? AND report_id = ?",
                           (r.company_id, r.report_id))
                db.executemany(
                    "INSERT INTO pdf_candidate (company_id, report_id, cid, body) VALUES (?,?,?,?)",
                    [(r.company_id, r.report_id, cid, json.dumps(body, sort_keys=True))
                     for cid, body in candidates])
        except sqlite3.IntegrityError as exc:
            if "FOREIGN KEY" in str(exc):
                raise StoreError(f"unknown company {r.company_id!r}") from exc
            raise

    def pdf_reports(self, company_id: str) -> list[PdfReport]:
        rows = self.conn.execute(
            "SELECT * FROM pdf_report WHERE company_id = ? ORDER BY period_end, kind, report_id",
            (company_id,)).fetchall()
        return [PdfReport(**{**dict(r), "carve_out": bool(r["carve_out"]),
                             "header": json.loads(r["header"])}) for r in rows]

    def pdf_candidates(self, company_id: str, report_id: str | None = None
                       ) -> list[tuple[str, str, dict[str, Any]]]:
        sql, args = "SELECT * FROM pdf_candidate WHERE company_id = ?", [company_id]
        if report_id is not None:
            sql += " AND report_id = ?"
            args.append(report_id)
        rows = self.conn.execute(sql + " ORDER BY report_id, cid", args).fetchall()
        return [(r["report_id"], r["cid"], json.loads(r["body"])) for r in rows]

    def remove_pdf_report(self, company_id: str, report_id: str) -> bool:
        with self.transaction() as db:
            for table in ("pdf_candidate", "pdf_quarantine"):
                db.execute(f"DELETE FROM {table} WHERE company_id = ? AND report_id = ?",
                           (company_id, report_id))
            return db.execute("DELETE FROM pdf_report WHERE company_id = ? AND report_id = ?",
                              (company_id, report_id)).rowcount > 0

    def replace_pdf_quarantine(self, company_id: str, rows: Iterable[dict[str, Any]]) -> int:
        """Replace the whole quarantine of one company; no metric ever reads it."""
        data = [(company_id, q["report_id"], q["cid"], q.get("line_item"), q["check_failed"],
                 q["why"], json.dumps(q["body"], sort_keys=True)) for q in rows]
        try:
            with self.transaction() as db:
                db.execute("DELETE FROM pdf_quarantine WHERE company_id = ?", (company_id,))
                db.executemany(
                    """INSERT INTO pdf_quarantine (company_id, report_id, cid, line_item,
                           check_failed, why, body) VALUES (?,?,?,?,?,?,?)""", data)
        except sqlite3.IntegrityError as exc:
            if "FOREIGN KEY" in str(exc):
                raise StoreError(f"unknown company {company_id!r}") from exc
            raise
        return len(data)

    def pdf_quarantine(self, company_id: str) -> list[dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT * FROM pdf_quarantine WHERE company_id = ? ORDER BY report_id, cid",
            (company_id,)).fetchall()
        return [{"report_id": r["report_id"], "cid": r["cid"], "line_item": r["line_item"],
                 "check_failed": r["check_failed"], "why": r["why"], "body": json.loads(r["body"])}
                for r in rows]

    # ---- fx rates --------------------------------------------------------------------------

    def replace_fx(self, currency: str, rows: Iterable[tuple[date, Decimal]],
                   fetched_on: str) -> list[tuple[date, Decimal, Decimal]]:
        """Insert the daily rows of one currency (units per 1 EUR) and overwrite the ones whose rate
        changed. A row that comes back with the same rate is left alone (it keeps its ``fetched_on``).
        Returns the revisions, ``(date, old, new)``: the caller must say that a past rate moved."""
        rows = list(rows)
        old = dict(self.fx_rates(currency))
        revised = [(d, old[d], r) for d, r in rows if d in old and old[d] != r]
        data = [(currency, d.isoformat(), format(r, "f"), fetched_on)
                for d, r in rows if d not in old or old[d] != r]
        with self.transaction() as db:
            db.executemany(
                "INSERT OR REPLACE INTO fx_rate (currency, rate_date, rate, fetched_on) "
                "VALUES (?,?,?,?)", data)
        return revised

    def fx_rates(self, currency: str) -> list[tuple[date, Decimal]]:
        rows = self.conn.execute(
            "SELECT rate_date, rate FROM fx_rate WHERE currency = ? ORDER BY rate_date",
            (currency,)).fetchall()
        return [(date.fromisoformat(r["rate_date"]), Decimal(r["rate"])) for r in rows]

    # ---- quotes ----------------------------------------------------------------------------

    def add_quote(self, q: QuoteRow) -> None:
        with self.transaction() as db:
            db.execute(
                """INSERT INTO quote (company_id, fetched_at, status, price, currency,
                       price_date, adr_ratio, detail) VALUES (?,?,?,?,?,?,?,?)""",
                (q.company_id, q.fetched_at, q.status,
                 None if q.price is None else format(q.price, "f"), q.currency, q.price_date,
                 None if q.adr_ratio is None else format(q.adr_ratio, "f"),
                 json.dumps(q.detail, default=str, sort_keys=True)))

    def latest_quote(self, company_id: str) -> QuoteRow | None:
        """The most recent fetch, whatever its outcome: a failed one is not skipped."""
        row = self.conn.execute(
            "SELECT * FROM quote WHERE company_id = ? ORDER BY fetched_at DESC LIMIT 1",
            (company_id,)).fetchone()
        if row is None:
            return None
        return QuoteRow(
            row["company_id"], row["fetched_at"], row["status"],
            None if row["price"] is None else Decimal(row["price"]), row["currency"],
            row["price_date"], None if row["adr_ratio"] is None else Decimal(row["adr_ratio"]),
            json.loads(row["detail"]))


def _company(row: sqlite3.Row) -> Company:
    d = dict(row)
    d["detail"] = json.loads(d["detail"])
    return Company(**d)


def _fact_row(f: Fact) -> tuple[Any, ...]:
    return (
        f.company_id, f.line_item, f.fiscal_year, f.period_start, f.period_end, str(f.source),
        str(f.status), None if f.value is None else format(f.value, "f"), f.unit, f.currency, f.scale,
        f.document, f.concept, f.page, f.label, f.reason,
        json.dumps([str(x) for x in f.flags]), json.dumps(f.detail, default=str, sort_keys=True),
        int(Flag.INTERIM in f.flags),
    )


def _fact(row: sqlite3.Row) -> Fact:
    return Fact(
        company_id=row["company_id"], line_item=row["line_item"], fiscal_year=row["fiscal_year"],
        period_start=row["period_start"], period_end=row["period_end"],
        source=Source(row["source"]), status=Status(row["status"]),
        value=None if row["value"] is None else Decimal(row["value"]), unit=row["unit"],
        currency=row["currency"], scale=row["scale"], document=row["document"],
        concept=row["concept"], page=row["page"], label=row["label"], reason=row["reason"],
        flags=tuple(Flag(x) for x in json.loads(row["flags"])), detail=json.loads(row["detail"]),
    )
