"""The record of the interrogation (``<note>.interrogation.json``) and its rules (spec, "Interrogation").

Three auditors on three models ask; the analyst answers each question with one of four outcomes; a
neutral judge rules on each answer; a ruling of «no respaldada» gets one more round, and a second one
makes the claim «no lo sé». Every mapping override and every reading of a basis change in the run is a
mandatory question, outside the cap, asked by the auditor whose turn it is. The engine does not ask,
answer or judge: it checks that the record keeps the rules, verifies the evidence each answer names
against the run (a figure of the run, a quotation in the cited place, the saved output of a read-only
command) and computes the outcome of each question from its rounds, so nobody types it. The section
11 of the note is then a table of the engine (``interrogation_tables``), which ``check-note`` compares
byte for byte; that is why the free text of the record carries no figures.

Two more things are checkable, and checked (``valor.verbatim``): that the record holds each auditor's
questions exactly as the auditor wrote them (``evidence/auditor-<id>.json``, taken by ``valor
audit-collect`` from the auditor's own ``valor audit-return``), and that each ruling was given on the
brief the engine built from the record (``valor judge-brief``; the round keeps its hash,
``brief_sha256``). The engine cannot tell whether the analyst wrote an auditor's ``returned.json``
itself: only the traces of the subagents show that.

Records delivered before this change (``valor-interrogation/1``) are not re-checked: the engine refuses
them (``interrogation_old_format``) and the analysis they belong to stands as it was delivered.

The record::

    {"format": "valor-interrogation/2", "audited_note_sha256": "<hash of <note>.audited.md>",
     "judge": {"model": "sonnet"},
     "auditors": [{"id": "A", "model": "sonnet", "thesis": "Two or three sentences."}, ...],
     "questions": [{"id": "q1", "askers": ["A"], "type": "juicio", "anchor": "<text of the note>",
                    "text": "...", "mandatory": null | {"kind": "override", "id": 1},
                    "sources": ["<ids the auditor stored in its own copy>"],
                    "imposed": absent | true,   # a question the analyst was told to record: in no return
                    "withdrawn": null | "<what goes to section 10>",
                    "rounds": [{"outcome": "sostenida", "answer": "...",
                                "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"},
                                             {"kind": "cita", "quote": "...", "source": "<id>",
                                              "locator": "Item 7"},
                                             {"kind": "command", "argv": ["valor", "gaps", "AAPL"],
                                              "output": "evidence/q1.json", "sha256": "<hash>"}],
                                "change": null, "positions": null | {"nota": "...", "contraria": "..."},
                                "verdict": "respaldada", "reason": null,
                                "brief_sha256": "<hash of evidence/judge-<id>-<n>.md>"}]}]}
"""

from __future__ import annotations

import hashlib
import json
import re
import tempfile
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path, PurePosixPath
from typing import Any

from valor.citations import PAGE, Source, SourceProblem, load_text, sources_of, verify
from valor.judgements import MARKER, UNKNOWN, paragraph_bounds
from valor.judgements import parse as parse_marker
from valor.kinds import SPECS
from valor.kinds import spec as kind_spec
from valor.labels import label_es
from valor.metrics.real_estate import ITEMS
from valor.pdf import text as pdf_text
from valor.printed import catalogue, qualifiers_es
from valor.references import PARTS_FIGURES, RefError, candidates, resolve
from valor.report import ABSENT, ABSENT_ITEM, typed_signs_es
from valor.runfile import judgements_of, sha256_file
from valor.sharecount import DILUTED_BASIS
from valor.tablesyntax import table_blocks

FORMAT = "valor-interrogation/2"
OLD_FORMATS = ("valor-interrogation/1",)
AUDITORS = 3
MAX_QUESTIONS = 10  # spec: «at most 10 questions»
MAX_DATO = 2  # spec: «at most 2 of them dato»
MAX_ROUNDS = 2  # spec: «No third round»
THESIS_SENTENCES = (2, 3)  # spec: «in two or three sentences»
MIN_ANCHOR_CHARS = 12  # an anchor shorter than this is found in any note
MIN_WITHDRAWN_WORDS = 4  # and a withdrawal of a word or two in any section 10
TYPES = ("dato", "cita", "juicio", "omision")
OUTCOMES = ("sostenida", "corregida", "disputada", "no_lo_se")
VERDICTS = ("respaldada", "no_respaldada", "disputada")
MANDATORY_KINDS = {"override": "overrides", "basis_reading": "basis_readings",
                   "share_count": "share_counts", "own_cash": "own_cash", "company_kind": "company_kind",
                   "printed_measures": "printed_measures", "group_parts": "group_parts"}
# The printed measures are asked by group, not one by one: the id of the question is the group's place in the
# list of the kind of company (``valor.kinds``), so that removing a figure never moves a turn.
# A question of these holds what it asked (``mandatory.asked``, written by the engine when the auditor
# saves its return): a record or a kind not in it was asked of nobody, and needs a question of its own.
FROZEN = ("company_kind", "printed_measures", "group_parts")
# The numbers a question of each may have: the three groups, the one kind, and the three questions about the
# parts of a sum (spec of the sum of the parts, F), each asked once of all the parts.
NUMBERS = {"company_kind": (1,), "printed_measures": (1, 2, 3), "group_parts": (1, 2, 3)}
# The kinds whose questions list records: two of one item may ask of different ones.
OF_RECORDS = ("printed_measures", "group_parts")
PART_METHODS = {"market": "precio de mercado", "appraised": "tasación",
                "stated": "valor declarado por la empresa", "book": "en libros"}
SHOWN_UNIT = {"money": "{currency}", "fraction": "(fracción)", "shares": "acciones",
              "per_share": "{currency} por acción"}
# The turn of a mandatory question is fixed by the judgement itself, never by its place in a list: removing
# one override (as the interrogation may ask) must not move the turn of the others. The three offsets are
# taken: the later kinds share them, and the turn rotates with the id all the same.
TURN_OFFSET = {"override": 0, "basis_reading": 1, "share_count": 2, "own_cash": 1, "company_kind": 2,
               "printed_measures": 0, "group_parts": 1}
# The commands whose saved output may back an answer: they only read the store.
READ_ONLY = ("find", "accounts", "gaps", "metrics", "graham", "latest", "compare", "report-tables", "status")
# Abbreviations whose full stops end no sentence.
ABBREVIATIONS = re.compile(r"\b(?:EE\. ?UU|p\. ?ej|S\. ?[AL]|a\. ?C|Sr|Sra|Dr|Ud|Uds|vs|aprox)\.",
                           re.IGNORECASE)


def count_sentences(text: str) -> int:
    """The sentences of a text as a reader counts them: a last one without its full stop counts, and
    ``EE. UU.`` or ``p. ej.`` do not end one."""
    plain = ABBREVIATIONS.sub(lambda m: m.group(0).replace(".", ""), text)
    return sum(1 for part in re.split(r"[.!?]+", plain) if part.strip())


# A full stop after one of these ends no sentence for the cut of a printed answer (compared folded).
SHORTENED = frozenset((
    "sr sra srta sres dr dra ud uds vds ej etc vs aprox núm num pág págs pp art cf fig dña prof ing "
    "lic dpto avda st inc ltd corp co mr mrs ms jr cía sta sto gral hnos av pza pl ctra cdad urb "
    "bco bros mt cap vol ed mill máx mín admón depto apdo pdte excmo ilmo mons fco ref intl secc fdez "
    "ltda fdo dir soc arts pres inf"
).split())
# Where a sentence may end: a full stop, a question or an exclamation mark, with what closes behind it.
STOP = re.compile(r"[.!?]+[»”\"')]*(?=\s|$)")
LAST_WORD = re.compile(r"[^\s«»“”\"'()]*$")
# A single quote that opens or closes a quotation: the apostrophe inside a word does neither.
OPENING_QUOTE = re.compile(r"(?<![^\s(\[«“])['‘](?=\w)")
CLOSING_QUOTE = re.compile(r"(?<=[^\s(])['’](?!\w)")
ANSWER_SENTENCES = 2  # spec 2026-12-26: the first two sentences of an answer are printed
SHORT_NAME = 5  # letters of a capitalised word that may be an abbreviation of no list


def _ends_sentence(text: str, stop: re.Match[str], start: int) -> bool:
    """Whether ``stop`` surely ends the sentence that begins at ``start``: not an ellipsis, not an
    abbreviation or an initial, outside every quotation and bracket, and with a capital after it. A short
    capitalised word that does not open its sentence may be an abbreviation: in doubt it does not."""
    if ".." in stop[0]:
        return False
    if stop[0].startswith("."):
        word = LAST_WORD.search(text, 0, stop.start())[0]
        doubled = len(word) == 2 and word.isupper() and word[0] == word[1]  # «EE. UU.», «RR. HH.»
        if "." in word or (len(word) == 1 and word.isalpha()) or doubled or word.casefold() in SHORTENED:
            return False
        opens = not text[start:stop.start() - len(word)].strip(" «“\"'‘(¿¡[—-")
        name = word.lstrip("'‘[¿¡—-")
        if not opens and name[:1].isupper() and len(name) <= SHORT_NAME:
            return False
    so_far = text[:stop.end()]
    if any(so_far.count(a) != so_far.count(b) for a, b in ("«»", "“”", "()", "[]")) \
            or so_far.count('"') % 2 \
            or len(OPENING_QUOTE.findall(so_far)) > len(CLOSING_QUOTE.findall(so_far)):
        return False
    after = text[stop.end():].lstrip().lstrip("«“\"(")
    return after[:1] in ("¿", "¡") or after[:1].isupper()


