# Real estate: property owners and residential developers

Draft of 2026-12-22 for review by Josemi. Nothing here is approved yet: the choices that are his are marked
**[J1]** to **[J10]**, each with a recommendation, and are listed together at the end. The parent spec left
REITs out for «their own chart, own spec»: this is that spec, and it adds the homebuilders, which the engine
accepts today and measures badly.

## Why

**Owners are refused.** `is_financial_sic` refuses SIC 6000-6799 whole and `financial_kind` refuses an ESEF
filer whose investment property is half its assets. Lifting the refusal alone would be worse than keeping
it: depreciation of a building that gains value, revaluations inside EBIT, no maintenance capex anywhere in
the statements and debt tagged with concepts no line reads would fill the ordinary tables with figures that
look right.

**Homebuilders are accepted and come out wrong.** Four things were checked for this spec:

1. **The debt can be zero when it is not.** US builders capitalise their interest into the houses, so they
   tag no interest expense (KB Home) or tag a zero (Tri Pointe), and their unclassified balance sheets tag
   the debt with `NotesAndLoansPayable`, `SeniorNotes` or `LoansPayable`, which no line reads.
   `blocks.financial_debt` takes an untagged debt as an assumed zero unless interest is reported. Feeding it
   by hand the lines today's mapping would read (a check on `Grid`, not a full `fetch`): KB Home, 0 against
   1,893.3 M USD on its balance sheet; Tri Pointe, 90.6 M (its mortgage warehouse line) against 1,194.6 M.
   The figure carries a J and `assumed_zero`; net debt, EV, invested capital, ROIC and every yield inherit it.
2. **Inventories are a gap.** `inventories` reads `InventoryNet`; builders tag `InventoryRealEstate`
   (Tri Pointe) or `InventoryOperativeBuilders` (KB Home).
3. **ROCE, the current ratio and Graham's liquidity criterion are gaps**, because the balance sheet has no
   current and non-current split; interest cover is a gap or not meaningful for the reason in 1.
4. **The operating cash flow measures the land bank, not the business.** Persimmon 2025: 29.5 M GBP after
   investing 590.1 M in inventories. KB Home, first quarter of 2025: -334.3 M USD after 416.4 M. The FCF
   normalizado errs the other way: it starts from profit, so the land purchase never appears.

**A profit that is not one.** Merlin 2025: 786.1 M EUR of profit, 493.8 M of them revaluation. Neinor 2025:
operating profit of 164.6 M EUR, 93.7 M of them the provisional bargain purchase of AEDAS.

## Verified, and how

Definitions come from the documents of «Sources». A concept marked **F** was seen in a filing of a named
company; **T** was found in the 2024 taxonomy file and in no filing read here; no concept is quoted from
memory. The SIC codes other than 6500 (FRP Holdings, `pruebas/`) are from memory and the SEC was not
contacted: the plan checks each one when it freezes the test companies.

## What changes

### A. One skill, extended

1. `value-analyst` keeps the workflow, the rules, the interrogation, the contract and the delivery. The
   engine says what kind of company it is; from there the skill reads **one** extra reference:
   `references/property-owner.md` or `references/homebuilder.md`, plus `references/printed-measures.md`,
   which both share. **[J1]** Recommendation: yes.
2. Rejected: *two new skills* (ten steps, the contract, the interrogation and the auditors would exist three
   times and drift); *one new real-estate skill* (the same duplication once, and a mixed company or a peer
   comparison would need both); *no kind, only prose advice* (the engine writes the first page, so a skill
   cannot stop it from leading with a FCF yield that means nothing here).
3. The note keeps its thirteen sections and template version 2. The real-estate content goes under fixed
   level-three headings inside sections 1, 3, 4, 7 and 9, so `check-delivery`, the PDF and the interrogation
   need no new section list.
4. The rules «no price target, no verdict» stay whole. In particular the engine never values the portfolio
   at a yield of its choice: that is a price target in disguise. **[J2]** Recommendation: keep it out; the
   note may quote the sensitivity the company prints.

### B. The kind of company

1. `kind` is `general`, `property_owner` or `developer`, decided at `fetch` from the latest balance sheet and
   stored in `company.detail.kind` with its evidence (concept, share of assets, date, SIC). Every company
   stored today stays `general` until it is fetched again; one with no real-estate lines stays so after it.
2. Shares used, all over total assets at the same date:
   - *owned*: `investment_property` (section C);
   - *for sale*: `inventories` when its concept is one only builders use (`InventoryRealEstate`,
     `InventoryOperativeBuilders`).
3. SEC registrants:

   | SIC | Rule |
   |---|---|
   | 6798 | owned >= 0.5: `property_owner`. Mortgage or loan assets >= 0.5: refused, `mortgage_reit`, no way round. Neither: `kind_undecided` (towers, timber and data centres carry their assets as PP&E) |
   | 6500, 6510, 6512, 6513, 6519, 6552 | the larger of owned and for sale, when the two add up to 0.5; else `kind_undecided` |
   | 6531, 6532 and the rest of 6000-6799 | refused as today: agencies, brokers, banks, insurers, funds |
   | 1531 | `developer` |
   | any other | `developer` when for sale >= 0.5; else `general` |

