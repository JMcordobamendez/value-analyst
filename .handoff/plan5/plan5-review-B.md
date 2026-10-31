# Revisión B del plan 5 (Tasks 11 a 21, cierre y mapa de paralelismo)

Plan: `docs/superpowers/plans/2026-10-31-value-analyst-plan5-esef.md` (rama `feat/plan5-plan`, cabeza `6f576ec`, base `2713d3c`).
Árbol de trabajo: `/home/user/tmp-revB/work` (clon de `/home/user/value-analyst`, desacoplado en `2713d3c`). No toqué el repositorio original.

## Veredicto: APROBADO CON CAMBIOS

La mecánica es sólida. Apliqué las Tasks 1 a 20 literalmente con un aplicador estricto que escribí yo (un ancla que no aparece exactamente una vez es un error), una confirmación local por tarea. Todas las anclas casaron. En cada tarea 11 a 19 las pruebas nuevas fallaron antes del código y pasaron después, `ruff` salió limpio, y las 94 filas `p5-1` a `p5-19` encuentran su `old` una sola vez y mueren. La suite entera da 5225 passed + 31 skipped = 5256, que coincide con la cifra del plan. El diseño sigue la spec en lo esencial.

Hay cuatro cambios importantes antes de ejecutar: un prerrequisito que falta en el mapa de paralelismo, un `fetch` repetido que borra datos de la empresa, un comando erróneo en la Task 21, y una consecuencia de producto que el plan no dice. El resto son menores. No hay bloqueantes.

Recuento de hallazgos: 0 bloqueantes, 4 importantes, 7 menores.

---

## Hallazgos

### 1. [importante] El mapa de paralelismo omite que la Task 11 necesita la Task 6
- Líneas del plan: 115 («11 necesita 1, 3, 4, 5, 7, 8 y 10»; «**11** tras A, C, D y E») y 4445-4560 (el ancla de Task 11 en `tests/esef_support.py`).
- Problema: el primer «En `tests/esef_support.py`, sustituye» de la Task 11 ancla en `return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}} for isin in isins]`, que añade la Task 6 (GLEIF). Quien siga el mapa y haga la 11 tras A, C, D y E sin la B (Task 6) obtiene un error de ancla.
- Evidencia: partí de una copia con 1 a 4 más 5, 7, 8 y 10, sin la 6, y apliqué la 11:
  `T11 ANCHOR 0x in tests/esef_support.py line 4573: '    return [{"type": "isins", "attributes": {"lei": LEI, "isin": isin}'`.
- Lo demás del mapa lo comprobé empíricamente. Sobre una copia con 1 a 4 apliqué cada una de 5, 6, 7, 10, 13, 15 y 8, por separado, y sus pruebas pasan (6, 7, 7, 39, 7, 7 y 14 passed). Sobre 1 a 4 más 6, 8 y 9 apliqué 12 y 13 sin la 5, la 7, la 10 ni la 11, y pasan (199 passed). Los grupos paralelos A a G son seguros en código; lo único que se une a mano son las filas añadidas al final de `tools/mutations.toml`, y `esef_support.py` solo lo comparten la 6 (en el grupo) y las posteriores en cadena.
- Enmienda: en la línea 115 y en la cabecera de la Task 11 («Consumes»), añadir la Task 6: «11 necesita 1, 3, 4, 5, 6, 7, 8 y 10; **11** tras A, B, C, D y E». En el mapa final: «**11** tras A, B, C, D, E».

### 2. [importante] Repetir `valor fetch <LEI>` borra el ticker, el ISIN y el enlace con el 20-F, y la skill manda repetir el `fetch` con `<TICKER>`
- Líneas: Task 11 (`esef/pipeline.py`, `_store_run`, el segundo `upsert_company`), Task 14 (`_fetch_esef`, `cmd_fetch`), Task 19 (`SKILL.md`, que deja sin tocar «then `valor fetch <TICKER>` again», líneas 118 y 131 del `SKILL.md` resultante).
- Problema: `_store_run` vuelve a escribir la empresa con `ticker=ticker, isin=isin` (los argumentos de esa llamada) y un `detail` nuevo sin `sources`. `upsert_company` sustituye todas las columnas y el `detail`. Un `valor fetch <LEI>` sin `--ticker`, `--isin` ni `--sec` deja a la empresa sin ticker, sin ISIN y, según el código, sin el enlace al 20-F (`detail.sources`), con la fila `sec:<CIK>` huérfana.
  La skill (pasos 3 y 4) manda tras cada `override` o `basis-reading remove` «`valor fetch <TICKER>` again». Para una empresa ESEF eso no sirve: `fetch` no acepta tickers de empresas ESEF (los trataría como SEC, con riesgo de resolver otra empresa) y la forma correcta exige repetir `--ticker`, `--isin` y `--sec`. El plan no lo dice en ningún sitio.
