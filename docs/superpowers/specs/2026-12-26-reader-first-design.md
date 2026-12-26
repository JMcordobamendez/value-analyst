# What the price discounts, answers in the interrogation, and plain words

Date: 2026-12-26. Josemi approved three improvements after a read of the 29 printed pages of the Merlin note as a
reader. Two parts, with disjoint files, so that two writers can work at once.

## Part A — engine tables (`feat/price-discount`)

Files: `data/printed_measures.toml`, `metrics/real_estate.py`, `keyfigures.py`, `report.py`, `reasons.py`,
`marks.py`, skill `references/property-owner.md`, `references/printed-measures.md`,
`templates/note-property-owner.md`, `tools/mutations.toml`, their tests.

### A1. The table `price_discount`, «Qué descuenta el precio»

Only for a `property_owner` that does not also develop. New printed measure `net_initial_yield`, «Rentabilidad
inicial neta de los inmuebles, según la empresa»: a fraction, group `value`, with a definition (EPRA NIY when there is
one; never the topped-up figure under this name).

Inputs, all of the last fiscal year: `y0` = `net_initial_yield`; `V` = the investment property of the balance;
`N` = `nav_per_share`; `n` = `nav` / `nav_per_share`, the count the company itself used; `P` = today's price, in the
same currency. `v = V / n`.

| Row | Formula |
|---|---|
| Valor neto de los activos por acción, según la empresa | `N` |
| Precio | `P` |
| Valor de los inmuebles que paga el precio, frente al del balance | `(P − N) / v`, signed |
| Rentabilidad inicial neta, según la empresa | `y0` |
| Rentabilidad que sale a ese precio | `y0 / (1 + (P − N) / v)` |
| Valor neto por acción si la rentabilidad exigida sube 0,25 / 0,5 / 1 punto (three rows) | `N − v·(1 − y0 / (y0 + d))` |

Rules:

- It is arithmetic on figures of the company and a price. **No row is a value of the share, a target or a
  recommendation**, and the engine chooses no yield: `d` are three fixed steps, printed as such.
- `nav` and `nav_per_share` must be the same measure (`_differences` is empty). Without both, without `y0`, `V` or a
  price, or with the per-share guard at `jump`, the figures that need the missing input are gaps with its reason. If
  `1 + (P − N) / v <= 0`, or `y0 <= 0`, the figure is not meaningful. Today's share count enters no formula.
- When no figure of the last five rows exists the table is not made; the reason goes to «Lo que no sé» as any
  gap does. A run without the table (every older run) stays valid.
- Closing lines, in Spanish and always printed: the whole difference between price and net asset value is put on the
  buildings; works and land move like let buildings; rents, debt and taxes stay; the price and the balance have
  different dates (both printed).
- Marks combine as in any calculation. The figures can be referred to from the prose like the others of the block.
- Above net asset value the same formulas hold: the price pays more than the balance and the yield is lower.

**Amendment (2026-12-26, after review): minority interests.** `nav` is the parent's and `V` is the whole
property, so with minorities `v` holds buildings that are not the shares'. New printed measure
`minority_property`, «Inmuebles que corresponden a los socios minoritarios»: money, last year, the investment
property at fair value of the non-controlling interests as printed (EPRA LTV table or the note), never
negative. With it `v = (V − minority_property) / n`, and it is a gap if it is not below `V`. Without it, the
minorities are `minorities_bs`, or total equity less the parent's equity, from tagged figures of the same
balance: zero, computed with no line; up to 5 % of total equity, computed, with a closing line that gives the
amount and which way the figures err; above 5 %, or with no total equity to set them against, the five
computed rows are gaps whose reason names the figure to copy. Neither tagged nor derivable: computed, with a
closing line that says it is not known whether there are minorities.

**Amendment (2026-12-26, after review): scale, names and notes.** `n` is only as good as the two figures it comes
from, so the count of shares is used once, as a check: with `nav / nav_per_share` a factor of 1.4 or more away
(either way) from it, or from the recorded `diluted_shares` when there is no count, the five computed rows are
gaps (`nav_scale_against_shares`). The step is that of the guard of the count (`splits.is_jump`), so there is one
rule. With neither, the scale cannot be checked. What is not known names the figure that was not copied, and a
value per share below zero carries a footnote: the fall takes all the net value.

