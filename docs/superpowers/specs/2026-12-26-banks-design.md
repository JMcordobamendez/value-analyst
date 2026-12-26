# Banks: European lenders under IFRS

Third version, reviewed twice, 2026-12-26. It extends the "kinds of company" of `2026-12-22-real-estate-design.md`
(decision 0017) and shares its base with `2026-12-26-insurers-design.md`. It is based on the 2025 reports of Bankinter,
ING, Unicaja and FinecoBank, and on the tagged accounts of BBVA, CaixaBank, Sabadell, Openbank, Renta 4, KBC and
Renault. Amounts are in million euros unless said. Page numbers are of the PDF; for Bankinter and Unicaja, page blocks
of the CNMV register (section B). Sources and hand calculations are in `.superpowers/banks/research.md`, outside git.
The plan is written once the branch that changes `report.py`, `reasons.py`, `keyfigures.py`, `metrics/real_estate.py`
and `data/printed_measures.toml` is merged.

## Why

**A bank passes today as an ordinary company.** `read_report` and `financial_kind` were run, offline, on eleven filings
of the year 2025. FinecoBank gives `None`: it tags its loans and deposits with `…AtAmortisedCost` names that are not in
`financial_concepts.toml`, and nothing else stops it. BBVA uses the same names and is stopped only by
`CashAndBankBalancesAtCentralBanks`, like Openbank. The other seven are refused by their loans.

**Lifting the refusal alone would print wrong figures.** Deposits are the raw material of a bank, not its debt, so free
cash flow, enterprise value, net debt, ROCE and the current ratio have no meaning. Damodaran (2009, pp. 5–7) gives the
same reason: debt is not separable from operations, and reinvestment cannot be measured.

## What the reports teach

1. **Four banks, four efficiency ratios.** Deposit-guarantee payments and bank levies are inside costs at ING (866 of
   12,583, pp. 28–29), inside *gross income* at Bankinter (p. 93) and Unicaja (p. 250), and outside the ratio at
   FinecoBank. In 2025 part of them moved to **income tax**: Sabadell books 123 there, after 191.9 of the old levy in
   other operating expenses in 2024; Unicaja 20.3 (p. 199), after 88.3.

   | Costs / income | Printed, 2024 → 2025 | Without charges | Charges counted as costs |
   |---|---|---|---|
   | Bankinter | 36.3 → 36.1 % | 35.1 → 36.0 % | **38.4 → 36.2 %** |
   | Sabadell | — | 43.4 → 46.1 % | **48.3 → 50.0 %** |
   | Unicaja | 44.4 → 45.5 % | not known | **at least 46.7 → 46.5 %** |
   | FinecoBank | 25.2 → 27.1 % | 25.2 → 27.1 % | **28.0 → 27.4 %** |
   | ING | 53.6 → 54.6 % | 49.7 → 50.9 % | 53.6 → 54.6 % |

   Without its 123, Sabadell would seem to improve, to 47.5 %. **A charge can be printed with no line**: Unicaja's tax
   on deposits, 22.7 and 21.4, is only in a table of taxes paid (p. 559). It may be inside the «Tributos» of its costs,
   37.6 and 35.5 (p. 274), but no passage says so, and the ratio without charges changes with the answer.
2. **The printed ROTE is not one measure.** Bankinter prints 20.0 % (p. 203) and we get 18.1 %; ING 13.6 and 13.0 %;
   Unicaja 9.8 and 9.6 %. Each has its own definition.
3. **AT1 bonds are treated in three ways.** Bankinter: a liability, with the coupon charged to reserves and not to
   profit. Unicaja, Openbank, FinecoBank and KBC: inside equity (547, 1,200, 500 and 2,500). ING: a liability; we found
   no coupon charged to equity, so nothing is taken off. So principal and coupon are two questions. **The
   earnings-per-share note may take off only part**: Unicaja's takes off 6.850 (p. 110) and not the 24.375 of its second
   issue, also paid from equity (pp. 112, 196).
4. **The tagged EPS cannot be trusted.** Bankinter's basic EPS of 1.21 € does not take off the coupon; its "diluted"
   1.17 € does. Renta 4 tags 1,050.0. BBVA tags dividends per share of 1.76, which is its EPS.
5. **`EquityAttributableToOwnersOfParent` can be another thing.** At CaixaBank it is 38,962, its "own funds" before
   other comprehensive income; total equity is 38,526. At Renta 4 it is the profit of the year.
6. **`OperatingExpense` can hold the loan losses.** At ING it is 13,887, and the ratio would be 60.3 % and not 54.6 %.
7. **One date, three bad-loan ratios.** Bankinter at the end of 2024: 2.11 % by its own measure, with guarantees in the
   base; 2.49 % by the EBA's. At ING, 1.2 % of all exposures, or 1.54 % of loans in its Pillar 3.
8. **LCR is two measures.** Bankinter's 181 % (p. 143) is at the closing date. ING's 140 % is the mean of twelve month
   ends, which is what article 451a of the CRR asks for in Pillar 3.
9. **A sale breaks every average, from the day it is agreed.** At the end of 2025 Sabadell had agreed to sell TSB and
   still owned it: 52,549 of its assets are held for sale (626 a year before), and 383 of its profit is discontinued.
   Loans go from 158,876 to 120,770, and the 2024 balance is not restated.
10. **Charges can go round the profit.** FinecoBank took 8.4 of an Italian levy straight to equity (p. 386).
11. **FinecoBank is not mainly a lender.** Its tagged "loans to customers", 80.6 % of assets, are mostly government and
    other bonds: the loans are 6,378 (p. 15), 17 %. Its tagged costs, 592, are not its costs either: 232.8 are taxes and
    expenses that it charges to customers, and the printed total is 356.3 (pp. 77, 285).
