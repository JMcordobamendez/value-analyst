from datetime import date
from decimal import Decimal

from golden_support import fetch_and_read, golden_cache, run_offline, stored_company, stored_facts
from golden_tables import APPLE_DEBT
from metric_support import grid, q

from valor.calc import Grid, Val
from valor.fx import FxBook
from valor.metrics.market import (
    adjusted_ev,
    build_market,
    conservative_ev,
    ev_ebit,
    ev_pension_associates,
    ev_with_leases,
    fcf_yield,
    per,
    price_book,
)
from valor.model import Flag, Status
from valor.store import Company, QuoteRow

D = Decimal
Y = [2022, 2023]
TODAY = date(2024, 4, 5)


def company(*, currency="USD", **detail):
    base = {"cover_count": {"status": "ok", "shares": "100", "as_of": "2023-12-15",
                            "filed": "2024-01-20", "accession": "A-24", "form": "10-K"},
            "share_count_check": "ok"}
    return Company("c", "Acme", currency=currency, detail={**base, **detail})


def quote(price="10", *, currency="USD", status="agreed", day="2024-03-31", **detail):
    return QuoteRow("c", "2024-04-01T10:00:00", status, None if price is None else D(price),
                    currency if price is not None else None, day if price is not None else None,
                    None, {"reason": None, **detail})


def lines(**extra):
    base = {"st_debt": [20, 20], "lt_debt": [80, 80], "cash": [50, 60],
            "liquid_investments": [20, 30], "minorities_bs": [5, 5], "temporary_equity": [20, 20],
            "lease_current": [5, 5], "lease_noncurrent": [15, 15], "pension_deficit": [7, 7],
            "associates_investments": [3, 3], "total_liabilities": [400, 400],
            "client_funds_obligations": [50, 50], "ebit": [90, 100], "equity_attrib": [180, 200],
            "eps_diluted": ["3.5", "4.0"]}
    return grid({**base, **extra}, years=Y)


def market(**kw):
    return build_market(kw.pop("company", company()), kw.pop("quote", quote()),
                        kw.pop("fx", FxBook({})), kw.pop("today", TODAY))


def test_the_price_is_the_stored_one_and_carries_the_market_mark():
    m = market()
    assert m.price.value == 10 and m.price.mark == "Q" and m.price_date == date(2024, 3, 31)
    assert m.price.detail["quote_status"] == "agreed"


def test_a_missing_or_unchecked_quote_gives_no_price_and_says_why():
    assert market(quote=None).price.reason == "quote_not_stored"
    disagree = quote(None, status="disagree", reason="price_mismatch:alphavantage=10,second=11")
    assert market(quote=disagree).price.reason == "quote_disagree:price_mismatch:alphavantage=10,second=11"
    assert market(quote=quote(None, status="single_source")).price.value is None
    why = "quote_disagree:price_mismatch:alphavantage=10,second=11"
    assert market(quote=disagree).cap.reason == f"missing_input:price({why})"


def test_a_price_given_by_hand_is_used_and_says_so():
    m = market(quote=quote(status="manual"))
    assert m.price.value == 10 and "price_given_by_hand" in m.price.notes
    assert "price_not_checked" in m.price.notes and "price_checked" not in m.price.notes
    plain = {"checked_against": "alphavantage", "read_from": "Google Finance"}
    confirmed = market(quote=quote(status="manual", confirmation=plain))
    assert "price_checked" in confirmed.price.notes
    assert "price_not_checked" not in confirmed.price.notes
    assert "price_check_date_inferred" not in confirmed.price.notes
    assert confirmed.price.detail["read_from"] == "Google Finance"
    assert confirmed.price.detail["checked_against"] == "alphavantage"
    assert "date_inferred" not in confirmed.price.detail


def test_a_price_checked_against_an_inferred_date_keeps_the_check_note_and_adds_the_inference():
    named = "alphavantage (date inferred: the weekday before its latest trading day)"
    check = {"checked_against": named, "read_from": "Google Finance", "date_inferred": True}
    m = market(quote=quote(status="manual", confirmation=check))
    assert "price_checked" in m.price.notes and "price_check_date_inferred" in m.price.notes
    assert m.price.detail["date_inferred"] is True and m.price.detail["read_from"] == "Google Finance"
    assert m.price.detail["checked_against"] == named


