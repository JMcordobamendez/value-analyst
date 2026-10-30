# Revisión de la Tarea 8 (plan 3): el motor parte las tablas que no caben en una página

Rama `feat/plan3-t8`, `d4cbf7d..899c39a` (ae02bef + 899c39a). Revisado el 2026-10-24.

## Veredictos

- **Cumplimiento del encargo: CUMPLE.** El código es el del brief, tal cual. `tests/test_report_paging.py` es idéntico al del brief; 16 de los 17 bloques «sustituye/por» están literalmente en el árbol (el 17.º difiere solo por un artefacto del brief: el bloque termina en `assert re.search(` y en el fichero la línea sigue). Las nueve filas p3-8 están en `tools/mutations.toml` tal como las pedía el brief.
- **Calidad: CHANGES.** El código es correcto respecto al brief y no hay nada roto; lo que pide cambios son tres cosas de diseño/pruebas (dos de ellas nacen del propio brief, el controlador decide si las acepta). Si acepta la decisión 3 y la 4 tal cual y apunta el hueco de las pruebas, se queda en APPROVED.

Hallazgos: 0 Critical, 3 Important, 2 Minor.

## Lo que he comprobado y está bien (todo ejecutado)

- Pruebas de los seis ficheros del brief: 183 passed. **Suite completa: 2502 passed** (309 s; el /tmp estaba lleno por otro proceso, usé un temproot en `/home/josemi/.cache`, ya borrado). `ruff check -q .` sin salida.
- `tools/mutate.py --task p3-8`: las 9 filas KILLED (assertion), 0 SURVIVED, 0 BROKEN. `git status` limpio tras cada ejecución.
- Las 813 filas de `mutations.toml` ancladas exactamente una vez en HEAD (0 malas).
- Fila re-anclada de la tarea 14 («the tables do not come in report order…»): con `old` nuevo y `new = "return built"` sale KILLED (assertion). Mantiene la intención: sin ordenar, las reexpresiones quedan tras `graham` y la prueba `test_the_restatements_come_right_after_the_accounts_when_there_are_any` lo ve. Además calculé qué filas de la tarea 14 tocan líneas que cambia este diff (10 en total, todas las de reexpresiones) y las ejecuté: **10/10 KILLED**.
- Bytes de las tablas que caben: volqué `report-tables` de AAPL y KO en el árbol viejo (`git archive d4cbf7d`) y en el nuevo. En AAPL las 19 tablas son idénticas byte a byte. En KO solo cambian `accounts_bs` y `restatements`, que son las que se parten.
- Sin pérdida, duplicado ni reordenación: en KO, filas de `accounts_bs_1`+`accounts_bs_2` = filas de `accounts_bs` viejo (29 = 29) y `restatements_1`+`_2` = 55 = 55, con las notas resueltas idénticas (cada `[n]` apunta al mismo texto que antes, renumerado por parte). Fuzz propio de `paged` (3000 casos aleatorios: filas, ends, notas largas, extras largos): filas en orden y completas, ninguna parte vacía, cabecera y `— parte i de n` en cada parte, extras solo en la última, ninguna parte por encima del presupuesto salvo una fila sola, referencias `[n]` cerradas en su parte. Sin fallos.
- Frontera exacta de `BLOCK_BUDGET`: `fits` usa `<=`; 37 filas = 40 líneas caben, 38 no. Mutantes propios `<` , `BLOCK_BUDGET = 41`, `= 39`, `BLOCK_OVERHEAD = 1`, `text_lines` con `//` en vez de techo, fusión de secciones desactivada, `table_base` con `\d` suelto, `len(parts) < 1`, notas compartidas, `text_columns` descartado: todos KILLED.
- El `sed` de `restatements_table(` a `restated_one(`: había 10 llamadas en `tests/test_report.py` (L197, 209, 215, 402, 431, 651, 659, 672, 1002, 1075 del árbol viejo); 8 las renombró el `sed` y 2 las reescribió después el brief (`every_table` y el test de KO real). No tocó nombres de test (`test_the_restatements_table_gives…` no lleva paréntesis), ni otros ficheros (ningún otro test, ni `src`, ni `tools` usaba el nombre viejo; `cli.py` solo usa `report_tables`). Sin renombres de más.
- Orden de tablas: `rank[table_base(name)]` con orden estable; las partes salen contiguas y en orden numérico; `compare` sigue al final. Único cambio de comportamiento: un nombre fuera de `TABLE_ORDER` ahora da `KeyError` en vez de perderse en silencio (mejor, no es hallazgo).
- Las notas de cada parte son las de sus filas (numeradas desde 1, con su pie): confirmado con KO (`accounts_bs_1` con 2 notas, `accounts_bs_2` con 3).
- Cierres de rama: `test_chart_closure` pasa con `cfi`/`cff` como «metric» (el informe ya nombra esos ids); los ids de `SECTION_ENDS` existen en `chart.toml` con el estado correcto (`ebit`, `net_profit_attrib` en `is`; `total_assets` en `bs`; `sbc`, `cfi`, `cff` en `cf`).

