"""Golden tests on Walmart (frozen SEC data, tools/capture_golden.py WMT).

A retailer with minorities, a 3-for-1 split, a year of cash held for sale, and no total-liabilities
nor gross-profit row. The expected figures (tests/golden_tables.py) are the ones the 10-K prints,
re-read in the filing by tools/verify_golden_sources.py. The three things this company's real data
forced the engine to learn have a test each: the cash roll, the amortisation and the gross profit.
"""

from decimal import Decimal

from golden_support import (
    assert_identities_passed,
    assert_table,
    fetch_and_read,
    gaps_of,
    golden_cache,
    run_offline,
    stored_company,
    stored_facts,
)
from golden_tables import (
    WALMART,
    WALMART_CASH,
    WALMART_DEBT,
    WALMART_EPS,
    WALMART_EPS_PRINTED,
    WALMART_LEASES,
    WALMART_RECLASS,
)

from valor.model import Flag

CIK = "sec:0000104169"
M = 10**6
YEARS = range(2019, 2024)


def read(capsys, tmp_path):
    return fetch_and_read(capsys, tmp_path, golden_cache("WMT"), "WMT")


def table(name: str, year: int) -> Decimal:
    return Decimal({**WALMART, **WALMART_DEBT, **WALMART_CASH}[name][year])


def test_walmart_five_years_match_the_filings(capsys, tmp_path):
    report, _, lines = read(capsys, tmp_path)
    assert_table(lines, WALMART)
    assert_table(lines, WALMART_DEBT)
    assert_table(lines, WALMART_CASH)
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    conflicts = [(line, y) for line, by_year in lines.items() for y, cell in by_year.items()
                 if cell["status"] == "conflict"]
    assert conflicts == [("lease_current", "2019"), ("lease_noncurrent", "2019")]  # the real one


def test_the_2019_lease_conflict_is_real_and_an_override_resolves_it(capsys, tmp_path):
    read(capsys, tmp_path)
    disputed = {(r["line_item"], r["fiscal_year"]): r for r in
                gaps_of(capsys, tmp_path, "WMT")["unavailable_or_disputed"]
                if r["status"] == "conflict"}
    assert set(disputed) == {("lease_current", 2019), ("lease_noncurrent", 2019)}
    found = {a["concept"]: a["value"] for a in disputed[("lease_current", 2019)]["detail"]["alternatives"]}
    assert found == {"us-gaap:FinanceLeaseLiabilityCurrent": "0",
                     "us-gaap:CapitalLeaseObligationsCurrent": "729000000"}
    why = ("the 2020 10-K prints the 2019 column as capital lease and financing obligations "
           "(729; 6,683) and a dash on the finance lease rows: the dash is the new tag's zero")
    for concept, line in (("us-gaap:CapitalLeaseObligationsCurrent", "lease_current"),
                          ("us-gaap:CapitalLeaseObligationsNoncurrent", "lease_noncurrent")):
        run_offline(capsys, tmp_path, "override", "WMT", concept, line, "--from", "2018-02-01",
                    "--to", "2019-01-31", "--reason", why)
    run_offline(capsys, tmp_path, "fetch", "WMT", "--years", "12")
    accounts = run_offline(capsys, tmp_path, "accounts", "WMT", "--years", "12")
    lines = {line["line_item"]: line["values"] for line in accounts["lines"]}
    assert_table(lines, WALMART_LEASES)
    cell = lines["lease_current"]["2019"]
    assert cell["mark"] == "✓J" and "judgement" in cell["flags"]
    effects = [(o["effect"], o["figures"]) for o in gaps_of(capsys, tmp_path, "WMT")["overrides"]]
    assert effects == [("applied", 1), ("applied", 1)]


