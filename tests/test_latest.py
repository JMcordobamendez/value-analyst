import json
import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, facts_of
from realestate_support import OWNER, of_kind

from valor.analysis import AnalysisError
from valor.chart import load_us_gaap
from valor.fx import FxBook
from valor.interim import months_of
from valor.latest import NO_INTERIM, NO_INTERIM_STORED, latest
from valor.model import Fact, Flag, Source, Status
from valor.store import Company, QuoteRow

D = Decimal
CHART, MAPPING = load_us_gaap()
TODAY = date(2022, 10, 21)
PERIODS = {  # a calendar-year company in its third quarter of 2022
    "Q": ("2022-07-01", "2022-09-30"), "PQ": ("2021-07-01", "2021-09-30"),
    "H": ("2022-01-01", "2022-06-30"), "PH": ("2021-01-01", "2021-06-30"),
    "N": ("2022-01-01", "2022-09-30"), "PN": ("2021-01-01", "2021-09-30"),
    "Q1": ("2022-01-01", "2022-03-31"), "PQ1": ("2021-01-01", "2021-03-31"),
    "Q2": ("2022-04-01", "2022-06-30"), "PQ2": ("2021-04-01", "2021-06-30")}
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


def flow(line, period, value, *, fiscal_year=None, concept=None, **detail):
    start, end = PERIODS[period]
    fiscal_year = fiscal_year or (2021 if period.startswith("P") else 2022)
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


def run(facts=None, *, yearly=None, comp=None, balance=True, price="10", sheet=None):
    rows = interim() if facts is None else facts
    if balance:
        rows = [*rows, *(instant(line, v) for line, v in (sheet or BALANCE).items())]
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


def test_a_property_company_without_interim_figures_is_told_that_none_is_stored():
    owner = latest(of_kind(company(), OWNER), annual(), [], None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert owner["note"] == NO_INTERIM_STORED
    assert "stored" in NO_INTERIM_STORED  # it does not say that the company published none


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
    assert got["value"] is None and got.get("reason", "").startswith("derived_basis_differs:concept:")


def test_the_quarter_is_not_derived_without_the_previous_year_to_date():
    out = run(interim({("cfo", "H"): None}))
    assert line(out, "quarter", "cfo").get("reason") == "derived_needs:6_months_to_date"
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
    assert out["ltm"]["lines"]["revenue"].get("reason") == (
        "ltm_needs:prior_year_to_date")
    assert out["ltm"]["lines"]["ebit"]["value"] == D(65)  # the other lines are not affected


def test_the_last_twelve_months_are_refused_across_a_concept_change():
    other = flow("revenue", "N", 330, concept="us-gaap:SalesRevenueNet")
    out = run([*interim({("revenue", "N"): None}), other])
    assert out["ltm"]["lines"]["revenue"].get("reason", "").startswith("ltm_basis_differs:concept:")
    assert out["year_to_date"]["lines"]["revenue"]["current"]["value"] == D(330)  # as reported


def test_the_last_twelve_months_are_refused_across_an_accounting_basis_break():
    event = {"id": "asc842", "first_fiscal_year": 2022, "lines": ["ebit"]}
    out = run(comp=company(basis_events=[event]))
    assert out["ltm"]["lines"]["ebit"].get("reason") == "ltm_basis_differs:basis_break:asc842"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)


def test_the_last_twelve_months_are_refused_when_the_interim_does_not_follow_the_last_annual():
    out = run(yearly=annual(years=(2018, 2019, 2020)))  # the last annual ends in 2020
    lines = out["ltm"]["lines"]
    assert lines["revenue"].get("reason") == "interim_does_not_follow_the_last_annual"
    assert all(v["value"] is None and "interim_does_not_follow_the_last_annual" in v.get("reason", "")
               for v in lines.values())


def test_a_first_quarter_is_never_scaled_up_and_is_its_own_year_to_date():
    rows = [flow("revenue", "Q1", 105), flow("revenue", "PQ1", 95)]
    out = run(rows, balance=False)
    assert out["year_to_date"] is None and out["report"]["months_to_date"] == 3
    assert line(out, "quarter", "revenue")["value"] == D(105)
    assert out["ltm"]["lines"]["revenue"]["value"] == D(410)  # 400 + 105 - 95, not 4 x 105
    assert out["ltm"]["lines"]["cfo"].get("reason", "").startswith("ltm_needs:")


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


def test_the_prior_year_columns_pass_the_identities_too():
    results = {(i["period"], i["identity"]): i["outcome"] for i in run()["identities"]}
    assert results[("prior_year_to_date", "is_gross_profit")] == "pass"  # 110 = 290 - 180
    assert results[("prior_quarter", "is_gross_profit")] == "pass"  # 40 = 100 - 60


def test_a_prior_year_to_date_that_fails_an_identity_marks_its_figures_and_the_ltm():
    out = run(interim({("gross_profit", "PN"): 150}))  # 290 - 180 is 110
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("prior_year_to_date", "is_gross_profit")] == "fail"
    assert results[("year_to_date", "is_gross_profit")] == "pass"
    assert line(out, "year_to_date", "gross_profit", "prior")["mark"] == "✓!"
    assert line(out, "year_to_date", "revenue", "prior")["mark"] == "✓!"  # its statement fails
    assert line(out, "year_to_date", "gross_profit")["mark"] == "✓"
    ltm = out["ltm"]["lines"]["gross_profit"]
    assert ltm["status"] == "official_inconsistent" and ltm["mark"] == "✓!"
    assert line(out, "quarter", "gross_profit", "prior")["mark"] == "✓"  # another period


def test_a_prior_year_that_ends_a_few_days_off_is_still_checked():
    # a 52/53-week year moves its period ends by up to a week (SAME_PERIOD_DAYS)
    rows = [replace(f, period_end="2021-10-02") if f.period_end == "2021-09-30" and
            f.detail["months"] == 9 else f for f in interim({("gross_profit", "PN"): 150})]
    out = run(rows)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("prior_year_to_date", "is_gross_profit")] == "fail"
    assert line(out, "year_to_date", "gross_profit", "prior")["mark"] == "✓!"


def test_a_prior_quarter_that_fails_an_identity_marks_its_figures():
    out = run(interim({("gross_profit", "PQ"): 55}))  # 100 - 60 is 40
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("prior_quarter", "is_gross_profit")] == "fail"
    assert line(out, "quarter", "gross_profit", "prior")["mark"] == "✓!"
    assert line(out, "year_to_date", "gross_profit", "prior")["mark"] == "✓"


def test_the_same_error_in_the_current_column_is_caught_as_before():
    out = run(interim({("gross_profit", "N"): 170}))
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("year_to_date", "is_gross_profit")] == "fail"
    assert out["ltm"]["lines"]["gross_profit"]["mark"] == "✓!"


def test_a_first_quarter_checks_its_prior_year_once_not_as_two_periods():
    rows = [flow("revenue", "Q1", 105), flow("cost_of_sales", "Q1", 60),
            flow("gross_profit", "Q1", 45), flow("revenue", "PQ1", 95),
            flow("cost_of_sales", "PQ1", 55), flow("gross_profit", "PQ1", 50)]  # 95 - 55 is 40
    out = run(rows, balance=False)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("prior_year_to_date", "is_gross_profit")] == "fail"
    assert not [p for p, _ in results if p in ("quarter", "prior_quarter")]
    assert line(out, "quarter", "gross_profit", "prior")["mark"] == "✓!"


