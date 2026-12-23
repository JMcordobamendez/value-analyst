"""``valor audit-collect <copy>/returned.json --auditor A --note <note>``: the analyst takes the return an
auditor saved with ``valor audit-return`` as it is into ``<working folder>/evidence/auditor-<id>.json``."""

from __future__ import annotations

import json
from pathlib import Path

from valor.auditreturn import ReturnError, _canonical, auditor_copy, parse_return
from valor.evidence import (
    RETURNED,
    SIMPLE,
    VerbatimError,
    sha256_bytes,
)
from valor.interrogation import FROZEN, audited_path, turn_of
from valor.runfile import write_bytes


def audit_collect(source: Path, auditor: str, note: Path) -> dict[str, str]:
    """Copy an auditor's ``returned.json`` as it is to ``<working folder>/evidence/auditor-<id>.json``,
    over the earlier copy of that auditor (a re-dispatch returns again: the latest return counts)."""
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
    except FileNotFoundError:
        raise VerbatimError("audit_collect_missing", f"{source} is not there: the auditor has not returned "
                                                    "(it runs `valor audit-return`)") from None
    except OSError as exc:
        raise VerbatimError("audit_collect_unreadable",
                            f"{source} cannot be read ({exc.strerror or exc})") from None
    manifest, text = auditor_copy(source.parent, "audit_collect_not_copy", "audit_collect_judge_copy")
    try:
        ret = parse_return(data, text)
    except ReturnError as exc:
        code = "audit_collect_unreadable" if exc.kind == "unreadable" else "audit_collect_invalid"
        raise VerbatimError(code, str(exc), problems=exc.problems) from None
    audited = audited_path(note)
    if not manifest.get("follow_up") and audited.is_file() and audited.read_bytes() != text.encode("utf-8"):
        raise VerbatimError("audit_collect_not_audited", "the note of this copy is not the one the auditors "
                                                         "read: its return would replace their panel; what "
                                                         "was recorded or answered later takes a copy made "
                                                         "with `audit-copy --follow-up`, and a new panel "
                                                         "takes the present note copied to the .audited.md "
                                                         "first")
    for q in ret["questions"]:
        if item := q.get("mandatory"):
            whose = "ABC"[turn_of(item["kind"], item["id"])]
            if auditor != whose:
                raise VerbatimError("audit_collect_turn", f"the {item['kind']} {item['id']} is the turn of "
                                                          f"auditor {whose}, not of auditor {auditor}")
    target = working / "evidence" / f"auditor-{auditor}.json"
    for other in sorted(target.parent.glob("auditor-*.json")):
        if other.is_symlink() or not other.is_file():
            raise VerbatimError("audit_collect_evidence", f"{other} is not a plain file: something odd is in "
                                                         "evidence/, look at it before collecting")
        if other != target and other.read_bytes() == data:
            raise VerbatimError("audit_collect_duplicate", f"{source} is the very return of {other.name}: "
                                                          "each auditor writes its own")
    if manifest.get("follow_up"):
        data = _added(ret, target)
    write_bytes(target, data)
    return {"auditor": auditor, "file": str(target), "sha256": sha256_bytes(data)}


def _added(ret: dict, target: Path) -> bytes:
    """The earlier return of the auditor with the questions of its follow-up after them: only mandatory
    questions it has not asked yet (a judgement has one turn, so no other auditor has); of a group or of the
    kind, with what no question of its own asked."""
    if not target.is_file():
        raise VerbatimError("audit_collect_no_earlier", f"{target} is not there: a follow-up adds to the "
                                                        "return the auditor gave in the panel")
    kept = json.loads(target.read_bytes())
    before = [q["mandatory"] for q in kept["questions"] if q.get("mandatory")]
    items = [q.get("mandatory") for q in ret["questions"]]
    if any(not i or (i["kind"] in FROZEN and not i.get("asked")) for i in items):
        raise VerbatimError("audit_collect_follow_up", "a follow-up holds only mandatory questions that "
                                                       "nobody was asked, as `valor audit-return` saved them")
    added = []
    for q, item in zip(ret["questions"], items, strict=True):
        same = [b.get("asked") for b in before if (b["kind"], b["id"]) == (item["kind"], item["id"])]
        if item["kind"] not in FROZEN:
            left = not same
        elif item["kind"] == "company_kind":
            left = item["asked"] not in same
        else:
            seen = {i for asked in same for i in asked}
            keep = [n for n, i in enumerate(item["asked"]) if i not in seen]
            left = bool(keep)
            item["asked"] = [item["asked"][n] for n in keep]
            item["listed"] = [item["listed"][n] for n in keep]
        if not left:
            raise VerbatimError("audit_collect_follow_up", f"all of {item['kind']} {item['id']} has its "
                                                           "question already")
        added.append(q)
    return _canonical({**kept, "questions": [*kept["questions"], *added]})
