# Banks: European lenders under IFRS

Second version, 2026-12-26, after one blind review. It extends the "kinds of company" of
`2026-12-22-real-estate-design.md` (decision 0017). It is based on the 2025 reports of Bankinter, ING, Unicaja and
FinecoBank, worked line by line, and on the tagged accounts of BBVA, CaixaBank, Sabadell, Openbank, Renta 4, KBC and
Renault. Amounts are in million euros unless said. Page numbers are pages of the PDF; for the consolidated accounts of
Bankinter and Unicaja they are page blocks of the file in the CNMV register, which is a tagged web page and not a PDF.
Sources with addresses, hand calculations and failures are in `.superpowers/banks/research.md`, outside git.

`report.py`, `reasons.py`, `keyfigures.py`, `metrics/real_estate.py` and `data/printed_measures.toml` are being changed
on another branch. That branch is merged first, and the plan is written against the merged files.

## Why

**A bank passes today as an ordinary company.** `read_report` and `financial_kind` were run, offline, on eleven filings:

| Filing (FY2025) | Answer today |
|---|---|
| **FinecoBank** | **`None`: accepted as an ordinary company** |
| BBVA, Openbank | bank, but only through `CashAndBankBalancesAtCentralBanks` |
| Bankinter, CaixaBank, Sabadell, Unicaja, ING, Renta 4, KBC | bank, through loans to customers or to banks |
| **Renault** | `None`, with 56,825 of sales-financing receivables in 121,010 of assets |

FinecoBank and BBVA tag their loans and deposits with `…AtAmortisedCost` names that are not in
`financial_concepts.toml`. For FinecoBank nothing else is left to stop it.

**Lifting the refusal alone would print wrong figures.** Deposits are the raw material of a bank, not its debt, so free
cash flow, enterprise value, net debt, ROCE and the current ratio have no meaning. Damodaran (2009, pp. 5–7) gives the
same reason: debt is not separable from operations, and reinvestment cannot be measured.

## What the reports teach

1. **Four banks, four efficiency ratios.** Deposit-guarantee payments and bank levies are inside costs at ING (866 of
   12,583, pp. 28–29), inside *gross income* at Bankinter (p. 93) and Unicaja (p. 250), and outside the ratio at
   FinecoBank. In 2025 part of them moved to **income tax**: Sabadell books 123 there, after 191.9 of the old levy in
   other operating expenses in 2024; Unicaja 20.3 (p. 199), after 88.3. This changes the story:

   | Costs / income | Printed, 2024 → 2025 | Without charges | Charges counted as costs |
   |---|---|---|---|
   | Bankinter | 36.3 → 36.1 % | 35.1 → 36.0 % | **38.4 → 36.2 %** |
   | Sabadell | — | 43.4 → 46.1 % | **48.3 → 50.0 %** |
   | Unicaja | 44.4 → 45.5 % | 42.5 → 45.5 % | **46.7 → 46.5 %** |
   | FinecoBank | 25.2 → 27.1 % | 25.2 → 27.1 % | **28.0 → 27.4 %** |
   | ING | 53.6 → 54.6 % | 49.7 → 50.9 % | 53.6 → 54.6 % |

   With the tax of Sabadell left out of the ratio, it would seem to improve, to 47.5 %.
2. **The printed ROTE is not one measure.** Bankinter prints 20.0 % (p. 203) and we get 18.1 %; ING 13.6 and 13.0 %;
   Unicaja 9.8 and 9.6 %. Each has its own definition; FinecoBank prints a return on *closing* equity.
3. **AT1 bonds are treated in three ways.** Bankinter: a liability, with the coupon charged to reserves and not to
   profit. Unicaja, Openbank, FinecoBank and KBC: inside equity (547, 1,200, 500 and 2,500). ING: a liability; we found
   no coupon charged to equity, so nothing is taken off. Principal and coupon are therefore two separate questions.
   **The earnings-per-share note may take off only part**: Unicaja's takes off 6.850 (p. 110) and leaves out the 24.375
   of its second issue, also paid from equity (pp. 112, 196). Every issue is added.
4. **The tagged EPS cannot be trusted.** Bankinter's basic EPS of 1.21 € does not take off the coupon; its "diluted"
   1.17 € does. Renta 4 tags 1,050.0. BBVA tags dividends per share of 1.76, which is its EPS.
5. **`EquityAttributableToOwnersOfParent` can be another thing.** At CaixaBank it is 38,962, its "own funds" before
   other comprehensive income; total equity is 38,526. At Renta 4 it is the profit of the year.
6. **`OperatingExpense` can hold the loan losses.** At ING it is 13,887, and the ratio would be 60.3 % and not 54.6 %.
7. **One date, three bad-loan ratios.** Bankinter at the end of 2024: 2.11 % by its own measure, with guarantees in the
   base; 2.49 % by the EBA's. At ING, 1.2 % of all exposures is "stage 3", and 1.54 % of loans in its Pillar 3 is
   non-performing.
8. **LCR is two measures.** Bankinter's 181 % (p. 143) is at the closing date. ING's 140 % is the mean of twelve month
   ends, which is what article 451a of the CRR asks for in Pillar 3.
9. **A sale breaks every average, from the day it is agreed.** At the end of 2025 Sabadell had agreed to sell TSB and
   still owned it: 52,549 of its assets are held for sale (626 a year before), and 383 of its profit is discontinued.
   Loans go from 158,876 to 120,770 while total assets grow, and the 2024 balance is not restated.
10. **Charges can go round the profit.** FinecoBank took 8.4 of an Italian levy straight to equity (p. 386).
11. **FinecoBank is not mainly a lender.** Its tagged "loans to customers", 80.6 % of assets, are mostly government and
    other bonds: the loans are 6,378 (p. 15), 17 %. Its tagged costs, 592, are not its costs either: 232.8 are taxes and
    expenses that it charges to customers, and the printed total is 356.3 (pp. 77, 285).
