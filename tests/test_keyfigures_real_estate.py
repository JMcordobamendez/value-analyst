"""The first page of a property owner and of a mixed company (spec of real estate, E1 and E2): its rows and
its fixed sentences, on the frozen Grupo Insur and on a synthetic Merlin."""

from __future__ import annotations

import re
from dataclasses import replace
from datetime import date
from decimal import Decimal

import pytest
from metric_support import facts_of
from realestate_support import (
    GENERAL,
    INSUR_PRINTED,
    MERLIN_PRINTED,
    MIXED,
    OWNER,
    entry,
    of_kind,
    with_entry,
)
from test_real_estate_metrics import MERLIN_LINES, MERLIN_RAW
from test_realestate import INSUR_LEI, _frozen

from valor.analysis import analyse
from valor.fx import FxBook
from valor.keyfigures import key_rows
from valor.report import summary_figures
from valor.store import Company, QuoteRow

TODAY = date(2026, 12, 22)
OPERATING = "Deuda neta / resultado operativo sin tasaciones, negocios conjuntos ni ventas de inmovilizado"
SHARED = ["Deuda neta / valor de los inmuebles, según la empresa", OPERATING,
          "Cobertura de intereses, con ese resultado", "Deuda que vence en tres años",
          "Coste medio de la deuda"]


@pytest.fixture(scope="module")
def insur(tmp_path_factory):
    store, _, fetcher = _frozen("INSUR", INSUR_LEI, tmp_path_factory.mktemp("insur"))
    return store.company(f"lei:{INSUR_LEI}"), store.facts(f"lei:{INSUR_LEI}")


def insur_analysis(insur, entries=INSUR_PRINTED, kind=MIXED, without=(), events=None):
    company, facts = insur
    evidence = company.detail["kind"]["evidence"]
    kept = [e for e in entries if (e["measure"], e["fiscal_year"]) not in without]
    company = of_kind(company, replace(kind, evidence=evidence), kept)
    if events is not None:
        company = replace(company, detail={**company.detail, "basis_events": events})
    return analyse(company, facts, None, FxBook({}), today=TODAY)


def merlin_company(entries, kind=OWNER, raw=MERLIN_RAW):
    detail = {"cover_count": {"status": "ok", "shares": "562702000", "as_of": "2026-12-15"},
              "share_count_check": "ok", "real_estate": raw}
    company = Company("m", "Merlin", ticker="MRL", currency="EUR", fetched_on="2026-12-22", detail=detail)
    return of_kind(company, kind, entries)


def merlin_analysis(entries=MERLIN_PRINTED, without=(), lines=None, raw=MERLIN_RAW):
    kept = [e for e in entries if (e["measure"], e["fiscal_year"]) not in without]
    price = QuoteRow("m", "2026-12-21T10:00:00", "agreed", Decimal("12"), "EUR",
                     "2026-12-21", None, {"reason": None})
    facts = facts_of(lines or MERLIN_LINES)
    return analyse(merlin_company(kept, raw=raw), facts, price, FxBook({}), today=TODAY)


def rows(block):
    out = {}
    for line in block.splitlines():
        if line.startswith("| ") and not line.startswith("| Cifra |"):
            label, value = [c.strip() for c in line.strip("|").split(" | ")]
            out[label] = value
    return out


def notes(block):
    return [line[2:] for line in block.splitlines() if line.startswith("- ")]


def footnote(block, label):
    """The sentences of the footnotes of a row."""
    found = {n.split("]")[0].strip("["): n.split("] ", 1)[1] for n in notes(block) if n.startswith("[")}
    value = rows(block)[label]
    return [found[k] for k in re.findall(r"\[(\d+)\]", value)]


def figures(block):
    return {label: value.split(" [")[0] for label, value in rows(block).items()}


# ---- the rows -------------------------------------------------------------------------------------

def test_the_first_page_of_a_mixed_company(insur):
    page = summary_figures(insur_analysis(insur))
    assert list(rows(page)) == [
        "Precio / valor neto de los activos, según la empresa (activos menos deuda, CBRE)", *SHARED,
        "Rentabilidad de los inmuebles alquilados",
        "Resultado de promoción, sin ventas de suelo ni locales / existencias de promoción",
        "Margen de promoción, según la empresa",
        "Deuda de los negocios conjuntos, parte de la empresa",
        "Acciones diluidas, variación anual media (2023-2025)"]
    shown = list(figures(page).values())
    assert shown[0] == "—"  # no quote
    assert shown[1:] == ["31,5 % P½J", "4,4x P½J", "2,6x P½J", "52,3 % P½J", "5,4 % P½J", "4,5 % P½J",
                         "14,7 % P½J", "19,7 % P½J", "20,0 P½J", "-0,4 % P½J"]
    assert "ROCE" not in page and "FCF" not in page


