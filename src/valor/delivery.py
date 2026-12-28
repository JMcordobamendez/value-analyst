"""``valor check-delivery``: whether an analysis can be delivered (spec, "The skill", steps 7 to 10, and
"Report template"). It checks nothing a check already checks; it reads what each step left and says what
is missing, by ``code``: the sections of the template in order (twelve, thirteen from template version
2), every table of the run, the judgements it needs, no hole of the template left, no table typed by
hand, no bare URL, the line «Sin precio objetivo ni veredicto: la decisión es tuya», each restating
filing cited, each external figure with a stored source (else it has no tier), and then the chain of
the delivery: ``check.json`` of this note and this run, the interrogation written into the run from the
record beside the note, the PDF of this note, its ``pdfcheck.json`` and the visual review of every one
of its pages. Read only: the store, the configuration and the network are never touched.
"""

from __future__ import annotations

import hashlib
import json
import re
from bisect import bisect_left, bisect_right
from collections.abc import Callable
from dataclasses import dataclass, field
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.citations import CITA, split_cita
from valor.imagemeasure import recheck
from valor.interrogation import RecordError, audited_path, check_record, load_record, record_path
from valor.judgements import (
    FISHER_POINTS,
    MANAGEMENT,
    MARKER,
    MOAT_SOURCES,
    VIRTUES,
    keys_of,
    parse,
)
from valor.notecheck import note_hash
from valor.passages import MARKER as PASSAGE
from valor.passages import markers as passage_markers
from valor.pdfpages import check_review, read_review
from valor.report import table_base
from valor.runfile import check_path, judgements_of, sha256_file
from valor.tablesyntax import table_blocks
from valor.template import sections, sections_of, template_version

FORMAT = "valor-delivery/1"
NO_VERDICT = "Sin precio objetivo ni veredicto: la decisión es tuya"
PLACEHOLDER = "<<"  # how the template marks what the skill has to write
# The judgements the template asks for, each with its marker (``judgements.KEYS``).
REQUIRED_JUDGEMENTS = (*(f"foso.{s}" for s in MOAT_SOURCES), "foso", "foso.confianza", "lynch",
                       *(f"fisher.{p}" for p in FISHER_POINTS), *(f"direccion.{m}" for m in MANAGEMENT),
                       "propiedad", *(f"virtud.{v}" for v in VIRTUES))
NAME = re.compile(r".+ \((?P<ticker>[A-Z0-9.\-]{1,10})\) (?P<date>\d{4}-\d{2}-\d{2})")
URL = re.compile(r"https?://[^\s)\]>]+")
# Spec: no price target and no buy/sell/hold verdict. A closed list of phrases (Spanish and English), looked
# for in the prose outside the tables, the quotations and the line that says there is none.
VERDICT = re.compile(
    r"(?i)\b(?:recom(?:iend(?:o|a|an)|endamos)\s+(?:comprar|vender|mantener)"
    r"|recomendaci[oó]n\s+de\s+(?:compra|venta|mantener|mantenimiento)"
    r"|(?:precio|price)[ -](?:objetivo|target)|target\s+price"
    r"|(?:buy|sell|hold)\s+(?:rating|recommendation)|strong\s+buy"
    r"|(?:recommend|recommending)\s+(?:to\s+)?(?:buy|buying|sell|selling|hold|holding)"
    # a valuation verdict on the stock, and a margin of safety offered as a reason to buy (SKILL.md, rule
    # 2); the concept named or explained («Graham pide un margen de seguridad») stays free
    r"|(?:est[aá]n?|parecen?|cotizan?|siguen?|quedan?)\s+(?:\w+\s+){0,2}?(?:infra|sobre)valorad[ao]s?"
    r"|(?:acci[oó]n|acciones|empresa|compa[ñn][ií]a)\s+(?:\w+\s+)?(?:infra|sobre)valorad[ao]s?"
    r"|oportunidad\s+de\s+compra|yo\s+(?:la|lo|las|los)\s+comprar[íi]a"
    r"|(?:con|hay|ofrecen?|tienen?|da)\s+(?:un\s+)?(?:\w+\s+)?margen\s+de\s+seguridad"
    r"|(?:is|are|looks|seems)\s+(?:\w+\s+)?(?:under|over)valued|buying\s+opportunity"
    r"|(?:with|offers|has)\s+(?:a\s+)?(?:\w+\s+)?margin\s+of\s+safety|margin[- ]of[- ]safety\s+price)\b")
