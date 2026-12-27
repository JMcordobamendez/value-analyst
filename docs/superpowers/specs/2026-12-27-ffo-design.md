# FFO of European property owners: design

Date: 2026-12-27. Status: accepted with five changes (all in this text), no code. Figures with their pages and passages: `2026-12-27-ffo-figures.md`.
Changes decision 0017 (point 4, «Left out») and point D.2 of `2026-12-22-real-estate-design.md`.

The old objection stands: a gross revaluation cannot be taken off a profit already net of deferred tax and minorities. So the tax and the minorities'
share **of what is removed** are terms of the formula, and without them there is no figure.

## 1. What is computed

`ffo(y)` = profit attributable to the parent − everything the profit holds that is not the year's rents, costs, interest or tax:

A line of the accounts that is missing (not tagged, or in conflict between two tags) is never a zero: a term is left out only where the
accounts show there is nothing to ask (below).

| # | Term | Source | Needed when |
|---|---|---|---|
| 1 | Attributable profit | tag `net_profit_attrib`; `net_profit` if the accounts show no minorities | always |
| 2 | − change of value of the rented property | `fair_value_change` (recorded today) | always; `absent` = the property is at cost: gap `valuation_basis_not_shown` |
| 3 | − gains on sales of fixed assets, bargain purchases | `disposal_and_bargain_gains` (recorded today) | always |
| 4 | − impairment and value changes of goodwill, holdings, property at cost and, in a pure owner, buildings held for sale, only what neither term 2 nor term 10 holds; never of receivables | **new** `impairments` | always, or `absent` |
| 5 | − value changes of derivatives and other instruments, cost of cancelling debt | **new** `financial_value_change` | always, or `absent` |
| 6 | − tax tied to terms 2-5 and 10 | **new** `tax_on_adjustments` | always, or `absent` |
| 7 | − the same adjustments inside the joint ventures | **new** `jv_adjustments` | unless the accounts show none |
| 8 | − the minorities' share of terms 2-7 and 10 | **new** `minority_adjustments` | if minorities are over 5 % of total equity, unknown, or gone at the close with a profit of theirs |
| 9 | − coupon of hybrids booked in equity | **new** `hybrid_coupon` | always, or `absent` |
| 10 | − margin on buildings sold from inventories | **new** `trading_margin`; or **new** `trading_sales` and `trading_cost` | pure owners, unless the accounts show no inventories (below) |

- **Sign.** The existing `--effect`: `raises` (the profit stands higher because of it: subtracted), `lowers` (added), `absent` (with its passage). In
  an EPRA table, a line it subtracts is `raises` and a line it adds is `lowers`.
- **Term 6, in this order:** (a) the tax lines of the company's EPRA table, (iv) and (x); (b) without them, the deferred tax of the year in the tax
  note, plus any tax on sales or on entry to a tax-exempt regime the note prints. Never «all the deferred tax» when the year has an entry tax:
  Colonial 2025 has 93.5 m of deferred income against current tax that is mostly the French entry tax, and that rule gives 133 m instead of 199. The
  table prints the tax left inside, so such a mistake shows.
- **Term 10.** Asked when the owner does not develop, unless the chart line `inventories` (`ifrs-full:Inventories`, `InventoriesTotal`) is tagged 0 at
  the close of the year before **and** is 0 or not tagged at the close of the year (Colonial 2025). A conflict at either close, no earlier year stored
  or no tag on the year before: asked, since Colonial sold all of its own in 2024 and closed at 0. A company with no inventories on its balance
  (Castellum) records `absent`. There is no floor for small ones: Colonial's were 0.8 % of its assets and moved the FFO by 7 %. If they are not buildings, or none was sold, `absent` with the passage
  that says so. A mixed company is never asked: its figure says it includes development. `trading_margin` takes `--effect` and is the margin as
  printed. Colonial prints sales and cost but no margin, and the engine refuses to add parts of opposite sign: hence the pair (margin = sales − cost).
  Both forms recorded in a year: gap `trading_margin_twice`.
