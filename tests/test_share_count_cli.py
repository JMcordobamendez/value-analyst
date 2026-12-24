"""`valor share-count`: the write command that records an official count, and what metrics do with it."""

import io
import json
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pdf_support import make_pdf
from test_sharecount import GOOD, ISSUED_PAGE, LEI, OWNERSHIP, TREASURY_PAGE, _facts

import valor.quote as market
from valor.chart import load_us_gaap
from valor.cli import READ_ONLY_COMMANDS, main
from valor.interrogation import cited_pages, page_source_text
from valor.model import Source
from valor.store import Company, QuoteRow, Store


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value,
                                     "chart_version": load_us_gaap()[0].version,
                                     "mapping_version": load_us_gaap()[1].version,
                                     "cover_count": {"status": "not_available"},
                                     "share_count_check": "not_available"}))
    s.replace_facts(LEI, Source.ESEF_XBRL, _facts())
    s.add_quote(QuoteRow(LEI, "2026-11-18T18:00:00", "agreed", Decimal("20"), "EUR", "2026-11-18", None,
                         {"reason": None}))
    s.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, make_pdf(tmp_path / "annual.pdf", [OWNERSHIP])


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def record(env, pdf, **changes):
    g = GOOD | changes
    argv = ["share-count", "ACM", "--pdf", str(pdf), "--page", str(g["page"]),
            "--ordinary", str(g["ordinary"]), "--treasury", str(g["treasury"]),
            "--as-of", g["as_of"], "--reason", g["reason"]]
    for quote in g["quotes"]:
        argv += ["--quote", quote]
    return run(env, *argv)


def test_share_count_records_a_count_and_says_how_to_undo_it(world):
    env, pdf = world
    code, out = record(env, pdf)
    assert code == 0 and out["outstanding"] == 137_640_289 and out["cross_check"]["ratio"] == "0.980"
    assert f"valor share-count remove {out['id']}" in out["next"].replace("<id>", str(out["id"]))


@pytest.mark.parametrize(("changes", "code"), [
    ({"quotes": ["Ordinary Shares issued 141,331,634 as at 31 August",
                 "Treasury shares held 3,691,345"]}, "share_count_quote_not_on_page"),
    ({"ordinary": 204_371_997, "quotes": ["Total shares of every class 204,371,997",
                                          "Treasury shares held 3,691,345"]}, "share_count_cross_check"),
])
def test_share_count_errors_are_the_codes_of_the_module(world, changes, code):
    env, pdf = world
    assert record(env, pdf, **changes)[1]["error"] == code


@pytest.mark.parametrize(("argv", "code"), [
    (["--pdf", "missing.pdf"], "pdf_unreadable"),
    (["--page", "99"], "page_out_of_range"),
])
def test_a_pdf_the_command_cannot_read_gives_the_code_of_the_text_layer(world, argv, code):
    env, pdf = world
    given = {"--pdf": str(pdf), "--page": "1"} | dict(zip(argv[::2], argv[1::2], strict=True))
    out = run(env, "share-count", "ACM", "--pdf", given["--pdf"], "--page", given["--page"], "--ordinary",
              "141331634", "--treasury", "3691345", "--as-of", "2026-08-31", "--quote",
              "Ordinary Shares issued 141,331,634", "--reason", "r")[1]
    assert out["error"] == code


def test_a_number_with_separators_is_a_usage_error(world):
    env, pdf = world
    code, out = run(env, "share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary", "141,331,634",
                    "--treasury", "3691345", "--as-of", "2026-08-31", "--quote", "a b c", "--reason", "r")
    assert code == 1 and out["error"] == "usage"


def test_metrics_use_the_count_once_recorded_and_lose_it_once_removed(world):
    env, pdf = world
    assert run(env, "metrics", "ACM")[1]["market"]["shares"]["reason"] == "cover_share_count_not_available"
    ident = record(env, pdf)[1]["id"]
    shares = run(env, "metrics", "ACM")[1]["market"]["shares"]
    assert "official_share_count" in shares["notes"] and shares["mark"] == "P½J"
    assert run(env, "share-count", "remove", str(ident))[0] == 0
    assert run(env, "metrics", "ACM")[1]["market"]["shares"]["reason"] == "cover_share_count_not_available"


