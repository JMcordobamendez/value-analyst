from dataclasses import replace
from datetime import date, timedelta
from decimal import Decimal

from rawfacts import flow as raw_flow
from rawfacts import inst, run

from valor.chart import Candidate, load_us_gaap
from valor.integrity import (
    FAIL,
    NOT_CHECKED,
    PASS,
    SKIPPED,
    SKIPPED_YEARS,
    IdentityResult,
    check_integrity,
)
from valor.model import NO_FILING_FOR_YEAR, Fact, Source, Status
from valor.select import LOWER_RANK, OLDER_FILING, OVERRIDDEN

CHART, MAPPING = load_us_gaap()


def fact(line, year, value, status=Status.OFFICIAL, start=None, end=None):
    kw = dict(value=Decimal(value), unit="USD") if status == Status.OFFICIAL else dict(
        reason="not_tagged")
    if CHART.line(line).kind == "flow":  # a flow covers a dated period: the year before's end + 1
        kw["period_start"] = start or f"{year - 1}-10-01"
    return Fact("sec:1", line, year, end or f"{year}-09-30", Source.SEC_XBRL, status, **kw)


def statement(year, **lines):
    return [fact(line, year, v) for line, v in lines.items()]


M = 1_000_000
BALANCED = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, total_equity=200 * M, equity_attrib=190 * M,
                     minorities_bs=10 * M)


def outcome(results, identity, year=2021):
    [r] = [r for r in results if r.identity == identity and r.fiscal_year == year]
    return r.outcome


def untagged(line, year):
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, Status.MISSING,
                reason="not_tagged")


def test_a_filer_without_minorities_is_checked_against_attributable_equity():
    ok = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, equity_attrib=200 * M)
          + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    _, results = check_integrity(ok, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == PASS
    ids = {r.identity for r in results if r.fiscal_year == 2021}
    assert "bs_liabilities_equity" not in ids and "bs_equity_split" not in ids  # n/a, no noise
    bad = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, equity_attrib=150 * M)
           + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    marked, results = check_integrity(bad, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == FAIL
    assert all(f.status == Status.OFFICIAL_INCONSISTENT for f in marked if f.value is not None)


def test_a_balanced_balance_sheet_passes_every_identity_it_can_run():
    facts, results = check_integrity(BALANCED, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts)
    assert [outcome(results, i) for i in
            ("bs_balance", "bs_liabilities_equity", "bs_equity_split")] == [PASS] * 3


def test_a_balance_sheet_that_does_not_balance_is_official_inconsistent_with_the_identity():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                    total_liabilities=300 * M, total_equity=150 * M)
    facts, results = check_integrity(bad + statement(2021, revenue=10 * M), CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == FAIL
    bs = [f for f in facts if f.line_item.startswith(("total_",))]
    assert {f.status for f in bs} == {Status.OFFICIAL_INCONSISTENT}
    assert bs[0].value is not None  # values are kept
    assert bs[0].detail["failed_identities"] == ["bs_liabilities_equity"]
    revenue = next(f for f in facts if f.line_item == "revenue")
    assert revenue.status == Status.OFFICIAL  # another statement is untouched


def test_rounding_of_one_reported_unit_per_line_is_tolerated():
    facts = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=200 * M + M)
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "is_gross_profit") == PASS  # off by 1M, tolerance 3M
    far = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=210 * M)
    assert outcome(check_integrity(far, CHART, MAPPING)[1], "is_gross_profit") == FAIL


def test_a_missing_input_is_not_checked_and_never_passes():
    facts = statement(2021, total_assets=500 * M) + [
        fact("total_liabilities_and_equity", 2021, 0, Status.MISSING)]
    _, results = check_integrity(facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "bs_balance"]
    assert r.outcome == NOT_CHECKED and "total_liabilities_and_equity" in r.detail


def test_a_conflicted_input_is_not_checked():
    facts = statement(2021, total_assets=500 * M) + [
        Fact("sec:1", "total_liabilities_and_equity", 2021, "2021-09-30", Source.SEC_XBRL,
             Status.CONFLICT, reason="conflict:concepts")]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED


def test_cash_flow_net_change_includes_fx_as_the_mapping_says():
    cf = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                   fx_effect=1 * M)
    assert outcome(check_integrity(cf, CHART, MAPPING)[1], "cf_net_change") == PASS
    off = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                    fx_effect=-9 * M)
    assert outcome(check_integrity(off, CHART, MAPPING)[1], "cf_net_change") == FAIL


def test_a_filer_with_no_fx_line_is_checked_without_it():
    """Apple has no effect-of-exchange-rates line: its absence is a zero, not an unchecked year."""
    cf = statement(2021, net_change_cash=13 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [
        untagged("fx_effect", 2021)]
    assert outcome(check_integrity(cf, CHART, MAPPING)[1], "cf_net_change") == PASS
    # but a zero that was only ASSUMED can make the identity pass, never fail it: an effect the
    # filer tagged under a name nobody recognised would be accused of an inconsistency
    off = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [
        untagged("fx_effect", 2021)]
    facts, results = check_integrity(off, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "assumed zero" in r.detail
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)


def test_an_exchange_rate_effect_tagged_but_not_mapped_is_not_checked_never_a_failure():
    """The net change is off by the FX effect the filer tagged under a concept nobody maps: that
    is not an inconsistency of the statement, and nothing may be marked official_inconsistent."""
    fx = Fact("sec:1", "fx_effect", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
              reason="not_tagged", period_start="2020-10-01",
              detail={"unmapped_fx_concepts": ["acme:EffectOfExchangeRateOnCashHeld"]})
    cf = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M) + [fx]
    facts, results = check_integrity(cf, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_net_change"]
    assert r.outcome == NOT_CHECKED and "acme:EffectOfExchangeRateOnCashHeld" in r.detail
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)


