"""What ``valor printed-measure`` takes that only a bank's figures need: levies are charges whatever sign
they are printed with, a place with no amount of its own is named, and the table says each place in words."""

from __future__ import annotations

import re
from dataclasses import MISSING, fields, replace
from datetime import date
from decimal import Decimal

import pytest
from pdf_support import Page, make_pdf

from valor import banktags, cli, kinds, printed, report
from valor.calc import Grid
from valor.metrics import blocks, equity, real_estate
from valor.model import Fact, Source, Status
from valor.notecheck import check_note
from valor.notes import render_note
from valor.realestate import Kind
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


# ---- a year that ends in a net refund ---------------------------------------------------------------


@pytest.mark.parametrize(("parts", "value", "typed"), [
    (["-4335@1:thousands/in_income", "1200@1:thousands/in_costs"], -3_135_000, ["-", None]),
    (["4335@1:thousands/in_income"], -4_335_000, [None]),  # the page prints it in parentheses
    (["95001@1:thousands/in_costs"], -95_001_000, ["-"]),  # with no sign on the page: said by hand
    (["4335@1:thousands/in_income", "95001@1:thousands/in_costs"], -99_336_000, [None, "-"])])
def test_a_year_that_ends_in_a_net_refund(store, tmp_path, parts, value, typed):
    held = add(store, tmp_path, pdf=refund_pdf(tmp_path), quotes=[FUND, LEVY, REFUND], parts=parts,
               negative=True)
    assert held.value == Decimal(value)
    assert [p.typed_sign for p in held.printed] == typed
    assert sum(printed.place_amounts(held.as_entry()).values()) == Decimal(value)


def test_a_net_refund_is_asked_for_by_name(store, tmp_path):
    said = refused(store, tmp_path, code="printed_measure_negative",
                   parts=["-95001@1:thousands/in_costs", "4335@1:thousands/in_income"])
    assert "--negative" in said


@pytest.mark.parametrize("parts", [
    ["-1200@1:thousands/in_income", "95001@1:thousands/in_costs"],  # the charges are larger
    ["+95001@1:thousands/in_costs"],                                 # a charge is no refund
    ["-4335@1:thousands/in_income", "4335@1:thousands/in_income"]])   # nothing
def test_negative_is_only_of_a_year_that_ends_below_zero(store, tmp_path, parts):
    refused(store, tmp_path, pdf=refund_pdf(tmp_path), quotes=[FUND, LEVY, REFUND], parts=parts,
            negative=True)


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


def test_the_command_takes_unquantified_and_keeps_it(tmp_path, capsys, monkeypatch):
    from esef_support import LEI as COMPANY
    from test_bank_gate import DEPOSITS
    from test_kind_cli import run as kind_run
    from test_realestate import property_company

    monkeypatch.setattr(kinds, "NOT_READY", frozenset())
    monkeypatch.setattr(cli, "KIND_CHECKS", {})
    property_company(tmp_path, owned=5, inventories=0, extra=[DEPOSITS])
    assert kind_run(capsys, tmp_path, "fetch", COMPANY, "--kind", "bank", "--kind-reason", "p. 1")[0] == 0
    pdf = make_pdf(tmp_path / "annual.pdf", PAGES)
    command = ["printed-measure", COMPANY, "--measure", "regulatory_charges", "--fiscal-year", "2025",
               "--pdf", str(pdf), "--part", "4335@1:thousands/in_income", "--unquantified", "unknown@1",
               "--quote", FUND, "--quote", NAMED, "--definition", COUNTED, "--definition-page", "1",
               "--reason", "printed in the note", "--perimeter", "group"]
    code, out = kind_run(capsys, tmp_path, *command)
    assert code == 0, out
    assert out["printed"][-1]["place"] == "unknown" and out["printed"][-1]["figure"] is None
    code, out = kind_run(capsys, tmp_path, "printed-measure", COMPANY, "remove", str(out["id"]),
                         "--unquantified", "unknown@1")
    assert code != 0 and out["error"] == "usage", out


# ---- a net release of impairments ------------------------------------------------------------------

RELEASE = "Net reversal of impairment on financial assets 8,000"
CHARGE = "Impairment on financial assets of the year (312,500)"
SECOND = "Impairment on other exposures of the year (1,500)"