4. ESEF filers: a bank or an insurer is refused first, as today. Owned >= 0.5: `property_owner` (the rule that
   refuses today). IFRS has no builder inventory concept in use (Persimmon, Neinor and Merlin all tag plain
   `Inventories` or `InventoriesTotal`), and half the assets in stock is also a whisky maker: `fetch` stores
   `general` with `kind.candidate = "developer"` and the share, and the skill has to resolve it.
5. `valor fetch <company> --kind <kind> --kind-reason "<text>"` sets the kind when the engine says
   `kind_undecided`, gives a candidate or is wrong. It is a judgement: J on the identity table, a mandatory
   question (section G), kept by later fetches until `--kind auto`. It never lifts `mortgage_reit`, a bank,
   an insurer or a refused SIC code. **[J3]** Recommendation: the session decides and the auditors contest
   it; the alternative is to ask Josemi each time.
6. **Mixed companies** (owner and developer at once). The kind is that of the larger share; when the smaller
   one is at least 0.10 of assets, `kind.also` names it. The first page is that of the kind; section 4 shows
   the metric tables of **both**; the note splits profit, assets and debt by segment with quoted passages.
   No blended figure is computed: a rent and a delivery are worth different multiples. Neinor's rental homes
   (56.3 M EUR) stay under the threshold. A company like FRP Holdings, whose development sits inside its
   investment property and joint ventures, is an owner: its projects are a question, not a second kind.
7. `valor find` answers `in_scope: true` for 6798 and the 65xx operators and adds `kind_hint`
   (`property`, `builder` or null): the balance sheet decides at `fetch`.

### C. Chart lines

New lines, all `currency`. Every one is a gap when untagged, never a zero, except where a formula says so.

| Line | Statement | us-gaap | ifrs-full |
|---|---|---|---|
| `investment_property` | bs | `RealEstateInvestmentPropertyNet` F Agree, Kite | `InvestmentProperty` F Merlin, Neinor |
| `investment_property_depreciation` | bs | `RealEstateInvestmentPropertyAccumulatedDepreciation` F Agree, Kite | none |
| `development_property` | bs | `DevelopmentInProcess` F Agree | `InvestmentPropertyUnderConstructionOrDevelopment` T |
| `preferred_equity` | bs | `PreferredStockValue` F Agree | none (hybrids: printed) |
| `customer_deposits` | bs | `ContractWithCustomerLiabilityCurrent` F Tri Pointe (J), `CustomerDepositsCurrent` T | `CurrentContractLiabilities` T, `ContractLiabilities` T, `CurrentAdvances` T (J) |
| `fair_value_gains` | is | none: cost model | `GainsLossesOnFairValueAdjustmentInvestmentProperty` F Merlin |
| `property_disposal_gains` | is | `GainsLossesOnSalesOfInvestmentRealEstate` F Kite, `GainLossOnSaleOfProperties` F Kite, `GainsLossesOnSalesOfAssets` F Agree (J) | `GainsLossesOnDisposalsOfInvestmentProperties` F Merlin, Neinor |
| `property_impairments` | is | `ImpairmentOfRealEstate` F Agree, Tri Pointe, KB Home; `ProductionRelatedImpairmentsOrCharges` F Tri Pointe (J); `InventoryWriteDown` T (J) | `InventoryWritedown2011` T (J) |
| `bargain_purchase_gain` | is | `BusinessCombinationBargainPurchaseGainRecognizedAmount` T | `GainRecognisedInBargainPurchaseTransaction` T (Neinor uses an extension) |
| `net_profit_common` | is | `NetIncomeLossAvailableToCommonStockholdersBasic` F Agree, Kite | none: `net_profit_attrib` |
| `preferred_dividends` | is | `PreferredStockDividendsIncomeStatementImpact` F Agree | none |
| `interest_incurred` | is, note | `RealEstateInventoryCapitalizedInterestCostsIncurred` F KB Home, Tri Pointe; `InterestCostsIncurred` F Tri Pointe | none |
| `interest_capitalised` | is, note | `InterestCostsCapitalized` T, `InterestCostsCapitalizedAdjustment` F Tri Pointe | `BorrowingCostsCapitalised` T |
| `interest_in_cost_of_sales` | is, note | `RealEstateInventoryCapitalizedInterestCostsCostOfSales1` F KB Home, Tri Pointe | none |
| `inventory_change_cash` | cf | `IncreaseDecreaseInInventories`, sign -1, F KB Home, Tri Pointe | `AdjustmentsForDecreaseIncreaseInInventories` F Persimmon, Merlin |
| `property_acquisitions` | cf | `PaymentsToAcquireRealEstate` F Agree, `PaymentsToAcquireRealEstateHeldForInvestment` F Kite | `PurchaseOfInvestmentProperty` F Merlin (J: holds the capex too) |
| `property_improvements` | cf | `PaymentsForCapitalImprovements` F Kite | none: inside the line above |
| `leasing_costs_paid` | cf | `PaymentsForLeasingCosts` F Agree | none |
| `property_disposals` | cf | `ProceedsFromSaleOfRealEstateHeldforinvestment` F Kite, `ProceedsFromSaleOfProductiveAssets` F Agree (J) | `ProceedsFromSalesOfInvestmentProperty` F Merlin |

