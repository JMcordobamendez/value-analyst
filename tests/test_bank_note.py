"""Rule 8 of ``check-note`` for a bank (``banknote``): a figure on a basis quotes its own definition, a price
to book is read beside the ROTE, and no two years of a concept are read across a break. Not yet wired into
``check-note``: the module is asked directly."""

from __future__ import annotations

import re

import pytest

from valor import banknote
from valor.printed import catalogue
from valor.references import _entry

SHA = "a" * 64  # the PDF the figures were read in: the id the run lists it under
OTHER = "b" * 64


def cell(value, mark=""):
    return {"value": value, "mark": mark}


def ref(label, kind, years):
    return _entry(label, kind, "currency", "EUR", years, series=True)


def both(label, kind="pct"):
    return ref(label, kind, {"2024": cell("0.124"), "2025": cell("0.127")})


# the labels of the table of a bank (banks plan, Task 9, ``BANK_ROWS``), literal: id -> label
BANK_ROWS = {
    "tangible_equity": "Patrimonio tangible",
    "tbv_per_share": "Valor contable tangible por acción",
    "rote": "ROTE, tras el cupón de los AT1",
    "return_on_assets": "Rentabilidad de los activos",
    "asset_leverage": "Activos / patrimonio tangible",
    "net_interest_on_assets": "Margen de intereses / activos medios",
    "efficiency": "Eficiencia, con tasas y fondos de garantía",
    "efficiency_without_charges": "Eficiencia sin tasas ni aportaciones a fondos",
    "cost_of_risk": "Coste del riesgo",
    "losses_over_margin": "Pérdidas por crédito / margen antes de pérdidas",
    "bad_loan_ratio": "Morosidad, según el banco",
    "coverage": "Cobertura, según el banco",
    "uncovered_bad_loans": "Dudosos menos todas las provisiones / patrimonio tangible",
    "cet1_ratio": "Ratio CET1",
    "cet1_headroom": "Margen sobre el CET1 exigido",
    "cet1_headroom_amount": "Margen sobre el CET1 exigido, en importe",
    "rwa_density": "Activos ponderados por riesgo / activo total (dos perímetros)",
    "lcr": "LCR",
    "loans_to_deposits": "Créditos / depósitos",
    "bond_gap": "Pérdida latente en bonos / CET1",
    "tbv_growth_with_dividends": "Valor contable tangible por acción más dividendos",
    "payout": "Pagado en el año / beneficio",
}
# the labels of the catalogue of a bank (banks plan, Task 3): measure -> label
MEASURES = {
    "customer_loans": "Préstamos a clientes netos, sin bonos",
    "net_interest_income": "Margen de intereses",
    "gross_income": "Margen bruto",
    "loan_impairment": "Pérdidas por deterioro del crédito",
    "operating_costs": "Gastos de explotación, con amortizaciones",
    "regulatory_charges": "Tasas, gravámenes y aportaciones a fondos",
    "rote_printed": "ROTE que publica el banco",
    "efficiency_printed": "Eficiencia que publica el banco",
    "bad_loans": "Dudosos (fase 3)",
    "bad_loan_base": "Exposición sobre la que se mide la morosidad",
    "bad_loan_ratio": "Morosidad que publica el banco",
    "credit_provisions": "Provisiones de crédito, todas",
    "coverage_printed": "Cobertura que publica el banco",
    "refinanced_loans": "Créditos refinanciados",
    "foreclosed_net": "Activos adjudicados netos",
    "cet1_capital": "Capital CET1",
    "risk_weighted_assets": "Activos ponderados por riesgo",
    "cet1_ratio_printed": "Ratio CET1 que publica el banco",
    "cet1_requirement": "CET1 exigido (Pilar 1, Pilar 2 y colchones)",
    "lcr": "LCR que publica el banco",
    "nsfr": "NSFR que publica el banco",
    "insured_deposits": "Depósitos garantizados",
    "bonds_book": "Bonos a coste amortizado, en libros",
    "bonds_fair_value": "Bonos a coste amortizado, a valor razonable",
    "bond_hedges": "Ajuste por coberturas dentro del valor en libros",
}


