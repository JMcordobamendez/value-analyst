"""``valor group-part`` (spec of the sum of the parts, A and B): the lender answer first, then each part with
its figures and passages checked against the page."""

from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_printed import LEI, page
from test_printed_cli import run
from test_store import _dump

from valor import parts
from valor import store as store_module
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.model import Fact, Source, Status
from valor.realestate import GENERAL, Kind
from valor.runfile import sha256_file
from valor.stakes import OCI_EQUITY
from valor.store import Company, Document, PdfReport, Store

CLOSE = "at 31 December 2025"
PAGES = [
    page("Stakes",
         (f"Telefonica shares held {CLOSE}", "49,545,262"),
         (f"Telefonica price {CLOSE}", "3.488"),
         (f"Telefonica stake value {CLOSE}", "172,812"),
         ("Telefonica shares carrying amount", "172,812"),
         (f"Buenos Aires appraisal value {CLOSE}", "67,759"),
         ("Buenos Aires property carrying amount", "49,368"),
         ("Exor closing price in March 2026", "70.00"),
         ("Telefonica hedge carrying amount", "(50,000)"),
         ("The group lends nothing to customers", None)),
    page("Definitions",
         ("The properties were appraised by an independent expert", None),
         (f"Value in use of the listed stake {CLOSE}", "36,633"),
         ("Listed stake carrying amount", "36,000")),
    page("Options",
         ("Inchcape price at the date of exercise", "7.60"),
         (f"Inchcape shares held {CLOSE}", "10,000,000"),
         ("Inchcape carrying amount of the shares", "70,000"),
         (f"Balance sheet {CLOSE}", None)),
]
SHARES = f"Telefonica shares held {CLOSE} 49,545,262"
PRICE = f"Telefonica price {CLOSE} 3.488"
VALUE = f"Telefonica stake value {CLOSE} 172,812"
CARRYING = "Telefonica shares carrying amount 172,812"
APPRAISAL = f"Buenos Aires appraisal value {CLOSE} 67,759"
PROPERTY = "Buenos Aires property carrying amount 49,368"
APPRAISER = "The properties were appraised by an independent expert"
NONE_LENDS = "The group lends nothing to customers"
SIGNS = {"ifrs-full:NoncurrentFinancialAssets": "220084000", "ifrs-full:InvestmentProperty": "49368000"}


def facts():
    lines = {"revenue": 4_930_329_000, "total_assets": 4_911_685_000, "associates_investments": 260_716_000,
             "cash": 1_180_348_000}
    return [Fact(LEI, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
            for line, v in lines.items()]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Prosegur", ticker="PSG", currency="EUR"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "parts.pdf", PAGES)


def general(**changes):
    return Kind(**({"kind": GENERAL, "also": None, "candidate": None, "evidence": {}, "set_by_hand": None}
                   | changes))


def lend(store, pdf, answer="none", **changes):
    args = dict(company_id=LEI, answer=answer, pdf=pdf, page=1, quote=NONE_LENDS, kind=general())
    return parts.set_lender(store, **(args | changes))


def add(store, pdf, **changes):
    args = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="note 12", grid=Grid(facts()), signs=SIGNS,
                kind=general(), reporting_currency="EUR", name="Telefonica", method="market",
                held="financial", shares="49545262", price="3.488", carrying="172812", scale="thousands",
                page=1, quotes=[SHARES, PRICE, CARRYING])
    return parts.add_group_part(store, **(args | changes))


def refused(store, pdf, code, **changes):
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, **changes)
    assert caught.value.code == code, str(caught.value)


def test_no_record_before_the_lender_answer(store, pdf):
    refused(store, pdf, "lender_not_answered")


def test_a_material_lender_refuses_every_record(store, pdf):
    lend(store, pdf, "material")
    refused(store, pdf, "financial_part_consolidated")


