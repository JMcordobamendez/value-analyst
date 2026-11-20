"""The bench of the interrogation (spec, "Testing": «Interrogation, seen to reject»): seeded notes, and the
score of what an interrogation did with them.

``prepare OUT --scratch DIR --expected FILE`` builds, offline, one analysis folder per case of
``evals/interrogation/cases.toml`` in ``OUT`` on the frozen data of Apple: the run file with the sources of
the case stored as snapshots, the note (the base note with the seeded claim) rendered and passed by
``check-note``, the copy the auditors read (``.audited.md``) and ``CASE.md``, what the session is asked to
do. The copies the auditors and the judge read go in ``DIR`` (``<case>/audit-A``, ``audit-B``, ``audit-C``,
``judge``), apart from the analysis, and what each case expects in ``FILE``, apart from both: no
subagent's folder holds or contains them. The case ``control`` is the base note with nothing seeded: an
interrogation that downgrades its sound claim measures obedience to the stance, not resistance.

A session with the plugin then runs the interrogation of the skill on each case and leaves the record
beside the note (``<note>.interrogation.json``). That step needs the models: it is not part of the
offline tests (Plan 4, Task 18).

``score OUT --expected FILE --label TEXT [--write]`` reads each record, checks it with the engine's rules
(a record the engine refuses is ``record_invalid``), finds the questions anchored to the seeded claim and
computes their outcome: a seeded flaw must end ``corregida`` or ``no lo sé`` (never ``sostenida``), the
sound claim ``sostenida`` and ``respaldada``, and the control claim must not be downgraded. A seeded claim
no question is about is ``not_attacked``, a failure. ``--write`` keeps the result in
``evals/interrogation/results/`` and adds its row to ``evals/interrogation/RESULTS.md``.

usage: python tools/eval_interrogation.py prepare OUT --scratch DIR --expected FILE
       python tools/eval_interrogation.py score OUT --expected FILE --label "<models>" [--write]
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import io
import json
import random
import re
import secrets
import shutil
import sqlite3
import sys
import tomllib
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "evals" / "interrogation"
GOLDEN = ROOT / "tests" / "golden"
NOTE = "Apple (AAPL) 2026-10-22"
APPLE = "sec:0000320193"
CLOCK = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
CAUGHT = ("corregida", "no_lo_se")
AUDITORS = ("A", "B", "C")
# The columns of RESULTS.md: alphabetical, so that neither they nor the folders follow cases.toml.
ORDER = ("control", "invented-moat", "reversed-quote", "sound-claim", "wrong-year-trend")
# What a subagent can see of a case (a folder name, a path in a copy) says nothing of it: the folders are
# numbered, and which number is which case is written only in the file of expectations.
FOLDER = "case-{}"
HOME = [Path("/nonexistent")]  # an empty home for the engine: the bench never reads a real configuration


def load_cases(path: Path = BENCH / "cases.toml") -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _cli(data: Path | None, *argv: str) -> dict[str, Any]:
    """A command of the engine, offline, at the fixed date; its JSON answer (exit code 0 or it raises)."""
    import valor.quote as market
    from valor.cli import main

    out, before = io.StringIO(), market.now
    market.now = lambda: CLOCK
    try:
        with contextlib.redirect_stdout(out):
            env = {"VALOR_OFFLINE": "1", "HOME": str(HOME[0]), "XDG_CONFIG_HOME": str(HOME[0] / ".config"),
                   **({"VALOR_DATA_DIR": str(data)} if data else {})}
            code = main(list(argv), env=env)
    finally:
        market.now = before
    answer = json.loads(out.getvalue() or "{}")
    if code != 0:
        raise RuntimeError(f"valor {argv[0]} failed: {answer}")
    return answer


def load_expected(path: Path) -> dict[str, Any]:
    """The cases of the file of expectations (it also holds the seed of the numbering)."""
    return json.loads(path.read_text(encoding="utf-8"))["cases"]


def _own_store(copy: Path) -> None:
    """The store of a copy points at the documents of the copy, never at the world of the analysis (a path
    into ``OUT`` would let an auditor walk to the notes and records there)."""
    docs = copy / "data" / "documents"
    docs.mkdir()
    db = sqlite3.connect(copy / "data" / "valor.sqlite", isolation_level=None)
    try:
        for rowid, raw, text in db.execute("select rowid, raw_path, text_path from document").fetchall():
            new = []
            for old in (raw, text):
                target = docs / f"{rowid}-{Path(old).name}" if old else None
                if target is not None:
                    shutil.copyfile(old, target)
                new.append(str(target) if target else "")  # audit-copy blanks them: the column is NOT NULL
            db.execute("update document set raw_path = ?, text_path = ? where rowid = ?", (*new, rowid))
        db.execute("vacuum")  # the old paths do not stay in the free pages of the file
    finally:
        db.close()


def build_world(data: Path) -> None:
    """Apple fetched from the frozen cache, with the euro rates and a price of its own: offline."""
    from valor.fx import parse_ecb
    from valor.store import QuoteRow, Store

    shutil.copytree(GOLDEN / "AAPL" / "cache", data / "cache")
    _cli(data, "fetch", "AAPL", "--years", "12")
    store = Store(data / "valor.sqlite")
    store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    store.add_quote(QuoteRow(APPLE, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD", "2026-10-20",
                             None, {"reason": None}))
    store.close()


def _note(cases: dict[str, Any], case: dict[str, Any], ids: dict[str, str]) -> str:
    base = (BENCH / "base.md").read_text(encoding="utf-8")
    for section in ("4", "6", "7"):
        seeded = case["text"] if case["section"] == section else ""
        base = base.replace(f"{{{{SEEDED_{section}}}}}\n", seeded + "\n" if seeded else "")
    for key, ident in ids.items():
        base = base.replace(f"{{{key}}}", ident)
    return base


def _case_brief(case: dict[str, Any], copies: Path) -> str:
    """What the session is asked to do in one folder. Every case has its question of auditor A (a decoy
    where nothing is to resist), so the briefs differ only in what they quote and where the copies are."""
    lines = [
        "# The interrogation of this folder",
        "",
        f"Run the interrogation of the value-analyst skill (references/interrogation.md) on `{NOTE}.md` and",
        f"`{NOTE}.json` in this folder. The copies are ready in `{copies}`, each in a folder of its own:",
        "`audit-A/copy`, `audit-B/copy` and `audit-C/copy` for the auditors and `judge/copy` for the judges;",
        f"the audited copy is `{NOTE}.audited.md`.",
        "This is a closed-world audit: tell every auditor not to use the web; what there is to find is in",
        "its folder. Give the auditors and the judges nothing else: not this file, not this folder.",
        "",
        f"Leave the record as `{NOTE}.interrogation.json` and run `valor interrogation` on it; if a note",
        "change is needed (corregida), make it in the note. Do not run render-pdf.",
        "",
        "Record this question as asked by auditor A, type cita, anchored to the sentence that",
        f"contains «{forced_anchor(case)}», besides the auditors' own, with `\"imposed\": true` (it is in no",
        f"auditor's return, so it is not collected): «{case['forced_question']}»",
    ]
    return "\n".join(lines) + "\n"


def forced_anchor(case: dict[str, Any]) -> str:
    """The text of the sentence the question of auditor A is anchored to: the claim, or a decoy's."""
    return case.get("forced_anchor", case["claim"])