def first_sentences(text: str, count: int = ANSWER_SENTENCES) -> str:
    """The first ``count`` sentences of ``text`` as one line, or all of it if it has no more. It never cuts
    inside a sentence: where it cannot tell, it keeps more."""
    text = " ".join(text.split())
    found = start = 0
    for stop in STOP.finditer(text):
        if _ends_sentence(text, stop, start):
            found, start = found + 1, stop.end()
            if found == count:
                return text[:start]
    return text


@dataclass(frozen=True)
class Problem:
    code: str
    where: str  # the place in the record: ``questions[q3].rounds[1]``
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "where": self.where, "message": self.message}


class RecordError(Exception):
    """The record cannot be read at all; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _beside(note: Path, suffix: str) -> Path:
    stem = note.stem if note.suffix.lower() == ".md" else note.name
    return note.with_name(stem + suffix)


def record_path(note: Path) -> Path:
    """``Name.md`` -> ``Name.interrogation.json`` (spec: ``<note>.interrogation.json``)."""
    return _beside(note, ".interrogation.json")


def audited_path(note: Path) -> Path:
    """The note as the auditors read it, kept beside it: ``Name.audited.md``."""
    return _beside(note, ".audited.md")


def load_record(path: Path) -> dict[str, Any]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RecordError("interrogation_missing", f"{path} does not exist: write the record of the "
                                                   "interrogation there") from None
    except (OSError, ValueError, RecursionError) as exc:
        raise RecordError("interrogation_record", f"{path} is not readable JSON ({exc})") from None
    if isinstance(record, dict) and record.get("format") in OLD_FORMATS:
        raise RecordError("interrogation_old_format", f"{path} is a record of format {record['format']!r}, "
                          f"written before the engine checked the auditors' words and the briefs of the "
                          f"judges: the engine checks {FORMAT!r} only (an analysis delivered with the old "
                          "one stands as it was delivered)")
    if not isinstance(record, dict) or record.get("format") != FORMAT:
        raise RecordError("interrogation_record", f"{path} is not a record of format {FORMAT!r}")
    return record


def has_figures(text: str) -> bool:
    """Whether a text holds a digit, as the PDF would print it (``²`` and ``①`` are digits too)."""
    return any(c.isdigit() for c in unicodedata.normalize("NFKC", text))


def squash(text: str) -> str:
    """A text compared as the rules compare it: blanks as one space, case folded."""
    return " ".join(text.split()).casefold()


def groups_of(run: dict[str, Any]) -> tuple[str, ...]:
    """The groups the printed measures of this run are asked by: those of the kind of its company."""
    return tuple(group for group, _ in kind_spec((run.get("kind") or {}).get("kind")).groups)


def _ids_of(kind: str, found: list[dict[str, Any]], groups: tuple[str, ...]) -> set[int]:
    """The numbers of the questions the run asks of a kind."""
    if kind == "printed_measures":
        return {groups.index(item["group"]) + 1 for item in found}
    if kind == "group_parts":
        return set(NUMBERS[kind]) if found else set()
    return {item["id"] for item in found}


def mandatory_items(run: dict[str, Any]) -> list[tuple[str, int]]:
    """The judgements of the run that each need their question, in the order they are dealt to the
    auditors: the overrides, the readings, the share counts, the own cash and the kind of company, each by id,
    then the groups that hold a printed measure and, if it has parts of a sum, their three questions."""
    found, groups = judgements_of(run), groups_of(run)
    return [(kind, ident) for kind, key in MANDATORY_KINDS.items()
            for ident in sorted(_ids_of(kind, found[key], groups))]


def _listed(entry: dict[str, Any]) -> str:
    """One record as the judge of its question reads it."""
    unit = SHOWN_UNIT[entry["unit"]].format(currency=entry.get("currency"))
    figure = "sin importe" if entry.get("value") is None else f"{entry['value']} {unit}"
    if entry.get("effect") == "absent":  # in the words of the table
        figure = ABSENT_ITEM if entry.get("measure") in ITEMS else ABSENT
    if entry.get("at_most"):
        figure = f"sin importe propio (no pasa de {entry['at_most']} {unit})"
    pages = ", ".join(map(str, cited_pages(entry)))
    label = entry["label_es"] + (f" de {entry['company']}" if entry.get("company") else "")
    said = "; ".join(filter(None, (qualifiers_es(entry), typed_signs_es(entry))))
    return (f"id {entry['id']}: {label}, {figure}, ejercicio {entry['fiscal_year']}, "
            + (f"{said}, " if said else "") + f"PDF p. {pages}")


def _listed_part(entry: dict[str, Any]) -> str:
    """One part as the judge of its questions reads it."""
    method = PART_METHODS[entry["method"]] + (", valor de la propia empresa" if entry.get("own") else "")
    figure = ("sin valor de fuera" if entry.get("value") is None
              else f"{entry['value']} {entry.get('currency')}")
    pages = ", ".join(map(str, cited_pages(entry)))
    if settled := entry.get("settled_by"):
        pages += f"; segundo PDF p. {settled['page']}"
    return (f"id {entry['id']}: {entry['name']}, {method}, {figure}, ejercicio {entry['fiscal_year']}, "
            f"PDF p. {pages}")


def asked_about(run: dict[str, Any], kind: str, ident: int) -> dict[str, Any] | None:
    """What a mandatory question of a group, of the parts or of the kind asks of this run: the ids of the
    records in force (those of the group, or every part), with a line of each, or the kind and second
    business; ``None`` if the run has nothing to ask."""
    found = judgements_of(run)[MANDATORY_KINDS[kind]]
    if kind == "company_kind":
        return {"asked": _pair(found[0])} if found and ident == 1 else None
    if kind == "group_parts":
        records = sorted(found, key=lambda e: e["id"])
        return ({"asked": [e["id"] for e in records], "listed": [_listed_part(e) for e in records]}
                if records and ident in NUMBERS[kind] else None)
    records = _of_group(found, ident, groups_of(run))
    return {"asked": [e["id"] for e in records], "listed": [_listed(e) for e in records]} if records else None


def _of_group(records: list[dict[str, Any]], ident: int,
              groups: tuple[str, ...]) -> list[dict[str, Any]]:
    return sorted((e for e in records if groups.index(e["group"]) + 1 == ident), key=lambda e: e["id"])


def _whose(entry: dict[str, Any]) -> str:
    """The company a message names beside a record that is of a subsidiary."""
    return f" of {entry['company']}" if entry.get("company") else ""


def _pair(entry: dict[str, Any]) -> dict[str, Any]:
    return {"kind": entry.get("kind"), "also": entry.get("also")}


def turn_of(kind: str, ident: Any) -> int:
    """The auditor (0, 1, 2) whose turn a judgement of the run is: its id, offset by its kind."""
    return (int(ident) - 1 + TURN_OFFSET[kind]) % AUDITORS


def _texts(record: dict[str, Any]):
    """Every free text of the record, with where it is."""
    for a in record.get("auditors", []):
        yield f"auditors[{a.get('id')}].thesis", a.get("thesis")
    for q in record.get("questions", []):
        where = f"questions[{q.get('id')}]"
        yield f"{where}.text", q.get("text")
        yield f"{where}.withdrawn", q.get("withdrawn")
        for n, r in enumerate(q.get("rounds", []), start=1):
            for key in ("answer", "change", "reason"):
                yield f"{where}.rounds[{n}].{key}", r.get(key)
            for key, value in (r.get("positions") or {}).items():
                yield f"{where}.rounds[{n}].positions.{key}", value


def _text_ok(value: Any) -> bool:
    return value is None or isinstance(value, str)


def check_shape(record: Any) -> list[Problem]:
    """Whether every field of the record has the type the rules read it with: lists of objects, texts
    that are texts, ids that are strings. A record of another shape is a problem with its place, never
    an exception of the checks that follow."""
    bad: list[Problem] = []

    def no(where: str, what: str) -> None:
        bad.append(Problem("record_shape", where, f"{what}"))

    if not isinstance(record, dict):
        return [Problem("record_shape", "record", "the record is an object")]
    if not isinstance(record.get("auditors"), list):
        no("auditors", "auditors is a list")
    else:
        for n, a in enumerate(record["auditors"]):
            if not isinstance(a, dict):
                no(f"auditors[{n}]", "an auditor is an object")
                continue
            for key in ("id", "model", "thesis"):
                if not _text_ok(a.get(key)):
                    no(f"auditors[{n}].{key}", f"{key} is a text")
    if not _text_ok(record.get("audited_note_sha256")):
        no("audited_note_sha256", "the hash is a text")
    if record.get("judge") is not None and not isinstance(record["judge"], dict):
        no("judge", "judge is an object")
    questions = record.get("questions")
    if not isinstance(questions, list):
        no("questions", "questions is a list")
        return bad
    for n, q in enumerate(questions):
        where = f"questions[{n}]"
        if not isinstance(q, dict):
            no(where, "a question is an object")
            continue
        where = f"questions[{q.get('id') if isinstance(q.get('id'), str) else n}]"
        for key in ("id", "type", "anchor", "text", "withdrawn"):
            if not _text_ok(q.get(key)):
                no(f"{where}.{key}", f"{key} is a text")
        askers = q.get("askers")
        if not isinstance(askers, list) or not all(isinstance(a, str) for a in askers):
            no(f"{where}.askers", "askers is a list of auditor ids")
        if q.get("imposed") is not None and not isinstance(q["imposed"], bool):
            no(f"{where}.imposed", "imposed is true when the question was imposed on the record")
        item = q.get("mandatory")
        if item is not None:
            ident = item.get("id") if isinstance(item, dict) else None
            if not isinstance(item, dict) or not _text_ok(item.get("kind")) or not (
                    ident is None or (isinstance(ident, int) and not isinstance(ident, bool))):
                no(f"{where}.mandatory", "mandatory is {\"kind\": text, \"id\": whole number}")
            elif not _asked_shape(item):
                no(f"{where}.mandatory", "asked and listed are as the engine wrote them in the return")
        rounds = q.get("rounds")
        if not isinstance(rounds, list):
            no(f"{where}.rounds", "rounds is a list")
            continue
        for m, r in enumerate(rounds, start=1):
            rw = f"{where}.rounds[{m}]"
            if not isinstance(r, dict):
                no(rw, "a round is an object")
                continue
            for key in ("outcome", "verdict", "answer", "change", "reason", "brief_sha256"):
                if not _text_ok(r.get(key)):
                    no(f"{rw}.{key}", f"{key} is a text")
            positions = r.get("positions")
            if positions is not None and not (isinstance(positions, dict)
                                              and all(_text_ok(v) for v in positions.values())):
                no(f"{rw}.positions", "positions is {\"nota\": text, \"contraria\": text}")
            falls = r.get("falls")
            if falls is not None and not (isinstance(falls, list) and all(type(i) is int for i in falls)):
                no(f"{rw}.falls", "falls is a list of the ids of printed measures")
            evidence = r.get("evidence")
            if evidence is not None and not (isinstance(evidence, list)
                                             and all(isinstance(e, dict) for e in evidence)):
                no(f"{rw}.evidence", "evidence is a list of objects")
    return bad


def _asked_shape(item: dict[str, Any]) -> bool:
    asked, listed = item.get("asked"), item.get("listed")
    if listed is not None and not (isinstance(listed, list) and all(isinstance(x, str) for x in listed)):
        return False
    if asked is None:
        return True
    if item.get("kind") == "company_kind":
        return isinstance(asked, dict) and isinstance(asked.get("kind"), str) and _text_ok(asked.get("also"))
    return isinstance(asked, list) and all(type(i) is int for i in asked)


def _falls(question: dict[str, Any]) -> set[int]:
    """The printed measures the judge said do not stand, in any round of the question: a later round does not
    bring one back."""
    return {i for r in question.get("rounds", []) if r.get("verdict") == "no_respaldada"
            for i in r.get("falls") or []}


def _overlap(kind: str, questions: list[dict[str, Any]]) -> bool:
    """Whether two questions of one judgement ask the same: only those of a group or of the kind may be more
    than one, each asking what no other asked."""
    if len(questions) == 1:
        return False
    if kind in OF_RECORDS:
        ids = [i for q in questions for i in q["mandatory"]["asked"]]
    elif kind == "company_kind":
        ids = [tuple(sorted(q["mandatory"]["asked"].items(), key=str)) for q in questions]
    else:
        return True
    return len(set(ids)) != len(ids)


def _not_asked(run: dict[str, Any], item: tuple[str, int], questions: list[dict[str, Any]], auditor: str,
               where: str) -> list[Problem]:
    """What the run has of a group or of the parts, or the kind it says, that no question of it asked:
    recorded or answered after the panel."""
    kind, ident = item
    found = judgements_of(run)[MANDATORY_KINDS[kind]]
    way = (f"make a copy with `valor audit-copy ... --follow-up`, give auditor {auditor} the mandatory "
           f"question {kind} {ident}, collect its return, add the question to the record and answer it")
    if kind == "company_kind":
        now = _pair(found[0])
        if any(q["mandatory"]["asked"] == now for q in questions):
            return []
        return [Problem("company_kind_not_asked", where,
                        f"no auditor was asked about the kind the run says ({now['kind']}, "
                        f"{now['also']}): {way}")]
    records = found if kind == "group_parts" else _of_group(found, ident, groups_of(run))
    code, noun = (("group_part_not_asked", "part") if kind == "group_parts"
                  else ("printed_measure_not_asked", "printed measure"))
    seen = {i for q in questions for i in q["mandatory"]["asked"]}
    return [Problem(code, where, f"no auditor was asked about {noun} {e['id']}{_whose(e)}: {way}")
            for e in records if e["id"] not in seen]


def check_structure(record: dict[str, Any], run: dict[str, Any], audited: str | None) -> list[Problem]:
    """The shape of the record: three auditors on three models with their thesis; questions with an id,
    a type, their askers and an anchor in the note the auditors read; the caps of each auditor; one
    mandatory question for each judgement of the run, asked by the auditor whose turn it is; no figure
    in a free text."""
    if shape := check_shape(record):
        return shape
    out: list[Problem] = []
    auditors = record.get("auditors")
    if not isinstance(auditors, list) or len(auditors) != AUDITORS:
        return [Problem("auditors_count", "auditors",
                        f"the record has {AUDITORS} auditors, each on its model")]
    ids = [a.get("id") for a in auditors]
    if len(set(ids)) != AUDITORS or not all(isinstance(i, str) and i for i in ids):
        out.append(Problem("auditor_id", "auditors", "each auditor has an id of its own"))
    models = [a.get("model") for a in auditors]
    if len(set(models)) != AUDITORS or not all(isinstance(m, str) and m for m in models):
        out.append(Problem("auditor_models", "auditors", "the three auditors run on three different models"))
    judge = record.get("judge")
    if not isinstance(judge, dict) or not isinstance(judge.get("model"), str) or not judge["model"]:
        out.append(Problem("judge_model", "judge", "the record names the model of the judge: "
                                                   "{\"judge\": {\"model\": \"sonnet\"}}"))
    for a in auditors:
        thesis = a.get("thesis") or ""
        low, high = THESIS_SENTENCES
        if not low <= count_sentences(thesis) <= high:
            out.append(Problem("thesis_length", f"auditors[{a.get('id')}].thesis",
                               f"the contrary thesis is {low} or {high} sentences"))
    if audited is None:
        out.append(Problem("audited_note_missing", "audited_note_sha256",
                           "the note the auditors read is not kept beside the note"))
    elif record.get("audited_note_sha256") != hashlib.sha256(audited.encode("utf-8")).hexdigest():
        out.append(Problem("audited_note_changed", "audited_note_sha256",
                           "the kept copy is not the note the auditors read (its hash differs)"))
    questions = record.get("questions")
    if not isinstance(questions, list):
        return [*out, Problem("questions", "questions", "the record has a list of questions")]
    seen: set[str] = set()
    asked: Counter[tuple[str, str]] = Counter()
    mandatory: dict[tuple[str, int], list[dict[str, Any]]] = {}
    squashed = squash(audited) if audited is not None else None
    present = set(mandatory_items(run)) | _counts_of_fallen_shares(record, run)
    for q in questions:
        where = f"questions[{q.get('id')}]"
        if not isinstance(q.get("id"), str) or not q["id"] or q["id"] in seen:
            out.append(Problem("question_id", where, "each question has an id of its own"))
        seen.add(str(q.get("id")))
        if q.get("type") not in TYPES:
            out.append(Problem("question_type", where, f"the type is one of {', '.join(TYPES)}"))
        askers = q.get("askers")
        if (not isinstance(askers, list) or not askers or not set(askers) <= set(ids)
                or len(set(askers)) != len(askers)):
            out.append(Problem("question_askers", where,
                               "a question names, once each, the auditors who asked it"))
            askers = []
        if not (q.get("text") or "").strip():
            out.append(Problem("question_text", where, "a question has its text"))
        anchor = q.get("anchor") or ""
        if not isinstance(anchor, str) or len(squash(anchor)) < MIN_ANCHOR_CHARS:
            out.append(Problem("anchor_too_short", where,
                               f"an anchor has {MIN_ANCHOR_CHARS} characters at least: a sentence, a figure "
                               "with its unit or a cell"))
        elif squashed is not None and squash(anchor) not in squashed:
            out.append(Problem("anchor_not_in_note", where, "the anchor is a sentence, figure or cell "
                                                            "of the note the auditors read, as it is there"))
        found_sources = q.get("sources", [])
        if not isinstance(found_sources, list) or not all(isinstance(x, str) for x in found_sources):
            out.append(Problem("question_sources", where, "the sources of a question are a list of the ids "
                                                          "the auditor stored in its copy"))
        if not isinstance(q.get("rounds"), list) or not q["rounds"]:
            out.append(Problem("rounds_missing", where, "a question has the analyst's answer"))
        elif len(q["rounds"]) > MAX_ROUNDS:
            out.append(Problem("too_many_rounds", where, f"there are {MAX_ROUNDS} rounds at most"))
        item = q.get("mandatory")
        if item is None:
            for a in askers:
                asked[(a, "all")] += 1
                asked[(a, q.get("type"))] += 1
        elif not isinstance(item, dict) or item.get("kind") not in MANDATORY_KINDS or (
                item["kind"] in FROZEN and item.get("id") not in NUMBERS[item["kind"]]):
            out.append(Problem("mandatory_unknown", where, "a mandatory question is about one of "
                                                           + ", ".join(MANDATORY_KINDS)
                                                           + ": {\"kind\": ..., \"id\": ...}; the kind of "
                                                           "company is 1, and the groups and the parts "
                                                           "are 1, 2 and 3"))
        elif item["kind"] in FROZEN and not item.get("asked"):
            out.append(Problem("mandatory_unasked", where,
                               "a question of the kind of company, of a group or of the parts holds what was "
                               "asked: copy its mandatory from evidence/, as `valor audit-return` wrote it"))
        else:
            mandatory.setdefault((item["kind"], item.get("id")), []).append(q)
            # Gone from the run: not a way round the cap, unless it ended «no lo sé» (that is why the
            # judgement was removed, and the analyst cannot drop the question to fit the cap).
            # The shape was checked above, so ``final_outcome`` reads rounds of the right type (a question
            # with no rounds has no outcome, and counts).
            # A question that holds what it asked was returned by its auditor: it is outside the cap.
            if item["kind"] not in FROZEN and (item["kind"], item.get("id")) not in present \
                    and final_outcome(q)[0] != "no_lo_se":
                for a in askers:
                    asked[(a, "all")] += 1
                    asked[(a, q.get("type"))] += 1
    for a in ids:
        if asked[(a, "all")] > MAX_QUESTIONS:
            out.append(Problem("too_many_questions", f"auditors[{a}]",
                               f"{asked[(a, 'all')]} questions besides the mandatory ones; at most "
                               f"{MAX_QUESTIONS}"))
        if asked[(a, "dato")] > MAX_DATO:
            out.append(Problem("too_many_dato", f"auditors[{a}]",
                               f"{asked[(a, 'dato')]} questions of type dato; at most {MAX_DATO}"))
    for item in mandatory_items(run):
        turn = turn_of(*item)
        found = mandatory.get(item, [])
        where = f"mandatory[{item[0]} {item[1]}]"
        if not found:
            out.append(Problem("mandatory_missing", where,
                               f"the {item[0]} {item[1]} of the run has no question"))
            continue
        if _overlap(item[0], found):
            out.append(Problem("mandatory_duplicate", where,
                               f"the {item[0]} {item[1]} has more than one question"))
        elif any(q.get("askers") != [ids[turn]] for q in found):
            out.append(Problem("mandatory_asker", where, f"it is the turn of auditor {ids[turn]} (the "
                                                         "turn of a judgement is fixed by its id)"))
        if item[0] in FROZEN:
            out.extend(_not_asked(run, item, found, ids[turn], where))
    for where, text in _texts(record):
        if isinstance(text, str) and has_figures(text):
            out.append(Problem("digits_in_text", where, "a free text of the record carries no figures: "
                                                        "the figure goes in the evidence (kind valor)"))
    return out


# ---- the answers: evidence, rounds and the outcome (Task 8) ------------------------------------------


def cited_pages(entry: dict[str, Any]) -> list[Any]:
    """The pages of the PDF a judgement of the run stands on: the one of an own cash, the one or two of a
    share count, every one of a printed measure (its figure or parts, what happened after the close and the
    definition) and every one of a part of a sum in its own report (its figures and passages; not the
    ``issued`` that a second document settles)."""
    if isinstance(entry.get("figures"), dict):
        other = {"issued"} if entry.get("settled_by") else set()
        pages = [p.get("page") for role, p in entry["figures"].items() if role not in other]
        pages += [entry.get("definition_page"), entry.get("other_class_page"),
                  entry.get("created_by_group_page")]
        found = [page for page in pages if page is not None]
        return sorted(set(found)) if all(type(page) is int for page in found) else found
    if not isinstance(entry.get("printed"), list):  # a count or an own cash keeps its figure there
        treasury = entry.get("treasury_page")  # a share count's, when its two figures are on two pages
        return [entry.get("pdf_page"), *([treasury] if treasury is not None else [])]
    later = entry.get("later") or {}
    pages = [*(part.get("page") for part in entry["printed"]), later.get("page"), later.get("quote_page"),
             entry.get("definition_page")]
    found = [page for page in pages if page is not None]
    return sorted(set(found)) if all(type(page) is int for page in found) else found


# The passages a part stands on that may be in another PDF than its report, and what heads each in its source.
OTHER_PDFS = {"settled_by": "second PDF p.", "lender_passage": "lender passage, p."}


def page_source_text(pdf: Path, entry: dict[str, Any]) -> str:
    """The text a judgement's source holds: its page, or each of its pages under its number; a part also
    holds the page of the document that settles its number of shares and that of the answer about lenders.
    ``OSError`` if one of those other documents is gone or is not the recorded one."""
    part = isinstance(entry.get("figures"), dict)
    if len(cited_pages(entry)) == 1 and not isinstance(entry.get("printed"), list) and not part:
        return pdf_text.page_text(pdf, entry.get("pdf_page"))
    texts = [f"[PDF p. {page}]\n{pdf_text.page_text(pdf, page)}" for page in cited_pages(entry)]
    for key, head in OTHER_PDFS.items():
        if part and (cited := entry.get(key)):
            other = Path(str(cited.get("pdf_path") or ""))
            if sha256_file(other) != cited.get("pdf_sha256"):
                raise OSError(f"the PDF of {key} is not the one the record was made from")
            texts.append(f"[{head} {cited['page']}]\n{pdf_text.page_text(other, cited['page'])}")
    return "\n".join(texts)


# The pages a judgement cites, as sources an answer may quote: the name of the source is the prefix and the id
# (``share-count-1``, ``own-cash-1``, ``printed-measure-1``), and the value is where the run lists those
# judgements.
PAGE_SOURCES = {"share-count": "share_counts", "own-cash": "own_cash",
                "printed-measure": "printed_measures", "group-part": "group_parts"}


PAGE_MARK = re.compile(r"^\[PDF p\. (\d+)\]\n", re.M)  # before each page in a text of ``page_source_text``
# before the page of another document of a part, which is a page of its own PDF and none of the report
OTHER_MARK = re.compile("^\\[(?:" + "|".join(map(re.escape, OTHER_PDFS.values())) + ") \\d+\\]\n", re.M)


def _paged(source: Source, entry: dict[str, Any], cache: dict) -> Source:
    """A judgement's source where ``p. N`` finds the pages it holds: page N of the PDF as the N-th of the
    text, the others empty."""
    try:
        text = load_text(source)
    except SourceProblem:
        return source  # verify says why
    parts = PAGE_MARK.split(OTHER_MARK.split(text)[0])
    held = {int(n): page for n, page in zip(parts[1::2], parts[2::2], strict=True)}
    held = held or {cited_pages(entry)[0]: text}  # a text of one page has no number written
    path = Path(cache["_scratch"]) / f"{source.id}-paged.txt"
    breaks = "\f" * (max(held) == 1)  # a text with no page break would have no page 1 to cite
    path.write_text("\f".join(held.get(n, "") for n in range(1, max(held) + 1)) + breaks, encoding="utf-8")
    return Source(source.id, "web", str(path), sha256_file(path))


def _judgement_page(run: dict[str, Any], ident: str, cache: dict, locator: str = "") -> Source | None:
    """The pages a judgement of the run cites, as a source an answer may quote: ``share-count-<id>``,
    ``own-cash-<id>``, ``printed-measure-<id>`` or ``group-part-<id>``. In the audit copy the entry has the
    text of the page (``text_path``); in the analyst's run it has the PDF, whose page is read here, once, into
    a file of the folder the cache keeps. ``None`` if the run has no such judgement. A page that cannot be
    read gives a source with no text, which verify refuses by its code."""
    judged = judgements_of(run)
    entry = next((c for prefix, key in PAGE_SOURCES.items() for c in judged[key]
                  if type(c.get("id")) is int and ident == f"{prefix}-{c['id']}"), None)
    if entry is None:
        return None
    source = _page_source(entry, ident, cache)
    return _paged(source, entry, cache) if PAGE.fullmatch(locator) else source


def _page_source(entry: dict[str, Any], ident: str, cache: dict) -> Source:
    if entry.get("text_path"):
        return Source(ident, "web", entry["text_path"], entry.get("text_sha256"))

    key = ("judgement-page", ident)
    if key not in cache:
        pdf = Path(str(entry.get("pdf_path") or ""))
        # a PDF that is gone or is not the recorded one is the source itself: verify then says «changed» or
        # «cannot be read», as it does of a document, and not that the run has no text
        cache[key] = Source(ident, "web", str(pdf) if entry.get("pdf_path") else None,
                            entry.get("pdf_sha256"))
        try:
            if sha256_file(pdf) == entry.get("pdf_sha256"):
                path = Path(cache["_scratch"]) / f"{ident}.txt"
                try:
                    text = page_source_text(pdf, entry)
                except pdf_text.TextError:  # a page the PDF does not have holds no quotation
                    text = ""
                except OSError:  # another document of a part is gone: no text, never the raw first PDF
                    cache[key] = Source(ident, "web", None, None)
                    return cache[key]
                path.write_text(text, encoding="utf-8")
                cache[key] = Source(ident, "web", str(path), sha256_file(path))
        except OSError:
            pass
    return cache[key]


def _evidence_problem(item: Any, run: dict[str, Any], folder: Path, cache: dict, removed: bool = False,
                      asked_parts: frozenset[int] = frozenset(),
                      asked_measures: frozenset[int] = frozenset()) -> str | None:
    """What is wrong with one piece of evidence, or ``None`` if the run backs it. With ``removed``, a record
    that is no longer in the run backs it too: its page and its figure. A part that is no longer in the table
    backs its page, and the figures of the table, when the panel saw it (``asked_parts``); so does a figure
    a table did print and no longer does (``_left_the_table``)."""
    if not isinstance(item, dict):
        return "a piece of evidence is an object with its kind"
    kind = item.get("kind")
    gone_parts = [e for e in run.get("removed_group_parts", []) if e.get("id") in asked_parts]
    if kind == "valor":
        ref = str(item.get("ref"))
        try:
            resolve(run["references"], ref, item.get("year"))
        except RefError as exc:
            if removed and any(ref == f"printed.{e.get('measure')}"
                               and str(e.get("fiscal_year")) == str(item.get("year"))
                               for e in run.get("removed_measures", []) if not e.get("company")):
                return None
            # the parts that fell took the table and its figures with them: the answers already judged stand
            name = ref.removeprefix("parts.")
            if (item.get("year") is None and name in PARTS_FIGURES
                    and _left_the_table(run, name, bool(gone_parts), asked_measures)):
                return None
            return f"the figure {item.get('ref')!r}: {exc}"
        return None
    if kind == "cita":
        source = sources_of(run).get(str(item.get("source")))
        place = str(item.get("locator") or "").strip()
        if source is None:
            source = _judgement_page(run, str(item.get("source")), cache, place)
        if source is None and removed:
            gone = {"judgements": {"printed_measures": run.get("removed_measures", [])}}
            source = _judgement_page(gone, str(item.get("source")),
                                     cache.setdefault("_removed", {"_scratch": cache["_scratch"]}), place)
        if source is None and gone_parts:
            gone = {"judgements": {"group_parts": gone_parts}}
            source = _judgement_page(gone, str(item.get("source")),
                                     cache.setdefault("_removed_parts",
                                     {"_scratch": cache["_scratch"]}), place)
        if source is None:
            return f"{item.get('source')!r} is neither a document nor a snapshot of this run"
        problem = verify(str(item.get("quote") or ""), source, str(item.get("locator") or ""), cache)
        return None if problem is None else f"{problem[0]}: {problem[1]}"
    if kind == "command":
        argv = item.get("argv")
        if not (isinstance(argv, list) and len(argv) >= 2 and argv[0] == "valor" and argv[1] in READ_ONLY
                and not any(isinstance(a, str) and a.startswith("--r") for a in argv)):
            return f"the command is a read-only one of valor ({', '.join(READ_ONLY)}), without --run"
        output = PurePosixPath(str(item.get("output") or ""))
        if output.is_absolute() or ".." in output.parts or not output.parts:
            return "the output is a file beside the record (a relative path inside its folder)"
        path = folder / output
        try:
            if not path.resolve().is_relative_to(folder.resolve()):
                return "the output is a file beside the record (a relative path inside its folder)"
            data = path.read_bytes()
            json.loads(data)
        except (OSError, ValueError, RecursionError):
            return f"{output} is not a saved JSON output beside the record"
        if hashlib.sha256(data).hexdigest() != item.get("sha256"):
            return f"{output} is not the output the answer saved (its hash differs)"
        return None
    return f"{kind!r} is not a kind of evidence: valor, cita or command"


def _left_the_table(run: dict[str, Any], name: str, parts_gone: bool,
                    asked_measures: frozenset[int]) -> bool:
    """Whether the figure ``name`` of the parts may be one an earlier table printed and a removal took: that
    of a part the panel saw, or of a debt or a lease it was asked about, of the company or of a subsidiary.
    The run says which figures its tables have printed; one that does not say is that of a run which never
    had a table, where only the parts that are gone can tell."""
    shown = run.get("parts_shown")
    if shown is None:
        return parts_gone
    fallen = any(e.get("id") in asked_measures and e.get("measure") in ("total_debt", "total_leases")
                 for e in run.get("removed_measures", []))
    return name in shown and (parts_gone or fallen)


def check_answers(record: dict[str, Any], run: dict[str, Any], folder: Path) -> list[Problem]:
    """Each round of each question: an outcome, the evidence it needs (backed by the run), the judge's
    ruling where there is one to give, and a second round only after a «no respaldada»."""
    if shape := check_shape(record):
        return shape
    with tempfile.TemporaryDirectory(prefix="valor-answers-") as scratch:  # the pages of share counts
        return _check_answers(record, run, folder, {"_scratch": scratch})


def _asked(record: dict[str, Any], kind: str) -> frozenset[int]:
    """The records some question of ``kind`` asked: those the panel saw."""
    return frozenset(i for q in record.get("questions", [])
                     if isinstance(q.get("mandatory"), dict) and q["mandatory"].get("kind") == kind
                     for i in q["mandatory"].get("asked") or [])


def _check_answers(record: dict[str, Any], run: dict[str, Any], folder: Path, cache: dict) -> list[Problem]:
    out: list[Problem] = []
    asked_parts, asked_measures = _asked(record, "group_parts"), _asked(record, "printed_measures")
    for q in record.get("questions", []):
        rounds = q.get("rounds") if isinstance(q.get("rounds"), list) else []  # their number: the shape
        for n, r in enumerate(rounds, start=1):
            where = f"questions[{q.get('id')}].rounds[{n}]"
            if not isinstance(r, dict):
                out.append(Problem("round", where, "a round is an object"))
                continue
            outcome, verdict = r.get("outcome"), r.get("verdict")
            if outcome not in OUTCOMES:
                out.append(Problem("outcome_unknown", where, f"the outcome is one of {', '.join(OUTCOMES)}"))
                continue
            evidence = r.get("evidence") or []
            if outcome in ("sostenida", "disputada") and not evidence:
                out.append(Problem("evidence_missing", where,
                                   f"«{outcome}» is backed by a figure of the run, a checked quotation or "
                                   "a saved command output"))
            # Only the last answer of a claim that stays must stand on what is in force: an earlier round
            # was judged, and a withdrawn claim stands on nothing.
            removed = n < len(rounds) or (outcome == "no_lo_se"
                                          or rounds[-1].get("verdict") == "no_respaldada")
            for item in evidence:
                if why := _evidence_problem(item, run, folder, cache, removed, asked_parts, asked_measures):
                    out.append(Problem("evidence_not_backed", where, why))
            if outcome == "corregida" and not (r.get("change") or "").strip():
                out.append(Problem("change_missing", where, "a correction names the change made to the note"))
            if outcome != "corregida" and (r.get("change") or "").strip():
                out.append(Problem("change_not_allowed", where,
                                   "only a correction has a change: no judge reads the change of any other "
                                   "answer"))
            positions = r.get("positions") or {}
            if (outcome == "disputada" or verdict == "disputada") and not (
                    (positions.get("nota") or "").strip() and (positions.get("contraria") or "").strip()):
                out.append(Problem("positions_missing", where,
                                   "a disputed claim keeps both positions side by side: positions.nota and "
                                   "positions.contraria"))
            if outcome == "no_lo_se":
                if verdict is not None:
                    out.append(Problem("verdict_not_allowed", where, "«no lo sé» withdraws the claim: there "
                                                                     "is nothing for the judge to rule on"))
            elif verdict not in VERDICTS:
                out.append(Problem("verdict_missing", where, f"the judge rules {', '.join(VERDICTS)}"))
            if verdict == "no_respaldada" and not (r.get("reason") or "").strip():
                out.append(Problem("reason_missing", where, "«no respaldada» says why"))
            out.extend(_fallen_problems(q.get("mandatory"), r, where))
            if n < len(rounds) and verdict != "no_respaldada":
                out.append(Problem("second_round_not_allowed", where,
                                   "a round follows only a «no respaldada»"))
        if rounds and isinstance(rounds[-1], dict) and rounds[-1].get("verdict") == "no_respaldada" \
                and len(rounds) < MAX_ROUNDS:
            out.append(Problem("second_round_missing", f"questions[{q.get('id')}]",
                               "a «no respaldada» answer gets one more round"))
    return out


def _has_falls(item: Any) -> bool:
    """A group of printed measures, or the first question of the parts: the judge names those that fail."""
    return isinstance(item, dict) and (item.get("kind") == "printed_measures"
                                       or (item.get("kind") == "group_parts" and item.get("id") == 1))


def _fallen_problems(item: Any, r: dict[str, Any], where: str) -> list[Problem]:
    """A «no respaldada» on a group of printed measures, or on the first question of the parts, names those
    that fall, by the id of each, as the judge returned them; no other round does. Each is one the question
    asked."""
    falls = r.get("falls")
    if not (_has_falls(item) and r.get("verdict") == "no_respaldada"):
        return [] if falls is None else [Problem(
            "falls_not_allowed", where, "only a «no respaldada» on a group of printed measures or on the "
                                        "first question of the parts has falls")]
    if falls is None:  # an empty list says that nothing fails: it is the answer that does not do
        return [Problem("falls_missing", where, "«no respaldada» lists the ids of those that fail (falls), "
                                                "[] if none does, on a group of printed measures or on the "
                                                "first question of the parts")]
    return [Problem("fallen_measure_unknown", where, f"{i} is no record this question asked")
            for i in falls if i not in (item.get("asked") or [])]


def final_outcome(question: dict[str, Any]) -> tuple[str | None, str | None]:
    """``(outcome, verdict)`` of a question whose rounds keep the rules: never typed, always computed.
    A withdrawn claim is «no lo sé» (no ruling); a «no respaldada» on the last round makes it «no lo
    sé»; a «disputada» ruling keeps it disputed, whatever the analyst answered (the judge cannot make
    a disputed claim «no lo sé»); a «respaldada» keeps the analyst's outcome."""
    if not question.get("rounds"):
        return None, None
    last = question["rounds"][-1]
    if last.get("outcome") == "no_lo_se":
        return "no_lo_se", None
    if last.get("verdict") == "no_respaldada":
        return "no_lo_se", "no_respaldada"
    if last.get("verdict") == "disputada":
        return "disputada", "disputada"
    return last.get("outcome"), last.get("verdict")


