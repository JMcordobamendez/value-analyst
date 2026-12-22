"""``valor fetch --kind``: the answer to a candidate kind through the command line. The engine judges the
options (so a wrong one comes out with its own code), before anything is asked of the network."""

from __future__ import annotations

import json

import pytest
from esef_support import LEI, fact
from test_realestate import DEVELOPER_TOO, END, property_company

from valor.cli import main
from valor.store import Store


def run(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    return code, json.loads(capsys.readouterr().out)


def stored_kind(root):
    store = Store(root / "valor.sqlite")
    try:
        return store.company(f"lei:{LEI}").detail.get("kind")
    finally:
        store.close()


def test_a_candidate_is_answered_on_the_command_line_and_auto_goes_back(capsys, tmp_path):
    property_company(tmp_path)  # its register goes into <tmp_path>/cache
    code, out = run(capsys, tmp_path, "fetch", LEI)
    assert code == 0 and out["kind"]["candidate"] == DEVELOPER_TOO, out

    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "developer", "--also", "property_owner",
                    "--kind-reason", "it builds")
    assert code == 0, out
    kind = stored_kind(tmp_path)
    assert (kind["kind"], kind["also"], kind["candidate"]) == ("developer", "property_owner", None)
    assert kind["set_by_hand"]["reason"] == "it builds" and out["kind"] == kind

    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "property_owner", "--also", "none",
                    "--kind-reason", "it only lets")
    assert code == 0 and (out["kind"]["kind"], out["kind"]["also"]) == ("property_owner", None), out

    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "auto")
    assert code == 0 and out["kind"]["set_by_hand"] is None, out
    assert out["kind"]["candidate"] == DEVELOPER_TOO


def test_an_answer_that_changes_the_kind_is_not_announced_as_a_change(capsys, tmp_path):
    property_company(tmp_path, owned=5)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "property_owner", "--also", "none",
                    "--kind-reason", "r")
    assert code == 0 and out["kind"]["kind"] == "property_owner", out
    assert not [n for n in out["notes"] if "ha cambiado" in n], out["notes"]


@pytest.mark.parametrize(("options", "error"), [
    (("--kind", "developer", "--kind-reason", "r"), "kind_not_ready"),
    (("--kind", "bank", "--kind-reason", "r"), "kind_refused"),
    (("--kind", "property_owner", "--also", "insurer", "--kind-reason", "r"), "kind_refused"),
    (("--kind", "property_owner"), "usage"),
    (("--also", "developer"), "usage"),
    (("--kind-reason", "r"), "usage"),
    (("--kind-reason", ""), "usage")])
@pytest.mark.parametrize("company", [LEI, "ES0105025003", "AAPL"])
def test_a_bad_answer_is_said_with_its_code_and_nothing_is_asked(capsys, tmp_path, company, options, error):
    # an empty cache, offline, and no SEC contact: any request would answer with another code
    code, out = run(capsys, tmp_path, "fetch", company, *options)
    assert code == 1 and out["error"] == error, out


@pytest.mark.parametrize("options", [("--kind", "property_owner", "--kind-reason", "r"), ("--kind", "auto")])
def test_the_kind_goes_with_an_esef_company_only(capsys, tmp_path, options):
    code, out = run(capsys, tmp_path, "fetch", "AAPL", *options)
    assert code == 1 and out["error"] == "usage" and "--kind" in out["message"], out
    assert "ESEF" in out["message"]


def test_an_esef_company_fetched_by_its_ticker_takes_the_kind_too(capsys, tmp_path):
    property_company(tmp_path)
    assert run(capsys, tmp_path, "fetch", LEI, "--ticker", "EJM")[0] == 0
    code, out = run(capsys, tmp_path, "fetch", "EJM", "--kind", "general", "--kind-reason", "r")
    assert code == 0 and stored_kind(tmp_path)["kind"] == "general", out


@pytest.mark.parametrize("options", [(), ("--kind", "property_owner", "--kind-reason", "r")])
def test_a_bank_stays_out_of_scope_with_and_without_the_kind(capsys, tmp_path, options):
    property_company(tmp_path, extra=[fact("ifrs-full:DepositsFromCustomers", 5 * 10**6, END)])
    code, out = run(capsys, tmp_path, "fetch", LEI, *options)
    assert code == 3 and out["error"] == "out_of_scope", out
