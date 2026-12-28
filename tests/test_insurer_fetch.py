"""``valor fetch --kind insurer`` and its neighbours (spec of insurers, A), on an invented filing."""

from __future__ import annotations

import re
from datetime import date
from decimal import Decimal

import pytest
from esef_support import LEI, fact, filing_item, page, statements, xbrl_json, year
from test_kind_cli import run
from test_realestate import register

from valor import insurer as filed
from valor import kinds
from valor.analysis import analyse
from valor.calc import Grid
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS
from valor.esef.scope import small_activity
from valor.fx import FxBook
from valor.http import seed_cache
from valor.report import summary_figures
from valor.sec.facts import RawFact
from valor.store import Store

M = 10**6


def insurance(fy=2025, *, liabilities=400):
    start, end = year(fy)
    return [fact(filed.REVENUE, 300 * M, end, start=start), fact(filed.EXPENSES, 270 * M, end, start=start),
            fact(filed.RESULT, 30 * M, end, start=start), fact(filed.REINSURANCE, -5 * M, end, start=start),
            fact(filed.LIABILITIES, liabilities * M, end)]


def filing(tmp_path, *extra):
    register(tmp_path, statements(2025, revenue=300, assets=1000, extra=[*insurance(), *extra]))
    return tmp_path


@pytest.fixture
def open_kinds(monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())


def detail(root):
    store = Store(root / "valor.sqlite")
    try:
        found = store.company(f"lei:{LEI}")
        return None if found is None else found.detail
    finally:
        store.close()


def fetch(capsys, root, kind=None):
    named = [] if kind is None else ["--kind", kind, "--kind-reason", "p. 12"]
    return run(capsys, root, "fetch", LEI, *named)


def test_an_insurer_nobody_named_is_still_out_of_scope(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path))
    assert (code, out["error"]) == (3, "out_of_scope"), out
    assert detail(tmp_path) is None


def test_a_named_insurer_is_kept_as_a_candidate_with_its_insurance_figures(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path), "insurer")
    assert code == 0, out
    found = detail(tmp_path)
    assert found["kind"]["candidate"] == {"kind": "insurer"}
    assert found["sector"]["financial"] is True
    assert found["insurance"]["2025"] == {
        filed.REVENUE: "300000000", filed.EXPENSES: "270000000", filed.RESULT: "30000000",
        filed.REINSURANCE: "-5000000", filed.LIABILITIES: "400000000"}
    code, out = fetch(capsys, tmp_path)  # fetched again without saying it: it is still the candidate
    assert code == 0, out


def test_a_bank_is_not_taken_as_an_insurer(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    root = filing(tmp_path, fact("ifrs-full:DepositsFromCustomers", 100 * M, end))
    code, out = fetch(capsys, root, "insurer")
    assert (code, out["error"], out["reason"]) == (1, "kind_refused", "insurer_with_bank"), out
    assert detail(root) is None


def test_an_ordinary_company_gets_no_insurance_key(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=100, assets=1000))
    code, out = fetch(capsys, tmp_path)
    assert code == 0, out
    assert "insurance" not in detail(tmp_path)
    assert "kind" not in detail(tmp_path)


