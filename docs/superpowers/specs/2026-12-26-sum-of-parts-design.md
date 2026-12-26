# Sum of the parts: what a group owns, and what its price pays for the rest

Second version, 2026-12-26. **Josemi has not yet read the table of decisions at the end.** He asked for a sum of the
parts in the skill when he wanted a holding analysed. The first version valued only what has a value from outside; this
one also values segments with listed peers (D), because a group that owns all its businesses is the usual case. It adds
a section that any company may have and, later, a kind of company, `holding`. It follows decisions 0016, 0017 and 0019
and the table `price_discount` of `2026-12-26-reader-first-design.md`. It is based on the 2025 reports of
Industrivärden, Exor, Porsche SE, Prosegur with Prosegur Cash, Pluxee, Kesko and its peers, and ABF. Page numbers are
pages of the PDF, not printed ones. Amounts are in millions.

## The shape

**The engine starts from the equity of the balance sheet and replaces the book value of a part only where somebody else
has put a value on it**: a market, an appraiser, the company in its audited accounts or, for a whole business, the
market prices of its listed peers.

    sum = equity of the owners + Σ (value of the part − its carrying amount)

- **Nothing can be left out.** A part that nobody records stays in the equity at book, and the table says so.
- **A value does not add to its own book.** What a part has in the balance sheet leaves when its value enters. Debt,
  pensions, treasury shares, minorities, provisions and recorded taxes are in the equity already: there is no bridge to
  assemble. What remains possible is to record one part twice, and the engine limits it by balance line (C).
- **Nobody types a multiple.** What has a value from outside has one figure. A segment valued with peers has two, the
  lowest and the highest of theirs, computed by the engine from accounts it has stored. What has neither is not valued:
  the table says what the price pays for it, beside its profit.

## What the companies teach

1. **Carrying amount and market value can be far apart in either direction.** Porsche SE carries its Volkswagen stake at
   36,633 (p. 272), and its market value is 16,825 (p. 252): the accounts use a value in use. Prosegur's share of the
   books of Prosegur Cash is 143, and of its market value 762. So book is never shown as a value.
2. **A printed net debt may already hold a part.** Prosegur's 1,204.0 has 172.8 of Telefónica shares taken off (pp. 120
   and 221). Adding Telefónica as a part and using that debt counts it twice, so the engine uses its own debt.
3. **A holding's printed net asset value is not its equity.** Industrivärden prints 191,553 and its equity is 191,018.
   The 535 between them are deferred tax and other items (pp. 59 and 81). Exor's is its equity by definition (p. 151).
4. **A correct passage can carry the wrong name.** Industrivärden's p. 81 gives Ericsson 12,667,500 and 19,500,000
   shares at 252.30, and Skanska 86,052,615 at 90.50. Page 18 gives them the other way round, with the stakes in the
   capital (7.7 and 2.6 %) that fit. The two names are swapped, and no check of arithmetic sees it: a second page does.

## A. For which companies

| Company | Answer |
|---|---|
| Operating group with a listed subsidiary, a listed stake, or surplus property with an appraisal (Prosegur) | **Section offered**, `general` |
| Holding of listed stakes, or investment entity under IFRS 10 (Industrivärden, Exor, Porsche SE) | **Section and kind `holding`** (phase 3). Until then `kind_not_ready` |
| Conglomerate of wholly owned businesses (Kesko) | **Section offered**, `general`, with its segments valued with peers (D, phase 2) |
| Segments that are one business in several countries (Pluxee) | **Not offered**, `segments_one_business`: it would be the EV / EBIT of `compare` again |
| No part with a value from outside and no segment with three eligible peers | **Not offered**, `no_valued_part` |
| Property owner or developer | **Not offered**, `parts_not_for_kind`: its net asset value is its sum of the parts and `price_discount` reads it |
| Group that consolidates a bank or an insurer | **Not offered yet**, `financial_part_consolidated`: customers' money is in its debt. A *stake* in one is a part like any other (Handelsbanken at Industrivärden) |
| Bank or insurer; US holding with a SIC code of 6000 to 6799 (Loews); any other SEC filer | Its own design; refused as today; later, with a real case |

