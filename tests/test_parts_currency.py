"""What ``valor group-part`` reads as the currency of a price or of a value: no word of a proper name, no
mark of another figure as proof, and no «pesos», «reales» or «kr» taken for the euros of the record."""

# ruff: noqa: F811  (the fixtures of the records are imported and then asked for by name)
from __future__ import annotations

import pytest
from pdf_support import make_pdf
from test_parts_record import CLOSE, LEI, NONE_LENDS, add, lend, page, pdf, store  # noqa: F401

from valor import parts
from valor.store import Company

SHARES = ("Shares issued " + CLOSE, "80,000,000")


def priced(store, tmp_path, label, figure="20.00", *, name="Grupo", own=True, currency=None, quote=None,
           **more):
    rows = [(NONE_LENDS, None), SHARES, (label, figure)]
    made = make_pdf(tmp_path / "price.pdf", [page("Price", *rows)])
    lend(store, made)
    said = quote or f"{label} {figure}"
    quotes = [" ".join(SHARES), said]
    if own:
        stake = dict(own=True, held=None, carrying=None)
    else:  # a stake has what the balance sheet carries it at
        stake = dict(own=False, held="financial", carrying="172812")
        made = make_pdf(tmp_path / "price.pdf",
                        [page("Price", *rows, ("Shares carrying amount", "172,812"))])
        quotes.append("Shares carrying amount 172,812")
    return add(store, made, name=name, method="market", shares="80,000,000", price="20.00", scale="units",
               currency=currency, quotes=quotes, **(stake | more))


def refused(store, tmp_path, label, figure="20.00", **more):
    with pytest.raises(parts.PartError) as caught:
        priced(store, tmp_path, label, figure, **more)
    assert caught.value.code == "group_part_price_currency", str(caught.value)
    return str(caught.value)


# ---- a proper name is no currency -------------------------------------------------------------


@pytest.mark.parametrize(("name", "printed"), [
    ("Sterling Capital", "Sterling Capital"), ("Franco-Nevada", "Franco-Nevada"),
    ("Dollar Tree", "Dollar Tree"), ("Corona", "Corona"), ("Libra", "Libra"),
    ("Sterling Capital Partners", "Sterling Capital"), ("Dollar Tree, Inc.", "DOLLAR TREE"),
    ("Franco Nevada Corporation", "Franco-Nevada"), ("Corona, S.A.", "Corona"),
    ("Sterling", "Sterling Capital"), ("Peso Holdings", "Peso"), ("Reales Sitios", "Reales Sitios")])
def test_a_word_of_the_name_of_the_part_is_no_currency(store, tmp_path, name, printed):
    priced(store, tmp_path, f"{printed} closing price {CLOSE}", name=name, own=False)


def test_nor_a_word_of_the_name_of_the_company(store, tmp_path):
    store.upsert_company(Company(LEI, "Libra Group, S.A.", currency="EUR"))
    priced(store, tmp_path, f"Libra closing price {CLOSE}")


@pytest.mark.parametrize(("name", "label"), [
    ("Sterling Capital", f"Sterling Capital closing price in pounds sterling {CLOSE}"),
    ("Sterling Capital", f"Sterling Capital closing price {CLOSE} in Sterling"),
    ("Sterling", f"Sterling closing price in Sterling {CLOSE}"),
    ("Libra", f"Libra closing price {CLOSE} libras"),
    ("Dollar Tree", f"Dollar Tree closing price in dollars {CLOSE}"),
    ("Franco-Nevada", f"Franco-Nevada closing price {CLOSE} US$"),
    ("Sterling", f"Sterling closing price, sterling, {CLOSE}")])
def test_a_currency_outside_the_name_is_still_read(store, tmp_path, name, label):
    refused(store, tmp_path, label, name=name, own=False)


