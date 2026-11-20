"""The record of the interrogation keeps the rules of the spec, or says which one it breaks (Task 7)."""

import pytest
from interrogation_support import AUDITED, question, record, run_with

from valor.interrogation import (
    MAX_DATO,
    MAX_QUESTIONS,
    audited_path,
    check_finals,
    check_structure,
    mandatory_items,
    record_path,
    turn_of,
)


def codes(rec, run, audited=AUDITED):
    return [p.code for p in check_structure(rec, run, audited)]


def test_a_record_that_keeps_the_rules_has_no_problem(aapl_world):
    assert codes(record(), aapl_world.run) == []


def test_the_record_and_the_audited_copy_sit_beside_the_note(tmp_path):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    assert record_path(note).name == "Apple (AAPL) 2026-10-22.interrogation.json"
    assert audited_path(note).name == "Apple (AAPL) 2026-10-22.audited.md"
    assert record_path(tmp_path / "Apple Inc. 2026").name == "Apple Inc. 2026.interrogation.json"


@pytest.mark.parametrize("change, code", [
    (lambda r: r["auditors"].pop(), "auditors_count"),
    (lambda r: r["auditors"][2].update(model="opus"), "auditor_models"),
    (lambda r: r["auditors"][1].update(id="A"), "auditor_id"),
    (lambda r: r["auditors"][0].update(thesis="Una sola frase."), "thesis_length"),
    (lambda r: r["auditors"][0].update(thesis="Una. Dos. Tres. Cuatro."), "thesis_length"),
    (lambda r: r.update(audited_note_sha256="0" * 64), "audited_note_changed"),
    (lambda r: r["questions"][0].update(type="opinion"), "question_type"),
    (lambda r: r["questions"][0].update(askers=["Z"]), "question_askers"),
    (lambda r: r["questions"][0].update(askers=[]), "question_askers"),
    (lambda r: r["questions"][0].update(text=" "), "question_text"),
    (lambda r: r["questions"][0].update(anchor="un foso estrecho"), "anchor_not_in_note"),
    (lambda r: r["questions"][0].update(rounds=[]), "rounds_missing"),
    (lambda r: r["questions"].append(dict(r["questions"][0])), "question_id"),
    (lambda r: r["questions"][0].update(mandatory={"kind": "concept", "id": 1}), "mandatory_unknown"),
    (lambda r: r.pop("judge"), "judge_model"),
    (lambda r: r["judge"].update(model=""), "judge_model"),
    (lambda r: r["questions"][0].update(anchor="foso"), "anchor_too_short"),
    (lambda r: r["questions"][0].update(sources="web-000000000001"), "question_sources"),
])
def test_a_record_that_breaks_a_rule_says_which(aapl_world, change, code):
    rec = record()
    change(rec)
    assert code in codes(rec, aapl_world.run)


def test_the_message_of_an_unknown_mandatory_kind_names_every_kind(aapl_world):
    from valor.interrogation import MANDATORY_KINDS, check_structure

    rec = record()
    rec["questions"][0]["mandatory"] = {"kind": "concept", "id": 1}
    problems = check_structure(rec, aapl_world.run, AUDITED)
    (problem,) = [p for p in problems if p.code == "mandatory_unknown"]
    assert all(kind in problem.message for kind in MANDATORY_KINDS)


def test_the_anchor_is_found_whatever_its_line_breaks_and_case():
    rec = record(questions=[question("q1", ["A"], anchor="Apple  tiene un\nFOSO amplio")])
    assert codes(rec, {"judgements": {}}) == []


def test_without_the_audited_copy_nothing_can_be_anchored(aapl_world):
    assert "audited_note_missing" in codes(record(), aapl_world.run, audited=None)


def test_each_auditor_asks_at_most_ten_questions_and_two_of_type_dato(aapl_world):
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    assert codes(record(questions=ten), aapl_world.run) == []
    assert codes(record(questions=[*ten, question("qx", ["A"])]), aapl_world.run) == ["too_many_questions"]
    datos = [question(f"d{i}", ["B"], qtype="dato") for i in range(MAX_DATO + 1)]
    assert codes(record(questions=datos), aapl_world.run) == ["too_many_dato"]
    # a question merged from two auditors counts for both of them
    merged = [question(f"m{i}", ["A", "B"]) for i in range(MAX_QUESTIONS)] + [question("b", ["B"])]
    assert codes(record(questions=merged), aapl_world.run) == ["too_many_questions"]


