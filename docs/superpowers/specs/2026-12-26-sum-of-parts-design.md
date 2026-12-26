# Sum of the parts: what a group owns, and what its price pays for the rest

First version, 2026-12-26, not reviewed. Josemi asked for a sum of the parts in the skill when he wanted a holding
analysed. It adds a section that any company may have and, later, a kind of company, `holding`. It follows decisions
0016, 0017 and 0019 and the table `price_discount` of `2026-12-26-reader-first-design.md`. It is based on the 2025
reports of Industrivärden, Exor, Porsche SE, Prosegur with its subsidiary Prosegur Cash, and Pluxee. Page numbers are
pages of the PDF, not printed ones. Amounts are in millions.

## The shape, and why it is not the first idea

The first idea was a table of parts with a carrying column, a low and a high column, the discount against each, and the
reverse reading. Two pieces stay, the carrying column and the reverse reading. The low and high columns go.

**The engine starts from the equity of the balance sheet and replaces the book value of a part only where somebody
else has put a value on it**: a market, an appraiser, or the company in its audited accounts.

    sum = equity of the owners + Σ (value of the part − its carrying amount)

- **Nothing can be left out.** A part that nobody records stays in the equity at book, and the table says so.
- **A value does not add to its own book.** What a part has in the balance sheet leaves when its value enters. Debt,
  pensions, treasury shares, minorities, provisions and recorded taxes are in the equity already: there is no bridge to
  assemble. What remains possible is to record one part twice, and the engine limits it by balance line (C).
- **No multiple is chosen**, so there is no range to adjust. What has no value from outside is not valued. The table
  says what the price pays for it, beside its book value and its profit.

Low and high were rejected because each multiple in them is a choice of the writer. With one part at 6 to 10 times its
profit, the range says what its two numbers say, and a reader takes the middle for a target. The reverse reading gives
the same information the other way round and with no choice: "the price pays 9.3 times that profit" lets the reader
judge the 9.3.

## What the companies teach

1. **Carrying amount and market value can be far apart in either direction.** Porsche SE carries its Volkswagen stake
   at 36,633 (p. 272), and its market value is 16,825 (p. 252): the accounts use a value in use. Prosegur's share of the
   books of Prosegur Cash is 143, and of its market value 762. So book is never shown as a value.
2. **A printed net debt may already hold a part.** Prosegur's 1,204.0 has 172.8 of Telefónica shares taken off (pp. 120
   and 221). Adding Telefónica as a part and using that debt counts it twice, so the engine uses its own debt.
3. **A holding's printed net asset value is not its equity.** Industrivärden prints 191,553 and its equity is 191,018.
   The 535 between them are 284 of deferred tax, 111 and 203 of other liabilities, less 14 and 49 of other assets
   (pp. 59 and 81). Exor's is its equity by definition (p. 151). Porsche SE takes its portfolio at book and adds 7.5 %
   to the price of the Porsche AG preference shares, because its own are not listed (p. 14).
4. **A correct passage can carry the wrong name.** Industrivärden's p. 81 gives Ericsson 12,667,500 and 19,500,000
   shares at 252.30, and Skanska 86,052,615 at 90.50. Page 18 gives them the other way round, with the stakes in the
   capital (7.7 and 2.6 %) that fit. Every number of p. 81 is right and so is its total; the two names are swapped. The
   image of p. 81 confirms it. No check of arithmetic sees this: a second page does.
5. **The owner's price has a date too.** Exor's p. 150 prints two prices in one row: 72.45 at the close of 2025 and
   70.00 at 11 March 2026. The second against stakes at December is an error that nobody would notice.
6. **The costs of a holding depend on their definition.** Exor's are 29 by its own measure and 93 in its accounts
   (p. 151). Capitalising either would be a choice on top of a choice.
7. **Segments are often one business.** Pluxee's three are groups of countries with "similar operations" (p. 129).

## A. For which companies

| Company | Answer |
|---|---|
| Operating group with a listed subsidiary, a listed stake, or surplus property with an appraisal (Prosegur) | **Section offered**, `general` |
| Holding of listed stakes, or investment entity under IFRS 10 (Industrivärden, Exor, Porsche SE) | **Section and kind `holding`** (phase 2). Until then `kind_not_ready` |
| Group with segments and no part valued from outside (Pluxee; a conglomerate of wholly owned businesses) | **Not offered**, `no_valued_part`. A segment table and its prose are what can be said |
| Valued parts under 10 % of the owner's market value plus net debt and minorities | **Not offered**, `valued_parts_too_small`: it would move nothing |
| Property owner or developer | **Not offered**, `parts_not_for_kind`: its net asset value is its sum of the parts and `price_discount` reads it |
| Group that consolidates a bank or an insurer | **Not offered yet**, `financial_part_consolidated`: customers' money is in its debt. A *stake* in one is a part like any other (Handelsbanken at Industrivärden) |
| Bank or insurer | Its own design |
| US holding with a SIC code of 6000 to 6799 (Loews) | Refused as today |
| SEC filer with another code | Later: no real case was worked |

