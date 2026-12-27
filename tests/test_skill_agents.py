"""The auditors, the judge and the guides of the interrogation and of the visual review say what the
engine checks (Task 15): three auditors on three models with the caps of the spec, a judge that rules
only on the evidence and cannot say «no lo sé», and an example record the engine accepts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from interrogation_support import sha

from valor.interrogation import (
    MAX_DATO,
    MAX_QUESTIONS,
    TYPES,
    VERDICTS,
    check_answers,
    check_finals,
    check_structure,
    turn_of,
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
        flat = " ".join(body.split())
        assert 'valor --copy "<your folder>" snapshot <url>' in flat
        assert '"sources"' in body  # spec: «the same tiers and snapshot rule»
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


EXAMPLE_NOTE = """# Empresa

## Resumen

Los arrendamientos pesan poco en las obligaciones totales.

## 6. Dirección

La dirección tiene una trayectoria sólida en la asignación del capital.

La base de clientes es amplia y variada.

El concepto del ajuste corresponde a la línea de ingresos.

## 10. Lo que no sé

La relación del ajuste con la línea de ingresos no la sé.
"""
# the example is the mould the analyst answers from: it must not echo the cases of the bench
ECHOES = ("acciones", "servicios", "foso", "caída", "caida", "marca", "ciclo", "cuota", "deuda", "pico")


def flat(path: Path) -> str:
    return " ".join(path.read_text(encoding="utf-8").split())


def test_the_example_record_is_one_the_engine_accepts(aapl_world, tmp_path):
    raw = (SKILL / "templates" / "interrogation.example.json").read_text(encoding="utf-8")
    example = json.loads(raw)
    example["audited_note_sha256"] = sha(EXAMPLE_NOTE)
    assert check_structure(example, aapl_world.run, EXAMPLE_NOTE) == []
    assert check_answers(example, aapl_world.run, tmp_path) == []
    finals, problems = check_finals(example, aapl_world.run)
    assert problems == [] and {o for o, _ in finals.values()} == {"sostenida", "disputada", "corregida",
                                                                  "no_lo_se"}
    body = raw.lower()
    assert [w for w in ECHOES if w in body] == []
    anchors = [q["anchor"] for q in example["questions"]]
    assert example["questions"][3]["withdrawn"] not in anchors  # a withdrawal is not an anchor


def test_the_guides_name_the_fields_the_engine_reads():
    guide = flat(SKILL / "references" / "interrogation.md")
    for word in ("audited_note_sha256", "askers", "mandatory", "withdrawn", "positions", "evidence",
                 "value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge",
                 "mktemp -d", "$J/judge", '"judge": {"model": "sonnet"}', "fixed by its id"):
        assert word in guide, word
    review = flat(SKILL / "references" / "visual-review.md")
    for word in (REVIEW_FORMAT, "pdf_sha256", "contact_sheet_seen", '"seen"', '"defects"', '"fixed_in"',
                 '"ok"'):
        assert word in review, word
    assert "not the stylesheet or the tables, which belong to the engine" in review
    assert "Never the figures, never the PDF" in review  # the skill is not asked to fix what it cannot touch
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for guide_name in ("research.md", "writing.md", "interrogation.md", "visual-review.md", "note.md"):
        assert guide_name in skill, guide_name


def test_the_guide_keeps_the_rules_the_engine_enforces():
    guide = flat(SKILL / "references" / "interrogation.md")
    letters = "ABC"
    overrides = ", ".join(f"{i} to {letters[turn_of('override', i)]}" for i in (2, 3)) + \
        f", 4 to {letters[turn_of('override', 4)]} again"
    assert f"override 1 goes to auditor {letters[turn_of('override', 1)]}, {overrides}" in guide
    readings = ", ".join(f"{i} to {letters[turn_of('basis_reading', i)]}" for i in (2, 3))
    assert f"reading 1 goes to {letters[turn_of('basis_reading', 1)]}, {readings}" in guide
    assert "There is no third round" in guide and "nobody, the judge included," in guide
    # the judge sees all the evidence it judges, and a copy that holds every source cited
    # the judge reads a brief the engine built, from a file: nobody pastes a prompt by hand
    assert "valor judge-brief" in guide and "no prompt is written by hand" in guide and "$J2/judge" in guide
    assert "paste the saved output" not in guide and "brief_sha256" in guide and "judge_brief_stale" in guide
    assert "the saved command outputs it names (their text is in the brief" in guide
    assert "keep `\"outcome\": \"sostenida\"` and add `positions`" in guide
    assert "also when you answered `sostenida` and the judge rules `disputada`" in guide
    assert "is a convention" in guide and "thesis_length" in guide


def test_the_guide_has_the_analyst_copy_the_auditors_words_and_the_auditors_save_them():
    guide = flat(SKILL / "references" / "interrogation.md")
    for word in ("valor audit-collect", "evidence/auditor-A.json", "Copy, never reword",
                 "question_not_returned", "returned_question_missing", "merged_asker_not_returned",
                 "\"imposed\": true", "valor audit-return", "A=$(mktemp -d)", "J=$(mktemp -d)",
                 "no copy is a sibling of another", "«same anchor, same point»",
                 "cannot tell whether you wrote an auditor's `returned.json`"):
        assert word in guide, word
    for model in ("sonnet", "opus", "fable"):
        body = " ".join(agent(f"value-auditor-{model}")[1].split())
        assert "`valor audit-return`" in body and "valor audit-return --copy <your folder>" in body
        assert "reread your own `returned.json`" in body and '"mandatory": {"kind"' in body
    judge = " ".join(agent("value-judge")[1].split())
    assert "briefs/<id>-<n>.md" in judge and "paste" not in judge


def test_each_auditor_saves_a_long_return_in_several_short_commands():
    """A command over about 10,000 characters was refused as too complex: the files teach the append."""
    for model in ("sonnet", "opus", "fable"):
        body = " ".join(agent(f"value-auditor-{model}")[1].split())
        assert "under 4,000 characters" in body, model
        assert "valor audit-return --copy <your folder> --append" in body, model
        assert "**without `--append`**" in body, model
        for phrase in ("one after another, never in parallel", "`questions` count",
                       "about four questions per command", "fix that part and append it again",
                       "complete only after the last append", "reply with the whole object"):
            assert phrase in body, (model, phrase)
    guide = flat(SKILL / "references" / "interrogation.md")
    assert "`--append`" in guide and "without `--append`" in guide


def test_the_judge_has_one_task_and_josemi_decides_the_disputed():
    body = " ".join(agent("value-judge")[1].split())
    assert "Decide only whether **the cited evidence supports the claim as worded**" in body
    assert "and Josemi decides" in body
    assert "is a convention" in body
    assert "a convention" in " ".join(agent("value-auditor-opus")[1].split())


def test_the_mandatory_question_of_an_auditor_fits_each_kind_the_engine_asks_for():
    """Final review m8: one sentence per kind of MANDATORY_KINDS, not the override's for every one."""
    from valor.interrogation import MANDATORY_KINDS

    body = " ".join(agent("value-auditor-opus")[1].split())
    wanted = {"override": "For a mapping override: is the concept really this chart line",
              "basis_reading": "For a basis reading: does the cited filing say this method",
              "share_count": "For a share count: is the cited PDF this company's annual report, and "
                             "are these the shares issued minus the treasury shares at that date, as the "
                             "cited page prints them?",
              "own_cash": "For an own cash: is the cited PDF this company's annual report, and does the "
                          "cited page print this amount as cash of the company itself, apart from the money "
                          "it holds for its clients?",
              "company_kind": "For the kind of company (`company_kind`): do the assets, the revenue and the "
                              "profit by segment of the latest report show that the company is what "
                              "`judgements.company_kind` says (`kind`, and `also`)? Name that kind in your "
                              "question, in Spanish words («propietaria de inmuebles», «promotora», «banco», "
                              "«aseguradora»).",
              "printed_measures": "A group of printed measures (`printed_measures`) is one question for all "
                                  "the entries",
              "group_parts": "The parts of a sum (`group_parts`) are three questions, each for one auditor"}
    assert set(wanted) == set(MANDATORY_KINDS)
    assert all(sentence in body for sentence in wanted.values()), body


