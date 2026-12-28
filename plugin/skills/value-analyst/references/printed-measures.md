# Measures you record from the page

The debt of a property company, what its profit owes to appraisals, its net asset value or its occupancy are either
untagged or tagged in a way that misleads. The engine takes them only from a page, with the passage that prints them,
and marks them as printed.

## Recording one

    valor printed-measure <company> --measure <id> --fiscal-year <year> --value <figure>
      --scale <units|thousands|millions|billions> --pdf <path> --page <N> --quote "<line as printed>"
      [--definition "<passage that defines it>" --definition-page <N>] [--url "<address>" --published <date>]
      --reason "<why this figure and not another>"

- A figure is typed without marks of thousands, with at most a decimal point, whatever the page does: «64.250»
  and «31,400» are refused as ambiguous: type `64250@41` or `31400@42` in a part, 31400 after `--value`. No
  sign is typed.
- A percentage (`average_debt_cost`, `ltv`, `occupancy`, `development_margin`, `net_initial_yield`, `rote_printed`,
  `efficiency_printed`, `bad_loan_ratio`, `coverage_printed`, `cet1_ratio_printed`, `cet1_requirement`, `lcr`, `nsfr`, `combined_ratio`, `loss_ratio`, `expense_ratio`, `risk_adjustment_confidence`, `solvency_ratio`, `solvency_ratio_unadjusted`) is the number before the sign,
  3.15 for «3.15 %», and takes no `--scale`; `nav_per_share` takes none either.
- `--negative` when the figure is a loss or a net cash (`company_net_debt`, `epra_earnings`, `rent_result`,
  `development_result`, `development_margin`, `company_ffo`, `rote_printed`, `bond_hedges`).
- One rule for every typed sign (`--negative`, `+<figure>`, `-<figure>`): a sign the page prints always wins. A sign
  is typed only for a figure printed with none, or in brackets where the brackets may mean either. A figure next to
  what may be a minus is answered with a warning: check it.
- Of an insurer, `--negative` also for `insurance_service_result`, `reinsurance_result`,
  `insurance_finance_result`, `investment_result` and `valuation_adjustments`.
- `--effect raises|lowers|absent` for `fair_value_change`, `jv_result_in_operating_result`,
  `disposal_and_bargain_gains`, `development_one_off_sales`, `impairments`, `financial_value_change`,
  `tax_on_adjustments`, `jv_adjustments`, `minority_adjustments`, `hybrid_coupon` and `trading_margin`; `absent`
  takes `--page` and a passage: no `--value`, no `--scale` and no definition. `trading_sales` and `trading_cost`
  take none: they are typed as the two amounts they are.
- `--part`, two to eight times, in place of `--value` and `--page`, for a figure printed in pieces (the debt due in
  the next three years, for one), each with its page and passage: `--part "31400@42"`. The engine adds; you do
  not. Where the tables use different units, each part says its own: `"205000@42:thousands"`,
  `"40@43:millions"`.
  A few measures take parts of either sign (the hedge of the bonds, for one). The engine reads each sign from the
  quotation where it leaves no doubt: brackets, or a dash stuck to the figure. Where it does not (a dash with a
  space after it, which may only separate the words from the figure), it refuses, and you say the sign in the
  part itself: `--part=-120@42` subtracts it and `--part=+120@42` adds it (with the `=`, so that the dash is not
  taken as an option). Say only what the page shows: the record keeps that the sign was typed, and the report
  and the auditors say so.
- `--definition` with `--definition-page` is compulsory for `company_net_debt`, `average_debt_cost`, `ltv`,
  `jv_net_debt_share`, `rent_result`, `development_result`, `development_one_off_sales`, `development_margin`,
  `nav`, `nav_per_share`, `net_initial_yield`, `occupancy`, `development_inventory`, `order_book`,
  `company_ffo` and `combined_ratio`.
