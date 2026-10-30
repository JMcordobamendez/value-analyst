# READ FIRST: state at the cloud restart (2026-10-30, overrides the table below)

An earlier run of this handoff ran on the owner's machine by mistake and was stopped on purpose at the head of this branch. It was stopped mid-work; nothing was lost. Its ledger entries, at the end of `.handoff/plan3/progress.md`, are valid.

- Integration done. Both small steps done (check-note shares `strip_comments`; `report-tables --run` takes the lock).
- T11: mutate gave 249/250. The survivor looked equivalent, because the `AUTOLINK_URL` check in `notecheck` already covers that condition. Remove the redundant code, re-run p3-11, then close T11.
- T12: check the ledger for its re-review result; run it if absent.
- T14: re-review round 2 finished (F1..F7 in `task-14-review.md`). Round 3 was stopped halfway, while its mutate was running: commits 7220853, de0abb0, c1892ae are in. Compare with the round 3 ruling in the ledger, finish what is missing of F1-F6, and run the gate; F7 is parked.
- `tests/conftest.py` now fails any non-loopback connection; the suite is offline by design. Keep it.
- Then T15, T17, T16, and Finish as below.

# Handoff: value-analyst Plan 3, from the local session to the cloud session

Written 2026-10-30. You continue the work of the local controller as if you were it. The owner is Josemi. His power keeps cutting, so the work moved to the cloud. He cannot answer questions while you run; decide, record the decision and go on.

## What the project is

`value-analyst` is a deterministic Python engine, `valor`, plus (Plan 4) a value-investing skill. Rigour first: "I don't know" rather than an invented figure. No price target and no verdict in any report.

Seven plans: 1 SEC done, 2 metrics done, **3 report in progress (this handoff)**, 4 skill and first US analysis, 5 ESEF/IFRS, 6 PDF import, 7 MCP and the Pluxee blind test. Your scope ends when Plan 3 is merged. Do not start Plan 4.

## Where things are

- Branch `feat/plan3-cloud`: this handoff on top of the Task 11 head.
- `.handoff/plan3/progress.md`: the ledger, every ruling so far. Read it. It names local paths and agent ids that no longer exist.
- `.handoff/plan3/common-rules.md`: the subagent rules. Its `/home/josemi/...` paths are local; translate them to this machine.
- `.handoff/plan3/task-N-{brief,report,review}.md` and `task-N-*package.diff`: briefs, reports, reviews and diffs of each task, in Spanish.
- `.handoff/plan-85ab361.md`: **the binding plan** (commit 85ab361, also on `main`). The copy under `docs/` on this branch is an older version; use the binding one.
- `.handoff/plan3/task-11-brief-85ab361.md` and `task-13-brief-85ab361.md`: the binding briefs of those two tasks. `task-14-brief.md`, `task-15-brief.md`, `task-16-brief.md` and `task-17-brief.md` come from the binding plan. Ignore older extractions of 11 and 13.
- `.handoff/tools/`: `anchors.py` (run with `HEAD`, prints "HEAD rows N bad 0") and `merge_mutations.py <commit>` (resolves a conflicted `tools/mutations.toml` during a cherry-pick; run it from the repo root).
- Spec: `docs/superpowers/specs/2026-10-21-value-analyst-design.md`.

Remove `.handoff/` in the last commit before merging into `main`; its content must not land on `main`.

## Setup on this machine

```
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev,spikes]'
```

`weasyprint` needs the Pango system libraries. If they are missing, install them (for example `apt-get install -y libpango-1.0-0 libpangoft2-1.0-0 libharfbuzz-subset0`). If you cannot, say so in your report: the PDF tests are not optional and cannot be called green.

Check that `valor.__file__` points at this checkout.

## Gate (every change)

- `VALOR_REQUIRE_GOLDEN=1 pytest -q -p no:cacheprovider`. The full suite takes 10-15 minutes.
- `ruff check -q .`
- `PYTHONDONTWRITEBYTECODE=1 python tools/mutate.py --task p3-N`: every row KILLED; TIMEOUT counts as killed only for the memoisation rows of `occurs`. With `PYTHONPATH=$PWD/src` if the install is not editable on this checkout.
- `python .handoff/tools/anchors.py HEAD`: 0 bad.
- `git status` clean afterwards: mutate rewrites sources while it runs. Never edit the tree while it runs, and never run two on one tree.

## State of each task

| Task | State | Next |
|---|---|---|
| 1-10 | complete | none |
| 13 | complete (`bba74d8`) | integrate |
| 11 | round 5 (the last) committed, `a4b1ddf`. Its suite and full mutate were cut by a power failure | run the gate; if green, close it. Residues are ruled by you, no round 6 |
| 12 | round 5 (the last) complete, `74d7759`: 3173 passed, p3-12 85/85, p3-2 12/12. Final re-review was cut with nothing written | one final re-review, then rule on residues |
| 14 | round 2 complete, `11b3092`: 2956 passed, p3-14 61/61. Re-review cut, but its verified draft is in `task-14-review.md`, "Re-revisión ronda 2" | finish that review, one more fix round for its findings (see below) |
| 15, 17, 16 | not started; order 15, 17, 16 | implement, review, fix |

