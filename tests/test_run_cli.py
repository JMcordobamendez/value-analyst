"""``valor report-tables --run``: the file of a run, beside the note, on Apple."""

import hashlib
import json
from pathlib import Path

import pytest
from run_support import report_tables

from valor.cli import main
from valor.runfile import build_run


def test_the_run_file_holds_the_tables_exactly_as_printed(aapl_world):
    run, answer = aapl_world.run, aapl_world.answer
    assert run["format"] == "valor-run/1"
    assert run["tables"] == answer["tables"] and run["order"] == answer["order"]
    assert answer["run"] == str(aapl_world.run_path)
    assert (run["company"], run["ticker"], run["company_id"]) == (
        "Apple Inc.", "AAPL", "sec:0000320193")
    assert run["as_of"] == "2026-10-22"
    assert run["params"] == {"years": 10, "peers": [], "fcf_window": None, "lynch": None,
                             "min_revenue_eur": "2000"}
    assert run["engine"].startswith("valor 0.1.0; chart ")
    assert run["snapshots"] == []


def test_the_engine_figures_of_apple_are_quotable_with_their_year(aapl_world):
    refs = aapl_world.run["references"]
    # the frozen 10-K of fiscal 2023: 383.285 M of net sales, 96.995 M of net income, 6.13 of EPS
    revenue = refs["line.revenue"]["values"]["2023"]
    assert (revenue["value"], revenue["text"]) == ("383285000000", "383.285,0 M USD ✓")
    assert refs["line.net_profit_attrib"]["values"]["2023"]["text"] == "96.995,0 M USD ✓"
    assert refs["line.eps_diluted"]["values"]["2023"]["text"] == "6,13 USD ✓"
    assert refs["market.price"]["values"]["current"]["text"] == "250,00 USD Q"


def test_the_text_of_a_quotable_figure_is_the_cell_of_the_table_plus_its_unit(aapl_world):
    table = aapl_world.run["tables"]["accounts_is"]
    assert "383.285,0 ✓" in table  # the table writes the same number, without the unit
    assert aapl_world.run["references"]["line.revenue"]["values"]["2023"]["text"] == "383.285,0 M USD ✓"


def test_the_stored_documents_are_listed_with_the_hash_of_their_text(aapl_world):
    docs = aapl_world.run["documents"]
    assert docs and all(d["id"] and d["kind"] == "sec_filing" for d in docs)
    for doc in docs:
        assert doc["text_sha256"] == hashlib.sha256(Path(doc["text_path"]).read_bytes()).hexdigest()


def test_two_runs_over_the_same_data_write_the_same_bytes(aapl_world, tmp_path):
    again = tmp_path / "again.json"
    report_tables(aapl_world.data_dir, "--run", str(again))
    assert again.read_bytes() == aapl_world.run_path.read_bytes()