def passage(measure):
    return f"el informe dice de {measure.replace('_', ' ')} lo que cuenta"


def record(measure, year=2025, page=None, sha=SHA, **more):
    """A record as the run lists it: each measure on its own page, with its own passage."""
    page = page or 10 + list(MEASURES).index(measure)
    return {"measure": measure, "fiscal_year": year, "pdf_sha256": sha,
            "printed": [{"figure": "1", "page": page, "scale": None}], "quotes": [passage(measure)],
            "definition": None, "definition_page": None, **more}


def page_of(measure):
    return 10 + list(MEASURES).index(measure)


def cita(measure, *, document=SHA, page=None, quote=None):
    return f"«{quote or passage(measure)}» [cita: {document}, p. {page or page_of(measure)}]"


def run(records=None, readings=()):
    refs = {f"metric.bank_{name}": both(label) for name, label in BANK_ROWS.items()}
    refs |= {f"printed.{name}": both(label) for name, label in MEASURES.items()}
    refs["market.price_book"] = _entry("P/VC", "times", "", "EUR", {"current": cell("1.5")}, series=False)
    measures = records  # a record for each year, each measure on its page every year
    if records is None:
        measures = [record(m, year) for m in MEASURES for year in (2023, 2024, 2025)]
    return {"references": refs, "kind": {"kind": "bank"},
            "documents": [{"id": SHA, "url": f"pdf:{SHA}"}, {"id": OTHER, "url": f"pdf:{OTHER}"}],
            "judgements": {"printed_measures": measures, "basis_readings": list(readings)}}


def anchor(ref_id, year="2025"):
    at = "" if ref_id.startswith("market.") else f"@{year}"
    return f"<!--valor:{ref_id}{at}-->12,7 %<!--/valor-->"


def codes(text, run_=None, passages=()):
    return [p.code for p in banknote.problems(text, lambda at: True, run_ or run(), passages)]


# ---- a figure on a basis quotes its own definition ---------------------------------------------------------

ON_A_BASIS = [("metric.bank_efficiency", "operating_costs"),
              ("metric.bank_efficiency_without_charges", "regulatory_charges"),
              ("metric.bank_bad_loan_ratio", "bad_loans"), ("metric.bank_cet1_ratio", "cet1_capital"),
              ("metric.bank_lcr", "lcr"), ("printed.efficiency_printed", "efficiency_printed"),
              ("printed.rote_printed", "rote_printed"), ("printed.bad_loan_ratio", "bad_loan_ratio"),
              ("printed.cet1_ratio_printed", "cet1_ratio_printed"), ("printed.lcr", "lcr")]


@pytest.mark.parametrize(("ref_id", "measure"), ON_A_BASIS)
def test_a_figure_on_a_basis_quotes_it(ref_id, measure):
    bare = f"La cifra fue {anchor(ref_id)}."
    assert codes(bare) == ["figure_without_basis"]
    assert codes(f"{bare} {cita(measure)}") == []
    assert codes(f"{bare}\n\n{cita(measure)}") == ["figure_without_basis"]


@pytest.mark.parametrize("measure", ["operating_costs", "regulatory_charges", "efficiency_printed"])
def test_any_of_the_passages_behind_a_computed_figure_is_its_basis(measure):
    assert codes(f"Fue {anchor('metric.bank_efficiency')}. {cita(measure)}") == []


@pytest.mark.parametrize("citation", [
    cita("lcr"),  # the citation of another figure
    cita("operating_costs", page=page_of("lcr")),  # the passage on a page it was not read on
    cita("operating_costs", document=OTHER),  # in another document
    cita("operating_costs", quote="otra frase cualquiera de la misma página"),  # another passage of its page
], ids=["another_figure", "another_page", "another_document", "another_passage"])
def test_the_citation_of_something_else_is_no_definition(citation):
    assert codes(f"Fue {anchor('metric.bank_efficiency')}. {citation}") == ["figure_without_basis"]


