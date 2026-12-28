import ast
import re
from pathlib import Path

import pytest

import valor
from valor import reasons
from valor.reasons import (
    FAMILIES,
    GAP_TEXT,
    JUDGEMENT_TEXT,
    RAW_CODE,
    UNTRANSLATED,
    cell_sentence,
    cell_text,
    explain,
    explain_graham,
    name_es,
    year_ranges,
)

SRC = Path(valor.__file__).parent


def test_the_four_examples_of_the_spec_read_in_plain_spanish():
    assert cell_sentence("missing_input:dep_ppe@2024(note_only)") == (
        "falta «Depreciación del inmovilizado material» de 2024: el informe solo la da en las "
        "notas, sin cifra etiquetada")
    assert cell_sentence("insufficient_history:revenue@2016") == (
        "no hay «Ingresos» de 2016: la historia guardada es más corta")
    assert cell_sentence("insufficient_history:needs_3_meaningful_years") == (
        "hacen falta al menos 3 años con significado")
    assert cell_sentence("filing_missing:total_equity@2018") == (
        "falta el informe de 2018 en mitad de la serie")


def test_the_cell_sentence_of_the_ifrs_filer_gap_names_the_remedy():
    assert cell_sentence("missing_input:lease_principal_paid@2021(not_tagged_ifrs_filer)") == (
        "falta «Principal de arrendamientos pagado» de 2021: la empresa presenta sus cuentas con NIIF y no "
        "etiqueta el principal pagado de sus arrendamientos: no se supone cero. Si lo etiqueta con un "
        "concepto propio, se puede clasificar a mano como partida de las cuentas; si no lo etiqueta de "
        "ninguna forma, el hueco se queda")


def test_a_nested_reason_translates_its_inside_with_the_same_registry():
    code = "missing_input:maintenance_capex@2024(missing_input:dep_ppe@2024(note_only))"
    text, years = cell_text(code)
    assert years == (2024,) and text.count("{years}") == 1
    assert text == ("falta «Capex de mantenimiento» de {years}: falta «Depreciación del inmovilizado "
                    "material»: el informe solo la da en las notas, sin cifra etiquetada")
    # the price: no year, and the inside is a family of its own
    assert cell_sentence("missing_input:price(quote_not_stored)") == (
        "falta «Precio»: sin cotización guardada: falta apuntar el precio")


def test_a_line_missing_in_the_interim_balance_is_named_and_keeps_its_inside():
    # latest.py rewrites the synthetic year of the interim balance sheet as ``@interim``
    code = "missing_input:marketable_current@interim(ambiguous_concept:us-gaap:MarketableSecurities)"
    text, years = cell_text(code)
    assert years == () and "{years}" not in text
    assert text == ("falta «Valores negociables, corrientes» del balance intermedio: el concepto del "
                    "informe puede ser esta línea, otra línea parecida o un total que las suma")
    assert cell_sentence("missing_input:cash@interim") == (
        "falta «Efectivo y equivalentes» del balance intermedio")


def test_a_year_is_said_once_however_deep_the_reason_goes():
    code = "missing_input:ebit(insufficient_history:revenue@2016)"
    text, years = cell_text(code)
    assert years == (2016,) and text.count("{years}") == 1
    assert cell_sentence(code) == (
        "falta «EBIT (resultado de explotación)» de 2016: la historia guardada es más corta")
    code = "input_not_meaningful:roic@2020(denominator<=0:invested_capital)"
    assert cell_sentence(code).count("2020") == 1


def test_two_lines_joined_by_a_plus_are_both_named():
    assert cell_sentence("missing_input:st_debt+lt_debt@2023(not_tagged)").startswith(
        "falta «Deuda financiera a corto plazo» y «Deuda financiera a largo plazo» de 2023")


@pytest.mark.parametrize("code, words", [
    ("not_tagged", "el informe no trae esta línea"),
    ("no_filing_for_year", "la historia guardada es más corta"),
    ("denominator<=0:ebit", "no significativa: «EBIT (resultado de explotación)» es cero o negativo"),
    ("denominator<=0:adjusted_ev", "el VE ajustado es cero o negativo"),
    ("cagr_end_not_positive", "el valor final no es positivo"),
    ("cagr_start_not_positive", "el valor inicial no es positivo"),
    ("insufficient_history:needs_3_values", "hacen falta al menos 3 cifras"),
    ("insufficient_history:needs_3_meaningful_values", "al menos 3 cifras con significado"),
    ("insufficient_history:7_of_10_years", "hay 7 de los 10 años que se piden"),
    ("insufficient_history:fcf_window7", "la ventana pide 7 años"),
    ("pdf_check_failed:scale", "la escala de la tabla"),
    ("non_contiguous_years:fcf_last5(2021)", "faltan años en mitad de la ventana: 2021"),
    ("share_count_check:jump", "puede haber una partición"),
    ("share_count_check:not_available", "no hay recuento de acciones en la portada"),
    ("input_not_meaningful:roic@2020(denominator<=0:invested_capital)", "no significativa"),
    ("missing_input:interest_paid@2025(paid_tagged_as_receipt)", "como dinero cobrado"),
])
def test_each_family_has_a_sentence_a_reader_can_use(code, words):
    assert words in cell_sentence(code), cell_sentence(code)
    assert not RAW_CODE.search(cell_sentence(code)), cell_sentence(code)


def test_a_code_nobody_knows_prints_the_engine_code_and_says_so():
    assert explain("zzz_made_up") is None
    assert cell_sentence("zzz_made_up") == UNTRANSLATED.format(code="zzz_made_up")
    assert UNTRANSLATED == "motivo del motor: `{code}`"


def test_the_family_sentences_of_today_are_kept_word_for_word():
    assert explain("insufficient_history:revenue@2016") == (
        "historia insuficiente: no hay años bastantes para calcularla")
    assert explain("missing_input:dep_ppe@2024(note_only)") == "falta una cifra de la que se calcula"
    assert explain("missing_input:price(quote_not_stored)") == (
        "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla")
    assert explain("floor_binds") == (
        "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación")
    assert dict(GAP_TEXT)["note_only"] == "solo en las notas del informe ESEF: texto sin cifra etiquetada"
    assert dict(JUDGEMENT_TEXT)["leases_inside_debt"] == (
        "los arrendamientos van dentro de la deuda de la empresa")


