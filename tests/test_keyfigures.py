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


def with_inputs(cell_, *inputs):
    return {**cell_, "inputs": list(inputs)}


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
            "history": {"first_year": 2022, "years_with_data": 4},
            "averages": avg, "market": {"yields": yields}}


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
    assert years == ()
    dated = key_rows(analysis(**{"avg.roce": gap("insufficient_history:roce@2019")}))[0]
    (template, years), = dated.footnotes
    assert template == ("ROCE medio (5 años) no está disponible (no hay cuentas de {years}: la historia "
                        "guardada es más corta): se muestra ROCE (ejercicio 2023)")
    assert years == (2019,)


def test_a_not_meaningful_preferred_measure_never_falls_back():
    row = choose([Measure("ROIC medio", cell(None, reason="all_years_not_meaningful",
                                             status="not_meaningful"), "pct"),
                  Measure("ROIC (ejercicio 2023)", cell("0.15"), "pct", note=kf.FALLBACK_NOTE)],
                 client_funds=False)
    assert row.cell is None and row.label == "ROIC medio"
    assert row.footnotes == (("ningún año tiene significado para esta cifra", ()),)
    dated = choose([Measure("Deuda / EBIT", cell(None, reason="input_not_meaningful:ebit@2023"
                                                            "(denominator<=0:ebit)", status="not_meaningful"),
                            "pct"),
                    Measure("B", cell("0.15"), "pct")], client_funds=False)
    assert dated.cell is None
    assert dated.footnotes == (("no significativa: «EBIT (resultado de explotación)» es cero o negativo "
                                "en {years}", (2023,)),)


def test_a_preferred_measure_with_mark_c_is_shown_as_it_is_today():
    row = choose([Measure("A", cell("0.1", "✓C"), "pct"), Measure("B", cell("0.2"), "pct")],
                 client_funds=False)
    assert row.label == "A" and row.cell["value"] == D("0.1") and row.footnotes == ()


def test_a_fallback_with_mark_c_is_refused_and_says_why():
    rows = key_rows(analysis(**{
        "growth.revenue_cagr10": gap("insufficient_history:revenue@2016"),
        "growth.revenue_cagr5": gap("insufficient_history:revenue@2021"),
        "growth.revenue_cagr3": with_inputs(cell("0.07", "✓C"), "revenue@2023", "revenue@2026")}))
    assert rows[6].cell is None and rows[6].label == "Ventas, CAGR 10 años"
    (text, years), = rows[6].footnotes
    assert text == ("no hay cuentas de {years}: la historia guardada es más corta; "
                    "no se usa Ventas, CAGR 5 años, por el mismo motivo en 2021; "
                    "no se usa Ventas, CAGR 3 años porque el crecimiento a 3 años partiría de 2023, un "
                    "ejercicio de cuentas combinadas, anterior a la separación de la empresa (marca C)")
    assert years == (2016,)


def test_the_refusal_of_a_combined_mark_names_the_year_it_starts_from_or_averages():
    cagr = Measure("Ventas, CAGR 3 años", with_inputs(cell("0.1", "✓C"), "revenue@2023", "revenue@2026"),
                   "pct", n=3)
    row = choose([Measure("Ventas, CAGR 10 años", gap(), "pct"), cagr], client_funds=False)
    assert row.footnotes[0][0].endswith("no se usa Ventas, CAGR 3 años porque el crecimiento a 3 años "
                                        "partiría de 2023, un ejercicio de cuentas combinadas, anterior a "
                                        "la separación de la empresa (marca C)")
    mean = cell("0.1", "✓C")
    mean["detail"] = {"years_used": [2022, 2023, 2024]}
    row = choose([Measure("ROCE medio (5 años)", gap(), "pct"), Measure("ROCE medio (3 años)", mean, "pct")],
                 client_funds=False)
    assert row.footnotes[0][0].endswith("no se usa ROCE medio (3 años) porque su cifra incluye 2022, un "
                                        "ejercicio de cuentas combinadas, anterior a la separación de la "
                                        "empresa (marca C)")
    row = choose([Measure("A", gap(), "pct"), Measure("B", cell("0.1", "✓C"), "pct")], client_funds=False)
    assert row.footnotes[0][0].endswith("no se usa B porque su cifra incluye un año de cuentas combinadas, "
                                        "anterior a la separación de la empresa (marca C)")


