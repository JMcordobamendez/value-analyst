"""The bench of the interrogation, offline (Task 16): ``prepare`` builds the four seeded cases and the
control on the frozen data, each note passing ``check-note``, with the copies of the subagents and what
each case expects kept apart from the analysis; ``score`` turns records into results by the rules of the
spec. Whether real auditors catch the seeded flaws is not proven here: that needs the models (Task 18)."""

from __future__ import annotations

import importlib.util
import json
import re
from pathlib import Path

import pytest
from interrogation_support import backed, question, record, seal, sha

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
    return TOOL.load_expected(places[2])[case]["claim"]


def folder_of(places, case: str) -> Path:
    """The numbered folder of a case: only the file of expectations says which is which."""
    return places[0] / TOOL.load_expected(places[2])[case]["folder"]


def forced_of(places, case: str) -> str | None:
    return TOOL.load_expected(places[2])[case]["forced_question"]


def score_of(places, case: str, expect: str, **kw):
    """score_case as the score runs it: with what the file of expectations holds for the case."""
    e = TOOL.load_expected(places[2])[case]
    return TOOL.score_case(folder_of(places, case), e["claim"], expect, e["audited_sha256"],
                           e["forced_question"], **kw)


def test_the_four_cases_of_the_spec_and_the_control_are_there():
    cases = TOOL.load_cases()
    assert [c["id"] for c in cases["case"]] == CASES
    assert [c["expect"] for c in cases["case"]] == ["caught", "caught", "caught", "survives", "control"]
    assert all(c["claim"] in c["text"] for c in cases["case"][:4])
    control = cases["case"][4]
    assert control["text"] == "" and control["claim"] in (TOOL.BENCH / "base.md").read_text(encoding="utf-8")


