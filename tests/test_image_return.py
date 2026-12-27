import hashlib
import io
import json
import sys
from pathlib import Path

import pytest
from image_support import BALANCE, YIELDS, Sheet, image_pdf

from valor.cli import main
from valor.imagereturn import MODELS

GOOD = {"title": "Yields 2025", "unit_text": "", "columns": ["2025"],
        "rows": [{"label": "Net initial yield", "cells": ["3.75%"]}], "notes": []}


class Desk:
    """A data folder, a report with two pictures and the folders cut from it."""

    def __init__(self, tmp_path, monkeypatch, capsys):
        self.path, self.monkeypatch, self.capsys = tmp_path, monkeypatch, capsys
        self.env = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
        self.report = image_pdf(tmp_path / "r.pdf", [Sheet(table=BALANCE), Sheet(table=YIELDS)])

    def cut(self, page=1) -> Path:
        assert main(["image-table", str(self.report), "--page", str(page), "--image", "1", "--out",
                     str(self.path / "readers")], env=self.env) == 0
        return Path(json.loads(self.capsys.readouterr().out)["folder"])

    def give(self, folder, text=None, model="opus"):
        text = json.dumps(GOOD) if text is None else text
        self.monkeypatch.setattr(sys, "stdin",
                                 io.TextIOWrapper(io.BytesIO(text.encode()), encoding="utf-8"))
        code = main(["image-return", "--copy", str(folder), "--model", model], env=self.env)
        return code, json.loads(self.capsys.readouterr().out)

    def refused(self, code, folder, text=None, model="opus"):
        status, said = self.give(folder, text, model)
        assert status == 1 and said["error"] == code, said


@pytest.fixture
def desk(tmp_path, monkeypatch, capsys):
    return Desk(tmp_path, monkeypatch, capsys)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_a_return_is_saved_once_with_its_model_and_both_fingerprints(desk):
    folder = desk.cut()
    code, said = desk.give(folder)
    assert code == 0 and said["model"] == "opus"
    saved = json.loads((folder / "returned.json").read_text(encoding="utf-8"))
    assert saved["reading"] == GOOD and saved["model"] == "opus"
    assert saved["png_sha256"] == said["png_sha256"] == sha(folder / "table.png")
    assert said["returned_sha256"] == sha(folder / "returned.json")
    desk.refused("image_already_returned", folder)


def test_an_answer_is_not_replaced_even_if_its_file_is_deleted(desk):
    folder = desk.cut()
    desk.give(folder)
    (folder / "returned.json").unlink()
    desk.refused("image_already_returned", folder, json.dumps({**GOOD, "title": "another"}))
    assert not (folder / "returned.json").exists()


def test_a_picture_is_read_once_by_each_model_whatever_the_folder(desk):
    first, second, third = desk.cut(), desk.cut(), desk.cut()
    assert desk.give(first)[0] == 0
    desk.refused("image_already_returned", second)  # the same model again: a second try
    assert desk.give(second, model="sonnet")[0] == 0
    desk.refused("image_already_returned", third, model="sonnet")  # and no third reader
    assert desk.give(desk.cut(page=2))[0] == 0  # another picture


def test_the_same_original_picture_placed_otherwise_is_the_same_try(desk):
    desk.give(desk.cut())
    desk.report = image_pdf(desk.path / "s.pdf", [Sheet(table=BALANCE, width=420, at=(80, 200))])
    desk.refused("image_already_returned", desk.cut())


@pytest.mark.parametrize("text", ["not json", "", f"```json\n{json.dumps(GOOD)}\n```", "[" * 100_000])
def test_what_is_no_json_at_all_may_be_sent_again(desk, text):
    folder = desk.cut()
    desk.refused("image_reading_invalid", folder, text)
    assert desk.give(folder)[0] == 0


SLIPS = [
    "not json", "{}", "[]", json.dumps({**GOOD, "extra": 1}),
    json.dumps(GOOD)[:-1] + ', "rows": []}',  # the second would silently win
    json.dumps(GOOD).replace('"cells": ["3.75%"]', '"cells": ["3.74%"], "cells": ["3.75%"]'),
    json.dumps(GOOD).replace('"cells": ["3.75%"]', '"cells": []'),  # a row with a cell missing
    json.dumps(GOOD).replace("Yields 2025", "\\ud800"),
]


@pytest.mark.parametrize("text", SLIPS)
def test_a_slip_of_form_goes_back_to_the_same_reader_once(desk, text):
    folder = desk.cut()
    code, said = desk.give(folder, text)
    assert said["error"] == "image_reading_invalid" and "once more" in said["message"], said
    assert [p.name for p in folder.iterdir()] == ["table.png"]
    # no other reader takes its place
    desk.refused("image_already_returned", desk.cut())
    assert desk.give(folder)[0] == 0
    assert desk.give(desk.cut(), model="sonnet")[0] == 0


@pytest.mark.parametrize("text", SLIPS)
def test_a_second_slip_of_form_spends_the_try(desk, text):
    folder = desk.cut()
    desk.refused("image_reading_invalid", folder, "not json")
    code, said = desk.give(folder, text)
    assert said["error"] == "image_reading_invalid" and "no other answer" in said["message"], said
    desk.refused("image_already_returned", folder)
    desk.refused("image_already_returned", desk.cut())


def test_the_reason_of_a_slip_says_nothing_of_what_was_read(desk):
    """Fixed words: not a label, not a figure of any reading."""
    desk.give(desk.cut(), model="sonnet")
    folder = desk.cut()
    code, said = desk.give(folder, json.dumps(GOOD).replace('"cells": ["3.75%"]', '"cells": []'))
    assert said["message"].startswith("a row has not one cell for each column"), said
    assert "3.75" not in said["message"] and "yield" not in said["message"].lower()


@pytest.mark.parametrize("content", [b"", b"\x89PNG another", None])
def test_a_picture_changed_since_the_cut_takes_no_return(desk, content):
    folder = desk.cut()
    picture = folder / "table.png"
    picture.write_bytes(picture.read_bytes() + b"\0" if content is None else content)
    desk.refused("image_picture_changed", folder)
    assert not (folder / "returned.json").exists()


def test_a_link_in_the_place_of_the_return_writes_nothing_elsewhere(desk):
    folder = desk.cut()
    (folder / "returned.json").symlink_to(desk.path / "elsewhere.json")
    desk.refused("image_already_returned", folder)
    assert not (desk.path / "elsewhere.json").exists()


@pytest.mark.parametrize("model", ["haiku", "fable", "Opus"])
def test_only_the_two_models_read(desk, model):
    assert MODELS == ("sonnet", "opus")
    folder = desk.cut()
    desk.refused("usage", folder, model=model)
    assert [p.name for p in folder.iterdir()] == ["table.png"]


@pytest.mark.parametrize("how", ["empty", "a-file", "with-more", "copied", "made-by-hand"])
def test_a_folder_the_engine_did_not_make_takes_no_return(desk, how):
    folder = desk.cut()
    where = desk.path / how / folder.name
    where.parent.mkdir()
    if how == "empty":
        where.mkdir()
    elif how == "a-file":
        where.write_text("x")
    elif how == "with-more":
        (folder / "report.pdf").write_bytes(b"%PDF")
        where = folder
    else:  # the right picture in a folder of another place or name
        where = where if how == "copied" else desk.path / "made-by-hand" / "reader"
        where.mkdir()
        (where / "table.png").write_bytes((folder / "table.png").read_bytes())
    desk.refused("image_return_not_a_folder", where)
