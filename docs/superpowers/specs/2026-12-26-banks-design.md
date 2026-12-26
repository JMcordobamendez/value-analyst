# Banks: European lenders under IFRS

First version, 2026-12-26. Not reviewed yet. It extends the "kinds of company" of `2026-12-22-real-estate-design.md`
(decision 0017). It is based on the 2025 reports of Bankinter, ING and FinecoBank, worked line by line, and on the
tagged accounts of BBVA, CaixaBank, Sabadell, Unicaja, Openbank, Renta 4, KBC and Renault. Page numbers are pages of the
PDF. Amounts are in million euros unless said. Sources with addresses, hand calculations and failures are in
`.superpowers/banks/research.md`, outside git.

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

1. **Three banks, three efficiency ratios.** Deposit-guarantee payments and bank levies are inside costs at ING (866 of
   12,583, pp. 28–29), inside *gross income* at Bankinter, and outside the ratio at FinecoBank. This changes the story:

   | Costs / income | 2025 | 2024 |
   |---|---|---|
   | Bankinter, printed | 36.1 % | 36.3 % |
   | Bankinter, charges counted as costs (4.3 and 98.8) | 36.2 % | **38.4 %** |
   | FinecoBank, printed | 27.1 % | 25.2 % |
   | FinecoBank, charges counted as costs (4.1 and 36.6) | 27.4 % | **28.0 %** |
   | ING, already inside | 54.6 % | 53.6 % |

   Bankinter improved because a levy of 95.0 ended. FinecoBank looks worse and in fact improved.
2. **The printed ROTE is not one measure.** Bankinter prints 20.0 %; the figure for the shareholder is 18.1 %. The bank
   does not take off the coupon of its AT1 bonds, and its denominator leaves out the profit of the year. ING prints 13.6
   % and we get 13.0 %, because it leaves out profit reserved for dividends. FinecoBank prints a return on *closing*
   equity.
3. **AT1 bonds are treated in three ways.** Bankinter: a liability, with the coupon charged to reserves and not to
   profit. Unicaja, Openbank, FinecoBank and KBC: inside equity (547, 1,200, 500 and 2,500). ING: a liability; we found
   no coupon charged to equity, so nothing is taken off. Principal and coupon are therefore two separate questions.
4. **The tagged EPS cannot be trusted.** Bankinter's basic EPS of 1.21 € does not take off the coupon; its "diluted"
   1.17 € does. Renta 4 tags 1,050.0. BBVA tags dividends per share of 1.76, which is its EPS.
5. **`EquityAttributableToOwnersOfParent` can be another thing.** At CaixaBank it is 38,962, its "own funds" before
   other comprehensive income; total equity is 38,526. At Renta 4 it is the profit of the year.
6. **`OperatingExpense` can hold the loan losses.** At ING it is 13,887, and the ratio would be 60.3 % and not 54.6 %.
7. **One date, three bad-loan ratios.** Bankinter at the end of 2024: 2.11 % by its own measure, with guarantees in the
   base; 2.49 % by the EBA's. At ING, 1.2 % of all exposures is "stage 3", and 1.54 % of loans in its Pillar 3 is
   non-performing.
8. **LCR is two measures.** Bankinter's 181 % is at the closing date. ING's 140 % is the mean of twelve month ends,
   which is what article 451a of the CRR asks for in Pillar 3.
9. **A sale breaks every average.** Sabadell sold TSB: loans fall from 158,876 to 120,770, its profit has 383 of
   discontinued operations, and the 2024 balance is not restated.
10. **Charges can go round the profit.** FinecoBank took 8.4 of an Italian levy straight to equity (p. 386).
11. **FinecoBank is not mainly a lender.** Net interest is 48 % of income; loans without bonds, 17 % of assets. Its
    tagged "loans to customers" (30,067) are mostly government and other bonds: the loans are 6,378.

## A. Scope of the first phase

One new kind, `bank`. The skill, engine and note stay the same ones.

