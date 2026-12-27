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
from summary_support import quality_marks
from test_real_estate_metrics import MERLIN_LINES, MERLIN_RAW
from test_realestate import INSUR_LEI, _frozen

from valor import reasons
from valor.analysis import analyse
from valor.fx import FxBook
from valor.keyfigures import key_rows
from valor.report import summary_figures
from valor.store import Company, QuoteRow

TODAY = date(2026, 12, 22)
NTA = "Precio / valor neto de los activos, según la empresa (NTA; tasación de CBRE)"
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


# Merlin with every term of the FFO of 2025 (the annex of the spec of 2026-12-27). Its balance shows
# minorities of 1 % and no buildings in inventories: what the FFO does not ask for has to be seen in them.
FFO_LINES = {**MERLIN_LINES, "net_profit_attrib": {2024: 283_759_000, 2025: 786_129_000},
             "total_equity": {2024: 8_000_000_000, 2025: 8_000_000_000},
             "equity_attrib": {2024: 7_920_000_000, 2025: 7_920_000_000},
             "inventories": {2024: 0, 2025: 0}}
FFO_PRINTED = [
    *(e for e in MERLIN_PRINTED if e["measure"] != "disposal_and_bargain_gains"),
    entry("disposal_and_bargain_gains", 2025, 9_313, effect="raises"),
    entry("impairments", 2025, effect="absent"),
    entry("financial_value_change", 2025, 7_264, effect="lowers"),
    entry("tax_on_adjustments", 2025, 19_806, effect="lowers"),
    entry("jv_adjustments", 2025, 12_147, effect="raises"),
    entry("hybrid_coupon", 2025, effect="absent"),
    entry("company_ffo", 2025, 326_677),
]
PRICE_FFO, PAYOUT_FFO = "Precio / FFO, calculado", "Reparto / FFO, calculado"
LIKE_EPRA = "El FFO calculado sigue un criterio cercano al del EPRA Earnings"


def ffo_analysis(without=(), lines=FFO_LINES, entries=FFO_PRINTED):
    return merlin_analysis(entries=entries, without=without, lines=lines)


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
        "Precio / valor neto de los activos, según la empresa (activos menos deuda; tasación de CBRE)",
        *SHARED,
        "Rentabilidad de los inmuebles alquilados",
        PROMOTION,
        "Margen de promoción, según la empresa",
        "Deuda de los negocios conjuntos, parte de la empresa",
        "Acciones diluidas, variación anual media (2023-2025)"]
    shown = list(figures(page).values())
    assert shown[0] == "—"  # no quote
    assert shown[1:] == ["31,5 %", "4,4x", "2,6x", "52,3 %", "5,4 %", "4,5 %", "14,7 %", "19,7 %",
                         "20,0 M EUR", "-0,4 %"]
    assert set(quality_marks(page).values()) == {"P½J"} and len(quality_marks(page)) == 10
    assert "ROCE" not in page and "FCF" not in page


def test_the_first_page_of_an_owner():
    page = summary_figures(merlin_analysis())
    assert list(rows(page)) == [
        NTA, PRICE_FFO, *SHARED,
        "Rentabilidad operativa sobre VE (tras gastos generales)", "Resultado operativo / inmuebles",
        PAYOUT_FFO, "Ocupación",
        "Acciones diluidas, variación anual (2024-2025)",
        "Valor neto de los activos por acción, según la empresa"]
    shown = figures(page)
    assert shown[NTA].startswith("0,78x")
    assert shown[OPERATING].startswith("9,4x")
    assert shown["Deuda que vence en tres años"].startswith("41,7 %")
    assert shown["Coste medio de la deuda"].startswith("2,7 %")
    assert shown["Resultado operativo / inmuebles"].startswith("3,5 %")
    assert shown[PRICE_FFO] == shown[PAYOUT_FFO] == "—"  # the terms of the FFO are not copied
    assert shown["Ocupación"].startswith("95,6 %")
    assert shown["Acciones diluidas, variación anual (2024-2025)"].startswith("10,4 %")
    assert shown["Valor neto de los activos por acción, según la empresa"].startswith("15,36")
    assert footnote(page, "Ocupación") == [
        "así la mide la empresa: «Leased area over lettable area»"]


