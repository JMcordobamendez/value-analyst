from datetime import date, timedelta
from decimal import Decimal

import pytest
from rawfacts import cover, flow, inst, pick, run

from valor.interim import INTERIM_MAX_DAYS, INTERIM_MIN_DAYS, is_interim_duration
from valor.model import Flag, Status
from valor.overrides import Override

M = 1_000_000
BASE = [flow("Revenues", 2019, 100 * M), flow("Revenues", 2020, 110 * M),
        flow("Revenues", 2021, 120 * M)]
Q1 = dict(accn="Q1-22", fy=2022, filed="2022-02-01", form="10-Q", fp="Q1")
Q3 = dict(accn="Q3-22", fy=2022, filed="2022-08-01", form="10-Q", fp="Q3")


def revenue(result):
    return {(f.period_start, f.period_end): f for f in result.interim if f.line_item == "revenue"}


def test_a_10q_after_the_last_annual_report_is_kept_as_interim_and_out_of_the_annual_series():
    raw = BASE + [flow("Revenues", 2022, 31 * M, start="2021-10-01", end="2021-12-31", **Q1)]
    r = run(raw, years=3)
    assert {f.fiscal_year for f in r.facts} == {2019, 2020, 2021}  # no fiscal 2022 column
    [f] = r.interim
    assert (f.line_item, f.value, f.status) == ("revenue", Decimal(31 * M), Status.OFFICIAL)
    assert f.flags == (Flag.INTERIM,) and f.fiscal_year == 2022
    assert (f.period_start, f.period_end) == ("2021-10-01", "2021-12-31")
    assert (f.detail["months"], f.detail["cumulative"], f.detail["form"]) == (3, False, "10-Q")


def test_the_quarter_and_the_nine_months_of_one_10q_are_both_kept_with_their_own_start():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("Revenues", 2022, 94 * M, start="2021-10-01", end="2022-06-30", **Q3),
        # the same periods of the previous year sit in the same 10-Q and belong to fiscal 2021
        flow("Revenues", 2022, 30 * M, start="2021-04-01", end="2021-06-30", **Q3),
        flow("Revenues", 2022, 85 * M, start="2020-10-01", end="2021-06-30", **Q3)]
    by_period = revenue(run(raw, years=3))
    assert {k: (f.value // M, f.detail["months"], f.fiscal_year) for k, f in by_period.items()} == {
        ("2022-04-01", "2022-06-30"): (33, 3, 2022),
        ("2021-10-01", "2022-06-30"): (94, 9, 2022),
        ("2021-04-01", "2021-06-30"): (30, 3, 2021),
        ("2020-10-01", "2021-06-30"): (85, 9, 2021)}
    assert by_period[("2021-10-01", "2022-06-30")].detail["cumulative"] is True


def test_nothing_is_derived_or_annualised_a_nine_months_figure_stays_a_nine_months_figure():
    raw = BASE + [flow("Revenues", 2022, 94 * M, start="2021-10-01", end="2022-06-30", **Q3)]
    [f] = run(raw, years=3).interim
    assert f.value == Decimal(94 * M)  # not 94 * 4 / 3, and no standalone quarter invented


def test_a_10q_filed_before_the_last_annual_report_is_not_kept():
    old = dict(accn="Q3-21", fy=2021, filed="2021-08-01", form="10-Q", fp="Q3")
    raw = BASE + [flow("Revenues", 2021, 30 * M, start="2021-04-01", end="2021-06-30", **old)]
    assert run(raw, years=3).interim == ()


def test_no_interim_report_means_no_interim_figures():
    assert run(BASE, years=3).interim == ()


def test_interim_balances_are_kept_but_the_year_end_balance_a_10q_repeats_is_not():
    raw = BASE + [inst("Assets", 2021, 560 * M),
                  inst("Assets", 2022, 600 * M, end="2022-06-30", **Q3),
                  inst("Assets", 2021, 561 * M, end="2021-09-30", **Q1)]  # reclassified comparative
    r = run(raw, years=3)
    [f] = [f for f in r.interim if f.line_item == "total_assets"]
    assert (f.period_start, f.period_end, f.value) == (None, "2022-06-30", Decimal(600 * M))
    assert pick(r, "total_assets", 2021).value == Decimal(560 * M)  # the annual figure is intact


def test_a_wider_concept_in_a_10q_is_listed_under_the_better_ranked_one_not_a_conflict():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("RevenueFromContractWithCustomerExcludingAssessedTax", 2022, 32 * M,
             start="2022-04-01", end="2022-06-30", **Q3)]
    [f] = run(raw, years=3).interim
    assert (f.status, f.value, f.flags) == (Status.OFFICIAL, Decimal(32 * M), (Flag.INTERIM,))
    assert [(s["concept"], s["why"]) for s in f.detail["shadowed"]] == [
        ("us-gaap:Revenues", "lower_rank")]


