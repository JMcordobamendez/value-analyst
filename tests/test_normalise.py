from datetime import date
from decimal import Decimal

import pytest
from rawfacts import CHART, FILED, MAPPING, flow, inst, pick, run

from valor.marks import mark
from valor.model import Flag, Status
from valor.normalise import NormaliseError, extension_gaps, normalise
from valor.overrides import Override

D = date.fromisoformat

BASE = [
    flow("Revenues", 2019, 100_000_000), flow("Revenues", 2020, 110_000_000),
    flow("Revenues", 2021, 120_000_000),
    # the comparatives, each carrying the FILING's fy (the trap)
    flow("Revenues", 2020, 110_000_000, fy=2021), flow("Revenues", 2019, 100_000_000, fy=2020),
]


def test_an_own_period_end_is_preferred_to_a_later_comparative_only_one_of_the_same_label():
    # The FY2022 report also shows a column ending 15 Jan 2022: it rounds to fiscal 2021 but is no
    # report's own period, so it must not stand in for 30 Sep 2021.
    new = dict(fy=2022, accn="A2022", filed="2022-11-01")
    odd = flow("Revenues", 0, 7, start="2021-01-16", end="2022-01-15", **new)
    raw = BASE + [flow("Revenues", 2022, 130_000_000, **new), odd]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.period_end, f.value) == ("2021-09-30", Decimal(120_000_000))


def test_a_missing_year_before_a_leap_day_end_is_shifted_to_a_real_date():
    raw = [flow("Revenues", 2023, 5, fy=2023, accn="L", filed="2024-04-01",
                start="2023-03-01", end="2024-02-29")]
    assert pick(run(raw, years=2), "revenue", 2022).period_end == "2023-02-28"


def test_each_period_gets_its_own_fiscal_year_and_the_latest_filing_provenance():
    r = run(BASE, years=3)
    assert [pick(r, "revenue", y).value for y in (2019, 2020, 2021)] == [
        Decimal(100_000_000), Decimal(110_000_000), Decimal(120_000_000)]
    f = pick(r, "revenue", 2020)
    assert (f.status, f.concept, f.document) == (Status.OFFICIAL, "us-gaap:Revenues", "A2021")
    assert (f.period_start, f.period_end, f.currency, f.unit) == (
        "2019-10-01", "2020-09-30", "USD", "USD")
    assert pick(r, "revenue", 2021).flags == ()


def test_outflows_are_stored_negative_using_the_mapping_sign():
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 7_000_000),
                  flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000)]
    r = run(raw, years=3)
    assert pick(r, "capex_ppe", 2021).value == Decimal(-7_000_000)
    assert pick(r, "cfo", 2021).value == Decimal(30_000_000)


def test_missing_reasons_distinguish_not_tagged_from_no_filing():
    r = run(BASE, years=5)
    assert pick(r, "gross_profit", 2021).reason == "not_tagged"
    older = pick(r, "revenue", 2017)
    assert (older.status, older.reason, older.value) == (
        Status.MISSING, "no_filing_for_year", None)
    assert older.period_end == "2017-09-30"  # shifted from the latest known period end
    # 2018 has no own filing and no data in this synthetic company either
    assert pick(r, "revenue", 2018).reason == "no_filing_for_year"


def test_comparative_only_year_is_available_but_flagged_as_derived():
    raw = BASE + [flow("Revenues", 2018, 90_000_000, fy=2019, filed=FILED[2019], accn="A2019")]
    f = pick(run(raw, years=4), "revenue", 2018)
    assert f.value == Decimal(90_000_000)
    assert f.detail["fiscal_year_derived"] is True


def test_quarterly_and_multi_year_flows_are_ignored():
    raw = [flow("Revenues", 2021, 60_000_000, start="2021-04-01"),  # six months
           flow("Revenues", 2021, 300_000_000, start="2018-10-01"),  # three years
           flow("NetCashProvidedByUsedInInvestingActivities", 2021, 1)]
    assert pick(run(raw, years=1), "revenue", 2021).status == Status.MISSING


def test_instants_only_count_at_annual_period_ends():
    raw = BASE + [inst("Assets", 2021, 500_000_000),
                  inst("Assets", 2021, 999, end="2021-06-30", form="10-Q", accn="Q3")]
    r = run(raw, years=3)
    assert pick(r, "total_assets", 2021).value == Decimal(500_000_000)


RFCC = "RevenueFromContractWithCustomerExcludingAssessedTax"


def test_a_higher_ranked_revenue_concept_wins_and_the_wider_one_is_listed_not_a_conflict():
    # Walmart: Revenues (with membership income) 120 beside the contract revenue 118.
    raw = BASE + [flow(RFCC, 2021, 118_000_000)]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.status, f.value, f.concept) == (
        Status.OFFICIAL, Decimal(118_000_000), f"us-gaap:{RFCC}")
    assert f.detail["shadowed"] == [{"concept": "us-gaap:Revenues", "value": "120000000",
                                     "document": "A2021", "why": "lower_rank"}]


def test_the_walmart_shape_holds_in_a_january_year_end_and_across_years():
    # Revenues in every year; the contract revenue only from fiscal 2022: each year takes the best
    # concept it has, and the years before the change are not conflicts.
    f23 = dict(accn="R23", fy=2023, filed="2024-03-20")
    f22 = dict(accn="R22", fy=2022, filed="2023-03-22")
    raw = [flow("Revenues", 0, 900, start="2023-02-05", end="2024-02-03", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f22),
           flow(RFCC, 0, 880, start="2023-02-05", end="2024-02-03", **f23),
           flow(RFCC, 0, 785, start="2022-01-30", end="2023-02-04", **f23),
           flow(RFCC, 0, 785, start="2022-01-30", end="2023-02-04", **f22),
           inst("Assets", 0, 5_000, end="2024-02-03", **f23)]
    r = run(raw, years=2)
    assert [(f.fiscal_year, f.value, f.status) for f in r.facts if f.line_item == "revenue"] == [
        (2022, Decimal(785), Status.OFFICIAL), (2023, Decimal(880), Status.OFFICIAL)]
    assert pick(r, "revenue", 2023).detail["shadowed"][0]["value"] == "900"


def test_two_concepts_of_equal_rank_with_different_values_still_conflict():
    # Lease obligations: the two tags are synonyms (tied), so two values are a real conflict.
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    f = pick(run(raw, years=3), "lease_current", 2021)
    assert (f.status, f.value, f.reason) == (Status.CONFLICT, None, "conflict:concepts")
    assert {a["concept"] for a in f.detail["alternatives"]} == {
        "us-gaap:CapitalLeaseObligationsCurrent", "us-gaap:FinanceLeaseLiabilityCurrent"}


def test_restated_period_uses_the_later_filing_and_keeps_the_original():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.value == Decimal(95_000_000) and f.document == "A2021"
    assert f.flags == (Flag.RESTATED,)
    assert f.detail == {"original_value": "100000000", "original_document": "A2019",
                        "restated_in": "A2021",
                        "history": [{"concept": "us-gaap:Revenues", "value": "100000000",
                                     "document": "A2019"},
                                    {"concept": "us-gaap:Revenues", "value": "95000000",
                                     "document": "A2021"}]}