def test_a_fallback_with_a_combined_mark_among_others_is_still_refused():
    for mark in ("✓C", "QCJ", "P½C"):
        row = choose([Measure("A", gap(), "pct"), Measure("B", cell("0.1", mark), "pct")], client_funds=False)
        assert row.cell is None, mark


def test_single_year_roic_of_a_company_with_client_funds_is_refused():
    base = {"avg.roic": gap()}
    with_funds = analysis(**base)
    with_funds["series"]["solidity"]["client_float"] = {"2023": cell("-2607000000")}
    row = key_rows(with_funds)[1]
    assert row.cell is None and row.label == "ROIC medio (5 años) (toda la caja)"
    (text, _), = row.footnotes
    assert "no se usa ROIC (ejercicio 2023) porque la empresa guarda dinero de clientes" in text
    plain = key_rows(analysis(**base))[1]  # the same company without client funds
    assert plain.label == "ROIC (ejercicio 2023)" and plain.cell is not None


def test_the_single_year_roic_is_refused_only_with_client_funds_in_that_year():
    earlier = analysis(**{"avg.roic": gap()})  # client funds in 2022 only; the figure is 2023's
    earlier["fiscal_years"] = [2022, 2023]
    earlier["series"]["solidity"]["client_float"] = {"2022": cell("-1"), "2023": cell(None)}
    row = key_rows(earlier)[1]
    assert row.label == "ROIC (ejercicio 2023) (toda la caja)" and row.cell is not None
    assert kf.has_client_funds(earlier) and not kf.has_client_funds(earlier, 2023)
    now = analysis(**{"avg.roic": gap()})
    only_assets = cell(None, reason="missing_input:client_funds_obligations@2023")
    now["series"]["solidity"]["client_float"] = {"2023": only_assets}
    assert key_rows(now)[1].cell is None


def test_the_yields_fall_back_to_the_simple_ones_and_say_what_the_simple_fcf_is():
    no_dep = gap("missing_input:dep_ppe@2024(note_only)")
    rows = key_rows(analysis(**{"yield.fcf_yield_adjusted_last5": no_dep,
                                "yield.fcf_yield_conservative_last5": no_dep}))
    assert rows[2].label == "Rentabilidad FCF simple sobre VE ajustado (5 años)"
    assert rows[3].label == "Rentabilidad FCF simple sobre VE conservador (5 años)"
    (adjusted, years), = rows[2].footnotes
    assert adjusted == ("FCF simple = caja de las operaciones − capex total − principal de arrendamientos, "
                        "sin estimar el capex de mantenimiento: se muestra porque el FCF del motor no está "
                        "disponible (falta «Depreciación del inmovilizado material» de {years}: el informe "
                        "solo la da en las notas, sin cifra etiquetada)")
    assert years == (2024,)
    (conservative, years), = rows[3].footnotes
    assert conservative == ("FCF simple antes de arrendamientos = caja de las operaciones − capex total, sin "
                            "estimar el capex de mantenimiento: se muestra porque el FCF del motor no está "
                            "disponible (falta «Depreciación del inmovilizado material» de {years}: el "
                            "informe solo la da en las notas, sin cifra etiquetada)")
    assert years == (2024,)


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
    (text, years), = rows[5].footnotes
    assert text == ("Cobertura sobre intereses pagados: los intereses pagados son caja del estado de flujos "
                    "de efectivo y pueden incluir intereses de arrendamientos y de deudas que no son la "
                    "financiera; la cobertura sobre el gasto financiero no está disponible (falta «Gasto "
                    "por intereses de la deuda financiera» de {years}: el informe solo la da en las notas, "
                    "sin cifra etiquetada)")
    assert years == (2023,)


