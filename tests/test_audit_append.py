"""``valor audit-return --copy X --append``: an auditor saves a long return in several short commands."""

import json

import pytest
from interrogation_support import AUDITED, fake_copy, question, record, seal
from test_verbatim_commands import ANCHOR, ENV, RETURN, raw, run_return, stdin

from valor.auditreturn import LOCK
from valor.cli import main
from valor.interrogation import record_path
from valor.verbatim import check_verbatim

OTHER_ANCHOR = "La cuota de mercado en servicios no la sé"


def q(n: int, **change) -> dict:
    """A valid question, told apart by its text (no digits)."""
    word = "abcdefghijklmnopqrstuvwxyz"[n]
    text = f"¿Qué prueba sostiene el punto {word}? «ñ» \\ \""
    return {"type": "juicio", "anchor": ANCHOR, "text": text, "sources": [], **change}


def run_append(monkeypatch, capsys, folder, obj):
    stdin(monkeypatch, obj if isinstance(obj, (bytes, str)) else json.dumps(obj, ensure_ascii=False))
    code = main(["audit-return", "--copy", str(folder), "--append"], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def saved(folder) -> dict:
    return json.loads((folder / "returned.json").read_text(encoding="utf-8"))


def started(tmp_path, monkeypatch, capsys, questions):
    folder = fake_copy(tmp_path / "audit-A")
    assert run_return(monkeypatch, capsys, folder, raw({**RETURN, "questions": questions}))[0] == 0
    return folder


def test_append_adds_the_questions_in_order_and_keeps_every_string(tmp_path, monkeypatch, capsys):
    first, more, last = [q(0), q(1, anchor=OTHER_ANCHOR)], [q(2, sources=["web-000000000001"])], [
        q(3, mandatory={"kind": "override", "id": 1})]
    folder = started(tmp_path, monkeypatch, capsys, first)
    for batch in (more, last):
        code, out = run_append(monkeypatch, capsys, folder, {"questions": batch})
        assert code == 0 and out["file"] == str(folder / "returned.json")
    got = saved(folder)
    assert got == {"thesis": RETURN["thesis"], "questions": first + more + last}
    assert list(got["questions"][0]) == ["anchor", "sources", "text", "type"]  # canonical
    data = (folder / "returned.json").read_bytes()
    assert out["sha256"] == __import__("hashlib").sha256(data).hexdigest() and out["questions"] == 4
    assert [p.name for p in folder.iterdir() if p.name.endswith(".tmp") or p.name.startswith(".")] == [LOCK]


def test_append_writes_readable_utf8_and_escapes_only_what_utf8_cannot_hold(tmp_path, monkeypatch, capsys):
    folder = started(tmp_path, monkeypatch, capsys, [q(0)])
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(1)]})[0] == 0
    assert "«ñ»" in (folder / "returned.json").read_text(encoding="utf-8")
    lone = q(2, text="¿Qué prueba sostiene el punto \ud800 y el punto ñ?")
    code, _ = run_append(monkeypatch, capsys, folder, '{"questions": [' + json.dumps(lone) + "]}")
    assert code == 0 and saved(folder)["questions"][2] == lone and saved(folder)["questions"][1] == q(1)
    assert (folder / "returned.json").read_bytes().isascii()


def test_append_with_no_earlier_return_is_refused_with_a_code_of_its_own(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(0)]})
    assert code == 1 and out["error"] == "audit_return_no_earlier"
    assert not (folder / "returned.json").exists()


def test_append_refuses_a_judge_copy_and_a_folder_that_is_no_copy(tmp_path, monkeypatch, capsys):
    judge = fake_copy(tmp_path / "judge", judge=True)
    code, out = run_append(monkeypatch, capsys, judge, {"questions": [q(0)]})
    assert out["error"] == "audit_return_judge_copy"
    bare = tmp_path / "bare"
    bare.mkdir()
    assert run_append(monkeypatch, capsys, bare, {"questions": [q(0)]})[1]["error"] == "audit_return_not_copy"


@pytest.mark.parametrize("bad, code", [
    (b"{not json", "audit_return_unreadable"),
    (b"\xff\xfe", "audit_return_unreadable"),
    ([q(1)], "audit_return_invalid"),
    ({"thesis": "Otra tesis, de dos frases. Sin cifras.", "questions": [q(1)]}, "audit_return_invalid"),
    ({"questions": "no"}, "audit_return_invalid"),
    ({}, "audit_return_invalid"),
])
def test_append_wants_an_object_with_questions_and_nothing_else(tmp_path, monkeypatch, capsys, bad, code):
    folder = started(tmp_path, monkeypatch, capsys, [q(0)])
    kept = (folder / "returned.json").read_bytes()
    got, out = run_append(monkeypatch, capsys, folder, bad)
    assert got == 1 and out["error"] == code
    assert (folder / "returned.json").read_bytes() == kept


