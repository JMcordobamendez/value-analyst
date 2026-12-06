# value-analyst — Plan 9: «FCF normalizado», a yearly figure built from the profit

**Date:** 2026-12-06
**Status:** written by the session that runs Plan 8, from the conversation with Josemi of 2026-12-06 («podría
hacerse un cálculo llamado como FCF normalizado con: Flujo de caja operativo − capex mantenimiento. Flujo de
caja operativo: Beneficio neto + amortizaciones/depreciaciones + …»; «llámalo FCF normalizado (la media de
los 5 años no me vale)»; «vale, pues implementa lo que hemos discutido como FCF normalizado»). The formula is
his; the decisions this text adds are listed under «Open decisions left to Josemi».
**Parent spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md`. Everything it says still holds
unless this document says otherwise under «Changes to the parent spec».
**Goes on top of:** Plan 8 (`docs/superpowers/specs/2026-12-05-value-analyst-plan8-readable-note-design.md`),
whose code tasks land first. Names of Plan 8 used here (`keyfigures.choose`, the simple-FCF fallbacks, the
own-cash basis, the technical annex) are the ones its code has when Plan 9's plan is written.

## Purpose

Today the engine's «FCF» is *cash from operations − lease principal − maintenance capex*, and what the
reports use as the headline is its mean over five years. Both halves fail Josemi's use:

- **the mean is not a normalisation.** It mixes years of a different business, and it lags; he wants a figure
  per year that is normal *by construction*;
- **cash from operations is not normal in any single year.** It carries the swing of the working capital, the
  deferred taxes, the share-based pay added back as if it were not a cost and, in a company that holds client
  money, the movement of the float. In Pluxee the last one swamps everything else.

The new figure starts from the profit, which already spreads those items over the years, and undoes only
what the accounts themselves mark as not being cash or not being the business:

> **FCF normalizado (year)** = consolidated net profit
> + depreciation and amortisation
> + impairments and write-downs
> − gains (+ losses) on disposals of assets and of businesses
> − result of discontinued operations
> + dividends received from associates − their equity-method result
> − lease principal paid
> − maintenance capex

It is **not** adjusted for: share-based pay (a cost: it stays in the profit), the change in working capital,
deferred taxes, provisions, fair-value changes, restructuring charges.

The goal of this plan: **the headline cash figure of every table, key figure, yield and comparison is this
yearly figure, called «FCF normalizado»; nothing that is a mean is called normalised; and today's cash figure
stays beside it under the name «FCF de caja», as the check on a figure that trusts the accounting profit.**

## Measured on the frozen data

A read-only probe (2026-12-06, the repo's frozen fixtures, no network) built each world as the tests do and
computed the figure with the rules of Part A outside the engine. Millions of the reporting currency, rounded;
the fractions come from the engine's maintenance-capex estimate. **These figures are the probe's, not a
pin**: the plan recomputes each one by hand from the printed statements before it pins it, and a difference
is ruled in the ledger.

| Company (fixture) | Years | FCF normalizado | FCF de caja (today's `fcf`) | Cash ÷ normalised, 5 years |
|---|---|---|---|---|
| Apple (SEC) | 2021–2025 | 101 214 · 103 259 · 97 555 · 96 629 · 113 965 | 99 288 · 114 503 · 99 584 · 109 702 · 101 739 | 102 % |
| Coca-Cola (SEC) | 2021–2025 | 8 723 · 9 359 · 9 106 · 8 282 · 11 506 | 11 994 · 10 456 · 10 339 · 5 016 · 5 481 | 92 % |
| Walmart (SEC) | 2022–2026 | 13 470 · 11 159 · 12 687 · 14 027 · 14 845 | 12 620 · 17 763 · 20 290 · 17 340 · 19 937 | 133 % (apart) |
| Micron (SEC) | 2022–2026 | 7 497 · −5 708 · 4 660 · 12 751 · 89 703 | 6 857 · −6 117 · 4 657 · 13 385 · 84 965 | 95 % |
| Pluxee (ESEF) | 2024–2026 | gap (maintenance capex: `dep_ppe` is `note_only`). **With the whole capex: 39 · 223 · 202** | gap. Simple FCF: 312 · 397 · 324 | 223 % (apart; simple FCF against the twin) |
| Inditex (ESEF) | 2021–2025 | gap (lease principal not tagged, maintenance capex not estimable). **With the whole capex, before leases: 5 018 · 5 606 · 6 516 · 6 319 · 6 689** | gap | no contrast |
| Unilever, Diageo (20-F) | 2020 only | 6 452 (UL), 2 241 (DEO); later years: lease principal or capex not tagged | | |
| Unilever, Diageo (ESEF) | none | `da_total` is not tagged (the only D&A concept they tag is a combined one the mapping does not read) | | |

What the probe found and Part A answers:

1. **Coca-Cola is what the figure is for.** Its cash FCF halves in 2024–2025 while its profit does not:
   the normalised figure stays between 8 and 11,5 thousand millions. (The probe did not look for the cause
   in the filings; the contrast line of C4 is what sends the reader there.)
2. **Pluxee.** No year has the figure with the maintenance capex; the twin with the whole capex gives 202 in
   the last year against a simple FCF of 324 and cash from operations of 439, moved by the float.
3. **Several impairment concepts in one year, not nested** (Coca-Cola 2024: `AssetImpairmentCharges` 63,
   `ImpairmentOfIntangibleAssetsExcludingGoodwill` 886, goodwill 6). No offline rule can tell nesting from
   addition: A3 takes the largest.
4. **One concept that is two terms** (Coca-Cola: the equity-method result *net of dividends*, equal to the
   result minus the dividends to the million in 2020–2022, and the only one tagged from 2023): A4, rule 1.
5. **A D&A concept that already holds the impairments** (Pluxee; Diageo 20-F 2020–2022): A3, rule 1.
6. **Concepts that mix an impairment with something else** (restructuring in Micron, provisions in Pluxee's
   extension, dividends in Diageo's): excluded by name in Part B.
7. **Two sign conventions in the same filing** (Pluxee 2024: the cash-flow adjustment, positive = loss, 3;
   and the income-statement line, positive = gain, 66): Part B stores every disposal line as a gain.
8. **A lease principal that is a silent zero** (Unilever ESEF 2021–2025: the principal, 300 to 500 millions
   a year, is tagged only with a company extension, and its lease liabilities are not tagged at all, so
   today's rule sees no lease). The new figure adds back the depreciation of the right of use, so a silent
   zero would overstate it by the whole rent: A5 closes it.
9. **Micron's debt holds its finance leases in every year**: by A2 its figure does not subtract the principal.

## What this plan does not do

- No estimate by hand of which charges «do not recur». Only what the filing tags as an impairment, a disposal
  result, a discontinued operation or an equity-method result is taken out. A restructuring charge stays in
  the profit, every year.
- No tax effect of the items taken out. They are added or subtracted as the filing reports them (before tax),
  exactly as its cash-flow statement does; their tax stays in the profit. Said in the annex.
- No normalisation of the cycle. One year of a cyclical is one year; the range of the last five years is
  printed beside the yield (see «The yield») and that is all.
- No change to the maintenance capex. It is the engine's estimate (parent spec, Greenwald, with its floor)
  and where it is a gap today it is a gap here; the fallback is a twin with the whole capex.
- No change to the figures of the latest twelve months (`latest.py`: «FCF antes de la separación» and its
  yield). An interim filing does not give the inputs; that table keeps today's cash figure and labels.
- No change to the simple FCF of Plan 8 (cash from operations − total capex − lease principal), nor to the
  cash conversion or the accruals, which are cash measures on purpose.
- The frozen deliveries are not corrected. The first note with the new figure is the paid Pluxee note of
  Plan 8's acceptance, which waits for this plan.
- No new reading of the D&A. A filer whose only D&A concept is one the mapping does not read (Unilever and
  Diageo in ESEF) keeps its gap, and so has no «FCF normalizado»; the gap names the line. Widening
  `da_total`, the equity-method result of a filer that tags only its joint ventures (Inditex) and the year
  labels of Diageo's 20-F go to `docs/PENDIENTES.md`.
- Banks and insurers stay out, as in the parent spec.

## Part A — The figure

### A1. The formula, term by term

All terms are for one fiscal year `y` and are built with `calc`, so a missing input empties the result and
names itself, the status is the weakest of the inputs and the flags and notes are the union.

| Term | Sign | Source | When the filer does not tag it |
|---|---|---|---|
| Consolidated net profit | + | chart line `net_profit` (profit including the minorities) | gap |
| Depreciation and amortisation | + | chart line `da_total` | gap |
| Impairments | + | new lines `impairments`, `impairment_goodwill`, `impairment_intangibles` (A3) | 0 (`g.opt`) |
| Gains on disposals of assets | − | new line `disposal_gains_assets` (a loss is a negative gain) | 0 (`g.opt`) |
| Gains on disposals of businesses and investments | − | new line `disposal_gains_investments` | 0 (`g.opt`) |
| Result of discontinued operations | − | existing line `discontinued_ops` | 0 (`g.opt`) |
| Associates: dividends received − equity-method result | + | A4 | A4 |
| Lease principal paid | − | `capex.lease_principal` (A5) | its own rules (decision 0006, and the one A5 adds) |
| Maintenance capex | − | `capex.maintenance_capex` | gap |

`g.opt` is the engine's existing rule: a line the filer does not tag inside the span of its filings is a zero
with the note `assumed_zero:<line>@<year>`; any other absence stays a gap.

The two disposal lines are different assets and are both subtracted. Where a filer tags a gain in both for
the same sale the figure is lower than it should be, never higher; a loss tagged in both would raise it, and
no fixture has one.

**Why the consolidated profit and not the attributable one.** The yield divides by the engine's enterprise
value, and both the adjusted and the conservative EV *add the minorities' equity* (`market.adjusted_ev`,
`market.conservative_ev`). A flow without the minorities' profit over a value that includes their share
would be understated. So the minorities' profit is not subtracted. (In the conversation it was: that was
right against the market cap, not against this EV.)

**Why the profit after interest over an EV that includes the debt.** It is inconsistent, in the prudent
direction: the yield of an indebted company comes out lower than its unlevered yield. Today's figure has the
same property (cash from operations is after interest paid) and Josemi's formula is over the EV (parent spec,
«FCF yield on adjusted EV»). It is kept and said in the annex, once, in a fixed sentence.

### A2. Four yearly figures, in the same shape as today's four

| id (key in `series.cash`) | Formula | Spanish label |
|---|---|---|
| `fcf_normalised` | A1; in a `leases_inside_debt` year, A1 without the lease principal, flag J, note `leases_inside_debt` | «FCF normalizado» |
| `fcf_normalised_before_leases` | A1 without the lease principal | «FCF normalizado antes de arrendamientos» |
| `fcf_normalised_total_capex` | `fcf_normalised` with `capex.total_capex` in place of the maintenance capex | «FCF normalizado con todo el capex» |
| `fcf_normalised_total_capex_before_leases` | the same, without the lease principal | «FCF normalizado con todo el capex, antes de arrendamientos» |

The first two carry the flag E (the maintenance capex is an estimate); the last two estimate nothing. The
pairing with the EV is today's (decision 0005): the figure that charges the leases goes with the adjusted EV,
the «before leases» one with the EV with leases and with the conservative EV, and a year whose debt already
holds the finance leases does not charge their principal twice.

The total-capex twin is the lower of the two whenever the engine has both (total capex ≥ maintenance capex
by construction), so falling back to it never flatters.

### A3. Impairments, without counting one twice

Three new chart lines: `impairments` (the filer's wide figure: every impairment and write-down of the year,
net of reversals, as it adds it back), `impairment_goodwill` and `impairment_intangibles` (intangible assets
other than goodwill).

The amount added back in year `y`:

1. If `da_total` was read from a concept that already holds the impairments (IFRS
   `DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, today a J
   candidate of `da_total`; Pluxee): **nothing more is added**, whatever else is tagged, note
   `impairments_inside_da`.
