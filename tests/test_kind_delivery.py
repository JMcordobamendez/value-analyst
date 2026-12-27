"""A run file made before a company was named a bank or an insurer holds figures computed as an ordinary
company's: none of them is delivered."""

from __future__ import annotations

import json
import sqlite3

import pytest
from test_parts_acceptance import CASH, PSG, parts_of_prosegur, run
from test_parts_acceptance import world as world  # a fixture
from test_parts_financial import name_it, refused, undo_told

from valor.cli import main

NOTE = "# Nota\n\n{{valor-table:sources}}\n"
DELIVERS = ("render-note", "check-delivery", "render-pdf")


def made(capsys, root, *options):
    """(note, run file) of a report of the group."""
    path, note = str(root / "run.json"), root / "note.md"
    run(capsys, root, "report-tables", PSG, "--run", path, *options)
    note.write_text(NOTE, encoding="utf-8")
    return str(note), path


def assert_nothing_is_delivered(capsys, root, note, path, kind):
    before = open(note, encoding="utf-8").read()
    for command in DELIVERS:
        out = refused(capsys, root, command, note, path)
        assert out["error"] == f"{kind}_check_pending", (command, out)
    assert open(note, encoding="utf-8").read() == before


@pytest.mark.parametrize(("kind", "accepted"), [("bank", False), ("insurer", False), ("bank", True)])
def test_a_run_of_before_the_company_was_named_delivers_nothing(capsys, world, monkeypatch, kind, accepted):
    root, _ = world
    note, path = made(capsys, root)
    run(capsys, root, "render-note", note, path)
    name_it(capsys, root, monkeypatch, PSG, kind, accepted)
    assert_nothing_is_delivered(capsys, root, note, path, kind)


@pytest.mark.parametrize("named", [PSG, CASH])
def test_the_refusal_says_how_to_take_the_name_back_and_the_run_is_then_delivered(capsys, world, monkeypatch,
                                                                                named):
    root, _ = world
    note, path = made(capsys, root, "--peers", CASH)
    name_it(capsys, root, monkeypatch, named, "bank", False)
    told = refused(capsys, root, "render-note", note, path)["message"]
    assert named in told, told
    run(capsys, root, *undo_told(told))
    run(capsys, root, "render-note", note, path)


def test_a_run_of_an_accepted_bank_is_delivered(capsys, world, monkeypatch):
    root, _ = world
    name_it(capsys, root, monkeypatch, PSG, "bank", True)
    note, path = made(capsys, root)
    run(capsys, root, "render-note", note, path)


def test_a_run_with_a_peer_named_since_delivers_nothing_and_a_new_one_does(capsys, world, monkeypatch):
    root, _ = world
    note, path = made(capsys, root, "--peers", CASH)
    name_it(capsys, root, monkeypatch, CASH, "bank", False)
    assert_nothing_is_delivered(capsys, root, note, path, "bank")
    note, path = made(capsys, root, "--peers", CASH)  # the peer is said not to be covered
    run(capsys, root, "render-note", note, path)


def test_a_run_with_a_subsidiary_named_since_delivers_nothing_and_a_new_one_does(capsys, world, monkeypatch):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    note, path = made(capsys, root)
    name_it(capsys, root, monkeypatch, CASH, "insurer", False)
    assert_nothing_is_delivered(capsys, root, note, path, "insurer")
    note, path = made(capsys, root)  # the sum is a gap
    run(capsys, root, "render-note", note, path)



def schema(root, version):
    db = sqlite3.connect(root / "valor.sqlite")
    db.execute(f"PRAGMA user_version = {version}")
    db.commit()
    db.close()


def test_a_store_of_before_the_banks_does_not_block_a_delivery(capsys, world):
    root, _ = world
    note, path = made(capsys, root)
    run(capsys, root, "render-note", note, path)
    schema(root, 11)
    run(capsys, root, "render-note", note, path)
    out = main(["check-delivery", note, path], env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    assert json.loads(capsys.readouterr().out).get("error") != "store", out


@pytest.mark.parametrize("version", [12, 99])
def test_a_store_that_may_hold_a_bank_and_cannot_be_read_still_blocks(capsys, world, version):
    root, _ = world
    note, path = made(capsys, root)
    schema(root, version)
    assert refused(capsys, root, "render-note", note, path)["error"] == "store"
