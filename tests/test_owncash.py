import json
import sqlite3
from datetime import date
from decimal import Decimal
from pathlib import Path

import pymupdf
import pytest
from pdf_support import Page, make_pdf

from valor import owncash
from valor.documents import normalise_for_match
from valor.model import Fact, Source, Status
from valor.owncash import (
    OwnCashError,
    add_own_cash,
    own_cash_for,
    printed_values,
    remove_own_cash,
    with_own_cash,
)
from valor.pdf.text import Row, Word
from valor.store import Company, Store, StoreError

LEI = "lei:213800TESTPLUXEE0001"
TODAY = date(2026, 11, 19)
PAGE = Page(
    title="Cash and cash equivalents",
    years=(2026, 2025),
    note="Amounts in millions of euros, as presented in the consolidated statement of financial position.",
    rows=(("Own cash excluding restricted cash for clients", "548", "512"),
          ("Restricted cash related to the float", "922", "854"),
          ("Cash held at the registrar and agents", "1,548", "1,401"),
          ("Average balance of the year", "548.3", "500.1")))
GOOD = dict(fiscal_year=2026, amount="548", scale="millions", page=1,
            quotes=["Own cash excluding restricted cash for clients 548"],
            reason="the company states its own cash apart from the cash held for its clients")


def facts(**over):
    lines = {"client_funds_assets": "922000000", "cash": "1306000000", "st_debt": "137000000",
             "lt_debt": "1089000000"} | over
    return [Fact(LEI, line, 2026, "2026-08-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in lines.items() if v is not None]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Pluxee N.V.", ticker="PLX"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", [PAGE])


def add(store, pdf, facts_=None, **changes):
    return add_own_cash(store, company_id=LEI, pdf=pdf, facts=facts_ or facts(), today=TODAY,
                        **(GOOD | changes))


def test_an_own_cash_read_on_a_page_is_recorded_in_currency_units(store, pdf):
    row = add(store, pdf)
    assert row.amount == Decimal("548000000") and row.printed == "548" and row.scale == "millions"
    assert row.active and own_cash_for(store, LEI) == [row]
    assert row.reference == {"liquid": "1306000000", "exceeds_liquid": False}
    assert row.as_entry()["amount"] == "548000000"


@pytest.mark.parametrize("text, wanted, found", [
    ("Own cash 548 million", "548", True),
    ("Own cash 1,548 million", "548", False),         # inside a larger figure
    ("Own cash 1,548 million", "1548", True),         # a comma of thousands
    ("Own cash 1,548 million", "1.548", True),        # or a decimal comma: both are literal readings
    ("Own cash 548.3 million", "548", False),         # a decimal tail
    ("Own cash 548.3 million", "548.3", True),
    ("Own cash 1 548 million", "548", False),         # a plain space between digits is not read
    ("Own cash 1 548 million", "1", False),
    ("Own cash 1.234.567 million", "1234567", True),  # dots of thousands
    ("Own cash 1.234,5 million", "1234.5", True),     # European decimals
    ("Own cash 1.234,5 million", "1234", False),
    ("Own cash 2026-548 million", "548", False),      # glued to a hyphen
    ("Own cash ab548 million", "548", False),         # glued to a letter
    ("Own cash 548m", "548", True),                   # a unit glued after it is fine
    ("Own cash 0.5 billion", "0.5", True),
    ("Own cash 12,34 million", "1234", False),        # two digits after a comma are decimals, not thousands
    ("Own cash 1,234,567 million", "1234567", True),
    ("Own cash 1,234,567 million", "1234.567", False),  # several commas are thousands only
    ("Own cash 1.234,567 million", "1234.567", True),
    ("Own cash 1.234,567 million", "1234567", False),   # a decimal comma after dots of thousands
    ("Own cash 1'548 million", "1548", True),
    ("Own cash 1'548 million", "548", False),
    ("Own cash 1\u00a0548 million", "548", False),       # a no-break space is a separator of thousands
    ("Own cash 1\u00a0548 million", "1548", True),
    ("Own cash 1\u2009548 million", "548", False),       # so is a thin space
    ("Own cash 1\u2009548 million", "1548", True),
    ("Own cash 0.548 billion", "548", False),           # a leading zero is a decimal, not thousands
    ("Own cash 0.548 billion", "0.548", True),
    ("Own cash 0,548 billion", "548", False),
    ("Own cash 00,548 billion", "548", False),
    ("Own cash 1  548 million", "548", False),          # two plain spaces fold into one: still a cut
    ("Own cash 1\t548 million", "548", False),
    ("Own cash 1\r548 million", "548", False),
    ("Own cash 1\f548 million", "548", False),
    ("Own cash 1\v548 million", "548", False),
    ("Own cash 1\u2007548 million", "548", False),      # a figure space
    ("Own cash 1\u202f548 million", "548", False),      # a narrow no-break space
    ("Own cash 1\u202f548 million", "1548", True),
    ("Own cash 1\u2007548 million", "1548", True),
    ("Own cash .548 million", "548", False),            # a separator before a run glues it
    ("Own cash '548 million", "548", False),
    ("Own cash 1,548 600 million", "1", False),         # a run cut by a plain space is no run at all
    ("Own cash 1.234'567,89 million", "1234567.89", False),  # two kinds of thousands marks
    ("Own cash 12,34,567.5 million", "1234567.5", False),    # a head that is not groups of three
    ("Own cash 1234,567 million", "1234567", False),    # a first group of four digits
    ("Own cash 1.5 million", "1.5", True),
    ("Own cash 1,5 million", "1.5", True),
    ("Own cash 12,345.67 million", "12345.67", True),
    ("Own cash 12,345.67 million", "12345", False),
    ("Own cash 1.234.567,89 million", "1234567.89", True),
    ("Own cash 1.234.567,89 million", "1234567", False),
    ("Own cash 12.345,67,8 million", "12345.678", False),
    ("Own cash 1\n548 million", "548", False),
    ("Own cash 1\u2019548 million", "548", False),       # a typographic apostrophe is the apostrophe
    ("Own cash 1\u2019548 million", "1548", True),
    ("Own cash \u2212548 million", "548", False),        # a true minus glues like the hyphen
    ("Own cash 2025\u2013548 million", "548", False),    # an en dash glues like the hyphen
])
def test_the_amount_must_be_a_whole_token(text, wanted, found):
    assert (Decimal(wanted) in printed_values(text)) is found


def test_the_whole_token_rule_through_the_command_function(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount="548", quotes=["Cash held at the registrar and agents 1,548"])
    assert caught.value.code == "own_cash_amount_not_quoted"
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount="548", quotes=["Average balance of the year 548.3"])
    assert caught.value.code == "own_cash_amount_not_quoted"


@pytest.mark.parametrize("changes, code", [
    ({"quotes": ["Own cash excluding restricted cash for clients 549"]}, "own_cash_quote_not_on_page"),
    ({"quotes": []}, "usage"),
    ({"quotes": ["a b c 1", "a b c 2", "a b c 3", "a b c 4"]}, "usage"),
    ({"quotes": ["Own cash ... clients 548"]}, "usage"),
    ({"quotes": ["Own 548"]}, "usage"),
    ({"quotes": ["Own cash 548"]}, "usage"),            # two words of text are not three
    ({"fiscal_year": 1899}, "usage"),
    ({"amount": "\u0665\u0664\u0668"}, "usage"),       # Arabic-Indic digits are not ASCII digits
    ({"reason": "   "}, "usage"),
    ({"page": 0}, "usage"),
    ({"scale": "lakhs"}, "usage"),
    ({"amount": "5,48"}, "usage"),
    ({"amount": "0"}, "usage"),
    ({"amount": "0.0000001"}, "usage"),
    ({"fiscal_year": 2020}, "own_cash_year_not_stored"),
    ({"page": 9}, "own_cash_pdf_unreadable"),
])
def test_a_refused_own_cash_leaves_nothing_behind(store, pdf, tmp_path, changes, code):
    folder = tmp_path / "docs"
    folder.mkdir()
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=folder, **changes)
    assert caught.value.code == code
    assert own_cash_for(store, LEI, include_removed=True) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert list(folder.iterdir()) == []


