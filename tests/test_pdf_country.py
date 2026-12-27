"""PDF import is of Europe and Switzerland (spec of the sum of the parts, H): refused with its name, not by
chance. Offshore seats of companies listed in Europe pass with the passage that names the market."""

import json

import pytest
from pdf_support import ACME_PDF_PAGES, ACME_TITLES, EN, Page, acme_candidates, acme_statements, make_pdf
from test_pdf_cli import SWISS, imported, labels, run, store_of  # noqa: F401 - the fixture of the labels

from valor.pdf import importer
from valor.store import Company

LONDON = "The shares are listed on the London Stock Exchange."
HONG_KONG = "The shares are listed on The Stock Exchange of Hong Kong."
BOTH = "The shares are listed on the London Stock Exchange and in Hong Kong."
# a cover of a few words would count as a page with no text layer
COVER = "This report is presented by the board of directors to the shareholders of the company."


def saying(tmp_path, isin, country, *said, name="acme", **company):
    """Acme's report of 2024 with its cover saying ``said``; ``company`` replaces fields of the company."""
    statements = acme_statements(2024)
    pages = [Page("Acme Holdings annual report", tuple((s, None, None) for s in (COVER, *said)), years=None,
                  note="Annual report and accounts.")]
    for statement, pdf_page in ACME_PDF_PAGES.items():
        rows = tuple((ln.label, ln.current, ln.comparative) for ln in statements[statement])
        pages.append(Page(ACME_TITLES[statement], rows, footer=str(pdf_page - 1), years=(2024, 2023)))
    folder = tmp_path / "reports"
    folder.mkdir(exist_ok=True)
    pdf = make_pdf(folder / f"{name}.pdf", pages)
    data = acme_candidates(pdf, 2024, company={**SWISS, "isin": isin, "country": country, **company})
    read = [(ln, column) for lines in statements.values() for ln in lines for column in ("current",
                                                                                         "comparative")]
    for cand, (ln, column) in zip(data["candidates"], read, strict=True):
        cand.update(label=ln.label, printed=EN.render(ln.current if column == "current" else ln.comparative))
    path = folder / f"{name}.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return str(path)


def refused(capsys, tmp_path, isin, path, *more):
    code, err = run(capsys, tmp_path, "pdf-import", isin, path, *more)
    assert code == 1, err
    return err["error"]


def passage(quote, page=1):
    return ("--listed-quote", quote, "--listed-page", str(page))


def nothing_stored(tmp_path):
    """No company, so no report row and no document either, and no copy of the PDF nor its text."""
    pdfs = tmp_path / "data" / "documents" / "pdf"
    return store_of(tmp_path).companies() == [] and (not pdfs.exists() or not any(pdfs.iterdir()))


def test_a_hong_kong_issuer_is_refused_with_the_reason(capsys, tmp_path):
    path = saying(tmp_path, "HK0000000007", "HK", HONG_KONG)
    assert refused(capsys, tmp_path, "HK0000000007", path) == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, "HK0000000007", path, "--no-esef") == "pdf_country_not_supported"
    assert nothing_stored(tmp_path)


def test_switzerland_still_passes(capsys, tmp_path):
    imported(capsys, tmp_path, 2024)


@pytest.mark.parametrize("country,isin", [("JE", "JE0000000003"), ("GG", "GG0000000004"),
                                          ("IM", "IM0000000004"), ("BM", "BMG000000007"),
                                          ("KY", "KY0000000006")])
def test_an_offshore_seat_needs_the_passage_of_a_european_market(capsys, tmp_path, country, isin):
    path = saying(tmp_path, isin, country, LONDON, HONG_KONG)
    assert refused(capsys, tmp_path, isin, path) == "esef_not_fetched"
    assert refused(capsys, tmp_path, isin, path, "--no-esef") == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, isin, path, "--no-esef",
                   *passage(HONG_KONG)) == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, isin, path, "--no-esef",
                   *passage(LONDON, 2)) == "pdf_country_not_supported"  # not on that page
    assert nothing_stored(tmp_path)
    code, out = run(capsys, tmp_path, "pdf-import", isin, path, "--no-esef", *passage(LONDON))
    assert code == 0, out
    assert store_of(tmp_path).company(f"pdf:{isin}").detail["listed"] == {"quote": LONDON, "page": 1}