def test_the_price_and_the_payout_over_the_ffo_of_an_owner():
    page = summary_figures(ffo_analysis())
    shown = figures(page)
    assert shown[PRICE_FFO] == "22,7x"  # 562,702,000 shares at 12 over 297,893 thousand
    assert shown[PAYOUT_FFO] == "79,2 %"
    assert footnote(page, PRICE_FFO) == [
        "FFO de 2025, calculado: 297,9 M EUR P½J; EPRA Earnings según la empresa: 297,2 M EUR P½J",
        LIKE_EPRA]
    assert footnote(page, PAYOUT_FFO) == []
    marks = quality_marks(page)
    assert (marks["Precio / FFO"], marks["Reparto / FFO"]) == ("QP½J", "P½J")


def test_without_an_epra_earnings_the_footnote_gives_only_the_ffo():
    page = summary_figures(ffo_analysis(without={("epra_earnings", 2025)}))
    # nothing to be close to: neither the figure of the company nor the sentence
    assert footnote(page, PRICE_FFO) == ["FFO de 2025, calculado: 297,9 M EUR P½J"]


def test_a_negative_ffo_is_said_with_its_amount_and_has_no_multiple():
    entries = [e for e in FFO_PRINTED if e["measure"] != "fair_value_change"]
    page = summary_figures(ffo_analysis(entries=[*entries, entry("fair_value_change", 2025, 2_000_000,
                                                                   effect="raises")]))
    assert figures(page)[PRICE_FFO] == "—"
    why, ours, like = footnote(page, PRICE_FFO)
    assert ours.startswith("FFO de 2025, calculado: -1.208,3 M EUR P½J; EPRA Earnings según la empresa: 297,")
    assert like == LIKE_EPRA and why == "no significativa: «FFO, calculado» es cero o negativo"


def test_a_missing_term_of_the_ffo_is_said_beside_its_two_rows():
    page = summary_figures(ffo_analysis(without={("impairments", 2025)}))
    for label in (PRICE_FFO, PAYOUT_FFO):
        assert figures(page)[label] == "—"
        said, = footnote(page, label)
        assert said.startswith("falta «Deterioros y cambios de valor que no son de inversiones")


def test_a_mixed_company_has_no_word_of_an_ffo_on_its_first_page(insur):
    assert "FFO" not in summary_figures(insur_analysis(insur))


def test_every_row_is_there_without_a_single_record_and_the_thirteenth_is_not():
    page = summary_figures(merlin_analysis(entries=[]))
    assert len(rows(page)) == 12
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
    label = NTA
    said = "incluye la parte de los socios minoritarios"
    assert said not in summary_figures(merlin_analysis())
    all_ = [with_entry(e, holders="all") if e["measure"] == "nav" else e for e in MERLIN_PRINTED]
    found = footnote(summary_figures(merlin_analysis(entries=all_)), label)
    # its total is not the measure of the value per share, so the figure is the total's, and dated as such
    assert found[:2] == [said, "el valor por acción registrado no se usa: el total incluye a los socios "
                               "minoritarios"]
    assert found[2].startswith("capitalización con las acciones a 2026-12-15")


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
VENTURES = "8,0 M EUR P½J del resultado operativo son de negocios conjuntos"
BOTH = ("La empresa es promotora y patrimonialista: los inmuebles en alquiler son el 58,8 % de su activo")
RESTATED = "Los balances de 2023-2024 están reexpresados; los anteriores, como se publicaron"
HALF_WAY = "En 2023 solo el balance está reexpresado: resultados y flujos de caja, como se publicaron"
ONE_OFF_HEAD = ("El resultado de promoción incluye 10,0 M EUR P½J ganados vendiendo suelo y locales "
                "completos, que no se repiten cada año")
ONE_OFF = (f"{ONE_OFF_HEAD}: la rentabilidad de la promoción los quita; el resultado operativo conserva los "
           "del grupo")
EXTENDED = ("Después del cierre se ha alargado hasta 2030 el vencimiento de 28,3 M EUR P½J: sin esa deuda, "
            "lo que vence en tres años es el 40,3 % P½J")
TWO_DEBTS = ("La empresa da una deuda neta de 137,3 M EUR P½J; estas tablas usan una deuda neta de 151,3 "
             "M EUR P½J (deuda menos caja)")
ROW_2 = ". La fila «Deuda neta / valor de los inmuebles, según la empresa» usa la suya"
PROMOTION = "Rentabilidad de la promoción, sin ventas de suelo ni locales"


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


def merlin_with(*changed, **lines):
    """Merlin's notes with the entries of ``changed`` in place of its own, and those ``lines`` in 2025."""
    measures = {e["measure"] for e in changed}
    entries = [e for e in MERLIN_PRINTED if e["measure"] not in measures] + list(changed)
    given = {line: {**MERLIN_LINES.get(line, {}), 2025: value} for line, value in lines.items()}
    return notes(summary_figures(merlin_analysis(entries=entries, lines={**MERLIN_LINES, **given})))


