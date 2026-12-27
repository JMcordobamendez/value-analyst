# Sum of the parts: what a group owns, and what its price pays for the rest
Third version, 2026-12-26, after a blind review by three readers: 18 rulings applied, four of them adapted (last
section). **Josemi has not yet read the table of decisions at the end.** Based on the 2025 reports of the companies
named. Pages are pages of the PDF. Amounts in millions.

## First: Sun Hung Kai & Co., the company that started this
Josemi asked for a sum of the parts to analyse this Hong Kong group. **This design does not give it a note** (decision
D1). At 30-06-2026, in HKD: equity of the owners 22,750.5; stakes and funds at fair value 12,033.1 + 3,451.0 + 292.5,
associates 126.3 and joint ventures 515.8, 41 % of assets of 40,388.8, so the test of half the assets does not make it a
holding. It consolidates, with its debt, 63 % of an unlisted lender, United Asia Finance (loans of 11,581, net).
- **What these rules would give**: the portfolio is at fair value already and the lender has no value from outside, so
  the sum would be close to its book value: price / book and little more.
- **What would make it useful**: valuing a consolidated lender with the price / book and price / earnings of listed
  lenders, on its equity and never on EV, because debt is its raw material. That belongs after the banks design, and
  needs the import of a Hong Kong report (that HKFRS equals IFRS in what matters here is to be verified).
- **Until then** the analysis is made by hand outside the tool, as on 2026-12-26, and is never passed off as a note.

## The shape
**The engine starts from the equity of the balance sheet and replaces the book value of a part only where somebody else
has put a value on it**: a market, an appraiser, the company in its audited accounts, or the prices of listed peers.

    sum = equity of the owners + Σ (value of the part − its carrying amount)

- **Nothing can be left out.** A part that nobody records stays in the equity at book, and the table says so.
- **A value does not add to its own book.** What a part has in the balance sheet leaves when its value enters, and debt,
  pensions and minorities are in the equity already. One part recorded twice is limited by balance line (C).
- **Nobody types a multiple.** What has a value from outside has one figure. A segment valued with peers has two, their
  lowest and highest, computed by the engine. For what has neither, there is only what the price pays for it.

## What the companies teach
1. **Carrying amount and market value can be far apart in either direction.** Porsche SE carries its Volkswagen stake at
   36,633 (p. 272), and its market value is 16,825 (p. 252): the accounts use a value in use. Prosegur's share of the
   books of Prosegur Cash is 143, and of its market value 762. So book is never shown as a value.
2. **A printed net debt may already hold a part.** Prosegur's 1,204.0 has 172.8 of Telefónica shares taken off (pp. 120
   and 221). Adding Telefónica as a part and using that debt counts it twice, so the engine uses its own debt.
3. **A correct passage can carry the wrong name, twice.** Industrivärden's p. 81 gives Ericsson 12,667,500 shares and
   Skanska 86,052,615, and Note 11, on p. 67, repeats it, with the stakes swapped too. Pages 18, 33 and 35, and Note 12
   on the same p. 67, have them right. A second page of the same report proves nothing by itself (B).

## A. For which companies
| Company | Answer |
|---|---|
| Operating group with a listed subsidiary, a listed stake, or surplus property with an appraisal (Prosegur) | **Section offered**, `general` |
| Holding of listed stakes, or investment entity under IFRS 10 (Industrivärden, Exor, Porsche SE) | **Section and kind `holding`** (phase 2). Until then `kind_not_ready` |
| Conglomerate of wholly owned businesses (Kesko) | **Section offered**, `general`, with its segments valued with peers (D, phase 3) |
| Segments that are one business in several countries (Pluxee) | **Not offered**, `segments_one_business`: it would be the EV / EBIT of `compare` again |
| No part with a value from outside and no segment with three eligible peers | **Not offered**, `no_valued_part` |
| Property owner or developer | **Not offered**, `parts_not_for_kind`: its net asset value is its sum of the parts and `price_discount` reads it |
| Group that consolidates a bank, an insurer or a material lending or leasing business (Sun Hung Kai & Co., a car maker with its finance arm) | **Not offered yet**, `financial_part_consolidated`: customers' money is in its debt. A *stake* in one is a part like any other (Handelsbanken at Industrivärden) |
| Listed fund; bank or insurer; US holding with a SIC code of 6000 to 6799 (Loews); any other SEC filer | Refused as today; its own design, later, with a real case |

**How `financial_part_consolidated` is reached.** The engine stops by itself the banks and insurers that `esef/scope.py`
sees in the tags. For the rest the session answers before its first record, with the passage of the segment note: `valor
group-part <company> lender none|material|unknown --pdf --page --quote`. `material` refuses every other record;
`unknown` gives a closing line. It is the question of `[juicio: limite.financiera_cautiva=…]`, and `check-note` refuses
a note that disagrees. Kesko leases cars, but all its operating leases bring 79.8 (p. 148), 0.6 % of its sales: `none`.

**There is a hole today.** `kind_of` (`realestate.py`) looks at property only, and only `esef/pipeline.py` calls it:
Industrivärden and Exor would be `general` and get a report of meaningless ratios (free cash flow, EV, ROCE), and
Porsche SE too, from its PDF. **Detection**, on the latest balance and after the bank, insurer and property tests, gives
a candidate, never a kind, and a person answers:

| Source | Test, at least 50 % of the assets |
|---|---|
| ESEF, at `fetch` | The largest non-overlapping sum of these `ifrs-full` tags: `InvestmentAccountedForUsingEquityMethod`, `NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss`, `FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue`, `FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOtherComprehensiveIncome`. Industrivärden 99 %, Exor 81 %, Prosegur 5 % |
| PDF, at `pdf-import` and `pdf-recheck` | A PDF has no tags: total assets less the lines that are not stakes (cash and liquid lines, client funds, receivables, inventories, property, rights of use, goodwill, intangibles). Porsche SE 94 % in one line. It asks too often rather than too little |
| Already stored | The tags are not in the store, so nothing can be tested there. The version of the mapping and of the label table goes up, and the check that exists (`stale_data`, in every report command) asks for one `valor fetch` or `valor pdf-recheck`, which runs the test |