- `nav` and `nav_per_share` require `--basis nta|nrv|ndv|assets_less_debt` and `--appraiser "<name>"`; `nav`
  also requires `--holders parent|all`, and no other measure takes it. The price buys the parent's part: record
  the figure attributable to the parent when it is printed, often in a footnote.
- `--later "<figure>@<page>"`, `--later-quote`, `--later-page` and `--later-until <year>`, for `debt_due_3y`:
  a debt inside the figure whose maturity was extended after the close beyond the three years (if the new date
  is still within them, there is nothing to say). Look in the note of subsequent events and in that of the
  debt. Its figure has to be in a `--quote` and the new year in `--later-quote`.
- `--url` (the address the PDF was downloaded from) with `--published`: always, in every record of a PDF that
  came from the web. If the PDF states no date of publication, give `--url` without `--published`, never a
  guessed date: the text is stored all the same, and the sources table shows the report without a date. The
  address is what stores the text of the report: if no record of that PDF carries it, the note
  cannot quote its pages (`valor check-note` gives `citation_text_missing`). The note cites them as
  `«…» [cita: <pdf_sha256>, p. <N>]`, with the sha256 as the sources table shows it and N the page of the PDF.
- The rules of a passage are those of a share count. A refusal says what to fix; never trim a passage to pass.
- A table row with fewer than three words is refused alone: quote it together with the header or the rows printed
  just above it, as one passage that runs as the page does.
- A refused quotation: `valor pdf-text "<pdf>" --page <N>` prints the page as it is compared, when recording
  and in the note: as the document stores it. Where the file holds one column after the other, as a printed
  web page does, a row that crosses the two columns is not in it: quote one line of one column.
- Two figures side by side with a space between them may be one figure grouped with it. Where the page prints
  them a column apart they are read as two; where it does not say so for certain, cut the quotation after the
  figure.
- The quotation of a record, as it is and cited on its page, is accepted in the note even if it is shorter
  than the five words a note asks.
- To take one back: `valor printed-measure <company> remove <id>`. A `diluted_shares` that a share count was
  checked against is not removed while the count stands (`printed_measure_backs_share_count`): take the count
  back first. After a removal, `valor report-tables` again.

`epra_earnings`, `shareholder_distributions` and `diluted_shares` need no definition; `diluted_shares` goes in
the scale the page prints its count in.

A row of a table that names itself in one or two words is quoted with what stands just before it, to reach three words that are
not numbers. «FFO 96,400 91,200» alone is refused; with the row above it passes:

    valor printed-measure ACME --measure company_ffo --fiscal-year 2025 --value 96400 --scale thousands \
      --pdf /path/to/accounts.pdf --page 120 --quote "Current taxes (2,100) (1,800) FFO 96,400 91,200" \
      --definition "FFO is the recurring result of the rented business after tax and minorities." --definition-page 119 \
      --reason "the company's own FFO, before works"

    valor printed-measure ACME --measure epra_earnings --fiscal-year 2025 --value 84300 --scale thousands \
      --pdf /path/to/accounts.pdf --page 122 --quote "EPRA Earnings (company-specific pre-adjustments) 84,300 79,100" \
      --reason "the line before the company's own adjustments"

Two examples, of an invented company:

    valor printed-measure ACME --measure total_debt --fiscal-year 2025 --value 812300 --scale thousands \
      --pdf /path/to/accounts.pdf --page 41 --quote "Total financial liabilities at amortised cost 812,300" \
      --reason "total of the debt note, accrued interest included; nominal 815,900"

    valor printed-measure ACME --measure debt_due_3y --fiscal-year 2025 --scale thousands \
      --part "31400@42" --part "52100@42" --part "205000@42" --pdf /path/to/accounts.pdf \
      --quote "Principal by year of maturity Loans Bonds Total 2026 31,400 - 31,400 2027 12,100 40,000 52,100" \
      --quote "Principal falling due in the third year 2028 5,000 200,000 205,000" \
      --reason "principal by year of maturity, note of the debt"

## The order

This is the order of a property company. An ordinary company records only `total_debt` and `total_leases`: the
debt where step 3 of the workflow says or `total_leases` below asks for it, the leases as below.