## Hallazgos

### Important

**I1. Una parte no se puede leer sola: las líneas de cierre solo van en la última (CONFIRMADO).**
`src/valor/report.py`, en `paged`: `extra if i == len(parts) else ()`. Es la decisión 3 del brief, pero el resultado, con datos reales congelados, es:
- KO `restatements_1` (34 filas) no tiene la leyenda «Original: el valor del primer informe…; vigente: …», que solo sale en `restatements_2`.
- KO `accounts_bs_1` (activo) no dice qué líneas de activo no tienen dato: «Sin dato en ningún año: Marketable securities, non-current…; Cash and investments held for clients; Other current assets; Right-of-use assets…» sale entero en `accounts_bs_2`, debajo del pasivo.
- Con una cuenta de resultados que se parta (sintética, 45 líneas, años 2017 a 2019): `accounts_is_1`, la que lleva Revenue, no tiene la nota ASC 606; solo la lleva `accounts_is_2`. (Las reales, KO 29 líneas y AAPL 27, hoy caben.)
`fits` ya reserva esas líneas en el presupuesto de **todas** las partes, así que imprimirlas en todas no cambia ningún corte. Corrección propuesta: repetir en cada parte la leyenda de reexpresiones, la nota ASC 606 y el aviso de splits (y, para «Sin dato», repartirlo por parte según la fila en que cayó cada línea omitida, o repetirlo entero), y cambiar `test_the_closing_lines_go_in_the_last_part_only`. El principio del proyecto (un hueco siempre se dice) pide que el hueco aparezca en la parte que lo tiene.

**I2. La premisa de la decisión 4 es falsa para `compare` (CONFIRMADO con los datos congelados).**
El brief deja sin partir `compare` porque «tiene un tamaño acotado por el motor». Con `block_lines` sobre el informe real de AAPL y de KO, `compare` mide **49 líneas** con un solo competidor (24 filas, 12 notas, 5 líneas extra), por encima del presupuesto (40) y de la página medida (43). Además crece con los competidores (más notas), así que no está acotada. `check-pdf` (T15) y la comprobación real de T16 la rechazarán en cuanto haya un par. `test_no_table_of_a_real_report_is_taller_than_a_page…` no la incluye en su lista de tablas, así que la prueba da una falsa sensación de cobertura. Corrección propuesta: partirla ya con `paged` (es un cambio pequeño: sus filas son cierres sobre `Notes`, sin `ends`), o dejar escrito en `progress.md` que `compare` mide 49 y se trata en T15/T16, y que la prueba lo diga explícitamente en vez de omitirla.

**I3. Los cortes del flujo de caja y de la cuenta de resultados no los fija ninguna prueba (CONFIRMADO por mutación).**
La spec (L839-846) nombra el corte del flujo de caja en explotación / inversión / financiación, y el brief fija `SECTION_ENDS["accounts_cf"] = ("sbc", "cfi", "cff")` y `["accounts_is"] = ("ebit", "net_profit_attrib")`. Solo `accounts_bs` se ejercita (`big_balance`). Mutante propio: poner `("sbcX", "cfiX", "cffX")` y `("ebitX", "net_profit_attribX")` ⇒ **SURVIVED** con `test_report_paging.py`, `test_report.py` y `test_report_golden.py` juntos. Hoy los ids son correctos (comprobado contra `chart.toml`), pero un renombre o una errata degradaría el corte contable a corte por filas sin que nada falle. Las nueve filas del brief no lo cubren porque ninguna toca esas dos entradas. Corrección propuesta: una prueba sintética de un flujo de caja de unas 45 líneas con `sbc`, `cfi`, `cff` y una cuenta de resultados con `ebit` y `net_profit_attrib`, que compruebe la última fila de cada parte, y una fila p3-8 en `mutations.toml` para cada una.

