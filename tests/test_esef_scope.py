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
