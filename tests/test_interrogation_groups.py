"""The groups the printed measures are asked by are those of the kind of the company."""

from __future__ import annotations

import pytest

from valor.interrogation import SHOWN_GROUP, _about, _not_asked, asked_about, groups_of, mandatory_items


def record(ident, group):
    return {"id": ident, "group": group, "label_es": "Una cifra", "unit": "money", "currency": "EUR",
            "value": "1000", "fiscal_year": 2025, "printed": [{"figure": "1", "page": 3, "scale": "units"}],
            "quotes": [], "definition": None, "definition_page": None, "later": None}


def run_of(kind, *groups):
    run = {"judgements": {"printed_measures": [record(n, g) for n, g in enumerate(groups, start=1)]}}
    return run if kind is None else {**run, "kind": {"kind": kind}}


@pytest.mark.parametrize(("kind", "groups", "shown"), [
    (None, ("debt", "result", "value"), ("deuda", "resultado", "valor")),
    ("developer", ("debt", "result", "value"), ("deuda", "resultado", "valor")),
    ("bank", ("check_result", "credit", "capital_funding"),
     ("resultado", "crédito", "capital y financiación")),
    ("insurer", ("underwriting", "reserves", "capital"), ("suscripción", "reservas", "capital"))])
def test_the_question_of_a_group_is_its_place_in_the_list_of_the_kind(kind, groups, shown):
    run = run_of(kind, groups[2], groups[0])
    assert groups_of(run) == groups
    assert mandatory_items(run) == [("printed_measures", 1), ("printed_measures", 3)]
    assert asked_about(run, "printed_measures", 3)["asked"] == [1]
    assert asked_about(run, "printed_measures", 2) is None
    assert [SHOWN_GROUP[g] for g in groups] == list(shown)
    said = _about({"kind": "printed_measures", "id": 3}, run)
    assert said.endswith(shown[2]), said


def test_a_figure_of_a_group_of_a_bank_nobody_asked_about_is_named():
    run = run_of("bank", "credit", "capital_funding", "credit")
    questions = [{"mandatory": {"kind": "printed_measures", "id": 2, "asked": [1]}}]
    found = _not_asked(run, ("printed_measures", 2), questions, "A", "questions")
    assert [p.code for p in found] == ["printed_measure_not_asked"]
    assert "printed measure 3" in found[0].message
