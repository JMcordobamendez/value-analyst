# Plan 5: segunda revisión de las enmiendas (rama feat/plan5-plan, cabeza 3f4476f, base 2713d3c)

## Veredicto: APROBADO

Todas las enmiendas del fallo `ruling-reviews.md` están en el plan, son correctas y sus pruebas nuevas matan el defecto original. No encontré bloqueantes ni importantes, y tampoco regresiones: las anclas, el mapa de paralelismo y las pruebas no se han debilitado. Solo hay 4 observaciones menores, ninguna obliga a reabrir el plan.

Cifras: 20 de 20 tareas aplicadas con el aplicador estricto (0 anclas rotas), 121 filas `p5-*` todas KILLED, `ruff` limpio, suite entera **5251 passed, 34 skipped, 0 failed**.

## Tabla de puntos del fallo

| Punto | Estado | Evidencia |
|---|---|---|
| A1 `fiscal_end` acota a 300-400 días | OK | `ANNUAL_CEIL_DAYS = 400` en `esef/report.py:46`, usado en la línea 161. `test_the_fiscal_end_ignores_periods_of_several_years` mete un hecho dimensional de tres años que acaba en 2027; sin el techo ganaría ese fin. Fila de mutación que quita el techo: KILLED (p5-3: 10 asertos, 0 errores). |
| A2 Task 2: guardia `own` de `note_only` y de `_other_units` | OK | `test_a_year_without_its_own_report_is_no_filing_for_year_never_note_only_or_another_currency` (un 2023 sin informe propio, con un comparativo en GBP en el informe de 2024). Dos filas, una por guardia (`if own and line.id in note_only` y `... if own else []`); p5-2: 6 aserto + 1 error, todas KILLED. |
| A3 Task 4: desempate por `date_added` | OK | Los gemelos de jurisdicción GB/NL tienen fechas al revés del orden de `filing_id` (GB subido el 03-02, NL el 03-01). Se afirma que gana GB. La fila que quita `date_added` de la clave de orden muere; p5-4: 10 aserto + 1 error, todas KILLED. |
| A4 eje separado por espacio de nombres | OK | `_concept(axis, names) == SEPARATE_AXIS`. `test_the_separate_member_is_read_by_namespace_whatever_the_prefix` enlaza el prefijo `ifrs` (no `ifrs-full`) al espacio de nombres IFRS. La fila que vuelve a la comparación literal muere. El límite de la heurística está en la Task 3 (comentario del código), en Review Focus 5, en 0010, en "deja fuera" (línea 9185) y en Task 21 paso 2, que lo comprueba con `reports` y `restated` en los tres reales. |
| B1 mapa de paralelismo | OK | Línea 115: "5, 6, 7 y 10 necesitan 1-4 ya aplicadas; entre sí son independientes" y "11 tras A, B, C, D y E"; la 11 "necesita 1, 3, 4, 5, 6, 7, 8 y 10". La Task 11 usa `seed_gleif`/`isin_items` de la Task 6, así que la dependencia es real. Ver observación 1. |
| B2 un segundo `fetch` no destruye datos | OK | Ejecuté el escenario (ver abajo). En el código: `ticker = ticker or before.ticker`, `isin = isin or before.isin` y `sources` conservado, con una fila de mutación por cada uno (p5-11, KILLED). En la CLI, `fetch <ticker guardado de una empresa ESEF>` resuelve a `lei:` (p5-14, `if len(esef) == 1`, KILLED). `SKILL.md` ya dice "after that, fetch it again by its LEI or by the `--ticker` it was first given ... are kept", con `test_the_skill_says_how_an_esef_company_is_fetched_again` y fila p5-19 (la que cambia "never fetch it by a ticker"). |
| B3 Task 21 paso 3 | OK | `rm -rf /tmp/esef-check && mkdir -p /tmp/esef-check && cp -r .../INDITEX/cache /tmp/esef-check/cache`; el `cache` queda en `VALOR_DATA_DIR/cache`, que es donde lo lee la CLI (mismo diseño que `tmp_path/data/cache` de las pruebas). Con `HOME=$(mktemp -d)`; las otras dos se copian con `cp -r .../DEO/cache/. /tmp/esef-check/cache/`. |
| B4 consecuencia de `note_only` medida | OK | Task 18: `MEASURED` y `test_the_metrics_a_note_only_line_leaves_unknown_are_measured` (3 passed, 34 skipped sin datos). Task 21 paso 2 la corre con `-s ... -k measured`; el paso 6 la copia a "What the note-only lines leave unknown" de 0010 (existe esa sección en el plan). Fila en "deja fuera" que remite al Plan 6. |
| Marzo vs 20-F (Task 13) | OK | `_relabel` empareja por fin de ejercicio real. `test_the_years_are_paired_by_their_period_end_not_by_their_label` usa un ejercicio a marzo (ESEF 2023 contra SEC 2024, ambos 2024-03-31). Dos filas (`_relabel` y el desplazamiento), KILLED. |
| `IFRS_MODIFIED` | OK | Más formas ("not to restate", "prior periods ..." etc.) con casos verdaderos y falsos; filas en p5-9, KILLED. |
| Textos de `IFRS_READ` | OK | Fila que cambia el texto de `modified_retrospective`, KILLED. |
| Marca J en los fallbacks más estrechos | OK | Decisión 2 de la Task 1 lo dice y una fila del mapa (ingresos NIIF 15 sin J) muere. |
| Búsqueda por nombre | OK | Palabras en cualquier orden (`all(w in e.name.casefold() ...)`) y `%`/`_` escapados; dos filas en p5-4, KILLED. |
| `--terms` | OK | `test_terms_left_empty_or_as_the_placeholder_are_refused` con 3 casos (vacío, espacios, el literal); no se hace ninguna petición y no se crea el directorio. Fila KILLED. Ver observación 3. |
| Contacto de la SEC en un `fetch` ESEF | OK | `build_context(config, sec=...)` y `_sec_ready` solo con `--sec`. `test_an_esef_fetch_without_a_20f_does_not_need_the_sec_contact` sin `VALOR_SEC_USER_AGENT` ni `VALOR_OFFLINE`: pasa. Dos filas, KILLED. |
| Task 18 | OK | NIIF 16 con `in`; el lector de `SOURCES.md` acepta comas de miles; una fila ilegible es error (`3 passed, 34 skipped`). |
| Task 21 sin 20-F | OK | Decisión 1: se para si UL o DEO no tienen 20-F con años desde 2019 en `companyfacts`. |
| `capture_esef.py` temp + swap | OK | Escribe en `stage` y hace el cambio; dos pruebas (fallo al escribir, fallo al intercambiar) y 4 filas (p5-17), KILLED. |
| Task 21 paso 1 sin ruta fija | OK | Queda `git pull && pip install`; sin `cd ~/...`. |
| Pluxee/Sodexo en código | OK | `grep -ri 'pluxee\|sodexo'` sobre `src`, `tests`, `tools` y `0010`: sin resultados. Solo queda el README:168 ("Plan 7: ... Pluxee as the final test"), que ya estaba en la base 2713d3c (README:155). |
| No enmendados | OK | `error_count` documentado como informativo (Task 4 y "deja fuera"); falso positivo financiero, mixto us-gaap/ifrs-full y resumen obsoleto en "deja fuera". El resumen se recalcula en un `fetch` ESEF sin `--sec` (probado: fila `kept = {**kept, "summary": summary}` KILLED). |

