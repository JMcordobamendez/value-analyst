from decimal import Decimal

from test_report import cell, compare_stub

from valor.labels import labels_es
from valor.reasons import RAW_CODE
from valor.report import (
    Notes,
    accounts_tables,
    compare_tables,
    figure,
    graham_table,
    identity_tables,
    overrides_tables,
)

D = Decimal


def test_a_missing_figure_says_why_in_spanish_not_with_the_code():
    notes = Notes()
    text = figure(cell(None, reason="missing_input:dep_ppe@2024(note_only)"), "millions", notes)
    assert text == "— [1]"
    assert notes.items == ["falta «Depreciación del inmovilizado material» de 2024: el informe solo la "
                           "da en las notas, sin cifra etiquetada"]


def test_notes_that_differ_only_in_the_year_are_one_note_with_the_years_as_ranges():
    notes = Notes()
    cells = [cell(None, reason=f"missing_input:dep_ppe@{y}(note_only)") for y in (2024, 2025, 2026, 2023)]
    refs = [figure(c, "millions", notes) for c in cells]
    assert refs == ["— [1]"] * 4
    assert notes.items == ["falta «Depreciación del inmovilizado material» de 2023-2026: el informe solo "
                           "la da en las notas, sin cifra etiquetada"]
    other = Notes()
    for y in (2024, 2026):
        figure(cell(None, reason=f"missing_input:dep_ppe@{y}(note_only)"), "millions", other)
    assert "de 2024, 2026:" in other.items[0]  # a gap between the years is never hidden


def test_notes_that_differ_in_more_than_the_year_stay_apart():
    notes = Notes()
    figure(cell(None, reason="missing_input:dep_ppe@2024(note_only)"), "millions", notes)
    figure(cell(None, reason="missing_input:sbc@2024(note_only)"), "millions", notes)
    figure(cell(None, reason="not_tagged"), "millions", notes)
    assert len(notes.items) == 3 and notes.items[2] == "el informe no trae esta línea"


def test_an_enterprise_value_at_or_below_zero_reads_without_the_old_suffix():
    notes = Notes()
    figure(cell(None, reason="denominator<=0:adjusted_ev"), "pct", notes)
    assert notes.items == ["no significativa: el VE ajustado es cero o negativo"]


def test_an_assumed_zero_names_its_lines_in_spanish():
    notes = Notes()
    value = cell("3") | {"notes": ["assumed_zero:liquid_investments@2026",
                                   "assumed_zero:marketable_current@2026"]}
    assert figure(value, "millions", notes).endswith("[1]")
    labels = labels_es()
    assert notes.items == [f"tratada como 0: {labels['liquid_investments']}; {labels['marketable_current']}"]


def test_the_split_warning_of_the_accounts_is_spanish():
    accounts = {"currency": "USD", "fiscal_years": [2023], "share_count_check": "jump",
                "lines": [{"line_item": "revenue", "label": "Revenue", "statement": "is",
                           "unit": "currency", "values": {"2023": cell("1000")}}]}
    text = accounts_tables(accounts)["accounts_is"]
    assert ("- Cifras por acción: salto en el recuento de acciones: puede haber una partición "
            "después del último informe anual") in text
    assert "Per-share lines" not in text


def test_the_omitted_lines_say_the_reason_in_spanish():
    accounts = {"currency": "USD", "fiscal_years": [2023], "share_count_check": "ok",
                "lines": [{"line_item": "revenue", "label": "Revenue", "statement": "is",
                           "unit": "currency", "values": {"2023": cell("1000")}},
                          {"line_item": "rnd", "label": "I+D", "statement": "is", "unit": "currency",
                           "values": {"2023": cell(None, reason="ambiguous_concept:rnd")}}]}
    text = accounts_tables(accounts)["accounts_is"]
    assert "Sin dato en ningún año: I+D (el concepto del informe puede ser esta línea" in text
    assert not RAW_CODE.search(text.replace("accounts_is", ""))


def graham_result(why):
    return {"currency": "USD", "passed": 0, "of": 1, "covered": 0, "failed": 0, "unknown": 1,
            "criteria": [{"id": "dividends", "label": "Dividendos", "verdict": "unknown", "why": why,
                          "years": [2022, 2023], "figures": {}}]}


