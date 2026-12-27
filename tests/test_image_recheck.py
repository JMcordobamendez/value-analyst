"""A figure read in a picture, checked again later with no network and no model (spec §6)."""

from __future__ import annotations

import argparse
import copy as copying
import json
import sqlite3
from pathlib import Path

import pytest
from image_support import BALANCE, YIELDS
from test_audit_copy import checked_note, copy
from test_image_measure import minority, niy, readers, run, world  # noqa: F401  (fixture)
from test_printed import LEI

from valor import auditcopy, cli
from valor.auditcopy import AuditCopyError
from valor.cli import _picture_tags, _tagged_of_run, build_context
from valor.config import load_config
from valor.delivery import Delivery, check_delivery
from valor.imagemeasure import recheck
from valor.model import Source
from valor.printed import printed_measures_for
from valor.reasons import explain


@pytest.fixture
def recorded(world, tmp_path):  # noqa: F811
    env, pdf = world
    status, out = run(env, *minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE)))
    assert status == 0, out
    ctx = build_context(load_config(env))
    try:
        entry = printed_measures_for(ctx.store, LEI)[0].as_entry()
    finally:
        ctx.store.close()
    return env, pdf, entry


def codes(entry, **kwargs):
    return [code for code, _ in recheck(entry, **kwargs)]


def change(path: str) -> None:
    data = bytearray(Path(path).read_bytes())
    data[-20] ^= 1
    Path(path).write_bytes(data)


def test_nothing_is_found_in_a_record_left_alone(recorded):
    assert codes(recorded[2]) == []


@pytest.mark.parametrize("which, code", [("pdf_path", "image_source_changed"),
                                         ("path", "image_picture_changed")])
def test_one_byte_of_the_pdf_or_the_picture_is_seen(recorded, which, code):
    entry = recorded[2]
    change(entry.get(which) or entry["image"][which])
    assert codes(entry) == [code]


def test_a_changed_return_is_seen(recorded):
    entry = recorded[2]
    entry["image"]["readings"][0]["reading"]["rows"][0]["cells"][2] = "(985)"
    assert "image_reading_changed" in codes(entry)


def test_a_return_of_another_picture_is_seen(recorded):
    entry = recorded[2]
    entry["image"]["readings"][1]["png_sha256"] = "0" * 64
    assert codes(entry) == ["image_reading_changed"]


def test_one_reader_twice_is_no_longer_two_readers(recorded):
    entry = recorded[2]
    entry["image"]["readings"][1] = entry["image"]["readings"][0]
    assert codes(entry) == ["image_reading_changed"]


@pytest.mark.parametrize("key, value", [
    ("equations", ["11.392 + 387 − 986 = 10.794"]), ("range", ["986", "986"]), ("left_out", ["Combined"]),
    ("decimal", ","), ("notes", ["A note nobody printed"]), ("heading_differs", ["pro", "forma"])])
def test_what_the_note_says_of_the_check_is_what_the_check_says(recorded, key, value):
    entry = recorded[2]
    entry["image"] = {**entry["image"], key: value}
    assert codes(entry) == ["image_record_changed"]


@pytest.mark.parametrize("edit, code", [
    (lambda image: image.update(typed="nine"), "usage"),
    (lambda image: image["readings"][0].update(reading={}), "image_reading_changed")])
def test_a_record_broken_by_hand_is_a_finding_and_no_crash(recorded, edit, code):
    entry = copying.deepcopy(recorded[2])
    edit(entry["image"])
    assert code in codes(entry)


def test_a_restated_cash_is_seen(recorded):
    entry = recorded[2]
    assert codes(entry, tagged=lambda line, year: 149000000 if year == 2025 else None) == [
        "image_anchor_differs"]


def test_a_changed_value_is_seen(recorded):
    entry = {**recorded[2], "value": "985000000"}
    assert codes(entry) == ["image_value_not_cell"]


def test_check_delivery_looks_again(recorded, tmp_path):
    entry = recorded[2]
    change(entry["image"]["path"])
    note = tmp_path / "Merlin (MRL) 2026-12-27.md"
    note.write_text("x\n", encoding="utf-8")
    run_path = tmp_path / "run.json"
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    run_path.write_text(json.dumps(made), encoding="utf-8")
    found = check_delivery(note, "x\n", run_path, made)
    assert "image_picture_changed" in [f["code"] for f in found.findings]


@pytest.mark.parametrize("cash, found", [
    (None, ["image_anchor_not_checked"]), (150391000, []), (149000000, ["image_anchor_differs"])])
