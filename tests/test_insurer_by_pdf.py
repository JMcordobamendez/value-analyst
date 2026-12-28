"""An insurer is never analysed from a PDF (spec of insurers, A): the labels of its statements stop it."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import asdict, replace

import pytest
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, Page, acme_statements
from test_pdf_cli import (  # noqa: F401 - labels and esef_env are fixtures
    COMPANY,
    ESEF_ISIN,
    ISIN,
    LEI,
    esef_env,
    imported,
    labels,
    report,
    run,
    store_of,
)

from valor import kinds
from valor.model import Source
from valor.pdf import importer
from valor.pdf.importer import INSURER_LABELS
from valor.realestate import Kind

YEAR = 2024
LABEL = "Insurance contract liabilities"
WHY = "an industrial group with a captive insurer"


def pages(*, on: int, label: str, year: int = YEAR):
    """Acme's report with one more row, ``label``, on the PDF page ``on`` (1 is the cover, 5 is the page
    after the last statement)."""
    out = [Page("Acme Holdings annual report", (), years=None,
                note=label if on == 1 else "Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in acme_statements(year)[statement])
        if pdf_page == on:
            rows = (*rows, (label, 100, 90))
        out.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(year, year - 1)))
    for page in range(5, on + 1):
        rows = ((label, 100, 90),) if page == on else (("Other", 100, 90),)
        out.append(Page("Continued", rows, years=(year, year - 1)))
    return out


def stored_pdfs(tmp_path) -> list[str]:
    return sorted(p.name for p in (tmp_path / "data").rglob("*") if "pdf" in p.parent.name and p.is_file())


def refused(capsys, tmp_path, candidates, *more, ref=ISIN, **env):
    kept = stored_pdfs(tmp_path)
    code, out = run(capsys, tmp_path, "pdf-import", ref, str(candidates), *more, **env)
    assert (code, out.get("error")) == (1, "financial_company_not_by_pdf"), out
    assert stored_pdfs(tmp_path) == kept  # not even a copy of the PDF
    return out["message"]


@pytest.mark.parametrize("label", [
    *INSURER_LABELS,
    "Insurance contracts issued that are liabilities", "Insurance liabilities",
    "Pasivos de contratos de seguro", "Passifs des contrats d'assurance",
    "Passifs des contrats d\u2019assurance",
    # refused before the labels were made whole words, and since let in
    "Reinsurance liabilities", "Insurance and reinsurance contract liabilities",
    "Pasivos por contratos de seguros",
    # other names of the same line
    "Provisiones técnicas", "Technical provisions", "Liabilities for insurance contracts",
    "Passifs relatifs aux contrats d\u2019assurance", "Passività per contratti assicurativi"])
def test_a_statement_with_the_label_of_an_insurer_is_refused(capsys, tmp_path, label):
    message = refused(capsys, tmp_path, report(tmp_path, YEAR, pages=pages(on=3, label=label)))
    assert "ESEF" in message and "--kind general --kind-reason" in message
    store = store_of(tmp_path)
    try:
        assert store.company(ISIN) is None and store.companies() == []  # nothing was written
    finally:
        store.close()


@pytest.mark.parametrize("label", ["Passività per contratti assicurativi",
                                   "Résultat des activités d'assurance"])
def test_accents_written_apart_from_their_letters_hide_no_label(capsys, tmp_path, monkeypatch, label):
    """Some PDFs give «a» and then the accent. The font of the test PDFs cannot draw that, so the text layer
    read from one is taken apart here."""
    read = importer._text_layer

    def apart(pdf):
        text, count = read(pdf)
        return unicodedata.normalize("NFD", text), count

    monkeypatch.setattr(importer, "_text_layer", apart)
    refused(capsys, tmp_path, report(tmp_path, YEAR, pages=pages(on=3, label=label)))


def test_the_new_labels_are_in_the_list():
    assert {"insurance contracts issued that are liabilities", "insurance liabilities",
            "pasivos de contratos de seguro", "passifs des contrats d'assurance"} <= set(INSURER_LABELS)


def test_a_balance_over_two_pages_is_read_up_to_the_next_statement(capsys, tmp_path):
    """The balance goes on to the PDF page 4; the cash flow statement starts on page 5."""
    two = pages(on=1, label="Annual report and accounts.")
    two.insert(3, Page("Balance sheet, continued", ((LABEL, 100, 90),), years=(YEAR, YEAR - 1)))
    statements = {name: {"printed_page": page - 1, "pdf_page": page + (name == "cash_flow")}
                  for name, page in ACME_PDF_PAGES.items()}
    message = refused(capsys, tmp_path, report(tmp_path, YEAR, pages=two, statements=statements))
    assert "page 4 " in message


def test_the_page_after_the_last_statement_is_read_too(capsys, tmp_path):
    refused(capsys, tmp_path, report(tmp_path, YEAR, pages=pages(on=5, label=LABEL)))


def test_the_last_statement_is_looked_at_two_pages_on_and_no_further(capsys, tmp_path):
    message = refused(capsys, tmp_path, report(tmp_path, YEAR, pages=pages(on=6, label=LABEL)))
    assert "page 6 " in message
    imported(capsys, tmp_path, YEAR, pages=pages(on=7, label=LABEL))


@pytest.mark.parametrize("label", [
    "Social insurance liabilities", "Social-insurance liabilities",
    "Geotechnical provisions",  # «technical provisions» is the end of a longer word there
    "Self-insurance liabilities", "Self insurance liabilities",  # what a company keeps of its own risk
    "Pasivos por seguros sociales", "Dettes d\u2019assurances sociales",
    "Verbindlichkeiten aus Sozialversicherung"])
def test_social_security_is_no_insurance(capsys, tmp_path, label):
    imported(capsys, tmp_path, YEAR, pages=pages(on=3, label=label))


def test_a_label_is_whole_and_may_carry_the_number_of_a_footnote(capsys, tmp_path):
    refused(capsys, tmp_path, report(tmp_path, YEAR, pages=pages(on=3, label="Insurance liabilities12")))


def test_the_label_outside_the_statements_stops_nothing(capsys, tmp_path):
    imported(capsys, tmp_path, YEAR, pages=pages(on=1, label=LABEL))


def test_general_with_its_reason_lifts_the_refusal_by_labels_and_is_kept(capsys, tmp_path):
    imported(capsys, tmp_path, 2023, "--kind", "general", "--kind-reason", WHY,
             pages=pages(on=3, label=LABEL, year=2023))
    store = store_of(tmp_path)
    try:
        kind = store.company(COMPANY).detail["kind"]
    finally:
        store.close()
    assert (kind["kind"], kind["set_by_hand"]["reason"]) == ("general", WHY)
    imported(capsys, tmp_path, 2024, pages=pages(on=3, label=LABEL))  # said once
    path = report(tmp_path, 2022, pages=pages(on=3, label=LABEL, year=2022))
    refused(capsys, tmp_path, path, "--kind", "auto")


@pytest.mark.parametrize("more", [("--kind", "general"), ("--kind", "auto")])
def test_nothing_else_lifts_it(capsys, tmp_path, more):
    path = report(tmp_path, YEAR, pages=pages(on=3, label=LABEL))
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path), *more)
    assert code == 1 and out["error"] in ("usage", "financial_company_not_by_pdf"), out


def test_a_fetched_company_is_answered_at_its_fetch(capsys, tmp_path, esef_env):  # noqa: F811
    code, _ = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0
    shown = pages(on=3, label=LABEL, year=2021)
    path = report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"}, pages=shown)
    message = refused(capsys, tmp_path, path, ref=LEI, **esef_env)
    assert "`valor fetch <company> --kind general --kind-reason" in message
    code, out = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", "--kind", "general",
                    "--kind-reason", WHY, **esef_env)
    assert code == 0, out
    code, out = run(capsys, tmp_path, "pdf-import", LEI, str(path), **esef_env)
    assert code == 0, out


@pytest.mark.parametrize("kind", [Kind("insurer", None, None, {}, None),
                                  Kind("general", None, {"kind": "bank"}, {}, None)],
                         ids=["insurer", "candidate"])
def test_a_stored_company_of_a_financial_kind_is_refused(capsys, tmp_path, kind):
    imported(capsys, tmp_path, 2023)
    store = store_of(tmp_path)
    try:
        company = store.company(COMPANY)
        store.upsert_company(replace(company, detail={**company.detail, "kind": asdict(kind)}))
    finally:
        store.close()
    message = refused(capsys, tmp_path, report(tmp_path, YEAR))  # its pages say nothing of insurance
    assert "ESEF" in message and "--kind general --kind-reason" in message
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert (code, out.get("error")) == (1, "financial_company_not_by_pdf"), out


def test_a_fetch_that_leaves_a_candidate_insurer_takes_its_pdf_figures_out(capsys, tmp_path, esef_env,  # noqa: F811
                                                                           monkeypatch):
    def pdf_figures() -> int:
        store = store_of(tmp_path)
        try:
            return len(store.facts(f"lei:{LEI}", source=Source.PDF))
        finally:
            store.close()

    def fetch(*more):
        code, out = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", *more, **esef_env)
        assert code == 0, out
        return out

    fetch()
    path = report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"})
    code, out = run(capsys, tmp_path, "pdf-import", LEI, str(path), **esef_env)
    assert code == 0 and pdf_figures() > 0, out
    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    said = fetch("--kind", "insurer", "--kind-reason", "it sells insurance")["pdf"]
    assert said["error"] == "financial_company_not_by_pdf" and "pdf-recheck" not in said["next"]
    assert pdf_figures() == 0
    code, out = run(capsys, tmp_path, "pdf-recheck", LEI, **esef_env)
    assert (code, out.get("error")) == (1, "financial_company_not_by_pdf"), out
    code, out = run(capsys, tmp_path, "accounts", LEI, **esef_env)
    assert code == 0, out  # not stale_data: the refused recheck is not asked for
    fetch("--kind", "general", "--kind-reason", "it does not")
    assert pdf_figures() > 0  # what was read of the PDF is still stored


def pdf_figures(tmp_path, company=COMPANY) -> int:
    store = store_of(tmp_path)
    try:
        return len(store.facts(company, source=Source.PDF))
    finally:
        store.close()


def before_the_fix(monkeypatch, work):
    """``work`` run while no label stops a report, as an insurer imported before them was stored."""
    with monkeypatch.context() as patched:
        patched.setattr(importer, "_INSURER_LABEL", re.compile("(?!)"))
        return work()


def test_a_recheck_reads_the_labels_of_the_stored_reports_and_takes_their_figures_out(capsys, tmp_path,
                                                                                    monkeypatch):
    shown = pages(on=3, label=LABEL, year=2023)
    before_the_fix(monkeypatch, lambda: imported(capsys, tmp_path, 2023, pages=shown))
    assert pdf_figures(tmp_path) > 0
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert (code, out.get("error")) == (1, "financial_company_not_by_pdf"), out
    assert 'pdf-import ... --kind general --kind-reason' in out["message"]
    assert pdf_figures(tmp_path) == 0
    code, out = run(capsys, tmp_path, "accounts", COMPANY)
    assert code == 0, out  # not stale_data: a recheck would only be refused again
    imported(capsys, tmp_path, 2023, "--kind", "general", "--kind-reason", WHY, pages=shown)
    assert pdf_figures(tmp_path) > 0


def test_a_clean_report_does_not_join_a_stored_one_of_an_insurer(capsys, tmp_path, monkeypatch):
    shown = pages(on=3, label=LABEL, year=2023)
    before_the_fix(monkeypatch, lambda: imported(capsys, tmp_path, 2023, pages=shown))
    refused(capsys, tmp_path, report(tmp_path, 2024))


def test_a_fetch_takes_out_the_figures_of_a_stored_report_of_an_insurer(capsys, tmp_path, esef_env,  # noqa: F811
                                                                       monkeypatch):
    def fetch(*more):
        code, out = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", *more, **esef_env)
        assert code == 0, out
        return out

    fetch()
    shown = pages(on=3, label=LABEL, year=2021)
    path = report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"}, pages=shown)
    code, out = before_the_fix(monkeypatch,
                               lambda: run(capsys, tmp_path, "pdf-import", LEI, str(path), **esef_env))
    assert code == 0 and pdf_figures(tmp_path, f"lei:{LEI}") > 0, out
    said = fetch()["pdf"]
    assert said["error"] == "financial_company_not_by_pdf" and "pdf-recheck" not in said["next"]
    assert "--kind general" in said["why"]
    assert pdf_figures(tmp_path, f"lei:{LEI}") == 0
    code, out = run(capsys, tmp_path, "accounts", LEI, **esef_env)
    assert code == 0, out
    fetch("--kind", "general", "--kind-reason", WHY)
    assert pdf_figures(tmp_path, f"lei:{LEI}") > 0
