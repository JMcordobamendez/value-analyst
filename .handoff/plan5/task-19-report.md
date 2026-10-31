# Task 19 - La skill aprende las empresas ESEF (informe)

Rama feat/plan5-t19. Pruebas en rojo primero (2 fallos: la frase de volver a bajar una empresa ESEF y el
punto «officially appointed mechanism» de la guía), después la implementación.

## Hecho
- `SKILL.md`: paso 1 (find por nombre, ticker, ISIN o LEI), paso 2 (fetch ESEF por LEI con `--ticker`,
  `--isin`, `--sec`, `--primary`; `reports`, `ignored`, `cross_check`), huecos (anclas, `note_only`),
  lecturas ifrs15/ifrs9 y `reading_wrong_standard`, cotización a mano de acciones europeas, tabla de
  identidad.
- `contract.toml`: versión `2026.5`; lecturas nuevas de `find`, `fetch` y `gaps`; palabras del motor
  `note_only`, `narrower_than`, `not_indexed`.
- `references/research.md`: fuentes europeas (informe financiero anual, gobierno corporativo y
  retribuciones, artículo 19 del MAR, participaciones significativas, mecanismo oficialmente designado).
- Pruebas: el contrato corre `find`, `fetch --sec` y `gaps` sobre el mundo ESEF inventado; frase fija de
  volver a bajar; la prueba de la guía cambia «come with Plan 5» por los puntos nuevos.
- Filas de mutación `p5-19`: 7 (las 5 del plan y 2 mías: `more` y `not_indexed`), todas KILLED.

## Adaptaciones respecto al plan (el código manda)
1. `find` del contrato: no se pone `errors = []`; se conserva la lista actual (gleif_unreadable,
   esef_unreadable, esef_foreign_url, usage, config, fetch). Los códigos gleif_*/esef_* de `fetch` (Task 14)
   no se duplican.
2. `find` por ISIN o LEI no necesita contacto con la SEC; `more` (GLEIF tiene más candidatos) y `note` se
   dicen en la skill; `more`, `esef_search` y `gleif` son `optional_reads`.
3. `candidates.reason` es `not_indexed` (no `source_unavailable:not_indexed` del plan), y se añade
   `not_indexed` al vocabulario del motor.
4. `--primary` sin `--sec` es `usage` (exit 1); las opciones ESEF sobre un registrante SEC también son
   `usage`; el exit 2 queda para la empresa ambigua.
5. En `fetch` por ticker con dos empresas ESEF guardadas: `ambiguous`; se pide por LEI (y las órdenes
   sobre lo guardado aceptan `sec:<CIK>` para el 20-F).
6. SourceRefused (403/429 de filings.xbrl.org, GLEIF o SEC) para la ejecución: la skill lo dice sin citar
   `fetch` entre comillas (un span `fetch` cambia el comando en curso para la prueba del contrato).
7. Ficha: un identificador ausente es «—»; una empresa ESEF enlazada muestra el CIK de su 20-F; solo cruza
   el CIK.
8. La prueba de contrato lleva los imports en el orden que pide ruff.
9. Frases que filas de otras tareas fijan (`p4-13`: «`valor find` gave `total` 0»; `p4-14`: «This plan
   analyses US filers (SEC).») se conservan tal cual, con texto añadido alrededor, para no tocar esas filas;
   se comprobó que siguen MATADAS (28 y 28).
10. No se ha tocado `docs/decisions/0010-esef-ifrs.md` ni `README.md`.

## Puerta
- pytest completo: 5356 passed, 34 skipped (VALOR_REQUIRE_GOLDEN=1).
- ruff: sin salida.
- mutate p5-19: KILLS by assertion 7, by error 0, unknown 0. También p4-13 y p4-14: 28 y 28 por aserción.
- 2079 filas de mutación, todas con `old` exactamente una vez; `git status` limpio.

## Ronda de correcciones (revision .handoff/plan5/task-19-review.md, los diez hallazgos)
1. ALTO: SKILL.md dice una vez, en el paso 2, que tras `fetch <LEI> --sec <TICKER>` el ticker pasa a ser
   ambiguo (exit 2) en todos los comandos de lectura, que no hay que preguntar a Josemi y que se usa el LEI
   (`sec:<CIK>` solo mira el 20-F); `<TICKER>` de los pasos siguientes significa ese identificador.
   Prueba: `test_after_sec_the_ticker_is_ambiguous...` (corre `accounts EJM` y comprueba exit 2) + fila.
2. `sec:<CIK>` no vale para `fetch` (`not_found`, probado); el parrafo de fetch lo dice.
3. `unsupported_query` en errores de find y fetch (con `sec/client.py` en sus modules); `run_file` en
   snapshot (lo destapo la prueba nueva). Mensaje de cli/sec: "X is not a valid ISIN (bad check digit)",
   mismo codigo. Nueva prueba del contrato que revisa los codigos de ERROR_CODES de las excepciones que
   levantan los modulos de cada comando.
4. "the Ficha says why" fuera: se cita `cross_check.chosen_by` (anadido a reads) y se dice que la tabla no da
   el motivo.
5. Razon del candidato: `source_unavailable:not_indexed`; codigo de error de fetch: `not_indexed`.
6. research.md: "This plan analyses US filers (SEC). European ESEF filers come in the paragraph below." (se
   conserva la frase de la fila p4-14); tier A solo desde el mecanismo, B en la web de la empresa.
7. La frase del `total` 0 / PDF pasa al paso 1, conservando "`valor find` gave `total` 0" (fila p4-13 sin
   re-anclar, sigue MATADA).
8. `valor fx <CCY>...`. 9. Aviso de `esef_search`/`gleif` en la cabecera del paso 1, vale siempre.
10. `tests/test_skill_esef_claims.py` (8 pruebas que ejecutan el motor y fijan la frase de la skill:
   --primary sin --sec, SourceRefused, solo cruza el CIK, "—", ambiguedad tras --sec, razon, ISIN malo,
   registro no consultado, fx). Las dos filas duplicadas (opcion y campo) se sustituyen por filas con
   sentido; 18 filas p5-19 en total. Nota: `ambiguous (exit code 2)` va partido en dos lineas para no
   duplicar el ancla de una fila de p4-13.

Puerta: pytest 5365 passed, 34 skipped (VALOR_REQUIRE_GOLDEN=1); ruff sin salida; mutate p5-19 "KILLS by
assertion 18, by error 0, unknown 0"; p4-13 y p4-14: 28 y 28 por aserccion; 2096 filas, todas con `old`
una sola vez; git status limpio.
