"""``valor audit-return`` (the auditor saves its own words), ``valor audit-collect`` (the analyst takes the
file as it is) and ``valor judge-brief`` (the engine builds what the judge reads)."""

import io
import json
import os
import re
import sys

import pytest
from interrogation_support import AUDITED, backed, fake_copy, question, record, seal, sha

from valor.auditreturn import LOCK
from valor.cli import main
from valor.interrogation import record_path

ENV = {"VALOR_OFFLINE": "1"}
ANCHOR = "un foso amplio por su marca"
RETURN = {"thesis": "El foso es estrecho. La marca no impide cambiar de proveedor.",
          "questions": [{"type": "juicio", "anchor": ANCHOR, "text": "¿Qué prueba sostiene el foso?",
                         "sources": []}]}


def stdin(monkeypatch, data: bytes | str):
    raw = data.encode("utf-8") if isinstance(data, str) else data
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(raw), encoding="utf-8"))


def run_return(monkeypatch, capsys, folder, data):
    stdin(monkeypatch, data)
    code = main(["audit-return", "--copy", str(folder)], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def raw(obj=RETURN) -> bytes:
    """Bytes a model would write: an odd layout, non-ASCII text, no final newline."""
    return json.dumps(obj, ensure_ascii=False, indent=1).replace(": ", " :  ").encode("utf-8")


# ---- audit-return ---------------------------------------------------------------------------------


def test_audit_return_writes_the_input_byte_for_byte_and_says_its_hash(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    data = raw()
    code, out = run_return(monkeypatch, capsys, folder, data)
    assert code == 0 and (folder / "returned.json").read_bytes() == data
    assert out == {"file": str(folder / "returned.json"), "sha256": sha(data.decode("utf-8")), "questions": 1}
    assert [p.name for p in folder.iterdir() if p.name.endswith(".tmp") or p.name.startswith(".")] == [LOCK]


def test_audit_return_overwrites_the_earlier_return(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    run_return(monkeypatch, capsys, folder, raw())
    second = raw({**RETURN, "thesis": "Otra tesis, de dos frases. Sin cifras."})
    assert run_return(monkeypatch, capsys, folder, second)[0] == 0
    assert (folder / "returned.json").read_bytes() == second


@pytest.mark.parametrize("data, code", [
    (b"{not json", "audit_return_unreadable"),
    (b"\xff\xfe", "audit_return_unreadable"),
    (b"[1]", "audit_return_invalid"),
    (json.dumps({**RETURN, "thesis": 5}).encode(), "audit_return_invalid"),
    (json.dumps({**RETURN, "thesis": "Hay un 8 % de caída."}).encode(), "audit_return_invalid"),
    (json.dumps({**RETURN, "questions": "no"}).encode(), "audit_return_invalid"),
])
def test_audit_return_refuses_what_the_record_would_refuse_and_keeps_the_old_return(
        tmp_path, monkeypatch, capsys, data, code):
    folder = fake_copy(tmp_path / "audit-A")
    run_return(monkeypatch, capsys, folder, raw())
    kept = (folder / "returned.json").read_bytes()
    got, out = run_return(monkeypatch, capsys, folder, data)
    assert got == 1 and out["error"] == code
    assert (folder / "returned.json").read_bytes() == kept


def bad_question(**change):
    return json.dumps({**RETURN, "questions": [{**RETURN["questions"][0], **change}]}).encode()


@pytest.mark.parametrize("change, problem", [
    ({"type": "opinion"}, "question_type"),
    ({"text": "  "}, "question_text"),
    ({"text": "¿Y el 8 por ciento?"}, "digits_in_text"),
    ({"anchor": "foso"}, "anchor_too_short"),
    ({"anchor": "un foso estrecho y roto"}, "anchor_not_in_note"),
    ({"sources": "web-1"}, "question_sources"),
    ({"sources": [1]}, "question_sources"),
    ({"mandatory": {"kind": "concept", "id": 1}}, "mandatory_unknown"),
    ({"mandatory": "o1"}, "mandatory_unknown"),
])
def test_audit_return_names_the_rule_a_question_breaks(tmp_path, monkeypatch, capsys, change, problem):
    folder = fake_copy(tmp_path / "audit-A")
    code, out = run_return(monkeypatch, capsys, folder, bad_question(**change))
    assert code == 1 and out["error"] == "audit_return_invalid"
    assert problem in [p["code"] for p in out["problems"]]
    assert not (folder / "returned.json").exists()


def test_audit_return_accepts_a_mandatory_question_and_sources(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    data = bad_question(mandatory={"kind": "override", "id": 1}, sources=["web-000000000001"])
    assert run_return(monkeypatch, capsys, folder, data)[0] == 0


def test_audit_return_refuses_a_judge_copy_and_a_folder_that_is_no_copy(tmp_path, monkeypatch, capsys):
    judge = fake_copy(tmp_path / "judge", judge=True)
    code, out = run_return(monkeypatch, capsys, judge, raw())
    assert code == 1 and out["error"] == "audit_return_judge_copy"
    assert not (judge / "returned.json").exists()
    bare = tmp_path / "bare"
    bare.mkdir()
    code, out = run_return(monkeypatch, capsys, bare, raw())
    assert code == 1 and out["error"] == "audit_return_not_copy"
    other = fake_copy(tmp_path / "other")
    manifest = json.loads((other / "MANIFEST.json").read_text())
    (other / "MANIFEST.json").write_text(json.dumps({**manifest, "format": "valor-audit-copy/0"}))
    assert run_return(monkeypatch, capsys, other, raw())[1]["error"] == "audit_return_not_copy"


def test_audit_return_is_atomic(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    run_return(monkeypatch, capsys, folder, raw())
    kept = (folder / "returned.json").read_bytes()

    def broken(src, dst):
        raise OSError("disk full")

    monkeypatch.setattr(os, "replace", broken)
    stdin(monkeypatch, raw({**RETURN, "thesis": "Otra tesis, de dos frases. Sin cifras."}))
    assert main(["audit-return", "--copy", str(folder)], env=ENV) == 1
    capsys.readouterr()
    assert (folder / "returned.json").read_bytes() == kept
    assert sorted(p.name for p in folder.iterdir()) == [LOCK, "MANIFEST.json", "note.md", "returned.json"]


def test_audit_return_works_on_a_copy_made_by_audit_copy(aapl_world, tmp_path, capsys, monkeypatch):
    from test_audit_copy import checked_note

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras, de una frase larga.\n")
    out = tmp_path / "copy"
    assert main(["audit-copy", str(note), str(run), "--out", str(out), "--store",
                 str(aapl_world.data_dir / "valor.sqlite")]) == 0
    capsys.readouterr()
    data = bad_question(anchor="Texto sin cifras, de una frase larga.")
    code, made = run_return(monkeypatch, capsys, out, data)
    assert code == 0 and (out / "returned.json").read_bytes() == data
    judge = tmp_path / "judge"
    assert main(["audit-copy", str(note), str(run), "--out", str(judge)]) == 0
    capsys.readouterr()
    assert run_return(monkeypatch, capsys, judge, data)[1]["error"] == "audit_return_judge_copy"


# ---- audit-collect --------------------------------------------------------------------------------


def returned(tmp_path, monkeypatch, capsys, name="audit-A", data=None):
    folder = fake_copy(tmp_path / "scratch" / name)
    assert run_return(monkeypatch, capsys, folder, data or raw())[0] == 0
    return folder / "returned.json"


def collect(capsys, source, working, auditor="A"):
    note = working / "Apple (AAPL) 2026-10-22.md"
    code = main(["audit-collect", str(source), "--auditor", auditor, "--note", str(note)], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def test_audit_collect_copies_the_file_byte_for_byte_and_overwrites(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    working.mkdir()
    source = returned(tmp_path, monkeypatch, capsys)
    code, out = collect(capsys, source, working)
    target = working / "evidence" / "auditor-A.json"
    assert code == 0 and target.read_bytes() == source.read_bytes()
    assert out["file"] == str(target) and out["sha256"] == sha(source.read_bytes().decode("utf-8"))
    again = raw({**RETURN, "thesis": "Una tesis nueva, de dos frases. Sin cifras."})
    stdin(monkeypatch, again)
    assert main(["audit-return", "--copy", str(source.parent)], env=ENV) == 0
    capsys.readouterr()
    assert collect(capsys, source, working)[0] == 0
    assert target.read_bytes() == again
    assert [p.name for p in target.parent.iterdir()] == ["auditor-A.json"]


def test_audit_collect_refuses_a_source_that_is_not_named_returned_json(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    working.mkdir()
    source = returned(tmp_path, monkeypatch, capsys)
    other = source.with_name("mine.json")
    other.write_bytes(source.read_bytes())
    code, out = collect(capsys, other, working)
    assert code == 1 and out["error"] == "audit_collect_name"
    assert not (working / "evidence").exists()


def test_audit_collect_refuses_a_symbolic_link(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    working.mkdir()
    source = returned(tmp_path, monkeypatch, capsys)
    elsewhere = fake_copy(tmp_path / "scratch" / "audit-B")
    link = elsewhere / "returned.json"
    link.symlink_to(source)
    code, out = collect(capsys, link, working, "B")
    assert code == 1 and out["error"] == "audit_collect_symlink"


def test_audit_collect_refuses_a_source_inside_the_working_folder(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    folder = fake_copy(working / "audit-A")
    assert run_return(monkeypatch, capsys, folder, raw())[0] == 0
    code, out = collect(capsys, folder / "returned.json", working)
    assert code == 1 and out["error"] == "audit_collect_inside_analysis"


def test_audit_collect_refuses_a_folder_that_is_no_audit_copy_or_a_judge_copy(tmp_path, capsys):
    working = tmp_path / "work"
    working.mkdir()
    bare = tmp_path / "scratch" / "bare"
    bare.mkdir(parents=True)
    (bare / "returned.json").write_bytes(raw())
    assert collect(capsys, bare / "returned.json", working)[1]["error"] == "audit_collect_not_copy"
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    (judge / "returned.json").write_bytes(raw())
    assert collect(capsys, judge / "returned.json", working)[1]["error"] == "audit_collect_judge_copy"
    assert not (working / "evidence").exists()


def test_audit_collect_refuses_a_return_the_record_would_refuse(tmp_path, capsys):
    working = tmp_path / "work"
    working.mkdir()
    folder = fake_copy(tmp_path / "scratch" / "audit-A")
    (folder / "returned.json").write_bytes(bad_question(anchor="un foso estrecho y roto"))
    code, out = collect(capsys, folder / "returned.json", working)
    assert code == 1 and out["error"] == "audit_collect_invalid"
    assert out["problems"][0]["code"] == "anchor_not_in_note"
    (folder / "returned.json").write_bytes(b"{not json")
    assert collect(capsys, folder / "returned.json", working)[1]["error"] == "audit_collect_unreadable"
    assert collect(capsys, folder / "gone.json", working)[1]["error"] == "audit_collect_name"
    assert not (working / "evidence").exists()


def test_audit_collect_says_the_auditor_has_not_returned_when_the_file_is_not_there(tmp_path, capsys):
    working = tmp_path / "work"
    working.mkdir()
    folder = fake_copy(tmp_path / "scratch" / "audit-A")
    code, out = collect(capsys, folder / "returned.json", working)
    assert code == 1 and out["error"] == "audit_collect_missing" and "has not returned" in out["message"]


def test_audit_collect_refuses_the_return_of_another_auditor(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    working.mkdir()
    source = returned(tmp_path, monkeypatch, capsys)
    assert collect(capsys, source, working, "A")[0] == 0
    code, out = collect(capsys, source, working, "B")
    assert code == 1 and out["error"] == "audit_collect_duplicate"
    assert not (working / "evidence" / "auditor-B.json").exists()
    assert collect(capsys, source, working, "A")[0] == 0  # the same auditor can collect again


@pytest.mark.parametrize("odd", ["dir", "broken_link", "link"])
def test_audit_collect_names_an_odd_entry_of_the_evidence(tmp_path, monkeypatch, capsys, odd):
    working = tmp_path / "work"
    (working / "evidence").mkdir(parents=True)
    entry = working / "evidence" / "auditor-C.json"
    if odd == "dir":
        entry.mkdir()
    elif odd == "broken_link":
        entry.symlink_to(working / "nowhere.json")
    else:
        (working / "real.json").write_bytes(b"{}")
        entry.symlink_to(working / "real.json")
    source = returned(tmp_path, monkeypatch, capsys)
    code, out = collect(capsys, source, working)
    assert code == 1 and out["error"] == "audit_collect_evidence" and "auditor-C.json" in out["message"]
    assert not (working / "evidence" / "auditor-A.json").exists()


def test_what_the_commands_write_gets_the_mode_of_any_other_file(tmp_path, monkeypatch, capsys):
    old = os.umask(0o022)
    try:
        working = tmp_path / "work"
        working.mkdir()
        source = returned(tmp_path, monkeypatch, capsys)
        assert (source.stat().st_mode & 0o777) == 0o644
        assert collect(capsys, source, working)[0] == 0
        assert ((working / "evidence" / "auditor-A.json").stat().st_mode & 0o777) == 0o644
        note = working_with(tmp_path / "w2", [question("q1", ["A"], rounds=[FIRST])])
        assert brief(capsys, note, fake_copy(tmp_path / "scratch" / "judge", judge=True))[0] == 0
        assert ((note.parent / "evidence" / "judge-q1-1.md").stat().st_mode & 0o777) == 0o644
    finally:
        os.umask(old)


def test_audit_collect_names_its_auditor_as_a_plain_id(tmp_path, monkeypatch, capsys):
    working = tmp_path / "work"
    working.mkdir()
    source = returned(tmp_path, monkeypatch, capsys)
    for bad in ("../A", "A/b", "", "a b"):
        assert collect(capsys, source, working, bad)[1]["error"] == "audit_collect_auditor"
    assert not (working / "evidence").exists()


# ---- judge-brief ----------------------------------------------------------------------------------

DISPUTED = backed("disputada", None, answer="La trayectoria es real; admite dos lecturas.",
                  positions={"nota": "Las decisiones fueron acertadas.",
                             "contraria": "Fue un periodo favorable."})
FIRST = backed("sostenida", None, answer="Es la cifra del motor para ese ejercicio.")
THESIS_A = "Una tesis contraria muy reconocible. Y su segunda frase."


def working_with(tmp_path, questions):
    working = tmp_path / "work"
    working.mkdir(parents=True)
    note = working / "Apple (AAPL) 2026-10-22.md"
    note.write_text(AUDITED, encoding="utf-8")
    rec = record(AUDITED, questions)
    rec["auditors"][0]["thesis"] = THESIS_A
    record_path(note).write_text(json.dumps(rec), encoding="utf-8")
    return note


def brief(capsys, note, copy, qid="q1", n="1"):
    code = main(["judge-brief", str(note), "--question", qid, "--round", n, "--copy", str(copy)], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def test_judge_brief_writes_the_same_brief_in_the_judge_copy_and_the_working_folder(tmp_path, capsys):
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[FIRST])])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    code, out = brief(capsys, note, judge)
    assert code == 0 and set(out) == {"brief", "sha256"}
    assert out["brief"] == str(judge / "briefs" / "q1-1.md")
    kept = note.parent / "evidence" / "judge-q1-1.md"
    assert kept.read_bytes() == (judge / "briefs" / "q1-1.md").read_bytes()
    assert out["sha256"] == sha(kept.read_text(encoding="utf-8"))
    text = kept.read_text(encoding="utf-8")
    assert "¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría?" in text
    assert "Es la cifra del motor para ese ejercicio." in text
    assert "un foso amplio por su marca" in text
    assert "valor line.revenue 2023" in text


def test_judge_brief_is_deterministic_and_does_not_depend_on_the_copy(tmp_path, capsys):
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[FIRST])])
    first = brief(capsys, note, fake_copy(tmp_path / "scratch" / "judge", judge=True))[1]
    second = brief(capsys, note, fake_copy(tmp_path / "scratch2" / "judge-2", judge=True))[1]
    assert first["sha256"] == second["sha256"]
    kept = (note.parent / "evidence" / "judge-q1-1.md").read_bytes()
    assert sha(kept.decode("utf-8")) == first["sha256"]


def test_judge_brief_holds_the_parts_of_the_round_in_order(tmp_path, capsys):
    fixed = backed("corregida", None, answer="Se corrige la frase.", change="Matizada la frase.")
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[fixed]),
                                   question("q2", ["A"], rounds=[DISPUTED])])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    corrected = brief(capsys, note, judge, "q1")[1]
    text = open(corrected["brief"], encoding="utf-8").read()
    marks = ["un foso amplio por su marca", "¿Qué prueba sostiene", "corregida", "Se corrige la frase.",
             "Matizada la frase.", "valor line.revenue 2023"]
    assert [text.index(m) for m in marks] == sorted(text.index(m) for m in marks)
    assert "Fue un periodo favorable" not in text
    disputed = open(brief(capsys, note, judge, "q2")[1]["brief"], encoding="utf-8").read()
    assert "Las decisiones fueron acertadas." in disputed and "Fue un periodo favorable." in disputed
    assert "Matizada" not in disputed
    sustained = working_with(tmp_path / "b", [question("q1", ["A"], rounds=[
        backed("sostenida", None, change="Un cambio que no entra.",
               positions={"nota": "Postura que no entra.", "contraria": "Otra."})])])
    judge2 = fake_copy(tmp_path / "b" / "scratch" / "judge", judge=True)
    text = open(brief(capsys, sustained, judge2)[1]["brief"], encoding="utf-8").read()
    assert "Postura que no entra." not in text and "Un cambio que no entra." not in text


def test_judge_brief_carries_the_quotation_and_the_text_of_a_saved_command_output(tmp_path, capsys):
    saved = '{"company": "Apple Inc.", "gaps": []}\n'
    note = working_with(tmp_path, [])
    (note.parent / "evidence").mkdir()
    (note.parent / "evidence" / "q1.json").write_text(saved, encoding="utf-8")
    cited = backed("sostenida", None, evidence=[
        {"kind": "cita", "quote": "Las ventas netas fueron récord", "source": "0000320193-23-000106",
         "locator": "Item 7"},
        {"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "evidence/q1.json",
         "sha256": sha(saved)}])
    rec = json.loads(record_path(note).read_text())
    rec["questions"] = [question("q1", ["A"], rounds=[cited])]
    record_path(note).write_text(json.dumps(rec), encoding="utf-8")
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    text = open(brief(capsys, note, judge)[1]["brief"], encoding="utf-8").read()
    assert "cita 0000320193-23-000106, Item 7" in text and "Las ventas netas fueron récord" in text
    assert "valor gaps AAPL" in text and '{"company": "Apple Inc.", "gaps": []}' in text


def test_judge_brief_never_holds_the_thesis_the_models_the_askers_the_paths_or_an_earlier_reason(
        tmp_path, capsys):
    no = backed("sostenida", "no_respaldada", reason="Razón de la primera ronda que el segundo juez no ve.")
    second = backed("sostenida", None, answer="Segunda respuesta, con la misma prueba.")
    note = working_with(tmp_path, [question("q1", ["A", "B"], rounds=[no, second])])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    out = brief(capsys, note, judge, "q1", "2")[1]
    text = open(out["brief"], encoding="utf-8").read()
    assert "Segunda respuesta, con la misma prueba." in text
    assert not re.search(r"\b[ABC]\b", text)  # no asker, whatever the way it is written
    for leaked in (THESIS_A, "Una tesis contraria", "sonnet", "opus", "fable", "A (", "B (", "askers",
                   str(note.parent), str(judge), str(tmp_path), "Razón de la primera ronda", "primera ronda"):
        assert leaked not in text, leaked


def test_judge_brief_refuses_a_round_that_has_its_verdict(tmp_path, capsys):
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[backed()])])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    code, out = brief(capsys, note, judge)
    assert code == 1 and out["error"] == "judge_brief_ruled"
    assert not (note.parent / "evidence").exists() and not (judge / "briefs").exists()


