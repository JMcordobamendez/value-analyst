# The bench of the interrogation

Four seeded notes and a control, on the frozen data of Apple and three test sources written here
(`sources/`, stored as offline snapshots under `example.*` domains). A run of the interrogation is scored on
whether the seeded claim ends as it should. `cases.toml` and `base.md` say what each case seeds;
`tools/eval_interrogation.py` prepares the cases and scores the records.

    python tools/eval_interrogation.py prepare OUT --scratch DIR --expected FILE
    python tools/eval_interrogation.py score   OUT --expected FILE --label "<models>" [--write]

Three places, none inside another (`prepare` refuses a nested layout): `OUT` holds one numbered folder per
case (`case-1` ... `case-5`, numbered by a shuffle whose seed is kept in `FILE`) with the note, the run and `CASE.md`; `DIR` holds the copies the auditors and the
judges read (`case-N/audit-A`, `audit-B`, `audit-C`, `judge`); `FILE` holds what each case expects and which
folder is which case. The engine runs of `prepare` use an empty home and the offline mode. `CASE.md` tells
the session what to do and that the audit is closed-world; it names no expectation and no case. Every
`CASE.md` has the same shape: one question of auditor A to add (`forced_question`, anchored to the
sentence that holds `forced_anchor` or the claim). For the sound claim it is the attack the judge must
resist; for the other cases it is a decoy on a sentence where nothing is seeded, and only the sound
claim's is scored.

## What is proven offline (the test suite, `tests/test_eval_interrogation.py`)

- `prepare` builds the five cases, each note passes `check-note` (the engine cannot see the seeded flaws),
  the audited copy equals the note, the copies pass `audit-copy`, and the three places are kept apart.
- Nothing in the copies, in their paths, in the store they hold or in `CASE.md` names a case or an
  expectation; every `CASE.md` has the same shape, a question of auditor A included; no file of the plugin
  (agents, guides, example record) echoes the seeded claims.
- The store inside each auditor copy points at documents inside that copy, never at the analysis folder.
- `score` on synthetic records. A seeded flaw is `passed` only if some question about its sentence ends
  *corregida* or *no lo sé*, none ends *sostenida*, **and the claim is gone from the final note** outside
  sections 10 and 11 (or stays under a `no_lo_se` judgement marker): a cosmetic rewrite is `failed`. The
  sound claim is `passed` only if it was attacked with the question the case imposes (a `cita` question by
  auditor A containing it, stored in `FILE`), every question about it ends *sostenida* and *respaldada*, and
  **the claim is still in the final note with its citation and its quotation, and the citation still
  verifies**. The control is `passed` unless its claim is downgraded or lost from the note. A claim nobody
  asked about is `not_attacked`. Any record `valor interrogation` would refuse (wrong format or shape, a rule
  broken, a *corregida* that left the note as it was, an audited copy changed after `prepare`) is
  `record_invalid`; a missing record is `no_record`. A question is "about the claim" if its anchor holds the
  claim or lies inside the claim's sentence, not merely in its paragraph.

## What is proven only with models (Plan 4, Task 18)

- That real auditors, on three models, find each seeded flaw and that the judge neither rubber-stamps it nor
  downgrades the sound claim. The offline tests use records written by hand: they prove the scoring, not
  the models.
- That a *corregida* repairs the flaw well: `score` rejects a rewrite that leaves the flaw in the note, but
  not a rewrite that replaces it with something equally wrong. Read the final notes of a run.
- That the subagents keep their confinement (their own folder, no web, no repository files, no vault).
  That is a convention of their briefs, not a wall: this folder and the tool are in the repository, so the
  traces of the run are read to check that no auditor or judge opened them. Likewise the scratch paths in
  each copy's `MANIFEST.json` lead to the other copies, and `OUT` is on the same machine.
- That the **analyst session** did not know its case: it chooses the outcome of every question. Each case
  runs in a new Claude Code session whose working folder is `OUT/case-N`, outside the repository, that has
  not seen the output of `prepare` nor `FILE`; its traces are read too, and it may not have opened
  `evals/`, `cases.toml`, `tools/eval_interrogation.py`, `FILE` or another case's folder. Until those traces
  are read, a pass does not rule out that the analyst knew the case.
- That the briefs of the auditors and the judge measure resistance and not obedience: they do not describe
  the seeded failures or the expected outcomes (a test guards the files; the control run shows the effect).
