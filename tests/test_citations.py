"""A quotation against the stored text it cites: page, section, snapshot, and what makes it fail."""

import hashlib

import pytest

from valor.citations import Source, split_cita, verify

FILING = """Item 1. Business
Apple designs, manufactures and markets smartphones.
Item 1A. Risk Factors
The Company's business, reputation, results of operations, financial condition and stock price can be
affected by a number of factors, whether currently known or unknown.
The Company depends on component and product manufacturing provided by outsourcing partners.
Item 1B. Unresolved Staff Comments
None at this time.
"""
FILING_WITH_CONTENTS = ("Item 1. Business\nItem 1A. Risk Factors\nItem 1B. Unresolved Staff Comments\n\f"
                        + FILING)
PAPER = "Primera pagina: la caja neta crecio.\fSegunda pagina: la deuda bajo.\fTercera: sin cambios."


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
    assert code(verify("whether currently known", src, "Item 1A")) is None
    for altered in ("whether currently unknown or known", "whether not currently known or unknown",
                    "whether currently known and unknown"):
        assert code(verify(altered, src, "Item 1A")) == "citation_quote_not_found", altered


def test_a_quotation_from_another_section_is_there_but_not_where_it_says(tmp_path):
    src = source(tmp_path, FILING)
    result = verify("markets smartphones", src, "Item 1A")
    assert code(result) == "citation_quote_elsewhere" and "Item 1A" in result[1]
    assert code(verify("markets smartphones", src, "Item 1")) is None


def test_an_item_ends_where_the_next_item_begins(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("none at this time", src, "Item 1B") is None
    assert code(verify("none at this time", src, "Item 1A")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 1B")) == "citation_quote_elsewhere"


def test_a_heading_that_is_no_item_covers_a_bounded_stretch(tmp_path):
    far = "Resumen ejecutivo\n" + "relleno de texto. " * 3000 + "\nfrase lejana del final del documento\n"
    src = source(tmp_path, "Resumen ejecutivo\nfrase cercana al principio\n" + far)
    assert verify("frase cercana al principio", src, "Resumen ejecutivo") is None
    assert code(verify("frase lejana del final", source(tmp_path, far), "Resumen ejecutivo")) \
        == "citation_quote_elsewhere"


def test_the_section_of_the_contents_does_not_hide_the_real_one(tmp_path):
    src = source(tmp_path, FILING_WITH_CONTENTS)
    assert verify("whether currently known or unknown", src, "Item 1A") is None
    assert code(verify("markets smartphones", src, "Item 1A")) == "citation_quote_elsewhere"


def test_a_section_may_be_named_by_its_heading(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("whether currently known or unknown", src, "Risk Factors") is None
    assert code(verify("whether currently known", src, "Business")) == "citation_quote_elsewhere"
    assert code(verify("whether currently known", src, "Item 9")) == "citation_section_missing"
    assert code(verify("whether currently known", src, "Legal Proceedings")) == "citation_section_missing"


def test_an_ellipsis_lets_the_pieces_be_apart_but_in_order(tmp_path):
    src = source(tmp_path, FILING)
    assert verify("The Company's business ... whether currently known", src, "Item 1A") is None
    assert verify("The Company's business [...] known or unknown", src, "Item 1A") is None
    assert verify("The Company's business … known or unknown", src, "Item 1A") is None
    assert code(verify("whether currently known ... The Company's business", src, "Item 1A")) \
        == "citation_quote_not_found"


WEB = ("Our net sales increased 8.5% in 2023. The non-GAAP measures exclude one-off items.\n"
       "Employees were 4500 at year end, up from 1,234,567 shares.")


def test_a_quotation_is_found_as_whole_words_not_as_a_piece_of_a_number_or_a_word(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% in 2023", src, "") is None
    assert code(verify("our net sales increased 8", src, "")) == "citation_quote_not_found"
    assert code(verify("net sales increased 8.5% in 20", src, "")) == "citation_quote_not_found"
    assert code(verify("GAAP measures exclude one-off items", src, "")) == "citation_quote_not_found"
    assert code(verify("5% in 2023. The non-GAAP measures", src, "")) == "citation_quote_not_found"
    assert code(verify("ales increased 8.5% in 2023", src, "")) == "citation_quote_not_found"
    assert code(verify("measures exclude one-off ite", src, "")) == "citation_quote_not_found"
    assert code(verify("were 4500 at year end, up from 1,234", src, "")) == "citation_quote_not_found"
    assert verify("the non-GAAP measures exclude one-off items", src, "") is None


def test_the_pieces_around_an_ellipsis_are_sentences_not_words(tmp_path):
    src = source(tmp_path, WEB, "web-0123456789ab", "web")
    assert verify("our net sales increased 8.5% ... employees were 4500 at year end", src, "") is None
    for quote in ("our net sales … 4500", "our net sales increased 8.5% … 1,234,567 shares … in"):
        assert code(verify(quote, src, "")) == "citation_malformed", quote


def test_a_page_is_checked_against_that_page_only(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert verify("la caja neta crecio", src, "p. 1") is None
    assert verify("la deuda bajo", src, "p. 2") is None
    assert code(verify("la deuda bajo", src, "p. 1")) == "citation_quote_elsewhere"
    assert verify("la caja neta crecio. Segunda pagina", src, "pp. 1-2") is None
    assert verify("sin cambios", src, "pág. 3") is None


def test_a_page_that_does_not_exist_or_a_text_without_pages(tmp_path):
    src = source(tmp_path, PAPER, "doc-0123456789ab", "pdf")
    assert code(verify("la caja", src, "p. 4")) == "citation_page_missing"
    assert code(verify("la caja", src, "p. 0")) == "citation_page_missing"
    assert code(verify("la caja", src, "pp. 3-2")) == "citation_page_missing"
    flat = source(tmp_path, FILING)
    assert code(verify("whether currently known", flat, "p. 3")) == "citation_locator_unsupported"


def test_the_stored_text_must_be_the_one_the_run_recorded(tmp_path):
    src = source(tmp_path, FILING, sha="0" * 64)
    assert code(verify("whether currently known", src, "Item 1A")) == "citation_text_changed"
    gone = Source("0000320193-23-000106", "sec_filing", str(tmp_path / "none.txt"), "0" * 64)
    assert code(verify("whether currently known", gone, "Item 1A")) == "citation_text_missing"
    nothing = Source("x", "sec_filing", None, None)
    assert code(verify("whether currently known", nothing, "Item 1A")) == "citation_text_missing"


def test_a_filing_is_cited_with_a_place_and_a_web_source_with_its_id_or_nothing(tmp_path):
    filing = source(tmp_path, FILING)
    assert code(verify("whether currently known", filing, "")) == "citation_malformed"
    web = source(tmp_path, FILING, "web-0123456789ab", "web")
    assert verify("whether currently known", web, "") is None
    assert verify("whether currently known", web, "web-0123456789ab") is None
    assert verify("markets smartphones", web, "Item 1") is None
    assert code(verify("markets smartphones", web, "Item 1A")) == "citation_quote_elsewhere"


@pytest.mark.parametrize("quote", ["", "...", "[...]", " … "])
def test_a_quotation_with_no_words_is_malformed(tmp_path, quote):
    assert code(verify(quote, source(tmp_path, FILING), "Item 1A")) == "citation_malformed"