**A section, not only a kind.** Prosegur is an ordinary company with parts, and its cash flow and returns mean what they
always mean. A holding is different: its revenue is dividends and changes of value, so free cash flow, EV, ROCE, margins
and net debt / EBIT would be printed and mean nothing. Therefore the section belongs to the records (any `general`
company with valid ones has it), and the kind exists only to rule out those figures.

**There is a hole today.** `kind_of` looks at property only, so Industrivärden and Exor would be `general` and get a
whole report of meaningless ratios. **Detection**, on the latest balance, after the bank, insurer and property tests:
the largest non-overlapping sum of these `ifrs-full` tags is at least 50 % of the assets:
`InvestmentAccountedForUsingEquityMethod`, `NoncurrentFinancialAssetsAtFairValueThroughProfitOrLoss`,
`FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue` and
`FairValueOfInvestmentsInEquityInstrumentsDesignatedAsMeasuredAtFairValueThroughOtherComprehensiveIncome`. It gives a
candidate and a person answers. Measured: Industrivärden 99 %, Porsche SE 94 % (from the page), Exor 81 % (another 14 %
is under a tag of its own), Prosegur 5 %. Any limit between 10 and 80 separates them; 50 means "most of what it owns is
other companies".

**The session decides** whether to record parts, and must look when the balance has a tagged equity-method line,
investment property or minorities. `valor gaps` lists those lines with their amount. Not recording is allowed, with its
reason in «Lo que no sé».

## B. A part, and its record

One command, `valor group-part <company>`, with `remove <id>`. It takes a page, a passage and a figure exactly as
`printed-measure` does, and uses its code for that.

| Field | Content |
|---|---|
| `--name`, `--year`, `--pdf`, `--quote`, `--reason` | As in `printed-measure`. The date is the close of that year: a figure of another day is refused |
| `--method` | `market`, `appraised`, `stated` or `book` (below) |
| `--held` | `consolidated`, `associate`, `financial` or `property` |
| `--share` | Share of the capital owned, with its page. Required for `consolidated` |
| `--value`, or `--shares` with `--price` | Printed amount, or both factors. With all three, they must agree within 0.5 % |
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

**Refused, always**: a multiple typed by the session, a discounted cash flow, a sum of the parts or a target of an
analyst, a press figure, a target of management. A transaction of the company in the part itself (it sold 5 % last
March) is evidence for the prose, not a method: accounts under IFRS 9 and 13 already take it in, and an older one is
not a value of today.

`--self` records the owner's own market value at the close: shares in circulation and price (Prosegur, Exor), or the
amount that the company prints when it has several classes (Industrivärden, p. 44).

One catalogue entry is new, `group_segment_result`, with its definition: the total of the segment note, with what is not
allocated. `nav` opens to these companies with a new basis, `holding`, which asks for a definition instead of an
appraiser. The shared ids `shares_outstanding` and `hybrid_capital` come from the banks design and are not defined here.

**Currency.** Values are taken in the currency of the report, as it prints them. If only the price is in another one
(CNH, 9.22 USD), the engine converts at the ECB rate of the closing day.

**Prices of the stakes.** The quote source of today serves US symbols only, and decision 0001 found no lawful automatic
one for Europe. The closing price printed in the report is better: it has a page, and it is of the same day for every
part and for the owner. Prices of today are phase 3, by hand.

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

The second and third differ by `C − sum`, which is the proof of the arithmetic and a test.

- **`D`** is the engine's own net debt of the group less that of the subsidiary, by the same function over both filings.
  A printed net debt is never used (lesson 2).
- **`M`** is the group's minorities less those inside the subsidiary's own equity, and less the part of the subsidiary
  that others own. At book. Above 5 % of total equity the figures of the rest are a gap, as in `price_discount`.
- **The discount is printed only if the rest is small**: its book value, in absolute terms, at most 5 % of `V`. Above
  that, the sum holds an operating business at book, so "discount" would be a claim with no support. The rows of the
  rest are printed instead. The engine decides this, not the session.
