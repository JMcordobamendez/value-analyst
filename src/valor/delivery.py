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
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from valor.citations import CITA, split_cita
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
    for m in VERDICT.finditer(stated):
        line = stated[:m.start()].count("\n") + 1
        result.add("verdict_in_note", f"line {line}: «{m[0]}» is a recommendation or a price target; the "
                                      "note gives neither (the decision is Josemi's)")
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


def check_delivery(note: Path, text: str, run_path: Path, run: dict[str, Any]) -> Delivery:
    """Everything a delivered analysis needs, from what the steps left beside the note (``text``: the
    note, read by the command with LF line ends)."""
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