def test_a_price_read_by_hand_but_not_compared_says_so_and_keeps_why():
    unchecked = {"checked_against": None, "read_from": "Google Finance",
                 "why": "no_alphavantage_figure_stored"}
    m = market(quote=quote(status="manual", confirmation=unchecked))
    assert "price_given_by_hand" in m.price.notes and "price_not_checked" in m.price.notes
    assert "price_checked" not in m.price.notes
    assert m.price.detail["read_from"] == "Google Finance"
    assert m.price.detail["why"] == "no_alphavantage_figure_stored"
    assert "checked_against" not in m.price.detail
    inferred_unchecked = {**unchecked, "date_inferred": True}  # nothing was compared on that date
    m = market(quote=quote(status="manual", confirmation=inferred_unchecked))
    assert "price_check_date_inferred" not in m.price.notes


def test_a_lag_of_the_xbrl_data_is_a_structured_note_on_every_market_output():
    lag = {"form": "10-Q", "filed": "2024-02-01", "accession": "A-Q", "report_date": "2023-12-31"}
    g, m = lines(), market(company=company(xbrl_lag=lag))
    flow = Val("fcf", D(80), Status.OFFICIAL)
    outputs = [m.price, m.shares, m.cap, adjusted_ev(g, 2023, m), ev_with_leases(g, 2023, m),
               ev_pension_associates(g, 2023, m), conservative_ev(g, 2023, m),
               ev_ebit(g, 2023, adjusted_ev(g, 2023, m)),
               fcf_yield("y", flow, adjusted_ev(g, 2023, m)), per(g, 2023, m),
               price_book(g, 2023, m)]
    assert len(outputs) == 11
    for val in outputs:
        assert "xbrl_lag:10-Q:2024-02-01" in val.notes, val.name
    for val in outputs[:9]:  # the structured lag travels with everything but the two ratios
        assert val.detail["xbrl_lag"] == lag, val.name
    clean = market(company=company(xbrl_lag=None))
    assert not any(n.startswith("xbrl_lag") for n in clean.cap.notes + clean.price.notes)
    assert "xbrl_lag" not in clean.cap.detail
    assert "xbrl_lag" not in adjusted_ev(g, 2023, clean).detail
    no_quote = market(quote=None, company=company(xbrl_lag=lag))
    assert no_quote.cap.value is None and no_quote.cap.reason.startswith("missing_input:price(")


def test_a_price_in_another_currency_is_converted_at_the_closing_rate_through_the_euro():
    book = FxBook({"USD": [(date(2024, 3, 29), D("1.25"))], "GBP": [(date(2024, 3, 29), D("0.80"))]})
    m = market(quote=quote("10", currency="GBP"), fx=book)
    assert m.price.value == D("15.625")  # 10 GBP / 0.80 x 1.25 USD per EUR
    assert any(n.startswith("converted_GBP_to_USD") for n in m.price.notes)
    nofx = market(quote=quote("10", currency="GBP"))
    assert nofx.price.value is None
    assert nofx.price.reason == "fx_unavailable:GBP@2024-03-31"


def test_the_market_cap_is_price_times_the_cover_share_count():
    m = market()
    assert m.cap.value == 1000 and m.cap.mark == "Q"
    assert m.shares.detail["as_of"] == "2023-12-15" and not m.shares.flags


def test_a_share_count_without_an_answer_or_with_unresolved_classes_gives_no_market_cap():
    nocover = market(company=company(cover_count={"status": "not_available"}))
    assert nocover.cap.reason == "missing_input:shares(cover_share_count_not_available)"
    classes = market(company=company(cover_count={"status": "unresolved_classes",
                                                   "values": ["1", "2"]}))
    assert classes.cap.reason == "missing_input:shares(unresolved_share_classes)"
    none = market(company=Company("c", "Acme", currency="USD", detail={}))
    assert none.cap.value is None


