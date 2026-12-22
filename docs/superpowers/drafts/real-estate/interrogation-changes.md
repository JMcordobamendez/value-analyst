> DRAFT: not usable until Task 13 of the real-estate plan. See `README.md`.

# Edits of `references/interrogation.md`

## Mandatory questions, after the own cash

> A kind set by hand (`judgements.company_kind`) is one question, `"mandatory": {"kind": "company_kind", "id": 1}`: do
> the assets and the revenue of the latest report show what the note says this company is?
>
> The printed measures are asked by group and not one by one. `judgements.printed_measures` gives each entry its
> `group`; the question is `{"kind": "printed_measures", "id": <group>}`: 1 value, 2 earnings and cost, 3 portfolio, for
> the groups that hold a measure. Its auditor goes through **every** measure of the group and names the ids that fail:
> is the page of this company, consolidated, and of this year? does it print this figure under this name? is the
> definition quoted the one that applies to it? does the note use it for what it means?
> A verdict `no_respaldada` lists them in `falls`; each is removed (`printed_measure_not_removed`).
> The page of an entry is in each copy as `sources/printed-measure-<id>.txt`, and an answer quotes it with
> `"source": "printed-measure-<id>"`; an entry taken from a filing is quoted from that filing.

## The brief of each auditor, only when the run says the kind

Property owner. Each auditor tries one of these theses before settling on its own, A the first, B the second, C the
third; the fourth is for whoever finds it stronger:

1. The appraisal lags the market, and the sales of the year show it.
2. Per share, this company has not grown: the growth was bought with new shares.
3. What it calls recurring capex does not keep the rent.
4. The debt that falls due will take the dividend.

And asks, where the note is silent: who pays the appraiser; which measure of NAV it left out and what it says; what base
the occupancy has; what the joint ventures owe; what the manager earns by buying.

Homebuilder:

1. This margin is the top of the cycle.
2. The land was bought dear and has not been written down.
3. The profits of these years never became cash for the shareholder.
4. The debt is in the land creditors, the joint ventures or the options.

And asks, where the note is silent: what happened in the last bust; what the company gave away to sell; how much interest
sits in the inventories; whose are the buyers' advances; whether the stored years hold a downturn at all.

Both: is any figure at appraisal compared with one at cost? Is a measure of the company compared with a rival's under
another definition?
