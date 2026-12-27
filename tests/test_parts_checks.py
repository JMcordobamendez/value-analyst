"""Own market value, a consolidated subsidiary and swapped names (spec of the sum of the parts, B)."""

from dataclasses import replace
from decimal import Decimal

import pytest
from pdf_support import make_pdf
from test_parts_record import CLOSE, NONE_LENDS, facts, general
from test_printed import LEI, page
from test_printed_cli import run
from test_store import _dump

from valor import parts
from valor.calc import Grid
from valor.chart import load_ifrs, load_us_gaap
from valor.cli import build_parser
from valor.model import Source
from valor.runfile import sha256_file
from valor.store import Company, Document, Store

SUB = parts.Sub("lei:CASH", "EUR", "2025-12-31", "Prosegur Cash")
BEFORE = "at 31 December 2024"
FLOATED = "The group floated the subsidiary in 2017"
# the holdings table of Industrivärden: the second row of pages 1 and 2 has the names swapped
PAGES = [
    page("Holdings",
         ("Skanska class A", "12,667,500"), ("Skanska class B", "19,500,000"),
         ("Skanska all classes", "32,167,500"),
         ("Ericsson class A", "86,052,615"), (f"Skanska price {CLOSE}", "245.00"),
         (f"Ericsson price {CLOSE}", "90.50"), ("Skanska stake per cent", "7.7"),
         ("Ericsson stake per cent", "2.6"), ("Skanska carrying amount", "7,881,000"),
         ("Ericsson carrying amount", "7,788,000"), (NONE_LENDS, None)),
    page("Note eleven",
         ("Ericsson class A", "12,667,500"), ("Skanska class A", "86,052,615")),
    page("Own shares",
         ("Shares issued at the year end", "545,026,866"), ("Treasury shares held", "12,295,374"),
         ("Treasury shares taken off", "(12,295,374)"),
         (f"The share closed {CLOSE} at", "2.60"), ("The group owns of its shares", "81.45"),
         (f"Cash share price {CLOSE}", "0.63"), ("Cash shares in issue", "1,484,913,487"),
         ("Goodwill of the subsidiary", "467,800"), (FLOATED, None),
         ("Adjusted profit of the group", "356.7"), ("Cash shares also listed", "1,500,000,000")),
    page("The year before",
         (f"Shares issued {BEFORE}", "545,026,866"), (f"Treasury shares held {BEFORE}", "12,295,374"),
         (f"Closing price {BEFORE} of", "2.10"), (f"Cash shares in issue {BEFORE}", "1,484,913,487"),
         (f"Goodwill of the subsidiary {BEFORE}", "467,800"), ("Adjusted profit of 2024", "356.7"),
         ("Owned in 2019 per cent", "55.00")),
    page("Rounded counts",
         ("Issued shares in millions", "545"), ("Treasury shares in millions", "12"),
         (f"Close price {CLOSE} of", "2.6000"), (f"Own market value {CLOSE}", "1,387.8"),
         (f"Own market value again {CLOSE}", "1,388.8"), ("Treasury shares in part", "12.5"),
         ("Skanska stake with two decimals", "7.70")),
]
SETTLED = [
    page("Skanska annual report",
         ("Skanska shares issued at the year end", "418,000,000"),
         ("Skanska shares issued after a split", "414,000,000"),
         ("Skanska shares issued net", "415,100,000"),
         ("Skanska shares issued restated", "417,000,000"),
         (f"Skanska shares issued {BEFORE}", "418,000,000")),
    page("Ericsson annual report", ("Ericsson shares issued at the year end", "3,310,000,000")),
    page("Largest owners",
         ("Holder owned of Ericsson shares", "86,052,615"), ("Holder owned of Skanska shares", "32,167,500"),
         ("Holder owned of another class", "30,000,000"), ("Another Investor owned shares", "32,167,500"),
         ("Holder AG owned shares", "32,167,500"), (f"Holder owned {BEFORE} shares", "32,167,500")),
    page("Ericsson at a glance", ("Offices of the company", "12")),
]
# the report of the other company: it names Ericsson once, as a supplier
THEIRS = [
    page("Skanska annual report", ("Skanska shares issued at the year end", "418,000,000")),
    page("Skanska largest owners",
         ("Holder owned of Skanska shares", "12,667,500"), ("Holder owned of Skanska stock", "32,167,500")),
    page("Ericsson supplies the phones", ("Phones bought in the year", "12")),
]


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "holdings.pdf", PAGES)


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "v.sqlite")
    s.upsert_company(Company(LEI, "Holder", currency="EUR"))
    s.upsert_company(Company("lei:CASH", "Prosegur Cash", currency="EUR"))
    yield s
    s.close()


def big():
    """A balance sheet that can hold the stakes of a holding, in two years."""
    year = [replace(f, value=f.value * 100) for f in facts()]
    return [*year, *(replace(f, fiscal_year=2024, period_end="2024-12-31") for f in year)]


@pytest.fixture
def other(tmp_path):
    return make_pdf(tmp_path / "own-reports.pdf", SETTLED)


def lend(store, pdf):
    parts.set_lender(store, company_id=LEI, answer="none", pdf=pdf, page=1, quote=NONE_LENDS, kind=general())


def add(store, pdf, **changes):
    args = dict(company_id=LEI, fiscal_year=2025, pdf=pdf, reason="note", grid=Grid(big()), signs={},
                kind=general(), reporting_currency="EUR")
    args |= changes
    lines = {"financial": "noncurrent", "property": "investment_property"}
    args.setdefault("line", lines.get(args.get("held")))
    return parts.add_group_part(store, **args)


def stake(company, shares, price, carrying, **changes):
    label = {"32,167,500": "Skanska all classes", "12,667,500": "Skanska class A",
             "86,052,615": "Ericsson class A"}[shares]
    stake_of = {"Skanska": "7.7", "Ericsson": "2.6"}[company]
    return dict(name=company, method="market", held="financial", shares=shares, price=price, share=stake_of,
                carrying=carrying, scale="thousands", page=1,
                quotes=[f"{label} {shares}", f"{company} price {CLOSE} {price}",
                        f"{company} stake per cent {stake_of}", f"{company} carrying amount {carrying}"],
                ) | changes


def refused(store, pdf, code, **args):
    before = _dump(store.conn)
    with pytest.raises(parts.PartError) as caught:
        add(store, pdf, **args)
    assert caught.value.code == code, str(caught.value)
    assert _dump(store.conn) == before  # a refusal writes nothing
    return str(caught.value)


# ---- swapped names ---------------------------------------------------------------------------


def test_a_number_that_is_only_in_its_own_row_is_taken(store, pdf):
    lend(store, pdf)
    add(store, pdf, **stake("Skanska", "32,167,500", "245.00", "7,881,000"))


