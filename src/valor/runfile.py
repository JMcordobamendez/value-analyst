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
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any

from valor.http import redact_url_secrets
from valor.marks import legend_entries
from valor.store import Document
from valor.template import TEMPLATE_VERSION

RUN_FORMAT = "valor-run/1"
# what the commands on a note read from the run, and the type each must have
NOTE_KEYS = {"references": dict, "tables": dict, "order": list}
# The tables a note cannot go without: the key figures and the mapping overrides (a judgement, J) the
# figures were read with; the table of the parts. ``check-note`` fails a note that lacks one the run has.
REQUIRED_TABLES = ("summary_figures", "overrides", "sum_of_parts")
CHECK_SUFFIX = ".check.json"
# What the note must answer for, beside its figures: the judgements the engine applied on the skill's
# word (the mapping overrides, the readings of an accounting-basis change) and the figures a later
# filing restated. The interrogation asks one mandatory question for each judgement (Plan 4).
# The own cash of a company that keeps its clients' money is the fifth (Plan 8).
# A property company adds its kind, answered by hand, and the figures recorded from its report (spec of real
# estate, F); a company with parts recorded adds them (spec of the sum of the parts, F). A run lists these
# three only when it has any: the run of any other company is as before.
OPTIONAL_JUDGEMENT_KINDS = ("company_kind", "printed_measures", "group_parts")
JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings", "share_counts", "own_cash",
                   *OPTIONAL_JUDGEMENT_KINDS)


class RunFileError(Exception):
    """The run file is missing, is not JSON or is not a run of this engine."""


def document_id(doc: Document) -> str:
    """The name a note cites a stored document by: the accession of a filing, or the folder name the
    document was stored under when it has none."""
    return doc.accession or f"doc-{hashlib.sha256(doc.url.encode()).hexdigest()[:12]}"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def web_address(value: Any) -> str | None:
    """``value`` when it is an http or https address that parses, else ``None``: a string of any other
    shape is never shown as an address."""
    from urllib.parse import urlsplit

    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
        return value if parts.scheme in ("http", "https") and parts.hostname else None
    except ValueError:
        return None


def document_entries(documents: Iterable[Document]) -> list[dict[str, Any]]:
    """What a citation may point at: id, kind, URL, filing date, the stored text and its hash. A
    text that is not on disk any more is listed without a hash, so a citation to it fails loudly."""
    out = []
    for doc in documents:
        path = Path(doc.text_path)
        entry = {"id": document_id(doc), "kind": doc.kind, "url": doc.url, "filed": doc.filed,
                 "fetched_on": doc.fetched_on}
        # a PDF report is stored under the key ``pdf:<sha>`` (the store finds it by ``url``): the address
        # its import declared goes apart, for the sources table
        if doc.kind == "pdf_report" and (address := web_address((doc.detail or {}).get("url"))):
            entry["address"] = redact_url_secrets(address)  # the run goes to the auditors
        out.append({**entry,
                    "text_path": str(path),
                    "text_sha256": sha256_file(path) if path.is_file() else None})
    return sorted(out, key=lambda entry: entry["id"])