def test_one_citation_is_the_basis_of_its_own_figure_only():
    text = f"{anchor('metric.bank_efficiency')} y {anchor('metric.bank_lcr')}. {cita('lcr')}"
    found = banknote.problems(text, lambda at: True, run())
    assert [(p.code, p.token) for p in found] == [("figure_without_basis", "metric.bank_efficiency")]


def test_the_record_of_another_year_is_not_that_figures():
    r = run([record("lcr", 2025)])
    assert codes(f"{anchor('metric.bank_lcr', '2024')} {cita('lcr')}", r) == ["figure_without_basis"]
    both_years = f"{anchor('metric.bank_lcr', '2024')} {anchor('metric.bank_lcr', '2025')} {cita('lcr')}"
    assert codes(both_years, r) == []  # one definition for the two years of a figure said together


def test_the_definition_of_a_record_is_its_passage_too():
    own = record("rote_printed", definition="beneficio entre el patrimonio tangible medio del año",
                 definition_page=352)
    text = f"{anchor('printed.rote_printed')} " \
           f"{cita('rote_printed', page=352, quote='beneficio entre el patrimonio tangible medio')}"
    assert codes(text, run([own])) == []
    # the definition is of its page: cited on the page of the number it is not there
    wrong = f"{anchor('printed.rote_printed')} " \
            f"{cita('rote_printed', quote='beneficio entre el patrimonio tangible medio')}"
    assert codes(wrong, run([own])) == ["figure_without_basis"]


@pytest.mark.parametrize("quote", [
    "EL INFORME DICE DE OPERATING COSTS  lo que cuenta",  # spaces and case are no difference
    "el informe dice de … lo que cuenta",  # pieces of the passage
    f"Como siempre, {passage('operating_costs')} cada año",  # a longer sentence that holds it
], ids=["typography", "ellipsis", "longer"])
def test_a_quotation_of_the_passage_is_read_as_one(quote):
    assert codes(f"{anchor('metric.bank_efficiency')} {cita('operating_costs', quote=quote)}") == []


def test_a_range_of_pages_holds_the_page():
    text = f"{anchor('metric.bank_lcr')} «{passage('lcr')}» [cita: {SHA}, pp. 1-{page_of('lcr')}]"
    assert codes(text) == []


def test_a_document_cited_by_another_id_is_the_same_pdf():
    r = run()
    r["documents"] = [{"id": "0001-26", "url": f"pdf:{SHA}"}]
    assert codes(f"{anchor('metric.bank_lcr')} {cita('lcr', document='0001-26')}", r) == []


def test_the_record_of_the_part_of_a_group_is_not_the_banks():
    other = {**record("lcr"), "company": "Otra"}
    assert codes(f"{anchor('metric.bank_lcr')} {cita('lcr')}", run([other])) == ["figure_without_basis"]


def test_a_citation_the_reader_does_not_see_is_none():
    text = f"{anchor('metric.bank_lcr')} <!-- {cita('lcr')} -->"
    hidden = [m.span() for m in re.finditer(r"<!-- .*? -->", text)]
    found = banknote.problems(text, lambda at: not any(a <= at < b for a, b in hidden), run())
    assert [p.code for p in found] == ["figure_without_basis"]


def test_an_anchor_the_reader_does_not_see_is_none():
    assert banknote.problems(anchor("metric.bank_lcr"), lambda at: False, run()) == []


def test_a_verified_passage_of_that_figure_is_its_basis_too():
    head = f"La LCR fue {anchor('metric.bank_lcr')}. "
    own = f"[dato: {SHA}, p. {page_of('lcr')}; «{passage('lcr')}»]"
    assert codes(head + own, passages=[len(head)]) == []
    assert codes(head + own) == ["figure_without_basis"]  # not verified
    other = f"[dato: {SHA}, p. {page_of('bad_loans')}; «{passage('bad_loans')}»]"
    assert codes(head + other, passages=[len(head)]) == ["figure_without_basis"]


def test_what_is_computed_here_needs_no_basis():
    assert codes(" ".join(anchor(f"metric.bank_{name}") for name in ("rote", "cost_of_risk", "payout"))) == []


