# Figures printed as an image: design

Date: 2026-12-27. Status: accepted, phase 0 passed, no code. Amends 0017 (point 3) and 0003 when accepted. Pages are pages of the PDF.

**The case.** Colonial SFL prints its EPRA net initial yield (3.75 %, p. 36) and the property of its minorities (986 M EUR, p. 38)
in tables pasted as pictures in «Annual Results 2025». `valor printed-measure` finds no text to quote, so the table «Qué descuenta
el precio» came out empty: minorities are 14.3 % of equity, over the 5 % limit.

## 1. The proposal
The starting idea was two blind readings, a sum and a mark. It is kept, with three changes:

- **The arithmetic is the gate; the readings are testimony.** Two models may misread alike, and may "repair" a digit so that a
  table adds up. A figure enters only if the table's own printed numbers bound it to within 1 %.
- **An amount also needs an anchor**: another cell of the same table must equal a tagged figure of that year. It proves scale,
  year and company, which no sum does (a table adds up equally in thousands, or in the 2024 column).
- **The engine cuts the picture**, and only where the PDF has no text. The session chooses no rectangle.

A record claims this and no more: *two readers, blind to each other, copied the same cells from this picture, and those cells
agree with one another and, for money, with the accounts.* It never says that the engine read the picture.

## 2. Is it really a picture?
`valor image-table <pdf> --page 36 --out <folder>` lists the pictures of the page and cuts one (`--image 2`), drawn as the page
shows it at twice its own resolution. All must hold:

1. It is a raster image placed on that page (PyMuPDF `get_image_info`), and covers 5 % to 60 % of it.
2. **No word of the text layer has its centre inside its box.** Hidden text counts: tried on p. 36 with an invisible «3.75%», and
   it is seen. Otherwise `image_has_text`: use the normal command.
3. When recording, the figure is sought as a whole number in the text of the whole PDF. On a row that shares a word of four
   letters or more with the label read: `figure_in_text`, with the page, and the normal command is the only way. Any other hit is
   listed in the answer.

So a quotation that the normal check refused cannot come in here: where there is text, this route is closed. `has_text_layer` does
not serve: it is of the page, and p. 36 passes it (23 words of headings) while p. 38 does not (10). Tables drawn as vector
outlines, charts and whole scanned pages are refused.

**Look elsewhere first** (skill rule): the figure may be text in another document. For Colonial it is not: neither is in the text
of its results, slides, consolidated accounts or integrated report, all in English.

## 3. The two readings
- **Who.** A new agent, `value-image-reader`, dispatched twice: Sonnet and Opus. The session that writes the note is never a
  reader: it knows which figure it wants, and it may have seen other pages.
- **What each gets.** A scratch folder of its own with `table.png` only. Not the company, the measure, the figure wanted, the PDF
  or the other folder. The picture alone, because reading a PDF also shows its text layer (0003).
- **What each returns.** The **whole** table, so that it cannot tell which cell matters: `title`, `unit_text`, `columns` (each
  heading in full), `rows` (`label`, `cells` as printed) and `notes`. `?` for what it cannot read. Its brief: «Copy. Do not add,
  correct or complete. If the table does not add up, copy it as it is.»
- **How it is kept.** The reader saves it with `valor image-return --copy <folder>`, as auditors do with `audit-return`. The
  session never writes one. The engine cannot prove that; the traces can (same limit as the audit).
- **Disagreement.** Compared: the figure's cell, every cell of the check and of the anchor, their row labels and column headings,
  and any note mark on them. Numbers must match exactly; words, after folding case, blanks and punctuation. Any difference, or a
  `?`: `image_readings_differ`, nothing is recorded and the figure goes to «Lo que no sé». No third vote and no second try with
  the same picture: asking until two agree proves nothing. Differences in other cells are stored and shown to the auditors.

**Independent of what?** Of the session, of the figure wanted and of each other. Not of the habits that two models of one maker
share: hence section 4.