def test_cash_roll_uses_the_previous_year_and_is_not_checked_for_the_first_year():
    facts = (statement(2020, cash_cf=100 * M)
             + statement(2021, cash_cf=114 * M, net_change_cash=14 * M))
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == PASS
    assert outcome(results, "cf_cash_roll", 2020) == NOT_CHECKED
    broken = (statement(2020, cash_cf=100 * M)
              + statement(2021, cash_cf=130 * M, net_change_cash=14 * M))
    marked, results = check_integrity(broken, CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == FAIL
    assert {f.status for f in marked if f.fiscal_year == 2021} == {Status.OFFICIAL_INCONSISTENT}
    assert {f.status for f in marked if f.fiscal_year == 2020} == {Status.OFFICIAL}


def test_a_loss_making_company_with_negative_equity_is_not_flagged_inconsistent():
    # liabilities exceed assets: equity is legitimately negative (buy-backs, accumulated losses)
    deficit = statement(2021, total_assets=300 * M, total_liabilities_and_equity=300 * M,
                        total_liabilities=380 * M, total_equity=-80 * M, equity_attrib=-80 * M,
                        net_profit_attrib=-25 * M)
    deficit += [untagged("minorities_bs", 2021)]
    facts, results = check_integrity(deficit, CHART, MAPPING)
    assert all(f.status == Status.OFFICIAL for f in facts if f.value is not None)
    assert not [r for r in results if r.outcome == FAIL]


# ---- mezzanine equity ----------------------------------------------------------------------

MEZZANINE = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=300 * M, total_equity=150 * M, equity_attrib=140 * M,
                      minorities_bs=10 * M)


def test_a_sheet_that_balances_only_with_temporary_equity_passes_with_it_and_fails_without():
    with_te = MEZZANINE + statement(2021, temporary_equity=50 * M)
    facts, results = check_integrity(with_te, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == PASS
    assert all(f.status == Status.OFFICIAL for f in facts)
    # the same sheet with the mezzanine line not reported: 300 + 150 != 500
    _, results = check_integrity(MEZZANINE + [untagged("temporary_equity", 2021)], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_a_filer_without_mezzanine_equity_is_checked_as_before():
    _, results = check_integrity(BALANCED + [untagged("temporary_equity", 2021)], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == PASS


def test_the_no_minorities_identity_also_counts_temporary_equity():
    sheet = (statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                       total_liabilities=300 * M, equity_attrib=150 * M, temporary_equity=50 * M)
             + [untagged("total_equity", 2021), untagged("minorities_bs", 2021)])
    _, results = check_integrity(sheet, CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity_no_minorities") == PASS


def test_a_mezzanine_reported_in_several_parts_never_fails_the_sheet_it_cannot_model():
    # Only one part is modelled; a sheet that does not balance may be missing the other parts.
    te = Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
              value=Decimal(30 * M), unit="USD",
              detail={"shadowed": [{"concept": "us-gaap:RedeemableNoncontrollingInterest"
                                    "EquityCarryingAmount", "value": "20000000",
                                    "document": "A", "why": LOWER_RANK}]})
    facts, results = check_integrity(MEZZANINE + [te], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert all(f.status == Status.OFFICIAL for f in facts)  # not marked inconsistent


def _mezzanine_with(*whys):
    shadowed = [{"concept": f"us-gaap:Part{i}", "value": "20000000", "document": "A", "why": why}
                for i, why in enumerate(whys)]
    return Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(30 * M), unit="USD", detail={"shadowed": shadowed})


def test_shadowed_values_that_are_not_other_parts_do_not_hide_a_real_failure():
    # An older filing's concept, an override's rival or a gate trace is a different version or
    # measure of the same line, not a second part of the mezzanine: the sheet really is off.
    for why in (OLDER_FILING, OVERRIDDEN, "gate:us-gaap:SomeConcept"):
        facts, results = check_integrity(MEZZANINE + [_mezzanine_with(why)], CHART, MAPPING)
        assert outcome(results, "bs_liabilities_equity") == FAIL, why
        assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in facts), why


def test_one_lower_ranked_part_among_other_traces_still_makes_the_check_impossible():
    te = _mezzanine_with(OLDER_FILING, LOWER_RANK, OVERRIDDEN)
    _, results = check_integrity(MEZZANINE + [te], CHART, MAPPING)
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED


# ---- fix round 1 ---------------------------------------------------------------------------


def sheet_with_total(total, year=2021):
    return statement(year, total_assets=500 * M, total_liabilities_and_equity=total,
                     total_liabilities=300 * M, total_equity=total - 300 * M)


def test_the_tolerance_is_one_unit_per_term_and_applies_in_both_directions():
    # bs_balance sums two terms of unit 1M each: 2M passes (the limit itself), 2M + 1 does not.
    def balance(liabilities_and_equity):
        facts = statement(2021, total_assets=500 * M,
                          total_liabilities_and_equity=liabilities_and_equity)
        return outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance")

    assert balance(501 * M) == PASS
    assert balance(502 * M) == PASS  # exactly the tolerance
    assert balance(502 * M + 1) == FAIL
    assert balance(498 * M) == PASS and balance(498 * M - 1) == FAIL  # a negative difference
    assert balance(520 * M) == FAIL and balance(480 * M) == FAIL


def _ids(results, year=2021):
    return {r.identity for r in results if r.fiscal_year == year}


def test_the_balance_variant_follows_what_the_filer_tags_for_equity():
    base = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                     total_liabilities=300 * M, equity_attrib=200 * M)
    tagged_total = statement(2021, total_equity=200 * M)
    tagged_minorities = statement(2021, minorities_bs=0)
    # total equity tagged, no minorities: the full identity runs, the split does not apply
    ids = _ids(check_integrity(
        base + tagged_total + [untagged("minorities_bs", 2021)], CHART, MAPPING)[1])
    assert {"bs_liabilities_equity"} <= ids and not (
        ids & {"bs_equity_split", "bs_liabilities_equity_no_minorities"})
    # minorities tagged, total equity not: not the no-minorities variant; both gaps are reported
    results = check_integrity(
        base + tagged_minorities + [untagged("total_equity", 2021)], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert outcome(results, "bs_equity_split") == NOT_CHECKED
    assert "bs_liabilities_equity_no_minorities" not in _ids(results)
    # total equity MISSING for another reason is not "no minorities": never swapped for the
    # variant that does not need it
    broken = [Fact("sec:1", "total_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
                   reason="no_mapping")]
    results = check_integrity(base + broken + [untagged("minorities_bs", 2021)], CHART,
                              MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == NOT_CHECKED
    assert "bs_liabilities_equity_no_minorities" not in _ids(results)


def test_only_figures_with_a_value_and_a_trusted_status_feed_an_identity():
    # Plan 6, Task 12: a PDF figure that passed its checks is a term too (it was official-only before);
    # a figure no one vouches for (unverified, missing) still is not
    for status, expected in ((Status.PDF_SINGLE, PASS), (Status.UNVERIFIED, NOT_CHECKED)):
        value = (dict(value=Decimal(500 * M), unit="USD") if status == Status.PDF_SINGLE
                 else dict(reason="pdf_check_failed:identity"))
        term = Fact("sec:1", "total_assets", 2021, "2021-09-30", Source.PDF, status, **value)
        facts = [term] + statement(2021, total_liabilities_and_equity=500 * M)
        assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == expected, status


def test_every_failing_identity_of_a_statement_is_listed_and_the_rest_is_preserved():
    facts = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M,
                      total_liabilities=300 * M, total_equity=150 * M)
    facts[0] = replace(facts[0], detail={"history": [{"value": "1"}]})
    conflict = Fact("sec:1", "equity_attrib", 2021, "2021-09-30", Source.SEC_XBRL,
                    Status.CONFLICT, reason="conflict:concepts")
    marked, _ = check_integrity(facts + [conflict], CHART, MAPPING)
    assets = next(f for f in marked if f.line_item == "total_assets")
    assert assets.detail["failed_identities"] == ["bs_balance", "bs_liabilities_equity"]
    assert assets.detail["history"] == [{"value": "1"}]  # provenance survives the marking
    assert next(f for f in marked if f.line_item == "equity_attrib").status == Status.CONFLICT


def test_each_identity_marks_the_figures_of_its_own_statement():
    gross = statement(2021, gross_profit=100 * M, revenue=300 * M, cost_of_sales=210 * M)
    cash = statement(2021, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M, cff=-7 * M,
                     fx_effect=-9 * M)
    balance = statement(2021, total_assets=500 * M)
    marked, _ = check_integrity(gross + cash + balance, CHART, MAPPING)
    status = {f.line_item: f.status for f in marked}
    bad = Status.OFFICIAL_INCONSISTENT
    assert status["revenue"] == bad and status["gross_profit"] == bad
    assert status["cfo"] == bad and status["net_change_cash"] == bad
    assert status["total_assets"] == Status.OFFICIAL


def test_checking_twice_gives_the_same_result():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M)
    marked, results = check_integrity(bad, CHART, MAPPING)
    again, results2 = check_integrity(marked, CHART, MAPPING)
    assert results2 == results and again == marked
    assert outcome(results2, "bs_balance") == FAIL


