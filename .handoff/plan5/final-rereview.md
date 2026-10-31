# Plan 5: re-review of the final fix round (F1-F8)

Scope: `git diff ce98b64 8f09075`, with the worktree detached at 8f09075 and clean.

**Verdict: CHANGES.** All eight findings are fixed. The F3 fix adds a new skill route (N1) that leaves an override unapplied; it is narrow but real. N2 is a small cosmetic regression from the F4 fix.

## What was run

- Targeted pytest: test_precedence, test_esef_cli, test_identity_table, test_skill_esef_claims and test_skill_contract. Result: 91 passed.
- `tools/mutate.py --task p5-final`: 9 of 9 KILLED, all by assertion.
- The scratchpad repros (repro_ccy, repro_comp, repro_ticker), plus the F4 sequence and the F8 check with no SEC contact.

## Per finding

| # | Status | Evidence |
|---|---|---|
| F1 | FIXED | `repro_ccy.py --primary sec`: accounts USD and metrics USD, with revenue 2020-2025 from sec_xbrl. cli.py `_analysable` takes `other.currency` when the 20-F is primary. The new test also checks the switch back to EUR with `--primary esef`. |
| F2 | FIXED | `repro_comp.py`: capex_ppe 2022 is -55000000 from sec_xbrl with reason None (before: None, no_filing_for_year). 2022 is in `compared_years`, with 12 agreed and 0 conflicts. Own ESEF years 2023-2025 stay ESEF, whole. Own years come from `detail.esef.reports`, which uses the same label as the facts (`fiscal_year_label` / `build_year_labels`). If it is missing, the old behaviour applies. |
| F3 | FIXED (see N1) | `gaps <LEI>` gives `primary_gaps = sec:0000888888` with the SEC as primary, and None after `--primary esef`. It is in contract.toml, and SKILL step 3 routes to it. |
| F4 | FIXED (see N2) | `fetch --sec --primary sec`, then `fetch L`, then `fetch L --sec EJM` keeps `sec_xbrl`, with chosen_by "kept from the earlier fetch (...)". `--primary esef` restores it. |
| F5 | FIXED | README, decision 0010 and SKILL now limit "ambiguous" to the case where `--ticker` equals the SEC ticker. Otherwise the SEC ticker names the 20-F alone. repro: `fetch L --ticker EJMX --sec EJM` then `accounts EJM` gives sec:0000888888, exit 0. |
| F6 | FIXED | README now says two lines (amort_other, provisions) got IFRS candidates; other_finance_costs has none, and client_funds_obligations is an extension (plan 7). |
| F7 | FIXED | `precedence.relabel_events` maps by `period_end` and falls back to the `_relabel` shift. It is used both ways in `_analysable`. Tests cover a year to March, an event with no period end, and an event whose end wins over a wrong label. |
| F8 | FIXED | With an empty HOME and no UA, `find ES0000EJEMP4` and `fetch ES0000EJEMP4` both give `unsupported_query`, exit 1. `_ISIN` is anchored, and valid ISINs and LEIs are handled before the refusal. |

## Side effects checked

- **`cross_check_years` [2020, 2021, 2022]** is the intended rule, not a weakened test. FY2022 is only a comparative in the FY2023 ESEF report, and the 20-F reports it as its own year. So it is now taken from the 20-F, and its comparative lines are still compared: it also appears in `compared_years`, and the conflicts are still asserted to be `[]`. The identity table's "SEC: 2020-2022" follows from this. A new precedence test also asserts the old outcome when `own_years` is not passed.
- **Re-anchored rows keep their intent:**
  - p5-14 "20-F never read": the `_facts` return becomes `return own`.
  - p5-14 "--primary ignored": `if primary != ...` becomes `if False`.
  - p5-14 "20-F basis events lost": the relabelled other-source events are dropped.
  - p5-19: the anchor moved to "use it. Do not ask Josemi ..." because the sentence was split. The mutation (LEI to ticker) is the same.
  - The p5-13 row was disambiguated: the implementer says the unit/currency line was duplicated in the source. I did not find a p5-13 hunk in the mutations.toml diff; the implementer's p5-13 11 KILLED count is accepted.
- **Mixing within a year (accepted, documented):** in a comparative-only year, a line the 20-F lacks, or has as null, keeps the ESEF comparative figure (`_from_comparative`, tested). Values present in both are compared, so this is benign. However, the module docstring still says "never line by line across sources within one year" (precedence.py:6-7). A one-clause caveat would fix it. This is not blocking.

## New findings

**N1 MED-LOW: the SKILL step 3 route sends overrides to `sec:<CIK>`, but they are never applied when the ESEF `--ticker` is the SEC ticker.**
- Where: plugin/skills/value-analyst/SKILL.md:132-135 and cli.py:645-651 (`ref = company.ticker or company.company_id`).
- Scenario:
  - Run `fetch L --ticker EJM --sec EJM --primary sec`, then `override sec:0000888888 ifrs-full:Revenue revenue --from ... --to ... --reason x`.
  - The answer's `next` says "takes effect at the next `valor fetch EJM`".
  - `fetch EJM` resolves to `lei:529900EJEMPLOIND0044`, not to the 20-F (it gave company_id lei:..., exit 0).
  - The kept-link path (cli.py:430-438) only re-merges the stored 20-F; it does not re-fetch it. So the override is never applied, and the analysis, which reads the 20-F, does not change. `valor gaps EJM` is ambiguous in this configuration.
- Fix:
  - SKILL step 3 should say that an override on `sec:<CIK>` takes effect with `valor fetch <LEI> --sec <SEC ticker>`.
  - Better: when the overridden company is the cross-check of a stored `lei:` company, make `next` name `valor fetch <LEI> --sec <ticker>`.
  - Add a test.

**N2 LOW: `chosen_by` nests on every re-fetch.**
- Where: cli.py:454-456.
- Scenario: after three `fetch L --sec EJM` runs following `--primary sec`, chosen_by is "kept from the earlier fetch (kept from the earlier fetch (kept from the earlier fetch (the option --primary)))".
- Impact: it grows without bound in the stored detail, and the skill quotes it to Josemi.
- Fix: keep the root reason, e.g. strip an existing "kept from the earlier fetch (" prefix, or store `chosen_by` once and add a `kept: true` flag.
