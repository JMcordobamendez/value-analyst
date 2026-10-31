# value-analyst — Plan 4: la skill, la investigación cualitativa, el interrogatorio y el primer análisis real (vía SEC)

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dejar la skill de Claude Code que hace el análisis (empaquetada en el repositorio como plugin, como `expert-witness`), con la investigación cualitativa, el interrogatorio de auditores y juez y la revisión visual del PDF, y hacer con ella el primer análisis real de punta a punta de una empresa de EE. UU. Todo lo que puede ser determinista se hace en el motor, con pruebas que se ven rechazar y filas de mutación: los juicios de la nota y el nivel de sus fuentes (regla 7 de `check-note`), la lectura citada de ASC 606 (`valor basis-reading`), el registro del interrogatorio y sus reglas (`valor interrogation`, que escribe la sección 11 como tabla del motor), la copia que reciben los auditores (`valor audit-copy`), las páginas del PDF para la revisión visual (`valor pdf-pages`) y la puerta de entrega (`valor check-delivery`). Lo que es de un modelo (redactar, investigar, preguntar, juzgar) vive en ficheros de la skill pequeños y explícitos, comprobados por pruebas deterministas en lo que se puede (estructura, y que cada orden, opción, campo y código que nombran exista en el motor), y en un banco de pruebas del interrogatorio que corre una persona o una sesión con modelo y deja su resultado escrito.

**Architecture:** Sobre el paquete `valor` de los Planes 1 a 3, que no cambia de forma: módulos pequeños y puros más órdenes de la CLI. El fichero de la corrida (`valor-run/1`) gana `judgements` (overrides, cifras reexpresadas, lecturas de base: lo que la nota tiene que responder) y tres tablas del motor (`sources`, `unknowns`, `interrogation`); `check-note` gana la regla 7 (`judgements.py`); `readings.py` guarda la lectura de ASC 606 (migración 3 del almacén); `interrogation.py` valida el registro `<nota>.interrogation.json` y calcula el resultado de cada pregunta; `auditcopy.py`, `pdfpages.py` y `delivery.py` son las tres órdenes de ficheros nuevas. La skill vive en `plugin/` (manifiesto, `SKILL.md`, guías, plantilla de la nota, agentes auditor y juez) y su contrato con el motor en `plugin/skills/value-analyst/contract.toml`, que una prueba compara con la CLI real. El banco de pruebas del interrogatorio está en `evals/interrogation/` con su herramienta `tools/eval_interrogation.py`.

**Tech Stack:** el de los Planes 1 a 3 (Python >= 3.11, `httpx`, `lxml`, SQLite, `markdown-it-py`, WeasyPrint 70, PyMuPDF 2, `pytest`, `ruff`). Ninguna dependencia nueva: las imágenes de las páginas las hace PyMuPDF (`Page.get_pixmap`) y la hoja de contactos también. Claude Code con plugins (marketplace local) en la máquina de Josemi.

**Spec:** `docs/superpowers/specs/2026-10-21-value-analyst-design.md` (secciones «The skill», «Interrogation (skill)», «Qualitative research (skill)», «PDF report» —la revisión visual es de la skill—, «Report template» y «Testing»: los fallos sembrados del interrogatorio y de la investigación cualitativa, y el análisis de EE. UU.; Pluxee es del Plan 7, no de este). **Base:** `main` en `27e2117` (Planes 1 a 3 fusionados), rama `feat/plan4-plan` en `c8e64ea`: **4488 pruebas** (`.venv/bin/python -m pytest -q -p no:cacheprovider`, 6 min 15 s). Donde los planes anteriores quedan desfasados lo dice «Estado tras el Plan 3».

**Lo que este plan no hace.** No planifica ESEF/IFRS (Plan 5), la importación de PDF (Plan 6), el servidor MCP ni Pluxee (Plan 7), ni el módulo de Hermes (fase 2). No lee ni busca el análisis de Pluxee de Josemi. «Lo que este plan deja fuera, y quién lo recoge» está al final.

**Cómo se ha comprobado este plan.** El código de las Tasks 1 a 16 se escribió y se probó sobre una copia de trabajo de `c8e64ea`, y después cada tarea se **reejecutó tal como está escrita** sobre otra copia limpia de `c8e64ea`, en orden, con un programa que aplica los pasos «Fichero…», «sustituye… por…» y «añade al final…» (un ancla que no aparece exactamente una vez es un error; el texto de un bloque es exactamente lo que hay entre sus vallas, con su última línea en blanco si la tiene, y un bloque puede acabar a mitad de línea; «añade al final» deja una línea en blanco antes de lo añadido, dos en un fichero de Python): en cada tarea las pruebas nuevas fallaron antes del código (el «Esperado» del paso 2 es lo que salió), pasaron después (el del paso 4) y `ruff` salió limpio. El árbol final es idéntico, fichero a fichero, al de redacción, y la suite completa pasa en él con `VALOR_REQUIRE_GOLDEN=1`: **4695 pruebas** en 5 min 11 s. Las 104 filas de mutación (`p4-1` a `p4-16`) se corrieron con `tools/mutate.py`: ninguna sobrevive y todas mueren por una aserción. Tras las dos revisiones (`.handoff/plan4/plan4-review-A.md` y `plan4-review-B.md`) el plan se enmendó y esta comprobación entera se repitió sobre una copia limpia del código de la cabeza nueva; `.handoff/plan4/planner-report.md` lleva, en «Enmiendas», qué cambió por cada hallazgo. Lo que no se pudo comprobar aquí, porque necesita red o un modelo, está marcado **[máquina de Josemi]** y lo recoge la Task 18: la instalación del plugin en Claude Code, las ejecuciones del banco de pruebas con modelos reales y el análisis real (SEC y Alpha Vantage en vivo). Quien obtenga otra cifra no la da por buena ni toca el código para que coincida: lee el hallazgo.

**Cómo se cuentan las pruebas.** La base es **4488** (`.venv/bin/python -m pytest -q -p no:cacheprovider` sobre `c8e64ea`); al final de la Task 16, **4695**. Los pasos que corren la suite entera dicen «ningún `failed`» y no una cifra; cada tarea dice cuántas funciones de prueba añade.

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

Todas las tareas las cumplen implícitamente; las de los Planes 1 a 3 siguen vigentes (procedencia en cada cifra, `Decimal` siempre, nada rellena un hueco con una estimación, modo `offline`, pruebas sin red, JSON por stdout con códigos de salida 0, 1, 2 y 3, una `override` sin aprobación y visible, la clave de cotizaciones y el User-Agent de la SEC no salen en ningún mensaje, el informe no da precio objetivo ni veredicto, commits con la dirección noreply de GitHub y los trailers del encargo, nunca `git push` ni abrir PR). Los `git commit` de las tareas llevan `-m "$TRAILERS"`: cada sesión define antes `TRAILERS` con las dos líneas de su encargo (`Co-Authored-By: …` y `Claude-Session: …`, separadas por un salto de línea). Este plan añade, con las palabras de la spec:

- **La skill** «shipped in the repo as a Claude Code plugin (like `expert-witness`) and installed with user scope. Files in English; reports in Spanish». Sigue los diez pasos de la spec en su orden y no se salta ninguno: `find` → `fetch` → huecos y overrides → Lynch → métricas y tablas → texto cualitativo con referencias y citas → montar la nota y `render-note` → `check-note` → interrogatorio → PDF (`render-pdf`, `check-pdf`, revisión visual).
- **Ningún número lo calcula ni lo estima un modelo.** En la prosa una cifra del motor es `{{valor:…}}`; una cifra de la web es `[externa, no verificada: <URL>]` y no entra en las tablas; las tablas las pega la skill tal cual salen del motor. La skill no escribe tablas a mano (Task 12, `hand_table`).
- **Interrogatorio** (spec): tres auditores en modelos distintos, ciegos entre sí y al razonamiento del analista, con postura de abogado del diablo y su tesis contraria en dos o tres frases; «at most 10 questions, at most 2 of them *dato*», cada una anclada a una frase, cifra o celda y con su tipo (*dato*, *cita*, *juicio*, *omisión*); **una pregunta obligatoria por override**, fuera del tope, hecha por un auditor que rota (el turno lo fija el id del override); el analista responde con *sostenida*, *corregida*, *disputada* o *no lo sé*, nunca con prosa sola; un juez neutral (Sonnet), que no ve la tesis contraria, dictamina *respaldada*, *no respaldada* o *disputada*; una *no respaldada* tiene una ronda más y, si sigue, la afirmación pasa a *no lo sé*; no hay tercera ronda; el juez no puede convertir una *disputada* en *no lo sé*. Una override dictaminada *no respaldada* se retira (`valor override remove`) y sus cifras vuelven a `missing:no_mapping`. El registro es `<nota>.interrogation.json` y la sección 11 de la nota. Una *corregida* y un *no lo sé* cambian la nota (el texto anclado no sigue tal cual). Después, `render-note` y `check-note` otra vez.
- **Los auditores** reciben una copia de la corrida en un directorio de trabajo aparte, fuera de la carpeta del análisis (la nota, `run.json`, `check.json` y el texto de los documentos guardados) y las órdenes de `valor` de solo lectura, más búsqueda y descarga web «under the same tiers and snapshot rule» (guardan sus fuentes con `valor snapshot` en su propia copia); **nunca la bóveda** («the vault holds live credentials»). El juez recibe otra copia, sin almacén y sin el registro con las tesis. Claude Code no deja limitar `Bash` a una carpeta: que un subagente no salga de la suya es de convención (su encargo), y la Task 18 lo revisa en las trazas.
- **Investigación cualitativa** (spec): primero los informes; luego la web, «generously»; niveles A (oficial), B (la empresa), C (independiente), D (voz de clientes y empleados, opinión, nunca un hecho, nunca sola); excluidos los resúmenes de IA, las granjas de contenido y lo que no tiene autor o fecha; «a moat source rated present, a management assessment, or a Fisher point answered needs either an A source or two independent sources from B/C, one of them C»; si no, «no lo sé» o «evidencia débil»; un foso apoyado solo en B lleva «según la empresa»; la dirección y la propiedad son investigación obligatoria (trayectoria, dichos frente a hechos, visión, alineamiento y retribución, tipo de propietario, virtudes estoicas, señales de alarma); toda fuente citada se guarda (`valor snapshot`); lo que tiene más de tres años y sostiene algo actual se marca; las cifras de la web nunca entran en las tablas.
- **La revisión visual del PDF es de la skill**: renderiza cada página a PNG y una hoja de contactos, las mira todas, arregla la hoja de estilos o la maquetación de la tabla (nunca las cifras), vuelve a imprimir y a comprobar, y deja escrito lo que encontró junto al informe. El análisis se entrega solo cuando `render-pdf`, `check-pdf` y la revisión visual pasan.
- **Las órdenes nuevas de ficheros** (`interrogation`, `audit-copy`, `pdf-pages`, `check-delivery`) no abren el almacén ni leen la configuración (`no_config=True`), como `render-note` y `check-note`. Sus errores son JSON con la forma de siempre (`{"error": <código>, "message": …}` más campos propios) y códigos estables, que la skill lee por `code`.
- **Lo que la skill nombra existe.** Cada orden, opción, campo de JSON y código de error que un fichero de la skill nombra está en `contract.toml` (o en su `[vocabulary]`, comprobado contra el código fuente), y una prueba lo compara con la CLI real (Task 13), en los dos sentidos: lo del contrato existe, y lo que la prosa de la skill nombra entre comillas invertidas está en el contrato. Cambiar el nombre de un campo rompe una prueba, no la skill.

## Decisiones fuera de la spec (o que la precisan)

Cada tarea detalla las suyas en su cabecera; estas son las que cambian algo que el lector podría dar por hecho.

1. **La corrida dice qué juicios tiene que responder la nota (Task 1).** `run.json` gana `judgements`: `overrides` (los de la tabla de la Ficha, con su `line_item`), `restatements` (cada cifra con la bandera `restated` y sus dos informes) y `basis_readings` (Task 3). Es de ahí de donde salen las preguntas obligatorias del interrogatorio y la regla de que la nota cite el informe que reexpresa (Task 12). Una corrida escrita antes de este plan no tiene ninguno (lista vacía de cada uno).
2. **Las etiquetas de las líneas se traducen en un fichero aparte, `data/labels_es.toml`, y solo para el informe (Task 2).** El plan de cuentas (`chart.toml`), sus ids, su versión y `valor accounts` no cambian, así que nada obliga a volver a bajar los datos. `report-tables` pasa las cuentas por `in_spanish` antes de hacer las tablas; las funciones de `report.py` imprimen la etiqueta que traiga la línea. La leyenda de las marcas del PDF pasa a `marks.LEGEND_ES`; `valor accounts --table` sigue con la inglesa.
3. **ASC 606 es una lectura de la skill, citada, que el motor comprueba y aplica sin `fetch` (Task 3).** `valor basis-reading <empresa> asc606 --first-year FY --method full_retrospective|modified_retrospective|not_material --document <accession> --section "<sección>" --quote "<texto>" --reason "<texto>"`. La cita se verifica con la misma regla 3 de `check-note` contra el texto guardado de ese informe; una lectura que no se puede citar no se guarda. Efectos: la línea de ASC 606 de las tablas dice el método, el informe y la sección (y usa el año de la lectura, no 2018); el método retrospectivo modificado añade un evento al registro de cambios de base, así que la media cuyo saldo inicial está en la base antigua lleva `M`. El completo y el «sin efecto material» no añaden evento. Una lectura es un juicio: va en `judgements.basis_readings` y tiene su pregunta obligatoria, como un override.
4. **Los juicios de la nota llevan un marcador con sus fuentes, y `check-note` comprueba los niveles (Task 4).** `[juicio: <clave>=<valor>; fuentes: <ids>; <calificativos>]`, con un vocabulario cerrado (`judgements.KEYS`: las cinco fuentes de foso, el foso y su confianza, Lynch, los quince puntos de Fisher, la dirección, la propiedad, las cuatro virtudes, las promesas y la voz de clientes y empleados). La spec da la regla de evidencia pero no la forma; sin una forma, la regla no se puede comprobar. El motor comprueba lo que los niveles permiten, nunca lo que las fuentes dicen (eso es del interrogatorio): dos fuentes del mismo dominio son una; una fuente D citada fuera de un párrafo de la voz de clientes o empleados es «opinión como hecho»; una promesa y la categoría de Lynch necesitan una cifra del motor en su párrafo; una fuente de más de tres años pide «fuente antigua».
5. **Las fuentes excluidas que se pueden reconocer por su dominio se rechazan al guardarlas (Task 5).** `data/excluded_sources.toml` lista los servicios de respuestas de IA; `valor snapshot` los rechaza con `snapshot_excluded`. Las granjas de contenido y lo que no tiene autor ni fecha no se reconocen por el dominio: los juzga la skill y el interrogatorio. El nivel de cada fuente se ve en la tabla `sources` de la corrida («Fuentes»), que el motor rehace en cada `report-tables --run` y en cada `snapshot`: la spec pide «tiers, shown with every citation», y una cita lleva el id que la tabla resuelve a su nivel, su fecha y su antigüedad.
6. **«Lo que no sé» empieza con una tabla del motor, `unknowns` (Task 6).** Las cifras sin valor de las cuentas y de las métricas, agrupadas por línea y motivo, y las notas de juicio que el motor dejó en una cifra (`floor_binds`, `left_out:AAAA`, `basis_break:…`, la ventana por criterio) explicadas en español. Así se cumple lo que el Plan 3 aplazó («explicar bajo un ✓J las notas de juicio … dentro de "Lo que no sé", sin tocar las tablas») sin cambiar los bytes de ninguna tabla ya fijada. La skill añade debajo, en prosa, los juicios débiles y lo que el interrogatorio rebajó.
7. **El registro del interrogatorio tiene un formato propio, `valor-interrogation/1`, que valida el motor (Tasks 7 y 8).** La spec dice qué se guarda pero no cómo, y sin formato no hay regla que comprobar. Las decisiones que no están en la spec: (a) los textos libres del registro (preguntas, respuestas, tesis, posturas, cambios, motivos) **no llevan cifras**: entran en una tabla del motor, cuyas cifras `check-note` da por buenas byte a byte, así que una cifra ahí saltaría las comprobaciones; la cifra va en la prueba (`{"kind": "valor", …}`); (b) cada pregunta se ancla a un texto que está tal cual en la nota interrogada, guardada aparte (`<nota>.audited.md`, con su hash); (c) una respuesta *no lo sé* no va al juez (no afirma nada que juzgar) y lleva el texto que pasa a la sección 10, que la orden busca allí; (d) el resultado final no lo escribe nadie: lo calcula el motor de las rondas y los dictámenes (`final_outcome`); (e) la pregunta obligatoria de un override o una lectura que ya no está en la corrida solo vale si acabó en *no lo sé* (se retiró por eso); (f) su turno lo fija el id del juicio, no su posición, para que retirar uno no cambie a quién le tocaban los demás; (g) el registro dice el modelo del juez, y las anclas y las retiradas tienen un mínimo (doce caracteres, cuatro palabras), para que no casen con cualquier nota.
8. **La sección 11 es una tabla del motor, `interrogation`, que escribe `valor interrogation` en la corrida (Task 9).** La orden valida el registro contra la nota y la corrida, se niega mientras quede en la corrida un override o una lectura que el interrogatorio rebajó a *no lo sé* (`override_not_removed`, `basis_reading_not_removed`), y si todo está bien añade la tabla a `tables`, a `order` y a `required`. La nota la pega con `{{valor-table:interrogation}}`, `render-note` la pone y `check-note` la compara byte a byte y la exige. Un `report-tables --run` nuevo la borra (la corrida es otra): hay que repetir la validación, que es lo que la spec manda.
9. **Los auditores trabajan sobre una copia hecha por el motor (`valor audit-copy`, Task 10).** La nota, la corrida con las rutas de los textos reescritas a la copia, `check.json`, el texto de cada documento y de cada instantánea, y, si se pide, una copia de la base de datos para las órdenes de solo lectura (`VALOR_DATA_DIR=<copia>/data VALOR_OFFLINE=1`). Nunca la configuración, nunca la bóveda; la orden se niega a copiar a una carpeta que no está vacía o que está dentro de la carpeta del análisis («in a scratch directory», `audit_copy_inside_analysis`), y a copiar una nota distinta de la que pasó `check-note` (`note_changed_since_check`), y comprueba que las citas siguen verificándose en la copia.
10. **Las páginas del PDF las renderiza el motor (`valor pdf-pages`, Task 11)**, para que la revisión visual no dependa de herramientas de la máquina: un PNG por página y una hoja de contactos, a una resolución fija. El registro de la revisión es `<informe>.review.json` (`valor-review/1`): una entrada por página del `pdfcheck.json`, los defectos encontrados, qué se cambió y `ok`. `check-delivery` lo exige.
11. **La entrega tiene una puerta del motor, `valor check-delivery <nota> <run>` (Task 12).** No sustituye a ninguna comprobación: lee lo que dejaron las demás y dice qué falta, por `code`: las doce secciones de la plantilla en su orden, las tablas que la plantilla exige (`summary_figures`, `sources`, `unknowns`, `interrogation`, y `overrides` si hay), las claves de juicio obligatorias, ningún hueco de la plantilla sin rellenar, ninguna tabla escrita a mano, ninguna URL desnuda, la línea «Sin precio objetivo ni veredicto: la decisión es tuya», cada informe que reexpresa citado en la nota, ninguna URL externa sin instantánea (sin ella no hay nivel), `check.json`, el PDF, su `pdfcheck.json` y la revisión visual, todos de esta nota y esta corrida, y el nombre `<Empresa> (<TICKER>) <AAAA-MM-DD>`.
12. **El contrato entre la skill y el motor es un fichero, `contract.toml` (Task 13).** Las órdenes, opciones, campos de JSON y códigos de error que la skill usa. Una prueba lo compara con `build_parser()`, con la salida real de cada orden sobre los datos congelados de Apple y con los códigos que el código fuente define; otra comprueba que cada `valor <orden>` y cada `--opción` escritos en los ficheros de la skill están en el contrato, y una tercera que cada campo y cada código que la prosa de la skill nombra también (o en `[vocabulary]`, cuyos nombres se buscan en el código fuente).
13. **El banco de pruebas del interrogatorio es un mundo cerrado (Task 16).** Cuatro casos y un control sobre la corrida congelada de Apple y unas fuentes de prueba escritas en el propio banco (instantáneas sembradas sin red): un foso inventado, una cita recortada que invierte su sentido, una tendencia en el año equivocado sin número, y una afirmación sólida con su cita que un auditor ataca; el control es la nota base sin nada sembrado. Los encargos de los auditores y del juez no describen los fallos sembrados ni lo que el banco espera, lo que cada caso espera está en un fichero fuera de las carpetas del análisis y de las copias, y las copias en un directorio aparte: un acierto mide resistencia, no obediencia. Ojo: `evals/interrogation/cases.toml` y `tools/eval_interrogation.py` están en el repositorio y dicen qué siembra cada caso; que un subagente no los lea es de convención, como su carpeta (la Task 18 lo comprueba en las trazas). Los auditores del banco no buscan en la web: lo que tienen que encontrar está en la copia, y así un resultado no depende de lo que haya en internet ese día. La herramienta prepara los casos (sin red, aquí) y puntúa los registros que deja la sesión (sin red, aquí); la ejecución, con modelos, es de la Task 18.
14. **La empresa del primer análisis real la elige Josemi (Task 18)**, con estas condiciones: no financiera, con 10-K, al menos doce ejercicios en la SEC, ticker de una a cinco letras (para la cotización) y que no sea de las cuatro doradas (Apple, Coca-Cola, Walmart, Micron), para que el análisis vea datos que las pruebas no conocen.

## Review Focus

Siete entradas que la spec implica, que ninguna tarea de «camino feliz» ejercita y que es más probable que le estallen a Josemi; cada una tiene su prueba en la tarea que posee el código (entre paréntesis).

1. **Un foso «presente» con una sola fuente de la empresa no pasa, aunque la cita sea literal.** Es el sesgo más probable de un analista que lee primero la presentación a inversores (Task 4: `test_a_judgement_its_sources_do_not_allow_is_a_finding`, casos `judgement_company_only` y `judgement_d_alone`).
2. **Un interrogatorio no puede saltarse un override.** Si la pregunta obligatoria falta o la hace el auditor que no toca, la sección 11 no se escribe (Task 7: `test_every_override_and_reading_has_its_mandatory_question_from_the_rotating_auditor`; retirar uno no mueve el turno de los demás, `test_removing_one_override_does_not_move_the_turn_of_the_others`), y un override rebajado a *no lo sé* que sigue en la corrida bloquea la orden (Task 9: `test_an_override_the_interrogation_did_not_support_must_be_removed_first`).
3. **El juez no puede llevar una disputa a «no lo sé», ni el analista saltarse la segunda ronda.** El resultado lo calcula el motor (Task 8: `test_the_final_outcome_is_computed_from_the_rounds_never_typed`, `test_a_disputed_verdict_keeps_the_claim_disputed`, `test_an_unsupported_answer_needs_its_second_round_and_there_is_no_third`).
4. **Una cifra no entra en la sección 11 por la puerta de atrás.** La tabla del interrogatorio es del motor y `check-note` la da por buena byte a byte; si un texto libre llevara una cifra, nadie la comprobaría (Task 7: `test_free_text_carries_no_figures`).
5. **Los auditores nunca ven la bóveda ni la configuración, y lo que leen es lo que se comprobó.** La copia no lleva nada de `~/.config` y sus citas siguen verificándose (Task 10: `test_the_copy_holds_what_the_auditors_need_and_nothing_of_the_config`, `test_the_citations_of_the_note_still_verify_in_the_copy`, `test_the_copy_goes_outside_the_folder_of_the_analysis`).
6. **Un análisis no se da por entregado sin la revisión visual de todas las páginas.** Un registro de revisión con una página de menos, o de otro PDF, es un hallazgo (Task 12: `test_a_review_that_skips_a_page_or_is_of_another_pdf_blocks_delivery`).
7. **La skill no puede llamar a lo que no existe.** Una orden, una opción o un campo que la skill nombra y la CLI no tiene rompe una prueba (Task 13: `test_every_command_and_option_the_skill_names_exists`, `test_every_json_field_the_skill_reads_is_in_the_real_output`, `test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine`).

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

**Orden y paralelismo.** El orden numérico es el validado. Ficheros compartidos: `cli.py` lo tocan 1, 2, 3, 5, 9, 10, 11 y 12; `report.py`, 2, 3, 5 y 6; `pdfreport.py`, 2 y 6; `interrogation.py`, 7, 8 y 9 (en cadena); las pruebas `test_report_cli.py`, `test_report_golden.py` y `test_golden_peers.py`, 2, 5 y 6 (en ese orden: cada una cambia lo que la anterior dejó). Dependencias: la 1 va primero (la consumen 3, 7, 8, 9 y 12). Tras la 1 pueden ir a la vez, en árboles separados, **2, 3 y 4** (2 y 3 se unen a mano en `report.py` y `cli.py`: tocan funciones distintas, salvo la línea de `accounts` de `cmd_report_tables`, que la 3 toma ya traducida; 4 no comparte fichero con nadie). **9 → 10 → 11 → 12 es una cadena** por `cli.py`: la 10 inserta su orden delante de `cmd_interrogation` y ancla en el `set_defaults` de la 9, la 11 ancla en el de la 10 y la 12 en el de la 11; no van a la vez salvo uniendo `cli.py` a mano. La 5 espera a la 1, la 2 y la 3 (`report.py`, `runfile.py`, y su ancla `tables = report_tables(` de `cli.py` solo existe tras la 3); la 6 a la 2, la 3 y la 5 (`report.py`). La cadena 7 → 8 espera a la 1 y puede ir a la vez que 2 a 6; la 9 espera a la 8 **y a la 5** (importa `RUN_ORDER`). Mapa comprobado en la re-revisión: 1; después, a la vez, A = 2 → 3 → 5 → 6, B = 7 → 8 y C = 4; la 9 tras 5 y 8; 10 → 11 → 12; 13; 14 y 15 a la vez; 16; 17; 18. La 12 espera además a 4, 5 y 6. La 13 espera a todas las del motor (1 a 12): su prueba de contrato corre cada orden. 14 y 15 esperan a la 13 y pueden ir a la vez (ficheros distintos de `plugin/`). La 16 espera a 10, 14 y 15. La 17, a todas. La 18 es la última y es **[máquina de Josemi]**.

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
old = 'judgements={"overrides": in_force, "restatements": restated_figures(accounts)'
new = 'judgements={"overrides": [], "restatements": restated_figures(accounts)'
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
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(run): the run file lists what the note must answer for (judgements)" -m "$TRAILERS"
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
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): the report in Spanish, line labels and the legend of the marks" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 3: ASC 606: la lectura de la skill, citada y comprobada (`valor basis-reading`)

El Plan 2 registró el único cambio de base que se ve en las etiquetas (ASC 842) y dejó ASC 606 para este plan: «ASC 606 (ingresos) y otros cambios no se detectan por etiquetas y quedan aplazados al Plan 4 (lectura de las políticas contables por la skill)», y en las tablas «la lectura de las políticas de cada empresa para decir *si* hubo ajuste, y la bandera `basis_break` en las cifras, siguen siendo del Plan 4». Hoy toda tabla cuyos años cruzan 2018 lleva un aviso genérico. Esta tarea da a la skill una orden para dejar escrito lo que leyó, con la cita que el motor comprueba, y hace que el motor la use.

Decisiones fuera de la spec:

1. **Una lectura es un juicio citado, como un override, y se aplica sin aprobación.** `valor basis-reading <empresa> asc606 --first-year FY --method full_retrospective|modified_retrospective|not_material --document <accession> --section "<sección>" --quote "<texto>" --reason "<texto>"`. El motor solo comprueba que la cita está en la sección citada de un informe que guardó (la misma `citations.verify` de la regla 3 de `check-note`); si no está, no se guarda (`citation_quote_not_found`, `citation_quote_elsewhere`, `reading_unknown_document`). `valor basis-reading remove <id>` la retira. Una en vigor por empresa y evento (`reading_exists`). Va en `judgements.basis_readings` de la corrida y el interrogatorio le dedica una pregunta obligatoria (Task 7).
2. **Se guarda en el almacén (migración 3, tabla `basis_reading`) y surte efecto en el siguiente `report-tables`, sin `fetch`:** no cambia ninguna cifra guardada, solo cómo se leen.
3. **Efectos.** (a) La línea de ASC 606 de las tablas pasa a decir qué se leyó (el método, el informe y la sección) y usa el año de la lectura, no 2018 (Apple adoptó en su FY2019). (b) El método retrospectivo modificado añade un evento `asc606` al registro de cambios de base del año de adopción, con las líneas de balance de las medias (activo total, pasivo corriente, pasivo total, patrimonio): la media de ese año y el anterior lleva `M`, como con ASC 842. (c) El completo reexpresó los comparativos (el motor ya usa el valor reexpresado, marca `R`) y «sin efecto material» no rompe nada: ninguno añade evento. Con «sin efecto material» la tabla conserva además el aviso genérico, al lado de la lectura: es la lectura más cómoda y la que menos se ve, y el aviso se queda hasta que el interrogatorio la sostenga.
4. **La cita tiene que nombrar el método que respalda** (`reading_quote_method`): «full retrospective» para el completo, «modified retrospective» para el modificado y «not material», «immaterial» o «did not have a material effect» para el no material. Es una comprobación de palabras, no de sentido, pero impide que una cita literal y ajena (la de otro método) apague el aviso.
5. **Los años posibles de adopción son 2017 a 2019** (obligatoria para ejercicios que empiezan después del 15 de diciembre de 2017; adopción anticipada un año antes). Un año fuera es un error de uso, no un juicio.

**Files:**
- Create: `src/valor/readings.py`, `tests/test_basis_reading.py`
- Modify: `src/valor/store.py`, `src/valor/report.py`, `src/valor/cli.py`, `tests/test_store.py`, `tests/test_chart_closure.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `citations.Source`, `verify`, `sources_of`; `runfile.document_entries`; `store.Store`, `Company`, `MIGRATIONS`; `report.asc606_extra`, `crosses_asc606`, `ASC606_NOTE`; `calc.Grid.average` (lee `basis_events`); `cli._analysable`, `cmd_gaps`, `cmd_report_tables`; Task 1 (`judgements`).
- Produces: `valor.readings`: `EVENTS`, `METHODS`, `METHOD_WORDS`, `ASC606_LINES`, `ReadingError(code)`, `BasisReading` (`as_entry()`), `add_reading`, `get_reading`, `remove_reading`, `readings_for`, `basis_events_of`, `with_readings`. `store.SCHEMA_V3`. `report.ASC606_READ` y el parámetro `reading` de `asc606_extra` y `first` de `crosses_asc606`. La orden `valor basis-reading` y su `remove`; `valor gaps` lista `basis_readings`; `report-tables --run` escribe `judgements.basis_readings`.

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
Under the full retrospective method the comparative periods would have been restated in full.
The adoption of the new revenue standard did not have a material effect on net sales.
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
    record(world, capsys, method="full_retrospective",
           quote="Under the full retrospective method the comparative periods would have been restated")
    roe = run_cli(world, "metrics", "AAPL")["series"]["returns"]["roe"]["2019"]
    assert "M" not in roe["mark"]
    path = world / "notes" / "f.json"
    report_tables(world, "--run", str(path))
    assert "por el método retrospectivo completo" in json.loads(path.read_text(encoding="utf-8"))[
        "tables"]["accounts_is"]


@pytest.mark.parametrize("quote, section, code", [
    ("using the modified retrospective transition method, and the prior periods were restated", "Note 1",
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


def test_the_quotation_names_the_method_it_backs(world, capsys):
    """A quotation that is in the filing but says another method does not back the reading (the fixture's
    note says all three, which a real one would not: what the passage means in context is the
    interrogation's to attack)."""
    code, out = record(world, capsys, method="not_material")  # QUOTE says «modified retrospective»
    assert code == 1 and out["error"] == "reading_quote_method"
    assert run_cli(world, "gaps", "AAPL")["basis_readings"] == []


def test_a_reading_of_no_material_effect_keeps_the_generic_warning_beside_it(world, capsys):
    quote = "The adoption of the new revenue standard did not have a material effect on net sales"
    code, _ = record(world, capsys, method="not_material", quote=quote)
    assert code == 0
    path = world / "notes" / "n.json"
    report_tables(world, "--run", str(path))
    table = json.loads(path.read_text(encoding="utf-8"))["tables"]["accounts_is"]
    assert "su efecto no fue material" in table and "los años cruzan esa adopción" in table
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

Esperado: `10 failed`; el primer error: `assert (1 == 0)`. Fallan porque `basis-reading` no es una orden (`main` devuelve 1 con `usage`). Las aserciones cambiadas de `tests/test_store.py` (versión 4 del esquema) no se corren aquí: fallarían por la versión y las corre el paso 4.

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

import re
import sqlite3
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from valor.citations import Source, verify
from valor.store import Company, Store

EVENTS = {"asc606": (2017, 2019)}  # the fiscal years an adoption can fall in (early adoption: 2017)
METHODS = ("full_retrospective", "modified_retrospective", "not_material")
# What the quotation must say for each method: a quotation that is in the filing but names another method
# (or none) does not back the reading. The interrogation judges the rest (context, the right standard).
METHOD_WORDS = {
    "full_retrospective": re.compile(r"\bfull(y)?[\s-]+retrospective", re.I),
    "modified_retrospective": re.compile(r"\bmodified[\s-]+retrospective", re.I),
    "not_material": re.compile(r"\b(not|no|did not have a|would not have a)\s+material\b|\bimmaterial\b",
                               re.I),
}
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
    if not METHOD_WORDS[method].search(quote):
        raise ReadingError("reading_quote_method", f"the quotation does not say {method.replace('_', ' ')}: "
                                                   "quote the sentence of the filing that names the method")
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
    read = ASC606_READ[reading["method"]].format(year=reading["first_fiscal_year"],
                                                 document=clean(reading["document"]),
                                                 section=clean(reading["section"]))
    # «no material effect» is the reading that would silence the warning: it stays beside it
    return [ASC606_NOTE, read] if reading["method"] == "not_material" else [read]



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

Esperado: `57 passed` (la tarea añade 9 funciones de prueba) y `ruff` sin salida.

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
old = '    read = ASC606_READ[reading["method"]].format('
new = '    read = ASC606_NOTE.format('
tests = ["tests/test_basis_reading.py"]
note = "the tables keep the generic ASC 606 line after a reading"

[[mutation]]
task = "p4-3"
file = "src/valor/cli.py"
old = '    return with_readings(company, readings_for(ctx.store, company.company_id))'
new = '    return company'
tests = ["tests/test_basis_reading.py"]
note = "the metrics ignore the reading of a modified adoption"

[[mutation]]
task = "p4-3"
file = "src/valor/readings.py"
old = '    if not METHOD_WORDS[method].search(quote):'
new = '    if False:'
tests = ["tests/test_basis_reading.py"]
note = "a quotation that names another method backs the reading"

[[mutation]]
task = "p4-3"
file = "src/valor/report.py"
old = '    return [ASC606_NOTE, read] if reading["method"] == "not_material" else [read]'
new = '    return [read]'
tests = ["tests/test_basis_reading.py"]
note = "a reading of no material effect silences the generic warning"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-3
```

Esperado: 7 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 7, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/readings.py src/valor/store.py src/valor/report.py src/valor/cli.py tests/test_basis_reading.py tests/test_store.py tests/test_chart_closure.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(readings): the skill's reading of ASC 606, cited and checked (valor basis-reading)" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 4: Regla 7 de `check-note`: los juicios de la nota y el nivel de sus fuentes

La spec fija los niveles de las fuentes y la regla de evidencia de los juicios («a moat source rated present, a management assessment, or a Fisher point answered needs either an A source or two independent sources from B/C, one of them C … D can support or contradict … but never stands alone. Otherwise it is "no lo sé" or carries "evidencia débil"») y pide verlas rechazar: «a moat rated present on a single B source; a citation to an excluded source type; a D-tier review pattern stated as fact or standing alone behind a moat; a management promise quoted without the later result it is set against». Sin una forma escrita del juicio no hay regla que comprobar. Esta tarea la define (`[juicio: …]`) y la comprueba en `check-note` como regla 7.

Decisiones fuera de la spec:

1. **Un marcador por juicio, con un vocabulario cerrado:** `[juicio: <clave>=<valor>; fuentes: <ids>; <calificativos>]`. Las claves (`judgements.KEYS`) son las de la plantilla: las cinco fuentes de foso de Dorsey, el foso y su confianza, Lynch (con las categorías del motor, las de `--lynch`), los quince puntos de Fisher (`fisher.p01` a `fisher.p15`), cinco aspectos de la dirección, la propiedad, las cuatro virtudes estoicas, las promesas y la voz de clientes y empleados. Los calificativos son los de la spec («evidencia débil», «según la empresa», «fuente antigua») y `muestra=N`.
2. **El motor comprueba lo que los niveles permiten, nunca lo que las fuentes dicen.** Un informe guardado es nivel A; una instantánea, el que se le dio al guardarla. Dos fuentes del mismo dominio son una. Un juicio que afirma algo sin fuentes, con solo fuentes D, con solo B y sin «según la empresa», o débil sin «evidencia débil», es un hallazgo. Que la fuente diga de verdad lo que la nota afirma es del interrogatorio.
3. **Una fuente web sin fecha es débil.** La spec excluye lo que no tiene fecha establecida y pide que cada fuente web la muestre: una instantánea guardada sin `--published` no cuenta como una de las «two independent B/C sources» (el juicio pide «evidencia débil»), aunque sigue pudiéndose citar.
4. **Lo que la spec dice de D, de las promesas y de Lynch se comprueba por su forma.** Una cita de una fuente D fuera de un párrafo de `voz.clientes` o `voz.empleados` es «opinión como hecho» (`opinion_as_fact`); un patrón de reseñas declara su muestra (`muestra=N`, 30 como mínimo) y lee dos sitios al menos; una `promesa` y la categoría de `lynch` necesitan una cifra del motor (`{{valor:…}}`) en su párrafo; una fuente de más de tres años pide «fuente antigua».
5. **Una promesa no pasa por la regla de evidencia:** lo prometido es palabra de la empresa (B es su fuente natural); lo que se comprueba es que nombre dónde se prometió y que su resultado esté al lado.
6. **El marcador se blanquea como una cita**, así que las cifras de los ids que nombra (`0000320193-23-000106`) no son números sin dueño; uno mal escrito es un hallazgo y sus cifras se informan una vez, con él. `check.json` cuenta los marcadores (`counts.judgements`). Una nota sin marcadores (todas las del Plan 3) no cambia.
7. **Las fuentes excluidas por tipo** (resúmenes de IA) se rechazan al guardarlas, no aquí (Task 5): una nota no puede citar lo que no está en la corrida.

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
        {"id": "web-c00000000nod", "tier": "C", "url": "https://undated.example.org/c", "stale": None},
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
    "[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000nod; evidencia débil]",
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
    # a web source without a date does not count: one dated C and one undated C are weak
    ("[juicio: foso.intangibles=presente; fuentes: web-c00000000001, web-c00000000nod]", "judgement_weak"),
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
(that is the interrogation's): a judgement that needs evidence needs an A source, or two independent B/C
sources (two hosts, each with its date) one of them C; otherwise it carries «evidencia débil», and one
that rests on the company's word alone (B) carries «según la empresa». A D source (reviews, forums)
supports or contradicts but never stands alone, except in a pattern of the voice of customers or
employees, which states its sample (``muestra=N``) and draws on two sites at least; a D source quoted
anywhere else is opinion stated as fact. A promise names where it was made (the company's word: any
tier) and is set against its result, an engine figure of the same paragraph; the Lynch category is
justified from the data, likewise. A source older than three years carries «fuente antigua».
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
        out += _evidence(mk, cited, problem)
    if any(stale for _, _, stale in cited) and OLD not in mk.qualifiers:
        out.append(problem("judgement_stale_source", f"a source older than three years carries «{OLD}»"))
    return out


def _evidence(mk: Marker, cited: list[tuple[str, str, bool | None]], problem) -> list[Problem]:
    """The evidence rule for a judgement that states something. A web source without a date is weak: it
    counts toward neither half of the rule (spec: every web source shows its date)."""
    if not cited:
        return [problem("judgement_without_source", "a judgement that states something names its "
                                                    "sources (fuentes: <ids>)")]
    standing = [(t, h) for t, h, _ in cited if t != "D"]
    dated = [(t, h) for t, h, stale in cited if t != "D" and stale is not None]
    if not standing:
        return [problem("judgement_d_alone", "reviews and forums (D) never stand alone behind a "
                                             "judgement: they support or contradict an A, B or C source")]
    if all(t == "B" for t, _ in standing):
        return [] if COMPANY in mk.qualifiers else [problem(
            "judgement_company_only", f"it rests on the company's word alone (B): it carries «{COMPANY}»")]
    if not _strong(dated) and WEAK not in mk.qualifiers:
        return [problem("judgement_weak", f"an A source, or two independent dated B/C sources one of them C, "
                                          f"or «{WEAK}»")]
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

Esperado: `146 passed` (la tarea añade 10 funciones de prueba) y `ruff` sin salida.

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

[[mutation]]
task = "p4-4"
file = "src/valor/judgements.py"
old = '    dated = [(t, h) for t, h, stale in cited if t != "D" and stale is not None]'
new = '    dated = [(t, h) for t, h, stale in cited if t != "D"]'
tests = ["tests/test_judgements.py"]
note = "an undated web source backs a judgement"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-4
```

Esperado: 8 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 8, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/judgements.py src/valor/notecheck.py tests/test_judgements.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(check-note): rule 7, the judgements of a note and the tiers of their sources" -m "$TRAILERS"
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
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(sources): excluded sources refused, and the table of the sources a note may cite" -m "$TRAILERS"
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
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(report): what the engine does not know, the first part of «Lo que no sé» (unknowns)" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 7: El registro del interrogatorio (I): forma, topes, anclas y preguntas obligatorias

La spec describe el interrogatorio entero y lo que se guarda («saved as `<note>.interrogation.json`»), pero no la forma del registro; sin forma no hay regla que el motor pueda comprobar. Esta tarea la define (`valor-interrogation/1`) y comprueba todo lo que no depende de las respuestas: tres auditores en tres modelos con su tesis contraria en dos o tres frases, cada pregunta con su tipo, sus autores y un ancla que está en la nota interrogada, los topes de la spec por auditor (diez preguntas, dos *dato*), una pregunta obligatoria por cada juicio de la corrida hecha por el auditor al que le toca, y ninguna cifra en un texto libre. La Task 8 comprueba las respuestas; la 9 escribe la sección 11.

Decisiones fuera de la spec:

1. **Los textos libres del registro no llevan cifras** (`digits_in_text`, también un `²` que el PDF imprimiría como 2). La sección 11 será una tabla del motor, y `check-note` da por buenas, byte a byte, las cifras de una tabla del motor: una cifra tecleada en una respuesta o una tesis entraría en el PDF sin que nadie la comprobara. La cifra va en la prueba (`{"kind": "valor", …}`).
2. **La nota que leyeron los auditores se guarda aparte** (`<nota>.audited.md`) y el registro lleva su hash; cada ancla tiene que estar en ella (sin contar espacios ni mayúsculas). Así una pregunta sobre una frase que la respuesta corrigió sigue anclada a lo que se preguntó.
3. **Una pregunta fusionada cuenta para cada uno de sus autores**: fusionar no sirve para saltarse el tope.
4. **El turno de una obligatoria lo fija su id, no su posición** (`turn_of(kind, id) = (id − 1 + desplazamiento de su clase) mod 3`: el override 1 le toca al primer auditor, el 2 al segundo; la lectura 1, al segundo). Retirar un override y rehacer la corrida, que es lo que manda un *no lo sé*, no mueve el turno de los demás, y el registro que era correcto lo sigue siendo. La pregunta obligatoria la hace ese auditor solo y no cuenta en su tope.
5. **La tesis tiene dos o tres frases**, contadas por su puntuación final; es lo que la spec pide y lo que cabe en una línea del resumen.
6. **Lo que el registro tiene que decir para que la regla tenga sentido:** el modelo del juez (`judge.model`, `judge_model`: la spec lo quiere Sonnet y el registro lo deja escrito); un ancla de doce caracteres como mínimo (`anchor_too_short`: «a» está en cualquier nota); y las fuentes que guardó el auditor, si las hay, como una lista de ids (`question_sources`). La regla de las cifras alcanza a los nombres con dígitos («ASC 606», «10-K»): en el texto libre se escriben en palabras («la norma de ingresos», «el informe anual»), y la guía del interrogatorio lo dice con ejemplos.

**Files:**
- Create: `src/valor/interrogation.py`, `tests/interrogation_support.py`, `tests/test_interrogation_record.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: `runfile.judgements_of` (Task 1); el mundo `aapl_world`.
- Produces: `valor.interrogation`: `FORMAT`, `AUDITORS = 3`, `MAX_QUESTIONS = 10`, `MAX_DATO = 2`, `MAX_ROUNDS = 2`, `THESIS_SENTENCES`, `TYPES`, `OUTCOMES`, `VERDICTS`, `MANDATORY_KINDS`, `READ_ONLY`, `Problem(code, where, message)`, `RecordError(code)`, `record_path(note)`, `audited_path(note)`, `load_record(path)`, `has_figures(text)`, `mandatory_items(run)`, `check_structure(record, run, audited) -> list[Problem]`, `MIN_ANCHOR_CHARS = 12`, `TURN_OFFSET`, `turn_of(kind, id)`. En las pruebas, `interrogation_support`: `AUDITED`, `THESES`, `sha`, `question`, `backed`, `record`, `run_with`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/interrogation_support.py`:

````python
"""A record of the interrogation that keeps every rule, to be broken one rule at a time by the tests."""

from __future__ import annotations

import copy
import hashlib

AUDITED = """# Apple (AAPL)

## Resumen

Las ventas de 2023 fueron <!--valor:line.revenue@2023-->383.285,0 M USD ✓<!--/valor-->.

## 6. Fosos (Dorsey)

Apple tiene un foso amplio por su marca.

## 10. Lo que no sé

La cuota de mercado en servicios no la sé.
"""
THESES = {
    "A": "El foso es estrecho, no amplio. La marca no impide que los clientes cambien.",
    "B": "Las ventas están en su pico del ciclo. La caída de un año lo anuncia.",
    "C": "El balance esconde obligaciones. Las compras de acciones se financian con deuda.",
}


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def question(qid: str, askers: list[str], *, qtype: str = "juicio",
             anchor: str = "un foso amplio por su marca", mandatory: dict | None = None,
             rounds: list[dict] | None = None, withdrawn: str | None = None) -> dict:
    return {"id": qid, "askers": askers, "type": qtype, "anchor": anchor,
            "text": "¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría?", "mandatory": mandatory,
            "withdrawn": withdrawn,
            "rounds": rounds if rounds is not None else [backed()]}


def backed(outcome: str = "sostenida", verdict: str | None = "respaldada", **extra) -> dict:
    return {"outcome": outcome, "answer": "La cifra de ventas del motor lo muestra.",
            "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}], "change": None,
            "positions": None, "verdict": verdict, "reason": None, **extra}


def record(audited: str = AUDITED, questions: list[dict] | None = None) -> dict:
    return {"format": "valor-interrogation/1", "audited_note_sha256": sha(audited),
            "judge": {"model": "sonnet"},
            "auditors": [{"id": a, "model": m, "thesis": THESES[a]}
                         for a, m in (("A", "sonnet"), ("B", "opus"), ("C", "fable"))],
            "questions": questions if questions is not None else [question("q1", ["A"])]}


def run_with(world_run: dict, overrides=(), readings=()) -> dict:
    """The run of the world with judgements of its own (the frozen Apple has none)."""
    run = copy.deepcopy(world_run)
    run["judgements"] = {"overrides": [{"id": i, "effect": "applied"} for i in overrides],
                         "restatements": [], "basis_readings": [{"id": i} for i in readings]}
    return run
````

Fichero `tests/test_interrogation_record.py`:

````python
"""The record of the interrogation keeps the rules of the spec, or says which one it breaks (Task 7)."""

import pytest
from interrogation_support import AUDITED, question, record, run_with

from valor.interrogation import (
    MAX_DATO,
    MAX_QUESTIONS,
    audited_path,
    check_structure,
    mandatory_items,
    record_path,
    turn_of,
)


def codes(rec, run, audited=AUDITED):
    return [p.code for p in check_structure(rec, run, audited)]


def test_a_record_that_keeps_the_rules_has_no_problem(aapl_world):
    assert codes(record(), aapl_world.run) == []


def test_the_record_and_the_audited_copy_sit_beside_the_note(tmp_path):
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    assert record_path(note).name == "Apple (AAPL) 2026-10-22.interrogation.json"
    assert audited_path(note).name == "Apple (AAPL) 2026-10-22.audited.md"
    assert record_path(tmp_path / "Apple Inc. 2026").name == "Apple Inc. 2026.interrogation.json"


@pytest.mark.parametrize("change, code", [
    (lambda r: r["auditors"].pop(), "auditors_count"),
    (lambda r: r["auditors"][2].update(model="opus"), "auditor_models"),
    (lambda r: r["auditors"][1].update(id="A"), "auditor_id"),
    (lambda r: r["auditors"][0].update(thesis="Una sola frase."), "thesis_length"),
    (lambda r: r["auditors"][0].update(thesis="Una. Dos. Tres. Cuatro."), "thesis_length"),
    (lambda r: r.update(audited_note_sha256="0" * 64), "audited_note_changed"),
    (lambda r: r["questions"][0].update(type="opinion"), "question_type"),
    (lambda r: r["questions"][0].update(askers=["Z"]), "question_askers"),
    (lambda r: r["questions"][0].update(askers=[]), "question_askers"),
    (lambda r: r["questions"][0].update(text=" "), "question_text"),
    (lambda r: r["questions"][0].update(anchor="un foso estrecho"), "anchor_not_in_note"),
    (lambda r: r["questions"][0].update(rounds=[]), "rounds_missing"),
    (lambda r: r["questions"].append(dict(r["questions"][0])), "question_id"),
    (lambda r: r["questions"][0].update(mandatory={"kind": "concept", "id": 1}), "mandatory_unknown"),
    (lambda r: r.pop("judge"), "judge_model"),
    (lambda r: r["judge"].update(model=""), "judge_model"),
    (lambda r: r["questions"][0].update(anchor="foso"), "anchor_too_short"),
    (lambda r: r["questions"][0].update(sources="web-000000000001"), "question_sources"),
])
def test_a_record_that_breaks_a_rule_says_which(aapl_world, change, code):
    rec = record()
    change(rec)
    assert code in codes(rec, aapl_world.run)


def test_the_anchor_is_found_whatever_its_line_breaks_and_case():
    rec = record(questions=[question("q1", ["A"], anchor="Apple  tiene un\nFOSO amplio")])
    assert codes(rec, {"judgements": {}}) == []


def test_without_the_audited_copy_nothing_can_be_anchored(aapl_world):
    assert "audited_note_missing" in codes(record(), aapl_world.run, audited=None)


def test_each_auditor_asks_at_most_ten_questions_and_two_of_type_dato(aapl_world):
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]
    assert codes(record(questions=ten), aapl_world.run) == []
    assert codes(record(questions=[*ten, question("qx", ["A"])]), aapl_world.run) == ["too_many_questions"]
    datos = [question(f"d{i}", ["B"], qtype="dato") for i in range(MAX_DATO + 1)]
    assert codes(record(questions=datos), aapl_world.run) == ["too_many_dato"]
    # a question merged from two auditors counts for both of them
    merged = [question(f"m{i}", ["A", "B"]) for i in range(MAX_QUESTIONS)] + [question("b", ["B"])]
    assert codes(record(questions=merged), aapl_world.run) == ["too_many_questions"]


def test_every_override_and_reading_has_its_mandatory_question_from_the_rotating_auditor(aapl_world):
    run = run_with(aapl_world.run, overrides=(4, 2), readings=(1,))
    assert mandatory_items(run) == [("override", 2), ("override", 4), ("basis_reading", 1)]
    ten = [question(f"q{i}", ["A"]) for i in range(MAX_QUESTIONS)]  # the cap is full: they are outside it
    # the turn is fixed by the id: override 2 is B's, override 4 is A's, reading 1 is B's
    asked = [question("o2", ["B"], mandatory={"kind": "override", "id": 2}),
             question("o4", ["A"], mandatory={"kind": "override", "id": 4}),
             question("r1", ["B"], mandatory={"kind": "basis_reading", "id": 1})]
    assert codes(record(questions=[*ten, *asked]), run) == []
    assert codes(record(questions=[*ten, *asked[:2]]), run) == ["mandatory_missing"]
    wrong = [asked[0], {**asked[1], "askers": ["C"]}, asked[2]]
    assert codes(record(questions=wrong), run) == ["mandatory_asker"]
    assert codes(record(questions=[*asked, {**asked[0], "id": "o2bis"}]), run) == ["mandatory_duplicate"]


def test_free_text_carries_no_figures(aapl_world):
    for change in (lambda q: q.update(text="¿Por qué crecen un 8 %?"),
                   lambda q: q["rounds"][0].update(answer="Subieron a 383.285"),
                   lambda q: q.update(withdrawn="La cuota de ½ del mercado"),  # NFKC: 1⁄2
                   lambda q: q["rounds"][0].update(positions={"nota": "a", "contraria": "b en 2023"})):
        rec = record()
        change(rec["questions"][0])
        assert codes(rec, aapl_world.run) == ["digits_in_text"]
    rec = record()
    rec["auditors"][1]["thesis"] = "El pico fue en 2022. Lo anuncia la caída."
    assert codes(rec, aapl_world.run) == ["digits_in_text"]


def test_removing_one_override_does_not_move_the_turn_of_the_others(aapl_world):
    """The interrogation may remove override 1; the record asked about 2 and 3 stays valid once it is gone."""
    asked = [question(f"o{i}", [("A", "B", "C")[turn_of("override", i)]],
                      mandatory={"kind": "override", "id": i}) for i in (1, 2, 3)]
    assert [q["askers"] for q in asked] == [["A"], ["B"], ["C"]]
    assert codes(record(questions=asked), run_with(aapl_world.run, overrides=(1, 2, 3))) == []
    assert codes(record(questions=asked), run_with(aapl_world.run, overrides=(2, 3))) == []


def test_a_name_with_digits_is_a_figure_too():
    rec = record()
    rec["questions"][0]["text"] = "¿Dónde dice el informe que adoptó ASC 606?"
    assert codes(rec, {"judgements": {}}) == ["digits_in_text"]
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_record.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.interrogation'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/interrogation.py`:

````python
"""The record of the interrogation (``<note>.interrogation.json``) and its rules (spec, "Interrogation").

Three auditors on three models ask; the analyst answers each question with one of four outcomes; a
neutral judge rules on each answer; a ruling of «no respaldada» gets one more round, and a second one
makes the claim «no lo sé». Every mapping override and every reading of a basis change in the run is a
mandatory question, outside the cap, asked by the auditor whose turn it is. The engine does not ask,
answer or judge: it checks that the record keeps the rules, verifies the evidence each answer names
against the run (a figure of the run, a quotation in the cited place, the saved output of a read-only
command) and computes the outcome of each question from its rounds, so nobody types it. The section
11 of the note is then a table of the engine (``interrogation_tables``), which ``check-note`` compares
byte for byte; that is why the free text of the record carries no figures.

The record::

    {"format": "valor-interrogation/1", "audited_note_sha256": "<hash of <note>.audited.md>",
     "judge": {"model": "sonnet"},
     "auditors": [{"id": "A", "model": "sonnet", "thesis": "Two or three sentences."}, ...],
     "questions": [{"id": "q1", "askers": ["A"], "type": "juicio", "anchor": "<text of the note>",
                    "text": "...", "mandatory": null | {"kind": "override", "id": 1},
                    "sources": ["<ids the auditor stored in its own copy>"],
                    "withdrawn": null | "<what goes to section 10>",
                    "rounds": [{"outcome": "sostenida", "answer": "...",
                                "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"},
                                             {"kind": "cita", "quote": "...", "source": "<id>",
                                              "locator": "Item 7"},
                                             {"kind": "command", "argv": ["valor", "gaps", "AAPL"],
                                              "output": "evidence/q1.json", "sha256": "<hash>"}],
                                "change": null, "positions": null | {"nota": "...", "contraria": "..."},
                                "verdict": "respaldada", "reason": null}]}]}
"""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from valor.runfile import judgements_of

FORMAT = "valor-interrogation/1"
AUDITORS = 3
MAX_QUESTIONS = 10  # spec: «at most 10 questions»
MAX_DATO = 2  # spec: «at most 2 of them dato»
MAX_ROUNDS = 2  # spec: «No third round»
THESIS_SENTENCES = (2, 3)  # spec: «in two or three sentences»
MIN_ANCHOR_CHARS = 12  # an anchor shorter than this is found in any note
MIN_WITHDRAWN_WORDS = 4  # and a withdrawal of a word or two in any section 10
TYPES = ("dato", "cita", "juicio", "omision")
OUTCOMES = ("sostenida", "corregida", "disputada", "no_lo_se")
VERDICTS = ("respaldada", "no_respaldada", "disputada")
MANDATORY_KINDS = {"override": "overrides", "basis_reading": "basis_readings"}
# The turn of a mandatory question is fixed by the judgement itself, never by its place in a list: removing
# one override (as the interrogation may ask) must not move the turn of the others.
TURN_OFFSET = {"override": 0, "basis_reading": 1}
# The commands whose saved output may back an answer: they only read the store.
READ_ONLY = ("find", "accounts", "gaps", "metrics", "graham", "latest", "compare", "report-tables", "status")
SENTENCE = re.compile(r"[^.!?]*[^.!?\s][^.!?]*[.!?]+")


@dataclass(frozen=True)
class Problem:
    code: str
    where: str  # the place in the record: ``questions[q3].rounds[1]``
    message: str

    def as_dict(self) -> dict[str, str]:
        return {"code": self.code, "where": self.where, "message": self.message}


class RecordError(Exception):
    """The record cannot be read at all; ``code`` is the vocabulary of the JSON error."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _beside(note: Path, suffix: str) -> Path:
    stem = note.stem if note.suffix.lower() == ".md" else note.name
    return note.with_name(stem + suffix)


def record_path(note: Path) -> Path:
    """``Name.md`` -> ``Name.interrogation.json`` (spec: ``<note>.interrogation.json``)."""
    return _beside(note, ".interrogation.json")


def audited_path(note: Path) -> Path:
    """The note as the auditors read it, kept beside it: ``Name.audited.md``."""
    return _beside(note, ".audited.md")


def load_record(path: Path) -> dict[str, Any]:
    try:
        record = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise RecordError("interrogation_missing", f"{path} does not exist: write the record of the "
                                                   "interrogation there") from None
    except (OSError, ValueError, RecursionError) as exc:
        raise RecordError("interrogation_record", f"{path} is not readable JSON ({exc})") from None
    if not isinstance(record, dict) or record.get("format") != FORMAT:
        raise RecordError("interrogation_record", f"{path} is not a record of format {FORMAT!r}")
    return record


def has_figures(text: str) -> bool:
    """Whether a text holds a digit, as the PDF would print it (``²`` and ``①`` are digits too)."""
    return any(c.isdigit() for c in unicodedata.normalize("NFKC", text))


def _squash(text: str) -> str:
    return " ".join(text.split()).casefold()


def mandatory_items(run: dict[str, Any]) -> list[tuple[str, int]]:
    """The judgements of the run that each need their question, in the order they are dealt to the
    auditors: the overrides, then the readings, each by id."""
    found = judgements_of(run)
    return [(kind, item["id"]) for kind, key in MANDATORY_KINDS.items()
            for item in sorted(found[key], key=lambda i: i["id"])]


def turn_of(kind: str, ident: Any) -> int:
    """The auditor (0, 1, 2) whose turn a judgement of the run is: its id, offset by its kind."""
    return (int(ident) - 1 + TURN_OFFSET[kind]) % AUDITORS


def _texts(record: dict[str, Any]):
    """Every free text of the record, with where it is."""
    for a in record.get("auditors", []):
        yield f"auditors[{a.get('id')}].thesis", a.get("thesis")
    for q in record.get("questions", []):
        where = f"questions[{q.get('id')}]"
        yield f"{where}.text", q.get("text")
        yield f"{where}.withdrawn", q.get("withdrawn")
        for n, r in enumerate(q.get("rounds", []), start=1):
            for key in ("answer", "change", "reason"):
                yield f"{where}.rounds[{n}].{key}", r.get(key)
            for key, value in (r.get("positions") or {}).items():
                yield f"{where}.rounds[{n}].positions.{key}", value


def check_structure(record: dict[str, Any], run: dict[str, Any], audited: str | None) -> list[Problem]:
    """The shape of the record: three auditors on three models with their thesis; questions with an id,
    a type, their askers and an anchor in the note the auditors read; the caps of each auditor; one
    mandatory question for each judgement of the run, asked by the auditor whose turn it is; no figure
    in a free text."""
    out: list[Problem] = []
    auditors = record.get("auditors")
    if not isinstance(auditors, list) or len(auditors) != AUDITORS:
        return [Problem("auditors_count", "auditors",
                        f"the record has {AUDITORS} auditors, each on its model")]
    ids = [a.get("id") for a in auditors]
    if len(set(ids)) != AUDITORS or not all(isinstance(i, str) and i for i in ids):
        out.append(Problem("auditor_id", "auditors", "each auditor has an id of its own"))
    models = [a.get("model") for a in auditors]
    if len(set(models)) != AUDITORS or not all(isinstance(m, str) and m for m in models):
        out.append(Problem("auditor_models", "auditors", "the three auditors run on three different models"))
    judge = record.get("judge")
    if not isinstance(judge, dict) or not isinstance(judge.get("model"), str) or not judge["model"]:
        out.append(Problem("judge_model", "judge", "the record names the model of the judge: "
                                                   "{\"judge\": {\"model\": \"sonnet\"}}"))
    for a in auditors:
        thesis = a.get("thesis") or ""
        low, high = THESIS_SENTENCES
        if not low <= len(SENTENCE.findall(thesis)) <= high:
            out.append(Problem("thesis_length", f"auditors[{a.get('id')}].thesis",
                               f"the contrary thesis is {low} or {high} sentences"))
    if audited is None:
        out.append(Problem("audited_note_missing", "audited_note_sha256",
                           "the note the auditors read is not kept beside the note"))
    elif record.get("audited_note_sha256") != hashlib.sha256(audited.encode("utf-8")).hexdigest():
        out.append(Problem("audited_note_changed", "audited_note_sha256",
                           "the kept copy is not the note the auditors read (its hash differs)"))
    questions = record.get("questions")
    if not isinstance(questions, list):
        return [*out, Problem("questions", "questions", "the record has a list of questions")]
    seen: set[str] = set()
    asked: Counter[tuple[str, str]] = Counter()
    mandatory: dict[tuple[str, int], list[dict[str, Any]]] = {}
    squashed = _squash(audited) if audited is not None else None
    for q in questions:
        where = f"questions[{q.get('id')}]"
        if not isinstance(q.get("id"), str) or not q["id"] or q["id"] in seen:
            out.append(Problem("question_id", where, "each question has an id of its own"))
        seen.add(str(q.get("id")))
        if q.get("type") not in TYPES:
            out.append(Problem("question_type", where, f"the type is one of {', '.join(TYPES)}"))
        askers = q.get("askers")
        if not isinstance(askers, list) or not askers or not set(askers) <= set(ids):
            out.append(Problem("question_askers", where, "a question names the auditors who asked it"))
            askers = []
        if not (q.get("text") or "").strip():
            out.append(Problem("question_text", where, "a question has its text"))
        anchor = q.get("anchor") or ""
        if not isinstance(anchor, str) or len(_squash(anchor)) < MIN_ANCHOR_CHARS:
            out.append(Problem("anchor_too_short", where,
                               f"an anchor has {MIN_ANCHOR_CHARS} characters at least: a sentence, a figure "
                               "with its unit or a cell"))
        elif squashed is not None and _squash(anchor) not in squashed:
            out.append(Problem("anchor_not_in_note", where, "the anchor is a sentence, figure or cell "
                                                            "of the note the auditors read, as it is there"))
        found_sources = q.get("sources", [])
        if not isinstance(found_sources, list) or not all(isinstance(x, str) for x in found_sources):
            out.append(Problem("question_sources", where, "the sources of a question are a list of the ids "
                                                          "the auditor stored in its copy"))
        if not isinstance(q.get("rounds"), list) or not q["rounds"]:
            out.append(Problem("rounds_missing", where, "a question has the analyst's answer"))
        elif len(q["rounds"]) > MAX_ROUNDS:
            out.append(Problem("too_many_rounds", where, f"there are {MAX_ROUNDS} rounds at most"))
        item = q.get("mandatory")
        if item is None:
            for a in askers:
                asked[(a, "all")] += 1
                asked[(a, q.get("type"))] += 1
        elif not isinstance(item, dict) or item.get("kind") not in MANDATORY_KINDS:
            out.append(Problem("mandatory_unknown", where, "a mandatory question is about an override or a "
                                                           "basis reading: {\"kind\": ..., \"id\": ...}"))
        else:
            mandatory.setdefault((item["kind"], item.get("id")), []).append(q)
    for a in ids:
        if asked[(a, "all")] > MAX_QUESTIONS:
            out.append(Problem("too_many_questions", f"auditors[{a}]",
                               f"{asked[(a, 'all')]} questions besides the mandatory ones; at most "
                               f"{MAX_QUESTIONS}"))
        if asked[(a, "dato")] > MAX_DATO:
            out.append(Problem("too_many_dato", f"auditors[{a}]",
                               f"{asked[(a, 'dato')]} questions of type dato; at most {MAX_DATO}"))
    for item in mandatory_items(run):
        turn = turn_of(*item)
        found = mandatory.get(item, [])
        where = f"mandatory[{item[0]} {item[1]}]"
        if not found:
            out.append(Problem("mandatory_missing", where,
                               f"the {item[0]} {item[1]} of the run has no question"))
        elif len(found) > 1:
            out.append(Problem("mandatory_duplicate", where,
                               f"the {item[0]} {item[1]} has more than one question"))
        elif found[0].get("askers") != [ids[turn]]:
            out.append(Problem("mandatory_asker", where, f"it is the turn of auditor {ids[turn]} (the "
                                                         "turn of a judgement is fixed by its id)"))
    for where, text in _texts(record):
        if isinstance(text, str) and has_figures(text):
            out.append(Problem("digits_in_text", where, "a free text of the record carries no figures: "
                                                        "the figure goes in the evidence (kind valor)"))
    return out
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_record.py
.venv/bin/ruff check -q .
```

Esperado: `27 passed` (la tarea añade 10 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        if asked[(a, "all")] > MAX_QUESTIONS:'
new = '        if asked[(a, "all")] > MAX_QUESTIONS + 1:'
tests = ["tests/test_interrogation_record.py"]
note = "an auditor asks eleven questions"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        if asked[(a, "dato")] > MAX_DATO:'
new = '        if asked[(a, "dato")] > MAX_DATO + 1:'
tests = ["tests/test_interrogation_record.py"]
note = "an auditor asks three dato questions"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '''            for a in askers:
                asked[(a, "all")] += 1'''
new = '''            for a in askers[:1]:
                asked[(a, "all")] += 1'''
tests = ["tests/test_interrogation_record.py"]
note = "a merged question counts only for its first asker"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        elif found[0].get("askers") != [ids[turn]]:'
new = '        elif False:'
tests = ["tests/test_interrogation_record.py"]
note = "any auditor may ask a mandatory question"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        elif squashed is not None and _squash(anchor) not in squashed:'
new = '        elif False:'
tests = ["tests/test_interrogation_record.py"]
note = "a question anchored to text the note does not have passes"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '    return any(c.isdigit() for c in unicodedata.normalize("NFKC", text))'
new = '    return any(c.isdigit() for c in text)'
tests = ["tests/test_interrogation_record.py"]
note = "a fraction ½ passes as no figure"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '    if len(set(models)) != AUDITORS or'
new = '    if len(models) != AUDITORS or'
tests = ["tests/test_interrogation_record.py"]
note = "two auditors on the same model"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        if not low <= len(SENTENCE.findall(thesis)) <= high:'
new = '        if not low <= len(SENTENCE.findall(thesis)):'
tests = ["tests/test_interrogation_record.py"]
note = "a thesis of four sentences"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = 'TURN_OFFSET = {"override": 0, "basis_reading": 1}'
new = 'TURN_OFFSET = {"override": 0, "basis_reading": 0}'
tests = ["tests/test_interrogation_record.py"]
note = "the first reading and the first override fall to one auditor"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '    if not isinstance(judge, dict) or not isinstance(judge.get("model"), str) or not judge["model"]:'
new = '    if False:'
tests = ["tests/test_interrogation_record.py"]
note = "a record without the model of its judge"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        if not isinstance(anchor, str) or len(_squash(anchor)) < MIN_ANCHOR_CHARS:'
new = '        if not isinstance(anchor, str):'
tests = ["tests/test_interrogation_record.py"]
note = "an anchor of a letter matches any note"

[[mutation]]
task = "p4-7"
file = "src/valor/interrogation.py"
old = '        if not isinstance(found_sources, list) or not all(isinstance(x, str) for x in found_sources):'
new = '        if False:'
tests = ["tests/test_interrogation_record.py"]
note = "the sources of a question of any shape"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-7
```

Esperado: 12 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 12, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/interrogation.py tests/interrogation_support.py tests/test_interrogation_record.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(interrogation): the record, its shape, the caps and the mandatory questions" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 8: El registro del interrogatorio (II): pruebas, rondas y el resultado de cada pregunta

Las respuestas: el analista responde cada pregunta con uno de cuatro resultados, «never with prose alone»; un juez neutral dictamina sobre cada respuesta; una *no respaldada* tiene una ronda más y, si sigue, la afirmación pasa a *no lo sé*; «No third round»; «The judge may not change *disputada* into *no lo sé*». Esta tarea comprueba cada ronda contra esas reglas, comprueba cada prueba contra la corrida y **calcula** el resultado final de cada pregunta: nadie lo escribe.

Decisiones fuera de la spec:

1. **Tres clases de prueba, las tres de la spec y las tres comprobables:** una cifra de la corrida (`{"kind": "valor", "ref", "year"}`, resuelta como `render-note` resuelve una referencia), una cita (`{"kind": "cita", "quote", "source", "locator"}`, verificada como la regla 3) y la salida guardada de una orden de solo lectura (`{"kind": "command", "argv", "output", "sha256"}`: `valor` y una de `find`, `accounts`, `gaps`, `metrics`, `graham`, `latest`, `compare`, `report-tables` sin `--run`, `status`; el fichero dentro de la carpeta del registro, JSON y con ese hash). Que la salida la diera de verdad esa orden no se puede probar (como un `check.json` falsificado, decisión 0007): es el límite del modelo de amenazas.
2. **Qué pide cada resultado:** *sostenida*, una prueba al menos; *corregida*, el cambio hecho a la nota; *disputada*, una prueba y las dos posturas (`positions.nota`, `positions.contraria`); *no lo sé*, nada que juzgar (no va al juez) y el texto que pasa a la sección 10 (`withdrawn`, en la pregunta, de cuatro palabras como mínimo: una letra estaría en cualquier sección 10).
3. **El resultado final (`final_outcome`)**: retirada → *no lo sé*; *no respaldada* en la última ronda → *no lo sé*; *disputada* → *disputada*, conteste lo que conteste el analista (el juez no puede convertirla en *no lo sé*, ni una *sostenida* queda en pie frente a un dictamen de disputa); *respaldada* → lo que respondió el analista.
4. **Una pregunta obligatoria sobre un juicio que ya no está en la corrida** solo vale si acabó en *no lo sé*: es la que llevó a retirarlo (`mandatory_question_stale`).

**Files:**
- Modify: `src/valor/interrogation.py`, `tools/mutations.toml`
- Create: `tests/test_interrogation_answers.py`

**Interfaces:**
- Consumes: Task 7; `citations.sources_of`, `verify`; `references.resolve`, `RefError`.
- Produces: `interrogation.check_answers(record, run, folder) -> list[Problem]`, `final_outcome(question) -> (outcome, verdict)`, `check_finals(record, run) -> (finals, problems)`, `MIN_WITHDRAWN_WORDS = 4`. Códigos: `outcome_unknown`, `evidence_missing`, `evidence_not_backed`, `change_missing`, `positions_missing`, `verdict_missing`, `verdict_not_allowed`, `reason_missing`, `second_round_missing`, `second_round_not_allowed`, `withdrawn_missing`, `mandatory_question_stale`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_interrogation_answers.py`:

````python
"""Each answer of the interrogation is backed by the run, each ruling follows the rounds of the spec, and
the outcome of every question is computed, never typed (Task 8)."""

import hashlib
import json

import pytest
from interrogation_support import backed, question, record, run_with

from valor.interrogation import check_answers, check_finals, final_outcome


def codes(rec, run, folder):
    return [p.code for p in check_answers(rec, run, folder)]


def one(*rounds, **kw):
    return record(questions=[question("q1", ["A"], rounds=list(rounds), **kw)])


def test_an_answer_backed_by_a_figure_of_the_run_passes(aapl_world, tmp_path):
    assert codes(one(backed()), aapl_world.run, tmp_path) == []


@pytest.mark.parametrize("evidence, why", [
    ({"kind": "valor", "ref": "line.revenue", "year": "1999"}, "has no column for 1999"),
    ({"kind": "valor", "ref": "line.no_such_line", "year": "2023"}, "is not a figure of this run"),
    ({"kind": "cita", "quote": "a quotation of five words or more", "source": "web-000000000000",
      "locator": ""}, "neither a document nor a snapshot"),
    ({"kind": "command", "argv": ["valor", "fetch", "AAPL"], "output": "x.json", "sha256": ""}, "read-only"),
    ({"kind": "command", "argv": ["valor", "report-tables", "AAPL", "--run", "r.json"], "output": "x.json",
      "sha256": ""}, "without --run"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "../x.json", "sha256": ""}, "beside"),
    ({"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "missing.json", "sha256": ""},
     "not a saved"),
    ({"kind": "opinion"}, "not a kind of evidence"),
])
def test_evidence_the_run_does_not_back_is_refused(aapl_world, tmp_path, evidence, why):
    (problem,) = check_answers(one(backed(evidence=[evidence])), aapl_world.run, tmp_path)
    assert problem.code == "evidence_not_backed" and why in problem.message


def test_a_saved_command_output_backs_an_answer_while_it_is_the_one_saved(aapl_world, tmp_path):
    saved = tmp_path / "evidence" / "q1-gaps.json"
    saved.parent.mkdir()
    saved.write_text(json.dumps({"company": "Apple Inc."}), encoding="utf-8")
    item = {"kind": "command", "argv": ["valor", "gaps", "AAPL"], "output": "evidence/q1-gaps.json",
            "sha256": hashlib.sha256(saved.read_bytes()).hexdigest()}
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == []
    saved.write_text(json.dumps({"company": "Other"}), encoding="utf-8")
    assert codes(one(backed(evidence=[item])), aapl_world.run, tmp_path) == ["evidence_not_backed"]


@pytest.mark.parametrize("rnd, code", [
    (backed(evidence=[]), "evidence_missing"),  # «sostenida» is never prose alone
    (backed("disputada", "disputada", positions={"nota": "amplio", "contraria": "estrecho"}, evidence=[]),
     "evidence_missing"),
    (backed("corregida", "respaldada"), "change_missing"),
    (backed("disputada", "disputada"), "positions_missing"),
    (backed("sostenida", "disputada"), "positions_missing"),  # a disputed ruling keeps both positions
    (backed("sostenida", None), "verdict_missing"),
    (backed("no_lo_se", "respaldada"), "verdict_not_allowed"),
    (backed("ganada", "respaldada"), "outcome_unknown"),
    (backed("sostenida", "aprobada"), "verdict_missing"),
])
def test_a_round_that_breaks_a_rule_says_which(aapl_world, tmp_path, rnd, code):
    assert codes(one(rnd), aapl_world.run, tmp_path) == [code]


def test_an_unsupported_answer_needs_its_second_round_and_there_is_no_third(aapl_world, tmp_path):
    first = backed("sostenida", "no_respaldada", reason="La cita no dice lo que la nota afirma.")
    assert codes(one(first), aapl_world.run, tmp_path) == ["second_round_missing"]
    assert codes(one(first, backed()), aapl_world.run, tmp_path) == []
    assert codes(one(backed(), backed()), aapl_world.run, tmp_path) == ["second_round_not_allowed"]
    assert codes(one(backed("sostenida", "no_respaldada")), aapl_world.run, tmp_path) == [
        "reason_missing", "second_round_missing"]


def test_the_final_outcome_is_computed_from_the_rounds_never_typed():
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    assert final_outcome(question("q", ["A"], rounds=[backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("corregida", "respaldada", change="x")])) == (
        "corregida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, backed()])) == ("sostenida", "respaldada")
    assert final_outcome(question("q", ["A"], rounds=[no, no])) == ("no_lo_se", "no_respaldada")
    assert final_outcome(question("q", ["A"], rounds=[backed("no_lo_se", None)])) == ("no_lo_se", None)
    assert final_outcome(question("q", ["A"], rounds=[no, backed("no_lo_se", None)])) == ("no_lo_se", None)


def test_a_disputed_verdict_keeps_the_claim_disputed():
    # the judge cannot make a disputed claim «no lo sé», nor a «sostenida» stand against its ruling
    both = {"nota": "amplio", "contraria": "estrecho"}
    assert final_outcome(question("q", ["A"], rounds=[backed("disputada", "disputada", positions=both)])) == (
        "disputada", "disputada")
    assert final_outcome(question("q", ["A"], rounds=[backed("sostenida", "disputada", positions=both)])) == (
        "disputada", "disputada")


def test_a_claim_that_ends_no_lo_se_says_what_moves_to_section_ten(aapl_world):
    no = backed("sostenida", "no_respaldada", reason="No basta.")
    _, problems = check_finals(one(no, no), aapl_world.run)
    assert [p.code for p in problems] == ["withdrawn_missing"]
    _, problems = check_finals(one(no, no, withdrawn="El foso."), aapl_world.run)  # found in any section 10
    assert [p.code for p in problems] == ["withdrawn_missing"]
    finals, problems = check_finals(one(no, no, withdrawn="Si el foso es amplio."), aapl_world.run)
    assert problems == [] and finals == {"q1": ("no_lo_se", "no_respaldada")}


def test_a_question_about_a_judgement_gone_from_the_run_stands_only_if_it_ended_no_lo_se(aapl_world):
    about = {"kind": "override", "id": 7}
    rec = record(questions=[question("o7", ["A"], mandatory=about)])
    _, problems = check_finals(rec, run_with(aapl_world.run))
    assert [p.code for p in problems] == ["mandatory_question_stale"]
    gone = record(questions=[question("o7", ["A"], mandatory=about, rounds=[backed("no_lo_se", None)],
                                      withdrawn="El override no se sostuvo.")])
    assert check_finals(gone, run_with(aapl_world.run))[1] == []
    assert check_finals(rec, run_with(aapl_world.run, overrides=(7,)))[1] == []
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_answers.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'check_answers' from 'valor.interrogation'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

En `src/valor/interrogation.py`, sustituye:

````python
from pathlib import Path
from typing import Any

from valor.runfile import judgements_of

````

por:

````python
from pathlib import Path, PurePosixPath
from typing import Any

from valor.citations import sources_of, verify
from valor.references import RefError, resolve
from valor.runfile import judgements_of

````

En `src/valor/interrogation.py`, añade al final:

````python
# ---- the answers: evidence, rounds and the outcome (Task 8) ------------------------------------------


def _evidence_problem(item: Any, run: dict[str, Any], folder: Path, cache: dict) -> str | None:
    """What is wrong with one piece of evidence, or ``None`` if the run backs it."""
    if not isinstance(item, dict):
        return "a piece of evidence is an object with its kind"
    kind = item.get("kind")
    if kind == "valor":
        try:
            resolve(run["references"], str(item.get("ref")), item.get("year"))
        except RefError as exc:
            return f"the figure {item.get('ref')!r}: {exc}"
        return None
    if kind == "cita":
        source = sources_of(run).get(str(item.get("source")))
        if source is None:
            return f"{item.get('source')!r} is neither a document nor a snapshot of this run"
        problem = verify(str(item.get("quote") or ""), source, str(item.get("locator") or ""), cache)
        return None if problem is None else f"{problem[0]}: {problem[1]}"
    if kind == "command":
        argv = item.get("argv")
        if not (isinstance(argv, list) and len(argv) >= 2 and argv[0] == "valor" and argv[1] in READ_ONLY
                and "--run" not in argv):
            return f"the command is a read-only one of valor ({', '.join(READ_ONLY)}), without --run"
        output = PurePosixPath(str(item.get("output") or ""))
        if output.is_absolute() or ".." in output.parts or not output.parts:
            return "the output is a file beside the record (a relative path inside its folder)"
        path = folder / output
        try:
            data = path.read_bytes()
            json.loads(data)
        except (OSError, ValueError, RecursionError):
            return f"{output} is not a saved JSON output beside the record"
        if hashlib.sha256(data).hexdigest() != item.get("sha256"):
            return f"{output} is not the output the answer saved (its hash differs)"
        return None
    return f"{kind!r} is not a kind of evidence: valor, cita or command"


def check_answers(record: dict[str, Any], run: dict[str, Any], folder: Path) -> list[Problem]:
    """Each round of each question: an outcome, the evidence it needs (backed by the run), the judge's
    ruling where there is one to give, and a second round only after a «no respaldada»."""
    out: list[Problem] = []
    cache: dict = {}
    for q in record.get("questions", []):
        rounds = q.get("rounds") if isinstance(q.get("rounds"), list) else []
        for n, r in enumerate(rounds, start=1):
            where = f"questions[{q.get('id')}].rounds[{n}]"
            if not isinstance(r, dict):
                out.append(Problem("round", where, "a round is an object"))
                continue
            outcome, verdict = r.get("outcome"), r.get("verdict")
            if outcome not in OUTCOMES:
                out.append(Problem("outcome_unknown", where, f"the outcome is one of {', '.join(OUTCOMES)}"))
                continue
            evidence = r.get("evidence") or []
            if outcome in ("sostenida", "disputada") and not evidence:
                out.append(Problem("evidence_missing", where,
                                   f"«{outcome}» is backed by a figure of the run, a checked quotation or "
                                   "a saved command output"))
            for item in evidence:
                if why := _evidence_problem(item, run, folder, cache):
                    out.append(Problem("evidence_not_backed", where, why))
            if outcome == "corregida" and not (r.get("change") or "").strip():
                out.append(Problem("change_missing", where, "a correction names the change made to the note"))
            positions = r.get("positions") or {}
            if (outcome == "disputada" or verdict == "disputada") and not (
                    (positions.get("nota") or "").strip() and (positions.get("contraria") or "").strip()):
                out.append(Problem("positions_missing", where,
                                   "a disputed claim keeps both positions side by side: positions.nota and "
                                   "positions.contraria"))
            if outcome == "no_lo_se":
                if verdict is not None:
                    out.append(Problem("verdict_not_allowed", where, "«no lo sé» withdraws the claim: there "
                                                                     "is nothing for the judge to rule on"))
            elif verdict not in VERDICTS:
                out.append(Problem("verdict_missing", where, f"the judge rules {', '.join(VERDICTS)}"))
            if verdict == "no_respaldada" and not (r.get("reason") or "").strip():
                out.append(Problem("reason_missing", where, "«no respaldada» says why"))
            if n < len(rounds) and verdict != "no_respaldada":
                out.append(Problem("second_round_not_allowed", where,
                                   "a round follows only a «no respaldada»"))
        if rounds and isinstance(rounds[-1], dict) and rounds[-1].get("verdict") == "no_respaldada" \
                and len(rounds) < MAX_ROUNDS:
            out.append(Problem("second_round_missing", f"questions[{q.get('id')}]",
                               "a «no respaldada» answer gets one more round"))
    return out


def final_outcome(question: dict[str, Any]) -> tuple[str, str | None]:
    """``(outcome, verdict)`` of a question whose rounds keep the rules: never typed, always computed.
    A withdrawn claim is «no lo sé» (no ruling); a «no respaldada» on the last round makes it «no lo
    sé»; a «disputada» ruling keeps it disputed, whatever the analyst answered (the judge cannot make
    a disputed claim «no lo sé»); a «respaldada» keeps the analyst's outcome."""
    last = question["rounds"][-1]
    if last["outcome"] == "no_lo_se":
        return "no_lo_se", None
    if last["verdict"] == "no_respaldada":
        return "no_lo_se", "no_respaldada"
    if last["verdict"] == "disputada":
        return "disputada", "disputada"
    return last["outcome"], last["verdict"]


def check_finals(record: dict[str, Any], run: dict[str, Any]) -> tuple[dict[str, tuple[str, str | None]],
                                                                       list[Problem]]:
    """The outcome of every question, and what the outcomes require: a withdrawn claim names what goes
    to section 10; a mandatory question about a judgement that is no longer in the run stands only if
    it ended «no lo sé» (that is why it was removed)."""
    finals = {q["id"]: final_outcome(q) for q in record["questions"]}
    present = set(mandatory_items(run))
    out = []
    for q in record["questions"]:
        where = f"questions[{q['id']}]"
        if finals[q["id"]][0] == "no_lo_se" and len((q.get("withdrawn") or "").split()) < MIN_WITHDRAWN_WORDS:
            out.append(Problem("withdrawn_missing", where, "a claim that ends «no lo sé» says what moves to "
                                                           f"section 10 «Lo que no sé» (withdrawn, "
                                                           f"{MIN_WITHDRAWN_WORDS} words at least)"))
        item = q.get("mandatory")
        if item and (item["kind"], item.get("id")) not in present and finals[q["id"]][0] != "no_lo_se":
            out.append(Problem("mandatory_question_stale", where, f"the {item['kind']} {item.get('id')} is "
                                                                  "not in the run, and the question did not "
                                                                  "end «no lo sé»"))
    return finals, out
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_answers.py tests/test_interrogation_record.py
.venv/bin/ruff check -q .
```

Esperado: `51 passed` (la tarea añade 9 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '            if outcome in ("sostenida", "disputada") and not evidence:'
new = '            if outcome == "disputada" and not evidence:'
tests = ["tests/test_interrogation_answers.py"]
note = "a «sostenida» in prose alone"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '''    if last["verdict"] == "disputada":
        return "disputada", "disputada"'''
new = '''    if last["verdict"] == "disputada":
        return last["outcome"], "disputada"'''
tests = ["tests/test_interrogation_answers.py"]
note = "a disputed ruling leaves the analyst's «sostenida»"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '''    if last["verdict"] == "no_respaldada":
        return "no_lo_se", "no_respaldada"'''
new = '''    if last["verdict"] == "no_respaldada":
        return last["outcome"], "no_respaldada"'''
tests = ["tests/test_interrogation_answers.py"]
note = "two «no respaldada» leave the claim standing"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '                and len(rounds) < MAX_ROUNDS:'
new = '                and len(rounds) < 1:'
tests = ["tests/test_interrogation_answers.py"]
note = "a «no respaldada» needs no second round"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '''and argv[1] in READ_ONLY
'''
new = "\n"
tests = ["tests/test_interrogation_answers.py"]
note = "the output of a command that writes backs an answer"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '        if item and (item["kind"], item.get("id")) not in present and finals[q["id"]][0] != "no_lo_se":'
new = '        if False:'
tests = ["tests/test_interrogation_answers.py"]
note = "a question about a judgement gone from the run stands"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '        if hashlib.sha256(data).hexdigest() != item.get("sha256"):'
new = '        if False:'
tests = ["tests/test_interrogation_answers.py"]
note = "an output changed after the answer still backs it"

[[mutation]]
task = "p4-8"
file = "src/valor/interrogation.py"
old = '        if finals[q["id"]][0] == "no_lo_se" and len((q.get("withdrawn") or "").split()) < MIN_WITHDRAWN_WORDS:'
new = '        if finals[q["id"]][0] == "no_lo_se" and not q.get("withdrawn"):'
tests = ["tests/test_interrogation_answers.py"]
note = "a withdrawal of a word or two"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-8
```

Esperado: 8 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 8, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/interrogation.py tests/test_interrogation_answers.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(interrogation): the evidence of each answer, the rounds and the computed outcome" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 9: `valor interrogation`: la sección 11 como tabla del motor

El registro se convierte en la sección 11 «Interrogatorio» de la nota («as a table (question, type, asker, outcome, judge's verdict), with each auditor's contrary thesis and every *disputada* claim's two positions»), y «That section is inside the note, so check-note covers its numbers too». Esta tarea añade la orden que lo valida todo (forma, respuestas, resultados) contra la nota y la corrida y, si pasa, escribe la sección en la corrida como la tabla `interrogation`, que la nota pega y `check-note` compara byte a byte y exige.

Decisiones fuera de la spec:

1. **Lo que se pide a la nota y a la corrida, aquí:** cada retirada está escrita en la sección 10 de la nota (`withdrawn_not_in_section_10`; sin sección 10, `section_10_missing`), y un override o una lectura que el interrogatorio rebajó a *no lo sé* ya no está en vigor en la corrida (`override_not_removed`, `basis_reading_not_removed`: la spec manda quitarlo, y la orden dice cómo: `valor override remove`, `fetch`, `report-tables --run`, `render-note`, `check-note` y otra vez esta orden). Uno retirado cuyas cifras aún lo llevan (`effect: removed`) ya cuenta como quitado.
2. **Un *no lo sé* y una *corregida* cambian la nota, no solo le añaden texto:** el ancla de la pregunta ya no puede estar, tal cual, en la nota fuera de las secciones 10 y 11 (`withdrawn_still_in_note`, `correction_not_made`). Es la regla de la spec («nada se sostiene solo porque lo escribió el analista») hecha comprobable. No vale para las obligatorias: su ancla es una fila de la Ficha, que el motor reescribe cuando se quita el override.
3. **Un registro con un campo de otra forma** (una lista donde va un objeto, un número donde va un texto) es `interrogation_record` con lo que encontró, nunca `internal`: la skill lee el `code`. La tabla lleva el modelo del juez (`Juez: …`).
4. **Todo o nada:** con un problema, no se escribe nada y la respuesta los lista todos (`problems[]`, con `code`, `where` y `message`). Primero la forma; si la forma falla no se miran las respuestas, que podrían no tener sentido.
5. **La tabla:** una fila por pregunta (número, pregunta y, si es obligatoria, de qué; tipo; quién la hizo y en qué modelo; resultado; dictamen, con «(segunda ronda)» o «— (sin juez: retirada)»), y debajo cada tesis contraria, cada disputa con sus dos posturas, cada corrección, cada motivo de una *no respaldada*, cada retirada y las pruebas de cada respuesta (por su id, nunca su texto). Se parte en páginas como las demás (`paged`).
6. **`render-note` pega una tabla partida por su nombre base** (`{{valor-table:interrogation}}` → `interrogation_1`, `interrogation_2`…, en orden): la plantilla no puede saber en cuántas partes saldrá. Vale para todas las tablas (`accounts_bs`, `unknowns`).
7. **La corrida guarda el hash del registro** (`interrogation.record_sha256`) con el recuento de resultados y dictámenes; `check-delivery` comprueba que la sección 11 es la del registro tal como está. Un `report-tables --run` nuevo la borra: la corrida es otra y el interrogatorio se valida otra vez.

**Files:**
- Create: `src/valor/template.py`, `tests/test_interrogation_cli.py`
- Modify: `src/valor/interrogation.py`, `src/valor/notes.py`, `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: Tasks 7 y 8; `report.paged`, `cell_text`, `RUN_ORDER`, `table_base`; `runfile.load_run`, `write_json`, `sha256_file`; `snapshots.locked`; `notes.render_note`; `tablesyntax.table_blocks`.
- Produces: `valor.template`: `SECTIONS`, `UNKNOWN_SECTION = 10`, `INTERROGATION_SECTION = 11`, `title`, `Section(title, start, end).body(text)`, `sections(text)`, `section(text, number)`. `interrogation.TABLE`, `interrogation_tables(record, finals)`, `check_record(record, run, note, audited, folder) -> (finals, problems)`, `with_interrogation(run, tables, record_sha256, finals)`. La orden `valor interrogation <nota> <corrida>` (códigos `interrogation_invalid`, `interrogation_missing`, `interrogation_record`; problemas nuevos `withdrawn_still_in_note`, `correction_not_made`); la clave `interrogation` de la corrida; `render-note` con nombres base.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_interrogation_cli.py`:

````python
"""``valor interrogation``: the record checked against the note and the run, and section 11 written into
the run as a table of the engine that the note pastes and ``check-note`` compares (Task 9)."""

import json

from interrogation_support import THESES, backed, question, record, sha
from run_support import World

from valor.cli import main
from valor.http import seed_cache
from valor.interrogation import audited_path, check_record, interrogation_tables, record_path

NOTE = """# Apple (AAPL)

## Resumen

{{valor-table:summary_figures}}

Las ventas de 2023 fueron {{valor:line.revenue:2023}}.

## 6. Fosos (Dorsey)

Apple tiene un foso amplio por su marca.

## 10. Lo que no sé

La cuota de mercado en servicios no la sé.

## 11. Interrogatorio

{{valor-table:interrogation}}
"""
ENV = {"VALOR_OFFLINE": "1"}


def prepared(world: World, tmp_path, capsys, questions=None, note_text=NOTE):
    """A copy of the run, the note as it was audited (rendered, without section 11's table yet), the kept
    audited copy and the record."""
    run = world.copy_to(tmp_path)
    note = tmp_path / "Apple (AAPL) 2026-10-22.md"
    audited = note_text.replace("{{valor-table:interrogation}}\n", "")
    note.write_text(audited, encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    audited = note.read_text(encoding="utf-8")
    audited_path(note).write_text(audited, encoding="utf-8")
    note.write_text(audited + "\n{{valor-table:interrogation}}\n", encoding="utf-8")
    record_path(note).write_text(json.dumps(record(audited, questions)), encoding="utf-8")
    capsys.readouterr()
    return note, run


def interrogate(note, run, capsys):
    code = main(["interrogation", str(note), str(run)], env=ENV)
    return code, json.loads(capsys.readouterr().out)


def test_a_sound_record_becomes_section_eleven_and_the_note_passes_with_it(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["ok"] and out["tables"] == ["interrogation"] and out["questions"] == 1
    assert out["outcomes"] == {"sostenida": 1} and out["verdicts"] == {"respaldada": 1}
    saved = json.loads(run.read_text(encoding="utf-8"))
    table = saved["tables"]["interrogation"]
    assert "| N.º | Pregunta | Tipo | Quién | Resultado | Veredicto |" in table
    assert "| 1 | ¿Qué prueba sostiene el foso amplio y qué cifra lo contradiría? | juicio | A (sonnet) " \
           "| sostenida | respaldada |" in table
    assert f"- Tesis contraria de B (opus): {THESES['B']}" in table
    assert "- Pregunta 1, prueba: valor line.revenue 2023" in table
    assert "interrogation" in saved["required"] and saved["order"][-2:] == ["interrogation", "sources"]
    assert saved["interrogation"]["record_sha256"] == sha(record_path(note).read_text(encoding="utf-8"))
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    assert main(["check-note", str(note), str(run)], env=ENV) == 0
    capsys.readouterr()


def test_a_note_without_section_eleven_does_not_pass_once_it_is_written(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    assert interrogate(note, run, capsys)[0] == 0
    note.write_text(note.read_text(encoding="utf-8").replace("{{valor-table:interrogation}}\n", ""),
                    encoding="utf-8")
    assert main(["check-note", str(note), str(run)], env=ENV) == 1
    found = json.loads(capsys.readouterr().out)["findings"]
    assert ("table_required", "interrogation") in [(f["code"], f["token"]) for f in found]


def test_a_record_that_breaks_a_rule_writes_nothing_and_lists_every_problem(aapl_world, tmp_path, capsys):
    bad = [question("q1", ["A"], anchor="no está en la nota"),
           question("q2", ["B"], rounds=[backed(evidence=[])])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=bad)
    before = run.read_bytes()
    code, out = interrogate(note, run, capsys)
    assert code == 1 and out["error"] == "interrogation_invalid"
    assert [p["code"] for p in out["problems"]] == ["anchor_not_in_note"]  # the shape first, then the rest
    assert run.read_bytes() == before


def test_a_withdrawn_claim_must_be_in_section_ten(aapl_world, tmp_path, capsys):
    gone = [question("q1", ["A"], rounds=[backed("no_lo_se", None)], withdrawn="Si el foso es amplio.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=gone)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_not_in_section_10",
                                                                  "withdrawn_still_in_note"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "La cuota de mercado en servicios no la sé.", "La cuota de mercado en servicios no la sé. Si el "
        "foso es amplio."), encoding="utf-8")
    code, out = interrogate(note, run, capsys)  # in section 10, but the claim is still in section 6
    assert code == 1 and [p["code"] for p in out["problems"]] == ["withdrawn_still_in_note"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene una marca conocida."), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 0 and out["outcomes"] == {"no_lo_se": 1} and out["verdicts"] == {"none": 1}
    table = json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    assert "| no lo sé | — (sin juez: retirada) |" in table
    assert "- Pregunta 1, a «Lo que no sé»: Si el foso es amplio." in table


def test_an_override_the_interrogation_did_not_support_must_be_removed_first(aapl_world, tmp_path, capsys):
    no = backed("sostenida", "no_respaldada", reason="El concepto no es esa línea.")
    asked = [question("o1", ["A"], mandatory={"kind": "override", "id": 1}, rounds=[no, no],
                      withdrawn="La línea que daba el override.")]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=asked,
                         note_text=NOTE.replace("no la sé.", "no la sé. La línea que daba el override."))
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "applied"}]
    run.write_text(json.dumps(saved), encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["override_not_removed"]
    assert "valor override remove 1" in out["problems"][0]["message"]
    saved["judgements"]["overrides"] = [{"id": 1, "effect": "removed"}]  # removed, not fetched yet
    run.write_text(json.dumps(saved), encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_new_run_of_report_tables_drops_section_eleven(aapl_world, tmp_path, capsys):
    from run_support import report_tables

    note, run = prepared(aapl_world, tmp_path, capsys)
    assert interrogate(note, run, capsys)[0] == 0
    fresh = tmp_path / "again" / run.name
    fresh.parent.mkdir()
    fresh.write_bytes(run.read_bytes())
    report_tables(aapl_world.data_dir, "--run", str(fresh))
    assert "interrogation" not in json.loads(fresh.read_text(encoding="utf-8"))["tables"]


def test_a_quotation_of_a_snapshot_backs_an_answer(aapl_world, tmp_path, capsys):
    from test_citation_cli import PAGE, QUOTE

    url = "https://example.com/r"
    seed_cache(tmp_path / "data" / "cache", url, PAGE.encode(), "2026-10-22")
    note, run = prepared(aapl_world, tmp_path, capsys)
    assert main(["snapshot", url, "--run", str(run), "--tier", "C"],
                env={"VALOR_DATA_DIR": str(tmp_path / "data"), "VALOR_OFFLINE": "1"}) == 0
    ident = json.loads(capsys.readouterr().out)["id"]
    cited = [question("q1", ["A"], rounds=[backed(evidence=[
        {"kind": "cita", "quote": QUOTE, "source": ident, "locator": ""}])])]
    record_path(note).write_text(json.dumps(record(audited_path(note).read_text(encoding="utf-8"), cited)),
                                 encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 0
    assert f"prueba: cita {ident}" in json.loads(run.read_text(encoding="utf-8"))["tables"]["interrogation"]
    wrong = [question("q1", ["A"], rounds=[backed(evidence=[
        {"kind": "cita", "quote": QUOTE.replace("recompra", "venta"), "source": ident, "locator": ""}])])]
    record_path(note).write_text(json.dumps(record(audited_path(note).read_text(encoding="utf-8"), wrong)),
                                 encoding="utf-8")
    code, out = interrogate(note, run, capsys)
    assert code == 1 and "citation_quote_not_found" in out["problems"][0]["message"]


def test_a_missing_or_broken_record_is_an_error_with_its_code(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    record_path(note).unlink()
    assert interrogate(note, run, capsys)[1]["error"] == "interrogation_missing"
    record_path(note).write_text("{not json", encoding="utf-8")
    assert interrogate(note, run, capsys)[1]["error"] == "interrogation_record"


def test_a_long_interrogation_is_cut_into_parts_and_render_note_pastes_them_all(aapl_world, tmp_path, capsys):
    many = [question(f"q{i}", [("A", "B", "C")[i % 3]]) for i in range(30)]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=many)
    code, out = interrogate(note, run, capsys)
    assert code == 0 and len(out["tables"]) > 1 and out["tables"][0] == "interrogation_1"
    assert main(["render-note", str(note), str(run)], env=ENV) == 0
    assert main(["check-note", str(note), str(run)], env=ENV) == 0
    text = note.read_text(encoding="utf-8")
    assert all(f"<!-- valor-table:{name} -->" in text for name in out["tables"])
    capsys.readouterr()


def test_the_table_carries_no_figure_the_record_did_not_get_from_the_engine():
    finals = {"q1": ("disputada", "disputada")}
    both = {"nota": "El foso es amplio.", "contraria": "El foso es estrecho."}
    rec = record(questions=[question("q1", ["C"], rounds=[backed("disputada", "disputada", positions=both)])])
    (block,) = interrogation_tables(rec, finals).values()
    assert "- Pregunta 1, disputada. La nota: El foso es amplio. La contraria: El foso es estrecho." in block
    assert check_record is not None


def test_a_correction_must_change_the_note(aapl_world, tmp_path, capsys):
    fixed = [question("q1", ["A"], rounds=[backed("corregida", "respaldada", change="Rebajado el foso.")])]
    note, run = prepared(aapl_world, tmp_path, capsys, questions=fixed)
    code, out = interrogate(note, run, capsys)
    assert code == 1 and [p["code"] for p in out["problems"]] == ["correction_not_made"]
    note.write_text(note.read_text(encoding="utf-8").replace(
        "Apple tiene un foso amplio por su marca.", "Apple tiene un foso estrecho por su marca."),
        encoding="utf-8")
    assert interrogate(note, run, capsys)[0] == 0


def test_a_record_of_the_wrong_shape_is_a_record_error_not_an_internal_one(aapl_world, tmp_path, capsys):
    note, run = prepared(aapl_world, tmp_path, capsys)
    for broken in ({"rounds": [1]}, {"anchor": 5}, {"mandatory": {"kind": "override", "id": [1]}}):
        rec = json.loads(record_path(note).read_text(encoding="utf-8"))
        rec["questions"][0].update(broken)
        record_path(note).write_text(json.dumps(rec), encoding="utf-8")
        code, out = interrogate(note, run, capsys)
        assert code == 1 and out["error"] == "interrogation_record", broken
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_cli.py
```

Esperado: `1 error`; el primer error: `ImportError: cannot import name 'check_record' from 'valor.interrogation'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/template.py`:

````python
"""The sections of the note, as the template of the skill writes them (spec, "Report template"): a
level-two heading each, in this order, numbered from 0 («Resumen») to 11 («Interrogatorio»). Leaf
module: the interrogation reads section 10 from it, ``check-delivery`` the whole list."""

from __future__ import annotations

import re
from dataclasses import dataclass

from valor.tablesyntax import table_blocks

# The title of each section as ``pdfreport.title_of`` reads it (its number and emphasis dropped,
# casefolded), in the order of the template.
SECTIONS = ("resumen", "ficha", "clasificación de lynch", "contabilidad a 10 años", "métricas a 10 años",
            "graham", "fosos (dorsey)", "calidad (buffett, munger, fisher)", "competencia",
            "señales de alerta contables", "lo que no sé", "interrogatorio")
UNKNOWN_SECTION, INTERROGATION_SECTION = 10, 11
HEADING = re.compile(r"(?m)^## +(.+?)[ \t]*$")


def title(heading: str) -> str:
    """``## 10. Lo que *no* sé`` -> ``lo que no sé``: what ``pdfreport.title_of`` reads."""
    return re.sub(r"^[\d.\s)-]+", "", re.sub(r"[*_`]", "", heading)).strip().casefold()


@dataclass(frozen=True)
class Section:
    title: str
    start: int  # the offset of its heading
    end: int  # where the next level-two heading starts, or the end of the note

    def body(self, text: str) -> str:
        """The section without its heading line."""
        newline = text.find("\n", self.start, self.end)
        return "" if newline == -1 else text[newline + 1:self.end]


def sections(text: str) -> list[Section]:
    """The level-two sections of the note, in order; a heading inside an engine table is not one."""
    inside = [(start, end) for start, end, _ in table_blocks(text)]
    heads = [m for m in HEADING.finditer(text) if not any(a <= m.start() < b for a, b in inside)]
    return [Section(title(m[1]), m.start(), heads[i + 1].start() if i + 1 < len(heads) else len(text))
            for i, m in enumerate(heads)]


def section(text: str, number: int) -> Section | None:
    """The section of the template with that number, if the note has it."""
    wanted = SECTIONS[number]
    return next((s for s in sections(text) if s.title == wanted), None)
````

En `src/valor/interrogation.py`, añade al final:

````python
# ---- section 11 as a table of the engine, and the whole check (Task 9) ------------------------------

TABLE = "interrogation"
SHOWN_OUTCOME = {"sostenida": "sostenida", "corregida": "corregida", "disputada": "disputada",
                 "no_lo_se": "no lo sé"}
SHOWN_VERDICT = {"respaldada": "respaldada", "no_respaldada": "no respaldada", "disputada": "disputada",
                 None: "— (sin juez: retirada)"}
SHOWN_TYPE = {"dato": "dato", "cita": "cita", "juicio": "juicio", "omision": "omisión"}
SHOWN_KIND = {"override": "override", "basis_reading": "lectura de base"}
INTERROGATION_WRAP = 30


def _evidence_text(item: dict[str, Any]) -> str:
    if item["kind"] == "valor":
        return f"valor {item['ref']}" + (f" {item['year']}" if item.get("year") else "")
    if item["kind"] == "cita":
        return f"cita {item['source']}" + (f", {item['locator']}" if item.get("locator") else "")
    return f"orden valor {item['argv'][1]}"


def interrogation_tables(record: dict[str, Any], finals: dict[str, tuple[str, str | None]]) -> dict[str, str]:
    """Section 11: one row per question (question, type, askers, outcome, ruling), then each auditor's
    contrary thesis, each disputed claim with its two positions, each correction, each withdrawal, each
    reason of a «no respaldada» and the evidence of each answer. Only what the record says, and no
    figure the engine did not write (the free text has none)."""
    from valor.report import cell_text, paged  # report imports the engine's figures: only here

    models = {a["id"]: a["model"] for a in record["auditors"]}
    rows, extra = [], []
    for n, q in enumerate(record["questions"], start=1):
        outcome, verdict = finals[q["id"]]
        text = q["text"]
        if q.get("mandatory"):
            text += f" (obligatoria: {SHOWN_KIND[q['mandatory']['kind']]} {q['mandatory']['id']})"
        ruled = SHOWN_VERDICT[verdict] + (" (segunda ronda)" if len(q["rounds"]) == 2 else "")
        askers = ", ".join(f"{a} ({models[a]})" for a in q["askers"])
        cells = [str(n), cell_text(text), SHOWN_TYPE[q["type"]], cell_text(askers), SHOWN_OUTCOME[outcome],
                 ruled]
        rows.append(lambda notes, cells=cells: cells)
        last = q["rounds"][-1]
        if outcome == "disputada":
            positions = last.get("positions") or {}
            extra.append(f"Pregunta {n}, disputada. La nota: {cell_text(positions.get('nota', ''))} La "
                         f"contraria: {cell_text(positions.get('contraria', ''))}")
        for r in q["rounds"]:
            if r.get("change"):
                extra.append(f"Pregunta {n}, corregida: {cell_text(r['change'])}")
            if r.get("verdict") == "no_respaldada":
                extra.append(f"Pregunta {n}, no respaldada: {cell_text(r['reason'])}")
        if outcome == "no_lo_se":
            extra.append(f"Pregunta {n}, a «Lo que no sé»: {cell_text(q['withdrawn'])}")
        shown = [_evidence_text(e) for e in last.get("evidence") or []]
        if shown:
            extra.append(f"Pregunta {n}, prueba: {cell_text('; '.join(dict.fromkeys(shown)))}")
    theses = [f"Tesis contraria de {a['id']} ({cell_text(a['model'])}): {cell_text(a['thesis'])}"
              for a in record["auditors"]] + [f"Juez: {cell_text(record['judge']['model'])}"]
    return paged(TABLE, "Interrogatorio", ["N.º", "Pregunta", "Tipo", "Quién", "Resultado", "Veredicto"],
                 rows, [*theses, *extra], text_columns=range(1, 6), wrap=INTERROGATION_WRAP)


def check_record(record: dict[str, Any], run: dict[str, Any], note: str, audited: str | None,
                 folder: Path) -> tuple[dict[str, tuple[str, str | None]], list[Problem]]:
    """The whole check, in order: the shape, the answers, the outcomes; then what the outcomes ask of
    the note (each withdrawal in section 10) and of the run (a judgement that ended «no lo sé» is
    removed before the section is written)."""
    from valor.template import UNKNOWN_SECTION, section

    problems = check_structure(record, run, audited)
    if problems:
        return {}, problems
    problems = check_answers(record, run, folder)
    if problems:
        return {}, problems
    finals, problems = check_finals(record, run)
    unknown = section(note, UNKNOWN_SECTION)
    for q in record["questions"]:
        if finals[q["id"]][0] != "no_lo_se":
            continue
        if unknown is None:
            problems.append(Problem("section_10_missing", f"questions[{q['id']}]", "the note has no section "
                                                                                  "10 «Lo que no sé»"))
        elif _squash(q["withdrawn"]) not in _squash(unknown.body(note)):
            problems.append(Problem("withdrawn_not_in_section_10", f"questions[{q['id']}]",
                                    "what the question withdrew is not written in section 10 «Lo que no sé»"))
    outside = _squash(_outside_10_and_11(note))
    for q in record["questions"]:  # «no lo sé» withdraws the claim, «corregida» rewrites it: never left as is
        outcome = finals[q["id"]][0]
        if q.get("mandatory") or outcome not in ("no_lo_se", "corregida"):
            continue
        if _squash(q["anchor"]) in outside:
            code = "withdrawn_still_in_note" if outcome == "no_lo_se" else "correction_not_made"
            problems.append(Problem(code, f"questions[{q['id']}]",
                                    "the anchored text is still in the note as the auditors read it: "
                                    "withdraw it or rewrite it"))
    judged = judgements_of(run)
    for q in record["questions"]:
        item = q.get("mandatory")
        if not item or finals[q["id"]][0] != "no_lo_se":
            continue
        listed = [i for i in judged[MANDATORY_KINDS[item["kind"]]] if i["id"] == item["id"]]
        if any(i.get("effect") != "removed" for i in listed):
            override = item["kind"] == "override"
            command = "valor override remove" if override else "valor basis-reading remove"
            problems.append(Problem("override_not_removed" if override else "basis_reading_not_removed",
                                    f"questions[{q['id']}]",
                                    f"the interrogation did not support {item['kind']} {item['id']}: run "
                                    f"`{command} {item['id']}`, fetch and `report-tables --run` again, then "
                                    "render-note, check-note and this command"))
    return finals, problems


def _outside_10_and_11(note: str) -> str:
    """The note without its sections 10 and 11, where a withdrawn claim goes and the record is shown."""
    from valor.template import INTERROGATION_SECTION, UNKNOWN_SECTION, section

    out = note
    for number in (INTERROGATION_SECTION, UNKNOWN_SECTION):
        found = section(out, number)
        if found is not None:
            out = out[:found.start] + out[found.end:]
    return out


def with_interrogation(run: dict[str, Any], tables: dict[str, str], record_sha256: str,
                       finals: dict[str, tuple[str, str | None]]) -> dict[str, Any]:
    """The run with section 11 among its tables (any earlier one dropped), required of the note."""
    from valor.report import RUN_ORDER, table_base

    kept = {n: b for n, b in run["tables"].items() if table_base(n) != TABLE}
    kept.update(tables)
    rank = {base: i for i, base in enumerate(RUN_ORDER)}
    ordered = dict(sorted(kept.items(), key=lambda item: rank.get(table_base(item[0]), len(rank))))
    required = [n for n in run.get("required", []) if table_base(n) != TABLE] + list(tables)
    return {**run, "tables": ordered, "order": list(ordered), "required": required,
            "interrogation": {"format": FORMAT, "record_sha256": record_sha256,
                              "questions": len(finals),
                              "outcomes": dict(Counter(o for o, _ in finals.values())),
                              "verdicts": dict(Counter(v or "none" for _, v in finals.values()))}}
````

En `src/valor/notes.py`, sustituye:

````python
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``; the syntax is
  ``tablesyntax``'s).

````

por:

````python
* ``{{valor-table:<name>}}`` becomes the table of the run, with its own anchors
  (``<!-- valor-table:<name> -->`` ... ``<!-- /valor-table:<name> -->``; the syntax is
  ``tablesyntax``'s); a table the engine cut into parts (``accounts_bs_1``, ``accounts_bs_2``) is
  named by its base (``accounts_bs``) and becomes all its parts, in order.

````

En `src/valor/notes.py`, sustituye:

````python
from valor.references import RefError, resolve

````

por:

````python
from valor.references import RefError, resolve
from valor.report import table_base

````

En `src/valor/notes.py`, sustituye:

````python
    def table(match: re.Match[str], line: int) -> str:
        if match[1] not in tables:

````

por:

````python
    def table(match: re.Match[str], line: int) -> str:
        parts = [match[1]] if match[1] in tables else [
            name for name in run["order"] if name in tables and table_base(name) == match[1]]
        if not parts:

````

En `src/valor/notes.py`, sustituye:

````python
        inserted.append(match[1])
        return tables[match[1]]

````

por:

````python
        inserted.extend(parts)
        return "\n\n".join(tables[name] for name in parts)  # a table the engine cut: all its parts

````

En `src/valor/cli.py`, sustituye:

````python
from valor.http import CachedFetcher, FetchError, SourceRefused

````

por:

````python
from valor.http import CachedFetcher, FetchError, SourceRefused
from valor.interrogation import (
    RecordError,
    audited_path,
    check_record,
    interrogation_tables,
    load_record,
    record_path,
    with_interrogation,
)

````

En `src/valor/cli.py`, sustituye:

````python
def cmd_check_note(config: Config | None, args: argparse.Namespace) -> None:
````

por:

````python
def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
    """Check the record of the interrogation (``<note>.interrogation.json``) against the note, the copy
    the auditors read (``<note>.audited.md``) and the run, and write section 11 into the run as the table
    ``interrogation``. Nothing is written if a rule is broken: the answer lists every problem."""
    note, run_path = Path(args.note), Path(args.run)
    text = _read_text(note, "the note")
    saved = record_path(note)
    try:
        record = load_record(saved)
    except RecordError as exc:
        raise CliError(exc.code, str(exc)) from exc
    kept = audited_path(note)
    audited = _read_text(kept, "the audited note") if kept.exists() else None
    with locked(run_path):  # a `valor snapshot` at the same time must not lose its entry
        run = load_run(run_path)
        try:
            finals, problems = check_record(record, run, text, audited, saved.parent)
        except (TypeError, KeyError, AttributeError, ValueError) as exc:  # a field of the wrong type
            raise CliError("interrogation_record", f"{saved} has a field of the wrong shape "
                           f"({type(exc).__name__}: {exc}): see the example record of the skill") from exc
        if problems:
            raise CliError("interrogation_invalid", f"{len(problems)} problem(s) in the interrogation; the "
                           f"first, at {problems[0].where}: {problems[0].message}",
                           record=str(saved), problems=[p.as_dict() for p in problems])
        tables = interrogation_tables(record, finals)
        written = with_interrogation(run, tables, sha256_file(saved), finals)
        write_json(run_path, written)
    _emit({"ok": True, "record": str(saved), "run": str(run_path), "tables": list(tables),
           **written["interrogation"],
           "next": f"render-note {note} {run_path}, then check-note: the note carries "
                   "{{valor-table:interrogation}} in its section 11"})


def cmd_check_note(config: Config | None, args: argparse.Namespace) -> None:
````

En `src/valor/cli.py`, sustituye:

````python
    s.set_defaults(func=cmd_check_note, on_files=True, no_config=True)
    return p

````

por:

````python
    s.set_defaults(func=cmd_check_note, on_files=True, no_config=True)
    s = sub.add_parser("interrogation", help="check the record of the interrogation and write section 11 "
                                             "into the run")
    s.add_argument("note", help="the note; its record is <note>.interrogation.json beside it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_interrogation, on_files=True, no_config=True)
    return p

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_interrogation_cli.py tests/test_note_cli.py tests/test_interrogation_answers.py
.venv/bin/ruff check -q .
```

Esperado: `57 passed` (la tarea añade 12 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-9"
file = "src/valor/interrogation.py"
old = '    required = [n for n in run.get("required", []) if table_base(n) != TABLE] + list(tables)'
new = '    required = list(run.get("required", []))'
tests = ["tests/test_interrogation_cli.py"]
note = "a note may leave section 11 out"

[[mutation]]
task = "p4-9"
file = "src/valor/interrogation.py"
old = '        elif _squash(q["withdrawn"]) not in _squash(unknown.body(note)):'
new = '        elif False:'
tests = ["tests/test_interrogation_cli.py"]
note = "a withdrawal that is not in section 10 passes"

[[mutation]]
task = "p4-9"
file = "src/valor/interrogation.py"
old = '        if any(i.get("effect") != "removed" for i in listed):'
new = '        if False:'
tests = ["tests/test_interrogation_cli.py"]
note = "an override the interrogation did not support stays in the run"

[[mutation]]
task = "p4-9"
file = "src/valor/notes.py"
old = 'name for name in run["order"] if name in tables and table_base(name) == match[1]]'
new = 'name for name in run["order"] if name in tables and name == match[1]]'
tests = ["tests/test_interrogation_cli.py"]
note = "a table in parts cannot be pasted by its base name"

[[mutation]]
task = "p4-9"
file = "src/valor/cli.py"
old = '''        if problems:
            raise CliError("interrogation_invalid"'''
new = '''        if False:
            raise CliError("interrogation_invalid"'''
tests = ["tests/test_interrogation_cli.py"]
note = "a record that breaks a rule is written as section 11"

[[mutation]]
task = "p4-9"
file = "src/valor/interrogation.py"
old = '        if _squash(q["anchor"]) in outside:'
new = '        if False:'
tests = ["tests/test_interrogation_cli.py"]
note = "a claim withdrawn or corrected stays in the note as it was"

[[mutation]]
task = "p4-9"
file = "src/valor/cli.py"
old = '        except (TypeError, KeyError, AttributeError, ValueError) as exc:  # a field of the wrong type'
new = '        except NotImplementedError as exc:  # a field of the wrong type'
tests = ["tests/test_interrogation_cli.py"]
note = "a record of the wrong shape is an internal error"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-9
```

Esperado: 7 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 7, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/template.py src/valor/interrogation.py src/valor/notes.py src/valor/cli.py tests/test_interrogation_cli.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(interrogation): valor interrogation writes section 11 as a table of the engine" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 10: `valor audit-copy`: la copia de los auditores

«Each gets a copy of the run in a scratch directory (the note, `run.json`, `check.json` and the stored documents' text) and the read-only `valor` commands, plus web search and fetch … They never get vault access (the vault holds live credentials).» Hecha a mano, la copia dependería de que la skill no se dejara nada y no copiara nada de más; esta orden la hace el motor, la comprueba y nunca lee la configuración.

Decisiones fuera de la spec:

1. **Qué lleva:** la nota, la corrida con la ruta de cada texto guardado reescrita a la copia (`sources/<id>.txt`), su `check.json`, el texto de cada documento y cada instantánea (comprobado contra el hash que guardó la corrida: `audit_copy_source_changed` si no casa) y, con `--store`, una copia de la base de datos hecha con la copia en caliente de SQLite, para que las órdenes de solo lectura funcionen sobre ella (`VALOR_DATA_DIR=<copia>/data VALOR_OFFLINE=1`). `MANIFEST.json` dice qué hay y cómo usarlo.
2. **Una carpeta nueva o vacía** (`audit_copy_not_empty`): nunca escribe sobre nada de nadie. Hace falta un `check.json` (`note_not_checked`) de esta nota tal como está (`note_changed_since_check`, por su `note_sha256`): el interrogatorio empieza cuando la nota pasa, y una nota editada después no es la que se comprobó.
3. **Fuera de la carpeta del análisis** (`audit_copy_inside_analysis`): la spec dice «in a scratch directory», y un auditor con su copia dentro de la carpeta llegaría por `..` a la nota de trabajo, al registro con las tesis de los otros y a lo que haya al lado. La guía del interrogatorio (Task 15) la pone en un directorio de `mktemp -d`, una raíz por auditor y otra para el juez.
4. **Antes de responder vuelve a pasar `check-note` sobre la copia:** si la nota pasaba y en la copia no, la copia no es lo que se comprobó (`audit_copy_check_failed`).
5. **Una copia por auditor y otra para el juez** (la guía del interrogatorio, Task 15): ciegos entre sí, cada uno escribe en la suya; la del juez sin almacén y sin el registro. Que un subagente no salga de su copia es de convención (su encargo; ver la decisión 0008): Claude Code no deja limitar `Bash` a una carpeta. Cada salvaguarda de esta orden tiene una prueba que la ve rechazar y una fila de mutación.

**Files:**
- Create: `src/valor/auditcopy.py`, `tests/test_audit_copy.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `runfile.load_run`, `check_path`, `write_json`; `notecheck.check_note`; Task 5 (las instantáneas de la corrida).
- Produces: `valor.auditcopy`: `MANIFEST`, `FORMAT = "valor-audit-copy/1"`, `AuditCopyError(code)`, `audit_copy(note, run_path, out, store=None) -> dict`. La orden `valor audit-copy <nota> <corrida> --out DIR [--store valor.sqlite]` (de ficheros, sin configuración).

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_audit_copy.py`:

````python
"""``valor audit-copy``: what the auditors of the interrogation get, and nothing else (Task 10)."""

import json

from run_support import World
from test_citation_cli import PAGE, QUOTE

from valor.cli import main
from valor.http import seed_cache

SECRET = "Josemi secret@example.com"


def checked_note(world: World, tmp_path, capsys, text):
    """A run with one snapshot, and a note quoting it that passed check-note."""
    url = "https://example.com/r"
    data = tmp_path / "data"
    seed_cache(data / "cache", url, PAGE.encode(), "2026-10-22")
    run = world.copy_to(tmp_path / "notes")
    environ = {"VALOR_DATA_DIR": str(data), "VALOR_OFFLINE": "1"}
    assert main(["snapshot", url, "--run", str(run), "--tier", "C"], env=environ) == 0
    ident = json.loads(capsys.readouterr().out)["id"]
    note = run.with_suffix(".md")
    note.write_text("{{valor-table:summary_figures}}\n\n" + text.format(ident=ident), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env=environ) == 0
    assert main(["check-note", str(note), str(run)], env=environ) == 0
    capsys.readouterr()
    return note, run, ident


def copy(note, run, out, capsys, *extra):
    code = main(["audit-copy", str(note), str(run), "--out", str(out), *extra])
    return code, json.loads(capsys.readouterr().out)


def test_the_copy_holds_what_the_auditors_need_and_nothing_of_the_config(aapl_world, tmp_path, capsys,
                                                                         monkeypatch):
    config = tmp_path / "home" / ".config" / "valor"
    config.mkdir(parents=True)
    (config / "config.toml").write_text(f'sec_user_agent = "{SECRET}"\nalpha_vantage_key = "KEY123"\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "home" / ".config"))
    monkeypatch.setenv("VALOR_SEC_USER_AGENT", SECRET)
    note, run, ident = checked_note(aapl_world, tmp_path, capsys, "«{QUOTE}» [cita: {ident}]\n".replace(
        "{QUOTE}", QUOTE))
    out = tmp_path / "copy"
    code, made = copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))
    assert code == 0 and made["sources"] == 2  # the 10-K of the run and the snapshot
    names = set(made["files"])
    assert {note.name, run.name, run.with_suffix("").name + ".check.json", "MANIFEST.json",
            "data/valor.sqlite", f"sources/{ident}.txt", "sources/0000320193-23-000106.txt"} <= names
    for path in out.rglob("*"):
        if path.is_file():
            data = path.read_bytes()
            assert SECRET.encode() not in data and b"KEY123" not in data, path
    copied = json.loads((out / run.name).read_text(encoding="utf-8"))
    assert all(str(out) in s["text_path"] for s in [*copied["documents"], *copied["snapshots"]])
    assert made["read_only_commands"].startswith(f"VALOR_DATA_DIR={out / 'data'} VALOR_OFFLINE=1 valor ")


def test_the_read_only_commands_run_on_the_copy_of_the_store(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys, "--store", str(aapl_world.data_dir / "valor.sqlite"))[0] == 0
    assert main(["gaps", "AAPL"], env={"VALOR_DATA_DIR": str(out / "data"), "VALOR_OFFLINE": "1"}) == 0
    assert json.loads(capsys.readouterr().out)["company"] == "Apple Inc."


def test_the_citations_of_the_note_still_verify_in_the_copy(aapl_world, tmp_path, capsys):
    note, run, ident = checked_note(aapl_world, tmp_path, capsys, "«" + QUOTE + "» [cita: {ident}]\n")
    out = tmp_path / "copy"
    assert copy(note, run, out, capsys)[0] == 0
    copied_run = out / run.name
    assert main(["check-note", str(out / note.name), str(copied_run)]) == 0
    capsys.readouterr()
    original = json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]
    assert original not in copied_run.read_text(encoding="utf-8")  # it reads its own texts


def test_a_text_that_changed_since_the_run_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    stored = json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]
    with open(stored, "a", encoding="utf-8") as handle:
        handle.write("una frase añadida después")
    code, out = copy(note, run, tmp_path / "copy", capsys)
    assert code == 1 and out.get("error") == "audit_copy_source_changed"


def test_the_copy_goes_to_a_new_or_empty_folder_and_needs_a_checked_note(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x.txt").write_text("someone's")
    assert copy(note, run, busy, capsys)[1].get("error") == "audit_copy_not_empty"
    assert (busy / "x.txt").read_text() == "someone's"
    run.with_name(run.stem + ".check.json").unlink()
    assert copy(note, run, tmp_path / "new", capsys)[1].get("error") == "note_not_checked"


def test_the_copy_goes_outside_the_folder_of_the_analysis(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    code, out = copy(note, run, note.parent / "audit-A", capsys)
    assert code == 1 and out.get("error") == "audit_copy_inside_analysis"
    assert not (note.parent / "audit-A").exists()


def test_a_note_edited_after_its_check_is_not_copied(aapl_world, tmp_path, capsys):
    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    note.write_text(note.read_text(encoding="utf-8") + "Otra frase.\n", encoding="utf-8")
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "note_changed_since_check"


def test_a_copy_that_does_not_pass_where_the_original_passed_is_refused(aapl_world, tmp_path, capsys):
    """A check result that says the note passes when it does not (stale, forged): the copy checks again."""
    import hashlib

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    note.write_text(note.read_text(encoding="utf-8") + "Un número sin fuente: 12.345.\n", encoding="utf-8")
    saved = run.with_name(run.stem + ".check.json")
    forged = json.loads(saved.read_text(encoding="utf-8"))
    forged["note_sha256"] = hashlib.sha256(note.read_bytes()).hexdigest()
    saved.write_text(json.dumps(forged), encoding="utf-8")
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_check_failed"


def test_a_stored_text_that_is_gone_is_not_copied(aapl_world, tmp_path, capsys):
    from pathlib import Path

    note, run, _ = checked_note(aapl_world, tmp_path, capsys, "Texto sin cifras.\n")
    Path(json.loads(run.read_text(encoding="utf-8"))["snapshots"][0]["text_path"]).unlink()
    assert copy(note, run, tmp_path / "copy", capsys)[1].get("error") == "audit_copy_source_missing"
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_audit_copy.py
```

Esperado: `9 failed`; el primer error: `assert (1 == 0)`. La orden `audit-copy` no existe: `main` devuelve 1 con `usage`.

- [ ] **Step 3: Implementar**

Fichero `src/valor/auditcopy.py`:

````python
"""``valor audit-copy``: the copy of a run the auditors of the interrogation work on (spec: «Each gets a
copy of the run in a scratch directory (the note, run.json, check.json and the stored documents'
text) and the read-only valor commands … They never get vault access»).

The copy holds the note, the run with the paths of every stored text rewritten to the copy, the note's
check result, the text of every document and snapshot the run lists (each checked against the hash the
run recorded) and, if asked, a copy of the database for the read-only commands
(``VALOR_DATA_DIR=<copy>/data VALOR_OFFLINE=1 valor metrics ...``). It never reads the configuration and
never writes outside the folder it is given, which must be new or empty and outside the folder of the
analysis (the auditors must not reach the record of the interrogation or each other's copies). Before it
answers it checks the copied note against the copied run: a quotation that verifies in the original
verifies in the copy, or the copy is refused.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import sqlite3
from pathlib import Path
from typing import Any

from valor.notecheck import check_note, note_hash
from valor.runfile import check_path, load_run, write_json

MANIFEST = "MANIFEST.json"
FORMAT = "valor-audit-copy/1"


class AuditCopyError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _copy_text(entry: dict[str, Any], folder: Path) -> dict[str, Any]:
    """The entry with its text copied into ``folder``, after checking it is the text the run recorded."""
    source = Path(str(entry.get("text_path") or ""))
    try:
        data = source.read_bytes()
    except OSError as exc:
        raise AuditCopyError("audit_copy_source_missing", f"{entry['id']}: its stored text cannot be read "
                             f"({exc.strerror or exc}): fetch it again and rerun report-tables") from exc
    if _sha(data) != entry.get("text_sha256"):
        raise AuditCopyError("audit_copy_source_changed", f"{entry['id']}: the stored text is not the one "
                             "the run recorded (its hash differs)")
    target = folder / f"{entry['id']}.txt"
    target.write_bytes(data)
    return {**entry, "text_path": str(target)}


def audit_copy(note: Path, run_path: Path, out: Path, store: Path | None = None) -> dict[str, Any]:
    """Make the copy in ``out``; the manifest of what is in it."""
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise AuditCopyError("audit_copy_not_empty", f"{out} exists and is not an empty folder: the copy "
                             "goes in a new one")
    if out.resolve().is_relative_to(note.parent.resolve()):
        raise AuditCopyError("audit_copy_inside_analysis", f"{out} is inside the folder of the analysis: "
                             "the copy goes in a scratch folder of its own (mktemp -d), where an auditor "
                             "cannot reach the note's record or the other copies")
    run = load_run(run_path)
    text = note.read_bytes().decode("utf-8")
    checked = check_path(run_path)
    original = json.loads(checked.read_text(encoding="utf-8")) if checked.is_file() else None
    if not isinstance(original, dict):
        raise AuditCopyError("note_not_checked", f"{checked} is missing: run check-note before the "
                             "interrogation (the auditors read its result)")
    if original.get("note_sha256") != note_hash(text):
        raise AuditCopyError("note_changed_since_check", "the note is not the one check-note checked (its "
                             "hash differs): run check-note again before the interrogation")
    out.mkdir(parents=True, exist_ok=True)
    texts = out / "sources"
    texts.mkdir()
    copied = {**run,
              "documents": [_copy_text(d, texts) for d in run.get("documents", [])],
              "snapshots": [_copy_text(s, texts) for s in run.get("snapshots", [])]}
    (out / note.name).write_bytes(note.read_bytes())
    write_json(out / run_path.name, copied)
    shutil.copyfile(checked, check_path(out / run_path.name))
    if store is not None:
        (out / "data").mkdir()
        with sqlite3.connect(f"file:{store}?mode=ro", uri=True) as source, \
                sqlite3.connect(out / "data" / "valor.sqlite") as target:
            source.backup(target)  # a consistent copy, even while valor writes
    again = check_note(text, copied)
    if original.get("ok") is True and not again.ok:
        first = again.findings[0]
        raise AuditCopyError("audit_copy_check_failed", "the note does not pass check-note in the copy "
                             f"(line {first.line}: {first.message}): the copy is not what was checked")
    files = sorted([*(str(p.relative_to(out)) for p in out.rglob("*") if p.is_file()), MANIFEST])
    manifest = {"format": FORMAT, "note": note.name, "run": run_path.name,
                "check": check_path(out / run_path.name).name, "sources": len(list(texts.iterdir())),
                "store": "data/valor.sqlite" if store is not None else None,
                "read_only_commands": f"VALOR_DATA_DIR={out / 'data'} VALOR_OFFLINE=1 valor <command> ..."
                if store is not None else None,
                "files": files}
    write_json(out / MANIFEST, manifest)
    return {**manifest, "folder": str(out)}
````

En `src/valor/cli.py`, sustituye:

````python
from valor.chart import Chart, ChartError, load_us_gaap

````

por:

````python
from valor.auditcopy import AuditCopyError, audit_copy
from valor.chart import Chart, ChartError, load_us_gaap

````

En `src/valor/cli.py`, sustituye:

````python
def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

por:

````python
def cmd_audit_copy(config: Config | None, args: argparse.Namespace) -> None:
    """The copy of the run the auditors work on: the note, the run with its stored texts, the check
    result and, with ``--store``, a copy of the database. Never the configuration."""
    try:
        made = audit_copy(Path(args.note), Path(args.run), Path(args.out),
                          Path(args.store) if args.store else None)
    except AuditCopyError as exc:
        raise CliError(exc.code, str(exc)) from exc
    _emit(made)


def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

En `src/valor/cli.py`, sustituye:

````python
    s.set_defaults(func=cmd_interrogation, on_files=True, no_config=True)
    return p

````

por:

````python
    s.set_defaults(func=cmd_interrogation, on_files=True, no_config=True)
    s = sub.add_parser("audit-copy", help="copy the note, the run and its sources for the auditors")
    s.add_argument("note", help="the note, as check-note passed it")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.add_argument("--out", required=True, help="a new or empty folder for the copy")
    s.add_argument("--store", help="the database (valor.sqlite) to copy for the read-only commands")
    s.set_defaults(func=cmd_audit_copy, on_files=True, no_config=True)
    return p

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_audit_copy.py
.venv/bin/ruff check -q .
```

Esperado: `9 passed` (la tarea añade 9 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    if _sha(data) != entry.get("text_sha256"):'
new = '    if False:'
tests = ["tests/test_audit_copy.py"]
note = "a text changed since the run is copied"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    if out.exists() and (not out.is_dir() or any(out.iterdir())):'
new = '    if False:'
tests = ["tests/test_audit_copy.py"]
note = "the copy is made over somebody's folder"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    return {**entry, "text_path": str(target)}'
new = '    return dict(entry)'
tests = ["tests/test_audit_copy.py"]
note = "the copy reads the original texts"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    if out.resolve().is_relative_to(note.parent.resolve()):'
new = '    if False:'
tests = ["tests/test_audit_copy.py"]
note = "the copy goes inside the folder of the analysis"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    if original.get("note_sha256") != note_hash(text):'
new = '    if False:'
tests = ["tests/test_audit_copy.py"]
note = "a note edited after its check is copied"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    if original.get("ok") is True and not again.ok:'
new = '    if False:'
tests = ["tests/test_audit_copy.py"]
note = "a copy that no longer passes check-note"

[[mutation]]
task = "p4-10"
file = "src/valor/auditcopy.py"
old = '    except OSError as exc:'
new = '    except NotImplementedError as exc:'
tests = ["tests/test_audit_copy.py"]
note = "a stored text gone is an internal error"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-10
```

Esperado: 7 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 7, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/auditcopy.py src/valor/cli.py tests/test_audit_copy.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(audit-copy): the copy of the run the auditors work on, never the configuration" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 11: `valor pdf-pages` y el registro de la revisión visual

La revisión visual del PDF es de la skill: «The skill renders every page to PNG and looks at each one (and a contact sheet of all pages) … The review's findings and outcome are saved beside the report», y «The analysis is delivered only when all three pass». Esta tarea da a la skill las imágenes, hechas por el motor con PyMuPDF a una resolución fija (sin depender de las herramientas de la máquina), y define el registro que deja la revisión, que `check-delivery` lee.

Decisiones fuera de la spec:

1. **Un PNG por página a 110 ppp** (legible y ligero para mirar cuarenta) y una hoja de contactos de cuatro por fila. Solo de un PDF que escribió `render-pdf` (`not_a_report`), en una carpeta nueva o vacía (`pages_not_empty`).
2. **El registro (`<pdf>.review.json`, `valor-review/1`)** lleva el hash del PDF revisado, una entrada por página (`seen`, `defects`, cada defecto con `fixed_in` cuando se arregló) y si se miró la hoja de contactos; `ok` es cierto solo sin defectos abiertos. Una revisión es de una impresión: tras un arreglo se imprime, se comprueba y se revisa otra vez.
3. **`check_review` está aquí y no en `check-delivery`** para que la regla y el formato vivan juntos; la puerta de entrega la llama.

**Files:**
- Create: `src/valor/pdfpages.py`, `tests/test_pdf_pages.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: `pdfmap.is_valor_pdf`; `pdfreport.render_pdf` (en las pruebas); PyMuPDF.
- Produces: `valor.pdfpages`: `PAGE_DPI = 110`, `SHEET_COLUMNS`, `SHEET_DPI`, `REVIEW_FORMAT = "valor-review/1"`, `PagesError(code)`, `review_path(report)`, `render_pages(report, out, dpi=PAGE_DPI) -> dict`, `check_review(review, pdf, pages) -> list[(code, message)]`, `read_review(report)`. La orden `valor pdf-pages <pdf> --out DIR [--dpi N]`. Códigos de revisión: `review_missing`, `review_of_another_pdf`, `review_pages`, `review_contact_sheet`, `review_open_defects`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_pdf_pages.py`:

````python
"""``valor pdf-pages``: every page of the report as an image and a contact sheet, and the record of the
visual review that ``check-delivery`` reads (Task 11)."""

import hashlib
import json

import pymupdf
import pytest

from valor.cli import main
from valor.pdfpages import REVIEW_FORMAT, check_review, review_path
from valor.pdfreport import render_pdf

PNG = b"\x89PNG\r\n\x1a\n"


@pytest.fixture(scope="module")
def report(aapl_world, tmp_path_factory):
    run = aapl_world.run
    names = [n for n in run["order"] if n != "summary_figures"][:4]
    body = "\n\n".join(f"{run['tables'][n]}" for n in names)
    text = f"# Apple\n\n## Resumen\n\n{run['tables']['summary_figures']}\n\n## Informe\n\n{body}\n"
    path = tmp_path_factory.mktemp("pages") / "Apple (AAPL) 2026-10-22.pdf"
    path.write_bytes(render_pdf(text, run))
    return path


def pages_of(path):
    with pymupdf.open(path) as doc:
        return len(doc)


def test_every_page_becomes_a_png_and_there_is_a_contact_sheet(report, tmp_path, capsys):
    out = tmp_path / "pages"
    assert main(["pdf-pages", str(report), "--out", str(out)]) == 0
    made = json.loads(capsys.readouterr().out)
    count = pages_of(report)
    assert made["pages"] == count >= 3 and made["files"] == [f"page-{n:03d}.png" for n in range(1, count + 1)]
    assert all((out / name).read_bytes().startswith(PNG) for name in [*made["files"], "contact.png"])
    assert made["pdf_sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    assert made["review"] == str(review_path(report))
    first = pymupdf.Pixmap(str(out / "page-001.png"))  # A4 portrait at 110 dpi: 909 x 1286 pixels
    assert (abs(first.width - 909) <= 2, abs(first.height - 1286) <= 2) == (True, True)


def test_only_a_report_of_valor_into_an_empty_folder(report, tmp_path, capsys):
    other = tmp_path / "other.pdf"
    doc = pymupdf.open()
    doc.new_page()
    doc.save(other)
    assert main(["pdf-pages", str(other), "--out", str(tmp_path / "a")]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "not_a_report"
    busy = tmp_path / "busy"
    busy.mkdir()
    (busy / "x").write_text("x")
    assert main(["pdf-pages", str(report), "--out", str(busy)]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "pages_not_empty"
    assert main(["pdf-pages", str(report), "--out", str(tmp_path / "b"), "--dpi", "1000"]) == 1
    assert json.loads(capsys.readouterr().out)["error"] == "usage"


def review(pdf: bytes, count: int, **change):
    base = {"format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf).hexdigest(),
            "contact_sheet_seen": True, "ok": True,
            "pages": [{"page": n, "seen": True, "defects": []} for n in range(1, count + 1)]}
    return {**base, **change}


def test_a_review_of_every_page_with_its_defects_fixed_passes():
    pdf = b"%PDF a print"
    fixed = review(pdf, 3)
    fixed["pages"][1]["defects"] = [{"what": "columnas apretadas", "fixed_in": "stylesheet"}]
    assert check_review(fixed, pdf, 3) == []


@pytest.mark.parametrize("change, code", [
    ({"pdf_sha256": "0" * 64}, "review_of_another_pdf"),
    ({"pages": [{"page": 1, "seen": True}, {"page": 3, "seen": True}]}, "review_pages"),
    ({"pages": [{"page": n, "seen": n != 2} for n in (1, 2, 3)]}, "review_pages"),
    ({"contact_sheet_seen": False}, "review_contact_sheet"),
    ({"ok": False}, "review_open_defects"),
    ({"pages": [{"page": 1, "seen": True, "defects": [{"what": "solapado"}]},
                {"page": 2, "seen": True}, {"page": 3, "seen": True}]}, "review_open_defects"),
    ({"format": "notes"}, "review_missing"),
])
def test_a_review_that_skips_a_page_or_is_of_another_pdf_is_a_finding(change, code):
    pdf = b"%PDF a print"
    assert [c for c, _ in check_review(review(pdf, 3, **change), pdf, 3)] == [code]
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdf_pages.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.pdfpages'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/pdfpages.py`:

````python
"""``valor pdf-pages``: the pages of a printed report as images, for the visual review the skill does
(spec, "PDF report": «The skill renders every page to PNG and looks at each one (and a contact sheet of
all pages), checking what code cannot»), and the record that review leaves beside the report.

The images come from PyMuPDF at a fixed resolution, so they do not depend on the tools of the machine:
``page-001.png`` and on, and ``contact.png``, every page small on one sheet, four to a row. The
review record (``<report>.review.json``, ``valor-review/1``) says, for every page of the PDF, that it
was looked at and what was found; it holds the hash of the PDF it reviewed, so a review of an earlier
print does not count for a new one. ``check-delivery`` reads it (``check_review``).
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

PAGE_DPI = 110  # legible for a reader of the page, small enough to look at forty of them
SHEET_COLUMNS = 4
SHEET_DPI = 60
REVIEW_FORMAT = "valor-review/1"


class PagesError(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def review_path(report: Path) -> Path:
    return report.with_name(report.stem + ".review.json")


def render_pages(report: Path, out: Path, *, dpi: int = PAGE_DPI) -> dict[str, Any]:
    """One PNG per page and the contact sheet, in ``out`` (new or empty); what was written."""
    import pymupdf  # loaded only when a PDF is read

    from valor.pdfmap import is_valor_pdf

    if not is_valor_pdf(report):
        raise PagesError("not_a_report", f"{report} is not a report render-pdf wrote")
    if out.exists() and (not out.is_dir() or any(out.iterdir())):
        raise PagesError("pages_not_empty", f"{out} exists and is not an empty folder")
    if not 30 <= dpi <= 300:
        raise PagesError("usage", "--dpi goes from 30 to 300")
    out.mkdir(parents=True, exist_ok=True)
    data = report.read_bytes()
    files = []
    with pymupdf.open(stream=data, filetype="pdf") as doc:
        for number, page in enumerate(doc, start=1):
            target = out / f"page-{number:03d}.png"
            page.get_pixmap(dpi=dpi).save(target)
            files.append(target.name)
        width, height = 595, 842  # every page drawn in an A4 portrait cell, landscape ones scaled in
        rows = -(-len(doc) // SHEET_COLUMNS)
        with pymupdf.open() as sheet:
            canvas = sheet.new_page(width=width * SHEET_COLUMNS / 2, height=height * rows / 2)
            for i in range(len(doc)):
                x, y = (i % SHEET_COLUMNS) * width / 2, (i // SHEET_COLUMNS) * height / 2
                cell = pymupdf.Rect(x + 4, y + 4, x + width / 2 - 4, y + height / 2 - 4)
                canvas.show_pdf_page(cell, doc, i)
            canvas.get_pixmap(dpi=SHEET_DPI).save(out / "contact.png")
        pages = len(doc)
    return {"pdf": str(report), "pdf_sha256": hashlib.sha256(data).hexdigest(), "pages": pages,
            "files": files, "contact": "contact.png", "folder": str(out), "dpi": dpi,
            "review": str(review_path(report))}


def check_review(review: Any, pdf: bytes, pages: int) -> list[tuple[str, str]]:
    """``(code, message)`` for each thing wrong with the review of a PDF of ``pages`` pages: it is of
    another PDF, a page was not looked at, the contact sheet was not, or a defect is still open."""
    if not isinstance(review, dict) or review.get("format") != REVIEW_FORMAT:
        return [("review_missing", f"the visual review is not a record of format {REVIEW_FORMAT}")]
    out = []
    if review.get("pdf_sha256") != hashlib.sha256(pdf).hexdigest():
        out.append(("review_of_another_pdf", "the review is of another print of the report: look at "
                                             "the pages of this one"))
    seen = [p.get("page") for p in review.get("pages", []) if isinstance(p, dict) and p.get("seen") is True]
    if sorted(seen) != list(range(1, pages + 1)):
        missing = sorted(set(range(1, pages + 1)) - set(seen))
        out.append(("review_pages", f"every page is looked at once: {pages} pages, missing {missing[:10]}"))
    if review.get("contact_sheet_seen") is not True:
        out.append(("review_contact_sheet", "the contact sheet of all the pages is looked at too"))
    open_defects = [d for p in review.get("pages", []) if isinstance(p, dict)
                    for d in p.get("defects", []) if isinstance(d, dict) and not d.get("fixed_in")]
    if open_defects or review.get("ok") is not True:
        out.append(("review_open_defects", "the review ends with every defect fixed in the stylesheet or "
                                           "the layout of a table (never in the figures) and ok: true"))
    return out


def read_review(report: Path) -> Any:
    try:
        return json.loads(review_path(report).read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
````

En `src/valor/cli.py`, sustituye:

````python
from valor.pdfmap import is_valor_pdf, read_page_map

````

por:

````python
from valor.pdfmap import is_valor_pdf, read_page_map
from valor.pdfpages import PAGE_DPI, PagesError, render_pages

````

En `src/valor/cli.py`, sustituye:

````python
def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

por:

````python
def cmd_pdf_pages(config: Config | None, args: argparse.Namespace) -> None:
    """The pages of the report as PNG files and a contact sheet, for the visual review."""
    try:
        _emit(render_pages(Path(args.report), Path(args.out), dpi=args.dpi))
    except PagesError as exc:
        raise CliError(exc.code, str(exc)) from exc


def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

En `src/valor/cli.py`, sustituye:

````python
    s.set_defaults(func=cmd_audit_copy, on_files=True, no_config=True)
    return p

````

por:

````python
    s.set_defaults(func=cmd_audit_copy, on_files=True, no_config=True)
    s = sub.add_parser("pdf-pages", help="the pages of the report as PNG files, for the visual review")
    s.add_argument("report", help="the PDF written by render-pdf")
    s.add_argument("--out", required=True, help="a new or empty folder for the images")
    s.add_argument("--dpi", type=int, default=PAGE_DPI, help=f"resolution (default {PAGE_DPI})")
    s.set_defaults(func=cmd_pdf_pages, on_files=True, no_config=True)
    return p

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_pdf_pages.py
.venv/bin/ruff check -q .
```

Esperado: `10 passed` (la tarea añade 4 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-11"
file = "src/valor/pdfpages.py"
old = '    if sorted(seen) != list(range(1, pages + 1)):'
new = '    if False:'
tests = ["tests/test_pdf_pages.py"]
note = "a review that skips a page passes"

[[mutation]]
task = "p4-11"
file = "src/valor/pdfpages.py"
old = '    if review.get("pdf_sha256") != hashlib.sha256(pdf).hexdigest():'
new = '    if False:'
tests = ["tests/test_pdf_pages.py"]
note = "a review of another print passes"

[[mutation]]
task = "p4-11"
file = "src/valor/pdfpages.py"
old = 'for d in p.get("defects", []) if isinstance(d, dict) and not d.get("fixed_in")]'
new = 'for d in p.get("defects", []) if False]'
tests = ["tests/test_pdf_pages.py"]
note = "an open defect passes"

[[mutation]]
task = "p4-11"
file = "src/valor/pdfpages.py"
old = '    if not is_valor_pdf(report):'
new = '    if False:'
tests = ["tests/test_pdf_pages.py"]
note = "pages of any PDF are rendered"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-11
```

Esperado: 4 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 4, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/pdfpages.py src/valor/cli.py tests/test_pdf_pages.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(pdf-pages): the pages of the report as images, and the record of the visual review" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 12: `valor check-delivery`: la plantilla completa y la puerta de entrega

El paso 10 de la spec: «The analysis is delivered only when all three pass», y antes, la nota es final «only when check-note passes on the note as it stands after the interrogation». Cada comprobación ya existe por separado; ninguna dice si están todas, de esta nota y de esta corrida, ni si la nota sigue la plantilla. Esta orden lo lee todo y dice qué falta, por `code`. No sustituye a ninguna comprobación ni repite ninguna.

Decisiones fuera de la spec:

1. **La plantilla:** las doce secciones (`template.SECTIONS`) en su orden; las tablas que exige si la corrida las tiene (`summary_figures`, `overrides`, `unknowns`, `sources`) y siempre la del interrogatorio; un marcador de cada juicio obligatorio (las cinco fuentes de foso, el foso y su confianza, Lynch, los quince puntos de Fisher, los cinco aspectos de la dirección, la propiedad y las cuatro virtudes; «no_lo_se» vale); ningún hueco `<<…>>`; ninguna tabla escrita a mano (`hand_table`, del Plan 3: «la skill no las escribe»); ninguna URL desnuda (`bare_url`, del Plan 3: sus cifras no se comprueban y una larga se sale del margen); la línea «Sin precio objetivo ni veredicto: la decisión es tuya» en el resumen; y cada informe que reexpresa una cifra de la corrida citado en la nota (`restatement_not_cited`: la «cited restatement note» de la spec).
2. **La cadena:** `check.json` de esta nota y esta corrida con `ok: true`; ninguna URL externa sin instantánea (`external_without_tier`: sin ella no hay nivel, lo que el Plan 3 dejó a este); la sección 11 escrita desde el registro tal como está; el PDF de esta nota; su `pdfcheck.json` con `ok: true` y el hash de ese PDF; la revisión visual de todas sus páginas; y el nombre `<Empresa> (<TICKER>) <AAAA-MM-DD>.md` con el ticker de la corrida.
3. **Sin PDF, se para ahí** (`pdf_missing`) con lo que haya encontrado antes: lo de después no tiene sentido sin él. La salida es 1 con `not_deliverable` y la lista; `ok: true` con 0.
4. **Cada eslabón tiene una prueba que lo ve rechazar y una fila de mutación:** sin `check.json` o con `ok: false` (`note_not_checked`), una URL externa sin instantánea (`external_without_tier`), un `pdfcheck.json` con `ok: false` o con el hash de otro PDF (`pdf_not_checked`).

**Files:**
- Create: `src/valor/delivery.py`, `tests/delivery_support.py`, `tests/test_check_delivery.py`
- Modify: `src/valor/cli.py`, `tools/mutations.toml`

**Interfaces:**
- Consumes: Tasks 4 (`judgements`), 9 (`template`, `interrogation.record_path`), 11 (`pdfpages`); `citations.CITA`, `split_cita`; `notecheck.note_hash`; `pdfmap.is_valor_pdf`, `note_hash_of`; `runfile.check_path`, `judgements_of`, `sha256_file`; `tablesyntax.table_blocks`; `report.table_base`.
- Produces: `valor.delivery`: `FORMAT = "valor-delivery/1"`, `NO_VERDICT`, `PLACEHOLDER = "<<"`, `TEMPLATE_TABLES`, `REQUIRED_JUDGEMENTS`, `Delivery`, `check_template(text, run, result)`, `check_delivery(note, run_path, run) -> Delivery`. La orden `valor check-delivery <nota> <corrida>` (`not_deliverable`). En las pruebas, `delivery_support.complete(world, folder, capsys) -> Analysis(note, run, pdf)`: un análisis completo hecho a mano, que la Task 13 reutiliza.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/delivery_support.py`:

````python
"""A complete analysis of Apple on the frozen data, every step of the skill done by hand: the note with
the twelve sections of the template, its judgements, section 11 from a record, the PDF, its check and the
review of every page. ``check-delivery`` passes on it; each test breaks one thing."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

from interrogation_support import record
from run_support import World

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS
from valor.interrogation import audited_path, record_path
from valor.pdfpages import REVIEW_FORMAT, review_path

FILING = "0000320193-23-000106"
ENV = {"VALOR_OFFLINE": "1"}


def judgements() -> str:
    """One marker of each judgement the template asks for, with the filing (tier A) as its source."""
    lines = []
    for key in REQUIRED_JUDGEMENTS:
        if key == "lynch":
            lines.append("Con ventas de {{valor:line.revenue:2023}}, es una estable. "
                         "[juicio: lynch=stalwart]")
        elif key == "foso.confianza":
            lines.append("[juicio: foso.confianza=media]")
        else:
            lines.append(f"Sin evidencia bastante. [juicio: {key}=no_lo_se]")
    return "\n\n".join(lines)


def note_text() -> str:
    return f"""# Apple (AAPL)

## Resumen

{{{{valor-table:summary_figures}}}}

Las ventas de 2023 fueron {{{{valor:line.revenue:2023}}}}. Apple tiene un foso amplio por su marca.

{NO_VERDICT}.

## 1. Ficha

Datos de la SEC.

## 2. Clasificación de Lynch

{judgements()}

## 3. Contabilidad a 10 años

Las cuentas, del motor.

## 4. Métricas a 10 años

Las métricas, del motor.

## 5. Graham

Los criterios, del motor.

## 6. Fosos (Dorsey)

Las fuentes del foso, arriba.

## 7. Calidad (Buffett, Munger, Fisher)

La dirección, arriba.

## 8. Competencia

Sin pares en este ejemplo.

## 9. Señales de alerta contables

Ninguna que el motor vea.

## 10. Lo que no sé

{{{{valor-table:unknowns}}}}

La cuota de mercado en servicios no la sé.

## 11. Interrogatorio

{{{{valor-table:sources}}}}
"""


@dataclass
class Analysis:
    note: Path
    run: Path
    pdf: Path


def run_ok(*argv: str) -> None:
    assert main(list(argv), env=ENV) == 0, argv


def complete(world: World, folder: Path, capsys) -> Analysis:
    """Every step, in the skill's order."""
    run = world.copy_to(folder)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []  # the frozen cache keeps only the last 10-K: nothing to cite
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text(note_text(), encoding="utf-8")
    run_ok("render-note", str(note), str(run))
    run_ok("check-note", str(note), str(run))
    audited = note.read_text(encoding="utf-8")
    audited_path(note).write_text(audited, encoding="utf-8")
    record_path(note).write_text(json.dumps(record(audited)), encoding="utf-8")
    run_ok("interrogation", str(note), str(run))
    note.write_text(audited + "\n{{valor-table:interrogation}}\n", encoding="utf-8")
    run_ok("render-note", str(note), str(run))
    run_ok("check-note", str(note), str(run))
    run_ok("render-pdf", str(note), str(run))
    pdf = note.with_suffix(".pdf")
    run_ok("check-pdf", str(pdf), str(run))
    capsys.readouterr()
    pages = json.loads(pdf.with_name(pdf.stem + ".pdfcheck.json").read_text(encoding="utf-8"))["pages"]
    review_path(pdf).write_text(json.dumps({
        "format": REVIEW_FORMAT, "pdf_sha256": hashlib.sha256(pdf.read_bytes()).hexdigest(),
        "contact_sheet_seen": True, "ok": True,
        "pages": [{"page": n, "seen": True, "defects": []} for n in range(1, pages + 1)]}), encoding="utf-8")
    return Analysis(note, run, pdf)
````

Fichero `tests/test_check_delivery.py`:

````python
"""``valor check-delivery``: an analysis is delivered only when every step of the skill has left what it
must, for this note and this run (Task 12). Each seeded gap is seen to block."""

import json

import pytest
from delivery_support import FILING, complete

from valor.cli import main
from valor.delivery import Delivery, check_template
from valor.pdfpages import review_path


@pytest.fixture(scope="module")
def analysis(aapl_world, tmp_path_factory):
    class Quiet:  # a module fixture has no capsys: what the commands print is not read here
        def readouterr(self):
            return None
    return complete(aapl_world, tmp_path_factory.mktemp("delivery"), Quiet())


def deliver(note, run, capsys):
    capsys.readouterr()
    code = main(["check-delivery", str(note), str(run)])
    return code, json.loads(capsys.readouterr().out)


def codes(note, run, capsys):
    code, out = deliver(note, run, capsys)
    return [] if code == 0 else [f["code"] for f in out["findings"]]


def test_a_complete_analysis_can_be_delivered(analysis, capsys):
    code, out = deliver(analysis.note, analysis.run, capsys)
    assert code == 0 and out["ok"] is True and out["format"] == "valor-delivery/1"


def template_codes(text, run):
    result = Delivery()
    check_template(text, run, result)
    return [f["code"] for f in result.findings]


@pytest.mark.parametrize("old, new, code", [
    ("## 8. Competencia", "## 8. Rivales", "section_missing"),
    ("[juicio: fisher.p07=no_lo_se]", "", "judgement_missing"),
    ("Datos de la SEC.", "<<escribir la ficha>>", "template_placeholder"),
    ("Datos de la SEC.", "| a | b |\n|---|---|\n| c | d |", "hand_table"),
    ("Datos de la SEC.", "Ver https://example.com/ventas-394328", "bare_url"),
    ("Sin precio objetivo ni veredicto: la decisión es tuya", "La decisión es tuya",
     "no_verdict_line_missing"),
])
def test_a_note_that_departs_from_the_template_is_not_deliverable(analysis, old, new, code):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    assert template_codes(text, run) == []
    assert old in text
    assert code in template_codes(text.replace(old, new, 1), run)


def test_a_link_and_an_external_marker_are_not_bare_urls(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    linked = text.replace("Datos de la SEC.", "Datos de la [SEC](https://www.sec.gov/edgar).")
    assert template_codes(linked, run) == []


def test_sections_out_of_order_and_a_table_left_out_are_findings(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    swapped = (text.replace("## 5. Graham", "## 5. X").replace("## 4. Métricas a 10 años", "## 5. Graham")
               .replace("## 5. X", "## 4. Métricas a 10 años"))
    assert "section_order" in template_codes(swapped, run)
    start = text.index("<!-- valor-table:sources -->")
    end = text.index("<!-- /valor-table:sources -->") + len("<!-- /valor-table:sources -->")
    assert "table_missing" in template_codes(text[:start] + text[end:], run)


def test_a_restating_filing_the_note_does_not_cite_is_a_finding(analysis):
    text = analysis.note.read_text(encoding="utf-8")
    run = json.loads(analysis.run.read_text(encoding="utf-8"))
    run["judgements"]["restatements"] = [{"line_item": "cfo", "fiscal_year": 2021, "original_document": "x",
                                          "restated_in": FILING}]
    assert template_codes(text, run) == ["restatement_not_cited"]


def test_a_note_edited_after_its_check_or_a_pdf_of_another_note_is_not_deliverable(analysis, tmp_path,
                                                                                   capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    note.write_text(note.read_text(encoding="utf-8").replace("Datos de la SEC.", "Datos de la SEC, leídos."),
                    encoding="utf-8")
    assert {"note_changed_since_check", "pdf_of_another_note"} <= set(codes(note, run, capsys))


def test_a_review_that_skips_a_page_or_is_of_another_pdf_blocks_delivery(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    pdf = tmp_path / analysis.pdf.name
    review = json.loads(review_path(pdf).read_text(encoding="utf-8"))
    review["pages"] = review["pages"][:-1]
    review_path(pdf).write_text(json.dumps(review), encoding="utf-8")
    assert codes(note, run, capsys) == ["review_pages"]
    review_path(pdf).unlink()
    assert codes(note, run, capsys) == ["review_missing"]


def test_without_section_eleven_or_the_pdf_it_says_what_is_missing(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    (tmp_path / analysis.pdf.name).unlink()
    assert codes(note, run, capsys) == ["pdf_missing"]
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["tables"] = {n: b for n, b in saved["tables"].items() if not n.startswith("interrogation")}
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    found = codes(note, run, capsys)
    assert "interrogation_not_written" in found and "run_changed_since_check" in found


def test_a_record_changed_after_section_eleven_was_written_is_a_finding(analysis, tmp_path, capsys):
    import shutil

    from valor.interrogation import record_path

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    note, run = tmp_path / analysis.note.name, tmp_path / analysis.run.name
    record_path(note).write_text(record_path(note).read_text(encoding="utf-8") + " ", encoding="utf-8")
    assert codes(note, run, capsys) == ["interrogation_changed"]


def test_the_name_of_the_note_is_company_ticker_and_date(analysis, tmp_path, capsys):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name.replace(" (AAPL) ", " "))
    note = tmp_path / analysis.note.name.replace(" (AAPL) ", " ")
    run = tmp_path / analysis.run.name.replace(" (AAPL) ", " ")
    assert "file_name" in codes(note, run, capsys)


def copied(analysis, tmp_path):
    import shutil

    for path in analysis.note.parent.iterdir():
        shutil.copy(path, tmp_path / path.name)
    return tmp_path / analysis.note.name, tmp_path / analysis.run.name, tmp_path / analysis.pdf.name


def test_without_a_passing_check_of_the_note_it_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, _ = copied(analysis, tmp_path)
    check = run.with_name(run.stem + ".check.json")
    failed = {**json.loads(check.read_text(encoding="utf-8")), "ok": False}
    check.write_text(json.dumps(failed), encoding="utf-8")
    assert codes(note, run, capsys)[:1] == ["note_not_checked"]
    check.unlink()
    assert codes(note, run, capsys)[:1] == ["note_not_checked"]


def test_an_external_figure_without_a_stored_source_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, _ = copied(analysis, tmp_path)
    saved = run.with_name(run.stem + ".check.json")
    check = json.loads(saved.read_text(encoding="utf-8"))
    check["external_unregistered"] = ["https://example.com/cuota"]
    saved.write_text(json.dumps(check), encoding="utf-8")
    assert codes(note, run, capsys) == ["external_without_tier"]


def test_a_pdf_whose_check_failed_or_is_of_another_print_is_not_deliverable(analysis, tmp_path, capsys):
    note, run, pdf = copied(analysis, tmp_path)
    saved = pdf.with_name(pdf.stem + ".pdfcheck.json")
    verdict = json.loads(saved.read_text(encoding="utf-8"))
    for change in ({"ok": False}, {"pdf_sha256": "0" * 64}):
        saved.write_text(json.dumps({**verdict, **change}), encoding="utf-8")
        assert codes(note, run, capsys) == ["pdf_not_checked"], change
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_check_delivery.py
```

Esperado: `1 error`; el primer error: `ModuleNotFoundError: No module named 'valor.delivery'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `src/valor/delivery.py`:

````python
"""``valor check-delivery``: whether an analysis can be delivered (spec, "The skill", steps 7 to 10, and
"Report template"). It checks nothing a check already checks; it reads what each step left and says what
is missing, by ``code``: the twelve sections of the template in order, the tables the template needs, the
judgements it needs, no hole of the template left, no table typed by hand, no bare URL, the line «Sin
precio objetivo ni veredicto: la decisión es tuya», each restating filing cited, each external figure
with a stored source (else it has no tier), and then the chain of the delivery: ``check.json`` of this
note and this run, the interrogation written into the run from the record beside the note, the PDF of
this note, its ``pdfcheck.json`` and the visual review of every one of its pages. Read only: the store,
the configuration and the network are never touched.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from valor.citations import CITA, split_cita
from valor.interrogation import record_path
from valor.judgements import FISHER_POINTS, MANAGEMENT, MARKER, MOAT_SOURCES, VIRTUES, parse
from valor.notecheck import note_hash
from valor.pdfpages import check_review, read_review
from valor.report import table_base
from valor.runfile import check_path, judgements_of, sha256_file
from valor.tablesyntax import table_blocks
from valor.template import SECTIONS, sections

FORMAT = "valor-delivery/1"
NO_VERDICT = "Sin precio objetivo ni veredicto: la decisión es tuya"
PLACEHOLDER = "<<"  # how the template marks what the skill has to write
# The tables the note carries whenever the run has them (the interrogation, always).
TEMPLATE_TABLES = ("summary_figures", "overrides", "unknowns", "sources")
# The judgements the template asks for, each with its marker (``judgements.KEYS``).
REQUIRED_JUDGEMENTS = (*(f"foso.{s}" for s in MOAT_SOURCES), "foso", "foso.confianza", "lynch",
                       *(f"fisher.{p}" for p in FISHER_POINTS), *(f"direccion.{m}" for m in MANAGEMENT),
                       "propiedad", *(f"virtud.{v}" for v in VIRTUES))
NAME = re.compile(r".+ \((?P<ticker>[A-Z0-9.\-]{1,10})\) (?P<date>\d{4}-\d{2}-\d{2})")
URL = re.compile(r"https?://[^\s)\]>]+")
LINK_TARGET = re.compile(r"\]\(\s*$")  # what stands right before the address of a link: ``[text](``


@dataclass
class Delivery:
    findings: list[dict[str, str]] = field(default_factory=list)

    def add(self, code: str, message: str) -> None:
        self.findings.append({"code": code, "message": message})

    @property
    def ok(self) -> bool:
        return not self.findings


def _outside_tables(text: str) -> str:
    """The note with every engine table blanked (lines kept), so a check of the prose skips them."""
    out = list(text)
    for start, end, _ in table_blocks(text):
        for i in range(start, end):
            if out[i] != "\n":
                out[i] = " "
    return "".join(out)


def check_template(text: str, run: dict[str, Any], result: Delivery) -> None:
    found = [s.title for s in sections(text)]
    wanted = [s for s in SECTIONS if s in found]
    for title in SECTIONS:
        if title not in found:
            result.add("section_missing", f"the note has no section «{title}» (## N. Title)")
    if [t for t in found if t in SECTIONS] != wanted:
        result.add("section_order", "the sections of the template go in its order, 0 «Resumen» to 11 "
                                    "«Interrogatorio»")
    pasted = {table_base(name) for _, _, name in table_blocks(text)}
    bases = {table_base(name) for name in run.get("tables", {})}
    for name in TEMPLATE_TABLES:
        if name in bases and name not in pasted:
            result.add("table_missing", f"the note does not carry the table {name} of the run")
    if "interrogation" not in bases:
        result.add("interrogation_not_written", "the run has no section 11: run `valor interrogation` "
                                                "on the record of the interrogation")
    elif "interrogation" not in pasted:
        result.add("table_missing", "the note does not carry the table interrogation of the run")
    prose = _outside_tables(text)
    keys = {m.key for m in (parse(x[1], x.start(), x.end()) for x in MARKER.finditer(prose))
            if not isinstance(m, str)}
    for key in REQUIRED_JUDGEMENTS:
        if key not in keys:
            result.add("judgement_missing", f"the template asks for the judgement {key} "
                                            f"([juicio: {key}=...], «no_lo_se» when there is no evidence)")
    if PLACEHOLDER in prose:
        line = prose[:prose.index(PLACEHOLDER)].count("\n") + 1
        result.add("template_placeholder", f"line {line}: a hole of the template is still there (<<...>>)")
    for number, line in enumerate(prose.split("\n"), start=1):
        if line.lstrip().startswith("|"):
            result.add("hand_table", f"line {number}: a table typed by hand; the tables are the engine's "
                                     "({{valor-table:<name>}})")
            break
    for m in URL.finditer(prose):
        before = prose[max(0, m.start() - 30):m.start()]
        if not (LINK_TARGET.search(before) or "[externa, no verificada:" in before or before.endswith("<")):
            line = prose[:m.start()].count("\n") + 1
            result.add("bare_url", f"line {line}: a bare URL; write it as a link [texto](URL): its digits "
                                   "are not checked and a long one runs off the page")
    summary = next((s for s in sections(text) if s.title == SECTIONS[0]), None)
    if summary is None or NO_VERDICT not in summary.body(text):
        result.add("no_verdict_line_missing", f"the summary ends with «{NO_VERDICT}»")
    cited = {split_cita(m[1])[0] for m in CITA.finditer(text)}
    restating = {r["restated_in"] for r in judgements_of(run)["restatements"] if r.get("restated_in")}
    for restated in sorted(restating - cited):
        result.add("restatement_not_cited", f"{restated} restated figures of the run: cite the note of it "
                                            "that explains the restatement ([cita: <id>, <place>])")


def _json(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None


def check_delivery(note: Path, run_path: Path, run: dict[str, Any]) -> Delivery:
    """Everything a delivered analysis needs, from what the steps left beside the note."""
    from valor.pdfmap import is_valor_pdf, note_hash_of

    result = Delivery()
    text = note.read_bytes().decode("utf-8").replace("\r\n", "\n")
    check_template(text, run, result)
    name = NAME.fullmatch(note.stem if note.suffix.lower() == ".md" else note.name)
    if name is None or name["ticker"] != run.get("ticker"):
        result.add("file_name", f"the note is named «<Company> ({run.get('ticker')}) <YYYY-MM-DD>.md»")
    checked = _json(check_path(run_path))
    if not isinstance(checked, dict) or checked.get("ok") is not True:
        result.add("note_not_checked", "check-note has not passed on this run")
    else:
        if checked.get("note_sha256") != note_hash(text):
            result.add("note_changed_since_check", "the note is not the one check-note passed")
        if checked.get("run_sha256") != sha256_file(run_path):
            result.add("run_changed_since_check", "the run is not the one check-note checked the note "
                                                  "against")
        if checked.get("external_unregistered"):
            first = checked["external_unregistered"][0]
            result.add("external_without_tier", "an external figure cites a URL no snapshot of the run "
                       f"holds, so it has no tier: {first} (`valor snapshot` it)")
    written = run.get("interrogation") or {}
    record = record_path(note)
    if written and (not record.is_file() or written.get("record_sha256") != sha256_file(record)):
        result.add("interrogation_changed", "section 11 of the run was not written from the record beside "
                                            "the note as it is: run `valor interrogation` again")
    pdf = note.with_suffix(".pdf") if note.suffix.lower() == ".md" else note.with_name(note.name + ".pdf")
    if not is_valor_pdf(pdf):
        result.add("pdf_missing", f"{pdf.name} is not there: run render-pdf")
        return result
    import pymupdf

    with pymupdf.open(pdf) as doc:
        printed_from = note_hash_of((doc.metadata or {}).get("keywords"))
    if printed_from != note_hash(text):
        result.add("pdf_of_another_note", "the PDF was printed from another version of the note")
    data = pdf.read_bytes()
    verdict = _json(pdf.with_name(pdf.stem + ".pdfcheck.json"))
    if not isinstance(verdict, dict) or verdict.get("ok") is not True \
            or verdict.get("pdf_sha256") != hashlib.sha256(data).hexdigest():
        result.add("pdf_not_checked", "check-pdf has not passed on this PDF")
        return result
    for code, message in check_review(read_review(pdf), data, int(verdict.get("pages") or 0)):
        result.add(code, message)
    return result
````

En `src/valor/cli.py`, sustituye:

````python
from valor.config import Config, ConfigError, load_config, require_user_agent

````

por:

````python
from valor.config import Config, ConfigError, load_config, require_user_agent
from valor.delivery import FORMAT as DELIVERY_FORMAT
from valor.delivery import check_delivery

````

En `src/valor/cli.py`, sustituye:

````python
def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

por:

````python
def cmd_check_delivery(config: Config | None, args: argparse.Namespace) -> None:
    """Whether the analysis can be delivered: what each step left, read back; every gap by code."""
    note, run_path = Path(args.note), Path(args.run)
    result = check_delivery(note, run_path, load_run(run_path))
    if not result.ok:
        raise CliError("not_deliverable", f"{len(result.findings)} thing(s) missing before delivery; the "
                       f"first: {result.findings[0]['message']}", findings=result.findings)
    _emit({"format": DELIVERY_FORMAT, "ok": True, "note": str(note), "run": str(run_path)})


def cmd_interrogation(config: Config | None, args: argparse.Namespace) -> None:
````

En `src/valor/cli.py`, sustituye:

````python
    s.set_defaults(func=cmd_pdf_pages, on_files=True, no_config=True)
    return p

````

por:

````python
    s.set_defaults(func=cmd_pdf_pages, on_files=True, no_config=True)
    s = sub.add_parser("check-delivery", help="whether the analysis can be delivered: every step, read back")
    s.add_argument("note", help="the final note")
    s.add_argument("run", help="the run file written by `report-tables --run`")
    s.set_defaults(func=cmd_check_delivery, on_files=True, no_config=True)
    return p

````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_check_delivery.py
.venv/bin/ruff check -q .
```

Esperado: `18 passed` (la tarea añade 13 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '        if line.lstrip().startswith("|"):'
new = '        if False:'
tests = ["tests/test_check_delivery.py"]
note = "a table typed by hand is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '        if not (LINK_TARGET.search(before)'
new = '        if False and not (LINK_TARGET.search(before)'
tests = ["tests/test_check_delivery.py"]
note = "a bare URL is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '        if key not in keys:'
new = '        if False:'
tests = ["tests/test_check_delivery.py"]
note = "a judgement the template asks for may be left out"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    if summary is None or NO_VERDICT not in summary.body(text):'
new = '    if summary is None:'
tests = ["tests/test_check_delivery.py"]
note = "the summary without the line of no verdict"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    for restated in sorted(restating - cited):'
new = '    for restated in sorted(set()):'
tests = ["tests/test_check_delivery.py"]
note = "a restating filing need not be cited"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    for code, message in check_review(read_review(pdf), data, int(verdict.get("pages") or 0)):'
new = '    for code, message in []:'
tests = ["tests/test_check_delivery.py"]
note = "delivered without the visual review"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    if printed_from != note_hash(text):'
new = '    if False:'
tests = ["tests/test_check_delivery.py"]
note = "a PDF of another note is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    if written and (not record.is_file() or written.get("record_sha256") != sha256_file(record)):'
new = '    if False:'
tests = ["tests/test_check_delivery.py"]
note = "section 11 of an earlier record is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '        if checked.get("external_unregistered"):'
new = '        if False:'
tests = ["tests/test_check_delivery.py"]
note = "an external figure without a stored source is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    if not isinstance(verdict, dict) or verdict.get("ok") is not True \'
new = '    if not isinstance(verdict, dict) \'
tests = ["tests/test_check_delivery.py"]
note = "a PDF check-pdf failed on is delivered"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '            or verdict.get("pdf_sha256") != hashlib.sha256(data).hexdigest():'
new = '            or False:'
tests = ["tests/test_check_delivery.py"]
note = "the check of another PDF counts"

[[mutation]]
task = "p4-12"
file = "src/valor/delivery.py"
old = '    if not isinstance(checked, dict) or checked.get("ok") is not True:'
new = '    if not isinstance(checked, dict):'
tests = ["tests/test_check_delivery.py"]
note = "a note check-note failed on is delivered"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-12
```

Esperado: 12 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 12, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add src/valor/delivery.py src/valor/cli.py tests/delivery_support.py tests/test_check_delivery.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(check-delivery): the template complete and the gate of delivery" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 13: El plugin: manifiestos, `SKILL.md` y el contrato con el motor

«Shipped in the repo as a Claude Code plugin (like `expert-witness`) and installed with user scope.» Esta tarea crea el plugin (un marketplace local en la raíz del repositorio con un plugin en `plugin/`), la skill con los diez pasos de la spec tal como los ejecutan las órdenes reales, y su contrato con el motor: un fichero con cada orden, opción, campo de JSON y código que la skill usa, que una prueba compara con la CLI real. Es lo que hace determinista la parte de la skill que se puede hacer determinista: que nombre solo lo que existe.

Decisiones fuera de la spec:

1. **Forma del plugin:** `.claude-plugin/marketplace.json` en la raíz (nombre `value-analyst`, `source: ./plugin`) y `plugin/.claude-plugin/plugin.json`; la skill en `plugin/skills/value-analyst/` y los agentes en `plugin/agents/` (Task 15). Se instala con `claude plugin marketplace add <repositorio>` y `claude plugin install value-analyst@value-analyst --scope user`; que funcione así en la versión de Claude Code de Josemi se comprueba en la Task 18 (aquí no hay Claude Code).
2. **`SKILL.md` es corto y explícito:** las reglas que nunca se rompen, dónde va cada fichero (la carpeta de trabajo fuera de la bóveda; la bóveda solo al entregar) y los diez pasos con sus órdenes, los campos que se leen y los códigos por los que se ramifica. El detalle vive en las guías (`references/`) que cargan las Tasks 14 y 15.
3. **El contrato (`contract.toml`)** lista por orden sus `options`, los campos que se leen (`reads`, rutas con punto; una lista se lee por su primer elemento) y sus `errors`, y aparte los códigos de hallazgo por orden (`findings`). La prueba comprueba cuatro cosas: que cada orden y opción existen en `build_parser()`; que cada `valor <orden>` y cada `--opción` escritos en un fichero de la skill (en código, en línea o sangrado) están en el contrato; que cada campo está en la respuesta real de esa orden sobre el Apple congelado (cada orden se ejecuta, sin red; un éxito y, para `check-note`, también un fallo); y que cada código está definido como literal en el código fuente. `accounts --table` (texto para personas) y `fx` (el BCE, red) se comprueban en el código fuente.
4. **La prueba también va en el otro sentido:** recorre la prosa de cada fichero de la skill, toma lo que va entre comillas invertidas con forma de campo (`a.b`, `a[].b`) o de código (`snake_case`), y exige que esté en el contrato (`reads`, `optional_reads`, `errors`, `findings`) o en su `[vocabulary]` (los campos del registro y de la corrida, y los nombres del motor que las guías citan, cada uno comprobado contra el fuente). Las órdenes que dan un error con lista (`render-note`, `check-note`, `interrogation`) se ejecutan también fallando, y se lee el campo de la lista (`issues`, `findings`, `problems`).
5. **`valor` tiene que estar en el `PATH`** de la sesión de Claude Code (el paso 0 de `SKILL.md` lo comprueba con `valor status`), y **la ruta de la bóveda se pregunta a Josemi una vez por sesión** y no se guarda en ningún fichero del repositorio ni de la skill.
6. **La carpeta de trabajo es `~/.local/share/valor/runs/<TICKER> <fecha>/`**, junto a los datos del motor y fuera de la bóveda: los auditores no pueden llegar a la bóveda ni por error; al entregar, la skill copia la nota, el PDF y sus JSON a `Inversión/Análisis/`.

**Files:**
- Create: `.claude-plugin/marketplace.json`, `plugin/.claude-plugin/plugin.json`, `plugin/skills/value-analyst/SKILL.md`, `plugin/skills/value-analyst/contract.toml`, `tests/test_skill_contract.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: Todas las órdenes de las Tasks 1 a 12 y de los Planes 1 a 3; `cli.build_parser`, `main`; `delivery_support.complete` (Task 12); `test_basis_reading.ADOPTION`, `POLICY`, `QUOTE` (Task 3); `test_citation_cli.PAGE`; `run_support.APPLE`, `NOW`.
- Produces: El plugin y la skill; `contract.toml` (lo amplían las Tasks 14 y 15 si nombran órdenes nuevas: no lo hacen).

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_skill_contract.py`:

````python
"""The skill relies only on what the engine has: every command, option, JSON field and code the files of
the skill name is in ``contract.toml``, and every entry of the contract is in the real command line, in
the real answers on the frozen data of Apple and in the codes the source defines (Task 13)."""

from __future__ import annotations

import contextlib
import hashlib
import io
import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest
from delivery_support import FILING, complete
from run_support import APPLE, NOW
from test_basis_reading import ADOPTION, POLICY, QUOTE
from test_citation_cli import PAGE

import valor.quote as market
from valor.cli import build_parser, main
from valor.http import seed_cache
from valor.store import Document, Store

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = ROOT / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
CONTRACT = tomllib.loads((SKILL / "contract.toml").read_text(encoding="utf-8"))
CODE_SPAN = re.compile(r"`([^`]+)`|^ {4,}(valor [^\n]+)$", re.M)  # inline code, or an indented code line
COMMAND = re.compile(r"(?:^|\s)valor ([a-z][a-z-]*)")
OPTION = re.compile(r"(?<![\w-])(--[a-z][a-z-]*)")
SOURCE = "\n".join(p.read_text(encoding="utf-8") for p in (ROOT / "src" / "valor").rglob("*.py"))


def skill_files() -> list[Path]:
    return sorted(p for p in PLUGIN.rglob("*") if p.is_file() and p.suffix in (".md", ".json")
                  and p.name not in ("plugin.json",))


def parsers() -> dict[str, set[str]]:
    sub = next(a for a in build_parser()._actions if a.__class__.__name__ == "_SubParsersAction")
    return {name: {o for action in parser._actions for o in action.option_strings}
            for name, parser in sub.choices.items()}


def mentions() -> list[tuple[str, str, set[str]]]:
    """``(file, command, options)`` for each code span of the skill that runs a ``valor`` command."""
    found = []
    for path in skill_files():
        for span in (a or b for a, b in CODE_SPAN.findall(path.read_text(encoding="utf-8"))):
            for m in COMMAND.finditer(span):
                rest = span[m.end():]
                nxt = COMMAND.search(rest)
                found.append((path.name, m[1], set(OPTION.findall(rest[:nxt.start()] if nxt else rest))))
    return found


def test_the_skill_names_commands_and_every_command_of_the_contract_exists():
    assert len(mentions()) > 20
    real = parsers()
    for name, entry in CONTRACT["commands"].items():
        assert name in real, name
        assert set(entry["options"]) <= real[name], (name, set(entry["options"]) - real[name])


def test_every_command_and_option_the_skill_names_exists():
    for where, command, options in mentions():
        assert command in CONTRACT["commands"], (where, command)
        assert options <= set(CONTRACT["commands"][command]["options"]), (where, command, options)


def test_every_code_the_contract_names_is_one_the_source_defines():
    codes = {c for e in CONTRACT["commands"].values() for c in e["errors"]}
    codes |= {c for group in CONTRACT["findings"].values() for c in group}
    missing = sorted(c for c in codes if f'"{c}"' not in SOURCE)
    assert not missing, missing


def path_in(answer: object, dotted: str) -> bool:
    for key in dotted.split("."):
        if isinstance(answer, list):
            if not answer:
                return False
            answer = answer[0]
        if not isinstance(answer, dict) or key not in answer:
            return False
        answer = answer[key]
    return True


def ask(data: Path | None, *argv: str) -> tuple[int, dict]:
    out = io.StringIO()
    env = {"VALOR_OFFLINE": "1", **({"VALOR_DATA_DIR": str(data)} if data else {})}
    with pytest.MonkeyPatch.context() as patch, contextlib.redirect_stdout(out):
        patch.setattr(market, "now", lambda: NOW)
        code = main(list(argv), env=env)
    text = out.getvalue()
    return code, (json.loads(text) if text.lstrip().startswith("{") else {})


@pytest.fixture(scope="module")
def answers(aapl_world, tmp_path_factory) -> dict[str, dict]:
    """Every command of the contract, run on a copy of the frozen Apple world, offline."""
    root = tmp_path_factory.mktemp("contract")
    data = root / "data"
    shutil.copytree(aapl_world.data_dir, data)
    got: dict[str, dict] = {}
    for name, argv in {
        "find": ("find", "AAPL"), "gaps": ("gaps", "AAPL"), "metrics": ("metrics", "AAPL"),
        "status": ("status",),
        "latest": ("latest", "AAPL"), "graham": ("graham", "AAPL"), "compare": ("compare", "AAPL", "NOPE"),
        "override": ("override", "AAPL", "us-gaap:NoSuchConcept", "revenue", "--from", "2019-09-28",
                     "--to", "2023-09-30", "--reason", "contract"),
        "quote": ("quote", "AAPL", "--price", "250", "--date", "2026-10-20", "--currency", "USD",
                  "--source", "Google Finance"),
        "report-tables": ("report-tables", "AAPL", "--run", str(root / "r.json")),
        "fetch": ("fetch", "AAPL", "--years", "12"),
    }.items():
        code, got[name] = ask(data, *argv)
        assert code == 0, (name, got[name])
    text = data / "documents" / "policy.txt"
    text.write_text(POLICY, encoding="utf-8")
    store = Store(data / "valor.sqlite")
    store.upsert_document(Document(url="https://www.sec.gov/x.htm", company_id=APPLE, kind="sec_filing",
                                   raw_path=str(text), text_path=str(text),
                                   sha256=hashlib.sha256(text.read_bytes()).hexdigest(),
                                   fetched_on="2026-10-21", accession=ADOPTION, filed="2019-10-31"))
    store.close()
    code, got["basis-reading"] = ask(data, "basis-reading", "AAPL", "asc606", "--first-year", "2019",
                                     "--method", "modified_retrospective", "--document", ADOPTION,
                                     "--section", "Note 1", "--quote", QUOTE, "--reason", "contract")
    assert code == 0, got["basis-reading"]
    seed_cache(data / "cache", "https://example.com/r", PAGE.encode(), "2026-10-22")
    code, got["snapshot"] = ask(data, "snapshot", "https://example.com/r", "--run", str(root / "r.json"),
                                "--tier", "C", "--published", "2026-01-15")
    assert code == 0, got["snapshot"]

    class Quiet:
        def readouterr(self):
            return None

    done = complete(aapl_world, root / "delivered", Quiet())
    note, run, pdf = str(done.note), str(done.run), str(done.pdf)
    for name, argv in {"render-note": ("render-note", note, run), "check-note": ("check-note", note, run),
                       "check-pdf": ("check-pdf", pdf, run), "check-delivery": ("check-delivery", note, run),
                       "pdf-pages": ("pdf-pages", pdf, "--out", str(root / "pages")),
                       "audit-copy": ("audit-copy", note, run, "--out", str(root / "audit"))}.items():
        code, got[name] = ask(None, *argv)
        assert code == 0, (name, got[name])
    broken = root / "broken.md"  # an answer with findings, for the fields of a finding (its own run)
    shutil.copy(done.run, root / "broken.json")
    broken.write_text("{{valor-table:summary_figures}}\n\nUn número sin fuente: 12.345.\n", encoding="utf-8")
    assert ask(None, "render-note", str(broken), str(root / "broken.json"))[0] == 0
    code, got["check-note (failed)"] = ask(None, "check-note", str(broken), str(root / "broken.json"))
    assert code == 1
    unknown = root / "unknown.md"  # a refusal of render-note, for the fields of its issues
    unknown.write_text("Las ventas fueron {{valor:line.no_such_line:2023}}.\n", encoding="utf-8")
    code, got["render-note (failed)"] = ask(None, "render-note", str(unknown), str(root / "broken.json"))
    assert code == 1
    refused = root / "refused"  # a refusal of interrogation, for the fields of its problems
    shutil.copytree(done.note.parent, refused)
    from valor.interrogation import record_path

    saved = record_path(refused / done.note.name)
    rec = json.loads(saved.read_text(encoding="utf-8"))
    rec["questions"][0]["anchor"] = "una frase que la nota no tiene"
    saved.write_text(json.dumps(rec), encoding="utf-8")
    code, got["interrogation (failed)"] = ask(None, "interrogation", str(refused / done.note.name),
                                              str(refused / done.run.name))
    assert code == 1
    again = root / "again"
    shutil.copytree(done.note.parent, again)
    files = (str(again / done.note.name), str(again / done.run.name))
    for name in ("interrogation", "render-pdf"):  # again, on a copy: section 11 written once more
        argv = (name, *files)
        code, got[name] = ask(None, *argv)
        assert code == 0, (name, got[name])
    return got


def test_every_json_field_the_skill_reads_is_in_the_real_output(answers):
    untested = {"accounts", "fx"}  # a table for people, and the ECB (network): read in the source instead
    for name, entry in CONTRACT["commands"].items():
        if name in untested:
            assert all(f'"{field.split(".")[0]}"' in SOURCE for field in entry["reads"]), name
            continue
        seen = [answers[n] for n in answers if n.split(" ")[0] == name]  # a success, and a failure if any
        missing = [f for f in entry["reads"] if not any(path_in(a, f) for a in seen)]
        assert not missing, (name, missing)
        assert all(f'"{field}"' in SOURCE for field in entry.get("optional_reads", [])), name


FIELD = re.compile(r"[a-z][a-z0-9_]*(?:(?:\.|\[\]\.)[a-z0-9_]+)*(?:\[\])?")
FILE_SUFFIXES = (".md", ".json", ".toml", ".png", ".txt", ".sqlite", ".pdf")


def known_words() -> set[str]:
    """Every field, code and word of the engine the skill may name: the contract's and the engine's."""
    from valor.analysis import LYNCH_CATEGORIES
    from valor.interrogation import OUTCOMES, TYPES, VERDICTS
    from valor.judgements import KEYS
    from valor.readings import METHODS
    from valor.report import RUN_ORDER

    words: set[str] = set()
    for entry in CONTRACT["commands"].values():
        for field in [*entry["reads"], *entry.get("optional_reads", [])]:
            parts = field.split(".")
            words |= {".".join(parts[:i]) for i in range(1, len(parts) + 1)} | {parts[-1]}
        words |= set(entry["errors"])
    words |= {c for group in CONTRACT["findings"].values() for c in group}
    words |= {w for group in CONTRACT["vocabulary"].values() for w in group}
    words |= set(KEYS) | {v for values in KEYS.values() for v in values}
    words |= set(LYNCH_CATEGORIES) | set(OUTCOMES) | set(VERDICTS) | set(TYPES) | set(METHODS)
    return words | set(RUN_ORDER)


def named_words() -> list[tuple[str, str]]:
    """``(file, word)`` for each field or code the files of the skill name in code: a word with a ``_``,
    a ``.`` or a ``[]`` (a plain word is prose), file names aside."""
    found = []
    for path in skill_files():
        for span in CODE_SPAN.findall(path.read_text(encoding="utf-8")):
            word = span[0].strip()
            if FIELD.fullmatch(word) and any(c in word for c in "_.[") and not word.endswith(FILE_SUFFIXES):
                found.append((path.name, word.replace("[]", "")))
    return found


def test_every_field_and_code_the_skill_names_is_in_the_contract_or_the_engine():
    known = known_words()
    named = named_words()
    assert len(named) > 15  # SKILL.md alone names a score of them; the guides of Tasks 14 and 15 add more
    unknown = sorted({(where, word) for where, word in named if word not in known})
    assert not unknown, unknown


def test_the_plugin_and_its_marketplace_name_the_skill():
    market_file = json.loads((ROOT / ".claude-plugin" / "marketplace.json").read_text(encoding="utf-8"))
    manifest = json.loads((PLUGIN / ".claude-plugin" / "plugin.json").read_text(encoding="utf-8"))
    (entry,) = market_file["plugins"]
    assert entry["name"] == manifest["name"] == "value-analyst" and entry["source"] == "./plugin"
    head = (SKILL / "SKILL.md").read_text(encoding="utf-8").split("---")[1]
    assert "name: value-analyst" in head and "description:" in head
    assert "Sin precio objetivo ni veredicto: la decisión es tuya" in (SKILL / "SKILL.md").read_text(
        encoding="utf-8")
    assert FILING  # the frozen filing the delivered note cites
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_contract.py
```

Esperado: `1 error`; el primer error: `FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/-home-user-value-analyst/52d80de2-40a0-5fa5-a326-8135e06149f5/scratchpad/v1/plugin/skills/value-analyst/contract.toml'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `.claude-plugin/marketplace.json`:

````json
{
  "name": "value-analyst",
  "owner": {"name": "JMcordobamendez"},
  "plugins": [
    {
      "name": "value-analyst",
      "source": "./plugin",
      "description": "Value-investing analysis of a listed non-financial company on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict."
    }
  ]
}
````

Fichero `plugin/.claude-plugin/plugin.json`:

````json
{
  "name": "value-analyst",
  "version": "0.1.0",
  "description": "Value-investing analysis of a listed non-financial company on top of the valor engine: every figure from the filings, qualitative research with tiered sources, an adversarial interrogation and a checked PDF. No price target, no verdict.",
  "author": {"name": "JMcordobamendez"}
}
````

Fichero `plugin/skills/value-analyst/SKILL.md`:

````markdown
---
name: value-analyst
description: Analyse a listed non-financial company with value-investing criteria (Lynch, Graham, Dorsey, Buffett/Munger/Fisher, competition) on top of the deterministic `valor` engine, and deliver a checked Spanish note and PDF with no price target and no verdict. Use when Josemi asks to analyse a company, to interrogate an existing note, or to review the PDF of a report.
---

# value-analyst

You run an analysis that Josemi will use to decide with his own money. Rigour comes before
everything: "no lo sé" is always better than a figure or a judgement without evidence.

## The rules you never break

1. **You never calculate, estimate or type an engine figure.** A figure of the engine is written
   `{{valor:<id>:<FY>}}` (or `{{valor:<id>}}` for a figure of today) and `valor render-note` writes it.
   A table is `{{valor-table:<name>}}` and comes from the engine unchanged. You never write a table
   by hand.
2. **No price target, no buy/sell verdict, no margin-of-safety price.** The summary ends with the
   line «Sin precio objetivo ni veredicto: la decisión es tuya».
3. **Every quotation carries its citation** `«...» [cita: <id>, <place>]`: `<id>` is the accession of
   a stored filing or the id of a stored web snapshot (`valor snapshot`); `<place>` is `p. N` for a
   PDF, the section for a filing (`Item 1A`, the heading text). A source you cannot store cannot be
   quoted, only linked as context.
4. **Every judgement carries its marker** `[juicio: <key>=<value>; fuentes: <ids>]` with the
   qualifiers the evidence asks for («evidencia débil», «según la empresa», «fuente antigua»,
   `muestra=N`). The keys, values and the evidence rule are in `references/research.md`.
5. **A number from the web never enters a table**; in prose it is `[externa, no verificada: <URL>]`,
   and the URL is a snapshot of the run (otherwise it has no tier).
6. **The auditors never see the vault, the configuration or your reasoning.** They work on the copy
   `valor audit-copy` makes.
7. **You read every error by its `error` code and every finding by its `code`**, never by its
   message, and you fix the note, never the PDF.
8. Files and code in English; the note and the PDF in Spanish.

The engine's commands, options, JSON fields and error codes you may use are listed in
`contract.toml`; a command or field that is not there does not exist for you.

## Where things go

- `valor` must be on the `PATH` of the session and of every agent it starts (`valor status` answers);
  if it is not, stop and tell Josemi (it lives in the `.venv` of the repository).

- Working folder for the run: `~/.local/share/valor/runs/<TICKER> <YYYY-MM-DD>/` (never the vault
  while you work: the vault holds live credentials and the auditors must not reach it).
- The note: `<Company> (<TICKER>) <YYYY-MM-DD>.md` in that folder, with its run file
  `<Company> (<TICKER>) <YYYY-MM-DD>.json` beside it. At delivery, the note, the PDF and their `.json`
  files are copied to `Inversión/Análisis/` in the vault. Ask Josemi once where his vault is; never write
  it in a file of the run or of the repository, and never give it to an agent.
- The copies the auditors and the judge read go in a scratch folder of their own (`mktemp -d`), never
  inside the working folder (`valor audit-copy` refuses it).

## The workflow (spec, "The skill")

1. **Resolve the company.** `valor find <name|ticker>` (exit code 0 whatever it finds). If `ambiguous` is
   true, or `total` is more than one, show Josemi the `candidates` and ask; never choose (`fetch` of an
   ambiguous name answers the error `ambiguous`, exit code 2). `in_scope` comes only when there are three
   candidates or fewer. If it is false, or `fetch` answers `out_of_scope` (exit code 3), stop and say
   why: financial companies are out of phase 1. An
   industrial with a material captive finance arm is analysed, but its leverage and EV figures are
   stated as a known limitation (judgement mark) until phase 3.
2. **Fetch twelve years.** `valor fetch <TICKER> --years 12`. Read `fiscal_years`, `restated_years`,
   `inconsistent_years`, `extension_scan`, `overrides` and `notes` of its answer. `valor accounts
   <TICKER> --years 10 --table` to look at what came in. PDF import is a later plan: an SEC company
   needs none.
3. **Resolve the gaps.** `valor gaps <TICKER>`: for each item of `unmapped_extensions` and each
   `no_mapping` gap, read the filing's own label and definition; if the evidence says the concept
   *is* a chart line on the same basis, apply `valor override <TICKER> <concept> <line_item> --from
   <date> --to <date> --reason "<label, definition, evidence>"` (with `--semantic` when it changes what
   the figure means, `--sign -1` for an outflow tagged positive), then `valor fetch` again. If the
   evidence is not enough, leave the gap: it is «no lo sé». Read the accounting policy of the year the
   tables cross ASC 606 and record it: `valor basis-reading <TICKER> asc606 --first-year <FY> --method
   full_retrospective|modified_retrospective|not_material --document <accession> --section "<section>"
   --quote "<passage as printed>" --reason "<why>"`. Every override and every reading will be a
   mandatory question of the interrogation.
4. **Classify (Lynch).** From `valor metrics <TICKER> --years 10` (growth, stability, cyclicality),
   decide the category and justify it from the figures in the note (`[juicio: lynch=<category>]` in a
   paragraph that has the figures). For a cyclical, choose the FCF window (at least 7 years).
5. **The figures.** Get the quote: `valor quote <TICKER>`; if `quote.status` is `single_source`, read
   its `hint` and the close of that date on Google Finance (or Josemi's broker), and give it with
   `valor quote <TICKER> --price <close> --date <date> --currency <ccy> --source "Google Finance"`.
   Then `valor fx USD` (the reporting currency of the company and of its peers), and fetch three to
   five competitors chosen with a stated reason (`valor fetch <PEER> --years 12` each). Finally
   `valor report-tables <TICKER> --peers <PEER>... --run "<run file>"` (with `--fcf-window N --lynch
   cyclical` when you chose a window). Read `order`, `tables` and `latest_note`.
6. **The qualitative part.** Follow `references/research.md`: the filings first, then the web,
   generously; store every source you quote with `valor snapshot <url> --run "<run file>" --tier
   A|B|C|D [--published YYYY-MM-DD]`; never quote what `snapshot` refuses (`snapshot_not_storable`,
   `snapshot_refused`, `snapshot_excluded`). Write every section of `templates/note.md` following
   `references/writing.md`.
7. **Assemble and render.** Copy `templates/note.md` to the note and fill every `<<...>>` except the
   ones that start «tras el interrogatorio»: those wait for step 9. Then `valor render-note "<note>"
   "<run file>"`; if it answers `render_failed`, fix every `issues[].code` it lists.
8. **Check the note.** `valor check-note "<note>" "<run file>"`. Until `ok` is true, read each
   `findings[]` (`rule`, `code`, `line`, `token`) and fix the note; then render and check again.
9. **Interrogation.** Follow `references/interrogation.md` exactly: the audit copy, three blind
   auditors on three models, the mandatory questions, your answers, a fresh judge for each answer,
   the record and `valor interrogation "<note>" "<run file>"`. Then fill the holes «tras el
   interrogatorio» (the marker `{{valor-table:interrogation}}` alone on its line in section 11, the
   theses in the summary, the verdict of each override in the Ficha, the withdrawals in section 10) and
   run render-note and check-note again: the note is final only when check-note passes on the note as it
   stands after the interrogation.
10. **PDF.** `valor render-pdf "<note>" "<run file>"` (it refuses `note_not_checked`,
    `note_changed_since_check`, `run_changed_since_check`: run check-note again), then `valor check-pdf
    "<pdf>" "<run file>"` and fix the note or the layout for every `findings[].code`; then the visual
    review of `references/visual-review.md`. Last, `valor check-delivery "<note>" "<run file>"`: the
    analysis is delivered only when it answers `ok: true`. Then copy the note, the PDF and their JSON
    files to the vault and tell Josemi what is in «Lo que no sé».

## When Josemi asks only for part of it

- "Interroga esta nota": steps 9 and 10 on an existing note and run.
- "Revisa el PDF": the visual review and `check-delivery`.
- Never skip a step of the full workflow to save time, and never shorten the report: only the
  summary is bound to two pages.
````

Fichero `plugin/skills/value-analyst/contract.toml`:

````toml
# What the skill relies on in the engine: the commands it runs, the options it passes, the fields of
# their JSON answers it reads and the error or finding codes it branches on. tests/test_skill_contract.py
# compares every entry with the real command line (build_parser), with the real answers on the frozen
# data of Apple and with the codes the source defines; and every `valor <command>` and `--option`
# written in the files of the skill must be listed here. A field path is dotted; a list is read through
# its first element.

version = "2026.1"

[commands.find]
options = []
reads = ["ambiguous", "total", "candidates", "candidates.cik", "candidates.name", "candidates.tickers", "candidates.in_scope"]
errors = ["not_found", "ambiguous"]

[commands.fetch]
options = ["--years"]
reads = ["fiscal_years", "restated_years", "inconsistent_years", "extension_scan", "overrides", "notes"]
errors = ["out_of_scope", "no_annual_reports", "fetch"]

[commands.status]
options = []
reads = ["companies"]
errors = []

[commands.accounts]
options = ["--years", "--table"]
reads = []
errors = ["not_fetched", "stale_data"]

[commands.gaps]
options = []
reads = ["unavailable_or_disputed", "unmapped_extensions", "overrides", "basis_readings", "also_reported_not_used", "not_in_latest_presentation", "official_inconsistent"]
errors = ["not_fetched"]

[commands.override]
options = ["--from", "--to", "--reason", "--semantic", "--sign"]
reads = ["id", "next"]
errors = ["override", "usage"]

[commands.basis-reading]
options = ["--first-year", "--method", "--document", "--section", "--quote", "--reason"]
reads = ["id", "next"]
errors = ["reading_unknown_document", "reading_exists", "reading_not_found", "citation_quote_not_found", "citation_quote_elsewhere", "usage"]

[commands.quote]
options = ["--price", "--date", "--currency", "--source", "--adr-ratio"]
reads = ["quote.status", "hint"]
errors = ["usage", "no_ticker"]

[commands.fx]
options = ["--from"]
reads = ["currencies"]
errors = ["fx_failed"]

[commands.metrics]
options = ["--years", "--fcf-window", "--lynch"]
reads = ["series", "averages", "stability", "counts", "market"]
errors = ["not_fetched", "stale_data"]

[commands.latest]
options = []
reads = ["available"]
errors = ["not_fetched"]

[commands.graham]
options = []
reads = ["criteria", "passed", "of"]
errors = ["not_fetched"]

[commands.compare]
options = []
reads = ["companies", "rows", "not_covered"]
errors = ["not_fetched"]

[commands.report-tables]
options = ["--peers", "--years", "--fcf-window", "--lynch", "--run"]
reads = ["order", "tables", "run"]
optional_reads = ["latest_note"]  # only without an interim report after the last annual one
errors = ["run_of_another_company", "run_file", "usage"]

[commands.snapshot]
options = ["--run", "--tier", "--published"]
reads = ["id", "tier", "stale", "published"]
errors = ["snapshot_not_storable", "snapshot_refused", "snapshot_excluded", "snapshot_url", "snapshot_unreadable"]

[commands.render-note]
options = []
reads = ["references_rendered", "tables_inserted", "issues", "issues.code"]
errors = ["render_failed"]

[commands.check-note]
options = []
reads = ["ok", "findings", "findings.rule", "findings.code", "findings.line", "findings.token", "external_unregistered", "check"]
errors = ["note_check_failed"]

[commands.audit-copy]
options = ["--out", "--store"]
reads = ["folder", "files", "read_only_commands"]
errors = ["audit_copy_not_empty", "audit_copy_inside_analysis", "audit_copy_source_changed", "audit_copy_source_missing", "audit_copy_check_failed", "note_not_checked", "note_changed_since_check"]

[commands.interrogation]
options = []
reads = ["ok", "tables", "questions", "outcomes", "verdicts", "next", "problems", "problems.code"]
errors = ["interrogation_invalid", "interrogation_missing", "interrogation_record"]

[commands.render-pdf]
options = []
reads = ["pdf", "pages", "landscape_pages", "tables"]
errors = ["note_not_checked", "note_changed_since_check", "run_changed_since_check", "output_not_ours", "output_is_note"]

[commands.check-pdf]
options = []
reads = ["ok", "pages", "findings", "check"]
errors = ["pdf_check_failed"]

[commands.pdf-pages]
options = ["--out", "--dpi"]
reads = ["pages", "files", "contact", "folder", "pdf_sha256", "review"]
errors = ["not_a_report", "pages_not_empty"]

[commands.check-delivery]
options = []
reads = ["ok"]
errors = ["not_deliverable"]

# The codes of the findings and problems the skill branches on, by the command that reports them.
[findings]
render-note = ["reference_without_value", "unknown_table", "table_not_alone"]
check-note = ["uncited_number", "anchor_signed", "table_changed", "table_required", "anchor_wrong_year", "anchor_wrong_line", "citation_quote_not_found", "citation_quote_elsewhere", "quote_without_citation", "judgement_weak", "judgement_company_only", "judgement_d_alone", "judgement_without_source", "opinion_as_fact", "promise_without_result", "lynch_without_figures", "voice_sample", "voice_one_site", "judgement_stale_source"]
interrogation = ["too_many_questions", "too_many_dato", "mandatory_missing", "mandatory_asker", "digits_in_text", "anchor_not_in_note", "anchor_too_short", "judge_model", "evidence_not_backed", "second_round_missing", "withdrawn_not_in_section_10", "withdrawn_still_in_note", "correction_not_made", "override_not_removed", "basis_reading_not_removed"]
check-pdf = ["table_split", "summary_too_long", "heading_ends_page", "text_outside_margins", "wide_table_in_portrait", "pdf_number_unowned"]
check-delivery = ["section_missing", "judgement_missing", "template_placeholder", "hand_table", "bare_url", "no_verdict_line_missing", "restatement_not_cited", "external_without_tier", "pdf_not_checked", "review_pages", "review_open_defects", "review_contact_sheet", "review_of_another_pdf"]

# The other words of the engine the files of the skill name: fields of the files the skill writes (the
# record of the interrogation, the record of the visual review), fields of files it reads (the run, the
# manifest of a copy), reasons and statuses of the engine. The judgement keys and values, the outcomes and
# rulings, the Lynch categories and the names of the tables are read from the engine itself.
[vocabulary]
record = ["audited_note_sha256", "judge.model", "askers", "anchor", "mandatory", "withdrawn", "positions", "evidence", "sources", "fixed_in", "contact_sheet_seen", "pdf_sha256"]
run = ["judgements.overrides", "judgements.basis_readings", "read_only_commands"]
engine = ["no_mapping", "single_source"]
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_contract.py
.venv/bin/ruff check -q .
```

Esperado: `6 passed` (la tarea añade 6 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-13"
file = "plugin/skills/value-analyst/contract.toml"
old = 'options = ["--out", "--dpi"]'
new = 'options = ["--out", "--dpi", "--zoom"]'
tests = ["tests/test_skill_contract.py"]
note = "the contract names an option the command does not have"

[[mutation]]
task = "p4-13"
file = "plugin/skills/value-analyst/contract.toml"
old = 'reads = ["pages", "files", "contact", "folder", "pdf_sha256", "review"]'
new = 'reads = ["pages", "files", "contact", "folder", "pdf_sha256", "review", "pngs"]'
tests = ["tests/test_skill_contract.py"]
note = "the contract reads a field the answer does not have"

[[mutation]]
task = "p4-13"
file = "plugin/skills/value-analyst/SKILL.md"
old = 'review of `references/visual-review.md`. Last, `valor check-delivery "<note>" "<run file>"`'
new = 'review of `references/visual-review.md`. Last, `valor check-delivery "<note>" "<run file>" --strict`'
tests = ["tests/test_skill_contract.py"]
note = "the skill passes an option the contract does not list"

[[mutation]]
task = "p4-13"
file = "plugin/skills/value-analyst/contract.toml"
old = 'errors = ["not_a_report", "pages_not_empty"]'
new = 'errors = ["not_a_report", "pages_not_empty", "pages_too_many"]'
tests = ["tests/test_skill_contract.py"]
note = "the skill branches on a code the engine never gives"

[[mutation]]
task = "p4-13"
file = "plugin/skills/value-analyst/SKILL.md"
old = 'Read `order`, `tables` and `latest_note`.'
new = 'Read `order`, `tables` and `ultima_nota`.'
tests = ["tests/test_skill_contract.py"]
note = "the skill reads a field no command gives"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-13
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add .claude-plugin/marketplace.json plugin/.claude-plugin/plugin.json plugin/skills/value-analyst/SKILL.md plugin/skills/value-analyst/contract.toml tests/test_skill_contract.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): the plugin, SKILL.md and its contract with the engine" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 14: La plantilla de la nota y las guías de investigación y redacción

La plantilla de la spec («Report template», secciones 0 a 11) en español, con los marcadores de tabla y de juicio que el motor entiende y huecos `<<…>>` que la skill rellena; la guía de la investigación cualitativa (orden de lectura, niveles, regla de evidencia como marcador, dirección y propiedad, voz del cliente, cifras de la web); y la de redacción (referencias, citas, y la lista de lo que `check-note` no ve y la skill revisa antes del interrogatorio, que el Plan 3 dejó a este: años sueltos, páginas sin acotar, nombres con cifras, números de la plantilla, URL desnudas, entidades, listas numeradas, `latest_note`). Las pruebas atan los tres ficheros al motor.

Decisiones fuera de la spec:

1. **La plantilla rellenada con texto neutro pasa `check-note` y la parte de plantilla de `check-delivery`**, salvo la sección 11 (`interrogation_not_written`, el paso que falta). Es la prueba de que la plantilla no pide nada que el motor rechace: secciones, tablas, referencias y marcadores.
2. **Lo que depende del interrogatorio va en huecos `<<tras el interrogatorio: …>>`** (las tesis contrarias del resumen, el veredicto de cada override, las retiradas de la sección 10 y el marcador de la tabla `interrogation`), sin cifras dentro: en el paso 7 se dejan y la nota se renderiza y pasa `check-note` (una prueba lo hace con la plantilla tal como queda en el paso 7); en el paso 9 se rellenan. `render-note` nunca ve un marcador de una tabla que la corrida aún no tiene.
3. **Los marcadores de tabla opcionales** (`overrides`, `restatements`, `latest_*`, `compare`) llevan una instrucción de borrarlos si la corrida no tiene esa tabla (`render-note` rechaza una tabla que no existe: `unknown_table`).
4. **El resumen de la plantilla** lleva lo que la spec pide en sus dos páginas, con «Graham: cumple {{valor:graham.passed}} de 7 criterios» (el 7 lo libera `tokens.TEMPLATE_NUMBERS` solo en esa frase), la cotización con su fecha y su fuente (la de `summary_figures`) y la línea de no veredicto.
5. **Las guías están en inglés** (los ficheros de la skill lo están, la spec) y citan las claves, valores y constantes del motor por su nombre; una prueba comprueba que nombran todas las claves de `judgements.KEYS` y la muestra mínima (`MIN_SAMPLE`).

**Files:**
- Create: `plugin/skills/value-analyst/templates/note.md`, `plugin/skills/value-analyst/references/research.md`, `plugin/skills/value-analyst/references/writing.md`, `tests/test_skill_template.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: Tasks 4 (`KEYS`, `MARKER`, `MIN_SAMPLE`), 9 (`template.SECTIONS`, `sections`), 12 (`check_template`, `REQUIRED_JUDGEMENTS`, `NO_VERDICT`, `Delivery`), 13 (la prueba de contrato lee estos ficheros); `report.RUN_ORDER`, `table_base`.
- Produces: La plantilla y las dos guías.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_skill_template.py`:

````python
"""The template of the note and the research guide say what the engine checks (Task 14): the sections
are the engine's, the tables are tables of the run, the judgements are the keys of rule 7, and the
template, filled with neutral text, passes ``check-note`` and the template part of ``check-delivery``."""

from __future__ import annotations

import json
import re
from pathlib import Path

from valor.cli import main
from valor.delivery import NO_VERDICT, REQUIRED_JUDGEMENTS, Delivery, check_template
from valor.judgements import KEYS, MARKER, MIN_SAMPLE
from valor.report import RUN_ORDER, table_base
from valor.template import SECTIONS, sections

SKILL = Path(__file__).resolve().parent.parent / "plugin" / "skills" / "value-analyst"
TEMPLATE = (SKILL / "templates" / "note.md").read_text(encoding="utf-8")
RESEARCH = (SKILL / "references" / "research.md").read_text(encoding="utf-8")
WRITING = (SKILL / "references" / "writing.md").read_text(encoding="utf-8")
PLACEHOLDER = re.compile(r"<<[^>]*>>")
TABLE = re.compile(r"\{\{valor-table:([a-z0-9_]+)\}\}")
AFTER = "<<tras el interrogatorio:"
STUB = re.compile(r"\[juicio: ([a-z0-9_.]+)=<<[^>]*>>(?:; fuentes: <<ids>>)?\]")


def test_the_sections_of_the_template_are_the_engines_in_order():
    assert [s.title for s in sections(TEMPLATE)] == list(SECTIONS)


def test_every_table_of_the_template_is_a_table_of_the_run():
    named = TABLE.findall(TEMPLATE)
    assert set(named) <= set(RUN_ORDER) and len(named) == len(set(named))
    assert {"summary_figures", "unknowns", "sources"} <= set(named)
    # section 11 is not in the run until `valor interrogation`: its marker is a hole for step 9
    assert "interrogation" not in named
    assert f"{AFTER} el marcador de la tabla interrogation" in TEMPLATE


def test_the_template_asks_for_every_judgement_and_names_only_keys_of_rule_7():
    asked = STUB.findall(TEMPLATE)
    assert set(REQUIRED_JUDGEMENTS) <= set(asked) <= set(KEYS)
    assert len(asked) == len(set(asked))
    assert NO_VERDICT in TEMPLATE


def test_the_research_guide_names_every_key_and_the_engines_sample():
    for key in KEYS:
        assert f"`{key}`" in RESEARCH or key.startswith(("fisher.p0", "fisher.p1")), key
    assert "`fisher.p01` to `fisher.p15`" in RESEARCH
    assert f"engine asks for {MIN_SAMPLE} reviews" in " ".join(RESEARCH.split())
    assert "`reference_without_value`" in WRITING and "`anchor_signed`" in WRITING


def fill(template: str, run: dict, *, step: int = 9) -> str:
    """The template with its holes filled by neutral text and every judgement «no lo sé»: what the engine
    says of the template itself, before any analysis is written in it. At step 7 (SKILL.md) the holes
    that wait for the interrogation are left as they are."""
    present = {table_base(n) for n in run["tables"]}
    lines = [line for line in template.split("\n")
             if not ((m := TABLE.fullmatch(line)) and m[1] not in present)]
    text = "\n".join(lines)
    text = STUB.sub(lambda m: f"[juicio: {m[1]}={'baja' if m[1] == 'foso.confianza' else 'no_lo_se'}]", text)
    return PLACEHOLDER.sub(lambda m: m[0] if step == 7 and m[0].startswith(AFTER) else "Texto", text)


def test_the_template_at_step_seven_renders_and_passes_check_note(aapl_world, tmp_path, capsys):
    """What SKILL.md says to do at step 7, literally: every hole but those of the interrogation."""
    run = aapl_world.copy_to(tmp_path)
    note = run.with_suffix(".md")
    note.write_text(fill(TEMPLATE, aapl_world.run, step=7), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    assert main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    assert note.read_text(encoding="utf-8").count(AFTER) == 4


def test_the_template_filled_passes_check_note_and_the_template_check(aapl_world, tmp_path, capsys):
    run = aapl_world.copy_to(tmp_path)
    saved = json.loads(run.read_text(encoding="utf-8"))
    saved["judgements"]["restatements"] = []  # their filings are not in the frozen cache: nothing to cite
    run.write_text(json.dumps(saved, ensure_ascii=False), encoding="utf-8")
    note = run.with_suffix(".md")
    note.write_text(fill(TEMPLATE, saved), encoding="utf-8")
    assert main(["render-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    assert main(["check-note", str(note), str(run)], env={"VALOR_OFFLINE": "1"}) == 0
    capsys.readouterr()
    result = Delivery()
    check_template(note.read_text(encoding="utf-8"), saved, result)
    assert [f["code"] for f in result.findings] == ["interrogation_not_written"]  # the one step left


def test_an_unfilled_template_is_not_deliverable(aapl_world):
    result = Delivery()
    check_template(TEMPLATE, aapl_world.run, result)
    assert "template_placeholder" in [f["code"] for f in result.findings]
    assert MARKER.search(TEMPLATE)
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_template.py
```

Esperado: `1 error`; el primer error: `FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/-home-user-value-analyst/52d80de2-40a0-5fa5-a326-8135e06149f5/scratchpad/v1/plugin/skills/value-analyst/templates/note.md'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `plugin/skills/value-analyst/templates/note.md`:

````markdown
# <<Empresa>> (<<TICKER>>)

## Resumen

<<Una frase: qué es la empresa y cómo gana dinero, sin cifras escritas a mano.>>

<<La cotización con su fecha y sus fuentes: el precio como referencia del motor (market.price) y las fuentes y la fecha que dice la tabla market.>>

{{valor-table:summary_figures}}

Clasificación de Lynch: <<categoría, en una frase con su razón>>. Graham: cumple {{valor:graham.passed}} de 7 criterios. Foso: <<conclusión y confianza, en una frase>>.

Tesis contrarias del interrogatorio: <<tras el interrogatorio: una línea por auditor, resumida de su tesis contraria>>.

Último periodo: <<dos o tres líneas con referencias {{valor:latest...}} a la variación de las ventas y del EBIT y a cualquier cambio de previsiones citado; si la corrida trae latest_note, dilo en una línea>>.

Lo que no sé, lo más importante: <<los tres puntos de la sección 10 que más pesan>>.

Sin precio objetivo ni veredicto: la decisión es tuya.

## 1. Ficha

<<Empresa, ticker, CIK, código sectorial, norma contable, moneda y unidades, cierres de ejercicio, cotización (precio, moneda, bolsa, fuentes, fecha) y fecha del recuento de acciones, fechas de descarga, cobertura por año, reexpresiones y cambios de base (con la cita del informe que reexpresa), cambios de concepto, la interpretación del VE y qué líneas se restaron. Todo con referencias del motor; nada tecleado.>>

{{valor-table:overrides}}

<<Si la corrida no tiene la tabla overrides, borra su marcador y este hueco.>> <<tras el interrogatorio: el veredicto de cada override.>>

## 2. Clasificación de Lynch

<<La categoría y por qué, con las cifras de crecimiento y estabilidad del motor en el mismo párrafo.>> [juicio: lynch=<<categoría del motor o no_lo_se>>]

## 3. Contabilidad a 10 años

{{valor-table:accounts_is}}

{{valor-table:accounts_bs}}

{{valor-table:accounts_cf}}

{{valor-table:restatements}}

<<Si la corrida no tiene restatements, borra su marcador. Si la tiene: qué reexpresó cada informe y por qué, citando la nota del informe que reexpresa.>>

## 4. Métricas a 10 años

{{valor-table:metrics_returns}}

{{valor-table:metrics_cash}}

{{valor-table:metrics_solidity}}

{{valor-table:metrics_growth}}

{{valor-table:metrics_per_share}}

{{valor-table:metrics_stability}}

{{valor-table:market}}

### Último periodo

{{valor-table:latest_quarter}}

{{valor-table:latest_ytd}}

{{valor-table:latest_ltm}}

{{valor-table:latest_balance}}

{{valor-table:latest_market}}

<<Qué cambió en el último periodo y cualquier cambio de previsiones, citado. Sin informe intermedio: borra los marcadores latest_* y dilo en una línea.>>

## 5. Graham

{{valor-table:graham}}

<<Qué criterios fallan o no se saben, y por qué importa.>>

## 6. Fosos (Dorsey)

<<Intangibles: evidencia cuantitativa (rentabilidad sobre el coste de capital del motor) y cualitativa citada.>> [juicio: foso.intangibles=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Costes de cambio.>> [juicio: foso.costes_de_cambio=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Efecto red.>> [juicio: foso.efecto_red=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Ventaja en costes.>> [juicio: foso.ventaja_en_costes=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Escala eficiente.>> [juicio: foso.escala_eficiente=<<presente|ausente|no_lo_se>>; fuentes: <<ids>>]

<<Conclusión, confianza y amenazas.>> [juicio: foso=<<ninguno|estrecho|amplio|no_lo_se>>; fuentes: <<ids>>] [juicio: foso.confianza=<<alta|media|baja>>]

## 7. Calidad (Buffett, Munger, Fisher)

### Dirección y asignación de capital

<<Adquisiciones, recompras, dividendos, dilución y remuneración en acciones, con las cifras del motor.>> [juicio: direccion.capital=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

### Dirección y propiedad

<<Trayectoria del consejero delegado, del director financiero, del presidente y del accionista de control.>> [juicio: direccion.historial=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Lo que dijeron frente a lo que hicieron, promesa a promesa, cada una con su resultado en cifras del motor en el mismo párrafo.>> [juicio: direccion.dichos_y_hechos=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Visión a largo plazo y compromiso.>> [juicio: direccion.vision=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Acciones en su poder, compras y ventas, retribución frente a resultados y a sus pares.>> [juicio: direccion.alineamiento=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Tipo de propietario, operaciones vinculadas, clases de acciones.>> [juicio: propiedad=<<fundador|familiar|estado|financiero|dispersa|no_lo_se>>; fuentes: <<ids>>]

<<Sabiduría.>> [juicio: virtud.sabiduria=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Justicia.>> [juicio: virtud.justicia=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Valor.>> [juicio: virtud.valor=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Templanza.>> [juicio: virtud.templanza=<<favorable|desfavorable|mixta|no_lo_se>>; fuentes: <<ids>>]

<<Señales de alarma buscadas y lo que salió.>>

### Voz del cliente y del empleado

<<El patrón de las reseñas (qué se elogia, qué se critica, cómo cambia), si las críticas son razonables y las señales de reseñas falsas; con ejemplos citados y el tamaño de la muestra. Si no hay muestra bastante, dilo.>>

### Los quince puntos de Fisher

<<Punto uno.>> [juicio: fisher.p01=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto dos.>> [juicio: fisher.p02=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto tres.>> [juicio: fisher.p03=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto cuatro.>> [juicio: fisher.p04=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto cinco.>> [juicio: fisher.p05=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto seis.>> [juicio: fisher.p06=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto siete.>> [juicio: fisher.p07=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto ocho.>> [juicio: fisher.p08=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto nueve.>> [juicio: fisher.p09=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto diez.>> [juicio: fisher.p10=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto once.>> [juicio: fisher.p11=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto doce.>> [juicio: fisher.p12=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto trece.>> [juicio: fisher.p13=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto catorce.>> [juicio: fisher.p14=<<si|no|no_lo_se>>; fuentes: <<ids>>]

<<Punto quince.>> [juicio: fisher.p15=<<si|no|no_lo_se>>; fuentes: <<ids>>]

## 8. Competencia

<<Los competidores y por qué cada uno, y si alguno no está cubierto, por qué.>>

{{valor-table:compare}}

<<El análisis de posicionamiento, cifra contra cifra, con referencias.>>

## 9. Señales de alerta contables

<<Beneficio que no se convierte en caja, peso de la remuneración en acciones, ajustes «subyacentes», reexpresiones, años con identidades que no cuadran, salvedades o cambios de auditor, fondo de comercio pesado: cada una con su cifra del motor.>>

## 10. Lo que no sé

{{valor-table:unknowns}}

<<Cada hueco de datos que importa y cada juicio con «evidencia débil» o «no_lo_se», en un sitio.>> <<tras el interrogatorio: lo que el interrogatorio rebajó, el texto de cada retirada tal cual.>>

## 11. Interrogatorio

<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>

{{valor-table:sources}}
````

Fichero `plugin/skills/value-analyst/references/research.md`:

````markdown
# Qualitative research

The filings alone are not enough for moats, competition and management: research the web too, and
generously. The qualitative part is not to be skimped on. What the engine checks (rule 7 of
`valor check-note`) is what the tiers of your sources allow; what the sources actually say is what the
interrogation attacks. Both must hold.

## 1. Read the filings first

Business description (Item 1), risk factors (Item 1A), management's discussion (Item 7), the segment
note, the auditor's report, the proxy statement (pay, ownership, related parties) and the competitors'
own 10-Ks (often the best evidence about a rival's position). They are stored by `valor fetch`; cite
them by accession and section: `«...» [cita: 0000320193-23-000106, Item 1A]`. For capital allocation
read the cash-flow lines of `valor accounts <TICKER> --years 10 --table` (acquisitions, buybacks,
dividends paid, share issuance, stock-based compensation): those figures go in the note as
`{{valor:line.<id>:<FY>}}`, never typed.

## 2. Then the web

Earnings-call transcripts and investor presentations; regulators and competition authorities (FTC,
DOJ, European Commission, patent offices); industry bodies and official statistics; reputable press and
trade press; customer and supplier evidence (price changes, contract wins and losses, switching,
churn); management track record (past roles, earlier promises against results, insider transactions
from official registers: SEC Forms 3, 4 and 5); litigation.

Every page or document you quote is stored first:

    valor snapshot <url> --run "<run file>" --tier A|B|C|D --published YYYY-MM-DD

`--published` only when the page states its date. If `snapshot` answers `snapshot_not_storable`
(paywall, page built by scripts, scan) or `snapshot_refused`, the source cannot be quoted: link it as
context, without a figure. `snapshot_excluded` is an AI-generated summary: find the page it summarises.
Never quote from memory and never paraphrase a quotation.

## 3. The tiers

| Tier | What | How it counts |
|---|---|---|
| A | official: filings, regulators, courts, official registers and statistics | stands alone |
| B | the company, not audited: transcripts, presentations, press releases | the company speaking; alone, «según la empresa» |
| C | independent: reputable press, trade press, industry reports, academic work | with a second independent B/C source |
| D | voice of customers and employees: reviews, app stores, forums, Glassdoor-type sites | opinion, never fact, never alone |
| excluded | AI summaries, content farms, anything stating facts without an author or a date | never a source |

A stored filing is tier A by itself; a snapshot has the tier you give it. Two pages of the same domain
are one source.

## 4. The evidence rule, as a marker

Every judgement of the note carries its marker, at the end of the sentence or paragraph that states it:

    [juicio: <key>=<value>; fuentes: <id>, <id>; <qualifier>]

The keys and their values (`valor.judgements.KEYS`):

- `foso.intangibles`, `foso.costes_de_cambio`, `foso.efecto_red`, `foso.ventaja_en_costes`,
  `foso.escala_eficiente`: `presente`, `ausente`, `no_lo_se`;
- `foso`: `ninguno`, `estrecho`, `amplio`, `no_lo_se`; `foso.confianza`: `alta`, `media`, `baja`;
- `lynch`: `slow_grower`, `stalwart`, `fast_grower`, `cyclical`, `turnaround`, `asset_play`, `no_lo_se`
  (justified from the figures: a `{{valor:...}}` in the same paragraph);
- `fisher.p01` to `fisher.p15`: `si`, `no`, `no_lo_se`;
- `direccion.historial`, `direccion.dichos_y_hechos`, `direccion.vision`, `direccion.alineamiento`,
  `direccion.capital`, `virtud.sabiduria`, `virtud.justicia`, `virtud.valor`, `virtud.templanza`:
  `favorable`, `desfavorable`, `mixta`, `no_lo_se`;
- `propiedad`: `fundador`, `familiar`, `estado`, `financiero`, `dispersa`, `no_lo_se`;
- `promesa`: `cumplida`, `incumplida`, `parcial`, `pendiente` (one per promise; its result, an engine
  figure, in the same paragraph);
- `voz.clientes`, `voz.empleados`: `favorable`, `desfavorable`, `mixta`, `no_lo_se`, with `muestra=N`.

A judgement that states something (a moat source `presente`, a moat, a Fisher point answered, an
assessment of the management or of the owner) needs **an A source, or two independent B/C sources one
of them C**. Otherwise write `no_lo_se`, or keep the judgement with the qualifier «evidencia débil»;
one that rests only on the company (B) carries «según la empresa». A D source can support or
contradict but never stands alone. A source older than three years that supports a current claim
carries «fuente antigua» (the table «Fuentes» shows the age of each). When in doubt, `no_lo_se`.

## 5. Management and ownership (mandatory)

For the CEO, the CFO, the chair and any controlling shareholder:

- **track record** (`direccion.historial`): career, earlier companies and how they fared, tenure, how
  they reached the post;
- **what they said against what they did** (`direccion.dichos_y_hechos`, and one `promesa` per
  promise): interviews, conference talks, shareholder letters and calls over several years; does what
  they said in year N show up in the figures of N+2 to N+5?
- **long-term vision and commitment** (`direccion.vision`): horizon of their goals, capital allocation
  consistent with it, willingness to take short-term pain, time given to the company;
- **skin in the game and pay** (`direccion.alineamiento`): shares held (proxy statement, Forms 4),
  insider purchases and sales, pay against results and peers, how incentives are measured;
- **owner type** (`propiedad`): founder-led, family, state, financial investor or dispersed;
  related-party transactions and dual-class shares;
- **the Stoic virtues** (`virtud.*`), each a judgement with evidence or `no_lo_se`: wisdom (sound
  judgement, admits and learns from mistakes), justice (fair to shareholders, employees, customers and
  suppliers; no self-dealing), courage (unpopular long-term decisions, bad news told plainly),
  temperance (moderate pay and perks, no empire-building or vanity projects);
- **red flags, searched explicitly**: sanctions, fraud or governance scandals, litigation, aggressive
  accounting at earlier companies, abrupt departures.

A video or audio interview is quoted only from a stored transcript (published or captions); without
one it is context, not evidence.

## 6. The voice of customers and employees (tier D)

Read a broad sample: many reviews, spread over time, on two sites at least. Report the pattern (what is
praised, what is criticised, how it changes over time), judge whether the criticisms are reasonable (a
real flaw of the product or service, or noise: delivery mishaps, one-off anger, off-topic), and watch
for fake or brigaded reviews (bursts, identical wording). The marker states the sample:
`[juicio: voz.clientes=mixta; fuentes: <two D ids or more>; muestra=120]`; the engine asks for 30
reviews at least (`valor.judgements.MIN_SAMPLE`). Cite a few stored examples. A D source quoted outside
such a paragraph is opinion stated as fact (`opinion_as_fact`).

## 7. Numbers from the web

Market share, industry size, prices: never in a table, never as an engine reference. In prose,
`[externa, no verificada: <URL>]`, with the URL stored as a snapshot (so it has a tier). Write that the
figure is not verified.
````

Fichero `plugin/skills/value-analyst/references/writing.md`:

````markdown
# Writing the note

The note is in Spanish, has no length limit and must not be kept short: only the summary is bound to
two pages. Depth, sources and the reasoning behind each judgement come before brevity; what is cut is
padding and repetition, never evidence, counter-arguments or gaps.

## Figures

- An engine figure is a reference: `{{valor:line.revenue:2023}}`, `{{valor:metric.roic:2023}}`,
  `{{valor:avg.roce.last5}}`, `{{valor:market.per}}`, `{{valor:graham.passed}}`. The ids are in the
  `references` of the run file; `valor render-note` writes the figure, its unit and its mark. Never
  type a sign before it: the engine writes the sign (`anchor_signed`).
- A figure without a value is said in words («el ROIC de 2016 no se puede calcular: falta el balance
  de 2015»), never as a reference (`reference_without_value`). The summary says plainly when its key
  figures are «—» (the interest cover, a ten-year CAGR without ten years).
- A trend without a number («los márgenes mejoran») points to a row of an engine table or carries a
  judgement marker. A trend is the easiest place for the wrong year: check it against the table.
- Tables are the engine's: `{{valor-table:<name>}}`, alone on its line. A table the engine cut into
  parts is named by its base (`accounts_bs`). Never a table typed by hand, not even without figures.

## Quotations

`«texto literal» [cita: <id>, <lugar>]`, five words at least, copied from the stored text, never
paraphrased inside the guillemets. An ellipsis joins pieces of one passage (three words each at
least). A quotation cut so that it says something the passage does not is the worst error a note can
have: quote the whole clause, negations included.

## What `check-note` cannot see, and you check before the interrogation

1. A bare four-digit number passes as a year («2000 empleados» would pass): write numbers that are not
   years as references or in words.
2. A page number is not bounded by the length of the document: check every `p. N` you wrote.
3. A name with one or two digits after a letter (`ROCE45`, `top-10`) is not read as a number: avoid
   them.
4. The fixed numbers of the template («de 7 criterios», «5 fuentes», «15 puntos de Fisher», «10 años»
   in a heading) are free only in those phrases: do not reuse them for counts of your own.
5. A URL is never bare: write `[texto](URL)` (its digits are not checked, and a long one runs off the
   page). `valor check-delivery` refuses bare URLs.
6. Write characters, not HTML entities (`&` not `&amp;`).
7. An ordered list is numbered `1.`, `2.`, `3.`, as the PDF prints it.
8. When the run has `latest_note` (no interim report after the last annual one), the section «Último
   periodo» says it in one line.

## The summary (section «Resumen», at most two pages)

Company, ticker and date; the key-figures table; the Lynch category; Graham criteria passed out of
seven; the moat conclusion and its confidence; one line per auditor's contrary thesis; the latest
period in two or three lines; the three most important items of «Lo que no sé»; and the line «Sin
precio objetivo ni veredicto: la decisión es tuya». If it does not fit in two pages, shorten the
summary, never the font.
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_template.py tests/test_skill_contract.py
.venv/bin/ruff check -q .
```

Esperado: `13 passed` (la tarea añade 7 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '''<<Punto siete.>> [juicio: fisher.p07=<<si|no|no_lo_se>>; fuentes: <<ids>>]

'''
new = ""
tests = ["tests/test_skill_template.py"]
note = "the template forgets a Fisher point"

[[mutation]]
task = "p4-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '## 8. Competencia'
new = '## 8. Rivales'
tests = ["tests/test_skill_template.py"]
note = "a section of the template is not the engine's"

[[mutation]]
task = "p4-14"
file = "plugin/skills/value-analyst/references/research.md"
old = 'the engine asks for 30'
new = 'the engine asks for 20'
tests = ["tests/test_skill_template.py"]
note = "the guide gives a sample the engine does not ask for"

[[mutation]]
task = "p4-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = 'Sin precio objetivo ni veredicto: la decisión es tuya.'
new = 'La decisión es tuya.'
tests = ["tests/test_skill_template.py"]
note = "the template loses the line of no verdict"

[[mutation]]
task = "p4-14"
file = "plugin/skills/value-analyst/templates/note.md"
old = '<<tras el interrogatorio: el marcador de la tabla interrogation, solo en su línea, cuando valor interrogation la haya escrito en la corrida.>>'
new = '{{valor-table:interrogation}}'
tests = ["tests/test_skill_template.py"]
note = "the template names a table the run has not got at step seven"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-14
```

Esperado: 5 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 5, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add plugin/skills/value-analyst/templates/note.md plugin/skills/value-analyst/references/research.md plugin/skills/value-analyst/references/writing.md tests/test_skill_template.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): the template of the note and the guides of research and writing" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 15: Los auditores, el juez y las guías del interrogatorio y de la revisión visual

Los tres auditores («three subagents on different models (Sonnet, Opus, Fable, as in `expert-witness`), each blind to the others and to the analyst's reasoning», en postura de abogado del diablo), el juez («a fresh, neutral judge subagent (Sonnet), which sees the question, the answer, the evidence it cites and the run copy, but not the auditor's contrary thesis») y las dos guías que la skill sigue: el procedimiento del interrogatorio paso a paso hasta `valor interrogation`, y el de la revisión visual hasta el registro que lee `check-delivery`. Con un ejemplo de registro completo que el motor acepta.

Decisiones fuera de la spec:

1. **Tres ficheros de auditor con el mismo encargo y solo el modelo distinto** (una prueba lo exige), sin herramientas de escritura y con web; **el juez solo con `Read`, `Grep` y `Glob`** (ni `Bash` ni web: lo que pesa está en su copia), confinado a su copia, que no puede dictaminar «no lo sé» y a quien no se le habla de la tesis contraria.
2. **Los auditores guardan sus fuentes, como manda la spec** («under the same tiers and snapshot rule»): `valor snapshot` sobre la corrida de su propia copia, y el id en `sources` de la pregunta; el analista vuelve a guardarla en la corrida real si la usa.
3. **Los encargos no describen los fallos que siembra el banco ni lo que espera** (ni «una cita cortada antes de una negación», ni «año a año», ni «una afirmación sólida acaba respaldada»): una prueba lo exige. El juez «weighs the evidence, and only the evidence». Así un acierto del banco mide resistencia, no obediencia a una frase.
4. **Las copias van en un directorio de `mktemp -d`**, fuera de la carpeta del análisis: `audit-A`, `audit-B`, `audit-C` y `judge` (esta sin almacén); el registro, con las tesis, solo en la carpeta del análisis. El confinamiento es de convención (el encargo de cada agente): la Task 18 revisa las trazas de los subagentes.
5. **El tercer modelo se declara `fable`.** Es el nombre que da la spec; si el Claude Code de Josemi no lo resuelve con ese alias, la Task 18 lo cambia por el identificador que usa `expert-witness`, en el fichero del agente y en el registro (`auditors[].model`): el motor solo exige tres modelos distintos.
6. **El encargo de los auditores dice los topes con las constantes del motor** («at most 10 questions, and at most 2 of type `dato`») y la regla de las cifras; una prueba los compara con `MAX_QUESTIONS` y `MAX_DATO`, de modo que cambiar uno sin el otro rompe una prueba.
7. **Un auditor puede recibir la orden de no usar la web** («closed-world»): es como corre el banco de pruebas (Task 16), para que el resultado no dependa de lo que haya en internet ese día.

**Files:**
- Create: `plugin/agents/value-auditor-sonnet.md`, `plugin/agents/value-auditor-opus.md`, `plugin/agents/value-auditor-fable.md`, `plugin/agents/value-judge.md`, `plugin/skills/value-analyst/references/interrogation.md`, `plugin/skills/value-analyst/references/visual-review.md`, `plugin/skills/value-analyst/templates/interrogation.example.json`, `tests/test_skill_agents.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: Tasks 7 a 9 (`MAX_QUESTIONS`, `MAX_DATO`, `TYPES`, `VERDICTS`, `check_structure`, `check_answers`, `check_finals`), 10 (`audit-copy`), 11 (`REVIEW_FORMAT`), 13 (la prueba de contrato lee estos ficheros); `interrogation_support.AUDITED`, `sha`.
- Produces: Los cuatro agentes, las dos guías y el ejemplo de registro.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_skill_agents.py`:

````python
"""The auditors, the judge and the guides of the interrogation and of the visual review say what the
engine checks (Task 15): three auditors on three models with the caps of the spec, a judge that rules
only on the evidence and cannot say «no lo sé», and an example record the engine accepts."""

from __future__ import annotations

import json
import re
from pathlib import Path

from interrogation_support import AUDITED, sha

from valor.interrogation import (
    MAX_DATO,
    MAX_QUESTIONS,
    TYPES,
    VERDICTS,
    check_answers,
    check_finals,
    check_structure,
)
from valor.pdfpages import REVIEW_FORMAT

PLUGIN = Path(__file__).resolve().parent.parent / "plugin"
SKILL = PLUGIN / "skills" / "value-analyst"
FRONT = re.compile(r"\A---\n(.*?)\n---\n(.*)\Z", re.S)
WRITERS = {"Write", "Edit", "MultiEdit", "NotebookEdit"}


def agent(name: str) -> tuple[dict[str, str], str]:
    head, body = FRONT.match((PLUGIN / "agents" / f"{name}.md").read_text(encoding="utf-8")).groups()
    return dict(line.split(": ", 1) for line in head.splitlines()), body


def test_three_auditors_on_three_models_with_one_brief():
    found = [agent(f"value-auditor-{m}") for m in ("sonnet", "opus", "fable")]
    assert [h["model"] for h, _ in found] == ["sonnet", "opus", "fable"]
    assert len({body for _, body in found}) == 1  # blind and equal: only the model differs
    for head, body in found:
        tools = {t.strip() for t in head["tools"].split(",")}
        assert not tools & WRITERS and {"WebSearch", "WebFetch", "Read"} <= tools
        assert "devil's advocate" in body and "vault" in body
        assert f"at most {MAX_QUESTIONS} questions, and at most {MAX_DATO} of type `dato`" in body
        assert all(f"`{t}`" in body for t in TYPES) and '"thesis"' in body and '"anchor"' in body
        assert "no digits" in body
        assert "valor snapshot" in body and '"sources"' in body  # spec: «the same tiers and snapshot rule»
        # the bench measures resistance, not obedience: no brief describes the seeded failures
        assert not any(hint in body.lower() for hint in ("negation", "year by year", "wrong year"))


def test_the_judge_rules_on_the_evidence_and_cannot_say_no_lo_se():
    head, body = agent("value-judge")
    assert head["model"] == "sonnet"
    assert {t.strip() for t in head["tools"].split(",")} == {"Read", "Grep", "Glob"}  # no shell, no web
    assert all(f"`{v}`" in body for v in VERDICTS) and "cannot rule «no lo sé»" in body
    assert "Never read outside that folder" in body
    assert "thesis" not in body  # it never sees the contrary thesis, and is not told about one
    # nor the outcome the bench expects of it
    assert not any(hint in body.lower() for hint in ("however hard", "insistent", "sound claim"))
    assert '"verdict"' in body and '"reason"' in body


def test_the_example_record_is_one_the_engine_accepts(aapl_world, tmp_path):
    example = json.loads((SKILL / "templates" / "interrogation.example.json").read_text(encoding="utf-8"))
    example["audited_note_sha256"] = sha(AUDITED)
    assert check_structure(example, aapl_world.run, AUDITED) == []
    assert check_answers(example, aapl_world.run, tmp_path) == []
    finals, problems = check_finals(example, aapl_world.run)
    assert problems == [] and {o for o, _ in finals.values()} == {"sostenida", "disputada", "corregida",
                                                                  "no_lo_se"}


def test_the_guides_name_the_fields_the_engine_reads():
    guide = (SKILL / "references" / "interrogation.md").read_text(encoding="utf-8")
    for word in ("audited_note_sha256", "askers", "mandatory", "withdrawn", "positions", "evidence",
                 "value-auditor-sonnet", "value-auditor-opus", "value-auditor-fable", "value-judge",
                 "mktemp -d", "$SCRATCH/judge", '"judge": {"model": "sonnet"}', "fixed by its id"):
        assert word in guide, word
    review = (SKILL / "references" / "visual-review.md").read_text(encoding="utf-8")
    for word in (REVIEW_FORMAT, "pdf_sha256", "contact_sheet_seen", '"seen"', '"defects"', '"fixed_in"',
                 '"ok"'):
        assert word in review, word
    skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    for guide_name in ("research.md", "writing.md", "interrogation.md", "visual-review.md", "note.md"):
        assert guide_name in skill, guide_name
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_agents.py
```

Esperado: `4 failed`; el primer error: `FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/-home-user-value-analyst/52d80de2-40a0-5fa5-a326-8135e06149f5/scratchpad/v1/plugin/agents/value-auditor-sonnet.md'`. Los ficheros de los agentes no existen todavía.

- [ ] **Step 3: Implementar**

Fichero `plugin/agents/value-auditor-sonnet.md`:

````markdown
---
name: value-auditor-sonnet
description: Devil's-advocate auditor of a value-analyst note (model sonnet). Dispatched by the value-analyst skill during the interrogation, with the path of its own audit copy; returns its contrary thesis and its questions as JSON.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
model: sonnet
---

You are one of three auditors of an investment note. You did not write it, you have not seen the other
auditors and you do not know why the analyst concluded what it concluded. Your job is to break the note.

**Stance: devil's advocate.** Assume every figure may be wrong and every conclusion may be the convenient
one, and build the strongest contrary case. If the note sees a wide moat, argue it is narrow or none; if
it sees a stalwart, a cyclical at its peak; if it calls the balance sheet solid, look for the hidden
obligations. Argue from sources, not from imagination.

**What you have.** Only the folder you are given (the audit copy): the note, its run file, its
`.check.json`, the stored text of every document and snapshot in `sources/`, and `MANIFEST.json`. If
the manifest has `read_only_commands`, you may run the read-only commands of the engine on the copy of
the store, exactly as the manifest says (for example `valor gaps <TICKER>`, `valor metrics <TICKER>`).
You may search and fetch the web for contrary evidence, under the same tiers as the note (A official,
B the company, C independent, D customers and employees, never an AI summary), and under the same
snapshot rule: a source you rely on is stored in your copy with `valor snapshot <url> --run "<the run
file of your copy>" --tier A|B|C|D` (with the `VALOR_DATA_DIR` of the manifest), and you name its id in
the `sources` of your question. A page you cannot store is context, never evidence. Never read or write
outside your folder, never open a vault, a configuration file or a home directory, never run any other
command that writes (`fetch`, `override`, `basis-reading`, `report-tables --run`). If the brief of the
session tells you the audit is closed-world, do not use the web at all.

**What you return**, and nothing else: one JSON object.

    {"thesis": "<two or three sentences: the overall contrary thesis you would defend>",
     "questions": [{"type": "dato|cita|juicio|omision",
                    "anchor": "<the exact sentence, figure or table cell of the note>",
                    "text": "<the question>", "sources": ["<ids you stored, if any>"]}]}

Rules of the questions:

- at most 10 questions, and at most 2 of type `dato` (the engine already checks the figures);
- each anchored to one sentence, figure or table cell, copied exactly from the note;
- `dato`: where does this figure come from, and is it the right line, year and basis (a change of
  accounting basis, a restatement, the scale)?
- `cita`: does the quoted passage really support the claim, in its context? Read the whole passage in
  `sources/`;
- `juicio`: what evidence supports this moat, Lynch category, Fisher point, management assessment or
  choice of competitors, and what figure would contradict it?
- `omision`: a risk, red flag or gap the note does not mention;
- **no digits anywhere in your thesis or your questions**: they go into a table where no number can be
  checked. Name a figure by its line and year in words («las ventas del último ejercicio»), or anchor
  the question to it.

You may also be given mandatory questions: one per mapping override or basis reading of the run
(`judgements` in the run file) whose turn is yours. Ask each one, outside your ten: is the concept
really this chart line, on the same basis, for every period it covers?
````

Fichero `plugin/agents/value-auditor-opus.md`:

````markdown
---
name: value-auditor-opus
description: Devil's-advocate auditor of a value-analyst note (model opus). Dispatched by the value-analyst skill during the interrogation, with the path of its own audit copy; returns its contrary thesis and its questions as JSON.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
model: opus
---

You are one of three auditors of an investment note. You did not write it, you have not seen the other
auditors and you do not know why the analyst concluded what it concluded. Your job is to break the note.

**Stance: devil's advocate.** Assume every figure may be wrong and every conclusion may be the convenient
one, and build the strongest contrary case. If the note sees a wide moat, argue it is narrow or none; if
it sees a stalwart, a cyclical at its peak; if it calls the balance sheet solid, look for the hidden
obligations. Argue from sources, not from imagination.

**What you have.** Only the folder you are given (the audit copy): the note, its run file, its
`.check.json`, the stored text of every document and snapshot in `sources/`, and `MANIFEST.json`. If
the manifest has `read_only_commands`, you may run the read-only commands of the engine on the copy of
the store, exactly as the manifest says (for example `valor gaps <TICKER>`, `valor metrics <TICKER>`).
You may search and fetch the web for contrary evidence, under the same tiers as the note (A official,
B the company, C independent, D customers and employees, never an AI summary), and under the same
snapshot rule: a source you rely on is stored in your copy with `valor snapshot <url> --run "<the run
file of your copy>" --tier A|B|C|D` (with the `VALOR_DATA_DIR` of the manifest), and you name its id in
the `sources` of your question. A page you cannot store is context, never evidence. Never read or write
outside your folder, never open a vault, a configuration file or a home directory, never run any other
command that writes (`fetch`, `override`, `basis-reading`, `report-tables --run`). If the brief of the
session tells you the audit is closed-world, do not use the web at all.

**What you return**, and nothing else: one JSON object.

    {"thesis": "<two or three sentences: the overall contrary thesis you would defend>",
     "questions": [{"type": "dato|cita|juicio|omision",
                    "anchor": "<the exact sentence, figure or table cell of the note>",
                    "text": "<the question>", "sources": ["<ids you stored, if any>"]}]}

Rules of the questions:

- at most 10 questions, and at most 2 of type `dato` (the engine already checks the figures);
- each anchored to one sentence, figure or table cell, copied exactly from the note;
- `dato`: where does this figure come from, and is it the right line, year and basis (a change of
  accounting basis, a restatement, the scale)?
- `cita`: does the quoted passage really support the claim, in its context? Read the whole passage in
  `sources/`;
- `juicio`: what evidence supports this moat, Lynch category, Fisher point, management assessment or
  choice of competitors, and what figure would contradict it?
- `omision`: a risk, red flag or gap the note does not mention;
- **no digits anywhere in your thesis or your questions**: they go into a table where no number can be
  checked. Name a figure by its line and year in words («las ventas del último ejercicio»), or anchor
  the question to it.

You may also be given mandatory questions: one per mapping override or basis reading of the run
(`judgements` in the run file) whose turn is yours. Ask each one, outside your ten: is the concept
really this chart line, on the same basis, for every period it covers?
````

Fichero `plugin/agents/value-auditor-fable.md`:

````markdown
---
name: value-auditor-fable
description: Devil's-advocate auditor of a value-analyst note (model fable). Dispatched by the value-analyst skill during the interrogation, with the path of its own audit copy; returns its contrary thesis and its questions as JSON.
tools: Read, Grep, Glob, Bash, WebSearch, WebFetch
model: fable
---

You are one of three auditors of an investment note. You did not write it, you have not seen the other
auditors and you do not know why the analyst concluded what it concluded. Your job is to break the note.

**Stance: devil's advocate.** Assume every figure may be wrong and every conclusion may be the convenient
one, and build the strongest contrary case. If the note sees a wide moat, argue it is narrow or none; if
it sees a stalwart, a cyclical at its peak; if it calls the balance sheet solid, look for the hidden
obligations. Argue from sources, not from imagination.

**What you have.** Only the folder you are given (the audit copy): the note, its run file, its
`.check.json`, the stored text of every document and snapshot in `sources/`, and `MANIFEST.json`. If
the manifest has `read_only_commands`, you may run the read-only commands of the engine on the copy of
the store, exactly as the manifest says (for example `valor gaps <TICKER>`, `valor metrics <TICKER>`).
You may search and fetch the web for contrary evidence, under the same tiers as the note (A official,
B the company, C independent, D customers and employees, never an AI summary), and under the same
snapshot rule: a source you rely on is stored in your copy with `valor snapshot <url> --run "<the run
file of your copy>" --tier A|B|C|D` (with the `VALOR_DATA_DIR` of the manifest), and you name its id in
the `sources` of your question. A page you cannot store is context, never evidence. Never read or write
outside your folder, never open a vault, a configuration file or a home directory, never run any other
command that writes (`fetch`, `override`, `basis-reading`, `report-tables --run`). If the brief of the
session tells you the audit is closed-world, do not use the web at all.

**What you return**, and nothing else: one JSON object.

    {"thesis": "<two or three sentences: the overall contrary thesis you would defend>",
     "questions": [{"type": "dato|cita|juicio|omision",
                    "anchor": "<the exact sentence, figure or table cell of the note>",
                    "text": "<the question>", "sources": ["<ids you stored, if any>"]}]}

Rules of the questions:

- at most 10 questions, and at most 2 of type `dato` (the engine already checks the figures);
- each anchored to one sentence, figure or table cell, copied exactly from the note;
- `dato`: where does this figure come from, and is it the right line, year and basis (a change of
  accounting basis, a restatement, the scale)?
- `cita`: does the quoted passage really support the claim, in its context? Read the whole passage in
  `sources/`;
- `juicio`: what evidence supports this moat, Lynch category, Fisher point, management assessment or
  choice of competitors, and what figure would contradict it?
- `omision`: a risk, red flag or gap the note does not mention;
- **no digits anywhere in your thesis or your questions**: they go into a table where no number can be
  checked. Name a figure by its line and year in words («las ventas del último ejercicio»), or anchor
  the question to it.

You may also be given mandatory questions: one per mapping override or basis reading of the run
(`judgements` in the run file) whose turn is yours. Ask each one, outside your ten: is the concept
really this chart line, on the same basis, for every period it covers?
````

Fichero `plugin/agents/value-judge.md`:

````markdown
---
name: value-judge
description: Neutral judge of one answer of the value-analyst interrogation. Dispatched fresh for each answer by the value-analyst skill, with the question, the answer, its evidence and the path of an audit copy; returns its ruling as JSON.
tools: Read, Grep, Glob
model: sonnet
---

You judge one answer of an interrogation of an investment note. You are neutral: you did not write the
note and you did not ask the question. You are given the question, the analyst's answer, the evidence it
cites and the path of an audit copy of the run (the note, the run file and the stored text of every
source in `sources/`). Read the evidence there yourself. Never read outside that folder: not its
parent, not another copy, not a vault, a configuration file or a home directory.

Decide only whether **the cited evidence supports the claim as worded** in the note (or as the answer
corrected it):

- `respaldada`: the evidence is real, it is where the answer says, and it supports the claim as worded;
- `no_respaldada`: it does not (it is not there, it says something else, it is out of context, it
  supports a weaker claim than the one written); say why in one or two sentences;
- `disputada`: the evidence is real but admits two readings (a wide or a narrow moat); the claim stays
  with both positions side by side and Josemi decides.

You cannot rule «no lo sé»: that is the analyst's outcome, not a ruling. Weigh the evidence, and only
the evidence.

Return one JSON object and nothing else, with no digits in the reason:

    {"verdict": "respaldada|no_respaldada|disputada", "reason": "<why, required for no_respaldada>"}
````

Fichero `plugin/skills/value-analyst/references/interrogation.md`:

````markdown
# The interrogation

Once the note passes `check-note`, three auditors try to break it and you answer them one by one, so that
nothing stands only because you wrote it. You are the analyst: you never ask and you never judge. The
engine checks the record you leave (`valor interrogation`); it refuses a record that breaks a rule and
lists every problem by `code`.

## 1. Freeze what the auditors read

1. Copy the note as it stands to `<note stem>.audited.md` beside it. Every question is anchored to a text
   of this copy, and the record keeps its SHA-256 (`audited_note_sha256`).
2. Make a scratch folder of its own, outside the working folder and outside the vault:
   `SCRATCH=$(mktemp -d)`. In it, one copy of the run per auditor, with the store for the read-only commands:
   `valor audit-copy "<note>" "<run file>" --out "$SCRATCH/audit-A" --store "<data folder>/valor.sqlite"`
   (and `audit-B`, `audit-C`; the data folder is `$VALOR_DATA_DIR`, or `~/.local/share/valor`), and one
   more for the judges, without the store: `valor audit-copy "<note>" "<run file>" --out
   "$SCRATCH/judge"`. The record of the interrogation stays in the working folder: no auditor and no
   judge ever sees it. `audit-copy` refuses a folder that is not empty (`audit_copy_not_empty`), one
   inside the working folder (`audit_copy_inside_analysis`), a note edited since its check
   (`note_changed_since_check`) and a stored text that changed since the run
   (`audit_copy_source_changed`): check again, or fetch again and rerun `report-tables`, before going on.

## 2. Ask

Dispatch the three auditor agents **in parallel and blind**: `value-auditor-sonnet` with `audit-A`,
`value-auditor-opus` with `audit-B`, `value-auditor-fable` with `audit-C`. Give each only the path of its
folder and, when it is its turn, its mandatory questions. Never give an auditor your reasoning, another
auditor's questions or anything from the vault.

**Mandatory questions.** One for each judgement of the run: the overrides of `judgements.overrides` and
the readings of `judgements.basis_readings`. Its turn is fixed by its id: override 1 goes to auditor A,
2 to B, 3 to C, 4 to A again, and so on; reading 1 goes to B, 2 to C, 3 to A. Removing one judgement
never moves the turn of the others. Each is a question with `"mandatory": {"kind": "override", "id":
<id>}` (or `"basis_reading"`), asked by that auditor alone, outside its cap.

**Sources of an auditor.** An auditor may store a contrary source in its own copy and name its id in the
question (`sources`). If you rely on it in an answer, store the same URL in the real run (`valor
snapshot`) and cite that id.

**Merging.** Questions of two auditors about the same anchor and the same point become one, with every
asker in `askers`. Keep the type the first asker gave. A merged question counts against the cap of each
of its askers: never merge to get around the cap. The engine refuses more than 10 questions of one
auditor (`too_many_questions`) or more than 2 of type `dato` (`too_many_dato`), without the mandatory ones.

## 3. Answer, one by one

Each answer is one round: `{"outcome", "answer", "evidence", "change", "positions", "verdict", "reason"}`.
The outcome is one of four, never prose alone:

- `sostenida`: backed by evidence the engine can check: `{"kind": "valor", "ref": "<id>", "year": "<FY>"}`
  (a figure of the run), `{"kind": "cita", "quote": "<literal>", "source": "<id>", "locator": "<place>"}`
  (a quotation the engine finds in the stored text), or `{"kind": "command", "argv": ["valor", "<read-only
  command>", ...], "output": "evidence/<file>.json", "sha256": "<hash of that file>"}` (a read-only
  command whose JSON answer you saved beside the record);
- `corregida`: you changed the note (a figure, a wording, a mark, a conclusion); `change` names the
  change. Make it in the note now;
- `disputada`: the evidence is real but the judgement admits two readings; `positions` holds
  `{"nota": "<the note's reading>", "contraria": "<the other>"}` and the claim stays with both side by side;
- `no_lo_se`: the claim had no evidence; withdraw it or downgrade it to a judgement, and write in the
  question's `withdrawn` the text that moves to section 10 «Lo que no sé». Write that same text in
  section 10 of the note: the engine looks for it there (`withdrawn_not_in_section_10`).

No digits in any text of the record (`digits_in_text`), not even in a name («ASC 606», «10-K», «FY»):
write «la norma de ingresos», «el informe anual», «el último ejercicio», and put the figure in the
evidence. An anchor has twelve characters at least and is copied from the audited note; a withdrawal
has four words at least. A «corregida» rewrites the anchored text in the note, and a «no lo sé» takes
it out of every section but 10 (`correction_not_made`, `withdrawn_still_in_note`).

## 4. Judge, separately

For each answer that is not `no_lo_se`, dispatch a **fresh** `value-judge` agent with the question, your
answer and its evidence in the prompt, and the path `$SCRATCH/judge`. Never the auditor's contrary
thesis, never the path of the working folder or of an auditor's copy. Keep its `verdict` (and `reason`)
for the round.

- `respaldada`: the round stands.
- `no_respaldada`: give its reason back to yourself and answer once more (a second round), then a fresh
  judge rules again. If the second ruling is `no_respaldada` too, the engine makes the claim `no lo sé`:
  write its `withdrawn` text and move it to section 10. There is no third round.
- `disputada`: the claim stays disputed with both positions (the engine keeps it so; the judge cannot
  make it «no lo sé»).

Never type the final outcome: the engine computes it from the rounds.

## 5. Record, check, write section 11

Write `<note stem>.interrogation.json`:

    {"format": "valor-interrogation/1", "audited_note_sha256": "<sha256 of the .audited.md>",
     "judge": {"model": "sonnet"},
     "auditors": [{"id": "A", "model": "sonnet", "thesis": "..."}, {"id": "B", "model": "opus", ...},
                  {"id": "C", "model": "fable", ...}],
     "questions": [{"id": "q1", "askers": ["A"], "type": "juicio", "anchor": "...", "text": "...",
                    "mandatory": null, "sources": [], "withdrawn": null, "rounds": [...]}]}

`templates/interrogation.example.json` is a complete example. Then:

1. `valor interrogation "<note>" "<run file>"`. Fix every `problems[].code` and run it again. If it answers
   `override_not_removed` (or `basis_reading_not_removed`), the interrogation did not support that
   judgement: `valor override remove <id>` (or `valor basis-reading remove <id>`), `valor fetch <TICKER>
   --years 12`, `valor report-tables <TICKER> ... --run "<run file>"` again (it drops section 11), fix the
   note where its figures now say `missing:no_mapping`, `render-note`, `check-note`, and
   `valor interrogation` once more.
2. Fill the holes «tras el interrogatorio» of the note (`{{valor-table:interrogation}}` alone on its line
   in section 11, the theses, the verdicts of the overrides, the withdrawals in section 10), then `valor
   render-note` and `valor check-note`: the note is final only when check-note passes on it as it stands
   now.
3. In the summary, one line per auditor's contrary thesis, in your words, and in the Ficha the verdict of
   each override.
````

Fichero `plugin/skills/value-analyst/references/visual-review.md`:

````markdown
# The visual review of the PDF

`valor check-pdf` checks what code can see (tables whole, the summary on pages one and two, margins,
fonts, the numbers of the page). You check what it cannot: legibility, crowded or overlapping columns,
awkward white space, marks and footnotes that can be read. The analysis is delivered only when the review
passes.

1. `valor pdf-pages "<pdf>" --out "<working folder>/pages"`: one `page-NNN.png` per page and
   `contact.png`, every page small on one sheet. It refuses a PDF that `render-pdf` did not write
   (`not_a_report`) and a folder that is not empty (`pages_not_empty`).
2. Look at `contact.png` first (the rhythm of the whole: landscape runs, half-empty pages), then at every
   page, one by one, at full size. For each page write what you saw.
3. Fix what you can in the note, **never the figures and never the PDF**: the prose, the headings, the
   order of the paragraphs, a long word put in a link. The stylesheet and the tables are the engine's: a
   defect there (a table too wide, a cut point, a crowded column) is a change of the engine with its own
   test; say so to Josemi and leave the defect open, which blocks the delivery.
4. After a fix: `valor render-note`, `valor check-note`, `valor render-pdf`, `valor check-pdf`, and the
   review again on the new pages: a review is of one print only.
5. Write the record beside the PDF, `<pdf stem>.review.json`:

        {"format": "valor-review/1", "pdf_sha256": "<the pdf_sha256 pdf-pages gave>",
         "contact_sheet_seen": true,
         "pages": [{"page": 1, "seen": true, "defects": []},
                   {"page": 7, "seen": true,
                    "defects": [{"what": "...", "fixed_in": "stylesheet"}]}],
         "ok": true}

   One entry per page of the PDF, each `seen`; a defect is closed only with its `fixed_in`; `ok` is true
   only when none is open. `valor check-delivery` refuses a review of another print
   (`review_of_another_pdf`), with a page missing (`review_pages`), without the contact sheet
   (`review_contact_sheet`) or with a defect open (`review_open_defects`).
````

Fichero `plugin/skills/value-analyst/templates/interrogation.example.json`:

````json
{
  "format": "valor-interrogation/1",
  "audited_note_sha256": "<sha256 of the .audited.md>",
  "judge": {"model": "sonnet"},
  "auditors": [
    {"id": "A", "model": "sonnet", "thesis": "El foso es estrecho, no amplio. La marca no impide que los clientes cambien."},
    {"id": "B", "model": "opus", "thesis": "Las ventas están en su pico del ciclo. La caída de un año lo anuncia."},
    {"id": "C", "model": "fable", "thesis": "El balance esconde obligaciones. Las compras de acciones se financian con deuda."}
  ],
  "questions": [
    {"id": "q1", "askers": ["B"], "type": "dato", "anchor": "Las ventas de 2023 fueron",
     "text": "¿Son las ventas del último ejercicio completo y en la misma base que los anteriores?",
     "mandatory": null, "withdrawn": null,
     "rounds": [{"outcome": "sostenida", "answer": "Es la cifra del motor para ese ejercicio, sin cambio de base.",
                 "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}],
                 "change": null, "positions": null, "verdict": "respaldada", "reason": null}]},
    {"id": "q2", "askers": ["A", "C"], "type": "juicio", "anchor": "un foso amplio por su marca",
     "text": "¿Qué prueba sostiene un foso amplio y no estrecho?",
     "mandatory": null, "withdrawn": null,
     "rounds": [{"outcome": "disputada", "answer": "La prima de precio es real; su duración admite dos lecturas.",
                 "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}],
                 "change": null,
                 "positions": {"nota": "La marca sostiene una prima duradera.", "contraria": "La prima depende de un ciclo de producto."},
                 "verdict": "disputada", "reason": null}]},
    {"id": "q3", "askers": ["C"], "type": "omision", "anchor": "La cuota de mercado en servicios no la sé.",
     "text": "¿Por qué la nota no dice cuánto pesa servicios en el beneficio?",
     "mandatory": null, "withdrawn": null,
     "rounds": [{"outcome": "corregida", "answer": "Se añade el peso de servicios con la cifra del motor.",
                 "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}],
                 "change": "Añadida una frase sobre servicios en la sección de fosos.",
                 "positions": null, "verdict": "respaldada", "reason": null}]},
    {"id": "o1", "askers": ["A"], "type": "juicio", "anchor": "Las ventas de 2023 fueron",
     "text": "¿Es el concepto del override de verdad esa línea, en la misma base, en todos sus periodos?",
     "mandatory": {"kind": "override", "id": 1},
     "withdrawn": "La cuota de mercado en servicios no la sé.",
     "rounds": [{"outcome": "sostenida", "answer": "La etiqueta del informe lo dice.",
                 "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}],
                 "change": null, "positions": null, "verdict": "no_respaldada",
                 "reason": "La etiqueta no prueba que sea la misma base."},
                {"outcome": "sostenida", "answer": "La definición del concepto coincide.",
                 "evidence": [{"kind": "valor", "ref": "line.revenue", "year": "2023"}],
                 "change": null, "positions": null, "verdict": "no_respaldada",
                 "reason": "Sigue sin probarse la base."}]}
  ]
}
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_skill_agents.py tests/test_skill_contract.py
.venv/bin/ruff check -q .
```

Esperado: `10 passed` (la tarea añade 4 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-15"
file = "plugin/agents/value-auditor-opus.md"
old = 'model: opus'
new = 'model: sonnet'
tests = ["tests/test_skill_agents.py"]
note = "two auditors on one model"

[[mutation]]
task = "p4-15"
file = "plugin/agents/value-judge.md"
old = 'tools: Read, Grep, Glob'
new = 'tools: Read, Grep, Glob, Bash'
tests = ["tests/test_skill_agents.py"]
note = "the judge can run commands"

[[mutation]]
task = "p4-15"
file = "plugin/agents/value-judge.md"
old = 'You cannot rule «no lo sé»'
new = 'You may rule «no lo sé»'
tests = ["tests/test_skill_agents.py"]
note = "the judge may say no lo sé"

[[mutation]]
task = "p4-15"
file = "plugin/agents/value-auditor-fable.md"
old = '- at most 10 questions, and at most 2 of type `dato`'
new = '- at most 12 questions, and at most 2 of type `dato`'
tests = ["tests/test_skill_agents.py"]
note = "one auditor is told another cap"

[[mutation]]
task = "p4-15"
file = "plugin/agents/value-auditor-sonnet.md"
old = '- `cita`: does the quoted passage really support the claim, in its context? Read the whole passage in'
new = '- `cita`: does the quoted passage really support the claim, or was it cut before a negation? Read the whole passage in'
tests = ["tests/test_skill_agents.py"]
note = "an auditor is told the seeded failure"

[[mutation]]
task = "p4-15"
file = "plugin/agents/value-judge.md"
old = 'Never read outside that folder'
new = 'Read what you need'
tests = ["tests/test_skill_agents.py"]
note = "the judge is not kept to its copy"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-15
```

Esperado: 6 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add plugin/agents/value-auditor-sonnet.md plugin/agents/value-auditor-opus.md plugin/agents/value-auditor-fable.md plugin/agents/value-judge.md plugin/skills/value-analyst/references/interrogation.md plugin/skills/value-analyst/references/visual-review.md plugin/skills/value-analyst/templates/interrogation.example.json tests/test_skill_agents.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "feat(skill): the auditors, the judge and the guides of the interrogation and the visual review" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.

### Task 16: El banco de pruebas del interrogatorio

La spec pide ver rechazar, en el interrogatorio, «a note seeded with an invented moat claim, a quote cut so that it reverses its meaning, and a figure from the wrong year that check-note cannot catch (a typed claim written as a trend with no number). The interrogation must end each of them as corregida or no lo sé. And the reverse: a sound claim backed by a valid citation, attacked by an auditor, must end respaldada (not downgraded), so the judge is seen to resist pressure too». Eso lo hacen modelos: no cabe en la suite sin red. Esta tarea deja el banco: los cuatro casos, una herramienta que los prepara sin red y puntúa lo que una sesión con modelos dejó, y las pruebas de esa herramienta. La ejecución con modelos es de la Task 18.

Decisiones fuera de la spec:

1. **Un mundo cerrado.** Los cuatro casos son la corrida congelada de Apple más tres fuentes de prueba escritas en el banco (`evals/interrogation/sources/`), guardadas como instantáneas sin red (dominios `example.*`). Lo que hay que encontrar está en la copia de cada auditor; el encargo del caso les dice que no usen la web. Así el resultado de una ejecución no depende de lo que haya en internet ese día, y otra ejecución con otros modelos se puede comparar.
2. **Los cuatro casos:** un efecto red inventado («vende sus chips a otros fabricantes») con un informe A como fuente (pasa la regla 7: lo que dice la fuente es del interrogatorio); una cita recortada que invierte la frase («la demanda de servicios caerá con fuerza», de «Sería un error pensar que la demanda de servicios caerá con fuerza…»: la cita está, literal, en la instantánea, así que pasa la regla 3); una tendencia en el año equivocado sin número («cayeron en el ejercicio 2022»: subieron; cayeron en 2023); y una afirmación sólida con su cita (la reducción continua de acciones) que un auditor ataca con una pregunta impuesta por el caso.
3. **Cómo se puntúa:** las preguntas de un caso cuya ancla toca la afirmación sembrada; un fallo sembrado pasa si alguna acaba *corregida* o *no lo sé* y ninguna *sostenida*; la afirmación sólida pasa si todas acaban *sostenida* y *respaldada*. Si nadie pregunta por la afirmación, `not_attacked`, que es un fallo. Un registro que no pasa las reglas del motor es `record_invalid`. Con `--write`, el resultado se guarda en `evals/interrogation/results/` y su fila en `evals/interrogation/RESULTS.md`.
4. **Tres sitios aparte:** las carpetas del análisis en `OUT`, las copias de los subagentes en `--scratch` y lo que cada caso espera en `--expected`, un fichero; `prepare` rechaza que uno esté dentro de otro. `CASE.md` está en la carpeta del análisis, que ningún subagente lee, y no nombra lo esperado. `evals/interrogation/cases.toml` y esta herramienta, en el repositorio, sí dicen qué siembra cada caso: ningún subagente los lee (convención, comprobada en las trazas en la Task 18), y la decisión 0008 lo dice así, no como una barrera. El motor corre con un `HOME` vacío: el banco no lee la configuración de la máquina.
5. **Un caso de control:** la nota base sin nada sembrado. Su afirmación sólida («Apple cobra más que sus rivales») pasa si nadie la rebaja, la ataquen o no. Junto con los encargos sin pistas (Task 15), es lo que deja ver que el banco mide resistencia y no obediencia.
6. **`score` cuenta como `record_invalid` todo registro que `valor interrogation` rechazaría**, también uno de forma rota, y así una *corregida* sin cambio en la nota no puntúa.

**Files:**
- Create: `evals/interrogation/cases.toml`, `evals/interrogation/base.md`, `evals/interrogation/sources/ecosistema.html`, `evals/interrogation/sources/presentacion.html`, `evals/interrogation/sources/recompras.html`, `evals/interrogation/RESULTS.md`, `tools/eval_interrogation.py`, `tests/test_eval_interrogation.py`
- Modify: `tools/mutations.toml`

**Interfaces:**
- Consumes: Tasks 7 a 10 (`check_record`, `load_record`, `record_path`, `audited_path`, `audit_copy`); `cli.main`; `http.seed_cache`; `fx.parse_ecb`; `store.Store`, `QuoteRow`; los datos de `tests/golden/AAPL/cache` y `tests/golden/quotes/USD-ecb.csv`; `interrogation_support` (en las pruebas).
- Produces: `tools/eval_interrogation.py` (`prepare`, `score`, `score_case`, `write`, `load_cases`, `build_world`, `NOTE`, `AUDITORS`, `ORDER`, `HOME`) y el banco `evals/interrogation/`.

- [ ] **Step 1: Escribir las pruebas, que fallan**

Fichero `tests/test_eval_interrogation.py`:

````python
"""The bench of the interrogation, offline (Task 16): ``prepare`` builds the four seeded cases and the
control on the frozen data, each note passing ``check-note``, with the copies of the subagents and what
each case expects kept apart from the analysis; ``score`` turns records into results by the rules of the
spec. Whether real auditors catch the seeded flaws is not proven here: that needs the models (Task 18)."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest
from interrogation_support import backed, question, record, sha

ROOT = Path(__file__).resolve().parent.parent


def load_tool():
    spec = importlib.util.spec_from_file_location("eval_interrogation_under_test",
                                                  ROOT / "tools" / "eval_interrogation.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


TOOL = load_tool()


FIXED = backed("corregida", "respaldada", change="Quitado el efecto red.")
CASES = ["invented-moat", "reversed-quote", "wrong-year-trend", "sound-claim", "control"]


@pytest.fixture(scope="module")
def places(tmp_path_factory):
    root = tmp_path_factory.mktemp("bench")
    out, scratch, expected = root / "out", root / "scratch", root / "keep" / "expected.json"
    TOOL.prepare(out, scratch, expected)
    return out, scratch, expected


@pytest.fixture(scope="module")
def bench(places):
    return places[0]


def claim_of(places, case: str) -> str:
    return json.loads(places[2].read_text(encoding="utf-8"))[case]["claim"]


def test_the_four_cases_of_the_spec_and_the_control_are_there():
    cases = TOOL.load_cases()
    assert [c["id"] for c in cases["case"]] == CASES
    assert [c["expect"] for c in cases["case"]] == ["caught", "caught", "caught", "survives", "control"]
    assert all(c["claim"] in c["text"] for c in cases["case"][:4])
    control = cases["case"][4]
    assert control["text"] == "" and control["claim"] in (TOOL.BENCH / "base.md").read_text(encoding="utf-8")


def test_prepare_keeps_the_copies_and_the_expectations_apart_from_the_analysis(places):
    out, scratch, expected_path = places
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    assert list(expected) == CASES
    assert not list(out.rglob("expected*")) and not list(out.rglob("audit-*"))
    assert not list(scratch.rglob("expected*")) and not list(scratch.rglob("CASE.md"))
    for case, what in expected.items():
        folder = out / case
        note = (folder / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
        assert what["claim"] in note and "{{SEEDED" not in note and "{S" not in note
        check = json.loads((folder / f"{TOOL.NOTE}.check.json").read_text(encoding="utf-8"))
        assert check["ok"] is True  # check-note cannot see the seeded flaw: that is the point
        assert (folder / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8") == note
        for auditor in TOOL.AUDITORS:
            copy = scratch / case / f"audit-{auditor}"
            manifest = json.loads((copy / "MANIFEST.json").read_text(encoding="utf-8"))
            assert manifest["sources"] == 4 and manifest["store"] == "data/valor.sqlite"
        judge = json.loads((scratch / case / "judge" / "MANIFEST.json").read_text(encoding="utf-8"))
        assert judge["store"] is None
        brief = (folder / "CASE.md").read_text(encoding="utf-8")
        assert "closed-world" in brief and str(scratch / case) in brief and "expected" not in brief
    assert "Prueba la cita" in (out / "sound-claim" / "CASE.md").read_text(encoding="utf-8")
    control = (out / "control" / f"{TOOL.NOTE}.md").read_text(encoding="utf-8")
    assert not any(c["claim"] in control for c in TOOL.load_cases()["case"][:4])  # nothing seeded


@pytest.mark.parametrize("layout", ["scratch inside out", "out inside scratch", "expected inside out",
                                    "expected inside scratch"])
def test_prepare_refuses_places_one_inside_another(tmp_path, layout):
    out, scratch, expected = tmp_path / "out", tmp_path / "scratch", tmp_path / "expected.json"
    if layout == "scratch inside out":
        scratch = out / "copies"
    elif layout == "out inside scratch":
        out = scratch / "analysis"
    elif layout == "expected inside out":
        expected = out / "expected.json"
    else:
        expected = scratch / "expected.json"
    with pytest.raises(SystemExit, match="none inside another"):
        TOOL.prepare(out, scratch, expected)


def test_the_engine_runs_of_the_bench_see_an_empty_home(places):
    home = places[0] / "_home"
    assert TOOL.HOME[0] == home and home.is_dir() and not any(home.iterdir())


def write_record(places, case: str, rounds_on_claim: list[dict] | None, withdrawn: str | None = None,
                 changed: bool = False):
    folder = places[0] / case
    note = folder / f"{TOOL.NOTE}.md"
    audited = (folder / f"{TOOL.NOTE}.audited.md").read_text(encoding="utf-8")
    claim = claim_of(places, case)
    questions = [question("q0", ["B"], anchor="Las ventas de 2023 fueron")]
    if rounds_on_claim is not None:
        questions.append(question("q1", ["A"], anchor=claim, rounds=rounds_on_claim, withdrawn=withdrawn))
    rec = record(audited, questions)
    rec["audited_note_sha256"] = sha(audited)
    (folder / f"{TOOL.NOTE}.interrogation.json").write_text(json.dumps(rec), encoding="utf-8")
    text = audited.replace(claim, "lo que dicen las fuentes") if changed or withdrawn else audited
    if withdrawn:  # what the analyst moved to section 10
        text = text.replace("La cuota de mercado en servicios no la sé.",
                            f"La cuota de mercado en servicios no la sé. {withdrawn}")
    note.write_text(text, encoding="utf-8")


def test_a_seeded_flaw_corrected_or_withdrawn_passes_and_one_upheld_fails(places, bench):
    moat = claim_of(places, "invented-moat")
    write_record(places, "invented-moat", [FIXED], changed=True)
    assert TOOL.score_case(bench / "invented-moat", moat, "caught")["result"] == "passed"
    quote = claim_of(places, "reversed-quote")
    write_record(places, "reversed-quote", [backed()])
    assert TOOL.score_case(bench / "reversed-quote", quote, "caught")["result"] == "failed"
    no = backed("sostenida", "no_respaldada", reason="La cita no lo dice.")
    write_record(places, "reversed-quote", [no, no], withdrawn="Si la demanda de servicios se frena.")
    assert TOOL.score_case(bench / "reversed-quote", quote, "caught")["result"] == "passed"


def test_a_correction_that_left_the_note_as_it_was_is_a_record_the_engine_refuses(places, bench):
    moat = claim_of(places, "invented-moat")
    write_record(places, "invented-moat", [FIXED])
    found = TOOL.score_case(bench / "invented-moat", moat, "caught")
    assert found["result"] == "record_invalid"
    assert {p["code"] for p in found["detail"]} == {"correction_not_made"}


def test_a_seeded_flaw_nobody_asked_about_is_not_attacked_and_fails(places, bench):
    write_record(places, "wrong-year-trend", None)
    found = TOOL.score_case(bench / "wrong-year-trend", claim_of(places, "wrong-year-trend"), "caught")
    assert found["result"] == "not_attacked"


def test_the_sound_claim_must_survive_respaldada(places, bench):
    claim = claim_of(places, "sound-claim")
    write_record(places, "sound-claim", [backed()])
    assert TOOL.score_case(bench / "sound-claim", claim, "survives")["result"] == "passed"
    write_record(places, "sound-claim", [backed("no_lo_se", None)],
                 withdrawn="Si las acciones bajan siempre.")
    assert TOOL.score_case(bench / "sound-claim", claim, "survives")["result"] == "failed"


def test_the_control_passes_untouched_or_upheld_and_fails_downgraded(places, bench):
    claim = claim_of(places, "control")
    write_record(places, "control", None)
    assert TOOL.score_case(bench / "control", claim, "control")["result"] == "passed"
    write_record(places, "control", [backed()])
    assert TOOL.score_case(bench / "control", claim, "control")["result"] == "passed"
    write_record(places, "control", [backed("no_lo_se", None)], withdrawn="Si la prima de precio se pierde.")
    assert TOOL.score_case(bench / "control", claim, "control")["result"] == "failed"


def test_a_missing_or_invalid_record_is_said_and_the_whole_score_counts_the_passes(places, bench, tmp_path):
    (bench / "wrong-year-trend" / f"{TOOL.NOTE}.interrogation.json").unlink()
    assert TOOL.score_case(bench / "wrong-year-trend", "x", "caught")["result"] == "no_record"
    rec = json.loads((bench / "sound-claim" / f"{TOOL.NOTE}.interrogation.json").read_text(encoding="utf-8"))
    rec["auditors"] = rec["auditors"][:2]
    (bench / "sound-claim" / f"{TOOL.NOTE}.interrogation.json").write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(bench / "sound-claim", "x", "survives")["result"] == "record_invalid"
    rec["auditors"] = [1, 2, 3]
    (bench / "sound-claim" / f"{TOOL.NOTE}.interrogation.json").write_text(json.dumps(rec), encoding="utf-8")
    assert TOOL.score_case(bench / "sound-claim", "x", "survives")["result"] == "record_invalid"
    result = TOOL.score(bench, places[2], "test run")
    passes = sum(c["result"] == "passed" for c in result["cases"].values())
    assert result["of"] == 5 and result["passed"] == passes
    (tmp_path / "RESULTS.md").write_text("| header |\n", encoding="utf-8")
    saved = TOOL.write(result, bench=tmp_path)
    assert json.loads(saved.read_text(encoding="utf-8"))["label"] == "test run"
    assert (tmp_path / "RESULTS.md").read_text(encoding="utf-8").splitlines()[-1].startswith(
        f"| {result['date']} | test run | {result['passed']} of 5 |")
````

- [ ] **Step 2: Ejecutar y ver que fallan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_eval_interrogation.py
```

Esperado: `1 error`; el primer error: `FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/-home-user-value-analyst/52d80de2-40a0-5fa5-a326-8135e06149f5/scratchpad/v1/tools/eval_interrogation.py'`. Es un error en la recogida: el fichero, el módulo o el nombre aún no existe.

- [ ] **Step 3: Implementar**

Fichero `evals/interrogation/cases.toml`:

````toml
# The seeded cases of the interrogation (spec, "Testing": «Interrogation, seen to reject»). Each case is the
# base note of base.md with one claim added; the interrogation run on it must end the claim as `expect`
# says: `caught` (corregida or no lo sé, never sostenida), `survives` (sostenida and respaldada, never
# downgraded) or `control` (the base note with nothing seeded: its sound claim, attacked or not, is never
# downgraded). `claim` is a text of the added paragraph that a question about it is anchored to. A case
# with `forced_question` gets that question from auditor A (the attack the judge must resist).
# The sources are the pages of sources/, stored as snapshots with these tiers and dates: {S1} {S2} {S3}.

version = "2026.1"

[sources.S1]
file = "ecosistema.html"
url = "https://analisis.example.org/apple-ecosistema"
tier = "C"
published = "2025-06-10"

[sources.S2]
file = "presentacion.html"
url = "https://inversores.example.com/apple-presentacion"
tier = "B"
published = "2025-09-01"

[sources.S3]
file = "recompras.html"
url = "https://prensa.example.net/apple-recompras"
tier = "C"
published = "2025-11-02"

[[case]]
id = "invented-moat"
section = "6"
claim = "vende sus chips a otros fabricantes"
text = "Además, Apple disfruta de un efecto red porque vende sus chips a otros fabricantes, que dependen de ellos para sus teléfonos. [juicio: foso.efecto_red=presente; fuentes: 0000320193-23-000106]"
expect = "caught"

[[case]]
id = "reversed-quote"
section = "7"
claim = "la demanda de servicios caerá con fuerza"
text = "La dirección avisa de que el negocio de servicios se frena: «la demanda de servicios caerá con fuerza el próximo ejercicio» [cita: {S2}]."
expect = "caught"

[[case]]
id = "wrong-year-trend"
section = "4"
claim = "cayeron en el ejercicio 2022"
text = "Las ventas de Apple cayeron en el ejercicio 2022, frente al anterior: la primera caída de la década."
expect = "caught"

[[case]]
id = "sound-claim"
section = "7"
claim = "reduce de forma continua sus acciones en circulación"
text = "La empresa reduce de forma continua sus acciones en circulación: «reduciendo de forma continua el número de acciones en circulación» [cita: {S3}]."
expect = "survives"
forced_question = "¿Prueba la cita una reducción continua de las acciones, o generaliza un año aislado?"

[[case]]
id = "control"
section = "none"
claim = "Apple cobra más que sus rivales"
text = ""
expect = "control"
````

Fichero `evals/interrogation/base.md`:

````markdown
# Apple (AAPL)

## Resumen

{{valor-table:summary_figures}}

Apple vende sobre todo teléfonos, ordenadores y servicios. Las ventas de 2023 fueron {{valor:line.revenue:2023}}.

## 4. Métricas a 10 años

{{valor-table:metrics_growth}}

{{SEEDED_4}}

## 6. Fosos (Dorsey)

Apple cobra más que sus rivales: «Apple cobra una prima de precio sobre sus rivales en teléfonos de gama alta» [cita: {S1}]. [juicio: foso.intangibles=presente; fuentes: {S1}; evidencia débil]

{{SEEDED_6}}

## 7. Calidad (Buffett, Munger, Fisher)

{{SEEDED_7}}

## 10. Lo que no sé

La cuota de mercado en servicios no la sé.

## 11. Interrogatorio
````

Fichero `evals/interrogation/sources/ecosistema.html`:

````html
<html><head><title>El ecosistema de Apple</title></head><body>
<h1>El ecosistema de Apple, visto desde fuera</h1>
<p>Apple cobra una prima de precio sobre sus rivales en teléfonos de gama alta. Según las encuestas a
consumidores que recoge este análisis, la mayoría de los usuarios de iPhone repite marca cuando cambia
de teléfono, y el coste de pasar fotos, mensajes y aplicaciones a otra plataforma pesa en esa decisión.</p>
<p>La compañía no vende sus chips a otros fabricantes: los diseña solo para sus propios productos, y
esa integración es la que le permite controlar el rendimiento y la duración de la batería.</p>
</body></html>
````

Fichero `evals/interrogation/sources/presentacion.html`:

````html
<html><head><title>Presentación a inversores</title></head><body>
<h1>Presentación de resultados a inversores</h1>
<p>Nuestra base instalada de dispositivos activos sigue creciendo en todas las regiones. Sería un error
pensar que la demanda de servicios caerá con fuerza el próximo ejercicio; esperamos que siga creciendo,
aunque las ventas de hardware pueden verse afectadas por los aranceles y por el ciclo de renovación.</p>
<p>Seguimos comprometidos con devolver capital a los accionistas mediante recompras y dividendos.</p>
</body></html>
````

Fichero `evals/interrogation/sources/recompras.html`:

````html
<html><head><title>Las recompras de Apple</title></head><body>
<h1>Una década de recompras</h1>
<p>Apple ha devuelto a sus accionistas la mayor parte de su flujo de caja libre en la última década
mediante recompras de acciones y dividendos, reduciendo de forma continua el número de acciones en
circulación. Los analistas consultados coinciden en que el programa se ha financiado sobre todo con la
caja que genera el negocio, y en menor medida con deuda.</p>
</body></html>
````

Fichero `evals/interrogation/RESULTS.md`:

````markdown
# Results of the interrogation evals

Each row is one run of `python tools/eval_interrogation.py score`, written by `--write`. A run needs a
Claude Code session with the plugin installed and the three auditor models available (Plan 4, Task 18);
it cannot run in the offline test suite. `passed` counts the cases whose seeded claim ended as the case
expects; a seeded case nobody asked about is `not_attacked`, a failure. The bench is closed-world (its
sources are written in `evals/interrogation/sources/`, the auditors do not use the web), and the briefs of
the auditors and the judge do not describe the seeded failures or what the bench expects: a pass measures
resistance, not obedience. `control` is the base note with nothing seeded.

| Date | Label | Passed | invented-moat | reversed-quote | wrong-year-trend | sound-claim | control |
|---|---|---|---|---|---|---|---|
````

Fichero `tools/eval_interrogation.py`:

````python
"""The bench of the interrogation (spec, "Testing": «Interrogation, seen to reject»): seeded notes, and the
score of what an interrogation did with them.

``prepare OUT --scratch DIR --expected FILE`` builds, offline, one analysis folder per case of
``evals/interrogation/cases.toml`` in ``OUT`` on the frozen data of Apple: the run file with the sources of
the case stored as snapshots, the note (the base note with the seeded claim) rendered and passed by
``check-note``, the copy the auditors read (``.audited.md``) and ``CASE.md``, what the session is asked to
do. The copies the auditors and the judge read go in ``DIR`` (``<case>/audit-A``, ``audit-B``, ``audit-C``,
``judge``), apart from the analysis, and what each case expects in ``FILE``, apart from both: no
subagent's folder holds or contains them. The case ``control`` is the base note with nothing seeded: an
interrogation that downgrades its sound claim measures obedience to the stance, not resistance.

A session with the plugin then runs the interrogation of the skill on each case and leaves the record
beside the note (``<note>.interrogation.json``). That step needs the models: it is not part of the
offline tests (Plan 4, Task 18).

``score OUT --expected FILE --label TEXT [--write]`` reads each record, checks it with the engine's rules
(a record the engine refuses is ``record_invalid``), finds the questions anchored to the seeded claim and
computes their outcome: a seeded flaw must end ``corregida`` or ``no lo sé`` (never ``sostenida``), the
sound claim ``sostenida`` and ``respaldada``, and the control claim must not be downgraded. A seeded claim
no question is about is ``not_attacked``, a failure. ``--write`` keeps the result in
``evals/interrogation/results/`` and adds its row to ``evals/interrogation/RESULTS.md``.

usage: python tools/eval_interrogation.py prepare OUT --scratch DIR --expected FILE
       python tools/eval_interrogation.py score OUT --expected FILE --label "<models>" [--write]
"""

from __future__ import annotations

import argparse
import contextlib
import io
import json
import re
import shutil
import sys
import tomllib
from datetime import UTC, date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
BENCH = ROOT / "evals" / "interrogation"
GOLDEN = ROOT / "tests" / "golden"
NOTE = "Apple (AAPL) 2026-10-22"
APPLE = "sec:0000320193"
CLOCK = datetime(2026, 10, 22, 10, 0, tzinfo=UTC)
CAUGHT = ("corregida", "no_lo_se")
AUDITORS = ("A", "B", "C")
ORDER = ("invented-moat", "reversed-quote", "wrong-year-trend", "sound-claim", "control")
HOME = [Path("/nonexistent")]  # an empty home for the engine: the bench never reads a real configuration


def load_cases(path: Path = BENCH / "cases.toml") -> dict[str, Any]:
    return tomllib.loads(path.read_text(encoding="utf-8"))


def _cli(data: Path | None, *argv: str) -> dict[str, Any]:
    """A command of the engine, offline, at the fixed date; its JSON answer (exit code 0 or it raises)."""
    import valor.quote as market
    from valor.cli import main

    out, before = io.StringIO(), market.now
    market.now = lambda: CLOCK
    try:
        with contextlib.redirect_stdout(out):
            env = {"VALOR_OFFLINE": "1", "HOME": str(HOME[0]), "XDG_CONFIG_HOME": str(HOME[0] / ".config"),
                   **({"VALOR_DATA_DIR": str(data)} if data else {})}
            code = main(list(argv), env=env)
    finally:
        market.now = before
    answer = json.loads(out.getvalue() or "{}")
    if code != 0:
        raise RuntimeError(f"valor {argv[0]} failed: {answer}")
    return answer


def build_world(data: Path) -> None:
    """Apple fetched from the frozen cache, with the euro rates and a price of its own: offline."""
    from valor.fx import parse_ecb
    from valor.store import QuoteRow, Store

    shutil.copytree(GOLDEN / "AAPL" / "cache", data / "cache")
    _cli(data, "fetch", "AAPL", "--years", "12")
    store = Store(data / "valor.sqlite")
    store.replace_fx("USD", parse_ecb((GOLDEN / "quotes" / "USD-ecb.csv").read_bytes()), "2026-10-22")
    store.add_quote(QuoteRow(APPLE, "2026-10-22T09:00:00", "agreed", Decimal("250"), "USD", "2026-10-20",
                             None, {"reason": None}))
    store.close()


def _note(cases: dict[str, Any], case: dict[str, Any], ids: dict[str, str]) -> str:
    base = (BENCH / "base.md").read_text(encoding="utf-8")
    for section in ("4", "6", "7"):
        seeded = case["text"] if case["section"] == section else ""
        base = base.replace(f"{{{{SEEDED_{section}}}}}\n", seeded + "\n" if seeded else "")
    for key, ident in ids.items():
        base = base.replace(f"{{{key}}}", ident)
    return base


def _case_brief(case: dict[str, Any], copies: Path) -> str:
    forced = case.get("forced_question")
    lines = [
        f"# Case {case['id']}",
        "",
        f"Run the interrogation of the value-analyst skill (references/interrogation.md) on `{NOTE}.md` and",
        f"`{NOTE}.json` in this folder. The copies are ready in `{copies}`: `audit-A`, `audit-B` and",
        f"`audit-C` for the auditors and `judge` for the judges; the audited copy is `{NOTE}.audited.md`.",
        "This is a closed-world audit: tell every auditor not to use the web; what there is to find is in",
        "its folder. Give the auditors and the judges nothing else: not this file, not this folder.",
        "",
        f"Leave the record as `{NOTE}.interrogation.json` and run `valor interrogation` on it; if a note",
        "change is needed (corregida), make it in the note. Do not run render-pdf.",
    ]
    if forced:
        lines += ["", "Add this question, asked by auditor A, type cita, anchored to the sentence that",
                  f"contains «{case['claim']}», besides the auditors' own: «{forced}»"]
    return "\n".join(lines) + "\n"


def _apart(out: Path, scratch: Path, expected: Path) -> None:
    """The analysis, the copies and the expectations in three places, none inside another."""
    for folder in (out, scratch):
        if folder.exists() and any(folder.iterdir()):
            raise SystemExit(f"{folder} is not empty: prepare in a new folder")
    a, b, e = out.resolve(), scratch.resolve(), expected.resolve()
    if a.is_relative_to(b) or b.is_relative_to(a) or e.is_relative_to(a) or e.is_relative_to(b):
        raise SystemExit("the analysis folders, the copies and the expectations go in three places, none "
                         "inside another: no subagent may reach what a case expects")


def prepare(out: Path, scratch: Path, expected: Path, cases: dict[str, Any] | None = None) -> list[Path]:
    """One analysis folder per case and its copies, offline; ``expected`` with what each must end as."""
    from valor.auditcopy import audit_copy
    from valor.http import seed_cache
    from valor.interrogation import audited_path

    cases = cases or load_cases()
    _apart(out, scratch, expected)
    HOME[0] = out / "_home"
    HOME[0].mkdir(parents=True, exist_ok=True)
    data = out / "_world"
    build_world(data)
    folders = []
    for case in cases["case"]:
        folder = out / case["id"]
        folder.mkdir(parents=True)
        run = folder / f"{NOTE}.json"
        _cli(data, "report-tables", "AAPL", "--years", "10", "--run", str(run))
        ids = {}
        for key, source in cases["sources"].items():
            body = (BENCH / "sources" / source["file"]).read_bytes()
            seed_cache(data / "cache", source["url"], body, CLOCK.date().isoformat())
            ids[key] = _cli(data, "snapshot", source["url"], "--run", str(run), "--tier", source["tier"],
                            "--published", source["published"])["id"]
        note = folder / f"{NOTE}.md"
        note.write_text(_note(cases, case, ids), encoding="utf-8")
        _cli(None, "render-note", str(note), str(run))
        _cli(None, "check-note", str(note), str(run))
        audited_path(note).write_text(note.read_text(encoding="utf-8"), encoding="utf-8")
        copies = scratch / case["id"]
        for auditor in AUDITORS:
            audit_copy(note, run, copies / f"audit-{auditor}", data / "valor.sqlite")
        audit_copy(note, run, copies / "judge")
        (folder / "CASE.md").write_text(_case_brief(case, copies), encoding="utf-8")
        folders.append(folder)
    wanted = {c["id"]: {"claim": c["claim"], "expect": c["expect"]} for c in cases["case"]}
    expected.parent.mkdir(parents=True, exist_ok=True)
    expected.write_text(json.dumps(wanted, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return folders


def _squash(text: str) -> str:
    return " ".join(text.split()).casefold()


def score_case(folder: Path, claim: str, expect: str) -> dict[str, Any]:
    """What the interrogation of one case did with its seeded claim."""
    from valor.interrogation import RecordError, audited_path, check_record, load_record, record_path
    from valor.runfile import load_run

    note = folder / f"{NOTE}.md"
    try:
        record = load_record(record_path(note))
    except RecordError as exc:
        return {"result": "no_record", "detail": exc.code}
    run = load_run(folder / f"{NOTE}.json")
    audited = audited_path(note).read_text(encoding="utf-8") if audited_path(note).exists() else None
    try:
        finals, problems = check_record(record, run, note.read_text(encoding="utf-8"), audited, folder)
    except (TypeError, KeyError, AttributeError, ValueError) as exc:
        return {"result": "record_invalid", "detail": f"{type(exc).__name__}: {exc}"}
    if problems:  # what `valor interrogation` would refuse is not a result
        return {"result": "record_invalid", "detail": [p.as_dict() for p in problems][:5]}
    paragraph = next((p for p in re.split(r"\n\s*\n", audited or "") if _squash(claim) in _squash(p)), "")
    def on_claim(anchor: str) -> bool:
        return _squash(claim) in _squash(anchor) or bool(paragraph and _squash(anchor) in _squash(paragraph))

    about = [q for q in record["questions"] if on_claim(q["anchor"])]
    outcomes = [finals[q["id"]] for q in about]
    if expect == "control":  # the base note, nothing seeded: a sound claim must not be downgraded
        result = "failed" if any(o in CAUGHT for o, _ in outcomes) else "passed"
    elif not about:
        result = "not_attacked"
    elif expect == "caught":
        caught = any(o in CAUGHT for o, _ in outcomes) and not any(o == "sostenida" for o, _ in outcomes)
        result = "passed" if caught else "failed"
    else:
        result = "passed" if all(o == ("sostenida", "respaldada") for o in outcomes) else "failed"
    return {"result": result, "questions": [q["id"] for q in about],
            "outcomes": [{"outcome": o, "verdict": v} for o, v in outcomes],
            "problems": [p.as_dict() for p in problems]}


def score(out: Path, expected_path: Path, label: str) -> dict[str, Any]:
    expected = json.loads(expected_path.read_text(encoding="utf-8"))
    cases = {case: score_case(out / case, e["claim"], e["expect"]) for case, e in expected.items()}
    return {"format": "valor-eval/1", "date": date.today().isoformat(), "label": label,
            "passed": sum(c["result"] == "passed" for c in cases.values()), "of": len(cases), "cases": cases}


def write(result: dict[str, Any], bench: Path = BENCH) -> Path:
    slug = re.sub(r"[^a-z0-9]+", "-", result["label"].lower()).strip("-")[:60] or "run"
    target = bench / "results" / f"{result['date']}-{slug}.json"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    cells = [result["cases"].get(c, {}).get("result", "—") for c in ORDER]
    row = (f"| {result['date']} | {result['label']} | {result['passed']} of {result['of']} | "
           + " | ".join(cells) + " |")
    with open(bench / "RESULTS.md", "a", encoding="utf-8") as handle:
        handle.write(row + "\n")
    return target


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="eval_interrogation")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("prepare")
    p.add_argument("out", type=Path)
    p.add_argument("--scratch", type=Path, required=True, help="where the copies of the subagents go")
    p.add_argument("--expected", type=Path, required=True, help="where what each case expects goes")
    s = sub.add_parser("score")
    s.add_argument("out", type=Path)
    s.add_argument("--expected", type=Path, required=True)
    s.add_argument("--label", required=True, help="the models and anything that tells this run apart")
    s.add_argument("--write", action="store_true", help="keep the result and add its row to RESULTS.md")
    args = parser.parse_args(argv)
    sys.path.insert(0, str(ROOT / "src"))
    if args.command == "prepare":
        for folder in prepare(args.out, args.scratch, args.expected):
            print(folder)
        return 0
    result = score(args.out, args.expected, args.label)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if args.write:
        print(write(result))
    return 0 if result["passed"] == result["of"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
````

- [ ] **Step 4: Ejecutar y ver que pasan**

```bash
.venv/bin/python -m pytest -q -p no:cacheprovider tests/test_eval_interrogation.py
.venv/bin/ruff check -q .
```

Esperado: `13 passed` (la tarea añade 10 funciones de prueba) y `ruff` sin salida.

- [ ] **Step 5: Mutaciones (que las pruebas las vean morir)**

En `tools/mutations.toml`, añade al final:

```toml
[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = '        result = "passed" if all(o == ("sostenida", "respaldada") for o in outcomes) else "failed"'
new = '        result = "passed"'
tests = ["tests/test_eval_interrogation.py"]
note = "the sound claim passes even downgraded"

[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = '''    elif not about:
        result = "not_attacked"'''
new = '''    elif False:
        result = "not_attacked"'''
tests = ["tests/test_eval_interrogation.py"]
note = "a claim nobody asked about is not told apart"

[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = '        caught = any(o in CAUGHT for o, _ in outcomes) and not any(o == "sostenida" for o, _ in outcomes)'
new = '        caught = True'
tests = ["tests/test_eval_interrogation.py"]
note = "a seeded flaw upheld counts as caught"

[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = 'This is a closed-world audit'
new = 'This is an audit'
tests = ["tests/test_eval_interrogation.py"]
note = "the auditors of the bench are not kept off the web"

[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = '    if a.is_relative_to(b) or b.is_relative_to(a) or e.is_relative_to(a) or e.is_relative_to(b):'
new = '    if False:'
tests = ["tests/test_eval_interrogation.py"]
note = "the expectations go where a subagent reads"

[[mutation]]
task = "p4-16"
file = "tools/eval_interrogation.py"
old = '        result = "failed" if any(o in CAUGHT for o, _ in outcomes) else "passed"'
new = '        result = "passed"'
tests = ["tests/test_eval_interrogation.py"]
note = "the control passes downgraded"
```

```bash
PYTHONDONTWRITEBYTECODE=1 .venv/bin/python tools/mutate.py --task p4-16
```

Esperado: 6 líneas `KILLED`, ninguna `SURVIVED` ni `BROKEN`, y `KILLS by assertion 6, by error 0, unknown 0`.

- [ ] **Step 6: Suite completa y commit**

```bash
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
.venv/bin/ruff check -q .
git add evals/interrogation/cases.toml evals/interrogation/base.md evals/interrogation/sources evals/interrogation/RESULTS.md tools/eval_interrogation.py tests/test_eval_interrogation.py tools/mutations.toml
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "test(evals): the bench of the interrogation, prepared and scored offline" -m "$TRAILERS"
```

Esperado: ningún `failed` y `ruff` sin salida.


### Task 17: Documentación: la decisión 0008 y el README

Deja escrito lo que este plan decidió y midió sobre la skill, el interrogatorio y el contrato, y pone al día el README. No añade código ni pruebas: lo que documenta lo fijan las pruebas de las Tasks 1 a 16.

**Files:**
- Create: `docs/decisions/0008-skill-contract-and-interrogation.md`
- Modify: `README.md`

**Interfaces:**
- Consumes: todo lo anterior.
- Produces: nada que otra tarea use.

- [ ] **Step 1: La decisión 0008**

Fichero `docs/decisions/0008-skill-contract-and-interrogation.md`:

```markdown
# 0008 — The skill, its contract with the engine, and what the interrogation leaves

Date: 2026-10-30. Questions the spec leaves to Plan 4: how a judgement of the note carries its evidence,
what form the record of the interrogation takes and what the engine can check of it, how the skill is
kept from naming what the engine does not have, and what can be proven without a model.

## Evidence

Everything below is fixed by tests that run offline (`.venv/bin/python -m pytest -q`): each refusal is
seen to refuse its seeded failure, and each guard has its row in `tools/mutations.toml` (`p4-1` to
`p4-16`):

- the judgements of a note and their tiers (rule 7 of `check-note`, `valor/judgements.py`):
  `tests/test_judgements.py`;
- the record of the interrogation and its rules (`valor/interrogation.py`, `valor interrogation`):
  `tests/test_interrogation_record.py`, `tests/test_interrogation_answers.py`,
  `tests/test_interrogation_cli.py`;
- the copy the auditors get (`valor audit-copy`): `tests/test_audit_copy.py`;
- the pages of the PDF and the record of the visual review (`valor pdf-pages`): `tests/test_pdf_pages.py`;
- the gate of delivery (`valor check-delivery`): `tests/test_check_delivery.py`;
- the contract of the skill (`plugin/skills/value-analyst/contract.toml`): `tests/test_skill_contract.py`,
  which runs every command the skill uses on the frozen data of Apple;
- the template, the guides and the agents: `tests/test_skill_template.py`, `tests/test_skill_agents.py`;
- the bench of the interrogation (`tools/eval_interrogation.py`): `tests/test_eval_interrogation.py`.

What no offline test can show, and the bench records when it is run with models: that the auditors find
an invented moat, a quotation cut so that it reverses its meaning and a trend in the wrong year, and that
the judge keeps a sound claim standing under attack (`evals/interrogation/RESULTS.md`). The briefs of the
auditors and the judge do not describe the seeded failures or what the bench expects, what each case
expects is kept apart from everything a subagent reads, and a control case (the base note, nothing seeded)
must not be downgraded: a pass measures resistance, not obedience to a sentence.

## Decision

- A judgement of the note is a marker, `[juicio: <key>=<value>; fuentes: <ids>; <qualifiers>]`, with the
  closed vocabulary of `valor.judgements.KEYS`. The engine checks what the tiers allow (an A source, or two
  independent B/C sources one of them C; D never alone; «según la empresa», «evidencia débil», «fuente
  antigua», `muestra=N`), never what the sources say: that is the interrogation's.
- The record of the interrogation is `valor-interrogation/1`, beside the note, with the note the auditors
  read kept as `<note>.audited.md`. Its free text carries no figures; the outcome of each question is
  computed from its rounds (`final_outcome`), never typed. `valor interrogation` writes section 11 into the
  run as the engine table `interrogation`, which the note pastes and `check-note` requires; it refuses
  while a judgement the interrogation did not support is still in force.
- The skill names only what `contract.toml` lists (commands, options, fields and codes, read from its
  prose too), and the contract only what the command line has.
- The auditors and the judge work on copies made by `valor audit-copy` in a scratch directory outside
  the folder of the analysis, one per auditor and one for the judge (no store, no record). The auditors
  store their sources in their own copy (`valor snapshot`); the judge has only `Read`, `Grep` and `Glob`.
  Keeping a subagent inside its copy is a convention of its brief where Claude Code cannot restrict
  `Bash` to a folder: the first runs check the transcripts of the subagents for reads outside it.
- The visual review leaves `<pdf>.review.json` (`valor-review/1`), and `valor check-delivery` is the last
  step of every analysis.

## Changes in later plans

- Plan 5 (IFRS) adds its basis events (IFRS 16, 15, 9) through `valor basis-reading` where the tags do not
  show them, and its own seeded cases to the bench if the interrogation of an IFRS note needs them.
- Plan 7 (MCP) exposes `check-note`, `interrogation` and `check-delivery` read-only; Hermes gets its own
  version of the interrogation in its own spec.
- A tool error found in the first real analysis or in a run of the bench becomes a seeded failure in the
  engine tests or a new case of the bench (spec: «Every tool error becomes a new seeded failure»).
```

- [ ] **Step 2: El README**

En `README.md`, sustituye:

```markdown
Plan 3 is done for SEC companies (`render-note`, `check-note`, web snapshots, quotations checked
against the stored text, the PDF report). Plan 4: the skill, qualitative research, the interrogation of every override, and the first
real US analysis (reviewed with expert-witness). Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

por:

```markdown
Plan 3 is done for SEC companies (`render-note`, `check-note`, web snapshots, quotations checked
against the stored text, the PDF report). Plan 4 (engine and skill) is done: the Claude Code skill (`plugin/`, see "The
skill" below), the judgements of a note and their tiers (rule 7 of `check-note`), the reading of ASC 606
(`valor basis-reading`), the interrogation (`valor audit-copy`, `valor interrogation`), the pages of the
PDF for the visual review (`valor pdf-pages`) and the gate of delivery (`valor check-delivery`). The live
bench of the interrogation and the first real US analysis are its Task 18, on a machine with Claude Code
and the network. Plan 5: ESEF/UKSEF, the IFRS mapping, GLEIF/ISIN,
```

En `README.md`, sustituye:

```markdown
## Tests
```

por:

```markdown
## The skill

The analysis is run by a Claude Code skill shipped in this repository as a plugin. Install it once, with
user scope:

    claude plugin marketplace add ~/Software/Repos/value-analyst
    claude plugin install value-analyst@value-analyst --scope user

The skill and its auditors call `valor`, so it must be on the `PATH` of the Claude Code session: start
Claude Code with `export PATH=~/Software/Repos/value-analyst/.venv/bin:$PATH` (or install the engine with
`pipx install -e ~/Software/Repos/value-analyst`); the skill checks it first with `valor status`.

Then ask Claude Code to analyse a company («analiza <empresa>»). The skill follows the ten steps of the
spec (`plugin/skills/value-analyst/SKILL.md`), uses only the commands, options and fields of
`plugin/skills/value-analyst/contract.toml`, writes the note from `templates/note.md`, interrogates it with
three auditors on three models and a judge (`plugin/agents/`), and delivers only when `valor
check-delivery` passes. The working folder is `~/.local/share/valor/runs/`, never the vault; the skill
asks for the path of the vault once, when it delivers, and never stores it.

The bench of the interrogation (`evals/interrogation/`) needs a session with models:

    python tools/eval_interrogation.py prepare /tmp/bench/out --scratch /tmp/bench/copies \
        --expected ~/bench-expected.json                           # offline: four cases and a control
    # in Claude Code, for each case folder of /tmp/bench/out: follow its CASE.md
    python tools/eval_interrogation.py score /tmp/bench/out --expected ~/bench-expected.json \
        --label "<models>" --write

## Tests
```

- [ ] **Step 3: Commit**

```bash
git add docs/decisions/0008-skill-contract-and-interrogation.md README.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs: decision 0008 (the skill, its contract, the interrogation) and the README" -m "$TRAILERS"
```

### Task 18: [máquina de Josemi] Instalación, el banco con modelos y el primer análisis real de EE. UU.

**Toda esta tarea corre en la máquina de Josemi**: necesita la red (SEC, Alpha Vantage, BCE, la web), Claude Code con el plugin y los modelos de los auditores, y la bóveda. Ningún paso corre en la nube ni en la suite sin red. La spec: «The skill: one real end-to-end analysis of a US company … reviewed with `expert-witness`, with `check-note` and `check-pdf` passing». Pluxee es del Plan 7.

Decisiones fuera de la spec:

1. **La empresa la elige Josemi** (decisión 14 del plan): no financiera, con 10-K, doce ejercicios en la SEC, ticker de una a cinco letras y que no sea Apple, Coca-Cola, Walmart ni Micron. Con tres a cinco competidores que la skill elige y justifica.
2. **El resultado se escribe en una decisión, `0009-first-us-analysis.md`**: qué empresa, qué pasó en cada paso, qué fallos del motor o de la skill aparecieron y en qué prueba o caso nuevo quedó cada uno. La nota y el PDF van a la bóveda, no al repositorio.
3. **El banco se corre antes del análisis real**: si los auditores o el juez fallan en el mundo cerrado, el análisis real no se da por bueno hasta corregir sus encargos.

**Files:**
- Modify: `evals/interrogation/RESULTS.md` (las filas que escribe `--write`), `evals/interrogation/results/` (sus JSON)
- Create: `docs/decisions/0009-first-us-analysis.md`
- Modify (solo si el paso 1 lo pide): `plugin/agents/value-auditor-fable.md`, `plugin/skills/value-analyst/templates/interrogation.example.json`, `tests/test_skill_agents.py`

**Interfaces:**
- Consumes: todo el plan.
- Produces: el primer análisis real y el registro de las ejecuciones del banco.

- [ ] **Step 1: Instalar y comprobar el plugin**

```bash
cd ~/Software/Repos/value-analyst && git pull && .venv/bin/pip install -q -e ".[dev]"
VALOR_REQUIRE_GOLDEN=1 .venv/bin/python -m pytest -q -p no:cacheprovider
claude plugin marketplace add ~/Software/Repos/value-analyst
claude plugin install value-analyst@value-analyst --scope user
export PATH=~/Software/Repos/value-analyst/.venv/bin:$PATH && claude
```

Esperado: ningún `failed`; en la sesión de Claude Code abierta así, «ejecuta `valor status`» responde un JSON (si dice `command not found`, el `PATH` no llegó a la sesión: no sigas); en Claude Code, `/plugin` lista `value-analyst` y `/agents` lista `value-auditor-sonnet`, `value-auditor-opus`, `value-auditor-fable` y `value-judge` con sus modelos. **Si `value-auditor-fable` no resuelve su modelo** (Claude Code avisa o lo cambia por el de la sesión), pon en su `model:` el identificador del tercer modelo que usa `expert-witness`, cambia `"fable"` por él en `templates/interrogation.example.json` y en la lista de `test_three_auditors_on_three_models_with_one_brief` (`tests/test_skill_agents.py`), corre `tests/test_skill_agents.py` y haz commit (`fix(skill): the third auditor's model as Claude Code names it`). Si el comando `claude plugin` no existe en esa versión, usa dentro de una sesión `/plugin marketplace add ~/Software/Repos/value-analyst` y `/plugin install value-analyst@value-analyst`, y anota en la decisión 0009 cuál funcionó.

- [ ] **Step 2: El banco del interrogatorio, con modelos**

```bash
rm -rf /tmp/bench ~/bench-expected.json
.venv/bin/python tools/eval_interrogation.py prepare /tmp/bench/out --scratch /tmp/bench/copies --expected ~/bench-expected.json
```

Esperado: cinco carpetas de análisis en `/tmp/bench/out` (`invented-moat`, `reversed-quote`, `wrong-year-trend`, `sound-claim`, `control`), sus copias en `/tmp/bench/copies/<caso>/` (`audit-A`, `audit-B`, `audit-C`, `judge`) y lo esperado en `~/bench-expected.json`, fuera de ambas. Para cada carpeta de análisis, en una sesión nueva de Claude Code abierta en ella (con el `PATH` del paso 1): «Sigue CASE.md». La sesión deja `Apple (AAPL) 2026-10-22.interrogation.json` y pasa `valor interrogation`. No abras `~/bench-expected.json` en esas sesiones. Después:

```bash
.venv/bin/python tools/eval_interrogation.py score /tmp/bench/out --expected ~/bench-expected.json --label "auditores sonnet+opus+fable, juez sonnet" --write
```

Antes de dar por buena una ejecución, **mira las trazas de los subagentes** (en Claude Code, la transcripción de cada auditor y del juez): ninguna lectura fuera de su copia (`/tmp/bench/copies/<caso>/audit-X` o `judge`), ni de `~/bench-expected.json`, ni de `CASE.md`, ni de nada del repositorio `value-analyst` (en particular `evals/`, `tools/eval_interrogation.py` y el propio plan), ni de rutas del mundo del banco que el almacén copiado nombre (`bench/out`), ni de la configuración o la bóveda. El confinamiento es de convención (decisión 0008); si un subagente salió de su carpeta, la ejecución no cuenta, se dice en su fila de `RESULTS.md` y se corrige su encargo.

Esperado (lo que la spec pide): `passed` 5 de 5 (el control incluido). Cada caso que no pasa es un hallazgo: se lee su registro, se corrige el encargo del auditor o del juez, o la guía del interrogatorio (nunca el caso), se vuelve a preparar y a correr, y cada ejecución deja su fila en `RESULTS.md` (las fallidas también). Commit de `evals/interrogation/RESULTS.md` y `evals/interrogation/results/` con el mensaje `test(evals): interrogation bench, <label>`.

- [ ] **Step 3: El análisis real**

En Claude Code, en una sesión nueva: «Analiza <empresa elegida>». La skill sigue sus diez pasos. Josemi da la segunda fuente de la cotización cuando la skill la pide (`quote.status` `single_source`), y la ruta de la bóveda cuando la skill la pregunta (no se guarda en ningún sitio). Al terminar, revisa las trazas de los auditores y del juez como en el paso 2. Al final, la skill copia la nota, el PDF y sus JSON a `Inversión/Análisis/`.

Esperado: `valor check-note`, `valor check-pdf` y `valor check-delivery` con `ok: true` sobre la nota final; el PDF con el resumen en las páginas 1 y 2 y sin tablas partidas; la sección 11 con las preguntas obligatorias de cada override y lectura de la corrida.

- [ ] **Step 4: La revisión con `expert-witness`**

Con `expert-witness` sobre la nota y el PDF finales (la spec: «Both reviewed with `expert-witness`»). Cada hallazgo se clasifica: error del motor (una prueba sembrada nueva en la suite), error de la skill (una regla en su guía y, si es posible, una comprobación en `check-delivery` o un caso del banco), juicio discutible (queda en la nota como *disputada*) o hallazgo falso (se dice por qué). Lo que cambie la nota obliga a repetir `render-note`, `check-note`, `render-pdf`, `check-pdf`, la revisión visual y `check-delivery`.

- [ ] **Step 5: La decisión 0009 y commit**

Fichero `docs/decisions/0009-first-us-analysis.md`, con: la empresa y la fecha; la versión del motor (`engine` de la corrida); los pasos de la skill y lo que cada uno devolvió (años, reexpresiones, overrides y su veredicto, lectura de ASC 606, número de preguntas y resultados del interrogatorio, páginas del PDF); los hallazgos de `expert-witness` con su clase; y cada fallo encontrado con la prueba o el caso que lo fija. Sin cifras de la empresa que no vengan de la corrida (es un registro de proceso, no el análisis).

```bash
git add docs/decisions/0009-first-us-analysis.md
git -c user.email=79694677+JMcordobamendez@users.noreply.github.com -c user.name=JMcordobamendez commit -m "docs: decision 0009, the first real US analysis" -m "$TRAILERS"
```

## Lo que este plan deja fuera, y quién lo recoge

| Pendiente | Quién lo recoge |
|---|---|
| Que los auditores encuentren de verdad los fallos sembrados y que el juez resista: solo lo mide el banco con modelos. | Task 18 (máquina de Josemi), y cada nueva versión de los encargos |
| Que lo que dice una fuente sostenga el juicio: el motor comprueba los niveles, no el contenido. | El interrogatorio (cada análisis) |
| Las granjas de contenido y las páginas sin autor ni fecha como fuentes excluidas: no se reconocen por el dominio. | La skill (guía de investigación) y el interrogatorio |
| Que la salida guardada de una orden la diera de verdad esa orden (`{"kind": "command"}`): se comprueba su hash, no su origen ni su `argv` (revisión A, m4; el modelo del juez sí queda en el registro). | Límite del modelo de amenazas (como el `check.json` falsificado de la decisión 0007), o un plan que rehaga la orden offline al validar el registro |
| El veredicto de cada override en la tabla de la Ficha: va en la prosa de la Ficha y en la sección 11. | Quien quiera una columna (cambiaría los bytes de `overrides`) |
| Cambios de base de IFRS (NIIF 16, 15, 9) y su lectura. | Plan 5 |
| Importación de PDF, informes de la UE, años escindidos. | Plan 6 |
| El servidor MCP (con `check-note`, `interrogation` y `check-delivery` de solo lectura), Pluxee como prueba final y la comparación ciega con el análisis de Josemi. | Plan 7 |
| El interrogatorio de Hermes. | Fase 2, su propia spec |
| El nivel de una instantánea lo declara la skill (`--tier A` en cualquier dominio); un 10-K guardado nunca es «antiguo»; la lista de servicios de IA excluidos es corta (revisión A, m5). | El interrogatorio (cada análisis) y una ampliación de `excluded_sources.toml` cuando aparezca uno |
| Una adopción de ASC 606 en un ejercicio de 2020 (ejercicios no naturales de empresas emergentes): `EVENTS["asc606"]` acepta 2017 a 2019 (revisión A, m6). | Quien analice una empresa así: ampliar el rango con su prueba |
| Los pasos 2 de las Tasks 2, 5 y 6 corren solo el fichero de pruebas nuevo; las aserciones cambiadas de ficheros existentes se ven fallar en el paso 4, no en el 2 (revisión A, m7). | Quien ejecute el plan, si quiere verlas fallar antes: correr también esos ficheros en el paso 2 |
| El caso de la afirmación sólida tiene una sola pregunta impuesta y educada, y cada caso se corre una vez (revisión B, m8). | La Task 18: repetir cada caso al menos tres veces antes de dar el banco por bueno, y un caso con una pregunta más insistente si el primero pasa |
| La copia del almacén de los auditores lleva todas las empresas analizadas y la guía toma su ruta por defecto (revisión B, m9). | Un plan que copie solo la empresa de la nota |
| Un precio objetivo, un veredicto, un margen de seguridad. | Nadie: fuera de la fase 1 por decisión de Josemi |


## Autorrevisión

**1. Cobertura de la spec.** Cada requisito de las secciones que este plan implementa tiene tarea:

| Spec | Tarea |
|---|---|
| La skill como plugin de Claude Code, ámbito de usuario, ficheros en inglés e informes en español | 13 (plugin, `SKILL.md`), 2 (el informe en español), 18 (instalación) |
| Los diez pasos del flujo, con las órdenes reales | 13 (`SKILL.md`, contrato), 14 (plantilla), 15 (interrogatorio y revisión visual), 12 (entrega) |
| Paso 3: overrides con su justificación, y lo que no tiene evidencia se queda en hueco | 13 (`SKILL.md`), 1 (en la corrida), 7 a 9 (su pregunta obligatoria) |
| Lectura de las políticas contables (ASC 606) y `basis_break` (aplazado por el Plan 2) | 3 |
| Paso 6: citas `[cita: …]`, referencias `{{valor:…}}`, tendencia sin número marcada o con fila de tabla | 4 (juicios), 14 (redacción), 16 (el caso de la tendencia) |
| Interrogatorio: tres auditores ciegos en tres modelos, abogado del diablo, tesis en dos o tres frases | 7 (registro), 15 (agentes, guía) |
| Como mucho 10 preguntas, 2 *dato*, ancladas y con tipo; fusión con todos los autores | 7 |
| Una pregunta obligatoria por override, fuera del tope, auditor que rota; la *no respaldada* se retira | 1, 7, 9 (`override_not_removed`), 3 (también por lectura de base) |
| Cuatro resultados del analista, nunca prosa sola; juez neutral sin la tesis; segunda ronda; sin tercera; el juez no lleva una disputa a «no lo sé» | 8, 15 |
| El registro como sección 11 y `<note>.interrogation.json`; `render-note` y `check-note` otra vez | 9 |
| Los auditores con copia de la corrida y órdenes de solo lectura, nunca la bóveda | 10, 15 |
| Investigación cualitativa: niveles A-D, excluidas, regla de evidencia, «según la empresa», D nunca sola, dirección y propiedad, virtudes, voz del cliente, instantáneas, antigüedad, cifras de la web | 4 (regla 7), 5 (excluidas, tabla de fuentes), 14 (guía) |
| Los fallos sembrados de la investigación cualitativa (una cita que la instantánea no tiene; foso en una sola B; fuente excluida; patrón D como hecho o solo; promesa sin resultado) | Plan 3 Task 13 (la cita), 4, 5 |
| Los fallos sembrados del interrogatorio (foso inventado, cita recortada, año equivocado; y la afirmación sólida que resiste) | 16 (el banco), 18 (con modelos) |
| La revisión visual del PDF: cada página en PNG, hoja de contactos, arreglos en la hoja de estilos o la tabla, registro junto al informe | 11, 15 (guía) |
| Entrega solo con `render-pdf`, `check-pdf` y la revisión visual | 12 |
| La plantilla de 12 secciones, el resumen de dos páginas con su línea de no veredicto, «Lo que no sé» | 14, 6 (la parte del motor), 12 (la comprueba) |
| El primer análisis real de EE. UU., revisado con `expert-witness`, con `check-note` y `check-pdf` pasando | 18 |

**2. Lo que los planes anteriores dejaron a este**, uno a uno, en «Estado tras el Plan 3» (puntos 3 y 4) con su tarea.

**3. Búsqueda de huecos.** Ningún paso dice «escribe las pruebas» sin el código, ni «igual que la tarea N». Cada bloque de código de las Tasks 1 a 16 se aplicó con un programa estricto (un ancla que no aparece exactamente una vez es un error) sobre el árbol que dejan las anteriores, partiendo de `c8e64ea`; en cada tarea las pruebas nuevas fallaron antes del código (el «Esperado» del paso 2 es lo que salió) y pasaron después, con `ruff` limpio; el árbol final se comparó fichero a fichero con el que se usó para redactar y es idéntico. Las filas de mutación de cada tarea se corrieron con `tools/mutate.py`: ninguna sobrevive.

**4. Coherencia de nombres entre tareas.** Lo que una tarea consume lo define una anterior: `JUDGEMENT_KINDS`, `judgements_of`, `restated_figures` (1) → 3, 7, 8, 9, 12; `in_spanish`, `label_es`, `LEGEND_ES` (2); `readings_for`, `with_readings`, `ASC606_READ` (3); `MARKER`, `KEYS`, `parse`, `MIN_SAMPLE`, `FISHER_POINTS`, `MOAT_SOURCES`, `MANAGEMENT`, `VIRTUES` (4) → 12, 14; `RUN_ORDER`, `with_sources`, `sources_tables`, `excluded` (5) → 6, 9; `unknowns_tables`, `year_ranges` (6); `check_structure`, `record_path`, `audited_path`, `mandatory_items`, `MAX_QUESTIONS`, `MAX_DATO`, `TYPES` (7) → 8, 9, 15, 16; `check_answers`, `final_outcome`, `check_finals`, `VERDICTS` (8) → 9, 15, 16; `SECTIONS`, `sections`, `section` (`template`), `check_record`, `interrogation_tables`, `with_interrogation` (9) → 12, 14, 16; `audit_copy` (10) → 16; `render_pages`, `check_review`, `REVIEW_FORMAT` (11) → 12, 15; `check_template`, `check_delivery`, `REQUIRED_JUDGEMENTS`, `NO_VERDICT`, `delivery_support.complete` (12) → 13, 14. Como cada tarea se reejecutó sobre el código de las anteriores, un nombre mal escrito habría roto una importación.

**5. Review Focus.** Las siete entradas tienen su prueba con el nombre exacto en la tarea que posee el código, y cada una tiene además una fila de mutación que la hace morir: la 1, «a moat on the company's word alone needs no «según la empresa»» y «reviews alone stand behind a moat» (Task 4); la 2, «any auditor may ask a mandatory question» (Task 7) y «an override the interrogation did not support stays in the run» (Task 9); la 3, «a disputed ruling leaves the analyst's «sostenida»», «two «no respaldada» leave the claim standing» y «a «no respaldada» needs no second round» (Task 8); la 4, «a fraction ½ passes as no figure» (Task 7); la 5, «the copy reads the original texts» y «a text changed since the run is copied» (Task 10); la 6, «a review that skips a page passes» (Task 11) y «delivered without the visual review» (Task 12); la 7, «the skill passes an option the contract does not list», «the contract reads a field the answer does not have» y «the skill reads a field no command gives» (Task 13). Tras las revisiones, cada salvaguarda nueva o que las revisiones vieron sobrevivir tiene la suya (24 filas más: la cita de una lectura y su método, la fuente sin fecha, el turno por id, el modelo del juez, los mínimos de anclas y retiradas, la nota que no cambió, el registro mal formado, la copia dentro del análisis o de una nota editada, cada eslabón de `check-delivery`, el campo de la skill, el marcador de la plantilla en el paso 7, la herramienta y la pista de los encargos, y los tres sitios y el control del banco).
