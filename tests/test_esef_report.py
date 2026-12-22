"""Reading an xBRL-JSON report: plain numeric facts of the reporting entity, inclusive period ends,
nulls left out, repeats collapsed or kept as a conflict, the true fiscal end and its label, and the
parent-only or untagged report told apart from the consolidated one."""

import json
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from esef_support import LEI, NAMESPACES, fact, statements, xbrl_json, year

from valor.esef.report import (
    CONSOLIDATED,
    PARENT_ONLY,
    UNTAGGED,
    ReportError,
    fiscal_year_label,
    read_report,
)
from valor.periods import ESEF_FORM


def test_the_plain_numeric_facts_become_raw_facts_of_one_annual_report():
    body = xbrl_json(statements(2025, revenue=1000, assets=5000, comparative={"revenue": 900,
                                                                             "assets": 4800}))
    report = read_report(body, filing_id="529900EJEMPLOIND0044-2025-12-31-ESEF-ES-0")
    assert (report.lei, report.kind, report.fiscal_end, report.fiscal_year) == (
        LEI, CONSOLIDATED, date(2025, 12, 31), 2025)
    revenue = {f.end: f for f in report.facts if f.concept == "ifrs-full:Revenue"}
    latest = revenue[date(2025, 12, 31)]
    assert (latest.start, latest.value, latest.unit) == (date(2025, 1, 1), Decimal("1000000000"), "EUR")
    assert (latest.form, latest.fy, latest.accession) == (ESEF_FORM, 2025, report.filing_id)
    assert {f.filed for f in report.facts} == {date(2025, 12, 31)}  # ranked by the report's year end
    assert revenue[date(2024, 12, 31)].value == Decimal("900000000")


def test_an_instant_and_a_year_ending_in_january_are_read_with_inclusive_ends():
    start, end = year(2025, 1, 31)
    body = xbrl_json([fact("ifrs-full:Revenue", 39864, end, start=start),
                      fact("ifrs-full:Assets", 5, end)])
    report = read_report(body, filing_id="x")
    assert report.fiscal_end == date(2025, 1, 31) and report.fiscal_year == 2024
    assets = next(f for f in report.facts if f.concept == "ifrs-full:Assets")
    assert (assets.start, assets.end) == (None, date(2025, 1, 31))
    assert '"2025-02-01T00:00:00"' in body.decode()  # the file itself holds the exclusive end


@pytest.mark.parametrize(("end", "label"), [(date(2025, 1, 31), 2024), (date(2025, 3, 31), 2024),
                                            (date(2025, 4, 30), 2025), (date(2025, 6, 30), 2025),
                                            (date(2025, 8, 31), 2025), (date(2025, 12, 31), 2025)])
def test_the_fiscal_year_label_is_the_year_of_the_end_minus_one_in_its_first_quarter(end, label):
    assert fiscal_year_label(end) == label


def test_the_fiscal_end_ignores_short_contexts_ending_later_than_the_year():
    start, end = year(2025)
    dividend_day = date(2026, 2, 12)  # Unilever: a one-day context on the date the API calls the end
    body = xbrl_json([fact("ifrs-full:Revenue", 1, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:DividendsPaid", 1, dividend_day, start=dividend_day)])
    assert read_report(body, filing_id="x").fiscal_end == end


def test_the_fiscal_end_ignores_periods_of_several_years():
    """A three-year vesting period of a share plan (a dimensional fact) is not the report's year."""
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 1, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:NumberOfInstrumentsGranted", 5, date(2027, 12, 31),
                           start=date(2025, 1, 1), unit="xbrli:shares",
                           **{"ifrs-full:ClassesOfSharebasedPaymentArrangementsAxis": "ejm:PlanMember"})])
    report = read_report(body, filing_id="x")
    assert (report.fiscal_end, report.fiscal_year) == (end, 2025)


def test_a_report_with_no_annual_period_is_refused():
    body = xbrl_json([fact("ifrs-full:Assets", 1, date(2025, 12, 31))])
    with pytest.raises(ReportError, match="not an annual report") as caught:
        read_report(body, filing_id="x")
    assert caught.value.code == "no_annual_period"


def test_nulls_are_counted_never_read_and_text_facts_are_left_out():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:CostOfSales", None, end, start=start),
                      fact("ifrs-full:DescriptionOfAccountingPolicyForLeasesExplanatory", "<p>text</p>",
                           end, start=start, unit=None, decimals=None)])
    report = read_report(body, filing_id="x")
    assert report.null_facts == 1
    assert {f.concept for f in report.facts} == {"ifrs-full:Revenue", "ifrs-full:Assets"}


