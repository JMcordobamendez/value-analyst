"""A balance sheet that is mostly stakes gives a candidate ``holding``, never a kind (spec of the sum of the
parts, A); until phase 2 the answer ``holding`` is ``kind_not_ready``."""

import json
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, fact, year
from test_realestate import balance, detail, f, fetch, property_company

from valor import realestate, stakes
from valor.cli import main
from valor.realestate import Kind, KindError, kind_of
from valor.report import identity_tables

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


def test_exactly_half_in_stakes_is_asked_about():
    assert kind_of(balance(jv="5000")).candidate == {"kind": "holding"}


def test_the_share_of_the_stakes_is_cut_never_rounded_up():
    facts = [f("ifrs-full:Assets", "100000"), f(FVTPL, "59999")]
    assert kind_of(facts).evidence["stakes"] == "0.5999"


def test_the_tags_of_the_stakes_are_in_the_evidence():
    held = {ASSOCIATES: "2000", OCI: "1000", FVTPL: "2500", MANDATORY: "1500"}
    facts = [f("ifrs-full:Assets", "10000"), *(f(concept, value) for concept, value in held.items())]
    assert kind_of(facts).evidence["concepts"] == {"ifrs-full:Assets": "10000", **held}


def test_the_mandatory_tag_alone_still_asks_the_question(tmp_path):
    store, _ = fetch(company(tmp_path, fvtpl=10, mandatory=60), tmp_path)
    assert detail(store)["kind"]["evidence"]["stakes"] == "0.6000"


def test_a_mixed_property_candidate_is_not_turned_into_a_holding():
    found = kind_of(balance(owned="2000", jv="5500"))  # the joint ventures are development too
    assert (found.kind, found.candidate) == ("general", {"kind": "property_owner", "also": "developer"})
    assert "stakes" not in found.evidence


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


@pytest.mark.parametrize("owned", [30, 5])  # "general" said to the property question, or to none
def test_general_answered_to_another_question_does_not_answer_the_stakes(tmp_path, owned):
    store, _ = fetch(property_company(tmp_path, owned=owned), tmp_path, kind="general",
                     kind_reason="an old answer")
    fetcher = company(tmp_path, fvtpl=60, name="next")
    for _ in range(2):  # asked again, and still asked while nobody answers
        _, report = fetch(fetcher, tmp_path, store)
        kind = detail(store)["kind"]
        assert (kind["kind"], kind["candidate"]) == ("general", {"kind": "holding"})
        assert kind["set_by_hand"] is None
        assert any("participaciones son el 60,0 %" in n for n in report.notes)
        assert not [n for n in report.notes if "an old answer" in n]


def test_general_answered_to_the_stakes_is_kept(tmp_path):
    store, _ = fetch(company(tmp_path, fvtpl=60), tmp_path, kind="general", kind_reason="they serve it")
    fetcher = company(tmp_path, fvtpl=70, name="next")
    for _ in range(2):
        fetch(fetcher, tmp_path, store)
        kind = detail(store)["kind"]
        assert (kind["candidate"], kind["set_by_hand"]["reason"]) == (None, "they serve it")
        assert kind["evidence"]["stakes"] == "0.7000"


def test_another_kind_answered_by_hand_is_kept_when_the_stakes_grow(tmp_path):
    store, _ = fetch(property_company(tmp_path, owned=30), tmp_path, kind="property_owner", kind_reason="r")
    fetch(company(tmp_path, fvtpl=60, name="next"), tmp_path, store)
    kind = detail(store)["kind"]
    assert (kind["kind"], kind["candidate"], kind["set_by_hand"]["reason"]) == ("property_owner", None, "r")


def test_the_balance_lines_no_chart_line_holds_are_kept(tmp_path):
    extra = [fact("ifrs-full:InvestmentProperty", 10**6, date(2026, 2, 28)),  # after the close: no
             fact("ifrs-full:InvestmentProperty", 49 * 10**6, END),
             fact("ifrs-full:NoncurrentFinancialAssets", 220 * 10**6, END), fact(OCI, 172 * 10**6, END)]
    store, _ = fetch(property_company(tmp_path, owned=0, inventories=0, extra=extra), tmp_path)
    held = detail(store)["balance_signs"]["2025"]
    assert held["ifrs-full:NoncurrentFinancialAssets"] == "220000000" and held[OCI] == "172000000"
    assert held["ifrs-full:InvestmentProperty"] == "49000000"


