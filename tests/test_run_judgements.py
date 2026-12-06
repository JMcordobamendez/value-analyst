"""The run file says what the note must answer for besides its figures: the overrides in force, the
figures a later filing restated and (Task 3) the readings of an accounting-basis change."""

import json
import shutil

import pytest
from golden_support import golden_cache
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.runfile import (
    JUDGEMENT_KINDS,
    RunFileError,
    build_run,
    judgements_of,
    load_run,
    restated_figures,
)


def test_a_run_of_apple_lists_its_restated_figures_with_both_reports(aapl_world):
    judgements = judgements_of(aapl_world.run)
    assert list(judgements) == ["overrides", "restatements", "basis_readings", "share_counts", "own_cash"]
    assert list(JUDGEMENT_KINDS) == ["overrides", "restatements", "basis_readings", "share_counts",
                                     "own_cash"]
    assert judgements["overrides"] == []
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
    assert built["judgements"] == {"overrides": [{"id": 1}], "restatements": [], "basis_readings": [],
                                    "share_counts": [], "own_cash": []}


def test_restated_figures_come_out_by_line_then_year_whatever_the_order_they_are_stored_in():
    def cell(note):
        return {"value": "1", "flags": ["restated"], "detail": {"original_document": note,
                                                                 "restated_in": "b"}}

    accounts = {"lines": [
        {"line_item": "revenue", "values": {"2021": cell("c"), "2019": cell("a"), "2020": cell("b")}},
        {"line_item": "cfo", "values": {"2010": cell("x"), "9": cell("y")}}]}
    assert [(r["line_item"], r["fiscal_year"]) for r in restated_figures(accounts)] == [
        ("revenue", 2019), ("revenue", 2020), ("revenue", 2021), ("cfo", 9), ("cfo", 2010)]


def test_a_removed_override_whose_figures_still_carry_it_is_a_judgement_and_so_are_the_peers(tmp_path):
    root = tmp_path / "world"
    build_world(root)  # Apple fetched; the cache holds Apple
    concept = "us-gaap:RevenueFromContractWithCustomerExcludingAssessedTax"
    run_cli(root, "override", "AAPL", concept, "revenue", "--from", "2019-09-28", "--to", "2023-09-30",
            "--reason", "Same concept, pinned")
    run_cli(root, "fetch", "AAPL", "--years", "12")  # the figures are read with the override
    shutil.rmtree(root / "cache")
    shutil.copytree(golden_cache("KO"), root / "cache")
    run_cli(root, "fetch", "KO", "--years", "12")
    run_cli(root, "override", "KO", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-12-31",
            "--to", "2023-12-31", "--reason", "A typo in the peer, on purpose")

    path = root / "notes" / "peers.json"
    report_tables(root, "--peers", "KO", "--run", str(path))
    run = load_run(path)
    listed = judgements_of(run)["overrides"]
    assert [(o["id"], o["company"], o["effect"]) for o in listed] == [
        (1, "Apple Inc.", "applied"), (2, "COCA COLA CO", "no_effect")]
    assert listed[0]["figures"] > 0 and {o["line_item"] for o in listed} == {"revenue"}
    table = run["tables"]["overrides"]  # the sheet of the note lists every one, with its company
    assert "| Empresa |" in table and "| COCA COLA CO |" in table and "| Apple Inc. |" in table

    run_cli(root, "override", "remove", "1")  # taken back, nothing fetched again: Apple still carries it
    report_tables(root, "--peers", "KO", "--run", str(path))
    again = judgements_of(load_run(path))["overrides"]
    assert [(o["id"], o["effect"]) for o in again] == [(1, "removed"), (2, "no_effect")]
    assert again[0]["figures"] > 0

    report_tables(root, "--peers", "--run", str(path))  # the peer dropped: the report carries only Apple's
    assert [o["id"] for o in judgements_of(load_run(path))["overrides"]] == [1]
    assert "Empresa" not in load_run(path)["tables"]["overrides"]


def test_a_damaged_judgements_entry_is_a_run_file_error_when_the_run_is_loaded(tmp_path):
    path = tmp_path / "run.json"
    for damaged in ({"overrides": "1"}, [], {"restatements": [1]}):
        run = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                        order=[], tables={}, references={}, documents=[], snapshots=[], engine="e")
        run["judgements"] = damaged
        path.write_text(json.dumps(run), encoding="utf-8")
        with pytest.raises(RunFileError, match="judgements"):
            load_run(path)


def test_report_tables_lists_the_share_count_in_force(tmp_path):
    from datetime import date

    from pdf_support import Page, make_pdf
    from run_support import APPLE

    from valor.model import Source
    from valor.sharecount import add_share_count, latest_year, remove_share_count
    from valor.store import Store

    root = tmp_path / "world"
    build_world(root)
    store = Store(root / "valor.sqlite")
    facts = store.facts(APPLE, source=Source.SEC_XBRL)
    year, end = latest_year(facts)
    average = next(f.value for f in facts if f.fiscal_year == year and f.line_item == "shares_basic")
    outstanding = int(average)
    page = Page(title="Evolution of stock ownership", years=(year, year - 1),
                rows=(("Ordinary Shares issued", f"{outstanding + 5_000_000:,}", "1,000"),
                      ("Treasury shares held", "5,000,000", "2,000")))
    pdf = make_pdf(tmp_path / "annual.pdf", [page])
    made = add_share_count(store, company_id=APPLE, pdf=pdf, page=1, ordinary=outstanding + 5_000_000,
                           treasury=5_000_000, as_of=end,
                           quotes=[f"Ordinary Shares issued {outstanding + 5_000_000:,}",
                                   "Treasury shares held 5,000,000"],
                           reason="the registrar's count", facts=facts, today=date(2026, 10, 22))
    path = root / "notes" / "with.json"
    report_tables(root, "--run", str(path))
    listed = judgements_of(json.loads(path.read_text(encoding="utf-8")))["share_counts"]
    assert listed == [made.as_entry()]  # what the auditor reads: the page, the quotations, the numbers
    remove_share_count(store, made.id)
    store.close()
    report_tables(root, "--run", str(path))  # a removed count is no judgement of the run any more
    assert judgements_of(json.loads(path.read_text(encoding="utf-8")))["share_counts"] == []


def test_a_run_written_before_plan_8_lists_no_own_cash_and_a_damaged_entry_is_an_error():
    assert judgements_of({"judgements": {"overrides": [], "share_counts": []}})["own_cash"] == []
    with pytest.raises(RunFileError, match="judgements.own_cash"):
        judgements_of({"judgements": {"own_cash": "1"}})