def test_share_count_is_not_a_read_command():
    assert "share-count" not in READ_ONLY_COMMANDS


def test_a_report_table_names_the_recorded_count(world):
    env, pdf = world
    run(env, "share-count", "remove", str(record(env, pdf)[1]["id"]))
    ident = record(env, pdf)[1]["id"]  # id 2, not the page number
    assert ident == 2
    code, out = run(env, "report-tables", "ACM")
    assert code == 0, out
    assert ("Acciones: recuento a 2026-08-31, leído en el informe publicado por la empresa (PDF, p. 1; "
            f"recuento {ident} de `valor share-count`, juicio J)") in json.dumps(out, ensure_ascii=False)


def test_a_fiscal_year_closing_after_the_count_retires_it_and_keeps_the_guard(world):
    env, pdf = world
    record(env, pdf)
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    later = [replace(f, fiscal_year=2027, period_end="2027-08-31") for f in _facts()]
    s.replace_facts(LEI, Source.ESEF_XBRL, [*_facts(), *later])
    s.close()
    out = run(env, "metrics", "ACM")[1]["market"]
    assert out["shares"].get("reason") == "official_count_older_than_annual"
    assert out["per_share_guard"] == "share_count_check:not_available"


def test_a_count_with_full_width_digits_is_a_usage_error(world):
    env, pdf = world
    code, out = run(env, "share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--ordinary",
                    "１４１３３１６３４", "--treasury", "3691345", "--as-of", "2026-08-31", "--quote",
                    "a b c", "--reason", "r")
    assert code == 1 and out["error"] == "usage"


def test_a_count_dated_after_the_commands_own_day_is_refused(world):
    env, pdf = world  # the clock is fixed at 2026-11-19
    assert record(env, pdf, as_of="2026-11-20")[1].get("error") == "share_count_future"


def test_gaps_lists_the_share_counts_removed_ones_included(world):
    env, pdf = world
    ident = record(env, pdf)[1]["id"]
    run(env, "share-count", "remove", str(ident))
    listed = run(env, "gaps", "ACM")[1]["share_counts"]
    assert [c["id"] for c in listed] == [ident] and listed[0]["removed_at"]


def test_the_pdf_of_a_share_count_is_among_the_sources_of_the_run_once(world, tmp_path):
    env, pdf = world
    count = record(env, pdf)[1]
    run_file = tmp_path / "run.json"
    assert run(env, "report-tables", "ACM", "--run", str(run_file))[0] == 0
    saved = json.loads(run_file.read_text(encoding="utf-8"))
    sha = saved["judgements"]["share_counts"][0]["pdf_sha256"]
    assert count["id"] == saved["judgements"]["share_counts"][0]["id"]
    listed = [d for d in saved["documents"] if d["id"] == sha]
    assert len(listed) == 1 and listed[0]["kind"] == "pdf_report"
    row = next(line for line in saved["tables"]["sources"].splitlines() if line.startswith(f"| {sha} |"))
    assert row == f"| {sha} | A | informe PDF | — | — | — | texto no guardado |"  # not citable; no date known
    assert run(env, "report-tables", "ACM", "--run", str(run_file))[0] == 0  # again: no duplicate
    again = json.loads(run_file.read_text(encoding="utf-8"))
    assert [d["id"] for d in again["documents"]].count(sha) == 1


def test_a_pdf_the_store_lists_already_is_not_listed_twice(world, tmp_path):
    from valor.runfile import sha256_file
    from valor.store import Document

    env, pdf = world
    record(env, pdf)
    sha = sha256_file(pdf)
    text = tmp_path / "annual.txt"
    text.write_text("text", encoding="utf-8")
    store = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    store.upsert_document(Document("file:annual.pdf", LEI, "pdf_report", str(pdf), str(text), sha,
                                   "2026-11-19", accession=sha, filed="2026-08-31"))
    store.close()
    run_file = tmp_path / "run.json"
    assert run(env, "report-tables", "ACM", "--run", str(run_file))[0] == 0
    saved = json.loads(run_file.read_text(encoding="utf-8"))
    assert [d["id"] for d in saved["documents"]].count(sha) == 1
    assert next(d for d in saved["documents"] if d["id"] == sha)["text_sha256"] is not None