def test_two_concepts_of_equal_rank_in_a_10q_are_a_conflict_flagged_interim():
    raw = BASE + [
        inst("CapitalLeaseObligationsCurrent", 2022, 10, end="2022-06-30", **Q3),
        inst("FinanceLeaseLiabilityCurrent", 2022, 12, end="2022-06-30", **Q3)]
    [f] = [f for f in run(raw, years=3).interim if f.line_item == "lease_current"]
    assert (f.status, f.reason, f.value, f.flags) == (
        Status.CONFLICT, "conflict:concepts", None, (Flag.INTERIM,))


def quarter_of(days):
    start = date(2021, 10, 1)
    return flow("Revenues", 2022, 5 * M, start=start.isoformat(),
                end=(start + timedelta(days=days)).isoformat(), **Q3)


@pytest.mark.parametrize("days, kept", [(INTERIM_MIN_DAYS - 1, False), (INTERIM_MIN_DAYS, True),
                                        (INTERIM_MAX_DAYS, True), (INTERIM_MAX_DAYS + 1, False)])
def test_the_length_bounds_of_an_interim_period_are_exact(days, kept):
    r = run(BASE + [quarter_of(days)], years=3)
    assert bool(r.interim) is kept


def test_the_bounds_are_the_ones_the_documentation_states():
    assert (INTERIM_MIN_DAYS, INTERIM_MAX_DAYS) == (55, 300)
    assert is_interim_duration(date(2022, 1, 1), date(2022, 3, 31))  # a 13-week quarter
    assert not is_interim_duration(date(2021, 10, 1), date(2022, 9, 30))  # a full year
    assert not is_interim_duration(None, date(2022, 3, 31))


def test_interim_net_profit_is_not_the_parents_share_when_minorities_are_tagged():
    # The same rule as in the annual figures: NetIncomeLoss is not the profit if the 10-Q tags
    # minorities (a balance, so an instant) and ProfitLoss is absent. The value is not lost: it is
    # the parent's share and it is listed under the profit.
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3),
        inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    r = run(raw, years=3)
    [profit] = [f for f in r.interim if f.line_item == "net_profit"]
    assert (profit.status, profit.reason, profit.flags) == (
        Status.MISSING, "not_tagged", (Flag.INTERIM,))
    assert profit.detail["shadowed"][0]["why"] == "gate:us-gaap:MinorityInterest"
    [attrib] = [f for f in r.interim if f.line_item == "net_profit_attrib"]
    assert attrib.value == Decimal(7 * M)


def test_interim_net_profit_is_net_income_when_the_10q_tags_no_minorities():
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert (profit.status, profit.value) == (Status.OFFICIAL, Decimal(7 * M))


def test_an_override_reaches_the_interim_figures_and_marks_them_judgement():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, start="2022-04-01", end="2022-06-30",
                       prefix="acme", **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.value, f.flags) == (Decimal(9 * M), (Flag.INTERIM, Flag.JUDGEMENT))