**There is a hole today.** `kind_of` looks at property only, so Industrivärden and Exor would be `general` and get a
whole report of meaningless ratios (free cash flow, EV, ROCE, margins). The kind exists to rule them out. **Detection**,
on the latest balance, after the bank, insurer and property tests: the largest non-overlapping sum of these `ifrs-full`
tags is at least 50 % of the assets: `InvestmentAccountedForUsingEquityMethod`,
`NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss`,
`FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue` and
`FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOtherComprehensiveIncome`. It gives a
candidate and a person answers. Measured: Industrivärden 99 %, Porsche SE 94 %, Exor 81 %, Prosegur 5 %; 50 means "most
of what it owns is other companies".

**The session decides** whether to record parts. `valor gaps` lists the lines that could hold one, with their amount.
Not recording is allowed, with its reason in «Lo que no sé».

## B. A part, and its record

One command, `valor group-part <company>`, with `remove <id>`. It takes a page, a passage and a figure exactly as
`printed-measure` does, and uses its code for that.

| Field | Content |
|---|---|
| `--name`, `--year`, `--pdf`, `--quote`, `--reason` | As in `printed-measure`. The date is the close of that year: a figure of another day is refused |
| `--method` | `market`, `appraised`, `stated` or `book` (below) |
| `--held` | `consolidated`, `associate`, `financial` or `property` |
| `--share` | Share of the capital owned, with its page. Required for `consolidated` |
| `--value`, or `--shares` with `--price` | Printed amount, or both factors. With all three, they must agree to the rounding of the digits printed |
| `--carrying` | What the balance sheet has for it, with its page. Not for `consolidated`: the engine computes it |
| `--from <company>` | Only `consolidated`: the listed subsidiary, already fetched, with the same closing date |
| `--result` | Only `consolidated`: its line in the segment note, in the measure of the group's total |
| `--definition` | Required for `appraised` and `stated`: who valued it, how, and the level of fair value |
| `--second-page`, `--second-quote` | Required for `market`: a passage of another page or report with the name and the same number of shares, or the same stake (lesson 4) |

| Method | What it is | Not |
|---|---|---|
| `market` | Listed price at the closing day times the shares owned, or that product as the company prints it | An average price; a price of another class |
| `appraised` | Property valued by an independent appraiser named or described as such | Value in use |
| `stated` | A fair value that the company gives in its audited accounts for that day, with no price for those same shares: unlisted stakes (level 2 or 3), funds, Porsche AG's ordinary shares | Value in use of an impairment test; "strategic value" of a presentation |
| `book` | Recorded only to name it. **It never changes the sum** | |

**Refused, always**: a multiple typed by the session or printed by anyone, a discounted cash flow, a sum of the parts or
a target of an analyst, a press figure, a target of management. A transaction in the part itself is evidence for the
prose, not a method.

`--self` records the owner's own market value at the close: shares in circulation and price (Prosegur, Exor), or the
amount that the company prints when it has several classes (Industrivärden, p. 44). A peer uses the same record.

One catalogue entry is new, `group_segment_result`, with its definition: the total of the segment note, with what is not
allocated. `nav` opens to these companies with a new basis, `holding`, which asks for a definition instead of an
appraiser.

**Prices of the stakes** are the closing prices printed in the report: decision 0001 found no lawful automatic source
for Europe, and these have a page and one day for every part and for the owner. Values stay in the currency of the
report; a price in another one (CNH, 9.22 USD) is converted at the ECB rate of that day.

## C. Formulas

`E` equity of the owners. `V` and `B` value and carrying amount of the parts with `market`, `appraised` or `stated`. `C`
own market value at the close. `D` net debt and `M` minorities, both outside the subsidiaries taken with `--from`.

| Figure | Formula |
|---|---|
| Carrying amount of a consolidated part | share × equity of the owners of the subsidiary |
| Sum | `E + V − B` |
| What the price pays for the rest | `C + D + M − V` |
| Book value of the rest | `E + D + M − B` |
| Profit of the rest | group total − Σ `--result` |
| Times that profit | paid / profit. Loss or zero: «no aplicable» |
| Discount | `1 − C / sum` |

The second and third differ by `C − sum`: a test of the arithmetic.

- **`D`** is the engine's own net debt of the group less that of the subsidiary, by the same function over both filings.
  A printed net debt is never used (lesson 2).
- **`M`** is the group's minorities less those inside the subsidiary's own equity, and less the part of the subsidiary
  that others own. At book. Above 5 % of total equity the figures of the rest are a gap: the limit of `price_discount`.
- **The discount is printed only if the rest is small**: its book value, in absolute terms, at most 5 % of `V`: even if
  that book were worth nothing or double, the discount would move five points at most. Above that, the sum holds an
  operating business at book, so "discount" would be a claim with no support. The rows of the rest are printed instead.

