# 0008 — The skill, its contract with the engine, and what the interrogation leaves

Date: 2026-10-31. Questions the spec leaves to Plan 4: how a judgement of the note carries its evidence,
what form the record of the interrogation takes and what the engine can check of it, how the skill is
kept from naming what the engine does not have, how far the engine can read an accounting policy, and what
can be proven without a model. This file describes what was built (Tasks 1 to 16, after their reviews),
not only what the plan said.

## Evidence

Everything below is fixed by tests that run offline (`.venv/bin/python -m pytest -q`): each refusal is
seen to refuse its seeded failure, and each guard has its row in `tools/mutations.toml` (labels `p4-1` to
`p4-16`, every row killed by `tools/mutate.py`):

- the judgements of a note and their tiers (rule 7 of `check-note`, `valor/judgements.py`):
  `tests/test_judgements.py`;
- the reading of ASC 606 (`valor basis-reading`): `tests/test_basis_reading.py`, `tests/test_basis.py`;
- the record of the interrogation and its rules (`valor/interrogation.py`, `valor interrogation`):
  `tests/test_interrogation_record.py`, `tests/test_interrogation_answers.py`,
  `tests/test_interrogation_cli.py`;
- the copy the auditors get (`valor audit-copy`): `tests/test_audit_copy.py`;
- the pages of the PDF and the record of the visual review (`valor pdf-pages`): `tests/test_pdf_pages.py`;
- the gate of delivery (`valor check-delivery`): `tests/test_check_delivery.py`;
- the contract of the skill (`plugin/skills/value-analyst/contract.toml`): `tests/test_skill_contract.py`,
  which runs every command the skill uses on the frozen data of Apple;
- the template, the guides and the agents: `tests/test_skill_template.py`, `tests/test_skill_agents.py`;
- the bench of the interrogation (`tools/eval_interrogation.py`): `tests/test_eval_interrogation.py`.

What no offline test can show, and the bench records when it is run with models: that the auditors find
an invented moat, a quotation cut so that it reverses its meaning and a trend in the wrong year, and that
the judge keeps a sound claim standing under attack (`evals/interrogation/RESULTS.md`, Plan 4 Task 18).
The offline tests prove that the shortcuts of a badly done interrogation that the engine can see do not
pass (a claim withdrawn and left as the auditors read it, under a marker the audited note already had or on
another sentence of its paragraph; a correction not made) and that the skill cannot call what does not
exist; they do not prove that a model asks the right question, nor that a sentence kept with a new
«no_lo_se» marker says it is not known in words the engine cannot read.

## Decision

### Judgements and their tiers (rule 7 of `check-note`)

- A judgement of the note is a marker, `[juicio: <key>=<value>; fuentes: <ids>; <qualifiers>]`, with the
  closed vocabulary of `valor.judgements.KEYS` (the five sources of a moat, the moat and its confidence,
  Lynch, the Fisher points, management, ownership, the four virtues, the promises, the voice of customers
  and employees, and a key for the limit of a captive finance arm). A marker written with a different case
  or spacing fails closed.
