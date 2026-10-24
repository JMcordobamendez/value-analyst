"""Golden tests on `valor latest` (frozen SEC data): the latest period against the 10-Q.

Apple (third quarter, nine months), Walmart (second quarter, six months, fiscal year to January)
and Coca-Cola (first quarter: no year to date), plus Micron, whose latest report is a 10-K. The
expected figures are the ones the reports print (tests/golden_tables.py: INTERIM and the annual
bases, re-read in the filings by tools/verify_golden_sources.py); every sum and quotient below is
done by hand from them, never read from the engine.
"""

import shutil
from decimal import Decimal

import pytest
from golden_support import M, golden_cache, run_offline
from golden_tables import APPLE_FY2025, INTERIM, KO_FY2025, WALMART_FY2026

from valor.report import BALANCE_ROWS, LATEST_MARKET_ROWS

D = Decimal
AAPL_Q3, AAPL_Q2 = ("AAPL", "2026-06-27"), ("AAPL", "2026-03-28")
WMT_Q2, WMT_Q1 = ("WMT", "2026-07-31"), ("WMT", "2026-04-30")
KO_Q1 = ("KO", "2026-04-03")
OUT: dict[str, dict] = {}  # one fetch per company for the whole module


def latest_of(capsys, tmp_path, ticker):
    if ticker not in OUT:
        shutil.rmtree(tmp_path / "cache", ignore_errors=True)  # each ticker's index names only itself
        shutil.copytree(golden_cache(ticker), tmp_path / "cache")
        run_offline(capsys, tmp_path, "fetch", ticker, "--years", "12")
        OUT[ticker] = run_offline(capsys, tmp_path, "latest", ticker)
    return OUT[ticker]


def printed(report, line, tag) -> Decimal:
    return D(INTERIM[report][line][tag]) * M


def annual(base, line, year) -> Decimal:
    return D(base[line][year]) * M


def cell(out, part, line, side="current"):
    return out[part]["lines"][line][side]


def value(figure) -> Decimal:
    return D(figure["value"])


def ltm(out, line) -> Decimal:
    return D(out["ltm"]["lines"][line]["value"])


def to4(figure) -> Decimal:
    return value(figure).quantize(D("0.0001"))


def outcomes(out):
    return {(i["period"], i["identity"]): i["outcome"] for i in out["identities"]}


# Last twelve months by hand: the last fiscal year + the year to date - the prior year to date.
# Apple, USD millions: revenue 416,161 + 364,357 - 313,695; gross profit 195,201 + 178,782 -
# 146,860; operating income 133,050 + 122,432 - 100,623; net income 112,010 + 101,464 - 84,544;
# operating cash flow 111,482 + 116,996 - 81,754; capex 12,715 + 6,799 - 9,473; free cash flow
# 146,724 - 10,041.
APPLE_LTM = {"revenue": 466_823, "gross_profit": 227_123, "ebit": 154_859,
             "net_profit_attrib": 128_930, "cfo": 146_724, "capex": 10_041,
             "fcf_before_split": 136_683}
# Walmart: revenue 706,413 + 361,784 - 339,731; gross profit (706,413 - 535,395) + (361,784 -
# 271,862) - (339,731 - 257,074); operating income 29,825 + 16,876 - 14,421; net income 21,893 +
# 11,696 - 11,513; operating cash flow 41,565 + 19,710 - 18,352; capex 26,642 + 14,181 - 11,409.
WALMART_LTM = {"revenue": 728_466, "gross_profit": 178_283, "ebit": 32_280,
               "net_profit_attrib": 22_076, "cfo": 42_923, "capex": 29_414,
               "fcf_before_split": 13_509}
# Coca-Cola: revenue 47,941 + 12,472 - 11,129; gross profit 29,544 + 7,852 - 6,966; operating
# income 13,762 + 4,359 - 3,659; net income 13,107 + 3,924 - 3,330; operating cash flow 7,408 +
# 2,021 - (-5,202); capex 2,112 + 266 - 309.
KO_LTM = {"revenue": 49_284, "gross_profit": 30_430, "ebit": 14_462, "net_profit_attrib": 13_701,
          "cfo": 14_631, "capex": 2_069, "fcf_before_split": 12_562}


