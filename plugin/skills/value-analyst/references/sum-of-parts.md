# The sum of the parts

For a group that owns things whose value someone outside this session has stated: a listed subsidiary or
stake, a property with an appraisal, a stake that the audited accounts carry at fair value. It says what the
price of the shares pays for the rest of the group, and in how many times its profit. It is not a value per
share and not a target. The engine offers nothing on its own: with nothing recorded, the report does not
change.

## 1. Whether to do it

    valor gaps <company>

`may_hold_a_part` lists the balance lines that could hold a part. `lender` and `group_parts` show what is
already recorded. Then read the segment note and the note of investments of the annual report.

Record nothing in these cases:

- A property company: its net asset value is its sum of the parts.
- A fund (the report calls it an alternative investment fund, a UCITS or an investment trust, a manager
  outside the group runs it for a fee, or holders redeem at net asset value): stop, as with any fund.
- A holding, by the test of step 2 of `SKILL.md`: the engine does not take it yet. Tell Josemi.
- A company that files with the SEC (US GAAP or a 20-F): the engine takes no parts of it.
- Segments that are one business in several countries, or no part with a value from outside.

If `may_hold_a_part` has lines and you record nothing, give the reason in «Lo que no sé».

## 2. What you need

- The company stored, and `<Y>`, its latest closed fiscal year. Parts of an older year print nothing.
- The annual report of `<Y>` as a PDF, got as `references/pdf.md` section 2 says. It is `<report.pdf>` below.
- The page of each figure: `<N>` is the page of the PDF file, not the number printed on it. Find it and read
  it as `references/pdf.md` sections 3 and 4 say.
- Quotations copied as the page prints them, one `--quote` each. Each figure must be in a quotation of its
  page.
- Type money and numbers of shares with a comma for thousands (`545,026,866`), and a price or a percentage
  with a point for decimals (`2.60`), however the report prints them.
- `--scale units|thousands|millions|billions` is the scale of the money figures only. A figure of another
  page is `<N>@<page>`, and with its own scale `<N>@<page>:millions`.
- A number of shares is in units. When the command says another `--scale`, a number of shares below
  10,000,000 says its own: `<N>@<page>:units` or `<N>@<page>:thousands`.

## 3. Lenders first

Before the first part, with the passage of the segment note that says it:

    valor group-part <company> lender none --pdf <report.pdf> --page <N> --quote "<passage>"

- `lender none`: the group consolidates no lending business that matters.
- `lender material`: it consolidates a bank, an insurer or a lending or leasing business that matters. Its
  debt is customers' money and there are no parts (`financial_part_consolidated`). Stop here.
- `lender unknown`: the report does not let you say.

The `limite.financiera_cautiva` of the note says the same: `none` goes with `no_material`, `unknown` with
`no_lo_se`.

## 4. The company's own market value

    valor group-part <company> --self --fiscal-year <Y> --method market --shares <N> --treasury <N> \
        --price <N> --pdf <report.pdf> --page <N> --quote "<shares>" --quote "<treasury>" \
        --quote "<price>" --reason "<why>"

- The price is the close of the last day of `<Y>`, as the report prints it, not today's: the table is of
  that day.
- The page of the price needs a quotation that names that day or the year-end. No quotation that prints the
  price may tell another date, an average or «at the date of exercise» (`group_part_date_not_close`). If one
  row gives the price of two dates, quote the figure alone, add a second `--quote` with the header that
  names the close, and say in `--reason` which column is the close. The engine cannot tell the columns.
- `--treasury`: the own shares, taken off `--shares`. When the report says there are none, `--treasury 0`
  with the passage that prints the 0. Without `--treasury` a closing line says that they were not recorded.
- A company with several classes of shares prints its market value: `--value <N>` instead of `--shares`,
  `--treasury` and `--price`.
- A price in pence is `<N>@<page>:pence` with `--currency GBP`. A price or a `--value` in another currency
  than the accounts takes `--currency <code>`. A quoted price or `--value` whose currency is another («USD»,
  «US$», «$», «£», «CHF», «US dollars», «dólares», «pounds sterling») is refused
  (`group_part_price_currency`). So is one with no currency of its own beside it in a quotation that names
  several.