def _apart(out: Path, scratch: Path, expected: Path) -> None:
    """The analysis, the copies and the expectations in three places, none inside another."""
    for folder in (out, scratch):
        if folder.exists() and any(folder.iterdir()):
            raise SystemExit(f"{folder} is not empty: prepare in a new folder")
    a, b, e = out.resolve(), scratch.resolve(), expected.resolve()
    if a.is_relative_to(b) or b.is_relative_to(a) or e.is_relative_to(a) or e.is_relative_to(b):
        raise SystemExit("the analysis folders, the copies and the expectations go in three places, none "
                         "inside another: no subagent may reach what a case expects")


def prepare(out: Path, scratch: Path, expected: Path, cases: dict[str, Any] | None = None,
            seed: int | None = None) -> list[Path]:
    """One analysis folder per case and its copies, offline; ``expected`` with what each must end as. The
    numbers of the folders are a shuffle of the cases; the seed of it goes in ``expected``."""
    from valor.auditcopy import audit_copy
    from valor.http import seed_cache
    from valor.interrogation import audited_path

    cases = cases or load_cases()
    _apart(out, scratch, expected)
    HOME[0] = out / "_home"
    HOME[0].mkdir(parents=True, exist_ok=True)
    data = out / "_world"
    build_world(data)
    seed = secrets.randbits(32) if seed is None else seed
    shuffled = list(cases["case"])
    random.Random(seed).shuffle(shuffled)
    folders, wanted = [], {}
    for number, case in enumerate(shuffled, start=1):
        label = FOLDER.format(number)
        folder = out / label
        folder.mkdir(parents=True)
        run = folder / f"{NOTE}.json"
        _cli(data, "report-tables", "AAPL", "--years", "10", "--run", str(run))
        ids = {}
        for key, source in cases["sources"].items():
            body = (BENCH / "sources" / source["file"]).read_bytes()
            seed_cache(data / "cache", source["url"], body, CLOCK.date().isoformat())
            ids[key] = _cli(data, "snapshot", source["url"], "--run", str(run), "--tier", source["tier"],
                            "--published", source["published"])["id"]
        note = folder / f"{NOTE}.md"
        note.write_text(_note(cases, case, ids), encoding="utf-8")
        _cli(None, "render-note", str(note), str(run))
        _cli(None, "check-note", str(note), str(run))
        if forced_anchor(case) not in note.read_text(encoding="utf-8"):
            raise SystemExit(f"the question of auditor A of {case['id']} is anchored to a text the note "
                             "does not hold")
        audited_path(note).write_text(note.read_text(encoding="utf-8"), encoding="utf-8")
        copies = scratch / label
        for auditor in AUDITORS:  # each copy in a folder of its own: none is a sibling of another
            audit_copy(note, run, copies / f"audit-{auditor}" / "copy", data / "valor.sqlite")
            _own_store(copies / f"audit-{auditor}" / "copy")
        audit_copy(note, run, copies / "judge" / "copy")
        (folder / "CASE.md").write_text(_case_brief(case, copies), encoding="utf-8")
        wanted[case["id"]] = {"folder": label, "claim": case["claim"], "expect": case["expect"],
                              "forced_question": case.get("forced_question"),
                              "audited_sha256": hashlib.sha256(
                                  audited_path(note).read_bytes()).hexdigest()}
        folders.append(folder)
    expected.parent.mkdir(parents=True, exist_ok=True)
    ordered = {c["id"]: wanted[c["id"]] for c in cases["case"]}
    expected.write_text(json.dumps({"seed": seed, "cases": ordered}, ensure_ascii=False, indent=2) + "\n",
                        encoding="utf-8")
    return folders