12. **The tagged dividend is not what the shareholder got.** Unicaja's 389.4 (p. 23) hold 31.2 of AT1 coupon; ING's
    3,884 hold what its minorities got (its owners, 3,691, p. 221); FinecoBank's 489.0 compare with 452.6 paid (p. 28).
    "Repurchase" is no better: Unicaja bought 190.8 of its own shares and sold 189.9, and the programme that it does
    call «programa de recompra» was for the variable pay of its managers (p. 715).

## A. Scope of the first phase

One new kind, `bank`. The skill, engine and note stay the same ones.

| Company | Answer |
|---|---|
| Lender listed in the EU or EEA, ESEF, IFRS: loans to customers ≥ 40 % of assets and net interest ≥ 50 % of gross income | **Accepted** |
| The same, with insurance liabilities over 3 % of assets (KBC 4.4 %, CaixaBank 12.0 %) | `kind_not_ready` until phase 3; over 15 %, refused: `bank_with_insurer` |
| The same, with a business held for sale or discontinued (Sabadell 2025) | Accepted; every ratio of income over an average balance is a gap that year, except ROTE (section D) |
| Bank living on fees: broker, asset manager, private bank (FinecoBank, Renta 4) | `kind_not_ready`: needs client assets and flows |
| Investment bank, or universal bank with a large trading book | `kind_not_ready`. Expected to fall under 40 % of loans; none could be tested |
| Payment company, with or without a bank licence | Not a `bank`. Client funds are not deposits it lends. If bank tags refuse it today, it stays refused |
| Listed only for its bonds (Openbank) | Refused: there is no share to value |
| Industrial group with a finance arm | Stays `general`, with the existing `limite.financiera_cautiva` of the skill. See below |
| Parent-only accounts | Refused: `perimeter_not_group` |
| United States | Refused as today by SIC code. No US bank in `tests/golden`, and no `us-gaap` concept was checked |
| United Kingdom, Switzerland | Refused, for lack of a report read |

Shares of loans in assets: ING 68 %, Bankinter 62 %, CaixaBank 57 %, BBVA 54 %, Sabadell and Unicaja 49 %, FinecoBank 17
and 18 %, Renta 4 13 %. The loans test alone stops FinecoBank every year. The interest test is judged on the mean of the
two years; it is a **precaution with no case yet**. The insurance limit is low because at KBC 559 of operating expenses
already sit inside the insurance result. The 40, 50, 3 and 15 % limits are judgements placed in the gaps of this sample.

### Test for a bank, shared with insurers

On the latest closing, `ifrs-full` facts that are not zero, always read. **A company is named a bank when its customers'
deposits are at least one third of `Assets`, or its loans to customers at least one half**, each from the plain tag or
its `…AtAmortisedCost` twin. A share, and not the presence of a tag, so that no industrial group with a finance arm is
newly refused. The two interbank twins (`DepositsFromBanksAtAmortisedCost`, `LoansAndAdvancesToBanksAtAmortisedCost`)
are not added: Coface holds the first and is not a bank. Checked on every filing kept:

| Filing, latest closing | Deposits / assets | Loans / assets | Result |
|---|---|---|---|
| FinecoBank; BBVA | 87; 58 % | 81 (tagged); 54 % | Bank, **new in phase 0** |
| Bankinter, ING, CaixaBank, Unicaja | 73, 68, 67, 77 % | 62, 68, 57, 49 % | Bank |
| Sabadell; Renta 4 | 55; 86 % | 49; 13 % | Bank |
| KBC, Openbank | no tag | no tag | Not named. Refused as today by interbank or central-bank tags |
| Coface | 6 % | no tag | Not a bank. `insurer_mixed` in the insurers' design |
| Línea Directa (4 years), Gjensidige (2), Mapfre, Revo, Alm. Brand; Renault, Merlin, Insur, Pluxee, Inditex, Unilever, Diageo | no tag | no tag | Not a bank |

The nearest on each side are 55 and 6 %. Renault, if it tagged them, would have 25 % of deposits and 47 % of loans, and
would still pass as ordinary. No filing is decided by the loans limit alone.

**The older tags** keep today's answer in phase 0: any of them refuses. From phase 1 they still refuse, but only the
test above *names* a bank; with interbank or central-bank lines alone the refusal asks the session for the kind. No
answer turns a company with those tags into `general`. A filing without `Assets` is treated as not answered.

### From candidate to bank

1. `valor fetch <LEI> --kind bank --kind-reason "<passage and page>"` stores the company as a **candidate**. Today
   `fetch` refuses before storing and `printed-measure` needs a stored company, so nothing could be recorded.
2. On a candidate only recording and document commands work. Metrics, tables, comparison and reports stop with
   `bank_check_pending`, which names what is missing. **No figure is ever computed for a candidate.**
3. Four inputs, each tagged or recorded: loans to customers, net interest income, gross income (both years) and
   insurance liabilities (`InsuranceContractsThatAreLiabilities`, else `InsuranceContractsIssuedThatAreLiabilities`; the
   larger if both). A missing one is **pending: never zero, never passed**. BBVA has no standard insurance tag.
4. `customer_loans` is **always** recorded from the page, without bonds. If it equals the tag, the tag is confirmed for
   that filing; if not, it replaces it. FinecoBank 2024 would pass with its tags alone (78.5 % and 54 %).
5. With the four, the limits apply by themselves. `--kind` cannot lift a failed check.

**Renault** shows a limit that this design does not solve: half of its balance is a bank, and only its own tags say so.
The skill already asks for the finance arm; the reference file will name the case. An automatic rule needs dimensional
facts by segment, which the engine does not read.

## B. Where each figure comes from

