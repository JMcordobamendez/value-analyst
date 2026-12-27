"""``valor audit-copy``: what the auditors of the interrogation get, and nothing else (Task 10)."""

import hashlib
import json
import shutil

import pytest
from run_support import World
from test_citation_cli import PAGE, QUOTE

from valor.cli import main
from valor.http import seed_cache
from valor.runfile import sha256_file

SECRET = "Josemi secret@example.com"


def checked_note(world: World, tmp_path, capsys, text, counts=(), documents=(), own=(), printed=()):
    """A run with one snapshot (and the share counts and the own cash given), and a note quoting it that
    passed check-note."""
    url = "https://example.com/r"
    data = tmp_path / "data"
    seed_cache(data / "cache", url, PAGE.encode(), "2026-10-22")
    run = world.copy_to(tmp_path / "notes")
    if counts or documents or own or printed:
        saved = json.loads(run.read_text(encoding="utf-8"))
        saved["judgements"]["share_counts"] = list(counts)
        saved["judgements"]["own_cash"] = list(own)
        if printed:
            saved["judgements"]["printed_measures"] = list(printed)
        saved["documents"] = [*saved["documents"], *documents]
        run.write_text(json.dumps(saved), encoding="utf-8")
    environ = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert main(["snapshot", url, "--run", str(run), "--tier", "C"], env=environ) == 0
    ident = json.loads(capsys.readouterr().out)["id"]
    note = run.with_suffix(".md")
    note.write_text("{{valor-table:summary_figures}}\n\n" + text.format(ident=ident), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env=environ) == 0
    assert main(["check-note", str(note), str(run)], env=environ) == 0
    capsys.readouterr()
    return note, run, ident


def copy(note, run, out, capsys, *extra):
    code = main(["audit-copy", str(note), str(run), "--out", str(out), *extra])
    return code, json.loads(capsys.readouterr().out)