def test_a_second_quarter_checks_the_prior_quarter_as_well_as_the_prior_half():
    """Six months to date: the quarter of the prior year is a period of its own, not only at nine."""
    def six(prior_quarter_profit):
        return [flow("revenue", "Q2", 110), flow("cost_of_sales", "Q2", 65),
                flow("gross_profit", "Q2", 45), flow("revenue", "H", 200),
                flow("cost_of_sales", "H", 120), flow("gross_profit", "H", 80),
                flow("revenue", "PQ2", 90), flow("cost_of_sales", "PQ2", 50),
                flow("gross_profit", "PQ2", prior_quarter_profit), flow("revenue", "PH", 180),
                flow("cost_of_sales", "PH", 100), flow("gross_profit", "PH", 80)]
    clean = {(i["period"], i["identity"]): i["outcome"]
             for i in run(six(40), balance=False)["identities"]}
    assert clean[("prior_quarter", "is_gross_profit")] == "pass"  # 40 = 90 - 50
    assert clean[("prior_year_to_date", "is_gross_profit")] == "pass"
    out = run(six(55), balance=False)  # 90 - 50 is 40
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("prior_quarter", "is_gross_profit")] == "fail"
    assert results[("prior_year_to_date", "is_gross_profit")] == "pass"
    assert line(out, "quarter", "gross_profit", "prior")["mark"] == "✓!"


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


def test_the_ltm_yield_is_the_spec_pair_fcf_before_leases_over_the_ev_with_leases():
    """Spec 486-492: the figure that does not charge the leases goes over the EV that counts them.
    The LTM free cash flow charges no principal (cash from operations - capex)."""
    sheet = {**BALANCE, "lease_current": 5, "lease_noncurrent": 15, "total_liabilities": 419,
             "total_assets": 721, "total_liabilities_and_equity": 721}
    market = run(sheet=sheet)["market"]
    assert market["adjusted_ev"]["value"] == D(970)
    assert market["ev_with_leases"]["value"] == D(990)  # + 20 of leases
    assert market["fcf_yield_ltm"]["value"].quantize(D("0.0001")) == D("0.0697")  # 69 / 990, not 69 / 970
    assert market["fcf_yield_ltm"]["mark"] == "Q" and market["fcf_yield_ltm"]["detail"][
        "balance_sheet_date"] == "2022-09-30"


def test_the_ltm_yield_is_judged_when_the_interim_balance_sheet_gives_no_lease_line():
    market = run()["market"]  # the zero of the leases is ours, not the filer's
    assert market["ev_with_leases"]["value"] == D(970) and market["fcf_yield_ltm"]["mark"] == "QJ"
    none = run(balance=False)["market"]
    assert none["fcf_yield_ltm"]["value"] is None and none["ev_with_leases"]["reason"] == (
        "no_interim_balance_sheet")


