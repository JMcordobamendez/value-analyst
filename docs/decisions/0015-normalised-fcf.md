# 0015 — The normalised FCF

Date: 2026-12-06 to 2026-12-09 (Plan 9, Tasks 1 to 20; code merged into `main` on 2026-12-09, `ec17b50` to
`be14703`, fast-forward, local). This file says what the «FCF normalizado» is and why it is built from the profit
(section 1), what the engine measured on the frozen data (2), on the stored companies (3) and against the seven
criteria of acceptance (4), how it was deployed (5), every ruling of the controller that changed the spec or the
plan while it ran, with its reason and its cost, and where the plan's own predictions were false (6), and what the
figure changes in later plans (7). Dates are those of the measure; each measured fact names the command or the test
that produced it.

## 1. The formula

### What it is, and why

Josemi, 2026-12-06: «podría hacerse un cálculo llamado como FCF normalizado con: Flujo de caja operativo − capex
mantenimiento…», then, on the name: «no lo llames beneficio del propietario, llámalo FCF normalizado (la media de
los 5 años no me vale)», then «vale, pues implementa lo que hemos discutido como FCF normalizado». The formula is
his; every place where the spec adds to it or departs from it is listed under «Open decisions left to Josemi»
(21 of them) of `docs/superpowers/specs/2026-12-06-value-analyst-plan9-normalised-fcf-design.md`, and each is
taken as written unless he says otherwise.

Before this plan the engine's headline cash figure was «FCF» (cash from operations − lease principal −
maintenance capex) and what the reports showed first was its **mean over five years**. Both halves failed his
use:

- **A mean is not a normalisation.** It mixes years of a different business and lags. He wants a figure per
  year that is normal by construction, and said so: the mean of five years does not serve him.
- **Cash from operations is not normal in any single year.** It carries the swing of the working capital, the
  deferred taxes, the share-based pay added back as if it were not a cost and, in a company that holds client
  money, the movement of the float (in Pluxee the last one swamps everything else).

So the figure starts from the consolidated net profit, which already spreads those items over the years, and
undoes only what the accounts themselves mark as not being cash or not being the business. The headline cash
figure of every table, key figure, yield and comparison is this yearly figure; **nothing that is a mean is called
normalised** (the means keep their numbers and live under `fcf_cash_means`); today's figure stays beside it as
«FCF de caja», the check on a figure that trusts the accounting profit.

### The formula

All terms are for one fiscal year and are built with `calc`, so a missing input empties the result and names
itself.

> **FCF normalizado (year)** = consolidated net profit (including the minorities)
> + depreciation and amortisation
> + impairments of non-current, non-financial assets
> − gains (+ losses) on disposals of assets, of businesses and of investments (the last one, US GAAP only)
> − result of discontinued operations
> + dividends received from associates − their equity-method result
> − lease principal paid
> − maintenance capex

Four yearly figures in `series.cash`: `fcf_normalised`, `fcf_normalised_before_leases`,
`fcf_normalised_total_capex` and `fcf_normalised_total_capex_before_leases`; the last two take the whole capex
instead of the maintenance estimate, so they never exceed the first two and falling back to them never flatters.
`series.fcf_bridge` has one row per term, signed as it enters the sum, and the annex prints it («Del beneficio al
FCF normalizado»). The contrast `fcf_contrast` compares the cash figure with the normalised one over the last five
and the last three stored years, in the band 80 % to 125 %, for two pairs (`cash_vs_normalised` and
`simple_vs_total_capex`). The chart goes from version `2026.3` to `2026.4` (89 to 96 lines), the IFRS mapping
from `2026.6` to `2026.7`, the US mapping and the PDF labels to `2026.4`, the skill contract to `2026.8`.

**Not added back, on purpose:** share-based pay (a cost), the change in working capital, deferred taxes (not even
«structural» ones: the engine cannot tell which are), provisions, fair-value changes, restructuring charges,
write-downs of inventories and receivables (Micron wrote down 1 831 millions of inventories in 2023: they stay in
its −5 708). **No tax effect** of the items taken out: an impairment of 1 000 at 25 % lowers the profit by 750
and is added back as 1 000, so the figure is 250 too high that year; a taxed gain leaves its tax as a cost. The
annex says so, once, in fixed text.

The rules the spec fixes, as built: `da_total` read from a concept that already holds the impairments adds
nothing more (`impairments_inside_da`); of several impairment concepts in one year the **largest** is added back
(no offline rule tells nesting from addition: Coca-Cola 2024 tags 63, 886 and 6), the wide line alone when one is
a reversal (`impairments_wide_line_only`; a gap `impairments_mixed_signs` if the wide line is missing); the
associates term takes the first rule that applies (undistributed result; result and dividends; result alone, with
`associates_dividends_not_tagged`; dividends alone, with `associates_share_not_tagged`); a year with discontinued
operations keeps its figure with J and `discontinued_ops_year`, and the disposal of businesses is not read in it;
an IFRS filer that does not tag its lease principal has a **gap**, not a zero, from a fiscal year ending on or
after 2019-12-31 (`not_tagged_ifrs_filer`); an extension concept whose name says impairment, disposal or
discontinued is listed as `possible_untagged_adjustment:<concept>` and puts J on the figure.

### Leases, charged exactly once in each regime

The lease cost is already in the profit. The principal is subtracted only because the depreciation of the
right-of-use assets is inside the D&A that the formula adds back. Under IFRS 16 the profit bears right-of-use
depreciation plus lease interest, the D&A add-back removes the depreciation and the principal puts the payment
back: the net charge of the year is the rent paid. Under US GAAP operating leases the profit bears one lease
cost that is neither in D&A nor in financing: nothing is added back and nothing subtracted. US finance leases
behave as IFRS 16 on those leases only. A year whose debt already holds the finance leases (Micron) does not
charge the principal a second time (`leases_inside_debt`). The bar test (one business written twice over eleven
years, a year 0 and ten of contract, with 100 a year of rent on a ten-year contract at 5 %) pins that
`fcf_normalised` is a figure, not a gap, and the same figure (280 in each contract year) in the two regimes
although the profit differs in every year (116 of lease expense in year 1 and 82 in year 10 under IFRS 16). A US
world with finance leases gives 280 too (`tests/test_fcf_normalised_bar.py`).

### Alternatives rejected

- **Keep the five-year mean as the headline.** Rejected by Josemi (above). The mean survives as the cash FCF
  mean, `fcf_cash_means` (the old `normalised_fcf` block, same content), and `--fcf-window` still sets it; the
  judged window no longer chooses the headline, it widens the range printed beside the yield.
