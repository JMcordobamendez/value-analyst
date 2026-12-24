# 0019 — A passage that supports the prose without being the prose

Date: 2026-12-24. Question: a figure of a source could only reach the note inside a literal quotation, so
rows of statements were pasted as prose. How can the prose say the figure and the check still hold? Design:
`docs/superpowers/specs/2026-12-24-readable-figures-design.md`, part A. It amends 0007, 0014 and 0018.

## Decision

- **A marker, `[dato: <document>, <place>; «<passage>»; <printed>; <scale>]`** (two parts for a sentence
  without a figure). The page prints it as a citation and the passage in the technical annex. `passages.py`
  holds its grammar, its checks and what it prints; `check-note` and the printer read it through the same
  functions, so what the page prints of a number is counted.
- **The passage never reaches Markdown.** The printer and the count cut it out as they cut a comment, and the
  annex is written from the passage escaped, so no character of it can change what the page shows.
- **What a marker proves**: the passage is in the place, it prints the number whole, and the figure written is
  that number times the scale, in the currency, the scale and the unit the source says of it. Not the row, the
  column, the year or which of two tables a heading is of: the auditor checks those (skill, `writing.md`).

## The unit is evidenced, never assumed

The first version listed the units it knew and let the rest through: «SEK 290.0 million» passed for euros.
The rule is now the other way round, in one module, `sourceunits.py`, with one table of currencies, scales and
units that the note side (`passages.py`) shares. What the note writes must be said by the source, in this order:

1. attached to the printed number (only blanks between: «€290.0 million», «60 MW»), or else in the passage;
2. in a heading of the cited place, 6,000 characters away at most: a currency or a scale that belongs to no
   number and has the shape of a heading (after «in»/«en» or a bracket, a currency with its scale, or the same
   words over several columns). It may stand after the row: Diageo's text layer puts it there;
3. on the page the marker names after its scale (`millones, p. 3`), read the same way.

The first of them that says something decides. Nothing said, or two different things: refused, with a message
that says what to write. A ratio or a physical unit has only the first step, and in the passage only if no
other number there has that unit. An amount under a heading in millions is not «unidades» unless the source says
so (per share, «euros» beside it, a sentence that writes it in full). «Except per share» takes its heading out
for the money of the table. Cents and pence are currencies of their own. A count takes no scale from a heading
that names a currency.

**Comma, point and blank** are read as most of the document writes them; the cited place breaks a tie. A number
that still reads two ways is refused (a ratio excepted: 1.875 % is never 1875 %). In a document that parts its
thousands with a blank, `91 354` is one number and its halves are none; in any other, a blank parts two columns.

**Rounding** moves a figure by 1 % at most, on top of half its last digit: «1 mil M EUR» is not 500.0 million.

## Where the design left room, the stricter choice

- A passage without a figure needs five words with a letter, like a quotation; the passage of a figure, two.
  No ellipsis in either.
- A tier D source (reviews, forums) backs no `[dato]`.
- The sign and the unit are read from the source around the passage, not only inside it: brackets or a glued
  minus are negative, past any currency; a lone dash, an unclosed bracket or a bound (`<`, `>`, `~`) is
  refused; «(358 million euros in 2023)» is a remark, not a negative. Percentage points are no scale of the
  list. Money is not written as a count of things.
- Occurrences of the passage that disagree on sign or unit are refused.
- A fraction, a range, a product or a proportion is no number, nor is a part of it. A bare four-digit
  year is never the figure.
- The figure is a closed grammar, right before the marker on its line, with nothing before it that changes
  how it reads (another number, a sign or a symbol, a currency, a number word, «menos»), and no unit
  after the marker.
- A marker stands in prose: not in a heading, a table, a link, code or an open quotation.
- A label is left out only when the next marker of the same paragraph names the same document and place; a
  citation or a judgement between them keeps both.
- **Judgements in a row**: only the answers («Respuesta: …») with the same printed text, with nothing but
  blanks and one line end between them, print once with their count («(nueve puntos)»). Answers in separate
  paragraphs, and every other judgement, are printed one by one. This amends «a judgement is always
  printed»: the count keeps it whole.
- **A quoted row** (`printlook.ROW_NUMBERS` numbers or more) is a warning, `quotation_is_a_row`, in the
  `warnings` of the check, so that notes already written stay valid.
- A refused quotation says on which pages it is, or else the beginning of it the place holds and what follows.
- The rules that ask for a quotation (Fisher's answers, `restatement_not_cited`) still count only `[cita]`.

## What it does not cover

A passage proves no more than the words it holds. Limits taken on purpose, because the writer is a careful
session and not an attacker:

- **The words around the marker** that change the figure are those of the shared table, any currency code of
  three capitals in ISO 4217, abbreviations without a vowel, and the words of a sign. Another word that would
  change it («290,0 [dato…] talentos») is not seen.
- **A unit the table does not list** beside the number reads as a plain word, so the heading decides. If it is
  a currency code or a sign of currency it is listed; a new unit goes into the table.
- **Two tables on one page** in different scales that say so with no currency beside: refused if both are near;
  if only one of them says its scale, that one is taken for the other too.
- «(1,234 million euros)» right after a figure is read as a negative; a range in words («from 5% to 7%») gives
  either end; the number of a note («Income tax (25)») is a number the source prints.
- An amount or a count of the source that no unit follows and no heading covers needs the page that says it.
