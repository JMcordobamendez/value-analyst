"""The candidates file: one per report, checked for shape before anything reads a number."""

import copy
import json

import pytest

from valor.pdf.candidates import Candidate, CandidateError, CandidateFile, ReportHeader, load

SHA = "a" * 64


def base() -> dict:
    return {
        "format": "valor-pdf-candidates/1",
        "company": {"name": "Nestle", "isin": "CH0038863350", "standard": "ifrs-full",
                    "currency": "CHF", "country": "CH", "ticker": "NESN"},
        "report": {
            "file": "nestle-2024.pdf", "sha256": SHA, "url": None, "kind": "annual",
            "fiscal_year": 2024, "period_start": "2024-01-01", "period_end": "2024-12-31",
            "months": 12,
            "comparative": {"period_start": "2023-01-01", "period_end": "2023-12-31"},
            "language": "en", "decimal": ".", "thousands": " ", "negative": "parentheses",
            "carve_out": False, "published": "2025-02-13",
            "statements": {"income": {"printed_page": 58, "pdf_page": 60}},
        },
        "candidates": [
            {"id": "c1", "statement": "income", "label": "Sales", "printed": "91 354",
             "column": "current", "year": 2024, "page": 60, "scale": "millions",
             "currency": "CHF"},
            {"id": "c2", "statement": "income", "label": "Sales", "printed": "93 000",
             "column": "comparative", "year": 2023, "page": 60, "scale": "millions",
             "currency": "CHF", "table": "income", "role": "total", "in_total": -1,
             "restatement_page": 61, "derived": False},
        ],
    }


def write(tmp_path, doc) -> "Path":  # noqa: F821
    path = tmp_path / "cand.json"
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def refused(tmp_path, doc, code):
    with pytest.raises(CandidateError) as raised:
        load(write(tmp_path, doc))
    assert raised.value.code == code, raised.value
    return str(raised.value)


def test_a_well_formed_file_loads_with_its_report_and_candidates(tmp_path):
    got = load(write(tmp_path, base()))
    assert isinstance(got, CandidateFile)
    assert got.company["isin"] == "CH0038863350"
    report = got.report
    assert isinstance(report, ReportHeader)
    assert (report.file, report.sha256, report.kind, report.fiscal_year) == (
        "nestle-2024.pdf", SHA, "annual", 2024)
    assert (report.period_start.isoformat(), report.period_end.isoformat()) == (
        "2024-01-01", "2024-12-31")
    assert report.months == 12
    assert report.comparative_start.isoformat() == "2023-01-01"
    assert report.comparative_end.isoformat() == "2023-12-31"
    assert (report.decimal, report.thousands, report.negative) == (".", " ", "parentheses")
    assert report.published.isoformat() == "2025-02-13"
    assert report.statements["income"].printed_page == 58
    assert report.statements["income"].pdf_page == 60
    assert report.scale_note_page is None and report.currency_change_page is None
    first, second = got.candidates
    assert isinstance(first, Candidate)
    assert (first.id, first.statement, first.label, first.printed) == (
        "c1", "income", "Sales", "91 354")
    assert (first.column, first.year, first.page, first.scale, first.currency) == (
        "current", 2024, 60, "millions", "CHF")
    assert (second.table, second.role, second.in_total, second.restatement_page) == (
        "income", "total", -1, 61)
    assert first.derived is False
    with pytest.raises(AttributeError):
        first.label = "x"  # type: ignore[misc]


def test_a_wrong_format_marker_is_refused(tmp_path):
    doc = base()
    doc["format"] = "valor-pdf-candidates/2"
    refused(tmp_path, doc, "candidates_format")
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    with pytest.raises(CandidateError) as raised:
        load(path)
    assert raised.value.code == "candidates_format"
    with pytest.raises(CandidateError) as raised:
        load(tmp_path / "missing.json")
    assert raised.value.code == "candidates_format"


def test_a_missing_field_names_the_candidate_and_the_field(tmp_path):
    doc = base()
    doc["candidates"].append({"id": "c3", "statement": "income", "label": "x",
                              "column": "current", "year": 2024, "page": 60,
                              "scale": "millions", "currency": "CHF"})
    message = refused(tmp_path, doc, "candidates_shape")
    assert "c3" in message and "printed" in message


@pytest.mark.parametrize("field, value", [
    ("statement", "equity"), ("column", "previous"), ("scale", "dozens"), ("year", "2024"),
    ("page", 0), ("page", True), ("role", "sub"), ("table", 5), ("derived", "no"),
    ("restatement_page", "61"), ("printed", ""), ("label", ""), ("currency", ""),
])
def test_a_candidate_field_of_the_wrong_kind_is_refused(tmp_path, field, value):
    doc = base()
    doc["candidates"][0][field] = value
    message = refused(tmp_path, doc, "candidates_shape")
    assert "c1" in message and field in message