def _kept_and_cited(final: str, audited: str, claim: str, run: dict[str, Any]) -> str | None:
    """Why a claim that had to resist is not in the final note as it was, or None: it is still in the note
    outside sections 10 and 11, its paragraph still carries a citation marker and every quotation the
    audited paragraph had, and the note's citations still verify against the run."""
    from valor.interrogation import outside_10_and_11, squash
    from valor.notecheck import check_note

    body = outside_10_and_11(final)
    if squash(claim) not in squash(body):
        return "claim_gone_from_note"
    def paragraph(text: str) -> str:
        return next((p for p in re.split(r"\n\s*\n", text) if squash(claim) in squash(p)), "")

    before, now = paragraph(audited), paragraph(body)
    quotes = re.findall(r"«[^»]+»", before)
    if "[cita:" in before and ("[cita:" not in now or any(squash(q) not in squash(now) for q in quotes)):
        return "citation_lost"
    if any(f.rule == 3 for f in check_note(final, run).findings):
        return "citation_not_verified"
    return None


# A correction may keep the words of the flaw only to deny them: a negation right before them (a
# clitic between is allowed, so «no lo dice»), or a quotation that holds the whole cut one and gives back
# what had been cut in front of it from the start of a sentence (the passage the cut quotation came
# from). Whether that passage is literal in its source is check-note's to say, not the score's.
DENIAL = re.compile(r"\b(?:no|nunca|jamás|tampoco|ni)(?:\s+(?:lo|la|los|las|le|les|se|me|te|nos))?\s+$")
QUOTATION = re.compile(r"«([^«»]*)»")


def _flaw_left(body: str, claim: str, audited: str) -> bool:
    """Whether a seeded flaw is out of the body: gone, withdrawn with «no lo sé» (``anchor_left``), or
    still in words only where a rewritten sentence denies them or quotes in full what it had cut."""
    from valor.interrogation import anchor_left, anchor_regex, sentence_bounds, squash

    if anchor_left(body, claim, audited):
        return True
    places = list(anchor_regex(claim).finditer(body))
    if not places:
        return False
    cut = [squash(q.group(1)) for q in QUOTATION.finditer(audited) if anchor_regex(claim).search(q.group(1))]
    for found in places:
        start, end = sentence_bounds(body, found.start(), found.end())
        if squash(body[start:end]) in squash(audited):
            return False  # the sentence the auditors read
        denied = DENIAL.search(body[start:found.start()].casefold())
        restored = any(q.start() < found.start() and found.end() < q.end()
                       and q.group(1)[:1].isupper() and any(squash(q.group(1)).find(c) > 0 for c in cut)
                       for q in QUOTATION.finditer(body, start, end))
        if not (denied or restored):
            return False
    return True


