"""The run file says what the note must answer for besides its figures: the overrides in force, the
figures a later filing restated and (Task 3) the readings of an accounting-basis change."""

import json

import pytest
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.runfile import JUDGEMENT_KINDS, RunFileError, build_run, judgements_of, restated_figures


def test_a_run_of_apple_lists_its_restated_figures_with_both_reports(aapl_world):
    judgements = judgements_of(aapl_world.run)
    assert list(judgements) == list(JUDGEMENT_KINDS) and judgements["overrides"] == []
    restated = judgements["restatements"]
    assert {"cfo", "other_investing"} <= {r["line_item"] for r in restated}  # FY2017, by later 10-Ks
    assert all(r["restated_in"] and r["original_document"] for r in restated)
    assert {"line_item": "cfo", "fiscal_year": 2017} in [
        {k: r[k] for k in ("line_item", "fiscal_year")} for r in restated]
    assert all(isinstance(r["fiscal_year"], int) for r in restated)


def test_an_override_in_force_is_a_judgement_of_the_run_with_its_line(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "A typo, on purpose")
    path = root / "notes" / "with.json"
    report_tables(root, "--run", str(path))
    listed = judgements_of(json.loads(path.read_text(encoding="utf-8")))["overrides"]
    assert len(listed) == 1
    override = listed[0]
    assert override["id"] == 1 and override["line_item"] == "revenue"
    assert override["key"] == "us-gaap:NoSuchConcept" and override["effect"] == "no_effect"


def test_restated_figures_are_read_from_the_flags_of_the_accounts():
    accounts = {"lines": [{"line_item": "revenue", "values": {
        "2020": {"value": "1", "flags": ["restated"], "detail": {"original_document": "a",
                                                                  "restated_in": "b"}},
        "2021": {"value": "2", "flags": []},
        "2019": {"value": None, "flags": ["restated"]}}}]}
    assert restated_figures(accounts) == [
        {"line_item": "revenue", "fiscal_year": 2020, "original_document": "a", "restated_in": "b"}]


def test_a_run_written_before_has_no_judgements_and_a_damaged_list_is_an_error():
    assert judgements_of({}) == {kind: [] for kind in JUDGEMENT_KINDS}
    with pytest.raises(RunFileError, match="judgements.overrides"):
        judgements_of({"judgements": {"overrides": "1"}})
    with pytest.raises(RunFileError, match="judgements.restatements"):
        judgements_of({"judgements": {"restatements": [{"line_item": "cfo"}, "2019"]}})
    with pytest.raises(RunFileError, match="must be an object"):
        judgements_of({"judgements": []})


def test_build_run_always_writes_every_kind():
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                      order=[], tables={}, references={}, documents=[], snapshots=[], engine="e",
                      judgements={"overrides": [{"id": 1}]})
    assert built["judgements"] == {"overrides": [{"id": 1}], "restatements": [], "basis_readings": []}
