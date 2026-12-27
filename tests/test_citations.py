"""A quotation against the stored text it cites: page, section, snapshot, and what makes it fail."""

import hashlib

import pytest

from valor.citations import Source, _heading, split_cita, verify

FILING = """Item 1. Business
Apple designs, manufactures and markets smartphones.
Item 1A. Risk Factors
The Company's business, reputation, results of operations, financial condition and stock price can be
affected by a number of factors, whether currently known or unknown.
The Company depends on component and product manufacturing provided by outsourcing partners.
Item 1B. Unresolved Staff Comments
None at this time, and the Company has no unresolved staff comments.
"""
FILING_WITH_CONTENTS = ("Item 1. Business\nItem 1A. Risk Factors\nItem 1B. Unresolved Staff Comments\n\f"
                        + FILING)
PAPER = ("Primera pagina: la caja neta crecio con fuerza este año.\fSegunda pagina: la deuda financiera "
         "bajo de forma clara.\fTercera: sin cambios en absoluto durante todo el año.")


def source(tmp_path, text, ident="0000320193-23-000106", kind="sec_filing", sha=None):
    path = tmp_path / f"{ident}.txt"
    data = text.encode("utf-8")
    path.write_bytes(data)
    return Source(ident, kind, str(path), sha or hashlib.sha256(data).hexdigest())


def code(result):
    return result[0] if result else None


def test_the_cita_is_a_document_and_a_locator_that_may_have_commas():
    assert split_cita(" 0000320193-23-000106 , Item 1A, Risk Factors ") == (
        "0000320193-23-000106", "Item 1A, Risk Factors")
    assert split_cita("web-0123456789ab") == ("web-0123456789ab", "")
    assert split_cita("") == ("", "")


