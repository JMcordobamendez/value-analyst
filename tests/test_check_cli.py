"""``valor check-note`` on Apple: render, check, and the failures a careless edit makes."""

import json

from run_support import World

from valor.cli import main
from valor.runfile import sha256_file

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}; el PER es "
        "{{valor:market.per}}.\n\n{{valor-table:summary_figures}}\n")
NO_STORE = "no-store"


def prepare(world: World, tmp_path, text=NOTE):
    """The note rendered beside a copy of the run file; returns (note path, run path)."""
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(text, encoding="utf-8")
    run = world.copy_to(tmp_path)
    assert main(["render-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)}) == 0
    return note, run


def check(note, run, tmp_path):
    return main(["check-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(tmp_path / NO_STORE)})


def test_a_rendered_note_passes_and_the_result_is_saved_beside_the_run(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert code == 0 and out["ok"] is True and out["check"] == str(tmp_path / f"{run.stem}.check.json")
    assert saved["ok"] is True and saved["findings"] == []
    assert saved["printed_numbers"] and out["printed_numbers"] == saved["printed_numbers"]
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert saved["tables"] == {"matched": ["summary_figures"], "missing": others} and others
    assert saved["note_sha256"] == out["note_sha256"] and saved["format"] == "valor-check/1"
    assert saved["run_sha256"] == sha256_file(run) == out["run_sha256"]  # the run it was checked against
    assert not (tmp_path / NO_STORE).exists()  # no store, no user agent: the note and the run are enough


def test_a_figure_typed_in_after_rendering_fails_and_is_saved_as_failed(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    capsys.readouterr()
    code = check(note, run, tmp_path)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "note_check_failed"
    (found,) = out["findings"]
    assert (found["rule"], found["code"], found["token"]) == (6, "uncited_number", "99,9")
    saved = json.loads((tmp_path / f"{run.stem}.check.json").read_text(encoding="utf-8"))
    assert saved["ok"] is False and saved["findings"] == out["findings"]


def test_a_check_that_fails_says_its_warnings_too(aapl_world, tmp_path, capsys, monkeypatch):
    from valor import cli

    note, run = prepare(aapl_world, tmp_path)
    real = cli.check_note

    def with_a_warning(*args):
        result = real(*args)
        result.warnings = result.findings[:1]
        return result

    monkeypatch.setattr(cli, "check_note", with_a_warning)
    note.write_text(note.read_text(encoding="utf-8") + "\nAdemás ganó 99,9 M USD.\n", encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    out = json.loads(capsys.readouterr().out)
    assert [w["token"] for w in out["warnings"]] == ["99,9"]


def test_a_figure_changed_inside_its_anchor_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    text = note.read_text(encoding="utf-8")
    note.write_text(text.replace("383.285,0 M USD", "383.825,0 M USD"), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert found["code"] == "anchor_value" and found["line"] == 3


def test_a_table_of_the_engine_with_one_digit_changed_is_found(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    table = aapl_world.run["tables"]["summary_figures"]
    row = next(line for line in table.split("\n") if "Ventas" in line and any(c.isdigit() for c in line))
    digit = next(c for c in row if c.isdigit() and c != "9")
    changed = row.replace(digit, "9", 1)
    note.write_text(note.read_text(encoding="utf-8").replace(row, changed, 1), encoding="utf-8")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    (found,) = json.loads(capsys.readouterr().out)["findings"]
    assert (found["rule"], found["code"]) == (1, "table_changed") and found["token"] == changed[:120]


def test_a_note_with_windows_line_ends_is_the_same_note(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    note.write_bytes(note.read_bytes().replace(b"\n", b"\r\n"))
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0


def test_a_run_file_that_is_not_one_and_a_missing_note_are_errors_not_crashes(aapl_world, tmp_path, capsys):
    note, run = prepare(aapl_world, tmp_path)
    bad = tmp_path / "other.json"
    bad.write_text("[]", encoding="utf-8")
    capsys.readouterr()
    assert check(note, bad, tmp_path) == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    assert check(tmp_path / "none.md", run, tmp_path) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "io"
    assert not (tmp_path / "other.check.json").exists()


def test_an_empty_note_fails_for_lack_of_the_required_tables_but_a_short_one_may_omit_the_rest(
        aapl_world, tmp_path, capsys):
    assert aapl_world.run["required"] == ["summary_figures"]
    note, run = prepare(aapl_world, tmp_path, text="")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 1
    saved = json.loads(run.with_name(run.stem + ".check.json").read_text(encoding="utf-8"))
    assert [(f["code"], f["token"]) for f in saved["findings"]] == [("table_required", "summary_figures")]
    note, run = prepare(aapl_world, tmp_path, text="{{valor-table:summary_figures}}\n")
    capsys.readouterr()
    assert check(note, run, tmp_path) == 0
    out = json.loads(capsys.readouterr().out)
    others = [name for name in aapl_world.run["order"] if name != "summary_figures"]
    assert out["tables"]["matched"] == ["summary_figures"] and out["tables"]["missing"] == others