def test_an_interim_period_is_labelled_with_the_fiscal_year_it_belongs_to():
    raw = BASE + [
        flow("Revenues", 2022, 33 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("Revenues", 2022, 30 * M, start="2021-04-01", end="2021-06-30", **Q3)]
    by_period = revenue(run(raw, years=3))
    assert by_period[("2022-04-01", "2022-06-30")].fiscal_year == 2022
    assert by_period[("2021-04-01", "2021-06-30")].fiscal_year == 2021  # the prior-year column


def test_per_share_interim_figures_are_missing_when_the_cover_count_shows_a_split():
    raw = BASE + [
        flow("EarningsPerShareDiluted", 2021, "1.00", unit="USD/shares"),
        flow("EarningsPerShareDiluted", 2022, "0.30", unit="USD/shares", start="2022-04-01",
             end="2022-06-30", **Q3),
        cover(10_000_000, accn="A2021", filed="2021-11-01"),
        cover(40_000_000, accn="Q3-22", filed="2022-08-01", form="10-Q", fy=2022)]
    r = run(raw, years=3)
    [eps] = [f for f in r.interim if f.line_item == "eps_diluted"]
    assert (eps.status, eps.reason) == (Status.MISSING, "split_adjustment_unknown")
    assert eps.flags == (Flag.INTERIM,)


def test_the_condition_of_an_interim_figure_is_judged_against_the_newest_10q_reporting_the_period():
    # The nine months to 30 Jun 2022 sit in the 10-Q of that quarter (which tags the minorities'
    # share of profit) and
    # again, as the comparative, in the next year's 10-Q (which no longer tags them: renamed).
    # The gate is judged against the newest report, so NetIncomeLoss is the profit; judged against
    # ANY report it would be left out and the profit lost.
    nine = dict(start="2021-10-01", end="2022-06-30")
    newer = dict(accn="Q3-23", fy=2023, filed="2023-08-01", form="10-Q", fp="Q3")
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 21 * M, **nine, **Q3),
        flow("NetIncomeLossAttributableToNoncontrollingInterest", 2022, 1 * M, **nine, **Q3),
        flow("NetIncomeLoss", 2023, 21 * M, **nine, **newer)]
    [profit] = [f for f in run(raw, years=3).interim
                if f.line_item == "net_profit" and f.period_end == "2022-06-30"]
    assert (profit.status, profit.value, profit.document) == (
        Status.OFFICIAL, Decimal(21 * M), "Q3-23")


def test_an_interim_override_names_itself_and_says_whether_it_is_semantic():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", True, 1)
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, start="2022-04-01", end="2022-06-30",
                       prefix="acme", **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.detail["override_id"], f.detail["override_semantic"]) == (3, True)


def test_an_interim_override_outranks_a_standard_concept_instead_of_tying_with_it():
    from valor.overrides import Override
    o = Override(3, "sec:1", "concept", "acme:SubscriptionRevenue", "gross_profit",
                 date(2020, 1, 1), date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("SubscriptionRevenue", 2022, 9 * M, prefix="acme", **period, **Q3),
                  flow("GrossProfit", 2022, 8 * M, **period, **Q3)]
    [f] = [f for f in run(raw, overrides=[o], years=3).interim if f.line_item == "gross_profit"]
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(9 * M))  # a tie would be a conflict
    assert f.detail["shadowed"] == [{"concept": "us-gaap:GrossProfit", "value": str(8 * M),
                                     "document": "Q3-22", "why": "overridden"}]


def test_a_10q_a_supersedes_the_10q_it_amends_filed_the_same_day():
    period = dict(start="2022-04-01", end="2022-06-30")
    amended = dict(Q3, accn="0Q3-22/A", form="10-Q/A")  # sorts before the original's accession
    raw = BASE + [flow("Revenues", 2022, 33 * M, **period, **Q3),
                  flow("Revenues", 2022, 34 * M, **period, **amended)]
    [f] = run(raw, years=3).interim
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(34 * M), "0Q3-22/A")
    assert f.flags == (Flag.INTERIM, Flag.RESTATED)


def test_a_value_left_out_by_a_condition_is_traced_on_an_interim_figure_that_has_a_value():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("ProfitLoss", 2022, 8 * M, **period, **Q3),
                  flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.value == Decimal(8 * M)
    assert profit.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": str(7 * M), "document": "Q3-22",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_two_interim_overrides_that_collide_name_both():
    from valor.overrides import Override
    period = dict(start="2022-04-01", end="2022-06-30")

    def ov(oid, key):
        return Override(oid, "sec:1", "concept", key, "gross_profit", date(2020, 1, 1),
                        date(2022, 12, 31), "x", "2026-10-21T10:00:00", False, 1)
    raw = BASE + [flow("A", 2022, 9 * M, prefix="acme", **period, **Q3),
                  flow("B", 2022, 5 * M, prefix="acme", **period, **Q3)]
    r = run(raw, overrides=[ov(3, "acme:A"), ov(4, "acme:B")], years=3)
    [f] = [f for f in r.interim if f.line_item == "gross_profit"]
    assert (f.status, f.reason, f.detail["override_ids"]) == (
        Status.CONFLICT, "conflict:concepts", [3, 4])


def test_the_minority_balance_gate_of_a_10q_needs_the_balance_at_that_period_end():
    # A 10-Q has the balance of its own quarter end, not of the comparative column's: the prior
    # year's column is judged without it and says the balance was not looked for.
    raw = BASE + [
        flow("NetIncomeLoss", 2022, 7 * M, start="2022-04-01", end="2022-06-30", **Q3),
        flow("NetIncomeLoss", 2022, 6 * M, start="2021-04-01", end="2021-06-30", **Q3),
        inst("MinorityInterest", 2022, 1 * M, end="2022-06-30", **Q3)]
    profit = {f.period_end: f for f in run(raw, years=3).interim if f.line_item == "net_profit"}
    assert profit["2022-06-30"].status == Status.MISSING
    prior = profit["2021-06-30"]
    assert (prior.status, prior.value) == (Status.OFFICIAL, Decimal(6 * M))
    assert prior.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in prior.detail["none_tagged"]


