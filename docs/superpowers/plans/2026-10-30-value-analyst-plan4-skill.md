# value-analyst — Plan 4: la skill, la investigación cualitativa, el interrogatorio y el primer análisis real (vía SEC)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar la skill de Claude Code que hace el análisis (empaquetada en el repositorio como plugin, como `expert-witness`), con la investigación cualitativa, el interrogatorio de auditores y juez y la revisión visual del PDF, y hacer con ella el primer análisis real de punta a punta de una empresa de EE. UU. Todo lo que puede ser determinista se hace en el motor, con pruebas que se ven rechazar y filas de mutación: los juicios de la nota y el nivel de sus fuentes (regla 7 de `check-note`), la lectura citada de ASC 606 (`valor basis-reading`), el registro del interrogatorio y sus reglas (`valor interrogation`, que escribe la sección 11 como tabla del motor), la copia que reciben los auditores (`valor audit-copy`), las páginas del PDF para la revisión visual (`valor pdf-pages`) y la puerta de entrega (`valor check-delivery`). Lo que es de un modelo (redactar, investigar, preguntar, juzgar) vive en ficheros de la skill pequeños y explícitos, comprobados por pruebas deterministas en lo que se puede (estructura, y que cada orden, opción, campo y código que nombran exista en el motor), y en un banco de pruebas del interrogatorio que corre una persona o una sesión con modelo y deja su resultado escrito.

**Architecture:** Sobre el paquete `valor` de los Planes 1 a 3, que no cambia de forma: módulos pequeños y puros más órdenes de la CLI. El fichero de la corrida (`valor-run/1`) gana `judgements` (overrides, cifras reexpresadas, lecturas de base: lo que la nota tiene que responder) y tres tablas del motor (`sources`, `unknowns`, `interrogation`); `check-note` gana la regla 7 (`judgements.py`); `readings.py` guarda la lectura de ASC 606 (migración 3 del almacén); `interrogation.py` valida el registro `<nota>.interrogation.json` y calcula el resultado de cada pregunta; `auditcopy.py`, `pdfpages.py` y `delivery.py` son las tres órdenes de ficheros nuevas. La skill vive en `plugin/` (manifiesto, `SKILL.md`, guías, plantilla de la nota, agentes auditor y juez) y su contrato con el motor en `plugin/skills/value-analyst/contract.toml`, que una prueba compara con la CLI real. El banco de pruebas del interrogatorio está en `evals/interrogation/` con su herramienta `tools/eval_interrogation.py`.

**Tech Stack:** el de los Planes 1 a 3 (Python >= 3.11, `httpx`, `lxml`, SQLite, `markdown-it-py`, WeasyPrint 70, PyMuPDF 2, `pytest`, `ruff`). Ninguna dependencia nueva: las imágenes de las páginas las hace PyMuPDF (`Page.get_pixmap`) y la hoja de contactos también. Claude Code con plugins (marketplace local) en la máquina de Josemi.

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (secciones «The skill», «Interrogation (skill)», «Qualitative research (skill)», «PDF report» —la revisión visual es de la skill—, «Report template» y «Testing»: los fallos sembrados del interrogatorio y de la investigación cualitativa, y el análisis de EE. UU.; Pluxee es del Plan 7, no de este). **Base:** `main` en `27e2117` (Planes 1 a 3 fusionados), rama `feat/plan4-plan` en `c8e64ea`: **4488 pruebas** (`.venv/bin/python -m pytest -q -p no:cacheprovider`, 6 min 15 s). Donde los planes anteriores quedan desfasados lo dice «Estado tras el Plan 3».

**Lo que este plan no hace.** No planifica ESEF/IFRS (Plan 5), la importación de PDF (Plan 6), el servidor MCP ni Pluxee (Plan 7), ni el módulo de Hermes (fase 2). No lee ni busca el análisis de Pluxee de Josemi. «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Cómo se ha comprobado este plan.** El código de las tareas del motor (1 a 12) se escribió y se probó sobre una copia de trabajo de `c8e64ea` antes de pasarlo al texto: las pruebas de cada tarea fallan sin su código por la razón que dice el paso y pasan con él, y las filas de mutación de cada tarea se corrieron con `tools/mutate.py`. Los ficheros de la skill (Tasks 13 a 15) y la herramienta del banco de pruebas (Task 16) se comprobaron igual en su parte determinista. Lo que no se pudo comprobar aquí, porque necesita red o un modelo, está marcado **[máquina de Josemi]** y lo recoge la Task 18: la instalación del plugin en Claude Code, las ejecuciones del banco de pruebas con modelos reales y el análisis real (SEC y Alpha Vantage en vivo). Quien obtenga otra cifra no la da por buena ni toca el código para que coincida: lee el hallazgo.

**Cómo se cuentan las pruebas.** La base es **4488**. Los pasos que corren la suite entera dicen «ningún `failed`» y no una cifra; cada tarea dice cuántas pruebas añade.

**Qué se prueba sin red y sin modelo, y qué no.** Sin red (esta nube y cualquier máquina; `tests/conftest.py` bloquea la red y se queda así): todas las reglas del motor (regla 7, lectura de ASC 606, registro del interrogatorio, topes, preguntas obligatorias, rondas del juez, la sección 11, la copia de los auditores, las páginas del PDF, la puerta de entrega), la forma de los ficheros de la skill y su contrato con la CLI, y la lógica del banco de pruebas (preparar los casos y puntuar registros escritos a mano). Eso prueba que **un interrogatorio mal hecho no pasa** (un auditor con once preguntas, un override sin su pregunta, una «no respaldada» sin segunda ronda, una «sostenida» sin prueba, una cita que no está donde dice) y que **la skill no puede llamar a una orden, opción o campo que no existe**. No prueba que los auditores encuentren el foso inventado, la cita recortada o la tendencia del año equivocado, ni que el juez resista la presión sobre una afirmación sólida, ni la calidad de la investigación: eso solo lo puede medir el banco de pruebas con modelos reales, en la Task 18, y su resultado queda escrito en `evals/interrogation/RESULTS.md`.

**Pasos solo del controlador.** Ninguno en las Tasks 1 a 17. La Task 18 entera es **[máquina de Josemi]**.

> **Paralelismo.** Cada tarea dice al principio de sus «Files» qué ficheros toca. Las que no comparten ficheros pueden ir en árboles de trabajo separados; **todas añaden filas al final de `tools/mutations.toml`** (etiquetas `p4-N`), que se une a mano (solo añade) y se vuelve a validar tras unir. El mapa está en «File Structure».

## Prerrequisitos (los pone una persona, no el plan)

1. **Planes 1 a 3 fusionados** (`main` en `27e2117`), con las decisiones `0001` a `0007` escritas. La nueva es la `0008` (Task 17).
2. **Pango para el PDF** (`libpango-1.0-0`, `libpangoft2-1.0-0`), como en el Plan 3, y el paquete instalado: `.venv/bin/pip install -q -e ".[dev]"`. Ninguna tarea cambia `pyproject.toml`: los dos ficheros de datos nuevos (`data/labels_es.toml`, `data/excluded_sources.toml`) ya los cubre `data/*.toml` de `package-data`.
3. **Solo para la Task 18, en la máquina de Josemi:**
   - el **User-Agent de la SEC** con su contacto en la configuración local (`VALOR_SEC_USER_AGENT="Nombre correo@…"` o `sec_user_agent` en `~/.config/valor/config.toml`), nunca en el repositorio;
   - la **clave de Alpha Vantage** (`VALOR_ALPHAVANTAGE_KEY` o `alpha_vantage_key` en `~/.config/valor/config.toml`, con `chmod 600`), y una segunda fuente de la cotización a mano (Google Finance o su bróker), como dice la decisión 0001;
   - **Claude Code** con soporte de plugins y los tres modelos de los auditores disponibles en su cuenta (Sonnet, Opus y el tercero de `expert-witness`; ver la Task 15, decisión 2);
   - el plugin instalado desde el repositorio con ámbito de usuario: `claude plugin marketplace add ~/Software/Repos/value-analyst` y `claude plugin install value-analyst@value-analyst --scope user` (o, dentro de una sesión, `/plugin marketplace add …` y `/plugin install value-analyst@value-analyst`); la Task 18 lo comprueba antes de usarlo;
   - `expert-witness` instalado (la revisión final del análisis, spec «Testing»);
   - la bóveda de Obsidian con la carpeta `Inversión/Análisis/`. Los auditores nunca la ven (spec: «They never get vault access»).
4. **Ninguna tarea de la 1 a la 17 abre `~/.config/valor/config.toml` ni usa la red.** Las pruebas siembran la caché del motor con `seed_cache` y usan los datos congelados de `tests/golden/`.

## Global Constraints