def impairment(store, tmp_path, quote=RELEASE, value="8000", parts=(), **changes):
    pages = [Page(title="Income statement", years=None, note="Invented.",
                  rows=tuple((r, None, None) for r in (RELEASE, CHARGE, SECOND, ELSEWHERE)))]
    args = dict(measure="loan_impairment", pdf=make_pdf(tmp_path / "pl.pdf", pages), definition=None,
                definition_page=None, parts=list(parts),
                quotes=[quote] if isinstance(quote, str) else list(quote),
                value=None if parts else value, scale=None if parts else "thousands",
                page=None if parts else 1)
    return add(store, tmp_path, **(args | changes))


@pytest.mark.parametrize(("quote", "figure", "negative", "value", "typed"), [
    (RELEASE, "8000", True, -8_000_000, "-"),      # printed with no sign: the release is said by hand
    (CHARGE, "312500", True, -312_500_000, None),  # printed in parentheses: the page shows the minus
    (CHARGE, "+312500", None, 312_500_000, "+"),   # a charge that the page prints in parentheses
    (RELEASE, "8000", None, 8_000_000, None),
    (RELEASE, "+8000", None, 8_000_000, None)])    # a plus the page does not need is not kept
def test_the_sign_of_an_impairment(store, tmp_path, quote, figure, negative, value, typed):
    held = impairment(store, tmp_path, quote, figure, negative=negative)
    assert held.value == Decimal(value)
    assert held.printed[0].typed_sign == typed
    said = report.typed_signs_es(held.as_entry())
    assert bool(said) is (typed is not None)


def test_an_impairment_printed_only_in_parentheses_asks_which_it_is(store, tmp_path):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        impairment(store, tmp_path, CHARGE, "312500")
    assert caught.value.code == "printed_measure_negative"
    said = str(caught.value)
    assert "--negative" in said and "--value=+312500" in said and "loss or a net cash" not in said


@pytest.mark.parametrize("figure", ["-8000", "(8,000)"])
def test_the_sign_is_not_typed_in_the_figure(store, tmp_path, figure):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        impairment(store, tmp_path, value=figure)
    assert caught.value.code == "usage" and "--negative" in str(caught.value)


def test_a_plus_and_a_release_together_are_refused(store, tmp_path):
    refused(store, tmp_path, measure="loan_impairment", value="+8000", scale="thousands", page=1, parts=[],
            negative=True, definition=None, definition_page=None, quotes=[ELSEWHERE])


@pytest.mark.parametrize(("parts", "negative", "value"), [
    (["+312500@1:thousands", "+1500@1:thousands"], None, 314_000_000),
    (["312500@1:thousands", "1500@1:thousands"], True, -314_000_000)])
def test_parts_of_an_impairment(store, tmp_path, parts, negative, value):
    held = impairment(store, tmp_path, [CHARGE, SECOND], parts=parts, negative=negative)
    assert held.value == Decimal(value)


def test_parts_of_an_impairment_in_parentheses_ask_which_they_are(store, tmp_path):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        impairment(store, tmp_path, [CHARGE, SECOND], parts=["312500@1:thousands", "1500@1:thousands"])
    assert "--part=+312500" in str(caught.value)


# ---- a record against the sign of its tag ------------------------------------------------------------


def held_and_tagged(value, *tags):
    entry = {"id": 1, "measure": "loan_impairment", "fiscal_year": 2025, "value": str(value),
             "effect": None, "qualifiers": {"perimeter": "group"}, "definition": None,
             "definition_page": None, "basis": None, "appraiser": None, "holders": None,
             "printed": [{"figure": "8000", "page": 1, "scale": "thousands"}]}
    raw = {"2025": {concept: str(tag) for concept, tag in zip(banktags.TAGS["loan_impairment"], tags,
                                                              strict=False)}}
    return entry, Grid(facts(), kind=Kind("bank", None, None, {}, None), raw=raw,
                       printed={"2025": {"loan_impairment": entry}})


