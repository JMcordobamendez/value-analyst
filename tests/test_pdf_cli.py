"""``valor pdf-import`` and ``valor pdf-recheck`` (Plan 6, Task 15): a report's candidates into the store and
every PDF figure of the company assembled again, and how ``gaps``, an ESEF ``fetch``, ``_analysable`` and the
label overrides see them. Through ``main([...])`` with a data folder of the test's own and Acme's reports."""

import json
import tomllib
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace

import pytest
from esef_support import ISIN as ESEF_ISIN
from esef_support import LEI, seed_esef_world, seed_gleif
from pdf_support import (
    ACME_PDF_PAGES,
    ACME_TITLES,
    ACME_UNCOVERED,
    EN,
    Page,
    acme_candidates,
    acme_statements,
    make_pdf,
)
from test_pdf_assemble import CHART, EXTRA, MAPPING, PRINTED_NEGATIVE, relabel, tweak
from test_pdf_identities import ACME_LINE

import valor.cli
from valor import citations, runfile
from valor.cli import main
from valor.config import load_config
from valor.model import Fact, Flag, Source, Status
from valor.pdf import importer
from valor.pdf.labels import LabelTable
from valor.store import Store

ISIN = "CH0000000015"  # invented, with a valid check digit; Switzerland is outside the ESEF regime
SWISS = {"isin": ISIN, "country": "CH"}
COMPANY = f"pdf:{ISIN}"
ROOT = Path(__file__).resolve().parents[1]
CONTRACT = tomllib.loads((ROOT / "plugin/skills/value-analyst/contract.toml").read_text(encoding="utf-8"))
UNMAPPED = {"Share capital", "Retained earnings", "Cash at beginning of the year"}  # no line in the table


def table(version: str = "test-1", more: dict[str, str] | None = None) -> LabelTable:
    rows = [f'version = "{version}"']
    for label, line in {**ACME_LINE, **EXTRA, **(more or {})}.items():
        sign = -1 if label in PRINTED_NEGATIVE else 1
        rows.append(f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}')
    return LabelTable.load(CHART, text="\n".join(rows))


LABELS = table()


@pytest.fixture(autouse=True)
def labels(monkeypatch):
    """The label table of the tests (Acme's labels), in place of the packaged one."""
    monkeypatch.setattr(importer, "label_table", lambda chart: LABELS)


SEC_CONTACT = "Someone someone@example.com"  # the commands that read the store ask for it, not pdf-import


def env(tmp_path, *, contact=True, **more):
    return {"VALOR_DATA_DIR": str(tmp_path / "data"),
            **({"VALOR_SEC_USER_AGENT": SEC_CONTACT} if contact else {}), **more}


def run(capsys, tmp_path, *argv, contact=True, **more):
    code = main(list(argv), env=env(tmp_path, contact=contact, **more))
    return code, json.loads(capsys.readouterr().out)


def store_of(tmp_path) -> Store:
    return Store(load_config(env(tmp_path)).db_path)


def report(tmp_path, year, *, lines=None, name=None, company=None, pages=None, **header) -> Path:
    """Acme's report of ``year`` (its PDF and its candidates file, side by side in ``reports/``): the
    figures of ``lines`` (the statements) printed on the pages and read by the candidates; ``header``
    replaces fields of the report object."""
    statements = lines or acme_statements(year)
    folder = tmp_path / "reports"
    folder.mkdir(exist_ok=True)
    name = name or f"acme-{year}"
    if pages is None:
        pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
        for statement, pdf_page in ACME_PDF_PAGES.items():
            rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
            pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(year, year - 1)))
    pdf = make_pdf(folder / f"{name}.pdf", pages)
    data = acme_candidates(pdf, year, company={**SWISS, **(company or {})}, **header)
    if "candidates" not in header:  # read what the pages print, label and value
        read = [(st, ln, column) for st, lines in statements.items() for ln in lines
                for column in ("current", "comparative")]
        for cand, (_, ln, column) in zip(data["candidates"], read, strict=True):
            value = ln.current if column == "current" else ln.comparative
            cand.update(label=ln.label, printed=EN.render(value))
    path = folder / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def imported(capsys, tmp_path, year, *more, ref=ISIN, **kwargs):
    code, out = run(capsys, tmp_path, "pdf-import", ref, str(report(tmp_path, year, **kwargs)), *more)
    assert code == 0, out
    return out


def figure(store, line, year, *, interim=False) -> Fact:
    found = [f for f in store.facts(COMPANY, source=Source.PDF, interim=interim)
             if f.line_item == line and f.fiscal_year == year]
    assert len(found) == 1, (line, year, found)
    return found[0]


# ---- import --------------------------------------------------------------------------------------