def test_a_company_without_client_funds_that_year_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, facts(client_funds_assets=None))
    assert caught.value.code == "own_cash_no_client_funds"


def test_an_unknown_company_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add_own_cash(store, company_id="lei:nobody", pdf=pdf, facts=facts(), today=TODAY, **GOOD)
    assert caught.value.code == "own_cash_unknown_company"


def test_a_page_with_no_text_layer_is_refused(store, tmp_path):
    scan = make_pdf(tmp_path / "scan.pdf", [Page(title="x", rows=PAGE.rows, text_layer=False)])
    with pytest.raises(OwnCashError) as caught:
        add(store, scan)
    assert caught.value.code == "own_cash_no_text_layer"


def test_a_second_own_cash_for_the_same_year_is_refused_until_the_first_is_removed(store, pdf):
    first = add(store, pdf)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf)
    assert caught.value.code == "own_cash_exists"
    removed = remove_own_cash(store, LEI, first.id)
    assert not removed.active and removed.removed_at is not None
    second = add(store, pdf)
    assert second.id != first.id and own_cash_for(store, LEI) == [second]


def test_a_second_own_cash_with_a_url_writes_neither_a_document_nor_a_file(store, pdf, tmp_path, monkeypatch):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf)

    built = []
    monkeypatch.setattr(owncash, "_document", lambda *args: built.append(args))
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    assert caught.value.code == "own_cash_exists"
    assert built == []  # the document is not even built before the own cash in force is refused
    assert list(folder.iterdir()) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0


