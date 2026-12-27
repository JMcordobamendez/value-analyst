"""``valor fetch --kind insurer`` and its neighbours (spec of insurers, A), on an invented filing."""

from __future__ import annotations

import pytest
from esef_support import LEI, fact, statements, year
from test_kind_cli import run
from test_realestate import register

from valor import insurer as filed
from valor import kinds
from valor.calc import Grid
from valor.store import Store

M = 10**6


def insurance(fy=2025, *, liabilities=400):
    start, end = year(fy)
    return [fact(filed.REVENUE, 300 * M, end, start=start), fact(filed.EXPENSES, 270 * M, end, start=start),
            fact(filed.RESULT, 30 * M, end, start=start), fact(filed.REINSURANCE, -5 * M, end, start=start),
            fact(filed.LIABILITIES, liabilities * M, end)]


def filing(tmp_path, *extra):
    register(tmp_path, statements(2025, revenue=300, assets=1000, extra=[*insurance(), *extra]))
    return tmp_path


@pytest.fixture
def open_kinds(monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())


def detail(root):
    store = Store(root / "valor.sqlite")
    try:
        found = store.company(f"lei:{LEI}")
        return None if found is None else found.detail
    finally:
        store.close()


def fetch(capsys, root, kind=None):
    named = [] if kind is None else ["--kind", kind, "--kind-reason", "p. 12"]
    return run(capsys, root, "fetch", LEI, *named)


def test_an_insurer_nobody_named_is_still_out_of_scope(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path))
    assert (code, out["error"]) == (3, "out_of_scope"), out
    assert detail(tmp_path) is None


def test_a_named_insurer_is_kept_as_a_candidate_with_its_insurance_figures(capsys, tmp_path, open_kinds):
    code, out = fetch(capsys, filing(tmp_path), "insurer")
    assert code == 0, out
    found = detail(tmp_path)
    assert found["kind"]["candidate"] == {"kind": "insurer"}
    assert found["sector"]["financial"] is True
    assert found["insurance"]["2025"] == {
        filed.REVENUE: "300000000", filed.EXPENSES: "270000000", filed.RESULT: "30000000",
        filed.REINSURANCE: "-5000000", filed.LIABILITIES: "400000000"}
    code, out = fetch(capsys, tmp_path)  # fetched again without saying it: it is still the candidate
    assert code == 0, out


def test_a_bank_is_not_taken_as_an_insurer(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    root = filing(tmp_path, fact("ifrs-full:DepositsFromCustomers", 100 * M, end))
    code, out = fetch(capsys, root, "insurer")
    assert (code, out["error"], out["reason"]) == (1, "kind_refused", "insurer_with_bank"), out
    assert detail(root) is None


def test_an_ordinary_company_gets_no_insurance_key(capsys, tmp_path):
    register(tmp_path, statements(2025, revenue=100, assets=1000))
    code, out = fetch(capsys, tmp_path)
    assert code == 0, out
    assert "insurance" not in detail(tmp_path)
    assert "kind" not in detail(tmp_path)


def test_a_total_of_liabilities_that_does_not_add_up_is_read_by_the_identity(capsys, tmp_path, open_kinds):
    _, end = year(2025)
    facts = [f for f in statements(2025, revenue=300, assets=1000, extra=insurance())
             if f["dimensions"]["concept"] != "ifrs-full:Liabilities"]
    payables = fact("ifrs-full:Liabilities", 44 * M, end)  # tagged under the name of the total
    register(tmp_path, [*facts, payables])
    code, out = fetch(capsys, tmp_path, "insurer")
    assert code == 0, out
    store = Store(tmp_path / "valor.sqlite")
    try:
        total = [f.value for f in store.facts(f"lei:{LEI}")
                 if (f.line_item, f.fiscal_year) == ("total_liabilities", 2025)]
    finally:
        store.close()
    assert total == [500 * M], total


def test_a_grid_is_given_the_insurance_figures_by_the_number_of_the_year():
    assert Grid([]).insurance == {}
    figures = {filed.REVENUE: "300000000", filed.LIABILITIES: None}
    assert Grid([], insurance={"2025": figures}).insurance == {2025: figures}