def test_nor_is_a_name_in_a_header_quoted_apart(store, tmp_path):
    header = f"Sterling Capital holdings {CLOSE}"
    rows = [(NONE_LENDS, None), SHARES, (header, None), ("Closing price of the share", "20.00")]
    made = make_pdf(tmp_path / "header.pdf", [page("Price", *rows)])
    lend(store, made)
    add(store, made, name="Sterling Capital", own=True, held=None, carrying=None, shares="80,000,000",
        price="20.00", scale="units", quotes=[" ".join(SHARES), header, "Closing price of the share 20.00"])


# ---- a mark stuck to another figure does not count for this one -------------------------------


@pytest.mark.parametrize("figure", ["20.00 (USD 23.40)", "20.00 (23.40 USD)", "20.00 / USD 23.40"])
def test_the_mark_of_the_conversion_is_not_the_currency_of_the_price(store, tmp_path, figure):
    refused(store, tmp_path, f"Closing price {CLOSE}", figure, currency="USD")


def test_a_foreign_mark_of_another_figure_asks_first_to_quote_the_own_one(store, tmp_path):
    said = refused(store, tmp_path, f"Closing price {CLOSE}", "20.00 (USD 23.40)")
    assert said.index("quote the --price with its own currency") < said.index("--currency <code>")


def test_a_conversion_beside_a_price_is_not_its_currency_in_the_accounts_of_another(store, tmp_path):
    """The accounts are in dollars and the dollars are the conversion: the 20.00 is something else."""
    refused(store, tmp_path, f"Closing price {CLOSE}", "20.00 (USD 23.40)", currency="USD",
            reporting_currency="USD")


@pytest.mark.parametrize("figure", ["20.00 and a fee of USD 5.00", "20.00 and a fee of 5.00 USD"])
def test_the_mark_of_another_figure_does_not_show_that_of_the_price(store, tmp_path, figure):
    refused(store, tmp_path, f"Closing price {CLOSE}", figure, currency="USD")


@pytest.mark.parametrize("label", ["Closing price in 2025 USD, of the share",
                                   "Closing price in USD 2025, of the share"])
def test_a_year_is_no_other_figure(store, tmp_path, label):
    priced(store, tmp_path, label, currency="USD")


def test_a_mark_of_the_record_stuck_elsewhere_is_nothing_in_the_currency_of_the_accounts(store, tmp_path):
    priced(store, tmp_path, f"Closing price {CLOSE}", "20.00 and a fee of EUR 5.00")


# ---- pesos, reales and kr are not clear -------------------------------------------------------


@pytest.mark.parametrize(("label", "figure", "word"), [
    (f"Closing price {CLOSE} in pesos", "20.00", "pesos"),
    (f"Closing price {CLOSE}", "20.00 pesos", "pesos"),
    (f"Closing price {CLOSE} in millions of pesos", "20.00", "pesos"),
    (f"Closing price {CLOSE} reales", "20.00", "reales"),
    (f"Closing price {CLOSE} kr", "20.00", "kr"),
    (f"Closing price {CLOSE}", "Kr 20.00", "Kr")])
def test_a_currency_that_does_not_say_which_does_not_pass_as_euros(store, tmp_path, label, figure, word):
    said = refused(store, tmp_path, label, figure)
    assert word in said and "does not say which currency" in said, said


@pytest.mark.parametrize(("label", "currency"), [
    ("pesos", "MXN"), ("pesos", "PHP"), ("kr", "SEK"), ("kr", "NOK"), ("reales", "BRL")])
def test_it_is_taken_when_the_currency_given_is_one_it_can_be(store, tmp_path, label, currency):
    priced(store, tmp_path, f"Closing price {CLOSE} {label}", currency=currency)


@pytest.mark.parametrize("label", [
    f"Closing price {CLOSE} of the real estate company", f"Closing price of the derechos reales {CLOSE}",
    f"Closing price used for the pesos of the portfolio {CLOSE}"])
def test_the_same_words_about_something_else_say_nothing(store, tmp_path, label):
    priced(store, tmp_path, label)


