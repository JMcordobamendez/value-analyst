from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor.citations import GAP_CHARS, occurs
from valor.documents import normalise_for_match
from valor.pagequote import PageQuoteError, check_on_page, check_quoted, check_quotes, printed_values
from valor.sharecount import page_marks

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


# ---- a plain space between two figures or inside one -------------------------------------------------


@pytest.mark.parametrize("text, read", [
    ("Loans falling due 2026 42,462", ["2026", "42462"]),
    ("Loans falling due 2027 16.488 470 16.958", ["2027", "16488", "470", "16958"]),
    ("Loans falling due 2028 725,000 1,500", ["725000", "1500"]),
    ("Bond of nov-26 800 1.875% MS", ["800", "1.875"]),  # «26» is the tail of a word, not a group
    ("Bond with a coupon 800 1.875%", ["800", "1.875"]),
    ("Row of 1234 567", ["1234", "567"]),     # four digits head no group
    ("Row of 12 5678", ["12", "5678"]),       # a group has three digits
    ("Row of 12 56", ["12", "56"]),
    ("Row of 1.5 548", ["1.5", "548"]),       # the head has no separator of its own
    ("Row of 2026 548 123", ["2026"]),        # only the chain is left unread
])
def test_a_plain_space_between_two_figures_separates_them(text, read):
    values = printed_values(text)
    assert {Decimal(n) for n in read} <= values


@pytest.mark.parametrize("text", [
    "Own cash 1 548", "Own cash 548 123", "Own cash 123 456", "Own cash 1 234 567,89", "Own cash 5 182,156",
    "Own cash 1 000.5", "Own cash -26 800", "Own cash 1 548m"])
def test_a_plain_space_that_may_mark_thousands_leaves_both_unread(text):
    assert printed_values(text) == set()


def test_a_typed_no_break_space_is_only_a_group_of_the_page(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", [Page(title="Leases", rows=(("Lease liabilities at the end", "75",
                                                                    "116"),))])
    quote = "Lease liabilities at the end 75 116"
    check_on_page(pdf, 1, [quote], "a figure")
    joined = ["Lease liabilities at the end 75\u00a0116"]
    assert code_of(check_on_page, pdf, 1, joined, "a figure") == "page_figure_not_quoted"


# ---- where a typed group space and a plain one meet, the page decides ---------------------------------


def held(tmp_path, *cells):
    """A one-row page with a label and its columns, and the label."""
    label = "Own cash of the year"
    return make_pdf(tmp_path / "g.pdf", [Page(title="Cash", rows=((label, *cells),))]), label


@pytest.mark.parametrize("left, right", [("123\u00a0456", "118\u00a0900"), ("1\u00a0548", "980")])
def test_two_columns_grouped_with_spaces_are_both_read(tmp_path, left, right):
    pdf, label = held(tmp_path, left, right)
    quote = f"{label} {left} {right}"
    check_on_page(pdf, 1, [quote], "a figure")
    for figure in (left, right):
        check_quoted(figure.replace("\u00a0", ""), [quote])


@pytest.mark.parametrize("typed", ["1 548\u00a0123", "1\u00a0548 123"])
def test_a_plain_space_inside_a_figure_the_page_groups_is_a_cut(tmp_path, typed):
    pdf, label = held(tmp_path, "1\u00a0548\u00a0123", None)
    assert code_of(check_on_page, pdf, 1, [f"{label} {typed}"], "a figure") == "page_figure_not_quoted"


@pytest.mark.parametrize("typed", ["548\u00a0\u200b123", "548\u00a0\u00ad123", "548\u200b\u00a0123",
                                   "548\u00ad\u00a0123", "548\u00a0123"])
def test_an_invisible_mark_does_not_let_a_typed_group_space_fuse_two_columns(tmp_path, typed):
    pdf, label = held(tmp_path, "548", "123")
    with pytest.raises(PageQuoteError) as caught:
        check_on_page(pdf, 1, [f"{label} {typed}"], "a figure")
    assert caught.value.code == "page_figure_not_quoted"
    # what is too much is the no-break space, and the refusal says so
    assert "U+00A0" in str(caught.value) and "plain space" in str(caught.value)


# ---- the number of a note before a figure, on a page that proves the mark (E2) -------------------


@pytest.mark.parametrize(("text", "marks", "read"), [
    ("Note 7 493,846", {","}, {493_846}),
    ("at 31 562.702", {"."}, {562_702}),
    ("Note 7 493,846", set(), set()),
    ("Note 7 493,846", {"."}, set()),
    ("Own cash 1 548", {","}, set()),            # no mark in the figure: it may be 1548
    ("Own cash 1 234 562,702", {","}, set()),    # the middle group is not the number of a note
    ("Own cash 7 493,846.5", {","}, {493_846.5}),
])
def test_a_proven_mark_leaves_the_figure_after_a_note_number(text, marks, read):
    values = printed_values(text, marks)
    assert {int(v) if v == int(v) else float(v) for v in values} >= read
    assert bool(values) == bool(read)


def test_the_page_that_groups_with_commas_proves_a_figure_after_a_note_number(tmp_path):
    note = "Amounts as presented in the accounts of the group, 141,331,634 in all"
    pdf = make_pdf(tmp_path / "n.pdf", [Page(title="Cash", note=note,
                                             rows=(("Own cash in note 7", "493,846", None),))])
    quote = "Own cash in note 7 493,846"
    check_on_page(pdf, 1, [quote], "a figure")
    check_quoted("493846", [quote], marks=page_marks(pdf, 1))
    assert code_of(check_quoted, "493846", [quote]) == "page_figure_not_quoted"


# ---- the space before a percent sign (E3) -------------------------------------------------------------


@pytest.mark.parametrize(("printed", "typed"), [("1.875 %", "1.875%"), ("1.875%", "1.875 %")])
def test_a_percent_sign_matches_with_or_without_a_space_before_it(tmp_path, printed, typed):
    pdf = make_pdf(tmp_path / "p.pdf", [Page(title="Debt", rows=((f"Bond with a coupon of {printed} until",
                                                                  "800", None),))])
    check_on_page(pdf, 1, [f"Bond with a coupon of {typed} until 800"], "a figure")
    check_on_page(pdf, 1, [f"Bond with a coupon of {typed}"], "a figure")
    assert occurs([normalise_for_match(f"a coupon of {typed}")],
                  normalise_for_match(f"a coupon of {printed} until"))


@pytest.mark.parametrize(("quote", "page"), [
    ("a coupon of 875%", "a coupon of 1.875 % until"),     # still no piece of a number
    ("a coupon of 8%", "a coupon of 8.5 % until"),
    ("the sign % of", "the sign% of"),                     # only between a digit and the sign
    ("a coupon of 1.875%", "a coupon of 1.875 per cent"),
])
def test_the_percent_tolerance_cuts_nothing(quote, page):
    assert not occurs([normalise_for_match(quote)], normalise_for_match(page))


def test_a_long_quotation_of_percentages_still_fits_the_window_of_its_piece():
    page = "first part here " + "x" * (GAP_CHARS - 3) + " " + " ".join(["9 %"] * 40) + " at last"
    pieces = ["first part here", " ".join(["9%"] * 40)]
    assert occurs(pieces, page)


def test_a_quotation_that_is_not_on_the_page_names_the_command_that_shows_the_page(tmp_path):
    pdf = make_pdf(tmp_path / "a.pdf", [PAGE])
    with pytest.raises(PageQuoteError) as caught:
        check_on_page(pdf, 1, ["Own cash of the year 549"], "a figure")
    assert f'valor pdf-text "{pdf}" --page 1' in str(caught.value)
