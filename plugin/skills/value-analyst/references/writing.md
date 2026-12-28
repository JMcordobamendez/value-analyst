# Writing the note

The note is in Spanish, has no length limit and must not be kept short: only the summary is bound to
two pages. Depth, sources and the reasoning behind each judgement come before brevity; what is cut is
padding and repetition, never evidence, counter-arguments or gaps.

## How a section reads

The reader is one person who decides with their own money and wants to understand the business, not to
audit your work. These rules are for the prose; no check enforces them.

- A paragraph opens with what it concludes, then gives the evidence, then says what it means for an owner.
  One idea in each paragraph.
- A figure never stands alone: beside it goes what to compare it with (its own past, a competitor, what
  the claim needs) and what it means.
- A technical term is explained in half a sentence the first time («el ROIC, lo que el negocio gana con el
  capital invertido en él»), and never again.
- Each piece of evidence is told once, in full, in the section where it weighs most; any other section
  points to it in half a sentence («por la pérdida de clientes que cuenta la sección de fosos»).
- An `ausente` or a `no_lo_se` is one sentence: what was looked for, where, and what would settle it.
- The note talks about the company, not about the engine or how the note was made (it points to a table row
  only to back a claim), unless a limit of a figure changes its reading: then half a sentence beside the
  figure.
- Before step 8, read the note from beginning to end as that reader. Delete each sentence that leaves them
  knowing the same about the company, and never a counter-argument, a gap or a citation.

## Figures

- An engine figure is a reference: `{{valor:line.revenue:2023}}`, `{{valor:metric.roic:2023}}`,
  `{{valor:avg.roce.last5}}`, `{{valor:market.per}}`, `{{valor:graham.passed}}`. The ids are in the
  references of the run file; `valor render-note` writes the figure, its unit and its mark. Never
  type a sign before it: the engine writes the sign (`valor check-note` answers `anchor_signed`).
- A figure written in words is a figure: «el cuarenta y cuatro por ciento», «cincuenta mil millones de
  dólares», «veinte veces» are typed figures, as forbidden as their digits. `valor check-note` refuses a
  number word followed by a unit or a scale (`number_in_words`: «por ciento», «puntos porcentuales»,
  «dólares», «euros», «veces», «mil millones», «un millón»), outside quotations, tables and the sentence of
  an external marker. It is written as a reference, as a quotation with its citation, or as an external
  figure, or it is left out. Counting words stay free («tres auditores», «dos clases de acciones»), and the
  list is closed: a magnitude in other words («la mitad de sus ventas») is as forbidden.
- A figure without a value is said in words («el ROIC de 2016 no se puede calcular: falta el balance
  de 2015»), never as a reference (`valor render-note` answers `reference_without_value`). The summary says plainly when its key
  figures are «—» (the interest cover, a ten-year CAGR without ten years).
- A sentence that carries an engine figure and is the anchor of an interrogation question is copied
  with the `<!--valor:...-->` and `<!--/valor-->` comments that `render-note` leaves around each figure, exactly as it
  stands in the rendered note: an anchor typed without them is not found (`valor interrogation` answers `anchor_not_in_note`). Copy
  it from the rendered note, never from memory.
- A trend without a number («los márgenes mejoran») points to a row of an engine table or carries a
  judgement marker. A trend is the easiest place for the wrong year: check it against the table.
  No checker enforces this: «los márgenes mejoran cada año» passes `check-note` and `check-delivery`.
  The interrogation enforces it (the auditors ask, the judge rules), so a green check does not mean
  the trend is backed.
- Tables are the engine's: `{{valor-table:<name>}}`, alone on its line. A table the engine cut into
  parts is named by its base (`accounts_bs`). Never a table typed by hand, not even without figures.

- An outflow prints with its minus sign, so the prose names the line as an outflow and never writes it as
  the thing itself: never «recompras de {{valor:line.buybacks:2025}}» (it prints «recompras de -99,0 M EUR»),
  but «salida de caja por recompras: {{valor:line.buybacks:2025}}».
- The subsection «Último periodo» of section 4 carries the company's own current guidance, when it has
  published one, quoted verbatim in «...» with its citation, never recomputed, added or divided, and with no
  multiple on it.

## No recommendation, no price target

