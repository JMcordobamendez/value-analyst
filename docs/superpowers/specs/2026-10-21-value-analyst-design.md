# value-analyst — design (phase 1: engine + Claude Code skill)

**Date:** 2026-10-21
**Status:** revised after two blind three-witness reviews (Sonnet, Opus,
Fable) of `fd04ec3` and `ca6d3db`; pending Josemi's review of this written
spec.

## Purpose

Josemi makes real decisions with his own money about listed companies he is
considering buying or already owns. He wants an agent to analyse a company
with value-investing criteria, quantitatively and qualitatively, with rigor
above everything else:

- every figure verified against the company's official filings;
- "I don't know" rather than an invented or estimated-in-silence number;
- the qualitative parts (moats, management, competition) justified with
  evidence and clearly marked as judgement.

The report gives **no price target and no buy/sell verdict**. It is the
analysis; the conclusion is Josemi's. (His first brief asked for "un
veredicto con margen de seguridad"; during design, on 2026-10-21, he
replaced it with "no quiero que de precio, quiero que haga análisis
cuantitativo y cualitativo". A margin-of-safety section is therefore out of
phase 1, by his decision.)

Both Claude Code and Hermes (his DeepSeek-based assistant on the Raspberry Pi)
will eventually run analyses with the same rigor. Hermes cannot execute code,
so rigor cannot depend on the model doing arithmetic. The rule is:

> **No number is calculated or estimated by a model, and none transcribed
> by a model enters without passing the engine's checks.** Figures come from
> official XBRL through deterministic code, or are read from a PDF by Claude
> and enter only after the engine's checks. Every table in the
> report is rendered by the engine, and every other number in the report is
> verified by the engine before the report is final.

That code is the engine `valor`; the method lives in a skill on top of it.

## Phases

| # | Sub-project | Spec |
|---|---|---|
| 1 | Engine (SEC, ESEF, PDF import, metrics, report tables, note check, MCP server) + Claude Code skill | **this one** |
| 2 | Deploy the MCP server on the Pi + Hermes skill | own spec |
| 3 | Financial companies (banks, insurers, REITs) with their own chart | own spec |
| 4 | Other markets (Japan, Korea, …) | own spec, if ever |

## Scope and non-goals (phase 1)

**In scope:** non-financial listed companies filing with the SEC (10-K,
20-F), filing ESEF/UKSEF in the EU/EEA/UK, and Swiss companies (see below).

**Out of scope:**

- **Financial companies** — banks, insurers, asset managers, REITs/SOCIMIs.
  EBIT, net debt, EV and the current ratio are meaningless for them. `find`
  and `fetch` detect them by sector code (SEC SIC in `submissions`; NACE /
  GICS-like classification for the rest, source fixed in the plan) and stop
  with a plain message before producing any figure. Phase 3.
- No intrinsic value, price target, margin-of-safety price or verdict.
  Current-price ratios (PER, EV/EBIT, FCF/EV) are figures, not a valuation.
- No portfolio, tax or position-sizing logic.
- No paid data provider as a source.
- Markets other than the US, EU/EEA/UK and Switzerland.
- The engine never calls a language model.

**Switzerland.** It does not use ESEF. Swiss companies that file a 20-F
with the SEC (Novartis, Logitech…) come through the SEC like any other.
The rest (Nestlé, Roche, Lindt…) are **PDF-only for all 10 years**: they
cannot have check 3 (no ESEF overlap), so their figures carry the weaker
status `pdf_checked_partial` and the report says so in the Ficha.

## Investment method

A layered mix, each author with a defined job:

1. **Peter Lynch — classification.** Slow grower, stalwart, fast grower,
   cyclical, turnaround or asset play, justified from the data (revenue and
   EPS growth, their volatility, asset base). The category is a judgement:
   it decides what the analysis stresses and may choose the FCF
   normalisation window, which is then recorded as judgement (below).
2. **Benjamin Graham — the floor.** Balance-sheet strength and his criteria
   for the defensive investor, each pass / fail / unknown.
3. **Pat Dorsey — moats.** The five sources (intangibles, switching costs,
   network effect, cost advantage, efficient scale), each with quantitative
   and qualitative evidence, ending in none / narrow / wide plus confidence
   and threats.
4. **Buffett, Munger, Philip Fisher — quality.** Management and capital
   allocation (with data: acquisitions, buybacks, dividends, dilution,
   stock-based compensation) and Fisher's 15 points. A Fisher point with no
   cited passage defaults to "no lo sé".
5. **Competition.** 3–5 competitors, chosen with a stated reason, run through
   the same engine for a figure-against-figure comparison.

**The rule across all of it:** a figure from the filings is *data with a
source*; anything else (moat, management, Fisher points, choice of
competitors, Lynch category, mapping overrides) is *judgement* and is
labelled as such, with the evidence behind it.

## Architecture

```
official sources ──► engine "valor" (Python) ──► CLI ──► skill (Claude Code) ──► vault note
 SEC · ESEF · PDF      normalise, check, store,   MCP ──► skill (Hermes, phase 2)
 + quote · FX · GLEIF  metrics, tables, note check
```

### Sources

All adapters cache raw responses on disk with their fetch date; a cached
filing index older than 7 days is refreshed before use, so a new filing is
not missed. Fetch dates are printed in the Ficha.

1. **SEC.** `data.sec.gov` `submissions` (SIC, filings list) and
   `companyfacts`, plus each 10-K/20-F's XBRL instance.
   - `companyfacts` only carries standard taxonomies (`us-gaap`,
     `ifrs-full`, `dei`, `srt`), without company extensions. To see lines a
     company tagged with an extension, the adapter reads the filing's XBRL
     instance (or its financial-report index); otherwise an extension line
     would look merely absent.
   - The `fy`/`fp` fields describe the *filing*, not the fact. A fact's
     fiscal year is derived from its period end, and flows must have a
     duration of about one year (350–380 days) for the annual series;
     multi-year durations are discarded, and interim durations feed only
     the latest-period analysis (below).
   - The adapter also stores each filing's primary document (10-K/20-F
     HTML) and its normalised text, so qualitative citations can be
     checked (see Note check).
   - Requires a descriptive `User-Agent` with a contact, from local
     configuration, never from the repo. Rate limit 10 requests/s.
2. **ESEF / UKSEF.** The filings.xbrl.org API, reports in xBRL-JSON.
   - Mandatory from financial years starting 1 January 2020, with a
     national option to defer to 2021. As of October 2026 that gives 5–6
     years; the exact count per test company is checked in the plan.
   - filings.xbrl.org is best-effort and not complete. A filing missing
     there is `source_unavailable:not_indexed`, not "company not covered";
     the skill then goes to the national officially appointed mechanism
     (e.g. CNMV) for the report, explicitly.
   - ESEF notes are only block-tagged, so lines that live only in notes are
     not numerically available even in ESEF years; the plan lists which.
   - Only the consolidated report is used; where an issuer also files a
     parent-only ESEF report, it is ignored (the filing's entity and
     report type say which).
   - The report package's XHTML is stored with its normalised text, for
     citation checks.
   - ESEF requires each extension to be anchored to a wider/narrower IFRS
     concept. The anchor is shown as evidence when proposing an override;
     it is never applied automatically.
