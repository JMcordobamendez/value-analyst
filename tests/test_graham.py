from datetime import date, timedelta
from decimal import Decimal

import pytest
from metric_support import facts_of

from valor.analysis import AnalysisError
from valor.fx import FxBook
from valor.metrics.graham import graham
from valor.model import Fact, Source, Status
from valor.store import Company, QuoteRow

D = Decimal
YEARS = list(range(2012, 2024))
TODAY = date(2024, 4, 5)
COVER = {"status": "ok", "shares": "100", "as_of": "2023-12-15"}


def usd_book(rate="1.25"):
    """A USD rate every five days around 2023: the average of that year is the rate itself."""
    day, rows = date(2022, 12, 20), []
    while day <= date(2024, 4, 5):
        rows.append((day, D(rate)))
        day += timedelta(days=5)
    return FxBook({"USD": rows})


def world(years=YEARS, **lines):
    """A synthetic company that sits exactly on the edge of every criterion: revenue 2,400 M EUR
    at 1.25, a current ratio of 2, long-term debt equal to the net current assets, EPS 3 then 4
    (a third of growth is 4 over 3), a PER of 10 and a P/B of 4/3."""
    n = len(years)
    base = {
        "revenue": [3_000_000_000] * n, "total_current_assets": [400] * n,
        "total_current_liabilities": [200] * n, "lt_debt": [200] * n,
        "net_profit_attrib": [50] * n, "dividends_paid": [-10] * n,
        "eps_diluted": [3] * (n - 3) + [4] * 3, "equity_attrib": [3000] * n}
    for line, given in lines.items():
        if isinstance(given, dict) and given:  # {year: figure}: change those years only
            by_year = dict(zip(years, base[line], strict=True))
            base[line] = [given.get(y, by_year[y]) for y in years]
        else:  # a whole series, or {}: the filer does not tag the line at all
            base[line] = given
    return facts_of(base, years=years)


def run(facts=None, *, price="40", currency="USD", check="ok", cover=COVER, fx=None, **kw):
    """``graham`` on a synthetic company with a hand-given price; returns the criteria by id."""
    company = Company("c", "Synth", ticker="SYN", currency=currency, fetched_on="2026-10-21",
                      detail={"cover_count": cover, "share_count_check": check,
                              "last_annual": {"filed": "2024-02-15"}})
    quote = None if price is None else QuoteRow(
        "c", "2024-04-01T10:00:00", "manual", D(price), currency, "2024-03-31", None,
        {"reason": None})
    out = graham(company, facts or world(), quote, fx or usd_book(), today=TODAY, **kw)
    return {c["id"]: c for c in out["criteria"]}, out


def verdicts(crit):
    return {k: v["verdict"] for k, v in crit.items()}


def test_a_company_on_the_edge_of_every_criterion_passes_six_and_the_dividends_are_short_of_history():
    crit, out = run()
    assert list(crit) == ["size", "liquidity", "earnings", "dividends", "eps_growth", "per", "price_book"]
    assert verdicts(crit) == {
        "size": "pass", "liquidity": "pass", "earnings": "pass", "dividends": "unknown",
        "eps_growth": "pass", "per": "pass", "price_book": "pass"}
    assert (out["passed"], out["covered"], out["failed"], out["unknown"], out["of"]) == (6, 1, 0, 0, 7)
    assert out["last_fiscal_year"] == 2023 and out["minimum_revenue_eur_millions"] == "2000"
    assert (out["company"], out["ticker"], out["currency"], out["period_end"]) == (
        "Synth", "SYN", "USD", "2023-12-31")
    assert out["price"]["value"] == D(40) and out["price"]["mark"] == "Q"
    assert out["xbrl_lag"] is None and out["warnings"] == []
    assert crit["dividends"]["why"] == "insufficient_history:12_of_20_years"
    assert crit["dividends"]["figures"] == {"holds_in_available_years": True}
    assert crit["size"]["figures"]["revenue_eur"]["value"] == D(2_400_000_000)
    assert crit["per"]["figures"]["per3"]["value"] == D(10)  # 40 over the mean of 4, 4, 4
    assert crit["price_book"]["figures"]["price_book"]["value"].quantize(D("0.0001")) == D("1.3333")


# ---- size ------------------------------------------------------------------------------------


@pytest.mark.parametrize("revenue, verdict", [(2_500_000_000, "pass"), (2_499_999_999, "fail")])
def test_the_size_edge_is_two_thousand_million_euros_at_the_average_rate(revenue, verdict):
    crit, _ = run(world(revenue={2023: revenue}))
    assert crit["size"]["verdict"] == verdict
    assert crit["size"]["figures"]["revenue_eur"]["mark"] == "Q"