def test_a_quotation_in_the_cited_section_is_verified(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert verify("results of operations, financial condition", src, "item 1a") is None


def test_typography_case_and_line_breaks_are_not_differences(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company’s business, reputation, RESULTS OF OPERATIONS", src, "Item 1A") is None
    assert verify("stock price can be affected by a number", src, "Item 1A") is None  # across a line end


def test_one_word_changed_or_missing_is_not_the_quotation(tmp_path):
    src = source(tmp_path, FILING)
    assert code(verify("whether currently known or unknown", src, "Item 1A")) is None
    for altered in ("whether currently unknown or known", "whether not currently known or unknown",
                    "whether currently known and unknown"):
        assert code(verify(altered, src, "Item 1A")) == "citation_quote_not_found", altered


def test_a_quotation_from_another_section_is_there_but_not_where_it_says(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("designs, manufactures and markets smartphones", src, "Item 1A")
    assert code(result) == "citation_quote_elsewhere" and "Item 1A" in result[1]
    assert code(verify("designs, manufactures and markets smartphones", src, "Item 1")) is None


def test_an_item_ends_where_the_next_item_begins(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("none at this time, and the Company has no", src, "Item 1B") is None
    assert code(verify("none at this time, and the Company has no", src, "Item 1A")) \
        == "citation_quote_elsewhere"
    assert code(verify("whether currently known or unknown", src, "Item 1B")) == "citation_quote_elsewhere"


def test_a_heading_that_is_no_item_covers_a_bounded_stretch(tmp_path):
    far = "Resumen ejecutivo\n" + "relleno de texto. " * 3000 + "\nfrase lejana del final del documento\n"
    src = source(tmp_path, "Resumen ejecutivo\nfrase cercana al principio del documento\n" + far)
    assert verify("frase cercana al principio del documento", src, "Resumen ejecutivo") is None
    assert code(verify("frase lejana del final del documento", source(tmp_path, far), "Resumen ejecutivo")) \
        == "citation_quote_elsewhere"


def test_the_section_of_the_contents_does_not_hide_the_real_one(tmp_path):
    src = source(tmp_path, FILING_WITH_CONTENTS)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert code(verify("designs, manufactures and markets smartphones", src, "Item 1A")) \
        == "citation_quote_elsewhere"


def test_a_section_may_be_named_by_its_heading(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Risk Factors") is None
    quote = "whether currently known or unknown"
    assert code(verify(quote, src, "Business")) == "citation_quote_elsewhere"
    assert code(verify(quote, src, "Item 9")) == "citation_section_missing"
    assert code(verify(quote, src, "Legal Proceedings")) == "citation_section_missing"


def test_an_ellipsis_lets_the_pieces_be_apart_but_in_order(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company's business ... whether currently known", src, "Item 1A") is None
    assert verify("The Company's business [...] known or unknown", src, "Item 1A") is None
    assert verify("The Company's business … known or unknown", src, "Item 1A") is None
    assert code(verify("whether currently known ... The Company's business", src, "Item 1A")) \
        == "citation_quote_not_found"


WEB = ("Our reported net sales for the full year increased 8.5% in 2023. The non-GAAP measures exclude "
       "one-off items.\n"
       "Employees were 4500 at year end, up from 1,234,567 shares.")


def test_a_quotation_is_found_as_whole_words_not_as_a_piece_of_a_number_or_a_word(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    year = "our reported net sales for the full year increased"
    assert verify(f"{year} 8.5% in 2023", src, "") is None
    assert code(verify(f"{year} 8", src, "")) == "citation_quote_not_found"
    assert code(verify(f"{year} 8.5% in 20", src, "")) == "citation_quote_not_found"
    assert code(verify("GAAP measures exclude one-off items", src, "")) == "citation_quote_not_found"
    assert code(verify("5% in 2023. The non-GAAP measures exclude one-off items", src, "")) \
        == "citation_quote_not_found"
    assert code(verify("ales for the full year increased 8.5% in 2023", src, "")) \
        == "citation_quote_not_found"
    assert code(verify("the non-GAAP measures exclude one-off ite", src, "")) == "citation_quote_not_found"
    assert code(verify("employees were 4500 at year end, up from 1,234", src, "")) \
        == "citation_quote_not_found"
    assert verify("the non-GAAP measures exclude one-off items", src, "") is None


def test_an_em_dash_without_spaces_separates_words_and_a_hyphen_still_joins_them(tmp_path):
    text = "The company grew sales strongly\u2014driven by services revenue\u2014and margins improved.\n"
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("the company grew sales strongly", "driven by services revenue\u2014and margins improved",
                  "grew sales strongly\u2014driven by services revenue",
                  "grew sales strongly - driven by services", "services revenue - and margins improved"):
        assert verify(quote, src, "") is None, quote
    hyphen = source(tmp_path, "The non-GAAP measures exclude one-off items.\n", "web-0123456789ac", "web")
    assert code(verify("GAAP measures exclude one-off items", hyphen, "")) == "citation_quote_not_found"


def test_the_pieces_around_an_ellipsis_are_sentences_not_words(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    year = "our reported net sales for the full year increased 8.5%"
    assert verify(f"{year} ... employees were 4500 at year end", src, "") is None
    for quote in (f"{year} … 4500", f"{year} … 1,234,567 shares … in", f"{year} … of 4500"):
        assert code(verify(quote, src, "")) == "citation_malformed", quote


def test_a_page_is_checked_against_that_page_only(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert verify("la caja neta crecio con fuerza", src, "p. 1") is None
    assert verify("la deuda financiera bajo de forma", src, "p. 2") is None
    assert code(verify("la deuda financiera bajo de forma", src, "p. 1")) == "citation_quote_elsewhere"
    assert verify("la caja neta crecio con fuerza este año. Segunda pagina", src, "pp. 1-2") is None
    assert verify("sin cambios en absoluto durante todo", src, "pág. 3") is None
    assert code(verify("la caja neta crecio con fuerza este año. Segunda pagina", src, "p. 2")) \
        == "citation_quote_elsewhere"


def test_a_page_that_does_not_exist_or_a_text_without_pages(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    quote = "la caja neta crecio con fuerza"
    assert code(verify(quote, src, "p. 4")) == "citation_page_missing"
    assert code(verify(quote, src, "p. 0")) == "citation_page_missing"
    assert code(verify(quote, src, "pp. 3-2")) == "citation_page_missing"
    flat = source(tmp_path, FILING)
    assert code(verify("whether currently known or unknown", flat, "p. 3")) == "citation_locator_unsupported"


def test_the_stored_text_must_be_the_one_the_run_recorded(tmp_path):
    quote = "whether currently known or unknown"
    src = source(tmp_path, FILING, sha="0" * 64)
    assert code(verify(quote, src, "Item 1A")) == "citation_text_changed"
    gone = Source("0000320193-23-000106", "sec_filing", str(tmp_path / "none.txt"), "0" * 64)
    assert code(verify(quote, gone, "Item 1A")) == "citation_text_missing"
    nothing = Source("x", "sec_filing", None, None)
    assert code(verify(quote, nothing, "Item 1A")) == "citation_text_missing"
    no_hash = Source("x", "sec_filing", str(source(tmp_path, FILING).path), None)
    assert code(verify(quote, no_hash, "Item 1A")) == "citation_text_missing"
    folder = Source("x", "sec_filing", str(tmp_path), "0" * 64)  # a path that is not a file
    assert code(verify(quote, folder, "Item 1A")) == "citation_text_missing"


def test_a_filing_is_cited_with_a_place_and_a_web_source_with_its_id_or_nothing(tmp_path):
    quote, other = "whether currently known or unknown", "designs, manufactures and markets smartphones"
    filing = source(tmp_path, FILING)
    assert code(verify(quote, filing, "")) == "citation_malformed"
    web = source(tmp_path, FILING, "web-0123456789ab", "web")
    assert verify(quote, web, "") is None
    assert verify(quote, web, "web-0123456789ab") is None
    assert verify(other, web, "Item 1") is None
    assert code(verify(other, web, "Item 1A")) == "citation_quote_elsewhere"


@pytest.mark.parametrize("quote", ["", "...", "[...]", " … "])
def test_a_quotation_with_no_words_is_malformed(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, FILING), "Item 1A")) == "citation_malformed"


CROSS_REFERENCE = """Item 7. MD&A
Management's discussion starts here and it is long enough.
Item 1A of this Form 10-K describes the risks we face in more detail.
Our biggest customer is leaving us next year and nobody can replace it.
Item 1A. See the risk factors that are described in this report and in the other filings of the Company, here.
The warehouse in the north of the country burned down last winter completely.
Item 8. Financial Statements
Revenue grew twelve percent during the year according to the auditors.
"""


def test_a_line_of_prose_that_begins_with_item_is_not_a_heading(tmp_path):
    src = source(tmp_path, CROSS_REFERENCE)
    assert verify("Our biggest customer is leaving us next year", src, "Item 7") is None
    assert verify("The warehouse in the north of the country burned", src, "Item 7") is None
    assert code(verify("Our biggest customer is leaving us next year", src, "Item 1A")) \
        == "citation_section_missing"
    assert verify("Revenue grew twelve percent during the year", src, "Item 8") is None
    assert code(verify("Revenue grew twelve percent during the year", src, "Item 7")) \
        == "citation_quote_elsewhere"


def test_a_short_line_with_a_separator_and_a_title_is_a_heading(tmp_path):
    for heading in ("Item 7. MD&A", "Item 7: MD&A", "Item 7 - MD&A", "Item 7—MD&A", "Item 7", "ITEM 7."):
        src = source(tmp_path, f"{heading}\nThe discussion of the year is written right here.\n"
                               "Item 8. Statements\nThe notes follow after the statements.\n")
        assert verify("The discussion of the year is written", src, "Item 7") is None, heading
        assert code(verify("The notes follow after the statements", src, "Item 7")) \
            == "citation_quote_elsewhere", heading


def test_a_quotation_of_less_than_five_words_of_text_is_too_short(tmp_path):
    src = source(tmp_path, FILING + "Net debt rose to 45 days of inventory and $1.2 billion in 2023.\n")
    for quote in ("45", "$1.2 billion", "1.2 billion", "the", "net debt rose", "net debt rose to 45",
                  "$1.2 billion in 2023", "45 days of inventory"):
        result = verify(quote, src, "Item 1B")
        assert code(result) == "citation_quote_too_short", quote
    assert verify("net debt rose to 45 days", src, "Item 1B") is None
    assert verify("net debt rose ... to 45 days", src, "Item 1B") is None  # five, over both pieces
    assert verify("debt rose to 45 days of inventory", src, "Item 1B") is None


def test_the_pieces_of_an_ellipsis_are_near_each_other(tmp_path):
    def apart(gap):
        filler = " " + "w" * (gap - 2) + " "
        return source(tmp_path, f"Item 1A. Risk Factors\nalpha beta gamma{filler}delta epsilon zeta\n"
                                f"Item 1B. Other\n", f"{gap:010d}-23-000106")
    assert verify("alpha beta gamma ... delta epsilon zeta", apart(400), "Item 1A") is None
    for gap in (401, 5000):
        assert code(verify("alpha beta gamma ... delta epsilon zeta", apart(gap), "Item 1A")) \
            == "citation_pieces_far_apart", gap


def test_the_nearest_reading_of_a_piece_is_not_the_only_one(tmp_path):
    filler = "w" * 300
    later = "w" * 200
    text = (f"Item 1A. Risk Factors\nalpha beta gamma delta epsilon zeta {filler} delta epsilon zeta {later} "
            "eta theta iota\n")
    src = source(tmp_path, text)
    assert verify("alpha beta gamma ... delta epsilon zeta ... eta theta iota", src, "Item 1A") is None


def test_the_pieces_of_an_ellipsis_are_in_one_section(tmp_path):
    text = "Risk Factors\nalpha beta gamma delta epsilon\nRisk Factors\nzeta eta theta iota kappa\n"
    src = source(tmp_path, text)
    assert verify("alpha beta gamma delta epsilon", src, "Risk Factors") is None
    assert verify("zeta eta theta iota kappa", src, "Risk Factors") is None
    assert code(verify("alpha beta gamma ... zeta eta theta", src, "Risk Factors")) \
        == "citation_quote_elsewhere"


def test_a_heading_is_a_whole_token_of_at_least_four_characters(tmp_path):
    src = source(tmp_path, FILING)
    quote = "whether currently known or unknown"
    for place in ("e", ".", "n", "r", "ris", "Ris", "isk Factors", "Risk Fact"):
        assert code(verify(quote, src, place)) == "citation_section_missing", place
    assert verify(quote, src, "Risk") is None
    assert verify(quote, src, "risk factors") is None


def test_an_item_with_its_title_after_a_comma_is_that_item(tmp_path):
    src = source(tmp_path, FILING)
    quote = "whether currently known or unknown"
    assert verify(quote, src, "Item 1A, Risk Factors") is None
    assert verify(quote, src, "Item 1A. Risk Factors") is None
    assert code(verify(quote, src, "Item 1A, Legal Proceedings")) == "citation_section_missing"
    assert code(verify(quote, src, "Item 1B, Unresolved Staff Comments")) == "citation_quote_elsewhere"


def test_a_part_is_not_an_item_of_the_same_number(tmp_path):
    text = ("Part 1. Financial Information\nItem 1. Business\nThe business is writing software for shops.\n"
            "Part 2. Other Information\nItem 1. Legal Proceedings\n"
            "The lawsuit against the Company was dismissed.\n")
    src = source(tmp_path, text)
    assert verify("The business is writing software for shops", src, "Part 1") is None
    assert code(verify("The lawsuit against the Company was dismissed", src, "Part 1")) \
        == "citation_quote_elsewhere"


def test_a_quotation_does_not_end_inside_a_word_a_hyphen_a_percent_or_an_apostrophe(tmp_path):
    text = ("The Company has said that it can't guarantee future profits. We expect strong operating "
            "cash-flow in 2024. Net sales for the year increased 8% in total. The Company's business is "
            "large and diverse here.\n")
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("the company has said that it can", "we expect strong operating cash",
                  "net sales for the year increased 8", "s business is large and diverse here"):
        assert code(verify(quote, src, "")) == "citation_quote_not_found", quote
    for quote in ("the company has said that it can't guarantee", "we expect strong operating cash-flow",
                  "net sales for the year increased 8% in total", "the company's business is large"):
        assert verify(quote, src, "") is None, quote


def test_a_huge_page_number_is_a_finding_not_a_crash(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    result = verify("la caja neta crecio con fuerza", src, "p. " + "9" * 5000)
    assert result is not None and result[0].startswith("citation_")


def test_the_stored_text_is_read_and_normalised_once_for_a_run(tmp_path, monkeypatch):
    import valor.citations as citations
    src = source(tmp_path, FILING)
    reads, sections = [], []
    real_load, real_section = citations.load_text, citations._section
    monkeypatch.setattr(citations, "load_text", lambda s: reads.append(s.id) or real_load(s))
    monkeypatch.setattr(citations, "_section", lambda t, loc: sections.append(loc) or real_section(t, loc))
    cache: dict = {}
    for _ in range(3):
        assert verify("whether currently known or unknown", src, "Item 1A", cache) is None
    assert verify("designs, manufactures and markets smartphones", src, "Item 1", cache) is None
    assert len(reads) == 1 and sections == ["Item 1A", "Item 1"]
    verify("whether currently known or unknown", src, "Item 1A")
    verify("whether currently known or unknown", src, "Item 1A")
    assert len(reads) == 3  # without a cache, each one reads it


def test_a_text_that_cannot_be_trusted_is_reported_every_time_it_is_cited_in_a_run(tmp_path, monkeypatch):
    import valor.citations as citations
    src = source(tmp_path, FILING, sha="0" * 64)
    cache: dict = {}
    reads = []
    real_load = citations.load_text
    monkeypatch.setattr(citations, "load_text", lambda s: reads.append(s.id) or real_load(s))
    for _ in range(2):
        assert code(verify("whether currently known or unknown", src, "Item 1A", cache)) \
            == "citation_text_changed"
    assert len(reads) == 1
    web = source(tmp_path, "Page without pages in any way.\n", "web-0123456789ab", "web")
    for _ in range(2):
        assert code(verify("these words are not there at all", web, "p. 2", cache)) \
            == "citation_locator_unsupported"


def test_a_line_is_a_heading_up_to_two_hundred_characters(tmp_path):
    def text(width):
        long_line = "Item 8. " + "a" * (width - len("Item 8. "))
        return ("Item 7. MD&A\nManagement discussion of the year runs here and goes on.\n" + long_line
                + "\nThe quote below the long line sits here quietly.\nItem 9. Last\n")
    quote = "The quote below the long line sits here"
    assert code(verify(quote, source(tmp_path, text(200)), "Item 7")) == "citation_quote_elsewhere"
    assert verify(quote, source(tmp_path, text(200)), "Item 8") is None
    assert verify(quote, source(tmp_path, text(201)), "Item 7") is None


def test_a_heading_of_three_characters_is_too_short_to_name_a_section(tmp_path):
    src = source(tmp_path, "FAQ\nThe answers to the questions are written down here.\nItem 2. Last\n")
    result = verify("The answers to the questions are written", src, "FAQ")
    assert code(result) == "citation_section_missing" and "4" in result[1]


def test_a_long_line_that_begins_with_the_heading_words_is_not_the_heading(tmp_path):
    src = source(tmp_path, "Resumen ejecutivo seguido de una frase larga que no es un encabezado de nada\n"
                           "frase uno dos tres cuatro cinco\n")
    assert code(verify("frase uno dos tres cuatro cinco", src, "Resumen ejecutivo")) \
        == "citation_section_missing"


STANDARD = """Item 3. Legal Proceedings
We are not party to any material legal proceedings at this time.
Item 4. Mine Safety Disclosures
Not applicable to the Company in any way.
Item 5. Market for Registrant's Common Equity, Related Stockholder Matters and Issuer Purchases of \
Equity Securities
We have never declared or paid cash dividends on our common stock.
Item 6. [Reserved]
Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations
Revenue grew twelve percent during the year according to the auditors.
Item 12. Security Ownership of Certain Beneficial Owners and Management and Related Stockholder \
Matters
Our directors own about four percent of the outstanding shares.
Item 13. Certain Relationships
Nothing to report in this section of the filing.
"""


def test_the_standard_long_titles_of_a_10k_open_their_items(tmp_path):
    src = source(tmp_path, STANDARD)
    dividends = "We have never declared or paid cash dividends"
    assert max(len(line) for line in STANDARD.splitlines()) > 110  # joined lines: Item 5 has 116 characters
    assert verify(dividends, src, "Item 5") is None
    assert verify(dividends, src, "Item 5, Market for Registrant's Common Equity") is None
    assert code(verify(dividends, src, "Item 4")) == "citation_quote_elsewhere"
    assert verify("Our directors own about four percent", src, "Item 12") is None
    assert code(verify("Our directors own about four percent", src, "Item 7")) == "citation_quote_elsewhere"
    assert verify("Not applicable to the Company in any way", src, "Item 4") is None


def test_a_heading_with_no_punctuation_is_a_heading_but_a_sentence_is_not(tmp_path):
    for heading in ("Item 1A Risk Factors", "ITEM 1A RISK FACTORS", "Item 1A\u2014Risk Factors"):
        src = source(tmp_path, f"Item 1. Business\nWe write software.\n{heading}\n"
                               "Our one customer may leave us.\nItem 2 Properties\n"
                               "We rent one office downtown.\n")
        assert verify("Our one customer may leave us", src, "Item 1A") is None, heading
        assert code(verify("Our one customer may leave us", src, "Item 1")) == "citation_quote_elsewhere"
        assert verify("We rent one office downtown", src, "Item 2") is None, heading
    for prose in ('Item 1A, "Risk Factors," of this Form 10-K describes the risks in more detail',
                  'Item 1A of this report describes the risks we face', "Item 1A describes the risks we face",
                  "Item 1A. See the risk factors described in this report.", "Item 1A: the risks follow;"):
        src = source(tmp_path, f"Item 7. MD&A\nThe discussion starts here.\n{prose}\n"
                               "Our one customer may leave us.\nItem 8. Statements\nThe notes follow here.\n")
        assert verify("Our one customer may leave us", src, "Item 7") is None, prose
        assert code(verify("Our one customer may leave us", src, "Item 1A")) \
            == "citation_section_missing", prose


def test_a_short_line_in_the_middle_of_an_item_does_not_open_a_section(tmp_path):
    text = ("Item 1A. Risk Factors\nThe risks are many and they are described here.\n"
            "Item 7. MD&A\nRisk Factors\nOur one customer may leave us next year.\nItem 8. Statements\n")
    src = source(tmp_path, text)
    assert verify("The risks are many and they are described", src, "Risk Factors") is None
    assert code(verify("Our one customer may leave us next year", src, "Risk Factors")) \
        == "citation_quote_elsewhere"
    plain = source(tmp_path, "Risk Factors\nThe risks are many and they are described here.\n",
                   "web-0123456789ab", "web")
    assert verify("The risks are many and they are described", plain, "Risk Factors") is None


def test_a_title_that_is_not_the_one_of_the_item_says_so(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("whether currently known or unknown", src, "Item 1A, Legal Proceedings")
    assert code(result) == "citation_section_missing" and "title" in result[1]
    result = verify("whether currently known or unknown", src, "Item 9")
    assert "title" not in result[1]


def test_a_locator_names_a_heading_by_its_beginning_and_not_by_a_word_in_it(tmp_path):
    src = source(tmp_path, FILING)
    for place in ("Factors", "Staff Comments", "Item 1B, Staff Comments"):
        assert code(verify("whether currently known or unknown", src, place)) \
            == "citation_section_missing", place
    assert verify("none at this time, and the Company has no", src, "Unresolved Staff") is None


def test_pieces_do_not_overlap(tmp_path):
    src = source(tmp_path, "alpha beta gamma delta epsilon zeta eta theta\n", "web-0123456789ab", "web")
    assert verify("alpha beta gamma delta ... epsilon zeta eta", src, "") is None
    assert code(verify("alpha beta gamma delta ... delta epsilon zeta", src, "")) \
        == "citation_quote_not_found"


def test_a_piece_is_not_cut_out_of_a_longer_word_or_number_by_a_slash_a_dollar_or_a_dotted_letter(tmp_path):
    text = ("We may pay cash and/or stock in future years. We sell in the U.S. and in Europe today. "
            "The dividend was $5/share in 2023 for all holders. Net debt was $8 per share.\n")
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("we may pay cash and", "or stock in future years", "we sell in the U",
                  "5/share in 2023 for all holders"):
        assert code(verify(quote, src, "")) == "citation_quote_not_found", quote
    for quote in ("we may pay cash and/or stock in future years", "we sell in the U.S. and in Europe today",
                  "the dividend was $5/share in 2023 for all holders", "net debt was $8 per share"):
        assert verify(quote, src, "") is None, quote


def test_a_dash_is_not_a_word_of_a_piece(tmp_path):
    src = source(tmp_path, "Net sales for the year rose with growth\u2014driven by services overall.\n",
                 "web-0123456789ab", "web")
    result = verify("Net sales for the year rose ... with growth\u2014driven", src, "")
    assert code(result) is None  # three words ("with growth driven") around the dash
    result = verify("Net sales for the year rose ... growth\u2014driven", src, "")
    assert code(result) == "citation_malformed"
    assert code(verify("Net sales for the year rose ... growth - driven", src, "")) == "citation_malformed"


def test_a_phrase_that_occurs_many_times_does_not_make_the_search_slow(tmp_path):
    import time
    block = "alpha beta gamma " + "filler word " * 80
    src = source(tmp_path, block * 600, "web-0123456789ab", "web")
    started = time.process_time()
    result = verify("alpha beta gamma ... nothing like this anywhere", src, "")
    assert code(result) == "citation_quote_not_found"
    assert verify("alpha beta gamma filler word filler word filler", src, "") is None
    assert time.process_time() - started < 4  # quadratic, this took more than ten seconds


def test_a_piece_is_whole_at_the_limit_of_its_window(tmp_path):
    def apart(tail):
        filler = " " + "w" * 398 + " "
        text = f"alpha beta gamma{filler}delta epsilon zeta{tail}\n"
        return source(tmp_path, text, "web-0123456789ab", "web")
    quote = "alpha beta gamma ... delta epsilon zeta"
    assert verify(quote, apart(""), "") is None
    assert verify(quote, apart("."), "") is None
    assert code(verify(quote, apart("x"), "")) == "citation_quote_not_found"
    assert code(verify(quote, apart(".x"), "")) == "citation_quote_not_found"


def test_a_quotation_may_be_inside_marks_and_at_the_end_of_the_text(tmp_path):
    text = ('The auditor said (net sales rose in the year) and "net sales fell in the quarter" and '
            "[net debt was low here] while a line that ends here")
    src = source(tmp_path, text, "web-0123456789ab", "web")
    for quote in ("net sales rose in the year", "net sales fell in the quarter", "net debt was low here",
                  "a line that ends here", "the auditor said (net sales rose in the year)"):
        assert verify(quote, src, "") is None, quote


def test_sentences_that_end_in_a_colon_or_a_comma_are_not_headings(tmp_path):
    for prose in ("Item 1A. The following risks apply:", "Item 1A. Risks, risks, risks,"):
        src = source(tmp_path, f"Item 7. MD&A\nThe discussion starts here.\n{prose}\n"
                               "Our one customer may leave us.\nItem 8. Statements\nThe notes follow here.\n")
        assert verify("Our one customer may leave us", src, "Item 7") is None, prose


def test_a_text_with_parts_only_names_its_sections_by_plain_headings(tmp_path):
    src = source(tmp_path, "Part 1. Overview\nRisk Factors\nThe risks are many and described here today.\n"
                           "Resultados\nNothing else of interest is written here.\n")
    assert verify("The risks are many and described here", src, "Risk Factors") is None


def test_a_place_may_be_written_with_a_colon_or_a_dash_but_not_as_a_sentence(tmp_path):
    src = source(tmp_path, FILING)
    quote = "whether currently known or unknown"
    for place in ("Item 1A: Risk Factors", "Item 1A - Risk Factors", "Item 1A—Risk Factors", "Item 1A"):
        assert verify(quote, src, place) is None, place
    assert code(verify(quote, src, "Item 1A of the report")) == "citation_section_missing"


def test_a_word_in_the_middle_of_a_title_does_not_name_the_heading(tmp_path):
    src = source(tmp_path, "Item 3. Abcd Mine\nThe quarry reports nothing new this year.\nItem 4. Other\n")
    assert code(verify("The quarry reports nothing new this", src, "Mine")) == "citation_section_missing"
    assert verify("The quarry reports nothing new this", src, "Abcd Mine") is None


def test_a_part_before_an_item_on_one_line_is_part_of_the_heading_of_the_item(tmp_path):
    for heading in ("Part I, Item 1. Business", "PART I Item 1. Business", "PART II. Item 1 Business"):
        src = source(tmp_path, f"{heading}\nWe write software for shops.\nPart I, Item 1A. Risk Factors\n"
                               "Our one customer may leave us.\nPART II Item 2. Properties\n"
                               "We rent one small office downtown.\n")
        assert verify("We write software for shops", src, "Item 1") is None, heading
        assert verify("Our one customer may leave us", src, "Item 1A") is None, heading
        assert verify("We rent one small office downtown", src, "Item 2") is None, heading
        assert code(verify("Our one customer may leave us", src, "Item 1")) == "citation_quote_elsewhere"


def test_the_form_with_no_punctuation_is_for_an_item_only(tmp_path):
    src = source(tmp_path, "Item 1. Business\nWe write software for shops.\nSection Civil Penalties\n"
                           "The fines for the shops are written down here.\nItem 2. Properties\n")
    quote = "The fines for the shops are written down"
    assert code(verify(quote, src, "Section Civil")) == "citation_section_missing"
    assert verify(quote, src, "Item 1") is None  # a section is no item: it does not end the item


# ---- round 3 ----

def test_an_em_dash_in_a_stored_html_text_still_separates_words(tmp_path):
    from valor.documents import html_to_text

    stored = html_to_text(
        "<p>Services grew strongly\u2014driven by iPhone sales across all regions this year.</p>".encode())
    assert "strongly - driven" in stored
    web = source(tmp_path, stored, ident="web-0123456789ab", kind="web")
    assert verify("driven by iPhone sales across all regions this year", web, "") is None
    assert verify("Services grew strongly—driven by iPhone sales across all regions", web, "") is None
    assert verify("Services grew strongly - driven by iPhone sales across all regions", web, "") is None


def test_a_heading_ending_in_a_period_is_a_heading_unless_it_reads_as_a_sentence(tmp_path):
    text = ("Item 1. Business.\nWe sell phones to people in many countries around the world.\n"
            "Item 3. Legal Proceedings.\nNothing material is pending against the company today.\n"
            "Item 4. Mine Safety Disclosures.\nNot applicable to this registrant in any way.\n"
            "Item 7. Management's Discussion and Analysis of Financial Condition and Results of Operations.\n"
            "Sales rose during the year under review by a lot.\n")
    src = source(tmp_path, text)
    assert verify("We sell phones to people in many countries", src, "Item 1") is None
    other = verify("Nothing material is pending against the company", src, "Item 1")
    assert code(other) == "citation_quote_elsewhere"
    assert verify("Nothing material is pending against the company", src, "Item 3") is None
    assert verify("Nothing material is pending against the company", src, "Legal Proceedings") is None
    assert verify("Sales rose during the year under review", src, "Item 7") is None
    for ending in (";", ",", ":"):  # a title in capitals that ends otherwise is not a heading either
        capital = text.replace("Item 3. Legal Proceedings.", f"Item 3. Legal Proceedings{ending}")
        assert code(verify("Nothing material is pending against the company", source(tmp_path, capital),
                           "Item 3")) == "citation_section_missing", ending
    prose = text.replace("Item 3. Legal Proceedings.", "Item 3. See the risk factors described here.")
    result = verify("Nothing material is pending against the company", source(tmp_path, prose), "Item 3")
    assert code(result) == "citation_section_missing"


def test_the_last_item_of_the_contents_does_not_swallow_the_document(tmp_path):
    text = ("Item 1. Business\nItem 8. Financial Statements\n\f"
            "Item 1. Business.\nWe sell phones to people in many countries around the world.\n"
            "Item 8. Financial Statements.\nThe audit report is on the next page of this filing.\n")
    src = source(tmp_path, text)
    assert verify("We sell phones to people in many countries", src, "Item 1") is None
    result = verify("We sell phones to people in many countries", src, "Item 8")
    assert code(result) == "citation_quote_elsewhere"


def test_the_place_may_carry_its_part_and_may_name_the_title_with_a_space(tmp_path):
    src = source(tmp_path, FILING)
    for place in ("Part I, Item 1A", "PART I, ITEM 1A", "Part I Item 1A", "Part I, Item 1A, Risk Factors",
                  "Item 1A Risk Factors", "Parte I, Item 1A"):
        assert verify("whether currently known or unknown", src, place) is None, place
    assert code(verify("Apple designs, manufactures and markets smartphones", src, "Part I, Item 1A")) \
        == "citation_quote_elsewhere"
    missing = verify("whether currently known or unknown", src, "Part I, Item 9")
    assert code(missing) == "citation_section_missing"


def test_a_bare_title_in_the_place_is_for_items_only(tmp_path):
    text = "Section Civil Penalties\nThe court may impose a penalty of any size it sees fit.\n"
    src = source(tmp_path, text)
    assert verify("The court may impose a penalty of any size", src, "Section Civil Penalties") is None


def test_the_part_prefix_is_not_slow_on_a_long_run_of_unicode_spaces(tmp_path):
    import time

    text = "Part I" + " " * 40_000 + "x\nItem 1A. Risk Factors\nWhether currently known or unknown to us.\n"
    src = source(tmp_path, text)
    start = time.process_time()
    verify("whether currently known or unknown to us", src, "Item 1A")
    assert time.process_time() - start < 1


def test_a_note_inside_an_item_does_not_end_it(tmp_path):
    text = ("Item 8. Financial Statements\nNote 1. Basis of presentation\n"
            "The statements are prepared under the usual accounting rules.\nItem 9. Changes in Accountants\n"
            "There were none of those during the period covered by it.\n")
    src = source(tmp_path, text)
    assert verify("The statements are prepared under the usual accounting rules", src,
                  "Financial Statements") is None
    assert verify("The statements are prepared under the usual accounting rules", src, "Item 8") is None


def test_a_bare_item_line_does_not_hide_the_item_with_a_title(tmp_path):
    text = ("Item 1A.\nItem 1A. Risk Factors\nWhether currently known or unknown to the company.\n"
            "Item 1B. Unresolved Staff Comments\nNone at this time at all.\n")
    src = source(tmp_path, text)
    assert verify("Whether currently known or unknown to the company", src, "Item 1A, Risk Factors") is None


def test_an_item_that_begins_a_page_is_a_heading(tmp_path):
    text = ("Item 7. Management's Discussion\nSales rose during the year under review by a lot.\f"
            "Item 8. Financial Statements\nThe audit report is on the next page of this filing.\n")
    src = source(tmp_path, text)
    assert code(verify("The audit report is on the next page", src, "Item 7")) == "citation_quote_elsewhere"
    assert verify("The audit report is on the next page", src, "Item 8") is None


def test_the_spanish_part_and_a_title_with_a_figure_are_headings(tmp_path):
    text = ("Parte II, Item 7. Informe\nLas ventas subieron durante todo el ejercicio analizado.\n"
            "Item 5 2023 Annual Report\nThe shares trade on the exchange named in this filing.\n"
            "Item 6. Reserved\nNothing is reported under this item of the form at all.\n")
    src = source(tmp_path, text)
    assert verify("Las ventas subieron durante todo el ejercicio", src, "Item 7") is None
    assert verify("The shares trade on the exchange named", src, "Item 5, 2023 Annual Report") is None


def test_a_title_without_an_item_in_a_text_with_items_says_so(tmp_path):
    text = FILING + "Liquidity and Capital Resources\nWe hold cash and marketable securities of some size.\n"
    result = verify("We hold cash and marketable securities", source(tmp_path, text),
                    "Liquidity and Capital Resources")
    assert code(result) == "citation_section_missing"
    assert "item" in result[1].lower() and "not the start of a line" not in result[1]


def test_a_title_on_the_line_after_the_item_is_found_by_it(tmp_path):
    text = ("Item 1A. Risk Factors 8\nItem 1B. Unresolved Staff Comments 9\n\f"
            "Item 1A.\nRisk Factors\nWhether currently known or unknown to the company.\n"
            "Item 1B.\nUnresolved Staff Comments\nNone at this time at all.\n")
    src = source(tmp_path, text)
    for place in ("Item 1A", "Item 1A, Risk Factors", "Item 1A. Risk Factors", "Risk Factors"):
        assert verify("Whether currently known or unknown to the company", src, place) is None, place


def test_many_dense_pieces_do_not_make_the_search_explode(tmp_path):
    import time

    text = "a a a " * 1500 + "\n"
    src = source(tmp_path, text, ident="web-0123456789ab", kind="web")
    quote = " ... ".join(["a a a a a a"] * 5 + ["zzz zzz zzz"])
    start = time.process_time()
    result = verify(quote, src, "")
    assert time.process_time() - start < 5
    assert code(result) == "citation_quote_not_found"


def test_a_place_that_goes_on_after_its_number_is_not_that_item(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("whether currently known or unknown", src, "Item 1A(b)")
    assert code(result) == "citation_section_missing"


TEN_K_ITEMS = [
    ("1", "Business"),
    ("1A", "Risk Factors"),
    ("1B", "Unresolved Staff Comments"),
    ("1C", "Cybersecurity"),
    ("2", "Properties"),
    ("3", "Legal Proceedings"),
    ("4", "Mine Safety Disclosures"),
    ("5", "Market for Registrant's Common Equity, Related Stockholder Matters and Issuer Purchases of "
          "Equity Securities"),
    ("6", "[Reserved]"),
    ("7", "Management's Discussion and Analysis of Financial Condition and Results of Operations"),
    ("7A", "Quantitative and Qualitative Disclosures About Market Risk"),
    ("8", "Financial Statements and Supplementary Data"),
    ("9", "Changes in and Disagreements With Accountants on Accounting and Financial Disclosure"),
    ("9A", "Controls and Procedures"),
    ("9B", "Other Information"),
    ("9C", "Disclosure Regarding Foreign Jurisdictions that Prevent Inspections"),
    ("10", "Directors, Executive Officers and Corporate Governance"),
    ("11", "Executive Compensation"),
    ("12", "Security Ownership of Certain Beneficial Owners and Management and Related Stockholder Matters"),
    ("13", "Certain Relationships and Related Transactions, and Director Independence"),
    ("14", "Principal Accountant Fees and Services"),
    ("15", "Exhibits and Financial Statement Schedules"),
    ("16", "Form 10-K Summary"),
]
# how filers write the small words of some titles
TEN_K_VARIANTS = [
    ("7A", "Quantitative and Qualitative Disclosures about Market Risk"),
    ("9", "Changes in and Disagreements with Accountants on Accounting and Financial Disclosure"),
]


@pytest.mark.parametrize("number,title", TEN_K_ITEMS + TEN_K_VARIANTS)
@pytest.mark.parametrize("ending", ["", "."])
@pytest.mark.parametrize("case", [str, str.upper])
def test_every_standard_10k_item_title_is_a_heading(number, title, ending, case):
    line = case(f"Item {number}. {title}{ending}")
    heading, _ = _heading(line)
    assert heading is not None and heading[1] == number.lower(), line


@pytest.mark.parametrize("line", [
    "Item 1A. See the risk factors described here.",
    "Item 7. The discussion that follows is about our results.",
    "Item 9. There were no changes with our accountants this year.",
    "Item 8. Refer to the financial statements from page 40 onwards.",
    "Item 7A. Our exposure to market risk is discussed within Item 7.",
    "Item 3. We are not party to any proceedings through the courts.",
    "Item 8. Results understated.",  # a word that only begins like a small word of a title
])
def test_a_sentence_after_an_item_is_not_a_heading(line):
    assert _heading(line)[0] is None, line


def test_a_quote_of_item_9_with_a_period_after_its_title_is_not_in_item_8(tmp_path):
    contents = "".join(f"Item {n}. {t}\n" for n, t in TEN_K_ITEMS + TEN_K_VARIANTS[1:]) + "\f"
    body = ("Item 8. Financial Statements and Supplementary Data.\n"
            "The audit report is on the next page of this filing.\n"
            "Item 9. Changes in and Disagreements with Accountants on Accounting and Financial Disclosure.\n"
            "There have been no disagreements with our accountants at all.\n"
            "Item 9A. Controls and Procedures.\nOur controls were effective at the end of the year.\n")
    src = source(tmp_path, contents + body)
    quote = "There have been no disagreements with our accountants"
    assert verify(quote, src, "Item 9") is None
    assert code(verify(quote, src, "Item 8")) == "citation_quote_elsewhere"
    assert code(verify(quote, src, "Item 9A")) == "citation_quote_elsewhere"


# ---- a row of a table ----------------------------------------------------------------------------------

TABLE = "\f".join(["Summary of the year, with nothing else to say about it.", """Debt 2025 2024
Adjusted net debt 9.999 8.888
Net debt 1.500 1.000
Gross debt
4.500
4.200
Loan to value (%) 31,5 % 40,3 %
Cash and deposits (1) - (250)
Revenue
Costs
FFO
500
300
200
Staff 548 123
700
Adjusted
net margin 750
800
Interest cost 350
of the loans repaid early
900
Other income 2023
950
Staff cost 400 thousand of it paid
975
Other debt 1 4.700
7.100 7.200
"""])


@pytest.mark.parametrize("quote", [
    "Net debt 1.500", "Net debt 1.500 1.000", "NET DEBT 1.500", "Adjusted net debt 9.999",
    "Gross debt 4.500", "Gross debt 4.500 4.200", "Loan to value (%) 31,5%", "Cash and deposits (1) - (250)",
])
def test_a_row_of_a_table_is_quoted_with_its_label_and_figure_and_its_page(tmp_path, quote):
    assert verify(quote, source(tmp_path, TABLE), "p. 2") is None


@pytest.mark.parametrize("quote", [
    "Net debt 9.999",        # the figure of the row whose label only ends like this one
    "Net debt 1.000",        # its own row, but the label and the figure are not together
    "Gross debt 1.500",      # the figure of the row above
    "Gross debt 4.200",
    "FFO 500",               # a text read column by column: 500 is the figure of the revenue
    "Staff 548",             # the first group of 548 123
    "net margin 750",        # the end of a label that wraps
    "Interest cost 350",     # a sentence that goes on
    "Other income 2023",     # a year is no figure
    "Debt 2025",
    "Staff cost 400",        # the line goes on in words
    "Other debt 1",          # the number of a note
    "7.100 7.200",           # no label
    "Net debt",
    "1.500 1.000",
])
def test_what_is_not_a_whole_row_is_still_too_short(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, TABLE), "p. 2")) == "citation_quote_too_short"


def test_a_row_needs_the_page_it_is_on(tmp_path):
    src = source(tmp_path, TABLE, kind="web")
    for locator in ("", "p. 1"):
        assert code(verify("Net debt 1.500", src, locator)) == "citation_quote_too_short", locator
    assert code(verify("Net debt 1.500", src, "p. 9")) == "citation_page_missing"


CUT = "\f".join(["Summary of the year, with nothing else to say about it.", """Debt 2025 2024
Net debt (€ thousand) 548 123,5
Net result -548 123
Net loss (548 123)
Equity €548 123
Provisions (1 250 000) (950)
Growth rate 100 000%
Financial debt 4.1 4,700 4,800
Other loans 120 4,700 4,800
Bank debt 4.2 4 700 4 800
Cash and deposits (250) 300
Margin 12,5 13,1
iPhone 201,183 190,000
Deferred taxes 1 45,5
EUR 500
The company does not expect before 2027
a dividend of 500
"""])


@pytest.mark.parametrize("quote", [
    "Net debt (€ thousand) 548",    # 548 123,5: the first group of a figure with decimals
    "Net result -548",              # the same after a sign
    "Net loss (548",                # after a parenthesis
    "Equity €548",                  # after a currency
    "Provisions (1 250",            # 1 250 000
    "Growth rate 100",              # 100 000%
    "Financial debt 4.1",           # the number of a note before the figures
    "Other loans 120",
    "Bank debt 4.2",                # before figures with spaced thousands
    "Deferred taxes 1",             # a note number before figures with no thousands
    "a dividend of 500",            # the second line of a sentence: its negation is above
])
def test_a_cut_figure_a_note_number_or_the_rest_of_a_sentence_is_no_row(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, CUT), "p. 2")) == "citation_quote_too_short"


@pytest.mark.parametrize("quote", [
    "Net debt (€ thousand) 548 123,5", "Provisions (1 250 000)", "Financial debt 4.1 4,700",
    "Cash and deposits (250)",      # a figure closed by its parenthesis is whole
    "Margin 12,5",                  # no thousands follow: two columns of rates
    "iPhone 201,183",               # a name that opens with a small letter
])
def test_a_whole_figure_of_a_row_is_still_accepted(tmp_path, quote):
    assert verify(quote, source(tmp_path, CUT), "p. 2") is None


def test_a_row_cited_on_another_page_is_refused_with_the_page_that_holds_it(tmp_path):
    src = source(tmp_path, TABLE)
    refused_as, said = verify("Net debt 1.500", src, "p. 1")
    assert refused_as == "citation_quote_too_short" and "that row is on p. 2" in said


@pytest.mark.parametrize("quote", ["FFO 500", "Net debt 9.999", "Net debt"])
def test_what_is_no_row_anywhere_is_given_no_page(tmp_path, quote):
    assert "that row is on" not in verify(quote, source(tmp_path, TABLE), "p. 1")[1]


def page(tmp_path, body):
    """``body`` as the second page of a document."""
    return source(tmp_path, "\f".join(["Summary of the year, with nothing else to say about it.", body]))


@pytest.mark.parametrize("row, quote", [
    ("Gross rents\n4.1\n4.700\n4.200", "Gross rents 4.1"),        # each cell on its own line
    ("Gross rents\n4.1\n4 700\n4 200", "Gross rents 4.1"),
    ("Gross rents\n4.1\n850\n790", "Gross rents 4.1"),
    ("Gross rents\n125\n4,700\n4,200", "Gross rents 125"),
    ("Gross rents (4.1) 4,700 4,200", "Gross rents (4.1)"),
    ("Gross rents 4.1.2 4,700 4,200", "Gross rents 4.1.2"),
    ("Gross rents (Note 4.1) 4,700 4,200", "Gross rents (Note 4.1)"),
    ("Gross rents 4.1* 4,700 4,200", "Gross rents 4.1*"),
    ("Note of IFRS 16 125 4,700", "Note of IFRS 16 125"),        # no spaced thousands: the last is a note
])
def test_the_number_of_a_note_is_no_row_in_any_form_or_layout(tmp_path, row, quote):
    src = page(tmp_path, f"Total income\n100.000\n90.000\n{row}\nStaff costs\n(1.250)")
    assert code(verify(quote, src, "p. 2")) == "citation_quote_too_short"


@pytest.mark.parametrize("space", [" ", "\u00a0", "\u2009", "\u202f"])
@pytest.mark.parametrize("row, quote", [
    ("Gross rents 4_700 4_200", "Gross rents 4_700"),
    ("Total assets 12_345_678 11_222_333", "Total assets 12_345_678"),
    ("Gross rents\n4_700\n4_200", "Gross rents 4_700"),
])
def test_a_row_with_spaced_thousands_and_a_comparative_is_accepted(tmp_path, space, row, quote):
    row, quote = row.replace("_", space), quote.replace("_", space)
    assert verify(quote, page(tmp_path, f"Total income 100 000\n{row}"), "p. 2") is None


@pytest.mark.parametrize("body, quote, joined", [
    ("Left out of the figure is the year 2025\nMadrid and Barcelona 548", "Madrid and Barcelona 548",
     "Left out of the figure is the year 2025 Madrid and Barcelona 548"),
    ("Income of 100\nGross income 548\n(without the assets sold)", "Gross income 548",
     "Gross income 548 (without the assets sold)"),
    ("Sales 100\nGross income 548\n(net of VAT)", "Gross income 548", "Gross income 548 (net of VAT)"),
    ("Sales 100\nGross income 548\nnet of VAT", "Gross income 548", "Gross income 548 net of VAT"),
    ("Sales 100\nGross income 548\n(unaudited)", "Gross income 548", "Gross income 548 (unaudited)"),
])
def test_a_row_beside_a_sentence_is_quoted_only_with_its_line(tmp_path, body, quote, joined):
    refused_as, said = verify(quote, page(tmp_path, body), "p. 2")
    assert refused_as == "citation_quote_too_short" and "takes that line in too" in said
    assert verify(joined, page(tmp_path, body), "p. 2") is None


@pytest.mark.parametrize("body", [
    "Debt 2025 2024\nGross income 548 (750)",                              # a heading of years
    "31.12.2025 31.12.2024\nGross income 548 (750)",
    "Net debt 1.500\nGross income 548",                             # a row of one column
    "Occupancy 95%\nGross income 548",
    "Other items -\nGross income 548",
    "Net debt 12 9\nGross income 548 (750)",
    "Total\n100.000\nGross income\n548",                            # each cell on its own line
    "Sales 100\nGross income 548\n(-) Staff costs 300",             # a row that opens with a bracket
    "Sales 100\nGross income 548\n(-) Staff costs\n300\n200",
    "Sales 100\nGross income 548\niPhone 900",
    "Sales 100\nGross income 548\nNet income 300",
])
def test_a_row_between_rows_and_headings_is_still_accepted(tmp_path, body):
    assert verify("Gross income 548", page(tmp_path, body), "p. 2") is None


@pytest.mark.parametrize("quote", [
    "Gross income 548 (net", "income 548 (net of VAT)", "Sales 100 Gross income",
])
def test_the_line_taken_in_is_taken_whole(tmp_path, quote):
    src = page(tmp_path, "Sales 100\nGross income 548\n(net of VAT)")
    assert code(verify(quote, src, "p. 2")) == "citation_quote_too_short"


def test_a_line_that_opens_with_a_small_letter_is_no_row_under_a_line_that_looks_like_one(tmp_path):
    src = page(tmp_path, "Income of the year for a total of 1.200\nof the offices 548")
    assert code(verify("of the offices 548", src, "p. 2")) == "citation_quote_too_short"