def test_only_the_closes_of_the_reports_read_are_balance_signs():
    property_ = "ifrs-full:InvestmentProperty"
    closes = [date(2024, 4, 30), date(2024, 12, 31), date(2025, 12, 31)]
    facts = [f(property_, "900"), f(property_, "50", end=date(2026, 2, 28)),  # the same fiscal year, later
             f(OCI, "4", end=date(2025, 6, 30)),  # an interim is no close
             f(property_, "700", end=date(2024, 4, 30)), f(property_, "800", end=date(2024, 12, 31)),
             f(OCI, "7", unit="USD"), f(FVTPL, "0"), f(MANDATORY, "6"),
             f("ifrs-full:NoncurrentFinancialAssets", "5", start=date(2025, 1, 1)),
             f("ifrs-full:Assets", "10000")]
    for given in (facts, facts[::-1]):
        assert stakes.balance_signs(given, "EUR", closes) == {
            "2024": {property_: "800"}, "2025": {property_: "900", MANDATORY: "6"}}


def test_at_the_same_date_the_newest_report_gives_the_balance_sign():
    property_ = "ifrs-full:InvestmentProperty"
    older, newer = f(property_, "900", filed=date(2026, 3, 1)), f(property_, "950", filed=date(2027, 3, 1))
    for given in ([older, newer], [newer, older]):
        assert stakes.balance_signs(given, "EUR", [date(2025, 12, 31)]) == {"2025": {property_: "950"}}


@pytest.mark.parametrize(("signs", "held"), [
    ({"ifrs-full:NoncurrentFinancialAssets": "220", OCI: "172", FVTPL: "10"}, Decimal(220)),
    ({"ifrs-full:NoncurrentFinancialAssets": "100", OCI: "172"}, Decimal(172)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "5", OCI: "172"}, Decimal(177)),
    ({OCI: "172", FVTPL: "10", MANDATORY: "8"}, Decimal(182)),
    # "other" as large as the stakes of the note may hold them already
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "87400000", OCI: "5000000"}, Decimal(87400000)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "172", OCI: "172"}, Decimal(172)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "5"}, Decimal(5)),
    # the mandatory tag holds current assets, cash for the parts: never a financial line
    ({OCI: "172", MANDATORY: "300"}, Decimal(172)),
    ({FVTPL: "10", MANDATORY: "25"}, Decimal(10)),
    ({"ifrs-full:NoncurrentFinancialAssets": "100", MANDATORY: "300"}, Decimal(100)),
    ({MANDATORY: "8"}, None),
    ({"ifrs-full:InvestmentProperty": "49"}, None),
    ({}, None)])
def test_the_financial_line_counts_nothing_twice(signs, held):
    assert stakes.financial_line(signs) == held


# the ceiling of a part refuses only what surely does not fit, so it is generous where the line is prudent
@pytest.mark.parametrize(("signs", "most"), [
    ({"ifrs-full:NoncurrentFinancialAssets": "220", OCI: "172", FVTPL: "10"}, Decimal(220)),
    # the mandatory tag counts: the line leaves it out
    ({"ifrs-full:NoncurrentFinancialAssets": "100", MANDATORY: "300"}, Decimal(300)),
    ({"ifrs-full:NoncurrentFinancialAssets": "100", OCI: "172", MANDATORY: "8"}, Decimal(180)),
    # without the total, the whole of "other" is added, also when it is the larger
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "87400000", OCI: "5000000"}, Decimal(92400000)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "172", OCI: "172"}, Decimal(344)),
    ({"ifrs-full:OtherNoncurrentFinancialAssets": "5"}, Decimal(5)),
    ({OCI: "172", FVTPL: "10", MANDATORY: "8"}, Decimal(182)),
    ({FVTPL: "10", MANDATORY: "25"}, Decimal(25)),
    ({MANDATORY: "8"}, Decimal(8)),
    ({"ifrs-full:InvestmentProperty": "49"}, None),
    ({}, None)])
def test_the_financial_ceiling_is_the_most_the_tags_leave_room_for(signs, most):
    assert stakes.financial_ceiling(signs) == most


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


def test_the_note_of_a_majority_of_stakes_is_of_an_ordinary_company_alone():
    held = ({"stakes": "0.6000"}, {"reason": "they serve its business"})
    said = "participaciones son, o pueden ser"
    assert said in identity_tables({}, Kind("general", None, None, *held))["identity"]
    assert said not in identity_tables({}, Kind("property_owner", None, None, *held))["identity"]
