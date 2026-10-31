# Plan 5: second re-review (N1, N2, M)

Scope: `git diff 8f09075 fda92a3`, with the worktree detached at fda92a3 and clean.

**Verdict: APPROVE.**

## What was run

- Targeted pytest: test_precedence, test_esef_cli, test_identity_table, test_skill_esef_claims and test_skill_contract. Result: 93 passed.
- `tools/mutate.py --task p5-final`: 12 of 12 KILLED, all by assertion. That is the 9 earlier rows plus 3 new ones.

## The three items

| Item | Status | Evidence |
|---|---|---|
| N1 | FIXED | I re-ran `ovr.py` with `fetch L --ticker EJM --sec EJM --primary sec` and then an override on sec:0000888888. Its `next` now names `valor fetch 529900EJEMPLOIND0044 --sec EJM`, which is what `_refetch_command` (cli.py:622) returns; `override remove` names the same command. The new test runs that command and checks the effect is `applied` and the LEI revenue for 2025 carries `override_id`. SKILL step 3 says the same. |
| N2 | FIXED | cli.py:455-458 keeps the first reason. The new test runs three re-fetches and gets one value: "kept from the earlier fetch (the option --primary)". |
| M | FIXED | `_from_comparative` now always returns the 20-F's fact, and a gap keeps its own reason and source. A comparative counts as agreed or as a conflict only when both sides have a value. The module docstring at precedence.py:6-15 states the ruling. The test that kept the comparative was replaced by one where 20-F revenue 2022 = None gives (None, sec_xbrl, not_tagged) and the agreed count is 2. The new mutation row "the ESEF figure fills the 20-F's gap" is killed. `repro_comp.py` is unchanged from round 1: capex 2022 is -55m from sec_xbrl, and 0 conflicts. |

## Residual notes (not blocking, no new defect)

- In `merge`, the comparative-only branch needs a 20-F twin row (precedence.py:131-132). With no twin row, the ESEF comparative is kept. That cannot happen with stored data: the store pads every chart line in every year. I checked that both sec: and lei: hold 89 lines in each of FY2014-2025. Only hand-built fact lists can reach it.
- The override note still says "`valor gaps EJM`". When the ESEF ticker is the SEC ticker, that answers `ambiguous`. This was there before and is cosmetic; `gaps sec:<CIK>` works.
