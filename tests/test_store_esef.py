"""The store of Plan 5: a gap keeps what an ESEF extension says of itself, a database of Plan 4 is
upgraded with its gaps intact, and a company is found by its LEI or its ISIN."""

import sqlite3

import pytest

from valor import store as store_module
from valor.store import AmbiguousCompany, Company, Store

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
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert [g["detail"] for g in new.gaps("sec:1")] == [{}]
    new.close()
    assert sqlite3.connect(path).execute("PRAGMA user_version").fetchone()[0] == len(store_module.MIGRATIONS)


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


def test_a_blank_reference_never_finds_a_company_with_an_empty_lei_or_isin(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("sec:1", "Blank", cik="1", lei="", isin="  "))
    assert (s.company("sec:1").lei, s.company("sec:1").isin) == (None, None)
    for ref in ("", "  "):
        assert s.company(ref) is None, repr(ref)
    s.close()


def test_an_lei_or_isin_on_two_companies_is_ambiguous_and_none_is_picked(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:A", "A", lei="529900EJEMPLOIND0044"))
    s.upsert_company(Company("lei:B", "B", lei="529900EJEMPLOIND0044"))
    s.upsert_company(Company("isin:C", "C", isin="ES0000EJEMP5"))
    s.upsert_company(Company("isin:D", "D", isin="ES0000EJEMP5"))
    for ref in ("529900ejemploind0044", "ES0000EJEMP5"):
        with pytest.raises(AmbiguousCompany) as err:
            s.company(ref)
        assert len(err.value.matches) == 2
    s.close()


def test_the_exact_company_id_wins_over_an_lei_or_isin_that_is_also_shared(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("ES0000EJEMP5", "ById"))
    s.upsert_company(Company("lei:Y", "ByIsin", isin="ES0000EJEMP5"))
    s.upsert_company(Company("lei:Z", "ByIsinToo", isin="ES0000EJEMP5"))
    assert s.company("ES0000EJEMP5").name == "ById"
    s.close()


def test_an_lei_or_isin_is_stored_in_upper_case_and_found_by_any_case(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("lei:q", "Lower", lei=" 529900ejemploind0044 ", isin="es0000ejemp5"))
    stored = s.company("lei:q")
    assert (stored.lei, stored.isin) == ("529900EJEMPLOIND0044", "ES0000EJEMP5")
    assert s.company("529900EJEMPLOIND0044").name == "Lower" and s.company("es0000ejemp5").name == "Lower"
    s.close()


def test_the_exact_company_id_wins_over_a_cik_that_reads_the_same(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company("sec:other", "ByCik", cik="1"))
    s.upsert_company(Company("0000000001", "ById"))
    assert s.company("0000000001").name == "ById"
    s.close()