- **Start from cash from operations and adjust it.** It is what the old figure did; the working capital, the
  deferred taxes, the SBC add-back and the client-funds float are inside it and no offline rule undoes them.
- **«Beneficio del propietario» as the name.** Refused by Josemi in so many words.
- **The profit attributable to the owners.** The yield divides by an enterprise value that adds the minorities'
  equity (`market.adjusted_ev`, `market.conservative_ev`); a flow without their profit over that value would be
  understated. The conversation had subtracted them; the spec does not (open decision 1).
- **The sum of the impairment concepts.** It counts a charge twice wherever they are nested; the largest never
  does and errs towards the lower figure.
- **All dividends received as the associates' dividends** (IFRS `DividendsReceived`, US
  `ProceedsFromDividendsReceived`): the dividends of plain financial investments are already income in the
  profit; adding them would count them twice.
- **Reading the IFRS `GainsLossesOnDisposalsOfInvestments`.** Pluxee 2024 tags with it the 66 millions it received
  for a stake (an investing inflow whose revaluation went through other comprehensive income): subtracting them
  would take out of the figure money that never was in it (39 instead of 105).
- **The profit of the continuing operations for a year with discontinued operations.** The engine cannot split
  the group's D&A, impairments and capex offline; the discontinued result leaves, the figure carries J and a
  sentence that says it is not reliable without reading the note.
- **Keeping «only if they do not recur every year».** The engine cannot judge recurrence beyond counting years;
  the figure adds back every tagged impairment and the note `impairments_recur` says it does when three of the
  last five stored years have one.
- **A normalisation of the cycle.** One year of a cyclical is one year; the range of the last five years (of the
  window asked for, with `--fcf-window`) beside the yield is the only answer.
- **Yield over the market cap, or with the interest added back.** The EV stays (parent spec); the annex says in
  one sentence that with debt the yield comes out lower and with net cash higher.
- **A zero for an untagged lease principal under IFRS.** It let the rent disappear (Unilever ESEF: 300 to 500
  millions a year) from every FCF; it is a gap with a sentence that names the remedy (`valor override`).
- **Showing the twin with the whole capex in the comparison.** A comparison row holds the same figure for every
  company, so a company without it (Pluxee) shows a gap.
- **Changing the meaning of an old key.** A figure computed differently gets a new key; the four cash rows of the
  comparison leave with their ids, the growth of the cash FCF is dropped.

Rejected during execution, with their rulings, are listed in section 6.

## 2. Measured on the frozen data

### The spec's table, cell by cell

The table of «Measured on the frozen data» of the spec is a probe of 2026-12-06 (frozen fixtures, no network, a
first candidate formula outside the engine). Task 17 (2026-12-08) pins each cell, recomputed by hand from the
printed statements and not copied from the engine, in `tests/test_fcf_normalised_golden.py`; the four SEC
companies, Unilever and Diageo (20-F) and the two ESEF ones without Pluxee are loaded by the command line
(`valor fetch` and `valor metrics` from the frozen cache), Pluxee by its own harness. Task 17's reviewer re-derived
every pinned cell from the raw company facts with a script of his own. **Every cell was reproduced on the first
run (31 tests passed); the differences are rounding of the probe's display only:**

| Company | Years | Figure by year (millions, pinned) |
|---|---|---|
| Apple | 2021–2025 | 101 214 · 103 258,522 · 97 555 · 96 628,628 · 113 964,968 |
| Coca-Cola | 2021–2025 | 8 723 · 9 358,5 · 9 106,214 · 8 281,987 · 11 505,556 |
| Walmart | 2022–2026 | 13 470,119 · 11 159,481 · 12 687,243 · 14 026,768 · 14 845,299 |
| Micron | 2022–2026 | 7 497,144 · −5 708 · 4 660 · 12 751 · 89 703 |
| Pluxee (whole capex) | 2024–2026 | 105 · 223 · 202 (before leases 115 · 236 · 218) |
| Inditex (before leases, whole capex) | 2021–2025 | 5 018 · 5 606 · 6 516 · 6 319 · 6 689 |
| Unilever, Diageo (20-F) | 2020 | 6 452 · 2 237 |

The probe's table has 103 259 for Apple 2022 and 9 359 for Coca-Cola 2022: the first is 103 258,522 rounded, the
second is 9 358,5 rounded half up. Coca-Cola's bridge for 2024 is profit 10 649, amortisation 1 075, impairments
886, gains −1 737, associates −802 and maintenance capex −1 789,013: 8 281,987. The cash FCF of Coca-Cola
(2021–2025: 11 994 · 10 455,5 · 10 339,214 · 5 015,987 · 5 480,556) and of Walmart (2022–2026: 12 620,119 ·
17 763,481 · 20 290,243 · 17 339,768 · 19 937,299) is also pinned, derived by the reviewer's script from the 10-K
facts. The maintenance capex is the engine's Greenwald estimate on its own `revenue` line, reproduced
independently to less than 0,0006.

Before Task 17, Task 5's reviewer reproduced the probe's table for Apple, Coca-Cola, Walmart, Micron, Pluxee,
Inditex, Unilever and Diageo, and checked the engine against an oracle written from the spec over 90 000
hand-made worlds times four variants (360 000 figures; value, J and E flags, notes, bridge keys, which figure the
bridge shows, row signs, rows adding up to the result): 0 discrepancies (commit `8fb21a4`).

Other pinned facts:

- **Contrast, Task 10** (last five and last three stored years, cash ÷ normalised): Apple 102,4 % and 100,9 %,
  Coca-Cola 92,1 % and 72,1 %, Walmart 132,9 % and 138,5 %, Micron 95,3 % and 96,2 %, Pluxee 194,9 % (1 033 against
  530, the simple FCF against the twin with the whole capex). Diageo, Unilever and Inditex have no contrast (no
  principal, no `da_total` or no maintenance capex; the causes are in the review of Task 10). These match the
  spec's probe.
- **Pluxee 2024 is 105, not 39**, with J and the note
  `possible_untagged_adjustment:GainsLossesOnDisposalsOfInvestments`: the 66 millions tagged with that concept are
  what it received for the stake, so the test pins that they are not read. The J was already there from `da` and
  the capex; the scan adds the note.
- **Micron 2023**: the inventory write-down of 1 831 is not added back (−5 708 stands).
- **Habitual impairments, `impairments_recur`**, on the last stored year of Coca-Cola (2025; 78, 57, 46, 886 and
  1 033 in 2021–2025), Micron (2026; 63, 101 and 9 in 2022, 2023 and 2025) and Inditex (2025; 51, 28, 24, 39 and
  13), and of none of Apple, Walmart, Pluxee, Diageo (20-F) or Unilever (ESEF); Unilever's 20-F would carry it but
  its last figure is a gap and a gap carries no notes (`test_the_note_of_habitual_impairments_is_on_the_last_year_of_the_companies_that_have_them`).