**What the engine checks.** The segment results add up to the recorded total. Each carrying amount fits in the balance
line of its `--held`, and the sum of them too. The subsidiary has the same closing date and currency, and its equity is
the one the group's report prints, when it does (Prosegur, p. 74). The owner is not a part of itself. If a part that is
not consolidated also has a result in the group's total, a closing line says so. **Every balance line that could hold a
part and is not covered by records is named with its amount in a closing line**: a session that records only the parts
worth more than their books shows it.

**What is not in the figures and is said**: tax on the difference between value and book, if it is not in the balance;
the parent's costs (they are in what is not allocated; for a holding, a row, phase 3); a premium for control or a
discount for lack of a market; loans between the group and the subsidiary (Prosegur Cash owes the group 12, net);
pensions, outside `D`.

## D. Segments valued with peers (phase 2)

**1. The measure is the reported operating profit (EBIT) of the segment note**, and nothing else. Its lines, with what
is not allocated, must add up to the operating profit that the engine reads for the group. The peer's is the same line.

- **Not EBITDA**: under IFRS 16 it leaves out the rent, and shops owned and rented stop being comparable. **Not EBITA**:
  few peers print it. **Not adjusted figures**: each company adjusts what it wants. Kingfisher is 16.3 times its
  reported profit and 11.7 times its own adjusted one (469 and 651, p. 129). A closing line gives the segment's
  adjustments.
- A note that gives only an adjusted profit or an EBITDA by segment leaves them unvalued: `segment_measure_not_ebit`.
- **Leases**: EBIT under IFRS 16 is before their interest, so they are debt on both sides (`ev_with_leases`). Under US
  GAAP the rent is inside EBIT, so a peer under US GAAP is not eligible.
- **Currency** needs nothing: the multiple is a ratio within the peer's own accounts. **Year ends**: price, debt and
  profit of the peer are of its own annual close, the nearest to the owner's; both dates are printed.

**2. The multiple of a peer** = (market value at its close + `D` + minorities − `N`) / EBIT, all by the engine. `N` are
investments and other holdings whose result is *outside* EBIT. The engine tells which with the income statement: EBIT +
financial result + share of associates = profit before tax puts them outside (Kesko: 631.3 − 125.4 + 4.4 = 510.3). If it
cannot tell, it takes nothing off and says so.

**3. The peers are declared before the engine shows a multiple.** `valor segment-peers <company> --segment --result
--pdf --quote --activity`, with one `--peer <company> --reason` for each: what it sells, to whom and where, with no
figures of price. It is stored with its time. Only then does `valor segment-value <company>` compute. Changing the list
later makes a second record; the first is kept, and a closing line says that the list changed after the multiples were
seen, with the range of both. The auditor attacks what the session knew before.

| A declared peer is not used when | Code |
|---|---|
| Its EBIT is zero or negative, or under half the mean of its last three years | `peer_loss`, `peer_unusual_profit` |
| It is a bank, an insurer, a property company or a holding, or reports under US GAAP | `peer_kind`, `peer_standard` |
| It is not stored, its annual close nearest to the owner's is missing, or it has no price of that day | `peer_no_data`, `peer_no_price` |
| Most of its sales are in another activity, by its own segment note | `peer_other_business` |

The session cannot drop a peer for any other reason. **At least three must remain**: with two, the range is only the two
that somebody picked, and `yield_range` asks for three already. Fewer leave the segment in the rest, `few_peers`. Half
of the mean separates a year that is not normal: Solar made 155 after 278 and 558 (p. 21), and Kamux 0.6 after 7.9 and
15.8 (p. 79), which gives 199 times. The limit was set after seeing both, so other sectors must test it.

**The price** comes from the peer's annual report, with page and passage, in the record `--self` (B). Many reports give
averages only: Travis Perkins and Sainsbury (last quarter), Inchcape (three months, and £7.60 "at the date of exercise",
p. 136, which reads like a close and is not). Then it may be recorded by hand with `--price-source` (address, date of
reading), only for the exact day of the close. The table marks it «a mano», and a closing line says so if it sets an end
of the range. With no lawful source for that day the peer is out.