def test_the_first_family_that_matches_wins_so_the_specific_ones_come_first():
    prefixes = [f.prefix for f in FAMILIES]
    assert prefixes.index("missing_input:price") < prefixes.index("missing_input:")
    assert prefixes.index("quote_not_stored") < prefixes.index("quote_")
    assert prefixes.index("cagr_start_not_positive") < prefixes.index("cagr_")
    assert prefixes.index("pdf_check_failed:scale") < prefixes.index("pdf_check_failed:")
    assert prefixes.index("not_tagged_ifrs_filer") < prefixes.index("not_tagged")
    assert prefixes.index("not_tagged_but_ifrs16_lease_liabilities_reported") < prefixes.index("not_tagged")


def test_a_note_nobody_explains_in_unknowns_still_has_its_sentence():
    silent = [f for f in FAMILIES if f.note and not f.shown]
    assert {f.prefix for f in silent} >= {"total_equity=equity_attrib+minorities_bs",
                                           "growth_capex_on_total_capex_with_ppe_ratio"}
    assert all(f.cell for f in silent)
    assert all(f.prefix not in dict(JUDGEMENT_TEXT) for f in silent)


def test_a_line_name_comes_from_the_chart_then_the_derived_names_then_itself():
    assert name_es("dep_ppe@2024") == "Depreciación del inmovilizado material"
    assert name_es("net_debt") == "Deuda financiera neta"
    assert name_es("ebit_eur") == "EBIT (resultado de explotación) en euros"
    assert name_es("something_new") == "something_new"
    assert name_es("fcf_before_split_prior") == "FCF antes de la separación del periodo anterior"
    assert name_es("revenue_prior") == "Ingresos del periodo anterior"
    assert name_es("capex[ltm]") == "Capex (últimos doce meses)"
    assert name_es("capex[quarter:current]") == "Capex"


def test_year_ranges_joins_runs_and_never_hides_a_gap():
    assert year_ranges([2014, 2015, 2016, 2019]) == "2014-2016, 2019"
    assert year_ranges([]) == "—"


def test_graham_reasons_are_read_part_by_part():
    why = "insufficient_history:7_of_10_years,fails_in:[2019, 2020],dividends_not_tagged:[2012]"
    text = explain_graham(why)
    assert text == ("hay 7 de los 10 años que se piden; no cumple en 2019-2020; "
                    "la empresa no etiqueta los dividendos en 2012")
    assert explain_graham("fails:current_ratio>=2") == "el ratio corriente es inferior a 2"
    both = "current_ratio>=2,long_term_debt<=net_current_assets"  # the spec's own example of C1
    assert explain_graham(f"fails:{both}") == (
        "el ratio corriente es inferior a 2; la deuda a largo plazo supera el activo corriente neto")
    assert explain_graham(f"cannot_check:{both}") == (
        "no se puede comprobar que el ratio corriente llegue a 2; no se puede comprobar que la deuda "
        "a largo plazo no supere el activo corriente neto")
    assert explain_graham(f"fails:{both},fails_in:[2019, 2020]").endswith("activo corriente neto; "
                                                                           "no cumple en 2019-2020")
    assert explain_graham("cannot_check:long_term_debt<=net_current_assets") == (
        "no se puede comprobar que la deuda a largo plazo no supere el activo corriente neto")
    assert explain_graham("start_eps_not_positive") == "el BPA medio inicial no es positivo"
    assert explain_graham("per_x_pb=17,3") == "PER por precio / valor contable: 17,3"
    assert explain_graham("no_figure:missing_input:eps_diluted@2013(note_only)").startswith(
        "sin cifra: falta «BPA diluido» de 2013")


# ---- one real code of the engine -> the exact sentence, for every family that has sub-codes ----

REAL_CODES = [
    ("quote_not_stored", "sin cotización guardada: falta apuntar el precio"),
    ("quote_disagree:price_mismatch", "las fuentes de cotización no coinciden: no se toma ningún precio"),
    ("quote_single_source:alphavantage", "una sola fuente de cotización: no basta para fijar el precio"),
    ("quote_unavailable:no_source_answered", "ninguna fuente de cotización respondió"),
    ("quote_currency_missing", "la cotización guardada no trae la moneda"),
    ("quote_date_missing", "la cotización guardada no trae la fecha"),
    ("quote_something_new", "la cotización guardada no sirve"),
    ("per_share_refused:share_count_check:jump",
     "por acción, rechazada: el recuento de acciones no casa con el informe"),
    ("per_share_refused:share_count_check:not_available",
     "por acción, rechazada: no se pudo comprobar el recuento de acciones "
     "(la portada no trae recuento con el que compararlo)"),
    ("per_share_refused:share_count_check:not_recorded",
     "por acción, rechazada: no se pudo comprobar el recuento de acciones (la comprobación no se guardó)"),
    ("pdf_check_failed:printed", "informe PDF: la cifra impresa no se pudo leer como número"),
    ("pdf_check_failed:not_consolidated", "informe PDF: la cifra no es de las cuentas consolidadas"),
    ("pdf_check_failed:text_lookup", "informe PDF: la cifra no aparece en la capa de texto de la página"),
    ("pdf_check_failed:duplicate_disagrees",
     "informe PDF: la misma línea se lee dos veces con valores distintos"),
    ("pdf_check_failed:sign", "informe PDF: el signo de la cifra no es el que el plan guarda para la línea"),
    ("pdf_check_failed:identity", "informe PDF: la cifra rompe una identidad contable del informe"),
    ("pdf_check_failed:table_shape", "informe PDF: la tabla no tiene la forma que se esperaba"),
    ("pdf_check_failed:scale", "informe PDF: la escala de la tabla (miles, millones) no cuadra"),
    ("pdf_check_failed:currency", "informe PDF: la moneda de la cifra no cuadra con la del informe"),
    ("pdf_check_failed:comparative", "informe PDF: la cifra no coincide con el comparativo de otro informe"),
    ("pdf_check_failed:esef_overlap",
     "informe PDF: la cifra no coincide con el año que el primer informe ESEF etiqueta"),
    ("pdf_check_failed:no_check", "informe PDF: ninguna comprobación ata la cifra: el total de una nota que "
                                  "no se pudo cotejar con el estado ni con la cifra oficial"),
    ("pdf_check_failed:other", "informe PDF: una comprobación de la cifra falló y no se toma"),
    # derive.py and fx.py
    ("component_unusable:total_equity",
     "«Patrimonio neto total» está en el informe, pero sin un valor que se pueda usar"),
    ("missing_input:total_liabilities@2021(component_unusable:total_equity)",
     "falta «Total pasivo» de 2021: «Patrimonio neto total» está en el informe, pero sin un "
     "valor que se pueda usar"),
    ("contradiction:st_borrowings_total_below_commercial_paper",
     "los préstamos a corto plazo en total son menores que los pagarés que incluyen: "
     "el informe se contradice"),
    ("contradiction:negative_total_liabilities",
     "el pasivo total sale negativo al restar el patrimonio del total del pasivo y patrimonio: "
     "el informe se contradice"),
    ("contradiction:something_new", "las cifras del informe se contradicen"),
    ("fx_stale:USD@2024-06-30",
     "el último tipo de cambio guardado es anterior en más de una semana a la fecha de la cifra: "
     "no se convierte"),
    ("fx_coverage:USD@2024-01-01..2024-12-31",
     "los tipos de cambio guardados no cubren todo el periodo (faltan datos en los extremos o hay un "
     "hueco largo): no se calcula la media"),
    ("fx_unavailable:USD@2024-06-30", "sin tipo de cambio guardado para esa fecha"),
    ("component_unmapped",
     "en el informe PDF hay una fila sin línea del plan que podría ser uno de sus componentes: "
     "no se deriva la cifra"),
    ("ambiguous_concept:us-gaap:Foo",
     "el concepto del informe puede ser esta línea, otra línea parecida o un total que las suma"),
    ("conflict", "las fuentes dan valores distintos para esta línea"),
    ("impairments_mixed_signs",
     "en los deterioros etiquetados alguno es una reversión y falta la cifra amplia: "
     "no se pueden compensar"),
]