def test_pdf_import_creates_a_pdf_only_company_from_the_header_and_reads_its_years(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    assert out["company_id"] == COMPANY
    assert sorted(out["years"]) == ["2023", "2024"]
    # the rows no check covers are quarantined as no_check (final review, finding 6)
    assert out["years"]["2024"] == {"pdf_single": 24 - len(ACME_UNCOVERED), "unverified": len(ACME_UNCOVERED)}
    store = store_of(tmp_path)
    company = store.company(COMPANY)
    assert (company.name, company.isin, company.ticker, company.currency, company.accounting_standard) == (
        "Acme Holdings", ISIN, "ACME", "EUR", "ifrs-full")
    assert company.detail["source"] == "pdf" and company.detail["country"] == "CH"
    assert store.company("ACME").company_id == COMPANY  # found by its ticker too
    assert figure(store, "revenue", 2024).value == Decimal(1200) * 10**6
    assert figure(store, "revenue", 2024).status == Status.PDF_SINGLE


def test_pdf_import_of_an_existing_company_ignores_the_company_header(capsys, tmp_path):
    imported(capsys, tmp_path, 2024)
    out = imported(capsys, tmp_path, 2023, ref=COMPANY,
                   company={"name": "Someone Else", "ticker": "ELSE", "currency": "USD"})
    assert out["company_id"] == COMPANY
    assert any("is not used" in n for n in out["notes"])
    company = store_of(tmp_path).company(COMPANY)
    assert (company.name, company.ticker, company.currency) == ("Acme Holdings", "ACME", "EUR")


@pytest.fixture
def esef_env(tmp_path):
    cache = tmp_path / "data" / "cache"
    seed_esef_world(cache)
    seed_gleif(cache)
    return {"VALOR_OFFLINE": "1"}


def test_pdf_import_goes_to_the_stored_company_whose_isin_it_is(capsys, tmp_path, esef_env):
    code, _ = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0
    path = report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"})
    code, out = run(capsys, tmp_path, "pdf-import", LEI, str(path), **esef_env)
    assert code == 0, out
    assert out["company_id"] == f"lei:{LEI}"
    assert store_of(tmp_path).company(f"pdf:{ESEF_ISIN}") is None  # never a second company
    assert sorted(out["years"]) == ["2020", "2021"]
    # another stored company is not the one of the report
    imported(capsys, tmp_path, 2024)
    code, err = run(capsys, tmp_path, "pdf-import", COMPANY, str(path), **esef_env)
    assert (code, err.get("error")) == (1, "report_of_another_company")
    code, err = run(capsys, tmp_path, "pdf-import", "NOSUCH", str(path), **esef_env)  # names nothing
    assert (code, err.get("error")) == (1, "report_of_another_company")


def test_pdf_import_of_an_eu_issuer_not_fetched_yet_is_refused_unless_no_esef_is_said(capsys, tmp_path):
    path = report(tmp_path, 2024, company={"isin": ESEF_ISIN, "country": "ES"})
    code, err = run(capsys, tmp_path, "pdf-import", ESEF_ISIN, str(path))
    assert (code, err.get("error")) == (1, "esef_not_fetched")
    assert f"valor fetch {ESEF_ISIN}" in err["message"]
    assert store_of(tmp_path).companies() == []
    code, out = run(capsys, tmp_path, "pdf-import", ESEF_ISIN, str(path), "--no-esef")
    assert code == 0 and out["company_id"] == f"pdf:{ESEF_ISIN}"


def test_pdf_import_answers_what_was_read_quarantined_and_upgraded(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    count = 2 * sum(len(lines) for lines in acme_statements(2024).values())
    assert out["report"]["candidates"] == count and out["report"]["fiscal_year"] == 2024
    uncovered = 2 * len(ACME_UNCOVERED)  # two columns of the rows no check covers (finding 6)
    assert out["quarantined"] == 2 * len(UNMAPPED) + uncovered and out["read"] == count - out["quarantined"]
    assert {q["check"] for q in out["quarantine"]} == {"label_not_mapped", "no_check"}
    assert {e["label"] for e in out["label_not_mapped"]} == UNMAPPED
    assert out["upgraded"] == [] and out["downgraded"] == [] and out["unverified"] == uncovered
    assert out["versions"] == {"chart_version": CHART.version, "mapping_version": MAPPING.version,
                               "labels_version": "test-1"}


def test_pdf_import_stores_the_derived_lines_of_a_pdf_year_with_the_weakest_status_of_their_inputs(
        capsys, tmp_path):
    imported(capsys, tmp_path, 2023)
    imported(capsys, tmp_path, 2024)
    store = store_of(tmp_path)
    gross = figure(store, "gross_profit", 2023)  # Acme does not print it
    assert gross.detail.get("derived") and gross.value == Decimal(1150 - 690) * 10**6
    inputs = {figure(store, line, 2023).status for line in ("revenue", "cost_of_sales")}
    assert inputs == {Status.PDF_CHECKED_PARTIAL} and gross.status == Status.PDF_CHECKED_PARTIAL
    assert figure(store, "gross_profit", 2024).status == Status.PDF_SINGLE  # no report after it


def test_importing_report_n_plus_1_upgrades_the_figures_of_report_n_and_says_so(capsys, tmp_path):
    first = imported(capsys, tmp_path, 2023)
    uncovered = len(ACME_UNCOVERED)  # quarantined as no_check (final review, finding 6)
    assert first["years"]["2023"] == {"pdf_single": 24 - uncovered, "unverified": uncovered}
    out = imported(capsys, tmp_path, 2024, ref=COMPANY)
    up = {(u["line_item"], u["fiscal_year"]): (u["from"], u["to"]) for u in out["upgraded"]}
    assert up.get(("revenue", 2023)) == ("pdf_single", "pdf_checked_partial")
    # a second reading of the same figure does not cover a line check 1 leaves out: it stays in quarantine
    assert all(year == 2023 for _, year in up) and len(up) == 24 - uncovered
    assert ("cash", 2023) not in up and out["years"]["2023"].get("unverified") == uncovered
    assert out["downgraded"] == []
    assert figure(store_of(tmp_path), "revenue", 2023).status == Status.PDF_CHECKED_PARTIAL


def test_importing_the_same_report_again_replaces_its_candidates_and_only_its_own(capsys, tmp_path):
    older = imported(capsys, tmp_path, 2023)
    newer = imported(capsys, tmp_path, 2024, ref=COMPANY)
    store = store_of(tmp_path)
    before = {rid: len(store.pdf_candidates(COMPANY, report_id=rid))
              for rid in (older["report"]["report_id"], newer["report"]["report_id"])}
    data = json.loads((tmp_path / "reports" / "acme-2024.json").read_text(encoding="utf-8"))
    data["candidates"] = [c for c in data["candidates"] if c["label"] != "Revenue"]
    path = tmp_path / "reports" / "acme-2024-again.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(capsys, tmp_path, "pdf-import", COMPANY, str(path))
    assert code == 0, out
    assert out["report"]["report_id"] == newer["report"]["report_id"]
    store = store_of(tmp_path)
    assert len(store.pdf_reports(COMPANY)) == 2
    assert len(store.pdf_candidates(COMPANY, report_id=newer["report"]["report_id"])) == (
        before[newer["report"]["report_id"]] - 2)
    assert len(store.pdf_candidates(COMPANY, report_id=older["report"]["report_id"])) == (
        before[older["report"]["report_id"]])
    assert figure(store, "revenue", 2023).status == Status.PDF_SINGLE  # read once now: the old report
    assert [f for f in store.facts(COMPANY, source=Source.PDF)
            if f.line_item == "revenue" and f.fiscal_year == 2024] == []


def test_pdf_import_refuses_a_pdf_that_is_not_the_one_the_sha256_of_the_header_names(capsys, tmp_path):
    path = report(tmp_path, 2024, sha256="0" * 64)
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert (code, err.get("error")) == (1, "pdf_hash_differs")
    assert store_of(tmp_path).companies() == []


def test_pdf_import_refuses_a_candidate_whose_printed_page_is_not_on_its_pdf_page(capsys, tmp_path):
    statements = {"income": {"printed_page": 7, "pdf_page": 2}, "balance": {"printed_page": 2, "pdf_page": 3},
                  "cash_flow": {"printed_page": 3, "pdf_page": 4}}
    out = imported(capsys, tmp_path, 2024, statements=statements)
    income = {q["cid"] for q in out["quarantine"] if q["check"] == "page"}
    assert len(income) == 2 * len(acme_statements(2024)["income"])
    assert all("prints 1" in q["why"] for q in out["quarantine"] if q["check"] == "page")
    store = store_of(tmp_path)
    lines = {f.line_item for f in store.facts(COMPANY, source=Source.PDF) if f.value is not None}
    assert "revenue" not in lines and "total_assets" in lines
    assert "gross_profit" not in lines


def test_the_page_check_asks_that_the_pdf_page_prints_the_printed_page(tmp_path):
    from valor.pdf.candidates import load
    path = report(tmp_path, 2024)
    header = load(path).report
    pdf = tmp_path / "reports" / "acme-2024.pdf"
    assert importer.page_mismatches(pdf, header) == {}
    pages = {**header.statements, "income": replace(header.statements["income"], printed_page=2)}
    assert set(importer.page_mismatches(pdf, replace(header, statements=pages))) == {"income"}


def test_pdf_import_stores_the_text_layer_with_page_breaks_so_a_citation_can_read_it(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    store = store_of(tmp_path)
    [doc] = store.documents(COMPANY)
    text = Path(doc.text_path).read_text(encoding="utf-8")
    assert text.count("\f") == 3
    [income] = citations._pages(text, "p. 2")
    assert "consolidated income statement" in income.lower() and "balance sheet" not in income.lower()
    assert Path(doc.raw_path).name == f"{out['report']['report_id']}.pdf" and doc.kind == "pdf_report"


def test_a_report_with_no_url_gets_a_document_url_of_its_own_and_does_not_crash_the_run_file(
        capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    rid = out["report"]["report_id"]
    store = store_of(tmp_path)
    [doc] = store.documents(COMPANY)
    assert doc.url == f"pdf:{rid}" and store.pdf_reports(COMPANY)[0].url == doc.url
    assert doc.detail["url"] is None
    [entry] = runfile.document_entries([doc])
    assert entry["id"] == rid and entry["text_sha256"]


def test_a_scanned_report_imports_but_every_candidate_is_quarantined_its_pages_unreadable(
        capsys, tmp_path):
    statements = acme_statements(2024)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(2024, 2023),
                          text_layer=False))
    out = imported(capsys, tmp_path, 2024, pages=pages)
    assert {q["check"] for q in out["quarantine"]} == {"page"}  # before the labels are even looked up
    assert len(out["quarantine"]) == out["report"]["candidates"]
    assert all("cannot be read" in q["why"] for q in out["quarantine"])
    assert out["read"] == 0
    assert [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF) if f.value is not None] == []


def test_a_candidate_from_a_page_never_rasterised_is_noted_but_not_blocked(capsys, tmp_path):
    path = report(tmp_path, 2024)
    pdf = tmp_path / "reports" / "acme-2024.pdf"
    code, _ = run(capsys, tmp_path, "pdf-rasterise", str(pdf), "--pages", "2-3", str(tmp_path / "png"))
    assert code == 0
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert code == 0, out
    noted = [n for n in out["notes"] if n.startswith("page_not_rasterised")]
    assert len(noted) == 1 and "PDF page 4" in noted[0]
    assert out["years"]["2024"] == {"pdf_single": 24 - len(ACME_UNCOVERED),  # read all the same
                                    "unverified": len(ACME_UNCOVERED)}  # finding 6: no check covers these


def test_a_statement_page_with_no_text_layer_is_a_page_discrepancy(capsys, tmp_path):
    """Its printed number cannot be read, so the page the header gives is not verified: its candidates are
    refused (``page``), even one read on another page whose heading says consolidated (check 0b)."""
    statements = acme_statements(2024)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(2024, 2023),
                          text_layer=statement != "income"))
    out = imported(capsys, tmp_path, 2024, pages=pages)
    income = 2 * len(statements["income"])
    refused = [q for q in out["quarantine"] if q["check"] == "page"]
    assert len(refused) == income
    assert all("cannot be read" in q["why"] and "PDF page 2" in q["why"] for q in refused)
    lines = {f.line_item for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF) if f.value is not None}
    assert "revenue" not in lines and "total_assets" in lines


