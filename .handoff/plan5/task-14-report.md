# Tarea 14 (Plan 5): la línea de órdenes para empresas ESEF — informe

Rama `feat/plan5-t14`, partiendo de b718f9a. Pruebas rojas primero (18 fallos esperados, confirmados), luego el código del plan.

## Puerta
- pytest completo (`VALOR_REQUIRE_GOLDEN=1`): `5301 passed in 486.76s (0:08:06)`.
- `ruff check`: sin salida.
- `mutate --task p5-14`: 16 filas KILLED (las 14 del plan y 2 mías); `KILLS by assertion 14, by error 2, unknown 0`.
- Cada `old` de `tools/mutations.toml` aparece exactamente una vez en su fichero (comprobado con tomllib).
- `git status` limpio al terminar; temp root borrado.

## Adaptaciones al plan
1. **`.more` de GLEIF**: `by_isin` devuelve `Candidates`. `_find_identifier` lee `records.more` antes de cortar `[:10]`; si es True, `ambiguous` es True y la salida lleva `"more": true` y una `note` ("GLEIF has more candidates than these: the list is not whole"). `_fetch_esef` trata `records.more` como ambiguo (no elige el único LEI listado). La anotación de `by_isin` pasa de `list[LeiRecord]` a `Candidates` (`src/valor/gleif.py`). Prueba nueva: `test_find_by_isin_says_when_gleif_has_more_candidates_than_it_listed`. Dos filas de mutación nuevas (una por `find`, otra por `fetch`).
2. **User-Agent propio y ESEF sin petición a la SEC**: prueba nueva `test_the_esef_client_has_its_own_user_agent_and_an_esef_fetch_makes_no_sec_request`. Comprueba `USER_AGENT` sin contacto, que `_open_fetcher` lo usa y difiere del de la SEC, y espía `CachedFetcher.get` durante un `fetch` ESEF en línea: ninguna URL de `sec.gov` y todas con el UA del ESEF.
3. `SourceRefused` y `AmbiguousCompany`: el plan no los tocaba; `main` ya los trata y no hizo falta cambiar nada. `fetch_esef` ya re-lanza `SourceRefused`.
4. Los anclajes de `_analysable` y de los comandos de lectura coincidieron con el código tras la Tarea 12 (`ctx.mapping_for`); todas las sustituciones del plan se aplicaron con una sola coincidencia, sin cambios. Los nombres de pruebas son los del plan más las dos nuevas (20 en `test_esef_cli.py`).

## Filas de otras tareas re-ancladas (mismo nombre e intención)
Las sustituciones del plan eliminaron cinco anclajes. Cada fila se ha re-anclado y se ha ejecutado su tarea completa:
- `10` "valor metrics ignores the stored quote": `facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)` pasa a `facts = _facts(ctx, company)` en `old` y `new`. KILLED (`task 10: KILLS by assertion 103, by error 7, unknown 0`).
- `11` "valor graham reads figures of every source": `old` `facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)` pasa a `facts = _facts(ctx, company)` (tras `minimum = _min_revenue(args)`). KILLED (`assertion 55, error 3, unknown 0`).
- `20` "a module outside the readers and supporters names a line": `old` `'"not_fetched"'` pasa a `'"not_fetched", f"{ref!r}'` (y `new` a `'"provisions", f"{ref!r}'`), porque `_linked` añade otro `"not_fetched"`. KILLED (`assertion 7, error 0, unknown 0`).
- `final` "I1: stale chart/mapping versions are never refused": `old` `    if stored != (ctx.chart.version, mapping.version):` pasa a las dos líneas `    if stored != (ctx.chart.version, mapping.version) or (others is not None and (` / `            others.get("chart_version"), others.get("mapping_version")) != stored):`; `new` sigue `    if False:`. KILLED.
- `final` "I1: metrics reads stale data": `facts = ctx.store.facts(company.company_id, source=Source.SEC_XBRL)` pasa a `facts = _facts(ctx, company)` en `old` y `new`. KILLED (`final: KILLS by assertion 44, by error 5, unknown 0`).

## Commits
- 80ed74e feat(cli): find and fetch ESEF companies, with a 20-F as their cross-check
- 2903a57 test(mutations): task 14 rows, and re-anchor five rows on _facts and _analysable

## Ronda de correcciones (revisión de la Tarea 14)
Commits: el de código `fix(cli): task 14 review ...` y el de filas de mutación/informe.

- **F1**: `except SourceRefused: raise` antes de cada `except FetchError` en `_find_identifier`, `_fetch_esef` (alrededor de `gleif.record`) y `cmd_find` (búsqueda en el registro). Sale con el código `fetch` y exit 1, igual que el camino de la SEC. Tres pruebas, más una que compara con el rechazo de la SEC; tres filas.
- **F2**: `--primary` sin `--sec` es un error `usage` con exit 2 (como se dictaminó; los demás `usage` de la CLI salen con 1), comprobado antes de cualquier petición, también en un segundo `fetch` con enlace guardado. Prueba y fila.
- **F3**: `find` se construye con `sec=False`; `_sec_ready` solo en la ruta de ticker o nombre. `find <ISIN|LEI>` funciona sin contacto; `find EJM` sin contacto da `config`. Prueba y dos filas. La fila del plan "an ESEF fetch without a 20-F asks for the SEC contact" se re-ancló (p5-14): `old` pasa a `build_context(config, sec=args.func not in (cmd_fetch, cmd_find))` y `new` a `sec=args.func is not cmd_find`.
- **F4**: dos empresas ESEF guardadas con un ticker dan `ambiguous` (exit 2, con los LEI) en `fetch`; una sola sigue ganando a la SEC. Prueba y fila.
- **F5**: la prueba mostró el defecto (un 20-F con mapeo US GAAP se leía `stale_data`). Ahora el enlazado se compara con `ctx.mapping_for(other).version`. Prueba y fila. La fila `final` "I1: stale chart/mapping versions are never refused" se re-ancló: `old` incluye ahora la nueva condición de tres líneas, `new` sigue `if False:`; KILLED.
- **F6**: contract.toml: `find` ya no dice "never fails" y lista `gleif_unreadable`, `esef_unreadable`, `esef_foreign_url`, `usage`, `config`, `fetch`; `fetch` gana los tres códigos `gleif_*`/`esef_*`. Ambos con `modules = ["gleif.py", "esef/client.py"]` para el contrato.
- **Huecos de pruebas**: fila para `_documents` (con prueba directa de que salen los documentos del 20-F) y prueba más fila de que `_facts(interim=True)` devuelve solo las cifras propias.

Puerta: pytest completo `5311 passed in 462.29s (0:07:42)`; ruff sin salida; `mutate --task p5-14` `KILLS by assertion 24, by error 2, unknown 0` (26 filas, todas KILLED); `mutate --task final` `KILLS by assertion 44, by error 5, unknown 0`; todos los `old` aparecen una vez (2036 filas); `git status` limpio.
