"""A company outside the SEC is financial when its own consolidated statements say so: a bank's
deposits, an insurer's contracts, a property company's investment property. Client funds and
vouchers never make a company financial."""

from datetime import date
from decimal import Decimal

import pytest

from valor.esef.scope import financial_kind
from valor.periods import ESEF_FORM
from valor.sec.facts import RawFact

END = date(2025, 12, 31)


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


def test_a_property_company_is_told_by_the_share_of_its_investment_property():
    assert financial_kind([*BASE, f("ifrs-full:InvestmentProperty", 500)]) == (
        "real_estate", "ifrs-full:InvestmentProperty is 50% of total assets at 2025-12-31")
    assert financial_kind([*BASE, f("ifrs-full:InvestmentProperty", 499)]) is None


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


def test_two_different_assets_at_one_date_rule_out_a_property_company():
    prop = f("ifrs-full:InvestmentProperty", 900)
    assert financial_kind([f("ifrs-full:Assets", 100), f("ifrs-full:Assets", 1000), prop]) is None
    same = financial_kind([f("ifrs-full:Assets", 1000), f("ifrs-full:Assets", 1000), prop])
    assert same[0] == "real_estate"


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
