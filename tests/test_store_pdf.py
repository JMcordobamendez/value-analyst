import pytest
from test_store import _fact

import valor.store as store_module
from valor.model import Source
from valor.store import Company, PdfReport, Store, StoreError

CID = "sec:0000320193"


@pytest.fixture
def store():
    s = Store(":memory:")
    s.upsert_company(Company(CID, "Apple Inc.", ticker="AAPL", cik="0000320193"))
    s.upsert_company(Company("sec:2", "Other Inc.", ticker="OTH", cik="2"))
    yield s
    s.close()


def _report(report_id="a" * 64, company_id=CID, **kw):
    base = dict(company_id=company_id, report_id=report_id, kind="annual", fiscal_year=2023,
                period_end="2023-09-30", months=12, language="en", carve_out=False,
                url="https://example.com/ar.pdf", file_name="ar.pdf", published="2023-11-03",
                header={"pages": 120, "title": "Annual report"}, imported_at="2026-11-16T10:00:00")
    base.update(kw)
    return PdfReport(**base)


def _quarantine_row(report_id="a" * 64, cid="c1", **kw):
    base = dict(report_id=report_id, cid=cid, line_item="revenue", check_failed="sum",
                why="parts do not add up", body={"value": "1"})
    base.update(kw)
    return base


def test_a_new_database_has_the_pdf_tables_at_schema_5(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    assert s.schema_version == len(store_module.MIGRATIONS)
    for table in ("pdf_report", "pdf_candidate", "pdf_quarantine"):
        s.conn.execute(f"SELECT * FROM {table}")
    s.close()


def test_a_database_at_schema_4_is_migrated_without_losing_a_fact(tmp_path, monkeypatch):
    path = tmp_path / "v4.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:4])
    old = Store(path)
    assert old.schema_version == 4
    old.upsert_company(Company(CID, "Apple Inc.", ticker="AAPL", cik="0000320193"))
    old.replace_facts(CID, Source.SEC_XBRL, [_fact()])
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS)
    assert [f.line_item for f in new.facts(CID)] == ["revenue"]
    assert new.pdf_reports(CID) == []
    new.close()


def test_a_report_with_its_candidates_round_trips(store):
    report = _report()
    cands = [("c2", {"line_item": "net_income", "value": "5"}),
             ("c1", {"line_item": "revenue", "value": "10", "nested": {"a": [1, 2]}})]
    store.put_pdf_report(report, cands)
    assert store.pdf_reports(CID) == [report]
    assert store.pdf_candidates(CID) == [("a" * 64, "c1", cands[1][1]), ("a" * 64, "c2", cands[0][1])]


def test_a_carve_out_report_without_a_publication_date_round_trips(store):
    report = _report("e" * 64, carve_out=True, published=None)
    store.put_pdf_report(report, [])
    [back] = store.pdf_reports(CID)
    assert back == report
    assert back.carve_out is True and back.published is None


def test_reports_come_ordered_by_period_end_then_kind(store):
    late = _report("b" * 64, period_end="2024-09-30", fiscal_year=2024)
    interim = _report("c" * 64, kind="interim")
    annual = _report("d" * 64)
    for r in (late, interim, annual):
        store.put_pdf_report(r, [])
    assert [r.report_id for r in store.pdf_reports(CID)] == ["d" * 64, "c" * 64, "b" * 64]


def test_putting_a_report_again_replaces_its_candidates_and_only_its_own(store):
    a, b = _report("a" * 64), _report("b" * 64, fiscal_year=2022, period_end="2022-09-30")
    store.put_pdf_report(a, [("c1", {"v": 1}), ("c2", {"v": 2})])
    store.put_pdf_report(b, [("c1", {"v": 9})])
    store.put_pdf_report(a, [("c3", {"v": 3})])
    assert store.pdf_candidates(CID, "a" * 64) == [("a" * 64, "c3", {"v": 3})]
    assert store.pdf_candidates(CID, "b" * 64) == [("b" * 64, "c1", {"v": 9})]
    assert len(store.pdf_reports(CID)) == 2