def test_every_override_and_reading_has_its_mandatory_question_from_the_rotating_auditor(aapl_world):
    run = run_with(aapl_world.run, overrides=(4, 2), readings=(1,))
    assert mandatory_items(run) == [("override", 2), ("override", 4), ("basis_reading", 1)]
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]  # the cap is full: they are outside it
    # the turn is fixed by the id: override 2 is B's, override 4 is A's, reading 1 is B's
    asked = [question("o2", ["B"], mandatory={"kind": "override", "id": 2}),
             question("o4", ["A"], mandatory={"kind": "override", "id": 4}),
             question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1})]
    assert codes(record(questions=[*ten, *asked]), run) == []
    assert codes(record(questions=[*ten, *asked[:2]]), run) == ["mandatory_missing"]
    wrong = [asked[0], {**asked[1], "askers": ["C"]}, asked[2]]
    assert codes(record(questions=wrong), run) == ["mandatory_asker"]
    assert codes(record(questions=[*asked, {**asked[0], "id": "o2bis"}]), run) == ["mandatory_duplicate"]


def test_a_share_count_in_the_run_needs_its_mandatory_question_from_its_auditor(aapl_world):
    run = run_with(aapl_world.run, overrides=(1,), readings=(1,), share_counts=(1,))
    assert mandatory_items(run) == [("override", 1), ("basis_reading", 1), ("share_count", 1)]
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}),
             question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1}),
             question("s1", ["C"], mandatory={"kind": "share_count", "id": 1})]
    assert codes(record(questions=[*ten, *asked]), run) == []
    assert codes(record(questions=[*ten, *asked[:2]]), run) == ["mandatory_missing"]
    wrong = [*asked[:2], {**asked[2], "askers": ["A"]}]
    assert codes(record(questions=[*ten, *wrong]), run) == ["mandatory_asker"]


def test_free_text_carries_no_figures(aapl_world):
    for change in (lambda q: q.update(text="¿Por qué crecen un 8 %?"),
                   lambda q: q["rounds"][0].update(answer="Subieron a 383.285"),
                   lambda q: q.update(withdrawn="La cuota de ½ del mercado"),  # NFKC: 1⁄2
                   lambda q: q["rounds"][0].update(positions={"nota": "a", "contraria": "b en 2023"})):
        rec = record()
        change(rec["questions"][0])
        assert codes(rec, aapl_world.run) == ["digits_in_text"]
    rec = record()
    rec["auditors"][1]["thesis"] = "El pico fue en 2022. Lo anuncia la caída."
    assert codes(rec, aapl_world.run) == ["digits_in_text"]


def test_removing_one_override_does_not_move_the_turn_of_the_others(aapl_world):
    """The interrogation may remove override 1; the record asked about 2 and 3 stays valid once it is gone."""
    asked = [question(f"o{i}", [("A", "B", "C")[turn_of("override", i)]],
                      mandatory={"kind": "override", "id": i}) for i in (1, 2, 3)]
    assert [q["askers"] for q in asked] == [["A"], ["B"], ["C"]]
    assert codes(record(questions=asked), run_with(aapl_world.run, overrides=(1, 2, 3))) == []
    assert codes(record(questions=asked), run_with(aapl_world.run, overrides=(2, 3))) == []


def test_a_name_with_digits_is_a_figure_too():
    rec = record()
    rec["questions"][0]["text"] = "¿Dónde dice el informe que adoptó ASC 606?"
    assert codes(rec, {"judgements": {}}) == ["digits_in_text"]


# ---- the fix round --------------------------------------------------------------------------------

from interrogation_support import backed  # noqa: E402

from valor.interrogation import (  # noqa: E402
    MAX_ROUNDS,
    MIN_ANCHOR_CHARS,
)

NO_ROUND = backed("sostenida", "no_respaldada", reason="No basta.")


def test_the_caps_of_the_spec_are_those_numbers():
    assert (MAX_QUESTIONS, MAX_DATO, MAX_ROUNDS, MIN_ANCHOR_CHARS) == (10, 2, 2, 12)