- Evidencia (ejecutado, con la empresa inventada de `seed_esef_world`):
  `valor fetch 529900EJEMPLOIND0044 --ticker EJM` y `valor accounts EJM` salen con `"ticker": "EJM"`. Después `valor fetch 529900EJEMPLOIND0044` (sin `--ticker`) y `valor accounts 529900EJEMPLOIND0044` salen con `"ticker": null`, y `valor metrics EJM` da `{"error": "not_fetched", "message": "'EJM' has not been fetched yet: run `valor fetch EJM`"}`.
  La pérdida del enlace `sources` la deduzco de leer el código (`_store_run` arma el `detail` sin esa clave); no la ejecuté porque exige sembrar un 20-F.
- Enmienda:
  1. En `fetch_esef`, antes del primer `upsert_company`, leer la fila previa (`store.company(company_id)`) y, cuando el argumento llegue vacío, conservar `ticker`, `isin` y `detail["sources"]` anteriores. Mientras exista el enlace, avisarlo en `notes` si la fila `sec:` ya no se contrasta.
  2. Prueba nueva en `tests/test_esef_pipeline.py`: `fetch` con `--ticker` y luego sin él conserva el ticker; con enlace `sources`, un segundo `fetch_esef` sin `--sec` no lo borra. Fila de mutación que lo mate.
  3. En la Task 19, reescribir los dos «then `valor fetch <TICKER>` again» de `SKILL.md` para empresas ESEF: «`valor fetch <LEI> --ticker <T> [--sec <S>]` con las mismas opciones», o decir que el motor las conserva (con la enmienda 1).
  4. Subsidiario (menor, Task 14, `_fetch_esef`): se guarda la empresa ESEF antes de pedir la SEC. Si `--sec` falla, la ESEF queda guardada sin enlace y el usuario recibe el error del lado SEC. Decirlo en `notes`, o que la lectura del 20-F vaya antes de escribir el enlace.

### 3. [importante] Task 21, paso 3: el `cp -r` coloca la caché en el sitio equivocado y el `fetch` falla
- Línea del plan: 8366+ (paso 3 de la Task 21), la orden `VALOR_DATA_DIR=/tmp/esef-check VALOR_OFFLINE=1 sh -c 'cp -r tests/golden/esef/INDITEX/cache /tmp/esef-check/ && ... valor fetch ...'`.
- Problema: el paso añade «borrando antes `/tmp/esef-check`». Con el directorio inexistente, `cp -r <dir> /tmp/esef-check/` crea `/tmp/esef-check` como copia de `cache` (los ficheros caen en la raíz del directorio de datos), pero el motor lee `data_dir/cache`. El `fetch` sin red falla.
- Evidencia: con una caché sembrada por `seed_esef_world` y la orden literal sustituyendo rutas, `valor fetch 529900EJEMPLOIND0044` dio
  `{"error": "fetch", "message": "https://filings.xbrl.org/api/entities/529900EJEMPLOIND0044/filings?sort=-period_end&page%5Bsize%5D=100"}`
  y `ls` del directorio de datos mostró los `.body`/`.meta.json` en la raíz. Con `mkdir -p <datos> && cp -r <origen> <datos>/cache` funcionó: `valor fetch` y `valor accounts <LEI> --years 2 --table` salieron bien.
- Enmienda: sustituir la orden por `rm -rf /tmp/esef-check && mkdir -p /tmp/esef-check && cp -r tests/golden/esef/INDITEX/cache /tmp/esef-check/cache && VALOR_DATA_DIR=/tmp/esef-check VALOR_OFFLINE=1 .venv/bin/valor fetch <LEI> && ... accounts ...` (mejor aún, una variable `D` en una sola línea). Añadir que los comandos usan `HOME` limpio o la config no se lee: el plan promete que ninguna tarea abre la configuración real y `valor` la lee si existe.

