"""The fetch lets a company the bank tags name go on only when a person has named it a bank."""

from __future__ import annotations

import pytest
from esef_support import LEI, fact
from test_kind_cli import run
from test_realestate import END, property_company

from valor import cli, kinds
from valor.esef.scope import let_through, refusal
from valor.store import Store

DEPOSITS = fact("ifrs-full:DepositsFromCustomers", 500 * 10**6, END)


@pytest.mark.parametrize(("found", "asked", "stored", "through"), [
    ("bank", "bank", None, True), ("bank", None, "bank", True), ("bank", "bank", "general", True),
    ("bank", "general", "bank", False), ("bank", None, "general", False), ("bank", None, None, False),
    ("insurer", "insurer", None, True), ("insurer", "bank", None, False)])
def test_only_the_kind_the_tags_detect_lets_a_financial_company_through(found, asked, stored, through):
    assert let_through(found, asked, stored) is through


def test_the_refusal_asks_for_the_kind_only_once_banks_are_open(monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset({"insurer"}))
    assert "--kind bank" in refusal("X", "bank", "evidence")
    assert refusal("X", "insurer", "evidence").endswith("out of scope in phase 1")
    monkeypatch.setattr(kinds, "NOT_READY", frozenset({"bank", "insurer"}))
    assert refusal("X", "bank", "evidence") == (
        "X is a financial company (bank: evidence): banks and insurers are out of scope in phase 1")


def stored(tmp_path):
    store = Store(tmp_path / "valor.sqlite")
    try:
        return store.company(f"lei:{LEI}")
    finally:
        store.close()


def test_a_named_bank_keeps_its_tags_and_its_name_for_the_next_fetch(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setattr(cli, "KIND_CHECKS", {})
    property_company(tmp_path, owned=5, inventories=0, extra=[DEPOSITS])
    assert run(capsys, tmp_path, "fetch", LEI)[1].get("error") == "out_of_scope"
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out
    assert stored(tmp_path).detail["bank"]["2025"]["DepositsFromCustomers"] == "500000000"
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0  # the stored answer carries over
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "general", "--kind-reason", "r")
    assert (code, out["error"]) == (3, "out_of_scope"), out


def test_a_general_company_has_no_bank_figures(capsys, tmp_path):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    assert "bank" not in stored(tmp_path).detail and "bank_reports" not in stored(tmp_path).detail
