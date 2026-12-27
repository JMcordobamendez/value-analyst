# FFO of European property owners: figures of the hand test

Date: 2026-12-27. Annex of `2026-12-27-ffo-design.md`: what the tests need, so that nobody looks for it again.

**How to read it.** Pages are PDF pages. Figures are as printed, in the scale given (Insur prints a point for thousands). Two figures
in a row are the parts of one record (`--part`). The passage is as `valor pdf-text` gives the page, which is not always the order of the
eye. Every figure and passage here went through the page check of `printed.py` (`_quoted_on` and `_check_figure`) on 2026-12-27 and
was accepted, except those marked as tags. The command `valor printed-measure` itself was not run: it needs the company stored.

`raises` is subtracted from the profit and `lowers` is added. `absent` counts as 0.

## Documents

| Key | Document | Pages | SHA-256 | Where |
|---|---|---|---|---|
| MER25 | Merlin, consolidated accounts and directors' report 2025, English | 377 | `2070c67198bb0b187747a19f49fbd914c091a656e8ff918547c00bc014418712` | https://ir.merlinproperties.com/wp-content/uploads/2026/04/CCAACC-Merlin-Properties-2025-EN_EINF-Fully-Searchable.pdf (by its 377 pages; not downloaded again) |
| MERR24 | Merlin, results report FY24 | 56 | `c4e57cd74e2fdbcef03e07009e019af8bef8700cf70d49bd1041aded97c71098` | https://ir.merlinproperties.com/wp-content/uploads/2025/02/Results-report-FY24-1.pdf |
| COL25 | Colonial SFL, consolidated accounts 2025, English | 111 | `a8d83f310c6a65f647aadf496c26a0a9cec1cd6e3860e6baf0a5da00e72c2cf4` | https://www.colonial-sfl.com/en/financial-information-accounts-and-reports (page that links it) |
| COL24 | Colonial, consolidated accounts 2024, English | 104 | `6aea94dcf46958f04cd3bdd09d32c3d31ca709454fae9cce4f96362d17173830` | the same page |
| CAS25 | Castellum, annual report 2025 | 169 | `f1e31b2b2ddd469d6ac00cc19dce5181024a98bbcc3047897dc8a34fc5552e3b` | https://storage.mfn.se/963638c8-0fda-4368-85b6-1559341d193e/castellum-annual-report-2025.pdf |
| INS25 | Insur, consolidated accounts 2025, Spanish | 310 | `75772d9e6be3194730f5aca96ff333bfbbabe59dfb862058ec18cda7c57338b0` | https://grupoinsur.com/storage/Accionistas/InformacionEconmicaFRA/CCAA2025Consolidadas.pdf |

The PDFs are not in git. Local copies: `~/.cache/re-pdf/` (Merlin 2025, Insur) and `~/.cache/ffo/web/` (the others).

## Merlin 2025

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 786,129 | thousands | MER25, 9 | «Attributable to shareholders of the Parent 786,129» |
| `fair_value_change` | `raises` | 493,846 | thousands | MER25, 9 | «Change in fair value of investment properties Note 7 493,846 (1,067)» |
| `disposal_and_bargain_gains` | `raises` | 9,313 | thousands | MER25, 9 | «Profit/(loss) on disposals of non-current assets Note 7 9,313 5,351» |
| `impairments` | `absent` | – |  | MER25, 368 | «(v) Negative goodwill / goodwill impairment n.a. -» |
| `financial_value_change` | `lowers` | 7,264 | thousands | MER25, 9 | «Changes in the fair value of financial instruments- Note 10 y 14 (7,264) (1,076)» |
| `tax_on_adjustments` | `lowers` | 19,806 | thousands | MER25, 368 | «(x) Deferred tax in respect of EPRA adjustments n.a. (19,806)» |
| `jv_adjustments` | `raises` | 12,147 | thousands | MER25, 368 | «(xii) Non-controlling interests in respect of the above90 12,147» |
| `hybrid_coupon` | `absent` | – |  | MER25, 364 | «i) Hybrid instruments - - -» |
| `trading_margin` | `absent` | – |  | MER25, 368 | «sales of of trading trading properties properties. including -» |
| `epra_earnings` |  | 297,235 | thousands | MER25, 368 | «EPRA Earnings 297,235» |
| `company_ffo` |  | 326,677 | thousands | MER25, 362 | «FFO 326,677 310,833» |
| `diluted_shares` |  | 562,702 | thousands | MER25, 64 | «Weighted average number of ordinary shares outstanding at 31 562,702 509,857» |
| `shareholder_distributions` |  | 236,381 | thousands | MER25, 23 | «Shareholder remuneration 236,381 213,676» |