1. **`total_debt`**, for the latest year and the one before. It is the only debt the engine will use here. Take the
   total of the note of financial liabilities, **without lease liabilities**: bank loans, bonds, notes, credit
   lines and accrued interest, current and not. **Not** trade payables, tenants' deposits or derivatives, even if a line called «Total debt» holds them. Check that it is the sum
   of its table, and look at the balance sheet for a debt line the note leaves out. The nominal amount goes in
   `--reason`.
2. **The three items of the operating result**, for the two latest years:
   `fair_value_change`, `jv_result_in_operating_result`, `disposal_and_bargain_gains` (property and other fixed assets sold,
   a company bought below its book value). `--effect raises` if it increased the operating result, `lowers` if it reduced it. Read it in the income
   statement and never in the tag. If the item is below the operating result or does not exist, `--effect absent` with the
   passage that shows it. Each of the three is recorded with its effect or as `absent`: a missing one is a gap,
   never zero, and `property_operating_result` is then not computed.
3. **The other terms of the FFO**, same years, each with `--effect` or `absent`: `impairments`, `financial_value_change`,
   `tax_on_adjustments`, `hybrid_coupon` and, where your reference says, those of joint ventures, minorities and buildings sold
   from inventories. One term missing and there is no FFO for that year, not even a partial one.
4. The rest of the list of your reference.

**Do not override the debt lines** of these companies: an override replaces a line and leaves the rest of the debt out.

## A figure printed as a picture

Some reports paste a table as an image: the page shows the figure and `valor pdf-text` does not. Only
`net_initial_yield` and `minority_property` can be read so, and only when the report prints them nowhere as text.
Every other measure that is only in a picture is a gap. You do not read the figure: two readers do, blind, and
the engine accepts it only if their copies agree and the table's own numbers hold it.

1. Find the page: the one whose text has the heading or the words around the table and not the figure.
   `valor image-table <pdf> --page <n>` lists its pictures; `refused` says why one cannot be read.
   `image_has_text`: read it from the text. `image_size_out_of_range`: a logo, a coloured band or a whole page.
   `image_in_pieces` or `image_off_page`: the table is not read, and the figure is a gap. If more than one
   picture is left, take first the one whose `box` sits where the table is on the page.
2. Run `valor image-table <pdf> --page <n> --image <k> --out <folder>` **twice**, with a new temporary folder for
   each run, its name saying nothing of the company or the figure. Each run makes the folder of one reader
   inside it, named by the engine: the `folder` of its answer.
3. Dispatch the agent `value-image-reader` once per folder, one with the model sonnet and one with opus, both in
   one message. Each prompt is the `folder` of its answer and the name of its model and **nothing else**: no
   company, no measure, no figure, no page. Give a reader nothing of what the other answered and nothing of the
   figure you expect. You never open the picture before the record is made.
4. Each reader saves its own return (`valor image-return`), as an auditor does: you never run that command,
   write a return or edit one, and a return is never replaced. A return that was read and refused counts as
   the try, and so does `image_already_returned`: the figure goes to «Lo que no sé». Only a reader whose answer
   never reached the command as JSON is dispatched again, same folder, same words.
5. Record it with `valor printed-measure`, with `--url` and `--published` as any record of a PDF. The cell is named by its row label and
   column heading as the returns write them, `--value` is what that cell prints (without marks of thousands,
   with a point for the decimals, no sign, no percent sign), and `--scale` is the unit of the table:

       valor printed-measure <TICKER> --measure minority_property --fiscal-year 2025 --value 986 \
         --scale millions --pdf <pdf> --page 38 --readings <folder-a> <folder-b> \
         --cell "Investment properties at fair value|Non controlling interest" \
         --sum-row "Group as reported 2025; Share of associates; Non controlling interest = Combined 2025" \
         --anchor "Cash and cash equivalents|Group as reported 2025=cash" --reason "..."