1. `inventories` gains `InventoryRealEstate` and `InventoryOperativeBuilders` after `InventoryNet`, and
   `InventoriesTotal` (F Merlin) after `Inventories`. `associates_investments` gains
   `InvestmentsInAffiliatesSubsidiariesAssociatesAndJointVentures` (F KB Home, Tri Pointe).
   `dividends_paid`, `ebit` and the rest keep their candidates.
2. The split of inventories (land, work in progress, finished) is not a line: «Land under development» holds
   the houses at KB Home and only land elsewhere. It is a printed measure (section E).
3. Rental income and property costs are not lines either. Agree tags its rent as contract revenue and its
   property costs as `OperatingLeaseInitialDirectCostExpenseOverTerm`; Kite uses `OperatingLeaseLeaseIncome`
   and `OperatingCostsAndExpenses`. An engine NOI built on those tags would be wrong without a warning. The
   engine uses the operating result after overheads instead (section D), which every filer's face allows and
   which is the more prudent figure: overheads are paid with rent.
4. Outflows are stored negative, as the chart does today (sign -1 for every `Payments...` and `Purchase...`):
   the formulas of section D rely on it. `dividends_paid` must not hold the preferred dividends that
   `preferred_dividends` already takes away: where the filer tags them together, the cover is a gap.
5. `RealEstateInventoryCapitalizedInterestCosts` is never read: it is a balance at KB Home and Tri Pointe
   and the interest capitalised in the year at Agree (2,027 thousand USD).

**Debt (all kinds; can ship alone and first). [J4]** Recommendation: do it before anything else here, because
it corrects companies that are already in scope.

6. Component lines, bs: `debt_total_reported` (`DebtAndCapitalLeaseObligations` T, `LongTermDebt` F Kite,
   `NotesAndLoansPayable` F KB Home, `NotesPayable` T, both notes concepts J), `senior_notes`
   (`SeniorNotes` F Agree, Tri Pointe), `secured_debt` (`SecuredDebt` F Agree), `unsecured_debt`
   (`UnsecuredDebt` F Agree), `loans_payable` (`LoansPayable` F Tri Pointe), `credit_line` (`LineOfCredit` T);
   IFRS `bonds_noncurrent` / `loans_noncurrent` / `bonds_current` / `loans_current`
   (`NoncurrentPortionOfNoncurrentBondsIssued`, `NoncurrentPortionOfNoncurrentLoansReceived`,
   `CurrentBondsIssuedAndCurrentPortionOfNoncurrentBondsIssued`,
   `CurrentLoansReceivedAndCurrentPortionOfNoncurrentLoansReceived`, all F Merlin).
7. `derive.py` builds, only where the classified line is `not_tagged`: IFRS `st_debt` and `lt_debt` as the sum
   of their bonds and loans; US `debt_unclassified` as the reported total, else the sum of the components with
   the short-term borrowings. A total and its parts are never added. `financial_debt` reads
   `st_debt + lt_debt` when `lt_debt` is there and `debt_unclassified` otherwise.
8. **No assumed zero next to a sign of debt.** `fetch` keeps in `company.detail.debt_signs` the standard debt
   concepts with a value other than zero that no line used, by year, and the extensions of the balance sheet
   whose name holds `Debt`, `Deuda`, `Borrow`, `Notes`, `Loan`, `Credit`, `Credito` or `Bond`. They count only in a
   year whose `lt_debt` is `not_tagged` (Apple tags the total beside the line that is read, and nothing is
   missing there). With one of them, `financial_debt` is a gap `debt_concept_unread:<concept>` when nothing else was read, and keeps its figure
   with a J and the note `debt_may_miss:<concept>` when something was. Agree is the case: 320.5 M USD of its
   revolver and commercial paper are in `adc_LineOfCreditAndCommercialPaperNotes`, which an override adds.
   An interest capitalised or incurred above zero counts as reported interest too.
9. A chart line gains an optional `kinds` list. A line with it is stored for every company that tags it, but
   `valor accounts`, the tables of section 3 and `unknowns` show it only for a company of those kinds:
   without it, the row «Sin dato en ningún año» of every ordinary company would grow by twenty names. The
   debt components are shown to every kind when they have a value, and never named when they do not.

### D. Metrics the engine computes

Two new groups. `X̄` is the mean of the opening and closing balances; `opt` is a term that counts as zero when
untagged, with a J and a note. A gap in any other term is a gap. All ratios need a positive denominator
(`NOT_MEANINGFUL` otherwise).

