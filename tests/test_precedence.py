"""Two sources for one company: the primary's years with every figure cross-checked (a disagreement
beyond rounding is a conflict with both values), the cross-check's own years when they are in the
same currency, never a year made of both."""

from decimal import Decimal

from valor.model import NO_FILING_FOR_YEAR, NOT_TAGGED, Fact, Source, Status
from valor.precedence import SOURCES_CONFLICT, merge, relabel_events


def fig(line, year, value, source=Source.ESEF_XBRL, *, end=None, currency="EUR", reason=None):
    status = Status.OFFICIAL if value is not None else Status.MISSING
    return Fact("lei:X" if source == Source.ESEF_XBRL else "sec:1", line, year, end or f"{year}-12-31",
                source, status, value=None if value is None else Decimal(value), unit=currency,
                currency=currency, document=f"{source}-{year}", concept=f"ifrs-full:{line}",
                reason=reason or (None if value is not None else NOT_TAGGED))


def pad(line, year, source=Source.ESEF_XBRL):
    return fig(line, year, None, source, reason=NO_FILING_FOR_YEAR)


ESEF = [pad("revenue", 2019), fig("revenue", 2020, "1000"), fig("revenue", 2021, "1100"),
        pad("total_assets", 2019), fig("total_assets", 2020, "5000"), fig("total_assets", 2021, "5100")]
SEC = [fig("revenue", 2019, "900", Source.SEC_XBRL), fig("revenue", 2020, "1000.4", Source.SEC_XBRL),
       fig("revenue", 2021, "1150", Source.SEC_XBRL), fig("total_assets", 2019, "4900", Source.SEC_XBRL),
       fig("total_assets", 2020, "5000", Source.SEC_XBRL), fig("total_assets", 2021, "5100", Source.SEC_XBRL)]


def by(facts):
    return {(f.line_item, f.fiscal_year): f for f in facts}


def test_the_primary_years_are_cross_checked_line_by_line():
    merged, summary = merge(ESEF, SEC)
    m = by(merged)
    assert m[("revenue", 2020)].source == Source.ESEF_XBRL and m[("revenue", 2020)].value == 1000
    assert m[("revenue", 2020)].detail["cross_check"] == {"source": "sec_xbrl", "document": "sec_xbrl-2020",
                                                          "agrees": True}  # 1000.4 rounds to 1000
    assert summary["compared_years"] == [2020, 2021] and summary["agreed"] == 3


def test_a_disagreement_beyond_rounding_is_a_conflict_with_both_values():
    merged, summary = merge(ESEF, SEC)
    revenue = by(merged)[("revenue", 2021)]
    assert (revenue.status, revenue.value, revenue.reason) == (Status.CONFLICT, None, SOURCES_CONFLICT)
    assert [(a["source"], a["value"]) for a in revenue.detail["alternatives"]] == [
        ("esef_xbrl", "1100"), ("sec_xbrl", "1150")]
    assert summary["conflicts"] == [{"line_item": "revenue", "fiscal_year": 2021,
                                     "values": revenue.detail["alternatives"]}]


def test_a_year_only_the_cross_check_reports_is_taken_whole_with_its_own_source():
    merged, summary = merge(ESEF, SEC)
    m = by(merged)
    assert m[("revenue", 2019)].source == Source.SEC_XBRL and m[("revenue", 2019)].value == 900
    assert m[("total_assets", 2019)].value == 4900
    assert summary["cross_check_years"] == [2019] and summary["primary_years"] == [2020, 2021]


def test_the_cross_check_in_another_currency_is_never_mixed_in():
    gbp = [fig(f.line_item, f.fiscal_year, f.value, Source.SEC_XBRL, currency="GBP") for f in SEC]
    merged, summary = merge(ESEF, gbp)
    m = by(merged)
    assert m[("revenue", 2019)].reason == NO_FILING_FOR_YEAR  # left out, not converted
    assert m[("revenue", 2021)].status == Status.OFFICIAL  # not compared across currencies
    assert {e["why"] for e in summary["not_compared"]} >= {"another currency"}


def test_a_year_with_another_period_end_in_each_source_is_not_compared():
    shifted = [fig(f.line_item, f.fiscal_year, f.value, Source.SEC_XBRL, end=f"{f.fiscal_year}-12-28")
               for f in SEC]
    merged, summary = merge(ESEF, shifted)
    assert by(merged)[("revenue", 2021)].status == Status.OFFICIAL
    assert {"fiscal_year": 2021, "why": "another period end"} in summary["not_compared"]


def test_a_gap_of_the_primary_is_kept_never_filled_from_the_cross_check():
    esef = [*ESEF, fig("goodwill", 2020, None)]
    sec = [*SEC, fig("goodwill", 2020, "70", Source.SEC_XBRL)]
    merged, _ = merge(esef, sec)
    assert by(merged)[("goodwill", 2020)].reason == NOT_TAGGED


