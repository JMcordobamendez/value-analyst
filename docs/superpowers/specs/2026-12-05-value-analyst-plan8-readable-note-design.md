# value-analyst — Plan 8: a note that can be read (first tranche)

**Date:** 2026-12-05
**Status:** written by the session that ran Plan 7, after reading the two real deliveries whole (Pluxee,
frozen on 2026-11-22, and Golar LNG, 2026-11-06). Josemi asked for it with «mejora lo que hay» and delegates
the decisions. Reviewed on 2026-12-05 by three blind witnesses (Sonnet, Opus, Fable): 19 findings confirmed
against the code, none critical, all taken into this text.
**Parent spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md`. Everything it says still holds
unless this document says otherwise under «Changes to the parent spec».

## Purpose

The two delivered notes pass every gate and are hard to use. Measured on the frozen Pluxee note
(847 lines, 29 pages), with the counting rule of «Acceptance»:

- the key-figures table at the top has 8 rows and 6 of them are «—»;
- the only solvency figure it does give, «Caja neta 0,3x», is contradicted two lines below by the note's own
  prose («sin el float Pluxee tendría deuda neta y no caja neta»), because the engine subtracts cash that
  belongs to the float; the three auditors of the interrogation built their contrary theses on that;
- the tables carry 156 empty cells and 109 footnote lines, of which 83 are raw engine codes
  (`missing_input:dep_ppe@2024(note_only)`, `not_tagged`), mostly one per year for the same cause, and 21
  more name raw line ids («tratada como 0: liquid_investments, …»); raw codes also sit in the «Motivo» column
  of the Graham table and in closing lines (amended 2026-12-09, decision 0014: the counter of `tools/count_note.py`
  gives 137 footnote lines and 89 raw codes on the frozen note, and 109 and 83 were a hand count; the counter's
  figures stand);
- the engine has figures it does not show where they are needed: the «FCF simple» of three of the four years,
  while the FCF, both FCF yields and the cash conversion are empty; the interest paid, while the interest
  cover is empty.

Golar LNG has 4 of 8 key figures empty and no FCF of any kind in any year (its capex is a gap).

The goal of this tranche: **with the same data and the same rules of honesty, the first page gives a figure
wherever the engine has one that the note itself would not disqualify, says in plain Spanish why when it has
none, and shows the debt and the value of a business that holds client money in both bases.** No figure the
engine gives today changes. Filling a row is not the goal: a row that stays «—» with a reason a person can
read is a good row.

## What this tranche does not do

- No price target, no verdict, no multiples on the company's guidance (that touches the «no price target»
  rule and is Josemi's decision).
- No «explicado fácil» output, no table of the company's own measures, no Spanish for the auditors, no
  business profile section, no peers with prices. They are the second tranche (`docs/PENDIENTES.md`,
  section 5, items 4 to 9).
- It does not correct the frozen Pluxee delivery or the Golar one. A new note is a new delivery, in a folder
  of its own.
- It does not change the value, the status, the marks or the reason code (`Val.reason`) of any existing metric.
  Reason codes stay as the engine's vocabulary; what changes is what a table prints.
- It does not exclude a carve-out year from an average (item 9), and it gives no own-cash basis to the ROIC.
  Both are named in `docs/PENDIENTES.md` when this tranche closes.

## Part A — The key figures fall back to the next best measure

### Rule

Each row of `summary_figures` has an ordered list of measures: the preferred one (today's) and its fallbacks.

1. If the preferred measure has a value, it is shown, exactly as today.
2. If the preferred measure is **missing** (status `MISSING`: an input is absent or the stored history is
   shorter than it needs), the table shows the first fallback that has a value and is allowed by rule 4.
3. If the preferred measure is **not meaningful** (status `NOT_MEANINGFUL`: a starting figure that is not
   positive, a denominator that is not positive), there is no fallback. The row shows «—» with that reason in
   Spanish. A measure without meaning is information; a shorter window would hide it.
4. A fallback is not allowed when:
   - it carries the mark C (it starts from, or averages, a year of combined accounts); or
   - it is the single-year ROIC of a company with client funds in that year (its invested capital subtracts
     cash that backs the float).
   The row then shows «—», and its footnote gives the reason of the preferred measure and says which
   fallback was not used and why («el crecimiento a 3 años partiría de 2023, un ejercicio de cuentas
   combinadas»).
5. When the measure shown is a fallback, the row's **label names the measure actually shown** (never the
   preferred one's label) and a footnote says, in Spanish, which preferred measure is missing and why. The
   same footnote names the earlier fallbacks that were refused or not meaningful, with their reason; the
   ones merely missing are not named (the preferred measure's reason already says it). A row in «—» names
   every fallback it did not use, except one that fails for the preferred's own reason in the same years
   (said once, so two rows can share the note); in other years it reads «por el mismo motivo en …».
6. A fallback is a different measure, not an estimate of the preferred one. It keeps its own status and marks.
   Nothing is filled in silently, and `summary_figures` never loses a row.

### The lists

| Row | Preferred (today) | Falls back to |
|---|---|---|
| ROCE medio | mean of the last five years, at least 3 meaningful years | «ROCE (ejercicio N)», the latest year alone |
| ROIC medio | the same | «ROIC (ejercicio N)», the latest year alone (rule 4) |
| Rentabilidad FCF sobre VE ajustado | mean `fcf` of the window / adjusted EV | «Rentabilidad FCF simple sobre VE ajustado»: mean simple FCF of the same window / adjusted EV |
| Rentabilidad FCF sobre VE conservador | mean `fcf_before_leases` / conservative EV | «Rentabilidad FCF simple sobre VE conservador»: mean `fcf_simple_before_leases` / conservative EV |
| Deuda financiera neta / EBIT | as today | no fallback; Part B adds a second row |
| Cobertura de intereses | EBIT / `interest_expense_debt` | «Cobertura de intereses (sobre intereses pagados)» |
| Ventas, CAGR 10 años | `revenue_cagr10` | `revenue_cagr5`, then `revenue_cagr3`, labelled with its own years |
| BPA diluido, CAGR 10 años | `eps_diluted_cagr10` | `eps_diluted_cagr5`, then `eps_diluted_cagr3` |

### New metrics

Engine metrics, with provenance and tests like any other:

- `fcf_simple_before_leases@y` = `cfo − total_capex`.
- `fcf_simple_yield_adjusted_last5`: the window and the EV of today's adjusted yield, over `fcf_simple`. For a
  year in which `leases_inside_debt` holds, that year's flow is `fcf_simple_before_leases` (flag J, note
  `leases_inside_debt`), as `fcf` already does: the adjusted EV must not charge the leases twice.
- `fcf_simple_yield_conservative_last5`: the window and the EV of today's conservative yield, over
  `fcf_simple_before_leases`.
- `interest_cover_paid@y` = EBIT / (−`interest_paid`). `interest_paid` is the cash-flow line, stored as an
  outflow (below zero). Not meaningful when −`interest_paid` is not positive. It carries J always: interest
  paid in cash may include lease interest and capitalised interest, and may be net of interest received
  depending on the filer. `interest_paid` becomes a `metric` line in `tests/test_chart_closure.py`.

### Where the new figures appear

A figure of the summary is always a row of its section:

- `metrics_growth` gains «Ventas, CAGR 3 años» and «BPA, CAGR 3 años» (the metrics exist; the rows do not).
- `metrics_cash` gains «FCF simple antes de arrendamientos».
- `metrics_solidity` shows «Cobertura de intereses (sobre intereses pagados)» as its own row only when
  today's cover has no value in at least one year shown.
- `market` shows the two simple yields below today's yields **only when today's yield has no value** (a
  company with both would show two yields that differ by an estimate, and the estimate is the one the parent
  spec prefers).

### Fixed footnote texts for the fallbacks

Spanish, in the engine, each pinned by a test:

- Simple FCF: it is the operating cash flow less all capital expenditure and the lease principal, with no
  estimate of maintenance capex; and why the engine's FCF is not there (the Part C sentence of its reason).
- **With client funds** (`has_client_funds`), the simple-FCF cells carry, as a footnote of the cell itself, that
  the operating cash flow includes the change in client funds, which is not cash earned. (The frozen note had
  to say it by hand.) Their labels carry the cash basis (Part B).
- Interest paid: it is the cash paid, from the cash-flow statement, and what it may include.
- A CAGR over fewer years: the label says the years.

## Part B — Own cash: the debt and the EV in both bases

### The problem

For a business that holds client money (voucher issuers, payment processors, brokers), the balance sheet's
cash and equivalents include cash that backs obligations to clients and is not restricted by regulation, so it
is not in the client-funds lines the engine already leaves out. The engine subtracts all of it. Pluxee: the
engine's «caja neta» is 80 M EUR; the company's own split says the cash that is not float is 548 M EUR, against
1.226 M EUR of financial debt.

The engine cannot know the split: it is not tagged. The company often publishes it. So it enters like the
share count of an ESEF company: **given by hand, cited to a page of a stored PDF, checked literally, marked
as a judgement, asked about in the interrogation.**

### The input

`valor own-cash TICKER --fiscal-year Y --amount N --scale {units,thousands,millions,billions} --pdf FILE
--page P --quote "…" [--quote "…"] --reason "…" [--url U --published D]`, and
`valor own-cash TICKER remove ID`.

- **Meaning:** the cash that the company itself says is its own, outside client money, at the balance date of
  fiscal year Y, in the reporting currency of that year. The quote must be the company's own statement of
  that figure; the skill never derives the split.
- **Only for a company with client funds** in that year (a client-funds line with a value, mapped or by
  override). Otherwise it is refused (`no_client_funds` (amended 2026-12-09, decision 0014: the code is `own_cash_no_client_funds`, with the module prefix)): this is not a general haircut on cash.
- **The amount** is given exactly as printed, decimals included (`--amount 1.2 --scale billions`), with a dot
  as the decimal separator on the command line. It is not negative.
- **Checks, all literal, as `share-count` does them:** the page has a text layer; each quote occurs on the page
  (1 to 3 quotes, no ellipsis, at least three words each); the amount occurs in one of the quotes as a whole
  number token, with either `.` or `,` as its decimal separator and with or without thousands separators
  (`548` does not match inside `1,548` or `548.3`); the reason is not empty; fiscal year Y is stored for the
  company.
- **One in force per company and fiscal year.** A new one for the same year needs the old one removed.
- **Cross-check, recorded and not blocking:** the amount against the sum of the lines the engine subtracts as
  cash that year. If it is larger, the figure is accepted with the note `own_cash_exceeds_liquid` and that
  note reaches the table: the company counts as its own some asset that the first basis does not subtract.
- **What is stored:** a table `own_cash` (a new schema version, by migration), with the amount as a decimal
  string, the scale, the fiscal year, the PDF's hash, path and page, the quotes, the reason, the cross-check,
  and `removed_at`. With `--url`, the PDF is stored as a document exactly as `share-count` does.

### The second basis

Only for a fiscal year with an own-cash figure in force, the engine computes, next to today's figures and
never instead of them:

- `net_debt_own_cash` = `financial_debt − own_cash`
- `net_debt_own_cash_ebit` = that / EBIT
- `adjusted_ev_own_cash` = market cap + financial debt + minorities + temporary equity − own cash
- `conservative_ev_own_cash` = today's conservative EV with own cash in the place of the cash it subtracts
  (today's formula is `cap + liabilities − client obligations + minorities + temporary equity − cash`: it
  subtracts the same cash as the adjusted one)
- `ev_ebit_own_cash`, and the FCF yield over each of the two own-cash EVs (the engine's FCF, or by Part A the
  simple one).

The EVs are of the latest year only, as every EV. Status `PDF_CHECKED_PARTIAL` and flag J on the own-cash
input, so every figure of the second basis carries `P½J`, with the note `own_cash` (and
`own_cash_exceeds_liquid` when it applies).

### What the tables show

- **Labels say the basis whenever the company has client funds.** Every row of `summary_figures`,
  `metrics_solidity`, `market` and `latest` that is computed with the cash the engine subtracts, or with an
  EV, ends in «(toda la caja)»: net debt, net debt / EBIT (in `metrics_solidity` the row is «Deuda neta /
  EBIT»), net debt plus leases / EBIT, every EV and every multiple and yield over one, and the ROIC. The
  own-cash rows end in «(solo caja propia)». A company without client funds keeps today's labels exactly.
- `summary_figures`: with an own-cash figure for the latest year, the net debt / EBIT row and each of the two
  FCF yield rows are followed by their own-cash twins. That makes up to eleven rows.
- `metrics_solidity`: the two own-cash rows, with a value in the years that have the input.
- `market`: the own-cash EVs, EV / EBIT and yields below their twins, and a line under the table naming the
  source: fiscal year, PDF page, the id of the record, «juicio J» (as the share count's line).
- The Ficha row «Restado del VE como caja» adds the own-cash figure and its source when there is one.
- `compare_*`: one label serves several companies, so labels do not change; a line under the table names the
  companies of the table that have client funds and says that their cash includes client money.
- With client funds and **no** own-cash figure, today's caveat under the tables stays, and adds that
  `valor own-cash` records the company's split if it publishes one.

### The process around it

- Run file: `judgements.own_cash`, one entry per figure in force; its PDF joins the run's documents.
- Interrogation: one mandatory question per own-cash figure, with `valor own-cash … remove` as the
  withdrawal, exactly as for a share count. Audit copies carry the record.
- Skill: when the company has client funds, the analyst looks in the annual report for the company's own split
  between client-related and own cash for the **latest fiscal year** (one figure; an earlier year only when
  the note argues from it). If it is there, records it; if not, says so in «Lo que no sé» and the summary
  warns that the single basis overstates the cash.
- The read-only MCP server does not expose `own-cash` (it writes), like `share-count`.
- Contract: `plugin/skills/value-analyst/contract.toml` gains `[commands.own-cash]` with its error codes, the
  new `check-delivery` code of Part D, and a new version.

## Part C — Tables that can be read

### C1. No raw engine code on the page

**Definition.** A raw code is any token of the engine's vocabulary printed where a person reads: a
`Val.reason`, a note, a line id, a Graham `why`. Today they appear in footnotes
(`missing_input:dep_ppe@2024(note_only)`, `not_tagged`), in «tratada como 0: liquid_investments, …», in the
«Motivo» column of the Graham table (`fails:current_ratio>=2,long_term_debt<=net_current_assets`,
`per_x_pb=39,4`), in closing lines («Investigación y desarrollo (note_only)», «(price_given_by_hand,
price_not_checked)») and in one English sentence («Per-share lines: split check not_available …»). All of
them become Spanish.

**One registry, two levels.** The engine already has `GAP_TEXT`, `JUDGEMENT_TEXT` and `year_ranges` in
`report.py`. They become one registry of reason families, each with:

- a **family sentence**, general, the one the `unknowns` table groups by today («falta una cifra de la que se
  calcula»); and
- a **cell sentence**, built from the code with the Spanish label of the line and the year, for footnotes and
  closing lines:
  - `missing_input:dep_ppe@2024(note_only)` → «falta «Depreciación del inmovilizado material» de 2024: el
    informe solo la da en las notas, sin cifra etiquetada»
  - `insufficient_history:revenue@2016` → «no hay cuentas de 2016: la historia guardada es más corta»
  - `insufficient_history:needs_3_meaningful_years` → «hacen falta al menos 3 años con significado»
  - «tratada como 0: liquid_investments, marketable_current» → the same sentence with the lines' Spanish
    labels.

Every table, the `unknowns` table and `references.caveats` take their text from that registry and nowhere
else. Codes nest (`missing_input:<name>@<year>(<inner reason>)`): the cell sentence translates the inner
reason with the same registry.

**Closure.** The families are listed by hand in the registry. A test scans `src/valor` (by AST) for every
`missing(...)`, `NotMeaningful(...)`, note and Graham `why` whose text is a literal or an f-string with a
literal head, and fails when a head matches no family. Heads built from a constant (`INSUFFICIENT_HISTORY`,
`quote_`, `official_count_`) are resolved in the test explicitly. At run time, a code with no translation is
printed as «motivo del motor: `code`»: information is never dropped, and that text makes the next test fail.

**What keeps the code.** The «Código» column of the `unknowns` tables keeps it, beside its Spanish «Por qué»,
so a reader or a reviewer can still trace a sentence to the engine. Nothing else does.

**The test.** Over every frozen company (`tests/golden/*`) and every table of `report-tables`: outside the
«Código» column, the `sources` table, URLs and document ids, no cell, footnote or closing line contains a
lowercase identifier with an underscore, nor an identifier followed by `:`, `@` or `(`.

### C2. One footnote per cause, not per year

Within a table (or a part of a split table), footnotes that are the same sentence except for the year become
one, with the years in the form `year_ranges` already gives («2023-2026», «2023, 2025-2026»). Every cell of
those years points to that one number.

### C3. Rows that the history can never fill

A row of a `metrics_*` table whose every cell is empty **because the stored history is shorter than the
measure needs** (the `insufficient_history` family) is left out of the table, and one closing line under the
table names the rows left out and why («Sin datos por historia corta (4 ejercicios): …»). `summary_figures`
never loses a row (Part A).

A row that is empty for any other reason (a line only in the notes, a line not tagged) stays, with its
footnote: that absence is information about the company's reporting, not about the calendar.

### C4. The summary table carries only what a decision needs

Under `summary_figures`: its footnotes; the client-funds caveat or the own-cash source line; the
accounting-basis lines (a carve-out year, a change of basis), as today; and **one short price line**: the
price, its date, and, when the quote was given by hand or was not checked against a second source, those
words («precio dado a mano, sin contrastar»). What leaves the summary is the long provenance of the price
(who gave it, when it was confirmed) and the balance date and lag of each EV row; they stay under `market`.

### C5. The legend shows the marks the report uses

`report-tables` adds `legend`: the marks that appear in the run's tables, in the order of `LEGEND_ES`, each
with its Spanish text. It is data for the PDF, not a table of the note: the template does not paste it.

- In a version-2 run (Part D), `render-pdf` prints that legend at the end of the summary, where the full one
  is today, and `check-pdf` requires that line there (`legend_missing`).
- A version-1 run keeps the full fixed legend and today's check, to the letter.
- The version-2 text of `P½` adds «o cifra dada a mano, citada a una página y comprobada literalmente», which
  is what the mark means on a share count and on own cash. The version-1 text is not touched (old PDFs are
  checked against it).

## Part D — The note's order (skill and template)

The engine's checks fix twelve sections in order. This tranche keeps them and adds a thirteenth, **«Anexo
técnico»**, after the interrogation. It holds what a decision does not need on first reading and a reviewer
does: the `unknowns` tables («Lo que no sé: el motor»), the `sources` table and the full price provenance. It
is engine output only, and the rule about passages changed after the interrogation applies to it as to any
section.

- Section 10, «Lo que no sé», keeps the analyst's own list (what matters and is not known) and refers to the
  annex for the engine's.
- The **Resumen** keeps the parent spec's list and its limit of two pages (`summary_too_long`), with these
  changes:
  - it opens with what the company is and how it earns money, in two or three sentences;
  - the key-figures table has 8 rows, up to 11 with an own-cash figure;
  - the line of the Lynch category, the Graham count and the moat conclusion stays, as one line;
  - the auditors' contrary theses become the paragraph **«Dos lecturas»**: the favourable reading in one or
    two sentences, then one line per auditor's contrary thesis as today, each with the fact that would settle
    it. The favourable reading is written **before** the audit copies are made, so it is interrogated like
    the rest; the contrary lines are added after the interrogation, as today. It is a reading, not a
    verdict: the verdict-word check of `check-delivery` covers it, and a test pins that it does;
  - the price sources shorten to the price line of C4;
  - the three unknowns that weigh most, the latest period and the line «Sin precio objetivo ni veredicto: la
    decisión es tuya» stay.
- The skill's writing rules add: the summary's prose never cites a fallback figure without the qualifier of
  its label, and says plainly which key figures are «—».
- **Old notes stay checkable.** The run file records the template version (absent means 1). `check-note`,
  `check-delivery`, `render-pdf` and `check-pdf` treat a run by its version: version 1 is the twelve sections
  and the full legend; version 2 is the thirteen sections and the legend of C5. A run file with an unknown
  version is refused with its own code. The frozen Pluxee delivery and the Golar one must still pass
  `check-delivery` unchanged; a test with a version-1 fixture pins it.

## Changes to the parent spec

- «a missing datum is shown as «—»» stays true for the measure asked; the key-figures table may show a named
  fallback measure in its place (Part A).
- The key-figures table has 8 rows, and up to 11 when an own-cash figure exists (the parent fixes 8).
- The cash subtracted in net debt and the EV stays «all cash and liquid lines»; a second basis with the
  company's own stated split exists when the analyst records it (Part B).
- The summary: «one line per auditor's contrary thesis» becomes «Dos lecturas» (a favourable reading plus the
  same lines); «quote and sources» becomes the short price line; an opening on the business is added. This
  brings forward item 6 of `docs/PENDIENTES.md`, section 5.
- «Lo que no sé» is no longer in one place: the analyst's list stays in section 10 and the engine's goes to
  the annex.
- The marks legend on the summary page lists only the marks the report uses (version 2).
- The note has thirteen sections (Part D).

## Errors

- `own-cash` refuses, with a code and no partial write: no client funds that year; fiscal year not stored;
  page without text; a quote not on the page; the amount not printed in a quote; a second figure for the same
  year; an unknown id on `remove`.
- A reason code with no translation never raises in a report: it prints with its code (C1).
- A run file with an unknown template version is refused by `check-note`, `check-delivery`, `render-pdf` and
  `check-pdf` with its own code (amended 2026-12-09, decision 0014: `template_version_unknown`).

## Testing

- Unit tests for each new metric (values, status, marks, the not-meaningful cases, the sign of
  `interest_paid`, the `leases_inside_debt` year), and for the cascade, row by row: preferred present;
  preferred missing and fallback used; preferred not meaningful and no fallback; fallback with mark C refused;
  single-year ROIC with client funds refused; none.
- The registry: every family, both sentences, nested codes, the closure scan (a fabricated new family makes
  it fail), the run-time «motivo del motor»; the grouping of years; the rows left out and their closing line.
- `own-cash`: the same battery as `share-count` (form, page, quotes, the printed amount at each scale and
  with decimals, the token boundary, one in force, remove, the cross-check note, the store migration from the
  previous schema with real rows, the run judgement, the interrogation question and its withdrawal, the audit
  copy), and the contract test.
- **Frozen real data.** On the Pluxee golden (`tests/golden/esef/PLUXEE`), with the share count and a price
  given in the test: the key-figures table is pinned row by row (which measure each row shows, its label and
  its value, typed from the report and listed in `tests/golden/esef/SOURCES.md`): interest cover on interest
  paid 295 / 46 ≈ 6,4x; the golden carries no year of combined accounts (`carve_out == []`), so both CAGR
  rows show their 3-year fallback (sales 7,4 %, diluted EPS 30,1 %) and rule 4's mark-C refusal is tested on
  a fixture with a combined year; the ROIC row shows the 2026 figure, and «—» by rule 4 once the client-funds
  figures are recorded; with an own-cash figure of 548 built from a fabricated PDF page carrying the
  company's sentence, net debt 678 and 2,3x EBIT. On the SEC goldens (Apple, Coca-Cola, Walmart, Micron):
  each row is pinned as the cascade chooses it (on Apple, Coca-Cola and Walmart the 10-year CAGR rows fall
  back to 5 years, since the stored history is shorter than ten years); Micron pins the
  `leases_inside_debt` flow.
- **No raw codes:** the test of C1 over every frozen company.
- **Versions:** a version-1 note fixture passes `check-note` and `check-delivery`, and its PDF passes
  `check-pdf` with the full legend; the same note declared version 2 fails for the missing section; a
  version-2 PDF with the full legend fails; a favourable reading with a verdict word fails.
- Mutation rows (`p8-N`) for every behaviour above, killed, as in the earlier plans. The whole suite with the
  three golden gates and `ruff` after each task.

## Deployment

The store gains a schema version, and a store written by the new engine is refused by the old one. So:

- nothing of this branch opens a real store before the merge;
- at the merge, the controller copies the real data folder aside first (a dated backup), and the first write
  command migrates it;
- the skill and the read-only MCP server run the same engine, so they move together; the MCP server is
  restarted after the merge.

## Acceptance

Measured by the controller on **copies** of the real data folder (`VALOR_DATA_DIR`): «before» with the Plan 7
engine on one copy, «after» with this branch on another, migrated there, with Pluxee's own-cash figure
recorded only in that copy. Counted by a script in `tools/` with a fixed rule (footnote lines; footnote lines
that are raw codes by the pattern of C1; footnotes naming raw line ids; empty cells), and recorded in decision
0014.

1. Pluxee's key-figures table: rows «—» fall from 6 of 8 to at most 3 (amended 2026-12-09, decision 0014: measured 3 of 11 on 2026-12-07, with a
   price and own cash recorded; the paid note of 2026-12-09 has 9 of 11, for data reasons, and the criterion is
   not met there), and every remaining one says why in
   Spanish. No cell computed with all the cash lacks «(toda la caja)», no fallback carries the mark C, and
   the debt and both yields show both bases.
2. Pluxee's tables: no raw code by the test of C1; the counts are reported against the frozen note's 109
   footnote lines, 83 raw codes, 21 raw line ids and 156 empty cells (amended 2026-12-09, decision 0014: the counter gives 137, 89, 21 and 156
   on the frozen note, and its figures are the ones reported).
3. Golar LNG, measured the same way. No gain is expected in its key figures (its simple FCF lacks the same
   capex; they stay at 4 of 8 (amended 2026-12-09, decision 0014: measured 4 → 3, the ROIC of the 2025 fiscal year as fallback)): the gain is the Spanish reasons and the grouped footnotes.
4. After deployment, a new, paid Pluxee note, written by the skill with the new template and delivered in a
   **folder of its own** (the folder `evidence/` of a delivery has no stem: two deliveries in one folder
   would overwrite each other), passing `check-delivery`. After it, `check-delivery` on the frozen Pluxee
   delivery is run again and must still answer `ok`. Cap: 40 USD, inside the session's 250 USD limit. If the
   cap would be passed, the note is not finished and that is reported.
5. Reading test: a fresh model is given only the first two pages of the new note and answers fixed questions
   (what the company does; whether it has net cash or net debt, and on which basis; which key figures are not
   available and why; what the strongest contrary thesis is and what would settle it). Another fresh model
   answers the same on the frozen note's first two pages. The controller checks both sets of answers against
   the body of each note and records them.

## Open decisions left to Josemi (not blocking)

- Multiples on the company's guidance (second tranche, item 5).
- Whether the own-cash basis should become the headline one for a company with client funds. This tranche
  shows both, the engine's first.
- Whether the line of Lynch, Graham and moat stays in the summary. This tranche keeps it.
