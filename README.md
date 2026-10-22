# value-analyst

Deterministic engine behind a value-investing analysis agent. Phase 1, plan 1: SEC companies
(US GAAP). Every figure comes from an official filing with its provenance; a gap is `missing`
with a reason, never an estimate. The engine gives no price target and no verdict.

## Setup

    python3 -m venv .venv && .venv/bin/pip install -e '.[dev]'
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

JSON on stdout. Exit codes: 0 ok, 1 error, 2 ambiguous company, 3 out of scope. `--years` takes
1 to 100. `VALOR_DEBUG=1` also prints a redacted traceback on stderr for an unexpected failure
(a bug; the expected errors print only their JSON line, and the JSON line stays on stdout). A
second command that writes while another one is writing gets "another valor command is writing;
try again in a moment" (exit 1): run it again.

Marks, as printed beside each figure (`--table` prints a legend of the ones it used):
`✓` official XBRL, `✓!` official but its statement fails an accounting identity, `Q` market data (a quote, a rate, or a figure computed with one; it reads Q! when its statement also fails an identity), `E` estimate
(reserved for later plans: nothing in plan 1 sets it),
`J` judgement (an override, or a judged mapping), `R` restated by a later filing, `G` minorities
gate not checked for the year, `S` per-share basis of a restatement unknown, `N` not re-reported
by the latest filing that presents this year (the line may now be included in another line of that
filing, so a column that adds it to the rest can count it twice, or be tagged under another
concept; the value is kept as the older filing printed it, and `valor gaps` names the filing), `M` average across a change of accounting basis (the opening balance is on the old basis), `—` no value (the reason is in `valor gaps`).

An override is applied by the skill with no approval step: it is active from the next `fetch`, it
outranks the standard mapping, every figure that uses it carries J, the `fetch` report and `valor
gaps` say how many figures each one changed (or why none: a typo in the concept, a range with no
report), `valor gaps` lists each with its justification and `semantic` flag, and `valor override
remove <id>` undoes it (its figures revert to the mapped value, or to `missing:no_mapping` if no
mapped concept is reported).
`fetch` also keeps the figures of 10-Q reports filed after the last annual report, flagged
`interim`, apart from the ten years; nothing is derived or annualised from them yet.

## Tests

    .venv/bin/python -m pytest -q
    VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q    # golden tests on frozen real data must run

Tests never use the network. Frozen real data: `python tools/capture_golden.py AAPL --document
2023-09-30`; every golden figure is traced to its 10-K in `tests/golden/SOURCES.md`
(`python tools/verify_golden_sources.py`).

## Not yet (next plans)

Plan 2: metrics (`missing:insufficient_history`), `valor latest` with LTM and the derived quarter,
quotes and FX, Graham, `compare`, `report-tables` (still SEC only); the quote sources are chosen in
`docs/decisions/0001-quote-sources.md`. Plan 3: `render-note`, `check-note`, web snapshots, the PDF
report. Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
source precedence, non-SEC financial detection. Plan 6: PDF import (including carve-out years) and
EU interim reports. Plan 7: the read-only MCP server, Pluxee as the final test, the blind comparison.
The full list is the roadmap table of `docs/superpowers/plans/2026-10-21-value-analyst-phase1.md`.

Known limits of plan 1: the `N` mark also appears when a filer only changes the concept of a line
and keeps the same value (Coca-Cola's `lt_debt` 2023), and it misses a reclassification when the
newer filing still tags the absorbed concept in a note (the company data do not say which statement
a fact belongs to); a filing presents a year only within its own primary window (two balance dates,
three annual periods), so an anchor tagged in a note for an older date does not count; the split check on cover pages does not see multi-class issuers (GOOGL: two
different counts on one cover is `not_available`) or splits below 3-for-2, and a large buyback or
acquisition can look like a split (the per-share lines then say so instead of guessing); where a
filer reports a wider measure beside the one chosen (Walmart's `Revenues`) the other value is listed
under `also_reported_not_used`, not merged; a mezzanine reported in several parts is modelled by its
first part and the balance identity says `not_checked` instead of failing; operating leases are not
charted; interim figures are stored, not analysed; spelled-out numbers in inline XBRL
(`ixt-sec:numwordsen` and the like) are left unread and listed, never guessed (Apple's 2023 10-K has
one, on an extension concept). `valor gaps` also prints `also_reported_not_used`;
Walmart's measured residuals (lease conflict FY2019, cash-roll gap FY2021–22, no `Liabilities`, no
consolidated net profit) are reported as such and left to Plan 2.

## Decisions and plans

`docs/decisions/` (spike results), `docs/superpowers/specs/` (design), `docs/superpowers/plans/`.
