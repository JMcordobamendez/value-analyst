# Real estate: property owners and mixed property companies

Second version, 2026-12-22, after an independent review and after reading Grupo Insur. The first version
(commit 95935b6 and its tree) designed four kinds of filer at once; this one designs what **Merlin** (an owner) and
**Grupo Insur** (a developer that also owns rented property) need, and leaves the rest as later phases that say what is
already known. Josemi left the choices J1 to J10 to us: they are decided here and listed at the end.

## Why

**Merlin is refused** by `esef/scope.py::financial_kind`: its investment property is 84 % of its assets.

**Grupo Insur is accepted or refused depending on the year, and comes out wrong when accepted.** Its accounts
were run offline through the engine of this branch (`read_report`, `normalise`, `derive`, `blocks`):

| Insur, thousand EUR | Engine today | Printed |
|---|---|---|
| Scope, FY2020 to FY2024 | accepted as an ordinary company (38 % of assets are investment property in FY2024, at cost) | |
| Scope, FY2025 | refused, `real_estate` (59 %, now at fair value) | |
| Financial debt FY2024 | **61,059**, with a J and no gap | **255,305** |
| Net debt FY2024 | **5,669** | 199,915 from those two lines; the company's own definition, 185,846 |
| Financial debt FY2025 | a gap | 235,110 |

Lifting the refusal alone would publish those figures.

## Taken as given

The debt defect of ordinary companies is fixed first, alone, on another branch: a closed list of debt and interest
signs read from the raw facts, and a gap instead of a partial figure when the long-term debt is untagged and there
is a sign of it; no new lines, no sums. **That guard does not catch Insur.** Its trigger is an untagged `lt_debt`, and Insur
does tag `LongtermBorrowings` and `CurrentPortionOfLongtermBorrowings`, with only part of the debt in them; the rest is
in `Borrowings` (141,535), `NotesAndDebenturesIssued` (42,402) and `OtherNoncurrentLiabilities` (10,309). The five add
up to 255,305 exactly, but no rule could know that from the names. Section C is how these companies get their debt.

## What Merlin and Insur teach

Every rule below exists because of one of these. Figures in thousand EUR; «p.» is the page of the PDF in «Sources».

1. **A tag may carry the wrong sign.** Merlin tags `GainsLossesOnFairValueAdjustmentInvestmentProperty` as -493,846 in
   2025, a gain, and +1,067 in 2024, a loss (results report p. 25 prints both the right way round). Subtracting the
   tag would give an operating result of 1,387,164 instead of 399,472. The cash-flow twin does not settle it: it has
   the sign of the gain at Merlin and the opposite at Insur.
2. **A tag may carry the wrong thing.** Insur puts the 2025 revaluation (14,322) under
   `GainsLossesOnDisposalsOfInvestmentProperties`, where its earlier reports put real disposals.
3. **The result of joint ventures may be inside EBIT** (Insur: 8,003 of 56,167, p. 13) or outside it (Merlin: 28,036).
   Nothing in the tags says which.
4. **Dividends may be in two concepts.** Merlin: `DividendsPaidClassifiedAsFinancingActivities` 123,316, and 113,065 of
   returned share premium in `PaymentsOfOtherEquityInstruments`. A payout from the first is half of the truth.
5. **«Total debt» may not be the debt.** Merlin prints «Total debt 5,159,695» with 186,619 of legal deposits in it, over
   «Financial debt 4,967,543» (results report p. 29).
6. **A year may be half restated.** Insur moved to fair value on 28 March 2025. The FY2025 report carries
   restated balances for the end of 2023 and 2024; the FY2024 report has them at cost. Today the engine shows, for 2024, equity
   of 252,356 (restated) beside assets of 507,793 (at cost).
7. **A complete file may look empty.** In the FY2025 file all liabilities, the equity of the parent and the comparatives
   are under `RetrospectiveApplicationAndRetrospectiveRestatementAxis`, and `esef/report.py` reads no dimensional fact. The
   member used means «increase (decrease) due to changes in accounting policy», but the figures are whole balances.
   **Reading them without section C makes things worse**: tried here, FY2025 net debt goes from a gap to a net cash of
   25,023, against 151,315 of net debt.
8. **Dividing the group's result by one business's assets means nothing** in a mixed company. Insur's EBIT over its
   investment property is 15 %; its recurring result over its inventories, 39 %. Neither is a return.

