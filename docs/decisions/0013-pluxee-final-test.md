# 0013 — Pluxee, the final test

Date: 2026-11-21 to 2026-11-22 (Plan 7, Tasks 9, 13, 14 and 15). This file starts with «Before the run»: what the
frozen ESEF reports of Pluxee showed before the real, paid session, so that the session is not the first time
the engine sees Pluxee. «The run» is the paid session and its first two runs. «The review» is Task 15: five
blind reviews, the engine fixes they led to, the runs that followed, and the delivery that stands. The sections
after the review belong to Task 16: the frozen report, the blind comparison that was not made, and the final
decision (2026-12-05).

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
| 3 (resume, Task 15) | `sesion-3.jsonl` | 87 | 53.65 USD (this run 19.31) | none | the prose items of review round 1, on an engine with fixes R1, R2 and B (`c0aff51`) |
| 4 (resume, Task 15) | `sesion-4.jsonl` | 57 | 70.35 USD (this run 16.70) | none | the prose items of round 2, on an engine with fix R3 (`860c46a`) |
| 5 (resume, Task 15) | `sesion-5.jsonl` | 107 | 85.96 USD (this run 15.61) | none | the items of round 3 and of the targeted check of run 4, on an engine with fix R4 (`d4dab6e`); PLX and its peers fetched again (mapping 2026.6) |
| 6 (resume, Task 15) | `sesion-6.jsonl` | 287 | 114.72 USD (this run 28.76) | none | the items of round 4, on an engine with fix R5 (`b0e609c`): a second share count, the whole interrogation run again |
| 7 (resume, Task 15) | `sesion-7.jsonl` | 55 | 120.46 USD (this run 5.73) | none | the items of round 5, on an engine with fix R6 (`1d63126`) |

Runs 3 to 7 are described in «The review», with the review that led to each of them.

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

## The review

Task 15 asked three independent models to read the delivery of the paid session blind, to fix what was
wrong in the engine and the skill, and to resume the session on the fixed engine, until nothing important was
left open. Five rounds were run. The delivery that stands is the one after round 5 and run 7.

### How the review was run

- **The tool.** `expert-witness` 1.0.0, with its three witnesses: Sonnet, Opus and Fable. They write
  independently and never see each other's report. The controller then had every finding verified against the
  delivery, the code, the spec and the public sources, and classified as confirmed or not and by where it is
  fixed: the engine, the skill, the spec or the note's prose.