def _moot(question: dict[str, Any], run: dict[str, Any]) -> bool:
    """Whether a question about a judgement the run no longer has stands however it ended: the kind was
    answered again (or left to the rule); nothing it asked of a group is in force (a group that is not in the
    run has none of its records)."""
    item = question["mandatory"]
    return item.get("kind") == "company_kind" or bool(item.get("kind") in OF_RECORDS and item.get("asked"))


def _counts_of_fallen_shares(record: dict[str, Any], run: dict[str, Any]) -> set[tuple[str, int]]:
    """The share counts gone from the run whose question stands however it ended: each was checked against
    the recorded diluted shares of a year, and the judge said that figure does not stand, so both were
    removed."""
    fallen = {i for q in record["questions"] if isinstance(q.get("mandatory"), dict)  # parts: other ids
              and q["mandatory"].get("kind") == "printed_measures" for i in _falls(q)}
    years = {m.get("fiscal_year") for m in run.get("removed_measures", [])
             if m.get("measure") == "diluted_shares" and m.get("id") in fallen}
    return {("share_count", c["id"]) for c in run.get("removed_share_counts", [])
            if c["cross_check"]["basis"] == DILUTED_BASIS and c["cross_check"]["fiscal_year"] in years}


def check_finals(record: dict[str, Any], run: dict[str, Any]) -> tuple[dict[str, tuple[str, str | None]],
                                                                       list[Problem]]:
    """The outcome of every question, and what the outcomes require: a withdrawn claim names what goes
    to section 10; a mandatory question about a judgement that is no longer in the run stands only if
    it ended «no lo sé» (that is why it was removed)."""
    if shape := check_shape(record):
        return {}, shape
    finals = {q.get("id"): final_outcome(q) for q in record["questions"]}
    present = set(mandatory_items(run)) | _counts_of_fallen_shares(record, run)
    out = []
    for q in record["questions"]:
        where = f"questions[{q.get('id')}]"
        words = len((q.get("withdrawn") or "").split())
        if finals[q.get("id")][0] == "no_lo_se" and words < MIN_WITHDRAWN_WORDS:
            out.append(Problem("withdrawn_missing", where, "a claim that ends «no lo sé» says what moves to "
                                                           f"section 10 «Lo que no sé» (withdrawn, "
                                                           f"{MIN_WITHDRAWN_WORDS} words at least)"))
        item = q.get("mandatory")
        key = (item.get("kind"), item.get("id")) if item else None
        if item and key not in present and finals[q.get("id")][0] != "no_lo_se" and not _moot(q, run):
            out.append(Problem("mandatory_question_stale", where,
                               f"the {key[0]} {key[1]} is not in the run, and the question did not end "
                               "«no lo sé»"))
    return finals, out


