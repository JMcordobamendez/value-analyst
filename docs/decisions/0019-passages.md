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

1. attached to the printed number (only blanks between: «€290.0 million», «60 MW»);
2. in a heading inside the passage;
3. in a heading of the page the marker names after its scale (`millones, p. 3`): the writer's word on which
   heading is of the row. It decides when the cited place has no heading, or headings that disagree, never
   over 1 and 2. Against one clear heading of the place that says something else, neither reading passes: the
   way out is a passage that holds the heading. A named page that says neither the scale nor the currency is
   refused;
4. in a heading of the cited place, 6,000 characters away at most, before or after the row: Diageo's text
   layer puts it after;
5. for the currency only: the one that the other numbers of the place have attached, if it is a single one and
   a table prints it («$ 298,085» in the first row).

The first of them that says something decides. **Weak or contrary evidence proves neither reading**: with
nothing said, or two different things, both the right figure and the wrong one are refused. The message says
«declare the scale it says» only of 1 and 2; of a heading it says what it found, where, and which better
evidence settles it (a named page, a longer passage). An honest writer can always give it.

**A heading has the shape of one**; the prose has none. It is a unit in brackets, a scale after «in»/«en», a
currency with its scale that begins a line of its own («Miles de euros», «€ million»), or the same words over
several columns. «Denominated in US dollars», «several million euros» and «twenty million euros» are prose.

**A row in units of its own does not take the scale of its table**:

- *Per share.* If the row, or the title above it, speaks of a share, the passage begins at those words; then
  the amount is in units, or in the scale said between them and the number. A number with no decimals may be a
  total («Profit used in earnings per share 1,540»): neither, unless the page is named. An amount followed by
  «per share», «por acción», «per RSU» or the like is in units, whatever the heading says.
- *Prices with no unit beside*, in a table of totals («379.093 2 9,64 3.656», where 9,64 is an average price in
  euros): the row names a price, or the number alone has one or two decimals among amounts in groups of
  thousands that have none. Not by the heading of the place, nor by a passage with the headings of several
  columns.
- *Shares.* Their scale is the one the heading gives them («except number of shares, which are reflected in
  thousands»); «except share data» with no scale leaves them in units. With «shares» right after the number
  («15,943,425 shares issued», «417,456 treasury shares») and a heading of the place that gives them another
  scale, neither passes, because reports print both; a heading in the passage or a named page decides. Any
  other count under a bare «in millions» is refused: it is quoted literally, or written where the source says
  its unit.
- *Ratios and counts with no unit beside* («Gross margin 57.8», «Employees 162,083»): not money by the heading
  of the place. The page has to be named.

A ratio or a physical unit has only the first step, and in the passage only if no other number there has that
unit. An amount is in «unidades» only if the source says so (a share, «euros» beside it, prose that writes it
in full, a heading with a currency and no scale). Cents and pence are currencies of their own. A count takes
no scale from a heading that names a currency.

The annex prints the scale declared and the page named («En el texto: 24.025 M EUR (en millones, según p. 3)»),
so that the reader sees where it came from.

**Comma, point and blank** are read as the cited place writes them, if three numbers of it or more show it and
none is against; otherwise as most of the document does. A place that shows fewer, all against the document,
leaves it in doubt. A number that still reads two ways is refused (a ratio excepted: 1.875 % is never 1875 %). In a document that parts its
thousands with a blank, `91 354` is one number and its halves are none; in any other, a blank parts two columns.

**Rounding** moves a figure by 1 % at most, on top of half its last digit: «1 mil M EUR» is not 500.0 million.

## Where the design left room, the stricter choice

- A passage without a figure needs five words with a letter, like a quotation; the passage of a figure,
  one of three letters or more that is no currency, unit or scale: «Goodwill 196» is an honest row. No
  ellipsis in either.
- A tier D source (reviews, forums) backs no `[dato]`.
- The sign and the unit are read from the source around the passage, not only inside it: brackets or a glued
  minus are negative, past any currency; a lone dash is the empty cell before the number in a document that
  writes its negatives in brackets and none with a minus, and in any other is refused, like an unclosed bracket or a bound (`<`, `>`, `~`) is
  refused; «(358 million euros in 2023)» is a remark, not a negative. Percentage points are no scale of the
  list. Money is not written as a count of things.
- A dash glued to the letter before it, with a blank after, ends a label («Changes in working capital-
  113,519»): no minus. One glued to both sides cannot be told, and is refused.
- `$` and `£` between two numbers are of the second («RSUs granted 88,768 $ 150.87»). Another sign is of the
  first, unless it is glued to the second.
- A marker that is refused is the only finding of its figure; the note does not pass with it. A figure with no
  marker, or that is not the one right before it, is still `uncited_number`.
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
- **Two tables in one place** in different scales: refused if both headings are near. If only one of them says
  its scale, that one is taken for the other too. The same with a named page: `check-note` does not know whether
  it is of the same accounts (the parent company's statements may be in thousands, the group's in millions).
- **The number of a note is taken for a figure, and with a currency and a scale of the heading.** «Income tax
  (25) (1,800)» lets the note say that the tax was -25 M EUR, and «Net sales (4) 39,864» that sales were -4 M
  EUR: the source prints that number, in that row, under that heading. So does **a date**: «At August 31» lets
  it say 31 M EUR. Nothing in the text tells them from a figure. `check-note` accepts them; only a reader who
  looks at the row sees it.
- **One end of a range in words passes as the figure**: «from 5% to 7%» gives 5 % and 7 %, «between 5 and 7
  million» gives 7 M EUR.
- **Ratios and counts are known by a short list of words.** «The fleet had 310 aircraft» or «250 wells» under
  «in millions of euros» lets the note say 310 M EUR.
- **«Loss» and «outflow» are words, not signs**: «Net loss of 1,234» gives 1.234, positive.
- «(1,234 million euros)» right after a figure is read as a negative.

- An amount or a count of the source that no unit follows and no heading covers needs the page that says it.

The auditors are told to look for the errors above in every figure with a marker (`interrogation.md` and their
agent files): no check of this repository sees them.