**`property`** (kind or `also` = `property_owner`)

| Id | Formula | Gap or limit |
|---|---|---|
| `recurring_operating_result` | `ebit + da_total + opt property_impairments (else impairments) - opt property_disposal_gains - opt fair_value_gains - opt bargain_purchase_gain`. No `ebit` tagged (Kite, Realty Income): `net_profit + income_tax + interest_expense_debt - opt finance_income - opt associates_share` in its place, J | after overheads, before joint ventures. Neither path: gap |
| `ffo` | `net_profit_common (else net_profit_attrib - opt preferred_dividends) + da_total + opt property_impairments (else impairments) - opt property_disposal_gains - opt fair_value_gains`. `da_total` is added only when `fair_value_gains` is not tagged in any year (cost model) | Nareit's formula on tagged lines: joint ventures' own adjustments are missing |
| `ffo_ps` | `ffo / shares_diluted` | per-share guard of splits applies |
| `ffo_vs_printed` | `ffo / printed ffo (else epra_earnings) - 1` | printed measure needed |
| `cash_after_improvements` | `cfo + opt property_improvements + opt leasing_costs_paid - opt preferred_dividends` | gap under IFRS unless `property_capex_existing` is printed, which is then subtracted |
| `dividend_cover` | `cash_after_improvements / -dividends_paid` | |
| `ffo_payout` | `-dividends_paid / ffo` | |
| `debt_cost` | `(interest_expense_debt + opt interest_capitalised) / mean financial_debt` | the notes cost is before hedges and fees: the printed one is shown beside it |
| `interest_cover_property` | `recurring_operating_result / (interest_expense_debt + opt interest_capitalised)` | |
| `net_debt_operating_result` | `(net_debt + opt preferred_equity) / recurring_operating_result` | |
| `net_debt_property` | `net_debt / (investment_property + opt associates_investments)`; cost model: `investment_property + investment_property_depreciation` as the base | label says «a valor de tasación» or «a coste»: never compared across |
| `result_on_property` | `recurring_operating_result / mean investment_property` (same base rule) | the same label rule |
| `fair_value_share` | `fair_value_gains / pretax_profit` | |
| `equity_raised_share` | five-year sum of `share_issuance + buybacks` over that of `-property_acquisitions` | how much of the growth new shares paid for |
| growth | CAGR 10/5/3 of `ffo_ps`, `shares_diluted`, `dps`; `ffo_growth_diluted_away` = CAGR of `ffo` minus that of `ffo_ps` | |

Market: `property_ev = adjusted_ev + opt preferred_equity - opt associates_investments` (the operating result
excludes the joint ventures, so the EV does too; at book, J);
`operating_yield = recurring_operating_result / property_ev`; `yield_over_debt_cost = operating_yield -
debt_cost` in points; `ffo_yield = ffo / market cap`; `affo_yield = printed affo_ps / price`; `price_nta =
price / printed epra_nta_ps`; `ev_portfolio = (property_ev + opt associates_investments) / printed
portfolio_value`.

**`development`** (kind or `also` = `developer`)

| Id | Formula | Gap or limit |
|---|---|---|
| `pre_interest_profit` | `ebit + interest_in_cost_of_sales - opt bargain_purchase_gain`. No `ebit`: `pretax_profit + opt interest_expense_debt - opt associates_share - opt finance_income` in its place, J | an untagged interest in cost of sales counts as zero with a J, except when `interest_incurred` or `interest_capitalised` is known: then a gap |
| `gross_margin_before_interest` | `(gross_profit + interest_in_cost_of_sales) / revenue` | the same rule |
| `margin_vs_cycle` | that margin minus its median over the stored years, in points | at least 5 years |
| `inventory_turn` | `cost_of_sales / mean inventories` | |
| `return_on_inventory` | `pre_interest_profit / mean inventories` | |
| `cfo_before_inventory` | `cfo - inventory_change_cash` | the land bought on credit is still in payables |
| `cycle_cash_conversion` | sum of `cfo` / sum of `net_profit_attrib`, all the stored years | at least 5 years; label says the years |
| `cycle_payout` | sum of `-(dividends_paid + buybacks + share_issuance)` / sum of `net_profit_attrib` | the same |
| `net_debt_land_creditors` | `net_debt + land_creditors` (printed) | without it, a gap: the plain net debt is shown |
| `net_debt_land_creditors_equity` | that over `total_equity` | |
| `net_debt_inventory` | `net_debt / inventories` | |
| `interest_cover_incurred` | `pre_interest_profit / interest_incurred` | printed `interest_incurred` when untagged |
| `tangible_book_ps` | `(equity_attrib - opt goodwill - opt other_intangibles - opt preferred_equity) / (shares_issued - opt treasury_shares)`, else over `shares_diluted`, J | |
| `book_compounding_{10,5,3}` | `((tangible_book_ps_end + sum of dps) / tangible_book_ps_start)^(1/n) - 1` | dividends not reinvested; split guard |
| `write_down_inventory` | `property_impairments / mean inventories`; the maximum of the stored years beside it | |
| `backlog_cover` | printed `backlog_value` / `revenue` | |
| `land_years_owned`, `land_years_total` | printed `lots_owned` (`+ lots_controlled`) / printed `homes_closed` | |
| `revenue_vs_peak` | `revenue / max revenue of the stored years` | |

