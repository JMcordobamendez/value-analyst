"""``valor group-part`` (spec of the sum of the parts, A and B): the lender answer first, then each part with
its figures and passages checked against the page."""

import json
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
         ("Telefonica owned in per cent", "0.87"),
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


LINES = {"financial": "noncurrent", "property": "investment_property"}  # asked of these two only


def add(store, pdf, **changes):
    args = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="note 12", grid=Grid(facts()), signs=SIGNS,
                kind=general(), reporting_currency="EUR", name="Telefonica", method="market",
                held="financial", shares="49545262", price="3.488", carrying="172812", scale="thousands",
                page=1, quotes=[SHARES, PRICE, CARRYING])
    args |= changes
    args.setdefault("line", LINES.get(args["held"]))
    return parts.add_group_part(store, **args)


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
            "mapping_version": load_ifrs(chart)[1].version, "insurance_tags": {}}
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
    assert new.schema_version == len(store_module.MIGRATIONS)
    after_rows, after_sql = _dump(new.conn)
    assert rows["company"] and rows["fact"] and rows["printed_measure"]
    # V12 adds printed_measure.qualifiers, a later one group_page and another image, NULL on what was
    # there; V13 the name of a perimeter; the last one the scale of a share count
    redefined = {"printed_measure", "basis_reading", "basis_reading_event", "share_count"}
    assert after_rows["printed_measure"] == [(*r, None, None, None) for r in rows["printed_measure"]]
    assert {n: r for n, r in after_rows.items() if n in rows and n not in redefined} == {
        n: r for n, r in rows.items() if n not in redefined}
    assert {n: s for n, s in after_sql.items() if n in sql and n not in redefined} == {
        n: s for n, s in sql.items() if n not in redefined}
    assert set(after_rows) - set(rows) == {"group_lender", "group_part", "document_mark", "image_refusal"}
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
            "mapping_version": load_ifrs(chart)[1].version, "insurance_tags": {}}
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
            "--held", "financial", "--line", "noncurrent", "--shares", "49545262", "--price", "3.488",
            "--carrying", "172812",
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
    assert out["line"] == "noncurrent"
    assert out["value"] == "172812000" and out["amounts"]["less"] == "36000000"
    assert (out["definition"], out["definition_page"]) == (APPRAISER, 2)
    assert (out["other_class"], out["other_class_page"]) == (NONE_LENDS, 1)
    assert f"valor group-part PSG remove {out['id']}" in out["next"]
    listed = run(env, "gaps", "PSG")[1]["group_parts"]
    assert [(e["id"], e["line"]) for e in listed] == [(out["id"], "noncurrent")]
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


def versions():
    chart = load_us_gaap()[0]
    return {"chart_version": chart.version, "mapping_version": load_ifrs(chart)[1].version}


def linked_world(tmp_path, primary):
    """An ESEF company whose figures are cross-checked against a second filing, stored apart."""
    env = command_world(tmp_path, detail={"sources": {
        "primary": primary, "cross_check": {"company_id": "cik:9"}}})
    s = Store(tmp_path / "data" / "valor.sqlite")
    s.upsert_company(Company("cik:9", "Prosegur ADR", currency="USD", accounting_standard="ifrs-full",
                             detail={"source": Source.SEC_XBRL.value, "insurance_tags": {}} | versions()))
    s.replace_facts("cik:9", Source.SEC_XBRL,
                    [replace(f, company_id="cik:9", source=Source.SEC_XBRL) for f in facts()])
    s.close()
    return env


def test_a_linked_company_read_from_its_esef_report_has_parts(tmp_path, pdf):
    env = linked_world(tmp_path, "esef_xbrl")
    assert lender(env, pdf)[0] == 0
    code, out = run(env, *record(pdf))
    assert code == 0, out
    assert out["currency"] == "EUR"


def test_a_linked_company_read_from_its_sec_filing_has_no_parts(tmp_path, pdf):
    env = linked_world(tmp_path, "sec_xbrl")
    assert lender(env, pdf)[1]["error"] == "parts_not_for_sec_filer"
    assert run(env, *record(pdf))[1]["error"] == "parts_not_for_sec_filer"
    assert "may_hold_a_part" not in run(env, "gaps", "PSG")[1]


def test_a_company_with_no_stored_source_counts_as_an_sec_filer():
    with pytest.raises(parts.PartError) as caught:
        parts.check_filer(Company("cik:3", "Old", currency="USD", accounting_standard="ifrs-full"))
    assert caught.value.code == "parts_not_for_sec_filer"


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
    # surplus property may sit in the plant of the balance sheet, tagged or not as investment property
    ("property", SIGNS, {"ppe_net": 1000}, 49_369_000),
    ("property", {}, {"ppe_net": 1000, "goodwill": 16}, 1000),
    # neither line: what total assets leave after the lines that cannot hold it
    ("property", {}, {"goodwill": 16}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 16),
    ("financial", {}, {"ppe_net": 1000}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("financial", {TOTAL_TAG: "100"}, {"other_current_financial_assets": 1, "marketable_current": 20,
                                       "marketable_noncurrent": 300}, 421),
    # deposits may hold a part too, with tags and without them; a property cannot be there
    ("financial", {TOTAL_TAG: "100"}, {"other_current_financial_assets": 1, "liquid_investments": 5000},
     5101),
    ("financial", {}, {"liquid_investments": 5000, "ppe_net": 1000},
     4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("property", {}, {"goodwill": 16, "liquid_investments": 5000},
     4_911_685_000 - 1_180_348_000 - 260_716_000 - 16 - 5000)])
