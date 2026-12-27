"""The check of a candidate bank through the real command: what the records and the tags answer reaches it."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from bank_support import YEARS, lines, tagged
from esef_support import LEI
from metric_support import facts_of
from pdf_support import Page, make_pdf
from test_kind_cli import run

from valor import printed
from valor.chart import load_chart, load_ifrs
from valor.model import Source
from valor.realestate import Kind
from valor.store import Company, Store

COMPANY = f"lei:{LEI}"
LOANS = {2024: "77,060,329", 2025: "80,675,874"}


def candidate(tmp_path, *, insurance=1_000, kind="bank", loans=LOANS):
    """A stored candidate bank: its accounts, its tags and its loans recorded as of ``kind``."""
    facts = [replace(f, company_id=COMPANY, source=Source.ESEF_XBRL) for f in facts_of(lines(), years=YEARS)]
    candidacy = Kind("general", None, {"kind": "bank"}, {}, None).as_dict()
    detail = {"chart_version": load_chart().version, "mapping_version": load_ifrs()[1].version,
              "source": Source.ESEF_XBRL.value, "kind": candidacy,
              "bank": tagged(InsuranceContractsThatAreLiabilities=(None, None, insurance))}
    rows = tuple((f"Loans to customers net of bonds in {y}", figure, None) for y, figure in loans.items())
    pdf = make_pdf(tmp_path / "accounts.pdf", [Page(
        title="Accounts", years=None, note="Invented.",
        rows=(*rows, ("The accounts of the year were drawn up by the board and audited", None, None)))])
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
                qualifiers={"perimeter": "group"} if kind == "bank" else {})
    finally:
        store.close()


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
