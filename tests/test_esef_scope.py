"""A company outside the SEC is financial when its own consolidated statements say so: a bank's
deposits or an insurer's contracts. Investment property, client funds and vouchers never make a company
financial."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
from esef_support import filing_item, page

from valor.chart import load_ifrs
from valor.esef import scope
from valor.esef.client import BASE as REGISTER
from valor.esef.client import URL_FILINGS, EsefClient
from valor.esef.pipeline import fetch_esef
from valor.esef.report import read_report
from valor.esef.scope import financial_kind
from valor.http import CachedFetcher, seed_cache
from valor.periods import ESEF_FORM
from valor.pipeline import OutOfScope
from valor.sec.facts import RawFact
from valor.store import Store

END = date(2025, 12, 31)
FROZEN = Path(__file__).parent / "golden" / "esef"
FILED = FROZEN / "scope"  # real facts of filed reports (SOURCES.md)
DEPOSITS = ("DepositsFromCustomers", "DepositsFromCustomersAtAmortisedCost")
LOANS = ("LoansAndAdvancesToCustomers", "LoansAndAdvancesToCustomersAtAmortisedCost")


def f(concept, value, *, start=None, end=END):
    return RawFact(concept, "EUR", start, end, Decimal(value), "r", ESEF_FORM, END, 2025, "FY")


BASE = [f("ifrs-full:Assets", 1000), f("ifrs-full:Revenue", 300, start=date(2025, 1, 1))]


@pytest.mark.parametrize(("concept", "kind"), [
    ("ifrs-full:DepositsFromCustomers", "bank"), ("ifrs-full:LoansAndAdvancesToCustomers", "bank"),
    ("ifrs-full:InsuranceContractsIssuedThatAreLiabilities", "insurer"),
    ("ifrs-full:InsuranceRevenue", "insurer")])
def test_a_bank_or_an_insurer_is_told_by_the_elements_on_its_face(concept, kind):
    found = financial_kind([*BASE, f(concept, 500)])
    assert found == (kind, f"{concept} tagged at 2025-12-31")


def test_investment_property_is_no_reason_to_refuse_a_company():
    # a property company is classified (realestate.py), never refused
    assert financial_kind([*BASE, f("ifrs-full:InvestmentProperty", 900)]) is None


def test_a_voucher_issuer_with_client_funds_is_not_a_financial_company():
    vouchers = [*BASE, f("ifrs-full:RestrictedCashAndCashEquivalents", 600),
                f("ejm:VouchersInCirculation", 700), f("ifrs-full:CashAndCashEquivalents", 200)]
    assert financial_kind(vouchers) is None


def test_a_zero_or_an_extension_named_like_a_bank_line_is_no_evidence():
    assert financial_kind([*BASE, f("ifrs-full:DepositsFromCustomers", 0),
                           f("ejm:DepositsFromCustomers", 9)]) is None


def test_only_the_latest_balance_sheet_date_counts():
    old = date(2015, 12, 31)
    assert financial_kind([*BASE, f("ifrs-full:DepositsFromCustomers", 5, end=old)]) is None


def test_the_evidence_names_the_concept_at_the_latest_date():
    old = date(2024, 12, 31)
    found = financial_kind([f("ifrs-full:LoansAndAdvancesToCustomers", 5, end=old),
                            f("ifrs-full:DepositsFromCustomers", 5), f("ifrs-full:Assets", 9)])
    assert found == ("bank", "ifrs-full:DepositsFromCustomers tagged at 2025-12-31")
    # an old, alphabetically later concept does not win either
    found = financial_kind([f("ifrs-full:LoansAndAdvancesToCustomers", 5),
                            f("ifrs-full:DepositsFromCustomers", 5)])
    assert found[1] == "ifrs-full:LoansAndAdvancesToCustomers tagged at 2025-12-31"


def test_an_industrial_with_a_captive_finance_arm_stops_as_a_bank_today():
    assert financial_kind([*BASE, f("ifrs-full:LoansAndAdvancesToCustomers", 50)])[0] == "bank"


@pytest.mark.parametrize(("concept", "kind"), [
    ("ifrs-full:DepositsFromBanks", "bank"), ("ifrs-full:LoansAndAdvancesToBanks", "bank"),
    ("ifrs-full:CashAndBankBalancesAtCentralBanks", "bank"),
    ("ifrs-full:InsuranceServiceResult", "insurer"),
    ("ifrs-full:LiabilitiesUnderInsuranceContractsAndReinsuranceContractsIssued", "insurer")])
def test_the_other_bank_and_insurer_elements_tell_too(concept, kind):
    assert financial_kind([*BASE, f(concept, 5)])[0] == kind


def test_a_stray_later_fact_does_not_move_the_balance_sheet_date():
    stray = f("ifrs-full:DividendsProposed", 1, end=date(2026, 2, 15))
    found = financial_kind([*BASE, f("ifrs-full:DepositsFromCustomers", 5), stray])
    assert found == ("bank", "ifrs-full:DepositsFromCustomers tagged at 2025-12-31")


INSURANCE_HELD = "ifrs-full:InsuranceContractsThatAreLiabilities"


@pytest.mark.parametrize(("value", "found"), [
    (100, ("insurer", f"{INSURANCE_HELD} is 10.0 % of Assets at 2025-12-31")), (99, None)])
def test_an_insurer_tagged_only_with_what_it_holds_is_told_by_its_share(value, found):
    assert financial_kind([*BASE, f(INSURANCE_HELD, value)]) == found


# --- A bank by the share of its customers' deposits or loans in Assets (banks design, phase 0) ---


def filed(name):
    return read_report((FILED / f"{name}.json").read_bytes(), filing_id=name).facts


def total(value=300, **kw):
    return f("ifrs-full:Assets", value, **kw)


@pytest.mark.parametrize(("year", "share"), [(2025, "87.0"), (2024, "86.5")])
def test_finecobank_is_a_bank_by_the_share_of_its_deposits(year, share):
    facts = [x for x in filed("fineco-2025") if x.end <= date(year, 12, 31)]
    assert financial_kind(facts) == (
        "bank", f"ifrs-full:DepositsFromCustomersAtAmortisedCost is {share} % of Assets at {year}-12-31")


def test_finecobank_is_refused_before_anything_is_stored(tmp_path):
    lei = "549300L7YCATGO57ZE10"
    item = filing_item(END, country="IT", lei=lei)
    cache = tmp_path / "cache"
    seed_cache(cache, URL_FILINGS.format(lei=lei), page([item]), "2026-12-26")
    seed_cache(cache, REGISTER + item["attributes"]["json_url"], (FILED / "fineco-2025.json").read_bytes(),
               "2026-12-26")
    fetcher = CachedFetcher(cache, offline=True)
    store = Store(tmp_path / "v.sqlite")
    with pytest.raises(OutOfScope) as refused:
        fetch_esef(store, EsefClient(fetcher), fetcher, tmp_path / "d", *load_ifrs(), lei, name="FinecoBank")
    assert str(refused.value) == (
        "FinecoBank is a financial company (bank: ifrs-full:DepositsFromCustomersAtAmortisedCost is "
        "87.0 % of Assets at 2025-12-31): if it is a lender, run valor fetch again with --kind bank and "
        "--kind-reason")
    assert store.companies() == []


def test_bbva_without_its_central_bank_line_is_still_refused():
    facts = filed("bbva-2025")
    assert financial_kind(facts) == (
        "bank", "ifrs-full:CashAndBankBalancesAtCentralBanks tagged at 2025-12-31")
    rest = [x for x in facts if x.concept != "ifrs-full:CashAndBankBalancesAtCentralBanks"]
    assert financial_kind(rest) == (
        "bank", "ifrs-full:DepositsFromCustomersAtAmortisedCost is 58.5 % of Assets at 2025-12-31")


@pytest.mark.parametrize(("concept", "value", "share"), [
    (DEPOSITS[1], 100, "33.3"), (LOANS[1], 150, "50.0")])
def test_the_limit_itself_is_a_bank(concept, value, share):
    assert financial_kind([total(), f(f"ifrs-full:{concept}", value)]) == (
        "bank", f"ifrs-full:{concept} is {share} % of Assets at 2025-12-31")


@pytest.mark.parametrize("facts", [
    [f(f"ifrs-full:{DEPOSITS[1]}", 99)], [f(f"ifrs-full:{LOANS[1]}", 149)],
    [f(f"ifrs-full:{DEPOSITS[1]}", 99), f(f"ifrs-full:{LOANS[1]}", 149)]])
def test_just_under_the_limits_is_not_a_bank(facts):
    assert financial_kind([total(), *facts]) is None


def test_the_limits_are_compared_exactly_at_any_size():
    assets = total(3 * 10**20)
    assert scope.bank_by_share([assets, f(f"ifrs-full:{DEPOSITS[1]}", 10**20 - 1)]) is None
    assert scope.bank_by_share([assets, f(f"ifrs-full:{DEPOSITS[1]}", 10**20)])


def test_a_bank_by_share_is_asked_before_an_insurer():
    found = financial_kind([total(), f(f"ifrs-full:{DEPOSITS[1]}", 200), f("ifrs-full:InsuranceRevenue", 9)])
    assert found[0] == "bank"


# The plain names are asked of the function itself: the list of tags already refuses them by presence.


@pytest.mark.parametrize(("pair", "value"), [(DEPOSITS, 100), (LOANS, 150)])
def test_when_a_tag_and_its_twin_agree_the_plain_one_counts(pair, value):
    facts = [total(), *(f(f"ifrs-full:{c}", value) for c in reversed(pair))]
    assert scope.bank_by_share(facts).startswith(f"ifrs-full:{pair[0]} is ")


@pytest.mark.parametrize(("pair", "limit"), [(DEPOSITS, 100), (LOANS, 150)])
@pytest.mark.parametrize("larger", [0, 1])
def test_when_a_tag_and_its_twin_differ_the_larger_share_decides(pair, limit, larger):
    values = [limit - 1, limit - 1]
    values[larger] = limit
    facts = [total(), f(f"ifrs-full:{pair[0]}", values[0]), f(f"ifrs-full:{pair[1]}", values[1])]
    assert str(scope.bank_by_share(facts)).startswith(f"ifrs-full:{pair[larger]} is ")


def test_the_share_is_that_of_the_latest_assets_date():
    old = date(2024, 12, 31)
    high_then = [total(end=old), f(f"ifrs-full:{DEPOSITS[1]}", 200, end=old)]
    assert scope.bank_by_share([*high_then, total(), f(f"ifrs-full:{DEPOSITS[1]}", 9)]) is None
    assert scope.bank_by_share([*high_then, total()]) is None
    # a later fact that is no balance sheet does not move the date
    stray = f("ifrs-full:DividendsProposed", 1, end=date(2026, 2, 15))
    assert scope.bank_by_share([total(), f(f"ifrs-full:{DEPOSITS[1]}", 200), stray]) == (
        f"ifrs-full:{DEPOSITS[1]} is 66.7 % of Assets at 2025-12-31")


def test_without_assets_there_is_no_share_and_the_list_of_tags_still_works():
    deposits = f(f"ifrs-full:{DEPOSITS[0]}", 200)
    assert scope.bank_by_share([deposits]) is None
    assert financial_kind([deposits]) == ("bank", f"ifrs-full:{DEPOSITS[0]} tagged at 2025-12-31")


def test_a_zero_total_of_assets_gives_no_share():
    try:
        found = scope.bank_by_share([total(0), f(f"ifrs-full:{DEPOSITS[1]}", 5)])
    except ZeroDivisionError:
        pytest.fail("a share of a zero total was taken")
    assert found is None


def test_a_negative_total_of_assets_gives_no_share():
    assert scope.bank_by_share([total(-300), f(f"ifrs-full:{DEPOSITS[1]}", 1)]) is None


def test_a_line_tagged_with_a_minus_sign_counts_by_its_size():
    assert scope.bank_by_share([total(), f(f"ifrs-full:{DEPOSITS[1]}", -200)]) == (
        f"ifrs-full:{DEPOSITS[1]} is 66.7 % of Assets at 2025-12-31")


@pytest.mark.parametrize("order", [(300, 30), (30, 300)])
def test_of_two_totals_of_assets_the_largest_counts(order):
    totals = [total(v) for v in order]
    assert scope.bank_by_share([*totals, f(f"ifrs-full:{DEPOSITS[1]}", 25)]) is None
    assert "is 50.0 % of Assets" in scope.bank_by_share([*totals, f(f"ifrs-full:{DEPOSITS[1]}", 150)])


def test_only_ifrs_figures_of_one_unit_make_a_share():
    assert scope.bank_by_share([total(), f(f"ejm:{DEPOSITS[1]}", 200)]) is None
    in_dollars = RawFact("ifrs-full:Assets", "USD", None, END, Decimal(30), "r", ESEF_FORM, END, 2025, "FY")
    assert scope.bank_by_share([total(), in_dollars, f(f"ifrs-full:{DEPOSITS[1]}", 99)]) is None


def test_coface_without_its_insurance_tags_is_not_a_bank():
    facts = filed("coface-2025")
    assert financial_kind(facts)[0] == "insurer"
    rest = [x for x in facts if not x.concept.startswith("ifrs-full:Insurance")]
    assert {f"ifrs-full:{DEPOSITS[1]}", "ifrs-full:DepositsFromBanksAtAmortisedCost"} <= {
        x.concept for x in rest}
    assert financial_kind(rest) is None


def test_renault_is_answered_as_before():
    assert financial_kind(filed("renault-2025")) is None


@pytest.mark.parametrize("name", ["DIAGEO", "INDITEX", "INSUR", "MERLIN", "PLUXEE", "UNILEVER"])
def test_the_frozen_companies_are_answered_as_before(name):
    metas = (FROZEN / name / "cache").glob("*.meta.json")
    urls = {p: json.loads(p.read_text(encoding="utf-8"))["url"] for p in metas}
    bodies = [p.with_name(p.name.replace(".meta.json", ".body")) for p, url in urls.items()
              if url.startswith(REGISTER) and url.endswith(".json")]
    assert bodies
    for body in bodies:
        assert financial_kind(read_report(body.read_bytes(), filing_id=body.name).facts) is None


SPENT = "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued"
YEAR_START = date(2025, 1, 1)


def test_the_revenue_of_insurance_alone_and_small_still_names_an_insurer():
    assert financial_kind([*BASE, f("ifrs-full:InsuranceRevenue", 5, start=YEAR_START)])[0] == "insurer"


@pytest.mark.parametrize("value", [5, 29, -29])
def test_the_expenses_of_insurance_alone_and_small_beside_the_sales_name_nobody(value):
    assert financial_kind([*BASE, f(SPENT, value, start=YEAR_START)]) is None


@pytest.mark.parametrize("facts", [
    [*BASE, f(SPENT, 30, start=YEAR_START)], [*BASE, f(SPENT, -30, start=YEAR_START)],
    [total(1000), f(SPENT, 5, start=YEAR_START)],  # no sales: nothing says it is small
    [*BASE, f(SPENT, 5, start=date(2025, 7, 1))],  # no sales of its period
    [*BASE, f(SPENT, 5, start=YEAR_START), f(INSURANCE_HELD, 5)],  # not alone
], ids=["large", "large below zero", "no sales", "other period", "beside a balance"])
def test_the_expenses_of_insurance_large_or_in_company_name_an_insurer(facts):
    assert financial_kind(facts)[0] == "insurer"
