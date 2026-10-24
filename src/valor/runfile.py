"""The file of a run (``<note>.json``): what the engine said, kept beside the note.

``valor report-tables --run PATH`` writes it; ``render-note``, ``check-note``, ``render-pdf`` and
``check-pdf`` read it and nothing else from the engine, so they need no database and no network, and
a note is checked against the figures it was written from even if the store has moved on since.
The check result sits beside it: ``<stem>.json`` and ``<stem>.check.json``.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from valor.store import Document

RUN_FORMAT = "valor-run/1"
NOTE_KEYS = ("references", "tables", "order")  # what the commands on a note read from the run
# The tables a note cannot go without: the key figures and the mapping overrides (a judgement, J) the
# figures were read with. ``check-note`` fails a note that lacks one the run has.
REQUIRED_TABLES = ("summary_figures", "overrides")
CHECK_SUFFIX = ".check.json"


class RunFileError(Exception):
    """The run file is missing, is not JSON or is not a run of this engine."""


def document_id(doc: Document) -> str:
    """The name a note cites a stored document by: the accession of a filing, or the folder name the
    document was stored under when it has none."""
    return doc.accession or f"doc-{hashlib.sha256(doc.url.encode()).hexdigest()[:12]}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def document_entries(documents: Iterable[Document]) -> list[dict[str, Any]]:
    """What a citation may point at: id, kind, URL, filing date, the stored text and its hash. A
    text that is not on disk any more is listed without a hash, so a citation to it fails loudly."""
    out = []
    for doc in documents:
        path = Path(doc.text_path)
        out.append({"id": document_id(doc), "kind": doc.kind, "url": doc.url, "filed": doc.filed,
                    "text_path": str(path),
                    "text_sha256": sha256_file(path) if path.is_file() else None})
    return sorted(out, key=lambda entry: entry["id"])


def build_run(*, company: str, ticker: str | None, company_id: str, as_of: str,
              params: dict[str, Any], order: list[str], tables: dict[str, str],
              references: dict[str, dict[str, Any]], documents: list[dict[str, Any]],
              snapshots: list[dict[str, Any]], engine: str) -> dict[str, Any]:
    return {"format": RUN_FORMAT, "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "references": references, "documents": documents,
            "snapshots": snapshots}


def write_text(path: Path, text: str) -> None:
    """Whole or not at all: a reader never sees half a file. A symlink is followed (the file it
    points to is the one that changes) and the file keeps its mode."""
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(text, encoding="utf-8", newline="")
    if path.exists():
        shutil.copymode(path, tmp)
    os.replace(tmp, path)


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def load_run(path: Path) -> dict[str, Any]:
    try:
        run = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        raise RunFileError(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    except ValueError as exc:
        raise RunFileError(f"{path}: not valid JSON ({exc})") from exc
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        found = run.get("format") if isinstance(run, dict) else type(run).__name__
        raise RunFileError(f"{path}: not a run file of this engine (format {found!r}, "
                           f"expected {RUN_FORMAT!r}): run `valor report-tables ... --run {path}`")
    missing = [key for key in NOTE_KEYS if key not in run]
    if missing:
        raise RunFileError(f"{path}: the run file lacks {', '.join(missing)}: run "
                           f"`valor report-tables ... --run {path}` again")
    return run


def snapshots_of(path: Path) -> list[dict[str, Any]]:
    """The snapshots already registered in the run file at ``path``, if there is one: a new
    ``report-tables --run`` keeps them, because what was stored is not the engine's to forget."""
    try:
        return list(load_run(path)["snapshots"])
    except (RunFileError, KeyError):
        return []


def check_path(run_path: Path) -> Path:
    """``<stem>.check.json`` beside ``<stem>.json``."""
    return run_path.with_name(run_path.stem + CHECK_SUFFIX)