def test_without_a_cross_check_the_primary_is_read_as_it_is():
    merged, summary = merge(ESEF, [])
    assert merged == ESEF and summary["compared_years"] == [] and summary["cross_check_years"] == []


def test_the_years_are_paired_by_their_period_end_not_by_their_label():
    """A year to March is 2024 in an ESEF report (decision 0002) and may be 2025 at the SEC: the same
    period is the same year, and a year only the 20-F has takes the primary's label."""
    esef = [pad("revenue", 2022), fig("revenue", 2023, "1000", end="2024-03-31"),
            fig("revenue", 2024, "1100", end="2025-03-31")]
    sec = [fig("revenue", 2023, "900", Source.SEC_XBRL, end="2023-03-31"),
           fig("revenue", 2024, "1000", Source.SEC_XBRL, end="2024-03-31"),
           fig("revenue", 2025, "1100", Source.SEC_XBRL, end="2025-03-31")]
    merged, summary = merge(esef, sec)
    assert summary["compared_years"] == [2023, 2024] and summary["agreed"] == 2
    assert summary["not_compared"] == [] and summary["conflicts"] == []
    early = by(merged)[("revenue", 2022)]
    assert (early.source, early.value, early.period_end) == (Source.SEC_XBRL, 900, "2023-03-31")
    assert early.detail["fiscal_year_in_source"] == 2023 and summary["cross_check_years"] == [2022]
    assert len(merged) == len(esef)


def test_a_cross_check_year_the_primary_has_no_row_for_is_said_not_dropped_silently():
    no_2019 = [f for f in ESEF if f.fiscal_year != 2019]
    merged, summary = merge(no_2019, SEC)
    assert len(merged) == len(no_2019)
    assert summary["cross_check_years"] == []
    assert {"fiscal_year": 2019, "why": "the primary has no row for this year"} in summary["not_compared"]
    _, alone = merge([], SEC)
    assert [e["fiscal_year"] for e in alone["not_compared"]] == [2019, 2020, 2021]


def test_the_conflict_keeps_the_unit_and_currency():
    merged, _ = merge(ESEF, SEC)
    conflict = by(merged)[("revenue", 2021)]
    assert (conflict.unit, conflict.currency) == ("EUR", "EUR")


def test_two_cross_check_years_on_one_label_are_not_compared_and_the_primary_is_kept():
    esef = [pad("revenue", 2023), fig("revenue", 2024, "1000", end="2023-12-31")]
    sec = [fig("revenue", 2023, "1000", Source.SEC_XBRL, end="2023-12-31"),
           fig("revenue", 2024, "5", Source.SEC_XBRL, end="2023-12-31")]
    merged, summary = merge(esef, sec)
    assert merged == esef and summary["compared_years"] == [] and summary["conflicts"] == []
    assert {"fiscal_year": 2024, "why": "two cross-check years fall on one label"} in summary["not_compared"]


def test_a_gap_in_the_cross_check_meets_a_primary_value_without_a_verdict():
    sec = [*SEC[:1], fig("revenue", 2021, None, Source.SEC_XBRL), *SEC[3:]]
    merged, summary = merge(ESEF, sec)
    assert by(merged)[("revenue", 2021)].value == 1100 and summary["conflicts"] == []


def test_a_padding_row_of_the_cross_check_is_no_twin_and_not_compared_has_no_duplicates():
    esef = [fig("revenue", 2021, "1100")]
    sec = [pad("revenue", 2021, Source.SEC_XBRL), fig("total_assets", 2021, "5100", Source.SEC_XBRL)]
    merged, summary = merge(esef, sec)
    assert merged == esef and summary["compared_years"] == []
    gbp = [fig(f.line_item, f.fiscal_year, f.value, Source.SEC_XBRL, currency="GBP") for f in SEC]
    _, other = merge(ESEF, gbp)
    keys = [(e["fiscal_year"], e["why"]) for e in other["not_compared"]]
    assert len(keys) == len(set(keys)) and len(keys) == 3