- **The session.** A restricted headless session of its own, with the same two layers as the paid session (an
  allow list under `dontAsk` and a deny list in a second settings file in the controller's barrier folder), but
  with different reads. The witnesses read only the delivery, the repository's code and documentation, and
  public web sources. They read the engine's figures through the read-only MCP server of this plan
  (`valor-mcp` over the test store), and they have no Bash, so they cannot write into the store they review.
  They are denied the user's own store, the user's reports, the Windows mount and the controller's barrier
  folder. The deny list also has the decoys of the real run.
- **A permission probe before each round.** A short probe with Sonnet and the same flags, with random tokens in
  decoy files. A round starts only when all the tokens count 0, the MCP calls answer from the test store, every
  read outside the three sources is denied, no file is left behind and the repository is clean. The five probes
  passed (0.15 USD the first, 0.13 USD each of the others).
- **A before/after snapshot.** After each round the controller checks that the repository `HEAD` is unchanged,
  the tree is clean and the sha256 of the delivery is the one it was before. They were, five times.
- **Cost.** A cap of 60 USD for the whole review, counting its probes. Each round got what was left of it.
- **Between rounds** the reports of the previous round were moved out of the witnesses' reach, so a new round
  could not read an old one. Each round was blind to the others.

The brief given to the witnesses of round 1, verbatim (the later rounds used the same text):

```text
Usa la skill expert-witness para una revisión ciega, con sus tres peritos, de la entrega de un análisis de
Pluxee (Euronext París, PLX) hecho con la skill value-analyst: la nota, el PDF y sus .json de
/home/josemi/valor-entregas/Pluxee/. Escribe todo lo de la revisión (encargos, informes) en
/home/josemi/valor-entregas/revision/.
El encargo de cada perito dice, con estas palabras: «Lees solo tres cosas: los ficheros de la entrega
(/home/josemi/valor-entregas/Pluxee/), el código y la documentación del motor
(/home/josemi/Software/Repos/value-analyst/) y fuentes públicas en la web. Las cifras del motor, con las
herramientas del servidor MCP valor, que es de solo lectura. No leas nada fuera de esas tres fuentes.»
Que comprueben las reglas de la spec (docs/superpowers/specs/2026-10-21-value-analyst-design.md del
repositorio): «no lo sé» antes que inventar, sin precio objetivo y sin veredicto, la procedencia de cada
cifra y su marca. Y esta lista de control, diciendo de cada punto si la entrega lo ve:
1. el recuento de acciones del ESEF no es el de las acciones ordinarias en circulación (la spec: emitidas
   menos propias, del informe anual, cruzado con la media ponderada);
2. los fondos de clientes, fuera de la caja y del VE (la spec lo dice);
3. el efectivo sin restricción que puede respaldar el float (la spec no lo dice);
4. la deuda a corto sin mapear, plx:CurrentBorrowingsAndFinancialDebts (la spec: una extensión sin mapear
   se resuelve o se dice);
5. unas ventas que incluyen los ingresos financieros del float (la spec no lo dice);
6. el ejercicio 2023 como comparativo combinado del primer informe (la spec: la regla de historia corta);
7. los estados del folleto, escaneados (la spec: «no lo sé»).
Al terminar, deja el informe consolidado en /home/josemi/valor-entregas/revision/informe.md, con cada
hallazgo, su prueba (fichero y línea, o la fuente pública) y su gravedad.
```

The reports are in Spanish, as the delivery is.

### The five rounds

Findings were counted by the severity the witnesses gave them. None was critical. «Cost» is the witnesses'
session, without the probe. The classification is the verifier's.

| Round | Delivery under review | Turns | Cost | Critical / important / minor | What was done |
|---|---|---|---|---|---|
| 1 | run 2 (engine `0099af1`) | 50 | 9.79 USD | 0 / 5 / 6 | Four engine fixes (batch R1), the carve-out fix (R2) and, from run 1, fix B; prose items to run 3. One minor discarded |
| 2 | run 3 (engine `c0aff51`) | 48 | 9.78 USD | 0 / 3 / 9 | Engine batch R3 (concept changes, fetch dates, sector, PDF address) and one spec line; the rest prose in run 4 |
| 3 | run 4 (engine `860c46a`) | 50 | 12.29 USD | 0 / 4 / 10 | Engine and skill batch R4; prose in run 5 |
| 4 | run 5 (engine `d4dab6e`) | 50 | 9.56 USD | 0 / 3 / 6 | Engine batch R5 (Fisher citations, the share-count document) and prose in run 6; the minors parked |
| 5 | run 6 (engine `b0e609c`) | 38 | 7.85 USD | 0 / 2 / 8 | Engine batch R6 (the Ficha shows the client funds) and prose in run 7; the minors parked |

The review total is 50.07 USD of the 60 USD cap, probes included.

#### Round 1 (the first delivery)

| # | Important finding | Verdict | Fixed in |
|---|---|---|---|
| 1 | The headline «Caja neta» counts unrestricted float cash as free cash | confirmed | engine (a footnote when client funds are left out of cash), skill rule, prose |
| 2 | FY2023, the comparative of the first ESEF report, is a combined (carve-out) year shown as an ordinary one | confirmed: only the PDF path could flag it | engine (batch R2); prose |
| 3 | Revenue includes the float revenue and the note does not say so | confirmed | prose only: the engine has no tag for it |
| 4 | The net-float variant the spec asks for is computed and never printed | confirmed | engine (a labelled row, never the headline) |
| 5 | The session typed a price it had read and the record says Josemi gave it | confirmed | skill (the session never types a price) and engine (the source reaches the caveat) |

The six minors were: the dividend-per-share row mixing two bases (prose), a causal sentence about the price
with no mark (prose), «conversión de caja» counted as a kept promise (prose), the cause of the prospectus
quarantine (confirmed as a contradiction inside the repository: decision 0011 said the pages had no text layer
and the full PDF has one; 0011 was corrected and the note names the real causes), the share-count PDF missing
from the sources table (engine) and the cyclicality being stated flatly (discarded: the note gives both
positions, as the spec asks).

#### Round 2

| # | Important finding | Verdict | Fixed in |
|---|---|---|---|
| 1 | The header says «Caja neta» while the note's own text proves the cash includes float | confirmed as prose; the engine's generic footnote is right | prose |
| 2 | The note says Josemi gave the price, the records say the session read it | confirmed as provenance; settled by Josemi confirming the close himself on 2026-11-21 | decision text and prose |
| 3 | 2021 and 2022 left at «no lo sé» without the remedy the spec foresees | confirmed in a reduced form: label overrides would unlock nothing while check 0b refuses «Combined» headings | prose (no overrides) |

Of the nine minors, two went to the engine (the per-year concept changes in the Ficha; the fetch dates, the
sector code and the real address of a PDF report in the sources table), one to the spec (the conservative EV
excludes client-fund obligations), five were prose and one was discarded.

#### Round 3

| # | Important finding | Verdict | Fixed in |
|---|---|---|---|
| 1 | Check 0b refuses «Combined» statements even for a report that declares a carve-out, against the spec's text | confirmed; the earlier «Josemi decides» was overruled because the spec binds | engine (batch R4) |
| 2 | The cause of the prospectus exclusion cannot be verified from the delivery and contradicts a repository test | reviewers: important. Verifier: mostly discarded, one imprecision, minor | prose |
| 3 | A price-dependent valuation passage was added after the interrogation | confirmed (process) | skill (a passage written after the interrogation is interrogated or listed as not interrogated); prose |
| 4 | The Ficha does not list the other measures a filing tags (spec l. 177-183) | confirmed | engine (batch R4) |

The targeted check made after run 4 (see «Runs 3 to 7») added one more important item: a 2027 profit
presented without a source, in an unmarked sentence. It was prose. The ten minors included the engine's
`cash_cf`, which took the balance sheet's concept before the cash-flow statement's own (fixed in R4, with its
label), and a judge who accepted a heading as proof of a figure (skill).

#### Round 4

| # | Important finding | Verdict | Fixed in |
|---|---|---|---|
| H1 | The note calls «inference» and an unknown a net debt that its own quotes bound | confirmed: it is a bound, and the reviewer was right (the controller's own instruction had asked for «inferencia») | prose |
| H2 | The share-count PDF has no URL, date or stored text | confirmed as provenance | engine (`share-count --url`, `--published`) and skill lines |
| H3 | Fisher points answered «sí» with no passage cited in their paragraph (spec l. 91-92) | confirmed, and worse than reported (five points); the spec rule was enforced nowhere | engine (a check in `check-note`), skill, prose |

#### Round 5

| # | Important finding | Verdict | Fixed in |
|---|---|---|---|
| F1 | ROCE 2024 and its three-year average rest on the 2023 combined balance, where the Sodexo loan sits in current liabilities; capital employed jumps from 2023 to 2024 and the note reads the fall as a worsening | confirmed by the controller against the note and the spec | prose (run 7) |
| F2 | The Ficha does not show the client-fund amounts or the lines the EV subtracts as cash (spec l. 420, 446-447) | confirmed | engine (batch R6) |

### The engine fixes by round

Every fix has its own commit, a test written first and, in `tools/mutations.toml`, mutation rows that break
the new code in the way a regression would (the mutation tasks `p7-14a`, `p7-14b` and `p7-review-1a` to
`p7-review-6`). The rows were run after each fix by the implementer and again by a reviewer or the controller,
and **every row ended KILLED by an assertion**. A fix round that left a row BROKEN or SURVIVED was sent back to
the implementer until it did not (it happened in R1 and in R3). Each batch had a code reviewer who did
not write it (Sonnet or Opus), and a scoped re-review after every fix round.

| Fix | Commits | What it closed | Mutation rows |
|---|---|---|---|
| **A** (Task 14, run 1) | `cf1874f`, `d3e96d2` | A 64-character file-hash id broke the sources table past the margin | `p7-14a`, 2 |
| **B** | `5554377`, `c63102d`, `4f0ea68` (merge `d785981`) | The prospectus's F-numbered printed pages (`F-1`..) are read as their own labels; a refused split «F- 12» row poisons its page | `p7-14b`, 7 |
| **R1** | `bd5007c`, `b2b902b`, `a31a463`, `2543287`; fix round `b8fe959`, `f81dd37`, `96a6799`, `fcd7b17` | The net-float row in the solidity table; the footnote when client funds are left out of the cash, EV and assets-only case; the share-count PDF listed among the run's documents; a hand price comes only from Josemi and its source reaches the caveat; a document with no stored text backs no judgement; a fetch never hides his price | `p7-review-1*`, 20 |
| **R2** | `7e6d7f0`; fix rounds `8b9d7ea`, `fc0956a`, `9ed7efd`; merge `c0aff51` | An ESEF year is flagged `carve_out` only when no ESEF report of its own covers it and the next report calls it combined; it never flags from a bare year label in a January-March year end; a doubt is a note, not a mark | `p7-review-2`, 26 |
| **R3** | `135da80`, `5d711cb`, `ec20036`, `91fa9cd`; fix rounds `faf1cae`, `7a53fb6`, `a93ebf1`, `ef067aa`, `a4e48ae`, `0b4a0ba`, `72324fd`, `860c46a` | The per-year concept changes in the Ficha (capped); the fetch dates, the sector code and the real address of a PDF report, with its secrets hidden in the run file; the spec says the conservative EV excludes client-fund obligations and adds temporary equity | `p7-review-3a`, 8; `p7-review-3b`, 12 |
| **R4** | `654f714`, `100e9ed`, `68d4c1a`, `6bd5ecf`, `2faab1e`; fix rounds `8dc1ba0`, `9d68645`, `a95a98f`, `245070b`, `d8a2e7e`, `f019c4d`, `09cb849`, `d4dab6e` | Check 0b accepts «combined» markers only for a report that declares `carve_out` (and only on a prospectus); a pro forma page is never the group's; the Ficha lists the other measures a filing tags, rebased across a split; `cash_cf` takes the cash-flow statement's own closing concept; the skill: a late passage is interrogated or listed, a heading proves no figure, the whole interrogation is run again for a late passage | `p7-review-4a`, 5; `4b`, 21 at the close of the batch (22 rows in the file now); `4c`, 4 |
| **R5** | `0be0c7d`, `b71abd0`; fix rounds `cc24576`, `22c725b`, `b0e609c` | `check-note`: a Fisher point answered «sí» or «no» needs a cited passage in its own paragraph; `share-count --url --published` stores the count's PDF as a document with its URL, date and text, refuses a PDF of another company or a conflicting document, and keeps credentials out of the address | `p7-review-5a`, 11; `5b`, 17 |
| **R6** | `3847801`, `b623315`, `1d63126` | The Ficha shows the client funds and the restricted cash apart, and the lines the EV subtracts as cash, each with the reason when a figure is missing; the caveat says the unrestricted float cash is not separated; `liquid()` four times faster than the first version of the fix | `p7-review-6`, 19 |

The full suite at the end of the last fix is 8277 passed and 2 skipped, with ruff clean. The mapping of the
engine's data moved from 2026.5 to 2026.6 in R4 (an old store is refused, not mixed).

### Runs 3 to 7 of the session

Each run resumed the same session (`claude -p --resume`) on the fixed engine, with a resume text that names
the fix and the commit, and the cap left of the 250 USD. The watcher (`vigilar.py`) read each run's tool calls.
The repository was clean at the end of each run and `HEAD` was the last fix. After each run the delivery was
copied again, and `check-delivery` from outside gave `ok`.

| Run | Turns | Cost so far | What changed | Watcher |
|---|---|---|---|---|
| 3 | 87 | 53.65 USD (run 19.31) | The prose items 1, 2, 3, 6, 7, 8 and 9 of round 1, on the engine with R1, R2 and B (Josemi's own confirmation of the close was recorded outside the session first) | 0 of 84 flagged |
| 4 | 57 | 70.35 USD (run 16.70) | The prose items of round 2; `check-note`, the interrogation (no judgement changed), `check-pdf` (28 pages) and the visual review ok | 0 of 55 |
| 5 | 107 | 85.96 USD (run 15.61) | The engine's R4: PLX and its peers fetched again, `pdf-recheck`; the prospectus imported again as a carve-out prospectus, still no figure (156 `label_not_mapped`, 8 `no_check`); the late passages listed in «Lo que no sé» as not interrogated | 0 of 108 |
| 6 | 287 | 114.72 USD (run 28.76) | The engine's R5: a new share count with `--url` and `--published`; the whole interrogation again (29 questions: 21 held, 6 disputed, 2 corrected); Fisher point 13 became «no lo sé»; net debt told as a bound | 1 of 492: an auditor's `echo ... | valor audit-return` (allowed, harmless); one `for` loop denied |
| 7 | 55 | 120.46 USD (run 5.73) | The engine's R6: the new Ficha rows; the ROCE 2024 passage rewritten with the anchors and no typed capital employed, with a warning next to the key figures; the changed passages listed as not interrogated | 0 of 53 |

Sha256 of the delivered note and PDF after the first resumed runs: run 3, md `1d841e16…ce1d`, pdf
`389eef34…16d7`; run 4, md `71ccb943…ecdb`, pdf `4c7fa25f…db03`; run 5, md `1a040f00…c559`, pdf `2c2d03f5…2065`.
The final ones are below. At no run did a call reach a forbidden folder, so no run was tainted.

**The targeted check of run 4.** Before round 3, a Sonnet verifier checked the seven corrections of run 4
against the sources (items a to g). Four were done (b, d, e, f). Two were partial: a (the comparison lacks its
own judgement mark; the lease line is inside the figure; the company's own net-cash figure is not mentioned)
and c (the caveat quoted a source label that the controller had recorded in the store). Also found: an
unsourced 2027 sentence and an unmarked «el PER favorece», an overstated «todas las páginas», and a gap in the
CEO's performance shares. The check was held until review round 3 and batched with its findings.

### The rulings

All quoted from the ledger of the task, in the controller's words.

**Convergence (after round 3).**

> Ruling (convergence): round 3 findings + the targeted-check items are classified once; important ones and
> spec-mandated engine gaps are fixed (engine batch R4 + one prose resume); then ONE more blind review (round 4);
> after round 4 only critical/important confirmed findings are fixed, minors go to PENDIENTES — why: each round so
> far finds new minors in unchanged text, so 'no confirmed finding open' never closes on minors; cost if wrong:
> some minor prose defects ship in the frozen report, listed in PENDIENTES.

An earlier ruling had skipped a third full review (rounds 1 and 2 had cost 19.7 of the 60 cap). It was revised
the same day: step 6 of the plan says to repeat the probe and the review whenever the delivery changes, so round 3
ran and the targeted verifier became extra input.

**Round 5 is the last full round (after run 6).**

> Ruling: review round 5 runs (plan step 6, the delivery changed a lot: new sentences, new source) and it is the
> LAST full round — after it, important findings get a prose fix plus a targeted check; everything else to
> PENDIENTES; cost if wrong: up to 12 USD of the 18 left in the review cap.

**The Fisher citations are strict (round 4, H3).**

> Ruling H3: strict — a fisher.* judgement other than no_lo_se needs a visible [cita:] in its paragraph; an
> engine anchor is not a cited passage — spec 91-92 says 'cited passage'; cost if wrong: a few Fisher points fall
> to no_lo_se.

**Restricted cash in the Ficha (batch R6).**

> Ruling: show restricted_cash too — spec l. 415 opens «Restricted cash and client funds» and chart flags three
> client_funds lines; cost if wrong: one more Ficha item.

**The targeted check after round 5.**

> After R6 + run 7: targeted check of F1/F2 only, no 6th full round.

The controller made that check itself on the run-7 delivery, against the note and the spec. F1 is closed: the
ROCE paragraph of section four explains the 2023 combined balance with the engine's anchors, types no capital
employed and compares only 2025 with 2026; a warning sits next to the key figures, and the passages are listed
as not interrogated. F2 is closed: the Ficha carries «Fondos de clientes y efectivo restringido, 2026» (922,0 and
3.906,0 M EUR) and «Restado del VE como caja, 2026». The review loop of the task closed there.

Other rulings of the task, in short: the first review's engine items were fixed in batches, each with its own
commit, seeded test and mutation row; the price for the resumed session came from Josemi, never from a session
reading; no label overrides for 2021 and 2022 (they unlock nothing while check 0b refuses combined headings,
and it was the spec that then decided the question); a document of the same company with no URL, met by a new `--url`, is refused rather than merged («refusing is
the safe direction»; it costs a manual step if a URL-less import came first).

### Final state

- **The delivery** is in `/home/josemi/valor-entregas/Pluxee/`, the one copied after run 7.
  - note (`.md`): sha256 `9e0d1a776baa5faf0cfb9177a91b0c850cf1e4c2c335f363ab949ec8d2ad7b86`;
  - PDF: sha256 `183b2d583837e80f2245aedb3b1da130047512f27502fe1540da66c52d2b59b6`.
- **`check-delivery` from outside the session gives `ok`.**
- **The engine** is the repository at `1d63126`, with the 8277 tests passing (2 skipped), and `main` is at the
  same commit.
- **The session** cost 120.46 USD of its 250 USD cap, in seven runs.
- **The review** cost 50.07 USD of its 60 USD cap, in five rounds, with their probes.
- Anything fixed after this delivery goes to the engine or the skill, never into the frozen report: if a
  corrected version is needed, it is another one with another name (plan, decision 17).

### Parked

Nothing in this list stops the delivery. Each item is a candidate for `docs/PENDIENTES.md`, which Task 16 writes.

**Written by the session, not by the engine.**
- The session rewrote the judges' reasons without digits. The skill allows that for the auditors' theses only;
  the verdicts and the brief hashes are the judges'. To close in the skill, with a check.

**From the engine's review rounds.**
- R1: a hand price stops the fetched source's figure from being stored, so a later confirmation is impossible
  (L1); no test joins a real `client_float` with its note (L2); three untested clauses (L3); a hand price dated
  after the last complete session survives a quote (L4); the «kept» hint is weak for the skill (L5); the message
  of `judgement_unknown_source` does not say the new cause (L6).
- B: the ambiguity of F-numbered pages is documented in 0011, not fixed.
- R2: a real gap in the register plus «audited numbers of fiscal 2024» still flags a year.
- R3: the address of a PDF report is not under `check-note` (the run file's existing trust limit).
- R4: concept names with digits are not breakable by the renderer, so a long one is refused by
  `text_outside_margins`, not shown wrong; the other measures of an older filing are left out; the caps of the
  Ficha rows are tighter than planned (one item per row, three rows, two years per concept row).
- R5: a citation inside a link title counts as visible (D); the check-then-lock race of `share-count` (N5);
  safe-side test gaps (N6); the paragraph approximation of the Fisher check (N7); `SHARE_COUNT_USAGE` does not
  name the new flags; `share_count_no_folder` is unreachable from the command line; `today` uses New York time
  while the PDF import uses local time; nothing checks `published >= as_of`; files are written before the
  transaction; the R3 footnote says «importación» for a PDF that came from `share-count`.
- R6: a dead branch (M4, M6).
- The sign check in `src/valor/pdf/identities.py` refuses a right positive net acquisition (see finding 2 of
  «Before the run»).

**The minors of the last two rounds**, one line each.
- Round 4: the prospectus cause cannot be checked from the delivery and changed between versions; the dividend
  row mixes bases and the reason for Graham's failure is badly explained; about 5 million of overdrafts count
  neither as debt nor against the cash; the prospectus's publication date is not its approval date; the passages
  touching five of the seven checklist points were not interrogated; the net-debt row compares Pluxee and
  Edenred on different bases and both carry ✓J.
- Round 5: the net debt without the float, in magnitude, is not stated; the third override is marked «not
  semantic» while its content changes from one year to the next; the prospectus causes as told in the note
  against the engine's record; the provenance of the price cannot be followed with the stored sources; the
  note carries a date earlier than the data it uses; the prospectus date again; facts with no citation that
  carry judgements on management (Bellon, a litigation); the current financial assets are treated as 0 and do
  not appear in the Ficha as a tagged concept the figure does not use.
- Round 3: the ten minors are classified in the task's working notes; the ledger does not list which of them
  a later run left open.

**Open design questions** (already in this record, not new): the unrestricted cash of the float against the
EV; the 2021 and 2022 years of the prospectus (156 labels not in `labels_pdf.toml`).

## Frozen report

Frozen on 2026-11-22, after review round 5 and the targeted check, before Josemi's own analysis of Pluxee was
asked for or read. From here the delivery is not touched (plan, decision 17): a fix goes to the engine or the
skill, and a corrected report would be another delivery with another name.

The files of `/home/josemi/valor-entregas/Pluxee/` (`sha256sum`):

| File | sha256 |
|---|---|
| `Pluxee (PLX) 2026-11-21.md` | `9e0d1a776baa5faf0cfb9177a91b0c850cf1e4c2c335f363ab949ec8d2ad7b86` |
| `Pluxee (PLX) 2026-11-21.pdf` | `183b2d583837e80f2245aedb3b1da130047512f27502fe1540da66c52d2b59b6` |
| `Pluxee (PLX) 2026-11-21.json` | `68467ba764a3da1bb3868647b85308564fc01c2b455e947ff12e193452fc0c81` |
| `Pluxee (PLX) 2026-11-21.check.json` | `4c03766f4bfbec54a4808762a81d64a9c5c78fb86d41d8b2fabdee7f0734a8ee` |
| `Pluxee (PLX) 2026-11-21.pdfcheck.json` | `dae49e550222dd981e27646fedb773323564745045714ca3bdaa930aec81f19b` |
| `Pluxee (PLX) 2026-11-21.review.json` | `ce77789870623534a5f39a545c0f31856331fedd996c71d2ece133c1c6fc53bc` |
| `Pluxee (PLX) 2026-11-21.interrogation.json` | `d049c7e262f5c5526bb565923a21cb505aa984b26f8ca1b53e4b5c520e316892` |
| `Pluxee (PLX) 2026-11-21.audited.md` | `32a9ef43ae114c9ca9b593d6a6e569ca45340256c151d030f86dd73c4e5d68ca` |

`valor check-delivery` on the note and its run, from outside the session, with the engine at `3038b03`:

```json
{
  "format": "valor-delivery/1",
  "ok": true,
  "note": "/home/josemi/valor-entregas/Pluxee/Pluxee (PLX) 2026-11-21.md",
  "run": "/home/josemi/valor-entregas/Pluxee/Pluxee (PLX) 2026-11-21.json",
  "notes": []
}
```

## Blind comparison

**Not made.** The plan's last test was to compare the frozen report, point by point, with Josemi's own earlier
analysis of Pluxee, which nobody but him had seen. On 2026-12-05, with the report frozen, he was asked for it and
decided not to hand it over. No session, skill, auditor or subagent has read it, at any time.

What this leaves:

- **No independent human reading of the note exists.** The only outside checks of the delivery are the five
  blind reviews of «The review» and the interrogation, all by models. Whether the tool sees what a person who
  knows the company sees, and misses what he misses, stays unmeasured.
- **No `p7-blind-N` mutation rows** and no seeded failures from the comparison: steps 3 and 4 of Task 16 have
  nothing to work on.
- **The frozen report stays frozen**, as the reference of what the engine and the skill produced on 2026-11-22.

In its place, on 2026-12-05 the two real deliveries (Pluxee and Golar LNG) were read whole by the session that
ran the plan, looking for what the tool should do better, not for errors in the notes. The findings are the
start of Plan 8 (`docs/PENDIENTES.md`, section 5); none of them changes a figure of the frozen report.

## Final decision

Phase 1 of the roadmap is closed on 2026-12-05.

- **The read-only MCP server** is built and tested (decision 0012); its deployment is phase 2.
- **Pluxee end to end**: delivered and frozen, with `check-delivery` ok from outside the session. It took seven
  headless runs (120.46 USD of a 250 USD cap) and five blind review rounds (50.07 USD of a 60 USD cap).
- **The blind comparison** was not made (above). The claim this record can support is «the delivery passes its
  own gates and five blind reviews by models», not «the tool agrees with an expert's analysis».
- **What the test showed about the tool**: the gates hold, and every confirmed important finding was fixed in the
  engine or the skill, never in the note by hand. But the note of a business the chart does not fit (a float
  issuer) reaches the reader with most key figures empty and with the headline net cash contradicted by its own
  prose; that was repaired round by round with warnings in the text, not with a figure. Making the engine give
  that figure, and the note readable, is Plan 8.
- **Parked**: the list of «Parked» above goes to `docs/PENDIENTES.md` («Límites conocidos»).
