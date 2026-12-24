# Passages behind the prose, and dates that agree — design

Date: 2026-12-24. Source: a full reading of the delivered note of MERLIN Properties. No figure was wrong; the
page was hard to read, and three labels misled. Two branches that share no source file:

- **A, `feat/note-passages`**: `citations.py`, `notecheck.py`, `printrefs.py`, `printlook.py`, `printview.py`,
  `pdfreport.py`, `pdfcheck.py`, the skill's texts, decision 0019.
- **B, `feat/market-dates`**: `report.py`, `keyfigures.py`, `reasons.py`, `metrics/`, `sharecount.py`,
  `pdf/merge.py`.

## A. A passage that supports the prose without being the prose

### Problem

`check-note` accepts a number in the prose only as an engine reference, inside a literal quotation of five
words or more, or as an external figure. So a note writes: «Net income 289,972 126,592 82,697 37,977 162 1,563
538,963 Other operating income» [cita: …, p. 40], «en miles». The reader gets a raw row, in English, and has to
count columns. A quotation is also padded with its neighbours to reach five words.

### The marker

One new marker, on one line, right after what it supports:

    [dato: <document>, <place>; «<passage>»; <printed>; <scale>]
    [dato: <document>, <place>; «<passage>»]

**With a figure** (four parts). The figure is the numeric token right before the marker, with its unit:

    Las oficinas ingresaron 290,0 M EUR [dato: 2070…, p. 40; «Net income 289,972 126,592»; 289,972; miles]

`check-note` verifies, in this order, each with its own finding code:
1. `<document>` is a source of the run and the passage occurs in `<place>` (the same `verify` as a citation).
2. The passage has at least one word of three letters or more that is no currency, unit or scale, and holds
   `<printed>` as a whole number: never a piece of a longer one.
3. `<scale>` is one of a closed list: `unidades`, `miles`, `millones`, `miles de millones`, `%`, `veces`,
   `puntos básicos`.
4. The figure written equals `<printed>` times its scale within the rounding of the digits written, and never
   with more digits than the source gives. The sign is part of it: a figure printed in brackets or with a
   minus is negative. If the prose names an outflow, it writes the sign, or no figure.
5. The unit written fits the scale: `%` only with `%`; `x` only with `veces`; an amount in M EUR (or
   another currency) only with a scale of amounts; a scale of `unidades` admits a bare count or a physical
   unit that is written in the passage (MW, m², sqm written as m²).
6. How `<printed>` is read (which of the comma and the point is the thousands mark) is never guessed: a
   number that can be read two ways («289,972», «1.234») is accepted only when the figure written matches
   exactly ONE of its readings, times the scale; when both would match, or none, it is refused. No sum,
   difference, ratio or change is possible: a figure that is not printed is not written.

**Without a figure** (two parts): the passage supports the sentence it closes, told in Spanish in the
analyst's words. The sentence keeps every rule: its numbers need a source of their own.

Both are for facts. A quotation «…» [cita: …] stays for what matters word by word: a promise, a guidance, a
clause of a law, what an auditor says. The existing syntax does not change and old notes stay valid.

A marker that is malformed, or a `[dato` nothing recognises, is a finding, like `citation_malformed`. Its digits are
never free. The count of verified passages goes to `check.json` beside the citations.

### What the page prints

- The marker prints as a citation does: `[Cuentas 2025, p. 40]`, linked. When the next `[dato]` of the same
  paragraph has the same document and place, only the last prints its label: three figures of one row carry one.
- The passages print in the technical annex, under «Pasajes de donde salen los datos del texto», in the order of
  the note, each with its source and page; for a figure, also the figure written, so that a reader can match
  them. It is a flowing list. The same passage of the same page prints once.
- One reading of the tags stays the rule (decision 0018): the printer and the count of `check-note` go through
  the same function, so `check-pdf` finds every number of the page among those of the note, and a number printed
  that is not counted is still a finding. `check-pdf` must not get weaker in any other way.

### Who checks what the machine cannot