def test_the_copy_holds_what_the_auditors_need_and_nothing_of_the_config(aapl_world, tmp_path, capsys,
                                                                         monkeypatch):
    config = tmp_path / "home" / ".config" / "valor"
    config.mkdir(parents=True)
    (config / "config.toml").write_text(f'sec_user_agent = "{SECRET}"\nalpha_vantage_key = "KEY123"\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "home" / ".config"))
    monkeypatch.setenv("VALOR_SEC_USER_AGENT", SECRET)
    note, run, ident = checked_note(aapl_world, tmp_path, capsys, "«{QUOTE}» [cita: {ident}]\n".replace(
        "{QUOTE}", QUOTE))
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 0 and made["sources"] == 2  # the 10-K of the run and the snapshot
    names = set(made["files"])
    assert {note.name, run.name, run.with_suffix("").name + ".check.json", "MANIFEST.json",
            "data/valor.sqlite", f"sources/{ident}.txt", "sources/0000320193-23-000106.txt"} <= names
    for path in out.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert SECRET.encode() not in data and b"KEY123" not in data, path
    copied = json.loads((out / run.name).read_text(encoding="utf-8"))
    assert all(str(out) in s["text_path"] for s in [*copied["documents"], *copied["snapshots"]])
    assert made["read_only_commands"].startswith(f"valor --copy {out} ")


def test_the_read_only_commands_run_on_the_copy_of_the_store(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))[0] == 0
    assert main(["gaps", "AAPL"], env={"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}) == 0
    assert json.loads(capsys.readouterr().out)["company"] == "Apple Inc."


def test_the_citations_of_the_note_still_verify_in_the_copy(aapl_world, tmp_path, capsys):
    note, run, ident = checked_note(aapl_world, tmp_path, capsys, "«" + QUOTE + "» [cita: {ident}]\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys)[0] == 0
    copied_run = out / run.name
    assert main(["check-note", str(out / note.name), str(copied_run)]) == 0
    capsys.readouterr()
    original = json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]
    assert original not in copied_run.read_text(encoding="utf-8")  # it reads its own texts


def test_a_text_that_changed_since_the_run_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    stored = json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]
    with open(stored, "a", encoding="utf-8") as handle:
        handle.write("una frase añadida después")
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out.get("error") == "audit_copy_source_changed"


def test_the_copy_goes_to_a_new_or_empty_folder_and_needs_a_checked_note(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x.txt").write_text("someone's")
    assert copy(note, run, busy, capsys)[1].get("error") == "audit_copy_not_empty"
    assert (busy / "x.txt").read_text() == "someone's"
    run.with_name(run.stem + ".check.json").unlink()
    assert copy(note, run, tmp_path / "new", capsys)[1].get("error") == "note_not_checked"


def test_the_copy_goes_outside_the_folder_of_the_analysis(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    code, out = copy(note, run, note.parent / "audit-A", capsys)
    assert code == 1 and out.get("error") == "audit_copy_inside_analysis"
    assert not (note.parent / "audit-A").exists()


def test_a_note_edited_after_its_check_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    note.write_text(note.read_text(encoding="utf-8") + "Otra frase.\n", encoding="utf-8")
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "note_changed_since_check"


def test_a_copy_that_does_not_pass_where_the_original_passed_is_refused(aapl_world, tmp_path, capsys):
    """A check result that says the note passes when it does not (stale, forged): the copy checks again."""
    import hashlib

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    note.write_text(note.read_text(encoding="utf-8") + "Un número sin fuente: 12.345.\n", encoding="utf-8")
    saved = run.with_name(run.stem + ".check.json")
    forged = json.loads(saved.read_text(encoding="utf-8"))
    forged["note_sha256"] = hashlib.sha256(note.read_bytes()).hexdigest()
    saved.write_text(json.dumps(forged), encoding="utf-8")
    found = copy(note, run, tmp_path / "copy", capsys)[1]
    assert found.get("error") == "audit_copy_check_failed"
    for words in ("does not pass today's check-note", "run `valor check-note` on it again", "(line ",
                  "mend it before the copy", "if it passes there, the copy is not what was checked"):
        assert words in found["message"], found


def test_a_stored_text_that_is_gone_is_not_copied(aapl_world, tmp_path, capsys):
    from pathlib import Path

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    Path(json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]).unlink()
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_source_missing"


def test_a_note_whose_check_failed_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    saved = run.with_name(run.stem + ".check.json")
    failed = json.loads(saved.read_text(encoding="utf-8"))
    failed["ok"] = False
    saved.write_text(json.dumps(failed), encoding="utf-8")
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out.get("error") == "note_not_checked"
    assert not (tmp_path / "copy").exists()


def test_a_run_changed_after_its_check_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["params"] = {**saved["params"], "changed": True}
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out.get("error") == "run_changed_since_check"
    assert not (tmp_path / "copy").exists()


def test_a_failed_copy_leaves_nothing_where_it_was_to_go(aapl_world, tmp_path, capsys):
    from pathlib import Path

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    stored = Path(json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"])
    good = stored.read_bytes()
    stored.write_bytes(good + b"x")
    out = tmp_path / "scratch" / "copy"
    assert copy(note, run, out, capsys)[1].get("error") == "audit_copy_source_changed"
    assert not out.exists() and list((tmp_path / "scratch").iterdir()) == []
    stored.write_bytes(good)
    missing = tmp_path / "no-such.sqlite"
    code, made = copy(note, run, out, capsys, "--store", str(missing))
    assert code == 1 and made.get("error") == "database"
    assert not out.exists() and list((tmp_path / "scratch").iterdir()) == []
    assert not missing.exists()  # the store is opened read only: a wrong path creates nothing
    assert copy(note, run, out, capsys)[0] == 0  # and the same folder can be tried again


def test_a_copy_that_does_not_pass_check_note_is_not_left_behind(aapl_world, tmp_path, capsys):
    import hashlib

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    note.write_text(note.read_text(encoding="utf-8") + "Un número sin fuente: 12.345.\n", encoding="utf-8")
    saved = run.with_name(run.stem + ".check.json")
    forged = json.loads(saved.read_text(encoding="utf-8"))
    forged["note_sha256"] = hashlib.sha256(note.read_bytes()).hexdigest()
    saved.write_text(json.dumps(forged), encoding="utf-8")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys)[1].get("error") == "audit_copy_check_failed"
    assert not out.exists()


@pytest.mark.parametrize("ident", ["../../evil", "a/b", "..", "", 7])
def test_a_source_id_that_is_not_a_plain_name_is_refused(aapl_world, tmp_path, capsys, ident):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["snapshots"][0]["id"] = ident
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    sha = hashlib.sha256(run.read_bytes()).hexdigest()
    check = run.with_name(run.stem + ".check.json")
    forged = json.loads(check.read_text(encoding="utf-8"))
    forged["run_sha256"] = sha
    check.write_text(json.dumps(forged), encoding="utf-8")
    out = tmp_path / "deep" / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 1 and made.get("error") == "audit_copy_bad_id"
    assert not out.exists() and not (tmp_path / "evil.txt").exists()
    assert not (tmp_path.parent / "evil.txt").exists()


def test_a_file_or_a_link_into_the_analysis_is_not_a_place_for_the_copy(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    a_file = scratch / "file"
    a_file.write_text("x")
    assert copy(note, run, a_file, capsys)[1].get("error") == "audit_copy_not_empty"
    link = scratch / "link"
    link.symlink_to(note.parent, target_is_directory=True)
    code, out = copy(note, run, link / "audit", capsys)
    assert code == 1 and out.get("error") == "audit_copy_inside_analysis"
    assert not (note.parent / "audit").exists()


def _count(pdf, ident=1):
    return {"id": ident, "as_of": "2026-08-31", "ordinary": 10, "treasury": 1, "outstanding": 9,
            "pdf_sha256": sha256_file(pdf), "pdf_path": str(pdf), "pdf_page": 1, "quotes": ["a b c"],
            "reason": "r", "cross_check": {}}


def _page(tmp_path):
    from pdf_support import Page, make_pdf

    (tmp_path / "private-analyst-folder").mkdir()
    return make_pdf(tmp_path / "private-analyst-folder" / "annual.pdf", [Page(
        title="Evolution of stock ownership", years=(2026, 2025),
        rows=(("Ordinary Shares issued", "141,331,634", "147,174,692"),))])


def test_the_copy_holds_the_text_of_the_cited_page_and_the_entry_points_at_it(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[_count(pdf)])
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 0 and "sources/share-count-1.txt" in made["files"]
    entry = json.loads((out / run.name).read_text(encoding="utf-8"))["judgements"]["share_counts"][0]
    assert entry["text_path"] == str(out / "sources" / "share-count-1.txt") and "pdf_path" not in entry
    assert "Ordinary Shares issued 141,331,634" in (out / "sources" / "share-count-1.txt").read_text(
        encoding="utf-8")
    assert entry["text_sha256"] == sha256_file(out / "sources" / "share-count-1.txt")


def test_the_pdf_of_a_count_listed_among_the_documents_does_not_stop_the_copy(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    count = _count(pdf)
    listed = {"id": count["pdf_sha256"], "kind": "pdf_report", "url": f"pdf:{count['pdf_sha256']}",
              "filed": None, "text_path": None, "text_sha256": None}  # as report-tables writes it
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                documents=[listed])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert "sources/share-count-1.txt" in made["files"]
    assert f"sources/{count['pdf_sha256']}.txt" not in made["files"]
    # the copy does not list it either: no entry may point at a text file the copy does not hold
    copied = json.loads((tmp_path / "copy" / run.name).read_text(encoding="utf-8"))
    assert count["pdf_sha256"] not in [d["id"] for d in copied["documents"]]


def _listed(count, **changes):
    return {"id": count["pdf_sha256"], "kind": "pdf_report", "url": f"pdf:{count['pdf_sha256']}",
            "filed": None, "text_path": None, "text_sha256": None} | changes


def test_the_pdf_of_a_count_listed_twice_is_refused_as_any_repeated_source(aapl_world, tmp_path, capsys):
    count = _count(_page(tmp_path))
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                documents=[_listed(count), _listed(count)])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_bad_id"


@pytest.mark.parametrize("changes", [{"kind": "esef_report"}, {"url": "https://example.com/x"}])
def test_an_entry_with_the_id_of_the_pdf_but_not_the_form_the_engine_writes_is_refused(
        aapl_world, tmp_path, capsys, changes):
    count = _count(_page(tmp_path))
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                documents=[_listed(count, **changes)])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_source_missing"


def test_an_entry_with_a_text_but_no_hash_is_not_skipped_but_refused_as_before(aapl_world, tmp_path, capsys):
    count = _count(_page(tmp_path))
    text = tmp_path / "stored.txt"
    text.write_text("stored text", encoding="utf-8")
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                documents=[_listed(count, text_path=str(text))])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_source_changed"


