# SDD ledger — Plan 5 (ESEF/IFRS)

Owner (2026-10-31, live): after Plan 4 merged (e384b71), "Dale" → continue with Plan 5 the same way as Plan 4: plan (Opus planner), two independent Sonnet reviews, amendments, scoped re-review, then implementation with parallel Sonnet implementers and per-task fresh Sonnet reviews, final Opus review, full mutate, merge into main.
Constraints carried: no live SEC/Alpha Vantage calls, no real config, no vault, Josemi's Pluxee analysis stays unread (Plan 7). Tests are offline (tests/conftest.py blocks the network). Any ESEF test data must be frozen fixtures in the repo; fetching public ESEF filings to build fixtures is a decision for the planner to state explicitly (source, licence, size) — live calls never in tests.
