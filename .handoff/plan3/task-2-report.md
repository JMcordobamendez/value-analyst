# Task 2 report
Status: DONE. Commit on feat/plan3-t2 (see git log).
Done: silence_http_logging, RedactingFilter in src/valor/http.py; quote.http_get resets level; 6 tests in tests/test_http.py; 7 mutations (task "p3-2") in tools/mutations.toml.
RED: 6 tests failed (brief said 5; the 6th is the stacking test, also AttributeError).
Gate: VALOR_REQUIRE_GOLDEN=1 pytest: 2388 passed; ruff silent; mutate --task p3-2: 7 KILLED; tree clean after.
Notes: the brief's mutation label is "p3-2" so `--task 2` gives NO_MUTATIONS; I ran `--task p3-2`. The .venv install points at the main repo src, so I ran with PYTHONPATH=<worktree>/src for the mutate.py/pytest runs (pytest already has pythonpath=src).

## Fix round 1
I1: subprocess tests (valor.http and valor.quote, logging.basicConfig(INFO) first): quiet by default, redacted when the level is raised after import; row deleting the import-time call is KILLED.
M1: parametrised tests for apikey/APIKEY/api_key/api-key/x_apikey/key/token/Token/access_token; rows for case, token, key alternatives KILLED.
M2: regex now `([\w-]*(?:key|token))(=|%3d)` (case-insensitive), covers key=, api-key=, x_apikey=, apikey%3D; docstring promises only that.  Row for %3d KILLED. (A "prefix" mutation would survive by equivalence, so no row.)
M3: autouse fixture restores httpx/httpcore levels and filters; the mock client is closed.
M4: docstring notes the level override. M5 acknowledged: the 6th failing test was the quote-level one.
Gate: 2403 passed (VALOR_REQUIRE_GOLDEN=1), ruff silent, 12/12 p3-2 mutations KILLED, git status clean. No monitors left running.