@pytest.mark.parametrize("code, sentence", REAL_CODES)
def test_a_real_code_of_the_engine_reads_as_this_exact_sentence(code, sentence):
    assert cell_sentence(code) == sentence
    assert not RAW_CODE.search(cell_sentence(code)), cell_sentence(code)


def test_every_component_derive_can_refuse_has_a_spanish_name():
    names = ("st_borrowings_total", "commercial_paper", "st_borrowings_other", "lt_debt_current",
             "total_liabilities_and_equity", "total_equity", "equity_attrib", "minorities_bs",
             "temporary_equity", "net_profit_attrib", "minorities_pl", "revenue", "cost_of_sales")
    for name in names:
        assert name_es(name) != name, name
        assert cell_sentence(f"component_unusable:{name}").startswith(f"«{name_es(name)}» está en el informe")


def test_the_unknowns_sentence_of_each_sub_family_says_what_the_code_means():
    assert explain("quote_disagree:sources_differ") == (
        "las fuentes de cotización no coinciden: no se toma ningún precio")
    assert explain("quote_something_new") == "la cotización guardada no sirve"
    assert explain("per_share_refused:share_count_check:jump") == (
        "por acción, rechazada: el recuento de acciones no casa con el informe")
    assert "no se pudo comprobar" in explain("per_share_refused:share_count_check:not_available")
    assert "no se pudo comprobar" in explain("per_share_refused:share_count_check:not_recorded")
    assert "no casa" not in explain("per_share_refused:share_count_check:not_available")
    assert explain("component_unusable:total_equity") == (
        "una de las cifras con las que se calcula está en el informe, pero sin un valor que se pueda usar")
    assert explain("fx_stale:USD@2024-06-30") == (
        "el último tipo de cambio guardado es anterior en más de una semana a la fecha de la cifra: "
        "no se convierte")


def test_gap_text_holds_no_note_and_judgement_text_only_the_shown_ones():
    notes = {f.prefix for f in FAMILIES if f.note}
    assert notes and not notes & {prefix for prefix, _ in GAP_TEXT}
    assert {prefix for prefix, _ in JUDGEMENT_TEXT} == {f.prefix for f in FAMILIES if f.note and f.shown}


def test_a_graham_reason_with_a_year_list_without_figure_is_read():
    assert explain_graham("no_figure_in:[2012, 2013, 2015]") == "sin cifra en 2012-2013, 2015"


def test_a_window_with_several_holes_names_every_year_it_lacks():
    assert cell_sentence("non_contiguous_years:fcf_last5(2019, 2021)") == (
        "faltan años en mitad de la ventana: 2019, 2021")


