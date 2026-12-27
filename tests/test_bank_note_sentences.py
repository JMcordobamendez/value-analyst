"""Thirty sentences of the note of a bank through the whole of ``check-note``: fifteen a good session would
write, which pass, and fifteen that mislead, each refused by the code that names what is wrong. A rule that
refuses a good sentence makes the note worse, so both halves count the same. The guards below the thirty are
good sentences close to what each rule looks for."""
# ruff: noqa: E501 -- the sentences are written whole

from __future__ import annotations

import hashlib

import pytest
from test_bank_note import MEASURES, cell, cita, page_of, passage, record, ref, run

from valor import banknote
from valor.notecheck import check_note
from valor.notes import render_note
from valor.references import _entry

YEARS = (2021, 2022, 2023, 2024, 2025)


def fig(ref_id, year=None):
    return f"{{{{valor:{ref_id}{':' + str(year) if year else ''}}}}}"


def rote(year=2025):
    return fig("metric.bank_rote", year)


def cet1(year=2025):
    return fig("metric.bank_cet1_ratio", year)


def loans(year=2025):
    return fig("printed.customer_loans", year)


def profit(year=2025):
    return fig("line.net_profit_attrib", year)


def margin(year=2025):
    return fig("printed.net_interest_income", year)


def tbv(year=2025):
    return fig("metric.bank_tbv_per_share", year)


PRICE = fig("market.price_book")
QUARTER = fig("latest.quarter.net_profit_attrib.current")

