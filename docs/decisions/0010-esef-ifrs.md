# 0010 — ESEF/UKSEF and IFRS: the register, the mapping, two sources, the frozen data

Date: 2026-10-31 (Plan 5). Number 0009 is kept for the first real US analysis (Plan 4, Task 18).

## Question

How does the engine read companies outside the SEC (spec: «ESEF / UKSEF. The filings.xbrl.org API,
reports in xBRL-JSON») and SEC filers that report under IFRS, with the same guarantees as for US GAAP:
every figure traceable to its fact and document, missing rather than invented?

## Decision

- **One report per fiscal year** from filings.xbrl.org (`valor.esef`): the year is the report's own
  (the latest end among durations of 300 to 400 days, decision 0002: a cumulative period of several
  years is not an annual one), labelled minus one when it ends in January to March; the highest
  re-submission number wins, then the latest upload; the other filings of the year are twins compared on
  every `ifrs-full` figure (as `Decimal`), and a disagreement is a conflict with both values. A report
  with an undimensioned `ifrs-full:Assets` is consolidated; without one it is parent-only if it carries
  the separate member of the consolidated-and-separate axis (`ifrs-full`, whatever prefix the report
  gives the namespace), otherwise untagged: the last two are left out, said. **Limit**: this is a heuristic. A parent-only report that tags a
  balance sheet without that axis is read as consolidated; Task 21 checks, on the three real filings,
  that the report chosen each year is the group's (its revenue is the next report's comparative). The
  register's `error_count` is kept for information only: it plays no part in the choice.
  An ESEF report ranks by its fiscal end (`RawFact.filed`), never by its upload day: a language version
  added years later must not supersede the comparatives of later reports.
- **The IFRS mapping is a second table on the same chart** (`mapping_ifrs.toml`, version 2026.5), used
  for ESEF and for SEC 20-F filers (no longer out of scope). The chart (2026.3) and the US GAAP table do
  not change: no US company needs fetching again.
- **Lines given only in the notes are `note_only` in ESEF years**, never `not_tagged`: some metrics read
  an untagged line as zero, and a depreciation or a lease interest in a note is not zero.
- **A year presented in another currency is `other_currency:<units>`**, never `not_tagged`, and is never
  converted.
- **Extensions keep their evidence**: label, definition and the IFRS anchor of the report package
  (`wider-narrower` arcs), stored with the gap (store migration 4). The anchor is never applied.
- **Two sources** (an ESEF report and a 20-F): the primary is the ESEF report of the home listing unless
  `--primary sec`; a year is taken whole from one source; the primary's years are cross-checked line by
  line (beyond rounding a conflict with both values); the years only the 20-F has are taken in the same
  currency only. The 20-F's basis events reach the analysis. `--primary` without `--sec` is a usage
  error (exit 1): it says which of two sources is primary, and there is only one.
- **IFRS 16 from the tags** (the first balance sheet with a right-of-use asset or an IFRS 16 lease
  liability after one without); **IFRS 15 and IFRS 9 are readings** (`valor basis-reading ifrs15|ifrs9`);
  an IFRS filer reads no ASC 606. The tables of an IFRS filer carry the IFRS notes, never the ASC 606 one.
- **An IFRS 16 lessee that does not tag its lease principal has an unknown FCF**, not a rent-free one.
- **Financial companies outside the SEC** are told by the bank, insurer and property elements of their
  own statements (`data/financial_concepts.toml`); vouchers and client funds are not among them. Only the
  latest balance sheet date is read.
- **GLEIF** resolves an ISIN to its LEI and names an LEI; an ISIN given for an LEI must be one GLEIF links
  to it. `valor find` by ISIN or LEI asks GLEIF and the register only, so it needs no SEC contact (by
  ticker or name it does); when GLEIF holds more candidates than it returned, `find` says `more` and that
  the list is not whole, and `fetch` by an ISIN with several LEIs, or possibly more, is `ambiguous`
  (exit 2). The Ficha's engine table `identity` gives the standard, LEI, ISIN, CIK, the sources and
  their comparison. Of a linked 20-F only the CIK crosses into that table, never its LEI or ISIN, which
  on the twin could belong to another security.
- **filings.xbrl.org and GLEIF get their own User-Agent**, never the SEC contact address; an ESEF fetch
  without `--sec` does not need the SEC contact at all.