FAMILY_SENTENCES = {  # the sentence of the ``unknowns`` row of every family whose cell sentence differs
    'record_against_tag:': (
        'la cifra copiada del informe y la etiquetada en las cuentas electrónicas tienen signo contrario: '
        'no se usa ninguna'
    ),
    'gross_over_rents': (
        'la cifra de ventas son los ingresos por alquiler: un beneficio bruto o un margen bruto sobre ellos '
        'no dicen nada'
    ),
    'rents_beside_revenue': (
        'compararía los alquileres de un año con la cifra de ventas de otro: la empresa cambia de etiqueta'
    ),
    'insufficient_history': (
        'historia insuficiente: no hay años bastantes para calcularla'
    ),
    'missing_input:price': (
        'falta el precio: sin cotización guardada o sin tipo de cambio para convertirla'
    ),
    'denominator<=0': (
        'denominador nulo o negativo: no significativa'
    ),
    'not_tagged_but_ifrs16_lease_liabilities_reported': (
        'la empresa tiene arrendamientos NIIF 16 y no etiqueta el principal pagado'
    ),
    'not_tagged_ifrs_filer': (
        'la empresa presenta sus cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos'
    ),
    'not_tagged_but_interest_expense_reported': (
        'la empresa paga intereses de deuda y no etiqueta la deuda a largo plazo'
    ),
    'not_tagged': (
        'la empresa no da esta línea en su informe'
    ),
    'no_mapping': (
        'un concepto del informe sin mapear a la línea'
    ),
    'not_read_in_pdf': (
        'una línea que el informe PDF no dio, en un año cuyo estado imprime una fila que '
        'ninguna etiqueta leyó: no se toma como cero'
    ),
    'label_not_mapped': (
        'una etiqueta del informe PDF que ninguna línea del plan reconoce: no se lee'
    ),
    'pdf_check_failed:printed': (
        'informe PDF, comprobación fallida: la cifra impresa no se pudo leer como '
        'número'
    ),
    'pdf_check_failed:not_consolidated': (
        'informe PDF, comprobación fallida: la cifra no es de las cuentas '
        'consolidadas'
    ),
    'pdf_check_failed:text_lookup': (
        'informe PDF, comprobación fallida: la cifra no aparece en la capa de '
        'texto de la página'
    ),
    'pdf_check_failed:duplicate_disagrees': (
        'informe PDF, comprobación fallida: la misma línea se lee dos '
        'veces con valores distintos'
    ),
    'pdf_check_failed:sign': (
        'informe PDF, comprobación fallida: el signo de la cifra no es el que el plan '
        'guarda para la línea'
    ),
    'pdf_check_failed:identity': (
        'informe PDF, comprobación fallida: la cifra rompe una identidad contable '
        'del informe'
    ),
    'pdf_check_failed:table_shape': (
        'informe PDF, comprobación fallida: la tabla no tiene la forma que se '
        'esperaba'
    ),
    'pdf_check_failed:scale': (
        'informe PDF, comprobación fallida: la escala de la tabla (miles, millones) no '
        'cuadra'
    ),
    'pdf_check_failed:currency': (
        'informe PDF, comprobación fallida: la moneda de la cifra no cuadra con la '
        'del informe'
    ),
    'pdf_check_failed:comparative': (
        'informe PDF, comprobación fallida: la cifra no coincide con el '
        'comparativo de otro informe'
    ),
    'pdf_check_failed:esef_overlap': (
        'informe PDF, comprobación fallida: la cifra no coincide con el año que '
        'el primer informe ESEF etiqueta'
    ),
    'pdf_check_failed:no_check': (
        'informe PDF, comprobación fallida: ninguna comprobación ata la cifra: el '
        'total de una nota que no se pudo cotejar con el estado ni con la cifra oficial'
    ),
    'ambiguous_concept:': (
        'concepto ambiguo: puede ser la línea, otra línea parecida o un total que las suma'
    ),
    'note_only': (
        'solo en las notas del informe ESEF: texto sin cifra etiquetada'
    ),
    'cagr_start_not_positive': (
        'un extremo del crecimiento compuesto no es positivo: no significativo'
    ),
    'cagr_end_not_positive': (
        'un extremo del crecimiento compuesto no es positivo: no significativo'
    ),
    'own_cash_not_recorded': (
        'no se ha registrado la caja propia de ese año'
    ),
    'part_debt_not_tagged': (
        'falta una parte de la deuda financiera sin etiquetar: con la deuda total '
        'anotada de su página se calcula'
    ),
    'part_leases_not_tagged': (
        'faltan los pasivos por arrendamiento sin etiquetar: con su importe '
        'anotado de su página se calculan'
    ),
    'part_of_financial': (
        'una filial es un banco o una aseguradora y sus cuentas no dan ninguna cifra '
        'a su matriz: esa parte se anota a mano, por su valor de mercado, su tasación o sus libros'
    ),
    'parts_of_financial_company': (
        'la sociedad es un banco o una aseguradora: no se calcula la suma de sus partes'
    ),
    'part_goodwill_not_known': (
        'no se sabe cuánto fondo de comercio de la filial lleva el grupo'
    ),
    'part_equity_not_tagged': (
        'el patrimonio de los propietarios no está etiquetado y el total puede llevar dentro minoritarios'
    ),
    'part_minorities_unknown': (
        'no se sabe qué parte del patrimonio es de los minoritarios'
    ),
    'rest_minorities_too_large': (
        'los minoritarios que quedan en el resto pasan del 5 % del patrimonio'
    ),
    'part_own_value_missing': (
        'falta la capitalización de la sociedad al cierre, leída en su informe'
    ),
    'part_rest_profit_not_positive': (
        'no aplicable: el resto del grupo no tiene resultado de '
        'explotación positivo'
    ),
    'part_rest_price_negative': (
        'no aplicable: el precio paga menos que nada por el resto del grupo'
    ),
    'part_sum_not_positive': (
        'no aplicable: la suma de las partes es cero o negativa'
    ),
    'part_leases_below_subsidiaries': (
        'la línea que contiene los arrendamientos del grupo es menor que los arrendamientos de sus '
        'filiales: los dos datos no encajan'
    ),
    'part_of_subsidiary:': (
        'falta una cifra de la deuda neta de una filial'
    ),
    'part_rest_not_small': (
        'el resto del grupo pesa demasiado para dar un descuento'
    ),
    'hybrid_capital_not_answered': (
        'falta anotar el capital híbrido (deuda perpetua que las cuentas tratan como patrimonio) '
        'que hay dentro del patrimonio, o que no lo hay'
    ),
    'hybrid_coupon_not_answered': (
        'falta anotar el cupón de los híbridos (deuda perpetua) cargado al patrimonio, o que no lo hay'
    ),
    'shares_outstanding_not_answered': (
        'faltan las acciones en circulación al cierre (emitidas menos autocartera)'
    ),
    'dividends_paid_not_answered': (
        'faltan los dividendos pagados a los accionistas en el año'
    ),
    'minorities_not_tagged': (
        'el patrimonio total y el de los accionistas no coinciden y los socios minoritarios no están '
        'etiquetados: no se toman como cero. Si otra partida del informe recoge la diferencia, se puede '
        'clasificar a mano como minoritarios'
    ),
    'intangibles_not_read': (
        'no se ha leído ni el fondo de comercio ni el resto del intangible: '
        'no se toman como cero'
    ),
    'intangibles_conflict': (
        'el fondo de comercio y el resto del intangible etiquetados suman más que el total del intangible: '
        'no se resta ninguno'
    ),
    'intangibles_total_disputed': (
        'dos versiones del mismo informe dan un total del intangible distinto: no se toma ninguno'
    ),
    'hybrid_coupon_negative': (
        'el cupón de los híbridos está anotado con signo contrario: no se suma al beneficio'
    ),
    'accounting_break_': (
        'a caballo de un cambio de norma contable o de perímetro: no se compara'
    ),
    'first_year_of_standard': (
        'primer año de una norma contable nueva: no hay saldo de apertura comparable'
    ),
    'ltm_coupon_unknown': 'no se conoce el cupón de los AT1 de los últimos doce meses',
    'customer_loans_not_answered': (
        'falta anotar los préstamos a clientes de ese cierre, netos y sin bonos'
    ),
    'bank_tag_missing:deposits': (
        'el informe no etiqueta los depósitos de clientes y no hay forma de copiarlos a mano'
    ),
    'bad_loan_bases_differ': (
        'los dudosos, su base y la morosidad no están anotados sobre la misma exposición'
    ),
    'bad_loans_disagree': 'la morosidad que publica el banco no sale de dividir sus dos importes',
    'coverage_disagrees': 'la cobertura que publica el banco no sale de sus provisiones y sus dudosos',
    'cet1_bases_differ': 'el capital, los activos ponderados y la ratio no son de las mismas reglas y fecha',
    'cet1_disagrees': 'la ratio CET1 que publica el banco no sale de dividir sus dos importes',
    'bank_tag_conflict:held_for_sale': (
        'el informe etiqueta dos cifras distintas de los activos en venta: no se sabe lo que pesan'
    ),
    'bank_tag_conflict:discontinued': (
        'el informe etiqueta dos cifras distintas del resultado de las actividades interrumpidas'
    ),
    'minorities_profit_not_tagged': (
        'el balance muestra socios minoritarios y el informe no etiqueta su parte del resultado: no se '
        'toma como cero'
    ),
    'bank_tag_missing:': 'el informe no etiqueta esta cifra y no está anotada',
    'bank_tag_conflict:': 'el informe etiqueta dos cifras distintas y no se usa ninguna',
    'bank_tag_sign:': 'el informe etiqueta esta cifra con el signo contrario al esperado y no se usa',
    'coverage_base_missing': (
        'las provisiones o la cobertura publicada no dicen sobre qué base de dudosos están: no se sabe qué '
        'se divide'
    ),
    'coverage_bases_differ': 'las provisiones, la cobertura publicada y los dudosos no son de la misma base',
    'refund_place_unknown': (
        'hay una devolución de un cargo que no se sabe en qué línea está: no se sabe si la ratio sería '
        'mayor o menor'
    ),
    'charge_bound_unknown': (
        'los gastos superan al margen bruto y falta un cargo que puede estar restado de los ingresos: no se '
        'sabe si la ratio sería mayor o menor'
    ),
    'charges_over_costs': (
        'los cargos anotados como incluidos en los gastos no son menores que los gastos: hay un error en lo '
        'anotado'
    ),
    'bank_business_for_sale': (
        'hay un negocio en venta o interrumpido: la renta del que sigue no se pone sobre saldos que lo '
        'incluyen'
    ),
    'underwriting_result_unproved': (
        'no se puede probar el resultado técnico con las cuatro cifras de la cuenta de seguros'
    ),
    'reinsurance_sign_unproved': (
        'el resultado del servicio viene antes de reaseguro y nada prueba el signo del reaseguro: falta el '
        'resultado del reaseguro copiado de la página, con su signo'
    ),
    'non_attributable_absent': (
        'la cuenta no tiene gastos de asegurar fuera del resultado del servicio'
    ),
    'finance_result_not_split_and_portfolio_moved': (
        'la cuenta junta los intereses con los cambios de tipos, y además en el año entró o salió una cartera'
    ),
    'finance_result_not_split': (
        'la cuenta junta los intereses de los pasivos con el efecto de los cambios de tipos'
    ),
    'portfolio_moved': (
        'en el año entró o salió una cartera: el saldo medio no corresponde al resultado'
    ),
    'span_year_missing:': (
        'falta el margen de alguno de los años: no se hace la media con los demás'
    ),
    'fewer_than_three_ifrs17_years': (
        'hay menos de tres años con la norma nueva de seguros'
    ),
    'insurance_record_against_tag:': (
        'la cifra copiada del informe y la de las cuentas electrónicas se contradicen: no se toma ninguna'
    ),
    'combined_denominator_unknown': (
        'no se sabe sobre qué ingresos se calcula el ratio combinado: con otra base podría cumplirse otra '
        'definición'
    ),
    'combined_untried': (
        'alguna de las definiciones del ratio combinado no se ha podido probar: falta una de sus cifras'
    ),
    'portfolio_unknown': (
        'no se puede saber si en el año entró o salió una cartera: lo que lo diría no se puede leer'
    ),
    'record_off_scale:': (
        'la cifra copiada del informe y la etiquetada en las cuentas electrónicas difieren en un factor de '
        'escala (unas mil o un millón de veces): no se usa'
    ),
    'solvency_measures_not_used': (
        'la empresa no usa medidas transitorias ni de ajuste: no hay un segundo ratio'
    ),
    'solvency_qualifiers_differ': (
        'los fondos propios y el capital obligatorio no son del mismo perímetro, modelo o fecha'
    ),
    'combined_ratio_of_the_new_standard': (
        'el ratio combinado anotado de ese año sale de las cuentas NIIF 17: no es de la norma antigua'
    ),
}

