"""The first page of an insurer and its fixed sentences (spec of insurers, D)."""

from __future__ import annotations

import re
from decimal import Decimal as D

import pytest
from insurer_support import SOLO, YEARS, analysis, record, records

from valor import report

LABELS = ["Precio / valor contable", "Rentabilidad sobre el patrimonio",
          "PER, con el beneficio entre las acciones", "Margen técnico, neto de reaseguro",
          "Margen técnico medio de 2022–2025 (el peor año, 2023: -6,4 %)",
          "Ratio combinado, según la empresa",
          "Coste del dinero de los asegurados",
          "Siniestros de años anteriores: cambio de la estimación, en puntos de los ingresos",
          "Rentabilidad de las inversiones", "Ratio de solvencia", "Pagado en el año / beneficio",
          "Acciones en circulación, variación anual"]


def page(**given):
    return report.summary_figures(analysis(**given))


def rows(text):
    return [line.split("|")[1].strip() for line in text.splitlines() if line.startswith("| ")][1:]


def test_every_row_is_there_whatever_is_missing():
    found = rows(page(entries=[], changed={"ifrs-full:InsuranceRevenue": {y: "drop" for y in YEARS}}))
    # thirteen: nobody has said whether there are costs of insuring outside the service result
    assert len(found) == 13 and found[0] == LABELS[0]
    assert found[5] == "Margen técnico medio de los años comparables, y el peor"


def test_the_rows_of_the_spec_in_order_with_the_qualifiers_beside_the_figure():
    found = rows(page())
    assert len(found) == len(LABELS)
    for label, expected in zip(found, LABELS, strict=True):
        assert label.startswith(expected), (label, expected)
    assert found[7].endswith("(antes de reaseguro; la empresa no da la parte del reaseguro)")
    assert "perímetro individual" in found[9]


def test_the_sentences_are_there_only_when_true():
    text = page()
    assert report.CYCLE_SENTENCE in text and report.NEGATIVE_COST_SENTENCE in text  # cost -17 %, T = 120
    for absent in (report.OLD_STANDARD_SENTENCE, report.MINORITIES_SENTENCE, "nivel de confianza",
                   "medidas transitorias", "impuestos diferidos"):
        assert absent not in text, absent
    # a year of underwriting loss whose cost is still below zero; the record, equal to the tag, proves the sign
    extra = [record("insurance_finance_result", 2025, 200, rates="excluded"),
             record("reinsurance_result", 2025, -20)]
    found = analysis(entries=records(extra=extra),
                changed={"ifrs-full:InsuranceServiceResult": {2025: -20},
                         "ifrs-full:InsuranceServiceExpensesFromInsuranceContractsIssued": {2025: 1320}})
    series = found["insurer"]["series"]
    for name in ("float_cost", "underwriting_result"):
        assert D(series[name]["2025"]["value"]) < 0, name
    assert report.NEGATIVE_COST_SENTENCE not in report.summary_figures(found)


def test_the_solvency_and_confidence_sentences():
    own = {**SOLO, "as_of": "2025-12-31"}
    extra = [record("solvency_ratio_unadjusted", 2025, D("1.5"), **own),
             record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30),
             record("valuation_adjustments", 2025, -2_000_000),
             record("risk_adjustment_confidence", 2024, "0.75"),
             record("risk_adjustment_confidence", 2025, "0.65")]
    text = page(entries=records(extra=extra))
    assert "sin ellas sería del 150 %" in text
    assert "Sin el ajuste por impuestos diferidos el ratio de solvencia sería del 167 %" in text
    assert "bajó del 75 % al 65 %" in text and "-2,0 millones de EUR" in text
    none = page(entries=records(extra=[record("solvency_ratio_unadjusted", 2025, effect="absent")]))
    assert "medidas transitorias" not in none


def test_payout_says_dividends_only_until_buybacks_are_answered():
    text = page(entries=records(without=[("share_repurchases", 2025)]))
    assert "Pagado en el año / beneficio (solo dividendos)" in text


@pytest.mark.parametrize(("held", "said"), [(0, False), (90, True), (None, True)])
def test_what_is_for_sale_is_said_beside_the_tangible_book_value(held, said):
    concept = "ifrs-full:NoncurrentAssetsOrDisposalGroupsClassifiedAsHeldForSale"
    text = page(lines={"goodwill": [10, 10, 10, 10]}, changed={concept: {2025: held}})
    assert (report.FOR_SALE_SENTENCE in text) is said


