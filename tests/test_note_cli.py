"""``valor render-note`` on Apple: in place, all or nothing, and without the store."""

import json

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