def test_material_is_not_taken_over_parts_in_force(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        lend(store, pdf, "material")
    assert caught.value.code == "financial_part_consolidated"
    assert parts.lender_for(store, LEI)["answer"] == "none"


@pytest.mark.parametrize(("kind", "code"), [
    (general(kind="property_owner"), "parts_not_for_kind"),
    (general(candidate={"kind": "holding"}), "kind_undecided")])
def test_parts_are_of_a_general_company(store, pdf, kind, code):
    with pytest.raises(parts.PartError) as caught:
        lend(store, pdf, kind=kind)
    assert caught.value.code == code


def test_a_listed_stake_is_shares_by_price(store, pdf):
    lend(store, pdf)
    row = add(store, pdf)
    entry = row.as_entry()
    assert entry["value"] == "172813873.856" and entry["held"] == "financial" and not entry["own"]
    assert entry["amounts"] == {"shares": "49545262", "price": "3.488", "carrying": "172812000"}
    assert parts.group_parts_for(store, LEI) == [row]


def test_the_three_figures_must_agree(store, pdf):
    lend(store, pdf)
    add(store, pdf, value="172812", quotes=[SHARES, PRICE, VALUE, CARRYING])
    refused(store, pdf, "group_part_figures_disagree", name="Other", value="67759", shares="49545262",
            quotes=[SHARES, PRICE, APPRAISAL, CARRYING])


def test_the_same_part_is_recorded_once(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    refused(store, pdf, "group_part_exists")
    refused(store, pdf, "group_part_exists", name="Telefonica SA")  # the same figures under another name


def test_an_appraised_property_needs_its_definition(store, pdf):
    lend(store, pdf)
    args = dict(name="Buenos Aires property", method="appraised", held="property", shares=None, price=None,
                value="67759", carrying="49368", quotes=[APPRAISAL, PROPERTY])
    refused(store, pdf, "usage", **args)
    row = add(store, pdf, **args, definition=APPRAISER, definition_page=2)
    assert row.value == Decimal("67759000")


def test_a_value_in_use_is_no_value_of_a_part(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_value_in_use", name="VW", method="stated", shares=None, price=None,
            value="36633", carrying="36000", page=2, definition=APPRAISER, definition_page=2,
            quotes=[f"Value in use of the listed stake {CLOSE} 36,633",
                    "Listed stake carrying amount 36,000"])


def test_a_price_of_another_day_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", price="70.00",
            quotes=[SHARES, "Exor closing price in March 2026 70.00", CARRYING])
    refused(store, pdf, "group_part_date_not_close", name="Inchcape", shares="10000000", price="7.60",
            carrying="70000", page=3,
            quotes=["Inchcape price at the date of exercise 7.60", f"Inchcape shares held {CLOSE} 10,000,000",
                    "Inchcape carrying amount of the shares 70,000", f"Balance sheet {CLOSE}"])


@pytest.mark.parametrize(("text", "close", "other"), [
    ("cerro el 31 de diciembre en 2,60", True, False),
    ("At 31 December 2025, the price closed at EUR 0.63", True, False),
    ("December 31, 2025", True, False),
    ("31.12.2025 and 2025-12-31", True, False),
    ("at year-end", True, False),
    ("December 2025", True, False),
    ("March 2026", False, True),
    ("on 31 December 2024", False, True),
    ("at the date of exercise", False, True),
    ("1,484,913,487 shares", False, False)])
def test_what_a_quotation_says_of_the_date(text, close, other):
    end = date(2025, 12, 31)
    assert (parts.names_close(text, end), parts.other_date(text, end)) == (close, other)


def test_a_part_larger_than_its_balance_line_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_too_large", signs={"ifrs-full:NoncurrentFinancialAssets": "100000000"})


def test_a_stake_at_fair_value_is_not_refused_by_the_line_of_the_others(store, pdf):
    lend(store, pdf)
    add(store, pdf, signs={"ifrs-full:OtherNoncurrentFinancialAssets": "5000000", OCI_EQUITY: "172812000"})


def test_without_tags_the_ceiling_is_what_cannot_be_something_else(store, pdf):
    lend(store, pdf)
    add(store, pdf, signs={})


def test_a_year_not_stored_and_a_removed_part(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_year_not_stored", fiscal_year=2019)
    row = add(store, pdf)
    parts.remove_group_part(store, LEI, row.id)
    assert parts.group_parts_for(store, LEI) == [] and add(store, pdf).id != row.id
    with pytest.raises(parts.PartError) as caught:
        parts.remove_group_part(store, LEI, row.id)
    assert caught.value.code == "group_part_not_found"


@pytest.mark.parametrize("company", [
    Company("cik:1", "Loews", currency="USD", accounting_standard="us-gaap"),
    Company("cik:2", "Foreign filer", currency="USD", detail={"source": "sec_xbrl"}),
    Company("pdf:CH0000000015", "Swiss", currency="CHF", accounting_standard="us-gaap",
            detail={"source": "pdf"})])
def test_an_sec_filer_or_us_gaap_accounts_have_no_parts(company):
    with pytest.raises(parts.PartError) as caught:
        parts.check_filer(company)
    assert caught.value.code == "parts_not_for_sec_filer"


def test_an_esef_company_passes_the_filer_test():
    parts.check_filer(Company(LEI, "Prosegur", currency="EUR", detail={"source": "esef_xbrl"}))


def test_a_figure_printed_only_in_parentheses_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_negative", method="book", shares=None, price=None, carrying="50,000",
            quotes=["Telefonica hedge carrying amount (50,000)"])


def test_a_definition_is_not_the_quotation_of_the_figure(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_definition_not_text", name="Buenos Aires property", method="appraised",
            held="property", shares=None, price=None, value="67759", carrying="49368",
            definition=APPRAISAL, definition_page=1, quotes=[APPRAISAL, PROPERTY])


@pytest.mark.parametrize("changes", [dict(reason="one\ntwo"), dict(reason="x" * 1001), dict(name="N" * 121)])
def test_typed_text_is_one_short_line(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **changes)


def test_a_report_of_another_company_is_refused(store, pdf):
    lend(store, pdf)
    store.upsert_company(Company("lei:OTHER", "Other", currency="EUR"))
    digest = sha256_file(pdf)
    store.upsert_document(Document(f"pdf:{digest}", "lei:OTHER", "pdf_report", str(pdf), str(pdf), digest,
                                   "2026-01-01"))
    refused(store, pdf, "group_part_pdf_of_another_company")
    add(store, pdf, own_companies=["lei:OTHER"])  # its cross-check, or the subsidiary of the part


def test_book_is_a_name_and_its_carrying_amount(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, method="book", shares=None, price=None, quotes=[CARRYING])
    assert row.value is None
    refused(store, pdf, "usage", name="B", method="book", quotes=[SHARES, PRICE, CARRYING])
    refused(store, pdf, "usage", name="C", method="multiple")
    refused(store, pdf, "usage", name="D", carrying=None, quotes=[SHARES, PRICE])


def test_the_command_records_the_answer_about_lenders_and_gaps_shows_it(tmp_path, pdf):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    esef = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
            "mapping_version": load_ifrs(chart)[1].version}
    s.upsert_company(Company(LEI, "Prosegur", ticker="PSG", currency="EUR", accounting_standard="ifrs-full",
                             detail=esef))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    env = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert run(env, "group-part", "PSG")[1]["error"] == "usage"
    code, out = run(env, "group-part", "PSG", "lender", "none", "--pdf", str(pdf), "--page", "1", "--quote",
                    NONE_LENDS)
    assert code == 0, out
    assert run(env, "gaps", "PSG")[1]["lender"] == "none"


