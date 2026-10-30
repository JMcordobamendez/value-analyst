# Task 2 review: httpx/httpcore logs never carry the key or the contact

Reviewed: worktree .worktrees/plan3-t2, feat/plan3-t2, 58d663d..3ada312 (one commit, 4 files, +150).
Checked by running: tests/test_http.py (36 passed), ruff (silent), full suite with VALOR_REQUIRE_GOLDEN=1
(2388 passed), `tools/mutate.py --task p3-2` (7 KILLED, `git status` clean afterwards), plus my own
mutations and probes on a scratch copy outside the repo. No network, config.toml not read.

## Verdicts
- Spec compliance (against the brief): CUMPLE. Code, tests and the 7 mutation rows are byte-for-byte what
  the brief prescribes; only the 4 listed files changed; commit message and identity are right. The brief's
  `git add` omitted quote.py; the implementer correctly committed it.
- Quality: CHANGES (1 Important, 4 Minor, 0 Critical).

## Critical
None.

## Important

### I1. The import-time defence is untested: removing it leaves the whole suite green and leaks the key (CONFIRMED)
src/valor/http.py:74 (`silence_http_logging()` at module level) is the first defence of the brief
("se fija en WARNING al importar valor.http"). Nothing tests it:
- tests/test_http.py:285 `test_importing_the_fetcher_keeps_the_http_libraries_quiet` does not import
  anything; it sets DEBUG and calls `silence_http_logging()` by hand. Every other new test also calls the
  function itself, or goes through `_httpx_transport` / `http_get`, which call it.
- No row of the p3-2 table removes that line.
Evidence: on a scratch copy with only that line deleted, `pytest tests/test_http.py` gives 36 passed
(mutate.py run of the same change: SURVIVED). In a fresh process with that line deleted:
`logging.basicConfig(level=INFO); import valor.http; httpx.Client(MockTransport...).get(".../q?apikey=SECRET123")`
prints `httpx|HTTP Request: GET https://example.test/q?apikey=SECRET123 "HTTP/1.1 200 OK"`. With the real
code the same script prints nothing. This is exactly the scenario the brief's Context describes
(`basicConfig(level=INFO)` plus a library user).
The same hole covers the "only imports valor.quote" claim (brief decision 2): the test at :300 checks the
level reset inside `http_get`, but nothing proves that importing `valor.quote` alone installs the filter and
fixes the levels (it works only because quote.py:39 imports valor.http).
Fix: a subprocess test in the style of tests/test_instance.py:585, one for `import valor.http` and one for
`import valor.quote`: run `python -c "import logging,sys; logging.basicConfig(level=logging.INFO);
import valor.<mod>; import httpx; httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200))).get('https://example.test/q?apikey=SECRET123')"`
and assert `SECRET123` and `HTTP Request` are both absent from stderr, and (separately, with the level raised
afterwards) that the line appears redacted. Add the mutation row
`old = "\n\nsilence_http_logging()\n\n\ndef _httpx_transport"` / `new = "\n\n\ndef _httpx_transport"`
(task p3-2) and see it KILLED. The brief prescribed the weak test, so the root cause is the brief, but the
gap is real and cheap to close.

## Minor

### M1. Regex alternatives and case-insensitivity are untested (CONFIRMED)
src/valor/http.py:52. The brief says the filter hides `apikey=`, `token=` and any e-mail. Only `apikey=` is
exercised (tests/test_http.py:315). On the scratch copy: changing `(apikey|api_key|access_token|token)` to
`(apikey)` SURVIVED, and dropping `(?i)` SURVIVED. Fix: one parametrised test over `APIKEY=`, `token=`,
`access_token=`, `api_key=` with the two matching mutation rows. No current code path sends anything but
`apikey=`, so this is coverage, not behaviour.