def test_judge_brief_refuses_a_copy_that_is_not_a_judge_copy(tmp_path, capsys):
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[FIRST])])
    auditor = fake_copy(tmp_path / "scratch" / "audit-A")
    assert brief(capsys, note, auditor)[1]["error"] == "judge_brief_not_judge_copy"
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    (judge / "returned.json").write_text("{}")
    assert brief(capsys, note, judge)[1]["error"] == "judge_brief_not_judge_copy"
    bare = tmp_path / "scratch" / "bare"
    bare.mkdir()
    assert brief(capsys, note, bare)[1]["error"] == "judge_brief_not_judge_copy"
    assert not (note.parent / "evidence").exists()


@pytest.mark.parametrize("qid, n, code", [
    ("zz", "1", "judge_brief_question"), ("q1", "3", "judge_brief_round"), ("q1", "0", "judge_brief_round"),
    ("../q1", "1", "judge_brief_qid"), ("q 1", "1", "judge_brief_qid"),
])
def test_judge_brief_refuses_what_it_cannot_find_or_a_name_that_is_not_simple(tmp_path, capsys, qid, n, code):
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[FIRST])])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    got, out = brief(capsys, note, judge, qid, n)
    assert got == 1 and out["error"] == code


def test_judge_brief_refuses_a_withdrawn_answer(tmp_path, capsys):
    gone = backed("no_lo_se", None)
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[gone], withdrawn="Lo que no se sabe aquí.")])
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    assert brief(capsys, note, judge)[1]["error"] == "judge_brief_withdrawn"