The machine proves that the passage exists and that the number is in it; not that the column, the year or the
row is the one the sentence says. The skill says so in `writing.md` and in `interrogation.md`: for each
`[dato]` with a figure the auditor checks row, column, year and unit on the page, and for each one without, that the
sentence says no more than the passage. The audit copy and the judge's copy show the marker whole.

### Also in this branch

- **Refused quotation**: `citation_not_found` (whatever its code is) says on which other pages of the document
  the passage does occur, if any, and otherwise the longest beginning of it that is found in the place and the
  text that follows there (at most 80 characters). It stays a refusal.
- **Judgements in a row**: consecutive judgements with the same printed text (nine «Respuesta: no lo sé») print
  once, with their count in words («Respuesta: no lo sé (nueve puntos)»). It amends the rule «a judgement is
  always printed»: the count keeps it whole.
- **The skill**: `writing.md` teaches the marker with the example above, first the sentence in Spanish and then
  the passage; a raw row of a statement inside «…» is now a fault, and `check-note` says so as a WARNING, not
  a failure, for a quotation with five numbers or more (`printlook.ROW_NUMBERS`), so that old notes stay valid.
  The templates and `interrogation.md` follow. Plugin version 0.4.0.
- `docs/decisions/0019-passages.md`, and its line in `docs/decisions/README.md`.

## B. Figures of the same date, and tables without noise

1. **Label of the share count.** The count may come from an interim report; the engine always says «informe
   anual» (`report.py`, line «Acciones»; `official_share_count` in `reasons.py`; the `official_count_` gap). It
   says instead what it knows: «Acciones: recuento a 2026-06-30, leído en el informe publicado por la empresa (PDF, p. 36, …)».
   No schema change; the stored value `annual_report_pdf` stays.
2. **Price over net asset value.** Today: market value with today's count over the total NAV of the balance.
   After an increase of capital between the two dates it mixes them: 0,81x where price 11,30 over NAV per share
   15,36 gives 0,74x. When `nav_per_share` is recorded for the year, with the same basis, holders and appraiser
   as `nav` or without a `nav`, the figure is price / `nav_per_share`. A note under the row says the date of the NAV
   and, when the total would give another figure at the two decimals shown, that figure and why it differs.
   Without `nav_per_share` it stays as it is, and says so when the count is dated after the balance. If the
   engine knows of a split or bonus issue between the two dates that it does not adjust, the per-share figure
   is not used. The id stays `price_nav`.
3. **EV of two dates.** When the recorded count is dated after the balance sheet, the rows built on the EV (the
   market table and «Rentabilidad operativa sobre VE» of the first page) say it once: «acciones a <date> con
   deuda a <date>: si entre medias entró dinero por acciones nuevas, el VE lo exagera». No correction is computed.
4. **Rows without a figure in any year** leave the metric tables, as they already do in the accounts tables, and
   are named with their reason in the line «Sin dato en ningún año» below. A row refused by rule keeps its own
   line. A table left without rows prints its title and those lines, never an empty header.
5. **Yearly changes of EBIT and of earnings per share in a property company** are refused by rule, like the
   EBIT margin already is: both carry the revaluations (it printed «4.116,2 %»). So are the growth rates of
   earnings per share. The Graham criteria do not change. ROE stays.
6. **Leases counted as zero.** When no lease line is tagged, the note of the row says «la empresa no etiqueta sus
   arrendamientos: se cuentan como 0, y puede tenerlos» instead of naming the two lines «tratada como 0».
7. **Spanish.** `no figure with a value in the PDF` and every other English reason that reaches the page.

## Not here

The history of the recorded measures (2024-2025 only: the empty columns), the judges' reasons in English, the
two-year perimeter questions, `gaps` and `report-tables` output, half-empty pages before a whole table.

## Proof

Each rule with a test that fails without it. Delivered notes are not touched. At the end: the full suite, and the
Merlin note reprinted from a COPY of its run with a handful of its worst paragraphs rewritten by the controller.