def test_the_ceiling_of_each_way_of_holding(held, signs, lines, most):
    assert parts.ceiling(with_lines(**lines), signs, 2025, held) == most


CURRENT_LINES = {"other_current_financial_assets": 1, "marketable_current": 20, "liquid_investments": 5000,
                 "marketable_noncurrent": 300}


@pytest.mark.parametrize(("held", "line", "signs", "lines", "most"), [
    ("financial", "noncurrent", {TOTAL_TAG: "100"}, CURRENT_LINES, 400),
    ("financial", "liquid", {TOTAL_TAG: "100"}, CURRENT_LINES, 5020),  # what liquid() reads besides the cash
    ("financial", "current", {TOTAL_TAG: "100"}, CURRENT_LINES, 1),  # which no net debt takes off
    ("financial", "unknown", {TOTAL_TAG: "100"}, CURRENT_LINES, 5421),  # all of the above
    ("property", "investment_property", SIGNS, {"ppe_net": 1000}, 49_368_000),
    ("property", "plant", SIGNS, {"ppe_net": 1000}, 1000),
    ("property", "unknown", SIGNS, {"ppe_net": 1000}, 49_369_000),
    # nothing says what is in the line: as much as for a line that is not known
    ("financial", "noncurrent", {}, {"ppe_net": 1000}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("financial", "liquid", {}, {"ppe_net": 1000}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("financial", "current", {}, {"ppe_net": 1000}, 4_911_685_000 - 1_180_348_000 - 260_716_000 - 1000),
    ("property", "investment_property", {}, {"ppe_net": 1000}, 1000),
    ("property", "plant", SIGNS, {}, 49_368_000)])
def test_the_ceiling_of_the_line_it_is_in(held, line, signs, lines, most):
    assert parts.ceiling(with_lines(**lines), signs, 2025, held, line) == most


@pytest.mark.parametrize("line", ["noncurrent", "unknown"])
def test_the_ceiling_is_generous_where_the_named_line_is_prudent(line):
    # "other" non-current financial assets may hold the stakes at fair value or not: a part is refused only
    # when it surely does not fit
    signs = {"ifrs-full:OtherNoncurrentFinancialAssets": "100", OCI_EQUITY: "50"}
    assert parts.ceiling(with_lines(), signs, 2025, "financial", line) == 150


def test_the_parts_of_one_line_fit_together_in_it(store, pdf):
    lend(store, pdf)
    signs = {TOTAL_TAG: "180000000"}
    add(store, pdf, signs=signs)  # 172,812 thousands, in the non-current ones
    with pytest.raises(parts.PartError) as caught:
        other(store, pdf, signs=signs)
    assert caught.value.code == "group_part_too_large"
    grid = with_lines(marketable_current=30_000_000)
    with pytest.raises(parts.PartError) as caught:
        other(store, pdf, signs=signs, grid=grid, line="liquid")  # 36,000 thousands
    assert caught.value.code == "group_part_too_large" and "of the liquid line" in str(caught.value)
    other(store, pdf, signs=signs, grid=with_lines(marketable_current=40_000_000), line="liquid")


@pytest.mark.parametrize("first", ["noncurrent", "unknown"])
def test_all_the_parts_of_one_way_fit_whatever_the_order_they_are_recorded_in(store, pdf, first):
    lend(store, pdf)
    signs = {TOTAL_TAG: "200000000"}  # 172,812 fits and 36,000 fits, the two do not
    two = {"noncurrent": lambda: add(store, pdf, signs=signs),
           "unknown": lambda: other(store, pdf, signs=signs, line="unknown")}
    two.pop(first)()
    with pytest.raises(parts.PartError) as caught:
        two.popitem()[1]()
    assert caught.value.code == "group_part_too_large" and "in all" in str(caught.value)


def test_a_part_that_does_not_fit_its_own_line_says_that_line(store, pdf):
    lend(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, line="current", grid=with_lines(other_current_financial_assets=1_000_000))
    assert "of the current line" in str(caught.value)


@pytest.mark.parametrize(("held", "line"), [
    ("financial", None), ("financial", "plant"), ("financial", "investment_property"),
    ("financial", "Current"), ("property", None), ("property", "current"), ("property", "noncurrent"),
    ("property", "liquid"),
    ("associate", "noncurrent"), ("associate", "unknown"), ("consolidated", "unknown")])
def test_the_line_of_the_balance_is_asked_where_two_hold_it_and_only_there(store, pdf, held, line):
    lend(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, held=held, line=line)
    assert caught.value.code == "usage" and "--line" in str(caught.value)


def test_the_own_value_has_no_line(store, pdf):
    lend(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, own=True, held=None, carrying=None, line="unknown", quotes=[SHARES, PRICE])
    assert caught.value.code == "usage"


@pytest.mark.parametrize(("held", "line"), [("financial", "current"), ("financial", "liquid"),
                                            ("financial", "unknown"), ("property", "plant"),
                                            ("associate", None)])
def test_the_line_is_stored_with_the_record(store, pdf, held, line):
    lend(store, pdf)
    grid = with_lines(marketable_current=200_000_000, other_current_financial_assets=200_000_000,
                      ppe_net=200_000_000)
    row = add(store, pdf, held=held, line=line, grid=grid, signs={})
    assert row.line == line and row.as_entry()["line"] == line
    assert [p.line for p in parts.group_parts_for(store, LEI)] == [line]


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
    hedged = ["Inchcape carrying amount of the shares 70,000", "Telefonica hedge carrying amount (50,000)"]
    other(store, pdf, signs=signs, name="Third", carrying="70000@3", less="50,000@1", quotes=hedged)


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
    store.upsert_company(Company("lei:SUB", "Telefonica", currency="EUR"))
    # what it owns is in every line of the group, goodwill among them: it has no carrying amount to fit
    add(store, pdf, held="consolidated", carrying=None, share="0.87",
        sub=parts.Sub("lei:SUB", "EUR", "2025-12-31", "Telefonica"),
        quotes=[SHARES, PRICE, "Telefonica owned in per cent 0.87"], signs={TOTAL_TAG: "1"},
        grid=with_lines(goodwill="4900000000"))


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


# ---- an amount taken off ---------------------------------------------------------------------


def report(tmp_path, *rows, name="report.pdf"):
    """A one-page report of these rows, with the sentence the lender answer quotes."""
    return make_pdf(tmp_path / name, [page("Stakes", *rows, (NONE_LENDS, None))])


SHARES_ROW = (f"Telefonica shares held {CLOSE}", "49,545,262")
PRICE_ROW = (f"Telefonica price {CLOSE}", "3.488")
CARRYING_ROW = ("Telefonica shares carrying amount", "172,812")


@pytest.mark.parametrize("less", ["172,812", "200,000"])
def test_what_is_taken_off_is_less_than_the_carrying_amount(store, tmp_path, less):
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, CARRYING_ROW, ("Telefonica hedge to take off", "200,000"))
    lend(store, pdf)
    refused(store, pdf, "usage", less=less,
            quotes=[SHARES, PRICE, CARRYING, "Telefonica hedge to take off 200,000"])


# ---- every quotation that prints a figure ----------------------------------------------------


OLD = "Telefonica stake value at 31 December 2024"


def test_every_quotation_that_prints_the_value_is_of_the_close(store, tmp_path):
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, (OLD, "172,812"), CARRYING_ROW)
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", value="172812",
            quotes=[SHARES, PRICE, f"{OLD} 172,812", CARRYING])


