"""The one judgement of an insurer's note (spec of insurers, H)."""

from __future__ import annotations

from valor.judgements import KEYS, check, keys_of
from valor.printrefs import Label, plain

INSURER = {"kind": {"kind": "insurer"}, "documents": [{"id": "A1", "url": "https://filings.xbrl.org/x"}]}
MARKER = "Las reservas. [juicio: seguros.reservas={}; fuentes: A1]"


def problems(value: str, run: dict) -> list[str]:
    return [p.code for p in check(MARKER.format(value), run, lambda at: True)[1]]


def test_an_insurer_answers_the_judgement_of_its_reserves_on_its_own_scale():
    assert keys_of(INSURER) == ("seguros.reservas",)
    assert KEYS["seguros.reservas"] == ("prudentes", "justas", "insuficientes", "no_lo_se")
    for value in ("prudentes", "justas", "insuficientes", "no_lo_se"):
        assert problems(value, INSURER) == [], value
    assert problems("favorable", INSURER) != []


def test_the_refusal_says_which_kind_the_judgement_is_of():
    mine = check(MARKER.format("justas"), {**INSURER, "kind": None}, lambda at: True)[1]
    assert [p.message for p in mine] == [
        "seguros.reservas is a judgement of the kind insurer: the run does not say this company is one"]
    other = check("[juicio: inmuebles.valoracion=favorable; fuentes: A1] x", INSURER, lambda at: True)[1]
    said = [p.message for p in other if p.code == "judgement_wrong_kind"]
    assert said == ["inmuebles.valoracion is a judgement of a property company: the run does not say "
                    "this company has that business"]


def test_it_is_refused_in_the_note_of_another_company():
    for run in ({}, {"kind": {"kind": "property_owner"}}):
        assert "judgement_wrong_kind" in problems("justas", {**INSURER, "kind": run.get("kind")})


def test_the_judgement_of_the_reserves_is_printed_in_words():
    labels = {"A1": Label("Cuentas 2025", "https://filings.xbrl.org/x", True)}
    for value, words in (("justas", "Reservas: justas"), ("no_lo_se", "Reservas: no lo sé")):
        assert words in plain(f"[juicio: seguros.reservas={value}]", labels), value
