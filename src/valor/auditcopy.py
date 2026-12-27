"""``valor audit-copy``: the copy of a run the auditors of the interrogation work on (spec: «Each gets a
copy of the run in a scratch directory (the note, run.json, check.json and the stored documents'
text) and the read-only valor commands … They never get vault access»).

The copy holds the note, the run with the paths of every stored text rewritten to the copy, the note's
check result, the text of every document and snapshot the run lists (each checked against the hash the
run recorded; the one exception is the PDF of a share count or an own cash, which has no text and is not
listed: its page is copied instead) and, if asked, a copy of the database for the read-only commands
(``valor --copy <copy> metrics ...``). It never reads the configuration and
never writes outside the folder it is given, which must be new or empty and outside the folder of the
analysis (the auditors must not reach the record of the interrogation or each other's copies). Before it
answers it checks the copied note against the copied run: a quotation that verifies in the original
verifies in the copy, or the copy is refused.
"""

from __future__ import annotations

import hashlib
import json
import os
import shlex
import shutil
import sqlite3
import tempfile
from collections.abc import Callable, Collection
from decimal import Decimal
from pathlib import Path
from typing import Any

from valor.imagemeasure import picture_of, recheck
from valor.interrogation import OTHER_PDFS, audited_path, cited_pages, page_source_text
from valor.notecheck import check_note, note_hash
from valor.pdf import text as pdf_text
from valor.runfile import OPTIONAL_JUDGEMENT_KINDS, check_path, load_run, sha256_file, write_json

MANIFEST = "MANIFEST.json"
FORMAT = "valor-audit-copy/1"


class AuditCopyError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _checked_id(entry: dict[str, Any], seen: set[str]) -> str:
    """The id a stored text is copied under: one plain file name, never twice (a run edited by hand
    could name ``../../x``, and the copy writes only inside its own folder)."""
    ident = entry.get("id")
    if not isinstance(ident, str) or not ident or ident in (".", "..") or Path(ident).name != ident \
            or "\\" in ident or ident in seen:
        raise AuditCopyError("audit_copy_bad_id", f"{ident!r}: a source id is one plain file name and "
                             "appears once in the run")
    seen.add(ident)
    return ident


# The judgements that cite a page of a PDF, by their key in ``judgements``: the prefix of the page in the copy
# (``sources/<prefix>-<id>.txt``) and what the messages call one.
PAGE_JUDGEMENTS = {"share_counts": ("share-count", "share count"), "own_cash": ("own-cash", "own cash"),
                   "printed_measures": ("printed-measure", "printed measure"),
                   "group_parts": ("group-part", "group part")}


# The lists of the run that keep the removed records of a kind, which a verdict may still name.
REMOVED = {"removed_measures": "printed_measures", "removed_group_parts": "group_parts"}


