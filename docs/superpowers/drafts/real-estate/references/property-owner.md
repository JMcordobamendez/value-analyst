> DRAFT: not usable until Task 13 of the real-estate plan. See `README.md` of the drafts.

# A company that lives from rents

For `property_owner`: REITs, SOCIMIs and European property companies. You are judging four things: what the
buildings are worth and who says so, what the debt will cost when it falls due, what it costs to keep the rent,
and whether each share has more than before.

## What not to use here

- **PER and margins** when the buildings are at fair value: the profit holds changes of value that nobody has paid.
- **FCF normalizado, maintenance capex, ROCE, ROIC**: the engine refuses them for this kind and says why.
- **Price to book of a US company**: its buildings are at depreciated cost, which is nobody's idea of their worth.
- **The dividend yield as proof of anything**: a REIT must distribute; the question is with whose money.

## Measures to record

| | IFRS (EPRA) | United States |
|---|---|---|
| Always | `epra_nta_ps`, `portfolio_value`, `epra_earnings`, `epra_eps`, `epra_ltv`, `epra_vacancy`, `epra_cost_ratio` | `ffo`, `ffo_ps`, `affo`, `affo_ps`, `occupancy` |
| Debt | `average_debt_cost`, `average_debt_maturity`, `fixed_rate_share`, `debt_due_3y` | the same |
| If printed | `epra_nrv_ps`, `epra_ndv_ps`, `epra_niy`, `wault`, `lfl_rent_growth`, `recurring_capex`, `property_capex_existing`, `capitalised_overheads`, `jv_net_debt_share`, the company's own `ffo` and `affo` | `wault`, `lfl_rent_growth`, `recurring_capex`, `capitalised_overheads`, `jv_net_debt_share` |

EPRA puts its measures in one table with their pages; the bridges behind it are what you read. A US company has the
reconciliation of FFO in Item 7 and the debt by year in the debt note. It publishes no appraisal: there is no NAV
to record, and you do not make one, nor take an analyst's.

## What the engine gives

Tables `metrics_property`, `printed_measures` and, in the annex, `ffo_bridge`. The figures that carry the argument:

- `operating_yield` against `debt_cost`: the result after overheads over the whole price, against the price of the
  money. A yield below the cost of debt means growth with debt takes value away until rents rise.
- `ffo_ps` and `shares_diluted` side by side, never `ffo` alone.
- `cash_after_improvements` against dividends: what was left after works and leasing.
- `net_debt_operating_result` and `net_debt_property`. The second says on what base: appraisal or cost.
- `ffo_vs_printed`: the engine's FFO follows Nareit on tagged lines. A gap of a few points is joint ventures or
  minor items; more than that is a definition you have to quote.

## How to read it

**The value.** NRV, NTA and NDV are the same equity with different taxes and debt: NRV is the cost of rebuilding,
NTA assumes some sales, NDV marks the debt and takes all the deferred tax. Say which one the company leads with and
what the other two are. EPRA itself warns that NDV is not a liquidation value. Then the appraisal: who signs it, how
often, who pays, which yields it uses, what the company says half a point does, and what the sales of the year
closed at against their last appraisal. That last one is the only test with somebody else's money.

**The debt.** Average cost is the past. What matters is the debt that falls due in three years, its coupon, and what
the same company paid for its last issue: quote both and leave the subtraction to words. Then hedges and their end,
covenants, floating debt, secured debt, and the debt of joint ventures with the guarantees given to them: it is
outside the balance sheet and the company's LTV may leave it out.

**The rent.** Like-for-like only counts buildings held in both years: ask how much of it is indexation, how much
occupancy, and how much came from works charged as capex. Occupancy by surface, by number of buildings and by rental
value are three figures: name the base. A WAULT to first break and one to expiry are two.

**Capex.** «Recurring capex» is the company's opinion. Put beside it, with their passages, the leasing costs, the
works on buildings already held and the depreciation; if the company capitalises overheads or interest, how much.
A net lease moves the works to the tenant: true until the tenant leaves.

**Dilution.** Issuing shares below NTA to buy buildings gives value away; above it, may create it. Compare the growth
of the total with that of each share (`ffo_growth_diluted_away`) and quote the price of the year's issues.

**Who runs it.** An external manager paid on assets is paid to buy. Quote the contract: base, minimum, incentive,
cost of ending it. Look for buildings bought from the manager or a shareholder.

## Where the money hides

- The year's profit is mostly revaluation, or the sale of a building in the US: the engine's sentence under the first
  table says it; section 9 explains it.
- FFO «adjusted» for costs that come back every year (incentives, refinancing, restructuring).
- Hybrids and preferred shares that LTV leaves out and that are paid before you.
- Land and works at cost: no yield yet, no rent, and interest capitalised meanwhile.
- A buyer who bought with the seller's money: seller loans, guaranteed rent, repurchase agreements.
- Tax status: the conditions of the SOCIMI or REIT regime, and what is due if they are lost.

## Comparables

Compare with owners of the same type of building and the same accounting. A European company at appraisal and a US one
at cost share no balance ratio. A higher yield is first a question about the rent, not a bargain.
