import json
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import C, facts_of, one_fact

from valor.analysis import COST_OF_CAPITAL, AnalysisError, analyse
from valor.fx import FxBook
from valor.model import NO_FILING_FOR_YEAR
from valor.quote import confirm_by_hand
from valor.report import metrics_tables
from valor.store import Company, QuoteRow

D = Decimal
YEARS = list(range(2012, 2024))


def growing(base, ratio="1.1"):
    return [str(Decimal(base) * Decimal(ratio) ** k) for k in range(len(YEARS))]


def company(**detail):
    base = {"cover_count": {"status": "ok", "shares": "100", "as_of": "2023-12-15"},
            "share_count_check": "ok", "last_annual": {"filed": "2024-02-15"}}
    return Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                   detail={**base, **detail})


def facts():
    revenue = growing(100)
    return facts_of({
        "revenue": revenue, "ebit": [str(Decimal(r) * D("0.2")) for r in revenue],
        "eps_diluted": growing(1), "cfo": [str(Decimal(r) * D("0.3")) for r in revenue],
        "capex_ppe": [-10] * 12, "ppe_net": [str(Decimal(r) * D("0.5")) for r in revenue],
        "dep_ppe": [8] * 12, "total_assets": growing(500), "total_current_liabilities": [100] * 12,
        "equity_attrib": growing(300), "net_profit_attrib": growing(15),
        "income_tax": growing(5), "pretax_profit": growing(20), "total_equity": growing(300),
        "st_debt": [10] * 12, "lt_debt": [90] * 12, "cash": [50] * 12,
    }, years=YEARS)


def quote(price="10"):
    return QuoteRow("c", "2024-04-01T10:00:00", "agreed", D(price), "USD", "2024-03-31", D("2"),
                    {"reason": None})


def run(**kw):
    kw.setdefault("today", date(2024, 4, 5))
    firm = kw.pop("company", None) or company()
    return analyse(firm, facts(), kw.pop("quote", quote()), FxBook({}), **kw)


def q_of(cell):
    return Decimal(cell["value"]).quantize(Decimal("0.000001"))


def test_the_answer_covers_the_requested_years_and_every_group_of_metrics():
    out = run(years=5)
    assert out["fiscal_years"] == [2019, 2020, 2021, 2022, 2023]
    assert set(out["series"]) == {"returns", "cash", "fcf_bridge", "solidity", "growth", "per_share"}
    assert set(out["series"]["growth"]["revenue_yoy"]) == {"2019", "2020", "2021", "2022", "2023"}
    assert out["latest_balance"] == {"fiscal_year": 2023, "period_end": "2023-12-31"}
    assert out["cost_of_capital"] == "0.08" and COST_OF_CAPITAL == D("0.08")
    assert out["window_minimum_years"] == 7


def test_the_cost_of_capital_given_is_the_one_printed():
    assert run(cost_of_capital=D("0.095"))["cost_of_capital"] == "0.095"
    assert run(cost_of_capital=D("0.0000001"))["cost_of_capital"] == "0.0000001"  # not 1E-7


def test_one_year_can_be_shown_and_the_windows_still_see_them_all():
    out = run(years=1)
    assert out["fiscal_years"] == [2023]
    assert set(out["series"]["growth"]["revenue_yoy"]) == {"2023"}
    assert len(out["fcf_cash_means"]["fcf"]["full"]["detail"]["years_used"]) == 11


def test_the_default_is_ten_years_shown():
    assert len(run()["fiscal_years"]) == 10


def test_the_day_decides_whether_the_cover_share_count_is_stale_when_no_quote_dates_it():
    fresh = run(quote=None, today=date(2024, 6, 1))["market"]["shares"]  # 169 days after 2023-12-15
    assert fresh["value"] == D(100) and "notes" not in fresh
    stale = run(quote=None, today=date(2024, 6, 20))["market"]["shares"]  # 188 days
    assert stale["notes"] == ["stale_share_count"] and "E" in stale["mark"]


def test_growth_series_are_computed_year_by_year_from_the_stored_figures():
    growth = run(years=12)["series"]["growth"]
    assert q_of(growth["revenue_yoy"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr3"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr10"]["2023"]) == D("0.100000")
    assert growth["revenue_cagr10"]["2012"]["value"] is None
    assert growth["revenue_cagr10"]["2012"]["reason"] == "insufficient_history:revenue@2002"