def test_successive_restatements_stay_restated_and_keep_the_whole_chain():
    # Coca-Cola 2017: each annual report corrected the figure again.
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2020, accn="A2020"),
                  flow("Revenues", 2019, 90_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(90_000_000), "A2021")
    assert f.flags == (Flag.RESTATED,)
    assert [(h["value"], h["document"]) for h in f.detail["history"]] == [
        ("100000000", "A2019"), ("95000000", "A2020"), ("90000000", "A2021")]
    assert f.detail["original_value"] == "100000000"


def test_two_original_filings_of_the_same_day_that_disagree_are_a_conflict():
    raw = BASE + [flow("Revenues", 2021, 118_000_000, accn="B2021")]  # same day as A2021
    f = pick(run(raw, years=3), "revenue", 2021)
    assert f.status == Status.CONFLICT and f.reason == "conflict:filings:us-gaap:Revenues"


def test_a_10k_a_supersedes_the_original_filed_the_same_day():
    # the amendment's accession sorts BEFORE the original's: only the amendment mark orders it
    raw = BASE + [flow("Revenues", 2021, 118_000_000, accn="0A2021/A", form="10-K/A")]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(118_000_000), "0A2021/A")
    assert f.flags == (Flag.RESTATED,) and f.detail["original_document"] == "A2021"


def test_a_concept_renamed_in_the_newest_filing_is_a_restatement_not_a_conflict():
    # FY2019: the 2019 10-K said Revenues 100; the 2021 10-K re-tagged it with the contract
    # concept at 98. The old concept is history of the new one.
    raw = BASE + [flow(RFCC, 2019, 98_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert (f.status, f.value, f.concept) == (Status.OFFICIAL, Decimal(98_000_000),
                                              f"us-gaap:{RFCC}")
    assert f.flags == (Flag.RESTATED,)
    assert [h["concept"] for h in f.detail["history"]] == [
        "us-gaap:Revenues", f"us-gaap:{RFCC}"]


def test_per_share_and_share_units_follow_the_reporting_currency():
    raw = BASE + [flow("EarningsPerShareDiluted", 2021, "6.13", unit="USD/shares"),
                  flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 15_812_547_000,
                       unit="shares")]
    r = run(raw, years=3)
    eps = pick(r, "eps_diluted", 2021)
    assert (eps.value, eps.unit, eps.currency) == (Decimal("6.13"), "USD/shares", "USD")
    sh = pick(r, "shares_diluted", 2021)
    assert (sh.unit, sh.currency) == ("shares", None)


def test_facts_in_a_foreign_currency_are_dropped_and_counted():
    raw = BASE + [flow("Revenues", 2021, 1, unit="JPY", accn="A2021")]
    r = run(raw, years=3)
    assert r.currency == "USD" and r.dropped_other_currency == 1
    assert pick(r, "revenue", 2021).value == Decimal(120_000_000)


def test_only_the_standard_taxonomies_decide_the_reporting_currency():
    ext = [flow(f"Ext{i}", 2021, 1, unit="JPY", prefix="acme") for i in range(6)]
    r = run(BASE + ext, years=3)
    assert (r.currency, r.dropped_other_currency) == ("USD", 0)


def test_a_currency_tie_is_decided_alphabetically_and_recorded_whatever_the_input_order():
    usd, eur = flow("Revenues", 2021, 1), flow("Revenues", 2021, 1, unit="EUR")
    for raw in ([usd, eur], [eur, usd]):
        r = run(raw, years=1)
        assert (r.currency, r.currency_tie) == ("EUR", ("EUR", "USD"))
    assert run(BASE, years=3).currency_tie == ()


def test_no_annual_flow_at_all_is_a_normalise_error_not_a_crash():
    with pytest.raises(NormaliseError, match="annual"):
        run([inst("Assets", 2021, 500)])


def test_a_zero_eps_restated_to_a_loss_is_flagged_restated():
    raw = BASE + [flow("EarningsPerShareDiluted", 2020, "0.00", unit="USD/shares"),
                  flow("EarningsPerShareDiluted", 2020, "-0.40", unit="USD/shares", fy=2021,
                       accn="A2021")]
    f = pick(run(raw, years=3), "eps_diluted", 2020)
    assert (f.value, f.flags) == (Decimal("-0.40"), (Flag.RESTATED,))


def test_a_zero_outflow_is_zero_not_negative_zero():
    f = pick(run(BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 0)], years=3),
             "capex_ppe", 2021)
    assert str(f.value) == "0"


def test_no_monetary_facts_is_an_error():
    with pytest.raises(NormaliseError):
        run([flow("WeightedAverageNumberOfDilutedSharesOutstanding", 2021, 5, unit="shares")])


def test_a_broad_concept_used_as_highly_liquid_carries_the_judgement_flag():
    raw = BASE + [inst("MarketableSecuritiesCurrent", 2021, 40_000_000)]
    f = pick(run(raw, years=3), "marketable_current", 2021)
    assert f.flags == (Flag.JUDGEMENT,)


def test_a_10q_repeating_a_year_end_balance_changes_neither_value_nor_provenance():
    # The 10-Q for the first quarter of FY2022 shows the 30 Sep 2021 balance sheet again, here
    # reclassified. Only annual reports define the figures of a year.
    raw = BASE + [inst("Assets", 2021, 500_000_000),
                  inst("Assets", 2021, 777, form="10-Q", accn="Q1-22", fy=2022,
                       filed="2022-02-01")]
    f = pick(run(raw, years=3), "total_assets", 2021)
    assert (f.value, f.document, f.flags) == (Decimal(500_000_000), "A2021", ())
    assert "original_value" not in f.detail


def test_a_january_year_end_is_labelled_with_the_issuers_fy_not_the_calendar_year():
    # Retailer: fiscal 2023 ends 3 Feb 2024 and its 10-K says fy=2023; the comparative column
    # (4 Feb 2023) sits inside that 10-K stamped fy=2023 too, and is itself fiscal 2022.
    f23 = dict(accn="R23", fy=2023, filed="2024-03-20")
    f22 = dict(accn="R22", fy=2022, filed="2023-03-22")
    raw = [flow("Revenues", 0, 900, start="2023-02-05", end="2024-02-03", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f23),
           flow("Revenues", 0, 800, start="2022-01-30", end="2023-02-04", **f22),
           flow("Revenues", 0, 700, start="2021-01-31", end="2022-01-29", **f22),
           inst("Assets", 0, 5_000, end="2024-02-03", **f23)]
    r = run(raw, years=3)
    assert [(f.fiscal_year, f.period_end, f.value) for f in r.facts if f.line_item == "revenue"] == [
        (2021, "2022-01-29", Decimal(700)), (2022, "2023-02-04", Decimal(800)),
        (2023, "2024-02-03", Decimal(900))]
    assert pick(r, "total_assets", 2023).value == Decimal(5_000)


