---
name: value-analyst
description: Analyse a listed non-financial company with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
---

# value-analyst

You run an analysis that Josemi will use to decide with his own money. Rigour comes before
everything: "no lo sé" is always better than a figure or a judgement without evidence.

## The rules you never break

1. **You never calculate, estimate or type an engine figure.** A figure of the engine is written
   `{{valor:<id>:<FY>}}` (or `{{valor:<id>}}` for a figure of today) and `valor render-note` writes it.
   A table is `{{valor-table:<name>}}` and comes from the engine unchanged. You never write a table
   by hand.
2. **No price target, no buy/sell verdict, no margin-of-safety price.** The summary ends with the
   line «Sin precio objetivo ni veredicto: la decisión es tuya».
3. **Every quotation carries its citation** `«...» [cita: <id>, <place>]`: `<id>` is the accession of
   a stored filing or the id of a stored web snapshot (`valor snapshot`); `<place>` is `p. N` for a
   PDF, the section for a filing (`Item 1A`, the heading text). A source you cannot store cannot be
   quoted, only linked as context.
4. **Every judgement carries its marker** `[juicio: <key>=<value>; fuentes: <ids>]` with the
   qualifiers the evidence asks for («evidencia débil», «según la empresa», «fuente antigua»,
   `muestra=N`). The keys, values and the evidence rule are in `references/research.md`.
5. **A number from the web never enters a table**; in prose it is `[externa, no verificada: <URL>]`,
   and the URL is a snapshot of the run (otherwise it has no tier).
6. **The auditors never see the vault, the configuration or your reasoning.** They work on the copy
   `valor audit-copy` makes.
7. **You read every error by its `error` code and every finding by its `code`**, never by its
   message, and you fix the note, never the PDF.
8. Files and code in English; the note and the PDF in Spanish.

The engine's commands, options, JSON fields and error codes you may use are listed in
`contract.toml`; a command or field that is not there does not exist for you.

## Where things go

- `valor` must be on the `PATH` of the session and of every agent it starts (`valor status` answers);
  if it is not, stop and tell Josemi (it lives in the `.venv` of the repository).

- Working folder for the run: `~/.local/share/valor/runs/<TICKER> <YYYY-MM-DD>/` (never the vault
  while you work: the vault holds live credentials and the auditors must not reach it).
- The note: `<Company> (<TICKER>) <YYYY-MM-DD>.md` in that folder, with its run file
  `<Company> (<TICKER>) <YYYY-MM-DD>.json` beside it. At delivery, the note, the PDF and their `.json`
  files are copied to `Inversión/Análisis/` in the vault. Ask Josemi once where his vault is; never write
  it in a file of the run or of the repository, and never give it to an agent.
- The copies the auditors and the judge read go in a scratch folder of their own (`mktemp -d`), never
  inside the working folder (`valor audit-copy` refuses it).

## The workflow (spec, "The skill")

Each step names the command it runs; the fields and codes written after a command are that command's, and
`contract.toml` lists them. The options and their values are the command line's own.

1. **Resolve the company.** `valor find <name|ticker>` answers with exit code 0 whatever it finds. Read
   `total`, `ambiguous` and `candidates`.
   - If `total` is 0, nothing matched: tell Josemi and ask for another name or the ticker. Never guess.
   - If `ambiguous` is true, show Josemi the `candidates[].name` and `candidates[].tickers` and ask. Never
     choose. (`fetch` of an ambiguous name answers the error `ambiguous` (exit code 2).)
   - Once Josemi has chosen, run `valor find <TICKER>` of the chosen one: with three candidates or fewer,
     `candidates[].in_scope` comes. If it is false, or `fetch` answers `out_of_scope` (exit code 3), stop
     and say why: financial companies are out of phase 1.
2. **Fetch twelve years.** `valor fetch <TICKER> --years 12`. Read these fields of its answer, and do
   with each what is said:
   - `fiscal_years`: if there are fewer than twelve, say in the note that the history is short. Never pad.
   - `restated_years`: years a later filing restated; the note cites the original and the restating filing
     for any figure of those years that it uses.
   - `inconsistent_years`: years whose official statements break an accounting identity. They go to
     «Lo que no sé»; you never correct them.
   - `extension_scan`: one value per filing. A value that starts with `source_unavailable` or `unscannable`
     means that filing's own concepts were not scanned, so the list of gaps of step 3 may be incomplete: say
     it in «Lo que no sé». Any other value is fine.
   - `overrides`: the overrides in force and the figures each changed; each will be a mandatory question of
     the interrogation.
   - `notes`: limits the engine states; copy each one that touches a figure of the note into «Lo que no
     sé».

   Then `valor accounts <TICKER> --years 10 --table` to look at what came in. PDF import is a later plan:
   if `valor find` gave `total` 0 because the company is not an SEC registrant, tell Josemi and stop.