# ---- the ceiling of a financial part ------------------------------------------------------------

MANDATORY = "ifrs-full:FinancialAssetsAtFairValueThroughProfitOrLossMandatorilyMeasuredAtFairValue"
TOTAL_TAG = "ifrs-full:NoncurrentFinancialAssets"
OTHER_TAG = "ifrs-full:OtherNoncurrentFinancialAssets"


@pytest.mark.parametrize("signs", [
    {TOTAL_TAG: "1000", MANDATORY: "172812000"},  # the line leaves the mandatory tag out
    {OTHER_TAG: "100000000", OCI_EQUITY: "80000000"}])  # the line takes "other" alone
def test_a_part_is_not_refused_where_only_the_prudent_line_has_no_room(store, pdf, signs):
    lend(store, pdf)
    add(store, pdf, signs=signs)


def test_a_part_that_fits_in_no_reading_of_the_tags_is_still_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_too_large", signs={TOTAL_TAG: "100000000", MANDATORY: "120000000"})


# ---- nothing is lost, nothing is half written ----------------------------------------------------


def test_a_database_at_schema_10_gets_the_two_tables_and_loses_nothing(tmp_path, monkeypatch):
    path = tmp_path / "v10.sqlite"
    monkeypatch.setattr(store_module, "MIGRATIONS", store_module.MIGRATIONS[:10])
    old = Store(path)
    assert old.schema_version == 10
    old.upsert_company(Company(LEI, "Prosegur", ticker="PSG", currency="EUR",
                               detail={"balance_signs": {"2025": SIGNS}}))
    old.replace_facts(LEI, Source.ESEF_XBRL, facts())
    with old.transaction() as db:
        db.execute("INSERT INTO printed_measure (company_id, measure, fiscal_year, value, currency, printed, "
                   "quotes, at_most, pdf_sha256, pdf_path, reason, created_at) "
                   "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (LEI, "total_leases", 2025, "0", "EUR", "[]", "[]", "5000", "a" * 64, "/x.pdf", "r",
                    "2026-01-01T00:00:00"))
    rows, sql = _dump(old.conn)
    old.close()
    monkeypatch.undo()
    new = Store(path)
    assert new.schema_version == len(store_module.MIGRATIONS) == 11
    after_rows, after_sql = _dump(new.conn)
    assert rows["company"] and rows["fact"] and rows["printed_measure"]
    assert {n: r for n, r in after_rows.items() if n in rows} == rows
    assert {n: s for n, s in after_sql.items() if n in sql} == sql
    assert set(after_rows) - set(rows) == {"group_lender", "group_part"}
    assert after_rows["group_part"] == [] and after_rows["group_lender"] == []
    new.close()