def _cited(run: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    """Every judgement of the run that cites a page, with the key of its kind in ``judgements``."""
    judgements = run.get("judgements") or {}
    return [(key, entry) for key in PAGE_JUDGEMENTS for entry in judgements.get(key, [])]


def _is_count_pdf(entry: dict[str, Any], run: dict[str, Any]) -> bool:
    """The entry ``report-tables`` writes for the PDF a judgement cites (a share count, an own cash, a printed
    measure or a part, and the other documents of a part), exactly as it writes it: no text (the page each
    cites is the source, copied as ``share-count-<id>`` and so on). Nothing else is skipped."""
    ident = entry.get("id")
    return (isinstance(ident, str) and entry.get("kind") == "pdf_report"
            and entry.get("url") == f"pdf:{ident}"
            and not entry.get("text_path") and entry.get("text_sha256") is None
            and any(ident == cited.get("pdf_sha256")
                    for _, c in _cited(run)
                    for cited in (c, *(c.get(key) or {} for key in OTHER_PDFS))))


def _copy_text(entry: dict[str, Any], folder: Path, seen: set[str]) -> dict[str, Any]:
    """The entry with its text copied into ``folder``, after checking it is the text the run recorded."""
    ident = _checked_id(entry, seen)
    source = Path(str(entry.get("text_path") or ""))
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise AuditCopyError("audit_copy_source_missing", f"{ident}: its stored text cannot be read "
                             f"({exc.strerror or exc}): fetch it again and rerun report-tables") from exc
    if _sha(data) != entry.get("text_sha256"):
        raise AuditCopyError("audit_copy_source_changed", f"{ident}: the stored text is not the one "
                             "the run recorded (its hash differs)")
    (folder / f"{ident}.txt").write_bytes(data)
    return dict(entry)


def _number_pages(texts: Path, folder: Path) -> None:
    """Every text of ``texts`` that marks its pages with form feeds (the text of a PDF), once more in
    ``folder`` with the page written before each one: a reader does not see a form feed. The sources
    themselves stay as the run recorded them."""
    for path in texts.iterdir():
        data = path.read_bytes()
        if b"\f" not in data:
            continue
        pages = data.removesuffix(b"\n").split(b"\f")
        folder.mkdir(exist_ok=True)
        (folder / path.name).write_bytes(b"".join(b"[PDF p. %d]\n%s\n" % (n, page)
                                                  for n, page in enumerate(pages, 1)))


def _count_name(entry: dict[str, Any], key: str = "share_counts") -> str:
    prefix, label = PAGE_JUDGEMENTS[key]
    ident = entry.get("id")
    if type(ident) is not int or ident < 1:  # a bool or a string would be a file name of its own
        raise AuditCopyError("audit_copy_bad_id", f"{ident!r}: the id of a {label} is a whole number")
    return f"{prefix}-{ident}"


def _copy_count_page(entry: dict[str, Any], folder: Path, seen: set[str], key: str,
                     tagged: Callable[[str, int], Decimal | None] | None = None,
                     data_dir: Path | None = None, company: str = "<company>") -> str:
    """The text of the pages a share count, an own cash, a printed measure or a part cites, copied as a
    source: the auditor and the judge can only read the copy, and the judgement stands on those pages. A PDF
    that is gone, unreadable or no longer the one the run recorded is no copy."""
    name = _count_name(entry, key)
    if name in seen:
        raise AuditCopyError("audit_copy_bad_id", f"{name!r}: a source id appears once in the run")
    seen.add(name)
    pdf, pages = Path(str(entry.get("pdf_path") or "")), cited_pages(entry)
    label = f"{PAGE_JUDGEMENTS[key][1]} {entry.get('id')}"
    if not pages or any(type(page) is not int for page in pages):
        raise AuditCopyError("audit_copy_bad_id", f"{label}: the cited page is a whole number, not "
                             f"{', '.join(map(repr, pages)) or 'none'}")
    try:
        found = sha256_file(pdf)
        if found != entry.get("pdf_sha256"):  # before the page is read: other bytes may have fewer pages
            raise AuditCopyError("audit_copy_source_changed", f"{label}: the PDF is not the one the run "
                                 "recorded (its hash differs)")
        text = page_source_text(pdf, entry)
    except (OSError, pdf_text.TextError) as exc:
        raise AuditCopyError("audit_copy_source_missing", f"{label}: the cited page cannot be read "
                             f"({getattr(exc, 'strerror', None) or exc}): the PDF is gone "
                             "or unreadable") from exc
    if entry.get("image"):
        _copy_picture(entry, folder, name, label, tagged, data_dir, company)
    data = text.encode("utf-8")
    (folder / f"{name}.txt").write_bytes(data)
    return _sha(data)


IMAGE_HEADING = "Leído en una imagen, no es texto del informe"


def _copy_picture(entry: dict[str, Any], folder: Path, name: str, label: str,
                  tagged: Callable[[str, int], Decimal | None] | None, data_dir: Path | None,
                  company: str) -> None:
    """The picture a figure was read from, copied beside the text of its page after every check of the
    record again, and, apart from the sources an answer can quote (``readings/``), the two returns and the
    check: what two readers copied is not text of the report."""
    if problems := recheck(entry, tagged, data_dir, company):
        raise AuditCopyError("audit_copy_picture_failed", "; ".join(f"{c}: {m}" for c, m in problems))
    image = entry["image"]
    found = picture_of(image, data_dir)
    try:
        (folder / f"{name}.png").write_bytes(Path(found or "").read_bytes())
    except OSError as gone:
        raise AuditCopyError("audit_copy_source_missing", f"{label}: the picture cannot be read "
                             f"({gone.strerror or gone})") from gone
    anchor = image["anchor"]
    said = [IMAGE_HEADING, f"Imagen: sources/{name}.png (p. {image['page']})"]
    said += [f"Lectura de {r['model']}: {json.dumps(r['reading'], ensure_ascii=False)}"
             for r in image["readings"]]
    said.append(f"Comprobación: {'; '.join(image['equations'])}; admite de {image['range'][0]} a "
                f"{image['range'][1]}")
    said.append("Sin contraste con las cuentas" if anchor is None else
                f"Contraste con las cuentas: {anchor['line']} {anchor['fiscal_year']} = {anchor['value']}")
    readings = folder.parent / "readings"
    readings.mkdir(exist_ok=True)
    (readings / f"{name}.txt").write_bytes(("\n".join(said) + "\n").encode("utf-8"))


NOT_IN_COPY = ("its picture and its page could not be checked and are not here: nothing in this copy backs "
               "this value")


def _pointing_at(run: dict[str, Any], folder: Path, hashes: dict[str, str]) -> dict[str, Any]:
    """The run with every stored text read from ``folder/sources``, and every judgement that cites a page
    reading its text there (its ``pdf_path`` is a path of the analyst's machine and does not travel)."""
    def point(entry: dict[str, Any]) -> dict[str, Any]:
        return {**entry, "text_path": str(folder / "sources" / f"{entry['id']}.txt")}

    def point_page(key: str, entry: dict[str, Any]) -> dict[str, Any]:
        kept = {k: v for k, v in entry.items() if k != "pdf_path"}
        for other in OTHER_PDFS:
            if kept.get(other):
                kept[other] = {k: v for k, v in kept[other].items() if k != "pdf_path"}
        name = _count_name(entry, key)
        if image := kept.get("image"):  # its picture is read in the copy, or nowhere
            there = str(folder / "sources" / f"{name}.png") if name in hashes else None
            kept["image"] = {**image, "path": there}
        if name not in hashes:  # a removed record whose page could not be copied
            if kept.get("image"):
                kept["not_in_copy"] = NOT_IN_COPY
            return kept
        return {**kept, "text_path": str(folder / "sources" / f"{name}.txt"), "text_sha256": hashes[name]}
    judgements = run.get("judgements") or {}
    # the PDF of a count has no text file in the copy: not listed, so nothing points at a missing file
    kept = [point(d) for d in run.get("documents", []) if not _is_count_pdf(d, run)]
    for gone, key in REMOVED.items():
        if removed := run.get(gone):
            run = {**run, gone: [point_page(key, e) for e in removed]}
    return {**run, "documents": kept,
            "snapshots": [point(s) for s in run.get("snapshots", [])],
            "judgements": {**judgements, **{key: [point_page(key, c) for c in judgements.get(key, [])]
                                            for key in PAGE_JUDGEMENTS
                                            if key in judgements or key not in OPTIONAL_JUDGEMENT_KINDS}}}


def _forget_paths(copied: Path, out: Path, documents: dict[str, str],
                  pictures: Collection[str] = ()) -> None:
    """The copied store holds paths of the analyst's machine (the stored documents, the PDF of a share
    count). Each document the run lists reads its text in the copy (``out/sources/<id>.txt``, so the tables
    of the copy say what the original's do); the other paths are blanked, as no read-only command opens
    them. A share count or an own cash shows the copy's own text of its page. The file is rebuilt
    (``VACUUM``): an UPDATE alone leaves the old paths in the free pages when ``secure_delete`` is off."""
    db = sqlite3.connect(copied, isolation_level=None)
    try:
        db.execute("BEGIN")
        db.execute("UPDATE document SET raw_path = '', text_path = ''")
        for url, ident in documents.items():
            db.execute("UPDATE document SET text_path = ? WHERE url = ?",
                       (str(out / "sources" / f"{ident}.txt"), url))
        db.execute("UPDATE share_count SET pdf_path = 'sources/share-count-' || id || '.txt'")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'own_cash'").fetchone():
            db.execute("UPDATE own_cash SET pdf_path = 'sources/own-cash-' || id || '.txt'")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'printed_measure'"
                      ).fetchone():
            db.execute("UPDATE printed_measure SET pdf_path = 'sources/printed-measure-' || id || '.txt'")
        if db.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'group_part'").fetchone():
            db.execute("UPDATE group_part SET pdf_path = 'sources/group-part-' || id || '.txt'")
            db.execute("UPDATE group_part SET settled_by = json_set(settled_by, '$.pdf_path', '') "
                       "WHERE settled_by IS NOT NULL")
            db.execute("UPDATE group_lender SET pdf_path = ''")
        if "image" in {row[1] for row in db.execute("PRAGMA table_info(printed_measure)")}:
            for (ident,) in db.execute("SELECT id FROM printed_measure WHERE image IS NOT NULL").fetchall():
                name = f"sources/printed-measure-{ident}.png"  # empty when the copy holds no file
                db.execute("UPDATE printed_measure SET image = json_set(image, '$.path', ?) WHERE id = ?",
                           (name if name in pictures else "", ident))
        db.execute("COMMIT")
        db.execute("VACUUM")
    finally:
        db.close()


