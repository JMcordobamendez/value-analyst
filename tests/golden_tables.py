"""The expected golden tables: figures as printed in each company's 10-K, never engine output.

If a golden test fails, the first suspect is the mapping or the engine; change a number here only
after re-reading it in the filing. ``tools/verify_golden_sources.py`` re-reads every cell in the
filing it came from and writes tests/golden/SOURCES.md.
"""

from __future__ import annotations

from collections.abc import Iterator
from decimal import Decimal

from valor.sec.client import Filing, Submissions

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
# Apple goodwill, FY2017 only (the one year the filing tags it): 5,717 in the FY2017 10-K, read as
# the "Goodwill" row. tests/test_golden_real.py pins the engine side.
APPLE_GOODWILL = {"goodwill": {2017: "5717"}}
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

# The last annual report each company with a quarterly golden builds its last twelve months on
# (USD millions): Apple's FY2025 (to 27-09-2025), Coca-Cola's FY2025 (to 31-12-2025) and Walmart's
# fiscal 2026 (to 31-01-2026). Walmart prints no gross profit: it is revenue less cost of sales.
APPLE_FY2025 = {
    "revenue": {2025: "416161"}, "gross_profit": {2025: "195201"}, "ebit": {2025: "133050"},
    "net_profit_attrib": {2025: "112010"}, "cfo": {2025: "111482"}, "capex_ppe": {2025: "-12715"},
    "total_current_assets": {2025: "147957"}, "total_current_liabilities": {2025: "165631"},
    "lt_debt": {2025: "78328"},
}
# Diluted EPS of the last two years (the FY2025 10-K prints 7.46, 6.08 and 6.13): the Graham PER
# averages three years, and APPLE_EPS holds 2019-2023.
APPLE_EPS_RECENT = {2025: "7.46", 2024: "6.08"}
KO_FY2025 = {
    "revenue": {2025: "47941"}, "gross_profit": {2025: "29544"}, "ebit": {2025: "13762"},
    "net_profit_attrib": {2025: "13107"}, "cfo": {2025: "7408"}, "capex_ppe": {2025: "-2112"},
}
WALMART_FY2026 = {
    "revenue": {2026: "706413"}, "cost_of_sales": {2026: "535395"}, "ebit": {2026: "29825"},
    "net_profit_attrib": {2026: "21893"}, "cfo": {2026: "41565"}, "capex_ppe": {2026: "-26642"},
}

# The quarterly reports (10-Q) of the latest period, as printed (USD millions). Per report and
# line, the printed columns from left to right: the key says what the column is ("3M" the quarter,
# "9M" the year to date, "prior" the same period a year before, "end" the balance sheet date), so
# the position in the dict IS the column of the statement. Cash flows are year to date only: the
# quarter is the difference of two reports (Apple's second quarter, Walmart's first, below).
INTERIM = {
    ("AAPL", "2026-06-27"): {
        "revenue": {"3M": "109417", "3M prior": "94036", "9M": "364357", "9M prior": "313695"},
        "gross_profit": {"3M": "54770", "3M prior": "43718", "9M": "178782", "9M prior": "146860"},
        "ebit": {"3M": "35695", "3M prior": "28202", "9M": "122432", "9M prior": "100623"},
        "net_profit_attrib": {"3M": "29789", "3M prior": "23434", "9M": "101464",
                              "9M prior": "84544"},
        "cfo": {"9M": "116996", "9M prior": "81754"},
        "capex_ppe": {"9M": "-6799", "9M prior": "-9473"},
        "total_assets": {"end": "383266"},
    },
    ("AAPL", "2026-03-28"): {
        "cfo": {"6M": "82627", "6M prior": "53887"},
        "capex_ppe": {"6M": "-4344", "6M prior": "-6011"},
    },
    ("WMT", "2026-07-31"): {
        "revenue": {"3M": "186100", "3M prior": "175750", "6M": "361784", "6M prior": "339731"},
        "cost_of_sales": {"3M": "138804", "3M prior": "132771", "6M": "271862",
                          "6M prior": "257074"},
        "ebit": {"3M": "9383", "3M prior": "7286", "6M": "16876", "6M prior": "14421"},
        "net_profit_attrib": {"3M": "6366", "3M prior": "7026", "6M": "11696",
                              "6M prior": "11513"},
        "cfo": {"6M": "19710", "6M prior": "18352"},
        "capex_ppe": {"6M": "-14181", "6M prior": "-11409"},
        "total_assets": {"end": "293914"},
    },
    ("WMT", "2026-04-30"): {
        "cfo": {"3M": "4738", "3M prior": "5411"},
        "capex_ppe": {"3M": "-6684", "3M prior": "-4986"},
    },
    ("KO", "2026-04-03"): {
        "revenue": {"3M": "12472", "3M prior": "11129"},
        "gross_profit": {"3M": "7852", "3M prior": "6966"},
        "ebit": {"3M": "4359", "3M prior": "3659"},
        "net_profit_attrib": {"3M": "3924", "3M prior": "3330"},
        "cfo": {"3M": "2021", "3M prior": "-5202"},
        "capex_ppe": {"3M": "-266", "3M prior": "-309"},
        "total_assets": {"end": "104217"},
    },
}
CIKS = {"AAPL": "320193", "KO": "21344", "WMT": "104169"}

