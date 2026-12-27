import io
import json
import sys

import pytest

from valor.cli import main

GOOD = {"title": "Yields 2025", "unit_text": "", "columns": ["2025"],
        "rows": [{"label": "Net initial yield", "cells": ["3.75%"]}], "notes": []}


@pytest.fixture
def folder(tmp_path):
    found = tmp_path / "reader"
    found.mkdir()
    (found / "table.png").write_bytes(b"\x89PNG not read here")
    return found


def give(monkeypatch, capsys, folder, text, model="opus"):
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode()), encoding="utf-8"))
    code = main(["image-return", "--copy", str(folder), "--model", model],
                env={"VALOR_DATA_DIR": str(folder.parent / "data"), "VALOR_OFFLINE": "1"})
    return code, json.loads(capsys.readouterr().out)


def test_a_return_is_saved_once_with_its_model(monkeypatch, capsys, folder):
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD))
    assert code == 0 and said["model"] == "opus"
    saved = json.loads((folder / "returned.json").read_text(encoding="utf-8"))
    assert saved["reading"] == GOOD and saved["model"] == "opus"
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_already_returned"


@pytest.mark.parametrize("text", ["not json", "{}", json.dumps({**GOOD, "extra": 1}),
                                  f"```json\n{json.dumps(GOOD)}\n```"])
def test_a_return_of_another_shape_is_not_saved(monkeypatch, capsys, folder, text):
    code, said = give(monkeypatch, capsys, folder, text)
    assert code == 1 and said["error"] == "image_reading_invalid"
    assert not (folder / "returned.json").exists()


def test_a_folder_without_a_picture_takes_no_return(monkeypatch, capsys, tmp_path):
    empty = tmp_path / "empty"
    empty.mkdir()
    code, said = give(monkeypatch, capsys, empty, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_return_not_a_folder"


@pytest.mark.parametrize("text", [
    json.dumps(GOOD)[:-1] + ', "rows": []}',  # the second would silently win
    json.dumps(GOOD).replace('"cells": ["3.75%"]', '"cells": ["3.74%"], "cells": ["3.75%"]'),
    json.dumps(GOOD).replace("Yields 2025", "\\ud800"),
    "[" * 100_000,
])
def test_a_return_that_would_have_to_be_repaired_is_not_saved(monkeypatch, capsys, folder, text):
    code, said = give(monkeypatch, capsys, folder, text)
    assert code == 1 and said["error"] == "image_reading_invalid"
    assert [p.name for p in folder.iterdir()] == ["table.png"]


def test_a_second_answer_leaves_the_first_as_it_was(monkeypatch, capsys, folder):
    give(monkeypatch, capsys, folder, json.dumps(GOOD))
    first = (folder / "returned.json").read_bytes()
    give(monkeypatch, capsys, folder, json.dumps({**GOOD, "title": "another"}), model="sonnet")
    assert (folder / "returned.json").read_bytes() == first


def test_a_link_in_the_place_of_the_return_writes_nothing_elsewhere(monkeypatch, capsys, folder):
    (folder / "returned.json").symlink_to(folder.parent / "elsewhere.json")
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_already_returned"
    assert not (folder.parent / "elsewhere.json").exists()


def test_only_the_two_models_read(monkeypatch, capsys, folder):
    code, said = give(monkeypatch, capsys, folder, json.dumps(GOOD), model="haiku")
    assert code == 1 and said["error"] == "usage"
    assert [p.name for p in folder.iterdir()] == ["table.png"]


@pytest.mark.parametrize("name", ["a-file", "with-more"])
def test_a_folder_that_is_not_a_readers_takes_no_return(monkeypatch, capsys, folder, name):
    where = folder.parent / name
    if name == "a-file":
        where.write_text("x")
    else:
        folder.rename(where)
        (where / "report.pdf").write_bytes(b"%PDF")
    code, said = give(monkeypatch, capsys, where, json.dumps(GOOD))
    assert code == 1 and said["error"] == "image_return_not_a_folder"