def test_a_passage_that_names_london_and_hong_kong_names_a_european_market(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "BM", BOTH)
    code, out = run(capsys, tmp_path, "pdf-import", "BMG000000007", path, "--no-esef", *passage(BOTH))
    assert code == 0, out


def test_the_passage_is_stored_and_read_with_plain_spaces(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "BM", LONDON)
    typed = "The shares are listed on the London\nStock  Exchange."
    code, out = run(capsys, tmp_path, "pdf-import", "BMG000000007", path, "--no-esef", *passage(typed))
    assert code == 0, out
    assert store_of(tmp_path).company("pdf:BMG000000007").detail["listed"] == {"quote": LONDON, "page": 1}


def test_the_name_of_a_market_alone_is_no_passage(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "BM", "Euronext", LONDON)
    assert refused(capsys, tmp_path, "BMG000000007", path, "--no-esef",
                   *passage("Euronext")) == "pdf_country_not_supported"


@pytest.mark.parametrize("market", [
    "London Stock Exchange", "Alternative Investment Market", "AIM market", "Euronext Paris",
    "Borsa Italiana", "Frankfurt Stock Exchange", "Frankfurter Wertpapierbörse", "Deutsche Börse", "XETRA",
    "SIX Swiss Exchange", "Bolsa de Madrid", "Bolsas de Madrid", "Nasdaq Stockholm", "Nasdaq Copenhagen",
    "Nasdaq Helsinki", "Nasdaq Iceland", "Nasdaq Nordic", "Oslo Børs", "Oslo Stock Exchange",
    "Warsaw Stock Exchange", "Vienna Stock Exchange", "Wiener Börse", "Athens Exchange",
    "Athens Stock Exchange", "Luxembourg Stock Exchange"])
def test_the_european_markets_of_the_list(market):
    assert importer.EUROPEAN_MARKET.search(f"The shares are listed on the {market}.")


@pytest.mark.parametrize("market", ["Stock Exchange of Hong Kong", "New York Stock Exchange", "Nasdaq",
                                    "Nasdaq Global Select Market", "Singapore Exchange",
                                    "Australian Securities Exchange", "Toronto Stock Exchange",
                                    "Johannesburg Stock Exchange"])
def test_no_other_market_is_european(market):
    assert not importer.EUROPEAN_MARKET.search(f"The shares are listed on the {market}.")


def test_an_offshore_isin_under_a_seat_outside_the_list_needs_the_passage(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "HK", LONDON)
    assert refused(capsys, tmp_path, "BMG000000007", path) == "esef_not_fetched"
    assert refused(capsys, tmp_path, "BMG000000007", path, "--no-esef") == "pdf_country_not_supported"
    code, out = run(capsys, tmp_path, "pdf-import", "BMG000000007", path, "--no-esef", *passage(LONDON))
    assert code == 0, out
    detail = store_of(tmp_path).company("pdf:BMG000000007").detail
    assert detail["country"] == "HK" and detail["listed"]["page"] == 1


def test_an_offshore_isin_under_a_seat_of_the_list_asks_for_no_passage(capsys, tmp_path):
    path = saying(tmp_path, "JE0000000003", "CH", LONDON)
    assert refused(capsys, tmp_path, "JE0000000003", path, *passage(LONDON)) == "usage"
    code, out = run(capsys, tmp_path, "pdf-import", "JE0000000003", path)
    assert code == 0, out
    assert "listed" not in store_of(tmp_path).company("pdf:JE0000000003").detail