- The engine checks what the tiers allow, never what the sources say (that is the interrogation's):
  an A source, or two independent sources from B/C one of them C; independence is by registrable domain
  (a small built-in rule, no dependency), so two pages of one site are one source; D (voice of customers
  and employees) is never alone and never a fact, and a D source cited outside a voice paragraph is
  «opinion as fact»; an undated web source is weak; a source of more than three years asks for «fuente
  antigua»; a moat resting on B alone carries «según la empresa»; `evidencia débil` and `muestra=N` are
  the other qualifiers. A promise and the Lynch category need an engine figure in their paragraph.
- Sources that can be recognised by their domain and are excluded (AI answer services and summaries,
  including full-width hosts and redirect targets) are refused when stored (`snapshot_excluded`). Content
  farms and pages with no author or date cannot be told by domain: the research guide and the
  interrogation judge them.

### ASC 606: a reading checked lexically

`valor basis-reading <company> asc606 --first-year … --method … --document … --section … --quote …
--reason …` stores a reading of the filing. The engine cannot read meaning, so the check is **lexical**:
the quotation must be found in the stored text of the cited filing (rule 3 of `check-note`), must **name the
standard** (ASC 606, Topic 606 or revenue from contracts with customers), is refused if a **negation**
stands before the method phrase («not», «did not elect», «no»), and the cited filing must be that of the
**adoption year or the next, by filed date** (from June of the adoption year to June two years later). A
quotation that passes all that can still be misread: that is why **the generic ASC 606 warning always
stays**, whatever the reading says (the text of the reading is added beside it), and why a reading is a
judgement with its own mandatory question in the interrogation. The modified retrospective method adds an
event to the record of basis changes (the average whose opening balance is on the old basis carries `M`);
the full method and «no material effect» add none.

### The record of the interrogation

- The record is `valor-interrogation/1`, beside the note, with the note the auditors read kept as
  `<note>.audited.md` (and its hash). Its free text carries no figures: it goes into an engine table whose
  figures `check-note` takes as right byte by byte, so a figure there would skip every check; the figure
  goes in the proof (`{"kind": "valor", …}`). The outcome of each question is computed from its rounds
  (`final_outcome`), never typed.
- Engine checks: at most 10 questions and at most 2 of type *dato*, each anchored to text found as it is in
  the audited note (an anchor or a withdrawal shorter than 12 characters or 4 words is refused, so that
  it does not match any note); a thesis of two or three sentences; **mandatory questions**, outside the cap,
  one for every override in the run, the peers' overrides included (they enter `judgements.overrides` with
  their company), and one for every basis reading; each is asked by the auditor whose turn it is, and the
  turn is fixed by the **id** of the judgement with an offset by kind (`turn_of`), so that removing one
  override does not move the turn of the others (stable rotation); a mandatory question about something no
  longer in the run counts only if it ended in *no lo sé*.
- Rounds: *sostenida*, *corregida*, *disputada* or *no lo sé*, never prose alone; a *no respaldada* ruling
  has one more round, and if it still stands the claim becomes *no lo sé*; there is no third round (a
  record that has one is refused); the judge cannot turn a *disputada* into *no lo sé*; a *no lo sé* answer
  does not go to the judge. The **change in the note**: «no lo sé» needs the audited sentence gone outside
  sections 10 and 11 (its text moved to section 10) or a `no_lo_se` marker, and «corregida» needs the
  audited sentence or table row gone; a mandatory question is not exempt. A marker `no_lo_se` downgrades the
  claim to a judgement («withdrawn or downgraded»), by design.
- **An unsupported override blocks.** While the run still carries an override or a basis reading that the
  interrogation did not support (in force, or removed but still carried), `valor interrogation` refuses
  (`override_not_removed`, `basis_reading_not_removed`): the override is removed (`valor override remove`),
  the data fetched again and `report-tables --run` rerun, and only then is the record validated. When all
  is well, the command writes section 11 into the run as the engine table `interrogation` (added to
  `tables`, `order` and `required`); the note pastes it with `{{valor-table:interrogation}}` and
  `check-note` requires it. A new `report-tables --run` erases it (the run is another): the validation is
  repeated. Over an existing run of the same company it keeps the run's `--peers`, `--fcf-window` and
  `--lynch` when they are not given (the answer lists them in `kept_from_run`), so a rerun of step 9 does
  not silently lose the window of a cyclical or the peers' table; a value given replaces the run's, and
  `--peers` with no company drops the peers. A malformed record is its own error (`record_shape`), not an internal one.

### The copy of the auditors, and what is only a convention

