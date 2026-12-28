"""Rule 8 of ``check-note`` for an insurer: what its note may not say (spec of insurers, H).

Rule 8 is one rule, with one module for each kind (``banknote``, and this one). Each answers
``problems(text, visible, run, passages)``; this one needs neither the run nor the passages. It reads the
prose only: a table is the engine's and says these things its own way, and a quoted passage is the company's.

It is a net, not a judge. What escapes: the parent and the group in two sentences; a growth «in five years»
with no year; a basis said of something else in the same paragraph; reserves called prudent beside any
figure, or in a sentence with «según» or «si» for something else.
It refuses, wrongly, a definition that gives a threshold other than «por encima/debajo del 100 %», and a
doubt told otherwise («las reservas pueden ser prudentes»).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

from valor import banknote
from valor.judgements import PARAGRAPH_BREAK, Problem
from valor.notes import ANCHOR
from valor.tablesyntax import table_blocks

# what a ratio must say beside it, the first time a section names it: each group needs one of its words.
# The second group of the combined ratio takes the words the engine itself prints for its qualifier
QUALIFIED = {"ratio combinado": (r"ratios? combinados?|combinado ratio|\b(?:el|un|su) combinado\b",
                                 (("reaseguro",),
                                  ("descont", "con descuento", "sin descuento", "descuento: no se sabe"))),
             "ratio de solvencia": (r"ratios? de solvencia",
                                    (("grupo", "individual"), ("estándar", "interno"))),
             # the two parts of the combined ratio stand on its basis
             "ratio de siniestralidad o de gastos":
                 (r"siniestralidad|ratios? de gastos|gastos, según la empresa",
                  (("reaseguro",), ("descont", "con descuento", "sin descuento", "descuento: no se sabe")))}
# a ratio named with no figure needs no basis; 100 % as the threshold of a definition is no figure of anyone
FIGURE = re.compile(r"\d\s*%|por ciento|\d\s*por cada")
THRESHOLD = re.compile(r"(?:por (?:encima|debajo) del?|inferior al?|superior al?) 100\s*%")
# lines that are another figure under IFRS 17 than before it, and what is computed from them (spec F).
# Dividends, shares and buybacks are not, nor are written premiums, which are not a line of the accounts.
BROKEN_LINES = re.compile(
    r"\b(primas?(?! (?:brutas )?(?:devengadas|escritas|emitidas|suscritas))|ingresos (?:por|de) seguros?|"
    r"gastos del servicio|resultado (?:técnico|de suscripción|del servicio|del seguro|neto|del ejercicio)|"
    r"margen técnico|"
    r"ratio combinado|siniestralidad|ratio de gastos|reaseguro|siniestros|provisiones|pasivos por seguro|"
    r"dinero de los asegurados|float|beneficios?|ganancias?|BPA|ROE|rentabilidad sobre (?:el )?patrimonio|"
    r"patrimonio|valor contable)\b", re.IGNORECASE)
# the verbs a change is said with; «bajo» is left out, it is nearly always «under»
GROWTH = re.compile(r"\b(crec\w+|aument\w+|sub(?:e|en|i[óod]|ier)\w*|c(?:ae|ayó|aen|aída|aye)\w*|descen\w+|"
                    r"baj(?!o\b)\w+|reduc\w+|redu[jc]\w+|multiplic\w+|duplic\w+|triplic\w+|empeor\w+|"
                    r"dobla\w*|dobló|avanz\w+|expand\w+|superior(?:es)?|inferior(?:es)?|"
                    r"mejor(?:a|ó|an|aron|ad[oa]s?)\b|pas(?:a|ó|an|aron|ado)\s+del?\s+(?=\d))", re.IGNORECASE)
# a change said without a verb: «un 54 % más»
MORE_OR_LESS = re.compile(r"\d\s*%\s+(?:más|menos)\b", re.IGNORECASE)
# one year and these: the other end of the comparison is today
AGAINST = re.compile(r"\b(?:respecto (?:a|de)|frente a|en comparación con|comparad[oa]s? con)\b",
                     re.IGNORECASE)
AMOUNT = re.compile(r"\d\s*%|\bveces\b|\bpuntos\b|\bmillones\b")
# «se ha duplicado» is its own amount
DOUBLED = re.compile(r"\b(?:(?:du|tri|multi)plic|dobla|dobló)", re.IGNORECASE)
RESERVES = re.compile(r"\b(?:reserva\w*|provision\w*)", re.IGNORECASE)
PRUDENT = re.compile(r"\b(?:prudentes?|prudencia|colchón)\b", re.IGNORECASE)
# what takes the claim back, asks it, or says whose it is
HEDGED = re.compile(r"¿|\b(?:no (?:sabemos|podemos|lo hemos|se puede)|parecen?|dicen?|según|antes de|"
                    r"habría|si)\b", re.IGNORECASE)
# the judgement with its sources, or a passage of the company
BACKED = re.compile(r"\[(?:juicio: seguros\.reservas=|cita:|dato:)")
PART_YEAR = re.compile(r"\b(?:trimestre|semestre|nueve meses|primeros (?:tres|seis) meses)\b",
                       re.IGNORECASE)
OF_PART_YEAR = re.compile(r"\b(?:trimestre|semestre|meses) de (?:19|20)\d\d", re.IGNORECASE)
YEAR = re.compile(r"(?<![\d.,])(19\d\d|20\d\d)(?![\d]|[.,]\d)")
FIRST_COMPARABLE_YEAR = 2022
RULED_OUT = re.compile(r"(?i:(?:flujos? de )?caja libre|flujos? libres? de caja|margen (?:bruto|EBIT))|"
                       r"\b(?:FCF|EV|VE|ROCE|ROIC)\b")
# a sentence that says why the figure does not apply: it denies it and gives the reason
DENIAL = re.compile(r"\b(no|tampoco|ni|carece)\b", re.IGNORECASE)
CAUSE = re.compile(r"\b(porque|ya que|pues|puesto que|por regla|al ser|(?:en|para) una aseguradora)\b",
                   re.IGNORECASE)
SENTENCE_END = re.compile(r"(?<=[.!?])\s+(?=[«¿¡A-ZÁÉÍÓÚÑ])")


def _blank(chars: list[str], start: int, end: int) -> None:
    for i in range(start, end):
        if chars[i] != "\n":
            chars[i] = " "


def _prose(text: str, visible) -> str:
    """The note without what is not the writer's prose, offsets kept: comments, tables, markers."""
    chars = list(text)
    for start, end, _ in table_blocks(text):
        _blank(chars, start, end)
    for found in re.finditer(r"\[(?:juicio|cita|dato|externa)[^\]]*\]", text):
        _blank(chars, found.start(), found.end())
    for i in range(len(chars)):
        if chars[i] != "\n" and not visible(i):
            chars[i] = " "
    return "".join(chars)