**Local OCR: no.** There is none here. PyMuPDF has the Tesseract call but no language data («No tessdata specified and Tesseract
is not installed»); the ONNX models it brings find layouts, not letters. See section 8 for what can be done.

## 4. The arithmetic
One check at least, in the row or the column of the figure, never elsewhere, so that a cell of another year cannot slip in:

| Option | Meaning | Colonial |
|---|---|---|
| `--sum-row "<column>; <column> = <column>"` | columns of the figure's row add up | 11,392 + 387 − 986 = 10,793 |
| `--sum-column "<row>; -<row> = <row>"` | rows of its column; a leading `-` subtracts | 11,945 = 11,392 + 458 + 89 + 6 |
| `--ratio "<row> / <row>"` | a percentage and its two operands | 377 / 10,056 |

- **Tolerance: the rounding of the printed digits and nothing else.** Each number is an interval of half its last digit; the check
  holds if the intervals meet. A sum of *n* terms may miss by (*n* + 1) / 2 units. It is needed: 10 of the 20 vertical sums of p.
  36 miss by one unit.
- **Strength.** The engine computes every value of the figure that would also pass and stores the range. If the farthest is more
  than 1 % away (the limit of rounding in 0019): `image_check_too_weak`. Several checks: all must hold and the range is what
  passes them all. The range goes to the note.
- Dashes, «na» and blanks cannot be terms. Numeric cells of the row or column that the check leaves out are listed.

**Anchor**, compulsory for money: `--anchor "<row>|<column>=<chart line>"`. A cell with three digits or more that equals, at the
declared scale and within its rounding, the tagged figure of that year. If it equals the year before too, it is refused. Colonial:
cash 150 against a tagged 150,391 thousand (542,717 the year before). A percentage needs none, since it has no scale; the note
says there was no anchor.

**«No se puede»**, always: a table where nothing adds up to the figure; a ratio whose operands are not printed; a lone number in a
graphic; a check too weak (the 8 of net debt, p. 38, could be 6 or 10); an amount with no anchor; a cell with `?`; «absent»; the
sum of parts. Nothing forces one in.

## 5. Reading a number
- **Comma or point.** Readers copy the characters. The engine lists what each can mean with the rules of `pagequote` (`1,384` is
  1384 or 1.384). If the table shows no unmistakable mark (`3.75%`, `11,938.4`) and the check holds under two meanings, the anchor
  decides; with no anchor, `image_figure_two_ways`.
- **Scale.** Declared with `--scale`, proved by the anchor. Both readings of «In million euros» are stored and printed.
- **Sign.** Brackets or a minus are negative inside the check. What is recorded follows today's rules: `minority_property` is
  typed 986, and `--negative` must match the printed sign in the measures that admit it.
- **Year.** The heading of the figure's column, as both read it, must hold the fiscal year; if it names no year, the title of the
  table must («December 2025», p. 38). A heading with another year is refused: 3.28 % (2024) also passes its ratio.
- **Notes.** A mark on a cell is copied apart, `43.1% [1]`, never as a digit. Every note of the picture is stored and shown, also
  those with no mark: p. 36 ends «Exclude Haussmann due to the recent delivery of the project», which bears on the 3.75 %, and the
  note must say so.

## 6. What is stored, and what can be checked again
A nullable column `image` (JSON) in `printed_measure`; it takes the next free migration (`feat/sotp` already takes V10 and V11).
`quotes` is empty for these records. The picture goes to `images/` in the data folder, never to git.

| Stored | Checked again with no network and no model |
|---|---|
| SHA-256 of the PDF, page, image number, box, digest of its pixels | the picture is still there and has no text over it |
| PNG that was read and its SHA-256 | same file |
| both returns whole, their SHA-256, the model that ran | the cells used still agree |
| cells, check, anchor, range that passes | the arithmetic, and the anchor against today's facts |
| text of the page outside the picture | same text |

`audit-copy` and `check-delivery` do all this again, so a restated tag that breaks the anchor is seen. **Not checkable again:**
that the readers were blind, and that the picture says 986. For that there is only the PNG, and whoever looks at it.