def test_the_minimum_is_configurable_and_stated():
    crit, out = run(min_revenue_eur=D(2500))
    assert crit["size"]["verdict"] == "fail" and out["minimum_revenue_eur_millions"] == "2500"
    crit, _ = run(world(revenue={2023: 2_000_000_000}), currency="EUR")
    assert crit["size"]["verdict"] == "pass"
    assert crit["size"]["figures"]["revenue_eur"]["mark"] == "✓"


def test_without_an_exchange_rate_the_size_is_unknown_not_a_guess():
    crit, _ = run(fx=FxBook({}))
    assert crit["size"]["verdict"] == "unknown"
    assert crit["size"]["why"].startswith("fx_unavailable:USD@2023-01-01")


def test_a_fiscal_start_that_is_not_known_leaves_the_size_unknown_not_failed():
    crit, out = run(world(years=[2023], eps_diluted=[4]))  # no earlier balance sheet to date the start from
    assert crit["size"]["verdict"] == "unknown"
    assert crit["size"]["why"] == "fiscal_start_unknown:2023"
    assert out["unknown"] >= 1


# ---- current ratio and long-term debt --------------------------------------------------------


@pytest.mark.parametrize("assets, debt, verdict", [
    (400, 200, "pass"),   # ratio 2 and debt equal to the net current assets: both at the edge
    (399, 190, "fail"),   # ratio 1.995
    (400, 201, "fail"),   # debt 1 above the net current assets
])
def test_the_liquidity_edges(assets, debt, verdict):
    crit, _ = run(world(total_current_assets={2023: assets}, lt_debt={2023: debt}))
    assert crit["liquidity"]["verdict"] == verdict


def test_the_liquidity_checks_name_which_half_failed():
    crit, _ = run(world(total_current_assets={2023: 399}, lt_debt={2023: 190}))
    assert crit["liquidity"]["checks"] == {
        "current_ratio>=2": False, "long_term_debt<=net_current_assets": True}


def test_an_untagged_long_term_debt_is_zero_with_a_judgement_flag():
    crit, _ = run(world(lt_debt={}))
    debt = crit["liquidity"]["figures"]["long_term_debt"]
    assert crit["liquidity"]["verdict"] == "pass" and debt["value"] == 0
    assert "judgement" in debt["flags"] and "assumed_zero:lt_debt@2023" in debt["notes"]


def test_a_missing_current_asset_figure_leaves_the_liquidity_unknown():
    crit, _ = run(world(total_current_assets={}))
    assert crit["liquidity"]["verdict"] == "unknown"


# ---- earnings and dividends ------------------------------------------------------------------


def test_the_earnings_criterion_looks_at_the_last_ten_years_only():
    profits = [-5] + [50] * 11  # a loss in 2012, before the window of the last ten
    crit, _ = run(world(net_profit_attrib=profits))
    assert crit["earnings"]["verdict"] == "pass" and crit["earnings"]["years"] == list(range(2014, 2024))


def test_a_zero_or_negative_year_fails_the_earnings_and_is_named():
    profits = [50] * 12
    profits[YEARS.index(2016)] = 0
    crit, _ = run(world(net_profit_attrib=profits))
    assert crit["earnings"]["verdict"] == "fail" and crit["earnings"]["why"] == "fails_in:[2016]"


def test_a_year_without_a_figure_leaves_the_earnings_unknown_unless_another_year_fails():
    crit, _ = run(world(net_profit_attrib={2019: None}))
    assert crit["earnings"]["verdict"] == "unknown" and crit["earnings"]["why"] == "no_figure_in:[2019]"


def test_a_short_history_is_unknown_when_every_year_holds_and_fails_when_one_does_not():
    years = list(range(2016, 2024))
    crit, out = run(world(years=years))
    earnings = crit["earnings"]
    assert earnings["verdict"] == "unknown" and earnings["years"] == years
    assert earnings["why"] == "insufficient_history:8_of_10_years"
    assert earnings["figures"] == {"holds_in_available_years": True}
    assert out["covered"] == 2  # earnings and dividends
    loss, out = run(world(years=years, net_profit_attrib=[50] * 7 + [-1]))
    assert loss["earnings"]["verdict"] == "fail"
    assert loss["earnings"]["figures"] == {"holds_in_available_years": False}
    assert loss["earnings"]["why"] == "insufficient_history:8_of_10_years,fails_in:[2023]"
    assert (out["failed"], out["covered"], out["unknown"]) == (1, 1, 1)  # the EPS growth also lacks years


