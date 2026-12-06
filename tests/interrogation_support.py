"""A record of the interrogation that keeps every rule, to be broken one rule at a time by the tests."""

from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

AUDITED = """# Apple (AAPL)

## Resumen

Las ventas de 2023 fueron <!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->.

## 6. Fosos (Dorsey)

Apple tiene un foso amplio por su marca.

## 10. Lo que no sé

La cuota de mercado en servicios no la sé.
"""
THESES = {
    "A": "El foso es estrecho, no amplio. La marca no impide que los clientes cambien.",
    "B": "Las ventas están en su pico del ciclo. La caída de un año lo anuncia.",
    "C": "El balance esconde obligaciones. Las compras de acciones se financian con deuda.",
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def question(qid: str, askers: list[str], *, qtype: str = "juicio",
             anchor: str = "un foso amplio por su marca", mandatory: dict | None = None,
             rounds: list[dict] | None = None, withdrawn: str | None = None) -> dict:
    return {"id": qid, "askers": askers, "type": qtype, "anchor": anchor,
            "text": "¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría?", "mandatory": mandatory,
            "withdrawn": withdrawn,
            "rounds": rounds if rounds is not None else [backed()]}


def backed(outcome: str = "sostenida", verdict: str | None = "respaldada", **extra) -> dict:
    return {"outcome": outcome, "answer": "La cifra de ventas del motor lo muestra.",
            "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}], "change": None,
            "positions": None, "verdict": verdict, "reason": None, **extra}


def record(audited: str = AUDITED, questions: list[dict] | None = None) -> dict:
    return {"format": "valor-interrogation/2", "audited_note_sha256": sha(audited),
            "judge": {"model": "sonnet"},
            "auditors": [{"id": a, "model": m, "thesis": THESES[a]}
                         for a, m in (("A", "sonnet"), ("B", "opus"), ("C", "fable"))],
            "questions": questions if questions is not None else [question("q1", ["A"])]}


def run_with(world_run: dict, overrides=(), readings=(), share_counts=(), own_cash=()) -> dict:
    """The run of the world with judgements of its own (the frozen Apple has none)."""
    run = copy.deepcopy(world_run)
    run["judgements"] = {"overrides": [{"id": i, "effect": "applied"} for i in overrides],
                         "restatements": [], "basis_readings": [{"id": i} for i in readings],
                         "share_counts": [{"id": i} for i in share_counts],
                         "own_cash": [{"id": i} for i in own_cash]}
    return run


# ---- what the auditors returned and what the judges were briefed with ---------------------------------


def returned_by(rec: dict) -> dict[str, dict]:
    """What each auditor wrote, exactly as the record keeps it: its thesis and the questions it asked
    (a merged question is in the return of each asker; an imposed one is in none)."""
    out: dict[str, dict] = {a["id"]: {"thesis": a["thesis"], "questions": []} for a in rec["auditors"]}
    for q in rec["questions"]:
        if q.get("imposed"):
            continue
        for asker in q["askers"]:
            entry = {"type": q["type"], "anchor": q["anchor"], "text": q["text"],
                     "sources": list(q.get("sources", []))}
            if q.get("mandatory"):
                entry["mandatory"] = dict(q["mandatory"])
            out[asker]["questions"].append(entry)
    return out


def seal(folder: Path, rec: dict, returns: dict[str, dict] | None = None) -> dict:
    """Leave in ``folder/evidence`` the returns of the auditors and the brief of every round with a
    verdict, and put each brief's hash in its round: what the skill leaves for ``valor interrogation``."""
    from valor.verbatim import build_brief

    evidence = folder / "evidence"
    evidence.mkdir(exist_ok=True)
    for auditor, ret in (returns if returns is not None else returned_by(rec)).items():
        (evidence / f"auditor-{auditor}.json").write_text(json.dumps(ret, ensure_ascii=False),
                                                           encoding="utf-8")
    for q in rec["questions"]:
        for n, r in enumerate(q["rounds"], start=1):
            if r.get("verdict"):
                text = build_brief(rec, q["id"], n, folder)
                (evidence / f"judge-{q['id']}-{n}.md").write_bytes(text.encode("utf-8"))
                r["brief_sha256"] = sha(text)
    return rec


def write_record(note: Path, rec: dict, returns: dict[str, dict] | None = None) -> dict:
    """The record beside the note, with its evidence."""
    from valor.interrogation import record_path

    seal(note.parent, rec, returns)
    record_path(note).write_text(json.dumps(rec), encoding="utf-8")
    return rec


def fake_copy(folder: Path, note_text: str = AUDITED, *, judge: bool = False) -> Path:
    """The little an audit copy needs for ``audit-return``: its manifest and its note."""
    folder.mkdir(parents=True)
    (folder / "note.md").write_text(note_text, encoding="utf-8")
    (folder / "MANIFEST.json").write_text(json.dumps({
        "format": "valor-audit-copy/1", "note": "note.md", "run": "run.json", "check": "run.check.json",
        "sources": 0, "store": None if judge else "data/valor.sqlite", "files": ["note.md"]}),
        encoding="utf-8")
    return folder