- **Diageo ESEF**: the figures of 2022–2026 are gaps `missing_input:da_total@<year>(not_tagged)` on the normalised
  figure and its whole-capex twin, pinned.

### Cells the engine does not reproduce

None. Two cells of the probe were never the engine's to reproduce, and both are said in the test:

- **Diageo's 20-F of 2020 is 2 237 and not the probe's 2 241.** The difference of 4 millions is `DividendsReceived`,
  which mixes the dividends of associates with those of other investments and which the mapping does not read (A4,
  rule 3). The spec's table already carries 2 237.
- **Micron 2021 is not pinned.** The 24 of gain on disposal was not read in print and the cash flow statement has
  no line of its own for it; the 59, 54 and 41 of 2024, 2023 and 2022 were read in the 10-K of fiscal 2024
  («(Gain) loss on disposition of property, plant, and equipment»), so a positive amount is a gain.

### Cells that changed outside the new keys

- **Kept keys.** `tests/test_fcf_keys_unchanged.py` pins the SHA-256 of nine groups of the answer of Apple and of
  Pluxee (`returns`, `cash`, `solidity`, `growth`, `per_share`, `averages`, `stability`, and, after the Task 17
  fix round, the old yields and `fcf_cash_means`), reduced to the value or the reason of each cell of each key that
  stays. The digests of the plan, read on the Plan 8 tree before its final fix, **are identical on `ec17b50` and
  on the branch** (Task 17, 2026-12-08, run on a temporary worktree of the base commit); the base and the head
  agree group by group for the nine groups, so no difference comes from outside this plan (plan doubt 32).
  Measured by the controller on copies, 2026-12-09, `VALOR_OFFLINE=1`: the series that already existed are
  identical cell by cell between main's engine and the branch's on LNG, EE, GLNG, NFE and VG (636, 318, 636, 530
  and 159 cells, 0 differences of value or reason).
- **Lease principal and simple FCF of Unilever ESEF 2021–2025** (6 632 · 5 573 · 7 991 · 7 905 · 6 759 millions
  before the plan) become gaps with `not_tagged_ifrs_filer`; Diageo ESEF and its 20-F of 2023–2025 likewise (zeros
  before). With an override of the extension
  `ul:PaymentOfLeaseLiabilitiesIncludingCapitalOnlyClassifiedAsFinancingActivities` to `lease_principal_paid` the
  gap closes and the line stores the 464 millions of 2021 (sign by the mapping; the simple FCF goes from 6 632 to
  6 168 with it; pinned).
- **Reasons moved with no change of value** in 23 cells of Diageo ESEF and 24 of Unilever ESEF: they were gaps and
  stay gaps, now citing the lease principal first. Unilever 20-F 2019–2025 and Walmart 2017–2019 change notes only
  (810 cells before and after: identical value, flags, reason and mark; the notes change in 45 cells).

### The first page of Pluxee

- Own cash recorded as in Plan 8's tests (`tests/test_pluxee_note.py`, a price of 20 euros): the row
  «Rentabilidad FCF normalizado con todo el capex sobre VE ajustado (2026)» reads **7,3 %** on a flow of **202
  millions** (not the simple FCF of 324, not a mean), with the range **3,8 %–8,0 %** over 2024–2026 and the
  contrast warning with the sentence on the float.
- Measured by the controller on 2026-12-09 on a copy of Plan 8's measurement data (Pluxee is not in the real
  store), `VALOR_OFFLINE=1`, at that run's own price and shares: **12,2 %** on the whole cash and **8,4 %** on the
  own cash, range 2024–2026, the note of why there is no maintenance capex, the contrast warning (simple FCF 1 033
  millions against 530, 195 %) and the sentence on the client money. The two sets of percentages are on different
  prices and are not comparable; each is the figure of its own run.
- Pluxee's market table with own cash paginates (`MARKET_BUDGET = 56`): `market_1` 51, `market_2` 56 and
  `market_3` 32 lines; `metrics_cash` 26, `metrics_solidity` 28, `fcf_bridge` 25, `compare` 39, 40 and 23. The PDF
  of all the tables (19 pages) passes `check-pdf`: ok, 0 findings, no `table_split`.
- Coca-Cola's warning on 2023–2025 (72 % over the last three years) and Walmart's (133 %, apart); none for Apple
  or Micron (Task 13, pinned in `tests/test_sec_note_figures.py`).

## 3. Stored companies

