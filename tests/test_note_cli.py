"""``valor render-note`` on Apple: in place, all or nothing, and without the store."""

import json

import pytest
from run_support import World

from valor.cli import main

NOTE = ("# Apple\n\nLas ventas de 2023 fueron {{valor:line.revenue:2023}}.\n\n"
        "{{valor-table:summary_figures}}\n")


def render(world: World, tmp_path, note_text=NOTE, run_path=None, env=None):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    note.write_text(note_text, encoding="utf-8")
    run = run_path or world.copy_to(tmp_path)
    env = env or {"VALOR_DATA_DIR": str(tmp_path / "nowhere")}
    return note, main(["render-note", str(note), str(run)], env=env)


def test_the_note_is_rewritten_in_place_with_the_figures_and_tables_of_the_run(aapl_world, tmp_path, capsys):
    note, code = render(aapl_world, tmp_path)
    out = json.loads(capsys.readouterr().out)
    text = note.read_text(encoding="utf-8")
    assert code == 0 and out == {"note": str(note), "references_rendered": 1, "anchors_refreshed": 0,
                                 "tables_inserted": ["summary_figures"]}
    assert "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->" in text
    assert aapl_world.run["tables"]["summary_figures"] in text
    assert "{{" not in text and not (tmp_path / "Apple (AAPL) 2026-10-22.md.tmp").exists()


def test_it_needs_neither_the_store_nor_the_sec_user_agent(aapl_world, tmp_path, capsys):
    _, code = render(aapl_world, tmp_path, env={"VALOR_DATA_DIR": str(tmp_path / "no-data")})
    capsys.readouterr()
    assert code == 0 and not (tmp_path / "no-data").exists()  # not even the folder of the database


def test_a_note_with_a_bad_reference_is_left_exactly_as_it_was(aapl_world, tmp_path, capsys):
    text = NOTE + "y {{valor:line.revenue:1999}}\n"
    note, code = render(aapl_world, tmp_path, text)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "render_failed"
    assert out["issues"] == [{"line": 6, "text": "{{valor:line.revenue:1999}}",
                              "code": "year_not_available", "message": out["issues"][0]["message"]}]
    assert note.read_text(encoding="utf-8") == text


def test_a_run_file_that_is_not_one_is_said_so(aapl_world, tmp_path, capsys):
    bad = tmp_path / "x.json"
    bad.write_text('{"format": "other"}', encoding="utf-8")
    _, code = render(aapl_world, tmp_path, run_path=bad)
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"
    _, code = render(aapl_world, tmp_path, run_path=tmp_path / "missing.json")
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"


def test_a_note_that_does_not_exist_is_an_io_error(aapl_world, tmp_path, capsys):
    code = main(["render-note", str(tmp_path / "none.md"), str(aapl_world.run_path)],
                env={"VALOR_DATA_DIR": str(tmp_path)})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "io"


def test_a_note_saved_with_windows_line_ends_is_read_and_written_with_unix_ones(aapl_world, tmp_path, capsys):
    note = tmp_path / "n.md"
    note.write_bytes(b"uno {{valor:line.revenue:2023}}\r\ndos\r\n")
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    capsys.readouterr()
    assert code == 0 and b"\r" not in note.read_bytes()


def test_rendering_twice_writes_nothing_the_second_time(aapl_world, tmp_path, capsys):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()
    first = note.stat().st_mtime_ns
    code = main(["render-note", str(note), str(aapl_world.run_path)], env={"VALOR_DATA_DIR": str(tmp_path)})
    out = json.loads(capsys.readouterr().out)
    assert code == 0 and (out["references_rendered"], out["anchors_refreshed"]) == (0, 1)
    assert note.stat().st_mtime_ns == first


# ---- round 1 ---------------------------------------------------------------------------------

def run_cli(command, note, run, tmp_path, env=None):
    return main([command, str(note), str(run)], env=env or {"VALOR_DATA_DIR": str(tmp_path)})


def test_the_note_is_written_whole_to_the_letter_with_its_final_newline(aapl_world, tmp_path, capsys):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()
    anchor = "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->"
    assert note.read_text(encoding="utf-8") == (
        f"# Apple\n\nLas ventas de 2023 fueron {anchor}.\n\n{aapl_world.run['tables']['summary_figures']}\n")


def test_a_note_that_is_not_utf8_is_an_io_error_and_is_not_touched(aapl_world, tmp_path, capsys):
    note = tmp_path / "n.md"
    raw = "Ventas {{valor:line.revenue:2023}}\n".encode("utf-16")
    note.write_bytes(raw)
    code = run_cli("render-note", note, aapl_world.run_path, tmp_path)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "io" and "UTF-8" in out["message"]
    assert note.read_bytes() == raw


def test_a_note_that_does_not_change_is_not_written_at_all(aapl_world, tmp_path, capsys, monkeypatch):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()

    def refuse(*_):
        raise AssertionError("the note was written again")

    monkeypatch.setattr("valor.cli.write_text", refuse)
    assert run_cli("render-note", note, aapl_world.run_path, tmp_path) == 0


def test_a_note_reached_through_a_symlink_is_written_where_the_link_points_with_its_mode(
        aapl_world, tmp_path, capsys):
    real = tmp_path / "vault" / "real.md"
    real.parent.mkdir()
    real.write_text(NOTE, encoding="utf-8")
    real.chmod(0o600)
    link = tmp_path / "link.md"
    link.symlink_to(real)
    code = run_cli("render-note", link, aapl_world.run_path, tmp_path)
    capsys.readouterr()
    assert code == 0 and link.is_symlink() and "{{" not in real.read_text(encoding="utf-8")
    assert real.stat().st_mode & 0o777 == 0o600


@pytest.mark.parametrize("command", ["render-note", "check-note"])
def test_the_commands_on_files_do_not_read_the_configuration(aapl_world, tmp_path, capsys, command):
    note, _ = render(aapl_world, tmp_path)
    capsys.readouterr()
    env = {"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "maybe", "VALOR_ALPHAVANTAGE_KEY": "k k"}
    code = run_cli(command, note, aapl_world.run_path, tmp_path, env=env)
    out = json.loads(capsys.readouterr().out)
    assert out.get("error") != "config" and code in (0, 1)


def test_the_commands_that_need_the_configuration_still_read_it(tmp_path, capsys):
    code = main(["status"], env={"VALOR_DATA_DIR": str(tmp_path), "VALOR_OFFLINE": "maybe"})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "config"


@pytest.mark.parametrize("command", ["render-note", "check-note"])
@pytest.mark.parametrize("missing", ["references", "tables", "order"])
def test_a_run_file_without_what_the_notes_need_is_a_run_file_error(
        aapl_world, tmp_path, capsys, command, missing):
    broken = {k: v for k, v in aapl_world.run.items() if k != missing}
    path = tmp_path / "broken.json"
    path.write_text(json.dumps(broken), encoding="utf-8")
    note = tmp_path / "n.md"
    note.write_text("Texto\n", encoding="utf-8")
    code = run_cli(command, note, path, tmp_path)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "run_file" and missing in out["message"]
    assert note.read_text(encoding="utf-8") == "Texto\n"


def test_a_malformed_placeholder_is_an_error_with_a_non_zero_exit_and_the_note_is_untouched(
        aapl_world, tmp_path, capsys):
    text = "Ventas {{valor:line.revenue:2023 fueron altas\n"
    note, code = render(aapl_world, tmp_path, text)
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "render_failed"
    assert out["issues"][0]["code"] == "malformed_reference" and out["issues"][0]["line"] == 1
    assert note.read_text(encoding="utf-8") == text
