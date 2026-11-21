# 0011 — PDF import: where the public annual reports are, and what was frozen

Date: 2026-11-16 (Plan 6, Task 2b), completed with the later tasks of Plan 6 up to 2026-11-18. Task 2b wrote
the question, «Where the archives are», «Findings» and «Terms of use»; Task 5 added «The text layer»; Task 2c
(2026-11-16) added «Why the extracts are not in git» and froze Diageo and Pluxee; Task 17 added «Gaps the
seeded failures found»; the yield measurement and the fixes after it (2026-11-17 and 18) added «Column finding
on real layouts» and «Generic label table: what was taken out»; Task 18b (2026-11-18) added «Decision», the
company labels, the corrections to the candidates files, the hand-checked figures, «Measured», the findings on
the real files and «Mutations». The final review of the branch (2026-11-18) added the paragraphs and the
section marked «final review»: the unit the page prints, an interim's unread rows, a figure no check covers,
and the items of «Left for later» it parked.

## Question

The spec leaves open «where is each test company's annual-report archive, how far back does it go, and
do those PDFs have a text layer». The answer was measured on 2026-11-16 with `valor.pdf.fetch` (the web
User-Agent, no retries) and PyMuPDF, never assumed. A page with fewer than 20 words has no text layer.

## Decision

The twenty decisions of Plan 6 that the spec leaves open or makes precise (the plan has each one in full):

1. **The candidates are stored; the figures are recomputed.** `pdf_candidate` is the input; the `pdf` facts
   and `pdf_quarantine` are derived, and `assemble` replaces them on every `pdf-import`, `pdf-recheck` and ESEF
   `fetch`.
2. **The PDF is one more source of the same company**, not a linked company; a company only in PDF is
   `pdf:<ISIN>`. The PDF adds only (a) whole years the primary does not report, in the same currency, and (b)
   the `note_only` gaps of a year the primary reports (`NOTE_ONLY_FROM_PDF = True`, Josemi's default ruling).
   A year the primary has only as a comparative keeps its XBRL figures; the PDF fills only what that
   comparative does not tag.
3. **Check 0 reads the text layer with PyMuPDF** (words with coordinates), not `pdftotext -layout`.
4. **The number format is declared** by the report (`decimal`, `thousands`, `negative`), never guessed; a dash
   is no figure, never a zero.
5. **A table of the page is one more identity** (`table`, `role`, `in_total`), with a strict evaluator of its
   own and none of the XBRL leniencies; a derived «other» row is refused.
6. **The cross-checks and their tolerances** live in `data/pdf_checks.toml`: EPS within 1 % or half a unit of
   its last digit; dividends within 5 %, which only warns.
7. **Checks 2 and 3.** Check 2 pairs each year with the next report's comparative, line by line. Check 3
   compares the last pre-ESEF year with the first ESEF report's comparative; a failure leaves `unverified`
   the PDF years of the same layout. A pass vouches for one year directly.
8. **An EU company with no ESEF report stored** has no check 3 to pass: `pdf_checked_partial`.
9. **Interims** keep their own column and comparative, flagged `interim`, and are `pdf_checked_partial` at
   most.
10. **Marks:** `P`, `P½`, `P¹`, and `C` for `carve_out`.
11. **Discontinued operations are a warning**, not a basis event (Task 13).
12. **The test companies:** Inditex, Diageo, Unilever, Nestlé, and Pluxee for the `carve_out` mechanism; each
    PDF trimmed to the pages tested.
13. **What check 3 did not look at is not `pdf_checked`:** `pdf_checked_partial` with
    `detail.esef_overlap`.
14. **An unmapped label is no fact:** it goes to the quarantine and to `gaps`; readings repeated in one report
    are twins when they agree and `duplicate_disagrees` when they do not.
15. **The candidates file is a whole report** with its `sha256` and the dates of its columns.
16. **The PDF reaches the disk with `valor pdf-fetch`**; a 403 is never worked around.
17. **The versions of what is derived** (chart, mapping, label table) are recorded, and a change asks for
    `pdf-recheck`.
18. **`pdf-rasterise` draws at 200 dpi.** Task 18b's reader read every figure of the extracts at 200 dpi;
    no figure needed more, so `RASTER_DPI` was not raised.
19. **Derived lines also in PDF years**, with the weakest status of their inputs.
20. **The cash identity follows the form the report declares** (`net_change_includes_fx`), and the figure is
    stored in the mapping's form.

## Where the archives are

Fiscal years are the company's own label: Inditex's «2025» ends 31 January 2026, Diageo's «2026» ends
30 June 2026.

| Company | Archive | How far back | Text layer (measured) | Frozen |
|---|---|---|---|---|
| Inditex | `static.inditex.com/annual_report_2018/`, `.../annual_report_2019/`, `.../annualreport2024/`, `annualreport.inditex.com/anrpxxvui/` (2025, «Download centre»); the 2021 microsite's «Prior-year annual reports» page lists annual reports and consolidated accounts for 2016 to 2020 | 2016 to 2025 as PDF | Yes on every page read, except the cover and the chapter title pages (a few words each). The **2025 audit report is a scan with an OCR layer** (misreadings such as «wlth confldence»), outside the frozen pages | 2018, 2019, 2024, 2025 |
| Nestlé | `nestle.com/sites/default/files/<yyyy-mm>/<yyyy>-financial-statements-en.pdf` (2022, 2023, 2024 confirmed; the brief's 2024 address is right) | Not measured: the publications archive page answers 403 to an automated client and was not tried again | Yes, 125 to 131 pages of 134 to 140 in each file | 2022, 2023, 2024 |
| Diageo | `diageo.com/en/investors/results-reports-and-events/annual-reports` (and `annual-report-<yyyy>`); `.../annual-reports/<yyyy>/financial-statements[-2026].pdf` is the financial section on its own (49 and 70 pages) | The page lists Annual Report 2009 to 2026 | Yes on every statement and note page (the 2026 cover page is a 1.6 MB image) | 2025, 2026 (local copy, see «Why the extracts are not in git») |
| Unilever | `unilever.com/files/unilever-annual-report-and-accounts-2025.pdf` (from a search result; never fetched by this task) | Archive page exists | Not measured | Left for Josemi (`--file`) |
| Pluxee | Site is `pluxeegroup.com` (not `pluxee.com`, which does not answer): `/regulated-information/` lists the listing prospectus (January 2024, `2024-01/Pluxee - Prospectus_compressed.pdf`, 290 pages), the bond prospectus of 29 February 2024 (no statements), and the annual reports for fiscal 2024 (`2024-10/Pluxee_Annual_Report_2024.pdf`, 306 pages), 2025 and 2026 | Fiscal 2021 to 2023 only inside the January 2024 prospectus; standalone reports from fiscal 2024 | **The prospectus has no text layer on its combined financial statements** (PDF pages 164-225 and 229-285, 123 of 290 pages are image-only); the fiscal 2024 annual report has a layer on 289 of 306 pages (the statements start at PDF page 92) | Prospectus (fiscal 2023, three scan pages) and the fiscal 2024 annual report (local copy) |

What a frozen file is, per report (`tests/golden/pdf/SOURCES.toml` has the URL, SHA-256 and size of the whole
original, the PDF and printed page of every page kept, and the words of each page's text layer):

- **Inditex 2018** is taken from the full Annual Report 2018 (pages 310-313 contents and statements, 330-331
  notes 6.3 to 6.7, 333-335 notes 6.13 and 6.14, 342 note 6.24, operating leases). Printed page equals PDF
  page, the number sits at the top of the page.
- **Inditex 2019** is taken from `annual-accounts.pdf` of the 2019 report (the Annual Report's «annual
  accounts» section, printed from page 344 of the full report), not from the 16.5 MB full report, which
  PyMuPDF cannot trim. Statements, notes 3 to 7, 13 to 15 (IFRS 16 year, note 15 Leases). **The contents page
  is not kept**: it is 567 KB alone (one embedded image) and the extract budget is 600 KB. The number sits
  in the foot and the offset to the PDF page is 331.
- **Inditex 2024 and 2025** are taken from the Inditex Group Annual Report «consolidated annual accounts»
  PDF of each year (the Financial Annual Report, 81 and 406 pages): contents page, income statement,
  balance sheet, cash flow statement, notes 4 to 8 (net sales to amortisation and depreciation) and 14
  to 16 (property, plant and equipment, other intangibles, leases). The printed page is the PDF page plus 2
  from the income statement on; the contents page itself is printed 3.
- **Nestlé 2022, 2023, 2024** are the «Consolidated Financial Statements of the Nestlé Group» (the
  financial-statements PDF, which is the Group's, not Nestlé S.A.'s): contents, income statement,
  balance sheet, cash flow statement, the segment page with depreciation and amortisation, and the notes
  on property, plant and equipment and leases. The number sits at the top and the printed page is the PDF page plus 66, 70 and 74 (2022, 2023, 2024).
- **Diageo 2025** (`financial-statements.pdf`, 49 pages) has the contents page (printed 139) and then
  **spread pages**: each PDF page is 1270 pt wide and carries two printed pages side by side. Kept: the
  income statement (PDF page 6, printed 148), balance sheet (7, printed 150), cash flow statement (8,
  printed 152), the segment page (10, printed 156-157; the depreciation table is on 157) and the property,
  plant and equipment note (19, printed 174; leases are note 12 on the right half, 175). For a spread
  page `printed_page` is the half that holds the kept statement or note; the tool reads the right half,
  so those values are corrected by hand (`printed_by_hand = true`, `printed_page_tool` = the tool's
  value) and every spread page carries `spread = true` in `SOURCES.toml`.
- **Diageo 2026** (`financial-statements-2026.pdf`, 70 pages) is single pages: income statement, balance
  sheet, cash flow statement, segment pages, notes 10 and 11 (PDF pages 10, 12, 14, 18-19, 36-37); the
  printed number sits in the foot. The cover page is not kept (1.6 MB).
- **Pluxee**: the fiscal 2023 prospectus (PDF pages 164, 166, 168: combined income statement F-1,
  statement of financial position, assets, F-3, and cash flow statement F-5) has **no text layer** (the
  scan case) and prints «F-n», so its pages have no `printed_page`. The fiscal 2024 annual report (PDF
  pages 92-94, 109, 121: income statement, balance sheet, cash flow statement, operating expenses, a lease
  note) has a text layer on all five.

## Findings

- A text layer is the rule for Inditex, Nestlé and Diageo from at least 2018, 2022 and 2025
  respectively. The one scan found is Pluxee's public prospectus (its combined statements), which is
  also the only public source of fiscal 2021 to 2023: the `carve_out` mechanism test must either use
  the image-only pages (the «scan» case of Task 17) or the fabricated PDF.
- Pages of **tables ending in a number** fool the printed-page rule of `tools/fetch_pdfs.py` (the last
  line wins over the first): five values were corrected by hand in `SOURCES.toml` (Inditex 2018 PDF pages
  331 and 334: printed 331 and 334, not 17 and 436; the contents page of Nestlé 2022, 2023 and 2024:
  printed 70, 74 and 78, not 184, 188, 188). The tool should prefer the header line or refuse a page with
  two candidates.
- A page that is mostly one image can cost the whole extract budget (Inditex 2019 contents, 567 KB;
  Diageo 2026 cover, 1.6 MB). The budget was not raised.

## The text layer

Task 5 (`src/valor/pdf/text.py`) reads a PDF and holds no rule about what is correct.

- **PyMuPDF, not `pdftotext`.** It gives every word its box, which the checks need: the cited row is the
  words whose vertical centres agree, and the cited column is where a figure ends. It is already the
  dependency of the download (Task 1). What Claude reads is the PNG of the page (`rasterise`, 200 dpi:
  `pdfpages.PAGE_DPI`, 110, is for looking at forty pages); the text layer is what the checks compare
  that reading with.
- **Rows.** Two words are on one row when their vertical centres differ by less than half the height of
  the lower one. The top edge is not used: an 8 pt label and a 14 pt figure on one baseline have tops
  further apart than that and centres that agree.
- **No text layer** means fewer than `MIN_WORDS = 20` words on the page, the threshold of the download.
- **Figures with a space of thousands.** PyMuPDF splits `91 354` into `91` and `354`, and
  `(1\u00a0234)` into `(1` and `234)`. `figures` joins contiguous words when the gap is under
  `JOIN_GAP_EM = 0.45` times the row's height (a space is ~0.25 to 0.3 em) and the joined text reads as a
  number in the format the report declares. The gap decides and the reading confirms, so a year header
  and the figure beside it (`2024 354` is no number) stay apart.
- **The printed page** (`printed_page`; the whole truth is `printed_numbers`) is read from the first or last
  three rows of the page, by three rules that must agree:
  1. a row that is a whole number of up to four digits, or «F-n» (a prospectus's financial pages: any hyphen
     or dash, n from 1; never a year filter apart from plain numbers). An F-page is a series of its own: the
     label is the text `"F-12"`, which is never equal to the plain page 12, so `locate` and the page check
     keep the two apart. Two F-pages are no spread, and a page with an F-label and a plain number, or an
     «F» split from its number by a space («F- 12»), is ambiguous and reads as none;
  2. a row that is a page word (`Page`, `Página`, `Seite`, `S.`) and a number, and nothing else;
  3. a **running title** with a number at its start or its end (Nestlé «70 Consolidated Financial
     Statements of the Nestlé Group 2022», and «... 2022 75» on the odd pages). Rule 3 applies to an edge
     row that is neither of the other two and holds only when (a) another page of the same PDF has an edge
     row with the same words that are not integers (case-folded, in order, at least three words, so
     «Total 17» is never a title); (b) the integers the two rows share, at the same place among the words
     (the year of the title), are the title's, and the other row reads the same way (exactly one integer of
     its own, at one end), so «As at December 31, 2023» is not confirmed by a table row «As at December 31,
     2022 2 203 152»; (c) exactly one integer remains, at the start or the end. Every page that has the
     same words must agree on which one. An F-label counts as an integer here, so two identical margin rows
     that end in «see F-3» and «see F-4» read as those pages: the same exposure the rule has with «see note
     3», accepted, and it needs identical rows at the margin.
     A running footer whose «F» is split from its number («F- 12») is refused and poisons the page: it reads as
     none, and no other number of the edges may take its place.
  Two different numbers, a title and a lone number that disagree, a one-page PDF, or nothing: `None`. It is
  never guessed. The simpler rule of `tools/fetch_pdfs.py` (any standalone integer on the first or last two
  text lines) misread five real pages. With rule 3 the local extracts give 0 wrong numbers in 92 kept
  pages and 87 right; the two `None` are the Inditex 2024 and 2025 contents pages, whose foot has another
  text than the other pages', and the other three are three scanned pages of a report not read here, which
  have no text layer to read a number from (87 + 2 + 3 = 92). Task 15 sends a candidate to quarantine when its page is not in
  `printed_numbers` (`check_failed = "page"`).
- **Spreads** (Diageo 2025: a PDF page 1270 pt wide with two printed pages, 148 at the left and 149 at the
  right, on one row). A page wider than tall is read once whole and once as two halves (words by the
  horizontal middle). `printed_numbers` is `(left, right)` when each half gives a number by the three
  rules, right = left + 1, and the whole sheet reads no other number; when the halves are not
  consecutive it is the whole sheet's single number if it has one, else `()`. A half that reads while the
  other does not is no answer: it may be a table cell (a column that ends in «482» on a landscape page is
  not page 482), so the sheet's single number or `()`. `printed_page` is `None` for a pair (it prints two
  numbers) and `locate(n)` finds the page by either number (`locate(148)` and `locate(149)` give the same
  page). The numbers of a half count only in the top or bottom fifth of the sheet (`EDGE_MARGIN`): two
  cells «14 | 15» in one row mid-page are not a pair.
- **Never a wrong number, so some pages read `None`** (fix round 2). Word boxes are taken where the reader
  sees them (`page.rotation_matrix`), so a `/Rotate` 90 or 270 page reads like the upright one. A number of
  1900 to 2100 is never a page number (a cover with «2024», a row «2023 2024» of a landscape page). A row of
  the same words confirms a running title only when it sits at the same height (2 pt) on the other page:
  a table row «Total equity and liabilities 482» / «... 391» is no title. Two words that overlap are never
  joined into one figure and a word printed twice (a fake bold) is one word. A running-title row, on this page
  and on the other, sits in the top or bottom fifth of the sheet (a table row of the same words in the
  middle of a landscape page is no title), and text that runs sideways (a line whose direction, after the
  rotation, is not horizontal) is never a page-number candidate. A word takes its direction from its line
  only when the line is read with the words' own flags (`TEXTFLAGS_WORDS`: the dict's default keeps image
  blocks, so a logo drawn first would shift every block number by one) and the word's box lies in the line's
  (`BOX_TOLERANCE`, 1 pt); a word with no such line has no direction and is taken as sideways (fix round 4).
