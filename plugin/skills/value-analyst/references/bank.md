# A company that lives from lending

A bank borrows money (mostly deposits) and lends it at a higher rate. It is not read like other companies: debt is its
raw material, and cash is not spare money. You are judging four things:

- Does the return come from the business, or from leverage and a good moment for rates?
- What will the loans cost when the cycle turns?
- Does the money that funds them stay?
- What reaches the shareholder?

Words used below:

- **Net interest income** («margen de intereses»): interest charged less interest paid.
- **Gross income** («margen bruto»): all the income, after the interest paid.
- **Cost of risk**: the loan losses of the year over the loans.
- **Bad loans** («dudosos», «morosidad», stage 3): loans that are not expected to be paid as agreed.
- **CET1**: the best capital of the bank, over its risk-weighted assets. The supervisor sets a minimum.
- **AT1**: perpetual instruments that rank before the shares. Their coupon is paid before any dividend.
- **ROTE**: the profit left for the shares over tangible equity (no goodwill, no intangibles, no AT1).

## Step 2: naming it

A lender is answered with `valor fetch <LEI> --years 12 --ticker <exchange ticker> --kind bank --kind-reason "<pasaje y página>"`, the reason in Spanish.
It is stored as a candidate. Recording and document commands work. `valor metrics` and every other figure command stop
with `bank_check_pending`, which names what is missing. Four things must be there, and none is ever taken as zero:

- `customer_loans`, always from the page, net and without bonds, for the two closings of the last two years;
- `net_interest_income` and `gross_income` of the two latest years (tagged, or recorded when the tag is missing);
- `insurance_liabilities` of the latest year: tagged, recorded, or recorded as none with a page that shows it
  (`valor printed-measure ... --absent`).

With the four, `valor metrics` applies the limits by itself. It answers `kind_not_ready` when loans are under 40 % of
assets, when net interest is under half of gross income, or when insurance is above 3 % of assets. It answers
`bank_with_insurer` when insurance is above 15 %. In both cases stop and tell Josemi: no option lifts them. Do not
write that it is a bank this version analyses until `valor metrics` answers with figures.

## The documents

- Use the accounts of the **group**, never those of the parent company alone. The statement itself says «consolidated».
- A group figure printed inside the parent's document takes `--group-quote` and `--group-page`, with the passage that
  says it is the group's. Store such a document with `valor pdf-fetch <url> --accounts parent`. Without the passage
  `valor printed-measure` refuses the record (`printed_measure_no_group_passage`). One made before is no figure:
  `record_of_parent_document`.
- When the company's site refuses the PDF (403 or 429), do not try another way.
- If the register of the CNMV gives the tagged page of the report, never print the whole of it (on a real bank it
  takes 9 minutes and 2.75 GB). First look for the blocks, which takes seconds and makes no PDF:
  `valor register-print <address> --find "préstamos a la clientela"`. Then print only the blocks you need:
  `valor register-print <address> --close 2025-12-31 --lei <LEI> --name "<razón social>" --tax-id <NIF> --blocks 12,144-146`.
  Give `--lei` always: the filing carries it, and the first pages of a report may be images with no name (`--file` takes
  a page already saved). Add `--accounts parent` for a parent's report. One PDF page is one block of the page: cite the
  block number as the page. `register_wrong_company` or `register_wrong_close` means it is not the report you asked
  for: check the address.
- The Pillar 3 report is a second PDF, the bank's report of capital and risk. It fills what the annual report does not
  print. Its tables have fixed names: KM1 (capital, LCR, NSFR), CR1 (bad exposures), LIQ1 (stable retail deposits, only
  an approximation of the insured ones), IRRBB1 (what rate shocks do), CC1 (capital deductions).
- The annual report comes first. On the same basis, the document published last wins, and the note quotes both. An
  earlier year is taken from that year's report. Say the publication date.
