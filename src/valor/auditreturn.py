"""``valor audit-return --copy <audit copy>``: the auditor saves its own JSON object, byte for byte, as
``<copy>/returned.json``, after the rules the record will apply to it. The same rules decide
``valor audit-collect`` and the check of the record (``valor.verbatim``)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from valor.auditcopy import FORMAT as COPY_FORMAT
from valor.auditcopy import MANIFEST
from valor.evidence import RETURNED, VerbatimError, read_manifest, sha256_bytes
from valor.interrogation import (
    MANDATORY_KINDS,
    MIN_ANCHOR_CHARS,
    TYPES,
    Problem,
    has_figures,
    squash,
)
from valor.runfile import write_bytes


class ReturnError(Exception):
    """A return the record would refuse: ``kind`` is ``unreadable`` or ``invalid``."""

    def __init__(self, kind: str, message: str, problems: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.kind, self.problems = kind, problems or []


def return_problems(ret: Any, note: str) -> list[Problem]:
    """What the record would refuse in an auditor's return: a thesis and questions without figures, each
    question with a type, a text and an anchor of the note, the sources a list of texts."""
    if not isinstance(ret, dict):
        return [Problem("return_shape", "return", "the return is a JSON object")]
    out: list[Problem] = []
    thesis = ret.get("thesis")
    if not isinstance(thesis, str):
        out.append(Problem("return_shape", "thesis", "the thesis is a text"))
    elif has_figures(thesis):
        out.append(Problem("digits_in_text", "thesis", "the thesis carries no figures"))
    questions = ret.get("questions")
    if not isinstance(questions, list):
        return [*out, Problem("return_shape", "questions", "questions is a list")]
    squashed = squash(note)
    for n, q in enumerate(questions, start=1):
        where = f"questions[{n}]"
        if not isinstance(q, dict):
            out.append(Problem("return_shape", where, "a question is an object"))
            continue
        if q.get("type") not in TYPES:
            out.append(Problem("question_type", where, f"the type is one of {', '.join(TYPES)}"))
        text = q.get("text")
        if not isinstance(text, str) or not text.strip():
            out.append(Problem("question_text", where, "a question has its text"))
        elif has_figures(text):
            out.append(Problem("digits_in_text", f"{where}.text", "a question carries no figures"))
        anchor = q.get("anchor")
        if not isinstance(anchor, str) or len(squash(anchor)) < MIN_ANCHOR_CHARS:
            out.append(Problem("anchor_too_short", where,
                               f"an anchor has {MIN_ANCHOR_CHARS} characters at least: a sentence, a "
                               "figure with its unit or a cell"))
        elif squash(anchor) not in squashed:
            out.append(Problem("anchor_not_in_note", where, "the anchor is a sentence, figure or cell of the "
                                                            "note, as it is there"))
        sources = q.get("sources", [])
        if not isinstance(sources, list) or not all(isinstance(s, str) for s in sources):
            out.append(Problem("question_sources", where, "sources is a list of the ids you stored"))
        item = q.get("mandatory")
        if item is not None and not (
                isinstance(item, dict) and item.get("kind") in MANDATORY_KINDS and set(item) == {"kind", "id"}
                and isinstance(item.get("id"), int) and not isinstance(item["id"], bool)):
            out.append(Problem("mandatory_unknown", where, "mandatory is {\"kind\": \"override\" or "
                                                           "\"basis_reading\", \"id\": a whole number}"))
    return out


def parse_return(data: bytes, note: str) -> dict[str, Any]:
    """The JSON object in ``data``, if it keeps the rules; else a refusal that lists every problem."""
    try:
        ret = json.loads(data.decode("utf-8"))
    except (ValueError, RecursionError) as exc:  # UnicodeDecodeError is a ValueError
        raise ReturnError("unreadable", f"the return is not UTF-8 JSON ({exc})") from None
    problems = return_problems(ret, note)
    if problems:
        raise ReturnError("invalid", f"{len(problems)} problem(s) in the return; the first, at "
                                     f"{problems[0].where}: {problems[0].message}",
                          [p.as_dict() for p in problems])
    return ret


def _copy_note(folder: Path, manifest: dict[str, Any], not_copy: str) -> str:
    name = manifest.get("note")
    if not isinstance(name, str) or Path(name).name != name or not name:
        raise VerbatimError(not_copy, f"{folder / MANIFEST} names no note of the copy")
    try:
        return (folder / name).read_bytes().decode("utf-8")
    except (OSError, ValueError) as exc:
        raise VerbatimError(not_copy, f"the note of the copy cannot be read ({exc})") from None


def auditor_copy(folder: Path, not_copy: str, judge_copy: str) -> tuple[dict[str, Any], str]:
    """The manifest and the note of an auditor's copy, or the refusal ``not_copy`` (no audit copy) or
    ``judge_copy`` (the copy of a judge: it has no store)."""
    manifest = read_manifest(folder)
    if manifest is None:
        raise VerbatimError(not_copy, f"{folder} is not an audit copy (no {MANIFEST} of format "
                                      f"{COPY_FORMAT}): it is the folder `valor audit-copy` made for you")
    if manifest.get("store") is None:
        raise VerbatimError(judge_copy, f"{folder} is the copy of a judge (it has no store): an auditor "
                                        "works in its own copy")
    return manifest, _copy_note(folder, manifest, not_copy)


def audit_return(folder: Path, data: bytes) -> dict[str, str]:
    """Save the auditor's return as ``folder/returned.json``, byte for byte, if it keeps the rules. A
    return that is refused leaves the earlier one untouched."""
    _, note = auditor_copy(folder, "audit_return_not_copy", "audit_return_judge_copy")
    try:
        parse_return(data, note)
    except ReturnError as exc:
        code = "audit_return_unreadable" if exc.kind == "unreadable" else "audit_return_invalid"
        raise VerbatimError(code, str(exc), problems=exc.problems) from None
    target = folder / RETURNED
    write_bytes(target, data)
    return {"file": str(target), "sha256": sha256_bytes(data)}
