# value-analyst — design (phase 1: engine + Claude Code skill)

**Date:** 2026-10-21
**Status:** revised after a blind three-witness review (Sonnet, Opus, Fable)
of `fd04ec3`; pending Josemi's review of this written spec.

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
analysis; the conclusion is Josemi's.

Both Claude Code and Hermes (his DeepSeek-based assistant on the Raspberry Pi)
will eventually run analyses with the same rigor. Hermes cannot execute code,
so rigor cannot depend on the model doing arithmetic. The rule is:

> **No number is calculated, estimated or transcribed by a model.** Figures
> come from official XBRL through deterministic code, or are read from a PDF
> by Claude and enter only after the engine's checks. Every table in the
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
     duration of about one year (350–380 days); quarterly and multi-year
     durations are discarded.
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

- Two mapped concepts with different values for the same period →
  `conflict`, never a silent pick.
- A concept change between years (e.g. `Revenues` →
  `RevenueFromContractWithCustomerExcludingAssessedTax`) is recorded per
  year and shown in the Ficha.
- Sign conventions are normalised per concept (outflows stored negative).
- An extension concept with no mapping is **not guessed**: it is a
  `no_mapping` gap. The skill may propose an override (with the ESEF anchor
  as evidence where there is one). **An override is stored only after
  Josemi confirms it.** It is keyed by (company, concept, first and last
  period it applies to), carries the justification and who confirmed it,
  and every figure using it carries the judgement flag.

**Integrity checks on XBRL too.** The same accounting identities applied to
PDF figures (check 1 below) are run on every XBRL statement. A year that
fails keeps its values with status `official_inconsistent`, shown in the
report with its own mark, and the failing identity is listed.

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
- `period` (start/end or instant) and `fiscal_year` (derived from period
  end; the period end date is always shown, since fiscal years differ —
  Inditex ends in January, Apple in September; non-12-month transition
  periods are flagged and excluded from averages);
- `status`: `official` | `official_inconsistent` | `pdf_checked` |
  `pdf_checked_partial` | `conflict` | `unverified` | `missing` |
  `not_meaningful`;
- flags: `estimate`, `judgement`, `restated` (with the original value and
  the cited restatement note), `basis_break`.