def test_removing_a_report_removes_its_candidates(store):
    a, b = _report("a" * 64), _report("b" * 64, fiscal_year=2022, period_end="2022-09-30")
    store.put_pdf_report(a, [("c1", {"v": 1})])
    store.put_pdf_report(b, [("c1", {"v": 2})])
    assert store.remove_pdf_report(CID, "a" * 64) is True
    assert store.remove_pdf_report(CID, "a" * 64) is False
    assert [r.report_id for r in store.pdf_reports(CID)] == ["b" * 64]
    assert store.pdf_candidates(CID) == [("b" * 64, "c1", {"v": 2})]


def test_the_quarantine_is_replaced_whole_per_company(store):
    assert store.replace_pdf_quarantine(CID, [_quarantine_row(cid="c1"),
                                              _quarantine_row(cid="c2", line_item=None)]) == 2
    store.replace_pdf_quarantine("sec:2", [_quarantine_row(cid="x1")])
    assert store.replace_pdf_quarantine(CID, [_quarantine_row(cid="c3")]) == 1
    assert [r["cid"] for r in store.pdf_quarantine(CID)] == ["c3"]
    assert [r["cid"] for r in store.pdf_quarantine("sec:2")] == ["x1"]
    assert store.pdf_quarantine("sec:2")[0] == _quarantine_row(cid="x1")
    assert store.replace_pdf_quarantine(CID, []) == 0
    assert store.pdf_quarantine(CID) == []
    assert len(store.pdf_quarantine("sec:2")) == 1


def test_a_quarantine_row_without_a_line_item_reads_back_as_none(store):
    store.replace_pdf_quarantine(CID, [_quarantine_row(line_item=None)])
    assert store.pdf_quarantine(CID)[0]["line_item"] is None


def test_the_quarantine_is_never_among_the_facts_a_metric_reads(store):
    store.put_pdf_report(_report(), [("c1", {"line_item": "revenue", "value": "10"})])
    store.replace_pdf_quarantine(CID, [_quarantine_row()])
    assert store.facts(CID) == []
    assert store.facts(CID, source=Source.PDF) == []
    assert store.facts(CID, interim=True) == []


def test_a_report_of_an_unknown_company_is_refused(store):
    with pytest.raises(StoreError, match="unknown company"):
        store.put_pdf_report(_report(company_id="sec:nope"), [])
    assert store.conn.execute("SELECT COUNT(*) FROM pdf_report").fetchone()[0] == 0


def test_a_quarantine_of_an_unknown_company_is_refused(store):
    with pytest.raises(StoreError, match="unknown company"):
        store.replace_pdf_quarantine("sec:nope", [_quarantine_row()])


def test_the_same_report_id_under_another_company_is_left_alone_when_replacing(store):
    mine, theirs = _report(), _report(company_id="sec:2")
    store.put_pdf_report(mine, [("c1", {"v": 1})])
    store.put_pdf_report(theirs, [("c1", {"v": 2})])
    store.put_pdf_report(mine, [("c9", {"v": 9})])
    assert store.pdf_candidates(CID) == [("a" * 64, "c9", {"v": 9})]
    assert store.pdf_candidates("sec:2") == [("a" * 64, "c1", {"v": 2})]
    assert store.pdf_reports("sec:2") == [theirs]


def test_the_same_report_id_under_another_company_is_left_alone_when_removing(store):
    store.put_pdf_report(_report(), [("c1", {"v": 1})])
    theirs = _report(company_id="sec:2")
    store.put_pdf_report(theirs, [("c1", {"v": 2})])
    store.replace_pdf_quarantine("sec:2", [_quarantine_row()])
    assert store.remove_pdf_report(CID, "a" * 64) is True
    assert store.pdf_reports("sec:2") == [theirs]
    assert store.pdf_candidates("sec:2") == [("a" * 64, "c1", {"v": 2})]
    assert len(store.pdf_quarantine("sec:2")) == 1


def test_removing_a_report_removes_its_quarantine_rows_and_only_those(store):
    store.put_pdf_report(_report("a" * 64), [])
    store.put_pdf_report(_report("b" * 64, fiscal_year=2022, period_end="2022-09-30"), [])
    store.replace_pdf_quarantine(CID, [_quarantine_row("a" * 64, "c1"),
                                       _quarantine_row("b" * 64, "c2")])
    store.remove_pdf_report(CID, "a" * 64)
    assert [r["cid"] for r in store.pdf_quarantine(CID)] == ["c2"]