- **Not counting the margin twice.** Terms 3 and 10 come from the income statement, never from EPRA line (ii), which in Colonial 2024 (−29) holds
  both. The margin goes in whole, with any write-down of those buildings, before tax. Its tax is in term 6: EPRA line (iv) holds it by its definition,
  so nothing is added; without that table, only if the note prints it apart. The minorities' line of the table covers every line above it: nothing is
  added in term 8 either.
- **Term 8.** The accounts show **no minorities** when the balance leaves them at 0 (`minorities_bs`, or total equity equal to the parent's) or,
  where the balance does not say, `net_profit` and `net_profit_attrib` are tagged and equal: nothing is asked. When both profits are tagged and
  differ by more than rounding (`numbers.same_value`, as for two tagged figures of a line), there were minorities whatever the close says (bought
  out during the year): asked. At 5 % of total equity or less, with some at the close, and not recorded, the whole adjustment is charged to the
  parent, with a note that gives their part (the rule of `price_discount`). Unknown, or none at the close and a profit of theirs: asked.
- **Term 7** is left out only when `associates_investments` is tagged 0 and `associates_share`, the result of the year, is tagged 0, or is not
  tagged and the balance of the close before is tagged 0 too (they may have been sold in the year). A `jv_result_in_operating_result` recorded and
  not `absent` asks for it. So the first stored year asks for it unless its result is tagged 0.
- **What it is.** The parent shareholder's, after interest and tax. **Not cash**: it follows accruals, before the works on the buildings. No
  depreciation is added back: rented property at fair value has none; what is left is offices and systems, which neither EPRA nor Nareit adds. So it
  is like EPRA Earnings, not like a company's «FFO».
- **Two paths compared.** (A) up from the profit, above; (B) down from `property_operating_result`, less the recurring rest and depreciation. For
  2025, A and B in EUR thousand: Merlin 297,893 and 297,321; Colonial 199,059 and 198,881; Insur 29,808 and 27,436 (B loses 2,372 of capitalised
  interest, a line of its own). **A is chosen**: it starts from an audited, tagged figure, and a line nobody lists stays in, while B loses it in
  silence. B is no second proof of the minorities or joint ventures: it took A's figures for them.

## 2. Hand test

EUR thousand (Castellum: SEK million); + raises our figure. Colonial prints its EPRA table in whole millions.

| | Merlin 25 | Merlin 24 | Colonial 25 | Colonial 24 | Castellum 25 | Castellum 24 | Insur 25 | Insur 24 (restated) |
|---|---|---|---|---|---|---|---|---|
| Attributable profit | 786,129 | 283,759 | 344,449 | 307,395 | 938 | 2,357 | 39,330 | 24,771 |
| Property value | −493,846 | +1,067 | −132,705 | −102,399 | +2,450 | +1,627 | −14,322 | −8,587 |
| Sales | −9,313 | −5,351 | −2,571 | −15,063 | 0 | 0 | −96 | +406 |
| Impairments | 0 | 0 | +2,886 | +1,343 | +145 | +193 | 0 | 0 |
| Buildings sold from inventories | 0 | 0 | not asked | −14,491 | absent | absent | mixed | mixed |
| Instruments | +7,264 | +1,076 | +6,000 | +3,000 | +945 | −451 | −22 | −92 |
| Tax on the above | +19,806 | +5,907 | −27,000 | −37,000 | +139 | +232 | +4,918 | +1,411 |
| Joint ventures | −12,147 | +6,326 | −1,000 | −1,000 | −268 | +689 | 0 | 0 |
| Minorities | none | none | +9,000 | +45,000 | none | none | under 5 % | under 5 % |
| Hybrid coupon | 0 | 0 | 0 | 0 | −349 | −351 | 0 | 0 |
| **Ours** | **297,893** | **292,784** | **199,059** | **186,785** | **4,000** | **4,296** | **29,808** | **17,909** |
| EPRA Earnings | 297,235 | 294,825 | 199,000 | 188,000 | 4,408 | 4,590 | not published | not published |
| Difference | +658 (+0.2 %) | −2,041 (−0.7 %) | +59 (0.0 %) | −1,215 (−0.6 %) | −408 (−9.3 %) | −294 (−6.4 %) | | |
| `company_ffo` | 326,677 | 310,833 | 211,000 | 193,000 | | | | |
| Ours less `company_ffo` | −28,784 (−8.8 %) | −18,049 (−5.8 %) | −11,941 (−5.7 %) | −6,215 (−3.2 %) | | | | |

- **Merlin**: 2025, 480 of gain on instruments sold and 179 of an IFRS 16 adjustment; 2024, −2,062 of the same adjustment and +20.
- **Colonial 2024**: −1.2 m, not traced; it fits the rounding of five lines printed in whole millions.
- **Castellum**: the hybrid coupon (−349, −351), which EPRA v1.3 (viii) deducts and the company does not; before it we are at −59 and +57, all of it
  current tax: 257 and 172 in the accounts, 198 and 229 allotted by the company to its recurring profit.
- **Own figures of 2025** (another measure): Merlin adds its incentive plan 13.6 m, debt arrangement 8.1, depreciation 5.0 and others 2.8; Colonial,
  12 m of extraordinary costs, and it heads its results with the 211, not the 199.

**How independent it is.** Profit, appraisals, sales and impairments come from the accounts. Tax, joint ventures and minorities usually come from the
company's own table: a small difference proves the arithmetic, not that its split of tax is right.

## 3. Gaps and coverage

- Any needed term that is missing is a gap, `item_not_recorded:<measure>`; nothing is zero without a passage. With the two last years recorded: 2 of 2
  in Merlin, Colonial, Castellum and Insur (under its other name). **With what the guide records today: 0 of 8.** **Years shown**: always the two
  last, and before them the nearest ones with every term recorded, up to five in all; a line under the table names any year skipped. No average.
- **Distributions** (the payouts over the FFO and over the EPRA Earnings): without the recorded `shareholder_distributions` the dividends paid stand
  only where the accounts show no minorities in the year and the close before does not show them above 0, since the tagged cash includes theirs
  (Colonial 2025: 120.7 % instead of 92.2 %). Otherwise a gap, `dividends_may_hold_minorities`, in owners and mixed companies alike.
- Cost per year: from four to eight new figures, plus the company's own FFO; many are `absent`, the rest come mostly from the EPRA table. The engine's
  page check takes every passage of the annex. No tag finds a hybrid safely: Castellum's EPS does not deduct the coupon, and Merlin tags its premium
  refund as `PaymentsOfOtherEquityInstruments`.

## 4. The comparison

- **EPRA Earnings** (`epra_earnings`, exists) is the like one: amount and percent. The line *before* the company's own additions (199, not 211).
- **The company's own** FFO or recurring profit: **new** `company_ffo`, with definition and page. The table gives ours against it, in amount and
  percent (also when there is no EPRA Earnings), and `company_ffo − epra_earnings`, «lo que la empresa añade por su cuenta». Fixed sentence: «El FFO
  de la empresa y el nuestro miden cosas distintas: ella elige qué partidas deja fuera».
- The template asks the prose for the items the company adds, each with its page; the engine does not guess them.
- Names to look for: FFO, FFO I/II, recurring net income, resultado recurrente. AFFO takes off works: prose only.
- Nothing recorded: «No se ha anotado ninguna cifra de la empresa con la que compararlo». The note says if it publishes none.
- **Warnings, never a refusal.** `printed-measure` answers with `warnings` when the same amount of the same page already stands under another of
  terms 2-10, and when a part of minorities is recorded where the accounts show none. `metrics` warns when the FFO of a pure owner is more than 5 %
  away from the EPRA Earnings of the year: sign, year and duplicates are to be checked.

## 5. What is shown

- **New table `ffo`** («Del beneficio al FFO»): the terms, FFO, per share (over the recorded `diluted_shares`), the tax left inside, EPRA Earnings,
  `company_ffo` and the differences of section 4. Last year also: price/FFO (market value over FFO) and payout/FFO. Merlin 2025: 298 m, 0.53 € per
  share, 23.5x at 12.43 €, 79 % paid out. Zero or negative FFO: not meaningful. The FFO and the figure per share are in bold under a rule; each
  comparison is one row, amount and percentage; the three fixed sentences stand once, in the last part when the table is cut.
- **First page**, pure owners only: «Precio / FFO, calculado» (footnote: the amount, also of a negative FFO with no multiple; with a recorded EPRA
  Earnings, its amount and «El FFO calculado sigue un criterio cercano al del EPRA Earnings») and «Reparto / FFO, calculado», which takes the place of «Reparto / beneficio EPRA»; that one stays in its table. One row
  more. No grade, no target price.
- **Fixed sentences** under the table: «El FFO es el beneficio de los accionistas de la matriz sin tasaciones, ventas de inmuebles ni otros cambios de
  valor, y sin los impuestos y la parte de los socios minoritarios que van con ellos. No es caja: no descuenta las obras en los edificios.» «Los
  impuestos, los negocios conjuntos y los minoritarios de esos ajustes se copian del informe: un parecido no prueba ese reparto.»
- **Mixed companies** (Insur): most of what is left is the margin on homes, so it is not an FFO. Same table, named «Beneficio sin tasaciones ni ventas
  de inmovilizado (incluye la promoción)»; nothing on the first page and no multiples.
- **US REITs** (phase 2, not included). Skeleton, comparison and table serve. Missing: real-estate depreciation added back, gains and impairment from
  tags, preferred dividends, operating-partnership units.

## 6. Work

No schema change, and none expected in `printed.py`. To merge cleanly with `feat/sotp`: measures in the `result` group, metric in a new module. That
branch also changes `printed.py` and `pagequote.py`: run the passages of the annex again after merging it.

1. **Measures**: `data/printed_measures.toml` (ten), `tests/test_printed.py`, `tests/test_printed_checks.py`.
2. **Metric**: new `metrics/ffo.py` and `tests/test_ffo.py`; one hook in `metrics/real_estate.py::block`; `reasons.py` (labels).
3. **Report**: `report.py` (table and its id), `keyfigures.py` (first page), their two `*_real_estate.py` tests, page fit.
4. **Skill**: `property-owner.md` (the ban becomes «never by hand, only the engine's»), `printed-measures.md`, `note-property-owner.md` (marker and
   section 9), `contract.toml` (vocabulary), the three auditors (question the tax and the minorities).
5. **Checks and records**: `tools/mutations.toml`, `tests/test_acceptance_real_estate.py`; amendment to 0017 (point 4, «Left out»), D.2 and acceptance
   8 of the old spec, README, `docs/PENDIENTES.md`. The note checks (`notecheck.py`) have no property rule: no change expected.

**Acceptance**
1. The eight columns of section 2 come out to the unit, with their differences and percentages.
2. The case of the old review (100 of recurring profit, a revaluation, its deferred tax and minorities) gives 100.
3. Removing any needed term, or a line of the accounts that would spare asking for it, gives a gap; `absent` counts as 0; minorities at 5 %
   compute with the note, above it are a gap. Term 10:
   Colonial 2024 without the sales or the cost is a gap, 2025 is not asked; Merlin is asked in both years, Insur in none.
4. Insur shows no «FFO» and no multiple on any page. A general company does not change by one byte.
5. Merlin's first page has the two rows and still fits; `payout_epra` still reads 79 %.

## 7. Open points

1. **The pair of term 10**: signed parts in `printed.py` would do with one measure; left for after `feat/sotp`, which is changing that file.
2. **Tax of the hybrid coupon**: Castellum credits 72 a year in equity. Left out: EPRA says to deduct the interest payments and nothing of their tax,
   and note 8 already takes the coupon off the taxable income. With it, ours would be 4,072 and 4,368.
3. **A building bought and sold from inventories in one year** leaves both closes at 0 and is not asked for: the guide has to say it.
4. **Tax lines of opposite sign** typed with `--part` are refused, and the year stays a gap: left out on purpose.

## 8. Sources and what was not checked

EPRA BPR Guidelines v1.3 (September 2024), pp. 8-12; Nareit FFO White Paper, 2018 restatement; company documents, in the annex. Not checked: `valor`
was not run end to end on these figures, only its check of the passages. A search by name finds no Castellum filing in the open ESEF register: its
column proves the formula, not that the engine can read it. No German owner was tried. That Colonial and Insur have no hybrids is a word search.
