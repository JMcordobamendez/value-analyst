"""Golden tests on real, frozen SEC data (captured once with tools/capture_golden.py).

The expected tables (tests/golden_tables.py) were written from each company's published 10-K
statements and are re-checked against the filings by tools/verify_golden_sources.py, never taken
from the engine's output. If a test fails, the first suspect is the mapping or the engine; change
a number only after re-reading it in the filing itself.
"""

import json
from datetime import date
from decimal import Decimal

from golden_support import (
    assert_identities_passed,
    assert_no_conflict_and_no_inconsistency,
    assert_restated,
    assert_table,
    cached_body,
    fetch_and_read,
    gaps_of,
    golden_cache,
    run_offline,
    stored_company,
    stored_facts,
)
from golden_tables import (
    APPLE,
    APPLE_DEBT,
    APPLE_EPS,
    APPLE_RESTATED,
    COCA_COLA,
    COCA_COLA_CHAINS,
    COCA_COLA_DEBT,
    COCA_COLA_RESTATED,
)
from metric_support import q

from valor.basis import BASIS_LINES
from valor.calc import Grid, from_fact
from valor.http import CachedFetcher
from valor.metrics.blocks import invested_capital, liquid, net_debt, total_equity
from valor.metrics.capex import fcf, maintenance_capex
from valor.metrics.ratios import goodwill_assets, goodwill_equity
from valor.metrics.returns import roic
from valor.sec.client import URL_FACTS, SecClient
from valor.sec.facts import is_standard_concept
from valor.sec.instance import UnreadFact, scan_inline

YEARS = range(2019, 2024)
APPLE_DOC = ("https://www.sec.gov/Archives/edgar/data/320193/000032019323000106/"
             "aapl-20230930.htm")


