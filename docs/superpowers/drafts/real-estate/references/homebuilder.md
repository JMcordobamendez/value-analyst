> DRAFT: not usable until Task 13 of the real-estate plan. See `README.md` of the drafts.

# A company that builds homes to sell them

For `developer`. It is a cyclical manufacturer whose raw material is land bought years before the sale. One year says
almost nothing: judge the whole cycle, the price of the land and what came back to the shareholder.

## What not to use here

- **PER at a good moment.** It is lowest at the top of the cycle, when margins are highest.
- **FCF normalizado and maintenance capex**: they do not see land, which goes through inventories. The engine
  refuses them for this kind.
- **The year's operating cash flow alone**: negative when the company buys land and positive when it stops.
  A great year of cash may be a company that is not replacing its land.
- **Interest expense as proof of no debt**: builders charge their interest to the homes. Look at the interest incurred.

## Measures to record

| | |
|---|---|
| Always | `homes_closed`, `backlog_value`, `backlog_homes`, `lots_owned`, `lots_controlled` |
| Debt | `average_debt_cost`, `average_debt_maturity`, `debt_due_3y`, `land_creditors`, `jv_net_debt_share`, `interest_incurred` and `interest_in_cost_of_sales` when not tagged |
| If printed | `net_orders`, `cancellation_rate`, `land_inventory`, `wip_inventory`, `finished_inventory`, `land_commitments`, `customer_deposits`, `restricted_customer_cash`, `inventory_impairment`, `appraised_inventory_value` |

US builders print them in Items 1 and 7 and in the inventory and debt notes. In the UK, land creditors are in the note
of trade payables and in the financial review. In Spain, look in the notes of inventories, of advances from
customers and of commitments; plots, orders and deliveries are in the management report.
Record `land_creditors` even when it is awkward to find: without it the engine cannot show the real debt.

## What the engine gives

Tables `metrics_development` and `printed_measures`. The figures that carry the argument:

- `return_on_inventory`: profit before interest over the stock. It joins margin and speed; a high margin on land held
  ten years can return less than a thin one on land held two.
- `gross_margin_before_interest` and `margin_vs_cycle`: margin without the noise of capitalised interest, against the
  company's own median.
- `cycle_cash_conversion` and `cycle_payout`: of every euro of profit of the whole window, how much became cash and how
  much reached the shareholder.
- `book_compounding_*`: tangible book per share plus dividends. For a builder it is the closest thing to a record.
- `net_debt_land_creditors_equity` and `interest_cover_incurred`.
- `write_down_inventory`, with its worst year.

If the stored years hold no downturn, say it in the first paragraph of section 4: every mean is then a mean of good years.

## How to read it

**The cycle.** Prices, sales per site, incentives, mortgage rates, starts: official statistics first. Then this
company in the last bust: written-down land, shares issued, debt renegotiated. If the bust is outside the stored
years, take it from the reports of the time as cited prose.

**The land.** Years of deliveries owned and controlled; the years in which it was bought; how much of the sale price
is land; what it sells against what it buys. Owned land bought dear is a loss that has not been written yet: IFRS and
US GAAP write land down, never up, so old cheap land hides value and recent dear land hides a loss.

**Options and deposits.** An option limits the loss to the deposit and the work done, if the company walks away. Quote
the deposits, the rest of the price and what was lost on options dropped this year. When land was sold to a «bank» of
lots that the company will buy from, look for the commitment and who guarantees it.

**The margin.** By year of delivery, not of sale: the order book carries the margin of the last prices. Ask what was
given away (mortgage points, extras), and how much of the cost is interest and overheads capitalised earlier. After an
acquisition, homes taken at fair value have no margin left in them: the group's margin falls and says nothing of its trade.

**Cash that is not free.** Buyers' advances: how much, where they are held and against what guarantee. Creditors for land:
when they fall due. Cash at year end is the best of the year in many builders: quote the average or the peak debt if printed.

**The mortgage arm.** Its loans turn in weeks and its credit line is inside the group's debt. Give its size; do not subtract
it. Look for the loans the company must buy back.

**What came back.** Dividends and buybacks over the window, less shares issued, and at what multiple of tangible book
the company bought its own shares. Buying at the top and issuing in the bust undoes a decade.

## Where the money hides

- A profit from buying a company below its book value: the engine takes it out and says so; the note says who valued it
  and whether it is still provisional.
- Joint ventures: profit in one line, debt and guarantees off the balance sheet.
- Finished homes that nobody bought, inside «work in progress».
- Land «sold» with a right or a duty to buy it back.
- Provisions for defects and fire safety that grow every year as «exceptional».
- An appraisal of the land bank by the residual method: it moves several times what house prices move. Quote the
  sensitivity the company prints.

## Comparables

Same country and same part of the cycle. Companies that own their land and companies that option it have different margins,
turns and risk: compare `return_on_inventory` and the cycle, not the margin.
