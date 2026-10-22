from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import AnalysisError
from valor.chart import load_us_gaap
from valor.fx import FxBook
from valor.interim import months_of
from valor.latest import NO_INTERIM, latest
from valor.model import Fact, Flag, Source, Status
from valor.store import Company, QuoteRow

D = Decimal
CHART, MAPPING = load_us_gaap()
TODAY = date(2022, 10, 21)
PERIODS = {  # a calendar-year company in its third quarter of 2022
    "Q": ("2022-07-01", "2022-09-30"), "PQ": ("2021-07-01", "2021-09-30"),
    "H": ("2022-01-01", "2022-06-30"), "PH": ("2021-01-01", "2021-06-30"),
    "N": ("2022-01-01", "2022-09-30"), "PN": ("2021-01-01", "2021-09-30"),
    "Q1": ("2022-01-01", "2022-03-31"), "PQ1": ("2021-01-01", "2021-03-31")}
REPORTED = {  # line -> period -> value. Cash flows are year to date only, as in a 10-Q.
    "revenue": {"Q": 120, "PQ": 100, "N": 330, "PN": 290},
    "gross_profit": {"Q": 48, "PQ": 40, "N": 130, "PN": 110},
    "cost_of_sales": {"Q": 72, "PQ": 60, "N": 200, "PN": 180},
    "ebit": {"Q": 18, "PQ": 15, "N": 50, "PN": 45},
    "net_profit_attrib": {"Q": 12, "PQ": 9, "N": 30, "PN": 28},
    "cfo": {"N": 80, "H": 50, "PN": 55, "PH": 35},
    "capex_ppe": {"N": -27, "H": -15, "PN": -21, "PH": -12}}
BALANCE = {"cash": 100, "st_debt": 20, "lt_debt": 50, "total_current_assets": 300,
           "total_current_liabilities": 150, "total_assets": 701, "total_liabilities": 399,
           "total_equity": 302, "total_liabilities_and_equity": 701}
COVER = {"status": "ok", "shares": "100", "as_of": "2022-10-15"}


def flow(line, period, value, *, fiscal_year=2022, concept=None, **detail):
    start, end = PERIODS[period]
    months = months_of(date.fromisoformat(start), date.fromisoformat(end))
    return Fact("c", line, fiscal_year, end, Source.SEC_XBRL, Status.OFFICIAL, period_start=start,
                value=D(value), unit="USD", currency="USD", document="0000000000-22-000003",
                concept=concept or f"us-gaap:{line}", flags=(Flag.INTERIM,),
                detail={"months": months, "cumulative": months > 3, "form": "10-Q",
                        "filing_fp": "Q3", "filed": "2022-08-01", **detail})


def instant(line, value, *, end="2022-09-30"):
    return Fact("c", line, 2022, end, Source.SEC_XBRL, Status.OFFICIAL, value=D(value),
                unit="USD", currency="USD", document="0000000000-22-000003",
                concept=f"us-gaap:{line}", flags=(Flag.INTERIM,),
                detail={"form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01"})


def interim(patch=None):
    """The reported world, with ``patch`` replacing a (line, period) value or dropping it (None)."""
    table = {line: dict(by) for line, by in REPORTED.items()}
    for (line, period), value in (patch or {}).items():
        if value is None:
            table[line].pop(period, None)
        else:
            table[line][period] = value
    return [flow(line, period, value) for line, by in table.items() for period, value in by.items()]


def annual(years=(2019, 2020, 2021)):
    return facts_of({
        "revenue": [350, 380, 400], "gross_profit": [140, 150, 160], "ebit": [50, 55, 60],
        "net_profit_attrib": [35, 38, 40], "cfo": [60, 65, 70], "capex_ppe": [-18, -19, -20]},
        years=list(years))


def company(**detail):
    return Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                   detail={"cover_count": COVER, "share_count_check": "ok",
                           "last_annual": {"filed": "2022-02-15"}, **detail})


def quote(price="10"):
    return QuoteRow("c", "2022-10-21T10:00:00", "manual", D(price), "USD", "2022-10-20", None,
                    {"reason": None})