- Most banks publish the Pillar 3 again with corrections. A copy you know was replaced is marked with
  `valor pdf-mark <pdf> replaced`. A document that holds the parent's accounts takes `valor pdf-mark <pdf> parent`. The
  answer lists in `to_record_again` the records to make again.

## Recording

Every record carries `--url`, the address the PDF came from, and `--published`, the date of the report, and so does
`valor share-count`. If the PDF gives no date of publication, give `--url` without `--published`, never a guessed
date. Without the address the text of the PDF is not kept, and `valor check-note` later refuses the note's
quotation of it (`citation_text_missing`).

`valor printed-measure` takes a quotation of three words, but citing it in the note asks five: when the line is shorter,
give a second `--quote`, a sentence of prose of five words or more. A row that is only figures is not a quotation:
quote the whole row above it too, with its words.

In a table of movements, take the balance at the close of the fiscal year. A row «saldo de apertura» is the balance at
the start of its year: it is the close of the year before, never the figure of its own year or of a later one.

One record is one figure of one fiscal year, read on one page. Type the figure without marks of thousands, and say the
scale. A percentage is typed in per cent (1.94, never 0.0194). What is not printed is not estimated: it goes in «Lo que
no sé».

Every figure `valor printed-measure` records for a bank takes `--perimeter group`. Some ask for more:

- `cet1_capital`, `risk_weighted_assets` and `cet1_ratio_printed`: `--rules transitional|full` and `--as-of`, the date
  of the fiscal close. A later quarter is refused.
- `nsfr`: `--as-of`, the same date.
- `lcr`: `--average closing|twelve_months`. The closing date and the average of twelve months are two measures.
- `bad_loans`, `bad_loan_base` and `bad_loan_ratio`: `--base loans|loans_and_guarantees|all_exposures`. The three carry
  the same base. `credit_provisions` and `coverage_printed` ask for `--base` too.
- `operating_costs`, `regulatory_charges`, `rote_printed`, `efficiency_printed`, `bad_loans`, `bad_loan_base`,
  `bad_loan_ratio`, `credit_provisions`, `coverage_printed` and `insured_deposits`: `--definition` with
  `--definition-page`, the passage where the bank says what it counts.

The shape of each kind of record, with invented figures:

    valor printed-measure ACME --measure customer_loans --fiscal-year 2025 --value 61500 --scale millions \
      --perimeter group --pdf <path> --page 12 --quote "Loans and advances to customers 2025 61500" \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 \
      --reason "net of provisions, without debt securities"

    valor printed-measure ACME --measure bad_loan_ratio --fiscal-year 2025 --value 2.40 \
      --base loans_and_guarantees --perimeter group --pdf <path> --page 90 --quote "Non performing loans ratio 2025 2.40%" \
      --definition "Stage 3 loans and guarantees over all loans and guarantees" --definition-page 91 \
      \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "the ratio the bank prints"

    valor printed-measure ACME --measure cet1_capital --fiscal-year 2025 --value 4100 --scale millions \
      --rules transitional --as-of 2025-12-31 --perimeter group --pdf <path> --page 120 \
      --quote "Common Equity Tier 1 capital 2025 4100" \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "note of capital"

    valor printed-measure ACME --measure lcr --fiscal-year 2025 --value 165 --average twelve_months \
      --perimeter group --pdf <path> --page 130 --quote "Liquidity coverage ratio 2025 165%" \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "KM1"

    valor printed-measure ACME --measure hybrid_coupon --fiscal-year 2025 --value 35 --scale millions \
      --effect raises --perimeter group --pdf <path> --page 60 \
      --quote "Coupon of perpetual instruments charged to reserves 2025 35" \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "statement of equity"

    valor printed-measure ACME --measure hybrid_capital --fiscal-year 2025 --absent --perimeter group \
      --pdf <path> --page 61 --quote "All perpetual instruments of 2025 are booked as liabilities" \
      \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "none inside equity"

    valor printed-measure ACME --measure regulatory_charges --fiscal-year 2025 --part "120@93:millions/in_income" \
      --part "45@94:millions/in_tax" --unquantified in_costs@95 --perimeter group --pdf <path> \
      --quote "Deposit guarantee fund 2025 120" --quote "Levy on banks 2025 45" \
      --quote "Other expenses of 2025 include the deposit tax" \
      --definition "Contributions to funds and the taxes of banking" --definition-page 96 \
      --url https://www.example.com/accounts-2025.pdf --published 2026-02-27 --reason "notes"

