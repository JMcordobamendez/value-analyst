"""Each answer of the interrogation is backed by the run, each ruling follows the rounds of the spec, and
the outcome of every question is computed, never typed (Task 8)."""

import hashlib
import json

import pytest
from interrogation_support import backed, question, record, run_with

from valor.interrogation import check_answers, check_finals, final_outcome


def codes(rec, run, folder):
    return [p.code for p in check_answers(rec, run, folder)]


def one(*rounds, **kw):
    return record(questions=[question("q1", ["A"], rounds=list(rounds), **kw)])


def test_an_answer_backed_by_a_figure_of_the_run_passes(aapl_world, tmp_path):
    assert codes(one(backed()), aapl_world.run, tmp_path) == []


@pytest.mark.parametrize("evidence, why", [
    ({"kind": "valor", "ref": "line.revenue", "year": "1999"}, "has no column for 1999"),
    ({"kind": "valor", "ref": "line.no_such_line", "year": "2023"}, "is not a figure of this run"),
    ({"kind": "cita", "quote": "a quotation of five words or more", "source": "web-000000000000",
      "locator": ""}, "neither a document nor a snapshot"),
    ({"kind": "command", "argv": ["valor", "fetch", "AAPL"], "output": "x.json", "sha256": ""}, "read-only"),
    ({"kind": "command", "argv": ["valor", "report-tables", "AAPL", "--run", "r.json"], "output": "x.json",
      "sha256": ""}, "without --run"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "../x.json", "sha256": ""}, "beside"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "missing.json", "sha256": ""},
     "not a saved"),
    ({"kind": "opinion"}, "not a kind of evidence"),
])
def test_evidence_the_run_does_not_back_is_refused(aapl_world, tmp_path, evidence, why):
    (problem,) = check_answers(one(backed(evidence=[evidence])), aapl_world.run, tmp_path)
    assert problem.code == "evidence_not_backed" and why in problem.message


def test_a_saved_command_output_backs_an_answer_while_it_is_the_one_saved(aapl_world, tmp_path):
    saved = tmp_path / "evidence" / "q1-gaps.json"
    saved.parent.mkdir()
    saved.write_text(json.dumps({"company": "Apple Inc."}), encoding="utf-8")
    item = {"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "evidence/q1-gaps.json",
            "sha256": hashlib.sha256(saved.read_bytes()).hexdigest()}
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == []
    saved.write_text(json.dumps({"company": "Other"}), encoding="utf-8")
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == ["evidence_not_backed"]


@pytest.mark.parametrize("rnd, code", [
    (backed(evidence=[]), "evidence_missing"),  # «sostenida» is never prose alone
    (backed("disputada", "disputada", positions={"nota": "amplio", "contraria": "estrecho"}, evidence=[]),
     "evidence_missing"),
    (backed("corregida", "respaldada"), "change_missing"),
    (backed("disputada", "disputada"), "positions_missing"),
    (backed("sostenida", "disputada"), "positions_missing"),  # a disputed ruling keeps both positions
    (backed("sostenida", None), "verdict_missing"),
    (backed("no_lo_se", "respaldada"), "verdict_not_allowed"),
    (backed("ganada", "respaldada"), "outcome_unknown"),
    (backed("sostenida", "aprobada"), "verdict_missing"),
])
def test_a_round_that_breaks_a_rule_says_which(aapl_world, tmp_path, rnd, code):
    assert codes(one(rnd), aapl_world.run, tmp_path) == [code]


def test_an_unsupported_answer_needs_its_second_round_and_there_is_no_third(aapl_world, tmp_path):
    first = backed("sostenida", "no_respaldada", reason="La cita no dice lo que la nota afirma.")
    assert codes(one(first), aapl_world.run, tmp_path) == ["second_round_missing"]
    assert codes(one(first, backed()), aapl_world.run, tmp_path) == []
    assert codes(one(backed(), backed()), aapl_world.run, tmp_path) == ["second_round_not_allowed"]
    assert codes(one(backed("sostenida", "no_respaldada")), aapl_world.run, tmp_path) == [
        "reason_missing", "second_round_missing"]


def test_the_final_outcome_is_computed_from_the_rounds_never_typed():
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    assert final_outcome(question("q", ["A"], rounds=[backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("corregida", "respaldada", change="x")])) == (
        "corregida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, no])) == ("no_lo_se", "no_respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("no_lo_se", None)])) == ("no_lo_se", None)
    assert final_outcome(question("q", ["A"], rounds=[no, backed("no_lo_se", None)])) == ("no_lo_se", None)


def test_a_disputed_verdict_keeps_the_claim_disputed():
    # the judge cannot make a disputed claim «no lo sé», nor a «sostenida» stand against its ruling
    both = {"nota": "amplio", "contraria": "estrecho"}
    assert final_outcome(question("q", ["A"], rounds=[backed("disputada", "disputada", positions=both)])) == (
        "disputada", "disputada")
    assert final_outcome(question("q", ["A"], rounds=[backed("sostenida", "disputada", positions=both)])) == (
        "disputada", "disputada")


def test_a_claim_that_ends_no_lo_se_says_what_moves_to_section_ten(aapl_world):
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    _, problems = check_finals(one(no, no), aapl_world.run)
    assert [p.code for p in problems] == ["withdrawn_missing"]
    _, problems = check_finals(one(no, no, withdrawn="El foso."), aapl_world.run)  # found in any section 10
    assert [p.code for p in problems] == ["withdrawn_missing"]
    finals, problems = check_finals(one(no, no, withdrawn="Si el foso es amplio."), aapl_world.run)
    assert problems == [] and finals == {"q1": ("no_lo_se", "no_respaldada")}


def test_a_question_about_a_judgement_gone_from_the_run_stands_only_if_it_ended_no_lo_se(aapl_world):
    about = {"kind": "override", "id": 7}
    rec = record(questions=[question("o7", ["A"], mandatory=about)])
    _, problems = check_finals(rec, run_with(aapl_world.run))
    assert [p.code for p in problems] == ["mandatory_question_stale"]
    gone = record(questions=[question("o7", ["A"], mandatory=about, rounds=[backed("no_lo_se", None)],
                                      withdrawn="El override no se sostuvo.")])
    assert check_finals(gone, run_with(aapl_world.run))[1] == []
    assert check_finals(rec, run_with(aapl_world.run, overrides=(7,)))[1] == []