- **The trap PDFs of `spikes/make_trap_pdfs.py`** (about 13 words, no year header) cannot exercise check 0
  (below 20 words they have no text layer, and without a year header the column is unknown), so
  `tests/pdf_support.trap_pdf` remakes the six kinds with a year header, more than 20 words and a table
  that balances. The ones in `spikes/` stay as the evidence of decision 0003.

## Terms of use, read on 2026-11-16

- **Inditex** (`inditex.com/itxcomweb/en/info/legal`): no copy or distribution of the content for
  commercial use without written consent; downloading is for strictly personal, non-commercial purposes
  (the text says one copy, «whenever Inditex so expressly authorises in writing»). A private,
  non-commercial test fixture was judged inside that, but the condition is ambiguous: Josemi to confirm.
- **Nestlé** (`nestle.com/info/copyright`, `/info/tc`): both pages answered 403 to the automated client
  and were **not read**. A same-day search summary says extracts may be reproduced for private,
  non-commercial use with the copyright notices intact (the copyright page; the terms page is stricter
  on scope). To be confirmed by hand.
- **Diageo** (`legal.diageo.com/en-us/website-conditions-of-use`, section 3): users may not reproduce,
  distribute, adapt or make available the site's materials, or use them commercially, except as
  authorised by law or in writing. No personal-use allowance. Frozen as a personal local copy only (see
  below).
- **Pluxee** (`pluxeegroup.com/general-terms-use/`): all rights of reproduction and representation of the
  website content are reserved and prohibited without prior written authorisation. No personal-use allowance. Frozen as a personal local
  copy only (see below).

## Why the extracts are not in git