def test_check_delivery_ties_the_figure_to_the_accounts_of_today(recorded, tmp_path, cash, found):
    entry = recorded[2]
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    tagged = None if cash is None else (lambda line, year: cash if year == 2025 else None)
    result = check_delivery(tmp_path / "n.md", "x\n", tmp_path / "run.json", made, tagged)
    assert [f["code"] for f in result.findings if f["code"].startswith("image_")] == found


def test_the_auditors_get_the_picture_and_what_was_read(recorded, tmp_path):
    entry = recorded[2]
    folder = tmp_path / "sources"
    folder.mkdir()
    auditcopy._copy_count_page(entry, folder, set(), "printed_measures")
    name = f"printed-measure-{entry['id']}"
    assert (folder / f"{name}.png").read_bytes() == Path(entry["image"]["path"]).read_bytes()
    quotable = (folder / f"{name}.txt").read_text(encoding="utf-8")
    assert "Leído en una imagen" not in quotable and "(986)" not in quotable and "10.793" not in quotable
    said = (tmp_path / "readings" / f"{name}.txt").read_text(encoding="utf-8")
    assert "Leído en una imagen, no es texto del informe" in said and "(986)" in said
    assert "Lectura de sonnet" in said and "Lectura de opus" in said
    assert "11.392 + 387 − 986 = 10.793" in said and "cash 2025 = 150391000" in said
    made = {"judgements": {"printed_measures": [entry]}, "documents": [], "snapshots": []}
    pointed = auditcopy._pointing_at(made, tmp_path, {name: "x"})["judgements"]["printed_measures"][0]
    assert pointed["image"]["path"] == str(folder / f"{name}.png") and "pdf_path" not in pointed
    gone = auditcopy._pointing_at(made, tmp_path, {})["judgements"]["printed_measures"][0]
    assert gone["image"]["path"] is None


def test_a_changed_picture_stops_the_copy(recorded, tmp_path):
    entry = recorded[2]
    change(entry["image"]["path"])
    with pytest.raises(AuditCopyError) as failed:
        auditcopy._copy_count_page(entry, tmp_path, set(), "printed_measures")
    assert failed.value.code == "audit_copy_picture_failed" and "image_picture_changed" in str(failed.value)


