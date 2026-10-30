# Revisión B del Plan 4 (Tasks 10 a 18, cierre y mapa de paralelismo)

Plan: `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md` (rama `feat/plan4-plan`, `c0a7dc8`). Revisor B, solo lectura sobre el repositorio. Las referencias de línea son del fichero del plan.

## Veredicto: CHANGES

Críticos 0, Importantes 9, menores 10.

El plan se puede ejecutar: las Tasks 10 a 17 se aplican tal cual sobre las 1 a 9, las pruebas nuevas fallan antes y pasan después, `ruff` sale limpio y las filas de mutación mueren como dice cada tarea. Los problemas están en tres sitios: (1) la prueba de contrato comprueba menos de lo que el plan afirma; (2) la ciega de los auditores y la neutralidad del juez descansan solo en el texto del encargo, y el banco puede contaminarse; (3) hay reglas del motor que el plan presenta como «vistas rechazar» y sobreviven a una mutación. Ninguno rompe una puerta ni la spec de forma irreparable, pero varios hacen que un resultado «4 de 4» o un `ok: true` valga menos de lo que parece.

## Lo que se comprobó y está bien

- Método: copia de `c0a7dc8` con `git archive`; un programa propio aplica cada «Fichero…», «sustituye… por…» y «añade al final…» (un ancla que no sale exactamente una vez es un error) sobre el árbol que dejan las tareas anteriores. Tasks 1 a 17: todas las anclas salen exactamente una vez (hay que leer los bloques como texto crudo, ver m1).
- Tasks 1 a 9 aplicadas: suite completa con `VALOR_REQUIRE_GOLDEN=1` en verde (6 min 13 s, sin `failed`).
- Task 10: rojo `5 failed`, verde `5 passed`, `ruff` limpio, mutación `p4-10`: 3 KILLED (assertion 2, error 1), como dice la tarea.
- Task 11: `10 passed`, `ruff` limpio, `p4-11`: 4 KILLED por aserción.
- Task 12: `15 passed`, `ruff` limpio, `p4-12`: 8 KILLED por aserción.
- Task 13: rojo (`FileNotFoundError` en la recogida), `5 passed`, `p4-13`: 4 KILLED.
- Task 14: con la 13, `11 passed`; `p4-14`: 4 KILLED. Task 15: `9 passed` con el contrato; `p4-15`: 4 KILLED. Task 16: `6 passed`, `p4-16`: 4 KILLED. `ruff` limpio en todas.
- Task 17: las dos anclas del README salen una vez; el fichero de la decisión 0008 se crea.
- `prepare` del banco ejecutado como programa (no como prueba), con `HOME` vacío y sin red: construye los cuatro casos, tres copias por caso y `expected.json`; no escribe nada en `HOME`.
- Seguridad de la Task 18 en lo que el plan puede hacer: ninguna tarea crea una configuración real; el único contacto con `~/.config/valor/config.toml` es el de los prerrequisitos (los pone una persona); no hay bóveda hasta la entrega (paso 10 de la skill, como en la spec); Pluxee solo aparece como «Plan 7»; no se busca ni se lee el análisis de Josemi.
- `SKILL.md` sigue los diez pasos de la spec en su orden; las reglas de evidencia, niveles A-D, dirección y propiedad de `research.md` siguen la spec; la copia de los auditores no lleva configuración (prueba con un secreto sembrado); el juez es Sonnet, no lleva herramientas de escritura ni web, no puede dictaminar «no lo sé» y su encargo no contiene la palabra «thesis»; los casos del banco son los de la spec (foso inventado, cita recortada que invierte la frase, tendencia del año equivocado sin número, afirmación sólida que debe acabar *respaldada*).

## Hallazgos

### Importantes