def test_results_are_serialisable_sorted_and_name_the_year_of_what_is_missing():
    r = IdentityResult("bs_balance", 2021, FAIL, "off by 5")
    assert r.as_dict() == {"identity": "bs_balance", "fiscal_year": 2021, "outcome": FAIL,
                           "detail": "off by 5"}
    facts = (statement(2022, total_assets=500 * M) + statement(2020, total_assets=500 * M)
             + [untagged("total_liabilities_and_equity", 2020),
                untagged("total_liabilities_and_equity", 2022)])
    results = [x for x in check_integrity(facts, CHART, MAPPING)[1] if x.identity == "bs_balance"]
    assert [x.fiscal_year for x in results] == [2020, 2022]
    assert results[0].detail == "missing input: total_liabilities_and_equity (2020)"
    mixed = statement(2021, total_assets=500 * M) + [untagged("total_liabilities_and_equity", 2021)]
    mixed += [untagged("total_equity", 2021), untagged("minorities_bs", 2021)]
    [x] = [x for x in check_integrity(mixed, CHART, MAPPING)[1]
           if x.identity == "bs_liabilities_equity_no_minorities"]
    assert x.detail == ("missing input: equity_attrib (2021), total_liabilities (2021), "
                        "total_liabilities_and_equity (2021)")


def test_a_cash_roll_missing_the_previous_year_says_which_year():
    facts = statement(2021, cash_cf=114 * M, net_change_cash=14 * M)
    [r] = [r for r in check_integrity(facts, CHART, MAPPING)[1] if r.identity == "cf_cash_roll"]
    assert r.outcome == NOT_CHECKED and r.detail == "missing input: cash_cf (2020)"


# ---- the cash flow identities honour the mapping's FX convention ----------------------------


def test_the_cash_roll_adds_the_fx_effect_when_the_net_change_excludes_it():
    no_fx = replace(MAPPING, options={})  # net change = CFO + CFI + CFF only
    facts = (statement(2020, cash_cf=100 * M)
             + statement(2021, cash_cf=118 * M, net_change_cash=14 * M, cfo=30 * M, cfi=-10 * M,
                         cff=-6 * M, fx_effect=4 * M))
    results = check_integrity(facts, CHART, no_fx)[1]
    assert outcome(results, "cf_cash_roll") == PASS and outcome(results, "cf_net_change") == PASS
    # with the convention of the real mapping the same figures do not describe the same cash
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == FAIL


# ---- the carry-over pairs periods by date ---------------------------------------------------


def test_a_fiscal_year_change_is_not_checked_rather_than_failed():
    facts = (statement(2020, cash_cf=100 * M)
             + [fact("cash_cf", 2021, 150 * M, end="2021-12-31"),
                fact("net_change_cash", 2021, 50 * M, start="2021-01-01", end="2021-12-31")])
    marked, results = check_integrity(facts, CHART, MAPPING)
    [r] = [r for r in results if r.identity == "cf_cash_roll" and r.fiscal_year == 2021]
    assert r.outcome == NOT_CHECKED and "fiscal-year change" in r.detail
    assert all(f.status == Status.OFFICIAL for f in marked)


def test_the_previous_period_is_the_one_ending_the_day_before_this_one_starts():
    def roll(prior_end):
        facts = [fact("cash_cf", 2020, 100 * M, end=prior_end),
                 fact("cash_cf", 2021, 114 * M),
                 fact("net_change_cash", 2021, 14 * M, start="2020-10-01")]
        return outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll")

    day_before = date(2020, 9, 30)
    assert roll(day_before.isoformat()) == PASS
    assert roll((day_before - timedelta(days=7)).isoformat()) == PASS  # 52/53-week years
    assert roll((day_before + timedelta(days=7)).isoformat()) == PASS
    assert roll((day_before - timedelta(days=8)).isoformat()) == NOT_CHECKED
    assert roll((day_before + timedelta(days=8)).isoformat()) == NOT_CHECKED


def test_the_previous_period_is_found_even_when_the_year_labels_skip():
    facts = [fact("cash_cf", 2019, 100 * M, end="2020-09-30"),
             fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


def test_a_net_change_without_dates_cannot_be_paired():
    undated = Fact("sec:1", "net_change_cash", 2021, "2021-09-30", Source.SEC_XBRL,
                   Status.OFFICIAL, value=Decimal(14 * M), unit="USD")
    facts = statement(2020, cash_cf=100 * M) + [undated] + statement(2021, cash_cf=114 * M)
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == NOT_CHECKED


# ---- years no filing reports ---------------------------------------------------------------


def no_filing(line, year):
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, Status.MISSING,
                reason=NO_FILING_FOR_YEAR)


