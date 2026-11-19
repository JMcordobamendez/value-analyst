"""The read-only store: what the MCP server opens. It never creates, migrates or writes the database."""

import hashlib
import sqlite3

import pytest

from valor import store as store_module
from valor.store import Company, Store, StoreError


def _written(path):
    s = Store(path)
    s.upsert_company(Company(company_id="lei:TEST", name="Acme", ticker="ACM"))
    s.close()
    return path


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_read_only_store_reads_what_a_writer_stored(tmp_path):
    path = _written(tmp_path / "valor.sqlite")
    s = Store(path, read_only=True)
    assert s.read_only and s.company("ACM").name == "Acme"
    s.close()


def test_a_read_only_store_refuses_every_write(tmp_path):
    path = _written(tmp_path / "valor.sqlite")
    s = Store(path, read_only=True)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        s.upsert_company(Company(company_id="lei:OTHER", name="Other"))
    s.close()
    assert [c.company_id for c in Store(path).companies()] == ["lei:TEST"]


def test_a_read_only_store_never_creates_a_missing_database(tmp_path):
    path = tmp_path / "absent" / "valor.sqlite"
    with pytest.raises(StoreError, match="no store"):
        Store(path, read_only=True)
    assert not path.parent.exists()


def test_a_read_only_store_never_migrates_an_older_database(tmp_path):
    path = _written(tmp_path / "valor.sqlite")
    raw = sqlite3.connect(path)
    raw.execute(f"PRAGMA user_version = {len(store_module.MIGRATIONS) - 1}")
    raw.commit()
    raw.close()
    before = _sha(path)
    with pytest.raises(StoreError, match="command line once"):
        Store(path, read_only=True)
    assert _sha(path) == before


def test_a_read_only_store_refuses_a_newer_database(tmp_path):
    path = _written(tmp_path / "valor.sqlite")
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version = 99")
    raw.commit()
    raw.close()
    with pytest.raises(StoreError, match="newer valor"):
        Store(path, read_only=True)


def test_opening_and_reading_read_only_leaves_the_folder_byte_for_byte(tmp_path):
    path = _written(tmp_path / "valor.sqlite")
    before = {p.name: _sha(p) for p in tmp_path.iterdir()}
    s = Store(path, read_only=True)
    s.companies()
    s.facts("lei:TEST")
    s.close()
    assert {p.name: _sha(p) for p in tmp_path.iterdir()} == before  # no -journal, no -wal left behind


def test_a_path_with_spaces_and_accents_opens_read_only(tmp_path):
    folder = tmp_path / "Mis datos"
    folder.mkdir()
    path = _written(folder / "valor ñ.sqlite")
    s = Store(path, read_only=True)
    assert s.company("ACM") is not None
    s.close()


def test_each_lock_holds_without_the_other(tmp_path):
    s = Store(_written(tmp_path / "valor.sqlite"), read_only=True)
    assert s.conn.execute("PRAGMA query_only").fetchone()[0] == 1  # the pragma lock is on
    s.conn.execute("PRAGMA query_only = OFF")  # with it off, mode=ro alone still refuses
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        s.conn.execute("DELETE FROM company")
    s.close()


def test_a_path_with_uri_metacharacters_opens_the_right_file(tmp_path):
    folder = tmp_path / "datos #1 100% ?x"
    folder.mkdir()
    s = Store(_written(folder / "valor.sqlite"), read_only=True)
    assert s.company("ACM").name == "Acme"
    s.close()


def test_a_read_only_store_refuses_a_transaction_and_a_raw_delete(tmp_path):
    s = Store(_written(tmp_path / "valor.sqlite"), read_only=True)
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        with s.atomic():
            pass
    with pytest.raises(sqlite3.OperationalError, match="readonly"):
        s.conn.execute("DELETE FROM company")
    s.close()
    assert [c.company_id for c in Store(tmp_path / "valor.sqlite").companies()] == ["lei:TEST"]
