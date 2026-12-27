# Real estate: property owners and mixed property companies

Third version, 2026-12-22, after two independent reviews and after reading Grupo Insur. The first version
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

Lifting the refusal alone would have published those figures; the debt guard of the next section now turns them into gaps, which
is safe and still says nothing of the debt.

## Taken as given

Two fixes of the engine run on their own branches and are merged before the first task of this plan:

- **The IFRS concept names**: equity-method investments, `InventoriesTotal`, and the cash flows of continuing operations as a
  judgement. Merlin's operating cash flow stops being a gap there, not here.
- **The debt guard**: a closed list of debt and interest signs read from the raw facts, and a gap in place of a partial
  figure, when the long-term debt is untagged or when a total such as `ifrs-full:Borrowings` is larger than the debt the lines read.

The second condition catches Insur (`Borrowings` 141,535 against 61,059 in FY2024), so an ordinary fetch no longer publishes a
false debt. It gives a gap, not the debt: that is in five concepts (`LongtermBorrowings`, `CurrentPortionOfLongtermBorrowings`,
`Borrowings`, `NotesAndDebenturesIssued` 42,402 and `OtherNoncurrentLiabilities` 10,309) that add up to 255,305 exactly, and no rule
could know that from the names. Section C is how these companies get their debt, and C6 says which of the two rules speaks first.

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
   **Reading them without section C makes things worse**: tried here, before the debt guard, FY2025 net debt goes from a gap to a net cash of
   25,023, against 151,315 of net debt.
8. **Dividing the group's result by one business's assets means nothing** in a mixed company. Insur's EBIT over its
   investment property is 15 %; its operating result over its inventories, 39 %. Neither is a return.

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
3. `valor fetch <company> --kind <kind> [--also <kind>|none] --kind-reason "<text>"` answers a candidate or corrects the engine
   (`--kind general` answers that a candidate is an ordinary company);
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
   document and each printed in a passage of its page; the engine adds them and keeps them. A part may carry its own scale,
   `"<N>@<page>:<scale>"`: Merlin prints its loans by year in thousands (p. 70) and its bonds in millions (p. 72). A calendar of maturities is
   printed by year, so without this `debt_due_3y` could hardly ever be recorded, and the parts may be on different pages
   (Insur: 94,172 on p. 91; 16,958 and 11,947 on p. 95). The review's objection to sums (overlapping tags) does not
   reach here: a reader picks the rows and an auditor is asked whether any is counted twice.
3. **Units are fixed by the catalogue, not by whoever records.** Money is stored in units of the company's reporting currency, and a
   figure in another currency is refused; percentages are typed as printed (2.69) and stored as fractions (0.0269); shares are
   whole shares; the one figure per share, `nav_per_share`, is accepted in euros only in this phase, so no pence. Comparisons between a printed and a computed ratio are fraction to fraction.
4. The three *items of the operating result*, and `development_one_off_sales`, take `--effect raises|lowers|absent`. `absent` needs a passage too (the
   line that shows the joint ventures below the operating result, for instance). The engine takes the sign from
   `--effect` and never from the tag.
