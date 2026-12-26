# Insurers: European non-life companies under IFRS 17

Third version, reviewed twice, 2026-12-26. It extends the "kinds of company" of `2026-12-22-real-estate-design.md`
(decision 0017) and shares its base with `2026-12-26-banks-design.md`. It is based on the reports of Línea Directa (2022
to 2025), Alm. Brand (2024, 2025), Tryg and Mapfre (2025), and on the tagged filings of the first two, Mapfre, Coface,
Revo and Gjensidige. Page numbers are pages of the PDF, not printed ones. Sources, hand calculations and failures are in
`.superpowers/insurers/research.md`, outside git.

The plan is written against `main` once the branches that touch `report.py`, `reasons.py`, `keyfigures.py`,
`metrics/real_estate.py` and `data/printed_measures.toml` are merged, and after phases 0 and 1 of the banks design.

## Why

`esef/scope.py::financial_kind` refuses every insurer. Only lifting the refusal would give a wrong report:

- **Cash flow.** Premiums come before claims: free cash flow would show customers' money as the owner's.
- **Debt and capital.** The main liability is the insurance contracts. EV, net debt, ROCE and the current ratio omit it
  or call it debt.
- **Profit of the year.** It contains corrections to the claims of earlier years. At Línea Directa in 2025 the new
  estimate of those claims added 18.75 M€ to a profit before tax of 114.1 M€, and no tag says so.

## What the companies teach

1. **One tag holds two different things.** `InsuranceContractsIssuedThatAreLiabilities` is the whole insurance liability
   at Coface, Revo and Gjensidige. At Línea Directa it is 2.8 M€ of payables to policyholders; the liability, 853.5 M€,
   is under `InsuranceContractsThatAreLiabilities`.
2. **The content of a tag changes between years.** Línea Directa's `ReinsuranceContractsHeldThatAreAssets` holds a part
   in the 2023 filing: 7.0 of 31.9 M€. The 2024 filing puts the total under a tag of its own, and the 2025 one under the
   standard tag.
3. **A filing can tag almost nothing that is needed.** Alm. Brand uses standard tags for revenue, profit and equity
   only. Its service expenses, service result, reinsurance and insurance liability have tags of its own. Its
   `Liabilities` is 4,469 MDKK, the row "Payables", when all its liabilities are 22,032 (2024 report, p. 118).
4. **"Insurance service result" is before reinsurance at Línea Directa and Mapfre, after it at Tryg, Alm. Brand and
   Revo.** Línea Directa's p. 18 uses the label for insurance plus investments.
5. **The printed combined ratios are not one measure.** Línea Directa's 92.6 % takes reinsurance out of both sides (p.
   61). Tryg's 80.3 % takes it out of the costs only, and divides by a management revenue of 40,356 MDKK and not by the
   41,515 of its accounts (pp. 17, 129, 150). Alm. Brand prints three for 2024: 87.0, 87.2 (p. 7) and 89.0 % (p. 157).
   Mapfre's 92.2 % is on local accounts, without large catastrophes.
6. **The release of the risk adjustment is not a gain on past claims.** It is released as old claims are paid, and a new
   one is set up for new claims. Tryg shows 568 MDKK released on past years, but all the movement of the risk adjustment
   added 286 to the result (p. 185). Línea Directa splits it by rows in 2025 and not in 2022 to 2024, so only the whole
   column can be compared.
7. **Before and after reinsurance can have opposite signs.** Alm. Brand in 2025: the claims of past years cost 166 MDKK
   more, and the reinsurers' part improved by 280. Net, a gain of 114 (2025 report, p. 137). Línea Directa gives no such
   part (p. 86).
8. **Three sources on past claims give three answers.** For Línea Directa in 2025 the movement of the liability has a
   gain of 18.75 M€ from the estimate (p. 85), the claims table of the same accounts one of 84.0 M€ (p. 89), and the
   Solvency II template S.19.01 a cost of 39.7 M€ (SFCR pp. 76–77). In 2023 the first is a **cost** of 30.6 M€ and the
   second a gain of 26.4 M€. Their perimeters differ: the claims table is undiscounted and leaves out some covers; the
   template is of one company.
9. **IFRS 17 rewrote 2022.** Línea Directa's equity at the end of 2022 is 290.5 M€ as first published and 300.3 M€
   restated. Its combined ratio is 96.3 % and 95.9 %, and its insurance liabilities are 791.0 and 610.3 M€.
10. **Some costs of insuring stay out of the insurance result.** IFRS 17 leaves out the expenses that the company does
    not attribute to contracts. Coface's margin is 17.7 %, and 8.7 % after its 135.1 M€ of them.
11. **An insurer can hold a bank, or pensions.** Coface's insurance liabilities are 25 % of its liabilities; its
    factoring business owes 3,072 M€. Gjensidige's are 37 %, because of 76,608 MNOK of unit-linked savings.
12. **Mapfre is another problem.** About 52 % of its insurance liabilities are outside the premium allocation approach
    (PAA), which only its own tags and its notes say. 37 % of its profit belongs to minorities.

## A. Scope of the first phase