def test_the_family_sentence_of_every_family_with_a_cell_of_its_own_is_pinned():
    differing = {f.prefix for f in FAMILIES if f.family != f.cell}
    assert differing == set(FAMILY_SENTENCES), differing ^ set(FAMILY_SENTENCES)
    for prefix, sentence in FAMILY_SENTENCES.items():
        assert explain(prefix) == sentence, prefix


# ---- the closure: every head the engine can write has a family ---------------------------------

def _constants(root: Path = SRC) -> dict[str, str]:
    """The module-level string constants of the engine (``NOT_TAGGED = "not_tagged"``)."""
    found: dict[str, str] = {}
    for path in root.rglob("*.py"):
        for node in ast.parse(path.read_text(encoding="utf-8")).body:
            if (isinstance(node, ast.Assign) and len(node.targets) == 1
                    and isinstance(node.targets[0], ast.Name) and node.targets[0].id.isupper()
                    and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)):
                found[node.targets[0].id] = node.value.value
    return found


# What a variable holds when the head is not a literal: the values the engine can give it at run time.
RUNTIME_HEADS = {
    "follows": ["interim_does_not_follow_the_last_annual"],
    "rate": ["no_balance_sheet_date", "no_price_date", "fiscal_start_unknown:2020",
             "fx_unavailable:USD@2020-12-31"],
    "why": ["derived_needs:cfo", "derived_basis_differs:cfo"],
    "reason": [], "culprit": [],
}
DYNAMIC = ("<expr>",)  # a head built from a variable: its pieces are heads of their own