Measured by the controller on 2026-12-09 on copies of the real store (`VALOR_OFFLINE=1`, branch `feat/plan9-fcf`
at `16eb0df`; Pluxee, which is not in the real store, on a copy of Plan 8's measurement data):

| Company | Years with a figure | Gaps | Contrast | `possible_untagged` notes | Years with J |
|---|---|---|---|---|---|
| LNG | 11/12 | `insufficient_history:ppe_net@2013` | cash vs normalised, apart, last 3 | 11 (`GainLossOnSaleOfDerivatives`, every year) | 11 |
| EE | 0/6 | `net_profit` not tagged 2022–2025; `filing_missing` 2021; `insufficient_history` 2020 | none | 0 | 0 |
| GLNG | 0/12 | `capex_ppe` not tagged / `capex_zero_from_wide_concept` | none | 0 | 0 |
| NFE | 0/10 | `ppe_net` not tagged 2019–2024; `impairments` `filing_missing` 2017–2018 | simple vs whole capex, apart, last 5 | 0 | 0 |
| VG | 1/3 | `impairments` `filing_missing` 2024 / `insufficient_history` 2023 | — | 0 | 1 |
| PLX | 0/4 (with the whole capex: 3/4 = 105 · 223 · 202, with J) | `dep_ppe` `note_only` 2024–2026; `insufficient_history` 2023 | simple vs whole capex, apart, last 5 | 0 | 0 |
| CPAY | 11/12 | `insufficient_history:ppe_net@2013` | cash vs normalised, apart, last 3 | 2 (software impairments; both legitimate hints) | 11 |
| WEX | 11/12 | `insufficient_history:ppe_net@2013` | cash vs normalised, not apart, last 5 | 0 | 11 |
| EDEN | 0/7 | lease principal not tagged (IFRS 16) 2020–2025; `impairments` 2019 and 2021 | none | 0 | 0 |

(EDEN on the copy of the deliveries.) Before the `valor fetch`, LNG, EE, GLNG, NFE and VG were each `stale_data`
(chart `2026.3` → `2026.4`), and so were PLX, CPAY, WEX and EDEN: correct. The gaps are the companies' earlier data
(not regressions, as the cell-by-cell comparison above shows).

**Where the J comes from.** In WEX and CPAY it comes from the impairments term (a judgement candidate or
`impairments_largest_of_several`), as the spec says, not from the name scan of Task 7.

**LNG, the name scan, before and after the fix of the final review.** The first measure (Task 18, 2026-12-09, on
`16eb0df`) gave `possible_untagged_adjustment:GainLossOnSaleOfDerivatives` in all 11 years of LNG (term
`disposal_assets`), and so J in all 11. That is noise of the recognition by name: a settled derivative is a
fair-value or hedge result, which the spec leaves in the profit. Ruling (the controller, after the measure and
before the final fix dispatch): add `Derivative` to the never-words and keep the scan, because CPAY's two hints
(`CapitalizedComputerSoftwareImpairments1`, `ImpairedAssetsToBeDisposedOf…`) are real; cost if wrong: a
derivative line that hides a real sale stops warning. The fix is commit `b69f97c` (final review M1: `Derivative`,
`OtherThanTemporaryImpairment`, `AvailableForSale`, `DebtSecurities`, `MarketableSecurities` added to `NEVER_WORDS`,
with a parametric test over nine names and the Pluxee 2024 hint still listed). **After it, on the real store
(Task 19, 2026-12-09, `valor fetch` offline on the real folder, on `be14703`): LNG has 0 `possible_untagged`
notes (11 before) and J in 7 years (11 before).** EE, GLNG, NFE and VG are the same as in the table.

## 4. The criteria

The seven of «Acceptance» of the spec, with what each showed:

1. **Suite and `ruff`: met. Mutation rows: met task by task; the whole-file run was not done.** Full suite on the merged head `be14703` (gate of Task 19,
   2026-12-09, `VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 VALOR_REQUIRE_PDF_GOLDEN=1
   PYTHONPATH=$PWD/src .venv/bin/python -m pytest -q -p no:cacheprovider --basetemp=…`): **9 737 passed, 8
   skipped, ruff clean** (the same 8 skips as every full run of this branch).
   Earlier runs: 9 694 passed on `16eb0df` (the combined head, 2026-12-09). Mutation rows: `tools/mutations.toml`
   gained 463 rows `p9-*` (3 416 rows at `ec17b50`, 3 879 at `be14703`); each task ran its own `--task p9-N` and the
   last run (`p9-final`) ended all KILLED except the known superseded row. `tools/mutate.py` over the whole file
   was not run in one pass, and exits 1 as it did before the plan because of rows broken by earlier plans (see
   «The mutation rows broken by design» in section 6 and PENDIENTES).
2. **The bar: met** (Task 6, `5614cd5` and `dbb843e`): 280 in each contract year in both regimes, and in the US
   world with finance leases.
3. **The table of the spec reproduced: met**, cell by cell, with the differences of rounding said (section 2).
4. **Pluxee, first page: met** on the frozen data (Task 13, and the measure of 2026-12-09): 202 millions, 7,3 %,
   range 3,8 %–8,0 % over 2024–2026, the footnote of why there is no maintenance capex, the contrast warning with
   the sentence on the float.
5. **Coca-Cola warning on 2023–2025; Apple and Micron none: met** (72 % over the last three years for Coca-Cola,
   133 % for Walmart; none for Apple and Micron).
6. **No row labelled «FCF» alone, no mean called normalised, no mean on the first page: met.**
   `tests/test_fcf_labels.py` runs it on the four SEC companies and the ESEF ones; the guards of `tests/test_skill_fcf.py` ban
   the owner-earnings phrases and the five-year-mean phrasings in the whole plugin (flattened, with «medio» and
   «normalized» since the final fix round); `tests/test_yield_labels.py` pins the label of each yield.
7. **Plan 8's paid Pluxee note: met.** It was launched on 2026-12-09 on `main` at `be14703` with a cap of 40 USD.
   It was delivered in a folder of its own (`Pluxee-2/`) at a cost of 34,75 USD, and `check-delivery` answers `ok`
   on it; the frozen delivery still answers `ok` too. Its first page has no price (the session found a single quote
   source and two other sites answered 403), so the yields over the enterprise value, the normalised-FCF yields
   among them, are «—» there: the first page of that note does not show the figure's yield, for a data reason
   and not a fault of this plan. A fault of the engine, which belongs to Plan 8's override machinery and not to this
   plan, stopped the first session; it was fixed on `main` (`5db88c6`, `6dd8cc0`) and the session was resumed. The
   whole account is in decision 0014. This plan does not edit that note and the frozen deliveries are not
   corrected. Josemi's own analysis of Pluxee was never provided and is not part of any comparison here.

## 5. Deployment

2026-12-09, Task 19. Gate: the full suite on `be14703` (above). Steps, in order:

1. **Copy of the store**, before anything: `~/.local/share/valor.copia-2026-12-09-0652`, `cmp` of `valor.sqlite`
   ok.
2. **Merge**: `main` `ec17b50` → `be14703`, `--ff-only`, local (not pushed).
3. **`valor fetch`, offline, on the real folder**, for the five companies it holds (LNG, EE, GLNG, NFE, VG): exit 0
   for each, `valor metrics` exit 0 and `series.cash.fcf_normalised` present; the figures equal those of the copy
   (LNG 11/12, EE 0/6, GLNG 0/12, NFE 0/10, VG 1/3; LNG after M1: 0 notes, J in 7 years). Pluxee is not in the
   real store, so there was nothing to fetch; a company with PDF figures needs `valor pdf-recheck` as well.
4. **The MCP server and the processes**: no `valor` process and no MCP server was running, so none was closed. The
   server answers `stale_data` for a company until it is fetched again.
5. **The plugin** is read from the repo's folder: it is enough to restart the Claude Code session that uses it
   (contract `2026.8`; the note template stays at version 2).

The plan changes no schema of the store. The chart (`2026.4`, 96 lines), the mapping versions and `labels_pdf.toml`
(`2026.4`, with the labels of Task 15) change, so **every stored company is `stale_data` until it is fetched
again**. The dated copies are not deleted without Josemi's word. The worktrees `plan9-t17` and `plan9-fix` and their
branches (`feat/plan9-t17`, `feat/plan9-fixups`) were removed the same day once their four commits were in `main`
(`14b1b08`, `b40f016`, `08dc7ac`, `16eb0df`).

## 6. Doubts

### Resolved while the plan ran

The numbers are those of the «Dudas para el controlador» of the plan.

| Doubt | Resolution |
|---|---|
| 1, `input_not_meaningful:maintenance_capex…` | The closed chain of four names (`maintenance_capex`, `capex_floor`, `growth_capex`, `growth_capex_intangibles`); pinned in `tests/test_keyfigures.py`. Spec amended. |
| 2, `impairments_mixed_signs` as note and reason | The note is `impairments_wide_line_only`; the old name stays the gap's reason. Spec amended. |
| 3, lowercase registry sentences | Kept (plan decision 6). |
| 4, year ranges with a hyphen | Kept; spec amended. |
| 5, the candidate `ImpairmentLossReversalOfImpairmentLossRecognisedInProfitOrLoss` | Not in the mapping: `impairments` reads the wide `AdjustmentsFor…` and `ImpairmentLoss` only, because its sign and scope were not settled. |
| 6, the final full stop of the contrast text | Kept (`CONTRAST_WARNING`). |
| 7, a standard concept's stored data | `valor fetch` writes the field; an old store has none until it is fetched. |
| 8, Diageo 20-F 2020 | 2 237, pinned; the 4 millions are `DividendsReceived`, not read. |
| 9, Micron 2021 | Not pinned. |
| 10, Nestlé «Impairment»; Inditex «Provisions for impairment» | The first not verifiable without the report: Nestlé 2021–24 impairments and the disposal gains of investments are `unverified` (`pdf_check_failed:no_check`), never a zero; the second left unlabelled in the PDF, and the ESEF discrepancy parked. |
| 11, IFRS names written from memory | The mapping holds the verified ones and, in `IFRS_UNSEEN` of `tests/test_fcf_chart.py`, one concept no fixture carries (`ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill`); PENDIENTES. |
| 12, discontinued rule without a real fixture | Tested on a hand-made world only; Unilever 2023–2025 has the result (503, 330, 3 798) and no figure. PENDIENTES. |
| 13, `floor_includes_rou` only in one branch | Unchanged; PENDIENTES. |
| 14, noise of the name scan | Extensions scanned, names limited, a list of never-words; measured per company in section 3 (LNG 11 before the fix, 0 after; CPAY 2 real hints; the rest 0). |
| 15, anchors of Plan 8 | Matched (implementers stopped if not); the one drift (`f217031`) was ruled at the start. |
| 16–19, the pins that could not be run when the plan was written | Task 17's 31 tests passed on the first run; the Unilever override test and the Task 13 pins of Plan 8's first page ran in the suite. |
| 20, «no silent zero» of the PDF | Already so before the plan; Task 15 made the reasons honest. |
| 21, template version | Stays at 2. |
| 22, the `p9-17` rows | 14 rows, all KILLED by assertion (`tools/mutate.py --task p9-17`). |
| 23, `judgement_sentence` | Task 11 added the function; the registry note of Task 7 stayed. |
| 24, one-table bridge | False as predicted; fixed (below). |
| 25, `impairments_recur` by company | As predicted (above), pinned. |
| 26, broken mutation rows | See «The mutation rows broken by design» below. |
| 27, the corrected code that was not run | Ran in the suite. |
| 28, `metrics_cash` not split | False as predicted; fixed (below). |
| 29, `market_table` does not paginate | Confirmed; paged (below). |
| 30, the keys the measure script reads | The first run on one company before the loop, as the plan says. |
| 31, the two guards of Plan 8 | Ran inside the suite; green. |
| 32, the SHA-256 digests | Identical on `ec17b50` and on the branch (section 2). |
| 33, names of figures without a Spanish name | `tests/test_reasons.py` ran in the suite; green. |

### Rulings of the controller during execution

Each is a line «Ruling:» of the SDD ledger of the plan; the cost is the one the ledger named when it was taken.
The ledger lives in `.superpowers/`, which is git-ignored, so the rulings are written here.

#### The figure and the engine

- **One IFRS concept kept as a plain candidate (Task 1).** Task 1 kept `judgement = false` on
  `ImpairmentLossRecognisedInProfitOrLossIntangibleAssetsOtherThanGoodwill` (the pinned test over the brief's
  prose; the meaning is unambiguous). Cost if wrong: one J mark missing on a concept no stored company carries.
- **Reason fields moved on cells that stay gaps (Task 2).** A gap cell of Diageo ESEF (23) and Unilever ESEF (24)
  now cites the lease principal first, not an earlier blocker (`capex_ppe`, `dep_ppe`). Accepted. Cost: a
  footnote names a less useful blocker.
- **All-negative impairments (Task 3).** Behaviour kept and pinned: impairments −223 and intangibles −100 give −223
  with `impairments_wide_line_only`; goodwill −5 and intangibles −3 give a gap `impairments_mixed_signs`. The two
  sentences speak of «una reversión» instead of «signos distintos», and «netear» became «compensar». Cost: a
  sentence edit.
- **A year in `impairments_inside_da` (Task 7).** The impairment term of the scan is skipped there: the figure
  already holds the impairments in the D&A, and a note that said they might be untagged contradicted
  `impairments_inside_da` (Diageo 2020). Disposal and discontinued hints stay flagged there.
- **Extensions are scanned (Task 7).** The brief cut the scan to standard concepts; the spec (Part B and the
  acceptance line) names the extension case, so the spec binds. Names are limited to `[A-Za-z0-9_]` and 200
  characters (a third party's text echoed in every note). Cost if wrong: more notes on companies with noisy
  extensions. Measured after: no SEC fixture holds extension facts, Unilever gains its disposal extensions,
  Pluxee 2023 and 2026 are empty and Walmart's scan is empty.
- **What the scan never reads.** Its «never a candidate» words, beyond the spec's list: `Proceeds`, `TaxEffect`,
  `TaxRateEffect`, `TaxExpense`, `AttributableTo` (except `IncludingPortionAttributableTo`, a total),
  `ComprehensiveIncome`, `CashCashEquivalents`, `IncreaseDecreaseThrough`, `NonControllingInterests` (a
  transaction with minorities is equity, never a result) and `TaxPaid` (a cash payment); and, from the final
  review M1, `Derivative`, `OtherThanTemporaryImpairment`, `AvailableForSale`, `DebtSecurities` and
  `MarketableSecurities` (the fair value and the realised result of the financial instruments). Why: a note that
  says «puede ser una plusvalía o un deterioro» over a cash receipt, a minority split or a settled derivative
  misleads, against the project's rule. Cost if wrong: a real hint with such a word in its name is silenced.
  Units that are a ratio or a count are skipped; `InvestmentProperty` is an asset, not an investment. Diageo's
  recycled exchange differences on disposals stay flagged (they are part of the disposal result). 189 golden
  names were scanned with the old and the new list in the final re-review: no hint lost. **`GainLossOnSaleOfSecuritiesNet`
  stays a hint** (a unit pin of `tests/test_adjustments.py`, not frozen data; none of the five words matches it);
  PENDIENTES.
- **The scan changed Pluxee 2024's J from the brief's prediction.** The brief said «from 105 with J to 105
  without J»; false: the 105 already carried J. Task 17 asserts the note and J.
- **The date of the 2014 case (Task 9).** The code is right and the plan's line 2554 wrong (it contradicts its own
  line 2175): 2014 gives `insufficient_history:ppe_net@2013` for `fcf_normalised` and its before-leases twin (the
  maintenance capex needs the year before) but a figure for the two whole-capex ones. So window 12 gives
  2014–2023 for the whole-capex and simple flows and 2015–2023 for the others.
- **The range end takes its own cell (Task 9).** One line of `_yield_label`; `NOT_IN_A_TABLE` narrowed (Task 11) to
  the `_range_` ids, with a new test that each end's figure is inside the printed range row.
- **The second pair's reason names the first pair's figure (Task 10, nit 3).** Stays as the brief pins it. Cost: a
  footnote naming the wrong figure on a company of the second pair with a non-positive sum (none today).
- **`floor_includes_rou` also arrives where the floor does not bind (Task 6, finding 1).** Accepted as built.
  Cost: a redundant note line in about five of seven real years.
- **The note of the lease principal for US operating-lease filers (final review M3).** A first ruling sent it to
  PENDIENTES («the analysis carries no accounting standard»); the re-review showed that premise false
  (`cli.py` sets `analysis["basis"]["standard"]` before the tables are built), and the ruling was **withdrawn**.
  Implemented in `be14703`: the lease row of the bridge says «arrendamientos operativos (US GAAP): su coste ya
  resta en el beneficio y no hay principal que quitar» when the standard is explicitly `us-gaap`, the principal is
  an assumed zero and the figure does not carry `lease_principal_not_tagged`. Coca-Cola carries it in every year;
  Apple only in 2017–2019 (from 2020 its finance leases give `lease_principal_not_tagged`, the other warning).

#### The reports

- **The untagged terms collapse on the cash table (Task 11).** The four normalised rows of `metrics_cash` list up
  to ten untagged adjustments per year, so the table split (AAPL 45 lines, KO 52, MU 43, WMT 88 against a budget
  of 40). The assumed zeros that are terms of the bridge collapse into one fixed footnote (`BRIDGE_ZEROS_NOTE`, set
  from `normalised.ADJUSTMENT_LINES`) that points at the bridge; zeros that are not bridge terms stay listed by
  name. `BLOCK_BUDGET` untouched. Cost: the cash table alone no longer says which adjustment was missing in which
  year (the analysis JSON and the bridge do). After it: AAPL 31, KO 29, MU 31, WMT 33, UL 29 lines, one block each.
  **The collapse reaches the cash table only**: the growth table was never collapsed. Walmart's growth table
  stays in three parts, each closing with the line of short history (pinned in
  `test_the_ten_year_growth_rows_of_a_real_company_leave_with_a_closing_line`); no company that comes by PDF was
  measured for it. PENDIENTES.
- **Diageo 20-F's cash table in two parts is accepted (Task 11).** 35 + 24 lines; its notes are eight distinct real
  gaps. Cost: one more page in that note.
- **The market table is paged (Task 11).** Heading plus market table is taller than a portrait page (AAPL's table
  spans y = 64,7 to 759,3 pt of about 785 usable), so keeping them together cannot be honoured. Ruling: page
  `market` with the existing `paged` at a portrait budget (`MARKET_BUDGET = 56`, measured on a synthetic table;
  `paged` gained an optional `prepare`); the name stays `market` when it fits one block (AAPL 2 parts, WMT 3, MU 2,
  UL 2, KO 1, DEO 1) and `{{valor-table:market}}` expands to parts. Not by loosening `pdfcheck` or the PDF pins,
  and not by shrinking with CSS. Cost: block names `market_1`, `market_2` for long market tables and balance
  lines repeated in every part (why WMT is three).
- **The result row of the bridge drops its `assumed_zero:` notes (Task 12, finding 1).** The term rows above
  already say which adjustment is untagged, spec D4 wants one table, and a 44-line part would block a delivery.
- **The lease row of the bridge carries its footnote; the registry sentences of `impairments_inside_da` and
  `leases_inside_debt` appear as footnotes (Task 12, findings 2 and 5).** The «0,0 ✓» of the before-leases variant
  stays: a zero the engine chose must not read as a zero the company reported.
- **A sign sentence ends the fixed text (Task 12, finding 6).** «Cada fila lleva el signo con el que entra en la
  suma: una plusvalía resta y una pérdida por una venta suma.» (a +8 401 under «Plusvalías» reads as a gain, and it
  is Walmart 2021's loss). Spec A6 amended in the same commit. Cost: one sentence Josemi can reword.
- **The bridge text is cut, not the table split (Task 12 re-review, N1).** Diageo 20-F's bridge was still 36 + 22
  lines; spec D4 wants one table, and the long fixed text (about 976 characters), repeated on part 2, was the only
  thing that repeated. The text became the 829-character version (it drops «gastos de», merges the tax clause,
  shortens the debt-and-cash clause, keeps the sign sentence); spec A6 carries it. **The plan's own text still
  holds the old bridge text** (the final review's parked item 7); this decision is where the superseding is
  recorded. Cost: wording Josemi may want back. After it, one block each: DEO 40 (at the limit, guarded by a test
  with a literal 40), AAPL 24, KO 27, MU 25, WMT 30, UL (20-F) 29, Pluxee 25 (measured at `32b902f`; the golden
  one-block test covers AAPL, KO, WMT and DEO from then on).
- **The partial-tag case of the bridge is accepted (Task 12, finding 4).** «no etiquetado» is printed for a row
  whose lines are all untagged; a row with one line tagged 0 and the others untagged (Deterioros) also reads «no
  etiquetado» on the year. Pinned on purpose; the result row is excluded from the rule.
- **The capex row of the bridge says what it holds (final review M2).** It was labelled «Capex» like the cash
  table's whole capex though it holds the maintenance estimate (Apple 2025: 9 743,0 in the bridge, 12 715,0 in the
  cash table). Now «Capex de mantenimiento», and in a year whose figure is a whole-capex twin its cell carries
  «este año, todo el capex» (`b2affea`).
- **One label for the yield before leases over the EV with leases (final review, nit).** The market table takes
  the wording of the comparison, «… antes de arrendamientos sobre VE + arrendamientos» (`2005e17`); the opaque
  `UNPAGED_SHA256` of the market table changed with it (checked: restoring the label restores the old hash).
- **The first page prints the range ends bare (Task 13, finding 5).** Without marks or references, as the spec's
  own example. Cost: an end whose mark differs from the figure's loses it on the first page (it stays in the
  market table).
- **The cyclical note counts the years of the range shown (Task 13, finding 2).** `n` is `years_used` of the range
  on that row, not the window asked for. Spec D1 amended in the same commit; the second ruling of the re-review
  (N4: a row that shows no range keeps the window asked for) is in the spec too (`08dc7ac`).
- **Every first-page figure must be citable (Task 13, finding 4).** The market table draws the simple `_year` row
  and its range when the first page uses that rung, and references accept it. The follow-ups landed on
  `feat/plan9-fixups` and from there on `main`: `08dc7ac` (N1, the third-rung range ends citable, placed in
  `note_yields`; N2, `_third_link` refuses combined accounts like the C rule; N2b, the tests; N3, replacement
  mutation rows; N4, the spec sentence) and `16eb0df` (the three tests of Task 15). The own-cash twin of the
  third-rung simple row could open an annex page alone (parked 1 of the final review): fixed in `7f7efad`, tested
  over nine budgets; the `_last5` own-cash simple rows have the same pattern and were left (PENDIENTES).
- **The comparison keeps the untagged terms by name (Task 14).** The controller's first ruling («compare uses
  `bridge=True` like the market table») was **withdrawn**: its premise was false (only `metrics_cash` collapses,
  because the bridge sits beside it in the annex; in `compare` the collapsed note would point to a table the
  reader does not have). Cost: one more page in `compare` (the trio Apple + Coca-Cola + Walmart goes from 3 pages
  to 4; the seven frozen companies from 13 to 14; the longest note from 159 to 442 characters).
