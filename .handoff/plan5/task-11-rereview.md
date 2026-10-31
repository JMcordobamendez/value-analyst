# Re-review Task 11, 4067a35 vs 1a12dc1

Verdict: APPROVE.

Gate: tests/test_esef_pipeline.py 23 passed; ruff no output; mutate p5-11 21 KILLED ("KILLS by assertion 16, by error 5, unknown 0"); once-check 2002 rows, 0 bad; git status clean (before this file).

## Findings 1-6
1. Atomicity test: FIXED. It now fails in `derive` (after the company and the documents were written, asserted via `seen`) on a fresh store and docs dir, and asserts company, facts, gaps, documents and files are gone. Two new rows (`store.atomic()`, `_remove_created`) are KILLED by assertion.
2. SourceRefused swallowed: FIXED. `except SourceRefused: raise` in both package and report blocks; test parametrised over .json/.zip/.xhtml; three rows KILLED.
3. Untested branches: FIXED. Tests and rows for years window, newest-vs-oldest financial check, unread note, `filed`, `fetched_on` default, null-valued guard; all KILLED.
4. Twin conflict provenance: FIXED. `dataclasses.replace` keeps unit, currency, scale, flags and `original_document`; test covers it and the empty-figure case.
5. ValueError narrowing: FIXED (judged below).
6. Mutation rows: FIXED. 12 new rows, all meaningful and killed.

## Narrowing of point 5: acceptable
`DocumentTooLarge` subclasses ValueError, and `DocumentTooDeep` subclasses it, so the two real "unscannable" cases (size cap, parser stopped/too deep) are still recorded. Reading `store_document`/`html_to_text`/`_decode`: bad encoding cannot raise ValueError (BOM codec or utf-8 with cp1252 fallback and `errors="replace"`); control characters the tree rejects with ValueError are stripped by `_clean` before assignment; xml-declaration str input is handled; empty/comment-only gives "" or `etree.ParserError`, both caught inside. A "malformed archive" is not a store_document path (the package is read by `read_package`, whose `PackageError` is caught separately). Remaining raisers (sqlite, OSError on write, `_safe_name`) are real bugs/environment failures that should abort the transaction. Residual LOW: an lxml `XMLSyntaxError` or `RecursionError` from a pathological document is neither ValueError nor DocumentTooLarge and was not caught before either, so behaviour there is unchanged.

## KeyError death of the "identities" row: acceptable
With `identity_results = []`, `_passed` yields no `bs_balance` key and the test's `company.detail["integrity_passed"]["bs_balance"]` raises KeyError. That is the mutation being detected by the very assertion that reads the identity result (the test would fail either way); the mutate tool classifies it as an error-kill, not a survivor. Same for the `sources` row. Cosmetic: an `in`-style assertion would report it as an assertion kill.