def test_an_amount_above_the_cash_the_ev_subtracts_is_accepted_and_flagged(store, pdf):
    row = add(store, pdf, facts(cash="500000000"))
    assert row.reference == {"liquid": "500000000", "exceeds_liquid": True}


def test_an_amount_equal_to_that_cash_is_not_above_it(store, pdf):
    assert add(store, pdf, facts(cash="548000000")).reference["exceeds_liquid"] is False


def test_without_a_liquid_figure_for_the_year_there_is_no_comparison(store, pdf):
    row = add(store, pdf, facts(cash=None))
    assert row.reference == {"liquid": None, "exceeds_liquid": False}


def test_remove_needs_the_id_of_that_company(store, pdf):
    row = add(store, pdf)
    store.upsert_company(Company(company_id="lei:other", name="Other", ticker="OTH"))
    for company, ident in (("lei:other", row.id), (LEI, row.id + 99)):
        with pytest.raises(OwnCashError) as caught:
            remove_own_cash(store, company, ident)
        assert caught.value.code == "own_cash_not_found"
    remove_own_cash(store, LEI, row.id)
    with pytest.raises(OwnCashError) as caught:
        remove_own_cash(store, LEI, row.id)  # already removed
    assert caught.value.code == "own_cash_not_found"


def test_the_pdf_is_stored_as_a_document_with_its_address(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    report = {}
    row = add(store, pdf, url="https://example.com/r.pdf", published="2026-10-29", folder=folder,
              report=report)
    assert report == {"document": "stored"}
    stored = store.conn.execute("SELECT url, kind FROM document").fetchone()
    assert stored["url"] == f"pdf:{row.pdf_sha256}" and stored["kind"] == "pdf_report"


def test_a_pdf_already_stored_with_another_address_is_a_document_conflict(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    remove_own_cash(store, LEI, own_cash_for(store, LEI)[0].id)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/other.pdf", folder=folder)
    assert caught.value.code == "own_cash_document_conflict"


def test_a_url_without_a_folder_is_refused(store, pdf):
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf")
    assert caught.value.code == "own_cash_no_folder"


def test_with_own_cash_puts_each_year_in_the_company_detail(store, pdf):
    row = add(store, pdf)
    company = with_own_cash(store.company("PLX"), [row])
    assert company.detail["own_cash"] == {"2026": {
        "id": row.id, "amount": "548000000", "printed": "548", "scale": "millions",
        "pdf_sha256": row.pdf_sha256, "pdf_page": 1, "exceeds_liquid": False}}
    assert with_own_cash(store.company("PLX"), []).detail.get("own_cash") is None


def test_the_row_is_stored_with_its_quotes_as_json(store, pdf):
    add(store, pdf)
    raw = store.conn.execute("SELECT quotes, amount FROM own_cash").fetchone()
    assert json.loads(raw["quotes"]) == ["Own cash excluding restricted cash for clients 548"]
    assert raw["amount"] == "548000000"


def test_a_figure_in_parentheses_is_read_as_the_figure_by_decision():
    """Decided: prose parentheses cannot be told from a negative cell, so (548) reads as 548."""
    assert Decimal("548") in printed_values("Own cash (548) million")


# ---- the cut-figure guard on real PDFs (DejaVu draws the spaces the reportlab test font cannot) ----------

FONT = Path(owncash.__file__).parent / "data" / "fonts" / "DejaVuSans.ttf"
FILLER = "The consolidated statement of financial position of the group at the end of the year follows."


def font_pdf(path, lines):
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_font(fontname="dj", fontfile=str(FONT))
    page.insert_text((40, 60), FILLER, fontname="dj", fontsize=9)
    for n, line in enumerate(lines):
        page.insert_text((40, 90 + 20 * n), line, fontname="dj", fontsize=11)
    doc.save(str(path))
    doc.close()
    return path


@pytest.mark.parametrize("space", ["\u00a0", "\u202f", "\u2009", "\u2007"])
def test_a_quotation_that_cuts_a_figure_a_real_page_prints_in_groups_is_refused(store, tmp_path, space):
    pdf = font_pdf(tmp_path / "g.pdf", [
        f"Own cash excluding restricted cash for clients 548{space}123 million",
        "Own cash of the group is 548 million of euros"])
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=["Own cash excluding restricted cash for clients 548"])
    assert caught.value.code == "own_cash_amount_not_quoted"
    assert own_cash_for(store, LEI, include_removed=True) == []
    # the sentence elsewhere on the same page that prints the amount whole is fine
    row = add(store, pdf, quotes=["Own cash of the group is 548 million of euros"])
    assert row.amount == Decimal("548000000")


@pytest.mark.parametrize("space", ["\u00a0", "\u202f"])
def test_the_whole_grouped_figure_is_a_quotation_the_guard_accepts(store, tmp_path, space):
    pdf = font_pdf(tmp_path / "g.pdf",
                   [f"Own cash excluding restricted cash for clients 548{space}123 million"])
    row = add(store, pdf, amount="548123", scale="units",
              quotes=[f"Own cash excluding restricted cash for clients 548{space}123"])
    assert row.amount == Decimal("548123")


def test_a_quotation_that_starts_inside_a_grouped_figure_is_refused(store, tmp_path):
    pdf = font_pdf(tmp_path / "g.pdf", [
        "Own cash excluding restricted cash for clients 12\u202f548 million of euros",
        "Own cash of the group is 548 units"])
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=["Own cash of the group is 548 units", "548 million of euros"])
    assert caught.value.code == "own_cash_amount_not_quoted"


