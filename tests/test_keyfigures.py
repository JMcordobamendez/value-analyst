from decimal import Decimal

from valor import keyfigures as kf
from valor.keyfigures import Measure, choose, key_rows

D = Decimal


def cell(value, mark="✓", reason=None, status=None):
    out = {"value": None if value is None else D(str(value)), "mark": mark if value is not None else "—",
           "status": status or ("official" if value is not None else "missing")}
    if reason:
        out["reason"] = reason
    return out


def gap(reason="insufficient_history:needs_3_meaningful_years"):
    return cell(None, reason=reason)


def analysis(**over):
    """A complete analysis for the eight rows: every figure has a value unless ``over`` says otherwise.
    ``over`` maps ``group.key`` (or ``avg.name`` / ``yield.key``) to a cell."""
    series = {"returns": {"roce": {"2023": cell("0.2")}, "roic": {"2023": cell("0.15")}},
              "solidity": {"net_debt_ebit": {"2023": cell("1.25")}, "interest_cover": {"2023": cell("12")},
                           "interest_cover_paid": {"2023": cell("8", "✓J")}},
              "growth": {f"{n}_cagr{k}": {"2023": cell("0.05")}
                         for n in ("revenue", "eps_diluted") for k in (3, 5, 10)}}
    avg = {"roce": {"last5": cell("0.18")}, "roic": {"last5": cell("0.12")}}
    yields = {"fcf_yield_adjusted_last5": cell("0.07", "Q"),
              "fcf_yield_conservative_last5": cell("0.06", "Q"),
              "fcf_simple_yield_adjusted_last5": cell("0.05", "QJ"),
              "fcf_simple_yield_conservative_last5": cell("0.04", "Q")}
    for path, value in over.items():
        if "/" in path:  # ``returns/roce``: a series of a group
            group, key = path.split("/")
            series[group][key] = {"2023": value}
            continue
        head, _, tail = path.partition(".")  # ``avg.roce``, ``yield.<key>``, ``growth.revenue_cagr10``
        if head == "avg":
            avg[tail]["last5"] = value
        elif head == "yield":
            yields[tail] = value
        else:
            series[head][tail] = {"2023": value}
    return {"fiscal_years": [2023], "latest_balance": {"fiscal_year": 2023}, "series": series,
            "averages": avg, "market": {"yields": yields}}


def labels(rows):
    return [(r.label, None if r.cell is None else str(r.cell["value"])) for r in rows]


def test_with_every_preferred_measure_the_eight_rows_are_today_s():
    rows = key_rows(analysis())
    assert [r.label for r in rows] == [
        "ROCE medio (5 años)", "ROIC medio (5 años)", "Rentabilidad FCF sobre VE ajustado (5 años)",
        "Rentabilidad FCF sobre VE conservador (5 años)", "Deuda financiera neta / EBIT",
        "Cobertura de intereses", "Ventas, CAGR 10 años", "BPA diluido, CAGR 10 años"]
    assert all(r.footnotes == () for r in rows)


def test_a_missing_preferred_measure_falls_back_and_the_label_names_the_measure_shown():
    rows = key_rows(analysis(**{"avg.roce": gap()}))
    assert rows[0].label == "ROCE (ejercicio 2023)" and str(rows[0].cell["value"]) == "0.2"
    (template, years), = rows[0].footnotes
    assert template == ("ROCE medio (5 años) no está disponible (hacen falta al menos 3 años con "
                        "significado): se muestra ROCE (ejercicio 2023)")


def test_a_not_meaningful_preferred_measure_never_falls_back():
    row = choose([Measure("ROIC medio", cell(None, reason="all_years_not_meaningful",
                                             status="not_meaningful"), "pct"),
                  Measure("ROIC (ejercicio 2023)", cell("0.15"), "pct", note=kf.FALLBACK_NOTE)],
                 client_funds=False)
    assert row.cell is None and row.label == "ROIC medio"
    assert row.footnotes == (("ningún año tiene significado para esta cifra", ()),)


def test_a_fallback_with_mark_c_is_refused_and_says_why():
    rows = key_rows(analysis(**{"growth.revenue_cagr10": gap("insufficient_history:revenue@2016"),
                                "growth.revenue_cagr5": gap("insufficient_history:revenue@2021"),
                                "growth.revenue_cagr3": cell("0.07", "✓C")}))
    assert rows[6].cell is None and rows[6].label == "Ventas, CAGR 10 años"
    (text, years), = rows[6].footnotes
    assert text.startswith("no hay cuentas de {years}: la historia guardada es más corta")
    assert "no se usa Ventas, CAGR 3 años porque su cifra es de un año de cuentas combinadas" in text
    assert years == (2016,)


def test_a_fallback_with_a_combined_mark_among_others_is_still_refused():
    for mark in ("✓C", "QCJ", "P½C"):
        row = choose([Measure("A", gap(), "pct"), Measure("B", cell("0.1", mark), "pct")], client_funds=False)
        assert row.cell is None, mark


