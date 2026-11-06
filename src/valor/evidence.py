"""What the checks of the auditors' words and the judges' briefs share: the refusal they raise, the guard of
the files of ``evidence/``, an atomic write and the manifest of an audit copy."""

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

RETURNED = "returned.json"
SIMPLE = re.compile(r"[A-Za-z0-9_-]+")


class VerbatimError(Exception):
    """A refusal with its own code; ``extra`` goes into the JSON error."""

    def __init__(self, code: str, message: str, **extra: Any):
        super().__init__(message)
        self.code, self.extra = code, extra


def sha256_bytes(data: bytes) -> str:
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


def read_manifest(folder: Path) -> dict[str, Any] | None:
    """The manifest of an audit copy, or ``None`` when ``folder`` is not one."""
    try:
        manifest = json.loads((folder / MANIFEST).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(manifest, dict) or manifest.get("format") != COPY_FORMAT:
        return None
    return manifest