def test_the_first_page_of_an_owner():
    page = summary_figures(merlin_analysis())
    assert list(rows(page)) == [
        "Precio / valor neto de los activos, según la empresa (NTA, CBRE)", *SHARED,
        "Rentabilidad operativa sobre VE (tras gastos generales)", "Resultado operativo / inmuebles",
        "Repartido / EPRA Earnings", "Ocupación, con su base",
        "Acciones diluidas, variación anual media (2024-2025)",
        "Valor neto de los activos por acción, según la empresa"]
    shown = figures(page)
    assert shown["Precio / valor neto de los activos, según la empresa (NTA, CBRE)"].startswith("0,8x")
    assert shown[OPERATING].startswith("9,4x")
    assert shown["Deuda que vence en tres años"].startswith("41,7 %")
    assert shown["Coste medio de la deuda"].startswith("2,7 %")
    assert shown["Resultado operativo / inmuebles"].startswith("3,5 %")
    assert shown["Repartido / EPRA Earnings"].startswith("79,4 %")
    assert shown["Ocupación, con su base"].startswith("95,6 %")
    assert shown["Acciones diluidas, variación anual media (2024-2025)"].startswith("10,4 %")
    assert shown["Valor neto de los activos por acción, según la empresa"].startswith("15,36")
    assert footnote(page, "Ocupación, con su base") == [
        "base, según la empresa: «Leased area over lettable area»"]


def test_every_row_is_there_without_a_single_record_and_the_twelfth_is_not():
    page = summary_figures(merlin_analysis(entries=[]))
    assert len(rows(page)) == 11
    assert "Precio / valor neto de los activos, según la empresa" in rows(page)
    assert "Acciones diluidas, variación anual media" in rows(page)
    assert all(v.startswith("—") and footnote(page, k) for k, v in rows(page).items())


def test_the_general_plan_does_not_move(insur):
    labels = [c.label for c in key_rows(insur_analysis(insur, kind=GENERAL, entries=[]))]
    assert labels[0].startswith("ROCE") and len(labels) == 8


def test_a_recorded_debt_gives_a_general_company_no_first_page_of_its_own(insur):
    page = summary_figures(insur_analysis(insur, kind=GENERAL))
    assert next(iter(rows(page))).startswith("ROCE") and "La empresa es promotora" not in page


def test_the_nav_of_all_the_holders_says_that_minorities_are_inside():
    label = "Precio / valor neto de los activos, según la empresa (NTA, CBRE)"
    said = "incluye la parte de los socios minoritarios"
    assert said not in summary_figures(merlin_analysis())
    all_ = [with_entry(e, holders="all") if e["measure"] == "nav" else e for e in MERLIN_PRINTED]
    assert footnote(summary_figures(merlin_analysis(entries=all_)), label) == [said]


def test_the_cost_of_the_debt_says_whether_it_is_the_company_s_or_computed(insur):
    computed = footnote(summary_figures(insur_analysis(insur)), "Coste medio de la deuda")
    assert computed[0].startswith("calculado: gastos financieros")
    assert footnote(summary_figures(merlin_analysis()), "Coste medio de la deuda") == ["según la empresa"]


def test_the_debt_due_says_of_what_total(insur):
    found = footnote(summary_figures(insur_analysis(insur)), "Deuda que vence en tres años")
    assert found == ["123,1 M EUR P½J de una deuda financiera total de 235,1 M EUR P½J: la parte que vence "
                     "en los tres años siguientes al cierre"]


# ---- the fixed sentences --------------------------------------------------------------------

PRETAX = ("De 49,9 M EUR ✓ de beneficio antes de impuestos, 14,3 M EUR P½J son cambios de valor de los "
          "inmuebles: no han entrado en caja")