| Company | Answer |
|---|---|
| Non-life, EU or EEA, ESEF, IFRS 17, at least 90 % of insurance liabilities under the PAA, no bank | **Accepted**: `insurer` |
| Composite, life, or non-life with less than 90 % under the PAA | `kind_not_ready`: needs the CSM and the value of life business |
| Reinsurer | `kind_not_ready`: long tail, catastrophes, different combined ratio |
| Group that the bank test of the banks design names a bank | It belongs to that design. Asked for as `insurer`: `kind_refused`, `insurer_with_bank` |
| Insurance liabilities under 50 % of all liabilities | `kind_refused`: `insurer_mixed` |
| **European insurer with no ESEF report** (Tryg, Allianz: not in the index) | **Stop and tell the owner. Never import it as a PDF** |
| United States (US GAAP), United Kingdom, Switzerland | Refused as today, with the reason |
| Insurance broker | Not an insurer: it bears no claims. A European one is `general`, with the client-funds rule; SEC ones stay refused by SIC code |

Under the PAA revenue is close to earned premium, there is no CSM, and the underwriting margin has one formula. Its
meaning varies with the expenses that each company attributes to contracts (lesson 10).

**The PDF route is a hole today.** `src/valor/pdf/importer.py` has no check for financial companies: an imported insurer
would be `general` and get free cash flow, EV and ROCE. `import_report` will refuse with `financial_company_not_by_pdf`
when the stored company has a financial kind, or when the text of the statement pages of the header has a label of
insurance liabilities or of insurance service result from a short closed list, in the four languages that the importer
reads: «pasivos por contratos de seguro», "insurance service result", «résultat des activités d'assurance» (Coface),
«versicherungstechnisches Ergebnis». The plan completes it from real reports.

**Detection**, on the latest balance. Only `ifrs-full` tags count, and a tagged zero is not a presence:

1. **The bank test goes first.** The banks design owns it: which tags it reads, always, and from what share of the
   assets customers' deposits or customers' loans name a bank. Coface must stay outside it: customers' deposits are 6 %
   of its assets; its factoring receivables, 37 %, have a tag of its own.
2. **`valor fetch <LEI> --kind insurer|reinsurer|composite --kind-reason "…"` stores a candidate.** No standard tag says
   which contracts are under the PAA, or that a company is a reinsurer. The last two kinds answer `kind_not_ready`.
3. **A candidate gives no figure, table or report** until every line of the check is tagged or recorded from the page.
   Until then the answer is `insurer_check_pending`, with the names of what is missing: never zero, never passed. The
   lines:
   - total liabilities: `Liabilities` when it fits `EquityAndLiabilities` − `Equity`; if not, that difference;
   - `insurance_liabilities`: `InsuranceContractsThatAreLiabilities`; if missing,
     `InsuranceContractsIssuedThatAreLiabilities`, only from 10 % of total liabilities; else from the page (Alm. Brand);
   - `paa_liabilities`: always from the page, the balance sheet or the accounting policies;
   - customers' deposits and loans, only when the filing has a bank tag.
4. Then the limits apply: named a bank, `insurer_with_bank`; insurance under 50 % of total liabilities, `insurer_mixed`;
   under 90 % under the PAA, `kind_not_ready`. `--kind` cannot lift a failed check.

Shares of total liabilities: Línea Directa 88 %, Revo 87 %, Mapfre 84 %, Alm. Brand 70 %, Gjensidige 37 %, Coface 25 %.
Under the PAA: Línea Directa and Alm. Brand (2024 report, p. 177) 100 %, Mapfre 48 %.

## B. Where each figure comes from

### Tagged, read by the engine

| Line | Concept (`ifrs-full:`) | Check |
|---|---|---|
| Insurance revenue | `InsuranceRevenue` | Missing: `insurance_revenue_not_tagged`, and no margin. `InsuranceRevenueOtherAmounts` is never used instead |
| Insurance service expenses | `InsuranceServiceExpensesFromInsuranceContractsIssued` | The identity below |
| Insurance service result | `InsuranceServiceResult` | Before or after reinsurance: decided by the identity |
| Reinsurance result | `IncomeExpensesFromReinsuranceContractsHeldOtherThanFinanceIncomeExpenses` | The identity |
| Insurance liability | Detection, step 3 | At least 10 % of liabilities |
| Insurance assets | `InsuranceContractsThatAreAssets`, or `InsuranceContractsIssuedThatAreAssets` | Zero counts as `absent`. Mapfre has 4.5 M€ |
| Reinsurance asset | `ReinsuranceContractsHeldThatAreAssets` | **Never used alone**: no float for a year until the session confirms or records `reinsurance_assets` from the balance sheet of that year |
| Reinsurance liability | None | `…ThatAreLiabilities` is 936 k€ of payables to reinsurers at Línea Directa |
| Profit of the owners | `ProfitLossAttributableToOwnersOfParent`, or `ProfitLoss` less minorities | Existing line |
| Equity of the owners | `Equity` less `NoncontrollingInterests`, as for banks | The tag `EquityAttributableToOwnersOfParent` is not used: at Alm. Brand it is already without hybrid capital, which would be taken out twice |
| Intangibles, dividends paid | Existing lines | Alm. Brand and Revo tag `IntangibleAssetsAndGoodwill`, which the engine does not read. Phase 1 leaves it so: their tangible book is a gap, `intangibles_not_read`, never equity with intangibles taken as zero. The tagged purchase or sale of own shares is never used as a repurchase: at Línea Directa it is for staff plans and a liquidity contract (pp. 98–99) |