def test_a_total_of_liabilities_that_does_not_add_up_is_read_by_the_identity(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    facts = [f for f in statements(2025, revenue=300, assets=1000, extra=insurance())
             if f["dimensions"]["concept"] != "ifrs-full:Liabilities"]
    payables = fact("ifrs-full:Liabilities", 44 * M, end)  # tagged under the name of the total
    register(tmp_path, [*facts, payables])
    code, out = fetch(capsys, tmp_path, "insurer")
    assert code == 0, out
    store = Store(tmp_path / "valor.sqlite")
    try:
        total = [f.value for f in store.facts(f"lei:{LEI}")
                 if (f.line_item, f.fiscal_year) == ("total_liabilities", 2025)]
    finally:
        store.close()
    assert total == [500 * M], total


def test_a_grid_is_given_the_insurance_figures_by_the_number_of_the_year():
    assert Grid([]).insurance == {}
    figures = {filed.REVENUE: "300000000", filed.LIABILITIES: None}
    assert Grid([], insurance={"2025": figures}).insurance == {2025: figures}


# ---------------------------------------------------------------- IFRS 4 beside IFRS 17


def two_reports(root, old, new):
    cache = root / "cache"
    items = [filing_item(date(2022, 12, 31)), filing_item(date(2023, 12, 31))]
    seed_cache(cache, URL_FILINGS.format(lei=LEI), page(items), "2026-10-31")
    for item, facts in zip(items, (old, new), strict=True):
        seed_cache(cache, REGISTER + item["attributes"]["json_url"], xbrl_json(facts), "2026-10-31")
    return root


def test_the_fetch_of_an_insurer_keeps_one_basis_for_each_year(capsys, tmp_path, open_kinds):
    """The report of 2022 is IFRS 4: nothing of its 2022 stays. The report of 2023 is IFRS 17: its opening
    balance of 1 January 2022 is no figure of 2021."""
    _, end21 = year(2021)
    start22, end22 = year(2022)
    old = statements(2022, revenue=300, assets=1000, comparative={"revenue": 280, "assets": 900}, extra=[
        fact(filed.LIABILITIES, 700 * M, end21),
        fact("ifrs-full:IntangibleAssetsOtherThanGoodwill", 9 * M, end22),
        fact("ifrs-full:CostOfSales", 8 * M, end22, start=start22)])
    new = statements(2023, revenue=330, assets=1100, comparative={"revenue": 310, "assets": 1050}, extra=[
        *insurance(2023), fact(filed.LIABILITIES, 500 * M, end22), fact(filed.LIABILITIES, 710 * M, end21),
        fact("ifrs-full:Assets", 990 * M, end21)])
    code, out = fetch(capsys, two_reports(tmp_path, old, new), "insurer")
    assert code == 0, out
    found = detail(tmp_path)["insurance"]
    assert found["2021"] == {filed.LIABILITIES: "700000000"}
    assert found["2022"] == {filed.LIABILITIES: "500000000"}
    store = Store(tmp_path / "valor.sqlite")
    try:
        lines = {(f.line_item, f.fiscal_year): f.value for f in store.facts(f"lei:{LEI}")}
    finally:
        store.close()
    assert lines.get(("cost_of_revenue", 2022)) is None
    # and each column is its own year: the cut report of 2022 does not give its 2021 the label of 2022
    assert lines[("total_assets", 2021)] == 900 * M
    assert (lines[("total_assets", 2022)], lines[("revenue", 2022)]) == (1050 * M, 310 * M)


def test_a_kept_insurer_whose_new_report_shows_a_bank_is_refused_without_being_asked_again(capsys, tmp_path,
                                                                                          open_kinds):
    code, out = fetch(capsys, filing(tmp_path), "insurer")
    assert code == 0, out
    _, end = year(2025)
    filing(tmp_path, fact("ifrs-full:DepositsFromCustomers", 100 * M, end))
    code, out = fetch(capsys, tmp_path)
    assert (code, out["error"], out.get("reason")) == (1, "kind_refused", "insurer_with_bank"), out


# ---------------------------------------------------------------- a small activity beside the rest

BANK_TAG = "ifrs-full:DepositsFromBanks"
LENT = "ifrs-full:LoansAndAdvancesToBanks"
CAPTIVE = "ifrs-full:InsuranceContractsIssuedThatAreLiabilities"


def tag(concept, value):
    return fact(concept, value, year(2025)[1])


def raw(concept, value, unit="EUR"):
    return RawFact(concept=concept, unit=unit, value=Decimal(value), start=None, end=date(2025, 12, 31),
                   filed=date(2026, 3, 1), accession="a", form="ESEF", fy=2025, fp="FY")


ASSETS = raw("ifrs-full:Assets", 1000)


@pytest.mark.parametrize(("facts", "small"), [
    ([ASSETS, raw(BANK_TAG, 49)], True),
    ([ASSETS, raw(BANK_TAG, -49)], True),
    ([ASSETS, raw(BANK_TAG, 50)], False),
    ([ASSETS, raw(BANK_TAG, 49), raw(LENT, 50)], False),  # each tag on its own, and every one of them
    ([ASSETS, raw(BANK_TAG, 1), raw("ifrs-full:DepositsFromCustomers", 1)], False),
    ([ASSETS, raw(BANK_TAG, 1), raw("ifrs-full:DepositsFromCustomersAtAmortisedCost", 1)], False),
    ([ASSETS, raw("ifrs-full:LoansAndAdvancesToCustomersAtAmortisedCost", 300), raw(BANK_TAG, 1)], False),
    ([raw(BANK_TAG, 1)], False),  # no total of assets: nothing says it is small
    ([raw("ifrs-full:Assets", 1000, "USD"), raw(BANK_TAG, 1)], False)])
def test_under_five_per_cent_of_the_assets_is_a_small_activity(facts, small):
    assert (small_activity(facts, "bank") is not None) is small


def test_it_says_which_tag_and_how_much():
    assert small_activity([ASSETS, raw(BANK_TAG, 49)], "bank") == [
        (BANK_TAG, 49, "EUR", Decimal("4.9"), "assets")]
    large = [raw("ifrs-full:Assets", 100_000), raw(BANK_TAG, 4_999)]
    assert small_activity(large, "bank")[0][3] == Decimal("4.9")  # cut, never rounded up to the limit


@pytest.mark.parametrize("concept", [BANK_TAG, LENT])
def test_a_named_insurer_with_a_small_banking_tag_goes_on_and_is_told(capsys, tmp_path, open_kinds, concept):
    code, out = fetch(capsys, filing(tmp_path, tag(concept, 10 * M)), "insurer")
    assert code == 0, out
    said = [n for n in out["notes"] if concept in n]
    assert said and "1,0 %" in said[0] and "10 millones" in said[0], out["notes"]
    assert detail(tmp_path)["sector"]["note"] == said[0]
    code, out = fetch(capsys, tmp_path)  # kept, with its note
    assert code == 0 and detail(tmp_path)["sector"]["note"] == said[0], out


@pytest.mark.parametrize("value", [50 * M, 200 * M])
def test_from_five_per_cent_on_it_is_a_bank_too_and_the_message_says_what_it_saw(capsys, tmp_path,
                                                                                open_kinds, value):
    code, out = fetch(capsys, filing(tmp_path, tag(BANK_TAG, value)), "insurer")
    assert (code, out["error"], out["reason"]) == (1, "kind_refused", "insurer_with_bank"), out
    assert BANK_TAG in out["message"] and "only banks tag" in out["message"]
    assert "--kind auto" in out["message"]
    assert detail(tmp_path) is None


def test_customers_deposits_refuse_a_named_insurer_at_any_share(capsys, tmp_path, open_kinds):
    root = filing(tmp_path, tag("ifrs-full:DepositsFromCustomers", 1 * M))
    code, out = fetch(capsys, root, "insurer")
    assert (code, out.get("reason")) == (1, "insurer_with_bank"), out


def captive(root, value=2 * M, concept=CAPTIVE):
    register(root, statements(2025, revenue=300, assets=1000, extra=[tag(concept, value)]))
    return root


def test_an_industrial_with_a_captive_is_refused_while_nobody_says_what_it_is(capsys, tmp_path):
    code, out = fetch(capsys, captive(tmp_path))
    assert (code, out["error"]) == (3, "out_of_scope"), out
    assert "--kind general" in out["message"] and "--kind insurer" in out["message"]
    assert detail(tmp_path) is None


def test_an_insurer_is_told_of_its_kind_only_when_it_is_open(capsys, tmp_path, monkeypatch):
    root = filing(tmp_path)
    monkeypatch.setattr(kinds, "NOT_READY", frozenset({"bank", "insurer"}))
    code, out = fetch(capsys, root)
    assert out["message"].endswith("banks and insurers are out of scope in phase 1"), out
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    code, out = fetch(capsys, root)
    assert code == 3 and "--kind insurer" in out["message"], out
    assert "out of scope" not in out["message"], out
    assert "--kind general" not in out["message"]  # its liabilities are no small activity


def test_general_with_its_reason_lets_a_captive_through_and_the_report_keeps_the_note(capsys, tmp_path):
    code, out = fetch(capsys, captive(tmp_path), "general")
    assert code == 0, out
    said = [n for n in out["notes"] if CAPTIVE in n]
    assert said and "0,2 %" in said[0], out["notes"]
    code, out = fetch(capsys, tmp_path)  # fetched again: the answer is kept, and the note with it
    assert code == 0 and said[0] in out["notes"], out
    store = Store(tmp_path / "valor.sqlite")
    try:
        company = store.company(f"lei:{LEI}")
        analysis = analyse(company, store.facts(company.company_id), None, FxBook({}),
                           today=date(2026, 12, 27))
    finally:
        store.close()
    assert said[0] in analysis["warnings"]
    assert analysis["small_activity"] == said[0]
    assert "0,2 %" in summary_figures(analysis) and CAPTIVE in summary_figures(analysis)


@pytest.mark.parametrize(("value", "code"), [(99 * M, 0), (100 * M, 3)])
def test_general_lets_no_balance_of_insurance_through_from_a_tenth_of_the_assets(capsys, tmp_path, value,
                                                                                 code):
    assert fetch(capsys, captive(tmp_path, value), "general")[0] == code


def test_general_lets_nothing_through_without_a_total_of_assets(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=300, assets=0, extra=[tag(CAPTIVE, M)]))
    code, out = fetch(capsys, tmp_path, "general")
    assert (code, out["error"]) == (3, "out_of_scope"), out