The note never recommends buying, selling or holding and never gives a target price, in the summary or
anywhere else. `valor check-delivery` refuses a closed list of phrases (finding verdict_in_note: «recomiendo
comprar», «precio objetivo», «buy rating», «price target», «está infravalorada», «oportunidad de compra», a
margin of safety offered («cotiza con un margen de seguridad», «hay margen de seguridad»)...; not in quotations and not in the line
«Sin precio objetivo ni veredicto»). The list is not a license: a verdict in other words is as
forbidden as one in these.

A total for the company or a value of the share is a verdict too, also in words and also out of the sum of
the parts, and the engine does not catch them all. Never write «la empresa valdría 1.800 millones», nor work
the value of a share out: «repartido entre las acciones salen unos doce euros». Write what the price pays:
«Por el resto del grupo se pagan {{valor:parts.paid_rest}}; sobre su resultado de explotación son
{{valor:parts.times}}».

With `no_lo_se` the `; fuentes:` of a marker may be left empty (`[juicio: foso=no_lo_se]`), except in a `voz.*` marker, which always needs its sample and its two sites.

## Quotations

`«texto literal» [cita: <id>, <lugar>]`, five words at least, copied from the stored text, never
paraphrased inside the guillemets. An ellipsis joins pieces of one passage (three words each at
least). A quotation cut so that it says something the passage does not is the worst error a note can
have: quote the whole clause, negations included. The one quotation that needs no five words is a whole row
of a table, its label and figure as the page prints them, cited with `p. N`: it opens its line, after the
figures of the row above, so a part of a label, the figure of another row or the first row under a heading
in words is refused as too short. Nor is one that ends in a piece of a figure or in the number of a note,
or whose line opens with a small letter. If the line above is no row or heading of the table, or the line
below opens with a small letter or as a footnote (`*`, `¹`), is all in brackets, or opens with a bracket, a
dash, a bullet or a quotation mark and is no row, the row is accepted only when the quotation takes that
line in too, and the refusal shows the line. A figure such as `4.1` with other figures after it is taken as
a figure only if years head its columns, no fewer than its cells, and the page speaks of no note; and two
cells that read as one figure («5», «950») are refused.

**A short quotation of a row is taken only where nothing is in doubt.** It is refused too when the row has
fewer figures than most rows of its table, or than the years in the heading (a cell is empty); when the page
has a column or a mention of notes and the figure quoted is a whole number of one to three digits with other
cells after it («101», and also «396 377»); when the line below holds a word of exclusion (se excluye,
excluding, sin incluir, no incluye, net of, except, salvo…) or is the footnote of a mark the row carries; and
when the line above ends in a figure and is a sentence or has no label. The refusal says which: quote a
longer passage, or look at the page.

What that check does not see, so read the lines around before quoting a row: a sentence below that opens with
a capital or a number and uses no such word, or a sentence above that is short and uses none («… por un total
de 1.200»). And it may refuse a good row: the first under a heading or a unit, one of a table of one column
under «€m 2025», one followed by «(1) Restated.» with its mark, «of which…», «n.a.» or «(Increase)/decrease…
5», one whose figure has two digits, one below a line of a single small figure, on one line «4 700 950», and,
on a page with a column of notes, any figure of one to three digits. Then quote the whole line, or the
sentence.

**Look at the page before quoting a row that has fewer cells than the heading has years.** The text of a
PDF keeps no gap for an empty cell: the figure of the year before then stands first. The check refuses the
short quotations of the rows it can count as short: a table with no heading of years whose rows are all
short passes it, and so does a longer quotation, of five words or more, which it does not check for this.

The definition of `printed-measure` is no row of a table either. Beside the figures of another column of the
page it is read as a sentence only if it ends with its full stop and has eight words or more, a colon or a
verb that says what is counted: a sentence with no full stop, or a shorter one with neither («Deuda bruta
menos la caja.»), is refused. A definition of two lines with a table at its right is not found on the page
(`printed_measure_quote_not_on_page`): the lines of both read as one. And a label with a colon, or with an abbreviation
in its middle («excl. IFRS16»), may pass, so quote the sentence that defines the measure.

The stored text of a PDF separates its pages with form
feeds, which do not show: `awk 'BEGIN{RS="\f"} /words of one line/{print NR}' "<text>"` gives the page of a
passage, and a quotation cited on another page is refused with the page that holds it.

The quotation a record was made with (`printed-measure` and the like) may be repeated in the note as it is,
with its document and page, though it has fewer words than five.