- **`--result` must be in the group's total.** If a valued part that is not consolidated also has a result in it
  (associates, rents), a closing line says that the profit includes it, and how much if it is recorded.

**What the engine checks.** The segment results add up to the recorded total. Each carrying amount fits in the balance
line of its `--held`, and the sum of them too. The subsidiary has the same closing date and currency, and its equity is
the one the group's report prints, when it does (Prosegur, p. 74). The owner is not a part of itself. **Every balance
line that could hold a part and is not covered by records is named with its amount in a closing line**: a session that
records only the parts worth more than their books shows it.

**What is not in the figures and is said**: tax on the difference between value and book, if it is not in the balance;
the parent's costs (they are in what is not allocated; for a holding, a row, phase 2); a premium for control or a
discount for lack of a market; loans between the group and the subsidiary (Prosegur Cash owes the group 12, net);
pensions, outside `D`.

## D. What is printed

In section 4, under «### Las partes y lo que paga el precio», one table, `sum_of_parts`, and a paragraph. Twelve parts
at most: those under 2 % of `V` are joined. No chart: the table is the figure. **Nothing on the first page** for a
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

For a holding the last rows are: «Patrimonio de los accionistas, según el balance», «Diferencia entre el valor de las
partes y sus libros», **«Patrimonio con las partes a ese valor»**, «Capitalización», «Descuento (−) o prima (+)», «Valor
neto de los activos, según la empresa» and «Diferencia con el de la empresa».

Closing lines, always, written by the engine:

> Es una cuenta con cifras publicadas y precios del mismo día, el del cierre. No dice lo que vale la acción ni lo que
> debería valer. El descuento de una sociedad de cartera puede durar siempre.
> De las partes, el 93 % se valora con precio de mercado y el 7 % con tasación; el 0 % con valor declarado por la empresa.
> Siguen en libros, dentro del resto: participaciones por puesta en equivalencia, 260,7; otros activos financieros, 47,3.
> No se descuentan los impuestos de vender: la diferencia entre valor y libros es de 637,2.

**How it differs from a price target.** There is **no value per share** and no row that a price "should" reach; the only
per-share figure is the company's own, as `nav_per_share`. The result is what the price pays, not what it is worth. No
word orders the reader («barata», «oportunidad»). A per-share figure in the prose fails already, as `uncited_number`. In
`delivery.py`, `VERDICT` gains, for the prose only: «vale(n)», «valdría(n)» or «debería(n) valer» with an amount «por
acción»; «potencial» or «recorrido» «alcista» or «de revalorización»; «upside»; «valor justo/razonable/intrínseco de la
acción».

**The company's own net asset value** is recorded and shown beside ours. If they differ, the paragraph says which items
make the difference, with their passages, or that it is not known. Ours is not corrected to match.

## E. The interrogation and the checks

A fourth group, `parts`, at the end of `GROUPS`, asked once for all the records and only if there are any. Its three
mandatory questions:

1. **Is each part what its name says, on that date, and not in another line too?** Go to the second page. Is the net
   debt, the total profit or another part holding it already?
2. **What is still at book or outside, and does it change the reading?** Go through the closing line; debt, guarantees
   and minorities inside the parts; taxes; what management says of selling.
3. **What would the reader wrongly conclude?** Who controls the group, what has the discount been in past years, who
   could close it, and is the profit of the rest a normal year?

The judge receives the records with their pages, as for `printed_measures`. A declared value (`stated`) above 25 % of
the sum must be attacked: who values it, and what a sale or a flotation gave since (Exor's Via Transportation: 660 when
it was listed in September, 348 at the close, p. 121).

- **`check-note`**: the run has records, so the table and its heading are in the note; the judgement
  `[juicio: partes.valoracion=…]` is there with its sources; if the company's net asset value differs, the paragraph has
  a passage; the new phrases of `VERDICT`. The rest is what any table has.
- **`check-pdf`**: nothing new. The table is one more of the run and is counted like the others; it is kept on one page.

## F. The kind `holding` (phase 2)

It uses the registry, the pending code and the rule-out table that the banks design builds in its phase 1. Its content:

- **Ruled out**, with the reason «sociedad de cartera»: revenue growth and margins, free cash flow and its yields, EV
  and its ratios, ROCE and ROIC, net debt / EBIT, the current ratio, Graham's criteria on profits, `compare`.
- **Kept**: equity, equity per share and its growth, debt, dividends, shares, price / book.
- **Added**: net debt / value of the parts; the parent's costs over the value of the parts, with the company's
  definition; share of the sum in the largest part. The discount goes on the first page here, with its date, because it
  is what this company is about.