5. **Closed catalogue of 21 measures**, `data/printed_measures.toml` (id, label, unit, group, D, reader). Each is read by a
   metric, a row or a fixed sentence of section E; a test closes the list. D: the definition is compulsory, a literal
   passage too.

   | Group | Measures |
   |---|---|
   | debt | `total_debt`, `company_net_debt` D, `debt_due_3y`, `average_debt_cost` D, `ltv` D, `jv_net_debt_share` D |
   | result | `fair_value_change`*, `jv_result_in_operating_result`*, `disposal_and_bargain_gains`* (property and other fixed assets sold, bargain purchase), `epra_earnings`, `shareholder_distributions`, `rent_result` D, `development_result` D, `development_one_off_sales`* D, `development_margin` D |
   | value | `nav` D (total), `nav_per_share` D, `diluted_shares` (weighted average of the year), `occupancy` D, `development_inventory` D, `order_book` D |

   \* with `--effect`. Anything else the company prints is a quotation in the prose.
   - **`nav` says what it is.** `--basis nta|nrv|ndv|assets_less_debt` and `--appraiser "<name>"` are compulsory for it and for
     `nav_per_share`, and row 1 prints both. `--holders parent|all` is compulsory for `nav`: the market value is the parent's, so the figure to record is the
     one attributable to the parent when the report prints it; with `all`, row 1 adds «incluye la parte de los socios minoritarios». Insur's «NAV» is the gross value of the assets less the net debt and nothing else: it takes off
     neither deferred tax nor the other liabilities, so it is not an EPRA figure and is higher than one would be.
   - **`debt_due_3y` may say what happened after the close**: `--later "<N>@<page>"` with its passage, and `--later-quote "<text>"
     --later-page <N> --later-until <year>` with the event, all compulsory with `--later`. The year is printed in the passage of the event and is
     after the fiscal year + 3: a bond moved from 2026 to 2028 is still due in the three years, and the sentence would be false. It does not
     change the figure; it is the data of the sentence of row 5.
   - **`debt_due_3y` larger than `total_debt` of the same year is refused** (`due_exceeds_total`), whichever of the two is recorded last. It does not catch one
     part with the wrong scale (800 in thousands gives Merlin 25.6 % and not 41.7 %): the table prints the parts, and the auditor is asked.
   - **`development_one_off_sales`** is what the sales of land and of whole premises put into `development_result`, same perimeter.
     Neither recorded nor `absent`, `development_return` is a gap.
6. **`total_debt` is the only debt of these kinds, and the rule of the kind goes first.** `blocks.financial_debt`, and so net debt, EV
   and cover, read the recorded figure and ignore `st_debt` and `lt_debt` even when tagged; with none recorded, the gap
   `total_debt_not_recorded`. Graham's long-term debt and the net debt of an interim balance (`latest.py`) are gaps too. The three
   places ask for the kind **before** the debt guard: the guard doubts the tagged lines, which are not used here, so a
   recorded debt is never turned back into a gap by it, and without a record there is one reason and not two. The guard's signs
   stay stored and serve the first cross-check of point 7. An override is not the way: it replaces a line, it cannot add one.
7. **The tagged debt is not printed either.** For these kinds `st_debt`, `lt_debt`, `lt_debt_current`, `st_borrowings_total`,
   `st_borrowings_other` and `commercial_paper` are left out of the accounts tables, of the table of restated figures, of the restatements of the run and of
   the references a note can quote: one filter on the accounts `report-tables` prepares, before the four are built. Otherwise the
   report would print «38,8» and «20,0» (million) as Insur's debt lines beside a total of «235,1». Under the balance sheet:
   «No se muestran las líneas de deuda de las cuentas: en una inmobiliaria pueden recoger solo una parte. La deuda financiera total se copia
   del informe: {total} {mark} ({year}), …; sin copiar: {years}», the newest year first; with no year copied, «… se copia del informe y no está
   copiada: {years}». An override on one of these lines is shown in the overrides table with «no se usa en una inmobiliaria».
   `valor accounts` still lists them, as it lists every line stored.
8. **Three cross-checks**, shown in the answer and in `printed_measures`; none blocks:
   `total_debt_below_tags` (the record is more than 0.5 % below the debt lines or the `Borrowings` sign),
   `tag_sign_differs` and `tag_amount_differs` (`fair_value_change` against the raw tag). A year that is not stored, or a D
   measure without its definition, is refused.
9. **When the same report prints two values** the entry keeps the chosen one and `--reason` says the other and its page. It
   happens: Insur prints a portfolio value of 429,940 (p. 117) and 436,280 (pp. 140, 176).
10. Schema V8, one table. The page and quotation checks of `owncash.py` move to a module that both share.

