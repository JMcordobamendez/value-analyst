"""The official share count of a competitor is a judgement of the run, like the company's own (final review of
Plan 7, F1): its figures in the comparables table carry J, so the run lists it and its PDF is a source."""

import json
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_share_count_cli import run
from test_sharecount import GOOD, LEI, OWNERSHIP, _facts

import valor.quote as market
from valor.chart import load_us_gaap
from valor.model import Fact, Source, Status
from valor.store import Company, QuoteRow, Store

PEER = "lei:213800TESTPEER00001"


def _company(s, company_id, name, ticker):
    s.upsert_company(Company(company_id=company_id, name=name, ticker=ticker, currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value,
                                     "chart_version": load_us_gaap()[0].version,
                                     "mapping_version": load_us_gaap()[1].version,
                                     "cover_count": {"status": "not_available"},
                                     "share_count_check": "not_available"}))
    s.replace_facts(company_id, Source.ESEF_XBRL,
                    [Fact(company_id, f.line_item, f.fiscal_year, f.period_end, Source.ESEF_XBRL,
                          Status.OFFICIAL, value=f.value) for f in _facts()])
    s.add_quote(QuoteRow(company_id, "2026-11-18T18:00:00", "agreed", Decimal("20"), "EUR", "2026-11-18",
                         None, {"reason": None}))


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    _company(s, LEI, "Acme N.V.", "ACM")
    _company(s, PEER, "Peer N.V.", "PNV")
    s.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    pdf = make_pdf(tmp_path / "peer.pdf", [OWNERSHIP])
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, pdf, tmp_path


def record_peer(env, pdf, ticker="PNV"):
    argv = ["share-count", ticker, "--pdf", str(pdf), "--page", "1", "--ordinary", str(GOOD["ordinary"]),
            "--treasury", str(GOOD["treasury"]), "--as-of", GOOD["as_of"], "--reason", GOOD["reason"]]
    for quote in GOOD["quotes"]:
        argv += ["--quote", quote]
    code, out = run(env, *argv)
    assert code == 0, out
    return out


def tables(env, path, *extra):
    code, out = run(env, "report-tables", "ACM", "--peers", "PNV", "--run", str(path), *extra)
    assert code == 0, out
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_count_of_a_competitor_is_listed_in_the_run_with_whose_it_is(world):
    env, pdf, tmp = world
    count = record_peer(env, pdf)
    saved = tables(env, tmp / "run.json")
    assert [(c["id"], c["company_id"]) for c in saved["judgements"]["share_counts"]] == [(count["id"], PEER)]


def test_the_company_and_the_competitor_counts_come_out_sorted_by_id(world):
    env, pdf, tmp = world
    other = make_pdf(tmp / "main.pdf", [OWNERSHIP, OWNERSHIP])
    peer = record_peer(env, pdf)  # id 1, the competitor's
    main_count = record_peer(env, other, "ACM")  # id 2, the company's own
    saved = tables(env, tmp / "run.json")
    assert [(c["id"], c["company_id"]) for c in saved["judgements"]["share_counts"]] == [
        (peer["id"], PEER), (main_count["id"], LEI)]


def test_the_pdf_of_the_count_of_a_competitor_is_among_the_documents_of_the_run_once(world):
    env, pdf, tmp = world
    record_peer(env, pdf)
    saved = tables(env, tmp / "run.json")
    sha = saved["judgements"]["share_counts"][0]["pdf_sha256"]
    assert [d["id"] for d in saved["documents"]].count(sha) == 1
    again = tables(env, tmp / "run.json")  # again: no duplicate
    assert [d["id"] for d in again["documents"]].count(sha) == 1


def test_a_competitor_dropped_from_the_report_takes_its_count_out_of_the_run(world):
    env, pdf, tmp = world
    record_peer(env, pdf)
    path = tmp / "run.json"
    assert len(tables(env, path)["judgements"]["share_counts"]) == 1
    assert run(env, "report-tables", "ACM", "--peers", "--run", str(path))[0] == 0
    assert json.loads(path.read_text(encoding="utf-8"))["judgements"]["share_counts"] == []


def test_a_competitor_count_that_was_removed_leaves_the_run_at_the_next_report_tables(world):
    env, pdf, tmp = world
    count = record_peer(env, pdf)
    path = tmp / "run.json"
    assert len(tables(env, path)["judgements"]["share_counts"]) == 1
    assert run(env, "share-count", "remove", str(count["id"]))[0] == 0
    assert tables(env, path)["judgements"]["share_counts"] == []


def test_an_entry_written_before_the_company_id_still_reads_in_every_reader(world, tmp_path):
    """A run file of before this fix (a delivered note's) lists its counts with no ``company_id``."""
    from valor.auditcopy import _count_name, _is_count_pdf
    from valor.interrogation import mandatory_items
    from valor.runfile import judgements_of

    env, pdf, tmp = world
    record_peer(env, pdf)
    saved = tables(env, tmp / "run.json")
    for entry in saved["judgements"]["share_counts"]:
        del entry["company_id"]
    assert mandatory_items(saved) == [("share_count", 1)]
    assert [_count_name(c) for c in judgements_of(saved)["share_counts"]] == ["share-count-1"]
    listed = next(d for d in saved["documents"] if d["kind"] == "pdf_report")
    assert _is_count_pdf(listed, saved)


def test_the_interrogation_asks_about_the_count_of_a_competitor_and_accepts_its_withdrawal(
        world, aapl_world, tmp_path, capsys):
    from test_interrogation_cli import NOTE, _unsupported, interrogate, prepared

    env, pdf, tmp = world
    count = record_peer(env, pdf)
    listed = tables(env, tmp / "run.json")["judgements"]["share_counts"]  # what the run says of the peer's
    note, path = prepared(aapl_world, tmp_path / "interrogation", capsys,
                          questions=[_unsupported("share_count")],
                          note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["judgements"]["share_counts"] = listed
    path.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, path, capsys)  # the question about the peer's count stands, and so does it
    assert code == 1 and [p["code"] for p in out["problems"]] == ["share_count_not_removed"]
    assert f"`valor share-count remove {count['id']}`" in out["problems"][0]["message"]
    assert run(env, "share-count", "remove", str(count["id"]))[0] == 0  # withdrawn, then the report again
    saved["judgements"]["share_counts"] = tables(env, tmp / "run.json")["judgements"]["share_counts"]
    path.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, path, capsys)[0] == 0
