# value-analyst — design (phase 1: engine + Claude Code skill)

**Date:** 2026-10-21
**Status:** approved in conversation, pending review of this written spec.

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
so rigor cannot depend on the model doing arithmetic: **numbers come from
deterministic code, never from the model.** That code is the engine `valor`;
the method lives in a skill on top of it.

## Phases

| # | Sub-project | Spec |
|---|---|---|
| 1 | Engine (SEC, ESEF, PDF import, metrics) + Claude Code skill | **this one** |
| 2 | Engine as an MCP service on the Pi + Hermes skill | own spec |
| 3 | Other markets (Japan, Korea, …) and paid-provider cross-check | own spec, if ever |

## Non-goals (phase 1)

- No intrinsic value, price target, margin-of-safety price or verdict.
  Current-price ratios (PER, EV/EBIT, FCF/EV) are figures, not a valuation.
- No portfolio, tax or position-sizing logic.
- No paid data provider as a source. A provider may later be a cross-check
  that flags disagreement, never the source of a reported figure.
- No Hermes integration (phase 2), though the engine already exposes an MCP
  server so phase 2 is deployment, not redesign.
- Markets other than the US (SEC) and the EU/EEA/UK (ESEF/UKSEF).
- The engine never reads a PDF itself and never calls a language model.

## Investment method

A layered mix, each author with a defined job:

1. **Peter Lynch — classification.** Slow grower, stalwart, fast grower,
   cyclical, turnaround or asset play, justified from the data (revenue and
   EPS growth, their volatility, asset base). The category decides what the
   rest of the analysis stresses and how FCF is normalised.
2. **Benjamin Graham — the floor.** Balance-sheet strength and his criteria
   for the defensive investor, each pass / fail / unknown.
3. **Pat Dorsey — moats.** The five sources (intangibles, switching costs,
   network effect, cost advantage, efficient scale), each with quantitative
   and qualitative evidence, ending in none / narrow / wide plus confidence
   and threats.
4. **Buffett, Munger, Philip Fisher — quality.** Management and capital
   allocation (with data: acquisitions, buybacks, dividends, dilution) and
   Fisher's 15 points, each with evidence or "I don't know".
5. **Competition.** 3–5 competitors, chosen with a stated reason, run through
   the same engine for a figure-against-figure comparison.

**The rule across all of it:** a figure from the filings is *data with a
source*; anything else (moat, management, Fisher points, choice of
competitors) is *judgement* and is labelled as such, with the evidence behind
it.

## Architecture

```
official sources ──► engine "valor" (Python) ──► CLI ──► skill (Claude Code) ──► vault note
 SEC · ESEF · PDF      normalise, store,          MCP ──► skill (Hermes, phase 2)
 + market quote        compute metrics
```

### Engine components

1. **Sources** (one adapter each, all cached on disk, raw responses kept):
   - **SEC:** `data.sec.gov` `companyfacts` and `submissions` APIs plus the
     filing index. Requires a descriptive `User-Agent` with a contact; the
     contact comes from local configuration, never from the repo.
   - **ESEF / UKSEF:** the filings.xbrl.org API, reports in xBRL-JSON. ESEF
     is mandatory from financial years starting 2020 (2021 in several
     member states), so this source gives about 4–5 years.
   - **Market quote:** last close and its date for market capitalisation and
     current-price ratios. Behind an interface; which free source is used is
     an open point (see the end). Shares outstanding come from the filings,
     not from the quote source.
   - **FX:** year-end and current exchange rates for the comparison table,
     from the European Central Bank reference rates.
2. **Normaliser.** Maps each filing onto a **common chart of accounts**
   (below) through a versioned mapping table US GAAP ↔ IFRS concepts. A
   company-specific extension concept with no mapping is **not guessed**: it
   is returned as a gap. The skill may propose a mapping for that company;
   it is stored per company in `overrides/<company>.yaml` with a written
   justification and marked as judgement in every figure that uses it.
3. **Store.** SQLite. One row per (company, line item, period, source
   document) with value, unit, currency, scale, provenance and status.
4. **PDF import.** Accepts candidate figures that the skill read from an
   annual report PDF and runs the three checks (below). Only figures that
   pass are stored as `pdf_checked`.
5. **Metrics.** Fixed, documented formulas over the stored figures.
6. **Interfaces.** A CLI and an MCP server exposing the same operations,
   both returning JSON with provenance on every number.

### Provenance and status

Every value carries:

- `source`: `sec_xbrl` | `esef_xbrl` | `pdf` | `quote` | `fx`;
- `document`: accession number / filing id / PDF file and its URL;
- `concept` (XBRL) or `page` (PDF);
- `period` (start, end, or instant) and `fiscal_year`;
- `status`: `official` | `pdf_checked` | `unverified` | `missing`;
- `restated_from`: set when a later filing restated the value;
- `judgement`: set when the value depends on a per-company override.

A `missing` or `unverified` value has `value: null` and a `reason`
(`no_mapping`, `no_filing_for_year`, `pdf_check_failed:<which>`,
`source_unavailable:<detail>`). There is no code path that fills a gap with
an estimate.

### Common chart of accounts (about 60 lines)