def test_without_a_quote_the_market_ratios_say_why():
    out = latest(company(), annual(), interim(), None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out["market"]["per_cap_ltm"].get("reason") == "missing_input:price(quote_not_stored)"
    assert out["ltm"]["lines"]["revenue"]["value"] == D(440)  # the rest does not depend on a price


# ---- additions of this implementation: guards the brief did not spell out ----------------------


def ambiguous_securities():
    return Fact("c", "marketable_current", 2022, "2022-09-30", Source.SEC_XBRL, Status.MISSING,
                reason="ambiguous_concept:us-gaap:MarketableSecurities", flags=(Flag.INTERIM,),
                detail={"concept": "us-gaap:MarketableSecurities"})


def test_an_ambiguous_concept_in_the_interim_balance_sheet_is_a_gap_not_a_zero():
    sheet = run([*interim(), ambiguous_securities()])["balance_sheet"]
    assert sheet["liquid"]["value"] is None
    assert "ambiguous_concept:us-gaap:MarketableSecurities" in sheet["liquid"].get("reason", "")
    assert sheet["net_debt"]["value"] is None and sheet["financial_debt"]["value"] == D(70)
    market = run([*interim(), ambiguous_securities()])["market"]
    assert market["adjusted_ev"]["value"] is None
    assert "ambiguous_concept" in market["ev_ebit_ltm"].get("reason", "")
    assert market["fcf_yield_ltm"]["detail"]["years_used"] == []


def test_the_internal_year_never_shows_in_a_reason_or_an_input():
    out = run([*interim(), ambiguous_securities()])
    assert not re.search(r"(?<!\d)99\d\d(?!\d)", json.dumps(out, default=str))
    assert "@interim" in out["balance_sheet"]["liquid"].get("reason", "")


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
    assert out["available"] is False and out.get("xbrl_lag") == lag
    assert "is not in the XBRL facts yet" in (out.get("warnings") or [""])[0]


def test_the_multiples_of_a_non_positive_enterprise_value_are_not_meaningful():
    rows = [*interim(), *(instant(n, v) for n, v in {**BALANCE, "cash": 400,
                                                     "total_assets": 1001,
                                                     "total_liabilities_and_equity": 1001,
                                                     "total_equity": 602}.items())]
    out = latest(company(), annual(), rows, quote("0.5"), FxBook({}), CHART, MAPPING, today=TODAY)
    market = out["market"]
    assert market["adjusted_ev"]["value"] == D(-280)  # 50 + 70 - 400
    assert market["ev_ebit_ltm"].get("reason") == "denominator<=0:adjusted_ev"
    assert market["fcf_yield_ltm"].get("reason") == "denominator<=0:ev_with_leases"
    assert market["fcf_yield_ltm"]["detail"]["years_used"] == []
    assert any(w.startswith("EV <= 0") and "fcf_yield_ltm" in w for w in out["warnings"])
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
    assert line(out, "quarter", "revenue", "prior").get("reason") == "not_reported_in_period"


def test_a_figure_stored_without_a_value_shows_its_own_reason_in_the_last_twelve_months():
    blank = Fact("c", "revenue", 2022, "2022-09-30", Source.SEC_XBRL, Status.CONFLICT,
                 period_start="2022-01-01", reason="conflict:concepts", flags=(Flag.INTERIM,),
                 detail={"months": 9, "cumulative": True})
    out = run([*interim({("revenue", "N"): None}), blank])
    reason = out["ltm"]["lines"]["revenue"].get("reason")
    assert "conflict:concepts" in reason and "concept:None" not in reason


def test_the_cash_roll_identity_is_not_run_on_the_interim_and_the_note_says_so():
    out = run()
    assert not [i for i in out["identities"] if i["identity"] == "cf_cash_roll"]
    assert "cf_cash_roll" in out["note"] and "never checked" in out["note"]


def test_the_report_is_the_newest_filing_that_gives_the_period_end():
    amended = flow("net_profit_attrib", "N", 30, filed="2022-09-01", form="10-Q/A")
    amended = replace(amended, document="0000000000-22-000007")
    out = run([*interim({("net_profit_attrib", "N"): None}), amended])
    assert out["report"]["document"] == "0000000000-22-000007"
    assert (out["report"]["form"], out["report"]["filed"]) == ("10-Q/A", "2022-09-01")


# ---- fix round 1: gaps over assumptions, labelled inputs, sources, boundaries --------------------

NO_DEBT = {k: v for k, v in BALANCE.items() if k not in ("st_debt", "lt_debt")}
INTANGIBLES = {"N": -5, "H": -3, "PN": -4, "PH": -2}


def intangible_rows():
    return [flow("capex_intangibles", p, v) for p, v in INTANGIBLES.items()]


def annual_with(**extra):
    base = {"revenue": [350, 380, 400], "gross_profit": [140, 150, 160], "ebit": [50, 55, 60],
            "net_profit_attrib": [35, 38, 40], "cfo": [60, 65, 70], "capex_ppe": [-18, -19, -20]}
    return facts_of({**base, **extra}, years=[2019, 2020, 2021])


def financial_debt(out):
    return out["balance_sheet"]["financial_debt"]


def shifted_start(start):
    """The nine-month figures start on ``start`` instead of 2022-01-01 (a fiscal year that began
    on another day than the one after the last annual balance sheet)."""
    return [replace(f, period_start=start) if f.detail.get("months") == 9
            and f.period_end == "2022-09-30" else f for f in interim()]


def test_untagged_debt_with_interest_in_the_year_to_date_is_a_gap_not_a_zero():
    rows = [*interim(), flow("interest_expense_debt", "N", 4)]
    got = financial_debt(run(rows, sheet=NO_DEBT))
    assert got["value"] is None and got.get("reason") == (
        "missing_input:st_debt+lt_debt@interim(not_tagged_but_interest_expense_reported)")
    assert run(rows, sheet=NO_DEBT)["balance_sheet"]["net_debt"]["value"] is None
    assert run(rows, sheet=NO_DEBT)["market"]["adjusted_ev"]["value"] is None


def test_untagged_debt_with_interest_only_in_the_last_fiscal_year_is_a_gap():
    yearly = annual_with(interest_expense_debt=[2, 2, 3])
    got = financial_debt(run(yearly=yearly, sheet=NO_DEBT))
    assert got["value"] is None and "not_tagged_but_interest_expense_reported" in got.get("reason", "")


def test_the_year_to_date_interest_wins_over_the_last_fiscal_years():
    yearly = annual_with(interest_expense_debt=[2, 2, 3])
    rows = [*interim(), flow("interest_expense_debt", "N", 0)]  # none this year: no debt cost
    got = financial_debt(run(rows, yearly=yearly, sheet=NO_DEBT))
    assert got["value"] == D(0) and got["mark"].endswith("J")


def test_untagged_debt_with_no_interest_anywhere_is_a_judged_zero():
    got = financial_debt(run(sheet=NO_DEBT))
    assert got["value"] == D(0) and "judgement" in got["flags"]
    assert any(n.startswith("assumed_zero:") for n in got["notes"])


def test_debt_tagged_in_the_last_fiscal_year_and_in_neither_interim_line_is_a_gap():
    yearly = annual_with(st_debt=[10, 10, 10])
    out = run(yearly=yearly, sheet=NO_DEBT)
    assert financial_debt(out)["value"] is None
    assert "debt_untagged_in_interim" in financial_debt(out).get("reason", "")
    assert out["balance_sheet"]["net_debt"]["value"] is None
    assert out["market"]["adjusted_ev"]["value"] is None


def test_debt_tagged_in_one_interim_line_is_not_an_untagged_debt():
    yearly = annual_with(st_debt=[10, 10, 10], lt_debt=[40, 40, 40])
    only_long = {k: v for k, v in BALANCE.items() if k != "st_debt"}
    assert financial_debt(run(yearly=yearly, sheet=only_long))["value"] == D(50)
    assert financial_debt(run(yearly=yearly))["value"] == D(70)


def test_capex_includes_the_intangibles_in_every_column():
    out = run([*interim(), *intangible_rows()], yearly=annual_with(capex_intangibles=[-1, -2, -3]))
    assert line(out, "quarter", "capex")["value"] == D(14)  # 12 + (5 - 3)
    assert line(out, "quarter", "capex", "prior")["value"] == D(11)  # 9 + (4 - 2)
    assert line(out, "quarter", "fcf_before_split")["value"] == D(16)
    assert out["year_to_date"]["lines"]["capex"]["current"]["value"] == D(32)
    assert out["ltm"]["lines"]["capex"]["value"] == D(30)  # 26 + (3 + 5 - 4)
    assert out["ltm"]["lines"]["fcf_before_split"]["value"] == D(65)


def test_an_optional_line_with_only_some_pieces_is_a_gap_naming_the_missing_one():
    rows = [*interim(), flow("capex_intangibles", "N", -9)]  # the prior year to date is absent
    out = run(rows, yearly=annual_with(capex_intangibles=[-5, -6, -7]))
    capex_line = out["ltm"]["lines"]["capex"]
    assert capex_line["value"] is None and "ltm_needs:prior_year_to_date" in capex_line.get("reason", "")
    assert out["ltm"]["lines"]["fcf_before_split"]["value"] is None
    lone = run([*interim(), flow("capex_intangibles", "N", -9)])  # nothing in the annual
    assert "ltm_needs:last_fiscal_year,prior_year_to_date" in (
        lone["ltm"]["lines"]["capex"].get("reason", ""))


def test_the_pieces_the_last_twelve_months_miss_are_named():
    out = run(interim({("revenue", "N"): None, ("revenue", "PN"): None}))
    assert out["ltm"]["lines"]["revenue"].get("reason") == (
        "ltm_needs:year_to_date,prior_year_to_date")


@pytest.mark.parametrize("start, follows", [("2022-01-07", True), ("2022-01-08", False),
                                            ("2021-12-31", False), ("2021-12-30", False)])
def test_the_year_to_date_must_start_within_a_week_after_the_last_balance_sheet(start, follows):
    got = run(shifted_start(start))["ltm"]["lines"]["revenue"]
    assert (got["value"] is not None) is follows
    if not follows:
        assert got.get("reason") == "interim_does_not_follow_the_last_annual"


@pytest.mark.parametrize("first_year, blocks", [(2021, False), (2022, True), (2023, False)])
def test_only_a_basis_break_that_starts_in_the_interims_fiscal_year_blocks_the_ltm(
        first_year, blocks):
    event = {"id": "asc842", "first_fiscal_year": first_year, "lines": ["ebit"]}
    got = run(comp=company(basis_events=[event]))["ltm"]["lines"]["ebit"]
    assert (got["value"] is None) is blocks


def test_a_break_in_another_line_does_not_block_the_line():
    event = {"id": "asc842", "first_fiscal_year": 2022, "lines": ["cfo"]}
    assert run(comp=company(basis_events=[event]))["ltm"]["lines"]["ebit"]["value"] == D(65)


def test_a_quarter_is_not_derived_across_two_units_or_two_starts():
    other_unit = replace(flow("cfo", "H", 50), unit="EUR")
    got = line(run([*interim({("cfo", "H"): None}), other_unit]), "quarter", "cfo")
    assert got.get("reason") == "derived_basis_differs:unit:USD!=EUR"
    other_start = replace(flow("cfo", "H", 50), period_start="2022-01-02")
    got = line(run([*interim({("cfo", "H"): None}), other_start]), "quarter", "cfo")
    assert got.get("reason") == "derived_basis_differs:period_start"


def test_the_last_twelve_months_are_refused_across_two_units():
    other = replace(flow("revenue", "N", 330), unit="EUR")
    out = run([*interim({("revenue", "N"): None}), other])
    assert out["ltm"]["lines"]["revenue"].get("reason", "").startswith("ltm_basis_differs:unit:")


def test_the_comparable_period_is_the_nearest_to_a_year_before_in_any_order():
    near, far = flow("revenue", "PQ", 100), flow("revenue", "PQ", 1)
    near = replace(near, period_end="2021-09-30")
    far = replace(far, period_end="2021-09-26")
    for rows in ([near, far], [far, near]):
        out = run([flow("revenue", "Q", 120), *rows], balance=False)
        assert line(out, "quarter", "revenue", "prior")["value"] == D(100)
        assert out["quarter"]["prior_period"]["end"] == "2021-09-30"


@pytest.mark.parametrize("end, derived", [("2022-07-11", True), ("2022-07-12", False)])
def test_the_previous_year_to_date_of_a_derived_quarter_may_end_ten_days_off(end, derived):
    part = replace(flow("cfo", "H", 50), period_end=end)
    got = line(run([*interim({("cfo", "H"): None}), part]), "quarter", "cfo")
    assert (got["value"] is not None) is derived
    if not derived:
        assert got.get("reason") == "derived_needs:6_months_to_date"


def test_a_conflicting_figure_is_not_reported_as_a_basis_difference_in_a_derived_quarter():
    blank = Fact("c", "cfo", 2022, "2022-06-30", Source.SEC_XBRL, Status.CONFLICT,
                 period_start="2022-01-01", reason="conflict:concepts", flags=(Flag.INTERIM,),
                 detail={"months": 6, "cumulative": True})
    got = line(run([*interim({("cfo", "H"): None}), blank]), "quarter", "cfo")
    assert got["value"] is None and "conflict:concepts" in got.get("reason", "")
    assert "derived_basis_differs" not in got.get("reason", "")


def test_a_negative_base_gives_no_change_and_a_loss_gives_no_multiple_on_profit():
    out = run(interim({("ebit", "PQ"): -5, ("net_profit_attrib", "N"): -30}))
    change = out["quarter"]["lines"]["ebit"]["change"]
    assert change["value"] is None and change.get("reason") == "denominator<=0:ebit_prior"
    assert out["ltm"]["lines"]["net_profit_attrib"]["value"] == D(-18)  # 40 - 30 - 28
    assert out["market"]["per_cap_ltm"].get("reason") == "denominator<=0:net_profit_ltm"


def test_without_an_interim_balance_sheet_the_ev_says_so():
    market = run(balance=False)["market"]
    assert market["adjusted_ev"].get("reason") == "no_interim_balance_sheet"
    assert market["market_cap"]["value"] == D(1000)


def test_an_enterprise_value_of_zero_gives_no_multiple_and_the_warning_says_so():
    sheet = {**BALANCE, "cash": 120, "total_assets": 721, "total_liabilities_and_equity": 721,
             "total_equity": 322}
    out = run(price="0.5", sheet=sheet)
    market = out["market"]
    assert market["adjusted_ev"]["value"] == D(0)
    assert market["ev_ebit_ltm"].get("reason") == "denominator<=0:adjusted_ev"
    assert market["fcf_yield_ltm"].get("reason") == "denominator<=0:ev_with_leases"
    assert [w for w in out["warnings"] if w.startswith("EV <= 0")]
    assert not any("negative" in w for w in out["warnings"])


def test_the_ev_multiple_carries_the_date_and_lag_of_the_balance_sheet():
    lag = {"form": "10-Q", "filed": "2022-10-18", "accession": "a", "report_date": "2022-09-30"}
    detail = run(comp=company(xbrl_lag=lag))["market"]["ev_ebit_ltm"].get("detail", {})
    assert detail.get("balance_sheet_date") == "2022-09-30" and detail.get("lag_months") == "0.7"
    assert detail.get("xbrl_lag") == lag


def test_every_input_names_the_piece_it_comes_from():
    out = run()
    assert out["ltm"]["lines"]["revenue"]["inputs"] == [
        "revenue@fy2021", "revenue@ytd2022", "revenue@prior_ytd2021"]
    revenue = out["quarter"]["lines"]["revenue"]
    assert revenue["current"]["inputs"] == ["revenue@q2022"]
    assert revenue["prior"]["inputs"] == ["revenue@prior_q2021"]
    cfo = out["quarter"]["lines"]["cfo"]
    assert cfo["current"]["inputs"] == ["cfo@ytd2022", "cfo@ytd_before2022"]
    assert cfo["prior"]["inputs"] == ["cfo@prior_ytd2021", "cfo@prior_ytd_before2021"]
    assert out["year_to_date"]["lines"]["revenue"]["prior"]["inputs"] == ["revenue@prior_ytd2021"]


def test_a_period_that_is_not_found_has_no_dates_and_the_ltm_has_no_start():
    out = run([flow("revenue", "Q", 120), flow("revenue", "N", 330)], balance=False)
    assert out["quarter"]["prior_period"] == {"months": 3, "end": None, "start": None}
    assert out["year_to_date"]["prior_period"] == {"months": 9, "end": None, "start": None}
    assert out["ltm"]["period"] == {"start": None, "end": "2022-09-30"}
    assert out["quarter"]["period"]["end"] == "2022-09-30"


def sources(cell):
    return cell.get("detail", {}).get("sources")


def at(doc, start, end):
    return {"document": doc, "period": {"start": start, "end": end}}


def test_a_derived_quarter_and_the_last_twelve_months_name_every_document_they_mix():
    out = run()
    doc = "0000000000-22-000003"
    assert sources(out["ltm"]["lines"]["revenue"]) == [  # oldest end first
        at(doc, "2021-01-01", "2021-09-30"), at("DOC", None, "2021-12-31"),
        at(doc, "2022-01-01", "2022-09-30")]
    assert sources(out["quarter"]["lines"]["cfo"]["current"]) == [
        at(doc, "2022-01-01", "2022-06-30"), at(doc, "2022-01-01", "2022-09-30")]


def test_a_composite_line_names_the_union_of_the_documents_of_its_pieces():
    other = "0000000000-22-000004"
    base = [replace(f, document="CFODOC") if f.line_item == "cfo" else f
            for f in interim({("capex_ppe", "H"): None})]
    rows = [*base, replace(flow("capex_ppe", "H", -15), document=other),
            *(replace(f, document="INTDOC") for f in intangible_rows())]
    out = run(rows, yearly=annual_with(capex_intangibles=[-1, -2, -3]))
    ltm = out["ltm"]["lines"]
    doc = "0000000000-22-000003"
    ppe_and_intangibles = [
        at(doc, "2021-01-01", "2021-09-30"), at("INTDOC", "2021-01-01", "2021-09-30"),
        at("DOC", None, "2021-12-31"),
        at(doc, "2022-01-01", "2022-09-30"), at("INTDOC", "2022-01-01", "2022-09-30")]
    assert sources(ltm["capex"]) == ppe_and_intangibles
    assert sources(ltm["fcf_before_split"]) == [  # the same, with the cash flow's own report
        at(doc, "2021-01-01", "2021-09-30"), at("CFODOC", "2021-01-01", "2021-09-30"),
        at("INTDOC", "2021-01-01", "2021-09-30"), at("DOC", None, "2021-12-31"),
        at(doc, "2022-01-01", "2022-09-30"), at("CFODOC", "2022-01-01", "2022-09-30"),
        at("INTDOC", "2022-01-01", "2022-09-30")]
    capex = out["quarter"]["lines"]["capex"]["current"]
    assert sources(capex) == [at(other, "2022-01-01", "2022-06-30"),
                              at("INTDOC", "2022-01-01", "2022-06-30"),
                              at(doc, "2022-01-01", "2022-09-30"),
                              at("INTDOC", "2022-01-01", "2022-09-30")]
    assert sources(out["quarter"]["lines"]["fcf_before_split"]["current"]) == [
        at(other, "2022-01-01", "2022-06-30"), at("CFODOC", "2022-01-01", "2022-06-30"),
        at("INTDOC", "2022-01-01", "2022-06-30"), at(doc, "2022-01-01", "2022-09-30"),
        at("CFODOC", "2022-01-01", "2022-09-30"), at("INTDOC", "2022-01-01", "2022-09-30")]


@pytest.mark.parametrize("cell", [
    C(None, status=Status.CONFLICT, reason="conflict:concepts"),
    C(None, reason="ambiguous_concept:us-gaap:CapitalExpenditureDiscontinuedOperations")])
def test_a_conflicting_or_ambiguous_optional_line_of_the_last_year_is_not_absent(cell):
    # a zero here would make the capex silently PP&E only, an assumption over a real disagreement
    got = run(yearly=annual_with(capex_intangibles={2019: None, 2020: None, 2021: cell}))
    capex = got["ltm"]["lines"]["capex"]
    assert capex["value"] is None and "ltm_needs:" in capex.get("reason", "")
    assert got["ltm"]["lines"]["fcf_before_split"]["value"] is None


def test_an_untagged_optional_line_of_the_last_fiscal_year_is_absent_not_a_present_piece():
    # the store keeps a not_tagged marker row for every untagged line-year, not a missing row
    marker = annual_with(capex_intangibles=[None, None, None])
    assert [f.reason for f in marker if f.line_item == "capex_intangibles"] == ["not_tagged"] * 3
    got = run(yearly=marker)["ltm"]["lines"]
    assert got["capex"]["value"] == D(26) and got["fcf_before_split"]["value"] == D(69)


def test_a_marker_row_with_the_line_reported_in_the_year_to_date_is_still_a_partial_gap():
    marker = annual_with(capex_intangibles=[None, None, None])
    out = run([*interim(), flow("capex_intangibles", "N", -9)], yearly=marker)
    assert "ltm_needs:last_fiscal_year,prior_year_to_date" in (
        out["ltm"]["lines"]["capex"].get("reason", ""))


def test_the_comparable_period_may_end_exactly_seven_days_off():
    out = run([flow("revenue", "Q", 120), replace(flow("revenue", "PQ", 100),
                                                  period_end="2021-09-23")], balance=False)
    assert line(out, "quarter", "revenue", "prior")["value"] == D(100)


def test_the_interest_of_the_year_to_date_is_the_one_read_not_the_quarter_s():
    quiet_year = [*interim(), flow("interest_expense_debt", "Q", 4),
                  flow("interest_expense_debt", "N", 0)]
    assert financial_debt(run(quiet_year, sheet=NO_DEBT))["value"] == D(0)
    paid_year = [*interim(), flow("interest_expense_debt", "Q", 0),
                 flow("interest_expense_debt", "N", 4)]
    assert financial_debt(run(paid_year, sheet=NO_DEBT))["value"] is None


def test_a_conflicting_interim_debt_line_keeps_its_own_reason_beside_a_tagged_last_year():
    conflict = Fact("c", "st_debt", 2022, "2022-09-30", Source.SEC_XBRL, Status.CONFLICT,
                    reason="conflict:concepts", flags=(Flag.INTERIM,))
    rows = [*interim(), conflict, *(instant(n, v) for n, v in NO_DEBT.items())]
    out = latest(company(), annual_with(lt_debt=[40, 40, 40]), rows, quote(), FxBook({}), CHART,
                 MAPPING, today=TODAY)
    got = financial_debt(out)
    assert got["value"] is None and "conflict:concepts" in got.get("reason", "")


WIDE = "us-gaap:PaymentsToAcquireProductiveAssets"
DOUBLE = "capex_ppe_includes_intangibles"


def wide_interim(patch=None):
    """The reported world with the PP&E capex read from the concept that already holds the
    intangibles (a judgement, as the mapping flags it)."""
    return [replace(f, flags=(*f.flags, Flag.JUDGEMENT), concept=WIDE) if f.line_item == "capex_ppe"
            else f for f in interim(patch)]


def test_a_wide_capex_concept_with_intangibles_is_a_gap_in_every_column_not_a_double_count():
    wide_year = [C(v, flags=(Flag.JUDGEMENT,), concept=WIDE) for v in (-18, -19, -20)]
    out = run([*wide_interim(), *intangible_rows()],
              yearly=annual_with(capex_ppe=wide_year, capex_intangibles=[-1, -2, -3]))
    for section, side in (("quarter", "current"), ("quarter", "prior"), ("year_to_date", "current")):
        got = line(out, section, "capex", side)
        assert got["value"] is None and got["reason"] == DOUBLE, (section, side, got)
    split = line(out, "quarter", "fcf_before_split")
    assert split["value"] is None and DOUBLE in split["reason"]
    ltm = out["ltm"]["lines"]
    assert ltm["capex"]["value"] is None and ltm["capex"]["reason"] == DOUBLE
    assert ltm["fcf_before_split"]["value"] is None and DOUBLE in ltm["fcf_before_split"]["reason"]
    yield_ = out["market"]["fcf_yield_ltm"]
    assert yield_["value"] is None and DOUBLE in yield_["reason"]


def test_a_wide_capex_without_an_intangibles_capex_is_a_plain_judged_figure():
    out = run(wide_interim())
    got = line(out, "quarter", "capex")
    assert got["value"] == D(12) and got["mark"].endswith("J")


def test_an_interim_interest_read_from_a_total_of_finance_costs_also_blocks_the_assumed_zero_debt():
    total = replace(flow("interest_expense_debt", "N", 4, concept="us-gaap:InterestExpenseNonoperating"),
                    flags=(Flag.INTERIM, Flag.JUDGEMENT))
    got = financial_debt(run([*interim(), total], sheet=NO_DEBT))
    assert got["value"] is None and got.get("reason") == (
        "missing_input:st_debt+lt_debt@interim(not_tagged_but_interest_expense_reported)")


def test_a_wide_capex_in_the_annual_and_the_interim_without_intangibles_has_a_judged_ltm_and_yield():
    wide_year = [C(v, flags=(Flag.JUDGEMENT,), concept=WIDE) for v in (-18, -19, -20)]
    out = run(wide_interim(), yearly=annual_with(capex_ppe=wide_year))
    ltm = out["ltm"]["lines"]["capex"]
    assert ltm["value"] == D(26) and ltm["mark"].endswith("J")  # 20 + 27 - 21: nothing counted twice
    assert out["market"]["fcf_yield_ltm"]["value"] is not None


def test_pieces_on_different_concepts_keep_their_exact_basis_reason_not_the_double_count_one():
    rows = [*wide_interim(), *intangible_rows()]
    plain_part = [replace(f, concept="us-gaap:capex_ppe", flags=(Flag.INTERIM,))
                  if f.line_item == "capex_ppe" and f.detail.get("months") == 6 else f for f in rows]
    derived = line(run(plain_part, yearly=annual_with(capex_intangibles=[-1, -2, -3])),
                   "quarter", "capex")
    assert derived["value"] is None and "derived_basis_differs:concept" in derived["reason"]
    assert DOUBLE not in derived["reason"]
    # a wide interim against a plain last fiscal year
    mixed = run(rows, yearly=annual_with(capex_intangibles=[-1, -2, -3]))["ltm"]["lines"]["capex"]
    assert mixed["value"] is None and "ltm_basis_differs:concept" in mixed["reason"]
    assert DOUBLE not in mixed["reason"]


def test_a_flow_without_its_length_is_a_gap_with_a_reason_never_an_error_or_a_guessed_quarter():
    # a refused derivation of the gross profit used to leave a gap with a period and no `months`
    nameless = Fact("c", "gross_profit", 2022, "2022-03-31", Source.SEC_XBRL, Status.MISSING,
                    period_start="2022-01-01", reason="component_unusable:cost_of_sales",
                    flags=(Flag.INTERIM,))
    # a valued flow without its length cannot be placed either: not read as three months
    valued = replace(flow("net_profit_attrib", "Q1", 7), detail={})
    rows = [flow("revenue", "Q1", 100), flow("revenue", "PQ1", 90), nameless, valued]
    out = run(rows, balance=False)
    assert out["available"] is True
    for name in ("gross_profit", "net_profit_attrib"):
        cell = line(out, "quarter", name)
        assert cell.get("value") is None and cell["reason"].startswith("period_length_unknown"), name
        assert "valor fetch" in cell["reason"], name  # the way out for data stored by an older version
    assert line(out, "quarter", "revenue").get("value") == D(100)


def nameless(line, period, value=None, **kw):
    """A flow of ``period`` that does not say its length: a gap, or a valued figure."""
    start, end = PERIODS[period]
    base = dict(period_start=start, flags=(Flag.INTERIM,))
    if value is None:
        return Fact("c", line, 2022, end, Source.SEC_XBRL, Status.MISSING, reason="gap", **base, **kw)
    return replace(flow(line, period, value), detail={})


def test_a_flow_without_its_length_names_only_its_own_line_and_period_in_a_nine_month_report():
    # gross profit: the year to date has no length and the quarter is the difference of two year-to-date
    # figures, so the quarter cannot be derived and says why. EBIT is not reported at all, and a gap
    # of EBIT without a length belongs to a period years ago: neither is the gross profit's problem.
    patch = {("gross_profit", "Q"): None, ("gross_profit", "N"): None,
             ("ebit", "Q"): None, ("ebit", "N"): None}
    far = Fact("c", "ebit", 2020, "2020-09-30", Source.SEC_XBRL, Status.MISSING,
               period_start="2020-01-01", reason="gap", flags=(Flag.INTERIM,))
    out = run([*interim(patch), nameless("gross_profit", "N"), far], balance=False)
    assert line(out, "quarter", "gross_profit")["reason"].startswith("period_length_unknown")
    assert line(out, "quarter", "ebit").get("reason") == "not_reported_in_period"
    assert line(out, "year_to_date", "ebit").get("reason") == "not_reported_in_period"


def test_an_optional_line_with_a_figure_of_unknown_length_makes_the_last_twelve_months_a_gap():
    # capex_intangibles has a value but no length: it is not an absent line (zero) in the LTM
    rows = [*interim(), nameless("capex_intangibles", "N", -9), nameless("capex_intangibles", "PN", -8)]
    out = run(rows)  # nothing in the annual series: the line looks absent, but the interim has it
    capex = out["ltm"]["lines"]["capex"]
    assert capex.get("value") is None and capex["reason"].startswith("missing_input:capex_intangibles")
    assert "period_length_unknown" in capex["reason"]
    assert out["ltm"]["lines"]["cfo"].get("value") is not None  # the rest stands


# ---- task 18: a derived figure is an identity written the other way round -------------------------

DERIVED = {"derived": "accounting identity: the line is the other two"}


def test_a_derived_figure_does_not_count_as_passing_an_identity():
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [flow("gross_profit", "N", 130, **DERIVED), flow("gross_profit", "Q", 48, **DERIVED)]
    rows += [instant(name, v) for name, v in BALANCE.items() if name != "total_liabilities"]
    rows.append(replace(instant("total_liabilities", 399), detail={"form": "10-Q", **DERIVED}))
    out = latest(company(), annual(), rows, None, FxBook({}), CHART, MAPPING, today=TODAY)
    results = {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}
    assert results[("year_to_date", "is_gross_profit")] == "not_checked"
    assert results[("quarter", "is_gross_profit")] == "not_checked"
    assert results[("year_to_date", "bs_liabilities_equity")] == "not_checked"
    assert results[("year_to_date", "bs_balance")] == "pass"  # the tagged lines still count
    # the same figures as the filer tags them are checked, as before
    plain = {(i["period"], i["identity"]): i["outcome"] for i in run()["identities"]}
    assert plain[("year_to_date", "is_gross_profit")] == "pass"
    assert plain[("year_to_date", "bs_liabilities_equity")] == "pass"


def test_a_derived_figure_of_a_statement_that_fails_an_identity_is_marked_with_the_rest():
    # the identity is judged without the derived figure, but the statement still fails as a whole:
    # the current debt (derived from its rows) is not left looking clean beside its neighbours
    rows = interim()
    broken = {**{k: v for k, v in BALANCE.items() if k != "lt_debt"},
              "total_liabilities_and_equity": 717}  # the current debt is the only debt
    rows += [replace(instant(name, v), detail={"form": "10-Q", **DERIVED}) if name == "st_debt"
             else instant(name, v) for name, v in broken.items()]
    out = latest(company(), annual(), rows, None, FxBook({}), CHART, MAPPING, today=TODAY)
    assert out["balance_sheet"]["total_assets"]["mark"] == "✓!"
    assert "!" in out["balance_sheet"]["financial_debt"]["mark"]  # inconsistent (and a judgement)


def test_the_report_is_never_a_derived_figure_that_names_several_documents():
    # a figure derived from parts of two filings names both; it must not become "the" report
    mixed = replace(flow("gross_profit", "N", 130, filed="2022-08-01", **DERIVED),
                    document="0000000000-22-000003, 0000000000-22-000004")
    rows = [f for f in interim() if (f.line_item, f.period_start) != ("gross_profit", "2022-01-01")]
    out = run([*rows, mixed])
    assert out["report"]["document"] == "0000000000-22-000003"


def test_a_derived_figure_carries_the_note_and_the_identity_names_it_as_derived_not_missing():
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [flow("gross_profit", "N", 130, **DERIVED), flow("gross_profit", "Q", 48, **DERIVED)]
    out = run(rows)
    assert "derived:identity" in line(out, "quarter", "gross_profit")["notes"]
    assert "derived:identity" in line(out, "year_to_date", "gross_profit")["notes"]
    assert "derived:identity" not in line(out, "quarter", "revenue").get("notes", [])
    detail = {(i["period"], i["identity"]): i["detail"] for i in out["identities"]}
    assert detail[("quarter", "is_gross_profit")] == "derived, not read: gross_profit"
    # a line that is really missing keeps the old wording
    gone = run([f for f in interim() if f.line_item != "gross_profit"])
    said = {(i["period"], i["identity"]): i["detail"] for i in gone["identities"]}
    assert said[("quarter", "is_gross_profit")].startswith("missing input: gross_profit")


def test_two_filings_of_the_same_date_the_greater_accession_is_the_report():
    a = replace(flow("revenue", "N", 330), document="0000000000-22-000005")
    b = replace(flow("ebit", "N", 50), document="0000000000-22-000009")
    rows = [f for f in interim() if (f.line_item, f.period_start) not in (
        ("revenue", "2022-01-01"), ("ebit", "2022-01-01"))]
    assert run([*rows, a, b])["report"]["document"] == "0000000000-22-000009"
    assert run([*rows, b, a])["report"]["document"] == "0000000000-22-000009"


# ---- task 4: the basis of a derived line is the basis of its components ------------------------

REVENUE_CONCEPT, COST_CONCEPT = "us-gaap:Revenues", "us-gaap:CostOfRevenue"


def derived_gross(period, value, revenue_concept=REVENUE_CONCEPT, *, record=True, cost_concept=COST_CONCEPT):
    """A gross profit the engine computed as revenue less cost of sales (no concept of its own)."""
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales"}
    if record:
        detail["component_concepts"] = {"revenue": revenue_concept, "cost_of_sales": cost_concept}
    return replace(flow("gross_profit", period, value, **detail), concept=None)


def derived_world(revenue_now=REVENUE_CONCEPT, *, record=True, record_annual=None, cost_now=COST_CONCEPT):
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, revenue_now, record=record, cost_concept=cost_now),
             derived_gross("PN", 110, record=record)]
    record_annual = record if record_annual is None else record_annual
    detail = {"derived": "accounting identity: gross profit = revenue - cost of sales",
              **({"component_concepts": {"revenue": REVENUE_CONCEPT, "cost_of_sales": COST_CONCEPT}}
                 if record_annual else {})}
    yearly = [replace(f, concept=None, detail=detail)
              if (f.line_item, f.fiscal_year) == ("gross_profit", 2021) else f for f in annual()]
    return rows, yearly