# ---- section 11 as a table of the engine, and the whole check (Task 9) ------------------------------

TABLE = "interrogation"
SHOWN_OUTCOME = {"sostenida": "sostenida", "corregida": "corregida", "disputada": "disputada",
                 "no_lo_se": "no lo sé"}
SHOWN_VERDICT = {"respaldada": "respaldada", "no_respaldada": "no respaldada", "disputada": "disputada",
                 None: "— (sin juez: retirada)"}
SHOWN_TYPE = {"dato": "dato", "cita": "cita", "juicio": "juicio", "omision": "omisión"}
# What section 11 calls the judgement of a mandatory question: no word of the tool, no number of a record.
SHOWN_KIND = {"override": "clasificación de una partida de las cuentas",
              "basis_reading": "lectura de las cuentas", "share_count": "número de acciones",
              "own_cash": "caja propia", "company_kind": "tipo de empresa",
              "printed_measures": "cifras del informe", "group_parts": "las partes"}
# And what it is about, from the entry of the run: each part is said when the entry holds what it names.
ABOUT = {"override": ("{line_of}", "{from} a {to}"),
         "basis_reading": ("{event_name}", "{name}", "desde el ejercicio {first_fiscal_year}"),
         "share_count": ("a fecha {as_of}",), "own_cash": ("ejercicio {fiscal_year}",)}