def test_a_general_company_with_no_such_tag_has_no_note(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=100, assets=1000))
    code, out = fetch(capsys, tmp_path, "general")
    assert code == 0 and "note" not in detail(tmp_path)["sector"], out


# ---------------------------------------------------------------- only IFRS 4


def test_an_insurer_with_no_report_in_ifrs17_is_told_so(capsys, tmp_path, open_kinds):
    start, end = year(2022)
    register(tmp_path, statements(2022, revenue=300, assets=1000, extra=[
        fact("ifrs-full:NetEarnedPremium", 300 * M, end, start=start)]))
    code, out = fetch(capsys, tmp_path, "insurer")
    assert (code, out["error"]) == (1, "no_ifrs17_report"), out
    assert "IFRS 17" in out["message"] and detail(tmp_path) is None


def test_a_captive_is_not_small_while_what_its_contracts_owe_is_large(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=300, assets=1000, extra=[
        tag(CAPTIVE, 2 * M), tag("ifrs-full:InsuranceContractsThatAreLiabilities", 300 * M)]))
    code, out = fetch(capsys, tmp_path, "general")
    assert (code, out["error"]) == (3, "out_of_scope"), out


# ---------------------------------------------------------------- a captive is measured by its sales

OWN_LIABILITIES = "ejm:InsuranceContractLiabilities"  # a tag of the company's own: the engine reads none