**4. The range is the lowest and the highest of the eligible peers, and the engine says who sets each end and what it
would be without that peer.** Dropping one at each end was calculated for Kesko and rejected: with the lowest and the
highest, food is 9.1 to 21.7 times, building and technical trade 11.0 to 17.1, and the price pays 5,699 or −293 for the
car trade; without one at each end, 12.7 to 13.4, 16.3 to 16.6, and 3,417 or 3,103, which is 43 or 39 times its profit.
−293 means that, at the highest multiples, the price pays less than the two valued businesses alone. The second range
looks precise, and is not: its width is the distance between two companies that happen to be in the middle. And it drops
Axfood, the only Nordic food retailer of the four, and Grafton, the only builders' merchant of the other four. A wide
range is the true answer: with these peers, the price of Kesko does not tell what its car trade is worth. The odd peer
is handled before, by a rule on its profit and not on its multiple.

**5. The formula takes the debt once, for the whole group**, so no debt or carrying amount per segment is needed.

| Figure | Formula |
|---|---|
| What the price pays for all the businesses, `T` | `C + D + M − N − V` (`V`, parts valued from outside; they are not in `N`) |
| Its book value | `E + D + M − N − B` |
| Share of the costs not allocated | `f = 1 + U / Σp`, with `U` negative and `Σp` the profit of all the segments |
| Value of a segment, low and high | `p × multiple × f` |
| **Some segment without value**: what the price pays for the rest | `T − Σ values`, and its times over `p × f` of the rest |
| **All with value**: sum, low and high | `Σ values + V + N − D − M`; discount or premium `1 − C / sum` |

- **Costs not allocated** are capitalised at the multiples of the segments they serve, in proportion to profit. Leaving
  them out would add 226 to 481 to Kesko; a multiple of their own would be a choice.
- The last formula is the one of C with the operating block replaced at once: `E + (V − B) + (Σ values − book)`. That
  identity is a test. Minorities are at book, with the limit of 5 % of C.
- **Double counting is refused**: a segment that contains a subsidiary recorded with `--from` (`segment_holds_part`); an
  associate whose result is inside the segment's EBIT and is also a part or in `N` (Kesko's joint ventures, 171.3 at
  book, give 19.5 inside building and technical trade); a segment recorded twice; two segments with the same peers, or
  that the report itself calls similar (`segments_one_business`).
- **A segment with a loss, or a profit of zero, is never valued**: it stays in the rest (`segment_loss`).
- Pensions are in no EV here, the owner's or the peers'. A closing line gives the owner's net amount.

## E. What is printed

In section 4, under «### Las partes y lo que paga el precio», one table, `sum_of_parts`, and a paragraph. Twelve parts
at most: the smallest of the others are joined. No chart: the table is the figure. **Nothing on the first page** for a
`general` company. For Prosegur:

| 31-12-2025, M EUR | Cómo se valora | En libros | Valor |
|---|---|---|---|
| Prosegur Cash (81,45 %) | Precio de cierre, 0,63 € | 143,2 | 762,0 |
| Telefónica (0,87 %) | Precio de cierre | 172,8 | 172,8 |
| Inmuebles de Buenos Aires | Tasación independiente | 49,4 | 67,8 |
| **Partes con un valor de fuera** | | **365,4** | **1.002,5** |
| Capitalización de Prosegur | Precio de cierre, 2,60 € | | 1.385,1 |
| Más deuda neta y minoritarios fuera de Prosegur Cash | Balance | | 723,6 |
| **Lo que el precio paga por el resto del grupo** | Resta | **1.078,7** | **1.106,1** |
| Resultado del resto (EBITA ajustado, según la empresa) | Nota de segmentos | | 118,5 |
| Veces ese resultado | | | 9,3 |

With segments valued with peers, the same table has two amount columns. Kesko, whose car trade has only two readable
peers (Bilia; Kamux is out by its profit) and stays in the rest:

| 31-12-2025, M EUR | Resultado | Veces, mín. y máx. | Mínimo | Máximo |
|---|---|---|---|---|
| Alimentación (4 comparables) | 416,6 | 9,1 – 21,7 | 3.619 | 8.678 |
| Construcción y técnica (4 comparables) | 159,2 | 11,0 – 17,1 | 1.676 | 2.609 |
| **Negocios valorados con comparables** | 575,8 | | **5.295** | **11.287** |
| Lo que el precio paga por todos los negocios | 631,3 | 17,4 | 10.994 | 10.994 |
| **Lo que el precio paga por el resto: automóviles** | 82,4 | | **5.699** | **−293** |
| Veces su resultado, con su parte de los costes comunes | 79,0 | | 72,1 | no aplicable |

