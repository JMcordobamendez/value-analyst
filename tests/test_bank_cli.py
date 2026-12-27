"""The banks' doors on the command line: the check of a candidate and the marks of a document."""

from __future__ import annotations

import pytest
from esef_support import LEI
from test_kind_cli import run
from test_realestate import property_company

from valor import docmarks, kinds
from valor.pdf import fetch as pdf_fetch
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