The terms above allow at most a personal copy: Diageo and Pluxee forbid reproduction without written
authorisation, Inditex allows one personal copy for non-commercial use, and Nestlé's terms pages could
not be read. Committing the extracts to a repository that is pushed to GitHub would be redistribution.
Josemi decided on 2026-11-16 that **no PDF enters git or GitHub**: only `tests/golden/pdf/SOURCES.toml`
is committed (URL, SHA-256 and size of the original, the pages kept with their PDF and printed numbers,
the text-layer word counts, the terms as read and the day of capture). The extracts live under
`tests/golden/pdf/<NAME>/` on this machine as a personal local reading copy, and `.gitignore` excludes
`/tests/golden/pdf/**/*.pdf`. With that, Diageo (2025, 2026) and Pluxee (the fiscal 2023 prospectus,
three image-only statement pages, and the fiscal 2024 annual report, five pages) are frozen too. The
golden PDF tests skip when the local files are missing and fail under `VALOR_REQUIRE_PDF_GOLDEN=1`
(Task 18's gate).

To rebuild the extracts on another machine: `python tools/fetch_pdfs.py --rebuild [NAME ...]`. For each
entry it downloads the original from the recorded URL, **refuses it if its SHA-256 is not the recorded
one** (the site changed the file: nothing is written for that entry and the exit code is 1) and trims it
to the recorded `pages_kept`. It never edits `SOURCES.toml`. An entry given by hand is skipped with «needs the file by hand» unless
`--rebuild --file NAME YEAR-KIND PATH` gives the original. Unilever has no entry yet: Josemi drops the
file by hand with `--file` and `--url`, which adds the entry (with its URL and a manual `source`);
after that, `--rebuild` treats it like any manual entry. Five printed page numbers (Inditex 2018,
Nestlé) and four Diageo 2025 spread pages were corrected by hand and are marked in `SOURCES.toml` with
`printed_by_hand = true`, keeping the tool's own reading in `printed_page_tool`.

## Gaps the seeded failures found (Task 17)

`tests/test_pdf_seeded.py` writes the spec's seeded failures into fabricated PDFs and runs them through
the commands. One gap was fixed in the task that owns its check:

- **Check 3 compared the wrong year after a real fetch (Task 11).** A fetch stores every line of a year
  before the first ESEF report as `missing`/`no_filing_for_year`, and those placeholders do not carry
  `fiscal_year_derived`. `assemble._esef_years` counted them as an own ESEF year, so the first ESEF
  year moved one year back and check 3 ran against nothing. Placeholders no longer make an ESEF year
  (`test_the_placeholders_of_a_year_before_the_first_esef_report_do_not_make_it_an_esef_year`, with a
  `p6-11` mutation row).

Two things were seen and left as they are:

- `valor override` refuses an overlap only for the same key as written, but a label matches its override
  once normalised. So «Turnover» and «turnover:» can both be active, which makes a
  `label_override_conflict` (the reading is refused, never picked). That is the way the seeded test
  reaches the conflict through the commands.
- A single line read in thousands fails check 1. Check 4 never sees it, because it runs only on readings
  that passed check 1. Check 4 catches a whole report read in thousands, whose tables still add up.

## Column finding on real layouts (yield measurement)

The yield measurement read the real Inditex, Nestlé and Diageo extracts (1,761 candidates). The diagnosis
found no reader error among the text-lookup refusals: check 0 refused right readings in layouts it did not
know. Task Y1 makes five of the seven fixes it proposed (spreads and three-column notes pages are Task Y2).
All are in `checks.py`, plus one line in `printed.py`:

- **H. The year heading is looked for anywhere above the row on its page**, nearest first (it was 25 rows;
  full statement pages put it 26 to 47 rows up). The walk still ends with no column at a row whose years
  repeat or share a word, at a row of three or more years that is not the report's, and now also at a row of
  two years that are not the report's: that row heads another table, and the rows below it are that table's.
  The new stop costs nothing on the extracts (one footnote row in all the cited pages).
- **C. Three or more year columns** (Diageo: `2026 | 2025 | 2024`). The latest year is the current column
  and the next one the comparative; every other heading is a column away from both, and a figure nearest
  to it is `value_in_other_column`. With three or more years, the cited column's accepted years must name
  one heading alone: a January close printing `31/01/2025 | 31/01/2024 | 2023` gives no column.
- **B. The column is -24 to +36 pt around the heading's right edge** (it was ±24): Diageo's subtotals end
  30 to 33 pt right of their heading. A figure nearer to any other heading is never in the cited column.
- **F. A note reference with a slash** (`Cash and cash equivalents 12/16`) is not part of the label.
- **U+2011, the non-breaking hyphen**, is a nil dash in both `checks.DASHES` and `printed._DASHES`
  (Inditex 2018 and 2019 print every nil cell with it, and never a U+2011 before digits). It is not added to
  the minus signs: a dash is a whole cell, and U+2011 before digits stays unparseable.

Evidence, checks 0b and 0 over every candidate of the nine yield files: 960 passed before, 1,321 after
(the diagnosis prototype with the same fixes, U+2011 apart: 1,314). No reading that passed is refused now.
Wrong-figure mutants of every passing reading (each other figure of its row cited in the same column, and
the same figure cited in the other column): 2 of 2,382 passed before and 8 of 3,305 after, and all of them
are rows that print the same text in both columns, not wrong figures.

The twins that pin the bar, each with a `p6-y1` mutation row: a second table with the same label lower on
the page makes the label ambiguous; a table headed by other years is not read under the report's heading;
a heading repeating a year far above still ends the walk; the oldest of three columns is away whether the
figure is cited as current or comparative, and the latest year is the current column wherever it is
printed; a figure 36 pt right of its heading but nearer the next one is in the next column, and one 40 pt
right or 30 pt left is in none; «Lease liabilities IFRS 16 12/16» loses only its note reference; U+2011
before digits is neither a nil nor a minus. `tests/test_pdf_check0_real.py` reads the named rows of the
extracts through `checks` and skips where they are absent.

**Fix rounds 1 to 5 (task reviews).** The Opus reviews of Y1 found wrong-figure passes of one class: H's
walk used to skip every row without years, so a second table further down the page was read under the
statement's years. Rounds 1 to 3 closed it one heading shape at a time, and each review found another;
round 4 replaced those mechanics with the one rule below, and round 5 added its unit coverage. Two
smaller rules came with round 1.

**Header walk: plain data rows.** The walk up from the cited row to its year heading crosses a row only if
every group of words a space apart (`text.JOIN_GAP_EM`) that overlaps the figures band is plain. The band runs
from `COLUMN_LEFT_PT` (24 pt) left of the leftmost heading to `COLUMN_RIGHT_PT` (36 pt) right of the
rightmost, between the columns too. A plain group is one of these:
- **figures, dashes or percentages**, by the check's own parser. A year alone is no figure: it heads a
  column. Nor is «000» or «(000)» alone, which is a scale (thousands);
- **a unit**: words that name a currency or a scale. «in», «of», «US» and brackets may sit inside a unit
  («(in millions of US dollars)»), but a group made only of them names nothing and is not plain. A currency
  symbol is a currency name of its own and is not mapped to a code: «$» names several currencies (US$, A$,
  C$), so «$m» and «USDm» are two names, as are «US$m» and «$m», and «€m» and «EUR m». The unit groups of
  a row must, taken together, reach the window of every heading: a unit over one column only, or alone
  between them, heads a table of its own (a single-period table, such as a tax reconciliation of the
  year, printed under the comparative column). Across all the rows crossed, and the unit rows printed in
  the band right above the year heading, the units name one currency and one scale at most. So
  «$ million» over «million» is one unit (Diageo p2 and p7), and «EUR m | USD m», «€m USDm», «thousand |
  million», «EUR | USD | EUR | USD» over sub-columns, or the statement's «€m» (above or below its years)
  followed lower down by a second table's «USD m» are not;
- **prose of the next text column**: a group that starts right of both headings and right of every figure
  the cited row prints in the band, and runs on more than `PROSE_PAST_PT` (72 pt) past the rightmost
  heading. Inditex 2024 p9 starts 13 pt right of the comparative heading, right of its figures, and runs to
  the margin. A spanning heading starts over the columns, and «Fair value through OCI» left-aligned just
  right of the comparative heading starts over the second table's figure below it.

Any other group in the band ends the walk with `column_unknown`, wherever it sits: «Level 1», «Note 12»,
«Within 1 year», «Group» centred between columns 160 pt apart, a lone «2019», «Carrying amount | Fair
value», a spanning «Maturity analysis of financial liabilities». A row with nothing in the band, such as a
label or a sub-heading in the label column, lets the walk on.

Round 1 also added:
- **One row, one figure.** Two different figures in the cited column's window are `label_ambiguous`, also
  when they sit in one row. The case is a Diageo-shaped row with a line item 20 pt left of the heading and a
  subtotal 34 pt right of it.
- **Words of the heading row are columns away.** A «%» or «Change» heading right of the comparative is a
  column away. The heading row counts only words in the figures zone (ending right of 24 pt left of the
  leftmost year), and a year's date words («31 December»), a space apart from it, belong to that year.

Evidence over the nine yield files. In every round the 1,321 candidates still pass and no verdict changed,
and 8 of 3,305 wrong-figure mutants still pass, all of them same-text rows. A further mutant class, «a figure
from a table further down the page», cites every figure of every row of the cited pages under each column:
6,754 readings, of which 1,509 distinct readings pass, the same set in rounds 2 to 5.
- The rows crossed between a passing reading and its heading hold only units («$ million»), dashes,
  percentages, and prose running past the columns.
- The rule refuses 32 readings that pass without it, none of them a candidate:
  - the EPS rows of Diageo 2026 under «cents», a unit other than the statement's;
  - figures inside prose;
  - rows of Inditex 2019 p4 and 2024/2025 p8 sitting below a row of the headcount table printed beside them
    («Categories Women Men», «Stores 119,507»). These are right figures refused, which the bar allows.

**Known limit.** Whatever falls inside the band and reads as plain is taken for the statement's own rows,
so a second table whose only headers are plain is read under the years above. That covers:
- the statement's unit repeated or respelled over the columns: «€m | €m», «$ | $», «€ | €», «M | M»,
  «000 | 000», «millions | million», «thousand | '000», «Euros | EUR», «mn | m»;
- one unit wide enough to reach every column's window, such as «(in millions of euros)» or «EUR million»
  centred over columns up to about 100 pt apart;
- «% | %», and rows of dashes or «n/a»;
- sub-headers of lone numbers: «1 | 2» (as under «Stage»), «12 | 6» (months), «31.12 | 30.06»;
- a one-column table with no header at all, printed under one of the statement's columns. The only rule
  that refuses it, «every crossed figure row prints under each heading», costs 87 verdicts on the nine
  files, among them Diageo 2026 Operating profit, so it is not taken.

Only the units in the band are compared with one another: those of the rows crossed and of the unit rows
right above the year heading. A unit printed in the label column («In millions of CHF») is not compared
with them, so a second table in «EUR m» under such a statement passes check 0. One row of text cannot tell these shapes from a unit row or a data
row of the statement: a centred «(in millions of euros)» is the statement's own unit line. Telling them
apart needs the table's ruling, a gap in the rows, or the label column, which is beyond check 0's text
lookup. «EUR | USD | EUR | USD» and a unit over one column only are not in this limit.

## Generic label table: what was taken out

The yield measurement found the generic entry «Intangible assets» passing Diageo's 13,375M as
`other_intangibles`, a figure that holds the goodwill. Task 18a audited every generic entry of
`labels_pdf.toml` (120 of them) against the bar that a check may refuse a right figure but never pass a
wrong one. A label stays generic only if it names one quantity, on one basis, at every issuer, and the
checks guard its sign. A label that names a part at one issuer and the whole at another, or either of two
bases, left the table. Its readings are `label_not_mapped` until a company entry (Task 18b) or a label
override names the line for that company. The table is now version 2026.2, so the figures imported under
2026.1 are stale until `valor pdf-recheck`. The 31 entries taken out:

- **Revenue.** «Net sales» is the IFRS revenue at Inditex, but at Diageo it is Sales less excise duties,
  and Diageo's `Revenue` (in its 20-F) is the gross Sales. «Turnover» is gross or net of duties across UK
  issuers. «Ingresos de explotación» holds the other operating income too, and «Ingresos» alone may hold
  any income.
- **R&D.** «Research and development», «Investigación y desarrollo», «Frais de recherche et développement»
  and «Forschung und Entwicklung» may each be the expense or the whole spend, with the capitalised
  development and before or after grants and research tax credits.
- **Associates.** «Share of profit of associates», «Participación en el resultado de asociadas»,
  «Quote-part du résultat des entreprises associées» and «Ergebnis aus assoziierten Unternehmen» name the
  associates alone. The line holds associates and joint ventures, and an issuer may print the joint
  ventures in a row of their own (the IFRS mapping calls the associates alone a judgement).
- **Tax.** «Income tax expense», «Impuesto sobre beneficios», «Impôt sur le résultat» and «Ertragsteuern»
  carry no sign of their own. Printed positive by an issuer that brackets its costs, a tax credit reads as an
  expense, and the positive sign the check wants passes it. Nor does the label say whether the tax of the
  discontinued operations is in.
- **Attribution.** «Anteil der Aktionäre der Muttergesellschaft» heads the parent's share of the profit, of
  the total comprehensive income and of equity alike.
- **EPS.** «Basic earnings per share», «Beneficio básico por acción», «Résultat de base par action»,
  «Unverwässertes Ergebnis je Aktie», «Diluted earnings per share», «Beneficio diluido por acción»,
  «Résultat dilué par action» and «Verwässertes Ergebnis je Aktie» are the continuing EPS under a «continuing
  operations» heading and the total EPS under the other. The EPS cross-check allows a 1 % gap, so a small
  discontinued result passes inside it. A bare «Earnings per share», basic or diluted, was never in.
- **Intangibles.** «Intangible assets» (Diageo), «Immobilisations incorporelles» and «Immaterielle
  Vermögenswerte» (BASF prints its goodwill inside) are with or without goodwill. «Otros activos intangibles»
  is a part where the issuer prints brands or concession intangibles apart.
- **Totals.** «Total du passif» is the liabilities at one French issuer and the whole right side of the
  balance sheet, equity included, at another.
- **Cash-flow sign.** «Net cash used in investing activities» carries the direction in its words. An issuer
  may print the outflow positive under it, and `cfi` has no sign check. The neutral labels of the same line
  («Flujos de efectivo de las actividades de inversión» and the others) stay.

Kept on purpose. «Revenue» is the IAS 1 line, the `Revenue` element both import paths read, whatever its
basis at the issuer. The costs (cost of sales, SG&A) have a sign the check guards, so a bracketed figure is
refused and never passes. The totals that stay (current assets, assets, current liabilities, «Total
liabilities», «Summe Schulden», equity, equity and liabilities, operating and investing cash) are the same
total at every issuer. The leases, right-of-use assets, goodwill, cash and inventories are one balance each.
A row read in another statement than its line's is still refused by `assemble`.

The other ambiguities the brief named were already out of the generic table, and the tests pin them:
- PP&E with or without right-of-use assets (no `ppe_net` entry);
- borrowings with or without leases (no `st_debt` or `lt_debt` entry);
- «trade and other» receivables and payables;
- a profit of the continuing operations as `net_profit`;
- capex, whatever its sign (no `capex_*` entry).

What makes a wrong mapping refuse, rather than pass, is three rules of `labels.py`:
- **The statement key.** An entry may name the `statement` (income, balance, cash_flow or notes) it applies
  to. This is how one company label maps to two lines on two statements: Inditex's «Amortisation and
  depreciation» in brackets on the income statement and positive in the cash flow, or Diageo's
  «Non-controlling interests» as `minorities_pl` and as `minorities_bs`. «Financial debt», current and
  non-current in one balance sheet, still needs more than a statement (Task 18b).
- **The unmapped entry.** A company entry `unmapped = true`, with no line and no sign, keeps a generic
  label away from that company. It is a key of its own rather than `line = "unmapped"`: a line is always a
  chart id, and an entry that says both is a load error (`label_table_unmapped`), as is a generic one.
- **The continuing guard.** A label of the continuing operations alone (en, es, fr, de) mapped to
  `net_profit`, `net_profit_attrib` or `minorities_pl` is a load error (`label_table_continuing`). As a label
  override it is refused when added and quarantined as `label_override_continuing` on a reading. A label
  that also says «and discontinued» is refused too, so that right figure needs another route.
- **The statement's pages (fix round 1).** The statement key trusts the statement a candidate names, so a
  row cited off that statement's pages is refused as `outside_statement`, before any line is read. The
  candidates file only says where each statement starts. A statement therefore runs to the page before the
  next one starts, and the last one runs to the end of the report. The notes are bounded the same way, from
  their first page on: a line printed on the face of a statement is that statement's. The refusal happens
  before any line, not on the reading: a reading's failure would also refuse the right figure of the line it
  was wrongly given. It yields to check 0b, so a parent's page stays `not_consolidated`. The row may belong
  to any statement, so it counts as unread in all three for that year (`not_read_in_pdf`,
  `component_unmapped`). The format declares no end page, so this check cannot separate two statements that
  start on one page, or a page that follows the last statement.
- **The statement proven (fix round 2).** Where that limit decides a line, it is closed. A label is
  statement-scoped when the override, company or generic tiers resolve it to different lines or signs on two
  statements (a missing mapping counts as one of them). For such a label the page must prove the statement
  the row names (`checks.statement_proven`), or the row is refused before any line as `statement_unproven`.
  The page proves it only when it is the page where that statement alone starts and a later statement starts
  after it. That rules out three cases:
  - a spread, where two statements start on the page;
  - a later page of the span, where an undeclared statement of changes in equity or undeclared notes may
    sit;
  - a statement with nothing after it, whose span runs open to the end.

  The ruling asked for a page "in exactly one span, closed on both sides". A continuation page is closed
  below only by another page's start, so an undeclared statement can begin between the two. It is therefore
  not taken as proof. The cost is that a statement-scoped label on the second page of a two-page statement
  is a gap. A label with one mapping is read as before: a line of another statement is refused anyway. It is
  not `label_ambiguous`, which says the label is printed twice on its page with different figures and is
  always a gap. This one is about the statement, and declaring the notes start can fix it.
- **Parked: a declared end page.** A `last_pdf_page` per statement in the candidates file would let a
  continuation page prove its statement, and would close the last statement before the notes. It is a
  change of format (`valor-pdf-candidates/2`), so it waits for its own task.
- **Every tier, and never an empty answer (fix round 3).** Two changes to the proof:
  - **Each tier is asked on its own.** A label is statement-scoped when any one tier (company or generic;
    overrides have no statement) answers differently on two statements. Comparing only the answer that wins
    let a statement-free override, or a statement-free company entry, hide a lower tier keyed by statement:
    a balance-sheet NCI row declared `income` on a spread was read as `minorities_pl`.
  - **The proof runs even when the declared statement gives no line.** Before, such a row was refused as
    `label_not_mapped` and counted unread only in that statement. The line of the statement it really
    belongs to then had no `not_read_in_pdf` mark, and could read as an assumed zero. It is now
    `statement_unproven`, unread in every statement of its year.
- **An interim's unread rows (final review, finding 4).** The rule held for the annual years only:
  `unmapped_periods` skipped the interim reports and the interim facts were never given the gaps. A half
  year whose balance sheet printed «Bank borrowings» under no label the engine knew, beside bonds read as
  `lt_debt`, had its `st_debt` read as an assumed zero, so the interim financial debt was the bonds alone
  (500 instead of a gap). Now `unmapped_interim_periods` places each such row at the period of its column
  (the half's own or its comparative; a balance at its date alone), and `with_unread_interim_gaps` gives
  each line of that statement the period did not give a `not_read_in_pdf` gap, where the period's figures
  are all the PDF's. The interim financial debt of that half is then a gap.
- **Parked: an undeclared statement on a declared start page.** A balance sheet and a statement of changes
  in equity printed on one page, with only the balance sheet declared, still prove `balance` for every row of
  that page. A declared end page would not change this, because the page is the balance sheet's first and
  last. There are two remedies:
  - check the statement titles printed on the page (two titles mean two statements);
  - require the statement of changes in equity to be declared, as a fifth statement that maps to no line.

  Either is a task of its own.

## Seeding the companies' labels (Task 18b)

The companies' own entries were added to `labels_pdf.toml` from the frozen extracts (and the scratch drafts
of the yield measurement), 99 of them: 44 for Inditex (`lei:549300TTCXZOGZM2EY83`), 28 for Nestlé
(`pdf:CH0038863350`) and 27 for Diageo (`lei:213800ZVIELEA55JMJ32`); three of them are `unmapped = true`
(Inditex «Operating expenses», Nestlé «Depreciation», Diageo «Depreciation charge for the year»). The table is now version 2026.3, so the
figures imported under 2026.2 are stale until `valor pdf-recheck`. Every entry names the line the label means
on that company's page, and only there; the signs are per company: Inditex, Nestlé and Diageo bracket their
costs (cost of sales, tax, R&D, Diageo's right-of-use depreciation in its notes: sign -1), Diageo brackets its
liabilities too (`total_liabilities`, the lease balances of note 12: sign -1), and every cash-flow outflow
(capex, dividends, buybacks) is printed negative, which is how the plan stores it (sign 1). No
continuing-only label maps to a profit for the year: the guard refuses it at load, and none was needed.

The judgement calls, each decided on what the page prints:

- **Inditex «Current financial investments» → `liquid_investments`.** They are short-term deposits and
  funds not classed as cash equivalents, which the IFRS mapping reads as `liquid_investments`
  (`ShorttermDepositsNotClassifiedAsCashEquivalents`).
- **Inditex «Operating expenses» → explicitly unmapped** (`unmapped = true`). Inditex presents its expenses
  by nature and before amortisation and depreciation: the line is not SG&A, and its ESEF tags no SG&A
  element. Nestlé's «Marketing and administration expenses» and «Distribution expenses» stay unmapped too
  (`sga` would be their sum, which the page does not print).
- **Inditex «EARNINGS PER SHARE, euros» → `eps_basic`.** Inditex prints one EPS, basic and diluted alike (the
  IFRS mapping reads `BasicAndDilutedEarningsLossPerShare` as either); the entry maps it to the basic EPS only,
  and the diluted EPS is not taken from it. Nestlé's «Basic earnings per share» and «Diluted earnings per share» stay
  unmapped: they are printed under the income statement with no continuing-operations heading to tell, and
  no line of the hand-check needs them.
- **Inditex «Other intangible assets» → `other_intangibles` from 2020-01-31.** Before IFRS 16 (the balance
  sheets to 31/01/2019) Inditex printed «Rights over leased assets» as an intangible of its own, outside this
  line; the entry starts with the first balance sheet without it.
- **Nestlé «Profit before taxes, associates and joint ventures» → `pretax_profit`.** It is the profit the tax
  line is charged on; the associates' income comes after it, net of their own tax. `tax_rate` (income tax over
  pretax profit) is right on this base and would be wrong on a base with the associates in.
- **Inditex «Amortisation and depreciation» is keyed by statement**: `da_total` with sign -1 on the income
  statement (bracketed cost) and sign 1 in the cash flow (an add-back). Its ESEF `da_total` is the same figure.
- **Diageo «Non-controlling interests» is keyed by statement**: `minorities_pl` on the income statement and
  `minorities_bs` on the balance sheet. Nestlé prints the bare label only on its balance sheet (its income
  statement says «of which attributable to non-controlling interests»), so its entry needs no statement,
  which matters: Nestlé's balance sheet runs onto a second page, and a continuation page never proves a
  statement.
- **Diageo «Sales» → `revenue`**, the gross sales its ESEF and its 20-F tag as revenue. Its «Net sales» stays
  unmapped. The PDF's gross-profit identity is strict (no `bridgeable`): Diageo's gross profit is net sales less
  cost of sales, so the 2026 report's `revenue` fails check 1 (`identity`, off by the excise duties). That is the open Diageo question, made visible: nothing of
  it is taken from the PDF, and the margins the analysis reads do not change
  (`test_diageo_note_only_lines_stay_unknown_and_its_margins_basis_is_unchanged`).
- **Nestlé «Depreciation» → explicitly unmapped (fix round 1).** It is the right-of-use depreciation in the
  lease table of note 8.2b, but the full report very probably prints «Depreciation» in note 8.1's movements of
  the owned assets too, where it is `dep_ppe`: one label for two lines in one section, which neither a company
  entry nor a statement key can tell apart. It stays unmapped until the skill can tell the two tables apart
  (the table a row belongs to, not its label). Today this costs nothing: note 8.2b's page is refused by check
  0b anyway (the findings), so no `dep_rou` of Nestlé came from it; its rows are now `label_not_mapped`.
- **Diageo «Depreciation charge for the year» (note 10) → explicitly unmapped** in the notes. Note 12 says
  the right-of-use assets are part of PP&E, so the 654M (2025) and 668M (2026) of the PP&E roll-forward may
  hold the right-of-use depreciation (126M and 151M) too; as `dep_ppe` it would count it twice in the capex floor. Whether it
  does is a question for the full note, not a guess.
- **Diageo «Purchase of property, plant and equipment and computer software»** stays unmapped: it is a
  combined line (software is an intangible), which decision 0010 already found for its ESEF capex.

**Statement-scoped entries and `statement_unproven`.** Two labels are keyed by statement (Inditex «Amortisation
and depreciation», Diageo «Non-controlling interests»); on the nine real files they come out
`statement_unproven` **0 times**: every reading of them is on its statement's start page.

**The real-data mutation row is needed.** Two labels printed by two of the companies on the same statement
mean different lines: «Property, plant and equipment» (Inditex's PP&E without its right-of-use assets, which it
prints apart; Nestlé's and Diageo's with them, so unmapped there) and «Net sales» (Inditex's revenue; Diageo's
sales after excise duties, unmapped), and «Total liabilities» has a different sign at Diageo (bracketed) and
at Nestlé (generic). So `tools/mutations.toml` keeps the p6-18 row «one company's label table applies to
another», on the golden tests.

**Labels still unmapped** (none of them on a hand-checked line; a reading of them is `label_not_mapped`, or a
row of another statement's line refused as such):

- **Inditex:** the subtotals and totals of the notes («Total», «TOTAL INCOME», «TOTAL EXPENSES», «Total
  expenses», «Total income»); «GROSS OPERATING PROFIT (EBITDA)»; «Financial results», «Finance income»,
  «Finance costs» (mainly interest on assets and liabilities: not `interest_expense_debt`), «Foreign exchange
  gains/losses», «Lease financial expenses», «Lease foreign exchange gains/losses»; «Financial debt» (printed
  current and non-current under one label: a statement key does not tell them apart) and «Lease liability»
  (2019, both); «Financial investments», «Other financial assets/liabilities», «Investment property»,
  «Deferred tax assets/liabilities», «Income tax receivable/payable», «Receivables and other current assets»,
  «Trade and other receivables/payables», «Current payables», «Provisions», «Provisions for impairment»,
  «NON-CURRENT ASSETS», «NON-CURRENT LIABILITIES», «Rights over leased assets» (to 2019), «Other intangible
  assets» (to 31/01/2019); in the cash flow the working-capital, provisions, impairment and «Profit/(loss) on
  assets» rows, «Funds from operations», «Income tax paid», «Profit before taxes and non-controlling interest»,
  «Results of companies consolidated by equity method», «Cash and cash equivalents at the beginning of the
  year», the debt, financial-investment and «other assets» payments and collections, «Payments relating to
  investments in companies», «Payments related to leases (fixed rents)», «Lease payments fixed charge»; in the
  notes «Amortisation and depreciation charge (Note …)», «Amortisation charge (Note …)», «Operating leases (Note
  …)», «Variable rent payments», «Variation in impairment losses (Note …)», «Changes in provisions», «Others»,
  «Other».
- **Nestlé:** «Trading operating profit» (the AMBIGUOUS alternate of ebit), «Other trading income/expenses»,
  «Other operating income/expenses», «Other revenue», «Marketing and administration expenses», «Distribution
  expenses», «Financial expense» (interest on debt and leases together), «Basic/Diluted earnings per share»,
  «Property, plant and equipment» (with right-of-use assets), «Property, plant and equipment – owned»,
  «Right-of-use assets – leased», «Intangible assets» (with or without goodwill), «Financial debt», «Financial
  assets», «Short-term investments», «Derivative assets/liabilities», «Employee benefits assets and
  reimbursement rights», «Employee benefits liabilities», «Current income tax assets/liabilities», «Deferred tax
  assets/liabilities», «Prepayments», «Accruals», «Other payables», «Provisions», «Trade and other
  receivables/payables», «Assets held for sale», «Liabilities directly associated with assets held for sale»,
  «Total non-current assets/liabilities», «Share capital», «Treasury shares», «Translation reserve», «Other
  reserves», «Retained earnings»; in the cash flow «Impairment», «Net result on disposal of businesses», «Other
  non-cash items of income and expense», «Cash flow before changes in operating assets and liabilities»,
  «Decrease/(increase) in working capital», «Variation of other operating assets and liabilities», «Cash
  generated from operations», «Interest and dividend(s) received», «Taxes paid», «Dividends and interest from
  associates and joint ventures», «Disposal of businesses, net of cash disposed of», «Investments (net of
  divestments) in associates and joint ventures», «Divestments in associates and joint ventures», «Inflows/
  (outflows) from treasury investments», «Dividend paid to shareholders of the parent», «Dividends paid to
  non-controlling interests», «Acquisition (net of disposal) of non-controlling interests», «Acquisition of
  non-controlling interests», «Purchase (net of sale) of treasury shares» (2022: net, not the buyback), the
  bond and short-term debt flows, «Cash and cash equivalents at beginning of year», «Cash and cash equivalents
  classified as held for sale», «Cash and cash equivalents as per balance sheet».
- **Diageo:** «Net sales», «Excise duties», «Marketing», «Other operating items», «Non-operating items»,
  «Finance charges», «Net finance charges» (combined), «Dilutive potential ordinary shares», «Property, plant
  and equipment» (with right-of-use assets), «Intangible assets» (with goodwill), «Biological assets», «Other
  investments», «Other financial assets/liabilities», «Other receivables/payables», «Corporate tax
  receivables/payables», «Deferred tax assets/liabilities», «Post-employment benefit assets/liabilities»,
  «Borrowings», «Bank overdrafts», «Borrowings and bank overdrafts», «Provisions», «Trade and other
  receivables/payables», «Assets/Liabilities held for sale», «Net assets», «Share capital», «Share premium»,
  «Other reserves», «Retained earnings»; in the cash flow «Depreciation, amortisation and impairment», the
  working-capital rows, «Post-employment payments less amounts included in operating profit», «Other items»,
  «Cash generated from operations», «Interest received», «Taxation paid», «Dividends received», «Purchase of
  property, plant and equipment and computer software», «Disposal of property, plant and equipment and computer
  software», «Movements in loans, other investments and other financial assets» and its inflow and outflow
  rows, «Sale of businesses and brands», «Purchase of shares of non-controlling interests», «Net sale of own
  shares for share schemes», «Net sale/(purchase) of treasury shares in respect of subsidiaries», «Dividends
  paid to non-controlling interests», «Equity dividends paid», «Proceeds from bonds», «Repayment(s) of bonds»,
  «Cash inflow/outflow from other borrowings», «Reclassification to assets and liabilities held for sale»,
  «Net cash and cash equivalents at beginning/end of the year», «Unclaimed dividends and share forfeiture»; in
  the notes «Depreciation charge for the year» (explicit, above).

## Corrections to the candidates files (Task 18b, Ruling 1)

The nine candidates files the yield readers wrote from the page images are committed as they were
(`tests/golden/pdf/<NAME>/candidates/<stem>.json`), with two kinds of correction, both where the file broke the
guide (`plugin/skills/value-analyst/references/pdf.md`). No printed figure was changed and no candidate was
added or dropped.

- **`report.file`** is the extract beside the candidates folder, `../<stem>.pdf`, in all nine files. The
  readers wrote an absolute path of their scratch folder (Inditex), a path from the repository root (Nestlé)
  or the bare name (Diageo).
- **The notes start on the page of note 1, or the first note page the extract keeps.** Inditex declared the
  notes one page late in its four files: from printed 331/PDF 6 to 330/5 (2018), 366/5 to 365/4 (2019), 43/9
  to 42/8 (2024 and 2025). Nestlé declared them at the PP&E note: from printed 101/PDF 7 to 87/6 (2022), 103/7
  to 89/6 (2023), 106/7 to 91/6 (2024); its page 6 is «3. Analyses by segment», the first note page kept (note 1
  is not in the extract). Diageo's were right.

## The hand-checked figures (Task 18b, Ruling 2)

`tests/golden/pdf/SOURCES.md` holds 162 rows from the independent reader's tables (written from the page
images alone, without the candidates): 74 for Inditex, 48 for Nestlé and 40 for Diageo. 39 equal a row of the
ESEF `SOURCES.md` and are `ESEF hand-checked` (21 Inditex, 18 Diageo); the other 123 are `pending Josemi`,
waiting for his hand-check against the PDF. `test_the_hand_checked_figures_are_the_engines` compares every row
the engine holds a value for, in the PDF's figures and in those the analysis reads: **every one agrees**. It
needs at least five such rows per company, and (fix round 1) a floor of rows compared against a figure whose
source is the PDF, so that a PDF figure that disappears fails even where the ESEF figure of the same line and
year still agrees: what the frozen data give on 2026-11-18, Inditex 59, Nestlé 42 and Diageo 5 (its PDF fills
nothing, and most of its readings are refused). The rows with no engine figure are refused readings (the
findings below) or lines no candidate gives.

Left out of the reader's rows:

- **The alternate of each AMBIGUOUS pair:** Diageo `revenue` «Net sales» (2023 to 2026, six rows; kept «Sales»,
  as its ESEF tags it), Diageo `ebit` «Operating profit/(loss) before exceptional items» and «Operating profit
  before exceptional items» of note 2(a) (six rows; kept the income statement's «Operating profit»), Nestlé
  `ebit` «Trading operating profit» (2021 to 2024, six rows; kept «Operating profit»).
- **Combined lines:** Inditex `interest_expense_debt` read as «Finance costs» (2017 to 2024, six rows: interest
  on financial assets and liabilities, not on debt alone) and Diageo `capex_ppe` read as «Purchase of property,
  plant and equipment and computer software» (2023 to 2026, six rows).
- **The second reading of a figure printed twice:** Inditex `lease_interest`, bracketed in the finance-result
  note and unsigned in the leases note (2019, 2024 and 2023, three rows): one row each, with the engine's sign.

The signs are the engine's: an outflow negative, a cost positive (the reader's bracketed `dep_rou` of Nestlé and
Diageo is written positive). The reader's UNSURE rows stay `pending Josemi` (Inditex and Diageo `dep_ppe`,
Nestlé `capex_ppe`).