def test_the_minority_share_of_profit_gate_also_works_in_a_10q():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2022, 1 * M, **period,
                       **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.status == Status.MISSING
    assert profit.detail["shadowed"][0]["why"] == (
        "gate:us-gaap:NetIncomeLossAttributableToNoncontrollingInterest")


def test_diluted_share_counts_of_a_10q_are_missing_too_when_the_cover_shows_a_split():
    raw = BASE + [
        flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2022, 10_000_000, unit="shares",
             start="2022-04-01", end="2022-06-30", **Q3),
        cover(10_000_000, accn="A2021", filed="2021-11-01"),
        cover(40_000_000, accn="Q3-22", filed="2022-08-01", form="10-Q", fy=2022)]
    [shares] = [f for f in run(raw, years=3).interim if f.line_item == "shares_diluted"]
    assert (shares.status, shares.reason) == (Status.MISSING, "split_adjustment_unknown")
    assert shares.detail["cover_count_jump"]["latest_filing"] == "Q3-22"
    assert shares.detail["as_printed"] == "10000000"


def test_an_interim_per_share_figure_says_when_the_cover_count_could_not_be_checked():
    raw = BASE + [flow("EarningsPerShareDiluted", 2022, "0.30", unit="USD/shares",
                       start="2022-04-01", end="2022-06-30", **Q3)]
    [eps] = [f for f in run(raw, years=3).interim if f.line_item == "eps_diluted"]
    assert eps.status == Status.OFFICIAL
    assert eps.detail["split_check"] == "cover_count_not_available"


def test_a_10qt_transition_report_is_an_interim_report():
    raw = BASE + [flow("Revenues", 2022, 5 * M, start="2022-04-01", end="2022-06-30",
                       **dict(Q3, form="10-QT"))]
    assert len(run(raw, years=3).interim) == 1


def test_the_last_annual_report_may_be_a_10k405_and_an_older_10q_is_then_not_kept():
    last = flow("Revenues", 2022, 130 * M, form="10-K405", accn="A2022", fy=2022,
                filed="2022-11-01")
    q = flow("Revenues", 2022, 5 * M, start="2022-04-01", end="2022-06-30", **Q3)  # filed 2022-08-01
    assert run(BASE + [last, q], years=3).interim == ()


def test_interim_facts_in_another_currency_are_dropped_and_counted():
    jpy = flow("Revenues", 2022, 5 * M, unit="JPY", start="2022-04-01", end="2022-06-30", **Q3)
    r = run(BASE + [jpy], years=3)
    assert r.interim == () and r.dropped_other_currency == 1


def test_only_the_foreign_interim_facts_are_dropped_not_the_reporting_currency_ones():
    period = dict(start="2022-04-01", end="2022-06-30")
    usd = flow("Revenues", 2022, 5 * M, **period, **Q3)
    jpy = flow("Revenues", 2022, 5 * M, unit="JPY", **period, **Q3)
    assert run(BASE + [usd, jpy], years=3).dropped_other_currency == 1


def test_a_zero_interim_outflow_is_zero_not_negative_zero():
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2022, 0,
                       start="2022-04-01", end="2022-06-30", **Q3)]
    [f] = [f for f in run(raw, years=3).interim if f.line_item == "capex_ppe"]
    assert str(f.value) == "0"


def test_a_10q_with_a_balance_sheet_and_no_minorities_says_the_gate_was_looked_for():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("Assets", 2022, 600 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.status == Status.OFFICIAL
    assert "us-gaap:MinorityInterest" in profit.detail["none_tagged"]
    assert "gate_unchecked" not in profit.detail


def test_an_equity_statement_instant_does_not_make_a_10q_balance_sheet():
    period = dict(start="2022-04-01", end="2022-06-30")
    raw = BASE + [flow("NetIncomeLoss", 2022, 7 * M, **period, **Q3),
                  inst("StockholdersEquity", 2022, 600 * M, end="2022-06-30", **Q3)]
    [profit] = [f for f in run(raw, years=3).interim if f.line_item == "net_profit"]
    assert profit.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]