Market: `price_tangible_book`; the ordinary `per`. No profit «at a mid-cycle margin» is computed: it is an
estimate. The margin against its own cycle says the same without inventing a figure. **[J5]** Recommendation:
as written.

**What stops being shown.** For both kinds the series stay in `valor metrics`, but the first page and the
tables of section 4 do not lead with them; where a cell would stand, the reason is a rule and not a gap:

| Figure | Owner | Developer |
|---|---|---|
| FCF normalizado, its yields, maintenance capex | not meaningful: buying buildings is not maintenance, and the statements do not say what is | not meaningful: the land bank is invested through inventories, which it does not see |
| ROCE, ROIC and their means | not meaningful: the assets are at market value or at depreciated cost | shown when the balance sheet allows; `return_on_inventory` leads |
| EV/EBIT | not meaningful with `fair_value_gains`; replaced by `operating_yield` | kept |
| PER | kept with the sentence of `fair_value_share` | kept with the sentence of `bargain_purchase_gain` |
| Interest cover | `interest_cover_property` | `interest_cover_incurred` |
| Graham | computed as today; liquidity `unknown` when the balance sheet is unclassified, and P/B says «a valor de tasación» or «a coste» **[J6]** (recommendation: keep the seven, never adapt Graham) | the same |

### E. Measures that exist only in print

1. `valor printed-measure <company> --measure <id> --fiscal-year <Y> --value <N> --scale <units|thousands|
   millions|billions|none> --quote "<text>" [--quote ...] --definition "<text>" --reason "<text>"` with
   `--pdf <path> --page <N> [--url --published]` or `--accession <id>` for a stored filing (US companies
   print FFO in the 10-K, which is HTML), and `valor printed-measure <company> remove <id>`. Rules of
   `valor own-cash`: a text layer, one to three literal passages of three words or more, the figure whole in
   one of them, one active entry per company, measure and year, status `pdf_checked_partial` with a J.
2. `--definition` is a literal passage too, checked on `--definition-page` (default: the same page), and is
   mandatory for the measures marked D: two companies that print «FFO» rarely print the same thing. Merlin's
   own FFO of 2025 is 326.7 M EUR and its EPRA Earnings 297.2 M.
3. A closed catalogue, `src/valor/data/printed_measures.toml` (id, Spanish label, unit, group, D, kinds). A
   measure enters only if a metric or a first-page row reads it or a question of section G1 needs it; anything
   else is a quotation in the prose. **There is no us-gaap concept for FFO** (none in the 2024 taxonomy) and EPRA publishes no taxonomy
   the engine could read.

   | Group | Owner | Developer | Both |
   |---|---|---|---|
   | value | `epra_nrv_ps`, `epra_nta_ps`, `epra_ndv_ps`, `portfolio_value`, `epra_niy`, `epra_ltv` | `appraised_inventory_value` | |
   | earnings and cost | `ffo` D, `ffo_ps` D, `affo` D, `affo_ps` D, `epra_earnings`, `epra_eps`, `epra_cost_ratio`, `recurring_capex` D, `property_capex_existing`, `capitalised_overheads` | `interest_incurred`, `interest_in_cost_of_sales`, `inventory_impairment` | `average_debt_cost` D, `average_debt_maturity`, `fixed_rate_share`, `debt_due_3y` |
   | portfolio | `epra_vacancy`, `occupancy` D, `wault` D, `lfl_rent_growth` D | `homes_closed`, `net_orders`, `cancellation_rate` D, `backlog_homes`, `backlog_value` D, `lots_owned`, `lots_controlled` D, `land_inventory`, `wip_inventory`, `finished_inventory`, `land_creditors`, `land_commitments`, `customer_deposits`, `restricted_customer_cash` | `jv_net_debt_share` |

4. Cross-checks when recorded, stored in the entry and shown, never blocking except where said:
   `ffo` against the engine's (`ffo_vs_printed`); `epra_nta_ps` against `equity_attrib / shares`, within a
   factor of two (outside: refused, `printed_measure_scale`); `portfolio_value` against
   `investment_property`; the three inventories against `inventories`, 1 %; percentages between -100 and 100
   (years 0 to 100). A tagged figure always wins over a printed one of the same name.
5. `valor own-cash` and `valor share-count` stay as they are. Folding them in would migrate stored judgements
   for no gain to the reader. The page and quotation checks of `owncash.py` move to a module the three share.
6. Schema V8, table `printed_measure`.

### F. What the report shows