Expected, EUR thousand: **297,893**; against EPRA Earnings 658 (0.22 %); against `company_ffo` -28,784 (-8.81 %); per share 0.5294; payout 79.4 %.

## Merlin 2024

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 283,759 | thousands | MER25, 9 | «Attributable to shareholders of the Parent 786,129 283,759» |
| `fair_value_change` | `lowers` | 1,067 | thousands | MER25, 9 | «Change in fair value of investment properties Note 7 493,846 (1,067)» |
| `disposal_and_bargain_gains` | `raises` | 5,351 | thousands | MER25, 9 | «Profit/(loss) on disposals of non-current assets Note 7 9,313 5,351» |
| `impairments` | `absent` | – |  | MERR24, 34 | «(v) Negative goodwill / goodwill impairment n.a. -» |
| `financial_value_change` | `lowers` | 1,076 | thousands | MER25, 9 | «Changes in the fair value of financial instruments- Note 10 y 14 (7,264) (1,076)» |
| `tax_on_adjustments` | `lowers` | 5,907 | thousands | MERR24, 34 | «(x) Deferred tax in respect of EPRA adjustments n.a. (5,907)» |
| `jv_adjustments` | `lowers` | 6,326 | thousands | MERR24, 34 | «(xii) Non-controlling interests in respect of the above(2) - (6,326)» |
| `hybrid_coupon` | `absent` | – |  | MERR24, 34 | «(viii) Adjustments related to funding structure n.a. -» |
| `trading_margin` | `absent` | – |  | MERR24, 34 | «(iii) Profits or losses on sales of trading properties including impairment charges in respect - -» |
| `epra_earnings` |  | 294,825 | thousands | MERR24, 34 | «EPRA Earnings - 294,825» |
| `company_ffo` |  | 310,833 | thousands | MERR24, 48 | «FFO 310,833 284,239» |
| `diluted_shares` |  | 509,857 | thousands | MER25, 64 | «Weighted average number of ordinary shares outstanding at 31 562,702 509,857» |
| `shareholder_distributions` |  | 213,676 | thousands | MER25, 23 | «Shareholder remuneration 236,381 213,676» |

Expected, EUR thousand: **292,784**; against EPRA Earnings -2,041 (-0.69 %); against `company_ffo` -18,049 (-5.81 %); per share 0.5742; payout 73.0 %.

