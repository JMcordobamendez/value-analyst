import io
import json
from contextlib import redirect_stdout
from datetime import UTC, datetime

import pytest
from pdf_support import make_pdf
from test_owncash import GOOD, LEI, PAGE, facts

import valor.quote as market
from valor.cli import READ_ONLY_COMMANDS, main
from valor.model import Source
from valor.store import Company, Store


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