def test_minorities_above_a_tenth_of_the_profit_are_said():
    lines = {"net_profit": [60, -10, 80, 120]}  # the owners keep 90 of 120
    assert report.MINORITIES_SENTENCE in page(lines=lines)


@pytest.mark.parametrize(("page_basis", "other"), [
    ({"perimeter": "solo"}, {"perimeter": "group"}), ({"perimeter": "group"}, {"perimeter": "solo"}),
    ({}, {"model": "internal"}), ({}, {"as_of": "2024-12-31"})])
def test_a_solvency_figure_of_another_basis_gets_no_sentence(page_basis, other):
    header = {**SOLO, "as_of": "2025-12-31", **page_basis}
    figures = {**header, **other}
    extra = [record("solvency_ratio", 2025, D(2), figure="200", **header),
             record("solvency_ratio_unadjusted", 2025, D("1.5"), **figures),
             record("own_funds", 2025, 300, **figures), record("solvency_requirement", 2025, 150, **figures),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    text = page(entries=records(extra=extra))
    assert "medidas transitorias" not in text and "impuestos diferidos" not in text


def test_the_words_of_the_page_are_explained_only_beside_their_figures():
    glosses = (report.MARGIN_GLOSS, f"Siniestros de años anteriores, {report.PAST_CLAIMS_SIGN}.",
               report.SOLVENCY_GLOSS)
    text = page()
    for line in glosses:
        assert line in text, line
    assert report.COMBINED_GLOSS not in text  # nobody recorded a combined ratio
    empty = page(entries=[], changed={"ifrs-full:InsuranceRevenue": {y: "drop" for y in YEARS}})
    for line in glosses:
        assert line not in empty, line


@pytest.mark.parametrize(("reinsurance", "said"), [("net", True), ("costs", False)])
def test_net_on_both_sides_is_explained_where_the_ratio_says_it(reinsurance, said):
    ratio = record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance=reinsurance,
                   discounted="yes", accounts="ifrs17", denominator="accounts", other_expenses="out")
    text = page(entries=records(extra=[ratio]))
    assert report.COMBINED_GLOSS in text and (report.NET_GLOSS in text) is said


def test_a_solo_ratio_names_its_company_and_a_group_one_does_not():
    assert "perímetro individual, de Aseguradora Ejemplo" in page()
    group = record("solvency_ratio", 2025, D(2), figure="200", perimeter="group", model="standard",
                   as_of="2025-12-31")
    text = page(entries=records(extra=[group]))
    assert "perímetro del grupo" in text and "de Aseguradora Ejemplo" not in text


# what a paragraph of a note that names a ratio must say beside it (spec of insurers, H): each group, a word
DISCOUNT = ("descont", "con descuento", "sin descuento", "descuento: no se sabe")
NOTE_WORDS = {r"ratios? combinados?": (("reaseguro",), DISCOUNT),
              r"ratios? de solvencia": (("grupo", "individual"), ("estándar", "interno"))}


def rich():
    own = {**SOLO, "as_of": "2025-12-31"}
    ratio = record("combined_ratio", 2025, D("0.908"), figure="90.8", reinsurance="net", discounted="yes",
                   accounts="ifrs17", denominator="accounts", other_expenses="out")
    extra = [ratio, record("solvency_ratio_unadjusted", 2025, D("1.5"), **own),
             record("own_funds", 2025, 300, **own), record("solvency_requirement", 2025, 150, **own),
             record("scr_deferred_tax_adjustment", 2025, 30)]
    return page(entries=records(extra=extra))


def under(text):
    return [line for line in text.splitlines()
            if line and not line.startswith(("|", "<!--", "**", "- Calidad"))]


def test_a_solvency_sentence_says_the_basis_of_its_figure():
    basis = "(perímetro individual, de Aseguradora Ejemplo; a 2025-12-31; fórmula estándar)"
    said = [line for line in under(rich()) if "sería del" in line]
    assert len(said) == 2 and all(basis in line for line in said), said


def test_a_sentence_copied_alone_names_no_ratio_without_its_basis():
    """A session copies a sentence of the page into its note with the figure: it passes the rule by itself."""
    lines = under(rich())
    assert any("sería del" in line for line in lines) and report.COMBINED_GLOSS in "\n".join(lines)
    for line in lines:
        for ratio, groups in NOTE_WORDS.items():
            if re.search(ratio, line.lower()):
                for group in groups:
                    assert any(word in line.lower() for word in group), (group, line)