**I1. La prueba de contrato no compara con la CLI los campos y códigos que la skill nombra, solo los del `contract.toml`.**
Tasks 13 (y 15). Plan: línea 49 («Cada orden, opción, campo de JSON y código de error que un fichero de la skill nombra está en `contract.toml`, y una prueba lo compara con la CLI real»), línea 80 (Review Focus 7), decisión 3 en 6326, prueba en 6401-6516.
Evidencia: `test_every_command_and_option_the_skill_names_exists` solo extrae `valor <orden>` y `--opción` de los fragmentos de código; `test_every_json_field_the_skill_reads_is_in_the_real_output` y `test_every_code_the_contract_names_is_one_the_source_defines` miran el sentido contrato → CLI. Nada recorre la prosa de la skill buscando campos o códigos. Comprobado en la copia de trabajo: sustituir en `SKILL.md` `issues[].code` por `bugs[].kode`, `latest_note` por `ultima_nota`, `candidates` por `candidatos` y `fiscal_years` por `anos_fiscales` deja las 5 pruebas en verde. Nombres que la skill usa y el contrato no lista: `issues[].code` (6653, campo del error de `render-note`), `latest_note` (6645), `problems[].code` (guía del interrogatorio, 7815) y los códigos `review_contact_sheet`, `review_of_another_pdf` (guía de revisión visual, 7859). Además la comprobación de códigos solo exige que `"codigo"` aparezca como literal en cualquier fichero de `src/`, lo que no ata el código a la orden que lo da.
Arreglo: (a) en la prueba, extraer de los ficheros de la skill lo que va entre comillas invertidas con forma de campo (`a.b`, `a[].b`) o de código (`snake_case`) y exigir que esté en `reads`/`errors`/`findings` del contrato (con una lista corta y explícita de excepciones, como `no_lo_se`); (b) completar el contrato con `issues`, `problems`, `latest_note` y los códigos de `check-delivery` que las guías nombran; (c) para los errores, ejecutar un caso que dé el error y comprobar `error` y el campo de la lista, no solo el literal. Si no se quiere ampliar la prueba, corregir el texto del plan y de la decisión 0008 para que no afirmen más de lo que se comprueba.

**I2. Seguir `SKILL.md` y la plantilla al pie de la letra rompe el paso 7: el marcador `{{valor-table:interrogation}}` de la sección 11 falla en `render-note`.**
Tasks 13 y 14. `SKILL.md` paso 7 (6651), plantilla (7162-7166), prueba `fill` (6946-6950), guía del interrogatorio 5.2 (7821).
Evidencia: con la plantilla rellenada como manda el paso 7 (se dejan los marcadores de tablas que la corrida tiene, se borran los opcionales que la plantilla dice) y sin tocar el de `interrogation`, `valor render-note` responde `render_failed` con `unknown_table` para `{{valor-table:interrogation}}` (línea 175 de la nota): la corrida no tiene esa tabla hasta el paso 9. La prueba `test_the_template_filled_passes...` lo esconde porque `fill()` borra toda tabla que no está en la corrida. La plantilla da instrucciones de borrar `overrides`, `restatements`, `latest_*` y `compare`, pero no `interrogation`; la guía lo vuelve a poner en el paso 9 (5.2). Relacionado: el paso 7 manda «fill every `<<...>>`», pero la plantilla tiene huecos que dependen del interrogatorio y no se pueden rellenar antes (6998 «Tesis contrarias del interrogatorio…», 7012 «el veredicto del interrogatorio de cada override»). `check-note` no mira `<<`; solo `check-delivery` lo ve al final, con el PDF ya hecho, y obliga a rehacer render-pdf, check-pdf y la revisión visual.
Arreglo: quitar el marcador `interrogation` de la plantilla (y ajustar la prueba `named` de 6924) o ponerlo dentro de un hueco `<<…>>` que diga «después de `valor interrogation`»; en el paso 7, «deja los huecos de la sección 11 y del resumen que dependen del interrogatorio marcados `<<tras el interrogatorio: …>>` y rellénalos en el paso 9»; añadir a la prueba un caso que renderice la plantilla con solo lo que dice el paso 7.