def test_a_gap_in_a_short_history_is_not_covered():
    years = list(range(2016, 2024))
    crit, out = run(world(years=years, net_profit_attrib={2019: None}))
    earnings = crit["earnings"]
    assert earnings["verdict"] == "unknown"
    assert earnings["why"] == "insufficient_history:8_of_10_years,no_figure_in:[2019]"
    assert earnings["figures"] == {"holds_in_available_years": False}
    assert (out["passed"], out["covered"], out["failed"], out["unknown"]) == (4, 1, 0, 2)


def test_a_failing_year_beats_a_gap_in_the_earnings():
    crit, out = run(world(net_profit_attrib={2016: 0, 2019: None}))
    assert crit["earnings"]["verdict"] == "fail"
    assert crit["earnings"]["why"] == "fails_in:[2016],no_figure_in:[2019]"
    assert out["failed"] == 1 and out["passed"] == 5 and out["covered"] == 1 and out["unknown"] == 0


TWENTY = list(range(2004, 2024))


def test_dividends_pass_only_with_twenty_years_of_data():
    crit, out = run(world(years=TWENTY))
    assert crit["dividends"]["verdict"] == "pass" and len(crit["dividends"]["years"]) == 20
    assert out["passed"] == 7 and out["covered"] == 0
    short, _ = run()
    assert short["dividends"]["verdict"] == "unknown"
    assert short["dividends"]["why"] == "insufficient_history:12_of_20_years"


def test_a_year_tagged_as_zero_dividends_fails():
    paid = [-10] * 20
    paid[13] = 0
    crit, _ = run(world(years=TWENTY, dividends_paid=paid))
    assert crit["dividends"]["verdict"] == "fail" and crit["dividends"]["why"] == "fails_in:[2017]"


def test_an_untagged_dividend_year_is_a_gap_never_an_assumed_zero():
    crit, out = run(world(years=TWENTY, dividends_paid={2010: None}))
    div = crit["dividends"]
    assert div["verdict"] == "unknown" and div["why"] == "dividends_not_tagged:[2010]"
    assert div["series"]["2010"]["value"] is None
    none, _ = run(world(years=TWENTY, dividends_paid={}))
    assert none["dividends"]["verdict"] == "unknown"
    assert none["dividends"]["why"] == f"dividends_not_tagged:{TWENTY}"
    assert out["unknown"] == 1


def test_a_failing_dividend_year_beats_an_untagged_one():
    crit, _ = run(world(years=TWENTY, dividends_paid={2017: 0, 2010: None}))
    assert crit["dividends"]["verdict"] == "fail"
    assert crit["dividends"]["why"] == "fails_in:[2017],dividends_not_tagged:[2010]"


def test_a_dividend_gap_that_is_not_an_untagged_line_is_named_apart():
    facts = world(years=TWENTY)
    facts = [f for f in facts if not (f.line_item == "dividends_paid" and f.fiscal_year == 2010)]
    facts.append(Fact("t", "dividends_paid", 2010, "2010-12-31", Source.SEC_XBRL,
                      Status.MISSING, reason="label_collision"))
    crit, _ = run(facts)  # the filer may tag it, but the label is ambiguous: not an untagged line
    assert crit["dividends"]["verdict"] == "unknown"
    assert crit["dividends"]["why"] == "no_figure_in:[2010]"


# ---- EPS growth ------------------------------------------------------------------------------


def test_exactly_a_third_of_growth_in_the_three_year_averages_passes():
    crit, _ = run()
    fig = crit["eps_growth"]["figures"]
    assert (fig["eps_avg_start"]["value"], fig["eps_avg_end"]["value"]) == (D(3), D(4))
    assert crit["eps_growth"]["years"] == list(range(2012, 2024))
    just_below = [3] * 9 + [4, 4, 3]  # the end sum is 11: 33 < 36
    assert run(world(eps_diluted=just_below))[0]["eps_growth"]["verdict"] == "fail"


def test_the_eps_growth_needs_twelve_years():
    crit, _ = run(world(years=YEARS[1:]))
    assert crit["eps_growth"]["verdict"] == "unknown"
    assert crit["eps_growth"]["why"] == "insufficient_history:11_of_12_years"


def test_an_eps_that_starts_at_or_below_zero_cannot_be_measured():
    crit, _ = run(world(eps_diluted=[0, 0, 0] + [3] * 6 + [4] * 3))
    assert crit["eps_growth"]["verdict"] == "unknown"
    assert crit["eps_growth"]["why"] == "start_eps_not_positive"