def test_a_duplicate_candidate_id_is_refused(tmp_path):
    doc = base()
    doc["candidates"][1]["id"] = "c1"
    assert "c1" in refused(tmp_path, doc, "candidates_duplicate_id")


def test_a_derived_candidate_is_refused(tmp_path):
    doc = base()
    doc["candidates"][1]["derived"] = True
    message = refused(tmp_path, doc, "candidates_derived")
    assert "c2" in message and "derived: true" in message


def test_an_interim_report_must_say_3_6_9_or_12_months(tmp_path):
    ends = {3: "2024-03-31", 6: "2024-06-30", 9: "2024-09-30", 12: "2024-12-31"}
    for months in (3, 6, 9, 12):
        doc = base()
        doc["report"]["kind"] = "interim"
        doc["report"]["months"] = months
        doc["report"]["period_end"] = ends[months]
        doc["report"]["comparative"]["period_end"] = ends[months].replace("2024", "2023")  # the same period
        assert load(write(tmp_path, doc)).report.months == months
    wrong = {1: "2024-01-31", 5: "2024-05-31", 13: "2025-01-31"}  # dates that agree with the months
    for months, end in wrong.items():
        doc = base()
        doc["report"]["kind"] = "interim"
        doc["report"]["months"] = months
        doc["report"]["period_end"] = end
        assert "3, 6, 9 or 12" in refused(tmp_path, doc, "candidates_months"), months


def test_a_current_column_must_be_the_reports_year_and_a_comparative_the_one_before(tmp_path):
    doc = base()
    doc["candidates"][0]["year"] = 2023
    assert "c1" in refused(tmp_path, doc, "candidates_year")
    doc = base()
    doc["candidates"][1]["year"] = 2022
    assert "c2" in refused(tmp_path, doc, "candidates_year")
    doc = base()
    doc["candidates"][1]["year"] = 2024
    refused(tmp_path, doc, "candidates_year")


def test_in_total_is_plus_or_minus_one_and_defaults_to_plus_one(tmp_path):
    assert load(write(tmp_path, base())).candidates[0].in_total == 1
    for bad in (0, 2, "1", 1.0, True):
        doc = base()
        doc["candidates"][0]["in_total"] = bad
        assert "in_total" in refused(tmp_path, doc, "candidates_shape"), bad


def test_the_report_must_carry_the_sha256_of_its_pdf(tmp_path):
    doc = base()
    del doc["report"]["sha256"]
    assert "sha256" in refused(tmp_path, doc, "candidates_shape")
    for bad in ("abc", "G" * 64, "A" * 64, 5):
        doc = base()
        doc["report"]["sha256"] = bad
        assert "sha256" in refused(tmp_path, doc, "candidates_shape"), bad


def test_the_report_must_carry_period_start_and_the_dates_of_its_comparative(tmp_path):
    doc = base()
    del doc["report"]["period_start"]
    assert "period_start" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    del doc["report"]["comparative"]
    assert "comparative" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    del doc["report"]["comparative"]["period_end"]
    assert "period_end" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    doc["report"]["period_start"] = "01/01/2024"
    assert "period_start" in refused(tmp_path, doc, "candidates_shape")


def test_balance_comparative_end_is_optional_and_a_date_when_given(tmp_path):
    assert load(write(tmp_path, base())).report.balance_comparative_end is None
    doc = base()
    doc["report"]["balance_comparative_end"] = "2023-12-31"
    assert load(write(tmp_path, doc)).report.balance_comparative_end.isoformat() == "2023-12-31"
    doc["report"]["balance_comparative_end"] = "end of 2023"
    assert "balance_comparative_end" in refused(tmp_path, doc, "candidates_shape")


def test_net_change_includes_fx_is_a_boolean_that_defaults_to_the_form_of_the_spec(tmp_path):
    assert load(write(tmp_path, base())).report.net_change_includes_fx is False
    doc = base()
    doc["report"]["net_change_includes_fx"] = True
    assert load(write(tmp_path, doc)).report.net_change_includes_fx is True
    doc["report"]["net_change_includes_fx"] = "yes"
    assert "net_change_includes_fx" in refused(tmp_path, doc, "candidates_shape")


