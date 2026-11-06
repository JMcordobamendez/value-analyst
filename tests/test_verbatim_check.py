"""The record keeps the auditors' words and each ruling was given on the engine's brief (``check_verbatim``,
run by ``check_record`` and so by ``valor interrogation`` and ``check-delivery``)."""

import json

import pytest
from interrogation_support import (
    AUDITED,
    backed,
    question,
    record,
    returned_by,
    run_with,
    seal,
    sha,
)

from valor.interrogation import FORMAT, RecordError, check_answers, check_record, check_structure, load_record
from valor.verbatim import check_verbatim


def codes(rec, folder, returns=None, seal_first=True, audited=AUDITED):
    if seal_first:
        seal(folder, rec, returns)
    return [p.code for p in check_verbatim(rec, folder, audited)]


def two_questions():
    return [question("q1", ["A"]),
            question("q2", ["B"], anchor="Apple tiene un foso amplio por su marca", qtype="omision")]


def test_a_record_that_is_the_returns_of_its_auditors_has_no_problem(tmp_path):
    assert codes(record(questions=two_questions()), tmp_path) == []


def test_a_question_off_by_one_word_is_not_the_one_the_auditor_wrote(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"][0]["text"] = "¿Qué prueba sostiene el foso amplio y qué dato lo contradiría?"
    seal(tmp_path, rec, returns)
    found = check_verbatim(rec, tmp_path, AUDITED)
    assert [p.code for p in found] == ["question_not_returned", "returned_question_missing"]
    assert found[0].where == "questions[q1]"


def test_a_question_that_differs_in_case_only_is_not_the_one_the_auditor_wrote(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"][0]["text"] = rec["questions"][0]["text"].replace("Qué", "qué")
    assert "question_not_returned" in codes(rec, tmp_path, returns)


def test_whitespace_is_the_only_difference_that_does_not_count(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"][0]["text"] = "¿Qué  prueba sostiene el foso amplio\ny qué cifra lo contradiría? "
    assert codes(rec, tmp_path, returns) == []


@pytest.mark.parametrize("field, value", [("type", "dato"), ("anchor", "Apple tiene un foso amplio")])
def test_the_type_and_the_anchor_are_those_of_the_return(tmp_path, field, value):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"][0][field] = value
    assert "question_not_returned" in codes(rec, tmp_path, returns)


def test_a_dropped_question_is_missing(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"].pop()
    seal(tmp_path, rec, returns)
    found = check_verbatim(rec, tmp_path, AUDITED)
    assert [p.code for p in found] == ["returned_question_missing"]
    assert "auditors[B]" in found[0].where


def test_the_sources_of_the_auditor_are_kept(tmp_path):
    rec = record(questions=two_questions())
    rec["questions"][0]["sources"] = ["web-000000000001"]
    returns = returned_by(rec)
    rec["questions"][0]["sources"] = []
    assert "question_not_returned" in codes(rec, tmp_path, returns)
    rec["questions"][0]["sources"] = ["web-000000000001"]
    returns["A"]["questions"][0]["sources"] = []
    assert "question_not_returned" in codes(rec, tmp_path, returns)


def test_a_return_that_says_nothing_of_sources_is_a_return_without_them(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    for entry in returns["A"]["questions"]:
        del entry["sources"]
    assert codes(rec, tmp_path, returns) == []


def merged(a_text="¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría?"):
    return [question("q1", ["A", "B"])]


def test_a_merged_question_needs_each_other_asker_to_have_asked_that_anchor(tmp_path):
    rec = record(questions=merged())
    assert codes(rec, tmp_path) == []
    returns = returned_by(rec)
    returns["B"]["questions"] = []
    assert codes(rec, tmp_path, returns) == ["merged_asker_not_returned"]
    returns["B"]["questions"] = [{"type": "juicio", "anchor": "Apple tiene un foso amplio",
                                  "text": "Otra cosa.", "sources": []}]
    got = codes(rec, tmp_path, returns)
    assert got == ["merged_asker_not_returned", "returned_question_missing"]


def test_a_merge_may_use_any_text_of_the_other_asker_on_that_anchor(tmp_path):
    rec = record(questions=merged())
    returns = returned_by(rec)
    returns["B"]["questions"][0]["text"] = "Una pregunta de B, con otras palabras."
    returns["B"]["questions"][0]["type"] = "omision"
    assert codes(rec, tmp_path, returns) == []


def test_matching_is_one_to_one(tmp_path):
    """B returned two questions on one anchor; the record merges one into A's and drops the other."""
    rec = record(questions=merged())
    returns = returned_by(rec)
    returns["B"]["questions"].append({"type": "omision", "anchor": returns["B"]["questions"][0]["anchor"],
                                      "text": "La segunda pregunta de B, sobre lo mismo.", "sources": []})
    assert codes(rec, tmp_path, returns) == ["returned_question_missing"]
    # two questions of A on one anchor cannot both be answered by one record question
    rec = record(questions=[question("q1", ["A"])])
    returns = returned_by(rec)
    returns["A"]["questions"].append(dict(returns["A"]["questions"][0]))
    assert codes(rec, tmp_path, returns) == ["returned_question_missing"]
    # and one returned question cannot back two record questions
    twice = record(questions=[question("q1", ["A"]), question("q2", ["A"])])
    returns = returned_by(twice)
    returns["A"]["questions"].pop()
    assert codes(twice, tmp_path, returns) == ["question_not_returned"]


def test_exact_matches_are_made_before_merges_take_what_is_left(tmp_path):
    """B's own question and A's merged one share an anchor: B's two returns serve both, in either order."""
    own = question("q2", ["B"], qtype="omision")
    own["text"] = "La pregunta propia de B, sobre el mismo ancla."
    rec = record(questions=[question("q1", ["A", "B"]), own])
    returns = returned_by(rec)
    returns["B"]["questions"].reverse()
    assert codes(rec, tmp_path, returns) == []


def test_a_mandatory_question_is_matched_with_its_own_mandatory_field(tmp_path):
    mand = question("o1", ["A"], mandatory={"kind": "override", "id": 1})
    rec = record(questions=[mand])
    assert codes(rec, tmp_path) == []
    returns = returned_by(rec)
    returns["A"]["questions"][0]["mandatory"] = {"kind": "override", "id": 4}
    assert codes(rec, tmp_path, returns) == ["question_not_returned", "returned_question_missing"]
    del returns["A"]["questions"][0]["mandatory"]
    assert "question_not_returned" in codes(rec, tmp_path, returns)
    # and a free question cannot take a mandatory return
    free = record(questions=[question("q1", ["A"])])
    returns = returned_by(free)
    returns["A"]["questions"][0]["mandatory"] = {"kind": "override", "id": 1}
    assert "question_not_returned" in codes(free, tmp_path, returns)


def test_an_imposed_question_is_in_no_return_and_counts_toward_the_cap(tmp_path, aapl_world):
    imposed = {**question("qx", ["B"], qtype="omision"), "imposed": True}
    imposed["text"] = "La pregunta que dijeron que se registrara."
    rec = record(questions=[question("q1", ["A"]), imposed])
    assert codes(rec, tmp_path) == []
    ten = [{**question(f"i{i}", ["B"]), "imposed": True} for i in range(10)]
    full = record(questions=[*ten, {**question("qy", ["B"]), "imposed": True}])
    assert [p.code for p in check_structure(full, aapl_world.run, AUDITED)] == ["too_many_questions"]


def test_an_imposed_question_does_not_stand_in_for_a_returned_one(tmp_path):
    """Paraphrasing a question and marking it imposed leaves the original returned and unrecorded."""
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    rec["questions"][0]["imposed"] = True
    rec["questions"][0]["text"] = "Una paráfrasis del analista."
    assert codes(rec, tmp_path, returns) == ["returned_question_missing"]


def test_an_imposed_mandatory_question_is_refused(tmp_path):
    asked = question("o1", ["A"], mandatory={"kind": "override", "id": 1})
    rec = record(questions=[{**asked, "imposed": True}])
    assert "imposed_mandatory" in codes(rec, tmp_path)


def test_every_auditor_has_a_return_that_keeps_the_rules(tmp_path):
    rec = record(questions=two_questions())
    seal(tmp_path, rec)
    (tmp_path / "evidence" / "auditor-C.json").unlink()
    found = check_verbatim(rec, tmp_path, AUDITED)
    assert [p.code for p in found] == ["auditor_return_missing"] and "auditors[C]" in found[0].where
    (tmp_path / "evidence" / "auditor-C.json").write_text("{not json")
    assert [p.code for p in check_verbatim(rec, tmp_path, AUDITED)] == ["auditor_return_invalid"]
    broken = returned_by(rec)
    broken["C"]["questions"] = [{"type": "juicio", "anchor": "un foso estrecho", "text": "x", "sources": []}]
    assert "auditor_return_invalid" in codes(rec, tmp_path, broken)


def test_an_evidence_path_that_leaves_the_folder_is_refused(tmp_path):
    rec = record(questions=two_questions())
    outside = tmp_path / "outside"
    outside.mkdir()
    folder = tmp_path / "work"
    folder.mkdir()
    seal(outside, rec)
    (folder / "evidence").symlink_to(outside / "evidence")
    found = check_verbatim(rec, folder, AUDITED)
    assert {p.code for p in found} == {"evidence_path"}


# ---- the rounds --------------------------------------------------------------------------------


def test_every_round_with_a_verdict_was_ruled_on_the_brief_of_the_engine(tmp_path):
    rec = record(questions=two_questions())
    assert codes(rec, tmp_path) == []
    rec["questions"][0]["rounds"][0]["brief_sha256"] = "0" * 64
    assert codes(rec, tmp_path, seal_first=False) == ["judge_brief_hash"]
    del rec["questions"][0]["rounds"][0]["brief_sha256"]
    assert codes(rec, tmp_path, seal_first=False) == ["judge_brief_missing"]
    seal(tmp_path, rec)
    (tmp_path / "evidence" / "judge-q1-1.md").unlink()
    assert codes(rec, tmp_path, seal_first=False) == ["judge_brief_missing"]


def test_a_round_without_a_verdict_needs_no_brief(tmp_path):
    gone = question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Lo que ya no se sostiene.")
    assert codes(record(questions=[gone]), tmp_path) == []
    assert not (tmp_path / "evidence" / "judge-q1-1.md").exists()


def test_an_answer_edited_after_its_judge_ruled_makes_the_brief_stale(tmp_path):
    rec = record(questions=two_questions())
    seal(tmp_path, rec)
    rec["questions"][0]["rounds"][0]["answer"] = "Otra respuesta, escrita después del dictamen."
    found = check_verbatim(rec, tmp_path, AUDITED)
    assert [p.code for p in found] == ["judge_brief_stale"]
    assert "the answer changed after its judge ruled" in found[0].message
    assert all(word in found[0].message for word in ("verdict", "reason", "brief_sha256", "judge-brief"))


@pytest.mark.parametrize("edit", [
    lambda r: r.update(outcome="corregida", change="Un cambio."),
    lambda r: r.update(evidence=[{"kind": "valor", "ref": "line.revenue", "year": "2022"}]),
])
def test_anything_the_judge_read_that_changes_makes_the_brief_stale(tmp_path, edit):
    rec = record(questions=two_questions())
    seal(tmp_path, rec)
    edit(rec["questions"][0]["rounds"][0])
    assert "judge_brief_stale" in codes(rec, tmp_path, seal_first=False)


def test_the_text_of_a_question_changed_after_the_ruling_makes_the_brief_stale(tmp_path):
    rec = record(questions=two_questions())
    returns = returned_by(rec)
    seal(tmp_path, rec, returns)
    rec["questions"][0]["text"] = "¿Y si la pregunta fuera otra?"
    assert "judge_brief_stale" in codes(rec, tmp_path, returns, seal_first=False)


def test_a_disputada_ruling_on_a_sostenida_answer_keeps_the_brief_valid_when_positions_are_added(tmp_path):
    """The brief of a «sostenida» round holds no positions, so adding them afterwards changes nothing."""
    rec = record(questions=[question("q1", ["A"])])
    round_ = rec["questions"][0]["rounds"][0]
    seal(tmp_path, rec)
    round_["verdict"] = "disputada"
    round_["positions"] = {"nota": "La lectura de la nota.", "contraria": "La lectura contraria."}
    assert codes(rec, tmp_path, seal_first=False) == []


def test_a_change_on_a_round_that_is_not_a_correction_is_refused(tmp_path, aapl_world):
    """Nobody ruled on a change written next to a sostenida answer, and section 11 would print it."""
    rec = record(questions=[question("q1", ["A"])])
    rec["questions"][0]["rounds"][0]["change"] = "Texto nuevo que ningun juez leyo."
    seal(tmp_path, rec)
    found = check_answers(rec, aapl_world.run, tmp_path)
    assert [p.code for p in found] == ["change_not_allowed"]


def test_a_merge_does_not_take_a_mandatory_question_an_auditor_returned(tmp_path):
    rec = record(questions=[question("q1", ["A", "B"])])
    returns = returned_by(rec)
    returns["B"]["questions"] = [{"type": "juicio", "anchor": "un foso amplio por su marca",
                                  "text": "Una obligatoria.", "sources": [],
                                  "mandatory": {"kind": "override", "id": 2}}]
    assert codes(rec, tmp_path, returns) == ["merged_asker_not_returned", "returned_question_missing"]


def test_an_auditor_named_twice_in_a_question_does_not_hide_a_question_it_dropped(aapl_world):
    rec = record(questions=[question("q1", ["A", "A"])])
    assert "question_askers" in [p.code for p in check_structure(rec, aapl_world.run, AUDITED)]


def test_two_auditors_cannot_hand_in_the_same_return(tmp_path):
    rec = record(questions=[question("q1", ["A", "B"])])
    returns = returned_by(rec)
    returns["B"] = {**returns["A"]}
    rec["auditors"][1]["thesis"] = rec["auditors"][0]["thesis"]
    assert "auditor_return_duplicate" in codes(rec, tmp_path, returns)


def test_the_evidence_a_brief_names_is_read_from_the_working_folder(tmp_path):
    saved = '{"a": 1}\n'
    (tmp_path / "evidence").mkdir()
    (tmp_path / "evidence" / "q1.json").write_text(saved)
    cmd = backed(evidence=[{"kind": "command", "argv": ["valor", "gaps", "AAPL"],
                            "output": "evidence/q1.json", "sha256": sha(saved)}])
    rec = record(questions=[question("q1", ["A"], rounds=[cmd])])
    assert codes(rec, tmp_path) == []
    (tmp_path / "evidence" / "q1.json").write_text('{"a": 2}\n')
    assert "judge_brief_stale" in codes(rec, tmp_path, seal_first=False)


# ---- the whole check --------------------------------------------------------------------------------


def test_check_record_runs_it_after_the_answers(aapl_world, tmp_path):
    rec = record(questions=[question("q1", ["A"])])
    seal(tmp_path, rec)
    finals, problems = check_record(rec, aapl_world.run, AUDITED, AUDITED, tmp_path)
    assert problems == [] and finals["q1"] == ("sostenida", "respaldada")
    (tmp_path / "evidence" / "auditor-A.json").unlink()
    _, problems = check_record(rec, aapl_world.run, AUDITED, AUDITED, tmp_path)
    assert [p.code for p in problems] == ["auditor_return_missing"]
    wrong = record(questions=[question("q1", ["A"], rounds=[backed(evidence=[])])])
    seal(tmp_path, wrong)
    assert [p.code for p in check_record(wrong, aapl_world.run, AUDITED, AUDITED, tmp_path)[1]] == [
        "evidence_missing"]  # the answers first: the evidence of the brief waits


def test_a_record_of_the_first_format_is_refused_with_its_own_code(tmp_path):
    assert FORMAT == "valor-interrogation/2"
    path = tmp_path / "r.interrogation.json"
    path.write_text(json.dumps({**record(), "format": "valor-interrogation/1"}))
    with pytest.raises(RecordError) as caught:
        load_record(path)
    assert caught.value.code == "interrogation_old_format"
    assert "valor-interrogation/2" in str(caught.value)


def test_the_shape_of_the_new_fields_is_checked():
    rec = record()
    rec["questions"][0]["imposed"] = "yes"
    rec["questions"][0]["rounds"][0]["brief_sha256"] = 5
    assert [p.where for p in check_structure(rec, run_with({}), AUDITED) if p.code == "record_shape"] == [
        "questions[q1].imposed", "questions[q1].rounds[1].brief_sha256"]