2. Otherwise, of the three lines (each through `g.opt`), those with an amount other than zero:
   - none: zero;
   - one: that amount (it can be negative: a net reversal, Inditex 2020, lowers the figure);
   - several: **the largest**, flag J, note `impairments_largest_of_several`.

Filers tag these concepts side by side and nothing in the data says whether one holds another (Coca-Cola
2024: 63, 886 and 6). The sum would count a charge twice wherever they are nested; the largest never does,
and what it leaves out stays in the profit as a cost. It errs towards the lower figure.

**The note when they recur.** If the amount of this section is above zero in three or more of the last five
stored years, the figure of the last year carries the note `impairments_recur` with this sentence: «Hay
deterioros en {n} de los últimos 5 ejercicios: sumarlos de vuelta, como hace el FCF normalizado, favorece a
una empresa que compra caro de forma habitual.»

### A4. Associates: what was received, not what was accounted

The profit holds the equity-method result of associates and joint ventures; the cash is their dividend.

Two new chart lines: `associates_dividends` (dividends received from equity-method investees) and
`associates_undistributed` (the equity-method result net of the dividends received, the single adjustment
many filers print in the cash-flow statement; positive when the result is above the dividends).

The term added in year `y`, the first rule that applies:

1. `associates_undistributed` tagged: `− associates_undistributed`, and the other two lines are not read
   (they are the same money: Coca-Cola 2020–2022 gives the same figure both ways).
