> DRAFT: not usable until Task 13 of the real-estate plan. See `README.md` of the drafts.

# Measures the company prints and the engine cannot read

FFO, EPRA NTA, occupancy, the land bank or the order book have no tag in the accounts. The engine takes them only
from a page, with the passage that prints them, and marks them as printed. Most of them are the company's own
invention: **the definition counts as much as the figure**.

## Recording one

    valor printed-measure <company> --measure <id> --fiscal-year <year> --value <figure as printed>
      --scale <units|thousands|millions|billions|none> --pdf <path> --page <N>
      --quote "<line as printed>" --definition "<passage that defines it>" --definition-page <N>
      --reason "<why this figure and not another>"

- For a figure in a stored filing (a 10-K), `--accession <id>` in place of `--pdf` and `--page`.
- `--scale none` for a percentage, a figure per share, a multiple, years or a count of homes.
- `--url` and `--published` when the PDF came from the web.
- The rules of a passage are those of a share count. A refusal says what to fix; never trim a passage to pass.
- To take one back: `valor printed-measure <company> remove <id>`, then `valor report-tables` again.

## Before recording

1. **Which company.** A Spanish group also publishes the parent's own accounts, at cost and without its
   subsidiaries. The consolidated ones say «consolidated» on the statement itself, not only on the cover.
2. **Which year.** Results presentations put the year, the quarter and the previous year side by side.
3. **Which version.** EPRA Earnings and the company's own FFO; FFO, normalised FFO and AFFO; per basic or per
   diluted share; at 100 % or at the group's share. Record the one whose definition you are quoting.
4. **Is it already tagged?** `printed_measure_tagged` means the accounts have the figure: use the engine's.
5. **Which years.** The latest, always. Five years of the per-share figures and of homes closed, if the same
   definition holds in all; the first year with another definition ends the series: say so in the note.

What the company does not print is not estimated from two other figures: it goes in «Lo que no sé».

## Using one

- The note names it as the company's: «FFO según la empresa», with its definition in the first mention.
- `{{valor:printed.<id>:<year>}}` writes the figure. The table `printed_measures` shows them all.
- The answer of the command has `cross_check`: a printed figure far from the engine's is a finding to explain in
  section 9, never a reason to pick the prettier one.
