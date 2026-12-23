"""``valor audit-return --copy <audit copy>``: the auditor saves its own JSON object, byte for byte, as
``<copy>/returned.json``, after the rules the record will apply to it. With ``--append`` it adds questions
to the return already saved (a long return does not fit one short command): the merged return is written
as canonical JSON (sorted keys, no layout), every string as the auditor sent it, and it keeps the same
rules as one return. The same rules decide ``valor audit-collect`` and the check of the record
(``valor.verbatim``); none of them needs the bytes of one command, they read the JSON."""

from __future__ import annotations

import contextlib
import fcntl
import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from valor.auditcopy import FORMAT as COPY_FORMAT
from valor.auditcopy import MANIFEST
from valor.evidence import RETURNED, VerbatimError, read_manifest, sha256_bytes
from valor.interrogation import (
    FROZEN,
    MANDATORY_KINDS,
    MAX_DATO,
    MAX_QUESTIONS,
    MIN_ANCHOR_CHARS,
    TYPES,
    Problem,
    asked_about,
    has_figures,
    squash,
)
from valor.runfile import RunFileError, load_run, write_bytes


class ReturnError(Exception):
    """A return the record would refuse: ``kind`` is ``unreadable`` or ``invalid``."""

    def __init__(self, kind: str, message: str, problems: list[dict[str, str]] | None = None):
        super().__init__(message)
        self.kind, self.problems = kind, problems or []


def return_problems(ret: Any, note: str) -> list[Problem]:
    """What the record would refuse in an auditor's return: a thesis and questions without figures, each
    question with a type, a text and an anchor of the note, the sources a list of texts; at most 10 questions
    besides the mandatory ones, at most 2 of them ``dato``, and one question for each mandatory item."""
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
                isinstance(item, dict) and isinstance(item.get("kind"), str)
                and item["kind"] in MANDATORY_KINDS
                # ``asked`` and ``listed`` are the engine's (``_frozen``): what an auditor puts is replaced
                and set(item) - ({"asked", "listed"} if item["kind"] in FROZEN else set()) == {"kind", "id"}
                and isinstance(item.get("id"), int) and not isinstance(item["id"], bool)):
            out.append(Problem("mandatory_unknown", where, "mandatory is {\"kind\": " + " or ".join(
                                 f'"{k}"' for k in MANDATORY_KINDS) + ", \"id\": a whole number}"))
    out.extend(_cap_problems(questions))
    return out


def _cap_problems(questions: list[Any]) -> list[Problem]:
    """The cap and the duplicates the record applies to the questions of one auditor."""
    asked = [q for q in questions if isinstance(q, dict) and q.get("mandatory") is None]
    out: list[Problem] = []
    if len(asked) > MAX_QUESTIONS:
        out.append(Problem("too_many_questions", "questions",
                           f"{len(asked)} questions besides the mandatory ones; at most {MAX_QUESTIONS}"))
    if (datos := sum(q.get("type") == "dato" for q in asked)) > MAX_DATO:
        out.append(Problem("too_many_dato", "questions",
                           f"{datos} questions of type dato; at most {MAX_DATO}"))
    seen: set[tuple[Any, Any, str]] = set()
    for n, q in enumerate(questions, start=1):
        item = q.get("mandatory") if isinstance(q, dict) else None
        if (isinstance(item, dict) and isinstance(item.get("kind"), str) and item["kind"] in MANDATORY_KINDS
                and isinstance(item.get("id"), int)):
            key = (item["kind"], item["id"], json.dumps(item.get("asked"), sort_keys=True))
            if key in seen:
                out.append(Problem("mandatory_duplicate", f"questions[{n}]",
                                   f"the {key[0]} {key[1]} has more than one question"))
            seen.add(key)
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


def _frozen(ret: dict[str, Any], folder: Path, manifest: dict[str, Any]) -> bool:
    """Write in each question of a group or of the kind of ``ret`` what it asks, from the run of the copy;
    whether it has any such question."""
    items = [q["mandatory"] for q in ret["questions"]
             if q.get("mandatory") and q["mandatory"]["kind"] in FROZEN]
    if not items:
        return False
    try:
        run = load_run(folder / str(manifest.get("run")))
    except RunFileError as exc:
        raise ReturnError("invalid", f"the run file of the copy cannot be read ({exc})") from None
    for item in items:
        found = asked_about(run, item["kind"], item["id"])
        if found is None:
            why = f"the run of the copy has nothing to ask about {item['kind']} {item['id']}"
            raise ReturnError("invalid", why, [Problem("mandatory_unknown", "mandatory", why).as_dict()])
        item.pop("listed", None)
        item.update(found)
    return True


