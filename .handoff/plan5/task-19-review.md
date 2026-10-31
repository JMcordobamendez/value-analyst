# Review of Task 19 (a4791ef, diff 5f2f8eb..a4791ef)

Verdict: CHANGES

Figures as seen: tests/test_skill_contract.py + tests/test_skill_template.py 25 passed; ruff no output;
`mutate --task p5-19` KILLS by assertion 7, by error 0, unknown 0; once-check 2079 rows, 0 bad, 7 rows p5-19;
git status clean. Not run: the full suite (not asked).

What I verified against src/valor/cli.py and by running the CLI offline on the invented ESEF world
(`find`, `fetch`, `accounts`, `gaps`, `metrics`, `report-tables`):
- find by LEI/ISIN: `more`, `note`, `esef_search`, `gleif` exist (cli.py:322-336, 360-363); `candidates.reason` null or not_indexed.
- `--primary` without `--sec`: `usage`, exit 1 (cli.py:374).
- two stored ESEF companies on one ticker at fetch: `ambiguous`, exit 2, candidates by LEI (cli.py:~460).
- SourceRefused is re-raised in find and fetch (cli.py:333, 360, 392); code `fetch`, exit 1 (tests/test_esef_cli.py).
- identity table: absent id is "—" (report.py:1067), CIK crosses only (cli.py:236-240).
- ESEF options on an SEC registrant: `usage` (cli.py:~480).
Those claims are right.

## Findings

### 1. HIGH - SKILL.md:78-90 and every later step - a two-source company cannot be read by `<TICKER>`
Failure scenario (run offline): `valor fetch <LEI> --years 12 --ticker EJM --sec EJM` (exactly what step 2 says)
then step 2's own `valor accounts EJM --years 10 --table` answers `ambiguous`, exit 2
("ticker 'EJM' is ambiguous: it matches lei:..., sec:0000888888"). Same for `gaps`, `metrics`, `report-tables`
and the rest, because after `--sec` the ticker is shared by the `lei:` company and the `sec:` one. The skill uses
`<TICKER>` in every step 2-12 and only mentions LEI / `sec:<CIK>` inside the fetch paragraph. A literal agent
either asks Josemi "which one?" (rule: never choose) about something the skill could answer (the primary is the
`lei:` company), or picks the `sec:` one and analyses the 20-F, not the primary. docs/decisions/0010 ("Limits")
and README.md:152-154 both say this: "`accounts` or `metrics` by that ticker answer `ambiguous` (exit 2) and are
asked by the LEI or by `sec:<CIK>`". The skill never carries it over.
Fix: add to step 2, after the `--sec` text: "With `--sec` the ticker is then shared by the ESEF company and its
20-F, so every command after fetch (`accounts`, `gaps`, `metrics`, ...) answers `ambiguous` (exit code 2) by that
ticker: use the LEI of the ESEF company (the primary source) for all of them. Do not ask Josemi." Keep the
"`<TICKER>`" in later steps but say once that for a company with `--sec` it means the LEI. Add a contract test
that this sentence exists (or run `accounts` by ticker in the ESEF world and assert exit 2, so the claim is pinned).

### 2. MEDIUM - SKILL.md:84-85 - `sec:<CIK>` is offered where it does not work
The sentence "ask Josemi which and use its LEI (a stored company is also asked by its LEI, or by `sec:<CIK>` for
its 20-F)" sits in the `fetch` paragraph. `valor fetch sec:0000888888` answers `not_found` ("no SEC registrant
matches 'sec:0000888888'", exit 1); only the reading commands (`gaps sec:0000888888` works) take it. Re-fetching the
20-F is `fetch <LEI> --sec <TICKER>`.
Fix: say "the reading commands (`accounts`, `gaps`, `metrics`) also take `sec:<CIK>` for the 20-F; `fetch` does not".

### 3. MEDIUM - contract.toml `[commands.find]`/`[commands.fetch]` errors - `unsupported_query` is missing
`valor find ES0000000009` (an ISIN with a wrong check digit; `is_isin` fails, the query goes to the SEC client) gives
`{"error":"unsupported_query","message":"ISIN lookup is not available yet; use a ticker or a name"}`, exit 1
(sec/client.py:136, cli.py:114). The code is not in the contract (rule 7 says read by code, and the contract is the
only list) and the message is wrong for the skill, which now tells Josemi he can give an ISIN. The contract test
misses it because the code is mapped from an exception class, not raised as `CliError("...")`. Same for `fetch`.
Fix: add `unsupported_query` to `find` and `fetch` errors and one sentence in step 1: "an ISIN or LEI that does not
pass its check digit is not looked up (`unsupported_query`): ask Josemi to check it; do not retry with a guess."