**The unit the page prints (final review, finding 2).** Where the page prints in what its figures are, the
candidate's declared `scale` and `currency` must be that, or the reading is refused as `unit_disagrees`
(`checks.printed_units`, `unit_disagreement`). The unit is taken from the nearest place that prints one:
the unit words of the figures band between the row and its year heading or right over it (Diageo's «$
million»), the year heading row itself (Inditex's «(Amounts in millions of euros) (Notes) 2018 2017»), a unit
row right above it (Nestlé's «In millions of CHF»), then the heading of the page (a title «... (EUR
million)»). A phrase counts only when every word of it is a unit word, a connective or a filler («amounts»,
«figures», «expressed»): «in millions of CHF, except per share data» is no unit. Only English words are read.
A per-share line is held to the currency alone and a count of shares to nothing; «$» is any dollar. The
currency names a page prints are held together, as the currencies all of them can be: «(€ million)» and
«millions of euros» on one page are EUR, «$» and «US$» the US dollar (final re-review, M-2); two names no
currency shares («€» and «$») say nothing. On the
nine golden files and the yield candidates, 1,307 of the 1,344 readings that pass check 0 have a unit the
engine reads (the 37 others are Inditex notes pages that print none), and none is refused: every declared
unit agrees with the page. And a scale or currency failure of check 4 says the declaration is wrong, not
the line alone: every reading of that report under the same declared scale (or currency) goes to the
quarantine with it, so a line whose jump falls outside the band (165 to 465 in thousands for millions) is
not stored either.