- **The check is compulsory.** `--sum-row "<column>; <column> = <column>"` (the figure's row),
  `--sum-column "<row>; <row> = <row>"` (its column) or `--ratio "<row> / <row>"` (a percentage). The figure
  must be a cell of the check, and the check must bound it within 1 %. Choose the sum the table itself draws.
- **A sum is one block** of two terms or more, with the total at one end: every cell between them that prints a
  number is a term (a dash or a zero is left out and is never named). The command takes no minus: each term
  enters with the sign the table prints it with.
- **A ratio** divides two amounts of the figure's column, neither of them the figure's row nor a percentage.
- **The year** is the one that closes on the balance sheet date. No column, row or heading over the rows that
  the command names may be of another year, a part of a year, a forecast or another date, nor say «previous»,
  «prior», «comparative» or «N-1», and no column may say «current» or be one of changes
  (`image_column_is_change`). The figure's column names the year itself. One exception: a column that names no
  year («Non controlling interest»), checked only by sums along its row and with its anchor; then the total of
  each sum, or the title, names it.
- **An amount needs `--anchor`** `"<row>|<column>=<chart line>"`: another cell of the same picture, in a column
  of the check, an amount of at least three digits that is at that scale the figure the accounts have that year
  for a line of the chart (`cash`, `total_assets`, `total_equity`), and not the same figure the year before. A
  percentage takes none and the note says so.
- **The definition** of the yield is quoted from the text (`--definition`, `--definition-page`), as ever.
- **The row or the column says what the figure is** (`image_row_refused`): net initial yield for the yield, never
  topped-up, gross, reversionary or at 100%; non-controlling interests and investment property for the minorities.
  Another cell is never tried until one passes: the figure stays a gap.
- `image_readings_differ` or `image_already_refused`: the figure goes to «Lo que no sé». **No second try**,
  no third reader, no typing it from your own reading. Never choose between two answers: run step 5 and let
  the engine compare them, and what it says of them is final.
- `figure_in_text`: the report prints it as text after all: record it from the text, with `--quote`.
- Any other `image_*` code: read its message, and mend only what you typed (the cell, the check, the anchor,
  the scale). Never try figures or checks until one passes.
- **What cannot be checked stays a gap**, never a zero and never an estimate: a table that draws no sum or
  ratio around the figure, deductions printed without their sign, an amount with no anchor in its picture, a
  figure that is two cells added (`--part` does not take a picture), a zero or a negative percentage. Say in
  «Lo que no sé» that the report prints it in a picture and why it was not recorded.
- In the note the figure is `{{valor:printed.<id>:<year>}}`; its mark carries `I`. No `[cita]` or `[dato]`
  quotes a picture.

## Which figure

Often more than one page prints something that could be taken.

- `total_debt`: at amortised cost, from the note of the accounts.
- `total_leases`: current and non-current lease liabilities, **not inside `total_debt`**, nor inside the debt
  the engine reads. Look at the debt line first: if it already includes the leases, record `total_debt` without
  them, or they count twice. Record `total_leases` only when the filing tags no lease line (the metrics show the
  gap). Three forms:
  - the amount: `--value <N> --page <N>`;
  - there are none: `--value 0 --scale units` with the passage that says so;
  - they are printed inside another line with no amount of their own: `--at-most <N>` with that line. It counts
    as zero only in the sum of the parts, and only when the whole of it would not change whether a discount is
    printed; everywhere else the leases are a gap.
- `debt_due_3y`: principal by year of maturity, from the note of the debt. Its table by year often starts in
  the second year: the first is the current debt that really falls due within twelve months (not loans shown as
  current that fall due later). A table of undiscounted contractual flows includes interest: use it only when
  there is no other, and say it in `--reason` and in the note. Look for a second table before taking the first.
- `ltv`: the company's own, on the consolidated perimeter. Another that it headlines is said in the note, with
  its page.
- `jv_net_debt_share`: an amount, the company's part of the net debt of its joint ventures.
- `development_result`: the operating result of the development segment (before financial result and tax),
  with its sales of land and whole premises inside; not its net margin, its profit before tax or its net profit.
- `rent_result`: what the rents leave before financial result and tax, without changes of value and without
  gains on sales of property: the segment's adjusted EBITDA when the report prints it.
- `net_initial_yield`: the EPRA Net Initial Yield when the company prints one; never the topped-up figure (the one
  that adds back rent-free periods) under this name, nor an exit or a gross yield. When the company prints only a net
  initial yield of its own, record that one, with its definition.
- `minority_property`: the investment property at fair value that belongs to the non-controlling interests, as
  printed: the column «Non-controlling interests» of the EPRA LTV table, or the note of the minorities. It is
  needed when they hold more than 5 % of total equity; a sum of two rows is two `--part`. Never their share of
  equity or of profit, and never one computed from a percentage of ownership. No sign is typed, even in brackets.
- `development_margin`: homes only, after selling costs (the net margin), not the gross one.
- A `--definition` says what is counted and what is not: a sentence of five words or more, never one of the
  `--quote` of the record. Only one goes in: what a second footnote says goes in `--reason`.

For the FFO the sign is that of the profit: `--effect raises` when the profit stands higher because of the item, `--effect lowers`
when the item took from it, as a tax charged on a revaluation does. A line that an EPRA table subtracts is `--effect raises`; one
that it adds is `--effect lowers`.

- `impairments`: only what is in neither `fair_value_change` nor `trading_margin`: impairment of goodwill, holdings and property
  carried at cost and, where the company does not develop, of buildings held for sale; never of receivables. The change of value
  of the income statement usually includes that of buildings held for sale already: look before recording it, or it is taken off
  twice. Nor a write-down of inventories already inside `trading_margin`. With nothing left, `absent`.
- `financial_value_change`: changes of value of derivatives and other instruments, with the cost of cancelling debt. First, line
  (vi) of the company's EPRA table; only without it, the income statement. Interest collected on derivatives is not a change of
  value and does not count, whatever line holds it: some companies print it inside «Gains/(losses) on derivative financial
  instruments», so read the note of that line.
- `tax_on_adjustments`: the tax tied to what is taken off. First, the lines (iv) and (x) of the company's EPRA table. Only without
  them, the deferred tax of the year in the tax note, plus any tax on sales or on entry into an exempt regime that the note prints.
  Never all the deferred tax in a year with an entry tax: much of it offsets current tax that stays in the profit.
- `jv_adjustments`: those same items inside the joint ventures, on the company's part.
- `minority_adjustments`: the share of the non-controlling interests in all of them. The line of the EPRA table covers every line
  above it: add nothing for the margin of buildings sold.
- `hybrid_coupon`: the coupon of hybrid or perpetual instruments booked in equity; with none, `absent` with the passage of equity
  that shows it. The tax credited on that coupon is not added.
- `minority_adjustments` and `jv_adjustments` are asked unless the accounts show there are none. Minorities: none at the close,
  or a consolidated profit equal to the parent's, and in either case no profit of theirs (two profits that differ by more than
  rounding are theirs, even with none left at the close); up to 5 % of total equity the whole adjustment is the parent's.
  Associates: tagged at 0 at the close with the result of the year tagged at 0, or, with that result not tagged, at 0 at the close
  before too; and no result of them recorded inside the operating one. A missing tag is not a 0: with none to show, `absent` with
  the passage.
