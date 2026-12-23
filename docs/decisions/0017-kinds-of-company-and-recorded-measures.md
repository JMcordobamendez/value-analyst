# 0017 — Kinds of company, and measures recorded from the page

Date: 2026-12-23 (phase 1: European property companies). Spec:
`docs/superpowers/specs/2026-12-22-real-estate-design.md`; plan: `docs/superpowers/plans/2026-12-22-real-estate.md`.

## Decision

1. **A company has a kind**: `general`, `property_owner` or `developer`, with a second business in `also`. For ESEF
   it is told by the balance (property owned, inventories and joint ventures over total assets). What the balance
   does not settle is left as a candidate that the session answers with a reason; no tables come until it does. A
   kind set by hand is a judgement, and the auditors question it. Banks and insurers stay refused.
2. **A general company does not change by one byte** (`tests/test_report_baseline.py`). That holds for the
   frozen companies; the one change to all ESEF companies is that interest paid tagged as a receipt is now a gap
   (`paid_tagged_as_receipt`) instead of a positive figure.
3. **The figures no tag carries are recorded from the page**, with `valor printed-measure`: the figure, its
   quotation and page, and a definition where the company has its own. The engine checks what it can against the
   tags and says the difference; a figure that reads in two ways is refused. A measure not recorded is a gap with
   its reason, never a zero and never a proxy.
4. **The first page of a property company leads with the property**: value, debt over value, what the rents pay,
   net asset value per share. No FCF yield, ROCE or FFO.
5. **Phase 1 accepts a developer only when it also owns property**; alone it answers `kind_not_ready`.

## Left out, and why

- A NAV or a portfolio value at a yield of the engine's own, an NOI, and a profit at a mid-cycle margin: each is an
  opinion of the engine that would print as a fact.
- FFO computed by the engine: there is no single definition, and under IFRS with fair value it is not needed.
- New chart lines and debt lines for property: recorded figures are right where the tags are not, and a new line
  would add a row to the report of companies that are not property companies.
- Proportional consolidation and land banks by site: the engine does not rebuild the accounts.
- Mortgage REITs, agencies, funds, hotel and care operators: other businesses, out of scope.
- US property companies, pure developers and comparison: later phases, listed in `docs/PENDIENTES.md`.
