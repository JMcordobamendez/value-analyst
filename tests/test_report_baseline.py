"""The report of every frozen company is the one pinned in tests/golden/report_baseline.json.

A failure names the tables that moved. When the move is wanted, look at it first (``--dump`` before and after,
and a diff), then ``tools/report_baseline.py --write`` and say in the commit which tables moved and why."""

import json
import os

import pytest
from golden_support import load_tool

baseline = load_tool("report_baseline")


@pytest.mark.parametrize("name", sorted(baseline.COMPANIES))
def test_the_report_of_a_frozen_company_has_not_moved(name):
    folder = baseline.COMPANIES[name].cache
    if not (baseline.GOLDEN / folder / "cache").is_dir():
        gate = "VALOR_REQUIRE_ESEF_GOLDEN" if "/" in folder else "VALOR_REQUIRE_GOLDEN"
        message = f"no frozen fixture for {name}"
        pytest.fail(message) if os.environ.get(gate) == "1" else pytest.skip(message)
    stored = json.loads(baseline.BASELINE.read_text(encoding="utf-8"))[name]
    assert baseline.moved(stored, baseline.digests(baseline.outputs(name))) == []


def test_every_frozen_company_the_engine_accepts_is_pinned_and_no_other():
    assert list(json.loads(baseline.BASELINE.read_text(encoding="utf-8"))) == list(baseline.COMPANIES)


def test_a_changed_a_new_a_gone_and_a_reordered_part_are_each_told():
    stored = {"metrics/a": "1", "metrics/b": "2"}
    assert baseline.moved(stored, {"metrics/a": "1", "metrics/b": "3"}) == ["changed metrics/b"]
    assert baseline.moved(stored, {**stored, "metrics/c": "4"}) == ["new metrics/c"]
    assert baseline.moved(stored, {"metrics/a": "1"}) == ["gone metrics/b"]
    assert baseline.moved(stored, {"metrics/b": "2", "metrics/a": "1"}) == ["the order of the parts"]
    assert baseline.moved(stored, dict(stored)) == []


def test_the_version_stamps_and_the_path_of_the_store_stay_out_at_any_depth():
    answer = {"engine": "valor 1", "a": [{"mapping_version": "9", "path": "/tmp/x/docs/1"}], "years": 10}
    assert baseline.plain(answer, "/tmp/x") == {"a": [{"path": "<store>/docs/1"}], "years": 10}


def test_a_company_with_no_frozen_cache_is_an_error_and_not_a_pass(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(baseline, "GOLDEN", tmp_path)
    assert baseline.main(["AAPL"]) == 2
    assert "no frozen cache for AAPL" in capsys.readouterr().err