def test_append_over_the_cap_is_refused_and_the_earlier_file_is_unchanged(tmp_path, monkeypatch, capsys):
    folder = started(tmp_path, monkeypatch, capsys, [q(n) for n in range(9)])
    kept = (folder / "returned.json").read_bytes()
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(9), q(10)]})
    assert code == 1 and out["error"] == "audit_return_invalid"
    assert [p["code"] for p in out["problems"]] == ["too_many_questions"]
    assert (folder / "returned.json").read_bytes() == kept
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(9)]})[0] == 0  # ten fit


def test_mandatory_questions_stay_outside_the_cap(tmp_path, monkeypatch, capsys):
    folder = started(tmp_path, monkeypatch, capsys, [q(n) for n in range(10)])
    code, _ = run_append(monkeypatch, capsys, folder, {"questions": [
        q(10, mandatory={"kind": "override", "id": 1}), q(11, mandatory={"kind": "basis_reading", "id": 1})]})
    assert code == 0 and len(saved(folder)["questions"]) == 12


def test_append_over_the_dato_limit_is_refused_and_the_file_is_unchanged(tmp_path, monkeypatch, capsys):
    folder = started(tmp_path, monkeypatch, capsys, [q(0, type="dato"), q(1)])
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(2, type="dato")]})[0] == 0
    kept = (folder / "returned.json").read_bytes()
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(3, type="dato")]})
    assert code == 1 and [p["code"] for p in out["problems"]] == ["too_many_dato"]
    assert (folder / "returned.json").read_bytes() == kept


def test_a_mandatory_question_twice_is_refused_across_the_save_and_the_append(tmp_path, monkeypatch, capsys):
    item = {"kind": "override", "id": 1}
    folder = started(tmp_path, monkeypatch, capsys, [q(0, mandatory=item)])
    kept = (folder / "returned.json").read_bytes()
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(1, mandatory=dict(item))]})
    assert code == 1 and [p["code"] for p in out["problems"]] == ["mandatory_duplicate"]
    assert (folder / "returned.json").read_bytes() == kept
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(1, mandatory={"kind": "override",
                                                                                  "id": 2})]})[0] == 0


@pytest.mark.parametrize("change, problem", [
    ({"anchor": "un foso estrecho y roto"}, "anchor_not_in_note"),
    ({"text": "¿Y el 8 por ciento?"}, "digits_in_text"),
    ({"type": "opinion"}, "question_type"),
])
def test_append_with_a_bad_question_is_refused_and_the_earlier_file_is_unchanged(
        tmp_path, monkeypatch, capsys, change, problem):
    folder = started(tmp_path, monkeypatch, capsys, [q(0)])
    kept = (folder / "returned.json").read_bytes()
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(1), q(2, **change)]})
    assert code == 1 and out["error"] == "audit_return_invalid"
    assert out["problems"][0]["code"] == problem and out["problems"][0]["where"].startswith("questions[3]")
    assert (folder / "returned.json").read_bytes() == kept


def test_append_stops_when_the_earlier_file_is_no_return(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    (folder / "returned.json").write_bytes(b"{not json")
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [q(0)]})
    assert out["error"] == "audit_return_unreadable"
    assert (folder / "returned.json").read_bytes() == b"{not json"


def test_a_save_without_append_replaces_everything(tmp_path, monkeypatch, capsys):
    folder = started(tmp_path, monkeypatch, capsys, [q(0), q(1)])
    run_append(monkeypatch, capsys, folder, {"questions": [q(2)]})
    fresh = raw({"thesis": "Otra tesis, de dos frases. Sin cifras.", "questions": [q(3)]})
    assert run_return(monkeypatch, capsys, folder, fresh)[0] == 0
    assert (folder / "returned.json").read_bytes() == fresh
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(4)]})[0] == 0
    assert [x["text"] for x in saved(folder)["questions"]] == [q(3)["text"], q(4)["text"]]