def test_repeated_facts_collapse_as_decimals_and_two_values_are_both_kept():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", "1.20", end, start=start),
                      fact("ifrs-full:Revenue", "1.2", end, start=start),
                      fact("ifrs-full:Assets", "7", end), fact("ifrs-full:Assets", "8", end)])
    report = read_report(body, filing_id="x")
    assert [f.value for f in report.facts if f.concept == "ifrs-full:Revenue"] == [Decimal("1.2")]
    assert sorted(f.value for f in report.facts if f.concept == "ifrs-full:Assets") == [7, 8]
    assert report.conflicting == 1


def test_dimensional_facts_and_other_entities_are_never_lines():
    start, end = year(2025)
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("ifrs-full:Revenue", 4, end, start=start,
                           **{"ifrs-full:SegmentsAxis": "ejm:RetailMember"}),
                      fact("ifrs-full:Revenue", 99, end, start=start, lei="529900OTRAENTIDAD094")])
    report = read_report(body, filing_id="x")
    assert [f.value for f in report.facts if f.concept == "ifrs-full:Revenue"] == [Decimal("10")]
    assert report.dimensional == 1


def test_units_and_prefixes_are_read_by_namespace_not_by_name():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "ifrs": NAMESPACES["ifrs-full"], "cur": NAMESPACES["iso4217"]}
    del namespaces["ifrs-full"]
    body = xbrl_json([fact("ifrs:Revenue", 10, end, start=start, unit="cur:EUR"),
                      fact("ifrs:Assets", 1, end, unit="cur:EUR"),
                      fact("ifrs:BasicEarningsLossPerShare", "0.5", end, start=start,
                           unit="cur:EUR/xbrli:shares"),
                      fact("ejm:NetSales", 9, end, start=start, unit="cur:EUR")], namespaces)
    report = read_report(body, filing_id="x")
    assert {(f.concept, f.unit) for f in report.facts} == {
        ("ifrs-full:Revenue", "EUR"), ("ifrs-full:Assets", "EUR"),
        ("ifrs-full:BasicEarningsLossPerShare", "EUR/shares"), ("ejm:NetSales", "EUR")}
    assert report.prefixes == {"ejm": NAMESPACES["ejm"]}


def test_a_company_namespace_under_a_standard_prefix_is_never_read_as_standard():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "dei": "http://www.ejemplo-industrial.example/dei"}
    body = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 1, end),
                      fact("dei:Revenue", 99, end, start=start)], namespaces)
    report = read_report(body, filing_id="x")
    assert all(not f.concept.startswith("dei:") for f in report.facts)
    assert report.unreadable and report.unreadable[0].startswith("dei:Revenue")


def test_a_report_without_a_tagged_balance_sheet_is_parent_only_or_untagged():
    start, end = year(2025)
    separate = {"ifrs-full:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs-full:SeparateMember"}
    parent = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start, **separate),
                        fact("ifrs-full:Assets", 5, end, **separate),
                        fact("ifrs-full:DividendsPaid", 1, end, start=start)])
    assert read_report(parent, filing_id="x").kind == PARENT_ONLY
    bare = xbrl_json([fact("ifrs-full:Revenue", 10, end, start=start)])
    assert read_report(bare, filing_id="x").kind == UNTAGGED


@pytest.mark.parametrize("body", [b"not json", b"{}", b'{"documentInfo": {"namespaces": {}}, "facts": []}'])
def test_a_body_that_is_not_xbrl_json_is_a_report_error(body):
    with pytest.raises(ReportError) as caught:
        read_report(body, filing_id="x")
    assert caught.value.code in ("not_xbrl_json", "no_lei")


def test_the_separate_member_is_read_by_namespace_whatever_the_prefix():
    start, end = year(2025)
    namespaces = {**NAMESPACES, "ifrs": NAMESPACES["ifrs-full"]}
    del namespaces["ifrs-full"]
    separate = {"ifrs:ConsolidatedAndSeparateFinancialStatementsAxis": "ifrs:SeparateMember"}
    body = xbrl_json([fact("ifrs:Revenue", 10, end, start=start, **separate),
                      fact("ifrs:Assets", 5, end, **separate)], namespaces)
    assert read_report(body, filing_id="x").kind == PARENT_ONLY


def _raw(facts, namespaces=None):
    return json.dumps({"documentInfo": {"namespaces": NAMESPACES if namespaces is None else namespaces},
                       "facts": {f"f-{i}": f for i, f in enumerate(facts, start=1)}}).encode()


@pytest.mark.parametrize("dimensions", [[1], None, "text", 5])
def test_a_fact_whose_dimensions_are_not_an_object_is_skipped_never_an_error(dimensions):
    start, end = year(2025)
    good = [fact("ifrs-full:Revenue", 10, end, start=start), fact("ifrs-full:Assets", 5, end)]
    report = read_report(_raw(good + [{"value": "1", "dimensions": dimensions}]), filing_id="x")
    assert [f.concept for f in report.facts] == ["ifrs-full:Assets", "ifrs-full:Revenue"]
    assert report.unreadable == ["a fact: its dimensions are not an object, skipped"]
    with pytest.raises(ReportError) as caught:
        read_report(_raw([{"value": "1", "dimensions": dimensions}]), filing_id="x")
    assert caught.value.code == "no_lei"