def test_the_page_check_refuses_a_page_with_no_text_layer(tmp_path):
    from valor.pdf.candidates import load
    statements = acme_statements(2024)
    pages = [Page("Acme Holdings annual report", (), years=None, note="Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(2024, 2023),
                          text_layer=statement != "balance"))
    header = load(report(tmp_path, 2024, pages=pages)).report
    wrong = importer.page_mismatches(tmp_path / "reports" / "acme-2024.pdf", header)
    assert set(wrong) == {"balance"} and "cannot be read" in wrong["balance"]


def test_an_issuer_of_great_britain_is_one_of_the_esef_register(capsys, tmp_path):
    """filings.xbrl.org holds the British reports too (the ESEF client reads them): a PDF-only company
    of a GB issuer would be a second company beside the one a later fetch stores."""
    path = report(tmp_path, 2024, company={"isin": "GB0000000017", "country": "GB"})
    code, err = run(capsys, tmp_path, "pdf-import", "GB0000000017", str(path))
    assert (code, err.get("error")) == (1, "esef_not_fetched")
    path = report(tmp_path, 2024, name="acme-2024-us", company={"isin": "GB0000000017", "country": "US"})
    code, err = run(capsys, tmp_path, "pdf-import", "GB0000000017", str(path))
    assert (code, err.get("error")) == (1, "esef_not_fetched")  # by its ISIN as well