**Known limit (the unit).** A lone report declared in the wrong scale or currency on pages that print no unit
the engine reads (another language, a unit phrase with other words in it, a page with no unit at all) still
passes as `pdf_single`: the tables add up and no later report gives check 4 a year to compare. It shows in
the Ficha as `pdf_single`, one report only, and the next report's check 4 catches it.

## Measured (Task 18b)

The table of decision 0010 (the metrics a `note_only` line leaves unknown, for the two latest years), measured
again with the PDF of the frozen extracts (`test_the_metrics_the_note_only_lines_left_unknown_are_measured_again`
prints it). Unilever has no PDF yet, so its rows are those of 0010.

| Company | Metric | FY | 0010 (ESEF) | ahora (with the PDF) |
|---|---|---|---|---|
| DIAGEO | maintenance_capex | 2025 | unknown: capex_ppe@2025 (not_tagged) | the same: its capex is a combined line, left unmapped |
| DIAGEO | maintenance_capex | 2026 | unknown: capex_ppe@2026 (not_tagged) | the same |
| DIAGEO | fcf | 2025 | unknown: capex_ppe@2025 (not_tagged) | the same |
| DIAGEO | fcf | 2026 | unknown: capex_ppe@2026 (not_tagged) | the same |
| DIAGEO | ebit_without_leases | 2025 | unknown: lease_interest@2025 (note_only) | the same: note 5 (finance charges) is not in the extracts |
| DIAGEO | ebit_without_leases | 2026 | unknown: lease_interest@2026 (note_only) | the same |
| DIAGEO | roic_with_leases | 2025 | 0.0926 | 0.0926 |
| DIAGEO | roic_with_leases | 2026 | 0.0712 | 0.0712 |
| DIAGEO | interest_cover | 2025 | 3.465 | 3.465 |
| DIAGEO | interest_cover | 2026 | 2.63 | 2.63 |
| INDITEX | maintenance_capex | 2024 | unknown: dep_ppe@2024 (note_only) | the same: the readers wrote no row of the PP&E roll-forward |
| INDITEX | maintenance_capex | 2025 | unknown: dep_ppe@2025 (note_only) | the same |
| INDITEX | fcf | 2024 | unknown: lease_principal_paid@2024 | the same (not a note_only line) |
| INDITEX | fcf | 2025 | unknown: lease_principal_paid@2025 | the same |
| INDITEX | ebit_without_leases | 2024 | unknown: lease_interest@2024 (note_only) | **7,331M**: the lease finance costs of the financial-results note (223M) fill the gap. Since the final review (finding 6) unknown again: see «A figure no check covers» |
| INDITEX | ebit_without_leases | 2025 | unknown: lease_interest@2025 (note_only) | the same: the 2025 candidates file gives no lease interest from the notes |
| INDITEX | roic_with_leases | 2024 | 0.4386 | 0.4386 |
| INDITEX | roic_with_leases | 2025 | 0.4237 | 0.4237 |
| INDITEX | interest_cover | 2024 | unknown: interest_expense_debt@2024 (note_only) | the same: «Finance costs» is a combined line |
| INDITEX | interest_cover | 2025 | unknown: interest_expense_debt@2025 (note_only) | the same |
| UNILEVER | (all ten rows) | 2024, 2025 | as in 0010 | the same: no PDF (left for Josemi) |