## A. One skill, extended [J1]

`value-analyst` keeps its workflow, rules, contract, thirteen sections and template version 2. The engine says the kind; the
skill then reads `references/property-owner.md`, `references/homebuilder.md` or both, and
`references/printed-measures.md`. «No price target, no verdict» stays whole: the engine never values a portfolio at a
yield of its choice **[J2]**, computes no NOI and no profit at a mid-cycle margin **[J5]**.

## B. The kind of company

1. `company.detail.kind` is `{kind, also, candidate, evidence, set_by_hand}`. `kind` is `general`, `property_owner` or
   `developer`; `also` is the second business or null. A company stored without the key is `general`.
2. ESEF rules, on the latest annual balance, over total assets. *Owned* is `InvestmentProperty`; *development* is
   `Inventories` or `InventoriesTotal` plus `InvestmentAccountedForUsingEquityMethod` (Insur builds most of its homes in
   joint ventures, so its inventories alone, 7.9 %, would hide the business):

   | Case | Result |
   |---|---|
   | bank or insurer | refused, as today |
   | owned >= 0.50 | `property_owner` |
   | that, and development >= 0.10 | `property_owner` with `candidate: {"also": "developer"}` |
   | owned >= 0.10 and owned + development >= 0.50 | `general` with `candidate: {"kind": "property_owner", "also": "developer"}` |
   | otherwise | `general`, as today |

   Merlin: owned 84.0 %, development 4.1 %: an owner, no candidate. Insur FY2025: 58.8 % and 12.3 %: an owner with a
   candidate. Insur FY2024 as first published, at cost: 38.3 % and 28.1 %: a candidate instead of silence.
3. `valor fetch <company> --kind <kind> [--also <kind>|none] --kind-reason "<text>"` answers a candidate or corrects the engine;
   `--kind auto` goes back. It is a judgement: J on the identity table, one mandatory question, kept by later fetches **[J3]**. It
   never lifts a bank or an insurer. While a candidate is unanswered, `report-tables` stops with `kind_undecided`.
4. In this phase `developer` is accepted only with `--also property_owner`; alone it answers `kind_not_ready` and the
   company stays as it is today.
5. **Merlin** is a `property_owner` by rule. **Insur** is fetched with `--kind developer --also property_owner`, as Josemi
   asked. The rule alone says owner, in both accounting bases, and the note has to say so: by assets it is an owner (58.8 %);
   by revenue, 47.7 % is homes, premises and land, 38.5 % is building for its own joint ventures at almost no margin,
   9.3 % is rent and 4.5 % fees (p. 13 and note 20). The order of `kind` and `also` changes names and the order of
   the prose, **not one figure**: a mixed company has a first page of its own (section E).
6. The engine keeps by year, in `company.detail.real_estate`, the raw figures the rules and signs need: `investment_property`,
   the non-zero tags of a closed list (revaluation, disposal of property, bargain purchase, other distributions). They are
   not chart lines: Inditex tags `InvestmentProperty`, and a new line would put a row in its report.

## C. Figures recorded from the page

1. `valor printed-measure <company> --measure <id> --fiscal-year <Y> --value <N> --scale <...>
   --pdf <path> --page <N> --quote "<text>" [...] --reason "<text>" [--definition "<text>" --definition-page <N>]`, and
   `valor printed-measure <company> remove <id>`. Rules of `valor own-cash`: a text layer, one to three literal passages of
   three words or more, every figure whole in one of them, one active entry per company, measure and year, status
   `pdf_checked_partial` with a J.
2. **A figure may have parts**: `--part "<N>@<page>"`, two to eight, in place of `--value` and `--page`, all in the same
   document and each printed in a passage of its page; the engine adds them and keeps them. A calendar of maturities is
   printed by year, so without this `debt_due_3y` could hardly ever be recorded, and the parts may be on different pages
   (Insur: 94,172 on p. 91; 16,958 and 11,947 on p. 95). The review's objection to sums (overlapping tags) does not
   reach here: a reader picks the rows and an auditor is asked whether any is counted twice.
3. **Units are fixed by the catalogue, not by whoever records.** Money is stored in units of the company's reporting currency, and a
   figure in another currency is refused; percentages are typed as printed (2.69) and stored as fractions (0.0269); there is
   no measure per share, so no pence. Comparisons between a printed and a computed ratio are fraction to fraction.
