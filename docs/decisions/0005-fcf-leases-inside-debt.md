# 0005 — Headline FCF when the debt already holds the leases

Date: 2026-10-23. Question: Micron's tagged debt contains its finance leases; does the headline
FCF still charge the lease principal? (Task 17 of Plan 2, ruling after the first re-review.)

## Evidence

- Spec 405-406: «Financial debt = short-term + long-term financial debt (loans and bonds). Lease
  liabilities are kept separate.»
- Spec 472-476: «FCF (per year) = cash from operations - lease principal paid - maintenance capex
  (estimate)», with no exception stated; 477-479 add «FCF before leases = cash from operations -
  maintenance capex» and «simple FCF = cash from operations - total capex - lease principal paid».
- Spec 486-492: the headline yield is FCF over the adjusted EV; the variant is FCF before leases over
  the adjusted EV plus lease liabilities. «The headline numerator and denominator both exclude leases
  from debt while charging their cash cost; the variant treats leases as debt and does not charge
  them.» Those are the two consistent pairs.
- Micron: `LongTermDebtAndCapitalLeaseObligations` is the long-term debt concept, and the current
  debt includes the current lease (equal to it to the dollar only in FY2021, 2022, 2025 and 2026:
  155/155, 103/103, 560/560, 491/491; in FY2019, 2020, 2023 and 2024 the current debt is larger),
  so the adjusted EV already counts the leases.
  With the literal formula (code at commit 04d32ce, Micron on the frozen fixtures with a stored
  quote of 100, last5, 2026-10-22) the headline yield was 0.27523 against 0.27708 for the variant:
  a charged FCF over an EV that already carries the leases, neither pair of 486-492. From HEAD the
  same run gives equal yields (`tests/test_golden_micron.py` asserts the equality).

## Decision

When `blocks.leases_inside_debt` holds (a debt line tagged with a concept that includes the finance
leases, and at least one lease line tagged), the headline `fcf` is cash from operations - maintenance
capex, the figure of `fcf_before_leases`, marked J with the note `leases_inside_debt`. It does not
read `lease_principal_paid` at all, so it inherits no mark from it and a conflicting principal does
not void it. `fcf_simple` keeps the literal formula (it charges the principal) and carries no J. The
spec text stays as approved; this record is the amendment.

Effect on Micron: FCF 2020 is 83 (was -165); the headline yield equals the variant in every window
(pinned by a golden test).

## Consequences for Plan 3

- The pairing is decided per FCF year while the EV is the latest year's: a filer whose debt concept
  changes inside a window mixes charged and uncharged years under one EV.
- The guard is all-or-nothing: a per-side guard would count Micron's current leases twice (its
  current debt is tagged plain `DebtCurrent`). A filer that combines only one side and has unrelated
  leases on the other loses those from `leases`.