- **Income statement:** revenue; cost of sales; gross profit; SG&A; R&D;
  depreciation and amortisation; other operating items; EBIT (operating
  profit); finance income; finance costs (interest expense); share of
  associates; pre-tax profit; income tax; profit from discontinued
  operations; net profit; minorities; net profit attributable; basic and
  diluted EPS; weighted shares basic and diluted; dividends per share.
- **Balance sheet:** cash and equivalents; highly liquid investments
  (deposits, bills, money-market funds, as disclosed); trade receivables;
  inventories; other current assets; total current assets; PP&E;
  right-of-use assets; goodwill; other intangibles; investments in
  associates; other non-current assets; total assets; trade payables;
  short-term financial debt; current lease liabilities; other current
  liabilities; total current liabilities; long-term financial debt;
  non-current lease liabilities; provisions and pensions; other non-current
  liabilities; total liabilities; equity attributable; minorities; total
  equity; shares outstanding at period end.
- **Cash flow:** cash from operations; capex (PP&E and intangibles);
  acquisitions net of cash; disposals; other investing; cash from
  investing; dividends paid; buybacks; share issuance; debt issued; debt
  repaid; lease principal paid; cash from financing; FX effect; net change
  in cash.

The exact list is finalised in the plan from the test companies; a line the
filings do not disclose is `missing`, never derived from others unless the
derivation is an accounting identity (e.g. gross profit = revenue − cost of
sales) and is recorded as such.

### PDF import and the three checks

Used for EU/UK years before ESEF, to reach 10 years. Claude Code reads the
annual report PDF inside the skill and submits candidate figures (value,
page, line item, year, whether it came from the current or the comparative
column). The engine accepts a figure as `pdf_checked` only if:

1. **Accounting identities hold** for the statement it belongs to: assets =
   liabilities + equity; subtotals equal the sum of their lines; opening
   cash + net change + FX effect = closing cash. Tolerance: rounding at the
   report's scale (one unit of the last reported digit per summed line).
2. **The comparative column agrees.** Year *N* appears in report *N* and as
   the comparative in report *N+1*. Both readings must match; if report
   *N+1* restates it, the restated value is used and marked
   `restated_from`.
3. **The overlap with ESEF agrees.** For the first ESEF year, the PDF
   reading must match the XBRL value. A company whose overlap fails has all
   its PDF figures marked `unverified` (the extraction is not trusted for
   that layout).

A figure that fails any check is stored as `unverified` with the failing
check, and no metric uses it. Hermes (phase 2) never imports PDFs; it uses
whatever is already checked.

### Metric definitions

All computed per fiscal year for 10 years where data allows, plus "current"
where a price is involved. A metric with any `null` input is `null`
(`not available`) with the input that was missing.

- **Financial debt** = short-term + long-term financial debt (loans and
  bonds). **Lease liabilities** (IFRS 16 / ASC 842) are kept separate;
  debt-based metrics are reported **with and without** leases.
- **Highly liquid investments** are subtracted only when the company
  discloses them as such; otherwise they are taken as 0 and the report says
  so. Nothing unidentified is subtracted.
- **Adjusted EV** = market cap + financial debt − cash − highly liquid
  investments (and the variant with lease liabilities added).
- **ROE** = net profit attributable / average equity attributable.
- **ROCE** = EBIT / average (total equity + financial debt − cash).
- **ROIC** = EBIT × (1 − effective tax rate) / average invested capital,
  invested capital = total equity + financial debt − cash.
- **Margins:** gross, EBIT, net.
- **Maintenance capex (Greenwald):** capex − (average capex/revenue ×
  revenue growth), clamped to [0.5 × D&A, capex]. Always marked as an
  estimate.
- **FCF (per year)** = cash from operations − maintenance capex. Also
  reported: cash from operations − total capex.
- **Normalised FCF** = mean of yearly FCF over the last 5 years (or all
  available if fewer); for Lynch **cyclicals**, over a full cycle with a
  minimum of 7–10 years when available, otherwise flagged as possibly biased
  by the cycle phase. The number of years used is always reported.
- **FCF yield on adjusted EV** = normalised FCF / adjusted EV.
- **Solidity:** net financial debt / EBIT (with and without leases);
  interest cover = EBIT / interest expense; current ratio.
- **Cash conversion** = FCF / net profit attributable.
- **Capex / revenue.**
- **Per share:** EPS, shares outstanding trend (dilution or buybacks),
  dividends per share, payout.
- **Current-price ratios:** PER, EV/EBIT, price / book.
- **Cost of capital for moat evidence:** a fixed, explicit 8 % for every
  company, stated in the report and configurable.
- **Currencies:** each company in its reporting currency; in the
  competition table, absolute amounts are converted at each year's
  closing ECB rate; ratios are never converted.

### Graham defensive criteria

Each reported as pass / fail / unknown with the figures used: adequate
size; current ratio ≥ 2 and long-term debt ≤ net current assets; positive
earnings in each of the last 10 years; uninterrupted dividends (as far as
the data goes, with the years covered stated); EPS growth of at least a
third over 10 years (3-year averages at both ends); PER ≤ 15 on 3-year
average earnings; price / book ≤ 1.5 or PER × P/B ≤ 22.5. The size
threshold is configurable and stated.