Todas las tareas las cumplen implícitamente; las de los Planes 1 a 3 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, nada rellena un hueco con una estimación, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` sin aprobación y visible, la clave de cotizaciones y el User-Agent de la SEC no salen en ningún mensaje, el informe no da precio objetivo ni veredicto, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Este plan añade, con las palabras de la spec:

- **La skill** «shipped in the repo as a Claude Code plugin (like `expert-witness`) and installed with user scope. Files in English; reports in Spanish». Sigue los diez pasos de la spec en su orden y no se salta ninguno: `find` → `fetch` → huecos y overrides → Lynch → métricas y tablas → texto cualitativo con referencias y citas → montar la nota y `render-note` → `check-note` → interrogatorio → PDF (`render-pdf`, `check-pdf`, revisión visual).
- **Ningún número lo calcula ni lo estima un modelo.** En la prosa una cifra del motor es `{{valor:…}}`; una cifra de la web es `[externa, no verificada: <URL>]` y no entra en las tablas; las tablas las pega la skill tal cual salen del motor. La skill no escribe tablas a mano (Task 12, `hand_table`).
- **Interrogatorio** (spec): tres auditores en modelos distintos, ciegos entre sí y al razonamiento del analista, con postura de abogado del diablo y su tesis contraria en dos o tres frases; «at most 10 questions, at most 2 of them *dato*», cada una anclada a una frase, cifra o celda y con su tipo (*dato*, *cita*, *juicio*, *omisión*); **una pregunta obligatoria por override**, fuera del tope, hecha por un auditor que rota; el analista responde con *sostenida*, *corregida*, *disputada* o *no lo sé*, nunca con prosa sola; un juez neutral (Sonnet), que no ve la tesis contraria, dictamina *respaldada*, *no respaldada* o *disputada*; una *no respaldada* tiene una ronda más y, si sigue, la afirmación pasa a *no lo sé*; no hay tercera ronda; el juez no puede convertir una *disputada* en *no lo sé*. Una override dictaminada *no respaldada* se retira (`valor override remove`) y sus cifras vuelven a `missing:no_mapping`. El registro es `<nota>.interrogation.json` y la sección 11 de la nota. Después, `render-note` y `check-note` otra vez.
- **Los auditores** reciben una copia de la corrida en una carpeta de trabajo (la nota, `run.json`, `check.json` y el texto de los documentos guardados) y las órdenes de `valor` de solo lectura, más búsqueda y descarga web; **nunca la bóveda** («the vault holds live credentials»).
- **Investigación cualitativa** (spec): primero los informes; luego la web, «generously»; niveles A (oficial), B (la empresa), C (independiente), D (voz de clientes y empleados, opinión, nunca un hecho, nunca sola); excluidos los resúmenes de IA, las granjas de contenido y lo que no tiene autor o fecha; «a moat source rated present, a management assessment, or a Fisher point answered needs either an A source or two independent sources from B/C, one of them C»; si no, «no lo sé» o «evidencia débil»; un foso apoyado solo en B lleva «según la empresa»; la dirección y la propiedad son investigación obligatoria (trayectoria, dichos frente a hechos, visión, alineamiento y retribución, tipo de propietario, virtudes estoicas, señales de alarma); toda fuente citada se guarda (`valor snapshot`); lo que tiene más de tres años y sostiene algo actual se marca; las cifras de la web nunca entran en las tablas.
- **La revisión visual del PDF es de la skill**: renderiza cada página a PNG y una hoja de contactos, las mira todas, arregla la hoja de estilos o la maquetación de la tabla (nunca las cifras), vuelve a imprimir y a comprobar, y deja escrito lo que encontró junto al informe. El análisis se entrega solo cuando `render-pdf`, `check-pdf` y la revisión visual pasan.
- **Las órdenes nuevas de ficheros** (`interrogation`, `audit-copy`, `pdf-pages`, `check-delivery`) no abren el almacén ni leen la configuración (`no_config=True`), como `render-note` y `check-note`. Sus errores son JSON con la forma de siempre (`{"error": <código>, "message": …}` más campos propios) y códigos estables, que la skill lee por `code`.
- **Lo que la skill nombra existe.** Cada orden, opción, campo de JSON y código de error que un fichero de la skill nombra está en `contract.toml`, y una prueba lo compara con la CLI real (Task 13). Cambiar el nombre de un campo rompe una prueba, no la skill.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas en su cabecera; estas son las que cambian algo que el lector podría dar por hecho.

1. **La corrida dice qué juicios tiene que responder la nota (Task 1).** `run.json` gana `judgements`: `overrides` (los de la tabla de la Ficha, con su `line_item`), `restatements` (cada cifra con la bandera `restated` y sus dos informes) y `basis_readings` (Task 3). Es de ahí de donde salen las preguntas obligatorias del interrogatorio y la regla de que la nota cite el informe que reexpresa (Task 12). Una corrida escrita antes de este plan no tiene ninguno (lista vacía de cada uno).
2. **Las etiquetas de las líneas se traducen en un fichero aparte, `data/labels_es.toml`, y solo para el informe (Task 2).** El plan de cuentas (`chart.toml`), sus ids, su versión y `valor accounts` no cambian, así que nada obliga a volver a bajar los datos. `report-tables` pasa las cuentas por `in_spanish` antes de hacer las tablas; las funciones de `report.py` imprimen la etiqueta que traiga la línea. La leyenda de las marcas del PDF pasa a `marks.LEGEND_ES`; `valor accounts --table` sigue con la inglesa.
3. **ASC 606 es una lectura de la skill, citada, que el motor comprueba y aplica sin `fetch` (Task 3).** `valor basis-reading <empresa> asc606 --first-year FY --method full_retrospective|modified_retrospective|not_material --document <accession> --section "<sección>" --quote "<texto>" --reason "<texto>"`. La cita se verifica con la misma regla 3 de `check-note` contra el texto guardado de ese informe; una lectura que no se puede citar no se guarda. Efectos: la línea de ASC 606 de las tablas dice el método, el informe y la sección (y usa el año de la lectura, no 2018); el método retrospectivo modificado añade un evento al registro de cambios de base, así que la media cuyo saldo inicial está en la base antigua lleva `M`. El completo y el «sin efecto material» no añaden evento. Una lectura es un juicio: va en `judgements.basis_readings` y tiene su pregunta obligatoria, como un override.
4. **Los juicios de la nota llevan un marcador con sus fuentes, y `check-note` comprueba los niveles (Task 4).** `[juicio: <clave>=<valor>; fuentes: <ids>; <calificativos>]`, con un vocabulario cerrado (`judgements.KEYS`: las cinco fuentes de foso, el foso y su confianza, Lynch, los quince puntos de Fisher, la dirección, la propiedad, las cuatro virtudes, las promesas y la voz de clientes y empleados). La spec da la regla de evidencia pero no la forma; sin una forma, la regla no se puede comprobar. El motor comprueba lo que los niveles permiten, nunca lo que las fuentes dicen (eso es del interrogatorio): dos fuentes del mismo dominio son una; una fuente D citada fuera de un párrafo de la voz de clientes o empleados es «opinión como hecho»; una promesa y la categoría de Lynch necesitan una cifra del motor en su párrafo; una fuente de más de tres años pide «fuente antigua».
5. **Las fuentes excluidas que se pueden reconocer por su dominio se rechazan al guardarlas (Task 5).** `data/excluded_sources.toml` lista los servicios de respuestas de IA; `valor snapshot` los rechaza con `snapshot_excluded`. Las granjas de contenido y lo que no tiene autor ni fecha no se reconocen por el dominio: los juzga la skill y el interrogatorio. El nivel de cada fuente se ve en la tabla `sources` de la corrida («Fuentes»), que el motor rehace en cada `report-tables --run` y en cada `snapshot`: la spec pide «tiers, shown with every citation», y una cita lleva el id que la tabla resuelve a su nivel, su fecha y su antigüedad.
6. **«Lo que no sé» empieza con una tabla del motor, `unknowns` (Task 6).** Las cifras sin valor de las cuentas y de las métricas, agrupadas por línea y motivo, y las notas de juicio que el motor dejó en una cifra (`floor_binds`, `left_out:AAAA`, `basis_break:…`, la ventana por criterio) explicadas en español. Así se cumple lo que el Plan 3 aplazó («explicar bajo un ✓J las notas de juicio … dentro de "Lo que no sé", sin tocar las tablas») sin cambiar los bytes de ninguna tabla ya fijada. La skill añade debajo, en prosa, los juicios débiles y lo que el interrogatorio rebajó.
7. **El registro del interrogatorio tiene un formato propio, `valor-interrogation/1`, que valida el motor (Tasks 7 y 8).** La spec dice qué se guarda pero no cómo, y sin formato no hay regla que comprobar. Las decisiones que no están en la spec: (a) los textos libres del registro (preguntas, respuestas, tesis, posturas, cambios, motivos) **no llevan cifras**: entran en una tabla del motor, cuyas cifras `check-note` da por buenas byte a byte, así que una cifra ahí saltaría las comprobaciones; la cifra va en la prueba (`{"kind": "valor", …}`); (b) cada pregunta se ancla a un texto que está tal cual en la nota interrogada, guardada aparte (`<nota>.audited.md`, con su hash); (c) una respuesta *no lo sé* no va al juez (no afirma nada que juzgar) y lleva el texto que pasa a la sección 10, que la orden busca allí; (d) el resultado final no lo escribe nadie: lo calcula el motor de las rondas y los dictámenes (`final_outcome`); (e) la pregunta obligatoria de un override o una lectura que ya no está en la corrida solo vale si acabó en *no lo sé* (se retiró por eso).
8. **La sección 11 es una tabla del motor, `interrogation`, que escribe `valor interrogation` en la corrida (Task 9).** La orden valida el registro contra la nota y la corrida, se niega mientras quede en la corrida un override o una lectura que el interrogatorio rebajó a *no lo sé* (`override_not_removed`, `basis_reading_not_removed`), y si todo está bien añade la tabla a `tables`, a `order` y a `required`. La nota la pega con `{{valor-table:interrogation}}`, `render-note` la pone y `check-note` la compara byte a byte y la exige. Un `report-tables --run` nuevo la borra (la corrida es otra): hay que repetir la validación, que es lo que la spec manda.
9. **Los auditores trabajan sobre una copia hecha por el motor (`valor audit-copy`, Task 10).** La nota, la corrida con las rutas de los textos reescritas a la copia, `check.json`, el texto de cada documento y de cada instantánea, y, si se pide, una copia de la base de datos para las órdenes de solo lectura (`VALOR_DATA_DIR=<copia>/data VALOR_OFFLINE=1`). Nunca la configuración, nunca la bóveda; la orden se niega a copiar a una carpeta que no está vacía y comprueba que las citas siguen verificándose en la copia.
10. **Las páginas del PDF las renderiza el motor (`valor pdf-pages`, Task 11)**, para que la revisión visual no dependa de herramientas de la máquina: un PNG por página y una hoja de contactos, a una resolución fija. El registro de la revisión es `<informe>.review.json` (`valor-review/1`): una entrada por página del `pdfcheck.json`, los defectos encontrados, qué se cambió y `ok`. `check-delivery` lo exige.
11. **La entrega tiene una puerta del motor, `valor check-delivery <nota> <run>` (Task 12).** No sustituye a ninguna comprobación: lee lo que dejaron las demás y dice qué falta, por `code`: las doce secciones de la plantilla en su orden, las tablas que la plantilla exige (`summary_figures`, `sources`, `unknowns`, `interrogation`, y `overrides` si hay), las claves de juicio obligatorias, ningún hueco de la plantilla sin rellenar, ninguna tabla escrita a mano, ninguna URL desnuda, la línea «Sin precio objetivo ni veredicto: la decisión es tuya», cada informe que reexpresa citado en la nota, ninguna URL externa sin instantánea (sin ella no hay nivel), `check.json`, el PDF, su `pdfcheck.json` y la revisión visual, todos de esta nota y esta corrida, y el nombre `<Empresa> (<TICKER>) <AAAA-MM-DD>`.
12. **El contrato entre la skill y el motor es un fichero, `contract.toml` (Task 13).** Las órdenes, opciones, campos de JSON y códigos de error que la skill usa. Una prueba lo compara con `build_parser()`, con la salida real de cada orden sobre los datos congelados de Apple y con los códigos que el código fuente define; otra comprueba que cada `valor <orden>` y cada `--opción` escritos en los ficheros de la skill están en el contrato.
13. **El banco de pruebas del interrogatorio es un mundo cerrado (Task 16).** Cuatro casos sobre la corrida congelada de Apple y unas fuentes de prueba escritas en el propio banco (instantáneas sembradas sin red): un foso inventado, una cita recortada que invierte su sentido, una tendencia en el año equivocado sin número, y una afirmación sólida con su cita que un auditor ataca. Los auditores del banco no buscan en la web: lo que tienen que encontrar está en la copia, y así un resultado no depende de lo que haya en internet ese día. La herramienta prepara los casos (sin red, aquí) y puntúa los registros que deja la sesión (sin red, aquí); la ejecución, con modelos, es de la Task 18.
14. **La empresa del primer análisis real la elige Josemi (Task 18)**, con estas condiciones: no financiera, con 10-K, al menos doce ejercicios en la SEC, ticker de una a cinco letras (para la cotización) y que no sea de las cuatro doradas (Apple, Coca-Cola, Walmart, Micron), para que el análisis vea datos que las pruebas no conocen.

## Review Focus

Siete entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Un foso «presente» con una sola fuente de la empresa no pasa, aunque la cita sea literal.** Es el sesgo más probable de un analista que lee primero la presentación a inversores (Task 4: `test_a_judgement_its_sources_do_not_allow_is_a_finding`, casos `judgement_company_only` y `judgement_d_alone`).
2. **Un interrogatorio no puede saltarse un override.** Si la pregunta obligatoria falta o la hace el auditor que no toca, la sección 11 no se escribe (Task 7: `test_every_override_and_reading_has_its_mandatory_question_from_the_rotating_auditor`), y un override rebajado a *no lo sé* que sigue en la corrida bloquea la orden (Task 9: `test_an_override_the_interrogation_did_not_support_must_be_removed_first`).
3. **El juez no puede llevar una disputa a «no lo sé», ni el analista saltarse la segunda ronda.** El resultado lo calcula el motor (Task 8: `test_the_final_outcome_is_computed_from_the_rounds_never_typed`, `test_a_disputed_verdict_keeps_the_claim_disputed`, `test_an_unsupported_answer_needs_its_second_round_and_there_is_no_third`).
4. **Una cifra no entra en la sección 11 por la puerta de atrás.** La tabla del interrogatorio es del motor y `check-note` la da por buena byte a byte; si un texto libre llevara una cifra, nadie la comprobaría (Task 7: `test_free_text_carries_no_figures`).
5. **Los auditores nunca ven la bóveda ni la configuración, y lo que leen es lo que se comprobó.** La copia no lleva nada de `~/.config` y sus citas siguen verificándose (Task 10: `test_the_copy_holds_what_the_auditors_need_and_nothing_of_the_config`, `test_the_citations_of_the_note_still_verify_in_the_copy`).
6. **Un análisis no se da por entregado sin la revisión visual de todas las páginas.** Un registro de revisión con una página de menos, o de otro PDF, es un hallazgo (Task 12: `test_a_review_that_skips_a_page_or_is_of_another_pdf_blocks_delivery`).
7. **La skill no puede llamar a lo que no existe.** Una orden, una opción o un campo que la skill nombra y la CLI no tiene rompe una prueba (Task 13: `test_every_command_and_option_the_skill_names_exists`, `test_every_json_field_the_skill_reads_is_in_the_real_output`).

## Estado tras el Plan 3

El Plan 3 está fusionado (`27e2117`) y este plan se escribió contra su código real (`src/valor/cli.py` tal como está, no como el Plan 3 lo planeó). Lo que su texto deja desfasado o abierto:

1. **Los comandos que la skill llama existen con estos nombres y argumentos:** `find`, `fetch --years`, `accounts --years --table`, `gaps`, `override … --from --to --reason [--semantic] [--sign]`, `override remove <id>`, `status`, `fx`, `quote [--price --date --currency --source --adr-ratio]`, `metrics [--years --fcf-window --lynch --cost-of-capital]`, `latest`, `compare <empresa> <pares>…`, `graham [--min-revenue-eur]`, `report-tables [--peers … --years --fcf-window --lynch --min-revenue-eur --run]`, `snapshot <url> --run --tier [--published]`, `render-note`, `check-note`, `render-pdf`, `check-pdf`. `pdf-import` no existe todavía (Plan 6) y la skill no lo nombra.
2. **El JSON que la skill lee** está fijado por `tests/test_report_e2e.py` (Plan 3, Task 16) y por la decisión 0007 (el catálogo de errores de `render-pdf` y `check-pdf`). `check-note` guarda `<corrida>.check.json` (`valor-check/1`: `ok`, `note_sha256`, `run_sha256`, `findings[{rule, code, line, token, message}]`, `counts`, `external_unregistered`, `printed_numbers`, `tables{matched, missing}`); `check-pdf` guarda `<pdf>.pdfcheck.json` (`valor-pdfcheck/1`: `ok`, `pages`, `findings[{code, message…}]`, `tables`, `summary_pages`, `report_start`, `landscape_pages`, `fonts_embedded`).
3. **Lo que el Plan 3 dejó para este plan** (su «Lo que este plan deja fuera»): la skill entera; la revisión visual; las notas de juicio bajo un ✓J (Task 6); el nivel de la fuente de `[externa, no verificada: …]` (Task 5 y Task 12, `external_without_tier`); la cobertura de intereses y los CAGR que salen «—» en el resumen (la plantilla manda decirlo, Task 14); la leyenda en inglés (Task 2); los años sueltos, las páginas sin acotar y los nombres con cifras (la lista de autorrevisión de la skill, Task 14); las tablas escritas a mano (Task 12, `hand_table`); los números de la plantilla (Task 14); las URL desnudas y las largas (Task 12, `bare_url`); las entidades con nombre (ya son `entity_not_allowed`; la plantilla lo recuerda).
4. **Lo que los Planes 1 y 2 dejaron para este:** la pregunta obligatoria por override y la retirada de las no respaldadas (Tasks 7 a 9); la lectura de ASC 606 y la bandera `basis_break` que de ella se sigue (Task 3); la nota citada de una reexpresión (Task 12, `restatement_not_cited`, y la plantilla); las etiquetas en español (Task 2); la lectura por el agente de las líneas de papel `display` del gráfico (adquisiciones, recompras, dividendos, dilución), que la guía de investigación manda usar para la asignación de capital (Task 14).
5. **Decisiones:** existen `0001` a `0007`; la nueva es `0008-skill-contract-and-interrogation.md` (Task 17).
6. **`expert-witness` no está en este repositorio.** La spec lo nombra como modelo de plugin y como revisor final; este plan copia su forma (plugin con marketplace local, tres testigos ciegos en modelos distintos) y lo usa en la Task 18, donde está instalado.

## File Structure

| Fichero | Responsabilidad | Tarea |
|---|---|---|
| `runfile.py`, `cli.py` (`cmd_report_tables`, `_overrides_in_force`) | `judgements` en la corrida: overrides, reexpresiones, lecturas | 1 |
| `data/labels_es.toml`, `report.py` (`labels_es`, `label_es`, `in_spanish`), `marks.py` (`LEGEND_ES`), `pdfreport.py`, `pdfcheck.py`, `cli.py` | el informe en español | 2 |
| `readings.py`, `store.py` (`SCHEMA_V3`), `report.py` (`asc606_extra`, `ASC606_READ`), `cli.py` (`basis-reading`, `_analysable`, `gaps`) | la lectura de ASC 606 | 3 |
| `judgements.py`, `notecheck.py` (`_judgements`, regla 7) | los juicios y el nivel de sus fuentes | 4 |
| `data/excluded_sources.toml`, `snapshots.py`, `report.py` (`sources_tables`, `with_sources`, `RUN_ORDER`), `cli.py` (`cmd_report_tables`, `cmd_snapshot`) | fuentes excluidas y la tabla `sources` | 5 |
| `report.py` (`unknowns_tables`, `year_ranges`), `pdfreport.py` (`div.keep`) | la tabla `unknowns`, y el encabezado que viaja con su tabla | 6 |
| `interrogation.py` (estructura) | el registro del interrogatorio: forma, topes, anclas, obligatorias | 7 |
| `interrogation.py` (pruebas, rondas) | pruebas de cada respuesta, rondas, resultado final | 8 |
| `template.py`, `interrogation.py` (tabla), `notes.py` (tablas por su nombre base), `cli.py` (`interrogation`) | `valor interrogation` y la tabla `interrogation` | 9 |
| `auditcopy.py`, `cli.py` (`audit-copy`) | la copia de los auditores | 10 |
| `pdfpages.py`, `cli.py` (`pdf-pages`) | páginas a PNG, hoja de contactos, registro de revisión | 11 |
| `delivery.py`, `cli.py` (`check-delivery`) | la plantilla completa y la puerta de entrega | 12 |
| `.claude-plugin/marketplace.json`, `plugin/.claude-plugin/plugin.json`, `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py` | el plugin y su contrato con el motor | 13 |
| `plugin/skills/value-analyst/templates/note.md`, `plugin/skills/value-analyst/references/research.md`, `references/writing.md` | la plantilla de la nota y las guías de investigación y redacción | 14 |
| `plugin/agents/value-auditor-*.md`, `plugin/agents/value-judge.md`, `plugin/skills/value-analyst/references/interrogation.md`, `templates/interrogation.example.json`, `references/visual-review.md` | auditores, juez y guías del interrogatorio y de la revisión visual | 15 |
| `evals/interrogation/` (casos, fuentes de prueba, `RESULTS.md`), `tools/eval_interrogation.py`, `tests/test_eval_interrogation.py` | el banco de pruebas del interrogatorio | 16 |
| `docs/decisions/0008-skill-contract-and-interrogation.md`, `README.md` | documentación | 17 |
| `evals/interrogation/RESULTS.md`, `docs/decisions/0009-first-us-analysis.md` | **[máquina de Josemi]** resultados en vivo y el primer análisis | 18 |
| `tools/mutations.toml` | filas `p4-1` a `p4-16`, solo se añade | todas menos 17 y 18 |

**Orden y paralelismo.** El orden numérico es el validado. Ficheros compartidos: `cli.py` lo tocan 1, 2, 3, 5, 9, 10, 11 y 12; `report.py`, 2, 3, 5 y 6; `pdfreport.py`, 2 y 6; `interrogation.py`, 7, 8 y 9 (en cadena); las pruebas `test_report_cli.py`, `test_report_golden.py` y `test_golden_peers.py`, 2, 5 y 6 (en ese orden: cada una cambia lo que la anterior dejó). Dependencias: la 1 va primero (la consumen 3, 7, 8, 9 y 12). Tras la 1 pueden ir a la vez, en árboles separados, **2, 3 y 4** (2 y 3 se unen a mano en `report.py` y `cli.py`: tocan funciones distintas, salvo la línea de `accounts` de `cmd_report_tables`, que la 3 toma ya traducida; 4 no comparte fichero con nadie). 10 y 11 esperan a la 9 solo por `cli.py` (insertan su orden delante de `cmd_interrogation`): quien las adelante pone su función delante de `cmd_check_note`. La 5 espera a la 1 y a la 2 (`report.py`, `runfile.py`); la 6 a la 2, la 3 y la 5 (`report.py`). La cadena 7 → 8 → 9 espera a la 1 y puede ir a la vez que 2 a 6 (no comparte fichero con ellas hasta la 9, que toca `cli.py`). La 12 espera a 4, 5, 6, 9 y 11. La 13 espera a todas las del motor (1 a 12): su prueba de contrato corre cada orden. 14 y 15 esperan a la 13 y pueden ir a la vez (ficheros distintos de `plugin/`). La 16 espera a 10, 14 y 15. La 17, a todas. La 18 es la última y es **[máquina de Josemi]**.

---
### Task 1: El fichero de la corrida dice qué tiene que responder la nota (`judgements`)

La spec manda que **cada override** sea una pregunta obligatoria del interrogatorio y que una cifra reexpresada lleve «the cited restatement note»; la hoja de ruta del Plan 1 le encarga a este plan «una pregunta obligatoria por override». Hoy la corrida (`valor-run/1`) solo lleva los overrides como una tabla de Markdown (`tables["overrides"]`), y las reexpresiones como otra: el interrogatorio y `check-delivery` (Tasks 7 a 12) tendrían que leer Markdown para saber qué preguntar. Esta tarea los pone en la corrida como datos: `judgements.overrides` (las filas de la Ficha, con su `line_item`), `judgements.restatements` (cada cifra reexpresada con su informe original y el que la reexpresa) y `judgements.basis_readings` (vacía hasta la Task 3).

Decisiones fuera de la spec:

1. **Los overrides de `judgements` son exactamente las filas de la tabla `overrides`** (`_overrides_in_force`: los vigentes y los retirados cuyas cifras aún los llevan, con su `effect`). Así la pregunta obligatoria y la Ficha hablan de los mismos overrides; uno retirado y ya sin cifras no está en ninguna de las dos.
2. **Las reexpresiones salen de las cuentas que imprime el informe** (`restrict_years`, los años de las métricas), no de todo el almacén: la nota solo tiene que citar el informe que reexpresa una cifra que enseña.
3. **Una corrida escrita antes de este plan no tiene `judgements`**, y `judgements_of` la lee como «nada que responder» (una lista vacía de cada clase), igual que una corrida sin instantáneas. Una entrada rota es un error (`RunFileError`), nunca se salta.

**Files:**
- Create: `tests/test_run_judgements.py`
- Modify: `src/valor/runfile.py`, `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `runfile.build_run`, `RunFileError`; `cli._overrides_in_force`, `cmd_report_tables`; `run_support.build_world`, `report_tables`, el mundo `aapl_world` (Plan 3).
- Produces: `runfile.JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings")`, `judgements_of(run) -> dict[str, list[dict]]`, `restated_figures(accounts) -> list[dict]` (cada una `{line_item, fiscal_year, original_document, restated_in}`), el parámetro `judgements=None` de `build_run` y la clave `judgements` de la corrida; cada fila de `_overrides_in_force` lleva además `line_item`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_run_judgements.py`:

````python
"""The run file says what the note must answer for besides its figures: the overrides in force, the
figures a later filing restated and (Task 3) the readings of an accounting-basis change."""

import json

import pytest
from run_support import build_world, report_tables
from test_compare_golden import run_cli

from valor.runfile import JUDGEMENT_KINDS, RunFileError, build_run, judgements_of, restated_figures


def test_a_run_of_apple_lists_its_restated_figures_with_both_reports(aapl_world):
    judgements = judgements_of(aapl_world.run)
    assert list(judgements) == list(JUDGEMENT_KINDS) and judgements["overrides"] == []
    restated = judgements["restatements"]
    assert {"cfo", "other_investing"} <= {r["line_item"] for r in restated}  # FY2017, by later 10-Ks
    assert all(r["restated_in"] and r["original_document"] for r in restated)
    assert {"line_item": "cfo", "fiscal_year": 2017} in [
        {k: r[k] for k in ("line_item", "fiscal_year")} for r in restated]
    assert all(isinstance(r["fiscal_year"], int) for r in restated)


def test_an_override_in_force_is_a_judgement_of_the_run_with_its_line(tmp_path):
    root = tmp_path / "world"
    build_world(root)
    run_cli(root, "override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
            "--to", "2023-09-30", "--reason", "A typo, on purpose")
    path = root / "notes" / "with.json"
    report_tables(root, "--run", str(path))
    listed = judgements_of(json.loads(path.read_text(encoding="utf-8")))["overrides"]
    assert len(listed) == 1
    override = listed[0]
    assert override["id"] == 1 and override["line_item"] == "revenue"
    assert override["key"] == "us-gaap:NoSuchConcept" and override["effect"] == "no_effect"


def test_restated_figures_are_read_from_the_flags_of_the_accounts():
    accounts = {"lines": [{"line_item": "revenue", "values": {
        "2020": {"value": "1", "flags": ["restated"], "detail": {"original_document": "a",
                                                                  "restated_in": "b"}},
        "2021": {"value": "2", "flags": []},
        "2019": {"value": None, "flags": ["restated"]}}}]}
    assert restated_figures(accounts) == [
        {"line_item": "revenue", "fiscal_year": 2020, "original_document": "a", "restated_in": "b"}]


def test_a_run_written_before_has_no_judgements_and_a_damaged_list_is_an_error():
    assert judgements_of({}) == {kind: [] for kind in JUDGEMENT_KINDS}
    with pytest.raises(RunFileError, match="judgements.overrides"):
        judgements_of({"judgements": {"overrides": "1"}})
    with pytest.raises(RunFileError, match="judgements.restatements"):
        judgements_of({"judgements": {"restatements": [{"line_item": "cfo"}, "2019"]}})
    with pytest.raises(RunFileError, match="must be an object"):
        judgements_of({"judgements": []})


def test_build_run_always_writes_every_kind():
    built = build_run(company="X", ticker=None, company_id="x", as_of="2026-10-22", params={},
                      order=[], tables={}, references={}, documents=[], snapshots=[], engine="e",
                      judgements={"overrides": [{"id": 1}]})
    assert built["judgements"] == {"overrides": [{"id": 1}], "restatements": [], "basis_readings": []}
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_run_judgements.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'JUDGEMENT_KINDS' from 'valor.runfile'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

En `src/valor/runfile.py`, sustituye:

````python
REQUIRED_TABLES = ("summary_figures", "overrides")
CHECK_SUFFIX = ".check.json"

````

por:

````python
REQUIRED_TABLES = ("summary_figures", "overrides")
CHECK_SUFFIX = ".check.json"
# What the note must answer for, beside its figures: the judgements the engine applied on the skill's
# word (the mapping overrides, the readings of an accounting-basis change) and the figures a later
# filing restated. The interrogation asks one mandatory question for each judgement (Plan 4).
JUDGEMENT_KINDS = ("overrides", "restatements", "basis_readings")

````

En `src/valor/runfile.py`, sustituye:

````python
              snapshots: list[dict[str, Any]], engine: str) -> dict[str, Any]:
    return {"format": RUN_FORMAT, "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "references": references, "documents": documents,
            "snapshots": snapshots}

````

por:

````python
              snapshots: list[dict[str, Any]], engine: str,
              judgements: dict[str, list[dict[str, Any]]] | None = None) -> dict[str, Any]:
    return {"format": RUN_FORMAT, "engine": engine, "company": company, "ticker": ticker,
            "company_id": company_id, "as_of": as_of, "params": params, "order": order,
            "required": [name for name in REQUIRED_TABLES if name in tables],
            "tables": tables, "references": references, "documents": documents,
            "snapshots": snapshots,
            "judgements": {kind: list((judgements or {}).get(kind, ())) for kind in JUDGEMENT_KINDS}}


def judgements_of(run: dict[str, Any]) -> dict[str, list[dict[str, Any]]]:
    """The judgements a run says its note must answer for, by kind; a run written before Plan 4 has
    none of them (an empty list each), and a damaged entry is an error, never skipped."""
    found = run.get("judgements", {})
    if not isinstance(found, dict):
        raise RunFileError(f"'judgements' must be an object, not {type(found).__name__}: run "
                           "`valor report-tables ... --run` again")
    out = {}
    for kind in JUDGEMENT_KINDS:
        items = found.get(kind, [])
        if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):
            raise RunFileError(f"'judgements.{kind}' must be a list of entries: run "
                               "`valor report-tables ... --run` again")
        out[kind] = items
    return out


def restated_figures(accounts: dict[str, Any]) -> list[dict[str, Any]]:
    """Every figure of the accounts a later filing restated, with the two reports: the note cites the
    restating report (spec: "``restated`` with the original value and the cited restatement note")."""
    out = []
    for line in accounts["lines"]:
        for year in sorted(line["values"], key=int):
            cell = line["values"][year]
            if "restated" in (cell.get("flags") or ()) and cell.get("value") is not None:
                detail = cell.get("detail") or {}
                out.append({"line_item": line["line_item"], "fiscal_year": int(year),
                            "original_document": detail.get("original_document"),
                            "restated_in": detail.get("restated_in")})
    return out

````

En `src/valor/cli.py`, sustituye:

````python
    read_json_file,
    sha256_file,

````

por:

````python
    read_json_file,
    restated_figures,
    sha256_file,

````

En `src/valor/cli.py`, sustituye:

````python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    tables = report_tables(analysis, accounts, defensive, recent, comparison,
                           _overrides_in_force(ctx, company, [*main_entry.facts, *interim]))

````

por:

````python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])
    in_force = _overrides_in_force(ctx, company, [*main_entry.facts, *interim])
    tables = report_tables(analysis, accounts, defensive, recent, comparison, in_force)

````

En `src/valor/cli.py`, sustituye:

````python
                engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}"))
        out["run"] = str(path)

````

por:

````python
                engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}",
                judgements={"overrides": in_force, "restatements": restated_figures(accounts)}))
        out["run"] = str(path)

````

En `src/valor/cli.py`, sustituye:

````python
        rows.append({"id": o.id, "key": o.key, "line": ctx.chart.line(o.line_item).label,

````

por:

````python
        rows.append({"id": o.id, "key": o.key, "line_item": o.line_item,
                     "line": ctx.chart.line(o.line_item).label,

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_run_judgements.py
.venv/bin/ruff check -q .
```