### Tagged

| Line | Concept (`ifrs-full:`), first found | Trap |
|---|---|---|
| Net interest income | `InterestRevenueExpense` | Not in FinecoBank |
| Gross income | `GrossProfit`; else `Revenue` only if confirmed on the page | `Revenue` is total income at ING |
| Costs | `AdministrativeExpense` + (`DepreciationAndAmortisationExpense` or `AmortisationExpense`) | Never `OperatingExpense`. In the Italian format they hold expenses recovered from customers: 592 and not 356.3 |
| Loan losses | `ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9`; `ImpairmentLossOnFinancialAssets`; `AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets` | Only one may be present, or they must agree. Its own tag at ING |
| Loans, deposits | `LoansAndAdvancesToCustomers`, `DepositsFromCustomers`, or their `…AtAmortisedCost` | Bonds inside, in the Italian format. Only what is at amortised cost: 1,672 of Bankinter's 2024 deposits are in the trading book |
| Bonds at amortised cost | From the page (group 3) | The book value moves with the hedges: −366.8 in 2025 and −43.0 in 2024 at Bankinter (p. 47) |
| Owners' equity | `Equity` − `NoncontrollingInterests` | Never the `…OwnersOfParent` tag |
| Dividends paid | `DividendsPaid`, or the cash-flow line | May hold the AT1 coupon or the minorities' part (lesson 12) |
| Shares at year end | **No tag**: none in Bankinter, Sabadell or FinecoBank | From the page |
| Held for sale | `NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners` | Loans, deposits and bad loans leave it out; capital does not |
| Assets, intangibles, owners' profit, discontinued result | Existing lines | None |

The session compares each line with the printed statements. A recorded figure replaces the tag and the report says the
difference, as for insurers. For the Spanish format there is also an identity: gross income − costs − provisions − loan
losses ± the minor lines = profit before tax. It closes for Bankinter 2025 (1,535.2).

### Printed, recorded with `valor printed-measure`

**N**: needed for the first page. **o**: optional. **t**: needed only when the tag is missing or wrong. D: the
definition is compulsory.

| Id | Unit | | D | Must carry |
|---|---|---|---|---|
| **Group 1, check and result** | | | | |
| `customer_loans` | money | N | no | Net, without bonds. Always from the page |
| `insurance_liabilities` | money | N if no tag | no | Shared, see below |
| `net_interest_income`, `gross_income`, `loan_impairment` | money | t | no | |
| `operating_costs` | money | t | yes | After expenses recovered from customers |
| `regulatory_charges` | money | N | yes | Each part with its place, see below |
| `hybrid_capital`, `hybrid_coupon`, `shares_outstanding` | money, money, shares | N | no | Shared |
| `dividends_paid` | money | t | no | Shared |
| `share_repurchases` | money | o | no | Shared. Without it row 13 says «solo dividendos» |
| `rote_printed`; `efficiency_printed` | fraction | N; o | yes | The bank's own words |
| **Group 2, credit** | | | | |
| `bad_loans`, `bad_loan_base` | money | N | yes | Stage 3, and the exposure it is divided by. `--base loans\|loans_and_guarantees\|all_exposures` |
| `bad_loan_ratio` | fraction | N | yes | The same base. Must equal the division of the two, or `bad_loans_disagree` |
| `credit_provisions`; `coverage_printed` | money; fraction | o | yes | *All* provisions; checked against each other |
| `refinanced_loans`, `foreclosed_net` | money | o | no | |
| **Group 3, capital and funding** | | | | |
| `cet1_capital`, `risk_weighted_assets` | money | N | no | `--rules transitional\|full`, `--as-of`, `--perimeter group\|solo` |
| `cet1_ratio_printed` | fraction | N | no | The same three. Must equal the division, or `cet1_disagrees` |
| `cet1_requirement` | fraction | N | no | Pillar 1 + Pillar 2 requirement + buffers. Supervisory guidance is not in it |
| `lcr` | fraction, up to 2,000 % | N | no | `--average closing\|twelve_months` |
| `bonds_book`, `bonds_fair_value` | money | N | no | Bonds at amortised cost only |
| `bond_hedges` | money | o | no | Hedge adjustment inside the book value, with its sign |
| `nsfr` | fraction, up to 1,000 % | o | no | `--as-of` |
| `insured_deposits` | money | o | yes | Often not printed |

Today a percentage over 100 is refused. FinecoBank's LCR is 958 % and Bankinter's 181 %, so each measure has its own
maximum.

**How many, for Bankinter and two years: 30 needed and 19 optional**, under the 40 of the review, so nothing is dropped.
Needed: one answer each for loans, insurance, AT1 principal and printed ROTE; two each for the other thirteen. A bank
with AT1 inside equity adds two (three closings); one with poor tags, up to ten.

**`regulatory_charges`** is one measure for the year. Its parts say where each one was booked, with the closed list
`in_income`, `in_costs`, `separate`, `in_tax`, `in_equity`: `--part 29.563@<page>:millions/in_income --part
123@<page>:millions/in_tax`. What counts: payments to deposit-guarantee and resolution funds, taxes on deposits, and
taxes on a bank's margins, income or balance sheet, **wherever they are booked**. Ordinary corporate tax never counts,
nor does the fee for monetisable tax assets (Unicaja, 21.3). A charge that the bank names without an amount (the deposit
tax inside «Otros» at Bankinter, p. 93) is quoted with `--unquantified`, and row 6 says «al menos».

**What changes in `printed.py`**: a part gains an optional place and is kept with it, one part alone is allowed for the
measures with places, and `shares_outstanding` subtracts its `treasury` part (today all parts are summed and must have
the same sign). `absent` stops being an effect: `--absent`, with a page and a passage, is open to the measures that the
catalogue marks (`insurance_liabilities`, `hybrid_*`, `regulatory_charges`, `share_repurchases`, `refinanced_loans`,
`foreclosed_net`, `bond_hedges`), and one passage may cover `--years 2023-2025`. For the others zero is refused.

