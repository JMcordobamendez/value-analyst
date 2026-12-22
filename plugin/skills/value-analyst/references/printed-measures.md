# Measures you record from the page

The debt of a property company, what its profit owes to appraisals, its net asset value or its occupancy are either
untagged or tagged in a way that misleads. The engine takes them only from a page, with the passage that prints them,
and marks them as printed.

## Recording one

    valor printed-measure <company> --measure <id> --fiscal-year <year> --value <figure>
      --scale <units|thousands|millions|billions> --pdf <path> --page <N> --quote "<line as printed>"
      [--definition "<passage that defines it>" --definition-page <N>] [--url "<address>" --published <date>]
      --reason "<why this figure and not another>"

- A figure is typed without marks of thousands, with at most a decimal point, whatever the page does: «235.110»
  and «42,462» are refused as ambiguous: type `235110@91` or `42462@70` in a part, 235110 after `--value`. No sign
  is typed.
- A percentage (`average_debt_cost`, `ltv`, `jv_net_debt_share`, `occupancy`, `development_margin`) is the number
  before the sign, 2.69 for «2.69 %», and takes no `--scale`; `nav_per_share` takes none either.
- `--negative` when the figure is a loss or a net cash (`company_net_debt`, `epra_earnings`, `rent_result`,
  `development_result`, `development_margin`).
- `--effect raises|lowers|absent` for `fair_value_change`, `jv_result_in_operating_result`,
  `disposal_and_bargain_gains` and `development_one_off_sales`; `absent` takes `--page` and a passage, no figure.
- `--part`, two to eight times, in place of `--value` and `--page`, for a figure printed in pieces (the debt due in
  the next three years, for one), each with its page and passage: `--part "42462@70"`. The engine adds; you do not.
  Where the tables use different units, each part says its own: `"726500@70:thousands"`, `"800@72:millions"`.
- `--definition` with `--definition-page` is compulsory for `company_net_debt`, `average_debt_cost`, `ltv`,
  `jv_net_debt_share`, `rent_result`, `development_result`, `development_one_off_sales`, `development_margin`,
  `nav`, `nav_per_share`, `occupancy`, `development_inventory` and `order_book`.
- `--basis nta|nrv|ndv|assets_less_debt` and `--appraiser "<name>"`, for `nav` and `nav_per_share`;
  `--holders parent|all`, for `nav`. The price buys the parent's part: record the figure attributable to the
  parent when it is printed, often in a footnote.
- `--later "<figure>@<page>"`, `--later-quote`, `--later-page` and `--later-until <year>`, for `debt_due_3y`: a
  debt inside the figure whose maturity was extended after the close beyond the three years (if the new date is
  still within them, there is nothing to say). Look in the note of subsequent events and in that of the debt.
- The rules of a passage are those of a share count. A refusal says what to fix; never trim a passage to pass.
- A table row with fewer than three words is refused alone: quote it together with the header or the rows printed
  just above it, as one passage that runs as the page does.
- A figure after the number of a note or after a day of the month («Note 7 493,846») reads as one figure grouped
  with a space and is refused: quote another place that prints it (the cash flow statement, the note itself).
- To take one back: `valor printed-measure <company> remove <id>`, then `valor report-tables` again.

The other measures are `epra_earnings`, `shareholder_distributions` and `diluted_shares` (in the scale the page
prints the count in).

## The order

1. **`total_debt`**, for the latest year and the one before. It is the only debt the engine will use here. Take the
   total of the note of financial liabilities, **without lease liabilities**: bank loans, bonds, notes, credit
   lines and accrued interest, current and not. **Not** trade payables, tenants' deposits or derivatives, even if a line called «Total debt» holds them. Check that it is the sum
   of its table, and look at the balance sheet for a debt line the note leaves out.
2. **The three items of the operating result**, for the latest year and any other whose result the note uses:
   `fair_value_change`, `jv_result_in_operating_result`, `disposal_and_bargain_gains` (property and other fixed assets sold,
   a company bought below its book value). `--effect raises` if it increased the operating result, `lowers` if it reduced it. Read it in the income
   statement and never in the tag. If the item is below the operating result or does not exist, `--effect absent` with the
   passage that shows it. Each of the three is recorded with its effect or as `absent`: a missing one is a gap,
   never zero, and `property_operating_result` is then not computed.
3. The rest of the list of your reference.

**Do not override the debt lines** of these companies: an override replaces a line and leaves the rest of the debt out.

## Before recording

1. **Which company.** The parent also publishes its own accounts, without its subsidiaries. The consolidated ones say
   «consolidated» on the statement itself, not only on the cover.
2. **Which year, and which version of it.** After a change of accounting policy the comparative year is restated: take both
   years from the latest report.
3. **Which perimeter.** Consolidated, or with the company's share of its joint ventures? Never one over the other.
4. **Is it printed twice?** Search the report for the same measure. Two values: choose one, and say the other and its page in
   `--reason` and in the note.
5. **Not printed** is not estimated from other figures: it goes in «Lo que no sé».

## Using one

- The note names it as the company's: «valor neto de los activos según la empresa», with its definition at the first mention.
- `{{valor:printed.<id>:<year>}}` writes the figure. The table `printed_measures` shows them all.
- The answer of `valor printed-measure` may carry `checks`, which block nothing. `tag_sign_differs` and
  `tag_amount_differs`: the tagged accounts and the page disagree. `total_debt_below_tags`: the total you recorded is below the tagged
  debt, so a line may be missing. Read the page again; if it is right, it stands.
- A total of debt due that is larger than `total_debt` of the same year stops as `due_exceeds_total`: one of
  the two was read from another perimeter or year.