- Quote the figure with its own currency beside it. When it is not clear which currency a figure is in, the
  record is refused: an amount in the wrong currency is worse than one more quotation. A mark beside another
  figure is that figure's: «20.00 (USD 23.40)» is not 20.00 dollars, and «20.00, equivalent to EUR 17.10» is
  not 20.00 euros. A date, a year, the «000» of a unit and the 1 of «in USD 1» are no other figure.
- «pesos», «Ps.», «reales» and «kr» (also «Tkr», «Mkr»; «MSEK» is clear) do not say which currency they are of, so
  they do not pass as euros: give `--currency` with one they can be (MXN, ARS, CLP, COP, PHP, UYU, DOP, CUP
  or BOB; BRL; SEK, NOK, DKK or ISK) after reading in the report which it is. «pesos» and «reales» count
  only beside a figure or after «en», «in», «millones de», «miles de»; a weight («peso en cartera 35 %») is
  none.
- A currency word inside the name of the part or of the company is no currency («Sterling Capital»,
  «Franco-Nevada»). Do not give `--currency` because of one. One word of a name that is also a currency is
  read as the currency when it is a code («SEK»), is in brackets, follows «in», «en», «of» or «de», or is
  beside the figure: then quote a passage that does not leave it so.
- Limits, read the page for them: a currency named only in a passage that is not quoted is not seen; nor is
  one this list does not read («rand», «won», «forint», «lira», «soles», «baht», «dirhams», «shekels», «zł»,
  «Ft», «Kč», «Rp»; a code in small letters or with one capital other than the common ones), nor a conversion
  told in other words than «equivalent to», «equivalente a», «equal to», «corresponding to», «representing»,
  «or», «approximately», brackets or «/». A figure followed by «million», «billion», «m» or «millones» is
  taken for a total, not for the price converted. A figure from 1900 to 2099 written with no separator reads
  as a year, not as another amount: a mark beside it («a fee of USD 2000») is not seen as that figure's. A part
  called by a currency word («Sterling») is read as its name when the word is not said as the currency: quote
  the price with the code or the symbol.
## 5. Each part

One command per part, with `--method market|appraised|stated|book` and
`--held consolidated|associate|financial|property`.

`--scale <units|thousands|millions|billions>` is compulsory when the command has `--value`, `--carrying`,
`--group-goodwill` or `--adjusted`.

A listed stake that is not consolidated:

    valor group-part <company> --name "<name>" --fiscal-year <Y> --method market --held associate \
        --shares <N> --price <N> --carrying <N> --scale <units|thousands|millions|billions> \
        --pdf <report.pdf> --page <N> --quote "<shares>" --quote "<price>" --quote "<carrying>" --reason "<why>"

A consolidated subsidiary (below, «How it is held»):

    valor group-part <company> --name "<subsidiary name>" --fiscal-year <Y> --method market \
        --held consolidated --from <subsidiary> --issued <N> --price <N> --share <N> --group-goodwill <N> \
        --scale <units|thousands|millions|billions> --pdf <report.pdf> --page <N> --quote "<issued>" \
        --quote "<price>" --quote "<stake>" --quote "<goodwill>" --reason "<why>"

A property with an appraisal:

    valor group-part <company> --name "<property>" --fiscal-year <Y> --method appraised --held property \
        --line <investment_property|plant|unknown> --value <N> --carrying <N> \
        --scale <units|thousands|millions|billions> --definition "<passage>" --definition-page <N> \
        --pdf <report.pdf> --page <N> --quote "<value>" --quote "<carrying>" --reason "<why>"

A fair value of the audited accounts:

    valor group-part <company> --name "<stake>" --fiscal-year <Y> --method stated --held financial \
        --line <noncurrent|liquid|current|unknown> --value <N> --carrying <N> \
        --scale <units|thousands|millions|billions> --definition "<passage>" --definition-page <N> \
        --pdf <report.pdf> --page <N> --quote "<value>" --quote "<carrying>" --reason "<why>"

A part with no value from outside, kept at its book value (it never changes the sum):

    valor group-part <company> --name "<book name>" --fiscal-year <Y> --method book --held associate \
        --carrying <N> --scale <units|thousands|millions|billions> --pdf <report.pdf> --page <N> \
        --quote "<carrying>" --reason "<why>"

With `--held financial` or `--held property`, `book` takes `--line` too.

How it is valued:

- `--method market`: the listed price at the close times the shares owned (`--shares` and `--price`), or
  that product as printed (`--value`), or the shares issued times the stake (`--issued`, `--price` and
  `--share`). Give `--shares` in units when the report prints them: the engine then checks under which names
  the report prints that number. Otherwise the table says it was not checked.
- `--method appraised`: property valued by an independent appraiser.
- `--method stated`: a fair value that the audited accounts give for that day, when there is no price for
  those same shares.
- `appraised` and `stated` take `--value`, `--definition "<passage>"` and `--definition-page <N>`: a passage
  of five words or more that says who valued it and how, not the quotation of the figure.
- Value in use of an impairment test and «strategic value» are not a value (`group_part_value_in_use`).
- A header with two dates over one row: as for the price of section 4, quote the figure alone, add the header
  that names the close in a second `--quote`, and say the column in `--reason`.

Never record: a multiple, a discounted cash flow, a sum of the parts or a target of an analyst, a figure of
the press, a target of management.

How it is held:

- `--held consolidated`: `--from <subsidiary> --share <N>`, and no `--carrying`.
  - `--share` is the share of the capital, not of the votes.
  - A subsidiary held for sale whose debt, cash and result have already left the lines of the group is not
    taken with `--from`: they would be taken off a second time.
  - The subsidiary is listed and already stored (fetched, or imported from its PDF), with the same closing
    date and currency. `--name` is its name.
  - One of `--group-goodwill <N>`, the goodwill the group carries for it (note of goodwill), or
    `--created-by-group "<passage>" --created-by-group-page <N>`, only with a passage that says the group
    founded it. Never both, never by guess. With neither, the book value of the part is not known, and
    the table gives no book value of the rest and no discount.
  - A subsidiary of a subsidiary: record only the upper one. With both, its assets are taken off twice.
- `--held associate`, `--held financial` or `--held property`: `--carrying <N>`, what the balance sheet has
  for it. `--less <N>` takes a printed amount off that.
- What a `--from` subsidiary holds is the group's only through it: its value holds it already, so record no
  part of its own. By the equity method, the engine takes what the subsidiary has off what the group has, and
  refuses a part that does not fit in the rest (`group_part_too_large`). In the financial assets and the
  property it does not refuse, since what the subsidiary has there may be with another company of the group
  (a loan to the parent): a closing line says that the part could be the subsidiary's. Check it. Where the subsidiary's
  accounts give no figure for that line, the part is accepted and a closing line says that it could be the
  subsidiary's: check it in the subsidiary's report.
- With `--held financial`, also `--line noncurrent|liquid|current|unknown`: the line of the balance sheet
  where the stake is. The note of financial assets says it. `liquid`: among the deposits and securities
  that the net debt takes off (`marketable_current`, `liquid_investments`). `current`: the other current
  financial assets.
- With `--held property`, also `--line investment_property|plant|unknown`.
- `unknown` is the last resort: it may leave the net debt, and with it what the price pays, without a figure.
  `current` or `noncurrent` with no figure for that line in the accounts counts as `unknown`.

When they apply:

- A price of another class of share: `--other-class "<passage>" --other-class-page <N>`.
- The company's own adjusted profit: `--adjusted <N> --adjusted-name "<name>"`, on the own value and on
  each consolidated part, all with one name. It is printed beside the profit, never instead of it.

## 6. Refusals

The answer of `valor group-part` when it refuses, and what to do:

- `lender_not_answered`: section 3 first.
- `kind_undecided`: answer the kind (step 2 of the workflow). `parts_not_for_kind`: record nothing.
- `parts_not_for_sec_filer`: record nothing.
- `page_figure_not_quoted`, `page_quote_not_on_page`: copy the passage again from that page.
  `page_no_text_layer`: the page is a scan; leave the part out.
- `group_part_date_not_close`: see section 4. The same rule holds for a value.
- `group_part_price_currency`: the quotation does not show that the price or the value is in the record's
  currency. First quote the figure with its own currency beside it, without another figure's. Only if the
  report prints it in another currency, give that `--currency`; the table converts it at the rate of the
  close.
- `group_part_figures_disagree`: two printed figures do not agree. Read them again.
- `group_part_shares_against_stake`: the shares over the shares issued are not the stake. One of the three
  is of another part.
