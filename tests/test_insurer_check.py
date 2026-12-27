"""The test a candidate insurer passes before any figure is computed (spec of insurers, A)."""

from __future__ import annotations

import pytest
from esef_support import LEI
from insurer_support import grid, record, records
from metric_support import C
from test_insurer_fetch import fetch, filing
from test_kind_cli import run

from valor import insurer as filed
from valor import kinds, reasons
from valor.metrics import insurer

PAA = "los pasivos de 2025 medidos por el método de asignación de la prima"


def answer(paa=None, **given):
    extra = [] if paa is None else [record("paa_liabilities", 2025, paa)]
    return insurer.acceptance(grid(entries=records(extra=extra), **given))


def test_what_is_missing_is_named_and_a_company_with_everything_passes():
    assert answer() == ([PAA], None)
    assert answer(800) == ([], None)
    missing, refusal = answer(800, lines={"total_liabilities": [600, 700, 800, C(None)]})
    assert (missing, refusal) == (["el total del pasivo de 2025"], None)
    missing, _ = answer(changed={filed.LIABILITIES: {2025: None}})  # in conflict: absent
    assert missing == ["los pasivos por contratos de seguro de 2025", PAA]


@pytest.mark.parametrize("given, phrase", [
    ({"paa": 800, "changed": {filed.LIABILITIES: {2025: 950}}},
     "unos pasivos por contratos de seguro de 2025 que no superen el total del pasivo"),
    ({"paa": 850}, "unos pasivos por asignación de la prima de 2025 que no superen los pasivos por "
                   "contratos de seguro")])
def test_a_part_larger_than_its_whole_is_not_read(given, phrase):
    missing, refusal = answer(**given)
    assert phrase in missing and refusal is None


def test_under_90_per_cent_of_the_premium_allocation_approach_is_not_analysed():
    missing, (code, message, extra) = answer(500)  # 500 of 800
    assert (missing, code) == ([], "kind_not_ready") and message.startswith("62%") and extra == {}
    assert answer(720) == ([], None)  # 90 per cent exactly


def test_insurance_under_half_of_the_liabilities_is_a_mixed_company_whatever_else_is_missing():
    _, (code, message, extra) = answer(changed={filed.LIABILITIES: {2025: 440}})  # of 900
    assert (code, extra) == ("kind_refused", {"reason": "insurer_mixed"})
    assert message.startswith("insurance liabilities are 49%")


def test_the_command_names_what_is_missing(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    root = filing(tmp_path)
    assert fetch(capsys, root, "insurer")[0] == 0
    code, out = run(capsys, root, "metrics", LEI)
    assert (code, out["error"]) == (1, "insurer_check_pending"), out
    way_out = reasons.KIND_UNDO.format(one="una aseguradora")
    assert out["message"].endswith(f"lo que falta: {PAA}.{way_out}"), out["message"]