| Company | Answer |
|---|---|
| Lender listed in the EU or EEA, ESEF, IFRS: loans to customers ≥ 40 % of assets and net interest ≥ 50 % of gross income | **Accepted** |
| The same, with insurance liabilities over 3 % of assets (KBC 4.4 %, CaixaBank 12.0 %) | `kind_not_ready` until phase 3; over 15 %, refused: `bank_with_insurer` |
| The same, with discontinued operations in the year (Sabadell 2025) | Accepted; every ratio of income over an average balance is a gap that year, except ROTE (section D) |
| Bank living on fees: broker, asset manager, private bank (FinecoBank, Renta 4) | `kind_not_ready`: needs client assets and flows |
| Investment bank, or universal bank with a large trading book | `kind_not_ready`. Expected to fall under 40 % of loans; none could be tested |
| Payment company, with or without a bank licence | Not a `bank`. Client funds are not deposits it lends. If bank tags refuse it today, it stays refused |
| Listed only for its bonds (Openbank) | Refused: there is no share to value |
| Industrial group with a finance arm | Stays `general`, with the existing `limite.financiera_cautiva` of the skill. See below |
| Parent-only accounts | Refused: `perimeter_not_group` |
| United States | Refused as today by SIC code. No US bank in `tests/golden`, and no `us-gaap` concept was checked |
| United Kingdom, Switzerland | Refused, for lack of a report read |

Shares of loans in assets: ING 68 %, Bankinter 62 %, CaixaBank 57 %, BBVA 54 %, Unicaja 49 %, FinecoBank 17 %. Net
interest in income: from 64 % to 73 % in the first five; FinecoBank 48 % in 2025 but 54 % in 2024, so **both** tests are
needed. The insurance limit is low because at KBC 559 of operating expenses already sit inside the insurance result. The
40, 50, 3 and 15 % limits are judgements placed in the gaps of this small sample.

**Detection**, on the latest balance, `ifrs-full` facts that are not zero:

1. `financial_concepts.toml` gains `DepositsFromCustomersAtAmortisedCost`, `DepositsFromBanksAtAmortisedCost`,
   `LoansAndAdvancesToCustomersAtAmortisedCost` and `LoansAndAdvancesToBanksAtAmortisedCost`. Of the filings checked,
   only FinecoBank and BBVA hold them. They are read **always**; the insurers' design reads them only beside insurance
   tags, which would leave FinecoBank accepted.
2. Bank tags make a **candidate**. The engine never opens a bank by itself: without an answer it is refused as today.
3. The session answers `valor fetch <LEI> --kind bank --kind-reason "<passage and page>"`. The engine then checks the
   two shares and the insurance share. `--kind` cannot lift a failed check.
4. If a line of the check is not tagged (net interest at FinecoBank, insurance liabilities at BBVA), or the loans hold
   bonds (Italian format), the session records it from the page.

**Renault** shows a limit that this design does not solve: half of its balance is a bank, and only its own tags say so.
It is an ordinary company to the engine. The skill already asks for the finance arm; the reference file will name the
Renault case. An automatic rule needs dimensional facts by segment, which the engine does not read.

## B. Where each figure comes from

### Tagged

| Line | Concept (`ifrs-full:`), first found | Trap |
|---|---|---|
| Net interest income | `InterestRevenueExpense` | Not in FinecoBank |
| Gross income | `GrossProfit`; else `Revenue` only if confirmed on the page | `Revenue` is total income at ING |
| Costs | `AdministrativeExpense` + (`DepreciationAndAmortisationExpense` or `AmortisationExpense`) | Never `OperatingExpense` |
| Loan losses | `ImpairmentLossImpairmentGainAndReversalOfImpairmentLossDeterminedInAccordanceWithIFRS9`; `ImpairmentLossOnFinancialAssets`; `AdjustmentsForImpairmentLossesReversalOfImpairmentLossesRecognisedInProfitOrLossFinancialAssets` | Only one may be present, or they must agree. Its own tag at ING |
| Loans, deposits | `LoansAndAdvancesToCustomers`, `DepositsFromCustomers`, or their `…AtAmortisedCost` | Bonds inside, in the Italian format |
| Owners' equity | `Equity` − `NoncontrollingInterests` | Never the `…OwnersOfParent` tag |
| Assets, intangibles, owners' profit, dividends, shares, discontinued result | Existing lines | None |