**Which document.** The group's accounts. A group figure printed inside the parent's document is accepted with
`--perimeter group` and a passage that says it is the group's. In Spain the CNMV register gives the group's accounts
only as a tagged web page, and `printed-measure` needs a PDF: the session takes the PDF from the bank's site or, failing
that, prints the page of the register to PDF and records its address.

The rest is **told in the note with a passage and not made a measure**: rate sensitivity (each bank prints another
shape), MREL, leverage ratio, stages 1 and 2, the bank's own loans-to-deposits ratio, sectors and countries, wholesale
maturities, legal cases.

### Unknowable

The true loss of today's loans in a bad cycle; how fast depositors would leave; the insured share when it is not
printed; what a regulator will demand. ESEF starts around 2020, so **no European bank shows a credit cycle in the
engine's series**. The page says so.

## C. The Pillar 3 report

**It is a PDF the analyst reads, not a file the engine parses.** It is stored with `valor pdf-fetch` and cited by
template, page and publication date. Templates used: KM1 (capital, leverage, LCR, NSFR), CR1 (bad exposures), LIQ1
(stable retail deposits, an *approximation* of insured ones), IRRBB1 (rate shocks), CC1 (capital deductions).

- **The annual report comes first.** The Pillar 3 fills what it does not print, and shows the same figure on another
  basis. On the *same* basis, the document published last wins, and the note quotes both.
- **How often it exists** depends on the size (articles 433a to 433c of the CRR). A large listed bank publishes KM1
  every quarter.
- **It is republished.** The ECB compared 25 templates of 108 banks at December 2025 and found differences in 107; 85
  published again, **Bankinter, Sabadell, Unicaja, BBVA, FinecoBank, ING and KBC among them**. Common faults: a wrong
  earlier-period column, LCR at one date instead of the mean, wrong units. So the version's date is recorded, an earlier
  year is taken from that year's report, and a figure from a copy known to be replaced carries «versión anterior a la
  corregida».
- **Two bases.** Capital covers the prudential group, usually without the insurer. It is never divided by the accounting
  assets.
- The EBA's Pillar 3 data hub is public, but we found no documented interface. Reading it is a later phase. The EBA's
  transparency exercise ended with its 2025 edition: a cross-check for 2024 only.

## D. Formulas

Averages are of the opening and closing balances.

