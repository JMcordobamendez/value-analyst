# Importing a report from a PDF

A company that is neither an SEC registrant nor an ESEF filer has no XBRL: its figures come from its own
annual report as a PDF. An ESEF company too, for the years before its first ESEF report and for the lines
its ESEF report gives only in the notes (`note_only`). You read the pages as images, write what you read as
candidates, and the engine decides what stands: it looks every figure up in the text layer of the page,
adds the statements up and compares the years. A figure that fails goes to a quarantine and is «no lo sé»;
you never make one pass.

## 1. What to import, and in what order

- Import the most recent annual report first, then the earlier ones, back to the history there is: one
  annual report per year (each one also gives the year before, as its comparative).
- For interim reports import only the latest one and the report of the same period of the year before: an
  interim figure is backed by its comparative and nothing else, and it never enters the series of ten years.
- A prospectus (`kind` is `prospectus`) only for the years that are not in an annual report. Its header
  says `carve_out` `true` only for the pre-listing combined statements of a spun-off company (see
  `report.carve_out` below); a prospectus of another kind of listing has `carve_out` `false`.
- Never import a PDF of a company whose XBRL data is already complete, except for the `note_only` gaps, for the
  years before the XBRL begins and for an interim report later than the last annual report (with that of the
  same period of the year before).
- PDF import is for the companies of the European Union, Norway, Iceland, Liechtenstein, Great Britain and
  Switzerland. An SEC company has no ISIN stored, so `valor pdf-import` refuses its report
  (`report_of_another_company`): its figures come from the SEC alone. Never import a report of an SEC
  registrant.
- The engine refuses any other seat (`pdf_country_not_supported`) when the company is new; one already
  stored goes on. `company.country` is the two-letter ISO code of the issuer's country. After a refusal,
  never change `company.country` to make the report go in.
- Jersey, Guernsey, the Isle of Man, Bermuda and Cayman are seats of companies listed in London and in Hong
  Kong: the seat decides nothing. Fetch such a company first, as step 2 of the workflow says, like one of
  the European Union (the next item, its exception for a property company included). Only if the fetch
  answers `not_indexed`, import it with
  `valor pdf-import <company> "<candidates file>" --no-esef --listed-quote "<passage>" --listed-page <N>`.
  The passage is the one of the report that says that the **shares** are listed **today** on a European
  market, with its page of the PDF: not bonds or other securities, nor a listing that has ended. The engine
  reads only the name of the market in it.
- A company of the European Union (or Norway, Iceland, Liechtenstein, Great Britain) is fetched before, as
  step 2 of the workflow says: `valor pdf-import` refuses it with `esef_not_fetched` until its ESEF report
  is stored, so that its PDF years hang from that company. If the fetch answers `not_indexed` the company
  has no ESEF report at all: only then import it with
  `valor pdf-import <company> "<candidates file>" --no-esef`. **Not so a property company** (a SOCIMI, an
  owner or a developer): with no ESEF report it is out of scope in this phase: stop and tell Josemi. **Nor a
  bank or an insurer**: with no ESEF report it is out of scope, stop and tell Josemi. `valor pdf-import` answers
  `financial_company_not_by_pdf` when what is stored says it is one, or the labels of the pages say there is
  insurance inside.
- The report comes from the investor-relations website of the company or from its country's officially
  appointed mechanism (CNMV, AMF, the FCA's National Storage Mechanism, AFM, Consob, the
  Unternehmensregister), never from a third party. If you find it in neither, ask Josemi: there is no other
  source. A PDF he gives you is imported as any other.

## 2. Get the PDF

    valor pdf-fetch "<url>"

The answer gives `path` (the file, in the document store: use that absolute path from now on), `sha256`,
`bytes`, `pages`, `text_layer_pages` and `url`. If `pdf_refused` comes (the site said 403 or 429), stop and
ask Josemi for the file: it is final, never work round it (another address, another tool, a mirror). He
gives you a path on disk; use it as the `path`. `pdf_too_large`, `pdf_not_a_pdf` and `pdf_offline` are said
to Josemi as they are. A page of the PDF with no text layer (`text_layer_pages` below `pages`) is a scan:
the engine cannot check a figure read on it.

