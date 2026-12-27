"""The banks' doors on the command line: the check of a candidate, the printing of a register's page and the
marks of a document."""

from __future__ import annotations

import contextlib
import os
import socket
from dataclasses import replace
from datetime import date
from decimal import Decimal
from pathlib import Path

import httpx
import pymupdf
import pytest
from esef_support import LEI
from pdf_support import Page, make_pdf
from test_bank_register import ADDRESS, NAME, PRINTED, TAX_ID, said, xhtml
from test_kind_cli import run
from test_realestate import property_company

from valor import docmarks, kinds, pagequote, printed
from valor.model import Fact, Source, Status
from valor.pdf import fetch as pdf_fetch
from valor.pdf import register
from valor.runfile import sha256_file
from valor.store import Company, Store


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


GROUP = "These figures are those of the consolidated group"


def a_pdf(folder):
    drawn = "The accounts of the year were drawn up by the board and audited by them"
    return make_pdf(folder / "a.pdf", [Page(title="Accounts", years=None, note="Invented.",
                                             rows=(("Gross income of the year", "2,237,092", None),
                                                   (GROUP, None, None), (drawn, None, None)))])


def test_a_pdf_is_marked_as_the_parents_or_as_replaced(capsys, tmp_path):
    pdf = a_pdf(tmp_path)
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


# ---- register-print ----------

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


# ---- the reviews of tasks 6 and 7 ----------

def record_of(root, pdf, company="lei:959800TEST0000000000", **more):
    store = Store(root / "valor.sqlite")
    try:
        store.upsert_company(Company(company_id=company, name="Banco", ticker="BCO", currency="EUR"))
        facts = [Fact(company, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL,
                      value=Decimal(1)) for y in (2024, 2025)]
        return printed.add_printed_measure(
            store, company_id=company, measure="gross_income", fiscal_year=2025, pdf=pdf,
            quotes=["Gross income of the year 2,237,092"], reason="the accounts", facts=facts,
            today=date(2026, 12, 27), reporting_currency="EUR", value="2237092", scale="thousands",
            page=1, kind="general", **more).id
    finally:
        store.close()


@pytest.mark.parametrize("mark", ["parent", "replaced"])
def test_a_mark_answers_the_records_to_make_again(capsys, tmp_path, mark):
    pdf = a_pdf(tmp_path)
    made = record_of(tmp_path, pdf)
    code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), mark)
    assert code == 0 and [r["id"] for r in out["to_record_again"]] == [made], out


@pytest.mark.parametrize(("mark", "again"), [("parent", 0), ("replaced", 1)])
def test_a_record_with_its_passage_is_made_again_only_if_replaced(capsys, tmp_path, mark, again):
    pdf = a_pdf(tmp_path)
    record_of(tmp_path, pdf, group_quote=GROUP, group_page=1)
    code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), mark)
    assert code == 0 and len(out["to_record_again"]) == again, out


@pytest.mark.parametrize(("mark", "held"), [("parent", "parent_only"), ("replaced", "replaced")])
def test_a_mark_is_removed_and_only_once(capsys, tmp_path, mark, held):
    pdf = a_pdf(tmp_path)
    run(capsys, tmp_path, "pdf-mark", str(pdf), mark)
    code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), mark, "--remove")
    assert code == 0 and out["mark"] == held and out["removed_at"], out
    assert marks(tmp_path, sha256_file(pdf)) == ()
    code, out = run(capsys, tmp_path, "pdf-mark", str(pdf), mark, "--remove")
    assert (code, out["error"]) == (1, "document_mark_not_found"), out


@pytest.mark.parametrize("raw", [b"a text", b"%PDF-1.4 invented", b""])
def test_a_file_that_is_no_pdf_is_not_marked(capsys, tmp_path, raw):
    path = tmp_path / "a.pdf"
    path.write_bytes(raw)
    code, out = run(capsys, tmp_path, "pdf-mark", str(path), "parent")
    assert (code, out["error"]) == (1, "pdf_not_a_pdf"), out


