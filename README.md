# value-analyst

Deterministic engine behind a value-investing analysis agent. Phase 1, plan 1: SEC companies
(US GAAP). Every figure comes from an official filing with its provenance; a gap is `missing`
with a reason, never an estimate. The engine gives no price target and no verdict.

## Setup

    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
    sudo apt install libpango-1.0-0 libpangoft2-1.0-0         # WeasyPrint prints the PDF report with them
    export VALOR_SEC_USER_AGENT="Your Name you@example.com"   # SEC requires a contact; never commit it

Local data (cache, SQLite, filings) lives in `~/.local/share/valor` (`VALOR_DATA_DIR` to change).

## Use

    valor find AAPL
    valor fetch AAPL --years 12
    valor accounts AAPL --years 10 --table
    valor gaps AAPL
    valor override AAPL <concept> <line_item> --from 2019-01-01 --to 2021-12-31 --reason "..." [--semantic] [--sign -1]
    valor override remove <id>
    valor status

    valor fx USD GBP                                    # ECB daily rates, stored (no key needed)
    valor quote AAPL --price 200 --date 2026-10-20 --currency USD --source "Google Finance"   # a price you give, marked manual
    valor metrics AAPL --years 10                       # returns, cash, solidity, growth, per share
    valor graham AAPL                                   # the seven defensive criteria
    valor latest AAPL                                   # quarter, year to date, last twelve months
    valor compare AAPL KO WMT                           # side by side in euros
    valor report-tables AAPL --peers KO WMT             # every table of the report, in Markdown

    valor report-tables AAPL --run notes/AAPL.json      # also writes the run file the next commands read
    valor snapshot https://example.com/page --run notes/AAPL.json --tier B   # store a web source to cite
    valor render-note notes/AAPL.md notes/AAPL.json     # {{valor:...}} references -> the engine's figures
    valor check-note notes/AAPL.md notes/AAPL.json      # every number has an owner; writes AAPL.check.json
    valor render-pdf notes/AAPL.md notes/AAPL.json      # only a note that passed check-note; writes AAPL.pdf
    valor check-pdf notes/AAPL.pdf notes/AAPL.json      # tables whole, summary on pages 1-2; writes AAPL.pdfcheck.json

    valor basis-reading AAPL asc606 --first-year 2018 --method modified_retrospective --document <accession> --section "<section>" --quote "<text>" --reason "<text>"   # a cited reading of ASC 606 (the check is lexical)
    valor own-cash ACME --fiscal-year 2025 --amount 310 --scale millions --pdf annual-report.pdf --page 4 --quote "<the company's own words>" --reason "<where it says so>"   # the cash a client-funds company says is its own; only with client funds that year
    valor own-cash ACME remove <id>                                         # takes it back (it is a judgement of the run and a mandatory question of the interrogation)
    valor audit-copy notes/AAPL.md notes/AAPL.json --out <scratch dir>      # the copy the auditors read, outside the analysis folder
    valor interrogation notes/AAPL.md notes/AAPL.json                       # validates AAPL.interrogation.json, writes section 11 into the run
    valor pdf-pages notes/AAPL.pdf --out <pages dir>                        # one PNG per page and a contact sheet, for the visual review
    valor check-delivery notes/AAPL.md notes/AAPL.json                      # the last gate: what is still missing, by code

`valor quote` without `--price` needs an Alpha Vantage key (`VALOR_ALPHAVANTAGE_KEY`, or a top-level
`alpha_vantage_key` in `~/.config/valor/config.toml`; never print it, and keep the file private with
`chmod 600 ~/.config/valor/config.toml`) and covers US tickers of one
to five letters. The price is the **close of the last completed session** with its date (from the
daily series, whose default `outputsize` is compact; if the free plan refuses that endpoint, the
previous close of the quote endpoint, said in the notes), never the intraday price. A single source is `single_source`
at most and gives no quote: read the close of that date on an **independent** source (Google
Finance or your broker) and give it with `--price`, `--date`, `--currency` and `--source`; the
quote is what you typed, if it is within 1 % of Alpha Vantage's close for the same date and
currency (a quote typed with another date or currency, or with no Alpha Vantage figure stored, is
also stored as `manual`, uncompared, and the hint says it is not a confirmed quote). The hint does
not repeat Alpha Vantage's figure, so that confirming is not copying; the JSON result does carry it,
in `quote.detail.sources`.
Whether the free plan serves the daily series has not been confirmed with a real free key: the
first live `valor quote` settles it. The data is for personal use only and nothing it returns is
published. Any ticker that is not one to five capital letters (Spanish, French, Dutch, British or
German listings, `BRK-B`) has no quote (`quote: null`; with a key the reason is
`symbol_not_mapped`): market ratios say `missing_input:price`, they are never filled in.