def flows(value, concept=filed.REVENUE):
    start, end = year(2025)
    return fact(concept, value, end, start=start)


def company(root, *extra, revenue=300, assets=1000, sales=True):
    body = statements(2025, revenue=revenue, assets=assets, extra=list(extra))
    register(root, [f for f in body if sales or f["dimensions"]["concept"] != "ifrs-full:Revenue"])
    return root


def refused_for_good(capsys, root):
    """Refused with and without the answer, never offered as an ordinary company, and nothing stored: the only
    kinds a refusal may name are the two of a financial company, each with its own check."""
    for kind in (None, "general"):
        code, out = fetch(capsys, root, kind)
        assert (code, out["error"]) == (3, "out_of_scope"), out
        assert set(re.findall(r"--kind (\w+)", out["message"])) <= {"bank", "insurer"}, out["message"]
    assert detail(root) is None


def test_a_life_insurer_with_its_liabilities_under_a_tag_of_its_own_is_no_ordinary_company(capsys, tmp_path):
    root = company(tmp_path, tag(OWN_LIABILITIES, 80_000 * M), flows(4_000 * M), revenue=4_000,
                   assets=100_000)
    refused_for_good(capsys, root)


@pytest.mark.parametrize(("liabilities", "revenue", "enters"), [
    (CAPTIVE, 29 * M, True), (CAPTIVE, 30 * M, False),
    # no balance of insurance under an IFRS name: a life and savings insurer looks the same
    (OWN_LIABILITIES, 29 * M, False), (OWN_LIABILITIES, 30 * M, False)])
def test_a_captive_is_small_in_sales_and_states_its_liabilities_under_an_ifrs_name(
        capsys, tmp_path, liabilities, revenue, enters):
    root = company(tmp_path, tag(liabilities, 2 * M), flows(revenue))
    if not enters:
        return refused_for_good(capsys, root)
    code, out = fetch(capsys, root, "general")
    assert code == 0, out
    said = detail(root)["sector"]["note"]
    assert filed.REVENUE in said and "9,6 % de las ventas" in said, said


@pytest.mark.parametrize("concept", [filed.RESULT, filed.EXPENSES])
@pytest.mark.parametrize("value", [30 * M, -30 * M])
def test_the_results_and_expenses_of_insurance_are_measured_by_the_sales_too(capsys, tmp_path, concept,
                                                                             value):
    spent = [] if concept == filed.EXPENSES else [flows(M, filed.EXPENSES)]  # a result never comes alone
    refused_for_good(capsys, company(tmp_path, tag(CAPTIVE, 2 * M), flows(value, concept), *spent))


def test_insurance_revenue_with_no_sales_to_measure_it_by_is_refused(capsys, tmp_path):
    refused_for_good(capsys, company(tmp_path, tag(CAPTIVE, 2 * M), flows(M), sales=False))


def test_the_sales_of_another_period_measure_nothing(capsys, tmp_path):
    start, _ = year(2025)
    part = fact(filed.REVENUE, M, date(2025, 12, 31), start=start.replace(month=7))
    refused_for_good(capsys, company(tmp_path, tag(CAPTIVE, 2 * M), part))


