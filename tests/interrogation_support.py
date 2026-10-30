"""A record of the interrogation that keeps every rule, to be broken one rule at a time by the tests."""

from __future__ import annotations

import copy
import hashlib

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
    return {"format": "valor-interrogation/1", "audited_note_sha256": sha(audited),
            "judge": {"model": "sonnet"},
            "auditors": [{"id": a, "model": m, "thesis": THESES[a]}
                         for a, m in (("A", "sonnet"), ("B", "opus"), ("C", "fable"))],
            "questions": questions if questions is not None else [question("q1", ["A"])]}


def run_with(world_run: dict, overrides=(), readings=()) -> dict:
    """The run of the world with judgements of its own (the frozen Apple has none)."""
    run = copy.deepcopy(world_run)
    run["judgements"] = {"overrides": [{"id": i, "effect": "applied"} for i in overrides],
                         "restatements": [], "basis_readings": [{"id": i} for i in readings]}
    return run
