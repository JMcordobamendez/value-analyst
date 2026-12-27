"""The six figures banks and insurers share: how each is recorded and grouped."""

from __future__ import annotations

import json
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from esef_support import LEI
from metric_support import facts_of
from pdf_support import NOTE, Page, make_pdf
from test_kind_cli import run
from test_realestate import property_company

from valor import cli, printed, reasons
from valor.calc import Grid
from valor.store import Company, Store

SHARED = ["insurance_liabilities", "hybrid_capital", "hybrid_coupon", "shares_outstanding", "dividends_paid",
          "share_repurchases"]
ISSUED = "Acciones emitidas al cierre 901.549 miles"
HELD = "Acciones en autocartera al cierre (2.310) miles"
ROOT = Path(__file__).resolve().parents[1]
PAID = "Dividendos pagados a las acciones ordinarias 300 millones"
NONE = "No hay recompras de acciones en el ejercicio 2025"


@pytest.mark.parametrize(("kind", "groups"), [
    ("bank", ["check_result"] * 6),
    ("insurer", ["underwriting", "capital", "capital", "capital", "capital", "capital"]),
    ("general", ["value", "value", "result", "value", "result", "result"])])
def test_each_shared_figure_is_asked_in_the_group_of_the_kind(kind, groups):
    assert [printed.group_of(printed.catalogue()[m], kind) for m in SHARED] == groups


def test_the_units_and_what_each_accepts():
    found = {m: printed.catalogue()[m] for m in SHARED}
    assert [d.unit for d in found.values()] == ["money", "money", "money", "shares", "money", "money"]
    assert [m for m, d in found.items() if d.absent] == [
        "insurance_liabilities", "hybrid_capital", "hybrid_coupon", "share_repurchases"]
    assert found["shares_outstanding"].places == ("treasury",) and found["dividends_paid"].zero
    assert found["hybrid_coupon"].effect and not found["share_repurchases"].effect


@pytest.fixture
def add(tmp_path):
    rows = tuple((line, None, None) for line in (ISSUED, HELD, PAID, NONE))
    pdf = make_pdf(tmp_path / "informe.pdf", [Page(title="Cifras", years=None, note=NOTE, rows=rows)])
    store = Store(tmp_path / "valor.sqlite")
    store.upsert_company(Company("lei:X", "Ejemplo", currency="EUR"))
    facts = facts_of({"dividends_paid": [-280_000_000]}, years=[2025])

    def run(measure, *quotes, **given):
        return printed.add_printed_measure(
            store, company_id="lei:X", measure=measure, fiscal_year=2025, pdf=pdf, quotes=quotes,
            reason="read on the page", facts=facts, today=date(2026, 12, 27), reporting_currency="EUR",
            kind="insurer", **given)

    run.facts = facts
    yield run
    store.close()


def test_the_shares_outstanding_are_those_issued_less_the_treasury_ones(add):
    made = add("shares_outstanding", ISSUED, HELD,
               parts=["901549@1:thousands", "2310@1:thousands/treasury"])
    assert made.value == Decimal(899_239_000)


def test_dividends_that_differ_from_the_tag_are_said(add):
    made = add("dividends_paid", PAID, value="300", scale="millions", page=1)
    g = Grid(add.facts)
    code = "dividends_paid_differ_from_tag:300000000:280000000:EUR"
    assert printed.cross_checks(made.as_entry(), g) == [code]
    said = "el dividendo copiado del informe (300,0 M EUR) no coincide con el de las cuentas electrónicas"
    assert reasons.cell_sentence(code) == f"{said} (280,0 M EUR)"
    assert printed.cross_checks({**made.as_entry(), "value": "281000000"}, g) == []


def test_no_repurchase_is_recorded_as_absent(add):
    made = add("share_repurchases", NONE, absent=True, page=1)
    assert (made.value, made.effect) == (None, "absent")


def test_the_record_the_auditors_read_is_in_the_group_of_the_companys_kind(add):
    made = add("share_repurchases", NONE, absent=True, page=1)
    assert cli._measure_judgement(made, "bank")["group"] == "check_result"
    assert cli._measure_judgement(made, "insurer")["group"] == "capital"


def test_the_guide_says_what_each_kind_must_say_of_the_perimeter(add, tmp_path):
    """Only a bank says it, and of these six only the group's figure is recorded."""
    guide = (ROOT / "plugin/skills/value-analyst/references/printed-measures.md").read_text(encoding="utf-8")
    section = " ".join(guide.split("## Shared by banks and insurers")[1].split("\n## ")[0].split())
    assert "For a bank, each of the six needs `--perimeter group`" in section
    assert "For an insurer, none of the six takes `--perimeter`" in section
    for measure in SHARED:
        definition = printed.catalogue()[measure]
        assert printed._qualified(definition, "bank", {"perimeter": "group"}) == {"perimeter": "group"}
        for kind, given, code in (("bank", {}, "printed_measure_no_qualifier"),
                                  ("bank", {"perimeter": "solo"}, "perimeter_not_group"),
                                  ("insurer", {"perimeter": "group"}, "usage")):
            with pytest.raises(printed.PrintedMeasureError) as refused:
                printed._qualified(definition, kind, given)
            assert refused.value.code == code


@pytest.mark.parametrize(("kind", "options", "group"), [
    ("bank", ("--perimeter", "group"), "check_result"), ("insurer", (), "capital")])
def test_the_run_of_report_tables_files_a_record_under_the_group_of_the_kind(
        capsys, tmp_path, kind, options, group):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    store = Store(tmp_path / "valor.sqlite")
    try:  # as a company its plan will accept: no command names one yet
        company = store.company(f"lei:{LEI}")
        said = {"kind": kind, "also": None, "candidate": None, "evidence": {}, "set_by_hand": None}
        store.upsert_company(replace(company, detail={**company.detail, "kind": said}))
    finally:
        store.close()
    pdf = make_pdf(tmp_path / "informe.pdf",
                   [Page(title="Cifras", years=None, note=NOTE, rows=((NONE, None, None),))])
    code, out = run(capsys, tmp_path, "printed-measure", LEI, "--measure", "share_repurchases",
                    "--fiscal-year", "2025", "--absent", "--page", "1", "--quote", NONE, "--pdf", str(pdf),
                    "--reason", "read on the page", *options)
    assert code == 0, out
    path = tmp_path / "run.json"
    code, out = run(capsys, tmp_path, "report-tables", LEI, "--run", str(path))
    assert code == 0, out
    judged = json.loads(path.read_text(encoding="utf-8"))["judgements"]["printed_measures"]
    assert [(j["measure"], j["group"]) for j in judged] == [("share_repurchases", group)]


def test_an_untagged_dividend_is_no_zero_and_gets_no_notice(add):
    made = add("dividends_paid", PAID, value="300", scale="millions", page=1)
    assert printed.cross_checks(made.as_entry(), Grid(facts_of({"revenue": [1]}, years=[2025]))) == []