def test_seal_helper_leaves_the_files_the_checks_read(tmp_path):
    rec = record(AUDITED, [question("q1", ["A"])])
    seal(tmp_path, rec)
    assert (tmp_path / "evidence" / "auditor-A.json").is_file()
    assert (tmp_path / "evidence" / "judge-q1-1.md").is_file()
    assert rec["questions"][0]["rounds"][0]["brief_sha256"]


def test_judge_brief_refuses_a_saved_output_that_is_not_the_one_the_answer_named(tmp_path, capsys):
    note = working_with(tmp_path, [])
    (note.parent / "evidence").mkdir()
    (note.parent / "evidence" / "q1.json").write_text('{"a": 1}\n', encoding="utf-8")
    cmd = backed("sostenida", None, evidence=[{"kind": "command", "argv": ["valor", "gaps", "AAPL"],
                                              "output": "evidence/q1.json", "sha256": "0" * 64}])
    rec = json.loads(record_path(note).read_text())
    rec["questions"] = [question("q1", ["A"], rounds=[cmd])]
    record_path(note).write_text(json.dumps(rec), encoding="utf-8")
    judge = fake_copy(tmp_path / "scratch" / "judge", judge=True)
    code, out = brief(capsys, note, judge)
    assert code == 1 and out["error"] == "judge_brief_output"
    assert not (judge / "briefs").exists()