- **No silent zero from the PDF path, no new zero for the PDF Inditex line (Task 15).** The Inditex ESEF line
  «Provisions for impairment» is the wide concept and adds back 244, −223, 51, 28, 24, 39 and 13 millions for
  2019–2025 (J); the PDF path leaves the line unlabelled and so excludes them. **Not fixed in Plan 9**: the engine
  trusts the concept the company tags, as the spec's rule «extraordinaries enter only when the filing tags them»
  says. Cost: Inditex's normalised FCF before leases 2019–2025 adds back provisions the spec's scope excludes; its
  headline is a gap anyway (the lease principal). Told to Josemi. PDF labels for Diageo («Dividends received») and
  Pluxee («(Gains)/Losses on disposals») were left out on purpose: every year of both is ESEF, and Pluxee has no
  company labels by decision 0011.
- **Tests added by the final review's fix round**, each with a mutation row that kills a seeded fault: the
  references text of the simple-year ids on a third-rung world (`85f6360`; it passed at once, a coverage gap, not a
  bug); a product test over the Apple run in place of a helper test (`235a617`); the plugin-wide guard of the owner
  phrases flattened, with «medio» and «normalized FCF», and the `fcf` vocabulary group checked against the source
  (`8888927`); one sentence in `SKILL.md` on the judged zero of a finance-lease principal that is not tagged
  (`2cdbeef`); the `judgement` of the means and the yields of Pluxee pinned (`ada86ce`).

