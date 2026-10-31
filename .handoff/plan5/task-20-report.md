# Informe Task 20 (documentación: decisión 0010 y README)

Rama feat/plan5-t20, sobre 5f2f8eb. Ficheros: `docs/decisions/0010-esef-ifrs.md` (nuevo), `README.md`. No se tocan SKILL.md, contract.toml, references/research.md ni los tests de skill. Sin filas de mutación (el mapa del plan lo dice).

## Adaptaciones respecto al texto del plan (todas contrastadas con el código)
1. README, límites del Plan 5: añadidos el falso positivo de financiera cautiva (sin override), `--primary` sin `--sec` = error de uso (exit 1) y `ambiguous` por ticker compartido en `fetch`.
2. README, párrafo de Plan 5: la frase «sin contacto SEC» se precisa: `find`/`fetch` por LEI o ISIN no lo necesitan (salvo `fetch --sec`); por nombre o ticker, `find` sí (`cmd_find`, `_sec_ready`). `find` por ISIN informa `more` (cli.py `_find_identifier`).
3. Decisión, «Two sources»: añadido `--primary` sin `--sec` = usage, exit 1 (`_fetch_esef`).
4. Decisión, financieras: añadido que solo se lee la última fecha de balance (scope.py).
5. Decisión, GLEIF: `find` por ISIN/LEI sin contacto SEC, `more`, `fetch` por ISIN con varios LEI = `ambiguous` exit 2, y que de un 20-F enlazado solo cruza el CIK a la tabla `identity` (cli.py `_identity`).
6. Decisión: nuevo punto «SourceRefused detiene la ejecución» (cli.py, http.py).
7. Decisión, segundo fetch: ticker en dos empresas ESEF = `ambiguous` exit 2 (cli.py `cmd_fetch`); se dice «pídelo por LEI» (el ledger menciona también `sec:<CIK>`, no lo escribí por no verlo resuelto en el código).
8. Decisión, límites: ejemplo concreto del falso positivo (`LoansAndAdvancesToCustomers`, scope.py y su test).
9. Decisión, «Frozen data»: nueva subsección «How Task 21 is run» con los comandos exactos de `tools/capture_esef.py` (NAME LEI --as-of --terms [--max-mb]; rechaza `--terms` vacío o con `<`/`>`, presupuesto 3 MB) y `tools/capture_golden.py` (TICKER [--document] [--as-of]; contacto en `VALOR_SEC_USER_AGENT`; MIN_YEAR 2017), paradas (FINDING, términos, 20-F sin años desde 2019), `VALOR_REQUIRE_ESEF_GOLDEN=1`, y los residuales R2 (directorio `.capture-*` oculto tras SIGKILL: borrar a mano, no commitear) y R1 (fallo doble al restaurar).
10. Decisión: nueva sección «Residuals accepted during implementation» con los residuales parqueados del ledger (T5, T6, T11, T9, T16).
11. Fecha/versiones (mapping_ifrs 2026.5, chart 2026.3, migración 4) tal cual el plan; las versiones comprobadas en los .toml. La migración 4 no la verifiqué línea a línea en store.py (se fía del plan y del ledger).

## Puerta
- pytest completo (VALOR_REQUIRE_GOLDEN=1): 5355 passed, 34 skipped in 554.34s (0:09:14)
- ruff: sin salida
- mutate: no aplica (sin filas p5-20)
- ningún test comprueba los docs (tests/test_documents.py es del lector de documentos, no de docs)
