"""The store of Plan 5: a gap keeps what an ESEF extension says of itself, a database of Plan 4 is
upgraded with its gaps intact, and a company is found by its LEI or its ISIN."""

import sqlite3

from valor import store as store_module
from valor.store import Company, Store

GAP = {"concept": "ejm:NetSales", "period_end": "2025-12-31", "period_start": "2025-01-01",
       "value": "9", "unit": "EUR", "document": "R2025", "reason": "no_mapping"}


def test_a_gap_keeps_the_label_definition_and_anchor_of_its_extension(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:X", "Ejemplo"))
    evidence = {"label": "Net sales", "definition": None,
                "anchors": [{"concept": "ifrs-full:Revenue", "relation": "narrower_than"}]}
    s.replace_gaps("lei:X", [{**GAP, "detail": evidence}, {**GAP, "concept": "ejm:Other"}])
    found = {g["concept"]: g["detail"] for g in s.gaps("lei:X")}
    assert found == {"ejm:NetSales": evidence, "ejm:Other": {}}
    s.close()


def test_a_database_of_plan_4_is_upgraded_and_its_gaps_get_an_empty_detail(tmp_path, monkeypatch):
    path = tmp_path / "plan4.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:3])
    old = Store(path)
    old.upsert_company(Company("sec:1", "Old Co", cik="1"))
    old.conn.execute("INSERT INTO gap VALUES ('sec:1','acme:X','2024-12-31',NULL,'1','USD','a','no_mapping')")
    old.conn.commit()
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == 4
    assert [g["detail"] for g in new.gaps("sec:1")] == [{}]
    new.close()
    assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == 4


def test_a_company_is_found_by_its_lei_or_its_isin_in_any_case(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:529900EJEMPLOIND0044", "Ejemplo", lei="529900EJEMPLOIND0044",
                             isin="ES0000EJEMP5"))
    s.upsert_company(Company("sec:1", "Other", cik="1", ticker="OTH"))
    for ref in ("529900EJEMPLOIND0044", "529900ejemploind0044", "ES0000EJEMP5", " es0000ejemp5 ",
                "lei:529900EJEMPLOIND0044"):
        assert s.company(ref).name == "Ejemplo", ref
    assert s.company("OTH").name == "Other" and s.company("ES0000EJEMP4") is None
    s.close()
