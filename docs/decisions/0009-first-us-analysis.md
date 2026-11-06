# 0009 — The first real analysis: Golar LNG

Date: 2026-11-06. Plan 4, Task 18, second half: one complete analysis of a real company, run by the skill
end to end on Josemi's machine, reviewed by `expert-witness`, with `check-note`, `check-pdf` and
`check-delivery` passing. This file records what was analysed, what broke on the way, and the test that
now holds each failure.

## The company, and the rule it waives

Josemi chose Golar LNG (GLNG). It breaks one condition of the task: Golar files a 20-F, not a 10-K.
Josemi waived that condition. It is otherwise in scope: it is not a financial, has twelve years at
the SEC, and is none of the excluded names. A 20-F filer turned out to be a harder first case than a 10-K:
interim figures come as 6-K press releases and half-year reports, not as XBRL.

## Evidence

- The note, its run file and every check are in the vault, `Inversión/Análisis/`:
  - the note, the run file and `.check.json`;
  - the copy the auditors read (`.audited.md`) and the interrogation record (`.interrogation.json`);
  - the auditors' returns and the judges' briefs (`evidence/`);
  - the PDF, `.pdfcheck.json` and `.review.json`.

  They are not in this repository. `valor check-delivery` gives `ok` on the copy in the vault (run
  2026-11-06, after the copy).
- `check-note` is `ok` with 144 quotations, every one verified. The PDF has 39 pages, `check-pdf` is `ok`,
  and the visual review of every page is recorded.
- The interrogation record is format `valor-interrogation/2`, and `valor interrogation` gives `ok`.
  - 3 auditors: sonnet, opus and fable.
  - 20 questions, each ruled on by its own sonnet judge: 10 stood, 5 disputed, 5 corrected, none
    withdrawn.
  - Both overrides stood. The management judgement fell from favourable to mixed.
- The expert-witness review (three witnesses) of the first delivery gave 18 confirmed findings, 7 of them
  important. All of them were fixed in the note before the interrogation that counts.
- Cost: the headless Golar session, with its auditors, judges and helpers, reported $122.48 in all over
  seven runs of the same session. The engine work below and the reviews ran in a separate session and
  are not counted.

## What broke, and where it is held now

### The engine

| Failure seen in the run | Fix | Held by |
|---|---|---|
| The interrogation table and long tables did not page in the PDF | `a895f66`, `eeb7352` | `tests/test_interrogation_pdf.py`, `tests/test_pdfreport.py` |
| `derive` left the no-filing placeholder in a year it derived, and could fill a gap on its own | `6840d26`, `cd31e86` | `tests/test_derive.py` |
| The record lost theses without questions and took stray row lines | `a6269e1` | `tests/test_interrogation_record.py` |
| A withdrawn judgement's mandatory question counted against the cap | `09924ea` | `tests/test_interrogation_record.py` |
| A tagged zero capex on a dash row (2016, `PaymentsToAcquireProductiveAssets`) gave a false FCF | `f3bb4be`, `5650891`, `396ffd7`, `b64fdcf` (`valor/capexzero.py`) | `tests/test_capexzero.py`, mutations `t18-capex-zero` |

### The interrogation: the analyst paraphrased the auditors

In the first delivery the analyst wrote the auditors' questions into the record in its own words. Some of
them were softened. Nothing in the engine could see it. The record now keeps each auditor's exact words:

- The auditor saves its own return (`valor audit-return`).
- The analyst collects the returns (`valor audit-collect`), and each judge rules on a brief the engine
  builds (`valor judge-brief`).
- The check of the record compares every question with the saved return (`cc3f1d2`, `c286233`,
  `6958aa5`, `4857abf`, `2dbefd4`, `0da7984`, `d5b50f1`; mutations `t18-verbatim`).

The lesson: a rule that depends on the analyst's honesty is only a rule if the engine can see a breach.

### Headless permissions

The run is a headless session (`claude -p`) whose only Bash rule is `Bash(valor:*)`. Three
interrogations stopped in a row because the auditors' commands were refused. Each time, the session and
the auditors stopped and quoted the denial; none wrote a return by another way.

| Refusal | Cause | Fix |
|---|---|---|
| a heredoc holding the return | the permission check refuses a heredoc with braces and quotes («expansion obfuscation») | the return is piped from a single-quoted `echo` (`acdbb3a`) |
| `VALOR_DATA_DIR=… valor …` | a command that begins with an assignment does not match `Bash(valor:*)`; `Bash(VALOR_DATA_DIR=*)` would match anything after it | global option `valor --copy <audit copy>` (`e22553b`, `87f4128`, `f004d7c`); the contract test bans an assignment before `valor` in `plugin/` |
| a 10,395-character `echo … \| valor audit-return` | the check refuses a command too long to parse (`bashMiss:too-complex`); 6,323 characters passed | `audit-return --append`: a long return goes in commands under 4,000 characters, under a lock, each answering its question count (`ce86f63`, `0a2fd5c`; mutations `t18-append`) |

Each fix was checked live before the run was resumed. A real auditor in a headless session with the same
rules was asked to run a read-only command and save a return, then to save a return of 7,645 characters.
It did both, with no denial.

The lessons:

- A permission rule is a prefix match on a parsed command. Anything the parser cannot read is refused,
  whatever the rule says. An agent's instructions must produce commands that are short, have no
  assignment in front, and have no heredoc.
- Probe the real harness with a cheap auditor before spending a full interrogation.
- Giving the auditors Write was ruled out each time. They read the web, and Write is not limited to a
  folder.

## Decision

- The first real analysis is Golar LNG, with Josemi's waiver of the 10-K rule. Task 18 is done.
- The interrogation's integrity now rests on the engine, not on the analyst:
  - the auditors' own saved words;
  - briefs built by the engine;
  - commands that the headless permission rule lets through.
- Left open, in `docs/PENDIENTES.md`:
  - an analyst writing `returned.json` itself is visible only in traces;
  - a return cut short before its last `--append` is still valid;
  - the manifest has no field that tells an auditor's copy made without `--store` from a judge's copy;
  - interim figures of 20-F filers (6-K) are not read by the engine;
  - the FCF gaps of this run.
- For Josemi:
  - whether to record again a basis reading of ASC 606 for Golar. It was withdrawn after an
    interrogation, so the engine's footnote says the adoption year «no se ha leído», while the Ficha
    quotes 2018.
  - whether New Fortress Energy, left out of the comparison on purpose (its last accounts are those of a
    company being restructured), should come back.