def test_two_words_of_running_prose_are_not_one_figure(store, tmp_path):
    pdf = font_pdf(tmp_path / "g.pdf", ["In the year 2026 548 customers joined the group",
                                        "Own cash of the group is 548 million of euros"])
    row = add(store, pdf, quotes=["Own cash of the group is 548 million of euros", "In the year 2026"])
    assert row.amount == Decimal("548000000")


def test_a_quotation_with_two_grouped_figures_is_accepted(store, tmp_path):
    pdf = font_pdf(tmp_path / "g.pdf", ["Own cash 548\u202f123 and restricted cash 600\u202f200 million"])
    row = add(store, pdf, amount="548123", scale="units",
              quotes=["Own cash 548\u202f123 and restricted cash 600\u202f200"])
    assert row.amount == Decimal("548123")


def _word(text, x0, x1):
    return Word(text, x0, x1, 0.0, 10.0)


def test_the_marking_joins_only_words_a_space_of_thousands_apart():
    row = Row(0.0, 10.0, (_word("clients", 0, 30), _word("548", 34, 50), _word("123", 53, 69),
                          _word("2026", 72, 92), _word("548", 95, 111),
                          _word("12", 200, 210), _word("345", 230, 250),   # a column away
                          _word("7", 251, 255), _word("1234", 256, 280),   # four digits after
                          _word("x", 281, 285)))
    marked = owncash._marked_page([row])
    assert marked == ("clients 548\u2063123 2026 548 12 345 7 1234 x")
    assert owncash._marked_page([row, row]).count("clients") == 2  # rows apart by a plain space
    touching = Row(0.0, 10.0, (_word("548", 0, 20), _word("123", 20, 40)))
    assert owncash._marked_page([touching]) == "548\u2063123"          # a gap of 0 is a space of nothing
    overlapping = Row(0.0, 10.0, (_word("548", 0, 20), _word("123", 19, 40)))
    assert owncash._marked_page([overlapping]) == "548 123"