Lines two to eight are recorded from the page, with the ids of the first two rows below, when they have no standard tag
**or when the tag holds only a part**. The recorded figure replaces the tag, and the report says the difference.

**Identity.** With R revenue, E expenses, S service result and C reinsurance result: if S = R − E, S is before
reinsurance and the underwriting result is T = S + C. If S = R − E + C, S is already after it and T = S. With
`reinsurance_result` `absent`, C is zero. Tolerance: one unit of the filing's rounding per term. If neither holds, or a
term is missing: `underwriting_result_unproved`, no figure. At Gjensidige it does not hold, because 4,843 MNOK of its
expenses have a tag of its own; with the total recorded from the page, it does.

### Printed, recorded with `valor printed-measure`

**First page** says whether the page needs the figure or it is optional.

| Id | Unit | Group | First page | Definition, and what it must carry |
|---|---|---|---|---|
| `insurance_service_expenses`, `insurance_service_result`, `reinsurance_result`, `insurance_liabilities` | money | underwriting | **needed** if not tagged | As in the statements; the second and third may be negative, and the third `absent`. The last is a shared id |
| `reinsurance_assets`, `insurance_assets`, `reinsurance_liabilities` | money | underwriting | **needed** | Balance-sheet totals, or `absent`. The first confirms or replaces the tag |
| `paa_liabilities` | money | underwriting | **needed**, latest year | One or several parts |
| `non_attributable_expenses` | money | underwriting | **needed** | Costs of insuring outside the service expenses, less the amortisation of customer relations bought, or `absent` |
| `insurance_finance_result` | money, may be negative | underwriting | **needed** | Interest on the insurance liabilities in profit or loss, net of reinsurance: the net if printed, or its two halves as parts. Not the effect of rate changes |
| `combined_ratio` | fraction, up to 300 % | underwriting | **needed** | Compulsory definition and qualifiers |
| `reinsurance_expense` | money | underwriting | **needed**, unless there is no reinsurance | Premiums ceded |
| `combined_ratio_base` | money | underwriting | **needed** if it is not in the accounts | The denominator (Tryg, Alm. Brand) |
| `loss_ratio`, `expense_ratio` | fraction | underwriting | optional | The two parts of `combined_ratio`; they must add up to it |
| `gross_written_premiums` | money | underwriting | optional | Beside revenue, for growth |
| `past_claims_estimate` | money | reserves | **needed** | Change of the estimate, without the risk adjustment. `--effect raises\|lowers` on the result of the year, `--reinsurance net\|gross`; or `absent` |
| `risk_adjustment_confidence` | fraction | reserves | **needed** | Closing and opening (IFRS 17 §119) |
| `risk_adjustment_service_change` | money | reserves | optional | The whole risk-adjustment column within the insurance service expenses, old and new claims. `--effect` as above, or `absent` |
| `invested_assets` | money | capital | **needed**, closing and opening | Parts. Not receivables, nor investments that back unit-linked contracts. Deposits only if the investment result has their interest |
| `investment_result` | money, may be negative | capital | **needed** | Before the interest on insurance liabilities |
| `hybrid_capital`, `hybrid_coupon` | money | capital | **needed** | Shared, or `absent` |
| `shares_outstanding` | count | capital | **needed**, closing and opening | Shared |
| `dividends_paid`, `share_repurchases` | money | capital | optional | Shared. The second may be `absent`; without it, `payout` is labelled «solo dividendos» |
| `solvency_ratio`, `own_funds`, `solvency_requirement` | fraction, up to 1,000 %; money | capital | **needed** | Eligible own funds and SCR; the ratio has compulsory qualifiers |
| `solvency_ratio_unadjusted` | fraction, up to 1,000 % | capital | **needed** | Without transitionals, volatility or matching adjustment; `absent` if none is used |
| `scr_deferred_tax_adjustment` | money | capital | optional | What deferred taxes take off the SCR, or `absent` |
| `valuation_adjustments` | money, may be negative | capital | optional | Gains and losses not yet in profit, inside equity |

"Shared" means: worded in the table "Shared with insurers" of the banks design (`ce068d5`), not repeated here.

**`absent` is an answer, not an effect.** Today `printed.py` takes it only in `--effect`; the shared base changes that
(banks design, section B: `--absent`, with a page and a passage), and the catalogue marks the ids that this table says.
It is of **one fiscal year**, or of the years that the session names one by one because the passage shows them. A year
not named is a gap, not a zero.

**Parts of opposite sign**, each with its printed sign, are allowed in the four measures that are a net, which
`printed.py` refuses today: `insurance_finance_result` (Tryg: −1,016 and +42), `reinsurance_result`,
`past_claims_estimate` (Alm. Brand: 203 and −46) and `risk_adjustment_service_change`.

**The count for Línea Directa 2025.** For the first page, **23 records: 17 figures and 6 `absent`**; three of the six
name 2025 and 2024, because the opening float and equity need them. With every optional measure of the year, **31: 24
figures and 7 `absent`** (the seventh is `share_repurchases`). Each earlier year of the second table takes up to 14
figures more and its own `absent`, and may be left as gaps.

