"""Rule 8 of ``check-note`` for a bank (``banknote``): a figure on a basis quotes its own definition, a price
to book is read beside the ROTE, and no two years of a concept are read across a break. The module is asked
directly; the last part asks ``check-note``, which picks it by the kind of the run."""

from __future__ import annotations

import re
from decimal import Decimal

import pytest

from valor import banknote, notecheck
from valor.judgements import check as check_judgements
from valor.notecheck import check_note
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

ON_A_BASIS = [("metric.bank_efficiency", "regulatory_charges"),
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
    assert codes(f"Fue {anchor('metric.bank_efficiency_without_charges')}. {cita(measure)}") == []


@pytest.mark.parametrize("measure", ["operating_costs", "efficiency_printed"])
def test_a_ratio_with_levies_needs_the_passage_of_the_levies(measure):
    """Bankinter prints its ratio without levies: that definition is not the basis of ours, which has them."""
    found = codes(f"Fue {anchor('metric.bank_efficiency')}. {cita(measure)}")
    assert found == ["figure_without_basis"]
    assert codes(f"Fue {anchor('metric.bank_efficiency')}. {cita('regulatory_charges')}") == []


@pytest.mark.parametrize("citation", [
    cita("lcr"),  # the citation of another figure
    cita("regulatory_charges", page=page_of("lcr")),  # the passage on a page it was not read on
    cita("regulatory_charges", document=OTHER),  # in another document
    cita("regulatory_charges", quote="otra frase cualquiera de la misma página"),  # another of its page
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


def test_the_basis_is_that_of_the_latest_year_said():
    old = record("lcr", 2024, quotes=["el colchón de liquidez de dos mil veinticuatro"])
    new = record("lcr", 2025, quotes=["el colchón de liquidez de dos mil veinticinco"])
    said = f"{anchor('metric.bank_lcr', '2024')} {anchor('metric.bank_lcr', '2025')}"
    of_old = cita("lcr", quote="el colchón de liquidez de dos mil veinticuatro")
    of_new = cita("lcr", quote="el colchón de liquidez de dos mil veinticinco")
    assert codes(f"{said} {of_old}", run([old, new])) == ["figure_without_basis"] * 2  # one for each anchor
    assert codes(f"{said} {of_new}", run([old, new])) == []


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
    "EL INFORME DICE DE REGULATORY CHARGES  lo que cuenta",  # spaces and case are no difference
    "el informe dice de … lo que cuenta",  # pieces of the passage
    f"Como siempre, {passage('regulatory_charges')} cada año",  # a longer sentence that holds it
], ids=["typography", "ellipsis", "longer"])
def test_a_quotation_of_the_passage_is_read_as_one(quote):
    assert codes(f"{anchor('metric.bank_efficiency')} {cita('regulatory_charges', quote=quote)}") == []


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
    assert codes(f"{alone}\n\nRinde {anchor('metric.bank_rote')}.") == []  # same section
    assert codes(f"{alone}\n\n## Otra\n\nRinde {anchor('metric.bank_rote')}.") == ["price_without_rote"]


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
    ("printed.gross_income", "printed.gross_income"),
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


# ---- the measure of the module: twenty that compare what cannot be compared, and twenty good ones ----------

WRITTEN = re.compile(r"<([a-z][\w.]+)(?:@(\d{4}))?>|<(cita|dato):(\w+)>")
YEARS = (2017, 2021, 2022, 2023, 2024, 2025)
ASSETS = Decimal(1_000_000_000)
QUALIFIERS = {"bad_loans": {"base": "all_exposures"}, "bad_loan_base": {"base": "all_exposures"},
              "bad_loan_ratio": {"base": "all_exposures"}, "lcr": {"average": "twelve_months"},
              **{m: {"rules": "transitional"} for m in ("cet1_capital", "risk_weighted_assets",
                                                        "cet1_ratio_printed")}}


def case(written, *, merger=None, insurer=False, total_assets=True, **changed):
    """``written``: the note, with ``<id@year>`` for a figure and ``<cita:m>`` for the passage of ``m``.
    ``changed``: ``measure_year=qualifiers`` for the records that are on another basis."""
    records = [record(m, year, qualifiers={"perimeter": "group", **QUALIFIERS.get(m, {}),
                                           **changed.get(f"{m}_{year}", {})})
               for m in MEASURES for year in YEARS]
    if insurer:  # True: a bank with an insurer inside; a text: that share of its total assets
        share = Decimal("0.05" if insurer is True else insurer)
        records.append(record("customer_loans", 2025)
                       | {"measure": "insurance_liabilities", "value": str(share * ASSETS)})
    r = run(records, [{"event": "perimeter", "first_fiscal_year": merger}] if merger else ())
    if total_assets:
        r["references"]["line.total_assets"] = ref("Activo total", "millions",
                                                   {str(y): cell(str(ASSETS)) for y in YEARS})
    r["references"] |= {
        "latest.market.price_book": _entry("P/VC (últimos doce meses)", "times", "", "EUR",
                                           {"current": cell("1.5")}, series=False),
        "line.net_profit_attrib": both("Beneficio atribuido", "millions"),
        "line.total_equity": both("Patrimonio neto", "millions")}

    def put(m):
        if m[3] == "cita":
            return cita(m[4])
        if m[3] == "dato":
            return f"9 [dato: {SHA}, p. {page_of(m[4])}; «{passage(m[4])}»]"
        return anchor(m[1], m[2]) if m[2] else f"<!--valor:{m[1]}-->1,5<!--/valor-->"

    text = WRITTEN.sub(put, written)
    return text, r, [m.start() for m in re.finditer(r"\[dato:", text)]


def found_in(written, **how):
    text, r, passages = case(written, **how)
    return codes(text, r, passages)


CET1 = "<metric.bank_cet1_ratio@{}>"
PCET1 = "<printed.cet1_ratio_printed@{}>"
Q = "<latest.quarter.net_profit_attrib.current>"
YEAR = "<line.net_profit_attrib@2025>"

CANNOT = [
    ("break_crossed|basis_mixed", "cet1_same_year",
     f"La ratio CET1 que calculamos, {CET1.format(2025)}, queda por debajo de la que publica el banco, "
     f"{PCET1.format(2025)}. <cita:cet1_capital> <cita:cet1_ratio_printed>", {}),
    ("basis_mixed", "cet1_published_first",
     f"El banco publica una ratio CET1 del {PCET1.format(2023)}; con sus cifras sale un {CET1.format(2023)}. "
     "<cita:cet1_capital> <cita:cet1_ratio_printed>", {}),
    ("basis_mixed", "parent_record",
     "La LCR de la matriz en 2024, <printed.lcr@2024>, no llegaba a la de 2025, <printed.lcr@2025>. "
     "<cita:lcr>", {"lcr_2024": {"perimeter": "solo"}}),
    ("basis_mixed", "parent_typed",
     f"En la matriz la ratio CET1 es del 15,1 %, frente al {CET1.format(2025)} del grupo. "
     "<cita:cet1_capital>", {}),
    ("basis_mixed", "parent_quoted",
     "El margen de intereses de las cuentas individuales es de <dato:net_interest_income> y el consolidado, "
     "de <printed.net_interest_income@2025>.", {}),
    ("basis_mixed", "bad_loans_computed",
     "La morosidad pasó del <metric.bank_bad_loan_ratio@2024> al <metric.bank_bad_loan_ratio@2025>. "
     "<cita:bad_loans>",  # the amounts of a year agree on their base (banks plan, ruling 8)
     {"bad_loans_2024": {"base": "loans"}, "bad_loan_base_2024": {"base": "loans"}}),
    ("basis_mixed", "bad_loans_printed",
     "La morosidad que publica el banco, <printed.bad_loan_ratio@2025>, mejora la del año anterior, "
     "<printed.bad_loan_ratio@2024>. <cita:bad_loan_ratio>",
     {"bad_loan_ratio_2024": {"base": "loans_and_guarantees"}}),
    ("basis_mixed", "bad_loans_amounts",
     "Los dudosos eran <printed.bad_loans@2024> y hoy son <printed.bad_loans@2025>.",
     {"bad_loans_2024": {"base": "loans"}}),
    ("period_mixed", "quarter_and_year",
     f"En el primer trimestre ganó {Q}, frente a {YEAR} en todo 2025.", {}),
    ("period_mixed", "year_to_date_and_year",
     f"El beneficio de {YEAR} contrasta con los <latest.ytd.net_profit_attrib.current> de lo que va de año.",
     {}),
    ("period_mixed", "quarter_and_twelve_months",
     f"Los últimos doce meses suman <latest.ltm.net_profit_attrib>; el trimestre, {Q}.", {}),
    ("price_without_rote", "latest_price_alone", "Hoy se paga <latest.market.price_book> el valor tangible.",
     {}),
    ("price_without_rote", "rote_in_another_section",
     "## 3. Precio\n\nCotiza a <market.price_book> veces su valor tangible.\n\n## 4. Rentabilidad\n\n"
     "El ROTE fue <metric.bank_rote@2025>.", {}),
    ("break_crossed", "merger_two_loose_bullets",
     "- En 2024 los créditos eran <printed.customer_loans@2024>.\n\n"
     "- En 2025 ya son <printed.customer_loans@2025>.", {"merger": 2025}),
    ("break_crossed", "merger_two_sentences",
     "El margen bruto fue de <printed.gross_income@2024> antes de la compra. En 2025 llegó a "
     "<printed.gross_income@2025>.", {"merger": 2025}),
    ("break_crossed", "merger_lead_and_list",
     "La evolución del margen de intereses:\n\n- 2024: <printed.net_interest_income@2024>\n\n"
     "- 2025: <printed.net_interest_income@2025>", {"merger": 2025}),
    ("break_crossed", "ifrs9_cost_of_risk",
     "El coste del riesgo bajó de <metric.bank_cost_of_risk@2017> a <metric.bank_cost_of_risk@2025>.", {}),
    ("break_crossed", "ifrs9_losses",
     "Las pérdidas por deterioro fueron <printed.loan_impairment@2017> y ocho años después "
     "<printed.loan_impairment@2025>.", {}),
    ("break_crossed", "ifrs17_rote",
     "El ROTE de 2021, <metric.bank_rote@2021>, era menor que el de 2022, <metric.bank_rote@2022>.",
     {"insurer": True}),
    ("break_crossed", "ifrs17_efficiency",
     "La eficiencia pasó de <metric.bank_efficiency@2021> a <metric.bank_efficiency@2022>. "
     "<cita:regulatory_charges>", {"insurer": True}),
]

GOOD = [
    ("rote_next_paragraph",
     "Se paga <market.price_book> el valor contable tangible.\n\nEl ROTE fue <metric.bank_rote@2025>.", {}),
    ("printed_rote_in_the_section",
     "## 3. Precio\n\nCotiza a <latest.market.price_book> veces.\n\nEl banco publica un ROTE del "
     "<printed.rote_printed@2025>. <cita:rote_printed>", {}),
    ("rules_changed_cet1",
     f"Las reglas cambiaron en 2025: la ratio CET1 de {CET1.format(2024)} y la de {CET1.format(2025)} no son "
     "comparables. <cita:cet1_capital>", {}),
    ("merger_said",
     "El margen bruto de <printed.gross_income@2024> y el de <printed.gross_income@2025> no se pueden "
     "comparar: en medio hubo una fusión.", {"merger": 2025}),
    ("ifrs9_said",
     "La NIIF 9 cambió el cálculo y el coste del riesgo de <metric.bank_cost_of_risk@2017> no es comparable "
     "con el de <metric.bank_cost_of_risk@2025>.", {}),
    ("cet1_across_a_merger",
     f"La ratio CET1 pasó del {CET1.format(2023)} al {CET1.format(2024)} con la fusión. <cita:cet1_capital>",
     {"merger": 2024}),
    ("payout_across_a_merger",
     "Repartió el <metric.bank_payout@2024> del beneficio en 2024 y el <metric.bank_payout@2025> en 2025.",
     {"merger": 2025}),
    ("lcr_across_a_merger", "La LCR bajó de <printed.lcr@2024> a <printed.lcr@2025>. <cita:lcr>",
     {"merger": 2025}),
    ("per_share_across_a_merger",
     "El valor contable tangible por acción subió de <metric.bank_tbv_per_share@2024> a "
     "<metric.bank_tbv_per_share@2025>.", {"merger": 2025}),
    ("our_rote_and_theirs",
     "El ROTE es <metric.bank_rote@2025>; el banco publica <printed.rote_printed@2025> con otra definición. "
     "<cita:rote_printed>", {}),
    ("quarter_against_its_own", f"En el trimestre ganó {Q}, frente a "
     "<latest.quarter.net_profit_attrib.prior> un año antes.", {}),
    ("twelve_months_against_year",
     f"En los últimos doce meses ganó <latest.ltm.net_profit_attrib>, contra {YEAR} en 2025.", {}),
    ("two_balances",
     "El patrimonio al cierre del trimestre, <latest.balance.equity>, supera el de diciembre, "
     "<line.total_equity@2025>.", {}),
    ("parent_with_no_figure",
     "La matriz cobra de sus filiales los dividendos con los que paga a los accionistas del grupo.", {}),
    ("same_base",
     "La morosidad pasó del <printed.bad_loan_ratio@2024> al <printed.bad_loan_ratio@2025>, las dos sobre "
     "toda la exposición. <cita:bad_loan_ratio>", {}),
    ("one_figure_of_the_group",
     "El ROTE del grupo fue <metric.bank_rote@2025>; la matriz no publica el suyo.", {}),
    ("with_and_without_levies",
     "Sin tasas la eficiencia es del <metric.bank_efficiency_without_charges@2025>; con ellas, del "
     "<metric.bank_efficiency@2025>. <cita:regulatory_charges>", {}),
    ("ifrs17_without_an_insurer",
     "El margen bruto subió de <printed.gross_income@2021> a <printed.gross_income@2022>.", {}),
    ("two_paragraphs_across_a_merger",
     "En 2024 los créditos eran <printed.customer_loans@2024>.\n\nLa fusión lo cambió todo.\n\nHoy son "
     "<printed.customer_loans@2025>.", {"merger": 2025}),
    ("a_list_of_one_year",
     "- Créditos: <printed.customer_loans@2025>\n\n- Margen de intereses: <printed.net_interest_income@2025>"
     "\n\n- ROTE: <metric.bank_rote@2025>", {"merger": 2025}),
]


def test_there_are_twenty_of_each():
    assert (len(CANNOT), len(GOOD)) == (20, 20)


@pytest.mark.parametrize(("expected", "written", "how"), [(c, w, h) for c, _, w, h in CANNOT],
                         ids=[c[1] for c in CANNOT])
def test_what_cannot_be_compared_is_caught(expected, written, how):
    found = found_in(written, **how)
    assert len(found) == 1 and found[0] in expected.split("|"), found


@pytest.mark.parametrize(("written", "how"), [c[1:] for c in GOOD], ids=[c[0] for c in GOOD])
def test_a_good_sentence_passes(written, how):
    assert found_in(written, **how) == []


def test_a_bank_with_an_insurer_inside_alone_has_the_break_of_ifrs17():
    text = "El ROTE pasó de <metric.bank_rote@2021> a <metric.bank_rote@2022>."
    assert found_in(text) == []
    assert found_in(text, insurer=True) == ["break_crossed"]
    note, r, _ = case(text)
    r["conditions"] = ["insurer_inside"]
    assert codes(note, r) == ["break_crossed"]


def test_a_report_on_the_new_standard_restates_the_year_it_prints_again():
    """The two years of gross income read in the 2025 report are both on IFRS 17: ``on_new_basis``. Read
    each in the report of its year, they are not."""
    text = "El margen bruto subió de <printed.gross_income@2021> a <printed.gross_income@2022>."
    note, r, _ = case(text, insurer=True)
    assert codes(note, r) == []
    for entry in r["judgements"]["printed_measures"]:
        entry["pdf_sha256"] = str(entry["fiscal_year"]) * 16
    assert codes(note, r) == []  # 2022 as first published: both on the old standard
    for entry in r["judgements"]["printed_measures"]:
        if entry["fiscal_year"] == 2022:
            entry["pdf_sha256"] = "2023" * 16  # printed again, restated, in the report of 2023
    assert codes(note, r) == ["break_crossed"]


def test_an_insurance_record_that_says_there_is_none_is_no_insurer_inside():
    text = "El ROTE pasó de <metric.bank_rote@2021> a <metric.bank_rote@2022>."
    note, r, _ = case(text, insurer=True)
    r["judgements"]["printed_measures"][-1]["effect"] = "absent"
    assert codes(note, r) == []


# ---- an insurer inside: more than 3 % of the total assets, the limit of the check of a bank ----------------

ACROSS_IFRS17 = "El ROTE pasó de <metric.bank_rote@2021> a <metric.bank_rote@2022>."


@pytest.mark.parametrize(("share", "found"), [("0.0301", ["break_crossed"]), ("0.03", []), ("0.01", [])])
def test_ifrs17_cuts_over_three_per_cent_of_the_assets(share, found):
    assert found_in(ACROSS_IFRS17, insurer=share) == found


def test_without_total_assets_an_insurer_cuts():
    assert found_in(ACROSS_IFRS17, insurer="0.01", total_assets=False) == ["break_crossed"]


def test_the_conditions_of_the_run_are_what_the_engine_says():
    """Where the run file carries them, the records are not asked: engine and note say the same."""
    note, r, _ = case(ACROSS_IFRS17, insurer=True)
    r["conditions"] = []
    assert codes(note, r) == []


# ---- six sentences the module was not written against ------------------------------------------------------

def test_the_parent_compared_with_the_group_in_words_needs_one_figure():
    text = "La matriz tiene peor morosidad que el grupo: <printed.bad_loan_ratio@2025>. <cita:bad_loan_ratio>"
    assert found_in(text) == ["basis_mixed"]


def test_comparable_between_banks_says_nothing_of_two_years():
    text = ("Los créditos no son comparables entre bancos, pero aquí suben de <printed.customer_loans@2024> "
            "a <printed.customer_loans@2025>.")
    assert found_in(text, merger=2025) == ["break_crossed"]


def test_what_the_parent_gives_to_the_group_is_no_comparison():
    assert found_in("La matriz aporta al grupo un margen de <printed.net_interest_income@2025>, un 40 % del "
                    "total.") == []


def test_two_paragraphs_are_not_compared():
    """An escape, kept here: to join them would be to guess that the second answers the first."""
    assert found_in("El ratio CET1 publicado, <printed.cet1_ratio_printed@2025>, supera el calculado. "
                    "<cita:cet1_ratio_printed>\n\nAquí sale <metric.bank_cet1_ratio@2025>. "
                    "<cita:cet1_capital>") == []


# ---- the rule joined to check-note: rule 8, and the two judgements of a bank -------------------------------

def anchored(run_, ref_id, year=None):
    shown = run_["references"][ref_id]["values"][year or "current"]["text"]
    return f"<!--valor:{ref_id}{'@' + year if year else ''}-->{shown}<!--/valor-->"


def rule_8(text, run_):
    return [(f.code, f.line) for f in check_note(text, run_).findings if f.rule == 8]


def bank_run(kind="bank"):
    r = run()
    r["kind"] = {"kind": kind}
    return r


def test_check_note_applies_the_rule_of_a_bank():
    r = bank_run()
    text = f"Primera línea.\n\nLa eficiencia fue {anchored(r, 'metric.bank_efficiency', '2025')}."
    assert rule_8(text, r) == [("figure_without_basis", 3)]


@pytest.mark.parametrize("kind", ["general", "property_owner", None])
def test_check_note_applies_it_to_no_other_kind(kind):
    r = bank_run(kind)
    if kind is None:
        del r["kind"]
    assert rule_8(f"La eficiencia fue {anchored(r, 'metric.bank_efficiency', '2025')}.", r) == []


def test_check_note_gives_it_the_verified_passages(monkeypatch):
    given = []
    monkeypatch.setattr(banknote, "problems",
                        lambda text, visible, run_, passages: given.append((passages, visible(0))) or [])
    monkeypatch.setattr(notecheck, "_passages", lambda *a: [7])
    check_note("<!-- oculto -->", bank_run())
    assert given == [([7], False)]


def test_a_figure_ruled_out_is_said_to_be_ruled_out():
    r = bank_run()
    r["references"]["metric.roce"] = ref("ROCE", "pct", {"2025": {"value": None, "reason": "bank_rule"}})
    text = "El ROCE fue <!--valor:metric.roce@2025-->9,0 %<!--/valor-->."
    assert rule_8(text, r) == [("metric_ruled_out", 1)]
    r["references"]["metric.roce"] = ref("ROCE", "pct", {"2025": {"value": None, "reason": "x_not_tagged"}})
    assert rule_8(text, r) == []


@pytest.mark.parametrize(("key", "value", "ok"), [
    ("banca.provisiones", "justas", True), ("banca.depositos", "mixtos", True),
    ("banca.provisiones", "estables", False), ("banca.depositos", "favorable", False)])
def test_the_two_judgements_of_a_bank_have_their_own_words(key, value, ok):
    text = f"[juicio: {key}={value}; fuentes: doc]"
    the_run = {"kind": {"kind": "bank"}, "documents": [{"id": "doc", "url": "https://a.example"}]}
    problems = check_judgements(text, the_run, lambda at: True)[1]
    assert [p.code for p in problems] == ([] if ok else ["judgement_unknown"])


def test_a_judgement_of_a_bank_is_refused_in_another_note():
    text = "[juicio: banca.depositos=estables; fuentes: doc]"
    the_run = {"documents": [{"id": "doc", "url": "https://a.example"}]}
    assert [p.code for p in check_judgements(text, the_run, lambda at: True)[1]] == ["judgement_wrong_kind"]