# A value per share, or the room left to it (spec of the sum of the parts, E). Looked for in the prose with
# its emphasis taken out and its blanks collapsed (``_tight``), so an anchored figure reads as a typed one.
# Every gap and number is bounded: the search of a long note stays linear.
_NUM = r"\d[\d.,]{0,20}"
_MONEY = (r"(?:€|\$|£|(?:EUR|USD|GBP|CHF|SEK|NOK|DKK|HKD|JPY|PLN)\b|euros?\b|d[óo]lares?\b|libras?\b"
          r"|peniques\b|coronas?\b(?:\s+(?:suecas|noruegas|danesas)\b)?|francos?\b(?:\s+suizos\b)?"
          r"|c[ée]ntimos?\b)")
_AMOUNT = rf"(?:[€$£] ?)?{_NUM}"
_MARK = r"(?:✓!?|(?-i:[QPEJIRGSNMC]{1,3}[½¹]?!?)(?![A-Za-zÁÉÍÓÚáéíóú]))"  # what the engine puts after it
_SHARE = r"(?:acci[óo]n|t[íi]tulo)"
_AFTER = rf"(?: ?(?:{_MONEY}|{_MARK}|netos?\b|brutos?\b|de\s+valor\b|y\s+pico\b|o\s+m[áa]s\b)){{0,4}}"
_PER = (rf"(?:(?:\s{{0,4}}/\s{{0,4}}|\s+(?:por|cada|en\s+cada)\s+(?:cada\s+)?){_SHARE}\b"
        r"|\s+por\s+cada\s+una\s+de\s+(?:sus|las)\s+acciones\b)"
        r"(?!\s+(?:de|en)\s+(?:dividendos?|beneficios?|nominal|prima)\b)")
_PER_SHARE = rf"(?:{_AMOUNT}{_AFTER}{_PER}|{_AMOUNT} ?{_MONEY}\s+(?:la\s+acci[óo]n|el\s+t[íi]tulo)\b)"
_RANGE = rf"(?:{_AMOUNT}(?: ?{_MONEY})?\s{{0,4}}(?:y|a|o|-|–)\s{{0,4}})?"
# a total said first and then the same per share: «vale 1.400 millones, o 2,60 € por acción»
_TOTAL = (rf"(?:{_AMOUNT}(?: ?(?:mil\b|millones\b|mill\.|M\b|de\b|{_MONEY}|{_MARK})){{0,5}}"
          r"\s{0,4}(?:[(:]|,?\s{0,4}(?:o\s+sea|o\s+lo\s+que\s+es\s+lo\s+mismo|o|es\s+decir|esto\s+es"
          r"|a\s+raz[óo]n\s+de|que\s+son|y\s+eso\s+son|equivalentes?\s+a|casi|unos)\b,?|,)"
          r"(?:\s{0,4}(?:unos|casi)\b)?\s{0,4})?")
# A character of the same sentence that is no digit (a year, a date and a percentage may be); a line end
# that opens no new block.
_GAP = (r"(?:[^.\n\d]|(?<=aprox)\.|\.(?![\s\"'”’»)\]\[])|\n(?![ \t]*(?:\n|[-*+#>|]|\d{1,3}[.)]\s))"
        r"|(?<![\d.,])(?:\d{1,2}[-/]\d{1,2}[-/])?(?:19|20)\d\d(?!\d|[.,]\d)"
        r"|(?<![\d.,])\d[\d.,]{0,20} ?%)")
_MODAL = (r"(?:valdr(?:[íi]an?|[áa]n?)|(?:deber[íi]an?|debe|debiera|podr[íi]an?|pueden?"
          r"|tendr[íi]an?\s+que)\s+valer)")
_NOT_WORTH = r"(?!\s+(?:la\s+pena|para\s(?!m[íi]\b)|es\b))"  # «vale la pena», «vale para», «lo que vale es»
_VERB = rf"(?:vale|valen|{_MODAL})\b{_NOT_WORTH}"
_OWN = r"(?:valoro|valoramos|valorar[íi]a(?:mos)?)"
_NAMED = (r"(?:valor\s+(?:justo|razonable|intr[íi]nseco|objetivo)"
          r"|precio\s+(?:justo|razonable|intr[íi]nseco))")