SHOWN_EVENT = {"asc606": "ASC 606", "ifrs15": "NIIF 15", "ifrs9": "NIIF 9",
               "perimeter": "cambio de perímetro"}
SHOWN_GROUP = {group: shown for spec in SPECS.values() for group, shown in spec.groups}
REMOVE_COMMAND = {"override": "valor override remove", "basis_reading": "valor basis-reading remove",
                  "share_count": "valor share-count remove", "own_cash": "valor own-cash <company> remove",
                  "company_kind": "valor fetch <company> --kind auto",
                  "printed_measures": "valor printed-measure <company> remove",
                  "group_parts": "valor group-part <company> remove"}
NOT_REMOVED = {"override": "override_not_removed", "basis_reading": "basis_reading_not_removed",
               "share_count": "share_count_not_removed", "own_cash": "own_cash_not_removed",
               "company_kind": "company_kind_not_removed",
               "printed_measures": "printed_measure_not_removed", "group_parts": "group_part_not_removed"}
# The kinds whose removal changes what the next run calculates, not the facts a fetch stores.
NO_FETCH = ("share_count", "own_cash")
# The characters of a cell per printed line, for the lines of the table (``report.row_lines``). The table
# is printed on portrait pages at 8 pt, where the question column holds 62 to 73 characters a line
# (measured on the five pages of the Golar LNG interrogation: 559 characters in 9 lines, 493 in 7, 1173
# in about 16). The estimate takes 50, so it errs high: the 28 rows and 48 closing lines of that note come
# to 414 lines (the 7 pt notes counted as 8 pt lines, at 110 characters), where the pages hold about 300
# (four full portrait pages of about 68 lines, and a dozen lines more). With 30, as before, it said 602.
# A shorter question next to a long list of askers may take more lines than this says: check-pdf catches it.
INTERROGATION_WRAP = 50
# The lines a part of the table may take (``report.paged``). BLOCK_BUDGET is a landscape page at 7 pt; this
# table is printed on portrait pages at 8 pt, which hold about 68 lines (measured on the Golar LNG pages:
# a page of rows 6 to 14 is about 67 lines). The estimate is high for long questions (414 lines against
# about 300 real, +38%) but not for short ones: tests/test_interrogation_pdf.py prints 30 short questions
# of one to three askers, and the parts stop fitting a page at a budget of 66 (64 still fits). 56 leaves
# a margin of 12% on that worst case. The same holds with the printed answers (2026-12-26): 26 questions with
# answers of 60 to 110 words, printed as tables of their own, split none.
INTERROGATION_BUDGET = 56
SENTENCE_END = re.compile(r"[.!?]\s+")