def test_the_guard_matches_a_space_of_the_quotation_to_either_kind():
    marked = normalise_for_match("Own cash is 548\u2063123\u2063600\u2063200 million of euros")
    assert owncash._whole_figures("Own cash is 548 123 600 200", marked)
    assert not owncash._whole_figures("Own cash is 548", marked)
    assert not owncash._whole_figures("123 600 200 million", marked)
    assert not owncash._whole_figures("600 200 million", marked)
    plain = normalise_for_match("Own cash is 548 million and 600 200 units")
    assert owncash._whole_figures("Own cash is 548", plain)


# ---- amounts -------------------------------------------------------------------------------------------

def test_the_product_of_amount_and_scale_is_exact_whatever_its_digits(store, tmp_path):
    with pytest.raises(OwnCashError) as caught:
        add(store, make_pdf(tmp_path / "a.pdf", [PAGE]), amount="1.0000000000000000000000000001",
            scale="units")
    assert caught.value.code == "usage"
    big = "12345678901234567890123456789012"
    page = Page(title="Cash", years=(2026, 2025), note="Amounts in units.",
                rows=(("Own cash balance of the year", big, "1"), *PAGE.rows[1:4]))
    pdf = make_pdf(tmp_path / "big.pdf", [page])
    row = add(store, pdf, amount=big, scale="units", quotes=[f"Own cash balance of the year {big}"])
    assert row.amount == Decimal(big)
    assert store.conn.execute("SELECT amount FROM own_cash").fetchone()["amount"] == big


@pytest.mark.parametrize("amount, scale, stored", [("1.2", "millions", "1200000"),
                                                   ("548.0", "millions", "548000000"),
                                                   ("548", "units", "548")])
def test_the_amount_is_stored_and_shown_as_a_whole_number(store, tmp_path, amount, scale, stored):
    page = Page(title="Cash", years=(2026, 2025), note="Amounts.",
                rows=(("Own cash balance of the year", amount, "1"), *PAGE.rows[1:4]))
    row = add(store, make_pdf(tmp_path / "a.pdf", [page]), amount=amount, scale=scale,
              quotes=[f"Own cash balance of the year {amount}"])
    assert str(row.amount) == stored
    assert row.as_entry()["amount"] == stored
    assert with_own_cash(store.company("PLX"), [row]).detail["own_cash"]["2026"]["amount"] == stored


# ---- the rest of the surface ---------------------------------------------------------------------------

def test_as_entry_lists_every_key_the_run_file_reads(store, pdf):
    row = add(store, pdf)
    assert row.as_entry() == {
        "id": row.id, "fiscal_year": 2026, "amount": "548000000", "printed": "548", "scale": "millions",
        "pdf_sha256": row.pdf_sha256, "pdf_path": str(pdf.resolve()), "pdf_page": 1,
        "quotes": ["Own cash excluding restricted cash for clients 548"], "reason": GOOD["reason"],
        "cross_check": {"liquid": "1306000000", "exceeds_liquid": False}}


def test_with_own_cash_reports_an_amount_above_the_liquid_cash(store, pdf):
    row = add(store, pdf, facts(cash="500000000"))
    assert with_own_cash(store.company("PLX"), [row]).detail["own_cash"]["2026"]["exceeds_liquid"] is True