What the PDF adds on the real files (the golden tests pin each one):

- **Inditex, years before ESEF.** 2017 and 2018 come from the PDF (`pdf_years`), 2018 confirmed by the 2019
  report (check 2) and by check 3 (revenue 2018, 26,145M, is `pdf_checked`); 2017 is `pdf_single`. Since the
  final review (finding 6) its EBIT, profit attributable and capex are quarantined (`no_check`): check 3
  passes them, which brings none back. Check 3
  compares the 2019 report with the comparative of the first ESEF report (2020): no compared line fails, and
  of the lines it could not compare the PDF fills in 2019 (`comparative_filled`), where the ESEF comparative
  tags nothing, the ones some check of check 1 covers; the others stay `no_check`
  (`test_inditex_pre_esef_years_read_from_the_pdf_and_overlap_the_first_esef_comparative`).
- **Inditex `note_only` lines.** `lease_interest` 2023 and 2024 (196M, 223M), read in the 2024 report's
  financial-results note as «Lease finance costs (Note 16)» (PDF page 9), `pdf_single`
  (`test_inditex_note_only_lines_are_filled_from_the_pdf_with_their_checks`); since the final review
  (finding 6) quarantined as `no_check`, so they fill nothing. The 2025 extract does print the
  figure (215M for 2025 and 223M for 2024 in note 9, PDF page 12, as the independent reader found), but its
  candidates file cites no page past 9 and gives no lease interest from the notes, so 2025 stays `note_only`
  and 2024 has no check 2; Ruling 1 adds no candidate. The cash flow's «Lease financial expenses» (the same
  figures) is a row of the cash flow, not of the line's statement, and stays unmapped. The plan
  named `dep_ppe` there, and a 2019 `dep_ppe`; the readers wrote no `dep_ppe` candidate (a dense roll-forward
  they left out), and Ruling 1 adds none, so the tests check `lease_interest` and the 2019 `dep_rou` instead.
