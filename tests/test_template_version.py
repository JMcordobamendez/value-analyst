"""The template version of a run (Plan 8, part D): ``report-tables --run`` writes 2; a run that says nothing
is 1; one that says anything else is refused by the four commands that judge a note, before they read
anything else and without writing a file."""

import inspect
import json

import pytest
from interrogation_support import run_with

import valor.cli as cli
from valor.cli import main
from valor.interrogation import with_interrogation
from valor.runfile import build_run
from valor.template import TEMPLATE_VERSION


def test_report_tables_writes_the_current_version_into_the_run(aapl_world):
    assert TEMPLATE_VERSION == 2
    assert aapl_world.run["template_version"] == 2
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-12-05", params={}, order=[],
                      tables={}, references={}, documents=[], snapshots=[], engine="test")
    assert built["template_version"] == 2


def test_the_version_survives_the_interrogation_that_rewrites_the_run(aapl_world):
    written = with_interrogation(run_with(aapl_world.run), {"interrogation": "x"}, "0" * 64, {})
    assert written["template_version"] == 2


def folder_of(world, tmp_path, version):
    """The run of the world with ``template_version`` set to ``version``, a note and a PDF name beside it."""
    run = world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["template_version"] = version
    run.write_text(json.dumps(saved), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text("# Apple (AAPL)\n\n## Resumen\n\nTexto.\n", encoding="utf-8")
    return note, run


@pytest.mark.parametrize("version", [3, 0, "2", 2.0, True, None, [2]])
@pytest.mark.parametrize("command", ["check-note", "check-delivery", "render-pdf", "check-pdf"])
def test_the_four_commands_refuse_an_unknown_version_and_write_nothing(aapl_world, tmp_path, capsys,
                                                                        command, version):
    note, run = folder_of(aapl_world, tmp_path, version)
    target = tmp_path / "Apple (AAPL) 2026-10-22.pdf" if command == "check-pdf" else note
    before = sorted(p.name for p in tmp_path.iterdir())
    capsys.readouterr()
    code = main([command, str(target), str(run)])
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "template_version_unknown"
    assert "template version" in out["message"] and repr(version) in out["message"]
    assert sorted(p.name for p in tmp_path.iterdir()) == before


@pytest.mark.parametrize("version", [None, 1, 2])
def test_a_known_version_or_none_is_not_refused_by_check_note(aapl_world, tmp_path, capsys, version):
    note, run = folder_of(aapl_world, tmp_path, 1)
    saved = json.loads(run.read_text(encoding="utf-8"))
    if version is None:
        del saved["template_version"]
    else:
        saved["template_version"] = version
    run.write_text(json.dumps(saved), encoding="utf-8")
    capsys.readouterr()
    main(["check-note", str(note), str(run)])
    out = json.loads(capsys.readouterr().out)
    assert out.get("error") != "template_version_unknown"


def test_render_note_does_not_look_at_the_version(aapl_world, tmp_path, capsys):
    note, run = folder_of(aapl_world, tmp_path, 3)
    note.write_text("# Apple\n\n{{valor-table:summary_figures}}\n", encoding="utf-8")
    capsys.readouterr()
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / "nowhere")}) == 0


@pytest.mark.parametrize("name", ["cmd_render_note", "cmd_snapshot", "cmd_interrogation", "cmd_audit_copy"])
def test_the_other_note_commands_never_ask_for_the_version(name):
    assert "_known_template" not in inspect.getsource(getattr(cli, name))


@pytest.mark.parametrize("command", ["interrogation", "audit-copy"])
def test_interrogation_and_audit_copy_do_not_answer_template_version_unknown(aapl_world, tmp_path, capsys,
                                                                             command, tmp_path_factory):
    """Whatever else they answer (a missing record, say), a run of version 3 is not what stops them."""
    note, run = folder_of(aapl_world, tmp_path, 3)
    argv = [command, str(note), str(run)]
    if command == "audit-copy":
        argv += ["--out", str(tmp_path_factory.mktemp("copy-elsewhere") / "copy")]  # not inside the analysis
    capsys.readouterr()
    main(argv)
    out = capsys.readouterr().out
    assert out.strip() and "audit_copy_inside_analysis" not in out  # it got as far as reading the run
    assert "template_version_unknown" not in out and "template version" not in out