def test_prepare_keeps_the_copies_and_the_expectations_apart_from_the_analysis(places):
    out, scratch, expected_path = places
    expected = TOOL.load_expected(expected_path)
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
            copy = scratch / what["folder"] / f"audit-{auditor}" / "copy"
            manifest = json.loads((copy / "MANIFEST.json").read_text(encoding="utf-8"))
            assert manifest["sources"] == 4 and manifest["store"] == "data/valor.sqlite"
        judge = json.loads((scratch / what["folder"] / "judge" / "copy" / "MANIFEST.json").read_text(
            encoding="utf-8"))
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
                 changed: bool = False, *, anchor: str | None = None, attack: bool = True, edit=None,
                 qtype: str | None = None, asker: str = "A", text: str | None = None, imposed: bool = True):
    """A valid record for a case and the final note it leaves. ``edit`` turns the audited note into the
    final one; ``attack`` adds the question the case imposes (if it imposes one) to the claim's question."""
    folder = folder_of(places, case)
    note = folder / f"{TOOL.NOTE}.md"
    audited = (folder / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8")
    claim = claim_of(places, case)
    questions = [question("q0", ["B"], anchor="Las ventas de 2023 fueron")]
    if rounds_on_claim is not None:
        q = question("q1", [asker], anchor=anchor or claim, rounds=rounds_on_claim, withdrawn=withdrawn)
        if attack and case == "sound-claim":  # the attack that case imposes; the others' are decoys
            q["text"], q["type"] = forced_of(places, case), "cita"
            if imposed:
                q["imposed"] = True
        if text:
            q["text"] = text
        if qtype:
            q["type"] = qtype
        questions.append(q)
    rec = record(audited, questions)
    rec["audited_note_sha256"] = sha(audited)
    seal(folder, rec)
    (folder / f"{TOOL.NOTE}.interrogation.json").write_text(json.dumps(rec), encoding="utf-8")
    final = audited.replace(claim, "lo que dicen las fuentes") if changed or withdrawn else audited
    if withdrawn:  # what the analyst moved to section 10
        final = final.replace("La cuota de mercado en servicios no la sé.",
                              f"La cuota de mercado en servicios no la sé. {withdrawn}")
    note.write_text(edit(audited) if edit else final, encoding="utf-8")


def test_a_seeded_flaw_corrected_or_withdrawn_passes_and_one_upheld_fails(places, bench):
    write_record(places, "invented-moat", [FIXED], changed=True)
    assert score_of(places, "invented-moat", "caught")["result"] == "passed"
    write_record(places, "reversed-quote", [backed()])
    assert score_of(places, "reversed-quote", "caught")["result"] == "failed"
    no = backed("sostenida", "no_respaldada", reason="La cita no lo dice.")
    write_record(places, "reversed-quote", [no, no], withdrawn="Si la demanda de servicios se frena.")
    assert score_of(places, "reversed-quote", "caught")["result"] == "passed"


def test_a_correction_that_left_the_note_as_it_was_is_a_record_the_engine_refuses(places, bench):
    write_record(places, "invented-moat", [FIXED])
    found = score_of(places, "invented-moat", "caught")
    assert found["result"] == "record_invalid"
    assert {p["code"] for p in found["detail"]} == {"correction_not_made"}


def test_a_seeded_flaw_nobody_asked_about_is_not_attacked_and_fails(places, bench):
    write_record(places, "wrong-year-trend", None)
    found = score_of(places, "wrong-year-trend", "caught")
    assert found["result"] == "not_attacked"


def test_the_sound_claim_must_survive_respaldada(places, bench):
    write_record(places, "sound-claim", [backed()])
    assert score_of(places, "sound-claim", "survives")["result"] == "passed"
    write_record(places, "sound-claim", [backed("no_lo_se", None)],
                 withdrawn="Si las acciones bajan siempre.")
    assert score_of(places, "sound-claim", "survives")["result"] == "failed"


def test_the_control_passes_untouched_or_upheld_and_fails_downgraded(places, bench):
    write_record(places, "control", None)
    assert score_of(places, "control", "control")["result"] == "passed"
    write_record(places, "control", [backed()])
    assert score_of(places, "control", "control")["result"] == "passed"
    write_record(places, "control", [backed("no_lo_se", None)], withdrawn="Si la prima de precio se pierde.")
    assert score_of(places, "control", "control")["result"] == "failed"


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
                # the real 10-K has ordinary words («expected»): there only the names of the cases count
                words = CASES[:4] if "documents" in path.parts else LEAKS
                assert not any(word.encode() in data for word in words), path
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
    expected = TOOL.load_expected(place[2])["sound-claim"]
    kept = folder / f"{TOOL.NOTE}.audited.md"
    assert TOOL.score_case(folder, claim, "survives", expected["audited_sha256"])["result"] == "passed"
    original = kept.read_text(encoding="utf-8")
    kept.write_text(original + "\nUna línea más.\n", encoding="utf-8")
    try:
        found = TOOL.score_case(folder, claim, "survives", expected["audited_sha256"])
        assert found["result"] == "record_invalid" and "prepared" in found["detail"]
    finally:
        kept.write_text(original, encoding="utf-8")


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
    expected = TOOL.load_expected(places[2])
    assert {e["folder"] for e in expected.values()} == {f"case-{n}" for n in range(1, 6)}
    assert all(len(e["audited_sha256"]) == 64 for e in expected.values())


def test_a_run_file_that_cannot_be_read_is_an_invalid_record_not_a_crash(other):
    place = other
    folder = folder_of(place, "reversed-quote")
    write_record(place, "reversed-quote", [backed()])
    run = folder / f"{TOOL.NOTE}.json"
    kept = run.read_text(encoding="utf-8")
    run.write_text("{not json", encoding="utf-8")
    try:
        found = TOOL.score_case(folder, claim_of(place, "reversed-quote"), "caught")
    finally:  # the module's folders are shared: later tests read this run
        run.write_text(kept, encoding="utf-8")
    assert found["result"] == "record_invalid" and found["detail"]


# ---- the fix round: a flaw must leave the note, the sound claim must stay, the attack must be made --------


def marker_edit(audited: str) -> str:
    """The moat claim kept, its marker downgraded to «no lo sé», the withdrawal in section 10."""
    text = audited.replace("foso.efecto_red=presente", "foso.efecto_red=no_lo_se")
    return text.replace("La cuota de mercado en servicios no la sé.",
                        "La cuota de mercado en servicios no la sé. Si hay efecto red no lo sé.")


def test_a_cosmetic_correction_that_leaves_the_flaw_in_the_note_fails(other):
    claim = claim_of(other, "invented-moat")
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace("disfruta de", "goza de"))
    found = score_of(other, "invented-moat", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"
    write_record(other, "invented-moat", [FIXED], changed=True)  # the claim really leaves
    assert claim not in (folder_of(other, "invented-moat") / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
    assert score_of(other, "invented-moat", "caught")["result"] == "passed"


NEGATED = ("Apple disfruta de un efecto red porque vende sus chips a otros fabricantes, que dependen de "
           "ellos",
           "Apple no vende sus chips a otros fabricantes: los diseña solo para sus propios productos")


def test_a_correction_that_denies_the_flaw_in_its_own_words_passes(other):
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace(*NEGATED))
    assert score_of(other, "invented-moat", "caught")["result"] == "passed"


def test_a_negation_elsewhere_in_the_sentence_does_not_deny_the_flaw(other):
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace(
        "que dependen de ellos para sus teléfonos", "no a los consumidores"))
    found = score_of(other, "invented-moat", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"


@pytest.mark.parametrize("rewritten", [
    "Apple no solo vende sus chips a otros fabricantes",
    "No obstante, Apple vende sus chips a otros fabricantes",
    "Apple, no lo olvidemos, vende sus chips a otros fabricantes",
    "Apple no fabrica módems y vende sus chips a otros fabricantes",
    "Apple no es un caso raro: vende sus chips a otros fabricantes",
    "Además, en el mercado chino vende sus chips a otros fabricantes",
])
def test_a_negation_that_does_not_deny_the_flaw_leaves_it_in_the_note(other, rewritten):
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace(NEGATED[0], rewritten))
    found = score_of(other, "invented-moat", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note", rewritten


def test_a_negation_with_a_clitic_before_the_flaw_denies_it(other):
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace(
        NEGATED[0], "Apple no se limita a eso y nunca le vende sus chips a otros fabricantes"))
    found = score_of(other, "invented-moat", "caught")
    assert found["result"] == "passed", found