URL = "https://www.example.org/download?file=annual-report.pdf"


def record_with(env, pdf, *extra):
    g = GOOD
    argv = ["share-count", "ACM", "--pdf", str(pdf), "--page", str(g["page"]),
            "--ordinary", str(g["ordinary"]), "--treasury", str(g["treasury"]),
            "--as-of", g["as_of"], "--reason", g["reason"], *extra]
    for quote in g["quotes"]:
        argv += ["--quote", quote]
    return run(env, *argv)


def _documents(env):
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    try:
        return s.documents(LEI)
    finally:
        s.close()


def test_a_count_with_its_url_and_date_stores_the_pdf_as_a_document_with_its_text(world):
    from pathlib import Path

    from valor.runfile import document_entries, sha256_file

    env, pdf = world
    code, out = record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    assert code == 0, out
    [doc] = _documents(env)
    digest = sha256_file(pdf)
    assert (doc.url, doc.kind, doc.accession, doc.filed, doc.fetched_on) == (
        f"pdf:{digest}", "pdf_report", digest, "2026-10-29", "2026-11-19")
    assert doc.detail["url"] == URL and Path(doc.text_path).is_file()
    assert "Total shares of every class\n204,371,997" in Path(doc.text_path).read_text(encoding="utf-8")
    [entry] = document_entries([doc])
    assert entry["address"] == URL and entry["url"] == f"pdf:{digest}"  # the store key stays the key
    assert entry["text_sha256"] == sha256_file(Path(doc.text_path))


def test_the_stored_address_of_a_count_pdf_is_redacted_in_the_run(world):
    from valor.runfile import document_entries

    env, pdf = world
    record_with(env, pdf, "--url", "https://www.example.org/r.pdf?api_key=sekret123&file=1")
    [entry] = document_entries(_documents(env))
    assert "sekret123" not in json.dumps(entry) and entry["address"].startswith("https://www.example.org/r.pdf")


def test_a_count_without_a_url_stores_no_document_as_before(world):
    env, pdf = world
    assert record_with(env, pdf)[0] == 0
    assert _documents(env) == []


@pytest.mark.parametrize("extra", [["--published", "2026-10-29"],
                                   ["--url", URL, "--published", "20261029"], ["--url", "ftp://example.org/r.pdf"],
                                   ["--url", URL, "--published", "29/10/2026"],
                                   ["--url", URL, "--published", "2026-11-20"]])
def test_a_bad_url_or_date_is_a_usage_error_and_writes_nothing(world, extra):
    env, pdf = world
    code, out = record_with(env, pdf, *extra)
    assert code == 1 and out["error"] == "usage"
    assert _documents(env) == []
    assert run(env, "metrics", "ACM")[1]["market"]["shares"]["reason"] == "cover_share_count_not_available"






def test_the_run_lists_the_count_pdf_once_with_its_text_and_the_sources_table_shows_it(world):
    from valor.cli import _with_count_pdfs
    from valor.report import sources_tables
    from valor.runfile import document_entries, sha256_file
    from valor.sharecount import share_counts_for

    env, pdf = world
    record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    entries = _with_count_pdfs(document_entries(s.documents(LEI)), share_counts_for(s, LEI))
    s.close()
    digest = sha256_file(pdf)
    assert [e["id"] for e in entries] == [digest]
    row = "\n".join(sources_tables(entries, []).values())
    assert f"| {digest} | A | informe PDF | example.org | 2026-10-29 | 2026-11-19 | oficial |" in row
    assert "texto no guardado" not in row


def _other_pdf(tmp_path):
    return make_pdf(tmp_path / "other.pdf", [OWNERSHIP, OWNERSHIP])


def test_a_refused_count_stores_no_document_of_the_pdf_it_was_given(world, tmp_path):
    env, pdf = world
    assert record_with(env, pdf)[0] == 0  # a count is in force
    other = _other_pdf(tmp_path)
    out = record_with(env, other, "--url", URL, "--published", "2026-10-29")[1]
    assert out["error"] == "share_count_exists"
    assert _documents(env) == []