def test_the_pdf_of_a_count_the_store_holds_with_its_text_is_copied_as_any_document(
        aapl_world, tmp_path, capsys):
    count = _count(_page(tmp_path))
    text = tmp_path / "stored.txt"
    text.write_text("stored text", encoding="utf-8")
    stored = _listed(count, filed="2026-08-31", text_path=str(text), text_sha256=sha256_file(text))
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                documents=[stored])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert f"sources/{count['pdf_sha256']}.txt" in made["files"]


def test_no_path_of_the_analyst_machine_is_left_in_the_copy(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[_count(pdf)])
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys)[0] == 0
    for path in out.rglob("*"):
        if path.is_file():
            assert b"private-analyst-folder" not in path.read_bytes(), path


def test_a_share_count_whose_pdf_is_gone_is_not_copied(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[_count(pdf)])
    pdf.unlink()
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_source_missing" and "share count 1" in out["message"]
    assert not (tmp_path / "copy").exists()


def test_a_share_count_whose_pdf_changed_is_not_copied(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                counts=[{**_count(pdf), "pdf_sha256": "0" * 64}])
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_source_changed"


def _store_with_count(aapl_world, tmp_path):
    """A copy of the store of the world with a share count of its own (the world's store is shared)."""
    import shutil
    from datetime import date

    from run_support import APPLE

    from valor.model import Source
    from valor.sharecount import add_share_count, latest_year
    from valor.store import Store

    mine = tmp_path / "mine.sqlite"
    shutil.copy(aapl_world.data_dir / "valor.sqlite", mine)
    store = Store(mine)
    facts = store.facts(APPLE, source=Source.SEC_XBRL)
    year, end = latest_year(facts)
    outstanding = int(next(f.value for f in facts if f.fiscal_year == year and f.line_item == "shares_basic"))
    from pdf_support import Page, make_pdf

    (tmp_path / "private-analyst-folder").mkdir()
    pdf = make_pdf(tmp_path / "private-analyst-folder" / "annual.pdf", [Page(
        title="Evolution of stock ownership", years=(year, year - 1),
        rows=(("Ordinary Shares issued", f"{outstanding + 5_000_000:,}", "1,000"),
              ("Treasury shares held", "5,000,000", "2,000")))])
    made = add_share_count(store, company_id=APPLE, pdf=pdf, page=1, ordinary=outstanding + 5_000_000,
                           treasury=5_000_000, as_of=end,
                           quotes=[f"Ordinary Shares issued {outstanding + 5_000_000:,}",
                                   "Treasury shares held 5,000,000"],
                           reason="the registrar's count", facts=facts, today=date(2026, 10, 22))
    store.close()
    return mine, made