# in the present tense, what the market pays is a fact: said before the amount, in the same clause
_AT_MARKET = (r"\b(?:en\s+(?:la\s+)?bolsa|en\s+el\s+mercado"
              r"|al?\s+(?:su\s+)?precios?\s+de\s+(?:cierre|mercado))\b")
MARKET_IN = re.compile(f"(?i){_AT_MARKET}")
# only what opens the sentence of «vale», with at most a short subject between them
MARKET_BEFORE = re.compile(
    rf"(?im)(?:^|[.;:]\s)[ \t]*(?:[-*+] )?{_AT_MARKET},?\s+(?:(?!que\b)[^\W\d]+\s+){{0,3}}$")
MARKET_AFTER = re.compile(
    r"(?i)\s{1,4}al\s{1,4}(?:cierre|\d{1,2}\s+de\s+(?:enero|febrero|marzo|abril|mayo|junio|julio|agosto"
    r"|septiembre|octubre|noviembre|diciembre))\b")
PRESENT = re.compile(r"(?i)valen?\b")
# when one of these is the subject of «vale», the amount per share is not the value of the share
NOT_A_SHARE = re.compile(
    r"(?im)(?:^|[.;:,(\"“]\s?|\b(?:y|pero|aunque|mientras|porque|que|si|cuando|como)\s)[ \t]*(?:[-*+] )?"
    r"(?:(?:el|la|los|las|cada|un|una|su|sus|este|esta|ese|esa|dicho|dicha)\s+){0,2}(?:EPRA\s+)?"
    r"(?:opci[óo]n|opciones|derechos?|dividendos?|cup[óo]n|cupones|opas?|ofertas?|canje|scrip|nominal"
    r"|prima(?:\s+de\s+emisi[óo]n)?"
    r"|contraprestaci[óo]n|NAV|NTA|NRV|NDV|valor\s+(?:en\s+libros|contable|nominal|liquidativo))"
    r"(?:\s+(?:de|del|en)\s+(?:(?:el|la|los|las)\s+)?[\w&\-]{1,30}|\s+a\s+cuenta\b"
    r"|\s+(?:extraordinari[oa]s?|ordinari[oa]s?|complementari[oa]s?|preferentes?|finales?|anual(?:es)?"
    r"|especial(?:es)?|flexibles?|brut[oa]s?|net[oa]s?|propuest[oa]s?)\b){0,4}(?:,?\s+que)?\s+$")
# room for the rents, the buildings, the land, a portfolio or a commodity is not room left to the price
_ASSET = (r"(?:rentas?|alquiler(?:es)?|inmuebles?|suelos?|terrenos?|carteras?|materias?\s+primas?"
          r"|petr[óo]leo|crudo|gas|oro|plata|cobre|aluminio|litio|n[íi]quel|zinc|acero|hierro|carb[óo]n"
          r"|uranio|trigo|ma[íi]z|soja|caf[ée]|cacao|az[úu]car|celulosa)\b")
_DET = r"(?:(?:la|el|las|los|sus|su|estos|estas|esos|esas|esta|este)\s+)?"
ROOM = re.compile(r"(?i)potencial|recorrido|revalorizaci|upside")
OF_ASSET = re.compile(
    rf"(?i)\s+(?:de|del|en|para)\s+{_DET}(?:precios?\s+del?\s+(?:(?:la|el|las|los)\s+)?)?{_ASSET}")
ASSET_HAS = re.compile(
    rf"(?i)\b{_ASSET}(?:\s+(?:de|del|en)\s+{_DET}[\w&\-]{{1,30}}){{0,3}}"
    r"\s+(?:tienen?|ofrecen?|guardan?|conservan?|presentan?|mantienen?|con)"
    r"\s+(?:(?:un|una|mucho|cierto|alg[úu]n|a[úu]n|todav[íi]a)\s+){0,2}$")