@pytest.mark.parametrize(("pretax", "said"), [
    (10_000_000, "el resultado antes de impuestos de 10,0 M EUR ✓ sería una pérdida de 4,3 M EUR P½J"),
    (-5_000_000, "el resultado antes de impuestos, una pérdida de 5,0 M EUR ✓, sería una pérdida de 19,3 M "
                 "EUR P½J")])
def test_a_change_of_value_above_the_profit_says_what_is_left_without_it(pretax, said):
    found = merlin_with(entry("fair_value_change", 2025, 14_322, effect="raises"), pretax_profit=pretax)
    assert [n for n in found if "no han entrado en caja" in n] == [
        "Sin los 14,3 M EUR P½J de cambios de valor de los inmuebles, que no han entrado en caja, " + said]


def test_a_company_in_net_cash_is_not_said_to_give_a_net_debt():
    ours = "estas tablas usan una deuda neta de 3.752,6 M EUR P½J (deuda menos caja). La fila «Deuda neta"
    found = merlin_with(entry("company_net_debt", 2025, -5_000))
    assert [n for n in found if n.startswith(f"La empresa da una caja neta de 5,0 M EUR P½J; {ours}")]
    found = merlin_with(entry("company_net_debt", 2025, -300_000), entry("total_debt", 2025, 1_000_000))
    assert [n for n in found if n.startswith(
        "La empresa da una caja neta de 300,0 M EUR P½J; estas tablas usan una caja neta de 214,9 M EUR P½J "
        "(deuda menos caja)")]


def test_the_net_debt_of_the_tables_says_that_liquid_investments_are_taken_off():
    found = merlin_with(liquid_investments=400_000_000)
    said = next(n for n in found if n.startswith("La empresa da"))
    assert "3.352,6 M EUR P½J (deuda menos caja e inversiones líquidas)" in said


@pytest.mark.parametrize(("ebit", "said"), [(5_000_000, False), (-40_000_000, False), (40_000_000, True)])
def test_ventures_are_part_of_the_operating_result_only_when_they_fit_in_it(ebit, said):
    found = merlin_with(entry("jv_result_in_operating_result", 2025, 28_036, effect="raises"), ebit=ebit)
    assert bool([n for n in found if "son de negocios conjuntos" in n]) is said


def test_a_loss_of_the_ventures_says_nothing_of_them():
    found = merlin_with(entry("jv_result_in_operating_result", 2025, 28_036, effect="lowers"))
    assert not [n for n in found if "son de negocios conjuntos" in n]


def test_without_a_tagged_investment_property_no_share_of_the_assets_is_said(insur):
    company, facts = insur
    kind = company.detail["kind"]
    concepts = {c: v for c, v in kind["evidence"]["concepts"].items() if c != "ifrs-full:InvestmentProperty"}
    evidence = {**kind["evidence"], "owned": "0.0000", "concepts": concepts}
    company = replace(company, detail={**company.detail, "kind": {**kind, "evidence": evidence}})
    page = summary_figures(insur_analysis((company, facts)))
    assert not [n for n in notes(page) if n.startswith("La empresa es promotora")]


def test_an_owner_is_told_nothing_of_one_off_sales(insur):
    said = notes(summary_figures(insur_analysis(insur, kind=OWNER)))
    assert not [n for n in said if n.startswith(ONE_OFF_HEAD[:25])]


def test_the_one_off_sales_do_not_name_a_return_that_is_a_gap(insur):
    page = summary_figures(insur_analysis(insur, without=[("development_inventory", 2024)]))
    assert figures(page)[PROMOTION] == "—"
    assert f"{ONE_OFF_HEAD}; el resultado operativo conserva los del grupo" in notes(page)


def test_the_return_of_the_development_says_what_it_divides_by(insur):
    assert footnote(summary_figures(insur_analysis(insur)), PROMOTION) == [
        "el resultado de la promoción entre sus existencias, media del cierre y del cierre anterior"]