- **Nestlé**, a company in PDF alone: 2022 and 2023 `pdf_checked_partial` (confirmed by the next report; no
  check 3), 2021 and 2024 `pdf_single`
  (`test_nestle_years_are_pdf_checked_partial_and_the_latest_is_pdf_single`). Since the final review
  (finding 6) that holds for the total assets, equity and operating cash flow; its revenue, EBIT, profit
  attributable and capex have no check of check 1 and are quarantined in every year.
- **Diageo:** nothing fills a gap (`test_diageo_note_only_lines_stay_unknown_and_its_margins_basis_is_unchanged`,
  renamed from «…are_filled…»): see the findings.
- **Unilever:** the discontinued operations of 2023, 2024 and 2025 (3,798M in 2025) and their warning come
  from the ESEF data alone (`test_unilever_2025_warns_about_discontinued_operations`).

## A figure no check covers (final review, finding 6)

Until the final review a figure only check 0 vouched for (`checks.1 = "no_check"`: no identity, table, tie
or twin covers it) was stored as `pdf_single` or `pdf_checked_partial`, against the spec and the guide
(«otherwise it stays out»). The ruling: follow them. Such a reading goes to the quarantine with
`check_failed = "no_check"` and is never stored, whatever the other checks say. It is a figure refused, never
a wrong one passed: the line is a gap, and the analysis says why. The rule takes the groups whose own checks
have passed (`assemble`, step 4) and fails them after check 3 (step 5): check 3 still compares an uncovered
line of the overlap year, and its failure (`esef_overlap`, which precedes `no_check`) spreads to the other PDF
years of that layout as for any line (final re-review, I-1; until then the rule ran at step 4 and a report
whose uncovered revenue ESEF contradicted let an earlier year of the same layout be stored). Neither a check 3
pass nor a corroboration by check 2 (the next report prints the same figure) brings an uncovered line back. One refused or unmapped row of a table leaves the other rows of that table, in both columns of
its report, with no check, so they go with it.

What it costs on the nine golden candidates files (the four Inditex, three Nestlé and two Diageo reports), PDF
figures lost by line; «in the analysis» counts the ones the analysis read (the merged figure was the PDF's,
not an ESEF figure of the same line and year):

| line | Inditex | Nestlé | Diageo | of them in the analysis |
|---|---:|---:|---:|---|
| `acquisitions` | – | 4 | – | Nestlé 4 |
| `associates_investments` | – | 4 | 1 | Nestlé 4 |
| `associates_share` | 6 | – | 1 | Inditex 2 |
| `buybacks` | 1 | – | – | Inditex 1 |
| `capex_intangibles` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| `capex_ppe` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| `cash` | 6 | 4 | 1 | Inditex 2, Nestlé 4 |
| `cost_of_sales` | – | 4 | – | Nestlé 4 |
| `da_total` | – | 4 | – | Nestlé 4 |
| `disposals` | 3 | – | – | Inditex 2 |
| `dividends_paid` | 6 | – | – | Inditex 2 |
| `ebit` | 6 | 4 | 1 | Inditex 2, Nestlé 4 |
| `eps_basic` | 6 | – | – | Inditex 2 |
| `finance_income` | – | 4 | 1 | Nestlé 4 |
| `fx_effect` | 4 | – | 1 | Inditex 2 |
| `goodwill` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| `income_tax` | 6 | – | 1 | Inditex 2 |
| `interest_paid` | – | 4 | – | Nestlé 4 |
| `inventories` | 6 | 4 | 1 | Inditex 2, Nestlé 4 |
| `lease_current` | 3 | – | 1 | – |
| `lease_interest` | 2 | – | – | – |
| `lease_noncurrent` | 3 | – | 1 | – |
| `liquid_investments` | 6 | – | – | Inditex 2 |
| `minorities_pl` | 5 | 4 | – | Inditex 2, Nestlé 4 |
| `net_change_cash` | 4 | – | 1 | Inditex 2 |
| `net_profit` | 6 | – | – | Inditex 2 |
| `net_profit_attrib` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| `other_current_assets` | 6 | – | – | Inditex 2 |
| `other_intangibles` | 4 | – | – | – |
| `other_investing` | – | 1 | – | Nestlé 1 |
| `other_noncurrent_assets` | 6 | – | – | Inditex 2 |
| `other_noncurrent_liabilities` | 6 | – | – | Inditex 2 |
| `other_operating` | 6 | – | – | Inditex 2 |
| `ppe_net` | 6 | – | – | Inditex 2 |
| `pretax_profit` | 6 | – | 1 | Inditex 2 |
| `revenue` | – | 4 | – | Nestlé 4 |
| `rnd` | – | 4 | – | Nestlé 4 |
| `rou_assets` | 4 | – | – | – |
| `shares_basic` | – | – | 1 | – |
| `total_current_assets` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| `total_current_liabilities` | 6 | 4 | – | Inditex 2, Nestlé 4 |
| **all** | **159** | **73** | **13** | Inditex 51, Nestlé 73, Diageo 0 |

The valued PDF figures fall from 239 to 80 (Inditex), from 137 to 64 (Nestlé) and from 23 to 10 (Diageo).
What the analysis loses: Inditex's years before ESEF (2017, 2018) keep their revenue, total assets, equity,
the three cash flow totals and the D&A, but lose the EBIT, the pre-tax profit, the tax, the profit, the EPS,
the capex, the dividends paid, the cash, the PP&E, the inventories and the current totals; Nestlé, a company in
PDF alone, loses among others its revenue, cost of sales, EBIT, profit attributable, capex, D&A, cash,
inventories and current totals in every year (2021 to 2024), so most of its metrics are unknown again; Diageo's analysis loses nothing
(its ESEF figures stand). The lease interest Task 18b filled for Inditex (2023, 2024) is a note row alone and
goes too: `ebit_without_leases` 2024 is unknown again (`note_only`). The golden tests that depended on these
figures changed and say why; `SOURCES.md` did not change, and the rows of it compared against a PDF figure
fell from 5, 59 and 42 to 4, 32 and 18 (`MIN_PDF_COMPARED`).

The way back is the guide's: a reader who groups the rows of a section as a table where the page prints a
subtotal gives them a check (the income statement down to the profit, the cash flow's sections, the
balance sheet's current assets). The candidates files of the golden tests are not changed for it (Ruling 1).
Whether a figure check 2 or check 3 corroborates should stand without check 1 is a question for Josemi, not
decided here: today it does not.

## The year end printed in full (final re-review, the one-year shift)

The fiscal year a header gives must be the label of its period_end (final review, finding 1), and check 0
accepts a year heading whose latest year is the fiscal year or the year of period_end. For a December close
the two are one year; for a close in January, February or March they are not, and the years a page prints do
not tell the two conventions apart (Inditex prints the year to 31 January 2019 as «2018», a March close's
report the year to 31 March 2020 as «2020»). A header with every date a year off therefore passed: a January
header a year early stored the year to 2019-01-31 as fiscal year 2017, a March one a year late the year to
2020-03-31 as fiscal year 2020, `pdf_single`, with nothing else to catch it in a lone report.

The ruling: for a period_end in January to March, check 0 also needs period_end printed as a full date (day,
month and year: «31 January 2019», «January 31, 2019», «31/01/2019», «31.01.2019», «2019-01-31», «31 Jan
2019»; a numeric date is read day first) on a statement page of the report (`checks.date_unproven`, over the
pages of `report.statements`); otherwise every candidate of that report goes to the quarantine with
`check_failed = "date_unproven"` (`importer._refused`, after the page check). A balance sheet prints both its
closes («31/01/2019 31/01/2018»), so a header a year early finds its own period_end there as the
comparative's: a statement page that prints a close a year after period_end (365 days, give or take
`YEAR_GAP_DAYS`, which a leap year's January close needs: 31 January 2024 to 2025 is 366 days) refuses the
report too. Dates are read within each row, never across rows: «At 31 January» printed over «2018 2019» is no
full date, where the rows joined read the comparative's close alone (final re-check, m-1 and m-2). Other
months are unchanged. It is a refusal, never a pass: a right
report whose statement pages print no full date of its close is refused, and the reader says why.

Measured before writing it, on the three golden worlds: of Inditex's 727 candidates (four reports, closes on
31 January) it refuses **0**. Every report prints its period_end on the balance sheet's heading and in the
notes, and none prints a close a year later. Nestlé (December) and Diageo (June) are outside the rule. Read
page by page instead (only a candidate whose own cited page prints the date), it would refuse 460 of the 727:
the income statements and cash flows print the years alone.