def test_a_value_that_returns_to_the_original_is_flagged_as_reverted():
    raw = BASE + [flow("Revenues", 2019, 95_000_000, fy=2020, accn="A2020"),
                  flow("Revenues", 2019, 100_000_000, fy=2021, accn="A2021")]
    f = pick(run(raw, years=3), "revenue", 2019)
    assert f.flags == (Flag.RESTATED,) and f.detail["reverted"] is True
    assert len(f.detail["history"]) == 2


# ---- net profit: one concept, two meanings -------------------------------------------------

def _minority_tags():
    """The gate of the mapping's profit candidate (what the figure must report as absent)."""
    [gated] = [c for c in MAPPING.for_line("net_profit") if c.unless_tagged]
    return list(gated.unless_tagged)


MINORITY_TAGS = _minority_tags()


def test_net_profit_is_net_income_for_a_filer_that_tags_no_minorities():
    # Apple-like: NetIncomeLoss only. It is the profit, and also the parent's share.
    r = run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("Assets", 2021, 500_000_000)],
            years=3)
    profit, attrib = pick(r, "net_profit", 2021), pick(r, "net_profit_attrib", 2021)
    assert (profit.status, profit.value) == (Status.OFFICIAL, Decimal(20_000_000))
    assert (profit.concept, profit.detail["none_tagged"]) == ("us-gaap:NetIncomeLoss",
                                                              MINORITY_TAGS)
    assert attrib.value == profit.value and "none_tagged" not in attrib.detail


def test_net_profit_says_the_gate_balance_was_not_looked_for_when_the_year_has_no_balance_sheet():
    r = run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000)], years=3)
    profit = pick(r, "net_profit", 2021)
    assert profit.value == Decimal(20_000_000)
    assert profit.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in profit.detail["none_tagged"]


def test_the_balance_of_minorities_is_found_in_a_filing_that_is_not_the_newest():
    # A 10-K carries two balance sheets but three income statements: the oldest year's minority
    # balance is only in the middle report. Judging the gate against the newest filing alone
    # would take the parent's share for the profit of that year.
    def ni(year, fy):
        return flow("NetIncomeLoss", year, 39, fy=fy)
    raw = BASE + [ni(2019, 2019), ni(2020, 2020), ni(2019, 2020), ni(2021, 2021), ni(2020, 2021),
                  ni(2019, 2021),
                  inst("MinorityInterest", 2019, 1, fy=2019), inst("MinorityInterest", 2020, 1, fy=2020),
                  inst("MinorityInterest", 2019, 1, fy=2020), inst("MinorityInterest", 2021, 1, fy=2021),
                  inst("MinorityInterest", 2020, 1, fy=2021)]
    r = run(raw, years=3)
    for year in (2019, 2020, 2021):
        f = pick(r, "net_profit", year)
        assert (f.status, f.reason) == (Status.MISSING, "not_tagged"), year
        assert f.detail["shadowed"][0]["why"] == "gate:us-gaap:MinorityInterest"


def _one_10k_with_three_years_of_profit(*extra):
    ni = [flow("NetIncomeLoss", y, 39, fy=2021) for y in (2019, 2020, 2021)]
    minorities = [inst("MinorityInterest", y, 1, fy=2021) for y in (2020, 2021)]  # no 2019 balance
    return pick(run(BASE + ni + minorities + list(extra), years=3), "net_profit", 2019)


def test_a_year_without_a_balance_sheet_is_official_but_says_the_gate_was_not_checked():
    # Pinned behaviour (ruling): most filers have no minorities, so the figure is kept, with the
    # unchecked gate in the detail (the rendering of a visible mark is the report's job).
    f = _one_10k_with_three_years_of_profit()
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(39))
    assert f.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in f.detail["none_tagged"]


def test_an_equity_statement_instant_is_not_a_balance_sheet():
    # StockholdersEquity of the oldest year sits in the statement of equity, which a 10-K carries
    # for three years while its balance sheet has two: it does not show the balance was looked at.
    f = _one_10k_with_three_years_of_profit(inst("StockholdersEquity", 2019, 5, fy=2021))
    assert f.detail["gate_unchecked"] == ["us-gaap:MinorityInterest"]
    assert "us-gaap:MinorityInterest" not in f.detail["none_tagged"]


def test_the_annual_condition_on_the_share_of_profit_is_judged_against_the_newest_report():
    # The older 10-K tagged the minorities' share of the 2019 profit; the newest 10-K to report
    # 2019 no longer does (renamed): judged against ANY report the profit would be lost.
    raw = BASE + [flow("NetIncomeLoss", 2019, 20, fy=2020),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2019, 1, fy=2020),
                  flow("NetIncomeLoss", 2019, 20, fy=2021)]
    f = pick(run(raw, years=3), "net_profit", 2019)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(20), "A2021")


def test_a_quarterly_minority_figure_inside_a_10k_is_not_the_annual_gate():
    quarter = flow("NetIncomeLossAttributableToNoncontrollingInterest", 2021, 1, start="2021-07-01")
    f = pick(run(BASE + [flow("NetIncomeLoss", 2021, 20_000_000), quarter], years=3),
             "net_profit", 2021)
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(20_000_000))


def test_a_filer_with_minorities_keeps_profit_and_the_parents_share_apart():
    # Coca-Cola-like: ProfitLoss 22, NetIncomeLoss 20, minorities 2. No conflict, no mixing.
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("NetIncomeLoss", 2021, 20_000_000),
                  flow("NetIncomeLossAttributableToNoncontrollingInterest", 2021, 2_000_000)]
    r = run(raw, years=3)
    profit = pick(r, "net_profit", 2021)
    assert (profit.status, profit.value, profit.concept) == (
        Status.OFFICIAL, Decimal(22_000_000), "us-gaap:ProfitLoss")
    assert pick(r, "net_profit_attrib", 2021).value == Decimal(20_000_000)
    assert pick(r, "minorities_pl", 2021).value == Decimal(2_000_000)


def test_net_income_never_stands_in_for_profit_when_minorities_exist_but_profit_loss_is_absent():
    raw = BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    r = run(raw, years=3)
    profit = pick(r, "net_profit", 2021)
    assert (profit.status, profit.reason) == (Status.MISSING, "not_tagged")
    assert pick(r, "net_profit_attrib", 2021).value == Decimal(20_000_000)


# ---- overrides ---------------------------------------------------------------------------


def override(status, key="acme:SubscriptionRevenue", line="gross_profit",
             start="2020-01-01", end="2021-12-31", oid=7, sign=1, semantic=False):
    """status: "active", or "removed" (kept in the table, marked)."""
    return Override(oid, "sec:1", "concept", key, line, D(start), D(end), "because",
                    "2026-10-21T10:00:00", semantic, sign,
                    "2026-10-21T11:00:00" if status == "removed" else None)


EXT = flow("SubscriptionRevenue", 2021, 33_000_000, prefix="acme")


def test_a_removed_override_puts_its_figure_back_to_missing_no_mapping():
    f = pick(run(BASE + [EXT], overrides=[override("removed")], years=3), "gross_profit", 2021)
    assert (f.status, f.reason, f.value) == (Status.MISSING, "no_mapping", None)
    assert f.detail == {"override_id": 7, "removed": True, "concept": "acme:SubscriptionRevenue"}