def test_a_refused_record_leaves_nothing(store, pdf):
    with pytest.raises(parts.PartError):
        lend(store, pdf, quote="The group lends nothing to anybody")
    with pytest.raises(parts.PartError):
        lend(store, pdf, answer="perhaps")
    assert parts.lender_for(store, LEI) is None
    lend(store, pdf)
    before = _dump(store.conn)
    refused(store, pdf, "page_quote_not_on_page", quotes=[SHARES, "Telefonica price of the day 3.488"])
    refused(store, pdf, "group_part_too_large", signs={TOTAL_TAG: "100000000"})
    refused(store, pdf, "group_part_date_not_close", price="70.00",
            quotes=[SHARES, "Exor closing price in March 2026 70.00", CARRYING])
    assert _dump(store.conn) == before


def test_a_second_answer_about_lenders_replaces_the_first(store, pdf):
    lend(store, pdf, "unknown")
    lend(store, pdf, "none", page=2, quote=APPRAISER)
    found = parts.lender_for(store, LEI)
    assert (found["answer"], found["page"], found["quote"]) == ("none", 2, APPRAISER)
    assert len(store.conn.execute("SELECT * FROM group_lender").fetchall()) == 1
    lend(store, pdf, "material")
    refused(store, pdf, "financial_part_consolidated")
    lend(store, pdf, "none")
    add(store, pdf)


def test_material_is_taken_once_the_parts_are_removed(store, pdf):
    lend(store, pdf)
    row = add(store, pdf)
    parts.remove_group_part(store, LEI, row.id)
    assert lend(store, pdf, "material")["answer"] == "material"
    removed = parts.group_parts_for(store, LEI, include_removed=True)
    assert [(p.id, p.removed_at is not None) for p in removed] == [(row.id, True)]


# ---- separators: what printed and pagequote do ---------------------------------------------------

# page 1 prints as a European report does, page 2 as an English one
MARKS_PAGES = [
    page("Cifras",
         (f"Telefonica shares held {CLOSE}", "49.545.262"),
         (f"Telefonica price {CLOSE}", "3,488"),
         ("Telefonica shares carrying amount", "172.812"),
         ("Listed stake carrying amount", "1.234,56")),
    page("Figures of the same stake as an English report prints them",
         ("Listed stake carrying amount", "1,234.56"),
         ("The group lends nothing to customers and keeps its stakes", None)),
]
EURO_SHARES = f"Telefonica shares held {CLOSE} 49.545.262"
EURO_PRICE = f"Telefonica price {CLOSE} 3,488"
EURO_CARRYING = "Telefonica shares carrying amount 172.812"


@pytest.fixture
def marked(tmp_path):
    return make_pdf(tmp_path / "marks.pdf", MARKS_PAGES)


def book(store, pdf, carrying, **changes):
    args = dict(method="book", shares=None, price=None, carrying=carrying, scale="units",
                quotes=["Listed stake carrying amount 1.234,56"])
    return add(store, pdf, **(args | changes))


@pytest.mark.parametrize(("typed", "on", "quote"), [
    ("1234.56", 1, "Listed stake carrying amount 1.234,56"),
    ("1234.56", 2, "Listed stake carrying amount 1,234.56"),
    ("1,234.56", 2, "Listed stake carrying amount 1,234.56")])
def test_a_quotation_is_read_with_either_mark(store, marked, typed, on, quote):
    lend(store, marked, page=1, quote=EURO_CARRYING)
    assert book(store, marked, typed, page=on, quotes=[quote]).as_entry()["amounts"] == {
        "carrying": "1234.56"}


def test_a_figure_is_not_typed_with_a_decimal_comma(store, marked):
    lend(store, marked, page=1, quote=EURO_CARRYING)
    with pytest.raises(parts.PartError) as caught:
        book(store, marked, "1.234,56")
    assert caught.value.code == "usage"


@pytest.mark.parametrize(("changes", "ways"), [
    # a point in groups of three, as a European report prints thousands: not a decimal of money or shares
    (dict(carrying="172.812"), "172812"),
    (dict(carrying="172.812@1"), "172812"),
    (dict(shares="49.545"), "49545"),
    # a comma in a price, as a European report prints decimals: not thousands
    (dict(price="3,488"), "3.4880")])
def test_a_typed_figure_that_may_be_read_two_ways_is_refused(store, marked, changes, ways):
    lend(store, marked, page=1, quote=EURO_CARRYING)
    args = dict(carrying="172812", price="3.488", quotes=[EURO_SHARES, EURO_PRICE, EURO_CARRYING])
    with pytest.raises(parts.PartError) as caught:
        add(store, marked, **(args | changes))
    assert caught.value.code == "usage" and ways in str(caught.value), str(caught.value)
    assert parts.group_parts_for(store, LEI, include_removed=True) == []


