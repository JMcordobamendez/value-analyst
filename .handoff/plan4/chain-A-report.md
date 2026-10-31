# Informe de la cadena A (Tareas 2, 3, 5, 6)

## Tarea 2: el informe en español

- Aplicada tal como está escrita. Adaptación mínima: en `cli.py`, `pdfreport.py`, `pdfcheck.py` y `test_golden_peers.py` el texto de `sustituye` no coincidía byte a byte por las líneas en blanco finales de los bloques; se hicieron las mismas sustituciones con `sed` sobre las líneas indicadas.
- Pruebas de la tarea: 112 passed. ruff sin salida. Mutaciones p4-2: 4 KILLED (assertion 4, error 0, unknown 0). Anclas de `mutations.toml`: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa: no se corrió en esta tarea (solo tras las Tareas 3 y 6, por tiempo).
- Corrección posterior: la sustitución de `cmd_report_tables` dejó la línea de `accounts` terminada en `))`, y la fila de mutación existente `task = 14` (`analysis["fiscal_years"])\n    in_force`) dejó de encontrarse. Se ajustó su `old`/`new` a `analysis["fiscal_years"]))` (único cambio en una fila ajena; esa fila sola sigue KILLED).

## Tarea 3: ASC 606, la lectura citada (`valor basis-reading`)

- Aplicada como está escrita. Adaptaciones mínimas: (a) igual que en la Tarea 2, algunas sustituciones se aplicaron sin la línea en blanco final del bloque; (b) las sustituciones de `report.py` y `cli.py` cambian líneas que anclaban seis filas de mutación ajenas (`task = 14`: `crosses_asc606`, `STDEV_NOTE`, `SPLIT_WARNING`, `summary_figures` x2 y `analysis["fiscal_years"]`); se ajustaron sus `old`/`new` a las líneas nuevas (mismo cambio semántico) y se comprobó que las seis siguen KILLED.
- Pruebas de la tarea: 57 passed. ruff sin salida. Mutaciones p4-3: 7 KILLED (assertion 7, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 4558 passed in 302.96s.

## Tarea 5: las fuentes excluidas y la tabla `sources`

- Aplicada como está escrita (el bloque «añade al final» de `report.py` se añadió a mano; las sustituciones sin la línea en blanco final, como antes). Adaptación: la tabla `sources` añade una segunda aparición de `extra, text_columns=range(1, 7),` en `report.py`, que dejó ambigua la fila de mutación existente `p3-17`; se acotó su `old` a `overrides], extra, text_columns=range(1, 7),` (mismo efecto; sigue KILLED).
- Pruebas de la tarea: 172 passed. ruff sin salida. Mutaciones p4-5: 5 KILLED (assertion 5, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa: no se corrió en esta tarea (solo tras las Tareas 3 y 6, por tiempo).

## Tarea 6: la tabla `unknowns`

- Aplicada como está escrita (el bloque «añade al final» de `report.py` se añadió a mano). Adaptación: `"unknowns"` entra en `TABLE_ORDER`, así que la fila de mutación existente `p3-7` (`"latest_ltm", "latest_balance", ... "compare")`) dejó de encontrarse; se actualizó su `old`/`new` con `"unknowns"` al final (sigue KILLED).
- Pruebas de la tarea: 289 passed. ruff sin salida. Mutaciones p4-6: 4 KILLED (assertion 4, error 0, unknown 0). Anclas: todas exactamente una vez. `git status` limpio tras mutar.
- Suite completa (VALOR_REQUIRE_GOLDEN=1): 4578 passed in 288.06s.

## Ronda de arreglos (rama feat/plan4-Afix, base 9d6784e)

Hecho según los dictámenes de `progress.md`. Un commit por tarea (no por punto): los puntos de una misma tarea comparten ficheros y filas de mutación.

- **T2 (bbd86cd en el árbol anterior, ahora el primer commit de la ronda):** prueba que fija por significado las etiquetas fáciles de confundir (bruto/neto, explotación, atribuido/total, corto/largo); las cinco etiquetas mejores de m2 (`other_investing`, `associates_share`, `cash_cf`, `net_profit` = «Beneficio neto consolidado», `equity_attrib` = «Patrimonio atribuido a la dominante»); prueba de la leyenda contra las marcas que el motor imprime de verdad (`mark_of`/`legend`) y literales de R, N y M. Filas p4-2: 6 KILLED.
- **T3 (e77acd1):** la cita debe nombrar la norma (`reading_quote_standard`: ASC/Topic 606, ingresos de contratos con clientes, «revenue standard/guidance»); una negación o condición en la cláusula anterior a la frase del método la rechaza (`reading_quote_method`); `names_method` es léxico (se dirá así en la decisión 0008, que aún no existe en la rama); ninguna lectura apaga el aviso genérico de ASC 606 (el texto de la lectura va a su lado, también el completo y el modificado); el informe citado debe estar presentado entre junio del año de adopción y junio dos años después (`reading_filing_year`; el motor no guarda la fecha de cierre del informe, solo `filed`); `not_material` con frases completas («no material weakness» ya no vale; «not a material effect» y «not materially» sí). Los 8 mutantes a mano vivos tienen prueba y fila. Filas p4-3: 22 KILLED. Tres pruebas existentes cambiaron de fixture (la cita ahora lleva la norma).
- **T5 (74eacfd):** `excluded_sources.toml` con los asistentes de IA de la revisión, `grokipedia.com`, reglas de ruta por host (`kagi.com/assistant`, `x.com/i/grok`, `huggingface.co/chat`, `share.google/aimode`, `g.co/gemini`) y `/assistant` bajo cualquier host; el host se compara tras decodificar porcentaje, NFKC, puntos de otras escrituras e IDNA; la URL final de una redirección (y cada salto) se vuelve a comprobar (`http.guarding`, contextvar usado solo por `valor snapshot`, antes de guardar nada); la tabla `sources` marca «texto no guardado» y nombra todos los hosts de una instantánea con varias direcciones; filas para `text_columns`/`wrap`. Filas p4-5: 14 KILLED (13 por aserción, 1 por error).
- **T6 (9df5fb9):** `unknowns_tables(analysis, accounts, graham, latest)` lee ahora los criterios de Graham desconocidos y «cubiertos» (con sus años), el mercado (precio, capitalización, acciones, VE, PER, VE/EBIT, P/VC, rentabilidades), los `latest_*` (trimestre, acumulado, doce meses, balance, mercado) y la estabilidad; `left_out:AAAA` muestra su año. Entradas muertas cableadas (`quote_`, `ltm_`, `stale_share_count`); `quote_` se partió en `quote_not_stored`/`quote_`, `ltm_` en `ltm_needs:`/`ltm_basis_differs:`, y se añadieron `missing_input:price` y `fx_unavailable`. Pruebas unitarias y sobre Apple con y sin cotización y sobre Micron. Filas p4-6: 16 KILLED.
- **Filas ajenas reancladas** (mismo cambio semántico): `p3-2` (http.py), `p3-17`, `task 14` (holds_in_available_years: mi código usa una variable para no duplicar el ancla).
- **Menores no hechos:** T3 m4 (`remove` no nombra la empresa); T5-6 m-3 «aserciones de orden relajadas» (se dejan).
- **Nota .pyc:** la base rastrea 182 `.pyc`; no se han añadido (commits por nombre de fichero y `git checkout` de los modificados).

Gate: suite completa `VALOR_REQUIRE_GOLDEN=1`: 4749 passed in 316.81s; ruff sin salida; mutate p4-2 (6), p4-3 (22), p4-5 (14), p4-6 (16) todos KILLED; anclas únicas; `git status` limpio.