def _head(node: ast.AST, constants: dict[str, str]) -> list[str]:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return [node.value]
    if isinstance(node, ast.JoinedStr):
        head = ""
        for part in node.values:  # the leading text, and a constant of the engine named by a variable
            if isinstance(part, ast.Constant) and isinstance(part.value, str):
                head += part.value
            elif (isinstance(part, ast.FormattedValue) and isinstance(part.value, ast.Name)
                  and part.value.id in constants):
                head += constants[part.value.id]
            else:
                break
        return [head] if head else []
    if isinstance(node, ast.Name):
        return [constants[node.id]] if node.id in constants else RUNTIME_HEADS.get(node.id, [])
    if isinstance(node, ast.BinOp):
        return _head(node.left, constants)
    return []


def _is_notes(node: ast.AST) -> bool:
    return (isinstance(node, ast.Name) and node.id == "notes") or (
        isinstance(node, ast.Attribute) and node.attr == "notes")


def _code_like(head: str) -> bool:
    """A note of the engine is a code (``price_checked``, ``fx:``), not a free sentence of a report."""
    return re.match(r"^[a-z][a-z0-9]*(?:[_:+=][\w:.+=<>@|-]*)?$", head) is not None


def _note_elements(node: ast.AST) -> list[ast.AST]:
    """The elements of a notes argument: a tuple or list, a comprehension, the branches of a
    conditional and what a ``*`` spreads."""
    if isinstance(node, (ast.Tuple, ast.List)):
        return [e for element in node.elts for e in _note_elements(element)]
    if isinstance(node, ast.Starred):
        return _note_elements(node.value)
    if isinstance(node, (ast.ListComp, ast.GeneratorExp)):
        return _note_elements(node.elt)
    if isinstance(node, ast.IfExp):
        return [*_note_elements(node.body), *_note_elements(node.orelse)]
    return [node]


def engine_heads(root: Path = SRC) -> set[str]:
    constants, heads = _constants(root), set()
    for path in sorted(root.rglob("*.py")):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, (ast.Tuple, ast.List)) and any(
                    isinstance(e, ast.Starred) and _is_notes(e.value) for e in node.elts):
                for element in node.elts:  # ``(*notes, "price_before_balance")``
                    heads.update(h for h in _head(element, constants) if _code_like(h))
            if ((isinstance(node, ast.Assign) and any(_is_notes(t) for t in node.targets))
                    or (isinstance(node, ast.AnnAssign) and _is_notes(node.target) and node.value)):
                for element in _note_elements(node.value):  # ``notes = ["ltm:fy+ytd-prior_ytd"]``
                    heads.update(h for h in _head(element, constants) if _code_like(h))
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            name = fn.id if isinstance(fn, ast.Name) else fn.attr if isinstance(fn, ast.Attribute) else None
            if name == "missing" and len(node.args) >= 2:
                heads.update(_head(node.args[1], constants))
            if name == "_refused" and len(node.args) >= 3:  # derive.py: the reason is the third argument
                heads.update(_head(node.args[2], constants))
            if name == "Rate" and len(node.args) >= 2:  # fx.py: ``Rate(None, "fx_stale:…")``
                heads.update(_head(node.args[1], constants))
            if name == "append" and isinstance(fn, ast.Attribute) and _is_notes(fn.value) and node.args:
                heads.update(h for h in _head(node.args[0], constants) if _code_like(h))
            if name == "_margin" and node.args and isinstance(node.args[-1], (ast.Tuple, ast.List)):
                for element in node.args[-1].elts:  # the notes of a margin (metrics/returns.py)
                    heads.update(_head(element, constants))
            if name == "NotMeaningful" and node.args:
                heads.update(_head(node.args[0], constants))
            for kw in node.keywords:  # ``Val(notes=(…))``, ``replace(v, notes=(…))``, ``calc(notes=[…])``
                if kw.arg == "notes":
                    for element in _note_elements(kw.value):
                        heads.update(h for h in _head(element, constants) if _code_like(h))
                if kw.arg == "reason":
                    heads.update(_head(kw.value, constants))
    return {h for h in heads if h and h not in DYNAMIC}


def test_the_scan_finds_the_heads_of_the_engine():
    heads = engine_heads()
    assert {"capex_ppe_includes_intangibles", "not_tagged", "cagr_end_not_positive",
            "insufficient_history:", "denominator<=0:", "missing_input:st_debt+lt_debt@"} <= heads
    assert len(heads) > 40


def test_the_scan_reads_an_fstring_that_starts_with_a_constant_of_the_engine():
    """``missing(label, f"{INSUFFICIENT_HISTORY}:{label}")`` (metrics/windows.py) was invisible to it."""
    node = ast.parse('f"{INSUFFICIENT_HISTORY}:{label}"', mode="eval").body
    assert _head(node, {"INSUFFICIENT_HISTORY": "insufficient_history"}) == ["insufficient_history:"]
    assert _head(ast.parse('f"missing_input:{name}@{year}"', mode="eval").body, {}) == ["missing_input:"]
    assert _head(ast.parse('f"{name}_prior"', mode="eval").body, {}) == []