Esperado: `5 passed` (la tarea añade 5 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-1"
file = "src/valor/runfile.py"
old = '"judgements": {kind: list((judgements or {}).get(kind, ())) for kind in JUDGEMENT_KINDS}}'
new = '"judgements": {kind: [] for kind in JUDGEMENT_KINDS}}'
tests = ["tests/test_run_judgements.py"]
note = "the run forgets what the note must answer for"

[[mutation]]
task = "p4-1"
file = "src/valor/runfile.py"
old = 'if "restated" in (cell.get("flags") or ()) and cell.get("value") is not None:'
new = 'if cell.get("value") is not None:'
tests = ["tests/test_run_judgements.py"]
note = "every figure is listed as restated"

[[mutation]]
task = "p4-1"
file = "src/valor/runfile.py"
old = 'if not isinstance(items, list) or not all(isinstance(item, dict) for item in items):'
new = 'if not isinstance(items, list):'
tests = ["tests/test_run_judgements.py"]
note = "a damaged entry of the judgements is read as one"

[[mutation]]
task = "p4-1"
file = "src/valor/cli.py"
old = 'judgements={"overrides": in_force, "restatements": restated_figures(accounts),'
new = 'judgements={"overrides": [], "restatements": restated_figures(accounts),'
tests = ["tests/test_run_judgements.py"]
note = "the overrides in force are not judgements of the run"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-1
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/runfile.py src/valor/cli.py tests/test_run_judgements.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(run): the run file lists what the note must answer for (judgements)"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 2: El informe en español: etiquetas de las líneas y leyenda de las marcas

La spec dice «Files in English; reports in Spanish», y el Plan 2 dejó escrito que las etiquetas de las líneas contables están en inglés y que traducirlas «es un cambio de datos sin efecto en las cifras que se decide en el Plan 4 con la skill»; el Plan 3 añadió que la leyenda de las marcas del PDF (`marks.LEGEND`) sale en inglés. Esta tarea traduce las dos cosas para el informe y solo para él.

Decisiones fuera de la spec:

1. **Un fichero de datos aparte, `data/labels_es.toml`, con una etiqueta por línea del plan de cuentas.** No se toca `chart.toml`: ni sus ids, ni su versión (`2026.3`), ni lo que guarda el almacén, así que nada obliga a volver a bajar los datos (`_analysable` compara la versión del plan con la guardada). Una prueba exige que las claves sean exactamente las líneas del plan, sin cifras (una cifra en una etiqueta sería un número para `check-note`) y sin dos iguales.
2. **La traducción se hace en `report-tables`, no en las funciones de las tablas.** `in_spanish(accounts)` devuelve una copia de las cuentas con la etiqueta española de cada línea, y `accounts_tables`, `restatements_tables` y `unknowns_tables` imprimen la etiqueta que traiga la línea. Así las pruebas de `report.py` con líneas hechas a mano no cambian, y `valor accounts` (JSON y `--table`) sigue en inglés, que es lo que lee un desarrollador.
3. **La leyenda del PDF es `marks.LEGEND_ES`**, con las mismas claves y en el mismo orden que `LEGEND`; `pdfreport` la imprime y `pdfcheck` la busca con la misma constante (la decisión 0007: el comprobador importa del maquetador lo que comprueba). `valor accounts --table` sigue con la inglesa.
4. **Cambian bytes de tablas ya fijadas, y solo las etiquetas:** las cuentas, las reexpresiones y la tabla de overrides de toda corrida real. Las pruebas que las fijan con la etiqueta inglesa se actualizan aquí (cinco aserciones en cuatro ficheros); ninguna cifra cambia.

**Files:**
- Create: `src/valor/data/labels_es.toml`, `tests/test_labels.py`
- Modify: `src/valor/report.py`, `src/valor/marks.py`, `src/valor/pdfreport.py`, `src/valor/pdfcheck.py`, `src/valor/cli.py`, `tests/test_golden_peers.py`, `tests/test_report_cli.py`, `tests/test_report_golden.py`, `tests/test_overrides_table_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `chart.load_chart`; `report.accounts_tables`; `marks.LEGEND`; `pdfreport.legend_html`, `pdfcheck.LEGEND_LINE`; `cli.cmd_report_tables`, `_overrides_in_force` (Task 1).
- Produces: `report.labels_es() -> dict[str, str]`, `report.label_es(line_item, label) -> str`, `report.in_spanish(accounts) -> dict`; `marks.LEGEND_ES`. `report-tables` imprime las etiquetas en español.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_labels.py`:

````python
"""The report is in Spanish: every line of the chart has its Spanish label, and the PDF prints the
legend of the marks in Spanish. ``valor accounts`` keeps the English ones."""

import tomllib
from importlib import resources

from valor.chart import load_chart
from valor.marks import LEGEND, LEGEND_ES
from valor.report import accounts_tables, in_spanish, label_es, labels_es


def test_every_line_of_the_chart_has_a_spanish_label_and_nothing_else_does():
    assert set(labels_es()) == set(load_chart().ids())
    assert all(text.strip() == text and text for text in labels_es().values())


def test_the_spanish_labels_are_distinct_and_carry_no_digits():
    texts = list(labels_es().values())
    assert len(set(texts)) == len(texts)  # two lines printed alike would be read as one
    assert not [t for t in texts if any(c.isdigit() for c in t)]  # a digit in a label is a number


def test_the_labels_file_is_versioned():
    data = tomllib.loads(resources.files("valor.data").joinpath("labels_es.toml").read_text(encoding="utf-8"))
    assert data["version"] and set(data) == {"version", "labels"}


def test_the_accounts_in_spanish_print_the_spanish_label_and_keep_everything_else():
    accounts = {"currency": "USD", "fiscal_years": [2023], "lines": [
        {"line_item": "revenue", "label": "Revenue", "statement": "is", "unit": "currency",
         "values": {"2023": {"value": "1000000", "mark": "✓", "status": "official"}}}]}
    spanish = in_spanish(accounts)
    assert spanish["lines"][0] == {**accounts["lines"][0], "label": "Ingresos"}
    assert accounts["lines"][0]["label"] == "Revenue"  # a copy: the answer of `accounts` is not touched
    table = accounts_tables(spanish)["accounts_is"]
    assert "| Ingresos | 1,0 ✓ |" in table and "Revenue" not in table


def test_a_line_the_table_does_not_know_keeps_its_label():
    assert label_es("no_such_line", "Hecha a mano") == "Hecha a mano"
    assert label_es("cfo", "Cash from operations") == "Flujo de caja de explotación"


def test_the_report_of_apple_prints_its_lines_in_spanish(aapl_world):
    tables = aapl_world.run["tables"]
    assert "| Ingresos |" in tables["accounts_is"] and "| Revenue |" not in tables["accounts_is"]
    assert "| Total activo |" in tables["accounts_bs"]


def test_the_spanish_legend_has_the_marks_of_the_english_one_in_the_same_order():
    assert list(LEGEND_ES) == list(LEGEND)
    assert all(LEGEND_ES[k] and LEGEND_ES[k] != LEGEND[k] for k in LEGEND)
````

En `tests/test_golden_peers.py`, sustituye:

````python
        assert cell(tables["accounts_is"], "Revenue", str(year)) == f"{es(APPLE['revenue'][year])} ✓"
    assert cell(tables["accounts_is"], "Revenue", "2025") ==
````

por:

````python
        assert cell(tables["accounts_is"], "Ingresos", str(year)) == f"{es(APPLE['revenue'][year])} ✓"
    assert cell(tables["accounts_is"], "Ingresos", "2025") ==
````

En `tests/test_report_cli.py`, sustituye:

````python
    assert "| Revenue |" in text
````

por:

````python
    assert "| Ingresos |" in text
````

En `tests/test_report_golden.py`, sustituye:

````python
    assert set(footnotes(balance, "| Total liabilities |")) == {"calculada por identidad contable"}
    assert set(footnotes(balance, "| Total assets |")) == set()
    debt = footnotes(balance, "| Short-term financial debt |")
````

por:

````python
    assert set(footnotes(balance, "| Total pasivo |")) == {"calculada por identidad contable"}
    assert set(footnotes(balance, "| Total activo |")) == set()
    debt = footnotes(balance, "| Deuda financiera a corto plazo |")
````

En `tests/test_report_golden.py`, sustituye:

````python
    assert first.count("\n| ") and "| Total assets |" in first and "| Total assets |" not in second
````

por:

````python
    assert first.count("\n| ") and "| Total activo |" in first and "| Total activo |" not in second
````

En `tests/test_overrides_table_cli.py`, sustituye:

````python
    assert "| 1 | us-gaap:NoSuchConcept | Revenue | 2019-09-28 a 2023-09-30 | sí | sin efecto [1] " \
````

por:

````python
    assert "| 1 | us-gaap:NoSuchConcept | Ingresos | 2019-09-28 a 2023-09-30 | sí | sin efecto [1] " \
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_labels.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'LEGEND_ES' from 'valor.marks'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/data/labels_es.toml`:

````toml
# The Spanish label of each line of the chart, as the report prints it (spec: "reports in Spanish").
# Presentation only: the chart (chart.toml), its ids and its English labels stay as they are, and so
# does `valor accounts`. One entry per line of the chart, no more and no fewer (tests/test_labels.py).

version = "2026.1"

[labels]
revenue = "Ingresos"
cost_of_sales = "Coste de ventas"
gross_profit = "Beneficio bruto"
sga = "Gastos de venta, generales y de administración"
rnd = "Investigación y desarrollo"
dep_ppe = "Depreciación del inmovilizado material"
dep_rou = "Depreciación de activos por derecho de uso"
amort_acquired_intangibles = "Amortización de intangibles adquiridos"
amort_other = "Otras amortizaciones"
da_total = "Depreciación y amortización (conjunta)"
other_operating = "Otras partidas de explotación"
ebit = "EBIT (resultado de explotación)"
interest_expense_debt = "Gasto por intereses de la deuda financiera"
lease_interest = "Intereses de arrendamientos"
other_finance_costs = "Otros gastos financieros"
finance_income = "Ingresos financieros"
associates_share = "Participación en asociadas"
pretax_profit = "Beneficio antes de impuestos"
income_tax = "Impuesto sobre beneficios"
discontinued_ops = "Operaciones interrumpidas"
net_profit = "Beneficio neto"
minorities_pl = "Beneficio atribuido a minoritarios"
net_profit_attrib = "Beneficio neto atribuido"
eps_basic = "BPA básico"
eps_diluted = "BPA diluido"
shares_basic = "Acciones medias ponderadas, básicas"
shares_diluted = "Acciones medias ponderadas, diluidas"
dps = "Dividendo por acción"
cash = "Efectivo y equivalentes"
liquid_investments = "Depósitos, letras y fondos monetarios"
marketable_current = "Valores negociables, corrientes"
marketable_noncurrent = "Valores negociables, no corrientes"
restricted_cash = "Efectivo restringido (no es caja)"
client_funds_assets = "Efectivo e inversiones de clientes (no es caja)"
trade_receivables = "Deudores comerciales"
inventories = "Existencias"
other_current_assets = "Otros activos corrientes"
total_current_assets = "Total activo corriente"
ppe_net = "Inmovilizado material, neto"
ppe_gross = "Inmovilizado material, bruto"
rou_assets = "Activos por derecho de uso (arrendamientos financieros en US GAAP)"
goodwill = "Fondo de comercio"
other_intangibles = "Otros intangibles"
associates_investments = "Inversiones en asociadas"
other_noncurrent_assets = "Otros activos no corrientes"
total_assets = "Total activo"
trade_payables = "Acreedores comerciales"
st_debt = "Deuda financiera a corto plazo"
commercial_paper = "Pagarés de empresa"
st_borrowings_total = "Préstamos a corto plazo, total (pagarés incluidos)"
st_borrowings_other = "Préstamos a corto plazo distintos de pagarés"
lt_debt_current = "Vencimientos corrientes de la deuda a largo plazo"
lease_current = "Pasivos por arrendamiento corrientes (financieros en US GAAP)"
other_current_liabilities = "Otros pasivos corrientes"
total_current_liabilities = "Total pasivo corriente"
lt_debt = "Deuda financiera a largo plazo"
lease_noncurrent = "Pasivos por arrendamiento no corrientes (financieros en US GAAP)"
pension_deficit = "Déficit de pensiones"
provisions = "Provisiones"
other_noncurrent_liabilities = "Otros pasivos no corrientes"
client_funds_obligations = "Obligaciones con clientes, vales y tarjetas en circulación (no es deuda financiera)"
total_liabilities = "Total pasivo"
temporary_equity = "Patrimonio temporal (mezzanine), p. ej. minoritarios rescatables"
equity_attrib = "Patrimonio atribuido"
minorities_bs = "Minoritarios"
total_equity = "Patrimonio neto total"
total_liabilities_and_equity = "Total pasivo y patrimonio neto"
shares_issued = "Acciones emitidas"
treasury_shares = "Acciones propias"
cfo = "Flujo de caja de explotación"
sbc = "Remuneración en acciones"
capex_ppe = "Inversión en inmovilizado material"
capex_intangibles = "Inversión en intangibles"
acquisitions = "Adquisiciones, netas de caja"
disposals = "Ventas de inmovilizado material"
other_investing = "Otras inversiones"
cfi = "Flujo de caja de inversión"
dividends_paid = "Dividendos pagados"
buybacks = "Recompras de acciones"
share_issuance = "Emisión de acciones"
debt_issued = "Deuda emitida"
debt_repaid = "Deuda amortizada"
lease_principal_paid = "Principal de arrendamientos pagado"
interest_paid = "Intereses pagados"
cff = "Flujo de caja de financiación"
fx_effect = "Efecto del tipo de cambio en la caja"
net_change_cash = "Variación neta de la caja"
cash_cf = "Caja con la restringida (estado de flujos)"
cash_disposal_group = "Caja de un grupo enajenable (fuera del total de flujos)"
````

En `src/valor/report.py`, sustituye:

````python
import re
from collections.abc import Callable, Collection, Iterable, Sequence
from decimal import ROUND_HALF_UP, Context, Decimal
from typing import Any

````

por:

````python
import functools
import re
import tomllib
from collections.abc import Callable, Collection, Iterable, Sequence
from decimal import ROUND_HALF_UP, Context, Decimal
from importlib import resources
from typing import Any

````

En `src/valor/report.py`, sustituye:

````python
def _omitted_name(item: str, cells: Sequence[dict[str, Any] | None]) -> str:
````

por:

````python
@functools.cache
def labels_es() -> dict[str, str]:
    """The Spanish label of every line of the chart (``data/labels_es.toml``): the report is in
    Spanish, the chart and ``valor accounts`` keep their English labels."""
    data = tomllib.loads(resources.files("valor.data").joinpath("labels_es.toml").read_text(encoding="utf-8"))
    return dict(data["labels"])


def label_es(line_item: str, label: str) -> str:
    """The Spanish label of a line of the chart; a line the table does not know keeps ``label``."""
    return labels_es().get(line_item, label)


def in_spanish(accounts: dict[str, Any]) -> dict[str, Any]:
    """The accounts with the Spanish label of each line, as the report prints them (``report-tables``
    calls it; the tables themselves print whatever label a line has)."""
    return {**accounts, "lines": [{**line, "label": label_es(line["line_item"], line["label"])}
                                  for line in accounts["lines"]]}


def _omitted_name(item: str, cells: Sequence[dict[str, Any] | None]) -> str:
````

En `src/valor/marks.py`, sustituye:

````python
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}

````

por:

````python
    NO_VALUE: "no value (the reason is in `valor gaps`)",
}

# The same legend in Spanish, as the PDF report prints it on its summary page (the report is in Spanish;
# ``valor accounts --table`` keeps the English one). Same keys, same order.
LEGEND_ES = {
    "✓": "XBRL oficial", "✓!": "oficial, su estado no cumple una identidad contable",
    "Q": "dato de mercado (una cotización, un tipo de cambio o una cifra calculada con ellos)",
    "E": "estimación", "J": "juicio (override o mapeo por criterio)",
    "R": "reexpresada por un informe posterior", "G": "puerta de minoritarios sin comprobar",
    "S": "base por acción de una reexpresión desconocida",
    "N": "no vuelta a informar, con los conceptos de esta línea, por el último informe que presenta "
         "el año: puede estar ahora dentro de otra línea o con otro concepto",
    "M": "media a caballo de un cambio de base contable (el saldo inicial está en la base anterior)",
    NO_VALUE: "sin valor (el motivo, en la nota al pie)",
}

````

En `src/valor/pdfreport.py`, sustituye:

````python
from valor.marks import LEGEND

````

por:

````python
from valor.marks import LEGEND_ES

````

En `src/valor/pdfreport.py`, sustituye:

````python
LEGEND.items())
````

por:

````python
LEGEND_ES.items())
````

En `src/valor/pdfcheck.py`, sustituye:

````python
from valor.marks import LEGEND

````

por:

````python
from valor.marks import LEGEND_ES

````

En `src/valor/pdfcheck.py`, sustituye:

````python
LEGEND.items())
````

por:

````python
LEGEND_ES.items())
````

En `src/valor/cli.py`, sustituye:

````python
from valor.report import report_tables, restrict_years

````

por:

````python
from valor.report import in_spanish, label_es, report_tables, restrict_years

````

En `src/valor/cli.py`, sustituye:

````python
    accounts = restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"])

````

por:

````python
    accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))

````

En `src/valor/cli.py`, sustituye:

````python
                     "line": ctx.chart.line(o.line_item).label,

````

por:

````python
                     "line": label_es(o.line_item, ctx.chart.line(o.line_item).label),

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_labels.py tests/test_golden_peers.py tests/test_report_cli.py tests/test_report_golden.py tests/test_overrides_table_cli.py tests/test_check_pdf_cli.py tests/test_render_pdf_cli.py
.venv/bin/ruff check -q .
```

Esperado: `112 passed` (la tarea añade 7 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-2"
file = "src/valor/report.py"
old = '"label": label_es(line["line_item"], line["label"])}'
new = '"label": line["label"]}'
tests = ["tests/test_labels.py"]
note = "the accounts keep their English labels in the report"

[[mutation]]
task = "p4-2"
file = "src/valor/cli.py"
old = 'accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))'
new = 'accounts = (restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))'
tests = ["tests/test_labels.py", "tests/test_report_cli.py"]
note = "report-tables prints the English labels"

[[mutation]]
task = "p4-2"
file = "src/valor/cli.py"
old = '"line": label_es(o.line_item, ctx.chart.line(o.line_item).label),'
new = '"line": ctx.chart.line(o.line_item).label,'
tests = ["tests/test_overrides_table_cli.py"]
note = "the overrides table names the line in English"

[[mutation]]
task = "p4-2"
file = "src/valor/pdfreport.py"
old = '''from valor.marks import LEGEND_ES
'''
new = '''from valor.marks import LEGEND as LEGEND_ES
'''
tests = ["tests/test_render_pdf_cli.py", "tests/test_check_pdf_cli.py"]
note = "the PDF prints the English legend while check-pdf looks for the Spanish one"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-2
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/data/labels_es.toml src/valor/report.py src/valor/marks.py src/valor/pdfreport.py src/valor/pdfcheck.py src/valor/cli.py tests/test_labels.py tests/test_golden_peers.py tests/test_report_cli.py tests/test_report_golden.py tests/test_overrides_table_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the report in Spanish, line labels and the legend of the marks"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 3: ASC 606: la lectura de la skill, citada y comprobada (`valor basis-reading`)

El Plan 2 registró el único cambio de base que se ve en las etiquetas (ASC 842) y dejó ASC 606 para este plan: «ASC 606 (ingresos) y otros cambios no se detectan por etiquetas y quedan aplazados al Plan 4 (lectura de las políticas contables por la skill)», y en las tablas «la lectura de las políticas de cada empresa para decir *si* hubo ajuste, y la bandera `basis_break` en las cifras, siguen siendo del Plan 4». Hoy toda tabla cuyos años cruzan 2018 lleva un aviso genérico. Esta tarea da a la skill una orden para dejar escrito lo que leyó, con la cita que el motor comprueba, y hace que el motor la use.

Decisiones fuera de la spec:

1. **Una lectura es un juicio citado, como un override, y se aplica sin aprobación.** `valor basis-reading <empresa> asc606 --first-year FY --method full_retrospective|modified_retrospective|not_material --document <accession> --section "<sección>" --quote "<texto>" --reason "<texto>"`. El motor solo comprueba que la cita está en la sección citada de un informe que guardó (la misma `citations.verify` de la regla 3 de `check-note`); si no está, no se guarda (`citation_quote_not_found`, `citation_quote_elsewhere`, `reading_unknown_document`). `valor basis-reading remove <id>` la retira. Una en vigor por empresa y evento (`reading_exists`). Va en `judgements.basis_readings` de la corrida y el interrogatorio le dedica una pregunta obligatoria (Task 7).
2. **Se guarda en el almacén (migración 3, tabla `basis_reading`) y surte efecto en el siguiente `report-tables`, sin `fetch`:** no cambia ninguna cifra guardada, solo cómo se leen.
3. **Efectos.** (a) La línea de ASC 606 de las tablas pasa a decir qué se leyó (el método, el informe y la sección) y usa el año de la lectura, no 2018 (Apple adoptó en su FY2019). (b) El método retrospectivo modificado añade un evento `asc606` al registro de cambios de base del año de adopción, con las líneas de balance de las medias (activo total, pasivo corriente, pasivo total, patrimonio): la media de ese año y el anterior lleva `M`, como con ASC 842. (c) El completo reexpresó los comparativos (el motor ya usa el valor reexpresado, marca `R`) y «sin efecto material» no rompe nada: ninguno añade evento.
4. **Los años posibles de adopción son 2017 a 2019** (obligatoria para ejercicios que empiezan después del 15 de diciembre de 2017; adopción anticipada un año antes). Un año fuera es un error de uso, no un juicio.

**Files:**
- Create: `src/valor/readings.py`, `tests/test_basis_reading.py`
- Modify: `src/valor/store.py`, `src/valor/report.py`, `src/valor/cli.py`, `tests/test_store.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `citations.Source`, `verify`, `sources_of`; `runfile.document_entries`; `store.Store`, `Company`, `MIGRATIONS`; `report.asc606_extra`, `crosses_asc606`, `ASC606_NOTE`; `calc.Grid.average` (lee `basis_events`); `cli._analysable`, `cmd_gaps`, `cmd_report_tables`; Task 1 (`judgements`).
- Produces: `valor.readings`: `EVENTS`, `METHODS`, `ASC606_LINES`, `ReadingError(code)`, `BasisReading` (`as_entry()`), `add_reading`, `get_reading`, `remove_reading`, `readings_for`, `basis_events_of`, `with_readings`. `store.SCHEMA_V3`. `report.ASC606_READ` y el parámetro `reading` de `asc606_extra` y `first` de `crosses_asc606`. La orden `valor basis-reading` y su `remove`; `valor gaps` lista `basis_readings`; `report-tables --run` escribe `judgements.basis_readings`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_basis_reading.py`:

````python
"""``valor basis-reading``: the skill's reading of ASC 606 in a stored filing, checked against its text,
listed in the run and said in the tables (Plan 4)."""

import hashlib
import json

import pytest
from run_support import APPLE, build_world, report_tables
from test_compare_golden import run_cli

from valor.cli import main
from valor.store import Document, Store

ADOPTION = "0000320193-19-000119"
POLICY = """Item 8. Financial Statements and Supplementary Data
Note 1 - Summary of Significant Accounting Policies
Revenue Recognition
The Company adopted the new revenue standard at the beginning of its first quarter of 2019
using the modified retrospective transition method, and the prior periods were not restated.
Note 2 - Revenue
Net sales disaggregated by significant products and services were as follows.
"""
QUOTE = "using the modified retrospective transition method, and the prior periods were not restated"


def env(root):
    return {"VALOR_DATA_DIR": str(root), "VALOR_OFFLINE": "1", "VALOR_SEC_USER_AGENT": "Test t@example.com"}


@pytest.fixture
def world(tmp_path):
    """Apple from the frozen cache, with its FY2019 10-K stored as text (the golden cache keeps only
    the figures of the filings, so the policy note is written here)."""
    root = tmp_path / "world"
    build_world(root)
    text = root / "documents" / "policy.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(root / "valor.sqlite")
    store.upsert_document(Document(
        url="https://www.sec.gov/Archives/edgar/data/320193/000032019319000119/a10-k2019.htm",
        company_id=APPLE, kind="sec_filing", raw_path=str(text), text_path=str(text),
        sha256=hashlib.sha256(text.read_bytes()).hexdigest(), fetched_on="2026-10-21",
        accession=ADOPTION, filed="2019-10-31"))
    store.close()
    return root


def record(root, capsys, *extra, method="modified_retrospective", quote=QUOTE, section="Note 1"):
    capsys.readouterr()
    code = main(["basis-reading", "AAPL", "asc606", "--first-year", "2019", "--method", method,
                 "--document", ADOPTION, "--section", section, "--quote", quote,
                 "--reason", "Read in the policy note of the adoption year", *extra], env=env(root))
    return code, json.loads(capsys.readouterr().out)


def test_a_reading_whose_quotation_is_in_the_filing_is_recorded_and_listed(world, capsys):
    code, out = record(world, capsys)
    assert code == 0 and out["id"] == 1 and out["method"] == "modified_retrospective"
    assert "basis-reading remove 1" in out["next"]
    gaps = run_cli(world, "gaps", "AAPL")
    assert [(r["id"], r["event"], r["removed_at"]) for r in gaps["basis_readings"]] == [(1, "asc606", None)]


def test_the_run_lists_the_reading_and_the_tables_say_what_was_read(world, capsys):
    record(world, capsys)
    path = world / "notes" / "r.json"
    report_tables(world, "--run", str(path))
    run = json.loads(path.read_text(encoding="utf-8"))
    (reading,) = run["judgements"]["basis_readings"]
    assert (reading["document"], reading["first_fiscal_year"], reading["quote"]) == (ADOPTION, 2019, QUOTE)
    line = ("ASC 606 (ingresos de contratos con clientes) adoptada en FY2019 por el método retrospectivo "
            f"modificado ({ADOPTION}, Note 1): los años anteriores no se reexpresaron")
    assert line in run["tables"]["accounts_is"] and line in run["tables"]["metrics_growth"]
    assert "los años cruzan esa adopción" not in run["tables"]["accounts_is"]
    assert "ASC 606" not in run["tables"]["summary_figures"]  # its five years (2021-2025) do not cross 2019


def test_a_modified_adoption_marks_the_average_whose_opening_balance_is_on_the_old_basis(world, capsys):
    before = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    record(world, capsys)
    after = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    assert "M" not in before["mark"] and after["mark"].endswith("M") and after["value"] == before["value"]
    assert "basis_break:asc606@2019" in after["notes"]
    later = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2020"]
    assert "M" not in later["mark"]  # 2019 and 2020 are both on the new basis


def test_a_full_adoption_adds_no_event_and_says_the_comparatives_were_restated(world, capsys):
    record(world, capsys, method="full_retrospective", quote="the prior periods were not restated")
    roe = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    assert "M" not in roe["mark"]
    path = world / "notes" / "f.json"
    report_tables(world, "--run", str(path))
    assert "por el método retrospectivo completo" in json.loads(path.read_text(encoding="utf-8"))[
        "tables"]["accounts_is"]


@pytest.mark.parametrize("quote, section, code", [
    ("using the full retrospective transition method, and the prior periods were restated", "Note 1",
     "citation_quote_not_found"),
    (QUOTE, "Note 2", "citation_quote_elsewhere"),
])
def test_a_quotation_that_is_not_where_the_reading_says_is_refused_and_nothing_is_stored(
        world, capsys, quote, section, code):
    status, out = record(world, capsys, quote=quote, section=section)
    assert status == 1 and out["error"] == code
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


def test_a_reading_needs_a_stored_filing_a_known_method_and_a_possible_year(world, capsys):
    capsys.readouterr()
    base = ["basis-reading", "AAPL", "asc606", "--section", "Note 1", "--quote", QUOTE, "--reason", "r"]
    modified = ["--method", "modified_retrospective"]
    cases = [(["--first-year", "2019", *modified, "--document", "0000000000-00-000000"],
              "reading_unknown_document"),
             (["--first-year", "2019", "--method", "guessed", "--document", ADOPTION], "usage"),
             (["--first-year", "2021", *modified, "--document", ADOPTION], "usage"),
             (["--method", "modified_retrospective", "--document", ADOPTION], "usage")]
    for extra, code in cases:
        assert main([*base, *extra], env=env(world)) == 1
        assert json.loads(capsys.readouterr().out)["error"] == code, extra
    assert main(["basis-reading", "AAPL", "ifrs16", "--first-year", "2019", "--method", "not_material",
                 "--document", ADOPTION, "--section", "Note 1", "--quote", QUOTE, "--reason", "r"],
                env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"


def test_one_reading_in_force_per_event_and_a_removed_one_frees_it(world, capsys):
    record(world, capsys)
    code, out = record(world, capsys)
    assert code == 1 and out["error"] == "reading_exists"
    capsys.readouterr()
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 0
    assert json.loads(capsys.readouterr().out)["removed_at"]
    assert main(["basis-reading", "remove", "1"], env=env(world)) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "reading_not_found"
    code, out = record(world, capsys)
    assert code == 0 and out["id"] == 2
    path = world / "notes" / "two.json"
    report_tables(world, "--run", str(path))
    listed = json.loads(path.read_text(encoding="utf-8"))["judgements"]["basis_readings"]
    assert [r["id"] for r in listed] == [2]
````

En `tests/test_store.py`, sustituye:

````python
    assert s.schema_version == len(store_module.MIGRATIONS) == 2

````

por:

````python
    assert s.schema_version == len(store_module.MIGRATIONS) == 3

````

En `tests/test_store.py`, sustituye:

````python
    assert upgraded.schema_version == 3
    assert upgraded.company("OLD")
````

por:

````python
    assert upgraded.schema_version == 4
    assert upgraded.company("OLD")
````

En `tests/test_store.py`, sustituye:

````python
    assert Store(path).schema_version == 3  # and a second open does not migrate again
````

por:

````python
    assert Store(path).schema_version == 4  # and a second open does not migrate again
````

En `tests/test_store.py`, sustituye:

````python
    assert reopened.schema_version == 3

````

por:

````python
    assert reopened.schema_version == 4

````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_reading.py
```

Esperado: `8 failed`; el primer error: `assert (1 == 0)`. Las ocho fallan porque `basis-reading` no es una orden (`main` devuelve 1 con `usage`); `test_store.py` falla además porque el esquema sigue en la versión 2.

- [ ] **Step 3: Implementar**

Fichero `src/valor/readings.py`:

````python
"""Readings of an accounting-basis change the tags do not show: what the skill read in a filing's
accounting policies, cited and checked against the stored text of that filing.

ASC 606 (revenue from contracts with customers) is not tagged as an event: whether a company restated
its comparatives (full retrospective method), only its opening equity (modified retrospective) or
found no material effect is written in its accounting-policy note. The skill reads it and records it
with ``valor basis-reading``; the engine checks that the quotation is in the cited section of a filing
it stored, and nothing else. A reading is a judgement (the skill's, on the filer's words): the run
lists it, and the interrogation asks one mandatory question about it. It takes effect at the next
``report-tables`` (no ``fetch``): the ASC 606 line of the tables says what was read, and a modified
retrospective adoption becomes an event of the basis register, so that an average whose opening
balance is on the old basis carries M.
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from valor.citations import Source, verify
from valor.store import Company, Store

EVENTS = {"asc606": (2017, 2019)}  # the fiscal years an adoption can fall in (early adoption: 2017)
METHODS = ("full_retrospective", "modified_retrospective", "not_material")
# The balance lines of the averages (ROE, ROCE, ROIC) that an ASC 606 adoption by the modified method
# adjusts at its opening date: the contract assets and liabilities are in the totals, and the
# cumulative effect goes to retained earnings.
ASC606_LINES = ("total_assets", "total_current_liabilities", "total_liabilities", "equity_attrib",
                "total_equity")


class ReadingError(ValueError):
    """A reading that cannot be recorded or removed; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


@dataclass(frozen=True)
class BasisReading:
    id: int
    company_id: str
    event: str
    first_fiscal_year: int
    method: str
    document: str
    section: str
    quote: str
    reason: str
    created_at: str
    removed_at: str | None = None

    @property
    def active(self) -> bool:
        return self.removed_at is None

    def as_entry(self) -> dict[str, Any]:
        """What the run file lists of it (``judgements.basis_readings``)."""
        return {"id": self.id, "event": self.event, "first_fiscal_year": self.first_fiscal_year,
                "method": self.method, "document": self.document, "section": self.section,
                "quote": self.quote, "reason": self.reason}


def add_reading(store: Store, sources: dict[str, Source], *, company_id: str, event: str,
                first_fiscal_year: int, method: str, document: str, section: str, quote: str,
                reason: str, now: datetime | None = None) -> BasisReading:
    """Record a reading after checking its quotation against the stored filing it cites."""
    if event not in EVENTS:
        raise ReadingError("usage", f"unknown event {event!r}: one of {', '.join(EVENTS)}")
    if method not in METHODS:
        raise ReadingError("usage", f"--method must be one of {', '.join(METHODS)}, not {method!r}")
    low, high = EVENTS[event]
    if not low <= first_fiscal_year <= high:
        raise ReadingError("usage", f"{event} cannot be first applied in fiscal year {first_fiscal_year} "
                                    f"(only {low} to {high})")
    if not reason.strip() or not section.strip():
        raise ReadingError("usage", "a reading needs the section it was read in and a justification")
    source = sources.get(document)
    if source is None or source.kind == "web":
        raise ReadingError("reading_unknown_document", f"{document!r} is not a filing stored for this "
                                                       "company: cite the filing the policy is in")
    problem = verify(quote, source, section)
    if problem is not None:
        raise ReadingError(problem[0], f"the quotation is not where the reading says: {problem[1]}")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    try:
        with store.transaction() as db:
            cur = db.execute(
                """INSERT INTO basis_reading (company_id, event, first_fiscal_year, method, document,
                       section, quote, reason, created_at) VALUES (?,?,?,?,?,?,?,?,?)""",
                (company_id, event, first_fiscal_year, method, document, section.strip(),
                 " ".join(quote.split()), reason.strip(), stamp))
    except sqlite3.IntegrityError as exc:
        raise ReadingError("reading_exists", f"there is already a reading of {event} for this company: "
                                             "remove it first (`valor basis-reading remove <id>`)") from exc
    assert cur.lastrowid is not None
    return get_reading(store, cur.lastrowid)


def get_reading(store: Store, reading_id: int) -> BasisReading:
    row = store.conn.execute("SELECT * FROM basis_reading WHERE id = ?", (reading_id,)).fetchone()
    if row is None:
        raise ReadingError("reading_not_found", f"no basis reading with id {reading_id}")
    return BasisReading(**dict(row))


def remove_reading(store: Store, reading_id: int, *, now: datetime | None = None) -> BasisReading:
    current = get_reading(store, reading_id)
    if not current.active:
        raise ReadingError("reading_not_found", f"basis reading {reading_id} was already removed")
    stamp = (now or datetime.now()).isoformat(timespec="seconds")
    with store.transaction() as db:
        db.execute("UPDATE basis_reading SET removed_at = ? WHERE id = ? AND removed_at IS NULL",
                   (stamp, reading_id))
    return get_reading(store, reading_id)


def readings_for(store: Store, company_id: str, *, include_removed: bool = False) -> list[BasisReading]:
    sql = "SELECT * FROM basis_reading WHERE company_id = ?"
    if not include_removed:
        sql += " AND removed_at IS NULL"
    return [BasisReading(**dict(r)) for r in store.conn.execute(sql + " ORDER BY id", (company_id,))]


def basis_events_of(readings: list[BasisReading]) -> list[dict[str, Any]]:
    """The events of the basis register a set of readings adds: an adoption by the modified method
    adjusted the opening balances of its first year, so the average of that year and the one before
    straddles the change. The full method restated the comparatives and adds none here (the restated
    values come from the later filing, marked R); no material effect adds none."""
    return [{"id": r.event, "first_fiscal_year": r.first_fiscal_year, "lines": list(ASC606_LINES),
             "evidence": f"basis reading {r.id}: {r.document}, {r.section}"}
            for r in readings if r.active and r.method == "modified_retrospective"]


def with_readings(company: Company, readings: list[BasisReading]) -> Company:
    """The company with the events of its readings added to its basis register (an event the tags
    already showed is not added twice)."""
    detail = dict(company.detail or {})
    events = list(detail.get("basis_events", ()))
    known = {e["id"] for e in events}
    events += [e for e in basis_events_of(readings) if e["id"] not in known]
    return replace(company, detail={**detail, "basis_events": events})
````

En `src/valor/store.py`, sustituye:

````python
MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2]
````

por:

````python
# Plan 4: the skill's reading of an accounting-basis change the tags do not show (ASC 606), with the
# filing, the section and the quotation it was read in (``valor basis-reading``). One in force per event.
SCHEMA_V3 = """
CREATE TABLE IF NOT EXISTS basis_reading (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    company_id TEXT NOT NULL REFERENCES company(company_id),
    event TEXT NOT NULL,
    first_fiscal_year INTEGER NOT NULL,
    method TEXT NOT NULL,
    document TEXT NOT NULL,
    section TEXT NOT NULL,
    quote TEXT NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL,
    removed_at TEXT
);
CREATE UNIQUE INDEX IF NOT EXISTS basis_reading_event
    ON basis_reading (company_id, event) WHERE removed_at IS NULL;
"""

MIGRATIONS: list[str] = [SCHEMA_V1, SCHEMA_V2, SCHEMA_V3]
````

En `src/valor/report.py`, sustituye:

````python
def crosses_asc606(years: Iterable[int]) -> bool:
    """True if the years start before ASC 606 (2018) and reach it; a window that starts in 2018
    is already all on the new basis. Only the visible warning: whether a company adjusted its
    figures is for the accounting-policy reading (Plan 4)."""
    found = list(years)
    return bool(found) and min(found) < ASC606_YEAR <= max(found)


def asc606_extra(years: Iterable[int]) -> list[str]:
    return [ASC606_NOTE] if crosses_asc606(years) else []



````

por:

````python
def crosses_asc606(years: Iterable[int], first: int = ASC606_YEAR) -> bool:
    """True if the years start before the first year of ASC 606 (2018, or the year the company's
    reading gives) and reach it; a window that starts in that year is already all on the new basis."""
    found = list(years)
    return bool(found) and min(found) < first <= max(found)


# What the line says once the skill has read the company's accounting policy (``valor basis-reading``).
ASC606_READ = {
    "modified_retrospective": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year} por el método retrospectivo "
        "modificado ({document}, {section}): los años anteriores no se reexpresaron, así que las cifras de "
        "ingresos, y las que se calculan con ellas, no son comparables entre antes y después"),
    "full_retrospective": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year} por el método retrospectivo "
        "completo ({document}, {section}): el informe de adopción reexpresó sus años comparativos (R "
        "donde cambiaron); los anteriores a ellos siguen en la base antigua"),
    "not_material": (
        "ASC 606 (ingresos de contratos con clientes) adoptada en FY{year}; según el informe de adopción "
        "({document}, {section}) su efecto no fue material"),
}


def asc606_extra(years: Iterable[int], reading: dict[str, Any] | None = None) -> list[str]:
    """The ASC 606 line of a table whose years cross the adoption: the generic warning, or, when the
    skill has read the company's policy (``reading``, an entry of ``judgements.basis_readings``), what
    it read, with the filing and the section it was read in."""
    if reading is None:
        return [ASC606_NOTE] if crosses_asc606(years) else []
    if not crosses_asc606(years, int(reading["first_fiscal_year"])):
        return []
    return [ASC606_READ[reading["method"]].format(year=reading["first_fiscal_year"],
                                                  document=clean(reading["document"]),
                                                  section=clean(reading["section"]))]



````

En `src/valor/report.py`, sustituye:

````python
             *_balance_lines(ev_based), *asc606_extra(years)]
    return table("summary_figures"
````

por:

````python
             *_balance_lines(ev_based), *asc606_extra(years, analysis.get("asc606"))]
    return table("summary_figures"
````

En `src/valor/report.py`, sustituye:

````python
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({_units
````

por:

````python
            extra += asc606_extra((int(y) for y in years), accounts.get("asc606"))
        out |= paged(name, f"{title} ({_units
````

En `src/valor/report.py`, sustituye:

````python
            extra += asc606_extra(int(y) for y in years)
        out |= paged(name, f"{title} ({unit})"
````

por:

````python
            extra += asc606_extra((int(y) for y in years), analysis.get("asc606"))
        out |= paged(name, f"{title} ({unit})"
````

En `src/valor/report.py`, sustituye:

````python
                 [STDEV_NOTE, *asc606_extra(years)])
````

por:

````python
                 [STDEV_NOTE, *asc606_extra(years, analysis.get("asc606"))])
````

En `src/valor/report.py`, sustituye:

````python
             *asc606_extra(years)]
    return table("market"
````

por:

````python
             *asc606_extra(years, analysis.get("asc606"))]
    return table("market"
````

En `src/valor/cli.py`, sustituye:

````python
from valor.chart import Mapping as ChartMapping

````

por:

````python
from valor.chart import Mapping as ChartMapping
from valor.citations import sources_of

````

En `src/valor/cli.py`, sustituye:

````python
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec

````

por:

````python
from valor.pipeline import NoAnnualReports, OutOfScope, fetch_sec
from valor.readings import ReadingError, add_reading, readings_for, remove_reading, with_readings

````

En `src/valor/cli.py`, sustituye:

````python
                                     f"/ mapping {ctx.mapping.version})")
    return company

````

por:

````python
                                     f"/ mapping {ctx.mapping.version})")
    return with_readings(company, readings_for(ctx.store, company.company_id))

````

En `src/valor/cli.py`, sustituye:

````python
        "overrides": [_override_row(o, effects[o.id]) for o in overrides_for(
            ctx.store, company.company_id, include_removed=True)],
    })

````

por:

````python
        "overrides": [_override_row(o, effects[o.id]) for o in overrides_for(
            ctx.store, company.company_id, include_removed=True)],
        "basis_readings": [dict(r.__dict__) for r in readings_for(ctx.store, company.company_id,
                                                                 include_removed=True)],
    })

````

En `src/valor/cli.py`, sustituye:

````python
def _override_row(o: Override, effect: dict[str, Any] | None = None) -> dict[str, Any]:
````

por:

````python
BASIS_READING_USAGE = ('usage: valor basis-reading <company> asc606 --first-year <FY> --method '
                       'full_retrospective|modified_retrospective|not_material --document <id> '
                       '--section "<section>" --quote "<text>" --reason "<text>"; '
                       'or: valor basis-reading remove <id>')


def cmd_basis_reading(ctx: Context, args: argparse.Namespace) -> None:
    """Write command: record what the skill read of an accounting-basis change in a stored filing (the
    quotation is checked against it), or remove a reading. No approval step, like an override: it is
    listed in the run and attacked by the interrogation."""
    rest = args.rest
    try:
        if rest and rest[0] == "remove":
            if len(rest) != 2 or not (rest[1].isascii() and rest[1].isdecimal() and len(rest[1]) <= 18):
                raise CliError("usage", "usage: valor basis-reading remove <id>")
            removed = remove_reading(ctx.store, int(rest[1]))
            _emit({**removed.__dict__, "next": "removed; the next `valor report-tables ... --run` no "
                                               "longer uses it"})
            return
        given = (args.first_year, args.method, args.document, args.section, args.quote, args.reason)
        if len(rest) != 2 or any(v is None for v in given):
            raise CliError("usage", BASIS_READING_USAGE)
        company = _resolve_stored(ctx, rest[0])
        sources = sources_of({"documents": document_entries(ctx.store.documents(company.company_id))})
        created = add_reading(ctx.store, sources, company_id=company.company_id, event=rest[1],
                              first_fiscal_year=args.first_year, method=args.method,
                              document=args.document, section=args.section, quote=args.quote,
                              reason=args.reason)
    except ReadingError as exc:
        raise CliError(exc.code, str(exc)) from exc
    ref = company.ticker or company.company_id
    _emit({**created.__dict__, "next": f"recorded; it takes effect at the next `valor report-tables {ref} "
                                       f"--run ...`; undo with `valor basis-reading remove {created.id}`"})


def _override_row(o: Override, effect: dict[str, Any] | None = None) -> dict[str, Any]:
````

En `src/valor/cli.py`, sustituye:

````python
    accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))
    in_force = _overrides_in_force(ctx, company, [*main_entry.facts, *interim])