def run(facts=None, *, yearly=None, comp=None, balance=True, price="10"):
    rows = interim() if facts is None else facts
    if balance:
        rows = [*rows, *(instant(line, v) for line, v in BALANCE.items())]
    return latest(comp or company(), yearly or annual(), rows, quote(price), FxBook({}), CHART,
                  MAPPING, today=TODAY)


def line(out, section, name, side="current"):
    return out[section]["lines"][name][side]


def test_without_interim_figures_the_section_is_one_line():
    out = latest(company(), annual(), [], None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out == {"company": "Synth", "currency": "USD", "available": False, "note": NO_INTERIM}
    only_a_balance = latest(company(), annual(), [instant("cash", 5)], None, FxBook({}), CHART,
                            MAPPING, today=TODAY)
    assert only_a_balance["available"] is False


def test_a_company_without_annual_figures_is_an_error():
    with pytest.raises(AnalysisError, match="no annual figures"):
        latest(company(), [], interim(), None, FxBook({}), CHART, MAPPING, today=TODAY)


def test_the_report_it_comes_from_is_named():
    out = run()
    assert out["available"] is True
    assert out["report"] == {"period_end": "2022-09-30", "fiscal_year": 2022, "months_to_date": 9,
                             "form": "10-Q", "filing_fp": "Q3", "filed": "2022-08-01",
                             "document": "0000000000-22-000003"}


def test_the_quarter_against_the_same_quarter_of_the_prior_year():
    out = run()
    assert out["quarter"]["period"] == {"months": 3, "end": "2022-09-30", "start": "2022-07-01"}
    assert out["quarter"]["prior_period"] == {"months": 3, "end": "2021-09-30",
                                              "start": "2021-07-01"}
    revenue = out["quarter"]["lines"]["revenue"]
    assert (revenue["current"]["value"], revenue["prior"]["value"]) == (D(120), D(100))
    assert revenue["change"]["value"] == D("0.2")
    assert revenue["current"]["mark"] == "✓" and revenue["current"]["flags"] == ["interim"]
    assert line(out, "quarter", "gross_profit_margin")["value"] == D("0.4")


def test_the_year_to_date_against_the_prior_year_to_date():
    out = run()
    assert out["year_to_date"]["period"]["months"] == 9
    revenue = out["year_to_date"]["lines"]["revenue"]
    assert (revenue["current"]["value"], revenue["prior"]["value"]) == (D(330), D(290))
    assert revenue["change"]["value"].quantize(D("0.000001")) == D("0.137931")  # 40 / 290
    assert out["year_to_date"]["lines"]["ebit"]["change"]["value"].quantize(D("0.0001")) == D("0.1111")


def test_a_cash_flow_quarter_is_the_difference_of_two_year_to_date_figures_and_says_so():
    out = run()
    cfo = out["quarter"]["lines"]["cfo"]
    assert (cfo["current"]["value"], cfo["prior"]["value"]) == (D(30), D(20))  # 80-50 and 55-35
    assert cfo["current"]["notes"] == ["derived:9m-6m"] and cfo["change"]["value"] == D("0.5")
    assert line(out, "quarter", "capex")["value"] == D(12)  # (-27) - (-15), spent
    assert line(out, "quarter", "capex", "prior")["value"] == D(9)
    assert line(out, "quarter", "fcf_before_split")["value"] == D(18)  # 30 - 12
    assert line(out, "quarter", "fcf_before_split", "prior")["value"] == D(11)  # 20 - 9
    assert "notes" not in line(out, "quarter", "revenue")  # a reported quarter is not derived


def test_the_quarter_is_not_derived_when_the_two_figures_come_on_different_bases():
    other = flow("cfo", "H", 50, concept="us-gaap:NetCashProvidedByUsedInContinuingOperations")
    rows = [*interim({("cfo", "H"): None}), other]
    got = line(run(rows), "quarter", "cfo")
    assert got["value"] is None and got["reason"].startswith("derived_basis_differs:concept:")


def test_the_quarter_is_not_derived_without_the_previous_year_to_date():
    out = run(interim({("cfo", "H"): None}))
    assert line(out, "quarter", "cfo")["reason"] == "derived_needs:6_months_to_date"
    assert line(out, "quarter", "cfo", "prior")["value"] == D(20)  # the prior year has both
    assert out["year_to_date"]["lines"]["cfo"]["current"]["value"] == D(80)  # as reported


def test_the_last_twelve_months_are_the_last_year_plus_the_year_to_date_minus_the_prior_one():
    ltm = run()["ltm"]
    assert ltm["period"] == {"start": "2021-10-01", "end": "2022-09-30"}
    got = {name: v["value"] for name, v in ltm["lines"].items()}
    assert got == {"revenue": D(440), "gross_profit": D(180), "ebit": D(65),
                   "net_profit_attrib": D(42), "cfo": D(95), "capex": D(26),
                   "fcf_before_split": D(69)}
    assert ltm["lines"]["revenue"]["notes"] == ["ltm:fy+ytd-prior_ytd"]
    assert ltm["lines"]["revenue"]["flags"] == ["interim"]  # unaudited figures are in it


def test_the_last_twelve_months_need_all_three_pieces():
    out = run(interim({("revenue", "PN"): None}))
    assert out["ltm"]["lines"]["revenue"]["reason"] == (
        "ltm_needs:last_fiscal_year,year_to_date,prior_year_to_date")
    assert out["ltm"]["lines"]["ebit"]["value"] == D(65)  # the other lines are not affected


def test_the_last_twelve_months_are_refused_across_a_concept_change():
    other = flow("revenue", "N", 330, concept="us-gaap:SalesRevenueNet")
    out = run([*interim({("revenue", "N"): None}), other])
    assert out["ltm"]["lines"]["revenue"]["reason"].startswith("ltm_basis_differs:concept:")
    assert out["year_to_date"]["lines"]["revenue"]["current"]["value"] == D(330)  # as reported


def test_the_last_twelve_months_are_refused_across_an_accounting_basis_break():
    event = {"id": "asc842", "first_fiscal_year": 2022, "lines": ["ebit"]}
    out = run(comp=company(basis_events=[event]))
    assert out["ltm"]["lines"]["ebit"]["reason"] == "ltm_basis_differs:basis_break:asc842"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)