def test_the_graham_reason_is_read_part_by_part():
    text = graham_table(graham_result("insufficient_history:7_of_10_years,fails_in:[2019, 2020]"))
    assert "hay 7 de los 10 años que se piden; no cumple en 2019-2020" in text
    assert "insufficient_history" not in text and "fails_in" not in text


def test_the_graham_product_keeps_its_spanish_decimal_comma():
    text = graham_table(graham_result("per_x_pb=17.3"))
    assert "PER por precio / valor contable: 17,3" in text


# ---- fix round 1 ------------------------------------------------------------------------------


def test_two_ids_that_name_the_same_line_are_named_once_in_the_assumed_zero():
    notes = Notes()
    value = cell("3") | {"notes": ["assumed_zero:capex_intangibles[quarter:current]@2026",
                                   "assumed_zero:capex_intangibles[quarter:prior]@2026"]}
    assert figure(value, "millions", notes).endswith("[1]")
    assert notes.items == ["tratada como 0: Inversión en intangibles"]


def test_the_assumed_zero_separates_its_lines_with_semicolons_in_the_order_the_engine_gives():
    notes = Notes()
    value = cell("3") | {"notes": ["assumed_zero:lease_current@2026", "assumed_zero:st_debt@2026"]}
    figure(value, "millions", notes)
    labels = labels_es()
    assert labels["lease_current"] > labels["st_debt"]  # in reverse order: a sort would swap them
    assert notes.items == [f"tratada como 0: {labels['lease_current']}; {labels['st_debt']}"]


def test_an_omitted_line_says_a_reason_once_with_its_years_as_a_range():
    accounts = {"currency": "USD", "fiscal_years": [2022, 2023, 2024], "share_count_check": "ok",
                "lines": [{"line_item": "revenue", "label": "Revenue", "statement": "is",
                           "unit": "currency", "values": {"2022": cell("1")}},
                          {"line_item": "dep_ppe", "label": "Depreciación", "statement": "cf",
                           "unit": "currency",
                           "values": {str(y): cell(None, reason=f"missing_input:dep_ppe@{y}(note_only)")
                                      for y in (2022, 2023, 2024)}}]}
    text = accounts_tables(accounts)["accounts_cf"]
    sentence = ("falta «Depreciación del inmovilizado material» de 2022-2024: el informe solo la da "
                "en las notas, sin cifra etiquetada")
    assert text.count(sentence) == 1 and f"Sin dato en ningún año: Depreciación ({sentence})" in text


def override_item(effect, why, figures=0):
    return {"id": 1, "key": "us-gaap:Revenues", "line": "revenue", "from": "2020", "to": "2024",
            "semantic": False, "effect": effect, "why": why, "figures": figures, "reason": "porque sí"}


def test_the_overrides_table_says_why_an_override_has_no_effect_or_was_undone_in_spanish():
    undone = ("undone: its figures revert to the mapped value, or to missing:no_mapping if no mapped "
              "concept is reported")
    text = overrides_tables([override_item("removed", undone)])["overrides"]
    assert ("- [1] deshecho: sus cifras vuelven al valor mapeado, o quedan sin cifra si ningún concepto "
            "mapeado se informa") in text
    kept = override_item("removed", "undone, but the stored figures keep the value it gave until the next "
                         "`valor fetch`: fetch again before the report is printed", 2)
    assert ("- [1] deshecho, pero las cifras guardadas conservan el valor que dio hasta el próximo "
            "`valor fetch`: vuelve a descargar antes de imprimir el informe") in overrides_tables(
                [kept])["overrides"]
    none = override_item("no_effect", "no figure uses it: the concept is not reported for this line, "
                         "unit and range of years (check its spelling and --from/--to), or the company "
                         "has not been fetched since")
    assert ("- [1] ninguna cifra lo usa: el concepto no figura en el informe para esta línea, unidad y "
            "rango de años (revisa su ortografía y --from/--to), o la empresa no se ha descargado "
            "desde entonces") in overrides_tables([none])["overrides"]
    for item in (override_item("removed", undone), kept, none):
        assert not RAW_CODE.search(overrides_tables([item])["overrides"].replace("us-gaap", ""))