def test_a_derived_line_on_one_basis_in_all_three_pieces_has_a_last_twelve_months():
    rows, yearly = derived_world()
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_line_is_refused_when_a_component_changed_concept_in_one_piece():
    rows, yearly = derived_world(revenue_now="us-gaap:SalesRevenueNet")
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None
    assert got["reason"] == ("ltm_basis_differs:component:revenue:"
                             "us-gaap:Revenues!=us-gaap:SalesRevenueNet")


def test_a_derived_line_recorded_before_the_components_were_kept_cannot_be_checked_against_a_new_one():
    rows, yearly = derived_world()
    old, _ = derived_world(record=False)
    rows = [f for f in rows if f.line_item != "gross_profit" or f.detail["months"] != 9
            or f.period_start != "2022-01-01"]
    rows += [f for f in old if f.line_item == "gross_profit" and f.period_start == "2022-01-01"
             and f.detail["months"] == 9]
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None and got["reason"].startswith("ltm_basis_differs:components:not_recorded")


def test_two_derived_lines_recorded_before_the_components_were_kept_still_agree():
    rows, yearly = derived_world(record=False)
    assert run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]["value"] == D(180)


def test_a_derived_quarter_is_refused_when_its_two_year_to_date_figures_differ_in_a_component():
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross("N", 130, "us-gaap:SalesRevenueNet"), derived_gross("H", 82)]
    got = line(run(rows), "quarter", "gross_profit")
    assert got["value"] is None
    assert got["reason"].startswith("derived_basis_differs:component:revenue:")