Until it is answered, `report-tables` stops with `kind_undecided`, as today. In `fetch` and, new, in `pdf-import`:

| Answer | What it does |
|---|---|
| `--kind holding --kind-reason` | Phase 0: `kind_not_ready`, nothing stored. From phase 2: the kind |
| `--kind general --kind-reason` | An ordinary report. For a group whose stakes serve its own business. A closing line gives the share of stakes and the reason |
| `--kind property_owner` or `developer`; `--kind auto` | As today |
| None: it is a fund | Nothing is stored, and the session stops as with any fund |

**Where a fund ends and a holding begins**: it is a fund if the report calls it an alternative investment fund, a UCITS
or an investment trust, if a manager outside the group runs it for a fee, or if holders can redeem at net asset value.
Otherwise it is a holding, also as an investment entity under IFRS 10 (Exor) or for the taxman (Industrivärden, p. 66).

**The session decides** whether to record parts. `valor gaps` lists the lines that could hold one. Not recording needs a
reason in «Lo que no sé».

## B. A part, and its record
One command, `valor group-part <company>`, with `remove <id>`. It shares with `valor printed-measure` the checks and the
options `--fiscal-year`, `--pdf`, `--page`, `--quote`, `--scale`, `--currency` and `--reason`. New:

| Field | Content |
|---|---|
| `--name` | The part, as the report calls it. The date is the close of the fiscal year: a figure of another day is refused |
| `--method` | `market`, `appraised`, `stated` or `book` (below) |
| `--held` | `consolidated`, `associate`, `financial` or `property` |
| `--line` | Where the balance sheet has it, asked and never guessed. With `financial`, required: `noncurrent` (non-current financial assets), `liquid` (among the deposits and securities the net debt takes off as liquid), `current` (the other current financial assets, which the net debt does not take off) or `unknown`. With `property`, required: `investment_property`, `plant` or `unknown`. Refused with the others |
| `--share` | Share of the capital owned, with its page. Required for `consolidated` |
| `--value`, or `--shares` with `--price` | Printed amount, or both factors. With all three, they must agree to the rounding of the digits printed |
| `--carrying`, `--less` | What the balance sheet has for it, with its page, and a printed amount to take off it. Not for `consolidated`: the engine computes it |
| `--from <company>` | Only `consolidated`: the listed subsidiary, already fetched, with the same closing date |
| `--group-goodwill` | Only with `--from`: goodwill and acquisition adjustments that the group carries for it, with page; or `--created-by-group` with the passage that says so (C) |
| `--definition` | Required for `appraised` and `stated`: who valued it, how, and the level of fair value |
| `--other-class` | The passage that says that the price of another class of share was used |

| Method | What it is | Not |
|---|---|---|
| `market` | Listed price at the closing day times the shares owned, or that product as the company prints it | An average price; a price of another class |
| `appraised` | Property valued by an independent appraiser named or described as such | Value in use |
| `stated` | A fair value that the company gives in its audited accounts for that day, with no price for those same shares: unlisted stakes (level 2 or 3), funds, Porsche AG's ordinary shares | Value in use of an impairment test; "strategic value" of a presentation |
| `book` | Recorded to name it, and in D to take it out of the businesses. **It never changes the sum** | |

**Refused, always**: a multiple typed by the session or printed by anyone, a discounted cash flow, a sum of the parts or
a target of an analyst, a press figure, a target of management.

**Swapped names.** The engine looks for the recorded number of shares in the whole text of the report. If on any page it
is in the row of another part or company, the record is refused with the pages, `shares_under_two_names`, until
`--settled-by` gives a document of another nature: the **part's own** report or its exchange, with the shares issued.
The engine then checks shares ÷ issued against the stake: Skanska's 32,167,500 and 7.7 % ask for some 418 million
issued; Ericsson's 86,052,615 and 2.6 %, some 3,310 million.

`--self` records the owner's own market value at the close: shares in circulation and price (Prosegur, Exor), or the
amount that the company prints when it has several classes (Industrivärden, p. 44). A peer uses the same record.

**Unlisted class**: in `--self` and in `stated`, if the price of another class was used, `--other-class` is required and
a closing line gives the share of the figure that rests on it. Porsche SE's 12,225.5 values its ordinary shares at the
price of the preference ones (p. 13): half of it. Its Porsche AG, 5,585, is that price plus 7.5 % (p. 257): all of it.

`nav` opens to these companies with a new basis, `holding`, which asks for a definition instead of an appraiser. Prices
are those printed in the report: decision 0001 found no lawful automatic source for Europe. One in another currency
(CNH, 9.22 USD) is converted at the ECB rate of that day.

## C. Formulas
`E` equity of the owners. `V` and `B` value and carrying amount of the parts with `market`, `appraised` or `stated`.
`Cap` own market value at the close. `D` net debt and `M` minorities, both outside the subsidiaries taken with `--from`.

| Figure | Formula |
|---|---|
| Carrying amount of a consolidated part | share × equity of the owners of the subsidiary + what the group carries for it above the subsidiary's own books |
| Sum | `E + V − B` |
| What the price pays for the rest | `Cap + D + M − V` |
| Book value of the rest | `E + D + M − B` |
| Profit of the rest | operating profit of the group − that of each `--from` |
| Times that profit | paid / profit. Loss or zero: «no aplicable» |
| Discount (−) or premium (+), here and everywhere | `Cap / sum − 1` |

The second and third differ by `Cap − sum`: a test. **«El resto»** means one thing in every phase: all that has no value
in the table, with every cost that the group does not allocate.
- **`D` = financial debt + lease liabilities − liquid assets**, by one function for the owner, the subsidiary and the
  peer: `blocks.net_debt` + `blocks.leases`, the terms of `ev_with_leases`. Liquid are `cash`, `liquid_investments`
  (deposits, money market funds) and `marketable_current`, and nothing else. A printed net debt is never used.
- **A stake is not taken off twice.** A `financial` part with a value, said to be `liquid`, is among the lines that
  `D` subtracts besides cash: its carrying amount goes back into `D`, up to what those lines hold outside the
  subsidiaries taken with `--from`. A `current` or `noncurrent` one is in no such line, and nothing goes back. With
  `unknown`, `D` is a gap (`part_liquid_may_hold`) only if those lines, outside the subsidiaries, could hold that part
  whole (its carrying amount, within `FIT`); with several unknown parts one that fits is enough. A subsidiary's own
  records are never read, so they cannot do this.