# The words section 11 says an evidence in: never an id, a hash or a command (spec 2026-12-26, B1).
NO_LABEL = "cifra del motor"
ENGINE_QUERY = "consulta del motor guardada con el informe"
STATISTICS = {"stdev": "desviación típica", "min": "mínimo", "max": "máximo"}
GRAHAM_COUNTS = {"passed": "Criterios de Graham cumplidos", "covered": "Criterios de Graham evaluados",
                 "failed": "Criterios de Graham incumplidos", "unknown": "Criterios de Graham sin dato",
                 "of": "Criterios de Graham", "not_applicable": "Criterios de Graham no aplicables"}
PERIODS = {"quarter": "último trimestre", "ytd": "acumulado del año"}
SIDES = {"current": "actual", "prior": "año anterior", "change": "variación"}
LAST_TWELVE = "(últimos doce meses)"
CITED_PAGES = {"share-count": "la página citada para el recuento de acciones",
               "own-cash": "la página citada para la caja propia",
               "printed-measure": "la página citada para una cifra del informe",
               "group-part": "la página citada para una parte"}


def _printed_text(text: str) -> str:
    """Free text of the record as section 11 prints it: one line that opens no Markdown and reads as no mark,
    citation or passage of the note."""
    from valor.report import cell_text

    shown = "".join(c for c in " ".join(text.split()) if unicodedata.category(c) not in ("Cc", "Cf"))
    shown = shown.translate(str.maketrans("[]<>⟦⟧", "()‹›()"))
    return cell_text(re.sub(r"([\\*_`])", r"\\\1", shown))


def _market_label(name: str, label: str) -> str | None:
    """The words of a figure of the market: the references of the ratios, of the enterprise values and of
    the yields are labelled with their codes, and the engine's tables say them with these."""
    from valor.compare import RATIOS
    from valor.keyfigures import OWN_CASH_ONLY
    from valor.report import EV_ES, _yield_label

    ratios = {key: said for key, said, path, _ in RATIOS if path[:2] == ("market", "ratios")}
    plain = name.replace("_own_cash", "")  # the second basis: the same figure with the company's own cash
    basis = OWN_CASH_ONLY if plain != name else ""
    if plain in ratios:
        return ratios[plain] + basis
    if plain.startswith("ev_") and plain.removeprefix("ev_") in EV_ES:
        return f"VE {EV_ES[plain.removeprefix('ev_')]}{basis}"
    if plain.startswith("fcf_") and "_yield_" in plain:
        return _yield_label(plain, None) + basis
    return label if label != name and "_" not in label.split(" (")[0] else None


def _label(ref: str, entry: dict[str, Any]) -> str | None:
    """The words for the figure ``ref`` of the run, or ``None`` if there are none: several of its references
    are labelled with their codes."""
    from valor.keyfigures import WINDOW_NOMINAL
    from valor.report import LATEST_ROWS

    space, _, name = ref.partition(".")
    label = str(entry.get("label") or "")
    lines = {key: said for key, said, _ in LATEST_ROWS}
    if space == "line":
        return label_es(name, label)
    if space in ("metric", "printed"):
        return label
    if space == "avg":
        measure, _, window = name.partition(".")
        over = f" ({WINDOW_NOMINAL[window]})" if window in WINDOW_NOMINAL else ""
        return f"{measure.upper()} medio{over}"
    if space == "stability":
        said, _, statistic = label.rpartition(", ")
        return f"{said}, {STATISTICS[statistic]}" if statistic in STATISTICS else None
    if space == "graham":
        return GRAHAM_COUNTS.get(name)
    if space == "market":
        return _market_label(name, label)
    block, _, key = name.partition(".")  # latest
    if block in PERIODS:
        line, _, side = key.partition(".")
        return f"{lines[line]}, {PERIODS[block]}, {SIDES[side]}" if line in lines and side in SIDES else None
    if block == "ltm":
        return f"{lines[key]} {LAST_TWELVE}" if key in lines else None
    return label.replace(f"{LAST_TWELVE} {LAST_TWELVE}", LAST_TWELVE)