- **A source that refuses stops the run**: a `SourceRefused` (HTTP 403 or 429 from the register, GLEIF
  or the SEC) in `find` or `fetch` is not swallowed as «source unavailable» and is never asked again in a
  loop.
- **A second fetch keeps what the first was given**: an ESEF company is fetched again by its LEI or by the
  `--ticker` it was given, and keeps its ticker, ISIN and link to the 20-F, compared again with the 20-F
  as stored (`--sec` fetches the 20-F again, and keeps the primary source unless `--primary` is given;
  `chosen_by` says it was kept). If two stored ESEF companies hold the same ticker, `fetch`
  by that ticker is `ambiguous` (exit 2) and lists them: fetch it by its LEI. The two sources'
  years are paired by their period end, never by their label (a March year end that one source labels one
  year later).
- **Limits kept as they are** (Plan 5, «Lo que este plan deja fuera»): a non-SEC company read as
  financial by its elements has no override (Josemi decides), and an industrial whose captive finance arm
  tags bank elements (e.g. `LoansAndAdvancesToCustomers`) stops as a bank: a known false positive,
  pinned by a test, that needs segment data (phase 3) to tell apart; an SEC filer that tags both `us-gaap`
  and `ifrs-full` is read as US GAAP; the summary of a two-source company is computed again by an ESEF
  fetch, not by a fetch of its 20-F alone; when the `--ticker` of the ESEF company is the SEC ticker,
  after `fetch <LEI> --sec <TICKER>` the ticker is shared by the `lei:` company and the `sec:` one, so
  `accounts` or `metrics` by that ticker answer `ambiguous` (exit 2, clean message); when it is another
  ticker (DGE, but DEO at the SEC), the SEC ticker names the 20-F company alone, with no warning. Either
  way the analysis is asked by the LEI (`sec:<CIK>` asks for the 20-F alone).