@pytest.mark.parametrize(("company", "shares"), [("Ericsson", "86,052,615"), ("Ericsson", "12,667,500")])
def test_a_number_in_the_row_of_another_name_is_refused(store, pdf, company, shares):
    lend(store, pdf)
    refused(store, pdf, "shares_under_two_names", **stake(company, shares, "90.50", "7,788,000"))


def test_a_class_of_shares_makes_no_two_companies_one(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "shares_under_two_names",
            **stake("Ericsson", "86,052,615", "90.50", "7,788,000", name="Ericsson class A"))


def settle(other, issued, on):
    company = {1: "Skanska", 2: "Ericsson"}[on]
    return dict(settled_by=other, issued=f"{issued}@{on}",
                settled_quote=f"{company} shares issued at the year end {issued}")


def test_the_own_report_settles_which_name_is_right(store, pdf, other):
    lend(store, pdf)
    row = add(store, pdf, **stake("Ericsson", "86,052,615", "90.50", "7,788,000",
                                  **settle(other, "3,310,000,000", 2)))
    assert row.settled_by == {"form": "issued", "pdf_sha256": sha256_file(other),
                              "pdf_path": str(other.resolve()),
                              "quote": "Ericsson shares issued at the year end 3,310,000,000", "page": 2}
    assert row.as_entry()["amounts"]["issued"] == "3310000000"
    assert parts.group_parts_for(store, LEI) == [row]


def test_the_settling_figure_must_give_the_stake(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "group_part_shares_against_stake",
            **stake("Ericsson", "12,667,500", "90.50", "7,788,000", **settle(other, "3,310,000,000", 2)))


def skanska(other, issued, label="at the year end", **changes):
    settling = dict(settled_by=other, issued=f"{issued}@1",
                    settled_quote=f"Skanska shares issued {label} {issued}")
    return stake("Skanska", "32,167,500", "245.00", "7,881,000") | settling | changes


@pytest.mark.parametrize(("issued", "label"), [("418,000,000", "at the year end"), ("415,100,000", "net")])
def test_the_rounding_of_the_printed_stake_is_tolerated(store, pdf, other, issued, label):
    lend(store, pdf)
    add(store, pdf, **skanska(other, issued, label))  # 7.695 % and 7.749 % are 7.7 %


def test_more_than_the_rounding_of_the_stake_is_refused(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "group_part_shares_against_stake",
            **skanska(other, "414,000,000", "after a split"))  # 7.770 %


def test_a_stake_printed_with_two_decimals_is_held_to_them(store, pdf, other):
    lend(store, pdf)
    two = dict(share="7.7@5", quotes=[
        "Skanska all classes 32,167,500", f"Skanska price {CLOSE} 245.00",
        "Skanska stake with two decimals 7.70", "Skanska carrying amount 7,881,000"])
    refused(store, pdf, "group_part_shares_against_stake", **skanska(other, "417,000,000", "restated", **two))
    add(store, pdf, **skanska(other, "418,000,000", **two))


def test_the_settling_document_is_of_another_nature(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "usage", **stake("Ericsson", "86,052,615", "90.50", "7,788,000",
                                         settled_by=pdf, issued="86,052,615@1",
                                         settled_quote="Ericsson class A 86,052,615"))


def test_a_report_of_the_owner_settles_nothing(store, pdf, other):
    lend(store, pdf)
    digest = sha256_file(other)
    store.upsert_document(Document(f"pdf:{digest}", LEI, "pdf_report", str(other), str(other), digest,
                                   "2026-01-01"))
    refused(store, pdf, "usage", **skanska(other, "418,000,000"))


def test_the_report_of_the_part_settles_though_it_is_of_another_company(store, pdf, other):
    lend(store, pdf)
    digest = sha256_file(other)
    store.upsert_company(Company("lei:SKANSKA", "Skanska", currency="SEK"))
    store.upsert_document(Document(f"pdf:{digest}", "lei:SKANSKA", "pdf_report", str(other), str(other),
                                   digest, "2026-01-01"))
    add(store, pdf, **skanska(other, "418,000,000"))


def test_the_settled_figure_is_read_on_the_other_document(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "page_quote_not_on_page",
            **skanska(other, "418,000,000") | dict(settled_quote="Skanska shares issued 418,000,000 or so"))


