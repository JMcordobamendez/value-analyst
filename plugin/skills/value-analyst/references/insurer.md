# A company that sells non-life insurance

For a company with `insurer` in `kind.kind`. It is paid before it knows what the sale costs: the premium comes in today
and the claims are paid later, some of them years later. You are judging four things: whether insuring itself makes
money, whether the provisions for past claims hold, where the policyholders' money is, and how much of the capital can
reach the shareholder.

## Step 2: naming it

Read in the latest annual report what the company insures and by which model it measures its contracts. A non-life
insurer under the premium allocation approach is answered
`valor fetch <LEI> --years 12 --ticker <exchange ticker> --kind insurer --kind-reason "<pasaje y página>"`, the reason in Spanish. A reinsurer, or one
that also writes life, is `--kind reinsurer` or `--kind composite`, which answer `kind_not_ready`: tell Josemi and stop.
A group that only has a small insurance arm of its own is not an insurer: `--kind general`, with its reason.
`kind_refused` with `insurer_with_bank` is a bank too: say why and stop. `no_ifrs17_report` is a company with no report
on the present standard: stop and say so.

## Before the tables

First record with `valor printed-measure` what «Measures to record» marks as needed. Until the lines of its check are
answered `valor report-tables` answers `insurer_check_pending` with what is missing. With them recorded it may still
refuse the company: `kind_refused` with `insurer_mixed` (insurance is under half of its liabilities) or `kind_not_ready`
(under 90 % of them are under the premium allocation approach). Then say why and stop.

## What not to use here

- **Free cash flow, EV, EV/EBIT, ROCE, ROIC, net debt, interest cover and the current ratio**: the engine refuses them.
  The cash is premiums not yet paid out as claims, and the investments are not spare money.
- **The EBIT margin and the gross margin**: the measure of the business is the underwriting margin.
- **Figures published under IFRS 4**, for 2021 and before and in the reports of those years: the table «Norma antigua»
  holds them and no line joins them to the later ones. A balance at 1 January 2022 is not the close of 2021.

## Measures to record

`printed-measures.md` says the options of each. The company stays pending, with no figure at all, until the engine has
its total liabilities, `insurance_liabilities` and `paa_liabilities`. Every other needed one that is left out is a gap
on the first page. Record every needed measure for each year from 2022, and at the very least for the two latest.

One needed measure is asked even where a tag gives its line: `reinsurance_result`, when the account prints the result
of the insurance service before reinsurance. No identity proves its sign there, and the record from the page is the
proof.

| | |
|---|---|
| Needed if no standard tag gives the whole line | `insurance_service_expenses`, `insurance_service_result`, `reinsurance_result`, `insurance_liabilities` |
| Needed | `reinsurance_assets`, `insurance_assets`, `reinsurance_liabilities`, `paa_liabilities` (latest year), `non_attributable_expenses`, `insurance_finance_result`, `combined_ratio`, `reinsurance_expense`, `past_claims_estimate`, `risk_adjustment_confidence`, `invested_assets`, `investment_result`, `hybrid_capital`, `hybrid_coupon`, `shares_outstanding`, `solvency_ratio`, `own_funds`, `solvency_requirement`, `solvency_ratio_unadjusted` |
| Needed only if the ratio divides by a figure outside the accounts | `combined_ratio_base` |
| If printed | `loss_ratio`, `expense_ratio`, `gross_written_premiums`, `risk_adjustment_service_change`, `dividends_paid`, `share_repurchases`, `scr_deferred_tax_adjustment`, `valuation_adjustments` |

`invested_assets`, `shares_outstanding` and `risk_adjustment_confidence` are wanted at the close and at the opening of
the latest year. When a line does not exist, record it with `--absent` and the passage that shows it, one year at a
time: a year left out is a gap, never a zero.

## Where each figure is

- **Income statement**: insurance revenue, the expenses of the insurance service, the reinsurance lines and the
  result of the insurance service. Some companies print that result before reinsurance and others after it; record it
  as printed, and the engine proves which from the other three lines. If it answers `underwriting_result_unproved`,
  one of them was read wrong or a line is missing.
- **Balance sheet**: the assets and liabilities of insurance and of reinsurance contracts, and the investments, line by
  line. Receivables are not investments, nor are those that back unit-linked contracts.
- **Notes**: the split of the liabilities by measurement model (`paa_liabilities`), the movement of the liability for
  incurred claims (the change of past claims), the movement of the risk adjustment, its confidence level, the finance
  result of the insurance contracts, the treasury shares.
- **Management report**: the combined ratio with its two parts, the written premiums, the definition of each.
- **Solvency and financial condition report (SFCR)**, a separate PDF of the company's website, fetched with
  `valor pdf-fetch` and recorded from it: eligible own funds, the capital requirement, the ratio, what transitional
  and adjustment measures add, what deferred taxes take off the requirement, and the dividends already deducted.