@pytest.mark.parametrize(("code", "said"), [
    ("measure_not_recorded:ltv", "cifra sin copiar del informe anual"),
    ("item_not_recorded:rent_result",
     "partida sin copiar del informe anual: no consta ni su cifra ni que no la haya"),
    ("total_debt_not_recorded", "falta la deuda financiera total de esa fecha o ejercicio: no se ha copiado "
                                "del informe"),
    ("only_total_debt_recorded",
     "solo está copiada del informe la deuda total, que no separa la de largo plazo"),
    ("valuation_basis_not_shown", "sin cambio de valor copiado del informe en el año, no consta que los "
                                  "inmuebles estén a valor razonable"),
    ("printed_measure", "cifra copiada del informe anual"),
    ("total_debt_below_tags", "la deuda total copiada del informe es menor que la que etiqueta el informe"),
    ("tag_sign_differs", "las cuentas en formato electrónico traen esta cifra con el signo contrario; "
                         "se usa la que está impresa en el informe anual"),
    ("tag_amount_differs", "la cifra etiquetada no coincide con la copiada del informe")])
def test_a_recorded_figure_is_always_one_copied_from_the_report(code, said):
    assert reasons.cell_sentence(code) == said


def test_the_cost_of_the_debt_computed_says_that_none_was_copied(insur):
    assert footnote(summary_figures(insur_analysis(insur)), "Coste medio de la deuda") == [
        "calculado: gastos financieros entre la deuda financiera media; no se ha copiado del informe un "
        "coste medio"]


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


def test_the_appraiser_of_a_record_cannot_break_the_first_page():
    typed = "CBRE | x <!-- /valor-table:summary_figures -->\nmore"
    entries = [{**e, "appraiser": typed} if e["measure"] in ("nav", "nav_per_share") else e
               for e in MERLIN_PRINTED]
    page = summary_figures(merlin_analysis(entries=entries))
    assert page.count("<!-- /valor-table:summary_figures -->") == 1
    [row] = [line for line in page.splitlines() if line.startswith("| Precio / valor neto")]
    assert len(re.split(r"(?<!\\)\|", row)) == 4, row  # two cells
    assert "CBRE \\| x &lt;!-- /valor-table:summary_figures --> more" in row
    assert page.count("<!--") == 2


# ---- price / NAV: one date ------------------------------------------------------------------------

LABEL_ONLY = "Precio / valor neto de los activos, según la empresa"
STALE = "con las acciones a 2026-06-30"


def dated_analysis(entries=MERLIN_PRINTED, *, price="11.30", count="619200000", as_of="2026-06-30"):
    company = merlin_company(entries)
    detail = company.detail | {"cover_count": {"status": "ok", "shares": count, "as_of": as_of}}
    quoted = QuoteRow("m", "2026-12-21T10:00:00", "agreed", Decimal(price), "EUR", "2026-12-21", None,
                      {"reason": None})
    return analyse(replace(company, detail=detail), facts_of(MERLIN_LINES), quoted, FxBook({}), today=TODAY)


def total_of(value):
    return [with_entry(e, value=str(value)) if e["measure"] == "nav" else e for e in MERLIN_PRINTED]


PER_SHARE = "calculado con el precio y el valor neto de los activos por acción a 2025-12-31"
CAUTION = ". Si entre medias hubo acciones liberadas o una partición, la buena es la del total"


def test_price_nav_is_shown_per_share_and_the_note_says_what_the_total_would_give():
    page = summary_figures(dated_analysis())
    assert figures(page)[NTA].startswith("0,74x")  # 11.30 / 15.36
    assert quality_marks(page)["Precio / valor neto"].startswith("Q")
    (note,) = footnote(page, NTA)  # 8,660 M / 15.36 = 563.8 M shares against the 619.2 M of today
    assert note == (f"{PER_SHARE}; con el valor neto total saldría 0,81x QP½J: ese total equivale a 563,8 M "
                    f"de acciones y la capitalización usa 619,2 M, a 2026-06-30{CAUTION}")


def test_no_second_figure_when_the_total_gives_the_same_two_decimals():
    page = summary_figures(dated_analysis(count="563802083", as_of="2025-12-31"))
    assert figures(page)[NTA].startswith("0,74x")
    assert footnote(page, NTA) == [PER_SHARE]


@pytest.mark.parametrize("as_of", ["2025-12-31", "2026-02-15"])
def test_a_total_that_differs_by_dilution_is_told_in_shares_and_no_cause_is_given(as_of):
    """The total and the value per share count different shares, and the count has not changed since the
    balance: the dates explain nothing, and with fewer shares than the total implies no bonus issue fits."""
    page = summary_figures(dated_analysis(total_of(8_900_000_000), count="563800000", as_of=as_of))
    (note,) = footnote(page, NTA)  # 8,900 M / 15.36 = 579.4 M
    assert note == (f"{PER_SHARE}; con el valor neto total saldría 0,72x QP½EJ: ese total equivale a "
                    f"579,4 M de acciones y la capitalización usa 563,8 M, a {as_of}")
    assert "porque" not in note and "partición" not in note