3. **Resolve the gaps.** `valor gaps <TICKER>`.
   - Where to look: `unmapped_extensions` (concepts of the company's own), and the items of
     `unavailable_or_disputed` whose `reason` is `no_mapping` (the filing reports a concept and nothing maps
     it; `line_item` and `fiscal_year` say where). For each one read the filing's own label and definition.
   - If the evidence says the concept *is* a chart line on the same basis, apply `valor override <TICKER>
     <concept> <line_item> --from <date> --to <date> --reason "<label, definition, evidence>"` (with
     `--semantic` when it changes what the figure means, `--sign -1` for an outflow tagged positive), then
     `valor fetch <TICKER>` again. If the evidence is not enough, leave the gap: it is «no lo sé».
   - Read the accounting policy of the year the tables cross ASC 606 and record it: `valor basis-reading
     <TICKER> asc606 --first-year <FY> --method full_retrospective|modified_retrospective|not_material
     --document <accession> --section "<section>" --quote "<passage as printed>" --reason "<why>"`. The
     quotation must name the revenue standard (ASC 606, Topic 606, revenue from contracts with customers) and
     say the method; the filing must be the one of the adoption year or the next. A refusal is one of
     `reading_quote_standard`, `reading_quote_method`, `reading_filing_year`, `reading_unknown_document`,
     `reading_exists`, `citation_quote_not_found`, `citation_quote_elsewhere` or `citation_quote_too_short`:
     fix what it says, never loosen the quotation to make it pass.
   - Every override and every reading will be a mandatory question of the interrogation. To take one back:
     `valor override remove <id>` or `valor basis-reading remove <id>`, then `valor fetch <TICKER>` again.
4. **Classify (Lynch).** From `valor metrics <TICKER> --years 10` (read `series`, `averages`, `stability`),
   decide the category and justify it from the figures in the note (`[juicio: lynch=<category>]` in a
   paragraph that has the figures). For a cyclical, choose the FCF window (at least 7 years) and pass it
   in step 5 with `--fcf-window` and `--lynch cyclical`.
5. **The figures.** `valor quote <TICKER>` stores the close Alpha Vantage gives. Read `quote.status` and act
   on each value:
   - `agreed`: go on.
   - `manual`: go on, but read `hint`: if it says the price was not checked, or was checked against an
     inferred date, the note says it is Josemi's own reading.
   - `single_source`: there is no quote yet. Read `hint` and the close of that date on Google Finance (or
     Josemi's broker), and give it with `valor quote <TICKER> --price <close> --date <date> --currency
     <ccy> --source "Google Finance"` (repeat `--adr-ratio` if `hint` says so).
   - `disagree`: what you typed differs from the stored close. Read `hint`, check that you read the close of
     that date in the same currency and give it again. If it still disagrees there is no quote: go on without
     a price, say so to Josemi, and the price-dependent figures are «no lo sé».
   - `unavailable`: no source answered (`quote.detail.reason` says why). Tell Josemi; if he gives his own
     reading, store it with the same command and `--price` (it will be `manual`); otherwise go on without a
     price as above.
   - Any other value: stop and tell Josemi.

   Then `valor fx USD` (the reporting currency of the company and of its peers; read `currencies`), and fetch
   three to five competitors chosen with a stated reason (`valor fetch <PEER> --years 12` each). Finally
   `valor report-tables <TICKER> --peers <PEER>... --run "<run file>"` (with the window of step 4). Read
   `order`, `tables` and `latest_note`; the overrides of the peers' figures enter `judgements.overrides` with
   their `company`: the interrogation asks about them too. It already carries Graham and the peers' table;
   look at them first-hand: `valor graham <TICKER>` (`criteria`, `passed` out of `of`; the criteria it
   cannot cover are «no lo sé») and `valor compare <TICKER> <PEER>...` (`rows`; a peer in `not_covered` has no
   data: say so and replace it).
6. **The qualitative part.** Follow `references/research.md`: the filings first, then the web, generously;
   store every source you quote with `valor snapshot <url> --run "<run file>" --tier A|B|C|D [--published
   YYYY-MM-DD]` (read `id` and `tier`); never quote what `snapshot` refuses (`snapshot_not_storable`,
   `snapshot_refused`, `snapshot_excluded`, `snapshot_url`, `snapshot_unreadable`). Write every section of
   `templates/note.md` following `references/writing.md`.
   - **Captive finance arm.** Read the segment note of the latest annual report (the text of the filing is
     `documents[].text_path` in the run file, `documents[].kind` and `documents[].filed` say which it is). If
     a financing business is a material part of the company (a captive finance arm), tell Josemi and keep
     analysing: the company is in scope, but its leverage and EV figures include that arm's debt until phase
     3. State it in the paragraph that discusses leverage and EV with `[juicio:
     limite.financiera_cautiva=material; fuentes: <accession of the filing>]` and in «Lo que no sé». If the
     segment note shows none, `no_material`; if you cannot tell, `no_lo_se`.
7. **Assemble and render.** Copy `templates/note.md` to the note and fill every `<<...>>` except the ones
   that start «tras el interrogatorio»: those wait for step 9. Then `valor render-note "<note>" "<run
   file>"`; if it answers `render_failed`, fix every `issues[].code` it lists (`issues[].line` and
   `issues[].text` say where).
8. **Check the note.** `valor check-note "<note>" "<run file>"`. Until `ok` is true, read each
   `findings[]` (`rule`, `code`, `line`, `token`) and fix the note (a judgement marker the engine cannot
   read is `judgement_malformed`; one it reads and rejects has its own `judgement_*` code); then render and
   check again.
9. **Interrogation.** Follow `references/interrogation.md` exactly: the audit copy, three blind auditors on
   three models, the mandatory questions, your answers, a fresh judge for each answer, the record and
   `valor interrogation "<note>" "<run file>"`. If it answers `interrogation_invalid`, fix the record or the
   note for every `problems[].code` (`problems[].where` says which entry): `record_shape` is a field of the
   wrong type, `audited_note_missing` and `section_10_missing` are files or sections that must exist before
   the record is checked, `override_not_removed` and `basis_reading_not_removed` need the removal, `valor
   fetch <TICKER>` and then a new `valor report-tables <TICKER> --run "<run file>"`: over the same run file
   it keeps the `--peers`, `--fcf-window` and `--lynch` of step 5 and says which in `kept_from_run`
   (check them; give one again only to change it). Then fill the holes
   «tras el interrogatorio» (the marker `{{valor-table:interrogation}}` alone on its line in section 11, the
   theses in the summary, the verdict of each override in the Ficha, the withdrawals in section 10) and run
   render-note and check-note again: the note is final only when check-note passes on the note as it stands
   after the interrogation.
10. **PDF.** `valor render-pdf "<note>" "<run file>"` (it refuses `note_not_checked`,
    `note_changed_since_check`, `run_changed_since_check`: run check-note again), then `valor check-pdf
    "<pdf>" "<run file>"` and fix the note or the layout for every `findings[].code`; then the visual review
    of `references/visual-review.md`. Last, `valor check-delivery "<note>" "<run file>"`: the analysis is
    delivered only when it answers `ok` true; otherwise it answers `not_deliverable` and every gap is a
    `findings[].code`. Every table of the run stays in the note (`table_missing` otherwise): a table the
    visual review finds badly printed is an open defect to tell Josemi, never a table to drop, and the
    analysis is then not delivered. Read its `notes` on success: they are limits to tell Josemi (for example a
    restatement whose document the engine could not identify). An `interrogation_not_held` names in
    `findings[].cause` the rule of the record the note now breaks: run `valor interrogation` again and fix
    each `problems[].code` it answers. Then copy to the vault, together in one folder, exactly what
    `check-delivery` read (with `<stem>` the name of the note without `.md`): `<stem>.md`, `<stem>.json`,
    `<stem>.check.json`, `<stem>.audited.md`, `<stem>.interrogation.json`, the folder `evidence/`,
    `<stem>.pdf`, `<stem>.pdfcheck.json` and `<stem>.review.json`; with one missing, check-delivery does
    not pass there. Tell Josemi what is in «Lo que no sé».

## When Josemi asks only for part of it

- "Interroga esta nota": steps 9 and 10 on an existing note and run.
- "Revisa el PDF": the visual review and `check-delivery`.
- Never skip a step of the full workflow to save time, and never shorten the report: only the
  summary is bound to two pages.
