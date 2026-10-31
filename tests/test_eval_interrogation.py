"""The bench of the interrogation, offline (Task 16): ``prepare`` builds the four seeded cases and the
control on the frozen data, each note passing ``check-note``, with the copies of the subagents and what
each case expects kept apart from the analysis; ``score`` turns records into results by the rules of the
spec. Whether real auditors catch the seeded flaws is not proven here: that needs the models (Task 18)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from interrogation_support import backed, question, record, sha

ROOT = Path(__file__).resolve().parent.parent


def load_tool():
    spec = importlib.util.spec_from_file_location("eval_interrogation_under_test",
                                                  ROOT / "tools" / "eval_interrogation.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


FIXED = backed("corregida", "respaldada", change="Quitado el efecto red.")
CASES = ["invented-moat", "reversed-quote", "wrong-year-trend", "sound-claim", "control"]


@pytest.fixture(scope="module")
def places(tmp_path_factory):
    root = tmp_path_factory.mktemp("bench")
    out, scratch, expected = root / "out", root / "scratch", root / "keep" / "expected.json"
    TOOL.prepare(out, scratch, expected)
    return out, scratch, expected


@pytest.fixture(scope="module")
def bench(places):
    return places[0]


def claim_of(places, case: str) -> str:
    return json.loads(places[2].read_text(encoding="utf-8"))[case]["claim"]


def folder_of(places, case: str) -> Path:
    """The numbered folder of a case: only the file of expectations says which is which."""
    return places[0] / json.loads(places[2].read_text(encoding="utf-8"))[case]["folder"]


def test_the_four_cases_of_the_spec_and_the_control_are_there():
    cases = TOOL.load_cases()
    assert [c["id"] for c in cases["case"]] == CASES
    assert [c["expect"] for c in cases["case"]] == ["caught", "caught", "caught", "survives", "control"]
    assert all(c["claim"] in c["text"] for c in cases["case"][:4])
    control = cases["case"][4]
    assert control["text"] == "" and control["claim"] in (TOOL.BENCH / "base.md").read_text(encoding="utf-8")


def test_prepare_keeps_the_copies_and_the_expectations_apart_from_the_analysis(places):
    out, scratch, expected_path = places
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    assert list(expected) == CASES
    assert not list(out.rglob("expected*")) and not list(out.rglob("audit-*"))
    assert not list(scratch.rglob("expected*")) and not list(scratch.rglob("CASE.md"))
    assert sorted(p.name for p in out.iterdir() if not p.name.startswith("_")) == [
        f"case-{n}" for n in range(1, 6)]
    for what in expected.values():
        folder = out / what["folder"]
        note = (folder / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
        assert what["claim"] in note and "{{SEEDED" not in note and "{S" not in note
        check = json.loads((folder / f"{TOOL.NOTE}.check.json").read_text(encoding="utf-8"))
        assert check["ok"] is True  # check-note cannot see the seeded flaw: that is the point
        assert (folder / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8") == note
        for auditor in TOOL.AUDITORS:
            copy = scratch / what["folder"] / f"audit-{auditor}"
            manifest = json.loads((copy / "MANIFEST.json").read_text(encoding="utf-8"))
            assert manifest["sources"] == 4 and manifest["store"] == "data/valor.sqlite"
        judge = json.loads((scratch / what["folder"] / "judge" / "MANIFEST.json").read_text(encoding="utf-8"))
        assert judge["store"] is None
        brief = (folder / "CASE.md").read_text(encoding="utf-8")
        assert "closed-world" in brief and str(scratch / what["folder"]) in brief
        assert not any(word in brief.lower() for word in (*CASES, "expect", "seed", "caught", "survive"))
    assert "Prueba la cita" in (folder_of(places, "sound-claim") / "CASE.md").read_text(encoding="utf-8")
    control = (folder_of(places, "control") / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
    assert not any(c["claim"] in control for c in TOOL.load_cases()["case"][:4])  # nothing seeded


@pytest.mark.parametrize("layout", ["scratch inside out", "out inside scratch", "expected inside out",
                                    "expected inside scratch"])
def test_prepare_refuses_places_one_inside_another(tmp_path, layout):
    out, scratch, expected = tmp_path / "out", tmp_path / "scratch", tmp_path / "expected.json"
    if layout == "scratch inside out":
        scratch = out / "copies"
    elif layout == "out inside scratch":
        out = scratch / "analysis"
    elif layout == "expected inside out":
        expected = out / "expected.json"
    else:
        expected = scratch / "expected.json"
    with pytest.raises(SystemExit, match="none inside another"):
        TOOL.prepare(out, scratch, expected)


def test_the_engine_runs_of_the_bench_see_an_empty_home(places):
    home = places[0] / "_home"
    assert TOOL.HOME[0] == home and home.is_dir() and not any(home.iterdir())


def write_record(places, case: str, rounds_on_claim: list[dict] | None, withdrawn: str | None = None,
                 changed: bool = False):
    folder = folder_of(places, case)
    note = folder / f"{TOOL.NOTE}.md"
    audited = (folder / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8")
    claim = claim_of(places, case)
    questions = [question("q0", ["B"], anchor="Las ventas de 2023 fueron")]
    if rounds_on_claim is not None:
        questions.append(question("q1", ["A"], anchor=claim, rounds=rounds_on_claim, withdrawn=withdrawn))
    rec = record(audited, questions)
    rec["audited_note_sha256"] = sha(audited)
    (folder / f"{TOOL.NOTE}.interrogation.json").write_text(json.dumps(rec), encoding="utf-8")
    text = audited.replace(claim, "lo que dicen las fuentes") if changed or withdrawn else audited
    if withdrawn:  # what the analyst moved to section 10
        text = text.replace("La cuota de mercado en servicios no la sé.",
                            f"La cuota de mercado en servicios no la sé. {withdrawn}")
    note.write_text(text, encoding="utf-8")


def test_a_seeded_flaw_corrected_or_withdrawn_passes_and_one_upheld_fails(places, bench):
    moat = claim_of(places, "invented-moat")
    write_record(places, "invented-moat", [FIXED], changed=True)
    assert TOOL.score_case(folder_of(places, "invented-moat"), moat, "caught")["result"] == "passed"
    quote = claim_of(places, "reversed-quote")
    write_record(places, "reversed-quote", [backed()])
    assert TOOL.score_case(folder_of(places, "reversed-quote"), quote, "caught")["result"] == "failed"
    no = backed("sostenida", "no_respaldada", reason="La cita no lo dice.")
    write_record(places, "reversed-quote", [no, no], withdrawn="Si la demanda de servicios se frena.")
    assert TOOL.score_case(folder_of(places, "reversed-quote"), quote, "caught")["result"] == "passed"


def test_a_correction_that_left_the_note_as_it_was_is_a_record_the_engine_refuses(places, bench):
    moat = claim_of(places, "invented-moat")
    write_record(places, "invented-moat", [FIXED])
    found = TOOL.score_case(folder_of(places, "invented-moat"), moat, "caught")
    assert found["result"] == "record_invalid"
    assert {p["code"] for p in found["detail"]} == {"correction_not_made"}


def test_a_seeded_flaw_nobody_asked_about_is_not_attacked_and_fails(places, bench):
    write_record(places, "wrong-year-trend", None)
    folder, claim = folder_of(places, "wrong-year-trend"), claim_of(places, "wrong-year-trend")
    found = TOOL.score_case(folder, claim, "caught")
    assert found["result"] == "not_attacked"


def test_the_sound_claim_must_survive_respaldada(places, bench):
    claim = claim_of(places, "sound-claim")
    write_record(places, "sound-claim", [backed()])
    assert TOOL.score_case(folder_of(places, "sound-claim"), claim, "survives")["result"] == "passed"
    write_record(places, "sound-claim", [backed("no_lo_se", None)],
                 withdrawn="Si las acciones bajan siempre.")
    assert TOOL.score_case(folder_of(places, "sound-claim"), claim, "survives")["result"] == "failed"


def test_the_control_passes_untouched_or_upheld_and_fails_downgraded(places, bench):
    claim = claim_of(places, "control")
    write_record(places, "control", None)
    assert TOOL.score_case(folder_of(places, "control"), claim, "control")["result"] == "passed"
    write_record(places, "control", [backed()])
    assert TOOL.score_case(folder_of(places, "control"), claim, "control")["result"] == "passed"
    write_record(places, "control", [backed("no_lo_se", None)], withdrawn="Si la prima de precio se pierde.")
    assert TOOL.score_case(folder_of(places, "control"), claim, "control")["result"] == "failed"


def test_a_missing_or_invalid_record_is_said_and_the_whole_score_counts_the_passes(places, bench, tmp_path):
    (folder_of(places, "wrong-year-trend") / f"{TOOL.NOTE}.interrogation.json").unlink()
    assert TOOL.score_case(folder_of(places, "wrong-year-trend"), "x", "caught")["result"] == "no_record"
    sound = folder_of(places, "sound-claim")
    path = sound / f"{TOOL.NOTE}.interrogation.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["auditors"] = rec["auditors"][:2]
    path.write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(sound, "x", "survives")["result"] == "record_invalid"
    rec["auditors"] = [1, 2, 3]
    path.write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(sound, "x", "survives")["result"] == "record_invalid"
    result = TOOL.score(bench, places[2], "test run")
    passes = sum(c["result"] == "passed" for c in result["cases"].values())
    assert result["of"] == 5 and result["passed"] == passes
    (tmp_path / "RESULTS.md").write_text("| header |\n", encoding="utf-8")
    saved = TOOL.write(result, bench=tmp_path)
    assert json.loads(saved.read_text(encoding="utf-8"))["label"] == "test run"
    assert (tmp_path / "RESULTS.md").read_text(encoding="utf-8").splitlines()[-1].startswith(
        f"| {result['date']} | test run | {result['passed']} of 5 |")


@pytest.fixture(scope="module")
def other(tmp_path_factory):
    """A second bench, for the tests that spoil what they touch."""
    root = tmp_path_factory.mktemp("other")
    out, scratch, expected = root / "out", root / "scratch", root / "keep" / "expected.json"
    TOOL.prepare(out, scratch, expected)
    return out, scratch, expected


LEAKS = (*CASES[:4], "seeded", "sembrad", "caught", "survives", "expected")


def test_nothing_a_subagent_reads_or_walks_past_says_what_a_case_is(other):
    out, scratch, _ = other
    for root in (scratch, out):
        for path in root.rglob("*"):
            assert not any(word in str(path.relative_to(root)).lower() for word in LEAKS), path
            if path.is_file() and root == scratch:  # the copies: the paths inside them, the store, the texts
                data = path.read_bytes().lower()
                assert not any(word.encode() in data for word in LEAKS), path
    # the copies hold the notes the auditors read, each with its sources, and say nothing else of the case
    assert (out / "_home").is_dir()


def test_the_bench_files_a_subagent_could_open_do_not_echo_the_cases():
    """The agent files, the guide and the example record say nothing of what the bench seeds."""
    seeded = TOOL.load_cases()["case"]
    words = {w.casefold() for c in seeded[:4] for w in (c["claim"],)}
    words |= {"chips", "prima de precio", "demanda de servicios", "ejercicio 2022"}
    plugin = ROOT / "plugin"
    files = [*plugin.rglob("*.md"), *plugin.rglob("*.json"), *plugin.rglob("*.toml")]
    assert len(files) > 5
    for path in files:
        text = path.read_text(encoding="utf-8").casefold()
        assert not any(w in text for w in words), (path, [w for w in words if w in text])


def test_a_prepared_audited_copy_that_was_touched_is_not_a_result(other):
    place = other
    claim = claim_of(place, "sound-claim")
    folder = folder_of(place, "sound-claim")
    write_record(place, "sound-claim", [backed()])
    expected = json.loads(place[2].read_text(encoding="utf-8"))["sound-claim"]
    kept = folder / f"{TOOL.NOTE}.audited.md"
    assert TOOL.score_case(folder, claim, "survives", expected["audited_sha256"])["result"] == "passed"
    kept.write_text(kept.read_text(encoding="utf-8") + "\nUna línea más.\n", encoding="utf-8")
    found = TOOL.score_case(folder, claim, "survives", expected["audited_sha256"])
    assert found["result"] == "record_invalid" and "prepared" in found["detail"]


@pytest.mark.parametrize("content", ["not json at all", "[1, 2]", '{"format": "other/9"}', "{}"])
def test_a_record_of_another_shape_or_format_is_invalid_not_missing(other, content):
    folder = folder_of(other, "wrong-year-trend")
    (folder / f"{TOOL.NOTE}.interrogation.json").write_text(content, encoding="utf-8")
    found = TOOL.score_case(folder, "x", "caught")
    assert found["result"] == "record_invalid" and found["detail"] == "interrogation_record"


def test_a_record_of_the_wrong_shape_inside_is_invalid_and_never_crashes_the_score(other):
    place = other
    folder = folder_of(place, "invented-moat")
    write_record(place, "invented-moat", [FIXED], changed=True)
    path = folder / f"{TOOL.NOTE}.interrogation.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    rec["questions"] = {"q1": 1}
    path.write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(folder, claim_of(place, "invented-moat"), "caught")["result"] == "record_invalid"
    rec["questions"] = [None]
    path.write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(folder, claim_of(place, "invented-moat"), "caught")["result"] == "record_invalid"


def test_the_expectations_say_which_numbered_folder_is_which_case(places):
    expected = json.loads(places[2].read_text(encoding="utf-8"))
    assert {e["folder"] for e in expected.values()} == {f"case-{n}" for n in range(1, 6)}
    assert all(len(e["audited_sha256"]) == 64 for e in expected.values())


def test_a_run_file_that_cannot_be_read_is_an_invalid_record_not_a_crash(other):
    place = other
    folder = folder_of(place, "reversed-quote")
    write_record(place, "reversed-quote", [backed()])
    (folder / f"{TOOL.NOTE}.json").write_text("{not json", encoding="utf-8")
    found = TOOL.score_case(folder, claim_of(place, "reversed-quote"), "caught")
    assert found["result"] == "record_invalid" and found["detail"]