# the verb and then the amount per share
VERB_VERDICTS = tuple(re.compile(f"(?i){p}") for p in (
    rf"\b{_VERB}{_GAP}{{0,60}}?{_TOTAL}{_RANGE}{_PER_SHARE}",
    rf"\b{_VERB}{_GAP}{{0,20}}?,\s*por\s+{_SHARE}\s*,{_GAP}{{0,30}}?{_AMOUNT} ?{_MONEY}"))
VALUE_VERDICTS = tuple(re.compile(f"(?i){p}") for p in (
    rf"(?-i:\bPor)\s+{_SHARE},[^.\n\d,]{{0,30}}?\b{_VERB}{_GAP}{{0,30}}?{_AMOUNT} ?{_MONEY}",
    # the share is the subject: in the present only with a word that makes it an opinion (else a price)
    rf"\b(?:(?:la|cada|una)\s+acci[óo]n|(?:el|cada|un)\s+t[íi]tulo)"
    rf"(?:\s+de\s+(?-i:[A-ZÁÉÍÓÚÑ])[\w&\-]{{0,30}})?,?\s+(?:{_MODAL}\b{_NOT_WORTH}"
    r"|vale,?\s+(?:en\s+realidad|realmente|de\s+verdad|a\s+mi\s+juicio|seg[úu]n\s+mis?|como\s+m[íi]nimo"
    r"|al\s+menos|por\s+lo\s+menos|seg[úu]n\s+las\s+partes|sumando\s+(?:las\s+)?partes)\b)"
    rf"{_GAP}{{0,30}}?{_AMOUNT} ?{_MONEY}(?!\s+de\s+(?:valor\s+)?nominal)",
    rf"\bdeber[íi]an?\s+(?:estar\s+cotizando|cotizar)\s+(?:a|en)\s+(?:(?:unos|al\s+menos|cerca\s+de)\s+)?"
    rf"{_AMOUNT} ?{_MONEY}",
    rf"\b{_OWN}\b{_GAP}{{0,40}}?\b(?:en|a)\s+(?:(?:unos|al\s+menos|cerca\s+de)\s+)?{_TOTAL}{_PER_SHARE}",
    rf"\b{_OWN}\s+(?:la\s+acci[óo]n|el\s+t[íi]tulo)\b{_GAP}{{0,30}}?{_AMOUNT} ?{_MONEY}",
    r"\b(?:suma\s+de\s+(?:las\s+)?partes(?:\s*[,:(]|\s+(?:[^\W\d]+\s+){0,3}?"
    r"(?:es|sale|da|asciende|resulta|arroja|equivale|supone|queda)\b)|partes\s+(?:[^\W\d]+\s+){0,2}?suman?\b)"
    rf"(?:\s+(?:de|a|en|unos|cerca\s+de|al\s+menos))*\s{{0,4}}{_TOTAL}{_PER_SHARE}",
    rf"\bsuma\s+de\s+(?:las\s+)?partes\s+por\s+{_SHARE}\s*[:,]?\s*(?:(?:es\s+)?de\s+)?{_AMOUNT} ?{_MONEY}",
    rf"(?<![\d.,]){_AMOUNT} ?{_MONEY}\s+de\s+valor\s+(?:por|en\s+cada)\s+{_SHARE}\b",
    rf"\b{_NAMED}(?:\s+de\s+(?-i:[A-ZÁÉÍÓÚÑ])[\w&\-]{{0,30}})?"
    rf"\s+(?:de\s+(?:la|cada)\s+{_SHARE}|del\s+t[íi]tulo|por\s+{_SHARE})\b",
    rf"\b{_NAMED}\s+(?:ser[íi]an?|es|est[áa])\s+(?:de\s+)?(?:(?:unos|cerca\s+de)\s+)?{_PER_SHARE}",
    rf"{_AMOUNT}{_AFTER}{_PER}\s+(?:ser[íi]a|parecer[íi]a|parece)\s+(?:un\s+precio\s+)?(?:razonable|justo)\b",
    rf"{_AMOUNT}{_AFTER}{_PER}\s+es\s+lo\s+que\s+(?:vale|valdr[íi]a)\b",
    rf"\bmerec(?:e|er[íi]a)\s+(?:(?:unos|al\s+menos)\s+)?{_PER_SHARE}",
    rf"\b(?:acci[óo]n|t[íi]tulo|cotizaci[óo]n)\s+(?:podr[íi]a|deber[íi]a|puede)\s+(?:llegar|subir)\s+(?:a|hasta)\s+"
    rf"{_AMOUNT} ?{_MONEY}",
    rf"\b(?:(?:potencial(?:es)?|recorridos?)(?:\s+del?\s+{_NUM} ?%)?\s+(?:alcistas?|de\s+revalorizaci[óo]n)"
    r"|revalorizaci[óo]n\s+potencial|upside)\b",
    rf"\b(?:acci[óo]n|t[íi]tulo|cotizaci[óo]n)\s+(?:[^\W\d]+\s+){{0,3}}?(?:recorrido|potencial)"
    rf"(?:\s+del?\s+{_NUM} ?%)?\s+(?:al\s+alza|de\s+subida)\b",
    r"\b(?:acci[óo]n|t[íi]tulo|cotizaci[óo]n)\s+(?:[^\W\d]+\s+){0,3}?margen\s+de\s+subida\b",
    # «valor contable por acción» and «valor nominal por acción» have a word in between: they are free
    rf"\bvalor\s+por\s+acci[óo]n(?:\s+de\s+(?:(?:la|el)\s+)?[\w&\-]{{1,30}})?\s+(?:es|ser[íi]a)\s+de\s+"
    rf"(?:(?:unos|cerca\s+de|al\s+menos)\s+)?{_AMOUNT} ?{_MONEY}",
    rf"\b(?:arrojan?|dan?)\s+un\s+valor\s+de\s+(?:(?:unos|cerca\s+de|al\s+menos)\s+)?{_PER_SHARE}",
    rf"\blas\s+acciones(?:\s+de\s+(?-i:[A-ZÁÉÍÓÚÑ])[\w&\-]{{0,30}})?\s+(?:valdr[íi]an|deber[íi]an\s+valer)"
    rf"\s+(?:(?:unos|cerca\s+de|al\s+menos)\s+)?{_AMOUNT} ?{_MONEY}(?!\s+de\s+(?:valor\s+)?nominal)"))