def test_the_hand_sums_follow_from_the_printed_columns():
    for report, base, year, literals in ((AAPL_Q3, APPLE_FY2025, 2025, APPLE_LTM),
                                         (KO_Q1, KO_FY2025, 2025, KO_LTM)):
        tag, prior = ("9M", "9M prior") if report == AAPL_Q3 else ("3M", "3M prior")
        for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo"):
            assert literals[line] * M == (annual(base, line, year) + printed(report, line, tag)
                                          - printed(report, line, prior)), line
        spent = -(annual(base, "capex_ppe", year) + printed(report, "capex_ppe", tag)
                  - printed(report, "capex_ppe", prior))
        assert literals["capex"] * M == spent
        assert literals["fcf_before_split"] == literals["cfo"] - literals["capex"]
    wmt = {line: annual(WALMART_FY2026, line, 2026) + printed(WMT_Q2, line, "6M")
           - printed(WMT_Q2, line, "6M prior")
           for line in ("revenue", "cost_of_sales", "ebit", "net_profit_attrib", "cfo")}
    assert WALMART_LTM["revenue"] * M == wmt["revenue"]
    assert WALMART_LTM["ebit"] * M == wmt["ebit"]
    assert WALMART_LTM["net_profit_attrib"] * M == wmt["net_profit_attrib"]
    capex = -(annual(WALMART_FY2026, "capex_ppe", 2026) + printed(WMT_Q2, "capex_ppe", "6M")
              - printed(WMT_Q2, "capex_ppe", "6M prior"))
    assert WALMART_LTM["capex"] * M == capex
    assert WALMART_LTM["gross_profit"] * M == wmt["revenue"] - wmt["cost_of_sales"]
    assert WALMART_LTM["cfo"] * M == wmt["cfo"]
    assert WALMART_LTM["fcf_before_split"] == WALMART_LTM["cfo"] - WALMART_LTM["capex"]