12. **The tagged dividend is not what the shareholder got.** Unicaja's 389.4 (p. 23) hold 31.2 of AT1 coupon; ING's
    3,884 hold what its minorities got (its owners, 3,691, p. 221); FinecoBank's 489.0 compare with 452.6 paid (p. 28).
    "Repurchase" is no better: in 2025 Unicaja bought 190.8 of its own shares and sold 189.9, and its «programa de
    recompra» was for the variable pay of its managers (p. 715). In 2024 it did cancel 83.4 million, 99.8 (pp. 193,
    196), and no passage found says why it had bought them.

## Phase 0: the test for a bank, shared with insurers

**What changes.** Built first and alone, it closes the hole of FinecoBank and nothing else. One function in
`esef/scope.py`, asked by `financial_kind` after today's list of bank tags and before the insurers'. It reads the
`ifrs-full` facts of the latest `Assets` date, and a zero is no evidence:
- **A company is named a bank when its customers' deposits are at least one third of `Assets`, or its loans to customers
  at least one half.**
- Deposits are `DepositsFromCustomers` or `DepositsFromCustomersAtAmortisedCost`; loans, `LoansAndAdvancesToCustomers`
  or `LoansAndAdvancesToCustomersAtAmortisedCost`. If a filing has both of a pair and they agree, the plain one counts.
  If they differ, the larger share decides the name.
- It is a share, not the presence of a tag, so that no industrial group with a finance arm is newly refused. The two
  interbank twins are not added: Coface has `DepositsFromBanksAtAmortisedCost` and is not a bank.

**Message**, the one of today with the new evidence: «… is a financial company (bank:
ifrs-full:DepositsFromCustomersAtAmortisedCost is 87.0 % of Assets at 2025-12-31): banks and insurers are out of scope
in phase 1».

**What does not change.** Any tag of today's list still refuses by its presence. No figure, command, option or stored
company changes: the refusal comes before anything is stored. The SEC and PDF routes are not touched. Every filing kept,
latest closing, as a share of assets:

| Filing | Deposits; loans | Result |
|---|---|---|
| **FinecoBank** 2025; 2024 | 87; 81 % (as tagged). 86; 79 % | Bank. **The only new refusal** |
| BBVA | 58; 54 % | Bank. Today refused only by its central-bank line |
| Bankinter, ING, CaixaBank, Unicaja, Sabadell, Renta 4 | 73, 68, 67, 77, 55, 86 %; 62, 68, 57, 49, 49, 13 % | Bank, as today |
| KBC, Openbank | no customer tag | Not named. Refused as today by interbank or central-bank tags |
| Coface | 6 %; no tag | Not a bank. Refused as today as an insurer |
| Línea Directa (4), Gjensidige (2), Mapfre, Revo, Alm. Brand; Renault, Merlin, Insur, Pluxee, Inditex, Unilever, Diageo | no tag | Not a bank |

The nearest on each side of one third are 55 and 6 %, and no filing is decided by loans alone: the limits are
judgements. Renault, if it tagged them, would have 25 and 47 %.

**Fixtures**
1. FinecoBank, real facts of 2025 and of 2024: refused, with that message.
2. BBVA, real facts **without its central-bank line**: refused by the new tags. With that line it already is today.
3. Made by hand: deposits alone at one third; loans alone at one half; both just under, which is not a bank.
4. A plain tag and its twin, equal; and different, one on each side of the limit. Asked of the function itself, since
   today's list already refuses the plain one.
5. Coface without its insurance tags: not a bank. It is the one real counter-test.
6. Renault and the frozen companies: same answer as today. They tag none of these lines, so they prove little.

**From phase 1** only this test *names* a bank. A company that it names, by any of the four tags, cannot be `general`
with `--kind`, nor can one with a tag of today's list. With interbank or central-bank lines alone, the refusal asks for
the kind.

## A. Scope of the first phase

| Company | Answer |
|---|---|
| Lender listed in the EU or EEA, ESEF, IFRS: loans to customers ≥ 40 % of assets and net interest ≥ 50 % of gross income | **Accepted** |
| The same, with insurance liabilities over 3 % of assets (KBC 4.4 %, CaixaBank 12.0 %) | `kind_not_ready` until phase 3; over 15 %, refused: `bank_with_insurer` |
| The same, with a business held for sale or discontinued (Sabadell 2025) | Accepted; every ratio of income over an average balance is a gap that year, except ROTE (section D) |
| Bank living on fees: broker, asset manager, private bank (FinecoBank, Renta 4) | `kind_not_ready`: needs client assets and flows |
| Investment bank, or universal bank with a large trading book | `kind_not_ready`. Expected to fall under 40 % of loans; none could be tested |
| Payment company, with or without a bank licence | Not a `bank`. Client funds are not deposits it lends. If bank tags refuse it today, it stays refused |
| Listed only for its bonds (Openbank) | Refused today by its central-bank tag. No code tells the reason: the skill stops at step 1, as there is no share to value |
| Industrial group with a finance arm (Renault, half of whose balance is a bank that only its own tags show) | Stays `general`, with the existing `limite.financiera_cautiva` of the skill |
| Parent-only accounts | Refused figure by figure: `perimeter_not_group` (section B) |
| United States; United Kingdom, Switzerland | Refused as today by SIC code, with no `us-gaap` concept checked; refused, for lack of a report read |

The loans test alone stops FinecoBank every year (its real loans are 17 and 18 % of assets). The interest test, on the
mean of the two years, is a **precaution with no case yet**. The insurance limit is low because at KBC 559 of operating
expenses already sit inside the insurance result. All four limits are judgements placed in the gaps of this sample.

### From candidate to bank

1. `valor fetch <LEI> --kind bank --kind-reason "<passage and page>"` stores the company as a **candidate**. Today
   `fetch` refuses before storing and `printed-measure` needs a stored company, so nothing could be recorded.