### M2. The filter is pattern-based, so the docstring over-promises (CONFIRMED by probe, not a current path)
src/valor/http.py:56-57 says "the line that leaves has no key". Probe with the filter installed and the
level raised: `?key=SECRET123`, `?api-key=SECRET123`, `?apikey%3DSECRET123`, `?x_apikey=SECRET123` and
`?password=SECRET123` all print the secret. Alpha Vantage always sends `apikey=` (quote.py:316) and the
fetch path knows the real key, so nothing leaks today; but the guarantee is "the parameters named in
_QUERY_SECRET", not "the key". Fix: soften the docstring, or let `silence_http_logging` accept the known
tokens and pass them to `redact(..., tokens=...)` (redact already handles percent-encoded forms).

### M3. Tests leave the global httpx logger in a modified state until the code under test fixes it (CONFIRMED by reading)
tests/test_http.py:285-312 set the `httpx` logger to DEBUG without restoring it. They pass only because the
code under test resets it; on a regression (or with mutation rows removing the reset) the DEBUG level leaks
into every later test of the process. `_mock_client()` (:281) is also never closed. Fix: a small fixture that
saves and restores the levels of `httpx`/`httpcore` (and the filter list).

### M4. `silence_http_logging` overrides an application's deliberate level on every request (by design)
src/valor/http.py:67-68, :78, quote.py:301. A host that set `httpx` to ERROR/CRITICAL is moved to WARNING at
import and at each request, and nobody can turn httpx/httpcore debugging on while using valor. It follows the
brief ("alguien puede bajarlo entre medias"), and httpx 0.28.1 / httpcore 1.0.9 emit nothing at WARNING, so
no harm today; worth one line in the docstring so the Plan 4 skill author knows.

### M5. Report inaccuracy (trivial)
task-2-report.md says the 6th failing test "is the stacking test". Verified on the pre-fix source: the brief's
`-k` selects exactly 5 (stacking among them); the 6th is `test_the_quote_request_resets_the_level_too`
(`assert 10 == 30`), which the `-k` expression does not match. Behaviour is right, the explanation is not.

## Paths I tried to break and could not (so they are not findings)
- httpx 0.28.1 logs only at `_client.py:1025/1740` (`logger.info`, logger `httpx` exactly, not a child), so
  a filter on `httpx` covers it; the filter runs before any handler, so root/other handlers see the redacted
  record. `%` in the URL is safe because `record.args = ()` stops re-formatting.
- httpcore 1.0.9 DEBUG traces carry host, port, `<Request [b'GET']>`, `<Response [200]>` and response
  headers; `URL.__repr__` (which includes `target`, the query) is never passed to `Trace`. Confirmed by
  reading `_sync/*.py` (kwargs of every `Trace(...)`). Fixing both at WARNING is enough, as the brief says.
- `HTTPStatusError`/`raise_for_status` is not used anywhere in src. `http_get` raises
  `QuoteError(type name) from None` (no URL, no cause). `_httpx_transport` redacts `url: exc` with the User-Agent
  and the e-mail pattern. `cli.py:771` redacts the VALOR_DEBUG traceback with the key as token.
- Warnings: httpx's `warnings.warn` calls are deprecations with no URL.
- Only users of httpx: http.py, quote.py, tools/capture_quotes.py (public `demo` key; imports valor.quote so it
  is covered anyway).
- The new `valor.quote -> valor.http` import creates no cycle and does not break the lazy-import guard at
  tests/test_instance.py:585 (valor.sec.instance does not import quote).
- Every new test fails on the pre-fix source (6 failed, 30 passed on 58d663d src). The 7 mutation rows are all
  KILLED; their TOML escaping matches the source text exactly. `return True`->`False`, filter on httpcore
  instead of httpx, httpcore not silenced and "only the first character redacted" are also KILLED.

# Re-review round 1 (3ada312..e0e8d2b)

Ran: tests/test_http.py 51 passed; ruff silent; full suite with VALOR_REQUIRE_GOLDEN=1 2403 passed;
`mutate.py --task p3-2` with PYTHONPATH=<worktree>/src: 12/12 KILLED; `git status` clean afterwards.
Extra mutations and probes on scratch copies outside the repo. No network, no config file.