````

por:

````python
    accounts = in_spanish(restrict_years(_accounts(ctx, company, args.years), analysis["fiscal_years"]))
    readings = [r.as_entry() for r in readings_for(ctx.store, company.company_id)]
    asc606 = next((r for r in readings if r["event"] == "asc606"), None)
    if asc606 is not None:  # the ASC 606 line of the tables says what the skill read
        analysis["asc606"] = accounts["asc606"] = asc606
    in_force = _overrides_in_force(ctx, company, [*main_entry.facts, *interim])

````

En `src/valor/cli.py`, sustituye:

````python
                judgements={"overrides": in_force, "restatements": restated_figures(accounts)}))

````

por:

````python
                judgements={"overrides": in_force, "restatements": restated_figures(accounts),
                            "basis_readings": readings}))

````

En `src/valor/cli.py`, sustituye:

````python
    s = sub.add_parser("status", help="which companies and years are already fetched")

````

por:

````python
    s = sub.add_parser("basis-reading", help="record what a filing says of an accounting-basis change "
                                             "(ASC 606), or `basis-reading remove <id>`")
    s.add_argument("rest", nargs="+")
    s.add_argument("--first-year", type=int, help="the first fiscal year on the new basis")
    s.add_argument("--method", help="full_retrospective, modified_retrospective or not_material")
    s.add_argument("--document", help="the stored filing it was read in (its accession)")
    s.add_argument("--section", help="where in that filing (Item 8, Note 1...)")
    s.add_argument("--quote", help="the passage that says it, as the filing prints it")
    s.add_argument("--reason", help="why this reading")
    s.set_defaults(func=cmd_basis_reading)
    s = sub.add_parser("status", help="which companies and years are already fetched")