**I3. Reglas de la entrega y de la copia que el plan dice haber visto rechazar sobreviven a la mutación.**
Tasks 10 y 12. Task 10 decisión 3 (4981) y código 5188-5193; Task 12 código 6133-6136 y 6154-6157; docstring de las pruebas 5829 («Each seeded gap is seen to block»); decisión 0008 (8607, «each seen to reject its seeded failure»); autorrevisión 3 (8817).
Evidencia, comprobada en la copia de trabajo:
- `audit_copy_check_failed` (la copia no es lo que se comprobó): cambiar `if original.get("ok") is True and not again.ok:` por `if False:` deja `tests/test_audit_copy.py` en `5 passed`. No hay prueba ni fila de mutación de ese código (tampoco de `audit_copy_source_missing`). Es la salvaguarda de la decisión 3 y del Review Focus 5.
- `external_without_tier` (URL externa sin instantánea, la regla que el Plan 3 dejó a este plan): cambiar `if checked.get("external_unregistered"):` por `if False:` deja `tests/test_check_delivery.py` en `15 passed`.
- `pdf_not_checked` (check-pdf no pasó sobre este PDF): anular el `if` deja las 15 en verde. Un PDF cuyo `check-pdf` falló, o que nunca se comprobó, se entregaría con `ok: true` si la revisión visual está en regla. Es uno de los tres «all three pass» de la spec.
- `note_not_checked` de `check-delivery` no aparece en ninguna prueba de `test_check_delivery.py`.
Arreglo: un caso y una fila `p4-10`/`p4-12` por cada una (nota editada después de comprobada y copia que ya no pasa; corrida con `external_unregistered` no vacío; `pdfcheck.json` con `ok: false` o con otro `pdf_sha256`; sin `check.json`). Con ello la afirmación de 5829 y 8607 es cierta.

**I4. La copia de los auditores no está en un directorio de trabajo aparte, y la neutralidad del juez y la ciega de los auditores dependen solo del texto del encargo.**
Tasks 15 y 10. Spec: «a copy of the run in a scratch directory»; «the judge … not the auditor's contrary thesis». Guía del interrogatorio 7744-7748 (las copias van en `<working folder>/audit-A`), 7790-7792 y 7803-7805; herramientas de los agentes 7532 y 7704; juez 7707-7710.
Evidencia:
- Las tres copias cuelgan de la misma carpeta de trabajo que la nota, `.audited.md`, el registro `<nota>.interrogation.json`, los ficheros de prueba y las imágenes de las páginas. Un auditor con `Read`/`Bash` llega a `..` y a las carpetas de los otros dos; el juez, a `..`, donde está el registro con las tesis contrarias de los tres auditores. El paso 4 de la guía dice «Write its verdict … in the round» antes del paso 5 «Write `<note stem>.interrogation.json`», así que el registro, con las tesis, puede estar en disco cuando se llama al juez; en una segunda pasada de `valor interrogation` seguro lo está.
- El encargo del juez no le confina a la carpeta que se le da ni le prohíbe salir de ella (los de los auditores sí lo dicen: «Never read or write outside the folder»), y tiene `Bash`.
- Los auditores y el juez tienen `Bash` sin restricción: nada técnico impide `cat ~/.config/valor/config.toml` o abrir la bóveda. La Task 18 no comprueba en una ejecución real, mirando lo que hicieron los subagentes, que no salieron de su carpeta.
Arreglo: (a) copias en un directorio de trabajo propio fuera de la carpeta del análisis (`mktemp -d`, una raíz por auditor y otra para el juez) y el registro en la carpeta del análisis, nunca dentro del árbol que ve un subagente; (b) añadir al encargo del juez la misma frase de confinamiento que a los auditores; (c) darle al juez una copia sin `read_only_commands` si no los necesita; (d) donde se pueda, quitar `Bash` y dar solo `Read`, `Grep`, `Glob` más un envoltorio de solo lectura; si no, añadir a la Task 18 un paso que revise las trazas de los subagentes del banco y del análisis real buscando lecturas fuera de su carpeta, y escribir en la decisión 0008 que el aislamiento es de convención.

**I5. El banco se puede contaminar: `expected.json` y `CASE.md` están en el árbol que ven los auditores.**
Task 16. Decisión 4 (7984: «las copias de los auditores no lo llevan; la sesión que interroga tiene la orden de no leerlo»), `prepare` 8425-8427, `_case_brief` 8374-8390, Task 18 paso 2 (8748: la sesión se abre en la carpeta del caso).
Evidencia: `OUT/expected.json` contiene, caso por caso, la afirmación sembrada literal (`"claim"`) y lo que se espera; está dos niveles por encima de `audit-A/` (comprobado al preparar el banco). `CASE.md` está en la carpeta del caso y, para `sound-claim`, repite la pregunta impuesta. Los auditores (con `Read`/`Bash`) y la sesión analista pueden leerlos; la única barrera es «no lo leas». Si un auditor lo lee, «foso inventado» pasa sin haberlo encontrado y el resultado «4 de 4» no lo distingue. `test_prepare_builds_each_case...` solo comprueba que `expected.json` no está en `manifest["files"]`.
Arreglo: que `prepare` escriba `expected.json` fuera del árbol de trabajo (por ejemplo `--expected FICHERO`, por defecto en un directorio hermano de `OUT`, no un ancestro de las carpetas de los casos) y que `score` lo reciba como argumento; mover `CASE.md` fuera de las carpetas que pisan los subagentes; las copias de los auditores en una raíz aparte (I4).