**Amendment (2026-12-26, second review).** A recorded `minority_property` is said under the table (the amount
and its share of the investment property). Under a tenth of the equity of the minorities it is taken for a figure
of another scale and the five computed rows are gaps (`minority_property_scale`). With neither a count of shares
nor `diluted_shares` the table says that the scale of the net asset value could not be checked. What is not known
names every figure a row takes that was not copied.

The template gets «### Qué descuenta el precio» after «Rentas, deuda y valor», with the marker and a paragraph:
what has to be true for the price to be right, what for the appraisers; the sensitivity the company itself prints,
beside it, with its passage and its base (an exit yield moves less than an initial yield; do not present them as the
same test); no word that recommends. `property-owner.md` keeps its rule that `operating_yield` is not compared with a
yield of an appraiser, and says that `net_initial_yield` is the one that is.

### A2. Marks off the first-page figures

The cells of `summary_figures` print no quality mark. A closing line keeps them: «Calidad de cada cifra (la leyenda
explica las marcas): <label corto>, QP½J; …», grouped by equal marks. Nothing else about a figure is lost: its reasons
and notes stay. Older runs keep their table as written. The body tables do not change.

### A3. No command of the engine in what is printed

No text that reaches a table or the summary names a command, an option or an internal code («`valor override`»,
«`valor gaps`», «recuento 2 de `valor share-count`», «override»). It says in words what is missing or who decided. A
test walks every sentence of the registry and every fixed text of the report. `LEGEND` (English, `valor accounts`)
stays. What the analyst must do is in the skill, or in the answers of the commands that are not printed.

## Part B — interrogation and prose (`feat/answers-printed`)

Files: `interrogation.py`, `printlook.py`, `notecheck.py`, skill `references/interrogation.md`,
`references/writing.md`, `SKILL.md`, `templates/note.md`, `agents/value-judge.md`, their tests. Its mutation
rows are handed over in a file outside the repository, because part A owns `tools/mutations.toml`.

### B1. The answers are printed

- Every question prints «Pregunta N, respuesta: …» with the first two sentences of the `answer` of its last round. An
  abbreviation or initials do not end a sentence; an answer of two sentences or fewer is printed whole.
  The skill says so: the first two sentences are the answer, in Spanish, and the rest is for the judge.
- Order: first the questions that changed the note or left it open (`corregida`, `no_lo_se`, `disputada`, or a final
  ruling of `no_respaldada`), then the ones that stood; inside each group, the order of the record. `N` is the
  printed order. `valor interrogation` answers with the map from `N` to the id.
- A closing line of the first part counts them: «N preguntas: … cambiaron el informe, … siguen abiertas, … se
  sostienen». In the PDF the two groups have their own small heading, and the first one is highlighted.
- The evidence is said in words: the label of the figure and its year, the name of the source and its place, «consulta
  del motor guardada con el informe». Never an id, a hash or a command. A reference without a known label prints
  «cifra del motor».
- The judge writes its `reason` in Spanish (`value-judge.md`).
- Records of older notes are read as they are, and a note already delivered is not touched.

### B2. Foreign quotations in the prose

- `check-note` counts the quotations with `[cita]` in the prose that are not in Spanish (function words, in a leaf
  function; when in doubt it is not counted). Each is a warning, `quotation_not_in_spanish`, which says what to do: the
  sentence in Spanish and the passage in `[dato: <id>, <lugar>; «<pasaje>»]`. More than 12 in a note is an error,
  `too_many_foreign_quotations`.
- `writing.md` says when the literal words in another language are kept: when the exact words are what is being judged.

## Out of scope

A table against competitors, more years of the property table, a new paid note, a push.

## Acceptance

Failing tests first; review by another model; the full suite; the Merlin copy printed again with the three
improvements, looked at page by page, and `check-note`, `render-pdf` and `check-pdf` at 0. Then plugin 0.5.0.