@pytest.mark.parametrize(("value", "tags", "conflict"), [
    (8_000_000, (-8_000_000,), True), (-8_000_000, (8_000_000,), True),
    (-8_000_000, (-8_000_000,), False), (8_000_000, (9_000_000,), False),
    (8_000_000, ("conflict",), False), (8_000_000, (), False), (8_000_000, (0,), False),
    (8_000_000, (-8_000_000, -8_000_000), True), (8_000_000, (8_000_000, -8_000_000), False)])
def test_a_record_of_the_other_sign_than_its_tag_is_a_conflict(value, tags, conflict):
    entry, g = held_and_tagged(value, *tags)
    got = blocks.recorded(g, "loan_impairment", 2025, "")
    said = "record_against_tag:loan_impairment"
    assert (got.value, got.reason == said) == ((None, True) if conflict else (Decimal(value), False))
    assert (said in printed.cross_checks(entry, g)) is conflict


def test_the_conflict_is_a_gap_in_the_table_and_in_the_reference():
    entry, g = held_and_tagged(8_000_000, -8_000_000)
    cells = real_estate.recorded_figures(g, {"2025": {"loan_impairment": entry}}, [2025])
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR", "recorded": cells,
                "latest_balance": {"fiscal_year": 2025}, "fiscal_years": [2025]}
    said = "\n".join(report.printed_tables(analysis).values())
    assert "signo contrario" in said and "etiquetada" in said and "copiada" in said
    shown = "\n".join(line for line in said.split("\n") if line.startswith(("|", "- [")))
    assert not SNAKE.search(shown) and "| 8,0 " not in shown and "no se usa" in shown
    definition = printed.catalogue()["loan_impairment"]
    ref = recorded_reference("loan_impairment", definition, cells["loan_impairment"], "EUR", cells)
    assert ref["values"]["2025"]["value"] is None and ref["values"]["2025"]["text"] is None


def test_the_tags_of_a_bank_reach_the_grid_of_a_run():
    assert equity.grid_raw({"bank": {"2025": {"GrossProfit": "1"}}}) == {"2025": {"GrossProfit": "1"}}


# ---- the catalogue of a bank, figure by figure -------------------------------------------------------

def of_bank(group, block="check_result", unit="money", insurer=None, **attributes):
    groups = {"bank": block, **({"insurer": insurer} if insurer else {})}
    return {"unit": unit, "group": group, "groups": groups, "needs_definition": False, "effect": False,
            **attributes}


CAPITAL_AS_OF = {"qualifiers": ("rules", "as_of"), "as_of_close": True}
EXPECTED = {
    "hybrid_coupon": of_bank("result", insurer="capital", effect=True, absent=True),
    "insurance_liabilities": of_bank("value", insurer="underwriting", absent=True),
    "hybrid_capital": of_bank("value", insurer="capital", absent=True),
    "shares_outstanding": of_bank("value", insurer="capital", unit="shares", places=("treasury",)),
    "dividends_paid": of_bank("result", insurer="capital", zero=True),
    "share_repurchases": of_bank("result", insurer="capital", absent=True),
    "customer_loans": of_bank("value"),
    "net_interest_income": of_bank("result"),
    "gross_income": of_bank("result"),
    "loan_impairment": of_bank("result", negative=True, charge=True),
    "operating_costs": of_bank("result", needs_definition=True),
    "regulatory_charges": of_bank("result", needs_definition=True, place_required=True, absent=True,
                                  magnitudes=True, unquantified=True, negative=True, places=PLACES),
    "rote_printed": of_bank("result", unit="fraction", needs_definition=True, negative=True),
    "efficiency_printed": of_bank("result", unit="fraction", needs_definition=True, maximum=1000),
    "bad_loans": of_bank("value", "credit", needs_definition=True, qualifiers=("base",)),
    "bad_loan_base": of_bank("value", "credit", needs_definition=True, qualifiers=("base",)),
    "bad_loan_ratio": of_bank("value", "credit", "fraction", needs_definition=True, qualifiers=("base",)),
    "credit_provisions": of_bank("value", "credit", needs_definition=True, qualifiers=("base",)),
    "coverage_printed": of_bank("value", "credit", "fraction", needs_definition=True, maximum=2000,
                                qualifiers=("base",)),
    "refinanced_loans": of_bank("value", "credit", absent=True),
    "foreclosed_net": of_bank("value", "credit", absent=True),
    "cet1_capital": of_bank("value", "capital_funding", **CAPITAL_AS_OF),
    "risk_weighted_assets": of_bank("value", "capital_funding", **CAPITAL_AS_OF),
    "cet1_ratio_printed": of_bank("value", "capital_funding", "fraction", **CAPITAL_AS_OF),
    "cet1_requirement": of_bank("value", "capital_funding", "fraction"),
    "lcr": of_bank("value", "capital_funding", "fraction", maximum=2000, qualifiers=("average",)),
    "nsfr": of_bank("value", "capital_funding", "fraction", maximum=1000, qualifiers=("as_of",),
                    as_of_close=True),
    "insured_deposits": of_bank("value", "capital_funding", needs_definition=True),
    "bonds_book": of_bank("value", "capital_funding"),
    "bonds_fair_value": of_bank("value", "capital_funding"),
    "bond_hedges": of_bank("value", "capital_funding", negative=True, signed_parts=True, absent=True),
}
TEXTS = ("id", "label_es", "read_by", "scope", "place_labels")


