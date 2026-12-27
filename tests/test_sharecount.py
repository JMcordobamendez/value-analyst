"""The official share count: read by the skill in an annual report, checked by the engine."""

import dataclasses
from dataclasses import asdict
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import SPACE, NumberFormat, Page, make_pdf

from valor import sharecount
from valor.model import NO_FILING_FOR_YEAR, Fact, Source, Status
from valor.pdf.text import TextError
from valor.realestate import Kind
from valor.sharecount import (
    ShareCountError,
    active_share_count,
    add_share_count,
    cross_check,
    get_share_count,
    latest_year,
    quoted_figures,
    remove_share_count,
    with_share_count,
)
from valor.store import Company, Store

LEI = "lei:213800TESTPLUXEE0001"
TODAY = date(2026, 11, 19)
OWNERSHIP = Page(
    title="Evolution of stock ownership",
    years=(2026, 2025),
    note="Number of shares at the end of each fiscal year, as recorded by the registrar of the company.",
    rows=(("Ordinary Shares issued", "141,331,634", "147,174,692"),
          ("Treasury shares held", "3,691,345", "1,566,385"),
          ("Special voting shares", "63,040,363", "63,040,363"),
          ("Total shares of every class", "204,371,997", "210,215,055")))
GOOD = dict(page=1, ordinary=141_331_634, treasury=3_691_345, as_of="2026-08-31",
            quotes=["Ordinary Shares issued 141,331,634",
                    "Treasury shares held 3,691,345"],
            reason="the registrar's count at the close of fiscal 2026, ordinary shares only")


def _facts(year=2026, end="2026-08-31", **values):
    lines = {"net_profit_attrib": Decimal("170000000"), "eps_basic": Decimal("1.21"),
             "total_assets": Decimal("9000000000")} | values
    return [Fact(LEI, line, year, end, Source.ESEF_XBRL, Status.OFFICIAL, value=v)
            for line, v in lines.items() if v is not None]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Pluxee N.V.", ticker="PLX"))
    yield s
    s.close()


@pytest.fixture
def pdf(tmp_path):
    return make_pdf(tmp_path / "annual.pdf", [OWNERSHIP])


def _add(store, pdf, facts=None, **changes):
    return add_share_count(store, company_id=LEI, pdf=pdf, facts=facts or _facts(), today=TODAY,
                           **(GOOD | changes))


def test_a_count_read_in_the_report_and_cross_checked_is_recorded(store, pdf):
    count = _add(store, pdf)
    assert count.outstanding == 137_640_289 and count.active
    assert count.reference["basis"] == "net_profit_attrib/eps_basic"
    assert count.reference["ratio"] == "0.980"
    assert active_share_count(store, LEI) == count


def test_a_count_that_includes_another_class_of_shares_is_refused_by_the_cross_check(store, pdf):
    # quoted, on the page, but not economic capital: (204,371,997 - 3,691,345) / (170e6 / 1.21) = 1.428
    with pytest.raises(ShareCountError, match="1.428") as caught:
        _add(store, pdf, ordinary=204_371_997,
             quotes=["Total shares of every class 204,371,997",
                     "Treasury shares held 3,691,345"])
    assert caught.value.code == "share_count_cross_check"
    assert active_share_count(store, LEI) is None


def test_the_cross_check_prefers_the_weighted_shares_and_refuses_a_split_sized_gap():
    facts = _facts(shares_basic=Decimal("141090798"))
    assert cross_check(facts, 2026, 137_640_289)["basis"] == "shares_basic"
    with pytest.raises(ShareCountError) as caught:
        cross_check(facts, 2026, 137_640_289 * 3 // 2)
    assert caught.value.code == "share_count_cross_check"


@pytest.mark.parametrize("values, basis", [
    ({"shares_basic": Decimal("141090798")}, "shares_basic"),
    ({}, "net_profit_attrib/eps_basic"),
    ({"eps_basic": None}, "printed:diluted_shares"),
    ({"eps_basic": Decimal("0.02")}, "printed:diluted_shares"),  # too few digits to give the average
])
def test_the_recorded_diluted_shares_are_the_third_base_after_the_tagged_ones(values, basis):
    assert cross_check(_facts(**values), 2026, 137_640_289, Decimal("140000000"))["basis"] == basis


def test_the_recorded_diluted_shares_have_the_same_tolerance():
    with pytest.raises(ShareCountError) as caught:
        cross_check(_facts(eps_basic=None), 2026, 137_640_289, Decimal("110000000"))
    assert caught.value.code == "share_count_cross_check"
    assert "printed:diluted_shares" in str(caught.value)


def test_without_weighted_shares_nor_eps_there_is_no_count(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, facts=_facts(eps_basic=None))
    assert caught.value.code == "share_count_not_cross_checked"


def test_a_quotation_not_on_the_page_is_refused(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, quotes=["Ordinary Shares issued 141,331,634 as at 31 August",
                                 "Treasury shares held 3,691,345"])
    assert caught.value.code == "share_count_quote_not_on_page"


def test_a_number_the_quotations_do_not_print_is_refused(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=3_691_346)
    assert caught.value.code == "share_count_number_not_quoted"


def test_treasury_shares_the_report_does_not_print_are_not_taken_as_zero(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=0, quotes=["Ordinary Shares issued 141,331,634"])
    assert caught.value.code == "share_count_number_not_quoted"


def test_a_scanned_page_cannot_back_a_count(store, tmp_path):
    scan = make_pdf(tmp_path / "scan.pdf", [dataclasses.replace(OWNERSHIP, text_layer=False)])
    with pytest.raises(ShareCountError) as caught:
        _add(store, scan)
    assert caught.value.code == "share_count_no_text_layer"


@pytest.mark.parametrize(("as_of", "code"), [("2026-12-01", "share_count_future"),
                                             ("2026-02-28", "share_count_older_than_annual")])
def test_a_count_dated_in_the_future_or_before_the_last_close_is_refused(store, pdf, as_of, code):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, as_of=as_of)
    assert caught.value.code == code


def test_one_count_in_force_a_company_and_a_removed_one_frees_the_place(store, pdf):
    first = _add(store, pdf)
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf)
    assert caught.value.code == "share_count_exists"
    remove_share_count(store, first.id)
    assert active_share_count(store, LEI) is None and _add(store, pdf).active


def test_an_active_count_is_put_on_the_company_and_an_older_one_is_marked(store, pdf):
    count = _add(store, pdf)
    company = with_share_count(Company(company_id=LEI, name="Pluxee N.V."), count, "2026-08-31")
    assert company.detail["official_count"]["status"] == "ok"
    assert company.detail["official_count"]["shares"] == "137640289"
    later = with_share_count(Company(company_id=LEI, name="Pluxee N.V."), count, "2027-08-31")
    assert later.detail["official_count"]["status"] == "older_than_annual"


# ---- fix round 1 -------------------------------------------------------------------------------------

APOSTROPHE = NumberFormat(".", "'")


NUMERIC = dataclasses.replace(OWNERSHIP, rows=(
    ("Ordinary Shares issued", 141_331_634, 147_174_692), ("Treasury shares held", 3_691_345, 1_566_385),
    ("Special voting shares", 63_040_363, 63_040_363),
    ("Total shares of every class", 204_371_997, 210_215_055)))


def _forms(fmt, tmp_path):
    return make_pdf(tmp_path / "forms.pdf", [NUMERIC], fmt)


def _quotes(sep):
    return [f"Ordinary Shares issued 141{sep}331{sep}634", f"Treasury shares held 3{sep}691{sep}345"]


@pytest.mark.parametrize(("fmt", "sep"), [(SPACE, " "), (APOSTROPHE, "'")])
def test_a_count_on_a_page_that_groups_with_spaces_or_apostrophes_is_recorded(store, tmp_path, fmt, sep):
    assert _add(store, _forms(fmt, tmp_path), quotes=_quotes(sep)).outstanding == 137_640_289


@pytest.mark.parametrize(("fmt", "sep"), [(SPACE, " "), (APOSTROPHE, "'"), (None, ",")])
@pytest.mark.parametrize("treasury", [3, 345, 691_345, 1_566])
def test_a_piece_of_a_printed_number_is_not_a_count(store, tmp_path, fmt, sep, treasury):
    pdf = _forms(fmt, tmp_path) if fmt else make_pdf(tmp_path / "en.pdf", [OWNERSHIP])  # EN: commas
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=treasury, quotes=_quotes(sep))
    assert caught.value.code == "share_count_number_not_quoted"
    assert active_share_count(store, LEI) is None