def _saved(data: bytes, note: str, folder: Path,
           manifest: dict[str, Any]) -> tuple[bytes, dict[str, Any]]:
    """What goes in ``returned.json`` for the return ``data``: its bytes, unless the engine had to write
    what it asks, and then its canonical JSON."""
    ret = parse_return(data, note)
    if manifest.get("follow_up") and any(not q.get("mandatory") for q in ret["questions"]):
        why = "this copy is a follow-up: it takes the mandatory question you were given and no other"
        raise ReturnError("invalid", why, [Problem("follow_up_only", "questions", why).as_dict()])
    if _frozen(ret, folder, manifest):
        data = _canonical(ret)
        ret = parse_return(data, note)
    return data, ret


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


LOCK = ".returned.lock"  # beside returned.json; nothing but this module opens it


@contextlib.contextmanager
def _locked(folder: Path) -> Iterator[None]:
    """One writer of ``returned.json`` at a time: two commands of one auditor that run together would
    otherwise both read the same file and the second write would drop the questions of the first."""
    with open(folder / LOCK, "a") as handle:
        fcntl.flock(handle, fcntl.LOCK_EX)
        yield


def _canonical(ret: dict[str, Any]) -> bytes:
    """Sorted keys, no layout, UTF-8; ASCII escapes only when a text holds a lone surrogate (no UTF-8 file
    can hold it, and it must come back as the auditor sent it)."""
    try:
        return json.dumps(ret, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")
    except UnicodeEncodeError:
        return json.dumps(ret, ensure_ascii=True, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _refuse(exc: ReturnError) -> VerbatimError:
    code = "audit_return_unreadable" if exc.kind == "unreadable" else "audit_return_invalid"
    return VerbatimError(code, str(exc), problems=exc.problems)


def audit_return(folder: Path, data: bytes) -> dict[str, str | int]:
    """Save the auditor's return as ``folder/returned.json``, byte for byte, if it keeps the rules. A
    return that is refused leaves the earlier one untouched."""
    manifest, note = auditor_copy(folder, "audit_return_not_copy", "audit_return_judge_copy")
    try:
        data, ret = _saved(data, note, folder, manifest)
    except ReturnError as exc:
        raise _refuse(exc) from None
    target = folder / RETURNED
    with _locked(folder):
        write_bytes(target, data)
    return {"file": str(target), "sha256": sha256_bytes(data), "questions": len(ret["questions"])}


def append_return(folder: Path, data: bytes) -> dict[str, str | int]:
    """Add the questions in ``data`` (``{"questions": [...]}``) after those of ``folder/returned.json``, if
    the merged return keeps every rule of one return. The merged file is canonical JSON; a refused append
    leaves the earlier file untouched."""
    manifest, note = auditor_copy(folder, "audit_return_not_copy", "audit_return_judge_copy")
    target = folder / RETURNED
    with _locked(folder):
        return _append_locked(target, data, note, manifest)


def _append_locked(target: Path, data: bytes, note: str,
                   manifest: dict[str, Any]) -> dict[str, str | int]:
    try:
        earlier = target.read_bytes()
    except FileNotFoundError:
        raise VerbatimError("audit_return_no_earlier",
                            f"{target} is not there: save the thesis and the first questions without "
                            "--append, then add the rest") from None
    try:
        kept = parse_return(earlier, note)
        try:
            more = json.loads(data.decode("utf-8"))
        except (ValueError, RecursionError) as exc:
            raise ReturnError("unreadable", f"the questions are not UTF-8 JSON ({exc})") from None
        if (not isinstance(more, dict) or set(more) != {"questions"}
                or not isinstance(more["questions"], list)):
            shape = "an append is {\"questions\": [...]} and nothing else"
            raise ReturnError("invalid", shape, [Problem("return_shape", "return", shape).as_dict()])
        merged = {**kept, "questions": [*kept["questions"], *more["questions"]]}
        out, merged = _saved(_canonical(merged), note, target.parent, manifest)
    except ReturnError as exc:
        raise _refuse(exc) from None
    write_bytes(target, out)
    return {"file": str(target), "sha256": sha256_bytes(out), "questions": len(merged["questions"])}