def test_the_last_twelve_months_are_refused_when_the_interim_does_not_follow_the_last_annual():
    out = run(yearly=annual(years=(2018, 2019, 2020)))  # the last annual ends in 2020
    lines = out["ltm"]["lines"]
    assert lines["revenue"]["reason"] == "interim_does_not_follow_the_last_annual"
    assert all(v["value"] is None and "interim_does_not_follow_the_last_annual" in v["reason"]
               for v in lines.values())


def test_a_first_quarter_is_never_scaled_up_and_is_its_own_year_to_date():
    rows = [flow("revenue", "Q1", 105), flow("revenue", "PQ1", 95)]
    out = run(rows, balance=False)
    assert out["year_to_date"] is None and out["report"]["months_to_date"] == 3
    assert line(out, "quarter", "revenue")["value"] == D(105)
    assert out["ltm"]["lines"]["revenue"]["value"] == D(410)  # 400 + 105 - 95, not 4 x 105
    assert out["ltm"]["lines"]["cfo"]["reason"].startswith("ltm_needs:")


def test_the_balance_sheet_is_the_interim_one_and_flagged():
    sheet = run()["balance_sheet"]
    assert sheet["date"] == "2022-09-30"
    assert sheet["financial_debt"]["value"] == D(70) and sheet["liquid"]["value"] == D(100)
    assert sheet["net_debt"]["value"] == D(-30) and sheet["current_ratio"]["value"] == D(2)
    assert sheet["net_debt"]["flags"] == ["interim"]
    none = run(balance=False)["balance_sheet"]
    assert none == {"date": "2022-09-30", "reason": "no_interim_balance_sheet"}