- **A debt or a lease that nobody tagged is a gap, never zero.** Today `blocks.leases` gives a judged 0 there, and
  `financial_debt` for one of its halves: `D` does not take them. The way out is a record: `total_debt`, which exists
  and wins over the tags, and **`total_leases`, new**, read by `blocks.leases` in the same way ("current and non-current
  lease liabilities, not inside `total_debt`"; zero is accepted with its passage). When a report has leases and prints
  no amount, `--at-most <N>` with the line that holds them counts as zero, if the whole of it would not change whether a
  discount is printed; a closing line says so.
- **`E`** is `equity_attrib`. When the report tags only `Equity`, with no `NoncontrollingInterests` in any of its years
  and no row for them, that is `E`, with J and a closing line. So it is in Industrivärden (p. 59) and Exor (p. 106).
  Read by the parts and the kind `holding` only.
- **`B` of a consolidated part.** The goodwill that the group paid is not in the subsidiary's equity: left out, buying a
  company for 150 with an equity of 100 would create 50 of value on the day. So the group's goodwill for that subsidiary
  is read from its note, less the goodwill in the subsidiary's own balance, which its equity has already. Not given
  apart: `part_goodwill_not_known`, a gap, unless a passage shows that the group created or floated it (Prosegur Cash,
  floated in 2017, p. 71; there the two agree, 468.2 on p. 46 and 467.8 on p. 15 of its report). The equity is checked
  against the group's own figure: 220.1 with minorities (p. 74), the same.
- **`M`** is the group's minorities less those inside the subsidiary's own equity, and less the part of the subsidiary
  that others own. At book. Above 5 % of total equity the figures of the rest are a gap: the limit of `price_discount`.
- **One measure in every phase: the reported operating profit (EBIT)**, when the reports give it for the group and for
  the part. An adjusted one is used only when there is no other, with its own name and **without the row «Veces»**; if
  there is a reported one, it goes in a closing line.
- **The discount is printed only if the rest is small and the sum positive**: the book value of the rest, in absolute
  terms, at most 5 % of the **sum**, not of the parts. Debt makes the difference: with parts of 100, a debt of 50 and a
  rest of 4, that is 7.4 % of the sum of 54, and no discount is printed. Above the limit the sum holds an operating
  business at book, so "discount" would be a claim with no support; the rows of the rest are printed instead.

**What the engine checks.** The carrying amounts, one by one and together, fit in the balance line of their `--held`
and `--line`. The `unknown` ceiling covers every line a named one covers, tagged or not, `liquid_investments`
included; with no figure for the named line it is the one used. And always, besides the ceiling of the line, the sum
of all the parts of that `--held` fits in the `unknown` ceiling, so the order of recording does not matter; the message
says which of the two did not fit. The subsidiary has the same closing date and currency. If a part that is not
consolidated also has a result in the group's total, a closing line says so. **Every balance line that could hold a part and is not covered by records is
named with its amount in a closing line**: a session that records only the parts worth more than their books shows it.
A part is taken off only the line it is said to be in. Beside a part of `unknown` line, a line nothing was taken off
is given whole, «inversiones inmobiliarias, 49,4 en balance (parte de lo valorado puede estar dentro)»; one something
was taken off reads «otros activos financieros, 47,3, descontado lo valorado que está en esa línea (otra parte valorada
puede estar dentro)». When the financial line is the total of the non-current ones and is not below
`associates_investments`, it says «(esta línea puede incluir las participaciones por puesta en equivalencia)», or adds
«y la línea puede incluir …» inside the bracket it already has: never two brackets in a row. A remainder within `FIT`
(0.5 %) of what the parts cover, or that prints below 0.1, is not listed. Associates that were not read
(`not_read_in_pdf`, conflict) get their own sentence, «No se ha leído cuánto suman las participaciones por puesta en
equivalencia: no se sabe cuánto queda de ellas dentro del resto»; a line nobody tagged says nothing. The warning on
the associates stays when `associates_share` has no value.

**Not in the figures, and said**: tax on the difference between value and book, if it is not in the balance; the
parent's costs; premiums for control; loans between group and subsidiary (Prosegur Cash owes 12, net); pensions.

## D. Segments valued with peers (phase 3)
**1. The measure is the reported operating profit (EBIT) of the segment note**, and the same line of the peer.
- **Not EBITDA**: under IFRS 16 it leaves out the rent. **Not EBITA**: few peers print it. **Not adjusted figures**:
  each company adjusts what it wants. Kingfisher is 16.2 times its reported profit and 11.7 its adjusted one (p. 129).
- **Leases**: EBIT under IFRS 16 is before their interest, so they are debt on both sides. Under US GAAP the rent is
  inside EBIT, so a peer under US GAAP is not eligible.
- **Years.** The owner's segment and price are those of its latest fiscal year; the peer's price, debt and profit, those
  of its fiscal year with the nearest close, at most six months away. Both dates are printed. The two years before serve
  only the test of point 4, each as the latest report that has it gives it.

**2. One record for each line of the note.** `valor segment-line <company> --name --result --fiscal-year --pdf --page
--quote`, with `--unallocated` for what the note does not allocate. All the lines are recorded, also losses and
businesses that nobody will value, and they must add up to the operating profit that the engine reads for the group
(Kesko: 416.6 + 159.2 + 82.4 − 26.9 = 631.3). If they do not, nothing is valued: `segment_lines_do_not_add`.

A segment that cannot be valued says the first of these codes that holds, and stays in the rest:
`segment_measure_not_ebit` (the note gives only an adjusted profit or an EBITDA); `segment_loss` (zero counts);
`segment_holds_part` (a subsidiary taken with `--from` is inside); `segments_one_business` (same peers, or called
similar); `few_peers`.

**3. The multiple of a peer** = (`Cap` at its close + `D` + minorities − `N`) / EBIT, by the engine. `N`: holdings with
their result *outside* EBIT.
- **For the peer**, the income statement tells: EBIT + financial result + share of associates = profit before tax puts
  them outside (Colruyt: 464.9 − 19.4 − 4.7 = 440.8, p. 3). If the results are inside (Axfood), or inside and outside
  with one tagged line, nothing is taken off and the annex says so.
- **For the owner**, `N` is the sum of the parts recorded with `--method book`, as associate or financial, that fit in
  their tagged lines. With no records it is zero, and a closing line gives the lines left in. Kesko's 263.2 (p. 118) has
  joint ventures of 171.3 (p. 154) whose result is inside the profit of building and technical trade. No page prints the
  associates alone: they are recorded as 263.2 `--less` 171.3 = 91.9, with other investments of 15.7 (p. 118): 107.6.

**4. The peers are declared before anybody sees a multiple.** `valor segment-peers <company> --line --activity`, with
one `--peer <company> --reason` for each: what it sells, to whom and where, with no figures of price. `valor
segment-value <company>` computes, and **refuses until every declared peer was tried**: fetched or imported, and its
price looked for. `compare` and `report-tables --peers` print EV / EBIT today, so the skill declares before step 5, and
both store which peers they showed and when. If a declared peer had been shown before, or the list changes after the
multiples, a closing line says so, with the range of both lists.

| A declared peer is not used when, in this order | Code |
|---|---|
| It is a bank, an insurer or a lender (Tesco: the engine stops it, for its insurance), a property company, a holding or a fund; it reports under US GAAP | `peer_kind`, `peer_standard` |
| Most of its sales are in another activity, by its own segment note, **with page**. Decided when it is declared, never later | `peer_other_business` |
| The engine tried and stored that there is no report of that close. Not having tried is no reason | `peer_no_data` |
| Its EBIT is zero or negative | `peer_loss` |
| Fewer than two years before that one | `peer_short_history` |
| Its EBIT is under half or over double the mean of the two years before, or that mean is not positive | `peer_unusual_profit` |
| No price of that day, with the page or the address where it was looked for | `peer_no_price` |

The session cannot drop a peer for any other reason, and the note says how many are out and why. **At least three must
remain**: with two, the range is only the two that somebody picked.

**The test of the unusual profit is symmetrical because a very good year misleads as much as a very bad one**, not for
what it does here. It takes out Solar (155 after 278 and 558), Kamux (0.6 after 7.9 and 15.8), DIA (149.4 after −3.8 and
1.6) and also Byggmax (306 after 177 and 123: 2.04 times the mean), by 6 million. The others go from 0.95 to 1.28
(acceptance 5). The limits were set after seeing Solar and Kamux, so other sectors must test them. **The owner's own
segments** take the same test and are not refused: a closing line says that the year is not normal, or that two years
before are not recorded.

**The price** comes from the peer's annual report, in the record `--self` (B). Many reports give averages only (Travis
Perkins, Sainsbury, Inchcape). Then it may be recorded by hand with `--price-source` (address, date of reading), only
for the day of the close. The table marks it «a mano», and a closing line says so if it sets an end of the range.