def test_the_ordinary_shares_must_be_a_whole_printed_figure_too(store, tmp_path):
    with pytest.raises(ShareCountError) as caught:
        _add(store, _forms(SPACE, tmp_path), ordinary=141_331_635, quotes=_quotes(" "))
    assert caught.value.code == "share_count_number_not_quoted"


@pytest.mark.parametrize("treasury", [3, 691_345, 3_691_345])
def test_two_rows_that_join_into_a_number_the_page_does_not_print_are_refused(store, tmp_path, treasury):
    rows = (NUMERIC.rows[0], ("Treasury shares bought back in note", "3", None),
            ("691 345 shares were cancelled", None, None))
    page = dataclasses.replace(NUMERIC, rows=rows)
    pdf = make_pdf(tmp_path / "joined.pdf", [page], SPACE)
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=treasury, quotes=["Ordinary Shares issued 141 331 634",
                                                    "bought back in note 3 691 345 shares were cancelled"])
    assert caught.value.code == "share_count_number_not_quoted"


@pytest.mark.parametrize("as_of", ["20260101", "2026-W01-1", "2026-W30", "2026-8-31", "2026-08-31T00",
                                   " 2026-08-31"])
def test_a_date_that_is_not_exactly_year_month_day_is_a_usage_error(store, pdf, as_of):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, as_of=as_of)
    assert caught.value.code == "usage"


def test_a_count_dated_today_or_at_the_close_is_accepted(store, pdf):
    assert _add(store, pdf, as_of="2026-11-19").as_of == "2026-11-19"
    remove_share_count(store, active_share_count(store, LEI).id)
    assert _add(store, pdf, as_of="2026-08-31").as_of == "2026-08-31"


@pytest.mark.parametrize("changes", [
    dict(quotes=["Ordinary Shares issued … 141,331,634", "Treasury shares held 3,691,345"]),
    dict(quotes=["Ordinary Shares issued 141,331,634 [...] 147,174,692", "Treasury shares held 3,691,345"]),
    dict(quotes=["141,331,634 147,174,692", "Treasury shares held 3,691,345"]),
    dict(quotes=["Ordinary Shares 141,331,634", "Treasury shares held 3,691,345"]),
    dict(quotes=[]),
    dict(quotes=["Ordinary Shares issued 141,331,634", "Treasury shares held 3,691,345",
                 "Special voting shares 63,040,363", "Total shares of every class 204,371,997"]),
    dict(ordinary=0), dict(ordinary=-1), dict(treasury=-1), dict(treasury=141_331_634),
    dict(treasury=141_331_635), dict(reason="  "), dict(reason=""), dict(page=0), dict(page=-1),
])
def test_a_malformed_request_is_a_usage_error(store, pdf, changes):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, **changes)
    assert caught.value.code == "usage"


def test_one_to_three_quotations_are_taken(store, pdf):
    assert _add(store, pdf, quotes=GOOD["quotes"][:1] + GOOD["quotes"][1:]
                + ["Special voting shares 63,040,363"]).active


def test_a_page_outside_the_pdf_is_the_text_error_of_the_pdf_plan(store, pdf):
    with pytest.raises(TextError) as caught:
        _add(store, pdf, page=2)
    assert caught.value.code == "page_out_of_range"