def test_the_cash_fcf_means_give_the_last_five_and_the_full_period_with_their_years():
    norm = run()["fcf_cash_means"]
    assert norm["fcf"]["last5"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert len(norm["fcf"]["full"]["detail"]["years_used"]) == 11  # all the stored years, 2013 on
    assert norm["fcf"]["last5"]["mark"] == "✓E"
    assert norm["judgement"] is None
    assert "judgement" not in norm["fcf"]
    assert "last5" in norm["fcf_before_leases"]


def test_a_judgement_window_is_taken_with_its_lynch_category():
    out = run(fcf_window=8, lynch="cyclical")
    judged = out["fcf_cash_means"]["fcf"]["judgement"]
    assert len(judged["detail"]["years_used"]) == 8 and judged["mark"] == "✓EJ"
    assert out["fcf_cash_means"]["judgement"] == {"window": 8, "lynch": "cyclical"}
    assert "judgement" in out["fcf_cash_means"]["fcf_before_leases"]


def test_a_judgement_window_longer_than_the_stored_history_is_a_named_gap_not_an_error():
    out = run(fcf_window=13, lynch="cyclical", years=10)
    judged = out["fcf_cash_means"]["fcf"]["judgement"]
    assert judged["value"] is None and judged["reason"] == "insufficient_history:fcf_window13"
    assert judged.get("detail", {}).get("years_used") == []


def test_a_judgement_window_needs_its_lynch_category_and_at_least_seven_years():
    for kw, message in (({"fcf_window": 8}, "needs --lynch"),
                        ({"lynch": "cyclical"}, "needs --fcf-window"),
                        ({"fcf_window": 6, "lynch": "cyclical"}, "at least 7"),
                        ({"fcf_window": 5, "lynch": "cyclical"}, "at least 7")):
        with pytest.raises(AnalysisError, match=message) as err:
            run(**kw)
        assert err.value.code == "usage"


def test_a_company_with_no_annual_figures_is_an_error_not_an_empty_answer():
    with pytest.raises(AnalysisError, match="no annual figures") as err:
        analyse(company(), [], quote(), FxBook({}), today=date(2024, 4, 5))
    assert err.value.code == "no_data"


def test_the_market_block_has_the_price_the_cap_the_evs_the_yields_and_the_ratios():
    market = run()["market"]
    assert market["quote"]["status"] == "agreed" and market["price"]["mark"] == "Q"
    assert market["market_cap"]["value"] == D("1000")
    assert set(market["ev"]) == {"adjusted", "with_leases", "pension_associates", "conservative"}
    assert market["ev"]["adjusted"]["value"] == D("1050")  # 1000 + 100 - 50
    assert set(market["yields"]) >= {"fcf_yield_adjusted_last5", "fcf_yield_adjusted_full",
                                     "fcf_yield_adjusted_with_leases_last5",
                                     "fcf_yield_conservative_last5"}
    assert set(market["ratios"]) == {"per", "ev_ebit", "price_book"}
    assert market["ratios"]["per"]["value"] is not None and market["ratios"]["per"]["mark"] == "Q"
    assert market["per_share_guard"] is None


def test_the_ratios_use_the_latest_year_the_adjusted_ev_and_the_market_cap():
    ratios = run()["market"]["ratios"]
    eps, ebit = facts_value("eps_diluted"), facts_value("ebit")
    assert abs(D(ratios["per"]["value"]) - D(10) / eps) < D("1e-9")
    assert abs(D(ratios["ev_ebit"]["value"]) - D(1050) / ebit) < D("1e-9")
    assert abs(D(ratios["price_book"]["value"]) - D(1000) / facts_value("equity_attrib")) < D("1e-9")


def facts_value(line):
    return next(f.value for f in facts() if f.line_item == line and f.fiscal_year == 2023)


def test_the_quote_block_tells_what_the_store_holds_even_when_the_quote_failed():
    failed = replace(quote(), status="disagree", price=None, price_date=None,
                     detail={"reason": "sources_differ", "errors": {"x": "boom"},
                             "sources": {"alphavantage": {"price": "1"}}})
    market = run(quote=failed)["market"]
    assert market["quote"]["reason"] == "sources_differ"
    assert market["quote"]["errors"] == {"x": "boom"}
    assert market["quote"]["sources"] == {"alphavantage": {}}
    assert market["price"]["reason"] == "quote_disagree:sources_differ"
    assert market["market_cap"]["value"] is None


def test_without_a_stored_quote_the_market_block_is_all_nulls_with_the_reason():
    market = run(quote=None)["market"]
    assert market["quote"] is None
    assert market["price"]["reason"] == "quote_not_stored" and market["market_cap"]["value"] is None
    assert market["yields"]["fcf_yield_adjusted_last5"]["value"] is None


def test_the_data_missing_from_the_latest_filing_is_said_in_the_answer_and_on_the_market_figures():
    lag = {"form": "10-Q", "filed": "2024-03-01", "accession": "A"}
    out = run(company=company(xbrl_lag=lag))
    assert out["xbrl_lag"] == lag
    assert "xbrl_lag:10-Q:2024-03-01" in out["market"]["price"]["notes"]
    assert out["market"]["ev"]["adjusted"]["detail"]["xbrl_lag"] == lag
    assert out["warnings"] == ["data from the latest filing are missing: the 10-Q filed on "
                               "2024-03-01 is not in the XBRL facts yet"]
    assert run()["xbrl_lag"] is None and run()["warnings"] == []


def test_the_averages_of_roce_and_roic_leave_out_years_that_mean_nothing():
    avg = run()["averages"]
    assert set(avg["roce"]) == {"last5", "full"} and set(avg["roic"]) == {"last5", "full"}
    assert avg["roic"]["full"]["value"] is not None


def test_the_last_five_years_average_uses_exactly_the_last_five_years():
    avg = run()["averages"]
    for name in ("roce", "roic"):
        assert avg[name]["last5"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
        assert len(avg[name]["full"]["detail"]["years_used"]) > 5


def test_the_leases_and_conservative_yields_use_the_fcf_before_leases_and_the_plain_one_the_fcf():
    extra = facts_of({"lease_principal_paid": [-5] * 12, "total_liabilities": [300] * 12,
                      "lease_current": [2] * 12, "lease_noncurrent": [8] * 12}, years=YEARS)
    out = analyse(company(), facts() + extra, quote(), FxBook({}), today=date(2024, 4, 5))
    norm, market = out["fcf_cash_means"], out["market"]
    plain = D(norm["fcf"]["last5"]["value"])
    before = D(norm["fcf_before_leases"]["last5"]["value"])
    assert abs(before - plain - 5) < D("1e-9")  # the lease principal is the only difference
    for key, flow, ev in (("fcf_yield_adjusted_last5", plain, "adjusted"),
                          ("fcf_yield_adjusted_with_leases_last5", before, "with_leases"),
                          ("fcf_yield_conservative_last5", before, "conservative")):
        got = market["yields"][key]
        assert got["value"] is not None, key
        assert abs(D(got["value"]) - flow / D(market["ev"][ev]["value"])) < D("1e-9"), key


def test_counts_and_stability_are_given_for_the_shown_years(rich_default):
    out = run()
    assert out["counts"]["falling_revenue_years"]["value"] == D("0")
    assert out["counts"]["falling_eps_years"]["value"] == D("0")
    assert set(out["stability"]) == {"revenue_growth", "ebit_margin", "roic"}
    assert out["stability"]["ebit_margin"]["stdev"]["value"] is not None
    assert out["stability"]["revenue_growth"]["min"]["value"] is not None
    assert out["stability"]["roic"]["max"]["value"] is not None


# --- the wiring of every series, pinned on a company whose lines all differ ----------------------
def _grow(base, ratio, dips=None):
    out = [D(base) * D(ratio) ** k for k in range(len(YEARS))]
    for k, factor in (dips or {}).items():
        out[k] = out[k] * D(factor)
    return out


RICH = {
    "revenue": _grow(100, "1.1", {5: "0.9"}), "gross_profit": None, "ebit": _grow(20, "1.12"),
    "eps_diluted": _grow(1, "1.05", {3: "0.8", 8: "0.9"}), "shares_diluted": _grow(100, "0.98"),
    "dps": _grow("0.4", "1.03"), "dividends_paid": [-30] * 12, "cfo": _grow(60, "1.07"),
    "capex_ppe": [-10] * 12, "ppe_net": None, "dep_ppe": [8] * 12, "sbc": [3] * 12,
    "net_profit": _grow(16, "1.1"), "net_profit_attrib": _grow(15, "1.1"),
    "income_tax": _grow(5, "1.1"), "pretax_profit": _grow(20, "1.1"),
    "total_assets": _grow(500, "1.1"), "total_current_liabilities": [100] * 12,
    "total_current_assets": [150] * 12, "equity_attrib": _grow(300, "1.1"), "total_equity": None,
    "minorities_bs": [20] * 12, "st_debt": [10] * 12, "lt_debt": [90] * 12, "cash": [50] * 12,
    "marketable_current": [25] * 12, "marketable_noncurrent": [15] * 12,
    "lease_current": [2] * 12, "lease_noncurrent": [8] * 12, "lease_principal_paid": [-5] * 12,
    "lease_interest": [1] * 12, "interest_expense_debt": [4] * 12, "goodwill": [60] * 12,
    "client_funds_assets": [70] * 12, "client_funds_obligations": [65] * 12,
    "total_liabilities": [300] * 12, "pension_deficit": [7] * 12, "associates_investments": [3] * 12,
}
RICH["gross_profit"] = [r * D("0.6") for r in RICH["revenue"]]
RICH["ppe_net"] = [r * D("0.5") for r in RICH["revenue"]]
RICH["total_equity"] = [e + 20 for e in RICH["equity_attrib"]]


def rich(line, year):
    return RICH[line][year - 2012]


@pytest.fixture(scope="module")
def rich_default():
    return run_rich()


def run_rich(**kw):
    kw.setdefault("today", date(2024, 4, 5))
    kw.setdefault("years", 12)
    return analyse(kw.pop("company", None) or company(), facts_of(RICH, years=YEARS),
                   kw.pop("quote", quote()), FxBook({}), **kw)


def near(cell, expected):
    assert cell["value"] is not None, cell
    assert abs(D(cell["value"]) - expected) < D("1e-12"), (cell["value"], expected)


def mean(a, b):
    return (a + b) / 2


def expected_roic(y, leases=False):
    def capital(t):
        return rich("total_equity", t) + 100 - 75 + (10 if leases else 0)
    tax = rich("income_tax", y) / rich("pretax_profit", y)
    return rich("ebit", y) * (1 - tax) / mean(capital(y - 1), capital(y))


def expected_maintenance(y):
    growth = mean(D("0.5"), D("0.5")) * max(rich("revenue", y) - rich("revenue", y - 1), 0)
    return min(D(10), max(10 - growth, D(4))), growth


def test_the_returns_group_gives_the_hand_computed_values_of_each_line(rich_default):
    r = rich_default["series"]["returns"]
    y = 2023
    assert set(r) == {"roe", "roce", "roic", "roic_with_leases", "tax_rate", "gross_margin",
                      "ebit_margin", "net_margin"}
    near(r["roe"]["2023"], rich("net_profit_attrib", y)
         / mean(rich("equity_attrib", y - 1), rich("equity_attrib", y)))
    ce = {t: rich("total_assets", t) - 100 for t in (y - 1, y)}
    near(r["roce"]["2023"], rich("ebit", y) / mean(ce[y - 1], ce[y]))
    near(r["roic"]["2023"], expected_roic(y))
    near(r["roic_with_leases"]["2023"], expected_roic(y, leases=True))
    assert r["roic"]["2023"]["value"] != r["roic_with_leases"]["2023"]["value"]
    near(r["tax_rate"]["2023"], D("0.25"))
    near(r["gross_margin"]["2023"], D("0.6"))
    near(r["ebit_margin"]["2023"], rich("ebit", y) / rich("revenue", y))
    near(r["net_margin"]["2023"], rich("net_profit_attrib", y) / rich("revenue", y))


def test_the_cash_group_gives_the_hand_computed_values_of_each_line(rich_default):
    c = rich_default["series"]["cash"]
    y = 2023
    maintenance, growth = expected_maintenance(y)
    assert maintenance == 4 and growth > 10  # the floor binds: growth capex is not maintenance
    assert set(c) == {"capex", "growth_capex", "maintenance_capex", "fcf", "fcf_before_leases",
                      "fcf_simple", "fcf_simple_before_leases", "fcf_minus_sbc", "cash_conversion",
                      "wc_change", "fcf_simple_ex_wc", "accruals", "capex_revenue", "sbc_revenue",
                      "fcf_normalised", "fcf_normalised_before_leases", "fcf_normalised_total_capex",
                      "fcf_normalised_total_capex_before_leases"}
    near(c["capex"]["2023"], D(10))
    near(c["growth_capex"]["2023"], growth)
    near(c["maintenance_capex"]["2023"], maintenance)
    cfo = rich("cfo", y)
    near(c["fcf"]["2023"], cfo - 5 - maintenance)
    near(c["fcf_before_leases"]["2023"], cfo - maintenance)
    near(c["fcf_simple"]["2023"], cfo - 10 - 5)
    near(c["fcf_minus_sbc"]["2023"], cfo - 5 - maintenance - 3)
    near(c["cash_conversion"]["2023"], (cfo - 5 - maintenance) / rich("net_profit_attrib", y))
    near(c["accruals"]["2023"], cfo - rich("net_profit", y))
    near(c["capex_revenue"]["2023"], 10 / rich("revenue", y))
    near(c["sbc_revenue"]["2023"], 3 / rich("revenue", y))


def test_the_solidity_group_gives_the_hand_computed_values_of_each_line(rich_default):
    s = rich_default["series"]["solidity"]
    y = 2023
    ebit = rich("ebit", y)
    assert set(s) == {"financial_debt", "liquid", "net_debt", "net_debt_with_noncurrent_securities",
                      "leases", "net_debt_ebit", "net_debt_leases_ebit", "ebit_without_leases",
                      "net_debt_ebit_ex_leases", "interest_cover", "interest_cover_paid",
                      "current_ratio", "goodwill_equity", "goodwill_assets", "client_float"}
    near(s["financial_debt"]["2023"], D(100))
    near(s["liquid"]["2023"], D(75))
    near(s["net_debt"]["2023"], D(25))
    near(s["net_debt_with_noncurrent_securities"]["2023"], D(10))
    near(s["leases"]["2023"], D(10))
    near(s["net_debt_ebit"]["2023"], 25 / ebit)
    near(s["net_debt_leases_ebit"]["2023"], 35 / ebit)
    near(s["ebit_without_leases"]["2023"], ebit - 1)
    near(s["net_debt_ebit_ex_leases"]["2023"], 25 / (ebit - 1))
    near(s["interest_cover"]["2023"], ebit / 4)
    near(s["current_ratio"]["2023"], D("1.5"))
    near(s["goodwill_equity"]["2023"], 60 / rich("total_equity", y))
    near(s["goodwill_assets"]["2023"], 60 / rich("total_assets", y))
    near(s["client_float"]["2023"], D(5))


def test_the_growth_group_takes_each_rate_from_its_own_series(rich_default):
    gr = rich_default["series"]["growth"]
    assert set(gr) == {f"{n}_{k}" for n in ("revenue", "ebit", "eps_diluted", "fcf_normalised")
                       for k in ("yoy", "cagr3", "cagr5", "cagr10")}
    # the normalised figure needs the D&A, which RICH does not give: the same company with 12 a year
    with_da = analyse(company(), facts_of({**RICH, "da_total": [12] * 12}, years=YEARS), quote(),
                      FxBook({}), today=date(2024, 4, 5), years=12)["series"]["growth"]

    def fcf(y):  # profit + D&A - lease principal - maintenance capex
        return rich("net_profit", y) + 12 - 5 - expected_maintenance(y)[0]

    def cagr(start, end, n):
        return ((end / start).ln() / n).exp() - 1

    for name, line in (("revenue", None), ("ebit", None), ("eps_diluted", None), ("fcf_normalised", fcf)):
        def at(y, name=name, line=line):
            return line(y) if line else rich(name, y)
        rates = with_da if line else gr
        near(rates[f"{name}_yoy"]["2023"], at(2023) / at(2022) - 1)
        for n in (3, 5, 10):
            near(rates[f"{name}_cagr{n}"]["2023"], cagr(at(2023 - n), at(2023), n))
    assert gr["revenue_yoy"]["2023"]["value"] != gr["ebit_yoy"]["2023"]["value"]


def test_the_per_share_group_gives_each_line_its_own_figures(rich_default):
    p = rich_default["series"]["per_share"]
    y = 2023
    assert set(p) == {"eps_diluted", "shares_diluted", "shares_change", "dps", "payout",
                      "dps_over_eps"}
    near(p["eps_diluted"]["2023"], rich("eps_diluted", y))
    near(p["shares_diluted"]["2023"], rich("shares_diluted", y))
    near(p["shares_change"]["2023"], D("0.98") - 1)
    near(p["dps"]["2023"], rich("dps", y))
    near(p["payout"]["2023"], 30 / rich("net_profit_attrib", y))
    near(p["dps_over_eps"]["2023"], rich("dps", y) / rich("eps_diluted", y))


def test_counts_stability_and_averages_come_from_the_series_they_are_named_after(rich_default):
    out = rich_default
    assert out["counts"]["falling_revenue_years"]["value"] == D(1)  # 2017
    assert out["counts"]["falling_revenue_years"]["detail"]["years_used"] == list(range(2013, 2024))
    assert out["counts"]["falling_eps_years"]["value"] == D(2)  # 2015 and 2020
    returns = out["series"]["returns"]
    for name, shown in (("ebit_margin", returns["ebit_margin"]), ("roic", returns["roic"])):
        values = [D(v["value"]) for v in shown.values() if v["value"] is not None]
        assert D(out["stability"][name]["min"]["value"]) == min(values)
        assert D(out["stability"][name]["max"]["value"]) == max(values)
    yoys = [D(v["value"]) for v in out["series"]["growth"]["revenue_yoy"].values()
            if v["value"] is not None]
    assert D(out["stability"]["revenue_growth"]["min"]["value"]) == min(yoys)
    assert out["stability"]["revenue_growth"]["max"]["detail"]["years_used"] == \
        list(range(2013, 2024))
    for name in ("roce", "roic"):
        cells = {int(y): v for y, v in returns[name].items() if v["value"] is not None}
        avg = out["averages"][name]
        assert avg["full"]["detail"]["years_used"] == sorted(cells)
        near(avg["full"], sum(D(v["value"]) for v in cells.values()) / len(cells))
        last5 = [cells[y] for y in range(2019, 2024)]
        near(avg["last5"], sum(D(v["value"]) for v in last5) / 5)
    assert out["averages"]["roce"]["last5"]["value"] != out["averages"]["roic"]["last5"]["value"]


def test_the_top_level_shape_and_the_company_fields_are_exact():
    out = run_rich(years=5)
    assert set(out) == {"company", "ticker", "currency", "fetched_on", "fiscal_years", "history",
                        "latest_balance", "series", "counts", "stability", "averages",
                        "fcf_cash_means", "fcf_contrast", "market", "xbrl_lag", "warnings", "cost_of_capital",
                        "window_minimum_years", "client_funds_years"}
    assert out["client_funds_years"] == [2019, 2020, 2021, 2022, 2023]  # RICH holds client money
    assert (out["company"], out["ticker"], out["currency"], out["fetched_on"]) == (
        "Synth", "SYN", "USD", "2026-10-21")
    assert out["history"] == {"first_year": 2012, "years_with_data": 12}
    assert set(out["counts"]) == {"falling_revenue_years", "falling_eps_years"}
    assert set(out["fcf_cash_means"]) == {"fcf", "fcf_before_leases", "judgement"}
    assert set(out["fcf_cash_means"]["fcf"]) == {"last5", "full"}
    assert set(out["market"]) == {"quote", "price", "shares", "market_cap", "per_share_guard",
                                  "ev", "yields", "ratios"}
    from test_analysis_fcf_yields import NEW_KEYS  # here, not on top: that module imports this one

    assert set(out["market"]["yields"]) == {
        f"fcf_yield_{kind}_{window}" for kind in ("adjusted", "adjusted_with_leases", "conservative")
        for window in ("last5", "full")} | {"fcf_simple_yield_adjusted_last5",
                                            "fcf_simple_yield_conservative_last5"} | NEW_KEYS


def test_the_simple_yields_are_the_window_mean_of_the_simple_flow_over_each_ev(rich_default):
    market = rich_default["market"]
    ev = {k: v["value"] for k, v in market["ev"].items()}
    series = rich_default["series"]["cash"]
    simple = [D(series["fcf_simple"][str(y)]["value"]) for y in rich_default["fiscal_years"][-5:]]
    before = [D(series["fcf_simple_before_leases"][str(y)]["value"])
              for y in rich_default["fiscal_years"][-5:]]
    near(market["yields"]["fcf_simple_yield_adjusted_last5"], sum(simple) / 5 / ev["adjusted"])
    near(market["yields"]["fcf_simple_yield_conservative_last5"],
         sum(before) / 5 / ev["conservative"])


def test_the_new_series_are_in_the_yearly_tables(rich_default):
    assert "fcf_simple_before_leases" in rich_default["series"]["cash"]
    assert "interest_cover_paid" in rich_default["series"]["solidity"]


def test_the_market_block_values_are_the_hand_computed_ones(rich_default):
    market = rich_default["market"]
    assert market["shares"]["value"] == D(100) and market["price"]["value"] == D(10)
    assert market["market_cap"]["value"] == D(1000)
    ev = {k: v["value"] for k, v in market["ev"].items()}
    # cap 1000 + debt 100 + minorities 20 - liquid 75 = 1045; + leases 10; + pension 7 - associates 3
    assert ev["adjusted"] == D(1045) and ev["with_leases"] == D(1055)
    assert ev["pension_associates"] == D(1049)
    # cap + all liabilities 300 - client obligations 65 + minorities 20 - liquid 75
    assert ev["conservative"] == D(1180)
    norm = rich_default["fcf_cash_means"]
    for key, flow, which in (("fcf_yield_adjusted_last5", norm["fcf"]["last5"], "adjusted"),
                             ("fcf_yield_conservative_full", norm["fcf_before_leases"]["full"],
                              "conservative")):
        near(market["yields"][key], D(flow["value"]) / ev[which])
    near(market["ratios"]["per"], D(10) / rich("eps_diluted", 2023))
    near(market["ratios"]["ev_ebit"], D(1045) / rich("ebit", 2023))
    near(market["ratios"]["price_book"], D(1000) / rich("equity_attrib", 2023))


def test_the_quote_block_of_a_good_quote_has_every_field_of_the_row():
    row = replace(quote(), detail={"reason": None, "errors": {"x": "e"}, "notes": ["n"],
                                   "sources": {"alphavantage": {"price": "10", "currency": "USD"}}})
    assert run_rich(quote=row)["market"]["quote"] == {
        "status": "agreed", "price": D(10), "currency": "USD", "price_date": "2024-03-31",
        "fetched_at": "2024-04-01T10:00:00", "adr_ratio": D(2), "reason": None,
        "errors": {"x": "e"}, "notes": ["n"],
        "sources": {"alphavantage": {"price": "10", "currency": "USD"}}}


def test_a_split_after_the_filing_blocks_the_per_share_ratios_and_says_why():
    split = company(share_count_check="jump")
    market = run_rich(company=split)["market"]
    assert market["per_share_guard"] == "share_count_check:jump"
    assert market["ratios"]["per"]["value"] is None
    assert market["ratios"]["per"]["reason"] == "per_share_refused:share_count_check:jump"


# --- the windows look at every stored year; --years only trims what is shown -------------------
def test_years_only_trims_what_is_shown_and_never_the_windows():
    full = run_rich(years=12)
    short = run_rich(years=3)
    assert short["fiscal_years"] == [2021, 2022, 2023]
    assert set(short["series"]["returns"]["roe"]) == {"2021", "2022", "2023"}
    for key in ("fcf", "fcf_before_leases"):
        assert short["fcf_cash_means"][key] == full["fcf_cash_means"][key]
    assert short["fcf_cash_means"]["fcf"]["full"]["detail"]["years_used"] == list(range(2013, 2024))
    assert short["averages"] == full["averages"]
    assert short["counts"] == full["counts"] and short["stability"] == full["stability"]
    judged = run_rich(years=3, fcf_window=7, lynch="cyclical")["fcf_cash_means"]["fcf"]["judgement"]
    assert judged["detail"]["years_used"] == list(range(2017, 2024)) and judged["mark"] == "✓EJ"
    assert short["market"] == full["market"]


# --- usage checks ---------------------------------------------------------------------------
LYNCH = ("slow_grower", "stalwart", "fast_grower", "cyclical", "turnaround", "asset_play")


def test_only_the_six_lynch_categories_justify_a_window():
    for category in LYNCH:
        out = run(fcf_window=8, lynch=category)
        assert out["fcf_cash_means"]["judgement"] == {"window": 8, "lynch": category}
    for wrong in ("", "growth", "Cyclical", "cyclical "):
        with pytest.raises(AnalysisError, match="Lynch category") as err:
            run(fcf_window=8, lynch=wrong)
        assert err.value.code == "usage"


def test_the_cost_of_capital_must_lie_strictly_between_zero_and_one():
    for ok in ("0.01", "0.5", "0.99"):
        assert run(cost_of_capital=D(ok))["cost_of_capital"] == ok
    for bad in ("0", "1", "-0.1", "8", "1.5"):
        with pytest.raises(AnalysisError, match="between 0 and 1") as err:
            run(cost_of_capital=D(bad))
        assert err.value.code == "usage"


def test_the_years_shown_must_be_at_least_one():
    for bad in (0, -1):
        with pytest.raises(AnalysisError, match="at least 1") as err:
            run(years=bad)
        assert err.value.code == "usage"


def test_a_fault_inside_a_metric_is_not_reported_as_a_usage_error(monkeypatch):
    def boom(g, y):
        raise ValueError("internal")

    monkeypatch.setattr("valor.analysis.capex.fcf_before_leases", boom)  # read only by the windows
    with pytest.raises(ValueError, match="internal") as err:
        run(fcf_window=8, lynch="cyclical")
    assert not isinstance(err.value, AnalysisError)


# --- an unconfirmed close is never shown -------------------------------------------------------
def _unconfirmed(status, reason):
    return replace(quote(), status=status, price=None, price_date=None,
                   detail={"reason": reason, "errors": {}, "notes": ["premium refused"],
                           "sources": {"alphavantage": {"price": "123.4", "currency": "USD",
                                                        "price_date": "2024-03-28"}}})


def test_a_single_source_or_disputed_row_shows_no_price_of_any_source_but_its_notes():
    for status in ("single_source", "disagree"):
        block = run(quote=_unconfirmed(status, f"{status}:x"))["market"]["quote"]
        assert block["sources"] == {"alphavantage": {"currency": "USD", "price_date": "2024-03-28"}}
        assert block["notes"] == ["premium refused"] and block["price"] is None
        assert "123.4" not in repr(block["sources"])


def test_a_confirmed_row_keeps_what_the_sources_said():
    row = replace(quote(), detail={"reason": None, "sources": {"alphavantage": {"price": "10"}}})
    assert run(quote=row)["market"]["quote"]["sources"] == {"alphavantage": {"price": "10"}}
    manual = replace(row, status="manual", detail={
        **row.detail, "confirmation": {"checked_against": "alphavantage"}})
    assert run(quote=manual)["market"]["quote"]["sources"] == {"alphavantage": {"price": "10"}}


# --- a disputed close never leaves the engine ---------------------------------------------------
AV_CLOSE, TYPED_CLOSE = "1234.56", "1357.91"


def _disputed_row():
    seen = {"price": AV_CLOSE, "currency": "USD", "price_date": "2024-03-28"}
    decision, check = confirm_by_hand(D(TYPED_CLOSE), date(2024, 3, 28), "USD", "Google Finance", seen)
    assert decision.status == "disagree" and AV_CLOSE in decision.reason  # the stored reason has them
    return QuoteRow("c", "2024-04-01T10:00:00", "disagree", None, None, None, None,
                    {"reason": decision.reason, "errors": {}, "notes": [],
                     "sources": {"alphavantage": seen}, "given_by": "Josemi",
                     "confirmation": check})


def test_a_disputed_quote_prints_neither_close_anywhere_in_the_answer():
    out = run_rich(quote=_disputed_row())
    text = json.dumps(out, default=str)
    assert AV_CLOSE not in text and TYPED_CLOSE not in text
    assert out["market"]["quote"]["reason"] == "price_mismatch"
    assert out["market"]["price"]["reason"] == "quote_disagree:price_mismatch"
    assert out["market"]["market_cap"]["reason"] == "missing_input:price(quote_disagree:price_mismatch)"


def test_a_manual_close_that_was_not_compared_hides_the_alphavantage_close_but_a_compared_one_keeps_it():
    seen = {"price": AV_CLOSE, "currency": "USD", "price_date": "2024-03-28"}
    kept = {"alphavantage": seen}
    base = replace(quote(), status="manual", detail={"sources": kept})
    unchecked = replace(base, detail={"sources": kept, "confirmation": {
        "checked_against": None, "read_from": "Google Finance", "why": "not_comparable"}})
    checked = replace(base, detail={"sources": kept, "confirmation": {
        "checked_against": "alphavantage", "read_from": "Google Finance"}})
    no_check = replace(base, detail={"sources": kept})
    assert run(quote=unchecked)["market"]["quote"]["sources"] == {
        "alphavantage": {"currency": "USD", "price_date": "2024-03-28"}}
    assert run(quote=no_check)["market"]["quote"]["sources"] == {
        "alphavantage": {"currency": "USD", "price_date": "2024-03-28"}}
    assert run(quote=checked)["market"]["quote"]["sources"] == kept


# --- a year with no report in the middle of the series -------------------------------------------
def without_the_2018_report():
    return [one_fact(f.line_item, 2018, C(None, reason=NO_FILING_FOR_YEAR), 2012)
            if f.fiscal_year == 2018 else f for f in facts()]


def test_a_missing_report_is_named_in_the_windows_the_counts_and_the_footnotes():
    out = analyse(company(), without_the_2018_report(), quote(), FxBook({}), today=date(2024, 4, 5))
    # the 2019 figures read the 2018 balance: the window is voided, not shrunk to four years
    assert out["averages"]["roic"]["last5"]["value"] is None
    assert out["averages"]["roic"]["last5"]["reason"] == "filing_missing:total_equity@2018"
    assert out["fcf_cash_means"]["fcf"]["last5"]["reason"] == "filing_missing:ppe_net@2018"
    # the count does not compare 2017 with 2019 as if they were consecutive years
    assert out["counts"]["falling_revenue_years"]["reason"] == "filing_missing:revenue@2018"
    tables = metrics_tables(out)
    assert "- [1] falta el informe de 2018 en mitad de la serie" in tables["metrics_returns"]
    assert "filing_missing" not in tables["metrics_returns"]
    assert "insufficient_history:total_equity@2018" not in tables["metrics_returns"]


def _rich_inside_debt():
    """RICH with the long-term debt of 2023 tagged as holding the finance leases (lease lines tagged)."""
    lines = {k: list(v) for k, v in RICH.items()}
    inside = C(90, concept="us-gaap:LongTermDebtAndCapitalLeaseObligations")
    lines["lt_debt"] = [*lines["lt_debt"][:-1], inside]
    lines["interest_paid"] = [-5] * 12  # not the 4 of interest_expense_debt: the two covers differ
    return analyse(company(), facts_of(lines, years=YEARS), quote(), FxBook({}),
                   today=date(2024, 4, 5), years=12)


def test_the_simple_yield_does_not_charge_the_leases_twice_in_a_year_inside_the_debt():
    out = _rich_inside_debt()
    market, last = out["market"], rich("cfo", 2023)
    flows = [rich("cfo", y) - 10 - (0 if y == 2023 else 5) for y in range(2019, 2024)]
    assert flows[-1] == last - 10  # 2023: cfo - capex, the principal of 5 is already in the debt
    cell = market["yields"]["fcf_simple_yield_adjusted_last5"]
    near(cell, sum(flows) / 5 / market["ev"]["adjusted"]["value"])
    assert cell["mark"].endswith("J") and "leases_inside_debt" in cell["notes"]
    # the series of the plain simple FCF still charges it: that is what the flow must not copy
    near(out["series"]["cash"]["fcf_simple"]["2023"], last - 10 - 5)
    near(out["series"]["cash"]["fcf_simple_before_leases"]["2023"], last - 10)


def test_the_paid_interest_cover_is_ebit_over_the_interest_paid_for_a_year_of_the_series():
    out = _rich_inside_debt()
    near(out["series"]["solidity"]["interest_cover_paid"]["2023"], rich("ebit", 2023) / 5)


def test_a_mean_of_the_simple_fcf_across_a_restated_basis_is_a_gap():
    event = {"id": "restated_basis", "first_fiscal_year": 2022, "lines": ["cfo"]}
    out = run(company=company(basis_events=[event]))
    for key in ("fcf_simple_yield_adjusted_last5", "fcf_simple_yield_conservative_last5"):
        cell = out["market"]["yields"][key]
        assert cell["value"] is None and "restated_basis:2022" in cell["reason"], cell