AAPL_CIK, KO_CIK, WMT_CIK = "320193", "21344", "104169"
# USD millions, fiscal years ended around 1 September (fiscal 2023 = the year to 31-08-2023).
# Micron Technology Form 10-K: a memory-chip cycle, with a loss in fiscal 2023. The income tax
# is printed in parentheses (a provision); "Current debt" and "Long-term debt" already hold the
# finance leases; the pre-tax profit has no printed label (its row is checked in the test).
# Each figure was read from the frozen SEC company facts as filed (latest 10-K per period), never
# from the engine, and is re-read in the filing by tools/verify_golden_sources.py (2024-2026 too).
MICRON = {
    "revenue": {2023: "15540", 2022: "30758", 2021: "27705", 2020: "21435", 2019: "23406"},
    "cost_of_sales": {2023: "16956", 2022: "16860", 2021: "17282", 2020: "14883", 2019: "12704"},
    "gross_profit": {2023: "-1416", 2022: "13898", 2021: "10423", 2020: "6552", 2019: "10702"},
    "ebit": {2026: "99340", 2025: "9770", 2024: "1304", 2023: "-5745", 2022: "9702", 2021: "6283",
             2020: "3003", 2019: "7376"},
    "income_tax": {2026: "14761", 2025: "1124", 2024: "451", 2023: "177", 2022: "888", 2021: "394"},
    "net_profit": {2023: "-5833", 2022: "8687", 2021: "5861", 2020: "2710", 2019: "6358"},
    "net_profit_attrib": {2021: "5861", 2020: "2687", 2019: "6313"},
    "total_assets": {2023: "64254", 2022: "66283", 2021: "58849", 2020: "53678", 2019: "48887"},
    "total_current_assets": {2023: "21244", 2022: "21781", 2021: "19907", 2020: "17965",
                             2019: "16503"},
    "total_current_liabilities": {2023: "4765", 2022: "7539", 2021: "6424", 2020: "6635",
                                  2019: "6390"},
    "cash": {2026: "38364", 2025: "9642", 2024: "7041", 2023: "8577", 2022: "8262", 2021: "7763",
             2020: "7624", 2019: "7152"},
    "marketable_current": {2026: "5070", 2025: "665", 2024: "1065", 2023: "1017", 2022: "1069", 2021: "870",
                           2020: "518", 2019: "803"},
    "ppe_net": {2023: "37928", 2022: "38549", 2021: "33213", 2020: "31031", 2019: "28240"},
    "st_debt": {2026: "491", 2025: "560", 2024: "431", 2023: "278", 2022: "103", 2021: "155", 2020: "270",
                2019: "1310"},
    "lt_debt": {2026: "4688", 2025: "14017", 2024: "12966", 2023: "13052", 2022: "6803", 2021: "6621",
                2020: "6373", 2019: "4541"},
    "equity_attrib": {2026: "138378", 2025: "54165", 2024: "45131", 2023: "44120", 2022: "49907",
                      2021: "43933", 2020: "38996", 2019: "35881"},
    "cfo": {2023: "1559", 2022: "15181", 2021: "12468", 2020: "8306", 2019: "13189"},
    "capex_ppe": {2023: "-7676", 2022: "-12067", 2021: "-10030", 2020: "-8223", 2019: "-9780"},
    "da_total": {2023: "7756", 2022: "7116", 2021: "6214", 2020: "5650", 2019: "5424"},
    "sbc": {2023: "596", 2022: "514", 2021: "378", 2020: "328", 2019: "243"},
}
MICRON_EPS = {2023: "-5.34", 2022: "7.75", 2021: "5.14", 2020: "2.37", 2019: "5.51"}
# Printed in the notes, not in the three statements (the verifier does not read them): the
# "Cash flows used for financing activities - Finance leases" of the lease note (2020: its own 10-K).
MICRON_LEASE_PRINCIPAL = {2023: 109, 2022: 103, 2021: 85, 2020: 248}
# The rows printed under the operating income in the income statement (USD millions), for 2021-2023:
# interest income, interest expense, other non-operating income (expense); the pre-tax profit
# (-5,658; 9,571; 6,218) is the unlabelled row below them. 2024-2026 too (the pre-tax profit is
# 1,240; 9,654; 99,671), read from the frozen company facts (InvestmentIncomeNet,
# InterestExpenseNonoperating, OtherNonoperatingIncomeExpense). No verifier table reads this
# table for any year: it is checked by the sum and by the stored company facts only.
MICRON_BELOW_EBIT = {
    2026: (1084, -106, -647, 99671), 2025: (496, -477, -135, 9654), 2024: (529, -562, -31, 1240),
    2023: (468, -388, 7, -5658), 2022: (96, -189, -38, 9571), 2021: (37, -183, 81, 6218)}
