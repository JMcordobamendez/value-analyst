"""What a recorded figure says of itself wherever it is read: an absence is no zero, a figure of the parent
company says so, and a record without the qualifier its company now needs is not used."""

from __future__ import annotations

import tomllib
from dataclasses import replace
from decimal import Decimal

import printed_support
import pytest
from pdf_support import make_pdf
from printed_support import INCOME, measure, recording
from test_printed_cli import run, total, world  # noqa: F401  (the fixture)

from valor import printed, references, report
from valor.calc import Grid
from valor.interrogation import _listed
from valor.metrics import blocks, real_estate
from valor.realestate import Kind
from valor.store import Store

NONE_QUOTE = "Cargos regulatorios en ingresos 29,5"
GIVEN = {"value": "29.5", "scale": "millions", "page": 1}
BANK = Kind("bank", None, None, {}, None)
UNQUALIFIED = "record_without_qualifier:perimeter"
printed_tag = printed.FAIR_VALUE_TAG


@pytest.fixture
def record(tmp_path, monkeypatch):
    yield from recording(tmp_path, monkeypatch)


def entry(**changes):
    return {"id": 1, "measure": "total_debt", "fiscal_year": 2025, "value": "29500000", "effect": None,
            "currency": "EUR", "definition": None, "basis": None, "appraiser": None, "holders": None,
            "printed": [{"figure": "29.5", "page": 1, "scale": "millions"}], **changes}


ABSENCE = {"value": None, "effect": "absent", "currency": None,
           "printed": [{"figure": None, "page": 1, "scale": None}]}


def quoted(measure_id, cell):
    """The reference ``printed.<measure>`` of a run that holds that one record."""
    found = references.recorded_reference(measure_id, printed.catalogue()[measure_id], {"2025": cell}, "EUR")
    return found["values"]["2025"]


def cell_of(the_entry, kind=None):
    g = Grid([], kind=kind, printed={"2025": {the_entry["measure"]: the_entry}})
    return real_estate.recorded_figures(g, {"2025": {the_entry["measure"]: the_entry}}, [2025])[
        the_entry["measure"]]["2025"]


@pytest.mark.parametrize(("measure_id", "why"), [
    ("hybrid_coupon", "recorded_as_absent"), ("fair_value_change", "change_not_in_operating_result"),
    ("disposal_and_bargain_gains", "item_not_in_operating_result")])
def test_an_absence_is_never_quoted_as_a_zero(measure_id, why):
    the_entry = entry(measure=measure_id, **ABSENCE)
    cell = {"entry": the_entry, "value": "0", "mark": "P½", "checks": []}
    found = quoted(measure_id, cell)
    assert (found["value"], found["text"], found["reason"]) == (None, None, why)


def test_the_text_of_a_reference_says_its_qualifiers():
    the_entry = entry(qualifiers={"perimeter": "solo"})
    cell = {"entry": the_entry, "value": "29500000", "mark": "P½", "checks": []}
    assert quoted("total_debt", cell)["text"].endswith(" P½ (perímetro individual)")
    plain = {**cell, "entry": entry()}
    assert quoted("total_debt", plain)["text"].endswith(" P½")


def test_the_auditor_reads_that_there_is_none():
    listed = _listed({**entry(**ABSENCE), "label_es": "Cupón", "unit": "money"})
    assert "Cupón, no hay, ejercicio 2025" in listed


def test_an_absent_answer_takes_no_currency(record):
    with pytest.raises(printed.PrintedMeasureError, match="no --currency") as refused:
        record(measure(absent=True), [NONE_QUOTE], absent=True, page=1, currency="EUR")
    assert refused.value.code == "usage"


def none_takes_absent(monkeypatch):
    """On a copy: a measure taken out of the catalogue itself would come back at its end, out of order."""
    left = {m: d for m, d in printed.catalogue().items() if not d.absent}
    monkeypatch.setattr(printed, "catalogue", lambda: left)