def test_apple_quarter_and_nine_months_are_the_printed_columns(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    assert out["available"] is True and out["currency"] == "USD"
    assert out["report"] == {"period_end": "2026-06-27", "fiscal_year": 2026, "months_to_date": 9,
                             "form": "10-Q", "filing_fp": "Q3", "filed": "2026-07-31",
                             "document": "0000320193-26-000020"}
    assert out["quarter"]["period"] == {"months": 3, "end": "2026-06-27", "start": "2026-03-29"}
    assert out["year_to_date"]["period"] == {"months": 9, "end": "2026-06-27",
                                             "start": "2025-09-28"}
    # the same nine months a year before ended on the Saturday of that 52-week year
    assert out["year_to_date"]["prior_period"]["end"] == "2025-06-28"
    for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib"):
        for part, now, before in (("quarter", "3M", "3M prior"), ("year_to_date", "9M", "9M prior")):
            current, prior = cell(out, part, line), cell(out, part, line, "prior")
            assert value(current) == printed(AAPL_Q3, line, now), (part, line)
            assert value(prior) == printed(AAPL_Q3, line, before), (part, line)
            assert current["mark"] == "✓" and "interim" in current["flags"], (part, line)
    # (109,417 - 94,036) / 94,036 = 0.16357; (364,357 - 313,695) / 313,695 = 0.16150
    assert to4(cell(out, "quarter", "revenue", "change")) == D("0.1636")
    assert to4(cell(out, "year_to_date", "revenue", "change")) == D("0.1615")
    # (29,789 - 23,434) / 23,434 = 0.27119; margin 54,770 / 109,417 = 0.50056
    assert to4(cell(out, "quarter", "net_profit_attrib", "change")) == D("0.2712")
    assert to4(cell(out, "quarter", "gross_profit_margin")) == D("0.5006")


def test_apple_quarter_cash_flow_is_the_nine_months_less_the_six_months(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    # the 10-Q of the third quarter prints only the nine months: the quarter is the difference
    # with the six months of the second quarter's report (116,996 - 82,627; 81,754 - 53,887)
    cfo, prior = cell(out, "quarter", "cfo"), cell(out, "quarter", "cfo", "prior")
    assert value(cfo) == (printed(AAPL_Q3, "cfo", "9M") - printed(AAPL_Q2, "cfo", "6M")) == 34_369 * M
    assert value(prior) == printed(AAPL_Q3, "cfo", "9M prior") - printed(AAPL_Q2, "cfo", "6M prior")
    assert value(prior) == 27_867 * M and "derived:9m-6m" in cfo["notes"]
    # capex 6,799 - 4,344 = 2,455 and free cash flow 34,369 - 2,455
    assert value(cell(out, "quarter", "capex")) == 2_455 * M
    assert value(cell(out, "quarter", "fcf_before_split")) == 31_914 * M
    # the year to date is printed, not derived: nothing to say about its basis
    assert value(cell(out, "year_to_date", "cfo")) == 116_996 * M
    assert "derived:9m-6m" not in cell(out, "year_to_date", "cfo").get("notes", [])
    assert value(cell(out, "year_to_date", "fcf_before_split")) == (116_996 - 6_799) * M


def test_apple_last_twelve_months_are_the_last_year_plus_the_year_to_date_less_the_prior_one(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    # from the day after the prior nine months ended (28-06-2025) to the end of this report
    assert out["ltm"]["period"] == {"start": "2025-06-29", "end": "2026-06-27"}
    for line, millions in APPLE_LTM.items():
        assert ltm(out, line) == millions * M, line
        assert out["ltm"]["lines"][line]["mark"] == "✓", line
    assert "ltm:fy+ytd-prior_ytd" in out["ltm"]["lines"]["revenue"]["notes"]
    # never annualised: the nine months alone would be 364,357 x 4 / 3 = 485,809
    assert ltm(out, "revenue") != D(485_809) * M


def test_apple_balance_sheet_is_the_interim_one_and_its_identities_hold(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "AAPL")
    assert out["balance_sheet"]["date"] == "2026-06-27"
    assert value(out["balance_sheet"]["total_assets"]) == printed(AAPL_Q3, "total_assets", "end")
    results = outcomes(out)
    assert results[("year_to_date", "bs_balance")] == "pass"
    assert results[("year_to_date", "is_gross_profit")] == "pass"
    assert "fail" not in results.values()


def test_walmart_gross_profit_is_derived_for_the_quarter_and_the_latest_period_is_found(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")  # it used to stop here with KeyError: 'months'
    assert out["report"]["months_to_date"] == 6 and out["report"]["filing_fp"] == "Q2"
    assert out["report"]["fiscal_year"] == 2027  # the fiscal year that closes in January 2027
    assert out["quarter"]["period"]["start"] == "2026-05-01"
    for line in ("revenue", "ebit", "net_profit_attrib"):
        assert value(cell(out, "quarter", line)) == printed(WMT_Q2, line, "3M"), line
        assert value(cell(out, "year_to_date", line, "prior")) == printed(
            WMT_Q2, line, "6M prior"), line
    # Walmart prints no gross profit: revenue less cost of sales, 186,100 - 138,804 = 47,296
    # (prior 175,750 - 132,771 = 42,979) and for the six months 361,784 - 271,862 = 89,922
    assert value(cell(out, "quarter", "gross_profit")) == 47_296 * M
    assert value(cell(out, "quarter", "gross_profit", "prior")) == 42_979 * M
    assert value(cell(out, "year_to_date", "gross_profit")) == 89_922 * M
    assert value(cell(out, "year_to_date", "gross_profit", "prior")) == 82_657 * M
    # 47,296 / 186,100 = 0.25414; (6,366 - 7,026) / 7,026 = -0.09394: profit fell in the quarter
    assert to4(cell(out, "quarter", "gross_profit_margin")) == D("0.2541")
    assert to4(cell(out, "quarter", "net_profit_attrib", "change")) == D("-0.0939")


def test_walmart_quarter_cash_flow_is_six_months_less_the_first_quarter(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")
    cfo = cell(out, "quarter", "cfo")
    assert value(cfo) == printed(WMT_Q2, "cfo", "6M") - printed(WMT_Q1, "cfo", "3M") == 14_972 * M
    assert value(cell(out, "quarter", "cfo", "prior")) == (18_352 - 5_411) * M
    assert "derived:6m-3m" in cfo["notes"]
    # capex 14,181 - 6,684 = 7,497 and free cash flow 14,972 - 7,497
    assert value(cell(out, "quarter", "capex")) == 7_497 * M
    assert value(cell(out, "quarter", "fcf_before_split")) == 7_475 * M
    assert value(cell(out, "year_to_date", "cfo")) == 19_710 * M


def test_walmart_last_twelve_months(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")
    assert out["ltm"]["period"] == {"start": "2025-08-01", "end": "2026-07-31"}
    for line, millions in WALMART_LTM.items():
        assert ltm(out, line) == millions * M, line


def test_a_derived_figure_never_passes_an_identity_of_the_interim_statements(capsys, tmp_path):
    walmart = outcomes(latest_of(capsys, tmp_path, "WMT"))
    assert walmart[("year_to_date", "bs_balance")] == "pass"
    # the gross profit of the 10-Q is revenue less cost of sales by construction
    assert walmart[("year_to_date", "is_gross_profit")] == "not_checked"
    assert walmart[("quarter", "is_gross_profit")] == "not_checked"
    # Coca-Cola prints no total liabilities: the derived one would close the balance by itself
    ko = outcomes(latest_of(capsys, tmp_path, "KO"))
    assert ko[("year_to_date", "bs_balance")] == "pass"
    assert ko[("year_to_date", "bs_liabilities_equity")] == "not_checked"
    assert ko[("year_to_date", "is_gross_profit")] == "pass"  # gross profit is printed there
    assert "fail" not in walmart.values() and "fail" not in ko.values()
    assert value(latest_of(capsys, tmp_path, "WMT")["balance_sheet"]["total_assets"]) == printed(
        WMT_Q2, "total_assets", "end")


def test_coca_cola_has_a_first_quarter_and_no_year_to_date(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "KO")
    assert out["report"]["months_to_date"] == 3 and out["report"]["filing_fp"] == "Q1"
    assert out["year_to_date"] is None
    for line in ("revenue", "gross_profit", "ebit", "net_profit_attrib", "cfo"):
        assert value(cell(out, "quarter", line)) == printed(KO_Q1, line, "3M"), line
        assert value(cell(out, "quarter", line, "prior")) == printed(KO_Q1, line, "3M prior"), line
    assert "derived:" not in " ".join(cell(out, "quarter", "cfo").get("notes", []))
    for line, millions in KO_LTM.items():
        assert ltm(out, line) == millions * M, line
    assert value(out["balance_sheet"]["total_assets"]) == printed(KO_Q1, "total_assets", "end")


def test_a_negative_prior_quarter_makes_the_change_not_meaningful_and_the_ltm_still_adds(
        capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "KO")
    # operating cash flow was -5,202 in the first quarter of 2025 (a tax payment): no growth rate
    change = cell(out, "quarter", "cfo", "change")
    assert (change["value"], change["mark"]) == (None, "—")
    assert change["reason"] == "denominator<=0:cfo_prior"
    assert value(cell(out, "quarter", "fcf_before_split", "prior")) == -5_511 * M  # -5,202 - 309
    assert value(cell(out, "quarter", "fcf_before_split")) == 1_755 * M  # 2,021 - 266
    assert ltm(out, "cfo") == 14_631 * M  # 7,408 + 2,021 + 5,202: the minus sign is not lost


def test_micron_has_no_report_after_its_last_annual_one(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "MU")
    assert out["available"] is False
    assert out["note"] == "no interim report after the last annual report"
    assert "quarter" not in out and "ltm" not in out


def test_walmart_gross_profit_says_it_is_derived_wherever_it_is_shown(capsys, tmp_path):
    out = latest_of(capsys, tmp_path, "WMT")
    # revenue less cost of sales is not a figure the 10-Q prints: it must not look filed
    for part, side in (("quarter", "current"), ("quarter", "prior"), ("year_to_date", "current"),
                       ("year_to_date", "prior")):
        assert "derived:identity" in cell(out, part, "gross_profit", side)["notes"], (part, side)
        assert "derived:identity" not in cell(out, part, "revenue", side).get("notes", [])
    assert "derived:identity" in out["ltm"]["lines"]["gross_profit"]["notes"]
    assert "derived:identity" not in out["ltm"]["lines"]["revenue"].get("notes", [])
    # ...and the identity names the input as derived, not as missing
    detail = {(i["period"], i["identity"]): i["detail"] for i in out["identities"]}
    for period in ("quarter", "year_to_date"):
        assert detail[(period, "is_gross_profit")] == "derived, not read: gross_profit"


@pytest.mark.parametrize("ticker", ["AAPL", "KO", "WMT"])
def test_the_report_has_a_row_for_every_figure_of_the_interim_balance_and_the_ltm_ratios(
        capsys, tmp_path, ticker):
    out = latest_of(capsys, tmp_path, ticker)
    assert {k for k in out["balance_sheet"] if k != "date"} == {k for k, _, _ in BALANCE_ROWS}
    assert {k for k in out["market"] if k != "per_share_guard"} == {
        k for k, _, _ in LATEST_MARKET_ROWS}