def test_the_accounting_identities_run_on_the_interim_statements():
    results = {(i["period"], i["identity"]): i["outcome"] for i in run()["identities"]}
    assert results[("year_to_date", "bs_balance")] == "pass"
    assert results[("year_to_date", "is_gross_profit")] == "pass"  # 130 = 330 - 200
    assert results[("quarter", "is_gross_profit")] == "pass"  # 48 = 120 - 72
    assert results[("year_to_date", "cf_net_change")] == "not_checked"


def test_a_statement_that_fails_an_identity_marks_its_figures():
    rows = interim()
    broken = {**BALANCE, "total_liabilities_and_equity": 717}
    rows += [instant(name, v) for name, v in broken.items()]
    out = latest(company(), annual(), rows, None, FxBook({}), CHART, MAPPING, today=TODAY)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("year_to_date", "bs_balance")] == "fail"
    assert out["balance_sheet"]["total_assets"]["mark"] == "✓!"
    assert out["balance_sheet"]["net_debt"]["mark"] == "✓!"
    assert line(out, "quarter", "revenue")["mark"] == "✓"  # the income statement is fine


def test_the_current_price_ratios_on_the_last_twelve_months_use_the_interim_balance_sheet():
    market = run()["market"]
    assert market["market_cap"]["value"] == D(1000) and market["market_cap"]["mark"] == "Q"
    assert market["adjusted_ev"]["value"] == D(970)  # 1000 + 70 of debt - 100 of cash
    assert market["adjusted_ev"]["detail"]["lag_months"] == "0.7"
    assert market["per_cap_ltm"]["value"].quantize(D("0.0001")) == D("23.8095")  # 1000 / 42
    assert market["ev_ebit_ltm"]["value"].quantize(D("0.0001")) == D("14.9231")  # 970 / 65
    assert market["fcf_yield_ltm"]["value"].quantize(D("0.0001")) == D("0.0711")  # 69 / 970


def test_without_a_quote_the_market_ratios_say_why():
    out = latest(company(), annual(), interim(), None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out["market"]["per_cap_ltm"]["reason"] == "missing_input:price(quote_not_stored)"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)  # the rest does not depend on a price


# ---- additions of this implementation: guards the brief did not spell out ----------------------


def ambiguous_securities():
    return Fact("c", "marketable_current", 2022, "2022-09-30", Source.SEC_XBRL, Status.MISSING,
                reason="ambiguous_concept:us-gaap:MarketableSecurities", flags=(Flag.INTERIM,),
                detail={"concept": "us-gaap:MarketableSecurities"})


def test_an_ambiguous_concept_in_the_interim_balance_sheet_is_a_gap_not_a_zero():
    sheet = run([*interim(), ambiguous_securities()])["balance_sheet"]
    assert sheet["liquid"]["value"] is None
    assert "ambiguous_concept:us-gaap:MarketableSecurities" in sheet["liquid"]["reason"]
    assert sheet["net_debt"]["value"] is None and sheet["financial_debt"]["value"] == D(70)
    market = run([*interim(), ambiguous_securities()])["market"]
    assert market["adjusted_ev"]["value"] is None
    assert "ambiguous_concept" in market["ev_ebit_ltm"]["reason"]
    assert market["fcf_yield_ltm"]["detail"]["years_used"] == []


def test_the_internal_year_never_shows_in_a_reason_or_an_input():
    out = run([*interim(), ambiguous_securities()])
    assert "9999" not in str(out) and "@interim" in out["balance_sheet"]["liquid"]["reason"]


def test_a_missing_xbrl_filing_is_said_and_travels_with_the_market_figures():
    lag = {"form": "10-Q", "filed": "2022-10-18", "accession": "0000000000-22-000009",
           "report_date": "2022-09-30"}
    out = run(comp=company(xbrl_lag=lag))
    assert out["xbrl_lag"] == lag
    assert out["warnings"] == ["data from the latest filing are missing: the 10-Q filed on "
                               "2022-10-18 is not in the XBRL facts yet"]
    assert out["market"]["adjusted_ev"]["detail"]["xbrl_lag"] == lag
    assert run()["xbrl_lag"] is None and run()["warnings"] == []