The session compares each line with the printed statements. A recorded figure replaces the tag and the report says the
difference, as for insurers. For the Spanish format there is also an identity: gross income − costs − provisions − loan
losses ± the minor lines = profit before tax. It closes for Bankinter 2025 (1,535.2, p. 24).

### Printed, recorded with `valor printed-measure`

Money may be zero only as `absent`. D: the definition is compulsory.

| Id | Unit | D | Must carry |
|---|---|---|---|
| **Group 1, result** | | | |
| `net_interest_income`, `gross_income`, `customer_loans`, `loan_impairment` | money | no | Only when the tag is missing or wrong |
| `operating_costs` | money | yes | Only when the tags do not give it |
| `regulatory_charges` | money | yes | Guarantee fund, resolution fund, bank levies. `--effect in_income\|in_costs\|separate\|in_tax\|in_equity` |
| `hybrid_capital` | money | no | AT1 principal **inside equity**, or `absent` |
| `hybrid_coupon` | money | no | AT1 interest of the year **not already deducted from profit**, net of tax, or `absent` with the reason |
| `efficiency_printed`, `rote_printed` | fraction | yes | The bank's own words |
| **Group 2, credit** | | | |
| `bad_loans`, `credit_provisions` | money | yes | Stage 3 and *all* provisions, `--base loans\|loans_and_guarantees\|all_exposures` |
| `bad_loan_ratio` | fraction | yes | The same base |
| `refinanced_loans`, `foreclosed_net` | money | no | Or `absent` |
| **Group 3, capital and funding** | | | |
| `cet1_capital`, `risk_weighted_assets` | money | no | `--rules transitional\|full`, `--as-of`, `--perimeter group\|solo` |
| `cet1_requirement` | fraction | no | Pillar 1 + Pillar 2 requirement + buffers. Supervisory guidance is not in it |
| `lcr` | fraction, up to 2,000 % | no | `--average closing\|twelve_months` |
| `nsfr` | fraction, up to 1,000 % | no | `--as-of` |
| `bonds_book`, `bonds_fair_value` | money | no | Bonds at amortised cost only |
| `insured_deposits` | money | yes | Optional: often not printed |

Today a percentage over 100 is refused. FinecoBank's LCR is 958 % and Bankinter's 181 %, so each measure has its own
maximum.

About 17 figures a year, for two years. The rest is **told in the note with a passage and not made a measure**: rate
sensitivity (each bank prints another shape: one figure, a range, six shocks), MREL, leverage ratio, stages 1 and 2,
sectors and countries, wholesale maturities, legal cases.

### Unknowable

The true loss of today's loans in a bad cycle; how fast depositors would leave; the insured share when it is not
printed; what a regulator will demand. ESEF starts around 2020, so **no European bank shows a credit cycle in the
engine's series**. The page says so.

## C. The Pillar 3 report

**It is a PDF the analyst reads, not a file the engine parses.** It is stored with `valor pdf-fetch` and cited by
template, page and publication date. Templates used: KM1 (capital, leverage, LCR, NSFR), CR1 (bad exposures), LIQ1
(stable retail deposits, an *approximation* of insured ones), IRRBB1 (rate shocks), CC1 (capital deductions).

- **The annual report comes first.** The Pillar 3 fills what it does not print, and shows the same figure on another
  basis.
- **How often it exists** depends on the size (articles 433a to 433c of the CRR). A large listed bank publishes KM1
  every quarter.
- **It is republished.** The ECB compared 25 templates of 108 banks at December 2025 and found differences in 107; 85
  published again. Common faults: a wrong earlier-period column, LCR at one date instead of the mean, wrong units. So
  the version's date is recorded, and an earlier year is taken from that year's report and not from the comparison
  column.
- **Two bases.** Capital covers the prudential group, usually without the insurer. It is never divided by the accounting
  assets.
- The EBA's Pillar 3 data hub is public, but we found no documented interface. Reading it is a later phase. The EBA's
  transparency exercise ended with its 2025 edition: a cross-check for 2024 only.

