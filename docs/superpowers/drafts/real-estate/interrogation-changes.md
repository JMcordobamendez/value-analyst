> DRAFT: not usable until Task 8 of the real-estate plan. See `README.md` of the drafts.

# Edits of `references/interrogation.md`

## Mandatory questions, after the own cash

> A kind set by hand (`judgements.company_kind`) is one question, `"mandatory": {"kind": "company_kind", "id": 1}`: do
> the assets, the revenue and the profit by segment of the latest report show what the note says this company is?
>
> The printed measures are asked by group. `judgements.printed_measures` gives each entry its `group`; the question is
> `{"kind": "printed_measures", "id": <group>}`: 1 debt, 2 result, 3 value, for the groups that hold a measure. Its
> auditor goes through **every** measure of the group and names the ids that fail:
> is the page of this company, consolidated, and of this year? does it print this figure under this name, in this unit?
> is the definition quoted the one that applies? if it has parts, are they all of it, and is none counted twice?
> does the same report print another value for it, and does the note say so?
> For the three items of the operating result: did it raise the result or lower it, and is an «absent» really outside it?
> For the net asset value: is the basis the one the page describes, and is the appraiser the one that signed? does the report print the
> parent's figure when the note uses the one with minorities? For a debt extended after the close: does the passage say which debt and until when, and was it inside
> the three-year figure? For a figure in parts: is each part in the unit of its own table?
> For a development result: does it hold sales of land or of whole premises that nobody recorded?
> A verdict `no_respaldada` lists them in `falls`; each is removed (`printed_measure_not_removed`).
> The pages of an entry are in each copy as `sources/printed-measure-<id>.txt`, and an answer quotes them with
> `"source": "printed-measure-<id>"`.

## The brief of each auditor, only when the run says the kind

Property owner. Each auditor tries one of these theses before settling on its own, A the first, B the second, C the
third; the fourth is for whoever finds it stronger:

1. The appraisal lags the market, and the sales of the year show it.
2. The debt that falls due will be renewed dearer and will take the dividend.
3. The dividend is not paid with rents.
4. Per share, this company has not grown.

Developer with rented property:

1. The risk is in the joint ventures, and the balance sheet does not show it.
2. This margin is the top of the cycle.
3. The profit is appraisal and work for its own joint ventures, not homes sold to third parties.
4. The debt fell because it is not buying land.

And asks, where the note is silent: who pays the appraiser; what base the occupancy has; what the joint ventures owe and who
guarantees it; how much of the debt the parent answers for; whose are the buyers' advances; which years of the series are on
another accounting basis.

Both: are there more shares than two years ago, and does the note say when they were issued? Is any figure at appraisal compared with one at cost? Is a ratio built from a consolidated figure and a proportional one?