The maximum of each percentage and the auditor groups by kind come from the shared base. An interrogation question is
identified by the place of its group in the list, so a list may only grow at its end. The qualifiers are compulsory and
always printed:

- **Combined ratio**: `--reinsurance net|costs|gross|unknown` (out of both sides, out of the costs only, not taken out),
  `--discounted yes|no|unknown`, `--accounts ifrs17|ifrs4|local`, `--denominator accounts|own|unknown`,
  `--other-expenses in|out|unknown` (the non-attributable ones), and `--excludes "…"` when something is left out.
- **Past claims**: `net` only when the sign of the reinsurers' column can be tied to the balance or to the result (Alm.
  Brand prints it as "result, net", p. 124). Otherwise `gross`, with `--reinsurers-part not_given|sign_unproved`. The
  row says «antes de reaseguro» and, in the second case, «antes de reaseguro: los signos de la tabla de reaseguro no se
  pueden comprobar».
- **Solvency**: `--perimeter group|solo`, `--model standard|standard_usp|partial|internal`, `--as-of <date>`. The date
  must be the fiscal year end. This keeps out Mapfre's 210.4 % of September.

**Checks.** `solvency_ratio` against `own_funds / solvency_requirement`, within the printed rounding. `combined_ratio`
against these three formulas, with D the recorded base or else R, X the reinsurance expense, and T less the
non-attributable expenses when `--other-expenses in`:

- net on both sides: `1 − T / (D − X)`
- reinsurance in the costs only: `1 − T / D`
- gross: `1 − (T − C) / D`

The report lists **every** formula that reproduces the printed ratio, or says that none does, and names the ones it
could not try. When more than one does, or `--denominator` is not `accounts` and no base is recorded, it says «La
aritmética no demuestra qué definición usa la empresa». (With no reinsurance the three are one, and that is not said.)
If the qualifier says another formula, that is a question for the auditors, not an error.

**Unknowable from public documents**, and the note says so: whether reserves are enough; the claims history before the
oldest year of the table; how much the parent could really take out of each subsidiary; what a catastrophe would really
cost; how much of a year's result comes from a lower confidence level.

## C. Formulas

Values are of the consolidated group. Means are of the opening and closing balances.

| Metric | Formula | When there is no figure |
|---|---|---|
| `underwriting_margin` | T / R | Identity not proved |
| `underwriting_margin_after_other` | (T − non-attributable expenses) / R | Not shown when `absent` |
| `underwriting_margin_span` | Sum of T / sum of R, with the worst year | Fewer than three years on IFRS 17 |
| `float` | Insurance liabilities − insurance assets − reinsurance assets + reinsurance liabilities | A part is missing. Zero only when `absent` |
| `float_cost` | −(T + insurance finance result) / mean float | Mean float ≤ 0: `float_not_positive`. The report joins interest and rate changes in one line: `finance_result_not_split`. Contracts sold, bought or held for sale: `portfolio_moved`, see below |
| `past_claims_points` | Estimate change / R | Missing |
| `investment_yield` | Investment result / mean invested assets | Either missing, or `portfolio_moved` |
| `roe` | Owners' profit less hybrid coupon / mean owners' equity without hybrid capital | Equity ≤ 0 |
| `book_per_share`, `price_book` | Owners' equity without hybrid capital / `shares_outstanding`; price over it | Book ≤ 0, or no share count |
| `tbv_per_share`, `price_tbv`, `per` | The shared formulas of the banks design | Its reasons and codes |
| `payout` | The shared formula of the banks design | The same |
| `book_growth_with_dividends` | (Closing book per share + dividends paid in the year / `shares_outstanding`) / opening − 1. Never the tagged dividend per share | Opening on the old standard |
| `revenue_to_equity` | R / closing equity | None |

Edge cases:

- **The float cost includes the interest on the liabilities, and only the interest.** IFRS 17 claims are discounted, so
  the margin is flattered by an interest that comes back later as a finance expense. Tryg gives the two apart: −1,016 of
  interest and +684 of rates (p. 158). Alm. Brand prints "Changed discount rate and unwinding" as one figure (2024
  report, p. 127), so it has no float cost. If the rate changes go to other comprehensive income, the line in profit is
  the interest (Línea Directa, p. 88).
- **A portfolio that moved.** No result is put over a mean balance, except ROE, when any of these is true:
  `ProfitLossFromDiscontinuedOperations` is not zero; liabilities held for sale are not zero at either closing; the
  session recorded the `perimeter` event of the banks design for that year. The event is for what no standard tag says:
  Alm. Brand moved 2,374 MDKK of liabilities to "held for sale" in 2024 (p. 137), under a tag of its own.
- **Purchases.** Claims acquired with another company enter revenue and expenses alike: 1,159 MDKK at Tryg in 2025 (p.
  150), 1,786 at Alm. Brand in 2024 (p. 121). So the engine's margins are lower than the printed ones.
- **Minorities.** Margins and float are of the whole group; profit, equity, ROE and price are of the owners. If
  minorities take over 10 % of the profit, a fixed sentence says that the two are not of the same people.