def test_no_third_round(aapl_world):
    rec = record(questions=[question("q1", ["A"], rounds=[NO_ROUND, NO_ROUND, backed()])])
    assert codes(rec, aapl_world.run) == ["too_many_rounds"]
    rec = record(questions=[question("q1", ["A"], rounds=[NO_ROUND, backed()])])
    assert codes(rec, aapl_world.run) == []


def test_exactly_two_dato_questions_are_allowed(aapl_world):
    two = [question(f"d{i}", ["B"], qtype="dato") for i in range(2)]
    assert codes(record(questions=two), aapl_world.run) == []


def test_an_anchor_of_eleven_characters_is_short_and_of_twelve_is_not(aapl_world):
    assert codes(record(questions=[question("q", ["A"], anchor="un foso amp")]),
                 aapl_world.run) == ["anchor_too_short"]
    assert codes(record(questions=[question("q", ["A"], anchor="un foso ampl")]), aapl_world.run) == []


def test_a_question_about_a_judgement_gone_from_the_run_still_counts_for_the_cap(aapl_world):
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    stale = question("o50", ["A"], mandatory={"kind": "override", "id": 50})
    assert codes(record(questions=[*ten, stale]), aapl_world.run) == ["too_many_questions"]


def _withdrawn_reading_world(aapl_world, outcome, verdict):
    """Auditor B with ten ordinary questions and the mandatory question of basis reading 1, which the
    run no longer has (the analyst removed the reading)."""
    ten = [question(f"q{i}", ["B"]) for i in range(MAX_QUESTIONS)]
    gone = question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1},
                    withdrawn="La lectura de base.",
                    rounds=[backed(outcome, verdict)])
    return record(questions=[*ten, gone]), run_with(aapl_world.run)


def test_a_withdrawn_judgements_mandatory_question_that_ended_no_lo_se_stays_outside_the_cap(aapl_world):
    rec, run = _withdrawn_reading_world(aapl_world, "no_lo_se", None)
    assert codes(rec, run) == []
    assert check_finals(rec, run)[1] == []


def test_a_withdrawn_judgements_mandatory_question_that_did_not_end_no_lo_se_counts_and_is_stale(aapl_world):
    rec, run = _withdrawn_reading_world(aapl_world, "sostenida", "respaldada")
    assert codes(rec, run) == ["too_many_questions"]
    assert [p.code for p in check_finals(rec, run)[1]] == ["mandatory_question_stale"]


def test_a_withdrawn_judgements_question_with_no_rounds_has_no_outcome_and_counts(aapl_world):
    ten = [question(f"q{i}", ["B"]) for i in range(MAX_QUESTIONS)]
    odd = question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1}, rounds=[])
    assert "too_many_questions" in codes(record(questions=[*ten, odd]), run_with(aapl_world.run))


def test_a_mandatory_question_of_a_judgement_still_in_the_run_is_outside_the_cap(aapl_world):
    ten = [question(f"q{i}", ["B"]) for i in range(MAX_QUESTIONS)]
    kept = question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1})
    assert codes(record(questions=[*ten, kept]), run_with(aapl_world.run, readings=(1,))) == []


def test_a_mandatory_question_has_one_asker_only(aapl_world):
    run = run_with(aapl_world.run, overrides=(1,))
    both = question("o1", ["A", "B"], mandatory={"kind": "override", "id": 1})
    assert codes(record(questions=[both]), run) == ["mandatory_asker"]


@pytest.mark.parametrize("thesis, ok", [
    ("Los ingresos de EE. UU. caen. Otra frase.", True),
    ("Es p. ej. así. Y así.", True),
    ("La sociedad S. A. cae. Otra frase. Y otra.", True),
    ("Una. Dos. Tres. Cuatro sin punto", False),
    ("Una sola frase sin punto", False),
    ("Una. Dos sin punto", True),
])
def test_the_sentences_of_a_thesis_are_counted_as_a_reader_would(aapl_world, thesis, ok):
    rec = record()
    rec["auditors"][0]["thesis"] = thesis
    assert ("thesis_length" not in codes(rec, aapl_world.run)) is ok