def test_a_document_of_the_parents_accounts_is_not_imported(capsys, tmp_path):
    import test_pdf_cli as imports

    path = imports.report(tmp_path, 2024)
    code, out = imports.run(capsys, tmp_path, "pdf-mark", str(path.with_suffix(".pdf")), "parent")
    assert code == 0, out
    code, out = imports.run(capsys, tmp_path, "pdf-import", imports.ISIN, str(path), "--no-esef")
    assert (code, out["error"]) == (1, "pdf_of_parent_accounts"), out


def test_the_same_page_prints_the_same_bytes_at_another_time(capsys, tmp_path, monkeypatch):
    import time

    code, one = register_print(capsys, tmp_path, *WHOSE)
    assert code == 0, one
    real = time.time
    monkeypatch.setattr(time, "time", lambda: real() + 100_000)
    code, two = register_print(capsys, tmp_path, *WHOSE)
    assert code == 0 and two["sha256"] == one["sha256"], (one, two)
    assert "SOURCE_DATE_EPOCH" not in os.environ


def test_a_new_copy_of_a_parents_page_is_the_parents_too(capsys, tmp_path):
    code, one = register_print(capsys, tmp_path, *WHOSE, "--accounts", "parent")
    assert code == 0, one
    other = said(*PRINTED).replace(b"</body>", b"<!-- saved again --></body>")
    changed = said(*PRINTED, ("Note added later", "1"))
    for raw in (other, changed):
        code, two = register_print(capsys, tmp_path, *WHOSE, raw=raw)
        assert code == 0 and docmarks.PARENT_ONLY in marks(tmp_path, two["sha256"]), two
    assert two["sha256"] != one["sha256"]
    code, three = register_print(capsys, tmp_path, *WHOSE, raw=changed, address=ADDRESS + "&v=2")
    assert code == 0 and three["sha256"] == two["sha256"]  # the same bytes keep the mark
    code, _ = run(capsys, tmp_path, "pdf-mark", two["path"], "parent", "--remove")
    code, four = register_print(capsys, tmp_path, *WHOSE, raw=changed)
    assert docmarks.PARENT_ONLY not in marks(tmp_path, four["sha256"]), four
    assert docmarks.PARENT_ONLY not in marks(tmp_path, one["sha256"])  # of the page: gone from every copy


def test_a_page_of_the_parents_accounts_is_asked_to_be_said_so(capsys, tmp_path, monkeypatch):
    real = register.print_page
    monkeypatch.setattr(register, "print_page", lambda *a, **k: replace(real(*a, **k), perimeter="solo"))
    code, out = register_print(capsys, tmp_path, *WHOSE)
    assert (code, out["error"]) == (1, "register_solo"), out
    assert "repeat it with --accounts parent" in out["message"], out
    assert not list(tmp_path.rglob("docs/**/*.pdf")) and not list(tmp_path.rglob("pdf/*.pdf"))
    code, out = register_print(capsys, tmp_path, *WHOSE, "--accounts", "parent")
    assert code == 0, out


def test_a_marking_that_fails_leaves_no_pdf(capsys, tmp_path, monkeypatch):
    def fail(*args, **kwargs):
        raise RuntimeError("the store is locked")

    monkeypatch.setattr(docmarks, "add_mark", fail)
    with contextlib.suppress(RuntimeError):
        register_print(capsys, tmp_path, *WHOSE)
    assert not list(tmp_path.rglob("*.pdf"))


@pytest.mark.parametrize(("answer", "todo"), [
    (lambda: httpx.ConnectError("no route"), "save the page and give it with --file"),
    (lambda: httpx.Response(500), "save the page and give it with --file"),
    (lambda: httpx.Response(302, headers={"location": "https://elsewhere.example/x"}),
     "save the page and give it with --file")], ids=["no-connection", "500", "redirect"])
def test_a_download_that_fails_says_what_to_do(capsys, tmp_path, monkeypatch, answer, todo):
    def handle(request):
        got = answer()
        if isinstance(got, Exception):
            raise got
        return got

    real = register.print_page
    monkeypatch.setattr(register, "print_page",
                        lambda *a, **k: real(*a, **(k | {"offline": False,
                                                        "transport": httpx.MockTransport(handle)})))
    code, out = run(capsys, tmp_path, "register-print", ADDRESS, *WHOSE)
    assert code == 1 and todo in out["message"], out


