"""The names of the sources on the printed page, and the tags of the note in words."""

import pytest

from valor.judgements import KEYS
from valor.printrefs import (
    SUBJECTS,
    VALUES,
    Label,
    labels_of,
    name_problem,
    plain,
    safe_href,
    same_name,
    segments,
)
from valor.tokens import numeric_tokens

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
        "judgement", "Foso: no lo sé. Fuentes: Cuentas 2025; example.com, 2026-10-29. Fuente antigua", None)
    voice = said("[juicio: voz.clientes=mixta; muestra=120]")
    assert voice[0][1] == "Voz de los clientes: mixta. Muestra: 120"


def test_a_judgement_with_no_source_is_printed_too_and_never_joins_what_it_parts():
    assert said("Frase. [juicio: foso.confianza=baja]")[-1][1] == "Confianza en el foso: baja"
    for tag, inside in (("foso=ninguno", []), ("voz.clientes=mixta; muestra=120", ["120"])):
        counted = numeric_tokens(plain(f"La nota 4[juicio: {tag}]2050 de ventas", LABELS))
        assert [t.text for t in counted] == ["4", *inside, "2050"]


@pytest.mark.parametrize("after", [", ni gasto", ". Para el control", ".", " o las relaciones", " ; y"])
def test_a_judgement_inside_a_sentence_does_not_break_it(after):
    assert plain(f"los anuncios del plan [juicio: fisher.p02=no_lo_se]{after}", LABELS) == (
        f"los anuncios del plan (Respuesta: no lo sé){after}")


@pytest.mark.parametrize("after", ["", "\nla sabiduría", " La sabiduría", ".5 de ventas", ",5", "2050"])
def test_a_judgement_after_its_sentence_or_beside_a_figure_is_a_line_of_its_own(after):
    assert plain(f"Es prudente. [juicio: foso=ninguno]{after}", LABELS) == (
        f"Es prudente. \nFoso: ninguno\n{after}")


def test_the_judgements_of_a_bank_are_printed_in_words():
    assert "Depósitos: volátiles" in plain("[juicio: banca.depositos=volatiles]", LABELS)
    assert "Provisiones: justas" in plain("[juicio: banca.provisiones=justas]", LABELS)


def test_every_judgement_a_note_may_make_has_words_for_its_subject_and_a_strange_one_stays():
    assert set(SUBJECTS) == set(KEYS)
    assert not [v for values in KEYS.values() for v in values if "_" in v and v not in VALUES]
    assert plain("[juicio: nada=ninguno]", LABELS) == "[juicio: nada=ninguno]"


@pytest.mark.parametrize("text", ["3.web-2900514316a8", "web-2900514316a8.2050", "web-2900514316a8/2",
                                  "https://e.com/web-2900514316a8"])
def test_an_id_that_its_name_could_join_to_other_digits_or_that_is_part_of_an_address_stays(text):
    assert plain(text, LABELS) == text


def test_an_id_alone_becomes_its_name():
    assert said("| web-2900514316a8 |")[1] == ("source", "example.com, 2026-10-29", "https://example.com/news")


def test_the_run_names_its_sources_and_the_name_given_wins():
    run = {"documents": [{"id": ESEF, "kind": "ESEF"}, {"id": "0000320193-23-000106",
                                                       "kind": "sec_filing", "filed": "2023-11-03"},
                         {"id": "0000320193-24-000123", "kind": "sec_filing", "filed": "2024-11-01"},
                         {"id": HASH, "kind": "pdf_report", "filed": "2026-02-27"}],
           "snapshots": [{"id": "web-2900514316a8", "url": "https://www.example.com/x", "kind": "html",
                          "published": "2026-10-29"}],
           "source_names": {"0000320193-23-000106": "Informe anual 2023"}}
    assert [label.text for label in labels_of(run).values()] == [
        "Cuentas 2025 (ESEF)", "Informe anual 2023", "Informe SEC, 2024-11-01", "Informe PDF, 2026-02-27",
        "example.com, 2026-10-29"]


def named(*ids, **more):
    return [label.text for label in labels_of({"documents": [{"id": i} for i in ids], **more}).values()]