## 7. What the reader and the auditors see
- **Mark.** A new letter, `I`, after the base: `P½JI`. A flag, so every figure computed from it carries it too (the yield that the
  price discounts). Legend: «leída en una imagen del informe por dos lectores automáticos; no hay texto con que comprobarla».
- **Footnote** in `printed_measures` and `price_discount`: «Leída en una imagen (p. 38). Cuadra con su tabla: 11.392 + 387 − 986 =
  10.793. La cuenta admite de 984 a 988.» For a percentage, also «Sin contraste con las cuentas».
- **Prose.** Only `{{valor:printed.<id>:<year>}}`. `[cita]` and `[dato]` go on refusing pictures: no text, no quotation.
- **Audit copy.** `sources/printed-measure-<id>.png`, and a `.txt` with the text of the page, both readings and the check, under
  the heading «Leído en una imagen, no es texto del informe». An answer may quote it only as what was read.
- **Auditors** (agent files): open the PNG and read the cell *before* the `.txt`. Is it this row, column and year? Is it the plain
  yield and not the topped-up one (both pass their own ratio)? Does a note of the picture change it? Is it printed as text in
  another document? A different reading is a question that removes the record unless answered. The judge has the PNG too.

## 8. Tried by hand on the two tables
File: `Annual Results 2025_3.pdf`, colonial-sfl.com, 47 pages, SHA-256 `631824be…efc2a`, read on 2026-12-27.

- **Gate.** 60 pictures over 5 % of their page, on 35 pages; 58 have no text over them, and 2 (pp. 1 and 17) are refused. The two
  tables are images 248 and 260, at 174 and 153 dpi.
- **3.75 %.** 377 / 10,056 is between 3.744 % and 3.754 %. Of 0.00 to 9.99, only 3.74 and 3.75 pass: the largest error it can hide
  is 0.3 %. All ten yields A/B and C/B of the table pass, and its 20 vertical sums.
- **986.** The row closes exactly and admits 984 to 988 (0.2 %). It is printed again in the total of its column. Cash anchors the
  table. The LTV of the same picture, 46.8 %, is text on p. 11: 5,312 / 11,345 = 46.82 %.
- **Matching the shapes of the digits** (numpy, which PyMuPDF already brings; about 60 lines, rows placed by hand and each cut
  helped by the length of the text expected). Each digit is compared with those of the other cells, labelled by the reading. On
  p. 36, 292 of 293 agree, the three of 3.75 among them, so it would tell 3.74 apart. On p. 38, 82 of 87: italics are few, and
  **the 6 of 986 looks like an 8**. A good witness and a bad gate today: left for phase 3.
- **Not tried.** There was one reading, by this session, which knew the figures: no two blind readers, since this task could
  launch no agents. Nor `valor` end to end, nor the Spanish edition. Phase 0 is for that.

## 9. Where it applies
- **First: `printed-measure`, for `net_initial_yield` and `minority_property` only.** A line `image = true` in
  `printed_measures.toml` opens a measure; opening another is that line, a real case and its test.
- **Next**, on a real case: `ltv`, `occupancy`, `nav`, the FFO terms; then `group-part` (sum of the parts) and the ratios of
  insurers and banks, whose solvency tables give a ratio and its two operands.
- **Not:** `share-count`, `own-cash`, `override` and `total_debt` (the audited accounts have text, and these move everything);
  `pdf-import` (whole statements); quotations in the prose.

