"""The own cash as a judgement of the run: dealt to an auditor, its page quotable, removed when the
interrogation does not support it (Task 11)."""

import json
from pathlib import Path

import pytest
import test_interrogation_record as structure
from interrogation_support import backed, question, record, run_with
from test_interrogation_answers import _count_run, cita, codes, one
from test_interrogation_cli import NOTE, _unsupported, interrogate, prepared

from valor.interrogation import (
    MANDATORY_KINDS,
    MAX_QUESTIONS,
    NOT_REMOVED,
    REMOVE_COMMAND,
    SHOWN_KIND,
    TURN_OFFSET,
    check_answers,
    final_outcome,
    interrogation_tables,
    mandatory_items,
    turn_of,
)

PLUGIN = Path(__file__).parent.parent / "plugin"


def test_the_own_cash_is_a_mandatory_kind_dealt_first_to_the_second_auditor():
    assert MANDATORY_KINDS["own_cash"] == "own_cash"
    assert list(MANDATORY_KINDS)[3] == "own_cash"  # the later kinds are asked after it
    assert SHOWN_KIND["own_cash"] == "caja propia"
    assert REMOVE_COMMAND["own_cash"] == "valor own-cash <company> remove"
    assert NOT_REMOVED["own_cash"] == "own_cash_not_removed"
    assert TURN_OFFSET["own_cash"] == 1
    assert [turn_of("own_cash", i) for i in (1, 2, 3, 4)] == [1, 2, 0, 1]  # B, C, A, B


def test_an_own_cash_in_the_run_needs_its_mandatory_question_from_its_auditor(aapl_world):
    run = run_with(aapl_world.run, overrides=(1,), readings=(1,), share_counts=(1,), own_cash=(1,))
    assert mandatory_items(run) == [("override", 1), ("basis_reading", 1), ("share_count", 1),
                                    ("own_cash", 1)]
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}),
             question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1}),
             question("s1", ["C"], mandatory={"kind": "share_count", "id": 1}),
             question("c1", ["B"], mandatory={"kind": "own_cash", "id": 1})]
    assert structure.codes(record(questions=[*ten, *asked]), run) == []
    assert structure.codes(record(questions=[*ten, *asked[:3]]), run) == ["mandatory_missing"]
    wrong = [*asked[:3], {**asked[3], "askers": ["A"]}]
    assert structure.codes(record(questions=wrong), run) == ["mandatory_asker"]


def _own_run(run, tmp_path, *, copied=False):
    """The page of a made-up PDF as the page an own cash cites: the entry of a count, filed as own cash."""
    made, text = _count_run(run, tmp_path, copied=copied)
    judged = made["judgements"]
    judged["own_cash"], judged["share_counts"] = judged["share_counts"], []
    return made, text


@pytest.mark.parametrize("copied", [False, True])
def test_a_quotation_of_the_page_an_own_cash_cites_backs_an_answer(aapl_world, tmp_path, copied):
    run, text = _own_run(aapl_world.run, tmp_path, copied=copied)
    quote = " ".join(text.split()[:10])
    assert codes(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path) == []
    other = cita("sells cars and trucks to businesses across every continent", source="own-cash-1")
    (problem,) = check_answers(one(backed(evidence=[other])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "citation_quote_not_found" in problem.message


@pytest.mark.parametrize("copied", [False, True])
def test_a_share_count_and_an_own_cash_citing_two_pages_of_one_pdf_are_read_each_on_its_page(
        aapl_world, tmp_path, copied):
    from valor.pdf import text as pdf_text
    from valor.runfile import sha256_file

    run, count_text = _count_run(aapl_world.run, tmp_path, copied=copied)
    count = run["judgements"]["share_counts"][0]
    pdf = Path(tmp_path / "annual.pdf")
    own_text = pdf_text.page_text(pdf, 1)
    own = {"id": 1, "pdf_path": str(pdf), "pdf_page": 1, "pdf_sha256": sha256_file(pdf)}
    if copied:
        page = tmp_path / "own-cash-1.txt"
        page.write_text(own_text, encoding="utf-8")
        own = {k: v for k, v in own.items() if k != "pdf_path"} | {
            "text_path": str(page), "text_sha256": sha256_file(page)}
    run["judgements"]["own_cash"] = [own]
    assert count["pdf_sha256"] == own["pdf_sha256"] and count_text != own_text
    mine = cita(" ".join(own_text.split()[:8]), source="own-cash-1")
    theirs = cita(" ".join(count_text.split()[:8]), source="share-count-1")
    for evidence in ([theirs, mine], [mine, theirs]):
        assert codes(one(backed(evidence=evidence)), run, tmp_path) == []
    (problem,) = check_answers(one(backed(evidence=[cita(" ".join(own_text.split()[:8]),
                                                           source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed"


def test_the_plugin_texts_pin_the_removal_of_an_own_cash():
    skill = " ".join((PLUGIN / "skills/value-analyst/SKILL.md").read_text(encoding="utf-8").split())
    guide = " ".join((PLUGIN / "skills/value-analyst/references/interrogation.md").read_text(
        encoding="utf-8").split())
    assert ("`valor own-cash <TICKER> remove <id>` or `valor printed-measure <TICKER> remove <id>`; "
            "after an override or a reading,") in skill
    assert ("`valor share-count remove <id>` needs no `valor fetch`, and neither does "
            "`valor own-cash <TICKER> remove <id>` or `valor printed-measure <TICKER> remove <id>`;") in skill
    assert "(not after a share count or an own cash)" in guide
    assert ("(after a share count, where the market capitalisation is now missing) or `render-note` gives "
            "`unknown_reference` (after an own cash, where it quotes a «solo caja propia» figure: "
            "those figures no longer exist; after a part, where it cites a figure of the parts that the "
            "table no longer gives, and with no part left there is no table, so its subsection goes; "
            "with a part left, `render-note` does not write again a table the note already holds and "
            "`check-note` answers `table_changed`: put `{{valor-table:sum_of_parts}}` back in place of "
            "the old block; if it was the own market value that fell, `render-note` gives "
            "`reference_without_value`, not `unknown_reference`; with no part left the table `sources` "
            "changes too: put `{{valor-table:sources}}` back in place of its old block), `render-note`,"
            " `check-note`, and `valor interrogation` once more.") in guide


def test_the_name_of_one_kind_of_page_does_not_open_the_page_of_the_other(aapl_world, tmp_path):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="share-count-1")])), run, tmp_path)
    assert problem.code == "evidence_not_backed" and "neither a document nor a snapshot" in problem.message
    (tmp_path / "counts").mkdir()
    counted, text = _count_run(aapl_world.run, tmp_path / "counts")
    quote = " ".join(text.split()[:10])
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), counted, tmp_path)
    assert problem.code == "evidence_not_backed" and "neither a document nor a snapshot" in problem.message