def test_a_copy_with_its_store_carries_no_path_of_the_analyst_machine(aapl_world, tmp_path, capsys):
    mine, made = _store_with_count(aapl_world, tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[
        made.as_entry() | {"pdf_path": made.pdf_path}])
    out = tmp_path / "copy"
    code, manifest = copy(note, run, out, capsys, "--store", str(mine))
    assert code == 0
    env = {"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}
    assert main(["gaps", "AAPL"], env=env) == 0
    gaps = json.loads(capsys.readouterr().out)
    assert gaps["share_counts"][0]["pdf_path"] == "sources/share-count-1.txt"
    # the read-only commands the manifest gives the auditors still run on the copy
    for command in ("status", "metrics", "report-tables"):
        argv = [command] if command == "status" else [command, "AAPL"]
        assert main(argv, env=env) == 0, command
        capsys.readouterr()
    secrets = [str(aapl_world.data_dir).encode(), b"private-analyst-folder"]  # still none, with M-1
    for path in out.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert not any(s in data for s in secrets), path


def test_overrides_and_readings_survive_the_copy_unchanged(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[_count(pdf)])
    saved = json.loads(run.read_text(encoding="utf-8"))
    kept = {"overrides": [{"id": 3, "effect": "applied"}], "basis_readings": [{"id": 2}],
            "restatements": saved["judgements"]["restatements"]}
    out = tmp_path / "copy"
    saved["judgements"] |= kept  # then checked again: the copy is made of a checked run
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(aapl_world.data_dir),
                                                          "VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    assert copy(note, run, out, capsys)[0] == 0
    copied = json.loads((out / run.name).read_text(encoding="utf-8"))["judgements"]
    assert {k: copied.get(k) for k in kept} == kept


@pytest.mark.parametrize("change", [{"id": True}, {"id": "../x"}, {"id": None}, {"pdf_page": True},
                                    {"pdf_page": "1"}])
def test_a_share_count_with_an_odd_id_or_page_is_a_bad_id(aapl_world, tmp_path, capsys, change):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                counts=[_count(pdf) | change])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_bad_id"
    assert not (tmp_path / "copy").exists()