def test_the_printed_value_needs_the_close_named_on_its_page(store, tmp_path):
    bare = ("Telefonica stake value", "172,812")
    pdf = make_pdf(tmp_path / "two.pdf", [
        page("Stakes", SHARES_ROW, PRICE_ROW, CARRYING_ROW, (NONE_LENDS, None)),
        page("Summary of the stakes held by the group", bare,
             ("The stakes listed here are those the directors regard as long term", None))])
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", value="172812@2",
            quotes=[SHARES, PRICE, CARRYING, " ".join(bare)])


def test_every_quotation_that_prints_the_price_is_of_the_close(store, tmp_path):
    old = "Telefonica price at 31 December 2024"
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, (old, "3.488"), CARRYING_ROW)
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", quotes=[SHARES, PRICE, f"{old} 3.488", CARRYING])


@pytest.mark.parametrize(("label", "changes"), [
    ("Telefonica shares held at 31 December 2024", dict(quoted="shares")),
    ("Telefonica shares of the 2024 report", dict(quoted="shares")),
    ("Telefonica carrying amount at 31 December 2024", dict(quoted="carrying")),
    ("Telefonica carrying amount at 31 December 2024", dict(quoted="carrying", method="book")),
    ("Telefonica hedge at 31 December 2024", dict(quoted="less"))])
def test_a_quotation_of_another_day_backs_no_figure(store, tmp_path, label, changes):
    quoted = changes.pop("quoted")
    figure = {"shares": "49,545,262", "carrying": "172,812", "less": "50,000"}[quoted]
    rows = {"shares": SHARES_ROW, "price": PRICE_ROW, "carrying": CARRYING_ROW,
            "less": ("Telefonica hedge", "50,000")} | {quoted: (label, figure)}
    pdf = report(tmp_path, *rows.values())
    lend(store, pdf)
    book_only = changes.get("method") == "book"
    said = {role: " ".join(row) for role, row in rows.items()
            if (role != "less" or quoted == "less") and (not book_only or role == "carrying")}
    args = changes | (dict(less="50,000") if quoted == "less" else {})
    if book_only:
        args |= dict(shares=None, price=None)
    refused(store, pdf, "group_part_date_not_close", quotes=list(said.values()), **args)


def test_a_figure_printed_with_a_minus_is_dated_too(store, tmp_path):
    label = "Telefonica hedge at 31 December 2024"
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, CARRYING_ROW, (label, "-50,000"))
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", less="50,000",
            quotes=[SHARES, PRICE, CARRYING, f"{label} -50,000"])


def test_the_quotation_of_the_shares_need_not_name_the_close(store, tmp_path):
    pdf = report(tmp_path, ("Telefonica shares held", "49,545,262"), PRICE_ROW, CARRYING_ROW)
    lend(store, pdf)
    add(store, pdf, quotes=["Telefonica shares held 49,545,262", PRICE, CARRYING])


@pytest.mark.parametrize(("role", "label"), [
    ("carrying", "Telefonica carrying amount of the 2019 purchase"),
    ("less", "Telefonica hedge of 2019")])