@pytest.mark.parametrize("value", [5, None, ["x"]])
def test_a_namespace_that_is_not_a_string_is_a_report_error(value):
    start, end = year(2025)
    body = _raw([fact("ifrs-full:Revenue", 10, end, start=start)], {**NAMESPACES, "ifrs-full": value})
    with pytest.raises(ReportError) as caught:
        read_report(body, filing_id="x")
    assert caught.value.code == "not_xbrl_json"


def test_a_period_before_the_calendar_is_unreadable_never_an_overflow():
    start, end = year(2025)
    odd = fact("ifrs-full:Revenue", 7, end, start=start)
    odd["dimensions"]["period"] = "0001-01-01T00:00:00"
    report = read_report(_raw([fact("ifrs-full:Revenue", 10, end, start=start), odd]), filing_id="x")
    assert [f.value for f in report.facts] == [Decimal(10)]
    assert len(report.unreadable) == 1 and "OverflowError" in report.unreadable[0]
    only = fact("ifrs-full:Assets", 1, end)
    only["dimensions"]["period"] = "0001-01-01T00:00:00"
    with pytest.raises(ReportError) as caught:
        read_report(_raw([only]), filing_id="x")
    assert caught.value.code == "no_annual_period"


def test_a_fact_with_a_null_unit_is_not_numeric():
    start, end = year(2025)
    text = fact("ifrs-full:Revenue", "hello", end, start=start)
    text["dimensions"]["unit"] = None
    body = _raw([fact("ifrs-full:Assets", 5, end), fact("ifrs-full:Revenue", 10, end, start=start), text])
    report = read_report(body, filing_id="x")
    assert [f.value for f in report.facts if f.concept == "ifrs-full:Revenue"] == [Decimal(10)]
    assert not any(f.unit == "None" for f in report.facts)
    assert report.unreadable == ["ifrs-full:Revenue: its unit is null, skipped"]


@pytest.mark.parametrize("days,annual", [(299, False), (300, True), (400, True), (401, False)])
def test_the_annual_window_is_300_to_400_days_inclusive(days, annual):
    end = date(2025, 12, 31)
    body = xbrl_json([fact("ifrs-full:Revenue", 1, end, start=end - timedelta(days=days - 1))])
    if annual:
        assert read_report(body, filing_id="x").fiscal_end == end
    else:
        with pytest.raises(ReportError) as caught:
            read_report(body, filing_id="x")
        assert caught.value.code == "no_annual_period"


# ---------------------------------------------------------------- restated balances

INSUR = Path(__file__).parent / "golden" / "esef" / "INSUR" / "cache"
AXIS = "ifrs-full:RetrospectiveApplicationAndRetrospectiveRestatementAxis"
POLICY = "ifrs-full:IncreaseDecreaseDueToChangesInAccountingPolicyAndCorrectionsOfPriorPeriodErrorsMember"
STATED = "ifrs-full:PreviouslyStatedMember"
CLOSE = date(2024, 12, 31)
# A whole restated balance (millions): 50 + 50 + 100 = 200.
WHOLE = {"CurrentLiabilities": 50, "NoncurrentLiabilities": 50, "Equity": 100, "Assets": 200,
         "InvestmentProperty": 120, "CashAndCashEquivalents": 20}


def _restated_report(column=None, *, plain=None, member=POLICY, extra=()):
    """A 2025 report that gives the balance of 2024 again, under the restatement axis."""
    column = WHOLE if column is None else column
    plain = {"Equity": 100, "CashAndCashEquivalents": 20} if plain is None else plain
    body = statements(2025, revenue=1000, assets=5000)
    body += [fact(f"ifrs-full:{name}", value * 10**6, CLOSE) for name, value in plain.items()]
    body += [fact(f"ifrs-full:{name}", value * 10**6, CLOSE, **{AXIS: member})
             for name, value in column.items()]
    return read_report(xbrl_json([*body, *extra]), filing_id="x")


def _recovered(report) -> dict:
    return {day: {f.concept.removeprefix("ifrs-full:"): f.value / 10**6 for f in facts}
            for day, facts in report.restated.items()}


def test_a_whole_restated_balance_is_handed_over_apart_from_the_plain_facts():
    report = _restated_report()
    # what is also reported plain stays plain: the plain fact wins
    assert _recovered(report) == {CLOSE: {"CurrentLiabilities": 50, "NoncurrentLiabilities": 50,
                                          "Assets": 200, "InvestmentProperty": 120}}
    assert not report.unproven
    assert all((f.end, f.start, f.filed) == (CLOSE, None, date(2025, 12, 31)) for f in report.restated[CLOSE])
    assert not any(f.concept == "ifrs-full:CurrentLiabilities" for f in report.facts)


