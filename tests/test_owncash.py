import json
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor import owncash
from valor.model import Fact, Source, Status
from valor.owncash import (
    OwnCashError,
    add_own_cash,
    own_cash_for,
    printed_values,
    remove_own_cash,
    with_own_cash,
)
from valor.store import Company, Store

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


def test_a_quotation_that_cuts_a_figure_the_page_prints_in_groups_is_refused(store, pdf, monkeypatch):
    """The page prints 548 123 with a narrow no-break space: a quotation that ends in 548 is a cut figure."""
    monkeypatch.setattr(owncash.pdf_text, "page_text", lambda *_: "Own cash excluding restricted cash for "
                                                                  "clients 548\u202f123 million of euros")
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf)
    assert caught.value.code == "own_cash_amount_not_quoted"
    assert own_cash_for(store, LEI, include_removed=True) == []
    whole = add(store, pdf, amount="548123", scale="units",
                quotes=["Own cash excluding restricted cash for clients 548\u202f123"])
    assert whole.amount == Decimal("548123")


def test_a_quotation_that_starts_inside_a_grouped_figure_is_refused(store, pdf, monkeypatch):
    monkeypatch.setattr(owncash.pdf_text, "page_text", lambda *_: "Own cash excluding restricted cash for "
                                                                  "clients 12\u202f548 million of euros")
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, quotes=["restricted cash for clients 12\u202f548", "548 million of euros"])
    assert caught.value.code == "own_cash_amount_not_quoted"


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


def test_a_second_own_cash_with_a_url_writes_neither_a_document_nor_a_file(store, pdf, tmp_path):
    folder = tmp_path / "docs"
    folder.mkdir()
    add(store, pdf)
    with pytest.raises(OwnCashError) as caught:
        add(store, pdf, url="https://example.com/r.pdf", folder=folder)
    assert caught.value.code == "own_cash_exists"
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