def test_a_loose_year_dates_a_carrying_amount_and_what_is_taken_off(store, tmp_path, role, label):
    figure = {"carrying": "172,812", "less": "50,000"}[role]
    rows = {"shares": SHARES_ROW, "price": PRICE_ROW, "carrying": CARRYING_ROW} | {role: (label, figure)}
    pdf = report(tmp_path, *rows.values())
    lend(store, pdf)
    args = {"less": "50,000"} if role == "less" else {}
    refused(store, pdf, "group_part_date_not_close", quotes=[" ".join(r) for r in rows.values()], **args)


def test_the_shares_a_subsidiary_issued_are_dated_as_shares():
    figures = {"issued": parts.Part("1,000", 1, "units")}
    with pytest.raises(parts.PartError) as caught:
        parts._check_date(figures, {1: ["Shares issued in 2024 1,000"]}, {1: ()}, date(2025, 12, 31))
    assert caught.value.code == "group_part_date_not_close"


def test_the_refusal_of_a_date_says_to_shorten_the_quotation(store, pdf):
    lend(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, price="70.00", quotes=[SHARES, "Exor closing price in March 2026 70.00", CARRYING])
    assert "shorter quotation" in str(caught.value)


# ---- the dates of a quotation ----------------------------------------------------------------


@pytest.mark.parametrize(("text", "figure", "other"), [
    ("Telefonica shares 2024 49,545,262", "49,545,262", True),
    ("price 3.488 (FY 1999)", "3.488", True),
    ("2025 price 3.488", "3.488", False),
    ("shares held 2024", "2024", False),  # the figure itself
    ("value 172,812 of which 2,024", "172,812", False),
    ("value 172,812 and 2024.5", "172,812", False),
    ("note 2019", None, False)])  # only beside a price, a value or a number of shares
def test_a_loose_year_beside_a_figure_is_another_date(text, figure, other):
    assert parts.other_date(text, date(2025, 12, 31), figure) == other


@pytest.mark.parametrize("text", [
    "31 Dez 2024", "Dezember 2024", "Okt 2025", "31. März 2025", "31 mrz 2025", "déc 2024", "janv 2026",
    "juil 2025", "30 gen 2025", "mag 2025", "giu 2025", "lug 2025", "set 2025", "ott 2025", "12 ago 2025",
    "1st of December", "1st of December 2025", "31º de diciembre de 2024", "1° dicembre 2025",
    "31 December of 2024", "December of 2024", "2024/12/31", "2025/06/30", "06/2025", "12/2024",
    "Dec '24", "Dec ’24", "31 Dec '24", "December 31, '24", "31–Dec–24", "Q1 2026", "3Q 2025", "Q4 '24",
    "average price", "mean price", "precio medio", "cotización media", "Durchschnittskurs", "cours moyen",
    "price as at the date of this report", "the current share price", "the latest price", "precio actual"])
def test_another_way_of_writing_another_day(text):
    assert parts.other_date(text, date(2025, 12, 31)), text


@pytest.mark.parametrize("text", [
    "31 Dezember 2025", "31st of December 2025", "31º de diciembre", "2025-12-31", "2025/12/31", "12/2025",
    "Dec '25", "31 déc 2025", "Q4 2025", "31 dic. 2025"])
def test_another_way_of_writing_the_close(text):
    end = date(2025, 12, 31)
    assert parts.names_close(text, end) and not parts.other_date(text, end), text


@pytest.mark.parametrize("text", ["May 3.488 each", "7.60 marked up", "the means of the group",
                                  "a dividend of 12.50"])
def test_what_looks_like_a_date_and_is_not(text):
    assert not parts.other_date(text, date(2025, 12, 31)), text


# ---- one part, however it is typed -----------------------------------------------------------


def test_one_stake_typed_by_value_is_the_one_typed_by_shares(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    refused(store, pdf, "group_part_exists", name="Telefonica SA", shares=None, price=None, value="172812",
            quotes=[VALUE, CARRYING])


def test_one_stake_in_other_scales_and_pages_is_one_stake(store, tmp_path):
    pdf = make_pdf(tmp_path / "two.pdf", [
        page("Stakes", SHARES_ROW, PRICE_ROW, CARRYING_ROW, (NONE_LENDS, None)),
        page("Summary of the stakes", ("Telefonica thousands of shares held", "49,545"),
             ("Telefonica carrying amount in millions", "172.8"), PRICE_ROW)])
    lend(store, pdf)
    add(store, pdf)
    refused(store, pdf, "group_part_exists", name="Telefonica SA", shares="49,545@2:thousands",
            price="3.488@2", carrying="172.8@2:millions",
            quotes=["Telefonica thousands of shares held 49,545", PRICE,
                    "Telefonica carrying amount in millions 172.8"])


def test_the_same_shares_with_another_carrying_amount_are_another_part(store, pdf):
    lend(store, pdf)
    add(store, pdf)
    add(store, pdf, name="Telefonica lot B", carrying="36000@2", quotes=[SHARES, PRICE, OTHER_STAKE])


def test_an_equal_carrying_amount_of_another_stake_is_another_part(store, tmp_path):
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, CARRYING_ROW, (f"Other shares held {CLOSE}", "20,000,000"))
    lend(store, pdf)
    signs = {TOTAL_TAG: "400000000"}
    add(store, pdf, signs=signs)
    add(store, pdf, signs=signs, name="Other", shares="20000000",
        quotes=[f"Other shares held {CLOSE} 20,000,000", PRICE, CARRYING])