def test_two_share_counts_of_one_id_are_a_bad_id(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                counts=[_count(pdf), _count(pdf)])
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_bad_id"


def test_a_pdf_downloaded_again_with_fewer_pages_is_a_changed_pdf_not_an_unreadable_one(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                counts=[_count(pdf) | {"pdf_page": 2}])
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["share_counts"][0]["pdf_sha256"] = "0" * 64
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env={"VALOR_DATA_DIR": str(aapl_world.data_dir),
                                                          "VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_source_changed"


def _tables_of(env, capsys):
    assert main(["report-tables", "AAPL"], env=env) == 0
    out = json.loads(capsys.readouterr().out)
    return out["tables"]["sources"], out["markdown"]


def test_report_tables_on_the_copy_gives_the_sources_of_the_original(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))[0] == 0
    original = _tables_of({"VALOR_DATA_DIR": str(aapl_world.data_dir), "VALOR_OFFLINE": "1"}, capsys)
    on_copy = _tables_of({"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}, capsys)
    assert on_copy == original and "texto no guardado" not in on_copy[0]


def test_the_old_paths_do_not_stay_in_the_free_pages_of_the_copied_store(tmp_path, monkeypatch):
    """With ``secure_delete`` off (as in other builds of SQLite) an UPDATE leaves the old text in the file."""
    import sqlite3

    from valor import auditcopy
    from valor.store import Company, Document, Store

    path = tmp_path / "valor.sqlite"
    store = Store(path)
    store.upsert_company(Company(company_id="c", name="C"))
    for n in range(80):
        store.upsert_document(Document(f"https://example.com/{n}", "c", "web", f"/analyst-secret/raw/{n}.bin",
                                       f"/analyst-secret/text/{n}.txt", "0" * 64, "2026-01-01"))
    store.close()
    real = sqlite3.connect

    def insecure(*a, **k):
        db = real(*a, **k)
        db.execute("PRAGMA secure_delete = OFF")
        return db
    monkeypatch.setattr(auditcopy.sqlite3, "connect", insecure)
    auditcopy._forget_paths(path, tmp_path / "copy", {})
    assert b"analyst-secret" not in path.read_bytes()


def test_a_pdf_report_with_a_stored_address_stays_citable_in_the_copy(aapl_world, tmp_path, capsys):
    """The run lists the report under its store key (``pdf:<sha>``) and shows the address apart: the copy
    must find the stored row by the key, and read its text in the copy."""
    from valor.runfile import document_entries
    from valor.store import Document, Store

    sha = "ab" * 32
    text = tmp_path / "report.txt"
    text.write_text("Annual report text", encoding="utf-8")
    data = tmp_path / "world"  # the world is shared by the session: a copy of its store takes the report
    shutil.copytree(aapl_world.data_dir, data)
    store = Store(data / "valor.sqlite")
    doc = Document(url=f"pdf:{sha}", company_id=store.company("AAPL").company_id, kind="pdf_report",
                   raw_path="r", text_path=str(text), sha256=sha, fetched_on="2026-11-21", accession=sha,
                   filed="2025-03-01", detail={"url": "https://www.afm.example/download?file=1"})
    store.upsert_document(doc)
    store.close()
    [entry] = document_entries([doc])
    assert entry["url"] == f"pdf:{sha}" and entry["address"] == "https://www.afm.example/download?file=1"
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", documents=[entry])
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(data / "valor.sqlite"))[0] == 0
    original = _tables_of({"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}, capsys)
    on_copy = _tables_of({"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}, capsys)
    row = f"| {sha} | A | informe PDF | afm.example | 2025-03-01 | 2026-11-21 | oficial |"
    assert row in original[0] and row in on_copy[0]
    assert json.loads((out / run.name).read_text(encoding="utf-8"))["documents"][-1]["text_path"] == str(
        out / "sources" / f"{sha}.txt")


def _own(pdf, ident=1):
    return {"id": ident, "fiscal_year": 2026, "amount": "548000000", "printed": "548", "scale": "millions",
            "pdf_sha256": sha256_file(pdf), "pdf_path": str(pdf), "pdf_page": 1, "quotes": ["a b c"],
            "reason": "r", "cross_check": {}}


def _own_listed(entry):  # not `_listed`: the file has one already (line 272), with another signature
    """The entry report-tables writes among the documents for the PDF a judgement cites."""
    return {"id": entry["pdf_sha256"], "kind": "pdf_report", "url": f"pdf:{entry['pdf_sha256']}",
            "filed": None, "text_path": None, "text_sha256": None}


def test_the_copy_holds_the_text_of_the_page_an_own_cash_cites_and_the_entry_points_at_it(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[_own(pdf)])
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 0 and "sources/own-cash-1.txt" in made["files"]
    entry = json.loads((out / run.name).read_text(encoding="utf-8"))["judgements"]["own_cash"][0]
    page = out / "sources" / "own-cash-1.txt"
    assert entry["text_path"] == str(page) and "pdf_path" not in entry
    assert "Ordinary Shares issued 141,331,634" in page.read_text(encoding="utf-8")
    assert entry["text_sha256"] == sha256_file(page)


def test_the_pdf_of_an_own_cash_listed_among_the_documents_does_not_stop_the_copy(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    own = _own(pdf)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[own],
                                documents=[_own_listed(own)])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert f"sources/{own['pdf_sha256']}.txt" not in made["files"]
    copied = json.loads((tmp_path / "copy" / run.name).read_text(encoding="utf-8"))
    assert own["pdf_sha256"] not in [d["id"] for d in copied["documents"]]


def test_a_share_count_and_an_own_cash_citing_one_pdf_are_two_pages_and_no_document(
        aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    count, own = _count(pdf), _own(pdf)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", counts=[count],
                                own=[own], documents=[_listed(count)])
    code, made = copy(note, run, tmp_path / "copy", capsys)
    assert code == 0, made
    assert {"sources/share-count-1.txt", "sources/own-cash-1.txt"} <= set(made["files"])
    assert f"sources/{count['pdf_sha256']}.txt" not in made["files"]


@pytest.mark.parametrize(("change", "code"), [({}, "audit_copy_source_missing"),
                                              ({"pdf_sha256": "0" * 64}, "audit_copy_source_changed")])
def test_an_own_cash_whose_pdf_is_gone_or_changed_is_not_copied(aapl_world, tmp_path, capsys, change, code):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf) | change])
    if not change:
        pdf.unlink()
    done, out = copy(note, run, tmp_path / "copy", capsys)
    assert done == 1 and out["error"] == code and "own cash 1" in out["message"]
    assert not (tmp_path / "copy").exists()


@pytest.mark.parametrize("change", [{"id": True}, {"id": "../x"}, {"id": None}, {"pdf_page": True},
                                    {"pdf_page": "1"}])
def test_an_own_cash_with_an_odd_id_or_page_is_a_bad_id(aapl_world, tmp_path, capsys, change):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf) | change])
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out["error"] == "audit_copy_bad_id"
    assert not (tmp_path / "copy").exists()