3. **Entity resolution.** SEC `company_tickers.json` (ticker → CIK) and the
   GLEIF API (name/LEI ↔ ISIN). Tickers are accepted only for SEC
   registrants; otherwise name or ISIN. Ambiguity is shown to Josemi, never
   resolved by the model.
4. **Market quote.** Last close with date, currency (including GBX pence),
   exchange, ISIN and instrument (ordinary share, ADR with its ratio, share
   class). **Two independent free sources must agree** within 1 %;
   otherwise the quote is `null` and Josemi may pass a price and date by
   hand, which is then marked as his input. Raw (unadjusted) close.
   Which sources: decided by a spike in the plan.
5. **FX.** ECB reference rates: annual average for flows, closing rate for
   balances, current rate for the quote. A currency the ECB does not
   publish is "not convertible".

**Precedence when a company is in two sources** (e.g. SAP, Unilever, Shell
in both SEC 20-F and ESEF): the primary source is the one of the primary
listing, configurable per company; the other is a cross-check, and a
disagreement beyond rounding gives status `conflict` with both values.

### Normaliser

Maps each filing onto a **common chart of accounts** (below) through a
versioned mapping table with, for each chart line, an ordered list of
candidate concepts (US GAAP and IFRS, by taxonomy year).

- **Candidate order.** Each chart line's candidates are ranked; the
  highest-ranked concept the filing tags for the period is used, and the
  value records which concept it came from. Lower-ranked candidates are
  fallbacks, not rivals: when the filer tags a higher-ranked one, a
  lower-ranked one with a different value is a different measure (e.g.
  Walmart's `Revenues`, which includes membership income, against
  `RevenueFromContractWithCustomerExcludingAssessedTax`), kept in the
  store and listed in the Ficha, never a conflict and never dropped
  without trace. A candidate may carry a condition (e.g. `NetIncomeLoss`
  as net profit only when no noncontrolling-interest concept is tagged
  for the period). Only concepts of **equal rank** with different values
  for the same period → `conflict`, never a silent pick. (Revised
  2026-10-21 after the plan review: the earlier "any two mapped concepts
  → conflict" put Walmart's revenue in conflict every year.)
- **The same period in several filings** (e.g. FY2019 in the 10-Ks for 2019,
  2020 and 2021): metrics and tables use the value from the most recent
  filing that reports that period, consistent with the PDF rule. If it
  differs from the original filing beyond rounding, the year is flagged
  `restated` with both values and both documents (for XBRL the cited
  "note" is the later filing itself). Successive restatements (three or
  more values across filings) are still `restated`, with the full
  history; an amendment (10-K/A) supersedes the filing it amends. Only
  two filings of the same standing (same form and filing date level)
  disagreeing for the same period → `conflict`. (Revised 2026-10-21: the
  three-values rule wrongly dropped seven Coca-Cola 2017 lines that are
  legitimate successive restatements.)
- A concept change between years (e.g. `Revenues` →
  `RevenueFromContractWithCustomerExcludingAssessedTax`) is recorded per
  year and shown in the Ficha.
- Sign conventions are normalised per concept (outflows stored negative).
- An extension concept with no mapping is **not guessed**: it is a
  `no_mapping` gap. The skill may propose an override (with the ESEF anchor
  as evidence where there is one). **The skill applies overrides itself**
  (Josemi, 2026-10-21: most are plain renames and do not need his
  approval one by one). What keeps them honest is visibility and attack,
  not a gate: an override is keyed by (company, concept, first and last
  period it applies to), carries its justification and evidence (ESEF
  anchor, the filing's own label and definition), every figure using it
  carries the judgement mark J, the Ficha lists them all, and **every
  override is a mandatory question in the interrogation** (see there). An
  override the judge rules *no respaldada* is removed and its figures go
  back to `missing:no_mapping`. Overrides that change what a figure means
  rather than its name (revenue including excise taxes, a company's
  "adjusted" EBIT, "cash and short-term investments" taken as cash, leases
  in or out of debt) are flagged as **semantic** in the Ficha.
- **PDF row labels** map to chart lines through a separate label table
  (company, printed label, language, chart line, periods), seeded in the
  plan from the test companies and extended through the same override
  path (applied by the skill, marked J, interrogated). An unknown label
  gives
  `unverified:label_not_mapped`.

**Integrity checks on XBRL too.** The same accounting identities applied to
PDF figures (check 1 below) are run on every XBRL statement. A year that
fails keeps its values with status `official_inconsistent`, shown in the
report with its own mark, and the failing identity is listed. An identity
with a `missing` input is `not_checked` (listed in the Ficha), and a total
that was derived rather than reported never counts as passing one.

**Per-share data** is split-adjusted from the split history in the filings;
a year whose adjustment cannot be established is `unknown` for per-share
lines.

**Accounting-basis events** (IFRS 16 / ASC 842, IFRS 15, IFRS 9,
discontinued operations) are recorded per company and year; any ratio or
average that spans one is flagged in the tables.

### Store

SQLite. One row per (company, line item, period, source document) with
value, unit, currency, scale, provenance, status and flags. Rejected PDF
candidates are kept in a separate quarantine table with the failing check,
so they can be re-audited; they are never used by a metric.

### Provenance, status and flags

Every value carries:

- `source`: `sec_xbrl` | `esef_xbrl` | `pdf` | `quote` | `fx` | `manual`;
- `document`: accession number / filing id / PDF file and its URL;
- `concept` (XBRL) or `page` and printed row label (PDF);
- `period` (start/end or instant) and `fiscal_year`: the filer's own label
  for the year (`dei:DocumentFiscalYearFocus` of the filing whose period it
  is, or the year the report declares), so Inditex's year ending
  31-01-2025 is "2024" as in its own report. The period end date is always
  shown beside it; non-12-month transition periods are flagged and excluded
  from averages;
- `status`: `official` | `official_inconsistent` | `pdf_checked` |
  `pdf_checked_partial` | `pdf_single` | `conflict` | `unverified` |
  `missing` | `not_meaningful`;
- flags: `estimate`, `judgement`, `carve_out`, `interim`, `restated` (with the original value and
  the cited restatement note), `basis_break`, `not_in_latest_presentation` (mark N).

`missing`, `unverified`, `conflict` and `not_meaningful` values have
`value: null` and a `reason` (`no_mapping`, `no_filing_for_year`,
`pdf_check_failed:<which>`, `source_unavailable:<detail>`,
`ambiguous_concept:<concept>` (the mapping marks a concept as possibly the line, its sibling or
their sum, e.g. `MarketableSecurities`: a gap that names it until an override maps it),
`denominator<=0`, …). There is no code path that fills a gap with an
estimate.

### Common chart of accounts (about 60 lines)

- **Income statement:** revenue; cost of sales; gross profit; SG&A; R&D;
  depreciation of PP&E; depreciation of right-of-use assets; amortisation of
  acquired intangibles; other amortisation; other operating items; EBIT
  (operating profit, excluding share of associates; flagged when the filer
  includes them and they cannot be separated); interest expense on
  financial debt; lease interest; other finance costs; finance income;
  share of associates; pre-tax profit; income tax; discontinued operations;
  net profit; minorities; net profit attributable; basic and diluted EPS;
  weighted shares basic and diluted; dividends per share.
- **Balance sheet:** cash and equivalents; highly liquid investments
  (deposits, bills, money-market funds; current and non-current marketable
  securities kept as separate lines); trade receivables; inventories; other
  current assets; total current assets; PP&E (net, and gross where
  disclosed); right-of-use assets; goodwill; other intangibles;
  investments in associates; other non-current assets; total assets; trade
  payables; short-term financial debt; current lease liabilities; other
  current liabilities; total current liabilities; long-term financial debt;
  non-current lease liabilities; pension deficit; provisions; other
  non-current liabilities; total liabilities; temporary (mezzanine) equity,
  e.g. redeemable noncontrolling interests, which the balance-sheet
  identity includes (assets = liabilities + temporary equity + equity);
  equity attributable;
  minorities; total equity; shares issued and treasury shares at period end
  (and per class).
- **Cash flow:** cash from operations; stock-based compensation; capex
  (PP&E and intangibles); acquisitions net of cash; disposals; other
  investing; cash from investing; dividends paid; buybacks; share
  issuance; debt issued; debt repaid; lease principal paid; interest paid
  (and where it is classified); cash from financing; FX effect; net change
  in cash (= CFO + CFI + CFF, excluding FX; if the filer presents it
  including FX, the mapping says so).

The exact list is finalised in the plan from the test companies. A line the
filings do not disclose is `missing`, never derived from others unless the
derivation is an accounting identity, recorded as such.

### PDF import and the checks

Used for EU/UK years before ESEF and for Swiss companies without a 20-F.
Claude Code reads the annual report PDF inside the skill and submits
candidates. **Each candidate carries:** value as printed, printed row
label, page, column (current or comparative), year, scale (units,
thousands, millions), currency and sign convention as stated on the page.

**Finding the statements** (Josemi, 2026-10-21). The skill locates the
statements through the report's table of contents, not by scanning: the
index names where the consolidated income statement, balance sheet, cash
flow statement and notes start. Printed page numbers are mapped to PDF
page numbers by checking the printed number on the target page (reports
often have an offset from covers and front matter). **Only consolidated
(group) statements are used.** Many reports also contain the parent
company's own statements (Spanish individual accounts, a Swiss holding's
statutory accounts after the group's, German HGB single-entity
statements); those are never read as the group's.

The engine then:

0b. **Consolidated check.** The cited page's heading must carry a
   consolidated marker from a per-language list (consolidated, consolidado,
   consolidé, Konzern, consolidato, group…), and no parent-only marker
   (individual, société mère, Einzelabschluss, statutory, holding
   company…). Otherwise `pdf_check_failed:not_consolidated`.
0. **Text lookup.** Extracts the page's text layer (`pdftotext -layout`, an
   independent reading from Claude's) and requires the printed value to
   occur **on the same text row as the printed row label and in the cited
   column** (located from the column header: current or comparative year).
   A value that is on the page but in another row or column fails as
   `pdf_check_failed:text_lookup`. The row label is mapped to a chart line
   through the label table, not by Claude. A page without a text layer (a
   scan) cannot pass this check. (Whether Claude's own PDF reading shares
   the same text layer, which would make this less independent, is an open
   point for the plan.)
1. **Accounting identities** hold for the statement: assets = liabilities
   + equity; subtotals equal the sum of their lines; opening cash + net
   change + FX effect = closing cash. Tolerance: one unit of the last
   reported digit per summed line. A subtotal that only holds because a
   line was derived (not read) fails. **Lines in no identity** (EPS,
   shares, DPS, notes-only lines) need a cross-check instead: EPS ≈ profit
   attributable / weighted shares; dividends paid ≈ DPS × shares; within a
   stated tolerance. A line with neither an identity nor a cross-check
   cannot be `pdf_checked`.
2. **Comparative column.** Year *N* appears in report *N* and as the
   comparative in report *N+1*; both readings must match. A mismatch is a
   restatement **only if** the candidate cites the page of report *N+1*
   that declares the restatement or re-presentation and the whole restated
   statement balances; the restated value is used, the original kept, and
   the year flagged `restated`. Without that citation the mismatch is
   `pdf_check_failed:comparative`.
3. **ESEF overlap.** The PDF reading of the last pre-ESEF year must match
   the comparative period tagged in the first ESEF filing, line by line. A
   failure marks as `unverified` the PDF years of that company that share
   the failing layout (when the layout cannot be told apart, all of them),
   and the Ficha says that a pass only vouches for one year directly.
4. **Scale and currency continuity.** A sudden ×1000 or a currency change
   between consecutive years must be explained by the page's stated basis,
   or the year fails.

Figures passing 0–4 are `pdf_checked`; Swiss figures (no check 3) passing
0, 1, 2 and 4 are `pdf_checked_partial`. **A year with no report N+1 yet**
(the latest year of a Swiss company, or of an EU company whose next report
is not available) cannot have check 2: passing 0, 1 and 4 it is
`pdf_single`, listed in the Ficha, and is upgraded only when report N+1 is
imported and check 2 passes. Hermes (phase 2) never imports
PDFs; it uses what is already checked.

**Short histories** (spin-offs, recent listings): the report covers the
years that exist, says how many, and never pads. Years before the listing
can come from the combined (carve-out) financial statements in the
listing prospectus, through the PDF path, flagged `carve_out` and shown
with their own mark note; the first standalone report's comparative is
their check 2. Metrics needing more years than exist (10-year CAGR, the
Graham criteria on 10 or 20 years) are `missing:insufficient_history`,
never computed on fewer years without saying so.

**Expected effort:** reaching 10 years for an EU company means reading 4–6
annual reports (plus one or two more for averages, see below), and 12 for a
Swiss one. Many years may honestly end as `unverified`; the report shows
it rather than relaxing a check.

### Metric definitions

Computed per fiscal year for 10 years. Averages and growth need earlier
years, so `fetch` gets 12 fiscal years by default (`--years 12`) where they exist. A
metric with any `null` input is `null` with the missing input named. A
denominator ≤ 0 gives `not_meaningful` with the reason, never a number.
Each metric's mark is the weakest of its inputs'.

- **Financial debt** = short-term + long-term financial debt (loans and
  bonds). Lease liabilities are kept separate.
- **Highly liquid investments** = the lines classified as such in the
  mapping table (deposits, bills, money-market funds, current marketable
  securities). Non-current marketable securities are reported as a variant,
  never in the headline. Nothing unidentified is subtracted; a company that
  does not disclose them gets 0 in the EV, the line itself stays `missing`
  and the report says "tratada como 0". A broad label (e.g. "marketable
  securities" without detail) used as highly liquid gets the judgement
  flag.
- **Restricted cash and client funds** (cash and investments held for
  clients, e.g. prepaid vouchers and cards not yet spent at Pluxee or
  Edenred, payroll funds at ADP) are **not** cash or highly liquid
  investments: they are separate chart lines, never subtracted in any EV
  or net debt, and the matching liabilities (vouchers in circulation,
  client fund obligations) are not financial debt. The Ficha shows both
  amounts. A variant that nets the float (funds − obligations) is shown,
  labelled, never as the headline. Cash tied to the float but unrestricted
  is not separated by the engine: the note must say so when the company
  publishes the split.
- **Net financial debt** = financial debt − cash − highly liquid
  investments (the same netting as the EV). A negative value is shown as
  net cash.
- **Adjusted EV** = market cap + financial debt + minorities − cash −
  highly liquid investments. Variants, shown and labelled: + lease
  liabilities; + pension deficit − investments in associates.
  **Conservative EV** (Josemi, 2026-10-21) = market cap + total liabilities
  (all "pasivo exigible": financial debt, leases, trade payables,
  provisions, pensions, deferred tax, other) − client-fund obligations +
  minorities + temporary equity − cash − highly liquid investments. The client-fund
  obligations (vouchers and cards in circulation) leave the sum because
  their matching client-fund assets are not credited either (see above).
  Every other obligation counts as debt and it credits no
  operating asset other than liquid ones, so it is ≥ the adjusted EV with
  leases; shown in every report beside the headline, with its yield on
  normalised FCF before leases (lease cost is already in its liabilities).
  The balance
  sheet date is printed beside every EV-based ratio, with its lag in months
  from the quote date. *Josemi's
  formula "FCF normalizado / (EV − caja − inversiones muy líquidas)" is
  read as gross EV (market cap + debt + minorities) minus cash and liquid
  investments, so cash is not subtracted twice; the Ficha says so and lists
  which lines were subtracted.*
- **Market cap** = Σ over share classes (class price × class shares). Price
  converted to the reporting currency at the current ECB rate; ADR prices
  divided by the ADS ratio. Shares outstanding = shares issued − treasury
  shares, from the most recent official count: for SEC,
  `dei:EntityCommonStockSharesOutstanding` from the latest 10-K/10-Q cover;
  elsewhere, the latest annual report through the PDF path (cross-checked
  against weighted average shares) or the issuer's latest official
  voting-rights announcement. Its date is printed next to the quote date; a
  count older than 6 months is flagged; an unknown treasury count, an
  unresolved class or ADR ratio gives `null`.
- **ROE** = net profit attributable / average equity attributable.
- **ROCE** = EBIT / average (total assets − total current liabilities),
  the average of the opening and closing balance (Josemi's choice was the
  conventional denominator; the averaging was agreed separately).
- **ROIC** = EBIT × (1 − effective tax rate) / average invested capital,
  invested capital = total equity + financial debt + temporary (mezzanine)
  equity − cash − highly liquid investments; variant with lease liabilities added (the comparable one
  when EBIT is post-IFRS 16). **Effective tax rate** = income tax / pre-tax
  profit; outside [0, 1] it is `not_meaningful` and so is ROIC that year.
- **Margins:** gross, EBIT, net.
- **Maintenance capex (Greenwald):** growth capex = average (net PP&E /
  revenue) × increase in revenue (absolute, in currency; 0 when revenue
  falls), computed separately for PP&E capex and capitalised-intangibles
  capex with the matching ratio (net other intangibles / revenue) when the
  filer splits them; otherwise on total capex with the PP&E ratio, flagged;
  maintenance capex = capex − growth capex. Floor: 0.5 ×
  depreciation of PP&E (right-of-use depreciation and acquired-intangible
  amortisation excluded). If the floor exceeds capex, maintenance capex =
  capex, flagged. Always `estimate`.
- **FCF (per year)** = cash from operations − lease principal paid −
  maintenance capex (`estimate`). For US GAAP filers there is no lease
  principal in financing for operating leases, so the term is 0 and the
  formula is the same as Josemi's. This keeps IFRS 16 companies from
  showing a cash flow that ignores their rent.
  Always shown beside it: **FCF before leases** = cash from operations −
  maintenance capex; **simple FCF** = cash from operations − total capex
  − lease principal paid; **FCF − SBC**.
- **Normalised FCF** = mean of yearly FCF over the last 5 years (or all
  available if fewer) **and** over the full period, both always shown, and
  the yield below is shown for each (and for the judgement window if any). For
  a cyclical, the skill may pass `--fcf-window N` (minimum 7, up to all
  years), recorded as `judgement` with the Lynch category in the JSON. The
  number of years used is always printed.
- **FCF yield on adjusted EV** = normalised FCF / adjusted EV (headline).
  Variant, in a consistent pair: normalised FCF before leases / (adjusted
  EV + lease liabilities). The headline numerator and denominator both
  exclude leases from debt while charging their cash cost; the variant
  treats leases as debt and does not charge them. The competition table
  uses the same pair, plus the conservative EV yield, for every company. For US GAAP filers both coincide
  except for finance leases.
- **Solidity:** net financial debt / EBIT, and (net financial debt + lease
  liabilities) / EBIT. For IFRS 16 filers the pre-IFRS 16 approximation
  "EBIT without leases" = EBIT − lease interest (EBIT already bears the
  right-of-use depreciation; rent ≈ depreciation + lease interest), labelled
  as an approximation. Not applied to US GAAP operating leases, whose cost
  is already in operating expenses; US GAAP finance leases are treated like
  IFRS 16 leases. Interest cover = EBIT / interest expense on financial debt
  (if only total finance costs are disclosed, those are used and flagged);
  current ratio.
- **Cash conversion** = FCF / net profit attributable; also cash from
  operations − net profit (absolute, per year), for the accruals red flag.
- **Growth and stability:** year-on-year growth and 3-, 5- and 10-year CAGR
  of revenue, EBIT, diluted EPS and FCF (`not_meaningful` if either end is
  ≤ 0); number of years with falling revenue and with falling EPS; standard
  deviation, minimum and maximum of revenue growth, EBIT margin and ROIC.
  These are the figures behind the Lynch category and moat persistence.
- **Goodwill weight:** goodwill / total equity and goodwill / total assets.
- **Capex / revenue.**
- **Per share (split-adjusted):** EPS, shares outstanding trend (dilution
  or buybacks), dividends per share; **payout** = dividends paid / net
  profit attributable, with DPS / EPS as a complement.
- **SBC / revenue.**
- **Current-price ratios:** PER (labelled "on EPS FY<year>"), EV/EBIT,
  price / book.
- **Cost of capital for moat evidence:** a fixed, explicit 8 % for every
  company, stated in the report and configurable.
- **Currencies:** each company in its reporting currency; in the
  competition table absolute amounts are converted to EUR (flows at the
  annual average rate, balances at the closing rate); ratios are never
  converted. Each company's period end is shown in the table header.

### Latest period (when available)

Josemi (2026-10-21): besides the 10 years, analyse the latest quarter
whenever one exists.

- **Which period.** The most recent interim report after the last annual
  one: a 10-Q (US, XBRL, quarterly); for the EU/UK, the half-year report
  (mandatory, through the PDF path unless the issuer tags it in XBRL),
  or a quarterly report or trading update where the company publishes
  one. Many European companies publish only revenue for Q1/Q3: then only
  revenue is analysed for that quarter, and the latest full interim
  statements (usually H1) are used for the rest. Each figure says which
  report and period it comes from.
- **Cumulative reports.** Interim reports are often cumulative: a Q3
  report covers the first 9 months (a 10-Q for Q3 tags both the quarter
  and the 9 months; a European Q3 report or "9M" statement usually shows
  only the 9 months). The year-to-date figure is taken as reported; the
  standalone quarter is the reported one, or derived by the engine as
  9M − 6M only when both come on the same basis (flagged as derived),
  otherwise `missing`.
- **What is shown:** the quarter (or half) against the same period of the
  previous year, and year-to-date (3, 6 or 9 months) against prior
  year-to-date: revenue,
  margins, EBIT, net profit, cash from operations, capex, FCF before
  maintenance split (interim maintenance capex is not estimated), net
  financial debt and liquidity at the interim balance-sheet date, and
  shares outstanding. Changes in guidance or in segment trends found in
  the interim report are quoted with citations.
- **LTM** (last twelve months) for flows = last fiscal year + current
  year-to-date − prior year-to-date, computed by the engine only when
  all three come on the same basis; otherwise `missing` with the reason.
  Current-price ratios are shown on the last fiscal year (headline) and
  on LTM (variant), both labelled.
- **Never annualise.** A quarter or half is never multiplied up to a
  year (seasonality: e.g. Pluxee's voucher volumes, retail's Christmas).
- **Flags.** Interim figures carry `interim` (unaudited, at most a limited
  review) and are never mixed into the 10-year series or its averages;
  PDF interim figures go through the same checks, with the prior year's
  same-period report as check 2 (`pdf_single` until it exists).
- **No interim available** (or none after the last annual report): the
  section says so in one line.

### Graham defensive criteria

Each reported as pass / fail / unknown with the figures and the years they
cover:

- adequate size: revenue ≥ 2,000 M EUR equivalent (configurable, stated);
- current ratio ≥ 2 and long-term debt ≤ net current assets;
- positive earnings in each of the last 10 years;
- uninterrupted dividends for 20 years: "pass" only with 20 years of data,
  otherwise "cumple en los N años cubiertos" (never a plain pass);
- EPS growth of at least a third over 10 years, 3-year averages at both
  ends (needs 12 years, else unknown);
- PER ≤ 15 on 3-year average earnings;
- price / book ≤ 1.5, or PER × P/B ≤ 22.5.

## The skill

Shipped in the repo as a Claude Code plugin (like `expert-witness`) and
installed with user scope. Files in English; reports in Spanish.

Workflow:

1. Resolve the company with `valor find`; confirm with Josemi if ambiguous.
   Stop on a financial company. For an industrial with a captive finance
   arm (carmakers, equipment makers) whose segment report shows a material
   financial business, the leverage and EV figures carry the judgement mark
   and the report states it as a known limitation until phase 3.
2. Fetch 12 years. For EU/UK years without ESEF, and for Swiss companies
   without a 20-F, find the annual-report PDFs (investor-relations site or
   the national OAM), read the statements and submit candidates to
   `pdf-import`. Report which years ended `pdf_checked`,
   `pdf_checked_partial` or `unverified`.
3. Resolve gaps: for each `no_mapping` gap or unmapped PDF label, propose
   an override with its justification and evidence and apply it (marked J,
   interrogated in step 9); where the evidence is not enough, leave it
   missing.
4. Decide the Lynch category (judgement, with its justification) and, for
   a cyclical, the FCF window.
5. Get metrics, Graham criteria and the competitors' metrics; get every
   table as Markdown from `valor report-tables`.
6. Write the qualitative sections from the filings **and from web
   research** (see Qualitative research below). Every quote carries a
   citation `[cita: <document>, <locator>]`, where the locator is `p. <N>`
   for a PDF, the section for HTML/XHTML filings (`Item 1A`, or the heading
   text), and the stored snapshot id for a web source. Every engine figure
   in prose is written as a reference, `{{valor:<line_or_metric>:<FY>}}`
   (or `{{valor:<metric>}}` for current-price ratios), never as a typed
   number; `valor render-note` replaces each reference with the engine
   value and its mark. A trend claim without a number ("márgenes en
   mejora") must point to a table row or carry the judgement mark.
7. Assemble the note: engine tables pasted unchanged, prose around them;
   render the references with `valor render-note`.
8. **Note check:** run `valor check-note <note.md> <run.json>` on the
   rendered note.
9. **Interrogation** (below). The note is final only when check-note passes
   on the note as it stands after the interrogation.
10. **PDF** (below): `valor render-pdf`, then `valor check-pdf`, then a
    page-by-page visual review. The analysis is delivered only when all
    three pass.

### Interrogation (skill)

Josemi's request (2026-10-21): once the note passes check-note, auditors
try to break it, asking questions the analyst must answer one by one, so
that nothing stands only because the analyst wrote it.

- **Auditors.** Three subagents on different models (Sonnet, Opus, Fable,
  as in `expert-witness`), each blind to the others and to the analyst's
  reasoning. Each gets a copy of the run in a scratch directory (the note,
  `run.json`, `check.json` and the stored documents' text) and the
  read-only `valor` commands, plus web search and fetch (see Qualitative
  research). They never get vault access (the vault holds
  live credentials).
- **Stance: devil's advocate** (Josemi, 2026-10-21). Each auditor's brief
  is to argue against the note, not to review it neutrally: assume every
  figure may be wrong and every conclusion may be the convenient one, and
  build the strongest contrary case. If the note sees a wide moat, the
  auditor argues it is narrow or none; if it sees a stalwart, a cyclical
  at its peak; if it calls the balance sheet solid, where the hidden
  obligations are. Each auditor must also state, in two or three
  sentences, the overall contrary thesis it would defend, which goes
  into section 11 beside the answers.
- **Questions.** Each auditor returns at most 10 questions, at most 2 of
  them *dato* (the engine already checks figures), each anchored to one
  sentence, figure or table cell of the note and typed:
  - *dato*: where does this figure come from, and is it the right line,
    year and basis (IFRS 16, restatement, scale)?
  - *cita*: does the quoted passage actually support the claim, and in
    context?
  - *juicio*: what evidence supports this moat, Lynch category, Fisher
    point or competitor choice, and what figure would contradict it?
  - *omisión*: a risk, red flag or gap the note does not mention.
  Duplicate questions across auditors are merged by the analyst, keeping
  every asker. **Every mapping override is also a mandatory question**,
  outside the cap of 10: one auditor (rotating) attacks it — is the
  concept really this chart line, on the same basis, for every period it
  covers? — and the judge rules on it like any other answer.
- **Answers.** The analyst (the main session, not an auditor) answers each
  question with one of four outcomes, never with prose alone:
  - **sostenida**: backed by a `{{valor:…}}` reference, a `[cita: …]` that
    check-note accepts, or an engine command whose output is saved with
    the answer;
  - **corregida**: the note is changed (figure, wording, mark or
    conclusion), and the change is named;
  - **disputada**: the evidence is real but the judgement admits two
    readings (e.g. wide or narrow moat); the claim stays in the note with
    both positions side by side, and Josemi decides;
  - **no lo sé**: the claim is withdrawn or downgraded to judgement and
    moves to section 10 «Lo que no sé». Reserved for claims without
    evidence.
- **Judging, separate from asking.** An adversarial auditor would never be
  satisfied, and the analyst tends to give way to criticism even when it
  is right; together they would turn every sound conclusion into «no lo
  sé». So the auditors only ask. Each answer is judged by a fresh,
  neutral judge subagent (Sonnet), which sees the question, the answer,
  the evidence it cites and the run copy, but not the auditor's contrary
  thesis. The judge decides only whether the cited evidence supports the
  claim as worded: **respaldada**, **no respaldada** (with the reason) or
  **disputada** (evidence real, reading open). A *no respaldada* answer
  gets one more round (the judge's reason goes back to the analyst, who
  answers again, and the judge rules again); if still *no respaldada*,
  the claim becomes **no lo sé**. No third round. The judge may not
  change *disputada* into *no lo sé*.
- **Record.** The questions, answers, outcomes and verdicts become section
  11 «Interrogatorio» of the note, as a table (question, type, asker,
  outcome, judge's verdict), with each auditor's contrary thesis and every
  *disputada* claim's two positions, and are saved as `<note>.interrogation.json`. That
  section is inside the note, so check-note covers its numbers too.
- **Then** `render-note` and `check-note` run again on the corrected note.
- **Hermes (phase 2)** gets its own version in its own spec.

### Qualitative research (skill)

Josemi (2026-10-21): the filings alone are not enough for moats,
competition and management; the skill researches on the web too, and
**generously**: the qualitative part is not to be skimped on.

- **What the filings give** (always read first): business description,
  risk factors, management report, segment notes, auditor's report,
  remuneration report, and the competitors' own filings (often the best
  evidence about a rival's position).
- **What the web adds:** earnings-call transcripts and investor
  presentations; regulators and competition authorities (CNMC, European
  Commission, FTC/DOJ decisions, patent offices); industry bodies and
  official statistics; reputable press and trade press; customer and
  supplier evidence (price changes, contract wins and losses, switching,
  churn); management track record (past roles, earlier promises against
  results, insider transactions from official registers); litigation.
- **Source tiers**, shown with every citation:
  - **A** official: filings, regulators, courts, official registers and
    statistics;
  - **B** company, not audited: transcripts, presentations, press
    releases (it is the company speaking; a moat claim resting only on B
    is labelled "según la empresa");
  - **C** independent: reputable press, trade press, industry reports,
    academic work;
  - **D** voice of customers and employees: Google reviews, Trustpilot,
    app-store reviews, Amazon reviews, Reddit and specialist forums,
    Glassdoor-type employee reviews. Used as **opinion evidence, never as
    fact**: the skill reads a broad sample (many reviews, spread over
    time, several sites), reports the pattern (what is praised, what is
    criticised, how it changes over time) and judges whether the
    criticisms are reasonable (a real product or service flaw, or noise:
    delivery mishaps, one-off anger, off-topic), and watches for signs of
    fake or brigaded reviews (bursts, identical wording). Each pattern
    cites a few stored examples and the sample size;
  - excluded: AI-generated summaries, content farms, and anything
    presenting itself as fact whose author or date cannot be established.
- **Evidence rule for judgements:** a moat source rated present, a
  management assessment, or a Fisher point answered needs either an A
  source or two independent sources from B/C, one of them C. D can
  support or contradict (e.g. whether customers see the product as
  better, whether they would switch) but never stands alone. Otherwise it
  is "no lo sé" or carries "evidencia débil".
- **Management and ownership (mandatory research).** For the CEO, the CFO,
  the chair and any controlling shareholder:
  - **track record:** career, earlier companies and how they fared under
    them, tenure, how they reached the post;
  - **what they have said:** interviews, podcasts, conference talks,
    shareholder letters and earnings calls over several years; promises
    set against later results (does what they said in year N show up in
    the figures of N+2…N+5?);
  - **long-term vision and commitment:** horizon of their stated goals,
    capital allocation consistent with it, willingness to take short-term
    pain, time devoted to the company (other boards, side ventures);
  - **skin in the game and pay:** shares held (official registers and
    remuneration report), insider purchases and sales, pay against
    results and against peers, how incentives are measured;
  - **owner type:** founder-led, family-controlled (which generation, how
    the family governs, history of conflicts or succession), state,
    financial investor or dispersed; related-party transactions and
    dual-class shares;
  - **virtue in the Stoic sense**, each as judgement with evidence and
    "no lo sé" when there is not enough: *wisdom* (sound judgement,
    admits and learns from mistakes), *justice* (fairness to
    shareholders, employees, customers and suppliers; no self-dealing),
    *courage* (unpopular long-term decisions, telling bad news plainly),
    *temperance* (moderate pay and perks, no empire-building acquisitions
    or vanity projects). Red flags searched explicitly: sanctions, fraud
    or governance scandals, litigation, aggressive accounting at earlier
    companies, abrupt departures.
  Video or audio interviews are quoted only from a stored transcript
  (published or captions); without one they are context, not evidence.
- **Snapshots.** Every web page or document cited is fetched and stored
  (normalised text, URL, fetch date, publication date when stated, tier)
  in the run, so check-note can verify the quote exists in it, and the
  auditors and Josemi can reread it. A source not storable (paywall,
  dynamic page) cannot be quoted, only linked as context.
- **Recency:** every web source shows its date; anything older than 3
  years supporting a current claim is flagged.
- **Numbers from the web** (market share, industry size, prices) never
  enter the engine's tables; in prose they are
  `[externa, no verificada: <URL>]` with their tier.
- **The auditors search too:** their devil's-advocate brief includes
  looking for contrary evidence on the web under the same tiers and
  snapshot rule, so a contrary thesis is argued from sources, not
  imagination.
- **Hermes (phase 2)** has web search; its use is for its own spec.

### Note check (engine)

`valor check-note` extracts every numeric token from the note, normalises
Spanish formatting (decimal comma, thousands separator, %, M, mm, bn), and
classifies each one:

1. inside an engine-rendered table: the table must match what
   `report-tables` produced for this run, byte for byte;
2. produced by `render-note` from a `{{valor:…}}` reference — the render
   leaves an invisible anchor with (line, year), and the value must match
   that engine value within the rounding of the digits shown, so a right
   number for the wrong line or year fails; a number in prose without such
   an anchor falls to rule 6;
3. inside a quotation with a `[cita: …]`: the quoted string must occur in
   the cited document's or web snapshot's stored text within the cited
   page or section;
4. marked `[externa, no verificada: …]`: allowed and counted;
5. dates, page numbers and the template's fixed numbers: allowed by
   pattern; a year is only a bare four-digit integer between 1990 and 2100
   with no separator or unit ("2.050 M€" or "1.998" are not years);
6. anything else: **fails**, with the token and its line.

The check result is saved next to the note. Like the PDF checks, it counts
only once it has been seen to reject (see Testing).

### PDF report

Josemi's request (2026-10-21): the final deliverable is a PDF whose first
page is a summary, followed by all the information, visually clean, and
with **no table split across pages**.

- **Source.** The PDF is generated only from the final note (after the
  interrogation and the last check-note pass); `check-pdf` verifies that
  the note's hash is the one recorded in `check.json`, so the PDF cannot
  carry a number the checks did not see.
- **Rendering.** `valor render-pdf <note.md> <run.json>` turns the note into
  HTML with a fixed stylesheet and prints it with WeasyPrint (Python,
  paged-media CSS, deterministic; the plan confirms it against the test
  notes). A4, fonts embedded, page numbers, company and date in the footer,
  the marks legend on the summary page.
- **The summary, pages 1–2.** At most two pages (Josemi, 2026-10-21), from a
  fixed template (section
  «Resumen», the first section of the note, so check-note covers it):
  company, ticker, date, quote and sources; Lynch category; an
  engine-rendered table of 8 key figures (ROCE and ROIC averages, FCF yield
  on adjusted and on conservative EV, net financial debt / EBIT, interest
  cover, 10-year revenue and EPS CAGR) with marks; Graham criteria passed
  out of seven; moat conclusion and confidence; one line per auditor's
  contrary thesis; the latest period in two or three lines (its revenue
  and EBIT change against the prior year, and any guidance change); the
  three most important items of «Lo que no sé»; and
  the line "Sin precio objetivo ni veredicto: la decisión es tuya". If it
  does not fit in two pages, the summary is shortened, never the font. The
  full report starts on a new page after it.
- **Tables are never split.** Every table carries `break-inside: avoid`
  and its caption and header travel with it. The 10-year tables (label
  column + 10 years) go on landscape pages. A table that cannot fit one
  page even in landscape is split by the engine, not by pagination, at
  fixed accounting boundaries (e.g. the balance sheet into assets /
  liabilities and equity; the cash flow into operating / investing /
  financing), each part a complete table with its own caption, header,
  units and marks.
  Amended 2026-12-23 (decision 0018): the four long lists (interrogation, unknowns, sources, recorded
  measures) may run on to the next page between two rows, with their header again; and a table goes on a
  landscape page only when its figures do not fit upright.
- **`valor check-pdf <report.pdf> <run.json>`** (deterministic, PyMuPDF):
  every table but the long lists, found by an invisible anchor the renderer writes at its
  start and end, begins and ends on the same page; pages 1–2 hold the whole
  summary and nothing else (the report starts on a fresh page); no text outside the margins; no blank page; no
  heading as the last line of a page; fonts embedded; page count and the
  table → page map saved in `<report>.pdfcheck.json`. Any failure blocks
  delivery.
- **Visual review.** The skill renders every page to PNG and looks at each
  one (and a contact sheet of all pages), checking what code cannot:
  legibility, crowded or overlapping columns, awkward white space, marks
  and footnotes readable. Each defect is fixed in the stylesheet or the
  table layout (never by editing figures), and the PDF is rendered and
  checked again. The review's findings and outcome are saved beside the
  report.
- **Files.** `<Company> (<TICKER>) <YYYY-MM-DD>.pdf` beside the note in the
  vault. Hermes (phase 2) relies on `check-pdf` only; its visual review is
  for its own spec.

### Report template

**Length.** Josemi (2026-10-21): the report has no length limit and must
not be kept short. Only the summary is bound, to two pages. Every other
section is as long as the evidence warrants: depth, sources and the
reasoning behind each judgement come before brevity. What is cut is
padding and repetition, never evidence, counter-arguments or gaps.

One Markdown note per company and date in the vault, at
`Inversión/Análisis/<Company> (<TICKER>) <YYYY-MM-DD>.md`, in Spanish, with
the engine's JSON and the check result beside it (same name, `.json` and
`.check.json`).

**Marks** on every figure: **✓** official XBRL · **✓!** official but its
statement fails an identity · **Q** market data (**Q!** when the statement it rests on fails an identity) · **P** PDF checked · **P½** PDF checked
without the ESEF overlap (Swiss) · **P¹** PDF checked without report N+1
(`pdf_single`) · **E** estimate · **J** depends on a
judgement (override, Lynch window) · **R** restated by a later filing ·
**G** the minorities gate of a profit could not be checked for the year
(no balance sheet to look in; the figure may be the parent's share) ·
**S** the per-share basis of a restatement is unknown (it sits between the
filings of a split) · **N** the line is not re-reported by the latest filing that presents
the year (rule N: that filing reports the statement's anchor, total assets, net
profit or cash from operations, but not this line, so it may now sit inside
another line; the value is kept as the older filing printed it) · **M** average across a change of accounting basis (the opening balance of the average is on the old basis; the mark follows whatever is computed from it) · **—** not
available, not verified, in conflict or not meaningful (the reason in a
footnote). `valor accounts --table` ends with a legend of the marks it shows.

0. **Resumen:** the summary of at most two pages (see PDF report).
1. **Ficha:** company, ticker, ISIN, LEI/CIK, sector code, accounting
   standard, currency and units, period ends, quote (price, currency,
   exchange, sources, date) and share-count date, fetch dates, coverage per
   year and status, restatements and basis breaks, concept changes,
   overrides used (with justification, semantic flag and interrogation
  verdict), the EV
   interpretation and which lines were subtracted.
2. **Clasificación de Lynch**, justified.
3. **Contabilidad a 10 años:** income statement, balance sheet and
   cash-flow tables (line items × years).
4. **Métricas a 10 años:** profitability, cash, solidity, per share, and the
   current-price ratios; then **Último periodo**: the latest quarter or
   half against the prior year, year-to-date, LTM and what changed (see
   Latest period).
5. **Graham:** the criteria table.
6. **Fosos (Dorsey):** the five sources with evidence; conclusion,
   confidence and threats.
7. **Calidad (Buffett, Munger, Fisher):** management and capital
   allocation with data; **Dirección y propiedad** (track record, what they
   said against what they did, vision, skin in the game and pay, owner
   type, Stoic virtues, red flags); **Voz del cliente y del empleado** (the
   D-tier patterns and whether the criticisms are reasonable); Fisher's 15
   points with evidence or "no lo sé".
8. **Competencia:** competitors and why; comparison table from the engine
   (with each company's coverage and period end); positioning analysis.
9. **Señales de alerta contables:** profit not turning into cash, SBC
   weight, "underlying" adjustments, restatements, `official_inconsistent`
   years, audit qualifications or auditor changes, heavy goodwill (each
   with its engine figure).
10. **Lo que no sé:** every data gap and every weakly supported judgement,
   in one place, including what the interrogation downgraded.
11. **Interrogatorio:** the questions, answers, outcomes and verdicts.

## Interfaces

CLI (JSON on stdout, human table with `--table`):

```
valor find <name|ticker|ISIN>
valor fetch <company> --years 12
valor accounts <company> --years 10
valor gaps <company>
valor override <company> <concept|label> <line_item> --from <period> --to <period> --reason "<text>" [--semantic]
valor override remove <id>
valor pdf-import <company> <candidates.json>
valor latest <company>
valor metrics <company> --years 10 [--fcf-window N --lynch <category>]
valor graham <company>
valor compare <company> <peer>...
valor report-tables <company> [--peers <peer>...]
valor render-note <note.md> <run.json>
valor check-note <note.md> <run.json>
valor render-pdf <note.md> <run.json>
valor check-pdf <report.pdf> <run.json>
```

MCP server, built and tested in phase 1, deployed in phase 2: the read
operations (`find`, `accounts`, `gaps`, `metrics`, `graham`, `compare`,
`report-tables`, `render-note`, `check-note`) plus a `status` call saying which companies
and years are already fetched. Write operations (`fetch`, `override`,
`pdf-import`) are CLI-only, so Hermes gets a read-only surface and can only
analyse companies already fetched.

## Errors

- Network or source failure: the affected years are `missing` with
  `source_unavailable:<detail>`, the run continues, and the Ficha says what
  failed. No silent fallback to another source.
- Company not covered (no SEC or ESEF filings, not Swiss) or financial:
  said plainly; competitors in that situation appear in the comparison as
  "no cubierta" with the reason.

## Testing

- **Engine on frozen real data.** Raw SEC and ESEF responses for 4–5 known
  companies (e.g. Apple, Coca-Cola, Inditex, one cyclical, one UK company)
  as fixtures; normalised lines asserted against their published
  statements, checked by hand once and recorded in the test. Includes
  Apple's share splits and a company's IFRS 16 adoption year.
- **Seeded failures, each of which must be seen to reject:**
  - PDF: unbalanced statement; comparative mismatch without a restatement
    note; comparative mismatch *with* a cited note (must pass as
    restated); ESEF overlap mismatch; thousands-vs-millions error; two
    lines swapped within the same subtotal, including when the swap is
    repeated in report N+1 (caught by check 0's row/column rule); a value
    not present on the cited page; a derived "other" line; an unmapped
    label → `label_not_mapped`; a latest year without report N+1 →
    `pdf_single`.
  - XBRL: a statement that does not balance → `official_inconsistent`; two
    concepts with different values → `conflict`; a fact tagged with the
    filing's `fy` instead of its period; the same period with a different
    value in a later filing → `restated`, later value used.
  - Overrides: every figure using one carries J; a removed override puts
    its figures back to `missing:no_mapping`; each override appears as an
    interrogation question.
  - PDF: a candidate read from the parent company's statements in a
    report that has both → `not_consolidated`; a TOC page number with a
    front-matter offset mapped to the right PDF page.
  - Note check: an invented number; a right number in the wrong year; a
    right value referenced to the wrong line; a transposed digit; a quote
    not in the cited page or section; an uncited number; "2.050 M€" passed
    off as a year.
  - Quote: the two sources disagreeing; GBX vs GBP; an ADR.
- **Metrics:** each formula on hand-computed cases, including `null`
  propagation, denominators ≤ 0, tax rate outside [0, 1], the
  maintenance-capex floor above capex, falling revenue, CAGR with a
  negative end, an IFRS 16 company's "EBIT without leases".
- **Qualitative research, seen to reject:** a quote attributed to a
  snapshot that does not contain it; a moat rated present on a single B
  source; a citation to an excluded source type; a D-tier review pattern
  stated as fact or standing alone behind a moat; a management promise
  quoted without the later result it is set against.
- **Interrogation, seen to reject:** a note seeded with an invented moat
  claim, a quote cut so that it reverses its meaning, and a figure from
  the wrong year that check-note cannot catch (a typed claim written as a
  trend with no number). The interrogation must end each of them as
  corregida or no lo sé. And the reverse: a sound claim backed by a valid
  citation, attacked by an auditor, must end respaldada (not downgraded),
  so the judge is seen to resist pressure too.
- **PDF, seen to reject:** a note whose table would straddle a page break,
  a summary one line too long for two pages, a 10-year table too wide for
  portrait, and a PDF rendered from a note whose hash differs from
  `check.json`; `check-pdf` must reject each, and the fixed versions pass.
- **The skill:** one real end-to-end analysis of a US company and, as the
  final test chosen by Josemi, **Pluxee** (Euronext Paris, spun off from
  Sodexo in February 2024, fiscal year ending 31 August, French ESEF),
  with as many years as exist, including the carve-out years from the
  listing prospectus where they pass the checks. It exercises the short
  history rule, the August year-end, client funds kept out of cash and
  the EV, and must not be excluded as a financial company. Both reviewed
  with `expert-witness`, with `check-note` and `check-pdf` passing.
- **Blind comparison with Josemi's own Pluxee analysis.** He analysed
  Pluxee himself earlier. His analysis is not read by the session, the
  skill, the auditors or any subagent until the tool's report is final
  (all checks passed), so it cannot steer the result. Then the two are
  compared point by point (figures, moat, management, risks,
  conclusions), and each difference is classed as: tool error; error or
  outdated data in Josemi's analysis (it is dated; later years exist);
  different judgement with evidence on both sides; seen by one and missed
  by the other. Every tool error becomes a new seeded failure in the
  engine or skill tests.

## Repository

Private repo `value-analyst` (local at `~/Software/Repos/value-analyst`;
GitHub remote created when Josemi says so). Python, files in English,
commits with the GitHub noreply address.

## Open points for the plan

- **Two free quote sources** and their terms of use (spike).
- filings.xbrl.org API shape and coverage for the test companies, and the
  first ESEF year for each.
- Where each test EU and Swiss company's PDF archive is and how far back
  it goes, and whether those PDFs have a text layer.
- Sector-code source for non-SEC companies to detect financials.
- Exact chart line list and the per-line check table (identity or
  cross-check), finalised from the test companies.
- Which chart lines are expected to be note-only (missing) in ESEF years,
  and whether each test company tags shares issued and treasury shares
  numerically in ESEF.
- WeasyPrint's handling of `break-inside: avoid` on the real tables
  (confirm on the test notes; fallback Chromium as in obsidian-pdf).
- Whether Claude Code's PDF reading uses the same text layer as
  `pdftotext` (independence of check 0).