def test_a_year_no_filing_reports_is_skipped_once_instead_of_one_gap_per_identity():
    facts = BALANCED + [no_filing(line, 2019) for line in
                        ("total_assets", "total_liabilities", "total_equity", "revenue")]
    _, results = check_integrity(facts, CHART, MAPPING)
    [skipped] = [r for r in results if r.fiscal_year == 2019]
    assert (skipped.identity, skipped.outcome) == (SKIPPED_YEARS, SKIPPED)
    assert "2019" in skipped.detail
    assert not [r for r in results if r.outcome == NOT_CHECKED and r.fiscal_year == 2019]


def test_a_comparative_year_with_some_figures_is_checked_as_usual():
    facts = BALANCED + statement(2020, total_assets=500 * M) + [
        no_filing("total_liabilities_and_equity", 2020)]
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "bs_balance", 2020) == NOT_CHECKED
    assert not [r for r in results if r.identity == SKIPPED_YEARS]


# ---- other reported values of a line: parts and alternative measures ------------------------


def shadow(concept, value, why=LOWER_RANK):
    return {"concept": concept, "value": str(value), "document": "A", "why": why}


def mezzanine(value, *shadowed):
    return Fact("sec:1", "temporary_equity", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                value=Decimal(value), unit="USD", detail={"shadowed": list(shadowed)})


def balance_outcome(extra, liabilities=300):
    # assets 500 = liabilities + 150 equity + mezzanine; the mezzanine modelled is `extra`
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=liabilities * M, total_equity=150 * M)
    return outcome(check_integrity(sheet + [extra], CHART, MAPPING)[1], "bs_liabilities_equity")


def test_not_checked_only_when_some_other_part_would_close_the_gap():
    # gap of 20M: the modelled part is 30M of 50M
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 20 * M))) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 12 * M),
                                     shadow("us-gaap:B", 8 * M))) == NOT_CHECKED  # a sum of two
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 12 * M),
                                     shadow("us-gaap:B", 3 * M))) == FAIL  # 15M of 20M
    # a total chosen plus its components, the sheet off for another reason: the parts overshoot
    assert balance_outcome(mezzanine(50 * M, shadow("us-gaap:A", 30 * M),
                                     shadow("us-gaap:B", 20 * M)), liabilities=310) == FAIL
    # a part that is zero explains nothing
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 0))) == FAIL


def test_the_parts_are_counted_once_per_concept():
    twice = [shadow("us-gaap:A", 10 * M), shadow("us-gaap:A", 10 * M)]  # two documents, one part
    assert balance_outcome(mezzanine(30 * M, *twice)) == FAIL  # 10 + 10 would close 20


def test_too_many_parts_to_test_is_not_checked_and_at_the_cap_it_is_still_tested():
    def parts(n):
        return [shadow(f"us-gaap:P{i}", (i + 1) * 100 * M) for i in range(n)]

    assert balance_outcome(mezzanine(30 * M, *parts(12))) == FAIL
    facts = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_liabilities=300 * M, total_equity=150 * M)
    results = check_integrity(facts + [mezzanine(30 * M, *parts(13))], CHART, MAPPING)[1]
    [r] = [r for r in results if r.identity == "bs_liabilities_equity"]
    assert r.outcome == NOT_CHECKED and "too many parts to test" in r.detail


def test_other_values_of_a_line_that_takes_no_parts_never_hide_a_failure():
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_equity=150 * M)
    liabilities = Fact("sec:1", "total_liabilities", 2021, "2021-09-30", Source.SEC_XBRL,
                       Status.OFFICIAL, value=Decimal(310 * M), unit="USD",
                       detail={"shadowed": [shadow("us-gaap:X", 350 * M)]})  # would close it
    results = check_integrity(sheet + [liabilities], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_gross_profit_on_another_revenue_measure_is_not_checked_when_that_closes_it():
    # gross profit 300 is revenue 1000 - cost 700; the figure kept as revenue is the 950 measure
    def gross(*shadowed):
        revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                       period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                       detail={"shadowed": list(shadowed)})
        rest = statement(2021, gross_profit=300 * M, cost_of_sales=700 * M)
        return outcome(check_integrity([revenue] + rest, CHART, MAPPING)[1], "is_gross_profit")

    assert gross(shadow("us-gaap:Revenues", 1000 * M)) == NOT_CHECKED
    assert gross() == FAIL
    assert gross(shadow("us-gaap:Revenues", 1000 * M, OLDER_FILING)) == FAIL
    assert gross(shadow("us-gaap:Revenues", 900 * M)) == FAIL  # does not close it


# ---- end to end with the real normaliser ------------------------------------------------------

TOTAL = "TemporaryEquityCarryingAmountIncludingPortionAttributableToNoncontrollingInterests"
PARENT = "TemporaryEquityCarryingAmountAttributableToParent"
REDEEMABLE = "RedeemableNoncontrollingInterestEquityCarryingAmount"


def normalised_sheet(extra, liabilities=300):
    raw = [inst("Assets", 2021, 500 * M), inst("Liabilities", 2021, liabilities * M),
           inst("StockholdersEquityIncludingPortionAttributableToNoncontrollingInterest",
                2021, 150 * M),
           inst("StockholdersEquity", 2021, 140 * M), inst("MinorityInterest", 2021, 10 * M),
           inst("LiabilitiesAndStockholdersEquity", 2021, 500 * M),
           raw_flow("Revenues", 2021, 100 * M)]
    raw += [inst(concept, 2021, value * M) for concept, value in extra.items()]
    facts, results = check_integrity(run(raw).facts, CHART, MAPPING)
    return outcome(results, "bs_liabilities_equity"), facts


def test_a_mezzanine_in_two_parts_is_not_checked_with_the_names_the_normaliser_writes():
    result, facts = normalised_sheet({PARENT: 30, REDEEMABLE: 20})  # balances only with both
    assert result == NOT_CHECKED
    assert all(f.status != Status.OFFICIAL_INCONSISTENT for f in facts)


def test_a_sheet_that_is_off_for_another_reason_still_fails_with_the_real_normaliser():
    result, facts = normalised_sheet({TOTAL: 50, PARENT: 30, REDEEMABLE: 20}, liabilities=310)
    assert result == FAIL
    assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in facts)