## D. Metrics, block `real_estate`

`X̄` is the mean of opening and closing. A gap in any term is a gap: **no term is assumed zero in this block.**

| Id | Formula | Kinds |
|---|---|---|
| `property_operating_result` | `ebit + da_total - fair_value_change - jv_result_in_operating_result - disposal_and_bargain_gains`, the three recorded or `absent` | all |
| `net_debt_operating_result` | `net_debt / property_operating_result` | all |
| `interest_cover_property` | `property_operating_result / interest_expense_debt` (finance costs) | all |
| `debt_cost` | `interest_expense_debt / mean total_debt`, only when `average_debt_cost` is not printed | all |
| `debt_due_3y_share` | `debt_due_3y / total_debt` | all |
| `fair_value_share` | `fair_value_change / pretax_profit` | all |
| `price_nav` | market value / `nav`, the parent's when printed; otherwise the label says that minorities are inside | all |
| `diluted_shares_growth` | mean yearly change between the first and the last recorded `diluted_shares`; two years at least, and the label says which | all |
| `distributions` | `shareholder_distributions`, else `dividends_paid` when no other distribution is tagged | all |
| `payout_epra` | `distributions / epra_earnings` | all |
| `operating_yield` | `property_operating_result / (adjusted_ev - associates_investments)` | owner |
| `result_on_property` | `property_operating_result / mean investment_property` | owner |
| `rent_yield` | `rent_result / mean investment_property` | mixed |
| `development_return` | `(development_result - development_one_off_sales) / mean development_inventory` | mixed |

1. **`property_operating_result` is not called recurring, because it is not.** It takes out appraisals, joint ventures and sales of
   fixed assets, and its label says exactly that: «Resultado operativo sin tasaciones, negocios conjuntos ni ventas de
   inmovilizado». Sales of land and of whole premises are ordinary revenue and stay in: Insur's consolidated accounts print the revenue of land
   (16,000) but not what it earned, so they cannot be taken out of the group figure. Its segment does print it, and there
   they are subtracted; a fixed sentence gives the amount. It is also after overheads, so `operating_yield` is **not** a cap rate nor an
   EPRA net initial yield.