- `trading_margin`: what the buildings sold from inventories left, before tax and with any write-down of them. Take it from the
  income statement, never from line (ii) of the EPRA table, which also holds sales of investment property and would count them
  twice. With sales and cost printed but no margin, record `trading_sales` and `trading_cost` instead: both forms in one year are
  refused as a gap. If what was in inventories are not buildings, or none was sold, `--effect absent` with the passage that says
  so. A building bought and sold within one year leaves both closes of inventories at 0 and the engine does not ask: look at the
  income statement and, if there was such a sale, record it.
- `epra_earnings`: the line **before** the company's own adjustments, which EPRA asks to print. Some companies title
  «EPRA Net Profit» the figure that comes after them: that is not it; the right one is the row of «EPRA Earnings», or the one the
  table calls «company-specific pre-adjustments».
- `company_ffo`: the company's own figure, under the names FFO, FFO I or II, recurring net income or «resultado recurrente», the
  one before works, with its definition. AFFO takes off works: it goes in the prose, not here.

## Before recording

1. **Which company.** The parent also publishes its own accounts, without its subsidiaries. The consolidated ones say
   «consolidated» on the statement itself, not only on the cover.
2. **Which year, and which version of it.** After a change of accounting policy the comparative year is restated: take both
   years from the latest report.