def test_the_growth_rows_walk_the_chain_ten_five_three_with_the_years_in_the_label():
    ten = gap("insufficient_history:revenue@2016")
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten}))
    assert rows[6].label == "Ventas, CAGR 5 años"
    (five, years), = rows[6].footnotes
    assert five == ("Crecimiento anual compuesto sobre 5 años, no sobre 10: Ventas, CAGR 10 años no está "
                    "disponible (no hay cuentas de {years}: la historia guardada es más corta)")
    assert years == (2016,)
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": ten}))
    assert rows[6].label == "Ventas, CAGR 3 años"
    (text, years), = rows[6].footnotes
    assert text == ("Crecimiento anual compuesto sobre 3 años, no sobre 10: Ventas, CAGR 10 años no está "
                    "disponible (no hay cuentas de {years}: la historia guardada es más corta)")
    assert years == (2016,)  # the missing 5-year figure is not named: the preferred's reason says it
    eps = key_rows(analysis(**{"growth.eps_diluted_cagr10": ten}))[7]
    assert eps.label == "BPA diluido, CAGR 5 años"


def test_net_debt_over_ebit_has_no_fallback_and_a_missing_one_keeps_its_row():
    rows = key_rows(analysis(**{"solidity/net_debt_ebit": gap("denominator<=0:ebit")}))
    assert rows[4].cell is None and rows[4].label == "Deuda financiera neta / EBIT"
    assert len(rows) == 8


def test_a_dash_row_names_every_fallback_it_did_not_use_with_its_reason():
    rows = key_rows(analysis(**{"avg.roce": gap(), "returns/roce": gap("not_tagged")}))
    assert rows[0].cell is None
    assert rows[0].footnotes == (("hacen falta al menos 3 años con significado; no se usa ROCE (ejercicio "
                                  "2023) porque el informe no trae esta línea", ()),)
    meaningless = cell(None, reason="all_years_not_meaningful", status="not_meaningful")
    row = choose([Measure("A", gap(), "pct"), Measure("B", meaningless, "pct")], client_funds=False)
    assert row.footnotes == (("hacen falta al menos 3 años con significado; no se usa B porque ningún año "
                              "tiene significado para esta cifra", ()),)
    # a fallback with no cell at all has nothing to say
    assert choose([Measure("A", gap(), "pct"), Measure("B", None, "pct")],
                  client_funds=False).footnotes == (("hacen falta al menos 3 años con significado", ()),)


def test_a_fallback_with_the_same_reason_as_the_preferred_is_not_named():
    no_price = gap("missing_input:price@2025(quote_not_stored)")
    row = choose([Measure("A", no_price, "pct"), Measure("B", no_price, "pct")], client_funds=False)
    assert row.cell is None
    assert row.footnotes == (("falta «Precio» de {years}: sin cotización guardada: `valor quote` la guarda",
                              (2025,)),)
    # the two yields of a company without a price say it once: their notes are the same
    rows = key_rows(analysis(**{"yield.fcf_yield_adjusted_last5": no_price,
                                "yield.fcf_yield_conservative_last5": no_price,
                                "yield.fcf_simple_yield_adjusted_last5": no_price,
                                "yield.fcf_simple_yield_conservative_last5": no_price}))
    assert rows[2].footnotes == rows[3].footnotes == row.footnotes
    # a not-meaningful fallback with the preferred's reason is not named either
    meaningless = cell(None, reason="missing_input:price@2025(quote_not_stored)", status="not_meaningful")
    assert choose([Measure("A", no_price, "pct"), Measure("B", meaningless, "pct")],
                  client_funds=False).footnotes == row.footnotes