@pytest.mark.parametrize("options", [("--name", NAME, "--tax-id", "A-99999999", "--close", "2025-12-31"),
                                     ("--name", NAME, "--tax-id", TAX_ID, "--close", "2024-12-31")],
                         ids=["wrong-company", "wrong-close"])
def test_a_page_of_another_company_or_close_says_what_to_look_at(capsys, tmp_path, options):
    code, out = register_print(capsys, tmp_path, *options)
    assert code == 1 and "look at the address and at --close" in out["message"], out


# ---- --blocks and --find ----------------------------------------------------------------------------------

def three_blocks():
    pages = [(f"{NAME} NIF {TAX_ID}", "Balance a 31 de diciembre de 2025"),
             ("Total activo 131.018.892", "Préstamos a la clientela 80.675.874"),
             ("Total pasivo 120.000.000",)]
    return xhtml(*(f'<div class="pageView" style="width:595pt;height:842pt">'
                   f'{"".join(f"<div>{line}</div>" for line in lines)}</div>' for lines in pages))


def test_only_the_blocks_asked_are_printed_and_page_stays_block(capsys, tmp_path):
    code, out = register_print(capsys, tmp_path, *WHOSE, "--blocks", "1,3", raw=three_blocks())
    assert code == 0 and out["pages"] == 3, out
    with pymupdf.open(out["path"]) as doc:
        texts = [page.get_text().strip() for page in doc]
    assert texts[1] == "bloque 2: no impreso" and "Total pasivo" in texts[2], texts
    assert marks(tmp_path, out["sha256"]) == (docmarks.REGISTER_PAGE,)


def test_a_figure_quoted_from_a_block_not_printed_says_to_print_it(capsys, tmp_path):
    code, out = register_print(capsys, tmp_path, *WHOSE, "--blocks", "1", raw=three_blocks())
    assert code == 0, out
    with pytest.raises(pagequote.PageQuoteError) as caught:
        pagequote.check_on_page(Path(out["path"]), 2, ["Total activo 131.018.892"], "a figure")
    assert caught.value.code == "page_no_text_layer"
    assert "print block 2 (register-print --blocks)" in str(caught.value), caught.value


@pytest.mark.parametrize(("spec", "error"), [("4", "page_out_of_range"), ("0", "page_out_of_range"),
                                             ("2-1", "usage"), ("x", "usage"), ("", "usage")])
def test_blocks_that_are_not_blocks_are_refused(capsys, tmp_path, spec, error):
    code, out = register_print(capsys, tmp_path, *WHOSE, "--blocks", spec, raw=three_blocks())
    assert code == 1 and out["error"] in (error, "register_no_blocks"), out
    assert not list(tmp_path.rglob("documents/**/*.pdf"))


def test_the_blocks_that_hold_the_words_are_listed_with_no_pdf(capsys, tmp_path):
    code, out = register_print(capsys, tmp_path, "--find", "total activo", raw=three_blocks())
    assert code == 0, out
    assert out["blocks"] == 3 and [f["block"] for f in out["found"]] == [2], out
    assert "131.018.892" in out["found"][0]["line"] and out["not_read"] == [], out
    assert not list(tmp_path.rglob("documents/**/*.pdf"))
    code, out = register_print(capsys, tmp_path, "--find", "total", "--find", "pasivo", raw=three_blocks())
    assert [f["block"] for f in out["found"]] == [3], out


@pytest.mark.parametrize("options", [("--find", "total", "--blocks", "1", *WHOSE), ("--find", " "), ()],
                         ids=["find-and-blocks", "no-words", "nothing-to-print"])
def test_what_cannot_be_asked_together_is_refused(capsys, tmp_path, options):
    code, out = register_print(capsys, tmp_path, *options, raw=three_blocks())
    assert code == 1 and out["error"] in ("usage", "register_no_words"), out


def test_printing_without_the_close_is_refused(capsys, tmp_path):
    code, out = register_print(capsys, tmp_path, "--name", NAME, "--tax-id", TAX_ID)
    assert (code, out["error"]) == (1, "usage") and "--close" in out["message"], out