def test_active_override_supplies_the_value_flagged_as_judgement():
    f = pick(run(BASE + [EXT], overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.value == Decimal(33_000_000) and f.status == Status.OFFICIAL
    assert f.flags == (Flag.JUDGEMENT,) and f.concept == "acme:SubscriptionRevenue"
    assert f.detail == {"override_id": 7, "override_semantic": False}


def test_a_semantic_override_says_so_on_every_figure_it_feeds():
    o = override("active", semantic=True)
    f = pick(run(BASE + [EXT], overrides=[o], years=3), "gross_profit", 2021)
    assert f.detail["override_semantic"] is True and f.flags == (Flag.JUDGEMENT,)


def test_an_override_can_carry_the_sign_of_an_outflow():
    raw = BASE + [flow("OutflowTaggedPositive", 2021, 8_000_000, prefix="acme")]
    o = override("active", key="acme:OutflowTaggedPositive", line="capex_ppe", sign=-1)
    f = pick(run(raw, overrides=[o], years=3), "capex_ppe", 2021)
    assert f.value == Decimal(-8_000_000) and f.flags == (Flag.JUDGEMENT,)


def test_override_outside_its_periods_does_nothing():
    o = override("active", start="2019-01-01", end="2020-12-31")
    f = pick(run(BASE + [EXT], overrides=[o], years=3), "gross_profit", 2021)
    assert f.status == Status.MISSING and f.reason == "not_tagged"


def test_an_override_outranks_a_standard_concept_and_always_carries_the_judgement_mark():
    raw = BASE + [flow("GrossProfit", 2021, 31_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert (f.status, f.value, f.concept) == (
        Status.OFFICIAL, Decimal(33_000_000), "acme:SubscriptionRevenue")
    assert f.flags == (Flag.JUDGEMENT,)
    assert f.detail["shadowed"] == [{"concept": "us-gaap:GrossProfit", "value": "31000000",
                                     "document": "A2021", "why": "overridden"}]


def test_an_override_agreeing_with_a_standard_concept_is_still_a_judgement():
    raw = BASE + [flow("GrossProfit", 2021, 33_000_000), EXT]
    f = pick(run(raw, overrides=[override("active")], years=3), "gross_profit", 2021)
    assert f.concept == "acme:SubscriptionRevenue" and f.flags == (Flag.JUDGEMENT,)


def test_an_override_on_a_concept_the_mapping_already_lists_replaces_that_candidate():
    # The mapped candidate with a sign of its own is overridden with the opposite sign.
    raw = BASE + [flow("PaymentsToAcquirePropertyPlantAndEquipment", 2021, 7_000_000)]
    o = override("active", key="us-gaap:PaymentsToAcquirePropertyPlantAndEquipment",
                 line="capex_ppe", sign=1)
    f = pick(run(raw, overrides=[o], years=3), "capex_ppe", 2021)
    assert f.value == Decimal(7_000_000) and f.flags == (Flag.JUDGEMENT,)
    # replaced, not added beside: the mapped candidate (same concept, other sign) is not "shadowed"
    assert f.detail == {"override_id": 7, "override_semantic": False}


def test_an_override_resolves_a_line_that_was_in_conflict():
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    assert pick(run(raw, years=3), "lease_current", 2021).status == Status.CONFLICT
    o = override("active", key="us-gaap:FinanceLeaseLiabilityCurrent",
                 line="lease_current")
    f = pick(run(raw, overrides=[o], years=3), "lease_current", 2021)
    assert (f.status, f.value, f.flags) == (Status.OFFICIAL, Decimal(12), (Flag.JUDGEMENT,))


# ---- a gate that skips a value says so -----------------------------------------------------


def test_a_value_left_out_by_a_condition_is_listed_in_the_shadowed_trace():
    # NetIncomeLoss is not the profit when minorities are tagged and ProfitLoss is absent.
    raw = BASE + [flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert f.status == Status.MISSING and f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_a_value_left_out_by_a_condition_is_also_traced_on_a_figure_that_has_a_value():
    # Coca-Cola-like: ProfitLoss is the profit; NetIncomeLoss (the parent's share) is left out by
    # the gate, and the trace says so instead of silently dropping the number.
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("NetIncomeLoss", 2021, 20_000_000),
                  inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert (f.status, f.value) == (Status.OFFICIAL, Decimal(22_000_000))
    assert f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


def test_a_conflicting_figure_still_lists_the_values_a_condition_left_out():
    raw = BASE + [flow("ProfitLoss", 2021, 22_000_000), flow("ProfitLoss", 2021, 23_000_000,
                                                              accn="B2021"),
                  flow("NetIncomeLoss", 2021, 20_000_000), inst("MinorityInterest", 2021, 5_000)]
    f = pick(run(raw, years=3), "net_profit", 2021)
    assert f.status == Status.CONFLICT
    assert f.detail["shadowed"] == [
        {"concept": "us-gaap:NetIncomeLoss", "value": "20000000", "document": "A2021",
         "why": "gate:us-gaap:MinorityInterest"}]


# ---- two overrides on one line -------------------------------------------------------------


def test_two_overrides_that_collide_on_one_line_are_a_conflict_that_names_both():
    raw = BASE + [EXT, flow("OtherSubscriptions", 2021, 35_000_000, prefix="acme")]
    first = override("active", oid=7)
    second = override("active", key="acme:OtherSubscriptions", oid=8)
    silent = override("active", key="acme:ReportsNothing", oid=9)  # reports nothing: not a party
    f = pick(run(raw, overrides=[silent, second, first], years=3), "gross_profit", 2021)
    assert (f.status, f.reason) == (Status.CONFLICT, "conflict:concepts")
    assert f.detail["override_ids"] == [7, 8]  # sorted, whatever the order they were given in


def test_a_conflict_between_standard_concepts_names_no_override():
    raw = BASE + [inst("CapitalLeaseObligationsCurrent", 2021, 10),
                  inst("FinanceLeaseLiabilityCurrent", 2021, 12)]
    f = pick(run(raw, years=3), "lease_current", 2021)
    assert "override_ids" not in f.detail


# ---- two period ends with one label ------------------------------------------------------


def test_two_own_period_ends_with_the_same_label_are_recorded_not_dropped_silently():
    # The issuer mis-set fy: both annual reports say 2021.
    raw = [flow("Revenues", 2020, 110_000_000, fy=2021, accn="X2020", filed=FILED[2020]),
           flow("Revenues", 2021, 120_000_000, fy=2021, accn="X2021")]
    r = run(raw, years=2)
    assert r.label_collisions == {2021: (D("2020-09-30"), D("2021-09-30"))}
    f = pick(r, "revenue", 2021)
    assert f.value == Decimal(120_000_000)  # the latest end stands in for the label
    assert f.detail["label_collision"] == {"ends": ["2020-09-30", "2021-09-30"],
                                           "used": "2021-09-30"}


def test_three_own_ends_with_one_label_are_listed_in_date_order():
    raw = [flow("Revenues", 2019, 1, fy=2021, accn="X1", filed=FILED[2019]),
           flow("Revenues", 2020, 2, fy=2021, accn="X2", filed=FILED[2020]),
           flow("Revenues", 2021, 3, fy=2021, accn="X3")]
    assert run(raw, years=1).label_collisions == {
        2021: (D("2019-09-30"), D("2020-09-30"), D("2021-09-30"))}


def test_the_year_a_label_collision_displaced_carries_the_trace_not_a_bare_missing():
    # 52/53-week years: the shifted date of the displaced year is not in the data at all.
    raw = [flow("Revenues", 2020, 110, fy=2021, accn="X2020", filed=FILED[2020],
                start="2019-10-06", end="2020-10-03"),
           flow("Revenues", 2021, 120, fy=2021, accn="X2021", start="2020-10-04", end="2021-10-02")]
    r = run(raw, years=2)
    f = pick(r, "revenue", 2020)
    assert (f.status, f.reason) == (Status.MISSING, "no_filing_for_year")
    assert f.detail["label_collision"]["displaced_by"] == 2021
    assert f.detail["label_collision"]["ends"] == ["2020-10-03", "2021-10-02"]


def test_no_label_collision_is_reported_for_a_normal_company():
    r = run(BASE, years=3)
    assert r.label_collisions == {}
    assert "label_collision" not in pick(r, "revenue", 2021).detail


# ---- mezzanine equity ----------------------------------------------------------------------


def test_temporary_equity_is_mapped_total_first_and_the_other_parts_are_listed():
    raw = BASE + [inst("TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests",
                       2021, 300),
                  inst("RedeemableNoncontrollingInterestEquityCarryingAmount", 2021, 120)]
    f = pick(run(raw, years=3), "temporary_equity", 2021)
    assert f.value == Decimal(300) and f.status == Status.OFFICIAL
    assert [(s["concept"].split(":")[1], s["why"]) for s in f.detail["shadowed"]] == [
        ("RedeemableNoncontrollingInterestEquityCarryingAmount", "lower_rank")]


# ---- extension gaps ----------------------------------------------------------------------


def test_extension_concepts_are_gaps_until_an_override_targets_them():
    raw = BASE + [EXT, flow("OtherExt", 2021, 5, prefix="acme", start="2021-04-01")]
    gaps = extension_gaps(raw)
    assert [(g["concept"], g["period_end"], g["reason"]) for g in gaps] == [
        ("acme:SubscriptionRevenue", "2021-09-30", "no_mapping")]
    assert extension_gaps(raw, [override("active")]) == []
    assert len(extension_gaps(raw, [override("removed")])) == 1  # undone: a gap again
    elsewhere = override("active", start="2018-01-01", end="2020-12-31")  # not this year
    assert len(extension_gaps(raw, [elsewhere])) == 1


def test_restricted_cash_and_client_funds_stay_out_of_cash():
    # Funds held for clients dwarf the company's own cash; netting them would invent liquidity.
    raw = BASE + [inst("CashAndCashEquivalentsAtCarryingValue", 2021, 100_000_000),
                  inst("RestrictedCashAndCashEquivalentsAtCarryingValue", 2021, 40_000_000),
                  inst("FundsHeldForClients", 2021, 5_000_000_000),
                  inst("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", 2021,
                       5_140_000_000)]
    r = run(raw, years=3)
    assert pick(r, "cash", 2021).value == Decimal(100_000_000)
    assert pick(r, "restricted_cash", 2021).value == Decimal(40_000_000)
    assert pick(r, "client_funds_assets", 2021).value == Decimal(5_000_000_000)
    assert pick(r, "cash_cf", 2021).value == Decimal(5_140_000_000)  # the cash-flow total
    for line in ("liquid_investments", "marketable_current"):
        assert pick(r, line, 2021).status == Status.MISSING


def test_the_client_funds_obligation_reaches_the_gaps_and_an_override_maps_it():
    from dataclasses import replace

    from rawfacts import CHART, MAPPING

    from valor.normalise import normalise
    ext = replace(inst("ClientFundsObligations", 2021, 5_000_000_000),
                  concept="acme:ClientFundsObligations")
    assert [g["concept"] for g in extension_gaps(BASE + [ext])] == ["acme:ClientFundsObligations"]
    override = Override(1, "sec:1", "concept", "acme:ClientFundsObligations",
                        "client_funds_obligations", D("2020-10-01"), D("2021-09-30"),
                        "tagged by the company as the obligations to clients", "2026-10-21")
    r = normalise("sec:1", BASE + [ext], CHART, MAPPING, overrides=[override], years=3)
    f = pick(r, "client_funds_obligations", 2021)
    assert (f.value, f.flags) == (Decimal(5_000_000_000), (Flag.JUDGEMENT,))


def test_standard_taxonomies_other_than_the_big_three_are_not_extension_gaps():
    raw = [flow("Thing", 2021, "5", taxonomy=t) for t in ("srt", "cyd", "ecd", "dei")]
    assert extension_gaps(raw) == []
    assert len(extension_gaps([flow("Thing", 2021, "5", prefix="acme")])) == 1


# ---- rule N: a figure the latest filing that presents its year no longer re-reports ----------
# A filing presents a statement for a year only if it reports that statement's anchor (total
# assets, net profit, cash from operations) for it: other lines do not count.

def _two_presentations(*, rereport_tax=False, amendment=False, anchor=True):
    """FY2020 as the FY2020 10-K printed it (net income and tax), then as a later filing presents
    it (net income only, unless ``rereport_tax``): the tax line may now sit inside another line."""
    new = dict(fy=2021, accn="A2020/A", filed="2021-03-01", form="10-K/A") if amendment else dict(
        fy=2021)
    raw = [flow("Revenues", 2020, 110_000_000), flow("IncomeTaxExpenseBenefit", 2020, 5_000_000),
           flow("NetIncomeLoss", 2020, 9_000_000),
           flow("Revenues", 2021, 120_000_000), flow("IncomeTaxExpenseBenefit", 2021, 6_000_000),
           flow("NetIncomeLoss", 2021, 10_000_000)]
    if anchor:
        raw.append(flow("NetIncomeLoss", 2020, 9_000_000, **new))
    raw.append(flow("Revenues", 2020, 110_000_000, **new))
    if rereport_tax:
        raw.append(flow("IncomeTaxExpenseBenefit", 2020, 5_000_000, **new))
    return raw


def test_a_line_the_newer_filing_of_the_same_year_no_longer_reports_carries_n():
    f = pick(run(_two_presentations(), years=2), "income_tax", 2020)
    assert (f.status, f.value, f.document) == (Status.OFFICIAL, Decimal(5_000_000), "A2020")
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags
    assert f.detail["latest_presentation"] == "A2021" and f.detail["filed"] == "2021-11-01"
    assert mark(f) == "✓N"


def test_the_line_that_the_newer_filing_does_report_has_no_n():
    r = run(_two_presentations(rereport_tax=True), years=2)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "income_tax", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "revenue", 2020).flags


def test_a_year_whose_newest_presenting_filing_is_the_figures_own_has_no_n():
    # nothing presents 2020 after the FY2020 report; and 2021 is the latest year there is
    r = run(_two_presentations(anchor=False), years=2)
    assert all(Flag.NOT_IN_LATEST_PRESENTATION not in f.flags for f in r.facts)


def test_an_amendment_is_a_newer_presentation_of_the_year():
    f = pick(run(_two_presentations(amendment=True), years=2), "income_tax", 2020)
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags
    assert (f.detail["latest_presentation"], f.detail["filed"]) == ("A2020/A", "2021-03-01")


def test_a_later_filing_that_only_repeats_opening_balances_does_not_present_the_old_year():
    """The real cause (Apple FY2017): a 10-K three years later still reports the cash a cash-flow
    statement opens with and the equity an equity statement opens with, at a date it does not
    present. That must not make every line of the old year 'not re-reported'."""
    raw = [
        flow("NetCashProvidedByUsedInOperatingActivities", 2020, 30_000_000),
        flow("PaymentsOfDividends", 2020, 4_000_000), inst("Assets", 2020, 9_000_000),
        inst("Goodwill", 2020, 2_000_000),
        flow("NetCashProvidedByUsedInOperatingActivities", 2021, 31_000_000, fy=2021),
        inst("Assets", 2021, 9_500_000, fy=2021), flow("NetIncomeLoss", 2021, 10_000_000),
        # the FY2021 filing's only facts at the 2020 date: opening cash and opening equity
        inst("CashCashEquivalentsRestrictedCashAndRestrictedCashEquivalents", 2020, 3_000_000,
             fy=2021),
        inst("StockholdersEquity", 2020, 5_000_000, fy=2021)]
    r = run(raw, years=2)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "dividends_paid", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "goodwill", 2020).flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "cfo", 2020).flags


def test_a_balance_sheet_line_is_judged_against_the_total_assets_of_the_newest_filing():
    raw = [inst("Assets", 2020, 9_000_000), inst("Goodwill", 2020, 2_000_000),
           flow("NetIncomeLoss", 2020, 1),
           inst("Assets", 2020, 9_000_000, fy=2021), inst("Assets", 2021, 9_500_000, fy=2021),
           flow("NetIncomeLoss", 2021, 1, fy=2021)]
    f = pick(run(raw, years=2), "goodwill", 2020)
    assert Flag.NOT_IN_LATEST_PRESENTATION in f.flags and f.detail["latest_presentation"] == "A2021"


def test_n_leaves_the_value_and_the_status_alone_and_never_marks_a_gap_or_another_statement():
    raw = _two_presentations() + [inst("Assets", 2020, 9_000_000)]
    r = run(raw, years=2)
    tax = pick(r, "income_tax", 2020)
    assert (tax.status, tax.value) == (Status.OFFICIAL, Decimal(5_000_000))
    gap = pick(r, "gross_profit", 2020)  # not reported by anybody: a gap, not a withdrawn line
    assert gap.status == Status.MISSING and Flag.NOT_IN_LATEST_PRESENTATION not in gap.flags
    # the balance sheet of 2020 is presented by one filing only: the income statement of the
    # later filing says nothing about it
    assert Flag.NOT_IN_LATEST_PRESENTATION not in pick(r, "total_assets", 2020).flags


def test_where_no_filing_reports_the_anchor_nothing_is_marked():
    """No net profit anywhere: the engine cannot tell which filing presents the income statement,
    so it says nothing (a later filing that drops a line is not evidence by itself)."""
    raw = [f for f in _two_presentations() if "NetIncomeLoss" not in f.concept]
    r = run(raw, years=2)
    assert all(Flag.NOT_IN_LATEST_PRESENTATION not in f.flags for f in r.facts)


def _cf_with(extra):
    return [flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000), *extra]


def test_an_exchange_rate_effect_under_an_unmapped_concept_is_traced_on_the_missing_line():
    for concept, prefix in (("EffectOfExchangeRateOnCashHeld", "us-gaap"),
                            ("EffectOfExchangeRateOnCashAndRestrictedCash", "us-gaap"),
                            ("ForeignExchangeRateImpactOnCash", "acme")):
        f = pick(run(_cf_with([flow(concept, 2021, 7, prefix=prefix)]), years=1), "fx_effect", 2021)
        assert f.status == Status.MISSING and f.reason == "not_tagged"
        assert f.detail["unmapped_fx_concepts"] == [f"{prefix}:{concept}"], concept


def test_a_mapped_fx_effect_or_none_at_all_leaves_no_trace():
    mapped = flow("EffectOfExchangeRateOnCashAndCashEquivalents", 2021, 7)
    assert pick(run(_cf_with([mapped]), years=1), "fx_effect", 2021).value == Decimal(7)
    f = pick(run(_cf_with([flow("Revenues", 2021, 5)]), years=1), "fx_effect", 2021)
    assert f.status == Status.MISSING and "unmapped_fx_concepts" not in f.detail


def test_an_fx_effect_under_an_unrecognised_extension_name_is_never_a_failure_of_the_statement():
    """Net change 14 = CFO 30 + CFI -10 + CFF -7 + an effect of 1 that the filer tagged as
    acme:EffectOfForeignCurrencyOnCash: no ExchangeRate and no Cash in the name, so nothing
    recognises it, the effect is assumed zero, and the sheet looks off by one. Not an accusation."""
    from valor.integrity import NOT_CHECKED, check_integrity
    raw = [flow("NetCashProvidedByUsedInOperatingActivities", 2021, 30_000_000),
           flow("NetCashProvidedByUsedInInvestingActivities", 2021, -10_000_000),
           flow("NetCashProvidedByUsedInFinancingActivities", 2021, -7_000_000),
           flow("CashAndCashEquivalentsPeriodIncreaseDecrease", 2021, 14_000_000),
           flow("EffectOfForeignCurrencyOnCash", 2021, 1_000_000, prefix="acme")]
    facts, results = check_integrity(run(raw, years=1).facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "assumed zero" in r.detail
    assert all(f.status != Status.OFFICIAL_INCONSISTENT for f in facts)


def _three_balance_sheets(*, note_dates=()):
    """Three 10-Ks, each with its own balance sheet (this year and last): the FY2021 one may also
    tag total assets at an older date in a note (assets by segment), which presents nothing."""
    raw = []
    for fy in (2019, 2020, 2021):
        raw.append(flow("NetIncomeLoss", fy, 10_000_000))
        for year in (fy, fy - 1):
            if fy == 2019 and year != 2019:
                continue
            raw += [inst("Assets", year, 9_000_000, fy=fy), inst("Goodwill", year, 2_000_000, fy=fy)]
    raw += [inst("Assets", year, 9_000_000, fy=2021) for year in note_dates]
    return raw


def test_an_anchor_tagged_in_a_note_for_an_old_date_does_not_make_a_filing_present_that_year():
    plain = pick(run(_three_balance_sheets(), years=3), "goodwill", 2019)
    noted = pick(run(_three_balance_sheets(note_dates=(2019,)), years=3), "goodwill", 2019)
    assert Flag.NOT_IN_LATEST_PRESENTATION not in plain.flags
    assert Flag.NOT_IN_LATEST_PRESENTATION not in noted.flags  # a note is not a balance sheet


# ---- rule N: the branches nothing else pins ------------------------------------------------

def _presenting(accn_fy, *extra, years=(2020,)):
    """A filing (the FY ``accn_fy`` 10-K) that presents the income statement of ``years``."""
    return [flow("NetIncomeLoss", y, 9_000_000, fy=accn_fy) for y in years] + list(extra)


def test_another_candidate_of_the_line_in_the_newer_filing_is_still_the_line():
    """A2020 gives ProfitLoss. A2021 gives NetIncomeLoss with a noncontrolling-interest profit, so
    the gate leaves NetIncomeLoss out of net_profit and the figure stays A2020's. A2021 still
    reports a candidate of the line, so the line is not withdrawn (only the figure's own concept
    is not the test)."""
    raw = [flow("ProfitLoss", 2020, 9_000_000), flow("ProfitLoss", 2021, 10_000_000),
           flow("NetIncomeLoss", 2020, 8_000_000, fy=2021),
           flow("NetIncomeLossAttributableToNoncontrollingInterest", 2020, 1_000_000, fy=2021),
           flow("NetIncomeLoss", 2021, 9_000_000)]
    f = pick(run(raw, years=2), "net_profit", 2020)
    assert (f.document, f.concept) == ("A2020", "us-gaap:ProfitLoss")
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags


def test_a_figure_from_a_filing_newer_than_the_last_presentation_is_never_marked():
    """A2021 reports revenue for 2020 (an opening comparative) but not the net profit: the last
    filing that PRESENTS 2020 is A2020, which has no revenue. The figure is newer than that."""
    raw = ([flow("NetIncomeLoss", 2020, 9_000_000), flow("NetIncomeLoss", 2021, 9_000_000)]
           + [flow("Revenues", 2020, 110_000_000, fy=2021)])
    f = pick(run(raw, years=2), "revenue", 2020)
    assert f.document == "A2021"
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags


def test_an_overridden_extension_concept_the_newer_filing_still_gives_is_the_line():
    ext = "SubscriptionRevenue"
    raw = (_presenting(2020, flow(ext, 2020, 7_000_000, prefix="acme"))
           + _presenting(2021, flow(ext, 2020, 7_000_000, prefix="acme", fy=2021),
                         years=(2020, 2021)))
    o = override("active", end="2021-12-31")
    f = pick(run(raw, overrides=[o], years=2), "gross_profit", 2020)
    assert f.concept == "acme:SubscriptionRevenue"
    assert Flag.NOT_IN_LATEST_PRESENTATION not in f.flags


def test_an_ambiguous_concept_with_no_real_candidate_is_a_named_gap_not_a_not_tagged():
    # MarketableSecurities may be the current line, the non-current one or their sum: reading it
    # as either would be a guess, and calling the line "not tagged" would read as a zero.
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000)]
    f = pick(run(raw, years=3), "marketable_current", 2021)
    assert (f.status, f.value) == (Status.MISSING, None)
    assert f.reason == "ambiguous_concept:us-gaap:MarketableSecurities"
    assert f.detail["concept"] == "us-gaap:MarketableSecurities"
    assert "override" in f.detail["resolve_with"]
    assert pick(run(raw, years=3), "marketable_noncurrent", 2021).reason == (
        "ambiguous_concept:us-gaap:MarketableSecurities")


