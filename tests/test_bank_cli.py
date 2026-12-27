"""The banks' doors on the command line: the check of a candidate, the printing of a register's page and the
marks of a document."""

from __future__ import annotations

import socket
from pathlib import Path

import pytest
from esef_support import LEI
from test_bank_register import ADDRESS, NAME, PRINTED, TAX_ID, said
from test_kind_cli import run
from test_realestate import property_company

from valor import docmarks, kinds
from valor.pdf import fetch as pdf_fetch
from valor.pdf import register
from valor.runfile import sha256_file
from valor.store import Store


def test_a_candidate_bank_is_told_what_its_check_lacks(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    property_company(tmp_path, owned=5, inventories=0)
    code, out = run(capsys, tmp_path, "fetch", LEI, "--kind", "bank", "--kind-reason", "p. 12")
    assert code == 0, out
    code, out = run(capsys, tmp_path, "metrics", LEI)
    assert (code, out["error"]) == (1, "bank_check_pending"), out
    assert "dos ejercicios de cuentas" in out["message"], out  # the check ran: one year of accounts


def marks(root, digest):
    store = Store(root / "valor.sqlite")
    try:
        return docmarks.marks_of(store, digest)
    finally:
        store.close()


def test_a_pdf_is_marked_as_the_parents_or_as_replaced(capsys, tmp_path):
    pdf = tmp_path / "a.pdf"
    pdf.write_bytes(b"%PDF-1.4 invented")
    for said_of_it, mark in (("parent", docmarks.PARENT_ONLY), ("replaced", docmarks.REPLACED)):
        code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), said_of_it)
        assert code == 0 and (out["mark"], out["to_record_again"]) == (mark, []), out
    assert marks(tmp_path, sha256_file(pdf)) == (docmarks.PARENT_ONLY, docmarks.REPLACED)


def test_a_fetched_pdf_of_the_parents_accounts_is_marked(capsys, tmp_path, monkeypatch):
    got = pdf_fetch.FetchedPdf(tmp_path / "x.pdf", "ab" * 32, 1, "https://bank.example/a.pdf", 1, 1)
    monkeypatch.setattr(pdf_fetch, "fetch_pdf", lambda url, folder, offline=False: got)
    code, out = run(capsys, tmp_path, "pdf-fetch", got.url, "--accounts", "parent")
    assert code == 0, out
    assert marks(tmp_path, got.sha256) == (docmarks.PARENT_ONLY,)


@pytest.mark.parametrize("options", [("--group-quote", "x"), ("--group-page", "2")])
def test_the_group_passage_options_are_refused_on_a_removal(capsys, tmp_path, options):
    property_company(tmp_path)
    code, out = run(capsys, tmp_path, "printed-measure", LEI, "remove", "1", *options)
    assert code == 1 and out["error"] == "usage", out


# ---- register-print ----------------------------------------------------------------------------------------

WHOSE = ("--name", NAME, "--tax-id", TAX_ID, "--close", "2025-12-31")


@pytest.fixture(autouse=True)
def sockets(monkeypatch):
    """No test of this file reaches a network: an attempt is refused and also fails the test."""
    tried: list[object] = []

    def refuse(*args, **kwargs):
        tried.append(args)
        raise OSError("a test opens no socket")

    for holder, name in ((socket.socket, "connect"), (socket.socket, "connect_ex"),
                         (socket, "create_connection"), (socket, "getaddrinfo")):
        monkeypatch.setattr(holder, name, refuse)
    yield tried
    assert not tried, "a test tried to open a real socket"


def register_print(capsys, tmp_path, *options, raw=None, address=ADDRESS):
    path = tmp_path / "saved.xhtml"
    path.write_bytes(said(*PRINTED) if raw is None else raw)
    return run(capsys, tmp_path, "register-print", address, "--file", str(path), *options)


def stored_address(root, digest):
    store = Store(root / "valor.sqlite")
    try:
        return docmarks.address_of(store, digest)
    finally:
        store.close()


def test_a_saved_register_page_is_printed_and_marked_as_ours(capsys, tmp_path):
    code, out = register_print(capsys, tmp_path, *WHOSE)
    assert code == 0, out
    assert (out["pages"], out["url"], out["perimeter"]) == (1, ADDRESS, None), out
    assert out["path"].endswith(f"{out['sha256']}.pdf") and sha256_file(Path(out["path"])) == out["sha256"]
    assert marks(tmp_path, out["sha256"]) == (docmarks.REGISTER_PAGE,)
    assert stored_address(tmp_path, out["sha256"]) == ADDRESS
    assert docmarks.printed_from_register(Path(out["path"]))
    code, out = register_print(capsys, tmp_path, *WHOSE, "--accounts", "parent")
    assert code == 0 and marks(tmp_path, out["sha256"]) == (docmarks.REGISTER_PAGE, docmarks.PARENT_ONLY), out


@pytest.mark.parametrize(("options", "code"), [
    (("--name", "Otro Banco, S.A.", "--tax-id", TAX_ID, "--close", "2025-12-31"), "register_wrong_company"),
    (("--name", NAME, "--tax-id", TAX_ID, "--close", "2024-12-31"), "register_wrong_close"),
    (("--close", "2025-12-31"), "usage"),
    (("--name", NAME, "--close", "2025-12-31"), "usage"),
    (("--tax-id", TAX_ID, "--close", "2025-12-31"), "usage"),
    (("--name", NAME, "--tax-id", TAX_ID), "usage")],
    ids=["company", "close", "no-company", "no-tax-id", "no-name", "no-close"])
def test_the_page_of_another_company_or_year_is_not_stored(capsys, tmp_path, options, code):
    status, out = register_print(capsys, tmp_path, *options)
    assert status != 0 and out["error"] == code, out
    assert not list(tmp_path.rglob("*.pdf"))


def test_an_address_that_is_no_registers_is_refused(capsys, tmp_path):
    status, out = register_print(capsys, tmp_path, *WHOSE, address="https://bank.example/doc")
    assert status != 0 and out["error"] == "register_address", out


def test_without_a_file_nothing_is_downloaded_offline(capsys, tmp_path, monkeypatch):
    monkeypatch.setattr(register.fetch, "download", lambda *args, **kwargs: pytest.fail("downloaded"))
    code, out = run(capsys, tmp_path, "register-print", ADDRESS, *WHOSE)
    assert code == 1 and out["error"] == "register_offline", out


@pytest.mark.parametrize("final", [True, False])
def test_a_refusal_of_the_register_is_said_to_be_final(capsys, tmp_path, monkeypatch, final):
    def refused(*args, **kwargs):
        raise pdf_fetch.PdfFetchError("pdf_refused", "the server answered", final=final)

    monkeypatch.setattr(register, "print_page", refused)
    code, out = run(capsys, tmp_path, "register-print", ADDRESS, *WHOSE)
    assert code == 1 and out["error"] == "pdf_refused", out
    assert ("do not try another way" in out["message"]) == final