def test_with_no_measure_that_takes_absent_the_message_says_so(record, monkeypatch):
    none_takes_absent(monkeypatch)
    with pytest.raises(printed.PrintedMeasureError, match="no measure of the catalogue takes --absent"):
        record(measure(), [INCOME], absent=True, page=1)


def test_a_measure_that_takes_absent_is_named(record, monkeypatch):
    none_takes_absent(monkeypatch)
    monkeypatch.setitem(printed.catalogue(), "other", measure("other", absent=True))
    with pytest.raises(printed.PrintedMeasureError, match="--absent is of other only"):
        record(measure(), [INCOME], absent=True, page=1)


def test_a_record_without_the_perimeter_is_no_figure_of_a_bank():
    old, new = entry(), entry(qualifiers={"perimeter": "group"})
    assert blocks.recorded(Grid([], kind=BANK, printed={"2025": {"total_debt": old}}), "total_debt", 2025,
                           "x").reason == UNQUALIFIED
    cell = cell_of(old, BANK)
    assert (cell["value"], cell["reason"], cell["checks"]) == (None, UNQUALIFIED, [])
    assert Decimal(cell_of(new, BANK)["value"]) == 29_500_000
    assert Decimal(cell_of(old)["value"]) == 29_500_000  # a general company needs none


@pytest.mark.parametrize("changes", [{}, ABSENCE, {"measure": "total_leases", "value": "0",
                                                   "at_most": "5000000"}])
def test_the_table_and_the_reference_say_a_record_of_a_bank_has_no_perimeter(changes):
    the_entry = entry(**changes)
    cell = cell_of(the_entry, BANK)
    notes = report.Notes()
    row = report._printed_row({"currency": "EUR"}, printed.catalogue()[the_entry["measure"]], "2025",
                              cell)(notes)
    assert row[2].startswith(report.NOT_USED)
    assert any("sin decir su perímetro" in text for text in notes.items), notes.items
    assert quoted(the_entry["measure"], cell)["reason"] == UNQUALIFIED


def test_the_command_hands_the_qualifiers_to_the_engine(world, monkeypatch):  # noqa: F811
    env, pdf = world
    monkeypatch.setitem(printed.catalogue(), "total_debt",
                        replace(printed.catalogue()["total_debt"], qualifiers=("perimeter",)))
    code, out = run(env, *total(pdf, "--perimeter", "group"))
    assert code == 0 and out["qualifiers"] == {"perimeter": "group"}, out


def candidate(env, kind):
    """The stored company as a candidate that waits for ``kind``."""
    s = Store(env["VALOR_DATA_DIR"] + "/valor.sqlite")
    company = s.company("MRL")
    waiting = Kind("general", None, {"kind": kind}, {}, None).as_dict()
    s.upsert_company(replace(company, detail={**company.detail, "kind": waiting}))
    s.close()


def test_a_candidate_bank_records_as_a_bank(world):  # noqa: F811
    env, pdf = world
    candidate(env, "bank")
    code, out = run(env, *total(pdf))
    assert code != 0 and out["error"] == "printed_measure_no_qualifier", out
    assert run(env, *total(pdf, "--perimeter", "group"))[0] == 0


def test_a_date_other_than_the_close_is_taken_where_the_measure_does_not_ask_for_the_close(record):
    made = record(measure(qualifiers=("as_of",)), [INCOME], qualifiers={"as_of": "2025-09-30"}, **GIVEN)
    assert made.qualifiers == {"as_of": "2025-09-30"}


def test_a_record_left_out_is_not_checked_against_the_tags():
    the_entry = entry(measure="fair_value_change", effect="raises")
    printed_of = {"2025": {"fair_value_change": the_entry}}
    raw = {"2025": {printed_tag: "-1"}}
    owner = Kind("property_owner", None, None, {}, None)
    for kind, checks in ((owner, ["tag_sign_differs", "tag_amount_differs"]), (BANK, [])):
        g = Grid([], kind=kind, printed=printed_of, raw=raw)
        cell = real_estate.recorded_figures(g, printed_of, [2025])["fair_value_change"]["2025"]
        assert cell["checks"] == checks


