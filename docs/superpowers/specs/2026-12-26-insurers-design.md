# Insurers: European non-life companies under IFRS 17

First version, 2026-12-26. Not reviewed yet. It extends the "kinds of company" of
`2026-12-22-real-estate-design.md` (decision 0017). It is based on the 2025 reports of Línea Directa, Tryg, Mapfre and
Coface, and on Línea Directa's reports of 2022 and 2023. Page numbers are pages of the PDF, not printed ones. The
sources with their addresses, the hand calculations and what failed are in `.superpowers/insurers/research.md`, outside git.

`report.py`, `reasons.py`, `keyfigures.py`, `metrics/real_estate.py` and `data/printed_measures.toml` are being changed
on another branch. That branch is merged first, and the plan is written against the merged files.

## Why

`esef/scope.py::financial_kind` refuses every insurer. If the refusal were only lifted, the report would be wrong rather
than incomplete:

- **Cash flow.** Premiums are collected before claims are paid, so operating cash flow grows with the premiums written.
  Free cash flow would show customers' money as the owner's.
- **Debt and capital.** The main liability is the insurance contracts. EV, net debt, ROCE and the current ratio either
  leave it out or count it as ordinary debt.
- **Profit of the year.** It contains corrections to the claims of earlier years. At Línea Directa in 2025 they added
  35.4 M€ to a profit before tax of 114.1 M€, and no tag says so.

## What the four companies teach

1. **One tag holds two different things.** `InsuranceContractsIssuedThatAreLiabilities` is 1,445.0 M€ at Coface, its
   whole insurance liability. At Línea Directa it is 2.8 M€ of payables to policyholders; the liability, 853.5 M€, is
   under `InsuranceContractsThatAreLiabilities`. A float built on the first tag would be 300 times too small.
2. **The content of a tag also changes between years.** Línea Directa's `ReinsuranceContractsHeldThatAreAssets` is the
   balance-sheet total in 2025 (29.2 M€), but 7.0 M€ of a 31.9 M€ total in the 2023 filing. That filing gives its whole
   insurance liability, 715.3 M€, under no standard tag.
3. **"Insurance service result" is before reinsurance in some reports and after it in others.** Línea Directa and Mapfre
   print it before; Tryg prints it after (p. 129). Línea Directa also uses the same label for insurance plus investments
   on p. 18.
4. **The printed combined ratios are not one measure.** Línea Directa's 92.6 % takes reinsurance out of both sides
   (definition p. 61). Tryg's 80.3 % takes it out of the costs only, and divides by a management revenue of 40,356 MDKK
   and not by the 41,515 of its accounts (pp. 17, 129, 150). Mapfre's 92.2 % is on "homogenized local accounting" and
   leaves out significant catastrophes, so it is not on the basis of its IFRS accounts.
5. **"Reserve releases" can be a change of prudence.** Tryg's 2025 gain on past years is 724 MDKK: 157 from the estimate
   of claims and 568 from the risk adjustment, whose confidence level went from 75 % to 65 % that year (p. 185).
6. **Three sources on past claims give three answers.** For Línea Directa in 2025, the movement of the liability in the
   accounts shows a release of 35.4 M€ (pp. 85–86), the claims table of the same accounts one of 84.0 M€ (p. 89), and the
   Solvency II template S.19.01 a top-up of 40.0 M€ (SFCR pp. 76–77). In 2023 the first shows a **top-up** of 37.6 M€
   and the second a release of 26.4 M€. Their perimeters differ: the claims table is undiscounted and leaves out reinsured
   guarantees, travel assistance and recoveries (p. 88); the template is of the individual company.
7. **IFRS 17 rewrote 2022.** Línea Directa's equity at the end of 2022 is 290.5 M€ as first published and 300.3 M€
   restated. Its combined ratio is 96.3 % and 95.9 %, and its insurance liabilities are 791.0 and 610.3 M€.
8. **Printed EPS can be useless.** Línea Directa prints 0.08 and 0.06 €; profit over shares is 0.079 and 0.059.
9. **An insurer can hold a bank.** Coface's insurance liabilities are 25 % of its liabilities; its factoring business owes
   3,072 M€. Its deposits use tags that today's list of bank tags does not hold.