- `group_part_too_large`: it does not fit in its balance sheet line, once what the `--from` subsidiaries
  have there is taken off. Check `--line`, `--held` and the scale, and whether it is a subsidiary's own.
- `group_part_exists`: it is already recorded.
- `group_part_pdf_of_another_company`: `--pdf` is the report of another company.
- `shares_under_two_names`: the report prints that number of shares under another name too. Get the part's
  own report or its exchange's page, as a PDF got the same way, and add to the command
  `--settled-by <pdf> --settled-quote "<passage>"` with one of:
  - `--issued <N>@<page> --share <N>`: the page of that document with its shares issued;
  - `--settled-page <N>`, and no `--issued`: the page of that document that says the group holds that
    number; the passage names the group.
  A document that is of the other company is refused (`group_part_settled_by_other_company`), and so is a
  passage that does not name the group (`group_part_settled_without_group`).
- `group_part_from_not_stored`, `group_part_from_other_date`, `group_part_from_other_currency`: fetch the
  subsidiary; if that does not serve, leave it out and say why in «Lo que no sé».
- `stale_data`: fetch the company again.
- `usage`: the message says which option is missing or too many.

To undo a part (the `id` is in the answer and in `group_parts`):

    valor group-part <company> remove <id>

## 7. Debt and leases of each company

The table takes off the net debt of the company and of its consolidated subsidiaries. If it says that the
debt or the leases of one of them are not tagged, record `total_debt` or `total_leases` of that company for
`<Y>` with `valor printed-measure`, as `references/printed-measures.md` says. A gap that says «en la filial»
is of that subsidiary, any other of the company. That command types its figures with no mark of thousands
(`2646812`), unlike `valor group-part`. Never record `total_leases` where the accounts tag the lease lines.
A part in another currency whose rate is not stored closes with `valor fx <CCY>`, then `valor report-tables`
again. Any other gap of the table is «no lo sé»: leave it.

## 8. The note

    valor report-tables <company> --run <run file>

It makes the table `sum_of_parts`. After any record or removal, run it again. `valor render-note` does not
write again a table the note already holds, and `valor check-note` then answers `table_changed`: put
`{{valor-table:sum_of_parts}}` back in place of the old block and render again. After a removal see also
step 1 of section 5 of `references/interrogation.md`. No table: nothing is valued for
`<Y>`; take the subsection out of the note.

In section 4, under «### Las partes y lo que paga el precio», put the table and one paragraph: what the price
pays for the rest of the group, in times its profit, which parts carry it and on whose word, and what the
closing lines of the table leave out. Cite `{{valor:parts.paid_rest}}`, `{{valor:parts.book_rest}}` and, when
the table prints the times, `{{valor:parts.times}}`. When it prints a discount instead, cite
`{{valor:parts.sum}}` and `{{valor:parts.discount}}`. The sum and the discount can be cited only when the
table prints the discount; the times, only when it does not. Each value is printed with its unit («M EUR»,
«10,0x»): write no «millones» and no «veces» after it.

A cell with «—» is never cited: say in words that the figure is not known, with the reason its footnote gives,
and take it to «Lo que no sé».

No value per share, no total in words, no discount that the table does not print, no middle figure
(`references/writing.md`).

Mark the paragraph `[juicio: partes.valoracion=<favorable|desfavorable|mixta|no_lo_se>; fuentes: <ids>]`. It
judges how far the outside values can be relied on, never the price (`references/research.md`, section 4).
When every value is one the company declares itself (method `stated`), `favorable` carries the qualifier:
`[juicio: partes.valoracion=favorable; fuentes: <ids>; según la empresa]` (`judgement_company_only`).

The note also needs the judgement on lenders. The template has its sentence under that paragraph, in the same
subsection: `[juicio: limite.financiera_cautiva=<no_material|no_lo_se>; fuentes: <ids>]`. It says what
section 3 answered (with a material lender there are no parts), and it goes there only. In a note with the table, `valor check-note` refuses a
missing one of the two judgements
(`judgement_missing`), as `valor check-delivery` does.

The `<ids>` are ids of the table of sources. A PDF marked «texto no guardado» there is not a source: store
the page or document you rely on as `references/research.md` says.

The interrogation asks three more questions about the parts (`references/interrogation.md`).