def stated(measure):
    """The attributes of a measure that are not the default of the class."""
    out = {}
    for f in fields(measure):
        default = f.default_factory() if f.default_factory is not MISSING else f.default
        if f.name not in TEXTS and getattr(measure, f.name) != default:
            out[f.name] = getattr(measure, f.name)
    return out


def test_the_whole_catalogue_of_a_bank():
    assert {m.id: stated(m) for m in printed.catalogue().values() if "bank" in m.groups} == EXPECTED


# ---- what only a bank has --------------------------------------------------------------------------


@pytest.mark.parametrize("kind", ["general", "property_owner", "insurer"])
def test_a_figure_of_a_bank_is_of_no_other_company(store, tmp_path, kind):
    said = refused(store, tmp_path, code="printed_measure_of_another_kind", measure="gross_income", kind=kind,
                   parts=[], value="95001", scale="thousands", page=1, definition=None, definition_page=None,
                   quotes=[LEVY], qualifiers={"perimeter": "group"} if kind == "insurer" else {})
    assert "gross_income is a figure of a bank" in said
    assert kinds.SPECS[kind].id.replace("_", " ") in said


# ---- a record that is not used says nothing of a floor, and a figure per share rounds as typed --------


def test_a_discarded_floor_is_not_at_least(store, tmp_path):
    held = add(store, tmp_path, unquantified=["unknown@1"]).as_entry()
    cell = {"entry": held, "value": None, "mark": "[n.d.]", "checks": [],
            "reason": "record_without_qualifier:perimeter"}
    analysis = {"real_estate": {"mixed": False}, "currency": "EUR",
                "recorded": {"regulatory_charges": {"2025": cell}}, "latest_balance": {"fiscal_year": 2025},
                "fiscal_years": [2025]}
    said = "\n".join(report.printed_tables(analysis).values())
    assert "no se usa" in said and "al menos" not in said


@pytest.mark.parametrize(("measure", "figure", "half", "amount"), [
    ("nav_per_share", "12.50", "0.005", "12.50"), ("lcr", "181.2", "0.0005", "1.812")])
def test_half_a_unit_of_what_is_printed(measure, figure, half, amount):
    entry = {"measure": measure, "effect": None,
             "printed": [{"figure": figure, "page": 1, "scale": None}]}
    assert printed.half_unit(entry) == Decimal(half)
    assert printed.place_amounts(entry) == {None: Decimal(amount)}


def test_half_a_unit_of_a_sum_and_two_parts_of_one_place():
    parts = [{"figure": "4.3", "page": 1, "scale": "millions", "place": "in_income"},
             {"figure": "1,200", "page": 1, "scale": "thousands", "place": "in_income"},
             {"figure": "300", "page": 1, "scale": "thousands", "place": "in_income", "subtracted": True},
             {"figure": "95", "page": 1, "scale": "millions", "place": "in_costs"},
             {"figure": None, "page": 1, "scale": None, "place": "unknown"}]
    entry = {"measure": "regulatory_charges", "effect": None, "printed": parts}
    assert printed.place_amounts(entry) == {"in_income": Decimal(5_200_000),
                                            "in_costs": Decimal(95_000_000)}
    assert printed.half_unit(entry) == Decimal(50_000 + 500 + 500 + 500_000)