def test_a_share_count_older_than_six_months_is_flagged_as_an_estimate():
    old = {"status": "ok", "shares": "100", "as_of": "2023-01-15", "filed": "2023-02-01",
           "accession": "A-23", "form": "10-K"}
    m = market(company=company(cover_count=old))
    assert Flag.ESTIMATE in m.cap.flags and "stale_share_count" in m.cap.notes
    assert m.cap.value == 1000


def test_the_six_month_limit_is_183_days_before_the_price_date_and_not_one_day_less():
    # the price is of 2024-03-31: 183 days earlier is 2023-09-30 (still fresh), 184 is stale
    for as_of, stale in (("2023-09-30", False), ("2023-09-29", True)):
        m = market(company=company(cover_count={"status": "ok", "shares": "100", "as_of": as_of}))
        assert (Flag.ESTIMATE in m.cap.flags) is stale, as_of
        assert ("stale_share_count" in m.cap.notes) is stale, as_of


def test_per_share_ratios_are_refused_when_the_split_check_is_not_ok():
    assert market().guard is None
    for check in ("jump", "not_available", None):
        m = market(company=company(share_count_check=check))
        assert m.guard == f"share_count_check:{check or 'not_recorded'}"
    out = per(lines(), 2023, market(company=company(share_count_check="jump")))
    assert out.value is None and out.reason == "per_share_refused:share_count_check:jump"


def test_the_guard_is_the_share_count_check_alone_and_the_quote_has_no_say_in_it():
    for status in ("agreed", "manual", "single_source"):
        assert market(quote=quote(status=status)).guard is None
    assert market(quote=None).guard is None
    jump = market(company=company(share_count_check="jump"), quote=quote(status="manual"))
    assert jump.guard == "share_count_check:jump"  # a hand-given price does not lift it


def test_the_adjusted_ev_adds_debt_minorities_and_temporary_equity_and_takes_off_liquid_assets():
    g, m = lines(), market()
    ev = adjusted_ev(g, 2023, m)
    assert ev.value == 1035 and ev.mark == "Q"  # 1000 + 100 + 5 + 20 - 90
    assert ev.detail == {"balance_sheet_date": "2023-12-31", "lag_months": "3.0"}


def test_the_ev_variants_add_leases_or_pensions_less_associates():
    g, m = lines(), market()
    assert ev_with_leases(g, 2023, m).value == 1055
    assert ev_pension_associates(g, 2023, m).value == 1039  # + 7 - 3


def test_the_conservative_ev_takes_all_liabilities_except_the_client_fund_obligations():
    ev = conservative_ev(lines(), 2023, market())
    assert ev.value == 1285  # 1000 + (400 - 50) + 5 + 20 - 90
    assert conservative_ev(lines(client_funds_obligations=[None, None]), 2023,
                           market()).value == 1335


def test_the_ev_is_null_without_a_market_cap_and_names_what_is_missing():
    m = market(quote=None)
    assert adjusted_ev(lines(), 2023, m).reason == "missing_input:price(quote_not_stored)"


def test_the_fcf_yield_pairs_each_flow_with_its_ev():
    g, m = lines(), market()
    fcf = Val("fcf_last5", D(80), Status.OFFICIAL, flags=frozenset({Flag.ESTIMATE}),
              detail={"years_used": [2019, 2020, 2021, 2022, 2023]})
    before_leases = Val("fcf_before_leases_last5", D(90), Status.OFFICIAL)
    headline = fcf_yield("fcf_yield_adjusted_last5", fcf, adjusted_ev(g, 2023, m))
    assert q(headline) == D("0.077295") and headline.mark == "QE"  # 80 / 1035
    assert headline.detail["years_used"] == [2019, 2020, 2021, 2022, 2023]
    assert headline.detail["balance_sheet_date"] == "2023-12-31"
    pair = fcf_yield("y", before_leases, ev_with_leases(g, 2023, m))
    assert q(pair) == D("0.085308")  # 90 / 1055
    assert q(fcf_yield("y", before_leases, conservative_ev(g, 2023, m))) == D("0.070039")