# the fair value of a share at its grant is a figure of the accounts, not a verdict
SHARE_PAYMENT = re.compile(
    r"(?i)(?:fecha|momento)\s+de\s+(?:la\s+)?concesi[óo]n"
    r"|(?:pagos?|retribuci[óo]n|remuneraci[óo]n|incentivos?)\s+(?:basad[oa]s?\s+)?en\s+acciones"
    r"|plan(?:es)?\s+de\s+(?:acciones|incentivos|retribuci[óo]n)|opciones\s+sobre\s+acciones"
    r"|(?:acci[óo]n|acciones|opci[óo]n|opciones)\s+(?:concedid|entregad)[oa]s?"
    r"|contraprestaci[óo]n|combinaci[óo]n(?:es)?\s+de\s+negocios|share[- ]based")
SENTENCE_END = re.compile(r"\.(?=\s)|\n[ \t]*\n")
# a heading, and a list item with no indented line after it, end where their line does
BLOCK_LINE = re.compile(
    r"(?m)^ ?(?:#{1,6} [^\n]*\n|(?:[-*+]|\d{1,3}[.)]) [^\n]*\n(?! (?!(?:[-*+]|\d{1,3}[.)]) )))")
STATED = re.compile(r"(?i)\s{1,4}(?:es|ser[íi]a)\s{1,4}de\b")  # «… es de 5 €»: said, not accounted for
EMPHASIS = re.compile(r"\*\*+|__+|(?<=\S)\*|\*(?=\S)")  # not the mark of a list item
BLANKS = re.compile(r"[^\S\n]+")
MARKS = re.compile(r"`+|(?<![^\W_])_|_(?![^\W_])")  # code and ``_`` emphasis; ``_`` inside a word stays
LINK = re.compile(r"\[([^\[\]\n]{0,300})\]\([^()\s]{0,500}(?:\([^()\s]{0,200}\)[^()\s]{0,500})?"
                  r"(?:[ \t]+\"[^\"\n]{0,200}\")?\)")
QUOTED = re.compile(r"«[^»\n]*»")
LINK_TARGET = re.compile(r"\]\(\s*$")  # what stands right before the address of a link: ``[text](``