def test_a_derived_line_is_refused_when_the_cost_of_sales_changed_concept_in_one_piece():
    rows, yearly = derived_world(cost_now="us-gaap:CostOfGoodsSold")
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None
    assert got["reason"] == ("ltm_basis_differs:component:cost_of_sales:"
                             "us-gaap:CostOfRevenue!=us-gaap:CostOfGoodsSold")


def test_a_derived_line_unrecorded_in_the_year_cannot_be_checked_against_a_recorded_year_to_date():
    rows, yearly = derived_world(record_annual=False)
    got = run(rows, yearly=yearly)["ltm"]["lines"]["gross_profit"]
    assert got["value"] is None and got["reason"] == "ltm_basis_differs:components:not_recorded"


@pytest.mark.parametrize("old_period", ["N", "H"])
def test_a_derived_quarter_cannot_be_checked_when_one_year_to_date_figure_is_unrecorded(old_period):
    rows = [f for f in interim() if f.line_item != "gross_profit"]
    rows += [derived_gross(p, v, record=p != old_period) for p, v in (("N", 130), ("H", 82))]
    got = line(run(rows), "quarter", "gross_profit")
    assert got["value"] is None
    assert got["reason"] == "derived_basis_differs:components:not_recorded"


# ---- PDF interims and annuals in the last twelve months (Plan 6, Task 12) -------------------------