def test_a_non_positive_ev_makes_the_yield_not_meaningful():
    rich = lines(cash=[50, 5000])
    out = fcf_yield("y", Val("f", D(80), Status.OFFICIAL), adjusted_ev(rich, 2023, market()))
    assert out.status == Status.NOT_MEANINGFUL and out.reason == "denominator<=0:adjusted_ev"


def test_the_current_price_ratios():
    g, m = lines(), market()
    p = per(g, 2023, m)
    assert p.value == D("2.5") and p.mark == "Q" and "eps_diluted@2023" in p.inputs  # 10 / 4.0
    assert ev_ebit(g, 2023, adjusted_ev(g, 2023, m)).value == D("10.35")
    assert price_book(g, 2023, m).value == D("5")  # 1000 / 200
    loss = per(lines(eps_diluted=["3.5", "-1"]), 2023, m)
    assert (loss.value, loss.status) == (None, Status.NOT_MEANINGFUL)
    assert loss.reason == "denominator<=0:eps_diluted"


def test_every_ev_carries_its_balance_sheet_date_and_the_lag_in_months():
    g, m = lines(), market()
    dated = {"balance_sheet_date": "2023-12-31", "lag_months": "3.0"}
    for ev in (adjusted_ev(g, 2023, m), ev_with_leases(g, 2023, m),
               ev_pension_associates(g, 2023, m), conservative_ev(g, 2023, m)):
        assert ev.value is not None and ev.detail == dated, ev.name
    older = adjusted_ev(g, 2022, m)
    assert older.detail == {"balance_sheet_date": "2022-12-31", "lag_months": "15.0"}


def test_a_price_older_than_the_balance_sheet_is_noted_on_the_ev():
    m = market(quote=quote(day="2023-11-30"))  # the 2023 balance is of 2023-12-31
    ev = adjusted_ev(lines(), 2023, m)
    assert ev.detail["lag_months"] == "-1.0" and "price_before_balance" in ev.notes
    assert "price_before_balance" not in adjusted_ev(lines(), 2023, market()).notes
    assert "price_before_balance" not in adjusted_ev(lines(), 2022, market()).notes


def test_pension_deficit_and_associates_the_filer_does_not_tag_count_as_zero_with_a_note():
    g = lines(pension_deficit=[None, None], associates_investments=[None, None])
    ev = ev_pension_associates(g, 2023, market())
    assert ev.value == 1035  # the adjusted EV, nothing added or taken off
    assert "assumed_zero:pension_deficit@2023" in ev.notes
    assert "assumed_zero:associates_investments@2023" in ev.notes


def test_the_ev_with_leases_is_judged_when_the_filer_gives_no_lease_line_at_all():
    m = market()
    none = lines(lease_current=[None, None], lease_noncurrent=[None, None])
    out = ev_with_leases(none, 2023, m)
    assert out.value == 1035 and Flag.JUDGEMENT in out.flags
    one = ev_with_leases(lines(lease_current=[None, None]), 2023, m)
    assert one.value == 1050 and Flag.JUDGEMENT not in one.flags  # only one line is silent
    other = ev_with_leases(lines(lease_noncurrent=[None, None]), 2023, m)
    assert other.value == 1040 and Flag.JUDGEMENT not in other.flags
    assert Flag.JUDGEMENT not in ev_with_leases(lines(), 2023, m).flags
    gap = ev_with_leases(lines(lease_current=[None, None]), 2023, market(quote=None))
    assert gap.value is None and Flag.JUDGEMENT not in gap.flags


