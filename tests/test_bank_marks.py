"""What is said of a document (printed by us, the parent's accounts, replaced) by every figure recorded
from it."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pymupdf
import pytest
from pdf_support import Page, make_pdf

from valor import docmarks, printed, report
from valor.calc import Grid
from valor.metrics import blocks
from valor.model import Fact, Source, Status
from valor.pdf import register
from valor.realestate import Kind
from valor.store import Company, Store

LEI = "lei:959800TEST0000000000"
QUOTE = "Gross income of the year 2,237,092"
GROUP = "These figures are those of the consolidated group"
PAGES = [Page(title="Accounts", years=None, note="Invented.",
              rows=(("Gross income of the year", "2,237,092", None), (GROUP, None, None),
                    ("The accounts of the year were drawn up by the board and audited", None, None)))]
def facts():
    return [Fact(LEI, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(1))
            for y in (2024, 2025)]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", PAGES)


def add(store, pdf, **changes):
    args = dict(company_id=LEI, measure="gross_income", fiscal_year=2025, pdf=pdf, quotes=[QUOTE],
                reason="printed in the accounts", facts=facts(), today=date(2026, 12, 27),
                reporting_currency="EUR", value="2237092", scale="thousands", page=1, kind="bank",
                qualifiers={"perimeter": "group"})
    return printed.add_printed_measure(store, **(args | changes))


def test_a_figure_of_a_parent_only_document_needs_the_passage_of_the_group(store, pdf):
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.PARENT_ONLY)
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, pdf)
    assert caught.value.code == "printed_measure_no_group_passage"
    assert printed.printed_measures_for(store, LEI) == []
    created = add(store, pdf, group_quote=GROUP, group_page=1)
    assert created.marks == ("parent_only",) and GROUP in created.quotes


def test_a_passage_that_is_not_on_its_page_is_refused(store, pdf):
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.PARENT_ONLY)
    with pytest.raises(printed.PrintedMeasureError):
        add(store, pdf, group_quote="These figures are those of the whole group of companies", group_page=1)


def test_a_mark_said_after_the_figure_was_recorded_is_read_with_it(store, pdf):
    add(store, pdf)
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.REPLACED)
    held = printed.printed_measures_for(store, LEI)[0]
    assert held.marks == ("replaced",) and held.as_entry()["marks"] == ["replaced"]


def test_a_pdf_we_printed_marks_its_figures(store, pdf, tmp_path):
    marked = tmp_path / "printed.pdf"
    with pymupdf.open(pdf) as doc:
        doc.set_metadata({"keywords": register.MARK})
        doc.save(marked)
    assert add(store, marked).marks == ("register_page",)


def test_the_marks_are_printed_under_the_figure_in_plain_words():
    notes = report.document_notes({"marks": ["register_page", "parent_only", "replaced"]})
    assert notes == ["leída en una copia en PDF hecha por nosotros de la página del registro",
                     "leída en las cuentas de la matriz",
                     "leída en una versión del documento que después se corrigió"]
    proven = report.document_notes({"marks": ["parent_only"], "group_page": 1})
    assert proven == ["cifra del grupo impresa en las cuentas de la matriz"]


def figure(store):
    entries = {2025: {"gross_income": printed.printed_measures_for(store, LEI)[0].as_entry()}}
    bank = Kind(kind="bank", also=None, candidate=None, evidence={}, set_by_hand=None)
    g = Grid(facts(), kind=bank, printed=entries)
    return blocks.recorded(g, "gross_income", 2025, "not_recorded")


def test_a_group_figure_recorded_before_the_parents_mark_is_not_used(store, pdf):
    created = add(store, pdf)
    assert figure(store).value == Decimal("2237092000")
    digest = printed.sha256_file(pdf)
    docmarks.add_mark(store, digest, docmarks.PARENT_ONLY)
    got = figure(store)
    assert (got.value, got.reason) == (None, "record_of_parent_document"), got
    assert [r["id"] for r in docmarks.unproven(store, digest)] == [created.id]
    printed.remove_printed_measure(store, LEI, created.id)
    assert docmarks.unproven(store, digest) == []
    again = add(store, pdf, group_quote=GROUP, group_page=1)
    assert figure(store).value == Decimal("2237092000") and again.group_page == 1
    assert docmarks.unproven(store, digest) == []


def test_the_address_of_a_printed_page_is_that_of_what_is_recorded_from_it(store, pdf, tmp_path):
    digest = printed.sha256_file(pdf)
    docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE, "https://register.example/doc?e=1")
    docmarks.add_mark(store, digest, docmarks.REGISTER_PAGE, "https://register.example/other")
    add(store, pdf, folder=tmp_path / "docs")
    assert [d.detail["url"] for d in store.documents(LEI)] == ["https://register.example/doc?e=1"]


# ---- the review of task 7 ----------

# a general company records no figure of a bank: its total debt, read on the same line
GENERAL = dict(kind="general", qualifiers={}, measure="total_debt")


def mark_parent(store, pdf):
    digest = printed.sha256_file(pdf)
    docmarks.add_mark(store, digest, docmarks.PARENT_ONLY)
    return digest


def refused(store, pdf, **changes):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, pdf, **changes)
    assert printed.printed_measures_for(store, LEI) == []
    return caught.value.code


def test_every_kind_asks_for_the_groups_passage_in_a_parents_document(store, pdf):
    mark_parent(store, pdf)
    assert refused(store, pdf, **GENERAL) == "printed_measure_no_group_passage"
    assert add(store, pdf, group_quote=GROUP, group_page=1, **GENERAL).group_page == 1


def test_a_general_companys_figure_recorded_before_the_mark_is_not_used(store, pdf):
    created = add(store, pdf, **GENERAL)
    digest = mark_parent(store, pdf)
    assert [r["id"] for r in docmarks.unproven(store, digest)] == [created.id]
    entry = printed.printed_measures_for(store, LEI)[0].as_entry()
    g = Grid(facts(), printed={2025: {"total_debt": entry}})
    got = blocks.recorded(g, "total_debt", 2025, "not_recorded")
    assert (got.value, got.reason) == (None, "record_of_parent_document"), got


def test_only_the_records_of_the_document_marked_are_unproven(store, pdf, tmp_path):
    other = make_pdf(tmp_path / "other.pdf", [Page(title="Other", years=None, note="Invented.",
                                                   rows=PAGES[0].rows)])
    one = add(store, pdf)
    add(store, other, measure="net_interest_income")
    digest = mark_parent(store, pdf)
    assert [r["id"] for r in docmarks.unproven(store, digest)] == [one.id]
    assert [r["id"] for r in docmarks.records_of(store, digest)] == [one.id]


@pytest.mark.parametrize("passage", [QUOTE, "Gross income of the year",
                                     "The accounts of the year were drawn up by the board and audited"],
                         ids=["the-figure", "part-of-the-figure", "says-nothing-of-a-group"])
def test_a_passage_that_does_not_say_it_is_the_groups_is_refused(store, pdf, passage):
    mark_parent(store, pdf)
    assert refused(store, pdf, group_quote=passage, group_page=1) == "printed_measure_no_group_passage"


@pytest.mark.parametrize("word", ["Grupo", "grupos", "Group", "consolidadas"])
def test_the_words_that_say_group(word):
    assert printed.says_group(f"Las cifras son de las {word} sociedades")


def test_the_refusal_offers_only_words_that_pass(store, pdf):
    mark_parent(store, pdf)
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, pdf, group_quote=QUOTE, group_page=1)
    assert "subsidiari" not in str(caught.value) and "dependientes" not in str(caught.value)
    assert printed.GROUP_WORDS in str(caught.value)


@pytest.mark.parametrize("half", [{"group_quote": GROUP}, {"group_page": 1}], ids=["no-page", "no-quote"])
def test_the_groups_passage_and_its_page_go_together(store, pdf, half):
    assert refused(store, pdf, **half) == "usage"


def test_the_address_the_user_gives_beats_that_of_the_printed_page(store, pdf, tmp_path):
    docmarks.add_mark(store, printed.sha256_file(pdf), docmarks.REGISTER_PAGE,
                      "https://register.example/doc?e=1")
    add(store, pdf, folder=tmp_path / "docs", url="https://register.example/mine")
    assert [d.detail["url"] for d in store.documents(LEI)] == ["https://register.example/mine"]


def test_a_mark_removed_is_kept_with_its_date(store, pdf):
    digest = mark_parent(store, pdf)
    assert docmarks.remove_mark(store, digest, docmarks.PARENT_ONLY) is not None
    assert docmarks.marks_of(store, digest) == ()
    assert docmarks.remove_mark(store, digest, docmarks.PARENT_ONLY) is None
    docmarks.add_mark(store, digest, docmarks.PARENT_ONLY)
    assert docmarks.marks_of(store, digest) == ("parent_only",)
    rows = store.conn.execute("SELECT removed_at FROM document_mark WHERE pdf_sha256 = ? ORDER BY rowid",
                              (digest,)).fetchall()
    assert [r[0] is None for r in rows] == [False, True]


def test_the_figures_own_quotation_is_no_passage_even_if_it_names_the_group(store, tmp_path):
    line = "Gross income of the group 2,237,092"
    rows = (("Gross income of the group", "2,237,092", None), *PAGES[0].rows[1:])
    own = make_pdf(tmp_path / "group.pdf", [Page(title="Accounts", years=None, note="Invented.", rows=rows)])
    mark_parent(store, own)
    assert refused(store, own, quotes=[line], group_quote=line,
                   group_page=1) == "printed_measure_no_group_passage"


BONDS = ["Loans and debt securities", "Loans, advances and bonds", "Finanziamenti e titoli",
         "Préstamos y valores representativos de deuda", "Forderungen und Schuldverschreibungen",
         "Prêts et titres de créance", "Loans net of impairment and debt securities",
         "Préstamos y valores de deuda", "Créditos y renta fija", "Loans and debt instruments",
         "Kredite und Anleihen", "Prêts et obligations", "Loans without guarantee and bonds",
         "Loans and bonds issued by public administrations"]
NO_BONDS = ["Loans to customers net of bonds", "Loans excluding debt securities",
            "Préstamos sin valores representativos de deuda", "Crediti al netto dei titoli",
            "Forderungen ohne Schuldverschreibungen", "Prêts hors titres de créance",
            "Loans without the debt securities", "Loans and advances to customers",
            "Loans excluding reverse repos and debt securities",
            "Loans excluding reverse repurchase agreements, credit institutions and bonds",
            "La cartera de préstamos no incluye valores representativos de deuda",
            "Préstamos sin incluir adquisiciones temporales de activos ni renta fija",
            "Loans funding the covered bonds issued", "Préstamos y cédulas, bonos emitidos",
            "Loans net of their credit obligations", "Loans under the obligations of the borrower"]


@pytest.mark.parametrize("words", BONDS)
def test_words_that_name_debt_securities(words):
    assert printed.names_debt_securities([words])


@pytest.mark.parametrize("words", NO_BONDS)
def test_words_that_leave_them_out(words):
    assert not printed.names_debt_securities([words])


def test_loans_with_bonds_are_not_recorded(store, tmp_path):
    line = "Loans and debt securities to customers 80,675,874"
    rows = (("Loans and debt securities to customers", "80,675,874", None), *PAGES[0].rows[1:])
    pdf = make_pdf(tmp_path / "bonds.pdf", [Page(title="Accounts", years=None, note="Invented.", rows=rows)])
    assert refused(store, pdf, measure="customer_loans", quotes=[line],
                   value="80675874") == "printed_measure_loans_with_bonds"
