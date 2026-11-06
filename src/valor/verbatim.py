"""The auditors' words and the judges' briefs, kept by the engine instead of by the analyst's care.

In the first real interrogation the analyst paraphrased the auditors' questions when it wrote them into
the record, and briefed the judges with the paraphrases, so the rulings were given on texts no auditor
wrote. The engine now checks what a model could get wrong:

* ``valor audit-return --copy <audit copy>``: the auditor saves its own JSON object, byte for byte, as
  ``<copy>/returned.json``, after the rules the record will apply to it;
* ``valor audit-collect <copy>/returned.json --auditor A --note <note>``: the analyst takes that file as it
  is into ``<working folder>/evidence/auditor-A.json``;
* ``valor judge-brief <note> --question <id> --round <n> --copy <judge copy>``: the engine builds from the
  record what the judge reads, in the judge's copy and in ``evidence/judge-<id>-<n>.md``;
* ``check_verbatim``, run by ``check_record``: every question of the record is a question of its first
  asker's return (type, anchor, text and sources, whitespace aside and case exact), each other asker of
  a merged question has asked that anchor, every returned question is in the record, and every round with
  a verdict was ruled on the brief the engine would build now from the record.

Known limit: the engine cannot tell whether the analyst wrote an auditor's ``returned.json`` itself. Only
the traces of the subagents show that.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import tempfile
from pathlib import Path, PurePosixPath
from typing import Any

from valor.auditcopy import FORMAT as COPY_FORMAT
from valor.auditcopy import MANIFEST
from valor.interrogation import (
    MANDATORY_KINDS,
    MIN_ANCHOR_CHARS,
    TYPES,
    Problem,
    check_shape,
    has_figures,
    squash,
)

RETURNED = "returned.json"
SIMPLE = re.compile(r"[A-Za-z0-9_-]+")


class VerbatimError(Exception):
    """A refusal with its own code; ``extra`` goes into the JSON error."""

    def __init__(self, code: str, message: str, **extra: Any):
        super().__init__(message)
        self.code, self.extra = code, extra


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def words(text: str) -> str:
    """A text compared as the auditor wrote it: blanks as one space, case exact (``squash`` folds case)."""
    return " ".join(text.split())


def write_atomically(path: Path, data: bytes) -> None:
    """The bytes at ``path`` through a temporary file and a rename: whatever fails, the earlier file stays."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        os.replace(name, path)
    except BaseException:
        Path(name).unlink(missing_ok=True)
        raise


def evidence_file(folder: Path, name: str) -> Path | None:
    """``folder/name`` if it is a path inside ``folder``, else ``None`` (the guard of the saved command
    outputs of ``interrogation._evidence_problem``, for every file of the evidence)."""
    relative = PurePosixPath(name)
    if relative.is_absolute() or ".." in relative.parts or not relative.parts:
        return None
    path = folder / relative
    try:
        return path if path.resolve().is_relative_to(folder.resolve()) else None
    except OSError:
        return None


# ---- the return of an auditor ----------------------------------------------------------------------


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
            out.append(Problem("anchor_too_short", where, f"an anchor has {MIN_ANCHOR_CHARS} characters at "
                                                          "least: a sentence, a figure with its unit or a cell"))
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
        raise VerbatimError("unreadable", f"the return is not UTF-8 JSON ({exc})") from None
    problems = return_problems(ret, note)
    if problems:
        raise VerbatimError("invalid", f"{len(problems)} problem(s) in the return; the first, at "
                                       f"{problems[0].where}: {problems[0].message}",
                            problems=[p.as_dict() for p in problems])
    return ret


def read_manifest(folder: Path) -> dict[str, Any] | None:
    """The manifest of an audit copy, or ``None`` when ``folder`` is not one."""
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(manifest, dict) or manifest.get("format") != COPY_FORMAT:
        return None
    return manifest


def _copy_note(folder: Path, manifest: dict[str, Any]) -> str:
    name = manifest.get("note")
    if not isinstance(name, str) or Path(name).name != name or not name:
        raise VerbatimError("not_copy", f"{folder / MANIFEST} names no note of the copy")
    try:
        return (folder / name).read_bytes().decode("utf-8")
    except (OSError, ValueError) as exc:
        raise VerbatimError("not_copy", f"the note of the copy cannot be read ({exc})") from None


