# PDF golden sources

Every figure of the frozen PDF extracts that the PDF golden tests compare with the engine
(`tests/test_pdf_import_golden.py`, `test_the_hand_checked_figures_are_the_engines`), with the report, the
page and the printed row it was read in. The rows were written by an independent reader from the page
images alone (`valor pdf-rasterise`, 200 dpi), without seeing the candidates files (Plan 6, Task 18b). A row
is never edited to make the engine pass: a difference is a finding. **The twelve Pluxee rows are the
exception to the independent reader**: they were written by the same hand that wrote the Pluxee candidates
files (Plan 7, Task 10), from the page images; their figures also equal the engine's ESEF figures, which are
independent of that reader.

**Checked.** `ESEF hand-checked` is a row equal to a row of `tests/golden/esef/SOURCES.md`, which Josemi
checked by hand against the published report (Plan 5, Task 21). **The `pending Josemi` rows await Josemi's
hand-check against the PDF.**

Values in millions of the reporting currency (Inditex EUR, Nestlé CHF, Diageo USD, Pluxee EUR), with commas between
thousands, and with the sign the engine stores: an outflow is negative (capex), a cost is positive
(`dep_rou`, `lease_interest`, `dep_ppe`), whatever brackets the page prints. `FY` is the engine's fiscal year:
Inditex's year ends on 31 January of the next calendar year (`2018` = the year to 31/01/2019), Diageo's on
30 June, Nestlé's on 31 December, Pluxee's on 31 August (`2024` = the year to 31/08/2024). `Page` is the page of the extract, then the page printed on it; a
comparative column says so in `Printed row`.

What the reader was unsure of, and the rows left out (docs/decisions/0011-pdf-import.md, «The hand-checked
figures»):

- **Left out, combined lines.** Inditex `interest_expense_debt` read as «Finance costs» (mainly interest on
  financial assets and liabilities, not the debt alone); Diageo `capex_ppe` read as «Purchase of property,
  plant and equipment and computer software» (software included).