- The parts of `note.md` on moat and growth are about the owner as an allocator: what it bought, sold and paid for.

The section is compulsory for this kind: without valid parts the answer is `holding_parts_pending`, not a report.

## G. Companies outside SEC and ESEF

**They stay outside**, and Sun Hung Kai & Co., of Hong Kong, is one of them. Two reasons, either enough: the skill
limits PDF import to Europe and Switzerland (`references/pdf.md`), and it is a financial group.

That limit is written in the skill only. `pdf/importer.py` checks that a European issuer was fetched first and
accepts any other country: a report from Hong Kong would be stored as `general`. **Phase 0 makes it a refusal**,
`pdf_country_not_supported`.

*Could a hand-fed sum of the parts serve them later?* Not as a separate path: a table typed with no accounts stored
loses the equity, which is what makes omission and double counting impossible here. The honest way is the PDF route,
which already asks for page and passage for every figure, opened to one country after a real case: accounts under HKFRS,
the currency through the ECB rate, and a non-financial group. Until then, the skill may explain in the chat how to read
the company's own published figures, saying that it is no value-analyst note.

## Acceptance

Tolerance: 0.5 % of an amount, 0.1 points of a percentage. Calculated by hand from the reports.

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
Movistar Prosegur Alarmas (237.3 at book, p. 60) stays inside the rest and is named; its loss of 1.9 is in the 118.5
(p. 186).

**2. Industrivärden, listed stakes** (annual report 2025, MSEK): parts 197,473 (p. 18), carried at the same amount (p.
59); equity 191,018; **sum 191,018**; market value 179,325 (p. 44); **discount 6.1 %**. The company: 191,553 (p. 81),
6.4 %; the difference, 535, explained item by item (lesson 3). All the parts but 500 of "Other" at market price.

**3. Exor, investment entity** (annual report 2025): listed 26,594, unlisted 3,172 (p. 121), at FVTOCI 305 (p. 122),
funds and Lingotto 5,351 (p. 123), carried at the same amounts; **sum 33,241**, equal to the equity (p. 106) and to its
net asset value (p. 25); 202,231,958 shares at 72.45 (pp. 25 and 150) = 14,662; **discount 55.9 %**. The company prints
56 % (p. 24).

**4. Porsche SE, equity method** (annual report 2025): Volkswagen 36,633 at book, 16,825 at market (pp. 272 and 252);
Porsche AG 5,634 and 5,585, `stated` (p. 257); equity 37,817 (p. 200); **sum 37,817 − 19,857 = 17,960**; market value
12,225.5 (p. 13); **discount 31.9 %**. The company: 17.8 billion and 31 % (p. 14). The rest is 649, 2.9 % of the parts.
It was not found in the index of ESEF filings, so it is a test of the arithmetic.

**5. Pluxee, refused** (annual report, fiscal 2025): three segments with recurring EBITDA of 197, 207 and 67 (p. 129),
non-current financial assets of 34 out of 6,399 (p. 117), associates that contribute zero (p. 116). `no_valued_part`;
the run has no table and the note is the one of today, byte for byte.

**6. Refused inputs**, each a test that fails first:

- Prosegur's printed net debt, 1,204.0, for `D`; Telefónica recorded twice.
- Exor's 70.00 of March 2026 as its price at the close (the passage names two dates).
- Industrivärden's Ericsson from p. 81 with p. 18 as its second page.
- Volkswagen's 36,633 as `stated`: a value in use.
- A `market` part whose shares times price miss the printed amount by more than 0.5 %.
- A subsidiary with another closing date; a part larger than its balance line; a multiple as a method.
- «Prosegur valdría 3 € por acción» in the prose.
- A `general` company with no records: its report does not change by one byte (`test_report_baseline.py`).

## Phases, tables and files

Each can be merged alone.

0. **Close the holes.** The `holding` candidate answers `kind_not_ready`; `pdf_country_not_supported`. Small, useful
   today. If the banks registry is not merged, the candidate goes in `realestate.py` as those of today do.
1. **The section** for `general` companies: record, formulas, table, skill, auditors. After it, Prosegur has its table.
2. **The kind `holding`.** Needs phase 1 of banks. After it, Industrivärden and Exor have a note.
3. **A column «Hoy».** `valor group-part price <id> --price --date --currency --source`, by hand, beside today's price
   of the owner. All or nothing: if any `market` part above 2 % of `V` has no price within five sessions of the owner's,
   the column is not made (`dates_do_not_match`). Balance figures stay at the close, and it says so. Single share class
   only.
