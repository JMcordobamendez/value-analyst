# value-analyst — Plan 9: «FCF normalizado», a yearly figure built from the profit

**Date:** 2026-12-06
**Status:** written by the session that runs Plan 8, from the conversation with Josemi of 2026-12-06 («podría
hacerse un cálculo llamado como FCF normalizado con: Flujo de caja operativo − capex mantenimiento. Flujo de
caja operativo: Beneficio neto + amortizaciones/depreciaciones + …»; «llámalo FCF normalizado (la media de
los 5 años no me vale)»; «vale, pues implementa lo que hemos discutido como FCF normalizado»). The formula is
his; every place where this text adds to it or departs from it is listed under «Open decisions left to
Josemi». Revised on 2026-12-06 after a blind review by three witnesses (19 findings, all taken in).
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
> + impairments of non-current assets (not of inventories, receivables or financial instruments)
> − gains (+ losses) on disposals of assets and of businesses
> − result of discontinued operations
> + dividends received from associates − their equity-method result
> − lease principal paid
> − maintenance capex

It is **not** adjusted for: share-based pay (a cost: it stays in the profit), the change in working capital,
deferred taxes (not even «structural» ones: the engine cannot tell which are), provisions, fair-value
changes, restructuring charges, write-downs of inventories and of receivables.

The goal of this plan: **the headline cash figure of every table, key figure, yield and comparison is this
yearly figure, called «FCF normalizado»; nothing that is a mean is called normalised; and today's cash figure
stays beside it under the name «FCF de caja», as the check on a figure that trusts the accounting profit.**

## Measured on the frozen data

A read-only probe (2026-12-06, the repo's frozen fixtures, no network) built each world as the tests do and
computed a first candidate formula outside the engine (it always subtracted the lease principal and had no
term for discontinued operations). The cells below were then recomputed by hand from the probe's inputs with
the rules of Part A, and that recomputation left no file. Millions of the reporting currency, rounded;
the fractions come from the engine's maintenance-capex estimate. **These figures are the probe's, not a
pin**: the plan recomputes each one by hand from the printed statements before it pins it, and a difference
is ruled in the ledger. The probe could not verify that Micron's `GainLossOnDispositionOfAssets` (24 to 59
millions a year) is positive for a gain. Read on 2026-12-06: the 10-K of fiscal 2024 prints «(Gain) loss on
disposition of property, plant, and equipment (59) | (54) | (41)» for 2024, 2023 and 2022, in the note
«Other Operating (Income) Expense, Net», and the fixture holds 59, 54 and 41: positive is a gain. The 24 of
2021 was not read in print, and the cash-flow statement has no line of its own for it.