def test_a_fetch_is_refused_while_a_pdf_only_company_holds_the_isin(capsys, tmp_path, esef_env):
    path = report(tmp_path, 2021, company={"isin": ESEF_ISIN, "country": "ES"})
    code, out = run(capsys, tmp_path, "pdf-import", ESEF_ISIN, str(path), "--no-esef", **esef_env)
    assert code == 0 and out["company_id"] == f"pdf:{ESEF_ISIN}"
    for ref in (ESEF_ISIN, LEI):  # by its ISIN, and by its LEI (GLEIF links the ISIN to it)
        code, err = run(capsys, tmp_path, "fetch", ref, "--years", "3", **esef_env)
        assert (code, err.get("error")) == (1, "pdf_company_exists"), ref
        assert f"pdf:{ESEF_ISIN}" in err["message"] and "pdf-import" in err["message"]
    store = store_of(tmp_path)
    assert store.company(f"lei:{LEI}") is None  # nothing merged, nothing moved
    assert len(store.pdf_reports(f"pdf:{ESEF_ISIN}")) == 1
    assert "pdf_company_exists" in CONTRACT["commands"]["fetch"]["errors"]


def test_two_reports_with_the_same_url_keep_their_documents_and_their_citations(capsys, tmp_path):
    """An investor-relations address reused for every year's report: the document of each report is
    its own (``pdf:<sha256>``), the address kept beside it."""
    url = "https://ir.example.com/annual-report.pdf"
    older = imported(capsys, tmp_path, 2023, url=url)
    newer = imported(capsys, tmp_path, 2024, ref=COMPANY, url=url)
    store = store_of(tmp_path)
    docs = {d.url: d for d in store.documents(COMPANY)}
    rids = (older["report"]["report_id"], newer["report"]["report_id"])
    assert set(docs) == {f"pdf:{rid}" for rid in rids}
    assert all(d.detail["url"] == url for d in docs.values())
    entries = {e["id"]: e for e in runfile.document_entries(docs.values())}
    assert set(entries) == set(rids) and all(e["text_sha256"] for e in entries.values())
    for rid, year in zip(rids, (2023, 2024), strict=True):
        source = citations.Source(rid, "pdf_report", entries[rid]["text_path"], entries[rid]["text_sha256"])
        [page] = citations._pages(citations.load_text(source), "p. 2")
        assert str(year) in page and str(year + 1) not in page
    # the same PDF is not imported for a second company: its document is the first company's
    code, err = run(capsys, tmp_path, "pdf-import", "CH0000000023",
                    str(_same_pdf_for(tmp_path, "acme-2024", {"isin": "CH0000000023", "ticker": "ACME2"})))
    assert (code, err.get("error")) == (1, "report_of_another_company")
    assert store_of(tmp_path).documents(COMPANY)[0].company_id == COMPANY


def _same_pdf_for(tmp_path, name, company) -> Path:
    data = json.loads((tmp_path / "reports" / f"{name}.json").read_text(encoding="utf-8"))
    data["company"].update(company)
    path = tmp_path / "reports" / f"{name}-other.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


def test_a_stored_copy_that_is_not_its_report_is_refused_by_the_recheck(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    copy = tmp_path / "data" / "documents" / "pdf" / f"{out['report']['report_id']}.pdf"
    copy.write_bytes((tmp_path / "reports" / "acme-2024.pdf").read_bytes() + b"\n% changed\n")
    code, err = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert (code, err.get("error")) == (1, "pdf_hash_differs")
    assert out["report"]["report_id"] in err["message"]


# ---- recheck, overrides and versions -------------------------------------------------------------

OVERRIDE = ["--from", "2023-01-01", "--to", "2024-12-31", "--reason", "Acme prints its revenue as Turnover"]


def test_pdf_recheck_after_a_label_override_picks_the_override_up(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, lines=relabel(acme_statements(2024), "Revenue", "Turnover"))
    assert {e["label"] for e in out["label_not_mapped"]} == UNMAPPED | {"Turnover"}
    code, created = run(capsys, tmp_path, "override", COMPANY, "Turnover", "revenue", *OVERRIDE)
    assert code == 0 and "valor pdf-recheck ACME" in created["next"]
    assert [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
            if f.line_item == "revenue" and f.value is not None] == []  # not until the recheck
    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0, again
    assert {e["label"] for e in again["label_not_mapped"]} == UNMAPPED
    revenue = figure(store_of(tmp_path), "revenue", 2024)
    assert revenue.value == Decimal(1200) * 10**6 and revenue.detail["override_id"] == created["id"]
    _, gaps = run(capsys, tmp_path, "gaps", COMPANY)
    assert gaps["overrides"][0]["effect"] == "applied" and gaps["overrides"][0]["figures"] == 2


def test_a_fetch_of_the_esef_company_rechecks_its_pdf_years(capsys, tmp_path, esef_env):
    """The PDF years end in 2022. Fetched with one year, the first ESEF report is of 2025 and no PDF year
    is the one before it; fetched with three, it is of 2023, and 2022 meets check 3 (its comparative)."""
    code, _ = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "1", **esef_env)
    assert code == 0
    path = report(tmp_path, 2022, company={"isin": ESEF_ISIN, "country": "ES"})
    code, out = run(capsys, tmp_path, "pdf-import", ESEF_ISIN, str(path), **esef_env)
    assert code == 0, out
    assert (out["check3"]["first_esef_year"], out["check3"]["year"]) == (2025, None)
    code, fetched = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0, fetched
    pdf = fetched["pdf"]
    assert pdf is not None and pdf["reports"] == 1
    assert pdf["changed"] == len(pdf["upgraded"]) + len(pdf["downgraded"])
    assert (pdf["check3"]["first_esef_year"], pdf["check3"]["year"]) == (2023, 2022)
    assert pdf["check3"]["lines"]["revenue"] == "not_compared"  # the 2023 report's 2022 is not stored
    store = store_of(tmp_path)
    revenue = [f for f in store.facts(f"lei:{LEI}", source=Source.PDF)
               if f.line_item == "revenue" and f.fiscal_year == 2022]
    assert [f.detail["check2"] for f in revenue] == ["esef_comparative_untagged"]
    assert store.company(f"lei:{LEI}").detail["pdf"]["labels_version"] == "test-1"
    code, again = run(capsys, tmp_path, "pdf-recheck", ESEF_ISIN, **esef_env)
    assert again["check3"] == pdf["check3"] and again["upgraded"] == again["downgraded"] == []