````

En `tests/test_chart_closure.py`, sustituye:

````python
SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py")
````

por:

````python
SUPPORTERS = ("derive.py", "basis.py", "integrity.py", "normalise.py", "interim.py", "readings.py")
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_basis_reading.py tests/test_store.py tests/test_chart_closure.py tests/test_run_judgements.py
.venv/bin/ruff check -q .
```

Esperado: `55 passed` (la tarea añade 7 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-3"
file = "src/valor/readings.py"
old = 'for r in readings if r.active and r.method == "modified_retrospective"]'
new = 'for r in readings if r.active]'
tests = ["tests/test_basis_reading.py"]
note = "a full retrospective adoption marks the averages M"

[[mutation]]
task = "p4-3"
file = "src/valor/readings.py"
old = '''    if problem is not None:
        raise ReadingError(problem[0]'''
new = '''    if False:
        raise ReadingError(problem[0]'''
tests = ["tests/test_basis_reading.py"]
note = "a reading is stored without its quotation being in the filing"

[[mutation]]
task = "p4-3"
file = "src/valor/readings.py"
old = '    if not low <= first_fiscal_year <= high:'
new = '    if False:'
tests = ["tests/test_basis_reading.py"]
note = "an adoption year ASC 606 cannot have is accepted"

[[mutation]]
task = "p4-3"
file = "src/valor/report.py"
old = '    return [ASC606_READ[reading["method"]].format('
new = '    return [ASC606_NOTE.format('
tests = ["tests/test_basis_reading.py"]
note = "the tables keep the generic ASC 606 line after a reading"

[[mutation]]
task = "p4-3"
file = "src/valor/cli.py"
old = '    return with_readings(company, readings_for(ctx.store, company.company_id))'
new = '    return company'
tests = ["tests/test_basis_reading.py"]
note = "the metrics ignore the reading of a modified adoption"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-3
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/readings.py src/valor/store.py src/valor/report.py src/valor/cli.py tests/test_basis_reading.py tests/test_store.py tests/test_chart_closure.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(readings): the skill's reading of ASC 606, cited and checked (valor basis-reading)"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 4: Regla 7 de `check-note`: los juicios de la nota y el nivel de sus fuentes

La spec fija los niveles de las fuentes y la regla de evidencia de los juicios («a moat source rated present, a management assessment, or a Fisher point answered needs either an A source or two independent sources from B/C, one of them C … D can support or contradict … but never stands alone. Otherwise it is "no lo sé" or carries "evidencia débil"») y pide verlas rechazar: «a moat rated present on a single B source; a citation to an excluded source type; a D-tier review pattern stated as fact or standing alone behind a moat; a management promise quoted without the later result it is set against». Sin una forma escrita del juicio no hay regla que comprobar. Esta tarea la define (`[juicio: …]`) y la comprueba en `check-note` como regla 7.

Decisiones fuera de la spec:

1. **Un marcador por juicio, con un vocabulario cerrado:** `[juicio: <clave>=<valor>; fuentes: <ids>; <calificativos>]`. Las claves (`judgements.KEYS`) son las de la plantilla: las cinco fuentes de foso de Dorsey, el foso y su confianza, Lynch (con las categorías del motor, las de `--lynch`), los quince puntos de Fisher (`fisher.p01` a `fisher.p15`), cinco aspectos de la dirección, la propiedad, las cuatro virtudes estoicas, las promesas y la voz de clientes y empleados. Los calificativos son los de la spec («evidencia débil», «según la empresa», «fuente antigua») y `muestra=N`.
2. **El motor comprueba lo que los niveles permiten, nunca lo que las fuentes dicen.** Un informe guardado es nivel A; una instantánea, el que se le dio al guardarla. Dos fuentes del mismo dominio son una. Un juicio que afirma algo sin fuentes, con solo fuentes D, con solo B y sin «según la empresa», o débil sin «evidencia débil», es un hallazgo. Que la fuente diga de verdad lo que la nota afirma es del interrogatorio.
3. **Lo que la spec dice de D, de las promesas y de Lynch se comprueba por su forma.** Una cita de una fuente D fuera de un párrafo de `voz.clientes` o `voz.empleados` es «opinión como hecho» (`opinion_as_fact`); un patrón de reseñas declara su muestra (`muestra=N`, 30 como mínimo) y lee dos sitios al menos; una `promesa` y la categoría de `lynch` necesitan una cifra del motor (`{{valor:…}}`) en su párrafo; una fuente de más de tres años pide «fuente antigua».
4. **Una promesa no pasa por la regla de evidencia:** lo prometido es palabra de la empresa (B es su fuente natural); lo que se comprueba es que nombre dónde se prometió y que su resultado esté al lado.
5. **El marcador se blanquea como una cita**, así que las cifras de los ids que nombra (`0000320193-23-000106`) no son números sin dueño; uno mal escrito es un hallazgo y sus cifras se informan una vez, con él. `check.json` cuenta los marcadores (`counts.judgements`). Una nota sin marcadores (todas las del Plan 3) no cambia.
6. **Las fuentes excluidas por tipo** (resúmenes de IA) se rechazan al guardarlas, no aquí (Task 5): una nota no puede citar lo que no está en la corrida.

**Files:**
- Create: `src/valor/judgements.py`, `tests/test_judgements.py`
- Modify: `src/valor/notecheck.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `analysis.LYNCH_CATEGORIES`; `notecheck.check_note`, `_Text`, `Finding`; la forma de `documents` y `snapshots` de la corrida (Plan 3).
- Produces: `valor.judgements`: `MARKER`, `KEYS`, `MOAT_SOURCES`, `FISHER_POINTS`, `VIRTUES`, `MANAGEMENT`, `MIN_SAMPLE = 30`, `WEAK`, `COMPANY`, `OLD`, `Marker`, `Problem`, `parse(body, start, end)`, `tiers_of(run)`, `check(text, run, visible) -> (markers, problems)`. Regla 7 de `check-note` con los códigos `judgement_malformed`, `judgement_unknown`, `judgement_unknown_source`, `judgement_without_source`, `judgement_d_alone`, `judgement_company_only`, `judgement_weak`, `judgement_stale_source`, `opinion_as_fact`, `promise_without_result`, `lynch_without_figures`, `voice_sample`, `voice_one_site`; `counts.judgements`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_judgements.py`:

````python
"""Rule 7: a judgement of the note names its sources, and their tiers allow what it states (spec,
"Qualitative research": source tiers and the evidence rule). Each seeded failure is seen to reject."""

import pytest

from valor.judgements import KEYS, MIN_SAMPLE, check, parse
from valor.notecheck import check_note

FILING = "0000320193-23-000106"
RUN = {
    "documents": [{"id": FILING, "url": "https://www.sec.gov/Archives/aapl-20230930.htm"}],
    "snapshots": [
        {"id": "web-b00000000001", "tier": "B", "url": "https://investor.example.com/call", "stale": False},
        {"id": "web-b00000000002", "tier": "B", "url": "https://www.example.com/deck", "stale": False},
        {"id": "web-c00000000001", "tier": "C", "url": "https://press.example.org/a", "stale": False},
        {"id": "web-c00000000002", "tier": "C", "url": "https://press.example.org/b", "stale": False},
        {"id": "web-c00000000003", "tier": "C", "url": "https://trade.example.net/c", "stale": False},
        {"id": "web-c0000000old0", "tier": "C", "url": "https://old.example.net/c", "stale": True},
        {"id": "web-d00000000001", "tier": "D", "url": "https://reviews.example.com/x", "stale": False},
        {"id": "web-d00000000002", "tier": "D", "url": "https://forum.example.org/y", "stale": False},
    ]}
ANCHOR = "<!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->"


def codes(text, run=RUN):
    return [p.code for p in check(text, run, lambda at: True)[1]]


@pytest.mark.parametrize("marker", [
    f"[juicio: foso.intangibles=presente; fuentes: {FILING}]",  # an A source
    "[juicio: foso.intangibles=presente; fuentes: web-b00000000001, web-c00000000003]",  # B and C, two hosts
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000003]",
    "[juicio: foso.intangibles=presente; fuentes: web-b00000000001; según la empresa]",
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001; evidencia débil]",
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-d00000000001; evidencia débil]",
    "[juicio: foso.efecto_red=ausente]",  # «no» needs no source
    "[juicio: fisher.p07=no_lo_se]",
    "[juicio: foso.confianza=media]",
    "[juicio: promesa=pendiente; fuentes: web-b00000000001]",
    "[juicio: foso.intangibles=presente; fuentes: web-c0000000old0, " + FILING + "; fuente antigua]",
])
def test_a_judgement_its_sources_allow_passes(marker):
    assert codes(f"Texto. {marker}\n") == []


@pytest.mark.parametrize("marker, code", [
    # spec: «a moat rated present on a single B source»
    ("[juicio: foso.intangibles=presente; fuentes: web-b00000000001]", "judgement_company_only"),
    ("[juicio: foso.intangibles=presente; fuentes: web-b00000000001, web-b00000000002]",
     "judgement_company_only"),
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001]", "judgement_weak"),
    # the same host twice is one source
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000002]", "judgement_weak"),
    # spec: «a D-tier review pattern … standing alone behind a moat»
    ("[juicio: foso.costes_de_cambio=presente; fuentes: web-d00000000001, web-d00000000002]",
     "judgement_d_alone"),
    ("[juicio: foso.costes_de_cambio=presente; fuentes: web-d00000000001; evidencia débil]",
     "judgement_d_alone"),
    ("[juicio: direccion.capital=favorable]", "judgement_without_source"),
    ("[juicio: fisher.p01=si; fuentes: web-zzzzzzzzzzzz]", "judgement_unknown_source"),
    ("[juicio: foso.marca=presente; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: foso=enorme; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: fisher.p16=si; fuentes: " + FILING + "]", "judgement_unknown"),
    ("[juicio: foso.intangibles presente]", "judgement_malformed"),
    ("[juicio: foso.intangibles=presente; fuentes: " + FILING + "; seguro]", "judgement_malformed"),
    ("[juicio: foso.intangibles=presente; fuentes: web-c0000000old0, " + FILING + "]",
     "judgement_stale_source"),
])
def test_a_judgement_its_sources_do_not_allow_is_a_finding(marker, code):
    assert codes(f"Texto. {marker}\n") == [code]


def test_a_promise_is_set_against_its_result_in_the_same_paragraph():
    # spec: «a management promise quoted without the later result it is set against»
    marker = "[juicio: promesa=cumplida; fuentes: web-b00000000001]"
    assert codes(f"Prometió crecer. {marker}\n") == ["promise_without_result"]
    assert codes(f"Prometió crecer. {marker}\n\nLas ventas fueron {ANCHOR}.\n") == ["promise_without_result"]
    assert codes(f"Prometió crecer y las ventas fueron {ANCHOR}. {marker}\n") == []
    assert codes(f"Prometió crecer y las ventas fueron {ANCHOR}. [juicio: promesa=cumplida]\n") == [
        "judgement_without_source"]


def test_the_lynch_category_is_justified_from_the_figures():
    assert codes("Es una estable. [juicio: lynch=stalwart]\n") == ["lynch_without_figures"]
    assert codes(f"Con ventas de {ANCHOR}, es una estable. [juicio: lynch=stalwart]\n") == []
    assert codes("[juicio: lynch=no_lo_se]\n") == []


def test_a_pattern_of_reviews_states_its_sample_and_reads_two_sites():
    two = "fuentes: web-d00000000001, web-d00000000002"
    assert codes(f"[juicio: voz.clientes=mixta; {two}; muestra={MIN_SAMPLE}]\n") == []
    assert codes(f"[juicio: voz.clientes=mixta; {two}]\n") == ["voice_sample"]
    assert codes(f"[juicio: voz.clientes=mixta; {two}; muestra={MIN_SAMPLE - 1}]\n") == ["voice_sample"]
    assert codes("[juicio: voz.empleados=favorable; fuentes: web-d00000000001; muestra=200]\n") == [
        "voice_one_site"]


def test_a_review_quoted_outside_a_pattern_of_the_voice_is_opinion_stated_as_fact():
    # spec: «a D-tier review pattern stated as fact»
    quote = "«el servicio es el mejor del mercado sin ninguna duda» [cita: web-d00000000001]"
    assert codes(f"El servicio es el mejor. {quote}\n") == ["opinion_as_fact"]
    voice = "[juicio: voz.clientes=favorable; fuentes: web-d00000000001, web-d00000000002; muestra=80]"
    assert codes(f"Los clientes lo elogian. {quote} {voice}\n") == []
    assert codes(f"Los clientes lo elogian. {voice}\n\nEs el mejor. {quote}\n") == ["opinion_as_fact"]


def test_a_marker_in_a_comment_is_not_read():
    assert check("<!-- [juicio: foso=enorme] -->\n", RUN, lambda at: at > 30) == ([], [])


def test_the_marker_is_parsed_into_its_parts():
    found = parse(" voz.clientes=mixta; fuentes: a, b ; muestra=40; evidencia débil", 0, 10)
    assert (found.key, found.value, found.sources, found.sample, found.qualifiers) == (
        "voz.clientes", "mixta", ("a", "b"), 40, ("evidencia débil",))


def test_every_key_has_values_and_fisher_has_fifteen_points():
    assert all(KEYS.values())
    assert sorted(k for k in KEYS if k.startswith("fisher.")) == [f"fisher.p{n:02d}" for n in range(1, 16)]
    assert len([k for k in KEYS if k.startswith("foso.") and k != "foso.confianza"]) == 5


def test_check_note_reports_rule_7_and_the_digits_of_the_ids_are_not_figures():
    run = {**RUN, "tables": {}, "order": [], "references": {}}
    good = check_note(f"Texto [juicio: foso.intangibles=presente; fuentes: {FILING}].\n", run)
    assert good.ok and good.counts["judgements"] == 1 and good.counts["uncited"] == 0
    bad = check_note("Texto [juicio: foso.intangibles=presente; fuentes: web-b00000000001].\n", run)
    assert [(f.rule, f.code, f.line) for f in bad.findings] == [(7, "judgement_company_only", 1)]
    broken = check_note("Texto [juicio: foso.intangibles presente 2023].\n", run)
    assert [(f.rule, f.code) for f in broken.findings] == [(7, "judgement_malformed")]
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_judgements.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.judgements'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/judgements.py`:

````python
"""The judgements of a note and the evidence behind each (spec, "Qualitative research": source tiers
and the evidence rule for judgements). Rule 7 of ``check-note``.

A judgement the note states (a moat source present, the moat, the Lynch category, a Fisher point, an
assessment of the management, the owner type, a Stoic virtue, a promise set against its result, the
voice of customers or employees) carries a marker with its sources::

    [juicio: foso.intangibles=presente; fuentes: 0000320193-23-000106, web-1a2b3c4d5e6f]
    [juicio: fisher.p03=si; fuentes: web-1a2b3c4d5e6f, web-0f0e0d0c0b0a; evidencia débil]
    [juicio: voz.clientes=mixta; fuentes: web-aaaaaaaaaaaa, web-bbbbbbbbbbbb; muestra=120]

The sources are the documents and snapshots of the run: a stored filing is tier A, a snapshot has the
tier it was registered with. What is checked here is what the tiers allow, never what the sources say
(that is the interrogation's): a judgement that needs evidence needs an A source, or two independent
B/C sources (two hosts) one of them C; otherwise it carries «evidencia débil», and one that rests on
the company's word alone (B) carries «según la empresa». A D source (reviews, forums) supports or
contradicts but never stands alone, except in a pattern of the voice of customers or employees, which
states its sample (``muestra=N``) and draws on two sites at least; a D source quoted anywhere else is
opinion stated as fact. A promise names where it was made (the company's word: any tier) and is set
against its result, an engine figure of the same paragraph; the Lynch category is justified from the
data, likewise. A source older than three years carries
«fuente antigua».
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

from valor.analysis import LYNCH_CATEGORIES

MARKER = re.compile(r"\[juicio:([^\]\n]*)\]")
STRAY_MARKER = re.compile(r"\[juicio\b[^\]\n]*(?:\]|$)", re.M)
ANCHOR_OPEN = re.compile(r"<!--valor:[^>]*-->")
CITED = re.compile(r"\[cita:\s*([^,\]\n]+)")
PARAGRAPH_BREAK = re.compile(r"\n[ \t]*\n")

PRESENCE = ("presente", "ausente", "no_lo_se")
ASSESSMENT = ("favorable", "desfavorable", "mixta", "no_lo_se")
UNKNOWN = "no_lo_se"
MOAT_SOURCES = ("intangibles", "costes_de_cambio", "efecto_red", "ventaja_en_costes", "escala_eficiente")
FISHER_POINTS = ("p01", "p02", "p03", "p04", "p05", "p06", "p07", "p08", "p09", "p10", "p11", "p12", "p13",
                 "p14", "p15")  # Fisher's fifteen points, in his order
VIRTUES = ("sabiduria", "justicia", "valor", "templanza")
MANAGEMENT = ("historial", "dichos_y_hechos", "vision", "alineamiento", "capital")

# Every key a marker may use, with its values. The skill's template and research guide name the same
# keys (tests/test_skill_contract.py).
KEYS: dict[str, tuple[str, ...]] = {
    **{f"foso.{s}": PRESENCE for s in MOAT_SOURCES},
    "foso": ("ninguno", "estrecho", "amplio", UNKNOWN),
    "foso.confianza": ("alta", "media", "baja"),
    "lynch": (*LYNCH_CATEGORIES, UNKNOWN),
    **{f"fisher.{p}": ("si", "no", UNKNOWN) for p in FISHER_POINTS},
    **{f"direccion.{m}": ASSESSMENT for m in MANAGEMENT},
    "propiedad": ("fundador", "familiar", "estado", "financiero", "dispersa", UNKNOWN),
    **{f"virtud.{v}": ASSESSMENT for v in VIRTUES},
    "promesa": ("cumplida", "incumplida", "parcial", "pendiente"),
    "voz.clientes": ASSESSMENT,
    "voz.empleados": ASSESSMENT,
}
# The values that state something and so need evidence (spec: "a moat source rated present, a
# management assessment, or a Fisher point answered"); the rest say «no» or «no lo sé».
NO_EVIDENCE = {UNKNOWN, "ausente", "ninguno", "alta", "media", "baja", "pendiente"}
FROM_DATA = ("lynch", "promesa")  # justified from the engine's figures: an anchor in the paragraph
VOICE = ("voz.clientes", "voz.empleados")
WEAK, COMPANY, OLD = "evidencia débil", "según la empresa", "fuente antigua"
QUALIFIERS = (WEAK, COMPANY, OLD)
MIN_SAMPLE = 30  # reviews: a pattern read in fewer is an anecdote
MIN_VOICE_SITES = 2


@dataclass(frozen=True)
class Problem:
    code: str
    at: int  # the offset in the note
    token: str
    message: str


@dataclass(frozen=True)
class Marker:
    start: int
    end: int
    key: str
    value: str
    sources: tuple[str, ...]
    qualifiers: tuple[str, ...]
    sample: int | None


def _host(url: str | None) -> str:
    host = (urlsplit(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host


def tiers_of(run: dict[str, Any]) -> dict[str, tuple[str, str, bool | None]]:
    """``id -> (tier, host, stale)`` for every source of the run: a stored filing is tier A."""
    out: dict[str, tuple[str, str, bool | None]] = {
        d["id"]: ("A", _host(d.get("url")), False) for d in run.get("documents", [])}
    for s in run.get("snapshots", []):
        out[s["id"]] = (str(s.get("tier")), _host(s.get("url")), s.get("stale"))
    return out


def parse(body: str, start: int, end: int) -> Marker | str:
    """The marker, or what is wrong with it."""
    head, *parts = [p.strip() for p in body.split(";")]
    key, eq, value = head.partition("=")
    if not eq:
        return "the marker starts with <key>=<value> (foso.intangibles=presente)"
    sources: tuple[str, ...] = ()
    qualifiers: list[str] = []
    sample = None
    for part in parts:
        if part.startswith("fuentes:"):
            sources = tuple(s.strip() for s in part[len("fuentes:"):].split(",") if s.strip())
        elif part.startswith("muestra="):
            digits = part[len("muestra="):].strip()
            if not digits.isascii() or not digits.isdecimal():
                return f"muestra= takes a whole number of reviews, not {digits!r}"
            sample = int(digits)
        elif part in QUALIFIERS:
            qualifiers.append(part)
        else:
            return (f"{part!r} is not a part of a marker: fuentes: <ids>, muestra=<N>, or one of "
                    + ", ".join(QUALIFIERS))
    return Marker(start, end, key.strip(), value.strip(), sources, tuple(qualifiers), sample)


def _paragraph(text: str, at: int) -> tuple[int, int]:
    before = [m.end() for m in PARAGRAPH_BREAK.finditer(text, 0, at)]
    after = PARAGRAPH_BREAK.search(text, at)
    return (before[-1] if before else 0), (after.start() if after else len(text))


def _strong(tiers: list[tuple[str, str]]) -> bool:
    """An A source, or two B/C sources from two hosts, one of them C."""
    if any(t == "A" for t, _ in tiers):
        return True
    hosts = {h for t, h in tiers if t in ("B", "C")}
    return len(hosts) >= 2 and any(t == "C" for t, _ in tiers)


def check(text: str, run: dict[str, Any], visible) -> tuple[list[Marker], list[Problem]]:
    """Every marker of the note that the reader sees (``visible(offset)``), and the problems of each;
    and every quotation of a D source that is not in a paragraph of the voice of customers or
    employees (opinion stated as fact)."""
    known = tiers_of(run)
    markers: list[Marker] = []
    problems: list[Problem] = []
    for m in MARKER.finditer(text):
        if not visible(m.start()):
            continue
        found = parse(m[1], m.start(), m.end())
        if isinstance(found, str):
            problems.append(Problem("judgement_malformed", m.start(), m[0][:80], found))
            continue
        markers.append(found)
        problems += _problems(found, m[0], text, known)
    for m in STRAY_MARKER.finditer(text):
        if visible(m.start()) and not MARKER.match(text, m.start()):
            problems.append(Problem("judgement_malformed", m.start(), m[0][:80],
                                    "a judgement is [juicio: <key>=<value>; fuentes: <ids>] on one line"))
    voices = [_paragraph(text, mk.start) for mk in markers if mk.key in VOICE]
    for m in CITED.finditer(text):
        ident = m[1].strip()
        if visible(m.start()) and known.get(ident, ("",))[0] == "D" and not any(
                a <= m.start() < b for a, b in voices):
            problems.append(Problem("opinion_as_fact", m.start(), m[0][:80],
                                    f"{ident} is a review or a forum (tier D): it is opinion, quoted only in "
                                    "a pattern of the voice of customers or employees ([juicio: voz.…])"))
    return markers, problems


def _problems(mk: Marker, token: str, text: str, known: dict[str, tuple[str, str, bool | None]]
              ) -> list[Problem]:
    def problem(code: str, message: str) -> Problem:
        return Problem(code, mk.start, token[:80], message)

    if mk.key not in KEYS:
        return [problem("judgement_unknown", f"{mk.key!r} is not a judgement of the template "
                                             "(see valor.judgements.KEYS)")]
    if mk.value not in KEYS[mk.key]:
        return [problem("judgement_unknown", f"{mk.key} takes one of {', '.join(KEYS[mk.key])}, "
                                             f"not {mk.value!r}")]
    out = [problem("judgement_unknown_source", f"{s!r} is neither a document nor a snapshot of this run")
           for s in mk.sources if s not in known]
    if out:
        return out
    cited = [known[s] for s in mk.sources]
    if mk.key in FROM_DATA and mk.value not in NO_EVIDENCE:
        start, end = _paragraph(text, mk.start)
        if not ANCHOR_OPEN.search(text, start, end):
            code = "promise_without_result" if mk.key == "promesa" else "lynch_without_figures"
            out.append(problem(code, "set it against the engine's figures: a {{valor:...}} reference in "
                                     "the same paragraph"))
    if mk.key in VOICE:
        sites = {h for t, h, _ in cited if t == "D"}
        if mk.sample is None or mk.sample < MIN_SAMPLE:
            out.append(problem("voice_sample", f"a pattern of reviews states its sample (muestra=N), "
                                               f"{MIN_SAMPLE} reviews at least"))
        if len(sites) < MIN_VOICE_SITES:
            out.append(problem("voice_one_site", f"a pattern of reviews is read on {MIN_VOICE_SITES} sites "
                                                 "at least, not one"))
    elif mk.key == "promesa":  # what was promised is the company's word (B is its source); the result,
        if mk.value not in NO_EVIDENCE and not cited:  # the engine's figure in the paragraph
            out.append(problem("judgement_without_source", "a promise names where it was made"))
    elif mk.value not in NO_EVIDENCE and mk.key != "lynch":
        out += _evidence(mk, [(t, h) for t, h, _ in cited], problem)
    if any(stale for _, _, stale in cited) and OLD not in mk.qualifiers:
        out.append(problem("judgement_stale_source", f"a source older than three years carries «{OLD}»"))
    return out


def _evidence(mk: Marker, cited: list[tuple[str, str]], problem) -> list[Problem]:
    """The evidence rule for a judgement that states something."""
    if not cited:
        return [problem("judgement_without_source", "a judgement that states something names its "
                                                    "sources (fuentes: <ids>)")]
    standing = [(t, h) for t, h in cited if t != "D"]
    if not standing:
        return [problem("judgement_d_alone", "reviews and forums (D) never stand alone behind a "
                                             "judgement: they support or contradict an A, B or C source")]
    if all(t == "B" for t, _ in standing):
        return [] if COMPANY in mk.qualifiers else [problem(
            "judgement_company_only", f"it rests on the company's word alone (B): it carries «{COMPANY}»")]
    if not _strong(standing) and WEAK not in mk.qualifiers:
        return [problem("judgement_weak", f"an A source, or two independent B/C sources one of them C, or "
                                          f"«{WEAK}»")]
    return []
````

En `src/valor/notecheck.py`, sustituye:

````python
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails.
"""
````

por:

````python
5. dates, page numbers, the numbers of the template and bare years need no source;
6. anything else fails;
7. a judgement marker ``[juicio: <key>=<value>; fuentes: ...]`` names sources of the run whose tiers
   allow what it states (``judgements``; Plan 4).