## Observaciones nuevas (todas menores, sin enmienda obligatoria)

1. Baja, Task 11, cabecera "Consumes": no nombra la Task 6, aunque la dependencia sí está en el mapa (línea 115) y en el texto de "necesita". Enmienda opcional: añadir "`seed_gleif`/`isin_items` (Task 6)" en el "Consumes" de la Task 11.
2. Baja, comportamiento (no es una regresión de las enmiendas): tras `fetch <LEI> --sec EJM`, el ticker `EJM` pertenece a la vez a `lei:` y a `sec:`. Entonces `valor metrics EJM` y `valor accounts EJM` salen con `error: ambiguous` (código 2), con el mensaje "use a company id". Sin `--sec` no pasa. El mensaje es limpio y da los dos candidatos, y `fetch EJM` sí resuelve a `lei:`. Convendría que la skill (o la Task 14) lo dijera, y que `SKILL.md` línea 193 usara el LEI.
3. Muy baja, Task 17: `--terms` rechaza cualquier texto que contenga `<` o `>`, aunque sea legítimo (por ejemplo "<10 años"). Solo obliga a reformular. La Task 21 ya lo avisa.
4. Muy baja: la cabecera de la Task 19 dice "1 funciones de prueba nuevas" y en rojo fallan 2 (la nueva y otra ya existente que cambia con el contrato). Cosmético.

