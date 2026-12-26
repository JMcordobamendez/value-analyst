# 0020 — What the price discounts, answers in print and plain words

Date: 2026-12-26. Josemi read the 29 pages of the Merlin note as a reader. Questions: what does a reader learn
from the price of a property company without a value of the share, and what on the page is written for the machine
and not for him? Design: `docs/superpowers/specs/2026-12-26-reader-first-design.md`, with its amendments.

## Decision

- **«Qué descuenta el precio»**, for an owner of property that does not develop: the property that the price pays,
  the yield that comes out at that price and the net asset value per share if the required yield rises 0,25, 0,5 or
  1 point. It is arithmetic on figures the company prints and a price. No row is a value of the share and the
  engine chooses no yield.
- **What it refuses.** Net asset value and its figure per share that are not one measure; a split the engine knows
  of and does not adjust; a figure that was not copied (each is named); a yield that is not positive; a price below
  the point where no property is left; several classes of shares (the two rows with the price).
- **Minorities.** Net asset value is the parent's and the balance holds all the property. The property of the
  non-controlling interests is copied as printed (`minority_property`) and taken out, and the table says how much.
  Without it: up to 5 % of total equity the rows are computed and the table says which way they err; above it they
  are gaps. Under a tenth of their equity the copied figure is taken for one of another scale.
- **Scale.** `nav` over `nav_per_share` is a count of shares. A factor of 1.4 or more from the company's count (or
  the recorded diluted shares) refuses the rows. It is the step of the guard of the count, one rule. With nothing
  to compare with, the table says the scale was not checked.
- **Answers are printed.** Section 11 prints the first two sentences of the answer to each question, those that
  changed the note or stayed open first, with the evidence said in words. The judge writes in Spanish. Too many
  quotations in another language in the prose stop the note.
- **No word of the code on the page.** No command, option, code, constant or override id in a table or in the
  summary: a test walks the sentences of the registry and the fixed texts. The codes stay in the analysis. The
  first-page figures lose their quality marks to one closing line.

## What it does not cover

- The yield of the company (`net_initial_yield`) is taken as recorded: a topped-up or a gross yield copied under
  that name is not seen.
- The check of scale of the minorities only refuses a figure far too small; one far too large is refused only when
  it is not below all the property. The floor of a tenth holds for small minorities too: a right figure under it
  loses the table, and without the figure the table comes out with their property inside.
- A refusal for the minorities or the scale hides the figures of the company that were not copied: they are named
  once it is settled.
- With neither a count of shares nor diluted shares the scale of the net asset value is not checked.
- Developers, mixed companies and a comparison of the discount between companies are not done.