def test_the_sales_of_contracts_with_customers_count_where_no_total_is_tagged(capsys, tmp_path):
    start, end = year(2025)
    sales = fact("ifrs-full:RevenueFromContractsWithCustomers", 300 * M, end, start=start)
    root = company(tmp_path, sales, flows(M), tag(CAPTIVE, 2 * M), sales=False)
    code, out = fetch(capsys, root, "general")
    assert code == 0, out


def test_a_balance_of_insurance_is_still_measured_by_the_assets(capsys, tmp_path):
    """49 M are 16 % of the sales and under 10 % of the assets: a balance is no flow."""
    code, out = fetch(capsys, company(tmp_path, tag(CAPTIVE, 49 * M)), "general")
    assert code == 0, out
    note = detail(tmp_path)["sector"]["note"]
    assert "4,9 % del activo" in note and "por debajo del 10 % del activo" in note, note


# ---------------------------------------------------------------- the made-up companies of the review

ISSUED, PREMIUMS, SPENT, MARGIN = CAPTIVE, filed.REVENUE, filed.EXPENSES, filed.RESULT


def balance(concept, value):
    return fact(concept, value * M, year(2025)[1])


def flow(concept, value):
    return flows(value * M, concept)


def made_up(root, revenue, assets, *extra):
    return company(root, *extra, revenue=revenue, assets=assets)


OUT = {
    "life with IFRS tags": (4_000, 100_000, [balance(ISSUED, 80_000), flow(PREMIUMS, 4_000)]),
    "life with tags of its own": (4_000, 100_000, [balance(OWN_LIABILITIES, 80_000), flow(PREMIUMS, 4_000)]),
    "life with its revenue only": (4_000, 100_000, [flow(PREMIUMS, 4_000)]),
    "life and savings": (25_000, 200_000, [balance(OWN_LIABILITIES, 150_000), flow(PREMIUMS, 2_000)]),
    "non-life with its result only": (5_000, 20_000, [flow(MARGIN, 400)]),
    "a bank with an insurer": (300, 1_000, [balance("ifrs-full:DepositsFromCustomers", 400),
                                            balance(ISSUED, 40), flow(PREMIUMS, 20)]),
    "a holding with half in insurance": (300, 1_000, [balance(ISSUED, 40), flow(PREMIUMS, 150)]),
    "an insurer with a great technical loss": (300, 1_000, [
        balance(ISSUED, 400), flow(PREMIUMS, 300), flow(SPENT, 400), flow(MARGIN, -100)]),
}
WITH_GENERAL = {
    "an industrial with a captive": (300, 1_000, [
        balance(ISSUED, 2), flow(PREMIUMS, 6), flow(SPENT, 5), flow(MARGIN, 1)]),
    "a property owner with a captive": (60, 1_000, [
        balance("ifrs-full:InvestmentProperty", 800), balance(ISSUED, 70), flow(PREMIUMS, 4)]),
    "a captive with a technical loss": (300, 1_000, [
        balance(ISSUED, 20), flow(PREMIUMS, 20), flow(SPENT, 29), flow(MARGIN, -9)]),
}
AS_IT_IS = {
    "an industrial with the expenses only": (300, 1_000, [flow(SPENT, 5)]),
    "a retailer on commission": (300, 1_000, [flow("ejm:InsuranceCommissionRevenue", 12)]),
}


@pytest.mark.parametrize("name", OUT)
def test_an_insurer_inside_is_refused_whatever_is_answered(capsys, tmp_path, name):
    revenue, assets, extra = OUT[name]
    refused_for_good(capsys, made_up(tmp_path, revenue, assets, *extra))


@pytest.mark.parametrize("name", WITH_GENERAL)
def test_a_captive_enters_when_a_person_says_the_company_is_general(capsys, tmp_path, name):
    revenue, assets, extra = WITH_GENERAL[name]
    root = made_up(tmp_path, revenue, assets, *extra)
    code, out = fetch(capsys, root)
    assert (code, out["error"]) == (3, "out_of_scope") and "--kind general" in out["message"], out
    code, out = fetch(capsys, root, "general")
    assert code == 0, out


@pytest.mark.parametrize("name", AS_IT_IS)
def test_a_company_that_is_no_insurer_is_not_asked_anything(capsys, tmp_path, name):
    revenue, assets, extra = AS_IT_IS[name]
    code, out = fetch(capsys, made_up(tmp_path, revenue, assets, *extra))
    assert code == 0, out


def test_the_result_alone_lets_no_captive_through_beside_its_balance(capsys, tmp_path):
    refused_for_good(capsys, made_up(tmp_path, 300, 1_000, balance(ISSUED, 2), flow(MARGIN, 1)))
