# Revisión Task 3 (lector xBRL-JSON) — worktree /home/user/rv-t3

## Veredicto: APROBADA (con 3 observaciones menores, ninguna bloqueante)

Verificado por mí: `src/valor/esef/report.py`, `tests/esef_support.py`, `tests/test_esef_report.py` son byte a byte idénticos a los bloques del plan (Task 3, paso 3 y paso 1), y las 10 filas `p5-3` de `tools/mutations.toml` coinciden con las del plan. Sin desviaciones que declarar. La lógica cumple la tarea: fin exclusivo -> inclusivo, ventana 300–400 días, etiqueta de año fiscal (ene–mar = año-1), `filed = fiscal_end`, repetidos como `Decimal` (iguales se funden, distintos se guardan y cuentan en `conflicting`), nulos contados, hechos dimensionales y de otras entidades fuera, prefijos y eje/miembro `Separate` leídos por espacio de nombres, unidades por espacio de nombres.

## Hallazgos

1. **Baja** — `report.py:143-145, 155, 90-109` — Robustez ante JSON mal formado: excepciones que no son `ReportError`. Evidencia (ejecutado): `"dimensions": [1]` o `null` -> `AttributeError: ... has no attribute 'get'` (línea 144, el `Counter` de entidades); `namespaces` con valores no cadena (`{"ifrs-full": 5}` o `null`) -> `AttributeError: 'int' object has no attribute 'rstrip'` (línea 97, fuera del `try`); periodo `"0001-01-01T00:00:00"` -> `OverflowError` (línea 82-87, `_day(...) - timedelta` no capturado en el `except ValueError` de línea 163 ni en 182). Un informe corrupto de filings.xbrl.org tumbaría el run en vez de quedar como `not_xbrl_json`/`unreadable`. Arreglo: en el bucle usar `dims = item.get("dimensions"); if not isinstance(dims, dict): continue` (y lo mismo en el `Counter`), validar `isinstance(uri, str)` en `_prefix_map` (o meterlo en el `try` inicial convirtiendo a `not_xbrl_json`), y capturar `(ValueError, OverflowError)` en ambos `try` de periodo. Prueba: añadir esos tres cuerpos a la parametrización de `test_a_body_that_is_not_xbrl_json_is_a_report_error`.

2. **Baja** — `report.py:156, 185` — `"unit": null` (JSON null) cuenta como hecho numérico: `"unit" in dims` es verdadero y `_unit(str(None))` produce la unidad `"None"` (comprobado: se lee el hecho con unidad `None`). Un hecho de texto con `unit: null` entraría como línea. Arreglo: `if dims.get("unit") is None: continue`.

3. **Informativa** — `report.py:153,161-162,190` — `fiscal_end` toma el máximo de periodos de 300–400 días de *cualquier* hecho numérico, incluidos dimensionales; un hecho dimensional con un periodo anual futuro (p. ej. compromisos del ejercicio siguiente) adelantaría el fin y reetiquetaría todo el informe. Es decisión del plan (decisión 3), sin caso real conocido; la Task 21 lo cubre indirectamente. No pedido cambio; solo vigilar. Además `decimals`/`precision` no se leen (RawFact no los tiene; el plan no los pide), así que 1000 (decimals -6) y 1000.4 se guardarían como conflicto: aceptable por diseño. Los límites 299/300 y 400/401 días no tienen prueba de frontera exacta (los mutantes `FLOOR=1` y sin techo sí se matan).

## Sobre las mutaciones p5-3
Las 10 filas son significativas: cada una ataca una decisión distinta (fin exclusivo, etiqueta, suelo de 300, nulos, dimensionales, kind, prefijo estándar de extensión, unidad por espacio de nombres, techo de 400, eje separado por espacio de nombres) y las pruebas las matan por aserción (no por error). No hay mutación del `has_balance`/`Assets` ni de la fusión de repetidos como `Decimal` ni de `filed = fiscal_end`; carencia menor, no bloqueante (las pruebas sí las verifican por aserción directa).

## Cifras de la puerta (vistas por mí en /home/user/rv-t3, PYTHONPATH=src, temp /home/user/tmp-rv3)
- `pytest tests/test_esef_report.py`: 21 passed in 0.11s (14 funciones, con parametrizaciones).
- `ruff check -q --extend-exclude .handoff .`: sin salida, exit 0.
- `tools/mutate.py --task p5-3`: 10 KILLED (assertion), "KILLS by assertion 10, by error 0, unknown 0".
- Comprobación de `old` único: 1894 filas, 0 incorrectas (cada `old` aparece exactamente una vez en su fichero).
- `git status --short`: limpio (0 líneas). Temp root borrado. Suite completa omitida por encargo.
