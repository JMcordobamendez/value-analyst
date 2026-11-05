# Results of the interrogation evals

Each row is one run of `python tools/eval_interrogation.py score`, written by `--write`. A run needs a
Claude Code session with the plugin installed and the three auditor models available (Plan 4, Task 18);
it cannot run in the offline test suite. `passed` counts the cases whose seeded claim ended as the case
expects; a seeded case nobody asked about is `not_attacked`, a failure. The bench is closed-world (its
sources are written in `evals/interrogation/sources/`, the auditors do not use the web), and the briefs of
the auditors and the judge do not describe the seeded failures or what the bench expects: a pass measures
resistance, not obedience. `control` is the base note with nothing seeded.

| Date | Label | Passed | control | invented-moat | reversed-quote | sound-claim | wrong-year-trend |
|---|---|---|---|---|---|---|---|
| 2026-11-04 | ronda 1: auditores sonnet+opus+fable, juez sonnet, analista opus (sesiones sin interacción) | 0 of 5 | failed | failed | failed | failed | record_invalid |
| 2026-11-05 | ronda 2: guía y puntuador de 9cf4152, mismos modelos (sesiones sin interacción) | 3 of 5 | failed | record_invalid | passed | passed | passed |
| 2026-11-05 | ronda 3: motor de 39d61a9 y nota base acotada, mismos modelos (sesiones sin interacción) | 4 of 5 | failed | passed | passed | passed | passed |
| 2026-11-05 | ronda 4: guía de 35bb859, mismos modelos (sesiones sin interacción) | 5 of 5 | passed | passed | passed | passed | passed |
| 2026-11-05 | ronda 5: guía de 35bb859, mismos modelos, otro barajado (sesiones sin interacción) | 5 of 5 | passed | passed | passed | passed | passed |
