# 0006 — Lease principal not tagged while the balance holds finance leases

Date: 2026-10-23. Question: when a filer does not tag the principal paid on leases, is the zero the
spec takes for it still a plain official figure if the balance sheet of that year holds finance
leases? (Final review of Plan 2, finding I4; ruling of the controller after it.)

## Evidence

- Spec 472-475: «For US GAAP filers there is no lease principal in financing for operating leases,
  so the term is 0 and the formula is the same as Josemi's.» The zero is justified by the operating
  leases only.
- Spec 498: «US GAAP finance leases are treated like IFRS 16 leases», whose principal is a financing
  outflow the formula charges.
- Code at commit 54ad572: `capex.lease_principal` read `Grid.opt`, so an untagged principal was an
  assumed zero (note `assumed_zero:lease_principal_paid@Y`) whatever the balance held, and the FCF
  and the simple FCF printed a plain ✓ (✓E for the headline). `blocks.leases` and the lease lines
  accept `CapitalLeaseObligations*` as well as the finance lease concepts, so the balance did hold
  the leases.
- The frozen real data (`valor accounts <ticker> --years 12`, offline, 2026-10-23; sums of
  `lease_current` and `lease_noncurrent`, all ✓):
  - Apple: 661 M (2020: 24 + 637), 848 M (2021), 941 M (2022), 1.024 M (2023: 165 + 859),
    896 M (2024), 1.230 M (2025). `lease_principal_paid` is not tagged in any year.
  - Walmart: 6.568 M (2017: 565 + 6.003) and 7.447 M (2018: 667 + 6.780) of capital leases, principal
    not tagged; from the 2020 report on the principal is tagged (485 M in 2020). The 2019 leases are
    a conflict (no value: the finance lease concept says 0, the capital lease one 729 M current and
    6.683 M non-current), which counts as holding leases, so 2019 is judged like 2017-2018.
  - Micron: 2.387 M of leases in 2026 (491 + 1.896) and 591 M in 2019, principal not tagged those two
    years (it is tagged 2020-2025, 85-323 M).
- Before the change the notes did say «tratada como 0: lease_principal_paid», but the mark was a plain
  ✓ and the figure fed the FCF, its yields and the windows without any judgement.

## Decision

`capex.lease_principal` keeps the assumed zero, and when the principal is not tagged and the year's
balance holds finance leases (`lease_current` or `lease_noncurrent` with a value above zero, or in conflict with any alternative above zero) the
result carries the judgement flag (J) and the note `lease_principal_not_tagged`, on top of the
assumed-zero note. Every figure that charges the principal inherits both: the headline `fcf` (unless
`blocks.leases_inside_debt` holds, where the principal is not an input at all, decisions/0005),
`fcf_simple`, `fcf_minus_sbc`, and what is built on them (the means, the yields, the cash
conversion). The report prints the note beside the mark. With no finance leases on the balance (the
lines untagged, zero, or without a value) the assumed zero stays as it was: a plain ✓ and its note.

The alternative, a gap, was rejected: it would erase Apple's FCF in every year it has finance leases
(2020-2025) because the filer does not tag a principal that is small against the cash flow (at
most 0.9 % of Apple's 2023 operating cash flow of 110.543 M, even if all of its 1.024 M of leases
were repaid in that one year). J keeps the
figure, says the zero is ours, and lets the reader weigh it.

Effect on the frozen companies: Apple's headline FCF 2020-2025 goes from ✓E to ✓EJ and its simple FCF
from ✓ to ✓J; Walmart's simple FCF of 2017-2019 and its headline of 2018-2019 carry the note (its marks
already had J from the depreciation); Micron's simple FCF of 2019 and 2026 is ✓J.

## Consequences for Plan 3

- A principal that is tagged under a concept the mapping does not know (a filer's own extension)
  looks like an untagged one: the mapping could learn the pre-ASC 842 concept names.
- The test is on the balance of the same year only. A filer whose leases are all operating leases
  but tagged under a finance-lease concept would be judged without a payment to hide.