@dataclass
class Delivery:
    findings: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)  # what is said and does not block

    def add(self, code: str, message: str, cause: str | None = None) -> None:
        """A finding; ``cause``: the code of the rule behind it, when it stands for another check's."""
        self.findings.append({"code": code, "message": message, **({"cause": cause} if cause else {})})

    @property
    def ok(self) -> bool:
        return not self.findings


def _outside_tables(text: str) -> str:
    """The note with every engine table blanked (lines kept), so a check of the prose skips them."""
    out = list(text)
    for start, end, _ in table_blocks(text):
        for i in range(start, end):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def as_printed(text: str) -> str:
    """The note as the printer reads it (``pdfreport.strip_comments``): every HTML comment outside the
    engine's tables blanked, so a judgement, a citation, a heading or a line written in a comment is not
    in the note. Each blanked character is a space and every line is kept, so a finding names the line
    of the note. A comment the printer refuses (one never closed, one that holds a table) is refused by
    check-note too, and the delivery fails on that (``note_not_checked``); here the rest of the note
    after an unclosed ``<!--`` is blanked."""
    from valor.notecheck import comment_spans

    tables = _outside_tables(text)  # the table blocks are comments too: set aside, as the printer does
    spans, unclosed = comment_spans(tables)
    if unclosed is not None:
        spans.append((unclosed, len(text)))
    out = list(text)
    for a, b in spans:
        for i in range(a, b):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def _tight(prose: str) -> str:
    """``prose`` as it reads: a link is its text, no emphasis or code marks, one blank between words. Every
    line end is kept."""
    return BLANKS.sub(" ", MARKS.sub("", EMPHASIS.sub("", LINK.sub(r"\1", prose))))


def _verdicts(text: str) -> list[tuple[int, str]]:
    """``(offset, phrase)`` of each verdict of ``text``, one for each place."""
    ends = sorted(m.end() for end in (SENTENCE_END, BLOCK_LINE) for m in end.finditer(text))
    paid = [m.start() for m in SHARE_PAYMENT.finditer(text)]

    def of_a_grant(found: re.Match[str]) -> bool:
        """Is this «valor razonable» of a share said in a sentence about a payment in shares?"""
        if "razonable" not in found[0].lower() or STATED.match(text, found.end()):
            return False
        before, after = bisect_right(ends, found.start()), bisect_right(ends, found.end())
        at = bisect_left(paid, ends[before - 1] if before else 0)
        return at < len(paid) and paid[at] < (ends[after] if after < len(ends) else len(text))

    def of_the_market(found: re.Match[str]) -> bool:
        """Is this «vale» what the market pays?"""
        return bool(PRESENT.match(found[0])) and bool(
            MARKET_IN.search(found[0]) or MARKET_AFTER.match(text, found.end())
            or MARKET_BEFORE.search(text, max(0, found.start() - 100), found.start()))

    def of_an_asset(found: re.Match[str]) -> bool:
        """Is this room for something the company holds or sells, not for the price of its share?"""
        return bool(ROOM.match(found[0])) and bool(
            OF_ASSET.match(text, found.end())
            or ASSET_HAS.search(text, max(0, found.start() - 100), found.start()))

    said: dict[int, str] = {m.start(): m[0] for m in VERDICT.finditer(text)}
    for pattern in VERB_VERDICTS:
        for m in pattern.finditer(text):
            if not NOT_A_SHARE.search(text, max(0, m.start() - 80), m.start()) and not of_the_market(m):
                said.setdefault(m.start(), m[0])
    for pattern in VALUE_VERDICTS:
        for m in pattern.finditer(text):
            if not of_a_grant(m) and not of_an_asset(m):
                said.setdefault(m.start(), m[0])
    return sorted(said.items())


