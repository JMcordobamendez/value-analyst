"""The official share count: read by the skill in an annual report, checked by the engine."""

import dataclasses
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor.model import Fact, Source, Status
from valor.sharecount import (
    ShareCountError,
    active_share_count,
    add_share_count,
    cross_check,
    quotes_number,
    remove_share_count,
    with_share_count,
)
from valor.store import Company, Store

LEI = "lei:213800TESTPLUXEE0001"
TODAY = date(2026, 11, 19)
OWNERSHIP = Page(
    title="Evolution of stock ownership",
    years=(2026, 2025),
    note="Number of shares at the end of each fiscal year, as recorded by the registrar of the company.",
    rows=(("Ordinary Shares issued", "141,331,634", "147,174,692"),
          ("Treasury shares held", "3,691,345", "1,566,385"),
          ("Special voting shares", "63,040,363", "63,040,363"),
          ("Total shares of every class", "204,371,997", "210,215,055")))
GOOD = dict(page=1, ordinary=141_331_634, treasury=3_691_345, as_of="2026-08-31",
            quotes=["Ordinary Shares issued 141,331,634 147,174,692",
                    "Treasury shares held 3,691,345 1,566,385"],
            reason="the registrar's count at the close of fiscal 2026, ordinary shares only")


def _facts(**values):
    lines = {"net_profit_attrib": Decimal("170000000"), "eps_basic": Decimal("1.21"),
             "total_assets": Decimal("9000000000")} | values
    return [Fact(LEI, line, 2026, "2026-08-31", Source.ESEF_XBRL, Status.OFFICIAL, value=v)
            for line, v in lines.items() if v is not None]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Pluxee N.V.", ticker="PLX"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", [OWNERSHIP])


def _add(store, pdf, facts=None, **changes):
    return add_share_count(store, company_id=LEI, pdf=pdf, facts=facts or _facts(), today=TODAY,
                           **(GOOD | changes))


def test_a_count_read_in_the_report_and_cross_checked_is_recorded(store, pdf):
    count = _add(store, pdf)
    assert count.outstanding == 137_640_289 and count.active
    assert count.reference["basis"] == "net_profit_attrib/eps_basic"
    assert count.reference["ratio"] == "0.980"
    assert active_share_count(store, LEI) == count


def test_a_count_that_includes_another_class_of_shares_is_refused_by_the_cross_check(store, pdf):
    # quoted, on the page, but not economic capital: (204,371,997 - 3,691,345) / (170e6 / 1.21) = 1.428
    with pytest.raises(ShareCountError, match="1.428") as caught:
        _add(store, pdf, ordinary=204_371_997,
             quotes=["Total shares of every class 204,371,997 210,215,055",
                     "Treasury shares held 3,691,345 1,566,385"])
    assert caught.value.code == "share_count_cross_check"
    assert active_share_count(store, LEI) is None


def test_the_cross_check_prefers_the_weighted_shares_and_refuses_a_split_sized_gap():
    facts = _facts(shares_basic=Decimal("141090798"))
    assert cross_check(facts, 2026, 137_640_289)["basis"] == "shares_basic"
    with pytest.raises(ShareCountError) as caught:
        cross_check(facts, 2026, 137_640_289 * 3 // 2)
    assert caught.value.code == "share_count_cross_check"


def test_without_weighted_shares_nor_eps_there_is_no_count(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, facts=_facts(eps_basic=None))
    assert caught.value.code == "share_count_not_cross_checked"


def test_a_quotation_not_on_the_page_is_refused(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, quotes=["Ordinary Shares issued 141,331,634 as at 31 August",
                                 "Treasury shares held 3,691,345 1,566,385"])
    assert caught.value.code == "share_count_quote_not_on_page"


def test_a_number_the_quotations_do_not_print_is_refused(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=3_691_346)
    assert caught.value.code == "share_count_number_not_quoted"


def test_treasury_shares_the_report_does_not_print_are_not_taken_as_zero(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=0, quotes=["Ordinary Shares issued 141,331,634 147,174,692"])
    assert caught.value.code == "share_count_number_not_quoted"


def test_a_scanned_page_cannot_back_a_count(store, tmp_path):
    scan = make_pdf(tmp_path / "scan.pdf", [dataclasses.replace(OWNERSHIP, text_layer=False)])
    with pytest.raises(ShareCountError) as caught:
        _add(store, scan)
    assert caught.value.code == "share_count_no_text_layer"


@pytest.mark.parametrize(("as_of", "code"), [("2026-12-01", "share_count_future"),
                                             ("2026-02-28", "share_count_older_than_annual")])
def test_a_count_dated_in_the_future_or_before_the_last_close_is_refused(store, pdf, as_of, code):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, as_of=as_of)
    assert caught.value.code == code


def test_one_count_in_force_a_company_and_a_removed_one_frees_the_place(store, pdf):
    first = _add(store, pdf)
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf)
    assert caught.value.code == "share_count_exists"
    remove_share_count(store, first.id)
    assert active_share_count(store, LEI) is None and _add(store, pdf).active


@pytest.mark.parametrize(("text", "found"), [
    ("issued 141,331,634 shares", True), ("issued 141 331 634", True), ("issued 141.331.634", True),
    ("issued 141 331 634", True), ("issued 141331634", True),
    ("issued 1,141,331,634", False), ("issued 141,331,634.5", False), ("issued 141,331,63", False),
])
def test_a_printed_number_is_found_with_its_separators_and_not_inside_another(text, found):
    assert quotes_number([text], 141_331_634) is found


def test_an_active_count_is_put_on_the_company_and_an_older_one_is_marked(store, pdf):
    count = _add(store, pdf)
    company = with_share_count(Company(company_id=LEI, name="Pluxee N.V."), count, "2026-08-31")
    assert company.detail["official_count"]["status"] == "ok"
    assert company.detail["official_count"]["shares"] == "137640289"
    later = with_share_count(Company(company_id=LEI, name="Pluxee N.V."), count, "2027-08-31")
    assert later.detail["official_count"]["status"] == "older_than_annual"