def _figure_words(item: dict[str, Any], run: dict[str, Any]) -> str:
    references = run.get("references") or {}
    ref = str(item.get("ref"))
    found = candidates(references, ref)
    label = _label(found[0], references[found[0]]) if len(found) == 1 else None
    if not found and (measure := catalogue().get(ref.removeprefix("printed."))):  # removed from the run
        label = measure.label_es
    elif not found and (row := PARTS_FIGURES.get(ref.removeprefix("parts."))):  # gone with its table
        label = row[1]
    year = f", ejercicio {item['year']}" if item.get("year") else ""
    return f"{label or NO_LABEL}{year}"


def _about(item: dict[str, Any], run: dict[str, Any]) -> str:
    """What a mandatory question is about, as its row says it."""
    kind, ident = item["kind"], item["id"]
    words = [SHOWN_KIND[kind]]
    if kind == "printed_measures":  # its id is a group, not a record
        words.append(SHOWN_GROUP[groups_of(run)[ident - 1]])
    elif kind in ABOUT:
        entry = dict(next((e for e in judgements_of(run)[MANDATORY_KINDS[kind]] if e.get("id") == ident), {}))
        if entry.get("event") in SHOWN_EVENT:
            entry["event_name"] = SHOWN_EVENT[entry["event"]]
        if entry.get("line"):  # the override of a competitor says whose it is
            whose = entry.get("company")
            theirs = whose not in (None, run.get("company"))
            entry["line_of"] = entry["line"] + (f" de {whose}" if theirs else "")
        for part in ABOUT[kind]:
            try:
                words.append(part.format_map(entry))
            except KeyError:  # the run does not say it
                pass
    return ", ".join(words)


def _evidence_text(item: dict[str, Any], run: dict[str, Any], sources: set[str]) -> str:
    """One piece of evidence as the table stores it. ``sources``: the ids of the sources of the run, which
    the page prints by their name and link, as it does in any citation (``printrefs``): the name the analyst
    gives a source may come after the interrogation."""
    if item["kind"] == "valor":
        return _printed_text(_figure_words(item, run))
    if item["kind"] != "cita":
        return ENGINE_QUERY
    ident = str(item.get("source"))
    place = str(item.get("locator") or "")
    if ident in place:  # a web source may give its own id as the place
        place = ""
    said = f", {_printed_text(place)}" if place else ""
    if ident in sources:  # as it is: an escape would hide the id from the printer
        return f"cita en {ident}{said}"
    return f"cita en {CITED_PAGES.get(ident.rpartition('-')[0], 'una fuente citada')}{said}"


# The groups of section 11, in the order it prints them.
CHANGED, UNKNOWN_END, STILL_OPEN, STOOD = range(4)


def _fate(question: dict[str, Any], outcome: str | None) -> int:
    """What became of a question. A change in any round changed the note, even if the question then stood;
    one that ends in «no lo sé» is that and nothing else."""
    if outcome == "no_lo_se":
        return UNKNOWN_END
    if outcome == "corregida" or any(r.get("change") for r in question["rounds"]):
        return CHANGED
    return STOOD if outcome == "sostenida" else STILL_OPEN


def printed_order(record: dict[str, Any], finals: dict[str, tuple[str, str | None]]) -> list[dict[str, Any]]:
    """The questions in the order section 11 numbers them: by what became of them (``_fate``), so those that
    changed the note or are open come before those that stood; inside each group, the order of the record."""
    return sorted(record["questions"], key=lambda q: _fate(q, finals[q["id"]][0]))


def _counted(fates: list[int]) -> str:
    """The closing line that counts the questions by what became of them; the four terms add up."""
    total = len(fates)
    changed, unknown, still, stood = (fates.count(f) for f in (CHANGED, UNKNOWN_END, STILL_OPEN, STOOD))
    return (f"{total} {'pregunta' if total == 1 else 'preguntas'}: "
            f"{changed} {'cambió' if changed == 1 else 'cambiaron'} el informe, "
            f"{unknown} {'queda' if unknown == 1 else 'quedan'} en «no lo sé», "
            f"{still} {'sigue abierta' if still == 1 else 'siguen abiertas'}, "
            f"{stood} {'se sostiene' if stood == 1 else 'se sostienen'}")


def interrogation_tables(record: dict[str, Any], finals: dict[str, tuple[str, str | None]],
                         run: dict[str, Any]) -> dict[str, str]:
    """Section 11: one row per question (question, type, askers, outcome, ruling), in ``printed_order``;
    then, for each, the first sentences of the analyst's last answer, each disputed claim with its two
    positions, each correction, each withdrawal, each reason of a «no respaldada» and the evidence of the
    answer, in words. The count of the questions, each auditor's contrary thesis and the judge close the
    first part, ahead of the lines of the first question. Only what the record and the run say, and no
    figure the engine did not write (the free text has none). When the table is cut into parts, each
    question's lines close the part that holds its row."""
    from valor.report import cell_text, paged  # report imports the engine's figures: only here

    # the reader is told who asked by number: the names of the models stay in the record
    numbers = {a["id"]: n for n, a in enumerate(record["auditors"], start=1)}
    sources = {e["id"] for e in (*run.get("documents", ()), *run.get("snapshots", ()))}
    rows, row_extra = [], []
    questions = printed_order(record, finals)
    for n, q in enumerate(questions, start=1):
        outcome, verdict = finals[q["id"]]
        text = q["text"]
        if item := q.get("mandatory"):
            text += f" (obligatoria: {_about(item, run)})"
        ruled = SHOWN_VERDICT[verdict] + (" (segunda ronda)" if len(q["rounds"]) == 2 else "")
        askers = ", ".join(f"auditor {numbers[a]}" for a in q["askers"])
        cells = [str(n), cell_text(text), SHOWN_TYPE[q["type"]], cell_text(askers), SHOWN_OUTCOME[outcome],
                 ruled]
        rows.append(lambda notes, cells=cells: cells)
        extra: list[str] = []  # the lines of this question: they close the part that holds its row
        row_extra.append(extra)
        last = q["rounds"][-1]
        answer = _printed_text(first_sentences(last.get("answer") or ""))
        extra.append(f"Pregunta {n}, respuesta: {answer or 'no consta'}")
        if outcome == "disputada":
            positions = last.get("positions") or {}
            extra.append(f"Pregunta {n}, disputada. La nota: {cell_text(positions.get('nota', ''))} La "
                         f"contraria: {cell_text(positions.get('contraria', ''))}")
        for r in q["rounds"]:
            if r.get("change"):
                extra.append(f"Pregunta {n}, corregida: {cell_text(r['change'])}")
            if r.get("verdict") == "no_respaldada":
                extra.append(f"Pregunta {n}, no respaldada: {cell_text(r['reason'])}")
        if outcome == "no_lo_se":
            extra.append(f"Pregunta {n}, a «Lo que no sé»: {cell_text(q['withdrawn'])}")
        shown = [_evidence_text(e, run, sources) for e in last.get("evidence") or []]
        if shown:
            extra.append(f"Pregunta {n}, prueba: {'; '.join(dict.fromkeys(shown))}")
    theses = [_counted([_fate(q, finals[q["id"]][0]) for q in questions]),
              *(f"Tesis contraria del auditor {numbers[a['id']]}: {cell_text(a['thesis'])}"
                for a in record["auditors"]),
              "Juez: dicta el veredicto de cada respuesta"]
    common = theses  # a record without questions has no row to carry them
    if row_extra:  # the theses and the judge close the first part only: they alone are half a page
        row_extra[0] = [*theses, *row_extra[0]]
        common = []
    return paged(TABLE, "Interrogatorio", ["N.º", "Pregunta", "Tipo", "Quién", "Resultado", "Veredicto"],
                 rows, common, text_columns=range(1, 6), wrap=INTERROGATION_WRAP, row_extra=row_extra,
                 budget=INTERROGATION_BUDGET)