**Known limit (the interim label).** An interim's fiscal year may be its period_end's label or that + 1,
whatever the company's annual close, so a December company's half-year to 30 June 2024 labelled 2025 loads
(final re-review, M-3; parked).

## Findings on the real files (Task 18b)

- **Check 0b refuses two consolidated pages for a marker that is not their heading (false refusals, not
  wrong figures).** The markers are searched in the first 12 rows of a page (`HEADING_ROWS`), and those rows
  hold more than the heading:
  - Nestlé's note 8.2b (PDF page 9 of each extract): its prose says leases «are negotiated on an individual
    basis», and «individual» is a `single` marker of `pdf_markers.toml`. With «Depreciation» → `dep_rou` (as
    first seeded) the right-of-use depreciation of every year (647M, 642M, 660M) was `not_consolidated`; with
    the label unmapped (fix round 1) the page still refuses any row it gives a line.
  - Diageo 2025's balance-sheet spread (PDF page 7 of the original, 3 of the extract): its right half is the
    «Consolidated statement of changes in equity», whose column heading «Equity attributable to equity
    shareholders of the parent company» holds «parent company», a `single` marker: the consolidated balance
    sheet on the left half is `not_consolidated`.

  Not fixed in this task (the engine is not changed in 18b); see «Left for later».
- **Multi-column notes and spreads (Y2, postponed past the plan) refuse every `note_only` reading of Diageo and
  the 2019 notes of Inditex.** Diageo's note 12(a) is a roll-forward with a column per asset class: `dep_rou`
  2026 is `column_unknown`. Its 2025 extract is two-page spreads: the statements' readings are
  `label_not_on_page` or `column_unknown`, and the balance sheet is `not_consolidated` for a column heading of
  the statement of changes in equity on its right half (the false refusal above). Inditex's 2019 notes are set in two columns of text, so a lease row shares its
  text row with the prose beside it: `dep_rou` (`column_unknown`) and `lease_interest` (`label_not_on_page`)
  of 2019 are refused, and the ESEF 2019 stays as it was
  (`test_inditex_2019_dep_rou_is_refused_where_the_notes_print_two_columns_of_text`).
- **Diageo's lease balances are read and not used.** Note 12 of the 2026 report gives `lease_current` (118M) and
  `lease_noncurrent` (567M), `pdf_single`; its ESEF leaves them `not_tagged`, not `note_only`, and decision 2
  fills only `note_only` gaps, so they stay out of the analysis. Whether an untagged ESEF line may be filled is
  a question of its own, for Josemi.
- **Footnote markers in a label.** Nestlé 2023 and 2024 print «Other investing activities (a)» and «Purchase of
  treasury shares (b)»; the candidates name the label without the marker, and check 0 does not find it on the
  page (`label_not_on_page`). Neither is a hand-checked line; the files were not corrected.
- **Every figure the engine holds agrees with the reader** (the SOURCES rows above): no wrong figure passed.

## Mutations (Task 18b)

Every Plan 6 mutation task was run again with `VALOR_REQUIRE_PDF_GOLDEN=1`, one at a time (p6-1 to p6-18,
p6-y1 and p6-18a): every row is KILLED. One row was stale and is re-pointed, not changed in meaning: p6-12's
«a row refused before any line is known, other than an unmapped label, is not counted as unread» named a line
of `merge.unmapped_periods` that 5be3887 (Task 18a, fix round 1) rewrote as a guard clause, so it found its
`old` text 0 times (BROKEN). Its mutant now counts only the unmapped labels (and the rows of an unknown
statement, which have rows of their own) and is killed.

## Left for later

- **Pluxee moves to Plan 7.** The test of the plan
  (`test_the_pluxee_prospectus_years_are_carve_out_and_check_2_uses_the_first_standalone_comparative`) is not
  written: Plan 7 takes Pluxee end to end, and the `carve_out` mechanism is covered by the seeded tests (Task 17).
- **The Unilever PDF waits for Josemi** (its site answers 403 to an automated client): its `note_only` lines stay
  unknown, and only its ESEF test runs.
- **Diageo, margins on gross or net sales** stays Josemi's open question (above).
- **Check 0b's false refusals** (Nestlé's «individual» in a note's prose, Diageo's «parent company» in a column
  heading of the statement of changes in equity): a marker in a column heading or in a note's row should not
  count as the page's heading. The remedy is to search the markers only in the rows that head the page (its
  title rows, above the first column heading), not in any of its first 12 rows. A task of its own: it changes
  check 0b, and it must keep refusing a parent's own statements titled as such.
- **Nestlé «Depreciation»** (unmapped, above) needs the skill to tell note 8.1's table from note 8.2b's.
- **✓! outranks the P marks (final review, B3, parked).** A metric keeps one status, the weakest of its inputs'
  (`calc.weakest`, `STRENGTH` puts `official_inconsistent` last), and `mark_of` draws one base mark from it: a
  ratio of an `official_inconsistent` figure and a PDF one is marked ✓! and shows no P, P½ or P¹, so the table
  does not say that a PDF figure went into it. The Ficha still lists the PDF years. Showing both would need a
  mark made of two states, as `QP½` is for a quote; left for a task of its own.

## Pluxee in Plan 7 (Task 10)

The extracts are the ones Plan 6 made (`tests/golden/pdf/PLUXEE/`, git-ignored; the site's terms reserve every right of reproduction and state no
personal-use allowance, so they stay a personal local copy: see «Why the extracts are not in git» above and
`SOURCES.toml`): the
fiscal 2023 prospectus (PDF pages 164, 166 and 168, now pages 1-3 of the extract: income statement F-1,
assets F-3, cash flow F-5, all image-only) and the fiscal 2024 annual report (PDF pages 92-94, 109 and 121,
now 1-5, printed 90-92, 107 and 119). The 2026 annual report extract (Task 9) serves only the share count.
The candidates files are committed (`PLUXEE/candidates/`); no PDF is. A report's `sha256` is that of the
extract, not of the original recorded in `SOURCES.toml`.

- **The prospectus gives quarantine, not years.** `page_mismatches` finds no text layer on any statement
  page, so every candidate of the three statements is quarantined with `check = "page"` and the years 2021
  and 2022 never reach `accounts`. For that reason the test of the Plan 6 («test_the_pluxee_prospectus_years_are_carve_out_and_check_2_uses_the_first_standalone_comparative», left for later above) is not written: it is named for what happens,
  `test_the_pluxee_prospectus_years_are_quarantined_where_its_statements_are_scanned`. The printed-page
  test says the opposite for a scan: all its statements are unverified (`SCANNED`). The prospectus prints
  «F-n», so `printed_page` is the text "F-<n>" (an int n only for plain pages); the income statement is F-1 on PDF page 1, so the test's «an offset to
  apply» assertion cannot hold for it, and the scan branch goes before it.
  That PDF (the golden fixture's prospectus) is image-only. A second edition of the same prospectus, the one
  a real session imports, has a text layer: its F-numbered statement pages are read by the F-label rule above,
  and were quarantined as `page` only until that rule existed.
- **The 2024 report only fills gaps, and today it fills none.** `labels_pdf.toml` holds no Pluxee entry and
  the generic table does not name «Total Revenues», «Net profit for the year» or most of the rest, so 187 of
  its 193 candidates are `label_not_mapped`; the six that map (cash, goodwill and total assets, two years)
  are quarantined as `no_check`, as no table of mapped lines ties. `MIN_PDF_COMPARED["PLUXEE"]` is 0 and the
  ESEF figures stand alone; the test asserts that no ESEF figure is replaced. Pluxee's own labels are a
  task of their own.
- **The summary of the prospectus** (pp. 4-5 and 90 of the original) has a text layer but is not a
  statement and is not imported.
- **The 2026 share count** quotes the row of «Evolution of stock ownership» of PDF page 345 (printed 343) of the 2026 report
  in the order `page_text` prints it (checked: the quote is there as written), 141,331,634 ordinary and
  3,691,345 treasury shares at 31 August 2026, 137,640,289 outstanding, ratio 0.980 to the profit over the
  basic EPS. The 2025 column of the same table is refused by its date (`share_count_older_than_annual`).
- **`published`** is required by the header, and no kept page prints it. For the 2024 annual report it is
  **2024-10-31**, the date shown beside «Pluxee Annual Report - Fiscal Year 2024» on
  `https://www.pluxeegroup.com/regulated-information/`, read on 2026-11-21 (the page lists `31/10/2024`
  over the link to `.../2024-10/Pluxee_Annual_Report_2024.pdf`). For the listing prospectus the same page
  shows only «01/2024» («Listing Prospectus — January 2024»): no day. Its `published` is therefore
  **2024-01-01, a placeholder, not printed on any kept page and pending Josemi** (the page shows «01/2024»
  with no day, so the day is not known here). It is not nothing: `published` is stored as
  `Document.filed`, shows as «Publicada» of the level-A «informe PDF» row of «Fuentes citables», and
  governs the window of `valor basis-reading` (a reading is refused if its document was not filed between
  June of the adoption year and June two years later). It changes no Pluxee figure, merge order or check
  (measured: facts and import output are identical for any pair of dates). Change it in
  `PLUXEE/candidates/2023-prospectus.json` when Josemi gives the day.
- **What the test of «never replaces an ESEF figure» guards.** Nothing yet: with no Pluxee labels the merge
  has no valued PDF figure to place (`merge.py` builds its candidates from valued facts only), so the test
  passes with any merge. `test_pluxee_2024_annual_report_fills_nothing_until_its_labels_exist` pins that
  state and breaks at the first Pluxee label that gives a check-3 comparison, even while `read` is still 0;
  the other test guards only once a PDF figure is read (`read > 0`). The merge.py row of p7-10 (the PDF replaces an
  ESEF figure as soon as it has a candidate) is killed today only by the Inditex pre-ESEF test; Pluxee cannot
  kill it until it has labels.