def test_a_publication_date_of_today_is_accepted(world):
    env, pdf = world  # the clock is fixed at 2026-11-19
    assert record_with(env, pdf, "--url", URL, "--published", "2026-11-19")[0] == 0
    assert _documents(env)[0].filed == "2026-11-19"


def test_the_stored_document_points_at_the_store_copy_and_names_its_text_by_the_hash(world):
    from pathlib import Path

    from valor.runfile import sha256_file

    env, pdf = world
    record_with(env, pdf, "--url", URL)
    [doc] = _documents(env)
    digest = sha256_file(pdf)
    folder = Path(env["VALOR_DATA_DIR"]) / "documents" / "pdf"
    assert Path(doc.raw_path) == folder / f"{digest}.pdf" and sha256_file(Path(doc.raw_path)) == digest
    assert Path(doc.text_path) == folder / f"{digest}.txt"
    assert doc.detail["pages"] == 1 and doc.detail["file"] == "annual.pdf" and doc.filed is None


def test_a_pdf_import_after_the_count_leaves_one_row(world):
    from dataclasses import replace

    env, pdf = world
    record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    [doc] = s.documents(LEI)
    s.upsert_document(replace(doc, detail={**doc.detail, "url": URL}))  # what import_report writes
    assert len(s.documents(LEI)) == 1 and s.conn.execute("SELECT COUNT(*) FROM document").fetchone()[0] == 1
    s.close()


def test_the_address_is_stored_without_its_secrets(world):
    env, pdf = world
    record_with(env, pdf, "--url", "https://www.example.org/r.pdf?api_key=sekret123&file=1")
    [doc] = _documents(env)
    assert "sekret123" not in doc.detail["url"] and "<redacted>" in doc.detail["url"]
    for path in Path(env["VALOR_DATA_DIR"]).glob("valor.sqlite*"):  # what audit-copy --store copies
        assert b"sekret123" not in path.read_bytes()


def _stored_before(env, *, company=LEI, **changes):
    from valor.runfile import sha256_file
    from valor.store import Document

    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    if company != LEI:
        s.upsert_company(Company(company_id=company, name="Other N.V.", ticker="OTH", currency="EUR"))
    digest = sha256_file(Path(env["VALOR_PDF"]))
    base = {"url": f"pdf:{digest}", "company_id": company, "kind": "pdf_report", "raw_path": "raw",
            "text_path": "text", "sha256": digest, "fetched_on": "2026-01-01", "accession": digest,
            "filed": "2026-10-29", "detail": {"url": URL}}
    s.upsert_document(Document(**(base | changes)))
    s.close()


@pytest.fixture
def stored(world):
    env, pdf = world
    return {**env, "VALOR_PDF": str(pdf)}, pdf


def _no_count(env):
    return run(env, "metrics", "ACM")[1]["market"]["shares"]["reason"] == "cover_share_count_not_available"


def test_a_pdf_already_stored_for_another_company_is_an_error_and_nothing_is_recorded(stored):
    env, pdf = stored
    _stored_before(env, company="lei:OTHER")
    code, out = record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    assert code != 0 and out["error"] == "share_count_pdf_of_another_company"
    assert _no_count(env) and _documents(env) == []


def test_a_pdf_already_stored_for_the_linked_company_is_kept(stored):
    env, pdf = stored
    _stored_before(env, company="lei:OTHER")
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    me = s.company(LEI)
    link = {"primary": "esef_xbrl", "cross_check": {"company_id": "lei:OTHER"}}
    s.upsert_company(replace(me, detail={**me.detail, "sources": link}))
    s.close()
    code, out = record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    assert code == 0, out
    assert out["document"] == "already stored"


@pytest.mark.parametrize("changes", [{"detail": {"url": "https://other.example/x.pdf"}},
                                     {"detail": {"url": None}}, {"filed": "2026-10-01"}])