def as_pdf(fact, status=Status.PDF_CHECKED_PARTIAL, **over):
    """A figure of the fixture as a PDF report gives it: no concept, a PDF state, a PDF form."""
    detail = {**(fact.detail or {}), **({"form": "pdf-interim"} if Flag.INTERIM in fact.flags else {})}
    return replace(fact, source=Source.PDF, status=status, concept=None, detail=detail, **over)


def pdf_halves(revenue=("N", "PN"), **over):
    return [as_pdf(flow("revenue", p, v), **over) for p, v in zip(revenue, (330, 290), strict=True)]


def esef_annual():
    return [replace(f, source=Source.ESEF_XBRL, concept="ifrs-full:Revenue") if f.line_item == "revenue"
            else f for f in annual()]


def ltm(out, name="revenue"):
    return out["ltm"]["lines"][name]


def test_an_ltm_of_an_esef_annual_and_two_pdf_half_years_has_its_value_and_says_it_mixes_sources():
    out = run(pdf_halves(), yearly=esef_annual(), balance=False)
    revenue = ltm(out)
    assert revenue["value"] == D(440)  # 400 + 330 - 290
    assert revenue["status"] == "pdf_checked_partial" and revenue["mark"] == "P½"
    assert revenue["notes"] == ["ltm:fy+ytd-prior_ytd", "ltm:mixed_sources"]
    assert revenue["detail"]["mixed_sources"] == ["esef_xbrl", "pdf"]
    assert {s["document"] for s in revenue["detail"]["sources"]} == {"DOC", "0000000000-22-000003"}


