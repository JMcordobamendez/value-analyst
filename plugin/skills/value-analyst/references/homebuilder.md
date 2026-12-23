# A company that also builds homes to sell them

For a company with `developer` in `kind.kind` or `kind.also`. It is a cyclical manufacturer whose raw material is land bought
years before the sale. Judge the cycle, the land and the cash, and keep this business apart from the rented one: a rent and a
delivery are worth different multiples.

## What not to use here

- **Any ratio of the whole group over one business's assets**: the operating result over the inventories, or over the
  investment property. The engine refuses them (`mixed_company`). Each business is measured with its own printed segment.
- **PER at a good moment.** It is lowest at the top of the cycle.
- **The year's operating cash flow alone**: negative when the company buys land and positive when it stops.
- **Consolidated revenue as the size of the business**: homes built in joint ventures are not in it, and building *for* those joint
  ventures is, at almost no margin.

## Measures to record

| | |
|---|---|
| Always | those of `property-owner.md`, and `rent_result`, `development_result`, `development_one_off_sales`, `development_inventory` (two years), `jv_net_debt_share` |
| If printed | `development_margin`, `order_book` |

They are in the segment note and in the management report. **`development_one_off_sales`** is what land and whole premises
added to the segment's result: look for their own lines in its table; if there are none, `--effect absent` with the passage
that shows it. If they were sold and what they earned is not printed, record nothing: the return is a gap. **One perimeter**: if the segments are proportional, the inventories
have to be proportional too; the definition you quote says which.

## What the engine gives

- `development_return`: the segment's result, without those sales, over its inventories. It joins margin and speed.
- `rent_yield`: the rental segment over the mean consolidated investment property. A segment that holds the
  company's share of its joint ventures serves only if they let no property: check it and say it in the
  `--definition` or `--reason`. If they do let, and no consolidated rental result is printed, record no
  `rent_result`. Look at what is inside the property that is not let yet.
- Gross margin and inventory turn are often gaps in Spain: accounts by nature have no cost of sales. The margin is the
  segment's.

## How to read it

**The joint ventures first.** How many, with whom, at what share, and who manages them. The balance shows one line; look for
four things behind it: loans and receivables from the group, the bank debt at 100 % and at its share, guarantees, and
the homes and orders that are theirs. The money lent can exceed the stake. Say in the first paragraph of section 4 how
much of the business is there.

**The cycle.** Where prices, rates and starts are, from official statistics. Margin today against the company's other
years; what happened to it in the last bust: written-down land, shares issued, debt renegotiated. If the bust is outside the
stored years, take it from the reports of the time, quoted.

**The land.** Years of deliveries it covers; when it was bought; what is still owed for it and what is only optional, with
the premiums paid. The engine has no figure for it: quote it. IAS 2 writes land down below cost and lets it come back up **to cost, never above**: old cheap land hides
value and recent dear land may hide a loss.

**The margin.** By year of delivery, not of sale. Which part of the segment is work for third parties. After an
acquisition, homes taken at fair value have little margin left in them, and a gain from buying below book value is a
one-off item to record: the engine takes out only what you recorded.

**What is sold once.** Land and whole premises are ordinary revenue and lift the year: they stay in
`property_operating_result` and are out of `development_return`. Give their amount beside any multiple of the first.

**Cash that is not free.** Buyers' advances: how much, where they are held and against what guarantee; money in escrow for a
bond. If the company subtracts them to give its net debt, say why its figure and the engine's differ.

**Why the debt fell.** Homes delivered, land not replaced, or a building sold? Loans tied to inventories are current
even when they fall due in years: read the table of maturities, not the current liabilities. And read what happened after the close: a bond extended in
February still counts as due in December's table.

**What came back.** Dividends and buybacks over the stored years, less shares issued.