def test_a_company_not_covered_says_why_in_spanish():
    stub = compare_stub()
    stub["not_covered"] = [
        {"company": "NOPE", "reason": "not_fetched: 'NOPE' has not been fetched yet: run `valor fetch NOPE`"},
        {"company": "AAA", "reason": "duplicate"},
        {"company": "EMPTY", "reason": "no_data: Empty Inc. has no annual figures stored"}]
    text = compare_tables(stub)["compare"]
    assert "- No cubierta: NOPE (no se ha descargado todavía: `valor fetch NOPE`)" in text
    assert "- No cubierta: AAA (ya está en la comparación)" in text
    assert "- No cubierta: EMPTY (no tiene cifras anuales guardadas)" in text
    assert not RAW_CODE.search(text.replace("valor-table", ""))


def test_the_identity_ficha_says_what_check_3_did_not_look_at_without_the_code():
    identity = {"standard": "ifrs-full", "pdf": {
        "years": {}, "interim": True,
        "not_looked": [{"why": "not_compared", "line_item": "revenue", "fiscal_year": 2018}]}}
    text = identity_tables(identity)["identity"]
    assert "no comparada: " in text and "(not_compared)" not in text
    assert "ltm:mixed_sources" not in text
    assert text.count("los doce meses que mezclan piezas de ESEF y de PDF lo dicen") == 1
    assert "dos fuentes distintas" not in text  # said once, not repeated in a parenthesis


def test_a_peer_that_is_stale_or_without_a_chart_or_contrast_source_says_so_in_spanish():
    stub = compare_stub()
    stub["not_covered"] = [
        {"company": "OLD", "reason": "stale_data: run valor fetch OLD again (data stored by chart 3 / "
                                     "mapping 4; running chart 5 / mapping 6)"},
        {"company": "PDF", "reason": "stale_data: run valor pdf-recheck PDF (its PDF figures were "
                                     "assembled by a 1; running a 2)"},
        {"company": "IFRS", "reason": "chart: no IFRS mapping loaded"},
        {"company": "LINK", "reason": "not_fetched: the cross-check sec:0000000001 of Link Corp is not "
                                      "stored: fetch the company again"}]
    text = compare_tables(stub)["compare"]
    assert ("- No cubierta: OLD (sus datos guardados son de una versión anterior del motor: "
            "`valor fetch OLD` los renueva)") in text
    assert ("- No cubierta: PDF (sus cifras de PDF son de una versión anterior del motor: "
            "`valor pdf-recheck PDF` las renueva)") in text
    assert "- No cubierta: IFRS (no hay cargado el mapa de cuentas IFRS que necesita)" in text
    assert ("- No cubierta: LINK (falta en el almacén la fuente de contraste de la empresa: hay que "
            "descargar la empresa otra vez)") in text
    assert "descargado todavía" not in text and not RAW_CODE.search(text.replace("valor-table", ""))


def test_the_two_pdf_override_texts_and_an_unknown_one_are_said_in_spanish():
    pdf = override_item("removed", "undone, but the stored PDF figures keep the line it gave until the "
                        "next `valor pdf-recheck`: recheck before the report is printed", 1)
    assert ("- [1] deshecho, pero las cifras de PDF guardadas conservan la línea que dio hasta el "
            "próximo `valor pdf-recheck`: revisa antes de imprimir el informe") in overrides_tables(
                [pdf])["overrides"]
    label = override_item("no_effect", "no PDF figure uses this label: check its spelling, the language "
                          "and the --from/--to range, or that the report has been imported")
    assert ("- [1] ninguna cifra de PDF usa esta etiqueta: revisa su ortografía, el idioma y el rango "
            "--from/--to, o que el informe esté importado") in overrides_tables([label])["overrides"]
    new = override_item("no_effect", "something the engine will say tomorrow")
    assert "- [1] motivo del motor: `something the engine will say tomorrow`" in overrides_tables(
        [new])["overrides"]
