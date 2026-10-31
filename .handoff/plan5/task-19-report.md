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
