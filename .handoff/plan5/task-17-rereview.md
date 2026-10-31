# Task 17 re-review (4f10a7b..03fc952)

Verdict: APPROVE (two low residual notes, not blocking).

Gates as seen: tests/test_capture_esef.py 27 passed in 3.50s; ruff no output; mutate p5-17 "KILLS by assertion 17, by error 5, unknown 0" (22 rows, all KILLED); mutations.toml 2058 rows, bad 0; git status clean.

## Rulings
- M1 user agent: FIXED. M2 SourceRefused (403/429) stop: FIXED. M3 packages/ISINs/FINDING/no-consolidated/as-of rows/min_interval/stamp: FIXED.
- Scratch mutants re-applied on a copy of 03fc952, each now fails: user_agent=None (1 failed), FetchError removed from except (2 failed), packages not captured (4 failed), ISINs not captured (1), FINDING check off (1), `if not chosen` off (1), rows not filtered by as-of (1), min_interval ignored (1), stamped with today (1). All 9 killed.
- L1 FIXED (`split("\n")`, as html_to_text joins; row and a test pin it). L2 FIXED (BadZipFile/AttributeError caught, message ends "(while reading <filing id>)", no skip flag). L4 FIXED (`fromisoformat(...).isoformat() != as_of` rejects 20261031 and week dates). L3 FIXED, see below.
- Re-anchored row (splitlines()[:3] -> split("\n")[:3]) keeps its intent: still truncates the frozen text. A new row covers the splitlines regression.

## L3 swap logic
Order: out -> stage/previous; record -> stage/previous.txt; stage/CAPTURED -> record (installed=True); stage/cache -> out (last). Handler restores previous cache if out is missing, unlinks the new record if installed, puts previous.txt back. Walking every failing step (out move, record move, record install, cache install): each leaves the old cache and old record, never a new cache with an old record, and the message "the previous capture is kept" is true. First capture (no previous) works. Success removes the previous via rmtree(stage); no aside dir is left on a handled failure.

Residual (low, not blocking):
- R1: a failure inside the restore itself (a second OSError in the handler) or a KeyboardInterrupt/SIGKILL between the aside moves and the final rename skips or pre-empts the restore, and `finally: rmtree(stage)` (on KeyboardInterrupt) deletes the previous capture held in the stage. Window is microseconds, and git history holds the previous fixtures, so recovery is `git checkout`. Fix if wanted: only rmtree the stage when the restore succeeded.
- R2: after a hard kill (SIGKILL) halfway, a hidden `.capture-*` dir with the previous cache remains beside the fixture and out may be missing. Re-running is safe (new mkdtemp, no clash; the record is moved aside only if present) but the leftover dir is never cleaned; delete it by hand and make sure it is not committed (`git status` shows it as untracked).