- **A subsidiary's ratio beside a group's.** A `solo` ratio is printed with the name of its company, and never divided
  by or compared with group equity. Línea Directa has only an individual one (p. 45).

## D. The first page

| # | Row | Línea Directa 2025 |
|---|---|---|
| 1 | Precio / valor contable | from the price |
| 2 | Rentabilidad sobre el patrimonio | 22.5 % |
| 3 | PER, con el beneficio entre las acciones | from the price |
| 4 | Margen técnico, neto de reaseguro (and after the non-attributable expenses, if there are any) | 7.2 % |
| 5 | Margen técnico de los años comparables, y el peor | 3.2 % (2022–2025); −4.0 % in 2023 |
| 6 | Ratio combinado, según la empresa (with its qualifiers) | 92.6 % |
| 7 | Coste del dinero de los asegurados | −9.3 % |
| 8 | Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos | +1.7, antes de reaseguro |
| 9 | Rentabilidad de las inversiones | 3.6 % |
| 10 | Ratio de solvencia (perimeter, model, date) | 183 %, individual, standard formula with own parameters |
| 11 | Pagado en el año / beneficio | 53 % («solo dividendos» until `share_repurchases` is answered) |
| 12 | Crecimiento de las acciones | −0.1 % |

Every row is there even when it is a gap. Fixed sentences, each only when it is true (the second, when T is over zero;
the third, when it falls):

- «Con menos de cinco años comparables no se puede hablar de un ciclo.»
- «Un coste negativo quiere decir que la empresa ganó dinero asegurando, además de tener el dinero de los asegurados.»
- «El nivel de confianza de las provisiones bajó del X % al Y %. El informe no dice cuánto del resultado viene de ahí.»
- «Las cifras de 2022 y anteriores publicadas con la norma antigua no se comparan con estas.»
- «El ratio de solvencia usa medidas transitorias o de ajuste; sin ellas sería del X %.»

Under the table, when recorded: solvency without the deferred-tax adjustment, and unrealised gains inside equity.

A second table, by year, gives margin, printed ratio with its two parts, growth of revenue and of written premiums,
float, past claims, change of the risk adjustment, yield, equity, dividends and solvency.

## E. What is ruled out, and what replaces it

| Ruled out | Reason printed | Read instead |
|---|---|---|
| Free cash flow (all), its yield, cash conversion, accruals | The cash is premiums collected for claims not yet paid | Payout; profit less what the solvency requirement retains, told in the note |
| EV, EV/EBIT, operating yield | The insurance liability is neither debt nor ignorable | Price / book beside ROE; PER |
| EBIT and its margin, gross margin, ROCE, ROIC | Investments are part of the business, and there is no capital employed apart from customers' money | Underwriting margin, investment yield, ROE |
| Net debt, net debt/EBIT, interest cover on EBIT | The investments are not spare cash. The table still lists subordinated debt | Solvency ratio |
| Current ratio, working capital | The balance sheet is not split into current and non-current | Solvency ratio; liquidity told in the note |
| Maintenance and growth capex | Not what limits the growth of an insurer: capital is | Revenue / equity |

**What still holds for each school:**

- **Graham.** Size, uninterrupted profit and dividends, PER, price/book. The criterion of financial strength answers «no
  aplicable» with its reason, not «suspenso». Growth over ten years is `unknown`: IFRS 17 cuts it.
- **Lynch.** What type of company it is, growth and its price, and whether growth comes by cutting prices: written
  premiums beside the loss ratio. PEG only if the years are all on IFRS 17.
- **Dorsey.** Cost advantage (`expense_ratio`), habit and distribution. No switching costs in motor cover without proof.
- **Buffett, Munger, Fisher.** What the float costs, discipline when prices fall, honesty of reserves. An underwriting
  loss is the price paid for the float (Berkshire letter, 2016).

Price/book beside ROE leads the page. Nissim (2013, US insurers; abstract only) finds that book multiples value insurers
better than earnings multiples, better still with ROE, and worse without accumulated OCI. Book is taken whole.

## F. The accounting breaks

One table of breaks by kind, shared with banks: standard, first year, lines affected. **The first year is the first
comparable one, not the year of adoption**: the engine cuts a window when `min(years) < first <= max(years)`
(`report.py::crosses_asc606`).

- **IFRS 17, adopted in 2023: the break is between 2021 and 2022, so its first year is entered as 2022.** With 2023,
  valid growths of 2023 over 2022 would be cut. Every insurance line of 2022 comes from the 2023 filing only. Today the
  engine merges the filings, and a tag of the old standard that the 2023 filing no longer gives, such as
  `LiabilitiesArisingFromInsuranceContracts`, would stay in the same year.
- **Lines that break**, a closed list: insurance revenue, service expenses and result, reinsurance, insurance
  liabilities, assets and float, combined, loss and expense ratios, past claims, profit, equity, and all that is
  computed from them. No growth, mean or chart line of these crosses 2021/2022: `accounting_break_ifrs17`. The number of
  shares, dividends and buybacks do **not** break.