# ---- the review of 1c761ff: one table ----------------------------------------------------------

SHARE = "Closing price of the share"
TAKEN, REFUSED = True, False


def row(name, label, currency=None, *, figure="20.00", taken=REFUSED, header=None):
    said = f"{name}: {header + ' / ' if header else ''}{label} {figure} [{currency or 'EUR'}]"
    return pytest.param(name, label, figure, currency, header, taken, id=said)


REVIEW = [
    # the part is called by a currency word: the real currency is not wiped with the name
    row("Sterling", "Closing price (Sterling)"),
    row("Sterling", "Closing price in millions of Sterling"),
    row("Sterling", "Closing price British Sterling"),
    row("Sterling Group", "Closing price (Sterling)"),
    row("Sterling Group", "Closing price in millions of Sterling"),
    row("Sterling Group", "Closing price British Sterling"),
    row("Sterling Group", "Sterling Group closing price (Sterling)"),
    row("Sterling", "Closing price", figure="Sterling 20.00"),
    row("Sterling", "Closing price", figure="20.00 Sterling"),
    row("Sterling", "Closing price of Sterling"),
    row("SEK Holdings", "SEK Holdings closing price SEK"),
    row("SEK Holdings", "Closing price SEK"),
    row("SEK Holdings", "Closing price SEK, of the share"),
    row("Sterling", "Sterling closing price", taken=TAKEN),
    row("SEK Holdings", "SEK Holdings closing price", taken=TAKEN),
    # good quotations: a date, «000» or the 1 of «in USD 1» is no other amount
    row("Grupo", "Share price, USD 31 December 2025:", "USD", taken=TAKEN),
    row("Grupo", "Share price in USD: 31.12.2025", "USD", taken=TAKEN),
    row("Grupo", SHARE, "USD", figure="20.00 USD 2025", taken=TAKEN),
    row("Grupo", "Amounts in US$ 000, share price", "USD", taken=TAKEN),
    row("Grupo", "Amounts in US$ '000, share price", "USD", taken=TAKEN),
    row("Grupo", "US$000 except per share: price", "USD", taken=TAKEN),
    row("Grupo", "Share price (in USD 1)", "USD", taken=TAKEN),
    row("Grupo", SHARE, "USD", header="Amounts in US$ 000", taken=TAKEN),
    row("Grupo", "Share price, USD 31 December 2025:"),
    # «peso» as a weight
    row("Grupo", "Precio de la acción", figure="20,00, peso en cartera 35%", taken=TAKEN),
    row("Grupo", "Precio de la acción", figure="20.00 peso 35%", taken=TAKEN),
    row("Grupo", "Precio de la acción", figure="20.00 peso en cartera", taken=TAKEN),
    row("Grupo", "Price", figure="20.00 peso of the portfolio", taken=TAKEN),
    # currencies that entered as euros
    row("Grupo", SHARE, header="Amounts in thousands of Argentine pesos"),
    row("Grupo", "Closing price SEKm"),
    row("Grupo", "Closing price MSEK"),
    row("Grupo", "Closing price Tkr"),
    row("Grupo", "Closing price usd"),
    row("Grupo", "Closing price in Brazilian reals"),
    row("Grupo", "Closing price in krónur"),
    row("Grupo", "Closing price Ps."),
    row("Grupo", "Closing price SEKm", "SEK", taken=TAKEN),
    row("Grupo", "Closing price usd", "USD", taken=TAKEN),
    row("Grupo", "Closing price in Brazilian reals", "BRL", taken=TAKEN),
    row("Grupo", "Closing price in krónur", "ISK", taken=TAKEN),
    row("Grupo", "KKR closing price", taken=TAKEN),
    # converted beside the figure, or another figure's mark under a header in dollars
    row("Grupo", SHARE, figure="20.00, equivalent to EUR 17.10"),
    row("Grupo", SHARE, figure="20.00 (equivalent to EUR 17.10)"),
    row("Grupo", SHARE, figure="20.00 and a debt of EUR 5.00", header="Figures in USD"),
    row("Grupo", SHARE, figure="20.00 and a debt of EUR 5.00", taken=TAKEN),
]