def test_the_secrets_of_the_address_stay_redacted_in_the_stored_document(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf?api_key=SECRETVALUE123", folder=folder)
    stored = store.conn.execute("SELECT detail FROM document").fetchone()["detail"]
    assert "SECRETVALUE123" not in stored and "r.pdf" in stored


def test_a_pdf_stored_before_with_the_same_address_is_reused(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    remove_own_cash(store, LEI, own_cash_for(store, LEI)[0].id)
    report = {}
    add(store, pdf, url="https://example.com/r.pdf", folder=folder, report=report)
    assert report == {"document": "already stored"}
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 1


def test_a_pdf_of_another_company_is_refused_unless_that_company_is_listed_as_ours(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    store.upsert_company(Company(company_id="lei:other", name="Other", ticker="OTH"))
    other = dict(company_id="lei:other", pdf=pdf, facts=facts(), today=TODAY, url="https://example.com/r.pdf",
                 folder=folder, **GOOD)
    with pytest.raises(OwnCashError) as caught:
        add_own_cash(store, **other)
    assert caught.value.code == "own_cash_pdf_of_another_company"
    report = {}
    try:
        add_own_cash(store, own_companies=(LEI,), report=report, **other)
        refused = None
    except OwnCashError as exc:
        refused = exc.code
    assert refused is None
    assert report == {"document": "already stored"}


# ---- nothing half-done after the document is written --------------------------------------------------

def _files(folder):
    return sorted(p.name for p in folder.iterdir())


def _nothing_left(store, folder):
    assert own_cash_for(store, LEI, include_removed=True) == []
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert _files(folder) == []


@pytest.fixture
def docs(tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    return folder


def test_a_text_layer_that_fails_after_the_copy_leaves_no_file(store, pdf, docs, monkeypatch):
    import valor.pdf.importer as importer

    def broken(_pdf):
        raise owncash.pdf_text.TextError("pdf_unreadable", "cannot read")

    monkeypatch.setattr(importer, "_text_layer", broken)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert caught.value.code == "own_cash_pdf_unreadable"
    _nothing_left(store, docs)


def test_a_copy_that_changes_while_it_is_made_is_a_refused_pdf_not_a_crash(store, pdf, docs, monkeypatch):
    import valor.pdf.importer as importer

    def changed(*_):
        raise importer.PdfImportError("pdf_hash_differs", "changed while it was being copied")

    monkeypatch.setattr(importer, "_keep", changed)
    with pytest.raises(Exception) as caught:  # noqa: B017 (whatever escapes, it must be the module's error)
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert type(caught.value) is OwnCashError and caught.value.code == "own_cash_pdf_unreadable"
    _nothing_left(store, docs)


def test_a_race_that_inserts_the_row_first_leaves_neither_document_nor_files(store, pdf, docs, monkeypatch):
    real = owncash._cross_check

    def racing(*args, **kwargs):
        monkeypatch.setattr(owncash, "_cross_check", real)
        add(store, pdf)  # another command records the same own cash between the check and the write
        store.conn.commit()
        return real(*args, **kwargs)

    monkeypatch.setattr(owncash, "_cross_check", racing)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert caught.value.code == "own_cash_exists"
    assert store.conn.execute("SELECT count(*) FROM document").fetchone()[0] == 0
    assert _files(docs) == []


def test_a_store_that_fails_in_the_transaction_leaves_no_file(store, pdf, docs, monkeypatch):
    def locked(_document):
        raise sqlite3.OperationalError("database is locked")

    monkeypatch.setattr(store, "upsert_document", locked)
    with pytest.raises(StoreError):
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    _nothing_left(store, docs)


def test_a_file_that_was_there_before_is_not_deleted_by_a_failure(store, pdf, docs, monkeypatch):
    import valor.pdf.importer as importer
    from valor.runfile import sha256_file

    kept = docs / f"{sha256_file(pdf)}.pdf"
    kept.write_bytes(pdf.read_bytes())
    monkeypatch.setattr(importer, "_text_layer", lambda _p: (_ for _ in ()).throw(
        owncash.pdf_text.TextError("pdf_unreadable", "cannot read")))
    with pytest.raises(OwnCashError):
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert _files(docs) == [kept.name]


# ---- fix round 2 -----------------------------------------------------------------------------------------

GROUP_CHARS = ["\u00a0", *map(chr, range(0x2000, 0x200b)), "\u202f", "\u205f", "\u3000"]


@pytest.mark.parametrize("space", GROUP_CHARS)
def test_every_unicode_space_of_a_figure_is_a_separator_of_thousands(space):
    values = printed_values(f"Own cash 1{space}548 million")
    assert Decimal("1548") in values and Decimal("548") not in values


@pytest.mark.parametrize("space", ["\u2028", "\u2029", "\u0085", "\u001c", "\u001f", "\u1680"])
def test_a_line_separator_between_digits_is_a_space_that_cuts_the_figure(space):
    values = printed_values(f"Own cash 1{space}548 million")
    assert Decimal("548") not in values and Decimal("1548") not in values


@pytest.mark.parametrize("mark", ["\u200b", "\u00ad"])
def test_the_marks_the_match_deletes_are_deleted_before_the_figure_is_read(mark):
    values = printed_values(f"Own cash 1{mark}548 million")
    assert Decimal("1548") in values and Decimal("548") not in values


@pytest.mark.parametrize("mark", ["\u2019", "\u2018", "\u02bc", "\u2032", "\u00b4"])
def test_every_apostrophe_of_the_fold_table_is_the_apostrophe(mark):
    values = printed_values(f"Own cash 1{mark}548 million")
    assert Decimal("1548") in values and Decimal("548") not in values


@pytest.mark.parametrize("dash", [*map(chr, range(0x2010, 0x2016)), "\u2212"])
def test_every_dash_of_the_fold_table_glues_a_number_like_the_hyphen(dash):
    assert Decimal("548") not in printed_values(f"Own cash 2025{dash}548 million")


def test_a_real_page_with_a_hair_space_between_the_groups_is_a_cut_figure(store, tmp_path):
    pdf = font_pdf(tmp_path / "g.pdf", [
        "Own cash excluding restricted cash for clients 548\u200a123 million",
        "Own cash of the group is 548 million of euros"])
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=["Own cash excluding restricted cash for clients 548"])
    assert caught.value.code == "own_cash_amount_not_quoted"
    row = add(store, pdf, amount="548123", scale="units",
              quotes=["Own cash excluding restricted cash for clients 548\u200a123"])
    assert row.amount == Decimal("548123")


@pytest.mark.parametrize("cut", ["\u2028", "\u0085", "\u001f"])
def test_a_line_separator_inside_a_quoted_plain_space_figure_is_still_a_cut(store, tmp_path, cut):
    pdf = font_pdf(tmp_path / "g.pdf", ["Own cash excluding restricted cash for clients 1 548 million"])
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=[f"Own cash excluding restricted cash for clients 1{cut}548"])
    assert caught.value.code == "own_cash_amount_not_quoted"


@pytest.mark.parametrize("mark", ["\u200b", "\u00ad"])
def test_a_quotation_with_an_invisible_mark_inside_a_figure_reads_the_figure_whole(store, tmp_path, mark):
    pdf = font_pdf(tmp_path / "g.pdf", ["Own cash excluding restricted cash for clients 1548 million"])
    quote = f"Own cash excluding restricted cash for clients 1{mark}548"
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=[quote])
    assert caught.value.code == "own_cash_amount_not_quoted"
    assert add(store, pdf, amount="1548", scale="units", quotes=[quote]).amount == Decimal("1548")


def test_a_quotation_with_regex_metacharacters_passes_the_guard():
    marked = normalise_for_match("Own cash (note 3) of $548 + fees [2026] a.b* million")
    assert owncash._whole_figures("Own cash (note 3) of $548 + fees [2026] a.b*", marked)
    assert not owncash._whole_figures("Own cash (note 3) of $548 + feesX", marked)


def test_two_digit_words_between_one_and_two_gaps_of_thousands_are_not_joined():
    threshold = owncash.pdf_text.JOIN_GAP_EM * 10.0
    for gap, joined in ((threshold * 0.9, True), (threshold * 1.5, False), (threshold * 2.5, False)):
        row = Row(0.0, 10.0, (_word("548", 0, 20), _word("123", 20 + gap, 40 + gap)))
        assert owncash._marked_page([row]) == ("548\u2063123" if joined else "548 123")


# ---- the cleanup: what is not ours, and what is committed ------------------------------------------

def test_files_another_command_stored_in_the_meantime_survive_our_failure(store, pdf, docs, monkeypatch):
    real = owncash._stored_document

    def racing(*args):
        monkeypatch.setattr(owncash, "_stored_document", real)
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)  # the other command, in full
        return real(*args)

    monkeypatch.setattr(owncash, "_stored_document", racing)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert caught.value.code == "own_cash_exists"
    assert store.conn.execute("SELECT count(*) FROM own_cash").fetchone()[0] == 1
    stored = store.conn.execute("SELECT raw_path, text_path FROM document").fetchone()
    assert Path(stored["raw_path"]).is_file() and Path(stored["text_path"]).is_file()