def test_a_fetch_of_an_esef_company_with_no_pdf_report_says_nothing_of_pdf(capsys, tmp_path, esef_env):
    code, fetched = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0 and fetched["pdf"] is None
    assert "pdf" not in store_of(tmp_path).company(f"lei:{LEI}").detail


def test_pdf_recheck_records_the_three_versions_in_detail_pdf(capsys, tmp_path, monkeypatch):
    imported(capsys, tmp_path, 2024)
    monkeypatch.setattr(importer, "label_table", lambda chart: table("test-2"))
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert code == 0, out
    made = {"chart_version": CHART.version, "mapping_version": MAPPING.version, "labels_version": "test-2"}
    assert out["versions"] == made
    detail = store_of(tmp_path).company(COMPANY).detail
    assert detail["pdf"] == made
    assert (detail["chart_version"], detail["mapping_version"]) == (CHART.version, MAPPING.version)


def _age(tmp_path, **old):
    """The company as an older engine would have stored it."""
    store = store_of(tmp_path)
    company = store.company(COMPANY)
    pdf = {**company.detail["pdf"], **old}
    top = {k: v for k, v in old.items() if k != "labels_version"}
    store.upsert_company(replace(company, detail={**company.detail, **top, "pdf": pdf}))
    store.close()


def test_a_pdf_only_company_with_an_older_chart_says_pdf_recheck_not_fetch(capsys, tmp_path):
    imported(capsys, tmp_path, 2024)
    _age(tmp_path, chart_version="2025.1")
    code, err = run(capsys, tmp_path, "accounts", COMPANY)
    assert (code, err.get("error")) == (1, "stale_data")
    assert f"valor pdf-recheck {COMPANY}" in err["message"] and "valor fetch" not in err["message"]
    assert "chart 2025.1" in err["message"]
    run(capsys, tmp_path, "pdf-recheck", COMPANY)
    ctx = valor.cli.build_context(load_config(env(tmp_path)), sec=False)
    try:
        assert valor.cli._analysable(ctx, COMPANY).company_id == COMPANY
    finally:
        ctx.store.close()


def test_a_labels_version_older_than_the_running_table_makes_the_pdf_figures_stale(
        capsys, tmp_path, monkeypatch):
    imported(capsys, tmp_path, 2024)
    monkeypatch.setattr(importer, "label_table", lambda chart: table("test-2"))
    code, err = run(capsys, tmp_path, "accounts", COMPANY)
    assert (code, err.get("error")) == (1, "stale_data")
    assert "labels test-1" in err["message"] and "labels test-2" in err["message"]
    assert "pdf-recheck" in err["message"]


def test_creating_and_retiring_a_label_override_say_to_run_pdf_recheck(capsys, tmp_path):
    imported(capsys, tmp_path, 2024, lines=relabel(acme_statements(2024), "Revenue", "Turnover"))
    code, created = run(capsys, tmp_path, "override", COMPANY, "Turnover", "revenue", *OVERRIDE)
    assert code == 0 and "valor pdf-recheck" in created["next"]
    run(capsys, tmp_path, "pdf-recheck", COMPANY)
    code, removed = run(capsys, tmp_path, "override", "remove", str(created["id"]))
    assert code == 0 and "valor pdf-recheck" in removed["next"] and "valor fetch" not in removed["next"]
    ctx = valor.cli.build_context(load_config(env(tmp_path)), sec=False)
    try:
        company = ctx.store.company(COMPANY)
        [row] = valor.cli._overrides_in_force(ctx, company, importer.stored_facts(ctx.store, COMPANY))
    finally:
        ctx.store.close()
    assert row["effect"] == "removed" and "pdf-recheck" in row["why"] and "valor fetch" not in row["why"]
    run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert [f for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
            if f.line_item == "revenue" and f.value is not None] == []


def test_an_applied_label_override_of_an_esef_company_is_applied_in_gaps_and_in_the_fetch_report(
        capsys, tmp_path, esef_env):
    run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    path = report(tmp_path, 2021, lines=relabel(acme_statements(2021), "Revenue", "Turnover"),
                  company={"isin": ESEF_ISIN, "country": "ES"})
    code, out = run(capsys, tmp_path, "pdf-import", ESEF_ISIN, str(path), **esef_env)
    assert code == 0, out
    code, created = run(capsys, tmp_path, "override", ESEF_ISIN, "Turnover", "revenue", "--from",
                        "2020-01-01", "--to", "2021-12-31", "--reason", "Acme prints its revenue as Turnover",
                        **esef_env)
    assert code == 0, created
    run(capsys, tmp_path, "pdf-recheck", ESEF_ISIN, **esef_env)
    _, gaps = run(capsys, tmp_path, "gaps", ESEF_ISIN, **esef_env)
    [row] = gaps["overrides"]
    assert (row["effect"], row["figures"]) == ("applied", 2)
    code, fetched = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0, fetched
    [applied] = fetched["overrides"]
    assert (applied["effect"], applied["figures"]) == ("applied", 2)


def test_gaps_lists_the_quarantine_the_unverified_years_the_single_years_and_the_unmapped_labels(
        capsys, tmp_path):
    # the operating expenses printed 5 more than the sum allows: check 1 fails, the figure is unverified
    imported(capsys, tmp_path, 2024, lines=tweak(acme_statements(2024), "Operating expenses",
                                                      current=-5))
    code, gaps = run(capsys, tmp_path, "gaps", COMPANY)
    assert code == 0, gaps
    pdf = gaps["pdf"]
    ebit = {ln.label for ln in acme_statements(2024)["income"] if ln.table == "ebit"}
    assert {q["label"] for q in pdf["quarantine"]} == UNMAPPED | ebit | ACME_UNCOVERED
    assert {q["check"] for q in pdf["quarantine"] if q["label"] in ebit} == {"identity"}
    uncovered = {q["check"] for q in pdf["quarantine"] if q["label"] in ACME_UNCOVERED}
    assert uncovered == {"no_check"}  # final review, finding 6
    assert {e["label"] for e in pdf["label_not_mapped"]} == UNMAPPED
    assert all(e["report_id"] and e["statement"] for e in pdf["label_not_mapped"])
    failed = {(u["line_item"], u["fiscal_year"]) for u in pdf["unverified"]
              if "table ebit is off" in u["why"]}
    assert failed == {(line, 2024) for line in ("revenue", "cost_of_sales", "sga", "ebit")}
    others = [u for u in pdf["unverified"] if "table ebit is off" not in u["why"]]
    assert len(others) == 2 * len(ACME_UNCOVERED) and all("check 1" in u["why"] for u in others)
    assert [(s["fiscal_year"], s["interim"]) for s in pdf["single_year"]] == [(2023, False), (2024, False)]
    assert "total_assets" in pdf["single_year"][1]["lines"] and "sga" not in pdf["single_year"][1]["lines"]
    assert "revenue" in pdf["single_year"][0]["lines"]  # the comparative column summed right
    counts = pdf["source_counts"]["pdf"]
    assert counts["unverified"] == 4 + 2 * len(ACME_UNCOVERED) and counts["pdf_single"] > 0