def test_an_ltm_of_three_pdf_pieces_has_its_value_and_no_mixed_sources_note():
    annual_pdf = [as_pdf(f, Status.PDF_CHECKED) if f.line_item == "revenue" else f for f in annual()]
    out = run(pdf_halves(), yearly=annual_pdf, balance=False)
    revenue = ltm(out)
    assert revenue["value"] == D(440) and revenue["status"] == "pdf_checked_partial"
    assert "ltm:mixed_sources" not in revenue["notes"] and "mixed_sources" not in revenue.get("detail", {})


def test_an_ltm_of_three_official_pieces_of_one_source_is_not_called_mixed():
    revenue = ltm(run())
    assert "ltm:mixed_sources" not in revenue["notes"] and revenue["status"] == "official"


def test_an_ltm_still_refuses_a_pdf_piece_of_another_currency():
    halves = pdf_halves(currency="EUR", unit="EUR")
    out = run(halves, yearly=esef_annual(), balance=False)
    assert ltm(out)["value"] is None
    assert ltm(out)["reason"] == "ltm_basis_differs:unit:USD!=EUR"


def test_an_ltm_still_refuses_a_concept_that_differs_between_esef_pieces():
    halves = [replace(f, source=Source.ESEF_XBRL, concept="ifrs-full:RevenueFromSaleOfGoods")
              for f in interim() if f.line_item == "revenue"]
    out = run(halves, yearly=esef_annual(), balance=False)
    assert ltm(out)["value"] is None
    assert ltm(out)["reason"].startswith("ltm_basis_differs:concept:ifrs-full:Revenue!=ifrs-full:")


