from decimal import Decimal

from valor.chart import load_us_gaap
from valor.integrity import FAIL, NOT_CHECKED, PASS, check_integrity
from valor.model import Fact, Source, Status
from valor.select import LOWER_RANK, OLDER_FILING, OVERRIDDEN

CHART, MAPPING = load_us_gaap()


def fact(line, year, value, status=Status.OFFICIAL):
    kw = dict(value=Decimal(value), unit="USD") if status == Status.OFFICIAL else dict(
        reason="not_tagged")
    return Fact("sec:1", line, year, f"{year}-09-30", Source.SEC_XBRL, status, **kw)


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