def test_a_settled_figure_of_another_day_is_refused(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", **skanska(other, "418,000,000", BEFORE))


@pytest.mark.parametrize("missing", [dict(settled_quote=None), dict(issued=None), dict(share=None),
                                     dict(shares=None, value="1"), dict(settled_by=None)])
def test_what_settling_takes(store, pdf, other, missing):
    lend(store, pdf)
    refused(store, pdf, "usage", **(skanska(other, "418,000,000") | missing))


def test_shares_against_the_stake_is_checked_without_another_document(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "group_part_shares_against_stake", name="Sub", method="market", held="financial",
            shares="545,026,866", issued="1,484,913,487", price="0.63", share="81.45", carrying="467,800",
            page=3, scale="thousands",
            quotes=["Shares issued at the year end 545,026,866", "Cash shares in issue 1,484,913,487",
                    f"Cash share price {CLOSE} 0.63", "The group owns of its shares 81.45",
                    "Goodwill of the subsidiary 467,800"])


# ---- what another name is --------------------------------------------------------------------

COUNT = "49,545,262"


def rows_pdf(tmp_path, *labels, figure=COUNT):
    return make_pdf(tmp_path / "rows.pdf", [page("Rows", *((label, figure) for label in labels))])


@pytest.mark.parametrize("label", [
    "Telefonica shares held", "TELEFÓNICA, S.A.", "Telefónica", "Total", "Totals", "Number of shares",
    "Total number of shares held", "Ordinary shares issued and fully paid", "Balance at 31 December 2025",
    "Balance at 1 January", "Shares held by the Group", "Treasury shares", "Número de acciones",
    "Saldo al cierre del ejercicio", "Anzahl Aktien", "Nombre d'actions au 31 décembre", "Antal aktier",
    "At year end Holder owned", "The Company held", "Holder owned 1.5 per cent, or", "Listed investments",
    "Note 12",
    # rows of real reports
    "Shareholding, no. shares:", "November 3, Cash share capital (+)", "July 29 Share capital decrease",
    "Weighted average number of ordinary shares", "Diluted earnings per share", "Basic earnings per share",
    "Número medio ponderado de acciones",
    "Holder Cyprus, Ltd., recibiendo un total de", "Cyprus Limited received a total of"])
def test_a_row_that_names_nobody_else_is_no_other_name(tmp_path, label):
    assert parts.other_rows(rows_pdf(tmp_path, label), COUNT, "Telefónica", (), owner="Holder")[0] == []


@pytest.mark.parametrize(("name", "label"), [
    ("Banco Bilbao Vizcaya Argentaria", "BBVA"), ("BBVA", "Banco Bilbao Vizcaya Argentaria"),
    ("SEB", "Skandinaviska Enskilda Banken"), ("BBVA", "B.B.V.A."),
    ("Telefonica", "Telefónica Brasil"), ("Ericsson", "Telefonaktiebolaget LM Ericsson"), ("H&M", "H&M B"),
    ("Handelsbanken A", "Svenska Handelsbanken"), ("Svenska Handelsbanken", "Handelsbanken A"),
    ("Ericsson class A", "Ericsson series B"), ("Capital Group", "Capital Group Nordic")])
def test_the_same_company_written_otherwise_is_no_other_name(tmp_path, name, label):
    assert parts.other_rows(rows_pdf(tmp_path, label), COUNT, name, ())[0] == []


@pytest.mark.parametrize("words", [
    "Value of", "Values market fair carrying book cost costs", "Valor valores mercado coste costo",
    "Razonable contable libros", "Wert Werte Marktwert Buchwert Zeitwert Markt",
    "Kosten Anschaffungskosten beizulegender beizulegenden", "Valeur valeurs marché juste comptable",
    "Coût boursière", "Valore mercato equo contabile", "Värde marknadsvärde marknad verkligt verkliga",
    "Bokfört redovisat anskaffningsvärde kostnad"])
def test_a_word_of_a_value_names_no_company(words):
    assert parts._same_company(f"{words} Handelsbanken", "Svenska Handelsbanken")


@pytest.mark.parametrize(("name", "label"), [
    ("Telefonica", "Banco Santander"), ("Skanska", "Volvo AB"), ("Atlas Copco Group", "Volvo Group"),
    ("Prosegur", "Skanska class A"), ("SEB", "Svenska Handelsbanken"), ("Telefonica", "BBVA shares"),
    ("Telefonica", "Santander 2.6"), ("Telefonica", "Santander 1)"), ("Telefonica", "B.B.V.A."),
    ("Ericsson class A", "Skanska class A"), ("Ericsson serie B", "Skanska serie B"),
    ("Svenska Handelsbanken", "Svenska Cellulosa"), ("Investment AB Latour", "Investment AB Spiltan")])
def test_another_name_is_found(tmp_path, name, label):
    assert parts.other_rows(rows_pdf(tmp_path, label), COUNT, name, (), owner="Holder")[0] == [1]


@pytest.mark.parametrize(("label", "owner", "another"), [
    ("Porsche AG", "Porsche Automobil Holding SE", True),
    ("Porsche AG", "Porsche Automobil Holding", False),
    ("Porsche SE", "Porsche Automobil Holding SE", False),
    ("Porsche", "Porsche Automobil Holding SE", False),
    ("Prosegur Group", "Prosegur Compañía de Seguridad, S.A.", False),
    ("Prosegur, S.A.", "Prosegur Compañía de Seguridad, S.A.", False)])
def test_the_owner_is_discounted_only_with_its_own_legal_forms(tmp_path, label, owner, another):
    found = parts.other_rows(rows_pdf(tmp_path, label), COUNT, "Volkswagen", (), owner=owner)
    assert found[0] == ([1] if another else [])


@pytest.mark.parametrize("label", ["Skanska 7.7 per cent", "Skanska 7.7 per cent Total"])
def test_a_label_of_generic_words_gives_way_to_the_one_before(tmp_path, label):
    holdings = rows_pdf(tmp_path, label)
    assert parts.other_rows(holdings, COUNT, "Ericsson", ())[0] == [1]
    assert parts.other_rows(holdings, COUNT, "Skanska", ())[0] == []


def test_the_names_that_set_the_warning_are_told(tmp_path):
    holdings = rows_pdf(tmp_path, "Skanska class A", "Volvo B", "Ericsson")
    assert parts.other_rows(holdings, COUNT, "Ericsson", ()) == ([1], ["Skanska class A", "Volvo B"])


def test_the_name_of_a_figure_is_the_one_before_it(tmp_path):
    side = rows_pdf(tmp_path, "Ericsson class A 86,052,615 Skanska class B", figure="19,500,000")
    assert parts.other_rows(side, "19,500,000", "Skanska", ())[0] == []
    assert parts.other_rows(side, "86,052,615", "Skanska", ())[0] == [1]
    assert parts.other_rows(side, "19,500,000", "Volvo", ())[0] == [1]


def test_a_currency_before_a_figure_names_nobody(tmp_path):
    """Name, seat, price, currency, a dash and the number of shares (Porsche, p. 244)."""
    note = rows_pdf(tmp_path, "Volkswagen Aktiengesellschaft, Wolfsburg 31.93 EUR -", figure="203,054,333")
    assert parts.other_rows(note, "203,054,333", "Volkswagen", ())[0] == []
    assert parts.other_rows(note, "203,054,333", "Audi", ())[0] == [1]


def test_a_row_that_begins_with_the_name_is_of_the_company(tmp_path):
    """The note on the group's holdings: name, registration number, seat, figures (Industrivärden, p. 67)."""
    note = rows_pdf(tmp_path, "Skanska 556000-4615 Stockholm 61,951 5,772", figure="32,167,500")
    assert parts.other_rows(note, "32,167,500", "Skanska", ())[0] == []
    assert parts.other_rows(note, "32,167,500", "Ericsson", ())[0] == [1]


def test_a_number_grouped_with_spaces_is_found(tmp_path):
    spaced = rows_pdf(tmp_path, "Volvo class B", figure="86 052 615")
    assert parts.other_rows(spaced, "86,052,615", "Ericsson", ())[0] == [1]


def test_a_long_sentence_is_no_row_of_a_table(tmp_path):
    prose = rows_pdf(tmp_path, "Mister Smith said that Santander would have bought some")
    assert parts.other_rows(prose, COUNT, "Telefonica", ())[0] == []


def test_a_short_figure_is_not_sought(tmp_path):
    """A count in millions coincides with any amount of money of the report."""
    short = rows_pdf(tmp_path, "Santander", figure="1,485")
    assert parts.other_rows(short, "1,485", "Telefonica", ())[0] == []


def test_the_owners_name_in_its_own_rows_is_no_other_name(store, tmp_path):
    held = make_pdf(tmp_path / "prose.pdf", [page(
        "Stake", ("Holder owned in all", COUNT), (f"Telefonica price {CLOSE}", "3.488"),
        ("Telefonica carrying amount", "172,812"), (NONE_LENDS, None))])
    lend(store, held)
    add(store, held, name="Telefonica", method="market", held="financial", shares=COUNT, price="3.488",
        carrying="172,812", scale="thousands", page=1, quotes=[
            f"Holder owned in all {COUNT}", f"Telefonica price {CLOSE} 3.488",
            "Telefonica carrying amount 172,812"])


# ---- the own market value --------------------------------------------------------------------

OWN = dict(own=True, name="Prosegur", method="market", shares="545,026,866", treasury="12,295,374",
           price="2.60", page=3,
           quotes=["Shares issued at the year end 545,026,866", "Treasury shares held 12,295,374",
                   f"The share closed {CLOSE} at 2.60"])


def test_the_own_market_value_is_shares_in_circulation_by_price(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **OWN)
    assert row.own and row.held is None and row.value == Decimal("532731492") * Decimal("2.60")
    assert row.as_entry()["amounts"]["treasury"] == "12295374"
    refused(store, pdf, "group_part_exists", **(OWN | {"name": "Prosegur again"}))


def test_the_own_value_of_another_year_is_another_record(store, pdf):
    lend(store, pdf)
    add(store, pdf, **OWN)
    row = add(store, pdf, **(OWN | dict(fiscal_year=2024, price="2.10", page=4, quotes=[
        f"Shares issued {BEFORE} 545,026,866", f"Treasury shares held {BEFORE} 12,295,374",
        f"Closing price {BEFORE} of 2.10"])))
    assert row.value == Decimal("532731492") * Decimal("2.10")


def test_the_own_row_clashes_with_no_stake(store, pdf):
    """A stake with the figure of the own row, on its page, is no second record of it, either way round."""
    lend(store, pdf)
    part = dict(name="Other", method="market", held="financial", shares="545,026,866", price="2.60", page=3,
                carrying="467,800", scale="thousands",
                quotes=[OWN["quotes"][0], OWN["quotes"][2], CASH["quotes"][3]])
    own = add(store, pdf, **OWN)
    add(store, pdf, **part)  # after the own row
    parts.remove_group_part(store, LEI, own.id)
    assert add(store, pdf, **OWN).own  # and the own row after the stake


def test_the_own_row_and_a_stake_do_not_take_one_name(store, pdf):
    lend(store, pdf)
    add(store, pdf, **OWN)
    refused(store, pdf, "group_part_exists", name="PROSEGUR", method="book", held="financial",
            carrying="467,800", scale="thousands", page=3, quotes=["Goodwill of the subsidiary 467,800"])


@pytest.mark.parametrize("extra", [
    dict(carrying="1"), dict(held="financial"), dict(method="book"), dict(method="stated"), dict(less="1"),
    dict(share="81.45"), dict(issued="545,026,866"), dict(sub=SUB)])
def test_the_own_value_takes_no_carrying_amount(store, pdf, extra):
    lend(store, pdf)
    assert "--self takes" in refused(store, pdf, "usage", **(OWN | extra))


@pytest.mark.parametrize("extra", [
    dict(group_goodwill="467,800@3:thousands"), dict(created_by_group=FLOATED, created_by_group_page=3)])
def test_the_own_value_takes_nothing_of_a_subsidiary(store, pdf, extra):
    lend(store, pdf)
    assert "--held consolidated" in refused(store, pdf, "usage", **(OWN | extra))


def test_the_treasury_shares_are_of_the_own_value(store, pdf):
    lend(store, pdf)
    held = stake("Skanska", "32,167,500", "245.00", "7,881,000")
    refused(store, pdf, "usage", **(held | dict(
        treasury="12,295,374@3", quotes=[*held["quotes"], "Treasury shares held 12,295,374"])))
    refused(store, pdf, "usage", **(OWN | dict(shares=None, value="356.7")))


def test_the_treasury_shares_may_be_printed_in_parentheses(store, pdf):
    lend(store, pdf)
    quotes = [OWN["quotes"][0], "Treasury shares taken off (12,295,374)", OWN["quotes"][2]]
    assert add(store, pdf, **(OWN | {"quotes": quotes})).figures["treasury"].figure == "12,295,374"


def test_the_treasury_shares_are_fewer_than_the_shares(store, pdf):
    lend(store, pdf)
    swapped = OWN | dict(shares="12,295,374", treasury="545,026,866")
    refused(store, pdf, "usage", **swapped)
    refused(store, pdf, "usage", **(OWN | dict(treasury="545,026,866")))


def rounded(**changes):
    return dict(own=True, name="Holder", method="market", page=5, shares="545@5:millions",
                treasury="12@5:millions", price="2.6000",
                quotes=["Issued shares in millions 545", "Treasury shares in millions 12",
                        f"Close price {CLOSE} of 2.6000"]) | changes


def test_the_rounding_of_the_treasury_shares_counts(store, pdf):
    lend(store, pdf)
    printed = [*rounded()["quotes"], f"Own market value again {CLOSE} 1,388.8"]
    refused(store, pdf, "group_part_figures_disagree",
            **rounded(value="1,388.8@5:millions", quotes=printed))
    printed = [*rounded()["quotes"], f"Own market value {CLOSE} 1,387.8"]
    row = add(store, pdf, **rounded(value="1,387.8@5:millions", quotes=printed))
    assert row.value == Decimal("1387800000")


@pytest.mark.parametrize(("changes", "says"), [
    (dict(treasury="12.5@5:millions", quotes=["Issued shares in millions 545", "Treasury shares in part 12.5",
                                              f"Close price {CLOSE} of 2.6000"]), None),
    (dict(treasury="12.5@5", quotes=["Issued shares in millions 545", "Treasury shares in part 12.5",
                                     f"Close price {CLOSE} of 2.6000"]), "whole number"),
    (dict(treasury="12@5", scale="millions"), "--treasury 12 is a count"),
    (dict(treasury="12", shares="545@5:millions", scale="millions"), "--treasury 12 is a count")])
def test_the_treasury_shares_are_a_count(store, pdf, changes, says):
    lend(store, pdf)
    if says is None:
        add(store, pdf, **rounded(**changes))
    else:
        assert says in refused(store, pdf, "usage", **rounded(**changes))


@pytest.mark.parametrize(("changes", "says"), [
    (dict(issued="12.5@5"), "whole number"),
    (dict(issued="545@5", scale="thousands"), "--issued 545 is a count")])
def test_the_issued_shares_are_a_count(store, pdf, changes, says):
    lend(store, pdf)
    assert says in refused(store, pdf, "usage", **(CASH | changes))


# ---- a consolidated subsidiary ---------------------------------------------------------------

CASH = dict(name="Prosegur Cash", method="market", held="consolidated", issued="1,484,913,487",
            price="0.63", share="81.45", page=3, sub=SUB, group_goodwill="467,800", scale="thousands",
            quotes=["Cash shares in issue 1,484,913,487", f"Cash share price {CLOSE} 0.63",
                    "The group owns of its shares 81.45", "Goodwill of the subsidiary 467,800"])


def test_a_consolidated_part_takes_its_subsidiary_and_no_carrying(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **CASH)
    entry = row.as_entry()
    assert entry["from_company"] == "lei:CASH" and "carrying" not in entry["amounts"]
    assert entry["amounts"]["group_goodwill"] == "467800000"
    assert round(Decimal(entry["value"]) / 10**6, 1) == Decimal("762.0")
    assert parts.group_parts_for(store, LEI) == [row]


@pytest.mark.parametrize(("changes", "code"), [
    (dict(sub=None), "usage"), (dict(share=None), "usage"), (dict(carrying="1"), "usage"),
    (dict(share=None, method="book", issued=None, price=None, quotes=["Goodwill of the subsidiary 467,800"]),
     "usage"),
    (dict(less="1"), "usage"),
    (dict(sub=parts.Sub("lei:CASH", "EUR", "2025-06-30", "Cash")), "group_part_from_other_date"),
    (dict(sub=parts.Sub("lei:CASH", "EUR", None, "Cash")), "group_part_from_other_date"),
    (dict(sub=parts.Sub("lei:CASH", "USD", "2025-12-31", "Cash")), "group_part_from_other_currency"),
    (dict(sub=parts.Sub("lei:CASH", None, "2025-12-31", "Cash")), "group_part_from_other_currency"),
    (dict(sub=parts.Sub(LEI, "EUR", "2025-12-31", "Cash")), "usage")])
def test_what_a_consolidated_part_needs(store, pdf, changes, code):
    lend(store, pdf)
    refused(store, pdf, code, **(CASH | changes))


def test_the_company_in_its_other_filing_is_no_subsidiary(store, pdf):
    lend(store, pdf)
    refused(store, pdf, "usage", **(CASH | dict(own_companies=["lei:CASH"])))


def test_the_report_of_the_subsidiary_backs_its_part(store, pdf):
    lend(store, pdf)
    digest = sha256_file(pdf)
    store.upsert_document(Document(f"pdf:{digest}", "lei:CASH", "pdf_report", str(pdf), str(pdf), digest,
                                   "2026-01-01"))
    add(store, pdf, **CASH)


def test_a_subsidiary_is_taken_out_once(store, pdf):
    lend(store, pdf)
    first = add(store, pdf, **CASH)
    with pytest.raises(parts.PartError) as caught:
        parts._check_once([first], "Prosegur Cash again", False, {}, "lei:CASH")
    assert caught.value.code == "group_part_exists"
    refused(store, pdf, "group_part_exists", **(CASH | dict(
        name="Cash", issued="1,500,000,000", group_goodwill=None,
        quotes=["Cash shares also listed 1,500,000,000", f"Cash share price {CLOSE} 0.63",
                "The group owns of its shares 81.45"])))


def test_two_subsidiaries_are_two_parts(store, pdf):
    lend(store, pdf)
    store.upsert_company(Company("lei:ALARMS", "Alarms", currency="EUR"))
    add(store, pdf, **CASH)
    add(store, pdf, **(CASH | dict(
        name="Alarms", sub=parts.Sub("lei:ALARMS", "EUR", "2025-12-31", "Alarms"), issued="1,500,000,000",
        group_goodwill=None, quotes=["Cash shares also listed 1,500,000,000",
                                     f"Cash share price {CLOSE} 0.63",
                                     "The group owns of its shares 81.45"])))


@pytest.mark.parametrize(("held", "extra"), [
    ("financial", dict(sub=SUB)), ("financial", dict(group_goodwill="467,800")),
    ("associate", dict(created_by_group=FLOATED, created_by_group_page=3))])
def test_what_is_of_a_consolidated_part_only(store, pdf, held, extra):
    lend(store, pdf)
    refused(store, pdf, "usage", **stake("Skanska", "32,167,500", "245.00", "7,881,000", held=held, **extra))


def test_a_stake_may_be_valued_by_the_shares_issued(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, name="Sub", method="market", held="financial", issued="1,484,913,487",
              price="0.63", share="81.45", carrying="467,800", scale="thousands", page=3,
              quotes=CASH["quotes"])
    assert round(row.value / 10**6, 1) == Decimal("762.0")


def test_book_records_no_figure_of_value(store, pdf):
    lend(store, pdf)
    said = refused(store, pdf, "usage", name="Sub", method="book", held="financial", issued="1,484,913,487",
                   carrying="467,800", scale="thousands", page=3, quotes=CASH["quotes"])
    assert "carrying amount only" in said


def test_created_by_the_group_is_said_with_its_passage(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **(CASH | {"group_goodwill": None, "quotes": CASH["quotes"][:3],
                                     "created_by_group": FLOATED, "created_by_group_page": 3}))
    assert row.created_by_group.startswith("The group floated") and row.created_by_group_page == 3


@pytest.mark.parametrize(("changes", "code"), [
    (dict(created_by_group=FLOATED), "usage"),
    (dict(created_by_group_page=3), "usage"),
    (dict(created_by_group=FLOATED, created_by_group_page=3, group_goodwill="467,800"), "usage"),
    (dict(created_by_group=FLOATED, created_by_group_page=1), "page_quote_not_on_page")])
def test_what_says_the_group_created_it(store, pdf, changes, code):
    lend(store, pdf)
    refused(store, pdf, code, **(CASH | {"group_goodwill": None, "quotes": CASH["quotes"][:3]} | changes))


def test_a_consolidated_part_bears_the_name_of_its_subsidiary(store, pdf):
    lend(store, pdf)
    assert "'Prosegur Cash'" in refused(store, pdf, "usage", **(CASH | dict(name="Skanska")))


@pytest.mark.parametrize(("name", "stored"), [
    ("3M Company", "3M Company"), ("holding  group ab", "Holding Group  AB")])
def test_the_stored_name_of_the_subsidiary_is_always_its_name(store, pdf, name, stored):
    lend(store, pdf)
    of_it = parts.Sub("lei:CASH", "EUR", "2025-12-31", stored)
    assert add(store, pdf, **(CASH | dict(name=name, sub=of_it))).name == " ".join(name.split())


BOOKED = dict(name="Cash", method="book", held="financial", carrying="467,800", scale="thousands", page=3,
              quotes=["Goodwill of the subsidiary 467,800"])


def test_a_subsidiary_is_not_also_a_stake_under_its_name(store, pdf):
    lend(store, pdf)
    cash = add(store, pdf, **CASH)
    refused(store, pdf, "group_part_exists", **BOOKED)
    parts.remove_group_part(store, LEI, cash.id)
    add(store, pdf, **BOOKED)
    refused(store, pdf, "group_part_exists", **CASH)


def test_the_own_value_is_no_stake_in_the_subsidiary_of_its_name(store, pdf):
    lend(store, pdf)
    add(store, pdf, **OWN)  # «Prosegur»
    add(store, pdf, **CASH)  # «Prosegur Cash»


def test_two_stakes_that_are_not_consolidated_may_bear_names_that_hold_one_another(store, pdf):
    lend(store, pdf)
    for name, carrying in (("Volvo", "7,881,000"), ("Volvo Cars", "7,788,000")):
        add(store, pdf, name=name, method="book", held="financial", carrying=carrying, scale="thousands",
            page=1, quotes=[f"{'Skanska' if name == 'Volvo' else 'Ericsson'} carrying amount {carrying}"])


def test_two_stakes_by_the_shares_issued_within_the_rounding_are_one(store, pdf):
    lend(store, pdf)
    first = dict(name="Sub", method="market", held="financial", issued="1,484,913,487", price="0.63",
                 share="81.45", carrying="467,800", scale="thousands", page=3, quotes=CASH["quotes"])
    add(store, pdf, **first)
    refused(store, pdf, "group_part_exists", **(first | dict(
        name="Alarms", issued="1,500,000,000",
        quotes=["Cash shares also listed 1,500,000,000", *CASH["quotes"][1:]])))


# ---- the adjusted profit ---------------------------------------------------------------------

ADJUSTED = dict(adjusted="356.7", adjusted_name="Adjusted  EBITA",
                quotes=[*CASH["quotes"], "Adjusted profit of the group 356.7"])


def test_the_adjusted_profit_is_of_the_own_value_or_of_a_consolidated_part(store, pdf):
    lend(store, pdf)
    held = stake("Skanska", "32,167,500", "245.00", "7,881,000")
    said = refused(store, pdf, "usage", **(held | dict(
        adjusted="356.7@3", adjusted_name="EBITA",
        quotes=[*held["quotes"], "Adjusted profit of the group 356.7"])))
    assert "--adjusted is of --self" in said


def test_the_adjusted_profit_is_recorded_with_its_name(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **(CASH | ADJUSTED))
    assert row.adjusted_name == "Adjusted EBITA"
    assert Decimal(row.as_entry()["amounts"]["adjusted"]) == 356_700  # in the scale of the money


@pytest.mark.parametrize("changes", [dict(adjusted_name=None), dict(adjusted=None),
                                     dict(adjusted_name=" "), dict(adjusted_name="two\nlines"),
                                     dict(adjusted_name="N" * 121)])
def test_the_adjusted_profit_and_its_name_go_together(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **(CASH | ADJUSTED | changes))


# ---- another date ----------------------------------------------------------------------------


@pytest.mark.parametrize("changes", [
    dict(treasury="12,295,374@4", quotes=[OWN["quotes"][0], f"Treasury shares held {BEFORE} 12,295,374",
                                          OWN["quotes"][2]]),
    dict(adjusted="356.7@4:millions", adjusted_name="EBITA",
         quotes=[*OWN["quotes"], "Adjusted profit of 2024 356.7"])])
def test_a_new_figure_of_the_own_value_of_another_day_is_refused(store, pdf, changes):
    lend(store, pdf)
    refused(store, pdf, "group_part_date_not_close", **(OWN | changes))


@pytest.mark.parametrize(("role", "figure", "quote"), [
    ("issued", "1,484,913,487", f"Cash shares in issue {BEFORE} 1,484,913,487"),
    ("group_goodwill", "467,800", f"Goodwill of the subsidiary {BEFORE} 467,800"),
    ("share", "55.00", "Owned in 2019 per cent 55.00")])
def test_a_new_figure_of_a_subsidiary_of_another_day_is_refused(store, pdf, role, figure, quote):
    lend(store, pdf)
    kept = [q for q in CASH["quotes"] if not q.endswith(figure)]
    refused(store, pdf, "group_part_date_not_close",
            **(CASH | {role: f"{figure}@4", "quotes": [*kept, quote]}))


# ---- whose document settles -------------------------------------------------------------------


def swapped(shares, document, **changes):
    """«Ericsson» with figures of Skanska's row, settled by the report of Skanska."""
    return stake("Ericsson", shares, "90.50", "7,788,000", settled_by=document) | changes


def test_the_report_of_the_other_company_settles_no_swapped_number(store, pdf, tmp_path):
    lend(store, pdf)
    theirs = make_pdf(tmp_path / "skanska.pdf", THEIRS)
    said = refused(store, pdf, "group_part_settled_by_other_company", **swapped(
        "12,667,500", theirs, share=None, settled_page=2,
        settled_quote="Holder owned of Skanska shares 12,667,500"))
    assert "'Ericsson' on 1" in said and "'Skanska class A' on 2" in said and "other company" in said


def test_the_report_of_the_other_company_settles_no_swapped_stake(store, pdf, tmp_path):
    lend(store, pdf)
    theirs = make_pdf(tmp_path / "skanska.pdf", THEIRS)
    changed = swapped("32,167,500", theirs, share="7.7", issued="418,000,000@1",
                      settled_quote="Skanska shares issued at the year end 418,000,000")
    changed["quotes"] = [q.replace("Ericsson stake per cent 2.6", "Skanska stake per cent 7.7")
                         for q in changed["quotes"]]
    refused(store, pdf, "group_part_settled_by_other_company", **changed)


def test_a_document_that_names_both_as_often_settles_nothing(store, pdf, tmp_path):
    lend(store, pdf)
    both = make_pdf(tmp_path / "both.pdf", [page(
        "Annual report", ("Ericsson shares issued at the year end", "3,310,000,000"),
        ("Skanska is a customer of", "12"))])
    refused(store, pdf, "group_part_settled_by_other_company", **stake(
        "Ericsson", "86,052,615", "90.50", "7,788,000", **settle(both, "3,310,000,000", 1) | dict(
            settled_quote="Ericsson shares issued at the year end 3,310,000,000")))


def test_with_no_warning_the_document_still_names_the_part(store, pdf, tmp_path):
    lend(store, pdf)
    nobody = make_pdf(tmp_path / "nobody.pdf", [page(
        "Annual report", ("Shares issued at the year end", "418,000,000"))])
    refused(store, pdf, "group_part_settled_by_other_company", **skanska(nobody, "418,000,000") | dict(
        settled_quote="Shares issued at the year end 418,000,000"))


@pytest.mark.parametrize(("others", "whose"), [
    ([], True), (["Skanska"], True), (["Skanska", "Volvo"], False), (["Volvo", "Skanska"], False),
    (["Sandvik"], False)])
def test_the_part_is_on_more_pages_than_each_other_name(tmp_path, others, whose):
    document = make_pdf(tmp_path / "pages.pdf", [
        page("Ericsson", ("Skanska and Volvo and Sandvik", "1")), page("Ericsson", ("Volvo", "1")),
        page("Volvo", ("Sandvik", "1")), page("Sandvik", ("Lines", "1"))])
    if whose:
        return parts._check_whose(document, "Ericsson", others)
    with pytest.raises(parts.PartError) as caught:
        parts._check_whose(document, "Ericsson", others)
    assert caught.value.code == "group_part_settled_by_other_company"


# ---- counts that are not sought --------------------------------------------------------------


def test_which_parts_have_names_that_nothing_checked(store, pdf):
    lend(store, pdf)
    row = add(store, pdf, **stake("Skanska", "32,167,500", "245.00", "7,881,000"))
    assert not parts.names_unchecked(row)
    short = {"shares": parts.Part("12.5", 1, "millions"), "price": row.figures["price"]}
    printed = {"value": parts.Part("7,881,000", 1, "thousands")}
    issued = {"issued": parts.Part("1,484,913,487", 1, "units")}
    for figures in (short, printed, issued):
        assert parts.names_unchecked(replace(row, figures=figures))
        assert not parts.names_unchecked(replace(row, figures=figures, own=True))
        assert parts.names_unchecked(replace(row, figures=figures, held="consolidated"))
        assert not parts.names_unchecked(replace(row, figures=figures, method="book"))
        assert not parts.names_unchecked(replace(row, figures=figures, settled_by={"page": 1}))
    five = {"shares": parts.Part("12,345", 1, "units")}
    assert not parts.names_unchecked(replace(row, figures=five))
    assert not parts.names_unchecked(replace(row, figures=five, held="consolidated"))
    for scale in ("thousands", "millions"):
        scaled = {"shares": parts.Part("12,345", 1, scale)}
        assert parts.names_unchecked(replace(row, figures=scaled))
    assert parts.names_unchecked(replace(row, figures={"shares": parts.Part("9,999", 1, "units")}))


# ---- the second way out ----------------------------------------------------------------------


def owners(other, label="Holder owned of Ericsson shares", number="86,052,615", **changes):
    """The Ericsson stake, refused for its row in the note, settled by a passage that prints the same number
    beside the name of the group: no --issued, and no --share unless ``changes`` gives one."""
    settling = dict(share=None, settled_by=other, settled_page=3, settled_quote=f"{label} {number}")
    return stake("Ericsson", "86,052,615", "90.50", "7,788,000") | settling | changes


@pytest.mark.parametrize("share", [None, "2.6"])
def test_the_same_number_beside_the_group_in_another_document_settles(store, pdf, other, share):
    lend(store, pdf)
    row = add(store, pdf, **owners(other, share=share))
    assert ("share" in row.figures) is (share is not None)
    assert row.settled_by == {"form": "shares", "pdf_sha256": sha256_file(other),
                              "pdf_path": str(other.resolve()), "page": 3,
                              "quote": "Holder owned of Ericsson shares 86,052,615"}
    assert "issued" not in row.figures and row.figures["shares"].page == 1
    assert not parts.names_unchecked(row)


def test_the_stake_of_the_second_way_is_of_the_close(store, pdf, other):
    lend(store, pdf)
    held = owners(other, share="55.00@4")
    held["quotes"] = [q for q in held["quotes"] if "stake per cent" not in q]
    refused(store, pdf, "group_part_date_not_close",
            **(held | dict(quotes=[*held["quotes"], "Owned in 2019 per cent 55.00"])))


@pytest.mark.parametrize(("label", "number", "code"), [
    ("Holder owned of another class", "30,000,000", "page_figure_not_quoted"),
    ("Another Investor owned shares", "32,167,500", "group_part_settled_without_group"),
    (f"Holder owned {BEFORE} shares", "32,167,500", "group_part_date_not_close")])
def test_what_the_passage_must_print(store, pdf, other, label, number, code):
    lend(store, pdf)
    held = stake("Skanska", "32,167,500", "245.00", "7,881,000")
    refused(store, pdf, code, **(held | dict(share=None, settled_by=other, settled_page=3,
                                             settled_quote=f"{label} {number}")))


@pytest.mark.parametrize("changes", [
    dict(issued="3,310,000,000@2"), dict(settled_quote=None), dict(settled_by=None),
    dict(shares=None, value="7,788,000"), dict(settled_by=None, settled_quote=None)])
def test_what_the_second_way_takes(store, pdf, other, changes):
    lend(store, pdf)
    refused(store, pdf, "usage", **owners(other, **changes))


def test_the_second_way_is_of_no_own_value(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "usage", **(OWN | dict(
        settled_by=other, settled_page=3, settled_quote="Holder owned of Ericsson shares 86,052,615")))


def test_the_second_way_takes_another_document(store, pdf, other):
    lend(store, pdf)
    refused(store, pdf, "usage", **owners(pdf, settled_page=1, settled_quote="Ericsson class A 86,052,615"))
    digest = sha256_file(other)
    store.upsert_document(Document(f"pdf:{digest}", LEI, "pdf_report", str(other), str(other), digest,
                                   "2026-01-01"))
    refused(store, pdf, "usage", **owners(other))


def test_a_report_of_the_other_filing_of_the_company_settles_nothing(store, pdf, other):
    lend(store, pdf)
    digest = sha256_file(other)
    store.upsert_company(Company("lei:HOLDER2", "Holder", currency="EUR"))
    store.upsert_document(Document(f"pdf:{digest}", "lei:HOLDER2", "pdf_report", str(other), str(other),
                                   digest, "2026-01-01"))
    refused(store, pdf, "usage", **(skanska(other, "418,000,000") | dict(own_companies=["lei:HOLDER2"])))


def test_the_refusal_says_both_ways_out(store, pdf):
    lend(store, pdf)
    said = refused(store, pdf, "shares_under_two_names",
                   **stake("Ericsson", "86,052,615", "90.50", "7,788,000"))
    for option in ("--settled-by", "--settled-quote", "--issued", "--share", "--settled-page"):
        assert option in said, option


@pytest.mark.parametrize(("quote", "owner", "named"), [
    ("At year end Porsche SE held 157,000,000", "Porsche Automobil Holding SE", True),
    ("Porsche AG held 157,000,000 shares", "Porsche Automobil Holding SE", False),
    ("Volkswagen AG held 157,000,000 shares", "Porsche Automobil Holding SE", False),
    ("BBVA held 49,545,262 shares", "Banco Bilbao Vizcaya Argentaria, S.A.", True),
    ("AB Industrivärden held 32,167,500", "Industrivärden AB (publ)", True),
    ("Prosegur Compañía de Seguridad, S.A. held 49,545,262", "Prosegur Compañía de Seguridad, S.A.", True),
    ("The company held 49,545,262 shares", "Industrivärden AB (publ)", False),
    ("AB Industrivärden held 32,167,500", "Industrivärden", True),
    ("Porsche AG held 157,000,000 shares", "Porsche Automobil Holding", True),
    ("Porsche SE, Volkswagen AG: 157,000,000", "Porsche Automobil Holding SE", True),
    ("Porsche SE holds shares of Volkswagen AG", "Porsche Automobil Holding SE", True)])
def test_which_passage_names_the_group(quote, owner, named):
    assert parts._names(quote, owner) is named


# ---- the command -----------------------------------------------------------------------------


def world(tmp_path):
    data = tmp_path / "data"
    s = Store(data / "valor.sqlite")
    chart = load_us_gaap()[0]
    esef = {"source": Source.ESEF_XBRL.value, "chart_version": chart.version,
            "mapping_version": load_ifrs(chart)[1].version, "insurance_tags": {}}
    s.upsert_company(Company(LEI, "Holder", ticker="HOLD", currency="EUR", accounting_standard="ifrs-full",
                             detail=esef))
    s.replace_facts(LEI, Source.ESEF_XBRL, big())
    s.upsert_company(Company("lei:CASH", "Prosegur Cash", ticker="CASH", currency="EUR",
                             accounting_standard="ifrs-full", detail=esef))
    s.replace_facts("lei:CASH", Source.ESEF_XBRL, [replace(f, company_id="lei:CASH") for f in facts()])
    s.upsert_company(Company("cik:1", "Loews", ticker="L", currency="USD", accounting_standard="us-gaap"))
    s.close()
    return {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}


def said(pdf, year="2025", at="3"):
    return ["--fiscal-year", year, "--method", "market", "--pdf", str(pdf), "--page", at, "--reason", "n"]


def lender_said(env, pdf):
    code, out = run(env, "group-part", "HOLD", "lender", "none", "--pdf", str(pdf), "--page", "1", "--quote",
                    NONE_LENDS)
    assert code == 0, out


def quoted(quotes):
    return [word for quote in quotes for word in ("--quote", quote)]


def test_the_command_takes_the_own_value_and_refuses_a_subsidiary_it_cannot_use(tmp_path, pdf):
    env = world(tmp_path)
    lender_said(env, pdf)
    own = ["group-part", "HOLD", "--self", "--shares", "545,026,866", "--treasury", "12,295,374", "--price",
           "2.60", *said(pdf), *quoted(OWN["quotes"])]
    code, out = run(env, *own)
    assert code == 0, out
    assert out["name"] == "Holder" and out["own"] is True  # its name is the stored one
    other = ["group-part", "HOLD", "--name", "Sub", "--held", "consolidated", "--share", "81.45", *said(pdf),
             "--quote", CASH["quotes"][2]]
    assert run(env, *other, "--from", "L")[1]["error"] == "parts_not_for_sec_filer"
    assert run(env, *other, "--from", "NOPE")[1]["error"] == "group_part_from_not_stored"


def consolidated(pdf, from_company, year="2025", **more):
    printed = {"adjusted": "Adjusted profit of the group 356.7",
               "group_goodwill": "Goodwill of the subsidiary 467,800"}
    out = ["group-part", "HOLD", "--name", "Cash", "--held", "consolidated", "--from", from_company,
           "--share", "81.45", "--issued", "1,484,913,487", "--price", "0.63", "--scale", "thousands",
           *said(pdf, year),
           *quoted([*CASH["quotes"][:3], *(quote for option, quote in printed.items() if option in more)])]
    for option, value in more.items():
        out += [f"--{option.replace('_', '-')}", value]
    return out


def test_the_command_records_a_consolidated_part_of_a_stored_subsidiary(tmp_path, pdf):
    env = world(tmp_path)
    lender_said(env, pdf)
    more = dict(group_goodwill="467,800", adjusted="356.7", adjusted_name="EBITA")
    assert "not the company itself" in run(env, *consolidated(pdf, "HOLD", **more))[1]["message"]
    store = Store(tmp_path / "data" / "valor.sqlite")
    digest = sha256_file(pdf)
    store.upsert_document(Document(f"pdf:{digest}", "lei:CASH", "pdf_report", str(pdf), str(pdf), digest,
                                   "2026-01-01"))
    store.close()
    assert run(env, *consolidated(pdf, "CASH", "2024", **more))[1]["error"] == "group_part_from_other_date"
    code, out = run(env, *consolidated(pdf, "CASH", **more))
    assert code == 0, out
    assert out["from_company"] == "lei:CASH" and out["adjusted_name"] == "EBITA"
    code, out = run(env, "group-part", "HOLD", "remove", str(out["id"]))
    assert code == 0, out
    code, out = run(env, *consolidated(pdf, "CASH", created_by_group=FLOATED, created_by_group_page="3"))
    assert code == 0, out
    assert out["created_by_group"] == FLOATED and out["created_by_group_page"] == 3


def test_the_command_takes_the_subsidiary_as_it_is_stored(tmp_path, pdf):
    env = world(tmp_path)
    lender_said(env, pdf)
    store = Store(tmp_path / "data" / "valor.sqlite")
    cash = store.company("lei:CASH")
    store.upsert_company(replace(cash, detail=cash.detail | {"mapping_version": "old"}))
    store.close()
    assert run(env, *consolidated(pdf, "CASH"))[1]["error"] == "stale_data"


def test_the_command_settles_the_swapped_names(tmp_path, pdf, other):
    env = world(tmp_path)
    lender_said(env, pdf)
    argv = ["group-part", "HOLD", "--name", "Skanska", "--held", "financial", "--line", "noncurrent",
            "--shares", "32,167,500",
            "--price", "245.00", "--share", "7.7", "--carrying", "7,881,000", "--scale", "thousands",
            *said(pdf, at="1"), "--issued", "418,000,000@1", "--settled-by", str(other), "--settled-quote",
            "Skanska shares issued at the year end 418,000,000",
            *quoted(["Skanska all classes 32,167,500", f"Skanska price {CLOSE} 245.00",
                     "Skanska stake per cent 7.7", "Skanska carrying amount 7,881,000"])]
    code, out = run(env, *argv)
    assert code == 0, out
    assert out["settled_by"]["pdf_sha256"] == sha256_file(other)
    assert run(env, "group-part", "HOLD", "remove", str(out["id"]))[0] == 0
    first = argv.index("--issued")
    code, out = run(env, *argv[:first], "--settled-by", str(other), "--settled-page", "3", "--settled-quote",
                    "Holder owned of Skanska shares 32,167,500", *argv[argv.index("--quote"):])
    assert code == 0, out
    assert out["settled_by"]["form"] == "shares" and out["settled_by"]["page"] == 3
    assert "share" in out["figures"]


@pytest.mark.parametrize(("option", "says"), [
    ("--shares", "whole number"), ("--shares", ":thousands"), ("--price", ":pence"),
    ("--self", "own market value"), ("--from", "consolidated"), ("--issued", "shares issued"),
    ("--treasury", "--self"), ("--group-goodwill", "goodwill"), ("--adjusted", "adjusted profit"),
    ("--adjusted-name", "--adjusted"), ("--created-by-group", "passage"),
    ("--created-by-group-page", "page"), ("--settled-by", "another document"),
    ("--settled-quote", "--settled-by"),
    ("--settled-page", "page of --settled-by"),
    ("--settled-by", "names the part most")])
def test_the_help_says_what_each_option_takes(option, says):
    commands = next(a for a in build_parser()._actions if a.dest == "command").choices
    action = commands["group-part"]._option_string_actions[option]
    assert says in (action.help or ""), action.help
    assert len(action.help) <= 110