3. **Which perimeter.** Consolidated, or with the company's share of its joint ventures? Never one over the other.
4. **Is it printed twice?** Search the report for the same measure. Two values: choose one, and say the other and its page in
   `--reason` and in the note.
5. **Not printed** is not estimated from other figures: it goes in «Lo que no sé». A `net_initial_yield` or a
   `minority_property` that the text does not print may be in a picture: «A figure printed as a picture».

## Shared by banks and insurers

Six measures are of both. For a bank, each of
the six needs `--perimeter group`: the parent company's own figure is refused. For an insurer, none of the six
takes `--perimeter`. A record a bank made without it counts for nothing until it is removed and made again.

- `insurance_liabilities`, `hybrid_capital`, `hybrid_coupon` and `share_repurchases` take `--absent`, with `--page` and the
  passage that shows there is none, one fiscal year at a time; a bank says `--perimeter group` here too. A year not
  answered is a gap, never a zero.
- `hybrid_capital`: the principal, at the close, of the perpetual instruments booked inside equity, every issue added.
  One booked as a liability is `--absent` here.
- `hybrid_coupon`: what was paid in the year on perpetual instruments and charged to equity and not to profit, every issue
  added, as the page charges it. It counts also when the principal is a liability. Record it with `--effect raises` and its
  amount; with none, `--absent`. A coupon recorded with `--effect lowers` leaves the PER and the payout as a gap.
- `share_repurchases`: what was paid in the year under a programme whose stated purpose is to reduce capital or to return
  cash to shareholders. Out: shares to deliver to staff, a liquidity contract, trading. Of a programme that mixes both,
  record only the first part, and only if the split of what was paid is printed; if it is not, record nothing and say so
  in the note. The name of a programme decides nothing.
- `shares_outstanding`: the shares at the close less the treasury ones. Either the figure the report prints, or two parts, the
  treasury one ending in `/treasury`, which is subtracted: `--part "512000@210:thousands" --part "1500@233:thousands/treasury"`.
- `dividends_paid`: what was paid in cash to the ordinary shares in the year. With none paid, the value 0 and its passage.
  When `valor printed-measure` answers `dividends_paid_differ_from_tag` in `checks`, the page and the
  tagged accounts differ: the code carries both figures, the one of the report first, and the currency.

## Insurers

Only a non-life insurer under the premium allocation approach; a figure that only an insurer has is refused in a
company of another kind. A line of the accounts is recorded when no standard
tag gives it or the tag holds only a part; the record replaces the tag and the report says both. What the report
does not give is not recorded: it stays a gap.

- Underwriting: `insurance_service_expenses`, `insurance_service_result`, `reinsurance_result`, `reinsurance_assets`,
  `insurance_assets`, `reinsurance_liabilities`, `paa_liabilities`, `non_attributable_expenses`,
  `reinsurance_expense`, `gross_written_premiums`.
- `reinsurance_result`, when the service result is printed before reinsurance: record it with the sign of the page
  (`--negative` when it lowers the result), even if the filing tags it. No identity holds its sign then, so the record
  is the proof; without it the underwriting result is a gap that asks for the figure. Premiums ceded that a filing
  gives below zero are answered the same way: `reinsurance_expense` is typed from the page, as a positive figure.
