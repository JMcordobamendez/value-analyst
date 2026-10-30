# 0007 — What the PDF report promises, and how `check-pdf` knows

Date: 2026-10-23. Question left open by 0004 for Plan 3: how are the renderer and the checker tied
together, who cuts the long tables, do the anchors stay in the delivered file, and what has to be
bundled so that page counts do not depend on the machine? (Plan 3, tasks 14 and 15.)

## Evidence

Measured with WeasyPrint 70.0, PyMuPDF 2.0 and DejaVu Sans 2.37 (Python 3.14), on A4 landscape with
the stylesheet of `pdfreport.py` (7 pt tables, 18 mm top and 20 mm bottom margins):

- A wide table holds 43 lines: 37 rows plus the caption, the header and 3 footnotes fit
  (`tests/test_pdfreport.py::test_the_page_holds_the_forty_three_lines_the_budget_was_measured_with`);
  with 38 rows and 3 footnotes the table is 44 lines, fits no page and the pagination cuts it. That
  is why the engine cuts first (`report.BLOCK_BUDGET = 40`: three lines of margin, for a footnote that
  wraps).
- The same budget at the edges, `34 rows + 3 notes` and `27 rows + 10 notes` (both 40 lines), stays on
  one page. With the budget raised to 60, the golden report of Coca-Cola fails `check-pdf`
  (`tests/test_pdf_golden.py`), so that test does guard the number.
- WeasyPrint hands a named page (`page: wide`) to the following siblings that have none, so the
  report body is always `div.wide` or `div.port`; with only the first, a landscape table dragged all the
  text after it onto landscape pages. An anchor placed before the first run, outside
  any wrapper, made a blank page: the marker of the start of the report goes inside the first run.
- A ten-year table printed in portrait is not an overflow: the table is squeezed to the width of the
  page and its cells wrap. Nothing in the geometry says «too wide»; the number of columns of the table
  in the run does (`columns >= WIDE_COLUMNS = 8`).
- With the invisible markers at `0.1 pt` inside the wrappers, the 18 tables of Apple in one note take
  21 pages, none is cut, and two renders give the same page map. The markers stay in the text layer of the delivered
  PDF (searchable, and copied with the text): 0004 asked whether to strip them, and `check-pdf` has
  to read the file that is delivered, not a twin of it.
- `check-pdf <report.pdf> <run.json>` has no argument for the note. The hash of the note the PDF was
  printed from therefore travels in the PDF itself (keyword `valor-note-sha256=<hash>`) and is
  compared with `check.json`.
- DejaVu Sans normal and bold are bundled (`src/valor/data/fonts/`, with their licence): sha256
  `b4c632e3…419c` and `e1d733af…7d23`. Without them the page counts follow the fonts of the machine.

## Decision

- The renderer and the checker share their constants (`WIDE_COLUMNS`, `MARGIN_MM`, `FOOTER_PT`,
  `HEADING_PT`, `LEGEND_TITLE`) and the marker syntax (`⟦T:<table>:start|end⟧`, `⟦S:summary:start|end⟧`,
  `⟦S:report:start⟧`); the checker imports them by name, so a renderer that changes one cannot hide it
  from the check (`tests/test_check_pdf_cli.py` seeds exactly that).
- `render-pdf` refuses a note `check-note` has not passed (`note_not_checked`), that changed since
  (`note_changed_since_check`), or whose run file is not the one the check was made against
  (`run_changed_since_check`: `check.json` keeps the hash of the run); `check-pdf` repeats the
  comparison on the PDF (`note_hash_differs`, `run_changed_since_check`). Two gates, because the first
  stops a bad PDF being made and the second stops a bad one being delivered.
- Nothing the check did not read reaches the page: the Markdown is rendered without raw HTML, without
  pictures and without numeric entities, and WeasyPrint is given a fetcher that only reads the bundled
  fonts, so a URL in a note is text and never a download. A comment ends at its first `-->`, which is
  where the printer ends it, and `check-note` refuses a comment that holds another `<!--` (an anchor,
  a table) so that both read the note the same way.
- `check-pdf` does not trust that. `check-note` saves in `check.json` the numbers the note prints
  (`printed_numbers`, counted by their digits, from the note and the run alone), and `check-pdf` reads
  the numbers of the PDF text back with the tokenizer of `check-note` and fails (`pdf_number_unowned`)
  with any that the note does not show, as many times as it shows it. The footer is left out, and so are
  the comments and the tags of anchors and tables that never reach the page. A picture in the PDF is
  `pdf_image_found`. Known false positives, all on the safe side: an ordered list numbered `1. 1. 1.`
  (the printer writes 1. 2. 3.), a table of the engine cut between pages (its header is repeated) and a
  number that a narrow cell splits over two lines.
- `check-pdf` needs the hash of the run file (it is not optional) and saves the hash of the PDF it
  judged (`valor-pdfcheck/1`); `render-pdf` replaces only a PDF and a verdict that valor wrote itself
  (see the catalogue below), and removes the stale verdict of the PDF it replaces.
- The engine cuts the tables (spec; 0004 said the renderer would), the PDF keeps each whole
  (`break-inside: avoid`), and the check reports a table that was cut anyway.
- DejaVu Sans is part of the package. WeasyPrint and PyMuPDF are loaded when a PDF is made or read,
  not when the command line starts.

## Changes in later plans

