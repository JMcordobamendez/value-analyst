"""What ``valor printed-measure`` takes that only a bank's figures need: levies are charges whatever sign
they are printed with, a place with no amount of its own is named, and the table says each place in words."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor import printed, report
from valor.model import Fact, Source, Status
from valor.notecheck import check_note
from valor.notes import render_note
from valor.references import recorded_reference
from valor.store import Company, Store

LEI = "lei:959800TEST0000000000"
FUND = "Contribution to the guarantee fund (4,335)"
LEVY = "Temporary levy on the margin 95,001"
NAMED = "The deposit tax is inside other operating expenses"
COUNTED = "Levies are the fund contribution, the temporary levy and the deposit tax"
ELSEWHERE = "The accounts of the year were drawn up by the board and audited"
PAGES = [Page(title="Note 40", years=None, note="Invented.",
              rows=(("Contribution to the guarantee fund", "(4,335)", None),
                    ("Temporary levy on the margin", "95,001", None), (NAMED, None, None),
                    (COUNTED, None, None), (ELSEWHERE, None, None))),
         Page(title="Note 41", years=None, note="Invented.",
              rows=(("Other operating expenses of the year hold several taxes and levies", None, None),
                    ("that the bank does not split in this note", None, None),
                    ("nor in any other part of the annual accounts", None, None)))]
PLACES = ("in_income", "in_costs", "separate", "in_tax", "in_equity", "unknown")
SNAKE = re.compile(r"[a-z]+(?:_[a-z0-9]+)+")


def facts():
    return [Fact(LEI, "revenue", y, f"{y}-12-31", Source.ESEF_XBRL, Status.OFFICIAL, value=Decimal(1))
            for y in (2024, 2025)]


@pytest.fixture
def store(tmp_path):
    s = Store(tmp_path / "valor.sqlite")
    s.upsert_company(Company(company_id=LEI, name="Banco", ticker="BCO", currency="EUR"))
    yield s
    s.close()


def add(store, tmp_path, **changes):
    args = dict(company_id=LEI, measure="regulatory_charges", fiscal_year=2025,
                pdf=make_pdf(tmp_path / "annual.pdf", PAGES), quotes=[FUND, LEVY, NAMED],
                reason="printed in the note", definition=COUNTED, definition_page=1, facts=facts(),
                today=date(2026, 12, 27), reporting_currency="EUR", value=None, scale=None, page=None,
                parts=["4335@1:thousands/in_income", "95001@1:thousands/in_costs"], kind="bank",
                qualifiers={"perimeter": "group"})
    return printed.add_printed_measure(store, **(args | changes))


def refused(store, tmp_path, code="usage", **changes):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        add(store, tmp_path, **changes)
    assert caught.value.code == code, caught.value
    assert printed.printed_measures_for(store, LEI) == []
    return str(caught.value)


def test_charges_printed_with_and_without_a_minus_add_up_as_charges(store, tmp_path):
    held = add(store, tmp_path)
    assert held.value == Decimal(99_336_000)
    assert printed.place_amounts(held.as_entry()) == {"in_income": Decimal(4_335_000),
                                                      "in_costs": Decimal(95_001_000)}
    assert printed.half_unit(held.as_entry()) == Decimal(1000)


def test_a_place_with_no_amount_is_kept_beside_the_amounts(store, tmp_path):
    held = add(store, tmp_path, unquantified=["in_income@1"])
    assert printed.unquantified_places(held.as_entry()) == {"in_income"}
    assert held.value == Decimal(99_336_000)
    assert printed.printed_measures_for(store, LEI) == [held]


@pytest.mark.parametrize("place", PLACES)
def test_the_place_is_kept_as_it_was_said(store, tmp_path, place):
    """«al menos» and «como mucho» depend on it, so no place is turned into another, ``unknown`` included."""
    held = add(store, tmp_path, unquantified=[f"{place}@1"],
               parts=[f"4335@1:thousands/{place}", "95001@1:thousands/in_costs"])
    entry = held.as_entry()
    assert printed.unquantified_places(entry) == {place}
    assert entry["printed"][0]["place"] == place
    assert entry["printed"][-1] == {"figure": None, "page": 1, "scale": None, "place": place}
    assert printed.place_amounts(entry)[place] >= Decimal(4_335_000)


@pytest.mark.parametrize("changes", [
    {"unquantified": ["elsewhere@1"]}, {"unquantified": ["in_income"]}, {"unquantified": ["in_income@0"]},
    {"unquantified": ["in_income@1"], "parts": (), "value": "4335", "scale": "thousands", "page": 1},
    {"unquantified": ["in_income@1"], "measure": "gross_income", "parts": (), "value": "4335",
     "scale": "thousands", "page": 1, "definition": None, "definition_page": None}])
def test_unquantified_is_refused_where_it_says_nothing(store, tmp_path, changes):
    refused(store, tmp_path, **changes)


def test_the_page_of_a_place_with_no_amount_needs_a_passage_of_it(store, tmp_path):
    said = refused(store, tmp_path, code="printed_measure_quote_not_on_page", unquantified=["in_income@2"])
    assert "page 2" in said


def test_a_year_recorded_as_none_has_no_place_without_an_amount(store, tmp_path):
    said = refused(store, tmp_path, absent=True, parts=(), page=1, unquantified=["in_income@1"])
    assert "a year with no amount at all is not recorded" in said


def test_unquantified_is_not_of_a_figure_whose_places_say_something_else():
    """The treasury shares are a place too, and a part of them always has its figure."""
    definition = replace(printed.catalogue()["regulatory_charges"], unquantified=False)
    with pytest.raises(printed.PrintedMeasureError, match="--unquantified is not of regulatory_charges"):
        printed._blank("in_income@1", definition)


# ---- the table of the recorded figures -----------------------------------------------------------


def table(entry, value):
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR",
                "recorded": {entry["measure"]: {"2025": {"entry": entry, "value": value, "mark": "[c]",
                                                         "checks": []}}},
                "latest_balance": {"fiscal_year": 2025}, "fiscal_years": [2025]}
    said = "\n".join(report.printed_tables(analysis).values())
    return re.sub(r"<!--.*?-->", "", said)  # the markers of a table are not printed


def test_the_table_says_each_place_in_words_and_at_least(store, tmp_path):
    held = add(store, tmp_path, unquantified=["unknown@1"])
    said = table(held.as_entry(), str(held.value))
    assert "4.335 miles (entre los ingresos) + 95.001 miles (dentro de los gastos)" in said
    assert "sin importe propio: sin saber en qué línea está" in said
    assert "al menos 99,3" in said and not SNAKE.findall(said)


def test_the_table_says_at_least_only_when_an_amount_is_missing(store, tmp_path):
    held = add(store, tmp_path)
    assert "al menos" not in table(held.as_entry(), str(held.value))


def test_no_name_of_the_code_reaches_the_table_of_any_bank_figure():
    """Every place and every choice of a qualifier of every measure, rendered."""
    qualifiers = printed.qualifier_defs()
    for measure, definition in printed.catalogue().items():
        places = definition.places if definition.place_labels else (None,)
        parts = [{"figure": "1", "page": 1, "scale": "thousands", **({"place": p} if p else {})}
                 for p in places]
        parts += [{"figure": None, "page": 1, "scale": None, "place": p} for p in places if p]
        asked = [q for q in (*definition.qualifiers, *definition.optional_qualifiers, "perimeter")
                 if qualifiers[q].kind == "choice"]
        for number in range(max((len(qualifiers[q].choices) for q in asked), default=1)):
            said_of_it = {q: list(qualifiers[q].choices)[number % len(qualifiers[q].choices)] for q in asked}
            entry = {"measure": measure, "printed": parts, "effect": None, "definition": None,
                     "definition_page": None, "basis": None, "appraiser": None, "holders": None,
                     "qualifiers": said_of_it}
            said = table(entry, "1000")
            assert said and not SNAKE.findall(said), (measure, SNAKE.findall(said))
    for definition in printed.catalogue().values():
        assert set(definition.place_labels) <= set(definition.places)
    assert set(printed.catalogue()["regulatory_charges"].place_labels) == set(PLACES)


# ---- a figure with an amount missing is never quoted bare --------------------------------------------


def run_of(store_entry, value):
    definition = printed.catalogue()[store_entry["measure"]]
    cells = {"2025": {"entry": store_entry, "value": value, "mark": "[c]", "checks": []}}
    ref = recorded_reference(store_entry["measure"], definition, cells, "EUR")
    return {"references": {f"printed.{store_entry['measure']}": ref}, "tables": {}, "order": []}


QUOTED = "{{valor:printed.regulatory_charges:2025}}"


def test_the_reference_of_a_sum_with_an_amount_missing_says_at_least(store, tmp_path):
    held = add(store, tmp_path, unquantified=["unknown@1"])
    run = run_of(held.as_entry(), str(held.value))
    said = run["references"]["printed.regulatory_charges"]["values"]["2025"]["text"]
    assert said == "al menos 99,3 M EUR [c] (perímetro del grupo)"
    note = render_note(f"Las tasas fueron de {QUOTED}.\n", run).text
    assert f"-->{said}<!--/valor-->" in note
    assert check_note(note, run).findings == []


def test_a_reference_of_a_whole_sum_says_nothing_of_it(store, tmp_path):
    held = add(store, tmp_path)
    value = run_of(held.as_entry(), str(held.value))["references"]["printed.regulatory_charges"]["values"]
    assert "al menos" not in value["2025"]["text"] and "bound" not in value["2025"]


@pytest.mark.parametrize("typed", [
    "99,3 M EUR [c]", "99,3 M EUR [c] (perímetro del grupo)", "como mucho 99,3 M EUR [c]",
    "al menos o como mucho 99,3 M EUR [c]"])
def test_an_anchor_typed_by_hand_without_its_words_is_refused(store, tmp_path, typed):
    held = add(store, tmp_path, unquantified=["unknown@1"])
    run = run_of(held.as_entry(), str(held.value))
    note = f"Las tasas fueron de <!--valor:printed.regulatory_charges@2025-->{typed}<!--/valor-->.\n"
    (found,) = check_note(note, run).findings
    assert found.code == "anchor_shape" and "al menos 99,3" in found.message
    assert check_note(render_note(note, run).text, run).findings == []  # rendering mends it


@pytest.mark.parametrize("typed", ["99,3 M EUR", "al menos 99,3 M EUR", "99.336 miles"])
def test_the_number_of_such_a_record_typed_by_hand_is_refused(store, tmp_path, typed):
    held = add(store, tmp_path, unquantified=["unknown@1"])
    note = f"Las tasas fueron de {typed}.\n"
    codes = [f.code for f in check_note(note, run_of(held.as_entry(), str(held.value))).findings]
    assert codes == ["uncited_number"]


# ---- a refund is subtracted -----------------------------------------------------------------------

REFUND = "Refund of an earlier levy 1,200"


def refund_pdf(tmp_path, *rows):
    pages = [Page(title="Note 40", years=None, note="Invented.",
                  rows=(*((r, None, None) for r in (FUND, LEVY, REFUND, COUNTED, *rows)),
                        (ELSEWHERE, None, None)))]
    return make_pdf(tmp_path / "refund.pdf", pages)


def with_refund(store, tmp_path, *parts, **changes):
    return add(store, tmp_path, pdf=refund_pdf(tmp_path), quotes=[FUND, LEVY, REFUND], parts=list(parts),
               **changes)


ALL = ("4335@1:thousands/in_income", "95001@1:thousands/in_costs")


def test_a_refund_is_typed_with_a_minus_and_subtracted(store, tmp_path):
    held = with_refund(store, tmp_path, *ALL, "-1200@1:thousands/in_income")
    assert held.value == Decimal(98_136_000)
    assert [p.subtracted for p in held.printed] == [False, False, True]
    entry = held.as_entry()
    assert printed.place_amounts(entry) == {"in_income": Decimal(3_135_000), "in_costs": Decimal(95_001_000)}
    assert printed.half_unit(entry) == Decimal(1500)
    said = table(entry, str(held.value))
    assert "− 1.200 miles (devolución, entre los ingresos)" in said


def test_a_charge_typed_with_a_plus_is_added(store, tmp_path):
    held = with_refund(store, tmp_path, "+4335@1:thousands/in_income", ALL[1])
    assert held.value == Decimal(99_336_000)


@pytest.mark.parametrize(("parts", "code"), [
    (["-95001@1:thousands/in_costs", ALL[0]], "printed_measure_negative"),
    (["-1200@1:thousands/in_income"], "printed_measure_negative"),
    (["-4335@1:thousands/in_income", "4335@1:thousands/in_income"], "usage")])
def test_a_charge_never_ends_below_zero_or_at_nothing(store, tmp_path, parts, code):
    refused(store, tmp_path, code=code, pdf=refund_pdf(tmp_path), quotes=[FUND, LEVY, REFUND], parts=parts)


def test_parts_printed_both_ways_ask_whether_one_is_a_refund(store, tmp_path):
    report_ = {}
    with_refund(store, tmp_path, *ALL, report=report_)
    assert "--part=-" in report_["minus"]
    said = {}
    with_refund(store, tmp_path, *ALL, "-1200@1:thousands/in_income", report=said, fiscal_year=2024)
    assert "minus" not in said


def test_the_sign_of_a_part_is_not_of_other_measures(store, tmp_path):
    refused(store, tmp_path, measure="gross_income", parts=["-4335@1:thousands", "95001@1:thousands"],
            definition=None, definition_page=None)


# ---- the bank's own ratios across a change of the accounts ----------------------------------------


def ratios(measure, years, insurance=None):
    """The table of a bank's printed ratio of ``years``, with what it recorded of its insurer."""
    def cell(name, year, value, effect=None):
        entry = {"measure": name, "printed": [{"figure": None if effect else "10", "page": 1,
                                               "scale": None}],
                 "effect": effect, "definition": None, "definition_page": None, "basis": None,
                 "appraiser": None, "holders": None}
        return {"entry": entry, "value": value, "mark": "[c]", "checks": []}

    recorded = {measure: {str(y): cell(measure, y, "0.1") for y in years}}
    if insurance:
        recorded["insurance_liabilities"] = {
            str(y): cell("insurance_liabilities", y, None if held is None else str(held),
                         "absent" if held is None else None) for y, held in insurance.items()}
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR", "recorded": recorded,
                "latest_balance": {"fiscal_year": max(years)}, "fiscal_years": list(years)}
    said = "\n".join(report.printed_tables(analysis).values())
    notes = dict(re.findall(r"(?m)^- \[(\d+)\] (.*)$", said))
    rows = {}
    label = printed.catalogue()[measure].label_es
    for line in said.split("\n"):
        if line.startswith(f"| {label} |"):
            rows[int(line.split("|")[2])] = " ".join(notes[n] for n in re.findall(r"\[(\d+)\]", line))
    reference = recorded_reference(measure, printed.catalogue()[measure], recorded[measure], "EUR", recorded)
    for year, value in reference["values"].items():  # the writer of the note is told the same
        assert all(note in rows[int(year)] for note in value["caveats"]) and (
            bool(value["caveats"]) == ("NIIF" in rows[int(year)]))
    return rows