4. The three *items of the operating result* take `--effect raises|lowers|absent`. `absent` needs a passage too (the
   line that shows the joint ventures below the operating result, for instance). The engine takes the sign from
   `--effect` and never from the tag.
5. **Closed catalogue of 18 measures**, `data/printed_measures.toml` (id, label, unit, group, D, reader). Each is read by a
   metric or a row of section E; a test closes the list. D: the definition is compulsory, a literal passage too.

   | Group | Measures |
   |---|---|
   | debt | `total_debt`, `debt_due_3y`, `average_debt_cost` D, `ltv` D, `jv_net_debt_share` D, `land_creditors` |
   | result | `fair_value_change`*, `jv_result_in_operating_result`*, `one_off_gains`* (property sold, bargain purchase), `epra_earnings`, `shareholder_distributions`, `rent_result` D, `development_result` D, `development_margin` D |
   | value | `nav` D (total, not per share), `occupancy` D, `development_inventory` D, `order_book` D |

   \* with `--effect`. Anything else the company prints is a quotation in the prose.
6. **`total_debt` is the only debt of these kinds.** `blocks.financial_debt`, and so net debt, EV and cover, read the recorded
   figure and ignore `st_debt` and `lt_debt` even when tagged; with none recorded, the gap `total_debt_not_recorded`. Graham's
   long-term debt and the net debt of an interim balance (`latest.py`) are gaps too. An override is not the way: it
   replaces a line, it cannot add one, and it would leave the partial figure in place of the rest.
7. Cross-checks, shown and never blocking except the last: `total_debt` below the tagged debt lines;
   `fair_value_change` against the raw tag (`tag_sign_differs`, `tag_amount_differs`); `rent_result + development_result`
   against EBIT. A year that is not stored, or a D measure without its definition, is refused.
8. **When the same report prints two values** the entry keeps the chosen one and `--reason` says the other and its page. It
   happens: Insur prints a portfolio value of 429,940 (p. 117) and 436,280 (pp. 140, 176).
9. Schema V8, one table. The page and quotation checks of `owncash.py` move to a module that both share.

## D. Metrics, block `real_estate`

`X̄` is the mean of opening and closing. A gap in any term is a gap: **no term is assumed zero in this block.**

| Id | Formula | Kinds |
|---|---|---|
| `recurring_operating_result` | `ebit + da_total - fair_value_change - jv_result_in_operating_result - one_off_gains`, the three recorded or `absent` | all |
| `net_debt_operating_result` | `net_debt / recurring_operating_result` | all |
| `interest_cover_property` | `recurring_operating_result / interest_expense_debt` (finance costs; says if part is capitalised) | all |
| `debt_cost` | `interest_expense_debt / mean total_debt`, only when `average_debt_cost` is not printed | all |
| `debt_due_3y_share` | `debt_due_3y / total_debt` | all |
| `fair_value_share` | `fair_value_change / pretax_profit` | all |
| `price_nav` | market value / `nav` | all |
| `distributions` | `shareholder_distributions`, else `dividends_paid` when no other distribution is tagged | all |
| `payout_epra` | `distributions / epra_earnings` | all |
| `operating_yield` | `recurring_operating_result / (adjusted_ev - associates_investments)` | owner |
| `result_on_property` | `recurring_operating_result / mean investment_property` | owner |
| `rent_yield` | `rent_result / mean investment_property` | mixed |
| `development_return` | `development_result / mean development_inventory` | mixed |
| `net_debt_land_creditors_equity` | `(net_debt + land_creditors) / total_equity` | mixed |

1. `recurring_operating_result` is after overheads, so `operating_yield` is **not** a cap rate nor an EPRA net initial yield, and
   its label says so.