def check_template(text: str, run: dict[str, Any], result: Delivery) -> None:
    text = as_printed(text)
    titles = sections_of(template_version(run))
    found = [s.title for s in sections(text)]
    wanted = [s for s in titles if s in found]
    for title in titles:
        if title not in found:
            result.add("section_missing", f"the note has no section «{title}» (## N. Title)")
    if [t for t in found if t in titles] != wanted:
        result.add("section_order", "the sections of the template go in its order, 0 «Resumen» to "
                                    f"{len(titles) - 1} «{titles[-1].capitalize()}»")
    # Every table the run has goes in the note, each part of one the engine cut too: the template puts
    # each in its section, and a table that cannot be printed well is a report to Josemi, never a cut.
    tables = run.get("tables", {})
    pasted = {name for _, _, name in table_blocks(text)}
    bases = {table_base(name) for name in tables}
    for name in dict.fromkeys([*run.get("order", []), *tables]):
        if name in tables and name not in pasted:
            result.add("table_missing", f"the note does not carry the table {name} of the run")
    if "interrogation" not in bases:
        result.add("interrogation_not_written", "the run has no section 11: run `valor interrogation` "
                                                "on the record of the interrogation")
    prose = _outside_tables(text)
    keys = {m.key for m in (parse(x[1], x.start(), x.end()) for x in MARKER.finditer(prose))
            if not isinstance(m, str)}
    for key in (*REQUIRED_JUDGEMENTS, *keys_of(run)):
        if key not in keys:
            result.add("judgement_missing", f"the template asks for the judgement {key} "
                                            f"([juicio: {key}=...], «no_lo_se» when there is no evidence)")
    if PLACEHOLDER in prose:
        line = prose[:prose.index(PLACEHOLDER)].count("\n") + 1
        result.add("template_placeholder", f"line {line}: a hole of the template is still there (<<...>>)")
    for number, line in enumerate(prose.split("\n"), start=1):
        if line.lstrip().startswith("|"):
            result.add("hand_table", f"line {number}: a table typed by hand; the tables are the engine's "
                                     "({{valor-table:<name>}})")
            break
    for m in URL.finditer(PASSAGE.sub(lambda m: " " * len(m[0]), prose)):  # the annex prints the passages
        before = prose[max(0, m.start() - 30):m.start()]
        if not (LINK_TARGET.search(before) or "[externa, no verificada:" in before or before.endswith("<")):
            line = prose[:m.start()].count("\n") + 1
            result.add("bare_url", f"line {line}: a bare URL; write it as a link [texto](URL): its digits "
                                   "are not checked and a long one runs off the page")
    stated = QUOTED.sub(lambda m: " " * len(m[0]), prose.replace(NO_VERDICT, " " * len(NO_VERDICT)))
    tight = _tight(stated)
    for at, phrase in _verdicts(tight):
        line = tight.count("\n", 0, at) + 1
        said = " ".join(phrase.split())
        result.add("verdict_in_note", f"line {line}: «{said}» is a recommendation, a price target or a value "
                                      "per share; the note gives none (the decision is Josemi's)")
    summary = next((s for s in sections(text) if s.title == titles[0]), None)
    if summary is None or NO_VERDICT not in summary.body(text):
        result.add("no_verdict_line_missing", f"the summary ends with «{NO_VERDICT}»")
    cited = {split_cita(m[1])[0] for m in CITA.finditer(text)} | {m.document for m in passage_markers(text)}
    entries = judgements_of(run)["restatements"]
    restating = {r["restated_in"] for r in entries if r.get("restated_in")}
    # The engine cannot always say which report restated a figure (a restatement found in the
    # companyfacts alone has neither document): that is said, never a reason to refuse delivery.
    for r in entries:
        if not r.get("restated_in"):
            result.notes.append(f"{r.get('line_item')} {r.get('fiscal_year')}: reexpresada, documento no "
                                "identificado (el motor no sabe qué informe la reexpresó)")
    for restated in sorted(restating - cited):
        result.add("restatement_not_cited", f"{restated} restated figures of the run: cite the note of it "
                                            "that explains the restatement ([cita: <id>, <place>] or "
                                            "[dato: <id>, <place>; «<passage>»])")


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


# The codes of the record's rules that are the delivery's own: the copy the auditors read.
OWN_CODES = ("audited_note_missing", "audited_note_changed")