### 4. LOW - SKILL.md:87-88 - "the Ficha says why" is false
The identity table (report.py:1072-1089) shows "Fuente principal" but not why. `chosen_by` is only in the fetch
answer's `cross_check` and is not in the contract reads. An agent will write a reason in the note that nothing shows.
Fix: delete "the Ficha says why", or add `cross_check.chosen_by` to `optional_reads` and tell the agent to quote it.

### 5. LOW - SKILL.md:66-69 - literal value of `reason`
The engine emits `"reason": "source_unavailable:not_indexed"` (esef/client.py:41), the skill says the reason "is
`not_indexed`". The implementer's adaptation 3 ("no `source_unavailable:...`") is wrong for the find candidate; it is
only right for the `fetch` error code. An agent that compares the string finds no match and goes on.
Fix: write "`reason` is `source_unavailable:not_indexed` (the fetch error code is `not_indexed`)". The vocabulary word
stays valid because the substring is in SOURCE.

### 6. LOW - references/research.md:10 - kept sentence now contradicts
"This plan analyses US filers (SEC)." is followed three lines later by the ESEF paragraph. The reader is told twice
what the plan covers. Kept for p4-14/test "US filers", but it reads as a contradiction. Fix: "This plan analyses US
filers (SEC) and, below, European ESEF filers." and keep the substring "US filers" the test needs (the p4-14 row pins
`the engine asks for 30`, not this sentence, so the sentence may be changed; check the row of p4-13 first).

### 7. LOW - SKILL.md:110-112 - kept sentence out of place
"PDF import is a later plan: if `valor find` gave `total` 0 ..." now follows `valor accounts` in step 2, where `total`
0 would have stopped the run in step 1. Not wrong, but a reader could think a fetch can follow a `total` 0. Fix: move
it to step 1's `total` 0 bullet.

### 8. LOW - SKILL.md:~170 - `valor fx USD`
Unchanged text: "`valor fx USD` (the reporting currency of the company and of its peers...)". For an EUR or GBP filer a literal
agent runs `fx USD` only. Fix: `valor fx <CCY>...` with the currencies of the company and the peers.

### 9. LOW - SKILL.md:62-64 - `esef_search`/`gleif` only said under `total` 0
If SEC finds the company (a 20-F filer) and the ESEF search failed (`esef_search` set; seen in the run above), the
instruction to say so is under the "total is 0" bullet; the header sentence "(a register that cannot be asked is
said, never skipped)" covers it only generally. Fix: move the sentence out of the bullet.

### 10. LOW - tests do not pin the semantic claims (answers item 4)
They pin: option names exist (parser), fields exist (answers), `exit code N` pairs (via the regex), the re-fetch sentence
and two mutation points. They do not pin: `--primary` without `--sec` is `usage`; SourceRefused stops the run; "only the
CIK crosses"; bare "—"; ticker ambiguity after `--sec` (finding 1); the `reason` value (finding 5). Deleting those
sentences, or changing "exit code 2" for the pair at SKILL.md:84, would... the pair is pinned (good), but the others pass.
The seven p5-19 rows are meaningful but all are contract/option existence; rows 2 and 3 duplicate checks that already
existed (option and field existence). Fix: add rows/tests for the sentences of findings 1, 3 and the SourceRefused one.

### 11. INFO - checks 2, 3 and 5
- No path found where the skill invents a figure or converts a currency: "another currency is never converted",
  `note_only` goes to "Lo que no sé", conflicts are "—" with both values, no price given by the skill.
- The kept sentences (p4-13 "`valor find` gave `total` 0"; p4-14 "US filers") do not contradict the engine, only read
  oddly (findings 6, 7).
- Consistent with docs/decisions/0010-esef-ifrs.md and README.md except finding 1. The claim "Alpha Vantage gives only US
  symbols" comes from the plan (line 8755) and is not verified in the repo (docs/decisions/0001 never probed it); it is
  written as fact. Suggest "expect" wording was already used; acceptable.
- research.md says governance and remuneration reports are "all tier A once stored": the report of a company published on
  its own site would be tier B (research.md table). Acceptable only if taken from the mechanism; suggest "tier A from the
  mechanism, B from the company's site".
