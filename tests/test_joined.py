"""What only the joined tree can get wrong: two branches each added the step after the same one of the
store's schema, so a store of either has the same version with other things in it."""

import sqlite3

import pytest

from valor import store as store_module
from valor.store import Store

BEFORE = store_module.MIGRATIONS.index(store_module.SCHEMA_DOCUMENT_MARKS)
OLDER = {
    "main": store_module.MIGRATIONS[:11],
    "insurers": store_module.MIGRATIONS[:12],
    "rental income": store_module.MIGRATIONS[:BEFORE],
    "banks": [*store_module.MIGRATIONS[:BEFORE], store_module.SCHEMA_DOCUMENT_MARKS],
    "pictures": [*store_module.MIGRATIONS[:BEFORE], store_module.SCHEMA_IMAGES],
}


@pytest.mark.parametrize("branch", OLDER)
def test_a_store_of_each_branch_opens_with_the_joined_schema(tmp_path, branch):
    path = tmp_path / "valor.sqlite"
    raw = sqlite3.connect(path)
    for number, step in enumerate(OLDER[branch], 1):
        raw.executescript(f"{step}\nPRAGMA user_version = {number};")
    raw.close()
    store = Store(path)
    assert store.schema_version == len(store_module.MIGRATIONS)
    columns = {r[1] for r in store.conn.execute("PRAGMA table_info(printed_measure)")}
    tables = {r[0] for r in store.conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {"group_page", "image", "qualifiers"} <= columns
    assert {"document_mark", "image_refusal"} <= tables
    store.close()
    Store(path).close()  # and opens again
