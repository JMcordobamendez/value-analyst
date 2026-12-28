"""What is said of a document, by the hash of its bytes: that we printed it from a register's tagged page,
that it holds the parent company's own accounts, or that a later version has replaced it. A figure recorded
from a marked document says so wherever it is printed."""

from __future__ import annotations

from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from typing import Any

from valor.store import Store

REGISTER_PAGE = "register_page"
PARENT_ONLY = "parent_only"
REPLACED = "replaced"
MARKS_ES = {REGISTER_PAGE: "leída en una copia en PDF hecha por nosotros de la página del registro",
            PARENT_ONLY: "leída en las cuentas de la matriz",
            REPLACED: "leída en una versión del documento que después se corrigió"}
GROUP_IN_PARENT_ES = "cifra del grupo impresa en las cuentas de la matriz"  # with its passage


def add_mark(store: Store, digest: str, mark: str, address: str | None = None) -> None:
    with store.transaction() as db:
        db.execute("INSERT INTO document_mark (pdf_sha256, mark, address, created_at) VALUES (?, ?, ?, ?) "
                   "ON CONFLICT (pdf_sha256, mark) WHERE removed_at IS NULL DO UPDATE SET "
                   "address = COALESCE(address, excluded.address)",
                   (digest, mark, address, datetime.now().isoformat(timespec="seconds")))


def remove_mark(store: Store, digest: str, mark: str) -> str | None:
    """Take a mark back: kept, with the date of its removal, which is answered; None if there is none. The
    parent's mark is said of a page of the register too: it goes from every copy printed from that address,
    or printing the page again would bring it back."""
    stamp = datetime.now().isoformat(timespec="seconds")
    with store.transaction() as db:
        done = db.execute("UPDATE document_mark SET removed_at = ? WHERE pdf_sha256 = ? AND mark = ? "
                          "AND removed_at IS NULL", (stamp, digest, mark))
        if done.rowcount and mark == PARENT_ONLY:
            db.execute("UPDATE document_mark SET removed_at = ? WHERE mark = ? AND removed_at IS NULL AND "
                       "pdf_sha256 IN (SELECT pdf_sha256 FROM document_mark WHERE mark = ? AND address IN "
                       "(SELECT address FROM document_mark WHERE pdf_sha256 = ? AND mark = ?))",
                       (stamp, PARENT_ONLY, REGISTER_PAGE, digest, REGISTER_PAGE))
    return stamp if done.rowcount else None


def parents_page(store: Store, address: str) -> bool:
    """Whether a copy of the page at ``address`` is said to hold the parent's accounts."""
    row = store.conn.execute(
        "SELECT 1 FROM document_mark page JOIN document_mark parent USING (pdf_sha256) "
        "WHERE page.mark = ? AND page.address = ? AND page.removed_at IS NULL AND parent.mark = ? "
        "AND parent.removed_at IS NULL", (REGISTER_PAGE, address, PARENT_ONLY)).fetchone()
    return row is not None


def address_of(store: Store, digest: str) -> str | None:
    """Where the register gives the page a PDF of ours was printed from."""
    row = store.conn.execute("SELECT address FROM document_mark WHERE pdf_sha256 = ? AND mark = ? "
                             "AND removed_at IS NULL", (digest, REGISTER_PAGE)).fetchone()
    return None if row is None else row[0]


def records_of(store: Store, digest: str) -> list[dict[str, object]]:
    """The records in force read in this document."""
    return _records(store, digest, "")


def unproven(store: Store, digest: str) -> list[dict[str, object]]:
    """The records in force, read in this document, with no passage saying the figure is the group's."""
    return _records(store, digest, "AND group_page IS NULL ")


def _records(store: Store, digest: str, only: str) -> list[dict[str, object]]:
    rows = store.conn.execute(
        "SELECT id, company_id, measure, fiscal_year FROM printed_measure WHERE pdf_sha256 = ? "
        f"AND removed_at IS NULL {only}ORDER BY id", (digest,))
    return [dict(row) for row in rows]


def said(mark: str, group_proven: bool) -> str:
    """The mark in words; ``group_proven``: the record has the passage that says its figure is the group's."""
    return GROUP_IN_PARENT_ES if mark == PARENT_ONLY and group_proven else MARKS_ES[mark]


# A figure copied from such a document carries this note, and so does everything computed with it
NOTE = "doc_mark:"
WARNED = (PARENT_ONLY, REPLACED)  # a copy we printed of the register's page is that page: nothing to warn of


def notes_of(entry: Mapping[str, Any], measure: str, year: int) -> tuple[str, ...]:
    """``doc_mark:<mark>:<1 with the passage that says the figure is the group's>:<measure>@<year>``."""
    proven = int(entry.get("group_page") is not None)
    return tuple(f"{NOTE}{mark}:{proven}:{measure}@{year}"
                 for mark in entry.get("marks", ()) if mark in WARNED)


def marks_of(store: Store, digest: str) -> tuple[str, ...]:
    rows = store.conn.execute("SELECT mark FROM document_mark WHERE pdf_sha256 = ? AND removed_at IS NULL",
                              (digest,))
    held = {row[0] for row in rows}
    return tuple(mark for mark in MARKS_ES if mark in held)


def printed_from_register(pdf: Path) -> bool:
    """Whether ``register-print`` made this PDF: it says so in its keywords."""
    import pymupdf  # a second to load: only a PDF needs it

    from valor.pdf.register import MARK

    with pymupdf.open(pdf) as doc:
        return MARK in ((doc.metadata or {}).get("keywords") or "")
