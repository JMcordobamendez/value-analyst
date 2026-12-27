"""What section 11 prints of each question: the answer (its first two sentences), the questions that changed
the note first, the count of them, and the evidence in words (spec 2026-12-26, B1)."""

import json
import re

import pytest
from interrogation_support import backed, question, record
from test_interrogation_cli import ENV, interrogate, prepared
from test_pdfcheck import verdict
from test_pdfreport import RUN, note
from test_skill_plan10 import SKILL, flat

from valor.cli import main
from valor.interrogation import final_outcome, first_sentences, interrogation_tables, printed_order
from valor.pdfreport import build_html
from valor.printed import catalogue

# ---- the cut -----------------------------------------------------------------------------------------

REST = " Tercera frase."


@pytest.mark.parametrize("two", [
    "Sí. Lo dice el informe.",
    "La dueña es Merlin Properties S.A. y cotiza. Lo dice el informe.",
    "Se apoya en p. ej. las ventas. Lo dice el informe.",
    "Vende en EE. UU. y fuera. Allí crece.",
    "Vende en EE. UU. Además crece fuera. Lo dice el informe.",
    "El consejero es J. M. García. Lo dice el informe.",
    "La marca pesa... Y la red también. Lo dice el informe.",
    "La marca pesa… Y la red también. Lo dice el informe.",
    "¿Es un foso? No lo creo.",
    "¡Es un foso! No lo discuto.",
    "La empresa dice «no vendemos. Nunca». El mercado lo cree.",
    "La empresa dice «no vendemos.» El mercado lo cree.",
    "La deuda baja (según la empresa. No auditado). El mercado lo cree.",
    'Dice "no hay deuda. Ninguna" en la carta. El mercado lo cree.',
    "Las ventas suben etc. Madrid pesa. Lo dice el informe.",
    "Es Inditex, S.L.U. Vende ropa. Lo dice el informe.",
    "La Cía. Nacional pesa mucho. Lo dice el informe.",
    "La tienda de la Av. Diagonal y la de Sta. María venden. Lo dice el informe.",
    "La compra al Gral. Motors y a los Hnos. García pesa. Lo dice el informe.",
    "Dice 'no vendemos. Nunca' en la carta. El mercado lo cree.",
    "Dice ‘no vendemos. Nunca’ en la carta. El mercado lo cree.",
    "La deuda baja [según la empresa. No auditado]. El mercado lo cree.",
    "La tienda está en la pta. baja de cada local. Lo dice el informe.",  # an abbreviation of no list
])
def test_the_cut_never_falls_inside_a_sentence(two):
    """A third sentence follows: the answer is exactly what comes before it."""
    assert first_sentences(two + REST) == two


@pytest.mark.parametrize("two", [
    "Sí. Lo firma Fco. Javier García y no la auditora.",
    "La cifra es correcta. Sale de la Ref. Catastral y no prueba nada.",
    "No es así. La vende Kraft Foods Intl. Holdings y no el grupo.",
    "No. Lo dice la nota de Aena, Secc. Segunda, que excluye los hoteles.",
    "Sí. Lo firma el dir. García y no la auditora.",
    "Sí. Lo dicen los arts. Primero y Segundo.",
    "No. Lo dice el inf. Anual de la casa.",
    "Sí. Lo firma Mtnez. Soto por la casa.",  # of no list: a short capitalised word is a doubt
])
def test_a_short_capitalised_word_does_not_cut_the_sentence(two):
    assert first_sentences(two + REST) == two


@pytest.mark.parametrize("abbreviation", ["Dña", "Prof", "Ing", "Fco", "Ref", "Intl", "Secc", "Fdez",
                                          "Ltda", "Fdo", "Cía", "Sta", "Gral", "Hnos", "Av"])
def test_an_abbreviation_of_the_list_may_open_a_sentence(abbreviation):
    two = f"Sí. {abbreviation}. García lo firma."
    assert first_sentences(two + REST) == two