def test_every_agent_that_reads_a_copy_is_told_where_the_page_of_a_share_count_is():
    sentence = ("for each share count of `judgements.share_counts`, the text of the page it cites "
                "(`sources/share-count-<id>.txt`, its `text_path`)")
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        assert sentence in " ".join(agent(name)[1].split()), name


def test_a_passage_written_after_the_interrogation_is_interrogated_again_or_listed_as_not():
    """Third blind review: a valuation paragraph written once a price exists reached the delivery with no
    auditor and no judge having read it. The engine cannot record a question the skill asks itself."""
    guide = flat(SKILL / "references" / "interrogation.md")
    for phrase in ("A passage added or rewritten after the interrogation",
                   "a valuation paragraph written once a price exists",
                   "run the whole interrogation again on the changed note (a new audited copy and a new "
                   "record)",
                   "or list the passage in «Lo que no sé» as not interrogated"):
        assert phrase in guide, phrase
    assert "ask the question yourself" not in guide and "have it judged" not in guide


def test_a_heading_or_a_table_title_never_proves_a_figure_and_the_judge_does_not_find_the_number():
    guide = flat(SKILL / "references" / "interrogation.md")
    assert "A quotation that is only a heading or the title of a table proves no figure" in guide
    assert "Quote the row or the sentence that holds the number" in guide
    judge = " ".join(agent("value-judge")[1].split())
    assert "A quotation that is only a heading or the title of a table never proves a figure" in judge
    assert "the cited quotation holds no number, rule `no_respaldada`" in judge
    assert "do not look for the number yourself in the source" in judge
    assert "a claim of agreement when the evidence shows only one of the two figures" in judge


def test_the_questions_about_the_parts_make_the_auditor_look_where_the_engine_cannot():
    """Spec of the sum of the parts, F, and what reading the code of the record showed the engine takes on
    trust."""
    for model in ("sonnet", "opus", "fable"):
        body = " ".join(agent(f"value-auditor-{model}")[1].split())
        assert "printed_measures|group_parts" in body, model
        for phrase in ("is each part what its name says, on that date, and not in another line too",
                       "what does the table leave out", "what would a reader wrongly conclude",
                       "a table header carries two dates, which column is the one of the close",
                       "each price is really the one of the close of that fiscal year",
                       "speaks of that part and not of another company",
                       "it is then subtracted twice and the engine cannot see it",
                       "its goodwill included", "what management says of selling", "who could close it"):
            assert phrase in body, (model, phrase)


def test_every_agent_that_reads_a_copy_is_told_where_the_pages_of_a_part_are():
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        body = " ".join(agent(name)[1].split())
        assert "for each part of `judgements.group_parts`" in body, name
        assert "(`sources/group-part-<id>.txt`" in body, name
    judge = " ".join(agent("value-judge")[1].split())
    assert "A brief with a section «Parts asked» is a question on the parts of a sum" in judge
    assert "Only when the section says it is the first question" in judge