def test_an_eps_gap_inside_the_window_leaves_the_growth_unknown_and_names_the_culprit():
    start, _ = run(world(eps_diluted={2013: None}))
    assert start["eps_growth"]["verdict"] == "unknown"
    assert start["eps_growth"]["why"] == "no_figure:missing_input:eps_diluted@2013(not_tagged)"
    end, _ = run(world(eps_diluted={2022: None}))
    assert end["eps_growth"]["verdict"] == "unknown"
    assert end["eps_growth"]["why"] == "no_figure:missing_input:eps_diluted@2022(not_tagged)"
    both, _ = run(world(eps_diluted={2013: None, 2022: None}))
    assert both["eps_growth"]["verdict"] == "unknown"


# ---- PER and price / book --------------------------------------------------------------------


@pytest.mark.parametrize("price, verdict", [("60", "pass"), ("60.04", "fail")])
def test_the_per_edge_is_fifteen_times_the_three_year_average_earnings(price, verdict):
    # mean EPS 4: PER = price / 4, so 60 is exactly 15 and 60.04 is 15.01
    crit, _ = run(price=price)
    assert crit["per"]["verdict"] == verdict


def test_the_per_is_refused_when_the_share_count_or_a_split_makes_it_incomparable():
    crit, _ = run(check="jump")
    assert crit["per"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "per_share_refused:share_count_check:jump"


def test_without_a_stored_quote_the_per_and_the_price_book_are_unknown():
    crit, out = run(price=None)
    assert crit["per"]["verdict"] == crit["price_book"]["verdict"] == "unknown"
    assert crit["per"]["why"] == "missing_input:price(quote_not_stored)"
    assert out["passed"] == 4  # size, liquidity, earnings, EPS growth


def test_losses_make_the_per_fail_not_unknown():
    crit, _ = run(world(eps_diluted=[3] * 9 + [-1, -1, -1]))
    assert crit["per"]["verdict"] == "fail"
    assert crit["per"]["figures"]["per3"]["status"] == "not_meaningful"
    assert crit["per"]["why"] == "denominator<=0:eps_diluted_avg3"


@pytest.mark.parametrize("price, equity, verdict", [
    ("15", 1000, "pass"),      # P/B exactly 1.5
    ("15.1", 1000, "pass"),    # P/B 1.51, but PER 3.775 x 1.51 is far below 22.5
    ("45", 2250, "pass"),      # P/B 2, PER 11.25: the product is exactly 22.5
    ("45.01", 2250, "fail"),   # just above
    ("40", 1000, "fail"),      # P/B 4, PER 10: 40
    ("60", 3900, "fail"),      # P/B 1.54 and PER 15: the product, 23.08, does not rescue it
    ("60.03", 4002, "pass"),   # P/B exactly 1.5 (the PER, 15.0075, fails on its own)
])
def test_the_price_book_edge_and_the_alternative_product(price, equity, verdict):
    crit, _ = run(world(equity_attrib={2023: equity}), price=price)
    assert crit["price_book"]["verdict"] == verdict


def test_a_negative_equity_fails_the_price_book_and_a_missing_share_count_leaves_it_unknown():
    assert run(world(equity_attrib={2023: -5}))[0]["price_book"]["verdict"] == "fail"
    unknown, _ = run(cover={"status": "not_available"})
    assert unknown["price_book"]["verdict"] == "unknown"


def test_a_high_book_value_without_a_per_is_unknown_or_failed_by_the_reason_of_the_per():
    gap, _ = run(world(equity_attrib={2023: 1000}, eps_diluted={2022: None}))  # P/B 4, no PER
    assert gap["price_book"]["verdict"] == "unknown"
    assert gap["price_book"]["why"] == gap["price_book"]["figures"]["per3"]["reason"]
    losses, _ = run(world(equity_attrib={2023: 1000}, eps_diluted=[3] * 9 + [-1, -1, -1]))
    assert losses["price_book"]["verdict"] == "fail"
    assert losses["price_book"]["why"] == "denominator<=0:eps_diluted_avg3"


def test_a_low_book_value_passes_even_without_a_per():
    crit, _ = run(world(equity_attrib={2023: 1000}, eps_diluted={2022: None}), price="15")
    assert crit["price_book"]["verdict"] == "pass"


def test_the_product_is_stated_and_the_fail_reasons_of_the_checks_are_named():
    crit, _ = run(world(equity_attrib={2023: 2250}), price="45")
    assert crit["price_book"]["why"] == "per_x_pb=22.50"
    liq, _ = run(world(total_current_assets={2023: 399}, lt_debt={2023: 201}))
    assert liq["liquidity"]["verdict"] == "fail"
    assert liq["liquidity"]["why"] == "fails:current_ratio>=2,long_term_debt<=net_current_assets"
    assert liq["liquidity"]["figures"]["net_current_assets"]["value"] == D(199)


def test_the_summary_counts_the_failed_criteria():
    _, out = run(world(revenue={2023: 1_000_000_000}, total_current_assets={2023: 100}))
    assert (out["passed"], out["covered"], out["failed"], out["unknown"]) == (4, 1, 2, 0)


def test_an_untagged_long_term_debt_with_interest_reported_is_a_gap_not_a_zero():
    facts = world(lt_debt={}, interest_expense_debt=[5] * 12)
    crit, _ = run(facts)
    liq = crit["liquidity"]
    assert liq["verdict"] == "unknown"
    assert liq["why"] == "cannot_check:long_term_debt<=net_current_assets"
    assert liq["figures"]["long_term_debt"]["reason"] == (
        "missing_input:lt_debt@2023(not_tagged_but_interest_expense_reported)")
    low, _ = run(world(lt_debt={}, interest_expense_debt=[5] * 12,
                       total_current_assets={2023: 399}))
    assert low["liquidity"]["verdict"] == "fail"  # a failed half beats a half that cannot be checked
    assert low["liquidity"]["why"] == "fails:current_ratio>=2"


def test_graham_fires_on_the_long_term_debt_alone_even_when_the_short_term_debt_is_tagged():
    # on purpose more conservative than blocks.financial_debt, which needs both lines untagged
    crit, _ = run(world(lt_debt={}, st_debt=[10] * 12, interest_expense_debt=[5] * 12))
    assert crit["liquidity"]["figures"]["long_term_debt"]["reason"] == (
        "missing_input:lt_debt@2023(not_tagged_but_interest_expense_reported)")


def test_a_tagged_long_term_debt_is_used_as_is_whatever_the_interest():
    crit, _ = run(world(interest_expense_debt=[5] * 12))
    liq = crit["liquidity"]
    assert liq["verdict"] == "pass"
    assert liq["figures"]["long_term_debt"]["value"] == 200


def test_an_untagged_long_term_debt_with_zero_interest_is_a_judged_zero():
    crit, _ = run(world(lt_debt={}, interest_expense_debt=[0] * 12))
    liq = crit["liquidity"]
    assert liq["verdict"] == "pass" and liq["figures"]["long_term_debt"]["value"] == 0


def test_an_interest_figure_that_is_itself_a_gap_also_blocks_the_assumed_zero():
    facts = world(lt_debt={}, interest_expense_debt=[5] * 12)
    facts = [f for f in facts if not (f.line_item == "interest_expense_debt" and f.fiscal_year == 2023)]
    facts.append(Fact("t", "interest_expense_debt", 2023, "2023-12-31", Source.SEC_XBRL,
                      Status.MISSING, reason="label_collision"))
    crit, _ = run(facts)
    assert crit["liquidity"]["verdict"] == "unknown"
    assert crit["liquidity"]["figures"]["long_term_debt"]["reason"] == (
        "missing_input:lt_debt@2023(not_tagged_but_interest_expense_reported)")
    untagged, _ = run(world(lt_debt={}, interest_expense_debt=[None] * 12))
    assert untagged["liquidity"]["verdict"] == "pass"  # no interest line either: a judged zero


def test_the_lag_of_the_latest_filing_is_carried_into_the_output():
    company = Company("c", "Synth", ticker="SYN", currency="USD", fetched_on="2026-10-21",
                      detail={"cover_count": COVER, "share_count_check": "ok",
                              "xbrl_lag": {"form": "10-K", "filed": "2024-02-15"}})
    out = graham(company, world(), None, usd_book(), today=TODAY)
    assert out["xbrl_lag"] == {"form": "10-K", "filed": "2024-02-15"}
    assert out["warnings"] == ["data from the latest filing are missing: the 10-K filed on "
                               "2024-02-15 is not in the XBRL facts yet"]


def test_a_graham_without_annual_figures_is_an_error():
    company = Company("c", "Synth", currency="USD", detail={})
    with pytest.raises(AnalysisError, match="no annual figures") as err:
        graham(company, [], None, FxBook({}), today=TODAY)
    assert err.value.code == "no_data"
