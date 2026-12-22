> DRAFT: not usable until Task 8 of the real-estate plan. See `README.md` of the drafts.

# Measures you record from the page

The debt of a property company, what its profit owes to appraisals, its net asset value or its occupancy are either
untagged or tagged in a way that misleads. The engine takes them only from a page, with the passage that prints them,
and marks them as printed.

## Recording one

    valor printed-measure <company> --measure <id> --fiscal-year <year> --value <figure as printed>
      --scale <units|thousands|millions|billions|none> --pdf <path> --page <N> --quote "<line as printed>"
      [--definition "<passage that defines it>" --definition-page <N>]
      --reason "<why this figure and not another>"

- `--scale none` for a percentage, typed as printed: 2.69 for «2.69 %».
- `--part "<figure>@<page>"`, two to eight times, in place of `--value` and `--page`, for a figure printed in pieces: the
  debt due in the next three years, for one. A passage for each. The engine adds; you do not. If the tables use different
  units, each part says its own: `"726,500@70:thousands"`, `"800@72:millions"`.
- `--basis nta|nrv|ndv|assets_less_debt` and `--appraiser "<name>"`, for `nav` and `nav_per_share`; `--holders parent|all`, for `nav`. The
  price buys the parent's part: record the figure attributable to the parent when it is printed, often in a footnote.
- `--later "<figure>@<page>"`, `--later-quote`, `--later-page` and `--later-until <year>`, for `debt_due_3y`: a debt that is inside the
  figure and whose maturity was extended after the close beyond the three years. If the new date is still within them, there is nothing to say. Look for it in the note of subsequent events and in the note of the debt.
- `--url` and `--published` when the PDF came from the web.
- The rules of a passage are those of a share count. A refusal says what to fix; never trim a passage to pass.
- To take one back: `valor printed-measure <company> remove <id>`, then `valor report-tables` again.

## The order

1. **`total_debt`**, for the latest year and the one before. It is the only debt the engine will use here. Take the
   total of the note of financial liabilities: bank loans, bonds, notes, credit lines and accrued interest, current and not. **Not**
   trade payables, tenants' deposits or derivatives, even if a line called «Total debt» holds them. Check that it is the sum
   of its table, and look at the balance sheet for a debt line the note leaves out.
2. **The three items of the operating result**, for the latest year and any other whose result the note uses:
   `fair_value_change`, `jv_result_in_operating_result`, `disposal_and_bargain_gains` (property and other fixed assets sold,
   a company bought below its book value). `--effect raises` if it increased the operating result, `lowers` if it reduced it. Read it in the income
   statement and never in the tag. If the item is below the operating result or does not exist, `--effect absent` with the
   passage that shows it. With one of the three missing, `property_operating_result` is a gap.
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
- `cross_check` in the answer blocks nothing. `tag_sign_differs` and `tag_amount_differs`: the tagged accounts and the page
  disagree. `total_debt_below_tags`: the total you recorded is below the tagged debt, so a line may be missing. Read the page again; if it is
  right, it stands.
