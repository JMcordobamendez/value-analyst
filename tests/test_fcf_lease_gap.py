"""A lease principal an IFRS filer does not tag is a gap from 2019-12-31 on, never a zero."""

from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, facts_of, grid

from valor.analysis import analyse
from valor.calc import Grid
from valor.compare import Entry, compare
from valor.fx import FxBook
from valor.metrics.capex import fcf_simple, lease_principal
from valor.model import Fact, Source, Status
from valor.store import Company

D = Decimal
YEARS = [2018, 2019, 2020]
BASE = {"revenue": [1, 1, 1], "cfo": [100, 100, 100], "capex_ppe": [-10, -10, -10],
        "lease_principal_paid": [None, None, -50]}


def test_an_ifrs_filer_that_does_not_tag_its_principal_has_a_gap():
    g = grid(BASE, years=YEARS, standard="ifrs-full")
    before = lease_principal(g, 2018)  # the year ends before IFRS 16 was mandatory
    assert before.value == D(0) and "assumed_zero:lease_principal_paid@2018" in before.notes
    out = lease_principal(g, 2019)
    assert out.value is None
    assert out.reason == "missing_input:lease_principal_paid@2019(not_tagged_ifrs_filer)"
    assert lease_principal(g, 2020).value == D(50)


def test_the_simple_fcf_of_that_year_is_a_gap_too():
    g = grid(BASE, years=YEARS, standard="ifrs-full")
    assert fcf_simple(g, 2019).value is None
    assert fcf_simple(g, 2020).value == D(40)


def test_a_us_filer_and_a_grid_without_a_standard_keep_the_assumed_zero():
    for standard in (None, "us-gaap"):
        g = grid(BASE, years=YEARS, standard=standard)
        assert lease_principal(g, 2019).value == D(0)


def test_the_old_reason_wins_where_the_balance_sheet_shows_ifrs16_liabilities():
    cells = {**BASE, "lease_noncurrent": [C(100, concept="ifrs-full:NoncurrentLeaseLiabilities")] * 3}
    g = grid(cells, years=YEARS, standard="ifrs-full")
    assert lease_principal(g, 2019).reason == (
        "missing_input:lease_principal_paid@2019(not_tagged_but_ifrs16_lease_liabilities_reported)")


def test_the_date_is_the_end_of_the_period_not_the_label():
    g = grid({"revenue": [1], "lease_principal_paid": [None]}, years=[2019], standard="ifrs-full")
    assert lease_principal(g, 2019).value is None  # 2019-12-31 is the first date inside the rule


def _fact(line, label, end, value, *, source=Source.SEC_XBRL, status=Status.OFFICIAL):
    return Fact("t", line, label, end, source, status, value=Decimal(value), unit="EUR", currency="EUR",
                document="DOC", concept=f"ifrs-full:{line}")


@pytest.mark.parametrize(("label", "end", "gap"), [
    (2019, "2019-06-30", False), (2019, "2019-09-30", False),
    (2019, "2019-12-31", True), (2018, "2020-01-31", True)])
def test_the_date_bound_is_the_period_end_whatever_the_label(label, end, gap):
    g = Grid([_fact("cfo", label, end, "100")], standard="ifrs-full")
    out = lease_principal(g, label)
    if gap:
        assert out.value is None
        assert out.reason == f"missing_input:lease_principal_paid@{label}(not_tagged_ifrs_filer)"
    else:
        assert out.value == D(0) and f"assumed_zero:lease_principal_paid@{label}" in out.notes


def test_a_year_only_a_pdf_reads_is_a_gap_from_2019_12_31_too():
    pdf = dict(source=Source.PDF, status=Status.PDF_CHECKED)
    facts = [_fact("cfo", 2018, "2018-12-31", "100", **pdf), _fact("cfo", 2019, "2019-12-31", "100", **pdf)]
    g = Grid(facts, standard="ifrs-full")
    assert lease_principal(g, 2018).value == D(0)
    out = lease_principal(g, 2019)
    assert out.value is None
    assert out.reason == "missing_input:lease_principal_paid@2019(not_tagged_ifrs_filer)"


def _company(standard):
    cover = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}
    return Company("c", "C", ticker="C", currency="EUR", accounting_standard=standard,
                   fetched_on="2026-10-21",
                   detail={"cover_count": cover, "share_count_check": "ok",
                           "last_annual": {"filed": "2024-02-15"}})


def _facts():
    """Constant revenue: no growth capex, so the maintenance capex is the capex itself (50)."""
    return facts_of({"revenue": [1500] * 3, "cfo": [200] * 3, "capex_ppe": [-50] * 3,
                     "ppe_net": [500] * 3, "dep_ppe": [60] * 3}, years=[2021, 2022, 2023])


def test_analyse_hands_the_company_standard_to_the_grid():
    today = date(2024, 1, 15)
    gap = analyse(_company("ifrs-full"), _facts(), None, FxBook({}), today=today)
    cell = gap["series"]["cash"]["fcf_simple"]["2023"]
    assert cell["value"] is None
    assert cell["reason"] == "missing_input:lease_principal_paid@2023(not_tagged_ifrs_filer)"
    us = analyse(_company("us-gaap"), _facts(), None, FxBook({}), today=today)
    assert us["series"]["cash"]["fcf_simple"]["2023"]["value"] == D(150)


def test_compare_hands_the_company_standard_to_the_grid():
    today = date(2024, 1, 15)

    # the normalised FCF starts from the profit and the depreciation of the cash flow statement:
    # 100 + 30 - 50 (the maintenance capex) = 80 for a filer that tags no lease principal and is not IFRS
    profit = facts_of({"net_profit": [100] * 3, "da_total": [30] * 3}, years=[2021, 2022, 2023])

    def fcf_cell(standard):
        entry = Entry(_company(standard), [*_facts(), *profit], None, FxBook({}))
        out = compare([entry], [], today=today)
        return next(r for r in out["rows"] if r["id"] == "fcf_normalised")["values"][0]

    gap = fcf_cell("ifrs-full")
    assert gap["value"] is None
    assert gap["reason"] == "missing_input:lease_principal_paid@2023(not_tagged_ifrs_filer)"
    assert fcf_cell("us-gaap")["value"] == D(80)