@pytest.mark.parametrize("role", ["value", "shares"])
def test_a_part_with_no_carrying_amount_is_told_by_its_figure_and_page(store, pdf, role):
    lend(store, pdf)
    first = add(store, pdf, value="172812", quotes=[SHARES, PRICE, VALUE, CARRYING])
    figures = {role: first.figures[role]}
    bare = replace(first, figures=figures)
    with pytest.raises(parts.PartError) as caught:
        parts._check_once([bare], "Other", False, figures)
    assert caught.value.code == "group_part_exists"
    typed = {role: replace(figures[role], figure=f"{Decimal(figures[role].figure):,f}")}
    assert typed != figures
    with pytest.raises(parts.PartError):
        parts._check_once([bare], "Other", False, typed)


# ---- the scale of a number of shares ---------------------------------------------------------


@pytest.fixture
def counts(tmp_path):
    return report(tmp_path, (f"Telefonica shares held {CLOSE}", "49,545"), PRICE_ROW, CARRYING_ROW,
                  (f"Other shares held {CLOSE}", "9,999,999"), (f"Third shares held {CLOSE}", "10,000,000"))


@pytest.mark.parametrize(("shares", "label"), [("49,545", "Telefonica"), ("9,999,999", "Other")])
def test_a_short_count_under_a_scale_says_its_own(store, counts, shares, label):
    lend(store, counts)
    with pytest.raises(parts.PartError) as caught:
        add(store, counts, shares=shares,
            quotes=[f"{label} shares held {CLOSE} {shares}", PRICE, CARRYING])
    assert caught.value.code == "usage" and ":thousands" in str(caught.value), str(caught.value)


@pytest.mark.parametrize(("shares", "label", "scale", "amount"), [
    ("49,545@1:thousands", "Telefonica", "thousands", "49545000"),
    ("49,545@1:units", "Telefonica", "thousands", "49545"),
    ("49,545", "Telefonica", "units", "49545"),
    ("10,000,000", "Third", "thousands", "10000000")])
def test_a_count_that_says_its_scale_or_needs_none(store, counts, shares, label, scale, amount):
    lend(store, counts)
    figure = shares.split("@")[0]
    carrying = f"172,812@1:{scale}"  # a figure under a scale would make a short count say its own
    row = add(store, counts, name=label, shares=shares, scale=scale, carrying=carrying,
              quotes=[f"{label} shares held {CLOSE} {figure}", PRICE, CARRYING])
    assert row.as_entry()["amounts"]["shares"] == amount


def test_the_shares_a_subsidiary_issued_say_their_scale_too():
    figures = {"issued": parts.Part("49,545", 1, "units")}
    with pytest.raises(parts.PartError) as caught:
        parts._check_counts({"issued": "49,545"}, figures, "thousands")
    assert caught.value.code == "usage"


def test_the_usage_says_how_to_give_a_scale_and_pence(tmp_path):
    env = command_world(tmp_path)
    said = run(env, "group-part", "PSG")[1]["message"]
    assert ":thousands" in said and ":pence" in said


# ---- a price in pence ------------------------------------------------------------------------


def pence_report(tmp_path, unit):
    return report(tmp_path, SHARES_ROW, (f"Telefonica price {CLOSE}", f"936.0{unit}"), CARRYING_ROW,
                  (f"Telefonica stake value {CLOSE}", "464,671"))


@pytest.mark.parametrize("unit", ["p", " pence"])
def test_a_price_in_pence_is_a_hundredth(store, tmp_path, unit):
    pdf = pence_report(tmp_path, unit)
    lend(store, pdf)
    quotes = [SHARES, f"Telefonica price {CLOSE} 936.0{unit}", CARRYING]
    refused(store, pdf, "usage", price="936.0", quotes=quotes, currency="GBP")
    refused(store, pdf, "usage", price="936.0@1", quotes=quotes, currency="GBP")
    entry = add(store, pdf, price="936.0@1:pence", quotes=quotes, currency="GBP").as_entry()
    assert entry["amounts"]["price"] == "9.36" and entry["value"] == "463743652.32"
    assert entry["figures"]["price"]["scale"] == "pence"


@pytest.mark.parametrize(("before", "after"), [
    ("", "p"), ("", " p"), ("", " pence"), ("", " penny"), ("", " GBp"), ("", " GBX"),
    (" GBp", ""), (" GBX", ""), (" (p)", ""), (" (pence)", ""), (" pence", "")])
def test_pence_beside_a_price_asks_for_pence_whatever_scale_is_said(store, tmp_path, before, after):
    row = (f"Telefonica price {CLOSE}{before}", f"936.0{after}")
    pdf = report(tmp_path, SHARES_ROW, row, CARRYING_ROW)
    lend(store, pdf)
    for price in ("936.0", "936.0@1:units"):
        with pytest.raises(parts.PartError) as caught:
            add(store, pdf, price=price, currency="GBP", quotes=[SHARES, " ".join(row), CARRYING])
        assert caught.value.code == "usage" and ":pence" in str(caught.value), str(caught.value)