def said_of_a_minus(tmp_path, monkeypatch, form, **given):
    """The warning of a record of ``made_up`` whose figure is printed as ``form``, and the record."""
    line = f"Importe del ajuste {form} fin"
    monkeypatch.setattr(printed_support, "PAGE", printed_support.page_of((line,)))
    made = recording(tmp_path, monkeypatch)
    report_of: dict[str, str] = {}
    try:
        row = next(made)(measure(negative=True), [line], value="12", scale="millions", page=1,
                         report=report_of, **given)
    finally:
        made.close()
    return report_of.get("minus"), row


@pytest.mark.parametrize("form", ["- 12", "\u2013 12", "12-", "(EUR 12)", "(12 millones)", "- EUR 12"])
def test_a_minus_taken_as_none_is_recorded_as_before_and_warned(tmp_path, monkeypatch, form):
    said, row = said_of_a_minus(tmp_path, monkeypatch, form)
    assert row.value == Decimal(12_000_000) and "minus" in said and "12" in said
    assert "minus" not in row.as_entry()


@pytest.mark.parametrize(("form", "given"), [("12", {}), ("12 - neto", {}), ("(12)", {"negative": True}),
                                             ("- 12", {"negative": True})])
def test_a_figure_with_no_minus_to_check_is_not_warned(tmp_path, monkeypatch, form, given):
    assert said_of_a_minus(tmp_path, monkeypatch, form, **given)[0] is None


def test_the_answer_of_the_command_carries_the_warning_of_the_minus(world, tmp_path):  # noqa: F811
    env, _ = world
    quote = "Deuda financiera total - 12 millones"
    pdf = make_pdf(tmp_path / "menos.pdf", [printed_support.page_of((quote,))])
    code, out = run(env, "printed-measure", "MRL", "--measure", "total_debt", "--fiscal-year", "2025",
                    "--value", "12", "--scale", "millions", "--pdf", str(pdf), "--page", "1", "--quote",
                    quote, "--reason", "the total")
    assert code == 0 and out["value"] == "12000000", out
    said, = out["warnings"]
    assert "minus" in said and "minus" not in out


def test_the_command_takes_the_sign_typed_with_a_part(world, tmp_path, monkeypatch):  # noqa: F811
    env, _ = world
    quote = "Cobertura bruta 30 millones y ajuste - 12 millones"
    pdf = make_pdf(tmp_path / "signo.pdf", [printed_support.page_of((quote,))])
    monkeypatch.setitem(printed.catalogue(), "made_up", measure(signed_parts=True))
    code, out = run(env, "printed-measure", "MRL", "--measure", "made_up", "--fiscal-year", "2025",
                    "--part=+30@1:millions", "--part=-12@1:millions", "--pdf", str(pdf), "--quote", quote,
                    "--reason", "the hedge")
    assert code == 0 and out["value"] == "18000000", out


def test_the_brackets_of_an_item_that_lowers_are_no_minus_to_check(tmp_path, monkeypatch):
    line = "Importe del ajuste (12) millones"
    monkeypatch.setattr(printed_support, "PAGE", printed_support.page_of((line,)))
    made = recording(tmp_path, monkeypatch)
    report_of: dict[str, str] = {}
    next(made)(replace(measure(), effect=True), [line], value="12", scale="millions", page=1,
               effect="lowers", report=report_of)
    made.close()
    assert "minus" not in report_of


def test_the_catalogue_keeps_its_order_after_these_tests():
    """``none_takes_absent`` ran above: the groups of the catalogue are read in its order."""
    ids = [m for m, d in printed.catalogue().items() if d.absent]
    data = tomllib.loads(printed.CATALOGUE.read_text(encoding="utf-8"))["measure"]
    assert ids == [row["id"] for row in data if row.get("absent")]