2. `associates_share` and `associates_dividends` both tagged: `associates_dividends − associates_share`.
3. `associates_share` tagged and not zero, `associates_dividends` not tagged: the dividend is unknown and is
   taken as zero (the whole equity-method result leaves the figure and nothing comes back), flag J, note
   `associates_dividends_not_tagged`. Sentence: «La empresa no etiqueta los dividendos cobrados de sus
   participadas: el FCF normalizado quita su resultado por puesta en equivalencia y no suma ninguno.»
4. `associates_dividends` tagged and not zero, `associates_share` not tagged: the result that those dividends
   come from is not seen, so nothing is added and nothing is taken out, flag J, note
   `associates_share_not_tagged`. Sentence: «La empresa etiqueta dividendos cobrados de participadas pero no
   su resultado por puesta en equivalencia: el FCF normalizado no ajusta ninguno de los dos.»
5. Otherwise zero.

«Not tagged» is the `g.opt` case; any other absence of a line the rule reads is a gap of the figure.

A concept for *all* dividends received (IFRS `DividendsReceived` and its children by activity, US GAAP
`ProceedsFromDividendsReceived`) is **not** a candidate of `associates_dividends`: the dividends of plain
financial investments are already income in the profit, and adding them would count them twice.

### A5. Leases, charged exactly once in each regime