def audit_copy(note: Path, run_path: Path, out: Path, store: Path | None = None,
               follow_up: bool = False,
               tagged: Callable[[str, int], Decimal | None] | None = None,
               data_dir: Path | None = None) -> dict[str, Any]:
    """Make the copy in ``out``; the manifest of what is in it. It is built in a temporary folder beside
    ``out`` and renamed at the end: whatever fails, nothing is left where the copy was to go. A
    ``follow_up`` copy, for what was recorded or answered after the panel, holds the note the auditors read,
    on which their questions are anchored, with the run as it is now."""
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
    if original.get("run_sha256") != sha256_file(run_path):
        raise AuditCopyError("run_changed_since_check", "the run file is not the one check-note checked "
                             "the note against (its hash differs): run check-note again")
    if follow_up and not audited_path(note).is_file():
        raise AuditCopyError("audit_copy_no_audited", f"{audited_path(note)} is not there: a follow-up adds "
                             "to an interrogation that was made")
    out.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(dir=out.parent, prefix=f".{out.name}.", suffix=".tmp"))
    try:
        texts = work / "sources"
        texts.mkdir()
        seen: set[str] = set()
        for entry in [*run.get("documents", []), *run.get("snapshots", [])]:
            if _is_count_pdf(entry, run):
                _checked_id(entry, seen)  # one entry, once, like any source; its page is copied below
                continue
            _copy_text(entry, texts, seen)
        _number_pages(texts, work / "pages")  # before the page sources, which number their own
        hashes = {}
        company = run.get("ticker") or run.get("company_id") or "<company>"
        for key, entry in _cited(run):
            hashes[_count_name(entry, key)] = _copy_count_page(entry, texts, seen, key, tagged, data_dir,
                                                               company)
        for gone, key in REMOVED.items():
            for entry in run.get(gone, []):  # an answer already judged may stand on one
                try:
                    name = _count_name(entry, key)
                    theirs = entry.get("company")  # a competitor's: not held to these accounts
                    hashes[name] = _copy_count_page(entry, texts, seen, key, None if theirs else tagged,
                                                    data_dir, company)
                except AuditCopyError:
                    pass  # its PDF is gone or odd: nothing of it travels
        (work / note.name).write_bytes((audited_path(note) if follow_up else note).read_bytes())
        shutil.copyfile(checked, check_path(work / run_path.name))
        if store is not None:
            (work / "data").mkdir()
            with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as source, \
                    sqlite3.connect(work / "data" / "valor.sqlite") as target:
                source.backup(target)  # a consistent copy, even while valor writes
            _forget_paths(work / "data" / "valor.sqlite", out,
                          {d["url"]: d["id"] for d in run.get("documents", []) if d.get("url")},
                          {f"sources/{p.name}" for p in texts.glob("*.png")})
        write_json(work / run_path.name, _pointing_at(run, work, hashes))
        again = check_note(text, _pointing_at(run, work, hashes))
        if not follow_up and not again.ok:
            first = again.findings[0]
            raise AuditCopyError("audit_copy_check_failed", "the note does not pass today's check-note "
                                 f"(line {first.line}: {first.message}): run `valor check-note` on it again "
                                 "and mend it before the copy; if it passes there, the copy is not what "
                                 "was checked")
        write_json(work / run_path.name, _pointing_at(run, out, hashes))
        files = sorted([*(str(p.relative_to(work)) for p in work.rglob("*") if p.is_file()), MANIFEST])
        manifest = {"format": FORMAT, "note": note.name, "run": run_path.name,
                    "check": check_path(work / run_path.name).name, "sources": len(list(texts.iterdir())),
                    "store": "data/valor.sqlite" if store is not None else None,
                    "read_only_commands": f"valor --copy {shlex.quote(str(out))} <command> ..."
                    if store is not None else None,
                    "files": files, **({"follow_up": True} if follow_up else {})}
        write_json(work / MANIFEST, manifest)
        if out.exists():
            out.rmdir()  # the empty folder it was asked to fill
        os.replace(work, out)
    except BaseException:
        shutil.rmtree(work, ignore_errors=True)
        raise
    return {**manifest, "folder": str(out)}