def test_an_interrupt_in_the_document_stage_leaves_no_file_and_propagates(store, pdf, docs, monkeypatch):
    import valor.pdf.importer as importer

    def interrupted(_pdf):
        raise KeyboardInterrupt

    monkeypatch.setattr(importer, "_text_layer", interrupted)
    with pytest.raises(KeyboardInterrupt):
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    _nothing_left(store, docs)


def test_an_interrupt_after_the_commit_deletes_nothing(store, pdf, docs, monkeypatch):
    def interrupted(*_):
        raise KeyboardInterrupt

    monkeypatch.setattr(owncash, "_get", interrupted)
    # the flag alone must keep them, not the row that points at them
    monkeypatch.setattr(owncash, "_pointed_at", lambda *_: False)
    with pytest.raises(KeyboardInterrupt):
        add(store, pdf, url="https://example.com/r.pdf", folder=docs)
    assert store.conn.execute("SELECT count(*) FROM own_cash").fetchone()[0] == 1
    assert len(_files(docs)) == 2


@pytest.mark.parametrize("amount, ways", [("1.548", ("1548", "1.5480")), ("1.234.567", ("1234567",))])
def test_a_typed_point_that_may_be_of_thousands_is_refused_and_the_stored_own_cash_stays(store, pdf,
                                                                                         amount, ways):
    row = add(store, pdf)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount=amount, fiscal_year=2024)
    assert caught.value.code == "usage" and all(way in str(caught.value) for way in ways)
    assert own_cash_for(store, LEI) == [row]