### Minor

**M1. Extras muy largos degeneran en una fila por parte (CONFIRMADO, poco realista).** `paged`: si las líneas de cierre solas ocupan casi toda la página (≥ ~37 líneas, unos 4000 caracteres), `fits(unit)` nunca se cumple, el bucle por filas corta después de cada fila y 45 filas dan 45 partes (ejecutado). Hoy el mayor «Sin dato» real mide 6 líneas. Corrección: si `fits(())` falla, no partir (o limitar el peso de los extras) y dejar que `check-pdf` lo rechace.

**M2. Mutantes de constantes que sobreviven (CONFIRMADO, sin importancia).** `NOTE_CHARS = 111` y quitar el `max(1, …)` de `text_lines` sobreviven (la prueba de 306 caracteres no está en el borde; el `max` es equivalente porque una nota mide al menos 2). Quitar `if fits(unit): …` y quitar la guarda `current and` también sobreviven: son equivalentes salvo para una fila que por sí sola no cabe. No pido cambio.

## Lo que no he podido comprobar

- Que 43 líneas (y `NOTE_CHARS = 110`) sean la capacidad real de la página: depende de la hoja de estilos de T14, que aún no existe en esta rama; lo comprobará T14/T16.
- `check-note` byte a byte con partes: es de T9/T10.

## Ficheros

- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t8/src/valor/report.py`
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t8/tests/test_report_paging.py`
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t8/tests/test_report_golden.py`
- `/home/josemi/Software/Repos/value-analyst/.worktrees/plan3-t8/tools/mutations.toml`

## Re-revisión ronda 1

`899c39a..f1fdb6f` (commit f1fdb6f). Revisado el 2026-10-24. Se ha ejecutado todo; las copias de trabajo para mutantes propios viven en un directorio temporal ya borrado y el worktree queda con `git status` limpio.

### Estado por hallazgo

- **I1: ARREGLADO.** `paged` pasa `extra` a todas las partes (`report.py:309-310`). Como `fits` ya reservaba esas líneas en cada parte, los cortes no cambian. Verificado: con la corrección revertida en una copia (`extra if i == len(parts) else ()`) fallan `test_the_closing_lines_go_in_every_part_so_that_a_part_reads_alone`, `test_every_part_of_a_split_income_statement_keeps_the_asc_606_note` (cuenta de resultados sintética de 90 líneas, tres partes, todas con ASC 606) y `test_every_part_of_a_split_real_table_says_its_own_gaps_and_its_legend` (KO real: todas las partes de `restatements` llevan la leyenda «Original: …» y todas las de `accounts_bs` el «Sin dato en ningún año»). Decisión aceptable: «Sin dato» se repite entero en cada parte (opción que el dictamen permitía), de modo que una parte de activo puede nombrar líneas de pasivo sin dato; es verdad y no engaña. Mi fuzz propio de `paged` (4000 casos con filas, notas largas, cortes y extras de hasta 4100 caracteres): filas completas y en orden, cada extra exactamente una vez por parte, `— parte i de n` en cada una, referencias `[n]` cerradas por parte, ninguna parte con más de una fila por encima del presupuesto. Sin fallos.
- **I2: ARREGLADO.** `compare_table` pasó a `compare_tables`, que usa `paged` con filas-cierre `_compare_row`; `report_tables` hace `update`. Con los datos congelados AAPL y KO salen `compare_1`/`compare_2`, ambas dentro del presupuesto (`test_the_comparison_is_never_taller_than_a_page`, y `compare` añadida a la prueba general de alturas). Probado además con stubs de 2, 4 y 6 empresas con una nota por celda: 2, 4 y 5 partes, todas de ≤ 40 líneas, filas completas y en orden, «No cubierta» en cada parte. Mutante propio (volver a una sola tabla sin partir): lo matan `test_the_comparison_is_never_taller_than_a_page`, la prueba general de alturas y `test_the_report_tables_are_nineteen_anchored_blocks_and_the_same_every_time`. El renombrado `compare` → `compare_1`/`compare_2` no rompe nada: suite completa en verde, y los ajustes de `test_report.py`, `test_compare.py`, `test_golden_peers.py` y `test_report_golden.py` no debilitan las aserciones (mismas cifras y notas buscadas en la parte que contiene la fila; el orden «compare, lo último» se conserva con `table_base`).
- **I3: ARREGLADO.** Tres pruebas sintéticas nuevas fijan la última fila de cada parte del flujo de caja (`sbc`, `cfi`, `cff`: filas 9, 39, 69, 89) y de la cuenta de resultados (`ebit`, `net_profit_attrib`: 29, 59, 89). **Mi mutante del revisor, repetido tal cual** (`("sbcX","cfiX","cffX")` y `("ebitX","net_profit_attribX")` a la vez) y ejecutado con `test_report_paging.py` + `test_report.py` + `test_report_golden.py`: ahora **MUERTO** (fallan `test_a_cash_flow_too_tall_for_a_page_is_cut_after_sbc_investing_and_financing` y `test_an_income_statement_too_tall_for_a_page_is_cut_after_ebit_and_after_the_profit`). Mutando cada id por separado (`sbc`, `cfi`, `cff`, `ebit`, `net_profit_attrib`, y de paso `total_assets`): los seis MUERTOS. Los seis ids existen en `chart.toml` con el estado correcto (`ebit`, `net_profit_attrib` en `is`; `total_assets` en `bs`; `sbc`, `cfi`, `cff` en `cf`). Las dos filas p3-8 nuevas salen MUERTAS por aserción.
- **M1: ARREGLADO** (con un residuo menor, abajo). `if not fits(()): return {name: render(rows, …)}` (`report.py:281-282`); la prueba nueva (extra de 4400 caracteres y 45 filas ⇒ una sola tabla) falla sin la guarda y la fila p3-8 nueva la mata.

### Puerta completa

- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: **2508 passed** (8 min 33 s).
- `ruff check -q .`: sin salida.
- `tools/mutate.py --task p3-8`: **12 KILLED por aserción, 0 survived, 0 broken**.
- Anclas en HEAD: **816 filas, 0 malas**.
- Regresión por reescritura de `compare_table`: seleccioné las 15 filas de `mutations.toml` (tareas 14, final y p3-8) cuyo `old` cae en las zonas tocadas de `report.py` (`paged`, `compare_tables`/`_compare_row`, `report_tables`) y las ejecuté con su propia lista de pruebas: **15/15 KILLED por aserción**.
- `git status` del worktree limpio tras todo.

### Hallazgos nuevos

**Minor (N1). La guarda de M1 comprueba cero filas, no una (CONFIRMADO, poco realista).** `report.py:281`: `fits(())` solo falla cuando los extras ocupan ≥ 38 líneas de texto. Con extras de ~36-37 líneas (unos 4000 caracteres) caben 0-1 filas por parte: 45 filas siguen dando 45 partes, y con 37 líneas cada parte mide 41 (> 40). En la banda de 30-35 líneas salen entre 8 y 23 partes que repiten 30 líneas de cierre. Es una continuidad del diseño «los extras van en todas las partes», no un fallo nuevo; el mayor «Sin dato» real mide 6 líneas. Si se quisiera afinar: guardar con `fits(rows[:1])` en lugar de `fits(())`. No pido cambio.

**Nota (sin gravedad).** No hay fila de `mutations.toml` que mate «`compare` sin partir»: lo matan las pruebas doradas (comprobado), pero esas necesitan los datos congelados. Una fila p3-8 con ese mutante lo dejaría atado también en la puerta de mutación. No es obligatorio.

### Veredictos de la ronda

- **Cumplimiento del encargo de la ronda: CUMPLE** (I1, I2, I3, M1 arreglados; M2 aparcado como se acordó).
- **Calidad: APPROVED.** 0 Critical, 0 Important, 1 Minor nuevo (N1) y una nota.
