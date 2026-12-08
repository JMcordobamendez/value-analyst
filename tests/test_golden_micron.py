"""Golden tests on Micron (frozen SEC data, tools/capture_golden.py MU): the cyclical.

Memory-chip revenue halves in fiscal 2023 and the year closes with a loss, so margins, returns,
free cash flow and growth all take their negative and not-meaningful branches. The expected
figures (tests/golden_tables.py) are the 10-K's, re-read in the filing by
tools/verify_golden_sources.py; every metric below is recomputed by hand from them.
"""

from datetime import UTC, datetime
from decimal import Decimal

from golden_support import (
    assert_table,
    fetch_and_read,
    gaps_of,
    golden_cache,
    run_offline,
    stored_company,
    stored_facts,
)
from golden_tables import (
    MICRON,
    MICRON_BELOW_EBIT,
    MICRON_DEPRECIATION,
    MICRON_DEPRECIATION_LATE,
    MICRON_EPS,
    MICRON_LATE,
    MICRON_LEASE_PRINCIPAL,
)

CIK = "sec:0000723125"
M = 10**6
D = Decimal
EPSILON = D("1e-12")


def read(capsys, tmp_path):
    return fetch_and_read(capsys, tmp_path, golden_cache("MU"), "MU")


def t(line: str, year: int) -> Decimal:
    return D(MICRON[line][year])


def attributable(year: int) -> Decimal:
    """Net income attributable to Micron: printed for 2019-2021 (in 2019 and 2020 it is below the
    total, because of the minority interest in the IMFT joint venture); from 2022 there is none and
    the printed total is the figure."""
    return D(MICRON["net_profit_attrib"].get(year, MICRON["net_profit"][year]))


def metrics(capsys, tmp_path):
    # every stored year is shown (2017-2026): the stability and the windows look at all of them
    return run_offline(capsys, tmp_path, "metrics", "MU", "--years", "12", "--fcf-window", "7",
                       "--lynch", "cyclical")


def cell(out, block, name, year):
    return out["series"][block][name][str(year)]


def num(out, block, name, year) -> Decimal:
    return D(cell(out, block, name, year)["value"])


def assert_near(got: Decimal, want: Decimal) -> None:
    assert abs(got - want) < EPSILON, (got, want)


def test_micron_five_years_match_the_filings(capsys, tmp_path):
    report, _, lines = read(capsys, tmp_path)
    assert_table(lines, MICRON)
    assert_table(lines, {"eps_diluted": MICRON_EPS}, millions=False)
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    gaps = gaps_of(capsys, tmp_path, "MU")
    assert [r for r in gaps["unavailable_or_disputed"] if r["status"] == "conflict"] == []
    # the pre-tax profit row has no printed label: it is the sum of the rows above it
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year, (interest_income, interest_expense, other, pretax) in MICRON_BELOW_EBIT.items():
        assert t("ebit", year) + interest_income + interest_expense + other == pretax
        assert facts[("pretax_profit", year)].value == pretax * M
    # the wider concepts Micron needs are judgements, and the mark says so
    for line, year in (("marketable_current", 2022), ("ppe_net", 2020), ("ppe_net", 2023),
                       ("lt_debt", 2023), ("pretax_profit", 2023)):
        assert "judgement" in facts[(line, year)].flags, (line, year)
    assert not facts[("ppe_net", 2018)].flags  # the plain concept, no mark
    assert lines["ppe_net"]["2020"]["mark"] == "✓J" and lines["lt_debt"]["2023"]["mark"] == "✓J"
    assert lines["marketable_current"]["2022"]["mark"] == "✓J"


