import io
import json
from contextlib import redirect_stdout
from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from pdf_support import make_pdf
from test_owncash import GOOD, LEI, PAGE, facts

import valor.quote as market
from valor.cli import READ_ONLY_COMMANDS, _with_count_pdfs, build_context, main
from valor.config import load_config
from valor.model import Source
from valor.runfile import judgements_of, sha256_file
from valor.store import Company, Document, Store


@pytest.fixture
def world(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value}))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 11, 19, 10, 0, tzinfo=UTC))
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, make_pdf(tmp_path / "annual.pdf", [PAGE])


def run(env, *argv):
    out = io.StringIO()
    with redirect_stdout(out):
        code = main(list(argv), env=env)
    return code, json.loads(out.getvalue())


def record(env, pdf, **changes):
    g = GOOD | changes
    argv = ["own-cash", "ACM", "--fiscal-year", str(g["fiscal_year"]), "--amount", g["amount"],
            "--scale", g["scale"], "--pdf", str(pdf), "--page", str(g["page"]), "--reason", g["reason"]]
    for quote in g["quotes"]:
        argv += ["--quote", quote]
    return run(env, *argv)


def test_own_cash_records_the_figure_and_says_how_to_undo_it(world):
    env, pdf = world
    code, out = record(env, pdf)
    assert code == 0, out
    assert out["amount"] == "548000000" and out["fiscal_year"] == 2026
    assert out["cross_check"]["exceeds_liquid"] is False
    assert f"valor own-cash ACM remove {out['id']}" in out["next"]
    assert "next `valor metrics` or `valor report-tables`" in out["next"]


@pytest.mark.parametrize(("changes", "code"), [
    ({"quotes": ["Own cash excluding restricted cash for clients 549"]}, "own_cash_quote_not_on_page"),
    ({"quotes": ["Cash held at the registrar and agents 1,548"]}, "own_cash_amount_not_quoted"),
    ({"fiscal_year": 2020}, "own_cash_year_not_stored"),
    ({"scale": "lakhs"}, "usage"),
    ({"amount": "5,48"}, "usage"),
])
def test_own_cash_errors_are_the_codes_of_the_module_and_leave_the_store_untouched(world, changes, code):
    env, pdf = world
    assert record(env, pdf, **changes)[1]["error"] == code
    assert run(env, "gaps", "ACM")[1]["own_cash"] == []


def test_a_company_without_client_funds_is_refused(tmp_path, monkeypatch):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Acme N.V.", ticker="ACM", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value}))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts(client_funds_assets=None))
    s.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert record(env, make_pdf(tmp_path / "a.pdf", [PAGE]))[1]["error"] == "own_cash_no_client_funds"


def test_missing_options_are_a_usage_error_that_prints_the_form(world):
    env, _ = world
    code, out = run(env, "own-cash", "ACM", "--fiscal-year", "2026")
    assert code == 1 and out["error"] == "usage"
    assert "valor own-cash <company> --fiscal-year" in out["message"]


def test_remove_needs_the_id_of_that_company_and_a_number(world):
    env, pdf = world
    ident = record(env, pdf)[1]["id"]
    assert run(env, "own-cash", "ACM", "remove", "x")[1]["error"] == "usage"
    assert run(env, "own-cash", "ACM", "remove", str(ident + 5))[1]["error"] == "own_cash_not_found"
    code, out = run(env, "own-cash", "ACM", "remove", str(ident))
    assert code == 0 and out["removed_at"] and "no longer uses it" in out["next"]
    assert run(env, "own-cash", "ACM", "remove", str(ident))[1]["error"] == "own_cash_not_found"
    assert record(env, pdf)[0] == 0  # the year is free again


def test_gaps_lists_every_own_cash_with_its_removal(world):
    env, pdf = world
    first = record(env, pdf)[1]["id"]
    run(env, "own-cash", "ACM", "remove", str(first))
    second = record(env, pdf)[1]["id"]
    listed = run(env, "gaps", "ACM")[1]["own_cash"]
    assert [(e["id"], e["removed_at"] is None) for e in listed] == [(first, False), (second, True)]