@pytest.mark.parametrize(("before", "after"), [
    ("", " GBP"), (" GBP", ""), (" (GBP)", ""), ("", " per share")])
def test_pounds_beside_a_price_are_not_pence(store, tmp_path, before, after):
    row = (f"Telefonica price {CLOSE}{before}", f"936.0{after}")
    pdf = report(tmp_path, SHARES_ROW, row, CARRYING_ROW)
    lend(store, pdf)
    quotes = [SHARES, " ".join(row), CARRYING]
    entry = add(store, pdf, price="936.0", currency="GBP", quotes=quotes).as_entry()
    assert entry["amounts"]["price"] == "936.0"


@pytest.mark.parametrize("currency", ["GBX", "GBp", "GBx"])
def test_pence_is_no_currency(store, pdf, currency):
    lend(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, currency=currency)
    said = str(caught.value)
    assert caught.value.code == "group_part_currency" and ":pence" in said and "GBP" in said, said


@pytest.mark.parametrize("currency", [None, "USD"])
def test_only_a_price_in_pounds_is_in_pence(store, tmp_path, currency):
    pdf = pence_report(tmp_path, "p")
    lend(store, pdf)
    refused(store, pdf, "group_part_currency", price="936.0@1:pence", currency=currency,
            quotes=[SHARES, f"Telefonica price {CLOSE} 936.0p", CARRYING])


def test_the_rounding_of_a_price_in_pence_is_in_pence(store, tmp_path):
    pdf = pence_report(tmp_path, "p")
    lend(store, pdf)
    refused(store, pdf, "group_part_figures_disagree", price="936.0@1:pence", value="464671",
            currency="GBP", quotes=[SHARES, f"Telefonica price {CLOSE} 936.0p", CARRYING,
                    f"Telefonica stake value {CLOSE} 464,671"])


@pytest.mark.parametrize("changes", [dict(price="3.488@1:thousands"), dict(shares="49,545,262@1:pence"),
                                     dict(carrying="172,812@1:pence")])
def test_pence_is_of_a_price_and_a_price_has_no_other_scale(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **changes)


# ---- what is printed says the rounding -------------------------------------------------------


@pytest.mark.parametrize(("share", "fits"), [("81.45", True), ("100", True), ("101", False)])
def test_a_share_is_a_percentage_of_the_capital(store, tmp_path, share, fits):
    row = ("The group owns of its shares", share)
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, CARRYING_ROW, row)
    lend(store, pdf)
    args = dict(share=share, quotes=[SHARES, PRICE, CARRYING, " ".join(row)])
    if fits:
        amounts = add(store, pdf, **args).as_entry()["amounts"]
        assert Decimal(amounts["share"]) == Decimal(share) / 100
    else:
        refused(store, pdf, "usage", **args)


@pytest.mark.parametrize(("printed", "typed", "fits"), [
    ("3.488", "3.4880", True), ("3.488", "3.488", True),
    ("3.4880", "3.488", False), ("3.4880", "3.4880", False)])
def test_the_rounding_is_that_of_the_figures_as_printed(store, tmp_path, printed, typed, fits):
    stake_value = (f"Telefonica stake value {CLOSE}", "172,823,874")
    pdf = report(tmp_path, SHARES_ROW, (f"Telefonica price {CLOSE}", printed), CARRYING_ROW, stake_value)
    lend(store, pdf)
    args = dict(price=typed, value="172,823,874@1:units",
                quotes=[SHARES, f"Telefonica price {CLOSE} {printed}", CARRYING, " ".join(stake_value)])
    if fits:
        assert add(store, pdf, **args).figures["price"].figure == printed
    else:
        refused(store, pdf, "group_part_figures_disagree", **args)


def test_the_rounding_of_the_printed_value_counts(store, tmp_path):
    millions = (f"Telefonica stake value in millions {CLOSE}", "173")
    pdf = report(tmp_path, SHARES_ROW, PRICE_ROW, CARRYING_ROW, millions)
    lend(store, pdf)
    row = add(store, pdf, value="173@1:millions", quotes=[SHARES, PRICE, CARRYING, " ".join(millions)])
    assert row.value == Decimal("173000000")


# ---- the marks of a page ---------------------------------------------------------------------


NOTED_ROWS = [("Total assets of the group", "4.911.685.000"),
              ("Telefonica carrying amount note 7", "172.812"),
              ("Telefonica amount at 31 December 2024 note 7", "172.812")]


@pytest.mark.parametrize(("row", "code"), [(1, None), (2, "group_part_date_not_close")])
def test_a_figure_beside_a_note_is_read_with_the_marks_of_its_page(store, tmp_path, row, code):
    pdf = report(tmp_path, *NOTED_ROWS)
    lend(store, pdf)
    args = dict(method="book", shares=None, price=None, quotes=[" ".join(NOTED_ROWS[row])])
    if code is None:
        assert add(store, pdf, **args).as_entry()["amounts"]["carrying"] == "172812000"
    else:
        refused(store, pdf, code, **args)


# ---- a company stored by an older mapping ----------------------------------------------------


def outdate(tmp_path):
    s = Store(tmp_path / "data" / "valor.sqlite")
    company = s.company("PSG")
    s.upsert_company(replace(company, detail=company.detail | {"mapping_version": "0"}))
    s.close()