def test_a_derived_ltm_of_a_pdf_and_an_esef_piece_does_not_compare_their_components():
    # a derived figure has no concept: its basis is its components'; a PDF fact has none to compare
    components = {"revenue": "ifrs-full:Revenue", "cost_of_sales": "ifrs-full:CostOfSales"}
    derived = {"derived": "accounting identity: gross profit = revenue - cost of sales",
               "component_concepts": components}
    esef_gp = [replace(f, source=Source.ESEF_XBRL, concept=None, detail=derived)
               if f.line_item == "gross_profit" else f for f in annual()]
    halves = [as_pdf(flow("gross_profit", p, v, derived=derived["derived"], component_concepts={
        "revenue": None, "cost_of_sales": None})) for p, v in (("N", 130), ("PN", 110))]
    out = run([*pdf_halves(), *halves], yearly=esef_gp, balance=False)
    assert ltm(out, "gross_profit")["value"] == D(180)  # 160 + 130 - 110
    assert ltm(out, "gross_profit")["notes"][-1] == "ltm:mixed_sources"


def cash_flow_half(net_change, *, fx=None, not_converted=False, flows=(70, -30, 40)):
    rows = [flow(line, "H", v) for line, v in zip(("cfo", "cfi", "cff"), flows, strict=True)]
    rows.append(flow("net_change_cash", "H", net_change,
                     **({"not_converted": "no_fx_effect"} if not_converted else {})))
    if fx is not None:
        rows.append(flow("fx_effect", "H", fx))
    return [as_pdf(f) for f in rows]


def identity_outcomes(out):
    return {(i["period"], i["identity"]): (i["outcome"], i["detail"]) for i in out["identities"]}


def test_a_pdf_interim_printed_before_fx_passes_its_cash_identity_in_latest():
    # CFO + CFI + CFF = 80, the effect of the exchange rate is -5, the report printed 80 and the engine
    # stored 75 (the form of the mapping: after the effect): the identity holds on the stored figure
    rows = [as_pdf(flow("revenue", "H", 500)), *cash_flow_half(75, fx=-5, flows=(70, -30, 40))]
    out = run(rows, balance=False)
    assert identity_outcomes(out)[("year_to_date", "cf_net_change")][0] == "pass"


def test_a_pdf_figure_is_a_term_of_the_identities_not_only_an_official_one():
    rows = [as_pdf(flow("revenue", "H", 500)), *cash_flow_half(76, fx=-5, flows=(70, -30, 40))]
    outcome = identity_outcomes(run(rows, balance=False))[("year_to_date", "cf_net_change")][0]
    assert outcome == "fail"  # off by one: it ran, and it can fail


def test_a_not_converted_net_change_is_left_out_of_the_interim_identities():
    # printed before an effect the engine could not take (no_fx_effect), though an effect of -5 is among
    # the figures: CFO + CFI + CFF = 100 against a printed 100 would fail the identity for what the
    # figure is not, a net change after the effect
    rows = [as_pdf(flow("revenue", "H", 500)),
            *cash_flow_half(100, fx=-5, not_converted=True, flows=(70, -30, 60))]
    outcome, why = identity_outcomes(run(rows, balance=False))[("year_to_date", "cf_net_change")]
    assert outcome == "not_checked" and "net_change_cash" in why  # not a false fail
    converted = [as_pdf(flow("revenue", "H", 500)), *cash_flow_half(100, fx=-5, flows=(70, -30, 60))]
    assert identity_outcomes(run(converted, balance=False))[("year_to_date", "cf_net_change")][0] == "fail"


# ---- fix round 1: a failed identity does not leave a PDF figure checked --------------------------------


def test_a_pdf_figure_of_a_statement_that_fails_its_identity_is_quarantined_and_leaves_the_ltm():
    # CFO + CFI + CFF = 80 with an effect of -5 is 75, printed (and stored) 76: the identity fails
    rows = [as_pdf(flow("revenue", "H", 500)), *cash_flow_half(76, fx=-5, flows=(70, -30, 40))]
    rows += [as_pdf(flow(line, "PH", v)) for line, v in (
        ("cfo", 60), ("cfi", -20), ("cff", 30), ("net_change_cash", 65), ("fx_effect", -5))]
    out = run(rows, balance=False)
    assert identity_outcomes(out)[("year_to_date", "cf_net_change")][0] == "fail"
    current = out["year_to_date"]["lines"]["cfo"]["current"]
    assert current["value"] is None and current["status"] == "unverified"
    assert current["reason"] == "pdf_check_failed:identity" and current["mark"] == "—"
    assert out["ltm"]["lines"]["cfo"]["value"] is None  # the figure does not enter the last twelve months


def test_a_pdf_figure_of_a_statement_that_passes_stays_checked():
    rows = [as_pdf(flow("revenue", "H", 500)), *cash_flow_half(75, fx=-5, flows=(70, -30, 40))]
    current = run(rows, balance=False)["year_to_date"]["lines"]["cfo"]["current"]
    assert current["value"] == D(70) and current["mark"] == "P½"