def test_the_pdf_is_stored_with_its_address_when_one_is_given(world):
    env, pdf = world
    out = run(
        env, "own-cash", "ACM", "--fiscal-year", "2026", "--amount", "548", "--scale", "millions", "--pdf",
        str(pdf), "--page", "1", "--quote", GOOD["quotes"][0], "--reason", GOOD["reason"], "--url",
        "https://example.com/r.pdf", "--published", "2026-10-29")[1]
    assert out["document"] == "stored"


def test_published_without_url_is_a_usage_error(world):
    env, pdf = world
    code, out = run(env, "own-cash", "ACM", "--fiscal-year", "2026", "--amount", "548", "--scale", "millions",
                    "--pdf", str(pdf), "--page", "1", "--quote", GOOD["quotes"][0], "--reason", "r",
                    "--published", "2026-10-29")
    assert code == 1 and out["error"] == "usage"


def test_own_cash_is_not_a_read_command():
    assert "own-cash" not in READ_ONLY_COMMANDS


URL = "https://example.com/r.pdf"
FORM = "valor own-cash <company> --fiscal-year"


def with_url(env, pdf, *extra, **changes):
    g = GOOD | changes
    argv = ["own-cash", "ACM", "--fiscal-year", str(g["fiscal_year"]), "--amount", g["amount"],
            "--scale", g["scale"], "--pdf", str(pdf), "--page", str(g["page"]), "--reason", g["reason"],
            "--url", URL, "--published", "2026-10-29", *extra]
    for quote in g["quotes"]:
        argv += ["--quote", quote]
    return run(env, *argv)


def documents(env, company=LEI):
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    try:
        return s.documents(company)
    finally:
        s.close()


def stored_before(env, pdf, *, company=LEI, **changes):
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    if company != LEI:
        s.upsert_company(Company(company_id=company, name="Other N.V.", ticker="OTH", currency="EUR"))
    digest = sha256_file(pdf)
    base = {"url": f"pdf:{digest}", "company_id": company, "kind": "pdf_report", "raw_path": "raw",
            "text_path": "text", "sha256": digest, "fetched_on": "2026-01-01", "accession": digest,
            "filed": "2026-10-29", "detail": {"url": URL}}
    s.upsert_document(Document(**(base | changes)))
    s.close()


def no_own_cash(env):
    return run(env, "gaps", "ACM")[1]["own_cash"] == []


def test_a_pdf_stored_for_another_company_is_refused_and_nothing_is_recorded(world):
    env, pdf = world
    stored_before(env, pdf, company="lei:OTHER")
    code, out = with_url(env, pdf)
    assert code != 0 and out["error"] == "own_cash_pdf_of_another_company"
    assert no_own_cash(env) and documents(env) == []


def test_a_pdf_stored_for_the_linked_company_is_kept_and_said_so(world):
    env, pdf = world
    stored_before(env, pdf, company="lei:OTHER")
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    me = s.company(LEI)
    link = {"primary": "esef_xbrl", "cross_check": {"company_id": "lei:OTHER"}}
    s.upsert_company(replace(me, detail={**me.detail, "sources": link}))
    s.close()
    code, out = with_url(env, pdf)
    assert code == 0, out
    assert out["document"] == "already stored"


def test_a_stored_document_of_the_company_is_kept_and_said_so(world):
    env, pdf = world
    stored_before(env, pdf)
    code, out = with_url(env, pdf)
    assert code == 0, out
    assert out["document"] == "already stored"


def test_a_refused_command_with_a_url_leaves_no_row_no_document_and_no_file(world):
    env, pdf = world
    code, out = with_url(env, pdf, quotes=["Own cash excluding restricted cash for clients 549"])
    assert code != 0 and out["error"] == "own_cash_quote_not_on_page"
    assert no_own_cash(env) and documents(env) == []
    assert list((Path(env["VALOR_DATA_DIR"]) / "documents").rglob("*.*")) == []


