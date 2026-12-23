"""Schema 9: the page of the treasury figure of a share count, when it is not the page of the ordinary one."""

from test_store_v8 import LEI, ROWS, insert

import valor.store as store_module
from valor.sharecount import active_share_count
from valor.store import Company, Store


def test_a_store_of_schema_8_is_migrated_and_its_count_keeps_working(tmp_path, monkeypatch):
    path = tmp_path / "valor.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:8])
    old = Store(path)
    assert old.schema_version == 8
    old.upsert_company(Company(LEI, "Merlin", ticker="MRL"))
    insert(old.conn, "share_count", ROWS["share_count"])
    old.conn.commit()
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS) == 9
    count = active_share_count(new, LEI)
    assert (count.pdf_page, count.treasury_page) == (1, None)
    assert "treasury_page" not in count.as_entry()