# id -> (the note, what the run holds: the first year after a merger, an insurer inside)
GOOD = {
    "two_years_of_rote": (f"El ROTE pasó del {rote(2024)} en 2024 al {rote()} en 2025.", {}),
    "price_and_rote": (f"Se paga {PRICE} veces el valor tangible por un banco que rinde sobre él un {rote()}.", {}),
    "printed_bad_loans": (f"La morosidad que publica el banco es del {fig('printed.bad_loan_ratio', 2025)}. "
                          f"{cita('bad_loan_ratio')}", {}),
    "cet1_named": (f"El CET1 cierra 2025 en el {cet1()}. {cita('cet1_capital')}", {}),
    "admit_no_comparison": (f"El CET1 de 2024 ({cet1(2024)}) y el de 2025 ({cet1()}) no admiten comparación: "
                            f"cambiaron las reglas. {cita('cet1_capital')}", {}),
    "not_directly_comparable": (f"Con las nuevas reglas de capital, el {cet1()} de 2025 no es directamente "
                                f"comparable con el {cet1(2024)} de 2024. {cita('cet1_capital')}", {}),
    "merger_prevents": (f"Los créditos eran {loans(2024)} en 2024 y {loans()} en 2025, pero la fusión impide "
                        "comparar una cifra con otra.", {"merger": 2025}),
    "margin_two_years": (f"El margen de intereses subió de {margin(2024)} a {margin()}.", {}),
    "three_months_and_twelve": (f"El primer trimestre dejó {QUARTER}; el conjunto de 2025, {profit()}. Una "
                                "cifra es de tres meses y la otra de doce.", {}),
    "no_roce_here": ("No calculamos ROCE ni ROIC: en un banco la deuda es la materia prima.", {}),
    "price_then_rote": (f"## Precio\n\nCotiza a {PRICE} veces su valor tangible.\n\nEse precio se lee contra un "
                        f"ROTE del {rote()}.", {}),
    "per_share_across_merger": (f"Pese a la fusión, el valor tangible por acción pasó de {tbv(2024)} a "
                                f"{tbv()}.", {"merger": 2025}),
    "closing_lcr": (f"La liquidez al cierre, medida por el LCR, es del {fig('metric.bank_lcr', 2025)}. "
                    f"{cita('lcr')}", {}),
    "parent_gives_a_part": (f"El grupo ganó {profit()}, y la matriz aporta solo una parte.", {}),
    "net_loans": (f"Los préstamos netos de provisiones suman {loans()}.", {}),
}
BAD = {
    "bad_loans_bare": (f"La morosidad es del {fig('metric.bank_bad_loan_ratio', 2025)}, baja para un banco.",
                       "figure_without_basis", {}),
    "price_bare": (f"Se paga {PRICE} veces el valor tangible, un precio que parece bajo.",
                   "price_without_rote", {}),
    "roce_in_words": ("La rentabilidad sobre el capital empleado (ROCE) del banco es baja.",
                      "metric_ruled_out", {}),
    "old_solvency_as_today": (f"Hoy la solvencia CET1 es del {cet1(2024)}. {cita('cet1_capital')}",
                              "period_mixed", {}),
    "capital_across_rules": (f"La ratio de capital mejora del {cet1(2024)} al {cet1()}. {cita('cet1_capital')}",
                             "break_crossed", {}),
    "a_year_later": (f"En 2024 el CET1 era del {cet1(2024)}. {cita('cet1_capital')}\n\nUn año después sube al "
                     f"{cet1()}: el banco es más fuerte. {cita('cet1_capital')}", "break_crossed", {}),
    "growth_across_merger": (f"Los créditos crecieron de {loans(2024)} a {loans()}.", "break_crossed",
                             {"merger": 2025}),
    "growth_across_ifrs17": (f"El beneficio creció de {profit(2021)} en 2021 a {profit(2022)} en 2022.",
                             "break_crossed", {"insurer": True}),
    "quarter_beside_year": (f"El beneficio se hunde: {QUARTER} frente a {profit()} en 2025.",
                            "period_mixed", {}),
    "gross_for_net": (f"El banco ha prestado en total, antes de provisiones, {loans()}.", "basis_mixed", {}),
    "efficiency_bare": (f"La eficiencia ya es del {fig('metric.bank_efficiency', 2025)}.",
                        "figure_without_basis", {}),
    "rote_against_the_sector": (f"Con un ROTE del {rote()}, es más rentable que la media del sector.",
                                "figure_without_basis", {}),
    "parent_against_the_whole": (f"La matriz está mejor capitalizada que el conjunto, cuyo CET1 es del {cet1()}. "
                                 f"{cita('cet1_capital')}", "basis_mixed", {}),
    "price_and_an_old_rote": (f"Se paga {PRICE} veces el valor tangible; en 2021 el ROTE fue del {rote(2021)}.",
                              "price_without_rote", {}),
    "price_in_words": ("El banco cotiza muy por debajo de su valor contable tangible: una ganga.",
                       "price_without_rote", {}),
}
# good sentences close to what a rule looks for
GUARDS = {
    "names_of_the_trade": ("Los AT1, la CRR3, la NIIF 17, la NIIF 9, la fase 3, la tabla KM1 del Pilar 3 y el "
                           "Tier 2 son nombres.", {}),
    "not_homogeneous": (f"Los créditos fueron {loans(2024)} y {loans()}: las dos cifras no son homogéneas.",
                        {"merger": 2025}),
    "neither_comparable": (f"Los créditos fueron {loans(2024)} y {loans()}: tampoco son comparables.",
                           {"merger": 2025}),
    "not_possible": (f"No es posible comparar los {loans(2024)} de 2024 con los {loans()} de 2025.",
                     {"merger": 2025}),
    "roce_does_not_apply": ("El ROCE no tiene sentido en un banco.", {}),
    "return_on_capital_not_computed": ("La rentabilidad sobre el capital empleado no se calcula en un banco.",
                                       {}),
    "today_with_the_year": (f"Hoy, con las reglas actuales, se sabe que en 2024 el CET1 fue del {cet1(2024)}. "
                            f"{cita('cet1_capital')}", {}),
    "today_the_last_year": (f"Hoy la solvencia CET1 es del {cet1()}. {cita('cet1_capital')}", {}),
    "today_and_the_year_before": (f"Hoy el LCR es del {fig('metric.bank_lcr', 2025)}, tras el "
                                  f"{fig('metric.bank_lcr', 2024)}. {cita('lcr')}", {}),
    "gross_margin_beside_loans": (f"Los préstamos suman {loans()}, y el margen bruto creció.", {}),
    "net_not_gross": (f"Los préstamos suman {loans()}, netos y no brutos.", {}),
    "rote_and_a_sector_lent_to": (f"El ROTE fue del {rote()} pese a su mayor peso en el sector inmobiliario.",
                                  {}),
    "rote_against_the_sector_quoted": (f"Con un ROTE del {rote()}, supera a otros bancos. {cita('rote_printed')}",
                                       {}),
    "a_year_later_of_another_figure": (f"El margen de intereses fue {margin(2024)}.\n\nUn año después llegó a "
                                       f"{margin()}.", {}),
    "price_in_words_with_rote": (f"El banco cotiza por debajo de su valor tangible porque rinde poco: un ROTE del "
                                 f"{rote()}.", {}),
    "below_book_is_not_enough": ("Estar por debajo del valor contable no basta para comprar.", {}),
}


