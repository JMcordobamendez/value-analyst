"""What a note whose run has parts owes (spec of the sum of the parts, F)."""

import pytest

from valor.delivery import Delivery, check_template
from valor.judgements import check, keys_of
from valor.notecheck import check_note
from valor.printrefs import Label, plain

FILING = "0000320193-23-000106"
HEADING = "### Las partes y lo que paga el precio"


def part(ident=1, lender="none"):
    """An invented entry of ``judgements.group_parts``: ``GroupPart.as_entry()`` and the answer on lenders."""
    return {"id": ident, "company_id": "LEI:EXAMPLE", "fiscal_year": 2025, "name": "Parte Inventada",
            "own": False, "method": "market", "held": "financial", "value": "172800000", "currency": "EUR",
            "figures": {}, "amounts": {}, "quotes": ["a passage"], "settled_by": None, "lender": lender}


def run_with(lender="none", **more):
    return {"documents": [{"id": FILING, "url": "https://www.sec.gov/Archives/x.htm"}], "snapshots": [],
            "judgements": {"group_parts": [part(1, lender), part(2, lender)]}, **more}


def without_parts():
    return {**run_with(), "judgements": {}}


def codes(text, run):
    return [p.code for p in check(text, run, lambda at: True)[1]]


def test_a_run_with_parts_asks_for_the_two_judgements():
    assert keys_of(run_with()) == ("partes.valoracion", "limite.financiera_cautiva")
    assert keys_of({"judgements": {}}) == ()
    assert keys_of({"judgements": {"group_parts": []}}) == ()


def test_a_property_company_with_parts_keeps_its_own_judgements():
    run = run_with(kind={"kind": "developer"})
    assert keys_of(run) == ("promotora.ciclo", "promotora.suelo", "promotora.caja",
                            "partes.valoracion", "limite.financiera_cautiva")


@pytest.mark.parametrize("key", ["partes.valoracion", "limite.financiera_cautiva"])
def test_the_delivery_asks_for_each_judgement_of_the_parts(key):
    def missing(text, run):
        result = Delivery()
        check_template(text, run, result)
        return [f["message"] for f in result.findings if f["code"] == "judgement_missing"]

    assert any(f"judgement {key} " in m for m in missing("Texto.", run_with()))
    assert not any(f"judgement {key} " in m for m in missing(f"[juicio: {key}=no_lo_se]", run_with()))
    assert not any(f"judgement {key} " in m for m in missing("Texto.", without_parts()))


def test_the_judgement_of_the_parts_is_refused_without_them():
    marker = f"[juicio: partes.valoracion=mixta; fuentes: {FILING}]\n"
    assert codes(marker, run_with()) == []
    found = check(marker, without_parts(), lambda at: True)[1]
    assert [p.code for p in found] == ["judgement_wrong_kind"]
    assert "parts" in found[0].message and "property" not in found[0].message


def test_any_note_may_say_whether_there_is_a_captive_finance_arm():
    assert codes("[juicio: limite.financiera_cautiva=no_lo_se]\n", without_parts()) == []


def test_the_judgement_of_the_parts_that_states_something_names_its_sources():
    assert codes("[juicio: partes.valoracion=favorable]\n", run_with()) == ["judgement_without_source"]
    assert codes("[juicio: partes.valoracion=no_lo_se]\n", run_with()) == []


@pytest.mark.parametrize("lender, value, found", [
    ("none", "no_material", []), ("none", "no_lo_se", ["judgement_lender_disagrees"]),
    ("none", "material", ["judgement_lender_disagrees"]), ("unknown", "no_lo_se", []),
    ("unknown", "no_material", ["judgement_lender_disagrees"]),
    ("unknown", "material", ["judgement_lender_disagrees"])])
def test_the_note_and_the_answer_about_lenders_agree(lender, value, found):
    marker = f"[juicio: limite.financiera_cautiva={value}; fuentes: {FILING}]\n"
    assert codes(marker, run_with(lender)) == found