def build_run(*, company: str, ticker: str | None, company_id: str, as_of: str,
              params: dict[str, Any], order: list[str], tables: dict[str, str],
              references: dict[str, dict[str, Any]], documents: list[dict[str, Any]],
              snapshots: list[dict[str, Any]], engine: str,
              judgements: dict[str, list[dict[str, Any]]] | None = None,
              kind: dict[str, Any] | None = None,
              removed_measures: list[dict[str, Any]] | None = None,
              removed_group_parts: list[dict[str, Any]] | None = None,
              removed_share_counts: list[dict[str, Any]] | None = None,
              financial: list[str] | None = None, parts_shown: list[str] | None = None,
              conditions: list[str] | None = None) -> dict[str, Any]:
    """``kind``: that of a company that is not ordinary by rule. ``removed_measures``: the id and group of the
    recorded figures not in force, which a verdict of the interrogation may still name.
    ``removed_group_parts``: the records of the parts that are not in the table, removed or not, whole: an
    answer already judged may stand on their pages.
    ``removed_share_counts``: id and cross-check of the removed counts that rested on a figure.
    ``financial``: the companies of the run that were a bank or an insurer when it was made.
    ``parts_shown``: the figures of the sum of the parts that a table of this run file has printed.
    ``conditions``: what of the company its changes of standard need (``breaks.conditions``), as the engine
    told it: ``check-note`` reads it and does not work it out again."""
    listed = {name: list((judgements or {}).get(name, ())) for name in JUDGEMENT_KINDS}
    return {"format": RUN_FORMAT,
            "template_version": TEMPLATE_VERSION,
            "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "legend": legend_entries(tables.values()), "references": references,
            "documents": documents,
            "snapshots": snapshots,
            "judgements": {name: found for name, found in listed.items()
                           if found or name not in OPTIONAL_JUDGEMENT_KINDS},
            **({"kind": kind} if kind else {}),
            **({"removed_measures": removed_measures} if removed_measures else {}),
            **({"removed_group_parts": removed_group_parts} if removed_group_parts else {}),
            **({"removed_share_counts": removed_share_counts} if removed_share_counts else {}),
            **({"financial": financial} if financial else {}),
            **({"parts_shown": parts_shown} if parts_shown else {}),
            **({"conditions": conditions} if conditions else {})}