Record two years, in this order. It is done when `valor metrics <TICKER>` shows no gap in the latest year that a record
could close.

1. **Check and result:** `customer_loans`, `net_interest_income`, `gross_income` and `loan_impairment` (these three only
   if the tag is missing or wrong), `operating_costs` (see below),
   `regulatory_charges`, `rote_printed`, `efficiency_printed`, `insurance_liabilities` (only if no tag).
2. **Credit:** `bad_loans`, `bad_loan_base`, `bad_loan_ratio`; then `credit_provisions`, `coverage_printed`,
   `refinanced_loans`, `foreclosed_net`.
3. **Capital and funding:** `cet1_capital`, `risk_weighted_assets`, `cet1_ratio_printed`, `cet1_requirement`, `lcr`,
   `bonds_book`, `bonds_fair_value`, `shares_outstanding`, `hybrid_capital`, `hybrid_coupon`, `dividends_paid`; then
   `share_repurchases`, `bond_hedges`, `nsfr`, `insured_deposits`.

- `customer_loans`: its `valor printed-measure` always takes `--definition` with `--definition-page`: the passage that says what the line holds.
  The question is whether it holds debt securities. Where the report has no such passage, record it without one and
  say what you looked at to `valor fetch`, with `--checked` and `--lift`: the report prints it as looked at by hand.
- A definition speaks of the measure it is given for: the sentence of the bad-loan ratio defines no coverage and no
  provisions.
- `cet1_requirement` is the one that applies at the close of the fiscal year, not one of the year before.

`operating_costs` is often not in the tags: then record it by hand. It is after the expenses recovered from customers.

`customer_loans`, `hybrid_capital` and `shares_outstanding` also take the closing before the two years. It is read
from the report of the year before. The cost of risk of the earlier year needs a mean of two balances. Graham's PER is a
mean of three years of earnings per share. So `hybrid_coupon` takes the same three closings as `hybrid_capital`. With two,
Graham's PER is always «Desconocido»; price to tangible book is
«pasa» when it is 1,5 or less on its own and «Desconocido» above that, where its product with the PER is needed. The third year also
counts as «sin cifra» in dividends.

`hybrid_coupon` is the coupon charged to equity in the year, of every issue, also when the principal is a liability. Its
`valor printed-measure` takes `--effect raises`; with none, `--absent`. `hybrid_capital` is `--absent` when every
instrument is a liability.
`shares_outstanding` in parts takes one part with no place and at least one `/treasury`. `share_repurchases` counts what
was paid under a programme to reduce capital or return cash. Shares bought to pay the staff stay out.

`regulatory_charges` is every payment to deposit-guarantee and resolution funds, and every tax on deposits or on the
bank's margins, income or balance sheet, wherever it was booked. Give one `--part "<amount>@<page>/<place>"` each. The
place is `in_income`, `in_costs`, `separate`, `in_tax`, `in_equity` or `unknown`. A place that holds part of it and
prints no amount goes in `--unquantified in_income@<page>`. Use `unknown` only after looking for the line in the
accounts. A charge is typed without a sign. The ordinary corporate tax does not count.
The payment for the deferred tax assets that the State guarantees counts, as the deposit guarantee fund does. Look for
«prestación patrimonial», also «prestación patrimonial por la conversión de activos por impuesto diferido».

Two figures can have the other sign:

- A refund of a fee or a levy is a part with a minus, which is subtracted: `--part=-120@93:millions/in_income`. A year
  that ends in a net refund takes `--negative`. A refund with no amount is told in `--reason` and in the note.
- `loan_impairment` is the charge of the year, and a net release takes `--negative`. An income statement often prints
  charges in brackets: then type `--value=+312`, which says it is a charge.

With a place unquantified, the sum of levies is a floor. `{{valor:printed.regulatory_charges:2025}}` writes «al menos»
itself: do not type it before the reference.

The price to tangible book and the PER also need the count of shares of `valor share-count` (`references/esef.md`):
`shares_outstanding` does not do this.
Take the latest the bank prints, no older than six months before the price: with an older one there is no figure.
## Before the tables

Record what «Recording» lists, two years, in the three groups it gives. It is done when `valor metrics <TICKER>` shows
no gap in the latest year that a record could close.

## Where each figure is

**Loans are net and without bonds.** A line of the balance, tagged or printed, may hold debt securities: read the loans
alone on the page.

Section names change from bank to bank. Look here first:

- Loans, deposits, total assets: the balance sheet and the note of loans. Take loans net, at amortised cost, and take
  out the bonds that some banks hold inside that line.
- Net interest income, gross income, costs, loan losses: the income statement.
- Levies: the notes of «other operating expenses», of administrative expenses and of tax.
- Bad loans, their base, provisions, refinanced and foreclosed: the note of credit risk, and table CR1.
- Capital, risk-weighted assets, requirement: the note of capital, or KM1. The requirement is Pillar 1, the Pillar 2
  requirement and the buffers. The supervisor's guidance is not in it.
- LCR and NSFR: the note of liquidity risk, or KM1.
- Bonds at amortised cost and their fair value: the note of that portfolio and the note of fair values. Their hedges:
  the note of hedge accounting.
- AT1 and coupon: the statement of changes in equity and the note of capital instruments.
- Shares and treasury shares: the note of share capital. Dividends paid: the cash flow statement or that of equity.

## A later half-year

It is not part of the series. Import it as `references/pdf.md` says, without `--kind`. If it cannot be imported, say so
in «Lo que no sé», and store the report with `valor snapshot <url> --run "<run file>" --tier B` to quote the change of
net interest income with its passage.

## What to look at in the report

Read `summary_figures` first, then the table `metrics_bank` («El banco, año a año») and `printed_measures`, the
records with their pages. Write a figure of the table as `{{valor:metric.bank_rote:2025}}`. The same shape gives
`{{valor:metric.bank_efficiency:2025}}`, `{{valor:metric.bank_efficiency_without_charges:2025}}`,
`{{valor:metric.bank_bad_loan_ratio:2025}}`, `{{valor:metric.bank_cet1_ratio:2025}}` and
`{{valor:metric.bank_lcr:2025}}`.

The bank's own definition of a ratio goes beside its printed figure (`{{valor:printed.rote_printed:2025}}`,
`{{valor:printed.efficiency_printed:2025}}`). Beside a figure of ours (`{{valor:metric.bank_rote:2025}}`,
`{{valor:metric.bank_efficiency:2025}}`), say whether it agrees with ours. Ours of ROTE is the one under «Words used below»; ours of efficiency is operating
costs over gross income, as recorded.

Read in this order:

1. ROTE, and its two parts: return on assets times assets over tangible equity. A high ROTE may only mean little equity.
2. Net interest income over average assets, and how it moved with rates.
3. Efficiency with and without the levies. Then cost of risk, with the worst year of the series.
4. Bad loans and coverage, with their base. Then bad loans less all provisions, plus the foreclosed assets, over tangible equity.
5. CET1 and its margin over the requirement, with the rules and the date.
6. LCR, loans over deposits, and the latent loss on bonds over CET1.
7. Tangible book per share plus dividends, and what was paid over the profit.
8. Price over tangible book (`{{valor:market.price_book}}`), always beside the ROTE, and PER.

