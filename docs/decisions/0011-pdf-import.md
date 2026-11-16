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
- **The printed page** is the only text of one of the first or last three rows (a whole number of up to
  four digits), or a number beside a page word (`Page`, `Página`, `Seite`, `S.`) and nothing else. Two
  different numbers give `None`: it is never guessed. The simpler rule of `tools/fetch_pdfs.py` (any
  standalone integer on the first or last two text lines) misread five real pages; checked on the local
  extracts, this rule reads Inditex 2018 right on every page (the five included, 331 and 334 among them)
  and answers `None`, never a wrong number, on the pages whose number shares its row with a running title
  (Nestlé, Diageo, Inditex 2024 and 2025). `locate` returns every page that claims a number: the caller
  decides on a collision. A **spread** (Diageo 2025: a PDF page 1270 pt wide with two printed pages, 148 at
  the left and 149 at the right, on one row) gives `None`, and `locate` finds neither number there.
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