def test_a_real_candidate_beats_the_ambiguous_concept():
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000),
                  inst("MarketableSecuritiesCurrent", 2021, 1_200_000_000)]
    f = pick(run(raw, years=3), "marketable_current", 2021)
    assert (f.value, f.concept) == (Decimal(1_200_000_000), "us-gaap:MarketableSecuritiesCurrent")


def test_without_the_ambiguous_concept_the_line_is_still_not_tagged():
    assert pick(run(BASE, years=3), "marketable_current", 2021).reason == "not_tagged"


def test_an_override_resolves_an_ambiguous_concept():
    override = Override(1, "sec:1", "concept", "us-gaap:MarketableSecurities", "marketable_current",
                        D("2020-10-01"), D("2021-09-30"), "the current line", "2026-10-22")
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000)]
    r = normalise("sec:1", raw, CHART, MAPPING, overrides=[override], years=3)
    assert pick(r, "marketable_current", 2021).value == Decimal(1_699_000_000)


def test_the_ambiguous_concept_is_a_gap_only_in_a_year_the_filer_reports():
    # a comparative column of the FY2019 report for 2018, a year with no report of its own
    raw = BASE + [flow("Revenues", 2018, 90_000_000, fy=2019, filed=FILED[2019], accn="A2019"),
                  inst("MarketableSecurities", 2018, 1_000_000_000, fy=2019, filed=FILED[2019],
                       accn="A2019")]
    assert pick(run(raw, years=5), "marketable_current", 2018).reason == "no_filing_for_year"


