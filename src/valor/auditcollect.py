"""``valor audit-collect <copy>/returned.json --auditor A --note <note>``: the analyst takes the return an
auditor saved with ``valor audit-return`` as it is into ``<working folder>/evidence/auditor-<id>.json``."""

from __future__ import annotations

from pathlib import Path

from valor.auditreturn import ReturnError, auditor_copy, parse_return
from valor.evidence import (
    RETURNED,
    SIMPLE,
    VerbatimError,
    sha256_bytes,
)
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
    _, text = auditor_copy(source.parent, "audit_collect_not_copy", "audit_collect_judge_copy")
    try:
        parse_return(data, text)
    except ReturnError as exc:
        code = "audit_collect_unreadable" if exc.kind == "unreadable" else "audit_collect_invalid"
        raise VerbatimError(code, str(exc), problems=exc.problems) from None
    target = working / "evidence" / f"auditor-{auditor}.json"
    for other in sorted(target.parent.glob("auditor-*.json")):
        if other.is_symlink() or not other.is_file():
            raise VerbatimError("audit_collect_evidence", f"{other} is not a plain file: something odd is in "
                                                         "evidence/, look at it before collecting")
        if other != target and other.read_bytes() == data:
            raise VerbatimError("audit_collect_duplicate", f"{source} is the very return of {other.name}: "
                                                          "each auditor writes its own")
    write_bytes(target, data)
    return {"auditor": auditor, "file": str(target), "sha256": sha256_bytes(data)}