def test_ev_ebit_carries_the_date_of_its_ev_and_is_not_meaningful_on_a_non_positive_ev():
    g, m = lines(), market()
    out = ev_ebit(g, 2023, adjusted_ev(g, 2023, m))
    assert out.value == D("10.35")
    assert out.detail == {"balance_sheet_date": "2023-12-31", "lag_months": "3.0"}
    rich = lines(cash=[50, 5000])
    negative = ev_ebit(rich, 2023, adjusted_ev(rich, 2023, m))
    assert negative.value is None and negative.status == Status.NOT_MEANINGFUL
    assert negative.reason == "denominator<=0:adjusted_ev"
    zero = lines(cash=[50, 1095])  # 1000 + 100 + 5 + 20 - (1095 + 30) = 0
    nil = ev_ebit(zero, 2023, adjusted_ev(zero, 2023, m))
    assert nil.status == Status.NOT_MEANINGFUL and nil.reason == "denominator<=0:adjusted_ev"
    loss = lines(ebit=[90, -5])
    assert ev_ebit(loss, 2023, adjusted_ev(loss, 2023, m)).reason == "denominator<=0:ebit"
    assert ev_ebit(g, 2023, adjusted_ev(g, 2023, market(quote=None))).value is None


def test_a_yield_without_a_value_used_no_year_whatever_the_flow_used():
    g = lines()
    fcf = Val("fcf_last5", D(80), Status.OFFICIAL, detail={"years_used": [2021, 2022, 2023]})
    gap = fcf_yield("y", fcf, adjusted_ev(g, 2023, market(quote=None)))
    assert gap.value is None and gap.detail == {"years_used": []}
    rich = lines(cash=[50, 5000])
    nm = fcf_yield("y", fcf, adjusted_ev(rich, 2023, market()))
    assert nm.status == Status.NOT_MEANINGFUL and nm.detail == {"years_used": []}
    flow_gap = Val("fcf_last5", None, Status.MISSING, "missing_input:cfo@2021(not_tagged)",
                   detail={"years_used": []})
    assert fcf_yield("y", flow_gap, adjusted_ev(g, 2023, market())).detail == {"years_used": []}


def test_each_missing_part_of_a_quote_has_its_own_reason():
    assert market(company=Company("c", "Acme", currency=None,
                                  detail=company().detail)).price.reason == (
        "reporting_currency_unknown")
    nocurrency = QuoteRow("c", "t", "agreed", D("10"), None, "2024-03-31", None, {})
    assert market(quote=nocurrency).price.reason == "quote_currency_missing"
    nodate = QuoteRow("c", "t", "agreed", D("10"), "USD", None, None, {})
    assert market(quote=nodate).price.reason == "quote_date_missing"


def test_a_missing_rate_on_the_reporting_side_names_that_rate():
    book = FxBook({"GBP": [(date(2024, 3, 29), D("0.80"))]})  # no USD series at all
    out = market(quote=quote("10", currency="GBP"), fx=book)
    assert out.price.reason == "fx_unavailable:USD@2024-03-31"
    stale = FxBook({"USD": [(date(2024, 1, 2), D("1.25"))], "GBP": [(date(2024, 3, 29), D("0.8"))]})
    assert market(quote=quote("10", currency="GBP"), fx=stale).price.reason == (
        "fx_stale:USD@2024-03-31")


def test_the_per_is_refused_for_the_guard_before_it_asks_for_a_price():
    out = per(lines(), 2023, market(company=company(share_count_check="jump"), quote=None))
    assert out.reason == "per_share_refused:share_count_check:jump"
    assert per(lines(), 2023, market(quote=None)).reason == "missing_input:price(quote_not_stored)"


def test_an_agreed_quote_carries_no_hand_price_note():
    assert market().price.notes == ()
    assert market(quote=quote(status="single_source")).price.notes == ()


def test_a_null_ev_with_leases_is_not_judged_even_with_both_lease_lines_silent():
    none = lines(lease_current=[None, None], lease_noncurrent=[None, None])
    gap = ev_with_leases(none, 2023, market(quote=None))
    assert gap.value is None and Flag.JUDGEMENT not in gap.flags


def test_the_price_before_balance_note_needs_a_strictly_earlier_price():
    for day, note in (("2023-12-31", False), ("2024-01-15", False), ("2023-12-30", True)):
        ev = adjusted_ev(lines(), 2023, market(quote=quote(day=day)))
        assert ("price_before_balance" in ev.notes) is note, day