# ---- a price is read beside the return ---------------------------------------------------------------------

def test_a_price_is_read_beside_the_return():
    alone = f"Se paga {anchor('market.price_book')} el valor tangible."
    assert codes(alone) == ["price_without_rote"]
    assert codes(f"{alone} Rinde {anchor('metric.bank_rote')}.") == []
    assert codes(f"{alone}\n\nRinde {anchor('metric.bank_rote')}.") == ["price_without_rote"]


def test_a_rote_that_has_no_value_is_not_there():
    r = run()
    r["references"]["metric.bank_rote"] = ref("ROTE", "pct", {"2025": {"value": None, "reason": "x"}})
    text = f"{anchor('market.price_book')} {anchor('metric.bank_rote')}"
    assert codes(text, r) == ["price_without_rote"]


# ---- no two years across a break ---------------------------------------------------------------------------

@pytest.mark.parametrize(("first", "second"), [
    ("metric.bank_cet1_ratio", "metric.bank_cet1_ratio"),
    ("metric.bank_cet1_ratio", "printed.cet1_ratio_printed"),  # computed here, then printed by the bank
    ("printed.cet1_ratio_printed", "metric.bank_cet1_ratio"),
    ("metric.bank_cet1_headroom", "metric.bank_cet1_headroom_amount"),
    ("printed.risk_weighted_assets", "printed.risk_weighted_assets"),
])
def test_a_break_is_crossed_by_concept(first, second):
    text = f"De {anchor(first, '2024')} a {anchor(second, '2025')}. {cita('cet1_capital')} " \
           f"{cita('cet1_ratio_printed')}"
    found = banknote.problems(text, lambda at: True, run())
    assert [p.code for p in found] == ["break_crossed"]
    assert found[0].token == second and "2025" in found[0].message
    assert found[0].at == text.index(f"<!--valor:{second}@2025")


def test_two_concepts_of_two_years_are_no_comparison():
    text = f"{anchor('printed.risk_weighted_assets', '2024')} {anchor('metric.bank_rote', '2025')}"
    assert codes(text) == []
    assert codes(f"{anchor('metric.bank_cet1_headroom', '2025')} "
                 f"{anchor('metric.bank_rwa_density', '2025')}") == []


def test_each_paragraph_compares_on_its_own():
    text = (f"{anchor('metric.bank_cet1_headroom', '2024')}\n\n"
            f"{anchor('metric.bank_cet1_headroom', '2025')}")
    assert codes(text) == []


@pytest.mark.parametrize(("latest", "found"), [(2026, []), (2027, ["break_crossed", "break_crossed"])])
def test_a_change_cuts_once_a_report_is_on_it(latest, found):
    """IFRS 18 moves 2026, but until the 2027 report restates it the whole series is on the old basis."""
    r = run()
    years = {str(y): cell("0.5") for y in range(2025, latest + 1)}
    r["references"] = {"metric.bank_net_interest_on_assets": ref("Margen", "pct", years)}
    text = f"{anchor('metric.bank_net_interest_on_assets', '2025')} " \
           f"{anchor('metric.bank_net_interest_on_assets', '2026')}"
    r["references"]["line.net_interest_income"] = ref("Margen de intereses", "millions", years)
    text += f" {anchor('line.net_interest_income', '2025')} {anchor('line.net_interest_income', '2026')}"
    assert codes(text, r) == found


@pytest.mark.parametrize("name", ["net_interest_on_assets", "losses_over_margin"])
def test_a_ratio_is_cut_with_the_lines_it_is_built_on(name):
    """IFRS 18 moves the two margins: the ratios over them move with them, though no table names them."""
    r = run()
    years = {str(y): cell("0.5") for y in (2025, 2026, 2027)}
    r["references"] = {f"metric.bank_{name}": ref(BANK_ROWS[name], "pct", years),
                       "line.gross_income": ref("Margen bruto", "millions", years)}
    text = f"{anchor(f'metric.bank_{name}', '2025')} {anchor(f'metric.bank_{name}', '2026')}"
    assert codes(text, r) == ["break_crossed"]
    # built on the same line is not the same figure: one year of each compares nothing
    assert codes(f"{anchor(f'metric.bank_{name}', '2025')} {anchor('line.gross_income', '2026')}", r) == []


