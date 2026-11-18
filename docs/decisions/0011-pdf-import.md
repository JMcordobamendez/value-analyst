# 0011 — PDF import: where the public annual reports are, and what was frozen

Date: 2026-11-16 (Plan 6, Task 2b). The sections «Where the archives are» and «The text layer» exist so
far; the rest of the decision is written with the later tasks of Plan 6. Task 2c (same day) added «Why the extracts are
not in git» and froze Diageo and Pluxee.

## Question

The spec leaves open «where is each test company's annual-report archive, how far back does it go, and
do those PDFs have a text layer». The answer was measured on 2026-11-16 with `valor.pdf.fetch` (the web
User-Agent, no retries) and PyMuPDF, never assumed. A page with fewer than 20 words has no text layer.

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
  1. a row that is a whole number of up to four digits;
  2. a row that is a page word (`Page`, `Página`, `Seite`, `S.`) and a number, and nothing else;
  3. a **running title** with a number at its start or its end (Nestlé «70 Consolidated Financial
     Statements of the Nestlé Group 2022», and «... 2022 75» on the odd pages). Rule 3 applies to an edge
     row that is neither of the other two and holds only when (a) another page of the same PDF has an edge
     row with the same words that are not integers (case-folded, in order, at least three words, so
     «Total 17» is never a title); (b) the integers the two rows share, at the same place among the words
     (the year of the title), are the title's, and the other row reads the same way (exactly one integer of
     its own, at one end), so «As at December 31, 2023» is not confirmed by a table row «As at December 31,
     2022 2 203 152»; (c) exactly one integer remains, at the start or the end. Every page that has the
     same words must agree on which one.
  Two different numbers, a title and a lone number that disagree, a one-page PDF, or nothing: `None`. It is
  never guessed. The simpler rule of `tools/fetch_pdfs.py` (any standalone integer on the first or last two
  text lines) misread five real pages. With rule 3 the local extracts give 0 wrong numbers in 92 kept
  pages and 87 right; the two `None` are the Inditex 2024 and 2025 contents pages, whose foot has another
  text than the other pages'. Task 15 sends a candidate to quarantine when its page is not in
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

Only the units in the band are compared: those of the rows crossed and of the unit rows right above the
year heading. A unit printed in the label column («In millions of CHF») is not read, so a second table in
«EUR m» under such a statement passes. One row of text cannot tell these shapes from a unit row or a data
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
- **Parked: an undeclared statement on a declared start page.** A balance sheet and a statement of changes
  in equity printed on one page, with only the balance sheet declared, still prove `balance` for every row of
  that page. A declared end page would not change this, because the page is the balance sheet's first and
  last. There are two remedies:
  - check the statement titles printed on the page (two titles mean two statements);
  - require the statement of changes in equity to be declared, as a fifth statement that maps to no line.

  Either is a task of its own.
