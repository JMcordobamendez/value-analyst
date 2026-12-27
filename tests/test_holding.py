"""A balance sheet that is mostly stakes gives a candidate ``holding``, never a kind (spec of the sum of the
parts, A); until phase 2 the answer ``holding`` is ``kind_not_ready``."""

import json
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, fact, year
from test_realestate import detail, f, fetch, property_company

from valor import realestate, stakes
from valor.cli import main
from valor.realestate import KindError

END = year(2025)[1]
FVTPL = "ifrs-full:NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss"
MANDATORY = "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue"
OCI = ("ifrs-full:FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOther"
       "ComprehensiveIncome")
ASSOCIATES = "ifrs-full:InvestmentAccountedForUsingEquityMethod"


def company(tmp_path, owned=0, name="cache", **stakes):
    """1000 million of assets; ``stakes``: concept -> per cent of them."""
    concepts = {"fvtpl": FVTPL, "mandatory": MANDATORY, "oci": OCI, "associates": ASSOCIATES}
    extra = [fact(concepts[k], v * 10**7, END) for k, v in stakes.items()]
    return property_company(tmp_path, owned=owned, inventories=0, extra=extra, name=name)


def test_mostly_stakes_is_a_candidate_holding_and_not_a_kind(tmp_path):
    store, report = fetch(company(tmp_path, fvtpl=60), tmp_path)
    kind = detail(store)["kind"]
    assert (kind["kind"], kind["candidate"]) == ("general", {"kind": "holding"})
    assert kind["evidence"]["stakes"] == "0.6000"
    assert "real_estate" not in detail(store)
    assert any("participaciones son el 60,0 %" in n for n in report.notes)


def test_the_sum_takes_the_larger_of_the_two_fair_value_tags_once(tmp_path):
    store, _ = fetch(company(tmp_path, associates=20, oci=10, fvtpl=25, mandatory=15), tmp_path)
    assert detail(store)["kind"]["evidence"]["stakes"] == "0.5500"


def test_the_two_fair_value_tags_are_not_added_together(tmp_path):
    store, _ = fetch(company(tmp_path, fvtpl=30, mandatory=30), tmp_path)
    assert "kind" not in detail(store)


def test_below_half_nothing_new_is_stored(tmp_path):
    store, report = fetch(company(tmp_path, fvtpl=45), tmp_path)
    assert "kind" not in detail(store) and "kind" not in report.as_dict()


def test_a_property_company_with_stakes_stays_one(tmp_path):
    store, _ = fetch(company(tmp_path, owned=60, fvtpl=40, associates=20), tmp_path)
    kind = detail(store)["kind"]
    assert kind["kind"] == "property_owner" and "stakes" not in kind["evidence"]


def test_a_holding_candidate_that_goes_away_unanswered_is_said_with_its_share(tmp_path):
    store, _ = fetch(company(tmp_path, fvtpl=60), tmp_path)
    _, report = fetch(company(tmp_path, fvtpl=45, name="next"), tmp_path, store)
    (change,) = [n for n in report.notes if n.startswith("El tipo de empresa")]
    assert "antes sin decidir (participaciones 60,0 % del activo)" in change and "ahora general" in change


def test_the_balance_lines_no_chart_line_holds_are_kept(tmp_path):
    extra = [fact("ifrs-full:InvestmentProperty", 49 * 10**6, END),
             fact("ifrs-full:NoncurrentFinancialAssets", 220 * 10**6, END), fact(OCI, 172 * 10**6, END)]
    store, _ = fetch(property_company(tmp_path, owned=0, inventories=0, extra=extra), tmp_path)
    held = detail(store)["balance_signs"]["2025"]
    assert held["ifrs-full:NoncurrentFinancialAssets"] == "220000000" and held[OCI] == "172000000"


def test_the_balance_signs_are_the_close_of_each_year_in_the_currency_of_the_report():
    property_ = "ifrs-full:InvestmentProperty"
    facts = [f(property_, "900"), f(property_, "100", end=date(2025, 6, 30)),
             f(property_, "800", end=date(2024, 12, 31)), f(OCI, "7", unit="USD"),
             f(FVTPL, "0"), f(MANDATORY, "5", start=date(2025, 1, 1)), f("ifrs-full:Assets", "10000")]
    for given in (facts, facts[::-1]):
        assert stakes.balance_signs(given, "EUR") == {"2024": {property_: "800"}, "2025": {property_: "900"}}


@pytest.mark.parametrize(("signs", "held"), [
    ({"ifrs-full:NoncurrentFinancialAssets": "220", OCI: "172", FVTPL: "10"}, Decimal(220)),
    ({"ifrs-full:NoncurrentFinancialAssets": "100", OCI: "172"}, Decimal(172)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "5", OCI: "172"}, Decimal(177)),
    ({OCI: "172", FVTPL: "10", MANDATORY: "8"}, Decimal(182)),
    ({"ifrs-full:InvestmentProperty": "49"}, None),
    ({}, None)])
def test_the_financial_line_counts_nothing_twice(signs, held):
    assert stakes.financial_line(signs) == held


@pytest.mark.parametrize(("args", "code"), [
    (("holding", None, "it holds listed stakes"), "kind_not_ready"),
    (("holding", "developer", "r"), "kind_refused"),
    (("holding", None, None), "usage")])
def test_the_answer_holding_waits_for_phase_2(args, code):
    with pytest.raises(KindError) as caught:
        realestate.choose(*args)
    assert caught.value.code == code


def run(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    return code, json.loads(capsys.readouterr().out)


def test_report_tables_waits_for_the_answer_and_general_says_the_share(capsys, tmp_path):
    company(tmp_path, fvtpl=60)  # its register goes into <tmp_path>/cache
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert run(capsys, tmp_path, "report-tables", LEI)[1]["error"] == "kind_undecided"
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "holding", "--kind-reason", "stakes")
    assert (code, out["error"]) == (1, "kind_not_ready")
    assert run(capsys, tmp_path, "report-tables", LEI)[1]["error"] == "kind_undecided"  # nothing stored
    assert run(capsys, tmp_path, "fetch", LEI, "--kind", "general", "--kind-reason",
               "the stakes serve its business")[0] == 0
    code, out = run(capsys, tmp_path, "report-tables", LEI)
    assert code == 0, out
    identity = out["tables"]["identity"]
    assert "participaciones son, o pueden ser, el 60,0 %" in identity
    assert "the stakes serve its business" in identity