The report prints a fixed sentence only when its condition is true. When one is there, the prose does not contradict it:

- «El banco publica un ROTE del…»: quote the bank's definition.
- «Sin tasas ni aportaciones a fondos, la eficiencia pasa…»: the levies moved the ratio. Name no cause without a passage.
- «…se cargaron directamente al patrimonio»: a cost that never went through profit.
- «El ROTE incluye el resultado del negocio en venta…»: the loans and deposits of the table leave that business out.
- «El valor en libros de los bonos ya recoge…»: a smaller latent loss does not by itself show a recovery.
- «La serie no incluye una crisis de crédito…»: the cost of risk seen is not that of a full cycle.
- «El CET1 aplica reglas transitorias»: it is higher than it will be under the full rules.
- «El LCR es del día de cierre…»: do not set it beside an average of twelve months.
- «El valor contable tangible por acción y el PER usan…»: the shares of the year end.

A gap says why. A row that says «no aplicable» is a rule (`bank_rule`), not missing data. In `valor metrics`, each gap
has a reason. Do this:

- `customer_loans_not_answered`, `hybrid_capital_not_answered`, `hybrid_coupon_not_answered`,
  `shares_outstanding_not_answered`, `dividends_paid_not_answered`, or one that starts `measure_not_recorded`: record it,
  or record that there is none.
- `bank_tag_conflict` or `bank_tag_sign`: the filing's tag is not used. Record the figure from the page.
- `bad_loans_disagree`, `cet1_disagrees` or `coverage_disagrees`: the printed ratio is not the division of the printed
  amounts. Read the pages again: wrong year, base, rules or scale.
- `bad_loan_bases_differ`, `coverage_bases_differ`, `coverage_base_missing` or `cet1_bases_differ`: record them on one
  basis, and say it.
- `bank_business_for_sale`: a business is for sale, and no income is set over an average balance. Say so.
- `charge_place_unknown`: there is no efficiency without levies. Say which charge has no place.
- `record_without_qualifier`: the record does not say its perimeter. Remove it and record it again with it.
- `ltm_coupon_unknown`: there is no PER on the last twelve months. Use that of the fiscal year.

And these marks on a figure that is there:

- `bank_charges_at_least` («al menos») and `bank_charges_at_most` («como mucho»): a charge is not in the sum. Keep those
  words in the note.
- `bank_ratio_unchecked`: the bank's ratio, not checked against its amounts. `bank_coverage_computed`: the coverage is
  ours, not the bank's.
- `bank_base_changed` or `bank_rules_changed`: do not compare that year with the one before.

In the answer of `valor printed-measure`, `dividends_paid_differ_from_tag` under `checks` means the page and the tagged accounts
differ: keep the page and say both.

## Twelve lessons

1. A levy can be booked inside income, inside costs, apart, in the tax or in equity, and it moves between years.
2. The printed ROTE is not one measure: quote the bank's definition.
3. An AT1 can be a liability with its coupon charged to reserves, or equity. Principal and coupon are two questions.
4. The tagged EPS may not take off the coupon. Never use it.
5. «Equity attributable to owners» can be another thing: the engine takes equity less minorities.
6. The tag of operating expense can hold the loan losses.
7. One date can have three bad-loan ratios: the base is part of the figure.
8. An LCR at closing and a twelve-month average are two measures.
9. A sale breaks every average from the day it is agreed.
10. A levy can go straight to equity and never pass through profit.
11. «Loans to customers» can be mostly bonds: read the loans on the page.
12. The tagged dividend can hold the coupon or what the minorities got, and a «buyback» can be for the staff's pay.

## What never to say

- That a gap is zero, or that a figure ruled out for a bank is unknown.
- Free cash flow, EV, net debt, net cash, EBIT, EBITDA, ROCE, ROIC or current ratio of a bank. Deposits are not debt to
  take off, and the cash belongs to depositors.
