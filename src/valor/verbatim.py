"""The auditors' words and the judges' briefs, kept by the engine instead of by the analyst's care.

In the first real interrogation the analyst paraphrased the auditors' questions when it wrote them into
the record, and briefed the judges with the paraphrases, so the rulings were given on texts no auditor
wrote. The engine now checks what a model could get wrong:

* ``valor audit-return`` (``auditreturn``): the auditor saves its own return (as it sent it, or merged by
  ``--append`` into canonical JSON);
* ``valor audit-collect`` (``auditcollect``): the analyst takes it as it is into
  ``evidence/auditor-<id>.json``;
* ``valor judge-brief`` (``judgebrief``): the engine builds the brief of a round from the record;
* ``check_verbatim``, here, run by ``check_record``: every question of the record is a question of its
  first asker's return (type, anchor, text and sources, whitespace aside and case exact), each other asker
  of a merged question has asked that anchor, every returned question is in the record, and every round
  with a verdict was ruled on the brief the engine would build now from the record.

Known limit: the engine cannot tell whether the analyst wrote an auditor's ``returned.json`` itself. Only
the traces of the subagents show that.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from valor.auditreturn import ReturnError, parse_return
from valor.evidence import SIMPLE, VerbatimError, evidence_file, sha256_bytes, words
from valor.interrogation import Problem, check_shape, squash
from valor.judgebrief import build_brief


def _read_return(folder: Path, auditor: str, audited: str, out: list[Problem],
                 seen: dict[bytes, str]) -> list[dict[str, Any]] | None:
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
    if (other := seen.setdefault(data, auditor)) != auditor:
        out.append(Problem("auditor_return_duplicate", where,
                           f"evidence/auditor-{auditor}.json is the very file of auditor {other}: each "
                           "auditor writes its own return"))
        return None
    try:
        return parse_return(data, audited)["questions"]
    except ReturnError as exc:
        out.append(Problem("auditor_return_invalid", where, f"evidence/auditor-{auditor}.json: {exc}"))
        return None


def _same_question(q: dict[str, Any], ret: dict[str, Any]) -> bool:
    return (q.get("type") == ret.get("type")
            and words(q.get("anchor") or "") == words(ret.get("anchor") or "")
            and words(q.get("text") or "") == words(ret.get("text") or "")
            and list(q.get("sources") or []) == list(ret.get("sources") or [])
            and (q.get("mandatory") or None) == (ret.get("mandatory") or None))


def check_verbatim(record: dict[str, Any], folder: Path, audited: str) -> list[Problem]:
    """The record holds the auditors' words and the judges' briefs of the engine (see the module)."""
    if shape := check_shape(record):
        return shape
    out: list[Problem] = []
    returns: dict[str, list[dict[str, Any]]] = {}
    seen: dict[bytes, str] = {}
    for a in record["auditors"]:
        if (found := _read_return(folder, a["id"], audited, out, seen)) is not None:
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
                               f"auditor {first} did not return this question as it is written (type, "
                               "anchor, text and sources, to the letter): copy it from evidence/auditor-"
                               f"{first}.json, never reword it"))
        merges.extend((q, other) for other in others)
    for q, other in merges:  # after every exact match: a merge takes what is left of an auditor
        anchor = squash(q.get("anchor") or "")
        if other in returns and not take(
                other, lambda ret, anchor=anchor: not ret.get("mandatory")
                and squash(ret.get("anchor") or "") == anchor):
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
    if r["brief_sha256"] != sha256_bytes(data):
        return [Problem("judge_brief_hash", where, f"brief_sha256 is not the hash of evidence/judge-{qid}-"
                                                    f"{n}.md")]
    try:
        built = build_brief(record, qid, n, folder).encode("utf-8")
    except VerbatimError as exc:
        return [Problem("judge_brief_stale", where, f"the brief cannot be built from the record ({exc})")]
    if built != data:
        return [Problem("judge_brief_stale", where,
                        "the answer changed after its judge ruled: remove verdict, reason and brief_sha256 "
                        "from the round, run `valor judge-brief` again and dispatch a new judge; never keep "
                        "the old verdict")]
    return []