def test_without_parts_the_answer_about_lenders_is_not_asked():
    marker = f"[juicio: limite.financiera_cautiva=material; fuentes: {FILING}]\n"
    assert codes(marker, without_parts()) == []


def findings(text, run):
    return [f.code for f in check_note(text, run).findings]


def test_the_note_carries_the_heading_of_the_parts():
    assert "parts_heading_missing" in findings("## 4. Cuentas\n\nTexto.\n", run_with())
    assert "parts_heading_missing" in findings(f"<!-- {HEADING} -->\n", run_with())
    assert "parts_heading_missing" in findings(f"<!--\n{HEADING}\n-->\n", run_with())
    assert "parts_heading_missing" in findings("Ver ### Las partes y lo que paga el precio\n", run_with())
    assert "parts_heading_missing" not in findings(f"{HEADING}\n\nTexto.\n", run_with())
    assert "parts_heading_missing" not in findings("Texto.\n", {})
    assert "parts_heading_missing" not in findings("Texto.\n", without_parts())


@pytest.mark.parametrize("value, said", [("favorable", "alta"), ("desfavorable", "baja"),
                                         ("mixta", "desigual"), ("no_lo_se", "no lo sé")])
def test_the_judgement_of_the_parts_prints_what_it_judges_and_no_verdict_on_the_price(value, said):
    labels = {FILING: Label("Cuentas 2025")}
    printed = plain(f"[juicio: partes.valoracion={value}; fuentes: {FILING}]", labels)
    assert printed.strip() == f"Fiabilidad de los valores de las partes: {said}. Fuentes: Cuentas 2025"
    other = plain(f"[juicio: inmuebles.valoracion=favorable; fuentes: {FILING}]", labels)
    assert "favorable" in other  # only the parts print their scale otherwise


@pytest.mark.parametrize("fence", ["```", "~~~"])
def test_a_heading_inside_a_fence_is_not_the_heading_of_the_parts(fence):
    assert "parts_heading_missing" in findings(f"{fence}\n{HEADING}\n{fence}\n", run_with())
    assert "parts_heading_missing" in findings(f"{fence}text\n{HEADING}\n", run_with())  # never closed
    assert "parts_heading_missing" not in findings(f"{fence}\ncode\n{fence}\n\n{HEADING}\n", run_with())
    assert "parts_heading_missing" not in findings(f"<!--\n{fence}\n-->\n{HEADING}\n", run_with())


@pytest.mark.parametrize("key", ["partes.valoracion", "limite.financiera_cautiva"])
def test_check_note_says_which_judgement_of_the_parts_the_table_lacks(key):
    table = "<!-- valor-table:sum_of_parts -->\n| a |\n<!-- /valor-table:sum_of_parts -->\n"

    def missing(text, run):
        return [f.message for f in check_note(text, run).findings if f.code == "judgement_missing"]

    assert any(key in m for m in missing(f"{HEADING}\n\n{table}", run_with()))
    assert any(key in m for m in missing(f"{table}<!-- [juicio: {key}=no_lo_se] -->\n", run_with()))
    assert not any(key in m for m in missing(f"{table}[juicio: {key}=no_lo_se]\n", run_with()))
    assert missing(f"{HEADING}\n\nTexto.\n", run_with()) == []  # no table: nothing to judge yet
    assert missing(table, without_parts()) == []


@pytest.mark.parametrize(("methods", "value", "said", "found"), [
    (("stated", "stated"), "favorable", "", ["judgement_company_only"]),
    (("stated", "stated"), "favorable", "; según la empresa", []),
    (("stated", "market"), "favorable", "", []), (("stated", "stated"), "mixta", "", []),
    (("stated", "book"), "favorable", "", ["judgement_company_only"])])
def test_values_that_are_all_the_company_s_own_are_said_to_be_so(methods, value, said, found):
    run = run_with()
    for entry, method in zip(run["judgements"]["group_parts"], methods, strict=True):
        entry["method"] = method
    marker = f"[juicio: partes.valoracion={value}; fuentes: {FILING}{said}]\n"
    assert codes(marker, run) == found