def test_an_extension_concept_in_a_foreign_currency_is_not_counted_as_dropped():
    ext = flow("Thing", 2022, 5 * M, unit="JPY", prefix="acme", start="2022-04-01",
               end="2022-06-30", **Q3)
    assert run(BASE + [ext], years=3).dropped_other_currency == 0


@pytest.mark.parametrize("breakage, message", [
    ({"chosen": None}, "a selection without a chosen value"),
    ({"status": "restated", "original": None}, "a restatement without an original"),
], ids=["no-chosen-value", "restatement-without-original"])
def test_a_broken_selection_invariant_raises_the_fault_of_the_program(
        monkeypatch, breakage, message):
    import dataclasses

    import valor.interim as interim
    real = interim.select_value

    def broken(usable):
        picked = real(usable)
        return dataclasses.replace(picked, **breakage) if picked is not None else None

    monkeypatch.setattr(interim, "select_value", broken)
    raw = BASE + [flow("Revenues", 2022, 31 * M, start="2021-10-01", end="2021-12-31", **Q1)]
    with pytest.raises(interim.InterimFault, match=message):
        run(raw, years=3)


# ---- the ambiguous-concept guard of the annual series, applied to the interim balance sheet ------

SECURITIES = "us-gaap:MarketableSecurities"
AMBIGUOUS = f"ambiguous_concept:{SECURITIES}"


def interim_line(result, line):
    return [f for f in result.interim if f.line_item == line]


def securities_override(**kw):
    return Override(1, "sec:1", "concept", SECURITIES, "marketable_current", date(2021, 10, 1),
                    date(2022, 9, 30), "the current line", "2026-10-22", **kw)


def test_an_ambiguous_concept_in_a_10q_balance_is_a_named_gap_on_both_lines_it_could_be():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, end="2022-06-30", **Q3)]
    r = run(raw, years=3)
    for line in ("marketable_current", "marketable_noncurrent"):
        [f] = interim_line(r, line)
        assert (f.status, f.value, f.reason) == (Status.MISSING, None, AMBIGUOUS)
        assert f.flags == (Flag.INTERIM,) and f.period_end == "2022-06-30"
        assert f.detail["concept"] == SECURITIES and "override" in f.detail["resolve_with"]


def test_a_real_candidate_beats_the_ambiguous_concept_in_a_10q():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, end="2022-06-30", **Q3),
                  inst("MarketableSecuritiesCurrent", 2022, 1_200 * M, end="2022-06-30", **Q3)]
    [f] = interim_line(run(raw, years=3), "marketable_current")
    assert (f.value, f.concept) == (Decimal(1_200 * M), "us-gaap:MarketableSecuritiesCurrent")


def test_without_the_ambiguous_concept_a_10q_gives_no_figure_for_the_line():
    raw = BASE + [inst("Assets", 2022, 600 * M, end="2022-06-30", **Q3)]
    assert interim_line(run(raw, years=3), "marketable_current") == []


def test_an_override_resolves_the_ambiguous_concept_in_a_10q_and_claims_it_for_the_sibling():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, end="2022-06-30", **Q3)]
    r = run(raw, years=3, overrides=[securities_override()])
    [f] = interim_line(r, "marketable_current")
    assert f.value == Decimal(1_699 * M) and f.flags == (Flag.INTERIM, Flag.JUDGEMENT)
    assert interim_line(r, "marketable_noncurrent") == []  # decided: it cannot be mapped twice


def test_a_claim_covers_only_its_own_interim_dates():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, end="2022-06-30", **Q3)]
    late = securities_override()
    late = Override(late.id, late.company_id, late.key_kind, late.key, late.line_item,
                    date(2022, 7, 1), date(2022, 9, 30), late.reason, late.created_at)
    r = run(raw, years=3, overrides=[late])
    assert [f.reason for f in interim_line(r, "marketable_noncurrent")] == [AMBIGUOUS]


def test_a_removed_override_no_longer_claims_the_concept_in_a_10q():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, end="2022-06-30", **Q3)]
    r = run(raw, years=3, overrides=[securities_override(removed_at="2026-10-23")])
    assert [f.reason for f in interim_line(r, "marketable_noncurrent")] == [AMBIGUOUS]


def test_an_ambiguous_concept_in_another_currency_is_not_a_gap_of_the_line():
    raw = BASE + [inst("MarketableSecurities", 2022, 1_699 * M, unit="EUR", end="2022-06-30", **Q3)]
    assert interim_line(run(raw, years=3), "marketable_current") == []