A quotation is for what matters word by word. A raw row of a statement inside «…» is a fault: the reader
gets a line of numbers in another language where the note owed them a sentence. `valor check-note` says
so as a warning (`quotation_is_a_row`, five numbers or more in one quotation). A fact of a source that is
not a quotation goes in the prose, in your words, with a passage behind it.

The literal words of another language are kept when the exact words are what is being judged (a promise,
a definition, what management denies or concedes). Otherwise say it in Spanish with a `[dato]` passage,
which supports a Fisher point answered, and cites a report that restated figures, as a `[cita]` does.
`valor check-note` warns of each quotation that is not in Spanish (`quotation_not_in_spanish`); more than 12
in a note is an error, `too_many_foreign_quotations`.

## Passages behind the prose

First the sentence, in Spanish; then, right after what it supports and on one line, the passage:

`Las oficinas ingresaron 290,0 M EUR [dato: <id>, p. 40; «Net income 289,972 126,592»; 289,972; miles]`

The page prints `[Cuentas 2025, p. 40]` there and the passage in the technical annex, under «Pasajes de
donde salen los datos del texto». Two forms:

- With a figure (four parts): the passage, the number as the source writes it, and its scale: «unidades»,
  «miles», «millones», «miles de millones», «%», «veces» or «puntos básicos». The figure is the one right
  before the marker, with its unit (`290,0 M EUR`, `-3,5 %`, `9,8x`, `25 pb`, `60 MW`, `289.972`), and it
  is the printed number times the scale, rounded by 1 % at most (1.234 thousand is `1,23 M EUR`, not `1,2`),
  never with more digits than the source. A number printed in
  brackets or with a minus is negative and the figure says `-`: if the sentence names an outflow, it writes
  the sign or no figure. No sum, difference, ratio or change: only what the source prints. One marker for
  each figure.
- Without a figure (two parts: `[dato: <id>, <lugar>; «<pasaje>»]`, five words at least): the passage
  supports the sentence it closes. The sentence keeps every rule: its numbers need a source of their own.

**The source has to say the currency, the scale and the unit you write**, and `check-note` looks for them in
this order: beside the number; in a heading inside the passage («in millions of euros», «$ million» over the
columns); on the page you name after the scale; in a heading of the cited place. The first that says something
decides, and two different things there prove neither. A sentence of prose is no heading. When it refuses, give
better evidence, never another scale because the message names it: look at the page first. So:

- The notes of a report often print bare tables, or tables in two scales. Name the page of the statement that
  gives the scale of your row: `[dato: <id>, p. 5; «Net sales in company-managed stores 24,025»; 24,025;
  millones, p. 3]` (in one line). The annex prints it («en millones, según p. 3»), so name one of the same
  accounts. It decides when the place has no heading or two that disagree. Against one clear heading of the
  place that says another thing it is refused: begin the passage at the heading of the row's own table.
- An amount per share is not in the scale of its table: begin the passage at the words that say «per share» or
  «por acción» and write it in «unidades». If the page has another heading for it, begin there: «cents cents
  cents Basic earnings per share 105.9», and write the unit it says, `105,9 centavos`, never the converted
  one. The same with pence: «40,5 peniques», not «GBP».
- The number of shares takes the scale its heading gives the shares («except number of shares, in thousands»).
  If the source also writes «shares» after the number, begin the passage at that heading or name its page.
  Another count under a bare «in millions» is quoted as it is printed, with `[cita]`.
- A price in a table of totals («379.093 2 9,64 3.656») takes no scale from the heading: if no words beside it
  say its unit, quote the row with `[cita]`.
- «%», «veces» and «puntos básicos» need their sign beside the number, or in the passage where no other number
  has it. «unidades» is for an amount written in full, per share or a count; say what is counted right after
  the number (`1.204 viviendas`). A surface or a power takes the scale too: `152 mil m²`, «miles».
- Copy the number with its blanks if the source parts the thousands with them: `91 354`. A fraction, a range
  or a product («4 1/2», «5 - 7 %») is no number for a marker.

Both are for facts. A passage is one piece of the source (no ellipsis, no «, », [ or ]), with one
word of three letters or more, no currency, unit or scale, when it has a figure, so that the row names itself
(«Goodwill 196» is enough; «196 M EUR» is not). A marker goes in the prose:
never in a heading, a table, a link, code or a quotation, and nothing that changes the figure comes after
it (the unit goes before). A review or a forum (tier D) is opinion and backs no `[dato]`. Three figures
of one page in a paragraph print one label.