@pytest.mark.parametrize("measure", ["rote_printed", "efficiency_printed"])
def test_the_row_across_ifrs17_of_a_bank_with_an_insurer_says_so(measure):
    rows = ratios(measure, [2021, 2022, 2023, 2024], insurance={2024: 500})
    assert [y for y, said in rows.items() if "NIIF 17" in said] == [2022, 2023]
    assert "tiene una aseguradora dentro" in rows[2022] and "no se sabe" not in rows[2022]


@pytest.mark.parametrize("measure", ["rote_printed", "efficiency_printed"])
def test_when_the_insurer_cannot_be_known_the_note_says_so(measure):
    rows = ratios(measure, [2021, 2022])
    assert "no se sabe si el banco tiene una aseguradora dentro" in rows[2022] and rows[2021] == ""
    one_year = ratios(measure, [2021, 2022], insurance={2022: None})  # none in one year says nothing of 2021
    assert "no se sabe" in one_year[2022]


def test_a_bank_with_no_insurer_has_no_note_of_ifrs17():
    rows = ratios("rote_printed", [2021, 2022], insurance={2021: None, 2022: None})
    assert rows == {2021: "", 2022: ""}


def test_no_note_where_no_change_is_crossed():
    assert ratios("rote_printed", [2023, 2024], insurance={2024: 500}) == {2023: "", 2024: ""}
    assert ratios("rote_printed", [2022]) == {2022: ""}


