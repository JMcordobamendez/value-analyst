# 0018 — How the report looks, and what the look may not touch

Date: 2026-12-23. Josemi read the note of Grupo Insur and asked for a better and nicer report. Question: how
much can the page change without opening a door that `check-note` and `check-pdf` keep shut? It amends 0007.

## Evidence

Measured on the delivered Insur note (42 pages, same words and tables, printed again with this layer):

- 30 pages instead of 42. No landscape page is left: its tables have seven years and need no more than the
  width of a portrait page.
- A citation printed the 64 characters of the hash of its document. 124 citations did so.
- The interrogation, the unknowns, the sources and the recorded measures were cut into parts of at most
  40 lines, each kept whole: a part that did not fit left the rest of its page empty.

## Decision

- **The change is in the print layer only.** The note, the run's tables and every anchor stay as they were.
  `printrefs` (names), `printlook` (dress) and `printchart` (charts) make HTML; none writes to the note.
- **A source prints its name, not its id.** `valor name-source <run> <id> "<name>"` keeps it in the run
  (`source_names`), and `report-tables --run` over the same file keeps it. Without a name the page prints what
  the run knows (the year of an ESEF report, or the site and date). A number in a name must be in the source: its
  address, its dates or its stored text. No two sources print the same name.
- **One reading of the tags.** The printer and the count of `check-note` both go through `printrefs.segments`,
  so an id that is not printed is not counted and a year in a name is.
- **The engine's own words** (the line under the title and the charts) are `pdfreport.engine_text`, made from the
  run, whose hash `check-pdf` has verified. Only their numbers are allowed on top of the note's, each as often
  as it is there.
- **Charts are read from the tables of the run** and drawn as boxes with text: a picture is still
  `pdf_image_found`. A year without a figure has no bar and no zero; fewer than three years make no chart.
- **Long lists may run on.** `printlook.FLOWING` (interrogation, unknowns, sources, recorded measures) has no
  years to compare across a page: its parts print as one list that breaks between two rows, with its header
  again. Any other table is still printed whole (`table_split`).
- **Landscape by need.** A table of eight columns or more lies down only if its figures leave no room for its
  labels upright (`needs_landscape`); `check-pdf` asks the same of the run's text of the table.
- **Fonts.** Noto Sans and Noto Serif (OFL, licence beside them) set the text; DejaVu stays for the signs they
  lack and for the markers, whose whole span must be in one font to be read back.

## What it costs

- `check.json` of an older note counts the ids as printed: to print it with this engine, run `check-note` again.
  A delivery already made stays valid: `check-delivery` compares hashes and does not count again.
- The reasons of the judges are printed as they were written, some in English: they are a record.
- A quoted row of a table (five numbers or more) is set small and grey. It is still a quotation, checked as one.