def test_the_stored_file_lands_in_the_pdf_folder_of_the_documents(world):
    env, pdf = world
    assert with_url(env, pdf)[0] == 0
    [doc] = documents(env)
    folder = Path(env["VALOR_DATA_DIR"]) / "documents" / "pdf"
    assert Path(doc.raw_path) == folder / f"{sha256_file(pdf)}.pdf"


@pytest.mark.parametrize("argv", [
    ["own-cash", "ACM", "remove", "٣"],
    ["own-cash", "ACM", "remove", "1" * 19],
    ["own-cash", "ACM", "remove"],
    ["own-cash", "ACM", "remove", "1", "2"],
])
def test_a_malformed_remove_is_a_usage_error_and_removes_nothing(world, argv):
    env, pdf = world
    ident = record(env, pdf)[1]["id"]
    assert ident == 1
    code, out = run(env, *argv)
    assert code == 1 and out["error"] == "usage" and FORM in out["message"]
    [row] = run(env, "gaps", "ACM")[1]["own_cash"]
    assert row["removed_at"] is None


def test_a_stray_positional_in_the_add_form_is_a_usage_error_and_writes_nothing(world):
    env, pdf = world
    g = GOOD
    code, out = run(env, "own-cash", "ACM", "stray", "--fiscal-year", "2026", "--amount", g["amount"],
                    "--scale", g["scale"], "--pdf", str(pdf), "--page", "1", "--quote", g["quotes"][0],
                    "--reason", g["reason"])
    assert code == 1 and out["error"] == "usage" and FORM in out["message"]
    assert no_own_cash(env)


@pytest.mark.parametrize("missing", ["--fiscal-year", "--amount", "--scale", "--pdf", "--page", "--quote",
                                     "--reason"])
def test_each_missing_option_of_the_add_form_is_a_usage_error_with_the_form(world, missing):
    env, pdf = world
    g = GOOD
    options = {"--fiscal-year": "2026", "--amount": g["amount"], "--scale": g["scale"], "--pdf": str(pdf),
               "--page": "1", "--quote": g["quotes"][0], "--reason": g["reason"]}
    argv = ["own-cash", "ACM"]
    for name, value in options.items():
        if name != missing:
            argv += [name, value]
    code, out = run(env, *argv)
    assert code == 1 and out["error"] == "usage" and FORM in out["message"]
    assert no_own_cash(env)


def test_remove_refuses_the_id_of_another_company(world):
    env, pdf = world
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    s.upsert_company(Company(company_id="lei:OTHER", name="Other N.V.", ticker="OTH", currency="EUR"))
    s.close()
    ident = record(env, pdf)[1]["id"]
    assert run(env, "own-cash", "OTH", "remove", str(ident))[1]["error"] == "own_cash_not_found"
    [row] = run(env, "gaps", "ACM")[1]["own_cash"]
    assert row["removed_at"] is None


def test_a_company_without_ticker_gets_its_id_in_the_undo_hint(world):
    env, pdf = world
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    s.upsert_company(Company(company_id="lei:NOTICKER", name="No Ticker N.V.", currency="EUR",
                             detail={"source": Source.ESEF_XBRL.value}))
    s.replace_facts("lei:NOTICKER", Source.ESEF_XBRL,
                    [replace(f, company_id="lei:NOTICKER") for f in facts()])
    s.close()
    g = GOOD
    code, out = run(env, "own-cash", "lei:NOTICKER", "--fiscal-year", "2026", "--amount", g["amount"],
                    "--scale", g["scale"], "--pdf", str(pdf), "--page", "1", "--quote", g["quotes"][0],
                    "--reason", g["reason"])
    assert code == 0, out
    assert f"valor own-cash lei:NOTICKER remove {out['id']}" in out["next"]


@pytest.mark.parametrize("extra", [["--fiscal-year", "2020"], ["--amount", "5"], ["--scale", "lakhs"],
                                   ["--pdf", "x.pdf"], ["--page", "1"], ["--quote", "q"], ["--reason", "r"],
                                   ["--url", URL], ["--published", "2026-10-29"]])