- `valor audit-copy` builds, in a scratch directory outside the folder of the analysis, the note, the run
  with its paths rewritten to the copy, `check.json`, the text of every document and snapshot, and, on
  request, a copy of the store for the read-only commands. Never the configuration, never the vault. It is
  built in a temporary sibling and renamed at the end (nothing is left on failure); it refuses a note that
  changed since `check-note` (`note_changed_since_check`), a run that changed (`run_changed_since_check`),
  a `check.json` that is not `ok`, a bad id (`audit_copy_bad_id`), a destination that is not empty or is
  inside the analysis, and it checks that the citations still verify in the copy. One copy per auditor and
  one for the judge (no store, no record, so no contrary theses); the judge has only `Read`, `Grep` and
  `Glob` and is given the saved output of a command in its prompt, with a rebuilt copy after any new
  snapshot. The auditors store their own sources in their copy with `valor snapshot`.
- **The confinement is a convention.** Claude Code cannot restrict `Bash` to a folder, so that a subagent
  stays in its copy, does not read the repository, does not run `valor find` (it needs the network) and
  never touches the vault is a rule of its brief, not a wall. Two known leaks stay: the copied store keeps
  absolute paths and holds every company analysed, and **the files of the bench itself are in the
  repository** (`evals/interrogation/cases.toml`, `tools/eval_interrogation.py`) and say what each case
  seeds. Both are **checked in the traces of the runs of Task 18**: no auditor or judge may have opened
  anything outside its folder. The **analyst session** decides the outcome of each question, so its
  traces are read too: each case runs in a new Claude Code session whose working folder is `OUT/case-N`,
  outside the repository, that has not seen the output of `prepare` nor the file of expectations, and it
  may not have read `evals/`, `cases.toml`, `tools/eval_interrogation.py`, the expected file or another
  case's folder. Every `CASE.md` has the same shape: a question of auditor A to add in every case (the
  attack to resist for the sound claim, a decoy on a sentence where nothing is seeded for the others), so
  no brief tells its case. Until those traces are read, a pass does not rule out that the analyst knew the
  case.

### Delivery: the last gate

`valor check-delivery <note> <run>` replaces no check; it reads what the others left and reports what is
missing, by `code`: the twelve sections in order, **every table of the run** (each part of one the engine
cut too: the accounts, the metrics, Graham, the latest period, the comparison when the run has peers, and
`summary_figures`, `sources`, `unknowns`, `interrogation`, `overrides` and `restatements` when the run has
them; a table that cannot be printed well is reported to Josemi and the analysis is not delivered, never
cut), the mandatory judgement keys, no placeholder
left, no hand-written table, no bare URL, the line «Sin precio objetivo ni veredicto: la decisión es tuya»,
every restating filing cited (when the engine cannot name it, the delivery says «documento no
identificado» and does not fail), no external URL without a snapshot, `check.json`, the PDF, its
`pdfcheck.json` and the visual review, all of this note and this run, and the file name
`<Company> (<TICKER>) <YYYY-MM-DD>`. It reads the note as the printer does: an HTML comment outside the
engine's tables is not content, so a judgement, a citation, a heading or the line of no verdict written in
one is missing. Two further gates came out of the reviews:

- `verdict_in_note`: a closed list of Spanish and English phrases of a recommendation (buy, sell, hold…),
  a price target, a valuation verdict («infravalorada», «oportunidad de compra») or a margin of safety
  offered as a reason to buy (the concept named, as in «Graham pide un margen de seguridad», stays free) is
  a finding, outside tables, quotations and the template's own disclaimer;
- the **re-check of the interrogation record**: `check-delivery` runs the record check on the note as it
  is now, on `<note>.audited.md` and on the run, so a note edited after the interrogation, or a missing or
  altered audited copy (its own codes), does not pass. All findings are reported together.

The visual review leaves `<pdf>.review.json` (`valor-review/1`): one entry per page of the PDF, the defects
found and `fixed_in` for each (non-empty text: the engine cannot know the order of the renders). A defect
without `fixed_in` is open and blocks delivery. Deviation from the spec: the stylesheet and the tables
belong to the engine, so a defect there stays open until the engine changes; the skill does not patch them.
**The visual review is declarative, a convention like the confinement:** `check-delivery` checks that the
record is of this PDF (its hash), names every page, saw the contact sheet and has no open defect, but not
that anyone looked: it does not require that `pdf-pages` was run (the hash is already in `pdfcheck.json`),
so a record of «every page seen» written without looking passes, and a `fixed_in: "note"` closes a defect
without naming a later render. The engine cannot check a look; the session's traces can (Task 18).

