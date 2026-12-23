"""``valor name-source``: the name the PDF prints for a source of the run."""

import json

import pytest
from run_support import World, report_tables
from test_snapshot_cli import URL, env

from valor.cli import main
from valor.runfile import RunFileError, load_run


def name(world: World, tmp_path, *args, capsys, run=None):
    run = run or world.copy_to(tmp_path)
    capsys.readouterr()
    code = main(["name-source", str(run), *args], env=env(tmp_path))
    return run, code, json.loads(capsys.readouterr().out)


def first(world):
    entry = world.run["documents"][0]
    return entry["id"], entry["filed"][:4]


def test_a_name_is_kept_in_the_run_and_nothing_else_changes(aapl_world, tmp_path, capsys):
    ident, year = first(aapl_world)
    run, code, out = name(aapl_world, tmp_path, ident, f"Informe anual, {year}", capsys=capsys)
    after = load_run(run)
    assert code == 0 and out["name"] == f"Informe anual, {year}"
    assert after.pop("source_names") == {ident: f"Informe anual, {year}"} and after == aapl_world.run


@pytest.mark.parametrize("words, code", [("x", "source_name_invalid"), ("Informe [1]", "source_name_invalid"),
                                         ("Informe 98765431", "source_name_invalid"),
                                         ("Informe 0000320193", "source_name_invalid")])  # only in its id
def test_a_bad_name_is_refused_and_the_run_is_left_alone(aapl_world, tmp_path, capsys, words, code):
    run, exit_code, out = name(aapl_world, tmp_path, first(aapl_world)[0], words, capsys=capsys)
    assert exit_code != 0 and out["error"] == code and "source_names" not in load_run(run)


def test_a_source_the_run_does_not_have_and_a_name_in_use_are_refused(aapl_world, tmp_path, capsys):
    one, two = first(aapl_world)[0], "web-000000000000"
    run = aapl_world.copy_to(tmp_path)
    page = {"id": two, "url": URL, "tier": "B", "published": None, "fetched_on": "2026-10-22", "kind": "html",
            "sha256": "0" * 64, "path": "/nowhere", "stale": False}
    run.write_text(json.dumps({**aapl_world.run, "snapshots": [page]}), encoding="utf-8")
    _, code, out = name(aapl_world, tmp_path, "nadie", "Informe anual", capsys=capsys, run=run)
    assert code != 0 and out["error"] == "source_unknown"
    assert name(aapl_world, tmp_path, one, "Informe anual", capsys=capsys, run=run)[1] == 0
    _, code, out = name(aapl_world, tmp_path, two, "Informe anual", capsys=capsys, run=run)
    assert code != 0 and out["error"] == "source_name_taken"
    _, code, out = name(aapl_world, tmp_path, two, "INFORME anual", capsys=capsys, run=run)
    assert code != 0 and out["error"] == "source_name_taken"  # the run would not load with it
    assert name(aapl_world, tmp_path, one, "Informe anual", capsys=capsys, run=run)[1] == 0  # its own again


def test_a_name_that_breaks_the_rules_can_be_replaced(aapl_world, tmp_path, capsys):
    ident, _ = first(aapl_world)
    run = aapl_world.copy_to(tmp_path)
    run.write_text(json.dumps({**aapl_world.run, "source_names": {ident: "Ventas 45 M EUR P"}}),
                   encoding="utf-8")
    with pytest.raises(RunFileError, match="45 M EUR P"):
        load_run(run)
    assert name(aapl_world, tmp_path, ident, "Informe anual", capsys=capsys, run=run)[1] == 0
    assert load_run(run)["source_names"] == {ident: "Informe anual"}


def test_making_the_tables_again_keeps_the_names(aapl_world, tmp_path, capsys):
    ident, _ = first(aapl_world)
    run, _, _ = name(aapl_world, tmp_path, ident, "Informe anual", capsys=capsys)
    report_tables(aapl_world.data_dir, "--run", str(run))
    assert load_run(run)["source_names"] == {ident: "Informe anual"}


@pytest.mark.parametrize("names", [[], {"a": 1}, {"a": " "}, {"a": "Ventas 45 M EUR ✓"},
                                   {"a": "Informe anual", "b": "informe anual"}])
def test_names_that_are_not_names_are_a_broken_run_file(aapl_world, tmp_path, names):
    run = aapl_world.copy_to(tmp_path)
    run.write_text(json.dumps({**aapl_world.run, "source_names": names}), encoding="utf-8")
    with pytest.raises(RunFileError, match="source_names"):
        load_run(run)