1. First page. Same table `summary_figures`, other rows; each row a chain as today, with its fallback named.

   **Owner**
   1. «Rentabilidad operativa sobre VE» `operating_yield`
   2. «Coste medio de la deuda» printed `average_debt_cost`, else `debt_cost`; a footnote gives
      `yield_over_debt_cost`
   3. «Rentabilidad AFFO» `affo_yield` («AFFO según la empresa»), else «Rentabilidad FFO» `ffo_yield`
   4. «Precio / EPRA NTA» `price_nta`; IFRS without it: «Precio / valor contable (a valor de tasación)»; a
      cost-model company: «—» with «la empresa no publica el valor de sus inmuebles y su balance los lleva a
      coste» **[J7]** (recommendation: a dash; a price to depreciated cost on the first page reads as dear or
      cheap and is neither)
   5. «FFO por acción, CAGR n años»
   6. «Acciones, CAGR n años»
   7. «Deuda neta / resultado operativo recurrente»
   8. «Cobertura de intereses (con los capitalizados)»
   9. «Deuda que vence en tres años» printed `debt_due_3y` / `financial_debt`
   10. «Dividendos cubiertos por la caja tras mejoras» `dividend_cover`; else `ffo_payout`

   **Developer**
   1. «Beneficio antes de intereses / existencias, media de 5 años»
   2. «Margen bruto antes de intereses» with the range of the stored years beside it
   3. «Precio / valor contable tangible»
   4. «Valor contable tangible por acción más dividendos, CAGR n años»
   5. «Deuda neta con suelo aplazado / patrimonio neto»; else «Deuda neta / patrimonio neto (sin el suelo
      aplazado)»
   6. «Cobertura de los intereses devengados»
   7. «Caja de las operaciones / beneficio, N años»
   8. «Devuelto al accionista / beneficio, N años»
   9. «Suelo en propiedad, en años de entregas»
   10. «Cartera de pedidos / ventas»
2. Fixed sentences under the table, only when true: «De {pretax} de beneficio antes de impuestos, {fv} son
   cambios de valor de los inmuebles: no han entrado en caja»; «El resultado incluye {bp} por comprar una
   empresa por debajo de su valor contable: no se repite»; «La empresa capitaliza sus intereses: {incurred}
   devengados en el ejercicio, que la cuenta de resultados no muestra como gasto financiero»; «La empresa es
   también {promotora|patrimonialista}: {share} de su activo».
3. New tables: `metrics_property`, `metrics_development`, `printed_measures` (measure, year, value, the
   company's definition, document and page) and, in the annex, `ffo_bridge` (profit to the engine's FFO, line
   by line, and the printed FFO and AFFO at the foot with the difference). A company of kind `general` gets
   none of them and its report does not change by a byte.
4. `valor compare` uses the rows of the main company's kind. A peer of another kind is not covered, reason
   `other_kind`. Per-share printed measures compare only as yields.

### G. What the note and the auditors ask

1. Judgement keys, values favorable / desfavorable / mixta / no_lo_se, required by `check-delivery` only when
   the run says the kind: `inmuebles.valoracion`, `inmuebles.deuda`, `inmuebles.capex`,
   `inmuebles.dilucion`; `promotora.ciclo`, `promotora.suelo`, `promotora.margen`, `promotora.caja`. A mixed
   company needs both sets.
2. **Owner, questions of the note**
   - Value. Who appraised it, who pays them and how; the yields used and what half a point more does to
     equity; what is outside the appraisal (land, works at cost, joint ventures); did disposals close above or
     below the last appraisal? Which of NRV, NTA and NDV does the company lead with, and how much of the
     difference is deferred tax?
   - Debt. What falls due in three years, at what coupon, and what it would cost today; hedges and when they
     end; the tightest covenant; debt inside joint ventures and guarantees given to them; yield against cost.
   - Rent. Like-for-like, and how much is indexation, occupancy or a changed perimeter; first tenant and top
     ten; leases that expire in three years against market rent; incentives (rent-free months, works).
   - Capex. What the company calls recurring against depreciation and against what similar owners spend;
     leasing costs; overheads and interest capitalised.
   - Dilution. Shares issued, at what price against NTA, and whether FFO per share rose afterwards.
   - Governance. External manager and its fee base, related parties, incentive plans outside «FFO».
3. **Developer, questions of the note**
   - Cycle. Where prices, rates and starts are; margin today against its own range; what happened in the last
     bust: write-downs, issues of shares, debt.
   - Land. How many years, at what price and in which year it was bought; what is paid later (creditors) and
     what is only optional (deposits at risk); who carries the land that left the balance sheet.
   - Margin. By delivery year; incentives and rate buy-downs inside price; interest and overheads
     capitalised; acquisitions at fair value that raise or sink the margin of homes already built.
   - Cash. Operating cash over the whole window; advances of buyers and where they are held; finished unsold
     homes; joint-venture debt and guarantees.
   - Return. Distributions over the cycle, bought back at what multiple of tangible book.
   - Captive mortgage arm: its warehouse debt and the loans it answers for. The engine's debt includes it; the
     note quotes its size and nothing is subtracted **[J8]** (recommendation: as written).