| Company (fixture) | Years | FCF normalizado | FCF de caja (today's `fcf`) | Cash ÷ normalised, 5 years |
|---|---|---|---|---|
| Apple (SEC) | 2021–2025 | 101 214 · 103 259 · 97 555 · 96 629 · 113 965 | 99 288 · 114 503 · 99 584 · 109 702 · 101 739 | 102 % |
| Coca-Cola (SEC) | 2021–2025 | 8 723 · 9 359 · 9 106 · 8 282 · 11 506 | 11 994 · 10 456 · 10 339 · 5 016 · 5 481 | 92 % |
| Walmart (SEC) | 2022–2026 | 13 470 · 11 159 · 12 687 · 14 027 · 14 845 | 12 620 · 17 763 · 20 290 · 17 340 · 19 937 | 133 % (apart) |
| Micron (SEC) | 2022–2026 | 7 497 · −5 708 · 4 660 · 12 751 · 89 703 | 6 857 · −6 117 · 4 657 · 13 385 · 84 965 | 95 % |
| Pluxee (ESEF) | 2024–2026 | gap (maintenance capex: `dep_ppe` is `note_only`). **With the whole capex: 105 · 223 · 202** | gap. Simple FCF: 312 · 397 · 324 | 195 % (apart; simple FCF against the twin) |
| Inditex (ESEF) | 2021–2025 | gap (lease principal not tagged, maintenance capex not estimable). **With the whole capex, before leases: 5 018 · 5 606 · 6 516 · 6 319 · 6 689** | gap | no contrast |
| Unilever, Diageo (20-F) | 2020 only | 6 452 (UL), 2 237 (DEO); later years: lease principal or capex not tagged | | |
| Unilever, Diageo (ESEF) | none | `da_total` is not tagged (the only D&A concept they tag is a combined one the mapping does not read) | | |

What the probe found and Part A answers:

1. **Coca-Cola is where the two figures part most.** Its cash FCF halves in 2024–2025 while its profit does
   not: the normalised figure stays between 8 and 11,5 thousand millions. The fixture tags an
   increase in operating capital of 6 234 and 7 208 millions in those two years. Read on 2026-12-06 in the
   two 10-Ks: it is cash that really left, one payment each year. In 2024, a deposit of 6,0 thousand
   millions with the tax authority for a litigation under appeal (a non-current asset, refunded if the
   appeal is won; it has not passed through profit). In 2025, the final payment for the purchase of
   fairlife, 6,2 thousand millions (6,1 in operating activities), whose cost had passed through profit in
   earlier years as a remeasurement (3 109 in 2024). So the warning of C4 is right here and the note names
   the two payments; Coca-Cola is a company to read, not the showcase of the figure, and no test or skill
   text uses it as the example of the figure working. Over five years the cash sum is 92 % of the normalised one, inside
   any reasonable band; over the last three, 72 %: this is why C4 looks at two windows.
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
7. **Two sign conventions for the same thing** (the IFRS cash-flow adjustment, positive = loss: Pluxee 2024,
   3; the income-statement concepts, positive = gain): Part B stores every disposal line as a gain. **And a
   gain concept on something that is not a gain** (Pluxee 2024 tags with
   `GainsLossesOnDisposalsOfInvestments` the 66 millions it received for a stake, an investing inflow): A1.
8. **A lease principal that is a silent zero** (Unilever ESEF 2021–2025: the principal, 300 to 500 millions
   a year, is tagged only with a company extension, and its lease liabilities are not tagged at all, so
   today's rule sees no lease). The new figure adds back the depreciation of the right of use, so a silent
   zero would overstate it by the whole rent: A5 closes it.
9. **Micron's debt holds its finance leases in every year**: by A2 its figure does not subtract the principal.

## What this plan does not do

- No estimate by hand of which charges «do not recur». Only what the filing tags as an impairment, a disposal
  result, a discontinued operation or an equity-method result is taken out. A restructuring charge stays in
  the profit, every year.
- No tax effect of the items taken out. They are added or subtracted as the filing reports them (before
  tax) and their tax stays in the profit. The cash-flow statement undoes that tax in its deferred-tax line,
  which this figure does not read, so the direction is known: a deductible impairment leaves its tax saving
  inside the figure of that year (an impairment of 1 000 at 25 % lowers the profit by 750 and is added back
  as 1 000: the figure is 250 too high), and a taxed disposal gain leaves its tax as a cost (the figure is
  too low). A goodwill impairment, as a rule not deductible, has no such effect. Said in the annex.
- No normalisation of the cycle. One year of a cyclical is one year; the range of the last five years (of
  the judged window, for a company analysed with `--fcf-window`) is printed beside the yield (C3) and the
  first page says that the figure is one year of a cyclical. That is all.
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

**The zeros do not all err the same way.** An impairment the filer does not tag stays in the profit as a
cost: the figure is lower. A disposal gain it does not tag, or tags with its own extension, stays in the
profit as income: a one-off gain inside a figure called «normalizado». So an assumed zero of these lines is
never printed as a plain «0»: the bridge (D4) prints «no etiquetado», the fixed text of A6 says what it
means, and the engine looks for what it may be missing.

**Possible adjustments the mapping does not read.** For each year the engine lists the stored facts of the
filing that no chart line reads and whose concept name contains `Impairment`, `Disposal`, `GainLoss`
together with `Sale`, or `Discontinued`, leaving out the concepts of Part B's «never a candidate» list. If
there is one and the matching term of A1 is an assumed zero, the figure of that year carries the flag J and
the note `possible_untagged_adjustment:<concept>`, sentence: «La empresa etiqueta {concept} con un concepto
que el motor no lee: el FCF normalizado de {year} puede incluir una plusvalía o un deterioro sin corregir.»
The sentence with the concept and the year is built by `reasons.judgement_sentence`; the note the figure
carries has no parameter, as every note head, and the registry holds its static form («la empresa etiqueta un
concepto que el motor no lee y que puede ser una plusvalía o un deterioro: el FCF normalizado de ese año puede
incluirlo sin corregir»). Extension concepts are scanned too (the case the acceptance names); a local name is
read only if it is made of letters, digits and `_` and is at most 200 characters long (a longer one is a third
party's text echoed in every note), and a fact whose unit is a ratio or a count is skipped. (amended 2026-12-09, decision 0015)
The plan confirms that the stored facts are reachable where the figure is built (`valor override` already
reads them by concept); if they are not without a new reading of the store, this rule is cut by a ruling,
the bridge label and the A6 sentence stay, and the rule goes to `docs/PENDIENTES.md`.

The two disposal lines are different assets and are both subtracted. `disposal_gains_investments` is a
judgement line (flag J): what a filer calls an investment may be a business it sold once (Walmart 2021, a
loss of 8 401) or, in a company that holds client money, the securities of its float, whose gains are its
ordinary income. Under IFRS the line has no candidate. The only fixture that tags
`GainsLossesOnDisposalsOfInvestments` is Pluxee 2024, 66 millions, and they are not a gain (read on
2026-12-06 in the extract of its annual report). Its cash flow statement prints them in the investing
section, as a footnote of «(Acquisitions)/Disposals of non-current financial assets and investments in
companies accounted for using the equity method»: «Including 66 million euros in Fiscal 2024 in relation
with the disposal of ePassi investment». The revaluation of that stake went through other comprehensive
income in 2023, never through profit. Subtracting them would take out of the figure money that was never
in it (39 instead of 105). So the concept is not read. It is not in the «never a candidate» list of Part B
either, so the rule above sees it, with `disposal_gains_investments` as its term: Pluxee 2024 is 105 with
the flag J and the note `possible_untagged_adjustment:GainsLossesOnDisposalsOfInvestments` (105 without
them if that rule is cut). The cost: an IFRS filer with a real gain on the sale of an investment keeps it
inside the figure of that year, flagged and not subtracted; what the profit holds from the sale of a
non-current asset is still read from the cash-flow adjustment of `disposal_gains_assets`. Where a filer
tags a gain in both lines for the same sale the figure is lower than it should be, never higher; a loss
tagged in both would raise it.

**A year with discontinued operations.** The result of discontinued operations already holds that
business's depreciation, its impairment on reclassification and the gain or loss on its sale, while
`da_total`, the impairment lines, the disposal lines and the capex are read for the whole group or for the
continuing operations only, as each filer chooses (`discontinued.REASON` says it today for other ratios).
Taking the discontinued result out and adding those back counts the same money twice. A continuing profit of
100 and a discontinued result of −40 (an operating profit of 10 after 20 of depreciation, and an impairment
of 50) give 60 + 20 + 50 + 40 = 170 by the table above, against 100. The engine cannot split them offline,
so in a year whose `discontinued_ops` is not zero:

- `disposal_gains_investments` is not read (the sale of the business is inside the discontinued result);
- the four figures of A2 carry the flag J and the note `discontinued_ops_year`, sentence: «hay operaciones
  interrumpidas en el año: su resultado sale del FCF normalizado, pero las amortizaciones, los deterioros y
  el capex del año pueden incluirlas; la cifra de ese año no es fiable sin leer la nota» (a note has no
  parameter; the year is the year of the figure that carries it); (amended 2026-12-09, decision 0015)
- the year stays in the range of C3, with its note.

The US mapping reads `discontinued_ops` from a consolidated concept first and from one attributable to the
parent second; the second is subtracted from a consolidated profit, and the J of this rule covers it. No
fixture has a figure in a discontinued year (Unilever 2023–2025 has the result, 503, 330 and 3 798, and no
figure), so the rule is tested on a hand-made world.

**Why the consolidated profit and not the attributable one.** The yield divides by the engine's enterprise
value, and both the adjusted and the conservative EV *add the minorities' equity* (`market.adjusted_ev`,
`market.conservative_ev`). A flow without the minorities' profit over a value that includes their share
would be understated. So the minorities' profit is not subtracted. (In the conversation it was: that was
right against the market cap, not against this EV.)

**Why the profit after interest over an EV net of debt and of cash.** It is inconsistent, and the direction
depends on the company: with net debt the yield comes out lower than the unlevered one (the prudent side);
with net cash (Apple, Inditex) it comes out higher, because the profit holds the interest earned on a cash
that the EV already subtracts. Josemi's formula is over the EV (parent spec, «FCF yield on adjusted EV»). It
is kept and said in the annex, once, in a fixed sentence that gives both directions.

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

Three new chart lines: `impairments` (the filer's wide figure, net of reversals, as it adds it back),
`impairment_goodwill` and `impairment_intangibles` (intangible assets other than goodwill).

**Scope.** All three are impairments of *non-current, non-financial assets*: property, plant and equipment,
right-of-use assets, intangibles, goodwill and assets held for sale. A write-down of inventories, a credit
loss on receivables or contract assets and a fair-value or impairment loss on financial instruments are
**not** impairments here and are never added back. They are losses of the business, and since the figure
does not read the change in working capital, adding one back would make it vanish for good (Micron wrote
down 1 831 millions of inventories in 2023: they stay in its figure of −5 708). A concept that by its
definition can hold any asset (US `AssetImpairmentCharges`: «includes, but is not limited to, losses from
tangible assets, intangible assets and goodwill»; the IFRS concepts for every impairment loss in profit or
loss) enters only as a judgement candidate, so its figure carries J.

The amount added back in year `y`:

1. If `da_total` was read from a concept that already holds the impairments (IFRS
   `DepreciationAmortisationAndImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, today a J
   candidate of `da_total`; Pluxee): **nothing more is added**, whatever else is tagged, note
   `impairments_inside_da`.
2. Otherwise, of the three lines (each through `g.opt`), those with an amount other than zero:
   - none: zero;
   - one: that amount (it can be negative: a net reversal, Inditex 2020, lowers the figure);
   - several, all positive: **the largest**, flag J, note `impairments_largest_of_several`;
   - several, one of them negative (a reversal): the wide line `impairments` alone, flag J, note
     `impairments_wide_line_only`; if the wide line is not among them, a gap with the reason
     `impairments_mixed_signs` (a reversal and a charge in two narrow lines cannot be offset offline). The
     wide line alone is also taken when every amount is negative (impairments −223 and intangibles −100
     give −223). (amended 2026-12-09, decision 0015)

Filers tag these concepts side by side and nothing in the data says whether one holds another (Coca-Cola
2024: 63, 886 and 6). The sum would count a charge twice wherever they are nested; the largest never does,
and what it leaves out stays in the profit as a cost. With positive amounts it errs towards the lower figure;
with a reversal among them «the largest» would drop the reversal and err upwards, hence the third case.

**The note when they recur.** If the amount of this section is above zero in three or more of the last five
stored years, the figure of the last year carries the note `impairments_recur` with this sentence: «hay
deterioros en tres o más de los últimos 5 ejercicios: sumarlos de vuelta, como hace el FCF normalizado,
favorece a una empresa que compra caro de forma habitual» (a note has no parameter, so the sentence does not
carry the count). (amended 2026-12-09, decision 0015)

This note is what is left of the condition «only if they do not recur every year» of the conversation: the
engine does not keep a recurring impairment inside the figure, it adds it back and says so. Under rule 1 the
amount of this section is zero, so the note cannot appear there; `impairments_inside_da` stands in its place.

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
rent disappears from every FCF. From this plan on, for a company that reports under IFRS and a fiscal year
that ends on or after 2019-12-31, **a lease principal that is not tagged is a
gap**, reason `missing_input:lease_principal_paid@{y}(not_tagged_ifrs_filer)`, with or without lease
liabilities on the tagged balance sheet. Its Spanish sentence names the remedy: «La empresa presenta sus
cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos: no se supone cero. Si lo etiqueta
con un concepto propio, `valor override` lo asigna a la partida; si no lo etiqueta de ninguna forma, el
hueco se queda.»

«Reports under IFRS» is a fact of the company, taken from what the engine already knows of its filings (the
taxonomy they use, as the basis register does), **not** from the concept of one line: a profit that is
derived, missing or in another currency has no concept, and a rule keyed on it would let the silent zero
back in (Diageo's 20-F: no profit in 2023–2025 and a lease principal of 0). The gap has no exit for a filer
that tags its principal in no way (Diageo in ESEF) or inside a wider financing line, and none for an IFRS
filer with no leases at all; both go to `docs/PENDIENTES.md`, beside the open question on filling a
`not_tagged` line from the PDF.

This changes figures that exist today: the simple FCF and the lease principal of Unilever (ESEF) in
2021–2025 become gaps (they ignored 300 to 500 millions a year), and Diageo's lease principal too, in ESEF
and in the 20-F of 2023–2025 (zeros today).
The plan lists every fixture cell that changes before it changes one, and each is re-pinned as a gap with
this reason. A year read from a PDF carries no concept: the plan reads what the PDF path does today with a
lease principal whose label it does not recognise, applies the same rule if it is a silent zero, and records
it as a ruling. The plan also reads the basis register (`basis.py`, the `ifrs16` event) and rules on whether
the company's own adoption event should stand in for the date.

**The floor of the maintenance capex.** `capex.capex_floor` is half of the depreciation of property, plant
and equipment; where `dep_ppe` is not tagged it is half of `da_total` less the amortisations it can see, the
right-of-use depreciation among them. When `dep_rou` is not tagged either (an assumed zero) in a year in
which the company has leases on its balance sheet or reports under IFRS from 2019 on, that floor holds half
of the right-of-use depreciation, and where the floor binds the rent is charged again (Unilever's 20-F:
`assumed_zero:dep_rou` and `floor_from_da_total` in 2019–2025, `floor_binds` in 2021 and 2022). The estimate
is not changed and no figure of today moves; the floor of such a year gains the note `floor_includes_rou`,
beside the J it already has, sentence: «el suelo del capex de mantenimiento se calcula sobre una
amortización que incluye la de los derechos de uso: puede cargar parte del alquiler dos veces y dejar la
cifra más baja». The note also arrives in a year where the floor does not bind and on the before-leases
variants, where the rent cannot be charged twice (Unilever's 20-F 2019, 2020 and 2023–2025 and Walmart
2018–2019): the sentence says «puede», and narrowing the note to `binding == "floor"` would be a design
change. (amended 2026-12-09, decision 0015) It errs towards the lower figure, and it is the one stated exception to the title of this
section.

**Acceptance test of this section (the bar).** One business written twice, over eleven years (a year 0 and
ten of contract): a bar with revenue of 1 000 a year and equipment of 200, depreciated at 20 a year and
replaced with 20 of capex a year, which pays 100 a year of rent on a ten-year contract at 5 %, no tax.
`revenue`, `dep_ppe`, `ppe_net`, `capex_ppe` and `da_total` are tagged in both worlds. The IFRS 16 world
also tags `dep_rou`, the lease liabilities and the principal paid (right of use 772, straight-line
depreciation, interest by the constant-instalment method); the US world has one operating-lease expense of
100 a year. In each of the ten contract years `fcf_normalised` must be **a figure, not a gap, and the same
figure** in the two worlds, although the profit differs in every year (116 of lease expense in year 1 and 82
in year 10 under IFRS 16); the same for `fcf_normalised_total_capex`. A third world, IFRS with neither
`dep_ppe` nor `dep_rou` tagged, pins the note `floor_includes_rou` and the figure that floor gives. (Without
the equipment the maintenance capex is not meaningful, the figure is empty in both worlds and «the same
figure» proves nothing.)

### A6. What the engine cannot see, said once

The technical annex carries this fixed text (tested verbatim), after the formula:

«El FCF normalizado parte del beneficio contable y se fía de él: no corrige provisiones, cambios de valor
razonable, reestructuraciones ni rebajas de existencias o de clientes, ni el efecto fiscal de lo que quita (un
deterioro deducible deja su ahorro fiscal en la cifra). Solo quita lo que la empresa etiqueta con un concepto
estándar: una plusvalía sin esa etiqueta se queda dentro. Va después de intereses y se compara con un valor de
empresa neto de deuda y de caja: con deuda la rentabilidad sale algo más baja que sin ella, y con caja neta
algo más alta, porque cuenta intereses de una caja ya descontada. El capex de mantenimiento es una estimación.
El contraste es el FCF de caja, del estado de flujos de efectivo. Cada fila lleva el signo con el que entra en
la suma: una plusvalía resta y una pérdida por una venta suma.»

## Part B — The chart

Seven new lines, 89 → 96, chart version `2026.3` → `2026.4`, both mapping versions bumped.

| Line | Statement | Stored sign | Starting candidates (IFRS) | Starting candidates (US GAAP) |
|---|---|---|---|---|
| `impairments` | cf | + = charge | `AdjustmentsForImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss` (Inditex), `ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss`, `ImpairmentLoss` (Unilever 20-F) | `AssetImpairmentCharges` (Coca-Cola), `OtherAssetImpairmentCharges` (Micron) |
| `impairment_goodwill` | cf | + = charge | `ImpairmentLossRecognisedInProfitOrLossGoodwill` | `GoodwillImpairmentLoss` |
| `impairment_intangibles` | cf | + = charge | `ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill` | `ImpairmentOfIntangibleAssetsExcludingGoodwill` (Coca-Cola) |
| `disposal_gains_assets` | cf | + = gain | `AdjustmentsForLossesGainsOnDisposalOfNoncurrentAssets` (sign −1; Pluxee), `GainsLossesOnDisposalsOfNoncurrentAssets`, `GainsLossesOnDisposalsOfPropertyPlantAndEquipment` | `GainLossOnDispositionOfAssets` (Micron), `GainLossOnSaleOfPropertyPlantEquipment`, `GainLossOnSaleOfOtherAssets` (Coca-Cola) |
| `disposal_gains_investments` | cf | + = gain | none (`GainsLossesOnDisposalsOfInvestments` is not read: A1) | `GainLossOnSaleOfBusiness` (Walmart: −8 401 in 2021, a loss), `GainLossOnSaleOfEquityInvestments` |
| `associates_dividends` | cf | + = received | `DividendsReceivedFromAssociatesClassifiedAsInvestingActivities`, `DividendsReceivedFromJointVenturesClassifiedAsInvestingActivities`, `DividendsReceivedFromInvestmentsAccountedForUsingEquityMethodClassifiedAsInvestingActivities`, and their operating-activities twins where the taxonomy has them | `ProceedsFromEquityMethodInvestmentDividendsOrDistributions` |
| `associates_undistributed` | cf | + = result above the dividends | `AdjustmentsForUndistributedProfitsOfInvestmentsAccountedForUsingEquityMethod` (Inditex), `AdjustmentsForUndistributedProfitsOfAssociates` | `IncomeLossFromEquityMethodInvestmentsNetOfDividendsOrDistributions` (Coca-Cola) |

Every candidate of `disposal_gains_investments`, and every candidate of `impairments` whose definition does
not restrict it to non-current non-financial assets, enters with `judgement = true` (A1, A3).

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
- a write-down of inventories (`InventoryWriteDown`, Micron 2023), a credit loss on receivables or contract
  assets, and a fair-value or impairment loss on financial instruments: losses of the business (A3, «Scope»);
- `GainLossOnSaleOfAccountsReceivable`: the cost of factoring, not a disposal;
- the concepts for all dividends received (A4);
- for the name scan of A1 only, whatever is not a result of the year, by the words `Proceeds`, `TaxEffect`,
  `TaxRateEffect`, `TaxExpense`, `AttributableTo` (except `IncludingPortionAttributableTo`, a total),
  `ComprehensiveIncome`, `CashCashEquivalents`, `IncreaseDecreaseThrough`, `NonControllingInterests` (a
  transaction with the minorities is equity), `TaxPaid` (a cash payment, not a result) and, for the fair value
  and the realised result of the financial instruments, `Derivative`, `OtherThanTemporaryImpairment`,
  `AvailableForSale`, `DebtSecurities` and `MarketableSecurities`. Diageo's recycled exchange differences on
  disposals (`ExchangeGainLossRecycled…InRespectOfDisposals`) stay flagged: they are part of the disposal
  result. `GainLossOnSaleOfSecuritiesNet` also stays a hint. (amended 2026-12-09, decision 0015)

Rules for the plan:

- The lists are a start, written from the fixtures and from memory of the taxonomies: **a name in the table
  is not proof that the concept exists**. Each concept is checked against the frozen fixtures, and against
  the taxonomy files they carry where the repo reads them, before it enters a mapping: its period type, its sign (a concept named «adjustments for
  losses (gains)» is positive for a loss and enters with `sign = -1`) and its scope. **A concept whose sign
  or scope cannot be settled is left out, not guessed**; a wider or narrower concept enters as a judgement
  candidate (`judgement = true`) with a comment that says what it holds, as the mappings do today.
- The fixtures do not carry the definitions of the IFRS concepts. Whether the wide IFRS impairment concepts
  hold inventories and receivables, and whether Inditex's −223 of 2020 is the reversal of an inventory
  provision, is checked in the taxonomy; until it is, they are judgement candidates.
- A concept belongs to one line only.
- A company that tags these items with its own extension gets zeros or gaps by the rules of Part A, and the
  note `possible_untagged_adjustment` of A1 where the name gives it away. `valor override` already maps an
  extension concept to a chart line; nothing else is built for it.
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
  The result row is `fcf_normalised` where it has a figure; otherwise the first twin of A2 that has one (also
  when `fcf_normalised` is not meaningful because the maintenance capex is, D1), and the row says which. It is what the annex prints (D4), so that the figure can be followed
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

The judged window stops moving the headline. It used to choose the mean that the first page showed for a
cyclical (parent spec; `SKILL.md`, «For a cyclical, choose the FCF window (at least 7 years)»). Now the
headline of a cyclical is the figure of its last year, as for any company, and the window widens the range of
C3 and marks the first-page row (D1). Micron's last year is 89 703 after 12 751 and −5 708 three years
before: the range is what tells the reader.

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

For the third link of D1, two more keys on the last stored fiscal year, with the flows and the pairing of
Plan 8's simple yields: `fcf_simple_yield_adjusted_year` and `fcf_simple_yield_conservative_year`, and their
own-cash twins. They have the range too.

**The range.** For the adjusted and the conservative yield of both flows (`fcf_normalised_yield_adjusted`,
`fcf_normalised_yield_conservative`, `fcf_normalised_total_capex_yield_adjusted`,
`fcf_normalised_total_capex_yield_conservative`, and their own-cash twins) two more cells each, `…_range_low`
and `…_range_high`: the lowest and the highest of *the yearly flow of each of the last five stored fiscal years
over today's EV*, each naming its year in `detail.fiscal_year` and the years used in `detail.years_used`. When
the analysis was run with `--fcf-window N` (a cyclical; N is 7 or more) the range runs over the last N stored
years instead of five, and `detail.window` holds N. A year whose flow is a gap is left out and the label says how many
were used; with fewer than three years there is no range (a gap, reason `insufficient_history`). It is a
range, not a mean: it shows how much one year can mislead, and it is the only answer this plan gives to the
cycle.

The cash yields of today (`fcf_yield_*_{last5,full,judgement}`, the simple ones and their own-cash twins)
keep their keys and formulas.

### C4. The contrast

New top-level block `fcf_contrast`, a comparison of like with like:

- the pair (`fcf`, `fcf_normalised`) when at least three of the last five stored fiscal years have both;
- otherwise the pair (`capex.fcf_simple_flow`, `fcf_normalised_total_capex`), both with the whole capex and
  neither charging the lease principal in a `leases_inside_debt` year, when at least three years have both
  (Pluxee);
- otherwise no contrast (`fcf_contrast` is `null`; Inditex).

It holds `pair` (which of the two) and two windows, `last5` and `last3` (the last five and the last three
stored fiscal years). Each window holds `years` (the years of the window in which **both** figures of the
pair have a value), `cash` and `normalised` (the sums over exactly those years), `ratio` = cash / normalised
(`not_meaningful` when the normalised sum is not positive) and `apart`, true when `ratio` is below 0,80 or
above 1,25 or is not meaningful. `last3` is `null` with fewer than two such years. Sums over several years,
because in one year the working capital alone separates the two; two windows, because five years can hide a
recent break.

`fcf_contrast.apart` is true when either window is apart, and `fcf_contrast.shown` names the window the
reports print: `last5` when it is apart or when neither is, `last3` when only it is.

On the probe's figures: Coca-Cola is apart by `last3` only (92 % and 72 %), Walmart by both (133 % and
139 %), Pluxee by both (its three years, 195 %); Apple (102 % and 101 %) and Micron (95 % and 96 %) are not.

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
de caja» where they stand in for the cash figure (the notes of the simple yields of the market table,
`SIMPLE_FCF_NOTE`) and «el FCF normalizado» where they stand in for the normalised one (the third link of D1,
`SIMPLE_YEAR_NOTE`). (amended 2026-12-09, decision 0015)

### D1. Key figures (first page)

Each of the two yield rows of `keyfigures.key_rows` becomes a chain; Plan 8's `choose` picks the first link
that has a figure and prints the fixed footnote of a fallback. Plan 8's rule 3 stands: a first link that is
*not meaningful* because of the yield's own denominator (an EV that is not positive) shows «—» with its
reason and no fallback. One case is added: a first link that is not meaningful only because the maintenance
capex is (an `input_not_meaningful` reason whose first culprit is one of `maintenance_capex`, `capex_floor`,
`growth_capex` or `growth_capex_intangibles`, the closed list `MAINTENANCE_CHAIN`: a depreciation that is not
positive, a negative capex) (amended 2026-12-09, decision 0015)
is treated as a gap, and the chain goes on to link 2 with its footnote. Today only a *gap* of the
maintenance capex (Pluxee's `note_only`) would reach the twin; without this case a company with no
depreciation of its own would show «—» although the twin has a figure.

Row over the adjusted EV:

1. «Rentabilidad FCF normalizado sobre VE ajustado ({year})» — `fcf_normalised_yield_adjusted`;
2. «Rentabilidad FCF normalizado con todo el capex sobre VE ajustado ({year})» —
   `fcf_normalised_total_capex_yield_adjusted`, footnote: «FCF normalizado con todo el capex = el mismo
   cálculo restando todo el capex en lugar del de mantenimiento, que no se puede estimar ({why}): es una
   cifra más baja que el FCF normalizado.»;
3. «Rentabilidad FCF simple sobre VE ajustado ({year})» — `fcf_simple_yield_adjusted_year` (C3), with the
   footnote of the simple FCF that says it is shown because the FCF normalizado is not available ({why})
   (`SIMPLE_YEAR_NOTE`; Plan 8's note says «el FCF de caja» and stays in the market table). It is the simple
   FCF of the last fiscal year, not Plan 8's five-year mean: no mean reaches the first page. The means stay in
   the market table (D3). (amended 2026-12-09, decision 0015)

Row over the conservative EV: `fcf_normalised_yield_conservative`, then
`fcf_normalised_total_capex_yield_conservative` with the same footnote, then
`fcf_simple_yield_conservative_year`.

When the range of the link shown exists, the cell carries it: «6,1 % (entre 3,9 % y 7,2 % en 2020-2024)».
The years are written with a hyphen, as in every other report, and each end of the range is printed bare,
without marks or footnote references (the figure before them keeps its own, and the market table holds both
ends in full). (amended 2026-12-09, decision 0015)
For a company analysed with `--fcf-window`, the row also carries the fixed footnote «Empresa analizada como
cíclica: la rentabilidad es la de un solo ejercicio y el rango cubre los {n} últimos.» `{n}` is the number
of years of the range shown on that row (its `years_used`), not the window asked for: a history shorter than
the window gives a shorter range, and the sentence says the years it covers; a row that shows no range
keeps the window asked for.

What the fixtures show: Apple, Coca-Cola, Walmart and Micron, link 1 in both rows; Pluxee, link 2 in both;
Inditex, no link with a figure in the adjusted row (its lease principal is a gap: «—» with that reason) and
link 2 in the conservative row, whose flow is before leases. No IFRS fixture reaches link 1; widening
`da_total` (in `docs/PENDIENTES.md`) is what would change that.

With client funds and own cash recorded, the basis suffixes and twin rows of Plan 8 apply to these rows as
they do to today's.

When `fcf_contrast.apart` is true, one line under the key figures, on the window `fcf_contrast.shown`. For
the first pair: «Aviso: en {years} el
FCF de caja suma {cash} y el FCF normalizado {normalised} ({ratio} %). El FCF normalizado parte del beneficio
contable; una diferencia así pide mirar el capital circulante, la retribución en acciones y los impuestos
diferidos.» For the second pair the two names are «el FCF simple» and «el FCF normalizado con todo el capex».
When the company holds client funds the line ends with Plan 8's sentence on the cash from operations and the
float (`CFO_CLIENT_FUNDS_NOTE`).

### D2. The cash table (`metrics_cash`) and the growth table

The four rows of A2 go first, then the cash family with its new labels. On these four rows the assumed zeros
that are terms of the bridge are not listed by name: they collapse into one fixed footnote that points to the
bridge (`BRIDGE_ZEROS_NOTE`, built from `normalised.ADJUSTMENT_LINES`); the zeros that are not terms of the
bridge (the lease principal, the intangibles, `dep_rou`, the amortisations) stay listed by name. The market
table and the comparison list the untagged terms by name. (amended 2026-12-09, decision 0015) Under the table, always, the
contrast in one line, on the window `fcf_contrast.shown`: «En {years} el FCF de caja suma {cash} y el FCF normalizado {normalised}
({ratio} %).» (the names of the second pair when that is the one compared; without the percentage when it is
not meaningful; no line when there is no contrast).

### D3. The market table

First the new yields (C3) with the fiscal year in the label and the range row under the adjusted and the
conservative ones («Rango en 5 ejercicios: 3,9 % (2020) – 7,2 % (2023)»); then today's cash yields with
their new labels, all of them, as today.

The table is paged with the engine's `paged` at a portrait budget of 56 lines (`MARKET_BUDGET`): its heading
and a table of that height do not fit one page, so keeping them together cannot be honoured. When it fits one
block it is called `market`; when it does not, `market_1`, `market_2`…, and the template's
`{{valor-table:market}}` expands to the parts. (amended 2026-12-09, decision 0015)

### D4. The bridge, in the technical annex

One table, «Del beneficio al FCF normalizado», years in columns and the rows of `series.fcf_bridge` in the
order of the formula, with the marks and footnotes of any other table. A term that is an assumed zero (the
filer tags no such line) prints «no etiquetado», not «0». The capex row is labelled «Capex de mantenimiento»
(not «Capex»: the cash table's «Capex» is the whole capex), and in a year whose figure is one of the two
`_total_capex` twins its cell carries the footnote «este año, todo el capex». The lease principal row of a
filer under US GAAP whose principal is an assumed zero carries the footnote «arrendamientos operativos (US
GAAP): su coste ya resta en el beneficio y no hay principal que quitar», unless the figure already carries
`lease_principal_not_tagged` (finance leases whose principal is not tagged). The result row does not list the
`assumed_zero:` notes of the term rows. Under the table, the fixed text of A6. (amended 2026-12-09, decision 0015)

### D5. The comparison between companies (`compare`)

The three FCF yield rows and the row «FCF del año» **leave the comparison with their ids**
(`fcf_yield_adjusted`, `fcf_yield_with_leases`, `fcf_yield_conservative`, `fcf`): a key never changes
meaning. Four new rows take their place, with ids equal to the keys they read:
`fcf_normalised_yield_adjusted`, `fcf_normalised_yield_adjusted_with_leases`,
`fcf_normalised_yield_conservative` (labels «Rentabilidad FCF normalizado sobre VE ajustado» and so on) and
`fcf_normalised` («FCF normalizado del año»). They are not windowed rows: each cell says its fiscal year,
`WINDOWED` keeps only the average ROIC and the comparison's fixed note is corrected to say so. The
comparison shows no cash yield and no range, and it does not fall back to the twin with the whole capex: a
row holds the same figure for every company, so a company without it (Pluxee) shows a gap with its reason.

### D6. The skill and the template

- `SKILL.md`: one paragraph that defines the «FCF normalizado» for the agents, the rule that the prose calls
  «FCF normalizado» only this figure and never a mean, and that a note which leans on it must say what the
  contrast line says when `fcf_contrast.apart` is true. The lines on `--fcf-window` say what it does now: it
  widens the range beside the yield and marks the first-page row of a cyclical, and it still sets the window
  of the cash FCF means; it no longer chooses the headline. Coca-Cola is not used as the example of the
  figure until its cash-flow statements of 2024 and 2025 have been read.
- Template and contract: the version after Plan 8's; the technical annex gains the bridge table and the
  fixed text.

## Changes to the parent spec

- **«FCF (per year)»** becomes «Cash FCF (per year)», same formula, shown as the contrast.
- **«Normalised FCF»** is replaced by Part A. The means over five years, the full period and the judgement
  window remain as «means of the cash FCF».
- **«FCF yield on adjusted EV»**: the headline is `fcf_normalised` of the last fiscal year over the adjusted
  EV, in the same consistent pairs with the leases; the competition table uses those.
- **«For a cyclical, the skill may pass `--fcf-window N`»**: the window no longer sets the headline yield. It
  sets the range printed beside it and, as before, the window of the cash FCF means (C2, C3, D1).
- The chart has 96 lines.
- **Lease principal**: an IFRS filer that does not tag it has a gap, not a zero (A5).
- **The comparison between companies** drops its four cash FCF rows and gains four on the new figure (D5).

## Errors

No new command and no new error of the command line. New note and reason heads, each with its family and its
Spanish sentence pinned in the reasons registry tests: `impairments_inside_da`,
`impairments_largest_of_several`, `impairments_recur`, `associates_dividends_not_tagged`,
`associates_share_not_tagged`, `impairments_wide_line_only` (a note), `impairments_mixed_signs` (a gap reason), (amended 2026-12-09, decision 0015)
`possible_untagged_adjustment`, `discontinued_ops_year`, `floor_includes_rou`, and the lease reason
`not_tagged_ifrs_filer`. The seven new
lines and the new figure names have Spanish names, so no raw id reaches a page (Plan 8, C1).

## Testing

- Every row of A1 and every rule of A3, A4 and A5 with a hand-made world and a hand-computed figure; every
  branch with a mutation row killed by an assertion, as in Plans 6 to 8.
- The bar of A5: eleven years, the two regimes and the third world; a figure, not a gap, in every contract
  year.
- A hand-made world with a discontinued year (a loss and an impairment inside the discontinued result, the
  sale also tagged as the disposal of a business): `disposal_gains_investments` is not read, and the J and
  the note are on the four figures.
- A3 with mixed signs: the wide line alone; the gap when the wide line is absent.
- Micron 2023: the inventory write-down of 1 831 is not added back.
- The contrast: Coca-Cola is apart by the last three years and not by five; Apple and Micron are not apart.
- `choose`: a maintenance capex that is not meaningful goes on to the twin; a denominator that is not
  meaningful does not.
- The bridge prints «no etiquetado» for an assumed zero. The note `possible_untagged_adjustment` appears on
  a hand-made world with an extension concept and stays silent for a concept of the never-candidate list.
- The frozen fixtures: for each company of «Measured on the frozen data» the figure of each year, computed
  by hand from the printed statements, pinned in a golden test (at least Apple, Coca-Cola, Walmart, Micron,
  Pluxee and Inditex), with the bridge rows. Coca-Cola pins rule 1 of A4 and the largest-of-several of A3;
  Pluxee pins `impairments_inside_da`, the sign of the disposal adjustment of 2024 and its 66 millions left
  unread with their note; Walmart pins a loss on a
  disposal added back; Micron pins a year inside the debt.
- The tightened lease rule: Unilever (ESEF) 2021–2025 is a gap with the new reason, and with an override
  that maps its extension concept the principal is read and the gap closes; Diageo's 20-F of 2023–2025,
  whose profit has no concept, is a gap too.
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
2. The bar test passes, with a figure in every contract year.
3. On the frozen data, the table of «Measured on the frozen data» is reproduced by the engine, cell by cell,
   or the difference is explained by a ruling in the ledger that names the printed statement.
4. Pluxee, frozen data, own cash recorded as in Plan 8's tests: the first page shows «Rentabilidad FCF
   normalizado con todo el capex sobre VE ajustado (2026)» with its footnote, on a flow of 202 millions (not
   the simple FCF of 324 nor a mean), with the range of 2024–2026 in the cell and the contrast warning with
   the sentence on the float under the key figures.
5. Coca-Cola, frozen data: the contrast warning is on the first page, on 2023–2025; Apple and Micron have
   none.
6. In the tables of every fixture no row is labelled «FCF» alone, no label or sentence calls a mean
   «normalizado» and no mean is on the first page.
7. Then, and only then, Plan 8's paid Pluxee note is launched (its own cap and notice).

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

Departures from the formula as it was said in the conversation, found by the review of 2026-12-06:

11. **«Only if they do not recur every year» is not applied.** Every tagged impairment is added back, also
    one that recurs, and the note `impairments_recur` says so (A3). The engine cannot judge recurrence
    beyond counting years.
12. **The items leave before tax, not net of tax** (A6, «What this plan does not do»). A deductible
    impairment leaves its tax saving inside the figure of that year; a taxed gain leaves its tax as a cost.
13. **Deferred taxes are never adjusted, not even «structural» ones**: the engine cannot tell which are.
14. **«Asset disposals» includes disposals of businesses and investments**, as a judgement line (A1), read
    under US GAAP only. The IFRS concept is not read: Pluxee 2024 tags with it the 66 millions it received
    for a stake (read in its printed statements on 2026-12-06), so that year is 105 and not 39, with a note.
15. **«Impairments» means non-current non-financial assets.** A write-down of inventories or receivables
    stays in the profit as a cost (A3; Micron 2023, 1 831 millions).
16. **A year with discontinued operations** keeps its figure, with J and a sentence that says it is not
    reliable without reading the note, and the disposal of businesses is not read in it (A1). The other
    way was to start from the profit of the continuing operations where it is tagged.
17. **The window of a cyclical no longer sets the headline.** It widens the range beside a one-year figure
    (C2, C3). Micron's headline would be the yield of its peak year, with the range beside it.
18. **The third link of the first page is the simple FCF of the last year**, not Plan 8's five-year mean
    (D1): a noisier cash figure, with its range, instead of a mean.
19. **The contrast looks at two windows**, five years and the last three (C4), so that it warns in
    Coca-Cola.
20. **The comparison between companies shows a gap, not the twin**, for a company without the figure
    (Pluxee), and its four FCF rows get new ids (D5).
21. **The output key `normalised_fcf` is renamed `fcf_cash_means`** (C2); whatever reads it by name breaks
    until it follows.