def _auditor_copy(folder: Path, prefix: str) -> tuple[dict[str, Any], str]:
    """The manifest and the note of an auditor's copy, or the refusal ``<prefix>_not_copy`` /
    ``<prefix>_judge_copy``."""
    manifest = read_manifest(folder)
    if manifest is None:
        raise VerbatimError(f"{prefix}_not_copy", f"{folder} is not an audit copy (no {MANIFEST} of format "
                                                  f"{COPY_FORMAT}): it is the folder `valor audit-copy` made "
                                                  "for you")
    if manifest.get("store") is None:
        raise VerbatimError(f"{prefix}_judge_copy", f"{folder} is the copy of a judge (it has no store): an "
                                                    "auditor works in its own copy")
    try:
        return manifest, _copy_note(folder, manifest)
    except VerbatimError as exc:
        raise VerbatimError(f"{prefix}_not_copy", str(exc)) from None


def audit_return(folder: Path, data: bytes) -> dict[str, str]:
    """Save the auditor's return as ``folder/returned.json``, byte for byte, if it keeps the rules. A
    return that is refused leaves the earlier one untouched."""
    _, note = _auditor_copy(folder, "audit_return")
    try:
        parse_return(data, note)
    except VerbatimError as exc:
        raise VerbatimError(f"audit_return_{exc.code}", str(exc), **exc.extra) from None
    target = folder / RETURNED
    write_atomically(target, data)
    return {"file": str(target), "sha256": _sha(data)}


def audit_collect(source: Path, auditor: str, note: Path) -> dict[str, str]:
    """Copy an auditor's ``returned.json`` as it is to ``<working folder>/evidence/auditor-<id>.json``."""
    if not SIMPLE.fullmatch(auditor):
        raise VerbatimError("audit_collect_auditor", f"{auditor!r}: an auditor id is a simple name "
                                                     "(letters, digits, - and _)")
    if source.name != RETURNED:
        raise VerbatimError("audit_collect_name", f"{source}: the file to collect is the {RETURNED} the "
                                                  "auditor saved in its copy")
    if source.is_symlink():
        raise VerbatimError("audit_collect_symlink", f"{source} is a symbolic link: collect the file the "
                                                     "auditor saved")
    working = note.parent
    if source.parent.resolve().is_relative_to(working.resolve()):
        raise VerbatimError("audit_collect_inside_analysis", f"{source} is inside the working folder: an "
                                                              "auditor's return comes from its own copy")
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise VerbatimError("audit_collect_name", f"{source} cannot be read ({exc.strerror or exc}): the "
                                                  "auditor has not returned") from None
    _, text = _auditor_copy(source.parent, "audit_collect")
    try:
        parse_return(data, text)
    except VerbatimError as exc:
        raise VerbatimError(f"audit_collect_{exc.code}", str(exc), **exc.extra) from None
    target = working / "evidence" / f"auditor-{auditor}.json"
    write_atomically(target, data)
    return {"auditor": auditor, "file": str(target), "sha256": _sha(data)}


# ---- the brief of a judge ---------------------------------------------------------------------------


def _evidence_block(item: dict[str, Any], folder: Path) -> str:
    kind = item.get("kind")
    if kind == "valor":
        return f"valor {item.get('ref')}" + (f" {item['year']}" if item.get("year") else "")
    if kind == "cita":
        head = f"cita {item.get('source')}" + (f", {item['locator']}" if item.get("locator") else "")
        return f"{head}\n   «{item.get('quote')}»"
    if kind == "command":
        argv = item.get("argv") if isinstance(item.get("argv"), list) else []
        name = str(item.get("output") or "")
        path = evidence_file(folder, name)
        try:
            if path is None:
                raise OSError("outside the folder")
            data = path.read_bytes()
            if _sha(data) != item.get("sha256"):
                raise VerbatimError("judge_brief_output", f"{name} is not the output the answer saved (its "
                                                          "hash differs)")
            text = data.decode("utf-8").rstrip("\n")
        except (OSError, ValueError):
            raise VerbatimError("judge_brief_output", f"{name} is not a saved output beside the record") \
                from None
        return f"command {' '.join(str(a) for a in argv)}\n   output {name}:\n```\n{text}\n```"
    return f"{kind}"