MERGER = [{"event": "perimeter", "first_fiscal_year": 2025}]


@pytest.mark.parametrize(("first", "second"), [
    ("metric.bank_rote", "printed.rote_printed"), ("metric.bank_rote", "metric.bank_rote"),
    ("printed.customer_loans", "printed.customer_loans"),
    ("metric.bank_coverage", "printed.coverage_printed"),
])
def test_a_merger_cuts_every_total(first, second):
    text = f"{anchor(first, '2024')} y {anchor(second, '2025')}. {cita('rote_printed')}"
    assert codes(text, run(readings=MERGER)) == ["break_crossed"]
    assert codes(text) == []


@pytest.mark.parametrize("name", ["tbv_per_share", "tbv_growth_with_dividends"])
def test_a_merger_cuts_no_figure_per_share(name):
    text = f"{anchor(f'metric.bank_{name}', '2024')} y {anchor(f'metric.bank_{name}', '2025')}."
    assert codes(text, run(readings=MERGER)) == []


def test_a_merger_outside_the_two_years_or_another_reading_cuts_nothing():
    text = f"{anchor('metric.bank_rote', '2024')} y {anchor('metric.bank_rote', '2025')}."
    assert codes(text, run(readings=[{"event": "perimeter", "first_fiscal_year": 2024}])) == []
    assert codes(text, run(readings=[{"event": "ifrs16", "first_fiscal_year": 2025}])) == []


# ---- the engine's own words pass ---------------------------------------------------------------------------

# the fixed words of a bank's report (banks plan, Task 9, and the first page), literal
ENGINE_SENTENCES = [
    "Precio / valor contable tangible", "ROTE, tras el cupón de los AT1",
    "…de dónde sale: rentabilidad de los activos × apalancamiento", "PER, con el beneficio del accionista",
    "Morosidad, según el banco (sobre préstamos y garantías)",
    "CET1 y margen sobre lo exigido (reglas transitorias, 2025-12-31)",
    "Liquidez: LCR (media de doce meses) y créditos / depósitos",
    "El banco publica un ROTE del 19,6 %; aquí es del 18,1 %. Su definición: «…».",
    "Sin tasas ni aportaciones a fondos, la eficiencia pasa del 35,1 % al 36,0 %; con ellas, del 38,4 % "
    "al 36,2 %.",
    "El ROTE incluye el resultado del negocio en venta; los créditos y depósitos de la tabla no lo "
    "incluyen, el capital sí.",
    "La serie no incluye una crisis de crédito: el coste del riesgo no es el de un ciclo completo.",
    "El CET1 aplica reglas transitorias.", "El LCR es del día de cierre, no la media de doce meses.",
    "En un banco no se calculan, porque no significan nada: el FCF, su rentabilidad y los devengos; el valor "
    "de empresa y sus múltiplos, la deuda neta y sus ratios; el EBIT, el EBITDA, los márgenes, el ROCE y el "
    "ROIC; el ratio corriente; la caja neta de Lynch; y el capex.",
]


def test_the_labels_and_phrases_of_the_engine_pass():
    labels = [*BANK_ROWS.values(), *MEASURES.values(), *ENGINE_SENTENCES,
              *(d.label_es for d in catalogue().values())]
    assert codes("\n\n".join(labels)) == []
    assert codes("\n".join(f"| {label} | 1 |" for label in labels)) == []


@pytest.mark.parametrize("name", BANK_ROWS)
def test_a_row_of_the_table_quoted_with_its_label_passes(name):
    own = dict(ON_A_BASIS).get(f"metric.bank_{name}")
    text = f"{BANK_ROWS[name]}: {anchor(f'metric.bank_{name}')}. {cita(own) if own else ''}"
    assert codes(text) == []
