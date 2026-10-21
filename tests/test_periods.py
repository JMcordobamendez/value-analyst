from datetime import date, timedelta

from valor.periods import (
    build_year_labels,
    is_annual_duration,
    is_annual_form,
)
from valor.sec.facts import RawFact

D = date.fromisoformat


def flow(concept, start, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", D(start), D(end), val, accn, form, D(filed), fy, "FY")


def inst(concept, end, val, accn, fy, filed, form="10-K"):
    return RawFact(f"us-gaap:{concept}", "USD", None, D(end), val, accn, form, D(filed), fy, "FY")


# Acme's fiscal year ends 30 September. Each 10-K carries its own fy on EVERY fact,
# including the comparative columns (the trap this module exists for).
FACTS = [
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2017-10-01", "2018-09-30", 1, "A19", 2019, "2019-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2018-10-01", "2019-09-30", 1, "A20", 2020, "2020-11-01"),
    flow("Revenues", "2020-10-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2019-10-01", "2020-09-30", 1, "A21", 2021, "2021-11-01"),
    flow("Revenues", "2021-04-01", "2021-09-30", 1, "A21", 2021, "2021-11-01"),  # 6 months
    inst("Assets", "2021-09-30", 1, "A21", 2021, "2021-11-01"),
    inst("Assets", "2021-06-30", 1, "Q3", 2021, "2021-08-01", form="10-Q"),
]


def test_comparative_columns_get_their_own_year_not_the_filings():
    labels = build_year_labels(FACTS)
    assert labels.label(D("2021-09-30")) == (2021, False)
    assert labels.label(D("2020-09-30")) == (2020, False)  # fy=2021 on the fact is ignored
    assert labels.label(D("2019-09-30")) == (2019, False)


def test_period_with_no_annual_filing_of_its_own_is_derived_and_flagged():
    labels = build_year_labels(FACTS)
    # FY2018 only exists as a comparative: labelled from the nearest known year
    assert labels.label(D("2018-09-30")) == (2018, True)
    assert labels.label(D("2016-09-30")) == (2016, True)


def test_annual_ends_exclude_partial_periods_and_other_forms():
    labels = build_year_labels(FACTS)
    assert D("2021-09-30") in labels.annual_ends
    assert D("2021-06-30") not in labels.annual_ends  # a 10-Q instant


def test_52_53_week_years_count_as_annual():
    assert is_annual_duration(D("2019-09-30"), D("2020-09-27")) is True  # 364 days
    assert is_annual_duration(D("2019-09-30"), D("2020-10-04")) is True  # 371 days
    assert is_annual_duration(D("2020-01-01"), D("2020-06-30")) is False
    assert is_annual_duration(D("2017-10-01"), D("2019-09-30")) is False  # two years
    assert is_annual_duration(None, D("2020-09-30")) is False


def test_annual_duration_bounds_are_350_to_380_days_inclusive():
    start = D("2020-01-01")
    for days, expected in ((349, False), (350, True), (380, True), (381, False)):
        assert is_annual_duration(start, start + timedelta(days=days)) is expected, days
    # a 10-KT transition period (here nine months) is not a year
    assert is_annual_duration(D("2020-01-01"), D("2020-09-30")) is False


def test_amendments_are_annual_forms_but_do_not_define_labels():
    assert is_annual_form("10-K/A") and is_annual_form("20-F") and not is_annual_form("10-Q")
    amended = FACTS + [flow("Revenues", "2019-10-01", "2020-09-30", 2, "A20A", 2099,
                            "2021-01-15", form="10-K/A")]
    assert build_year_labels(amended).label(D("2020-09-30")) == (2020, False)


def test_without_any_annual_filing_labels_fall_back_to_the_period_end_year():
    assert build_year_labels([]).label(D("2020-09-30")) == (2020, True)