def test_a_company_the_store_does_not_know_is_its_own_error(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        add_share_count(store, company_id="lei:UNKNOWN", pdf=pdf, facts=_facts(), today=TODAY, **GOOD)
    assert caught.value.code == "share_count_unknown_company"


def test_a_count_removed_cannot_be_removed_again(store, pdf):
    count = _add(store, pdf)
    remove_share_count(store, count.id)
    with pytest.raises(ShareCountError) as caught:
        remove_share_count(store, count.id)
    assert caught.value.code == "share_count_not_found"


def test_without_a_stored_year_there_is_no_count(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        add_share_count(store, company_id=LEI, pdf=pdf, facts=[], today=TODAY, **GOOD)
    assert caught.value.code == "share_count_not_cross_checked"


def test_the_latest_year_is_the_latest_one_with_a_figure():
    facts = [*_facts(2025, "2025-08-31"), *_facts(2027, "2027-08-31"), *_facts(2026, "2026-08-31"),
             Fact(LEI, "revenue", 2028, "2028-08-31", Source.ESEF_XBRL, Status.MISSING,
                  reason=NO_FILING_FOR_YEAR)]
    assert latest_year(facts) == (2027, "2027-08-31")
    assert latest_year([]) is None


@pytest.mark.parametrize(("outstanding", "refused"), [(11_500, False), (8_500, False), (11_501, True),
                                                      (8_499, True)])
def test_the_tolerance_is_fifteen_per_cent_and_its_edge_is_inside(outstanding, refused):
    facts = _facts(shares_basic=Decimal(10_000))
    if refused:
        with pytest.raises(ShareCountError) as caught:
            cross_check(facts, 2026, outstanding)
        assert caught.value.code == "share_count_cross_check"
    else:
        assert cross_check(facts, 2026, outstanding)["tolerance"] == "0.15"


@pytest.mark.parametrize(("outstanding", "shown"), [(11_501, "1.151"), (8_499, "0.849"), (11_504, "1.151")])
def test_a_refusal_never_shows_a_ratio_that_is_inside_the_tolerance(outstanding, shown):
    with pytest.raises(ShareCountError) as caught:
        cross_check(_facts(shares_basic=Decimal(10_000)), 2026, outstanding)
    assert f"ratio {shown}, tolerance 0.15" in str(caught.value)


def test_the_refusal_states_the_figures_and_suggests_no_cause(store, pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, ordinary=204_371_997, quotes=["Total shares of every class 204,371,997",
                                                       "Treasury shares held 3,691,345"])
    message = str(caught.value)
    assert "?" not in message
    assert all(word not in message.lower() for word in ("ordinary", "class", "special", "treasury"))
    for figure in ("200680652", "140495868", "1.428", "0.15", "net_profit_attrib"):
        assert figure in message


def test_the_weighted_shares_of_the_last_year_only_are_the_reference():
    older = [Fact(LEI, "shares_basic", 2025, "2025-08-31", Source.ESEF_XBRL, Status.OFFICIAL,
                  value=Decimal(1))]
    entry = cross_check([*older, *_facts()], 2026, 137_640_289)
    assert entry["basis"] == "net_profit_attrib/eps_basic" and entry["fiscal_year"] == 2026
    mixed = [f for f in _facts() if f.line_item != "eps_basic"] + _facts(2025, "2025-08-31")
    with pytest.raises(ShareCountError) as caught:  # the profit of 2026 and the EPS of 2025 are not mixed
        cross_check(mixed, 2026, 137_640_289)
    assert caught.value.code == "share_count_not_cross_checked"


@pytest.mark.parametrize("values", [dict(eps_basic=Decimal("0.00")), dict(eps_basic=Decimal("-1.21")),
                                    dict(net_profit_attrib=Decimal(0)), dict(net_profit_attrib=None)])
def test_an_eps_that_gives_no_positive_average_cannot_check_a_count(values):
    with pytest.raises(ShareCountError) as caught:
        cross_check(_facts(**values), 2026, 137_640_289)
    assert caught.value.code == "share_count_not_cross_checked"


def test_a_loss_year_checks_the_count_by_the_ratio_of_two_negatives():
    facts = _facts(net_profit_attrib=Decimal("-170000000"), eps_basic=Decimal("-1.21"))
    assert cross_check(facts, 2026, 137_640_289)["ratio"] == "0.980"


def test_an_eps_printed_with_too_few_digits_cannot_check_a_count():
    # 3.5m of profit, printed as an EPS of 0.02 (the true 0.0249): the implied average is 25 % off, and the
    # count of every class (1.147) would pass while the right one (0.787) would not: neither is judged
    facts = _facts(net_profit_attrib=Decimal("3500000"), eps_basic=Decimal("0.02"))
    for outstanding in (200_680_652, 137_640_289):
        with pytest.raises(ShareCountError) as caught:
            cross_check(facts, 2026, outstanding)
        assert caught.value.code == "share_count_not_cross_checked"


@pytest.mark.parametrize(("eps", "checked"), [("0.50", True), ("0.49", False), ("1.21", True),
                                              ("0.5", False), ("12.0", True)])
def test_an_eps_is_precise_enough_when_half_its_last_digit_is_one_per_cent_of_it_at_most(eps, checked):
    facts = _facts(net_profit_attrib=Decimal("50000000"), eps_basic=Decimal(eps))
    reference = 50_000_000 / Decimal(eps)
    if checked:
        assert cross_check(facts, 2026, int(reference))["basis"] == "net_profit_attrib/eps_basic"
    else:
        with pytest.raises(ShareCountError) as caught:
            cross_check(facts, 2026, int(reference))
        assert caught.value.code == "share_count_not_cross_checked"


def test_with_a_missing_latest_close_an_official_count_is_ok(store, pdf):
    count = _add(store, pdf)
    company = Company(company_id=LEI, name="P")
    assert with_share_count(company, count, None).detail["official_count"]["status"] == "ok"
    assert with_share_count(company, None, "2026-08-31").detail is None


# ---- fix round 2: the figure is the one the quotation matched ------------------------------------------

SPACED = _quotes(" ")


def _refused(store, pdf, **changes):
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, **changes)
    assert caught.value.code == "share_count_number_not_quoted"
    assert active_share_count(store, LEI) is None


@pytest.mark.parametrize(("footer", "treasury"), [("345", 345), ("3", 3), ("- 691 -", 691), ("1", 1)])
def test_a_piece_of_the_number_that_the_page_prints_elsewhere_is_not_a_count(store, tmp_path, footer,
                                                                           treasury):
    pdf = make_pdf(tmp_path / "footer.pdf", [dataclasses.replace(NUMERIC, footer=footer)], SPACE)
    _refused(store, pdf, treasury=treasury, quotes=SPACED)


def test_a_piece_of_the_number_that_a_note_of_the_page_prints_is_not_a_count(store, tmp_path):
    rows = (*NUMERIC.rows, ("Shares held under note (3) of the plan", None, None))
    pdf = make_pdf(tmp_path / "note.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    _refused(store, pdf, treasury=3, quotes=SPACED)


@pytest.mark.parametrize("treasury", [3_691, 345, 3_691_345])
def test_a_number_broken_across_two_lines_is_not_a_count(store, tmp_path, treasury):
    rows = (NUMERIC.rows[0], ("The company held 3 691", None, None),
            ("345 treasury shares at the close", None, None))
    pdf = make_pdf(tmp_path / "broken.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    quotes = [SPACED[0], "The company held 3 691 345 treasury shares at"]
    _refused(store, pdf, treasury=treasury, quotes=quotes)


@pytest.mark.parametrize("treasury", [3, 691, 345])
def test_a_piece_of_a_number_in_parentheses_on_a_page_grouped_with_spaces_is_not_a_count(store, tmp_path,
                                                                                         treasury):
    rows = (NUMERIC.rows[0], ("Treasury shares held", -3_691_345, -1_566_385), *NUMERIC.rows[2:])
    pdf = make_pdf(tmp_path / "negative.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    quotes = [SPACED[0], "Treasury shares held (3 691 345)"]
    _refused(store, pdf, treasury=treasury, quotes=quotes)


@pytest.mark.parametrize("treasury", [2, 1])
def test_a_decimal_of_the_page_is_not_cut_into_a_whole_figure(store, tmp_path, treasury):
    rows = (NUMERIC.rows[0], ("Treasury shares held", 2_691_345, 1_566_385),
            ("Treasury shares as a per cent of the capital", "2.6", "1.1"))
    pdf = make_pdf(tmp_path / "percent.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    _refused(store, pdf, treasury=treasury, quotes=[
        SPACED[0], "Treasury shares held 2 691 345",
        "Treasury shares as a per cent of the capital 2.6"])


def _free_pdf(path, lines, font=None):
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfgen import canvas

    c = canvas.Canvas(str(path), pagesize=A4)
    c.setFont(font or "Helvetica", 10)
    for x, y, text in lines:
        c.drawString(x, y, text)
    c.showPage()
    c.save()
    return path


@pytest.mark.parametrize("space", ["\u00a0", "\u2009", "\u202f"])
def test_the_right_count_is_recorded_on_a_page_grouped_with_a_no_break_thin_or_narrow_space(store, tmp_path,
                                                                                              space):
    from pdf_support import unicode_font

    def grouped(n):
        return f"{n:,}".replace(",", space)

    lines = [(50, 780, "Number of shares at the end of each fiscal year, as recorded by the registrar of the"
                       " company."),
             (50, 740, f"Ordinary Shares issued {grouped(141_331_634)}"), (400, 740, grouped(147_174_692)),
             (50, 724, f"Treasury shares held {grouped(3_691_345)}"), (400, 724, grouped(1_566_385))]
    pdf = _free_pdf(tmp_path / "exotic.pdf", lines, unicode_font())
    quotes = [f"Ordinary Shares issued {grouped(141_331_634)}", f"Treasury shares held {grouped(3_691_345)}"]
    assert _add(store, pdf, quotes=quotes).outstanding == 137_640_289
    remove_share_count(store, active_share_count(store, LEI).id)
    _refused(store, pdf, treasury=691_345, quotes=quotes)


ES_FORMAT = NumberFormat(",", ".", "minus")
EN_FORMAT = NumberFormat(".", ",", "parentheses")
RIGHT_PAGES = [  # (format, sign of the treasury row, the ordinary figure as quoted, the treasury figure)
    (SPACE, 1, "141 331 634", "3 691 345"),
    (APOSTROPHE, 1, "141'331'634", "3'691'345"),
    (NumberFormat(".", "\u2019"), 1, "141\u2019331\u2019634", "3\u2019691\u2019345"),
    (ES_FORMAT, 1, "141.331.634", "3.691.345"),
    (EN_FORMAT, 1, "141,331,634", "3,691,345"),
    (EN_FORMAT, -1, "141,331,634", "(3,691,345)"),
    (ES_FORMAT, -1, "141.331.634", "-3.691.345"),
]


@pytest.mark.parametrize(("fmt", "sign", "ordinary_row", "treasury_row"), RIGHT_PAGES)
def test_the_right_count_is_recorded_on_every_page_the_engine_reads(store, tmp_path, fmt, sign, ordinary_row,
                                                                    treasury_row):
    rows = (NUMERIC.rows[0], ("Treasury shares held", sign * 3_691_345, sign * 1_566_385), *NUMERIC.rows[2:])
    pdf = make_pdf(tmp_path / "page.pdf", [dataclasses.replace(NUMERIC, rows=rows)], fmt)
    quotes = [f"Ordinary Shares issued {ordinary_row}", f"Treasury shares held {treasury_row}"]
    assert _add(store, pdf, quotes=quotes).outstanding == 137_640_289


# ---- fix round 3: the figures of a quotation are the maximal runs of digits the page prints in it ----------


def _figures(tmp_path, line, quote=None, *below):
    """The whole numbers that ``quote`` (default: the whole line) prints on a page of the lines drawn."""
    from pdf_support import unicode_font

    lines = [(50, 740 - 16 * n, text) for n, text in enumerate((line, *below))]
    pdf = _free_pdf(tmp_path / "line.pdf", lines, unicode_font())
    return quoted_figures(pdf, 1, [quote or line])


@pytest.mark.parametrize(("line", "figures"), [
    ("issued 141,331,634 shares", {141_331_634}), ("issued 141 331 634", {141_331_634}),
    ("issued 141.331.634", {141_331_634}), ("issued 141331634", {141_331_634}),
    ("issued 141\u00a0331\u00a0634", {141_331_634}), ("issued 141\u2009331\u2009634", {141_331_634}),
    ("issued 141\u202f331\u202f634", {141_331_634}), ("issued 141'331'634", {141_331_634}),
    ("issued 141\u2019331\u2019634", {141_331_634}), ("issued 141,331,634.", {141_331_634}),
    ("issued 1,141,331,634", {1_141_331_634}), ("issued 1'141'331'634", {1_141_331_634}),
    ("issued 1141331634", {1_141_331_634}), ("issued 1413316345", {1_413_316_345}),
    ("issued 0141331634", set()), ("issued 03 345", set()), ("shares at 0", {0}),
    ("issued 141,331,63", set()), ("issued 141,331,6345", set()), ("issued 1411,331,634", set()),
])
def test_a_quotation_prints_the_whole_number_of_each_run_of_digits_and_not_a_piece_of_it(tmp_path, line,
                                                                                         figures):
    assert _figures(tmp_path, line) == figures


@pytest.mark.parametrize(("line", "figures"), [
    ("The company held 3 091 345 treasury shares", {3_091_345}),  # a middle group that starts with 0
    ("Special voting shares 63 040 363", {63_040_363}), ("Treasury shares held 3 000 345", {3_000_345}),
    ("Treasury shares held 1 066 385", {1_066_385}), ("Treasury shares held 1 205 060", {1_205_060}),
])
def test_a_group_that_starts_with_zero_does_not_let_the_end_of_a_number_pass(tmp_path, line, figures):
    assert _figures(tmp_path, line) == figures


@pytest.mark.parametrize("after", [",", ".", ";", ":", "*", "%", "\u00b9", "]", ")", "\u2020"])
def test_what_is_glued_after_a_number_ends_its_run_and_does_not_hide_it(tmp_path, after):
    assert _figures(tmp_path, f"The company held 3 691 345{after} of its shares") == {3_691_345}


@pytest.mark.parametrize("before", ["~", "\u2248", "[", "#", "\u20ac", "-", "\u2212", "(", "n\u00b0", "+"])
def test_what_is_glued_before_a_number_ends_its_run_and_does_not_hide_it(tmp_path, before):
    assert _figures(tmp_path, f"The company held {before}3 691 345 shares") == {3_691_345}


@pytest.mark.parametrize(("line", "quote"), [
    ("3 691 345 treasury shares were held at the close", "3 691 345 treasury shares"),
    ("The treasury shares held at the close were 3 691 345", "held at the close were 3 691 345"),
    ("3 691 345", None), ("The company held 3 691 345 treasury shares at the close", "held 3 691 345"),
    ("The company held 3 691 345 treasury shares at the close", "3 691 345 treasury"),
])
def test_a_figure_at_the_start_or_at_the_end_of_a_quotation_is_read(tmp_path, line, quote):
    assert _figures(tmp_path, line, quote) == {3_691_345}


@pytest.mark.parametrize("quote", ["691 345 treasury shares", "345 treasury shares", "1 345 treasury shares"])
def test_a_quotation_that_starts_inside_a_number_does_not_print_the_piece_it_starts_with(tmp_path, quote):
    assert _figures(tmp_path, "The company held 3 691 345 treasury shares", quote) == set()


@pytest.mark.parametrize("held", ["3,691.345", "3 691,345", "3 691 345,50", "3 691 345.5", "3.691.345,5",
                                  "3 691'345", "3 69 345", "1234 567", "3 6910 345", "3 691 34", "3 691 3456",
                                  "3 691 345 1", "3 691 345 1 566 385", "3,691,345 1,566,385"])
def test_a_run_with_mixed_separators_a_decimal_tail_or_a_group_of_another_size_reads_as_no_number(tmp_path,
                                                                                                 held):
    assert _figures(tmp_path, f"The company held {held} shares") == set()


def test_two_columns_joined_by_the_same_separator_are_one_run_and_not_two_counts(tmp_path):
    assert _figures(tmp_path, "Ordinary Shares issued 141 331 634 147 174 692") == {141_331_634_147_174_692}


@pytest.mark.parametrize("treasury", [345, 385])
def test_a_row_of_two_columns_quoted_whole_or_up_to_the_figure_gives_the_count_and_no_piece_of_it(
        store, tmp_path, treasury):
    # round 4: the wide gap between the two columns ends a run, so the whole row reads as two figures
    rows = (NUMERIC.rows[0], ("Treasury shares held", 3_091_345, 1_066_385), *NUMERIC.rows[2:])
    pdf = make_pdf(tmp_path / "columns.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    for quote in ("Treasury shares held 3 091 345 1 066 385", "Treasury shares held 3 091 345"):
        _refused(store, pdf, treasury=treasury, quotes=[SPACED[0], quote])
        count = _add(store, pdf, treasury=3_091_345, quotes=[SPACED[0], quote])
        remove_share_count(store, count.id)
    _refused(store, pdf, treasury=1_066_385, quotes=[SPACED[0], "Treasury shares held 3 091 345"])


@pytest.mark.parametrize("treasury", [363, 40_363, 63_040])
def test_the_end_of_a_number_of_the_test_page_is_not_a_count_either(store, tmp_path, treasury):
    _refused(store, _forms(SPACE, tmp_path), treasury=treasury,
             quotes=[SPACED[0], "Special voting shares 63 040 363"])


@pytest.mark.parametrize("treasury", [3_691, 345, 3_691_345])
def test_a_number_cut_by_a_line_break_is_not_a_count_whichever_part_is_taken(store, tmp_path, treasury):
    rows = (NUMERIC.rows[0], ("The company held 3 691", None, None), ("345 treasury shares", None, None))
    pdf = make_pdf(tmp_path / "cut.pdf", [dataclasses.replace(NUMERIC, rows=rows)], SPACE)
    _refused(store, pdf, treasury=treasury, quotes=[SPACED[0], "held 3 691 345 treasury shares"])


def test_a_count_is_recorded_when_the_figures_start_and_end_the_quotations(store, tmp_path):
    header = ("Number of shares at the end of each fiscal year, as recorded by the registrar of the company, "
              "in the register of the shares of the issuer")
    lines = [(50, 780, header), (50, 740, "141 331 634 ordinary shares issued"),
             (50, 724, "Treasury shares held at the close 3 691 345")]
    pdf = _free_pdf(tmp_path / "ends.pdf", lines)
    quotes = ["141 331 634 ordinary shares issued", "shares held at the close 3 691 345"]
    assert _add(store, pdf, quotes=quotes).outstanding == 137_640_289


# ---- fix round 4: a run that the page can extend into another valid number is not read ---------------

HEADER = ("This page lists the shares of the company as the registrar recorded them",
          "at the end of the year, in the register of the shares of the issuer.")
PROSE = "The company held 3 691 345 treasury shares at the close of the year"
TWO_COLUMNS = [(50, 700, "At the close of the year the company held 3 691"),
               (50, 686, "345 treasury shares, none of them"),
               (330, 700, "Revenue grew in the year by five"), (330, 686, "per cent on the year before it.")]
NOTE_COLUMN = [(50, 700, "Treasury shares held"), (230, 700, "12"), (330, 700, "691 345"),
               (450, 700, "1 566 385")]


def _drawn(tmp_path, cells, ordinary="141 331 634"):
    """A page of two header lines, the ordinary row and ``cells`` drawn at (x, y), in a font with every
    glyph."""
    from pdf_support import unicode_font

    lines = [(50, 780, HEADER[0]), (50, 766, HEADER[1]), (50, 740, f"Ordinary Shares issued {ordinary}"),
             *cells]
    return _free_pdf(tmp_path / "drawn.pdf", lines, unicode_font())


ROUTES = [  # (route, cells, the treasury quotation, the wrong treasury, how the ordinary is printed)
    ("F: a note column beside the figure", NOTE_COLUMN, "Treasury shares held 12 691 345", 12_691_345,
     "141 331 634"),
    ("G: cut on the right", [(50, 700, PROSE)], "The company held 3 691", 3_691, "141 331 634"),
    ("G: held 3", [(50, 700, PROSE)], "The company held 3", 3, "141 331 634"),
    ("I: the end of a line of a column", TWO_COLUMNS, "the company held 3 691", 3_691, "141 331 634"),
    ("I: the start of a line of a column", TWO_COLUMNS, "345 treasury shares, none of them", 345,
     "141 331 634"),
    ("I: the right column", [(50, 700, "Revenue grew in the year by five"),
                             (50, 686, "per cent on the year before it."),
                             (330, 700, "At the close the company held 3 691"),
                             (330, 686, "345 treasury shares, none of them")],
     "345 treasury shares, none of them", 345, "141 331 634"),
    ("J: three decimals of millions, EN",
     [(50, 700, "Treasury shares (millions) 3.691"), (330, 700, "1.566")],
     "Treasury shares (millions) 3.691", 3_691, "141,331,634"),
    ("J: three decimals of millions, ES",
     [(50, 700, "La sociedad tenía unos 3,691 millones de acciones propias al cierre")],
     "La sociedad tenía unos 3,691 millones de acciones propias", 3_691, "141.331.634"),
]
TOKENS = [  # H: (the line, the pieces of a token joined by a character that is not a separator)
    ("on 2026-08-31 the company held 3,691,345 treasury shares", (31, 2026, 8)),
    ("on 31/08/2026 the company held 3,691,345 treasury shares", (31, 2026, 8)),
    ("in 2025-2026 the company held 3,691,345 treasury shares", (2025, 2026)),
    ("the company held 3,691,345(1) treasury shares", (1, 3_691_345)),
    ("the company held 3·691·345 treasury shares", (3, 691, 345)),
    ("the company held 3_691_345 treasury shares", (3, 691, 345)),
]


@pytest.mark.parametrize(("cells", "quote", "treasury", "ordinary"), [r[1:] for r in ROUTES],
                         ids=[r[0] for r in ROUTES])
def test_a_wrong_treasury_count_is_refused_by_every_route_the_third_re_review_found(store, tmp_path, cells,
                                                                                    quote, treasury,
                                                                                    ordinary):
    pdf = _drawn(tmp_path, cells, ordinary)
    _refused(store, pdf, treasury=treasury, quotes=[f"Ordinary Shares issued {ordinary}", quote])


@pytest.mark.parametrize(("line", "pieces"), TOKENS, ids=["iso date", "slashed date", "range", "glued note",
                                                          "middle dot", "underscore"])
def test_no_piece_of_a_token_joined_by_another_character_is_a_count(store, tmp_path, line, pieces):
    pdf = _drawn(tmp_path, [(50, 700, f"{line} at the close")], "141,331,634")
    for treasury in pieces:
        _refused(store, pdf, treasury=treasury, quotes=["Ordinary Shares issued 141,331,634", line])


def test_the_figure_of_the_column_past_a_wide_gap_is_read_alone(store, tmp_path):
    pdf = _drawn(tmp_path, NOTE_COLUMN)
    assert quoted_figures(pdf, 1, ["Treasury shares held 12 691 345 1 566 385"]) == {12, 691_345, 1_566_385}
    assert _add(store, pdf, treasury=691_345, quotes=["Ordinary Shares issued 141 331 634",
                                                     "Treasury shares held 12 691 345"]).active


def test_the_whole_number_of_a_line_whose_neighbours_do_not_extend_it_is_read(store, tmp_path):
    pdf = _drawn(tmp_path, [(50, 700, PROSE), (50, 686, "and 63 040 363 special voting shares in all")])
    assert quoted_figures(pdf, 1, ["The company held 3 691 345 treasury shares"]) == {3_691_345}
    assert _add(store, pdf, quotes=["Ordinary Shares issued 141 331 634",
                                    "The company held 3 691 345"]).active


def test_a_date_beside_the_count_does_not_hide_it(store, tmp_path):
    pdf = _drawn(tmp_path, [(50, 700, f"{TOKENS[0][0]} at the close")], "141,331,634")
    assert _add(store, pdf, quotes=["Ordinary Shares issued 141,331,634", TOKENS[0][0]]).active


@pytest.mark.parametrize(("ordinary", "held", "figures"), [
    ("141.331.634", "3.691", {141_331_634, 3_691}), ("141,331,634", "3,691", {141_331_634, 3_691}),
    ("141,331,634", "3.691", {141_331_634}), ("141.331.634", "3,691", {141_331_634}),
    ("141 331 634", "3,691", {141_331_634}), ("141 331 634", "3.691", {141_331_634}),
    ("141 331 634", "3 691", {141_331_634, 3_691}), ("141 331 634", "3'691", {141_331_634, 3_691}),
])
def test_a_figure_of_two_groups_with_a_comma_or_a_dot_is_read_only_where_the_page_groups_with_that_mark(
        tmp_path, ordinary, held, figures):
    pdf = _drawn(tmp_path, [(50, 700, f"The company held {held} treasury shares at the close")], ordinary)
    assert quoted_figures(pdf, 1, [f"Ordinary Shares issued {ordinary}",
                                   f"The company held {held} treasury shares"]) == figures


def test_a_run_after_a_digit_and_any_one_character_is_not_read(tmp_path):
    # N-5: «3 691,345» is no whole number, and the quotation that starts at «691,345» does not read its 345
    line = "La société détenait 3 691,345 milliers d'actions propres à la clôture"
    pdf = _drawn(tmp_path, [(50, 700, line)])
    assert quoted_figures(pdf, 1, ["691,345 milliers d'actions propres"]) == set()


def test_the_right_count_is_recorded_when_the_whole_row_of_a_spaced_table_with_last_year_is_quoted(store,
                                                                                                   tmp_path):
    quotes = ["Ordinary Shares issued 141 331 634 147 174 692", "Treasury shares held 3 691 345 1 566 385"]
    assert _add(store, _forms(SPACE, tmp_path), quotes=quotes).outstanding == 137_640_289


# the costs the round-4 ruling accepts: a right count refused

def test_cost_a_count_glued_to_its_call_is_refused(store, tmp_path):
    pdf = _drawn(tmp_path, [(50, 700, f"{TOKENS[3][0]} at the close")], "141,331,634")
    _refused(store, pdf, quotes=["Ordinary Shares issued 141,331,634", TOKENS[3][0]])


def test_cost_a_count_of_two_groups_with_a_comma_on_a_page_that_never_repeats_it_is_refused(store, tmp_path):
    pdf = _drawn(tmp_path, [(50, 700, "The company held 691,345 treasury shares at the close")])
    _refused(store, pdf, treasury=691_345, quotes=["Ordinary Shares issued 141 331 634",
                                                   "The company held 691,345 treasury shares"])


def test_cost_two_spaced_figures_one_above_the_other_that_read_as_one_number_are_both_refused(store,
                                                                                            tmp_path):
    # «141 331 634» above «691 345» in the same column: the page may be one number broken over two lines
    lines = [(50, 780, HEADER[0]), (50, 766, HEADER[1]), (50, 740, "Ordinary Shares issued"),
             (300, 740, "141 331 634"), (50, 724, "Treasury shares held"), (300, 724, "691 345")]
    pdf = _free_pdf(tmp_path / "stacked.pdf", lines)
    quotes = ["Ordinary Shares issued 141 331 634", "Treasury shares held 691 345"]
    assert quoted_figures(pdf, 1, quotes) == set()
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury=691_345, quotes=quotes)
    assert caught.value.code == "share_count_number_not_quoted"


def test_a_figure_in_another_column_of_the_next_row_does_not_extend_a_number(store, tmp_path):
    lines = [(50, 780, HEADER[0]), (50, 766, HEADER[1]), (50, 724, "Ordinary Shares issued"),
             (300, 724, "141 331 634"), (50, 708, "Treasury shares held"), (450, 708, "691 345")]
    pdf = _free_pdf(tmp_path / "apart.pdf", lines)
    quotes = ["Ordinary Shares issued 141 331 634", "Treasury shares held 691 345"]
    assert quoted_figures(pdf, 1, quotes) == {141_331_634, 691_345}
    assert _add(store, pdf, treasury=691_345, quotes=quotes).active


def test_a_mark_is_proved_only_by_a_whole_number_that_prints_it_twice(tmp_path):
    line = "on 31.08.2026 the company held 3.691 treasury shares"
    pdf = _drawn(tmp_path, [(50, 700, f"{line} at the close")], "141,331,634")
    assert quoted_figures(pdf, 1, [line]) == set()


# ---- fix round 5: never fuse, only add refusals (task-6-rereview-4.md, 2C) -----------------------------

TOP = [(50, 800, "This page lists the shares of the company as the registrar recorded them"),
       (50, 786, "at the end of the year, in the register of the shares of the issuer.")]
OL = "Ordinary Shares issued at the close: 141 331 634 shares"


def _sheet(tmp_path, items, *, top=True, ordinary=(50, 740, OL)):
    """A page of ``items``: (x, y, text) or (x, y, text, options), with the options ``size``, ``space`` (the
    word space added, as justified prose has), ``right`` (x is the right edge) and ``bold``."""
    from reportlab.lib.pagesizes import A4
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from reportlab.pdfgen import canvas

    path = tmp_path / "sheet.pdf"
    c = canvas.Canvas(str(path), pagesize=A4)
    for item in [*(TOP if top else ()), *((ordinary,) if ordinary else ()), *items]:
        x, y, text, options = (*item, {})[:4]
        font, size = ("Helvetica-Bold" if options.get("bold") else "Helvetica"), options.get("size", 10)
        if options.get("right"):
            x -= stringWidth(text, font, size)
        line = c.beginText()
        line.setFont(font, size)
        line.setTextOrigin(x, y)
        line.setWordSpace(options.get("space", 0))
        line.textOut(text)
        c.drawText(line)
    c.showPage()
    c.save()
    return path


R = {"right": True}
NOTE_LINE = (50, 714, "Number of shares at the close of the year")
TREASURY = "The company held 3 691 345 treasury shares at the close of the year"
LEFT_COLUMN = [(50, 700, "At the close of the year the company held 3 691"),
               (50, 686, "345 treasury shares, none of them")]
OFFSET = [*LEFT_COLUMN, (330, 693, "Revenue grew in the year by five"),
          (330, 679, "per cent on the year before it.")]
MARGIN = [(50, 700, "At the close of the year the company held 3 691"), (480, 693, "See note 12."),
          (50, 686, "345 treasury shares, none of them cancelled")]


def _tall(size, gutter):
    """t_tall: «Treasury shares | 12 | 691 345 | Total», «Total» bold at ``size`` and the rest at 10 pt, with
    ``gutter`` points between the note and the figure: wider than 0.45 of a 10 pt word, narrower than 0.45 of
    the row."""
    return [(50, 716, "Number of shares at the close of the year"), (150, 700, "Treasury shares"),
            (280, 700, "12"), (280 + 11.12 + gutter, 700, "691 345"),
            (420, 699, "Total", {"size": size, "bold": True})]


TALL = [(14, 8), (20, 10), (20, 12)]
ROUTES_5 = [  # (route, items, page options, the treasury quotation, the wrong treasury)
    *[(f"M1 justified +{ws}: {quote[:18]}", [(50, 700, TREASURY, {"space": ws})], {}, quote, wrong)
      for ws in (5, 8, 12)
      for quote, wrong in (("345 treasury shares at the close", 345), ("The company held 3", 3))],
    ("M2 offset columns, end", OFFSET, {}, "the company held 3 691", 3_691),
    ("M2 offset columns, start", OFFSET, {}, "345 treasury shares, none of them", 345),
    ("M3 a note in the margin, end", MARGIN, {}, "the company held 3 691", 3_691),
    ("M3 a note in the margin, start", MARGIN, {}, "345 treasury shares, none of them", 345),
    ("M4 the mark proved by a Swiss UID",
     [(50, 700, "Treasury shares (millions) 3.691"), (330, 700, "1.566"),
      (50, 100, "Example Holding AG, UID CHE-123.456.789, Zurich")],
     {"ordinary": (50, 740, "Ordinary Shares issued at the close: 141'331'634 shares")},
     "Treasury shares (millions) 3.691", 3_691),
    ("M5/C6 the groups of the number drawn apart",
     [(50, 700, "Treasury shares held at the close of the year"), (300, 700, "3"), (313, 700, "691"),
      (337, 700, "345"), (450, 700, "1 566 385")], {}, "Treasury shares held at the close of the year 3", 3),
    ("M5/C6 at the start of a row",
     [(50, 700, "3"), (63, 700, "691 345 treasury shares at the close of the year")], {},
     "691 345 treasury shares at the close", 691_345),
    *[(f"T a {size} pt word in the row, gutter {gutter}", _tall(size, gutter), {},
       "of the year Treasury shares 12 691 345", 12_691_345) for size, gutter in TALL],
    ("T a tall note number beside the figure",
     [NOTE_LINE, (50, 700, "Treasury shares"), (280, 700, "12", {"size": 14, "bold": True}),
      (280 + 15.57 + 8, 700, "691 345")], {}, "of the year Treasury shares 12 691 345", 12_691_345),
    ("N-16 a tall figure beside the note",
     [NOTE_LINE, (50, 700, "Treasury shares"), (280, 700, "12"),
      (280 + 11.12 + 8, 700, "691 345", {"size": 14, "bold": True})], {},
     "of the year Treasury shares 12 691 345", 12_691_345),
    ("N-13 A: the line above ends in a lone group after a year",
     [(50, 700, "In 2025 the company held 3"), (50, 686, "691 345 treasury shares at the close of the year")],
     {}, "691 345 treasury shares at the close", 691_345),
    ("N-13 B: the count broken over the first two rows of the page",
     [(50, 800, "In the year the company held 3"),
      (50, 786, "691 345 treasury shares at the close of the year")],
     {"top": False, "ordinary": (50, 700, OL)}, "691 345 treasury shares at the close", 691_345),
    ("N-13 B: the count broken over the first two rows of a column",
     [(250, 800, "3"), (50, 786, "Treasury shares held"), (250, 786, "691 345"), (50, 760, TOP[0][2]),
      (50, 746, TOP[1][2])],
     {"top": False, "ordinary": (50, 700, OL)}, "Treasury shares held 691 345", 691_345),
]


def _oq(options):
    ordinary = options.get("ordinary", (50, 740, OL))
    return ordinary[2]


@pytest.mark.parametrize(("items", "options", "quote", "treasury"), [r[1:] for r in ROUTES_5],
                         ids=[r[0] for r in ROUTES_5])
def test_a_wrong_treasury_count_is_refused_by_every_route_the_fourth_re_review_found(store, tmp_path, items,
                                                                                   options, quote, treasury):
    pdf = _sheet(tmp_path, items, **options)
    _refused(store, pdf, treasury=treasury, quotes=[_oq(options), quote])


NOTE_ROWS = [  # c_attack C1-C4: a note column 40 pt or more from the figure; the true treasury is 691 345
    ("C1", [(50, 700, "Treasury shares"), (260, 700, "12", R), (340, 700, "691 345", R)],
     "of the year Treasury shares 12 691 345"),
    ("C1 with a dash", [(50, 700, "Treasury shares"), (260, 700, "12", R), (340, 700, "691 345", R),
                        (420, 700, "-", R)], "of the year Treasury shares 12 691 345"),
    ("C2", [(50, 700, "Treasury"), (260, 700, "12", R), (340, 700, "691 345", R)],
     "of the year Treasury 12 691 345"),
    ("C3", [(50, 712, "Treasury shares held by the company at the close"), (50, 700, "of the year"),
            (260, 688, "12", R), (340, 688, "691 345", R)], "at the close of the year 12 691 345"),
    ("C4", [(50, 700, "Treasury shares held"), (260, 700, "12", R), (340, 700, "691 345", R),
            (420, 700, "1 566 385", R)], "of the year Treasury shares held 12 691 345"),
]


@pytest.mark.parametrize(("items", "quote"), [r[1:] for r in NOTE_ROWS], ids=[r[0] for r in NOTE_ROWS])
def test_a_note_column_well_apart_is_still_read_alone_and_never_glued_to_the_figure(store, tmp_path, items,
                                                                                   quote):
    pdf = _sheet(tmp_path, [NOTE_LINE, *items])
    _refused(store, pdf, treasury=12_691_345, quotes=[OL, quote])
    assert _add(store, pdf, treasury=691_345, quotes=[OL, quote]).active


def test_a_count_before_a_bracketed_year_and_above_a_four_digit_row_is_read(store, tmp_path):
    bracketed = "The company held 3 691 345 treasury shares"
    above = "held by the company at the close 3 691 345"
    pdf = _sheet(tmp_path, [(50, 700, f"{bracketed} (2025: 1 566 385)"),
                            (50, 672, f"These are the shares {above}"),
                            (50, 658, "2026 was the year of the second buyback of the company")])
    assert quoted_figures(pdf, 1, [bracketed]) == {3_691_345}
    assert quoted_figures(pdf, 1, [above]) == {3_691_345}
    assert _add(store, pdf, quotes=[OL, above]).active


def test_a_mark_is_not_proved_by_a_run_glued_to_a_letter_before_it(tmp_path):
    pdf = _sheet(tmp_path, [(50, 700, "Treasury shares (millions) 3.691"),
                            (50, 100, "Reference AB123.456.789")],
                 ordinary=(50, 740, "Ordinary Shares issued at the close: 141'331'634 shares"))
    assert 3_691 not in quoted_figures(pdf, 1, ["Treasury shares (millions) 3.691"])


# the costs the round-5 ruling accepts: a right count refused

def test_cost_a_whole_count_in_widely_justified_prose_is_refused(store, tmp_path):
    pdf = _sheet(tmp_path, [(50, 700, TREASURY, {"space": 5})])
    _refused(store, pdf, quotes=[OL, "The company held 3 691 345 treasury shares"])


@pytest.mark.parametrize(("gutter", "read"), [(12, False), (40, True)])  # the row is 13.74 pt high
def test_cost_an_ordinary_count_beside_a_column_within_a_row_height_that_extends_it_is_refused(
        store, tmp_path, gutter, read):
    oq = "Ordinary shares issued 141 331 634"
    items = [(50, 740, "Ordinary shares issued"), (340, 740, "141 331 634", R),
             (340 + gutter, 740, "147 174 692"), (50, 700, "Treasury shares held at the close"),
             (340, 700, "3 691 345", R)]
    pdf = _sheet(tmp_path, items, ordinary=None)
    quotes = [oq, "Treasury shares held at the close 3 691 345"]
    if read:
        assert _add(store, pdf, quotes=quotes).active
    else:
        _refused(store, pdf, quotes=quotes)


@pytest.mark.parametrize(("gutter", "read"), [(12, False), (40, True)])
def test_cost_a_treasury_count_beside_a_note_column_within_a_row_height_is_refused(store, tmp_path, gutter,
                                                                                read):
    items = [NOTE_LINE, (50, 700, "Treasury shares"), (340 - 36.14 - gutter, 700, "12", R),
             (340, 700, "691 345", R), (420, 700, "1 566 385", R)]
    pdf = _sheet(tmp_path, items)
    quotes = [OL, "of the year Treasury shares 12 691 345"]
    if read:
        assert _add(store, pdf, treasury=691_345, quotes=quotes).active
    else:
        _refused(store, pdf, treasury=691_345, quotes=quotes)


@pytest.mark.parametrize(("size", "gutter"), TALL)
def test_cost_a_figure_beside_a_narrow_note_column_in_a_row_with_a_taller_word_is_refused(
        store, tmp_path, size, gutter):
    _refused(store, _sheet(tmp_path, _tall(size, gutter)), treasury=691_345,
             quotes=[OL, "of the year Treasury shares 12 691 345"])


# ---- closing dispatch (task-6-rereview-5.md): route 1 on a two-column page (N-15) ------------------------

HELD, GOES_ON = "The company held 3", "691 345 treasury shares at"
RIGHT = ["Revenue grew in the year by", "five per cent on the year"]
K5 = [  # r5_k5: (word space, the right column's two baselines or None)
    ("+5, two columns", 5, (700, 686)),
    ("+5, one column", 5, None),
    ("+8, two columns", 8, (700, 686)),
    ("+5, the right column half a line lower", 5, (693, 679)),
]


@pytest.mark.parametrize(("space", "right"), [k[1:] for k in K5], ids=[k[0] for k in K5])
def test_the_first_piece_of_a_count_broken_at_the_end_of_a_justified_line_is_refused_beside_another_column(
        store, tmp_path, space, right):
    items = [(50, 700, HELD, {"space": space}), (50, 686, GOES_ON, {"space": space})]
    if right:
        items += [(240, y, text, {"space": space}) for y, text in zip(right, RIGHT, strict=True)]
    pdf = _sheet(tmp_path, items, ordinary=(50, 760, OL))
    _refused(store, pdf, treasury=3, quotes=[OL, HELD])


def test_the_refusal_of_a_figure_that_is_no_whole_figure_asks_for_a_sentence_of_the_text(store, tmp_path):
    pdf = _sheet(tmp_path, [(50, 700, TREASURY, {"space": 5})])
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, quotes=[OL, "The company held 3 691 345 treasury shares"])
    assert caught.value.code == "share_count_number_not_quoted"
    assert ("are not printed in any quotation as a whole figure that no figure beside, above or below "
            "carries on: quote a sentence of the text that gives them") in str(caught.value)


def test_the_rest_of_a_count_broken_at_the_end_of_a_justified_line_is_refused_beside_another_column(store,
                                                                                                    tmp_path):
    # the groups joined by a space that the justification does not widen (drawn apart): «691 345» is one
    # stretch, and narrower than the line above, so no word above it is beside it
    items = [(50, 700, HELD, {"space": 5}), (50, 686, "691 345"),
             (50 + 36.14 + 7.78, 686, "treasury shares at", {"space": 5}),
             *[(240, y, text, {"space": 5}) for y, text in zip((700, 686), RIGHT, strict=True)]]
    pdf = _sheet(tmp_path, items, ordinary=(50, 760, OL))
    assert quoted_figures(pdf, 1, ["691 345"]) == set()
    _refused(store, pdf, treasury=691_345, quotes=[OL, GOES_ON])


# ---- the two figures on two pages (E1) ----------------------------------------------------------

ISSUED_PAGE = dataclasses.replace(OWNERSHIP, rows=OWNERSHIP.rows[:1])
TREASURY_PAGE = dataclasses.replace(OWNERSHIP, title="Treasury shares", rows=OWNERSHIP.rows[1:2])


@pytest.fixture
def split_pdf(tmp_path):
    return make_pdf(tmp_path / "split.pdf", [ISSUED_PAGE, TREASURY_PAGE])


def test_the_two_figures_may_be_printed_on_two_pages(store, split_pdf):
    count = _add(store, split_pdf, treasury_page=2)
    assert (count.pdf_page, count.treasury_page, count.outstanding) == (1, 2, 137_640_289)
    assert get_share_count(store, count.id) == count
    assert count.as_entry()["pdf_page"] == 1 and count.as_entry()["treasury_page"] == 2
    detail = with_share_count(Company(LEI, "Acme"), count, "2026-08-31").detail["official_count"]
    assert detail["pdf_page"] == 1 and detail["treasury_page"] == 2


def test_a_count_on_one_page_says_no_second_page(store, pdf):
    count = _add(store, pdf, treasury_page=1)
    assert count.treasury_page is None and "treasury_page" not in count.as_entry()
    detail = with_share_count(Company(LEI, "Acme"), count, "2026-08-31").detail["official_count"]
    assert "treasury_page" not in detail


@pytest.mark.parametrize(("changes", "code"), [
    ({}, "share_count_quote_not_on_page"),  # the treasury quote is not on --page
    ({"treasury_page": 2, "quotes": [*GOOD["quotes"], "Special voting shares 63,040,363"]},
     "share_count_quote_not_on_page"),  # a quote on neither page
    ({"page": 2, "treasury_page": 1}, "share_count_number_not_quoted"),  # the pages the wrong way round
])
def test_each_figure_is_quoted_on_its_own_page(store, split_pdf, changes, code):
    with pytest.raises(ShareCountError) as caught:
        _add(store, split_pdf, **changes)
    assert caught.value.code == code


def test_each_figure_is_read_from_a_quote_of_its_own_page(store, tmp_path):
    # both pages print both rows: only the figure of the right page counts
    both = make_pdf(tmp_path / "both.pdf", [
        dataclasses.replace(OWNERSHIP, rows=OWNERSHIP.rows[1:2]),
        dataclasses.replace(OWNERSHIP, rows=OWNERSHIP.rows[:1])])
    with pytest.raises(ShareCountError) as caught:
        _add(store, both, treasury_page=2)
    assert caught.value.code == "share_count_number_not_quoted"
    assert "page 1," in str(caught.value)


def test_the_treasury_figure_of_the_ordinary_page_does_not_count_for_the_other(store, tmp_path):
    # page 1 prints both, page 2 only the ordinary shares: --treasury-page 2 does not print the treasury ones
    pdf = make_pdf(tmp_path / "other.pdf", [OWNERSHIP, ISSUED_PAGE])
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, treasury_page=2)
    assert "read on page 2," in str(caught.value)


# ---- the number of a note before a figure (E2) --------------------------------------------------


@pytest.mark.parametrize(("line", "proof", "quote", "figures"), [
    ("Treasury shares Note 7 493,846 held", "141,331,634", "Treasury shares Note 7 493,846 held", {493_846}),
    ("the company held at 31 562,702 own shares", "141,331,634", "held at 31 562,702 own shares", {562_702}),
    ("the company held at 31 562.702 own shares", "141.331.634", "held at 31 562.702 own shares", {562_702}),
    ("on 31 December 2025 911,241 own shares", "141,331,634", "31 December 2025 911,241 own shares",
     {31, 911_241}),
    ("note 7 1,493,846 own shares", "141,331,634", "note 7 1,493,846 own shares", {1_493_846}),
    ("the company held at 31 562,702 own shares", "141,331,634", "562,702 own shares", {562_702}),
    # no proof, or a proof of the other mark: the run stays refused
    ("Treasury shares Note 7 493,846 held", "141331634", "Treasury shares Note 7 493,846 held", set()),
    ("Treasury shares Note 7 493,846 held", "141.331.634", "Treasury shares Note 7 493,846 held", set()),
    # not the shape of a note and a figure
    ("held 1 234 562,702 own shares", "141,331,634", "held 1 234 562,702 own shares", set()),
    ("held 7 493,846 12 own shares", "141,331,634", "held 7 493,846 12 own shares", set()),
    ("held 12.1 493,846 own shares", "141,331,634", "held 12.1 493,846 own shares", set()),
    # spaces alone read as before: one figure, never a piece of it
    ("held 3 691 345 own shares", "141,331,634", "held 3 691 345 own shares", {3_691_345}),
])
def test_the_number_of_a_note_before_a_figure_is_not_part_of_it(tmp_path, line, proof, quote, figures):
    pdf = _drawn(tmp_path, [(50, 700, line)], proof)
    assert quoted_figures(pdf, 1, [quote]) == figures


def test_the_figure_after_a_note_number_is_no_piece_of_a_longer_one(tmp_path):
    pdf = _drawn(tmp_path, [(50, 700, "held at 31 562,702 600 own shares")])
    assert 562_702 not in quoted_figures(pdf, 1, ["held at 31 562,702"])


def test_a_count_quotation_not_on_its_pages_names_the_command_that_shows_them(store, split_pdf):
    with pytest.raises(ShareCountError) as caught:
        _add(store, split_pdf, treasury_page=2, quotes=[*GOOD["quotes"], "Not printed on the page"])
    assert f'valor pdf-text "{split_pdf}" --page 1' in str(caught.value)
    assert "--page 2" in str(caught.value)


# ---- a page that proves no mark takes the one the document proves (I1, M5) ----------------------------

PROSE_NOTE = ("Amounts as presented in the accounts of the group of companies for the year, all of them "
              "audited and published in full with the notes that explain them")
NOTED_LINE = "Change in value of the properties Note 7 493,846"
BY_COMMA, BY_DOT = "Total assets of the group 4,967,543", "Total assets of the parent 1.234.567"


def _paged(tmp_path, *pages):
    """A PDF with those lines on each page."""
    return make_pdf(tmp_path / "paged.pdf", [
        Page(title="Accounts", years=None, note=PROSE_NOTE, rows=tuple((line, None, None) for line in lines))
        for lines in pages])


@pytest.mark.parametrize(("pages", "figures"), [
    ([[NOTED_LINE], [BY_COMMA]], {493_846}),
    ([[NOTED_LINE], ["Total assets of the group 4,967"]], set()),    # the document proves none
    ([[NOTED_LINE], [BY_COMMA], [BY_DOT]], set()),                   # it proves both
    ([[NOTED_LINE], [BY_DOT]], set()),                               # it proves the other one
    ([[NOTED_LINE, BY_DOT], [BY_COMMA]], set()),                     # the page's own proof comes first
    ([[NOTED_LINE, BY_COMMA], [BY_DOT]], {493_846}),
])
def test_a_page_that_proves_no_mark_takes_the_only_one_the_document_proves(tmp_path, pages, figures):
    assert quoted_figures(_paged(tmp_path, *pages), 1, [NOTED_LINE]) == figures


@pytest.mark.parametrize(("line", "figures"), [
    ("The company held 3.691 own shares", set()),  # three decimals, in a document that groups with commas
    ("The company held 3,691 own shares", {3_691}),
])
def test_the_mark_of_the_document_reads_no_other_mark_as_thousands(tmp_path, line, figures):
    assert quoted_figures(_paged(tmp_path, [line], [BY_COMMA]), 1, [line]) == figures


@pytest.mark.parametrize("lines", [[NOTED_LINE, BY_COMMA], ["The company held 911241 own shares"]])
def test_the_document_is_read_only_when_a_figure_depends_on_it(tmp_path, monkeypatch, lines):
    reads = []
    monkeypatch.setattr(sharecount, "document_marks", lambda pdf: reads.append(pdf) or frozenset())
    assert quoted_figures(_paged(tmp_path, lines, [BY_DOT]), 1, lines[:1])
    assert reads == []


def test_a_treasury_page_that_proves_no_mark_takes_the_one_of_the_report(store, tmp_path):
    held = "Treasury shares held at the close 911,241"
    pdf = make_pdf(tmp_path / "m5.pdf", [ISSUED_PAGE, Page(title="Treasury", years=None, note=PROSE_NOTE,
                                                           rows=((held, None, None),))])
    try:
        count = _add(store, pdf, treasury=911_241, treasury_page=2, quotes=[GOOD["quotes"][0], held])
    except ShareCountError as exc:
        pytest.fail(f"refused: {exc.code}: {exc}")
    assert count.outstanding == 141_331_634 - 911_241


@pytest.mark.parametrize(("others", "said"), [
    ([], "neither page 1 nor the rest of the document proves that the comma groups thousands"),
    ([[BY_COMMA], [BY_DOT]], "page 1 proves no mark of thousands and the document prints both"),
    ([[BY_DOT]], "the document groups thousands with the dot"),
])
def test_a_count_refused_for_a_mark_nobody_proves_says_so(store, tmp_path, others, said):
    lines = ["Ordinary Shares issued 141331634", "Treasury shares held at the close 911,241"]
    pdf = _paged(tmp_path, lines, *others)
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, ordinary=141_331_634, treasury=911_241, quotes=lines)
    assert caught.value.code == "share_count_number_not_quoted"
    assert said in str(caught.value)