## The half-year

`valor pdf-import` answers `financial_company_not_by_pdf` for any report of an insurer, a half-year too: do not
import it, and no table of the latest period will come. Read the interim report, store it with `valor snapshot` and
quote from it what changed.

## Traps

- The standard tag of the liabilities of insurance contracts is at some companies the whole liability and at others a
  small line of amounts to pay. The same happens with the reinsurance assets, which may be tagged in part. Compare
  every tagged total with the balance sheet and record the printed one when they differ.
- The row «Variazioni della passività per sinistri accaduti» of the Italian layout is not proved to be the service of
  past years: do not record it as `past_claims_estimate`. Without another table that says it, the figure is a gap.
- When the report prints several combined ratios, record the one that a formula reproduces. The line under the table
  says which formulas give the printed figure and which could not be tried.
- A table of claims development is often before reinsurance. Record `--reinsurance net` only when the sign of the
  reinsurers' column can be tied to the balance or to the result; else record it as
  `--reinsurance gross --reinsurers-part sign_unproved`.
- The 2022 report is on the old standard and the 2023 one restates 2022: take 2022 from the second.
- A solvency ratio at an interim date is not the one of the close of the year.
- Shares bought for staff plans are not a repurchase that pays the shareholder.

## How to read the combined ratio

It is what claims and expenses take of each unit of premium: under one hundred the insurance made money before what
the investments earn. It only compares with another when both take reinsurance out in the same way, both discount or
neither does, both use the same accounting standard, divide by the same base and leave the same expenses out. Set it
beside the engine's «Margen técnico», which is made the same way for every company, and beside the margin after the
expenses left out of the service. One year says little: look at the worst comparable one, and ask what weather and
large claims each year had and what reinsurance took of them.

## How to read the reserves

The claims not yet paid are an estimate. A result that comes from lowering the estimate of old claims does not repeat
by itself; a company that lowers it every year may be prudent when it sets it, or may be releasing what it needs
later. A lower confidence level of the risk adjustment releases profit with no claim having changed. Say what the
report gives of both and what it does not. A discounted liability makes the ratio better while rates are high.

## How to read solvency

The ratio is eligible own funds over the capital the rule asks for. Say its perimeter (group or one company), its model
(standard, with own parameters, partial or internal) and its date. Read it again without transitional measures and
adjustments, and without what deferred taxes take off the requirement. Own funds are not the accounting equity: never
compare one with the other, and never a solo ratio with the equity of the group. What can be paid is limited also by
what the subsidiaries may send to the parent. The sensitivities two companies publish are not made the same way: they
say what moves each one, not which is safer.

## What never to say

`valor check-note` reads the prose for three things. It does not read the tables, the quotations or the passages.

- **A ratio without saying what it is**, the first time a section names it: the finding
  `insurer_ratio_unqualified`. For the combined ratio say, in the same paragraph, how it treats «reaseguro» and
  whether it is discounted («con descuento», «sin descontar»). For the solvency ratio say «grupo» or
  «individual», and «estándar» or «interno» for its model.
- **A growth across the change of standard**: the finding `insurer_growth_across_break`. No growth of premiums,
  claims, provisions, float, profit or equity is measured from 2021 or before to 2022 or later. Dividends, shares
  and written premiums may be.
- **A measure that does not apply**: the finding `insurer_measure_ruled_out`. Never write «flujo de caja libre»,
  «caja libre», FCF, EV or ROCE, except in a sentence that says why it does not apply («no … porque …»).

The check does not judge whether the words are true: that is yours. Never say that an insurer is safe because its
solvency ratio is high, nor that it has no debt because the engine shows none.

## By school

What each of the four ways of looking asks of an insurer, when the note reaches its part.

- **Graham.** Size is the insurance revenue; profit and dividends without a gap, PER and price to book are asked as
  of any company. The criterion of financial strength answers «no aplicable» with its reason, which is not a fail.
  Growth over ten years is unknown: the change of standard in 2022 cuts it.
- **Lynch.** Say what type of company it is and set its growth against its price. Ask whether the growth was bought
  by cutting prices: written premiums beside the loss ratio. A PEG only where every year it uses is on the new
  standard.
- **Dorsey.** A cost advantage shows in the expense ratio; then habit and distribution. Claim no switching cost in
  motor cover without a proof.
- **Buffett, Munger and Fisher.** What the float costs, whether the company keeps its discipline when prices fall,
  and whether its reserves are honest. An underwriting loss is the price paid for the float.

## Comparisons that are not valid

- Two combined ratios with different reinsurance, discount, standard, base or excluded expenses.
- A company under the premium allocation approach with one that measures most contracts by the general model.
- Solvency ratios of different perimeters, models or dates.
- Growth that crosses 2021 and 2022 in any line that the new standard changes.
- The price of an insurer with the price of a company outside insurance by PER alone: look at price to book beside
  the return on equity.