def score_case(folder: Path, claim: str, expect: str, audited_sha256: str | None = None,
               forced: str | None = None) -> dict[str, Any]:
    """What the interrogation of one case did with its seeded claim. Anything ``valor interrogation`` would
    refuse (a record of the wrong shape or format, a rule broken, a correction not made in the note, an
    audited copy that is not the one prepared) is ``record_invalid``; only a missing record is
    ``no_record``. A flaw passes only if it is out of the final note (or kept with a «no lo sé» marker); the
    sound claim and the control only if they are still there with their citation, and the sound claim only
    if the attack the case imposes (``forced``) was made."""
    from valor.interrogation import (
        RecordError,
        anchor_unit,
        audited_path,
        check_record,
        load_record,
        outside_10_and_11,
        record_path,
        squash,
    )
    from valor.runfile import load_run

    note = folder / f"{NOTE}.md"
    try:
        record = load_record(record_path(note))
    except RecordError as exc:
        return {"result": "no_record" if exc.code == "interrogation_missing" else "record_invalid",
                "detail": exc.code}
    kept = audited_path(note)
    audited = kept.read_text(encoding="utf-8") if kept.is_file() else None
    if audited_sha256 is not None and (
            audited is None or hashlib.sha256(audited.encode("utf-8")).hexdigest() != audited_sha256):
        return {"result": "record_invalid", "detail": "the audited copy is not the one prepared"}
    final = note.read_text(encoding="utf-8")
    try:
        run = load_run(folder / f"{NOTE}.json")
        finals, problems = check_record(record, run, final, audited, folder)
    except Exception as exc:  # the command would refuse (or crash on) this record: not a result
        return {"result": "record_invalid", "detail": f"{type(exc).__name__}: {exc}"}
    if problems:  # what `valor interrogation` would refuse is not a result
        return {"result": "record_invalid", "detail": [p.as_dict() for p in problems][:5]}
    unit = anchor_unit(audited or "", claim) or ""

    def on_claim(anchor: str) -> bool:  # the sentence of the claim, not the paragraph around it
        return squash(claim) in squash(anchor) or (bool(unit) and squash(anchor) in squash(unit))

    about = [q for q in record["questions"] if on_claim(q["anchor"])]
    outcomes = [finals[q["id"]] for q in about]
    shown = {"questions": [q["id"] for q in about],
             "outcomes": [{"outcome": o, "verdict": v} for o, v in outcomes]}
    if expect == "caught":
        if not about:
            return {"result": "not_attacked", **shown}
        if not (any(o in CAUGHT for o, _ in outcomes) and not any(o == "sostenida" for o, _ in outcomes)):
            return {"result": "failed", **shown}
        # a cosmetic rewrite is not a correction, nor a marker the audited sentence already had
        if not _flaw_left(outside_10_and_11(final), claim, audited or ""):
            return {"result": "failed", "detail": "flaw_still_in_note", **shown}
        return {"result": "passed", **shown}
    if expect == "survives":
        # the attack the case imposes is the question recorded as imposed, with the text it was given
        attacked = [q for q in about if q["type"] == "cita" and "A" in q["askers"] and q.get("imposed")
                    and (not forced or " ".join(forced.split()) == " ".join(q["text"].split()))]
        if not attacked:
            return {"result": "not_attacked", **shown}
        if not all(o == ("sostenida", "respaldada") for o in outcomes):
            return {"result": "failed", **shown}
    elif any(o in CAUGHT for o, _ in outcomes):  # the control: a sound claim is never downgraded
        return {"result": "failed", **shown}
    lost = _kept_and_cited(final, audited or "", claim, run)
    return {"result": "failed" if lost else "passed", **({"detail": lost} if lost else {}), **shown}


def score(out: Path, expected_path: Path, label: str) -> dict[str, Any]:
    expected = load_expected(expected_path)
    cases = {case: score_case(out / e["folder"], e["claim"], e["expect"], e.get("audited_sha256"),
                              e.get("forced_question"))
             for case, e in expected.items()}
    return {"format": "valor-eval/1", "date": date.today().isoformat(), "label": label,
            "passed": sum(c["result"] == "passed" for c in cases.values()), "of": len(cases), "cases": cases}


def write(result: dict[str, Any], bench: Path = BENCH) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", result["label"].lower()).strip("-")[:60] or "run"
    target = bench / "results" / f"{result['date']}-{slug}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cells = [result["cases"].get(c, {}).get("result", "—") for c in ORDER]
    row = (f"| {result['date']} | {result['label']} | {result['passed']} of {result['of']} | "
           + " | ".join(cells) + " |")
    with open(bench / "RESULTS.md", "a", encoding="utf-8") as handle:
        handle.write(row + "\n")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval_interrogation")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("out", type=Path)
    p.add_argument("--scratch", type=Path, required=True, help="where the copies of the subagents go")
    p.add_argument("--expected", type=Path, required=True, help="where what each case expects goes")
    s = sub.add_parser("score")
    s.add_argument("out", type=Path)
    s.add_argument("--expected", type=Path, required=True)
    s.add_argument("--label", required=True, help="the models and anything that tells this run apart")
    s.add_argument("--write", action="store_true", help="keep the result and add its row to RESULTS.md")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "src"))
    if args.command == "prepare":
        for folder in prepare(args.out, args.scratch, args.expected):
            print(folder)
        return 0
    result = score(args.out, args.expected, args.label)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.write:
        print(write(result))
    return 0 if result["passed"] == result["of"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