@pytest.mark.parametrize("proof_on_the_page", [True, False])
def test_an_own_cash_after_the_number_of_a_note_is_read_where_the_mark_is_proven(
        store, tmp_path, proof_on_the_page):
    line = "Own cash excluding the cash of clients note 7 493,846"
    proof = ("Total assets of the group", "4,967,543", None)
    filler = "Amounts as presented in the accounts of the group, all audited and published in full"
    pages = ([Page(title="Cash", years=None, note=filler, rows=((line, None, None), proof))]
             if proof_on_the_page else
             [Page(title="Cash", years=None, note=filler, rows=((line, None, None),)),
              Page(title="Assets", years=None, note=filler, rows=(proof,))])
    pdf = make_pdf(tmp_path / "noted.pdf", pages)
    try:
        row = add(store, pdf, amount="493846", scale="units", quotes=[line])
    except OwnCashError as exc:
        pytest.fail(f"refused: {exc.code}: {exc}")
    assert row.amount == Decimal("493846")


def test_a_figure_refused_for_a_mark_nobody_proves_says_so(store, tmp_path):
    line = "Own cash excluding the cash of clients note 7 493,846"
    pdf = make_pdf(tmp_path / "n.pdf", [Page(title="Cash", years=None, rows=((line, None, None),),
                                             note="Amounts as presented in the accounts of the group, all "
                                                  "audited and published in full with their notes")])
    said = "neither page 1 nor the rest of the document proves that the comma groups thousands"
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, amount="493846", scale="units", quotes=[line])
    assert caught.value.code == "own_cash_amount_not_quoted" and said in str(caught.value)
    with pytest.raises(OwnCashError) as caught:  # a figure that is not there does not lack a mark
        add(store, pdf, amount="493847", scale="units", quotes=[line])
    assert caught.value.code == "own_cash_amount_not_quoted" and "proves" not in str(caught.value)