def test_every_head_the_engine_can_write_has_a_family():
    missing = sorted(h for h in engine_heads() if explain(h) is None)
    assert not missing, f"codes without a family in valor.reasons.FAMILIES: {missing}"


def test_a_head_nobody_registered_would_fail_the_closure(monkeypatch):
    monkeypatch.setattr(reasons, "FAMILIES", tuple(f for f in FAMILIES if f.prefix != "not_tagged"))
    assert explain("not_tagged") is None


@pytest.mark.parametrize("source, old, how", [
    ("derive.py", '"contradiction:negative_total_liabilities"', "_refused"),
    ("fx.py", 'f"fx_stale:{currency}@{on.isoformat()}"', "Rate"),
    ("metrics/market.py", '"quote_currency_missing"', "missing"),
    ("metrics/market.py", '"price_given_by_hand"', "notes.append"),
    ("latest.py", '"ltm:fy+ytd-prior_ytd"', "notes ="),
    ("metrics/returns.py", '"numerator_attributable_profit_over_consolidated_revenue"', "_margin"),
    ("metrics/market.py", '"official_share_count"', "Val(notes=(…))"),
    ("calc.py", 'f"basis_break:{e[\'id\']}@{year}"', "calc(notes=[… for …])"),
])
def test_the_scanner_finds_a_made_up_head_injected_into_a_copy_of_the_engine(tmp_path, source, old, how):
    """The closure is only as good as its scanner: a head written through any of these calls of a real
    source of the engine must show up in ``engine_heads`` and have no family."""
    text = (SRC / source).read_text(encoding="utf-8")
    assert text.count(old) == 1, (source, old)
    copy = tmp_path / "valor"
    copy.mkdir()
    (copy / "engine.py").write_text(text.replace(old, '"zzz_made_up:x"'), encoding="utf-8")
    heads = engine_heads(copy)
    assert "zzz_made_up:x" in heads, how
    assert explain("zzz_made_up:x") is None


# Where the engine names a figure, and the positions of the arguments that are the name
NAMING_CALLS = {"div": (2,), "calc": (0,), "missing": (0,), "Val": (0,), "assumed_zero": (0,),
                "_ratio": (0, 4), "_margin": (0,), "average": (0,)}


def engine_names() -> set[str]:
    """The name of every figure the engine writes in a code or in a ``Val`` (``div(a, b, "ebit")``,
    ``calc("net_debt@2023", …)``), without the year. A name built from a variable (``f"{name}_prior"``)
    has no head here: ``name_es`` reads its suffix."""
    names: set[str] = set()
    for path in sorted(SRC.rglob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for scope in [tree, *(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef))]:
            held = _held_names(scope)  # ``name = f"financial_debt@{y}"`` … ``missing(name, …)``
            for node in ast.walk(scope):
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func
                called = getattr(fn, "id", None) or getattr(fn, "attr", None)
                for position in NAMING_CALLS.get(called, ()):
                    if position < len(node.args):
                        arg = node.args[position]
                        found = held.get(arg.id) if isinstance(arg, ast.Name) else None
                        names.update(found if found else _head(arg, {}))
    return {name for name in names if name and name[0].isalpha()}


def _held_names(scope: ast.AST) -> dict[str, list[str]]:
    """variable -> the figure names it is given in ``scope``, through either branch of a conditional."""
    held: dict[str, list[str]] = {}
    for node in ast.walk(scope):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            value = node.value
            for branch in (value.body, value.orelse) if isinstance(value, ast.IfExp) else (value,):
                held.setdefault(node.targets[0].id, []).extend(_head(branch, {}))
    return held


def test_every_figure_name_the_engine_writes_has_a_spanish_name():
    untranslated = sorted(n for n in engine_names() if name_es(n) == re.split(r"[@\[]", n)[0])
    assert not untranslated, f"names without a Spanish name in valor.reasons.DERIVED_NAMES_ES: {untranslated}"
    assert len(engine_names()) > 30
    assert {"ebit_ltm", "pretax_profit", "interest_paid"} <= engine_names()  # only ``div(...)`` writes them
    assert {"financial_debt@", "roic_with_leases@"} <= engine_names()  # only a variable holds them


def test_the_runtime_heads_have_a_family_too():
    for codes in RUNTIME_HEADS.values():
        for code in codes:
            assert explain(code) is not None, code


def test_the_raw_code_pattern_catches_engine_codes_and_not_spanish():
    for text in ("missing_input:dep_ppe@2024(note_only)", "not_tagged", "price_given_by_hand",
                 "fails:current_ratio>=2", "ver insufficient_history aquí",
                 "fails:growth"):  # a check with no underscore: only the ``fails:`` head matches it
        assert RAW_CODE.search(text), text
    for text in ("falta «Depreciación» de 2024: el informe solo la da en las notas",
                 "cifras: 1,3x ✓", "valor share-count", "Deuda financiera neta / EBIT",
                 "sources/share-count-2.txt", "NL0015001W49", "plx:CurrentBorrowings"):
        assert not RAW_CODE.search(text), text


GRAHAM_HEADS = ("fails:", "cannot_check:", "fails_in:", "no_figure_in:", "no_figure:",
                "start_eps_not_positive", "per_x_pb=", "dividends_not_tagged:")
GRAHAM_FAMILY_SENTENCES = {
    "fails:": "el criterio no se cumple",
    "cannot_check:": "no se puede comprobar una parte del criterio",
    "fails_in:": "el criterio falla en algún año",
    "no_figure_in:": "falta la cifra en algún año del criterio",
    "dividends_not_tagged:": "la empresa no etiqueta los dividendos",
    "no_figure:": "falta una cifra del criterio",
    "start_eps_not_positive": "el BPA medio inicial no es positivo",
    "per_x_pb=": "el producto del PER por el precio / valor contable",
}


