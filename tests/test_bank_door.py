"""The check of a candidate bank through the real command: what the records and the tags answer reaches it."""

from __future__ import annotations

import json
import re
from dataclasses import replace
from datetime import date

import pytest
from bank_support import YEARS, lines, tagged
from esef_support import LEI
from metric_support import facts_of
from pdf_support import Page, make_pdf
from test_kind_cli import run

from valor import cli, kinds, printed, report
from valor.chart import load_chart, load_ifrs
from valor.model import Source
from valor.realestate import Choice, Kind, resolve
from valor.store import Company, Store

COMPANY = f"lei:{LEI}"
LOANS = {2024: "77,060,329", 2025: "80,675,874"}


LINE_HOLDS = "The line is the lending to customers, without debt securities."


def candidate(tmp_path, *, insurance=1_000, kind="bank", loans=LOANS, by_hand=False, small_insurance=None):
    """A stored candidate bank: its accounts, its tags and its loans recorded as of ``kind``."""
    facts = [replace(f, company_id=COMPANY, source=Source.ESEF_XBRL) for f in facts_of(lines(), years=YEARS)]
    answer = {"reason": "p. 3", "at": "2026-12-20"} if by_hand else None
    candidacy = Kind("general", None, {"kind": "bank"}, {}, answer).as_dict()
    detail = {"chart_version": load_chart().version, "mapping_version": load_ifrs()[1].version,
              "source": Source.ESEF_XBRL.value, "kind": candidacy,
              "bank": tagged(InsuranceContractsThatAreLiabilities=(None, None, insurance))}
    rows = tuple((f"Loans to customers net of bonds in {y}", figure, None) for y, figure in loans.items())
    pdf = make_pdf(tmp_path / "accounts.pdf", [Page(
        title="Accounts", years=None, note="Invented.",
        rows=(*rows, (LINE_HOLDS, None, None),
              ("The accounts of the year were drawn up by the board and audited", None, None)))])
    store = Store(tmp_path / "valor.sqlite")
    try:
        store.upsert_company(Company(company_id=COMPANY, name="Banco", ticker="BCO", currency="EUR",
                                     accounting_standard="ifrs-full", detail=detail))
        store.replace_facts(COMPANY, Source.ESEF_XBRL, facts)
        for year, figure in loans.items():
            printed.add_printed_measure(
                store, company_id=COMPANY, measure="customer_loans", fiscal_year=year, pdf=pdf,
                quotes=[f"Loans to customers net of bonds in {year} {figure}"], reason="the balance sheet",
                facts=facts, today=date(2026, 12, 27), reporting_currency="EUR",
                value=figure.replace(",", ""), scale="thousands", page=1, kind=kind,
                qualifiers={"perimeter": "group"} if kind == "bank" else {},
                definition=LINE_HOLDS, definition_page=1)
        if small_insurance is not None:
            add_insurance(store, tmp_path, small_insurance)
    finally:
        store.close()


def add_insurance(store, tmp_path, figure):
    name = f"insurance-{figure.replace(',', '')}.pdf"
    pdf = make_pdf(tmp_path / name, [Page(title="Accounts", years=None, note="Invented.", rows=(
        ("Insurance contract liabilities in 2025", figure, None),
        ("The accounts of the year were drawn up by the board and audited", None, None)))])
    printed.add_printed_measure(
        store, company_id=COMPANY, measure="insurance_liabilities", fiscal_year=2025, pdf=pdf,
        quotes=[f"Insurance contract liabilities in 2025 {figure}"], reason="the balance sheet",
        facts=store.facts(COMPANY), today=date(2026, 12, 27), reporting_currency="EUR",
        value=figure.replace(",", ""), scale="thousands", page=1, kind="bank",
        qualifiers={"perimeter": "group"})


def test_a_good_bank_is_answered(capsys, tmp_path):
    candidate(tmp_path)
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert code == 0, out


@pytest.mark.parametrize(("insurance", "error"), [(10_000_000, "kind_not_ready"),
                                                  (26_000_000, "bank_with_insurer")])
def test_an_insurer_by_its_tag_is_refused(capsys, tmp_path, insurance, error):
    candidate(tmp_path, insurance=insurance)
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, error), out