- That it is cheap or expensive, a fair multiple, a price target or a verdict.
- That the capital «sobra», or a headroom without its rules and date.
- That deposits are stable or insured without the figure or the passage that shows it.
- That the cost of risk is normal, or that the bank stands a crisis, when the series has none.
- A cause for a change in efficiency, margin or bad loans with no passage that gives it.
- That a test of Graham is failed when it says «No aplicable».

## What not to compare

Two banks' printed ROTE, efficiency, bad-loan ratio or LCR when their definitions or bases differ. Capital under
transitional rules with capital under full ones. Risk-weighted assets or CET1 across 2024 and 2025: the rules changed
(CRR3). Totals across a merger or a sale: record it, `--name` being the other company or business as the quotation names it:

    valor basis-reading <company> perimeter --first-year <FY> --name "<other>" --document <id> --section "<section>" --quote "<text>" --reason "<text>"

## Said in the prose with a passage, not measured

Rate sensitivity, MREL, leverage ratio, stages 1 and 2, sectors and countries, wholesale maturities, legal cases. The
series of a European bank starts around 2020: it shows no credit cycle, and the note says so.

## What the interrogation will ask

Who gets the coupon, and is every issue in it. Does each definition match its figure. What would the profit be with the
worst cost of risk seen and with rates 100 points lower, by the bank's own table. Where are the levies, and did any
move. How much of the bonds is hedged. What part of the deposits is insured, and what the ten largest depositors hold.
How many loans were refinanced. Is the CET1 transitional. Was the Pillar 3 published again. How large is the adjustment
for high inflation. What does the parent receive from its subsidiaries.

## The five lenses

- **Graham:** the record of profit and dividends, growth of the recomputed EPS, PER, price to tangible book. Size by
  sales, the current ratio and long-term debt do not apply. Never «no cumple», and no other threshold is invented.
- **Lynch:** what kind of company it is, and whether loans grow ahead of the market.
- **Dorsey:** the cost of deposits against the central bank's rate, switching costs, low costs. Size alone is no moat.
- **Buffett, Munger, Fisher:** return on assets before leverage, who lends and how they are paid, candour on bad loans.
  No fair multiple is given.

## The note

Take the pieces of `templates/note-bank.md`. Delete the markers of the tables `fcf_bridge` and `compare`, and give
`valor report-tables` no `--peers`, `--fcf-window` or `--lynch`, and run no `valor compare`: a bank is not compared yet.
Name three to five banks and why, and write section 8 from quoted passages of their reports.

`valor check-note` refuses, for a bank:

- an efficiency, bad-loan ratio, CET1 or LCR, or a ROTE the bank prints, with no passage of its definition or basis in
  the same paragraph (`figure_without_basis`). Quote the passage that figure was recorded from, of the latest year the
  paragraph says, with its `[cita: …]` or `[dato: …]`. Our efficiency with the levies takes the passage
  of `regulatory_charges`: the ratio the bank prints may leave them out, and its definition is not the basis of ours;
- the price to tangible book with no ROTE (`price_without_rote`), in the same section, under the same `##` heading;
- two years of one figure across a break (`break_crossed`);
- one figure on two bases (`basis_mixed`): our CET1 beside the bank's, two bad-loan bases, the parent beside the group;
- a quarter or the year to date beside a year (`period_mixed`). If you must set them together, say in that paragraph
  that they are not comparable;
- a figure ruled out for a bank (`metric_ruled_out`).

It does not check our ROTE: nothing is recorded for it. Quote the basis of ours yourself.

The two judgements of a bank are
`[juicio: banca.provisiones=<prudentes|justas|insuficientes|no_lo_se>; fuentes: <ids>]` and
`[juicio: banca.depositos=<estables|mixtos|volatiles|no_lo_se>; fuentes: <ids>]`.