@pytest.mark.parametrize("opening", ["S.L.U", "S.A", "J"])
def test_a_dotted_abbreviation_or_an_initial_may_open_a_sentence(opening):
    two = f"Sí. {opening}. García lo firma."
    assert first_sentences(two + REST) == two


@pytest.mark.parametrize("text,cut", [
    ("Sí. Lo dice el informe. Tercera frase.", "Sí. Lo dice el informe."),
    ("La marca pesa. La red también. Tercera.", "La marca pesa. La red también."),
    ("¿Es un foso? No lo creo. Tercera.", "¿Es un foso? No lo creo."),
    ("La empresa dice «no vendemos.» El mercado lo cree. Tercera.",
     "La empresa dice «no vendemos.» El mercado lo cree."),
    ("La deuda baja. (Según la empresa.) Tercera.", "La deuda baja. (Según la empresa.)"),
    ("Vende en EE. UU. y fuera. Allí crece. Tercera.", "Vende en EE. UU. y fuera. Allí crece."),
    ("La dueña es Merlin S.A. y cotiza. Lo dice el informe. Tercera.",
     "La dueña es Merlin S.A. y cotiza. Lo dice el informe."),
    ("Se apoya en p. ej. Madrid. Lo dice el informe. Tercera.",
     "Se apoya en p. ej. Madrid. Lo dice el informe."),
    ("Lo firma el Sr. García. Lo dice J. Ferrer. Tercera.", "Lo firma el Sr. García. Lo dice J. Ferrer."),
    ("Cotiza en Madrid. La marca pesa. Tercera.", "Cotiza en Madrid. La marca pesa."),
    ("UE. La marca pesa. Tercera.", "UE. La marca pesa."),  # two capitals, not the two of EE. UU.
    ("EE. UU. pesa mucho. Lo dice el informe. Tercera.", "EE. UU. pesa mucho. Lo dice el informe."),
    # in doubt it prints more: the short name may be an abbreviation
    ("Lo sabe Aena. La red pesa. Tercera.", "Lo sabe Aena. La red pesa. Tercera."),
    ("La marca pesa... y la red también. Lo dice el informe. Tercera.",
     "La marca pesa... y la red también. Lo dice el informe."),
    ("Una sola frase.", "Una sola frase."),
    ("Una frase. Y otra sin punto final", "Una frase. Y otra sin punto final"),
    ("Sin punto final", "Sin punto final"),
    ("¿Es un foso? No. La red pesa.", "¿Es un foso? No."),
    ("La marca pesa. ¿Por qué? Por la red.", "La marca pesa. ¿Por qué?"),
    ("La marca pesa. ¡Y cuánto! Por la red.", "La marca pesa. ¡Y cuánto!"),
    ("L'Oréal pesa. La marca también. Tercera.", "L'Oréal pesa. La marca también."),
    ("La marca 'propia' pesa. Crece. Tercera.", "La marca 'propia' pesa. Crece."),
    ("Una.\n\nDos.\n\nTres.", "Una. Dos."),
    ("Una frase. Otra que abre «sin cerrar. Tres. Cuatro.",
     "Una frase. Otra que abre «sin cerrar. Tres. Cuatro."),
    ("", ""),
])
def test_the_first_two_sentences(text, cut):
    assert first_sentences(text) == cut


# ---- the table ---------------------------------------------------------------------------------------

THREE = "La marca retiene al cliente. Las ventas lo muestran. El resto es para el juez."


