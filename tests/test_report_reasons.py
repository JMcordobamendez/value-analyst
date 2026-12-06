from decimal import Decimal

from test_report import cell

from valor.labels import labels_es
from valor.reasons import RAW_CODE
from valor.report import Notes, accounts_tables, figure, graham_table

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
    assert notes.items == [f"tratada como 0: {labels['liquid_investments']}, {labels['marketable_current']}"]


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