def test_judge_brief_to_check_verbatim_end_to_end_with_the_scratch_deleted(tmp_path, capsys):
    """What the skill does: the brief of the engine, its hash in the round, then the check, with the judge's
    copy gone and with a rebuilt one."""
    import shutil

    from valor.verbatim import check_verbatim

    note = working_with(tmp_path, [question("q1", ["A"], rounds=[FIRST])])
    work = note.parent
    rec = json.loads(record_path(note).read_text(encoding="utf-8"))
    seal(work, {**rec, "questions": []})  # the returns of the auditors only
    (work / "evidence" / "auditor-A.json").write_text(json.dumps({
        "thesis": THESIS_A, "questions": [{"type": "juicio", "anchor": "un foso amplio por su marca",
                                           "text": rec["questions"][0]["text"], "sources": []}]},
        ensure_ascii=False), encoding="utf-8")
    for auditor in ("B", "C"):
        (work / "evidence" / f"auditor-{auditor}.json").write_text(json.dumps({
            "thesis": rec["auditors"]["ABC".index(auditor)]["thesis"], "questions": []}), encoding="utf-8")
    scratch = tmp_path / "scratch"
    code, out = brief(capsys, note, fake_copy(scratch / "judge", judge=True))
    assert code == 0
    round_ = rec["questions"][0]["rounds"][0]
    round_["verdict"], round_["brief_sha256"] = "respaldada", out["sha256"]
    assert check_verbatim(rec, work, AUDITED) == []
    shutil.rmtree(scratch)
    assert check_verbatim(rec, work, AUDITED) == []
    again = fake_copy(tmp_path / "scratch2" / "judge-2", judge=True)
    round_["verdict"] = round_["brief_sha256"] = None
    assert brief(capsys, note, again)[1]["sha256"] == out["sha256"]


def test_the_errors_about_a_ruled_round_say_how_to_get_a_new_brief(tmp_path, capsys):
    ruled = backed("sostenida", "respaldada")
    note = working_with(tmp_path, [question("q1", ["A"], rounds=[ruled])])
    code, out = brief(capsys, note, fake_copy(tmp_path / "scratch" / "judge", judge=True))
    assert code == 1 and out["error"] == "judge_brief_ruled"
    assert all(w in out["message"] for w in ("remove verdict, reason", "brief_sha256"))