# "Depreciation expense was $7.67 billion, $7.03 billion, and $6.13 billion for 2023, 2022, and
# 2021" (5.57 for 2020), in the property, plant and equipment note: the floor of the maintenance capex.
MICRON_DEPRECIATION = {2023: 7670, 2022: 7030, 2021: 6130, 2020: 5570}

# Fiscal 2023-2026 (USD millions) for the ROIC of the years after the loss: the cells of ``MICRON``
# (verified in the filing) under the names the ROIC test uses, plus the pre-tax profit of
# ``MICRON_BELOW_EBIT`` (no row of its own in SOURCES.md).
_LATE_LINES = dict(equity="equity_attrib", st_debt="st_debt", lt_debt="lt_debt", cash="cash",
                   marketable="marketable_current", ebit="ebit", tax="income_tax")
MICRON_LATE = {year: {**{name: int(MICRON[line][year]) for name, line in _LATE_LINES.items()},
                      "pretax": MICRON_BELOW_EBIT[year][3]} for year in (2023, 2024, 2025, 2026)}
# Depreciation of the property, plant and equipment (note), 2024-2026: frozen company facts, not
# re-read in the 10-K (a note figure, like MICRON_DEPRECIATION).
MICRON_DEPRECIATION_LATE = {2024: 7700, 2025: 8280, 2026: 9420}