@pytest.mark.parametrize("price", ["3.488", "3.4880"])
def test_the_figures_of_a_european_report_typed_as_the_command_takes_them(store, marked, price):
    lend(store, marked, page=1, quote=EURO_CARRYING)
    row = add(store, marked, carrying="172812", price=price, quotes=[EURO_SHARES, EURO_PRICE, EURO_CARRYING])
    assert row.value == Decimal("49545262") * Decimal("3.488")


@pytest.mark.parametrize("shares", ["49545262", "49,545,262"])
def test_one_figure_typed_two_ways_is_one_figure(store, pdf, shares):
    lend(store, pdf)
    add(store, pdf, shares="49545262" if "," in shares else "49,545,262")
    refused(store, pdf, "group_part_exists", name="Telefonica SA", shares=shares)


# ---- dates -----------------------------------------------------------------------------------


@pytest.mark.parametrize(("text", "end", "close", "other"), [
    # a close that is not the 31st of December
    ("at 30 June 2025", "2025-06-30", True, False),
    ("at 30th June 2025", "2025-06-30", True, False),
    ("30/06/2025", "2025-06-30", True, False),
    ("June 30, 2025", "2025-06-30", True, False),
    ("at 31 December 2025", "2025-06-30", False, True),
    ("at 30 June 2024", "2025-06-30", False, True),
    ("31 January 2026", "2026-01-31", True, False),
    ("31/01/2026 and January 2026", "2026-01-31", True, False),
    ("January 31, 2025", "2026-01-31", False, True),
    # day first and month first: a number over 12 is a day
    ("31/12/2025", "2025-12-31", True, False),
    ("12/31/2025", "2025-12-31", True, False),
    ("12/31/2024", "2025-12-31", False, True),
    ("1/31/2026", "2026-01-31", True, False),
    # both numbers could be the month: never the close, whatever the company's close is
    ("03/01/2026", "2026-01-03", False, True),
    ("01/03/2026", "2026-01-03", False, True),
    ("3 January 2026", "2026-01-03", True, False),
    # an ordinal, a two-digit year and a hyphen do not hide the day
    ("on 1st December 2025", "2025-12-31", False, True),
    ("December 31st, 2024", "2025-12-31", False, True),
    ("December 31st, 2025", "2025-12-31", True, False),
    ("31.12.24", "2025-12-31", False, True),
    ("31/12/25", "2025-12-31", True, False),
    ("31-Dec-24", "2025-12-31", False, True),
    ("1-Dec-2025", "2025-12-31", False, True),
    ("31-Dec-2025", "2025-12-31", True, False),
    ("price Dec-24", "2025-12-31", False, True),
    # the year-end of another year is another day
    ("price at year-end 2024", "2025-12-31", False, True),
    ("2024 year-end price", "2025-12-31", False, True),
    ("al cierre del ejercicio 2024", "2025-12-31", False, True),
    ("price at year-end 2025", "2025-12-31", True, False),
    ("note 12 - May differ", "2025-12-31", False, False)])
def test_a_date_of_another_day_is_not_taken_for_the_close(text, end, close, other):
    end = date.fromisoformat(end)
    assert (parts.names_close(text, end), parts.other_date(text, end)) == (close, other)


def test_the_printed_value_is_of_the_close_too(store, tmp_path):
    old = "Telefonica stake value at 31 December 2024 172,812"
    pdf = make_pdf(tmp_path / "old.pdf", [page(
        "Stakes", (f"Telefonica shares held {CLOSE}", "49,545,262"), (f"Telefonica price {CLOSE}", "3.488"),
        ("Telefonica stake value at 31 December 2024", "172,812"),
        ("Telefonica shares carrying amount", "170,000"))])
    lend(store, pdf, quote="Telefonica shares carrying amount 170,000")
    refused(store, pdf, "group_part_date_not_close", value="172812", carrying="170000",
            quotes=[SHARES, PRICE, old, "Telefonica shares carrying amount 170,000"])


# ---- currencies ------------------------------------------------------------------------------


def test_a_price_in_another_currency_leaves_the_carrying_amount_in_that_of_the_accounts(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, currency="CNH")
    entry = row.as_entry()
    assert entry["currency"] == "CNH" and entry["amounts"]["carrying"] == "172812000"
    assert entry["value"] == "172813873.856"  # not converted here


@pytest.mark.parametrize("changes", [dict(currency="cnh"), dict(currency="EURO"),
                                     dict(reporting_currency=None)])
def test_a_currency_is_a_three_letter_code_and_the_company_has_one(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "group_part_currency", **changes)


# ---- the command -----------------------------------------------------------------------------