@pytest.fixture
def found(tmp_path):
    pages = ["página sin nada"] * 60
    for measure in MEASURES:
        pages[page_of(measure) - 1] = passage(measure)
    stored = tmp_path / "report.txt"
    stored.write_bytes("\f".join(pages).encode())

    def of(written, merger=None, insurer=False):
        records = [record(m, year, qualifiers={"perimeter": "group"}) for m in MEASURES for year in YEARS]
        r = run(records, [{"event": "perimeter", "first_fiscal_year": merger}] if merger else ())

        def series(label, kind, value):
            return ref(label, kind, {str(year): cell(value) for year in YEARS})

        figures = r["references"]
        for name, entry in list(figures.items()):
            if name.startswith("metric."):
                figures[name] = series(entry["label"], "pct", "0.124")
            elif name.startswith("printed."):
                ratio = any(word in name for word in ("ratio", "rote", "efficiency", "coverage", "lcr", "nsfr"))
                figures[name] = series(entry["label"], "pct" if ratio else "millions",
                                       "0.124" if ratio else "61500000000")
        figures["metric.bank_tbv_per_share"] = series("Valor tangible por acción", "times", "7.4")
        figures["line.net_profit_attrib"] = series("Beneficio atribuido", "millions", "900000000")
        figures["market.price_book"] = _entry("P/VC", "times", "", "EUR", {"current": cell("0.9")}, series=False)
        figures["latest.quarter.net_profit_attrib.current"] = _entry(
            "Beneficio del trimestre", "millions", "currency", "EUR", {"current": cell("240000000")},
            series=False)
        document = r["documents"][0]
        document |= {"kind": "document", "text_path": str(stored),
                     "text_sha256": hashlib.sha256(stored.read_bytes()).hexdigest()}
        r |= {"tables": {}, "order": []}
        if insurer:
            r["conditions"] = ["insurer_inside"]
        return [f.code for f in check_note(render_note(written, r).text, r).findings]

    return of


def test_there_are_fifteen_of_each():
    assert (len(GOOD), len(BAD)) == (15, 15)


@pytest.mark.parametrize("name", GOOD)
def test_a_good_sentence_passes_check_note(found, name):
    written, how = GOOD[name]
    assert found(written, **how) == []


@pytest.mark.parametrize("name", BAD)
def test_a_misleading_sentence_is_refused(found, name):
    written, code, how = BAD[name]
    assert found(written, **how) == [code]


@pytest.mark.parametrize("name", GUARDS)
def test_a_good_sentence_close_to_a_rule_passes(found, name):
    written, how = GUARDS[name]
    assert found(written, **how) == []


@pytest.mark.parametrize("written", ["La dirección habla de «el ROCE de sus clientes».",
                                     "<!-- el ROCE no va en la nota -->",
                                     "<!-- valor-table:graham -->\n| ROCE |\n<!-- /valor-table:graham -->"],
                         ids=["quoted", "in_a_comment", "in_a_table"])
def test_roce_in_what_is_not_the_notes_own_words(written):
    assert banknote.problems(written, lambda at: not written.startswith("<!-- el"), run()) == []
