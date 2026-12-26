"""The interrogation table printed: its parts must each fit a page, whatever the length of the record
(``INTERROGATION_WRAP`` and ``INTERROGATION_BUDGET`` are estimates; only the real PDF says they hold)."""

import pytest
from interrogation_support import backed, question, record
from test_pdfcheck import verdict
from test_pdfreport import note

from valor import pdfcheck, pdfreport
from valor.interrogation import final_outcome, interrogation_tables

PROSE = "Párrafo del informe con algo de texto que ocupa sitio. " * 8
BAD = ("table_split", "heading_ends_page")


def short_questions(count=30):
    """Short questions with one to three askers, each with one line of evidence."""
    return [question(f"q{i}", ["A", "B", "C"][: 1 + i % 3], rounds=[backed()]) | {"text": f"¿Pregunta {i}?"}
            for i in range(count)]


def long_questions(count=30):
    """Long questions, each with a not-backed reason, a correction and three kinds of evidence."""
    evidence = [{"kind": "valor", "ref": "line.revenue", "year": "2023"},
                {"kind": "cita", "source": "0001628280-26-021198", "locator": "Item 4"},
                {"kind": "cita", "source": "web-4eaaf33f27d1", "locator": "Liquidity and Capital Resources"}]
    no = backed("sostenida", "no_respaldada", reason="Las cifras citadas muestran otra cosa. " * 4)
    again = backed("corregida", "respaldada", change="Rebajado el foso, con el matiz de la deuda. " * 4,
                   evidence=evidence)
    return [question(f"q{i}", ["A", "B", "C"][: 1 + i % 3], rounds=[no, again]) | {
        "text": "¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría? " * 12}
        for i in range(count)]


def section_eleven(questions, before):
    rec = record(questions=questions)
    finals = {q["id"]: final_outcome(q) for q in rec["questions"]}
    blocks = "\n\n".join(interrogation_tables(rec, finals, {}).values())
    return note(*[PROSE] * before, "## 11. Interrogatorio", blocks), len(rec["questions"])


@pytest.mark.parametrize("make", [short_questions, long_questions])
@pytest.mark.parametrize("before", [0, 9])  # the heading at the top of a page, and further down
def test_the_interrogation_printed_never_splits_a_table_nor_leaves_its_heading_at_the_foot(make, before):
    text, _ = section_eleven(make(), before)
    codes, result = verdict(text)
    assert [c for c in codes if c in BAD] == []
    assert len([n for n in result.tables if n.startswith("interrogation_")]) >= 2


def answered_questions(count=26):
    """Realistic ones: answers of some ninety words, of which the two first sentences print (long ones
    here), and every third with a correction."""
    answer = ("La nota sostiene que la marca retiene al cliente porque las ventas del motor crecen en los "
              "últimos ejercicios y los márgenes no bajan cuando sube el coste de los materiales que la "
              "empresa compra. El informe anual añade que la red de tiendas propias da un trato que la "
              "competencia no iguala y que la renovación de los clientes es alta en los mercados "
              "principales. El resto queda para el juez y no se imprime en el informe.")
    fixed = backed("corregida", "respaldada", change="Rebajado el foso, con el matiz de la deuda.",
                   answer=answer)
    return [question(f"q{i}", [("A", "B", "C")[i % 3]],
                     rounds=[fixed if i % 3 == 0 else backed(answer=answer)]) for i in range(count)]


def test_each_part_with_its_answers_still_fits_a_page(monkeypatch):
    """The page prints the parts as one list, but the budget of a part stays true: printed as tables of
    their own, none is split."""
    for module in (pdfcheck, pdfreport):
        monkeypatch.setattr(module, "FLOWING", ())
    text, _ = section_eleven(answered_questions(), 0)
    codes, result = verdict(text)
    assert [c for c in codes if c in BAD] == []
    assert len([n for n in result.tables if n.startswith("interrogation_")]) >= 2