def command_world(tmp_path, *, detail=None, company=None):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    esef = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
            "mapping_version": load_ifrs(chart)[1].version}
    fields = {"ticker": "PSG", "currency": "EUR", "accounting_standard": "ifrs-full"} | (company or {})
    s.upsert_company(Company(LEI, "Prosegur", detail=esef | (detail or {}), **fields))
    s.replace_facts(LEI, Source.ESEF_XBRL, facts())
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}


def lender(env, pdf, answer="none"):
    return run(env, "group-part", "PSG", "lender", answer, "--pdf", str(pdf), "--page", "1", "--quote",
               NONE_LENDS)


def record(pdf, *extra):
    return ["group-part", "PSG", "--name", "Telefonica", "--fiscal-year", "2025", "--method", "market",
            "--held", "financial", "--shares", "49545262", "--price", "3.488", "--carrying", "172812",
            "--scale", "thousands", "--page", "1", "--pdf", str(pdf), "--quote", SHARES, "--quote", PRICE,
            "--quote", CARRYING, "--reason", "note 12", *extra]


def test_a_part_is_recorded_listed_and_removed_with_the_command(tmp_path, pdf):
    env = command_world(tmp_path)
    before = run(env, "gaps", "PSG")[1]
    assert "group_parts" not in before and "lender" not in before
    assert lender(env, pdf)[0] == 0
    code, out = run(env, *record(pdf, "--currency", "CNH", "--less", "36,000@2", "--value", "172812",
                                 "--quote", "Listed stake carrying amount 36,000", "--quote", VALUE,
                                 "--definition", APPRAISER, "--definition-page", "2",
                                 "--other-class", NONE_LENDS, "--other-class-page", "1"))
    assert code == 0, out
    assert (out["name"], out["method"], out["held"], out["currency"]) == ("Telefonica", "market", "financial",
                                                                         "CNH")
    assert out["value"] == "172812000" and out["amounts"]["less"] == "36000000"
    assert (out["definition"], out["definition_page"]) == (APPRAISER, 2)
    assert (out["other_class"], out["other_class_page"]) == (NONE_LENDS, 1)
    assert f"valor group-part PSG remove {out['id']}" in out["next"]
    listed = run(env, "gaps", "PSG")[1]["group_parts"]
    assert [e["id"] for e in listed] == [out["id"]]
    code, gone = run(env, "group-part", "PSG", "remove", str(out["id"]))
    assert code == 0 and gone["removed_at"]
    assert "group_parts" not in run(env, "gaps", "PSG")[1]
    assert run(env, "group-part", "PSG", "remove", str(out["id"]))[1]["error"] == "group_part_not_found"
    assert run(env, "group-part", "PSG", "remove", "x")[1]["error"] == "usage"
    assert run(env, *record(pdf))[0] == 0


@pytest.mark.parametrize(("argv", "error"), [
    (["PSG", "lender", "none", "--page", "1", "--quote", NONE_LENDS], "usage"),
    (["PSG", "lender", "none", "--pdf", "PDF", "--quote", NONE_LENDS], "usage"),
    (["PSG", "lender", "none", "--pdf", "PDF", "--page", "1"], "usage"),
    (["PSG", "lender", "none", "--pdf", "PDF", "--page", "1", "--quote", NONE_LENDS, "--quote", NONE_LENDS],
     "usage"),
    (["PSG", "something"], "usage"),
    (["PSG", "--name", "Telefonica"], "usage"),
    (["NOBODY", "lender", "none"], "not_fetched")])
def test_an_incomplete_command_is_refused(tmp_path, pdf, argv, error):
    env = command_world(tmp_path)
    argv = [str(pdf) if a == "PDF" else a for a in argv]
    assert run(env, "group-part", *argv)[1]["error"] == error


def test_the_balance_signs_of_the_year_reach_the_command(tmp_path, pdf):
    env = command_world(tmp_path, detail={"balance_signs": {
        "2025": {TOTAL_TAG: "100000000"}, "2024": {TOTAL_TAG: "900000000"}}})
    assert lender(env, pdf)[0] == 0
    assert run(env, *record(pdf))[1]["error"] == "group_part_too_large"


def test_the_kind_stored_with_the_company_reaches_the_command(tmp_path, pdf):
    kind = {"kind": "developer", "also": None, "candidate": None, "evidence": {}, "set_by_hand": None}
    env = command_world(tmp_path, detail={"kind": kind})
    assert lender(env, pdf)[1]["error"] == "parts_not_for_kind"
    assert run(env, *record(pdf))[1]["error"] == "parts_not_for_kind"
    assert "may_hold_a_part" not in run(env, "gaps", "PSG")[1]