- **The balances of 1 January 2022 on the new standard are not used.** The 2023 filing gives some, but the engine would
  keep them as fiscal year 2021, which is on the old standard. So what needs an opening balance of 2022 (ROE, float
  cost, yield, book growth) is a gap, `first_year_of_standard`, and that equity is never read as 2021's.
- **2022 is shown once.** Older years appear only in their own table, «norma antigua», with five rows: earned premiums
  net of reinsurance, combined ratio, technical provisions, equity and profit.
- **IFRS 9** need not be restated. Línea Directa's 2022 has no expected-loss provision (2023 report, p. 29); it is
  marked.
- **2027 breaks two series.** IFRS 18 changes the presentation of the income statement. The review of Solvency II,
  Directive (EU) 2025/2 and Delegated Regulation (EU) 2026/269, applies from 30 January 2027 and changes, among others,
  the risk margin. Solvency ratios before and after never share a growth figure.

## G. Solvency II: what enters and how it is read

**The solvency report (SFCR) is a PDF the analyst reads, not a file the engine parses.** It is stored with `valor
pdf-fetch` and its figures enter as printed measures.

**The S.19.01 triangles do not give a figure.** They exist only in individual reports: Implementing Regulation (EU)
2023/895 asks for them in Article 3 (individual) and not in Article 4 (group). They are gross and undiscounted, a
mistake in one cell changes the answer (Línea Directa's has one, p. 76), and here they gave the opposite sign to the
audited accounts. They may only raise a question. The figure is the change related to past service in the movement of
the liability, which IFRS 17 §103 obliges to show, because it went through the profit of the year. When another source
points the other way, the note says so, and the judgement on reserves can hardly be other than `no_lo_se`.

**How the ratio is read**, in the reference file:

1. Own funds by tier. Article 82 of Delegated Regulation (EU) 2015/35, for the SCR: Tier 1 at least half of it, Tier 3
   under 15 %, Tiers 2 and 3 together at most half. Línea Directa is all Tier 1; Mapfre has 84 % in Tier 1.
2. **What deferred taxes take off the requirement.** The SCR is reduced by the tax that a large loss would save. At
   Línea Directa this is 80.4 M€; without it the SCR is 321.6 M€ and the ratio 137 %, not 183 %. 31.1 M€ rest on
   deferred taxes already on the balance sheet; the other 49.3 M€, on profits still to come (SFCR pp. 65–67).
3. The ratio without transitional measures and adjustments (template S.22.01). Mapfre: 205.3 % and 203.8 %.
4. The model, the company's own target range and what it says of a fall in markets.
5. Dividends already deducted, and what cannot move: Mapfre leaves out 384.7 M€ of minorities' own funds (p. 94).
6. **Own funds are not equity.** They take out intangibles and acquisition costs and revalue the liabilities. Línea
   Directa's bridge starts at the individual equity in Spanish accounts, 357.6 M€, and not at the group's 404.5 M€.

**Not valid.** Comparing sensitivities: EIOPA says that "The information regarding the risk sensitivity, including the
sensitivity of the SCR, is not comparable across different undertakings/groups, mainly with regard to the outcome of
stress testing and sensitivity analysis for material risks and events" (2017 statement, 2.20, p. 8). Two more are **our
own rule**: ranking companies by their ratio, and comparing a group with a subsidiary.

**Dividend capacity** is a judgement in the note, not a figure of the engine: own funds over the company's own target,
dividends deducted, and what the parent receives from its subsidiaries.

## H. Skill

- **`SKILL.md`**: the description and step 1 stop refusing the companies of row 1 of the scope, and say that for an
  insurer with no ESEF report one stops and tells the owner. Step 2 confirms the kind; step 3 records the figures marked
  **needed** first. `references/pdf.md` says the same.
- **`references/insurer.md`**: where each figure is in a report, the traps of this document, how to read the combined
  ratio, the reserves and the solvency ratio, and which comparisons are not valid. Two traps: the Italian layout has a
  row "Variazioni della passività per sinistri accaduti" that is not proved to be past service (Revo), so it is not
  recorded as such; and of several printed combined ratios, the one to record is the one that a formula reproduces.
- **`templates/note-insurer.md`**, four pieces with their markers: «Asegurar: qué gana y qué cobra», «Los siniestros de
  otros años», «El dinero de los asegurados y dónde está invertido» (portfolio, unrealised gains or losses, reinsurers
  and their rating), and «Solvencia y lo que puede llegar al accionista». Losses on onerous contracts go in the first;
  catastrophes and what reinsurance covers, in the second or the risks section. One judgement: `[juicio:
  seguros.reservas=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: …]`.
- **Auditors**, three contrary theses to choose from: the profit comes from new estimates of old claims or a lower
  confidence level; growth is bought with low prices that will show in later claims; the capital is weaker than its
  ratio, or cannot reach the shareholder.
- **Questions the interrogation must ask**: does the definition match the ratio; is the good year the cycle; did the
  confidence level change, and what does the company say of why; are past claims before or after reinsurance; what is
  the solvency ratio without adjustments and without deferred taxes; what would one more point of combined ratio cost.
- **`check-note`** gains three rules for this kind: the **first mention in each section** of a combined ratio or a
  solvency ratio without its qualifiers in the same paragraph fails; a growth figure of a line that breaks across
  2021/2022 fails; «flujo de caja libre», «EV» and «ROCE» fail outside a sentence that says why they do not apply.

## Acceptance

Line by line against these figures, worked by hand from the reports. Tolerance: 0.5 % of the figure, or 0.1 points.

**Línea Directa**, thousand euros (2025 report pp. 15–18, 61, 85–88, 98, 131, 154; 2023 report pp. 18–22, 59, 100–103,
151). In past claims and risk adjustment, + raises the result:

| | 2025 | 2024 | 2023 | 2022 (IFRS 17) |
|---|---|---|---|---|
| Insurance revenue | 1,076,705 | 991,329 | 960,266 | 925,444 |
| Service expenses | 985,120 | 934,704 | 995,577 | 878,910 |
| Reinsurance result | −14,163 | −5,399 | −2,914 | −9,404 |
| Underwriting result | 77,422 | 51,226 | −38,225 | 37,130 |
| Underwriting margin | 7.19 % | 5.17 % | −3.98 % | 4.01 % |
| Combined ratio, by our formula (net) | 92.62 % | 94.70 % | 104.08 % | 95.87 % |
| Combined ratio, printed | 92.6 % | 94.7 % | 104.1 % | 95.9 % |
| Loss and expense ratio, printed | 71.6 + 21.0 | 72.6 + 22.1 | gap | gap |
| Gross written premiums | 1,134,670 | 1,019,606 | 973,281 | 946,679 |
| Their growth, and that of revenue | 11.3 %; 8.6 % | 4.8 %; 3.2 % | 2.8 %; 3.8 % | none |
| Float | 824,371 | 733,369 | 683,372 | 588,326 |
| Interest on the liabilities, net | −4,998 | −8,683 | −4,646 | 425 |
| Float cost | −9.30 % | −6.01 % | +6.74 % | gap |
| Past claims: estimate, gross | 18,750 | −2,124 | −30,634 | 3,866 |
| The same, points of revenue | +1.74 | −0.21 | −3.19 | +0.42 |
| Risk adjustment, whole column | −1,756 | −88 | −6,977 | −166 |
| Profit | 85,710 | 64,217 | −4,390 | 63,126 |
| Equity | 404,455 | 358,317 | 313,035 | 300,331 |
| ROE | 22.5 % | 19.1 % | −1.4 % | gap |
| Solvency ratio (individual) | 183 % | 185 % | 180 % | 188 % |

Margin 2022–2025: 3.23 %. The two gaps of 2022 are `first_year_of_standard`. Over the four years the estimate of past
claims took 10.1 M€ from the result: 2025 does not make up for 2023. `non_attributable_expenses` is `absent` (what the
report calls so is other services, foundation and directors, pp. 45, 130). Investment yield 2025: 41,785 / mean of
1,217,320 and 1,081,421 = 3.64 %. Payout 2025: 45,017 / 85,710 = 52.5 %; the 1,088 of own shares are for staff and
liquidity, so `share_repurchases` is `absent`. Shares: 1,087,234,079 (p. 154); a year before, 1,088,222,647 (p. 98).
Book per share 2025: 0.372 €; tangible, 0.322 €; valuation adjustments −3,846. Solvency without the deferred-tax
adjustment: 440,389 / 321,589 = 137 %. No sentence on the confidence level: it stays at 85 %.

**Alm. Brand**, 2024, million Danish kroner (2024 report pp. 7, 24, 115–124, 127, 132, 137, 157):

- Insurance liability 15,410, recorded, is 69.9 % of 22,032. The tag `Liabilities` (4,469) is rejected.
- 12,869 − 10,980 − 472 = 1,417, with S already after reinsurance. Margin 11.01 %.
- Combined ratio: 87.2 % with the base of 11,083; without it the formula gives 88.99 %, the 89.0 % of p. 157.
- Past claims, **`net`: +157**, or +1.22 points of revenue; gross +203, reinsurers −46. Risk adjustment +30.
- The sentence on the confidence level appears: from 71 % to 69 %. Float 15,114. Float cost: no figure, for
  `finance_result_not_split` and `portfolio_moved`.
- ROE (777 − 29) / mean of 13,006 and 13,547 = 5.63 %, with hybrid capital of 397 taken out once.
- Solvency 5,650 / 3,122 = 181 %, `group`, `partial`. Tangible book: gap, `intangibles_not_read`.
- Payout 848 / (777 − 29) = 113 %, «solo dividendos». It paid 441 for its own shares (p. 120) under programmes with two
  purposes, and prints no split of what was paid: the row says so.

**Revo** (Italy), 2025, is the **detection case only**, from its tags: candidate, insurance liabilities 86.9 % of the
total, then `insurer_check_pending` naming `paa_liabilities`. No figure of it is accepted until its PDF is read.

**Tryg**, 2025 (2024), million Danish kroner, is a **reading trap, not an accepted company**: it has no ESEF report in
the index. The formulas are tested with hand-made facts:

- Underwriting result 7,945, without subtracting reinsurance twice. Margin 19.14 %; after 578 of other costs, 17.75 %.
- Combined ratio, printed 80.3 % (81.7 %). With its base of 40,356 (38,596), costs only gives 80.31 % (81.72 %) and is
  the one that fits. Without the base, net on both sides gives 80.28 % (81.73 %) and fits too, with the wrong
  definition: the report must say that the arithmetic does not prove it. Float 44,959.
- Float cost −(7,945 − 1,016 + 42) / 44,477 = −15.7 %, with interest only.
- Past claims, estimate, `gross` with `sign_unproved`: +157 (+262). The reinsurers' table (p. 177) adds up as movements
  of an asset, but agrees with p. 150 only if the same signs are read as expense. So neither +326 (−1,372) nor the
  printed 895 (832), which contain the risk adjustment of past years, may be recorded. Risk adjustment, whole column:
  +286 (+153).
- ROE 14.1 % without the 1,655 of hybrid capital. The sentence: from 75 % to 65 %.

**Refusals.** Mapfre 2025 stops at the PAA rule (48 %, from its notes or its own tags). Coface 2025 is not named a bank,
and is `insurer_mixed` (25 %), as is Gjensidige 2024 (37 %). Alm. Brand, just fetched, answers `insurer_check_pending`
with the insurance and PAA liabilities missing. `--kind reinsurer` answers `kind_not_ready`. Tryg by the PDF route is
refused. Merlin, Insur, Pluxee, Inditex and the other frozen companies do not change by one byte.

**Trap tests**, one for each: the 2,752 tag; the reinsurance tag of 2023 with 7,019 of 31,939; the service result after
reinsurance; the label of p. 18; a ratio over 100 %; the EPS printed as 0.08 when it is 0.079; the 2022 with two
standards; a solvency date that is not the year end; a float under zero; a loss year; own shares bought for staff
counted as a payout; a missing line of the check taken as zero; `absent` this year and a figure the year before; Tryg's
ratio with and without its base; the equity of 1 January 2022 taken as 2021; the growth of 2023 over 2022 cut.

## Phases, each merged alone

1. **Non-life under the PAA, the whole of this document**, after phases 0 and 1 of the banks design. Two merges: *1a*
   engine, with `insurer` closed outside the tests; *1b* skill, template and auditors, which opens it. The filing of the
   second accepted company, Alm. Brand 2024, is captured and read (`~/.cache/insurers/esef`).
2. **Claims table of IFRS 17 §130**: first estimate against the latest, by accident year. It first needs an explanation
   of lesson 8.
3. **Composites and life**: CSM and its movement, new business value, guarantees, lapses, results by segment. Mapfre.
4. **Reinsurers**, with catastrophes. 5. **United States**, once real filings are captured.

## Risks

- **Many figures by hand**, more where tags are poor (Alm. Brand needs four more). **Few companies accepted** (D8).
- **A definition recorded wrongly** gives a right figure with a wrong meaning. The three formulas catch part of it.
- **The banks design owns the shared base.** If it changes, this document follows.

## Decisions the owner may want otherwise

| # | Decision | Recommendation and reason |
|---|---|---|
| D1 | Start without Mapfre and the other composites | **Yes.** Half of Mapfre's liabilities need measures that phase 1 does not have; its margin alone would mix life and non-life |
| D2 | The engine's own underwriting margin above the company's combined ratio | **Yes.** It has one formula for all, though not one meaning; the margin after non-attributable expenses goes beside it, and the printed ratio below with its own definition |
| D3 | The estimate of past claims apart from the risk adjustment, and only the first on the page | **Yes.** The release of old risk adjustment is routine, and reports place it in different rows |
| D4 | Interest on the liabilities inside the float cost, rate changes outside | **Yes.** It is less kind to the company, and does not credit a rise of rates as cheap money. The price: no float cost when the report joins the two, as Alm. Brand does |
| D5 | The solvency report as a PDF that is read, and S.19.01 out of the figures | **Yes.** They do not exist for groups, and in the one case worked they contradicted the audited accounts |
| D6 | Ten per cent as the most that may be outside the PAA | **Yes**, as a judgement, not from evidence: the accepted companies are at 0 % |
| D7 | United Kingdom out | **Yes, for now.** No British report could be read |
| D8 | **Build a phase that today serves very few companies** | **Your choice.** Of seven insurers looked at, two are worked and accepted: Línea Directa, the only Spanish one, and Alm. Brand. Revo looks like a third, but its PDF is not read. Tryg would fit but has no ESEF report in the index; Mapfre, Coface and Gjensidige are refused. The large groups, with life business, would wait for phase 3. I recommend going on if you want Línea Directa or small non-life companies, because phase 3 needs all of this too. If you want Mapfre, this phase alone does not give it |

## Verified and not

**Verified**: the tags of Línea Directa 2022 to 2025, Alm. Brand and Gjensidige 2024, and Mapfre, Coface and Revo 2025;
Línea Directa's combined ratio in four years; the 2025 and 2024 figures of Tryg; the articles cited, in Spanish.

**Not verified**: any US insurer, UK insurer or reinsurer; the PDF reports of Revo and Gjensidige; Occident, whose site
blocks automated reading; Mapfre's full annual accounts, not found; why Línea Directa's three sources on past claims
disagree. The present engine was read, not run.

**Books not read**: Nissim, *Analysis and Valuation of Insurance Companies* (2010), for a 403, and the four on solvency
listed in `research.md`.