**5. The range is the lowest and the highest of the eligible peers, and the engine says who sets each end and what it
would be without that peer.** Dropping one at each end was calculated for Kesko and rejected: food goes from 9.3 – 21.7
times to 12.8 – 13.4, building from 11.0 – 16.6 to one company, 16.2, and what the price pays for the car trade from
5,607 or −224 to 3,420 or 3,167. That looks precise and is not: its width is the distance between the companies in the
middle, and it drops Axfood, the only Nordic food retailer, and Grafton, the only builders' merchant. −224 means that,
at the highest multiples, the price pays less than the two valued businesses alone. What the car trade is worth stays
unknown.

**6. The formula takes the debt once, for the whole group**, so no debt or carrying amount per segment is needed.

| Figure | Formula |
|---|---|
| What the price pays for all the businesses, `T` | `Cap + D + M − N − V` (`V`, parts valued from outside; they are not in `N`) |
| Its book value | `E + D + M − N − B` |
| Share of the costs not allocated | `f = 1 + U / Σp`: `U` the unallocated lines; `Σp` the **positive** profits of the segments that are not inside a part valued from outside |
| Value of a segment, low and high | `p × multiple × f` |
| **Some segment without value**: what the price pays for the rest | `T − Σ values` |
| Profit of the rest | `f × Σ positive profits without value + losses`, whole, `+ U` if it is positive |
| **All with value**: sum, low and high | `Σ values + V + N − D − M`, and its discount or premium |