def test_a_missing_xbrl_filing_is_said_even_when_no_interim_figure_is_stored():
    lag = {"form": "10-Q", "filed": "2022-10-18", "accession": "a", "report_date": "2022-09-30"}
    out = latest(company(xbrl_lag=lag), annual(), [], None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out["available"] is False and out["xbrl_lag"] == lag
    assert "is not in the XBRL facts yet" in out["warnings"][0]


def test_the_multiples_of_a_non_positive_enterprise_value_are_not_meaningful():
    rows = [*interim(), *(instant(n, v) for n, v in {**BALANCE, "cash": 400,
                                                     "total_assets": 1001,
                                                     "total_liabilities_and_equity": 1001,
                                                     "total_equity": 602}.items())]
    out = latest(company(), annual(), rows, quote("0.5"), FxBook({}), CHART, MAPPING, today=TODAY)
    market = out["market"]
    assert market["adjusted_ev"]["value"] == D(-280)  # 50 + 70 - 400
    assert market["ev_ebit_ltm"]["reason"] == "denominator<=0:adjusted_ev"
    assert market["fcf_yield_ltm"]["reason"] == "denominator<=0:adjusted_ev"
    assert market["fcf_yield_ltm"]["detail"]["years_used"] == []
    assert any(w.startswith("EV <= 0") for w in out["warnings"])
    assert market["per_cap_ltm"]["value"] == D(50) / D(42)  # not tied to the EV


def test_a_prior_period_five_days_off_the_calendar_is_still_the_comparable_one():
    shifted = [flow("revenue", "Q", 120), flow("revenue", "N", 330), flow("revenue", "PQ", 100),
               flow("revenue", "PN", 290)]
    shifted[2] = replace(shifted[2], period_end="2021-09-25")  # a 52-week year
    shifted[3] = replace(shifted[3], period_end="2021-09-25")
    out = run(shifted, balance=False)
    assert line(out, "quarter", "revenue", "prior")["value"] == D(100)
    assert out["quarter"]["prior_period"]["end"] == "2021-09-25"  # the real end, not the nominal
    assert out["ltm"]["period"] == {"start": "2021-09-26", "end": "2022-09-30"}


def test_a_prior_period_eight_days_off_is_not_the_comparable_one():
    far = replace(flow("revenue", "PQ", 100), period_end="2021-09-22")
    out = run([flow("revenue", "Q", 120), far], balance=False)
    assert line(out, "quarter", "revenue", "prior")["reason"] == "not_reported_in_period"


def test_a_figure_stored_without_a_value_shows_its_own_reason_in_the_last_twelve_months():
    blank = Fact("c", "revenue", 2022, "2022-09-30", Source.SEC_XBRL, Status.CONFLICT,
                 period_start="2022-01-01", reason="conflict:concepts", flags=(Flag.INTERIM,),
                 detail={"months": 9, "cumulative": True})
    out = run([*interim({("revenue", "N"): None}), blank])
    reason = out["ltm"]["lines"]["revenue"]["reason"]
    assert "conflict:concepts" in reason and "concept:None" not in reason


def test_the_cash_roll_identity_is_not_checked_in_the_interim_and_the_note_says_so():
    out = run()
    roll = [i for i in out["identities"] if i["identity"] == "cf_cash_roll"]
    assert roll and all(i["outcome"] == "not_checked" for i in roll)
    assert "cf_cash_roll" in out["note"]


def test_the_report_is_the_newest_filing_that_gives_the_period_end():
    amended = flow("net_profit_attrib", "N", 30, filed="2022-09-01", form="10-Q/A")
    amended = replace(amended, document="0000000000-22-000007")
    out = run([*interim({("net_profit_attrib", "N"): None}), amended])
    assert out["report"]["document"] == "0000000000-22-000007"
    assert (out["report"]["form"], out["report"]["filed"]) == ("10-Q/A", "2022-09-01")
