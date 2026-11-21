"""`valor share-count`: the write command that records an official count, and what metrics do with it."""

import io
import json
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_sharecount import GOOD, LEI, OWNERSHIP, _facts

import valor.quote as market
from valor.cli import READ_ONLY_COMMANDS, main
from valor.model import Source
from valor.store import Company, QuoteRow, Store


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value, "chart_version": "2026.3",
                                     "mapping_version": "2026.3", "cover_count": {"status": "not_available"},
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
    assert ("Acciones: recuento del informe anual del 2026-08-31 (PDF, p. 1; "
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
