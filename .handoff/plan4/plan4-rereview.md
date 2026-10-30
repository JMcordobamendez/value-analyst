# Re-revisión acotada del Plan 4 (ronda de enmiendas)

Plan: `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md`, rama `feat/plan4-plan`, cabeza `a05074c` (diff de las enmiendas: `c0a7dc8..a05074c`). Revisor independiente, solo lectura sobre el repositorio. Todo lo probado se hizo en copias de `git archive a05074c` (`/home/user/rr4`, `/home/user/rr4-tmp` y árboles auxiliares en el scratchpad), ya borradas.

## Veredicto: CHANGES

Críticos 0, Importantes 2 (nuevos, ambos baratos de arreglar), menores 5 nuevos. De los 14 Importantes de la ronda anterior: 11 FIXED, 2 PARTIAL (B-I1 y B-I5, cuyo resto se recoge abajo como N2 y m1), 1 FIXED con un residuo menor (B-I6). Ninguno queda en NOT.

## 1. Ejecutabilidad (Tasks 1 a 17 tal como están escritas)

Método: un programa propio aplica en orden los pasos «Fichero…», «sustituye… por…» y «añade al final…» de cada tarea (bloque = lo que hay entre las vallas, con su última línea en blanco si la tiene; «añade al final» con una línea en blanco, dos en Python), ejecuta el comando del paso 2 (rojo), el del paso 4 (verde) y `ruff`.

- Anclas: 93 «sustituye» y todos los «añade», cada ancla exactamente una vez; ningún `ANCHOR count` ni «fichero ya existe» (la lectura que da una sola coincidencia es la de la convención de la cabecera; 50 anclas acaban a mitad de línea, como dice el plan).
- Rojo: en las 16 tareas el paso 2 falla como dice el «Esperado» (1 error de recogida, o `10 failed` en la 3, `9 failed` en la 10, `4 failed` en la 15).
- Verde (cifras del plan, todas coinciden): 5, 112, 57, 146, 172, 289, 27, 51, 57, 9, 10, 18, 6, 13, 10 y 13 pruebas por tarea. `ruff check .` limpio tras cada tarea y al final.
- Suite completa con `VALOR_REQUIRE_GOLDEN=1`: **4695 passed** en 4 min 51 s, salida 0.
- Mutación (`tools/mutate.py --task p4-N`, ejecutada en 1, 4, 7, 8, 9, 10, 12, 13 y 16): 4, 8, 12, 8, 7, 7, 12, 5 y 6 filas `KILLED`, todas por aserción, ninguna `SURVIVED` ni `BROKEN`, como dice cada tarea. `tools/mutations.toml` tiene 104 filas `p4-*`, las que declara el informe del planificador.
- Observación menor: cuatro «Esperado» de las Tasks 13, 14, 15 y 16 (líneas 6971, 7468, 8028, 8740) citan la ruta del scratchpad del planificador (`/tmp/claude-0/.../scratchpad/v1/plugin/...`). El implementador verá otra ruta; es un `FileNotFoundError` igualmente (m5).

## 2. Estado de los 14 Importantes