"""
````

En `src/valor/notecheck.py`, sustituye:

````python
from valor.notes import ANCHOR

````

por:

````python
from valor.judgements import check as check_judgements
from valor.notes import ANCHOR

````

En `src/valor/notecheck.py`, sustituye:

````python
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0}
````

por:

````python
              "numbers_allowed_by_pattern": 0, "years": 0, "numbers_in_external": 0, "uncited": 0,
              "judgements": 0}
````

En `src/valor/notecheck.py`, sustituye:

````python
    _citations(live, run, result, counts)
    markers = _externals(live, run, result, counts)

````

por:

````python
    _citations(live, run, result, counts)
    _judgements(live, run, result, counts)
    markers = _externals(live, run, result, counts)

````

En `src/valor/notecheck.py`, sustituye:

````python
def _addresses(snapshot: dict[str, Any]) -> list[Any]:
````

por:

````python
def _judgements(live: _Text, run: dict[str, Any], result: CheckResult, counts: dict[str, int]) -> None:
    """Rule 7: each judgement marker the reader sees, with the tiers of its sources (``judgements``);
    a marker is blanked, so the digits of the ids it names are not figures."""
    markers, problems = check_judgements(live.original, run, lambda at: not live.in_comment(at))
    for problem in problems:
        result.findings.append(Finding(7, problem.code, live.line_of(problem.at), problem.token,
                                       problem.message))
    for marker in markers:
        counts["judgements"] += 1
        live.blank(marker.start, marker.end)
    for problem in problems:
        if problem.code == "judgement_malformed":  # its numbers are reported once, as the marker's
            end = live.original.find("]", problem.at)
            line_end = live.original.find("\n", problem.at)
            stop = end + 1 if end != -1 and (line_end == -1 or end < line_end) else (
                line_end if line_end != -1 else len(live.original))
            live.blank(problem.at, stop)


def _addresses(snapshot: dict[str, Any]) -> list[Any]:
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_judgements.py tests/test_note_cli.py tests/test_notecheck.py tests/test_chart_closure.py
.venv/bin/ruff check -q .
```

Esperado: `144 passed` (la tarea añade 10 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '    return len(hosts) >= 2 and any(t == "C" for t, _ in tiers)'
new = '    return len(tiers) >= 2 and any(t == "C" for t, _ in tiers)'
tests = ["tests/test_judgements.py"]
note = "two pages of one host count as two sources"

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '''    if not standing:
'''
new = '''    if False:
'''
tests = ["tests/test_judgements.py"]
note = "reviews alone stand behind a moat"

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '    if all(t == "B" for t, _ in standing):'
new = '    if False:'
tests = ["tests/test_judgements.py"]
note = "a moat on the company's word alone needs no «según la empresa»"

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = 'known.get(ident, ("",))[0] == "D" and not any('
new = 'known.get(ident, ("",))[0] == "D" and any('
tests = ["tests/test_judgements.py"]
note = "a review quoted as fact passes, one in a pattern fails"

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '        if mk.sample is None or mk.sample < MIN_SAMPLE:'
new = '        if mk.sample is None:'
tests = ["tests/test_judgements.py"]
note = "a pattern of reviews on a handful passes"

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '    if any(stale for _, _, stale in cited) and OLD not in mk.qualifiers:'
new = '    if False:'
tests = ["tests/test_judgements.py"]
note = "an old source needs no «fuente antigua»"

[[mutation]]
task = "p4-4"
file = "src/valor/notecheck.py"
old = '''        counts["judgements"] += 1
        live.blank(marker.start, marker.end)
'''
new = '''        counts["judgements"] += 1
'''
tests = ["tests/test_judgements.py"]
note = "the digits of the ids of a marker are read as figures"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-4
```

Esperado: 7 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 7, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/judgements.py src/valor/notecheck.py tests/test_judgements.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(check-note): rule 7, the judgements of a note and the tiers of their sources"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 5: Las fuentes: las excluidas, rechazadas al guardarlas, y la tabla `sources`

La spec excluye como fuente «AI-generated summaries, content farms, and anything presenting itself as fact whose author or date cannot be established» y pide ver rechazar «a citation to an excluded source type»; y dice que el nivel se muestra «with every citation» y que lo que tiene más de tres años se marca. El Plan 3 dejó para este el nivel de `[externa, no verificada: …]`. Esta tarea hace las dos cosas que el motor puede hacer sin juzgar: rechazar al guardar lo que se reconoce por su dominio, y poner en la corrida una tabla con cada fuente citable, su nivel, su fecha y su antigüedad.

Decisiones fuera de la spec:

1. **Solo se excluye por dominio lo que el dominio dice con certeza:** los servicios de respuestas de IA (`data/excluded_sources.toml`; un subdominio de uno de ellos también). Las granjas de contenido y las páginas sin autor ni fecha no se reconocen por el nombre: las juzga la skill (guía de investigación) y las ataca el interrogatorio. `valor snapshot` responde `snapshot_excluded` antes de descargar nada.
2. **La tabla `sources` («Fuentes citables») la hace la corrida, no `report_tables`:** el informe no conoce las instantáneas, la corrida sí. `report-tables --run` la escribe con los documentos y las instantáneas que conserva, y `valor snapshot` la rehace cada vez que registra una (cambia el hash de la corrida, así que hay que volver a `check-note`, como ya pasaba). Sin `--run`, la tabla lista solo los informes. Va la última del orden de la corrida (`RUN_ORDER`).
3. **Columnas:** id, nivel, tipo, dominio (no la URL entera: una URL larga se sale del margen), fecha de publicación (o «sin fecha»), fecha de descarga y antigüedad («más de 3 años», «sin fecha», «reciente»; los informes, «oficial»). La cita de la nota lleva el id; la tabla lo resuelve. Es la forma de «shown with every citation» que no cambia la sintaxis de `[cita: …]` (Plan 3).
4. **`sources` no es obligatoria para `check-note`** (las notas del Plan 3 no la llevan y seguirían pasando); la exige la plantilla en `check-delivery` (Task 12). La pruebas que fijan el orden de las tablas de una corrida la añaden al final.

**Files:**
- Create: `src/valor/data/excluded_sources.toml`, `tests/test_sources.py`
- Modify: `src/valor/snapshots.py`, `src/valor/report.py`, `src/valor/cli.py`, `tests/test_report_cli.py`, `tests/test_snapshot_cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `snapshots.check_url`, `register`, `locked`; `runfile.snapshots_of`, `document_entries`, `build_run`; `report.paged`, `cell_text`, `table_base`, `TABLE_ORDER`; Task 1.
- Produces: `snapshots.excluded_hosts()`, `excluded(host) -> str | None` y el código `snapshot_excluded`; `report.RUN_ORDER = (*TABLE_ORDER, "interrogation", "sources")`, `sources_tables(documents, snapshots)`, `with_sources(tables, documents, snapshots)`, `SOURCE_KIND`, `SOURCES_WRAP`; la tabla `sources` de toda corrida con fuentes.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_sources.py`:

````python
"""The sources a note may cite: an AI summary is refused when it is stored, and the run lists every
source with its tier, date and age (spec, "Source tiers, shown with every citation")."""

import json

import pytest
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.report import RUN_ORDER, sources_tables, with_sources
from valor.snapshots import SnapshotError, check_url, excluded

PAGE = ("<html><body><h1>Análisis</h1><p>" + "La compañía mantuvo su cuota de mercado en el segmento. " * 6
        + "</p></body></html>").encode()


@pytest.mark.parametrize("host, why", [
    ("chatgpt.com", "ai_answer_engine"), ("www.perplexity.ai", "ai_answer_engine"),
    ("gemini.google.com", "ai_answer_engine"), ("CLAUDE.AI", "ai_answer_engine"),
    ("example.com", None), ("google.com", None), ("notperplexity.ai", None), ("ai", None)])
def test_an_excluded_host_is_known_with_its_subdomains_and_nothing_else(host, why):
    assert excluded(host) == why


def test_an_answer_engine_is_refused_before_anything_is_fetched():
    with pytest.raises(SnapshotError) as caught:
        check_url("https://www.perplexity.ai/search/apple-moat")
    assert caught.value.code == "snapshot_excluded"
    assert check_url("https://example.com/a") == "https://example.com/a"


def test_the_command_refuses_an_excluded_source_and_the_run_is_untouched(aapl_world: World, tmp_path, capsys):
    run = aapl_world.copy_to(tmp_path)
    before = run.read_bytes()
    capsys.readouterr()
    code = main(["snapshot", "https://chatgpt.com/share/abc", "--run", str(run), "--tier", "C"],
                env={"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"})
    assert code == 1 and json.loads(capsys.readouterr().out)["error"] == "snapshot_excluded"
    assert run.read_bytes() == before


def test_the_run_of_apple_lists_its_filing_as_a_tier_a_source(aapl_world: World):
    table = aapl_world.run["tables"]["sources"]
    assert "| 0000320193-23-000106 | A | informe SEC | sec.gov | 2023-11-03 | — | oficial |" in table
    assert aapl_world.run["order"][-1] == "sources"


def test_a_snapshot_is_listed_with_its_tier_its_date_and_its_age(aapl_world: World, tmp_path, capsys):
    url = "https://www.example.org/analisis"
    seed_cache(tmp_path / "data" / "cache", url, PAGE, "2026-10-22")
    run = aapl_world.copy_to(tmp_path)
    environ = {"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}
    assert main(["snapshot", url, "--run", str(run), "--tier", "C", "--published", "2020-01-15"],
                env=environ) == 0
    saved = json.loads(run.read_text(encoding="utf-8"))
    ident = saved["snapshots"][0]["id"]
    row = f"| {ident} | C | web | example.org | 2020-01-15 | 2026-10-22 | más de 3 años |"
    assert row in saved["tables"]["sources"]
    assert saved["order"] == list(saved["tables"])


def test_a_source_without_a_date_says_so():
    (block,) = sources_tables([], [{"id": "web-000000000001", "tier": "B", "kind": "html",
                                    "url": "https://e.com/x", "published": None, "fetched_on": "2026-10-22",
                                    "stale": None}]).values()
    assert "| web-000000000001 | B | web | e.com | sin fecha | 2026-10-22 | sin fecha |" in block


def test_making_the_sources_again_drops_the_old_parts_and_keeps_the_run_order():
    many = [{"id": f"web-{i:012x}", "tier": "C", "url": "https://e.com", "stale": False} for i in range(60)]
    tables = with_sources({"graham": "g", "summary_figures": "s"}, [], many)
    assert [n for n in tables if not n.startswith("sources")] == ["summary_figures", "graham"]
    assert len([n for n in tables if n.startswith("sources_")]) >= 2
    again = with_sources(tables, [], many[:1])
    assert list(again) == ["summary_figures", "graham", "sources"]
    assert list(with_sources({"graham": "g"}, [], [])) == ["graham"]
    assert RUN_ORDER[-1] == "sources"
````

En `tests/test_report_cli.py`, sustituye:

````python
    assert [n for n in first["order"] if n != "restatements"] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]

````

por:

````python
    assert [n for n in first["order"] if n not in ("restatements", "sources")] == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]
    assert first["order"][-1] == "sources"  # the filing it stored, which a note may cite

````

En `tests/test_report_cli.py`, sustituye:

````python
    assert out["order"][-1] == "compare"

````

por:

````python
    assert out["order"][-2:] == ["compare", "sources"]

````

En `tests/test_snapshot_cli.py`, sustituye:

````python
    after = load_run(run)
    assert {k: v for k, v in after.items() if k != "snapshots"} == {
        k: v for k, v in aapl_world.run.items() if k != "snapshots"}

````

por:

````python
    after = load_run(run)
    assert {k: v for k, v in after.items() if k not in ("snapshots", "tables")} == {
        k: v for k, v in aapl_world.run.items() if k not in ("snapshots", "tables")}
    before = aapl_world.run["tables"]
    assert {k: v for k, v in after["tables"].items() if k != "sources"} == {
        k: v for k, v in before.items() if k != "sources"}
    ident = after["snapshots"][0]["id"]  # the table of sources now lists it, with its tier
    assert f"| {ident} | C |" in after["tables"]["sources"] and ident not in before["sources"]

````

En `tests/test_report_golden.py`, sustituye:

````python
from valor.report import BLOCK_BUDGET, TABLE_ORDER, block_lines, spanish, table_base

````

por:

````python
from valor.report import BLOCK_BUDGET, RUN_ORDER, block_lines, spanish, table_base

````

En `tests/test_report_golden.py`, sustituye:

````python
        assert sorted(answer["order"], key=lambda n: TABLE_ORDER.index(table_base(n))) == answer["order"]
````

por:

````python
        assert sorted(answer["order"], key=lambda n: RUN_ORDER.index(table_base(n))) == answer["order"]
````

En `tests/test_report_golden.py`, sustituye:

````python
        assert after and {table_base(n) for n in after} == {"compare"}  # the last table, maybe in parts
````

por:

````python
        # the last table of the report, maybe in parts; then the sources a note may cite
        assert after and {"compare"} <= {table_base(n) for n in after} <= {"compare", "sources"}
````

En `tests/test_report_golden.py`, sustituye:

````python
    assert bases[-7:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                          "latest_market", "graham", "compare"]
````

por:

````python
    assert bases[-8:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                          "latest_market", "graham", "compare", "sources"]
````

En `tests/test_golden_peers.py`, sustituye:

````python
from valor.fx import parse_ecb

````

por:

````python
from valor.fx import parse_ecb
from valor.report import table_base

````

En `tests/test_golden_peers.py`, sustituye:

````python
    assert got["order"] == TABLE_NAMES  # the eighteen of every report plus `restatements`
    assert list(got["tables"]) == TABLE_NAMES

````

por:

````python
    # the eighteen of every report plus `restatements`, then the sources a note may cite
    assert [n for n in got["order"] if table_base(n) != "sources"] == TABLE_NAMES
    assert got["order"][-1] == "sources"
    assert list(got["tables"]) == got["order"]

````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_sources.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'RUN_ORDER' from 'valor.report'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/data/excluded_sources.toml`:

````toml
# Sources a note never quotes (spec, "Qualitative research": "excluded: AI-generated summaries, content
# farms, and anything presenting itself as fact whose author or date cannot be established"). Only what
# a host name tells for certain is listed: the answer engines and chat services, whose pages are
# AI-generated summaries. A content farm or a page without author or date is not known by its host:
# the skill judges it, and the interrogation attacks it. A subdomain of a listed host is excluded too.

version = "2026.1"

[hosts]
"chatgpt.com" = "ai_answer_engine"
"chat.openai.com" = "ai_answer_engine"
"perplexity.ai" = "ai_answer_engine"
"gemini.google.com" = "ai_answer_engine"
"bard.google.com" = "ai_answer_engine"
"copilot.microsoft.com" = "ai_answer_engine"
"claude.ai" = "ai_answer_engine"
"you.com" = "ai_answer_engine"
"poe.com" = "ai_answer_engine"
"phind.com" = "ai_answer_engine"
"character.ai" = "ai_answer_engine"
````

En `src/valor/snapshots.py`, sustituye:

````python
import hashlib
import os
import re
import uuid

````

por:

````python
import functools
import hashlib
import os
import re
import tomllib
import uuid

````

En `src/valor/snapshots.py`, sustituye:

````python
from datetime import date
from pathlib import Path

````

por:

````python
from datetime import date
from importlib import resources
from pathlib import Path

````

En `src/valor/snapshots.py`, sustituye:

````python
        raise SnapshotError("snapshot_url", "the URL carries a user name or password: leave them out")
    return redact_url_secrets(url, allow=BENIGN_PARAMETERS)

````

por:

````python
        raise SnapshotError("snapshot_url", "the URL carries a user name or password: leave them out")
    if why := excluded(parts.hostname or ""):
        raise SnapshotError("snapshot_excluded", f"{parts.hostname} is an excluded source ({why}): an "
                            "AI-generated summary is never a source; find the page it summarises")
    return redact_url_secrets(url, allow=BENIGN_PARAMETERS)


@functools.cache
def excluded_hosts() -> dict[str, str]:
    """``host -> reason`` of ``data/excluded_sources.toml``."""
    text = resources.files("valor.data").joinpath("excluded_sources.toml").read_text(encoding="utf-8")
    return dict(tomllib.loads(text)["hosts"])


def excluded(host: str) -> str | None:
    """Why a host is never a source (it, or a domain it belongs to, is listed), or ``None``."""
    labels = host.lower().rstrip(".").split(".")
    for i in range(len(labels) - 1):
        if (why := excluded_hosts().get(".".join(labels[i:]))) is not None:
            return why
    return None

````

En `src/valor/report.py`, sustituye:

````python
    "latest_market", "graham", "compare")

````

por:

````python
    "latest_market", "graham", "compare")
# The tables of the run file that ``report_tables`` does not make: the sources the note may cite (the
# run knows its snapshots, the report does not) and the interrogation (``valor interrogation``).
RUN_ORDER = (*TABLE_ORDER, "interrogation", "sources")

````

En `src/valor/report.py`, añade al final:

````python
# ---- the sources a note may cite (the run file's, Plan 4) -----------------------------------------

SOURCE_KIND = {"sec_filing": "informe SEC", "html": "web", "pdf": "PDF web"}
SOURCES_WRAP = 30


def _host_of(url: str | None) -> str:
    from urllib.parse import urlsplit  # only here: the rest of the module needs no URL

    host = (urlsplit(url or "").hostname or "").lower()
    return host[4:] if host.startswith("www.") else host or NO_VALUE


def _age(entry: dict[str, Any]) -> str:
    if entry.get("stale") is True:
        return "más de 3 años"
    if entry.get("stale") is None:
        return "sin fecha"
    return "reciente"


def _document_row(d: dict[str, Any]) -> Row:
    kind = SOURCE_KIND.get(d.get("kind"), cell_text(d.get("kind") or NO_VALUE))
    return lambda notes: [cell_text(d["id"]), "A", kind, cell_text(_host_of(d.get("url"))),
                          cell_text(d.get("filed") or NO_VALUE), NO_VALUE, "oficial"]


def _snapshot_row(s: dict[str, Any]) -> Row:
    return lambda notes: [cell_text(s["id"]), cell_text(s.get("tier") or NO_VALUE),
                          SOURCE_KIND.get(s.get("kind"), "web"), cell_text(_host_of(s.get("url"))),
                          cell_text(s.get("published") or "sin fecha"),
                          cell_text(s.get("fetched_on") or NO_VALUE), _age(s)]


def sources_tables(documents: Sequence[dict[str, Any]],
                   snapshots: Sequence[dict[str, Any]]) -> dict[str, str]:
    """Every source a note may cite, with its tier (spec: "Source tiers, shown with every citation"): a
    citation names the id, and this table says what the id is, its tier, its date and whether it is
    older than three years. A stored filing is tier A. Nothing if the run has no source at all."""
    rows = [*map(_document_row, documents), *map(_snapshot_row, snapshots)]
    if not rows:
        return {}
    extra = ["Niveles: A oficial (informes, reguladores, tribunales, registros); B la empresa, sin auditar; "
             "C independiente; D voz de clientes y empleados, opinión y nunca un hecho. Una cita "
             "[cita: <id>, <lugar>] se lee con esta tabla"]
    return paged("sources", "Fuentes citables",
                 ["Id", "Nivel", "Tipo", "Dirección", "Publicada", "Descargada", "Antigüedad"],
                 rows, extra, text_columns=range(1, 7), wrap=SOURCES_WRAP)


def with_sources(tables: dict[str, str], documents: Sequence[dict[str, Any]],
                 snapshots: Sequence[dict[str, Any]]) -> dict[str, str]:
    """The tables of a run with its ``sources`` made again (the old parts dropped), in run order."""
    kept = {name: block for name, block in tables.items() if table_base(name) != "sources"}
    kept.update(sources_tables(documents, snapshots))
    rank = {base: i for i, base in enumerate(RUN_ORDER)}
    return dict(sorted(kept.items(), key=lambda item: rank.get(table_base(item[0]), len(rank))))
````

En `src/valor/cli.py`, sustituye:

````python
from valor.report import in_spanish, label_es, report_tables, restrict_years

````

por:

````python
from valor.report import in_spanish, label_es, report_tables, restrict_years, with_sources

````

En `src/valor/cli.py`, sustituye:

````python
    tables = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
                           "markdown": "\n\n".join(tables.values())}
    if not recent["available"]:
        out["latest_note"] = recent["note"]
    if args.run:
        path = Path(args.run)
        path.parent.mkdir(parents=True, exist_ok=True)
        with locked(path):  # a `valor snapshot` at the same time must not lose its entry
            _guard_run_path(path, company)
            write_json(path, build_run(
                company=company.name, ticker=company.ticker, company_id=company.company_id,
                as_of=today.isoformat(),
                params={"years": args.years, "peers": list(args.peers), "fcf_window": args.fcf_window,
                        "lynch": args.lynch, "min_revenue_eur": format(minimum, "f")},
                order=list(tables), tables=tables,
                references=build_references(analysis, accounts, defensive, recent),
                documents=document_entries(ctx.store.documents(company.company_id)),
                snapshots=snapshots_of(path),
                engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}",
                judgements={"overrides": in_force, "restatements": restated_figures(accounts),
                            "basis_readings": readings}))
        out["run"] = str(path)
    _emit(out)

````

por:

````python
    documents = document_entries(ctx.store.documents(company.company_id))
    made = report_tables(analysis, accounts, defensive, recent, comparison, in_force)
    tables = with_sources(made, documents, [])  # without a run there are no snapshots to list
    run_path = None
    if args.run:
        path = run_path = Path(args.run)
        path.parent.mkdir(parents=True, exist_ok=True)
        with locked(path):  # a `valor snapshot` at the same time must not lose its entry
            _guard_run_path(path, company)
            kept = snapshots_of(path)
            tables = with_sources(made, documents, kept)
            write_json(path, build_run(
                company=company.name, ticker=company.ticker, company_id=company.company_id,
                as_of=today.isoformat(),
                params={"years": args.years, "peers": list(args.peers), "fcf_window": args.fcf_window,
                        "lynch": args.lynch, "min_revenue_eur": format(minimum, "f")},
                order=list(tables), tables=tables,
                references=build_references(analysis, accounts, defensive, recent),
                documents=documents, snapshots=kept,
                engine=f"valor {__version__}; chart {ctx.chart.version}; mapping {ctx.mapping.version}",
                judgements={"overrides": in_force, "restatements": restated_figures(accounts),
                            "basis_readings": readings}))
    out: dict[str, Any] = {"company": company.name, "order": list(tables), "tables": tables,
                           "markdown": "\n\n".join(tables.values())}
    if not recent["available"]:
        out["latest_note"] = recent["note"]
    if run_path is not None:
        out["run"] = str(run_path)
    _emit(out)

````

En `src/valor/cli.py`, sustituye:

````python
        registered = register(load_run(run_path), entry)
        write_json(run_path, registered)

````

por:

````python
        registered = register(load_run(run_path), entry)
        tables = with_sources(registered["tables"], registered.get("documents", []), registered["snapshots"])
        registered = {**registered, "tables": tables, "order": list(tables)}
        write_json(run_path, registered)

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_sources.py tests/test_report_cli.py tests/test_snapshot_cli.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_run_cli.py tests/test_citation_cli.py tests/test_report_e2e.py
.venv/bin/ruff check -q .
```

Esperado: `172 passed` (la tarea añade 7 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-5"
file = "src/valor/snapshots.py"
old = '    for i in range(len(labels) - 1):'
new = '    for i in range(1):'
tests = ["tests/test_sources.py"]
note = "a subdomain of an excluded host is not excluded"

[[mutation]]
task = "p4-5"
file = "src/valor/snapshots.py"
old = '    if why := excluded(parts.hostname or ""):'
new = '    if why := None:'
tests = ["tests/test_sources.py"]
note = "an AI answer engine is stored as a source"

[[mutation]]
task = "p4-5"
file = "src/valor/cli.py"
old = '        tables = with_sources(registered["tables"], registered.get("documents", []), registered["snapshots"])'
new = '        tables = registered["tables"]'
tests = ["tests/test_sources.py", "tests/test_snapshot_cli.py"]
note = "a new snapshot is not listed in the table of sources"

[[mutation]]
task = "p4-5"
file = "src/valor/report.py"
old = '        return "más de 3 años"'
new = '        return "reciente"'
tests = ["tests/test_sources.py"]
note = "an old source is shown as recent"

[[mutation]]
task = "p4-5"
file = "src/valor/report.py"
old = '    kept = {name: block for name, block in tables.items() if table_base(name) != "sources"}'
new = '    kept = dict(tables)'
tests = ["tests/test_sources.py"]
note = "the old parts of the table of sources are kept beside the new ones"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-5
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/data/excluded_sources.toml src/valor/snapshots.py src/valor/report.py src/valor/cli.py tests/test_sources.py tests/test_report_cli.py tests/test_snapshot_cli.py tests/test_report_golden.py tests/test_golden_peers.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(sources): excluded sources refused, and the table of the sources a note may cite"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 6: La parte del motor de «Lo que no sé»: la tabla `unknowns`

La sección 10 de la plantilla junta «every data gap and every weakly supported judgement, in one place». El Plan 3 dejó para este plan, «dentro de "Lo que no sé", sin tocar las tablas», explicar las notas de juicio que el motor deja en una cifra marcada J o E (`floor_binds`, `left_out:AAAA`, `basis_break:…`): hoy la marca avisa y nada explica. Esta tarea añade una tabla del motor con los huecos y esas notas, explicados en español, que la nota pega al principio de la sección 10; la skill escribe debajo los juicios débiles y lo que el interrogatorio rebajó.

Decisiones fuera de la spec:

1. **Qué entra:** de las cuentas y de las métricas, cada cifra sin valor cuyo motivo no es la mera ausencia (`not_tagged`, `no_filing_for_year`, que ya dicen las tablas) y cada nota de juicio de una cifra con valor (el suelo del capex de mantenimiento, los arrendamientos dentro de la deuda, un año excluido de una media, una media a caballo de un cambio de base, la aproximación del EBIT sin arrendamientos, un recuento de acciones viejo). Las medias, también. Lo que no se sabe explicar sale como «sin valor» con su código: nada se calla.
2. **Agrupada:** una fila por explicación y años, con las cifras que comparten las dos; los años, en tramos (`2014-2016, 2019`), para que un hueco entre ellos no se esconda; el código del motor, por su familia (`insufficient_history`, `floor_binds`). Con dato real de Apple son unas quince filas; Micron, dos partes.
3. **Va en `report_tables` (es del informe), al final de `TABLE_ORDER`, y solo si hay algo que decir**, como `restatements`. No cambia ninguna tabla ya fijada.
4. **Un encabezado viaja con la tabla vertical que presenta.** Con dato real, la parte de `unknowns` que llena casi una página dejaba su encabezado solo al pie de la anterior (`heading_ends_page` en el PDF de Micron). El maquetador ya llevaba los encabezados con una tabla apaisada; ahora los pone, con una tabla vertical, en un `div.keep` que no se parte. Es lo que pasará en la nota real con «## 10. Lo que no sé» seguido de la tabla.

**Files:**
- Create: `tests/test_unknowns.py`
- Modify: `src/valor/report.py`, `src/valor/pdfreport.py`, `tests/test_report.py`, `tests/test_report_cli.py`, `tests/test_report_golden.py`, `tests/test_golden_peers.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `report.paged`, `cell_text`, `PLAIN_ABSENCE`, `METRIC_GROUPS`, `WINDOW_NOMINAL`, `report_tables`; `pdfreport.body_html`, `trailing_headings_start`, `table_html`; Tasks 2 y 5 (`RUN_ORDER`).
- Produces: `report.unknowns_tables(analysis, accounts)`, `year_ranges(years)`, `GAP_TEXT`, `JUDGEMENT_TEXT`, `UNKNOWNS_WRAP`; `"unknowns"` al final de `TABLE_ORDER`; `div.keep` en `pdfreport`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_unknowns.py`:

````python
"""«Lo que no sé» starts with what the engine does not know: the figures without a value and the notes of
judgement it left on the figures that have one, explained, grouped, with their years (Plan 4)."""

from valor.report import (
    BLOCK_BUDGET,
    TABLE_ORDER,
    UNKNOWNS_WRAP,
    block_lines,
    table_base,
    unknowns_tables,
    year_ranges,
)


def cell(value=None, reason=None, notes=()):
    return {"value": value, "reason": reason, "notes": list(notes), "mark": "✓" if value else "—"}


def test_the_years_are_runs_and_a_gap_is_not_hidden():
    assert year_ranges([2016, 2014, 2015, 2019]) == "2014-2016, 2019"
    assert year_ranges([2020]) == "2020" and year_ranges([]) == "—"


def test_a_gap_of_the_accounts_and_a_judgement_of_the_metrics_are_explained_with_their_years():
    accounts = {"lines": [{"label": "Fondo de comercio", "values": {
        "2019": cell(reason="no_mapping"), "2020": cell(reason="no_mapping"), "2021": cell("5"),
        "2022": cell(reason="not_tagged")}}]}
    analysis = {"series": {"cash": {"maintenance_capex": {
        "2021": cell("3", notes=["floor_binds"]), "2022": cell("4", notes=["floor_binds"]),
        "2023": cell("4")}}}, "averages": {"roic": {"last5": cell(reason="insufficient_history:roic")}}}
    (block,) = unknowns_tables(analysis, accounts).values()
    assert ("| un concepto del informe sin mapear a la línea | Fondo de comercio | 2019-2020 | "
            "no_mapping |") in block
    assert ("| el capex de mantenimiento lo fija el suelo de la mitad de la depreciación | Capex de "
            "mantenimiento | 2021-2022 | floor_binds |") in block
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROIC medio (5 años) | — "
            "| insufficient_history |") in block


def test_figures_with_the_same_explanation_and_years_share_a_row():
    analysis = {"series": {"returns": {"roe": {"2014": cell(reason="insufficient_history:roe")},
                                       "roce": {"2014": cell(reason="insufficient_history:roce")}}},
                "averages": {}}
    (block,) = unknowns_tables(analysis, {"lines": []}).values()
    assert ("| historia insuficiente: no hay años bastantes para calcularla | ROE; ROCE | 2014 | "
            "insufficient_history |") in block
    assert "not_tagged" not in block  # a plain absence is the accounts' own footnote, not a gap


def test_nothing_to_say_is_no_table_and_the_table_is_in_the_report_order():
    assert unknowns_tables({"series": {}, "averages": {}}, {"lines": []}) == {}
    assert TABLE_ORDER[-1] == "unknowns"


def test_apple_has_its_table_of_what_the_engine_does_not_know_and_each_part_fits_a_page(aapl_world):
    parts = [b for n, b in aapl_world.run["tables"].items() if table_base(n) == "unknowns"]
    assert parts and all("| Por qué | Cifras | Años | Código |" in b for b in parts)
    assert all(block_lines(b, UNKNOWNS_WRAP) <= BLOCK_BUDGET for b in parts)
    assert any("| el capex de mantenimiento lo fija el suelo" in b for b in parts)


def test_a_heading_goes_with_the_portrait_table_it_introduces():
    """Before a long portrait table (``unknowns`` is one), a heading left at the foot of a page would be
    its last line (``heading_ends_page``): it travels with the table in a block that is never broken."""
    from valor.pdfreport import body_html

    block = "<!-- valor-table:t -->\n**T**\n\n| a | b |\n|---|---:|\n| x | 1,0 ✓ |\n<!-- /valor-table:t -->"
    html = body_html(f"Texto.\n\n### El título\n\n{block}\n", allow_wide=True)
    assert '<div class="keep"><h3>El título</h3>' in html and html.index("Texto.") < html.index("keep")
````

En `tests/test_report.py`, sustituye:

````python
    # none is restated here and no override is in force
    assert list(first) == [n for n in TABLE_ORDER if n not in ("restatements", "overrides")]
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides")]

````

por:

````python
    # none is restated here, no override is in force and the stubs leave the engine nothing unknown
    assert list(first) == [n for n in TABLE_ORDER if n not in ("restatements", "overrides", "unknowns")]
    assert list(report_tables(*args[:4], None)) == [
        n for n in TABLE_ORDER if n not in ("compare", "restatements", "overrides", "unknowns")]

````

En `tests/test_report.py`, sustituye:

````python
    assert order == [n for n in TABLE_ORDER if n != "overrides"]

````

por:

````python
    assert order == [n for n in TABLE_ORDER if n not in ("overrides", "unknowns")]

````

En `tests/test_report_cli.py`, sustituye:

````python
from valor.report import TABLE_ORDER, spanish

````

por:

````python
from valor.report import TABLE_ORDER, spanish, table_base

````

En `tests/test_report_cli.py`, sustituye:

````python
    assert [n for n in first["order"] if n not in ("restatements", "sources")] == [

````

por:

````python
    bases = list(dict.fromkeys(table_base(n) for n in first["order"]))  # `unknowns` may come in parts
    assert [n for n in bases if n not in ("restatements", "sources")] == [

````

En `tests/test_report_cli.py`, sustituye:

````python
    assert out["order"][-2:] == ["compare", "sources"]

````

por:

````python
    assert list(dict.fromkeys(table_base(n) for n in out["order"]))[-3:] == ["compare", "unknowns", "sources"]

````

En `tests/test_report_golden.py`, sustituye:

````python
        # the last table of the report, maybe in parts; then the sources a note may cite
        assert after and {"compare"} <= {table_base(n) for n in after} <= {"compare", "sources"}
````

por:

````python
        # the last table of the report, maybe in parts; then what the engine does not know, and the sources
        assert after and {"compare"} <= {table_base(n) for n in after} <= {"compare", "unknowns", "sources"}
````

En `tests/test_report_golden.py`, sustituye:

````python
    assert bases[-8:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                          "latest_market", "graham", "compare", "sources"]
````

por:

````python
    assert bases[-9:] == ["latest_quarter", "latest_ytd", "latest_ltm", "latest_balance",
                          "latest_market", "graham", "compare", "unknowns", "sources"]
````

En `tests/test_golden_peers.py`, sustituye:

````python
    # the eighteen of every report plus `restatements`, then the sources a note may cite
    assert [n for n in got["order"] if table_base(n) != "sources"] == TABLE_NAMES
    assert got["order"][-1] == "sources"

````

por:

````python
    # the eighteen of every report plus `restatements`, then what the engine does not know (in parts)
    # and the sources a note may cite
    assert [n for n in got["order"] if table_base(n) not in ("unknowns", "sources")] == TABLE_NAMES
    assert got["order"][-1] == "sources" and "unknowns" in {table_base(n) for n in got["order"]}

````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_unknowns.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'UNKNOWNS_WRAP' from 'valor.report'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

En `src/valor/report.py`, sustituye:

````python
    "latest_market", "graham", "compare")
# The tables
````

por:

````python
    "latest_market", "graham", "compare", "unknowns")
# The tables
````

En `src/valor/report.py`, sustituye:

````python
    built.update(overrides_tables(overrides))

````

por:

````python
    built.update(overrides_tables(overrides))
    built.update(unknowns_tables(analysis, accounts))

````

En `src/valor/report.py`, añade al final:

````python
# ---- what the engine does not know: the first part of «Lo que no sé» (Plan 4) ---------------------

# Why a figure has no value, by the start of its reason; the first that matches. The code itself is
# printed beside it, so nothing is lost when the text is general.
GAP_TEXT = (
    ("insufficient_history", "historia insuficiente: no hay años bastantes para calcularla"),
    ("missing_input:", "falta una cifra de la que se calcula"),
    ("denominator<=0", "denominador nulo o negativo: no significativa"),
    ("no_mapping", "un concepto del informe sin mapear a la línea"),
    ("ambiguous_concept:", "concepto ambiguo: puede ser la línea, su hermana o la suma de ambas"),
    ("filing_missing", "falta el informe de ese año en mitad de la serie"),
    ("per_share_refused:", "por acción, rechazada: el recuento de acciones no casa con el informe"),
    ("quote_", "sin cotización confirmada por dos fuentes"),
    ("ltm_", "los doce meses no salen en la misma base"),
    ("input_not_meaningful:", "una cifra de la que se calcula no es significativa"),
    ("cagr_", "un extremo del crecimiento compuesto no es positivo: no significativo"),
)
# The notes of judgement the engine leaves on a figure that has a value (its mark carries J or E or M),
# which the tables mark but do not explain (Plan 3, Task 7, decision 4).
JUDGEMENT_TEXT = (
    ("floor_binds", "el capex de mantenimiento lo fija el suelo de la mitad de la depreciación"),
    ("floor_exceeds_capex", "el suelo supera el capex: el mantenimiento se toma igual al capex"),
    ("floor_from_da_total", "el suelo usa la depreciación y amortización conjunta"),
    ("leases_inside_debt", "los arrendamientos van dentro de la deuda de la empresa"),
    ("approximation:", "aproximación: EBIT menos los intereses de arrendamientos"),
    ("left_out:", "un año no significativo queda fuera de la media"),
    ("basis_break:", "media a caballo de un cambio de base contable"),
    ("stale_share_count", "recuento de acciones de más de seis meses"),
)
UNKNOWNS_WRAP = 20  # characters of a cell per printed line: a list of figures wraps in a narrow column


def year_ranges(years: Sequence[int]) -> str:
    """``2014-2016, 2019``: the years as runs, so a gap between them is never hidden."""
    runs: list[list[int]] = []
    for year in sorted(set(years)):
        if runs and year == runs[-1][-1] + 1:
            runs[-1].append(year)
        else:
            runs.append([year])
    return ", ".join(str(r[0]) if len(r) == 1 else f"{r[0]}-{r[-1]}" for r in runs) or NO_VALUE


def _explained(code: str, texts: tuple[tuple[str, str], ...]) -> str | None:
    return next((text for prefix, text in texts if code.startswith(prefix)), None)


def unknowns_tables(analysis: dict[str, Any], accounts: dict[str, Any]) -> dict[str, str]:
    """Every figure of the accounts and the metrics that has no value for a reason other than a plain
    absence, and every note of judgement on a figure that has one, grouped by figure and explanation
    with the years they touch. It is what the engine does not know or decided by rule; the note adds
    below it what the analysis does not know. Nothing if there is nothing to say."""
    found: dict[tuple[str, str], dict[str, Any]] = {}

    def add(label: str, key: str | None, code: str, text: str) -> None:
        entry = found.setdefault((label, text), {"years": [], "codes": []})
        if key is not None and key not in entry["years"]:
            entry["years"].append(key)
        family = code.split(":")[0].split("@")[0]  # the kind of reason: its years are in their column
        if family not in entry["codes"]:
            entry["codes"].append(family)

    def read(label: str, key: str | None, cell: dict[str, Any] | None) -> None:
        if cell is None:
            return
        if cell.get("value") is None:
            reason = str(cell.get("reason") or "not_computed")
            if reason not in PLAIN_ABSENCE:
                add(label, key, reason, _explained(reason, GAP_TEXT) or "sin valor")
            return
        for note in cell.get("notes", ()):
            if text := _explained(str(note), JUDGEMENT_TEXT):
                add(label, key, str(note), text)

    for line in accounts.get("lines", []):
        for year in sorted(line["values"], key=int):
            read(line["label"], year, line["values"][year])
    for _, (_, group, rows) in METRIC_GROUPS.items():
        for key, label, _ in rows:
            for year, cell in sorted((analysis.get("series", {}).get(group, {}).get(key) or {}).items()):
                read(label, year, cell)
    for name, windows in analysis.get("averages", {}).items():
        for window, cell in windows.items():
            read(f"{name.upper()} medio ({WINDOW_NOMINAL.get(window, window)})", None, cell)
    if not found:
        return {}
    # one row per explanation and years: the figures that share both are named together
    grouped: dict[tuple[str, str], dict[str, list[str]]] = {}
    for (label, text), entry in found.items():
        row = grouped.setdefault((text, year_ranges([int(y) for y in entry["years"]])),
                                 {"labels": [], "codes": []})
        row["labels"].append(label)
        row["codes"] += [c for c in entry["codes"] if c not in row["codes"]]
    rows: list[Row] = [
        lambda notes, text=text, years=years, row=row: [
            cell_text(text), cell_text("; ".join(row["labels"])), years,
            cell_text(", ".join(row["codes"]))]
        for (text, years), row in grouped.items()]
    extra = ["Lo que el motor no sabe o decidió por regla; la nota añade debajo lo que el análisis no "
             "sabe y lo que el interrogatorio rebajó"]
    return paged("unknowns", "Lo que no sé: el motor", ["Por qué", "Cifras", "Años", "Código"], rows, extra,
                 text_columns=range(1, 4), wrap=UNKNOWNS_WRAP)
````

En `src/valor/pdfreport.py`, sustituye:

````python
div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}

````

por:

````python
div.tbl {{ break-inside: avoid; margin: 0 0 8pt; }}
div.keep {{ break-inside: avoid; }}

````

En `src/valor/pdfreport.py`, sustituye:

````python
    The headings that end a prose piece go with a wide table that follows: left alone at the foot
    of a portrait page they would be its last line. ``lead`` (the marker where the report starts) goes
    inside the first run: outside it, it would be a page of its own."""
    parts = pieces(text)
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text)
            if allow_wide and nxt and nxt.kind == "table" and columns_of(nxt.text) >= WIDE_COLUMNS:
                cut = trailing_headings_start(rendered)
                if cut is not None:
                    chunks += [("port", rendered[:cut]), ("wide", rendered[cut:])]
                    continue
            chunks.append(("port", rendered))
        else:
            wide = allow_wide and columns_of(piece.text) >= WIDE_COLUMNS
            chunks.append(("wide" if wide else "port", table_html(piece.name, piece.text)))