def test_a_fallback_with_the_same_reason_in_other_years_says_so_and_a_different_one_says_it_in_full():
    note_only = "missing_input:dep_ppe@{}(note_only)"
    row = choose([Measure("ROIC medio", gap(note_only.format(2021)), "pct"),
                  Measure("ROIC (ejercicio 2025)", gap(note_only.format(2024)), "pct")], client_funds=False)
    assert row.footnotes == (("falta «Depreciación del inmovilizado material» de {years}: el informe solo la "
                              "da en las notas, sin cifra etiquetada; no se usa ROIC (ejercicio 2025), por "
                              "el mismo motivo en 2024", (2021,)),)
    other = choose([Measure("ROIC medio", gap(note_only.format(2021)), "pct"),
                    Measure("ROIC (ejercicio 2025)", gap("not_tagged"), "pct")], client_funds=False)
    assert other.footnotes[0][0].endswith("; no se usa ROIC (ejercicio 2025) porque el informe no trae "
                                          "esta línea")


def test_a_not_meaningful_reason_after_the_name_of_a_fallback_is_joined_with_a_colon():
    for code, said in (
            ("input_not_meaningful:interest_paid@2025(denominator<=0:interest_paid)",
             "no significativa: «Intereses pagados» es cero o negativo en 2025"),
            ("cagr_start_not_positive", "no significativo: el valor inicial no es positivo")):
        row = choose([Measure("A", gap(), "pct"),
                      Measure("B", cell(None, reason=code, status="not_meaningful"), "pct")],
                     client_funds=False)
        assert row.footnotes == ((f"hacen falta al menos 3 años con significado; no se usa B: {said}", ()),)


def test_the_cash_flow_note_speaks_of_any_year_and_the_roic_refusal_names_mark_c_before_funds():
    a = analysis(**{"yield.fcf_yield_adjusted_last5": gap("missing_input:dep_ppe@2024(note_only)")})
    a["fiscal_years"] = [2022, 2023]
    a["series"]["solidity"]["client_float"] = {"2022": cell("-1")}  # client funds only before the last year
    assert kf.CFO_CLIENT_FUNDS_NOTE in [t for t, _ in key_rows(a)[2].footnotes]
    both = analysis(**{"avg.roic": gap(), "returns/roic": with_inputs(cell("0.15", "✓C"), "roic@2023")})
    both["series"]["solidity"]["client_float"] = {"2023": cell("-1")}
    (text, _), = key_rows(both)[1].footnotes
    assert text.endswith("no se usa ROIC (ejercicio 2023) porque su cifra incluye 2023, un ejercicio de "
                         "cuentas combinadas, anterior a la separación de la empresa (marca C)")
    assert "guarda dinero de clientes" not in text


def test_the_diluted_eps_of_a_filer_that_never_tags_it_says_why_every_window_is_empty():
    never = gap("missing_input:eps_diluted@2025")
    rows = key_rows(analysis(**{"growth.eps_diluted_cagr10": gap("insufficient_history:eps_diluted@2015"),
                                "growth.eps_diluted_cagr5": never, "growth.eps_diluted_cagr3": never}))
    (text, years), = rows[7].footnotes
    assert rows[7].cell is None and years == (2015,)
    assert text == ("no hay cuentas de {years}: la historia guardada es más corta; no se usa "
                    "BPA diluido, CAGR 5 años porque falta «BPA diluido» de 2025; no se usa BPA diluido, "
                    "CAGR 3 años porque falta «BPA diluido» de 2025")