def test_an_older_mapping_asks_for_the_fetch_before_any_record(tmp_path, pdf):
    env = command_world(tmp_path)
    assert lender(env, pdf)[0] == 0
    code, row = run(env, *record(pdf))
    assert code == 0, row
    outdate(tmp_path)
    assert lender(env, pdf)[1]["error"] == "stale_data"
    assert run(env, *record(pdf, "--held", "associate"))[1]["error"] == "stale_data"
    assert run(env, "group-part", "PSG", "remove", str(row["id"]))[0] == 0


# ---- two commands at once --------------------------------------------------------------------


@pytest.fixture
def second(store, monkeypatch):
    """Another command on the same database, which gives up at once when it is locked."""
    monkeypatch.setattr(store_module, "BUSY_TIMEOUT", 0.1)
    other_store = Store(store.path)
    yield other_store
    other_store.close()


def interleave(monkeypatch, store, function, meanwhile):
    """``meanwhile`` runs once, right after ``parts.function`` is first called with ``store``."""
    real = getattr(parts, function)
    ran: list = []

    def wrapped(first, *args, **kwargs):
        found = real(first, *args, **kwargs)
        if not ran and store in (first, *args):
            ran.append(None)
            try:
                meanwhile()
            except store_module.StoreError as exc:
                ran[0] = exc
        return found

    monkeypatch.setattr(parts, function, wrapped)
    return ran


@pytest.mark.parametrize("changes", [
    dict(name="Telefonica SA"),
    dict(name="Other", method="book", shares=None, price=None, carrying="36000", page=2,
         quotes=[OTHER_STAKE])])
def test_the_parts_in_force_cannot_change_under_a_record(store, pdf, second, monkeypatch, changes):
    lend(store, pdf)
    signs = {TOTAL_TAG: "200000000"}
    ran = interleave(monkeypatch, store, "group_parts_for", lambda: add(second, pdf, signs=signs, **changes))
    add(store, pdf, signs=signs)
    assert isinstance(ran[0], store_module.StoreError)
    assert [p.name for p in parts.group_parts_for(store, LEI)] == ["Telefonica"]


def test_the_lender_answer_is_read_again_under_the_write_lock(store, pdf, second, monkeypatch):
    lend(store, pdf)
    interleave(monkeypatch, store, "_check_owner", lambda: lend(second, pdf, "material"))
    refused(store, pdf, "financial_part_consolidated")
    assert parts.group_parts_for(store, LEI) == []


def test_no_part_is_recorded_while_material_is_being_answered(store, pdf, second, monkeypatch):
    lend(store, pdf)
    ran = interleave(monkeypatch, store, "group_parts_for", lambda: add(second, pdf))
    lend(store, pdf, "material")
    assert isinstance(ran[0], store_module.StoreError)
    assert parts.group_parts_for(store, LEI) == []


def test_the_same_shares_and_carrying_amount_are_one_stake_whatever_the_value(store, pdf):
    lend(store, pdf)
    first = add(store, pdf)
    with pytest.raises(parts.PartError) as caught:
        parts._check_once([replace(first, value=first.value * 2)], "Other", False, first.figures,
                          total=first.value)
    assert caught.value.code == "group_part_exists"


# ---- the second round of the review ----------------------------------------------------------


def test_the_printing_with_the_most_decimals_says_the_rounding(store, tmp_path):
    price = (f"Telefonica price {CLOSE}", "5.00")
    note = ("Note number of the stake", "5")
    stake = (f"Telefonica stake value {CLOSE}", "260,000")  # 5 % off shares by price
    pdf = report(tmp_path, SHARES_ROW, price, note, CARRYING_ROW, stake)
    lend(store, pdf)
    refused(store, pdf, "group_part_figures_disagree", price="5.00", value="260000",
            quotes=[SHARES, " ".join(price), " ".join(note), CARRYING, " ".join(stake)])


@pytest.mark.parametrize(("value", "carrying"), [("21", "13"), ("20", "13"), ("21", "12")])
def test_figures_one_unit_of_their_last_digit_apart_are_two_stakes(store, tmp_path, value, carrying):
    a = (("Stake A value " + CLOSE, "20"), ("Stake A carrying amount", "12"))
    b = (("Stake B value " + CLOSE, value), ("Stake B carrying amount", carrying))
    pdf = report(tmp_path, *a, *b)
    lend(store, pdf)
    for name, rows, figures in (("A", a, ("20", "12")), ("B", b, (value, carrying))):
        add(store, pdf, name=name, shares=None, price=None, value=figures[0], carrying=figures[1],
            scale="millions", quotes=[" ".join(r) for r in rows])
    assert [p.name for p in parts.group_parts_for(store, LEI)] == ["A", "B"]


@pytest.mark.parametrize("role", ["shares", "issued"])
@pytest.mark.parametrize(("text", "whole"), [
    ("49545262.5", False), ("1.5", False), ("49,545.2625@1:thousands", False),
    ("49,545.262@1:thousands", True), ("1,234.5@1:thousands", True)])
def test_a_number_of_shares_is_whole(role, text, whole):
    if whole:
        assert parts.amount(role, parts._figure(role, text, 1, "units")) % 1 == 0
    else:
        with pytest.raises(parts.PartError) as caught:
            parts._figure(role, text, 1, "units")
        assert caught.value.code == "usage" and "whole" in str(caught.value), str(caught.value)


@pytest.mark.parametrize("changes", [
    dict(carrying="172,812@1:thousands"),
    dict(carrying="172,812", less="50,000@1:thousands"),
    dict(carrying="172,812", value="172,812@1:millions")])
