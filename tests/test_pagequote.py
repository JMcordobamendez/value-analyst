import pytest
from pdf_support import Page, make_pdf

from valor.pagequote import PageQuoteError, check_on_page, check_quoted, check_quotes

PAGE = Page(title="Cash", rows=(("Own cash of the year", "548", None),))


def code_of(call, *args):
    with pytest.raises(PageQuoteError) as caught:
        call(*args)
    return caught.value.code


@pytest.mark.parametrize("quotes", [[], ["a b c"] * 4, ["Own cash ... 548"], ["Own cash 548"]])
def test_a_quotation_that_is_not_whole_words_is_a_usage_error(quotes):
    assert code_of(check_quotes, quotes, "a figure") == "usage"


def test_the_limit_of_quotations_is_the_callers():
    check_quotes(["one two three"] * 4, "a figure", 4)
    assert code_of(check_quotes, ["one two three"] * 5, "a figure", 4) == "usage"


def test_the_page_and_the_figure_give_their_own_codes(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", [PAGE])
    quote = "Own cash of the year 548"
    check_on_page(pdf, 1, [quote], "a figure")
    check_quoted("548", [quote])
    assert code_of(check_on_page, pdf, 9, [quote], "a figure") == "page_unreadable"
    other = ["Own cash of the year 549"]
    assert code_of(check_on_page, pdf, 1, other, "a figure") == "page_quote_not_on_page"
    assert code_of(check_quoted, "54", [quote]) == "page_figure_not_quoted"