def test_two_own_cash_of_one_id_are_a_bad_id(aapl_world, tmp_path, capsys):
    pdf = _page(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                own=[_own(pdf), _own(pdf)])
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_bad_id"


def test_a_copy_with_its_store_carries_no_path_of_an_own_cash(aapl_world, tmp_path, capsys):
    import shutil
    import sqlite3
    from contextlib import closing

    from run_support import APPLE

    from valor.store import Store

    pdf = _page(tmp_path)
    mine = tmp_path / "mine.sqlite"
    shutil.copy(aapl_world.data_dir / "valor.sqlite", mine)
    store = Store(mine)
    store.conn.execute(
        """INSERT INTO own_cash (company_id, fiscal_year, amount, printed, scale, pdf_sha256, pdf_path,
               pdf_page, quotes, reason, reference, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?)""",
        (APPLE, 2023, "1", "1", "units", sha256_file(pdf), str(pdf), 1, "[]", "r", "{}", "t"))
    store.conn.commit()
    store.close()
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", own=[_own(pdf)])
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(mine))[0] == 0
    with closing(sqlite3.connect(out / "data" / "valor.sqlite")) as db:
        assert db.execute("SELECT pdf_path FROM own_cash").fetchall() == [("sources/own-cash-1.txt",)]
    for path in out.rglob("*"):
        if path.is_file():
            assert b"private-analyst-folder" not in path.read_bytes(), path


