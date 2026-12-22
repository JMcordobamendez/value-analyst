# 0016 — Own cash leads, and a price has a date

Date: 2026-12-22 (Plan 10; code merged into `main`, `3408de6` to `70b7096`, fast-forward, local). Spec:
`docs/superpowers/specs/2026-12-22-value-analyst-plan10-own-cash-headline-design.md`. It continues 0014 and 0015.

## Decision

1. **A company that holds client money leads with its own cash.** When a run has a recorded own cash
   (`valor own-cash`), the first page and the summary use it in every figure that depends on the cash: yields over
   the EV, net debt / EBIT. The figures on the whole cash stay in section 4, always named «(toda la caja)».
2. **Other current financial assets are read and named, not subtracted.** The report says the figure and that the
   net debt would be lower with it. Only `OtherCurrentFinancialAssets` is mapped: the wide `CurrentFinancialAssets`
   normally holds the cash itself (Unilever 5,062 = 3,941 + 1,121 M EUR) and would count it twice.
3. **The change in working capital is shown, and the simple FCF without it.** The change a company tags itself is
   kept out of the report: its sign is not proven.
4. **A price with sessions after it never prints as today's.** The title reads «Ratios al precio del <date>», the
   notes give its age, and the PDF footer carries the date of the price. A fetch that brings no price no longer
   hides the one recorded by hand.

## Measured on Pluxee, fiscal 2026 (M EUR, price 12.32 EUR of 2026-12-09, by hand, not cross-checked)

| Figure | Own cash | Whole cash |
|---|---|---|
| Adjusted EV | 2,477.7 | 1,719.7 |
| EV / EBIT | 8.4x | 5.8x |
| Normalised FCF (all the capex) over adjusted EV | 8.2 % | 11.7 % |
| The same over the conservative EV | 6.6 % | 8.6 % |

Net debt / EBIT is 2.3x on own cash. Other current financial assets 1,320 (971 in 2025); working capital 72 (127);
simple FCF without it 252 (270).

## The note

One paid session (33.12 USD): 44 questions, 41 upheld, 3 disputed, 3 empty rows out of 8 in the key figures (the
limit is 3). The review of all its pages found the title «Ratios a precio de hoy» over a price 13 days old. The
delivery `Pluxee-4/` is that session's note with its tables and its print made again by the engine at `70b7096`, with no
second session: six lines differ, all about the date of the price. The audited copy was not touched. `check-note`,
`check-pdf` and `check-delivery` are ok.

Full suite at `70b7096`: 9,863 passed, 8 skipped, 0 failed.

## Rejected

- **Cutting tables by a second line budget for portrait pages** (`fix/portrait-pages`, `40f8d70`, not merged): one
  page less out of 43 for four new constants. Lines have different heights, so counting them cannot fill a page.
- **Changing the judge of the interrogation**: it was calibrated on the bench, and a change needs the bench again.
