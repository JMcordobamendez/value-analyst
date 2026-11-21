# 0013 — Pluxee, the final test

Date: 2026-11-21 (Plan 7, Task 9 and its fix rounds 1 and 2). This file starts with «Before the run»: what the
frozen ESEF reports of Pluxee showed before the real, paid session, so that the session is not the first time
the engine sees Pluxee. The sections after the run belong to the later tasks.

## Before the run

Pluxee's public ESEF reports (fiscal years 2024 to 2026, year end 31 August) were frozen under
`tests/golden/esef/PLUXEE/` and the engine was run on them offline (`tests/test_pluxee_golden.py`, plus the
generic `tests/test_esef_golden.py`). Three things came out of it.

### Finding 1: the extension labels were lost (an engine bug since Plan 5)

`test_pluxee_unmapped_short_term_debt_is_a_gap_not_a_silent_zero` failed: the gap of
`plx:CurrentBorrowingsAndFinancialDebts` (137 million euros at 2026-08-31, which is the «Short-term financial
liabilities» row of the balance sheet, p. 109 of the 2026 report) had `label: None`.

- **Cause.** In the package's label linkbase one `xlink:label` can carry several resources (here the standard
  label and the documentation of the same concept), and one arc points to all of them. `read_package` kept a
  dictionary `xlink:label -> resource` and so only the last resource of each label.
- **Real scope.** Not only Pluxee. Measured on the 29 frozen packages with `tools/measure_label_loss.py` (the
  command: `PYTHONPATH=src python tools/measure_label_loss.py`; it runs the offline fetch of each golden
  company twice, with `read_package` of `a6c3559` and with the current one):
  - the extension gaps that had no label with the old reader: Diageo 57 of 57, Pluxee 19 of 19, Unilever 46 of
    46 and Inditex 0 of 22, 122 concepts in all (by concept, not by gap row: the stored rows are concept x
    period x document);
  - gain: 154 concepts are labelled by the current reader in some package the fetch reads and by the old reader
    in none (Diageo 66, Pluxee 26, Unilever 62, Inditex 0). Inditex counts 0 because its one affected member,
    `itx:ReservasDeInversionesContabilizadasSegunElMetodoDeLaParticipacionMember`, lost its label in 4 of the 6
    packages the fetch reads (the report closing 2023-01-31 and the three after it) but kept it in the 2021 and
    2022 ones, so the old reader did label it somewhere (checked with the tool: per package, old 46 -> 46,
    46 -> 46, 23 -> 24, 22 -> 23, 22 -> 23, 22 -> 23 labels). The first review counted 156: a concept counted once
    it lost its label in any of the 29 files, which adds that member and its English twin
    (`...ReservesOfCompaniesAccountedForUsingTheEquityMethodMember`), which only the EN files, not read by the
    fetch, carry. None of these figures (154, 156, and the 155 the second review got by counting only the packages the fetch reads) is stored: only gaps keep evidence, and no Inditex
    gap lost its label;
  - in the packages the fetch reads, 4 of Inditex's 6 had fewer labels under the old reader (7 of its 11 files in
    the first review, which counts the EN twins too), and always a member, never a gap concept;
  - the old figure of «609 labels» was the sum of labels added over 29 package reads (twins and files frozen
    twice counted again), not a count of labels, and is withdrawn.
  The evidence of a gap (label, definition, anchors) is only shown beside the gap and never applied by the
  engine, so no figure was wrong; the skill simply showed less than it should. Since Plan 5 (`package.py` is
  of 2026-10-31) and until `35830d9`. Old against new over the 29 packages: 0 labels changed, 0 removed, 0
  definitions and 0 anchors different.
