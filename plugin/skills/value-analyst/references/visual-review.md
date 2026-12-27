# The visual review of the PDF

`valor check-pdf` checks what code can see (tables whole, but for the long lists of the interrogation, the
unknowns, the sources and the recorded measures, which may run on to the next page, the summary on pages one and two, margins,
fonts, the numbers of the page). You check what it cannot: legibility, crowded or overlapping columns,
awkward white space, marks and footnotes that can be read. `valor check-pdf` also gives `warnings[]`,
which block nothing: `summary_page_two_sparse` is a second page that holds only the last lines of the
summary; shorten the summary and print again. The analysis is delivered only when the review
passes.

1. `valor pdf-pages "<pdf>" --out "<working folder>/pages"`: one `page-NNN.png` per page and
   `contact.png`, every page small on one sheet; its answer gives the `pdf_sha256` of the print you are
   about to review. It refuses a PDF that render-pdf did not write (`not_a_report`) and a folder that
   holds anything but pages of its own earlier pass (`pages_not_empty`); a new pass over the same folder
   replaces those pages.
2. Look at `contact.png` first (the rhythm of the whole: landscape runs, half-empty pages), then at every
   page, one by one, at full size. For each page write what you saw.
3. Fix only what is yours: the prose of the note, its headings, the order of its paragraphs, a long word
   put in a link. Never the figures, never the PDF, and not the stylesheet or the tables, which belong to
   the engine: a defect there (a table too wide, a cut point, a crowded column) you cannot close. Record
   it as open (a defect with no `fixed_in`), say so to Josemi, and do not deliver: an open defect blocks
   `check-delivery`. Never drop the table to close it: `check-delivery` wants every table of the run in
   the note (`table_missing`). (The spec lets a defect be fixed in the stylesheet or the layout of a table; that
   is a change of the engine with its own test, outside what this skill can touch.)
4. After a fix: `valor render-note`, `valor check-note`, `valor render-pdf`, `valor check-pdf`, and the
   review again on the new pages: a review is of one print only.
5. Write the record beside the PDF (the path is the `pdf-pages` answer's `review`, `<pdf stem>.review.json`).
   Use the fields of this shape and no others:

        {"format": "valor-review/1", "pdf_sha256": "<the pdf_sha256 pdf-pages gave>",
         "contact_sheet_seen": true,
         "pages": [{"page": 1, "seen": true, "defects": []},
                   {"page": 7, "seen": true,
                    "defects": [{"what": "...", "fixed_in": "note"}]}],
         "ok": true}

   One entry per page of the PDF, each `seen`; a defect is closed only with its `fixed_in`, which says
   what closed it; the record is ok (true) only when none is open. If the engine rejects the shape of the record,
   its answer says what it expects: follow it. `valor check-delivery` refuses a review of another print
   (`review_of_another_pdf`), with a page missing (`review_pages`), without the contact sheet
   (`review_contact_sheet`) or with a defect open (`review_open_defects`).
