"""Rule 8 of ``check-note`` for an insurer: what its note may not say (spec of insurers, H).

Rule 8 is one rule, with one module for each kind (``banknote``, and this one). Each answers
``problems(text, visible, run, passages)``; this one needs neither the run nor the passages. It reads the
prose only: a table is the engine's and says these things its own way, and a quoted passage is the company's.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterator, Sequence
from typing import Any

from valor.judgements import PARAGRAPH_BREAK, Problem
from valor.tablesyntax import table_blocks

# what a ratio must say beside it, the first time a section names it: each group needs one of its words.
# The second group of the combined ratio takes the words the engine itself prints for its qualifier
QUALIFIED = {"ratio combinado": (r"ratios? combinados?|combinado ratio|\b(?:el|un|su) combinado\b",
                                 (("reaseguro",),
                                  ("descont", "con descuento", "sin descuento", "descuento: no se sabe"))),
             "ratio de solvencia": (r"ratios? de solvencia",
                                    (("grupo", "individual"), ("estándar", "interno")))}
# lines that are another figure under IFRS 17 than before it, and what is computed from them (spec F).
# Dividends, shares and buybacks are not, nor are written premiums, which are not a line of the accounts.
BROKEN_LINES = re.compile(
    r"\b(primas?(?! (?:brutas )?(?:devengadas|escritas|emitidas|suscritas))|ingresos (?:por|de) seguros?|"
    r"gastos del servicio|resultado (?:técnico|de suscripción|del servicio|neto|del ejercicio)|"
    r"margen técnico|"
    r"ratio combinado|siniestralidad|ratio de gastos|reaseguro|siniestros|provisiones|pasivos por seguro|"
    r"dinero de los asegurados|float|beneficios?|ganancias?|BPA|ROE|rentabilidad sobre (?:el )?patrimonio|"
    r"patrimonio|valor contable)\b", re.IGNORECASE)
# the verbs a change is said with; «bajo» is left out, it is nearly always «under»
GROWTH = re.compile(r"\b(crec\w+|aument\w+|sub(?:e|en|i[óod]|ier)\w*|c(?:ae|ayó|aen|aída|aye)\w*|descen\w+|"
                    r"baj(?!o\b)\w+|reduc\w+|redu[jc]\w+|multiplic\w+|duplic\w+|triplic\w+|empeor\w+|"
                    r"dobla\w*|dobló|avanz\w+|expand\w+|superior(?:es)?|inferior(?:es)?|"
                    r"mejor(?:a|ó|an|aron|ad[oa]s?)\b|pas(?:a|ó|an|aron|ado)\s+de\s+(?=\d))", re.IGNORECASE)
# a change said without a verb: «un 54 % más»
MORE_OR_LESS = re.compile(r"\d\s*%\s+(?:más|menos)\b", re.IGNORECASE)
# one year and these: the other end of the comparison is today
AGAINST = re.compile(r"\b(?:respecto (?:a|de)|frente a|en comparación con|comparad[oa]s? con)\b",
                     re.IGNORECASE)
AMOUNT = re.compile(r"\d\s*%|\bveces\b|\bpuntos\b|\bmillones\b")
YEAR = re.compile(r"(?<![\d.,])(19\d\d|20\d\d)(?![\d]|[.,]\d)")
FIRST_COMPARABLE_YEAR = 2022
RULED_OUT = re.compile(r"(?i:(?:flujos? de )?caja libre|flujos? libres? de caja)|\b(?:FCF|EV|VE|ROCE)\b")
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
    return bool(changed and BROKEN_LINES.search(sentence) and AMOUNT.search(sentence))


def problems(text: str, visible: Callable[[int], bool], run: dict[str, Any],
             passages: Sequence[int] = ()) -> list[Problem]:
    """``visible(offset)``: whether the reader sees that character of the note."""
    found: list[Problem] = []
    named: set[tuple[int, str]] = set()
    for section, start, paragraph in _paragraphs(_prose(text, visible)):
        lower = " ".join(paragraph.lower().split())
        for ratio, (spelled, groups) in QUALIFIED.items():
            if re.search(spelled, lower) and (section, ratio) not in named:
                named.add((section, ratio))
                if not all(any(word in lower for word in group) for group in groups):
                    found.append(Problem(
                        "insurer_ratio_unqualified", start, ratio,
                        f"the first «{ratio}» of a section says what it is in the same paragraph: "
                        + "; ".join(" o ".join(f"«{w}»" for w in group) for group in groups)))
        for at, sentence in _sentences(start, paragraph):
            if _grows_across(sentence):
                found.append(Problem("insurer_growth_across_break", at, " ".join(sentence.split())[:80],
                                     "the accounts of an insurer change standard between 2021 and 2022: no "
                                     "growth of this line is measured across it"))
            explained = DENIAL.search(sentence) and CAUSE.search(sentence)
            if not explained and (term := RULED_OUT.search(sentence)):
                found.append(Problem("insurer_measure_ruled_out", at + term.start(), term[0],
                                     "this measure does not apply to an insurer: name it only in a sentence "
                                     "that says why"))
    return found
