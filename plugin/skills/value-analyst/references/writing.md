# Writing the note

The note is in Spanish, has no length limit and must not be kept short: only the summary is bound to
two pages. Depth, sources and the reasoning behind each judgement come before brevity; what is cut is
padding and repetition, never evidence, counter-arguments or gaps.

## Figures

- An engine figure is a reference: `{{valor:line.revenue:2023}}`, `{{valor:metric.roic:2023}}`,
  `{{valor:avg.roce.last5}}`, `{{valor:market.per}}`, `{{valor:graham.passed}}`. The ids are in the
  references of the run file; `valor render-note` writes the figure, its unit and its mark. Never
  type a sign before it: the engine writes the sign (`anchor_signed`).
- A figure without a value is said in words («el ROIC de 2016 no se puede calcular: falta el balance
  de 2015»), never as a reference (`reference_without_value`). The summary says plainly when its key
  figures are «—» (the interest cover, a ten-year CAGR without ten years).
- A sentence that carries an engine figure and is the anchor of an interrogation question is copied
  with the `<!--valor:...-->` and `<!--/valor-->` comments that `render-note` leaves around each figure, exactly as it
  stands in the rendered note: an anchor typed without them is not found (`anchor_not_in_note`). Copy
  it from the rendered note, never from memory.
- A trend without a number («los márgenes mejoran») points to a row of an engine table or carries a
  judgement marker. A trend is the easiest place for the wrong year: check it against the table.
- Tables are the engine's: `{{valor-table:<name>}}`, alone on its line. A table the engine cut into
  parts is named by its base (`accounts_bs`). Never a table typed by hand, not even without figures.

## Quotations

`«texto literal» [cita: <id>, <lugar>]`, five words at least, copied from the stored text, never
paraphrased inside the guillemets. An ellipsis joins pieces of one passage (three words each at
least). A quotation cut so that it says something the passage does not is the worst error a note can
have: quote the whole clause, negations included.

## What `check-note` cannot see, and you check before the interrogation

1. A bare four-digit number passes as a year («2000 empleados» would pass): write numbers that are not
   years as references or in words.
2. A page number is not bounded by the length of the document: check every `p. N` you wrote.
3. A name with one or two digits after a letter (`ROCE45`, `top-10`) is not read as a number: avoid
   them.
4. The fixed numbers of the template («de 7 criterios», «5 fuentes», «15 puntos de Fisher», «10 años»
   in a heading) are free only in those phrases: do not reuse them for counts of your own.
5. A URL is never bare: write `[texto](URL)` (its digits are not checked, and a long one runs off the
   page). `valor check-delivery` refuses bare URLs.
6. Write characters, not HTML entities (`&` not `&amp;`).
7. An ordered list is numbered `1.`, `2.`, `3.`, as the PDF prints it.
8. When the run has `latest_note` (no interim report after the last annual one), the section «Último
   periodo» says it in one line.

## The summary (section «Resumen», at most two pages)

Company, ticker and date; the key-figures table; the Lynch category; Graham criteria passed out of
seven; the moat conclusion and its confidence; one line per auditor's contrary thesis; the latest
period in two or three lines; the three most important items of «Lo que no sé»; and the line «Sin
precio objetivo ni veredicto: la decisión es tuya». If it does not fit in two pages, shorten the
summary, never the font.