| Metric | Formula |
|---|---|
| `tangible_equity` | `Equity` − minorities − `hybrid_capital` − goodwill and intangibles |
| `rote` | (Owners' profit − `hybrid_coupon`) / average tangible equity |
| `return_on_assets`, `asset_leverage` | (Owners' profit − coupon) / average assets; average assets / average tangible equity. Their product is `rote` |
| `tbv_per_share` | Tangible equity / `shares_outstanding` of the same closing |
| `tbv_growth_with_dividends` | (Closing TBV per share + dividends paid in the year / `shares_outstanding`) / opening − 1. Never the tagged dividend per share |
| `price_tbv` | Price / TBV per share |
| `per` | Price / ((owners' profit − coupon) / `shares_outstanding`). Never the tagged EPS. The page says that the shares are those of the year end, not the average |
| `net_interest_on_assets` | Net interest income / average total assets |
| `efficiency` | (Costs + charges `in_income`, `separate` and `in_tax`) / (gross income + charges `in_income`). Those `in_costs` are already there; those `in_equity` are told with their amount, not added |
| `efficiency_without_charges` | (Costs − charges `in_costs`) / (gross income + charges `in_income`) |
| `cost_of_risk` | Loan losses / average net loans to customers |
| `losses_over_margin` | Loan losses / (gross income − costs) |
| `uncovered_bad_loans`, «Dudosos menos todas las provisiones» | (Bad loans − provisions + net foreclosed assets) / tangible equity. Provisions include those of healthy loans |
| `cet1_ratio`, `cet1_headroom` | CET1 / risk-weighted assets; less the requirement, in points and in money |
| `rwa_density` | Risk-weighted assets / total assets, marked as two perimeters |
| `loans_to_deposits` | Net loans / deposits, both from the balance sheet. The bank's own ratio is quoted beside it: Bankinter prints 94.8 % (p. 203) and the balance sheet gives 83.9 % |
| `bond_gap` | (Fair value − book value of bonds at amortised cost) / CET1, before tax |
| `payout`, «Pagado en el año / beneficio» | (Dividends paid in the year + `share_repurchases`) / (owners' profit − coupon) |

**When there is no figure**

- **Principal not answered**: `hybrid_capital_not_answered` blocks tangible equity, TBV and ROTE. It is needed at three
  closings. **Coupon not answered**: `hybrid_coupon_not_answered` blocks ROTE, PER and payout. Assuming zero raises
  Bankinter's ROTE from 18.1 to 18.8 %; taking only the 6.85 of the earnings note, Unicaja's from 9.6 to 10.0 %.
- **Older years** without those answers are gaps, and the note says it. Graham's growth is then «no se puede comprobar»,
  naming what is missing.
- **Loss year**: `rote` is printed negative; `per` and `payout` are «no aplicable».
- **Tangible equity ≤ 0**: no `rote`, `price_tbv` or leverage.
- **Discontinued result not zero, or assets held for sale over 1 % of assets**: no figure that puts the income of
  continuing business over an average balance. `rote` stays, with its sentence.
- **No opening balance**: a gap. A closing balance never stands in for an average.
- **`regulatory_charges` not answered**: `efficiency` is a gap and the bank's own ratio is shown with its definition.
- **High inflation**: the figures stand; the skill asks for the size of the adjustment.

## E. The first page

Worked by hand from the documents; prices come from the engine.

| # | Row | Bankinter 2025 | 2024 | ING 2025 | Unicaja 2025 |
|---|---|---|---|---|---|
| 1 | Precio / valor contable tangible | price | | price | price |
| 2 | ROTE, tras el cupón de los AT1 | 18.1 % | 17.4 % | 13.0 % | 9.6 % |
| 3 | …de dónde sale: rentabilidad de los activos × apalancamiento | 0.83 % × 21.8 | 0.78 % × 22.2 | 0.61 % × 21.4 | 0.61 % × 15.6 |
| 4 | PER, con el beneficio del accionista | price | | price | price |
| 5 | Margen de intereses / activos medios | 1.77 % | 1.94 % | 1.42 % | 1.53 % |
| 6 | Eficiencia, con tasas y fondos de garantía | al menos 36.2 % | al menos 38.4 % | 54.6 % | 46.5 % |
| 7 | Coste del riesgo, and the worst year of the series | 0.40 % | 0.47 % | 0.19 % | 0.26 % |
| 8 | Morosidad, según el banco (with its base) | 1.94 % | 2.11 % | 1.2 % | 2.1 % |
| 9 | CET1 y margen sobre lo exigido (rules, date) | 12.7 %; +4.4 pts | 12.4 %; +4.4 | 13.1 %; +2.1 | 16.0 %; +7.3 |
| 10 | Liquidez: LCR (basis) y créditos / depósitos | 181 %; 84 % | —; 89 % | 140 %; 100 % | 300 %; 64 % |
| 11 | Pérdida latente en bonos / CET1 | −0.8 % | −5.4 % | −2.4 % | −1.0 % |
| 12 | Valor contable tangible por acción más dividendos | +18.0 % | | +13.0 % | +11.1 % |
| 13 | Pagado en el año / beneficio | 49 % | | 117 % | 60 % |

Every row is there even when it is a gap. A second table gives the years. Rows 1 and 2 lead: the BIS study of 72 banks
(Bogdanova, Fender and Takáts, 2018) finds that ROE and bad loans explain price-to-book best. Row 3 is there because the
ECB's 2010 report warns that a high ROE may only mean little equity.

Fixed sentences. The engine prints each one when its condition is true, and never otherwise:

| Condition | Sentence |
|---|---|
| `rote_printed` is more than 0.1 points from `rote` | «El banco publica un ROTE del X %; aquí es del Y %. Su definición: «…».» |
| Charges answered for both years, and the two ratios move with 0.5 points of difference | «Sin tasas ni aportaciones a fondos, la eficiencia pasa del X % al Y %; con ellas, del W % al Z %.» No cause is named |
| A part `in_equity` | «Además, N se cargaron directamente al patrimonio, fuera del beneficio.» |
| Assets held for sale over 1 % of assets | «El ROTE incluye el resultado del negocio en venta (N); los créditos y depósitos de la tabla no lo incluyen, el capital sí.» |
| Discontinued result, and nothing held for sale at the closing | «El ROTE incluye el resultado de la venta.» |
| `bond_hedges` recorded | «El valor en libros de los bonos ya recoge N de coberturas: que baje la pérdida latente no indica por sí solo que los bonos se hayan recuperado.» |
| No year of the series before 2015 | «La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo completo.» |
| `--rules transitional` | «El CET1 aplica reglas transitorias.» |
| `--average closing` | «El LCR es del día de cierre, no la media de doce meses.» |

With the hedges added back, Bankinter's gap would be −7.1 % in 2025 and −6.2 % in 2024: its fall from 5.4 to 0.8 % is
not a recovery.

## F. What is ruled out

A rule, not a gap: each says «no aplicable» and its reason.

| Ruled out | Reason | Read instead |
|---|---|---|
| Free cash flow, normalised or not; its yield; accruals | Lending and taking deposits are the operating cash flow | ROTE, payout, TBV plus dividends |
| EV and its multiples | Deposits are raw material, not financing | Price / TBV beside ROTE; PER |
| EBIT, EBITDA, their margins, interest cover | Interest is the cost of sales | Margin before losses; cost of risk |
| Net debt and its ratios | It would subtract customers' money | CET1 over the requirement |
| ROCE, ROIC | There is no capital employed apart from funding | ROTE and its two parts |
| Current ratio, working capital | The balance sheet has no current part | LCR, NSFR, loans / deposits |
| Lynch's net cash; capex | The cash belongs to depositors; capital limits growth, not plant | Retained profit against growth of risk-weighted assets |

**What still holds**

- **Graham.** Long record of profit and dividends, growth of EPS (recomputed), PER. Size by sales is «no aplicable», and
  no other threshold is invented. Current ratio and long-term debt are «no aplicable», never «suspenso». Price/book is
  kept, on tangible book.
- **Lynch.** Which kind of company it is, and whether growth in loans runs ahead of the market: fast growth is the first
  warning.
- **Dorsey.** Cost of deposits against the central bank's rate, switching costs and low costs. Size alone is no moat.
- **Buffett, Munger, Fisher.** Return on assets before leverage, who lends and how they are paid, candour on bad loans.

No fair multiple is given. Price/TBV and ROTE are shown side by side, and the note says which return the price needs
only as arithmetic (PER), without a cost of equity of ours.

## G. Breaks in the series

Today the breaks are constants in `basis.py` and `readings.py`, one accounting standard each, and there is no table of
them. Phase 1 makes one by kind, shared with insurers: break, first year, lines affected.

| Break | Lines cut | Rule |
|---|---|---|
| IFRS 9, 2018 | Loan losses, provisions, stages | Before the ESEF series. Figures of 2017 and earlier are only quoted, never joined |
| IFRS 17, 2023 | Gross income, costs, efficiency, equity | Only with an insurer inside. 2022 comes from the 2023 filing |
| CRR3, 1 January 2025 | Risk-weighted assets, CET1 ratio, density, headroom | Never one growth figure across 2024/2025. FinecoBank says that its 2024 is on the old rules |
| Transitional rules, 2025 to 2032 | The same | The basis is always printed. The output floor goes 50, 55, 60, 65, 70 % from 2025 to 2029 (article 465) |
| Merger or purchase | Every balance and total | Recorded by the session, see below. No growth of loans, deposits or income over it, and no average. Per-share figures stay |
| Business held for sale or sold | The same, that year | By the tags (section D) |
| **IFRS 18, 1 January 2027** | Net interest, gross income, costs | A new cut from the 2027 accounts. The Banco de España's *draft* circular lets a bank use its own basis for both margins (rule 55), so `GrossProfit` may stop being one measure |
| CECL, United States | Provisions | For the US phase. Not studied |

**A merger is a break of one company**, so no table knows it. `basis-reading` takes only accounting standards today; it
is **extended with one event, `perimeter`**: first year, the other company's name, a passage that holds that name, and
its page. It has no method. Unicaja and Liberbank (2021) is the case to test it with.

## H. Skill

- **`SKILL.md`**: the description and step 1 stop refusing the companies of row 1; step 2 confirms the kind; step 3
  records the figures in the order of the groups; step 4 gives no `--fcf-window` or `--lynch`; step 5 makes no peers
  table yet.
- **`references/bank.md`**: where each figure is; the twelve lessons; how to read KM1, CR1, LIQ1 and IRRBB1; comparisons
  that are not valid; which document to look for in the web of the bank.
- **`templates/note-bank.md`**, four pieces: «De qué vive: el margen y los tipos» · «Los créditos: qué puede salir mal»
  (sectors, countries, refinanced, legal cases) · «Los depósitos y la liquidez» (who, insured, bonds underwater) · «El
  capital y lo que llega al accionista» (requirement, AT1 and who ranks ahead, levies, payout). Two judgements:
  `banca.provisiones=<prudentes|justas|insuficientes|no_lo_se>` and
  `banca.depositos=<estables|mixtos|volatiles|no_lo_se>`.
- **Auditors**, four contrary theses in the existing order: A, the return comes from leverage and a good moment for
  rates, not from an advantage; B, losses are below what these loans will cost, and refinancing or provisions hide it;
  C, the capital or the funding is weaker than its ratio (transitional rules, latent losses, uninsured deposits); D,
  growth was bought with cheap loans, concentration or a purchase.
- **Questions the interrogation must ask**: who gets the coupon, is every issue in it, and is it in the profit; does
  each definition match its figure; what would the profit be with the worst cost of risk seen, and with rates 100 points
  lower by the bank's own table; where are the levies, and did any move to income tax; how much of the bonds is hedged,
  and what the gap would be without it; what part of deposits is insured and what the ten largest depositors hold, or
  why it is not known; how many loans were refinanced; is CET1 transitional; has the Pillar 3 been republished; is there
  high inflation in a subsidiary, and how much; what does the parent receive from its subsidiaries.
- **`check-note`**, for this kind. Each rule reads the **references** of a paragraph and not its words, and has one
  failing fixture:
  1. `efficiency`, `bad_loan_ratio`, `rote_printed`, `cet1_ratio` or `lcr` without the reference to its definition or
     basis;
  2. `price_tbv` without `rote`;
  3. a growth or an average whose years cross a break of G;
  4. a metric that is ruled out in F, or any figure of a candidate;
  5. `payout` without `share_repurchases` answered, when the label «solo dividendos» is not used.

## Acceptance

Tolerance: 0.5 % of an amount, 0.1 points of a percentage, 1 basis point of cost of risk.

**Bankinter**, consolidated accounts in the CNMV register (pp. 12–15, 17, 47, 74, 80, 82, 93, 112, 115, 134, 143, 167,
202–203); the CET1 requirement from the group's annual report, p. 32, whose p. 18 gives the 8.36 % as of 2024:

| | 2025 | 2024 |
|---|---|---|
| Assets | 131,018.9 | 121,971.8 |
| Loans / deposits of customers | 80,675.9 / 96,190.2 | 77,060.3 / 86,308.7 |
| Equity / intangibles / minorities | 6,411.5 / 370.9 / 0 | 5,877.7 / 320.4 / 0 |
| Tangible equity | 6,040.6 | 5,557.3 |
| Net interest / gross income | 2,237.1 / 3,046.9 | 2,278.4 / 2,901.5 |
| Costs (administration + amortisation) | 1,099.5 | 1,053.8 |
| Charges, `in_income` (p. 93), deposit tax not quantified | 4.3 | 3.8 + 95.0 |
| Loan losses | 312.5 | 359.1 |
| Profit / AT1 coupon | 1,090.0 / 41.35 | 953.0 / 30.76 |
| **ROTE** (printed) | **18.08 %** (20.03) | **17.44 %** (18.99) |
| Net interest / average assets | 1.77 % | 1.94 % |
| Efficiency without charges; with them (printed) | 36.03; 36.18 % (36.09) | 35.12; 38.42 % (36.32) |
| Cost of risk | 39.6 bp | 47.5 bp |
| Bad loans / base, guarantees in it | 1,811.7 / 93,184.1 = 1.94 % | 1,883.8 / 89,204.4 = 2.11 % |
| Provisions (cover printed) | 1,230.0 (67.89 %) | 1,296.8 (68.84 %) |
| Bad loans less all provisions / tangible equity | 9.9 % | 10.9 % |
| CET1 / RWA | 5,781.4 / 45,453.9 = 12.72 % | 5,272.2 / 42,475.6 = 12.41 % |
| Requirement; headroom | 8.36 %; 4.36 pts, 1,982 | 8.01 %; 4.40 pts, 1,869 |
| Bonds: fair value − book | −43.5 | −284.4 |
| Shares, issued less treasury (898,866,154 less 169,882 and 189,086) | 898.696 M | 898.677 M |
| TBV per share | 6.72 € | 6.18 € |
| TBV per share plus 516.7 paid (0.575 €) | +18.0 % | |
| Paid in the year / profit; proposed for the year | 516.7 = 49.3 %; 545.0 | |

The 46.7 of own shares bought in 2025 are trading: 45.3 were sold. The 2024 averages use equity of 5,323 and assets of
113,012 at the end of 2023, from the tags of the 2024 filing. The CET1, risk-weighted assets and ratio of 2024 match the
EBA's transparency exercise to the unit.

**Unicaja**, consolidated accounts in the CNMV register (pp. 19–23, 45, 110–112, 193–199, 213, 250, 316, 345–346), 2025
and 2024: equity 7,091 and 6,740, less minorities 17 and 0.4, intangibles 105 and 89 and AT1 of 547.4, gives tangible
equity of 6,421 and 6,103 (6,012 in 2023). Profit 632.4 and 573.3, less a coupon of 6.850 + 24.375 = 31.2 each year:
**ROTE 9.60 and 8.95 %** (printed 9.8 and 9.1). Costs 954.0 and 905.5; gross income 2,094.7 and 2,040.9; charges 0.5
`in_income` + 20.3 `in_tax`, and 0.4 + 88.3 `in_income`: efficiency 46.53 and 46.69 % with them, 45.53 and 42.52 %
without (printed 45.5 and 44.4). Bad loans 1,033 / 48,278 and 1,292 / 47,645. CET1 4,754 / 29,647 = 16.04 %, against
8.73 %. Shares 2,568.885 and 2,569.277 million; TBV per share 2.500 and 2.376 €. Paid in the year 358.5 = 59.6 % (p.
111).

**ING** (annual report pp. 28–29, 218, 221–222, 257–258, 290, 317; Pillar 3 pp. 13–14, 38–39): tangible equity 48,188
and 48,980; ROTE 13.02 % (printed 13.6); net interest on assets 1.42 %; efficiency 54.6 and 53.6 % with 866 and 882 of
charges `in_costs`; cost of risk 18.6 bp; TBV per share 16.60 and 15.82 € on 2,902.4 and 3,096.3 million shares; bonds
−1,071 and −1,970; CET1 13.08 and 13.56 %. Requirement 11.03 % (4.5 + 0.93 + 5.60 of buffers), so 2.05 points and 6,985
of headroom; the 15.25 % printed beside it is of total capital. Paid in the year: 3,691 of dividends to its owners and
3,705 under programmes whose shares are cancelled, over 6,327 = **116.9 %**.

**Sabadell 2024 and 2025**, only for the charges, from the tagged notes: costs 2,262 and 2,288; gross income 4,958 and
4,896; `in_income` 24.7 + 38.0 + 191.9 and 29.6 + 40.0; `in_tax` 0 and 123. Efficiency 48.28 and 49.96 % with charges,
43.40 and 46.08 % without. No cost of risk or margin on assets in 2025, with the sentence of the business held for sale.

**FinecoBank 2025 and 2024**: candidate, then `kind_not_ready` (loans 17.1 and 18.0 %). Hand-made facts from its report
test the formula with AT1 inside equity: tangible equity 1,929.7, ROTE 33.6 %.

**Others**: CaixaBank and KBC `kind_not_ready`, insurance 12.0 and 4.4 %. BBVA stops as a candidate until its insurance
is recorded; it is not an acceptance case until it is worked by hand, with its high inflation and its minorities. The
parent-only accounts of Bankinter are refused. Merlin, Insur, Pluxee, Inditex and the other frozen companies do not
change by one byte.

**Trap tests**, one for each: the two new tags and the shares of the test for a bank; FinecoBank 2024, which its tags
alone would accept; BBVA without insurance, which is pending; loans with bonds inside; FinecoBank's charges in two
places (4.1 `separate`, 8.4 `in_equity`) and Sabadell's; Italian costs of 592; owners' equity that is own funds; costs
with loan losses inside; EPS of 1,050; LCR of 958 %; two impairment tags that disagree; principal, and coupon, not
answered; a coupon with one issue missing; a dividend tag with the coupon inside; a «programa de recompra» for staff;
assets held for sale without a sale; a merger in the series; a loss year; tangible equity under zero.

## Phases

Each can be merged alone.

0. **Close the hole.** The test for a bank with the two new customer tags, FinecoBank and BBVA as tests, and Coface,
   Renault and the frozen companies as counter-tests. Useful by itself, today, whatever happens to the rest.
1. **Shared base** with insurers: see the next section. No company changes.
2. **Lenders, all of this document.** *2a* engine, with `bank` answering `kind_not_ready` outside the tests; *2b* skill,
   template and auditors, which opens it. After 2b, Bankinter, Unicaja and ING have a note.
3. **Banks with an insurer** (CaixaBank; KBC also sits at 49.7 % of net interest in income, on the limit). The insurer
   changes income, costs, averages and the capital perimeter.
4. **Banks that live on fees** (FinecoBank, Renta 4): client assets, net flows, fee over assets.
5. **Peers table** for banks, only between figures with the same definition.
6. **United States**: needs real filings captured first; every concept is unchecked.

Cut because they cost more than they help now: reading the Pillar 3 hub, the rate shocks as measures, a figure for a
"normal" year of losses (there is no full cycle in the series), a cost of equity of ours, and tables of loans by sector.

## Shared with insurers

Built once, in phase 1. This document owns the test for a bank and the wording of these ids; the insurers' design can
copy the table:

| Id | Unit | Wording, the same for both kinds |
|---|---|---|
| `insurance_liabilities` | money | Liabilities for insurance contracts issued, on the balance sheet. Investment contracts without insurance risk are out. `absent` only with a page that shows none |
| `hybrid_capital` | money | Principal, at the closing, of perpetual instruments booked **inside equity**, every issue added. An instrument booked as a liability is `absent` here |
| `hybrid_coupon` | money | What was paid in the year on perpetual instruments and charged **to equity and not to profit**, every issue added, as the page charges it. It counts also when the principal is a liability (Bankinter) |
| `shares_outstanding` | shares | Shares issued less treasury shares, at the closing, with both pages. Never the average |
| `dividends_paid` | money | Cash dividends paid in the year to the owners' ordinary shares. Only when the tag also holds the coupon, the minorities' part or something else |
| `share_repurchases` | money | Amount paid in the year under a programme whose stated purpose is to reduce capital or to return cash to shareholders. **Out**: shares to deliver to staff, a liquidity contract, trading. If a programme mixes both and the split of what was *paid* is printed, only the first part; if not, the row says so |
| `payout` (formula) | fraction | (Dividends paid in the year + `share_repurchases`) / (owners' profit − `hybrid_coupon`). Without `share_repurchases` it is labelled «solo dividendos». A loss gives «no aplicable» |

The name of the programme decides nothing: Línea Directa's and Unicaja's «programa de recompra» served staff pay. Alm.
Brand's of 2024 mixes both, 150 and 70 MDKK (p. 29), but those are its ceilings up to January 2025, not what was paid.

| Piece | Note |
|---|---|
| Registry of kinds | **Every** test of `kind != general` asks the registry: `latest.py`, `sharecount.py`, `compare.py`, `cli.py`, `esef/pipeline.py`, `calc.py` (`Grid.real_estate`, which is true for any kind that is not general) with its users in `metrics/` and `analysis.py`, and `report.py`. A test lists them and fails when a new one appears |
| Candidate and its pending code; rule-out table and first-page list by kind | The same mechanism, different content |
| Own maximum for each percentage; auditor groups by kind; compulsory qualifiers; `absent` as an answer | `--perimeter`, `--as-of` and `--excludes` are common. Banks add `--rules`, `--average` and `--base` |
| Tangible equity, price / TBV, PER without the tagged EPS | One formula, on `Equity` − minorities |
| Table of accounting breaks, and `perimeter`; regulatory report as a cited PDF | IFRS 17 and IFRS 18 are in both; Pillar 3 and the solvency report |

The test for a bank goes first. A group that it names a bank is never an `insurer`; CaixaBank waits here for phase 3.

## Risks

- **Many figures by hand**, about 30 for a first page. The groups are ordered so that the report opens with group 1.
- **A right figure with a wrong definition.** The qualifiers and the arithmetic of CET1, provisions and ROTE catch part
  of it.
- **Small sample.** The limits of A come from six lenders, five of them Spanish, and a few banks near them. The one
  third and the one half have no filing between 6 and 55 % of deposits.
- **Few years, all of them good.** The page must say it, or a low cost of risk will read as quality.
- **Documents move.** A Pillar 3 can be replaced after the note; the note carries the date of the version read.

## Decisions the owner may want otherwise

| # | Decision | Recommendation and reason |
|---|---|---|
| D1 | Merge phase 0 now | **Yes.** Today a bank gets an ordinary report |
| D2 | Leave out CaixaBank at first | **Yes**, though it is a bank that you may well want: its insurer moves income, costs, averages and the capital perimeter. If you want it soon, phase 3 goes before anything else |
| D3 | Leave out FinecoBank and Renta 4 | **Yes.** The first page would say nothing of client assets, which is what they live on |
| D4 | Our ROTE above the bank's | **Yes.** The coupon is not the shareholder's; the printed one goes beside it |
| D5 | Levies inside efficiency, also those in income tax | **Yes.** It is the nearest to one basis that the reports allow, not an equal one: a levy without an amount is only quoted. It costs one more figure a year |
| D6 | Pillar 3 as a PDF that is read | **Yes.** It is republished often and has no documented interface |
| D7 | No "normal year" profit | **Yes.** The worst year seen is shown instead |
| D8 | Leave the fee for monetisable tax assets out of the charges | **Yes.** It buys a State guarantee and is not a tax on banking. With it, Unicaja's efficiency would be about half a point higher in both years |

## Verified and not

**Verified**: every figure above with a page; the test for a bank, run on every filing kept in the caches of banks and
insurers and in `tests/golden/esef`; today's answers of `financial_kind`, run; the CRR articles cited, in the EBA's
consolidated text of 26 June 2026; the ECB's note on Pillar 3 and its annex; the Banco de España's draft circular
(pp. 1–2, 17–18, 48).

**Not verified**

- **The Pillar 3 reports of FinecoBank and ING read here are the first versions** (ING's is of 4 March 2026), and the
  ECB lists both banks as having published again. The current one of ING was asked for once and not found.
- Printing a page of the CNMV register to PDF, and whether its page numbers stay the same.
- Coupons before or after tax. Bankinter's 41.35 fits its three issues after 30 % of tax (59.0 × 0.7); Unicaja's 31.2 is
  before tax, and its own ratios take off 23.6 (p. 347) without saying why. With 23.6 its ROTE would be 9.7 %.
- How ING books the interest of its AT1, beyond the absence of a line in equity; Unicaja's requirement for 2024 and its
  deposit tax; the fair value of FinecoBank's bonds; Bankinter's leverage ratio at the end of 2025.
- Any US bank or `us-gaap` concept; CECL, IAS 32 and IAS 33 texts; Santander, BNP and Adyen, whose filings did not
  download, so no investment bank and no payment company was tested; that the published circular keeps the draft's
  words.
