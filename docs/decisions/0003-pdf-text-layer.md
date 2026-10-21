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

<!-- RESULTS PENDING: to be filled in by the controller after the 24 readings (6 PDFs x A/B x 2
runs). Verbatim transcriptions stay in a working file, not in this commit. -->

| Trap | A run 1 | A run 2 | B run 1 | B run 2 |
|---|---|---|---|---|
| control | | | | |
| digits | | | | |
| sign | | | | |
| columns | | | | |
| missing_line | | | | |
| scale | | | | |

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

<!-- DECISION PENDING: the controller states which branch applied, with the counts. -->

## Consequences for later plans

- Plan 6: `pdf-import` includes a `rasterise(pdf, page) -> png` helper and the skill instructions
  tell Claude to read PNGs for the cross-check.
- Plan 6 adds the six trap PDFs (or their generator) to its seeded-failure tests.
- Prerequisite for Plan 6: `poppler-utils` installed by Josemi.
