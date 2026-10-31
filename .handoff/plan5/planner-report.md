# Plan 5 (ESEF/UKSEF e IFRS) — informe del planificador

Plan: `docs/superpowers/plans/2026-10-31-value-analyst-plan5-esef.md` (rama `feat/plan5-plan`, base `2713d3c`).
21 tareas: 20 sin red, verificadas, y la 21 **[red]**.

## Tareas (una línea cada una)

1. Mapeo IFRS (`data/mapping_ifrs.toml`, `load_ifrs`, `load_for`, `note_only_lines`) sobre el mismo plan de cuentas.
2. Normalizador: forma `ESEF`, motivos `note_only` y `other_currency:<u>`, efecto de tipo de cambio IFRS sin mapear.
3. Lector de xBRL-JSON (`esef/report.py`): hechos planos, fin exclusivo, nulos, repetidos, prefijos por espacio de nombres, fin y etiqueta del ejercicio, consolidado/matriz/sin etiquetar.
4. Cliente de filings.xbrl.org (`esef/client.py`) y `identifiers.py` (LEI/ISIN con control); un informe por ejercicio, gemelos comparados.
5. Paquete del informe (`esef/package.py`): etiquetas, definiciones y anclas `wider-narrower`, con límites.
6. GLEIF (`gleif.py`): ISIN→LEI, registro, ISIN de un LEI.
7. Financieras fuera de la SEC por sus propios estados (`esef/scope.py`, `data/financial_concepts.toml`); un emisor de vales no lo es.
8. NIIF 16 desde las etiquetas (`basis.py`, evento por norma).
9. NIIF 15 y 9 como lecturas citadas (`readings.py`) y las notas de base de un emisor IFRS (`report.basis_extra`).
10. Almacén, migración 4: `gap.detail` y búsqueda por LEI/ISIN.
11. `fetch_esef` (`esef/pipeline.py`): el pipeline entero en una transacción, conflictos de gemelos, huecos con su prueba, XHTML guardado.
12. Emisores IFRS de la SEC (20-F) dentro de alcance; `Context.mapping_for`.
13. Precedencia entre dos fuentes (`precedence.py`): año entero de una fuente, contraste línea a línea, conflicto con los dos valores, nunca entre monedas.
14. CLI: `find` por ISIN/LEI/nombre, `fetch` por LEI/ISIN con `--sec`, `--primary`, `--isin`, `--ticker`; lecturas sobre las cifras primarias; User-Agent propio.
15. Métricas NIIF 16: sin principal etiquetado, FCF desconocido; capex ancho IFRS.
16. Tabla del motor `identity` en la Ficha (norma, LEI, ISIN, CIK, fuentes) y textos nuevos de «Lo que no sé».
17. Recorte de datos congelados (`esef/fixtures.py`) y `tools/capture_esef.py`.
18. Pruebas doradas ESEF (`tests/test_esef_golden.py`, `tests/golden/esef/SOURCES.md`): se saltan sin datos; `VALOR_REQUIRE_ESEF_GOLDEN=1` las exige.
19. La skill: `SKILL.md`, `contract.toml` (probado también sobre una empresa ESEF) y la guía de investigación europea.
20. Decisión `0010-esef-ifrs.md` y README.
21. **[red]** Captura de Inditex, Diageo y Unilever (ESEF) y de los 20-F DEO y UL; comprobación a mano de las cifras; pruebas doradas con las dos puertas; filas `p5-21`.

## Mapa de paralelismo (comprobado contra ficheros y anclas)

1 → 2 → 3 → 4; después, a la vez: 5, 6, 7, 10, 8 → 9, 13, 15. La 11 tras 5, 7, 8 y 10 (y 1–4). La 12 tras 9. **9 → 12 → 14 → 16 es una cadena por `cli.py`** (cada una ancla en lo que deja la anterior). La 14 tras 11, 12, 13 y 6. La 16 tras 14; 17 y 18 tras 14; 19 tras 16; 20 al final de las offline; 21 la última. Ficheros compartidos que se unen a mano (solo añaden): `tools/mutations.toml` y `tests/esef_support.py`; además `tests/test_chart_closure.py` (1 → 8 → 9), `contract.toml` (9 → 14 → 19), `tests/test_pipeline_cli.py` (12 → 14), `esef/client.py` (4 → 14), `report.py` (9 → 16).

## La captura (Task 21, [red])

- Qué: ESEF de Inditex (`549300TTCXZOGZM2EY83`), Diageo (`213800ZVIELEA55JMJ32`) y Unilever (`549300MKFYEKVRWML317`) con `tools/capture_esef.py <NOMBRE> <LEI> --as-of <día> --terms "<términos leídos ese día>"`; 20-F de Diageo (`DEO`) y Unilever (`UL`) con `tools/capture_golden.py`. Nada de Pluxee ni Sodexo.
- Endpoints: `https://filings.xbrl.org/api/entities/<LEI>/filings` (todas las páginas), cada `json_url`, `package_url` y el `report_url` del informe más reciente; `https://api.gleif.org/api/v1/lei-records/<LEI>` y `/isins`; la SEC como en el Plan 1.
- Presupuesto: 3 MB por empresa ESEF (la herramienta rechaza más), < 12 MB en total. Recorte: todos los hechos numéricos (también dimensionales), sin hechos de texto; taxonomía del paquete sin informe ni imágenes; texto del informe más reciente.
- Licencia: términos de filings.xbrl.org y GLEIF leídos el día y escritos en cada `CAPTURED.txt` (opción obligatoria); si no permiten guardar extractos en un repositorio privado, se para y se avisa a Josemi.
- Necesita: red, User-Agent de la SEC (solo para los 20-F), los PDF publicados para comprobar a mano ≥ 8 cifras por empresa en `SOURCES.md`.

## Decisiones tomadas

Empresas de prueba (Inditex, Diageo, Unilever + 20-F DEO/UL: el año de adopción de NIIF 16 solo se ve en un 20-F, 2019 de Unilever); un informe ESEF se ordena por su fin de ejercicio, no por su día de subida; lista `note_only` en la tabla IFRS y solo para ESEF; `other_currency` en vez de `not_tagged`; empresa en dos fuentes = dos filas enlazadas, primaria por omisión ESEF; financieras por elementos de sus estados; NIIF 16 por etiquetas, NIIF 15/9 por lecturas; tabla `identity` en toda corrida; puerta aparte `VALOR_REQUIRE_ESEF_GOLDEN`; User-Agent propio para filings.xbrl.org y GLEIF; el rastreo de instancias pre-iXBRL de la SEC y el segundo adaptador de cotizaciones no entran (en «Lo que este plan deja fuera»). Decisión nueva `0010` (la `0009` queda para el Plan 4, Task 18).

## Qué está probado sin red

Las Tasks 1–20 se escribieron en una copia de trabajo y se reejecutaron tal como están escritas, con un aplicador estricto, sobre una copia limpia de `2713d3c`: en cada tarea las pruebas nuevas fallaron antes del código y pasaron después (salvo la 18, que se salta sin datos), `ruff` limpio, y las 94 filas de mutación `p5-1`…`p5-19` mueren todas; el árbol final es idéntico al de redacción y la suite entera pasa con `VALOR_REQUIRE_GOLDEN=1` (5256 pruebas recogidas frente a 5060 de base; las doradas ESEF, saltadas). Todo con datos inventados en los formatos publicados. **No probado**: que los nombres IFRS de la tabla sean los que usan las empresas reales y que la API real tenga hoy la forma de la decisión 0002: es la Task 21.