#### How the work was run

These rulings decide what the record supports, so they are kept.

- **Anchors.** The plan's anchors were written against `5c547e5`; `f217031` had touched `cli._identity`,
  `report.COMPARE_FUNDS_LINE` and `tests/test_basis_labels.py`. Implementers stop and report if an anchor does not
  match. Cost if wrong: one round.
- **No full suite after a test-only fix.** After a fix round that touches only tests (and rows of
  `tools/mutations.toml`, append only), the touched files and the goldens that pin them run; the next task's full
  suite covers it. A fix that changes `src` gets the full suite. Cost if wrong: a failure seen one task late.
  Twice it showed: Task 8's implementer and Task 9's left one failing test each (a Walmart growth table that now
  paginates; a references test that cited the normalised yields before a table printed them), fixed in the test
  only. And once at the end: the final fix round's own full suite had two failures from a label pin, fixed
  afterwards; the suite of the last commit (`be14703`) is the green one.
- **One writer per worktree.** A fix round waits until the implementer of the next task has handed back. On
  2026-12-08 Josemi said «lanza todos los agentes en paralelo que hagan falta»: Task 17's tests and the Task 13 and
  15 follow-ups ran in separate worktrees branched from `32b902f`, disjoint files, the controller cherry-picking
  both onto `feat/plan9-fcf` and resolving the append conflict of `tools/mutations.toml` by concatenation (3 840
  rows after the first pick, 3 854 after the second; no removed line). The full suite on the combined head
  (`16eb0df`): 9 694 passed, 8 skipped.