def test_pdf_import_needs_no_network_and_no_sec_contact(capsys, tmp_path):
    """No ``VALOR_SEC_USER_AGENT`` and not offline: the conftest guard fails any connection."""
    path = report(tmp_path, 2024)
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path), contact=False)
    assert code == 0, out
    code, out = run(capsys, tmp_path, "pdf-recheck", COMPANY, contact=False)
    assert code == 0, out
    code, err = run(capsys, tmp_path, "gaps", COMPANY, contact=False)
    assert err.get("error") == "config"  # the guard is real: a command that reads the SEC needs the contact


def test_every_error_code_of_import_and_recheck_is_in_the_error_vocabulary(capsys, tmp_path):
    codes = {"candidates_format", "candidates_shape", "candidates_duplicate_id", "candidates_derived",
             "candidates_months", "candidates_year", "pdf_hash_differs", "esef_not_fetched",
             "report_of_another_company", "pdf_unreadable", "page_out_of_range", "pdf_country_not_supported"}
    assert codes <= set(valor.cli.PDF_IMPORT_ERROR_CODES)
    assert codes <= set(CONTRACT["commands"]["pdf-import"]["errors"])
    assert {"pdf_unreadable", "not_fetched"} <= set(CONTRACT["commands"]["pdf-recheck"]["errors"])
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(broken))
    assert (code, err.get("error")) == (1, "candidates_format")
    path = report(tmp_path, 2024, company={"isin": "CH0000000016"})  # the check digit is wrong
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert (code, err.get("error")) == (1, "candidates_shape")
    path = report(tmp_path, 2024, file="gone.pdf")
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert (code, err.get("error")) == (1, "pdf_unreadable")
    code, err = run(capsys, tmp_path, "pdf-recheck", "NOPE")
    assert (code, err.get("error")) == (1, "not_fetched")


def test_a_stored_pdf_that_is_gone_fails_the_recheck_and_not_the_esef_fetch(capsys, tmp_path, esef_env):
    run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "1", **esef_env)
    out = imported(capsys, tmp_path, 2024, ref=ESEF_ISIN, company={"isin": ESEF_ISIN, "country": "ES"},
                   **esef_env)
    (tmp_path / "data" / "documents" / "pdf" / f"{out['report']['report_id']}.pdf").unlink()
    code, err = run(capsys, tmp_path, "pdf-recheck", ESEF_ISIN, **esef_env)
    assert (code, err.get("error")) == (1, "pdf_unreadable")
    code, fetched = run(capsys, tmp_path, "fetch", ESEF_ISIN, "--years", "3", **esef_env)
    assert code == 0 and fetched["pdf"]["error"] == "pdf_unreadable"
    assert "pdf" not in store_of(tmp_path).company(f"lei:{LEI}").detail  # so the analysis asks to recheck


# ---- the fact_key of two refused derived figures -------------------------------------------------


def _refused(interim: bool, document=None, value=None, status=Status.MISSING) -> Fact:
    return Fact(COMPANY, "total_liabilities", 2024, "2024-12-31", Source.PDF, status, value=value,
                document=document, reason=None if value is not None else "component_unmapped",
                flags=(Flag.INTERIM,) if interim else (), detail={"derived": True})


def test_two_refused_derived_figures_of_an_annual_and_an_interim_period_ending_together_are_both_stored(
        tmp_path):
    """The fact_key has no ``interim``: an annual and an interim figure of the same instant, both refused
    and both of no report, would collide. Each takes the reports its period was read in, sorted."""
    annual_read = replace(_refused(False), line_item="total_assets", value=Decimal(1),
                          status=Status.PDF_SINGLE, reason=None, document="r2")
    interim_read = replace(_refused(True), line_item="total_assets", value=Decimal(1),
                           status=Status.PDF_SINGLE, reason=None, document="r9, r1")
    facts = [annual_read, interim_read, _refused(False), _refused(True)]
    out, notes = importer._distinct(facts)
    assert notes == []
    refused = {Flag.INTERIM in f.flags: f.document for f in out if f.line_item == "total_liabilities"}
    assert refused == {False: "r2", True: "r1, r9"}
    assert importer._distinct(list(reversed(facts)))[0][::-1] == out  # the same whatever the order
    store = Store(tmp_path / "s.sqlite")
    from valor.store import Company
    store.upsert_company(Company(COMPANY, "Acme"))
    store.replace_facts(COMPANY, Source.PDF, out)
    assert len(store.facts(COMPANY, source=Source.PDF)) + len(store.facts(COMPANY, source=Source.PDF,
                                                                          interim=True)) == 4