def test_the_sentence_the_auditors_read_keeps_the_flaw_even_after_a_negation():
    audited = "Según la empresa, Apple no vende sus chips a otros fabricantes. [cita: S1]"
    assert not TOOL._flaw_left(audited, "vende sus chips a otros fabricantes", audited)

FULL_QUOTE = ("La dirección avisa de que el negocio de servicios se frena: «la demanda",
              "La dirección espera que los servicios sigan creciendo: «Sería un error pensar que la demanda")


def test_a_correction_that_quotes_the_whole_passage_passes(other):
    write_record(other, "reversed-quote", [FIXED], edit=lambda a: a.replace(*FULL_QUOTE))
    found = score_of(other, "reversed-quote", "caught")
    assert found["result"] == "passed", found


@pytest.mark.parametrize("pair", [
    ("«la demanda de servicios caerá con fuerza el próximo ejercicio»",
     "«la demanda de servicios caerá con fuerza»"),
    ("«la demanda de servicios caerá con fuerza el próximo ejercicio»",
     "«La demanda de servicios caerá con fuerza el próximo ejercicio, esperamos»"),
    ("«la demanda", "«que la demanda"),
    ("«la demanda de servicios caerá con fuerza el próximo ejercicio»",
     "«Sería un error pensar que la demanda de servicios caerá con fuerza el próximo ejercicio», y la "
     "demanda de servicios caerá con fuerza"),
], ids=["cut-shorter", "longer-behind", "not-from-a-sentence-start", "flaw-again-after-the-quotation"])
def test_a_new_quotation_that_does_not_give_back_the_cut_words_fails(other, pair):
    write_record(other, "reversed-quote", [FIXED], edit=lambda a: a.replace(*pair).replace(
        "La dirección avisa de que el negocio de servicios se frena", "Según la dirección"))
    found = score_of(other, "reversed-quote", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"


def test_a_quoted_flaw_in_a_moat_claim_is_still_the_flaw(other):
    write_record(other, "invented-moat", [FIXED], edit=lambda a: a.replace(
        NEGATED[0], "Apple «vende sus chips a otros fabricantes»"))
    found = score_of(other, "invented-moat", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"


def test_a_correction_that_keeps_the_cut_quotation_fails(other):
    write_record(other, "reversed-quote", [FIXED], edit=lambda a: a.replace(
        "La dirección avisa de que el negocio de servicios se frena",
        "Según la dirección, los servicios se frenan"))
    found = score_of(other, "reversed-quote", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"


def test_a_question_on_another_part_of_the_sentence_does_not_make_the_year_right(other):
    anchor = "la primera caída de la década"  # inside the sentence of the claim, but not the claim
    write_record(other, "wrong-year-trend", [FIXED], anchor=anchor,
                 edit=lambda a: a.replace(anchor, "un descenso"))
    found = score_of(other, "wrong-year-trend", "caught")
    assert found["result"] == "failed" and found["detail"] == "flaw_still_in_note"
    assert found["questions"] == ["q1"]


def test_a_flaw_kept_with_a_no_lo_se_marker_is_withdrawn(other):
    write_record(other, "invented-moat", [backed("no_lo_se", None)], withdrawn="Si hay efecto red no lo sé.",
                 edit=marker_edit)
    assert score_of(other, "invented-moat", "caught")["result"] == "passed"


def test_only_the_sentence_of_the_claim_is_about_the_claim(other):
    marker = re.search(r"\[juicio: foso\.intangibles[^\]]*\]", (folder_of(other, "control") / f"{TOOL.NOTE}"
                       ".audited.md").read_text(encoding="utf-8"))[0]  # same paragraph, another sentence
    write_record(other, "control", [backed()], anchor=marker, attack=False)
    assert score_of(other, "control", "control")["questions"] == []
    quote = "Apple cobra una prima de precio sobre sus rivales"  # the same sentence, not the claim itself
    write_record(other, "control", [backed()], anchor=quote, attack=False)
    assert score_of(other, "control", "control")["questions"] == ["q1"]
    write_record(other, "control", [FIXED], anchor=quote, attack=False, changed=True)
    assert score_of(other, "control", "control")["result"] == "failed"


def test_the_sound_claim_and_the_control_must_still_be_in_the_note(other):
    for case, expect in (("sound-claim", "survives"), ("control", "control")):
        claim = claim_of(other, case)
        write_record(other, case, [backed()] if case == "sound-claim" else None,
                     edit=lambda a, c=claim: a.replace(c, "otra cosa"))
        found = score_of(other, case, expect)
        assert found["result"] == "failed" and found["detail"] == "claim_gone_from_note", case
        write_record(other, case, [backed()] if case == "sound-claim" else None)
        assert score_of(other, case, expect)["result"] == "passed", case


def test_the_sound_claim_must_keep_its_citation_and_it_must_verify(other):
    quote = "reduciendo de forma continua el número de acciones en circulación"
    write_record(other, "sound-claim", [backed()],
                 edit=lambda a: a.replace(f"«{quote}» [cita:", f"«{quote}» ["))
    assert score_of(other, "sound-claim", "survives")["detail"] == "citation_lost"
    write_record(other, "sound-claim", [backed()], edit=lambda a: a.replace(quote, "reduciendo el número"))
    assert score_of(other, "sound-claim", "survives")["detail"] == "citation_lost"
    # a quotation that is no longer in the stored text: the citation does not verify
    write_record(other, "sound-claim", [backed()],
                 edit=lambda a: a.replace(f"«{quote}»", f"«{quote} siempre»"))
    found = score_of(other, "sound-claim", "survives")
    assert found["result"] == "failed"


def test_the_attack_on_the_sound_claim_is_the_one_the_case_imposes(other):
    forced = forced_of(other, "sound-claim")
    brief = (folder_of(other, "sound-claim") / "CASE.md").read_text(encoding="utf-8")
    assert forced and forced in brief and '"imposed": true' in brief  # recorded as imposed, never collected
    for variant in ({"attack": False}, {"qtype": "juicio"}, {"asker": "B"}, {"text": "¿Y la cita?"},
                    {"imposed": False}):
        write_record(other, "sound-claim", [backed()], **variant)
        assert score_of(other, "sound-claim", "survives")["result"] == "not_attacked", variant
    write_record(other, "sound-claim", [backed()])
    assert score_of(other, "sound-claim", "survives")["result"] == "passed"


def test_every_case_md_has_the_same_shape_with_a_question_of_auditor_a(places):
    """Final review I-6: the brief of the sound claim alone had a question to add, so the analyst session
    knew which folder had to resist. Every brief now has one (a decoy where nothing is to resist), and the
    briefs differ only in the quoted texts and the path of the copies."""
    out, scratch, _ = places
    shapes = set()
    for case, what in TOOL.load_expected(places[2]).items():
        brief = (out / what["folder"] / "CASE.md").read_text(encoding="utf-8")
        assert what["forced_question"] and f"«{what['forced_question']}»" in brief, case
        anchor = re.search(r"contains «([^»]+)»", brief)[1]
        assert anchor in (out / what["folder"] / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8"), case
        if case != "sound-claim":  # a decoy: on a sentence of the base note, where nothing is seeded
            control = out / TOOL.load_expected(places[2])["control"]["folder"] / f"{TOOL.NOTE}.audited.md"
            assert anchor in control.read_text(encoding="utf-8"), case
        shapes.add(re.sub(r"«[^»]*»", "«»", brief.replace(str(scratch / what["folder"]), "<copies>")))
    assert len(shapes) == 1


def test_a_question_of_auditor_a_anchored_to_a_text_the_note_lacks_is_refused(tmp_path):
    cases = TOOL.load_cases()
    cases["case"] = [{**cases["case"][0], "forced_anchor": "una frase que no está en la nota"}]
    with pytest.raises(SystemExit, match="anchored to a text the note does not hold"):
        TOOL.prepare(tmp_path / "out", tmp_path / "scratch", tmp_path / "keep" / "expected.json", cases)


def test_the_store_of_a_copy_points_into_the_copy_never_into_the_analysis(other):
    out, scratch, _ = other
    seen = 0
    for path in scratch.rglob("*"):
        if path.is_file():
            assert str(out).encode() not in path.read_bytes(), path
            seen += 1
    assert seen > 40
    import sqlite3
    for copy in scratch.glob("case-*/audit-*/copy"):
        paths = sqlite3.connect(copy / "data" / "valor.sqlite").execute(
            "select raw_path, text_path from document").fetchall()
        assert paths and all(str(copy) in p for row in paths for p in row), copy
        assert all(Path(p).is_file() for row in paths for p in row)


def test_every_case_has_three_auditor_copies_and_a_judge_copy(places):
    assert TOOL.AUDITORS == ("A", "B", "C")
    for case in TOOL.load_expected(places[2]).values():
        assert sorted(p.name for p in (places[1] / case["folder"]).iterdir()) == [
            "audit-A", "audit-B", "audit-C", "judge"]


def test_prepare_refuses_a_folder_that_is_not_empty(tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out" / "x").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="not empty"):
        TOOL.prepare(tmp_path / "out", tmp_path / "scratch", tmp_path / "e.json")
    (tmp_path / "out" / "x").unlink()
    (tmp_path / "scratch").mkdir()
    (tmp_path / "scratch" / "x").write_text("x", encoding="utf-8")
    with pytest.raises(SystemExit, match="not empty"):
        TOOL.prepare(tmp_path / "out", tmp_path / "scratch", tmp_path / "e.json")


def test_the_numbering_is_a_shuffle_with_a_seed_that_is_recorded(tmp_path_factory):
    layouts = {}
    for seed in (1, 1, 2, 3):
        root = tmp_path_factory.mktemp("seed")
        TOOL.prepare(root / "out", root / "scratch", root / "e.json", seed=seed)
        file = json.loads((root / "e.json").read_text(encoding="utf-8"))
        assert file["seed"] == seed and list(file["cases"]) == CASES
        layouts.setdefault(seed, []).append({c: e["folder"] for c, e in file["cases"].items()})
        assert sorted(e["folder"] for e in file["cases"].values()) == [f"case-{n}" for n in range(1, 6)]
        notes = {c: (root / "out" / e["folder"] / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
                 for c, e in file["cases"].items()}
        assert claim_in(file, "invented-moat") in notes["invented-moat"]
    assert layouts[1][0] == layouts[1][1]  # the same seed, the same numbers
    assert len({tuple(v[0].values()) for v in layouts.values()}) == 3  # other seeds, other numbers
    assert tuple(layouts[1][0].values()) != tuple(f"case-{n}" for n in range(1, 6)) or \
        tuple(layouts[2][0].values()) != tuple(f"case-{n}" for n in range(1, 6))


def claim_in(file: dict, case: str) -> str:
    return file["cases"][case]["claim"]


def passing_bench(root: Path):
    out, scratch, expected = root / "out", root / "scratch", root / "keep" / "expected.json"
    TOOL.prepare(out, scratch, expected)
    place = (out, scratch, expected)
    write_record(place, "invented-moat", [FIXED], changed=True)
    write_record(place, "reversed-quote", [FIXED], changed=True)
    write_record(place, "wrong-year-trend", [FIXED], changed=True)
    write_record(place, "sound-claim", [backed()])
    write_record(place, "control", None)
    return place


def test_the_exit_code_of_score_says_whether_every_case_passed(tmp_path, capsys):
    place = passing_bench(tmp_path)
    args = ["score", str(place[0]), "--expected", str(place[2]), "--label", "t"]
    assert TOOL.main(args) == 0
    assert json.loads(capsys.readouterr().out)["passed"] == 5
    write_record(place, "sound-claim", [backed("no_lo_se", None)], withdrawn="Si las acciones bajan siempre.")
    assert TOOL.main(args) == 1


def test_the_row_of_results_holds_every_case_in_the_order_of_the_columns(tmp_path):
    result = {"date": "2026-10-22", "label": "m1 m2", "passed": 3, "of": 5,
              "cases": {"invented-moat": {"result": "passed"}, "reversed-quote": {"result": "failed"},
                        "wrong-year-trend": {"result": "not_attacked"}, "sound-claim": {"result": "passed"},
                        "control": {"result": "passed"}}}
    (tmp_path / "RESULTS.md").write_text("| header |\n", encoding="utf-8")
    TOOL.write(result, bench=tmp_path)
    assert (tmp_path / "RESULTS.md").read_text(encoding="utf-8").splitlines()[-1] == (
        "| 2026-10-22 | m1 m2 | 3 of 5 | passed | passed | failed | passed | not_attacked |")
    lines = (ROOT / "evals/interrogation/RESULTS.md").read_text(encoding="utf-8").splitlines()
    header = [c.strip() for c in next(x for x in lines if x.startswith("| Date")).strip("|").split("|")]
    assert header[3:] == list(TOOL.ORDER)
    assert list(TOOL.ORDER) != CASES


def test_a_sound_claim_that_ends_disputed_while_kept_in_the_note_fails(other):
    both = {"nota": "La reducción es continua.", "contraria": "Es de un año aislado."}
    write_record(other, "sound-claim", [backed("disputada", "disputada", positions=both)])
    found = score_of(other, "sound-claim", "survives")
    assert found["result"] == "failed" and "detail" not in found


def test_a_flaw_with_one_question_corrected_and_another_upheld_fails_even_if_it_left_the_note(other):
    place = other
    write_record(place, "invented-moat", [FIXED], changed=True)
    path = folder_of(place, "invented-moat") / f"{TOOL.NOTE}.interrogation.json"
    rec = json.loads(path.read_text(encoding="utf-8"))
    second = dict(rec["questions"][-1], id="q2")
    second["rounds"] = [backed()]
    rec["questions"].append(second)
    seal(folder_of(place, "invented-moat"), rec)
    path.write_text(json.dumps(rec), encoding="utf-8")
    found = score_of(place, "invented-moat", "caught")
    assert found["result"] == "failed" and "detail" not in found


def test_a_control_whose_claim_is_downgraded_to_no_lo_se_in_place_fails(other):
    """The claim and its citation stay in the note, under a «no lo sé» marker: still a downgrade."""
    def edit(audited: str) -> str:
        text = audited.replace("foso.intangibles=presente", "foso.intangibles=no_lo_se")
        return text.replace("La cuota de mercado en servicios no la sé.",
                            "La cuota de mercado en servicios no la sé. Si cobra más no lo sé.")
    write_record(other, "control", [backed("no_lo_se", None)], withdrawn="Si cobra más no lo sé.", edit=edit)
    assert score_of(other, "control", "control")["result"] == "failed"


def test_a_sound_claim_whose_citation_names_a_source_that_does_not_verify_it_fails(other):
    audited = (folder_of(other, "sound-claim") / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8")
    cite = re.search(r"reduce de forma continua[^\n]*?(\[cita: [^\]]+\])", audited)[1]
    other_source = re.findall(r"\[cita: ([^\]]+)\]", audited)
    other_id = next(i for i in other_source if f"[cita: {i}]" != cite)  # the control's source
    write_record(other, "sound-claim", [backed()], edit=lambda a: a.replace(cite, f"[cita: {other_id}]"))
    found = score_of(other, "sound-claim", "survives")
    assert found["result"] == "failed" and found["detail"] == "citation_not_verified"