The lease cost is already in the profit. The principal is subtracted only because the depreciation of the
right-of-use assets is inside the D&A that A1 adds back.

- **IFRS 16:** profit bears right-of-use depreciation + lease interest; adding back D&A removes the
  depreciation; subtracting the principal paid puts the payment back. Net charge of the year: interest +
  principal = the rent paid.
- **US GAAP, operating leases:** the profit bears one lease cost, which is not in D&A and whose principal is
  not in financing activities. Nothing is added back and nothing is subtracted.
- **US GAAP, finance leases:** as IFRS 16, on those leases only.

This is what `capex.lease_principal` already returns in each case, with its three rules for a principal that
is not tagged (an IFRS 16 lessee: a gap; a US filer with finance leases on the balance sheet: zero with J and
`lease_principal_not_tagged`; otherwise zero).

**One rule is tightened.** Today «an IFRS 16 lessee» means «its balance sheet shows lease liabilities read
from an `ifrs-full` concept». A filer that tags neither the liabilities nor the principal with the standard
concepts (Unilever in ESEF: the principal only as a company extension) falls to «otherwise zero», and the
rent disappears from every FCF. From this plan on, for a fiscal year that ends on or after 2019-12-31 and
whose consolidated profit was read from an `ifrs-full` concept, **a lease principal that is not tagged is a
gap**, reason `missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)`, with or without lease
liabilities on the tagged balance sheet. Its Spanish sentence names the remedy: «La empresa presenta sus
cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos: no se supone cero. Si lo etiqueta
con un concepto propio, `valor override` lo asigna a la partida.»

This changes figures that exist today: the simple FCF and the lease principal of Unilever (ESEF) in
2021–2025 become gaps (they ignored 300 to 500 millions a year), and Diageo's (ESEF) lease principal too.
The plan lists every fixture cell that changes before it changes one, and each is re-pinned as a gap with
this reason. A year read from a PDF carries no concept: the plan reads what the PDF path does today with a
lease principal whose label it does not recognise, applies the same rule if it is a silent zero, and records
it as a ruling. The plan also reads the basis register (`basis.py`, the `ifrs16` event) and rules on whether
the company's own adoption event should stand in for the date.

**Acceptance test of this section (the bar).** One business written twice: a bar that pays 100 a year of rent
for ten years on a contract at 5 %, no tax, no other asset. Under IFRS 16 (right of use 772, straight-line
depreciation, interest by the constant-instalment method) and under a US operating lease (one expense of 100
a year), `fcf_normalised` must be **the same figure in each of the ten years** in the two worlds, although
the profit differs in every year (116 of lease expense in year 1 and 82 in year 10 under IFRS 16).

### A6. What the engine cannot see, said once

The technical annex carries this fixed text (tested verbatim), after the formula:

«El FCF normalizado parte del beneficio contable y se fía de él: no corrige provisiones, cambios de valor
razonable ni gastos de reestructuración, y no calcula el efecto fiscal de las partidas que quita. Va después
de intereses y se compara con un valor de empresa que incluye la deuda, así que en una empresa endeudada la
rentabilidad sale algo más baja de lo que saldría sin deuda. El capex de mantenimiento es una estimación. El
contraste es el FCF de caja, que sale del estado de flujos de efectivo.»

## Part B — The chart

Seven new lines, 89 → 96, chart version `2026.3` → `2026.4`, both mapping versions bumped.