def test_the_command_refuses_us_gaap_accounts(tmp_path, pdf):
    env = command_world(tmp_path, company={"accounting_standard": "us-gaap"})
    assert lender(env, pdf)[1]["error"] == "parts_not_for_sec_filer"
    assert run(env, *record(pdf))[1]["error"] == "parts_not_for_sec_filer"


def linked_world(tmp_path, primary):
    """An ESEF company whose figures are cross-checked against a second filing, stored apart."""
    env = command_world(tmp_path, detail={"sources": {
        "primary": primary, "cross_check": {"company_id": "cik:9"}}})
    s = Store(tmp_path / "data" / "valor.sqlite")
    s.upsert_company(Company("cik:9", "Prosegur ADR", currency="USD", accounting_standard="ifrs-full",
                             detail={"source": Source.SEC_XBRL.value}))
    s.replace_facts("cik:9", Source.SEC_XBRL,
                    [replace(f, company_id="cik:9", source=Source.SEC_XBRL) for f in facts()])
    s.close()
    return env


@pytest.mark.parametrize(("primary", "currency"), [("esef_xbrl", "EUR"), ("sec_xbrl", "USD")])
def test_the_currency_is_that_of_the_source_the_analysis_reads(tmp_path, pdf, primary, currency):
    env = linked_world(tmp_path, primary)
    assert lender(env, pdf)[0] == 0
    code, out = run(env, *record(pdf))
    assert code == 0, out
    assert out["currency"] == currency


def test_the_report_of_the_cross_check_is_a_report_of_the_company(tmp_path, pdf):
    env = linked_world(tmp_path, "esef_xbrl")
    s = Store(tmp_path / "data" / "valor.sqlite")
    digest = sha256_file(pdf)
    s.upsert_document(Document(f"pdf:{digest}", "cik:9", "pdf_report", str(pdf), str(pdf), digest,
                               "2026-01-01"))
    s.close()
    assert lender(env, pdf)[0] == 0
    code, out = run(env, *record(pdf))
    assert code == 0, out


def test_gaps_lists_the_lines_that_may_hold_a_part(tmp_path):
    env = command_world(tmp_path, detail={"balance_signs": {"2025": SIGNS, "2024": {TOTAL_TAG: "1"}}})
    assert run(env, "gaps", "PSG")[1]["may_hold_a_part"] == {"associates_investments": "260716000"} | SIGNS


def test_gaps_offers_no_part_to_an_sec_filer(tmp_path):
    env = command_world(tmp_path, company={"accounting_standard": "us-gaap"},
                        detail={"balance_signs": {"2025": SIGNS}})
    assert "may_hold_a_part" not in run(env, "gaps", "PSG")[1]


# ---- what each check looks at ----------------------------------------------------------------

OTHER_STAKE = "Listed stake carrying amount 36,000"


def other(store, pdf, **changes):
    """A second part, recorded by its carrying amount alone."""
    args = dict(name="Other", method="book", shares=None, price=None, carrying="36000", page=2,
                quotes=[OTHER_STAKE])
    return add(store, pdf, **(args | changes))


