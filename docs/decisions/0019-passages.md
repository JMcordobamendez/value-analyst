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
  that number times the scale. Not the row, the column, the year or a scale stated in a heading: the auditor
  checks those (skill, `writing.md`).

## Where the design left room, the stricter choice

- A passage without a figure needs five words with a letter, like a quotation; the passage of a figure, two.
  No ellipsis in either.
- A tier D source (reviews, forums) backs no `[dato]`.
- Of a number that reads two ways, the decimal reading needs the cited place to show that mark as decimal,
  and the thousands reading is dropped where the place shows that mark as decimal. So a figure a thousand
  times off does not match the other reading.
- The sign and the unit are read from the source around the passage, not only inside it: brackets or a glued
  minus are negative; a lone dash, an unclosed bracket or a bound (`<`, `>`, `~`) is refused. A unit or a
  scale printed beside the number must be the one declared; `%`, `veces` and `puntos básicos` with no unit
  beside it need the passage to say so somewhere. Percentage points are no scale of the list. Money is not
  written as a count of things, and a currency must agree.
- Occurrences of the passage that disagree on sign or unit are refused.
- A number that parts its thousands with a space is not read by halves. A bare four-digit year is never the
  figure.
- The figure is a closed grammar, right before the marker on its line, with nothing before it that changes
  how it reads (another number, a sign, a currency, a number word, «menos») and no unit after the marker.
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

A passage proves no more than the words it holds. A scale stated once in the heading of a table is taken on
trust from `<scale>`: a wrong one is wrong by a thousand, and only the audit of the page catches it.