## D. Formulas

Averages are of the opening and closing balances.

| Metric | Formula |
|---|---|
| `tangible_equity` | `Equity` − minorities − hybrid capital in equity − goodwill and intangibles |
| `rote` | (Owners' profit − hybrid coupon) / average tangible equity |
| `return_on_assets`, `asset_leverage` | (Owners' profit − coupon) / average assets; average assets / average tangible equity. Their product is `rote` |
| `tbv_per_share` | Tangible equity / shares less treasury shares |
| `tbv_growth_with_dividends` | (Closing TBV per share + dividends paid in the year per share) / opening − 1 |
| `price_tbv` | Price / TBV per share |
| `per` | Price / ((owners' profit − coupon) / shares). Never from the tagged EPS |
| `net_interest_on_assets` | Net interest income / average total assets |
| `efficiency` | (Costs + charges marked `in_income` or `separate`) / (gross income + charges marked `in_income`). Those in tax or equity are told, not added |
| `cost_of_risk` | Loan losses / average net loans to customers |
| `losses_over_margin` | Loan losses / (gross income − costs) |
| `uncovered_bad_loans` | (Bad loans − provisions + net foreclosed assets) / tangible equity |
| `cet1_ratio`, `cet1_headroom` | CET1 / risk-weighted assets; less the requirement, in points and in money |
| `rwa_density` | Risk-weighted assets / total assets, marked as two perimeters |
| `loans_to_deposits` | Net loans / deposits, both from the balance sheet |
| `bond_gap` | (Fair value − book value of bonds at amortised cost) / CET1, before tax |
| `payout` | (Dividends of the year + buybacks) / (owners' profit − coupon) |

**When there is no figure**

- **Coupon or principal not answered**: no `rote`, `per` or `tbv_per_share`, code `hybrid_not_answered`. Assuming zero
  raises Bankinter's ROTE from 18.1 to 18.8 %.
- **Loss year**: `rote` is printed negative; `per` and `payout` are «no aplicable».
- **Tangible equity ≤ 0**: no `rote`, `price_tbv` or leverage.
- **Discontinued operations not zero**: no figure that puts the income of continuing business over an average balance.
  `rote` stays, with the sentence that it includes the sale.
- **No opening balance**: a gap. A closing balance never stands in for an average.
- **`regulatory_charges` not answered**: `efficiency` is a gap and the bank's own ratio is shown with its definition.
- **Charges taken straight to equity** are not put back into profit; a fixed sentence gives the amount.
- **CET1 ratio** computed must equal the printed one within its rounding, or `cet1_disagrees`.
- **Subsidiary's ratio**: `--perimeter solo` is refused for the group's report.
- **High inflation** (BBVA, ING in Türkiye): the figures stand; the skill asks for the size of the adjustment.

## E. The first page

Worked by hand from the documents; prices come from the engine.

| # | Row | Bankinter 2025 | 2024 | ING 2025 |
|---|---|---|---|---|
| 1 | Precio / valor contable tangible | price | | price |
| 2 | ROTE, tras el cupón de los AT1 | 18.1 % | 17.4 % | 13.0 % |
| 3 | …de dónde sale: rentabilidad de los activos × apalancamiento | 0.83 % × 21.8 | 0.78 % × 22.2 | 0.61 % × 21.4 |
| 4 | PER, con el beneficio del accionista | price | | price |
| 5 | Margen de intereses / activos medios | 1.77 % | 1.94 % | 1.42 % |
| 6 | Eficiencia, con tasas y fondos de garantía | 36.2 % | 38.4 % | 54.6 % |
| 7 | Coste del riesgo, and the worst year of the series | 0.40 % | 0.47 % | 0.19 % |
| 8 | Morosidad, según el banco (with its base) | 1.94 % | 2.11 % | 1.2 % |
| 9 | CET1 y margen sobre lo exigido (rules, date) | 12.7 %; +4.4 pts | 12.4 %; +4.4 | 13.1 %; +2.1 |
| 10 | Liquidez: LCR (basis) y créditos / depósitos | 181 %; 84 % | —; 89 % | 140 %; 100 % |
| 11 | Pérdida latente en bonos / CET1 | −0.8 % | −5.4 % | −2.4 % |
| 12 | Valor contable tangible por acción más dividendos | +18.0 % | | — |
| 13 | Reparto / beneficio | 49 % | | — |

Every row is there even when it is a gap. A second table gives the years. Rows 1 and 2 lead: the BIS study of 72 banks
(Bogdanova, Fender and Takáts, 2018) finds that ROE and bad loans explain price-to-book best. Row 3 is there because the
ECB's 2010 report warns that a high ROE may only mean little equity.

Fixed sentences, each only when it is true:

- «El banco publica un ROTE del 20,0 %; aquí es del 18,1 % porque se descuenta el cupón de los AT1 y se usa todo el
  patrimonio tangible.»
- «La mejora de la eficiencia viene del fin de un impuesto, no de gastar menos.»
- «La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo completo.»
- «El CET1 aplica reglas transitorias.»
- «El LCR es del día de cierre, no la media de doce meses.»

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

`accounting_break` becomes a table by kind, shared with insurers: standard, first year, lines affected.

| Break | Lines cut | Rule |
|---|---|---|
| IFRS 9, 2018 | Loan losses, provisions, stages | Before the ESEF series. Figures of 2017 and earlier are only quoted, never joined |
| IFRS 17, 2023 | Gross income, costs, efficiency, equity | Only with an insurer inside. 2022 comes from the 2023 filing |
| CRR3, 1 January 2025 | Risk-weighted assets, CET1 ratio, density, headroom | Never one growth figure across 2024/2025. FinecoBank says that its 2024 is on the old rules |
| Transitional rules, 2025 to 2032 | The same | The basis is always printed. The output floor goes 50, 55, 60, 65, 70 % from 2025 to 2029 (article 465) |
| Merger or sale | Every balance and total | No growth of loans, deposits or income over it. Per-share figures stay |
| **IFRS 18, 1 January 2027** | Net interest, gross income, costs | A new cut from the 2027 accounts. The Banco de España's *draft* circular lets a bank use its own basis for both margins (rule 55), so `GrossProfit` may stop being one measure |
| CECL, United States | Provisions | For the US phase. Not studied |

**Spanish levies**: 2024 has the temporary levy in other operating expenses; the later tax (Ley 7/2024) goes through
income tax. A rise in tax and a fall in expense can be the same charge. `regulatory_charges` carries where it was
booked, and `in_tax` leaves efficiency alone.

## H. Skill

- **`SKILL.md`**: the description and step 1 stop refusing the companies of row 1; step 2 confirms the kind; step 3
  records the figures in the order of the groups; step 4 gives no `--fcf-window` or `--lynch`; step 5 makes no peers
  table yet.
- **`references/bank.md`**: where each figure is; the eleven lessons; how to read KM1, CR1, LIQ1 and IRRBB1; comparisons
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
- **Questions the interrogation must ask**: who gets the coupon, and is it in the profit; does each definition match its
  figure; what would the profit be with the worst cost of risk seen, and with rates 100 points lower by the bank's own
  table; where are the levies; what part of deposits is insured and what the ten largest depositors hold, or why it is
  not known; how many loans were refinanced; is CET1 transitional; has the Pillar 3 been republished; what does the
  parent receive from its subsidiaries.
- **`check-note`**, for this kind: efficiency, bad-loan ratio, ROTE, CET1 or LCR without its basis in the same paragraph
  fails; price/TBV without ROTE in the same paragraph fails; growth across a row of G fails; «flujo de caja libre»,
  «EV», «EBITDA» and «ROCE» fail outside a sentence that says why they do not apply.

## Acceptance

Tolerance: 0.5 % of an amount, 0.1 points of a percentage, 1 basis point of cost of risk.

**Bankinter**, group accounts (annual report 2025: pp. 21–24, 32–33, 73, 75–76; bonds from the tagged fair-value note):

| | 2025 | 2024 |
|---|---|---|
| Assets | 131,018.9 | 121,971.8 |
| Loans / deposits of customers | 80,675.9 / 96,190.2 | 77,060.3 / 86,308.7 |
| Equity / intangibles / minorities | 6,411.5 / 370.9 / 0 | 5,877.7 / 320.4 / 0 |
| Tangible equity | 6,040.6 | 5,557.3 |
| Net interest / gross income | 2,237.1 / 3,046.9 | 2,278.4 / 2,901.5 |
| Costs (administration + amortisation) | 1,099.5 | 1,053.8 |
| Charges, `in_income` | 4.3 | 98.8 |
| Loan losses | 312.5 | 359.1 |
| Profit / AT1 coupon | 1,090.0 / 41.35 | 953.0 / 30.76 |
| **ROTE** (printed) | **18.08 %** (20.03) | **17.44 %** (18.99) |
| ROTE without taking off the coupon | 18.80 % | 18.02 % |
| Net interest / average assets | 1.77 % | 1.94 % |
| Efficiency (printed) | 36.18 % (36.09) | 38.42 % (36.32) |
| Cost of risk | 39.6 bp | 47.5 bp |
| Loan losses / margin before them | 16.0 % | 19.4 % |
| Bad loans / provisions, guarantees in the base | 1,811.7 / 1,230.0 | 1,883.8 / 1,296.8 |
| Bad loans without cover / tangible equity | 9.9 % | 10.9 % |
| CET1 / RWA | 5,781.4 / 45,453.9 = 12.72 % | 5,272.2 / 42,475.6 = 12.41 % |
| Requirement; headroom | 8.36 %; 4.36 pts, 1,982 | 8.01 %; 4.40 pts, 1,869 |
| Bonds: fair value − book | −43.5 | −284.4 |
| TBV per share | 6.72 € | 6.18 € |
| TBV per share plus 0.575 € paid | +18.0 % | |

The 2024 averages use equity of 5,323 and assets of 113,012 at the end of 2023, from the tags of the 2024 filing. The
CET1, risk-weighted assets and ratio of 2024 match the EBA's transparency exercise to the unit.

**ING** (annual report pp. 28–29, 218, 221–222, 257, 290; Pillar 3 pp. 13–14, 38–39): tangible equity 48,188 and 48,980;
ROTE 13.02 % (printed 13.6); net interest on assets 1.42 %; efficiency 54.6 and 53.6 % with 866 and 882 of charges
`in_costs`; cost of risk 18.6 bp; TBV per share 16.60 and 15.82 € on 2,902.4 and 3,096.3 million shares; bonds −1,071
and −1,970; CET1 13.08 and 13.56 %. Requirement 11.03 % (4.5 + 0.93 + 5.60 of buffers), so 2.05 points and 6,985 of
headroom. The 15.25 % printed beside it is of total capital and is not this requirement.

**FinecoBank 2025**: detected as a bank and answered `kind_not_ready` (loans 17 %, net interest 48 %). Hand-made facts
from its report test the formula with AT1 inside equity: tangible equity 1,929.7, ROTE 33.6 %.

**Others**: Unicaja, tangible equity 6,422 after 547 of AT1, and `rote` a gap until its coupon is recorded. CaixaBank
and KBC `kind_not_ready`, insurance 12.0 and 4.4 %. Sabadell 2025: no cost of risk or margin on assets. The parent-only
accounts of Bankinter are refused. Merlin, Insur, Pluxee, Inditex and the other frozen companies do not change by one
byte.

**Trap tests**, one for each: the four new tags; owners' equity that is own funds; costs with loan losses inside; EPS of
1,050; LCR of 958 %; two impairment tags that disagree; a coupon not answered; a loss year; tangible equity under zero;
loans with bonds inside.

## Phases

Each can be merged alone.

0. **Close the hole.** The four tags, with FinecoBank as a test. Useful by itself, today, whatever happens to the rest.
1. **Shared base** with insurers: see the next section. No company changes.
2. **Lenders, all of this document.** *2a* engine, with `bank` answering `kind_not_ready` outside the tests; *2b* skill,
   template and auditors, which opens it. After 2b, Bankinter and ING have a note.
3. **Banks with an insurer** (CaixaBank; KBC also sits at 49.7 % of net interest in income, on the limit). The insurer
   changes income, costs, averages and the capital perimeter.
4. **Banks that live on fees** (FinecoBank, Renta 4): client assets, net flows, fee over assets.
5. **Peers table** for banks, only between figures with the same definition.
6. **United States**: needs real filings captured first; every concept is unchecked.

Cut because they cost more than they help now: reading the Pillar 3 hub, the rate shocks as measures, a figure for a
"normal" year of losses (there is no full cycle in the series), a cost of equity of ours, and tables of loans by sector.

## Shared with insurers

Read in `2026-12-26-insurers-design.md`, on its branch. Built once, in phase 1:

| Piece | Note |
|---|---|
| Registry of kinds | `Grid.real_estate` answers true for **any** kind that is not `general`; it must ask the registry |
| Rule-out table and first-page list by kind | The same mechanism, different content |
| Own maximum for each percentage; auditor groups by kind; compulsory qualifiers | `--perimeter`, `--as-of` and `--excludes` are common. Banks add `--rules`, `--average` and `--base` |
| `hybrid_capital`, `hybrid_coupon` | One pair of ids with **our** wording: the coupon counts even when the principal is a liability (Bankinter) |
| Tangible equity, price / TBV, PER without the tagged EPS | One formula. Insurers take owners' equity from the tag that is wrong at CaixaBank and Renta 4: use `Equity` − minorities |
| Table of accounting breaks | IFRS 17 and IFRS 18 are in both |
| Regulatory report as a cited PDF | Pillar 3 and the solvency report |

**Two disagreements to settle first.** (1) The `…AtAmortisedCost` tags: always (here) or only beside insurance tags
(there). (2) A group with both: there it is refused whichever is larger; here CaixaBank waits for phase 3. They fit if
the bank test goes first, and `insurer_with_bank` keeps what fails it.

## Risks

- **Many figures by hand**, about 34 for a first page. The groups are ordered so that the report opens with group 1.
- **A right figure with a wrong definition.** The qualifiers and the arithmetic of CET1, provisions and ROTE catch part
  of it.
- **Small sample.** The limits of A come from six lenders, five of them Spanish, and a few banks near them.
- **Few years, all of them good.** The page must say it, or a low cost of risk will read as quality.
- **Documents move.** A Pillar 3 can be replaced after the note; the note carries the date of the version read.

## Decisions the owner may want otherwise

| # | Decision | Recommendation and reason |
|---|---|---|
| D1 | Merge phase 0 now | **Yes.** Today a bank gets an ordinary report |
| D2 | Leave out CaixaBank at first | **Yes**, though it is a bank that you may well want: its insurer moves income, costs, averages and the capital perimeter. If you want it soon, phase 3 goes before anything else |
| D3 | Leave out FinecoBank and Renta 4 | **Yes.** The first page would say nothing of client assets, which is what they live on |
| D4 | Our ROTE above the bank's | **Yes.** The coupon is not the shareholder's; the printed one goes beside it |
| D5 | Levies inside efficiency | **Yes.** It is the only way that three banks are on one basis. It costs one more figure a year |
| D6 | Pillar 3 as a PDF that is read | **Yes.** It is republished often and has no documented interface |
| D7 | No "normal year" profit | **Yes.** The worst year seen is shown instead |

## Verified and not

**Verified**: every figure above with a page; the tags of the eleven filings named; today's answers of `financial_kind`,
run; the CRR articles cited, in the EBA's consolidated text of 26 June 2026; the ECB's note on Pillar 3; the Banco de
España's draft circular (pp. 1–2, 17–18, 48).

**Not verified**: any US bank or `us-gaap` concept; CECL, IAS 32 and IAS 33 texts; Santander, BNP and Adyen, whose
filings did not download, so no investment bank and no payment company was tested; Unicaja's AT1 coupon; how ING books
the interest of its AT1 beyond the absence of a line in equity; the fair value of FinecoBank's bonds; Bankinter's
leverage ratio at the end of 2025; page numbers of Bankinter's consolidated notes, read only as tagged text; that the
published circular keeps the draft's words.