- `insurance_finance_result`: `--rates excluded` when the figure is the interest alone, `--rates joined` when the
  account joins it with the effect of a change of rates. Its parts take the sign they have in the result (`+` adds,
  `-` takes): where the page prints none next to any figure, every one is typed (`--part=-1016@42 --part=+42@42`;
  one `--part` alone for a single figure) and one missing is refused; the record says it was typed.
  A printed sign stands: a typed one against it is refused.
  A whole figure that is a charge is recorded with `--negative`: typed as positive it turns the cost of the float
  round.
- `combined_ratio`: `--reinsurance net|costs|gross|unknown`, `--discounted yes|no|unknown`,
  `--accounts ifrs17|ifrs4|local`, `--denominator accounts|own|unknown`, `--other-expenses in|out|unknown`, and
  `--excludes` with what it leaves out. `combined_ratio_base` only when it divides by a figure that is not in the
  accounts; `loss_ratio` and `expense_ratio` are its two printed parts.
- Claims of earlier years: `past_claims_estimate` with `--effect raises|lowers` and `--reinsurance net|gross`;
  `gross` asks for `--reinsurers-part not_given|sign_unproved`. `risk_adjustment_service_change` with its effect.
  `risk_adjustment_confidence` at each close. `--absent` only when the page shows there was none.
- Investments: `invested_assets` at each close and `investment_result`.
- Solvency: `solvency_ratio`, `own_funds`, `solvency_requirement` and `solvency_ratio_unadjusted`, each with
  `--perimeter group|solo`, `--model standard|standard_usp|partial|internal` and `--as-of`, the close of the year.
  `solvency_ratio_unadjusted --absent` when the company uses no transitional nor adjustment.
  `scr_deferred_tax_adjustment` may say the same three, which must be those of the `solvency_requirement` it is
  taken from. And `valuation_adjustments`.


## A bank's figures

The check of a candidate asks for a look, and computes nothing, when two figures do not fit: loans above the total
assets at a close; a margin of interest over twice the gross margin; loans or total assets that change more than five
times from one close to the next; a gross margin under 0.2 % or over 20 % of the assets. It names the two figures:
read both on their pages, the scale first, and record again the one that is wrong. A negative margin of interest is
looked at too: check its sign. A figure a thousand times smaller than what it may be is asked too: loans or a margin
of interest, and insurance liabilities recorded with no tag under 0.1 % of the assets. A real bank can pass a limit:
when the figures are read again and are right, Josemi may say so with `valor fetch` `--kind bank --kind-reason`
`--checked "<what was looked at>" --lift <ids>`, at least five words and the id each pending line ends with. It
lifts those figures and no others, never a part larger than its whole, a figure that changes
is asked again, the report says «comprobado a mano», and it never lifts a refusal by kind. Two insurance tags that
contradict each other take no «there are none»: record the figure. A record of the insurance liabilities does not
beat a tag it does not round to (0.5 %):
the larger of the two counts, so where the tag is the wrong one, say so to Josemi.

`customer_loans` is the line without bonds: `valor printed-measure` refuses a quotation that names debt securities
(`printed_measure_loans_with_bonds`), unless it says they are left out («net of», «excluding», «sin»…). A tag of
insurance liabilities over 3 % of the assets refuses the bank at once, with nothing recorded.
What each means and where it is printed is in `references/bank.md`. Every one of them is a
`valor printed-measure` that takes
`--perimeter group`. A figure that only a bank has is refused in a company of another kind:

- Check and result: `customer_loans` (net, without bonds), `net_interest_income`, `gross_income`, `loan_impairment` (only
  when the tag is missing or gives another amount), `operating_costs`, `regulatory_charges`, `rote_printed`, `efficiency_printed`.
- Credit: `bad_loans`, `bad_loan_base`, `bad_loan_ratio`, `credit_provisions` and `coverage_printed` (each of those five with
  `--base`), `refinanced_loans`, `foreclosed_net`.