4. **Mandatory questions of the interrogation.** The kind set by hand is one (`company_kind`). The printed
   measures are asked by group, not one by one: at most three questions (`printed_measures`, id 1 value,
   2 earnings and cost, 3 portfolio), one per auditor, each going through every measure of the group: is the
   page of this company and year, does it print the figure, is the definition the one quoted, and does the
   note use it for what it means? One per measure would be up to thirty questions, each with its judge.
   **[J9]** Recommendation: groups. A measure that falls is removed on its own
   (`printed_measure_not_removed`), without a fetch.
5. **Contrary theses the auditors have to try.** Owner: «the appraisal lags the market»; «per share, this
   company has not grown»; «recurring capex is not what it costs to keep the rent»; «the refinancing eats the
   dividend». Developer: «this margin is the top of the cycle»; «the land was bought dear»; «profits never
   became cash for the shareholder»; «the debt is in the creditors, the joint ventures or the options».

## The traps, with a case each

- **A SOCIMI has two sets of accounts.** The «CCAA» PDF of Merlin is the parent's, in Spanish GAAP at cost
  (investment property 4,523.3 M EUR); the group's is 11,983.7 M.
- **FFO is not cash and is not one number.** Nareit: it is not a measure of cash nor of the capacity to pay
  dividends. Merlin adds its incentive plan (13.6 M) back into its own FFO. Nareit defines no AFFO.
- **Growth that the share count ate.** Realty Income 2025: AFFO +7.3 %, AFFO per share +2.1 %.
- **«Recurring» capex.** Realty Income's AFFO subtracts 0.3 M USD of recurring capex in a year with 2,524.2 M
  of depreciation. Net leases explain part of it (the tenant pays); the note has to say how much and quote it.
- **Occupancy has several bases.** Realty Income counts properties (98.9 %); EPRA weighs rental value.
- **LTV has as many.** Merlin: 28.9 % its own, 32.3 % EPRA.
- **NTA adds back a tax.** Merlin's NTA adds 544.6 of 574.5 M EUR of deferred tax: right for a SOCIMI that
  holds, not on a sale outside the regime.
- **No interest expense is not no debt.** D.R. Horton 2025: 241.7 M USD incurred, 158.1 M in cost of sales,
  no line for it on the income statement, and 5,965.5 M of notes payable.
- **Land creditors are debt.** Persimmon 2025: no borrowings, 117.0 M GBP of cash and 623.4 M of land
  creditors inside trade and other payables (423.2 M a year before).
- **Advances of buyers are not free cash.** Neinor 2025: 316.8 M EUR of advances, 85.0 M held in restricted
  accounts.
- **Options look like prudence and are commitments.** D.R. Horton controls 444,900 lots it does not own.
- **An acquisition breaks the series.** Neinor's inventories go from 935.7 to 2,470.9 M EUR in 2025: every
  mean, turn and margin of that year mixes two companies.

## Acceptance

Figures read from the documents of «Sources» (page of the PDF). Tolerance 0.5 % unless said.

1. **Agree Realty** (US, owner, FY2025). Fetched as `property_owner`. FFO 442.7 M USD and operating result
   586.2 M from the tagged lines (computed by hand here from its statements); financial debt with the note
   `debt_may_miss` until the override adds 320.5 M; preferred 175.0 M in the EV.
2. **Realty Income** (US, owner, FY2025). Engine FFO within 2 % of the printed 3,860.3 M USD (p. 51: by hand
   3,876.5 M; the rest is impairments that are not of real estate, joint ventures and furniture). Printed `affo_ps` 4.28 recorded with its
   definition; `ffo_growth_diluted_away` positive.
3. **Merlin** (Spain, owner, ESEF, FY2025). No longer refused. Operating result 399.5 M EUR against the
   «Accounting EBITDA» of 399.4 M (results report, p. 25); financial debt 4,972.4 M and net debt 3,757.4 M
   from the four bond and loan concepts, the company's own being 3,743 M; engine FFO 283.0 M, within 6 % of
   EPRA Earnings 297.2 M and labelled as different; `fair_value_share` 60.7 %; `epra_nta_ps` 15.36 (p. 31).
4. **D.R. Horton** (US, developer, FY2025). Financial debt 5,965.5 M USD or a named gap, **never zero**;
   inventories 25,287.3 M (p. 70); interest incurred 241.7 M and in cost of sales 158.1 M (p. 94), tagged or
   printed; `lots_owned` 147,000 and `lots_controlled` 444,900 (p. 37).
5. **Tri Pointe or KB Home** (US, developer). Tri Pointe FY2025: debt 1,194.6 M USD; pre-interest profit
   408.4 M; return on inventory 12.9 %; interest cover on incurred 5.0 times.
6. **Neinor** (Spain, developer, ESEF, FY2024 and FY2025). `fetch` gives the candidate and `--kind developer`
   is a mandatory question. FY2024 debt is a gap that names `neinor:DeudasConEntidadesDeCredito`, never a
   zero. FY2025 pre-interest profit excludes the 93.7 M bargain purchase.
