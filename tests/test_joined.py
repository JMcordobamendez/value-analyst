"""What only the joined tree can get wrong: two branches each added the step after the same one of the
store's schema, so a store of either has the same version with other things in it."""

import sqlite3

import pytest

from valor import docmarks
from valor import store as store_module
from valor.store import Store

BEFORE = store_module.MIGRATIONS.index(store_module.SCHEMA_DOCUMENT_MARKS)
MARKS = store_module.MIGRATIONS[: BEFORE + 1]
# the table of marks as the banks' own branch has it since it can withdraw one: inside the step that made it
WITHDRAWABLE = store_module.SCHEMA_DOCUMENT_MARKS.replace(
    "    PRIMARY KEY (pdf_sha256, mark));", "    removed_at TEXT);\n"
    "CREATE UNIQUE INDEX document_mark_active ON document_mark (pdf_sha256, mark) WHERE removed_at IS NULL;")
OLDER = {
    "main": store_module.MIGRATIONS[:11],
    "insurers": store_module.MIGRATIONS[:12],
    "rental income": store_module.MIGRATIONS[:BEFORE],
    "banks": [*store_module.MIGRATIONS[:BEFORE], store_module.SCHEMA_DOCUMENT_MARKS],
    "pictures": [*store_module.MIGRATIONS[:BEFORE], store_module.SCHEMA_IMAGES],
    "the trial at 45f765b": [*MARKS, store_module.SCHEMA_IMAGES],
    "banks that withdraw": [*store_module.MIGRATIONS[:BEFORE], WITHDRAWABLE],
    "share scale": [*store_module.MIGRATIONS[:BEFORE], store_module.SCHEMA_SHARE_SCALE],
    "the joining before the scale": store_module.MIGRATIONS[
        :store_module.MIGRATIONS.index(store_module.SCHEMA_SHARE_SCALE)],
    "the joining before the scale of treasury": store_module.MIGRATIONS[
        :store_module.MIGRATIONS.index(store_module.SCHEMA_TREASURY_SCALE)],
}


@pytest.mark.parametrize("branch", OLDER)
def test_a_store_of_each_branch_opens_with_the_joined_schema(tmp_path, branch):
    path = tmp_path / "valor.sqlite"
    raw = sqlite3.connect(path)
    for number, step in enumerate(OLDER[branch], 1):
        raw.executescript(f"{step}\nPRAGMA user_version = {number};")
    held = {r[0] for r in raw.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    if "document_mark" in held:  # one mark in force and, where the store could say so, one withdrawn
        raw.execute("INSERT INTO document_mark (pdf_sha256, mark, created_at) VALUES ('d', 'replaced', 'x')")
        if branch == "banks that withdraw":
            raw.execute("INSERT INTO document_mark (pdf_sha256, mark, created_at, removed_at) "
                        "VALUES ('d', 'parent_only', 'x', 'y')")
        raw.commit()
    raw.close()
    store = Store(path)
    assert store.schema_version == len(store_module.MIGRATIONS)
    columns = {r[1] for r in store.conn.execute("PRAGMA table_info(printed_measure)")}
    tables = {r[0] for r in store.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"group_page", "image", "qualifiers"} <= columns
    assert {"document_mark", "image_refusal"} <= tables
    assert {"scale", "treasury_scale"} <= {r[1] for r in store.conn.execute("PRAGMA table_info(share_count)")}
    if "document_mark" in held:
        assert docmarks.marks_of(store, "d") == ("replaced",)  # a withdrawn one does not count again
        docmarks.remove_mark(store, "d", "replaced")
        assert docmarks.marks_of(store, "d") == ()
        docmarks.add_mark(store, "d", "replaced")  # and can be said again
        assert docmarks.marks_of(store, "d") == ("replaced",)
    store.close()
    Store(path).close()  # and opens again