def test_remove_with_any_option_of_the_add_form_is_a_usage_error_and_removes_nothing(world, extra):
    env, pdf = world
    ident = record(env, pdf)[1]["id"]
    code, out = run(env, "own-cash", "ACM", "remove", str(ident), *extra)
    assert code == 1 and out["error"] == "usage" and FORM in out["message"]
    [row] = run(env, "gaps", "ACM")[1]["own_cash"]
    assert row["removed_at"] is None


def make_analysable(env):
    """The test store has no chart and mapping versions (nothing fetched it): stamp the running ones."""
    ctx = build_context(load_config(env))
    try:
        company = ctx.store.company(LEI)
        detail = {**company.detail, "chart_version": ctx.chart.version,
                  "mapping_version": ctx.mapping_for(company).version}
        ctx.store.upsert_company(replace(company, detail=detail))
    finally:
        ctx.store.close()


def test_metrics_uses_the_own_cash_while_it_is_recorded_and_not_after_removing_it(world):
    env, pdf = world
    make_analysable(env)
    ident = record(env, pdf)[1]["id"]
    out = run(env, "metrics", "ACM", "--years", "1")[1]
    assert "net_debt_own_cash" in out["series"]["solidity"]
    cell = out["series"]["solidity"]["net_debt_own_cash"]["2026"]
    assert Decimal(cell["value"]) == Decimal("678000000") and cell["mark"] == "P½J"  # 137 + 1,089 - 548
    assert out["market"]["own_cash"]["fiscal_year"] == 2026
    assert run(env, "own-cash", "ACM", "remove", str(ident))[0] == 0
    again = run(env, "metrics", "ACM", "--years", "1")[1]
    assert "net_debt_own_cash" not in again["series"]["solidity"] and "own_cash" not in again["market"]


def test_report_tables_lists_the_own_cash_in_force_and_the_pdf_it_rests_on(world, tmp_path):
    env, pdf = world
    make_analysable(env)
    ident = record(env, pdf)[1]["id"]
    path = tmp_path / "notes" / "acme.json"
    assert run(env, "report-tables", "ACM", "--run", str(path))[0] == 0
    saved = json.loads(path.read_text(encoding="utf-8"))
    listed = judgements_of(saved)["own_cash"]
    assert len(listed) == 1
    (entry,) = listed
    assert entry["id"] == ident and entry["fiscal_year"] == 2026 and entry["amount"] == "548000000"
    assert entry["pdf_page"] == 1 and entry["quotes"] and entry["cross_check"]["exceeds_liquid"] is False
    digest = entry["pdf_sha256"]
    assert [d["id"] for d in saved["documents"]].count(digest) == 1
    assert run(env, "own-cash", "ACM", "remove", str(ident))[0] == 0
    assert run(env, "report-tables", "ACM", "--run", str(path))[0] == 0  # a removed one is no judgement
    assert judgements_of(json.loads(path.read_text(encoding="utf-8")))["own_cash"] == []


def test_a_pdf_cited_by_a_count_and_by_an_own_cash_is_listed_once():
    from types import SimpleNamespace

    same, other = SimpleNamespace(pdf_sha256="a" * 64), SimpleNamespace(pdf_sha256="b" * 64)
    listed = _with_count_pdfs([], [same, other, same])
    assert listed == [{"id": digest, "kind": "pdf_report", "url": f"pdf:{digest}", "filed": None,
                       "text_path": None, "text_sha256": None} for digest in ("a" * 64, "b" * 64)]


def test_the_help_of_the_amount_says_how_a_grouped_figure_is_quoted(capsys, monkeypatch):
    monkeypatch.setenv("COLUMNS", "1000")  # argparse would break «no-break» at its hyphen
    with pytest.raises(SystemExit):
        main(["own-cash", "--help"])
    said = " ".join(capsys.readouterr().out.split())
    assert "no-break space (U+00A0)" in said and "cannot be quoted" not in said