def _interrogation_holds(note: Path, text: str, run: dict[str, Any], record_file: Path,
                         result: Delivery) -> None:
    """The note as it stands still keeps what the interrogation decided (spec, step 10: «check-note
    passes on the note as it stands after the interrogation»): the record is checked again against the
    note, the copy the auditors read and the run, so a withdrawn claim put back or a correction undone
    after ``valor interrogation`` is seen."""
    try:
        record = load_record(record_file)
    except RecordError as exc:
        result.add(exc.code, str(exc))
        return
    kept = audited_path(note)
    try:
        audited = kept.read_bytes().decode("utf-8").replace("\r\n", "\n") if kept.is_file() else None
    except (OSError, UnicodeDecodeError):
        audited = ""  # unreadable: its hash will not match the record's
    _, problems = check_record(record, run, text, audited, record_file.parent)
    for p in problems:  # the rule of the record it breaks is its ``cause``, by code
        if p.code in OWN_CODES:
            result.add(p.code, f"{p.where}: {p.message}")
        else:
            result.add("interrogation_not_held", f"{p.where}: {p.message}", cause=p.code)


def check_delivery(note: Path, text: str, run_path: Path, run: dict[str, Any],
                   tagged: Callable[[str, int], Decimal | None] | None = None,
                   data_dir: Path | None = None) -> Delivery:
    """Everything a delivered analysis needs, from what the steps left beside the note (``text``: the
    note, read by the command with LF line ends). ``tagged``: the accounts of the store today, which a
    figure read in a picture is tied to; ``data_dir``: the data folder of today."""
    from valor.pdfmap import is_valor_pdf, note_hash_of

    result = Delivery()
    check_template(text, run, result)
    name = NAME.fullmatch(note.stem if note.suffix.lower() == ".md" else note.name)
    if name is None or name["ticker"] != run.get("ticker"):
        result.add("file_name", f"the note is named «<Company> ({run.get('ticker')}) <YYYY-MM-DD>.md»")
    checked = _json(check_path(run_path))
    if not isinstance(checked, dict) or checked.get("ok") is not True:
        result.add("note_not_checked", "check-note has not passed on this run")
    else:
        if checked.get("note_sha256") != note_hash(text):
            result.add("note_changed_since_check", "the note is not the one check-note passed")
        if checked.get("run_sha256") != sha256_file(run_path):
            result.add("run_changed_since_check", "the run is not the one check-note checked the note "
                                                  "against")
        if checked.get("external_unregistered"):
            first = checked["external_unregistered"][0]
            result.add("external_without_tier", "an external figure cites a URL no snapshot of the run "
                       f"holds, so it has no tier: {first} (`valor snapshot` it)")
    for entry in (run.get("judgements") or {}).get("printed_measures", []):
        if entry.get("image"):  # the PDF, the picture, the returns and the arithmetic, again
            company = run.get("ticker") or run.get("company_id") or "<company>"
            for code, message in recheck(entry, tagged, data_dir, company):
                result.add(code, message)
            if tagged is None and entry["image"]["anchor"] is not None:
                result.add("image_anchor_not_checked", f"printed measure {entry['id']} was tied to the "
                           "accounts and there is no database to check the tie against them as they are now")
    written = run.get("interrogation") or {}
    record = record_path(note)
    if written and (not record.is_file() or written.get("record_sha256") != sha256_file(record)):
        result.add("interrogation_changed", "section 11 of the run was not written from the record beside "
                                            "the note as it is: run `valor interrogation` again")
    elif written:
        _interrogation_holds(note, text, run, record, result)
    pdf = note.with_suffix(".pdf") if note.suffix.lower() == ".md" else note.with_name(note.name + ".pdf")
    if not is_valor_pdf(pdf):
        result.add("pdf_missing", f"{pdf.name} is not there: run render-pdf")
        return result
    import pymupdf

    with pymupdf.open(pdf) as doc:
        printed_from = note_hash_of((doc.metadata or {}).get("keywords"))
    if printed_from != note_hash(text):
        result.add("pdf_of_another_note", "the PDF was printed from another version of the note")
    data = pdf.read_bytes()
    verdict = _json(pdf.with_name(pdf.stem + ".pdfcheck.json"))
    if not isinstance(verdict, dict) or verdict.get("ok") is not True \
            or verdict.get("pdf_sha256") != hashlib.sha256(data).hexdigest():
        result.add("pdf_not_checked", "check-pdf has not passed on this PDF")
    for code, message in check_review(read_review(pdf), data, int(verdict.get("pages") or 0)):
        result.add(code, message)
    return result