`missing`, `unverified`, `conflict` and `not_meaningful` values have
`value: null` and a `reason` (`no_mapping`, `no_filing_for_year`,
`pdf_check_failed:<which>`, `source_unavailable:<detail>`,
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
  non-current liabilities; total liabilities; equity attributable;
  minorities; total equity; shares outstanding at period end (and per class).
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

The engine then:

0. **Text lookup.** Extracts the page's text layer (`pdftotext`, an
   independent reading from Claude's) and requires both the printed value
   and the printed row label to occur on the cited page. The row label is
   mapped to a chart line through the mapping table, not by Claude. A page
   without a text layer (a scan) cannot pass this check.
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
0, 1, 2 and 4 are `pdf_checked_partial`. Hermes (phase 2) never imports
PDFs; it uses what is already checked.

**Expected effort:** reaching 10 years for an EU company means reading 4–6
annual reports (plus one or two more for averages, see below), and 12 for a
Swiss one. Many years may honestly end as `unverified`; the report shows
it rather than relaxing a check.

### Metric definitions

Computed per fiscal year for 10 years. Averages and growth need earlier
years, so `fetch --years 10` gets 12 fiscal years where they exist. A
metric with any `null` input is `null` with the missing input named. A
denominator ≤ 0 gives `not_meaningful` with the reason, never a number.
Each metric's mark is the weakest of its inputs'.

- **Financial debt** = short-term + long-term financial debt (loans and
  bonds). Lease liabilities are kept separate.
- **Highly liquid investments** = the lines classified as such in the
  mapping table (deposits, bills, money-market funds, current marketable
  securities). Non-current marketable securities are reported as a variant,
  never in the headline. Nothing unidentified is subtracted; a company that
  does not disclose them gets 0 and the report says so.
- **Net financial debt** = financial debt − cash − highly liquid
  investments (the same netting as the EV). A negative value is shown as
  net cash.
- **Adjusted EV** = market cap + financial debt + minorities − cash −
  highly liquid investments. Variants, shown and labelled: + lease
  liabilities; + pension deficit − investments in associates. *Josemi's
  formula "FCF normalizado / (EV − caja − inversiones muy líquidas)" is
  read as gross EV (market cap + debt + minorities) minus cash and liquid
  investments, so cash is not subtracted twice; the Ficha says so and lists
  which lines were subtracted.*
- **Market cap** = Σ over share classes (class price × class shares). Price
  converted to the reporting currency at the current ECB rate; ADR prices
  divided by the ADS ratio. Shares: the most recent official count (for SEC,
  `dei:EntityCommonStockSharesOutstanding` from the latest 10-K/10-Q cover)
  with its date printed next to the quote date; an unresolved class or ADR
  ratio gives `null`.
- **ROE** = net profit attributable / average equity attributable.
- **ROCE** = EBIT / average (total assets − total current liabilities).
- **ROIC** = EBIT × (1 − effective tax rate) / average invested capital,
  invested capital = total equity + financial debt − cash − highly liquid
  investments; variant with lease liabilities added (the comparable one
  when EBIT is post-IFRS 16). **Effective tax rate** = income tax / pre-tax
  profit; outside [0, 1] it is `not_meaningful` and so is ROIC that year.
- **Margins:** gross, EBIT, net.
- **Maintenance capex (Greenwald):** growth capex = average (net PP&E /
  revenue) × increase in revenue (absolute, in currency; 0 when revenue
  falls); maintenance capex = capex − growth capex. Floor: 0.5 ×
  depreciation of PP&E (right-of-use depreciation and acquired-intangible
  amortisation excluded). If the floor exceeds capex, maintenance capex =
  capex, flagged. Always `estimate`.
- **FCF (per year)** = cash from operations − maintenance capex (`estimate`).
  Always shown beside it: **simple FCF** = cash from operations − total
  capex; **FCF − SBC**; and, for IFRS filers, the **comparable FCF** =
  cash from operations − lease principal paid − capex, which is what the
  competition table uses when it mixes IFRS and US GAAP companies.
- **Normalised FCF** = mean of yearly FCF over the last 5 years (or all
  available if fewer) **and** over the full period, both always shown. For
  a cyclical, the skill may pass `--fcf-window N` (minimum 7, up to all
  years), recorded as `judgement` with the Lynch category in the JSON. The
  number of years used is always printed.
- **FCF yield on adjusted EV** = normalised FCF / adjusted EV.
- **Solidity:** net financial debt / EBIT (with and without leases; the
  "without" variant uses EBIT minus right-of-use depreciation as the
  pre-IFRS 16 approximation and says so); interest cover = EBIT / interest
  expense on financial debt (if only total finance costs are disclosed,
  those are used and flagged); current ratio.
- **Cash conversion** = FCF / net profit attributable.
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
   Stop on a financial company.
2. Fetch 12 years. For EU/UK years without ESEF, and for Swiss companies
   without a 20-F, find the annual-report PDFs (investor-relations site or
   the national OAM), read the statements and submit candidates to
   `pdf-import`. Report which years ended `pdf_checked`,
   `pdf_checked_partial` or `unverified`.
3. Resolve gaps: for each `no_mapping` gap, propose an override with its
   justification and ESEF anchor, and **ask Josemi to confirm** before
   storing it; otherwise leave it missing.
4. Decide the Lynch category (judgement, with its justification) and, for
   a cyclical, the FCF window.
5. Get metrics, Graham criteria and the competitors' metrics; get every
   table as Markdown from `valor report-tables`.
6. Write the qualitative sections from the filings themselves (business
   description, risk factors, segment notes, management report, auditor's
   report). Every quote carries a citation `[cita: <document>, p. <N>]`.
   External sources (market share, industry size) are allowed only for
   context, each with its URL, and every number from them is marked
   `[externa, no verificada: <URL>]`.
7. Assemble the note: engine tables pasted unchanged, prose around them.
8. **Note check:** run `valor check-note <note.md> <run.json>`. The note is
   final only when it passes.

### Note check (engine)

`valor check-note` extracts every numeric token from the note, normalises
Spanish formatting (decimal comma, thousands separator, %, M, mm, bn), and
classifies each one:

1. inside an engine-rendered table: the table must match what
   `report-tables` produced for this run, byte for byte;
2. in prose with a reference to an engine value — matched as (line, year,
   value) within the rounding of the digits shown, so a right number in the
   wrong year fails;
3. inside a quotation with a `[cita: …]`: the quoted string must occur in
   the cited document's text at that page;
4. marked `[externa, no verificada: …]`: allowed and counted;
5. dates, years, page numbers and the template's fixed numbers: allowed by
   pattern;
6. anything else: **fails**, with the token and its line.

The check result is saved next to the note. Like the PDF checks, it counts
only once it has been seen to reject (see Testing).

### Report template

One Markdown note per company and date in the vault, at
`Inversión/Análisis/<Company> (<TICKER>) <YYYY-MM-DD>.md`, in Spanish, with
the engine's JSON and the check result beside it (same name, `.json` and
`.check.json`).

