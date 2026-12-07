"""A lease principal an IFRS filer does not tag is a gap from 2019-12-31 on, never a zero."""

from decimal import Decimal

from metric_support import C, grid

from valor.metrics.capex import fcf_simple, lease_principal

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
