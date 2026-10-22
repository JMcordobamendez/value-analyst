from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import COST_OF_CAPITAL, AnalysisError, analyse
from valor.fx import FxBook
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
    return QuoteRow("c", "2024-04-01T10:00:00", "agreed", D(price), "USD", "2024-03-31", None,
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
    assert set(out["series"]) == {"returns", "cash", "solidity", "growth", "per_share"}
    assert set(out["series"]["growth"]["revenue_yoy"]) == {"2019", "2020", "2021", "2022", "2023"}
    assert out["latest_balance"] == {"fiscal_year": 2023, "period_end": "2023-12-31"}
    assert out["cost_of_capital"] == "0.08" and COST_OF_CAPITAL == D("0.08")
    assert out["window_minimum_years"] == 7


def test_the_cost_of_capital_given_is_the_one_printed():
    assert run(cost_of_capital=D("0.095"))["cost_of_capital"] == "0.095"


def test_growth_series_are_computed_year_by_year_from_the_stored_figures():
    growth = run(years=12)["series"]["growth"]
    assert q_of(growth["revenue_yoy"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr3"]["2023"]) == D("0.100000")
    assert q_of(growth["revenue_cagr10"]["2023"]) == D("0.100000")
    assert growth["revenue_cagr10"]["2012"]["value"] is None
    assert growth["revenue_cagr10"]["2012"]["reason"] == "insufficient_history:revenue@2002"


def test_the_normalised_fcf_gives_the_last_five_and_the_full_period_with_their_years():
    norm = run()["normalised_fcf"]
    assert norm["fcf"]["last5"]["detail"]["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert len(norm["fcf"]["full"]["detail"]["years_used"]) == 10
    assert norm["fcf"]["last5"]["mark"] == "✓E"
    assert norm["judgement"] is None
    assert "judgement" not in norm["fcf"]
    assert "last5" in norm["fcf_before_leases"]


def test_a_judgement_window_is_taken_with_its_lynch_category():
    out = run(fcf_window=8, lynch="cyclical")
    judged = out["normalised_fcf"]["fcf"]["judgement"]
    assert len(judged["detail"]["years_used"]) == 8 and judged["mark"] == "✓EJ"
    assert out["normalised_fcf"]["judgement"] == {"window": 8, "lynch": "cyclical"}
    assert "judgement" in out["normalised_fcf"]["fcf_before_leases"]


def test_a_judgement_window_longer_than_the_history_shown_is_a_named_gap_not_an_error():
    out = run(fcf_window=11, lynch="cyclical", years=10)
    judged = out["normalised_fcf"]["fcf"]["judgement"]
    assert judged["value"] is None and judged["reason"] == "insufficient_history:fcf_window11"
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
                             "sources": {"alphavantage": "1"}})
    market = run(quote=failed)["market"]
    assert market["quote"]["reason"] == "sources_differ"
    assert market["quote"]["errors"] == {"x": "boom"}
    assert market["quote"]["sources"] == {"alphavantage": "1"}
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
    norm, market = out["normalised_fcf"], out["market"]
    plain = D(norm["fcf"]["last5"]["value"])
    before = D(norm["fcf_before_leases"]["last5"]["value"])
    assert abs(before - plain - 5) < D("1e-9")  # the lease principal is the only difference
    for key, flow, ev in (("fcf_yield_adjusted_last5", plain, "adjusted"),
                          ("fcf_yield_adjusted_with_leases_last5", before, "with_leases"),
                          ("fcf_yield_conservative_last5", before, "conservative")):
        got = market["yields"][key]
        assert got["value"] is not None, key
        assert abs(D(got["value"]) - flow / D(market["ev"][ev]["value"])) < D("1e-9"), key


def test_counts_and_stability_are_given_for_the_shown_years():
    out = run()
    assert out["counts"]["falling_revenue_years"]["value"] == D("0")
    assert out["counts"]["falling_eps_years"]["value"] == D("0")
    assert set(out["stability"]) == {"revenue_growth", "ebit_margin", "roic"}
    assert out["stability"]["ebit_margin"]["stdev"]["value"] is not None
    assert out["stability"]["revenue_growth"]["min"]["value"] is not None
    assert out["stability"]["roic"]["max"]["value"] is not None