2. On a candidate only recording and document commands work. Metrics, tables, comparison and reports stop with
   `bank_check_pending`, which names what is missing. **No figure is ever computed for a candidate.**
3. Four inputs, each tagged or recorded: loans to customers, net interest income, gross income (both years) and
   insurance liabilities (`InsuranceContractsThatAreLiabilities`, else `InsuranceContractsIssuedThatAreLiabilities`; the
   larger if both). A missing one is **pending: never zero, never passed**. BBVA has no standard insurance tag.
4. `customer_loans` is **always** recorded from the page, without bonds, **for each closing used**: three for two years
   of cost of risk. If it equals the tag, the tag is confirmed; if not, it replaces it. One confirmation may name
   several closings, one by one, when its passage shows them. A closing without an answer is a gap,
   `customer_loans_not_answered`, and is never averaged with an answered one. FinecoBank 2024 would pass with its tags
   alone.
5. With the four, the limits apply by themselves. `--kind` cannot lift a failed check.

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
| Dividends paid | `DividendsPaid`, or the cash-flow line | Never used alone: it may hold the AT1 coupon or the minorities' part (lesson 12) |
| Shares at year end | **No tag**: none in Bankinter, Sabadell or FinecoBank | From the page |
| Held for sale | `NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSaleOrAsHeldForDistributionToOwners` | Loans, deposits and bad loans leave it out; capital does not |
| Assets, intangibles, owners' profit, discontinued result | Existing lines | None |

A recorded figure replaces the tag and the report says the difference, as for insurers. The Spanish format has also an
identity: gross income − costs − provisions − loan losses ± the minor lines = profit before tax.

### Printed, recorded with `valor printed-measure`

**N**: needed for the first page. **o**: optional. **t**: only when the tag is missing or wrong. D: compulsory
definition. Three groups: check and result, down to `rote_printed`; credit, down to `foreclosed_net`; capital and
funding.

| Id | Unit | | D | Must carry |
|---|---|---|---|---|
| `customer_loans` | money | N | no | Net, without bonds. Always from the page, each closing used |
| `insurance_liabilities` | money | N if no tag | no | Shared, see below |
| `net_interest_income`, `gross_income`, `loan_impairment` | money | t | no | |
| `operating_costs` | money | t | yes | After expenses recovered from customers |
| `regulatory_charges` | money | N | yes | Each part with its place, see below |
| `hybrid_capital`, `hybrid_coupon`, `shares_outstanding` | money, money, shares | N | no | Shared |
| `dividends_paid` | money | N | no | Shared. Always from the page. Compared with the tag, and the report tells the difference |
| `share_repurchases` | money | o | no | Shared. Without it row 13 says «solo dividendos» |
| `rote_printed`; `efficiency_printed` | fraction | N; o | yes | The bank's own words |
| `bad_loans`, `bad_loan_base` | money | N | yes | Stage 3, and the exposure it is divided by. `--base loans\|loans_and_guarantees\|all_exposures` |
| `bad_loan_ratio` | fraction | N | yes | The same base. Checked against the division of the two: `bad_loans_disagree` |
| `credit_provisions`; `coverage_printed` | money; fraction | o | yes | *All* provisions; checked against each other: `coverage_disagrees` |
| `refinanced_loans`, `foreclosed_net` | money | o | no | |
| `cet1_capital`, `risk_weighted_assets` | money | N | no | `--rules transitional\|full`, `--as-of` |
| `cet1_ratio_printed` | fraction | N | no | The same two. Checked against the division: `cet1_disagrees` |
| `cet1_requirement` | fraction | N | no | Pillar 1 + Pillar 2 requirement + buffers. Supervisory guidance is not in it |
| `lcr` | fraction, up to 2,000 % | N | no | `--average closing\|twelve_months` |
| `bonds_book`, `bonds_fair_value` | money | N | no | Bonds at amortised cost only |
| `bond_hedges` | money, may be negative | o | no | Hedge adjustment inside the book value, with its sign |
| `nsfr`; `insured_deposits` | fraction, up to 1,000 %; money | o | no; yes | `--as-of`; often not printed |

Today a percentage over 100 is refused. FinecoBank's LCR is 958 %, so each measure has its own maximum. **The tolerance
of every check is the printed rounding**, that of the ratio and that of its two amounts.

**How many, for Bankinter and two years: 33 records needed and 19 optional.** One each for insurance, AT1 principal and
printed ROTE; two for loans (the closings of 2025 and 2024 in one passage, that of 2023 in the report of 2024); two each
for the other fourteen. AT1 inside equity adds two; poor tags, up to eight.

**`regulatory_charges`** is one measure for the year. Its parts say where each one was booked, with the closed list
`in_income`, `in_costs`, `separate`, `in_tax`, `in_equity`, `unknown`: `--part 29.563@<page>:millions/in_income --part
123@<page>:millions/in_tax`. What counts: payments to deposit-guarantee and resolution funds, taxes on deposits, and
taxes on a bank's margins, income or balance sheet, **wherever they are booked**. Ordinary corporate tax does not, nor
the fee for monetisable tax assets, which the note tells when printed (Unicaja, 21.3, p. 250). Two cases leave the ratio
open:
- **A place without an amount** (the deposit tax inside «Otros» at Bankinter, p. 93): quoted with `--unquantified`. Row
  6 says «al menos», and the ratio without charges «como mucho».