def test_the_accounts_are_named_by_the_fiscal_year_of_the_tables():
    assert named("959800HA3LTSBZZ63N37-2025-01-31-ESEF-ES-0") == ["Cuentas 2024 (ESEF)"]


def test_two_sources_never_print_the_same_name():
    lei = "959800HA3LTSBZZ63N37"
    pages = [{"id": f"web-{c * 12}", "url": "https://example.com/" + c, "kind": "html"} for c in "ab"]
    assert named(snapshots=pages) == [f"example.com, sin fecha (web-{c * 12})" for c in "ab"]
    assert named(f"{lei}-2023-12-31-ESEF-GB-0", f"{lei}-2023-12-31-UKSEF-GB-0") == [
        "Cuentas 2023 (ESEF)", "Cuentas 2023 (UKSEF)"]
    assert named(f"{lei}-2024-04-01-ESEF-NL-0", f"{lei}-2024-12-31-ESEF-NL-0") == [
        "Cuentas 2024 (ESEF), cierre 2024-04-01", "Cuentas 2024 (ESEF), cierre 2024-12-31"]
    twice = named(f"{lei}-2023-12-31-ESEF-NL-0", f"{lei}-2023-12-31-ESEF-NL-1")
    assert len(set(twice)) == 2 and all(lei in name for name in twice)
    given = {pages[0]["id"]: "example.com, sin fecha"}  # the name given stays: the other one moves away
    assert named(snapshots=pages, source_names=given) == [
        "example.com, sin fecha", f"example.com, sin fecha ({pages[1]['id']})"]


def test_a_judgement_on_two_sources_names_the_two():
    lei = "959800HA3LTSBZZ63N37"
    ids = [f"{lei}-2024-04-01-ESEF-NL-0", f"{lei}-2024-12-31-ESEF-NL-0"]
    text = plain(f"[juicio: foso=amplio; fuentes: {', '.join(ids)}]", labels_of({"documents": [
        {"id": i} for i in ids]}))
    assert "2024-04-01" in text and "2024-12-31" in text


def test_an_address_cannot_leave_its_attribute():
    assert not set('"<> \'') & set(safe_href('https://e.com/a"b<c> d\'e'))


@pytest.mark.parametrize("name", ["ab", "x" * 61, "Cuentas [1]", "Cuentas «1»", "a|b c", "dos  espacios",
                                  "línea\notra", "**fuerte**", " Cuentas", "Cuentas <b>",
                                  "Ventas ✓", "Ventas 1 M EUR P", "Ventas 1 QP½EJ", "Cuen\u200btas",
                                  "Cuen\u202etas", "Crece un diez por ciento", "Objetivo cinco euros",
                                  "Ventas 3,5 P", "Ventas 1.200 PJ", "Margen 12 % PR", "Deuda 4,4x P",
                                  "דוח 1"])
def test_a_name_is_short_plain_words(name):
    assert name_problem(name, "1")


@pytest.mark.parametrize("name", ["Cuentas 2025 PGC", "Informe 2025 de J P Morgan", "Cuentas PGC 2025",
                                  "Resultados 2025, nota de PR", "Cuentas a 31.12.2025 PGC",
                                  "Emisión al 3,5 % de J P Morgan"])
def test_the_initials_of_a_name_are_not_a_mark(name):
    assert name_problem(name, None) is None


def test_a_number_of_a_name_has_to_be_in_the_source():
    assert name_problem("Cuentas 2025", "ejercicio 2025, página 3") is None
    assert "2026" in name_problem("Cuentas 2026", "ejercicio 2025")
    # a part of another number
    for other in ("referencia 120256", "ventas 1.234,5", "1,234", "234,5", "234.500", "2345"):
        assert name_problem("Cuentas 2025" if "2025" in other else "Informe 234", other) is not None
    assert name_problem("Cuentas 2025", None) is None  # a run being loaded: the other rules hold
    assert name_problem("Cuentas ✓", None)


def test_two_names_that_read_the_same_are_the_same():
    assert same_name("Informe anual", "INFORME ANUAL") and same_name("Informe A", "Informe Ａ")
    assert not same_name("Informe anual", "Informe semestral")
