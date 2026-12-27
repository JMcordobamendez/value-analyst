"""One registry of why the engine has no figure for a year, or has one by a rule, in plain Spanish.

Every code the engine can write (``Val.reason`` and the notes of judgement) belongs to a *family*
here, with two sentences: the family sentence, which groups the rows of the ``unknowns`` table, and
the cell sentence, which a footnote prints beside a figure (with the line and the year when the code
says them). A code with no family prints «motivo del motor: `code`» and a test fails: the closure of
``tests/test_reasons.py`` scans the engine for every head it writes. A leaf module: it imports the
Spanish labels and nothing of the report."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_DOWN, Decimal
from typing import Any

from valor import docmarks
from valor.breaks import BREAKS
from valor.kinds import BANK, INSURER, KIND_CHECKS, SPECS, pending
from valor.labels import labels_es, measure_labels_es
from valor.marks import NO_VALUE

UNTRANSLATED = "motivo del motor: `{code}`"
# An identifier of the engine in the text a reader sees: lowercase, with an underscore (the engine
# writes ``not_tagged``, ``dep_ppe``, ``missing_input:…``); a Spanish word has none. ``fails:`` is the
# one head of Graham without it.
RAW_CODE = re.compile(r"(?<![\w.-])(?:[a-z][a-z0-9]*(?:_[a-z0-9]+)+\b|fails:)")


def year_ranges(years: Sequence[int]) -> str:
    """``2014-2016, 2019``: the years as runs, so a gap between them is never hidden."""
    runs: list[list[int]] = []
    for year in sorted(set(years)):
        if runs and year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs) or NO_VALUE


# What each check of a PDF figure refuses (``pdf.assemble.PRECEDENCE``), in the order of that tuple
PDF_CHECK_TEXT = (
    ("printed", "la cifra impresa no se pudo leer como número"),
    ("not_consolidated", "la cifra no es de las cuentas consolidadas"),
    ("text_lookup", "la cifra no aparece en la capa de texto de la página"),
    ("duplicate_disagrees", "la misma línea se lee dos veces con valores distintos"),
    ("sign", "el signo de la cifra no es el que el plan guarda para la línea"),
    ("identity", "la cifra rompe una identidad contable del informe"),
    ("table_shape", "la tabla no tiene la forma que se esperaba"),
    ("scale", "la escala de la tabla (miles, millones) no cuadra"),
    ("currency", "la moneda de la cifra no cuadra con la del informe"),
    ("comparative", "la cifra no coincide con el comparativo de otro informe"),
    ("esef_overlap", "la cifra no coincide con el año que el primer informe ESEF etiqueta"),
    ("no_check", "ninguna comprobación ata la cifra: el total de una nota que no se pudo cotejar con el "
                "estado ni con la cifra oficial"),
)


@dataclass(frozen=True)
class Family:
    prefix: str        # a code belongs to the first family whose prefix it starts with
    family: str        # the sentence of the ``unknowns`` row: no year, no line
    cell: str          # the footnote beside a figure; ``{years}`` stands for the years of the code
    note: bool = False  # a note of judgement on a figure that has a value, not a gap
    shown: bool = True  # ``unknowns`` explains it (the notes it does not explain today are False)
    nested: str | None = None  # the cell sentence when it comes after «falta «línea» de 2024: »


NO_FILING_TEXT = "los informes guardados no traen esta cifra de ese año: la historia guardada es más corta"


def _gap(prefix: str, family: str, cell: str | None = None, nested: str | None = None) -> Family:
    return Family(prefix, family, cell or family, nested=nested)


# The gaps of the debt (debtsigns.py, blocks.unread_debt): printed under a figure, so short and with no name
# of XBRL (`valor gaps` lists the concepts). Each says what can be done.
_DEBT_WAY_OUT = ("solo se corrige clasificando a mano como deuda un dato del informe que contenga toda "
                 "la deuda a largo plazo")
DEBT_GAPS = (
    ("not_tagged_but_debt_concept_unread:",
     f"hay deuda que el motor no lee y no se toma como cero; {_DEBT_WAY_OUT}"),
    ("not_tagged_but_debt_interest_unread:",
     "la empresa paga o capitaliza intereses y no etiqueta ninguna deuda que el motor lea; si ningún "
     "concepto del informe la recoge, no se puede corregir"),
    ("debt_total_above_debt_read:", f"el total de deuda etiquetado supera la deuda leída; {_DEBT_WAY_OUT}"),
    ("debt_borrowings_unread:",
     "el informe da préstamos u otras deudas en partidas que el motor no lee, así que la deuda no se toma "
     "como cero ni se da a medias; se arregla anotando a mano la deuda total que imprime el informe anual, "
     "con su página"),
    ("override_total_below_current_debt",
     "la partida clasificada a mano como deuda total es menor que la deuda a corto plazo: no vale como "
     "total"),
    ("debt_override_not_covering_date",
     "la clasificación a mano de una partida que completa la deuda no llega a la fecha del balance "
     "intermedio"),
    ("no_balance_sheet_figures", "el informe de ese año no trae ninguna cifra de balance"),
)


def _note(prefix: str, text: str, *, shown: bool = True, cell: str | None = None) -> Family:
    return Family(prefix, text, cell or text, note=True, shown=shown)


FAMILIES: tuple[Family, ...] = (
    # ---- no figure: the history and the inputs
    _gap("insufficient_history", "historia insuficiente: no hay años bastantes para calcularla",
         "la historia guardada es más corta de lo que hace falta"),
    _gap("missing_input:price",
         "falta el precio: sin cotización guardada o sin tipo de cambio para convertirla",
         "falta el precio"),
    _gap("missing_input:", "falta una cifra de la que se calcula", "falta una cifra de la que se calcula"),
    _gap("input_not_meaningful:", "una cifra de la que se calcula no es significativa",
         "una cifra de la que se calcula no es significativa"),
    _gap("denominator<=0", "denominador nulo o negativo: no significativa",
         "no significativa: el denominador es cero o negativo"),
    _gap("filing_missing", "falta el informe de ese año en mitad de la serie",
         "falta el informe de ese año en mitad de la serie"),
    _gap("label_collision", "dos etiquetas del informe PDF caen en la misma línea: no se toma ninguna",
         "dos etiquetas del informe PDF caen en la misma línea: no se toma ninguna"),
    _gap("not_tagged_but_ifrs16_lease_liabilities_reported",
         "la empresa tiene arrendamientos NIIF 16 y no etiqueta el principal pagado",
         "la empresa tiene arrendamientos NIIF 16 y no etiqueta el principal pagado: no se toma como cero"),
    _gap("not_tagged_ifrs_filer",
         "la empresa presenta sus cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos",
         "la empresa presenta sus cuentas con NIIF y no etiqueta el principal pagado de sus arrendamientos: "
         "no se supone cero. Si lo etiqueta con un concepto propio, se puede clasificar a mano como "
         "partida de las cuentas; si no lo etiqueta de ninguna forma, el hueco se queda"),
    *(_gap(why, text, text) for why, text in DEBT_GAPS),
    _gap("lease_liabilities_not_tagged",
         "las cuentas muestran que la empresa tiene arrendamientos y no etiquetan lo que debe por ellos: no "
         "se toma como cero y las cifras que los cuentan como deuda quedan sin calcular"),
    _gap("lease_total_not_split",
         "las cuentas etiquetan solo el total de lo que se debe por arrendamientos, sin separar la parte a "
         "corto plazo, y el motor no lo lee como total: se arregla clasificando a mano ese total como deuda "
         "por arrendamientos a largo plazo"),
    _gap("not_tagged_but_interest_expense_reported",
         "la empresa paga intereses de deuda y no etiqueta la deuda a largo plazo",
         "la empresa paga intereses de deuda y no etiqueta la deuda a largo plazo: no se toma como cero"),
    _gap("wc_change_does_not_reconcile",
         "el flujo de explotación antes del circulante y su variación no cuadran con el flujo de "
         "explotación"),
    _gap("not_tagged", "la empresa no da esta línea en su informe", "el informe no trae esta línea"),
    _gap("no_filing_for_year", NO_FILING_TEXT, NO_FILING_TEXT,
         nested="la historia guardada es más corta"),
    _gap("not_computed", "la cifra no se calculó", "la cifra no se calculó"),
    _gap("no_reason", "la cifra no se calculó", "la cifra no se calculó"),
    # ---- no figure: the reading of the report
    _gap("no_mapping", "un concepto del informe sin mapear a la línea",
         "el informe trae un concepto que el motor no sabe a qué línea llevar"),
    _gap("not_read_in_pdf", "una línea que el informe PDF no dio, en un año cuyo estado imprime una fila "
                            "que ninguna etiqueta leyó: no se toma como cero",
         "el informe PDF no la da y no se toma como cero"),
    _gap("label_not_mapped", "una etiqueta del informe PDF que ninguna línea del plan reconoce: no se lee",
         "una etiqueta del informe PDF que el motor no reconoce: no se lee"),
    *(_gap(f"pdf_check_failed:{check}", f"informe PDF, comprobación fallida: {text}",
           f"informe PDF: {text}") for check, text in PDF_CHECK_TEXT),
    _gap("pdf_check_failed:", "informe PDF: una comprobación de la cifra falló y no se toma",
         "informe PDF: una comprobación de la cifra falló y no se toma"),
    _gap("ambiguous_concept:",
         "concepto ambiguo: puede ser la línea, otra línea parecida o un total que las suma",
         "el concepto del informe puede ser esta línea, otra línea parecida o un total que las suma"),
    _gap("split_adjustment_unknown", "no se sabe si la cifra por acción está ajustada por particiones",
         "no se sabe si la cifra por acción está ajustada por particiones"),
    _gap("note_only", "solo en las notas del informe ESEF: texto sin cifra etiquetada",
         "el informe solo la da en las notas, sin cifra etiquetada"),
    _gap("other_currency:", "el informe la presenta en otra moneda: no se convierte",
         "el informe la presenta en otra moneda: no se convierte"),
    _gap("capex_zero_from_wide_concept",
         "capex cero en el concepto amplio de inversiones: no se toma como cero (puede ser una sola fila)"),
    _gap("capex_zero_against_investing_outflow",
         "capex cero con salidas de inversión materiales en el mismo periodo: no se toma como cero"),
    _gap("capex_ppe_includes_intangibles",
         "el capex de inmovilizado material ya incluye los intangibles: sumarlos los contaría dos veces"),
    _gap("conflict:sources", "el informe ESEF y el 20-F de la SEC dan valores distintos"),
    _gap("conflict:twins", "dos versiones del mismo informe ESEF dan valores distintos"),
    _gap("conflict:concepts", "dos conceptos del informe dan valores distintos para la misma línea"),
    _gap("conflict:filings:", "dos informes dan valores distintos para ese año"),
    _gap("conflict", "las fuentes dan valores distintos para esta línea"),
    # derive.py: a figure the engine derives (a sum or an accounting identity) and is refused
    _gap("component_unusable:",
         "una de las cifras con las que se calcula está en el informe, pero sin un valor que se pueda usar"),
    _gap("contradiction:st_borrowings_total_below_commercial_paper",
         "los préstamos a corto plazo en total son menores que los pagarés que incluyen: "
         "el informe se contradice"),
    _gap("contradiction:negative_total_liabilities",
         "el pasivo total sale negativo al restar el patrimonio del total del pasivo y patrimonio: "
         "el informe se contradice"),
    _gap("contradiction:", "las cifras del informe se contradicen"),
    _gap("component_unmapped",
         "en el informe PDF hay una fila sin línea del plan que podría ser uno de sus componentes: "
         "no se deriva la cifra"),
    _gap("source_unavailable:not_indexed", "el informe de ese año no está en el índice del registro"),
    # ---- no figure: the period reports
    _gap("ltm_needs:", "falta una línea para los doce meses: el informe intermedio no la trae"),
    _gap("ltm_basis_differs:rents", "los doce meses no salen en la misma base: una parte son los ingresos "
         "por alquiler y otra la cifra de ventas del informe"),
    _gap("ltm_basis_differs:", "los doce meses no salen en la misma base"),
    _gap("rents_and_sales_apart",
         "la empresa etiqueta por separado los alquileres y otras ventas (bienes, servicios, obras u "
         "otras): la cifra de ventas es su suma y hay que leerla en su informe",
         "la empresa etiqueta por separado los alquileres y otras ventas (bienes, servicios, obras u "
         "otras): la cifra de ventas es su suma y hay que leerla en su informe"),
    _gap("rents_beside_revenue",
         "compararía los alquileres de un año con la cifra de ventas de otro: la empresa cambia de etiqueta",
         "compararía los alquileres de un año con la cifra de ventas de otro"),
    _gap("gross_over_rents",
         "la cifra de ventas son los ingresos por alquiler: un beneficio bruto o un margen bruto sobre ellos "
         "no dicen nada",
         "no hay beneficio bruto ni margen bruto sobre unos ingresos por alquiler"),
    _gap("derived_needs:", "falta una línea para derivar la cifra del informe intermedio"),
    _gap("derived_basis_differs:", "las líneas del informe intermedio no salen en la misma base"),
    _gap("not_reported_in_period", "el informe intermedio no da esta línea en el periodo"),
    _gap("period_length_unknown",
         "no se conoce la duración del periodo: hay que volver a descargar las cuentas"),
    _gap("interim_does_not_follow_the_last_annual", "el informe intermedio no sigue al último informe anual"),
    _gap("no_interim_balance_sheet", "no hay balance intermedio posterior al último informe anual"),
    _gap("debt_untagged_in_interim", "el informe intermedio no etiqueta la deuda"),
    _gap("lease_untagged_in_interim", "el informe intermedio no etiqueta los pasivos por arrendamiento"),
    # ---- no figure: the market
    _gap("per_share_refused:share_count_check:jump",
         "por acción, rechazada: el recuento de acciones no casa con el informe"),
    _gap("per_share_refused:share_count_check:not_available",
         "por acción, rechazada: no se pudo comprobar el recuento de acciones "
         "(la portada no trae recuento con el que compararlo)"),
    _gap("per_share_refused:share_count_check:not_recorded",
         "por acción, rechazada: no se pudo comprobar el recuento de acciones "
         "(la comprobación no se guardó)"),
    _gap("per_share_refused:", "por acción, rechazada: no se pudo comprobar el recuento de acciones"),
    _gap("share_count_check:jump", "salto en el recuento de acciones: puede haber una partición después "
                                   "del último informe anual"),
    _gap("share_count_check:not_available", "no hay recuento de acciones en la portada con el que "
                                            "comprobar una partición"),
    _gap("share_count_check:", "el recuento de acciones de la portada no está comprobado"),
    _gap("quote_not_stored", "sin cotización guardada: falta apuntar el precio"),
    _gap("quote_disagree", "las fuentes de cotización no coinciden: no se toma ningún precio"),
    _gap("quote_single_source", "una sola fuente de cotización: no basta para fijar el precio"),
    _gap("quote_unavailable", "ninguna fuente de cotización respondió"),
    _gap("quote_currency_missing", "la cotización guardada no trae la moneda"),
    _gap("quote_date_missing", "la cotización guardada no trae la fecha"),
    _gap("quote_", "la cotización guardada no sirve"),
    _gap("fx_unavailable", "sin tipo de cambio guardado para esa fecha"),
    _gap("fx_stale:",
         "el último tipo de cambio guardado es anterior en más de una semana a la fecha de la cifra: "
         "no se convierte"),
    _gap("fx_coverage:",
         "los tipos de cambio guardados no cubren todo el periodo (faltan datos en los extremos o hay un "
         "hueco largo): no se calcula la media"),
    _gap("no_balance_sheet_date", "no hay fecha de balance para convertir a euros"),
    _gap("no_price_date", "no hay fecha de cotización para convertir a euros"),
    _gap("fiscal_start_unknown:", "no se conoce el inicio del ejercicio para convertir a euros"),
    _gap("reporting_currency_unknown", "no se sabe en qué moneda presenta la empresa"),
    _gap("cover_share_count_not_available", "la portada no trae recuento de acciones"),
    _gap("official_count_", "el recuento de acciones registrado no se puede usar"),
    _gap("unresolved_share_classes", "la empresa tiene varias clases de acciones sin resolver"),
    # ---- no figure: a rule of the metric
    _gap("cagr_start_not_positive", "un extremo del crecimiento compuesto no es positivo: no significativo",
         "no significativo: el valor inicial no es positivo"),
    _gap("cagr_end_not_positive", "un extremo del crecimiento compuesto no es positivo: no significativo",
         "no significativo: el valor final no es positivo"),
    _gap("cagr_", "un extremo del crecimiento compuesto no es positivo: no significativo"),
    _gap("all_years_not_meaningful", "ningún año tiene significado para esta cifra"),
    _gap("non_contiguous_years:", "faltan años en mitad de la ventana: no se promedia"),
    _gap("bank_tag_other_close", "el dato etiquetado cierra otro día que el balance: no se lee"),
    _gap("sign_change_in_average", "la media cambia de signo: no significativa"),
    _gap("tax_rate_outside_0_1", "la tasa impositiva sale fuera de 0 a 100 %: no significativa"),
    _gap("negative_capex", "el capex es negativo: un reembolso neto no es un gasto que mantener"),
    _gap("non_positive_depreciation", "la depreciación no es positiva: no sirve de suelo para el capex"),
    _gap("not_applicable:no_lease_interest",
         "no se aplica: la empresa no etiqueta intereses de arrendamientos"),
    # ---- a figure with a value, by a rule (notes of judgement)
    _note("bank_tag_part_only", "el informe más reciente solo da una parte de la cifra, y uno anterior la "
          "daba entera"),
    _note("floor_binds", "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación"),
    _note("floor_exceeds_capex", "el suelo supera el capex: el mantenimiento se toma igual al capex"),
    _note("floor_from_da_total", "el suelo usa la depreciación y amortización conjunta"),
    _note("floor_includes_rou", "el suelo del capex de mantenimiento se calcula sobre una amortización que "
                                "incluye la de los derechos de uso: puede cargar parte del alquiler dos "
                                "veces y dejar la cifra más baja"),
    _note("possible_untagged_adjustment", "la empresa etiqueta un concepto que el motor no lee y que puede "
                                          "ser una plusvalía o un deterioro: el FCF normalizado de ese año "
                                          "puede incluirlo sin corregir"),
    _note("revenue_is_rents",
          "la cifra de ventas son los ingresos por alquiler: la empresa no tiene ninguna otra etiqueta de "
          "ingresos que el motor lea"),
    _note("doc_mark:", "usa una cifra copiada de un documento marcado: las cuentas de la matriz o una "
                       "versión que después se corrigió"),
    _note("leases_inside_debt", "los arrendamientos van dentro de la deuda de la empresa"),
    _note("total_less_current_debt",
          "la deuda a largo plazo es un total del informe menos la parte a corto plazo"),
    _note("total_without_current_debt",
          "la deuda a largo plazo es un total del informe tomado entero: no hay parte a corto plazo "
          "etiquetada que restarle"),
    _note("debt_total_slightly_above",
          "el informe etiqueta un total de deuda algo mayor que la deuda leída: puede faltar una parte"),
    _note("debt_other_concepts_unread",
          "la empresa etiqueta otra deuda que no se lee además de la partida clasificada a mano: la deuda "
          "real puede ser mayor"),
    _note("debt_total_explained_by_leases",
          "el total de deuda solo cuadra contando los arrendamientos: puede faltar deuda"),
    _note("discontinued_ops_year", "hay operaciones interrumpidas en el año: su resultado sale del FCF "
                                   "normalizado, pero las amortizaciones, los deterioros y el capex del "
                                   "año pueden incluirlas; la cifra de ese año no es fiable sin leer la "
                                   "nota"),
    _note("impairments_inside_da", "la amortización que se suma ya incluye los deterioros: no se suman "
                                   "otra vez"),
    _note("impairments_largest_of_several", "la empresa etiqueta varios deterioros y no se sabe si uno "
                                            "contiene a otro: se suma el mayor"),
    _note("impairments_wide_line_only", "en los deterioros etiquetados alguno es una reversión: se "
                                        "suma solo la cifra amplia"),
    _note("impairments_recur", "hay deterioros en tres o más de los últimos 5 ejercicios: sumarlos de "
                               "vuelta, como hace el FCF normalizado, favorece a una empresa que compra "
                               "caro de forma habitual"),
    _note("associates_dividends_not_tagged", "la empresa no etiqueta los dividendos cobrados de sus "
                                             "participadas: el FCF normalizado quita su resultado por "
                                             "puesta en equivalencia y no suma ninguno"),
    _note("associates_share_not_tagged", "la empresa etiqueta dividendos cobrados de participadas pero no "
                                         "su resultado por puesta en equivalencia: el FCF normalizado no "
                                         "ajusta ninguno de los dos"),
    _gap("impairments_mixed_signs", "en los deterioros etiquetados alguno es una reversión y falta la "
                                    "cifra amplia: no se pueden compensar"),
    _note("approximation:", "aproximación: EBIT menos los intereses de arrendamientos"),
    _note("left_out:", "un año no significativo queda fuera de la media"),
    _note("basis_break:", "media a caballo de un cambio de base contable"),
    _gap("accounting_break_", "a caballo de un cambio de norma contable o de perímetro: no se compara",
         "a caballo de un cambio de norma o de perímetro"),
    _gap("first_year_of_standard", "primer año de una norma contable nueva: no hay saldo de apertura "
         "comparable", "primer año de la norma"),
    _gap("restated_basis", "a caballo de un cambio de criterio contable: la cifra anterior está como se "
         "publicó y la posterior, reexpresada"),
    _gap("paid_tagged_as_receipt", "el informe la etiqueta como dinero cobrado, no pagado: no se toma y no "
         "se le cambia el signo"),
    _gap("property_not_repeated", "el informe más reciente de ese ejercicio no la repite"),
    _gap("not_in_restated_balance", "el informe que repite ese ejercicio no la trae en el criterio nuevo y "
         "no se usa la publicada antes"),
    _note("stale_share_count", "recuento de acciones de más de seis meses"),
    _note("split_check_by_official_count", "PER con la comprobación de partición hecha con el número de "
                                           "acciones leído en el informe"),
    _note("official_share_count",
          "recuento de acciones leído por el analista en un informe publicado por la empresa"),
    _note("total_equity=equity_attrib+minorities_bs", "el patrimonio total suma el de los accionistas y los "
                                                      "minoritarios", shown=False),
    _note("growth_capex_on_total_capex_with_ppe_ratio",
          "el capex de crecimiento usa el capex total con el cociente del inmovilizado material",
          shown=False),
    _note("lease_principal_not_tagged",
          "principal de arrendamientos financieros sin etiquetar: se toma como 0", shown=False),
    _note("derived:", "línea calculada por el motor, no impresa por la empresa", shown=False),
    # price_*: printed through PRICE_NOTES_ES (report.py) in the line of the price, not in ``unknowns``
    _note("price_before_balance", "el precio es anterior al balance", shown=False),
    _note("price_given_by_hand", "precio dado a mano", shown=False),
    _note("price_checked", "precio contrastado con otra fuente", shown=False),
    _note("price_check_date_inferred", "precio contrastado con otra fuente, con la fecha inferida",
          shown=False),
    _note("price_not_checked", "precio sin contrastar con otra fuente", shown=False),
    # not printed by any table today (the conversion basis lives in the notes of the figure)
    _note("converted_", "precio convertido a la moneda del informe con el tipo de cambio guardado",
          shown=False),
    _note("fx:", "cifra convertida a euros con el tipo de cambio guardado", shown=False),
    # not printed as a footnote: the identity table says it in its own words (``report.py``, ``_pdf_ficha``)
    _note("ltm:mixed_sources", "los doce meses mezclan piezas de dos fuentes distintas", shown=False),
    _note("ltm:fy+ytd-prior_ytd",
          "doce meses: el último ejercicio, más lo que va de año, menos lo mismo del año anterior",
          shown=False),
    # not printed by any table today
    _note("numerator_attributable_profit_over_consolidated_revenue",
          "beneficio atribuido a la dominante sobre ingresos consolidados: con minoritarios no abarcan "
          "lo mismo", shown=False),
    _note("xbrl_lag:", "el último informe aún no está en los datos XBRL", shown=False),
    _note("fiscal_year_change:", "el ejercicio cambió de duración", shown=False),
    _note("assumed_zero:", "tratada como 0", shown=False),
    _note("part_zero_of_subsidiary:", "una línea de una filial que cuenta como 0", shown=False),
    # ---- property owners and mixed companies (realestate.py, metrics/real_estate.py, printed.py)
    _gap("total_debt_not_recorded", "falta la deuda financiera total de esa fecha o "
         "ejercicio: no se ha copiado del informe"),
    _gap("total_leases_no_own_amount", "el informe no imprime el importe de los arrendamientos: solo se "
         "imprime la línea que los contiene"),
    _gap("only_total_debt_recorded",
         "solo está copiada del informe la deuda total, que no separa la de largo plazo"),
    _gap("item_not_recorded:", "partida sin copiar del informe anual: no consta "
         "ni su cifra ni que no la haya"),
    _gap("measure_not_recorded:", "cifra sin copiar del informe anual"),
    _gap("record_without_qualifier:", "registrada sin decir su perímetro, antes de que la empresa fuese un "
         "banco: no se usa hasta quitarla y registrarla de nuevo"),
    _gap("record_of_parent_document", "leída en las cuentas de la matriz sin el pasaje que dice que es la "
         "del grupo: no se usa hasta quitarla y registrarla de nuevo con ese pasaje"),
    _gap("recorded_as_absent", "el informe muestra que no la hay: no es una cifra que se pueda citar"),
    _gap("image_anchor_broken:", "la cifra leída en una imagen ya no cuadra con las cuentas: se quita con "
         "valor printed-measure EMPRESA remove ID y solo se anota de nuevo desde un informe que dé la cifra "
         "de las cuentas de hoy, en su texto o en otra imagen; la misma imagen no se lee otra vez"),
    _gap("other_distributions_tagged:", "la empresa etiqueta además otro reparto a los accionistas: sin la "
         "cifra copiada del informe, los dividendos pagados se quedarían cortos"),
    _gap("dividends_may_hold_minorities", "los dividendos pagados pueden incluir los de los socios "
         "minoritarios: sin la cifra copiada del informe, el reparto a los accionistas de la matriz saldría "
         "de más"),
    _gap("average_debt_cost_printed", "la empresa imprime su coste medio de la deuda: se usa ese"),
    _gap("not_mixed_company", "solo se calcula en una empresa que alquila y además promueve"),
    _gap("mixed_company", "en una empresa que además promueve, el resultado del conjunto no se compara con "
         "los inmuebles"),
    _gap("valuation_basis_not_shown", "sin cambio de valor copiado del informe en el año, no consta que "
         "los inmuebles estén a valor razonable"),
    _gap("change_not_in_operating_result", "el cambio de valor de los inmuebles no está en el resultado "
         "operativo: no se ha copiado su importe"),
    _gap("item_not_in_operating_result", "la partida no está en el resultado operativo: no se ha copiado su "
         "importe"),
    _gap("record_against_tag:",
         "la cifra copiada del informe y la etiquetada en las cuentas electrónicas tienen signo contrario: "
         "no se usa ninguna", "la cifra copiada y la etiquetada tienen signo contrario"),
    _gap("record_off_scale:",
         "la cifra copiada del informe y la etiquetada en las cuentas electrónicas difieren en un factor de "
         "escala (unas mil o un millón de veces): no se usa",
         "la cifra copiada y la etiquetada difieren en un factor de escala"),
    _gap("kind_rule", "no se muestra, por regla, en una empresa inmobiliaria: no es falta de datos"),
    # ---- a bank (metrics/bank.py): a figure that is not there is a gap, and two that disagree are none
    _gap("ltm_coupon_unknown", "no se conoce el cupón de los AT1 de los últimos doce meses",
         "no se conoce el cupón"),
    _gap("customer_loans_not_answered",
         "falta anotar los préstamos a clientes de ese cierre, netos y sin bonos",
         "faltan los préstamos anotados"),
    _gap("no_average:", "no se puede hacer la media con el año anterior: los dos saldos no son "
         "comparables"),
    _gap("bank_tag_missing:deposits",
         "el informe no etiqueta los depósitos de clientes y no hay forma de copiarlos a mano",
         "sin depósitos etiquetados"),
    _gap("bank_tag_missing:", "el informe no etiqueta esta cifra y no está anotada", "sin etiqueta"),
    _gap("bank_tag_conflict:held_for_sale",
         "el informe etiqueta dos cifras distintas de los activos en venta: no se sabe lo que pesan",
         "dos cifras de activos en venta"),
    _gap("bank_tag_conflict:discontinued",
         "el informe etiqueta dos cifras distintas del resultado de las actividades interrumpidas",
         "dos cifras del resultado interrumpido"),
    _gap("bank_tag_conflict:", "el informe etiqueta dos cifras distintas y no se usa ninguna",
         "dos etiquetas que no coinciden"),
    _gap("bank_tag_sign:", "el informe etiqueta esta cifra con el signo contrario al esperado y no se usa",
         "etiqueta con el signo contrario"),
    _gap("bank_business_for_sale", "hay un negocio en venta o interrumpido: la renta del que sigue no se "
         "pone sobre saldos que lo incluyen", "hay negocio en venta"),
    _gap("bad_loan_bases_differ",
         "los dudosos, su base y la morosidad no están anotados sobre la misma exposición",
         "bases distintas"),
    _gap("bad_loans_disagree", "la morosidad que publica el banco no sale de dividir sus dos importes",
         "la morosidad no cuadra con sus importes"),
    _gap("coverage_disagrees", "la cobertura que publica el banco no sale de sus provisiones y sus dudosos",
         "la cobertura no cuadra con sus importes"),
    _gap("cet1_bases_differ", "el capital, los activos ponderados y la ratio no son de las mismas reglas "
         "y fecha", "reglas o fechas distintas"),
    _gap("cet1_disagrees", "la ratio CET1 que publica el banco no sale de dividir sus dos importes",
         "el CET1 no cuadra con sus importes"),
    _gap("coverage_base_missing", "las provisiones o la cobertura publicada no dicen sobre qué base de "
         "dudosos están: no se sabe qué se divide", "falta la base de la cobertura"),
    _gap("coverage_bases_differ", "las provisiones, la cobertura publicada y los dudosos no son de la misma "
         "base", "bases distintas en la cobertura"),
    _gap("charge_place_unknown", "hay una tasa o aportación que no se sabe en qué línea está"),
    _gap("refund_place_unknown",
         "hay una devolución de un cargo que no se sabe en qué línea está: no se sabe si la ratio sería "
         "mayor o menor", "hay una devolución sin lugar"),
    _gap("charge_bound_unknown",
         "los gastos superan al margen bruto y falta un cargo que puede estar restado de los ingresos: no se "
         "sabe si la ratio sería mayor o menor", "falta un cargo y no se sabe hacia dónde mueve la ratio"),
    _gap("charges_over_costs",
         "los cargos anotados como incluidos en los gastos no son menores que los gastos: hay un error en lo "
         "anotado", "los cargos anotados superan a los gastos"),
    _note("bank_two_perimeters", "divide una cifra de capital, del grupo a efectos de solvencia, entre el "
          "balance contable: no abarcan las mismas sociedades"),
    _note("bank_refunds_not_added", "hay devoluciones llevadas al patrimonio, o sin lugar, que no están en "
          "la ratio"),
    _note("bank_net_release", "la dotación es negativa: se etiqueta una liberación neta de provisiones"),
    _note("bank_ratio_unchecked", "es la que publica el banco: no se ha podido comprobar con sus importes, "
          "porque falta uno"),
    _note("bank_coverage_computed", "la calculamos con las provisiones y los dudosos anotados: no es una "
          "cifra que publique el banco"),
    _note("bank_base_changed", "la base de la morosidad no es la del año anterior: los dos años no se "
          "comparan"),
    _note("bank_across_perimeter", "no es comparable: en el año hubo una fusión, compra o venta"),
    _note("bank_rules_changed", "las reglas del capital (transitorias o plenas) no son las del año "
          "anterior: los dos años no se comparan"),
    # after the note above, which starts with the same letters: the first prefix that fits wins
    _gap("bank_rule", "no se muestra, por regla, en un banco: no es falta de datos"),
    _note("bank_charges_at_least", "al menos: hay un cargo sin importe o sin lugar que no está sumado"),
    _note("bank_charges_at_most", "como mucho: hay un cargo sin importe propio que no está restado"),
    _note("bank_charges_not_added", "hay cargos llevados al patrimonio, o sin lugar, que no están en la "
          "ratio"),
    # ---- an insurer (metrics/insurer.py)
    _gap("insurer_kind_rule", "no se muestra, por regla, en una aseguradora: no es falta de datos; "
         "lo suyo está en «Asegurar, reservas, inversiones y solvencia»"),
    _gap("insurer_liquidity_rule", "el balance no separa lo corriente; mira la solvencia"),
    _gap("underwriting_result_unproved", "no se puede probar el resultado técnico con las cuatro cifras de "
         "la cuenta de seguros", "resultado técnico sin probar"),
    _gap("reinsurance_sign_unproved", "el resultado del servicio viene antes de reaseguro y nada prueba "
         "el signo del reaseguro: falta el resultado del reaseguro copiado de la página, con su signo",
         "falta el resultado del reaseguro"),
    _gap("insurance_revenue_not_tagged", "los ingresos por contratos de seguro no vienen etiquetados"),
    _gap("insurance_tag_conflict", "el informe da dos cifras distintas para la misma etiqueta: se toma "
         "como no leída"),
    _gap("insurance_record_against_tag:", "la cifra copiada del informe y la de las cuentas electrónicas se "
         "contradicen: no se toma ninguna", "cifras que se contradicen"),
    _note("insurance_record_over_tag:", "la cifra copiada del informe no coincide con la de las cuentas "
          "electrónicas: se usa la copiada"),
    _gap("combined_untried", "alguna de las definiciones del ratio combinado no se ha podido probar: falta "
         "una de sus cifras", "definición sin probar"),
    _gap("combined_none", "ninguna definición del ratio combinado da la cifra impresa"),
    _gap("combined_several", "más de una definición del ratio combinado da la cifra impresa"),
    _gap("combined_denominator_unknown", "no se sabe sobre qué ingresos se calcula el ratio combinado: con "
         "otra base podría cumplirse otra definición", "base sin conocer"),
    _gap("portfolio_unknown", "no se puede saber si en el año entró o salió una cartera: lo que lo diría no "
         "se puede leer", "cartera sin comprobar"),
    _gap("non_attributable_absent", "la cuenta no tiene gastos de asegurar fuera del resultado del servicio",
         "sin esos gastos"),
    _gap("finance_result_not_split_and_portfolio_moved", "la cuenta junta los intereses con los cambios de "
         "tipos, y además en el año entró o salió una cartera", "intereses sin separar y cartera movida"),
    _gap("finance_result_not_split", "la cuenta junta los intereses de los pasivos con el efecto de los "
         "cambios de tipos", "intereses sin separar"),
    _gap("portfolio_moved", "en el año entró o salió una cartera: el saldo medio no corresponde al resultado",
         "cartera movida"),
    _gap("float_not_positive", "el dinero de los asegurados no es positivo de media"),
    _gap("span_year_missing:", "falta el margen de alguno de los años: no se hace la media con los demás",
         "falta un año"),
    _gap("fewer_than_three_ifrs17_years", "hay menos de tres años con la norma nueva de seguros",
         "menos de tres años"),
    _gap("insurer_with_bank", "un banco que además asegura no se analiza como aseguradora"),
    _gap("insurer_mixed", "los pasivos por seguro no llegan a la mitad del pasivo: empresa mixta"),
    _gap("solvency_measures_not_used", "la empresa no usa medidas transitorias ni de ajuste: no hay un "
         "segundo ratio", "no usa esas medidas"),
    _gap("solvency_qualifiers_differ", "los fondos propios y el capital obligatorio no son del mismo "
         "perímetro, modelo o fecha", "bases distintas"),
    _gap("combined_ratio_of_the_new_standard", "el ratio combinado anotado de ese año sale de las cuentas "
         "NIIF 17: no es de la norma antigua", "anotado con las cuentas NIIF 17"),
    # ---- tangible book value and payout (metrics/equity.py)
    _gap("hybrid_capital_not_answered",
         "falta anotar el capital híbrido (deuda perpetua que las cuentas tratan como patrimonio) que hay "
         "dentro del patrimonio, o que no lo hay",
         "falta anotar el capital híbrido (deuda perpetua que cuenta como patrimonio)"),
    _gap("hybrid_coupon_not_answered",
         "falta anotar el cupón de los híbridos (deuda perpetua) cargado al patrimonio, o que no lo hay",
         "falta anotar el cupón de los híbridos (deuda perpetua)"),
    _gap("shares_outstanding_not_answered",
         "faltan las acciones en circulación al cierre (emitidas menos autocartera)",
         "faltan las acciones en circulación"),
    _gap("dividends_paid_not_answered", "faltan los dividendos pagados a los accionistas en el año",
         "faltan los dividendos pagados"),
    _gap("minorities_not_tagged", "el patrimonio total y el de los accionistas no coinciden y los socios "
         "minoritarios no están etiquetados: no se toman como cero. Si otra partida del informe recoge la "
         "diferencia, se puede clasificar a mano como minoritarios",
         "los minoritarios no están etiquetados: se puede clasificar a mano como minoritarios la partida que "
         "recoja la diferencia, si el informe la etiqueta"),
    _gap("minorities_profit_not_tagged",
         "el balance muestra socios minoritarios y el informe no etiqueta su parte del resultado: no se "
         "toma como cero", "falta el resultado de los minoritarios"),
    _gap("intangibles_not_read",
         "no se ha leído ni el fondo de comercio ni el resto del intangible: no se toman como cero",
         "no se ha leído el intangible"),
    _gap("intangibles_conflict", "el fondo de comercio y el resto del intangible etiquetados suman más que "
         "el total del intangible: no se resta ninguno", "las cifras del intangible no casan"),
    _gap("intangibles_total_disputed", "dos versiones del mismo informe dan un total del intangible "
         "distinto: no se toma ninguno", "el total del intangible está en disputa"),
    _note("intangibles_total_over_parts", "se resta el total del intangible, que es mayor que la suma del "
          "fondo de comercio y del resto etiquetados"),
    _note("intangibles_without_goodwill",
          "el fondo de comercio no está etiquetado: solo se resta el resto del intangible"),
    _note("intangibles_without_other",
          "el resto del intangible no está etiquetado: solo se resta el fondo de comercio"),
    _gap("hybrid_coupon_negative", "el cupón de los híbridos está anotado con signo contrario: no se suma "
         "al beneficio", "el cupón anotado es negativo"),
    _note("payout_dividends_from_tag", "el dividendo es el etiquetado en las cuentas: puede llevar dentro el "
          "cupón de los híbridos o la parte de los minoritarios"),
    _note("payout_dividends_only", "solo dividendos: no hay recompra de acciones anotada"),
    _gap("nav_measures_differ:", "el valor neto total y el valor por acción no son la misma medida (otra "
         "base, otro tasador o con minoritarios): sin ella no se sabe con cuántas acciones se calculó"),
    _gap("minority_property_not_recorded", "los socios minoritarios tienen más del 5 % del patrimonio (o no "
         "puede decirse cuánto): falta copiar «Inmuebles que corresponden a los socios minoritarios»"),
    _gap("trading_margin_twice", "el margen de los edificios vendidos está copiado de dos formas, entero y "
         "como ventas y coste: hay que quitar una"),
    _gap("minority_property_not_below_property", "lo que corresponde a los socios minoritarios no es menos "
         "que todos los inmuebles: no significativa"),
    _gap("nav_scale_against_shares", "el valor neto total entre el valor por acción da un número de "
         "acciones que no casa con el de la empresa: una de las dos cifras puede estar en otra escala"),
    _gap("minority_property_scale", "los inmuebles apuntados de los socios minoritarios no llegan a la "
         "décima parte de su patrimonio: hay que comprobar la escala con la que se copiaron"),
    _gap("yield_not_positive", "la rentabilidad inicial no es positiva: no significativa"),
    _gap("price_leaves_no_property", "el descuento es mayor que todo el valor de los inmuebles: no "
         "significativa"),
    # ---- the sum of the parts
    _gap("part_debt_not_tagged", "falta una parte de la deuda financiera sin etiquetar: con la deuda total "
         "anotada de su página se calcula", "falta parte de la deuda"),
    _gap("part_leases_not_tagged", "faltan los pasivos por arrendamiento sin etiquetar: con su importe "
         "anotado de su página se calculan", "faltan los arrendamientos"),
    _gap("total_leases_at_most_decides", "los arrendamientos no tienen importe propio y, según lo que sean, "
         "cambia que se pueda dar un descuento o no"),
    _gap("part_leases_below_subsidiaries", "la línea que contiene los arrendamientos del grupo es menor que "
         "los arrendamientos de sus filiales: los dos datos no encajan", "arrendamientos que no encajan"),
    _gap("part_liquid_may_hold", "no se sabe si una participación está entre los activos que ya se restan "
         "como liquidez, y se restaría dos veces"),
    _gap("part_of_subsidiary:", "falta una cifra de la deuda neta de una filial",
         "falta una cifra de una filial"),
    _gap("part_of_financial", "una filial es un banco o una aseguradora y sus cuentas no dan ninguna cifra "
         "a su matriz: esa parte se anota a mano, por su valor de mercado, su tasación o sus libros",
         "sus cuentas no dan cifras a la matriz por ser banco o aseguradora"),
    _gap("parts_of_financial_company", "la sociedad es un banco o una aseguradora: no se calcula la suma de "
         "sus partes", "es un banco o una aseguradora"),
    _gap("part_goodwill_not_known", "no se sabe cuánto fondo de comercio de la filial lleva el grupo",
         "falta el fondo de comercio del grupo"),
    _gap("part_equity_not_tagged", "el patrimonio de los propietarios no está etiquetado y el total puede "
         "llevar dentro minoritarios",
         "falta el patrimonio de los propietarios"),
    _gap("part_minorities_unknown", "no se sabe qué parte del patrimonio es de los minoritarios",
         "faltan los minoritarios"),
    _gap("rest_minorities_too_large", "los minoritarios que quedan en el resto pasan del 5 % del patrimonio",
         "minoritarios demasiado grandes"),
    _gap("part_own_value_missing", "falta la capitalización de la sociedad al cierre, leída en su informe",
         "falta la capitalización al cierre"),
    _gap("part_rest_profit_not_positive", "no aplicable: el resto del grupo no tiene resultado de "
         "explotación positivo",
         "no aplicable: el resto no tiene resultado de explotación positivo"),
    _gap("part_rest_price_negative", "no aplicable: el precio paga menos que nada por el resto del grupo",
         "no aplicable: el precio paga menos que nada por el resto"),
    _gap("part_sum_not_positive", "no aplicable: la suma de las partes es cero o negativa", "no aplicable"),
    _gap("part_rest_not_small", "el resto del grupo pesa demasiado para dar un descuento", "resto grande"),
    _note("group_part", "cifra copiada del informe anual"),
    _note("printed_measure", "cifra copiada del informe anual"),
    _note("total_leases_differ_from_tags",
          "el total de arrendamientos anotado y las líneas de arrendamiento etiquetadas no coinciden",
          shown=False),
    _note("ffo_minorities_in_parent", "los socios minoritarios no pasan del 5 % del patrimonio: todo el "
          "ajuste se carga a la matriz"),
    _note("ffo_no_associates", "las participadas están a cero al cierre y las cuentas no etiquetan ningún "
          "resultado suyo distinto de cero en el año: no se pide el ajuste de los negocios conjuntos",
          shown=False),
    _note("ffo_no_trading", "existencias a cero al cierre del año anterior y ninguna distinta de cero "
          "etiquetada al cierre de este: no se pide el margen de edificios vendidos", shown=False),
    _note("dividends_paid_differ_from_tag",
          "el dividendo copiado del informe no coincide con el de las cuentas electrónicas"),
    _note("record_differs_from_tag",
          "la cifra copiada del informe sustituye a la etiquetada en las cuentas electrónicas, "
          "que es distinta"),
    _note("total_debt_below_tags",
          "la deuda total copiada del informe es menor que la que etiqueta el informe", shown=False),
    _note("tag_sign_differs", "las cuentas en formato electrónico traen esta cifra con el signo contrario; "
          "se usa la que está impresa en el informe anual", shown=False),
    _note("tag_amount_differs", "la cifra etiquetada no coincide con la copiada del informe", shown=False),
    _note("nav_includes_minorities", "el valor neto de los activos impreso incluye los minoritarios"),
    # ---- the restatements table
    _gap("original_basis_unknown", "no se sabe en qué base estaba la cifra original"),
    _gap("original_value_not_recorded", "no se guardó la cifra original"),
    _gap("original_document_not_recorded", "no se guardó el documento de la cifra original"),
    _gap("restated_in_not_recorded", "no se guardó el informe donde se reexpresó"),
    # ---- the peers a comparison could not cover (``valor compare``: ``not_covered``)
    _gap("duplicate", "ya está en la comparación"),
    _gap("stale_data: run valor pdf-recheck",
         "sus cifras de PDF son de una versión anterior del motor: hay que volver a comprobarlas"),
    _gap("stale_data", "sus datos guardados son de una versión anterior del motor: hay que volver a "
         "descargarlos"),
    _gap("chart: no IFRS mapping loaded", "no hay cargado el mapa de cuentas IFRS que necesita"),
    _gap("not_fetched: the cross-check",
         "falta en el almacén la fuente de contraste de la empresa: hay que descargar la empresa otra vez"),
    _gap("not_fetched", "no se ha descargado todavía"),
    _gap("no_data", "no tiene cifras anuales guardadas"),
    _gap("bank_check_pending", "es candidata a banco: todavía no se calculan sus cifras"),
    _gap("insurer_check_pending", "es candidata a aseguradora: todavía no se calculan sus cifras"),
    # ---- the criteria of Graham (``metrics/graham.py``: the ``why`` of a criterion; ``explain_graham``
    # reads each part with its own words, these are the sentences of the ``unknowns`` row)
    _gap("fails:", "el criterio no se cumple"),
    _gap("cannot_check:", "no se puede comprobar una parte del criterio"),
    _gap("fails_in:", "el criterio falla en algún año"),
    _gap("no_figure_in:", "falta la cifra en algún año del criterio"),
    _gap("dividends_not_tagged:", "la empresa no etiqueta los dividendos"),
    _gap("no_figure:", "falta una cifra del criterio"),
    _gap("start_eps_not_positive", "el BPA medio inicial no es positivo"),
    _gap("per_x_pb=", "el producto del PER por el precio / valor contable"),
    # ---- the second basis of a company with client funds (valor own-cash)
    _gap("own_cash_not_recorded", "no se ha registrado la caja propia de ese año",
         "sin cifra de caja propia registrada para ese año"),
    _note("own_cash_exceeds_liquid", "la caja propia registrada supera la caja que muestra el balance: se "
                                     "aceptó con la cita del informe"),
    _note("own_cash", "caja propia leída de la página citada del informe y registrada a mano: es un juicio, "
                      "no una cifra del balance"),
)

# The tuples older code (and its tests) import: derived from the registry, in its order.
GAP_TEXT: tuple[tuple[str, str], ...] = tuple((f.prefix, f.family) for f in FAMILIES if not f.note)
JUDGEMENT_TEXT: tuple[tuple[str, str], ...] = tuple(
    (f.prefix, f.family) for f in FAMILIES if f.note and f.shown)

# The Spanish name of a figure the engine derives (the lines of the chart are in ``labels_es``).
DERIVED_NAMES_ES = {
    "revenue_yoy": "Ventas, variación anual",
    "intangibles": "Fondo de comercio e intangible",
    "book_equity": "Patrimonio sin el capital híbrido", "book_per_share": "Valor contable por acción",
    "book_growth_with_dividends": "Crecimiento del valor contable por acción con dividendos",
    "combined_ratio": "Ratio combinado", "equity": "Patrimonio", "float": "Dinero de los asegurados",
    "float_cost": "Coste del dinero de los asegurados", "insurance_revenue": "Ingresos por seguro",
    "insurer_price_book": "Precio / valor contable", "insurer_roe": "Rentabilidad sobre el patrimonio",
    "invested_assets": "Inversiones", "investment_yield": "Rentabilidad de las inversiones",
    "past_claims_points": "Siniestros de años anteriores, en puntos (+ mejora el resultado)",
    "previous_year": "El año anterior",
    "revenue_to_equity": "Ingresos por seguro / patrimonio",
    "shares_outstanding_growth": "Variación de las acciones en circulación",
    "solvency_ratio_unadjusted": "Ratio de solvencia sin medidas",
    "solvency_requirement": "Capital de solvencia obligatorio",
    "solvency_without_deferred_tax": "Ratio de solvencia sin impuestos diferidos",
    "underwriting_margin": "Margen técnico",
    "underwriting_margin_after_other": "Margen técnico tras los otros gastos",
    "underwriting_margin_span": "Margen técnico de los años comparables",
    "underwriting_result": "Resultado técnico",
    "owners_equity": "Patrimonio de los propietarios", "tangible_equity": "Patrimonio tangible",
    "tbv_per_share": "Valor contable tangible por acción", "price_tbv": "Precio / valor contable tangible",
    "owners_profit_after_coupon": "Beneficio de la dominante menos el cupón",
    "eps_after_coupon": "BPA con el beneficio del accionista",
    "shares_outstanding": "Acciones en circulación",
    "asset_leverage": "Activos / patrimonio tangible", "bad_loans": "Dudosos",
    "bond_gap": "Ganancia (+) o pérdida (−) latente en bonos / CET1", "cet1_capital": "Capital CET1",
    "cet1_headroom": "Margen sobre el CET1 exigido",
    "cet1_headroom_amount": "Margen sobre el CET1 exigido, en importe", "cet1_ratio": "Ratio CET1",
    "cost_of_risk": "Coste del riesgo", "coverage": "Cobertura",
    "credit_provisions": "Provisiones de crédito", "customer_loans": "Préstamos a clientes",
    "deposits": "Depósitos de clientes",
    "share_repurchases": "Recompra de acciones",
    "insurance_liabilities": "Pasivos por contratos de seguro", "held_for_sale": "Activos en venta",
    "discontinued": "Resultado de actividades interrumpidas", "loans": "Préstamos a clientes",
    "owners_profit": "Beneficio de la dominante",
    "depreciation": "Amortizaciones",
    "administrative_expense": "Gastos de administración", "efficiency": "Eficiencia",
    "efficiency_without_charges": "Eficiencia sin tasas ni fondos", "gross_income": "Margen bruto",
    "loans_to_deposits": "Créditos / depósitos",
    "losses_over_margin": "Pérdidas por crédito / margen antes de pérdidas",
    "margin_before_losses": "margen antes de pérdidas",
    "net_interest_on_assets": "Margen de intereses / activos medios",
    "operating_costs": "Gastos de explotación", "return_on_assets": "Rentabilidad de los activos",
    "risk_weighted_assets": "Activos ponderados por riesgo", "rote": "ROTE",
    "rwa_density": "Activos ponderados / activo total",
    "tbv_growth_with_dividends": "Crecimiento del valor contable tangible por acción más dividendos",
    "uncovered_bad_loans": "Dudosos menos todas las provisiones, más adjudicados",
    "bad_loan_base": "Exposición de la morosidad", "bond_hedges": "Coberturas de los bonos",
    "bonds_book": "Bonos en libros", "bonds_fair_value": "Bonos a valor razonable",
    "cet1_requirement": "CET1 exigido", "cet1_ratio_printed": "Ratio CET1 publicada",
    "coverage_printed": "Cobertura publicada", "efficiency_printed": "Eficiencia publicada",
    "foreclosed_net": "Adjudicados netos", "insured_deposits": "Depósitos asegurados",
    "lcr": "LCR", "loan_impairment": "Dotaciones por créditos", "net_interest_income": "Margen de intereses",
    "refinanced_loans": "Préstamos refinanciados", "regulatory_charges": "Tasas y aportaciones a fondos",
    "rote_printed": "ROTE publicado", "bad_loan_ratio": "Morosidad", "nsfr": "NSFR",
    "accruals": "Devengos", "adjusted_ev": "VE ajustado", "capex": "Capex",
    "capex_floor": "Suelo del capex", "capex_revenue": "Capex / ventas",
    "capital_employed": "Capital empleado", "cash_conversion": "Conversión en caja",
    "client_float": "Fondos de clientes netos", "conservative_ev": "VE conservador",
    "current_ratio": "Ratio corriente", "dividends_paid_amount": "Dividendos pagados",
    "dps_over_eps": "Dividendo / BPA", "ebit_margin": "Margen EBIT",
    "ebit_without_leases": "EBIT sin arrendamientos", "eps_avg_end": "BPA medio final",
    "eps_avg_start": "BPA medio inicial", "ev_ebit": "VE / EBIT",
    "ev_pension_associates": "VE con pensiones y asociadas", "ev_with_leases": "VE con arrendamientos",
    "fcf": "FCF de caja", "fcf_before_leases": "FCF de caja antes de arrendamientos",
    "fcf_minus_sbc": "FCF de caja menos SBC",
    "fcf_simple": "FCF simple", "fcf_simple_before_leases": "FCF simple antes de arrendamientos",
    "fcf_simple_flow": "FCF simple", "wc_change": "Variación del circulante",
    "fcf_simple_ex_wc": "FCF simple sin la variación del circulante",
    "goodwill_assets": "Fondo de comercio / activos",
    "goodwill_equity": "Fondo de comercio / patrimonio", "gross_margin": "Margen bruto",
    "growth_capex": "Capex de crecimiento", "interest_cover": "Cobertura de intereses",
    "interest_cover_paid": "Cobertura de intereses pagados", "invested_capital": "Capital invertido",
    "invested_capital_with_leases": "Capital invertido con arrendamientos",
    "financial_debt": "Deuda financiera", "roic_with_leases": "ROIC con arrendamientos",
    "lease_principal": "Principal de arrendamientos", "leases": "Arrendamientos", "liquid": "Liquidez",
    "maintenance_capex": "Capex de mantenimiento", "market_cap": "Capitalización",
    "net_current_assets": "Activo corriente neto", "net_debt": "Deuda financiera neta",
    "net_debt_ebit": "Deuda neta / EBIT", "net_debt_leases": "Deuda neta más arrendamientos",
    "net_debt_leases_ebit": "(Deuda neta + arrendamientos) / EBIT",
    "net_debt_ebit_ex_leases": "Deuda neta / EBIT sin arrendamientos",
    "net_debt_with_noncurrent_securities": "Deuda neta con valores no corrientes",
    "net_margin": "Margen neto", "payout": "Payout", "per": "PER",
    "per3": "PER sobre el BPA medio de 3 años", "price": "Precio", "price_book": "Precio / valor contable",
    "roce": "ROCE", "roe": "ROE", "roic": "ROIC", "sbc_revenue": "SBC / ventas", "shares": "Acciones",
    "tax_rate": "Tasa impositiva",
    "adjusted_ev_own_cash": "VE ajustado (solo caja propia)",
    "conservative_ev_own_cash": "VE conservador (solo caja propia)",
    "net_debt_own_cash": "Deuda financiera neta (solo caja propia)",
    "net_debt_own_cash_ebit": "Deuda neta / EBIT (solo caja propia)",
    "impairments_added_back": "Deterioros sumados de vuelta",
    "associates_adjustment": "Ajuste por participadas",
    "fcf_normalised": "FCF normalizado",
    "fcf_normalised_before_leases": "FCF normalizado antes de arrendamientos",
    "fcf_normalised_total_capex": "FCF normalizado con todo el capex",
    "fcf_normalised_total_capex_before_leases": "FCF normalizado con todo el capex, antes de arrendamientos",
    "disposal_gains_removed": "Plusvalías por ventas quitadas",
    "discontinued_ops_removed": "Operaciones interrumpidas quitadas",
    "lease_principal_charged": "Principal de arrendamientos restado",
    "lease_principal_not_charged": "Principal de arrendamientos no restado",
    "capex_charged": "Capex restado",
    "fcf_contrast_ratio": "Cociente del FCF de caja y el normalizado",
    "own_cash": "Caja propia",
    # property owners and mixed companies: the figures of their block and the ones recorded from the page
    "property_operating_result": "Resultado operativo sin tasaciones, negocios conjuntos ni ventas de "
                                 "inmovilizado",
    "net_debt_operating_result": "Deuda neta / resultado operativo",
    "interest_cover_property": "Cobertura de intereses con el resultado operativo",
    "debt_cost": "Coste de la deuda", "debt_due_3y_share": "Deuda que vence en tres años sobre el total",
    "fair_value_share": "Peso del cambio de valor en el resultado antes de impuestos",
    "diluted_shares_growth": "Crecimiento anual de las acciones diluidas",
    "distributions": "Reparto a los accionistas", "payout_epra": "Reparto sobre el beneficio EPRA",
    "result_on_property": "Resultado sobre los inmuebles", "rent_yield": "Rentabilidad de las rentas",
    "development_return": "Rentabilidad de la promoción",
    "price_nav": "Precio / valor neto de los activos",
    "paid_over_property": "Valor de los inmuebles que paga el precio",
    "implied_yield": "Rentabilidad que sale a ese precio",
    "nav_yield_up_025": "Valor neto por acción con 0,25 puntos más",
    "nav_yield_up_050": "Valor neto por acción con 0,5 puntos más",
    "nav_yield_up_100": "Valor neto por acción con 1 punto más",
    "property_per_share": "Inmuebles por acción",
    "minority_property": "Inmuebles que corresponden a los socios minoritarios",
    "net_initial_yield": "Rentabilidad inicial neta",
    "nav_per_share": "Valor neto de los activos por acción",
    "operating_yield": "Rentabilidad operativa sobre el VE",
    "investment_property": "Inversiones inmobiliarias",
    "average_investment_property": "Inversiones inmobiliarias medias",
    "average_total_debt": "Deuda total media",
    "average_development_inventory": "Existencias de promoción medias",
    "adjusted_ev_less_associates": "VE ajustado sin las participadas",
    "total_debt": "Deuda financiera total", "fair_value_change": "Cambio de valor razonable",
    "jv_result_in_operating_result": "Resultado de participadas dentro del operativo",
    "disposal_and_bargain_gains": "Plusvalías de ventas y compras",
    "debt_due_3y": "Deuda que vence en tres años",
    "average_debt_cost": "Coste medio de la deuda", "epra_earnings": "Beneficio EPRA",
    "shareholder_distributions": "Reparto a los accionistas", "rent_result": "Resultado del alquiler",
    "development_result": "Resultado de la promoción",
    "development_one_off_sales": "Ventas extraordinarias de la promoción",
    "development_inventory": "Existencias de promoción", "nav": "Valor neto de los activos",
    "diluted_shares": "Acciones diluidas",
    # from the profit to the FFO: the figures recorded for it and what the engine makes of them
    "ffo_impairments": "Deterioros y cambios de valor que no son de inversiones inmobiliarias",
    "financial_value_change": "Cambios de valor de instrumentos financieros y coste de cancelar deuda",
    "tax_on_adjustments": "Impuestos ligados a las partidas que no son del año",
    "jv_adjustments": "Las mismas partidas dentro de los negocios conjuntos",
    "minority_adjustments": "Parte de los socios minoritarios en esas partidas",
    "hybrid_coupon": "Cupón de los híbridos contabilizado en el patrimonio",
    "trading_margin": "Margen de los edificios vendidos desde existencias (o sus ventas y su coste)",
    "trading_sales": "Ventas de edificios que estaban en existencias",
    "trading_cost": "Coste de los edificios vendidos desde existencias",
    "company_ffo": "Resultado recurrente según la empresa",
    "ffo": "Beneficio sin tasaciones ni ventas",
    "ffo_per_share": "Beneficio sin tasaciones ni ventas, por acción",
    "ffo_calculated": "FFO, calculado",  # an owner's, under its multiples
    "ffo_tax_inside": "Impuesto sobre beneficios que queda dentro",
    "vs_epra": "Diferencia con el beneficio EPRA",
    "vs_epra_pct": "Diferencia con el beneficio EPRA, en porcentaje",
    "vs_company": "Diferencia con la cifra de la empresa",
    "vs_company_pct": "Diferencia con la cifra de la empresa, en porcentaje",
    "company_over_epra": "Lo que la empresa añade a su beneficio EPRA",
    "price_ffo": "Precio / beneficio sin tasaciones ni ventas",
    "payout_ffo": "Reparto / beneficio sin tasaciones ni ventas",
    # the figures of the averages, of the twelve months and of the prior period (latest.py, returns.py)
    "average_capital_employed": "Capital empleado medio",
    "average_equity_attrib": "Patrimonio medio atribuido a la dominante",
    "average_invested_capital": "Capital invertido medio",
    "ebit_ltm": "EBIT de los últimos doce meses", "ev_ebit_ltm": "VE / EBIT de los últimos doce meses",
    "eps_diluted_avg3": "BPA diluido medio de 3 años", "fcf_before_split": "FCF antes de la separación",
    "fcf_yield_ltm": "Rentabilidad del FCF de los últimos doce meses",
    "net_profit_ltm": "Beneficio neto de los últimos doce meses",
    "per_cap_ltm": "PER sobre la capitalización de los últimos doce meses",
    # the sum of the parts
    "part_adjusted": "Resultado ajustado", "parts_adjusted": "Resultado ajustado del resto",
    "part_debt": "Deuda financiera", "part_leases": "Arrendamientos", "part_net_debt": "Deuda neta",
    "part_liquid": "Depósitos y valores entre la liquidez",
    "part_liquid_outside": "Depósitos y valores entre la liquidez, fuera de las filiales",
    "part_equity": "Patrimonio de los propietarios", "part_minorities": "Minoritarios",
    "part_value": "Valor de la parte", "part_book": "Importe en libros de la parte",
    "part_debt_outside": "Deuda neta del resto", "part_minorities_outside": "Minoritarios del resto",
    "part_rest_profit": "Resultado del resto", "parts_value": "Valor de las partes",
    "parts_book": "Libros de las partes", "parts_cap": "Capitalización al cierre",
    "parts_sum": "Suma de las partes", "parts_debt_minorities": "Deuda neta y minoritarios",
    "parts_paid": "Lo que el precio paga por el resto", "parts_book_rest": "Libros del resto",
    "parts_times": "Veces el resultado del resto", "parts_discount": "Descuento o prima",
}


def name_es(name: str) -> str:
    """The Spanish name of a line or of a figure the engine derives; one it does not know comes
    back as it is (``test_every_figure_name_the_engine_writes_has_a_spanish_name`` names it)."""
    base, bracket, period = name.partition("[")  # ``capex[ltm]``, ``capex[quarter:current]``
    base = base.split("@")[0]
    if base.endswith("_eur") and base != "_eur":
        return f"{name_es(base[:-4])} en euros"
    if base.endswith("_prior"):
        return f"{name_es(base[:-6])} del periodo anterior"
    found = labels_es().get(base) or DERIVED_NAMES_ES.get(base) or measure_labels_es().get(base)
    if found and bracket and period.startswith("ltm]"):
        return f"{found} (últimos doce meses)"
    return found or base


def _family(code: str) -> Family | None:
    return next((f for f in FAMILIES if code.startswith(f.prefix)), None)


def explain(code: str) -> str | None:
    """The family sentence of a code, or ``None`` if the engine has no family for it."""
    found = _family(code)
    return found.family if found else None


POSSIBLE_SENTENCE = ("La empresa etiqueta {concept} con un concepto que el motor no lee: el FCF normalizado "
                     "de {year} puede incluir una plusvalía o un deterioro sin corregir.")


# The notes of `valor fetch` about the kind of a company (``realestate``).
KIND_NAMES_ES = {kind: spec.name_es for kind, spec in SPECS.items()}
KIND_CHANGED = ("El tipo de empresa que dan las cifras ha cambiado: antes {before} ({before_shares}), ahora "
                "{now} ({now_shares}).")
KIND_TAKEN = " Se toma el del informe nuevo."
KIND_UNDECIDED = "sin decidir"
KIND_CANDIDATE = ('El tipo de esta empresa está sin decidir: los inmuebles en alquiler son el {owned} del '
                  'activo y la promoción (existencias y negocios conjuntos), el {development}. Responde con '
                  '--kind-reason "…" y una de estas opciones: --kind property_owner --also none (solo '
                  'patrimonialista); --kind property_owner --also developer, o --kind developer --also '
                  'property_owner (las dos actividades); --kind general (empresa corriente).')
KIND_CANDIDATE_HOLDING = (
    'El tipo de esta empresa está sin decidir: sus participaciones son el {stakes} del activo, o pueden '
    'serlo. Responde con --kind-reason "…" y una de estas opciones: --kind holding (sociedad de cartera; '
    'todavía no se puede analizar) o --kind general (sus participaciones sirven a su propio negocio). Si es '
    'un fondo, no respondas: no se guarda nada y el análisis para.')
KIND_TOTALS = (" El informe da {how_many} totales de activo distintos ({totals}): las proporciones se "
               "calculan con el menor.")
KIND_EDGES = (Decimal(10), Decimal(50))  # the shares, in per cent, from which the rule says something


def percent_of_share(share: str) -> str:
    percent = Decimal(share) * 100
    shown = percent.quantize(Decimal("0.1"))
    if shown in KIND_EDGES and percent < shown:  # never up to an edge that was not reached
        shown = percent.quantize(Decimal("0.1"), rounding=ROUND_DOWN)
    return f"{shown} %".replace(".", ",")


def _kind_shares(evidence: Mapping[str, Any]) -> str:
    if "stakes" in evidence:
        return f"participaciones {percent_of_share(evidence['stakes'])} del activo"
    if "owned" not in evidence:
        return "sin cifras guardadas"
    owned, development = (percent_of_share(evidence[share]) for share in ("owned", "development"))
    return f"alquiler {owned} y promoción {development} del activo"


def kind_changed_sentence(before: str | None, before_evidence: Mapping[str, Any], now: str | None,
                          now_evidence: Mapping[str, Any]) -> str:
    """``None`` is a kind still to be answered: its note says how, and nothing is taken yet."""
    names = {None: KIND_UNDECIDED, **KIND_NAMES_ES}
    out = KIND_CHANGED.format(before=names[before], before_shares=_kind_shares(before_evidence),
                              now=names[now], now_shares=_kind_shares(now_evidence))
    return out if now is None else out + KIND_TAKEN


# a tag of another kind of company, small enough for a person's answer to let the company through
_SMALL_ACTIVITY = {
    "bank": ("los bancos", "una aseguradora"),
    "insurer": ("las aseguradoras", "una empresa general")}


_SMALL_BALANCE = {"bank": "5 % del activo", "insurer": "10 % del activo"}


def small_activity_sentence(kind: str, tags: list) -> str:
    """``tags`` are those of ``esef.scope.small_activity``: (concept, amount, unit, per cent of Assets)."""
    who, said = _SMALL_ACTIVITY[kind]
    of_what = {"assets": "del activo", "sales": "de las ventas"}
    listed = "; ".join(f"{concept} ({_spanish_amount(value)} {unit}, {str(share).replace('.', ',')} % "
                       f"{of_what[of]})" for concept, value, unit, share, of in tags)
    limits = {"assets": _SMALL_BALANCE[kind], "sales": "10 % de las ventas"}
    under = " o del ".join(limits[of] for of in limits if any(tag[4] == of for tag in tags))
    return (f"El informe etiqueta {listed}, que aquí solo etiquetan {who}. Cada una queda por debajo del "
            f"{under} y una persona ha dicho que la empresa es {said}: se sigue adelante.")


def _spanish_amount(value) -> str:
    """An amount in words of millions («10 millones», «2,5 millones»), or as it is under a million."""
    if value < 10**6:
        return f"{value:,.0f}".replace(",", ".")
    millions = f"{value / 10**6:,.1f}".removesuffix(".0")
    return millions.translate(str.maketrans(",.", ".,")) + " millones"


# a company of PDF reports alone whose latest annual balance sheet has no total of assets (stakes.unchecked)
KIND_UNCHECKED = ("No se ha podido comprobar si la empresa es sobre todo participaciones: su último balance "
                  "anual no tiene un total de activo reconocido.")


# a candidate bank or insurer, named by a person: no figure until everything is answered
KIND_CANDIDATE_FINANCIAL = ("Queda como candidata a {name}: hasta responder lo que falta no hay ninguna "
                            "cifra, tabla ni informe.")
KIND_PENDING = ("Candidata a {name}: no se calcula ninguna cifra hasta responder lo que falta: "
                "{missing}.")
# while the program has no check for the kind (``kinds.KIND_CHECKS``) there is nothing to answer
KIND_CANDIDATE_NOT_YET = ("Queda como candidata a {name}: esta versión todavía no analiza {plural}, así que "
                          "no hay ninguna cifra, tabla ni informe.")
KIND_PENDING_NOT_YET = ("Candidata a {name}: esta versión todavía no analiza {plural}, así que no se calcula "
                        "ninguna cifra.")
KIND_UNDO = " Si no es {one}, vuelve a descargarla indicando qué clase de empresa es."
ONE_OF_ES = {BANK: "un banco", INSURER: "una aseguradora"}


def _financial_sentence(kind: str, checked: str, not_yet: str, missing: Sequence[str] = ()) -> str:
    said = checked if kind in KIND_CHECKS else not_yet
    return (said.format(name=KIND_NAMES_ES[kind], plural=SPECS[kind].plural_es, missing="; ".join(missing))
            + KIND_UNDO.format(one=ONE_OF_ES[kind]))


def kind_pending_sentence(kind: str, missing: Sequence[str] = ()) -> str:
    return _financial_sentence(kind, KIND_PENDING, KIND_PENDING_NOT_YET, missing)


def kind_candidate_sentence(evidence: Mapping[str, Any], candidate: Mapping[str, Any] | None = None) -> str:
    if found := pending(candidate):
        return _financial_sentence(found, KIND_CANDIDATE_FINANCIAL, KIND_CANDIDATE_NOT_YET)
    if "stakes" in evidence:
        out = KIND_CANDIDATE_HOLDING.format(stakes=percent_of_share(evidence["stakes"]))
    else:
        out = KIND_CANDIDATE.format(owned=percent_of_share(evidence["owned"]),
                                    development=percent_of_share(evidence["development"]))
    if totals := evidence.get("two_totals_of_assets"):
        figures = [f"{Decimal(t):,.0f}".replace(",", ".") for t in totals]
        out += KIND_TOTALS.format(how_many="dos" if len(figures) == 2 else "varios",
                                  totals=f"{', '.join(figures[:-1])} y {figures[-1]}")
    return out


def judgement_sentence(code: str, year: int | None = None) -> str | None:
    """The full sentence of a note whose text names a concept or a year (the registry holds the static one),
    or ``None`` for a code that has no such text."""
    head, _, rest = code.partition(":")
    if head == "possible_untagged_adjustment" and rest:
        return POSSIBLE_SENTENCE.format(concept=rest, year=year if year is not None else "ese año")
    return None


_MISSING = re.compile(r"^(missing_input|input_not_meaningful):([^@(]+?)(?:@(\d{4}|interim))?(?:\((.*)\))?$",
                      re.S)
_HISTORY = (
    (re.compile(r"^needs_(\d+)_meaningful_years$"), "hacen falta al menos {0} años con significado"),
    (re.compile(r"^needs_(\d+)_meaningful_values$"), "hacen falta al menos {0} cifras con significado"),
    (re.compile(r"^needs_(\d+)_values$"), "hacen falta al menos {0} cifras"),
    (re.compile(r"^(\d+)_of_(\d+)_years$"), "hay {0} de los {1} años que se piden"),
    (re.compile(r"^\w+_window(\d+)$"), "la ventana pide {0} años y la historia guardada es más corta"),
)
_NON_CONTIGUOUS = re.compile(r"^non_contiguous_years:[^(]*\(([\d, ]*)\)$")
# the changes of ``valor.breaks``, as a footnote names them; a perimeter keeps its family sentence
STANDARDS = {
    "ifrs9": "NIIF 9, en el deterioro de los préstamos",
    "ifrs17": "NIIF 17, que sustituye a la NIIF 4 en los contratos de seguro y reexpresa el año anterior",
    "crr3": "las nuevas reglas de capital, en los activos ponderados por riesgo",
    "ifrs18": "NIIF 18, en la presentación de la cuenta de resultados",
    "solvency2_review": "la revisión de Solvencia II"}
_BREAK = re.compile(r"^accounting_break_(\w+):(\d{4})$")
_NO_OPENING = re.compile(r"^first_year_of_standard:(\d{4}):(\w+)$")  # the mean of two closing balances
_DENOMINATOR = re.compile(r"^denominator<=0:(\w+)$")
_COMPONENT_UNUSABLE = re.compile(r"^component_unusable:(\w+)$")
_FILING_MISSING = re.compile(r"^filing_missing:[^@]+@(\d{4})$")


# The lines of the accounts the report never prints, quotes or counts (``valor accounts`` keeps them), each
# with what is said when a figure needs it and it is missing. The tagged change in working capital has no
# proven sign, and would read against the figure of the metrics.
UNPRINTED_LINES = {"wc_change_tagged": "la cifra con la que se comprueba la variación del circulante"}


def _lines(raw: str) -> str:
    return " y ".join(UNPRINTED_LINES.get(part) or f"«{name_es(part)}»" for part in raw.split("+"))


def _standard_change(code: str) -> str | None:
    """One sentence for each change of standard, with the year it was adopted, whatever the figure and the
    year of the cell: one footnote in a table. ``None`` for any other code."""
    if found := _BREAK.match(code):
        break_id = found[1]
    elif found := _NO_OPENING.match(code):
        break_id = found[2]
    else:
        return None
    if break_id not in STANDARDS:  # a change of perimeter keeps its family sentence
        return None
    year = next(b.adopted_year for table in BREAKS.values() for b in table if b.id == break_id)
    return (f"en {year} cambia la norma contable ({STANDARDS[break_id]}): no se comparan ni se mezclan "
            "cifras de la norma anterior y de la nueva")


def cell_text(code: str, *, nested: bool = False, dated: bool = False,
              first_year: int | None = None) -> tuple[str, tuple[int, ...]]:
    """The footnote sentence of a code as a template with ``{years}`` where the code names years,
    and those years. Two cells whose templates are equal differ only in the year (C2). ``dated``: the
    sentence this one sits in already says the year, so this one leaves it out (one ``{years}`` each).
    ``first_year`` is the first stored year: a short-history year before it has no accounts at all
    («no hay cuentas de …»); from it on some lines are missing, and one sentence says so whatever the
    line (notes of different lines merge). Without it (the caller has no analysis at hand) the line is
    named, the sentence that is always true."""
    if match := _MISSING.match(code):
        kind, names, year, inner = match.groups()
        interim = year == "interim"  # the balance sheet after the last annual report (latest.py)
        years = (int(year),) if year and not interim and not dated else ()
        if kind == "input_not_meaningful":  # the inside already says it is not meaningful
            text, inner_years = cell_text(inner or "", nested=True, dated=dated or bool(years))
            return text + (" en {years}" if years else ""), years or inner_years
        if inner and _standard_change(inner):  # the figure is there: the change is why it is not used
            return _standard_change(inner), ()
        head = "falta " + _lines(names) + (" del balance intermedio" if interim else "")
        if not inner:
            return head + (" de {years}" if years else ""), years
        _, inner_years = cell_text(inner, nested=True)
        years = years or (() if dated else inner_years)  # the outer line says the year, else the inside's
        text, _ = cell_text(inner, nested=True, dated=dated or bool(years))
        return f"{head}{' de {years}' if years else ''}: {text}", years
    if code.startswith("no_average:"):  # the two balances are there: the mean is what cannot be done
        text, years = cell_text(code.partition(":")[2], nested=True, dated=dated)
        return f"no se puede hacer la media con el año anterior: {text}", years
    if said := _standard_change(code):
        return said, ()
    if code.startswith(docmarks.NOTE):  # doc_mark:<mark>:<the group's>:<measure>@<year>
        mark, proven, figure = code.removeprefix(docmarks.NOTE).split(":")
        measure, year = figure.split("@")
        label = measure_labels_es().get(measure) or name_es(measure)
        return f"«{label}» de {{years}}, {docmarks.said(mark, proven == '1')}", (int(year),)
    if code.startswith("part_of_subsidiary:"):  # the gap of the net debt of a subsidiary (metrics/parts.py)
        inner, _, name = code.partition(":")[2].partition("||")
        text, years = cell_text(inner, nested=True, dated=dated)
        return f"en la filial «{name}», {text}", years
    if code.startswith("insufficient_history:"):
        rest = code.split(":", 1)[1]
        for pattern, template in _HISTORY:
            if found := pattern.match(rest):
                return template.format(*found.groups()), ()
        if found := re.match(r"^(\w+)@(\d{4})$", rest):
            if dated:
                return "la historia guardada es más corta", ()
            if first_year is not None:
                said = ("no hay cuentas de" if int(found[2]) < first_year
                        else "no están guardadas todas las líneas de")
                return f"{said} {{years}}: la historia guardada es más corta", (int(found[2]),)
            return (f"no hay «{name_es(found[1])}» de {{years}}: la historia guardada es más corta",
                    (int(found[2]),))
    if found := _NON_CONTIGUOUS.match(code):
        holes = found[1].replace(" ", "").replace(",", ", ")
        return f"faltan años en mitad de la ventana: {holes}", ()
    if code.startswith("ffo_minorities_in_parent:"):
        share = percent_of_share(code.split(":", 1)[1])
        return (f"los socios minoritarios tienen el {share} del patrimonio, no más del 5 %: todo el ajuste "
                "se carga a la matriz"), ()
    if code.startswith("dividends_paid_differ_from_tag:"):  # :<of the report>:<of the tags>:<currency>
        return _dividends_apart(*code.split(":")[1:]), ()
    if code.startswith(("insurance_record_against_tag:", "insurance_record_over_tag:")):
        return _record_apart(*code.split(":")), ()
    if found := _DENOMINATOR.match(code):
        what = name_es(found[1])
        subject = f"el {what}" if what.startswith("VE ") else f"«{what}»"
        return f"no significativa: {subject} es cero o negativo", ()
    if found := _COMPONENT_UNUSABLE.match(code):
        return f"«{name_es(found[1])}» está en el informe, pero sin un valor que se pueda usar", ()
    if found := _FILING_MISSING.match(code):  # the engine writes filing_missing:<line>@<year> (calc.py)
        if dated:
            return "falta el informe de ese año en mitad de la serie", ()
        return "falta el informe de {years} en mitad de la serie", (int(found[1]),)
    family = _family(code)
    if family is None:
        return UNTRANSLATED.format(code=code), ()
    return (family.nested if nested and family.nested else family.cell), ()


def _dividends_apart(copied: str, tagged: str, currency: str) -> str:
    from valor.report import spanish  # it imports this module

    said = [f"{spanish(Decimal(amount) / 1_000_000, 1)} M {currency}" for amount in (copied, tagged)]
    return (f"el dividendo copiado del informe ({said[0]}) no coincide con el de las cuentas electrónicas "
            f"({said[1]})")


def _record_apart(kind: str, line: str, tagged: str, recorded: str, currency: str) -> str:
    """``metrics/insurer.py``: a recorded line of the insurance account beside the tag of the filing."""
    from valor.report import spanish  # it imports this module

    def said(amount: str) -> str:
        return f"{spanish(Decimal(amount) / 1_000_000, 1)} M {currency}".rstrip()

    name = name_es(line)
    if kind == "insurance_record_over_tag":
        return (f"«{name}»: se usa la cifra copiada del informe ({said(recorded)}); la de las cuentas "
                f"electrónicas es otra ({said(tagged)})")
    if recorded == "absent":
        return (f"«{name}»: se anotó que no hay y las cuentas electrónicas traen {said(tagged)}: se "
                "contradicen, no se toma ninguna")
    return (f"«{name}»: la cifra copiada del informe ({said(recorded)}) y la de las cuentas electrónicas "
            f"({said(tagged)}) se contradicen: no se toma ninguna")


def cell_sentence(code: str) -> str:
    text, years = cell_text(code)
    return text.replace("{years}", year_ranges(years))


_GRAHAM_CHECKS = {
    "current_ratio>=2": ("el ratio corriente es inferior a 2",
                         "no se puede comprobar que el ratio corriente llegue a 2"),
    "long_term_debt<=net_current_assets": (
        "la deuda a largo plazo supera el activo corriente neto",
        "no se puede comprobar que la deuda a largo plazo no supere el activo corriente neto"),
}
_UNTAGGED = re.compile(r"^(\w+)_not_tagged:\[([\d, ]*)\]$")
_GRAHAM_NAMES = {"dividends": "los dividendos"}


def _years_of(raw: str) -> str:
    return year_ranges([int(y) for y in re.findall(r"\d{4}", raw)])


def _graham_part(part: str) -> str:
    if part.startswith("fails:"):
        return "; ".join(_GRAHAM_CHECKS[c][0] if c in _GRAHAM_CHECKS else cell_sentence(c)
                         for c in part[6:].split(","))
    if part.startswith("cannot_check:"):
        return "; ".join(_GRAHAM_CHECKS[c][1] if c in _GRAHAM_CHECKS else cell_sentence(c)
                         for c in part[13:].split(","))
    if part.startswith("fails_in:"):
        return f"no cumple en {_years_of(part)}"
    if part.startswith("no_figure_in:"):
        return f"sin cifra en {_years_of(part)}"
    if found := _UNTAGGED.match(part):
        return f"la empresa no etiqueta {_GRAHAM_NAMES.get(found[1], found[1])} en {_years_of(part)}"
    if part.startswith("no_figure:"):
        return f"sin cifra: {cell_sentence(part[10:])}"
    if part == "start_eps_not_positive":
        return "el BPA medio inicial no es positivo"
    if part.startswith("per_x_pb="):
        return f"PER por precio / valor contable: {part[9:]}"
    return cell_sentence(part)


_GRAHAM_HEAD = re.compile(r"(?:fails_in|no_figure_in|no_figure|insufficient_history|fails|cannot_check"
                          r"|\w+_not_tagged):|start_eps_not_positive$|per_x_pb=")
_CHECK_LISTS = ("fails:", "cannot_check:")


def _graham_parts(why: str) -> list[str]:
    """The parts of a reason of Graham. The head of a list of checks (``fails:``, ``cannot_check:``) owns
    every piece up to the next head: ``fails:current_ratio>=2,long_term_debt<=net_current_assets`` is one."""
    parts: list[str] = []
    for piece in re.split(r",(?=[a-z])", why):
        if parts and parts[-1].startswith(_CHECK_LISTS) and not _GRAHAM_HEAD.match(piece):
            parts[-1] += "," + piece
        elif piece:
            parts.append(piece)
    return parts


def explain_graham(why: str) -> str:
    """The reason of a criterion of Graham, which is a list of parts separated by commas
    (``insufficient_history:7_of_10_years,fails_in:[2019, 2020]``), as a sentence."""
    return "; ".join(_graham_part(part) for part in _graham_parts(why))
