"""Quotations in another language in the prose: each is a warning and too many are an error (spec
2026-12-26, B2). Whether a quotation is in Spanish is read from its function words; in doubt it is."""

import hashlib

import pytest
from test_notecheck import run

from valor.language import not_spanish
from valor.notecheck import check_note


@pytest.mark.parametrize("text", [
    "We believe that our customers are loyal to the brand",
    "The company has not recognised any impairment of its assets",
    "Management expects no further impairment of the assets",
    "Nous pensons que les loyers sont solides et durables",
    "L'activité des hôtels est restée forte dans toutes les régions",
    "Die Mieten der Gruppe sind im Jahr gestiegen und die Leerstände gesunken",
    "I ricavi della società sono cresciuti nel corso dell'anno",
    "La croissance de la société est restée forte dans les hôtels",
    # English with a Spanish name, or with few function words but «in»
    "We expect the sale of the Torre de la Paz to close",
    "Occupancy rose in Madrid and in Barcelona",
])
def test_another_language_is_told_apart(text):
    assert not_spanish(text)


@pytest.mark.parametrize("text", [
    "Los ingresos por rentas crecieron en todas las oficinas de la cartera",
    "Mantenemos el dividendo",
    # Spanish with a name in English
    "La marca Bank of the West sigue siendo una parte del grupo",
    "El fondo The Bank of New York",
    "La adquisición de Bank of the West sigue en la cartera",
    "Se mantiene la participación en Bank of the West",
    "La adquisición de Bank of the West",
    "La presidenta Ursula von der Leyen lo anunció",
    "El servicio Apple Card y el servicio Apple Pay for the iPhone crecieron",
    # Portuguese and Catalan share too much with Spanish: in doubt, not counted
    "As receitas da empresa cresceram em todos os segmentos e não temos dívida",
    "Els ingressos de la companyia han crescut amb força en tots els hotels",
    "Des de l'any passat les vendes han crescut amb força",
    "Les vendes dels hotels van créixer des de l'estiu",  # «les» and «des» are French words too
    # a row of a table has too few words to tell
    "Rental income 289,972 126,592 82,697 37,977",
    "Total of 289,972 126,592",
    "",
])
def test_in_doubt_a_text_is_not_counted(text):
    assert not not_spanish(text)


# ---- check-note --------------------------------------------------------------------------------------

DOC = "web-aaaaaaaaaaaa"
ENGLISH = "We believe that our customers are loyal to the brand"
SPANISH = "Los clientes de la marca vuelven a comprar en sus tiendas"


@pytest.fixture
def world(tmp_path):
    path = tmp_path / "source.txt"
    path.write_text(f"{ENGLISH}.\n{SPANISH}.\n", encoding="utf-8")
    found = run()
    found["snapshots"] = [{"id": DOC, "text_path": str(path),
                           "text_sha256": hashlib.sha256(path.read_bytes()).hexdigest()}]
    return found


def quoting(*quotes):
    return "\n\n".join(f"Dice «{quote}» [cita: {DOC}]." for quote in quotes) + "\n"


def test_a_quotation_in_another_language_is_a_warning_that_says_what_to_do(world):
    result = check_note(quoting(ENGLISH, SPANISH), world)
    assert result.ok and result.findings == []
    (warning,) = result.warnings
    assert (warning.code, warning.line, warning.token) == ("quotation_not_in_spanish", 1, f"«{ENGLISH}»")
    assert "in Spanish" in warning.message and "[dato: <documento>, <lugar>; «<pasaje>»]" in warning.message


def test_twelve_foreign_quotations_are_allowed_and_thirteen_are_not(world):
    twelve = check_note(quoting(*[SPANISH] * 20, *[ENGLISH] * 12), world)
    assert twelve.ok and len(twelve.warnings) == 12
    thirteen = check_note(quoting(*[ENGLISH] * 13), world)
    assert not thirteen.ok and len(thirteen.warnings) == 13
    (finding,) = thirteen.findings
    assert (finding.code, finding.line, finding.token) == ("too_many_foreign_quotations", 25, "13")
    assert "12" in finding.message and "in Spanish" in finding.message
    (more,) = check_note(quoting(*[ENGLISH] * 15), world).findings
    assert (more.line, more.token) == (25, "15")  # one finding, where the limit is passed


def test_a_quotation_the_page_does_not_print_is_not_counted(world):
    hidden = f"<!-- Dice «{ENGLISH}» [cita: {DOC}]. -->\n"
    result = check_note(hidden, world)
    assert result.warnings == []


def test_an_english_passage_behind_spanish_prose_is_no_quotation(world):
    result = check_note(f"La clientela vuelve [dato: {DOC}, {DOC}; «{ENGLISH}»].\n", world)
    assert result.ok and result.warnings == []


# ---- what the skill says of it -----------------------------------------------------------------------


def test_the_skill_says_when_the_words_of_another_language_are_kept():
    from test_skill_plan10 import SKILL, flat

    guide = flat(SKILL / "references" / "writing.md", "## Quotations", "## Passages behind the prose")
    for words in ("when the exact words are what is being judged", "`quotation_not_in_spanish`",
                  "`too_many_foreign_quotations`", "more than 12"):
        assert words in guide, words
    assert "in Spanish with a `[dato]` passage" in flat(SKILL / "SKILL.md")


def test_the_skill_says_a_fisher_point_may_rest_on_a_passage_behind_the_prose():
    from test_skill_plan10 import SKILL, flat
    research = flat(SKILL / "references" / "research.md")
    assert "a quoted passage in the same paragraph, with its `[cita: …]` or in a `[dato: …]`" in research
    assert "quotes a passage in its own paragraph, with its `[cita: …]` or in a `[dato: …]`" in research
    template = flat(SKILL / "templates" / "note.md", "### Los quince puntos de Fisher", "[juicio: fisher.p01")
    assert "[dato: id, lugar; «pasaje»]" in template and "[cita: id, lugar]" in template
    rule = flat(SKILL / "SKILL.md", "3. **Every quotation", "4. **Every judgement")
    assert "supports a Fisher point answered" in rule
