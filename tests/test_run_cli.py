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


def test_a_file_that_is_not_a_run_is_replaced(aapl_world, tmp_path):
    path = tmp_path / "x.json"
    path.write_text("not json", encoding="utf-8")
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