**Marks** on every figure: **✓** official XBRL · **✓!** official but its
statement fails an identity · **P** PDF checked · **P½** PDF checked
without the ESEF overlap (Swiss) · **E** estimate · **J** depends on a
judgement (override, Lynch window) · **Q** market data · **—** not
available, not verified, in conflict or not meaningful (the reason in a
footnote).

0. **Ficha:** company, ticker, ISIN, LEI/CIK, sector code, accounting
   standard, currency and units, period ends, quote (price, currency,
   exchange, sources, date) and share-count date, fetch dates, coverage per
   year and status, restatements and basis breaks, concept changes,
   overrides used (with justification and confirmation), the EV
   interpretation and which lines were subtracted.
1. **Clasificación de Lynch**, justified.
2. **Contabilidad a 10 años:** income statement, balance sheet and
   cash-flow tables (line items × years).
3. **Métricas a 10 años:** profitability, cash, solidity, per share, and the
   current-price ratios.
4. **Graham:** the criteria table.
5. **Fosos (Dorsey):** the five sources with evidence; conclusion,
   confidence and threats.
6. **Calidad (Buffett, Munger, Fisher):** management and capital
   allocation with data; Fisher's 15 points with evidence or "no lo sé".
7. **Competencia:** competitors and why; comparison table from the engine
   (with each company's coverage and period end); positioning analysis.
8. **Señales de alerta contables:** profit not turning into cash, SBC
   weight, "underlying" adjustments, restatements, `official_inconsistent`
   years, audit qualifications or auditor changes, heavy goodwill.
9. **Lo que no sé:** every data gap and every weakly supported judgement,
   in one place.

## Interfaces

CLI (JSON on stdout, human table with `--table`):

```
valor find <name|ticker|ISIN>
valor fetch <company> --years 12
valor accounts <company> --years 10
valor gaps <company>
valor override <company> <concept> <line_item> --from <period> --to <period> --reason "<text>" --confirmed-by josemi
valor pdf-import <company> <candidates.json>
valor metrics <company> --years 10 [--fcf-window N --lynch <category>]
valor graham <company>
valor compare <company> <peer>...
valor report-tables <company> [--peers <peer>...]
valor check-note <note.md> <run.json>
```

MCP server, built and tested in phase 1, deployed in phase 2: the read
operations (`find`, `accounts`, `gaps`, `metrics`, `graham`, `compare`,
`report-tables`, `check-note`) plus a `status` call saying which companies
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
    lines swapped within the same subtotal (caught by text lookup or the
    label mapping); a value not present on the cited page; a derived
    "other" line.
  - XBRL: a statement that does not balance → `official_inconsistent`; two
    concepts with different values → `conflict`; a fact tagged with the
    filing's `fy` instead of its period.
  - Note check: an invented number; a right number in the wrong year; a
    transposed digit; a quote not in the cited page; an uncited number.
  - Quote: the two sources disagreeing; GBX vs GBP; an ADR.
- **Metrics:** each formula on hand-computed cases, including `null`
  propagation, denominators ≤ 0, tax rate outside [0, 1], the
  maintenance-capex floor above capex, falling revenue.
- **The skill:** one real end-to-end analysis of a US and an EU company,
  reviewed with `expert-witness`, with `check-note` passing.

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
- Which chart lines are expected to be note-only (missing) in ESEF years.