- **An amount without a place** (Unicaja's deposit tax): `unknown`, only after looking for the line in the accounts. The
  amount is told and not added, row 6 says «al menos», and the ratio without charges is a gap, `charge_place_unknown`.
  An amount from a table of payments is said to be one.

**Perimeter.** For kind `bank`, every measure of results, balance or capital carries `--perimeter group|solo`,
compulsory. `solo` is refused with `perimeter_not_group`; no measure of a bank accepts it (for insurers, solvency does).
A group figure printed inside the parent's document is accepted with `group` and a passage that says it is the group's.
The session marks a document as parent-only when it stores it (`pdf-fetch --accounts parent`), and that passage is then
asked for in every figure of it. The engine does not detect it: Bankinter, S.A.'s own accounts have the same charges
note as the group's.

**What changes in `printed.py`**: a part gains an optional place and is kept with it, and one part alone is allowed for
the measures with places. Parts of opposite sign are allowed only in the measures that the catalogue marks: here,
`bond_hedges`, and `shares_outstanding`, which subtracts its `treasury` part. `absent` is an answer and not an effect:
`--absent`, with a page and a passage, is open to the measures that the catalogue marks (`insurance_liabilities`,
`hybrid_*`, `regulatory_charges`, `share_repurchases`, `refinanced_loans`, `foreclosed_net`, `bond_hedges`). It is of
one fiscal year, or of the years named one by one because the passage shows them. A year not named is a gap, not a zero.

**Which document.** The group's accounts, as a PDF. For Bankinter and Unicaja we have none: their sites answered 403,
which is final, and the CNMV register gives a tagged web page. A helper of phase 2 prints it with WeasyPrint, already a
dependency, the network blocked: one block per page, all the blocks, **each at the page size of the block** (Bankinter's
are A4 landscape, and the default page cuts off the charges of block 93). So page = block. It is stored with the
register's address and «impreso por nosotros de la página etiquetada».

**Told in the note with a passage, and not a measure**: rate sensitivity, MREL, leverage ratio, stages 1 and 2, sectors
and countries, wholesale maturities, legal cases. **Unknowable**: the loss of today's loans in a bad cycle, how fast
depositors would leave. ESEF starts around 2020, so **no European bank shows a credit cycle in the engine's series**,
and the page says so.

## C. The Pillar 3 report

**It is a PDF the analyst reads, not a file the engine parses.** It is cited by template, page and publication date.
Templates used: KM1 (capital, leverage, LCR, NSFR), CR1 (bad exposures), LIQ1 (stable retail deposits, an
*approximation* of insured ones), IRRBB1 (rate shocks), CC1 (capital deductions).
- **The annual report comes first**, and the Pillar 3 fills what it does not print. On the *same* basis, the document
  published last wins, and the note quotes both.
- **It is republished.** The ECB compared 108 banks at December 2025 and 85 published again, **Bankinter, Sabadell,
  Unicaja, BBVA, FinecoBank, ING and KBC among them**. So the version's date is recorded, an earlier year is taken from
  that year's report, and a figure from a copy known to be replaced carries «versión anterior a la corregida».
- **Two bases.** Capital covers the prudential group, usually without the insurer, and is never divided by the
  accounting assets. The EBA's data hub has no documented interface that we found: a later phase.

## D. Formulas

Averages are of the opening and closing balances.

| Metric | Formula |
|---|---|
| `tangible_equity` | `Equity` − minorities − `hybrid_capital` − goodwill and intangibles |
| `rote` | (Owners' profit − `hybrid_coupon`) / average tangible equity |
| `return_on_assets`, `asset_leverage` | (Owners' profit − coupon) / average assets; average assets / average tangible equity. Their product is `rote` |
| `tbv_growth_with_dividends` | (Closing TBV per share + dividends paid in the year / `shares_outstanding`) / opening − 1. Never the tagged dividend per share |
| `tbv_per_share`; `price_tbv`; `per` | Tangible equity / `shares_outstanding` of the same closing; price / TBV per share; price / ((owners' profit − coupon) / `shares_outstanding`). Never the tagged EPS. The page says that the shares are those of the year end, not the average |
| `efficiency` | (Costs + charges `in_income`, `separate` and `in_tax`) / (gross income + charges `in_income`). Those `in_costs` are already there; those `in_equity` or `unknown` are told with their amount, not added |
| `efficiency_without_charges` | (Costs − charges `in_costs`) / (gross income + charges `in_income`) |
| `net_interest_on_assets`; `cost_of_risk`; `losses_over_margin` | Net interest income / average total assets; loan losses / average net loans to customers; loan losses / (gross income − costs) |
| `uncovered_bad_loans`, «Dudosos menos todas las provisiones» | (Bad loans − provisions + net foreclosed assets) / tangible equity. Provisions include those of healthy loans. A gap if `credit_provisions` or `foreclosed_net` is missing |
| `cet1_ratio`, `cet1_headroom`; `rwa_density` | CET1 / risk-weighted assets; less the requirement, in points and in money. Risk-weighted / total assets, marked as two perimeters |
| `loans_to_deposits` | Net loans / deposits, both from the balance sheet. The bank's own ratio is quoted beside it: Bankinter prints 94.8 % (p. 203) and the balance sheet gives 83.9 % |
| `bond_gap` | (Fair value − book value of bonds at amortised cost) / CET1, before tax |
| `payout`, «Pagado en el año / beneficio» | (Dividends paid in the year + `share_repurchases`) / (owners' profit − coupon) |

**When there is no figure**
- **Principal not answered**: `hybrid_capital_not_answered` blocks tangible equity, TBV and ROTE. It is needed at three
  closings. **Coupon not answered**: `hybrid_coupon_not_answered` blocks ROTE, PER and payout. Assuming zero raises
  Bankinter's ROTE from 18.1 to 18.8 %; taking only the 6.85 of the earnings note, Unicaja's from 9.6 to 10.0 %.
- **Older years** without those answers are gaps, and Graham's growth «no se puede comprobar», naming what is missing.
- **Loss year**: `rote` is printed negative; `per` and `payout` are «no aplicable». **Tangible equity ≤ 0**: no `rote`,
  `price_tbv` or leverage. **No opening balance**: a gap; a closing balance never stands in for an average.
- **Discontinued result not zero, or assets held for sale over 1 % of assets**: no figure that puts the income of
  continuing business over an average balance. `rote` stays, with its sentence.
- **A charge `unknown`**: no `efficiency_without_charges`. **`regulatory_charges` not answered**: `efficiency` is a gap
  and the bank's own ratio is shown with its definition.

## E. The first page

| # | Row | Bankinter 2025 | 2024 | ING 2025 | Unicaja 2025 |
|---|---|---|---|---|---|
| 1 | Precio / valor contable tangible | price | | price | price |
| 2 | ROTE, tras el cupón de los AT1 | 18.1 % | 17.4 % | 13.0 % | 9.6 % |
| 3 | …de dónde sale: rentabilidad de los activos × apalancamiento | 0.83 % × 21.8 | 0.78 % × 22.2 | 0.61 % × 21.4 | 0.61 % × 15.6 |
| 4 | PER, con el beneficio del accionista | price | | price | price |
| 5 | Margen de intereses / activos medios | 1.77 % | 1.94 % | 1.42 % | 1.53 % |
| 6 | Eficiencia, con tasas y fondos de garantía | al menos 36.2 % | al menos 38.4 % | 54.6 % | al menos 46.5 % |
| 7 | Coste del riesgo, and the worst year of the series | 0.40 % | 0.47 % | 0.19 % | 0.26 % |
| 8 | Morosidad, según el banco (with its base) | 1.94 % | 2.11 % | 1.2 % | 2.1 % |
| 9 | CET1 y margen sobre lo exigido (rules, date) | 12.7 %; +4.4 pts | 12.4 %; +4.4 | 13.1 %; +2.1 | 16.0 %; +7.3 |
| 10 | Liquidez: LCR (basis) y créditos / depósitos | 181 %; 84 % | —; 89 % | 140 %; 100 % | 301 %; 64 % |
| 11 | Pérdida latente en bonos / CET1 | −0.8 % | −5.4 % | −2.4 % | −1.0 % |
| 12 | Valor contable tangible por acción más dividendos | +18.0 % | | +13.0 % | +11.1 % |
| 13 | Pagado en el año / beneficio | 49 % | 50 % | 117 % | 60 % |

Every row is there even when it is a gap; a second table gives the years. Worked by hand; prices come from the engine.
Rows 1 and 2 lead: a BIS study of 72 banks (Bogdanova, Fender and Takáts, 2018) finds that ROE and bad loans explain
price-to-book best. A high ROE may only mean little equity (ECB, 2010): hence row 3. The engine prints each of these
sentences when its condition is true, and never otherwise:

| Condition | Sentence |
|---|---|
| `rote_printed` is more than 0.1 points from `rote` | «El banco publica un ROTE del X %; aquí es del Y %. Su definición: «…».» |
| Both ratios exist in both years, and the change of one differs from the change of the other by 0.5 points or more (Bankinter +0.9 and −2.2: yes; ING +1.2 and +1.0: no) | «Sin tasas ni aportaciones a fondos, la eficiencia pasa del X % al Y %; con ellas, del W % al Z %.» With «al menos» and «como mucho» where they apply. No cause is named |
| A part `in_equity` | «Además, N se cargaron directamente al patrimonio, fuera del beneficio.» |
| Assets held for sale over 1 % of assets | «El ROTE incluye el resultado del negocio en venta (N); los créditos y depósitos de la tabla no lo incluyen, el capital sí.» |
| Discontinued result not zero, and assets held for sale not over 1 % (Sabadell 2024 restated: 357 and 0.26 %) | «El ROTE incluye N de negocios vendidos o en venta.» |
| `bond_hedges` is a figure, not `absent`, and the latent loss is smaller than a year before (Bankinter: from 5.4 to 0.8 %, but from 6.2 to 7.1 % with the hedges added back) | «El valor en libros de los bonos ya recoge N de coberturas: que baje la pérdida latente no indica por sí solo que los bonos se hayan recuperado.» |
| No year of the series before 2015 | «La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo completo.» |
| `--rules transitional`; `--average closing` | «El CET1 aplica reglas transitorias.»; «El LCR es del día de cierre, no la media de doce meses.» |

## F. What is ruled out

Each says «no aplicable» and its reason: a rule, not a gap.

| Ruled out | Reason | Read instead |
|---|---|---|
| Free cash flow, normalised or not; its yield; accruals | Lending and taking deposits are the operating cash flow | ROTE, payout, TBV plus dividends |
| EV and its multiples; net debt and its ratios | Deposits are raw material, not financing, and cash is not spare | Price / TBV beside ROTE; PER; CET1 over the requirement |
| EBIT, EBITDA, their margins, interest cover, ROCE, ROIC | Interest is the cost of sales, and there is no capital employed apart from funding | Margin before losses; cost of risk; ROTE and its two parts |
| Current ratio, working capital | The balance sheet has no current part | LCR, NSFR, loans / deposits |
| Lynch's net cash; capex | The cash belongs to depositors; capital limits growth, not plant | Retained profit against growth of risk-weighted assets |

What still holds, and no fair multiple is given:
- **Graham.** Record of profit and dividends, growth of EPS (recomputed), PER, price/book on tangible book. Size by
  sales, current ratio and long-term debt are «no aplicable», never «suspenso», and no other threshold is invented.
- **Lynch.** What kind of company it is, and whether loans grow ahead of the market. **Dorsey.** Cost of deposits
  against the central bank's rate, switching costs, low costs. Size alone is no moat.
- **Buffett, Munger, Fisher.** Return on assets before leverage, who lends and how they are paid, candour on bad loans.

## G. Breaks in the series

Today the breaks are constants in `basis.py` and `readings.py`. Phase 1 makes one table by kind, shared with insurers:
break, first year, lines affected. **The first year is the first comparable one, not the year of adoption**: the engine
cuts a window when `min(years) < first <= max(years)`.

| Break and first year | Lines cut | Rule |
|---|---|---|
| IFRS 9: 2018 | Loan losses, provisions, stages | Before the ESEF series. Figures of 2017 and earlier are only quoted, never joined |
| IFRS 17: **2022**, adopted in 2023 | Gross income, costs, efficiency, equity | Only with an insurer inside. 2022 comes from the 2023 filing only |
| CRR3: 2025 | Risk-weighted assets, CET1 ratio, density, headroom | Never one growth figure across 2024/2025. FinecoBank says that its 2024 is on the old rules |
| Transitional rules, 2025 to 2032 | The same | The basis is always printed. The output floor goes 50, 55, 60, 65, 70 % from 2025 to 2029 (article 465) |
| Merger, purchase or sale | Every balance and total | Recorded by the session, see below, or by the tags (section D). No growth of loans, deposits or income over it, and no average. Per-share figures stay |
| **IFRS 18: 2026**, adopted in 2027 | Net interest, gross income, costs | The 2027 accounts restate 2026. The Banco de España's *draft* circular lets a bank use its own basis for both margins (rule 55), so `GrossProfit` may stop being one measure |

**A merger is a break of one company**, so no table knows it. `basis-reading` takes only accounting standards today; it
is **extended with one event, `perimeter`**, for a merger, a purchase, a sale or a portfolio that moved: first year, the
name of the other company or business, a passage that holds that name, and its page. It has no method. The same event
serves `portfolio_moved` of insurers. Unicaja and Liberbank (2021) is the case to test it with.

## H. Skill

- **`SKILL.md`**: the description and step 1 stop refusing the companies of row 1; step 2 confirms the kind; step 3
  records the figures by groups; step 4 gives no `--fcf-window` or `--lynch`; step 5 makes no peers table yet.
- **`references/bank.md`**: where each figure is, the twelve lessons, the Pillar 3 templates, what not to compare.
- **`templates/note-bank.md`**, four pieces: «De qué vive: el margen y los tipos» · «Los créditos: qué puede salir mal»
  (sectors, countries, refinanced, legal cases) · «Los depósitos y la liquidez» (who, insured, bonds underwater) · «El
  capital y lo que llega al accionista» (requirement, AT1 and who ranks ahead, levies, payout). Two judgements:
  `banca.provisiones=<prudentes|justas|insuficientes|no_lo_se>` and
  `banca.depositos=<estables|mixtos|volatiles|no_lo_se>`.
- **Auditors**, four contrary theses: A, the return comes from leverage and a good moment for rates; B, losses are below
  what these loans will cost, and refinancing or provisions hide it; C, the capital or the funding is weaker than its
  ratio; D, growth was bought with cheap loans, concentration or a purchase.
- **Questions the interrogation must ask**: who gets the coupon, and is every issue in it; does each definition match
  its figure; what would the profit be with the worst cost of risk seen, and with rates 100 points lower by the bank's
  own table; where are the levies, and did any move; how much of the bonds is hedged; what part of deposits is insured
  and what the ten largest depositors hold; how many loans were refinanced; is CET1 transitional; has the Pillar 3 been
  republished; how large is the adjustment for high inflation; what does the parent receive from its subsidiaries.
- **`check-note`**, for this kind. Each rule reads the **references** of a paragraph, not its words, and has one failing
  fixture: (1) `efficiency`, `bad_loan_ratio`, `rote_printed`, `cet1_ratio` or `lcr` without the reference to its
  definition or basis; (2) `price_tbv` without `rote`; (3) a growth or an average whose years cross a break of G; (4) a
  metric ruled out in F, or any figure of a candidate. The mark «solo dividendos» is printed by the engine with
  `payout`, so it needs no rule.

## Acceptance

Tolerance: 0.5 % of an amount, 0.1 points of a percentage, 1 basis point of cost of risk.

**ING is the case with real pages**, from its annual report (Pillar 3, p. 14, for the averages of the LCR):

| | 2025 | 2024 | Page |
|---|---|---|---|
| Assets; loans / deposits of customers | 1,054,405; 721,705 / 721,367 | 1,020,545; 680,233 / 691,661 | 218 |
| Owners' equity / intangibles; tangible equity | 49,698 / 1,510; 48,188 | 50,314 / 1,334; 48,980 | 218 |
| Net interest / gross income | 14,681 / 23,035 | 15,023 / 22,615 | 219 |
| Costs, with charges `in_costs`; loan losses; owners' profit | 12,583, with 866; 1,304; 6,327 | 12,121, with 882; 1,194; 6,392 | 28 |
| Principal and coupon of AT1 in equity | `absent` | `absent` | 221–222 |
| **ROTE** (printed) | **13.02 %** (13.6) | gap | 352 |
| Efficiency with charges; without | 54.63; 50.87 % | 53.60; 49.70 % | |
| Net interest / average assets; cost of risk | 1.42 %; 18.6 bp | gap: no closing of 2023 | |
| Stage 3 / all exposures under IFRS 9 | 13,590 / 1,135,409 = 1.20 % | 13,742 / 1,048,573 = 1.31 % | 181, 184 |
| CET1 / risk-weighted assets; requirement, 4.5 + 0.93 + 5.60; headroom | 44,567 / 340,739 = 13.08 %; 11.03 %; 2.05 pts, 6,984 | 45,260 / 333,708 = 13.56 % | 150–151 |
| Bonds: fair value − book; LCR, mean | 52,796 − 53,867; 140 % | 48,303 − 50,273; 143 % | 290; 203 |
| Shares, issued less treasury; TBV per share | 3,021.5 − 119.1; 16.60 € | 3,147.4 − 51.1; 15.82 € | 257 |
| Dividends paid to owners; programmes cancelled | 3,691; 3,705: 116.9 % of profit | | 221 |

The 15.25 % beside the requirement is of total capital. The dividend tag gives 119.9 %. TBV plus dividends: +13.0 %.

**Bankinter**, a test of the arithmetic until the helper of section B exists. Blocks 12–15, 17–19, 47, 74, 80, 82, 93,
112, 115, 134, 143, 167 and 202–203 of its consolidated accounts; the CET1 requirement is from the group's annual
report, p. 32, whose p. 18 gives the 8.36 % as of 2024:

| | 2025 | 2024 |
|---|---|---|
| Assets; loans / deposits of customers | 131,018.9; 80,675.9 / 96,190.2 | 121,971.8; 77,060.3 / 86,308.7 |
| Equity / intangibles; tangible equity (no minorities) | 6,411.5 / 370.9; 6,040.6 | 5,877.7 / 320.4; 5,557.3 |
| Net interest / gross income; costs; charges `in_income`, deposit tax without amount | 2,237.1 / 3,046.9; 1,099.5; 4.3 | 2,278.4 / 2,901.5; 1,053.7; 3.8 + 95.0 |
| Loan losses; profit / AT1 coupon | 312.5; 1,090.0 / 41.35 | 359.1; 953.0 / 30.76 |
| **ROTE** (printed) | **18.08 %** (20.03) | **17.44 %** (18.99) |
| Net interest / average assets; cost of risk | 1.77 %; 39.6 bp | 1.94 %; 47.5 bp |
| Efficiency without charges, at most; with them, at least (printed) | 36.03; 36.18 % (36.09) | 35.12; 38.41 % (36.32) |
| Bad loans / base, guarantees in it; provisions (cover); bad loans less them / tangible equity | 1,811.7 / 93,184.1 = 1.94 %; 1,230.0 (67.89 %); 9.9 % | 1,883.8 / 89,204.4 = 2.11 %; 1,296.8 (68.84 %); 10.9 % |
| CET1 / risk-weighted assets | 5,781.4 / 45,453.9 = 12.72 % | 5,272.2 / 42,475.6 = 12.41 % |
| Requirement; headroom. Bonds: fair value − book | 8.36 %; 4.36 pts, 1,982. −43.5 | 8.01 %; 4.40 pts, 1,870. −284.4 |
| Shares, 898,866,154 less treasury; TBV per share | 898.696 M; 6.72 € | 898.677 M; 6.18 € |
| Dividends paid / profit less coupon | 516.7 = 49.3 % | 462.3 = 50.1 % |

TBV per share plus dividends: +18.0 %. The dividend proposed for 2025, 545.0, is not used. The 46.7 of own shares bought
are trading: 45.3 were sold. At the end of 2023, equity was 5,323 and assets 113,012 (tags of the 2024 filing).

**Unicaja**, also arithmetic only, blocks 19–23, 45, 110–112, 193–199, 213, 250, 274, 316–317, 345–346 and 559, 2025 and
2024. Equity 7,091 and 6,740, less minorities 17 and 0.4, intangibles 105 and 89 and AT1 of 547.4, gives tangible equity
of 6,421 and 6,103 (6,012 in 2023). Profit 632.4 and 573.3, less a coupon of 6.850 + 24.375 = 31.2 each year: **ROTE
9.60 and 8.95 %** (printed 9.8 and 9.1). Costs 954.0 and 905.5; gross income 2,094.7 and 2,040.9. Charges: 0.5
`in_income`, 20.3 `in_tax` and **22.7 `unknown`** in 2025; 0.4 + 88.3 `in_income` and **21.4 `unknown`** in 2024. So
efficiency with charges is **at least 46.53 and 46.69 %**, and without them there is none, `charge_place_unknown`. (By
hand: 44.4 and 41.5 % if the tax is inside costs; if it is not, up to 47.6 and 47.7 % with charges.) Bad loans 1,033 /
48,278 and 1,292 / 47,645. CET1 4,754 / 29,647 = 16.04 %, against 8.73 %. Shares 2,568.885 and 2,569.277 million; TBV
per share 2.500 and 2.376 €. Dividends paid 358.5 = 59.6 % and 286.2 = 52.8 %. The 99.8 of shares cancelled in 2024 are
told and not added: with them it would be 71.2 %.

**Sabadell 2024 and 2025**, only for the charges, from the tagged notes: costs 2,262 and 2,288; gross income 4,958 and
4,896; `in_income` 24.7 + 38.0 + 191.9 and 29.6 + 40.0; `in_tax` 0 and 123. Efficiency 48.28 and 49.96 % with charges,
43.40 and 46.08 % without. No cost of risk or margin on assets in 2025, with the sentence of the business held for sale.

**Others.** FinecoBank 2025 and 2024: candidate, then `kind_not_ready` (loans 17.1 and 18.0 %); hand-made facts from its
report test the formula with AT1 inside equity (tangible equity 1,929.7, ROTE 33.6 %). CaixaBank and KBC:
`kind_not_ready`, insurance 12.0 and 4.4 %. BBVA stops as a candidate until its insurance is recorded; it is not an
acceptance case until it is worked by hand, with its high inflation and its minorities. Merlin, Insur, Pluxee, Inditex
and the other frozen companies do not change by one byte.

**Trap tests**, one for each: FinecoBank 2024, which its tags alone would accept; BBVA without insurance, which is
pending; loans with bonds inside, replaced in one closing and not in the next; FinecoBank's charges in two places (4.1
`separate`, 8.4 `in_equity`) and Sabadell's; a charge with no amount, and one with no place; Italian costs of 592;
owners' equity that is own funds; costs with loan losses inside; EPS of 1,050; LCR of 958 %; two impairment tags that
disagree; principal, and coupon, not answered; a year not named in an `absent`; ING's and FinecoBank's dividend tags,
which differ from the page; a `solo` figure; a figure of a document marked parent-only without its passage; assets held
for sale over and under 1 %, with a discontinued result; a merger in the series; a loss year; tangible equity under
zero; the growth of 2023 over 2022, which IFRS 17 does not cut.

## Phases

Each can be merged alone.

0. **Close the hole**: its own section, above. Useful today, whatever happens to the rest.
1. **Shared base** with insurers: see the next section. No company changes.
2. **Lenders, all of this document.** *2a* engine, with `bank` answering `kind_not_ready` outside the tests; *2b* skill,
   template and auditors, which opens it. 2a has the helper that prints the CNMV register. After 2b, ING, Bankinter and
   Unicaja have a note.
3. **Banks with an insurer** (CaixaBank, and KBC, whose net interest is 49.7 % of income, on the limit). The insurer
   changes income, costs, averages and the capital perimeter.
4. **Banks that live on fees** (FinecoBank, Renta 4): client assets, net flows, fee over assets. 5. **Peers table**,
   only between figures with the same definition. 6. **United States**, once real filings are captured.

## Shared with insurers

Built once, in phase 1. This document owns the test for a bank and the wording of these ids, and the insurers' design
refers to them:

| Id | Unit | Wording, the same for both kinds |
|---|---|---|
| `insurance_liabilities` | money | Liabilities for insurance contracts issued, on the balance sheet. Investment contracts without insurance risk are out. `absent` only with a page that shows none |
| `hybrid_capital` | money | Principal, at the closing, of perpetual instruments booked **inside equity**, every issue added. An instrument booked as a liability is `absent` here |
| `hybrid_coupon` | money | What was paid in the year on perpetual instruments and charged **to equity and not to profit**, every issue added, as the page charges it. It counts also when the principal is a liability (Bankinter) |
| `shares_outstanding` | shares | Shares issued less treasury shares, at the closing, with both pages. Never the average |
| `dividends_paid` | money | Cash dividends paid in the year to the owners' ordinary shares. The tag may also hold the coupon, the minorities' part or something else. Banks always record it; insurers may |
| `share_repurchases` | money | Amount paid in the year under a programme whose stated purpose is to reduce capital or to return cash to shareholders. **Out**: shares to deliver to staff, a liquidity contract, trading. If a programme mixes both and the split of what was *paid* is printed, only the first part; if not, the row says so |
| `payout` (formula) | fraction | (Dividends paid in the year + `share_repurchases`) / (owners' profit − `hybrid_coupon`). Without `share_repurchases` it is labelled «solo dividendos». Shares cancelled with no passage of their purpose are told, not added. A loss gives «no aplicable» |

The name of a programme decides nothing: Línea Directa's (2021) and Unicaja's (2025) served staff pay. Alm. Brand's of
2024 mixes both, 150 and 70 MDKK (p. 29), but those are ceilings up to January 2025, not what was paid.

| Piece | Note |
|---|---|
| Registry of kinds | **Every** test of `kind != general` asks the registry: `latest.py`, `sharecount.py`, `compare.py`, `cli.py`, `esef/pipeline.py`, `calc.py` (`Grid.real_estate`, which is true for any kind that is not general) with its users in `metrics/` and `analysis.py`, and `report.py`. A test lists them and fails when a new one appears |
| Candidate and its pending code; rule-out table and first-page list by kind; tangible equity, price / TBV and PER | The same mechanism, different content. One formula, on `Equity` − minorities |
| Own maximum for each percentage; auditor groups by kind; compulsory qualifiers; `--absent`; parts of opposite sign | Section B. `--perimeter`, `--as-of` and `--excludes` are common. Banks add `--rules`, `--average` and `--base` |
| Table of accounting breaks, and `perimeter`; regulatory report as a cited PDF | IFRS 17 and IFRS 18 are in both; Pillar 3 and the solvency report |

## Risks

**Many figures by hand**, about 33 for a first page; the groups are ordered so that the report opens with group 1. **A
right figure with a wrong definition**: the qualifiers and the arithmetic of CET1, bad loans and cover catch only part.
**Small sample**: the limits of A come from six lenders, five of them Spanish. **Few years, all of them good**: the page
must say it, or a low cost of risk will read as quality.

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
| D8 | Leave the fee for monetisable tax assets out of the charges | **Yes.** It buys a State guarantee and is not a tax on banking. The note tells it when it is printed. With it, Unicaja's efficiency would be about half a point higher |

## Verified and not

**Verified**: every figure above with a page; the test for a bank and today's `financial_kind`, run; the CRR articles
cited (EBA text of 26 June 2026); the ECB's note on Pillar 3 and its annex; the draft circular (pp. 1–2, 17–18, 48).

**Not verified**

- **The Pillar 3 reports of FinecoBank and ING read here are the first versions**, and the ECB lists both as published
  again. The current one of ING was asked for once and not found.
- The line where Unicaja books its tax on deposits, and the amount of Bankinter's. The helper for the CNMV register: a
  reviewer printed three blocks of Bankinter, not a whole file.
- Coupons before or after tax. Bankinter's 41.35 fits its three issues after 30 % of tax (59.0 × 0.7); Unicaja's 31.2 is
  before tax, and its own ratios take off 23.6 (p. 347) without saying why. With 23.6 its ROTE would be 9.7 %.
- How ING books the interest of its AT1, beyond the absence of a line in equity; Unicaja's requirement for 2024; the
  fair value of FinecoBank's bonds; Bankinter's leverage ratio at the end of 2025.
- Any US bank or `us-gaap` concept; the texts of CECL, IAS 32, IAS 33 and IFRS 18 (that 2026 is restated is from
  memory); Santander, BNP and Adyen, whose filings did not download, so no investment bank or payment company was
  tested; the final circular.
