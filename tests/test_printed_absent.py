"""``--absent``: "there is none" as an answer, apart from the effect of an item on the result."""

from __future__ import annotations

from dataclasses import replace

import pytest
from printed_support import INCOME, measure, recording

from valor import cli, printed, report
from valor.calc import signed

NONE = "Cargos regulatorios en ingresos 29,5"


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


def test_an_absent_figure_is_stored_with_its_page_and_counts_as_zero(record):
    made = record(measure(absent=True), [NONE], absent=True, page=1)
    entry = made.as_entry()
    assert (entry["value"], entry["effect"], entry["currency"]) == (None, "absent", None)
    assert entry["printed"] == [{"figure": None, "page": 1, "scale": None}]
    assert signed(entry) == 0


def test_a_measure_with_an_effect_takes_either_word(record):
    definition = replace(measure(absent=True), effect=True)
    assert record(definition, [NONE], absent=True, effect="absent", page=1).effect == "absent"


@pytest.mark.parametrize(("definition", "given", "message"), [
    (measure(), {"absent": True, "page": 1}, "--absent is of hybrid_coupon, insurance_liabilities"),
    (replace(measure(absent=True), effect=True), {"absent": True, "effect": "raises", "page": 1},
     "no --effect raises"),
    (measure(absent=True), {"absent": True}, "takes --page and a passage"),
    (measure(absent=True), {"absent": True, "page": 1, "value": "29.5", "scale": "millions"}, "no figure"),
    (measure(absent=True), {"effect": "absent", "page": 1}, "has not")])
def test_an_absent_answer_that_cannot_be_is_refused(record, definition, given, message):
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(definition, [INCOME], **given)
    assert refused.value.code == "usage" and message in str(refused.value), str(refused.value)


def test_an_absent_year_takes_no_figure_until_it_is_removed(record):
    record(measure(absent=True), [NONE], absent=True, page=1)
    with pytest.raises(printed.PrintedMeasureError) as refused:
        record(measure(absent=True), [INCOME], value="29.5", scale="millions", page=1)
    assert refused.value.code == "printed_measure_exists"


def test_an_absent_answer_is_of_no_side_of_zero(record):
    with pytest.raises(printed.PrintedMeasureError, match="no --negative") as refused:
        record(measure(absent=True, negative=True), [NONE], absent=True, page=1, negative=True)
    assert refused.value.code == "usage"


def test_the_command_records_an_absent_answer():
    args = cli.build_parser().parse_args(["printed-measure", "X", "--measure", "x", "--absent"])
    assert args.absent is True and "absent" in cli.PRINTED_OPTIONS


def test_the_report_says_there_is_none(record):
    definition = measure(absent=True)
    made = record(definition, [NONE], absent=True, page=1)
    cell = {"entry": made.as_entry(), "mark": "[C]", "value": None, "checks": []}
    row = report._printed_row({"currency": "EUR"}, definition, "2025", cell)(None)
    assert row[2] == f"{report.ABSENT} [C]" and row[3] == report.NO_VALUE