def test_forgetting_the_paths_of_a_store_without_the_own_cash_table_does_not_fail(tmp_path):
    import sqlite3
    from contextlib import closing

    from valor.auditcopy import _forget_paths

    db = tmp_path / "v6.sqlite"
    with closing(sqlite3.connect(db)) as conn:
        conn.execute("CREATE TABLE document (url TEXT, raw_path TEXT, text_path TEXT)")
        conn.execute("CREATE TABLE share_count (id INTEGER PRIMARY KEY, pdf_path TEXT)")
        conn.execute("INSERT INTO share_count (pdf_path) VALUES ('/home/x/a.pdf')")
        conn.commit()
    failed = None
    try:
        _forget_paths(db, tmp_path / "copy", {})  # a store copied before the migration to V7
    except sqlite3.OperationalError as exc:
        failed = str(exc)
    assert failed is None
    with closing(sqlite3.connect(db)) as conn:
        assert conn.execute("SELECT pdf_path FROM share_count").fetchall() == [("sources/share-count-1.txt",)]


def _printed(pdf, ident=1):
    """A record of two parts on two pages of ``pdf``, as report-tables lists it."""
    return {"id": ident, "group": "debt", "measure": "debt_due_3y", "fiscal_year": 2025, "value": "842462",
            "printed": [{"figure": "42462", "page": 1, "scale": "thousands"},
                        {"figure": "800", "page": 2, "scale": "millions"}],
            "later": None, "definition_page": None, "quotes": ["a b c"], "reason": "r",
            "pdf_sha256": sha256_file(pdf), "pdf_path": str(pdf)}


def _printed_pdf(tmp_path):
    from pdf_support import make_pdf
    from test_printed import PAGES

    (tmp_path / "private-analyst-folder").mkdir()
    return make_pdf(tmp_path / "private-analyst-folder" / "annual.pdf", PAGES)