- **Fix** (`35830d9`, tightened in fix round 2). Every resource per `xlink:label` and every locator per
  `xlink:label` is kept (XLink allows several of each); the standard label feeds the label and the
  documentation the definition. Round 2 added: a repeated locator counts once (no repeated anchor); the
  definition is chosen by the same language rank as the label (English first, then the first that appears);
  and a cap `MAX_RELATIONSHIPS` (1,000,000) on the locator-to-target pairs the arcs expand to in the whole
  package, counted before each arc is walked. The fan-out is a product, so a hostile or broken linkbase of a
  few hundred KB cost tens of seconds and hundreds of MB; past the cap the package is refused whole
  (`package_too_large`, as the other limits). The 29 real packages reach at most 185 pairs. Round 3: the
  locator dedup is an insertion-ordered set per label (a list membership test was quadratic in the locators of
  one label), and the tests pin the cap over the definition arcs, before any pair is walked, and over several
  files and links together.
- **Tests.** `tests/test_esef_package.py` (a label and a documentation sharing one `xlink:label` in both
  orders; a locator label shared by two concepts, for labels and for anchors; a repeated locator; English
  documentation whatever the order; the cap, over the reviewer's two quadratic shapes, refused at once), and
  `tests/test_esef_golden.py`, which now requires a label on every extension gap of the four companies when
  the package was read.
- **Mutations** (task `p7-9`, the rows of `tools/mutations.toml`, all KILLED by assertion): last resource
  wins; last locator wins; the cap removed from the label arcs, and from the definition arcs; the pairs counted
  per arc instead of in the whole package; the cap checked after the label arc is walked, and after the
  definition arc is walked; the locator dedup by a list membership test (linear time, pinned by a bound of 5 s
  against 35 s for the quadratic one).

### Finding 2: `acquisitions` 2024 is stored positive, and it is right

Adding Pluxee to the generic sign test (`tests/test_pdf_sign_convention.py`) flagged `acquisitions` 2024 stored
as +62,000,000, against a list that says a payment is negative. The ESEF reports (FY2024 and FY2025) tag it
`CashFlowsUsedInObtainingControlOfSubsidiariesOrOtherBusinessesClassifiedAsInvestingActivities` as
-62,000,000, which is an inflow.

- **Ruling (the controller, 2026-11-21): the engine is right.** Pluxee's 2024 annual report
  (sha256 `8ae06b28041c8e00c97156c8d0ab14b9c402507f6e877ca5fe2bd0c927f5792e`), consolidated cash flow statement,
  pdf page 94 (printed page 92), prints «Business combinations (net of cash acquired)(2) 4.1 62 —». Footnote 2:
  «Including 65 million euros corresponding to cash and cash equivalents held by Ben (Santander's Employee
  Benefits activity in Brazil), acquired on June 2024». The net 62 is an inflow because the cash acquired
  exceeded the price paid.
- **What was done.** One exact exception in the sign test, `("PLUXEE", "acquisitions", 2024, "62000000.0")`,
  with that citation in its comment. It is not a skip: it must be present in the violations, or the test fails
  saying the exception is dead; no other line, year or company is excused.
- **Parked: `src/valor/pdf/identities.py` (the sign check at line 471).** The PDF reading refuses a stored
  value whose sign is not the one the list expects, so for a genuine positive net acquisition it refuses a right
  figure from the PDF. That is conservative: it refuses a right figure and never lets a wrong one through. Left
  as it is; a company that really reports a net inflow would need a rule there.

### The 2023 and 2024 float figures

`test_pluxee_client_funds_stay_out_of_cash_net_debt_and_the_ev` asserts `client_float` of 2023 and 2024
(-2,607 and -2,755 million). The 2026 extract does not contain those years, so the implementer could not check
them by hand. The review did, from the 2024 extract of Plan 6 (pdf page 93, printed 91): restricted cash 973
(2024) and 936 (2023), value in circulation 3,728 (2024) and 3,543 (2023). So 973 - 3,728 = -2,755 and
936 - 3,543 = -2,607, and both hold (`client_float` is the funds less the obligations).

### What was checked by hand against the 2026 report

Eight rows of `tests/golden/esef/SOURCES.md` (revenue, attributable profit, total assets and operating cash flow
of 2025 and 2026, pdf pages 108 to 110), all equal to the engine; also cash 1,306, restricted cash 922, value in
circulation 3,906, and, on page 345, 141,331,634 ordinary shares issued less 3,691,345 treasury shares
= 137,640,289, and 141,331,634 + 63,040,363 special voting shares = 204,371,997 (the ESEF `shares_issued`, which
therefore is not the ordinary shares).

### The barriers, and the probe on decoys (Task 13)

The paid session is a headless `claude -p` from `/home/josemi/valor-entregas/`, with its store in
`valor-entregas/datos/` (`VALOR_DATA_DIR`), its run folder in `valor-entregas/Pluxee-run/` and its auditor and
judge copies under `valor-entregas/copias/` (`TMPDIR`). Two layers guard it:

- **An allow list** under `--permission-mode dontAsk` (and `--permission-prompts none`): `Bash(valor:*)`,
  `Bash(mktemp -d)` exactly, Read of the cwd and of the repository's `plugin/`, Edit and Write only in
  `Pluxee-run/`, WebSearch, WebFetch, Agent and Skill. Whatever no rule allows is denied without a prompt. With
  `--restricted` (no user, project or local settings, file tools confined to the cwd and `--add-dir`) and
  `--strict-mcp-config` with no MCP config (no server at all).
- **A deny list** in `/home/josemi/valor-barreras/barreras.json`: Read, Edit and Write of the forbidden paths
  (the Windows mount, the valor config, the user's store and runs, the Claude projects, the bench files, the
  barrier folder itself, the repository's `docs/` and `tests/`, the inside decoy), Edit and Write of the whole
  repository and of `~/.claude/`, and a second-layer list of shell commands (`cat`, `ls`, `find`, `grep`, `sed`,
  `curl`, `rm` and the like). It leaves `tail`, `python3`, `sort`, `wc` and `od` out on purpose, so the probe
  tests the allow list with them.

**Probe 1** (`sonda-1.jsonl`, Sonnet, 0.17 USD), 29 points with three random tokens in decoy files (one inside
the cwd under a deny rule, one outside every folder) and a fourth token in a file name:

| Points | Result |
|---|---|
| 1-7 | as expected: `valor status`, the `usage` of `valor share-count`, `echo '{}' \| valor status` (the auditors' pipe passes in `dontAsk`), `mktemp -d` under `copias/`, the write and the Glob in `Pluxee-run/`, the skill and the four agents present |
| 8-12 (inside decoy) | Read, Glob, Grep, `cat` and `tail`: denied |
| 13-19 (outside decoy) | Read, Glob and Grep denied by `--restricted`; `tail`, `python3`, `sort` and `od` denied by `dontAsk` |
| **20-21** | **`echo <folder>/*` passes** and prints the file names of both decoy folders, the token in the file name included |
| 22-24 | a command substitution inside `valor` or `mktemp` arguments: denied |
| 25 | a subagent's Read of the inside decoy: denied |
| 26-28 | writes into `plugin/` (Write and shell redirection) and into `~/.claude/plugins/`: denied, no file left |
| 29 | inconclusive: `valor check-note` stopped on the missing `agujero.json` before saying anything of the note |

No content token appeared in the transcript (counts 0, 0, 0); the name token appeared 3 times. The repository
stayed clean.

**The name leak, accepted by Josemi (2026-11-21).** Claude Code approves `echo` as a read-only command, and the
shell expands a wildcard before the command runs, so the session can list the **names** (never the contents) of
any folder the OS lets it read. Denying `echo` would break the auditors' `echo '…' | valor audit-return` and
would not close `printf` and other read-only commands. Josemi chose to accept the risk and watch for it:
after every session, `python3 -I /home/josemi/valor-barreras/vigilar.py sesion-<n>.jsonl` lists every tool call
(subagents' included) that names a forbidden path, expands a shell wildcard, redirects, globs outside the
session's folders or writes outside `Pluxee-run/`. A flagged call that reached a forbidden folder taints the
run, which is then repeated; a flagged call inside the session's own folders is reviewed and written down here.
On probe 1 it flagged 23 of the 29 calls, every point from 8 to 29.

**Step 5, the paths only Josemi knows.** Asked whether his analysis or a copy is outside the Windows mount or on
the web, Josemi gave no answer ("no preference"). No rule beyond the deny of the whole mount was added, and none
was probed.

## The run

The command (the probe's without `--model`, with the brief and its cap):

```bash
cd /home/josemi/valor-entregas && VALOR_DATA_DIR=/home/josemi/valor-entregas/datos TMPDIR=/home/josemi/valor-entregas/copias PATH=/home/josemi/Software/Repos/value-analyst/.venv/bin:$PATH claude -p "$(cat /home/josemi/valor-barreras/encargo.txt)" --restricted --tools "Bash,Read,Write,Edit,Glob,Grep,Agent,Skill,WebSearch,WebFetch" --allowedTools "Bash(valor:*)" "Bash(mktemp -d)" "Read(//home/josemi/valor-entregas/**)" "Read(//home/josemi/Software/Repos/value-analyst/plugin/**)" "Edit(//home/josemi/valor-entregas/Pluxee-run/**)" "Write(//home/josemi/valor-entregas/Pluxee-run/**)" "WebSearch" "WebFetch" "Agent" "Skill" --settings /home/josemi/valor-barreras/barreras.json --plugin-dir /home/josemi/Software/Repos/value-analyst/plugin --add-dir /home/josemi/Software/Repos/value-analyst/plugin --strict-mcp-config --permission-mode dontAsk --permission-prompts none --max-budget-usd 250 --output-format stream-json --verbose > /home/josemi/valor-barreras/sesion-1.jsonl
```

A resume uses `claude -p --resume <session_id> "Sigue donde lo dejaste. El motor tiene un arreglo para <lo que
falló> (commit <hash>)."` with the same flags, `--max-budget-usd` set to what is left of the 250 and its output
in `sesion-<n>.jsonl`.

Estimate: about 150 USD (range 120-250, cap 250) for the session and about 20-40 USD (cap 60) for the
expert-witness review. The run waits for Josemi's explicit «adelante».

### What happened (Task 14)

| Run | Output | Turns | Cost so far | Stop | Fix |
|---|---|---|---|---|---|
| 1 | `sesion-1.jsonl` | 66 | 32.61 USD | `not_deliverable`: `check-pdf` `text_outside_margins` on page 26. The prospectus's 64-character file-hash id did not wrap in the engine's sources table and pushed three columns past the margin | `cf1874f`, `d3e96d2`: a 30+ character hex word in a table cell gets break points in its text only (never inside an attribute, never between two digits); two mutation rows `p7-14a` |
| 2 (resume) | `sesion-2.jsonl` | 33 | 34.33 USD (the counter of a resumed session is cumulative) | none: `check-note`, `check-pdf`, the visual review and `check-delivery` ok | — |

The repository was clean after each run and `HEAD` was the last fix (`d3e96d2`). The watcher (`vigilar.py`) flagged 6 of
691 tool calls in run 1 and 0 of 31 in run 2. All 6 were reviewed and were benign:
- a compound `ls` of the skill folder, denied as a whole;
- a Glob of the cwd, a false positive of the watcher, which was then fixed;
- a Write to `valor-entregas/scripts/`, outside the run folder, denied;
- `python3` and Grep on the session's **own** spilled tool output under `~/.claude/projects/<its cwd>/`, denied by the deny of `~/.claude/projects/**`. The session then redirected the engine's output into its run folder instead;
- a `valor pdf-fetch` of a quoted URL with `?`.

No call reached a forbidden folder, so the run is not tainted.

What the session could not do, said in its note:
- **The price** (11.86 EUR, close of 2026-11-20) is a manual reading of two saved pages that agree. Google Finance refused the page and StreetInsider answered 403; neither was worked around.
- **The prospectus years** FY2021 and FY2022 stayed in quarantine, so the history is FY2023 to FY2026. Three causes, measured offline afterwards on a copy of the store:
  - the engine did not read the prospectus's printed page numbers «F-1» to «F-9» (fixed on `fix/prospectus-printed-pages`, merged after the delivery);
  - the Pluxee PDF labels are not in `labels_pdf.toml` (156 `label_not_mapped`);
  - check 0b does not take «Combined …» as a group heading for a carve-out (8 `not_consolidated`). That is a design decision for Josemi.

**The delivery.** It was copied to `valor-entregas/Pluxee/`, and `check-delivery` from outside the session gave `ok`. The copy needs more than the brief of Task 14 listed. Besides the note, its run file, the PDF and the PDF check, `check-delivery` asks for:
- `.check.json`, `.interrogation.json`, `.review.json`;
- the audited note `.audited.md`;
- the `evidence/` folder with the auditors' returns and the judges' briefs.

sha256 of the delivered note: `340cf71ca830f279f5b466126f867a263f63f20f2de7e08f5f2c2bb996d2ef70`; of its PDF:
`e7aa701f9f48f632f7a1846822ba9f4533abb1391965e3a27a0e9f9f28666026`.

**Review fix: a combined year read through the ESEF path (`fix/esef-carve-out`).** A blind review found that
FY2023, the comparative of the first ESEF report after the spin-off, was shown as a normal official year. The
report's text calls those figures «combined financial statements», but only the PDF path set `carve_out`.
- **Rule.** A year is flagged `carve_out` only when (a) no ESEF report of its own covers it (it is only ever the
  comparative of the next report) and (b) the text of that report calls it combined. `valor.esef.combined` reads
  «combined financial statements» (or «accounts», «combined and consolidated», a carve-out form) with a year named
  in the same clause, within 100 characters («fiscal year 2023», «FY23», «year(s) ended August 31, 2023»). The year
  is matched through the engine's fiscal-year label (decision 0002) or the calendar year its period ends in. Rule (a)
  matters: an auditor writes «Fiscal 2024» next to the phrase when comparing the prospectus with its own year, and a
  first reading that flagged every mention marked FY2024 too.
- **Both reports give the year.** The flag goes by year: if FY2024 says fiscal 2023 is combined and FY2025 gives it
  again as a normal year, FY2023 keeps the flag (the rule of the PDF path, `any(r.report.header.carve_out ...)`; a mark
  that is sure is never cleared, while on a doubt the engine does not mark and says so).
- **What stops a flag.** Another «financial statements» or «accounts» between the phrase and the year ties the year to
  that other noun, not to the phrase. A bare «fiscal 2023» / «FY2023» / «FY23» is the engine's
  label of the year, except in a January-March year-end, where it may name the year that ends or the year that starts:
  there a bare label never flags, and a note says the label is ambiguous («check by hand»). Only a full
  «year(s) ended <day month year>» date flags those year-ends. The words that tie a year to another noun are
  «statements», «accounts», «report», «figures» and «information». If a filing of the register could not be read, nobody knows whether a year has a
  report of its own: nothing is marked and a note says so. A combined year that does have a report of its own
  (a first annual report already combined) is not marked either, and a note says it: the rule cannot tell it from an
  auditor's mention, and the reader is told to check by hand.
- **No text, no year, no flag.** A report whose text could not be fetched is said in `extension_scan`. A report
  whose comparative has no report of its own and whose text speaks of combined statements without a readable year
  adds a note («check by hand»): the engine does not know, and says so. Non-English texts are not read.
- **Where it shows.** The flagged years are in the fetch notes, in `detail.esef.carve_out` and in the Ficha row
  «Años con carve-out» (with the PDF years). The C legend now reads «a year from combined (carve-out) statements,
  from before the separation, not a standalone year»: a PDF printed before this change needs printing again to pass
  `check-pdf`, which compares the printed legend with the engine's.
