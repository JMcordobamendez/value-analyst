# 0004 — WeasyPrint for the PDF report

Date: 2026-10-21. Spec open point: «WeasyPrint's handling of `break-inside: avoid` on the real tables
(fallback Chromium as in obsidian-pdf)». The summary is at most two pages (Josemi, 2026-10-21).

## Evidence

`python -m pytest tests/test_weasy_probe.py -v` on the executor's machine (Python 3.14.4, WeasyPrint
70.0, PyMuPDF 2.0): 5 passed in about 9 s. Full suite: 6 passed.

Observed while the plan was written and confirmed by the run (WeasyPrint under Python 3.14, 2026-10-21):

- A table with `break-inside: avoid` that does not fit the rest of a page moves whole to the next
  page (no split). **Negative control** (the test renders the same HTML twice): with 29 filler
  lines and a 25-row table, *without* the rule the table straddles pages 1 and 2 (`split_tables`
  = `["straddler"]`); with it, it starts on page 2. A first version of the test used 38 filler
  lines, which pushed the table to page 2 with or without the CSS, so it could not fail for the
  reason it claimed to test.
- A table taller than a page **is split anyway**: CSS cannot fix it, so `check-pdf` must detect it
  (`split_tables`) and the renderer must cut long tables by sections beforehand.
- A named `@page wide { size: A4 landscape }` gives a landscape page, **but only if the anchors
  are inside the element that carries `page: wide`**: an anchor placed before the table stayed on
  the previous portrait page. Rule for the renderer: every table sits in a wrapper `div.tbl`, and
  the invisible start/end anchors are inside the wrapper.
- Invisible anchors (`font-size: 0.1pt; color: transparent`) are read back by PyMuPDF `get_text()`.
- The summary section followed by a forced page break: 15 lines -> 1 page, 40 lines -> 2 pages,
  80 lines -> 3 pages; `summary_fits(page_map, max_pages=2)` tells the three apart, and the
  report's first table lands on page 2, 3 and 4 respectively (so «the report starts on a new page»
  is checkable).
- Fonts are embedded (checked with `page.get_fonts()`), and two renders give the same page map.
- Warning seen while the plan was written: «Using fontTools instead of HarfBuzz-Subset» — harmless
  today, would need a system package later. It did not show in this run's output.

## Decision

- WeasyPrint is adopted for Plan 3: all five tests pass on the executor's machine.
- The page map is compared, not the PDF bytes (the bytes carry creation dates).
- Versions pinned: WeasyPrint 70.0, PyMuPDF 2.0 (Python 3.14.4).

## Consequences for Plan 3

- `check-pdf` = anchors (tables start and end on the same page, summary ends on page <= 2, the
  first non-summary anchor is later) + `get_fonts()` + the margins/blank-page/heading checks.
- The renderer cuts any table longer than a page into sections, each with its own wrapper and
  anchors.
- `summary_fits` raises `KeyError` when the summary anchor is missing and `ValueError` (min of an
  empty sequence) when there is no table. `check-pdf` must report a failure in both cases, not raise.
- The anchors are only visually invisible: they stay in the PDF text layer (searchable and
  copyable), and an anchor outside a box costs a line strut of about 13.5 pt (a gap of about 21 pt
  measured before the table). Plan 3 must decide whether the anchors stay in the delivered PDF or are
  stripped / positioned so they take no space.
- The page-count thresholds (15/40/80 summary lines -> 2/3/4 pages) depend on DejaVu Sans metrics.
  On a machine without that font the tests may fail for typographic reasons, so Plan 3 should pin or
  bundle the font.
