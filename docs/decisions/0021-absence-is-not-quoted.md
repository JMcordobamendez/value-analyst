# 0021 — An absence recorded from the page is not quoted as a zero

Date: 2026-12-27. Question: `valor printed-measure ... --effect absent` (or `--absent`) says that a report
shows there is none of an item. It counts as 0 in a sum, and the note could quote it as a figure: a hybrid
coupon recorded as absent read «0,0 M EUR» while the table of the same report said «no hay». Found in a review
of the machinery of recorded figures, and checked by `tests/test_printed_review.py`
(`test_an_absence_is_never_quoted_as_a_zero`).

## Decision

- **Every record with the effect `absent` is a reference without a value**, with its reason
  (`recorded_as_absent`; for an item of the operating result, the reason it already had). The prose says that
  there is none; it does not quote a number.
- **It still counts as 0 where terms are added** (`calc.signed`): only what can be quoted changes.

## What it changes

This is intended, also for `hybrid_coupon`, which could be quoted as a zero before. Do not undo it to give the
note its «0,0» back.