def test_the_total_of_assets_may_come_from_the_plain_facts():
    column = {k: v for k, v in WHOLE.items() if k != "Assets"}
    report = _restated_report(column, plain={"Equity": 100, "Assets": 200})
    assert "CurrentLiabilities" in _recovered(report)[CLOSE]


def test_a_plain_fact_that_differs_by_one_unit_still_reads_the_column():
    report = _restated_report(plain={"Equity": 101, "CashAndCashEquivalents": 20})
    assert "Equity" not in _recovered(report)[CLOSE] and _recovered(report)[CLOSE]["Assets"] == 200


@pytest.mark.parametrize("case", [
    # a column of adjustments that balances, beside the plain whole balance
    {"column": {"CurrentLiabilities": 10, "NoncurrentLiabilities": 15, "Equity": 75, "Assets": 100,
                "InvestmentProperty": 100}, "plain": {"Equity": 100}},
    {"plain": {"CashAndCashEquivalents": 20}},  # neither Equity nor Assets plain
    {"member": STATED},
    {"column": {k: v for k, v in WHOLE.items() if k != "Assets"}},  # no total of assets anywhere
    {"column": {**WHOLE, "NoncurrentLiabilities": 60}},  # the sum fails
    {"column": {k: v for k, v in WHOLE.items() if k != "CurrentLiabilities"}},
    {"plain": {"Equity": 100, "CashAndCashEquivalents": 25}},  # another concept both ways disagrees
], ids=["adjustments", "no_plain_total", "previously_stated", "no_assets", "sum", "no_current",
        "disagrees"])
def test_a_column_that_does_not_prove_a_whole_balance_is_not_read(case):
    assert _restated_report(**case).restated == {}


def test_a_second_dimension_on_a_fact_takes_it_out_of_the_column():
    column = {k: v for k, v in WHOLE.items() if k != "CurrentLiabilities"}
    other = {AXIS: POLICY, "ifrs-full:SegmentsAxis": "ejm:HomesMember"}
    extra = [fact("ifrs-full:CurrentLiabilities", 50 * 10**6, CLOSE, **other)]
    assert _restated_report(column, extra=extra).restated == {}


def test_two_members_that_pass_for_a_date_are_neither_read():
    second = [fact(f"ifrs-full:{name}", value * 10**6, CLOSE, **{AXIS: "ejm:OtherRestatementMember"})
              for name, value in WHOLE.items()]
    assert _restated_report(extra=second).restated == {}


def test_the_date_of_a_change_that_is_not_proved_is_said():
    report = _restated_report({**WHOLE, "NoncurrentLiabilities": 60})
    assert report.unproven == frozenset({CLOSE})
    without = {k: v for k, v in WHOLE.items() if k != "InvestmentProperty"}
    assert _restated_report({**without, "NoncurrentLiabilities": 60}).unproven == frozenset({CLOSE})
    assert not _restated_report({**WHOLE, "NoncurrentLiabilities": 60}, member=STATED).unproven


def test_a_column_of_equity_alone_is_a_trace_and_not_an_unproved_balance():
    report = _restated_report({"Equity": 3}, plain={})
    assert (report.unproven, report.traced) == (frozenset(), frozenset({CLOSE}))


def test_the_sum_of_a_restated_balance_is_exact():
    assert _restated_report({**WHOLE, "NoncurrentLiabilities": 51}).restated == {}


def test_the_unit_of_a_figure_is_the_one_its_decimals_say():
    column = {**WHOLE, "Equity": 101, "Assets": 201}
    plain = [fact("ifrs-full:Equity", 100 * 10**6, CLOSE, decimals=-3)]  # exact to the thousand
    assert _restated_report(column, plain={}, extra=plain).restated == {}


def test_the_frozen_insur_report_of_2025_gives_three_restated_balances():
    reports = [read_report(path.read_bytes(), filing_id=path.stem)
               for path in sorted(INSUR.glob("*.body")) if b'"documentInfo"' in path.read_bytes()]
    newest = max(reports, key=lambda r: r.fiscal_year)
    found = _recovered(newest)
    assert sorted(found) == [date(2023, 12, 31), date(2024, 12, 31), date(2025, 12, 31)]
    assert sum(len(facts) for facts in newest.restated.values()) == 135
    assert not newest.unproven
    close = found[date(2025, 12, 31)]
    millions = (close["EquityAttributableToOwnersOfParent"], close["CurrentLiabilities"])
    assert millions == (Decimal("275.306"), Decimal("181.806"))
    assert "Equity" not in found[date(2023, 12, 31)]  # the plain 235,728 wins over the column's 235,727
    assert all(not r.restated for r in reports if r is not newest)