def test_a_row_that_shows_a_fallback_names_the_earlier_ones_refused_or_not_meaningful_not_the_missing():
    ten = gap("insufficient_history:revenue@2016")
    refused = with_inputs(cell("0.07", "✓C"), "revenue@2021", "revenue@2026")
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": refused}))
    assert rows[6].label == "Ventas, CAGR 3 años"
    (text, years), = rows[6].footnotes
    assert text == ("Crecimiento anual compuesto sobre 3 años, no sobre 10: Ventas, CAGR 10 años no está "
                    "disponible (no hay cuentas de {years}: la historia guardada es más corta); no se usa "
                    "Ventas, CAGR 5 años porque el crecimiento a 5 años partiría de 2021, un ejercicio de "
                    "cuentas combinadas, anterior a la separación de la empresa (marca C)")
    assert years == (2016,)
    meaningless = cell(None, reason="all_years_not_meaningful", status="not_meaningful")
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": meaningless}))
    (text, _), = rows[6].footnotes
    assert text.endswith("; no se usa Ventas, CAGR 5 años porque ningún año tiene significado para esta "
                         "cifra")
    # merely missing: the plain note, nothing more
    rows = key_rows(analysis(**{"growth.revenue_cagr10": ten, "growth.revenue_cagr5": gap()}))
    (text, _), = rows[6].footnotes
    assert text.endswith("(no hay cuentas de {years}: la historia guardada es más corta)")


def test_the_texts_the_reader_sees_are_fixed():
    assert kf.FALLBACK_NOTE == "{preferred} no está disponible ({why}): se muestra {shown}"
    assert kf.REFUSAL_COMBINED == ("su cifra incluye un año de cuentas combinadas, anterior a la "
                                   "separación de la empresa (marca C)")
    assert kf.REFUSAL_COMBINED_FROM == ("su cifra incluye {year}, un ejercicio de cuentas combinadas, "
                                        "anterior a la separación de la empresa (marca C)")
    assert kf.REFUSAL_COMBINED_CAGR == ("el crecimiento a {n} años partiría de {year}, un ejercicio de "
                                        "cuentas combinadas, anterior a la separación de la empresa "
                                        "(marca C)")
    assert kf.REFUSAL_CLIENT_FUNDS_ROIC == ("la empresa guarda dinero de clientes y el ROIC de un solo año "
                                            "da saltos con ese dinero: sin media no es una cifra fiable")
    assert kf.SIMPLE_FCF_NOTE == ("FCF simple = caja de las operaciones − capex total − principal de "
                                  "arrendamientos, sin estimar el capex de mantenimiento: se muestra porque "
                                  "el FCF del motor no está disponible ({why})")
    assert kf.SIMPLE_FCF_BEFORE_LEASES_NOTE == (
        "FCF simple antes de arrendamientos = caja de las operaciones − capex total, sin estimar el capex "
        "de mantenimiento: se muestra porque el FCF del motor no está disponible ({why})")
    assert kf.INTEREST_PAID_BASE == (
        "Cobertura sobre intereses pagados: los intereses pagados son caja del estado de flujos de efectivo "
        "y pueden incluir intereses de arrendamientos y de deudas que no son la financiera")
    assert kf.INTEREST_PAID_NOTE == (kf.INTEREST_PAID_BASE + "; la cobertura sobre el gasto financiero no "
                                     "está disponible ({why})")
    assert kf.FEWER_YEARS_NOTE == ("Crecimiento anual compuesto sobre {n} años, no sobre 10: {preferred} "
                                   "no está disponible ({why})")


def test_a_why_with_braces_is_not_a_format_string():
    row = choose([Measure("A", cell(None, reason="not_tagged {x}"), "pct"),
                  Measure("B", cell("0.1"), "pct", note="{preferred}: {why} -> {shown}")], client_funds=False)
    assert row.footnotes[0][0].startswith("A: ")


def test_a_missing_year_from_the_first_stored_year_on_says_not_all_the_lines_are_stored():
    """«No hay cuentas de 2022» is false when 2022 is stored and some lines are missing (Pluxee)."""
    ten = gap("insufficient_history:revenue@2022")
    (text, years), = key_rows(analysis(**{"growth.revenue_cagr10": ten}))[6].footnotes
    assert text.startswith("Crecimiento anual compuesto sobre 5 años, no sobre 10: Ventas, CAGR 10 años no "
                           "está disponible (no están guardadas todas las líneas de {years}: la historia "
                           "guardada es más corta)")
    assert years == (2022,)