def test_a_zero_alternative_measure_is_not_an_explanation():
    cost = Fact("sec:1", "cost_of_sales", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                period_start="2020-10-01", value=Decimal(700 * M), unit="USD",
                detail={"shadowed": [shadow("us-gaap:CostOfGoodsSold", 0)]})
    rest = statement(2021, gross_profit=950 * M, revenue=950 * M)
    assert outcome(check_integrity([cost] + rest, CHART, MAPPING)[1], "is_gross_profit") == FAIL


def test_the_nearest_previous_period_is_the_one_used():
    facts = [fact("cash_cf", 2020, 100 * M), fact("cash_cf", 2019, 999 * M, end="2020-09-26"),
             fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


# ---- fix round 2 ---------------------------------------------------------------------------


def test_another_value_of_a_line_that_takes_no_parts_does_not_close_a_gap_it_equals():
    sheet = statement(2021, total_assets=500 * M, total_liabilities_and_equity=500 * M,
                      total_equity=150 * M)
    liabilities = Fact("sec:1", "total_liabilities", 2021, "2021-09-30", Source.SEC_XBRL,
                       Status.OFFICIAL, value=Decimal(310 * M), unit="USD",
                       detail={"shadowed": [shadow("us-gaap:X", 40 * M)]})  # the gap is 40M
    results = check_integrity(sheet + [liabilities], CHART, MAPPING)[1]
    assert outcome(results, "bs_liabilities_equity") == FAIL


def test_twelve_other_values_are_tested_and_a_proper_subset_or_a_near_sum_closes_the_gap():
    twelve = [shadow(f"us-gaap:P{i}", (i + 2) * 100 * M) for i in range(11)]
    assert balance_outcome(mezzanine(30 * M, *twelve, shadow("us-gaap:Z", 20 * M))) == NOT_CHECKED
    # a proper subset closes it (the full set, 120M, does not)
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 20 * M),
                                     shadow("us-gaap:B", 100 * M))) == NOT_CHECKED
    # within the rounding tolerance, not only exactly (gap 20M, part 22M)
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 22 * M))) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 40 * M))) == FAIL


def test_a_part_adds_its_own_rounding_unit_to_the_tolerance():
    # gap 124M against a part of 120M (unit 1M): 4M is over the 3.1M of the sheet itself and
    # under the 4.1M with the part's unit
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 120 * M)),
                           liabilities=196) == NOT_CHECKED
    assert balance_outcome(mezzanine(30 * M, shadow("us-gaap:A", 120 * M)),
                           liabilities=195) == FAIL


def test_another_measure_never_lowers_the_tolerance():
    # revenue 950M replaced by 1000.5M (a finer unit): the residual 2.5M is within the 3M of the
    # figures kept, though over 3M - 0.9M
    revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                   period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                   detail={"shadowed": [shadow("us-gaap:Revenues", Decimal("1000500000"))]})
    rest = statement(2021, gross_profit=303 * M, cost_of_sales=700 * M)
    assert outcome(check_integrity([revenue] + rest, CHART, MAPPING)[1],
                   "is_gross_profit") == NOT_CHECKED


def test_the_previous_period_does_not_depend_on_the_order_of_the_facts():
    near, far = fact("cash_cf", 2020, 100 * M), fact("cash_cf", 2019, 999 * M, end="2020-09-26")
    rest = [fact("cash_cf", 2021, 114 * M), fact("net_change_cash", 2021, 14 * M)]
    for facts in ([near, far, *rest], [far, near, *rest]):
        assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS
    # two at the same distance: the earlier period end wins, in either order
    early, late = (fact("cash_cf", 2019, 100 * M, end="2020-09-27"),
                   fact("cash_cf", 2018, 200 * M, end="2020-10-03"))
    for facts in ([early, late, *rest], [late, early, *rest]):
        assert outcome(check_integrity(facts, CHART, MAPPING)[1], "cf_cash_roll") == PASS


def test_a_year_of_untagged_figures_is_checked_not_skipped_as_if_no_filing_reported_it():
    facts = BALANCED + [untagged(line, 2019) for line in ("total_assets", "total_liabilities")]
    _, results = check_integrity(facts, CHART, MAPPING)
    assert outcome(results, "bs_balance", 2019) == NOT_CHECKED
    assert not [r for r in results if r.identity == SKIPPED_YEARS]


def test_too_many_parts_names_only_the_lines_that_overflowed():
    def message():
        revenue = Fact("sec:1", "revenue", 2021, "2021-09-30", Source.SEC_XBRL, Status.OFFICIAL,
                       period_start="2020-10-01", value=Decimal(950 * M), unit="USD",
                       detail={"shadowed": [shadow(f"us-gaap:R{i}", (i + 2) * 1000 * M)
                                            for i in range(13)]})
        rest = statement(2021, gross_profit=303 * M, cost_of_sales=700 * M)
        return next(r for r in check_integrity([revenue] + rest, CHART, MAPPING)[1]
                    if r.identity == "is_gross_profit")

    r = message()
    assert r.outcome == NOT_CHECKED and "too many parts to test" in r.detail
    assert "revenue" in r.detail and "cost_of_sales" not in r.detail


def test_rechecking_corrected_inputs_drops_the_mark_a_previous_run_left():
    bad = statement(2021, total_assets=500 * M, total_liabilities_and_equity=480 * M)
    marked, _ = check_integrity(bad, CHART, MAPPING)
    assert {f.status for f in marked} == {Status.OFFICIAL_INCONSISTENT}
    fixed = [replace(f, value=Decimal(480 * M)) if f.line_item == "total_assets" else f
             for f in marked]  # the inputs are corrected; the statuses are still the old marks
    again, results = check_integrity(fixed, CHART, MAPPING)
    assert outcome(results, "bs_balance") == PASS
    assert {f.status for f in again} == {Status.OFFICIAL}
    assert all("failed_identities" not in f.detail for f in again)


def walmart_cash(*, disposal=1_848):
    """Walmart in USD millions: 9,515 + 10,121 less 1,848 reclassified to held for sale = 17,788,
    then 17,788 - 4,802 + 1,848 back = 14,834. The 1,848 is outside the total it tags as closing."""
    facts = (statement(2020, cash_cf=9_515 * M)
             + statement(2021, cash_cf=17_788 * M, net_change_cash=10_121 * M)
             + statement(2022, cash_cf=14_834 * M, net_change_cash=-4_802 * M)
             + [untagged("cash_disposal_group", 2020), untagged("cash_disposal_group", 2022)])
    if disposal is not None:
        facts += statement(2021, cash_disposal_group=disposal * M)
    else:
        facts += [untagged("cash_disposal_group", 2021)]
    return facts