def test_a_save_in_one_command_over_the_cap_is_refused_too(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    eleven = raw({**RETURN, "questions": [q(n) for n in range(11)]})
    code, out = run_return(monkeypatch, capsys, folder, eleven)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["too_many_questions"]


def test_audit_collect_and_the_verbatim_check_take_a_merged_return(tmp_path, monkeypatch, capsys):
    """Save, append, collect, then the record that copies those questions passes the check of the words."""
    folder = started(tmp_path, monkeypatch, capsys, [q(0)])
    assert run_append(monkeypatch, capsys, folder, {"questions": [q(1, anchor=OTHER_ANCHOR)]})[0] == 0
    merged = saved(folder)["questions"]
    work = tmp_path / "work"
    work.mkdir()
    note = work / "Apple (AAPL) 2026-10-22.md"
    note.write_text(AUDITED, encoding="utf-8")
    assert main(["audit-collect", str(folder / "returned.json"), "--auditor", "A", "--note", str(note)],
                env=ENV) == 0
    capsys.readouterr()
    questions = [question(f"q{i}", ["A"], anchor=m["anchor"]) | {"text": m["text"], "sources": m["sources"]}
                 for i, m in enumerate(merged, start=1)]
    rec = record(AUDITED, questions)
    rec["auditors"][0]["thesis"] = RETURN["thesis"]
    seal(work, rec, {"B": {"thesis": rec["auditors"][1]["thesis"], "questions": []},
                     "C": {"thesis": rec["auditors"][2]["thesis"], "questions": []}})
    record_path(note).write_text(json.dumps(rec), encoding="utf-8")
    assert check_verbatim(rec, work, AUDITED) == []
    rec["questions"][1]["text"] += " (reworded)"
    assert {"question_not_returned", "returned_question_missing"} <= {
        p.code for p in check_verbatim(rec, work, AUDITED)}


def test_a_save_says_how_many_questions_the_file_holds(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    code, out = run_return(monkeypatch, capsys, folder, raw({**RETURN, "questions": [q(0), q(1)]}))
    assert code == 0 and out["questions"] == 2


def test_an_auditor_may_name_a_share_count_as_its_mandatory_question(tmp_path, monkeypatch, capsys):
    folder = fake_copy(tmp_path / "audit-A")
    good = raw({**RETURN, "questions": [q(0, mandatory={"kind": "share_count", "id": 1})]})
    assert run_return(monkeypatch, capsys, folder, good)[0] == 0
    bad = raw({**RETURN, "questions": [q(0, mandatory={"kind": "concept", "id": 1})]})
    code, out = run_return(monkeypatch, capsys, folder, bad)
    assert code == 1 and '"share_count"' in out["problems"][0]["message"]  # every kind is named


@pytest.mark.parametrize("kind", [["override"], {"a": 1}, 3, None])
def test_an_odd_mandatory_kind_is_a_problem_not_a_crash(tmp_path, monkeypatch, capsys, kind):
    folder = fake_copy(tmp_path / "audit-A")
    bad = raw({**RETURN, "questions": [q(0, mandatory={"kind": kind, "id": 1})]})
    code, out = run_return(monkeypatch, capsys, folder, bad)
    assert code == 1 and [p["code"] for p in out.get("problems", [])] == ["mandatory_unknown"]
    first = raw({**RETURN, "questions": [q(0)]})
    run_return(monkeypatch, capsys, folder, first)
    odd = q(1, mandatory={"kind": kind, "id": 1})
    code, out = run_append(monkeypatch, capsys, folder, {"questions": [odd]})
    assert code == 1 and [p["code"] for p in out["problems"]] == ["mandatory_unknown"]


def test_appends_that_run_together_lose_no_question(tmp_path):
    """Real processes, started together: each reads, merges and writes under the lock of the copy."""
    import subprocess
    import sys
    import time

    folder = fake_copy(tmp_path / "audit-A")
    (folder / "returned.json").write_text(json.dumps({**RETURN, "questions": [q(0)]}), encoding="utf-8")
    go = time.time() + 1.5
    code = ("import sys, time; from valor.cli import main; "
            f"time.sleep(max(0, {go} - time.time())); "
            "sys.exit(main(['audit-return', '--copy', sys.argv[1], '--append'], env={'VALOR_OFFLINE': '1'}))")
    procs = [subprocess.Popen([sys.executable, "-c", code, str(folder)], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE) for _ in range(6)]
    for n, proc in enumerate(procs, start=1):
        proc.stdin.write(json.dumps({"questions": [q(n)]}).encode())
        proc.stdin.close()
    outs = [(proc.wait(timeout=60), json.loads(proc.stdout.read())) for proc in procs]
    assert [c for c, _ in outs] == [0] * 6
    assert sorted(o["questions"] for _, o in outs) == [2, 3, 4, 5, 6, 7]
    assert sorted(x["text"] for x in saved(folder)["questions"]) == sorted(q(n)["text"] for n in range(7))