- **Costs not allocated** are capitalised at the multiples of the segments they serve, in proportion to profit. Leaving
  them out would add 230 to 478 to Kesko. A segment with a loss bears none and keeps its loss. If `U` is positive
  (Prosegur's adjusted 7.3, p. 38), `f` is 1, the income stays in the rest and a closing line names it. If the costs
  reach `Σp`, nothing is valued: `costs_exceed_profits`.
- **The rest is the rest of C**: with no segment valued, its profit is `Σp + U + losses`, the group's less that of the
  parts. That identity is a test (ABF: 1,483), and so is `sum = E + (V − B) + (Σ values − book)`.
- **Double counting is refused**: an associate whose result is inside the segment's EBIT and is also a part or in `N`; a
  line recorded twice. Pensions, in no EV here, go in a closing line.

## E. What is printed
In section 4, under «### Las partes y lo que paga el precio», one table, `sum_of_parts`, and a paragraph. Twelve parts
at most: the smallest are joined, under their method when they share it (at market, «Valor a precio de cierre»);
a part with no value or no book value keeps its own row.
**Nothing on the first page** for a `general` company. A price has no decimals in a currency that has none (JPY, KRW);
a part at market recorded by its amount says «Valor a precio de cierre»; a premium carries its «+». For Prosegur:

| 31-12-2025, M EUR | Cómo se valora | En libros | Valor o precio |
|---|---|---|---|
| Prosegur Cash (81,45 %) | Precio de cierre, 0,63 € | 143,2 | 762,0 |
| Telefónica (0,87 %) | Valor a precio de cierre | 172,8 | 172,8 |
| Inmuebles de Buenos Aires | Tasación independiente | 49,4 | 67,8 |
| **Partes con un valor de fuera** | | **365,4** | **1.002,5** |
| Capitalización de Prosegur | Precio de cierre, 2,60 € | | 1.385,1 |
| Más deuda neta y minoritarios fuera de Prosegur Cash | Balance | | 723,6 |
| **Lo que el precio paga por el resto del grupo** | Resta | **1.078,7** | **1.106,1** |
| Resultado de explotación del resto | Cuentas de los dos | | 110,5 |
| Veces ese resultado | | | 10,0 |

With segments, the table has two amount columns. In Kesko, the car trade has one eligible peer and stays in the rest:

| 31-12-2025, M EUR | Resultado | Veces, mín. y máx. | Con los múltiplos más bajos | Con los múltiplos más altos |
|---|---|---|---|---|
| Alimentación (4 comparables) | 416,6 | 9,3 – 21,7 | 3.711 | 8.678 |
| Construcción y técnica (3 comparables) | 159,2 | 11,0 – 16,6 | 1.676 | 2.540 |
| **Negocios valorados con comparables** | 575,8 | | **5.387** | **11.218** |
| Lo que el precio paga por todos los negocios | 631,3 | 17,4 | 10.994 | 10.994 |
| **Lo que el precio paga por el resto: automóviles, con tiendas de deporte** | 82,4 | | **5.607** | **−224** |
| Veces su resultado, con su parte de los costes comunes | 79,0 | | 70,9 | no aplicable |

> Los múltiplos son los de empresas cotizadas parecidas, cada una en su cierre. No dicen lo que vale cada negocio.
> Los valores ya descuentan los costes comunes sin repartir, 26,9.
> Alimentación: el mínimo lo pone Colruyt (sin ella, 12,8) y el máximo, Axfood (sin ella, 13,4).
> De 17 comparables elegidos se usan 7. Fuera: 4 por un beneficio que no es de un año normal, 4 sin precio de cierre,
> 1 que el motor trata como aseguradora y 1 de un negocio que se queda con menos de tres. Los motivos, en el anexo.

When every segment has a value, the last two rows are replaced by «Suma de las partes», «Capitalización» and «Descuento
(−) o prima (+) del precio», in two columns. **There is no middle column, no average and no row per share**, and the
paragraph may not say one (`check-note` already fails a figure that is not in the run). A low sum of zero or less has no
discount: «no aplicable». If the price is between the two sums, the engine adds: «El precio está dentro del intervalo:
esta cuenta no dice si hay descuento». The annex table `segment_peers` has, for each peer, close, price, EV, EBIT and
multiple, or why it is not used.

For a holding the last rows are the equity, the difference between the parts and their books, **«Patrimonio con las
partes a ese valor»**, «Capitalización», «Descuento (−) o prima (+)» and the company's own net asset value. The
paragraph says which items make the difference with ours, or that it is not known; ours is not corrected to match.

Closing lines, always, written by the engine:

> Es una cuenta con cifras publicadas y precios del día del cierre. No dice lo que vale la acción ni lo que debería
> valer. El descuento de una sociedad de cartera puede durar siempre.
> De las partes, el 93 % se valora con precio de mercado y el 7 % con tasación.
> Siguen en libros, dentro del resto: participaciones por puesta en equivalencia, 260,7; otros activos financieros,
> 47,3.
> No se descuentan los impuestos de vender: la diferencia entre valor y libros es de 637,2.
> Resultado del resto: las cifras de los dos informes, antes de eliminar las operaciones entre ellos. Con el resultado
> ajustado de la empresa (EBITA ajustado) sería de 118,5.

The sentence of the methods leaves out those at zero; a share that would round to 100 or to 0 reads «más del 99,9 %»
or «menos del 0,1 %», and whole percentages that would not add up to 100 take one decimal. With no total of the parts,
the sentence on another class of share names the parts that have a value in the table.
No sentence on taxes when value and book print the same; with
the value below the book, «El valor de las partes queda N por debajo de su importe en libros». A table with a discount
adds: «La suma es el valor de las partes, menos la deuda neta y los minoritarios, más el resto a su valor en libros».
«El patrimonio es el total» is said only when the equity has a figure. The note may quote what the table prints and
nothing else: `parts.paid_rest` and `parts.book_rest`; `parts.sum` and `parts.discount` with a discount; `parts.times`
without one.

The first line changes with the case. With peers: «precios del cierre de cada empresa; los de los comparables van del
28-12-2025 al 31-03-2026». With phase 4: «precios de dos días, el del cierre y el que dice la columna».

**How it differs from a price target.** There is **no value per share** and no row that a price "should" reach. In
`delivery.py`, `VERDICT` gains, for the prose only: «vale(n)», «valdría(n)» or «debería(n) valer» with an amount «por
acción»; «potencial» or «recorrido» «alcista» or «de revalorización», and «upside», when they are about the share, the
title, the quotation, the price or the company, or do not say about what (about rents, buildings, land, a portfolio or a
commodity they are free); «valor justo/razonable/intrínseco de la acción»; «el valor por acción es/sería de N» (book and
nominal value per share are free); «arroja/da un valor de N por acción»; «las acciones valdrían/deberían valer N». The
phrases are a net for the plain cases, not a judge of the prose.

## F. The interrogation and the checks
A fourth group, `parts`, at the end of `GROUPS`, asked once, if there are records. Three mandatory questions, and a
fourth with peers:
1. **Is each part what its name says, on that date, and not in another line too?** Read its own report, its goodwill
   included.
2. **What is still at book or outside, and does it change the reading?** Debt, guarantees and minorities inside the
   parts; taxes; what management says of selling.
3. **What would the reader wrongly conclude?** Who controls the group, what has the discount been in past years, who
   could close it, and is the profit of the rest a normal year?
4. **Would another careful person have chosen these peers?** Which obvious ones are missing, and which are there for
   their multiple? Is the segment really their business, and its profit of a normal year?

The judge receives the records with their pages. Every declared value (`stated`) is attacked: who values it, and what a
sale or a flotation gave since (Exor's Via Transportation: 660 when listed in September, 348 at the close, p. 121).

**`check-note`**: with records in the run, the table and its heading are in the note; the judgement `[juicio:
partes.valoracion=…]` is there with its sources; the answer about lenders agrees (A); a difference with the company's
net asset value has a passage; the new phrases of `VERDICT`. **`check-pdf`**: the table is kept on one page.

## G. The kind `holding` (phase 2)
It does not wait for the banks design. The rows it rules out are a short closed list of its own, in data (`kind`, row,
reason), read in one place, so that the registry of kinds of that design can absorb it later.
- **Ruled out**, with the reason «sociedad de cartera»: revenue growth and margins, free cash flow and its yields, EV
  and its ratios, ROCE and ROIC, net debt / EBIT, the current ratio, Graham's criteria on profits, `compare`.
- **Kept**: equity, equity per share and its growth, debt, dividends, shares, price / book.
- **Added**: net debt / value of the parts; the parent's costs over the value of the parts, with the company's
  definition; share of the sum in the largest part. Here the discount goes on the first page, with its date. The section
  is compulsory: without valid parts the answer is `holding_parts_pending`, not a report.

## H. Companies outside SEC and ESEF
The skill limits PDF import to Europe and Switzerland only in words. `pdf/importer.py` (`_company_for`) sends the
issuers of its list `ESEF_COUNTRIES` to `valor fetch` first (`esef_not_fetched`), by country or by ISIN. **An issuer of
any other country is accepted at once** and stored as `general`: a Hong Kong lender would get ratios that mean nothing.
**Phase 0 makes it a refusal that names the reason**, `pdf_country_not_supported`, outside that list and Switzerland.
One line undoes it.
- **It comes after the ESEF check**, so the test of `test_pdf_cli.py` that imports a GB ISIN with country US keeps its
  `esef_not_fetched`. A new test imports a Hong Kong ISIN.
- **Jersey, Guernsey, Isle of Man, Bermuda and Cayman** are seats of companies listed in London and in Hong Kong, so the
  seat decides nothing. They answer `esef_not_fetched` first. With `--no-esef` they are accepted only with
  `--listed-quote` and `--listed-page`: a passage of the report that names a European market of the list.

## Acceptance
Tolerance: the last digit shown here. Calculated by hand from the reports and checked with a script.

**1. Prosegur, rest of the group** (consolidated accounts 2025; `Cash` is the 2025 report of Prosegur Cash):

| Input | Value | Page |
|---|---|---|
| Equity of the owners; minorities | 720.5; 81.6 | 16 |
| Financial liabilities + leases − cash | 2,646.8 + 136.1 − 1,180.3 = 1,602.5 | 16 |
| Shares − treasury; price | 545,026,866 − 12,295,374; 2.60 → **1,385.1** | 68, 69, 224 |
| Prosegur Cash: shares, price, stake | 1,484,913,487 × 0.63 × 81.45 % = **762.0** | Cash 55, 177; 71 |
| Its owners' equity; minorities; net debt | 175.8; 44.3; 1,804.4 + 99.0 − 1,019.7 = 883.6 | Cash 15 |
| Telefónica; Buenos Aires, appraisal and book | 172.8; 67.8 and 49.4 | 61; 55 |
| Operating profit: group, Cash | 326.7; 216.2 → **110.5** | 14; 74 and Cash 13 |

`D` = 718.9; `M` = 81.6 − 44.3 − 32.6 = 4.6 (0.6 % of equity); sum 1,357.7; **the price pays 1,106.1 for the rest,
against 1,078.7 in its books: 10.0 times 110.5**. Cash's profit is "before intragroup eliminations" (p. 74), said in a
closing line, like the adjusted EBITA (356.7 − 238.2 = 118.5, p. 38), with no times. No discount: the rest is 79 % of
the sum. The 50 % of Movistar Prosegur Alarmas (237.3 at book, p. 60) stays in it and is named.

**2 to 4. Holdings** (annual reports 2025; Industrivärden in SEK, the others in EUR):

| | Industrivärden, listed stakes | Exor, investment entity | Porsche SE, equity method |
|---|---|---|---|
| Parts, value | 197,473 (p. 18), all but 500 at market | 26,594 listed, 3,172 unlisted, 305 at FVTOCI, 5,351 funds and Lingotto (pp. 121 to 123) | Volkswagen 16,825 at market (p. 252); Porsche AG 5,585, `stated` (p. 257) |
| Parts, book | The same (p. 59) | The same | 36,633 (p. 272); 5,634 (p. 257) |
| Equity | 191,018 | 33,241 (p. 106) | 37,817 (p. 200) |
| `D` | 5,000 + 2,284 − 1,343 = 5,941 (p. 59) | 3,663 + 5 − 1,408 = 2,260 (pp. 106, 131) | 7,034 − 1,038 − 599 − 298 = 5,099 (p. 288) |
| Book of the rest, and share of the sum | −514; −0.3 % | 79; 0.2 % | 649; 3.6 % |
| **Sum** | **191,018** | **33,241** | **17,960** (37,817 − 19,857) |
| Own market value | 179,325 (p. 44) | 202,231,958 × 72.45 = 14,652 (pp. 25, 150) | 12,225.5 (p. 13), half of it by the other class |
| **Discount** | **−6.1 %** | **−55.9 %** | **−31.9 %** |
| The company's | 191,553 and −6.4 % (p. 81) | 33,241 and −56 % (pp. 24, 25) | 17.8 billion and −31 % (p. 14) |

Industrivärden's difference, 535, is 284 of deferred tax, 111 and 203 of other liabilities, less 14 and 49 of other
assets. **Porsche SE's discount depends on its liquid lines**: without its time deposits (599) and securities (298) the
rest is 1,546, 8.6 % of the sum, and no discount is printed: a second test.

**5. Kesko, a conglomerate of wholly owned businesses** (annual report 2025):

| Input | Value | Page |
|---|---|---|
| Operating profit: food, building and technical, car trade (with the sports chains), common functions, group | 416.6; 159.2; 82.4; −26.9; 631.3 | 127 |
| `D`: interest-bearing 1,475.2 + leases 2,097.5 − cash 166.2 | 3,406.5 | 118 |
| `E`; `M`; `N` = (263.2 − 171.3) + 15.7, **with its two records** | 2,797.7; 29.0; 107.6 | 118, 154 |
| Market value, A and B shares without treasury shares | 7,666 | 12 |

Peers; market value, then EV, in their own currency; EBIT, and its ratio to the mean of the two years before:

| Peer, close | Price (page) | Market value; EV | EBIT; ratio | Times, or reason |
|---|---|---|---|---|
| Colruyt, 31-03-2026 | 36.28 (31) | 4,321; 4,318 | 464.9; 0.99 of the one year read | **9.3** |
| Ahold Delhaize, 28-12-2025 | 34.57 (28) | 30,659; 45,199 | 3,542; 1.26 | 12.8 |
| Jerónimo Martins, 31-12-2025 | 20.26 (web report) | 12,749; 16,166 | 1,207; 1.07 | 13.4 |
| Axfood, 31-12-2025 | 290.20 (161) | 62,928; 77,576 | 3,572; 1.08 | **21.7** |
| Tesco, 28-02-2026 | 480.6p (108) | 30,512; 41,521 | 2,985 | `peer_kind`: tags `InsuranceRevenue`, 826 (13.9) |
| DIA, 31-12-2025 | | | 149.4; mean −1.1 | `peer_unusual_profit` |
| Sainsbury, 28-02-2026 | Average of the quarter (96) | | | `peer_no_price` |
| Grafton, 31-12-2025 | 936.0p (111) | 1,796; 1,919 | 174.8; 1.04 | **11.0** |
| Kingfisher, 31-01-2026 | 337.5p (95) | 5,727; 7,603 | 469; 0.95 | 16.2 |
| Wickes, 27-12-2025 | 235.5p (109) | 546; 1,174 | 70.6; 1.28 | **16.6** |
| Byggmax, 31-12-2025 | 54.90 (63) | 3,219; 5,229 | 306; 2.04 | `peer_unusual_profit` (17.1) |
| Solar, 31-12-2025 | 202.00 (38) | 1,617; 3,288 | 155; 0.37 | `peer_unusual_profit` (21.2) |
| Travis Perkins, 31-12-2025 | Average (94) | | | `peer_no_price` |
| Bilia, 31-12-2025 | | 12,379; 19,914 | 1,271; 0.97 | 15.7; alone, `few_peers` |
| Kamux, 31-12-2025 | | | 0.6; 0.05 | `peer_unusual_profit` (199) |
| Inchcape; Vertu | Averages, or another day (92, 93, 136; 79) | | | `peer_no_price` |

Kingfisher's shares are net of the 13,014,304 of its employee trust (p. 95). `f` = 0.9591; `T` = 10,994, book 6,126;
without the records of `N`, 11,102. Values 5,387 and 11,218; the price pays 5,607 or −224 for the car trade. **No sum
and no discount: `few_peers`.** With Byggmax the high column would be 11,287 and −293. Without it building has exactly
three peers. Carrefour, Rexel, Hornbach and Alligo were looked at and **not tried to the end**: they are not declared
here, and a test declares one and sees `segment-value` refuse.

*Arithmetic of the full mode*, a test with inputs that the rules refuse: car trade at 6.4 (Inchcape, average price) and
15.7 (Bilia) gives 5,893 and 12,456, **sums of 2,565 and 9,128** and, against 7,666, **+199 % and −16.0 %**.

**6. Pluxee, refused** (annual report, fiscal 2025): three segments with recurring EBITDA of 197, 207 and 67 (p. 129),
which are groups of countries with "similar operations"; associates that contribute zero (p. 116).
`segments_one_business`; the note is the one of today, byte for byte.

**7. ABF, a segment refused** (ESEF report to 13-09-2025, note 1; printed p. 170): operating profit of Retail 1,120,
Grocery 424, Ingredients 243, Sugar −205, Agriculture 11, central −110, total 1,483. `Σp` = 1,798, `f` = 0.9388. Sugar
is `segment_loss`, so there is a rest and never a sum: with the first three valued, its profit is 11 × 0.9388 − 205 =
−194.7, «no aplicable». Refused: the adjusted 1,734 as the total; as `--self`, its quarterly average price, £21.57.

**8. What must be recorded by hand**, because the tags or the text do not give it to the engine of today:

| Company | Record |
|---|---|
| Prosegur | `total_debt` 2,646.8: tagged as `OtherCurrentFinancialLiabilities` and `OtherNoncurrentFinancialLiabilities`, which nothing reads. Leases are tagged |
| Prosegur Cash | `total_debt` 1,804.4 (p. 15), if its tags are the same |
| Kesko | `total_debt` 1,475.2: two tags of "other borrowings" that count as zero today |
| Industrivärden | `total_leases --at-most` 314: the group has leases (p. 62) and prints no amount; they are inside other liabilities (111 + 203, p. 59), 0.2 % of the sum |
| Exor | `total_debt` 3,663 (tagged `Borrowings`, not read); `total_leases` 5 (p. 131) |
| Porsche SE | Everything comes from its PDF; `total_leases` 1 (p. 279), and its debt without it; label overrides for time deposits and securities, or the discount is lost |
| Ahold Delhaize | `total_debt` 6,430 and `total_leases` 11,974: the debt it prints, 18,404 (p. 17), is in tags of "other financial liabilities". Its 100 of short deposits and bonds are not read as liquid: 12.8 times and not 12.7 |
| Axfood | `total_debt` 2,700, tagged as loans received |
| Colruyt | `total_debt` and `total_leases`, no tag of either. Its 107.7 of current financial assets hold deposits, a reinsurer's bonds and derivatives (p. 32), so they are not liquid: 9.3 times and not 9.1 |
| Grafton | An override of its own tag for fixed-term deposits (100.0) to `liquid_investments` |
| ABF, Jerónimo Martins | Nothing: debt and leases are tagged |
| Kingfisher, Wickes | Not read in their 2025 filings |

**9. Refused inputs and small cases**, each a test that fails first:
- Prosegur's printed net debt, 1,204.0, for `D`; Telefónica recorded twice; «Prosegur valdría 3 € por acción» or a
  middle figure in prose; an adjusted profit with «Veces»; a multiple as a method; Exor's 70.00 of March 2026 and
  Inchcape's £7.60 "at the date of exercise" (p. 136) as a close; Volkswagen's 36,633, a value in use, as `stated`.
- Industrivärden's Ericsson with 12,667,500 shares from p. 81, and with p. 67 as the second page: refused both times.
  With each part's own number of shares, Skanska's record fits and Ericsson's does not.
- A subsidiary bought for 150 with an equity of 100 and worth 150: its book is 150 and the sum does not move; without
  the goodwill, `part_goodwill_not_known`. Prosegur Cash's 468.2 added on top of its equity: refused.
- Parts of 100 with a debt of 50: a rest of 4 prints no discount, a rest of 0 does. A part larger than its balance line;
  a subsidiary with another closing date; an untagged lease as zero, in the owner and in a peer; `Equity` as `E` in a
  company with a minority row.
- A peer dropped with no code, declared and never tried, or with no price and no page; a list changed after the
  multiples with no closing line; segment lines that do not add up; Kesko's 654.9 (comparable) as the total, or its
  joint ventures in `N`.
- `U` positive with `f` = 1; a loss that keeps its amount; the same rest by C and by D. `--kind` in a PDF import;
  Porsche SE imported with no question asked; a Jersey issuer with and without its passage. A `general` company with no
  records keeps its report, byte for byte (`test_report_baseline.py`).

## Phases, tables and files (each phase can be merged alone, in this order)
0. **Close the holes.** The candidate `holding` in ESEF and PDF, with `kind_not_ready`; `pdf_country_not_supported`;
   `total_leases`. It needs `fix/unread-borrowings`, apart and in progress: an unknown debt tag stops counting as zero.
1. **The section** for `general` companies: record, formulas, table, skill, auditors. After it, Prosegur has its table.
2. **The kind `holding`**, with its own rule-out list. After it, Industrivärden, Exor and Porsche SE have a note.
3. **Segments with peers** (D): three commands, two amount columns, the annex table, question 4. Kesko has its table.
4. **A column «Hoy».** `valor group-part price <id> --price --date --currency --source`, by hand, beside today's price
   of the owner. Not made if a `market` part has no price within five sessions of the owner's (`dates_do_not_match`).
   Balance figures stay at the close, and it says so. Single share class only; not for segments with peers.

Later and apart, after the banks design: a consolidated lender valued with listed lenders, and Hong Kong (D1). **Left
out**: a value per share; a middle point; a tax on latent gains that nobody publishes; control premiums; the history of
the discount; a chart; US filers and US GAAP peers; a listed subsidiary that the engine cannot fetch.

**Store**: table `group_part` in phase 1; `segment_line`, `segment_peers` and `multiples_shown` in phase 3, in appended
migrations that take the next number when merged (V10 today). `group_part` has the columns of `printed_measure` plus the
fields of B; unique on company, year and name where `removed_at` is null.

**Files**: new `parts.py` (record) and `metrics/parts.py` (formulas), and in phase 3 `metrics/peers.py`, which calls
`market.py`; in the skill, a new page `references/sum-of-parts.md`. Each plan lists the modules it changes.

## Risks
- **The result looks more exact than it is.** 10.0 times rests on prices of one day and two reports with mutual sales.
- **The choice of parts and peers is still a choice.** The closing lines show it; they do not remove it.
- **Much is typed by hand**: of the twelve companies of case 8 whose needs are known, ten need a record. And the test
  for holdings in a PDF asks too often: somebody may learn to answer `general` without reading.

## Decisions the owner may want otherwise
| | Decision | Recommendation and reason |
|---|---|---|
| D1 | Sun Hung Kai & Co. gets no note from this design. Its own phase, after the banks: a consolidated lender valued on its equity with listed lenders, and the import from Hong Kong | **Yes.** With these rules the engine would only repeat its book value. Until then, by hand and outside the tool |
| D2 | A range only for segments with peers: lowest and highest, multiples by the engine | **Yes.** A trimmed range looks exact and is not. The price: it may be too wide to conclude anything, as in Kesko |
| D3 | A wholly owned segment gets a value only with three eligible peers and a reported EBIT | **Yes.** Otherwise it stays in the rest, and the table says what the price pays for it |
| D4 | No value per share | **Yes.** It would be read as a target |
| D5 | Holdings before segments: refused until phase 2, with a note after it | **Yes.** Today they would get a report of meaningless ratios, and the request was for a holding |
| D6 | Prices of the closing day first, today's in phase 4 | **Yes.** They have a page and one date. The cost is a table that may be months old, which it says |
| D7 | The discount on the first page, only for `holding` | **Yes** |
| D8 | A peer's closing price may be recorded by hand when its report has none | **Yes**, marked. Without it, many British peers are lost |
| D9 | A peer whose profit doubles its usual one is out, like one that halves it | **Yes**, for symmetry. It costs peers: Byggmax goes by 6 million of profit |

## Verified and not
**Verified**: the figures above, in the text of the reports (ABF, Tesco and DIA in their ESEF files, the price of
Jerónimo Martins in its web report); those of Sun Hung Kai & Co. were read by the controller. The arithmetic, with a
script. The tags of case 8, in the filings, and what the engine does, in the code.

**Four rulings of the review were adapted, because the data did not fit them as written:**
- The group's goodwill is added **less what the subsidiary's own balance has**: all of it would count that part twice.
- Kesko's associates have no printed figure to record: hence `--less`. Industrivärden has leases and prints no amount,
  and a gap would leave it without its discount for ever: hence `--at-most`.
- What is stored has no tags to test: the version of the mapping makes the report ask for a new fetch.

**Not verified**
- The multiples do not come from the engine, which the author did not run: they were calculated from the balance sheets.
- Colruyt's profit to March 2024 in its present perimeter (it would have to pass 1,390 to matter). The 2023 of Grafton
  (183.1) and Kingfisher (580) come from a search that quotes their results. Kesko's segments in 2023, only comparable.
- The shares issued by Skanska and Ericsson, in their own reports. The tags of Prosegur Cash, Kingfisher, Wickes,
  Byggmax, Solar and Bilia for 2025. Whether the engine takes Sainsbury as a lender.
- That Porsche SE has no ESEF filing: one search found none, another did not answer. Its import from PDF, and how often
  the test for holdings asks in ordinary companies.
- That HKFRS equals IFRS in what matters here. A real group with all its segments valued. Whether three eligible peers
  are usual in other sectors. Phase 4 with any real figure. The closing prices, against another source. How many false
  alarms the new phrases of `VERDICT` give.