> Los múltiplos son los de empresas cotizadas parecidas, cada una en su cierre. No dicen lo que vale cada negocio.
> Los valores ya descuentan los costes comunes sin repartir, 26,9.
> Alimentación: el mínimo lo pone Colruyt (sin ella, 12,7) y el máximo, Axfood (sin ella, 13,4).
> De 21 comparables elegidos se usan 8. Los demás, con su motivo, están en el anexo.

When every segment has a value, the last two rows are replaced by «Suma de las partes», «Capitalización» and «Descuento
(−) o prima (+) del precio», each with its two columns. **There is no middle column, no average and no row per share**,
and the paragraph may not say one (`check-note`: a figure between the two ends that is not in the run fails already). If
the low sum is zero or negative its discount is «no aplicable». If the price is between the two sums, the engine adds:
«El precio está dentro del intervalo: esta cuenta no dice si hay descuento». The annex has the table `segment_peers`:
peer, close, price, EV, EBIT, multiple, or the reason why it is not used.

For a holding the last rows are the equity, the difference between the parts and their books, **«Patrimonio con las
partes a ese valor»**, «Capitalización», «Descuento (−) o prima (+)» and the company's own net asset value.

Closing lines, always, written by the engine:

> Es una cuenta con cifras publicadas y precios del mismo día, el del cierre. No dice lo que vale la acción ni lo que
> debería valer. El descuento de una sociedad de cartera puede durar siempre.
> De las partes, el 93 % se valora con precio de mercado y el 7 % con tasación; el 0 % con valor declarado por la empresa.
> Siguen en libros, dentro del resto: participaciones por puesta en equivalencia, 260,7; otros activos financieros, 47,3.
> No se descuentan los impuestos de vender: la diferencia entre valor y libros es de 637,2.

**How it differs from a price target.** There is **no value per share** and no row that a price "should" reach; the only
per-share figure is the company's own, as `nav_per_share`. A per-share figure in the prose fails already
(`uncited_number`). In `delivery.py`, `VERDICT` gains, for the prose only: «vale(n)», «valdría(n)» or «debería(n) valer»
with an amount «por acción»; «potencial» or «recorrido» «alcista» or «de revalorización»; «upside»; «valor
justo/razonable/intrínseco de la acción».

**The company's own net asset value** is shown beside ours, and the paragraph says which items make the difference, with
their passages, or that it is not known. Ours is not corrected to match.

## F. The interrogation and the checks

A fourth group, `parts`, at the end of `GROUPS`, asked once for all the records and only if there are any. Its three
mandatory questions, and a fourth when there are peers:

1. **Is each part what its name says, on that date, and not in another line too?** Go to the second page. Is the net
   debt, the total profit or another part holding it already?
2. **What is still at book or outside, and does it change the reading?** Go through the closing line; debt, guarantees
   and minorities inside the parts; taxes; what management says of selling.
3. **What would the reader wrongly conclude?** Who controls the group, what has the discount been in past years, who
   could close it, and is the profit of the rest a normal year?
4. **Would another careful person have chosen these peers?** Name the obvious ones that are missing and the ones there
   for their multiple. Is the segment really their business (country, margin, owned or rented shops)? Is its profit of a
   normal year, and what do transfer prices and allocated costs do to it?

The judge receives the records with their pages, as for `printed_measures`. Every declared value (`stated`) is attacked:
who values it, and what a sale or a flotation gave since (Exor's Via Transportation: 660 when it was listed in
September, 348 at the close, p. 121).

**`check-note`**: the run has records, so the table and its heading are in the note; the judgement `[juicio:
partes.valoracion=…]` is there with its sources; a difference with the company's net asset value has a passage; the new
phrases of `VERDICT`. **`check-pdf`**: nothing new; the table is kept on one page.

## G. The kind `holding` (phase 3)

It uses the registry of kinds, the pending codes and the rule-out table that the banks design builds. Phases 0 to 2 need
nothing of the sibling designs.

- **Ruled out**, with the reason «sociedad de cartera»: revenue growth and margins, free cash flow and its yields, EV
  and its ratios, ROCE and ROIC, net debt / EBIT, the current ratio, Graham's criteria on profits, `compare`.
- **Kept**: equity, equity per share and its growth, debt, dividends, shares, price / book.
- **Added**: net debt / value of the parts; the parent's costs over the value of the parts, with the company's
  definition; share of the sum in the largest part. The discount goes on the first page here, with its date, because it
  is what this company is about.

The section is compulsory for this kind: without valid parts the answer is `holding_parts_pending`, not a report.

## H. Companies outside SEC and ESEF