def with_lines(**values):
    extra = [Fact(LEI, line, 2025, "2025-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(v))
             for line, v in values.items()]
    return Grid(facts() + extra)


@pytest.mark.parametrize(("held", "signs", "lines", "most"), [
    ("associate", SIGNS, {}, 260_716_000),
    ("property", SIGNS, {}, 49_368_000),
    # untagged: what total assets leave after the lines that cannot hold it
    ("property", {}, {"ppe_net": 1000, "goodwill": 16}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 16),
    ("financial", {}, {"ppe_net": 1000}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("financial", {TOTAL_TAG: "100"}, {"other_current_financial_assets": 1, "marketable_current": 20,
                                       "marketable_noncurrent": 300}, 421)])
def test_the_ceiling_of_each_way_of_holding(held, signs, lines, most):
    assert parts.ceiling(with_lines(**lines), signs, 2025, held) == most


def test_nothing_says_the_ceiling_without_a_total_of_assets():
    assert parts.ceiling(Grid([f for f in facts() if f.line_item != "total_assets"]), {}, 2025,
                         "financial") is None


def test_the_parts_held_one_way_fit_together_in_their_line(store, pdf):
    lend(store, pdf)
    signs = {TOTAL_TAG: "200000000", "ifrs-full:InvestmentProperty": "40000000"}
    add(store, pdf, signs=signs)  # 172,812 thousands
    with pytest.raises(parts.PartError) as caught:
        other(store, pdf, signs=signs)
    assert caught.value.code == "group_part_too_large"
    other(store, pdf, signs=signs, held="property")  # another line
    # what is taken off a carrying amount does not count, of this part or of one in force
    other(store, pdf, signs=signs, name="Third", carrying="36000", less="36,000")


def test_an_amount_taken_off_counts_for_the_part_in_force(store, pdf):
    lend(store, pdf)
    signs = {TOTAL_TAG: "190000000"}
    add(store, pdf, signs=signs, less="36,000@2", quotes=[SHARES, PRICE, CARRYING, OTHER_STAKE])
    other(store, pdf, signs=signs)  # 136,812 + 36,000 fits


@pytest.mark.parametrize(("line", "fits"), [("172000000", True), ("171000000", False)])
def test_half_a_percent_of_rounding_fits(store, pdf, line, fits):
    lend(store, pdf)
    if fits:
        add(store, pdf, signs={TOTAL_TAG: line})
    else:
        refused(store, pdf, "group_part_too_large", signs={TOTAL_TAG: line})


def test_a_subsidiary_is_not_measured_against_a_line(store, pdf):
    lend(store, pdf)
    # what it owns is in every line of the group, goodwill among them
    add(store, pdf, held="consolidated", signs={TOTAL_TAG: "1"}, grid=with_lines(goodwill="4900000000"))


def test_an_amount_taken_off_may_be_printed_in_parentheses(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, less="50,000", quotes=[SHARES, PRICE, CARRYING,
                                                 "Telefonica hedge carrying amount (50,000)"])
    assert row.figures["less"].figure == "50,000"


@pytest.mark.parametrize("field", ["definition", "other_class"])
def test_a_passage_is_on_the_page_it_names(store, pdf, field):
    lend(store, pdf)
    refused(store, pdf, "page_quote_not_on_page", **{field: APPRAISER, f"{field}_page": 1})
    row = add(store, pdf, **{field: APPRAISER, f"{field}_page": 2})
    assert row.as_entry()[f"{field}_page"] == 2


def test_a_value_in_use_in_the_definition_is_refused(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_value_in_use", method="stated", shares=None, price=None, value="67759",
            carrying="49368", definition=f"Value in use of the listed stake {CLOSE} 36,633",
            definition_page=2, quotes=[APPRAISAL, PROPERTY])


@pytest.mark.parametrize("changes", [
    dict(name=None), dict(name="  "), dict(reason="  "), dict(held=None), dict(held="joint"),
    dict(definition=APPRAISER), dict(definition_page=2), dict(other_class=APPRAISER),
    dict(other_class_page=2), dict(price=None), dict(shares=None),
    dict(method="stated"), dict(method="stated", value="172812", quotes=[SHARES, PRICE, VALUE, CARRYING]),
    dict(method="book", shares=None, price=None, value="172812", quotes=[VALUE, CARRYING]),
    dict(carrying="0"), dict(page=None), dict(page=0), dict(scale=None), dict(scale="lots")])
def test_a_record_that_says_too_little_or_too_much_is_usage(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **changes)


def test_one_name_is_one_part_in_each_year(store, pdf):
    lend(store, pdf)
    grid = Grid(facts() + [replace(f, fiscal_year=2024, period_end="2024-12-31") for f in facts()])
    args = dict(method="book", shares=None, price=None, quotes=[CARRYING], grid=grid)
    add(store, pdf, **args)
    refused(store, pdf, "group_part_exists", **(args | dict(name="TELEFONICA", carrying="36000", page=2,
                                                            quotes=[OTHER_STAKE])))
    add(store, pdf, fiscal_year=2024, **args)


def test_a_part_is_removed_only_from_its_company(store, pdf):
    lend(store, pdf)
    row = add(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        parts.remove_group_part(store, "lei:OTHER", row.id)
    assert caught.value.code == "group_part_not_found"
    assert parts.group_parts_for(store, LEI) == [row]


def test_an_answer_about_lenders_is_not_read_in_the_report_of_another_company(store, pdf):
    store.upsert_company(Company("lei:OTHER", "Other", currency="EUR"))
    digest = sha256_file(pdf)
    store.put_pdf_report(PdfReport("lei:OTHER", digest, "annual", 2025, "2025-12-31", 12, "en", False,
                                   str(pdf), pdf.name, None, {}, "2026-01-01"), [])
    with pytest.raises(parts.PartError) as caught:
        lend(store, pdf)
    assert caught.value.code == "group_part_pdf_of_another_company"
    assert lend(store, pdf, own_companies=["lei:OTHER"])["answer"] == "none"


def test_gaps_names_no_line_of_zero(tmp_path):
    env = command_world(tmp_path)
    s = Store(tmp_path / "data" / "valor.sqlite")
    s.replace_facts(LEI, Source.ESEF_XBRL,
                    [replace(f, value=Decimal(0)) if f.line_item == "associates_investments" else f
                     for f in facts()])
    s.close()
    assert "may_hold_a_part" not in run(env, "gaps", "PSG")[1]