def judgements_of(run: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The judgements a run says its note must answer for, by kind; a run written before Plan 4 has
    none of them (an empty list each), and a damaged entry is an error, never skipped."""
    found = run.get("judgements", {})
    if not isinstance(found, dict):
        raise RunFileError(f"'judgements' must be an object, not {type(found).__name__}: run "
                           "`valor report-tables ... --run` again")
    out = {}
    for kind in JUDGEMENT_KINDS:
        items = found.get(kind, [])
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise RunFileError(f"'judgements.{kind}' must be a list of entries: run "
                               "`valor report-tables ... --run` again")
        out[kind] = items
    return out


def restated_figures(accounts: dict[str, Any]) -> list[dict[str, Any]]:
    """Every figure of the accounts a later filing restated, with the two reports: the note cites the
    restating report (spec: "``restated`` with the original value and the cited restatement note")."""
    out = []
    for line in accounts["lines"]:
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" in (cell.get("flags") or ()) and cell.get("value") is not None:
                detail = cell.get("detail") or {}
                out.append({"line_item": line["line_item"], "fiscal_year": int(year),
                            "original_document": detail.get("original_document"),
                            "restated_in": detail.get("restated_in")})
    return out


def _give_mode(path: Path, tmp: Path) -> None:
    if path.exists():
        shutil.copymode(path, tmp)
    else:  # mkstemp makes it private; a new file gets the mode any other file would
        mask = os.umask(0)
        os.umask(mask)
        tmp.chmod(0o666 & ~mask)


def write_text(path: Path, text: str) -> None:
    """Whole or not at all: a reader never sees half a file. A symlink is followed (the file it
    points to is the one that changes) and the file keeps its mode. The temporary file has a name
    of its own, so two writes to one path do not meet, and none is left behind if the write fails."""
    path = path.resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(text)
        _give_mode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_bytes(path: Path, data: bytes) -> None:
    """Whole or not at all, for a file that is not text (the PDF): a temporary of its own beside it
    (created new, never through a link), then ``os.replace``; none is left behind if it fails."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    tmp = Path(name)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        _give_mode(path, tmp)
        os.replace(tmp, path)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise


def write_json(path: Path, payload: object) -> None:
    write_text(path, json.dumps(payload, indent=2, ensure_ascii=False) + "\n")


def load_run(path: Path, *, naming: bool = False) -> dict[str, Any]:
    """The run file at ``path``, checked. ``naming``: for ``name-source`` alone, which has to be able to
    replace a name that breaks the rules; only the shape of the names is checked."""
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
    missing = [key for key, kind in NOTE_KEYS.items() if not isinstance(run.get(key), kind)]
    if missing:
        raise RunFileError(f"{path}: the run file lacks (or has damaged) {', '.join(missing)}: run "
                           f"`valor report-tables ... --run {path}` again")
    if "snapshots" in run:
        _checked_snapshots(run["snapshots"], path)
    if "source_names" in run:
        _checked_names(run["source_names"], path, rules=not naming)
    if "legend" in run:
        _checked_legend(run["legend"], path)
    elif run.get("template_version") == 2:
        raise RunFileError(f"{path}: a version-2 run lacks its 'legend': run "
                           f"`valor report-tables ... --run {path}` again")
    if "kind" in run and not (isinstance(run["kind"], dict) and isinstance(run["kind"].get("kind"), str)):
        raise RunFileError(f"{path}: 'kind' must be the kind of company: run "
                           f"`valor report-tables ... --run {path}` again")
    judgements_of(run)  # a damaged list is this error, not an internal one at the first read
    return run


def _checked_snapshots(snapshots: object, path: Path) -> list[dict[str, Any]]:
    if not isinstance(snapshots, list) or not all(isinstance(item, dict) for item in snapshots):
        raise RunFileError(f"{path}: 'snapshots' must be a list of entries, not "
                           f"{type(snapshots).__name__}: fix or remove it by hand")
    return snapshots


def _checked_legend(legend: object, path: Path) -> None:
    ok = isinstance(legend, list) and all(
        isinstance(e, dict) and isinstance(e.get("mark"), str) and isinstance(e.get("text"), str)
        for e in legend)
    if not ok:
        raise RunFileError(f"{path}: 'legend' must be a list of {{mark, text}} entries: run "
                           f"`valor report-tables ... --run {path}` again")


def snapshots_of(path: Path) -> list[dict[str, Any]]:
    """The snapshots already registered in the run file at ``path``, if there is one: a new
    ``report-tables --run`` keeps them, because what was stored is not the engine's to forget. A
    run whose snapshots are not a list is an error, not something to rewrite."""
    run = read_json_file(path)
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        return []
    return list(_checked_snapshots(run.get("snapshots", []), path))


def _checked_names(names: Any, path: Path, *, rules: bool = True) -> dict[str, str]:
    from valor.printrefs import name_problem, same_name  # they need this module

    if not isinstance(names, dict) or not all(isinstance(n, str) for n in names.values()):
        raise RunFileError(f"{path}: 'source_names' must be an object of names: use `valor name-source`")
    given = list(names.values()) if rules else []
    for i, name in enumerate(given):
        if problem := name_problem(name, None):
            raise RunFileError(f"{path}: 'source_names' has {name!r}: {problem}")
        if any(same_name(name, other) for other in given[:i]):
            raise RunFileError(f"{path}: 'source_names' gives {name!r} to two sources")
    return names


def source_names_of(path: Path) -> dict[str, str]:
    """The names given to the sources of the run at ``path`` (``valor name-source``), if there is one: a
    new ``report-tables --run`` keeps them, as it keeps the snapshots."""
    run = read_json_file(path)
    if not isinstance(run, dict) or run.get("format") != RUN_FORMAT:
        return {}
    return dict(_checked_names(run.get("source_names", {}), path))


def read_json_file(path: Path) -> object:
    """The JSON in the file, or ``None`` if there is no file; a file that is not JSON raises
    ``RunFileError``."""
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except OSError as exc:
        raise RunFileError(f"{path}: cannot be read ({exc.strerror or exc})") from exc
    except ValueError as exc:
        raise RunFileError(f"{path}: not valid JSON ({exc})") from exc


def check_path(run_path: Path) -> Path:
    """``<stem>.check.json`` beside ``<stem>.json``."""
    return run_path.with_name(run_path.stem + CHECK_SUFFIX)