**They stay outside**, and Sun Hung Kai & Co., of Hong Kong, is one of them: the skill limits PDF import to Europe and
Switzerland (`references/pdf.md`), and it is a financial group. That limit is written in the skill only:
`pdf/importer.py` accepts any country once a European issuer was fetched, and would store such a report as `general`.
**Phase 0 makes it a refusal**, `pdf_country_not_supported`.
## Acceptance

Tolerance: the last digit shown here. Calculated by hand from the reports.

**1. Prosegur, rest of the group** (consolidated accounts 2025; `Cash` is the 2025 report of Prosegur Cash):

| Input | Value | Page |
|---|---|---|
| Equity of the owners; minorities | 720.5; 81.6 | 16 |
| Financial liabilities + leases − cash | 2,646.8 + 136.1 − 1,180.3 = 1,602.5 | 16 |
| Shares − treasury; price | 545,026,866 − 12,295,374; 2.60 → **1,385.1** | 68, 69, 224 |
| Prosegur Cash: shares, price, stake | 1,484,913,487 × 0.63 × 81.45 % = **762.0** | Cash 55, 177; 71 |
| Its owners' equity; minorities; net debt | 175.8; 44.3; 1,804.4 + 99.0 − 1,019.7 = 883.6 | Cash 15 |
| Telefónica; Buenos Aires, appraisal and book | 172.8; 67.8 and 49.4 | 61; 55 |
| Adjusted EBITA: group, Cash | 356.7; 238.2 | 38 |

`D` = 718.9; `M` = 81.6 − 44.3 − 32.6 = 4.6 (0.6 % of equity); sum 1,357.7; **the price pays 1,106.1 for the rest,
against 1,078.7 in its books: 9.3 times 118.5**. No discount is printed: the rest is 108 % of the parts. The 50 % of
Movistar Prosegur Alarmas (237.3 at book, p. 60) stays inside the rest and is named; its loss of 1.9 is in the 118.5 (p.
186).

**2 to 4. Holdings** (annual reports 2025; Industrivärden in SEK, the others in EUR):

| | Industrivärden, listed stakes | Exor, investment entity | Porsche SE, equity method |
|---|---|---|---|
| Parts, value | 197,473 (p. 18), all but 500 at market | 26,594 listed, 3,172 unlisted, 305 at FVTOCI, 5,351 funds and Lingotto (pp. 121 to 123) | Volkswagen 16,825 at market (p. 252); Porsche AG 5,585, `stated` (p. 257) |
| Parts, book | The same (p. 59) | The same | 36,633 (p. 272); 5,634 (p. 257) |
| Equity | 191,018 | 33,241 (p. 106) | 37,817 (p. 200) |
| **Sum** | **191,018** | **33,241** | **17,960** (37,817 − 19,857) |
| Own market value | 179,325 (p. 44) | 202,231,958 × 72.45 = 14,662 (pp. 25, 150) | 12,225.5 (p. 13) |
| **Discount** | **6.1 %** | **55.9 %** | **31.9 %**; the rest is 2.9 % of the parts |
| The company's | 191,553 and 6.4 % (p. 81) | 33,241 and 56 % (pp. 24, 25) | 17.8 billion and 31 % (p. 14) |

Industrivärden's difference, 535, is 284 of deferred tax, 111 and 203 of other liabilities, less 14 and 49 of other
assets. Porsche SE was not found in the index of ESEF filings, so it is a test of the arithmetic.

**5. Kesko, a conglomerate of wholly owned businesses** (annual report 2025):

| Input | Value | Page |
|---|---|---|
| Operating profit: food, building and technical, car trade, common functions, group | 416.6; 159.2; 82.4; −26.9; 631.3 | 127 |
| `D`: interest-bearing 1,475.2 + leases 2,097.5 − cash 166.2 | 3,406.5 | 118 |
| `E`; `M`; `N` = 263.2 − 171.3 of joint ventures + 15.7 | 2,797.7; 29.0; 107.6 | 118, 154 |
| Market value, A and B shares without treasury shares | 7,666 | 12 |

Peers, declared before any multiple was calculated; market value, then EV, in their own currency:

| Peer, close | Price (page) | Market value; EV | EBIT | Times |
|---|---|---|---|---|
| Colruyt, 31-03-2026 | 36.28 (31) | 4,321; 4,210 | 464.9 | **9.1** |
| Ahold Delhaize, 28-12-2025 | 34.57 (28) | 30,659; 45,099 | 3,542 | 12.7 |
| Jerónimo Martins, 31-12-2025 | 20.26 (web report) | 12,749; 16,166 | 1,207 | 13.4 |
| Axfood, 31-12-2025 | 290.20 (161) | 62,928; 77,576 | 3,572 | **21.7** |
| Grafton, 31-12-2025 | 936.0p (111) | 1,796; 1,919 | 174.8 | **11.0** |
| Kingfisher, 31-01-2026 | 337.5p (95) | 5,771; 7,647 | 469 | 16.3 |
| Wickes, 27-12-2025 | 235.5p (109) | 546; 1,174 | 70.6 | 16.6 |
| Byggmax, 31-12-2025 | 54.90 (63) | 3,219; 5,229 | 306 | **17.1** |
| Solar, 31-12-2025: `peer_unusual_profit` | 202.00 (38) | 1,617; 3,288 | 155 | (21.2) |

`f` = 0.9591; `T` = 10,994, book 6,126. Values 5,295 and 11,287; the price pays 5,699 or −293 for the car trade. **No
sum and no discount: `few_peers`.** Sainsbury, Travis Perkins, Inchcape and Vertu are out with `peer_no_price`; Tesco,
Carrefour, DIA, Rexel, Hornbach and Alligo with `peer_no_data`.

*Arithmetic of the full mode*, with inputs that the rules refuse, so a test and not a case: car trade at 6.4 (Inchcape
at its average price) and 15.7 (Bilia) gives values of 5,801 and 12,525, **sums of 2,473 and 9,197** and, against 7,666,
a premium of 210 % and a discount of 16.6 %. Debt makes the range of the sum wider than that of the multiples.

**6. Pluxee, refused** (annual report, fiscal 2025): three segments with recurring EBITDA of 197, 207 and 67 (p. 129),
which are groups of countries with "similar operations"; non-current financial assets of 34 out of 6,399 (p. 117);
associates that contribute zero (p. 116). `segments_one_business`; the run has no table and the note is the one of
today, byte for byte.

**7. ABF, a segment refused** (ESEF report to 13-09-2025, note 1; printed p. 170): operating profit of Retail 1,120,
Grocery 424, Ingredients 243, Sugar −205, Agriculture 11, central −110, total 1,483. Sugar is `segment_loss`, so ABF can
have the rest and never a sum. The adjusted 1,734 as the total is refused. Its report gives the average price of the
last quarter, £21.57, and not a close: refused as `--self`.

**8. Refused inputs**, each a test that fails first:

- Prosegur's printed net debt, 1,204.0, for `D`; Telefónica recorded twice; «Prosegur valdría 3 € por acción» in prose.
- Exor's 70.00 of March 2026 as its close; Inchcape's £7.60 as its close; Volkswagen's 36,633 as `stated`, a value in
  use.
- Industrivärden's Ericsson from p. 81 with p. 18 as its second page; shares times price that miss the printed amount.
- A subsidiary with another closing date; a part larger than its balance line; a multiple as a method.
- A peer dropped by the session with no code; a list changed after the multiples with no closing line; Kesko's 654.9
  (comparable) as the total; its joint ventures in `N`; a middle figure in the prose.

A `general` company with no records keeps its report, byte for byte (`test_report_baseline.py`).

## Phases, tables and files

Each can be merged alone.

0. **Close the holes.** The `holding` candidate answers `kind_not_ready`; `pdf_country_not_supported`. Small, useful
   today.
1. **The section** for `general` companies: record, formulas, table, skill, auditors. After it, Prosegur has its table.
2. **Segments with peers** (D): the two commands, the multiples, the two amount columns, the annex table, question 4.
   After it, Kesko has its table.
3. **The kind `holding`.** Needs phase 1 of banks. After it, Industrivärden and Exor have a note.
4. **A column «Hoy».** `valor group-part price <id> --price --date --currency --source`, by hand, beside today's price
   of the owner. All or nothing: if a `market` part has no price within five sessions of the owner's (a week, for
   holidays), the column is not made (`dates_do_not_match`). Balance figures stay at the close, and it says so. Single
   share class only. Not for segments with peers.

**Store**: table `group_part` in phase 1 and `segment_peers` (segment, result, activity, peers, reasons, time) in phase
2, in appended migrations. Their numbers are the next ones when merged (V10 today; the sibling branches may take it
first). `group_part` has the columns of `printed_measure`, plus name, method, held, share, carrying, result,
`from_company_id` and second page; unique on company, year and name where `removed_at` is null.