def test_the_isin_of_europe_admits_no_seat_outside_the_list(capsys, tmp_path):
    path = saying(tmp_path, "GB0000000017", "US", LONDON)
    assert refused(capsys, tmp_path, "GB0000000017", path, "--no-esef") == "pdf_country_not_supported"


@pytest.mark.parametrize("country,isin,more,code", [
    (" ch ", "CH0000000015", (), None),
    (" hk ", "HK0000000007", ("--no-esef",), "pdf_country_not_supported"),
    (" je ", "JE0000000003", ("--no-esef",), "pdf_country_not_supported"),
    (" je ", "JE0000000003", ("--no-esef", *passage(LONDON)), None)])
def test_a_country_typed_small_or_with_spaces_is_the_same_country(capsys, tmp_path, country, isin, more,
                                                                  code):
    path = saying(tmp_path, isin, country, LONDON)
    got, out = run(capsys, tmp_path, "pdf-import", isin, path, *more)
    assert out.get("error") == code and got == (0 if code is None else 1), out
    if code is None:
        assert store_of(tmp_path).company(f"pdf:{isin}").detail["country"] == country.strip().upper()


def test_the_country_is_refused_before_anything_that_would_not_serve(capsys, tmp_path):
    """Neither a passage to drop nor a field of the file to put right would let the report in."""
    path = saying(tmp_path, "HK0000000007", "HK", LONDON, standard="hkfrs")
    assert refused(capsys, tmp_path, "HK0000000007", path) == "pdf_country_not_supported"
    assert refused(capsys, tmp_path, "HK0000000007", path, *passage(LONDON)) == "pdf_country_not_supported"
    path = saying(tmp_path, "BMG000000007", "BM", LONDON, standard="hkfrs")
    assert refused(capsys, tmp_path, "BMG000000007", path, "--no-esef") == "pdf_country_not_supported"


def test_a_stored_company_of_another_seat_goes_on(capsys, tmp_path):
    store = store_of(tmp_path)
    store.upsert_company(Company("pdf:HK0000000007", "Acme Holdings", ticker="ACME", isin="HK0000000007",
                                 accounting_standard="ifrs-full", currency="CHF",
                                 detail={"source": "pdf", "country": "HK", "tickers": ["ACME"]}))
    store.close()
    path = saying(tmp_path, "HK0000000007", "HK", HONG_KONG)
    code, out = run(capsys, tmp_path, "pdf-import", "HK0000000007", path)
    assert code == 0, out
    assert run(capsys, tmp_path, "pdf-recheck", "pdf:HK0000000007")[0] == 0


def test_an_offshore_company_once_stored_keeps_its_passage_and_asks_no_more(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "BM", LONDON)
    assert run(capsys, tmp_path, "pdf-import", "BMG000000007", path, "--no-esef", *passage(LONDON))[0] == 0
    code, out = run(capsys, tmp_path, "pdf-import", "BMG000000007", path)
    assert code == 0, out
    assert run(capsys, tmp_path, "pdf-recheck", "pdf:BMG000000007")[0] == 0
    assert store_of(tmp_path).company("pdf:BMG000000007").detail["listed"] == {"quote": LONDON, "page": 1}


def test_the_passage_is_of_offshore_seats_only(capsys, tmp_path):
    path = saying(tmp_path, "CH0000000015", "CH", LONDON)
    assert refused(capsys, tmp_path, "CH0000000015", path, "--listed-quote", LONDON,
                   "--listed-page", "1") == "usage"
    assert refused(capsys, tmp_path, "CH0000000015", path, "--listed-page", "1") == "usage"


def test_the_quote_and_its_page_go_together(capsys, tmp_path):
    path = saying(tmp_path, "BMG000000007", "BM", LONDON)
    assert refused(capsys, tmp_path, "BMG000000007", path, "--no-esef", "--listed-quote", LONDON) == "usage"
    assert refused(capsys, tmp_path, "BMG000000007", path, "--no-esef", "--listed-page", "1") == "usage"
    assert nothing_stored(tmp_path)