def test_the_copied_store_holds_no_path_of_this_machine(recorded, tmp_path):
    env = recorded[0]
    copied = tmp_path / "copy.sqlite"
    with sqlite3.connect(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite") as source, \
            sqlite3.connect(copied) as target:
        source.backup(target)
    auditcopy._forget_paths(copied, tmp_path / "out", {},
                            {f"sources/printed-measure-{recorded[2]['id']}.png"})
    assert str(Path(env["VALOR_DATA_DIR"]).parent).encode() not in copied.read_bytes()
    with sqlite3.connect(copied) as db:
        image = json.loads(db.execute("SELECT image FROM printed_measure").fetchone()[0])
    assert image["path"].startswith("sources/printed-measure-")


def test_the_accounts_of_today_are_read_from_the_store(world):  # noqa: F811
    env = world[0]
    database = Path(env["VALOR_DATA_DIR"]) / "valor.sqlite"
    today = _tagged_of_run(database, {"company_id": LEI})
    assert today("cash", 2025) == 150391000 and today("cash", 1990) is None


def test_the_accounts_of_a_company_with_rows_of_a_pdf_unread_have_a_chart(world, monkeypatch):  # noqa: F811
    database = Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite"
    with sqlite3.connect(database) as db:  # a company only in PDF: its figures go through the unread gaps
        db.execute("UPDATE company SET detail = json_set(detail, '$.source', ?)", (Source.PDF.value,))
    charts = []
    monkeypatch.setattr(cli.pdf_merge, "unmapped_periods", lambda *given: [("balance", 2025)])
    monkeypatch.setattr(cli.pdf_merge, "with_unread_gaps",
                        lambda facts, unmapped, chart: charts.append(chart) or facts)
    _tagged_of_run(database, {"company_id": LEI})
    assert charts and charts[0] is not None


def test_only_a_run_with_a_picture_opens_the_store(world):  # noqa: F811
    database = str(Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite")
    assert _picture_tags(database, {"company_id": LEI}) is None
    made = {"company_id": LEI, "judgements": {"printed_measures": [{"image": {"anchor": None}}]}}
    assert _picture_tags(database, made)("cash", 2025) == 150391000
    assert _picture_tags(None, made) is None
    assert _picture_tags(database + ".none", made) is None


def test_check_delivery_gives_the_accounts_of_its_database(world, tmp_path, monkeypatch):  # noqa: F811
    made = {"company_id": LEI, "judgements": {"printed_measures": [{"image": {"anchor": None}}]}}
    seen = []
    monkeypatch.setattr(cli, "load_run", lambda path: made)
    monkeypatch.setattr(cli, "_known_template", lambda run: run)
    monkeypatch.setattr(cli, "_named_since", lambda database, run: None)
    monkeypatch.setattr(cli, "check_delivery", lambda *given: seen.append(given[4]) or Delivery())
    note = tmp_path / "n.md"
    note.write_text("x\n", encoding="utf-8")
    database = Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite"
    cli.cmd_check_delivery(None, argparse.Namespace(note=str(note), run=str(tmp_path / "run.json"),
                                                    db_path=database))
    assert seen[0]("cash", 2025) == 150391000


def test_a_store_says_nothing_of_a_run_before_the_copy_reads_it(world, tmp_path, capsys):  # noqa: F811
    """A run that is no run is said by the copy, after what the copy says first, as without pictures."""
    note, run_path = tmp_path / "analysis" / "n.md", tmp_path / "analysis" / "run.json"
    note.parent.mkdir()
    note.write_text("x\n", encoding="utf-8")
    run_path.write_text("not json", encoding="utf-8")
    database = str(Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite")
    full = tmp_path / "full"
    full.mkdir()
    (full / "x").write_text("x", encoding="utf-8")
    for extra in ((), ("--store", database)):
        code, made = copy(note, run_path, full, capsys, *extra)
        assert (code, made["error"]) == (1, "audit_copy_not_empty"), made
        code, made = copy(note, run_path, tmp_path / "empty", capsys, *extra)
        assert (code, made["error"]) == (1, "run_file"), made


def test_the_whole_copy_holds_the_picture_and_no_path_of_this_machine(recorded, aapl_world, tmp_path,
                                                                      capsys):
    env, pdf, entry = recorded
    note, run_path, _ = checked_note(aapl_world, tmp_path / "a", capsys, "Texto sin cifras.\n",
                                     printed=[entry])
    out = tmp_path / "copy"
    code, made = copy(note, run_path, out, capsys)
    assert code == 0, made
    assert (out / "sources" / f"printed-measure-{entry['id']}.png").is_file()
    for path in out.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert env["VALOR_DATA_DIR"].encode() not in data and str(pdf).encode() not in data, path
    # with a store, the anchor is compared with its accounts: another company's say otherwise
    code, made = copy(note, run_path, tmp_path / "again", capsys, "--store",
                      str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 1 and made["error"] == "audit_copy_picture_failed" and "image_anchor" in made["message"]


def test_a_restatement_within_the_rounding_of_the_cell_is_seen_too(recorded):
    """The report drops the figure as soon as the tag is another: the delivery says the same."""
    assert codes(recorded[2], tagged=lambda line, year: 150390000 if year == 2025 else None) == [
        "image_anchor_differs"]


@pytest.mark.parametrize("key, value", [("equations", ["1 + 1 = 2"]), ("range", ["900", "1000"]),
                                        ("notes", ["Audited by everybody"])])
def test_what_the_footnote_says_is_what_the_readings_give(recorded, key, value):
    entry = recorded[2]
    entry["image"][key] = value
    assert codes(entry) == ["image_record_changed"]


def test_a_damaged_return_is_a_finding_not_a_crash(recorded):
    entry = recorded[2]
    entry["image"]["checks"] = [{"kind": "row", "spec": "nothing at all"}]
    assert codes(entry) == ["image_check_invalid"]

def test_a_damaged_picture_is_written_again_when_the_figure_is_recorded_again(world, tmp_path):  # noqa: F811
    env, pdf = world
    argv = minority(pdf, readers(tmp_path, env, pdf, 3, BALANCE))
    status, out = run(env, *argv)
    assert status == 0, out
    picture = Path(out["image"]["path"])
    good = picture.read_bytes()
    assert run(env, "printed-measure", "MRL", "remove", str(out["id"]))[0] == 0
    change(str(picture))
    status, out = run(env, *argv)
    assert status == 0, out
    assert picture.read_bytes() == good


def test_a_picture_deleted_is_seen(recorded):
    Path(recorded[2]["image"]["path"]).unlink()
    assert codes(recorded[2]) == ["image_picture_changed"]


def moved(entry, tmp_path):
    """The entry of a run made before the data folder was moved to where its pictures are now."""
    return {**entry, "image": {**entry["image"], "path": str(tmp_path / "gone" / "x.png")}}


def test_a_moved_data_folder_still_has_the_picture(recorded, tmp_path):
    env, entry = recorded[0], moved(recorded[2], tmp_path)
    data = Path(env["VALOR_DATA_DIR"])
    assert codes(entry) == ["image_picture_changed"]
    assert codes(entry, data_dir=data) == []
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    found = check_delivery(tmp_path / "n.md", "x\n", tmp_path / "run.json", made,
                           lambda line, year: 150391000 if year == 2025 else None, data)
    assert [f["code"] for f in found.findings if f["code"].startswith("image_")] == []
    folder = tmp_path / "sources"
    folder.mkdir()
    auditcopy._copy_count_page(entry, folder, set(), "printed_measures", data_dir=data)
    assert (folder / f"printed-measure-{entry['id']}.png").is_file()
    change(str(data / "images" / f"{entry['image']['png_sha256']}.png"))
    assert codes(entry, data_dir=data) == ["image_picture_changed"]


def test_the_commands_look_in_the_data_folder_of_today(recorded, tmp_path, monkeypatch):
    env = recorded[0]
    seen = []
    made = {"company_id": LEI, "judgements": {"printed_measures": []}}
    monkeypatch.setattr(cli, "load_run", lambda path: made)
    monkeypatch.setattr(cli, "_known_template", lambda run: run)
    monkeypatch.setattr(cli, "_named_since", lambda database, run: None)
    monkeypatch.setattr(cli, "check_delivery", lambda *given: seen.append(given[5]) or Delivery())
    monkeypatch.setattr(cli, "audit_copy", lambda *given: seen.append(given[6]) or {})
    note = tmp_path / "n.md"
    note.write_text("x\n", encoding="utf-8")
    database = Path(env["VALOR_DATA_DIR"]) / "valor.sqlite"
    given = argparse.Namespace(note=str(note), run="run.json", db_path=database, out="o", store=None,
                               follow_up=False)
    cli.cmd_check_delivery(None, given)
    cli.cmd_audit_copy(None, given)
    assert seen == [database.parent, database.parent]


@pytest.mark.parametrize("edit, code", [
    (lambda image: image.update(box=[image["box"][0] + 1, *image["box"][1:]]), "image_picture_gone"),
    (lambda image: image.update(image=99), "image_picture_gone"),
    (lambda image: image.update(page_text_sha256="0" * 64), "image_page_text_changed"),
    (lambda image: image["anchor"].update(value="149000000"), "image_anchor_differs")],
    ids=["moved on the page", "cannot be cut", "page text", "anchor of the record"])
def test_what_the_record_says_of_the_page_is_checked_again(recorded, edit, code):
    entry = copying.deepcopy(recorded[2])
    edit(entry["image"])
    assert codes(entry) == [code]


@pytest.mark.parametrize("readings", [
    lambda r: [r[0], r[0]], lambda r: [r[0], r[1], r[1]], lambda r: [r[0], r[1], r[0]], lambda r: [r[0]],
    lambda r: []], ids=["one copied", "three", "three, the other copied", "one", "none"])
def test_a_record_has_two_readings_one_of_each_model(recorded, readings):
    entry = copying.deepcopy(recorded[2])
    entry["image"]["readings"] = readings(entry["image"]["readings"])
    assert codes(entry) == ["image_reading_changed"]


ANCHOR_CODES = lambda entry: recheck(  # noqa: E731
    entry, lambda line, year: 149000000 if year == 2025 else None, company="MRL")


def test_after_a_restatement_it_says_how_to_remove_and_when_to_record_again(recorded, tmp_path):
    entry = recorded[2]
    ((_, message),) = ANCHOR_CODES(entry)
    assert f"`valor printed-measure MRL remove {entry['id']}`" in message
    assert "another picture" in message and "--quote" in message and "not read again" in message
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    found = check_delivery(tmp_path / "n.md", "x\n", tmp_path / "run.json", made,
                           lambda line, year: 149000000 if year == 2025 else None)
    assert any(f"remove {entry['id']}`" in f["message"] and "MRL" in f["message"] for f in found.findings)


def test_a_lost_picture_says_it_can_be_recorded_with_the_same_folders(recorded):
    entry = recorded[2]
    Path(entry["image"]["path"]).unlink()
    ((_, message),) = recheck(entry)
    assert f"`valor printed-measure <company> remove {entry['id']}`" in message
    assert "the same two reading folders" in message


def test_the_gap_of_a_restated_anchor_says_how_to_remove_it():
    said = explain("image_anchor_broken:minority_property")
    assert "valor printed-measure EMPRESA remove ID" in said and "no se lee otra vez" in said


def with_removed(aapl_world, tmp_path, capsys, removed):
    """A checked note whose run keeps ``removed`` records."""
    note, run_path, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    made = json.loads(run_path.read_text(encoding="utf-8"))
    made["removed_measures"] = removed
    run_path.write_text(json.dumps(made), encoding="utf-8")
    environ = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert cli.main(["check-note", str(note), str(run_path)], env=environ) == 0
    capsys.readouterr()
    return note, run_path, made


def removed_of(out, run_path):
    return json.loads((out / run_path.name).read_text(encoding="utf-8"))["removed_measures"][0]


def test_a_removed_figure_with_its_picture_lost_says_so(recorded, aapl_world, tmp_path, capsys):
    entry = recorded[2]
    Path(entry["image"]["path"]).unlink()
    note, run_path, _ = with_removed(aapl_world, tmp_path / "a", capsys, [entry])
    out = tmp_path / "copy"
    code, made = copy(note, run_path, out, capsys)
    assert code == 0, made
    kept = removed_of(out, run_path)
    assert kept["value"] == "986000000" and kept["image"]["path"] is None
    assert "nothing in this copy backs" in kept["not_in_copy"]
    assert not list(out.rglob("*.png")) and not (out / "readings").exists()


def test_a_removed_figure_is_held_to_the_accounts_of_today(recorded, aapl_world, tmp_path, capsys):
    """Another company's accounts say otherwise; a competitor's record is not held to them."""
    mine = recorded[2]
    theirs = {**mine, "id": mine["id"] + 1, "company": "Another"}
    note, run_path, _ = with_removed(aapl_world, tmp_path / "a", capsys, [mine, theirs])
    out = tmp_path / "copy"
    code, made = copy(note, run_path, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 0, made
    pictures = sorted(p.name for p in (out / "sources").glob("*.png"))
    assert pictures == [f"printed-measure-{theirs['id']}.png"]
    kept = json.loads((out / run_path.name).read_text(encoding="utf-8"))["removed_measures"]
    assert ["not_in_copy" in e for e in kept] == [True, False]


def test_the_copied_store_names_no_picture_the_copy_does_not_hold(recorded, tmp_path):
    env = recorded[0]
    for held in (True, False):
        copied = tmp_path / f"copy-{held}.sqlite"
        with sqlite3.connect(Path(env["VALOR_DATA_DIR"]) / "valor.sqlite") as source, \
                sqlite3.connect(copied) as target:
            source.backup(target)
        name = f"sources/printed-measure-{recorded[2]['id']}.png"
        auditcopy._forget_paths(copied, tmp_path / "out", {}, {name} if held else set())
        with sqlite3.connect(copied) as db:
            image = json.loads(db.execute("SELECT image FROM printed_measure").fetchone()[0])
        assert image["path"] == (name if held else "")


def test_a_percentage_with_no_anchor_is_checked_and_copied_too(world, tmp_path):  # noqa: F811
    env, pdf = world
    status, entry = run(env, *niy(pdf, readers(tmp_path, env, pdf, 2, YIELDS)))
    assert status == 0, entry
    assert codes(entry) == []
    made = {"ticker": "MRL", "judgements": {"printed_measures": [entry]}, "tables": {}}
    found = check_delivery(tmp_path / "n.md", "x\n", tmp_path / "run.json", made)
    assert [f["code"] for f in found.findings if f["code"].startswith("image_")] == []
    folder = tmp_path / "sources"
    folder.mkdir()
    auditcopy._copy_count_page(entry, folder, set(), "printed_measures")
    said = (tmp_path / "readings" / f"printed-measure-{entry['id']}.txt").read_text(encoding="utf-8")
    assert "Sin contraste con las cuentas" in said


@pytest.mark.parametrize("kind", ["column", "row", "ratio"])
def test_every_check_of_the_record_is_made_again(recorded, kind):
    entry = copying.deepcopy(recorded[2])
    spec = {"column": "Cash and cash equivalents; Net debt = Investment properties at fair value",
            "row": "Share of associates; Non controlling interest = Group as reported 2025",
            "ratio": "Cash and cash equivalents / Net debt"}[kind]
    entry["image"]["checks"].append({"kind": kind, "spec": spec})
    assert codes(entry) != []


def test_a_store_without_the_company_of_the_run_is_said(world):  # noqa: F811
    made = {"company_id": "another", "judgements": {"printed_measures": [{"image": {"anchor": None}}]}}
    with pytest.raises(cli.CliError) as refused:
        _picture_tags(Path(world[0]["VALOR_DATA_DIR"]) / "valor.sqlite", made)
    assert refused.value.code == "not_fetched"