def _with_diluted_shares(store, pdf, kind):
    """The company of ``store`` of ``kind``, with 140,000,000 diluted shares recorded for fiscal 2026."""
    detail = {} if kind == "general" else {"kind": asdict(Kind(kind, None, None, {}, None))}
    store.upsert_company(Company(company_id=LEI, name="Pluxee N.V.", ticker="PLX", detail=detail))
    with store.atomic() as db:
        db.execute("INSERT INTO printed_measure (company_id, measure, fiscal_year, value, printed, quotes,"
                   " pdf_sha256, pdf_path, reason, created_at)"
                   " VALUES (?,'diluted_shares',2026,'140000000','[]','[]','0','x','r','x')", (LEI,))


@pytest.mark.parametrize("values", [{"eps_basic": None}, {"eps_basic": Decimal("0.02")}])
def test_only_a_property_company_is_checked_against_its_recorded_diluted_shares(store, pdf, values):
    _with_diluted_shares(store, pdf, "property_owner")
    try:
        count = _add(store, pdf, facts=_facts(**values))
    except ShareCountError as exc:
        pytest.fail(f"refused: {exc.code}: {exc}")
    assert count.reference["basis"] == "printed:diluted_shares"


@pytest.mark.parametrize(("values", "message"), [
    ({"eps_basic": None}, "fiscal 2026 has no weighted average shares and no net profit with a basic EPS: "
                          "the count cannot be checked"),
    ({"eps_basic": Decimal("0.02")}, "the basic EPS of fiscal 2026 (0.02) is printed with too few digits to "
                                     "give the average shares: the count cannot be checked"),
])
def test_an_ordinary_company_is_refused_with_no_way_through_a_recorded_measure(store, pdf, values, message):
    _with_diluted_shares(store, pdf, "general")
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, facts=_facts(**values))
    assert (caught.value.code, str(caught.value)) == ("share_count_not_cross_checked", message)


def test_a_bank_is_refused_with_no_way_through_a_recorded_measure(store, pdf):
    _with_diluted_shares(store, pdf, "bank")
    with pytest.raises(ShareCountError) as caught:
        _add(store, pdf, facts=_facts(eps_basic=None))
    assert caught.value.code == "share_count_not_cross_checked"
    assert "diluted_shares" not in str(caught.value)
