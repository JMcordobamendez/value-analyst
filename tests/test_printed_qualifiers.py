"""The qualifiers of a printed figure: compulsory where the catalogue or the kind says so, and printed."""

from __future__ import annotations

import pytest
from printed_support import INCOME, measure, recording

from valor import printed
from valor.interrogation import _listed
from valor.report import Notes, _printed_row

GIVEN = {"value": "29.5", "scale": "millions", "page": 1}
SOLVENCY = {"qualifiers": ("perimeter", "as_of"), "optional_qualifiers": ("excludes",), "solo": True,
            "as_of_close": True}


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


def refused(record, definition, **given):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        record(definition, [INCOME], **GIVEN, **given)
    return caught.value.code, str(caught.value)


def test_a_bank_says_the_perimeter_of_every_figure(record):
    code, message = refused(record, measure(), kind="bank")
    assert (code, message) == ("printed_measure_no_qualifier", "made_up needs --perimeter group|solo")
    made = record(measure(), [INCOME], kind="bank", qualifiers={"perimeter": "group"}, **GIVEN)
    assert made.as_entry()["qualifiers"] == {"perimeter": "group"}
    assert printed.qualifiers_es({**made.as_entry(), "measure": "total_debt"}) == "perímetro del grupo"


def test_a_figure_of_the_parent_company_is_not_a_banks(record):
    code, _ = refused(record, measure(), kind="bank", qualifiers={"perimeter": "solo"})
    assert code == "perimeter_not_group"


def test_a_general_company_takes_no_perimeter(record):
    code, message = refused(record, measure(), qualifiers={"perimeter": "group"})
    assert (code, message) == ("usage", "--perimeter is not of made_up")


def test_a_record_without_qualifiers_says_nothing_of_them(record):
    assert "qualifiers" not in record(measure(), [INCOME], **GIVEN).as_entry()


def test_the_qualifiers_of_a_measure_are_kept_in_the_order_they_are_printed(record):
    made = record(measure(**SOLVENCY), [INCOME], **GIVEN,
                  qualifiers={"excludes": "  las  filiales ", "as_of": "2025-12-31", "perimeter": "solo"})
    assert list(made.as_entry()["qualifiers"].items()) == [
        ("perimeter", "solo"), ("as_of", "2025-12-31"), ("excludes", "las filiales")]
    assert printed.qualifiers_es({**made.as_entry(), "measure": "total_debt"}) == (
        "perímetro individual; a 2025-12-31; excluye: las filiales")


@pytest.mark.parametrize(("given", "code", "part"), [
    ({"perimeter": "solo"}, "printed_measure_no_qualifier", "--as-of <date>"),
    ({"perimeter": "both", "as_of": "2025-12-31"}, "usage", "one of group, solo"),
    ({"perimeter": "solo", "as_of": "31-12-2025"}, "usage", "YYYY-MM-DD"),
    ({"perimeter": "solo", "as_of": "20251231"}, "usage", "YYYY-MM-DD"),
    ({"perimeter": "solo", "as_of": "2025-09-30"}, "printed_measure_as_of_not_close", "2025-12-31"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "x" * 201}, "usage", "200 at most"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "a\nb"}, "usage", "one line"),
    ({"perimeter": "solo", "as_of": "2025-12-31", "excludes": "  "}, "usage", "is empty")])
def test_a_qualifier_that_cannot_be_is_refused(record, given, code, part):
    found, message = refused(record, measure(**SOLVENCY), qualifiers=given)
    assert found == code and part in message, message


def test_the_table_of_a_figure_footnotes_its_qualifiers():
    entry = {"measure": "total_debt", "effect": None, "definition": None, "basis": None, "appraiser": None,
             "holders": None, "printed": [{"figure": "1", "page": 1, "scale": "millions"}],
             "qualifiers": {"perimeter": "group"}}
    cell = {"entry": entry, "value": "1000000", "mark": "P", "checks": []}
    notes = Notes()
    row = _printed_row({"currency": "EUR"}, printed.catalogue()["total_debt"], "2025", cell)(notes)
    assert row[2].endswith("[1]") and notes.items == ["perímetro del grupo"], (row, notes.items)


def test_the_command_has_an_option_for_each_qualifier():
    from valor.cli import build_parser

    args = build_parser().parse_args(["printed-measure", "X", "--perimeter", "group", "--as-of",
                                      "2025-12-31", "--excludes", "y"])
    assert (args.perimeter, args.as_of, args.excludes) == ("group", "2025-12-31", "y")


def test_a_store_keeps_no_qualifiers_column_text_for_a_record_without_them(record):
    made = record(measure(), [INCOME], **GIVEN)
    assert made.qualifiers is None


def test_the_judge_of_a_record_reads_its_qualifiers():
    entry = {"id": 3, "measure": "total_debt", "label_es": "Deuda", "unit": "money", "value": "1", "currency":
             "EUR", "fiscal_year": 2025, "printed": [{"page": 4}], "qualifiers": {"perimeter": "group"}}
    assert _listed(entry) == "id 3: Deuda, 1 EUR, ejercicio 2025, perímetro del grupo, PDF p. 4"
    del entry["qualifiers"]
    assert _listed(entry) == "id 3: Deuda, 1 EUR, ejercicio 2025, PDF p. 4"
