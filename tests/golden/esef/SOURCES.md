# ESEF golden sources

Every figure the ESEF golden tests assert (`tests/test_esef_golden.py`), checked by hand once against
the company's published annual report (the PDF on its investor-relations site or the national
officially appointed mechanism), with the page and the printed row it was read in. Filled in by the
person who ran the capture (Plan 5, Task 21); a row is never edited to make the engine pass: a
difference is a finding. Values in millions of the reporting currency, as printed (a cost or an
outflow with its sign as the engine stores it: negative for a payment), with a point for decimals and,
if wanted, commas between thousands (`27,762`); a row of a known company that does not read fails the
tests, it is never skipped.

| Company | Line | FY | Value | Report | Page | Printed row |
|---|---|---|---|---|---|---|
| INDITEX | revenue | 2024 | 38,632 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | Net sales (comparative) |
| INDITEX | revenue | 2025 | 39,864 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | Net sales |
| INDITEX | ebit | 2024 | 7,554 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | NET OPERATING PROFIT (EBIT) (comparative) |
| INDITEX | ebit | 2025 | 7,997 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | NET OPERATING PROFIT (EBIT) |
| INDITEX | net_profit_attrib | 2024 | 5,866 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT (comparative) |
| INDITEX | net_profit_attrib | 2025 | 6,220 | Inditex FY2025 consolidated annual accounts (PDF) | 16 (printed 18) | NET PROFIT ATTRIBUTABLE TO THE PARENT |
| INDITEX | total_assets | 2024 | 34,714 | Inditex FY2025 consolidated annual accounts (PDF) | 20 (printed 22) | TOTAL ASSETS (comparative) |
| INDITEX | total_assets | 2025 | 35,638 | Inditex FY2025 consolidated annual accounts (PDF) | 20 (printed 22) | TOTAL ASSETS |
| INDITEX | total_equity | 2024 | 19,676 | Inditex FY2025 consolidated annual accounts (PDF) | 20 (printed 22) | EQUITY (comparative) |
| INDITEX | total_equity | 2025 | 20,395 | Inditex FY2025 consolidated annual accounts (PDF) | 20 (printed 22) | EQUITY |
| INDITEX | cfo | 2024 | 9,288 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Cash flows from operating activities (comparative) |
| INDITEX | cfo | 2025 | 9,232 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Cash flows from operating activities |
| INDITEX | capex_ppe | 2024 | -2,207 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Payments relating to investments in property, plant and equipment (comparative) |
| INDITEX | capex_ppe | 2025 | -2,193 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Payments relating to investments in property, plant and equipment |
| INDITEX | cash | 2024 | 6,382 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Cash and cash equivalents at the end of the year (comparative) |
| INDITEX | cash | 2025 | 5,276 | Inditex FY2025 consolidated annual accounts (PDF) | 22 (printed 24) | Cash and cash equivalents at the end of the year |
| DIAGEO | revenue | 2025 | 27,964 | Diageo Annual Report 2025 (PDF) | 76 (printed 148) | Sales |
| DIAGEO | revenue | 2026 | 27,762 | Diageo Annual Report 2026 (PDF) | 145 (printed 143) | Sales |
| DIAGEO | ebit | 2025 | 4,335 | Diageo Annual Report 2025 (PDF) | 76 (printed 148) | Operating profit |
| DIAGEO | ebit | 2026 | 3,156 | Diageo Annual Report 2026 (PDF) | 145 (printed 143) | Operating profit |
| DIAGEO | net_profit_attrib | 2025 | 2,354 | Diageo Annual Report 2025 (PDF) | 76 (printed 148) | Attributable to: Equity shareholders of the parent company |
| DIAGEO | net_profit_attrib | 2026 | 1,737 | Diageo Annual Report 2026 (PDF) | 145 (printed 143) | Attributable to: Equity shareholders of the parent company |
| DIAGEO | total_assets | 2025 | 49,322 | Diageo Annual Report 2025 (PDF) | 77 (printed 150) | Total assets |
| DIAGEO | total_assets | 2026 | 46,845 | Diageo Annual Report 2026 (PDF) | 147 (printed 145) | Total assets |
| DIAGEO | total_equity | 2025 | 13,178 | Diageo Annual Report 2025 (PDF) | 77 (printed 150) | Total equity |
| DIAGEO | total_equity | 2026 | 12,954 | Diageo Annual Report 2026 (PDF) | 147 (printed 145) | Total equity |
| DIAGEO | cfo | 2025 | 4,297 | Diageo Annual Report 2025 (PDF) | 78 (printed 152) | Net cash inflow from operating activities |
| DIAGEO | cfo | 2026 | 4,392 | Diageo Annual Report 2026 (PDF) | 149 (printed 147) | Net cash inflow from operating activities |
| DIAGEO | cash | 2025 | 2,200 | Diageo Annual Report 2025 (PDF) | 78 (printed 152) | Cash and cash equivalents (at end of the year) |
| DIAGEO | cash | 2026 | 1,520 | Diageo Annual Report 2026 (PDF) | 149 (printed 147) | Cash and cash equivalents (at end of the year) |
| UNILEVER | revenue | 2024 | 52,479 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Turnover (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | revenue | 2025 | 50,503 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Turnover |
| UNILEVER | ebit | 2024 | 8,829 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Operating profit (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | ebit | 2025 | 9,037 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Operating profit |
| UNILEVER | net_profit_attrib | 2024 | 5,744 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Attributable to: Shareholders' equity (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | net_profit_attrib | 2025 | 9,469 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 128 | Attributable to: Shareholders' equity |
| UNILEVER | total_assets | 2024 | 79,750 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 131 | Total assets (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | total_assets | 2025 | 70,471 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 131 | Total assets |
| UNILEVER | total_equity | 2024 | 22,555 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 131 | Total equity (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | total_equity | 2025 | 17,587 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 131 | Total equity |
| UNILEVER | cfo | 2024 | 9,519 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 132 | Total cash flows from operating activities (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | cfo | 2025 | 8,350 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 132 | Total cash flows from operating activities |
| UNILEVER | capex_ppe | 2024 | -1,381 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 132 | Purchase of property, plant and equipment (comparative 2024(a), re-presented for the Ice Cream demerger) |
| UNILEVER | capex_ppe | 2025 | -1,417 | Unilever ARA 2025, ESEF XHTML (549300MKFYEKVRWML317-2026-02-12-ESEF-NL-0) | printed 132 | Purchase of property, plant and equipment |
| PLUXEE | revenue | 2025 | 1,287 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 108 (printed 106) | Total Revenues (comparative) |
| PLUXEE | revenue | 2026 | 1,302 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 108 (printed 106) | Total Revenues |
| PLUXEE | net_profit_attrib | 2025 | 197 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 108 (printed 106) | Attributable to the equity holders of the parent (comparative) |
| PLUXEE | net_profit_attrib | 2026 | 170 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 108 (printed 106) | Attributable to the equity holders of the parent |
| PLUXEE | total_assets | 2025 | 6,399 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 109 (printed 107) | Total Assets (comparative) |
| PLUXEE | total_assets | 2026 | 6,469 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 109 (printed 107) | Total Assets |
| PLUXEE | cfo | 2025 | 508 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 110 (printed 108) | Net cash provided by operating activities (comparative) |
| PLUXEE | cfo | 2026 | 439 | Pluxee Fiscal 2026 annual report (PDF, pluxeegroup.com/media/5711) | 110 (printed 108) | Net cash provided by operating activities |

## Plan 8: figures calculated from the rows above

Not checked against a page of the report: calculated from the lines the frozen Pluxee reports store, with the
arithmetic of `tests/test_pluxee_note.py` in view. Millions of euros; fiscal years end on 31 August. The cash
flow of 2025 and 2026 and the revenue of both years are rows of the table above; the other lines are read
from the stored facts (`valor accounts PLX --years 4` on a copy of the frozen cache).

- Simple free cash flow, 2024 to 2026: cash from operations (438, 508, 439) less the purchases of PP&E,
  intangibles and other non-current assets (one tag: 116, 98, 99) less the principal of the lease liabilities paid (10, 13, 16): 312, 397 and
  324, a mean of 344.333. Before leases (the same without the principal): 322, 410 and 340, a mean of 357.333.
- Financial debt, 2026: current borrowings 137 (`plx:CurrentBorrowingsAndFinancialDebts`, a concept the chart
  does not map: the tests override it to `st_debt`) plus long-term borrowings 1,089 = 1,226. Without the
  override the debt is 1,089: the net debt on the own cash of 548 would be 541 (1.83x), not 678 (2.30x).
- EBIT 295 and interest paid 46 (2026): cover on the interest paid 295 / 46 = 6.41x. The financial expense of
  the income statement is not tagged, so the cover on it is a gap.
- Enterprise value, 2026: 137,640,289 shares x a price of 20 euros = 2,752.805780; minorities 104; total
  liabilities 5,938; obligations to clients 3,906; cash 1,306; own cash 548 (a stand-in, a fabricated page: it
  is not Pluxee's figure). Adjusted: 2,752.806 + 1,226 + 104 - 1,306 = 2,776.806 (all the cash) and 3,534.806
  (own cash). Conservative: 2,752.806 + 5,938 - 3,906 + 104 - 1,306 = 3,582.806 and 4,340.806.
- Yields: 344.333 / 2,776.806 = 12.4 %, 357.333 / 3,582.806 = 10.0 %, 344.333 / 3,534.806 = 9.7 %,
  357.333 / 4,340.806 = 8.2 %.
- Growth over three years: revenue (1,302 / 1,052)^(1/3) - 1 = 7.4 %; diluted earnings per share (1.21 / 0.55)^(1/3)
  - 1 = 30.1 %. The history starts in 2023, so the ten- and five-year figures are gaps.
- The mean ROCE of 21.0 % over 2024 to 2026 is the engine's own figure, not recalculated here.

## Plan 8: the summary of the four SEC companies

The value column of `summary_figures` as the Plan 7 engine printed it on the frozen filings (Apple 2025, Coca-Cola
2025, Walmart 2026, Micron 2026; no quote stored, so the two yields over an EV are gaps): the pins of
`tests/test_sec_note_figures.py`. The growth over five years is recalculated there from two stored figures,
(last year / five years earlier)^(1/5) - 1, for the revenue and the diluted earnings per share.

## Real estate, phase 1

- **INSUR** (Inmobiliaria del Sur, LEI 959800WGUAJ7RBWZRY77), frozen on 2026-12-22: fiscal years 2020 to 2025, one filing per year.
  Facts of its files, in thousands of euros, that the engine must not read past:
  - **2025 changes the accounting policy**: investment property goes to fair value (371,170). The 2025 report gives equity at the end of
    2024 as 252,356 and the 2024 report as 158,281; the profit of 2024 is 24,767 against 20,692. The two series do not join.
  - **The debt of 2025 carries no plain total**: `Borrowings` is tagged in the reports of 2020 to 2024 (184,929; 191,714; 177,077; 157,086;
    141,535) and not in the report of 2025.
- **MERLIN** (LEI 959800L8KD863DP30X04), frozen on 2026-12-23: fiscal years 2020 to 2025, 17 filings. Each year has twins (Spain and
  Portugal, English and Spanish); those of 2022 with four validation errors have a later twin with none, which the engine takes.
  Facts of its files, in thousands of euros, checked against the printed accounts of 2025:
  - EBIT 897,594, finance expenses 140,917, profit before tax 813,251, total assets 14,268,718.
  - The change in value of the property, a gain of 493,846, is tagged with a minus sign.
  - The dividends are in two concepts: 123,316 in the one the engine reads, 113,065 in another.

## The test for a bank by share (banks design, phase 0)

`scope/*.json`: not whole filings. Each file is the plain facts (no dimension beyond concept, entity, period and
unit) of `Assets`, `ProfitLoss` and the bank and insurer elements with their `…AtAmortisedCost` twins, every period
of the filing, copied unchanged by script from the xBRL-JSON report that filings.xbrl.org publishes (of its
`documentInfo`, without `features` and `taxonomy`; 2025 annual reports, taken on 2026-12-26; terms as read in the `CAPTURED.txt` of the frozen companies). No figure here is checked
against a printed page: they are read by `tests/test_esef_scope.py` as the filer tagged them.

- `fineco-2025.json`, FinecoBank (LEI 549300L7YCATGO57ZE10); its comparative year is what the tests call 2024:
  https://filings.xbrl.org/549300L7YCATGO57ZE10/2025-12-31/ESEF/IT/0/549300L7YCATGO57ZE10-2025-12-31-1-it.json
  (sha256 of the whole report 74670e0d96413b584e29755bd02642b1b443e49b87f95f49bfda7b11a0087a1b)
- `bbva-2025.json`, Banco Bilbao Vizcaya Argentaria (LEI K8MS7FD7N5Z2WQ51AZ71):
  https://filings.xbrl.org/K8MS7FD7N5Z2WQ51AZ71/2025-12-31/ESEF/ES/0/K8MS7FD7N5Z2WQ51AZ71-2025-12-31-1-es.json
  (sha256 of the whole report 3a6f6b093fba0b24c28c70ebca099b6ba948a7da15dd26ffbbc77692fe0fc060)
- `renault-2025.json`, Renault (LEI 969500F7JLTX36OUI695):
  https://filings.xbrl.org/969500F7JLTX36OUI695/2025-12-31/ESEF/FR/0/renault-2025-12-31-0-fr.json
  (sha256 of the whole report 4aa0e2385ddb38ec14105534df0253f7dddd59a6bed2d886779f21d1f4695e70)
- `coface-2025.json`, Coface (LEI 96950025N07LTJYFSN57):
  https://filings.xbrl.org/96950025N07LTJYFSN57/2025-12-31/ESEF/FR/0/96950025N07LTJYFSN57-2025-12-31-1-FR.json
  (sha256 of the whole report 014dbe68ee37c0726d5a3203e3e2c883312dba21d1959f070ab30b12eb52db72)