def _paragraphs(prose: str) -> Iterator[tuple[int, int, str]]:
    """``(section, start, paragraph)``: a section opens at each ``## `` heading; headings are not prose."""
    section, start = 0, 0
    breaks = [*PARAGRAPH_BREAK.finditer(prose)]
    for end, after in [*((b.start(), b.end()) for b in breaks), (len(prose), len(prose))]:
        paragraph = prose[start:end]
        section += len(re.findall(r"(?m)^## ", paragraph))
        body = re.sub(r"(?m)^#.*$", lambda m: " " * len(m[0]), paragraph)
        if body.strip():
            yield section, start, body
        start = after


def _sentences(start: int, paragraph: str) -> Iterator[tuple[int, str]]:
    at = 0
    for end in [*(m.start() for m in SENTENCE_END.finditer(paragraph)), len(paragraph)]:
        yield start + at, paragraph[at:end]
        at = end


def _grows_across(sentence: str) -> bool:
    """A growth, with its amount, of a line that breaks, from before 2022 to 2022 or later."""
    years = [int(y) for y in YEAR.findall(sentence)]
    if not years or min(years) >= FIRST_COMPARABLE_YEAR:
        return False
    to_today = re.search(r"(?i)\bdesde\b", sentence) or (len(set(years)) == 1 and AGAINST.search(sentence))
    if max(years) < FIRST_COMPARABLE_YEAR and not to_today:
        return False
    changed = GROWTH.search(sentence) or MORE_OR_LESS.search(sentence)
    amount = AMOUNT.search(sentence) or DOUBLED.search(sentence)
    return bool(changed and BROKEN_LINES.search(sentence) and amount)


