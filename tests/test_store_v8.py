import io
import json
import sqlite3
from contextlib import redirect_stdout

import pytest

import valor.store as store_module
from valor.cli import main
from valor.store import Company, Store, StoreError

LEI = "lei:959800TESTMERLIN0001"
ROWS = {
    "fact": dict(company_id=LEI, line_item="revenue", fiscal_year=2025, period_end="2025-12-31",
                 source="esef_xbrl", status="official"),
    "gap": dict(company_id=LEI, concept="c", period_end="2025-12-31", value="1", document="d", reason="r"),
    "document": dict(url="u", company_id=LEI, kind="web", raw_path="r", text_path="t", sha256="s",
                     fetched_on="f"),
    "override": dict(company_id=LEI, key_kind="concept", key="k", line_item="revenue", from_period="2025",
                     to_period="2025", reason="r", created_at="t"),
    "quote": dict(company_id=LEI, fetched_at="t", status="agreed"),
    "fx_rate": dict(currency="USD", rate_date="2025-12-31", rate="1.1", fetched_on="t"),
    "basis_reading": dict(company_id=LEI, event="e", first_fiscal_year=2025, method="m", document="d",
                          section="s", quote="q", reason="r", created_at="t"),
    "pdf_report": dict(company_id=LEI, report_id="r", kind="annual", fiscal_year=2025,
                       period_end="2025-12-31", months=12, language="en", carve_out=0, url="u",
                       file_name="f", header="{}", imported_at="t"),
    "pdf_candidate": dict(company_id=LEI, report_id="r", cid="c", body="{}"),
    "pdf_quarantine": dict(company_id=LEI, report_id="r", cid="c", check_failed="x", why="w", body="{}"),
    "share_count": dict(company_id=LEI, ordinary=1, treasury=0, as_of="2025-12-31", pdf_sha256="s",
                        pdf_path="p", pdf_page=1, quotes="[]", reason="r", reference="{}", created_at="t"),
    "own_cash": dict(company_id=LEI, fiscal_year=2025, amount="1", printed="1", scale="units",
                     pdf_sha256="s", pdf_path="p", pdf_page=1, quotes="[]", reason="r", reference="{}",
                     created_at="t")}


def insert(conn, table, row):
    marks = ",".join("?" * len(row))
    conn.execute(f"INSERT INTO {table} ({','.join(row)}) VALUES ({marks})", tuple(row.values()))


def build_v7(path, monkeypatch):
    """A store as the Plan 10 engine leaves it: schema 7, a row in every table."""
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:7])
    old = Store(path)
    assert old.schema_version == 7
    old.upsert_company(Company(LEI, "Merlin", ticker="MRL"))
    for table, row in ROWS.items():
        insert(old.conn, table, row)
    old.conn.commit()
    tables = {r[0] for r in old.conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name NOT LIKE 'sqlite_%'")}
    assert tables == {"company", *ROWS}  # a table added before this one gets a row here
    old.close()
    monkeypatch.undo()


def counts(conn):
    return {t: conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0] for t in ["company", *ROWS]}


def test_a_v7_store_with_rows_in_every_table_migrates_to_v8_and_keeps_them(tmp_path, monkeypatch):
    path = tmp_path / "v7.sqlite"
    build_v7(path, monkeypatch)
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert set(counts(new.conn).values()) == {1}
    assert new.conn.execute("SELECT count(*) FROM printed_measure").fetchone()[0] == 0
    new.close()
    assert Store(path).schema_version == len(store_module.MIGRATIONS)


def test_an_older_engine_refuses_a_v8_store(tmp_path, monkeypatch):
    path = tmp_path / "v8.sqlite"
    Store(path).close()
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:7])
    with pytest.raises(StoreError, match="written by a newer valor"):
        Store(path)


def test_a_read_only_command_on_a_v7_store_says_so_and_does_not_migrate_it(tmp_path, monkeypatch):
    data = tmp_path / "data"
    data.mkdir()
    build_v7(data / "valor.sqlite", monkeypatch)
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(["status"], env={"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, read_only=True)
    answer = json.loads(out.getvalue())
    assert code == 1 and answer["error"] == "store" and "run any valor command" in answer["message"]
    with sqlite3.connect(data / "valor.sqlite") as conn:
        assert conn.execute("PRAGMA user_version").fetchone()[0] == 7


def test_one_active_row_per_company_measure_and_year(tmp_path):
    s = Store(tmp_path / "v8.sqlite")
    s.upsert_company(Company(LEI, "Merlin", ticker="MRL"))
    row = dict(company_id=LEI, measure="total_debt", fiscal_year=2025, printed="[]", quotes="[]",
               pdf_sha256="s", pdf_path="p", reason="r", created_at="t")
    insert(s.conn, "printed_measure", row)
    with pytest.raises(sqlite3.IntegrityError):
        insert(s.conn, "printed_measure", row)
    insert(s.conn, "printed_measure", row | {"fiscal_year": 2024})
    insert(s.conn, "printed_measure", row | {"measure": "ltv"})
    s.conn.execute("UPDATE printed_measure SET removed_at = 't2'")
    insert(s.conn, "printed_measure", row)
    s.close()