def test_the_redeemable_noncontrolling_interest_keeps_the_balance_from_failing(capsys, tmp_path):
    read(capsys, tmp_path)
    gaps = gaps_of(capsys, tmp_path, "MU")
    assert gaps["official_inconsistent"] == []
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    # 2019: one tagged part (98) and the identity holds; the zero of the parent is an older filing
    te19 = facts[("temporary_equity", 2019)]
    assert te19.value == 98 * M and te19.concept.endswith("RedeemableNoncontrollingInterestEquity"
                                                         "PreferredCarryingAmount")
    assert 2019 in gaps["identities_passed"]["bs_liabilities_equity"]
    # 2018: 3 of convertible notes and 97 of redeemable interest, only the first is modelled, the
    # identity cannot be decided ("not checked") and the second part is on the figure
    te = facts[("temporary_equity", 2018)]
    assert te.value == 3 * M and te.detail["shadowed"][0]["value"] == str(97 * M)
    outcomes = {(r["identity"], r["fiscal_year"]): r["outcome"]
                for r in gaps["identities_not_checked_or_failed"]}
    assert outcomes[("bs_liabilities_equity", 2018)] == "not_checked"
    assert 2018 not in gaps["identities_passed"]["bs_liabilities_equity"]
    # from 2022 Micron tags only the parent equity (no minorities, no total equity): the variant of
    # the identity for a filer without minorities decides, so no year goes unchecked
    assert gaps["identities_passed"]["bs_liabilities_equity_no_minorities"] == list(range(2022, 2027))
    decided = (set(gaps["identities_passed"]["bs_liabilities_equity"])
               | set(gaps["identities_passed"]["bs_liabilities_equity_no_minorities"]))
    assert decided == set(range(2017, 2027)) - {2018}  # 2018 is the "not checked" one
    liabilities, equity = facts[("total_liabilities", 2018)], facts[("total_equity", 2018)]
    assert liabilities.value + equity.value + (3 + 97) * M == facts[
        ("total_liabilities_and_equity", 2018)].value  # by hand: the sheet does balance
    assert all(f.status.value == "official" for (line, y), f in facts.items()
               if y in (2018, 2019) and f.value is not None)