- **A scoped re-review, not a full one.** Tasks 7, 12, 13, 14, 16 and 17 had their fixes re-reviewed on a copy;
  Task 9's one-line fix and Task 7's last round did not: the final whole-branch review (opus, `ec17b50..16eb0df`,
  2026-12-09: complies, 0 critical, 0 important, 3 minor, 1 nit, merge with fixes) saw them. Its fixes (12
  commits `16eb0df..218d047`) had a scoped re-review (10 of 11 addressed, no regression; M3 not addressed on a
  false premise) and then the M3 commit `be14703`.
- **Disk.** The 4 GB `/tmp` filled up during Tasks 2 and 3 (the basetemps of finished tasks, 1,3 and 1,4 GB); the
  review of Task 2 is incomplete for that reason (its own mutants were not run) and the full-suite basetemps of the
  parallel runs went to `/home/josemi/pytest-tmp/`.

### Where the plan's predictions were false

- **«The bridge is 22 to 26 lines, under the budget» (plan doubt 24).** Measured at Task 12: Apple 32 lines and
  Micron 37; four of the seven frozen companies (Coca-Cola, Walmart, Diageo 20-F, Unilever 20-F) split in two
  parts, part 2 holding only the result row and the fixed text again. Cause: the result cell carried the union of
  every term's `assumed_zero:` notes and `figure()` printed one «tratada como 0» footnote per year, and the fixed
  text was about 976 characters. At `5eec2cc` the bridge measured 25 (AAPL), 28 (KO), 31 (WMT), 26 (MU), 30 (UL
  20-F), 26 (Pluxee), 27 (Inditex), 34 (Unilever ESEF), 31 (Diageo ESEF) and 36 + 22 (DEO 20-F), against the budget
  of 40; after the short text (`32b902f`) one block each.
- **«`metrics_cash` is not split; the worst case is about 34 lines» (plan doubt 28).** Measured at Task 11 before
  the collapse: Apple 45, Coca-Cola 52, Micron 43, Walmart 88. Fixed by the collapse above; the assertion of
  `tests/test_fcf_labels.py` holds for the eight frozen companies except Diageo's 20-F, which the brief's
  one-block test does not cover.