def mixed():
    """Six questions: one of each outcome, standing ones first in the record."""
    no = backed("sostenida", "no_respaldada", reason="No está en la cita.")
    both = {"nota": "Es amplio.", "contraria": "Es estrecho."}
    return [
        question("q1", ["A"], rounds=[backed()]),
        question("q2", ["B"], rounds=[backed("corregida", "respaldada", change="Rebajado el foso.")]),
        question("q3", ["C"], rounds=[no, backed(answer="Ahora con la cita buena.")]),
        question("q4", ["A"], rounds=[backed("disputada", "disputada", positions=both)]),
        question("q5", ["B"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio."),
        question("q6", ["C"], rounds=[no, no], withdrawn="Si el foso es amplio."),
    ]


def tables_of(questions, run=None):
    rec = record(questions=questions)
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    return rec, finals, interrogation_tables(rec, finals, run or {})


def test_every_question_prints_the_first_two_sentences_of_the_answer_of_its_last_round():
    no = backed("sostenida", "no_respaldada", reason="No está.", answer="La respuesta vieja.")
    _, _, tables = tables_of([question("q1", ["A"], rounds=[no, backed(answer=THREE)])])
    block = "\n".join(tables.values())
    assert "- Pregunta 1, respuesta: La marca retiene al cliente. Las ventas lo muestran.\n" in block
    assert "para el juez" not in block and "respuesta vieja" not in block


def test_the_questions_that_changed_the_note_or_stay_open_come_first_each_group_in_the_record_order():
    rec, finals, tables = tables_of(mixed())
    assert [q["id"] for q in printed_order(rec, finals)] == ["q2", "q5", "q6", "q4", "q1", "q3"]
    block = "\n".join(tables.values())
    rows = [line.split("|") for line in block.splitlines() if re.match(r"\| \d+ \| ", line)]
    assert [(r[1].strip(), r[5].strip()) for r in rows] == [
        ("1", "corregida"), ("2", "no lo sé"), ("3", "no lo sé"), ("4", "disputada"),
        ("5", "sostenida"), ("6", "sostenida")]
    assert "- Pregunta 1, corregida: Rebajado el foso." in block
    assert "- Pregunta 4, disputada. La nota: Es amplio." in block
    assert "- Pregunta 2, a «Lo que no sé»: Si el foso es amplio." in block
    assert "- Pregunta 6, no respaldada: No está en la cita." in block
    assert "- Pregunta 6, respuesta: Ahora con la cita buena." in block


def test_a_line_of_the_first_part_counts_the_questions():
    _, _, tables = tables_of(mixed())
    assert ("- 6 preguntas: 1 cambió el informe, 2 quedan en «no lo sé», 1 sigue abierta, 2 se sostienen"
            in tables["interrogation"])
    _, _, one = tables_of([question("q1", ["A"])])
    assert ("- 1 pregunta: 0 cambiaron el informe, 0 quedan en «no lo sé», 0 siguen abiertas, "
            "1 se sostiene") in one["interrogation"]
    rec, finals, many = tables_of([question(f"q{i}", ["A"], rounds=[backed(answer="Larga. " * 60)])
                                   for i in range(40)])
    assert len(many) > 1
    assert [name for name, b in many.items() if " preguntas: " in b] == ["interrogation_1"]


def changed_along_the_way():
    """A change in the first round, then a question that stands and one that ends in «no lo sé»."""
    change = backed("corregida", "no_respaldada", reason="No está en la cita.", change="Rebajado el foso.")
    return [
        question("q1", ["A"]),
        question("q2", ["B"], rounds=[change, backed()]),
        question("q3", ["C"], rounds=[change, backed("no_lo_se", None)], withdrawn="Si el foso es amplio."),
    ]


def test_a_change_in_any_round_counts_as_a_change_unless_the_question_ends_in_no_lo_se():
    rec, finals, tables = tables_of(changed_along_the_way())
    assert [q["id"] for q in printed_order(rec, finals)] == ["q2", "q3", "q1"]
    assert ("- 3 preguntas: 1 cambió el informe, 1 queda en «no lo sé», 0 siguen abiertas, 1 se sostiene"
            in tables["interrogation"])
    body = build_html(section_eleven(changed_along_the_way()), RUN)
    body = body[body.index("<main>"):]
    first, second = "Cambiaron el informe, quedan en «no lo sé» o siguen abiertas", "Se sostienen</h3>"
    assert body.index(first) < body.index("Corregida: Rebajado el foso") < body.index(second)
    assert body.count('class="q moved"') == 2 and body.count('class="q"') == 1


def test_the_command_answers_the_id_of_each_printed_number(aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"]),
             question("q2", ["B"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    path, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    path.write_text(path.read_text(encoding="utf-8").replace(
        "La cuota de mercado en servicios no la sé.", "La cuota de mercado en servicios no la sé. Si el "
        "foso es amplio.").replace("Apple tiene un foso amplio por su marca.",
                                   "Apple tiene una marca conocida."), encoding="utf-8")
    code, out = interrogate(path, run, capsys)
    assert code == 0 and out["numbers"] == {"1": "q2", "2": "q1"}


# ---- the evidence in words ---------------------------------------------------------------------------

REFERENCES = {
    "line.revenue": {"label": "Ventas", "series": True},
    "avg.roce.last5": {"label": "ROCE medio (last5)", "series": False},
    "stability.roic.stdev": {"label": "ROIC, stdev", "series": False},
    "market.price": {"label": "Precio", "series": False},
    "market.ev_ebit": {"label": "ev_ebit", "series": False},
    "market.ev_adjusted": {"label": "VE adjusted", "series": False},
    "market.ev_adjusted_own_cash": {"label": "VE adjusted (solo caja propia)", "series": False},
    **{f"market.{key}": {"label": key, "series": False}
       for key in ("fcf_yield_adjusted_full", "fcf_yield_adjusted_own_cash_last5",
                   "fcf_normalised_yield_conservative", "unknown_code")},
    "market.ev_pension_associates": {"label": "VE pension_associates", "series": False},
    "graham.passed": {"label": "Graham: passed", "series": False},
    "latest.ltm.revenue": {"label": "revenue (últimos doce meses)", "series": False},
    "latest.quarter.ebit.prior": {"label": "ebit (latest.quarter, prior)", "series": False},
    "latest.market.per_cap_ltm": {"label": "PER (últimos doce meses) (últimos doce meses)",
                                  "series": False},
}
WEB = "web-4eaaf33f27d1"
HASH = "a" * 64
SOURCES = {"references": REFERENCES, "documents": [], "snapshots": [{"id": WEB, "kind": "html"}],
           "source_names": {WEB: "Carta a los accionistas"}}


def said(evidence, run=SOURCES):
    _, _, tables = tables_of([question("q1", ["A"], rounds=[backed(evidence=evidence)])], run)
    printed = "\n".join(tables.values()).splitlines()
    (line,) = [ln for ln in printed if ln.startswith("- Pregunta 1, prueba: ")]
    return line.removeprefix("- Pregunta 1, prueba: ")


@pytest.mark.parametrize("ref,year,words", [
    ("line.revenue", "2023", "Ingresos, ejercicio 2023"),
    ("revenue", "2023", "Ingresos, ejercicio 2023"),
    ("avg.roce.last5", None, "ROCE medio (5 años)"),
    ("stability.roic.stdev", None, "ROIC, desviación típica"),
    ("market.price", None, "Precio"),
    ("market.ev_ebit", None, "VE / EBIT"),
    ("market.ev_adjusted", None, "VE ajustado"),
    ("market.ev_adjusted_own_cash", None, "VE ajustado (solo caja propia)"),
    ("market.ev_pension_associates", None, "VE con pensiones y asociadas"),
    ("market.fcf_yield_adjusted_full", None, "Rentabilidad FCF de caja sobre VE ajustado (periodo completo)"),
    ("market.fcf_yield_adjusted_own_cash_last5", None,
     "Rentabilidad FCF de caja sobre VE ajustado (5 años) (solo caja propia)"),
    ("market.fcf_normalised_yield_conservative", None,
     "Rentabilidad FCF normalizado sobre VE conservador (último ejercicio)"),
    ("market.unknown_code", None, "cifra del motor"),
    ("graham.passed", None, "Criterios de Graham cumplidos"),
    ("latest.ltm.revenue", None, "Ventas (últimos doce meses)"),
    ("latest.quarter.ebit.prior", None, "EBIT, último trimestre, año anterior"),
    ("latest.market.per_cap_ltm", None, "PER (últimos doce meses)"),
    ("line.gone", "2023", "cifra del motor, ejercicio 2023"),
    ("printed.total_debt", "2023",  # removed from the run: the catalogue still names it
     f"{catalogue()['total_debt'].label_es}, ejercicio 2023"),
])
def test_a_figure_is_said_by_its_label_and_year(ref, year, words):
    assert said([{"kind": "valor", "ref": ref, "year": year}]) == words


@pytest.mark.parametrize("name,words", [
    ("passed", "Criterios de Graham cumplidos"), ("covered", "Criterios de Graham evaluados"),
    ("failed", "Criterios de Graham incumplidos"), ("unknown", "Criterios de Graham sin dato"),
    ("of", "Criterios de Graham"),
])
def test_each_count_of_graham_has_its_words(name, words):
    run = {"references": {f"graham.{name}": {"label": f"Graham: {name}", "series": False}}}
    assert said([{"kind": "valor", "ref": f"graham.{name}"}], run) == words


@pytest.mark.parametrize("ref,words", [
    ("latest.quarter.revenue.current", "Ventas, último trimestre, actual"),
    ("latest.ytd.revenue.prior", "Ventas, acumulado del año, año anterior"),
    ("latest.ytd.capex.change", "Capex, acumulado del año, variación"),
])
def test_each_period_of_the_latest_report_has_its_words(ref, words):
    run = {"references": {ref: {"label": ref, "series": False}}}
    assert said([{"kind": "valor", "ref": ref}], run) == words


@pytest.mark.parametrize("page,words", [
    ("share-count-1", "la página citada para el recuento de acciones"),
    ("own-cash-1", "la página citada para la caja propia"),
    ("printed-measure-1", "la página citada para una cifra del informe"),
])
def test_each_cited_page_of_a_judgement_has_its_words(page, words):
    cite = {"kind": "cita", "quote": "x", "source": page, "locator": "p. 7"}
    assert said([cite]) == f"cita en {words}, p. 7"


def test_a_quotation_is_stored_by_the_id_of_its_source_and_its_place():
    cite = {"kind": "cita", "quote": "x", "source": WEB, "locator": "Liquidez"}
    assert said([cite]) == f"cita en {WEB}, Liquidez"
    assert said([cite | {"locator": WEB}]) == f"cita en {WEB}"
    assert said([cite | {"source": "own-cash-1", "locator": "p. 7"}]) == \
        "cita en la página citada para la caja propia, p. 7"
    assert said([cite | {"source": "nadie", "locator": ""}]) == "cita en una fuente citada"


def test_every_figure_of_a_real_run_has_its_words(aapl_world):
    references = aapl_world.run["references"]
    for ref, entry in references.items():
        year = next(iter(entry["values"])) if entry["series"] else None
        words = said([{"kind": "valor", "ref": ref, "year": year}], aapl_world.run)
        assert "cifra del motor" not in words and "\\_" not in words and "_" not in words, (ref, words)


def test_a_source_named_after_the_interrogation_prints_with_its_name_and_link():
    """The order of the skill: section 11 is made first (step 9) and the sources are named later (step 10).
    The stored line keeps the id; the printer puts the name and the link, as for any citation."""
    snapshots = [{"id": WEB, "kind": "html", "url": "https://example.com/a", "tier": "B"}]
    cite = {"kind": "cita", "quote": "x", "source": WEB, "locator": "Liquidez"}
    text = section_eleven([question("q1", ["A"], rounds=[backed(evidence=[cite])])],
                          {"references": {}, "snapshots": snapshots})
    assert f"cita en {WEB}, Liquidez" in text
    body = build_html(text, {**RUN, "snapshots": snapshots, "source_names": {WEB: "Carta a los accionistas"}})
    body = body[body.index("<main>"):]
    assert '<a class="src" href="https://example.com/a">Carta a los accionistas</a>, Liquidez' in body
    assert WEB not in body


def test_a_command_is_never_printed():
    command = {"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "evidence/q1.json",
               "sha256": HASH}
    assert said([command]) == "consulta del motor guardada con el informe"


def test_no_evidence_line_holds_a_reference_a_hash_or_a_command():
    evidence = [{"kind": "valor", "ref": "line.revenue", "year": "2023"},
                {"kind": "cita", "quote": "x", "source": WEB, "locator": WEB},
                {"kind": "command", "argv": ["valor", "find", "x"], "output": "evidence/a.json",
                 "sha256": HASH}]
    words = said(evidence)
    assert not re.search(r"line\.|valor |evidence|json|a{64}", words), words
    assert words.count(WEB) == 1  # the source, which the page names; never the place


# ---- what an answer holds cannot alter the table -----------------------------------------------------

NASTY = ("Con | una barra y «una cita de más de cinco palabras sin fuente» y **negrita** y _guion_ y "
         "`valor gaps` [juicio: foso=ninguno] [cita: nadie, p] [dato: nadie, p; «x»] [externa, no "
         "verificada: x] <b>ojo</b> <http://ejemplo.es> <!-- no --> ⟦ ⟧ &amp; " + "supercalifragilístico" * 12
         + ".\n\n## Otra frase.")


def test_nothing_in_an_answer_alters_the_table_or_reads_as_a_mark(aapl_world, tmp_path, capsys):
    path, run = prepared(aapl_world, tmp_path, capsys, questions=[question("q1", ["A"], rounds=[
        backed(answer=NASTY)])])
    assert interrogate(path, run, capsys)[0] == 0
    assert main(["render-note", str(path), str(run)], env=ENV) == 0
    capsys.readouterr()
    code = main(["check-note", str(path), str(run)], env=ENV)
    out = json.loads(capsys.readouterr().out)
    assert code == 0, out
    assert out["counts"]["judgements"] == 0 and out["counts"]["passages"] == 0
    block = json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    (line,) = [ln for ln in block.splitlines() if ln.startswith("- Pregunta 1, respuesta: ")]
    assert "[" not in line and "<" not in line and "⟦" not in line


def answered(answer):
    _, _, tables = tables_of([question("q1", ["A"], rounds=[backed(answer=answer)])])
    (line,) = [ln for ln in "\n".join(tables.values()).splitlines()
               if ln.startswith("- Pregunta 1, respuesta: ")]
    return line.removeprefix("- Pregunta 1, respuesta: ")


def test_hidden_characters_are_not_printed():
    assert answered("La\u202e marca\u200b pesa\x07.") == "La marca pesa."


def test_a_round_with_no_answer_says_so():
    assert answered("") == "no consta"


def test_an_answer_is_printed_as_it_was_typed_and_opens_no_markdown():
    made = build_html(section_eleven([question("q1", ["A"], rounds=[backed(
        answer="Hay **negrita** y _guion_ y `valor gaps` y una | barra.")])]), RUN)
    assert "<b>Respuesta:</b> Hay **negrita** y _guion_ y `valor gaps` y una | barra." in made


# ---- the printed page --------------------------------------------------------------------------------


def section_eleven(questions, run=None):
    rec = record(questions=questions)
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    blocks = "\n\n".join(interrogation_tables(rec, finals, run or {}).values())
    return note("## 11. Interrogatorio", blocks)


def test_the_page_heads_each_group_and_highlights_the_first():
    made = build_html(section_eleven(mixed()), RUN)
    body = made[made.index("<main>"):]
    first, second = "Cambiaron el informe, quedan en «no lo sé» o siguen abiertas", "Se sostienen"
    assert body.index(first) < body.index("Rebajado el foso") < body.index(second)
    assert body.count(f">{first}<") == 1 and body.count(f">{second}<") == 1
    assert body.count('class="q moved"') == 4 and body.count('class="q"') == 2
    assert ".q.moved {" in made  # the first group is highlighted


def test_the_answer_is_text_and_the_question_and_the_notes_are_smaller():
    body = build_html(section_eleven(mixed()), RUN)
    assert '<p class="ans"><b>Respuesta:</b> Ahora con la cita buena.</p>' in body
    assert body.count('<p class="ask">') == body.count('<p class="ans">') == 6
    assert "<li>Respuesta:" not in body  # never among the small notes
    assert ".q p.ask { font-size: 8pt;" in body and ".q p { font-size: 8.5pt;" in body


def test_a_long_interrogation_in_parts_has_each_heading_once():
    text = section_eleven(realistic())
    assert " — parte 2 de " in text
    body = build_html(text, RUN)
    assert body.count('<h3 class="qgroup">') == 2 and body.count('class="q moved"') == 9


def test_a_table_of_an_older_run_is_not_headed():
    """Without the line that counts, its numbers are in the order of the record: no group to head."""
    text = section_eleven(mixed())
    older = "\n".join(line for line in text.splitlines() if "6 preguntas:" not in line)
    body = build_html(older, RUN)
    assert "qgroup" not in body[body.index("<main>"):] and 'class="q moved"' not in body


def test_a_page_with_one_group_has_one_heading():
    body = build_html(section_eleven([question("q1", ["A"])]), RUN)
    assert "Se sostienen" in body
    assert "Cambiaron el informe, quedan en «no lo sé» o siguen abiertas" not in body


def realistic(count=26):
    """Answers of some eighty words, of which two sentences print; a third of the questions changed."""
    answer = ("La nota sostiene que la marca retiene al cliente porque las ventas del motor crecen en los "
              "últimos ejercicios y los márgenes no bajan cuando sube el coste de los materiales. "
              "El informe anual añade que la red de tiendas propias da un trato que la competencia no "
              "iguala y que la renovación de los clientes es alta. " + "El resto queda para el juez. " * 5)
    out = []
    for i in range(count):
        outcome = [backed("corregida", "respaldada", change="Rebajado el foso, con el matiz de la deuda.",
                          answer=answer)] if i % 3 == 0 else [backed(answer=answer)]
        out.append(question(f"q{i}", [("A", "B", "C")[i % 3]], rounds=outcome) | {
            "text": "¿Qué prueba sostiene el foso amplio y qué cifra del informe lo contradiría?"})
    return out


@pytest.mark.parametrize("before", [0, 9])
def test_the_page_of_a_realistic_interrogation_passes_check_pdf(before):
    text = section_eleven(realistic())
    prose = "\n\n".join(["Párrafo del informe con algo de texto que ocupa sitio. " * 8] * before)
    text = text.replace("## 11.", prose + "\n\n## 11.")
    codes, _ = verdict(text)
    assert codes == []


def test_a_nasty_answer_stays_inside_the_margins_of_the_page():
    codes, _ = verdict(section_eleven([question("q1", ["A"], rounds=[backed(answer=NASTY)])]))
    assert codes == []


# ---- what the skill says of it -----------------------------------------------------------------------


def test_the_guide_says_what_is_printed_of_an_answer_and_in_which_language():
    guide = flat(SKILL / "references" / "interrogation.md")
    for words in ("The answer of a round is written in Spanish", "its first two sentences are the answer",
                  "the rest is for the judge", "`numbers`"):
        assert words in guide, words


def test_the_judge_writes_its_reason_in_spanish():
    assert "Write `reason` in Spanish" in (SKILL.parents[1] / "agents" / "value-judge.md").read_text(
        encoding="utf-8")


# ---- the page says what a thing is, never its record or a model --------------------------------------

JUDGED = {"company": "Acme Corp", "judgements": {
    "overrides": [{"id": 1, "company": "Acme Corp", "line": "Ingresos", "from": "2019-09-28",
                   "to": "2023-09-30"},
                  {"id": 2, "company": "Globex | SA", "line": "Capex", "from": "2020-12-31",
                   "to": "2023-12-31"}],
    "basis_readings": [{"id": 1, "event": "ifrs15", "first_fiscal_year": 2018},
                       {"id": 2, "event": "asc606", "first_fiscal_year": 2019},
                       {"id": 3, "event": "ifrs9", "first_fiscal_year": 2017},
                       {"id": 4, "event": "perimeter", "first_fiscal_year": 2021, "name": "Liberbank"}],
    "share_counts": [{"id": 1, "as_of": "2025-12-31"}],
    "own_cash": [{"id": 1, "fiscal_year": 2025}]}}
LINE_OF_ACCOUNTS = "clasificación de una partida de las cuentas"


def asked(kind, ident, run=JUDGED):
    """What the row says of a mandatory question, after its text."""
    mandatory = question("q1", ["A"]) | {"mandatory": {"kind": kind, "id": ident}}
    _, _, tables = tables_of([mandatory], run)
    (row,) = [ln for ln in "\n".join(tables.values()).splitlines() if ln.startswith("| 1 | ")]
    return row.split(" | ")[1].partition("(obligatoria: ")[2].removesuffix(")")


@pytest.mark.parametrize("kind,ident,words", [
    ("override", 1, f"{LINE_OF_ACCOUNTS}, Ingresos, 2019-09-28 a 2023-09-30"),
    ("override", 2, f"{LINE_OF_ACCOUNTS}, Capex de Globex \\| SA, 2020-12-31 a 2023-12-31"),  # a peer's
    ("basis_reading", 1, "lectura de las cuentas, NIIF 15, desde el ejercicio 2018"),
    ("basis_reading", 2, "lectura de las cuentas, ASC 606, desde el ejercicio 2019"),
    ("basis_reading", 3, "lectura de las cuentas, NIIF 9, desde el ejercicio 2017"),
    ("basis_reading", 4, "lectura de las cuentas, cambio de perímetro, Liberbank, desde el ejercicio 2021"),
    ("share_count", 1, "número de acciones, a fecha 2025-12-31"),
    ("own_cash", 1, "caja propia, ejercicio 2025"),
    ("company_kind", 1, "tipo de empresa"),
    ("override", 9, LINE_OF_ACCOUNTS),  # a record the run no longer lists: the words alone
])
def test_a_mandatory_question_says_what_it_is_about_and_not_its_number(kind, ident, words):
    assert asked(kind, ident) == words


def test_the_table_names_the_auditors_by_number_and_no_model():
    _, _, tables = tables_of([question("q1", ["A", "B"]), question("q2", ["C"])])
    block = "\n".join(tables.values())
    assert "| auditor 1, auditor 2 |" in block and "| auditor 3 |" in block
    for n in (1, 2, 3):
        assert f"- Tesis contraria del auditor {n}: " in block
    assert "- Juez: dicta el veredicto de cada respuesta\n" in block
    assert not re.search(r"sonnet|opus|fable|override|\([a-z]+\)", block.lower()), block


def test_the_auditors_are_told_to_write_for_the_reader():
    words = "write for the reader: no command and no internal word"
    assert words in flat(SKILL / "references" / "interrogation.md")
    for name in ("sonnet", "opus", "fable"):
        assert words in flat(SKILL.parents[1] / "agents" / f"value-auditor-{name}.md"), name
    hole = flat(SKILL / "templates" / "note.md", "{{valor-table:overrides}}", "## 2.")
    assert "cada clasificación de una partida de las cuentas" in hole and "override." not in hole