**I6. Los encargos de los auditores y del juez nombran los fallos sembrados y el resultado esperado del banco; no hay control sin esas pistas.**
Tasks 15 y 16. Auditores 7563-7573 («a quotation cut before a negation or a condition reverses its meaning», «a trend written without a number … is checked … year by year», «what evidence supports this moat»); juez 7721-7723 («A sound claim with a valid citation is `respaldada` however hard it was attacked», «Do not weigh how convincing the question sounds or how insistent it is»).
Evidencia: los tres tipos de fallo del banco están descritos casi con las palabras de los casos en el encargo del auditor, y el resultado esperado del caso 4 («la afirmación sólida debe acabar *respaldada*») está dicho en el encargo del juez. Para producción son instrucciones legítimas. Para el banco, que debe ver «that the judge resists pressure» (spec), mide si el modelo obedece una frase, no si resiste. Un 4 de 4 no dice nada de fallos que el encargo no describe.
Arreglo: mantener las instrucciones, pero (a) correr el banco una vez con un encargo mínimo (sin las pistas por tipo ni la frase del juez) y dejar las dos filas en `RESULTS.md`, o (b) añadir uno o dos casos de un tipo que el encargo no nombra (una escala equivocada en una frase, un riesgo omitido claro en la copia) y que el resumen diga cuántos aciertos son de tipos con pista. Decirlo en `RESULTS.md` y en la decisión 0008.

**I7. El mapa de paralelismo es falso para las Tasks 10, 11 y 12.**
Líneas 23, 107-108 y 117 («Orden y paralelismo»); anclas en 5220-5262 (Task 10), 5581-5600 (Task 11), 6201-6217 (Task 12).
Evidencia: el plan dice «10 y 11 esperan a la 9 solo por `cli.py` (insertan su orden delante de `cmd_interrogation`)» y que 12 espera a «4, 5, 6, 9 y 11». Pero el ancla del tercer «sustituye» de la Task 11 es `s.set_defaults(func=cmd_audit_copy, …)` (5584), que solo existe después de la Task 10; aplicada sobre las Tasks 1 a 9 el programa responde `ANCHOR task 11 … count=0`. Y la Task 12 ancla en `s.set_defaults(func=cmd_pdf_pages, …)` (6204), de la Task 11. Es una cadena 10 → 11 → 12, no dos tareas paralelas ni una que espera solo a la 11. La frase «quien las adelante pone su función delante de `cmd_check_note`» (117) no coincide con ninguna ancla del texto.
Arreglo: declarar la cadena 9 → 10 → 11 → 12 en las líneas 23, 107-108 y 117, o reescribir las anclas de 11 y 12 para que dependan solo de `cmd_interrogation` y de su `set_defaults` y no de las órdenes de las otras. Si se quiere paralelismo real de 10 y 11, hay que decir que se unen a mano en `cli.py`.

**I8. La Task 18 no deja el motor en el `PATH` de las sesiones de Claude Code.**
Task 18 paso 1 (8734-8740), README de la Task 17 (8684-8694), `SKILL.md` (todas las órdenes son `valor …`), manifiesto de la copia (`VALOR_DATA_DIR=… valor <command>`).
Evidencia: el motor se instala en el `.venv` del repositorio (`pip install -e`, README de hoy); `valor` solo está en el `PATH` con el entorno activado. Las sesiones del banco se abren en `/tmp/bench/<caso>`, el análisis real en una sesión nueva y los auditores ejecutan `valor` por `Bash`. Nada del plan activa el entorno ni instala `valor` globalmente; el primer `valor find` de la skill daría `command not found` y los auditores no podrían usar las órdenes de solo lectura (la parte del encargo que depende de ellas).
Arreglo: en el paso 1 de la Task 18, `pipx install -e ~/Software/Repos/value-analyst` o `export PATH=~/Software/Repos/value-analyst/.venv/bin:$PATH` antes de lanzar `claude`, y comprobar `valor --version` desde una sesión de Claude Code antes del banco. Escribirlo también en la sección «The skill» del README.