def test_an_ev_for_a_year_without_a_balance_sheet_date_is_a_dated_nothing():
    ev = adjusted_ev(lines(), 2021, market())
    assert ev.value is None and ev.detail == {"balance_sheet_date": None}


def test_total_liabilities_the_filer_does_not_tag_leave_the_conservative_ev_a_gap():
    out = conservative_ev(lines(total_liabilities=[None, None]), 2023, market())
    assert out.value is None and out.reason == "missing_input:total_liabilities@2023(not_tagged)"
    assert conservative_ev(lines(minorities_bs=[None, None]), 2023, market()).value == 1280


def test_a_missing_eps_or_ebit_is_a_gap_and_not_a_non_positive_denominator():
    assert per(lines(eps_diluted=[None, None]), 2023, market()).status == Status.MISSING
    g = lines(ebit=[None, None])
    assert ev_ebit(g, 2023, adjusted_ev(g, 2023, market())).status == Status.MISSING


# --- frozen real filings: the cover count and the balance sheets as the engine stored them ---
def _real(capsys, tmp_path, ticker, company_id):
    fetch_and_read(capsys, tmp_path, golden_cache(ticker), ticker)
    return stored_company(tmp_path, company_id), Grid(stored_facts(tmp_path, company_id))


def test_apple_2023_adjusted_ev_is_the_cap_plus_the_printed_debt_less_cash_and_securities(
        capsys, tmp_path):
    co, g = _real(capsys, tmp_path, "AAPL", "sec:0000320193")
    m = build_market(co, quote("100", day="2023-12-31"), FxBook({}), date(2024, 1, 2))
    shares = D(co.detail["cover_count"]["shares"])
    assert m.cap.value == 100 * shares
    debt = sum(D(APPLE_DEBT[k][2023]) for k in APPLE_DEBT) * 10**6
    cash, securities = g.v("cash", 2023).value, g.v("marketable_current", 2023).value
    ev = adjusted_ev(g, 2023, m)
    assert ev.value == m.cap.value + debt - cash - securities  # no minorities, no mezzanine
    assert ev.detail["balance_sheet_date"] == "2023-09-30" and ev.detail["lag_months"] == "3.0"
    assert ev.mark.startswith("Q")


def test_coca_cola_ev_is_a_named_gap_until_the_override_gives_the_current_securities(
        capsys, tmp_path):
    co, g = _real(capsys, tmp_path, "KO", "sec:0000021344")
    m = build_market(co, quote("60", day="2026-05-01"), FxBook({}), date(2026, 5, 2))
    assert m.cap.value == 60 * D(co.detail["cover_count"]["shares"])
    cause = ("missing_input:marketable_current@2022"
             "(ambiguous_concept:us-gaap:MarketableSecurities)")
    for ev in (adjusted_ev(g, 2022, m), ev_with_leases(g, 2022, m), conservative_ev(g, 2022, m),
               ev_pension_associates(g, 2022, m)):
        assert ev.value is None and ev.reason == cause, ev.name
    run_offline(capsys, tmp_path, "override", "KO", "us-gaap:MarketableSecurities",
                "marketable_current", "--from", "2020-10-01", "--to", "2025-12-31",
                "--reason", "KO tags its current marketable securities with the generic concept")
    run_offline(capsys, tmp_path, "fetch", "KO", "--years", "12")
    g = Grid(stored_facts(tmp_path, "sec:0000021344"))
    debt = g.v("st_debt", 2022).value + g.v("lt_debt", 2022).value
    liquid_sum = (g.v("cash", 2022).value + g.v("marketable_current", 2022).value
                  + g.opt("liquid_investments", 2022).value)
    assert g.v("marketable_current", 2022).value is not None
    ev = adjusted_ev(g, 2022, m)
    assert ev.value == m.cap.value + debt + g.opt("minorities_bs", 2022).value - liquid_sum
    cons = conservative_ev(g, 2022, m)
    assert cons.value == (m.cap.value + g.v("total_liabilities", 2022).value
                          + g.opt("minorities_bs", 2022).value - liquid_sum)