def test_a_concept_claimed_by_an_override_of_one_line_is_not_ambiguous_for_the_sibling_line():
    override = Override(1, "sec:1", "concept", "us-gaap:MarketableSecurities", "marketable_current",
                        D("2020-10-01"), D("2021-09-30"), "the current line", "2026-10-22")
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000)]
    r = normalise("sec:1", raw, CHART, MAPPING, overrides=[override], years=3)
    assert pick(r, "marketable_current", 2021).value == Decimal(1_699_000_000)
    assert pick(r, "marketable_noncurrent", 2021).reason == "not_tagged"


def test_a_claim_covers_only_its_own_periods():
    override = Override(1, "sec:1", "concept", "us-gaap:MarketableSecurities", "marketable_current",
                        D("2020-10-01"), D("2021-09-30"), "the current line", "2026-10-22")
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000),
                  inst("MarketableSecurities", 2020, 1_500_000_000)]
    r = normalise("sec:1", raw, CHART, MAPPING, overrides=[override], years=3)
    assert pick(r, "marketable_noncurrent", 2021).reason == "not_tagged"
    assert pick(r, "marketable_noncurrent", 2020).reason == (
        "ambiguous_concept:us-gaap:MarketableSecurities")


def test_a_removed_override_no_longer_claims_the_concept():
    gone = Override(1, "sec:1", "concept", "us-gaap:MarketableSecurities", "marketable_current",
                    D("2020-10-01"), D("2021-09-30"), "the current line", "2026-10-22",
                    removed_at="2026-10-23")
    raw = BASE + [inst("MarketableSecurities", 2021, 1_699_000_000)]
    r = normalise("sec:1", raw, CHART, MAPPING, overrides=[gone], years=3)
    assert pick(r, "marketable_noncurrent", 2021).reason == (
        "ambiguous_concept:us-gaap:MarketableSecurities")


