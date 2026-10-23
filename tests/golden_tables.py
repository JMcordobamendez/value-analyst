"""The expected golden tables: figures as printed in each company's 10-K, never engine output.

If a golden test fails, the first suspect is the mapping or the engine; change a number here only
after re-reading it in the filing. ``tools/verify_golden_sources.py`` re-reads every cell in the
filing it came from and writes tests/golden/SOURCES.md.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

# USD millions, fiscal years ended late September. Apple Inc. Form 10-K.
APPLE = {
    "revenue": {2023: "383285", 2022: "394328", 2021: "365817", 2020: "274515", 2019: "260174"},
    "cost_of_sales": {2023: "214137", 2022: "223546", 2021: "212981", 2020: "169559", 2019: "161782"},
    "net_profit": {2023: "96995", 2022: "99803", 2021: "94680", 2020: "57411", 2019: "55256"},
    "total_assets": {2023: "352583", 2022: "352755", 2021: "351002", 2020: "323888", 2019: "338516"},
    "total_liabilities": {2023: "290437", 2022: "302083", 2021: "287912", 2020: "258549",
                          2019: "248028"},
    "equity_attrib": {2023: "62146", 2022: "50672", 2021: "63090", 2020: "65339", 2019: "90488"},
    "cfo": {2023: "110543", 2022: "122151", 2021: "104038", 2020: "80674", 2019: "69391"},
    "capex_ppe": {2023: "-10959", 2022: "-10708", 2021: "-11085", 2020: "-7309", 2019: "-10495"},
}
# Split-adjusted (4-for-1, August 2020): FY2019 is restated in the FY2020 10-K (11.89 before).
APPLE_EPS = {2023: "6.13", 2022: "6.11", 2021: "5.61", 2020: "3.28", 2019: "2.97"}

# USD millions, calendar years. The Coca-Cola Company Form 10-K.
COCA_COLA = {
    "revenue": {2023: "45754", 2022: "43004", 2021: "38655", 2020: "33014", 2019: "37266"},
    "net_profit": {2023: "10703", 2022: "9571", 2021: "9804", 2020: "7768", 2019: "8985"},
    "net_profit_attrib": {2023: "10714", 2022: "9542", 2021: "9771", 2020: "7747", 2019: "8920"},
    "total_assets": {2023: "97703", 2022: "92763", 2021: "94354", 2020: "87296", 2019: "86381"},
}

# Figures a later 10-K restated (or re-based). The engine keeps the latest report's value, flags
# the cell `restated` and keeps the whole chain in detail.history; the value below is the one of
# the latest report, read in the comparative column of the 10-K two years on.
# Coca-Cola 2017: restated by the FY2018 and FY2019 10-Ks (the 2017 cost of sales was 13,256,
# then 13,255, then 13,721).
COCA_COLA_RESTATED = {
    "cost_of_sales": {2017: "13721"},
    "gross_profit": {2017: "22491"},
    "sga": {2017: "12834"},
    "ebit": {2017: "7755"},
    "cfo": {2017: "7041"},
    "other_investing": {2017: "-80"},
    "cfi": {2017: "-2312"},
}
# The whole chain of each restated Coca-Cola figure, oldest report first (FY2017, FY2018, FY2019
# 10-K). The LAST value of each chain is the one tied to SOURCES.md (read in the comparative column
# of the FY2019 10-K); the earlier two come from the SEC company facts frozen in tests/golden/KO
# (the rows filed 2018-02-23 and 2019-02-21), and other_investing is the sign-flipped
# PaymentsForProceedsFromOtherInvestingActivities. Intermediate values are not in SOURCES.md.
COCA_COLA_CHAINS = {
    "cost_of_sales": ["13256", "13255", "13721"],
    "gross_profit": ["22154", "22155", "22491"],
    "sga": ["12496", "12654", "12834"],
    "ebit": ["7501", "7599", "7755"],
    "cfo": ["6995", "6930", "7041"],
    "other_investing": ["-126", "-93", "-80"],
    "cfi": ["-2385", "-2254", "-2312"],
}
# Apple 2021 other investing: -608 in the FY2021 10-K, -352 in the FY2022 one, -385 in FY2023.
APPLE_RESTATED = {"other_investing": {2021: "-385"}}

# Debt rows as the balance sheets print them (USD millions). Apple prints commercial paper and
# term debt twice (current, then non-current); Coca-Cola prints loans and notes payable, the
# current maturities of long-term debt and long-term debt. Short-term debt is not one printed
# row for either: the golden tests add the printed rows by hand.
APPLE_DEBT = {
    "commercial_paper": {2023: "5985", 2022: "9982", 2021: "6000", 2020: "4996", 2019: "5980"},
    "term_debt_current": {2023: "9822", 2022: "11128", 2021: "9613", 2020: "8773", 2019: "10260"},
    "term_debt_noncurrent": {2023: "95281", 2022: "98959", 2021: "109106", 2020: "98667",
                             2019: "91807"},
}
# Coca-Cola 2018 is the figure the FY2019 10-K prints (13,835 and 5,003); the FY2018 10-K printed
# 13,194 and 4,997. It is deliberately NOT in COCA_COLA_RESTATED: that mechanism looks only in the
# latest report (two years on), but a balance sheet carries two year-ends, so the 2018 column
# exists only in the FY2018 and FY2019 10-Ks. tests/test_golden_real.py pins the restatement
# (mark R and both values) on the engine side instead.
COCA_COLA_DEBT = {
    "loans_and_notes_payable": {2023: "4557", 2022: "2373", 2021: "3307", 2020: "2183",
                                2019: "10994", 2018: "13835", 2017: "13205"},
    "current_maturities": {2023: "1960", 2022: "399", 2021: "1338", 2020: "485", 2019: "4253",
                           2018: "5003", 2017: "3298"},
    "long_term_debt": {2024: "42375", 2023: "35547", 2022: "36377", 2021: "38116", 2020: "40125",
                       2019: "27516"},
    # Coca-Cola prints no total-liabilities row: its equity row is what the derived total uses
    "total_equity": {2023: "27480", 2022: "25826", 2021: "24860", 2020: "21284", 2019: "21098"},
}

# USD millions, fiscal years ended 31 January (fiscal 2023 = the year to 31-01-2023). Walmart Inc.
# Form 10-K. "Net sales" is the revenue the engine uses (total revenues add membership income).
WALMART = {
    "revenue": {2023: "605881", 2022: "567762", 2021: "555233", 2020: "519926", 2019: "510329"},
    "cost_of_sales": {2023: "463721", 2022: "429000", 2021: "420315", 2020: "394605",
                      2019: "385301"},
    "net_profit": {2023: "11292", 2022: "13940", 2021: "13706", 2020: "15201", 2019: "7179"},
    "net_profit_attrib": {2023: "11680", 2022: "13673", 2021: "13510", 2020: "14881",
                          2019: "6670"},
    "total_assets": {2023: "243197", 2022: "244860", 2021: "252496", 2020: "236495",
                     2019: "219295"},
    "equity_attrib": {2023: "76693", 2022: "83253", 2021: "80925", 2020: "74669", 2019: "72496"},
    "total_equity": {2023: "83754", 2022: "91891", 2021: "87531", 2020: "81552", 2019: "79634"},
    "temporary_equity": {2023: "237"},
    "cfo": {2023: "28841", 2022: "24181", 2021: "36074", 2020: "25255", 2019: "27753"},
    "capex_ppe": {2023: "-16857", 2022: "-13106", 2021: "-10264", 2020: "-10705", 2019: "-10344"},
    "da_total": {2023: "10945", 2022: "10658", 2021: "11152", 2020: "10987", 2019: "10678"},
}
# Printed as three rows: Walmart has no single short-term debt line, nor total liabilities.
WALMART_DEBT = {
    "st_borrowings_total": {2023: "372", 2022: "410", 2021: "224", 2020: "575", 2019: "5225"},
    "lt_debt_current": {2023: "4191", 2022: "2803", 2021: "3115", 2020: "5362", 2019: "1876"},
    "lt_debt": {2023: "34649", 2022: "34864", 2021: "41194", 2020: "43714", 2019: "43520"},
}
# 2019 is printed as capital leases (729, 6,683) and, in the same report, a dash on the finance
# lease rows: two concepts of the same rank with two values, resolved by an override in the test.
WALMART_LEASES = {
    "lease_current": {2020: "511", 2019: "729"},
    "lease_noncurrent": {2020: "4307", 2019: "6683"},
}
WALMART_CASH = {
    "cash_cf": {2023: "8841", 2022: "14834", 2021: "17788", 2020: "9515", 2019: "7756"},
    "net_change_cash": {2023: "-5993", 2022: "-4802", 2021: "10121", 2020: "1759"},
}
# The row that closes the cash roll in 2021 and 2022: cash moved to (from) assets held for sale.
WALMART_RECLASS = {"cash_reclassified_held_for_sale": {2022: "1848", 2021: "-1848"}}
# Diluted EPS as the latest report prints it (after the 3-for-1 split of February 2024) and as
# the reports before the split printed it (the engine divides these by 3).
WALMART_EPS = {2024: "1.91", 2023: "1.42", 2022: "1.62"}
WALMART_EPS_PRINTED = {2020: "5.19", 2019: "2.26"}

AAPL_CIK, KO_CIK, WMT_CIK = "320193", "21344", "104169"

# The row label each line carries in the statements, so a figure cannot be "found" in another
# row that happens to print the same number. (ticker, line) first, then the line alone.
ROW_LABELS = {
    ("KO", "net_profit"): r"^consolidated net income$",
    "commercial_paper": r"^commercial paper$",
    "term_debt_current": r"^term debt$",
    "term_debt_noncurrent": r"^term debt$",
    "loans_and_notes_payable": r"^loans and notes payable$",
    "current_maturities": r"^current maturities of long-term debt$",
    "long_term_debt": r"^long-term debt$",
    "total_equity": r"^total equity$",
    "revenue": r"^(total )?net (operating revenues|sales)$",
    "cost_of_sales": r"^total cost of sales$",
    "net_profit": r"^net income$",
    "net_profit_attrib": r"^net income attributable to shareowners",
    "total_assets": r"^total assets$",
    "total_liabilities": r"^total liabilities$",
    "equity_attrib": r"^total shareholders.? equity$",
    "cfo": r"^cash generated by operating activities$",
    "capex_ppe": r"^payments for acquisition of property, plant and equipment$",
    "eps_diluted": r"^diluted$",
    "gross_profit": r"^gross (margin|profit)$",
    "sga": r"^selling, general and administrative expenses$",
    "ebit": r"^operating income$",
    ("KO", "cost_of_sales"): r"^cost of goods sold$",
    ("KO", "cfo"): r"^net cash provided by operating activities$",
    ("KO", "other_investing"): r"^other investing activities$",
    ("KO", "cfi"): r"^net cash provided by \(used in\) investing activities$",
    ("AAPL", "other_investing"): r"^other$",
    ("WMT", "net_profit"): r"^consolidated net income$",
    ("WMT", "net_profit_attrib"): r"^consolidated net income attributable to walmart$",
    ("WMT", "cost_of_sales"): r"^cost of sales$",
    ("WMT", "equity_attrib"): r"^total walmart shareholders.? equity$",
    ("WMT", "temporary_equity"): r"^redeemable noncontrolling interest$",
    ("WMT", "cfo"): r"^net cash provided by operating activities$",
    ("WMT", "capex_ppe"): r"^payments for property and equipment$",
    ("WMT", "da_total"): r"^depreciation and amortization$",
    ("WMT", "st_borrowings_total"): r"^short-term borrowings$",
    ("WMT", "lt_debt_current"): r"^long-term debt due within one year$",
    ("WMT", "lt_debt"): r"^long-term debt$",
    ("WMT", "lease_current"):
        r"^(capital lease and financing|finance lease) obligations due within one year$",
    ("WMT", "lease_noncurrent"):
        r"^long-term (capital lease and financing|finance lease) obligations$",
    ("WMT", "cash_cf"): r"^cash, cash equivalents and restricted cash at end of year$",
    ("WMT", "net_change_cash"):
        r"^net increase \(decrease\) in cash, cash equivalents and restricted cash$",
    ("WMT", "cash_reclassified_held_for_sale"): r"^change in cash and cash equivalents reclassified",
    ("WMT", "eps_diluted"): r"^diluted net income per common share attributable to walmart$",
    ("WMT", "eps_diluted_as_printed"):
        r"^diluted net income per common share attributable to walmart$",
}

# The statement each line is read from, and the headings the verifier can find it under.
STATEMENT_KIND = {
    "revenue": "income", "cost_of_sales": "income", "gross_profit": "income", "sga": "income",
    "ebit": "income", "net_profit": "income", "net_profit_attrib": "income",
    "eps_diluted": "income",
    "total_assets": "balance", "total_liabilities": "balance", "equity_attrib": "balance",
    "cfo": "cash", "cfi": "cash", "capex_ppe": "cash", "other_investing": "cash",
}
STATEMENT_KIND.update({
    "commercial_paper": "balance", "term_debt_current": "balance",
    "term_debt_noncurrent": "balance", "loans_and_notes_payable": "balance",
    "current_maturities": "balance", "long_term_debt": "balance", "total_equity": "balance",
})
STATEMENT_KIND.update({  # Walmart (task 16): the lines the Apple and Coca-Cola tables did not bring
    "total_equity": "balance", "temporary_equity": "balance", "st_borrowings_total": "balance",
    "lt_debt_current": "balance", "lt_debt": "balance", "lease_current": "balance",
    "lease_noncurrent": "balance",
    "da_total": "cash", "cash_cf": "cash", "net_change_cash": "cash",
    "cash_reclassified_held_for_sale": "cash",
    "eps_diluted_as_printed": "income",
})
STATEMENT_HEADINGS = {
    # Case-insensitive and open at both ends: Walmart and Micron print "Consolidated Statements of
    # Income" in mixed case, and a 10-Q "CONDENSED CONSOLIDATED STATEMENTS OF OPERATIONS (Unaudited)".
    # "...OF COMPREHENSIVE INCOME" and "...OF STOCKHOLDERS EQUITY" still do not match.
    "income": r"(?i)CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME|EARNINGS)",
    "balance": r"(?i)CONSOLIDATED BALANCE SHEETS?",
    "cash": r"(?i)CONSOLIDATED STATEMENTS? OF CASH FLOWS",
}


class Cell:
    def __init__(self, ticker: str, cik: str, line: str, year: int, value: str, per_share: bool,
                 restated: bool = False):
        self.ticker, self.cik, self.line, self.year = ticker, cik, line, year
        self.value, self.per_share, self.restated = value, per_share, restated

    @property
    def offsets(self) -> tuple[int, ...]:
        """Which 10-Ks to look in, as years after the fiscal year: a restated figure is only
        right in the latest report (two years on), never in the original."""
        return (2,) if self.restated else (0, 1, 2)

    @property
    def key(self) -> tuple[str, str, int]:
        return self.ticker, self.line, self.year

    @property
    def row_label(self) -> str:
        return ROW_LABELS.get((self.ticker, self.line)) or ROW_LABELS[self.line]

    @property
    def statement_heading(self) -> str:
        return STATEMENT_HEADINGS[STATEMENT_KIND[self.line]]

    def printed(self) -> str:
        """The figure as the statement prints it (no sign, thousands separators)."""
        number = Decimal(self.value.lstrip("-"))
        return str(number) if self.per_share else f"{int(number):,}"


def cells() -> Iterator[Cell]:
    for table in (APPLE, APPLE_DEBT):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("AAPL", AAPL_CIK, line, year, value, False)
    for year, value in APPLE_EPS.items():
        yield Cell("AAPL", AAPL_CIK, "eps_diluted", year, value, True)
    for table in (COCA_COLA, COCA_COLA_DEBT):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("KO", KO_CIK, line, year, value, False)
    for line, by_year in COCA_COLA_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("KO", KO_CIK, line, year, value, False, restated=True)
    for line, by_year in APPLE_RESTATED.items():
        for year, value in by_year.items():
            yield Cell("AAPL", AAPL_CIK, line, year, value, False, restated=True)
    for table in (WALMART, WALMART_DEBT, WALMART_LEASES, WALMART_CASH, WALMART_RECLASS):
        for line, by_year in table.items():
            for year, value in by_year.items():
                yield Cell("WMT", WMT_CIK, line, year, value, False)
    for line, by_year in (("eps_diluted", WALMART_EPS), ("eps_diluted_as_printed", WALMART_EPS_PRINTED)):
        for year, value in by_year.items():
            yield Cell("WMT", WMT_CIK, line, year, value, True)
