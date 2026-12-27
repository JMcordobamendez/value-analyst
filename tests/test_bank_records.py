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
    assert "4.335 miles (restado de los ingresos) + 95.001 miles (dentro de los gastos)" in said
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