def _unproved(sentence: str) -> bool:
    """Reserves called prudent with no figure that shows it (a year is none) and nobody's doubt or word."""
    return bool(RESERVES.search(sentence) and PRUDENT.search(sentence) and not HEDGED.search(sentence)
                and not re.search(r"\d", YEAR.sub(" ", sentence)))


def _parent_and_group(text: str, prose: str, visible: Callable[[int], bool]) -> Iterator[Problem]:
    """The sentences that put a figure of the parent beside one of the group, as ``banknote`` reads them."""
    anchors = [m for m in ANCHOR.finditer(text) if visible(m.start(3))]
    for start, end in banknote._blocks(prose):
        said = prose[start:end]
        if banknote.says_not_comparable(said):
            continue
        held = [m for m in anchors if start <= m.start() < end]
        for at, _, figures, compared in banknote.parent_beside_group(said, start, held):
            if figures >= 2 or (compared and figures):
                yield Problem("basis_mixed", start + at, " ".join(said[at:].split())[:80],
                              "the figures of the parent and those of the group are not one")


def problems(text: str, visible: Callable[[int], bool], run: dict[str, Any],
             passages: Sequence[int] = ()) -> list[Problem]:
    """``visible(offset)``: whether the reader sees that character of the note."""
    found: list[Problem] = []
    named: set[tuple[int, str]] = set()
    prose = _prose(text, visible)
    found += _parent_and_group(text, prose, visible)
    for section, start, paragraph in _paragraphs(prose):
        lower = " ".join(paragraph.lower().split())
        backed = BACKED.search(text, start, start + len(paragraph))
        for ratio, (spelled, groups) in QUALIFIED.items():
            if (re.search(spelled, lower) and FIGURE.search(THRESHOLD.sub(" ", lower))
                    and (section, ratio) not in named):
                named.add((section, ratio))
                if not all(any(word in lower for word in group) for group in groups):
                    found.append(Problem(
                        "insurer_ratio_unqualified", start, ratio,
                        f"the first «{ratio}» of a section says what it is in the same paragraph: "
                        + "; ".join(" o ".join(f"«{w}»" for w in group) for group in groups)))
        for at, sentence in _sentences(start, paragraph):
            said = " ".join(sentence.split())[:80]
            # the year of a figure may be only in its anchor, which is no prose
            anchored = [m[2] for m in ANCHOR.finditer(text, at, at + len(sentence)) if m[2]]
            if (PART_YEAR.search(sentence) and YEAR.search(OF_PART_YEAR.sub(" ", sentence))
                    and len(AMOUNT.findall(sentence)) > 1 and not banknote.says_not_comparable(sentence)):
                found.append(Problem("period_mixed", at, said, "part of a year is beside a year"))
            if _unproved(sentence) and not backed:
                found.append(Problem("insurer_reserves_unproved", at, said,
                                     "reserves are called prudent with the figure that shows it, or as the "
                                     "judgement seguros.reservas with its sources"))
            if _grows_across(" ".join([sentence, *anchored])):
                found.append(Problem("insurer_growth_across_break", at, " ".join(sentence.split())[:80],
                                     "the accounts of an insurer change standard between 2021 and 2022: no "
                                     "growth of this line is measured across it"))
            explained = DENIAL.search(sentence) and CAUSE.search(sentence)
            if not explained and (term := RULED_OUT.search(sentence)):
                found.append(Problem("insurer_measure_ruled_out", at + term.start(), term[0],
                                     "this measure does not apply to an insurer: name it only in a sentence "
                                     "that says why"))
    return found