def test_the_note_of_a_ratio_of_the_bank_says_why_it_may_not_compare():
    for said in (printed.INSURER_INSIDE, printed.INSURER_UNKNOWN, printed.IFRS18_SAID):
        assert said.startswith("cifra que calcula el propio banco; puede no ser comparable con años "
                               "anteriores porque ")


# ---- a sign the page prints wins: one is typed only with none, or in brackets that may mean either ----

MINUS_CHARGE = "Impairment on financial assets of the year -500"
NOTED_MINUS = "Impairment on financial assets, note 12 -500"
PLUS_CHARGE = "Impairment on financial assets of the year +500"
UNIT_BRACKETS = "Impairment on financial assets of the year (500 MEUR)"
EUR_MINUS = "Impairment on financial assets of the year -EUR 500"


def one_line(store, tmp_path, line, value="500", **changes):
    """``loan_impairment`` of 500 thousands from a page that prints ``line``."""
    pdf = make_pdf(tmp_path / "line.pdf", [Page(title="Income statement", years=None, note="Invented.",
                                                  rows=((line, None, None), (ELSEWHERE, None, None)))])
    args = dict(measure="loan_impairment", pdf=pdf, definition=None, definition_page=None, parts=[],
                quotes=[line], value=value, scale="thousands", page=1)
    return add(store, tmp_path, **(args | changes))


@pytest.mark.parametrize(("line", "figure", "negative", "said"), [
    (MINUS_CHARGE, "+500", None, "the other way"),
    (NOTED_MINUS, "+500", None, "the other way"),
    (PLUS_CHARGE, "500", True, "a plus")])
def test_no_typed_sign_stands_against_a_printed_one(store, tmp_path, line, figure, negative, said):
    with pytest.raises(printed.PrintedMeasureError, match=said) as caught:
        one_line(store, tmp_path, line, figure, negative=negative)
    assert caught.value.code == "printed_measure_negative"


def test_a_charge_printed_with_a_minus_is_not_told_to_type_a_plus(store, tmp_path):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        one_line(store, tmp_path, MINUS_CHARGE)
    said = str(caught.value)
    assert "--negative" in said and "=+" not in said
    assert one_line(store, tmp_path, MINUS_CHARGE, negative=True).value == Decimal(-500_000)


def test_brackets_with_a_unit_ask_which_they_are(store, tmp_path):
    with pytest.raises(printed.PrintedMeasureError) as caught:
        one_line(store, tmp_path, UNIT_BRACKETS)
    assert "--value=+500" in str(caught.value)
    held = one_line(store, tmp_path, UNIT_BRACKETS, "+500")
    assert held.value == Decimal(500_000) and held.printed[0].typed_sign == "+"


def test_brackets_with_a_unit_take_a_release(store, tmp_path):
    held = one_line(store, tmp_path, UNIT_BRACKETS, negative=True)
    assert held.value == Decimal(-500_000) and held.printed[0].typed_sign is None


def test_a_dash_before_a_currency_is_noticed_in_an_impairment(store, tmp_path):
    said: dict[str, str] = {}
    one_line(store, tmp_path, EUR_MINUS, report=said)
    assert "next to 500" in said["minus"]


@pytest.mark.parametrize(("line", "part", "negative"), [
    ("Temporary levy on the margin -95,001", "+95001@1:thousands/in_costs", None),
    ("Temporary levy on the margin +95,001", "-95001@1:thousands/in_costs", True)])
def test_no_sign_of_a_levy_is_typed_against_a_printed_one(store, tmp_path, line, part, negative):
    pdf = make_pdf(tmp_path / "levy.pdf", [Page(title="Note 40", years=None, note="Invented.",
                                                rows=((line, None, None), (COUNTED, None, None)))])
    refused(store, tmp_path, code="printed_measure_negative", pdf=pdf, quotes=[line], parts=[part],
            negative=negative)


def test_the_catalogue_says_that_no_record_sets_right_the_sign_of_a_tag():
    scope = printed.catalogue()["loan_impairment"].scope
    assert "other sign" in scope and "neither is used" in scope and "missing or wrong" not in scope