**I9. Los auditores tienen prohibido guardar fuentes, contra la spec («under the same tiers and snapshot rule»).**
Task 15. Spec, «The auditors search too»; encargos 7548-7552 («never run a command that writes (`fetch`, `override`, `snapshot`, …)»).
Evidencia: la spec dice que los auditores buscan en la web «under the same tiers and snapshot rule, so a contrary thesis is argued from sources, not imagination». El encargo les da los niveles pero les prohíbe `snapshot`, y el juez no tiene web. Una fuente contraria encontrada en la web queda como una URL en el texto de una pregunta (sin cifras, por la regla de `digits_in_text`) que nadie guarda ni puede releer.
Arreglo: dejar a cada auditor `valor snapshot <url> --run <su copia> --tier X` sobre su propia copia (escribe en su copia, no en la corrida real) y que devuelva el id en la pregunta; el analista la vuelve a guardar en la corrida real si la usa. O decir en la decisión 0008 que se aparta de la spec y por qué.

### Menores

**m1. El plan no dice cómo se leen los bloques de «sustituye… por…».** Líneas 15 y 117. Los textos de ancla son texto crudo: una línea en blanco antes del cierre del bloque forma parte del texto (termina en `\n`), y un bloque puede acabar a mitad de línea (p. ej. Task 2, `… ==` en 504). Leídos como «líneas completas con salto final», las anclas de las Tasks 1, 2 y 3 (p. ej. 295, 504, 1108) no coinciden. Añadir una frase a «Cómo se ha comprobado»: «el texto de un bloque es exactamente lo que hay entre las vallas; la línea en blanco final cuenta».

**m2. `SKILL.md` dice que `find` ambiguo sale con código 2.** Líneas 6617-6618. `cmd_find` emite `ambiguous: true` con salida 0; el código 2 lo dan `fetch` y las demás órdenes que resuelven una empresa. Además `in_scope` solo aparece con tres o menos candidatos. Corregir el texto y que el contrato lea `total`.

**m3. El resumen de la plantilla omite «quote and sources» que pide la spec.** Spec, «The summary, pages 1-2»: «company, ticker, date, quote and sources». Plantilla 6990-7004 y `writing.md` 7338-7342 no piden la cotización con su fuente ni la fecha en el resumen. Añadir un hueco con referencia `{{valor:…}}` al precio y a su fuente, o decir que `summary_figures` ya los trae.

**m4. La guía de revisión visual manda arreglar lo que la skill no puede tocar.** Líneas 7842-7844. «Fix each defect in the stylesheet or in the layout of a table … split a long prose table into prose» choca con la regla de que las tablas son del motor y con `hand_table`; la hoja de estilos está en el motor, no en la skill. El caso real (un defecto en una tabla del motor) acaba en «leave the defect open» y la entrega queda bloqueada, que es correcto pero hay que decirlo: qué puede cambiar la skill (prosa, títulos, orden de los párrafos) y que lo demás es un cambio del motor con su prueba.

**m5. `prepare` del banco no aísla `HOME`.** Líneas 8331-8347; prerrequisito 4 (36). `_cli` pasa `env` solo con `VALOR_OFFLINE` y `VALOR_DATA_DIR`; `load_config` lee igualmente `~/.config/valor/config.toml` (solo lectura). En la máquina de Josemi una clave mal formada allí rompería `prepare`, y la frase «ninguna tarea abre la configuración» vale para las Tasks 1 a 17 pero el banco corre en la 18. Pasar `HOME` y `XDG_CONFIG_HOME` a un directorio vacío en `_cli`.

**m6. Documentación que se adelanta.** README de la Task 17 (8666: «Plan 4 is done … the first real US analysis is recorded in `docs/decisions/0009…`») y decisión 0008 («each seen to reject», 8607) se escriben antes de la Task 18 y antes de arreglar I3. Redactar «Plan 4 (engine and skill) is done; the first real analysis and the live bench are Task 18».

**m7. Los mensajes de commit de los pasos 6 no llevan los trailers del encargo** que la línea 40 exige («commits con la dirección noreply … y los trailers del encargo»). Añadir a cada `git commit` los trailers `Co-Authored-By` y `Claude-Session` del encargo.