@pytest.mark.parametrize("ident", ["own-cash-01", "own-cash-١", "own-cash-+1", "Own-Cash-1",
                                   "own-cash-1 ", "own_cash-1", "own-cash-2"])
def test_the_id_of_an_own_cash_source_is_exact(aapl_world, tmp_path, ident):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    problems = check_answers(one(backed(evidence=[cita(quote, source=ident)])), run, tmp_path)
    assert [p.code for p in problems] == ["evidence_not_backed"]
    assert "neither a document nor a snapshot" in problems[0].message


def test_a_changed_pdf_and_a_missing_one_of_an_own_cash_are_said_as_what_they_are(aapl_world, tmp_path):
    run, text = _own_run(aapl_world.run, tmp_path)
    quote = " ".join(text.split()[:10])
    pdf = Path(run["judgements"]["own_cash"][0]["pdf_path"])
    pdf.write_bytes(pdf.read_bytes() + b"\n%another download")
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path)
    assert "citation_text_changed" in problem.message
    pdf.unlink()
    (problem,) = check_answers(one(backed(evidence=[cita(quote, source="own-cash-1")])), run, tmp_path)
    assert "citation_text_missing" in problem.message and "cannot be read" in problem.message


def test_an_own_cash_the_interrogation_did_not_support_must_be_removed_first(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys, questions=[_unsupported("own_cash")],
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el juicio."))
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["own_cash"] = [{"id": 1}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["own_cash_not_removed"]
    message = out["problems"][0]["message"]
    assert "`valor own-cash <company> remove 1`" in message and "`report-tables --run`" in message
    # a removal changes what is calculated at the next run, not the facts
    assert "`valor fetch`" not in message
    saved["judgements"]["own_cash"] = []
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_the_table_of_section_11_names_an_own_cash_question():
    rec = record(questions=[question("c1", ["B"], mandatory={"kind": "own_cash", "id": 1})])
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    assert "(obligatoria: caja propia)" in "\n".join(interrogation_tables(rec, finals, {}).values())


def test_the_guide_and_every_agent_say_where_the_page_of_an_own_cash_is():
    guide = " ".join((PLUGIN / "skills/value-analyst/references/interrogation.md").read_text(
        encoding="utf-8").split())
    letters = "ABC"
    later = ", ".join(f"{i} to {letters[turn_of('own_cash', i)]}" for i in (2, 3))
    assert f"own cash 1 goes to {letters[turn_of('own_cash', 1)]}, {later}" in guide
    assert '`"source": "own-cash-<id>"`' in guide
    sentence = ("for each own cash of `judgements.own_cash`, the text of the page it cites "
                "(`sources/own-cash-<id>.txt`, its `text_path`)")
    for name in ("value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge"):
        agent = (PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")
        assert sentence in " ".join(agent.split()), name