def amb(**kw):
    """MarketableSecurities as the FY2021 filing reports it, changed by ``kw``; the line is read
    at 2021-09-30 and must stay not_tagged unless the fact is an annual USD balance of that date."""
    return inst("MarketableSecurities", 2021, 1_699_000_000, **kw)


def test_an_ambiguous_concept_in_another_year_does_not_make_this_year_a_gap():
    raw = BASE + [inst("MarketableSecurities", 2020, 1_500_000_000)]
    r = run(raw, years=3)
    assert pick(r, "marketable_current", 2021).reason == "not_tagged"
    assert pick(r, "marketable_noncurrent", 2021).reason == "not_tagged"
    assert pick(r, "marketable_current", 2020).reason == (
        "ambiguous_concept:us-gaap:MarketableSecurities")


def test_an_ambiguous_concept_in_a_quarterly_report_does_not_make_the_year_a_gap():
    for form, end in (("10-Q", "2021-09-30"), ("10-Q", "2021-06-30")):
        raw = BASE + [amb(form=form, end=end, fp="Q3")]
        r = run(raw, years=3)
        assert pick(r, "marketable_current", 2021).reason == "not_tagged", (form, end)


def test_an_ambiguous_concept_in_another_currency_does_not_make_the_year_a_gap():
    r = run(BASE + [amb(unit="EUR")], years=3)
    assert pick(r, "marketable_current", 2021).reason == "not_tagged"