- Capital and funding: `cet1_capital`, `risk_weighted_assets` and `cet1_ratio_printed` (each with `--rules` and `--as-of`),
  `cet1_requirement`, `lcr` (`--average`), `nsfr` (`--as-of`), `insured_deposits`, `bonds_book`, `bonds_fair_value`,
  `bond_hedges`.

`regulatory_charges` is one record per year with one `--part` per amount, ending in the place where it was booked
(`in_income`, `in_costs`, `separate`, `in_tax`, `in_equity`, `unknown`):
`--part "8200@93:thousands/in_income" --part "150@94:thousands/in_tax"`. A place that holds part of it and prints no
amount goes in `--unquantified in_income@93`, with a `--quote` of that page. `refinanced_loans`, `foreclosed_net`,
`bond_hedges` and `regulatory_charges` take `--absent`.
A charge is typed without a sign, printed in brackets or not; the place is said as the page shows it, `unknown`
when it cannot be told. The page of an `--unquantified` needs a `--quote` of its own.

- A refund of a fee or a levy is a part with a minus, which is subtracted: `--part=-123@93:thousands/in_income`. The sign is
  said by whoever records it, never read from the page, which may print every charge in parentheses. A year that ends in
  a net refund is recorded with `--negative` (with no part typed `-`, every part is taken as a refund). Without it a sum
  below zero is refused, and a sum of nothing always is.
- `loan_impairment` is the charge of the year. A net release is recorded with `--negative`. A P&L often prints its charges
  in parentheses: there the figure is typed with a plus, `--value=+415200` or `--part=+415200@93:thousands`, which says it is a
  charge. A figure printed with a minus takes no `+`. A record of the other sign than the tagged figure is a conflict:
  neither is used, so a tag with its sign wrong cannot be set right by a record.
- `--unquantified` is of a charge, never of a refund with no amount: a refund with none is told in `--reason` and the note.
- With a place unquantified the sum is a floor: `{{valor:printed.regulatory_charges:<year>}}` writes «al menos» itself. Do
  not type it before the reference, and never type the number without it: the check of the note refuses it.
- `rote_printed` and `efficiency_printed` are the bank's own: no change of the accounts cuts them. The row and the
  reference of a year that may cross IFRS 17 (an insurer inside) or IFRS 18 (`efficiency_printed`) say so. For IFRS 17 the
  engine knows of the insurer only by `insurance_liabilities`: a figure, or `--absent` in each year compared.

## Using one

- The note names it as the company's: «valor neto de los activos según la empresa», with its definition at the first mention.
- `{{valor:printed.<id>:<year>}}` writes the figure. The table `printed_measures` shows them all.
- `<id>` is the one given to `--measure`, and `printed.<id>` exists only for the years recorded: in a note and
  in the evidence of an answer alike.
- The answer of `valor printed-measure` may carry `checks`, which block nothing. `tag_sign_differs` and
  `tag_amount_differs`: the tagged accounts and the page disagree. `total_debt_below_tags`: the total you recorded is below the tagged
  debt, so a line may be missing. `total_leases_differ_from_tags`: the leases you recorded and the tagged lease
  lines differ by more than 1 %. Read the page again; if it is right, it stands: with `tag_sign_differs`,
  when the effect you typed is the one the page shows, change nothing.
- A total of debt due that is larger than `total_debt` of the same year stops as `due_exceeds_total`: one of
  the two was read from another perimeter or year.
- It may carry `warnings` too, which block nothing either: the same amount of the same page already stands under another term
  of the FFO (if it is the same line, remove the one that is over), or a part of minorities is recorded where the accounts show
  none. Read the page again. One also says that the page prints a minus sign next to a figure recorded as positive (a dash
  with a space after it, for one): if the dash only separates, nothing changes.
  `valor metrics` warns when the FFO of a company that does not develop is over 5 % away from the EPRA Earnings of the year:
  check the sign and the year of each term and that no figure is recorded twice. A difference that stands is explained in the
  note; the coupon of the hybrids is a usual reason.