def test_the_cash_roll_closes_in_2021_and_2022_because_the_cash_held_for_sale_is_counted(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    gaps = gaps_of(capsys, tmp_path, "WMT")
    assert gaps["official_inconsistent"] == []
    assert_identities_passed(gaps, {"cf_cash_roll": range(2018, 2027),
                                    "cf_net_change": range(2017, 2027),
                                    "bs_balance": range(2017, 2027)})
    # by hand, from the rows the statement prints: this is the cause the engine now accounts for
    reclass = {y: Decimal(v) for y, v in WALMART_RECLASS["cash_reclassified_held_for_sale"].items()}
    assert (table("cash_cf", 2020) + table("net_change_cash", 2021) + reclass[2021]
            == table("cash_cf", 2021))  # 9,515 + 10,121 - 1,848
    assert (table("cash_cf", 2021) + table("net_change_cash", 2022) + reclass[2022]
            == table("cash_cf", 2022))  # 17,788 - 4,802 + 1,848
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    group = facts[("cash_disposal_group", 2021)]
    assert group.value == 1_848 * M and Flag.JUDGEMENT in group.flags
    assert group.concept.endswith("IncludingDisposalGroupAndDiscontinuedOperations")
    assert lines["cash_cf"]["2021"]["mark"] == "✓" and lines["cfo"]["2022"]["mark"] == "✓"


def test_the_parent_share_and_the_consolidated_profit_are_apart_and_add_up(capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year in YEARS:
        profit, parent = facts[("net_profit", year)], facts[("net_profit_attrib", year)]
        minorities = facts[("minorities_pl", year)]
        assert profit.concept == "us-gaap:ProfitLoss" and "derived" not in profit.detail
        assert profit.value - parent.value == minorities.value
        # NetIncomeLoss is the parent share: the gate keeps it from standing in for the total
        assert any(s["concept"] == "us-gaap:NetIncomeLoss" for s in profit.detail["shadowed"])


def test_what_walmart_does_not_print_is_derived_from_what_it_prints_and_says_so(capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year in YEARS:
        temporary = table("temporary_equity", year) if year == 2023 else Decimal(0)
        liabilities = facts[("total_liabilities", year)]
        assert liabilities.value == (table("total_assets", year) - table("total_equity", year)
                                     - temporary) * M
        assert "identity" in liabilities.detail["derived"]
        debt = facts[("st_debt", year)]
        assert debt.value == (table("st_borrowings_total", year) + table("lt_debt_current", year)) * M
        gross = facts[("gross_profit", year)]
        assert gross.value == (table("revenue", year) - table("cost_of_sales", year)) * M
        assert gross.detail["components"] == {"revenue": str(table("revenue", year) * M),
                                              "cost_of_sales": str(table("cost_of_sales", year) * M)}
    # one row per year: the derived figure replaced the untagged gap instead of sitting beside it
    rows = [f for f in stored_facts(tmp_path, CIK) if f.line_item == "gross_profit"]
    assert len(rows) == len({f.fiscal_year for f in rows})
    gaps = gaps_of(capsys, tmp_path, "WMT")
    assert 2022 not in gaps["not_tagged_by_line"].get("gross_profit", [])


def test_the_amortisation_and_the_share_based_expense_walmart_needs_are_judgements(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    assert facts[("da_total", 2022)].concept == "us-gaap:DepreciationAmortizationAndAccretionNet"
    assert lines["da_total"]["2022"]["mark"] == "✓J" and lines["sbc"]["2022"]["mark"] == "✓J"
    assert facts[("sbc", 2022)].value == 1_163 * M
    assert facts[("sbc", 2022)].concept == "us-gaap:AllocatedShareBasedCompensationExpense"
    # without them the maintenance capex, and the FCF built on it, would be missing from 2020 on
    assert lines["cfo"]["2022"]["value"] is not None
    # pinned against the frozen filings: the 2022 expense is the note of the newest 10-K that prints
    # that year (FY2024, accession -24-000056; the FY2022 and FY2023 ones print the same 1,163),
    # and the 2019 amortisation is the J concept of the FY2021 10-K, the newest to print that column
    # (the plain concept is only in the older FY2019 one), with the same 10,678 either way
    assert facts[("sbc", 2022)].document == "0000104169-24-000056"
    assert facts[("da_total", 2019)].value == 10_678 * M
    assert facts[("da_total", 2019)].concept == "us-gaap:DepreciationAmortizationAndAccretionNet"
    assert facts[("da_total", 2019)].document == "0000104169-21-000033"
    assert lines["da_total"]["2019"]["mark"] == "✓J"


def test_the_only_judgement_of_an_earlier_task_that_walmart_meets_is_pinned(capsys, tmp_path):
    """Until 2019 Walmart tags the pre-tax profit only as the figure before the equity-method
    result (Task 15's judgement concept); from 2020 the plain concept, with no mark."""
    _, _, lines = read(capsys, tmp_path)
    for year in ("2018", "2019"):
        assert lines["pretax_profit"][year]["mark"] == "✓J", year
    assert "J" not in lines["pretax_profit"]["2020"]["mark"]


def test_walmart_per_share_figures_are_on_the_basis_of_the_latest_report_after_the_split(
        capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    assert_table(lines, {"eps_diluted": WALMART_EPS}, millions=False)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year, printed in WALMART_EPS_PRINTED.items():
        eps = facts[("eps_diluted", year)]
        assert eps.value == Decimal(printed) / 3  # 5.19 -> 1.73; 2.26 -> 0.7533...
        assert eps.detail["split_adjustment"]["factor"] == "3"
        assert Decimal(eps.detail["split_adjustment"]["from_value"]) == Decimal(printed)
        assert Flag.RESTATED not in eps.flags  # a split is not a correction


def test_the_asc_842_year_is_the_first_nonzero_lease_tag_not_the_zero_comparative(capsys, tmp_path):
    """Walmart adopted ASC 842 on 1 February 2019 (fiscal 2020, balance of 31 January 2020). The
    FY2020 10-K also tags a zero lease liability at 31 January 2019, the comparative; the event
    is the first non-zero balance, and the ROCE break mark sits on 2020 with it."""
    read(capsys, tmp_path)
    [event] = stored_company(tmp_path, "WMT").detail["basis_events"]
    assert event["id"] == "asc842" and event["first_fiscal_year"] == 2020
    assert event["period_end"] == "2020-01-31"
    out = run_offline(capsys, tmp_path, "metrics", "WMT", "--years", "12")
    roce = out["series"]["returns"]["roce"]
    assert {y: c["mark"] for y, c in roce.items() if "M" in c["mark"]} == {"2020": "✓M"}
    average = out["averages"]["roce"]["full"]
    assert average["mark"] == "✓M" and average["notes"] == ["basis_break:asc842@2020"]


def test_walmart_capital_leases_without_a_tagged_principal_make_the_simple_fcf_a_judgement(capsys, tmp_path):
    read(capsys, tmp_path)
    out = run_offline(capsys, tmp_path, "metrics", "WMT", "--years", "12")
    simple = out["series"]["cash"]["fcf_simple"]
    for year in ("2017", "2018", "2019"):  # capital leases of 6,568 M, 7,447 M and (2019, a conflict
        # whose capital lease alternative is 729 M + 6,683 M) no principal tagged
        assert simple[year]["mark"].startswith("✓J") and "lease_principal_not_tagged" in simple[year]["notes"]
    for year in range(2020, 2027):  # the principal is tagged from the 2020 report on
        assert simple[str(year)]["mark"] == "✓", year