def test_the_copy_holds_every_page_a_record_cites_and_the_entry_points_at_them(
        aapl_world, tmp_path, capsys):
    pdf = _printed_pdf(tmp_path)
    entry = _printed(pdf)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", printed=[entry],
                                documents=[_own_listed(entry)])
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 0 and "sources/printed-measure-1.txt" in made["files"], made
    copied = json.loads((out / run.name).read_text(encoding="utf-8"))
    (found,) = copied["judgements"]["printed_measures"]
    page = out / "sources" / "printed-measure-1.txt"
    assert found["text_path"] == str(page) and "pdf_path" not in found
    assert found["text_sha256"] == sha256_file(page)
    text = page.read_text(encoding="utf-8")
    assert "[PDF p. 1]" in text and "42,462" in text and "[PDF p. 2]" in text and "800" in text
    assert "[PDF p. 3]" not in text
    assert entry["pdf_sha256"] not in [d["id"] for d in copied["documents"]]
    assert "private-analyst-folder" not in (out / run.name).read_text(encoding="utf-8")


def test_the_copy_of_a_run_without_records_does_not_gain_the_key(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys)[0] == 0
    assert "printed_measures" not in json.loads((out / run.name).read_text(encoding="utf-8"))["judgements"]


@pytest.mark.parametrize("change", [{"printed": []}, {"printed": [{"page": "1"}]}, {"id": "1"}])
def test_a_record_with_an_odd_id_or_page_is_a_bad_id(aapl_world, tmp_path, capsys, change):
    pdf = _printed_pdf(tmp_path)
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n",
                                printed=[_printed(pdf) | change])
    assert copy(note, run, tmp_path / "copy", capsys)[1]["error"] == "audit_copy_bad_id"


def test_a_copy_with_its_store_carries_no_path_of_a_printed_measure(aapl_world, tmp_path, capsys):
    from valor.cli import main as run_main

    mine = tmp_path / "data-of-mine" / "valor.sqlite"
    mine.parent.mkdir()
    shutil.copy(aapl_world.data_dir / "valor.sqlite", mine)
    pdf = _printed_pdf(tmp_path)
    env = {"VALOR_DATA_DIR": str(mine.parent), "VALOR_OFFLINE": "1"}
    assert run_main(["printed-measure", "AAPL", "--measure", "total_debt", "--fiscal-year", "2023",
                     "--value", "4,967,543", "--scale", "thousands", "--pdf", str(pdf), "--page", "1",
                     "--quote", "Total financial debt of the group 4,967,543", "--reason", "r"],
                    env=env) == 0, capsys.readouterr().out
    capsys.readouterr()
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(mine))[0] == 0
    copied = {"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}
    assert run_main(["gaps", "AAPL"], env=copied) == 0
    (listed,) = json.loads(capsys.readouterr().out)["printed_measures"]
    assert listed["pdf_path"] == f"sources/printed-measure-{listed['id']}.txt"
    for path in out.rglob("*"):
        if path.is_file():
            assert b"private-analyst-folder" not in path.read_bytes(), path


def test_a_stored_text_with_pages_has_a_copy_that_numbers_them(aapl_world, tmp_path, capsys):
    """The stored text of a PDF marks its pages with form feeds, which a reader does not see: the copy
    writes each such text once more with the page written before each one, and leaves the source as it is."""
    stored = tmp_path / "report.txt"
    stored.write_bytes(b"First page of the report\fSecond page of the report\n")
    paged = {"id": "report-2025", "kind": "pdf_report", "url": "https://example.com/annual.pdf",
             "text_path": str(stored), "text_sha256": sha256_file(stored)}
    note, run, ident = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n", documents=[paged])
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys)
    assert code == 0 and "pages/report-2025.txt" in made["files"], made
    assert (out / "pages" / "report-2025.txt").read_text(encoding="utf-8") == (
        "[PDF p. 1]\nFirst page of the report\n[PDF p. 2]\nSecond page of the report\n")
    assert not (out / "pages" / f"{ident}.txt").exists()  # a web page has no pages
    assert (out / "sources" / "report-2025.txt").read_bytes() == stored.read_bytes()
    assert made["sources"] == 3