````

por:

````python
    The headings that end a prose piece go with the table that follows: left alone at the foot of a
    page they would be its last line. Before a wide table they open its landscape run; before a portrait
    one they go with it in a ``div.keep``, which is never broken. ``lead`` (the marker where the report
    starts) goes inside the first run: outside it, it would be a page of its own."""
    parts = pieces(text)
    chunks: list[tuple[str, str]] = []  # (orientation, html)
    held = ""  # the headings that close a prose piece, waiting for the portrait table they introduce
    for i, piece in enumerate(parts):
        nxt = parts[i + 1] if i + 1 < len(parts) else None
        if piece.kind == "prose":
            rendered = prose_html(piece.text)
            cut = trailing_headings_start(rendered) if nxt and nxt.kind == "table" else None
            if cut is not None and allow_wide and columns_of(nxt.text) >= WIDE_COLUMNS:
                chunks += [("port", rendered[:cut]), ("wide", rendered[cut:])]
                continue
            if cut is not None:
                rendered, held = rendered[:cut], rendered[cut:]
            chunks.append(("port", rendered))
        else:
            wide = allow_wide and columns_of(piece.text) >= WIDE_COLUMNS
            html = table_html(piece.name, piece.text)
            if held and not wide:
                html = f'<div class="keep">{held}{html}</div>'
            held = ""
            chunks.append(("wide" if wide else "port", html))

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_unknowns.py tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_peers.py tests/test_report_paging.py tests/test_pdf_golden.py tests/test_pdfreport.py tests/test_check_pdf_cli.py
.venv/bin/ruff check -q .
```

Esperado: `289 passed` (la tarea añade 6 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-6"
file = "src/valor/report.py"
old = '            if reason not in PLAIN_ABSENCE:'
new = '            if True:'
tests = ["tests/test_unknowns.py"]
note = "a line the filer does not tag is listed as unknown"

[[mutation]]
task = "p4-6"
file = "src/valor/report.py"
old = '            if text := _explained(str(note), JUDGEMENT_TEXT):'
new = '            if text := None:'
tests = ["tests/test_unknowns.py"]
note = "the notes of judgement are not explained"

[[mutation]]
task = "p4-6"
file = "src/valor/report.py"
old = '        if runs and year == runs[-1][-1] + 1:'
new = '        if runs:'
tests = ["tests/test_unknowns.py"]
note = "a gap between the years is hidden"

[[mutation]]
task = "p4-6"
file = "src/valor/pdfreport.py"
old = '            if held and not wide:'
new = '            if False:'
tests = ["tests/test_unknowns.py"]
note = "a heading is left behind by the portrait table it introduces"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-6
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/report.py src/valor/pdfreport.py tests/test_unknowns.py tests/test_report.py tests/test_report_cli.py tests/test_report_golden.py tests/test_golden_peers.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): what the engine does not know, the first part of «Lo que no sé» (unknowns)"
```

Esperado: ningún `failed` y `ruff` sin salida.