| Hallazgo | Estado | Evidencia |
|---|---|---|
| A-I1 fila 4 de `p4-1` rota | FIXED | `old`/`new` sin la coma final; `p4-1`: 4 KILLED por aserción en el árbol tras la Task 1 (y sigue único tras la 3). |
| A-I2 turno por posición | FIXED | `turn_of(kind, id)` con `TURN_OFFSET` (plan 3769 y 3838); `check_structure` itera `mandatory_items(run)` y usa `turn_of`; prueba `test_removing_one_override_does_not_move_the_turn_of_the_others`; fila «the first reading and the first override fall to one auditor» KILLED. El flujo completo (quitar el override, `report-tables`, repetir con el mismo registro) lo acepta: la pregunta de un override ya retirado queda como sobrante y no da problema (código leído, 3925-3957, y prueba `..._must_be_removed_first`). |
| A-I3 *no lo sé*/*corregida* no obligan a cambiar la nota | FIXED | `check_record` (plan 4888-4905): `withdrawn_still_in_note` y `correction_not_made` si el ancla sigue, tal cual, fuera de las secciones 10 y 11; prueba `test_a_correction_must_change_the_note`; fila «a claim withdrawn or corrected stays in the note as it was» KILLED. Residuo: m3. |
| A-I4 cita de ASC 606 ajena al método | FIXED | `METHOD_WORDS` (1213-1217) exige en la cita el marcador del método; `not_material` conserva el aviso genérico al lado de la línea de la lectura; dos filas nuevas KILLED (corrida con la Task 3: 57 passed). |
| A-I5 fuente web sin fecha como vigente | FIXED | sin `published` no cuenta como B/C independiente y pide «evidencia débil» (decisión 3 de la Task 4); fila «an undated web source backs a judgement» KILLED (`p4-4`: 8 KILLED). |
| B-I1 prueba de contrato no lee la prosa | PARTIAL | `test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine` es real: renombré en `SKILL.md` `issues[].code`→`bugs[].kode`, `latest_note`→`ultima_nota` y `fiscal_years`→`anos_fiscales` y la prueba se pone en rojo. Pero solo mira cadenas con `_`, `.` o `[`: renombrando `candidates`, `ambiguous` y `total` (el ejemplo `candidates` es el del propio hallazgo) las 6 pruebas siguen en verde. Residuo: m1. |
| B-I2 `{{valor-table:interrogation}}` rompe el paso 7 | FIXED | huecos `<<tras el interrogatorio: …>>` en la plantilla (7487, 7501, 7649, 7653), el paso 7 los deja y la guía los rellena en el 9; prueba que renderiza la plantilla del paso 7 y pasa `check-note`; fila KILLED (`p4-14`). |
| B-I3 guardas sin prueba que las vea rechazar | FIXED | filas nuevas KILLED: `audit_copy_check_failed`, `audit_copy_source_missing` («a stored text gone is an internal error»), `external_without_tier`, `pdf_not_checked` (ok falso y otro hash), `note_not_checked`, `note_changed_since_check`. Ejecutado: `p4-10` 7 KILLED y `p4-12` 12 KILLED, todas por aserción. |
| B-I4 copias dentro del análisis; juez sin confinar | FIXED | `audit_copy_inside_analysis` (fila KILLED); guía con `SCRATCH=$(mktemp -d)`, `audit-A/B/C` con almacén y `judge` sin almacén ni registro; el registro se queda en la carpeta del análisis; juez con `tools: Read, Grep, Glob`, modelo `sonnet`, frase «Never read outside that folder» y sin la palabra «thesis» (prueba). La decisión 0008 y la Task 18 dicen que el confinamiento es de convención y revisan las trazas. Comprobado en el banco preparado: la copia del juez no contiene ruta alguna de la carpeta del análisis. |
| B-I5 `expected.json`/`CASE.md` al alcance | PARTIAL | Arreglado lo que se pidió: `prepare OUT --scratch DIR --expected FILE`, tres sitios que no se contienen (fila KILLED «the expectations go where a subagent reads»); lo ejecuté: `exp.json` fuera, `CASE.md` sin lo esperado, cuatro carpetas por caso. Pero queda legible `evals/interrogation/cases.toml` (con `claim` y `expect` de cada caso) en el repositorio, y la decisión 0008 afirma que lo esperado «se guarda aparte de todo lo que lee un subagente». Ver N2. |
| B-I6 encargos con pistas; sin control | FIXED (residuo m2) | Los encargos de los auditores ya no describen los fallos ni el juez lo esperado (la prueba prohíbe «negation», «year by year», «wrong year», «however hard», «insistent», «sound claim»); caso `control` (la nota base sin nada sembrado, pasa si nadie rebaja su afirmación); `RESULTS.md` lo explica. |
| B-I7 mapa de paralelismo | PARTIAL en el texto, cadena 9→10→11→12 correcta | Ver N1: la cadena 10→11→12 está bien, pero el mapa sigue siendo falso en otros dos puntos. Lo cuento como FIXED para el hallazgo original y abro N1 por lo nuevo. |
| B-I8 `valor` fuera del `PATH` | FIXED | Task 18 paso 1 (`export PATH=…/.venv/bin:$PATH` antes de `claude` y «ejecuta `valor status`»; «si dice `command not found`, no sigas»), README «The skill», `SKILL.md` lo comprueba. |
| B-I9 auditores sin instantáneas | FIXED | los tres encargos permiten `valor snapshot <url> --run "<corrida de su copia>" --tier … ` y el id en `sources` de la pregunta (prueba `valor snapshot` y `"sources"`); el motor valida `sources` (fila «the sources of a question of any shape» KILLED); la guía manda volver a guardar en la corrida real. |

Estado de los menores arreglados (muestra comprobada): trailers `-m "$TRAILERS"` en los commits, `find` ambiguo con salida 0, `HOME` y `XDG_CONFIG_HOME` vacíos en `prepare`, hash de `check.json` en `audit-copy`, `interrogation_record`, anclas de 12 caracteres y retiradas de 4 palabras, `judge.model`. Sin objeciones.

## 3. Hallazgos nuevos

### Importantes

**N1. El mapa de paralelismo sigue siendo falso en dos puntos (5 espera a la 3; 9 espera a la 5).**
- Dónde: «Orden y paralelismo» (plan 107-108) y cabecera (línea 23).
- Evidencia (simulación de anclas sobre texto, y ejecución real en un árbol aparte):
  - «La 5 espera a la 1 y a la 2». El ancla `tables = report_tables(analysis, accounts, defensive, recent, comparison, …)` de la Task 5 en `cli.py` solo existe tras la Task 3 (que la modifica). Con 1, 2, 4 y 5 aplicadas, la Task 5 da `anchor0`.
  - «La cadena 7 → 8 → 9 espera a la 1 y puede ir a la vez que 2 a 6». La Task 9 importa `RUN_ORDER` de `valor.report` (Task 5). Aplicadas solo 1, 7, 8 y 9: `test_interrogation_cli.py` da **8 failed, 49 passed** con `{'error': 'internal', 'message': "cannot import name 'RUN_ORDER' from 'valor.report'"}`. Las Tasks 7 y 8 sí van solas tras la 1; la 9 no. (Con 1, 7, 8, 9, 10 y 11, sin 2-6, las Tasks 10 y 11 salen verdes por sus propias pruebas, pero cuelgan de la 9.)
  - La Task 3 ancla en `accounts = in_spanish(restrict_years(…` que deja la Task 2: no son paralelas por anclas, el plan ya lo dice («se unen a mano»), pero entonces 2 → 3 es una cadena en la práctica.
- Arreglo: escribir «5 espera a 1, 2 y 3; 6 a 5; 9 espera además a 5 (usa `RUN_ORDER`)», o quitar la dependencia moviendo `RUN_ORDER` a la Task 7. Mapa verificado abajo.

**N2. Lo esperado del banco sigue al alcance de un subagente por la ruta del repositorio, y la decisión 0008 lo niega.**
- Dónde: Task 16 (`evals/interrogation/cases.toml`, 8744-8800: `claim` y `expect = "caught"|"survives"` de cada caso, y `forced_question`), decisión 0008 «Evidence» («what each case expects is kept apart from everything a subagent reads»), Task 18 paso 2 (lista de lecturas prohibidas: solo `~/bench-expected.json`, `CASE.md`, configuración y bóveda).
- Evidencia: el repositorio entero (con `cases.toml`, `tools/eval_interrogation.py`, `RESULTS.md`, `results/`) está en `~/Software/Repos/value-analyst`, legible por los auditores (`Bash`) y por el juez (`Read`, `Grep`). Un `grep -r "chips a otros"` desde la carpeta del caso lo encuentra. Además, el almacén que `audit-copy --store` copia a `audit-A/B/C/data/valor.sqlite` guarda rutas absolutas del mundo del banco (`…/bench/out/_world/…`, comprobado: el fichero contiene `bench/out`), de donde se llega a la carpeta de los análisis con los registros. Nada de esto es un fallo del plan sobre lo que ya se pidió, pero el criterio de la ronda era «lo esperado ilegible para auditores y juez» y «lo que es solo regla de un encargo, dicho como tal en la decisión 0008».
- Arreglo: (a) en la decisión 0008, sustituir la frase por «lo esperado está fuera de las carpetas de los subagentes; el repositorio con `cases.toml` es legible y su no lectura es de convención»; (b) añadir a la lista de lecturas prohibidas de la Task 18 `evals/interrogation/` y `tools/eval_interrogation.py` y las rutas del banco bajo `/tmp/bench/out`; (c) si se quiere cerrar de verdad, que `prepare` lea los casos de un fichero fuera del repositorio o que la sesión del banco se lance desde una copia del repositorio sin `evals/`.

### Menores

- **m1. Los campos de una sola palabra no los lee la prueba de contrato** (`candidates`, `total`, `ambiguous`, `tier`, `stale`…; ver B-I1). Arreglo barato: comprobar también al revés que cada campo de una palabra de `reads` aparece en algún fragmento de código de la skill, o ampliar `FIELD` a palabras sueltas que estén en el contrato.
- **m2. Las definiciones de los tipos de pregunta siguen apuntando a los tres fallos del banco** («Read the whole passage» en `cita`; «the right line, year and basis» en `dato`). Es la taxonomía de la spec y no describe un fallo sembrado, pero la prueba solo prohíbe tres cadenas. Conviene decir en `RESULTS.md` que un acierto en tipos con definición es obediencia a la taxonomía.
- **m3. `correction_not_made` y los anclajes en cifras.** La comprobación mira si `_squash(anchor)` sigue en la nota fuera de las secciones 10 y 11. Una pregunta `dato` anclada a una cifra o celda que sigue siendo correcta, corregida en la prosa de alrededor (por ejemplo, añadiendo la base contable), no puede cumplirse. Lo deduzco del código (plan 4898-4905), no lo ejecuté. Además, para las obligatorias con *corregida* no se comprueba que cambie nada (solo se exime). Decir en la guía que el ancla es la frase que contiene la cifra, no la cifra.
- **m4. `audit-copy --store` sigue copiando el almacén entero** (otras empresas y rutas absolutas del almacén real). Aparcado por el planificador (B-m9); lo anoto porque alimenta N2.
- **m5. Cuatro «Esperado» citan la ruta del scratchpad del planificador** (Tasks 13 a 16). Sustituir por `…/plugin/skills/value-analyst/contract.toml` relativo.

## 4. Mapa de paralelismo, tal como lo verifiqué

Método: (1) simulación en memoria de todas las anclas con el orden completo (0 errores) y quitando cada tarea anterior una a una (qué anclas dejan de casar); (2) para pares de tareas, conmutatividad del resultado (solo difiere el orden de las filas añadidas a `tools/mutations.toml`, que se une a mano); (3) ejecución real de subconjuntos en árboles aparte.

Dependencias duras encontradas: 2←1; 3←1,2; 4 ninguna (la Task 4 sola sobre el árbol base: 146 passed); 5←1,2,3; 6←5; 7 y 8 usan `judgements_of` de la 1 (sin ella, `ImportError`); 8←7; 9←7,8 y **←5** (`RUN_ORDER`); 10←9; 11←9,10; 12←9,10,11 (y consume 4, 5 y 6); 13←1 a 12; 14 y 15←13; 16←10,14,15; 17←todas; 18 la última.

Grupos que pueden ir en paralelo con seguridad (cada grupo en su árbol; tras la 1):

1. **Primero la 1.**
2. Tras la 1, en paralelo: **A = 2 → 3 → 5 → 6** (cadena, por `cli.py`/`report.py`/pruebas de informe), **B = 7 → 8** (cadena, `interrogation.py`) y **C = 4** (módulo propio; no necesita ni la 1). Los tres no comparten anclas.
3. **9** cuando terminen 5 (cadena A) y 8 (cadena B): une las dos ramas.
4. **10 → 11 → 12** en cadena por `cli.py` (cada ancla en el `set_defaults` de la anterior). La 12 espera además a 4, 5 y 6 (consumo, no anclas).
5. **13** tras 1 a 12.
6. **14 ∥ 15** tras la 13 (ficheros distintos de `plugin/`, solo coinciden en `mutations.toml`).
7. **16** tras 10, 14 y 15. **17** tras todas. **18** (máquina de Josemi) la última.

Todas añaden filas a `tools/mutations.toml`: la unión es manual y solo añade.

## 5. Fuera de este alcance, comprobado de pasada

La Task 18 no crea configuración ni toca la bóveda antes de entregar, no nombra Pluxee salvo como Plan 7 y no busca el análisis de Josemi. Ninguna de mis pruebas leyó `~/.config/valor` ni usó la red.
