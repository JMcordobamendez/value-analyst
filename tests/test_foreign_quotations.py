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
    "El estreno de This Is It en la cartera",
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


@pytest.mark.parametrize("text", [
    "The Company's customers may cancel their contracts at any time without penalty",
    "Sales to our ten largest customers accounted for approximately half of total revenue",
    "We face intense competition from larger companies with greater resources",
    "Our business depends on a limited number of suppliers",
    "We may not be able to retain key personnel",
    "No single customer represented more than ten percent of revenue",
    "Competition remains intense across all product categories",
    "Occupancy remained stable despite higher vacancy in Madrid",
    "Free cash flow exceeded net income again this year",
    "Demand for our products can fluctuate significantly",
    "Loan to value stood at thirty percent",
    "Like-for-like rents grew faster than inflation",
    "The leases expire over the next five years",
    "No material impairment was recognized",
    "Rents rose as occupancy improved on the year",
    "Each of these risks has grown",
    "More leases may expire",
    "Rents we live for",
])
def test_ordinary_sentences_of_a_report_in_english_are_told_apart(text):
    assert not_spanish(text)


@pytest.mark.parametrize("text", [
    # one word of the list is not enough to tell
    "Management believes pricing power is sustainable",
    "We repurchased shares worth two billion dollars",
    "Goodwill impairment testing requires significant judgment",
    "The board approved a new buyback program",
    "Capital allocation remains our top priority",
    "Customers continue choosing our premium offering",
    "Average debt maturity extended through refinancing",
    # «no» is a Spanish word too
    "Deuda no, caja no",
    "No vendemos seguros on line",
    "No tiene deuda The Walt Disney Company",
    "Compramos The Coca Cola Company of Atlanta",
    "Vendió on line all inclusive",
    # names in Spanish prose: the words that join two capitalised words are part of the name
    "La filial Bank of the West y la filial Bank of New York",
    "Compramos Church and Dwight, Johnson and Johnson y Procter and Gamble",
    "Los ingresos de Bath and Body Works y de Dun and Bradstreet crecieron",
    "Vende bajo Marks and Spencer, Crate and Barrel y Ben and Jerry's",
    "Contrato con der Bank für Sozialwirtschaft",
    "El grupo Compagnie des Alpes et du Mont Blanc",
    "Acuerdo entre House of Fraser and Sports Direct",
    "Participaciones: Pierre et Vacances, Compagnie des Alpes",
    "Hoteles Le Méridien des Bains du Lac",
    "Compra Sociedad Die Zeit und die Welt",
    "Vendió Standard and Poor's of London",
    "Standard and Poor's of London, Macy's of New York",  # the possessive is no word
    "La tienda de The Body Shop at Home en la ciudad",  # the Spanish around an English name outweighs it
    "The Bank of New York",
    "Museum of Modern Art and Design",
    # Catalan
    "La companyia ven les oficines des de fa anys",
    "Vendes les oficines des de fa anys",
    "Les rendes han pujat i les vendes són fortes des de l'abril",
    "Les accions del grup es venen des de gener i no hi ha deute",
    # Latin
    "habeas corpus et cetera est",
    "in dubio pro reo et in fine",
    "et al. in dubio",
    "ius est ars boni et aequi",
    "Pacta sunt servanda et res est",
    "Quod erat demonstrandum est et clarum",
])
def test_a_name_or_a_text_of_a_neighbour_language_is_not_counted(text):
    assert not not_spanish(text)


def test_each_of_these_words_of_english_counts():
    """Any of them beside another makes two: none can be dropped unseen."""
    for word in ("will would which or it they than but an on as has all more over these may again across "
                 "through despite can").split():
        assert not_spanish(f"Prices {word} rise we"), word
    assert not not_spanish("Prices rise we")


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


def test_a_foreign_quotation_of_an_unknown_source_counts_too(world):
    """It fails for its source as well; the limit does not wait for that to be mended."""
    text = quoting(*[ENGLISH] * 13).replace(DOC, "nadie")
    assert "too_many_foreign_quotations" in [f.code for f in check_note(text, world).findings]