@pytest.mark.parametrize("field, value", [
    ("kind", "quarterly"), ("decimal", ";"), ("negative", "red"), ("thousands", ""),
    ("fiscal_year", "2024"), ("months", 0), ("carve_out", "no"), ("file", ""),
    ("published", "yesterday"),
])
def test_a_report_field_of_the_wrong_kind_is_refused(tmp_path, field, value):
    doc = base()
    doc["report"][field] = value
    assert field in refused(tmp_path, doc, "candidates_shape")


def test_the_statements_carry_both_page_numbers(tmp_path):
    doc = base()
    doc["report"]["statements"]["income"] = {"printed_page": 58}
    assert "pdf_page" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    doc["report"]["statements"]["equity"] = {"printed_page": 1, "pdf_page": 2}
    assert "equity" in refused(tmp_path, doc, "candidates_shape")


def test_the_loader_does_not_touch_the_file_it_reads(tmp_path):
    doc = base()
    before = copy.deepcopy(doc)
    path = write(tmp_path, doc)
    load(path)
    assert json.loads(path.read_text(encoding="utf-8")) == before


def test_a_thousands_separator_must_be_one_the_reader_knows_and_not_the_decimal_mark(tmp_path):
    doc = base()
    doc["report"]["decimal"], doc["report"]["thousands"] = ",", ","
    assert "thousands" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    doc["report"]["thousands"] = "5"
    assert "thousands" in refused(tmp_path, doc, "candidates_shape")
    doc["report"]["thousands"] = ""
    assert "thousands" in refused(tmp_path, doc, "candidates_shape")
    for spelt, kept in (("\u00a0", " "), ("\u2009", " "), ("\u202f", " "), ("\u2019", "'"),
                        (".", "."), ("'", "'")):
        doc = base()
        doc["report"]["thousands"] = spelt
        doc["report"]["decimal"] = "," if spelt == "." else "."
        assert load(write(tmp_path, doc)).report.thousands == kept, repr(spelt)


def test_the_months_must_be_the_months_the_dates_span(tmp_path):
    doc = base()
    doc["report"]["months"] = 6  # an annual that says 6 months
    refused(tmp_path, doc, "candidates_months")
    doc = base()  # a 52-week year is 12 months
    doc["report"]["period_start"], doc["report"]["period_end"] = "2024-01-01", "2024-12-29"
    assert load(write(tmp_path, doc)).report.months == 12
    doc = base()  # a transition year of 15 months is real: it loads when it says so
    doc["report"]["period_start"] = "2023-10-01"
    doc["report"]["comparative"] = {"period_start": "2022-10-01", "period_end": "2023-09-30"}
    doc["report"]["months"] = 15
    assert load(write(tmp_path, doc)).report.months == 15


def test_a_period_must_start_before_it_ends_and_the_comparative_before_the_period(tmp_path):
    doc = base()
    doc["report"]["period_start"] = "2025-01-01"
    refused(tmp_path, doc, "candidates_months")
    doc = base()
    doc["report"]["comparative"] = {"period_start": "2023-12-31", "period_end": "2023-01-01"}
    refused(tmp_path, doc, "candidates_months")
    doc = base()
    doc["report"]["comparative"] = {"period_start": "2023-06-01", "period_end": "2024-05-31"}
    refused(tmp_path, doc, "candidates_months")


def test_the_company_carries_its_six_keys_as_text(tmp_path):
    for key in ("name", "isin", "standard", "currency", "country", "ticker"):
        doc = base()
        del doc["company"][key]
        assert key in refused(tmp_path, doc, "candidates_shape")
        doc = base()
        doc["company"][key] = ""
        assert key in refused(tmp_path, doc, "candidates_shape")


def test_a_candidate_must_belong_to_a_statement_the_report_lists(tmp_path):
    doc = base()
    doc["candidates"][0]["statement"] = "balance"
    message = refused(tmp_path, doc, "candidates_shape")
    assert "c1" in message and "statement" in message


def test_table_and_role_come_together(tmp_path):
    for field in ("table", "role"):
        doc = base()
        del doc["candidates"][1][field]
        assert "c2" in refused(tmp_path, doc, "candidates_shape")


def test_a_file_with_no_candidates_or_no_statements_is_refused(tmp_path):
    doc = base()
    doc["candidates"] = []
    assert "candidates" in refused(tmp_path, doc, "candidates_shape")
    doc = base()
    doc["report"]["statements"] = {}
    assert "statements" in refused(tmp_path, doc, "candidates_shape")


def test_a_currency_is_three_capital_letters(tmp_path):
    for bad in ("chf", "CHFF", "C1F", "Fr."):
        doc = base()
        doc["candidates"][0]["currency"] = bad
        assert "currency" in refused(tmp_path, doc, "candidates_shape"), bad


