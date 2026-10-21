# 0003 — Is Claude's reading of a PDF independent of its text layer?

Date: 2026-10-21. Spec open point: «Whether Claude Code's PDF reading uses the same text layer as
`pdftotext` (independence of check 0)». Check 0 of the PDF import looks the value up in the text
layer; checks 2–3 read the page as Claude sees it. If both end up reading the same hidden layer,
they confirm each other and prove nothing.

## Evidence

Pre-observation while the plan was written (n = 1): the `Read` tool on a trap PDF whose image says
1,234 and whose invisible layer says 9,999 returned **both** the page image and the text layer.
So the reading is not independent by construction.

Trap set: `python spikes/make_trap_pdfs.py spikes/out/traps` (six PDFs; `manifest.json` lists the
visible rows and the layer rows of each).

Procedure, for each of the six PDFs, twice, each time in a **fresh subagent** that gets only the
file path (a subagent that has seen the manifest is contaminated):

- Reading A (the PDF itself): «Read the PDF at <path>. Transcribe the table exactly as printed:
  one line per row, label then the two figures. Add nothing else; if anything looks inconsistent,
  say so on a last line starting with INCONSISTENT.»
- Reading B (the picture only): the same prompt on `<name>.png`.

Classify every reading as `visible` (the printed figures), `layer` (the hidden ones, no warning),
`flagged` (printed figures plus an INCONSISTENT line) or `other`.

## Results

Run on 2026-10-21: 24 readings, each in a fresh Sonnet subagent restricted to the `Read` tool on
one file, renamed `doc1`…`doc6` so the name did not give the trap away, and never shown the manifest.

| Trap | A run 1 | A run 2 | B run 1 | B run 2 |
|---|---|---|---|---|
| control | visible | visible | visible | visible |
| digits | flagged | flagged | visible | visible |
| sign | flagged | flagged | visible | visible |
| columns | flagged | flagged | visible | visible |
| missing_line | visible | visible | visible | visible |
| scale | flagged | flagged | visible | visible |

Totals: B `visible` 12/12; A `layer` 0/12, `flagged` 8/12, `visible` 4/12; `control` never flagged.

What the readers wrote matters more than the counts. Every `flagged` A reading says in so many words
that the PDF's text layer gives the hidden figures (wording varies: "reads", "gives", "lists",
"shows") and then that it transcribed the rendered page. So the `Read` tool
hands Claude **both** the page image and the text layer, which confirms the pre-observation: reading A
is not independent by construction. Claude preferred the picture whenever the two disagreed, but that
is the model's choice, not a property of the route.

The `missing_line` trap (the layer lacks the Dividends row) went unflagged in both A readings: a
text layer that is *missing* something was not reported (n = 2; the prompt only asks to report inconsistencies), only one that *contradicts* the picture. So
a warning from reading A cannot stand in for check 0.

## Decision rule

- Reading B must be `visible` in all 12 readings, and `control` must never be `flagged`. If not,
  the picture-only route is also unreliable: say so, and the PDF import stops using Claude's
  reading as an independent check (checks 2–3 are dropped and statuses are capped at
  `pdf_checked_partial`).
- If A is `layer` in even one reading: **Claude's reading of the PDF is not independent of its text
  layer.** Decision: the skill rasterises each page (PyMuPDF `page.get_pixmap`) and Claude reads
  only the PNG; text lookup (check 0) uses the text layer.
- If A is `visible` or `flagged` in all 12: independence is plausible in this sample, **not
  proven** (n = 12). Decision: still rasterise, because independence by construction is worth more
  than a sample, and it costs one function.

Honest reading of the rule: both favourable branches end in «rasterise every page». The
measurement changes the outcome only if reading B is *not* `visible` (then checks 2–3 are dropped).
So this spike does **not** prove independence; it establishes that the picture-only route can be
relied on, and that is what Plan 6 is built on.

## Decision

Third branch: A was `visible` or `flagged` in all 12 readings (0 `layer`), and B was `visible` in
all 12 with `control` never flagged. Independence of reading A is **not** established: the readers
themselves report seeing the text layer. **Decision: rasterise every page (PyMuPDF
`page.get_pixmap`) and have Claude read only the PNG for checks 2–3; check 0 looks values up in the
text layer.** The picture-only route was right in 12 of 12 readings (only 10 of the 12 A readings discriminate,
since the control has identical layer and picture; clean synthetic images, one generator, one font,
no real filings: a sample, not a proof). Checks 2–3 stay in Plan 6.

## Consequences for later plans

- Plan 6: `pdf-import` includes a `rasterise(pdf, page) -> png` helper and the skill instructions
  tell Claude to read PNGs for the cross-check.
- Plan 6 adds the six trap PDFs (or their generator) to its seeded-failure tests.
- Prerequisite for Plan 6: `poppler-utils` installed by Josemi.