def test_cash_that_sat_in_a_disposal_group_closes_the_roll_on_the_side_where_it_is():
    marked, results = check_integrity(walmart_cash(), CHART, MAPPING)
    assert outcome(results, "cf_cash_roll", 2021) == PASS
    assert outcome(results, "cf_cash_roll", 2022) == PASS  # the group is in the opening balance
    assert {f.status for f in marked if f.value is not None} == {Status.OFFICIAL}


def test_without_that_cash_both_years_fail_and_a_wrong_amount_fails_too():
    for facts in (walmart_cash(disposal=None), walmart_cash(disposal=1_000)):
        marked, results = check_integrity(facts, CHART, MAPPING)
        assert outcome(results, "cf_cash_roll", 2021) == FAIL
        assert outcome(results, "cf_cash_roll", 2022) == FAIL
        assert {f.status for f in marked if f.fiscal_year == 2022 and f.value is not None} == {
            Status.OFFICIAL_INCONSISTENT}


def test_a_filer_that_tags_no_total_of_liabilities_and_equity_is_checked_on_the_parts():
    # Diageo tags assets, liabilities and equity but not their total: assets = liabilities + equity
    # is the same identity on tagged figures only.
    def parts(equity):
        return (statement(2021, total_assets=500 * M, total_liabilities=300 * M, total_equity=equity)
                + [untagged("total_liabilities_and_equity", 2021)])
    _, results = check_integrity(parts(200 * M), CHART, MAPPING)
    [r] = [r for r in results if r.identity == "bs_balance"]
    assert r.outcome == PASS and "total assets = total liabilities" in r.detail
    marked, results = check_integrity(parts(210 * M), CHART, MAPPING)
    assert outcome(results, "bs_balance") == FAIL
    assert all(f.status == Status.OFFICIAL_INCONSISTENT for f in marked if f.value is not None)


def test_the_parts_check_needs_both_parts_and_never_stands_in_for_an_unusable_total():
    no_equity = statement(2021, total_assets=500 * M, total_liabilities=300 * M) + [
        untagged("total_liabilities_and_equity", 2021), untagged("total_equity", 2021)]
    assert outcome(check_integrity(no_equity, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED
    conflicted = statement(2021, total_assets=500 * M, total_liabilities=300 * M,
                           total_equity=200 * M) + [
        Fact("sec:1", "total_liabilities_and_equity", 2021, "2021-09-30", Source.SEC_XBRL,
             Status.CONFLICT, reason="conflict:concepts")]
    assert outcome(check_integrity(conflicted, CHART, MAPPING)[1], "bs_balance") == NOT_CHECKED


def _gp(**kw):
    return outcome(_bridge_case(**kw)[1], "is_gross_profit")


def _bridge_case(excise=7_719 * M, *, extra=(), unit="USD", document="A2021", mapping=MAPPING,
                 subtotal="auto", extra_mapped=()):
    """Diageo's income statement: Sales - Excise duties = Net sales, - Cost of sales = Gross profit,
    with revenue the tagged Sales. The excise duties and the net sales are extension facts of the
    same report (``subtotal``: the net sales, by default Sales - excise; None leaves it out)."""
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=27_964 * M, cost_of_sales=8_072 * M,
                                gross_profit=12_173 * M)]
    if subtotal == "auto":
        subtotal = 27_964 * M - excise
    others = [raw_flow("ExciseDuties", 2021, excise, prefix="deo", unit=unit, accn=document), *extra]
    if subtotal is not None:
        others.append(raw_flow("NetSales", 2021, subtotal, prefix="deo", unit=unit, accn=document))
    return check_integrity(facts, CHART, mapping, report_facts=others, extra_mapped=extra_mapped)


def test_a_gross_profit_bridged_by_one_other_fact_of_the_report_passes_and_names_it():
    marked, results = _bridge_case()
    [r] = [r for r in results if r.identity == "is_gross_profit"]
    assert r.outcome == PASS and "deo:ExciseDuties" in r.detail and "deo:NetSales" in r.detail
    assert all(f.status == Status.OFFICIAL for f in marked)


def test_a_gap_that_matches_no_fact_of_the_report_still_fails():
    marked, results = _bridge_case(excise=7_000 * M)
    assert outcome(results, "is_gross_profit") == FAIL
    assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in marked)


def test_a_gap_that_matches_two_different_facts_is_ambiguous_and_fails():
    twin = raw_flow("OtherDuties", 2021, 7_719 * M, prefix="deo", accn="A2021")
    assert outcome(_bridge_case(extra=[twin])[1], "is_gross_profit") == FAIL


def test_the_same_fact_repeated_is_not_ambiguous():
    again = raw_flow("ExciseDuties", 2021, 7_719 * M, prefix="deo", accn="A2021")
    assert outcome(_bridge_case(extra=[again])[1], "is_gross_profit") == PASS


def test_a_fact_of_another_period_unit_or_report_bridges_nothing():
    other_year = raw_flow("ExciseDuties", 2020, 7_719 * M, prefix="deo", accn="A2021")
    half_year = raw_flow("HalfYearDuties", 2021, 7_719 * M, prefix="deo", accn="A2021", start="2021-04-01")
    assert _gp(excise=1, extra=[half_year], subtotal=20_245 * M) == FAIL
    nine_months = raw_flow("NineMonthDuties", 2021, 7_719 * M, prefix="deo", accn="A2021", end="2021-06-30")
    assert _gp(excise=1, extra=[nine_months], subtotal=20_245 * M) == FAIL
    assert outcome(_bridge_case(unit="GBP")[1], "is_gross_profit") == FAIL
    assert outcome(_bridge_case(document="A2020")[1], "is_gross_profit") == FAIL
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=27_964 * M, cost_of_sales=8_072 * M,
                                gross_profit=12_173 * M)]
    assert outcome(check_integrity(facts, CHART, MAPPING, report_facts=[other_year])[1],
                   "is_gross_profit") == FAIL


def test_a_fact_of_a_standard_taxonomy_never_bridges_the_gap():
    # a coincidence with an unrelated standard element (here 7,719M of an impairment) excuses nothing
    unrelated = raw_flow("ImpairmentOfIntangibleAssetsExcludingGoodwill", 2021, 7_719 * M, accn="A2021")
    assert _gp(excise=1, extra=[unrelated], subtotal=20_245 * M) == FAIL
    ifrs = raw_flow("OtherExpenseByNature", 2021, 7_719 * M, taxonomy="ifrs-full", accn="A2021")
    assert _gp(excise=1, extra=[ifrs], subtotal=20_245 * M) == FAIL