- **Two sources, one analysis**: the currency of the figures is that of the primary source. A year the
  primary has only as the comparative of a later report is not its own year: where the other source
  reports it as its own, that source's figures are taken, and the comparative ones are still compared.
  The basis events of the other source take the primary's year labels, by period end. With `--primary
  sec` the analysis reads the 20-F, so `gaps <LEI>` gives `primary_gaps` (`sec:<CIK>`): gaps and
  overrides are resolved there.

## Frozen data

`tools/capture_esef.py` freezes, once and with the network (Plan 5, Task 21), Inditex, Diageo and
Unilever from filings.xbrl.org and GLEIF, and `tools/capture_golden.py` the 20-Fs of Diageo (DEO) and
Unilever (UL) from the SEC. The text facts of the xBRL-JSON, the reports inside the packages and the
layout of the XHTML are dropped; the budget is 3 MB a company. The terms of use of each source, as read on
the day, are written in each `CAPTURED.txt`. The figures the golden tests assert are checked by hand
against the published annual reports in `tests/golden/esef/SOURCES.md`.

### How Task 21 is run (needs the network; Josemi runs it)

Everything below is run from the root of the repository, with the network to filings.xbrl.org,
api.gleif.org and the SEC. If a step says stop, tell Josemi: a failing golden test is a finding, not
something to work around.

**1. Capture.**

```bash
git pull && .venv/bin/pip install -q -e ".[dev]"
DAY=$(date +%F)
TERMS="filings.xbrl.org: <what its terms say today>; GLEIF: <what its terms say today>"  # replace it whole
.venv/bin/python tools/capture_esef.py INDITEX 549300TTCXZOGZM2EY83 --as-of $DAY --terms "$TERMS"
.venv/bin/python tools/capture_esef.py DIAGEO 213800ZVIELEA55JMJ32 --as-of $DAY --terms "$TERMS"
.venv/bin/python tools/capture_esef.py UNILEVER 549300MKFYEKVRWML317 --as-of $DAY --terms "$TERMS"
VALOR_SEC_USER_AGENT="Name contact@example" .venv/bin/python tools/capture_golden.py DEO --as-of $DAY
VALOR_SEC_USER_AGENT="Name contact@example" .venv/bin/python tools/capture_golden.py UL --as-of $DAY
du -sh tests/golden/esef/* tests/golden/DEO tests/golden/UL
```

- `capture_esef.py NAME LEI --as-of YYYY-MM-DD --terms TEXT [--max-mb 3.0]`: `NAME` is capitals and
  digits, `LEI` a valid LEI; `--terms` is refused when empty or when it keeps a `<` or `>`, so the
  placeholder above must be replaced by what the terms of use say that day (if they do not allow
  keeping extracts for tests in a private repository, stop). A capture over `--max-mb` is refused and
  nothing is written. It writes `tests/golden/esef/<NAME>/cache/` and `CAPTURED.txt`.
- `capture_golden.py TICKER [--document REPORT_DATE] [--as-of DATE]` reads the SEC contact from
  `VALOR_SEC_USER_AGENT` (or `sec_user_agent` in the config file); it keeps filings since 2017
  (`MIN_YEAR`). `--document` is not needed for DEO and UL. If the SEC gives no 20-F of Diageo or
  Unilever with years from 2019 in `companyfacts`, stop: without it there is no IFRS 16 adoption year
  to prove, and the test is not lowered.
- A line `FINDING:` in the output (trimming changes what the engine reads) or «no consolidated report to
  freeze» means stop: it is a finding of the reader or of the trimming, to be reproduced by a seeded
  test.
- Expected: `captured <NAME>: <n> bytes ...` for each, none over 3 MB (under 12 MB new in total), and
  the fiscal years in each `CAPTURED.txt` (Inditex 2020 to 2025, Diageo 2022 to 2026, Unilever 2021 to
  2025, as in decision 0002, or more).

**2. Run the ESEF golden tests on the data, and print the note-only table.**

```bash
VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider tests/test_esef_golden.py
VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider -s tests/test_esef_golden.py -k measured
```

All pass except `test_the_hand_checked_figures_are_the_engines`, which fails until `SOURCES.md` has
at least 8 rows per company (`MIN_CHECKED`): that failure is expected, not a finding. Any other failure
is a finding. The second command needs `-s`: the test prints, for each company and its two latest
years, the maintenance capex, FCF, EBIT without leases, ROIC with leases and interest cover, with their
value or why they have none (e.g. `missing_input:dep_ppe@...(note_only)`). That table goes into the
section below. Also check that the report chosen each year is the group's: in `valor fetch` (step 3),
`reports` gives each year's report, and no `revenue` of `valor accounts` for those years may read
`restated` with a difference that is not a published restatement (a parent-only report would give very
different revenue from the next report's comparative).

**3. Hand-check the figures against the published annual reports.**

For each company and its two latest years, at least these eight lines: `revenue`, `ebit`,
`net_profit_attrib`, `total_assets`, `total_equity`, `cfo`, `capex_ppe` and `lease_principal_paid` (or
`cash` if the company does not tag it). The engine's value comes from an offline run on the frozen
data, with an empty `HOME` so no local configuration is read:

```bash
rm -rf /tmp/esef-check && mkdir -p /tmp/esef-check && cp -r tests/golden/esef/INDITEX/cache /tmp/esef-check/cache
export HOME=$(mktemp -d) VALOR_DATA_DIR=/tmp/esef-check VALOR_OFFLINE=1
.venv/bin/valor fetch 549300TTCXZOGZM2EY83 && .venv/bin/valor accounts 549300TTCXZOGZM2EY83 --years 2 --table
```

Same for the other two in a fresh terminal, with their own folder; for Diageo also
`cp -r tests/golden/DEO/cache/. /tmp/esef-check/cache/` and for Unilever
`cp -r tests/golden/UL/cache/. /tmp/esef-check/cache/` (their 20-F data). Find each figure in the
consolidated statement of the published annual report (the PDF), note the page and the printed row,
and add a row to `tests/golden/esef/SOURCES.md`:
`| INDITEX | revenue | 2025 | 39864 | <fxo_id> | <page> | <printed row> |` (millions, with the sign
the engine stores a payment with: negative). If the engine and the report differ, do not write the
engine's value: it is a finding. A figure of `SOURCES.md` is never changed to make the engine pass.

**4. The whole suite with both gates.**

```bash
VALOR_REQUIRE_GOLDEN=1 VALOR_REQUIRE_ESEF_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q --extend-exclude .handoff .
```

Expected: no `failed`, ruff with no output.

**5. The mutation rows `p5-21`.** Append these two rows, verbatim, to the end of
`tools/mutations.toml`, after a blank line:

```toml
[[mutation]]
task = "p5-21"
file = "src/valor/data/mapping_ifrs.toml"
old = 'candidates = [{ concept = "Revenue" }, { concept = "RevenueFromContractsWithCustomers", judgement = true }]'
new = 'candidates = [{ concept = "RevenueFromContractsWithCustomers", judgement = true }]'
tests = ["tests/test_esef_golden.py"]
note = "the revenue of the real ESEF reports is read from the IFRS 15 breakdown, not the face line"

[[mutation]]
task = "p5-21"
file = "src/valor/esef/report.py"
old = "    return end.year - 1 if end.month <= 3 else end.year"
new = "    return end.year"
tests = ["tests/test_esef_golden.py"]
note = "Inditex's real years are labelled one year late"
```

Each `old` must occur exactly once in its file (it
does today). Then:

```bash
VALOR_REQUIRE_ESEF_GOLDEN=1 PYTHONDONTWRITEBYTECODE=1 .venv/bin/python -u tools/mutate.py --task p5-21
```

Expected: 2 lines `KILLED`. (The second `old` repeats one of `p5-3` with other tests: `mutate.py` treats
them as different rows.)

**6. Record and commit.** In this decision, «Frozen data», write the capture day, the terms as read,
the size of each company, the years each gave, and each finding with the test that fixes it; in «What
the note-only lines leave unknown», the table printed in step 2 and that the report chosen each year is
the group's. Then stage by name:

```bash
git add tests/golden/esef tests/golden/DEO tests/golden/UL docs/decisions/0010-esef-ifrs.md tools/mutations.toml
```

Never commit the hidden `.capture-*` directories (see R2): `git add tests/golden/esef` would take one
in, so run `ls -a tests/golden/esef/*/` first and delete any. Never commit `__pycache__` or bytecode
either, and check `git status` before committing. Commit message:
`test(golden): frozen ESEF data of Inditex, Diageo and Unilever, hand-checked`.

- **R2**: if a capture is killed with SIGKILL, a hidden `.capture-*` directory stays beside the fixture
  (`tests/golden/esef/<NAME>/.capture-*`). Delete it by hand.
- **R1**: if the restore itself fails after a failed swap, the previous capture can be lost from the
  working tree; the committed one is still in git.

## What the note-only lines leave unknown

A depreciation of PP&E (`dep_ppe`) or a lease interest given only in the notes is `note_only`, and the
metrics that need it are unknown in those years, said with that reason, never computed without it: the
maintenance capex and so the FCF, the EBIT without leases, the ROIC with leases and the interest cover.
Task 21 records here, for Inditex, Diageo and Unilever and their two latest years, which of them are
known and which unknown and why (the table `test_the_metrics_a_note_only_line_leaves_unknown_are_measured`
prints, see step 2 above). Whether to read those lines from the notes, or to take the floor from the
total amortisation, is for Josemi to decide with Plan 6; nothing here promises it.

## Residuals accepted during implementation

- Unrelated malformed XML in a taxonomy package rejects the whole package; English label ranking and
  duplicate anchors are taken as they come (Task 5).
- A GLEIF record whose `attributes` is not a dict would raise `AttributeError`; the API never sends it
  (Task 6).
- The lxml error path of the inline reader is unchanged (Task 11, low).
- `report-tables` has no end-to-end test of `basis["readings"]` (Task 9, low).
- One mutant of Task 16 (`NO_FILING_FOR_YEAR` in the identity table) cannot be reached through the CLI
  and is covered by a stub test.

## Changes in later plans

- Plan 6 (PDF import), to be decided by Josemi with that plan: whether the note-only lines of ESEF
  years can be read from the PDF annual report through its checks, the years before ESEF of a company
  without a 20-F, and check 3 (ESEF overlap) against the comparative of the first ESEF report.
- Plan 7: the first real European analysis by this path (its fixtures are captured there, never here); the
  shares outstanding and the quote of a European share (no cover count in ESEF; Alpha Vantage gives US
  symbols only).
- The scan of the XBRL instance of SEC filings before inline XBRL stays a gap (`no_inline_xbrl`).