## Colonial 2025

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 344,449 | thousands | COL25, 13 | «Net profit/(loss) for the year attributable to the Parent 5 344,449 307,395» |
| `fair_value_change` | `raises` | 132,705 | thousands | COL25, 13 | «Changes in the value of investment property 19.7 132,705 102,399» |
| `disposal_and_bargain_gains` | `raises` | 2,571 | thousands | COL25, 13 | «Net gains/(losses) on sales of assets 19.5 2,571 15,063» |
| `impairments` | `lowers` | 2,886 | thousands | COL25, 13 | «changes in value of assets due to impairment 19.6 (2,886) (1,343)» |
| `financial_value_change` | `lowers` | 6 | millions | COL25, 111 | «(vi) Changes in the value of financial instruments and cancellation costs 6 3» |
| `tax_on_adjustments` | `raises` | 27 | millions | COL25, 111 | «(iv) Deferred tax for considered EPRA adjustments (27) (26)» |
| `jv_adjustments` | `raises` | 1 | millions | COL25, 111 | «in respect of strategic alliances (except where included (1) (1)» |
| `minority_adjustments` | `lowers` | 9 | millions | COL25, 111 | «(x) Non-controlling interests in respect of the above items 9 45» |
| `hybrid_coupon` | `absent` | – |  | COL25, 12 | «Other reserves 493,425 514,079 Retained earnings 2,011,646 1,808,375 Equity attributable to shareholders of the Parent» |
| `epra_earnings` |  | 199 | millions | COL25, 111 | «EPRA Earnings (company-specific pre-adjustments) 199» |
| `company_ffo` |  | 211 | millions | COL25, 111 | «Recurring Net Income (post company specific adjustments) 211» |
| `diluted_shares` |  | 615,452 | thousands | COL25, 41 | «Average number of potential common shares outstanding 615,452» |
| `shareholder_distributions` |  | 183,472 | thousands | COL25, 14 | «Distribution of profits - - - (30,140) (153,332) (183,472)» |

Expected, EUR thousand: **199,059**; against EPRA Earnings 59 (0.03 %); against `company_ffo` -11,941 (-5.66 %); per share 0.3234; payout 92.2 %.

## Colonial 2024

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 307,395 | thousands | COL24, 10 | «Net profit for the year attributable to the Parent 5 307,395 (1,018,973)» |
| `fair_value_change` | `raises` | 102,399 | thousands | COL24, 10 | «Changes in value of investment property 20.7 102,399 (1,425,820)» |
| `disposal_and_bargain_gains` | `raises` | 15,063 | thousands | COL24, 10 | «Net gain/(loss) on sales of assets 20.5 15,063 3,542» |
| `impairments` | `lowers` | 1,343 | thousands | COL24, 10 | «changes in value of assets due to impairment 20.6 (1,343) (883)» |
| `financial_value_change` | `lowers` | 3 | millions | COL24, 104 | «(vi) Changes in the value of financial instruments and cancellation costs 3 2» |
| `tax_on_adjustments` | `raises` | 11 and 26 | millions | COL24, 104 | «(iv) Taxes on sale of assets (11) (9)» and «(iv) Deferred tax for considered EPRA adjustments (26) (32)» |
| `jv_adjustments` | `raises` | 1 | millions | COL24, 104 | «in respect of strategic alliances (except if included by (1)» |
| `minority_adjustments` | `lowers` | 45 | millions | COL24, 104 | «(x) Minority interests in respect of the above items 45 (194)» |
| `hybrid_coupon` | `absent` | – |  | COL25, 12 | «Other reserves 493,425 514,079 Retained earnings 2,011,646 1,808,375 Equity attributable to shareholders of the Parent» |
| `trading_sales` |  | 106,835 | thousands | COL24, 10 | «Revenue - Inventories 2.6 106,835» |
| `trading_cost` |  | 92,344 | thousands | COL24, 10 | «Cost of sales - Inventories (92,344)» |
| `epra_earnings` |  | 188 | millions | COL24, 104 | «EPRA Earnings (company-specific pre-adjustments) 188» |
| `company_ffo` |  | 193 | millions | COL24, 104 | «Recurring Net Income (post company specific adjustments) 193» |
| `diluted_shares` |  | 576,863 | thousands | COL25, 41 | «Average number of potential common shares outstanding 615,452 576,863» |
| `shareholder_distributions` |  | 143,609 | thousands | COL25, 14 | «Distribution of profits - - - 69,257 (212,866) (143,609)» |

Expected, EUR thousand: **186,785**; against EPRA Earnings -1,215 (-0.65 %); against `company_ffo` -6,215 (-3.22 %); per share 0.3238; payout 76.9 %.

## Castellum 2025

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 938 | millions | CAS25, 114 | «Net income for the year² 938» |
| `fair_value_change` | `lowers` | 2,450 | millions | CAS25, 114 | «Properties 10 -2,450 -1,627» |
| `disposal_and_bargain_gains` | `absent` | – |  | CAS25, 114 | «of which income from property management¹ 4,606 4,819 Changes in value Properties» |
| `impairments` | `lowers` | 4 and 141 | millions | CAS25, 114 | «Financial holdings -4 -5» and «Goodwill 14 -141 -188» |
| `financial_value_change` | `lowers` | 945 | millions | CAS25, 165 | «Change in value on derivatives 945 1.92» |
| `tax_on_adjustments` | `lowers` | 139 | millions | CAS25, 114 | «Deferred tax 8 -139 -232» |
| `jv_adjustments` | `raises` | 268 | millions | CAS25, 165 | «management -268 -0.54» |
| `hybrid_coupon` | `raises` | 349 | millions | CAS25, 116 | «Dividend, hybrid bond - - - - - -349» |
| `epra_earnings` |  | 4,408 | millions | CAS25, 165 | «EPRA Earnings/EPRA EPS 4,408 8.95» |
| `diluted_shares` |  | 492,229 | thousands | CAS25, 114 | «Average number of shares, thousand 492,229» |

Expected, SEK million: **4,000**; against EPRA Earnings -408 (-9.26 %); per share 8.1263.

## Castellum 2024

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 2,357 | millions | CAS25, 114 | «Net income for the year² 938 2,357» |
| `fair_value_change` | `lowers` | 1,627 | millions | CAS25, 114 | «Properties 10 -2,450 -1,627» |
| `disposal_and_bargain_gains` | `absent` | – |  | CAS25, 114 | «of which income from property management¹ 4,606 4,819 Changes in value Properties» |
| `impairments` | `lowers` | 5 and 188 | millions | CAS25, 114 | «Financial holdings -4 -5» and «Goodwill 14 -141 -188» |
| `financial_value_change` | `raises` | 451 | millions | CAS25, 165 | «Change in value on derivatives 945 1.92 -451 -0.92» |
| `tax_on_adjustments` | `lowers` | 232 | millions | CAS25, 114 | «Deferred tax 8 -139 -232» |
| `jv_adjustments` | `lowers` | 689 | millions | CAS25, 165 | «management -268 -0.54 689 1.40» |
| `hybrid_coupon` | `raises` | 351 | millions | CAS25, 116 | «Dividend, hybrid bond - - - - - -351» |
| `epra_earnings` |  | 4,590 | millions | CAS25, 165 | «EPRA Earnings/EPRA EPS 4,408 8.95 4,590 9.32» |
| `diluted_shares` |  | 492,515 | thousands | CAS25, 114 | «Average number of shares, thousand 492,229 492,515» |

Expected, SEK million: **4,296**; against EPRA Earnings -294 (-6.41 %); per share 8.7226.

## Insur 2025

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 39.330 | thousands | INS25, 13 | «Accionistas de la Sociedad Dominante 39.330 24.771» |
| `fair_value_change` | `raises` | 14.322 | thousands | INS25, 13 | «Resultado por variación de valor de inversiones inmobiliarias Nota 10 14.322 8.587» |
| `disposal_and_bargain_gains` | `raises` | 96 | thousands | INS25, 13 | «derivadas de ventas de activos no corrientes Notas 4.d y 10 96 (406)» |
| `impairments` | `absent` | – |  | INS25, 13 | «Otros resultados (52) (74) RESULTADO DE EXPLOTACIÓN 56.167 38.351» |
| `financial_value_change` | `raises` | 22 | thousands | INS25, 13 | «instrumentos financieros a valor razonable (neto) Nota 23 22 92» |
| `tax_on_adjustments` | `lowers` | 4.918 | thousands | INS25, 106 | «(Gasto) / Ingreso IS diferido (4.918) (1.411)» |
| `jv_adjustments` | `absent` | – |  | INS25, 146 | «Actividad de promoción desarrollada a través de sociedades consideradas negocios conjuntos» |
| `hybrid_coupon` | `absent` | – |  | INS25, 12 | «PATRIMONIO NETO: Nota 16» |
| `diluted_shares` |  | 18.335.482 | units | INS25, 53 | «Número medio ponderado de acciones en circulación 18.335.482 18.420.963» |

Expected, EUR thousand: **29,808**; per share 1.6257.

## Insur 2024 (restated)

| Term | Effect | Figure | Scale | Document, page | Passage |
|---|---|---|---|---|---|
| `net_profit_attrib` |  | 24.771 | thousands | INS25, 13 | «Accionistas de la Sociedad Dominante 39.330 24.771» |
| `fair_value_change` | `raises` | 8.587 | thousands | INS25, 13 | «Resultado por variación de valor de inversiones inmobiliarias Nota 10 14.322 8.587» |
| `disposal_and_bargain_gains` | `lowers` | 406 | thousands | INS25, 13 | «derivadas de ventas de activos no corrientes Notas 4.d y 10 96 (406)» |
| `impairments` | `absent` | – |  | INS25, 13 | «Otros resultados (52) (74) RESULTADO DE EXPLOTACIÓN 56.167 38.351» |
| `financial_value_change` | `raises` | 92 | thousands | INS25, 13 | «instrumentos financieros a valor razonable (neto) Nota 23 22 92» |
| `tax_on_adjustments` | `lowers` | 1.411 | thousands | INS25, 106 | «(Gasto) / Ingreso IS diferido (4.918) (1.411)» |
| `jv_adjustments` | `absent` | – |  | INS25, 146 | «Actividad de promoción desarrollada a través de sociedades consideradas negocios conjuntos» |
| `hybrid_coupon` | `absent` | – |  | INS25, 12 | «PATRIMONIO NETO: Nota 16» |
| `diluted_shares` |  | 18.420.963 | units | INS25, 53 | «Número medio ponderado de acciones en circulación 18.335.482 18.420.963» |

Expected, EUR thousand: **17,909**; per share 0.9722.

## Notes on the terms

- **`net_profit_attrib`** is a tag, not a record: `ifrs-full:ProfitLossAttributableToOwnersOfParent`. Seen in the ESEF files of Merlin and
  Colonial; not looked up for Insur; Castellum has none in the register. Its passage is given only to find it on the page.
- **`fair_value_change`**, **`disposal_and_bargain_gains`**, **`epra_earnings`**, **`shareholder_distributions`** and **`diluted_shares`** are measures of today.
- **Weak `absent`s.** Merlin's and Colonial's come from a printed dash or from a list of equity with no hybrid in it. Four prove less, because the
  report has no line that denies the item: `impairments` and `hybrid_coupon` of Insur (an income statement and an equity heading), and
  `disposal_and_bargain_gains` of Castellum (the statement goes from its recurring profit to the value changes).
  Insur's cash flow has 84 thousand of impairment in 2025 (p. 16) and sends to note 20.c, which prints 75 of receivables (p. 115): the other 9
  are not explained. As receivables they are not of this term; if they were not, the figure would rise by 84 at most (0.3 %).
- **Merlin, joint ventures**: the report prints them in line (xii), «Non-controlling interests», with a footnote that says what they are: its share
  of the result less its share of their EPRA Earnings (28,036 − 15,889 = 12,147). It has no minorities (equity of the parent = total).
- **Merlin, tax** without the EPRA table (rule b): 19,667 and 5,760, «Total corporate deferred tax expense 19,667 5,760» (MER25, 82).
- **Colonial, term 5**: the note prints 5,822 and 4,635 thousand of cancelling costs (COL25, 77); the EPRA table, 6 and 3 million.
- **Colonial, term 10** in 2025: not asked, inventories are 0 at the close of 2024 and are not on the balance of 2025.
- **Castellum, tax credited in equity** on the hybrid coupon, left out: «Dividend, hybrid bond […] whereof tax effect» 72 in both years (CAS25, 116).
  The engine would also refuse to add it to the deferred tax: one is printed with a minus and the other without.

## Shares, price, payout and the other checks

`diluted_shares` is the average of the earnings per share note, without treasury shares: not the 563.7 and 627.3 million of the EPRA tables, which are
the shares issued. `shareholder_distributions` is what the parent's shareholders were paid in the year; Colonial's cash flow says 240,306
because it adds 56,834 paid to the minorities. No price was taken for Colonial, Castellum or Insur, and no payout for the last two.

Merlin 2025: 563,724,899 × 12.43 = 7,007 million; over 297,893 thousand, 23.5x. In a report the engine uses its own quote and share count.

| What | Figure | Document, page | Passage |
|---|---|---|---|
| Price of Merlin at 31-12-2025 | 12.43 € | MER25, 61 | «for the fourth quarter amounted to EUR 12.43 and EUR 12.90 per share» |
| Shares behind 23.5x | 563,724,899 | MER25, 368 | «Basic number of shares 563,724,899» |
| Merlin, inventories at the close of 2025 | 55,630 k | MER25, 8 | «Inventories Note 5.2 55,630 54,005» |
| Merlin, inventories at the close of 2024 | 54,005 k | MER25, 8 | «Inventories Note 5.2 55,630 54,005» |
| Colonial, inventories at the close of 2023 (0 at 2024) | 94,677 k | COL24, 9 | «Inventories 12 - 94,677» |
| Colonial, total assets at the close of 2023 | 11,834,597 k | COL24, 9 | «TOTAL ASSETS 12,236,502 11,834,597» |
| Colonial, minorities 2025 | 978,348 k | COL25, 12 | «Non-controlling interests 978,348 1,048,537» |
| Colonial, total equity 2025 (14.3 %) | 6,851,393 k | COL25, 12 | «EQUITY 13 6,851,393 6,725,857» |
| Colonial, minorities 2024 | 1,048,537 k | COL25, 12 | «Non-controlling interests 978,348 1,048,537» |
| Colonial, total equity 2024 (15.6 %) | 6,725,857 k | COL25, 12 | «EQUITY 13 6,851,393 6,725,857» |
| Insur, minorities 2025 | 3.723 k | INS25, 12 | «Participaciones no dominantes Nota 16 3.723 3.541» |
| Insur, total equity 2025 (1.3 %) | 279.029 k | INS25, 12 | «Total patrimonio neto Nota 16 279.029 252.356» |
| Insur, minorities 2024 (restated) | 3.541 k | INS25, 12 | «Participaciones no dominantes Nota 16 3.723 3.541» |
| Insur, total equity 2024 (restated, 1.4 %) | 252.356 k | INS25, 12 | «Total patrimonio neto Nota 16 279.029 252.356» |

Tags of the inventories in the ESEF files: Merlin `ifrs-full:InventoriesTotal` 50,976 (2023), 54,005 and 55,630; Colonial `ifrs-full:Inventories`
94,677 (2023) and 0 (2024), with no fact at the close of 2025.

Definitions for `company_ffo` (`--definition`), found on their page by the same check:

- MER25, 360: «FFO is calculated by deducting the company's non-overhead expenses from the accounting FFO»
- COL25, 103: «recommendations, adjusting certain items recommended by EPRA. to the net profit for the year attributable to the Parent»
- COL24, 96: «recommendations, adjusting certain recommended by EPRA. items to the net profit for the year attributable to the Parent»

## The joint ventures row of Colonial 2025: the quotation, not the tool

The row takes three printed lines and its figures are on the middle one. The eye reads «(ix) Adjustments to items (i) to (viii) in respect of
strategic alliances (except where included through proportionate consolidation) (1) (1)». The engine's text of the page reads:

> (ix) through Adjustments proportionate to items consolidation) (i) to (viii) in respect of strategic alliances (except where included (1) (1)
> (x) Non-controlling interests […]

| Passage tried for 1, COL25 p. 111 | Answer |
|---|---|
| «(ix) Adjustments to items (i) to (viii) in respect of strategic alliances (except where included (1) (1)» | refused, `page_quote_not_on_page` |
| «in respect of strategic alliances (except where included (1) (1) through» | refused, `page_quote_not_on_page` |
| «(1) (1) through proportionate consolidation)» | refused, `page_quote_not_on_page` |
| «in respect of strategic alliances (except where included (1) (1)» | accepted |
| «strategic alliances (except where included (1)» | accepted |

The three refusals are the first three I tried: they put together words that the engine's text has apart. The message is «is not on page 111 of
r.pdf: quote the words as the page prints them (`valor pdf-text …`: the text quotations are compared with)», and it is right: copying from
`pdf-text` works at the first attempt. No change to the tool is needed. The same table refuses «EPRA Earnings (company-specific
pre-adjustments) 199 188» for 199 (`page_figure_not_quoted`): with a plain space, 199 188 could be one figure. The passage has to stop at 199.