def test_the_snapshots_already_in_a_run_file_survive_a_new_run(aapl_world, tmp_path):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["snapshots"] = [{"id": "web-0123456789ab", "url": "https://example.test/a", "tier": "B"}]
    path.write_text(json.dumps(run), encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["snapshots"] == run["snapshots"]


def test_a_run_file_of_another_company_is_not_overwritten(aapl_world, tmp_path, capsys):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["company_id"] = "sec:0000021344"
    path.write_text(json.dumps(run), encoding="utf-8")
    before = path.read_bytes()
    code = main(["report-tables", "AAPL", "--years", "10", "--run", str(path)],
                env={"VALOR_DATA_DIR": str(aapl_world.data_dir), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 1 and out["error"] == "run_of_another_company"
    assert path.read_bytes() == before


@pytest.mark.parametrize("old", ['{"format": "valor-run/0", "x": 1}', "[1, 2]", '{"a": 1}'])
def test_a_json_file_that_is_not_a_run_of_this_engine_is_replaced(aapl_world, tmp_path, old):
    path = tmp_path / "x.json"
    path.write_text(old, encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    assert json.loads(path.read_text(encoding="utf-8"))["format"] == "valor-run/1"


def test_the_run_names_the_tables_a_note_cannot_go_without(aapl_world):
    assert aapl_world.run["required"] == ["summary_figures"]  # Apple has no overrides: none is required
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                      order=["summary_figures", "overrides", "accounts_is"],
                      tables={"summary_figures": "a", "overrides": "b", "accounts_is": "c"},
                      references={}, documents=[], snapshots=[], engine="test")
    assert built["required"] == ["summary_figures", "overrides"]


def test_without_run_nothing_is_written_and_the_answer_has_no_run_key(aapl_world, tmp_path):
    answer = report_tables(aapl_world.data_dir)
    assert "run" not in answer and answer["tables"] == aapl_world.answer["tables"]


def test_write_text_leaves_the_file_as_it_was_if_it_cannot_replace_it(tmp_path, monkeypatch):
    import os

    from valor import runfile

    target = tmp_path / "n.md"
    target.write_text("old", encoding="utf-8")

    def fail(*_):
        raise OSError("disk gone")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError):
        runfile.write_text(target, "new")
    assert target.read_text(encoding="utf-8") == "old"


# ---- round 1 -------------------------------------------------------------------------------

ENV = lambda world: {"VALOR_DATA_DIR": str(world.data_dir), "VALOR_OFFLINE": "1"}  # noqa: E731


def run_main(world, path, capsys, *extra):
    code = main(["report-tables", "AAPL", "--years", "10", *extra, "--run", str(path)],
                env=ENV(world))
    return code, json.loads(capsys.readouterr().out)


def test_the_run_file_must_be_a_json_file(aapl_world, tmp_path, capsys):
    note = tmp_path / "Apple.md"  # the note sits beside its run: a mistaken path must not eat it
    code, out = run_main(aapl_world, note, capsys)
    assert code != 0 and out["error"] == "usage"
    assert ".json" in out["message"] and not note.exists()
    assert out["message"].startswith("--run must be a .json file")  # the CLI speaks English (R1)


@pytest.mark.parametrize("content", ["# Mi nota\n\nHoras de trabajo, no es JSON.\n", "", "{broken"])
def test_a_file_that_is_not_json_is_never_replaced(aapl_world, tmp_path, capsys, content):
    path = tmp_path / "nota.json"
    path.write_text(content, encoding="utf-8")
    code, out = run_main(aapl_world, path, capsys)
    assert code != 0 and out["error"] == "run_file"
    assert "is not a valor run file" in out["message"]  # the CLI speaks English (R1)
    assert path.read_text(encoding="utf-8") == content


def test_a_failed_write_leaves_neither_the_old_file_changed_nor_a_temp_file(tmp_path, monkeypatch):
    import os

    from valor import runfile

    target = tmp_path / "n.json"
    target.write_text("old", encoding="utf-8")

    def fail(*_):
        raise OSError("disk gone")

    monkeypatch.setattr(os, "replace", fail)
    with pytest.raises(OSError):
        runfile.write_text(target, "new")
    assert target.read_text(encoding="utf-8") == "old"
    assert sorted(p.name for p in tmp_path.iterdir()) == ["n.json"]


def test_writing_over_a_folder_leaves_no_temp_file_behind(tmp_path):
    from valor import runfile

    (tmp_path / "adir").mkdir()
    with pytest.raises(OSError):
        runfile.write_text(tmp_path / "adir", "x")
    assert [p.name for p in tmp_path.iterdir()] == ["adir"]


def test_two_writes_to_one_path_do_not_share_a_temp_name(tmp_path, monkeypatch):
    import os

    from valor import runfile

    seen = []
    real = os.replace
    monkeypatch.setattr(os, "replace", lambda a, b: (seen.append(str(a)), real(a, b))[1])
    runfile.write_text(tmp_path / "n.json", "1")
    runfile.write_text(tmp_path / "n.json", "2")
    assert len(set(seen)) == 2 and not any(p.name == "n.json.tmp" for p in tmp_path.iterdir())


def test_a_new_file_gets_the_usual_mode_not_the_private_mode_of_a_temp_file(tmp_path):
    import os

    from valor import runfile

    mask = os.umask(0)
    os.umask(mask)
    runfile.write_text(tmp_path / "n.json", "1")
    assert (tmp_path / "n.json").stat().st_mode & 0o777 == 0o666 & ~mask


def test_an_existing_file_keeps_its_own_mode_when_it_is_rewritten(tmp_path):
    from valor import runfile

    target = tmp_path / "n.json"
    target.write_text("old", encoding="utf-8")
    target.chmod(0o640)  # not the private 0600 of a fresh temp file, nor the default 0644
    runfile.write_text(target, "new")
    assert target.read_text(encoding="utf-8") == "new"
    assert target.stat().st_mode & 0o777 == 0o640


def write_run(tmp_path, **changes):
    run = {"format": "valor-run/1", "references": {}, "tables": {}, "order": [], **changes}
    path = tmp_path / "r.json"
    path.write_text(json.dumps(run), encoding="utf-8")
    return path


def test_a_json_with_another_format_is_not_a_run(tmp_path):
    from valor.runfile import RunFileError, load_run

    for run in ({"format": "valor-run/0", "references": {}, "tables": {}, "order": []}, [1], 3):
        path = tmp_path / "r.json"
        path.write_text(json.dumps(run), encoding="utf-8")
        with pytest.raises(RunFileError, match="not a run file"):
            load_run(path)


def test_a_run_without_the_parts_a_note_reads_says_which(tmp_path):
    from valor.runfile import RunFileError, load_run

    path = tmp_path / "r.json"
    path.write_text('{"format": "valor-run/1", "tables": {}}', encoding="utf-8")
    with pytest.raises(RunFileError, match="references, order"):
        load_run(path)


def test_a_run_that_is_complete_loads(tmp_path):
    from valor.runfile import load_run

    assert load_run(write_run(tmp_path))["format"] == "valor-run/1"


@pytest.mark.parametrize("bad", ["abc", {"a": 1}, [1, 2], [{"id": "x"}, "y"]])
def test_snapshots_must_be_a_list_of_entries(tmp_path, bad):
    from valor.runfile import RunFileError, load_run, snapshots_of

    path = write_run(tmp_path, snapshots=bad)
    with pytest.raises(RunFileError, match="snapshots"):
        load_run(path)
    with pytest.raises(RunFileError, match="snapshots"):
        snapshots_of(path)


def test_a_new_run_refuses_a_run_whose_snapshots_are_broken(aapl_world, tmp_path, capsys):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["snapshots"] = "abc"
    path.write_text(json.dumps(run), encoding="utf-8")
    before = path.read_bytes()
    code, out = run_main(aapl_world, path, capsys)
    assert code != 0 and out["error"] == "run_file" and "snapshots" in out["message"]
    assert path.read_bytes() == before


def test_the_snapshots_of_a_file_that_is_not_a_run_are_none(tmp_path):
    from valor.runfile import snapshots_of

    assert snapshots_of(tmp_path / "nothing.json") == []
    path = tmp_path / "x.json"
    path.write_text('{"snapshots": [{"id": "a"}]}', encoding="utf-8")
    assert snapshots_of(path) == []
    assert snapshots_of(write_run(tmp_path, snapshots=[{"id": "a"}])) == [{"id": "a"}]
    assert snapshots_of(write_run(tmp_path)) == []


def test_a_run_without_company_id_is_not_taken_for_this_company(aapl_world, tmp_path, capsys):
    path = aapl_world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    del run["company_id"]
    path.write_text(json.dumps(run), encoding="utf-8")
    before = path.read_bytes()
    code, out = run_main(aapl_world, path, capsys)
    assert code != 0 and out["error"] == "run_of_another_company"
    assert path.read_bytes() == before


def test_a_document_without_accession_is_named_after_its_url(tmp_path):
    import hashlib

    from valor.runfile import document_entries, document_id
    from valor.store import Document

    text = tmp_path / "t.txt"
    text.write_text("hola", encoding="utf-8")
    url = "https://example.test/a.pdf"
    doc = Document(url=url, company_id="x", kind="pdf", raw_path=str(tmp_path / "r"),
                   text_path=str(text), sha256="0" * 64, fetched_on="2026-10-22")
    expected = "doc-" + hashlib.sha256(url.encode()).hexdigest()[:12]
    assert document_id(doc) == expected
    assert document_entries([doc])[0]["id"] == expected
    with_accession = Document(url=url, company_id="x", kind="sec_filing", raw_path="r",
                              text_path=str(text), sha256="0" * 64, fetched_on="d",
                              accession="0000320193-23-000106")
    assert document_id(with_accession) == "0000320193-23-000106"


def test_a_document_whose_text_is_gone_has_no_hash_and_the_list_is_sorted(tmp_path):
    from valor.runfile import document_entries
    from valor.store import Document

    def doc(acc, text):
        return Document(url=f"https://e.test/{acc}", company_id="x", kind="sec_filing",
                        raw_path="r", text_path=str(text), sha256="0" * 64, fetched_on="d",
                        accession=acc)

    here = tmp_path / "t.txt"
    here.write_text("x", encoding="utf-8")
    entries = document_entries([doc("b", tmp_path / "gone.txt"), doc("a", here)])
    assert [e["id"] for e in entries] == ["a", "b"]
    assert entries[0]["text_sha256"] is not None and entries[1]["text_sha256"] is None


def test_the_check_file_sits_beside_the_run(tmp_path):
    from valor.runfile import check_path

    assert check_path(tmp_path / "Apple.json") == tmp_path / "Apple.check.json"


def test_the_choices_of_the_run_are_in_its_params(aapl_world, tmp_path):
    path = tmp_path / "p.json"
    report_tables(aapl_world.data_dir, "--fcf-window", "7", "--lynch", "stalwart",
                  "--min-revenue-eur", "5000000", "--run", str(path))
    params = json.loads(path.read_text(encoding="utf-8"))["params"]
    assert params == {"years": 10, "peers": [], "fcf_window": 7, "lynch": "stalwart",
                      "min_revenue_eur": "5000000"}


def test_the_run_file_carries_no_user_agent_address_or_token(aapl_world, tmp_path, monkeypatch, capsys):
    import re

    from run_support import NOW

    import valor.quote as market
    from valor.redact import _EMAIL

    agent = "Persona Prueba persona.prueba@ejemplo.test"
    monkeypatch.setattr(market, "now", lambda: NOW)
    path = tmp_path / "ua.json"
    env = {**ENV(aapl_world), "VALOR_SEC_USER_AGENT": agent, "VALOR_API_TOKEN": "tok-secreto-123"}
    code = main(["report-tables", "AAPL", "--years", "10", "--run", str(path)], env=env)
    capsys.readouterr()
    assert code == 0
    text = path.read_text(encoding="utf-8")
    for secret in (agent, "persona.prueba", "ejemplo.test", "tok-secreto-123", "User-Agent"):
        assert secret not in text
    assert not _EMAIL.search(text) and not re.search(r"Bearer|apikey", text, re.I)


def _damaged_run_of_another_company(world, tmp_path, drop):
    path = world.copy_to(tmp_path)
    run = json.loads(path.read_text(encoding="utf-8"))
    run["company_id"] = "sec:0000021344"
    run["snapshots"] = [{"id": "web-0123456789ab", "url": "https://example.test/a", "tier": "B"}]
    for key in drop:
        del run[key]
    path.write_text(json.dumps(run), encoding="utf-8")
    return path


@pytest.mark.parametrize("drop", [("order",), ("tables",), ("references",), ("order", "tables")])
def test_a_damaged_run_of_another_company_is_still_protected(aapl_world, tmp_path, capsys, drop):
    path = _damaged_run_of_another_company(aapl_world, tmp_path, drop)
    before = path.read_bytes()
    code, out = run_main(aapl_world, path, capsys)
    assert code == 1 and out["error"] == "run_of_another_company"
    assert path.read_bytes() == before


def test_a_damaged_run_of_this_company_keeps_its_snapshots(aapl_world, tmp_path):
    path = _damaged_run_of_another_company(aapl_world, tmp_path, ("order",))
    run = json.loads(path.read_text(encoding="utf-8"))
    run["company_id"] = aapl_world.run["company_id"]
    path.write_text(json.dumps(run), encoding="utf-8")
    report_tables(aapl_world.data_dir, "--run", str(path))
    again = json.loads(path.read_text(encoding="utf-8"))
    assert again["snapshots"] == run["snapshots"] and "order" in again


@pytest.mark.parametrize("key", ["references", "tables", "order"])
def test_a_run_key_that_is_null_or_of_the_wrong_type_is_a_run_file_error(tmp_path, key):
    from valor.cli import error_code
    from valor.runfile import RunFileError, load_run

    for bad in (None, 3, "x"):
        path = write_run(tmp_path, **{key: bad})
        with pytest.raises(RunFileError, match=key) as err:
            load_run(path)
        assert error_code(err.value) == "run_file"


def test_a_new_run_over_an_old_one_keeps_its_window_its_category_and_its_peers(aapl_world, tmp_path):
    """Final review I-5: step 9 runs `report-tables <TICKER> --run R` again after an override is removed;
    the window of the cyclical, its category and the peers of step 5 are kept, and the answer says so."""
    path = tmp_path / "r.json"
    report_tables(aapl_world.data_dir, "--fcf-window", "7", "--lynch", "cyclical", "--peers", "MSFT",
                  "--run", str(path))
    first = json.loads(path.read_text(encoding="utf-8"))
    answer = report_tables(aapl_world.data_dir, "--run", str(path))
    again = json.loads(path.read_text(encoding="utf-8"))
    assert again["params"] == first["params"]
    assert (again["params"]["fcf_window"], again["params"]["lynch"], again["params"]["peers"]) == (
        7, "cyclical", ["MSFT"])
    assert answer["kept_from_run"] == {"peers": ["MSFT"], "fcf_window": 7, "lynch": "cyclical"}
    assert again["order"] == first["order"] and "compare" in {n.split("_")[0] for n in again["order"]}


def test_a_value_given_again_replaces_the_one_of_the_run_and_only_that_one(aapl_world, tmp_path):
    path = tmp_path / "r.json"
    report_tables(aapl_world.data_dir, "--fcf-window", "7", "--lynch", "cyclical", "--run", str(path))
    answer = report_tables(aapl_world.data_dir, "--fcf-window", "8", "--peers", "--run", str(path))
    params = json.loads(path.read_text(encoding="utf-8"))["params"]
    assert (params["fcf_window"], params["lynch"], params["peers"]) == (8, "cyclical", [])
    assert answer["kept_from_run"] == {"lynch": "cyclical"}
    fresh = report_tables(aapl_world.data_dir, "--run", str(tmp_path / "new.json"))
    assert "kept_from_run" not in fresh  # a new run file keeps nothing


def test_a_damaged_choice_in_the_run_is_an_error_not_a_default(aapl_world, tmp_path, capsys):
    from run_support import NOW

    import valor.quote as market

    path = tmp_path / "r.json"
    report_tables(aapl_world.data_dir, "--run", str(path))
    saved = json.loads(path.read_text(encoding="utf-8"))
    saved["params"]["fcf_window"] = "siete"
    path.write_text(json.dumps(saved), encoding="utf-8")
    with pytest.MonkeyPatch.context() as patch:
        patch.setattr(market, "now", lambda: NOW)
        capsys.readouterr()
        code = main(["report-tables", "AAPL", "--run", str(path)],
                    env={"VALOR_DATA_DIR": str(aapl_world.data_dir), "VALOR_OFFLINE": "1"})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "run_file"


def test_a_document_entry_carries_its_fetch_date_and_a_pdf_report_its_real_url(tmp_path):
    from valor.runfile import document_entries
    from valor.store import Document

    text = tmp_path / "t.txt"
    text.write_text("x", encoding="utf-8")

    def doc(kind, url, detail):
        return Document(url=url, company_id="x", kind=kind, raw_path="r", text_path=str(text),
                        sha256="0" * 64, fetched_on="2026-11-21", accession=f"a-{kind}-{len(url)}",
                        detail=detail)

    real = "https://www.afm.example/download?file=1"
    entries = {e["kind"]: e for e in document_entries([
        doc("pdf_report", "pdf:" + "ab" * 32, {"url": real}),
        doc("sec_filing", "https://www.sec.gov/a", {"url": "https://other.example/x"})])}
    assert entries["pdf_report"]["url"] == "pdf:" + "ab" * 32  # the store key stays the key
    assert entries["pdf_report"]["address"] == real and entries["pdf_report"]["fetched_on"] == "2026-11-21"
    assert "address" not in entries["sec_filing"]  # only a PDF report carries one
    for bad in (None, "", "http://[abc/x.pdf", "javascript:alert(1)", "/relative.pdf",
                "ftp://h.example/x.pdf", 7):
        [none] = document_entries([doc("pdf_report", "pdf:" + "cd" * 32, {"url": bad})])
        assert "address" not in none and none["url"] == "pdf:" + "cd" * 32  # never invented, never raw


def test_the_address_of_a_pdf_report_in_the_run_hides_its_secrets(tmp_path):
    from valor.runfile import document_entries
    from valor.store import Document

    text = tmp_path / "t.txt"
    text.write_text("x", encoding="utf-8")
    doc = Document(url="pdf:" + "ab" * 32, company_id="x", kind="pdf_report", raw_path="r",
                   text_path=str(text), sha256="0" * 64, fetched_on="d", accession="a",
                   detail={"url": "https://www.afm.example/dl?file=1&token=SECRET123"})
    [entry] = document_entries([doc])
    assert entry["address"] == "https://www.afm.example/dl?file=1&token=<redacted>"
    assert "SECRET123" not in json.dumps(entry)