**Files**, phase 1: new `parts.py` (record) and `metrics/parts.py` (formulas), with tests; `store.py`, `cli.py`,
`report.py` (`TABLE_ORDER`, after `price_discount`), `reasons.py`, `marks.py`, `printed.py`, `keyfigures.py`,
`interrogation.py`, `runfile.py`, `auditcopy.py`, `references.py`, `delivery.py`, `notecheck.py`, `printlook.py`, the
catalogue; in the skill, `references/sum-of-parts.md` (new, one page), the steps, templates, agents and `contract.toml`.
Phase 2 adds `metrics/peers.py`, which calls `market.py`; `compare.py` does not change.

## Left out

A value per share; a middle point; a tax on latent gains that nobody publishes; control premiums; history of the
discount as a table; a chart; US filers and US GAAP peers; a listed subsidiary that the engine cannot fetch; groups with
a consolidated bank or insurer; prices of today, until phase 4.

## Risks

- **The result looks more exact than it is.** 9.3 times rests on prices of one day and on a profit that the company
  adjusts. The closing lines and question 3 are the defence.
- **The choice of parts is still a choice.** The closing line of what stays at book shows it; it does not prevent it.
- **The choice of peers decides the ends.** Declaring them first, the closed reasons to drop one and the line "without
  it" show the choice; they do not remove it.
- **The range may be too wide to say anything**, as in Kesko.
- **The note grows** by one table and a paragraph, half a page, plus the annex table, and only when there are records.

## Decisions the owner may want otherwise

| | Decision | Recommendation and reason |
|---|---|---|
| D1 | A range only for segments with peers: lowest and highest, multiples by the engine | **Yes.** A trimmed range looks exact and is not. The price: it may be too wide to conclude anything, as in Kesko |
| D2 | A wholly owned segment gets a value only with three eligible peers and a reported EBIT | **Yes.** Otherwise it stays in the rest, and the table says what the price pays for it |
| D3 | No value per share | **Yes.** It would be read as a target |
| D4 | Holdings are refused until phase 3 | **Yes.** Today they would get a report of meaningless ratios |
| D5 | Prices of the closing day first, today's in phase 4 | **Yes.** They have a page and one date. The cost is a table that may be months old, which it says |
| D6 | The discount on the first page, only for `holding` | **Yes** |
| D7 | Hong Kong stays outside, and the import refuses it | **Yes.** Sun Hung Kai & Co. gets no note, by this design or by the banks' |
| D8 | A peer's closing price may be recorded by hand when its report has none | **Yes**, marked. Without it, many British peers are lost |

## Verified and not

**Verified**: every figure above, read in the text of the PDF (ABF in its ESEF file, the price of Jerónimo Martins in
its web report), and p. 81 of Industrivärden also as an image; the arithmetic, recalculated. The 2025 filings of
Industrivärden, Exor, Prosegur and Prosegur Cash are in the ESEF index; the tags of the first three were read. So are
the filings of Kesko, ABF, Axfood, Ahold Delhaize, Jerónimo Martins, Colruyt and Grafton. The behaviour of the engine
described here was read in the code.

**Not verified**

- The engine was not run on any of these companies: that Industrivärden and Exor pass as `general` is from reading
  `realestate.py`. The debt and cash its function gives for Prosegur may differ from the sum used here (for instance, by
  the other financial assets); the case is then recalculated with its figures, the same way on both companies.
- That Porsche SE has no ESEF filing in the index: a search by name found none, and one by identifier did not answer.
- **Peers**: the engine did not compute any multiple; they come from the balance sheets, and Ahold's from the net debt
  it prints (14,699, p. 17). Kingfisher's shares include those of its employee trust, not found. The filings of
  Kingfisher, Wickes, Byggmax and Solar for these dates were not confirmed in the index (the companies are in it). For
  the peers used, except Byggmax, only two of the three years of the unusual profit rule were read.
- A real group with all its segments valued: none was found, so the full mode has only its arithmetic. Whether three
  eligible peers are usual in other sectors. The income statement test for `N`, with real filings.
- Phase 4 with any real figure; any US filer; Sofina, GBL, Wendel, Alba and Heineken Holding, found in the index and not
  read; how often a tagged sum of stakes reaches 50 % in an ordinary company; the closing prices, against a source other
  than the reports; that Sun Hung Kai & Co. is a financial group (from Josemi's description); the import from Hong Kong.
- How many false alarms the new phrases of `VERDICT` give on the notes already delivered.
