"""The names of the sources on the printed page, and the tags of the note in words."""

import pytest

from valor.printrefs import Label, labels_of, name_problem, plain, safe_href, segments

HASH = "75772d9e6be3194730f5aca96ff333bfbbabe59dfb862058ec18cda7c57338b0"
ESEF = "959800HA3LTSBZZ63N37-2025-12-31-ESEF-ES-0"
LABELS = {HASH: Label("Cuentas 2025", "https://example.com/a.pdf#x", True),
          "web-2900514316a8": Label("example.com, 2026-10-29", "https://example.com/news")}


def said(text, labels=LABELS):
    return [(s.kind, s.text, s.url) for s in segments(text, labels)]


def test_a_citation_prints_the_name_and_the_place_and_opens_the_page_of_the_pdf():
    assert said(f"Dice «uno dos» [cita: {HASH}, p. 58].") == [
        ("text", "Dice «uno dos» ", None),
        ("cite", "[Cuentas 2025, p. 58]", "https://example.com/a.pdf#page=58"), ("text", ".", None)]


def test_a_web_page_is_linked_whole_because_it_has_no_pages():
    assert said("[cita: web-2900514316a8, p. 3]") == [
        ("cite", "[example.com, 2026-10-29, p. 3]", "https://example.com/news")]


@pytest.mark.parametrize("text", ["[cita: web-000000000000, p. 3]", "[cita: ]", "nada", "web-2900514316a8b"])
def test_what_names_no_source_of_the_run_stays_as_it_was_typed(text):
    assert plain(text, LABELS) == text


def test_with_no_names_nothing_changes():
    text = f"[cita: {HASH}, p. 58] [juicio: foso=ninguno; fuentes: {HASH}]"
    assert plain(text, {}) == text


def test_a_judgement_is_printed_in_words_with_each_source_once():
    text = f"Frase. [juicio: foso=no_lo_se; fuentes: {HASH}, {HASH}, web-2900514316a8; fuente antigua]"
    assert said(text)[-1] == (
        "judgement", "Juicio: no lo sé. Fuentes: Cuentas 2025; example.com, 2026-10-29. Fuente antigua", None)


def test_a_judgement_with_nothing_to_add_prints_nothing_and_leaves_no_space():
    assert plain("Frase [juicio: foso=ninguno].", LABELS) == "Frase."


def test_an_id_alone_becomes_its_name():
    assert said("| web-2900514316a8 |")[1] == ("source", "example.com, 2026-10-29", "https://example.com/news")


def test_the_run_names_its_sources_and_the_name_given_wins():
    run = {"documents": [{"id": ESEF, "kind": "ESEF"}, {"id": "0000320193-23-000106", "kind": "10-K",
                                                       "filed": "2023-11-03"},
                         {"id": HASH, "kind": "pdf_report", "filed": "2026-02-27"}],
           "snapshots": [{"id": "web-2900514316a8", "url": "https://www.example.com/x", "kind": "html",
                          "published": "2026-10-29"}],
           "source_names": {"0000320193-23-000106": "Informe anual 2023"}}
    assert [label.text for label in labels_of(run).values()] == [
        "Cuentas 2025 (ESEF)", "Informe anual 2023", "Informe PDF, 2026-02-27", "example.com, 2026-10-29"]


def test_two_sources_never_print_the_same_name():
    run = {"snapshots": [{"id": f"web-{c * 12}", "url": "https://example.com/" + c, "kind": "html"}
                         for c in "ab"]}
    names = [label.text for label in labels_of(run).values()]
    assert len(set(names)) == 2 and names[0].endswith("(aaaaaa)")


def test_an_address_cannot_leave_its_attribute():
    assert not set('"<> \'') & set(safe_href('https://e.com/a"b<c> d\'e'))


@pytest.mark.parametrize("name", ["ab", "x" * 61, "Cuentas [1]", "Cuentas «1»", "a|b c", "dos  espacios",
                                  "línea\notra", "**fuerte**", " Cuentas", "Cuentas <b>"])
def test_a_name_is_short_plain_words(name):
    assert name_problem(name, "1")


def test_a_number_of_a_name_has_to_be_in_the_source():
    assert name_problem("Cuentas 2025", "ejercicio 2025, página 3") is None
    assert "2026" in name_problem("Cuentas 2026", "ejercicio 2025")
    assert name_problem("Cuentas 2025", "referencia 120256") is not None  # a part of another number
