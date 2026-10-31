"""IFRS 16 from the tags: the first balance sheet with a right-of-use asset or a lease liability of
IFRS 16, when an earlier balance sheet exists, is the adoption year; an average across it carries M."""

from datetime import date
from decimal import Decimal

import pytest

from valor.basis import BASIS_LINES, STANDARD_EVENTS, basis_coverage, detect_basis_events
from valor.calc import Grid
from valor.chart import load_ifrs
from valor.model import Source
from valor.normalise import normalise
from valor.periods import ESEF_FORM
from valor.sec.facts import RawFact

CHART, MAPPING = load_ifrs()


def inst(concept, y, value, *, report=None):
    end = date(y, 12, 31)
    return RawFact(f"ifrs-full:{concept}", "EUR", None, end, Decimal(value), report or f"R{y}",
                   "20-F", end, y, "FY")


def flow(concept, y, value):
    return RawFact(f"ifrs-full:{concept}", "EUR", date(y, 1, 1), date(y, 12, 31), Decimal(value),
                   f"R{y}", "20-F", date(y, 12, 31), y, "FY")


def world(years=(2017, 2018, 2019, 2020), leases=((2019, 40), (2020, 45))):
    raw = []
    for y in years:
        raw += [flow("Revenue", y, 100), inst("Assets", y, 500 + 10 * y % 7), inst("Equity", y, 200)]
    raw += [inst("RightofuseAssets", y, v) for y, v in leases]
    result = normalise("sec:1", raw, CHART, MAPPING, years=4, source=Source.SEC_XBRL)
    return raw, result


def test_the_first_balance_sheet_with_a_right_of_use_asset_is_the_ifrs_16_year():
    raw, result = world()
    [event] = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    assert (event["id"], event["first_fiscal_year"], event["period_end"]) == ("ifrs16", 2019, "2019-12-31")
    assert event["lines"] == list(BASIS_LINES["ifrs16"])
    # the leases come onto the balance sheet, and the transition may adjust the equity (ROE carries M)
    assert {"total_assets", "lease_current", "lease_noncurrent", "rou_assets", "equity_attrib",
            "total_equity"} <= set(event["lines"])
    assert event["evidence"] == "ifrs-full:RightofuseAssets first tagged at 2019-12-31 in R2019"


def test_us_gaap_and_ifrs_each_look_for_their_own_event_only():
    raw, result = world()
    assert detect_basis_events(raw, result.labels, result.facts) == []  # us-gaap: ASC 842 only
    assert STANDARD_EVENTS == {"us-gaap": ("asc842",), "ifrs-full": ("ifrs16",)}
    assert basis_coverage(result.facts, "ifrs-full") == {"checked": ["ifrs16"], "years": [2017, 2020]}
    assert basis_coverage(result.facts)["checked"] == ["asc842"]


def test_a_history_that_starts_after_the_adoption_has_no_event_to_flag():
    raw, result = world(years=(2019, 2020))
    assert detect_basis_events(raw, result.labels, result.facts, "ifrs-full") == []


@pytest.mark.parametrize("concept", ["LeaseLiabilities", "CurrentLeaseLiabilities",
                                     "NoncurrentLeaseLiabilities"])
def test_a_lease_liability_of_ifrs_16_marks_the_year_too_and_a_zero_does_not(concept):
    raw, result = world(leases=())
    raw += [inst(concept, 2018, 0), inst(concept, 2020, 7)]
    found = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    assert [e["first_fiscal_year"] for e in found] == [2020]


def test_the_average_of_total_assets_across_the_adoption_carries_m():
    raw, result = world()
    events = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    g = Grid(result.facts, events, CHART)
    across = g.average("avg_assets", 2019, lambda y: g.v("total_assets", y), ("total_assets",))
    after = g.average("avg_assets", 2020, lambda y: g.v("total_assets", y), ("total_assets",))
    assert across.notes == ("basis_break:ifrs16@2019",) and "M" in across.mark
    assert after.notes == ()


def test_the_esef_form_counts_as_an_annual_report_for_the_register():
    raw, result = world()
    esef = [RawFact(f.concept, f.unit, f.start, f.end, f.value, f.accession, ESEF_FORM, f.filed, f.fy, f.fp)
            for f in raw]
    [event] = detect_basis_events(esef, result.labels, result.facts, "ifrs-full")
    assert event["first_fiscal_year"] == 2019


def test_the_ifrs_16_lines_are_exactly_these():
    assert BASIS_LINES["ifrs16"] == (
        "total_assets", "ppe_net", "rou_assets", "other_noncurrent_assets", "total_current_liabilities",
        "lease_current", "lease_noncurrent", "total_liabilities", "total_liabilities_and_equity",
        "equity_attrib", "total_equity")


def test_an_early_adopter_of_2018_has_its_event_in_2018():
    raw, result = world(leases=((2018, 30), (2019, 40), (2020, 45)))
    [event] = detect_basis_events(raw, result.labels, result.facts, "ifrs-full")
    assert (event["first_fiscal_year"], event["period_end"]) == (2018, "2018-12-31")


def test_a_company_with_no_lease_concept_at_all_has_no_event_and_still_a_coverage():
    raw, result = world(leases=())
    assert detect_basis_events(raw, result.labels, result.facts, "ifrs-full") == []
    assert basis_coverage(result.facts, "ifrs-full") == {"checked": ["ifrs16"], "years": [2017, 2020]}