10. **Mapfre is another problem.** About 52 % of its insurance liabilities are measured outside the premium allocation
    approach (PAA), 37 % of its profit belongs to minorities, and its insurance revenue has only a tag of its own.

## A. Scope of the first phase

| Company | Answer |
|---|---|
| Non-life, EU or EEA, ESEF, IFRS 17, at least 90 % of insurance liabilities under the PAA, no bank | **Accepted**: `insurer` |
| Composite, life, or non-life with less than 90 % under the PAA | `kind_not_ready`: needs the CSM and the value of life business |
| Reinsurer | `kind_not_ready`: long tail, catastrophes, different combined ratio |
| Insurer and bank in one group, whichever is larger | `kind_refused`: `insurer_with_bank` |
| Holding where insurance liabilities are under 50 % of all liabilities | `kind_refused`: `insurer_mixed` |
| United States (US GAAP), United Kingdom, Switzerland | Refused as today, with the reason |
| Insurance broker | Not an insurer: it bears no claims. A European one is `general`, with the client-funds rule; SEC ones stay refused by SIC code |

This is narrow because the figures are only right there. Under the PAA, revenue is close to earned premium, there is no
CSM, and the underwriting margin has one meaning.

**Detection.** On the latest balance, using only `ifrs-full` facts that are not zero:

1. Bank tags first. The list gains `DepositsFromCustomersAtAmortisedCost` and `DepositsFromBanksAtAmortisedCost`, read
   **only when insurance tags are also present**, so that no other company changes.
2. The insurance liability is `InsuranceContractsThatAreLiabilities`. If that is missing, it is
   `InsuranceContractsIssuedThatAreLiabilities`, and only when it is at least 10 % of total liabilities. Otherwise it is a
   gap, `insurance_liability_unclear`, that `insurance_liabilities` recorded from the page fills (Línea Directa 2023).
3. From 50 % of total liabilities the company is a **candidate** `insurer`. The engine never decides alone, because no
   standard tag says which contracts are under the PAA or whether the company is a reinsurer.
4. The session confirms with `valor fetch <LEI> --kind insurer --kind-reason "…"`. `--kind` cannot lift rule 1.
5. The session records `paa_liabilities` from the balance sheet or its note. `report-tables` stops with
   `insurer_paa_missing` until it is there, and with `kind_not_ready` under 90 %.

Shares of total liabilities: Línea Directa 88 %, Mapfre 84 %, Coface 25 %. Mapfre passes rule 3 and stops at rule 5 (48 %).

## B. Where each figure comes from

### Tagged, read by the engine

| Line | Concept (`ifrs-full:`) | Check |
|---|---|---|
| Insurance revenue | `InsuranceRevenue` | Missing: `insurance_revenue_not_tagged`, and no margin. `InsuranceRevenueOtherAmounts` is never used instead |
| Insurance service expenses | `InsuranceServiceExpensesFromInsuranceContractsIssued` | Used in the identity below |
| Insurance service result | `InsuranceServiceResult` | Before or after reinsurance: decided by the identity |
| Reinsurance result | `IncomeExpensesFromReinsuranceContractsHeldOtherThanFinanceIncomeExpenses` | Recorded from the page if not tagged |
| Insurance liability | Rule A2 | At least 10 % of liabilities |
| Reinsurance asset | `ReinsuranceContractsHeldThatAreAssets` | The session compares it with the balance sheet. A recorded figure replaces the tag, and the difference is said |
| Reinsurance liability | None | `…ThatAreLiabilities` is 936 k€ of payables to reinsurers at Línea Directa. Recorded if the balance sheet has that row |
| Profit and equity of the owners | `ProfitLossAttributableToOwnersOfParent`, `EquityAttributableToOwnersOfParent`, or `Equity` with no minorities | Existing lines |
| Intangibles, dividends, treasury shares | Existing lines | None |

**Identity.** With R revenue, E expenses, S service result and C reinsurance result: if S = R − E, S is before
reinsurance and the underwriting result is T = S + C. If S = R − E + C, S is already after it and T = S. Tolerance: one
unit of the filing's rounding per term. If neither holds, or S is missing: `underwriting_result_unproved`, no figure.

Tags were checked in the filings of Línea Directa, Mapfre and Coface. Tryg was read from the PDF only.