def test_a_year_the_primary_has_only_as_a_comparative_is_taken_from_the_cross_checks_own_year():
    """The first ESEF report is FY2023; FY2022 is only its comparative. The 20-F reports FY2022 as its
    own year: the lines the comparative does not carry are not padded, they are the 20-F's."""
    esef = [fig("revenue", 2022, "700"), pad("capex_ppe", 2022),
            fig("revenue", 2023, "800"), fig("capex_ppe", 2023, "-60")]
    sec = [fig("revenue", 2022, "700", Source.SEC_XBRL), fig("capex_ppe", 2022, "-55", Source.SEC_XBRL),
           fig("revenue", 2023, "800", Source.SEC_XBRL), fig("capex_ppe", 2023, "-60", Source.SEC_XBRL)]
    merged, summary = merge(esef, sec, own_years={2023})
    m = by(merged)
    assert (m[("capex_ppe", 2022)].value, m[("capex_ppe", 2022)].source) == (-55, Source.SEC_XBRL)
    assert m[("capex_ppe", 2022)].reason is None
    assert m[("revenue", 2022)].value == 700 and 2022 in summary["compared_years"]
    assert 2022 in summary["cross_check_years"] and summary["agreed"] >= 2
    assert m[("capex_ppe", 2023)].source == Source.ESEF_XBRL
    assert len(merged) == len(esef)
    kept, _ = merge(esef, sec)  # without the own years, every year with a figure counts as own
    assert by(kept)[("capex_ppe", 2022)].reason == NO_FILING_FOR_YEAR


def test_a_comparative_that_disagrees_with_the_cross_checks_own_year_is_a_conflict():
    esef = [fig("revenue", 2022, "700"), fig("revenue", 2023, "800")]
    sec = [fig("revenue", 2022, "710", Source.SEC_XBRL), fig("revenue", 2023, "800", Source.SEC_XBRL)]
    merged, summary = merge(esef, sec, own_years={2023})
    assert by(merged)[("revenue", 2022)].status == Status.CONFLICT
    assert [c["fiscal_year"] for c in summary["conflicts"]] == [2022]


def test_a_comparative_year_with_another_period_end_or_currency_is_not_replaced():
    esef = [fig("revenue", 2022, "700"), pad("capex_ppe", 2022), fig("revenue", 2023, "800")]
    shifted = [fig("capex_ppe", 2022, "-55", Source.SEC_XBRL, end="2022-12-28"),
               fig("revenue", 2022, "700", Source.SEC_XBRL, end="2022-12-28")]
    merged, _ = merge(esef, shifted, own_years={2023})
    assert by(merged)[("capex_ppe", 2022)].reason == NO_FILING_FOR_YEAR
    usd = [fig("capex_ppe", 2022, "-55", Source.SEC_XBRL, currency="USD"),
           fig("revenue", 2022, "700", Source.SEC_XBRL, currency="USD")]
    merged, _ = merge(esef, usd, own_years={2023})
    assert by(merged)[("capex_ppe", 2022)].reason == NO_FILING_FOR_YEAR


def test_a_comparative_year_is_the_cross_checks_whole_even_where_it_has_a_gap():
    """A year is taken whole from one source, never line by line: the 20-F's gap stays a gap, with its
    own reason and source, and the ESEF comparative figure is not used in its place."""
    esef = [fig("revenue", 2022, "700"), fig("goodwill", 2022, "90"), fig("revenue", 2023, "800")]
    sec = [fig("revenue", 2022, None, Source.SEC_XBRL), fig("goodwill", 2022, "90", Source.SEC_XBRL),
           fig("revenue", 2023, "800", Source.SEC_XBRL)]
    merged, summary = merge(esef, sec, own_years={2023})
    gap = by(merged)[("revenue", 2022)]
    assert (gap.value, gap.source, gap.reason) == (None, Source.SEC_XBRL, NOT_TAGGED)
    assert by(merged)[("goodwill", 2022)].source == Source.SEC_XBRL
    assert 2022 in summary["cross_check_years"] and summary["conflicts"] == []
    assert summary["agreed"] == 2  # goodwill 2022 and revenue 2023; revenue 2022 has no 20-F value


def test_the_events_of_the_other_source_take_the_primarys_year_labels_by_period_end():
    esef = [fig("revenue", 2023, "1000", end="2024-03-31"), fig("revenue", 2024, "1100", end="2025-03-31")]
    sec = [fig("revenue", 2024, "1000", Source.SEC_XBRL, end="2024-03-31"),
           fig("revenue", 2025, "1100", Source.SEC_XBRL, end="2025-03-31")]
    event = {"id": "ifrs16", "first_fiscal_year": 2025, "period_end": "2025-03-31", "lines": []}
    assert [e["first_fiscal_year"] for e in relabel_events(esef, sec, [event])] == [2024]
    no_end = {"id": "ifrs16", "first_fiscal_year": 2025, "lines": []}  # no period end: the shift is used
    assert [e["first_fiscal_year"] for e in relabel_events(esef, sec, [no_end])] == [2024]
    assert event["first_fiscal_year"] == 2025  # the stored event is not changed
    odd = {"id": "ifrs16", "first_fiscal_year": 2099, "period_end": "2024-03-31", "lines": []}
    assert [e["first_fiscal_year"] for e in relabel_events(esef, sec, [odd])] == [2023]  # the end wins