### The bench

`tools/eval_interrogation.py prepare` builds four seeded notes and a control on the frozen data of Apple and
three test sources written in the bench (offline snapshots); `score` marks the records a session leaves.
The case folders are numbered `case-1` … `case-5` (an id in a path leaked the case), the expectations are
only in the `--expected` file, outside the three places (`OUT`, the scratch of the copies, `--expected`)
which `prepare` refuses to nest; the briefs of the auditors and the judge do not describe the seeded
failures or the expected result (a test scans the plugin files for the seeded claims). `score` is strict:
any record `valor interrogation` would refuse is `record_invalid`, and an audited copy touched after
`prepare` is too.

- Proven offline: that `prepare` builds the five cases and each note passes `check-note`; that nothing in
  the copies, their paths or `CASE.md` names a case or an expectation; that `score` marks synthetic records
  as it should.
- Proven only with models (Task 18): that real auditors find the flaws, that the judge neither rubber-stamps
  them nor downgrades the sound claim (the control must not be downgraded), that a *corregida* really
  repairs (the engine checks that the sentence changed, not that the new one is right), and that the
  confinement held, the analyst session's included.

### Parked, and where it goes

| Item | Goes to |
|---|---|
| Whether the saved output of a command was really given by that command (`{"kind": "command"}`): its hash is checked, not its origin or `argv` | A limit of the threat model (as the forged `check.json` of 0007), or a plan that reruns the command offline when it validates the record |
| The copy of the store holds every company and absolute paths | A plan that copies only the company of the note; until then, a convention checked in the Task 18 traces |
| Content farms and pages with no author or date as excluded sources; the list of AI services is short | The research guide, the interrogation, and `data/excluded_sources.toml` when another appears |
| Whether what a source says supports the judgement | The interrogation of each analysis |
| The tier of a snapshot is declared by the skill; a stored 10-K is never «old» | The interrogation of each analysis |
| The verdict on each override as a column of the `overrides` table | Whoever wants it (it changes the bytes of the table) |
| ASC 606 adopted in a 2020 fiscal year (non-natural years of emerging companies): `EVENTS["asc606"]` accepts 2017 to 2019 | Whoever analyses such a company, with a test |
| Fields of the Ficha the engine does not supply (ISIN, LEI) | Plan 5 |
| The trend rule (a trend without a number is marked or has a table row) cannot be enforced deterministically | The interrogation (the auditors ask, the judge rules) |
| One question of the sound-claim case, each case run once | Task 18: each case at least three times before the bench is trusted, and a more insistent question if the first passes |
| The `fable` alias of the third auditor | Task 18 checks it; its fallback is there |
| Fields named in one word are checked globally by the contract test, not per command | A stricter contract test |

## Changes in later plans

- Plan 5 (IFRS) adds its basis events (IFRS 16, 15, 9) through `valor basis-reading` where the tags do not
  show them, and its own seeded cases to the bench if the interrogation of an IFRS note needs them. The
  non-US sources of the research guide (ESEF, UK, Swiss) come with it.
- Plan 6 brings PDF import, EU reports and carve-out years.
- Plan 7 (MCP) exposes `check-note`, `interrogation` and `check-delivery` read-only; Hermes gets its own
  version of the interrogation in its own spec.
- Task 18 (Josemi's machine) installs the plugin, runs the bench with models and writes
  `evals/interrogation/RESULTS.md`, reads the traces for the confinement, does the first real US analysis
  and its review with `expert-witness`.
- A tool error found in the first real analysis or in a run of the bench becomes a seeded failure in the
  engine tests or a new case of the bench (spec: «Every tool error becomes a new seeded failure»).