### Printed, recorded with `valor printed-measure`

| Id | Unit | Group | Definition | What it must carry |
|---|---|---|---|---|
| `paa_liabilities` | money | underwriting | no | One or several parts |
| `reinsurance_result` | money, may be negative | underwriting | no | Only if not tagged |
| `reinsurance_expense` | money | underwriting | no | Premiums ceded, for the ratio net on both sides |
| `insurance_finance_result` | money, may be negative | underwriting | yes | Interest on insurance liabilities in profit or loss, net of reinsurance |
| `combined_ratio` | fraction, up to 300 % | underwriting | **yes** | The qualifiers below |
| `combined_ratio_base` | money | underwriting | yes | The denominator, only if it is not in the accounts (Tryg) |
| `insurance_liabilities`, `reinsurance_assets` | money | underwriting | no | Balance-sheet totals, when the tag is missing or holds a part |
| `reinsurance_liabilities` | money | underwriting | no | Or `absent` |
| `incurred_claims_liability` | money | reserves | no | Closing balance, gross |
| `past_claims_estimate` | money | reserves | yes | `--effect raises\|lowers\|absent`, on the result of the year |
| `past_claims_risk_adjustment` | money | reserves | yes | The same |
| `risk_adjustment_confidence` | fraction | reserves | no | Each year (IFRS 17 §119) |
| `invested_assets` | money | capital | yes | Parts; investments backing unit-linked contracts left out |
| `investment_result` | money, may be negative | capital | yes | Before the interest on insurance liabilities |
| `hybrid_capital`, `hybrid_coupon` | money | capital | no | Additional Tier 1 inside equity and its interest of the year, or `absent` |
| `own_funds`, `solvency_requirement` | money | capital | no | Eligible own funds and SCR |
| `solvency_ratio` | fraction, up to 1,000 % | capital | **yes** | The qualifiers below |
| `solvency_ratio_unadjusted` | fraction, up to 1,000 % | capital | no | Without transitionals, volatility or matching adjustment; `absent` if none is used |

Three changes to the command. Today a percentage over 100 is refused, so each measure gets its own maximum. The three
auditor groups become a list per kind, still three at most. The qualifiers are compulsory, like the basis of a net asset
value today:

- **Combined ratio**: `--reinsurance net|costs|gross|unknown` (out of both sides, out of the costs only, not taken out),
  `--discounted yes|no|unknown`, `--accounts ifrs17|ifrs4|local`, and `--excludes "…"` when something is left out.
- **Solvency**: `--perimeter group|solo`, `--model standard|partial|internal`, `--as-of <date>`. The date must be the
  fiscal year end. This keeps out Mapfre's 210.4 % of September, printed beside its year-end figures.

The qualifiers are printed with the figure, always.

**Checks.** `solvency_ratio` against `own_funds / solvency_requirement`, within the printed rounding. `combined_ratio`
against these three formulas, with D the recorded base or else R, and X the reinsurance expense:

- net on both sides: `1 − T / (D − X)`
- reinsurance in the costs only: `1 − T / D`
- gross: `1 − (T − C) / D`

The report says which one reproduces the printed ratio, or that none does. If the recorded qualifier says one and the
arithmetic another, that is a question for the auditors, not an error.

### Unknowable from public documents

Whether reserves are enough; the claims history before the oldest year of the table; how much the parent could really
take out of each subsidiary; what a catastrophe would cost beyond what the company says. The note says so.

## C. Formulas

Values are of the consolidated group. Means are of the opening and closing balances.

