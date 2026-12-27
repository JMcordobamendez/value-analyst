"""The banks' doors on the command line: the check of a candidate."""

from __future__ import annotations

from esef_support import LEI
from test_kind_cli import run
from test_realestate import property_company

from valor import kinds


def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    property_company(tmp_path, owned=5, inventories=0)
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out
    code, out = run(capsys, tmp_path, "metrics", LEI)
    assert (code, out["error"]) == (1, "bank_check_pending"), out
    assert "dos ejercicios de cuentas" in out["message"], out  # the check ran: one year of accounts