## Verdicts
- Spec compliance (the four findings): CUMPLE. I1, M1, M2, M3 are fixed; M4 (docstring) and M5 are handled too.
- Quality: APPROVED, with 1 new Minor (a regex regression to fix in passing). 0 Critical, 0 Important.

## Findings I1, M1, M2, M3: status
- I1 FIXED (re-ran the probe). Scratch copy of e0e8d2b with the import-time `silence_http_logging()` deleted:
  4 failed, 47 passed; the four failures are the new subprocess tests, both modules
  (`test_importing_the_module_keeps_the_http_libraries_quiet[valor.http|valor.quote]` and
  `..._installs_the_filter_that_survives_a_raised_level[valor.http|valor.quote]`). The subprocess does use the
  copy's src (PYTHONPATH is set from the test file's own path; the mutant was seen). My earlier standalone
  probe (`basicConfig(INFO); import valor.http; apikey=SECRET123`) now prints nothing on the worktree. The
  new row "importing valor.http does not silence the libraries" is KILLED. The tests are not vacuous: the
  second one proves the request does reach stderr when the level is raised, and `check=True` turns a crashed
  child into an error rather than a pass.
- M1 FIXED. Parametrised over apikey/APIKEY/api_key/api-key/x_apikey/key/token/Token/access_token
  (tests/test_http.py, `test_httpx_log_lines_hide_the_value_of_any_key_or_token_parameter`); rows for
  case-sensitivity, no `token`, no `key` are KILLED.
- M2 FIXED and the docstring now promises only what is done. Re-ran the probe on the worktree with the level
  raised: `key=`, `api-key=`, `x_apikey=`, `Key=`, `apikey%3D`, `apikey%3d`, `next=%2Fp%3Fapikey%3D...` all print
  `<redacted>`; `keyword=hello&function=...` is untouched (no false positive); `password=`, `secret=`, `sig=` and
  path segments still print, as the docstring says ("Other parameter names are not recognised"). `monkey=`
  is over-redacted, harmless. The `%3d` row is KILLED.
- M3 FIXED. The autouse fixture (tests/test_http.py `_restore_http_loggers`) saves and restores level and filter
  list of both loggers; `_get` closes the client. It does not make the stacking test order-dependent.
- M4 handled (docstring of `silence_http_logging`); M5 acknowledged in the report.

## New findings

### N1 (Minor, CONFIRMED). The widened regex is quadratic in the length of a word run
src/valor/http.py:52 `r"(?i)([\w-]*(?:key|token))(=|%3d)[^&\s\"']+"`. The leading `[\w-]*` is greedy and, with
no anchor, is retried from every start position, so a long run of word characters with no `key=` costs O(n^2).
Measured on `"GET https://h/" + "a"*n` (this regex vs the previous round's, vs the existing e-mail regex that
runs in the same filter): n=4000: 0.41 s / 0.0001 s / 0.08 s; n=8000: 1.6 s / 0.0002 s / 0.35 s;
n=16000: 7.4 s / 0.0003 s / 1.3 s; n=32000: 36.6 s. A first probe with n=100000 did not finish in 100 s.
Reach: only when someone has raised the httpx level (the filter does not run at WARNING), and the logged URL
needs a multi-KB run of `[\w-]` (a SEC redirect `Location` can be up to h11's 16 KiB header limit). So it is a
stall, not an exploit, and the e-mail regex already has the same shape at about a fifth of the cost; hence Minor.
The prefix adds nothing: removing it (`((?:key|token))(=|%3d)...`) gives identical output (the tests and rows
do not see it: scratch row SURVIVED, which is the equivalence the implementer already noted) and is linear
(1,000,000 chars in 0.07 s). Fix: use `(key|token)(=|%3d)[^&\s"']+` with `\1\2<redacted>`.

### N2 (nit)
tests/test_http.py `_fresh_process` replaces any caller PYTHONPATH with the worktree src instead of prepending it.
Harmless here; `os.pathsep.join([_SRC, os.environ.get("PYTHONPATH", "")])` is safer.