The definition is still quoted from text (Colonial's is on p. 42). `--value` is typed as always and must equal the cell;
`--readings` and `--quote` exclude each other:

    valor printed-measure COL --measure minority_property --fiscal-year 2025 --value 986 --scale millions
      --pdf results.pdf --page 38 --readings "$A" "$B" --cell "Investment properties at fair value|Non controlling interest"
      --sum-row "Group as reported 2025; Share of material associates; Non controlling interest = Combined 2025"
      --anchor "Cash and cash equivalents|Group as reported 2025=cash" --reason "..."

## 10. Rejected
- **Two readings and no arithmetic**: two witnesses with the same eyes. **Arithmetic and one reading**: a slip inside the range
  goes unseen. **A majority of three**: turns a doubt into a figure.
- **The session as a reader**: it knows the answer it needs. **A rectangle of its choice**: could cut off a heading or a note.
- **Computing the yield from 377 / 10,056**: 0017 refuses yields of the engine; the figure is the company's, the division only
  checks it.
- **An outside OCR service, or installing one**: sends documents out, or adds a dependency, for a third fallible reading.

## 11. Risks
- **Both readers repair the same digit.** The worst one: the sum then holds by construction. Phase 0 measures it.
- **Right cell, wrong meaning** (gross yield, pro forma, another perimeter): no check sees it. Label, notes and auditors.
- **A neighbouring digit** inside the range: 985 for 986. It is printed, and is worth 0.2 %.
- **PyMuPDF decodes a picture in another way**: the digest changes, not the PNG. It asks to cut it again; the figure is not
  refused.

## 12. Phases
0. **Measure the readers**, before any code. Six pictures: the two of Colonial and four altered copies (a digit changed so that
   the sum breaks; the year headings swapped; half the resolution; a note mark glued to a figure). Two models, two runs: 24
   readings. Go on only if no altered cell is "repaired" and the two real tables are read right every time. If one is repaired,
   the route waits for phase 3.
   **Done, 2026-12-27: go on.** Twelve blind readers, two pictures each: 24 readings. The four altered cells (986 → 936, 4,823 →
   4,828, 377 → 379, 3.75 → 3.78 %) were copied as printed by all four readers of those copies: 16 of 16, none repaired. The two
   real tables were read with no wrong figure, 8 of 8. At a third of the drawn size (two thirds of the picture's own resolution)
   the swapped years and the mark glued to 163 were right too, 8 of 8. The differences were in words, not in figures: note marks
   as `[1]`, `[(1)]` or `(1)`, joined headings with or without a dash, and once a row of dashes given apart. So the comparison
   finds rows and columns by label, never by position, and folds the brackets of a mark. The limit: one company and clean pictures;
   a blurred scan was not tried.
1. **Gate, readings and record**: `imagetable.py`, `image-table`, `image-return`, the options of `printed-measure`, the migration,
   the mark `I`, the audit copy, the reader agent, the three auditors and the judge, `printed-measures.md`, `contract.toml`,
   seeded failures. After `feat/sotp` and `feat/ffo`, which touch the same files.
2. **The strip of the picture in the annex**: the table's heading and the figure's row, drawn by the engine, so that whoever reads
   the note sees it with their own eyes. More measures.
3. **Shapes of the digits**, as a second gate or a warning, once measured on ten tables. `group-part`, insurers, banks.

## 13. Acceptance
1. Colonial 2025: 3.75 % and 986 are recorded; `price_discount` gives all its figures that need them, each with `I` and a footnote.
2. Refused, each by its code: 3.94 % (topped-up) typed for the row of the plain yield; 3.28 % for 2025; 896, 968 and 966 for 986;
   986 in thousands; the 8 of net debt; one return with 985; a return with `?`; 986 with no anchor.
3. A PDF with the table as text, visible or hidden, is refused here; if visible, the normal command takes it.
4. Changing one byte of the PDF, the PNG or a return, or restating the cash tag, is seen by `audit-copy` and `check-delivery`.
5. The auditors' copy has the PNG and no path of the machine. No picture or PDF in git: tests draw their own tables. A company
   with no such record does not change by one byte. A mutation of each gate is killed by a test.

## 14. Decisions
Mine, open to change: arithmetic compulsory; anchor for money; 1 %; no retry; Sonnet and Opus; two measures first. Settled by
the controller, open to Josemi's word: (a) a percentage with **no** anchor to the accounts is accepted, and the note says so; (b)
the strip of the company's picture goes in the annex (phase 2); (c) phase 0 decided whether this is built.