2. **No FFO of the engine's own.** (Amended on 2026-12-27 by `2026-12-27-ffo-design.md`: the engine computes one, with
   the tax and the minorities of what it removes as terms of their own, so the case below comes out as 100.) Subtracting a gross revaluation from a profit that is already net of deferred tax and
   minorities is wrong outside a tax-exempt vehicle (the review's case: 100 of recurring profit comes out as 0), and Insur
   has both. `epra_earnings` is used when printed (Merlin); Insur prints no EPRA figure and no FFO, so that row is
   «no lo sé» and the note says why.
3. In a mixed company, a ratio of one business uses only figures the company prints for that business, with one perimeter:
   Insur's segments are proportional, so `development_inventory` has to be the proportional one. `rent_yield` puts the segment's result
   over the consolidated property: right only when the joint ventures hold no rented property, which is what the definition of `rent_result` has to
   show. It is so at Insur: the assets of its joint ventures are «de la actividad de promoción» (p. 140), and the property in its
   proportional asset value (375,470) is the consolidated one (p. 141). `operating_yield` and
   `result_on_property` are not meaningful there, with the reason `mixed_company`. Ratios of the whole group (debt, cover, NAV) stand.
4. **Fair value or cost.** A `fair_value_change` recorded for a year is the proof of fair value. `result_on_property` and
   `rent_yield` need it in that year; otherwise the gap is `valuation_basis_not_shown`. Owners at cost are a later phase.
5. **Not shown for these kinds** (a rule, not a gap): FCF normalizado and its yields, maintenance capex, ROCE, ROIC, EV/EBIT.
   PER stays with the sentence of `fair_value_share`. Graham's seven criteria stay as they are **[J6]**.

### The restated balance

Only for a company whose kind is not `general`: the reader hands over what it finds under the restatement axis, apart from the plain facts, and
the pipeline uses it after the kind is known. An ordinary company reads as today, whatever its file holds.

For one balance date, the facts of one member of the axis are taken as plain ones when **all** of this is true:

- current plus non-current liabilities plus equity equal total assets. The two liabilities come from the member; `Equity` and `Assets`, from the
  member or, when it does not bring them, from the plain facts (Insur's member has no `Assets` at the end of 2025);
- at least one of `Equity` and `Assets` is **also reported plain** at that date, and agrees within one unit of the last figure
  printed; and so does every other concept reported both ways;
- the member is not `PreviouslyStatedMember`, and no second member passes for that date.

The sum alone proves nothing: a column of adjustments balances too (the change in assets equals the change in liabilities and
equity). The plain total is what tells a whole balance from its adjustment. Insur passes on its three dates, with `Equity` plain on
all three (631,705; 633,226; 603,384 of assets); 135 facts are recovered. The plain fact wins where there is one.

**A recovered date is not completed with older reports**: a concept the restated column does not bring is a gap
(`not_in_restated_balance`), never the figure at the old basis. The event `restated_basis` enters the basis register with the
lines whose figure for the overlapping year changed. For those lines, means and growth that cross from a figure as published to a
restated one (2022 to 2023 in Insur's balance, 2023 to 2024 in its income statement) are gaps. Today only means are marked,
and `yoy` and `cagr` ask nobody: Insur's EBIT would grow 69 % in 2024 (22,757 at cost to 38,351 restated) when at cost it grew 45 % (to
32,917). The events of IFRS 16 and of ASC 606 and 842 keep only marking, as today. It ships **after** C6, never before (lesson 7).

## E. The report

1. First page, same table `summary_figures`. A figure the company did not print is a dash with its reason.

   | | Owner | Mixed |
   |---|---|---|
   | 1 | Precio / valor neto de los activos, según la empresa ({base}; tasación de {tasador}) | the same |
   | 2 | Deuda neta / valor de los inmuebles, según la empresa | the same |
   | 3 | Deuda neta / resultado operativo sin tasaciones, negocios conjuntos ni ventas de inmovilizado | the same |
   | 4 | Cobertura de intereses, con ese resultado | the same |
   | 5 | Deuda que vence en tres años | the same |
   | 6 | Coste medio de la deuda | the same |
   | 7 | Rentabilidad operativa sobre VE (tras gastos generales) | Rentabilidad de los inmuebles alquilados |
   | 8 | Resultado operativo / inmuebles | Rentabilidad de la promoción, sin ventas de suelo ni locales |
   | 9 | Reparto / beneficio EPRA | Margen de promoción, según la empresa |
   | 10 | Ocupación | Deuda de los negocios conjuntos, parte de la empresa |
   | 11 | Acciones diluidas, variación anual media ({years}) | the same |
   | 12 | Valor neto de los activos por acción, según la empresa: only when recorded | the same |

   Ocupación, cartera de pedidos and suelo aplazado (prose) of a mixed company are in its section 4.
   Footnotes: of row 8 of a mixed company, «el resultado de la promoción entre sus existencias, media del cierre y del cierre anterior»; of
   row 10 of an owner, «así la mide la empresa: «{definition}»»; of a computed cost of debt, «calculado: gastos financieros entre la deuda
   financiera media; no se ha copiado del informe un coste medio».
2. Fixed sentences, only when true: «De {pretax} de beneficio antes de impuestos, {fv} son cambios de valor de los inmuebles: no han
   entrado en caja», when the changes fit in the profit; when they exceed it, «Sin los {fv} de cambios de valor de los inmuebles, que no
   han entrado en caja, el resultado antes de impuestos de {pretax} sería una pérdida de {left}», and after a loss «…, el resultado antes de
   impuestos, una pérdida de {pretax}, sería una pérdida de {left}»; «{jv} del resultado operativo son de negocios conjuntos», when the
   result of the ventures is above zero and not above the EBIT; «La empresa es promotora y patrimonialista: los inmuebles en alquiler son el
   {share} de su activo», only when the investment property is tagged; «Los balances de {years} están reexpresados; los anteriores, como se
   publicaron»; «En {years} solo el balance está reexpresado: resultados y flujos de caja, como se publicaron»; «El resultado de promoción
   incluye {x} ganados vendiendo suelo y locales completos, que no se repiten cada año: la rentabilidad de la promoción los quita; el
   resultado operativo conserva los del grupo» (without «la rentabilidad de la promoción los quita» when that return is a gap); «Después del
   cierre se ha alargado hasta {year} el vencimiento de {later}: sin esa deuda, lo que vence en tres años es el {share}»; «La empresa da una
   deuda neta de {theirs}; estas tablas usan una deuda neta de {ours} (deuda menos caja)», when the two differ; either figure below zero is
   «una caja neta», and the parenthesis reads «deuda menos caja e inversiones líquidas» when the engine takes some off. Only with an `ltv`
   recorded for that year, «La segunda cifra usa la suya».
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
3. The questions of the note are in `templates/note-property-owner.md` and `templates/note-homebuilder.md` of the
   skill, and the contrary theses in the three auditor files (`plugin/agents/value-auditor-*.md`).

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
| `disposal_and_bargain_gains` | 96 raises | 406 lowers | p. 13 |
| **`property_operating_result`** | **34,058** | **27,406** | D |
| `total_debt` | 235,110 | 255,305 | note 18, pp. 91-95 |
| net debt | 151,315 | 199,915 | less cash 83,795 / 55,390 |
| `net_debt_operating_result` | 4.4 | 7.3 | |
| `interest_cover_property` | 2.6 | 1.7 | finance costs 13,136 / 15,966 |
| `debt_cost` | 5.4 % | gap (no 2023 record) | no average cost printed |
| `debt_due_3y` | 123,077, 52 % | | 94,172 (p. 91) + 16,958 + 11,947 (p. 95) |
| the same without the bond extended after the close | 94,767, 40 % | | 28,310 (p. 91); extended on 4 February 2026 to December 2030, at 5.50 % (p. 93) |
| `company_net_debt` | 137,347 | 185,846 | p. 139 |
| `ltv`, own | 31.5 % | 40.3 % | on 436,280 / 460,703 |
| `fair_value_share` | 28.7 % | 27.1 % | |
| `nav`, `assets_less_debt`, CBRE, proportional | 421,206 `parent` | 399,969 `all` | p. 141; with minorities, 425,399 in 2025; the parent's of 2024 is not printed |
| `nav_per_share` | no row | no row | not printed |
| `diluted_shares` | 18,335,482 | 18,420,963 | p. 53; 2023: 18,484,456 (2024 accounts, p. 51); diluted equals basic |
| `diluted_shares_growth` | -0.4 % a year | | 2023 to 2025 |
| `rent_yield` | 4.5 % | | 15,651 (p. 161) / mean of 371,170 and 320,000 |
| `development_one_off_sales` | 10,042 raises | absent | land 6,194 and one premises 3,848 (p. 160) |
| `development_return` | **14.7 %** | | (38,648 - 10,042) / mean of 160,842 and 229,101 (pp. 160, 165) |
| `development_margin`, homes only, net | 19.7 % | 16.6 % | p. 160 |
| `epra_earnings`, FFO | «no lo sé» | «no lo sé» | not printed |

- **A quarter of the development result is not homes.** 10,042 of 38,648 is land and one commercial premises; the company
  prints the same figure without them, 28,606, and that is the check of the subtraction. With them the return would read 19.8 %. The segment result is also
  2,634 higher than the consolidated accounts would give (136 in 2024): the company leaves out the extra cost of homes taken at fair value with a company it took over in 2022.
- **The company's net debt is lower than ours.** It prints 137,347 because it also subtracts 12,419 held in escrow for a
  bond and 1,549 of deposits. Its LTV is 31.5 %; with ours it would be 34.7 %. The first page says both, with a fixed sentence.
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
   `property_operating_result` 399,472 against the «Accounting EBITDA» of 399,395 (p. 25), with `tag_sign_differs` on the
   revaluation. Net debt over it, 9.4; cover 2.8; `result_on_property` 3.5 %; `fair_value_share` 60.7 %; `average_debt_cost`
   2.69 %; `ltv` 28.9 %; `nav` 8,660 million, `nta`, `parent` (p. 31; EPRA starts from the equity of the shareholders); distributions 236 million (p. 31), 79 % of an EPRA Earnings of 297.2.
   With `shareholder_distributions` missing, a gap and not 123,316. `debt_due_3y` 2,070,275, 41.7 %: loans 42,462 + 1,313 +
   726,500 (thousands, p. 70 of the consolidated accounts) and bonds 800 + 500 (millions, p. 72). `diluted_shares` 562,702 and 509,857
   thousand (p. 64), +10.4 %: the issue was in 2024 and the mean carries it into 2025. `nav_per_share` 15.36 (p. 31 of the results report).
2. **Insur FY2025**: the table above, each figure; candidate before `--kind`, `kind_undecided` from `report-tables` until it is
   answered; swapping `kind` and `also` moves no figure.
3. Insur with no `total_debt`: the gap `total_debt_not_recorded` each year and no reason of the debt guard beside it. With it recorded, in the
   output of `report-tables --run` none of the six ids of C7 is a `line.<id>` of the references, a row of a table or a `line_item` of the
   restatements. The same company fetched as `general` has them: without that control the test proves nothing.
4. Insur's 2023, 2024 and 2025 balances add up; the means across 2022 and 2023 and the growth of EBIT in 2024 are gaps with
   `restated_basis`. A synthetic report whose member holds adjustments **that balance** is not read, and the same Insur file stored as `general` recovers nothing.
5. An item of the result neither recorded nor `absent` makes `property_operating_result` a gap that names it.
6. The whole reports of the frozen general companies are identical byte for byte to a baseline **captured before the first
   task**, on the commit that has the two engine fixes merged, except version stamps.
7. A bank and an insurer are refused with and without `--kind`; `--kind developer` alone is `kind_not_ready`.
8. No first page of these kinds shows a FCF yield or ROCE, and only that of an owner that does not develop shows an FFO
   of the engine's (amended on 2026-12-27 by `2026-12-27-ffo-design.md`).
9. One paid note of Merlin and one of Insur pass `check-delivery` and are read whole by Josemi **[J10]**.

## What was cut, and why it can be

| Piece of the first version | Merlin or Insur need it? | Now |
|---|---|---|
| Catalogue of about 40 measures | 21 of them | 21; the rest, prose |
| Land creditors and their ratio | no: 828 at Insur | cut; a sentence of the note, and phase 3 |
| How much interest is capitalised | not printed under a concept anyone else uses | cut |
| `rent_result + development_result` against EBIT | no: proportional against consolidated | cut |
| The three mapping corrections | yes, and other companies too | their own branch |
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
  93.7 million bargain purchase is in an extension, and `disposal_and_bargain_gains` already serves it.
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
Insur's own 2021 package link; any FY2020 to FY2024 file of Merlin; whether Insur's lender documents hold recourse terms
that the accounts do not print.

## Sources

- Merlin, **consolidated** accounts 2025, PDF with a text layer
  <https://ir.merlinproperties.com/wp-content/uploads/2026/04/CCAACC-Merlin-Properties-2025-EN_EINF-Fully-Searchable.pdf>; results report FY2025 <https://ir.merlinproperties.com/wp-content/uploads/2026/07/Results-report-FY25.pdf>;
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