### 4. [importante] Con `dep_ppe` en `note_only`, el FCF y toda su familia salen sin valor en casi cualquier informe ESEF, y el plan no lo anuncia ni lo mide
- Líneas: 12-16 (Review Focus 1), Task 1 (`note_only = ["dep_ppe", "dep_rou", ..., "lease_interest", ...]`), Task 15 y Task 21.
- Problema: la spec fija el suelo del capex de mantenimiento en 0,5 × depreciación del PP&E, y el FCF se calcula sobre el capex de mantenimiento. La tabla IFRS declara `dep_ppe` y `lease_interest` `note_only` («solo en las notas»). Un informe ESEF que no etiquete la depreciación del PP&E en la cara de los estados deja: capex de mantenimiento, FCF, FCF antes de arrendamientos, FCF menos SBC y conversión de caja sin valor; y `ebit_without_leases` (con `lease_interest` `note_only`) también. Es la conducta honesta que pide la spec («I don't know»). Pero el plan no dice que probablemente es el caso de la mayoría de los emisores reales, y la Task 21 no pide medirlo.
- Evidencia: sobre la empresa inventada (que no etiqueta esas líneas), `valor metrics EJM --years 2` da para 2025:
  `/cash/maintenance_capex/2025 missing ... missing_input:dep_ppe@2025(note_only)`;
  `/cash/fcf/2025 missing ... missing_input:dep_ppe@2025(note_only)` (igual `fcf_before_leases`, `fcf_minus_sbc`, `cash_conversion`);
  `/solidity/ebit_without_leases/2025 missing ... missing_input:lease_interest@2025(note_only)`;
  mientras `fcf_simple` sí sale (20.000.000, con `assumed_zero:capex_intangibles`).
  No sé cómo etiquetan Inditex, Diageo y Unilever: es lo que debe medir la Task 21.
- Enmienda:
  1. En la Task 21, paso 3, exigir que la decisión 0010 («Frozen data») liste, por empresa y ejercicio, cuáles de `maintenance_capex`, `fcf`, `ebit_without_leases`, `roic_with_leases`, `interest_cover` salen con valor y cuáles con `note_only`.
  2. En la Task 18, una prueba dorada que fije eso (aunque sea «sale con valor o con `note_only`», nunca con otro motivo).
  3. En «Lo que este plan deja fuera», una fila: «El FCF de un emisor ESEF que no etiqueta la depreciación del PP&E queda sin valor hasta el Plan 6; decidir con Josemi si hace falta un suelo con J desde la D&A total, que cambiaría la spec».

### 5. [menor] Task 21 y Task 17: `--terms` es texto libre sin validar; la parada por licencia depende de que alguien la lea
- Líneas: 8366+ (paso 1) y Task 17 (`tools/capture_esef.py`, argumento `--terms`).
- Problema: la orden de la Task 21 trae `TERMS="filings.xbrl.org: <lo que dicen sus términos hoy>; GLEIF: <lo que dicen hoy>"`; si se ejecuta tal cual, la herramienta acepta el marcador y lo escribe en `CAPTURED.txt` como «términos tal como se leyeron». La herramienta solo exige que la opción exista.
- Enmienda: que `capture_esef.py` rechace un `--terms` de menos de ~60 caracteres o que contenga `<`/`>`, y que registre el día. Añadir al paso 1 una casilla explícita: «si no permiten guardar extractos para pruebas en un repositorio privado, parar y avisar» como paso previo a la primera orden, no solo en la decisión 3 de la cabecera. Prueba nueva en `tests/test_capture_esef.py` y fila de mutación.

### 6. [menor] Un `fetch` de una empresa ESEF exige el contacto de la SEC aunque no lo use
- Línea: Task 14 (`_open_fetcher`, decisión 1).
- Problema: `build_context` (Task 12 lo amplía, no lo cambia) hace `require_user_agent(config)` cuando no está en `offline`. Un `valor fetch <LEI>` sin `VALOR_SEC_USER_AGENT` falla con el error de configuración de la SEC antes de pedir nada, aunque filings.xbrl.org y GLEIF no lo necesitan. Es el comportamiento seguro (el contacto no viaja), pero inesperado.
- Evidencia: con `HOME` vacío y sin `VALOR_SEC_USER_AGENT`: `{"error": "config", "message": "SEC needs a descriptive User-Agent with an ASCII contact address. ..."}` al hacer `valor fetch 529900EJEMPLOIND0044`.
- Enmienda: decirlo en la Task 14 («un fetch ESEF sin 20-F no necesita el contacto de la SEC, pero hoy lo exige: se deja así a propósito/o se abre») y, si se deja, anotarlo en «Lo que este plan deja fuera».

### 7. [menor] Task 18: pruebas dependientes de datos reales que nadie ha visto, y una lectura silenciosa de `SOURCES.md`
- Líneas: 7654+ (código de `tests/test_esef_golden.py`).
- Problemas:
  1. `test_unilevers_20f_shows_the_ifrs_16_adoption_in_2019` fija la lista exacta `[("ifrs16", 2019)]`. Cualquier evento adicional que detecte el motor sobre el 20-F real la rompe, y el plan no sabe si Unilever sigue presentando 20-F a la fecha de la captura. La parada de la Task 21 cubre «no encuentra un consolidado» (ESEF), no «no hay 20-F de UL/DEO desde 2019».
  2. `ROW` solo reconoce valores `-?[\d.]+`: una fila con separador de miles («39,864») se ignora sin avisar. Solo lo detecta el mínimo de 8 filas, y únicamente con `VALOR_REQUIRE_ESEF_GOLDEN=1`.
  3. `MIN_CHECKED` no se aplica sin la variable: el estado «verde» actual (1 passed, 31 skipped) no demuestra nada sobre los datos reales. Los 31 `skipped` del 5256 son todos de aquí.
- Enmienda: (1) en el paso 1 de la Task 21, añadir «si el SEC no devuelve un 20-F de UL o DEO de 2019 en adelante, parar»; comprobar `basis_events` con `assert ("ifrs16", 2019) in ...` y exigir además que no haya otro evento sin motivo registrado. (2) Hacer que `checked()` falle si una fila empieza con `| EMPRESA |` y no casa con `ROW`. (3) Decirlo en el comentario de cabecera.

### 8. [menor] El detector de financieras no tiene salida para un falso positivo y cuenta cualquier saldo distinto de cero
- Líneas: Task 7 (`esef/scope.py`, `data/financial_concepts.toml`).
- Problema: para `bank` e `insurer` basta un hecho plano `ifrs-full:` con valor distinto de cero en cualquier ejercicio de la ventana (se mira el último informe). Un industrial con financiera cautiva, un grupo con una pequeña aseguradora propia, o un emisor de vales que etiquete `LoansAndAdvancesToCustomers` por el crédito a clientes, quedan `OutOfScope` sin vía de forzarlo; el comentario del plan admite el falso positivo («said, never silent») pero no ofrece salida. Sin cifra comparable no puedo decir si esto afecta a las tres empresas de prueba.
- Enmienda: umbral relativo (un saldo ≥ x % de los activos, como ya se hace para inmuebles), o una opción `--not-financial` que lo deje pasar con una nota; en cualquier caso, una prueba sembrada de industrial con un saldo pequeño.

### 9. [menor] Una empresa de la SEC con hechos `us-gaap` e `ifrs-full` mezclados se lee solo como US GAAP
- Líneas: Task 12 (`pipeline.fetch_sec`).
- Problema: la norma se decide con `standards["us-gaap"] == 0`; un emisor con algún hecho `us-gaap` (p. ej. un informe con un anexo) se lee como US GAAP y se ignoran sus hechos IFRS sin avisar.
- Enmienda: contar y, si hay más de un puñado de hechos de cada norma, dejarlo en `notes` o en `OutOfScope`. Prueba sembrada.

### 10. [menor] El `summary` guardado en `detail.sources` queda desfasado si luego se vuelve a bajar solo la fila SEC o se añaden overrides
- Líneas: Task 14 (`_fetch_esef`, `cmd_report_tables`).
- Problema: `_identity` recalcula la comparación con `merge(...)`, pero el campo `cross_check` que `cmd_*` devuelve lee `company.detail["sources"]` guardado en el momento de `--sec` (con su `summary` de entonces). Tras un nuevo `valor fetch <SEC>` o un override en la fila SEC, esos dos números pueden diferir sin que nada lo diga.
- Enmienda: o recalcular el `summary` al leer, o guardar solo `primary`/`chosen_by`/`cross_check.company_id` y que el resumen salga siempre de `merge`.

### 11. [menor] `capture_esef.py` dice que un fallo deja la captura anterior intacta, pero borra antes de escribir
- Línea: Task 17 (`tools/capture_esef.py`: `if out.exists(): shutil.rmtree(out)` y luego `seed_cache` en bucle).
- Problema: la docstring promete «a failure leaves it as it was»; sólo es cierto para fallos de red, de lectura o de presupuesto (que ocurren antes). Un fallo de disco durante la escritura deja la caché a medias y la anterior ya borrada. Además, el paso 1 de la Task 21 empieza por `cd ~/Software/Repos/value-analyst && git pull`, ruta de la máquina de Josemi, algo que un controlador no debe ejecutar a ciegas.
- Enmienda: escribir en un directorio temporal junto a `out` y `os.replace` al final; quitar `git pull` del bloque (dejarlo como «actualiza el repositorio» en prosa).

### 12. [menor] Pluxee y Sodexo aparecen como comentarios en datos y mensajes
- Líneas: `data/financial_concepts.toml` y `tests/test_chart_closure.py` (texto del plan, Task 1 y 7).
- Problema: no hay ninguna cifra, pero los comentarios nombran a Pluxee y Edenred como ejemplos. La regla del encargo es «Pluxee y Sodexo no aparecen en ningún dato»; es un comentario, no un dato, pero el plan dice «no se usan en ninguna prueba». Uso estricto del texto: aceptable.
- Enmienda: opcional, sustituir «Pluxee» por «a voucher issuer» en los comentarios para que el grep de las pruebas ciegas del Plan 7 no tropiece.

---

## Lo que comprobé (cifras exactas que vi)

Todo en `/home/user/tmp-revB/work`, con `PYTHONPATH=$PWD/src`, `PYTHONDONTWRITEBYTECODE=1` y el venv `/home/user/value-analyst/.venv`. Escribí `/home/user/tmp-revB/apply.py`, que aplica «Fichero», «En…, sustituye… por…» y «Añade al final» con ancla única obligatoria.

**Tasks 1 a 10 (solo mecánica):** todas se aplican sin error de ancla, una confirmación local cada una. Tras la 10 pasan `tests/test_mapping_ifrs.py`, `tests/test_chart_closure.py`, `tests/test_esef_*.py` y `tests/test_store.py` (sin fallos; no anoté el recuento exacto de ese subconjunto); `ruff` sin salida. No volví a correr `mutate.py` para 1 a 10 (es del otro revisor).

**Tasks 11 a 19 (rojo, verde, ruff, filas, mutación):**

| Task | Rojo | Verde | Filas | Mutación |
|---|---|---|---|---|
| 11 | `ModuleNotFoundError: valor.esef.pipeline` (error de recogida) | 12 passed | 6, `old` 1 vez cada una | 5 assertion + 1 error = 6 KILLED |
| 12 | 3 failed, 181 passed (los 3 de `test_sec_ifrs.py`) | 184 passed | 5 | `KILLS by assertion 5, by error 0, unknown 0` |
| 13 | `ModuleNotFoundError: valor.precedence` | 7 passed | 4 | 4 KILLED |
| 14 | 15 failed, 181 passed | 196 passed | 8 | 8 KILLED |
| 15 | 2 failed, 5 passed | 7 passed | 4 | 4 KILLED |
| 16 | `ImportError: identity_tables` | 26 passed | 5 | 5 KILLED |
| 17 | `ModuleNotFoundError: valor.esef.fixtures` | 7 passed | 4 | 4 KILLED |
| 18 | 1 passed, 31 skipped (por diseño, se salta sin datos) | igual | sin filas (NO_MUTATIONS, como dice el mapa) | no aplica |
| 19 | 1 failed, 23 passed (`test_the_research_guide_keeps_every_mandatory_point`) | 24 passed | 4 | 4 KILLED |
| 20 | solo README y decisión 0010 | `ruff` limpio | no aplica | no aplica |

`ruff check -q --extend-exclude .handoff .` salió limpio (código 0) tras cada tarea y al final. `git status` salió limpio tras cada `mutate.py`.

Con `tomllib`: filas `p5-1` a `p5-19` = 94 (5, 5, 8, 8, 5, 5, 3, 4, 7, 4, 6, 5, 4, 8, 4, 5, 4, 4 de p5-1 a p5-17 y p5-19; sin p5-18), y cada `old` aparece exactamente una vez en el árbol final. Las dos filas de `p5-21` (que aún no existen en el árbol) tienen su `old` una vez cada una en el árbol tras la Task 20 (`return end.year - 1 if end.month <= 3 else end.year` en `esef/report.py` y la línea de `Revenue` en `mapping_ifrs.toml`); no corrí `mutate.py --task p5-21` (necesita datos congelados).

Número de pruebas nuevas por tarea, contado con `git show`: coincide con la cabecera de cada tarea, salvo la 12 (añade 4 funciones y la cabecera dice 3: una es el renombrado de una prueba antigua, sin consecuencia).

Las 14 pruebas que el Review Focus nombra existen en el árbol final con el nombre exacto.

**Suite completa tras la Task 20:** `VALOR_REQUIRE_GOLDEN=1 PYTEST_DEBUG_TEMPROOT=/home/user/tmp-revB pytest -q -p no:cacheprovider`:
`5225 passed, 31 skipped in 456.16s (0:07:36)` = 5256 recogidas, 0 failed. Los 31 skipped son los de `tests/test_esef_golden.py` (sin fixtures). Coincide con la cifra del plan.

**Mapa de paralelismo (empírico):** ver el hallazgo 1. En resumen: 5, 6, 7, 10, 13, 15 y 8 se aplican y pasan cada una sobre 1 a 4; 8 → 9 → 12 funciona sin 5, 7, 10 ni 11; el único prerrequisito que falta es 6 para la 11. `tools/mutations.toml` sigue siendo el único fichero que todas tocan, siempre añadiendo al final (conflicto de unión trivial pero manual, como dice el plan).

**Diseño que comprobé ejecutando** (con la empresa inventada y `VALOR_DATA_DIR` propio, `VALOR_OFFLINE=1`, `HOME` vacío): `fetch` por LEI, `accounts --table`, `gaps`, `metrics` por ticker (los hallazgos 2, 3, 4 y 6). Un hueco de notas sale `note_only`, nunca cero (`/per_share/dps/2025 missing note_only`, `/cash/sbc_revenue ... missing_input:sbc@2025(note_only)`). Leí `precedence.merge` (el año entero de una fuente, los años solo del 20-F con su fuente, nada entre monedas, conflicto con los dos valores), el capex IFRS 16 (`lease_principal` desconocido, no cero), `esef/pipeline.py`, `esef/client.absolute` (rechaza hosts ajenos), `_fetch_esef` y los User-Agent (cada servidor el suyo; `ESEF_USER_AGENT` no lleva contacto), `capture_esef.py` y `fixtures.py` (tamaños razonables: decisión 0002 mide ~650 hechos por informe de Inditex), `report.identity_tables`, el diff de `SKILL.md` y `contract.toml` (versión `2026.5`) y la plantilla `note.md`.

## Task 21 en papel (no ejecutada)

- Seguridad: usa `tools/capture_esef.py` (User-Agent propio `valor/0.1 (personal research; ESEF reports)`, sin contacto; `min_interval` 1 s; solo `filings.xbrl.org` y `api.gleif.org`) y `capture_golden.py` (UA de la SEC, solo hosts de la SEC). El contacto de la SEC no viaja a otro servidor. `absolute()` rechaza cualquier URL fuera de `filings.xbrl.org`.
- Licencia: parada explícita si los términos no permiten extractos en un repositorio privado (decisión 3); falta la validación de `--terms` (hallazgo 5).
- Sin Pluxee ni Sodexo: correcto.
- Condiciones de parada: `FINDING:` del recorte, sin consolidado, más de 3 MB por empresa (`--max-mb`), una prueba dorada que falla es un hallazgo y nunca se edita `SOURCES.md` para que pase (decisión 4). Falta una parada para «no hay 20-F de UL/DEO» (hallazgo 7).
- Tamaños: 3 MB × 3 + ~1,2 MB × 2 < 12 MB; plausible por la medición de la decisión 0002.
- Error: el comando del paso 3 (hallazgo 3).
- Filas `p5-21`: la primera es sólida; la segunda repite el `old` de `p5-3` con otras pruebas, lo que `mutate.py` trata como filas distintas.

## Dictamen sobre cada punto pedido

- ESEF primario sobre 20-F, dos empresas enlazadas `lei:`/`sec:`, año entero de una fuente, conflicto con los dos valores: implementado y probado (`test_a_year_only_the_cross_check_reports_is_taken_whole_with_its_own_source`, `test_a_disagreement_between_the_two_sources_is_a_conflict_with_both_values`). Reservas en los hallazgos 2 y 10.
- Métricas de un arrendatario NIIF 16: FCF desconocido sin principal etiquetado (sólido); EBIT sin arrendamientos y FCF dependen de líneas `note_only` (hallazgo 4).
- Tabla `identity` y cambios de skill y contrato: coherentes entre sí y con la skill existente, salvo las instrucciones de «fetch again» (hallazgo 2).
- Red oculta en pruebas: ninguna; `tests/conftest.py` sigue bloqueando y todas las nuevas siembran la caché.
- Alcance: sin deriva. El plan declara fuera el segundo adaptador de cotizaciones, el rastreo pre-iXBRL y el tope de `snapshot`.