Own cash (plan 8). `valor own-cash` stores the part of a client-funds company's cash that the company itself says
is its own, cited to a page of a stored PDF and checked literally (the page has a text layer, each quotation is on
the page, the amount is printed in a quotation), like `valor share-count` does for the share count of an ESEF
company. It is only accepted for a company that has client funds in that fiscal year, one per company and year
(`remove` first to replace it), and it is a judgement of the note: the tables show the net debt, the EV and the FCF
yields in both bases, «(solo caja propia)» (first) and «(toda la caja)» (the engine's); the key figures of the
first page and the prose of the summary use own cash in the rows that depend on the cash. It adds the table
`own_cash`:
**the store is schema version 7, and a `valor` from before plan 8 refuses it** («schema version 7 but this valor
only knows 6»), so every program that reads the same data folder (the skill, `valor-mcp`) has to be the same
version; a dated copy of the data folder before the first write by the new engine is the way back. The read-only MCP
server does not expose `own-cash`, as it does not expose `share-count`.

The report. A note is Markdown with the engine's figures written as `{{valor:<line_or_metric>:<FY>}}`
(or `{{valor:<id>}}` for a figure of today) and its tables as `{{valor-table:<name>}}`; `render-note`
turns them into anchors `<!--valor:ID@YEAR-->text<!--/valor-->` and the tables of the run, and
`check-note` finds every number that has no owner (an engine figure, a quotation checked against the
stored text of the filing or snapshot it cites with `«...» [cita: <document>, <place>]`, a figure of a
sentence marked `[externa, no verificada: <URL>]`, a date, a page, a year) and every figure typed in by
hand, or with a sign typed against an engine figure (`anchor_signed`). The run file `report-tables --run` writes (`valor-run/1`)
holds what the checks compare with, so none of these commands needs the database or the network.
A note cannot go without the key figures (`summary_figures`) or, when the run has any, the list of
overrides (`overrides`, the judgements the figures were read with). After upgrading from an earlier
version run `valor fetch` again: a derived figure now records the concepts of its components, and a
store downloaded before cannot tell that the basis of a quarterly figure changed.
`render-pdf` prints the note with WeasyPrint only if it is the one `check-note` passed (errors
`note_not_checked`, `note_changed_since_check`, `run_changed_since_check`): the first section, «Resumen», is the summary (pages
1-2, with the marks legend), the report starts on a new page, a table is never cut across pages, and
tables of eight columns or more go on landscape pages. `check-pdf` reads the PDF back (invisible
markers, fonts, margins, footer) and lists what is wrong by `code`; any finding is exit code 1. See
`docs/decisions/0007-pdf-report-contract.md`.

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope. `--years` takes
1 to 100. `VALOR_DEBUG=1` also prints a redacted traceback on stderr for an unexpected failure
(a bug; the expected errors print only their JSON line, and the JSON line stays on stdout). A
second command that writes while another one is writing gets "another valor command is writing;
try again in a moment" (exit 1): run it again.

Marks, as printed beside each figure (`--table` prints a legend of the ones it used):
`✓` official XBRL, `✓!` official but its statement fails an accounting identity, `Q` market data (a quote, a rate, or a figure computed with one; it reads Q! when its statement also fails an identity), `P` a PDF figure that passed every check, `P½` a PDF figure one check could not look at (no overlap with ESEF to compare, or an interim report), `P¹` a PDF figure read once (no later report confirms it yet; after a Q the state stays: QP½), `E` estimate
(reserved for later plans: nothing in plan 1 sets it),
`J` judgement (an override, or a judged mapping), `I` read in a picture of the report by two blind automatic readers (there is no text to check it with), `R` restated by a later filing, `G` minorities
gate not checked for the year, `S` per-share basis of a restatement unknown, `N` not re-reported
by the latest filing that presents this year (the line may now be included in another line of that
filing, so a column that adds it to the rest can count it twice, or be tagged under another
concept; the value is kept as the older filing printed it, and `valor gaps` names the filing), `M` average across a change of accounting basis (the opening balance is on the old basis), `C` a carve-out year (combined statements of a prospectus, not a standalone report), `—` no value (the reason is in `valor gaps`).

An override is applied by the skill with no approval step: it is active from the next `fetch`, it
outranks the standard mapping, every figure that uses it carries J, the `fetch` report and `valor
gaps` say how many figures each one changed (or why none: a typo in the concept, a range with no
report), `valor gaps` lists each with its justification and `semantic` flag, and `valor override
remove <id>` undoes it (its figures revert to the mapped value, or to `missing:no_mapping` if no
mapped concept is reported).
`fetch` also keeps the figures of 10-Q reports filed after the last annual report, flagged
`interim`, apart from the ten years; `valor latest` derives the quarter as the nine months less the
six (on the same basis only), adds up the last twelve months, and nothing is ever annualised.

## The skill

The analysis is run by a Claude Code skill shipped in this repository as a plugin. Install it once, with
user scope:

    claude plugin marketplace add ~/Software/Repos/value-analyst
    claude plugin install value-analyst@value-analyst --scope user

(inside a session: `/plugin marketplace add …` and `/plugin install value-analyst@value-analyst`). The
live steps (installation check, `valor` on the `PATH`, the bench with models, the first real analysis) are
Task 18 of `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md`; nothing here has been run on
a machine with Claude Code yet.

### European property companies

An ESEF company that owns property (Merlin), or that builds homes and also rents (Grupo Insur), has its own kind:
`valor fetch` tells it by the balance, or `--kind developer --also property_owner` sets it. Its first page shows the
value of the property, its debt over that value and what the rents pay, and no FCF yield or ROCE. The engine computes
an FFO from the profit, without appraisals or sales and without their tax and minorities, and sets it beside the EPRA
Earnings and the company's own; an owner that does not develop has it on the first page too. The figures
the tags do not carry are recorded from the page of the accounts with `valor printed-measure`, each with its
quotation. US property companies, pure developers and comparisons between them are later phases
(`docs/decisions/0017-kinds-of-company-and-recorded-measures.md`).

The skill and its auditors call `valor`, so it must be on the `PATH` of the Claude Code session: start
Claude Code with `export PATH=~/Software/Repos/value-analyst/.venv/bin:$PATH` (or install the engine with
`pipx install -e ~/Software/Repos/value-analyst`); the skill checks it first with `valor status`.

Then ask Claude Code to analyse a company («analiza <empresa>»). The skill follows the ten steps of the
spec (`plugin/skills/value-analyst/SKILL.md`), uses only the commands, options and fields of
`plugin/skills/value-analyst/contract.toml`, writes the note from `templates/note.md`, interrogates it with
three auditors on three models and a judge (`plugin/agents/`), and delivers only when `valor
check-delivery` passes. The bench of the interrogation is `tools/eval_interrogation.py`
(`evals/interrogation/README.md`).

## MCP server (read-only)

`valor-mcp --root <folder>` serves the read operations of the engine over stdio, for an agent that cannot run
code (Hermes, phase 2). It reads the store the command line already filled (`VALOR_DATA_DIR` or the config
file) and never fetches, overrides or imports. `--root` is required: notes and run files are paths inside it,
and nothing outside it is written. It needs the `mcp` extra (`pip install -e ".[mcp]"`). A startup error (an
empty, missing, unreadable or overlapping root, or a bad configuration) goes to stderr with exit code 1; a
missing `--root` is a usage error with exit code 2. Stdout is the protocol.
The tools are `status`, `find`, `accounts`, `gaps`, `metrics`, `latest`, `graham`, `compare`,
`report_tables`, `render_note` and `check_note`; see `docs/decisions/0012-mcp-server.md`.

```json
{"mcpServers": {"valor": {"command": ".venv/bin/valor-mcp", "args": ["--root", "<folder>"]}}}
```

## Tests

    .venv/bin/python -m pytest -q
    VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q    # golden tests on frozen real data must run

Tests never use the network. Frozen real data: `python tools/capture_golden.py AAPL --document
2023-09-30`; every golden figure is traced to its 10-K in `tests/golden/SOURCES.md`
(`python tools/verify_golden_sources.py`). ESEF: `python tools/capture_esef.py INDITEX <LEI> --as-of
<day> --terms "<terms as read>"`; the ESEF golden tests skip without their fixtures, and
`VALOR_REQUIRE_ESEF_GOLDEN=1` makes a missing one fail; their hand-checked figures are in
`tests/golden/esef/SOURCES.md`. PDF: the extracts of the annual reports (Inditex, Nestlé, Diageo) are kept
out of git (`tests/golden/pdf/SOURCES.toml` has their URL and SHA-256, decision 0011); their candidates files
are in git, the PDF golden tests skip without the extracts and `VALOR_REQUIRE_PDF_GOLDEN=1` makes a missing
one fail; their hand-checked figures are in `tests/golden/pdf/SOURCES.md`, where a `pending Josemi` row still
waits for his check against the PDF.

Known limits of plan 5: a line given only in the notes of an ESEF report is `note_only` (plan 6's PDF import
fills it when the figure passes its checks; on the frozen files only Inditex's lease interest of 2023 and 2024
comes in, see «Known limits of plan 6»); an ESEF company has no cover share count, so its market capitalisation is missing
until plan 7; quotes of European shares are given by hand; standard IFRS concepts that no line maps are
not listed as gaps (only extensions are); the IFRS candidate names were written from the IFRS taxonomy and
are proved on the frozen data of Task 21 (Inditex, Diageo and Unilever, captured 2026-11-02, 44 figures
checked by hand). A company outside the SEC whose own statements tag bank, insurer
or property elements is read as financial and stops the analysis; an industrial with a captive finance arm
that tags bank elements is a known false positive, with no override. `--primary` needs `--sec` (otherwise
a usage error, exit 1), and a ticker held by two ESEF companies is `ambiguous` at `fetch`: use the LEI.
When the `--ticker` of an ESEF company is the SEC ticker, `fetch <LEI> --sec <TICKER>` makes the ticker
shared by the ESEF company and its 20-F, so `accounts` and `metrics` by that ticker answer `ambiguous`
(exit 2). When it is another ticker (DGE for Diageo, DEO at the SEC), the SEC ticker names the 20-F
company alone and answers without a warning: ask by the LEI, which carries both sources. A second
`fetch --sec` keeps the primary source chosen before unless `--primary` is given. With `--primary sec`
the analysis reads the 20-F, so `gaps <LEI>` says in `primary_gaps` where its gaps are (`sec:<CIK>`);
resolve gaps and overrides there.

Known limits of plan 6 (decision 0011, «Findings on the real files»): there is no OCR, so a page with no text
layer (a scan) never passes check 0 and its figures stay quarantined; check 3 vouches for one pre-ESEF year
directly, and a failure there leaves `unverified` only the PDF years of the same layout («by design», the
spec's word: the layout is told by the label and its section); a company with no ESEF report (Nestlé) is
`pdf_checked_partial` at best. Spread pages (two printed pages on one PDF page, Diageo 2025) and notes set
in several columns of text or of figures (Inditex 2019, Diageo's roll-forwards) are not read (Y2, postponed):
their figures are refused, never misread. Check 0b searches its markers in the first 12 rows of a page, not
only in its heading, so a consolidated page is refused as `not_consolidated` when those rows hold a `single`
marker: Nestlé's lease note, whose prose says «on an individual basis», and Diageo 2025's balance-sheet spread,
whose right half (the statement of changes in equity) has a column «…shareholders of the parent company». These
are false refusals, not wrong figures. Nestlé's «Depreciation» is left unmapped: it names the right-of-use and,
very probably, the owned assets' depreciation in two tables of one note. A label printed
with a footnote marker («Other investing activities (a)») is not found on the page unless the candidate cites
it with the marker. An ESEF line that is `not_tagged` (Diageo's lease balances) is never filled from the PDF,
only `note_only` ones. Whether Diageo's margins go on gross or net sales is still Josemi's question: the PDF
changes no margin basis. The Unilever PDF waits for Josemi.

## Not yet (next plans)

Plan 2 is done for SEC companies (metrics, `valor latest`, quotes and FX, Graham, `compare`,
`report-tables`); the quote sources are chosen in `docs/decisions/0001-quote-sources.md`.
Plan 3 is done for SEC companies (`render-note`, `check-note`, web snapshots, quotations checked
against the stored text, the PDF report). Plan 4 (engine and skill) is done: the Claude Code skill (`plugin/`, see "The
skill" below), the judgements of a note and their tiers (rule 7 of `check-note`), the reading of ASC 606
(`valor basis-reading`), the interrogation (`valor audit-copy`, `valor interrogation`), the pages of the
PDF for the visual review (`valor pdf-pages`) and the gate of delivery (`valor check-delivery`); see
`docs/decisions/0008-skill-contract-and-interrogation.md`. The live
bench of the interrogation and the first real US analysis are its Task 18, on a machine with Claude Code
and the network. Plan 5 is done (engine and skill): ESEF/UKSEF from filings.xbrl.org (`valor find`
and `valor fetch` by LEI or ISIN, again also by the `--ticker` it was given; by LEI or ISIN they need
no SEC contact, except `fetch --sec`, and `find` by ISIN says when GLEIF has `more` candidates than it
lists), the IFRS mapping (also for SEC 20-F filers), GLEIF, a 20-F as the
cross-check of an ESEF company (`--sec`, `--primary`), IFRS 16 from the tags and IFRS 15/9 as readings,
financial companies told by their own statements, and the Ficha's `identity` table; see
`docs/decisions/0010-esef-ifrs.md`. Its frozen real data (Task 21) were captured on 2026-11-02. Plan 6 is done (engine and skill, 2026-11-18): PDF
import (`valor pdf-fetch`, `pdf-locate`, `pdf-rasterise`, `pdf-import`, `pdf-recheck`), years before the
primary source, the `note_only` lines, carve-out years and EU interim reports, with checks 0 to 4; see
`docs/decisions/0011-pdf-import.md`. Plan 7 is done (2026-12-05) and closes phase 1: the read-only MCP server (`docs/decisions/0012-mcp-server.md`),
the share count of an ESEF company from its annual report (`valor share-count`) and Pluxee as the final test,
delivered and frozen (`docs/decisions/0013-pluxee-final-test.md`). The blind comparison with Josemi's own
analysis was not made. The first tranche of plan 8 is done (2026-12-09): the key figures fall back to the next best
measure instead of «—», a company that holds client money can have its own cash recorded (`valor own-cash`) and gets
its net debt and EV in both bases, every footnote and every cell reads in plain Spanish (no raw engine code),
identical footnotes are grouped, rows that a short history can never fill leave their table, the note has a technical
annex (template version 2, the legend lists only the marks used), and the summary has its «Dos lecturas»; see
`docs/decisions/0014-readable-note.md`. On the paid Pluxee note of 2026-12-09, 9 of 11 key figures are still «—» for
want of data (no price, the short-term debt override withdrawn, a short history), so the «at most 3» criterion is
not met there. Plan 9 is done too (2026-12-09): the headline cash figure of every table,
key figure, yield and comparison is now the «FCF normalizado» (`fcf_normalised`), a figure per year built from the
consolidated net profit (`docs/decisions/0015-normalised-fcf.md`); the mean of five years is no longer called
normalised and is `fcf_cash_means`, and the former cash figure stays beside it as «FCF de caja». A company stored
before it needs `valor fetch` again (and `valor pdf-recheck` where it has PDF figures): the chart is at version
2026.4, so a stored company answers `stale_data` until then. The same holds for the IFRS mapping 2026.12, which
turns borrowings and leases that no line reads into gaps: every stored IFRS company needs `valor fetch` again
(and `valor pdf-recheck` where it has PDF figures). Next is the second tranche of plan 8
(`docs/PENDIENTES.md`, section 5, items 4 to 9).
The full list is the roadmap table of `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.
What is left, in order, and the parked limits: `docs/PENDIENTES.md` (in Spanish).

Known limits of plan 7 (decision 0013): no person has compared a delivered note with an analysis of their own,
so «passes its gates and five blind reviews by models» is all the record supports; the engine's whole-cash figures
still subtract all cash and equivalents, so for a float issuer (Pluxee) the net cash, the EV and their ratios
include float cash that is not the shareholders' (since plan 8 every such label says «(toda la caja)», and the
company's own split can be recorded with `valor own-cash`, and then the first page and the summary use it in the
rows that depend on the cash); a line given only
in the notes (`note_only`) still empties the FCF, the cash conversion and the interest cover, but the summary table
now shows a marked fallback (the simple FCF yields, the interest cover on interest paid) where the engine has one;
the prospectus years of Pluxee (2021, 2022) did not pass the PDF import (labels not in
`labels_pdf.toml`); European quotes are given by hand, and a hand price is not checked against a control
source; peers are compared without stored prices; the MCP server is not deployed, and a `valor` command reads
whatever path it is given (phase 2).

Known limits of plan 1: the `N` mark also appears when a filer only changes the concept of a line
and keeps the same value (Coca-Cola's `lt_debt` 2023 was the example until plan 2 mapped
`LongTermDebtAndCapitalLeaseObligations`; its `other_intangibles` 2023 still carries N, `✓JN`,
pinned in `tests/test_golden_real.py`, because the latest filing no longer tags the concept), and
it misses a reclassification when the
newer filing still tags the absorbed concept in a note (the company data do not say which statement
a fact belongs to); a filing presents a year only within its own primary window (two balance dates,
three annual periods), so an anchor tagged in a note for an older date does not count; the split check on cover pages does not see multi-class issuers (GOOGL: two
different counts on one cover is `not_available`) or splits below 3-for-2, and a large buyback or
acquisition can look like a split (the per-share lines then say so instead of guessing); where a
filer reports a wider measure beside the one chosen (Walmart's `Revenues`) the other value is listed
under `also_reported_not_used`, not merged; a mezzanine reported in several parts is modelled by its
first part and the balance identity says `not_checked` instead of failing; operating leases are not
charted (plan 2 adds the variants "with leases" beside the plain figures, never in place of them);
interim figures are stored, and plan 2 reads them in `valor latest`; spelled-out numbers in inline XBRL
(`ixt-sec:numwordsen` and the like) are left unread and listed, never guessed (Apple's 2023 10-K has
one, on an extension concept). `valor gaps` also prints `also_reported_not_used`;
Walmart's measured residuals (lease conflict FY2019, cash-roll gap FY2021–22, no `Liabilities`, no
consolidated net profit) are reported as such; plan 2 derives its total liabilities (Walmart prints
none), reads its consolidated net profit from `ProfitLoss` (tagged, not derived) and closes the cash
roll with the cash of a disposal group. What is left is the lease conflict of FY2019 and the
identities that have a derived total as an input, which stay `not_checked` because a derived total
never counts as passing a check (`pipeline.py`); the cash roll of the first year (2017) is also
`not_checked`, for lack of an opening balance.

Known limits of plan 2: the chart has 96 lines (89 until plan 9; `tests/test_chart_closure.py` says who reads each
one) and four of them had no US GAAP candidate (plan 5 gave IFRS candidates to two, `amort_other` and
`provisions`; `other_finance_costs` has none in either standard, and `client_funds_obligations` is an
extension in both: an override, plan 7); the interest cover falls back to
the totals of interest that US GAAP tags (`InterestExpenseNonoperating`, `InterestAndDebtExpense`,
mark J) and, since plan 5, to the total finance costs of IFRS (`FinanceCosts`, mark J); the per-share ratios are refused
when the cover share count does not agree with the last annual report (a ratio of 1.4 or more), but
a split after the last filed document, or a smaller one, is not seen; a table whose years cross 2018
carries a note about ASC 606 but the figures are not adjusted (plan 4 adds `valor basis-reading`, a cited reading that sets the basis change; the values stay as filed); the standard deviation of the
stability table is the sample one (n - 1), because 3 to 10 years are a sample of the company's
history; the metrics carry the marks of the figures they are computed from (`R`, `G`, `S`, `N` and
`J` travel; `Q` marks a market figure; `M` an average across a change of accounting basis); the
report tables print Spanish line labels (`data/labels_es.toml`, plan 4); `valor accounts --table` keeps the English ones.

## Decisions and plans

`docs/decisions/` (spike results), `docs/superpowers/specs/` (design), `docs/superpowers/plans/`.