def test_the_loss_year_margins_and_returns_by_hand(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    revenue = t("revenue", 2023)
    assert_near(num(out, "returns", "gross_margin", 2023), t("gross_profit", 2023) / revenue)
    assert_near(num(out, "returns", "ebit_margin", 2023), t("ebit", 2023) / revenue)
    assert_near(num(out, "returns", "net_margin", 2023), t("net_profit", 2023) / revenue)
    assert_near(num(out, "growth", "revenue_yoy", 2023),
                (revenue - t("revenue", 2022)) / t("revenue", 2022))
    assert_near(num(out, "returns", "roe", 2023),
                attributable(2023) / ((t("equity_attrib", 2022) + t("equity_attrib", 2023)) / 2))
    # 2020 tells the line apart: attributable 2,687 against a total of 2,710 (the ROE is of the
    # shareholders of Micron, not of the minority interest as well)
    assert attributable(2020) != t("net_profit", 2020)
    assert_near(num(out, "returns", "roe", 2020),
                attributable(2020) / ((t("equity_attrib", 2019) + t("equity_attrib", 2020)) / 2))
    assert "net_profit_attrib@2020" in cell(out, "returns", "roe", 2020)["inputs"]
    capital = {y: t("total_assets", y) - t("total_current_liabilities", y) for y in (2022, 2023)}
    assert_near(num(out, "returns", "roce", 2023),
                t("ebit", 2023) / ((capital[2022] + capital[2023]) / 2))
    # a tax of 177 on a loss of 5,658 is a rate outside [0, 1]: the tax rate and the ROIC mean nothing
    for name in ("tax_rate", "roic", "roic_with_leases"):
        got = cell(out, "returns", name, 2023)
        assert got["value"] is None and got["status"] == "not_meaningful" and got["mark"] == "—"
    assert cell(out, "returns", "tax_rate", 2023)["reason"] == "denominator<=0:pretax_profit"
    assert cell(out, "returns", "roic", 2023)["reason"].startswith(
        "input_not_meaningful:tax_rate@2023")
    assert cell(out, "cash", "cash_conversion", 2023)["status"] == "not_meaningful"
    assert cell(out, "solidity", "net_debt_ebit", 2023)["reason"] == "denominator<=0:ebit"
    assert cell(out, "growth", "eps_diluted_cagr3", 2023)["reason"] == "cagr_end_not_positive"
    # the start (2020) has a positive figure and the end (2023) is -5,708
    assert cell(out, "growth", "fcf_normalised_cagr3", 2023)["reason"] == "cagr_end_not_positive"
    assert cell(out, "growth", "revenue_cagr10", 2023)["reason"].startswith("insufficient_history")


def invested(year: int) -> Decimal:
    """Equity + financial debt + temporary equity (none) - cash - short-term investments."""
    return (t("equity_attrib", year) + t("st_debt", year) + t("lt_debt", year)
            - t("cash", year) - t("marketable_current", year))


def test_the_roic_of_a_normal_year_and_the_net_debt_by_hand(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    tax = t("income_tax", 2022) / D(MICRON_BELOW_EBIT[2022][3])
    nopat = t("ebit", 2022) * (1 - tax)
    assert_near(num(out, "returns", "tax_rate", 2022), tax)
    assert_near(num(out, "returns", "roic", 2022), nopat / ((invested(2021) + invested(2022)) / 2))
    # the pre-tax profit is a judgement; an R, G, S or N of an input may follow (a metric carries them all)
    assert cell(out, "returns", "roic", 2022)["mark"].startswith("✓J")
    net_debt = (t("st_debt", 2022) + t("lt_debt", 2022) - t("cash", 2022)
                - t("marketable_current", 2022))
    assert net_debt == -2425
    assert_near(num(out, "solidity", "net_debt", 2022) / M, net_debt)
    assert_near(num(out, "solidity", "net_debt_ebit", 2022), net_debt / t("ebit", 2022))


def test_micron_leases_are_inside_its_debt_and_the_variants_do_not_count_them_twice(
        capsys, tmp_path):
    read(capsys, tmp_path)
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    assert facts[("lt_debt", 2023)].concept == "us-gaap:LongTermDebtAndCapitalLeaseObligations"
    assert facts[("lease_noncurrent", 2023)].value == 1109 * M  # tagged too, as a disclosure
    # the current debt IS the current lease in 2021 and 2022
    assert facts[("st_debt", 2021)].value == facts[("lease_current", 2021)].value == 155 * M
    assert facts[("st_debt", 2022)].value == facts[("lease_current", 2022)].value == 103 * M
    out = metrics(capsys, tmp_path)
    for year in (2021, 2022, 2023):
        got = cell(out, "solidity", "leases", year)
        assert got["value"] == "0" and got["mark"].startswith("✓J")
        assert "leases_inside_debt" in got["notes"]
    assert_near(num(out, "solidity", "net_debt_leases_ebit", 2022),
                num(out, "solidity", "net_debt_ebit", 2022))
    assert_near(num(out, "returns", "roic_with_leases", 2022), num(out, "returns", "roic", 2022))


def maintenance_by_hand(year: int) -> Decimal:
    """The growth capex is the average net-PP&E-to-revenue ratio times the increase in revenue (0 when
    it falls); the maintenance capex is the capex less the growth, but never below half the
    depreciation of the PP&E (the floor)."""
    capex = -t("capex_ppe", year)
    rise = max(t("revenue", year) - t("revenue", year - 1), D(0))
    ratio = (t("ppe_net", year - 1) / t("revenue", year - 1)
             + t("ppe_net", year) / t("revenue", year)) / 2
    return min(capex, max(capex - ratio * rise, D("0.5") * MICRON_DEPRECIATION[year]))


def fcf_by_hand(year: int) -> Decimal:
    """Cash from operations - maintenance capex. The lease principal is NOT charged: Micron's debt
    already holds its finance leases, so the headline pairs with the EV that counts them as debt."""
    return t("cfo", year) - maintenance_by_hand(year)


def fcf_simple_by_hand(year: int) -> Decimal:
    """Cash from operations - total capex - lease principal (the spec's simple FCF, nothing judged)."""
    return t("cfo", year) + t("capex_ppe", year) - MICRON_LEASE_PRINCIPAL[year]


def test_the_free_cash_flow_of_the_cycle_by_hand_and_the_ppe_judgement(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    for year in (2021, 2022, 2023):
        assert_near(num(out, "cash", "fcf", year) / M, fcf_by_hand(year))
        assert_near(num(out, "cash", "fcf_simple", year) / M, fcf_simple_by_hand(year))
    # revenue fell in 2023, so no growth capex: 1,559 - 7,676 (the principal of 109 is in the simple FCF)
    assert fcf_by_hand(2023) == -6117 and fcf_simple_by_hand(2023) == -6226
    # 2021 is the year the floor binds: the growth capex (8,297) would leave 1,733 of maintenance,
    # below half of the 6,130 depreciation (3,065), so 12,468 - 3,065
    assert fcf_by_hand(2021) == 9403 and fcf_simple_by_hand(2021) == 2353
    assert num(out, "cash", "maintenance_capex", 2021) == 3065 * M
    assert "floor_binds" in cell(out, "cash", "fcf", 2021)["notes"]
    # 2020: revenue fell, no growth capex, all of the capex is maintenance
    assert num(out, "cash", "fcf", 2020) == (8306 - 8223) * M
    for year in (2020, 2021, 2022, 2023):
        got = cell(out, "cash", "fcf", year)
        assert "leases_inside_debt" in got["notes"] and "J" in got["mark"]
    # the depreciation behind the floor is the note's, in every year of the window
    floors = {2022: 3515, 2023: 3835}  # half of 7,030 and of 7,670
    for year, floor in floors.items():
        assert D(cell(out, "cash", "maintenance_capex", year)["detail"]["floor"]) == floor * M
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, CIK)}
    for year, want in {**MICRON_DEPRECIATION, **MICRON_DEPRECIATION_LATE}.items():
        assert facts[("dep_ppe", year)].value == want * M, year
    mark = cell(out, "cash", "fcf", 2023)["mark"]
    assert "E" in mark and "J" in mark  # an estimate, on a PP&E concept that holds finance leases
    simple = cell(out, "cash", "fcf_simple", 2023)["mark"]
    assert simple.startswith("✓") and "E" not in simple and "J" not in simple  # nothing estimated


def test_the_simple_fcf_of_a_year_without_a_tagged_principal_but_with_leases_is_judged(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    for year in (2019, 2026):  # the principal is tagged from 2020 to 2025 only; the leases are on the balance
        got = cell(out, "cash", "fcf_simple", year)
        assert "lease_principal_not_tagged" in got["notes"] and "J" in got["mark"], year
    assert "lease_principal_not_tagged" not in cell(out, "cash", "fcf_simple", 2023).get("notes", [])


def late_invested(year: int) -> Decimal:
    f = MICRON_LATE[year]
    return D(f["equity"] + f["st_debt"] + f["lt_debt"] - f["cash"] - f["marketable"])


def test_the_roic_of_the_years_after_the_loss_by_hand(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    for year in (2024, 2025, 2026):
        f = MICRON_LATE[year]
        nopat = D(f["ebit"]) * (1 - D(f["tax"]) / D(f["pretax"]))
        want = nopat / ((late_invested(year - 1) + late_invested(year)) / 2)
        assert_near(num(out, "returns", "roic", year), want)
    # 2024 straddles the loss year: a low but real figure (1.7 %), 2026 is the memory boom
    assert q4(num(out, "returns", "roic", 2024)) == D("0.0169")
    assert q4(num(out, "returns", "roic", 2026)) == D("1.0675")


def q4(value: Decimal) -> Decimal:
    return value.quantize(D("0.0001"))


def test_the_asc_842_year_is_the_first_nonzero_lease_tag_not_the_zero_before(capsys, tmp_path):
    """Micron tags a lease amount of zero in fiscal 2019 and adopts ASC 842 in fiscal 2020."""
    read(capsys, tmp_path)
    [event] = stored_company(tmp_path, "MU").detail["basis_events"]
    assert event["id"] == "asc842" and event["first_fiscal_year"] == 2020
    assert event["period_end"] == "2020-09-03"


def test_the_mezzanine_built_from_one_of_two_parts_is_a_judgement(capsys, tmp_path):
    _, _, lines = read(capsys, tmp_path)
    assert lines["temporary_equity"]["2018"]["mark"] == "✓J"  # 3 of the 100 reported
    assert lines["temporary_equity"]["2019"]["mark"] == "✓"  # one tagged part, the whole


def test_the_stability_of_the_roic_leaves_the_loss_year_out_like_the_averages_do(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    # 2017 has no ROIC (no opening balance in the history); 2023 is the loss year
    years = [2018, 2019, 2020, 2021, 2022, 2024, 2025, 2026]
    roic = [num(out, "returns", "roic", y) for y in years]
    spread = out["stability"]["roic"]
    assert D(spread["min"]["value"]) == min(roic) and D(spread["max"]["value"]) == max(roic)
    assert min(roic) == num(out, "returns", "roic", 2024)
    mean = sum(roic, D(0)) / len(roic)
    assert_near(D(spread["stdev"]["value"]),
                (sum(((r - mean) ** 2 for r in roic), D(0)) / (len(roic) - 1)).sqrt())
    for part in spread.values():
        assert part["detail"]["years_used"] == years and part["detail"]["years_left_out"] == [2023]
        assert "J" in part["mark"] and "left_out:2023" in part["notes"]
    average = out["averages"]["roic"]["full"]
    assert average["detail"]["years_left_out"] == [2023]
    assert_near(D(average["value"]), mean)
    # the EBIT margin has a value in the loss year (it is negative, and means something)
    margin = out["stability"]["ebit_margin"]["min"]
    assert margin["detail"]["years_left_out"] == []
    assert 2023 in margin["detail"]["years_used"]
    assert D(margin["value"]) == t("ebit", 2023) / t("revenue", 2023)
    assert out["counts"]["falling_revenue_years"]["value"] == "3"  # 2019, 2020 and 2023
    assert out["counts"]["falling_eps_years"]["value"] == "3"


def test_a_window_chosen_by_judgement_for_the_cyclical_is_the_mean_of_its_years(capsys, tmp_path):
    read(capsys, tmp_path)
    out = metrics(capsys, tmp_path)
    fcf = {y: num(out, "cash", "fcf", y) for y in range(2018, 2027)}
    window = out["fcf_cash_means"]["fcf"]["judgement"]
    assert window["detail"]["years_used"] == list(range(2020, 2027))
    assert_near(D(window["value"]) / M, sum((fcf[y] for y in range(2020, 2027)), D(0)) / M / 7)
    assert "J" in window["mark"] and out["fcf_cash_means"]["judgement"] == {
        "window": 7, "lynch": "cyclical"}
    # beside it, always: the last five years and the whole period, with the years they use
    assert out["fcf_cash_means"]["fcf"]["last5"]["detail"]["years_used"] == list(range(2022, 2027))
    assert out["fcf_cash_means"]["fcf"]["full"]["detail"]["years_used"] == list(range(2018, 2027))


def test_the_headline_fcf_yield_is_the_variant_when_the_leases_sit_inside_the_debt(
        capsys, tmp_path, monkeypatch):
    """With a stored quote: the headline pairs the FCF that does not charge the principal with an
    EV that already holds the leases, which is the variant's pair (FCF before leases over the EV
    plus leases, here plus nothing): the same figure in every window."""
    import valor.quote as market
    from valor.store import QuoteRow, Store

    read(capsys, tmp_path)
    store = Store(tmp_path / "valor.sqlite")
    store.add_quote(QuoteRow(CIK, "2026-10-22T09:00:00", "agreed", D(100), "USD", "2026-10-20",
                             None, {"reason": None}))
    store.close()
    monkeypatch.setattr(market, "now", lambda: datetime(2026, 10, 22, 10, 0, tzinfo=UTC))
    out = metrics(capsys, tmp_path)
    yields = out["market"]["yields"]
    for window in ("last5", "full", "judgement"):
        head, variant = yields[f"fcf_yield_adjusted_{window}"], yields[
            f"fcf_yield_adjusted_with_leases_{window}"]
        assert head["value"] is not None and head["value"] == variant["value"], window
        assert head["mark"] == variant["mark"], window