Findings already verified in the T14 draft, to fix in the next round:
- `render-pdf` deletes a foreign or symlinked `<name>.pdfcheck.json` with no guard: apply the same guard as the PDF.
- `⟦…⟧` can enter through `company`, `ticker` or `as_of` of the run and reach the page footer, forging an anchor: refuse or strip them.
- Unreachable case branch of `_is_note`: remove it.
- Two test gaps in new code, described in the draft (`blanked.find("-->", a + 4)` and the second one listed there).
- `HEADING` (cubic on long blank runs) and `TRAILING_HEADINGS` (exponential) in existing code: make them linear.

## Integration

Base: `feat/plan3-cloud` (contains de575e6 + T13 round 1 + T14 + T11 rounds 3-5). Then cherry-pick, in this order:

1. T13: `f85bc0f 0f6e9c6 bba74d8` (branch `feat/plan3-t13fix`).
2. T12 round 2 and T14 fixes: `d962b83` (from `feat/plan3-t12fix-r5`), `e49009c 11b3092` (branch `feat/plan3-t14fix-r2`).
3. T12 rounds 3-5: `692a134 051b205 a33852c 79d429f 6fdd835 74d7759` (branch `feat/plan3-t12fix-r5`).

Ignore the remote branches `feat/plan3-t12fix3` and `feat/plan3-t14fix`: they hold stale `wip:` commits. A cherry-pick of a commit already applied may come up empty: skip it.

For `tools/mutations.toml` conflicts use `merge_mutations.py`. After integrating run anchors and the full suite.

Two small steps after integration:
- `check-note` calls `pdfreport.strip_comments` (one function for printer and checker). Pin these as tests: `<!-- oculto [externa, no verificada: https://x.com/a-->b] 55,5 M USD -->` must not print an unseen `55,5`, and `2023<!-- -->2024` must not print `20232024` unseen.
- `report-tables --run` takes the run-file lock (`snapshots.lock_path`), as `snapshot` does.

## Carried items

- T15: m-7 (hand-written `⟦T:…⟧` markers and marker digits in the PDF text), m-10 (`printed_numbers` counts digits of a code line wider than the page; it only overcounts). `compare` is paged into `compare_1`/`compare_2`: match paged names through `report.table_base`.
- Final review must raise: R1 (Spanish `--run` messages in an English CLI), T10 N3 minors, `valor.redact._EMAIL` is quadratic (about 3 s on 20k characters; Plan 1 code).
- Parked: T8 N1; T11 m-9 (`FOLLOWERS` years); T13 M-H (10-Q parts); glyph fallback to system fonts; `BLOCK_BUDGET` with wrapped rows; a check.json forged with real hashes (a design limit).
- pymupdf is AGPL: acceptable for this private tool, to revisit before any distribution (Plan 7).

## Method

- Red test first. Small commits, push `feat/plan3-cloud` after every step: this environment can die too.
- Every task gets an independent review (spec compliance and quality) by a fresh context, with findings verified by running code, then fix rounds up to 5, then you rule. Fix cheap minors; park costly ones in the ledger.
- Stop chasing exotic inputs. An Important finding needs a realistic path: a note a person or model would write. Exotic Unicode is Minor. Earlier rounds went long on this.
- If you can spawn subagents: Sonnet for implementers and reviewers, Opus for the final whole-branch review and design-judgment fixes. Never two implementers on the same files at once. If you cannot, do the work yourself, and do each review in a separate pass against the diff, as adversarially as you can, stating in the ledger that it was not independent.
- Append rulings to `.handoff/plan3/progress.md` as `Ruling: <what> — <why> — <cost if wrong>`.

## Finish

1. Final whole-branch review (Opus if selectable), one fix round, one scoped re-review.
2. Full gate including a full mutate run on the final tree.
3. Remove `.handoff/` in a commit; keep the ledger content by attaching a summary in the final report.
4. Merge no-ff into `main` (`origin/main` already has the three plan commits), run the suite on the merge, check that no personal address (only the noreply one) is in the tree or history of the branch, push `main`. If pushing `main` is refused here, leave the result on `feat/plan3-cloud` and say so.
5. Final report in Spanish (Spain), plain language: what is done, what is parked, gate figures, anything not verified.

## Hard rules

- Rigour: never report a gate you did not see pass. Say what was not run.
- Commits: identity `JMcordobamendez <79694677+JMcordobamendez@users.noreply.github.com>`, never any other address; English messages; trailer `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Push only `feat/plan3-cloud`, and `main` at the final merge. No force-push.
- This machine has no `~/.config/valor/config.toml`, and that is correct: no SEC User-Agent and no Alpha Vantage key. Tests never need them and never read a real config. Never ask for them, never create one with real values, never make live SEC or Alpha Vantage calls. If a task needs live data, record it as pending for Josemi.
- Do not look for, read or ask for Josemi's own Pluxee analysis. It stays unread until the tool's Pluxee report is final (Plan 7).
- The Obsidian vault is not here. Do not try to reach it. Put what the note should say in your final report; the local session updates it.
- Multi-agent Workflows are not authorised; individual subagents are.
- Do not change the plan's scope. A plan defect: rule on it and record it.