- **Left out, the alternate of an ambiguous pair.** Diageo revenue «Net sales» (kept: «Sales», as its ESEF
  tags it); Diageo ebit «Operating profit/(loss) before exceptional items» of note 2 (kept: the income
  statement's «Operating profit»); Nestlé ebit «Trading operating profit» (kept: «Operating profit»).
- **One row of a figure printed twice.** Inditex `lease_interest`, printed unsigned in the leases note and
  bracketed in the finance-result note: one row, with the engine's sign.
- **Unsure, kept as pending.** Inditex and Diageo `dep_ppe` (the Total column of a dense PP&E roll-forward;
  at Diageo the right-of-use assets are part of PP&E, and the page does not say whether the charge holds
  their depreciation); Nestlé `capex_ppe` («Capital expenditure», which the row refers to note 8, PP&E).

| Company | Line | FY | Value | Report | Page | Printed row | Checked |
|---|---|---|---|---|---|---|---|
| INDITEX | revenue | 2018 | 26,145 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | Net sales | pending Josemi |
| INDITEX | revenue | 2017 | 25,336 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | Net sales (comparative) | pending Josemi |
| INDITEX | ebit | 2018 | 4,357 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | NET OPERATING PROFIT (EBIT) | pending Josemi |
| INDITEX | ebit | 2017 | 4,314 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | NET OPERATING PROFIT (EBIT) (comparative) | pending Josemi |
| INDITEX | net_profit_attrib | 2018 | 3,444 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | NET PROFIT ATTRIBUTABLE TO THE PARENT | pending Josemi |
| INDITEX | net_profit_attrib | 2017 | 3,368 | Inditex annual report 2018, extract `2018-annual.pdf` | 2 (printed 311) | NET PROFIT ATTRIBUTABLE TO THE PARENT (comparative) | pending Josemi |
| INDITEX | total_assets | 2018 | 21,684 | Inditex annual report 2018, extract `2018-annual.pdf` | 3 (printed 312) | TOTAL ASSETS | pending Josemi |
| INDITEX | total_assets | 2017 | 20,231 | Inditex annual report 2018, extract `2018-annual.pdf` | 3 (printed 312) | TOTAL ASSETS (comparative) | pending Josemi |
| INDITEX | total_equity | 2018 | 14,682 | Inditex annual report 2018, extract `2018-annual.pdf` | 3 (printed 312) | EQUITY | pending Josemi |
| INDITEX | total_equity | 2017 | 13,522 | Inditex annual report 2018, extract `2018-annual.pdf` | 3 (printed 312) | EQUITY (comparative) | pending Josemi |
| INDITEX | cfo | 2018 | 4,029 | Inditex annual report 2018, extract `2018-annual.pdf` | 4 (printed 313) | Cash flows from operating activities | pending Josemi |
| INDITEX | cfo | 2017 | 3,961 | Inditex annual report 2018, extract `2018-annual.pdf` | 4 (printed 313) | Cash flows from operating activities (comparative) | pending Josemi |
| INDITEX | capex_ppe | 2018 | -1,391 | Inditex annual report 2018, extract `2018-annual.pdf` | 4 (printed 313) | Payments relating to investments in property, plant and equipment | pending Josemi |
| INDITEX | capex_ppe | 2017 | -1,589 | Inditex annual report 2018, extract `2018-annual.pdf` | 4 (printed 313) | Payments relating to investments in property, plant and equipment (comparative) | pending Josemi |
| INDITEX | dep_ppe | 2018 | 1,048 | Inditex annual report 2018, extract `2018-annual.pdf` | 8 (printed 334) | Depreciation charge for the year (Note 7) | pending Josemi |
| INDITEX | dep_ppe | 2017 | 966 | Inditex annual report 2018, extract `2018-annual.pdf` | 8 (printed 334) | Depreciation charge for the year (comparative) | pending Josemi |
| INDITEX | revenue | 2019 | 28,286 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | Net sales | pending Josemi |
| INDITEX | revenue | 2018 | 26,145 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | Net sales (comparative) | pending Josemi |
| INDITEX | ebit | 2019 | 4,772 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | NET OPERATING PROFIT (EBIT) | pending Josemi |
| INDITEX | ebit | 2018 | 4,357 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | NET OPERATING PROFIT (EBIT) (comparative) | pending Josemi |
| INDITEX | net_profit_attrib | 2019 | 3,639 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | NET PROFIT ATTRIBUTABLE TO THE PARENT | pending Josemi |
| INDITEX | net_profit_attrib | 2018 | 3,444 | Inditex annual report 2019, extract `2019-annual.pdf` | 1 (printed 345) | NET PROFIT ATTRIBUTABLE TO THE PARENT (comparative) | pending Josemi |
| INDITEX | total_assets | 2019 | 28,391 | Inditex annual report 2019, extract `2019-annual.pdf` | 2 (printed 346) | TOTAL ASSETS | pending Josemi |
| INDITEX | total_assets | 2018 | 21,684 | Inditex annual report 2019, extract `2019-annual.pdf` | 2 (printed 346) | TOTAL ASSETS (comparative) | pending Josemi |
| INDITEX | total_equity | 2019 | 14,949 | Inditex annual report 2019, extract `2019-annual.pdf` | 2 (printed 346) | EQUITY | pending Josemi |
| INDITEX | total_equity | 2018 | 14,682 | Inditex annual report 2019, extract `2019-annual.pdf` | 2 (printed 346) | EQUITY (comparative) | pending Josemi |
| INDITEX | cfo | 2019 | 6,900 | Inditex annual report 2019, extract `2019-annual.pdf` | 3 (printed 347) | CASH FLOWS FROM OPERATING ACTIVITIES | pending Josemi |
| INDITEX | cfo | 2018 | 4,029 | Inditex annual report 2019, extract `2019-annual.pdf` | 3 (printed 347) | CASH FLOWS FROM OPERATING ACTIVITIES (comparative) | pending Josemi |
| INDITEX | capex_ppe | 2019 | -914 | Inditex annual report 2019, extract `2019-annual.pdf` | 3 (printed 347) | Payments relating to investments in property, plant and equipment | pending Josemi |
| INDITEX | capex_ppe | 2018 | -1,391 | Inditex annual report 2019, extract `2019-annual.pdf` | 3 (printed 347) | Payments relating to investments in property, plant and equipment (comparative) | pending Josemi |
| INDITEX | dep_ppe | 2019 | 1,144 | Inditex annual report 2019, extract `2019-annual.pdf` | 7 (printed 369) | Depreciation charge for the year (Note 7) | pending Josemi |
| INDITEX | dep_ppe | 2018 | 1,048 | Inditex annual report 2019, extract `2019-annual.pdf` | 7 (printed 369) | Depreciation charge for the year (comparative) | pending Josemi |
| INDITEX | dep_rou | 2019 | 1,521 | Inditex annual report 2019, extract `2019-annual.pdf` | 10 (printed 372) | Amortisation Right of Use (Note 7) | pending Josemi |
| INDITEX | lease_interest | 2019 | 142 | Inditex annual report 2019, extract `2019-annual.pdf` | 10 (printed 372) | Lease finance cost (Note 8) | pending Josemi |
| INDITEX | revenue | 2024 | 38,632 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | Net sales | ESEF hand-checked |
| INDITEX | revenue | 2023 | 35,947 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | Net sales (comparative) | pending Josemi |
| INDITEX | ebit | 2024 | 7,554 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | NET OPERATING PROFIT (EBIT) | ESEF hand-checked |
| INDITEX | ebit | 2023 | 6,809 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | NET OPERATING PROFIT (EBIT) (comparative) | pending Josemi |
| INDITEX | net_profit_attrib | 2024 | 5,866 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT | ESEF hand-checked |
| INDITEX | net_profit_attrib | 2023 | 5,381 | Inditex annual report 2024, extract `2024-annual.pdf` | 3 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT (comparative) | pending Josemi |
| INDITEX | total_assets | 2024 | 34,714 | Inditex annual report 2024, extract `2024-annual.pdf` | 5 (printed 22) | TOTAL ASSETS | ESEF hand-checked |
| INDITEX | total_assets | 2023 | 32,735 | Inditex annual report 2024, extract `2024-annual.pdf` | 5 (printed 22) | TOTAL ASSETS (comparative) | pending Josemi |
| INDITEX | total_equity | 2024 | 19,676 | Inditex annual report 2024, extract `2024-annual.pdf` | 5 (printed 22) | EQUITY | ESEF hand-checked |
| INDITEX | total_equity | 2023 | 18,672 | Inditex annual report 2024, extract `2024-annual.pdf` | 5 (printed 22) | EQUITY (comparative) | pending Josemi |
| INDITEX | cfo | 2024 | 9,288 | Inditex annual report 2024, extract `2024-annual.pdf` | 7 (printed 24) | Cash flows from operating activities | ESEF hand-checked |
| INDITEX | cfo | 2023 | 8,667 | Inditex annual report 2024, extract `2024-annual.pdf` | 7 (printed 24) | Cash flows from operating activities (comparative) | pending Josemi |
| INDITEX | capex_ppe | 2024 | -2,207 | Inditex annual report 2024, extract `2024-annual.pdf` | 7 (printed 24) | Payments relating to investments in property, plant and equipment | ESEF hand-checked |
| INDITEX | capex_ppe | 2023 | -1,399 | Inditex annual report 2024, extract `2024-annual.pdf` | 7 (printed 24) | Payments relating to investments in property, plant and equipment (comparative) | pending Josemi |
| INDITEX | dep_ppe | 2024 | 921 | Inditex annual report 2024, extract `2024-annual.pdf` | 10 (printed 46) | Depreciation charge for the year (Note 8) | pending Josemi |
| INDITEX | dep_ppe | 2023 | 1,028 | Inditex annual report 2024, extract `2024-annual.pdf` | 10 (printed 46) | Depreciation charge for the year (Note 8) (comparative) | pending Josemi |
| INDITEX | dep_rou | 2024 | 1,536 | Inditex annual report 2024, extract `2024-annual.pdf` | 12 (printed 48) | Amortisation charge on right of use (Note 8) | pending Josemi |
| INDITEX | dep_rou | 2023 | 1,483 | Inditex annual report 2024, extract `2024-annual.pdf` | 12 (printed 48) | Amortisation charge on right of use (Note 8) (comparative) | pending Josemi |
| INDITEX | lease_interest | 2024 | 223 | Inditex annual report 2024, extract `2024-annual.pdf` | 12 (printed 48) | Lease liabilities interest expenses (Note 9) | pending Josemi |
| INDITEX | lease_interest | 2023 | 196 | Inditex annual report 2024, extract `2024-annual.pdf` | 12 (printed 48) | Lease liabilities interest expenses (Note 9) (comparative) | pending Josemi |
| INDITEX | revenue | 2025 | 39,864 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | Net sales | ESEF hand-checked |
| INDITEX | revenue | 2024 | 38,632 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | Net sales (comparative) | ESEF hand-checked |
| INDITEX | ebit | 2025 | 7,997 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | NET OPERATING PROFIT (EBIT) | ESEF hand-checked |
| INDITEX | ebit | 2024 | 7,554 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | NET OPERATING PROFIT (EBIT) (comparative) | ESEF hand-checked |
| INDITEX | net_profit_attrib | 2025 | 6,220 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT | ESEF hand-checked |
| INDITEX | net_profit_attrib | 2024 | 5,866 | Inditex annual report 2025, extract `2025-annual.pdf` | 3 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT (comparative) | ESEF hand-checked |
| INDITEX | total_assets | 2025 | 35,638 | Inditex annual report 2025, extract `2025-annual.pdf` | 5 (printed 22) | TOTAL ASSETS | ESEF hand-checked |
| INDITEX | total_assets | 2024 | 34,714 | Inditex annual report 2025, extract `2025-annual.pdf` | 5 (printed 22) | TOTAL ASSETS (comparative) | ESEF hand-checked |
| INDITEX | total_equity | 2025 | 20,395 | Inditex annual report 2025, extract `2025-annual.pdf` | 5 (printed 22) | EQUITY | ESEF hand-checked |
| INDITEX | total_equity | 2024 | 19,676 | Inditex annual report 2025, extract `2025-annual.pdf` | 5 (printed 22) | EQUITY (comparative) | ESEF hand-checked |
| INDITEX | cfo | 2025 | 9,232 | Inditex annual report 2025, extract `2025-annual.pdf` | 7 (printed 24) | Cash flows from operating activities | ESEF hand-checked |
| INDITEX | cfo | 2024 | 9,288 | Inditex annual report 2025, extract `2025-annual.pdf` | 7 (printed 24) | Cash flows from operating activities (comparative) | ESEF hand-checked |
| INDITEX | capex_ppe | 2025 | -2,193 | Inditex annual report 2025, extract `2025-annual.pdf` | 7 (printed 24) | Payments relating to investments in property, plant and equipment | ESEF hand-checked |
| INDITEX | capex_ppe | 2024 | -2,207 | Inditex annual report 2025, extract `2025-annual.pdf` | 7 (printed 24) | Payments relating to investments in property, plant and equipment (comparative) | ESEF hand-checked |
| INDITEX | dep_ppe | 2025 | 984 | Inditex annual report 2025, extract `2025-annual.pdf` | 10 (printed 47) | Depreciation charge for the year (Note 8) | pending Josemi |
| INDITEX | dep_ppe | 2024 | 921 | Inditex annual report 2025, extract `2025-annual.pdf` | 10 (printed 47) | Depreciation charge for the year (Note 8) (comparative) | pending Josemi |
| INDITEX | dep_rou | 2025 | 1,596 | Inditex annual report 2025, extract `2025-annual.pdf` | 12 (printed 49) | Amortisation charge on right of use (Note 8) | pending Josemi |
| INDITEX | dep_rou | 2024 | 1,536 | Inditex annual report 2025, extract `2025-annual.pdf` | 12 (printed 49) | Amortisation charge on right of use (Note 8) (comparative) | pending Josemi |
| INDITEX | lease_interest | 2025 | 215 | Inditex annual report 2025, extract `2025-annual.pdf` | 12 (printed 49) | Lease liabilities interest expenses (Note 9) | pending Josemi |
| INDITEX | lease_interest | 2024 | 223 | Inditex annual report 2025, extract `2025-annual.pdf` | 12 (printed 49) | Lease liabilities interest expenses (Note 9) (comparative) | pending Josemi |
| NESTLE | revenue | 2022 | 94,424 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | Sales | pending Josemi |
| NESTLE | revenue | 2021 | 87,088 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | Sales (comparative) | pending Josemi |
| NESTLE | ebit | 2022 | 12,326 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | Operating profit | pending Josemi |
| NESTLE | ebit | 2021 | 11,679 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | Operating profit (comparative) | pending Josemi |
| NESTLE | net_profit_attrib | 2022 | 9,270 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | of which attributable to shareholders of the parent (Net profit) | pending Josemi |
| NESTLE | net_profit_attrib | 2021 | 16,905 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 2 (printed 72) | of which attributable to shareholders of the parent (Net profit) (comparative) | pending Josemi |
| NESTLE | total_assets | 2022 | 135,182 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 3 (printed 74) | Total assets | pending Josemi |
| NESTLE | total_assets | 2021 | 139,142 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 3 (printed 74) | Total assets (comparative) | pending Josemi |
| NESTLE | total_equity | 2022 | 42,792 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 4 (printed 75) | Total equity | pending Josemi |
| NESTLE | total_equity | 2021 | 53,727 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 4 (printed 75) | Total equity (comparative) | pending Josemi |
| NESTLE | cfo | 2022 | 11,907 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 5 (printed 76) | Operating cash flow | pending Josemi |
| NESTLE | cfo | 2021 | 13,864 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 5 (printed 76) | Operating cash flow (comparative) | pending Josemi |
| NESTLE | capex_ppe | 2022 | -5,095 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 5 (printed 76) | Capital expenditure | pending Josemi |
| NESTLE | capex_ppe | 2021 | -4,880 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 5 (printed 76) | Capital expenditure (comparative) | pending Josemi |
| NESTLE | dep_rou | 2022 | 647 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 9 (printed 104) | Depreciation | pending Josemi |
| NESTLE | dep_rou | 2021 | 662 | Nestlé consolidated financial statements 2022, extract `2022-consolidated-fs.pdf` | 9 (printed 104) | Depreciation (comparative) | pending Josemi |
| NESTLE | revenue | 2023 | 92,998 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | Sales | pending Josemi |
| NESTLE | revenue | 2022 | 94,424 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | Sales (comparative) | pending Josemi |
| NESTLE | ebit | 2023 | 14,063 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | Operating profit | pending Josemi |
| NESTLE | ebit | 2022 | 12,326 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | Operating profit (comparative) | pending Josemi |
| NESTLE | net_profit_attrib | 2023 | 11,209 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | of which attributable to shareholders of the parent (Net profit) | pending Josemi |
| NESTLE | net_profit_attrib | 2022 | 9,270 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 2 (printed 76) | of which attributable to shareholders of the parent (Net profit) (comparative) | pending Josemi |
| NESTLE | total_assets | 2023 | 126,550 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 3 (printed 78) | Total assets | pending Josemi |
| NESTLE | total_assets | 2022 | 135,182 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 3 (printed 78) | Total assets (comparative) | pending Josemi |
| NESTLE | total_equity | 2023 | 36,387 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 4 (printed 79) | Total equity | pending Josemi |
| NESTLE | total_equity | 2022 | 42,792 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 4 (printed 79) | Total equity (comparative) | pending Josemi |
| NESTLE | cfo | 2023 | 15,941 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 5 (printed 80) | Operating cash flow | pending Josemi |
| NESTLE | cfo | 2022 | 11,907 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 5 (printed 80) | Operating cash flow (comparative) | pending Josemi |
| NESTLE | capex_ppe | 2023 | -5,714 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 5 (printed 80) | Capital expenditure | pending Josemi |
| NESTLE | capex_ppe | 2022 | -5,095 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 5 (printed 80) | Capital expenditure (comparative) | pending Josemi |
| NESTLE | dep_rou | 2023 | 642 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 9 (printed 106) | Depreciation | pending Josemi |
| NESTLE | dep_rou | 2022 | 647 | Nestlé consolidated financial statements 2023, extract `2023-consolidated-fs.pdf` | 9 (printed 106) | Depreciation (comparative) | pending Josemi |
| NESTLE | revenue | 2024 | 91,354 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | Sales | pending Josemi |
| NESTLE | revenue | 2023 | 92,998 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | Sales (comparative) | pending Josemi |
| NESTLE | ebit | 2024 | 14,724 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | Operating profit | pending Josemi |
| NESTLE | ebit | 2023 | 14,063 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | Operating profit (comparative) | pending Josemi |
| NESTLE | net_profit_attrib | 2024 | 10,884 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | of which attributable to shareholders of the parent (Net profit) | pending Josemi |
| NESTLE | net_profit_attrib | 2023 | 11,209 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 2 (printed 80) | of which attributable to shareholders of the parent (Net profit) (comparative) | pending Josemi |
| NESTLE | total_assets | 2024 | 139,264 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 3 (printed 82) | Total assets | pending Josemi |
| NESTLE | total_assets | 2023 | 126,550 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 3 (printed 82) | Total assets (comparative) | pending Josemi |
| NESTLE | total_equity | 2024 | 36,693 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 4 (printed 83) | Total equity | pending Josemi |
| NESTLE | total_equity | 2023 | 36,387 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 4 (printed 83) | Total equity (comparative) | pending Josemi |
| NESTLE | cfo | 2024 | 16,675 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 5 (printed 84) | Operating cash flow | pending Josemi |
| NESTLE | cfo | 2023 | 15,941 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 5 (printed 84) | Operating cash flow (comparative) | pending Josemi |
| NESTLE | capex_ppe | 2024 | -5,638 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 5 (printed 84) | Capital expenditure | pending Josemi |
| NESTLE | capex_ppe | 2023 | -5,714 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 5 (printed 84) | Capital expenditure (comparative) | pending Josemi |
| NESTLE | dep_rou | 2024 | 660 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 9 (printed 109) | Depreciation | pending Josemi |
| NESTLE | dep_rou | 2023 | 642 | Nestlé consolidated financial statements 2024, extract `2024-consolidated-fs.pdf` | 9 (printed 109) | Depreciation (comparative) | pending Josemi |
| DIAGEO | revenue | 2025 | 27,964 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Sales | ESEF hand-checked |
| DIAGEO | revenue | 2024 | 27,891 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Sales (comparative) | pending Josemi |
| DIAGEO | revenue | 2023 | 28,270 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Sales (comparative) | pending Josemi |
| DIAGEO | ebit | 2025 | 4,335 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Operating profit | ESEF hand-checked |
| DIAGEO | ebit | 2024 | 6,001 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Operating profit (comparative) | pending Josemi |
| DIAGEO | ebit | 2023 | 5,547 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Operating profit (comparative) | pending Josemi |
| DIAGEO | net_profit_attrib | 2025 | 2,354 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Equity shareholders of the parent company | ESEF hand-checked |
| DIAGEO | net_profit_attrib | 2024 | 3,870 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Equity shareholders of the parent company (comparative) | pending Josemi |
| DIAGEO | net_profit_attrib | 2023 | 4,445 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 2 (printed 148) | Equity shareholders of the parent company (comparative) | pending Josemi |
| DIAGEO | total_assets | 2025 | 49,322 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 3 (printed 150) | Total assets | ESEF hand-checked |
| DIAGEO | total_assets | 2024 | 45,474 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 3 (printed 150) | Total assets (comparative) | pending Josemi |
| DIAGEO | total_equity | 2025 | 13,178 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 3 (printed 150) | Total equity | ESEF hand-checked |
| DIAGEO | total_equity | 2024 | 12,070 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 3 (printed 150) | Total equity (comparative) | pending Josemi |
| DIAGEO | cfo | 2025 | 4,297 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 4 (printed 152) | Net cash inflow from operating activities | ESEF hand-checked |
| DIAGEO | cfo | 2024 | 4,105 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 4 (printed 152) | Net cash inflow from operating activities (comparative) | pending Josemi |
| DIAGEO | cfo | 2023 | 3,636 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 4 (printed 152) | Net cash inflow from operating activities (comparative) | pending Josemi |
| DIAGEO | dep_ppe | 2025 | 654 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 6 (printed 174) | Depreciation charge for the year | pending Josemi |
| DIAGEO | dep_ppe | 2024 | 600 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 6 (printed 174) | Depreciation charge for the year (comparative) | pending Josemi |
| DIAGEO | dep_rou | 2025 | 126 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 6 (printed 175) | Depreciation | pending Josemi |
| DIAGEO | dep_rou | 2024 | 121 | Diageo annual report 2025, financial statements extract `2025-financial-statements.pdf` | 6 (printed 175) | Depreciation (comparative) | pending Josemi |
| DIAGEO | revenue | 2026 | 27,762 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Sales | ESEF hand-checked |
| DIAGEO | revenue | 2025 | 27,964 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Sales (comparative) | ESEF hand-checked |
| DIAGEO | revenue | 2024 | 27,891 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Sales (comparative) | pending Josemi |
| DIAGEO | ebit | 2026 | 3,156 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Operating profit | ESEF hand-checked |
| DIAGEO | ebit | 2025 | 4,335 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Operating profit (comparative) | ESEF hand-checked |
| DIAGEO | ebit | 2024 | 6,001 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Operating profit (comparative) | pending Josemi |
| DIAGEO | net_profit_attrib | 2026 | 1,737 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Equity shareholders of the parent company | ESEF hand-checked |
| DIAGEO | net_profit_attrib | 2025 | 2,354 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Equity shareholders of the parent company (comparative) | ESEF hand-checked |
| DIAGEO | net_profit_attrib | 2024 | 3,870 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 1 (printed 143) | Equity shareholders of the parent company (comparative) | pending Josemi |
| DIAGEO | total_assets | 2026 | 46,845 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 2 (printed 145) | Total assets | ESEF hand-checked |
| DIAGEO | total_assets | 2025 | 49,322 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 2 (printed 145) | Total assets (comparative) | ESEF hand-checked |
| DIAGEO | total_equity | 2026 | 12,954 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 2 (printed 145) | Total equity | ESEF hand-checked |
| DIAGEO | total_equity | 2025 | 13,178 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 2 (printed 145) | Total equity (comparative) | ESEF hand-checked |
| DIAGEO | cfo | 2026 | 4,392 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 3 (printed 147) | Net cash inflow from operating activities | ESEF hand-checked |
| DIAGEO | cfo | 2025 | 4,297 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 3 (printed 147) | Net cash inflow from operating activities (comparative) | ESEF hand-checked |
| DIAGEO | cfo | 2024 | 4,105 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 3 (printed 147) | Net cash inflow from operating activities (comparative) | pending Josemi |
| DIAGEO | dep_ppe | 2026 | 668 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 6 (printed 169) | Depreciation charge for the year | pending Josemi |
| DIAGEO | dep_ppe | 2025 | 654 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 6 (printed 169) | Depreciation charge for the year (comparative) | pending Josemi |
| DIAGEO | dep_rou | 2026 | 151 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 7 (printed 170) | Depreciation | pending Josemi |
| DIAGEO | dep_rou | 2025 | 126 | Diageo annual report 2026, financial statements extract `2026-financial-statements.pdf` | 7 (printed 170) | Depreciation (comparative) | pending Josemi |
| PLUXEE | revenue | 2024 | 1,210 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Total Revenues | pending Josemi |
| PLUXEE | revenue | 2023 | 1,052 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Total Revenues (comparative) | pending Josemi |
| PLUXEE | ebit | 2024 | 250 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Operating profit (EBIT) | pending Josemi |
| PLUXEE | ebit | 2023 | 135 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Operating profit (EBIT) (comparative) | pending Josemi |
| PLUXEE | net_profit_attrib | 2024 | 133 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Attributable to the equity holders of the parent | pending Josemi |
| PLUXEE | net_profit_attrib | 2023 | 81 | Pluxee annual report 2024, extract `2024-annual.pdf` | 1 (printed 90) | Attributable to the equity holders of the parent (comparative) | pending Josemi |
| PLUXEE | total_assets | 2024 | 5,947 | Pluxee annual report 2024, extract `2024-annual.pdf` | 2 (printed 91) | Total Assets | pending Josemi |
| PLUXEE | total_assets | 2023 | 5,673 | Pluxee annual report 2024, extract `2024-annual.pdf` | 2 (printed 91) | Total Assets (comparative) | pending Josemi |
| PLUXEE | total_equity | 2024 | 353 | Pluxee annual report 2024, extract `2024-annual.pdf` | 2 (printed 91) | Total Shareholders' Equity | pending Josemi |
| PLUXEE | total_equity | 2023 | 47 | Pluxee annual report 2024, extract `2024-annual.pdf` | 2 (printed 91) | Total Shareholders' Equity (comparative) | pending Josemi |
| PLUXEE | cfo | 2024 | 438 | Pluxee annual report 2024, extract `2024-annual.pdf` | 3 (printed 92) | Net cash provided by operating activities | pending Josemi |
| PLUXEE | cfo | 2023 | 559 | Pluxee annual report 2024, extract `2024-annual.pdf` | 3 (printed 92) | Net cash provided by operating activities (comparative) | pending Josemi |
