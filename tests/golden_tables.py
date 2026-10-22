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

AAPL_CIK, KO_CIK = "320193", "21344"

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
STATEMENT_HEADINGS = {
    "income": r"^CONSOLIDATED STATEMENTS? OF (OPERATIONS|INCOME|EARNINGS)$",
    "balance": r"^CONSOLIDATED BALANCE SHEETS?$",
    "cash": r"^CONSOLIDATED STATEMENTS? OF CASH FLOWS$",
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