def test_two_refused_figures_of_no_report_are_both_kept_and_neither_reads_as_zero(tmp_path):
    """A line left out would read as not tagged, an assumed zero: both are kept, apart by a document of
    their own kind, and both stay a gap."""
    from valor.calc import Grid
    facts = [_refused(False), _refused(True)]  # no figure of either period was read in a report
    out, notes = importer._distinct(facts)
    assert notes == [] and len(out) == 2
    assert {Flag.INTERIM in f.flags: f.document for f in out} == {False: "refused:annual",
                                                                    True: "refused:interim"}
    assert all(f.value is None and f.reason == "component_unmapped" for f in out)
    assert importer._distinct([_refused(False)]) == ([_refused(False)], [])
    store = Store(tmp_path / "s.sqlite")
    from valor.store import Company
    store.upsert_company(Company(COMPANY, "Acme"))
    store.replace_facts(COMPANY, Source.PDF, out)
    annual = store.facts(COMPANY, source=Source.PDF)
    assert len(annual) + len(store.facts(COMPANY, source=Source.PDF, interim=True)) == 2
    read = replace(_refused(False), line_item="total_assets", value=Decimal(1), status=Status.PDF_SINGLE,
                   reason=None, document="r2")  # the year has figures
    assert Grid([*annual, read], chart=CHART).opt("total_liabilities", 2024).value is None
    assert Grid([read], chart=CHART).opt("total_liabilities", 2024).value == 0  # what leaving it out reads


# ---- the sign of a label override (final review, finding 3) ---------------------------------------

SIGN_RANGE = ["--from", "2023-01-01", "--to", "2024-12-31", "--reason", "the page prints the line so"]


@pytest.mark.parametrize(("standard", "line"), [("us-gaap", "other_investing"), ("ifrs-full", "capex_ppe")])
def test_a_label_override_without_sign_takes_the_printed_sign_never_the_xbrl_default(
        capsys, tmp_path, standard, line):
    """The XBRL mapping's default sign turns a concept's value into the chart's (-1 for us-gaap
    ``other_investing`` and IFRS ``capex_ppe``); a printed label is read as printed, already signed by
    its brackets, so its default sign is 1."""
    imported(capsys, tmp_path, 2024, company={"standard": standard})
    code, created = run(capsys, tmp_path, "override", COMPANY, "Other investing activities", line,
                        *SIGN_RANGE)
    assert code == 0, created
    assert created["key_kind"] == "label" and created["sign"] == 1, created
    code, explicit = run(capsys, tmp_path, "override", COMPANY, "Purchases of equipment", line,
                         *SIGN_RANGE, "--sign", "-1")
    assert code == 0 and explicit["sign"] == -1, explicit


def test_a_concept_key_with_stray_spaces_takes_the_concept_default_sign(capsys, tmp_path):
    """Final re-review, M-1: the key is stored stripped, as a concept, so its default sign is decided on
    the stripped key: a trailing space from a copy and paste must not give a concept the label's 1."""
    imported(capsys, tmp_path, 2024, company={"standard": "us-gaap"})
    code, clean = run(capsys, tmp_path, "override", COMPANY,
                      "us-gaap:PaymentsForProceedsFromOtherInvestingActivities", "other_investing",
                      *SIGN_RANGE)
    assert code == 0 and (clean["key_kind"], clean["sign"]) == ("concept", -1), clean
    code, spaced = run(capsys, tmp_path, "override", COMPANY, " us-gaap:OtherPaymentsToAcquireBusinesses ",
                       "other_investing", *SIGN_RANGE)
    assert code == 0, spaced
    assert (spaced["key_kind"], spaced["key"], spaced["sign"]) == (
        "concept", "us-gaap:OtherPaymentsToAcquireBusinesses", -1), spaced


# ---- final review, A5: the pages a header or a candidate cites are pages of the PDF ----------------


@pytest.mark.parametrize("field", ["scale_note_page", "currency_change_page"])
def test_a_header_citing_a_page_past_the_end_of_the_pdf_is_refused_before_anything_is_stored(
        capsys, tmp_path, field):
    code, err = run(capsys, tmp_path, "pdf-import", ISIN, str(report(tmp_path, 2024, **{field: 99})))
    assert (code, err.get("error")) == (1, "candidates_invalid")
    assert field in err["message"] and "99" in err["message"]
    assert store_of(tmp_path).companies() == []
    out = imported(capsys, tmp_path, 2024, **{field: 4})  # a page of the PDF: imported as before
    assert out["read"] > 0


def test_a_candidate_citing_a_restatement_page_past_the_end_of_the_pdf_is_quarantined_as_page(
        capsys, tmp_path):
    path = report(tmp_path, 2024)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["candidates"][0]["restatement_page"] = 99
    data["candidates"][1]["restatement_page"] = 3
    path.write_text(json.dumps(data), encoding="utf-8")
    code, out = run(capsys, tmp_path, "pdf-import", ISIN, str(path))
    assert code == 0, out
    pages = [q for q in out["quarantine"] if q["check"] == "page"]
    assert [q["cid"] for q in pages] == [data["candidates"][0]["id"]] and "99" in pages[0]["why"]


# ---- a prospectus numbers its financial statements F-1, F-2, ... ----------------------------------------


def prospectus_pages(year, footers):
    """Acme's report with the foot of each statement page (income, balance, cash flow) as ``footers`` says."""
    statements = acme_statements(year)
    pages = [Page("Acme Holdings prospectus", (), years=None, note="Admission prospectus.")]
    for (statement, _), footer in zip(ACME_PDF_PAGES.items(), footers, strict=True):
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=footer, years=(year, year - 1)))
    return pages


def cited(*printed):
    return {name: {"printed_page": page, "pdf_page": pdf_page}
            for (name, pdf_page), page in zip(ACME_PDF_PAGES.items(), printed, strict=True)}


def page_refusals(out):
    return {q["cid"]: q["why"] for q in out["quarantine"] if q["check"] == "page"}


def test_a_prospectus_cited_by_its_f_pages_passes_the_page_check(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, pages=prospectus_pages(2024, ("F-1", "F-2", "F-3")),
                   statements=cited("F-1", "F-2", "F-3"))
    assert page_refusals(out) == {}
    lines = {f.line_item for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF) if f.value is not None}
    assert "revenue" in lines and "total_assets" in lines


def test_an_f_page_cited_as_the_plain_page_is_refused(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, pages=prospectus_pages(2024, ("F-1", "F-2", "F-3")),
                   statements=cited(1, 2, 3))
    refusals = page_refusals(out)
    assert refusals and all("prints F-" in why for why in refusals.values())
    assert "revenue" not in {f.line_item for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
                             if f.value is not None}


def test_a_plain_page_cited_as_an_f_page_is_refused(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024, pages=prospectus_pages(2024, ("1", "2", "3")),
                   statements=cited("F-1", "F-2", "F-3"))
    assert page_refusals(out)
    assert "revenue" not in {f.line_item for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF)
                             if f.value is not None}