def build_brief(record: dict[str, Any], qid: str, n: int, folder: Path) -> str:
    """What the judge of round ``n`` of question ``qid`` reads, built only from the record and the saved
    command outputs it names (read from ``folder``, the working folder). Never the thesis, the askers, the
    models, a path or the reason of an earlier round; and nothing of a copy or of the run, so it is the
    same today and in the vault when the scratch is gone."""
    if not SIMPLE.fullmatch(qid):
        raise VerbatimError("judge_brief_qid", f"{qid!r}: a question id is a simple name (letters, digits, "
                                               "- and _)")
    found = [q for q in record.get("questions", []) if isinstance(q, dict) and q.get("id") == qid]
    if not found:
        raise VerbatimError("judge_brief_question", f"the record has no question {qid!r}")
    rounds = found[0].get("rounds") if isinstance(found[0].get("rounds"), list) else []
    if not 1 <= n <= len(rounds) or not isinstance(rounds[n - 1], dict):
        raise VerbatimError("judge_brief_round", f"question {qid!r} has {len(rounds)} round(s): there is no "
                                                 f"round {n}")
    q, r = found[0], rounds[n - 1]
    outcome = r.get("outcome")
    if outcome == "no_lo_se":
        raise VerbatimError("judge_brief_withdrawn", f"round {n} of {qid!r} withdraws the claim: there is "
                                                     "nothing for a judge to rule on")
    parts = ["# Answer to judge", f"## Anchor\n\n{q.get('anchor')}", f"## Question\n\n{q.get('text')}",
             f"## Outcome\n\n{outcome}", f"## Answer\n\n{r.get('answer')}"]
    if outcome == "corregida":
        parts.append(f"## Change\n\n{r.get('change')}")
    if outcome == "disputada":
        positions = r.get("positions") or {}
        parts.append(f"## Positions\n\n- The note: {positions.get('nota')}\n- The other: "
                     f"{positions.get('contraria')}")
    evidence = [e for e in r.get("evidence") or [] if isinstance(e, dict)]
    shown = "\n".join(f"{i}. {_evidence_block(e, folder)}" for i, e in enumerate(evidence, start=1))
    parts.append(f"## Evidence\n\n{shown or 'none'}")
    return "\n\n".join(parts) + "\n"


def judge_brief(note: Path, record: dict[str, Any], qid: str, n: int, copy: Path) -> dict[str, str]:
    """Write the brief of round ``n`` of ``qid`` in the judge's copy and in the working folder."""
    manifest = read_manifest(copy)
    if manifest is None or manifest.get("store") is not None or (copy / RETURNED).exists():
        raise VerbatimError("judge_brief_not_judge_copy", f"{copy} is not the copy of a judge (an audit copy "
                                                          "without store, with no return of an auditor)")
    if shape := check_shape(record):
        raise VerbatimError("judge_brief_record", f"the record cannot be read ({shape[0].where}: "
                                                  f"{shape[0].message})")
    text = build_brief(record, qid, n, note.parent)  # says the question and round that are missing
    rounds = next(q for q in record["questions"] if q.get("id") == qid)["rounds"]
    if rounds[n - 1].get("verdict") is not None:
        raise VerbatimError("judge_brief_ruled", f"round {n} of {qid!r} has its verdict: if the answer "
                                                 "changed, it is a new round or a new judge")
    data = text.encode("utf-8")
    write_atomically(note.parent / "evidence" / f"judge-{qid}-{n}.md", data)
    target = copy / "briefs" / f"{qid}-{n}.md"
    write_atomically(target, data)
    return {"brief": str(target), "sha256": _sha(data)}


# ---- the check ---------------------------------------------------------------------------------------


def _read_return(folder: Path, auditor: str, audited: str, out: list[Problem]) -> list[dict[str, Any]] | None:
    where = f"auditors[{auditor}]"
    path = evidence_file(folder, f"evidence/auditor-{auditor}.json") if SIMPLE.fullmatch(auditor) else None
    if path is None:
        out.append(Problem("evidence_path", where, "the return of an auditor is the file evidence/auditor-"
                                                    "<id>.json inside the working folder"))
        return None
    try:
        data = path.read_bytes()
    except OSError:
        out.append(Problem("auditor_return_missing", where,
                           f"evidence/auditor-{auditor}.json is not there: run `valor audit-collect` on the "
                           "return of the auditor"))
        return None
    try:
        return parse_return(data, audited)["questions"]
    except VerbatimError as exc:
        out.append(Problem("auditor_return_invalid", where, f"evidence/auditor-{auditor}.json: {exc}"))
        return None


