# Plan 10: own cash as the headline, unread financial assets, working capital

Approved in outline by Josemi on 2026-12-22, after the review of the third Pluxee note (`Pluxee-3`).

## Why

The third Pluxee note led with an 11.7 % yield and «Caja neta 0,3x», both on a basis called «toda la caja»
that is neither. The balance sheet of August 2026 holds 1,306 M EUR of cash, **1,320 M EUR of current
financial assets** (term deposits, government bonds and money-market funds of 3 to 12 months) and 922 M EUR
of restricted cash. The second figure is tagged `ifrs-full:OtherCurrentFinancialAssets`, which the mapping
leaves out on purpose (it may hold derivatives and loans), and nothing tells the session that it was left
out: it is not an extension, so `valor gaps` does not list it. With it in, the EV on «all the cash» is about
400 M EUR and its yields are absurd, because nearly all that cash backs vouchers. The only basis that means
something for such a company is its own cash.

## What changes

### A. The unread line is visible

1. New chart line `other_current_financial_assets`, balance sheet, instant, currency, **not** `liquid`, right
   after `marketable_noncurrent`. Spanish label: «Otros activos financieros corrientes (no restados como
   caja)». IFRS candidate: `OtherCurrentFinancialAssets` only. `CurrentFinancialAssets` is left out (review
   of 2026-12-22): that total normally holds the cash (UL 2025: 5,062 = 3,941 of cash + 1,121), so it can
   neither be told as «not subtracted as cash» nor be moved onto a liquid line. US GAAP: no candidate, with a
   comment.
2. No EV, net debt or invested capital reads it. An override of that concept onto `liquid_investments` or
   `marketable_current` takes it out of this line (the override outranks the mapping), so it is never counted
   twice.
3. When the line of the latest year is at least 10 % of `liquid` of that year, a sentence under the key
   figures and under the market table says it, with the engine's figure:
   «El balance tiene {amount} de otros activos financieros corrientes que no se restan como caja: la deuda
   neta y el VE con toda la caja salen más altos de lo que saldrían con ellos». Not printed under the key
   figures when those rows are on own cash only (part B), because own cash is not affected by it.
4. `labels_pdf.toml` gets no new label in this plan. The chart, mapping and label versions go up as every
   change of them does; stored companies become `stale_data` until fetched again.

### B. Own cash leads

1. When the company has an own cash recorded for its latest fiscal year, the key figures (`key_rows`) show
   **only** the own-cash basis in the rows that depend on the cash and have an own-cash twin: the two yield
   rows and net debt / EBIT. The whole-cash rows leave the first page and stay in the tables of section 4.
2. A sentence under the key figures says where they went and why: «Las rentabilidades sobre el VE y la
   deuda neta usan solo la caja propia; con toda la caja, que incluye dinero ligado a los vales o fondos de
   clientes, están en la sección 4». The old sentence about the basis of the engine's net debt is dropped there when it no longer
   describes any row shown. The ROIC row keeps «(toda la caja)»: it has no own-cash basis.
3. No own cash recorded: nothing changes in the rows. A company with client funds and no own cash keeps the
   warning it has.
4. In the market and solidity tables the own-cash row comes **before** its whole-cash twin.

### C. The simple FCF without working capital

1. Two IFRS lines, cash-flow statement, flow, currency: `cfo_before_wc` (label «Flujo de explotación antes del
   circulante», concept `CashFlowsFromUsedInOperationsBeforeChangesInWorkingCapital`) and `wc_change_tagged`
   (label «Variación del circulante (como la etiqueta la empresa)», concept `IncreaseDecreaseInWorkingCapital`).
2. Many filers print the subtotal before tax and interest paid, and tag the change with either sign. So the
   variation is used only when the statement proves it: `wc_change = cfo − cfo_before_wc` and its absolute
   value equals the absolute value of `wc_change_tagged` within the rounding of the statement (the tolerance
   the accounting identities already use; otherwise 1 unit of the last printed digit × 2). Else the figure is
   a gap with its own reason, in Spanish: «el flujo de explotación antes del circulante y su variación no
   cuadran con el flujo de explotación».
3. New metrics in the cash table, after the simple FCF rows: «Variación del circulante (entrada de caja +)»
   and «FCF simple sin la variación del circulante» = `fcf_simple − wc_change`. No yield is built on them and
   they are not in the key figures. When no year has a figure, the two rows are not printed at all.
4. For Pluxee FY2026 the expected figures are 72 and 252 M EUR (439 − 367; 324 − 72), and for FY2025 127 and
   270 (508 − 381; 397 − 127).

### D. The skill

1. Step 3: when `other_current_financial_assets` has a figure, read the note that describes it; the cell's
   `concept` says which concept fed it. Money held for clients or restricted is `client_funds_assets`, never
   cash. Only if the whole line is the company's deposits, bills, short-term government bonds or money-market
   funds: override (`--semantic`) `OtherCurrentFinancialAssets` onto `liquid_investments`, or onto
   `marketable_current` when the first already has a figure (an override replaces, it does not add; both
   taken: leave it). `CurrentFinancialAssets` is never moved, because that total usually includes the cash.
   Else say in «Lo que no sé» what it is. An asset held in the company's name but funded
   with the float stays in the whole-cash basis: own cash is what sets it apart.
2. A company that holds client funds: the paragraph on leverage and EV quotes, when the report gives them, the
   income from the clients' money, the gross borrowing cost and the income from its own cash.
3. «Último periodo» quotes the company's own current guidance, when published, with no multiple on it.
4. An outflow prints with a minus sign. Prose never writes «recompras de -99,0 M EUR» but names the line as an
   outflow: «salida de caja por recompras: -99,0 M EUR».
5. A company with own cash: the summary argues from own cash and never from the whole-cash rows.

## Acceptance

1. Suite and `ruff` green; new behaviour has tests and mutation rows that are killed.
2. A copy of the data of the third run, fetched again offline, gives: the memo line 1,320 (2026) and 971
   (2025) before the override and no figure after it; the figures of C4; key figures on own cash only.
3. The frozen deliveries (`Pluxee/`, `Pluxee-2/`, `Pluxee-3/`) still pass `check-delivery`.
4. A fourth paid note of Pluxee passes every check, and its whole PDF is looked at page by page.

## Out of scope

Tables for the figures the report gives only in its notes (gross borrowing cost, interest income), multiples on
guidance, an own-cash ROIC, and US GAAP twins of C.
