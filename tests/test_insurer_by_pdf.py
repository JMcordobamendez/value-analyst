"""An insurer is never analysed from a PDF (spec of insurers, A): the labels of its statements stop it."""

from __future__ import annotations

from dataclasses import asdict

import pytest
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, Page, acme_statements
from test_pdf_cli import ISIN, imported, labels, report, run, store_of  # noqa: F401 - labels is a fixture

from valor.pdf import importer
from valor.realestate import Kind
from valor.store import Company

YEAR = 2024


def pages(*, on: int, label: str):
    """Acme's report with one more row, ``label``, on the PDF page ``on`` (1 is the cover)."""
    out = [Page("Acme Holdings annual report", (), years=None,
                note=label if on == 1 else "Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in acme_statements(YEAR)[statement])
        if pdf_page == on:
            rows = (*rows, (label, 100, 90))
        out.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(YEAR, YEAR - 1)))
    return out


@pytest.mark.parametrize("on, label", [(3, "Insurance contract liabilities"),
                                       (2, "Insurance service result"),
                                       (3, "Pasivos por contratos de seguro")])
def test_a_statement_with_the_label_of_an_insurer_is_refused(capsys, tmp_path, on, label):
    candidates = report(tmp_path, YEAR, pages=pages(on=on, label=label))
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(candidates))
    assert (code, out["error"]) == (1, "financial_company_not_by_pdf"), out
    store = store_of(tmp_path)
    try:
        assert store.company(ISIN) is None  # nothing was written
    finally:
        store.close()


def test_the_label_outside_the_statements_stops_nothing(capsys, tmp_path):
    imported(capsys, tmp_path, YEAR, pages=pages(on=1, label="Insurance contract liabilities"))


@pytest.mark.parametrize("kind", [Kind("insurer", None, None, {}, None),
                                  Kind("general", None, {"kind": "bank"}, {}, None)],
                         ids=["insurer", "candidate"])
def test_a_stored_company_of_a_financial_kind_is_refused(kind):
    company = Company("lei:x", "Banco", detail={"kind": asdict(kind)})
    with pytest.raises(importer.PdfImportError) as error:
        importer._refuse_financial_by_pdf(company, None, None)
    assert error.value.code == "financial_company_not_by_pdf"