def test_apple_five_years_match_the_filings(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert_table(lines, APPLE)
    assert_table(lines, {"eps_diluted": APPLE_EPS}, millions=False)
    assert_no_conflict_and_no_inconsistency(lines, set(YEARS))
    assert report["currency"] == "USD" and report["share_count_check"] == "ok"
    # Identities that really ran and held (Apple has no FX line: cf_net_change takes it as zero).
    assert_identities_passed(gaps_of(capsys, tmp_path, "AAPL"), {
        "bs_balance": YEARS, "bs_liabilities_equity_no_minorities": YEARS,
        "is_gross_profit": YEARS, "cf_cash_roll": YEARS, "cf_net_change": YEARS})


def test_apple_net_profit_is_net_income_because_it_tags_no_minorities(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000320193")}
    profit, attrib = facts[("net_profit", 2023)], facts[("net_profit_attrib", 2023)]
    assert profit.concept == "us-gaap:NetIncomeLoss" == attrib.concept
    assert profit.value == attrib.value == Decimal(96995) * 10**6
    assert profit.detail["none_tagged"]  # the gate that let NetIncomeLoss stand in is on record


def test_apple_four_for_one_split_is_found_and_nothing_is_wrongly_flagged_restated(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    eps = {f.fiscal_year: f for f in stored_facts(tmp_path, "sec:0000320193")
           if f.line_item == "eps_diluted"}
    assert eps[2019].value == Decimal("2.97")
    assert "restated" not in {str(x) for x in eps[2019].flags}


def test_coca_cola_matches_the_filings_and_checks_the_minorities_identity(capsys, tmp_path):
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    assert_table(lines, COCA_COLA)
    assert_no_conflict_and_no_inconsistency(lines, set(YEARS))
    # bs_equity_split is the minorities identity: it must have held, not merely not failed.
    assert_identities_passed(gaps_of(capsys, tmp_path, "KO"), {
        "bs_balance": YEARS, "bs_equity_split": YEARS, "cf_net_change": YEARS,
        "cf_cash_roll": YEARS, "is_gross_profit": YEARS})


def test_coca_cola_net_profit_includes_minorities_and_the_attributable_line_does_not(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000021344")}
    profit, attrib = facts[("net_profit", 2023)], facts[("net_profit_attrib", 2023)]
    assert profit.concept == "us-gaap:ProfitLoss" and attrib.concept == "us-gaap:NetIncomeLoss"
    assert (profit.value, attrib.value) == (Decimal(10703) * 10**6, Decimal(10714) * 10**6)


def test_the_frozen_company_facts_keep_the_quarterly_rows_and_the_cover_share_count():
    body = cached_body(golden_cache("AAPL"), URL_FACTS.format(cik="0000320193"))
    facts = json.loads(body)["facts"]
    forms = {r["form"] for u in facts["us-gaap"]["Assets"]["units"].values() for r in u}
    assert "10-Q" in forms and "10-K" in forms
    assert "EntityCommonStockSharesOutstanding" in facts["dei"]


def test_the_real_inline_document_agrees_with_company_facts_and_exposes_the_extensions(
        capsys, tmp_path):
    """Plan 1 reads inline XBRL only for company extensions, but it must read a REAL document:
    the synthetic one in the unit tests cannot tell us what Apple's markup looks like."""
    cache = golden_cache("AAPL")
    scan = scan_inline(
        cached_body(cache, APPLE_DOC), accession="0000320193-23-000106", form="10-K",
        filed=date(2023, 11, 3), include_standard=True)
    # The extract we keep reads without errors (capture_golden already parsed the whole filing
    # strictly before trimming it, or froze nothing). The one fact left unread is exact: the filing
    # spells out "three" with ixt-sec:numwordsen, and the spec keeps word formats unread.
    assert scan.has_inline
    assert scan.unread == [UnreadFact("aapl:PerformanceObligationsinArrangements", "words_format")]
    assert not any(is_standard_concept(u.concept) for u in scan.unread)
    found = scan.facts
    by_concept = {}
    for f in found:
        by_concept.setdefault((f.concept, f.end), set()).add(f.value)
    year_end = date(2023, 9, 30)
    assert by_concept[("us-gaap:NetIncomeLoss", year_end)] == {Decimal(96995) * 10**6}
    assert by_concept[("us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax",
                       year_end)] == {Decimal(383285) * 10**6}
    # companyfacts says the same about the same concepts
    report, _, lines = fetch_and_read(capsys, tmp_path, cache, "AAPL")
    assert Decimal(lines["revenue"]["2023"]["value"]) == Decimal(383285) * 10**6
    assert report["extension_scan"]["0000320193-23-000106"] == "ok"
    # and the company's own concepts reach `valor gaps` as unmapped extensions
    concepts = {g["concept"] for g in gaps_of(capsys, tmp_path, "AAPL")["unmapped_extensions"]}
    assert any(c.startswith("aapl:") for c in concepts), concepts


def test_apples_interim_reports_are_kept_apart_and_support_the_derived_quarter(capsys, tmp_path):
    """The 10-Qs after the last 10-K are stored as `interim`, outside the 10-year series, and a
    9-month figure minus the 6-month one equals the quarter Apple reports: the later `latest`
    command can derive a standalone quarter from what is stored, without fetching again."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert report["interim"]["figures"] > 0
    assert accounts["fiscal_years"][-1] == int(report["interim"]["fiscal_year"]) - 1  # no 10-Q year
    revenue = {(f.period_start, f.period_end): f
               for f in stored_facts(tmp_path, "sec:0000320193", interim=True)
               if f.line_item == "revenue" and f.fiscal_year == report["interim"]["fiscal_year"]}
    latest = max(end for _, end in revenue)
    nine = next(f for (s, e), f in revenue.items() if e == latest and f.detail["months"] == 9)
    quarter = next(f for (s, e), f in revenue.items() if e == latest and f.detail["months"] == 3)
    six = next(f for (s, e), f in revenue.items() if s == nine.period_start and
               f.detail["months"] == 6)
    assert nine.value - six.value == quarter.value


def test_restated_figures_are_restated_with_their_history_not_conflicts(capsys, tmp_path):
    """Coca-Cola's 2017 and Apple's 2021 other investing were corrected by more than one later
    report: each is the latest value, flagged restated, with the chain kept."""
    _, _, ko = fetch_and_read(capsys, tmp_path / "ko", golden_cache("KO"), "KO")
    assert_restated(ko, COCA_COLA_RESTATED, COCA_COLA_CHAINS, year=2017)
    _, _, aapl = fetch_and_read(capsys, tmp_path / "aapl", golden_cache("AAPL"), "AAPL")
    assert_restated(aapl, APPLE_RESTATED)
    assert [h["value"] for h in aapl["other_investing"]["2021"]["detail"]["history"]] == [
        "-608000000", "-352000000", "-385000000"]


def test_the_frozen_coca_cola_window_reaches_back_to_the_fy2017_annual_report():
    """The window is the `recent` block plus the archive pages the capture froze: without the page
    the FY2017 10-K (filed 2018-02-23) would be missing and `fetch` would say so."""
    client = SecClient(CachedFetcher(golden_cache("KO"), offline=True))
    sub = client.submissions("21344")
    assert sub.unavailable == ()
    assert "0000021344-18-000008" in {f.accession for f in sub.annual_filings()}


# Cells whose line the newest filing that presents their year no longer reports (rule N): the
# value is what the older filing printed, and a column that adds it to the rest may count it twice.
APPLE_NOT_RE_PRESENTED = {("goodwill", 2017): "0000320193-18-000145",
                          ("other_intangibles", 2017): "0000320193-18-000145",
                          ("acquisitions", 2021): "0000320193-23-000106",
                          ("acquisitions", 2022): "0000320193-24-000123"}
COCA_COLA_NOT_RE_PRESENTED = {("discontinued_ops", 2017): "0000021344-20-000006",
                              ("discontinued_ops", 2018): "0000021344-21-000008",
                              ("st_debt", 2022): "0000021344-24-000009"}


def test_lines_a_later_filing_folded_into_another_line_carry_the_n_mark(capsys, tmp_path):
    for ticker, expected in (("AAPL", APPLE_NOT_RE_PRESENTED), ("KO", COCA_COLA_NOT_RE_PRESENTED)):
        _, accounts, lines = fetch_and_read(capsys, tmp_path / ticker, golden_cache(ticker), ticker)
        for (line, year), accession in expected.items():
            cell = lines[line][str(year)]
            assert cell["status"] == "official" and "N" in cell["mark"], (ticker, line, year, cell)
            assert cell["detail"]["latest_presentation"] == accession, (ticker, line, year, cell)
        last = str(accounts["fiscal_years"][-1])  # nothing is newer than the latest year
        assert [(name, y) for name, by_year in lines.items() for y, c in by_year.items()
                if y == last and "N" in c["mark"]] == []
        listed = {(g["line_item"], g["fiscal_year"]): g
                  for g in gaps_of(capsys, tmp_path / ticker, ticker)["not_in_latest_presentation"]}
        for (line, year), accession in expected.items():
            assert listed[(line, year)]["latest_presentation"] == accession
            assert listed[(line, year)]["document"] == lines[line][str(year)]["document"]
        counted = sum("N" in c["mark"] for by_year in lines.values() for c in by_year.values())
        assert 0 < counted < 30 and counted == len(listed), (ticker, counted)  # a few cells, never a column


def printed_sum(*rows, year):
    """What a reader adds up from the balance sheet: the printed rows, in dollars."""
    return sum(Decimal(row[year]) for row in rows) * 10**6


# The mark each derived debt cell must carry: official is true of every one of them, so only the
# mark tells a clean figure from one that lost (or gained) a flag. 2022 is N because the newest
# filing that presents it no longer reports a line the sum used; 2023 is J because the borrowings
# "other" row is absent from the filer's tags; 2018 is R (see the restatement test).
KO_ST_DEBT_MARKS = {2017: "✓", 2018: "✓R", 2019: "✓", 2020: "✓", 2021: "✓", 2022: "✓N", 2023: "✓J"}
KO_LT_DEBT_MARKS = {2019: "✓", 2020: "✓", 2021: "✓", 2022: "✓", 2023: "✓J"}


def test_apple_short_term_debt_is_commercial_paper_plus_current_term_debt(capsys, tmp_path):
    """Apple tags no current-debt total: its balance sheet prints two rows, and the stored
    short-term debt must be exactly their sum, with the long-term row untouched."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    assert_table(lines, {"commercial_paper": APPLE_DEBT["commercial_paper"],
                         "lt_debt": APPLE_DEBT["term_debt_noncurrent"]})
    for year in YEARS:
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert cell["mark"] == "✓", (year, cell)  # clean: no inherited flag, no spurious judgement
        assert Decimal(cell["value"]) == printed_sum(
            APPLE_DEBT["commercial_paper"], APPLE_DEBT["term_debt_current"], year=year), year
        assert lines["lt_debt"][str(year)]["mark"] == "✓", year


def test_coca_cola_short_term_debt_counts_commercial_paper_once(capsys, tmp_path):
    """Coca-Cola tags the total of its short-term borrowings (commercial paper is inside it
    up to 2022): the stored figure is that total plus the current maturities, never the
    commercial paper again."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year in YEARS:
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert cell["mark"] == KO_ST_DEBT_MARKS[year], (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            COCA_COLA_DEBT["loans_and_notes_payable"], COCA_COLA_DEBT["current_maturities"],
            year=year), year
    for year in YEARS:
        cell = lines["lt_debt"][str(year)]
        assert cell["mark"] == KO_LT_DEBT_MARKS[year], (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            COCA_COLA_DEBT["long_term_debt"], year=year), year


def test_coca_cola_short_term_debt_of_2017_and_2018_includes_the_loans_and_notes_payable(
        capsys, tmp_path):
    """Their 10-Ks tag the row «Loans and notes payable» NotesAndLoansPayableCurrent: without that
    candidate the stored figure was the commercial paper alone plus the maturities, 16,229 and
    18,066 million, with the mark of an official figure."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year, total in ((2017, 16_503), (2018, 18_838)):
        cell = lines["st_debt"][str(year)]
        assert cell["status"] == "official", (year, cell)
        assert cell["mark"] == KO_ST_DEBT_MARKS[year], (year, cell)
        assert Decimal(cell["value"]) == total * 10**6, (year, cell)
        assert Decimal(cell["value"]) == printed_sum(
            COCA_COLA_DEBT["loans_and_notes_payable"], COCA_COLA_DEBT["current_maturities"],
            year=year), year


def test_coca_cola_2018_short_term_debt_uses_the_restated_figures_and_says_so(capsys, tmp_path):
    """The FY2018 10-K printed 13,194 and 4,997; the FY2019 one restated them to 13,835 and 5,003.
    The newest presentation wins and carries the R mark, with the figure it replaced."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    assert lines["st_debt"]["2018"]["mark"] == "✓R"
    for line, was, now in (("st_borrowings_total", 13_194, 13_835), ("lt_debt_current", 4_997, 5_003)):
        cell = lines[line]["2018"]
        assert cell["mark"] == "✓R" and cell["flags"] == ["restated"], (line, cell)
        assert [Decimal(h["value"]) for h in cell["detail"]["history"]] == [
            was * 10**6, now * 10**6], (line, cell)
        assert Decimal(cell["value"]) == now * 10**6, (line, cell)
        assert Decimal(cell["detail"]["original_value"]) == was * 10**6, (line, cell)


def test_coca_cola_long_term_debt_survives_the_change_of_concept_with_a_judgement_mark(
        capsys, tmp_path):
    """From 2024 Coca-Cola stopped tagging LongTermDebtNoncurrent; the replacement concept may
    include finance leases the company does not split out, so the figure is kept but marked."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    cell = lines["lt_debt"]["2024"]
    assert Decimal(cell["value"]) == printed_sum(COCA_COLA_DEBT["long_term_debt"], year=2024)
    assert cell["status"] == "official" and "judgement" in cell["flags"], cell


def test_coca_cola_total_liabilities_are_assets_minus_total_equity(capsys, tmp_path):
    """Coca-Cola's balance prints no total liabilities; the derived one is assets minus total
    equity (with minorities), and it is not counted as an identity that held."""
    report, accounts, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    for year in (2019, 2020, 2021, 2022, 2023):
        want = (Decimal(COCA_COLA["total_assets"][year]) -
                Decimal(COCA_COLA_DEBT["total_equity"][year])) * 10**6
        cell = lines["total_liabilities"][str(year)]
        assert cell["status"] == "official" and Decimal(cell["value"]) == want, (year, cell)
    gaps = gaps_of(capsys, tmp_path, "KO")
    # bs_liabilities_equity is the identity a circular check would wrongly pass: the derived total
    # is assets minus equity, so it would hold by construction. It must stay not-checked, because
    # Coca-Cola reports no liabilities total (the integrity checks run before the derivation).
    assert "bs_liabilities_equity" not in gaps["identities_passed"]
    not_checked = {g["fiscal_year"]: g for g in gaps["identities_not_checked_or_failed"]
                   if g["identity"] == "bs_liabilities_equity"}
    for year in (2021, 2022, 2023):
        assert not_checked[year]["outcome"] == "not_checked", not_checked[year]
        assert "total_liabilities" in not_checked[year]["detail"], not_checked[year]


# Read from the frozen companyfacts JSON itself (tests/golden/<T>/cache), not from engine output:
# the latest dei:EntityCommonStockSharesOutstanding fact by filing date; the latest 10-K with an
# annual-duration fact (its accession, filing date and latest annual period end); the earliest
# annual-report instant of an operating-lease concept (ties broken by concept name).
REAL_PRESENT = {
    "AAPL": dict(
        cover={"status": "ok", "shares": "14594180000", "as_of": "2026-07-17",
               "filed": "2026-07-31", "accession": "0000320193-26-000020", "form": "10-Q"},
        annual={"accession": "0000320193-25-000079", "filed": "2025-10-31",
                "period_end": "2025-09-27", "form": "10-K"},
        year=2020, period_end="2020-09-26",
        evidence="us-gaap:OperatingLeaseLiability first tagged at 2020-09-26 in "
                 "0000320193-20-000096"),
    "KO": dict(
        cover={"status": "ok", "shares": "4302482418", "as_of": "2026-04-28",
               "filed": "2026-04-30", "accession": "0001628280-26-028802", "form": "10-Q"},
        annual={"accession": "0001628280-26-010047", "filed": "2026-02-20",
                "period_end": "2025-12-31", "form": "10-K"},
        year=2019, period_end="2019-12-31",
        evidence="us-gaap:OperatingLeaseLiability first tagged at 2019-12-31 in "
                 "0000021344-20-000006"),
}


def test_the_real_companies_record_their_cover_count_their_last_10k_and_their_asc_842_year(
        capsys, tmp_path):
    """Apple adopted ASC 842 on the first day of fiscal 2020 (its first balance sheet with
    operating-lease right-of-use assets is September 2020); Coca-Cola adopted it on 1 January
    2019. Both are in the filings, not in a list."""
    for ticker, want in REAL_PRESENT.items():
        data = tmp_path / ticker
        data.mkdir()
        fetch_and_read(capsys, data, golden_cache(ticker), ticker)
        detail = stored_company(data, ticker).detail
        assert detail["cover_count"] == want["cover"]
        assert detail["last_annual"] == want["annual"]
        assert detail["basis_events"] == [{
            "id": "asc842", "first_fiscal_year": want["year"], "period_end": want["period_end"],
            "lines": list(BASIS_LINES["asc842"]), "evidence": want["evidence"]}]
        # years: the first and last Assets balance sheet in the frozen companyfacts (2017 and
        # 2025 for both). xbrl_lag is null for both: the frozen submissions list only annual
        # reports (no 10-Q, so KO's 2026-07-29 10-Q is not in this capture) and every one is
        # already in the facts.
        assert detail["basis_coverage"] == {"checked": ["asc842"], "years": [2017, 2025]}
        assert detail["xbrl_lag"] is None


def test_apple_2017_marketable_securities_come_from_the_pre_2018_concepts(capsys, tmp_path):
    """The FY2017 10-K tags AvailableForSaleSecurities{Current,Noncurrent} (before ASU 2016-01);
    reading them as 'not tagged' made the 2018 ROIC opening balance lose 54 bn without a word."""
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    facts = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000320193")}
    current, noncurrent = facts[("marketable_current", 2017)], facts[("marketable_noncurrent", 2017)]
    assert current.value == Decimal(53892) * 10**6
    assert current.concept == "us-gaap:AvailableForSaleSecuritiesCurrent"
    assert from_fact(current).mark == "✓J"  # a broad label is a judgement
    assert noncurrent.value == Decimal(194714) * 10**6
    assert noncurrent.concept == "us-gaap:AvailableForSaleSecuritiesNoncurrent"
    # the usual concept still wins where the filing tags both (2018 tags both, same figure)
    assert facts[("marketable_current", 2018)].concept == "us-gaap:MarketableSecuritiesCurrent"


def test_apple_2018_roic_counts_the_2017_marketable_securities_in_its_opening_balance(
        capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    grid = Grid(stored_facts(tmp_path, "sec:0000320193"))
    # millions, from the 10-K balance sheets: equity + debt (commercial paper + term debt) - cash
    # - marketable securities. 2017: 134047 + 18473 + 97207 - 20289 - 53892; 2018: 107147 +
    # 20748 + 93735 - 25913 - 40388.
    assert invested_capital(grid, 2017).value == Decimal(175546) * 10**6
    assert invested_capital(grid, 2018).value == Decimal(155329) * 10**6
    tax = Decimal(13372) / Decimal(72903)
    expected = Decimal(70898) * (1 - tax) / (Decimal(175546 + 155329) / 2)
    out = roic(grid, 2018)
    assert abs(out.value - expected) < Decimal("1e-12"), out
    assert q(out, 4) == Decimal("0.3499")


def test_apple_2021_maintenance_capex_is_set_by_the_floor_and_says_so(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    grid = Grid(stored_facts(tmp_path, "sec:0000320193"))
    out = maintenance_capex(grid, 2021)
    # millions: the growth estimate (11036) eats the capex (11085), so the floor, half of the
    # 9500 depreciation, sets it
    assert out.value == Decimal(4750) * 10**6 and out.detail["binding"] == "floor"
    assert out.detail["capex"] == str(Decimal(11085) * 10**6)
    assert "floor_binds" in out.notes and "floor_binds" in fcf(grid, 2021).notes
    assert "floor_binds" not in maintenance_capex(grid, 2022).notes  # growth sets 2022


def test_coca_cola_2021_marketable_securities_is_an_ambiguous_concept_gap_not_a_zero(
        capsys, tmp_path):
    """KO's FY2021 10-K tags its current marketable securities (1,699M) as the generic
    MarketableSecurities, which may as well be current plus non-current: no figure, a named gap."""
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    facts = stored_facts(tmp_path, "sec:0000021344")
    by = {(f.line_item, f.fiscal_year): f for f in facts}
    gap = by[("marketable_current", 2021)]
    assert gap.value is None and gap.reason == "ambiguous_concept:us-gaap:MarketableSecurities"
    assert by[("marketable_current", 2020)].value == Decimal(2348) * 10**6  # the usual concept
    grid = Grid(facts)
    for year in (2021, 2022, 2023, 2024, 2025):  # KO has tagged the generic concept since 2021
        cause = (f"missing_input:marketable_current@{year}"
                 "(ambiguous_concept:us-gaap:MarketableSecurities)")
        assert liquid(grid, year).reason == cause, year
        assert net_debt(grid, year).reason == cause, year
    for year in (2021, 2022):  # the ROIC of 2022 opens on the 2021 balance
        assert roic(grid, year).reason.startswith("missing_input:marketable_current@"), year
    assert liquid(grid, 2020).value is not None and roic(grid, 2020).value is not None
    # the non-current line carries the same cause (a gap, where it used to read "not tagged")
    assert by[("marketable_noncurrent", 2021)].reason == gap.reason
    problems = gaps_of(capsys, tmp_path, "KO")["unavailable_or_disputed"]
    assert [p["detail"]["concept"] for p in problems
            if p["line_item"] == "marketable_current" and p["fiscal_year"] == 2021] == [
        "us-gaap:MarketableSecurities"]


def test_coca_cola_override_of_the_generic_concept_to_the_current_line_clears_the_sibling_gap(
        capsys, tmp_path):
    """The override claims MarketableSecurities for the current line: the non-current line must not
    stay an ambiguous gap (the concept cannot be mapped twice), it reads not_tagged (an assumed 0)
    and the liquid, net debt and ROIC figures of 2021-2025 come out, with no gap suggested."""
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    run_offline(capsys, tmp_path, "override", "KO", "us-gaap:MarketableSecurities",
                "marketable_current", "--from", "2020-10-01", "--to", "2025-12-31",
                "--reason", "KO tags its current marketable securities with the generic concept")
    run_offline(capsys, tmp_path, "fetch", "KO", "--years", "12")
    facts = stored_facts(tmp_path, "sec:0000021344")
    by = {(f.line_item, f.fiscal_year): f for f in facts}
    for year in (2021, 2022, 2023, 2024, 2025):
        assert by[("marketable_current", year)].value is not None, year
        assert by[("marketable_noncurrent", year)].reason == "not_tagged", year
    assert by[("marketable_current", 2021)].value == Decimal(1699) * 10**6
    grid = Grid(facts)
    for year in (2021, 2022, 2023, 2024, 2025):
        assert liquid(grid, year).value is not None, year
        assert net_debt(grid, year).value is not None, year
        assert roic(grid, year).value is not None, year
    problems = gaps_of(capsys, tmp_path, "KO")["unavailable_or_disputed"]
    assert not [p for p in problems if p["line_item"] in ("marketable_current",
                                                           "marketable_noncurrent")
                and p["fiscal_year"] >= 2021]


def test_coca_cola_marketable_noncurrent_before_2020_is_not_an_ambiguous_gap(capsys, tmp_path):
    """The guard reads the generic concept only at the year's own balance date: KO's later use of
    MarketableSecurities must not turn 2017-2019 into gaps."""
    fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    by = {(f.line_item, f.fiscal_year): f for f in stored_facts(tmp_path, "sec:0000021344")}
    for year in (2017, 2018, 2019):
        assert by[("marketable_noncurrent", year)].reason == "not_tagged", year


def test_apple_goodwill_is_tagged_for_2017_only_and_the_later_years_are_a_gap(capsys, tmp_path):
    fetch_and_read(capsys, tmp_path, golden_cache("AAPL"), "AAPL")
    grid = Grid(stored_facts(tmp_path, "sec:0000320193"))
    assert grid.v("goodwill", 2017).value == Decimal(5717) * 10**6  # the 10-K, millions
    for ratio, bottom in ((goodwill_equity, total_equity(grid, 2017)),
                          (goodwill_assets, grid.v("total_assets", 2017))):
        first = ratio(grid, 2017)
        assert abs(first.value - grid.v("goodwill", 2017).value / bottom.value) < Decimal("1e-12")
        assert first.mark == "\u2713N"
    for year in range(2018, 2026):
        for ratio in (goodwill_equity, goodwill_assets):
            out = ratio(grid, year)
            assert (out.value, out.mark) == (None, "\u2014"), (year, out)
            assert out.reason == f"missing_input:goodwill@{year}(not_tagged)"


def test_the_fiscal_spans_of_the_real_filers_follow_their_own_calendars(capsys, tmp_path):
    from valor.metrics.eur import fiscal_span

    fetch_and_read(capsys, tmp_path / "aapl", golden_cache("AAPL"), "AAPL")
    apple = Grid(stored_facts(tmp_path / "aapl", "sec:0000320193"))
    assert fiscal_span(apple, 2017) == (date(2016, 9, 25), date(2017, 9, 30))
    assert fiscal_span(apple, 2023) == (date(2022, 9, 25), date(2023, 9, 30))  # a 53-week year
    fetch_and_read(capsys, tmp_path / "ko", golden_cache("KO"), "KO")
    coke = Grid(stored_facts(tmp_path / "ko", "sec:0000021344"))
    assert fiscal_span(coke, 2017) == (date(2017, 1, 1), date(2017, 12, 31))


# The marks the task-15 judgement flags give Coca-Cola: its other intangibles are read from the
# finite-lived concept (a part of the total) in 2017-2023, so J on top of R (2018, restated) and N
# (2023, not in the latest presentation); the lines it reads from their usual concept stay plain.
KO_OTHER_INTANGIBLES_MARKS = {2017: "✓J", 2018: "✓JR", 2019: "✓J", 2020: "✓J", 2021: "✓J",
                              2022: "✓J", 2023: "✓JN"}


def test_coca_cola_other_intangibles_carry_the_judgement_of_the_finite_lived_concept(
        capsys, tmp_path):
    _, _, lines = fetch_and_read(capsys, tmp_path, golden_cache("KO"), "KO")
    marks = {int(y): c["mark"] for y, c in lines["other_intangibles"].items() if c["value"] is not None}
    assert marks == KO_OTHER_INTANGIBLES_MARKS
    for plain in ("interest_expense_debt", "pretax_profit", "capex_ppe", "finance_income"):
        assert not [(plain, y) for y, c in lines[plain].items() if "J" in c["mark"]], plain
