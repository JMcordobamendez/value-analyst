"""``valor audit-copy``: the copy of a run the auditors of the interrogation work on (spec: «Each gets a
copy of the run in a scratch directory (the note, run.json, check.json and the stored documents'
text) and the read-only valor commands … They never get vault access»).

The copy holds the note, the run with the paths of every stored text rewritten to the copy, the note's
check result, the text of every document and snapshot the run lists (each checked against the hash the
run recorded) and, if asked, a copy of the database for the read-only commands
(``VALOR_DATA_DIR=<copy>/data VALOR_OFFLINE=1 valor metrics ...``). It never reads the configuration and
never writes outside the folder it is given, which must be new or empty and outside the folder of the
analysis (the auditors must not reach the record of the interrogation or each other's copies). Before it
answers it checks the copied note against the copied run: a quotation that verifies in the original
verifies in the copy, or the copy is refused.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from valor.notecheck import check_note, note_hash
from valor.runfile import check_path, load_run, write_json

MANIFEST = "MANIFEST.json"
FORMAT = "valor-audit-copy/1"


class AuditCopyError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _copy_text(entry: dict[str, Any], folder: Path) -> dict[str, Any]:
    """The entry with its text copied into ``folder``, after checking it is the text the run recorded."""
    source = Path(str(entry.get("text_path") or ""))
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise AuditCopyError("audit_copy_source_missing", f"{entry['id']}: its stored text cannot be read "
                             f"({exc.strerror or exc}): fetch it again and rerun report-tables") from exc
    if _sha(data) != entry.get("text_sha256"):
        raise AuditCopyError("audit_copy_source_changed", f"{entry['id']}: the stored text is not the one "
                             "the run recorded (its hash differs)")
    target = folder / f"{entry['id']}.txt"
    target.write_bytes(data)
    return {**entry, "text_path": str(target)}


def audit_copy(note: Path, run_path: Path, out: Path, store: Path | None = None) -> dict[str, Any]:
    """Make the copy in ``out``; the manifest of what is in it."""
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise AuditCopyError("audit_copy_not_empty", f"{out} exists and is not an empty folder: the copy "
                             "goes in a new one")
    if out.resolve().is_relative_to(note.parent.resolve()):
        raise AuditCopyError("audit_copy_inside_analysis", f"{out} is inside the folder of the analysis: "
                             "the copy goes in a scratch folder of its own (mktemp -d), where an auditor "
                             "cannot reach the note's record or the other copies")
    run = load_run(run_path)
    text = note.read_bytes().decode("utf-8")
    checked = check_path(run_path)
    original = json.loads(checked.read_text(encoding="utf-8")) if checked.is_file() else None
    if not isinstance(original, dict):
        raise AuditCopyError("note_not_checked", f"{checked} is missing: run check-note before the "
                             "interrogation (the auditors read its result)")
    if original.get("ok") is not True:
        raise AuditCopyError("note_not_checked", f"the last check-note of this run failed ({checked}): fix "
                             "the note and check it again before the interrogation")
    if original.get("note_sha256") != note_hash(text):
        raise AuditCopyError("note_changed_since_check", "the note is not the one check-note checked (its "
                             "hash differs): run check-note again before the interrogation")
    out.mkdir(parents=True, exist_ok=True)
    texts = out / "sources"
    texts.mkdir()
    copied = {**run,
              "documents": [_copy_text(d, texts) for d in run.get("documents", [])],
              "snapshots": [_copy_text(s, texts) for s in run.get("snapshots", [])]}
    (out / note.name).write_bytes(note.read_bytes())
    write_json(out / run_path.name, copied)
    shutil.copyfile(checked, check_path(out / run_path.name))
    if store is not None:
        (out / "data").mkdir()
        with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as source, \
                sqlite3.connect(out / "data" / "valor.sqlite") as target:
            source.backup(target)  # a consistent copy, even while valor writes
    again = check_note(text, copied)
    if original.get("ok") is True and not again.ok:
        first = again.findings[0]
        raise AuditCopyError("audit_copy_check_failed", "the note does not pass check-note in the copy "
                             f"(line {first.line}: {first.message}): the copy is not what was checked")
    files = sorted([*(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()), MANIFEST])
    manifest = {"format": FORMAT, "note": note.name, "run": run_path.name,
                "check": check_path(out / run_path.name).name, "sources": len(list(texts.iterdir())),
                "store": "data/valor.sqlite" if store is not None else None,
                "read_only_commands": f"VALOR_DATA_DIR={out / 'data'} VALOR_OFFLINE=1 valor <command> ..."
                if store is not None else None,
                "files": files}
    write_json(out / MANIFEST, manifest)
    return {**manifest, "folder": str(out)}
