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
