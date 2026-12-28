"""A candidate bank or insurer: it is read and recorded on, and no figure is computed until its check
(``cli.KIND_CHECKS``) misses nothing."""

from __future__ import annotations

import json
from dataclasses import replace

import pytest
from esef_support import LEI
from test_kind_cli import run
from test_realestate import property_company

from valor import cli, kinds
from valor.store import Store

UNDO = {"bank": "Si no es un banco, vuelve a descargarla indicando qué clase de empresa es.",
        "insurer": "Si no es una aseguradora, vuelve a descargarla indicando qué clase de empresa es."}
FIGURES = [("metrics", LEI), ("latest", LEI), ("graham", LEI), ("compare", LEI, "AAPL"),
           ("report-tables", LEI)]


@pytest.fixture(params=["bank", "insurer"])
def candidate(request, capsys, tmp_path, monkeypatch):
    """(data directory, kind) of a company a person has just named."""
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    for written in list(cli.KIND_CHECKS):  # the door alone, as for a kind whose check is not written
        monkeypatch.delitem(cli.KIND_CHECKS, written)
    property_company(tmp_path, owned=5, inventories=0)
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", request.param, "--kind-reason", "p. 12")
    assert code == 0, out
    return tmp_path, request.param


@pytest.mark.parametrize("command", FIGURES, ids=lambda command: command[0])
def test_no_figure_is_computed_for_a_candidate(capsys, candidate, command, monkeypatch):
    root, kind = candidate
    monkeypatch.delitem(cli.KIND_CHECKS, kind, raising=False)  # a kind with no check of its own yet
    code, out = run(capsys, root, *command)
    assert (code, out["error"]) == (1, f"{kind}_check_pending"), out
    found = kinds.spec(kind)
    assert out["message"] == (
        f"Candidata a {found.name_es}: esta versión todavía no analiza {found.plural_es}, así que no se "
        f"calcula ninguna cifra. {UNDO[kind]}")


@pytest.mark.parametrize("command", ["accounts", "gaps"])
def test_a_candidate_is_still_read(capsys, candidate, command):
    code, out = run(capsys, candidate[0], command, LEI)
    assert code == 0, out


def test_what_is_missing_is_named_and_nothing_missing_accepts_the_company(capsys, candidate, monkeypatch):
    root, kind = candidate
    seen = []

    def check(missing):
        def asked(ctx, company):
            seen.append(company.company_id)
            return missing

        return asked

    monkeypatch.setitem(cli.KIND_CHECKS, kind, check(["el margen de 2025", "los préstamos de 2024"]))
    code, out = run(capsys, root, "metrics", LEI)
    assert out["error"] == f"{kind}_check_pending", out
    assert out["message"] == (
        f"Candidata a {kinds.spec(kind).name_es}: no se calcula ninguna cifra hasta responder lo que falta: "
        f"el margen de 2025; los préstamos de 2024. {UNDO[kind]}")
    monkeypatch.setitem(cli.KIND_CHECKS, kind, check([]))
    code, out = run(capsys, root, "metrics", LEI)
    assert code == 0, out
    assert seen == [f"lei:{LEI}"] * 2
    code, out = run(capsys, root, "report-tables", LEI, "--run", str(root / "run.json"))
    assert code == 0, out
    written = json.loads((root / "run.json").read_text(encoding="utf-8"))
    assert (written["kind"]["kind"], written["kind"]["candidate"]) == (kind, None)


def add_candidate_peer(root, kind):
    """A second stored company, with the figures of the first left out, named a bank or an insurer."""
    store = Store(root / "valor.sqlite")
    own = store.company(f"lei:{LEI}")
    waiting = {"kind": "general", "also": None, "candidate": {"kind": kind}, "evidence": {},
               "set_by_hand": {"reason": "r", "at": "2026-12-27"}}
    store.upsert_company(replace(own, company_id="lei:PEER", lei="PEER", name="Otra", ticker="PEER",
                                 isin=None, detail={**own.detail, "kind": waiting}))
    store.close()


def test_a_candidate_peer_is_not_covered(capsys, tmp_path):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    add_candidate_peer(tmp_path, "bank")
    code, out = run(capsys, tmp_path, "compare", LEI, "PEER")
    assert code == 0, out
    [left_out] = out["not_covered"]
    assert left_out["company"] == "PEER" and left_out["reason"].startswith("bank_check_pending: "), left_out


@pytest.mark.parametrize(("kind", "said"), [("bank", "banco"), ("insurer", "aseguradora")])
def test_a_candidate_peer_is_said_in_words(capsys, tmp_path, kind, said):
    property_company(tmp_path, owned=5, inventories=0)
    assert run(capsys, tmp_path, "fetch", LEI)[0] == 0
    add_candidate_peer(tmp_path, kind)
    code, out = run(capsys, tmp_path, "report-tables", LEI, "--peers", "PEER")
    assert code == 0, out
    lines = [x for name, table in out["tables"].items() if name.startswith("compare")
             for x in table.splitlines() if "No cubierta" in x]
    assert lines, sorted(out["tables"])
    [line] = set(lines)
    assert f"PEER (es candidata a {said}: todavía no se calculan sus cifras)" in line, line
    assert "`" not in line
