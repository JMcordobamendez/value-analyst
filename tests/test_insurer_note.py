"""What the note of an insurer may not say (spec of insurers, H)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from insurer_support import SOLO, analysis, record, records

from valor import banknote, insurernote, notecheck, report
from valor.notecheck import check_note
from valor.printed import qualifier_defs


def codes(text: str) -> list[str]:
    return [p.code for p in insurernote.problems(text, lambda at: True, {})]


FULL = "El ratio combinado, neto de reaseguro y sin descontar, fue del 92,6 %."
SOLVENCY = "El ratio de solvencia del grupo, con la fórmula estándar, es del 181 %."


# twenty sentences a writer of a note may well say, and twenty that the rules must stop
GOOD = [
    FULL,
    "El ratio combinado fue del 92,6 %: la empresa lo da neto de reaseguro y con descuento.",
    "El ratio de solvencia individual, con la fórmula estándar, es del 183 %.",
    "El ratio de solvencia del grupo, calculado con un modelo interno parcial, es del 181 %.",
    f"## 1. Negocio\n\n{FULL}\n\nDespués el ratio combinado bajó.",
    "## 4. Cifras\n\n<!-- valor-table:metrics_insurer -->\n| Ratio combinado | 92,6 % |\n"
    "<!-- /valor-table:metrics_insurer -->\n",
    "De 2022 a 2025 los ingresos por seguro crecieron un 20 %.",
    "Las primas brutas emitidas crecieron un 40 % desde 2018.",
    "Entre 2019 y 2023 los dividendos crecieron un 5 % al año.",
    "Las acciones en circulación bajaron un 3 % desde 2019.",
    "Entre 2018 y 2021 las primas crecieron un 5 %, todavía con la norma antigua.",
    "Las cifras anteriores a 2022 siguen la norma antigua y no se comparan con las de ahora.",
    "El flujo de caja libre no se calcula en una aseguradora porque mezcla el dinero de los asegurados.",
    "No usamos el ROCE ni el EV: en una aseguradora la deuda es parte del negocio.",
    "El EV carece de sentido para una aseguradora.",
    "La rentabilidad sobre el patrimonio de 2025 fue del 22,5 %.",
    "El margen técnico medio de 2022–2025 fue del 5,0 %, con su peor año en 2023.",
    "La reserva ve un valor de eventos y no los detalla.",
    "La empresa dice: [dato: A1, p. 3; «el ratio combinado mejora»]",
    "El dinero de los asegurados creció un 8 % en 2025.",
]
RATIO, GROWTH, RULED = "insurer_ratio_unqualified", "insurer_growth_across_break", "insurer_measure_ruled_out"
BAD = [
    (RATIO, "El ratio combinado de 2025 fue del 92,6 %."),
    (RATIO, "La empresa cerró el año con un ratio combinado del 92,6 %, neto de reaseguro."),
    (RATIO, "Su ratio combinado, sin descontar, se quedó en el 92,6 %."),
    (RATIO, "El ratio de solvencia se quedó en el 183 %."),
    (RATIO, "El ratio de solvencia del grupo es del 181 %."),
    (RATIO, "Con la fórmula estándar, el ratio de solvencia es del 183 %."),
    (RATIO, "Los ratios combinados de estos años se movieron entre el 92,6 % y el 104,1 %."),
    (GROWTH, "Entre 2019 y 2025 las primas crecieron un 30 %."),
    (GROWTH, "El beneficio se ha duplicado desde 2019 y ya es 2 veces el de entonces."),
    (GROWTH, "Los ingresos por seguro pasaron de 900 millones en 2020 a 1.300 millones en 2025."),
    (GROWTH, "La siniestralidad mejoró 5 puntos entre 2021 y 2025."),
    (GROWTH, "La rentabilidad sobre el patrimonio subió del 8 % en 2020 al 22 % en 2025."),
    (GROWTH, "El resultado técnico cayó un 40 % de 2021 a 2022."),
    (GROWTH, "El patrimonio ha aumentado un 25 % desde 2018."),
    (GROWTH, "Las provisiones subieron un 12 % entre 2021 y 2023."),
    (RULED, "El flujo de caja libre fue de 120 millones."),
    (RULED, "Cotiza a 8 veces EV/EBIT."),
    (RULED, "Su ROCE del 15 % es bueno."),
    (RULED, "El FCF no acompaña al beneficio."),
    (RULED, "La caja libre cubre de sobra el dividendo."),
]


# written after the code, to try it: seven of the first list of bad ones escaped it (and one more asked for
# the net debt, which the spec does not rule out of a note)
LATER_GOOD = [
 "Medimos el ratio combinado tal como lo da la empresa: descontado y después de reaseguro, un 91 %.",
 "El ratio de solvencia (modelo interno; perímetro del grupo) terminó el año en el 205 %.",
 "Desde 2022 los ingresos por seguro han crecido un 28 %.",
 "El dividendo por acción ha subido un 60 % desde 2019, de 0,25 a 0,40 euros.",
 "En 2020 la empresa salió a bolsa; en 2025 las primas brutas emitidas crecieron un 9 %.",
 "Desde 2015 cotiza en Madrid y su patrimonio es hoy de 900 millones.",
 "Tampoco calculamos la caja libre, puesto que el dinero cobrado es de los asegurados.",
 "La empresa no tiene sentido analizarla con el EV/EBIT, ya que su deuda forma parte del negocio.",
 "Las cifras de 2021 y 2022 no son comparables, porque en medio cambió la norma contable.",
 "El beneficio de 2025 fue de 180 millones, un 12 % más que en 2024.",
]
LATER_BAD = [
 (RATIO, "La aseguradora presume de un combinado del 88 % y un ratio de solvencia holgado del 210 %."),
 (RATIO, "El combinado ratio se situó en el 94 %, neto de reaseguro."),
 (RATIO, "La solvencia del grupo medida por el ratio de Solvencia II alcanza el 195 %."),
 (GROWTH, "Desde 2020 la compañía ha doblado su beneficio, un 100 % más."),
 (GROWTH, "El valor contable por acción era de 4,10 euros en 2019 y es de 6,30 en 2025, un 54 % más."),
 (GROWTH, "En seis años, de 2019 a 2025, los ingresos por seguro han avanzado un 45 %."),
 (GROWTH, "Frente a 2021, el resultado técnico de 2025 es un 60 % superior."),
 (GROWTH, "La cartera de primas se ha expandido un 35 % respecto a 2018."),
 (RULED, "El flujo libre de caja ronda los 200 millones, aunque no es comparable."),
]


@pytest.mark.parametrize("text", LATER_GOOD)
def test_a_later_good_sentence_passes(text):
    assert codes(text) == []


@pytest.mark.parametrize(("code", "text"), LATER_BAD)
def test_a_later_bad_sentence_is_caught(code, text):
    assert set(codes(text)) == {code}  # a sentence that names both ratios is caught for each


@pytest.mark.parametrize("text", [
    "En 2021 las primas crecieron un 5 % respecto a 2020.",  # both under the old standard
    "Combinado: siniestros y gastos por cada 100 de ingresos.",  # the gloss names no ratio
])
def test_what_the_new_words_must_not_catch(text):
    assert codes(text) == []


def test_a_combined_ratio_called_by_its_short_name_is_one():
    assert [p.token for p in insurernote.problems(
        "La aseguradora presume de un combinado del 88 %.", lambda at: True, {})] == ["ratio combinado"]


def test_there_are_twenty_of_each():
    assert (len(GOOD), len(BAD)) == (20, 20)


@pytest.mark.parametrize("text", GOOD)
def test_a_good_sentence_passes(text):
    assert codes(text) == []


@pytest.mark.parametrize(("code", "text"), BAD)
def test_a_bad_sentence_is_caught(code, text):
    assert codes(text) == [code]


def test_the_tables_of_the_engine_say_nothing():
    found = analysis()
    tables = [report.summary_figures(found), *report.metrics_tables(found).values()]
    assert any("Ratio combinado" in table for table in tables)
    assert codes("\n\n".join(tables)) == []


def test_the_sentences_of_the_engine_pass():
    # the two glosses of a ratio too: a session copies them, and they do not spell its name
    said = [report.COMBINED_GLOSS, report.SOLVENCY_GLOSS, report.CYCLE_SENTENCE,
            report.NEGATIVE_COST_SENTENCE, report.OLD_STANDARD_SENTENCE, report.OLD_STANDARD_NOTE,
            report.MINORITIES_SENTENCE, report.FOR_SALE_SENTENCE, report.MARGIN_GLOSS, report.NET_GLOSS,
            report.NO_SALES_NOTE, report.CONFIDENCE_SENTENCE.format(before=75, after=70)]
    for sentence in said:
        assert codes(sentence) == [], sentence


@pytest.mark.parametrize(("name", "label"), [row[:2] for row in report.METRIC_GROUPS["metrics_insurer"][2]])
def test_a_row_of_the_table_typed_with_its_label_passes(name, label):
    said = codes(f"{label}: 5 % en 2025.")
    # the ratios say what they are when a note types them, as any mention of them
    assert said == ([RATIO] if name in ("combined_ratio", "loss_ratio", "expense_ratio",
                                        "solvency_ratio") else [])


@pytest.mark.parametrize("text", [
    f"## 1. Negocio\n\n{FULL}\n\n## 4. Cifras\n\nEl ratio combinado fue del 92,6 %.",
    "Las primas han crecido un 40 % desde 2018.",
])
def test_each_section_and_a_growth_since_a_year(text):
    assert len(codes(text)) == 1


@pytest.mark.parametrize("sentence", [
    "El beneficio creció un 80 % desde 2018.",
    "Las ganancias se multiplicaron por 2 puntos desde 2019.",
    "El ROE subió del 10 % en 2021 al 22 % en 2025.",
    "La rentabilidad sobre el patrimonio subió 4 puntos desde 2021.",
    "La siniestralidad bajó 5 puntos de 2021 a 2025.",
    "El ratio de gastos bajó 3 puntos desde 2020.",
    "El BPA creció un 40 % desde 2019.",
    "El dinero de los asegurados creció un 30 % desde 2021.",
    "El float creció un 30 % desde 2021.",
    "El valor contable por acción aumentó un 25 % entre 2020 y 2024.",
    "El reaseguro cedido creció un 30 % desde 2020.",
    "Los siniestros bajaron un 3 % desde 2020.",
    "El resultado neto creció un 12 % desde 2019.",
])
def test_every_line_that_changed_with_the_standard_is_read(sentence):
    assert codes(sentence) == ["insurer_growth_across_break"]


def test_the_words_the_engine_prints_for_the_discount_qualify_the_combined_ratio():
    words = qualifier_defs()["discounted"].choices
    assert set(words) == {"yes", "no", "unknown"}
    for said in words.values():
        assert codes(f"El ratio combinado, neto de reaseguro y {said}, fue del 92,6 %.") == [], said


def test_check_note_asks_it_of_an_insurer_only():
    text = "El ROCE es del doce por ciento."
    mine = check_note(text, {"kind": {"kind": "insurer"}})
    assert "insurer_measure_ruled_out" in [f.code for f in mine.findings]
    for run in ({}, {"kind": {"kind": "property_owner"}}, {"kind": {"kind": "nonsense"}}):
        assert "insurer_measure_ruled_out" not in [f.code for f in check_note(text, run).findings]


def test_a_commented_sentence_is_not_read():
    found = check_note("<!-- El ROCE es alto. -->\n", {"kind": {"kind": "insurer"}})
    assert "insurer_measure_ruled_out" not in [f.code for f in found.findings]


def test_what_the_engine_prints_under_the_first_page_and_the_tables_passes_beside_them():
    """Every sentence the report puts around the figures of an insurer, with both ratios recorded and on
    another basis than the net and group ones, copied as it stands into a note."""
    own = {**SOLO, "as_of": "2025-12-31"}
    ratio = record("combined_ratio", 2025, Decimal("0.908"), figure="90.8", reinsurance="net",
                   discounted="yes", accounts="ifrs17", denominator="accounts", other_expenses="out")
    extra = [ratio, record("solvency_ratio_unadjusted", 2025, Decimal("1.5"), **own),
             record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    found = analysis(entries=records(extra=extra))
    def under(table):
        return [line for line in table.splitlines()
                if line and not line.startswith(("|", "<!--", "**", "- Calidad"))]

    page = under(report.summary_figures(found))
    assert f"- {report.COMBINED_GLOSS}" in page and f"- {report.SOLVENCY_GLOSS}" in page
    for line in page:
        assert codes(line) == [], line
    # under a table, two warnings on the combined ratio stand beside the line that says its basis
    part = under(report.metrics_tables(found)["metrics_insurer_1"])
    assert any("la definición anotada no es" in line for line in part)
    assert codes("\n".join(part)) == []


def test_one_rule_eight_picks_the_module_by_the_kind_of_the_run():
    assert notecheck.RULE_OF_KIND == {"bank": banknote, "insurer": insurernote}
    text = "El ratio combinado fue del doce por ciento."
    found = check_note(text, {"kind": {"kind": "insurer"}}).findings
    assert [(f.rule, f.code, f.line) for f in found if f.rule == 8] == [(8, "insurer_ratio_unqualified", 1)]
    assert [f for f in check_note(text, {"kind": {"kind": "bank"}}).findings
            if f.code.startswith("insurer_")] == []


# ---- the second review: forty sentences written before reading the rule ---------------------------

def anchor(ref, year, text):
    return f"<!--valor:{ref}@{year}-->{text}<!--/valor-->"


RESERVES, PARENT, PERIOD = "insurer_reserves_unproved", "basis_mixed", "period_mixed"
NET = "neto de reaseguro y sin descontar"
SECOND_GOOD = [
    "No publica el ratio combinado, así que no podemos juzgar su suscripción.",
    "Un ratio combinado por debajo del 100 % indica que la suscripción gana dinero.",
    "Con un ratio combinado por encima del 100 % la suscripción pierde dinero.",
    f"El ratio combinado, {NET}, fue del 91,8 %.",
    f"La siniestralidad, {NET}, fue del 63 %.",
    f"El ratio de gastos, {NET}, fue del 29,4 %.",
    "La siniestralidad por catástrofes fue alta ese año.",
    "La deuda neta sobre EBITDA es de 1,5 veces.",
    "La solvencia individual de la matriz, del 320 %, no es comparable con el 210 % del grupo.",
    "La matriz aporta un 30 % de las primas del grupo y un 40 % del beneficio.",
    "En el primer trimestre de 2026 ganó 100 millones, un 5 % más que en el primer trimestre de 2025.",
    "No sabemos si las reservas son prudentes.",
    "La dirección dice que sus reservas son prudentes.",
    "¿Son prudentes las reservas?",
    "Las reservas son prudentes: liberaron 120 millones de siniestros de años anteriores.",
    "Las reservas parecen prudentes. [juicio: seguros.reservas=prudentes; fuentes: A1]",
    "Las reservas son prudentes. [juicio: seguros.reservas=prudentes; fuentes: A1]",
    f"Las primas crecieron de {anchor('metric.insurer_revenue', 2023, '4.000 millones')} a "
    f"{anchor('metric.insurer_revenue', 2025, '5.200 millones')}.",
]
SECOND_BAD = [
    (GROWTH, f"El ratio combinado, {NET}, pasó del 96,0 % en 2021 al 92,3 % en 2025."),
    (GROWTH, f"Las primas crecieron de {anchor('metric.insurer_revenue', 2021, '4.000 millones')} a "
             f"{anchor('metric.insurer_revenue', 2025, '5.200 millones')}."),
    (GROWTH, "El resultado del seguro se ha duplicado desde 2021."),
    (RESERVES, "Las reservas son prudentes."),
    (RESERVES, "La compañía reserva con prudencia."),
    (RESERVES, "Tiene un colchón de reservas que protege el beneficio de los próximos años."),
    (RESERVES, "Sus provisiones son prudentes desde 2015."),
    (RATIO, "Su siniestralidad fue del 63 % en 2025."),
    (RATIO, "El ratio de gastos se situó en el 29,4 % en 2025."),
    (RATIO, "El ratio combinado neto, sin descontar, fue del 91,8 %."),
    (RATIO, "Su ratio combinado fue del 100 % en 2025."),
    (PARENT, "La solvencia del grupo es del 210 % y la de la matriz del 320 %, ambas con fórmula estándar."),
    (PARENT, "La matriz tiene una solvencia mejor que la del grupo: un 320 %."),
    (PERIOD, "Las primas del tercer trimestre de 2025 ascienden a 1.300 millones, frente a 5.000 millones "
             "en 2024."),
    (RULED, "El ROIC de la aseguradora fue del 14 % en 2025."),
    (RULED, "Su margen bruto creció hasta el 38 % en 2025."),
]


# how reports name a part of a year by its months
SECOND_GOOD += [f"En los primeros {n} meses de 2026 ganó 100 millones, un 5 % más que en los primeros {n} "
                f"meses de 2025." for n in ("tres", "seis", "nueve")]
SECOND_BAD += [(PERIOD, f"En los primeros {n} meses de 2026 el ratio de gastos, {NET}, fue del 28 %, frente "
                        "al 30 % de 2025.") for n in ("tres", "seis", "nueve")]


@pytest.mark.parametrize("text", SECOND_GOOD)
def test_a_good_sentence_of_the_second_review_passes(text):
    assert codes(text) == []


@pytest.mark.parametrize(("code", "text"), SECOND_BAD)
def test_a_bad_sentence_of_the_second_review_is_caught(code, text):
    assert codes(text) == [code]


def test_only_the_first_mention_of_a_section_says_the_basis():
    assert codes(f"## 1. Negocio\n\n{FULL}\n\nDespués el ratio combinado fue del 90 %.") == []


def test_the_year_of_an_anchor_is_read_where_the_reader_sees_no_comment():
    text = (f"Las primas crecieron de {anchor('metric.insurer_revenue', 2021, '4.000 millones')} a "
            f"{anchor('metric.insurer_revenue', 2025, '5.200 millones')}.\n")
    found = check_note(text, {"kind": {"kind": "insurer"}}).findings
    assert [f.code for f in found if f.rule == 8] == [GROWTH]