def test_json_nested_too_deep_is_a_format_error_not_a_crash(tmp_path):
    path = tmp_path / "deep.json"
    path.write_text("[" * 100000 + "]" * 100000, encoding="utf-8")
    with pytest.raises(CandidateError) as raised:
        load(path)
    assert raised.value.code == "candidates_format"


def test_a_thousands_value_that_only_contains_a_known_separator_is_refused(tmp_path):
    for bad in ("", "  ", "\u00a0\u2009", ",,", " ,"):
        doc = base()
        doc["report"]["thousands"] = bad
        assert "thousands" in refused(tmp_path, doc, "candidates_shape"), repr(bad)


def test_the_company_currency_is_three_capital_letters(tmp_path):
    for bad in ("chf", "CHFF", "Fr."):
        doc = base()
        doc["company"]["currency"] = bad
        assert "currency" in refused(tmp_path, doc, "candidates_shape"), bad


# ---- the dates of a report (final review, findings 1 and 5): the engine's label, the comparative bound


def report_of(doc, **fields) -> dict:
    """``doc`` with ``fields`` of its report set, the comparative as ``(start, end)``, and the years of its
    candidates moved to ``fiscal_year`` (current) and the year before (comparative)."""
    doc = copy.deepcopy(doc)
    comparative = fields.pop("comparative", None)
    doc["report"].update(fields)
    if comparative is not None:
        doc["report"]["comparative"] = {"period_start": comparative[0], "period_end": comparative[1]}
    year = doc["report"]["fiscal_year"]
    for cand in doc["candidates"]:
        cand["year"] = year if cand["column"] == "current" else year - 1
    return doc


MARCH = {"period_start": "2019-04-01", "period_end": "2020-03-31",
         "comparative": ("2018-04-01", "2019-03-31")}
JANUARY = {"period_start": "2018-02-01", "period_end": "2019-01-31",
           "comparative": ("2017-02-01", "2018-01-31")}


def test_the_fiscal_year_is_the_engines_label_of_the_period_end_whatever_the_page_prints(tmp_path):
    """Decision 0002: the year of the period end, less one when it ends in January to March. A report
    declared one year off would store another year's figures under its label."""
    for fiscal_year in (2023, 2025):  # a December close is its own year, never the one before or after
        message = refused(tmp_path, report_of(base(), fiscal_year=fiscal_year), "candidates_invalid")
        assert "2024" in message and "fiscal_year" in message, message
    # a March close: «Annual Report 2020» ends on 31 March 2020, which the engine labels 2019
    assert load(write(tmp_path, report_of(base(), fiscal_year=2019, **MARCH))).report.fiscal_year == 2019
    message = refused(tmp_path, report_of(base(), fiscal_year=2020, **MARCH), "candidates_invalid")
    assert "2019" in message, message
    # a January close (Inditex): the year that ends on 31 January 2019 is 2018
    assert load(write(tmp_path, report_of(base(), fiscal_year=2018, **JANUARY))).report.fiscal_year == 2018
    refused(tmp_path, report_of(base(), fiscal_year=2019, **JANUARY), "candidates_invalid")


def test_the_comparative_must_be_the_engines_label_of_the_year_before(tmp_path):
    """The comparative column is labelled the year before the report's: its end must carry that label. A
    52-week year that closes on 1 April is labelled as the year that closes on 30 March after it (decision
    0002): the two would be one year, so the file is refused (the ESEF engine labels them so too)."""
    doc = report_of(base(), fiscal_year=2023, period_start="2023-04-02", period_end="2024-03-30", months=12,
                    comparative=("2022-04-03", "2023-04-01"))
    message = refused(tmp_path, doc, "candidates_invalid")
    assert "comparative" in message and "2022" in message, message
    # and the other way: a 53-week year to 2 April 2025 is 2025, its comparative to 28 March 2024 is 2023
    doc = report_of(base(), fiscal_year=2025, period_start="2024-03-29", period_end="2025-04-02",
                    comparative=("2023-03-30", "2024-03-28"))
    message = refused(tmp_path, doc, "candidates_invalid")
    assert "fiscal year 2023, not 2024" in message, message