def test_an_ambiguous_concept_as_a_duration_fact_does_not_make_the_year_a_gap():
    r = run(BASE + [flow("MarketableSecurities", 2021, 1_699_000_000)], years=3)
    assert pick(r, "marketable_current", 2021).reason == "not_tagged"


def test_a_mezzanine_built_from_part_of_the_reported_parts_is_a_judgement():
    parts = [flow("Revenues", 2021, 100), inst("TemporaryEquityCarryingAmountAttributableToParent", 2021, 3),
             inst("RedeemableNoncontrollingInterestEquityPreferredCarryingAmount", 2021, 97)]
    f = pick(run(parts, years=3), "temporary_equity", 2021)
    assert f.value == 3 and Flag.JUDGEMENT in f.flags
    assert [s["value"] for s in f.detail["shadowed"]] == ["97"]
    whole = pick(run(parts[:2], years=3), "temporary_equity", 2021)
    assert whole.value == 3 and Flag.JUDGEMENT not in whole.flags
    # a rival at zero is not another part
    zero = [parts[0], parts[1],
            inst("RedeemableNoncontrollingInterestEquityPreferredCarryingAmount", 2021, 0)]
    assert Flag.JUDGEMENT not in pick(run(zero, years=3), "temporary_equity", 2021).flags


def test_only_a_lower_ranked_part_of_the_mezzanine_makes_it_a_judgement():
    # the older filing reported the whole and a part beside it; the newer one only the whole: the
    # part is listed as "older_filing", a different measure, not as a part left out of the figure
    new = dict(fy=2022, accn="A2022", filed="2022-11-01")
    raw = [flow("Revenues", 2021, 100),
           inst("TemporaryEquityCarryingAmountAttributableToParent", 2021, 3),
           inst("RedeemableNoncontrollingInterestEquityPreferredCarryingAmount", 2021, 97),
           inst("TemporaryEquityCarryingAmountAttributableToParent", 2021, 3, **new)]
    f = pick(run(raw, years=3), "temporary_equity", 2021)
    why = {e["why"] for e in f.detail["shadowed"]}
    assert why == {"older_filing"} and f.value == 3
    assert Flag.JUDGEMENT not in f.flags


def test_a_lower_ranked_rival_on_another_line_is_not_a_judgement():
    raw = [flow("Revenues", 2021, 100), flow("SalesRevenueNet", 2021, 90)]
    f = pick(run(raw, years=3), "revenue", 2021)
    assert f.value == 100 and [e["why"] for e in f.detail["shadowed"]] == ["lower_rank"]
    assert Flag.JUDGEMENT not in f.flags


def test_a_year_with_no_filing_never_borrows_the_period_of_another_year():
    # A filer whose own fiscal-year labels drift against the calendar (Diageo: the report for the year
    # to 30 Jun 2023 says fy=2022): the year with no filing at all is placed by shifting the latest end,
    # and that shifted date can be the end of ANOTHER year. It must stay a missing year of its own:
    # the figures of the other year are not its figures, and two rows of one key crash the store.
    old = dict(accn="A2019", fy=2019, filed="2019-11-01")
    new = dict(accn="A2020", fy=2020, filed="2021-11-01")
    raw = [flow("Revenues", 2019, 190, **old), flow("Revenues", 2018, 180, **old),
           flow("Revenues", 2017, 170, **old), flow("Revenues", 2021, 210, **new)]
    r = run(raw, years=5)
    revenue = [f for f in r.facts if f.line_item == "revenue"]
    assert len({f.period_end for f in revenue}) == len(revenue)  # one row per period
    assert (pick(r, "revenue", 2017).value, pick(r, "revenue", 2017).period_end) == (
        Decimal(170), "2017-09-30")
    missing = pick(r, "revenue", 2016)
    assert (missing.value, missing.status, missing.reason) == (None, Status.MISSING, "no_filing_for_year")


def _drifting_filer():
    # Reports for the years ending 30 Sep: 2016 (labelled 2015), 2019 (with the comparatives 2018 and
    # 2017) and 2021 (labelled 2020). The end of 2017 derives label 2016, so the year labelled 2017 is
    # reported by nobody and its shifted placeholder (2018-09-30) walks onto three real ends.
    first = dict(accn="A2015", fy=2015, filed="2016-11-01")
    old = dict(accn="A2019", fy=2019, filed="2019-11-01")
    new = dict(accn="A2020", fy=2020, filed="2021-11-01")
    return [flow("Revenues", 2016, 160, **first), flow("Revenues", 2019, 190, **old),
            flow("Revenues", 2018, 180, **old), flow("Revenues", 2017, 170, **old),
            flow("Revenues", 2021, 210, **new)]


def test_a_placeholder_end_walks_back_past_every_real_end_including_those_outside_the_window():
    r = run(_drifting_filer(), years=5)  # labels 2016-2020: the end of label 2015 is outside it
    revenue = [f for f in r.facts if f.line_item == "revenue"]
    assert len({f.period_end for f in revenue}) == len(revenue)
    missing = pick(r, "revenue", 2017)
    assert (missing.value, missing.reason) == (None, "no_filing_for_year")
    assert missing.period_end not in {"2016-09-30", "2017-09-30", "2018-09-30"}


def test_two_consecutive_years_with_no_filing_get_ends_of_their_own():
    # the Diageo shape: several years before the first report, all shifted from the same latest end
    old = dict(accn="A2019", fy=2019, filed="2019-11-01")
    new = dict(accn="A2020", fy=2020, filed="2021-11-01")
    raw = [flow("Revenues", 2019, 190, **old), flow("Revenues", 2018, 180, **old),
           flow("Revenues", 2017, 170, **old), flow("Revenues", 2021, 210, **new)]
    r = run(raw, years=6)  # labels 2015 and 2016 have no filing
    revenue = [f for f in r.facts if f.line_item == "revenue"]
    assert len({f.period_end for f in revenue}) == len(revenue)
    assert [pick(r, "revenue", y).reason for y in (2015, 2016)] == ["no_filing_for_year"] * 2