| Line | Statement | Stored sign | Starting candidates (IFRS) | Starting candidates (US GAAP) |
|---|---|---|---|---|
| `impairments` | cf | + = charge | `AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss` (Inditex), `ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, `ImpairmentLoss` (Unilever 20-F) | `AssetImpairmentCharges` (Coca-Cola), `OtherAssetImpairmentCharges` (Micron) |
| `impairment_goodwill` | cf | + = charge | `ImpairmentLossRecognisedInProfitOrLossGoodwill` | `GoodwillImpairmentLoss` |
| `impairment_intangibles` | cf | + = charge | `ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill` | `ImpairmentOfIntangibleAssetsExcludingGoodwill` (Coca-Cola) |
| `disposal_gains_assets` | cf | + = gain | `AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets` (sign −1; Pluxee), `GainsLossesOnDisposalsOfNoncurrentAssets`, `GainsLossesOnDisposalsOfPropertyPlantAndEquipment` | `GainLossOnDispositionOfAssets` (Micron), `GainLossOnSaleOfPropertyPlantEquipment`, `GainLossOnSaleOfOtherAssets` (Coca-Cola) |
| `disposal_gains_investments` | cf | + = gain | `GainsLossesOnDisposalsOfInvestments` (Pluxee 2024) | `GainLossOnSaleOfBusiness` (Walmart: −8 401 in 2021, a loss), `GainLossOnSaleOfEquityInvestments` |
| `associates_dividends` | cf | + = received | `DividendsReceivedFromAssociatesClassifiedAsInvestingActivities`, `DividendsReceivedFromJointVenturesClassifiedAsInvestingActivities`, `DividendsReceivedFromInvestmentsAccountedForUsingEquityMethodClassifiedAsInvestingActivities`, and their operating-activities twins where the taxonomy has them | `ProceedsFromEquityMethodInvestmentDividendsOrDistributions` |
| `associates_undistributed` | cf | + = result above the dividends | `AdjustmentsForUndistributedProfitsOfInvestmentsAccountedForUsingEquityMethod` (Inditex), `AdjustmentsForUndistributedProfitsOfAssociates` | `IncomeLossFromEquityMethodInvestmentsNetOfDividendsOrDistributions` (Coca-Cola) |

**Never a candidate of these lines**, each seen in the fixtures:

- a concept that bundles D&A with impairments or more (IFRS
  `AdjustmentsForDepreciationAndAmortisationExpenseAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`,
  Pluxee's and Diageo's extensions): it is not an impairment figure;
- a concept that mixes impairment with restructuring (`RestructuringCostsAndAssetImpairmentCharges`,
  `RestructuringSettlementAndImpairmentProvisions`): restructuring stays in the profit;
- the impairment of the equity-method investments themselves
  (`EquityMethodInvestmentOtherThanTemporaryImpairment`): it may sit inside the result A4 already takes out;
- the impairment of financial investments
  (`EquitySecuritiesWithoutReadilyDeterminableFairValueImpairmentLossAnnualAmount`): a fair-value change;
- `GainLossOnSaleOfAccountsReceivable`: the cost of factoring, not a disposal;
- the concepts for all dividends received (A4).

Rules for the plan:

- The lists are a start, written from the fixtures and from memory of the taxonomies: **a name in the table
  is not proof that the concept exists**. Each concept is checked against the frozen fixtures, and against
  the taxonomy files they carry where the repo reads them, before it enters a mapping: its period type, its sign (a concept named «adjustments for
  losses (gains)» is positive for a loss and enters with `sign = -1`) and its scope. **A concept whose sign
  or scope cannot be settled is left out, not guessed**; a wider or narrower concept enters as a judgement
  candidate (`judgement = true`) with a comment that says what it holds, as the mappings do today.
- A concept belongs to one line only.
- A company that tags these items with its own extension gets zeros or gaps by the rules of Part A. `valor
  override` already maps an extension concept to a chart line; nothing new is built for it.
- Spanish names for the seven lines in `labels_es.toml`; the closure tests of the chart (`ROLES`, the count,
  the version, the readers and supporters lists) follow.
- **PDF path.** The new lines get labels in `labels_pdf.toml` for the wordings of the four PDF fixtures. The
  requirement, with a test on the Nestlé fixture: a company read from its PDF never gets a silent zero for an
  impairment or a disposal result that its cash-flow statement prints. The plan reads how the PDF path tells
  «the statement has no such line» from «the label was not recognised» and keeps that rule.

Stored companies become stale by the engine's existing guard (chart and mapping version): each needs
`valor fetch` again, and `valor pdf-recheck` where it has PDF figures. See «Deployment».

## Part C — What the engine gives out

**A key never changes meaning.** A figure that is computed differently gets a new key; an old key that stays
keeps its formula.

### C1. Series

- `series.cash` gains the four keys of A2.
- New group `series.fcf_bridge`, one key per row of A1 with the amount as it enters the sum (signed):
  `net_profit`, `da`, `impairments`, `disposal_gains`, `discontinued_ops`, `associates`, `lease_principal`,
  `capex` (the maintenance capex, or the whole capex in a year whose figure is the twin) and the result.
  The result row is `fcf_normalised` where it exists; otherwise the first twin of A2 that does, and the row
  says which. It is what the annex prints (D4), so that the figure can be followed
  from the profit.
- `series.growth`: `fcf_yoy`, `fcf_cagr3`, `fcf_cagr5`, `fcf_cagr10` **leave the output**; in their place
  `fcf_normalised_yoy`, `fcf_normalised_cagr3`, `fcf_normalised_cagr5`, `fcf_normalised_cagr10`, on
  `fcf_normalised`. The growth of the cash figure is not kept.
- `series.cash.fcf`, `fcf_before_leases`, `fcf_simple`, `fcf_simple_before_leases`, `fcf_minus_sbc` and
  `cash_conversion` keep their keys and formulas. They are the cash family.

### C2. The mean loses the name

The top-level block `normalised_fcf` (the means of the cash FCF over the last five years, the full period
and the judgement window) is renamed `fcf_cash_means`, with the same content. `--fcf-window` and `--lynch`
keep working on it, and their help text says «the cash FCF mean» instead of «the normalised FCF».

### C3. The yield

New keys in `market.yields`, all on the figure of **the last stored fiscal year**, with that year in
`detail.fiscal_year`:

| Key | Flow | Over |
|---|---|---|
| `fcf_normalised_yield_adjusted` | `fcf_normalised` | adjusted EV |
| `fcf_normalised_yield_adjusted_with_leases` | `fcf_normalised_before_leases` | EV with leases |
| `fcf_normalised_yield_conservative` | `fcf_normalised_before_leases` | conservative EV |
| `fcf_normalised_total_capex_yield_adjusted` | `fcf_normalised_total_capex` | adjusted EV |
| `fcf_normalised_total_capex_yield_conservative` | `fcf_normalised_total_capex_before_leases` | conservative EV |

and, where own cash is recorded (Plan 8), the own-cash twins of the adjusted and the conservative ones (four
keys, the same names ending in `_own_cash`) inside `market.own_cash.yields`.

**The range.** For the adjusted and the conservative yield of both flows (`fcf_normalised_yield_adjusted`,
`fcf_normalised_yield_conservative`, `fcf_normalised_total_capex_yield_adjusted`,
`fcf_normalised_total_capex_yield_conservative`, and their own-cash twins) two more cells each, `…_min5`
and `…_max5`: the lowest and the highest of *the yearly flow of each of the last five stored fiscal years
over today's EV*, each naming its year in `detail.fiscal_year` and the years used in `detail.years_used`. A year whose flow is a gap is left out and the label says how many
were used; with fewer than three years there is no range (a gap, reason `insufficient_history`). It is a
range, not a mean: it shows how much one year can mislead, and it is the only answer this plan gives to the
cycle.

The cash yields of today (`fcf_yield_*_{last5,full,judgement}`, the simple ones and their own-cash twins)
keep their keys and formulas.

### C4. The contrast

New top-level block `fcf_contrast`, a comparison of like with like over the last five stored fiscal years:

- the pair (`fcf`, `fcf_normalised`) when at least three of those years have both;
- otherwise the pair (`fcf_simple`, `fcf_normalised_total_capex`), both with the whole capex, when at least
  three years have both (Pluxee);
- otherwise no contrast (`fcf_contrast` is `null`; Inditex).

It holds `pair` (which of the two), `years`, `cash` (the sum of the cash figure), `normalised` (the sum of
the other) and `ratio` = cash / normalised (`not_meaningful` when the normalised sum is not positive). Sums
over several years, because in one year the working capital alone separates the two.

`fcf_contrast.apart` is true when `ratio` is below 0,80 or above 1,25, or when it is not meaningful.

## Part D — What the reports show

**The label «FCF» alone disappears from the yearly tables.** Two families:

| Today | With Plan 9 |
|---|---|
| «FCF» | «FCF de caja» |
| «FCF antes de arrendamientos» | «FCF de caja antes de arrendamientos» |
| «FCF menos SBC» | «FCF de caja menos SBC» |
| «FCF simple», «FCF simple antes de arrendamientos» | unchanged (their footnote defines them) |
| «Rentabilidad FCF sobre VE … (5 años)» | «Rentabilidad FCF de caja sobre VE … (5 años)» |
| «FCF, variación anual» (and the CAGR rows) | «FCF normalizado, variación anual» (new keys) |
| «Conversión en caja» | unchanged |

`reasons.DERIVED_NAMES_ES` follows, and the fixed texts of Plan 8 that say «el FCF del motor» say «el FCF
normalizado».

### D1. Key figures (first page)

Each of the two yield rows of `keyfigures.key_rows` becomes a chain; Plan 8's `choose` picks the first link
that has a figure and prints the fixed footnote of a fallback.

Row over the adjusted EV:

1. «Rentabilidad FCF normalizado sobre VE ajustado ({year})» — `fcf_normalised_yield_adjusted`;
2. «Rentabilidad FCF normalizado con todo el capex sobre VE ajustado ({year})» —
   `fcf_normalised_total_capex_yield_adjusted`, footnote: «FCF normalizado con todo el capex = el mismo
   cálculo restando todo el capex en lugar del de mantenimiento, que no se puede estimar ({why}): es una
   cifra más baja que el FCF normalizado.»;
3. the chain Plan 8 leaves for this row (the simple FCF and what follows it), unchanged, with its footnotes.

Row over the conservative EV: `fcf_normalised_yield_conservative`, then
`fcf_normalised_total_capex_yield_conservative` with the same footnote, then Plan 8's chain.

When the link shown is 1 or 2 and the range exists, the cell carries it: «6,1 % (entre 3,9 % y 7,2 % en
2020–2024)».

What the fixtures show: Apple, Coca-Cola, Walmart and Micron, link 1 in both rows; Pluxee, link 2 in both;
Inditex, Plan 8's chain in the adjusted row (its lease principal is a gap) and link 2 in the conservative
row, whose flow is before leases.

With client funds and own cash recorded, the basis suffixes and twin rows of Plan 8 apply to these rows as
they do to today's.

When `fcf_contrast.apart` is true, one line under the key figures. For the first pair: «Aviso: en {years} el
FCF de caja suma {cash} y el FCF normalizado {normalised} ({ratio} %). El FCF normalizado parte del beneficio
contable; una diferencia así pide mirar el capital circulante, la retribución en acciones y los impuestos
diferidos.» For the second pair the two names are «el FCF simple» and «el FCF normalizado con todo el capex».
When the company holds client funds the line ends with Plan 8's sentence on the cash from operations and the
float (`CFO_CLIENT_FUNDS_NOTE`).

### D2. The cash table (`metrics_cash`) and the growth table

The four rows of A2 go first, then the cash family with its new labels. Under the table, always, the
contrast in one line: «En {years} el FCF de caja suma {cash} y el FCF normalizado {normalised}
({ratio} %).» (the names of the second pair when that is the one compared; without the percentage when it is
not meaningful; no line when there is no contrast).

### D3. The market table

First the new yields (C3) with the fiscal year in the label and the range row under the adjusted and the
conservative ones («Rango en 5 ejercicios: 3,9 % (2020) – 7,2 % (2023)»); then today's cash yields with
their new labels, all of them, as today.

### D4. The bridge, in the technical annex

One table, «Del beneficio al FCF normalizado», years in columns and the rows of `series.fcf_bridge` in the
order of the formula, with the marks and footnotes of any other table. Under it the fixed text of A6.

### D5. The comparison between companies (`compare`)

The three FCF yield rows read the new yields (`fcf_normalised_yield_adjusted`,
`fcf_normalised_yield_adjusted_with_leases`, `fcf_normalised_yield_conservative`) with the labels
«Rentabilidad FCF normalizado sobre VE ajustado» and so on; they are no longer windowed rows, and each cell
says its fiscal year. «FCF del año» becomes «FCF normalizado del año» and reads `fcf_normalised`. The
comparison shows no cash yield and no range, and it does not fall back to the twin with the whole capex: a
row holds the same figure for every company, so a company without it (Pluxee) shows a gap with its reason.

### D6. The skill and the template

- `SKILL.md`: one paragraph that defines the «FCF normalizado» for the agents, the rule that the prose calls
  «FCF normalizado» only this figure and never a mean, and that a note which leans on it must say what the
  contrast line says when `fcf_contrast.apart` is true. The lines on `--fcf-window` say it acts on the mean
  of the cash FCF.
- Template and contract: the version after Plan 8's; the technical annex gains the bridge table and the
  fixed text.

## Changes to the parent spec

- **«FCF (per year)»** becomes «Cash FCF (per year)», same formula, shown as the contrast.
- **«Normalised FCF»** is replaced by Part A. The means over five years, the full period and the judgement
  window remain as «means of the cash FCF».
- **«FCF yield on adjusted EV»**: the headline is `fcf_normalised` of the last fiscal year over the adjusted
  EV, in the same consistent pairs with the leases; the competition table uses those.
- The chart has 96 lines.
- **Lease principal**: an IFRS filer that does not tag it has a gap, not a zero (A5).

## Errors

No new command and no new error of the command line. New note and reason heads, each with its family and its
Spanish sentence pinned in the reasons registry tests: `impairments_inside_da`,
`impairments_largest_of_several`, `impairments_recur`, `associates_dividends_not_tagged`,
`associates_share_not_tagged`, and the lease reason `not_tagged_ifrs_filer`. The seven new
lines and the new figure names have Spanish names, so no raw id reaches a page (Plan 8, C1).

## Testing

- Every row of A1 and every rule of A3, A4 and A5 with a hand-made world and a hand-computed figure; every
  branch with a mutation row killed by an assertion, as in Plans 6 to 8.
- The bar of A5, the ten years, the two regimes.
- The frozen fixtures: for each company of «Measured on the frozen data» the figure of each year, computed
  by hand from the printed statements, pinned in a golden test (at least Apple, Coca-Cola, Walmart, Micron,
  Pluxee and Inditex), with the bridge rows. Coca-Cola pins rule 1 of A4 and the largest-of-several of A3;
  Pluxee pins `impairments_inside_da` and the two disposal conventions of 2024; Walmart pins a loss on a
  disposal added back; Micron pins a year inside the debt.
- The tightened lease rule: Unilever (ESEF) 2021–2025 is a gap with the new reason, and with an override
  that maps its extension concept the principal is read and the gap closes.
- The total-capex twin is never above the figure with the maintenance capex, in every fixture year that has
  both.
- No output that keeps its key changes, except the cells listed under A5: a characterisation test on one US
  and one IFRS fixture over the keys that keep their formula.
- Every fixed Spanish text of this document pinned verbatim.
- The closure tests of the chart, the labels and the reasons pass with the seven new lines.
- No test of Plan 8's «no raw code on the page» is relaxed.

## Deployment

After the local merge: back up `~/.local/share/valor`, then `valor fetch` for every stored company (the
filings are cached; no new download is expected for a filing already stored) and `valor pdf-recheck` where
the guard asks for it. The controller does it, as in Plan 8, and no process is killed. Nothing is pushed
without a fresh request.

## Acceptance

1. The suite, the mutation rows and `ruff` pass.
2. The bar test passes.
3. On the frozen data, the table of «Measured on the frozen data» is reproduced by the engine, cell by cell,
   or the difference is explained by a ruling in the ledger that names the printed statement.
4. Pluxee, frozen data, own cash recorded as in Plan 8's tests: the first page shows «Rentabilidad FCF
   normalizado con todo el capex sobre VE ajustado (2026)» with its footnote, on a flow of 202 millions (not
   the simple FCF of 324 nor a mean), with the range of 2024–2026 in the cell and the contrast warning with
   the sentence on the float under the key figures.
5. In the tables of every fixture no row is labelled «FCF» alone and no label or sentence calls a mean
   «normalizado».
6. Then, and only then, Plan 8's paid Pluxee note is launched (its own cap and notice).

## Open decisions left to Josemi (not blocking)

Each is taken as written unless he says otherwise.

1. **The minorities' profit is not subtracted** (A1), against what was said in the conversation, because the
   engine's EV includes the minorities.
2. **Discontinued operations leave the figure** (A1). They are the one «extraordinary item net of tax» that
   the accounts still tag. Not discussed.
3. **The range of five years** beside the yield (C3). Proposed on 2026-12-06, not answered.
4. **The twin with the whole capex** as the fallback when the maintenance capex cannot be estimated (A2,
   D1). Not discussed; without it Pluxee's first page would fall back to a cash figure moved by the float.
5. **The band of the contrast**, 80 % to 125 % (C4): a judgement number.
6. **The growth rows follow the new figure and the growth of the cash FCF is dropped** (C1).
7. **The cash yields stay in the market table** (D3). They can leave once a few notes have been read with
   both families.
8. **The yield stays over the EV with a flow after interest** (A1), not over the market cap and not with the
   interest added back.
9. **An IFRS filer that does not tag its lease principal has a gap, not a zero** (A5). It empties the simple
   FCF of Unilever (ESEF) until an override maps its extension; today that FCF ignores the rent.
10. **With several impairment concepts in a year, the largest is added back, not the sum** (A3). Lower
    figure; nothing counted twice.