`check-note` answers with what to mend: `passage_malformed`, `passage_misplaced`,
`passage_unknown_document`, `passage_opinion`, `passage_characters`, `passage_ellipsis`,
`passage_too_short`, `passage_number_missing`, `passage_scale`, `passage_no_figure`, `passage_unit_after`,
`passage_year`, `passage_unit`, `passage_source_unit`, `passage_currency`, `passage_sign`, `passage_value`,
`passage_precision`, and the codes of a quotation that is not found (`citation_quote_not_found`,
`citation_quote_elsewhere`), which say on which page the passage is or how far it was found.

What `check-note` cannot see in a `[dato]`, and you look at on the page before the auditor does: for a figure,
that the row, the column and the year are the ones the sentence says; that the heading or the named page the
scale came from is of that table and of the same accounts; and that the number is the figure of the row, not
the number of its note («Income tax (25)»), a day of a date or one end of a range («from 5% to 7%»), which all
pass. Without a figure, that the sentence says no more than the passage.

## What `check-note` cannot see, and you check before the interrogation

1. A bare four-digit number passes as a year («hay 2000 en total» would pass; «2000 empleados» is
   refused only because of the unit that follows): write a number that is not a year as a reference,
   as a quotation with its citation, or with `[externa, no verificada: <URL>]`; otherwise leave it out.
2. A page number is not bounded by the length of the document: check every `p. N` you wrote.
3. A name with digits is refused as a number (`ROCE45`, `top-10`): only the closed names of the engine
   (`Q4`, `H1`, `FY23`, `10-K`) and labels such as «Item 1A» are free. Name the rest without its digits
   (the ROCE, with its reference).
4. The fixed numbers of the template («de 7 criterios», «5 fuentes», «15 puntos de Fisher», «10 años»
   in a heading) are free only in those phrases: do not reuse them for counts of your own.
5. A URL is never bare: write `[texto](URL)` (its digits are not checked, and a long one runs off the
   page). `valor check-delivery` refuses bare URLs (`bare_url`).
6. Write characters, not HTML entities (`&` not `&amp;`).
7. An ordered list is numbered `1.`, `2.`, `3.`, as the PDF prints it (`1)` and `2)` pass `check-note`
   and the PDF would number them differently).
8. When `valor report-tables` gave `latest_note` and no later interim report was found (step 2 of the
   workflow), the section «Último periodo» says it in one line.

## The summary (section «Resumen», at most two pages)

In this order: two or three sentences on what the company is and how it earns money, with no figure typed by
hand; the key-figures table (8 rows), which carries the short price line; the Lynch category, the Graham
criteria passed out of seven and the moat conclusion with its confidence, in one line; what the business
depends on, in one or two sentences; the paragraph «Dos lecturas»; the latest period in two or three lines;
the three most important items of «Lo que no sé»; and the line «Sin precio objetivo ni veredicto: la decisión
es tuya». The engine's unknowns are not in the summary: they are in the annex. If it does not fit in two
pages, shorten the summary, never the font.

In a property company the table has up to thirteen rows, with its notes and bullets under it, and the price line
only with a quote. Cut prose, never rows: one sentence on the business, one for each reading, one line for the
latest period and for each unknown, and nothing that a bullet under the table already says.

«Dos lecturas» is a reading, not a verdict. It opens with the favourable reading in one or two
sentences, written before the audit copies are made, so that the auditors question it like the rest.
After the interrogation it gains one sentence for each auditor: its contrary thesis in your words and the
fact that would settle it. `valor check-delivery` reads it with the same list of verdict phrases as
the rest of the note.

Three rules for the prose of the summary:

- Never cite a fallback figure without the qualifier of its label. When a row of the key-figures table
  shows a named fallback («FCF normalizado con todo el capex», «FCF simple», «sobre intereses pagados»)
  in the place of the one asked for, the prose names that measure and carries its qualifier; it never writes
  the figure as if it were the usual one.
- A company with own cash for its latest fiscal year: the summary argues from own cash and never from the whole-cash rows. The figures
  are named «solo caja propia»; a row with no own-cash basis (the ROIC) is named «toda la caja».
- Say plainly which key figures are «—», and why in a phrase («el FCF normalizado no se puede calcular:
  la empresa no etiqueta el principal de arrendamientos»). A reader who finds a dash in the table must
  find its reason in the text.
