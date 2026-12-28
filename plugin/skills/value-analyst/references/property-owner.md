# A company that lives from rents

You are judging four things: what the buildings are worth and who says so, what the debt will cost when it falls due, what
is left for the shareholder after keeping the rent, and whether each share has more than before.

## What not to use here

- **PER and margins**: the profit holds changes of value that nobody has paid.
- **FCF normalizado, maintenance capex, ROCE, ROIC, EV/EBIT**: the engine refuses them for this kind and says why.
- **The dividend yield as proof of anything**: a SOCIMI must distribute; the question is with whose money.
- **Your own sums on the profit**: an FFO is never by hand, only the engine's (table `ffo`). A revaluation taken off the profit
  alone is wrong: the deferred tax and the minorities' share that go with it come off too. With a term missing there is no figure:
  say which one is not known.

**When the revenue is the rents.** An owner that tags `ifrs-full:RentalIncome` and no revenue has the rents as its
«Ingresos»/«Ventas», with a note beside each figure: call them rents in your prose, and expect no gross margin and no growth
across a change of tag. Where any report of the year tags other sales too (goods, services, works, hotels,
royalties, «other revenue»), however small, the revenue is a gap: read the total in the report.

## Measures to record

| | |
|---|---|
| Always | `total_debt` (two years), `fair_value_change`, `jv_result_in_operating_result`, `disposal_and_bargain_gains`, `debt_due_3y`, `diluted_shares` (the latest year and the oldest whose report can be opened, five years back or more if possible) |
| If printed | `nav` (the total, the parent's: EPRA NTA when there is one), `nav_per_share`, `company_net_debt`, `ltv`, `average_debt_cost`, `occupancy`, `epra_earnings`, `jv_net_debt_share`, `net_initial_yield`, `minority_property` (only with minorities; above 5 % of total equity `price_discount` needs it) |
| For the FFO, the same two years, and more where their reports are open (the table shows up to five) | `impairments`, `financial_value_change`, `tax_on_adjustments`, `jv_adjustments` (unless the accounts tag their associates at 0, at the close before too when no result of theirs is tagged, and no result of theirs is inside the operating one), `minority_adjustments` (above 5 % of total equity; when the accounts do not say whether there are minorities; or with none at the close and a profit of theirs in the year), `hybrid_coupon`; `company_ffo` when the company publishes one |
| For the FFO too, where the company does not develop, unless the accounts tag inventories at 0 at the close of the year before and none other than 0 at the close of the year | `trading_margin`, or `trading_sales` and `trading_cost`; with no inventories on the balance, `trading_margin --effect absent` with the passage of the balance that shows it |
| When the company has minorities, had them at the close before or the accounts do not say (the dividends paid include theirs), when `distributions` is a gap, or the cash flow statement shows money returned to the shareholders besides dividends (share premium, capital) | `shareholder_distributions`: **everything** paid to the shareholders in the year, dividends included; two rows of the statement are two `--part` |

EPRA puts its measures in one table with their pages; the bridges behind it are what you read.

## Before the tables

Before `valor report-tables`. Record with `valor printed-measure` as
`references/printed-measures.md` says: `total_debt` first, then `fair_value_change`,
`jv_result_in_operating_result` and `disposal_and_bargain_gains`, each with its effect or as `absent`, then
the rest of the list of your reference. Close the two latest years. Go further back only for
`diluted_shares`, from the oldest report that can be opened (five years back or more if possible), and
for what the note argues with, such as the margin of the previous cycle. It is done when
`valor metrics <TICKER>` shows no gap in the latest year that a record of this step (a printed measure, an
override, a share count, an own cash) could close, and each item of your reference's list that the report
prints is recorded for the two latest years. In the earlier of the two, a figure that needs a third year
stays a gap, as do earlier gaps: `debt_cost` and `development_return` (means of two balances) and
`diluted_shares_growth`. They are said, not closed. Each `warnings` of a record or of `valor metrics`
about the FFO is read and settled before `valor report-tables`.

A property company records `diluted_shares` of the latest year before `valor share-count` (`valor printed-measure`): its tagged accounts give no average of shares, and the count is checked against that figure.

## What the engine gives

Tables `metrics_real_estate`, `ffo`, `printed_measures` and, where the company does not also develop, `price_discount`.
The figures that carry the argument:

- `property_operating_result`: the operating result plus depreciation, without revaluation, sales of fixed assets or joint
  ventures. Do not call it recurring: other one-off sales may be inside. It is **after overheads** and its base is the price the market pays
  (EV): `operating_yield` is not a cap rate nor the appraiser's yield, and at a deep discount to net asset value
  it can come out above it. Do not compare them as like with like.
- `operating_yield` (with `result_on_property`, only where the company does not also develop) against the cost
  of money. The property under `result_on_property` holds works and land not let yet. The average cost is the
  past: against it a new building may look profitable and lose money. Compare with **what the company would
  pay today**, from its last issue or loan, quoted.
- `price_discount` puts the whole difference between price and net asset value on the buildings and gives the yield
  that price implies (cite them as `{{valor:market.paid_over_property}}`, `{{valor:market.implied_yield}}`,
  `{{valor:market.nav_yield_up_025}}`, `_050` and `_100`).
  It needs `nav` and `nav_per_share` of one basis, appraiser and holders, and `net_initial_yield`, all of the last year.
  `nav` is the parent's, so the buildings of the minorities are not the shares': record `minority_property`, the
  investment property at fair value of the non-controlling interests, where the company prints it (column
  «Non-controlling interests» of the EPRA LTV table, or the note on them; if the report prints it, or
  `net_initial_yield`, only as a picture, `references/printed-measures.md` says how it is read). Without it, up to 5 % of total
  equity the rows are computed with their buildings inside and the table says which way that errs; above 5 %
  they are gaps. If the balance does not say whether there are minorities, the table says so.
  With it recorded the table says how much was taken out; under a tenth of their equity the rows are gaps: check
  the scale it was copied with.
  If `nav` over `nav_per_share` is not near the count of shares of the company, the rows are gaps: look in the report
  for a figure recorded in another scale (thousands, millions) and record it again.
  As the price to net asset value, with no count of shares (`share-count`) its two rows with the price are gaps.
  Unlike `operating_yield`, `net_initial_yield` is the one that is compared with a yield of an appraiser. None of its
  rows is a value of the share or a target.
- `net_debt_operating_result`, `interest_cover_property` and `debt_due_3y_share`.
- `fair_value_share`: how much of the profit is appraisal.
- `ffo` («Del beneficio al FFO»): the profit of the parent's shareholders without appraisals, sales or other changes of value, and
  without the tax and minorities that go with them. It is not cash: the works on the buildings are not taken off. The like measure
  is the EPRA Earnings; a company's own FFO leaves out what it chooses. The tax left inside is printed: a large one asks whether the
  split was well copied. Where the company also develops the table has another name and your prose follows it: never call it an FFO
  there. Cite its figures as `{{valor:metric.ffo:2025}}`, `{{valor:metric.vs_company:2025}}` and `{{valor:market.price_ffo}}`.
- `payout_epra`: what was paid out of what was earned with rents.
- `diluted_shares_growth`, on the first page. The count is the mean of the year: an issue of last July still moves this year's.

## How to read it

**The value.** NRV, NTA and NDV are the same equity with different taxes and debt: NRV is the cost of rebuilding,
NTA assumes some sales, NDV marks the debt and takes all the deferred tax. Some companies print a fourth thing under the same name,
assets less net debt, which takes off neither taxes nor the other liabilities (`--basis assets_less_debt`): say that it is higher. Say which one the company leads with and
what the other two are. Then the appraisal: who signs it, how often, who pays, which yields it uses, what the company says
half a point does, and what the sales of the year closed at against their last appraisal. That last one is the only test
with somebody else's money.

**The debt.** What falls due in three years, its coupon, and what the last issue cost: quote both. Then hedges and their
end, covenants, floating debt, secured debt, and the debt of joint ventures with the guarantees given to them. Whether the
parent answers for each loan is often not said: look for it and, if it is not there, say so.

**The rent.** Like-for-like only counts buildings held in both years: ask how much of it is indexation, how much
occupancy, and how much came from works. Occupancy by surface, by number of buildings and by rental value are three figures:
name the base.

**Keeping the rent.** Works on buildings already held, leasing costs, rent-free months, overheads capitalised: the company
decides what it calls recurring. Put its figure beside the others, with their passages.

**Dilution.** Issuing shares below net asset value to buy buildings gives value away; above it, may create it.
Quote the shares and the price of each issue of the decade, and what the earnings of each share did
afterwards. After a split or a consolidation, take each year of `diluted_shares` from the comparative column
of a later report, the newest that has the year. Never mix counts from before with counts from after, the
tagged `shares_diluted` of older reports included.

**Leases.** When the engine reads no lease liability it counts 0 and says so under the table. It is what the
company owes for what it rents, never its rents. Look for the note of leases and say the amount if there is one.

**Who runs it.** An external manager paid on assets is paid to buy. Quote the contract. Look for buildings bought from the
manager or a shareholder.

## Where the money hides

- Buildings moved from inventories to investment property: from then on they rise by appraisal, and inventories fall without
  a sale.
- A change from cost to fair value: equity jumps in one year and nothing happened. The tables say from which year the balances
  are restated; do not write a growth figure across it.
- Hybrids and preferred shares that LTV leaves out and that are paid before you.
- Land and works at cost: no rent yet, and interest capitalised meanwhile.
- Seller loans, guaranteed rent and repurchase agreements behind a good sale.
- The conditions of the tax regime, and what is due if they are lost.