4. **A range, only if you ask for it after reading real notes.** The session would type no multiple: the engine would
   take the EV / EBIT of at least three peers stored in it, all printed with their dates, and use the lowest and the
   highest, on a segment that prints EBIT. Not designed further.

**Store**: one table, `group_part`, in an appended migration. Its number is the next one when it is merged (V10 today;
the sibling branches may take it first). Columns as `printed_measure`, plus name, method, held, share, carrying, result,
`from_company_id` and second page; unique on company, year and name where `removed_at` is null.

**Files**, phase 1: new `parts.py` (record) and `metrics/parts.py` (formulas), with their tests; `store.py`, `cli.py`,
`report.py` (`TABLE_ORDER`, after `price_discount`), `reasons.py`, `marks.py`, `printed.py` and `printed_measures.toml`
(two entries), `keyfigures.py`, `interrogation.py`, `runfile.py`, `auditcopy.py`, `references.py`, `delivery.py`,
`notecheck.py`, `printlook.py`; in the skill `SKILL.md` (steps 3 to 5), `references/sum-of-parts.md` (new, one page),
`interrogation.md`, `writing.md`, `templates/note.md`, the agents, `contract.toml`; `tools/mutations.toml`. The code
that places a figure on a page moves out of `printed.py` only if it cannot be called as it is.

**Shared with the sibling designs**: registry of kinds, pending codes, rule-out table, `--absent`, `shares_outstanding`,
`hybrid_capital`, all built by banks. This design needs none of them before phase 2, and gives them nothing to wait for.
A consolidated bank or insurer as a part comes after both: it needs a debt "outside the bank" that neither defines yet.

## Left out

Low and high columns; multiples and peers; value per share; capitalised costs; a tax on latent gains that nobody
publishes; control premiums; transactions as a method; history of the discount as a table; a chart; US filers; a listed
subsidiary that the engine cannot fetch; groups with a consolidated bank or insurer; prices of today, until phase 3.

## Risks

- **The result looks more exact than it is.** 9.3 times rests on prices of one day and on a profit that the company
  adjusts. The closing lines and question 3 are the defence.
- **The choice of parts is still a choice.** The closing line of what stays at book shows it; it does not prevent it.
- **Few companies qualify.** Many groups that people call conglomerates own all their businesses and get no table.
  That is the price of not typing multiples.
- **The note grows** by one table and a paragraph, half a page, and only when there are records.

## Decisions the owner may want otherwise

| | Decision | Recommendation and reason |
|---|---|---|
| D1 | No low and high columns, no multiples | **Yes.** They would be the first figures of the note that the writer picks. The reverse reading says the same without picking |
| D2 | Wholly owned segments alone give no table | **Yes**, though it is what many call a sum of the parts. Phase 4 is the way in, with multiples taken by the engine |
| D3 | No value per share | **Yes.** It would be read as a target |
| D4 | Holdings are refused until phase 2 | **Yes.** Today they would get a report of meaningless ratios |
| D5 | Prices of the closing day first, today's in phase 3 | **Yes.** They have a page and one date. The cost is a table that may be months old, which it says |
| D6 | The discount on the first page, only for `holding` | **Yes** |
| D7 | Hong Kong stays outside, and the import refuses it | **Yes.** Sun Hung Kai & Co. gets no note, by this design or by the banks' |

## Verified and not

**Verified**: every figure above, read in the text of the PDF, and p. 81 of Industrivärden also as an image; the
arithmetic, recalculated. The 2025 filings of Industrivärden, Exor, Prosegur and Prosegur Cash are in the
ESEF index; the tags of the first three were read. The behaviour of the engine described here was read in the code.

**Not verified**

- The engine was not run on any of these companies: that Industrivärden and Exor pass as `general` is from reading
  `realestate.py`. The debt and cash its function gives for Prosegur may differ from the sum used here (for instance, by
  the other financial assets); the case is then recalculated with its figures, the same way on both companies.
- That Porsche SE has no ESEF filing in the index: a search by name found none, and one by identifier did not answer.
- Phase 3 and phase 4 with any real figure; any US filer; Sofina, GBL, Wendel, Alba and Heineken Holding, found in the
  index and not read; how often a tagged sum of stakes reaches 50 % in an ordinary company.
- The closing prices, against any source other than the reports that print them.
- The accounts of Sun Hung Kai & Co.: not read. That it is a financial group is from Josemi's description.
- The import of a report from Hong Kong: read in the code, not tried.
- How many false alarms the new phrases of `VERDICT` give on the notes already delivered.