## Lo que comprobé

- Clon limpio de `/home/user/value-analyst` en `/home/user/tmp-rerev/work`, en `2713d3c`. El aplicador es estricto: "En..., sustituye..." exige que el ancla aparezca exactamente una vez, "Fichero..." exige que no exista y "Añade al final" deja una línea en blanco. Apliqué las Tasks 1 a 20 en orden, una confirmación local por tarea: **0 anclas rotas** (175 operaciones en total; por tarea son 7, 12, 5, 5, 3, 4, 4, 7, 23, 11, 4, 19, 3, 29, 5, 13, 4, 2, 12 y 3).
- Rojo antes / verde después en cada tarea (el rojo de 13 de ellas (1 a 9, 11, 13, 16 y 17) es error de importación en la recolección; el de las 10, 12, 14, 15 y 19 son fallos de aserto; la 18 y la 20 no tienen rojo):
  T1 2 errors -> 18 passed; T2 1 error -> 8; T3 1 error -> 21; T4 1 error -> 25; T5 1 error -> 6; T6 1 error -> 7; T7 1 error -> 7; T8 1 error -> 14; T9 1 error -> 30; T10 6 failed -> 39; T11 1 error -> 13; T12 3 failed -> 184; T13 1 error -> 8; T14 18 failed -> 199; T15 2 failed -> 7; T16 1 error -> 26; T17 1 error -> 12; T18 `3 passed, 34 skipped` (antes y después); T19 2 failed -> 25; T20 sin pruebas.
- `ruff check -q --extend-exclude .handoff .` tras cada tarea y al final: sin salida (rc 0).
- `tools/mutate.py --task p5-N` para las 18 tareas con filas (1 a 17 y 19), sobre el árbol final: **0 SURVIVED y 0 BROKEN**. Asertos+errores muertos por tarea: 1: 6+0, 2: 6+1, 3: 10+0, 4: 10+1, 5: 5+0, 6: 3+2, 7: 3+0, 8: 4+0, 9: 10+0, 10: 2+2, 11: 7+2, 12: 5+0, 13: 6+0, 14: 13+1, 15: 4+0, 16: 5+0, 17: 7+1, 19: 5+0. Total **121 filas** (6, 7, 10, 11, 5, 5, 3, 4, 10, 4, 9, 5, 6, 14, 4, 5, 8 y 5), igual que dice el planificador. Cada `old` aparece una sola vez en su fichero en el árbol final (0 fallos). `git status` limpio tras mutar.
- Suite entera sobre una copia del árbol final (`VALOR_REQUIRE_GOLDEN=1 pytest -q -p no:cacheprovider`): **5251 passed, 34 skipped, 0 failed, en 459,24 s**. Coincide con lo que dice el planificador (5251 y 34; 5285 recogidas).
- Escenario de B2 ejecutado con `main()` sobre `seed_esef_world`, `seed_gleif`, `seed_tickers` y `seed_20f` (sin red):
  - Sin 20-F: `fetch <LEI> --ticker EJM`, `metrics EJM` rc 0 con `ticker: EJM`; después `fetch <LEI>` sin opciones, y la fila sigue con ticker `EJM`; `metrics EJM` rc 0, `fetch EJM` rc 0 (resuelve a `lei:`), `accounts EJM` rc 0. En el reproductor del revisor B esto devolvía `ticker: null` y `not_fetched`.
  - Con 20-F e ISIN: `fetch <LEI> --ticker EJM --sec EJM --isin ES0000EJEMP5`; el segundo `fetch <LEI>` conserva ticker, ISIN, nombre y `detail.sources` (con `cross_check.company_id = sec:0000888888` y su `summary`), y avisa en `notes`: "the cross-check sec:0000888888 of the last fetch is kept as it was stored: `--sec` fetches its 20-F again".
  - Con el enlace hecho, `metrics EJM` y `accounts EJM` salen `ambiguous` (observación 2); `metrics <LEI>` va bien.
- Lo que no comprobé: la Task 21 (necesita red) y no volví a escribir la prueba de cada defecto en rojo contra una cabeza intermedia; la prueba de que cada test nuevo detecta su defecto la dan las filas de mutación (cada mutante reproduce el defecto original y muere).
- No toqué `/home/user/value-analyst`; todo se hizo en `/home/user/tmp-rerev`.
