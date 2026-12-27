"""``valor judge-brief``: what the judge of one round reads, built by the engine from the record.

The brief holds, in this order: the anchor, the question, the outcome of the round, the answer, the change
(when the outcome is «corregida»), the positions (only when the outcome is «disputada») and each piece of
evidence in a fixed form, with the text of the saved output of a command. It never holds a thesis, the
askers or the models, the working folder, a path of a copy or the reason of an earlier round, and it reads
nothing of the run, the note or a copy, so it does not go stale when ``report-tables`` runs again and is
the same in the vault when the scratch is gone."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from valor.evidence import (
    RETURNED,
    SIMPLE,
    VerbatimError,
    evidence_file,
    read_manifest,
    sha256_bytes,
)
from valor.interrogation import check_shape
from valor.runfile import write_bytes


def _evidence_block(item: dict[str, Any], folder: Path) -> str:
    kind = item.get("kind")
    if kind == "valor":
        return f"valor {item.get('ref')}" + (f" {item['year']}" if item.get("year") else "")
    if kind == "cita":
        head = f"cita {item.get('source')}" + (f", {item['locator']}" if item.get("locator") else "")
        return f"{head}\n   «{item.get('quote')}»"
    if kind == "command":
        argv = item.get("argv") if isinstance(item.get("argv"), list) else []
        name = str(item.get("output") or "")
        path = evidence_file(folder, name)
        try:
            if path is None:
                raise OSError("outside the folder")
            data = path.read_bytes()
            if sha256_bytes(data) != item.get("sha256"):
                raise VerbatimError("judge_brief_output", f"{name} is not the output the answer saved (its "
                                                          "hash differs)")
            text = data.decode("utf-8").rstrip("\n")
        except (OSError, ValueError):
            raise VerbatimError("judge_brief_output", f"{name} is not a saved output beside the record") \
                from None
        return f"command {' '.join(str(a) for a in argv)}\n   output {name}:\n```\n{text}\n```"
    return f"{kind}"


def build_brief(record: dict[str, Any], qid: str, n: int, folder: Path) -> str:
    """What the judge of round ``n`` of question ``qid`` reads, built only from the record and the saved
    command outputs it names (read from ``folder``, the working folder). Never the thesis, the askers, the
    models, a path or the reason of an earlier round; and nothing of a copy or of the run, so it is the
    same today and in the vault when the scratch is gone."""
    if not SIMPLE.fullmatch(qid):
        raise VerbatimError("judge_brief_qid", f"{qid!r}: a question id is a simple name (letters, digits, "
                                               "- and _)")
    found = [q for q in record.get("questions", []) if isinstance(q, dict) and q.get("id") == qid]
    if not found:
        raise VerbatimError("judge_brief_question", f"the record has no question {qid!r}")
    rounds = found[0].get("rounds") if isinstance(found[0].get("rounds"), list) else []
    if not 1 <= n <= len(rounds) or not isinstance(rounds[n - 1], dict):
        raise VerbatimError("judge_brief_round", f"question {qid!r} has {len(rounds)} round(s): there is no "
                                                 f"round {n}")
    q, r = found[0], rounds[n - 1]
    outcome = r.get("outcome")
    if outcome == "no_lo_se":
        raise VerbatimError("judge_brief_withdrawn", f"round {n} of {qid!r} withdraws the claim: there is "
                                                     "nothing for a judge to rule on")
    parts = ["# Answer to judge", f"## Anchor\n\n{q.get('anchor')}", f"## Question\n\n{q.get('text')}",
             f"## Outcome\n\n{outcome}", f"## Answer\n\n{r.get('answer')}"]
    item = q.get("mandatory")
    if isinstance(item, dict) and isinstance(item.get("listed"), list):  # the judge names those that fall
        of_parts = item.get("kind") == "group_parts"
        said = "\n".join(f"- {line}" for line in item["listed"])
        if of_parts:  # only the first question has falls, and nothing else in the brief says which it is
            falls = "with `no_respaldada`, give `falls`" if item.get("id") == 1 else "no `falls`"
            said += f"\n\nQuestion {item.get('id')} of the parts: {falls}."
        parts.insert(3, f"## {'Parts' if of_parts else 'Measures'} asked\n\n{said}")
    if isinstance(item, dict) and item.get("kind") == "company_kind" and isinstance(item.get("asked"), dict):
        kind, also = item["asked"].get("kind"), item["asked"].get("also")
        parts.insert(3, f"## Kind asked\n\n{kind}" + (f", also {also}" if also else ""))
    if outcome == "corregida":
        parts.append(f"## Change\n\n{r.get('change')}")
    if outcome == "disputada":
        positions = r.get("positions") or {}
        parts.append(f"## Positions\n\n- The note: {positions.get('nota')}\n- The other: "
                     f"{positions.get('contraria')}")
    evidence = [e for e in r.get("evidence") or [] if isinstance(e, dict)]
    shown = "\n".join(f"{i}. {_evidence_block(e, folder)}" for i, e in enumerate(evidence, start=1))
    parts.append(f"## Evidence\n\n{shown or 'none'}")
    return "\n\n".join(parts) + "\n"


def judge_brief(note: Path, record: dict[str, Any], qid: str, n: int, copy: Path) -> dict[str, str]:
    """Write the brief of round ``n`` of ``qid`` in the judge's copy and in the working folder."""
    manifest = read_manifest(copy)
    if manifest is None or manifest.get("store") is not None or (copy / RETURNED).exists():
        raise VerbatimError("judge_brief_not_judge_copy", f"{copy} is not the copy of a judge (an audit copy "
                                                          "without store, with no return of an auditor)")
    if shape := check_shape(record):
        raise VerbatimError("judge_brief_record", f"the record cannot be read ({shape[0].where}: "
                                                  f"{shape[0].message})")
    text = build_brief(record, qid, n, note.parent)  # says the question and round that are missing
    rounds = next(q for q in record["questions"] if q.get("id") == qid)["rounds"]
    if rounds[n - 1].get("verdict") is not None:
        raise VerbatimError(
            "judge_brief_ruled",
            f"round {n} of {qid!r} has its verdict: if the answer changed, remove verdict, reason and "
            "brief_sha256 from the round first (the old verdict is not kept), then run this again")
    data = text.encode("utf-8")
    write_bytes(note.parent / "evidence" / f"judge-{qid}-{n}.md", data)
    target = copy / "briefs" / f"{qid}-{n}.md"
    write_bytes(target, data)
    return {"brief": str(target), "sha256": sha256_bytes(data)}


