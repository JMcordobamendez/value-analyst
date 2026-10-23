import pytest
from rawfacts import flow, inst, run

from valor.basis import BASIS_LINES, basis_coverage, detect_basis_events

LEASE = "OperatingLeaseRightOfUseAsset"


def base(years=(2018, 2019, 2020, 2021)):
    raw = []
    for y in years:
        raw += [flow("Revenues", y, 100), inst("Assets", y, 500)]
    return raw


def events(raw):
    result = run(raw)
    return detect_basis_events(raw, result.labels, result.facts)


def test_the_first_year_with_operating_leases_on_the_balance_sheet_is_the_asc_842_year():
    raw = base() + [inst(LEASE, 2020, 10), inst(LEASE, 2021, 11),
                    inst("OperatingLeaseLiabilityNoncurrent", 2019, 9)]
    [event] = events(raw)
    assert (event["id"], event["first_fiscal_year"], event["period_end"]) == (
        "asc842", 2019, "2019-09-30")
    assert event["lines"] == list(BASIS_LINES["asc842"])
    assert "us-gaap:OperatingLeaseLiabilityNoncurrent" in event["evidence"]
    assert "A2019" in event["evidence"]


def test_a_52_week_year_ending_on_a_different_day_is_still_that_years_balance_sheet():
    raw = base((2018, 2019, 2021))
    raw += [flow("Revenues", 2020, 100, end="2020-09-26"), inst("Assets", 2020, 500, end="2020-09-26"),
            inst(LEASE, 2020, 10, end="2020-09-26")]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2020 and event["period_end"] == "2020-09-26"


def test_the_year_is_the_filers_label_not_the_calendar_year_of_the_date():
    """Fiscal 2019 ends on 1 February 2020: the label is 2019, the calendar year 2020."""
    raw = []
    for y, (start, end) in {2017: ("2017-02-05", "2018-02-03"), 2018: ("2018-02-04", "2019-02-02"),
                            2019: ("2019-02-03", "2020-02-01")}.items():
        raw += [flow("Revenues", y, 100, start=start, end=end),
                inst("Assets", y, 500, end=end)]
    raw += [inst(LEASE, 2019, 10, end="2020-02-01")]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2019 and event["period_end"] == "2020-02-01"


def test_a_lease_fact_dated_at_adoption_not_at_a_balance_sheet_end_does_not_shift_the_year():
    raw = base() + [inst(LEASE, 2019, 10, end="2019-01-01"), inst(LEASE, 2019, 11)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2019 and event["period_end"] == "2019-09-30"


@pytest.mark.parametrize("concept", ["OperatingLeaseRightOfUseAsset", "OperatingLeaseLiability",
                                     "OperatingLeaseLiabilityNoncurrent",
                                     "OperatingLeaseLiabilityCurrent"])
def test_each_of_the_four_asc_842_concepts_alone_shows_the_adoption(concept):
    [event] = events(base() + [inst(concept, 2020, 10)])
    assert event["first_fiscal_year"] == 2020
    assert f"us-gaap:{concept}" in event["evidence"]


def test_the_coverage_says_what_was_checked_and_over_which_years():
    result = run(base())
    assert basis_coverage(result.facts) == {"checked": ["asc842"], "years": [2018, 2021]}
    assert basis_coverage([]) == {"checked": ["asc842"], "years": None}


def test_no_operating_lease_tags_means_no_event():
    assert events(base()) == []


def test_a_company_whose_first_year_is_already_on_the_new_basis_has_nothing_to_break():
    raw = base((2020, 2021)) + [inst(LEASE, 2020, 10), inst(LEASE, 2021, 11)]
    assert events(raw) == []


def test_only_annual_reports_count_not_an_8k_or_a_10q():
    raw = base() + [inst(LEASE, 2019, 10, form="8-K"), inst(LEASE, 2019, 10, form="10-Q"),
                    inst(LEASE, 2021, 11)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2021


def test_the_lines_the_event_names_are_chart_lines_that_hold_leases_inside():
    from valor.chart import load_chart

    ids = set(load_chart().ids())
    assert set(BASIS_LINES["asc842"]) <= ids
    assert {"total_assets", "total_liabilities", "total_current_liabilities"} <= set(
        BASIS_LINES["asc842"])
    assert "equity_attrib" not in BASIS_LINES["asc842"]


def test_coverage_years_are_those_with_a_balance_sheet_not_those_with_any_line():
    raw = [flow("Revenues", y, 100) for y in range(2017, 2022)]
    raw += [inst("Assets", y, 500) for y in (2019, 2020, 2021)]
    assert basis_coverage(run(raw).facts)["years"] == [2019, 2021]


def test_a_lease_tag_at_zero_is_not_the_adoption_year():
    """Micron tags a zero lease amount a year before it adopts ASC 842."""
    raw = base() + [inst(LEASE, 2019, 0), inst("OperatingLeaseLiabilityCurrent", 2019, 0),
                    inst(LEASE, 2020, 10)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2020 and "OperatingLeaseRightOfUseAsset" in event["evidence"]
    assert events(base() + [inst(LEASE, 2019, 0)]) == []  # only zeros: nothing was adopted