def test_ifrs18_moves_the_lines_of_the_efficiency_and_not_of_rote():
    rows = ratios("efficiency_printed", [2025, 2026], insurance={2025: None, 2026: None})
    assert "NIIF 18" in rows[2026] and rows[2025] == ""
    assert ratios("rote_printed", [2025, 2026])[2026] == ""


# ---- the command ---------------------------------------------------------------------------------


def test_the_command_takes_unquantified_and_keeps_it(tmp_path, capsys):
    from esef_support import LEI as COMPANY
    from test_kind_cli import run as kind_run
    from test_realestate import property_company

    property_company(tmp_path)
    assert kind_run(capsys, tmp_path, "fetch", COMPANY)[0] == 0
    pdf = make_pdf(tmp_path / "annual.pdf", PAGES)
    command = ["printed-measure", COMPANY, "--measure", "regulatory_charges", "--fiscal-year", "2025",
               "--pdf", str(pdf), "--part", "4335@1:thousands/in_income", "--unquantified", "unknown@1",
               "--quote", FUND, "--quote", NAMED, "--definition", COUNTED, "--definition-page", "1",
               "--reason", "printed in the note"]
    code, out = kind_run(capsys, tmp_path, *command)
    assert code == 0, out
    assert out["printed"][-1]["place"] == "unknown" and out["printed"][-1]["figure"] is None
    code, out = kind_run(capsys, tmp_path, "printed-measure", COMPANY, "remove", str(out["id"]),
                         "--unquantified", "unknown@1")
    assert code != 0 and out["error"] == "usage", out