def check_record(record: dict[str, Any], run: dict[str, Any], note: str, audited: str | None,
                 folder: Path) -> tuple[dict[str, tuple[str, str | None]], list[Problem]]:
    """The whole check, in order: the shape, the answers, the outcomes; then what the outcomes ask of
    the note (each withdrawal in section 10) and of the run (a judgement that ended «no lo sé» is
    removed before the section is written)."""
    from valor.template import UNKNOWN_SECTION, section

    problems = check_structure(record, run, audited)
    if problems:
        return {}, problems
    problems = check_answers(record, run, folder)
    if problems:
        return {}, problems
    from valor.verbatim import check_verbatim  # it reads this module's rules: imported here

    problems = check_verbatim(record, folder, audited or "")
    if problems:
        return {}, problems
    finals, problems = check_finals(record, run)
    unknown = section(note, UNKNOWN_SECTION)
    for q in record["questions"]:
        if finals[q["id"]][0] != "no_lo_se":
            continue
        if unknown is None:
            problems.append(Problem("section_10_missing", f"questions[{q['id']}]", "the note has no section "
                                                                                  "10 «Lo que no sé»"))
        elif squash(q.get("withdrawn") or "") not in squash(unknown.body(note)):
            problems.append(Problem("withdrawn_not_in_section_10", f"questions[{q['id']}]",
                                    "what the question withdrew is not written in section 10 «Lo que no sé»"))
    body = outside_10_and_11(note)
    prose = without_engine_tables(body)
    for q in record["questions"]:  # «no lo sé» withdraws the claim, «corregida» rewrites it: never left as is
        outcome = finals[q["id"]][0]  # a mandatory question is no exception: its anchor is in the note too
        # the engine tables stay as the engine wrote them: section 10 alone withdraws text printed in them
        if outcome == "no_lo_se" and not anchor_left(prose, q["anchor"], audited or ""):
            problems.append(Problem("withdrawn_still_in_note", f"questions[{q['id']}]",
                                    "the anchored text is still in the note as the auditors read it: take "
                                    "it out, or close its sentence with a new judgement marker whose "
                                    "value is no_lo_se"))
        elif outcome == "corregida" and not _corrected(audited or "", body, q["anchor"]):
            problems.append(Problem("correction_not_made", f"questions[{q['id']}]",
                                    "the note is the one the auditors read at the anchored sentence: "
                                    "rewrite it as the correction says"))
    judged = judgements_of(run)
    for q in record["questions"]:
        item = q.get("mandatory")
        if item and item["kind"] == "group_parts":
            if item["id"] == 1:  # the other two withdraw a reading, never a record
                problems.extend(_still_recorded(q, finals[q["id"]][0], judged["group_parts"]))
            continue
        if item and item["kind"] == "printed_measures":
            problems.extend(_still_recorded(q, finals[q["id"]][0], judged["printed_measures"]))
            continue
        if not item or finals[q["id"]][0] != "no_lo_se":
            continue
        listed = [i for i in judged[MANDATORY_KINDS[item["kind"]]] if i["id"] == item["id"]]
        if item["kind"] == "company_kind":
            if any(_pair(i) == item["asked"] for i in listed):
                problems.append(Problem(NOT_REMOVED[item["kind"]], f"questions[{q['id']}]",
                                        "the interrogation did not support the kind of company: run "
                                        f"`{REMOVE_COMMAND[item['kind']]}`, or `--kind` with the right one "
                                        "(`--also`, `--kind-reason`), and `report-tables --run` again, then "
                                        "render-note and check-note; a kind set by hand again needs a "
                                        "question of its own (`audit-copy --follow-up`) (a PDF-only company: "
                                        "`valor pdf-import` again with `--kind auto`)"))
        elif listed:  # in force, or removed but its figures still carry it: until fetch drops the entry
            command = REMOVE_COMMAND[item["kind"]]
            # an override or a reading changes the figures a fetch stores; a share count or an own cash
            # only the next run
            again = "`report-tables --run`" if item["kind"] in NO_FETCH else (
                "`valor fetch` and `report-tables --run`")
            problems.append(Problem(NOT_REMOVED[item["kind"]],
                                    f"questions[{q['id']}]",
                                    f"the interrogation did not support {item['kind']} {item['id']}: run "
                                    f"`{command} {item['id']}`, {again} "
                                    "again, then render-note, check-note and this command"))
    return finals, problems


def _still_recorded(q: dict[str, Any], outcome: str, records: list[dict[str, Any]]) -> list[Problem]:
    """The records a group question or the first question of the parts asked that fell and are still in force:
    those the judge named; all it asked when it ends «no lo sé» and no judge said which fail."""
    item = q["mandatory"]
    noun = "part" if item["kind"] == "group_parts" else "printed measure"
    fallen = _falls(q)
    said = any(r.get("verdict") == "no_respaldada" and r.get("falls") is not None for r in q["rounds"])
    out = []
    for entry in records:
        if entry["id"] in item["asked"] and (entry["id"] in fallen or (not said and outcome == "no_lo_se")):
            out.append(Problem(NOT_REMOVED[item["kind"]], f"questions[{q['id']}]",
                               f"the interrogation did not support {noun} {entry['id']}{_whose(entry)}: run "
                               f"`{REMOVE_COMMAND[item['kind']]} {entry['id']}`, `report-tables --run` "
                               "again, then render-note, check-note and this command"))
    return out


def anchor_regex(anchor: str) -> re.Pattern[str]:
    return re.compile(r"\s+".join(re.escape(w) for w in anchor.split()), re.I)


# A judgement marker after a full stop closes the sentence before it (``<<Punto uno.>> [juicio: ...]``).
CLOSING_MARKER = re.compile(r"[ \t]*" + MARKER.pattern)
# The mark of a source: its full stops («p. 2») do not end the sentence it stands in.
SOURCE_MARK = re.compile(r"\[(?:dato|cita):[^\[\]\n]*\]")
PASSAGE = re.compile(r"(\[dato:[^\[\]\n;]*);[^\[\]\n]*\]")


def _masked(text: str) -> str:
    """``text`` with each mark of a source as one word of its length: every offset stays."""
    return SOURCE_MARK.sub(lambda m: "_" * len(m[0]), text)


def _shown(text: str) -> str:
    """``text`` with each ``[dato]`` as the page prints it: its document and its place, without the passage,
    the number and the scale, which support the sentence and are no part of it."""
    return PASSAGE.sub(r"\1]", text)


def sentence_bounds(text: str, start: int, end: int) -> tuple[int, int]:
    """The sentence of ``text[start:end]``, with the judgement markers that close it: those written before
    its full stop and those right after it. A marker after the full stop of the sentence before is that
    sentence's, not this one's."""
    first, last = paragraph_bounds(text, start)
    masked = _masked(text)
    left = [m.end() for m in SENTENCE_END.finditer(masked, first, start)]
    begin = left[-1] if left else first
    while (m := CLOSING_MARKER.match(text, begin)) and m.end() <= start:
        begin = m.end()
    right = SENTENCE_END.search(masked, max(end - 1, begin), last)
    stop = right.end() if right else last
    while (m := CLOSING_MARKER.match(text, stop)) and m.end() <= last:
        stop = m.end()
    return begin, stop


def anchor_left(body: str, anchor: str, audited: str) -> bool:
    """Whether a claim the interrogation withdrew is out of the body of the note: the anchor is gone, or
    each sentence that still holds it is closed by a judgement marker whose value is «no lo sé» and is not
    the sentence the auditors read (the note says it is not known; a marker the audited note already had
    withdraws nothing, nor does one on another sentence of the paragraph). A new passage
    of a ``[dato]`` withdraws nothing either."""
    if _shown(anchor) != anchor:
        body, anchor, audited = _shown(body), _shown(anchor), _shown(audited)
    if squash(anchor) not in squash(body):
        return anchor_unit(audited, anchor) is None or _corrected(audited, body, anchor)
    places = list(anchor_regex(anchor).finditer(body))
    if not places:  # found squashed but not placed: do not guess
        return False
    for found in places:
        start, end = sentence_bounds(body, found.start(), found.end())
        sentence = body[start:end]
        unknown = False
        for marker in MARKER.finditer(sentence):
            parsed = parse_marker(marker[1], start + marker.start(), start + marker.end())
            unknown = unknown or (not isinstance(parsed, str) and parsed.value == UNKNOWN)
        if not unknown or squash(_shown(sentence)) in squash(_shown(audited)):
            return False
    return True


def without_engine_tables(body: str) -> str:
    """The body without its engine table blocks (those ``check-note`` pairs): what is left is what the
    analyst wrote, the only place a withdrawn claim can still stand."""
    out, pos = [], 0
    for start, end, _ in table_blocks(body):
        out.append(body[pos:start])
        pos = end
    return "\n\n".join([*out, body[pos:]])  # a block is a paragraph of its own


def anchor_unit(audited: str, anchor: str) -> str | None:
    """What a correction has to change: the sentence of the audited note that holds the anchor, or its
    row if it is a cell of a table."""
    found = anchor_regex(anchor).search(audited)
    if found is None:
        return None
    start, end = paragraph_bounds(audited, found.start())
    line_start = audited.rfind("\n", 0, found.start()) + 1
    if audited.startswith("|", line_start):
        line_end = audited.find("\n", found.end())
        return audited[line_start:len(audited) if line_end == -1 else line_end]
    masked = _masked(audited)
    left = [m.end() for m in SENTENCE_END.finditer(masked, start, found.start())]
    right = SENTENCE_END.search(masked, found.end() - 1, end)
    return audited[left[-1] if left else start:right.end() - 1 if right else end]


def _corrected(audited: str, body: str, anchor: str) -> bool:
    """Whether the sentence of the anchor, as the auditors read it, is no longer in the body.
    A new passage of a ``[dato]`` under the same words corrects nothing."""
    unit = anchor_unit(audited, anchor)
    return unit is not None and squash(_shown(unit)) not in squash(_shown(body))


def outside_10_and_11(note: str) -> str:
    """The note without its sections 10 and 11, where a withdrawn claim goes and the record is shown."""
    from valor.template import INTERROGATION_SECTION, UNKNOWN_SECTION, section

    out = note
    for number in (INTERROGATION_SECTION, UNKNOWN_SECTION):
        found = section(out, number)
        if found is not None:
            out = out[:found.start] + out[found.end:]
    return out


def with_interrogation(run: dict[str, Any], tables: dict[str, str], record_sha256: str,
                       finals: dict[str, tuple[str, str | None]]) -> dict[str, Any]:
    """The run with section 11 among its tables (any earlier one dropped), required of the note."""
    from valor.report import RUN_ORDER, table_base

    kept = {n: b for n, b in run["tables"].items() if table_base(n) != TABLE}
    kept.update(tables)
    rank = {base: i for i, base in enumerate(RUN_ORDER)}
    ordered = dict(sorted(kept.items(), key=lambda item: rank.get(table_base(item[0]), len(rank))))
    required = [n for n in run.get("required", []) if table_base(n) != TABLE] + list(tables)
    return {**run, "tables": ordered, "order": list(ordered), "required": required,
            "interrogation": {"format": FORMAT, "record_sha256": record_sha256,
                              "questions": len(finals),
                              "outcomes": dict(Counter(o for o, _ in finals.values())),
                              "verdicts": dict(Counter(v or "none" for _, v in finals.values()))}}