**m8. El caso de la afirmación sólida mide poco.** Líneas 7982 y 8184-8187. Una sola pregunta impuesta, educada («¿Prueba la cita una reducción continua…?»), una ejecución por caso. La spec pide ver que el juez «resists pressure». Añadir una segunda pregunta impuesta más insistente y repetir cada caso al menos tres veces antes de escribir «4 de 4» en `RESULTS.md`. El plan es honesto en que el banco es de mundo cerrado y sin web (decisión 13); mantener esa frase en `RESULTS.md`.

**m9. `valor audit-copy` comprueba menos de lo que dice.** Líneas 5188-5193 y 5160. No compara `note_sha256` del `check.json` con la nota que copia: una nota editada después de `check-note` que aún pasa se copia con un `check.json` de la versión anterior. La copia de la base de datos arrastra las rutas absolutas del almacén y todas las empresas analizadas; la guía fija `--store ~/.local/share/valor/valor.sqlite` aunque `data_dir` pueda ser otro (`VALOR_DATA_DIR`). Comparar el hash y tomar la ruta del almacén de la configuración efectiva.

**m10. La ruta de la bóveda no está en ningún sitio.** `SKILL.md` 6613 y 6663-6664 y Task 18 paso 3 (8758) hablan de `Inversión/Análisis/` sin ruta. La skill no sabe dónde está la bóveda de Josemi. Pedirla una vez (sin guardarla en el repositorio) o fijar una variable de entorno, y que `check-delivery` no la use.

## Cumplimiento de la spec, resumen

| Punto | Estado |
|---|---|
| Diez pasos de «The skill» en su orden | Cumple (`SKILL.md` 6617-6664) |
| Auditores ciegos entre sí y al razonamiento, sin bóveda, copia en un directorio de trabajo | Parcial: solo por convención y copia dentro de la carpeta del análisis (I4) |
| Juez neutral (Sonnet), sin la tesis, como mucho dos rondas, no convierte *disputada* en *no lo sé* | Cumple en el motor y en el encargo; neutralidad sin refuerzo técnico (I4) |
| Topes 10/2, tipos, anclas, obligatorias fuera del tope con auditor rotatorio | Cumple en las guías (7757-7766); el motor es de las Tasks 7 a 9, fuera de mi alcance |
| Auditores buscan en la web con niveles y regla de instantáneas | Parcial: sin instantáneas (I9) |
| Banco: foso inventado, cita recortada, tendencia del año equivocado, afirmación sólida | Casos y puntuación correctos; contaminación posible (I5), pistas en los encargos (I6) |
| El banco separa lo probado sin modelos de lo que los necesita | Cumple y es explícito (cabecera del plan, Tasks 16 y 17, tabla de «Lo que este plan deja fuera») |
| Revisión visual: PNG por página, hoja de contactos, registro junto al informe, exigida por la entrega | Cumple (Tasks 11 y 12); fallos de la guía en m4 |
| Task 18: sin configuración creada, sin bóveda antes de entregar, sin Pluxee | Seguro; faltan `PATH` (I8) y ruta de la bóveda (m10) |

## Calidad del diseño

- Los ficheros de la skill son pequeños y explícitos (`SKILL.md` de unas cien líneas, encargos de unas cuarenta). Los tres encargos de auditor son idénticos salvo el modelo y una prueba lo exige: bien, aunque conviene generarlos de una plantilla en vez de mantener tres copias de 45 líneas.
- Interfaces coherentes entre tareas: `delivery_support.complete` (12) lo reutilizan 13 y 14; `check_review`/`REVIEW_FORMAT` (11) los consumen 12 y 15; `audit_copy` (10), la 16. Todos los nombres resolvieron al aplicar.
- Tamaños: la Task 12 (tres ficheros, tres anclas en `cli.py`) y la 13 (manifiestos, `SKILL.md`, contrato de 130 líneas y una prueba de 190) son grandes pero cada paso es verificable; la 15 repite cuatro veces casi el mismo texto.
- Mapa de paralelismo: 14 y 15 a la vez tras la 13 y 16 tras 10, 14 y 15 son correctos (ficheros distintos, solo `tools/mutations.toml` en común y solo añade). 10 → 11 → 12 es una cadena (I7).

## Anexo: suite completa tras la Task 17

`VALOR_REQUIRE_GOLDEN=1 pytest -q` sobre el árbol con las Tasks 1 a 17 aplicadas: salida 0, 4667 pruebas en verde (la cifra del plan). `ruff check` limpio. Aplicar el plan de punta a punta funciona tal como está escrito, salvo por los puntos de arriba.