- **«`market_table` does not paginate, about 50–54 lines for Pluxee with own cash» (plan doubt 29).** Confirmed and
  worse: Apple and Walmart's market tables are taller than a portrait page. Fixed by paging. A task the plan said
  was outside its scope became one of its tasks.
- **«The only dangling reader of the removed keys is the one the plan names».** True for `src`, `plugin`, `tools` and
  the docs (checked at Task 8) but the names `--fcf-window` in `SKILL.md` and the docstring of `metrics/windows.py`
  kept the old meaning. Both were fixed (Task 16 for `SKILL.md`, its fix round for the docstring and a test name);
  what remains is the name `windows.normalised`, which still calls the means «normalised» (PENDIENTES).
- **«From 105 with J to 105 without J» (Task 7's brief).** False, see above.
- **Plan line 2554 against line 2175 (Task 9's 2014 year).** The two lines contradict each other; the code follows
  the second.
- **The brief's test 18d of Task 13.** It was false as written: `TOTAL_CAPEX_NOTE` has a `{why}` placeholder, so the
  test checks the literal prefix.
- **Task 3's sentences.** The plan text (lines 806, 811–812) still says «signos distintos» and «netear»; the code
  says «una reversión» and «compensar».
- **Plan decision 1 of the key figures, `input_not_meaningful:maintenance_capex…`** is not the motive the engine
  emits: the chain is the closed list of four names, all of which the engine can put in the reason.
- **The sixteen broken mutation rows.** See below.
- **Task 1's report** attributed 55 → 59 chart lines in Coca-Cola to the wrong row; the reviewer's count is
  impairments 2021 and 2022, goodwill impairment 2017 and asset disposal gains 2018 (documentary).
- **The final fix brief's M3 «STOP» clause** assumed the standard was not in the analysis; it is (see the ruling).

#### The mutation rows broken by design

`tools/mutate.py` reports `BROKEN` for a row whose `old` text is not there exactly once. Counted on 2026-12-09 on
`tools/mutations.toml` at `be14703` (a read-only scan, `mutate.py` not run): 3 879 rows, **183 broken**, of which 144
belong to earlier plans and 39 to Plan 9. Of the 144, 125 were already broken at `ec17b50` (the plan counted 122
against `5c547e5`, among them one of `p8-5` and one of `p8-7`; `main` had moved) one of those (row 433, Task 14, `report.py`) was repaired by this plan, and **20 were broken by this plan** (125 − 1 + 20 = 144) (the plan foresaw 16 and
listed them with their replacements: the old `task = 20` row, `p4-6`, `p3-7`, `p8-4`, two of `p8-5`, two of
`p8-6`, `p8-14`, the `p8-final` of `own_market` and six of `compare.py` and `report.py`; each of those sixteen has a
replacement row that matches once). The other four are rows of Plan 8 moved by Plan 9's rewrite (one of `p8-3`
about the zeros wording, two more of `p8-6`) or made ambiguous (one of `p8-10` now matches twice); this record does
not show a replacement for them. The 39 of Plan 9 are rows that later tasks of the same plan superseded (`p9-7` 14,
`p9-16` 7, `p9-12` 5, `p9-13` 5, `p9-9` 3, `p9-2` 2, `p9-3` 1, `p9-5` 1, `p9-final` 1), each with its replacement
by the ledger; two of the `p9-9` rows are not broken by moved text but match twice. All of this is why the
mutation gate cannot be a plain «exit 0» until the old rows are rewritten (PENDIENTES).

### Amendments to the spec

Two were made in the commits of the tasks that ran, in the spec:

- **A6, the fixed text of the annex (Task 12, `5eec2cc`, then `32b902f`).** It gains the sign sentence and is cut to
  the 829-character version.
- **D1, the cyclical footnote (Task 13, `557916d`; `08dc7ac`).** `{n}` is the number of years of the range shown
  on the row; a row that shows no range keeps the window asked for.

Fourteen more were owed when the plan ended and were made on 2026-12-09 with this decision, each marked inline in
the spec with «(amended 2026-12-09, decision 0015)»: the sentence and the sources of the name scan and its
never-words (Part B), the sentence of `discontinued_ops_year` (A1), the note and the sentence of the mixed signs
and of the recurrence (A3), the floor note and the years of Unilever's 20-F (A5), the closed chain of four names,
the footnote of the third link, the fixed texts of Plan 8 that say «el FCF de caja», the range printed with a
hyphen and bare ends (D1, Part D), the collapse of the zeros on the cash table (D2), the paging of the market
table (D3), the labels and footnotes of the bridge rows (D4) and the names in the list of errors. Not proposed: the
false sentence of `TOTAL_CAPEX_NOTE` when the reason is `negative_capex` (a flaw of the spec, parked).

## 7. What it changes in later plans

- **Plan 8's paid Pluxee note** was launched only after this plan's criteria 1 to 6 (criterion 7) and is the first
  note that carries the new figure; it finished and passed `check-delivery`, but with no price its first page shows
  «—» for every yield over the enterprise value. The frozen deliveries are not corrected.
- **A skill or a note that wrote «FCF normalizado» for the five-year mean** must now say «media del FCF de caja»
  (`fcf_cash_means`); the prose may call «FCF normalizado» only this figure and must say what the contrast line says
  when `fcf_contrast.apart` is true; where a US filer's finance-lease principal is not tagged the engine charges a
  judged zero (`lease_principal_not_tagged`), the figure is then not net of that principal and the note must say so.
  Coca-Cola is not used as the example of the figure until its 2024 and 2025 cash-flow statements have been read
  in the note (a deposit of 6,0 thousand millions with the tax authority in 2024; the final payment for fairlife,
  6,2, in 2025, whose cost had passed through profit earlier).
- **Every stored company needs `valor fetch`** (and `valor pdf-recheck` where it has PDF figures) before it can be
  analysed again; the MCP server returns `stale_data` until then.
- **A key of the output that kept its name keeps its formula.** `series.growth.fcf_*` leave the output (new keys
  `fcf_normalised_*`); `normalised_fcf` is `fcf_cash_means`; the four cash rows of `compare` leave with their ids.
  Whatever read them by name has to follow.
- **Phase 2 (Hermes) and the MCP server in production** are outside this plan.
- **What PENDIENTES holds**: the extension concepts that Diageo and Unilever do not tag, the Inditex ESEF provisions,
  the unverified IFRS name, the broken mutation rows and the rest of the parked items; none breaks a figure that is
  printed.