def test_an_annual_comparative_ends_the_day_before_the_period_starts(tmp_path):
    for start, end in (("2021-01-01", "2021-12-31"),   # a year off: 2021 would be stored as 2023
                       ("2022-12-20", "2023-12-19")):  # twelve days short of the period
        doc = report_of(base(), comparative=(start, end))
        assert "comparative" in refused(tmp_path, doc, "candidates_invalid"), (start, end)
    for start, end in (("2023-01-01", "2023-12-31"), ("2023-01-02", "2023-12-25")):  # within a week
        assert load(write(tmp_path, report_of(base(), comparative=(start, end)))).report.months == 12


def test_a_comparative_covers_as_many_months_as_the_report(tmp_path):
    doc = report_of(base(), comparative=("2023-07-01", "2023-12-31"))  # six months beside a year
    assert "months" in refused(tmp_path, doc, "candidates_invalid")
    doc = report_of(base(), kind="interim", months=6, period_end="2024-06-30",
                    comparative=("2023-01-01", "2023-12-31"))  # a half-year beside a year
    assert "months" in refused(tmp_path, doc, "candidates_invalid")
    # a transition year (the ruling of Task 3) is a short or a long year beside a whole one
    doc = report_of(base(), period_start="2023-10-01", months=15, comparative=("2022-10-01", "2023-09-30"))
    assert load(write(tmp_path, doc)).report.months == 15
    doc = report_of(base(), period_start="2023-10-01", months=15, comparative=("2023-04-01", "2023-09-30"))
    refused(tmp_path, doc, "candidates_invalid")


def test_an_annual_balance_comparative_end_is_within_a_week_of_the_comparative_end(tmp_path):
    for bad in ("2022-12-31", "2023-06-30", "2024-12-31"):
        doc = report_of(base(), balance_comparative_end=bad)
        assert "balance_comparative_end" in refused(tmp_path, doc, "candidates_invalid"), bad
    for good in ("2023-12-31", "2023-12-28"):
        doc = report_of(base(), balance_comparative_end=good)
        assert load(write(tmp_path, doc)).report.balance_comparative_end.isoformat() == good


def test_an_interim_is_labelled_as_the_engine_labels_one(tmp_path):
    """The fiscal year of the annual close at or after the interim (``interim._fiscal_year``): a first
    quarter to March of a December year is that year, of a March year the year before it."""
    quarter = {"kind": "interim", "months": 3, "period_start": "2024-01-01", "period_end": "2024-03-31",
               "comparative": ("2023-01-01", "2023-03-31")}
    for year in (2023, 2024):
        loaded = load(write(tmp_path, report_of(base(), fiscal_year=year, **quarter)))
        assert loaded.report.fiscal_year == year
    for year in (2022, 2025):
        refused(tmp_path, report_of(base(), fiscal_year=year, **quarter), "candidates_invalid")


def test_an_interim_comparative_is_the_same_period_of_the_year_before(tmp_path):
    """The plan's interim rule (Task 9, check 2): an interim's comparative column is the same period of
    the year before; its balance sheet is compared with the year end that falls between the two."""
    half = {"kind": "interim", "months": 6, "period_start": "2024-01-01", "period_end": "2024-06-30"}
    doc = report_of(base(), **half, comparative=("2023-01-01", "2023-06-30"),
                    balance_comparative_end="2023-12-31")
    assert load(write(tmp_path, doc)).report.balance_comparative_end.isoformat() == "2023-12-31"
    doc = report_of(base(), **half, comparative=("2022-01-01", "2022-06-30"))  # two years before
    refused(tmp_path, doc, "candidates_invalid")
    doc = report_of(base(), **half, comparative=("2023-07-01", "2023-12-31"))  # the half right before
    refused(tmp_path, doc, "candidates_invalid")
    for bad in ("2022-12-31", "2023-06-29", "2024-06-30"):  # a year end outside the two periods
        doc = report_of(base(), **half, comparative=("2023-01-01", "2023-06-30"), balance_comparative_end=bad)
        assert "balance_comparative_end" in refused(tmp_path, doc, "candidates_invalid"), bad


def test_a_statement_may_cite_an_f_page_of_a_prospectus(tmp_path):
    doc = base()
    doc["report"]["statements"]["income"] = {"printed_page": "F‑3", "pdf_page": 60}
    assert load(write(tmp_path, doc)).report.statements["income"].printed_page == "F-3"


@pytest.mark.parametrize("bad", ["12", "F-", "F3", "G-3", "F-0x", "f-12", "F-0", "", 0, -1, True, 1.5, None])
def test_a_printed_page_that_is_neither_a_number_nor_an_f_page_is_refused(tmp_path, bad):
    doc = base()
    doc["report"]["statements"]["income"] = {"printed_page": bad, "pdf_page": 60}
    assert "printed_page" in refused(tmp_path, doc, "candidates_shape")