2. **No FFO of the engine's own.** Subtracting a gross revaluation from a profit that is already net of deferred tax and
   minorities is wrong outside a tax-exempt vehicle (the review's case: 100 of recurring profit comes out as 0), and Insur
   has both. `epra_earnings` is used when printed (Merlin); Insur prints no EPRA figure and no FFO, so that row is
   «no lo sé» and the note says why.
3. In a mixed company, a ratio of one business uses only figures the company prints for that business, with one perimeter:
   Insur's segments are proportional, so `development_inventory` has to be the proportional one. `operating_yield` and
   `result_on_property` are not meaningful there, with the reason `mixed_company`. Ratios of the whole group (debt, cover, NAV) stand.
4. **Fair value or cost.** A `fair_value_change` recorded for a year is the proof of fair value. `result_on_property` and
   `rent_yield` need it in that year; otherwise the gap is `valuation_basis_not_shown`. Owners at cost are a later phase.
5. **Not shown for these kinds** (a rule, not a gap): FCF normalizado and its yields, maintenance capex, ROCE, ROIC, EV/EBIT.
   PER stays with the sentence of `fair_value_share`. Graham's seven criteria stay as they are **[J6]**.

### The restated balance

`esef/report.py` reads the facts of the restatement axis as plain ones, for one balance date, only when the arithmetic proves
they are whole balances: under that single member, current plus non-current liabilities plus equity equal total
assets, and every concept also reported plain agrees within one unit of the last figure printed. The plain fact wins. Insur
passes on its three dates (631,705; 633,226; 603,384); 135 facts are recovered. A member that holds real adjustments fails
the sum and stays unread, as today. The event `restated_basis` enters the basis register: means and growth that cross
from a balance as published to a restated one (2022 to 2023 for Insur) or from 2023 to 2024 in the income
statement are gaps. It ships **after** C6, never before (lesson 7).

## E. The report

1. First page, same table `summary_figures`. A figure the company did not print is a dash with its reason.

   | | Owner | Mixed |
   |---|---|---|
   | 1 | Precio / valor neto de los activos, según la empresa | the same |
   | 2 | Deuda neta / valor de los inmuebles, según la empresa | the same |
   | 3 | Deuda neta / resultado operativo recurrente | the same |
   | 4 | Cobertura de intereses | the same |
   | 5 | Deuda que vence en tres años | the same |
   | 6 | Coste medio de la deuda | the same |
   | 7 | Rentabilidad operativa sobre VE (tras gastos generales) | Rentabilidad de los inmuebles alquilados |
   | 8 | Resultado operativo / inmuebles | Resultado de promoción / existencias de promoción |
   | 9 | Repartido / EPRA Earnings | Margen de promoción, según la empresa |
   | 10 | Ocupación, con su base | Deuda de los negocios conjuntos, parte de la empresa |

   Ocupación, cartera de pedidos and suelo aplazado of a mixed company are in its section 4 table.
2. Fixed sentences, only when true: «De {pretax} de beneficio antes de impuestos, {fv} son cambios de valor de los inmuebles: no han
   entrado en caja»; «{jv} del resultado de explotación son de negocios conjuntos»; «La empresa es promotora y
   patrimonialista: los inmuebles en alquiler son el {share} de su activo»; «Los balances de {years} están
   reexpresados; los anteriores, como se publicaron».
3. Tables `metrics_real_estate` and `printed_measures` (measure, year, value and parts, definition, page). Nothing of this appears
   for a `general` company.
4. `valor compare` answers `kind_not_comparable` when either company is of these kinds.

## F. The note and the auditors

1. Judgement keys (favorable, desfavorable, mixta, no_lo_se), compulsory only when the run says the kind: owner,
   `inmuebles.valoracion`, `inmuebles.deuda`, `inmuebles.reparto`; developer, `promotora.ciclo`, `promotora.suelo`,
   `promotora.caja`; mixed, the six.
2. Mandatory questions: `company_kind` when set by hand, and `printed_measures` by group, three at most **[J9]**: is the page of
   this company, consolidated and of this year; does it print this figure; is the definition the one that applies; are the
   parts all of it and none counted twice; is there another value elsewhere in the report. A measure that falls is
   removed on its own, without a fetch.
3. The questions of the note and the contrary theses are in the drafts, `docs/superpowers/drafts/real-estate/`.

## Grupo Insur under this design

Inmobiliaria del Sur, S.A.; consolidated accounts 2025 and 2024, auditor KPMG. Thousand EUR.

**Files.** Its site has the ESEF packages of 2020 and 2022 to 2025, and the register holds all six years with their JSON. The 2025
JSON has the same 447 numeric facts as the package. **No PDF import and no import of a local package are needed**: only
the reading rule of section D. The PDFs are the source of the recorded measures. The file `CCAA2025.pdf` is the parent alone.

**What comes out** (records are figures of the page; results are arithmetic made here, not by code that exists):

| | 2025 | 2024 restated | From |
|---|---|---|---|
| EBIT (tagged) | 56,167 | 38,351 | p. 13 |
| `fair_value_change` | 14,322 raises | 8,587 raises | p. 13 |
| `jv_result_in_operating_result` | 8,003 raises | 3,167 raises | p. 13 |
| `one_off_gains` | 96 raises | 406 lowers | p. 13 |
| **`recurring_operating_result`** | **34,058** | **27,406** | D |
| `total_debt` | 235,110 | 255,305 | note 18, pp. 91-95 |
| net debt | 151,315 | 199,915 | less cash 83,795 / 55,390 |
| `net_debt_operating_result` | 4.4 | 7.3 | |
| `interest_cover_property` | 2.6 | 1.7 | finance costs 13,136 / 15,966 |
| `debt_cost` | 5.4 % | gap (no 2023 record) | no average cost printed |
| `debt_due_3y` | 123,077, 52 % | | 94,172 (p. 91) + 16,958 + 11,947 (p. 95) |
| `ltv`, own | 31.5 % | 40.3 % | on 436,280 / 460,703 |
| `fair_value_share` | 28.7 % | 27.1 % | |
| `nav`, attributable | 425,399 | 421,206 | p. 141, 158 |
| `rent_yield` | 4.5 % | | 15,651 (p. 161) / mean of 371,170 and 320,000 |
| `development_return` | 19.8 % | | 38,648 (p. 160) / mean of 160,842 and 229,101 (p. 165) |
| `development_margin`, net | 19.7 % | | p. 160 |
| `epra_earnings`, FFO | «no lo sé» | «no lo sé» | not printed |

- **The company's net debt is lower than ours.** It prints 137,347 because it also subtracts 12,419 held in escrow for a
  bond and 1,549 of deposits. The note gives both and says why.
- **What the joint ventures hide.** Nineteen companies at 35 to 75 %, managed whole by the group and none consolidated. On the
  balance, 27,970. Behind it: loans and receivables that take the exposure to 47,730 (p. 77), **more than the stake itself**; at
  its share, 20,020 of net debt and 146,486 of assets at market value; 386 of the 670 homes delivered and 273,116 of an
  order book of 313,236 (at 100 %). Revenue is 208,276 in the accounts and 238,605 in proportional terms. The first page has
  row 10 for this, and no engine figure mixes both perimeters.
- **The rented property** is 371,170 at fair value (CBRE and RICS). At cost it was 194,567 at the end of 2024 and restated,
  320,000. Of the rise of 2025, 38,683 is an unfinished office building **moved from inventories** on 30 December, and only
  14,322 is revaluation. So inventories fell from 123,568 to 49,721 partly without a sale, and `rent_yield` has in its base
  a building with no tenant (without it at the close, 4.8 %).
- **Recourse.** No note splits the debt into recourse and non-recourse. What is printed: 116,568 of mortgages on property,
  20,058 on developments, 911 on land; the bond guaranteed by the parent; covenants on the syndicated loan and the bond only. It
  is prose with citations, and «no lo sé» for the split.
- **Land with deferred payment** is small: 828. Purchase options of 23,785 are off the balance, with 2,747 paid.
- **Customer deposits**: 4,579, of which 3,872 is held in restricted cash. A sentence of the note, not a measure.
- **Short debt that is not short.** 19,980 of current liabilities falls due in the long term (loans tied to inventories);
  the maturity table, not the current liabilities, is the source of `debt_due_3y`.
- **What stays a gap**: gross margin and inventory turn (accounts by nature, no cost of sales); every ratio on property before 2024;
  anything of EPRA.

**What did not survive the reading** of the first version: ratios of each business on consolidated lines; the threshold of a second
business on inventories alone; `fair_value_gains`, `property_disposal_gains` and `bargain_purchase_gain` as chart lines with an assumed zero; the
detection of the cost model by an untagged revaluation; the engine's FFO; debt built from tagged components.

## Acceptance of phase 1

Tolerance 0.5 % unless said. A figure the frozen files contradict is reported, never adjusted.

1. **Merlin FY2025**, thousand EUR: `property_owner`, no candidate. With `total_debt` 4,967,543 (results report p. 29,
   «Financial debt», not «Total debt»): net debt 3,752,598; the four tagged concepts add 4,972,361, within the tolerance.
   Recurring operating result 399,472 against the «Accounting EBITDA» of 399,395 (p. 25), with `tag_sign_differs` on the
   revaluation. Net debt over it, 9.4; cover 2.8; `result_on_property` 3.5 %; `fair_value_share` 60.7 %; `average_debt_cost`
   2.69 %; `ltv` 28.9 %; `nav` 8,660 million (p. 31); distributions 236 million (p. 31), 79 % of an EPRA Earnings of 297.2.
   With `shareholder_distributions` missing, a gap and not 123,316. Operating cash flow 415,600, no longer a gap.
2. **Insur FY2025**: the table above, each figure; candidate before `--kind`, `kind_undecided` from `report-tables` until it is
   answered; swapping `kind` and `also` moves no figure.
3. Insur FY2020 to FY2024 with no `total_debt`: the gap `total_debt_not_recorded` each year; 61,059 appears nowhere.
4. Insur's 2023, 2024 and 2025 balances add up; the means across 2022 and 2023 are gaps with `restated_basis`. A synthetic
   report whose member holds real adjustments is not read.
5. An item of the result neither recorded nor `absent` makes the recurring result a gap that names it.
6. The whole reports of the frozen general companies are identical byte for byte to a baseline **captured before the first
   task**, except version stamps and the three corrections of «Defects found on the way».
7. A bank and an insurer are refused with and without `--kind`; `--kind developer` alone is `kind_not_ready`.
8. No first page of these kinds shows a FCF yield, ROCE or an FFO of the engine's.
9. One paid note of Merlin and one of Insur pass `check-delivery` and are read whole by Josemi **[J10]**.

## Defects found on the way, in companies already in scope

Seen in the frozen files; small, and independent of the rest. They change three general companies, so each is listed in the baseline.

- `associates_investments` maps `InvestmentsAccountedForUsingEquityMethod`. The taxonomy has it in the **singular**
  (`InvestmentAccountedForUsingEquityMethod`): the candidate can never match. Diageo (5,334 million in FY2026) and Pluxee
  (6 million) have a gap today.
- `inventories` does not map `InventoriesTotal`: Inditex tags only that one (3,321 million in FY2025).
- `cfo`, `cfi` and `cff` do not map the `...ContinuingOperations` concepts, the only ones Merlin tags. As later candidates with a
  J they do not touch Unilever, which tags the total too.

## What was cut, and why it can be

| Piece of the first version | Merlin or Insur need it? | Now |
|---|---|---|
| Catalogue of about 40 measures | 18 of them | 18; the rest, prose |
| `development_property`, `property_disposals`, `customer_deposits` | no | cut |
| The other new chart lines and the `kinds` filter | no: recorded figures replace them, and are right where the tags are not | later, for US filers |
| Debt lines and sums | no: one recorded figure | cut |
| `valor compare` for these kinds | no | later |
| Both blocks for a mixed company | **yes, Insur is one**: the review's «only FRP» does not hold | kept, as one block with segment figures |
| Mortgage REIT by concepts | no | later: `kind_undecided` for a 6798 that owns no property |
| Engine FFO and its bridge | no, and wrong under IFRS | later, US only |
| Import of a package from the company's site | no: the register has the six years of both | cut |

## Later phases

Each needs its own review before a plan. What is known is kept so that nobody researches it twice.

- **Phase 2, US owners** (Realty Income, Agree, Kite; FRP as mixed). SIC rules (6798; 6500, 6510, 6512, 6513, 6519, 6552);
  depreciated cost, so FFO on tagged lines makes sense; preferred equity; maturities are tagged
  (`LongTermDebtMaturitiesRepaymentsOfPrincipal...`); `cash_after_improvements` is a gap without a tagged capex. The
  concept table of the first version is the start. An owner at cost with no NAV shows a dash **[J7]**.
- **Phase 3, pure developers** (KB Home and Tri Pointe as US test cases; Persimmon and Neinor in Europe). Interest capitalised into
  cost of sales; no assumed zero; `dps` and treasury shares are note-only under IFRS, so per-share compounding uses total dividends; more than the
  twelve years `fetch` brings by default, or the last bust is missing; mortgage arm inside the debt, with its size said **[J8]**; Neinor's
  93.7 million bargain purchase is in an extension, and `one_off_gains` already serves it.
- **Phase 4, comparison** between companies of one kind and one valuation basis.

## The traps, with a case each

- **A SOCIMI has two sets of accounts**, and so has Insur: the parent's, in Spanish GAAP, hold a third of Merlin's property (4,523.3 of
  11,983.7 million).
- **FFO is not one number.** Merlin's own is 326.7 million and its EPRA Earnings 297.2; it adds back its incentive plan
  (13.6 million). Nareit: FFO is not a measure of cash.
- **LTV has several.** Merlin, 28.9 % with transfer costs; 32.3 % by EPRA. Insur, 31.5 % alone and 27.0 % with its joint ventures.
- **Growth that the share count ate.** Realty Income 2025: AFFO +7.3 %, per share +2.1 %.
- **No interest expense is not no debt.** D.R. Horton 2025: no such line, 241.7 million USD incurred, 5,965.5 million of notes.
- **Land creditors are debt.** Persimmon 2025: 117.0 million GBP of cash and 623.4 million owed for land.

## Out of scope

Mortgage REITs, agencies, funds, hotel and care operators; a NAV or yield of the engine's own; proportional
consolidation by the engine; land banks by site.

## Choices, decided

| | Decision |
|---|---|
| J1 | extend `value-analyst` |
| J2 | no portfolio value at a yield of the engine's |
| J3 | the session answers a candidate, contested by the auditors |
| J4 | debt of ordinary companies first and alone, on another branch |
| J5 | no mid-cycle profit |
| J6 | Graham's seven criteria, gaps said |
| J7 | owner at cost with no NAV: a dash with its reason (phase 2) |
| J8 | mortgage arm: say its size, subtract nothing (phase 3) |
| J9 | printed measures questioned by group, three at most |
| J10 | Merlin and Grupo Insur, the latter as a developer at Josemi's request; it replaces D.R. Horton |

## Verified, and not

Read in the documents: every figure above with a page. Run on this branch's code, offline: the «engine today» figures, the
scope of each year, the recovered 135 facts and Merlin's gaps. Arithmetic made here by hand: the derived rows. **Not verified**:
Insur's own 2021 package link; the pages of Merlin's debt due in three years (the chart of p. 30 has the amounts without a
reliable order in the text layer); any FY2020 to FY2024 file of Merlin; whether Insur's lender documents hold recourse terms
that the accounts do not print.

## Sources

- Merlin, results report FY2025 <https://ir.merlinproperties.com/wp-content/uploads/2026/07/Results-report-FY25.pdf>;
  tagged accounts 2025 <https://ir.merlinproperties.com/ccaa/2025-en/ixbrl-viewer.htm>; parent accounts 2025
  <https://ir.merlinproperties.com/wp-content/uploads/2026/02/CCAA-Merlin-Properties-2025-EN.pdf>
- Grupo Insur, consolidated accounts 2025
  <https://grupoinsur.com/storage/Accionistas/InformacionEconmicaFRA/CCAA2025Consolidadas.pdf> and 2024 (`CCAA_consolidadas_2024.pdf` in
  the same folder); ESEF packages <https://grupoinsur.com/accionistas-inversores/informe-auditoria>
