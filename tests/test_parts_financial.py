"""A subsidiary that is a bank or an insurer, candidate or accepted by its check, gives no figure to its
parent: ``--from`` refuses it, and a part already stored from it leaves the sum as a gap."""

from __future__ import annotations

import json
import shlex
from dataclasses import replace

import pytest
from test_parts_acceptance import (
    CASH,
    CLOSE,
    FLOATED,
    PSG,
    parts_of_prosegur,
    run,
)
from test_parts_acceptance import world as world  # a fixture

from valor import cli, kinds
from valor.cli import main
from valor.store import Store

ANNOTATION = "en la filial «Prosegur Cash», sus cuentas no dan cifras a la matriz"
OWN = "es un banco o una aseguradora"
FROM_CASH = ("group-part", PSG, "--fiscal-year", "2025", "--name", "Prosegur Cash", "--method", "market",
             "--held", "consolidated", "--from", CASH, "--share", "81.45@3", "--issued", "1,484,913,487@3",
             "--price", "0.63@3", "--scale", "thousands", "--reason", "r",
             "--created-by-group", FLOATED, "--created-by-group-page", "1",
             "--quote", "Shares of Prosegur Cash in issue 1,484,913,487",
             "--quote", f"Prosegur Cash share price closed {CLOSE} 0.63",
             "--quote", "The group owns of its shares in per cent 81.45")


def refused(capsys, root, *argv):
    code = main(list(argv), env={"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1"})
    out = json.loads(capsys.readouterr().out)
    assert code == 1, out
    return out