VENTURES = "8,0 M EUR P½J del resultado de explotación son de negocios conjuntos"
BOTH = ("La empresa es promotora y patrimonialista: los inmuebles en alquiler son el 58,8 % de su activo")
RESTATED = "Los balances de 2023-2024 están reexpresados; los anteriores, como se publicaron"
HALF_WAY = ("En 2023 el balance está en el criterio nuevo, pero los resultados y los flujos de caja siguen "
            "en el anterior")
ONE_OFF = ("El resultado de promoción incluye 10,0 M EUR P½J de ventas de suelo y de locales completos, que "
           "no se repiten todos los años: no están en su rentabilidad, y las que son del grupo sí están en "
           "el resultado operativo")
EXTENDED = ("Después del cierre se ha alargado hasta 2030 el vencimiento de 28,3 M EUR P½J: sin esa deuda, "
            "lo que vence en tres años es el 40,3 % P½J")
TWO_DEBTS = ("La empresa da una deuda neta de 137,3 M EUR P½J; estas tablas usan 151,3 M EUR P½J, que resta "
             "solo la caja")
ROW_2 = ". La fila 2 es la de la empresa"


def test_the_sentences_of_insur(insur):
    said = notes(summary_figures(insur_analysis(insur)))
    for sentence in (PRETAX, VENTURES, BOTH, RESTATED, HALF_WAY, ONE_OFF, EXTENDED, TWO_DEBTS + ROW_2):
        assert sentence in said


@pytest.mark.parametrize(("sentence", "without"), [
    (PRETAX, ("fair_value_change", 2025)), (VENTURES, ("jv_result_in_operating_result", 2025)),
    (ONE_OFF, ("development_one_off_sales", 2025)), (EXTENDED, ("debt_due_3y", 2025)),
    (EXTENDED, ("total_debt", 2025)), (TWO_DEBTS, ("company_net_debt", 2025))])
def test_a_sentence_is_gone_with_what_it_says(insur, sentence, without):
    page = summary_figures(insur_analysis(insur, without=[without]))
    assert not [n for n in notes(page) if n.startswith(sentence[:25])]


def test_an_owner_is_not_said_to_be_both_and_nothing_restated_is_not_said(insur):
    assert BOTH not in summary_figures(insur_analysis(insur, kind=OWNER))
    assert RESTATED not in summary_figures(insur_analysis(insur, events=[]))


@pytest.mark.parametrize("effect", ["lowers", "absent"])
def test_a_change_of_value_that_is_no_gain_says_nothing_of_cash(effect):
    changed = [e for e in MERLIN_PRINTED if e["measure"] != "fair_value_change"]
    changed.append(entry("fair_value_change", 2025, None if effect == "absent" else 5_000, effect=effect))
    assert "no han entrado en caja" not in summary_figures(merlin_analysis(entries=changed))


def test_a_change_of_value_above_the_profit_is_not_said_to_be_part_of_it():
    lines = {**MERLIN_LINES, "pretax_profit": {2024: 1, 2025: 400_000_000}}
    assert "no han entrado en caja" not in summary_figures(merlin_analysis(lines=lines))


def test_without_the_value_of_the_property_the_second_row_is_not_called_the_company_s(insur):
    said = notes(summary_figures(insur_analysis(insur, without=[("ltv", 2025)])))
    assert TWO_DEBTS in said and TWO_DEBTS + ROW_2 not in said


def test_the_two_net_debts_of_merlin():
    said = notes(summary_figures(merlin_analysis()))
    found = next(n for n in said if n.startswith("La empresa da"))
    assert "3.742,6" in found and "3.752,6" in found


def test_the_same_net_debt_is_not_said_twice():
    same = [e for e in MERLIN_PRINTED if e["measure"] != "company_net_debt"]
    same.append(entry("company_net_debt", 2025, 3_752_598))
    assert "La empresa da" not in summary_figures(merlin_analysis(entries=same))


def test_a_year_in_two_criteria_is_said_only_while_its_flows_lag_its_balance(insur):
    events = insur[0].detail["basis_events"]
    balance = [e for e in events if "total_assets" in e["lines"]]
    together = [{**e, "first_fiscal_year": 2023} for e in events]
    for given in (balance, together):
        page = summary_figures(insur_analysis(insur, events=given))
        assert RESTATED in notes(page) and HALF_WAY not in notes(page)
    flows = [e for e in events if e not in balance]
    assert RESTATED not in summary_figures(insur_analysis(insur, events=flows))