## The skill

Shipped in the repo as a Claude Code plugin (like `expert-witness`) and
installed with user scope. Files in English; reports in Spanish.

Workflow:

1. Resolve the company (name/ticker → CIK or LEI) with the engine; confirm
   with Josemi if ambiguous.
2. Fetch 10 years. For EU/UK years without ESEF, find the annual report
   PDFs (company investor-relations site or the national officially
   appointed mechanism), read the statements, and submit candidates to the
   PDF import. Report which years ended `pdf_checked` and which
   `unverified`.
3. Resolve gaps: for each `no_mapping` gap, propose an override with a
   justification, or leave it missing.
4. Get metrics, Graham criteria and the competitors' metrics from the
   engine.
5. Write the qualitative sections from the filings themselves (business
   description, risk factors, segment notes, MD&A / management report,
   auditor's report), quoting the passages used as evidence.
6. Write the report from the template.
7. **Number check:** every number in the note is compared with the engine's
   JSON output for this run (kept beside the note). A number in the note
   that the engine did not produce is flagged and must be removed or traced
   before the note is final.

### Report template

One Markdown note per company and date in the vault, at
`Inversión/Análisis/<Company> (<TICKER>) <YYYY-MM-DD>.md`, in Spanish. Each
figure carries its mark: **✓** official XBRL, **P** PDF checked,
**—** not available / not verified.

0. **Ficha:** company, ticker, ISIN, accounting standard, currency and
   units, quote date and source, coverage (official / PDF / gaps /
   restatements), overrides used.
1. **Clasificación de Lynch**, justified.
2. **Contabilidad a 10 años:** income statement, balance sheet and cash-flow
   tables (line items × years).
3. **Métricas a 10 años:** profitability, cash, solidity, per share, and the
   current-price ratios.
4. **Graham:** the criteria table.
5. **Fosos (Dorsey):** the five sources with evidence; conclusion,
   confidence and threats.
6. **Calidad (Buffett, Munger, Fisher):** management and capital
   allocation with data; Fisher's 15 points with evidence or "no lo sé".
7. **Competencia:** competitors and why; comparison table from the engine;
   positioning analysis.
8. **Señales de alerta contables:** profit not turning into cash,
   "underlying" adjustments, restatements, audit qualifications or auditor
   changes, heavy goodwill.
9. **Lo que no sé:** every data gap and every weakly supported judgement,
   in one place.

The engine's JSON for the run is saved next to the note
(`… <YYYY-MM-DD>.json`) so any figure can be traced later.

## Interfaces

CLI (JSON on stdout, human table with `--table`):

```
valor find <name|ticker>
valor fetch <company> --years 10
valor accounts <company> --years 10
valor gaps <company>
valor override <company> <concept> <line_item> --reason "<text>"
valor pdf-import <company> <candidates.json>
valor metrics <company> --years 10
valor graham <company>
valor compare <company> <peer>... 
```

MCP server: the same read operations (`find`, `accounts`, `gaps`,
`metrics`, `graham`, `compare`). Write operations (`fetch`, `override`,
`pdf-import`) are CLI-only in phase 1, so phase 2 can expose a read-only
surface to Hermes.

## Errors

- Network or source failure: the affected years are `missing` with
  `source_unavailable:<detail>`, the run continues, and the Ficha says what
  failed. No silent fallback to another source.
- Company not covered (not an SEC registrant, not in filings.xbrl.org):
  said plainly; competitors outside the covered markets appear in the
  comparison as "not covered" with the reason.
- Rate limits (SEC: 10 requests/s) respected by the adapter, with caching
  so a rerun does not refetch.

## Testing

- **Engine on frozen real data.** Raw SEC and ESEF responses for 4–5 known
  companies (e.g. Apple, Coca-Cola, Inditex, one cyclical) are stored as
  fixtures; normalised line items are asserted against their published
  statements, checked by hand once and recorded in the test.
- **The three PDF checks with seeded failures:** an unbalanced balance
  sheet, a comparative that disagrees, an ESEF overlap that disagrees. Each
  must reject. A gate counts only once it has been seen to reject.
- **Metrics:** each formula tested on hand-computed cases, including the
  `null` propagation and the maintenance-capex clamp.
- **The skill:** one real end-to-end analysis of a US and an EU company,
  reviewed with `expert-witness`, with the number check passing.

## Repository

Private repo `value-analyst` (local at `~/Software/Repos/value-analyst`;
GitHub remote created when Josemi says so). Python, files in English,
commits with the GitHub noreply address.

## Open points for the plan

- **Free quote source** for last close and date (candidates to try: Stooq,
  Yahoo's unofficial endpoints, exchange sites). Decided by a spike in the
  plan; the source and date are always printed.
- Confirm the filings.xbrl.org API shape and coverage for the test
  companies (Inditex, a UK company) before building the adapter.
- Where the official PDF archive is for each test EU company (IR site or
  national OAM, e.g. CNMV), and how far back it goes.
- Exact common-chart line list, finalised from the test companies.
