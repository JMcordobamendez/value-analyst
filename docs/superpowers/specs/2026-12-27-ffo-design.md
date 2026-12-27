# FFO of European property owners: design

Date: 2026-12-27. Status: proposed, no code. Changes decision 0017 (point 4 and the FFO line of «Left out») and point D.2
of `2026-12-22-real-estate-design.md`. Asked for by the owner: an FFO of ours, beside the one the report prints.

The old objection stands: a gross revaluation cannot be taken off a profit already net of deferred tax and minorities. So the tax and
the minorities' share **of what is removed** are terms of the formula, and without them there is no figure.

## 1. What is computed

`ffo(y)` = profit attributable to the parent − everything the profit holds that is not the year's rents, costs, interest or tax:

| # | Term | Source | Needed when |
|---|---|---|---|
| 1 | Attributable profit | tag `net_profit_attrib`; `net_profit` if the accounts show no minorities | always |
| 2 | − change of value of the rented property | `fair_value_change` (recorded today) | always; `absent` = the property is at cost: gap `valuation_basis_not_shown` |
| 3 | − gains on sales of fixed assets, bargain purchases | `disposal_and_bargain_gains` (recorded today) | always |
| 4 | − impairment and value changes of goodwill, holdings and property at cost; never of receivables or inventories | **new** `impairments` | always, or `absent` |
| 5 | − value changes of derivatives and other instruments, cost of cancelling debt | **new** `financial_value_change` | always, or `absent` |
| 6 | − tax tied to terms 2-5 | **new** `tax_on_adjustments` | always, or `absent` |
| 7 | − the same adjustments inside the joint ventures | **new** `jv_adjustments` | only if the accounts tag associates |
| 8 | − the minorities' share of terms 2-7 | **new** `minority_adjustments` | only if minorities are over 5 % of total equity |
| 9 | − coupon of hybrids booked in equity | **new** `hybrid_coupon` | always, or `absent` |

**Sign.** The existing `--effect`: `raises` (the profit stands higher because of it: subtracted), `lowers` (added), `absent`
(with its passage). In an EPRA table, a line it subtracts is `raises` and a line it adds is `lowers`.

**Term 6, in this order:** (a) the tax lines of the company's EPRA table, (iv) and (x); (b) without them, the deferred tax of
the year in the tax note, plus any tax on sales or on entry to a tax-exempt regime the note prints. Never «all the deferred tax»
when the year has an entry tax: Colonial 2025 has 93.5 m of deferred income against current tax that is mostly the French
entry tax, and that rule gives 133 m instead of 199. The table prints the tax left inside, so such a mistake shows.

**Term 8 at 5 % or less** and not recorded: the whole adjustment is charged to the parent, with a note (the rule of `price_discount`).

**What it is.** The parent shareholder's, after interest and tax. **Not cash**: it follows accruals, before the works on the buildings.
No depreciation is added back: rented property at fair value has none; what is left is offices and systems, which neither EPRA
nor Nareit adds. So it is like EPRA Earnings, not like a company's «FFO».

**Two paths compared.** (A) up from the profit, above; (B) down from `property_operating_result`, less the recurring rest.

| EUR thousand | A | B | Why they differ |
|---|---|---|---|
| Merlin 2025 | 297,893 | 297,321 | gain on instruments sold (480), prior-year tax (139), exchange differences (−47) |
| Colonial 2025 | 199,059 | 198,881 | the cancellation cost is 6 m in the EPRA table and 5,822 in the note |
| Insur 2025 | 29,808 | 27,436 | B loses 2,372 of capitalised interest, a line of its own |