def test_a_record_without_its_perimeter_does_not_answer(capsys, tmp_path):
    candidate(tmp_path)
    store = Store(tmp_path / "valor.sqlite")
    with store.conn:  # a record made before the qualifier was asked: the command takes none such today
        store.conn.execute("UPDATE printed_measure SET qualifiers = NULL")
    store.close()
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "bank_check_pending"), out
    assert "perímetro" in out["message"], out


def test_a_bank_with_nothing_recorded_is_pending(capsys, tmp_path):
    candidate(tmp_path, loans={})
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "bank_check_pending"), out
    assert "préstamos a clientes netos y sin bonos de 2025" in out["message"], out


# ---- what a person looked at, through the command ----------

WORDS = "leídas las dos cifras en la página 12 del informe"


def pending_ids(capsys, tmp_path):
    _, out = run(capsys, tmp_path, "metrics", COMPANY)
    return re.findall(r"\[([0-9a-f]{8})\]", out.get("message", ""))


def looked_at(capsys, tmp_path, monkeypatch, words=WORDS, ids=None):
    """``fetch --checked`` of the stored candidate; the download itself is not the matter here."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setattr(cli, "fetch_esef", lambda *a, **k: Fetched())
    monkeypatch.setattr(cli, "_no_pdf_company", lambda *a: None)
    monkeypatch.setattr(cli.GleifClient, "record", lambda *a: None)
    ids = pending_ids(capsys, tmp_path) if ids is None else ids
    lift = ["--lift", ",".join(ids)] if ids else []
    return run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 3",
               "--checked", words, *lift)


class Fetched:
    company_id = COMPANY

    def as_dict(self):
        return {"company_id": COMPANY}


def kind_stored(tmp_path):
    store = Store(tmp_path / "valor.sqlite")
    try:
        return store.company(COMPANY).detail["kind"]["set_by_hand"]
    finally:
        store.close()


SMALL = {2024: "77,060", 2025: "80,675"}  # loans a thousand times too small: the check asks for a look


def test_a_look_is_stored_with_its_date_and_says_what_it_lifts(capsys, tmp_path, monkeypatch):
    candidate(tmp_path, loans=SMALL, by_hand=True)
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "bank_check_pending") and "--checked" in out["message"], out
    code, out = looked_at(capsys, tmp_path, monkeypatch)
    assert code == 0 and out["looked_at"], out
    (entry,) = kind_stored(tmp_path)["looked_at"]
    assert entry["reason"] == WORDS and entry["at"]
    assert {i["limit"] for i in entry["items"]} == {"loans_scale"}
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "kind_not_ready"), out  # looked at, and still few loans


@pytest.mark.parametrize("words", ["", "   ", "visto", "visto y está bien"])
def test_a_look_with_no_words_is_refused(capsys, tmp_path, monkeypatch, words):
    candidate(tmp_path, loans=SMALL, by_hand=True)
    code, out = looked_at(capsys, tmp_path, monkeypatch, words)
    assert (code, out["error"]) == (1, "usage"), out
    assert "looked_at" not in kind_stored(tmp_path)


def test_a_look_goes_with_the_bank_only(capsys, tmp_path):
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "general", "--kind-reason", "p. 3",
                    "--checked", WORDS, "--lift", "0123abcd")
    assert (code, out["error"]) == (1, "usage") and "--kind bank" in out["message"], out


ENTRY = {"reason": "leído en la | página 12", "at": "2026-12-27",
         "items": [{"limit": "loans_scale", "year": 2025, "figures": {}, "what": "los préstamos de 2025"}]}


def test_the_report_says_what_was_looked_at():
    kind = Kind("bank", None, None, {}, {"reason": "p. 3", "at": "2026-12-27", "looked_at": [ENTRY]})
    ((_, said),) = report._kind_rows(kind)
    assert "comprobado a mano: leído en la" in said and "2026-12-27: los préstamos de 2025" in said, said
    assert "|" not in said.replace("\\|", "")


def test_the_answer_of_the_kind_given_again_keeps_what_was_looked_at():
    found = Kind("general", None, None, {}, None)
    before = Kind("general", None, {"kind": "bank"}, {},
                  {"reason": "p. 3", "at": "2026-12-20", "looked_at": [ENTRY]})
    for choice in (None, Choice("bank", None, "p. 4")):
        assert resolve(found, choice, before, "2026-12-27").set_by_hand["looked_at"] == [ENTRY]


def test_a_bank_looked_at_is_answered_until_the_figure_changes(capsys, tmp_path, monkeypatch):
    candidate(tmp_path, insurance=None, by_hand=True, small_insurance="100,000")
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "bank_check_pending") and "seguros" in out["message"], out
    code, out = looked_at(capsys, tmp_path, monkeypatch)
    assert code == 0, out
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert code == 0, out
    code, out = run(capsys, tmp_path, "report-tables", COMPANY)
    assert code == 0, out
    assert f"comprobado a mano: {WORDS}" in json.dumps(out, ensure_ascii=False), out
    store = Store(tmp_path / "valor.sqlite")
    try:
        (held,) = [r for r in printed.printed_measures_for(store, COMPANY)
                   if r.measure == "insurance_liabilities"]
        printed.remove_printed_measure(store, COMPANY, held.id)
        add_insurance(store, tmp_path, "90,000")
    finally:
        store.close()
    code, out = run(capsys, tmp_path, "metrics", COMPANY)
    assert (code, out["error"]) == (1, "bank_check_pending"), out


def test_a_look_lifts_only_the_ids_it_names(capsys, tmp_path, monkeypatch):
    candidate(tmp_path, loans=SMALL, by_hand=True)
    ids = pending_ids(capsys, tmp_path)
    assert len(ids) == 2, ids
    code, out = looked_at(capsys, tmp_path, monkeypatch, ids=ids[:1])
    assert code == 0 and len(out["looked_at"]) == 1, out
    assert pending_ids(capsys, tmp_path) == ids[1:]


def test_lift_given_twice_takes_both(capsys, tmp_path, monkeypatch):
    candidate(tmp_path, loans=SMALL, by_hand=True)
    first, second = pending_ids(capsys, tmp_path)
    looked_at(capsys, tmp_path, monkeypatch, ids=[])
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 3",
                    "--checked", WORDS, "--lift", first, "--lift", second)
    assert code == 0 and len(out["looked_at"]) == 2, out


@pytest.mark.parametrize("ids", [[], ["00000000"]], ids=["none", "unknown"])
def test_a_look_with_no_id_of_what_is_asked_is_refused(capsys, tmp_path, monkeypatch, ids):
    candidate(tmp_path, loans=SMALL, by_hand=True)
    pending = pending_ids(capsys, tmp_path)
    code, out = looked_at(capsys, tmp_path, monkeypatch, ids=ids)
    assert (code, out["error"]) == (1, "usage") and all(i in out["message"] or not ids for i in pending), out
    assert "looked_at" not in kind_stored(tmp_path)


def test_the_report_does_not_say_looked_at_of_a_figure_that_changed(capsys, tmp_path, monkeypatch):
    candidate(tmp_path, insurance=None, by_hand=True, small_insurance="100,000")
    code, out = looked_at(capsys, tmp_path, monkeypatch)
    assert code == 0 and out["looked_at"], out
    store = Store(tmp_path / "valor.sqlite")
    try:
        (held,) = [r for r in printed.printed_measures_for(store, COMPANY)
                   if r.measure == "insurance_liabilities"]
        printed.remove_printed_measure(store, COMPANY, held.id)
        add_insurance(store, tmp_path, "200,000")
    finally:
        store.close()
    code, out = run(capsys, tmp_path, "report-tables", COMPANY)
    assert code == 0, out
    assert "comprobado a mano" not in json.dumps(out, ensure_ascii=False), out


def test_the_question_of_the_loans_says_how_to_answer_it(capsys, tmp_path):
    candidate(tmp_path, by_hand=True)
    store = Store(tmp_path / "valor.sqlite")
    try:
        records = [r for r in printed.printed_measures_for(store, COMPANY) if r.measure == "customer_loans"]
        with store.conn:
            store.conn.execute("UPDATE printed_measure SET definition = NULL, definition_page = NULL")
    finally:
        store.close()
    _, out = run(capsys, tmp_path, "metrics", COMPANY)
    for r in records:
        assert f"`valor printed-measure {COMPANY} remove {r.id}`" in out["message"], out
    assert f"`valor printed-measure {COMPANY} --measure customer_loans --fiscal-year 2025" in out["message"]
