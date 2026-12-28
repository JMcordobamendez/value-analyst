"""The names with digits a note on a bank or an insurer must use: a closed list, whole words only."""

from __future__ import annotations

import pytest
from test_check_bypasses import flagged as flagged_in
from test_notecheck import run

from valor.tokens import allowed_spans

NAMED = ("CET1", "AT1", "NIIF 9", "IFRS 9", "NIIF 17", "IFRS 17", "CRR3", "fase 1", "fase 2", "fase 3",
         "Fase 3", "Pilar 1", "Pilar 2", "Pilar 3", "pilar 2", "KM1", "Tier 1", "Tier 2", "Solvencia II",
         "CR1", "LIQ1", "IRRBB1", "CC1", "Stage 3")


def flagged(text, kind="bank"):
    return flagged_in(text, {**run(), "kind": {"kind": kind}})


@pytest.mark.parametrize("name", NAMED)
def test_a_name_of_the_business_needs_no_source(name):
    assert flagged(f"El banco habla de {name} en su informe.") == []
    assert flagged(f"Según {name}, el banco está cubierto.") == []


def test_a_name_wrapped_over_two_lines_is_still_the_name():
    assert flagged("La norma NIIF\n9 y la fase\n3 del riesgo.") == []


@pytest.mark.parametrize(("text", "token"), [
    ("El CET1 del 12,7 % es alto.", "12,7"),
    ("El Tier 1 de 14,2 % es alto.", "14,2"),
    ("La fase 3 suma 450 millones.", "450"),
])
def test_the_figure_beside_a_name_still_asks_for_its_source(text, token):
    assert flagged(text) == [token]


@pytest.mark.parametrize(("text", "token"), [
    ("Hay en fase 3 millones de saldos.", "3"),
    ("La fase 3 % del total.", "3"),
    ("La fase 3,5 del plan.", "3,5"),
    ("Emitió el AT12 este año.", "12"),
    ("El Pilar 15 del plan.", "15"),
    ("El Pilar 4 del plan.", "4"),
    ("La NIIF 16 cambia los alquileres.", "16"),
    ("La NIIF 90 no existe.", "90"),
    ("El nivel CET12 ahora.", "12"),
    ("El XAT1 ahora.", "1"),
    ("El XCET1 ahora.", "1"),
    ("La desfase 3 del plan.", "3"),
    ("El Tier 3 del capital.", "3"),
    ("El CRR2 anterior.", "2"),
    ("El KM2 del informe.", "2"),
    ("Recorrió 2 KM1000 ayer.", "1000"),
])
def test_only_the_whole_names_of_the_list_pass(text, token):
    assert token in flagged(text)


@pytest.mark.parametrize("kind", ["general", "property_owner", "developer"])
def test_another_company_asks_for_the_source_of_those_names(kind):
    assert flagged("El fármaco está en fase 3 de ensayo.", kind) == ["3"]
    assert flagged("El avión usa AT1 y CET1.", kind) == ["1", "1"]
    assert flagged("La tabla CR1 del manual.", kind) == ["1"]


def test_an_insurer_has_the_names_too_and_a_run_without_a_kind_has_not():
    assert flagged("La NIIF 17 y el Pilar 3.", "insurer") == []
    assert flagged_in("El Pilar 3.", run()) == ["3"]
    assert allowed_spans("El Pilar 3.") == []
    assert allowed_spans("El Pilar 3.", "bank") != []
    assert allowed_spans("La NIIF 17.") != []  # an accounting standard by its name: free in every note
