from rawfacts import flow, inst, run

from valor.basis import BASIS_LINES, detect_basis_events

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


def test_the_year_is_the_filers_label_not_the_calendar_year_of_the_date():
    raw = base()
    raw += [inst(LEASE, 2020, 10, end="2020-09-26", fy=2020)]
    [event] = events(raw)
    assert event["first_fiscal_year"] == 2020 and event["period_end"] == "2020-09-26"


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