# ---- the review of a8dec4d, in the same table --------------------------------------------------

YEAR_END = "Share price (EUR) at year end"
REVIEW += [
    # codes, also with a scale before or after them
    *(row("Grupo", f"Closing price {code}") for code in (
        "PHP", "(PHP)", "in PHP", "UYU", "DOP", "CUP", "BOB", "RUB", "AED", "PEN", "THB", "IDR", "MYR",
        "SAR", "VND", "SEKM", "USDmn", "SEKmn", "USDM", "mUSD", "mSEK", "bnUSD", "bnSEK", "Usd", "Sek")),
    *(row("Grupo", f"Closing price {code}", code_of, taken=TAKEN) for code, code_of in (
        ("PHP", "PHP"), ("RUB", "RUB"), ("SEKM", "SEK"), ("mUSD", "USD"), ("bnUSD", "USD"))),
    *(row("Grupo", SHARE, header=header) for header in (
        "Amounts in PHP millions", "Figures in USDmn", "SEKM unless said", "In thousands of Philippine pesos",
        "Expressed in krona")),
    row("Grupo", "Closing price in krona"),
    row("Grupo", "Closing price in króna"),
    row("Grupo", "Closing price in krona", "SEK", taken=TAKEN),
    # converted, with a word between
    *(row("Grupo", SHARE, figure=f"20.00 {converted}") for converted in (
        "(approximately EUR 17.10)", "(approx. €17.10)", "(c. EUR 17.10)", "(i.e. EUR 17.10)",
        "[EUR 17.10]", "or EUR 17.10", ", equivalent to approximately EUR 17.10",
        ", approximately EUR 17.10", ", representing EUR 17.10", "(about 17.10 EUR)")),
    # a total in millions is not the price converted
    *(row("Grupo", YEAR_END, figure=f"20.00, {total}", taken=TAKEN) for total in (
        "corresponding to EUR 1,600 million", "equivalent to EUR 1,600 million of market value",
        "equal to EUR 1.6 billion", "representing EUR 1,600m", "or EUR 1.6bn")),
    row("Grupo", YEAR_END, figure="20.00 (EUR 1,600 million)", taken=TAKEN),
    row("Grupo", YEAR_END, figure="20.00 (1.600 millones EUR)", taken=TAKEN),
    row("Grupo", YEAR_END, figure="20.00 (EUR m 1,600)", taken=TAKEN),
    # the number of a footnote, a level, a note or a year of account is no amount
    *(row("Grupo", label, "USD", taken=TAKEN) for label in (
        "Share price(1) USD, at year end", "Share price at FY25, USD per share at year end",
        "Level 1 USD quoted price per share", "Note 12 US dollar share price at year end")),
    # a part called Sterling
    row("Sterling", "Closing price Sterling per share"),
    row("Sterling", "Share price - Sterling per share"),
    row("Sterling", "Closing price, Sterling, per share"),
]


@pytest.mark.parametrize(("name", "label", "figure", "currency", "header", "taken"), REVIEW)
def test_the_cases_of_the_review(store, tmp_path, name, label, figure, currency, header, taken):
    rows = [(NONE_LENDS, None), SHARES, *([(header, None)] if header else []), (label, figure)]
    made = make_pdf(tmp_path / "review.pdf", [page("Price", *rows)])
    lend(store, made)
    quotes = [" ".join(SHARES), *([header] if header else []), f"{label} {figure}"]

    def record():
        add(store, made, name=name, own=True, held=None, carrying=None, shares="80,000,000",
            price="20.00",
            scale="units", currency=currency, quotes=quotes)

    if taken:
        record()
    else:
        with pytest.raises(parts.PartError) as caught:
            record()
        assert caught.value.code == "group_part_price_currency", str(caught.value)
