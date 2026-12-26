"""A price with sessions after it never passes as today's: the analysis says its age, the printed lines and
titles say it, and so does the footer of the PDF. With the price of the last session nothing changes."""

from dataclasses import replace
from datetime import date

import pytest
import test_latest as tl
from test_analysis import company, facts, quote
from test_pdfreport import RUN, block, note

from valor.analysis import analyse
from valor.fx import FxBook
from valor.latest import latest
from valor.metrics.graham import graham
from valor.pdfreport import build_html
from valor.quote import later_sessions
from valor.report import graham_table, latest_market_tables, market_table, summary_figures

FRIDAY = replace(quote(), price_date="2024-03-29")
AGE = "cotización del 2024-03-29 (de hace 7 días; ha habido sesiones después)"


def analysed(today, stored=FRIDAY):
    return analyse(company(), facts(), stored, FxBook({}), today=today)


@pytest.mark.parametrize(("today", "days", "later"), [
    (date(2024, 3, 29), 0, False), (date(2024, 3, 31), 2, False), (date(2024, 4, 1), 3, False),
    (date(2024, 4, 2), 4, True), (date(2024, 4, 5), 7, True)],
    ids=["same_day", "sunday", "monday", "tuesday", "a_week"])
def test_the_analysis_says_the_age_of_the_price_and_whether_a_weekday_has_passed(today, days, later):
    detail = analysed(today)["market"]["price"]["detail"]
    assert (detail.get("days_old"), detail.get("later_sessions")) == (days, later)


@pytest.mark.parametrize(("after", "today", "later"), [
    (date(2026, 12, 24), date(2026, 12, 26), False),  # Christmas is a Friday, and today a Saturday
    (date(2026, 12, 24), date(2026, 12, 28), False),
    (date(2026, 12, 24), date(2026, 12, 29), True),
    (date(2025, 12, 31), date(2026, 1, 2), False),
    (date(2024, 3, 28), date(2024, 4, 1), False),  # Good Friday
    (date(2024, 3, 28), date(2024, 4, 2), True),
    (date(2026, 4, 2), date(2026, 4, 6), False),
    (date(2026, 4, 30), date(2026, 5, 4), True)],  # 1 May: New York trades
    ids=["christmas", "monday_after", "tuesday_after", "new_year", "good_friday", "easter_monday_passed",
         "good_friday_2026", "first_of_may"])
def test_a_day_every_exchange_is_closed_is_no_later_session(after, today, later):
    assert later_sessions(after, today) is later


def test_a_newer_figure_of_the_source_is_a_later_session_whatever_the_calendar_says():
    seen = {"price": "11", "currency": "USD", "price_date": "2024-04-01"}
    stored = replace(FRIDAY, detail={"figures": {"2024-04-01": seen}})
    assert analysed(date(2024, 4, 1), stored)["market"]["price"]["detail"]["later_sessions"] is True


def test_a_row_stored_again_for_a_new_figure_keeps_the_day_the_price_was_given():
    stored = replace(FRIDAY, fetched_at="2024-05-01T10:00:00",
                     detail={"given_at": "2024-04-01T10:00:00"})
    assert analysed(date(2024, 5, 2), stored)["market"]["quote"]["fetched_at"] == "2024-04-01T10:00:00"


def test_an_old_price_is_dated_in_every_line_and_title_and_never_called_todays():
    out = analysed(date(2024, 4, 5))
    market = market_table(out)
    assert "**Ratios al precio del 2024-03-29 (USD)**" in market and AGE in market
    assert "precio de hoy" not in market
    assert AGE in summary_figures(out)
    assert AGE in graham_table(graham(company(), facts(), FRIDAY, FxBook({}), today=date(2024, 4, 5),
                                      min_revenue_eur=1))


def test_a_price_of_the_last_session_reads_as_before():
    out = analysed(date(2024, 4, 1))
    market = market_table(out)
    assert "**Ratios a precio de hoy (USD)**" in market and "sesiones" not in market
    assert "sesiones" not in summary_figures(out)


def test_the_latest_period_dates_an_old_price_too():
    stored = tl.quote()  # 2022-10-20, a Thursday
    recent = latest(tl.company(), tl.annual(), tl.interim(), stored, FxBook({}), tl.CHART, tl.MAPPING,
                    today=date(2022, 10, 27))
    assert recent["market"].get("price", {}).get("detail", {}).get("later_sessions") is True
    analysis = analyse(tl.company(), tl.annual(), stored, FxBook({}), today=date(2022, 10, 27))
    table = latest_market_tables(recent, analysis)["latest_market"]
    assert "**Ratios al precio del 2022-10-20 sobre los últimos doce meses (USD)**" in table
    assert "(de hace 7 días; ha habido sesiones después)" in table and "precio de hoy" not in table


def footer_of(tables, *prose):
    return build_html(note(block("t", 3), *prose), {**RUN, "tables": tables})


def test_the_footer_of_the_pdf_gives_the_date_of_an_old_price():
    html = footer_of({"market": market_table(analysed(date(2024, 4, 5)))})
    assert f"datos a {RUN['as_of']}, precio del 2024-03-29" in html


def test_the_footer_takes_the_price_date_from_the_tables_of_the_run_never_from_the_prose():
    prose = "Hace un año, la cotización del 2020-01-02 (de hace 5 días; ha habido sesiones después)."
    old = {"market": market_table(analysed(date(2024, 4, 5)))}
    assert f"datos a {RUN['as_of']}, precio del 2024-03-29" in footer_of(old, prose)
    for tables in ({}, {"market": market_table(analysed(date(2024, 4, 1)))}):  # no price; the last one
        assert f'content: "datos a {RUN["as_of"]}";' in footer_of(tables, prose)


def test_a_reason_typed_into_a_table_of_the_run_does_not_date_the_price_of_the_footer():
    reason = "- Ajuste: con la cotización del 2020-01-02 (de hace 5 días; ha habido sesiones después)"
    fresh = market_table(analysed(date(2024, 4, 1)))
    assert f'content: "datos a {RUN["as_of"]}";' in footer_of({"overrides": reason, "market": fresh})


def test_every_table_with_the_price_row_dates_the_footer():
    out = analysed(date(2024, 4, 5))
    recent = latest(tl.company(), tl.annual(), tl.interim(), tl.quote(), FxBook({}), tl.CHART, tl.MAPPING,
                    today=date(2022, 10, 27))
    trailing = latest_market_tables(recent, analyse(tl.company(), tl.annual(), tl.quote(), FxBook({}),
                                                    today=date(2022, 10, 27)))["latest_market"]
    by_graham = graham(company(), facts(), FRIDAY, FxBook({}), today=date(2024, 4, 5),
                       min_revenue_eur=1)
    for table, day in ((summary_figures(out), "2024-03-29"), (market_table(out), "2024-03-29"),
                       (graham_table(by_graham), "2024-03-29"), (trailing, "2022-10-20")):
        assert f"precio del {day}" in footer_of({"one": table})
