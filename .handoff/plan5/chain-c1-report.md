# Informe de la cadena C1 (Plan 5, Tasks 1 a 4)

Árbol: /home/user/wt-c1, rama feat/plan5-c1. Cada tarea se aplicó tal cual está escrita en el plan, con las pruebas en rojo primero (confirmado el error de importación esperado en cada una) y un commit por tarea.

## Task 1: mapeo IFRS
- Adaptaciones: ninguna; todos los "sustituye" anclaron a la primera.
- Pruebas: 18 passed (`test_chart_closure.py` + `test_mapping_ifrs.py`). ruff sin salida.
- Mutaciones p5-1: 6 KILLED; "KILLS by assertion 6, by error 0, unknown 0".
- Commit: 6984876.

## Task 2: normalizador ESEF
- Adaptaciones: ninguna.
- Pruebas: 8 passed (`test_normalise_ifrs.py`). ruff sin salida.
- Mutaciones p5-2: 7 KILLED; "by assertion 6, by error 1, unknown 0" (coincide con lo esperado).
- Suite completa tras la Task 2 (VALOR_REQUIRE_GOLDEN=1): 5080 passed in 435.71s.
- Commit: 77beded.

## Task 3: lector xBRL-JSON
- Adaptaciones: ninguna.
- Pruebas: 21 passed (`test_esef_report.py`). ruff sin salida.
- Mutaciones p5-3: 10 KILLED; "by assertion 10, by error 0, unknown 0".
- Commit: 24d17d7.

## Task 4: filings.xbrl.org
- Adaptaciones: ninguna.
- Pruebas: 25 passed en `test_esef_client.py` (46 junto con `test_esef_report.py`). ruff sin salida.
- Mutaciones p5-4: 11 KILLED; "by assertion 10, by error 1, unknown 0".
- Suite completa tras la Task 4: 5126 passed in 436.56s.

## Comprobaciones comunes
- Comprobación de `tools/mutations.toml` (cada `old` aparece exactamente una vez): 1905 filas, 0 incorrectas tras la Task 4.
- `git status` limpio tras cada mutate. Sin bytecode en los commits.