- The register, LEI 959800WGUAJ7RBWZRY77 (Insur) and Merlin's: <https://filings.xbrl.org/>
- EPRA Best Practices Recommendations Guidelines, September 2024, v1.3
  <https://www.epra.com/application/files/9017/2777/0993/2024-08_-_EPRA_-_BPR_Guidelines_-_v1.3_BSAF.pdf>
- Nareit, FFO White Paper, 2018 restatement
  <https://www.reit.com/sites/default/files/2018-FFO-white-paper-(11-27-18).pdf>
- IFRS taxonomy 2024 <https://xbrl.ifrs.org/taxonomy/2024-03-27/full_ifrs/full_ifrs-cor_2024-03-27.xsd>
- Realty Income 10-K 2025
  <https://www.realtyincome.com/sites/realty-income/files/2026-02/q4-realty-income-12-31-25-10k.pdf>; D.R. Horton annual report 2025
  <https://investor.drhorton.com/~/media/Files/D/D-R-Horton-IR/documents/quarterly-reports/2025-dhi-annual-report.pdf>; Persimmon annual report
  2025 <https://www.persimmonhomes.com/corporate/media/t2ejxi3y/persimmon-plc-annual-report-2025.pdf>. Neinor, Agree, Kite, Tri Pointe and
  KB Home: links in the first version.