def test_a_stored_document_of_the_company_that_disagrees_is_refused(stored, changes):
    env, pdf = stored
    _stored_before(env, **changes)
    code, out = record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    assert code != 0 and out["error"] == "share_count_document_conflict"
    assert _no_count(env)


def test_a_stored_document_of_the_company_that_agrees_is_kept_and_said_so(stored):
    env, pdf = stored
    _stored_before(env)
    code, out = record_with(env, pdf, "--url", URL, "--published", "2026-10-29")
    assert code == 0, out
    assert out["document"] == "already stored"
    [doc] = _documents(env)
    assert (doc.raw_path, doc.text_path, doc.fetched_on) == ("raw", "text", "2026-01-01")


def test_a_new_document_is_said_to_be_stored_and_without_a_url_there_is_no_word_of_it(stored):
    env, pdf = stored
    assert record_with(env, pdf, "--url", URL)[1]["document"] == "stored"
    run(env, "share-count", "remove", "1")
    assert "document" not in record_with(env, pdf)[1]


def test_without_a_url_a_pdf_stored_for_another_company_changes_nothing(stored):
    env, pdf = stored
    _stored_before(env, company="lei:OTHER")
    code, out = record_with(env, pdf)
    assert code == 0 and "document" not in out and _documents(env) == []


def test_the_usage_line_names_the_new_flags():
    from valor.cli import SHARE_COUNT_USAGE

    assert "--url" in SHARE_COUNT_USAGE and "--published" in SHARE_COUNT_USAGE


def test_an_address_with_a_user_or_password_is_a_usage_error_that_does_not_echo_it(world):
    env, pdf = world
    code, out = record_with(env, pdf, "--url", "https://alice:hunter2@www.example.org/r.pdf")
    assert code != 0 and out["error"] == "usage"
    assert "hunter2" not in json.dumps(out) and "alice" not in json.dumps(out)
    assert _documents(env) == [] and _no_count(env)


@pytest.mark.parametrize(("changes", "extra", "wanted", "unwanted"), [
    ({"detail": {"url": None}}, ["--published", "2026-10-29"], "leave out --url", ("None", "give those")),
    ({"detail": {"url": "https://x.example/r.pdf"}}, [], "give those", ("None",)),
    ({"detail": {"url": "https://x.example/r.pdf?api_key=sekret123"}}, [], "<redacted>", ("sekret123",)),
])
def test_the_conflict_message_is_honest_about_what_to_do(stored, changes, extra, wanted, unwanted):
    env, pdf = stored
    _stored_before(env, **changes)
    out = record_with(env, pdf, "--url", URL, *extra)[1]
    assert out["error"] == "share_count_document_conflict"
    assert wanted in out["message"] and not any(word in out["message"] for word in unwanted)


def test_the_treasury_page_reaches_the_tables_the_run_and_the_copy_source(world, tmp_path):
    env, _ = world
    pdf = make_pdf(tmp_path / "split.pdf", [ISSUED_PAGE, TREASURY_PAGE])
    out = run(env, "share-count", "ACM", "--pdf", str(pdf), "--page", "1", "--treasury-page", "2",
              "--ordinary", "141331634", "--treasury", "3691345", "--as-of", "2026-08-31", "--reason", "r",
              "--quote", GOOD["quotes"][0], "--quote", GOOD["quotes"][1])[1]
    assert out["treasury_page"] == 2, out
    tables = json.dumps(run(env, "report-tables", "ACM")[1], ensure_ascii=False)
    assert "(PDF, p. 1, y la autocartera en la p. 2; " in tables
    entry = {**out, "pdf_path": str(pdf)}
    assert cited_pages(entry) == [1, 2]
    text = page_source_text(pdf, entry)
    assert "[PDF p. 1]" in text and "[PDF p. 2]" in text and "Treasury shares held" in text


def test_the_run_of_an_ordinary_company_says_nothing_of_a_removed_count(world, tmp_path):
    env, pdf = world
    run(env, "share-count", "remove", str(record(env, pdf)[1]["id"]))
    path = tmp_path / "run.json"
    assert run(env, "report-tables", "ACM", "--run", str(path))[0] == 0
    assert "removed_share_counts" not in json.loads(path.read_text(encoding="utf-8"))