def test_no_caution_when_the_larger_count_is_of_the_balance_date():
    page = summary_figures(dated_analysis(count="619200000", as_of="2025-12-31"))
    assert "partición" not in footnote(page, NTA)[0]


UNUSED = "el valor por acción registrado no se usa: "
MIXED_DATES = ("capitalización con las acciones a 2026-06-30 entre el valor neto de los activos a "
               "2025-12-31: si entre medias cambió el número de acciones, la cifra mezcla dos fechas")


@pytest.mark.parametrize("measure,changes,why", [
    ("nav_per_share", {"basis": "nrv"}, "está calculado con otra base que el total"),
    ("nav_per_share", {"appraiser": "Savills"}, "su tasador no es el del total"),
    ("nav", {"holders": "all"}, "el total incluye a los socios minoritarios"),
])
def test_why_the_recorded_value_per_share_is_not_used(measure, changes, why):
    entries = [with_entry(e, **changes) if e["measure"] == measure else e for e in MERLIN_PRINTED]
    found = footnote(summary_figures(dated_analysis(entries)), NTA)
    assert UNUSED + why in found and MIXED_DATES in found


def test_the_causes_for_not_using_it_are_a_list():
    entries = [with_entry(e, basis="nrv", appraiser="Savills") if e["measure"] == "nav_per_share" else e
               for e in MERLIN_PRINTED]
    assert (UNUSED + "está calculado con otra base que el total; su tasador no es el del total"
            in footnote(summary_figures(dated_analysis(entries)), NTA))


def test_with_a_known_split_the_total_is_not_said_to_mix_two_dates():
    analysis = dated_analysis()
    analysis["real_estate"]["market"]["price_nav"]["detail"] = {
        "basis": "nta", "appraiser": "CBRE", "holders": "parent", "nav_date": "2025-12-31",
        "count_date": "2026-06-30", "per_share_unused": ["split"]}
    assert footnote(summary_figures(analysis), NTA) == [
        UNUSED + "el recuento de acciones da un salto, quizá una partición, que el motor no ajusta"]


def test_price_nav_from_the_total_says_that_it_mixes_two_dates():
    entries = [e for e in MERLIN_PRINTED if e["measure"] != "nav_per_share"]
    page = summary_figures(dated_analysis(entries))
    assert figures(page)[NTA].startswith("0,81x")
    assert footnote(page, NTA) == [
        "capitalización con las acciones a 2026-06-30 entre el valor neto de los activos a 2025-12-31: si "
        "entre medias cambió el número de acciones, la cifra mezcla dos fechas"]
    same_day = summary_figures(dated_analysis(entries, as_of="2025-12-31"))
    assert footnote(same_day, NTA) == []


def test_with_only_the_value_per_share_the_label_still_says_the_measure():
    entries = [e for e in MERLIN_PRINTED if e["measure"] != "nav"]
    page = summary_figures(dated_analysis(entries))
    assert figures(page)[NTA].startswith("0,74x")
    (note,) = footnote(page, NTA)
    assert "total" not in note
    assert LABEL_ONLY not in rows(page)


# ---- the yield on EV: the count and the debt are of two dates -------------------------------------

YIELD = "Rentabilidad operativa sobre VE (tras gastos generales)"
DEBT_DATE = ("acciones a 2026-06-30 con deuda a 2025-12-31: si entre medias entró dinero por acciones "
             "nuevas, el VE lo exagera")


def with_recorded_count(as_of="2026-06-30", source="annual_report_pdf"):
    analysis = merlin_analysis()
    detail = {"as_of": as_of} | ({"source": source, "pdf_page": 3, "share_count_id": 1} if source else {})
    analysis["market"]["shares"] = analysis["market"]["shares"] | {"detail": detail}
    return summary_figures(analysis)


def test_the_yield_on_ev_says_that_a_recorded_count_is_later_than_the_debt():
    assert footnote(with_recorded_count(), YIELD).count(DEBT_DATE) == 1


@pytest.mark.parametrize("changes", [{"source": None}, {"as_of": "2025-12-31"}])
def test_the_yield_on_ev_says_nothing_of_a_cover_count_or_of_one_date(changes):
    assert "con deuda a" not in with_recorded_count(**changes)