def name_it(capsys, root, monkeypatch, lei, kind, accepted):
    """``lei`` is named a bank or an insurer; ``accepted``: its check misses nothing."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    run(capsys, root, "fetch", lei, "--kind", kind, "--kind-reason", "p. 1")
    if accepted:
        monkeypatch.setitem(cli.KIND_CHECKS, kind, lambda ctx, company: [])


def undo_told(message):
    """The fetch a refusal gives to undo the naming, as arguments, its reason filled in."""
    assert "If it is neither, say so with `" in message, message
    command = message.split("say so with `")[1].split("`")[0]
    program, *argv = shlex.split(command)
    assert program == "valor", command
    return argv


CASES = pytest.mark.parametrize(("kind", "accepted"), [("bank", False), ("insurer", False), ("bank", True)])


@CASES
def test_from_refuses_a_financial_subsidiary(capsys, world, monkeypatch, kind, accepted):
    root, pdf = world
    run(capsys, root, "group-part", PSG, "lender", "none", "--pdf", pdf, "--page", "1",
        "--quote", "The group does not lend to its customers")
    name_it(capsys, root, monkeypatch, CASH, kind, accepted)
    out = refused(capsys, root, *FROM_CASH, "--pdf", pdf)
    assert out["error"] == ("group_part_from_financial" if accepted else f"{kind}_check_pending"), out
    assert "Prosegur Cash" in out["message"] and "by hand" in out["message"], out
    store = Store(root / "valor.sqlite")
    assert not store.conn.execute("SELECT 1 FROM group_part").fetchall()
    store.close()
    run(capsys, root, *undo_told(out["message"]))  # what it says to do works: it is ordinary again
    run(capsys, root, *FROM_CASH, "--pdf", pdf)


@CASES
def test_from_a_financial_subsidiary_with_old_data_says_to_fetch_it_again(capsys, world, monkeypatch, kind,
                                                                        accepted):
    root, pdf = world
    name_it(capsys, root, monkeypatch, CASH, kind, accepted)
    store = Store(root / "valor.sqlite")
    company = store.company(f"lei:{CASH}")
    store.upsert_company(replace(company, detail={**company.detail, "chart_version": "0"}))
    store.close()
    out = refused(capsys, root, *FROM_CASH, "--pdf", pdf)
    assert out["error"] == "stale_data", out
    assert f"run valor fetch {CASH} again" in out["message"] and "by hand" not in out["message"], out


@CASES
def test_a_stored_part_of_a_financial_subsidiary_leaves_the_sum_as_a_gap(capsys, world, monkeypatch, kind,
                                                                      accepted):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    name_it(capsys, root, monkeypatch, CASH, kind, accepted)
    out = run(capsys, root, "report-tables", PSG, "--run", str(root / "run.json"))
    table = out["tables"]["sum_of_parts"]
    assert ANNOTATION in table, table
    # its books, and every figure that would hold one of them or of its debt, leases or profit
    for figure in ("143,2", "**365,4", "723,6", "1.078,7", "1.106,1", "10,0x", "118,5"):
        assert figure not in table, figure
    for figure in ("762,0", "**1.002,5", "172,8", "67,8", "1.385,1"):  # what was recorded from outside stays
        assert figure in table, figure
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    for name in ("parts.paid_rest", "parts.book_rest", "parts.times"):
        assert written["references"][name]["values"]["current"].get("value") is None, name
    # the debt recorded for it is read by nothing: kept apart, as a record left out of the table
    assert [e.get("company") for e in written["judgements"]["printed_measures"]] == [None]
    assert "Prosegur Cash" in [e.get("company") for e in written["removed_measures"]]


def test_a_part_at_book_of_a_financial_subsidiary_reads_nothing_and_gaps_nothing(capsys, world, monkeypatch):
    root, pdf = world
    run(capsys, root, "group-part", PSG, "lender", "none", "--pdf", pdf, "--page", "1",
        "--quote", "The group does not lend to its customers")
    run(capsys, root, "group-part", PSG, "--fiscal-year", "2025", "--pdf", pdf, "--reason", "r", "--name",
        "Prosegur Cash", "--method", "book", "--held", "consolidated", "--from", CASH, "--share", "81.45@3",
        "--scale", "thousands", "--quote", "The group owns of its shares in per cent 81.45")
    run(capsys, root, "group-part", PSG, "--fiscal-year", "2025", "--pdf", pdf, "--reason", "r", "--name",
        "Telefónica", "--method", "market", "--held", "financial", "--line", "noncurrent", "--value",
        "172,812", "--carrying", "172,812", "--page", "5", "--scale", "thousands",
        "--quote", f"Telefonica stake valued {CLOSE} 172,812")
    before = run(capsys, root, "report-tables", PSG)["tables"]["sum_of_parts"]
    name_it(capsys, root, monkeypatch, CASH, "bank", False)
    assert run(capsys, root, "report-tables", PSG)["tables"]["sum_of_parts"] == before


def test_a_company_that_is_itself_a_bank_has_no_sum_of_its_parts(capsys, world, monkeypatch):
    root, pdf = world
    parts_of_prosegur(capsys, root, pdf)
    name_it(capsys, root, monkeypatch, PSG, "bank", True)
    table = run(capsys, root, "report-tables", PSG)["tables"]["sum_of_parts"]
    assert OWN in table, table
    for figure in ("2,60", "1.078,7", "1.106,1", "10,0x", "1.385,1", "723,6"):
        assert figure not in table, figure
    out = refused(capsys, root, "group-part", PSG, "--self", "--fiscal-year", "2025", "--method", "market",
                  "--value", "1", "--pdf", pdf, "--reason", "r", "--quote", "x")
    assert out["error"] == "parts_not_for_kind", out


@pytest.mark.parametrize("kind", ["bank", "insurer"])
def test_a_candidate_records_no_part_of_its_own(capsys, world, monkeypatch, kind):
    root, pdf = world
    name_it(capsys, root, monkeypatch, PSG, kind, False)
    for argv in (("--self", "--fiscal-year", "2025", "--method", "market", "--value", "1", "--pdf", pdf,
                  "--reason", "r", "--quote", "x"),
                 ("lender", "none", "--pdf", pdf, "--page", "1", "--quote", "x")):
        out = refused(capsys, root, "group-part", PSG, *argv)
        assert out["error"] == f"{kind}_check_pending" and out["message"].startswith("Candidata a "), out


@pytest.mark.parametrize("kind", ["bank", "insurer"])
def test_gaps_offers_no_part_to_a_candidate(capsys, world, monkeypatch, kind):
    root, _ = world
    assert run(capsys, root, "gaps", PSG)["may_hold_a_part"]
    name_it(capsys, root, monkeypatch, PSG, kind, False)
    assert "may_hold_a_part" not in run(capsys, root, "gaps", PSG)