def test_an_extension_fact_the_mapping_reads_for_a_line_never_bridges_the_gap():
    lines = {**MAPPING.candidates, "sga": (*MAPPING.for_line("sga"), Candidate("deo:ExciseDuties"))}
    mapped = replace(MAPPING, candidates=lines)
    assert outcome(_bridge_case(mapping=mapped)[1], "is_gross_profit") == FAIL
    assert outcome(_bridge_case()[1], "is_gross_profit") == PASS  # unmapped: it bridges


def test_the_bridge_tolerates_the_rounding_of_the_figures_and_no_more():
    # revenue, cost and gross profit are whole millions: three units of slack, never a unit more
    assert outcome(_bridge_case(excise=7_719 * M + 3 * M)[1], "is_gross_profit") == PASS
    assert outcome(_bridge_case(excise=7_719 * M - 3 * M)[1], "is_gross_profit") == PASS
    assert outcome(_bridge_case(excise=7_719 * M + 3 * M + 1)[1], "is_gross_profit") == FAIL


def test_the_bridge_has_the_sign_of_the_gap():
    assert outcome(_bridge_case(excise=-7_719 * M)[1], "is_gross_profit") == FAIL


def test_a_figure_of_the_identity_itself_never_bridges_it():
    # the cost of sales (30M, concept deo:Cost) equals the gap of 30M, and deo:Net is revenue less it
    facts = [replace(f, document="A2021", concept="deo:Cost" if f.line_item == "cost_of_sales" else None)
             for f in statement(2021, revenue=100 * M, cost_of_sales=30 * M, gross_profit=40 * M)]
    same = raw_flow("Cost", 2021, 30 * M, prefix="deo", accn="A2021")
    printed = raw_flow("Net", 2021, 70 * M, prefix="deo", accn="A2021")
    assert outcome(check_integrity(facts, CHART, MAPPING, report_facts=[same, printed])[1],
                   "is_gross_profit") == FAIL


def test_the_parts_check_adds_a_tagged_temporary_equity():
    def parts(temporary):
        return (statement(2021, total_assets=500 * M, total_liabilities=300 * M, total_equity=180 * M,
                          temporary_equity=temporary)
                + [untagged("total_liabilities_and_equity", 2021)])
    assert outcome(check_integrity(parts(20 * M), CHART, MAPPING)[1], "bs_balance") == PASS
    assert outcome(check_integrity(parts(5 * M), CHART, MAPPING)[1], "bs_balance") == FAIL


def test_the_parts_check_fails_a_gap_of_one_unit_on_unrounded_figures():
    facts = (statement(2021, total_assets=500_123_457, total_liabilities=300_000_001,
                       total_equity=201_123_457)
             + [untagged("total_liabilities_and_equity", 2021)])
    assert outcome(check_integrity(facts, CHART, MAPPING)[1], "bs_balance") == FAIL


def test_a_parts_check_that_cannot_run_names_the_real_cause_besides_the_missing_total():
    other = Fact("sec:1", "total_liabilities", 2021, "2021-09-30", Source.SEC_XBRL, Status.MISSING,
                 reason="other_currency:GBP")
    facts = (statement(2021, total_assets=500 * M, total_equity=200 * M)
             + [other, untagged("total_liabilities_and_equity", 2021)])
    [r] = [r for r in check_integrity(facts, CHART, MAPPING)[1] if r.identity == "bs_balance"]
    assert r.outcome == NOT_CHECKED
    assert "total_liabilities_and_equity" in r.detail and "other_currency:GBP" in r.detail


def test_a_gap_matching_one_fact_without_a_printed_subtotal_is_a_coincidence_and_fails():
    marked, results = _bridge_case(subtotal=None)
    assert outcome(results, "is_gross_profit") == FAIL
    assert any(f.status == Status.OFFICIAL_INCONSISTENT for f in marked)


def test_a_subtotal_that_is_not_revenue_less_the_bridge_does_not_corroborate_it():
    assert outcome(_bridge_case(subtotal=20_000 * M)[1], "is_gross_profit") == FAIL
    assert outcome(_bridge_case(subtotal=20_245 * M + 3 * M)[1], "is_gross_profit") == PASS  # rounding
    assert outcome(_bridge_case(subtotal=20_245 * M + 3 * M + 1)[1], "is_gross_profit") == FAIL


def test_two_candidate_subtotals_are_ambiguous_and_fail():
    twin = raw_flow("NetSalesRestated", 2021, 20_245 * M, prefix="deo", accn="A2021")
    assert outcome(_bridge_case(extra=[twin])[1], "is_gross_profit") == FAIL


def test_a_standard_or_mapped_fact_is_no_subtotal():
    standard = raw_flow("Revenues", 2021, 20_245 * M, accn="A2021")
    assert outcome(_bridge_case(subtotal=None, extra=[standard])[1], "is_gross_profit") == FAIL
    lines = {**MAPPING.candidates, "sga": (*MAPPING.for_line("sga"), Candidate("deo:NetSales"))}
    assert outcome(_bridge_case(mapping=replace(MAPPING, candidates=lines))[1],
                   "is_gross_profit") == FAIL


def test_two_facts_equal_to_the_gap_are_two_bridges_even_when_one_is_the_subtotal_of_the_other():
    # X = 7,719 and nothing else but a fact of 7,719: both are bridges, so it is ambiguous
    assert _gp(subtotal=7_719 * M) == FAIL


def test_two_bridges_of_which_only_one_has_a_subtotal_are_still_ambiguous():
    # both are within the rounding of the gap (7,719M +- 3M), but only the first has a subtotal
    other = raw_flow("OtherDuties", 2021, 7_722 * M, prefix="deo", accn="A2021")
    assert outcome(_bridge_case(excise=7_716 * M, extra=[other])[1], "is_gross_profit") == FAIL


def test_the_bridge_is_never_its_own_subtotal():
    # revenue 28M, cost of sales 8M, gross profit 6M: the gap is 14M, half the revenue, so one fact of
    # 14M would be both the bridge and "revenue less the bridge"
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=28 * M, cost_of_sales=8 * M, gross_profit=6 * M)]
    half = raw_flow("Half", 2021, 14 * M, prefix="deo", accn="A2021")
    assert outcome(check_integrity(facts, CHART, MAPPING, report_facts=[half])[1],
                   "is_gross_profit") == FAIL


