import sqlite3
from decimal import Decimal

import pytest

import valor.store as store_module
from valor.model import Fact, Source, Status
from valor.store import Company, Store, StoreError

LEI = "lei:213800TESTPLUXEE0001"


def build_v6(path, monkeypatch):
    """A store as the Plan 7 engine leaves it: schema 6, a company, a fact and a share count."""
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:6])
    old = Store(path)
    assert old.schema_version == 6
    old.upsert_company(Company(LEI, "Pluxee N.V.", ticker="PLX"))
    old.replace_facts(LEI, Source.ESEF_XBRL, [Fact(
        LEI, "client_funds_assets", 2026, "2026-08-31", Source.ESEF_XBRL, Status.OFFICIAL,
        value=Decimal("922000000"), document="d")])
    old.conn.execute(
        """INSERT INTO share_count (company_id, ordinary, treasury, as_of, pdf_sha256, pdf_path, pdf_page,
               quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
        (LEI, 141331634, 3691345, "2026-08-31", "ab" * 32, "/x.pdf", 1, "[]", "r", "{}",
         "2026-11-19T10:00:00"))
    old.conn.commit()
    old.close()


def test_a_v6_store_with_rows_migrates_to_v7_and_keeps_every_row(tmp_path, monkeypatch):
    path = tmp_path / "v6.sqlite"
    build_v6(path, monkeypatch)
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert new.company("PLX").name == "Pluxee N.V."
    assert new.conn.execute("SELECT count(*) FROM fact").fetchone()[0] == 1
    assert new.conn.execute("SELECT ordinary FROM share_count").fetchone()[0] == 141331634
    assert new.conn.execute("SELECT count(*) FROM own_cash").fetchone()[0] == 0
    new.close()
    assert Store(path).schema_version == len(store_module.MIGRATIONS)  # a second open migrates nothing


def test_an_older_engine_refuses_a_v7_store(tmp_path, monkeypatch):
    path = tmp_path / "v7.sqlite"
    Store(path).close()
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:6])
    with pytest.raises(StoreError, match="written by a newer valor"):
        Store(path)


def test_a_read_only_v6_store_is_not_migrated_by_the_new_engine(tmp_path, monkeypatch):
    path = tmp_path / "v6.sqlite"
    build_v6(path, monkeypatch)
    monkeypatch.undo()
    with pytest.raises(StoreError, match="run any valor command"):
        Store(path, read_only=True)


def test_two_own_cash_rows_for_one_company_and_year_are_refused_unless_one_was_removed(tmp_path):
    s = Store(tmp_path / "v7.sqlite")
    s.upsert_company(Company(LEI, "Pluxee N.V.", ticker="PLX"))
    row = (LEI, 2026, "548000000", "548", "millions", "ab" * 32, "/x.pdf", 1, "[]", "r", "{}", "t")
    sql = """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256, pdf_path,
                 pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)"""
    def accepted(values):
        try:
            s.conn.execute(sql, values)
        except sqlite3.IntegrityError:
            return False
        return True

    assert accepted(row)
    with pytest.raises(sqlite3.IntegrityError):
        s.conn.execute(sql, row)
    s.conn.execute("UPDATE own_cash SET removed_at = 't2'")
    assert accepted(row)  # the removed one does not count
    other_year = (LEI, 2025, *row[2:])
    assert accepted(other_year)  # another year does not clash
    s.close()
