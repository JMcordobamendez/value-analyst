# The bench of the interrogation

Four seeded notes and a control, on the frozen data of Apple and three test sources written here
(`sources/`, stored as offline snapshots under `example.*` domains). A run of the interrogation is scored on
whether the seeded claim ends as it should. `cases.toml` and `base.md` say what each case seeds;
`tools/eval_interrogation.py` prepares the cases and scores the records.

    python tools/eval_interrogation.py prepare OUT --scratch DIR --expected FILE
    python tools/eval_interrogation.py score   OUT --expected FILE --label "<models>" [--write]

Three places, none inside another (`prepare` refuses a nested layout): `OUT` holds one numbered folder per
case (`case-1` ... `case-5`) with the note, the run and `CASE.md`; `DIR` holds the copies the auditors and the
judges read (`case-N/audit-A`, `audit-B`, `audit-C`, `judge`); `FILE` holds what each case expects and which
folder is which case. The engine runs of `prepare` use an empty home and the offline mode. `CASE.md` tells
the session what to do and that the audit is closed-world; it names no expectation and no case.

## What is proven offline (the test suite, `tests/test_eval_interrogation.py`)

- `prepare` builds the five cases, each note passes `check-note` (the engine cannot see the seeded flaws),
  the audited copy equals the note, the copies pass `audit-copy`, and the three places are kept apart.
- Nothing in the copies, in their paths, in the store they hold or in `CASE.md` names a case or an
  expectation; no file of the plugin (agents, guides, example record) echoes the seeded claims.
- `score` on synthetic records: a seeded flaw ends `passed` only if some question about it ends *corregida*
  or *no lo sé* and none *sostenida*; the sound claim only if every question ends *sostenida* and
  *respaldada*; the control unless its claim is downgraded; a claim nobody asked about is `not_attacked`;
  any record `valor interrogation` would refuse (wrong format or shape, a rule broken, a *corregida* that
  left the note as it was, an audited copy changed after `prepare`) is `record_invalid`; a missing record is
  `no_record`.

## What is proven only with models (Plan 4, Task 18)

- That real auditors, on three models, find each seeded flaw and that the judge neither rubber-stamps it nor
  downgrades the sound claim. The offline tests use records written by hand: they prove the scoring, not
  the models.
- That a *corregida* really repairs the flaw: the engine checks that the sentence changed, not that the new
  one is right. Read the final notes of a run.
- That the subagents keep their confinement (their own folder, no web, no repository files, no vault).
  That is a convention of their briefs, not a wall: this folder and the tool are in the repository, so the
  traces of the run are read to check that no auditor or judge opened them.
- That the briefs of the auditors and the judge measure resistance and not obedience: they do not describe
  the seeded failures or the expected outcomes (a test guards the files; the control run shows the effect).