AAPL_CIK, KO_CIK, WMT_CIK, MU_CIK = "320193", "21344", "104169", "723125"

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
    ("KO", "cfo"): r"^net cash provided by (\(used in\) )?operating activities$",
    ("KO", "capex_ppe"): r"^purchases of property, plant and equipment$",
    ("AAPL", "net_profit_attrib"): r"^net income$",
    ("AAPL", "lt_debt"): r"^term debt$",
    "goodwill": r"^goodwill$",
    "total_current_assets": r"^total current assets$",
    "total_current_liabilities": r"^total current liabilities$",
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
    ("MU", "revenue"): r"^revenue$",
    ("MU", "cost_of_sales"): r"^cost of goods sold$",
    ("MU", "ebit"): r"^operating income( \(loss\))?$",
    ("MU", "income_tax"): r"^income tax \(provision\) benefit$",
    ("MU", "net_profit"): r"^net income( \(loss\))?$",
    ("MU", "net_profit_attrib"): r"^net income attributable to micron$",
    ("MU", "total_current_assets"): r"^total current assets$",
    ("MU", "total_current_liabilities"): r"^total current liabilities$",
    ("MU", "cash"): r"^cash and (cash )?equivalents$",  # "cash and cash equivalents" from FY2025
    ("MU", "marketable_current"): r"^short-term investments$",
    ("MU", "ppe_net"): r"^property, plant, and equipment(, net)?$",
    ("MU", "st_debt"): r"^current debt$",
    ("MU", "lt_debt"): r"^long-term debt$",
    ("MU", "equity_attrib"): r"^total (micron shareholders.? )?equity$",
    ("MU", "cfo"): r"^net cash provided by operating activities$",
    ("MU", "capex_ppe"): r"^expenditures for property, plant, and equipment$",
    ("MU", "da_total"): r"^depreciation expense and amortization of intangible assets$",
    ("MU", "sbc"): r"^stock-based compensation$",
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
    "goodwill": "balance",
})
STATEMENT_KIND.update({  # Walmart (task 16): the lines the Apple and Coca-Cola tables did not bring
    "temporary_equity": "balance", "st_borrowings_total": "balance",
    "lt_debt_current": "balance", "lt_debt": "balance", "lease_current": "balance",
    "lease_noncurrent": "balance",
    "da_total": "cash", "cash_cf": "cash", "net_change_cash": "cash",
    "cash_reclassified_held_for_sale": "cash",
    "eps_diluted_as_printed": "income",
})
STATEMENT_KIND.update({  # Micron (task 17): the lines the earlier tables did not bring
    "income_tax": "income", "sbc": "cash",
    "total_current_assets": "balance", "total_current_liabilities": "balance",
    "cash": "balance", "marketable_current": "balance", "ppe_net": "balance",
    "st_debt": "balance",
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
    """One printed figure. An annual cell lives in a 10-K; a quarterly one (``period_end``,
    ``column`` in its statement and ``tag`` naming the column) in the 10-Q of that period."""

    def __init__(self, ticker: str, cik: str, line: str, year: int, value: str, per_share: bool,
                 restated: bool = False, *, period_end: str | None = None,
                 column: int | None = None, tag: str | None = None):
        self.ticker, self.cik, self.line, self.year = ticker, cik, line, year
        self.value, self.per_share, self.restated = value, per_share, restated
        self.period_end, self.column, self.tag = period_end, column, tag

    def candidates(self, sub: Submissions) -> list[tuple[Filing, int]]:
        """The filings to look the figure in, each with the column to read there."""
        if self.period_end is not None:
            assert self.column is not None, self.key
            return [(f, self.column) for f in sub.filings
                    if f.form == "10-Q" and f.report_date
                    and f.report_date.isoformat() == self.period_end]
        return [(f, offset) for offset in self.offsets for f in sub.annual_filings()
                if f.report_date and f.report_date.year == self.year + offset]

    @property
    def offsets(self) -> tuple[int, ...]:
        """Which 10-Ks to look in, as years after the fiscal year: a restated figure is only
        right in the latest report (two years on), never in the original."""
        return (2,) if self.restated else (0, 1, 2)

    @property
    def key(self) -> tuple[str, str, int]:
        line = f"{self.line}@{self.period_end}/{self.tag}" if self.period_end else self.line
        return self.ticker, line, self.year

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
    for table in (APPLE, APPLE_DEBT, APPLE_GOODWILL):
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
    for year, value in APPLE_EPS_RECENT.items():
        yield Cell("AAPL", AAPL_CIK, "eps_diluted", year, value, True)
    for ticker, base in (("AAPL", APPLE_FY2025), ("KO", KO_FY2025), ("WMT", WALMART_FY2026)):
        for line, by_year in base.items():
            for year, value in by_year.items():
                yield Cell(ticker, CIKS[ticker], line, year, value, False)
    for (ticker, end), by_line in INTERIM.items():
        for line, by_tag in by_line.items():
            for column, (tag, value) in enumerate(by_tag.items()):
                yield Cell(ticker, CIKS[ticker], line, int(end[:4]), value, False,
                           period_end=end, column=column, tag=tag)
    for line, by_year in MICRON.items():
        for year, value in by_year.items():
            yield Cell("MU", MU_CIK, line, year, value, False)
    for year, value in MICRON_EPS.items():
        yield Cell("MU", MU_CIK, "eps_diluted", year, value, True)