Two more commands are about a PDF whose figures are recorded with `valor printed-measure`. Where a register gives
only the tagged page of a report, `valor register-print <address> --close <YYYY-MM-DD> --lei <LEI>` prints it to a
PDF. A PDF that holds only the parent company's accounts, or that a later version replaced, is marked with
`valor pdf-mark <pdf> parent` or `valor pdf-mark <pdf> replaced`: `to_record_again` lists the records to make again.

**A register's tagged page printed by valor** (the CNMV's) has a page for every block of the web page, so its
page numbers are the numbers of the blocks. Look at what it says before you take a figure:

- A block **not read** is a page that only says so: take and quote nothing from it, and say which it is.
- The reader does **not read what a picture or a drawing shows** (a table as an image or as outlines looks
  like a logo): look at the pages it counts as having one.
- It does not see text printed over other text, nor a figure that is wrong where it is written. Without tagged
  facts the close, the company and the perimeter come from the words printed.
- **The perimeter not known is not the group.** It is read only from the tags or from the title of a statement
  with its date: «Grupo …» or «y sociedades dependientes» are in the notes of the parent's own accounts too,
  and a report may hold both (the parent's statements in an annex). Ask for the passage that says whose
  accounts they are; with none, say that it is not known.
- A whole report takes minutes and, at 80 MB, about 1.5 GB of memory to print. Print only the blocks needed
  with `valor register-print … --blocks 12,144-146`: the other pages only say «bloque N: no impreso», so page
  and block stay one number; a figure in a block not printed is read in another PDF that prints it, and what was
  recorded from the first keeps it. `--find "<words>"` (given again, every one must be held) lists the blocks
  with a line of each and makes no PDF.

## 3. Find the statements

The contents page is in the first pages: draw them (section 4, with `--pages 1-10`) and look at them. Note the
printed page of the consolidated income statement, balance sheet and cash flow statement, and of the notes
you need. Then, for each printed page number:

    valor pdf-locate "<pdf>" <printed page>

A prospectus numbers its financial statements apart from the rest (F-1, F-2, ...): ask for `F-12`, not `12`,
and cite `"printed_page": "F-12"` in the candidates (a text, never the number 12: they are different pages).

The answer gives `pdf_pages` (the PDF pages that print that number: a spread prints two; if more than one
claims it, draw them all and take the one whose heading is the statement), `text_layer` and `pdf_sha256`. No
`pdf_pages`, or `text_layer` false: the page has no readable number or no text layer, so it cannot be
imported: say «no lo sé» for those figures, never guess a page. Take the **consolidated** statements, the
group's, never the parent company's alone.

## 4. Read the pages: only the images

    valor pdf-rasterise <pdf> --pages 60-62 "<folder>"

Each batch goes in a new empty folder (`pages_not_empty` otherwise) under the working folder of the run. The
answer gives `pdf_sha256` (copy it to `report.sha256` of the file), `pages`, `files` and `folder`. Read only
the PNG files that `valor pdf-rasterise` writes (`page-NNN.png`), one page at a time at full size, with the
Read tool. Never open the `.pdf` file itself with it: the engine reads the text layer by its own way, and the
check is that your reading of the image and its reading of the text agree. A figure you cannot read with
certainty is not written.

## 5. Write the candidates file

Use the Write tool: one candidates file per report, never one per statement. Importing a report again
replaces its candidates (and only its own), so a file split by statement would delete the earlier part: if a
reading is wrong, write the whole file again. Never use a heredoc, a `VAR=` in front of a command or a
command of 4,000 characters or more: the permission rule of a headless session refuses them (decision 0009),
so the file is written by the Write tool, which has no such limit, and every `valor` command starts with
`valor`.

The shape (`valor-pdf-candidates/1`):

    {"format": "valor-pdf-candidates/1",
     "company": {"name": "...", "isin": "...", "standard": "ifrs-full", "currency": "CHF", "country": "CH",
                 "ticker": "..."},
     "report": {"file": "<absolute path>", "sha256": "<pdf_sha256>", "url": "<address or null>",
                "kind": "annual", "fiscal_year": 2024, "period_start": "2024-01-01",
                "period_end": "2024-12-31", "months": 12,
                "comparative": {"period_start": "2023-01-01", "period_end": "2023-12-31"},
                "balance_comparative_end": null, "net_change_includes_fx": false, "language": "en",
                "decimal": ".", "thousands": " ", "negative": "parentheses", "carve_out": false,
                "published": "2025-02-13",
                "statements": {"income": {"printed_page": 58, "pdf_page": 60}, "balance": {...},
                               "cash_flow": {...}, "notes": {...}},
                "scale_note_page": null, "currency_change_page": null},
     "candidates": [{"id": "c1", "statement": "income", "label": "Sales", "printed": "91 354",
                     "column": "current", "year": 2024, "page": 60, "scale": "millions", "currency": "CHF",
                     "table": "income", "role": "part", "in_total": 1}]}

**The company** (`company.name`, `company.isin`, `company.standard`, `company.currency`, `company.country`,
`company.ticker`) is used only the first time: `company.standard` is `ifrs-full` or `us-gaap`,
`company.currency` the currency of the statements and `company.country` the two-letter code of the issuer's
country. The ISIN comes from a page of the report or of the investor-relations site, never from memory: if
you do not have one, ask Josemi.

**The report header**, read from the pages:

- `report.file` is the absolute path that `valor pdf-fetch` (or Josemi) gave. A relative name is read from
  the folder of the candidates file, not from where you run `valor`: if no PDF is there, `valor pdf-import`
  fails with `pdf_unreadable`, so write the absolute path. `report.sha256` is the `pdf_sha256` of the last
  `valor pdf-rasterise`. `report.url` is the address the PDF came from, or no value.
- `report.kind` is `annual`, `interim` or `prospectus`; an interim report says `report.months` 3, 6, 9 or 12.
  `report.carve_out` is `true` only for the pre-listing combined statements of a spun-off company, and the
  prospectus is the source: the engine refuses `carve_out` `true` on a report whose `kind` is not
  `prospectus`, and you never declare it for a report whose statements are
  consolidated. When it is `true`, a page whose heading says «Combined» (income statement, statement of
  financial position, cash flow statement; the engine knows these phrases in English only) passes check 0b as
  the group's, and its figures carry the carve-out flag (the C mark). Without the flag the engine refuses
  that page at check 0b. Cite the historical combined statements of the prospectus, never its pro forma
  ones: a page headed «pro forma» is refused whether it says combined or consolidated.
- `report.period_start`, `report.period_end` and the two dates of `report.comparative` are the ones printed
  (a 52 or 53 week year is not calculated). `report.fiscal_year` is not the year the page prints: it is the
  year of `period_end`, less one when the period ends in January, February or March, the label the engine
  gives every source. A year that ends on 31 March 2020 («Annual Report 2020») is 2019; one that ends on
  31 January 2019 (Inditex's «2018») is 2018; one that ends on 31 December 2024 is 2024. An interim is the
  fiscal year of the year end at or after it. The candidates take that year for the current column and the
  year before for the comparative. `report.balance_comparative_end` only when the comparative balance sheet is
  not at the end of the comparative column (an interim compares with the year end).
- The engine holds the dates to one another, and `valor pdf-import` refuses the file with
  `candidates_invalid` if they do not fit: `fiscal_year` must be that label of `period_end`, and the
  comparative's end the label of the year before; the comparative spans as many months as the report
  (twelve beside a transition year); an annual report's comparative ends within a week of the day before
  `period_start`, and its
  `balance_comparative_end` within a week of the comparative's end; an interim's comparative ends within a
  week of a year before `period_end`, and its `balance_comparative_end` lies between the two periods. A
  `scale_note_page` or `currency_change_page` must be a page of the PDF.
- `report.language`, `report.decimal`, `report.thousands` and `report.negative` (`parentheses` or `minus`)
  say how this report prints a number: `1.234` is 1234 or 1.234 only by what the report says. Any kind of
  space as a thousands separator is written as a plain space.
- `report.published` is the date of the approval by the board or of the auditor's report, as printed on a
  page you kept, or the date shown on the investor-relations page the PDF came from; never from memory. If
  none is at hand, ask Josemi.
- `report.statements` gives, for `income`, `balance`, `cash_flow` and `notes`, the `printed_page` and the
  `pdf_page` of `pdf-locate`; for `notes`, the page where the notes of the consolidated statements begin.
  That is the first page of the notes, the page that holds note 1, never a later one; declare the notes
  always when the report has them, since a cash flow with no notes after it runs to the end of the report.
- `report.scale_note_page` and `report.currency_change_page` only if the report prints a page that explains
  a change of scale or of currency between years.

**How the cash flow states the net change** (`report.net_change_includes_fx`). Look at the cash flow page.
If the printed net increase of cash already includes the effect of exchange rates, declare `true`; if it comes
before that effect, which appears in its own row, declare `false`. If the cash flow has no row for the effect
of exchange rates, declare `true`: the two forms then coincide, and `false` would need an `fx_effect` that
does not exist, so the cash line would go to the quarantine. An effect you did not read is found by the cash
roll-forward, which then fails by that amount: it is the engine saying so, not a reason to change the figure.

**The candidates** (`candidates`): one per figure printed, in each column.

- `id` is unique in the file. `statement` is `income`, `balance`, `cash_flow` or `notes` (a note only for the
  lines the notes print: depreciation and amortisation, gross PP&E, leases, dividends per share, shares).
  `label` is the row label exactly as printed, in the language of the page. `printed` is the figure exactly as
  printed (its brackets, minus sign and separators), never converted.
- `column` is `current` or `comparative`; `year` is that column's year; `page` is the PDF page (1-based) where
  you read it. `scale` is `units`, `thousands`, `millions` or `billions` as the page says; `currency` its ISO
  code. On a comparative figure that differs from what the earlier report printed, `restatement_page` is the
  PDF page of this report that declares the restatement, and you read the whole restated statement; never
  otherwise.
- A section of a page with its printed subtotal is a table: the parts have `table` (a name of your own, the
  same for the section) and `role` `part`, the subtotal has `role` `total`, and `in_total` is 1 for a row that
  is added and -1 for one that is subtracted. Put in the table every row of the section, even one the engine
  may not know; exactly one total.
- Never `derived: true`, never a row you computed (an «other» row that makes a total add up), never a
  figure the page does not print: `valor pdf-import` refuses it with `candidates_derived`.
- A dash or an empty cell where a figure should be is no figure: omit that candidate. Never send it as zero.
- A printed subtotal with no row label is never a candidate: omit it (the engine ties the tables to their
  printed totals itself).
- A figure printed in cents or any hundredths (an EPS in cents) cannot be declared, as no scale says it:
  omit it and say so in your note. Never convert it by hand: that would be a derived figure.
- A page with no text layer cannot be imported from that report: say «no lo sé» for its figures.

## 6. Import

    valor pdf-import <company> "<candidates file>"

`<company>` is the stored company or the ISIN of a new one; `--no-esef` as in section 1. If it refuses:
`candidates_format`, `candidates_shape`, `candidates_duplicate_id`, `candidates_derived`, `candidates_months`,
`candidates_year` and `candidates_invalid` name what is wrong in the file (write it again with Write);
`pdf_hash_differs` says the PDF is not the one you drew (draw it and read it again);
`report_of_another_company` says the ISIN is not the company's (never force it); `pdf_unreadable` and
`page_out_of_range`, a path or a page that is not there.

**A PDF that is mostly stakes** is asked as an ESEF company is (the second question of the kind, step 2 of the
workflow): the answer of `valor pdf-import`, and of `valor pdf-recheck`, says so in its `notes` and `kind`, and
no report is printed until it is answered. Where the latest annual balance sheet has no total of assets the
engine knows, `notes` says that it could not be checked: tell Josemi. Answer with `valor pdf-import <company> "<candidates file>" --kind general --kind-reason "…"`;
`--kind holding` is `kind_not_ready`; a fund is answered nothing and the session stops. `--kind auto` takes an
answer back, and `usage` says the company was fetched: it is answered at its fetch. A company imported before
the labels 2026.5 needs `valor pdf-recheck <company>` once before its report.

## 7. Read the answer: what is in quarantine

The answer of `valor pdf-recheck` is that of `valor pdf-import`: it gives `read`, `quarantined`, `unverified`,
`years`, `quarantine` (each with its `cid`, `line_item`, `check` and `why`), `label_not_mapped` (each with its
`cid` and `label`), `upgraded` and `downgraded` (the figures that changed state with this report) and `notes`.
With a label left unmapped it also gives `next`: the command that maps it, with the dates of the columns,
and the recheck that takes it (section 8). For a label that the table marks for the company as no line, it
says so and gives no command: leave it a gap.
A year that only one report backs is `pdf_single`; the next report lifts it (`upgraded`), and a figure that
falls is in `downgraded`. Say in «Lo que no sé» what stays in the quarantine or `unverified`. The code of each
quarantined candidate is its `check`, with the reason in `why`; `pdf-import` gives them, and you do this with
each:

- `printed`: the printed text cannot be read in the format of the header (`printed_dash`,
  `printed_unparseable`, `printed_separator`): fix the decimal or the thousands separator if you declared them
  wrong; a dash is omitted, never a zero.
- `not_consolidated`: the page is not the group's (a parent company or an entity alone): find the page of the
  consolidated statement and name it; never the parent's figures.
- `text_lookup`: the engine did not find that figure in that row and that column of the text layer. Check your
  reading against the PNG again, and the label exactly as printed; never fix a value or a label just to pass.
  `label_ambiguous` (the label is printed twice on the page with different figures) is a right refusal: leave
  it a gap. A candidate whose own page is a scan (a continuation page, say) comes here with `no_text_layer` in
  its `why`: the engine cannot check it, so leave it a gap and say «no lo sé». If the declared page of a whole
  statement is the scan, it is quarantined as `page` instead (see that item).
- `unit_disagrees`: the page prints in what its figures are («(EUR million)» in the title, «In millions of
  CHF» over the years, «$ million» over the columns), and the `scale` or the `currency` of the candidate is
  not that: look at the heading of the page in the PNG and declare the unit it prints. A page that prints no
  unit the engine reads (another language, or a phrase with other words in it) is not checked this way.
- `duplicate_disagrees`: the report prints one line twice with two values (the profit in the income statement
  and the cash flow): look at both in the PNG; one is wrong, or the two labels are not the same quantity.
- `sign`: the figure has the opposite sign to what the chart stores; check the brackets in the PNG, or the sign
  of the label override (section 8).
- `identity`: an accounting identity or a table does not add up: read the rows of it again in the PNG; if every
  reading is right, the page is not something the engine can add up (a row missing from the table, another
  basis) and the figure stays out: never change a figure to make it add up.
- `table_shape`: a table without a total, or with two, cannot be added up: give it exactly one `total` row and
  its `part` rows, or leave those rows out of any table.
- `scale`: a figure jumps by a thousand, a million or a billion (either way) against the neighbouring year:
  check the scale in the heading of the page; if the report really changed it, `report.scale_note_page` names
  the page that says so. A jump says the declared scale is wrong, not the line alone: every figure of the
  report declared in that scale goes to the quarantine with it, and the same for `currency`.
- `currency`: the currency differs from the neighbouring year: check `currency`; if the report changed it,
  `report.currency_change_page` names the page; never convert.
- `comparative`: the figure differs from the same year in the next report: re-read both in the PNG; it is a
  restatement only if the later report says so on a page (`restatement_page`); otherwise a reading is wrong.
- `esef_overlap`: the figure disagrees with the ESEF figure of the same year, or the ESEF check could not look
  at it: the ESEF figure stands; say it, never fix the PDF figure.
- `no_check`: no identity, table, tie or cross-check covers the figure (check 1), so only check 0 says it is
  the line's: it is never stored, even when the next report prints the same figure or the ESEF comparative
  agrees. Group the rows of its section as a table if the page prints a subtotal; otherwise it stays out and
  the line is a gap. A row of a table that is refused or maps to no line leaves the other rows of that table,
  in both columns, with no check.
- `page`: the printed page of a statement is not the PDF page you gave, or that page has no text layer (a
  scan): locate it again (section 3); a scanned statement cannot be imported from that report. The same code
  says that a candidate's `restatement_page` is not a page of the PDF: cite the PDF page that prints the
  restatement.
- `date_unproven`: the report's `period_end` falls in January, February or March, where the years a page prints
  do not say which year they label, and no statement page prints that date in full («31 January 2019»,
  «January 31, 2019», «31/01/2019», «2019-01-31»), or one prints a close a year after it (the header's dates
  are a year early). Every candidate of the report is refused. Look at the balance sheet's heading: give the
  `period_end` (and the `fiscal_year`, its label) that the page prints, with that page as the balance sheet's
  `pdf_page`; if no statement page prints the date, the report cannot be imported.
- `outside_statement`: the PDF page you cited is not a page of the statement you named. A statement runs from
  its `pdf_page` to the page before the next statement starts, and the notes from theirs to the end. The
  statement picks the line a label is read as (the minorities' equity on a balance sheet is not their share of
  the profit), so look at the PNG again: fix the `statement` or the `page` of the candidate, or the `pdf_page`
  of a statement you declared wrong, and import the whole report again; never name a statement the row is not
  printed in.
- `statement_unproven`: the label is read as a different line on each statement (keyed on the statement in the
  company's table or the generic one, or mapped on one statement only), and the page does not prove the
  statement you named. Only the page where that statement alone starts, with another starting after it, proves
  it: not a later page of it (a statement you did not declare, such as the changes in equity, may sit there),
  not a page where two statements start (a spread), and not a statement with nothing declared after it. If the
  notes were not declared, declare their first page and import the whole report again; otherwise leave it a
  gap and say «no lo sé».
- `label_not_mapped`: no chart line is named by that printed label: propose a label override (section 8) or
  leave it a gap. The same code is given when the label does map, but to a line of another statement than the
  one where it was read, or to a line that is read on the face of its statement and is not allowed from a
  note: an override does not fix that, so leave it a gap. While such a row of a statement is unread, every
  line that statement did not give in that year, or in that interim period, is a gap (a figure not read in
  the PDF), never an assumed zero: the row may be that line.
- `label_override_conflict`: two overrides map this label to different lines (or signs) for the same period:
  remove one with `valor override remove <id>` and then run `valor pdf-recheck <company>`.
- `label_override_continuing`: a label override maps a profit of the continuing operations alone to
  `net_profit` or to its attribution, which it never is (an override made before the engine refused them):
  remove it with `valor override remove <id>`, run `valor pdf-recheck <company>`, and leave the row a gap.
- `candidates_invalid`: the dates or the years of the header do not fit one another (section 5): the
  `fiscal_year` is not the engine's label of `period_end`, or the comparative is not the period before, or a
  page the header names is not in the PDF. A header stored before the engine checked this is refused at every
  `valor pdf-recheck`, every candidate of that report with it: correct the header from the pages and import
  the whole report again; never move the years to fit.
- `candidates_shape`, `candidates_duplicate_id` and `candidates_year`: the candidates file is malformed for
  that candidate (a field of the wrong shape, an id used twice, a column whose year is not the report's): fix
  the file and import it again, the whole report at once.

## 8. Label overrides and recheck

For each label that `valor pdf-import` lists in `label_not_mapped`, and for a `sign` that a label's own sign
explains, you may propose:

    valor override <company> "<printed label>" <line_item> --from <date> --to <date> --reason "<why>"

`--from` and `--to` cover the period ends of the report's columns; add `--sign -1` when the label prints a cost
in brackets that the plan stores positive. Without `--sign`, a label override stores the figure with the sign
it is printed with (sign 1), never the default sign of the line's XBRL concept. The reason says what the page prints and why it is that line; the
override is shown with J and Josemi is asked about it in the interrogation. Then:

    valor pdf-recheck <company>

It assembles the stored candidates again, with no network, and answers like the import.

When `valor accounts <company>` answers `stale_data` and asks for a recheck, the engine's label table has
changed since the import: run `valor pdf-recheck <company>`. A label the generic table no longer maps because
its printed text names more than one quantity (earnings per share, income tax, associates, R&D and other
intangibles) then moves to `label_not_mapped`: give it a label override of this company only where the page
prints the line's own quantity, or leave it a gap.

These rules decide whether to map a label (the traps of the first measurements):

- Map a label only when the printed row **is** the chart line's quantity on that statement.
- Part against whole: intangibles with or without goodwill, PP&E with or without right-of-use assets,
  borrowings with or without leases, «trade and other» receivables or payables.
- Basis: profit from continuing operations is never `net_profit` (`valor override` refuses it);
  attributable against total; paid against proposed; interest paid against interest expense.
- Sign: a cost printed in brackets that the plan stores positive needs `valor override --sign -1`.
- When in doubt, leave it a gap and say so: a gap is honest, a wrong mapping is a wrong figure.

## 9. Carry on

With the reports imported, the company is `pdf:<ISIN>` (or its ESEF company, now with PDF years): go
on at `valor accounts` in step 2 of the workflow, with that name; `valor gaps` has a `pdf` part for what is
still in quarantine. The tables mark a PDF figure `P` (checked), `P½` (checked in part: `pdf_checked_partial`)
or `P¹` (one report only: `pdf_single`) and a prospectus year `C`; say in the note what each means.