def graham_heads_in_source() -> set[str]:
    """The heads graham.py writes in the ``why`` of a criterion: a string that opens with ``word:`` or
    ``word=``, the value of ``untagged=``, and the ``why`` (4th argument) of ``_criterion``."""
    tree = ast.parse((SRC / "metrics" / "graham.py").read_text(encoding="utf-8"))
    found: set[str] = set()

    def head(node: ast.AST) -> str | None:
        if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
            return str(node.values[0].value)
        return str(node.value) if isinstance(node, ast.Constant) and isinstance(node.value, str) else None

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            for keyword in node.keywords:
                if keyword.arg == "untagged" and isinstance(keyword.value, ast.Constant):
                    found.add(f"{keyword.value.value}:")
            if getattr(node.func, "id", "") == "_criterion" and len(node.args) > 3:
                if (text := head(node.args[3])) and re.fullmatch(r"[a-z_]+", text):
                    found.add(text)  # a whole reason with no colon: ``start_eps_not_positive``
        if (text := head(node)) and (found_head := re.match(r"^[a-z_]+[:=]", text)):
            found.add(found_head[0])
    return found


def test_every_head_of_graham_has_a_family_and_is_in_the_source():
    source = (SRC / "metrics" / "graham.py").read_text(encoding="utf-8")
    for head in GRAHAM_HEADS:
        assert explain(head) is not None, head
        assert head.rstrip(":=") in source, head  # the list is honest: graham.py still writes it
    # and the other way: a head graham.py writes that the list does not know is a failure
    assert graham_heads_in_source() >= set(GRAHAM_HEADS)
    unknown = sorted(h for h in graham_heads_in_source() if explain(h) is None)
    assert not unknown, f"heads graham.py writes with no family: {unknown}"


def test_the_eight_family_sentences_of_graham_are_these_exactly():
    assert set(GRAHAM_FAMILY_SENTENCES) == set(GRAHAM_HEADS)
    for head, sentence in GRAHAM_FAMILY_SENTENCES.items():
        assert explain(head) == sentence, head


def test_a_short_history_year_says_cuentas_before_the_first_stored_year_and_names_the_line_from_it():
    code = "insufficient_history:revenue@2019"
    assert cell_text(code, first_year=2020) == (
        "no hay cuentas de {years}: la historia guardada es más corta", (2019,))
    assert cell_text(code, first_year=2019) == (
        "no están guardadas todas las líneas de {years}: la historia guardada es más corta", (2019,))
    assert cell_text("insufficient_history:ebit@2019", first_year=2019) == cell_text(code, first_year=2019)
    assert cell_text(code) == ("no hay «Ingresos» de {years}: la historia guardada es más corta", (2019,))


def test_no_filing_for_year_does_not_say_there_are_no_accounts_of_a_year_that_has_figures():
    text = "los informes guardados no traen esta cifra de ese año: la historia guardada es más corta"
    assert explain("no_filing_for_year") == text
    assert cell_text("no_filing_for_year") == (text, ())
    assert cell_text("no_filing_for_year", nested=True) == ("la historia guardada es más corta", ())


def test_the_impairments_sentences_are_these_exactly():
    notes = dict(JUDGEMENT_TEXT)
    assert notes["impairments_inside_da"] == (
        "la amortización que se suma ya incluye los deterioros: no se suman otra vez")
    assert notes["impairments_largest_of_several"] == (
        "la empresa etiqueta varios deterioros y no se sabe si uno contiene a otro: se suma el mayor")
    assert notes["impairments_wide_line_only"] == (
        "en los deterioros etiquetados alguno es una reversión: se suma solo la cifra amplia")
    assert notes["impairments_recur"] == (
        "hay deterioros en tres o más de los últimos 5 ejercicios: sumarlos de vuelta, como hace el "
        "FCF normalizado, favorece a una empresa que compra caro de forma habitual")


def test_impairments_mixed_signs_is_a_gap_family_and_not_a_note():
    gaps = {f.prefix for f in FAMILIES if not f.note}
    assert "impairments_mixed_signs" in gaps
    assert "impairments_mixed_signs" not in dict(JUDGEMENT_TEXT)


def test_the_impairments_figure_has_its_spanish_name():
    assert name_es("impairments_added_back") == "Deterioros sumados de vuelta"


@pytest.mark.parametrize("code", ["associates_dividends_not_tagged", "associates_share_not_tagged"])
def test_the_associates_notes_are_judgement_notes_and_not_gaps(code):
    assert code in dict(JUDGEMENT_TEXT) and code not in dict(GAP_TEXT)


def test_the_three_cash_figures_are_named_as_cash_and_the_simple_ones_keep_their_name():
    names = reasons.DERIVED_NAMES_ES
    assert names["fcf"] == "FCF de caja"
    assert names["fcf_before_leases"] == "FCF de caja antes de arrendamientos"
    assert names["fcf_minus_sbc"] == "FCF de caja menos SBC"
    assert names["fcf_simple"] == "FCF simple"
    assert names["fcf_simple_before_leases"] == "FCF simple antes de arrendamientos"
    assert names["fcf_simple_flow"] == "FCF simple"
    assert reasons.name_es("fcf") == "FCF de caja"


def test_the_sentence_of_a_possible_adjustment_is_the_registry_text_with_the_concept_and_the_year_put_in():
    assert reasons.POSSIBLE_SENTENCE == (
        "La empresa etiqueta {concept} con un concepto que el motor no lee: el FCF normalizado de {year} "
        "puede incluir una plusvalía o un deterioro sin corregir.")
    assert reasons.judgement_sentence("possible_untagged_adjustment:Gain", 2021) == (
        "La empresa etiqueta Gain con un concepto que el motor no lee: el FCF normalizado de 2021 puede "
        "incluir una plusvalía o un deterioro sin corregir.")
    assert reasons.judgement_sentence("possible_untagged_adjustment:Gain") == (
        "La empresa etiqueta Gain con un concepto que el motor no lee: el FCF normalizado de ese año puede "
        "incluir una plusvalía o un deterioro sin corregir.")
    assert reasons.judgement_sentence("impairments_recur") is None


@pytest.mark.parametrize("code", ["official_share_count", "official_count_older_than_annual"])
def test_a_recorded_share_count_is_not_said_to_be_of_an_annual_report(code):
    """It may have been read in an interim report: the engine says only that the company published it."""
    said = reasons.judgement_sentence(code) or reasons.cell_sentence(code)
    assert "recuento" in said and "anual" not in said, said