def test_single_year_roic_of_a_company_with_client_funds_is_refused():
    base = {"avg.roic": gap()}
    with_funds = analysis(**base)
    with_funds["series"]["solidity"]["client_float"] = {"2023": cell("-2607000000")}
    row = key_rows(with_funds)[1]
    assert row.cell is None and row.label == "ROIC medio (5 años)"
    (text, _), = row.footnotes
    assert "no se usa ROIC (ejercicio 2023) porque la empresa guarda dinero de clientes" in text
    plain = key_rows(analysis(**base))[1]  # the same company without client funds
    assert plain.label == "ROIC (ejercicio 2023)" and plain.cell is not None


def test_the_yields_fall_back_to_the_simple_ones_and_say_what_the_simple_fcf_is():
    no_dep = gap("missing_input:dep_ppe@2024(note_only)")
    rows = key_rows(analysis(**{"yield.fcf_yield_adjusted_last5": no_dep,
                                "yield.fcf_yield_conservative_last5": no_dep}))
    assert rows[2].label == "Rentabilidad FCF simple sobre VE ajustado (5 años)"
    assert rows[3].label == "Rentabilidad FCF simple sobre VE conservador (5 años)"
    (adjusted, _), = rows[2].footnotes
    assert adjusted.startswith("FCF simple = caja de las operaciones − capex total − principal de "
                               "arrendamientos, sin estimar el capex de mantenimiento: se usa porque el FCF "
                               "del motor no está disponible (falta «Depreciación del inmovilizado material»")
    (conservative, _), = rows[3].footnotes
    assert conservative.startswith(
        "FCF simple antes de arrendamientos = caja de las operaciones − capex total, ")


def test_a_simple_yield_of_a_company_with_client_funds_carries_the_cash_flow_note():
    a = analysis(**{"yield.fcf_yield_adjusted_last5": gap("missing_input:dep_ppe@2024(note_only)")})
    a["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    texts = [t for t, _ in key_rows(a)[2].footnotes]
    assert kf.CFO_CLIENT_FUNDS_NOTE in texts
    assert kf.CFO_CLIENT_FUNDS_NOTE == (
        "La caja de las operaciones incluye la variación de los fondos de clientes")


def test_the_interest_cover_falls_back_to_the_paid_interest_with_its_note():
    no_expense = gap("missing_input:interest_expense_debt@2023(note_only)")
    rows = key_rows(analysis(**{"solidity/interest_cover": no_expense}))
    assert rows[5].label == "Cobertura de intereses (sobre intereses pagados)"
    (text, _), = rows[5].footnotes
    assert text.startswith("Cobertura sobre intereses pagados: los intereses pagados son caja del estado de "
                           "flujos de efectivo y pueden incluir intereses de arrendamientos y de otra deuda")


def test_the_growth_rows_walk_the_chain_ten_five_three_with_the_years_in_the_label():
    ten = gap("insufficient_history:revenue@2016")
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten}))
    assert rows[6].label == "Ventas, CAGR 5 años"
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": ten}))
    assert rows[6].label == "Ventas, CAGR 3 años"
    (text, _), = rows[6].footnotes
    assert text.startswith("Crecimiento anual compuesto sobre 3 años, no sobre 10: Ventas, CAGR 10 años "
                           "no está disponible (no hay cuentas de {years}")
    eps = key_rows(analysis(**{"growth.eps_diluted_cagr10": ten}))[7]
    assert eps.label == "BPA diluido, CAGR 5 años"


def test_net_debt_over_ebit_has_no_fallback_and_a_missing_one_keeps_its_row():
    rows = key_rows(analysis(**{"solidity/net_debt_ebit": gap("denominator<=0:ebit")}))
    assert rows[4].cell is None and rows[4].label == "Deuda financiera neta / EBIT"
    assert len(rows) == 8


def test_no_fallback_with_a_value_leaves_a_dash_with_the_reason_of_the_preferred():
    rows = key_rows(analysis(**{"avg.roce": gap(), "returns/roce": gap("not_tagged")}))
    assert rows[0].cell is None
    assert rows[0].footnotes == (("hacen falta al menos 3 años con significado", ()),)


def test_the_texts_the_reader_sees_are_fixed():
    assert kf.FALLBACK_NOTE == "{preferred} no está disponible ({why}): se muestra {shown}"
    assert kf.REFUSAL_COMBINED == ("su cifra es de un año de cuentas combinadas, anterior a la separación "
                                   "de la empresa (marca C)")
    assert kf.REFUSAL_CLIENT_FUNDS_ROIC == ("la empresa guarda dinero de clientes y el ROIC de un solo año "
                                            "da saltos con ese dinero: sin media no es una cifra fiable")
    assert kf.SIMPLE_FCF_NOTE.endswith("el FCF del motor no está disponible ({why})")
    assert kf.INTEREST_PAID_NOTE.endswith("no está disponible ({why})")
    assert kf.FEWER_YEARS_NOTE == ("Crecimiento anual compuesto sobre {n} años, no sobre 10: {preferred} "
                                   "no está disponible ({why})")


def test_a_why_with_braces_is_not_a_format_string():
    row = choose([Measure("A", cell(None, reason="not_tagged {x}"), "pct"),
                  Measure("B", cell("0.1"), "pct", note="{preferred}: {why} -> {shown}")], client_funds=False)
    assert row.footnotes[0][0].startswith("A: ")