| Metric | Formula | When there is no figure |
|---|---|---|
| `underwriting_margin` | T / R | Identity not proved |
| `underwriting_margin_span` | Sum of T / sum of R, with the worst year | Fewer than three years on IFRS 17 |
| `float` | Insurance liabilities − insurance assets − reinsurance assets + reinsurance liabilities | A part is missing. Zero only when recorded as `absent` |
| `float_cost` | −(T + insurance finance result) / mean float | Mean float ≤ 0: `float_not_positive` |
| `past_claims_estimate_share` | Estimate change / incurred claims liability at the end of the year before | Opening missing |
| `past_claims_points` | Estimate change / R, and risk adjustment change / R, apart | Either missing |
| `investment_yield` | Investment result / mean invested assets | Either missing |
| `roe` | Owners' profit less hybrid coupon / mean owners' equity without hybrid capital | Equity ≤ 0 |
| `book_per_share`, `tangible_book_per_share` | Owners' equity without hybrids (less intangibles) / shares outstanding less treasury shares | No share count |
| `book_growth_with_dividends` | Yearly growth of book per share with the dividends per share added back | Start before IFRS 17, or fewer than three years |
| `price_book`, `price_tangible_book` | Price / the above | Book ≤ 0 |
| `per` | Price / (owners' profit less hybrid coupon, / shares) | Loss: `negative_earnings`. A tagged EPS with fewer than three significant digits is never used |
| `payout` | (Dividends + buybacks) / owners' profit | Loss |
| `premiums_to_equity` | R / closing equity | None |

Edge cases:

- **A loss year.** The margin is negative and the float cost positive. Both are shown; nothing is hidden or averaged away.
- **The float cost includes the interest on the liabilities.** IFRS 17 claims are discounted, so the margin is flattered
  by an interest that comes back later as a finance expense. For Línea Directa in 2025 this moves the cost from −9.9 % to
  −9.3 %.
- **Minorities.** Margins and float are of the whole group; profit, equity, ROE and price are of the owners. If minorities
  take over 10 % of the profit, a fixed sentence says that the two are not of the same people.
- **A subsidiary's ratio beside a group's.** A `solo` ratio is printed with the name of its company, and never divided by
  or compared with group equity. Línea Directa's is of the individual insurer; it has no group ratio because it does
  not meet the definition of a group (p. 45).
- **Purchases.** Tryg's revenue includes 1,159 MDKK of claims it acquired (p. 150). The engine uses the accounts, so its
  margin is 19.1 % against a printed 19.7 %, and the note explains why.

## D. The first page

| # | Row | Línea Directa 2025 |
|---|---|---|
| 1 | Precio / valor contable | from the price |
| 2 | Rentabilidad sobre el patrimonio | 22.5 % |
| 3 | PER, con el beneficio entre las acciones | from the price |
| 4 | Margen técnico, neto de reaseguro | 7.2 % |
| 5 | Margen técnico de los años comparables, y el peor | 3.2 % (2022–2025); −4.0 % in 2023 |
| 6 | Ratio combinado, según la empresa (with its qualifiers) | 92.6 % |
| 7 | Coste del dinero de los asegurados | −9.3 % |
| 8 | Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos | +1.7 |
| 9 | Rentabilidad de las inversiones | 3.6 % |
| 10 | Ratio de solvencia (perimeter, model, date) | 183 %, individual, standard formula with own parameters |
| 11 | Reparto / beneficio | 54 % |
| 12 | Crecimiento de las acciones | existing row |

Every row is there even when it is a gap. Fixed sentences, each only when it is true:

- «Con menos de cinco años comparables no se puede hablar de un ciclo.»
- «Un coste negativo quiere decir que la empresa ganó dinero asegurando, además de tener el dinero de los asegurados.»
- «Parte de la mejora viene de reducir el margen de prudencia (del 75 % al 65 %), no de siniestros más baratos.» It appears
  when the confidence level falls.
- «Las cifras de 2022 y anteriores publicadas con la norma antigua no se comparan con estas.»
- «El ratio de solvencia usa medidas transitorias o de ajuste; sin ellas sería del X %.»

A second table, by year, gives margin, printed ratio, float, reserve changes, yield, equity, dividends and solvency.

## E. What is ruled out, and what replaces it

| Ruled out | Reason printed | Read instead |
|---|---|---|
| Free cash flow (all), its yield, cash conversion, accruals | The cash is premiums collected for claims not yet paid. Also, Línea Directa tags its operating cash flow as of discontinued operations | Payout; profit less what the solvency requirement retains, told in the note |
| EV, EV/EBIT, operating yield | The insurance liability is neither debt nor ignorable | Price / book beside ROE; PER |
| EBIT and its margin, gross margin | Investments are part of the business | Underwriting margin and investment yield, apart |
| ROCE, ROIC | There is no capital employed apart from customers' money | ROE |
| Net debt, net debt/EBIT, interest cover on EBIT | The investments are not spare cash. The table still lists subordinated debt | Solvency ratio |
| Current ratio, working capital | The balance sheet is not split into current and non-current | Solvency ratio; liquidity told in the note |
| Maintenance and growth capex | Not what limits the growth of an insurer: capital is | Premiums / equity |

**What still holds for each school**

- **Graham.** Size, uninterrupted profit and dividends, PER, price/book. The criterion of financial strength answers
  «no aplicable» with its reason, not «suspenso». Growth over ten years is `unknown`: IFRS 17 cuts it.
- **Lynch.** What type of company it is, growth and its price, and whether growth comes by cutting prices. PEG only if the
  years are all on IFRS 17.
- **Dorsey.** Cost advantage (expense ratio), habit and distribution. Not switching costs in motor cover without proof.
- **Buffett, Munger, Fisher.** What the float costs, discipline when prices fall, honesty of reserves. The 2016 Berkshire
  letter gives the reading: an underwriting loss is the price paid for the float.

Price/book beside ROE leads the page. Nissim (2013) finds that book multiples value insurers better than earnings
multiples, that they improve with ROE, and that leaving out accumulated OCI makes them worse. So book value is taken
whole, unrealised gains included, and their amount is said beside it.

## F. The accounting breaks

- **2023, IFRS 17.** The comparable series starts in **2022**, with the comparative of the 2023 filing. Every insurance
  line of 2022 comes from that filing only. Today the engine merges the filings, and a tag of the old standard that the
  2023 filing no longer gives, such as `LiabilitiesArisingFromInsuranceContracts`, would stay in the same year.
- **IFRS 9** did not have to be restated. Línea Directa's 2022 has no expected-loss provision (2023 report, p. 29). Its
  investment result of 2022 is marked.
- **2022 on both bases** is shown once, as evidence of the size of the break. Years before 2022 appear only in their own
  table, «norma antigua». No growth, mean or chart line crosses the two. The engine refuses with
  `accounting_break_ifrs17`.
- **2027 breaks two series.** IFRS 18 changes the presentation of the income statement. The review of Solvency II,
  Directive (EU) 2025/2 and Delegated Regulation (EU) 2026/269, applies from 30 January 2027 and changes, among others,
  the risk margin. Solvency ratios before and after are not put in one growth figure.
- **United States.** LDTI (ASU 2018-12) applies to large SEC filers for years beginning after 15 December 2022. It is for
  the later US phase; nothing is built.

## G. Solvency II: what enters and how it is read

**The solvency report (SFCR) is a PDF the analyst reads, not a file the engine parses.** It is stored with
`valor pdf-fetch`, cited by page, and its figures enter as printed measures. Group and individual reports are different
documents and `--perimeter` says which. It has two uses: the four solvency measures, and the questions below.

**The S.19.01 triangles do not give a figure.** They exist only in individual reports: Implementing Regulation (EU)
2023/895 asks for them in Article 3 (individual) and not in Article 4 (group). They are gross and undiscounted, a mistake
in one cell changes the answer (Línea Directa's has one, p. 77), and here they gave the opposite sign to the audited
accounts. The analyst may use them to ask a question. The figure is the change related to past service in the movement of
the liability, which IFRS 17 §103 obliges to show, because it is the one that went through the profit of the year. When
the claims table or the template points the other way, the note says so, and the judgement on reserves can hardly be other
than `no_lo_se`.

**How the ratio is read**, in the reference file:

1. Own funds by tier. Article 82 of Delegated Regulation (EU) 2015/35 caps Tier 3 below 15 % of the requirement.
   Línea Directa is all Tier 1; Mapfre has 84 % in Tier 1.
2. The ratio without transitional measures and adjustments (template S.22.01). Mapfre: 205.3 % and 203.8 %.
3. Standard formula, own parameters, partial or full internal model.
4. The company's own target range and what it says of a fall in markets, taken as told by the company.
5. Dividends already deducted, and what cannot move: Mapfre leaves out 384.7 M€ of minorities' own funds (p. 100).
6. **Own funds are not equity.** They take out intangibles and acquisition costs and revalue the liabilities. Línea
   Directa's bridge starts at the individual equity in Spanish accounts, 357.6 M€, and not at the group's 404.5 M€.

**Not valid**: ranking companies by their ratio; comparing a group with a subsidiary; comparing sensitivities. EIOPA
itself says that this information "is not comparable across different undertakings/groups" (2017 statement).

**Dividend capacity** is a judgement in the note, not a figure of the engine: own funds over the company's own target,
dividends deducted, and what the parent receives from its subsidiaries where the parent's accounts say it.

## H. Skill

- **`SKILL.md`**: the description and step 1 stop refusing the companies of row 1 of the scope; step 2 confirms the
  kind; step 3 lists the figures to record, in order.
- **`references/insurer.md`**: where each figure is in a report, the traps of this document, how to read the combined
  ratio, the reserves and the solvency ratio, and which comparisons are not valid.
- **`templates/note-insurer.md`**, four pieces with their markers: «Asegurar: qué gana y qué cobra», «Los siniestros de
  otros años», «El dinero de los asegurados y dónde está invertido» (portfolio, unrealised gains, reinsurers and their
  rating), and «Solvencia y lo que puede llegar al accionista». Catastrophes and what reinsurance covers go in the
  second or the risks section, quoted. One judgement: `[juicio:
  seguros.reservas=<<prudentes|justas|insuficientes|no_lo_se>>; fuentes: …]`.
- **Auditors**, three contrary theses to choose from: the profit comes from past years' reserves or from less prudence;
  growth is bought with low prices that will show in later claims; the capital is weaker than its ratio, or cannot reach
  the shareholder.
- **Questions the interrogation must ask**: does the definition match the ratio; is the good year the cycle; did the
  confidence level change; what is the ratio without adjustments; what would one more point of combined ratio cost
  (Línea Directa says 10.5 M€ before tax, p. 61).
- **`check-note`** gains three rules for this kind: a combined ratio or a solvency ratio without its qualifiers in the
  same paragraph fails; a growth figure across 2022/2023 on two bases fails; the words «flujo de caja libre», «EV» and
  «ROCE» fail outside a sentence that says why they do not apply.

## Acceptance

Line by line against these figures, worked by hand from the reports. Tolerance: 0.5 % of the figure, or 0.1 points.

**Línea Directa**, thousand euros (2025 report pp. 15–18, 61, 85–86, 131; 2023 report pp. 18–20, 59, 100–102, 151):

| | 2025 | 2024 | 2023 | 2022 (IFRS 17) |
|---|---|---|---|---|
| Insurance revenue | 1,076,705 | 991,329 | 960,266 | 925,444 |
| Service expenses | 985,120 | 934,704 | 995,577 | 878,910 |
| Reinsurance result | −14,163 | −5,399 | −2,914 | −9,404 |
| Underwriting result | 77,422 | 51,226 | −38,225 | 37,130 |
| Underwriting margin | 7.19 % | 5.17 % | −3.98 % | 4.01 % |
| Combined ratio, by our formula (net) | 92.62 % | 94.70 % | 104.08 % | 95.87 % |
| Combined ratio, printed | 92.6 % | 94.7 % | 104.1 % | 95.9 % |
| Float | 824,371 | 733,369 | 683,372 | 588,326 |
| Insurance finance result, net | −4,998 | −8,683 | −4,646 | 425 |
| Float cost | −9.30 % | −6.01 % | +6.74 % | −6.56 % |
| Past claims: estimate (+ raises the result) | 18,750 | −2,124 | −30,634 | 3,866 |
| Past claims: risk adjustment | 16,605 | −88 | −6,977 | −166 |
| Estimate, points of revenue | +1.74 | −0.21 | −3.19 | +0.42 |
| Estimate, over the opening liability | +4.6 % | −0.6 % | −10.7 % | +1.5 % |
| Profit | 85,710 | 64,217 | −4,390 | 63,126 |
| Equity | 404,455 | 358,317 | 313,035 | 300,331 |
| ROE | 22.5 % | 19.1 % | −1.4 % | none |
| Solvency ratio (individual) | 183 % | 185 % | 180 % | 188 % |

Margin 2022–2025: 3.23 %. The opening float of 2022 (555,866) is from the 2023 report, pp. 100–102. Over the four years
the estimate of past claims took 10.1 M€ from the result: the release of 2025 does not make up for 2023. Investment
yield 2025: 41,785 / mean of 1,224,273 and 1,092,749 = 3.61 %. Payout 2025: 46,105 / 85,710 = 53.8 %. Book per share
2025: 0.372 €; tangible, 0.322 €.

**Tryg**, 2025, as a test of the formulas with hand-made facts: underwriting result 7,945 without subtracting reinsurance
twice; margin 19.14 %; printed 80.3 % reproduced (80.31 %) only with the recorded base of 40,356; float 44,959; float cost
−17.1 %; ROE 14.1 % without the 1,655 of hybrid capital; the prudence sentence appears.

**Refusals**: Mapfre 2025 stops at the PAA rule (48 %). Coface 2025 is `insurer_with_bank`. Merlin, Insur, Pluxee, Inditex
and the other frozen companies do not change by one byte.

**Trap tests**, one for each: the 2,752 tag; the service result after reinsurance; the label of p. 18; a ratio over 100 %;
the EPS of 0.08; the 2022 with two standards; a solvency date that is not the year end; a float under zero; a loss year.

## Phases

Each can be merged alone.

1. **Non-life under the PAA, the whole of this document.** Two merges: *1a* engine, with `insurer` answering
   `kind_not_ready` outside the tests; *1b* skill, template and auditors, which opens it. After 1b, Línea Directa has a
   note.
2. **Claims table of IFRS 17 §130**: first estimate against the latest, by accident year. Línea Directa's first
   estimates for 2021 to 2024 have come down between 6 % and 10 % (p. 89). It needs a table to be recorded and not a
   figure, and first an explanation of why it disagrees with the movement of the liability (lesson 6). Phase 1 lets the
   note quote it.
3. **Composites and life**: CSM and its movement, new business value, guarantees, lapses, results by segment. Mapfre.
4. **Reinsurers**, with catastrophes and the effect of discounting.
5. **United States**: needs real filings captured first; there is no insurer in `tests/golden`.

## Risks

- **Many figures by hand**: up to 22 a year, fewer when tags are good, and more than one year. The order in the skill
  puts first those that open the report. The first page needs two years; the rest of the series can stay as gaps.
- **One accepted company verified with tags.** Before 1a is merged, a second one is captured. Alm. Brand (Denmark) and
  Gjensidige (Norway) are in the public index; their downloads failed here.
- **Four years are not a cycle.** The page says it. The old-standard table helps, without joining it.
- **A definition recorded wrongly** gives a right figure with a wrong meaning. The three formulas catch part of it.
- **Work on banks**: a branch `feat/banks` exists. Both kinds touch `scope.py`, the maximum of a percentage and the
  groups of the auditors. Whichever is merged second adapts.

## Decisions the owner may want otherwise

| # | Decision | Recommendation and reason |
|---|---|---|
| D1 | Start without Mapfre and the other composites | **Yes.** Half of Mapfre's liabilities need measures that phase 1 does not have; its margin alone would mix life and non-life |
| D2 | The engine's own underwriting margin above the company's combined ratio | **Yes.** It has one definition for all; the printed one is shown below with its own |
| D3 | Reserve changes split into estimate and prudence | **Yes**, even at two more figures by hand: without it, Tryg's release misleads |
| D4 | Interest on the liabilities inside the float cost | **Yes.** It is less kind to the company, and does not credit the discount as a gain |
| D5 | The solvency report as a PDF that is read, and S.19.01 out of the figures | **Yes.** They do not exist for groups, and in the one case worked they contradicted the audited accounts |
| D6 | Ten per cent as the most that may be outside the PAA | **Yes**, as a judgement, not from evidence: the two accepted companies are at 0 % |
| D7 | United Kingdom out | **Yes, for now.** No British report could be read |

## Verified and not

**Verified**: the tags of Línea Directa 2022, 2023 and 2025, Mapfre 2025 and Coface 2025; Línea Directa's combined ratio in
four years; the 2025 and 2024 figures of Tryg; the articles of Solvency II and paragraphs of IFRS 17 cited here, in their
Spanish official text.

**Not verified**: Tryg's tags; any US insurer, UK insurer or reinsurer; Occident, whose site blocks automated reading (it
left the stock exchange in January 2026); Allianz, whose filings are not in the index; Mapfre's full annual accounts, whose
PDF was not found; why Línea Directa's three sources on past claims disagree. The rule that old tags stay in 2022 is
read from the code, not run.