- Plan 4 (the skill) calls `render-note`, `check-note`, `render-pdf`, `check-pdf` in that order, reads
  the findings by `code`, and fixes the note, never the PDF. A defect found in the visual review is
  fixed in the stylesheet or in the table layout and the report is printed and checked again.
- A new company with other table shapes (IFRS in Plan 5) is covered by the same rules; if a table
  does not fit, the engine's budget or the cut points are what change, not the checker.
- WeasyPrint needs Pango on the machine (`libpango-1.0-0`, `libpangoft2-1.0-0`); it warns that
  HarfBuzz-Subset (`libharfbuzz-subset0`) will be required by a future version.

## Error catalogue added after the plan (review F7)

The plan's list of errors predates tasks 14, 15 and 17. These codes exist in the tree and are part of
what the skill reads (`error` for a command that refused, `findings[].code` for `check-pdf`):

| Code | Where | Meaning |
|---|---|---|
| `output_is_note` | `render-pdf` | the PDF path is the note itself (same file, link or hard link): printing would replace the note with its own PDF |
| `output_not_ours` | `render-pdf` | the PDF, or its `.pdfcheck.json` verdict, exists and is not one valor wrote (no valor note hash in the PDF; no `valor-pdfcheck/1` format): it is someone else's and is never overwritten or removed |
| `table_in_comment` | `render-pdf`, `check-note` (rule 6) | an engine table block sits inside `<!-- ... -->`: it would vanish from the report without a word |
| `comment_unterminated` | `check-note` (rule 6) | a `<!--` of the note as written is never closed: the rest of the note would be invisible to a reader of the source and visible on the page |
| `unclosed_comment` | `render-pdf`; `check-note` (rule 6) only when the `<!--` appears once another comment is removed | the printer's code for the same fault, seen after removing the comments |
| `reserved_marker` | `render-pdf`; `check-note` (rule 6, with its line) for the note | the note, or the company, ticker or date of the run, contains the brackets that delimit the PDF marks |
| `note_without_summary` | `render-pdf`; `check-note` (rule 6) when a heading starts with «Resumen» but is not «Resumen» (`## Resumen ejecutivo`) | the note has no «Resumen» section. A note with no summary heading at all passes `check-note` (it checks notes of any shape) and is refused by `render-pdf` |
| `note_without_report` | `render-pdf`, `check-note` (rule 6) | the note is only its «Resumen» |
| `empty_note` | `render-pdf` | the note is empty (`check-note` fails it for lack of the required tables) |
| `anchor_signed` | `check-note` (rule 2) | a sign (`-`, `−`, `+`, a dash) typed right before an anchored figure, emphasis marks between them or not: it would change the engine's figure on the page, and `check-pdf` compares digits alone, so this is the only gate that sees it. The engine writes the sign itself |
| `duplicate_table` | `render-note`, `check-note` (rule 1) | the same engine table is in the note more than once (a marker twice, a marker beside the pasted table, or pasted twice): `check-pdf` finds a table by its anchor and would see only the first copy |
| `note_not_checked`, `note_changed_since_check`, `run_changed_since_check` | `render-pdf`, `check-pdf` | the gates described above |

Related details of the contract: the verdict format is `valor-pdfcheck/1` (the note check is
`valor-check/1`); markers are trusted only at `MARKER_PT` (0.1 pt); a table the engine paged
(`compare_1`, `compare_2`...) is found in the run through its base name (`table_base`); `check-pdf`
also checks the footer and the marks legend; the Hangul filler characters that mark an empty cell are
printed as blanks. Languages: the command line speaks English (every `message` of a JSON error or
finding, which Plan 4 reads as text, and the codes); the note, the engine's tables and the PDF are in
Spanish.

Table-block syntax is defined once, in the leaf module `valor/tablesyntax.py` (it imports nothing of
valor, because `report` cannot import `notes`): the name pattern `NAME`, the tags `TABLE_OPEN` /
`TABLE_CLOSE` (and `BLOCK_OPEN` / `BLOCK_CLOSE`, the same tags at the end and the start of a line),
`open_tag` / `close_tag`, and `table_blocks`, which finds each block: an opening tag that ends its line,
the lines of the table, and the first closing tag of the same name that starts a line. `report` writes
the tags with it, `render-note` (also its `{{valor-table:NAME}}` placeholder), `check-note`, the
printer and the printed view read them from it. `tests/test_tablesyntax.py` keeps the regular
expression the syntax was first written as as its oracle.

## Known safe residues

Measured or reasoned, none lets a wrong figure through; each errs toward a refusal or an extra page:

- m-10: the line count of a code line (a monospace line that wraps) is over-counted by the budget, so
  the engine may cut a table earlier than needed.
- Glyph fallback: a character the bundled DejaVu Sans does not have is drawn with a system font. The
  text is still correct and the PDF still embeds it, but page counts of such a note can differ by
  machine.
- `BLOCK_BUDGET = 40` leaves three lines of margin; a table with several footnotes that wrap to many
  lines can still exceed the page, and then `check-pdf` reports it as cut (never silently).
- A `check.json` forged with the real hashes of a note and run is accepted: the gate proves that the
  checks were run on these bytes, not who ran them. That is a limit of the design (local files, one
  user), not a bug to fix.

## Licence

PyMuPDF is AGPL. That is acceptable for this private tool, which is not distributed; it has to be
revisited (replace it or license it) before any distribution, in Plan 7.