(B after depreciation.) **A is chosen.** It starts from an audited, tagged figure; a line nobody lists stays in, while B loses it
in silence; and reports print the adjustments of minorities and joint ventures, not their recurring parts (B took A's here).

## 2. Hand test

EUR thousand (Castellum: SEK million); + raises our figure. Colonial prints its EPRA table in whole millions.

| | Merlin 25 | Merlin 24 | Colonial 25 | Colonial 24 | Castellum 25 | Castellum 24 | Insur 25 | Insur 24 (restated) |
|---|---|---|---|---|---|---|---|---|
| Attributable profit | 786,129 | 283,759 | 344,449 | 307,395 | 938 | 2,357 | 39,330 | 24,771 |
| Property value | −493,846 | +1,067 | −132,705 | −102,399 | +2,450 | +1,627 | −14,322 | −8,587 |
| Sales | −9,313 | −5,351 | −2,571 | −15,063 | 0 | 0 | −96 | +406 |
| Impairments | 0 | 0 | +2,886 | +1,343 | +145 | +193 | 0 | 0 |
| Instruments | +7,264 | +1,076 | +6,000 | +3,000 | +945 | −451 | −22 | −92 |
| Tax on the above | +19,806 | +5,907 | −27,000 | −37,000 | +139 | +232 | +4,918 | +1,411 |
| Joint ventures | −12,147 | +6,326 | −1,000 | −1,000 | −268 | +689 | 0 | 0 |
| Minorities | none | none | +9,000 | +45,000 | none | none | under 5 % | under 5 % |
| Hybrid coupon | 0 | 0 | 0 | 0 | −349 | −351 | 0 | 0 |
| **Ours** | **297,893** | **292,784** | **199,059** | **201,276** | **4,000** | **4,296** | **29,808** | **17,909** |
| EPRA Earnings | 297,235 | 294,825 | 199,000 | 188,000 | 4,408 | 4,590 | not published | not published |
| Difference | +658 (+0.2 %) | −2,041 (−0.7 %) | +59 (0.0 %) | +13,276 (+7.1 %) | −408 (−9.3 %) | −294 (−6.4 %) | | |
| Company's own figure | 326,677 | 310,833 | 211,000 | 193,000 | | | | |

- **Merlin**: 2025, 480 of gain on instruments sold and 179 of an IFRS 16 adjustment; 2024, −2,062 of the same adjustment and +20.
- **Colonial 2024**: 14,491 of margin on buildings sold from inventories (106,835 − 92,344), which EPRA removes and we leave in
  (section 7). The other −1.2 m is not traced; it fits the rounding of five lines printed in whole millions.
- **Castellum**: the hybrid coupon (−349, −351), which EPRA v1.3 (viii) deducts and the company does not; before it we are at −59 and
  +57, all of it current tax: 257 and 172 in the accounts, 198 and 229 allotted by the company to its recurring profit.
- **Own figures of 2025** (another measure): Merlin adds its incentive plan 13.6 m, debt arrangement 8.1, depreciation 5.0 and others
  2.8; Colonial, 12 m of extraordinary costs, and it heads its results with the 211, not the 199.

**How independent it is.** Profit, appraisals, sales and impairments come from the accounts. Tax, joint ventures and minorities usually
come from the company's own table: a small difference proves the arithmetic, not that its split of tax is right.

## 3. Gaps and coverage

Any needed term that is missing is a gap, `item_not_recorded:<measure>`; nothing is zero without a passage. With the two last years
recorded: 2 of 2 in Merlin, Colonial, Castellum and Insur (under its other name). **With what the guide records today: 0 of 8.** Older
years stay without a figure unless someone records them, so the table shows only the two last years and no average.

Cost per year: six new figures at most and four at least, plus the company's own FFO. Many are `absent`; the rest come mostly from one
page, the EPRA table. The page check of the engine takes Colonial's one-digit figures (tried on p. 111). No tag finds a hybrid safely:
Castellum's EPS does not deduct the coupon, and Merlin tags its premium refund as `PaymentsOfOtherEquityInstruments`.

## 4. The comparison

- **EPRA Earnings** (`epra_earnings`, exists) is the like one: amount and percent. The line *before* the company's own additions (199, not 211).
- **The company's own** FFO or recurring profit: **new** `company_ffo`, with definition and page. Never set against ours as an equal: the
  table gives `company_ffo − epra_earnings`, «lo que la empresa añade por su cuenta».
- The items of a difference go in the note's prose with their pages; the engine does not guess them.
- Names to look for: EPRA Earnings, FFO, FFO I/II, recurring net income, resultado recurrente. AFFO takes off works: prose only.
- Nothing recorded: «No se ha anotado ninguna cifra de la empresa con la que compararlo». The note says if it publishes none.

## 5. What is shown

**New table `ffo`** («Del beneficio al FFO»), two years: the terms, FFO, per share (over the recorded `diluted_shares`), the tax left inside,
EPRA Earnings, the difference, `company_ffo` and its additions. Last year also: price/FFO (market value over FFO) and payout/FFO.
Merlin 2025: 298 m, 0.53 € per share, 23.5x at 12.43 €, 79 % paid out. Zero or negative FFO: not meaningful.
**First page**, pure owners only: «Precio / FFO, calculado» (footnote: the amount and the EPRA Earnings beside it) and «Reparto / FFO, calculado»,
which takes the place of «Reparto / beneficio EPRA»; that one stays in its table. One row more. No grade, no target price.

Fixed sentences:
- «El FFO es el beneficio de los accionistas de la matriz sin tasaciones, ventas de inmuebles ni otros cambios de valor, y sin los impuestos y la
  parte de los socios minoritarios que van con ellos. No es caja: no descuenta las obras en los edificios.»
- «Los impuestos, los negocios conjuntos y los minoritarios de esos ajustes se copian del informe: un parecido no prueba ese reparto.»

**Mixed companies** (Insur): most of what is left is the margin on homes, so it is not an FFO. Same table, named «Beneficio sin tasaciones ni
ventas de inmovilizado (incluye la promoción)»; nothing on the first page and no multiples.
**US REITs** (phase 2, not included). Skeleton, comparison and table serve. Missing: real-estate depreciation added back, gains and
impairment from tags, preferred dividends, operating-partnership units.

## 6. Work

No schema change, and none expected in `printed.py`. To merge cleanly with `feat/sotp`: measures in the `result` group, metric in a new module.

1. **Measures**: `data/printed_measures.toml` (seven), `tests/test_printed.py`, `tests/test_printed_checks.py`.
2. **Metric**: new `metrics/ffo.py` and `tests/test_ffo.py`; one hook in `metrics/real_estate.py::block`; `reasons.py` (labels).
3. **Report**: `report.py` (table and its id), `keyfigures.py` (first page), their two `*_real_estate.py` tests, page fit.
4. **Skill**: `property-owner.md` (the ban becomes «never by hand, only the engine's»), `printed-measures.md`, `note-property-owner.md`
   (marker and section 9), `contract.toml` (vocabulary), the three auditors (question the tax and the minorities).
5. **Checks and records**: `tools/mutations.toml`, `tests/test_acceptance_real_estate.py`; amendment to 0017 (point 4, «Left out»), D.2 and
   acceptance 8 of the old spec, README, `docs/PENDIENTES.md`. The note checks (`notecheck.py`) have no property rule: no change expected.

**Acceptance**
1. The eight columns of section 2 come out to the unit, with their differences and percentages.
2. The case of the old review (100 of recurring profit, a revaluation, its deferred tax and minorities) gives 100.
3. Removing any needed term gives a gap naming it; `absent` counts as 0; minorities at 5 % compute with the note, above it are a gap.
4. Insur shows no «FFO» and no multiple on any page. A general company does not change by one byte.
5. Merlin's first page has the two rows and still fits; `payout_epra` still reads 79 %.

## 7. Doubts to settle

1. **Margin on buildings sold from inventories**: left in, so Colonial 2024 is 7 % above EPRA. Removing it is truer to a landlord, and
   costs one more figure per year. Proposal: leave it, and say it in the note.
2. **Hybrids**: asked every year, one more `absent` for most companies; the other way is to warn and not to block.
3. **The name**: «FFO, calculado» is what the owner asked for; the figure is nearer to EPRA Earnings than to most companies' FFO.

## 8. Sources and what was not checked

EPRA BPR Guidelines v1.3 (September 2024), pp. 8-12; Nareit FFO White Paper, 2018 restatement. PDF pages: Merlin accounts 2025, 9, 82, 362,
368, and results FY24 and FY25; Colonial accounts 2025, 13, 71, 76-77, 111, and 2024, 10, 104; Castellum annual report 2025, 114-128, 165;
Insur accounts 2025, 13, 59, 103-106, 146.
Not checked: the engine was not run on these figures. A search by name finds no Castellum filing in the open ESEF register: its column
proves the formula, not that the engine can read it. No German owner was tried. That Colonial and Insur have no hybrids is a word search.