def test_a_bridge_near_zero_is_corroborated_by_nothing():
    # gap 4M (tolerance 3M): a 1.5M restructuring fact and an extension fact repeating the revenue
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=1000 * M, cost_of_sales=600 * M, gross_profit=396 * M)]
    small = raw_flow("RestructuringCosts", 2021, 1_500_000, prefix="deo", accn="A2021")
    turnover = raw_flow("Turnover", 2021, 1000 * M, prefix="deo", accn="A2021")
    assert outcome(check_integrity(facts, CHART, MAPPING, report_facts=[small, turnover])[1],
                   "is_gross_profit") == FAIL


def test_a_bridge_as_large_as_the_revenue_is_corroborated_by_a_nil_fact():
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=100 * M, cost_of_sales=0, gross_profit=0)]
    whole = raw_flow("Turnover", 2021, 100 * M, prefix="deo", accn="A2021")
    nil = raw_flow("NilItem", 2021, 0, prefix="deo", accn="A2021")
    assert outcome(check_integrity(facts, CHART, MAPPING, report_facts=[whole, nil])[1],
                   "is_gross_profit") == FAIL


def test_an_extension_concept_an_override_maps_to_a_line_never_bridges_the_gap():
    kw = dict(extra_mapped=["deo:ExciseDuties"])
    assert outcome(_bridge_case(**kw)[1], "is_gross_profit") == FAIL


def _thin_gap(bridge, subtotal):
    """Revenue 1000M, cost of sales 600M, gross profit 397M - 1: a gap of 2,999,999 over a tolerance of
    2,000,001, with a bridge and a subtotal that close it as the rule asks, but for the thin ends."""
    facts = [replace(f, document="A2021")
             for f in statement(2021, revenue=1000 * M, cost_of_sales=600 * M,
                                gross_profit=397 * M - 1)]
    others = [raw_flow("Bridge", 2021, bridge, prefix="deo", accn="A2021"),
              raw_flow("Subtotal", 2021, subtotal, prefix="deo", accn="A2021")]
    return outcome(check_integrity(facts, CHART, MAPPING, report_facts=others)[1], "is_gross_profit")


def test_each_thin_end_of_the_corroboration_is_refused_on_its_own():
    # a normal pair: the bridge and the subtotal well away from 0 and from the revenue
    assert _thin_gap(2_999_999, 997 * M + 1) == PASS
    assert _thin_gap(1_500_000, 996_500_000) == FAIL  # the bridge is within the rounding of nothing
    assert _thin_gap(2_900_000, 999 * M) == FAIL  # the subtotal is within the rounding of the revenue


# ---- a PDF figure is a term of the identities, never marked inconsistent (Plan 6, Task 12) ---------------


def pdf_statement(status, **lines):
    return [replace(fact(line, 2021, v), source=Source.PDF, status=status, unit="USD", concept=None)
            for line, v in lines.items()]


def test_the_identities_run_on_figures_of_any_pdf_status():
    for status in (Status.PDF_CHECKED, Status.PDF_CHECKED_PARTIAL, Status.PDF_SINGLE):
        facts = pdf_statement(status, total_assets=500 * M, total_liabilities_and_equity=500 * M)
        _, results = check_integrity(facts, CHART, MAPPING)
        assert outcome(results, "bs_balance") == PASS, status
        off = pdf_statement(status, total_assets=500 * M, total_liabilities_and_equity=450 * M)
        _, results = check_integrity(off, CHART, MAPPING)
        assert outcome(results, "bs_balance") == FAIL, status


def test_a_failed_identity_marks_an_official_figure_and_sends_a_pdf_figure_to_quarantine():
    facts = pdf_statement(Status.PDF_CHECKED_PARTIAL, total_assets=500 * M,
                          total_liabilities_and_equity=450 * M)
    marked, _ = check_integrity(facts, CHART, MAPPING)
    assert {f.status for f in marked} == {Status.UNVERIFIED}  # no longer vouched for
    assert all(f.value is None and f.reason == "pdf_check_failed:identity" for f in marked)
    assert all(f.detail["check_failed"] == "identity" and f.detail["failed_identities"] == ["bs_balance"]
               and f.detail["value_before"] for f in marked)
    official = statement(2021, total_assets=500 * M, total_liabilities_and_equity=450 * M)
    marked, _ = check_integrity(official, CHART, MAPPING)
    assert {f.status for f in marked} == {Status.OFFICIAL_INCONSISTENT}


def test_only_the_pdf_figures_of_the_failing_statement_are_quarantined():
    failing = pdf_statement(Status.PDF_SINGLE, total_assets=500 * M, total_liabilities_and_equity=450 * M)
    other = [replace(fact("revenue", 2021, 100 * M), source=Source.PDF, status=Status.PDF_CHECKED,
                     unit="USD", concept=None)]
    marked, _ = check_integrity([*failing, *other], CHART, MAPPING)
    assert {f.line_item: f.status for f in marked} == {
        "total_assets": Status.UNVERIFIED, "total_liabilities_and_equity": Status.UNVERIFIED,
        "revenue": Status.PDF_CHECKED}


def test_a_net_change_printed_before_an_unread_fx_effect_is_not_a_term_of_the_cash_identity():
    def cash(net_change, **detail):
        rows = (("cfo", 70), ("cfi", -30), ("cff", 40), ("fx_effect", 0))
        facts = [replace(fact(line, 2021, v * M), source=Source.PDF, status=Status.PDF_CHECKED_PARTIAL,
                         unit="USD", concept=None) for line, v in rows]
        net = fact("net_change_cash", 2021, net_change * M)
        return [*facts, replace(net, source=Source.PDF, status=Status.PDF_CHECKED_PARTIAL, unit="USD",
                                concept=None, detail=detail)]
    plain = check_integrity(cash(100), CHART, MAPPING)
    assert outcome(plain[1], "cf_net_change") == FAIL  # 70 - 30 + 40 = 80 against a printed 100
    assert {f.status for f in plain[0]} == {Status.UNVERIFIED}  # and the statement's PDF figures go
    skipped, results = check_integrity(cash(100, not_converted="no_fx_effect"), CHART, MAPPING)
    assert outcome(results, "cf_net_change") == NOT_CHECKED  # left out, never failed for what it is not
    assert {f.status for f in skipped} == {Status.PDF_CHECKED_PARTIAL}  # and no figure is quarantined