def _same_question(q: dict[str, Any], ret: dict[str, Any]) -> bool:
    return (q.get("type") == ret.get("type") and words(q.get("anchor") or "") == words(ret.get("anchor") or "")
            and words(q.get("text") or "") == words(ret.get("text") or "")
            and list(q.get("sources") or []) == list(ret.get("sources") or [])
            and (q.get("mandatory") or None) == (ret.get("mandatory") or None))


def check_verbatim(record: dict[str, Any], folder: Path, audited: str) -> list[Problem]:
    """The record holds the auditors' words and the judges' briefs of the engine (see the module)."""
    if shape := check_shape(record):
        return shape
    out: list[Problem] = []
    returns: dict[str, list[dict[str, Any]]] = {}
    for a in record["auditors"]:
        if (found := _read_return(folder, a["id"], audited, out)) is not None:
            returns[a["id"]] = found
    consumed: dict[str, set[int]] = {a: set() for a in returns}

    def take(auditor: str, fits) -> bool:
        for i, ret in enumerate(returns[auditor]):
            if i not in consumed[auditor] and fits(ret):
                consumed[auditor].add(i)
                return True
        return False

    merges: list[tuple[dict[str, Any], str]] = []
    for q in record["questions"]:
        where = f"questions[{q['id']}]"
        if q.get("imposed"):
            if q.get("mandatory"):
                out.append(Problem("imposed_mandatory", where, "a mandatory question is the auditor's own "
                                                               "words: it is never imposed on the record"))
            continue
        first, *others = q["askers"]
        if first in returns and not take(first, lambda ret, q=q: _same_question(q, ret)):
            out.append(Problem("question_not_returned", where,
                               f"auditor {first} did not return this question as it is written (type, anchor, "
                               "text and sources, to the letter): copy it from evidence/auditor-"
                               f"{first}.json, never reword it"))
        merges.extend((q, other) for other in others)
    for q, other in merges:  # after every exact match: a merge takes what is left of an auditor
        anchor = squash(q.get("anchor") or "")
        if other in returns and not take(other, lambda ret, anchor=anchor: squash(ret.get("anchor") or "") == anchor):
            out.append(Problem("merged_asker_not_returned", f"questions[{q['id']}]",
                               f"auditor {other} has no question left on this anchor to be merged into it"))
    for auditor, rets in returns.items():
        for i, ret in enumerate(rets):
            if i not in consumed[auditor]:
                out.append(Problem("returned_question_missing", f"auditors[{auditor}].questions[{i + 1}]",
                                   "the auditor asked this question and the record does not hold it as it is "
                                   f"written: {ret.get('text')!r}"))
    for q in record["questions"]:
        for n, r in enumerate(q["rounds"], start=1):
            if r.get("verdict") is None:
                continue
            out.extend(_check_brief(record, q["id"], n, r, folder))
    return out


def _check_brief(record: dict[str, Any], qid: str, n: int, r: dict[str, Any], folder: Path) -> list[Problem]:
    where = f"questions[{qid}].rounds[{n}]"
    path = evidence_file(folder, f"evidence/judge-{qid}-{n}.md") if SIMPLE.fullmatch(qid) else None
    if path is None:
        return [Problem("evidence_path", where, "the brief of a judge is the file evidence/judge-<id>-<n>.md "
                                                "inside the working folder")]
    try:
        data = path.read_bytes()
    except OSError:
        return [Problem("judge_brief_missing", where, f"evidence/judge-{qid}-{n}.md is not there: the judge "
                                                       "is given the brief `valor judge-brief` builds")]
    if r.get("brief_sha256") is None:
        return [Problem("judge_brief_missing", where, "the round does not say the brief its judge ruled on "
                                                       "(brief_sha256)")]
    if r["brief_sha256"] != _sha(data):
        return [Problem("judge_brief_hash", where, f"brief_sha256 is not the hash of evidence/judge-{qid}-"
                                                    f"{n}.md")]
    try:
        built = build_brief(record, qid, n, folder).encode("utf-8")
    except VerbatimError as exc:
        return [Problem("judge_brief_stale", where, f"the brief cannot be built from the record ({exc})")]
    if built != data:
        return [Problem("judge_brief_stale", where, "the answer changed after its judge ruled: dispatch a "
                                                    "new judge with a new brief")]
    return []