7. **Persimmon** (UK, developer, ESEF, FY2025): `cfo_before_inventory` 619.6 M GBP; with `land_creditors`
   recorded (p. 26), net debt with land creditors 506.4 M against a net cash of 117.0 M without.
8. **FRP Holdings** (US, mixed, SIC 6500): `property_owner` or `kind_undecided`, and its note reproduces the
   questions `pruebas/frp-holdings.md` answered by hand (joint-venture debt, guarantees, land at cost).
9. A mortgage REIT, a real-estate agency and a bank are still refused, each with its own reason, with and
   without `--kind`.
10. The reports of every company frozen today are identical byte for byte, except the version stamps and any
    company whose debt the part C guard turns into a gap, listed one by one.
11. No first page of either kind shows a FCF normalizado yield, and no table gives a printed measure without
    its definition, document and page.
12. One paid note of each kind passes `check-delivery` and is read whole by Josemi.

Companies 1 to 3 and 4 to 7 cover both continents twice. **[J10]** Recommendation for the first two paid
notes: Merlin and D.R. Horton, the best documented here.

## Out of scope

Mortgage REITs, agencies, funds of property, hotel and care operators; towers, timber and data centres
beyond `--kind`; a NAV or a yield of the engine's own; proportional consolidation of joint ventures (their
debt is a printed measure); commercial developers with no home deliveries; reading land banks by site.

## Choices for Josemi

| | Choice | Recommendation |
|---|---|---|
| J1 | One skill extended, or new skills | extend `value-analyst` |
| J2 | A portfolio value at a yield of the engine's | no |
| J3 | Who confirms a developer under IFRS | the session, contested by the auditors |
| J4 | Fix the debt first and alone | yes, at once |
| J5 | A mid-cycle profit for developers | no: margin against its own range |
| J6 | Graham adapted to real estate | no: seven criteria, gaps said |
| J7 | First page of an owner at cost with no NAV | a dash with its reason |
| J8 | Take the mortgage arm out of a builder's debt | no: say its size |
| J9 | Printed measures questioned one by one or by group | by group, three at most |
| J10 | Companies of the first paid notes | Merlin and D.R. Horton |

## Sources

- EPRA Best Practices Recommendations Guidelines, September 2024, v1.3: earnings pp. 8-12, NAV pp. 12-18, NIY
  pp. 18-20, vacancy p. 21, cost ratios pp. 21-25, LTV pp. 26-30, like-for-like p. 31, capex p. 32. It
  defines neither WAULT nor maintenance capex.
  <https://www.epra.com/application/files/9017/2777/0993/2024-08_-_EPRA_-_BPR_Guidelines_-_v1.3_BSAF.pdf>
- Nareit, Funds From Operations White Paper, 2018 restatement: excludes real-estate depreciation and
  amortisation, gains and losses on sale of certain real estate and on change of control, and write-downs of
  depreciable real estate. <https://www.reit.com/sites/default/files/2018-FFO-white-paper-(11-27-18).pdf>
- US GAAP taxonomy 2024 <https://xbrl.fasb.org/us-gaap/2024/elts/us-gaap-2024.xsd>; IFRS taxonomy 2024
  <https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd>
- Realty Income, 10-K 2025
  <https://www.realtyincome.com/sites/realty-income/files/2026-02/q4-realty-income-12-31-25-10k.pdf>
- Merlin, results report FY2025
  <https://ir.merlinproperties.com/wp-content/uploads/2026/07/Results-report-FY25.pdf>, tagged accounts 2025
  <https://ir.merlinproperties.com/ccaa/2025-en/ixbrl-viewer.htm>, parent accounts 2025
  <https://ir.merlinproperties.com/wp-content/uploads/2026/02/CCAA-Merlin-Properties-2025-EN.pdf>
- Neinor, consolidated accounts 2025 (inventories p. 76, appraisal p. 78, advances p. 80)
  <https://www.neinorhomes.com/uploads/documentos_contenidos/1787/documento/Conso-ACC-ENGL.pdf>, ESEF package
  2024 <https://www.neinorhomes.com/uploads/informes_financieros/337/en/959800FW4JL65YWSQ217-2024-12-31-es-copia.zip>
- D.R. Horton, annual report 2025
  <https://investor.drhorton.com/~/media/Files/D/D-R-Horton-IR/documents/quarterly-reports/2025-dhi-annual-report.pdf>
- Persimmon, annual report 2025
  <https://www.persimmonhomes.com/corporate/media/t2ejxi3y/persimmon-plc-annual-report-2025.pdf> and its
  tagged version
  <https://www.persimmonhomes.com/corporate/media/sxebaizg/213800xi72y57uwn6f31-2025-12-31-t01_preview.xhtml>
- Agree Realty, Kite Realty and Tri Pointe 10-K 2025, and a KB Home 10-Q of February 2026 (it prints the
  balance of November 2025): the tagged pages on their investor-relations sites.