def test_an_f_12_citation_matches_only_the_page_that_prints_f_12(capsys, tmp_path):
    # the income statement is on a page that prints plain 12 (the main document's); F-12 is printed on
    # the balance sheet's page: citing F-12 for the income statement is refused, for the balance it passes
    out = imported(capsys, tmp_path, 2024, pages=prospectus_pages(2024, ("12", "F-12", "F-13")),
                   statements=cited("F-12", "F-12", "F-13"))
    income = {q["cid"] for q in out["quarantine"] if q["check"] == "page"}
    assert len(income) == 2 * len(acme_statements(2024)["income"])
    lines = {f.line_item for f in store_of(tmp_path).facts(COMPANY, source=Source.PDF) if f.value is not None}
    assert "revenue" not in lines and "total_assets" in lines


def test_the_answer_says_how_to_map_a_label_no_line_names(capsys, tmp_path):
    out = imported(capsys, tmp_path, 2024)
    assert out["next"].startswith("a label of label_not_mapped that no line names: ")
    assert (f'`valor override {COMPANY} "<label>" <line_item> --from 2023-12-31 --to 2024-12-31 '
            '--reason "<why>"`. Then `valor pdf-recheck ' + COMPANY + "`") in out["next"]
    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert again["next"] == out["next"]


def test_an_answer_with_every_label_mapped_says_nothing_more(capsys, tmp_path, monkeypatch):
    every = table(more={"Share capital": "other_current_assets", "Retained earnings": "provisions",
                        "Cash at beginning of the year": "cff"})
    monkeypatch.setattr(importer, "label_table", lambda chart: every)
    out = imported(capsys, tmp_path, 2024)
    assert out["label_not_mapped"] == [] and "next" not in out


def marked(*labels, more=None) -> LabelTable:
    """The table of the tests with ``labels`` marked for the company as no line of the chart."""
    rows = ['version = "marked"']
    for label, line in {**ACME_LINE, **EXTRA, **(more or {})}.items():
        if label not in labels:
            sign = -1 if label in PRINTED_NEGATIVE else 1
            rows.append(f'[[label]]\nlabel = "{label}"\nlanguage = "en"\nline = "{line}"\nsign = {sign}')
    rows += [f'[[label]]\nlabel = "{label}"\nlanguage = "en"\ncompany = "{COMPANY}"\nunmapped = true'
             for label in labels]
    return LabelTable.load(CHART, text="\n".join(rows))


def test_the_answer_gives_no_command_for_a_label_marked_as_no_line(capsys, tmp_path, monkeypatch):
    every = marked("Operating expenses", more={"Share capital": "other_current_assets",
                                               "Retained earnings": "provisions",
                                               "Cash at beginning of the year": "cff"})
    monkeypatch.setattr(importer, "label_table", lambda chart: every)
    out = imported(capsys, tmp_path, 2024)
    assert {e["label"] for e in out["label_not_mapped"]} == {"Operating expenses"}
    assert "valor override" not in out["next"]
    assert "«Operating expenses»" in out["next"] and "marked" in out["next"]
    assert any("marked for this company as no line" in q["why"] for q in out["quarantine"])
    code, again = run(capsys, tmp_path, "pdf-recheck", COMPANY)
    assert again["next"] == out["next"]


def test_the_command_is_for_the_labels_that_are_not_marked(capsys, tmp_path, monkeypatch):
    held = marked("Operating expenses")
    monkeypatch.setattr(importer, "label_table", lambda chart: held)
    said = imported(capsys, tmp_path, 2024)["next"]
    assert "valor override" in said and "«Operating expenses»" in said and "marked" in said
    assert "«Share capital»" not in said


def test_the_answer_says_the_sign_of_a_cost_and_to_take_an_override_off_first(capsys, tmp_path):
    said = imported(capsys, tmp_path, 2024)["next"]
    assert "`--sign -1`" in said and "brackets" in said
    assert "`valor override remove <id>`" in said and "first" in said


def unmapped_row(label, end, *, marked=False):
    return {"report_id": "r", "label": label, "end": end, "marked": marked}


def how(*rows):
    header = {"period_end": "2024-12-31", "comparative_end": "2023-12-31"}
    return importer._how_to_map(COMPANY, [SimpleNamespace(report_id="r", header=header)], list(rows),
                                {"r"}).get("next", "")


def test_the_mark_of_no_line_is_of_its_dates(capsys):
    said = how(unmapped_row("Debt", "2023-12-31", marked=True), unmapped_row("Debt", "2024-12-31"))
    assert 'valor override ' + COMPANY + ' "Debt" <line_item> --from 2024-12-31 --to 2024-12-31' in said
    assert '"<label>"' not in said


def test_no_command_when_the_dates_of_a_row_are_those_of_a_marked_one(capsys):
    """An override names no statement: it would reach the marked row too."""
    said = how(unmapped_row("Debt", "2024-12-31", marked=True), unmapped_row("Debt", "2024-12-31"))
    assert "valor override" not in said and "statement" in said


def test_no_command_over_dates_that_would_cover_a_marked_year(capsys):
    said = how(unmapped_row("Debt", "2023-12-31", marked=True), unmapped_row("Debt", "2022-12-31"),
               unmapped_row("Debt", "2024-12-31"))
    assert "valor override" not in said


def test_the_other_labels_keep_their_command(capsys):
    said = how(unmapped_row("Debt", "2024-12-31", marked=True), unmapped_row("Levy", "2024-12-31"))
    assert '"<label>" <line_item> --from 2023-12-31 --to 2024-12-31' in said and "«Debt»" in said


def test_the_rows_of_the_summary_carry_their_dates(capsys, tmp_path, monkeypatch):
    held = marked("Operating expenses")
    monkeypatch.setattr(importer, "label_table", lambda chart: held)
    seen = []
    real = importer._how_to_map
    monkeypatch.setattr(importer, "_how_to_map",
                        lambda *args: (seen.extend(args[2]), real(*args))[1])
    imported(capsys, tmp_path, 2024)
    assert {(r["label"], r["end"], r["marked"]) for r in seen if r["label"] == "Operating expenses"} == {
        ("Operating expenses", "2024-12-31", True), ("Operating expenses", "2023-12-31", True)}
