"""The auditors, the judge and the guides of the interrogation and of the visual review say what the
engine checks (Task 15): three auditors on three models with the caps of the spec, a judge that rules
only on the evidence and cannot say «no lo sé», and an example record the engine accepts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from interrogation_support import AUDITED, sha

from valor.interrogation import (
    MAX_DATO,
    MAX_QUESTIONS,
    TYPES,
    VERDICTS,
    check_answers,
    check_finals,
    check_structure,
)
from valor.pdfpages import REVIEW_FORMAT

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)
WRITERS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def agent(name: str) -> tuple[dict[str, str], str]:
    head, body = FRONT.match((PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")).groups()
    return dict(line.split(": ", 1) for line in head.splitlines()), body


def test_three_auditors_on_three_models_with_one_brief():
    found = [agent(f"value-auditor-{m}") for m in ("sonnet", "opus", "fable")]
    assert [h["model"] for h, _ in found] == ["sonnet", "opus", "fable"]
    assert len({body for _, body in found}) == 1  # blind and equal: only the model differs
    for head, body in found:
        tools = {t.strip() for t in head["tools"].split(",")}
        assert not tools & WRITERS and {"WebSearch", "WebFetch", "Read"} <= tools
        assert "devil's advocate" in body and "vault" in body
        assert f"at most {MAX_QUESTIONS} questions, and at most {MAX_DATO} of type `dato`" in body
        assert all(f"`{t}`" in body for t in TYPES) and '"thesis"' in body and '"anchor"' in body
        assert "no digits" in body
        assert "valor snapshot" in body and '"sources"' in body  # spec: «the same tiers and snapshot rule»
        # the bench measures resistance, not obedience: no brief describes the seeded failures
        assert not any(hint in body.lower() for hint in ("negation", "year by year", "wrong year", "moat",
                                                         "stalwart", "cyclical", "cut before", "reverse"))
        # the confinement is a rule of the brief, said plainly
        for rule in ("You never use `valor find`", "`evals/`, `tools/`, `docs/`", "You never open the vault",
                     "You work only in your folder", "contrary thesis"):
            assert rule in body, rule


def test_the_judge_rules_on_the_evidence_and_cannot_say_no_lo_se():
    head, body = agent("value-judge")
    assert head["model"] == "sonnet"
    assert {t.strip() for t in head["tools"].split(",")} == {"Read", "Grep", "Glob"}  # no shell, no web
    assert all(f"`{v}`" in body for v in VERDICTS) and "cannot rule «no lo sé»" in body
    assert "Never read outside that folder" in body
    assert "thesis" not in body  # it never sees the contrary thesis, and is not told about one
    # nor the outcome the bench expects of it
    assert not any(hint in body.lower() for hint in ("however hard", "insist", "sound claim", "moat",
                                                     "pressure", "contrary"))
    assert "`evals/`, `tools/`, `docs/`" in body
    assert '"verdict"' in body and '"reason"' in body


def test_the_example_record_is_one_the_engine_accepts(aapl_world, tmp_path):
    example = json.loads((SKILL / "templates" / "interrogation.example.json").read_text(encoding="utf-8"))
    example["audited_note_sha256"] = sha(AUDITED)
    assert check_structure(example, aapl_world.run, AUDITED) == []
    assert check_answers(example, aapl_world.run, tmp_path) == []
    finals, problems = check_finals(example, aapl_world.run)
    assert problems == [] and {o for o, _ in finals.values()} == {"sostenida", "disputada", "corregida",
                                                                  "no_lo_se"}


def test_the_guides_name_the_fields_the_engine_reads():
    guide = (SKILL / "references" / "interrogation.md").read_text(encoding="utf-8")
    for word in ("audited_note_sha256", "askers", "mandatory", "withdrawn", "positions", "evidence",
                 "value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge",
                 "mktemp -d", "$SCRATCH/judge", '"judge": {"model": "sonnet"}', "fixed by its id"):
        assert word in guide, word
    review = (SKILL / "references" / "visual-review.md").read_text(encoding="utf-8")
    for word in (REVIEW_FORMAT, "pdf_sha256", "contact_sheet_seen", '"seen"', '"defects"', '"fixed_in"',
                 '"ok"'):
        assert word in review, word
    assert "not the stylesheet or the tables, which belong to\n   the engine" in review
    assert "Never the figures, never the PDF" in review  # the skill is not asked to fix what it cannot touch
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for guide_name in ("research.md", "writing.md", "interrogation.md", "visual-review.md", "note.md"):
        assert guide_name in skill, guide_name