def test_a_short_count_says_its_scale_when_another_figure_has_one(store, counts, changes):
    lend(store, counts)
    with pytest.raises(parts.PartError) as caught:
        add(store, counts, shares="49,545", scale="units",
            quotes=[f"Telefonica shares held {CLOSE} 49,545", PRICE, CARRYING], **changes)
    assert caught.value.code == "usage" and ":thousands" in str(caught.value), str(caught.value)


def test_a_price_in_pence_is_no_scale_of_money(store, tmp_path):
    shares = (f"Telefonica shares held {CLOSE}", "49,545")
    price = (f"Telefonica price {CLOSE}", "936.0p")
    pdf = report(tmp_path, shares, price, CARRYING_ROW)
    lend(store, pdf)
    row = add(store, pdf, shares="49,545", price="936.0@1:pence", currency="GBP", scale="units",
              quotes=[" ".join(shares), " ".join(price), CARRYING])
    assert row.as_entry()["amounts"]["shares"] == "49545"


DEC = date(2025, 12, 31)
JAN = date(2026, 1, 31)


@pytest.mark.parametrize("text", [
    "Q3 2025", "Q4 2024", "1H 2025", "H1 2025", "1H25", "9M 2025", "9M25", "FY24", "2T 2025", "S1 2025",
    "1. HJ 2025", "primer semestre 2025", "1er trimestre 2025", "1. Quartal 2025", "erstes Halbjahr 2025",
    "primo trimestre 2025", "second quarter of 2025", "first half 2025", "nine months 2025",
    "nueve meses de 2025", "ejercicio 2024", "fiscal year 2024", "2023/24", "H2 2024",
    "mid-March", "in March", "at the end of March", "a finales de marzo", "à fin mars", "Ende März",
    "a fine marzo", "31/03", "30/6",
    "today", "the price at the time of writing", "latest closing price", "date of signature",
    "a la fecha de este informe", "a fecha de hoy", "cours actuel", "aktueller Kurs",
    "quotazione attuale", "VWAP", "Ø 3.488", "Ø-Kurs", "Jahresmittelkurs", "Mittelkurs",
    "Jahresdurchschnitt", "Durchschnittskurs",
    "precio medio", "cotización media", "cambio medio", "valor medio", "media de la cotización",
    "prezzo medio", "mean price", "mean value", "mean share price"])
def test_the_last_ways_of_telling_of_another_day(text):
    assert parts.other_date(text, DEC, "3.488", 2025), text


@pytest.mark.parametrize("text", [
    "Q4 2025", "4T 2025", "H2 2025", "2S 2025", "12M 2025", "FY2025", "FY25", "ejercicio 2025",
    "fiscal year 2025", "2024/25", "cuarto trimestre de 2025", "4e trimestre 2025", "2. Halbjahr 2025",
    "secondo semestre 2025", "mid-December", "in December", "31/12", "12/31",
    "FCC Medio Ambiente", "Prisa Media", "Prisa Media price", "a means of 3m shares", "Ørsted price",
    "3.488 per share"])
def test_the_last_things_that_are_not_another_day(text):
    assert not parts.other_date(text, DEC, "3.488", 2025), text


@pytest.mark.parametrize(("text", "other"), [
    ("FY2025", False), ("FY25", False), ("fiscal year 2025", False), ("ejercicio 2025", False),
    ("ejercicio de 2025", False), ("2025/26", False), ("FY2025/26", False), ("2026", False),
    ("FY2024", True), ("ejercicio 2024", True), ("2025", True), ("2024/25", True), ("Q4 2025", True)])
def test_a_fiscal_year_that_ends_after_new_year(text, other):
    assert parts.other_date(text, JAN, "3.488", 2025) == other, text


@pytest.mark.parametrize(("label", "fits"), [("FY2025", True), ("FY2024", False)])
def test_the_fiscal_year_of_the_record_dates_its_figures(store, tmp_path, label, fits):
    end = "at 31 January 2026"
    rows = [(f"Telefonica shares held {end}", "49,545,262"), (f"Telefonica price {end}", "3.488"),
            (f"Telefonica carrying amount {label}", "172,812")]
    pdf = report(tmp_path, *rows)
    lend(store, pdf)
    args = dict(grid=Grid([replace(f, period_end="2026-01-31") for f in facts()]),
                quotes=[" ".join(r) for r in rows])
    if fits:
        add(store, pdf, **args)
    else:
        refused(store, pdf, "group_part_date_not_close", **args)


@pytest.mark.parametrize("text", ["Q4 2025", "2S 2025", "31/12"])
def test_a_period_or_a_day_and_month_of_the_close_names_it(text):
    assert parts.names_close(text, DEC)


def test_a_month_after_a_preposition_does_not_name_the_close():
    assert not parts.names_close("in December", DEC)


def test_a_part_of_today_writes_no_place_and_no_sign_of_its_own(store, pdf):
    lend(store, pdf)
    row = add(store, pdf)
    stored = json.loads(store.conn.execute("SELECT figures FROM group_part").fetchone()["figures"])
    for figures in (stored, row.as_entry()["figures"]):
        assert {role: sorted(part) for role, part in figures.items()} == {
            role: ["figure", "page", "scale"] for role in ("shares", "price", "carrying")}
