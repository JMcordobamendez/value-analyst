# Revisión Task 10 (migración 4 del almacén, `detail` en `gap`, búsqueda por LEI/ISIN)

Rama `feat/plan5-t10` frente a `feat/plan5`, worktree `/home/user/wt-t10`.

## Veredicto: APROBADA

El código de `src/valor/store.py`, las pruebas nuevas y las filas de mutación coinciden con el Paso 3, 4 y 5 de la Task 10 (comprobado línea a línea contra el diff). No hay defectos bloqueantes. Hay 3 observaciones menores (0 críticas, 0 altas, 0 medias, 3 bajas), ninguna exige cambios.

## Qué verifiqué por mi cuenta

- Migración de una base v3 real: construí una base con el `store.py` de `feat/plan5` (versión 3) con empresas y un hueco, y la abrí con el código nuevo. Pasa a versión 4, conserva las empresas y el hueco, y el hueco devuelve `detail == {}`. Una segunda apertura no migra otra vez (idempotente). La columna `detail` queda en `gap`.
- Transacción: forcé una migración 4 que falla a mitad (ALTER válido y luego un SELECT sobre una tabla inexistente). Resultado: `OperationalError`, `user_version` sigue en 3 y la columna `detail` NO queda añadida. Es decir, la migración corre entera dentro de `BEGIN`/`COMMIT` y se deshace.
- Compatibilidad con SEC: los huecos de SEC (sin `detail`) se guardan como `'{}'` y se leen como `{}`. El único consumidor externo de `gaps()` es `src/valor/cli.py:314`, que lo vuelca a JSON; un `dict` es serializable, no se rompe nada. La búsqueda por CIK, company_id y ticker no cambia (la consulta solo añade `OR lei/isin`, y el ticker sigue como segunda fase).
- Inyección SQL: todo va parametrizado (`?`); probé `' OR 1=1 --` y `x'; DROP TABLE company;--`: devuelven `None` y la tabla sigue intacta.
- Las pruebas fallan con una implementación errónea: las 4 mutaciones mueren, y además veo que `test_a_company_is_found...` cubre mayúsculas/minúsculas, espacios, el prefijo `lei:` (por company_id) y el ISIN inexistente.

## Hallazgos

1. **Baja** — `src/valor/store.py:325-329`. Referencia vacía con LEI/ISIN guardado como cadena vacía. Evidencia: con una empresa insertada con `lei=''`, `isin=''`, `company('')` y `company('  ')` devuelven esa empresa (antes devolvían `None`). Hoy ninguna fuente guarda `''` (los adaptadores usan `None`), por lo que es teórico. Arreglo opcional: `... OR (? != '' AND (lei = ? OR isin = ?))`, o normalizar `''` a `None` en `upsert_company`. No bloquea.
2. **Baja** — `src/valor/store.py:327-329`. LEI o ISIN duplicado en dos empresas: `LIMIT 1` devuelve una cualquiera sin avisar (probé dos empresas con el mismo LEI/ISIN: devolvió `sec:2`, orden no definido). Los tickers sí lanzan `AmbiguousCompany` en el mismo método. Un LEI/ISIN debería ser único, así que el caso es improbable, y el plan copia exactamente este SQL. Arreglo opcional: no hay índice único sobre `lei`/`isin`; si se quiere robustez, contar coincidencias y lanzar `AmbiguousCompany`. Tampoco hay prueba de duplicados ni de que el `company_id` exacto gane (el `ORDER BY company_id = ? DESC` no tiene fila de mutación; quitarlo no rompería ninguna prueba). Se puede dejar para una tarea posterior.
3. **Baja** — `tests/test_store_esef.py`, última prueba. La comparación es contra el valor guardado tal cual: un LEI guardado en minúsculas no se encuentra (la búsqueda sube a mayúsculas, el dato no). Los LEI de GLEIF/ESEF vienen en mayúsculas, así que no afecta hoy.

## Las dos mutaciones que mueren por error

Las filas 3 y 4 (`ISIN` y minúsculas) mueren con `AttributeError` y no con un `assert`: la prueba hace `s.company(ref).name`, y cuando la búsqueda devuelve `None` explota en `None.name`. Veredicto: aceptable. El plan mismo espera exactamente `KILLS by assertion 2, by error 2, unknown 0`, el fallo es determinista y causado por la mutación (la búsqueda no encuentra la empresa), no por un fallo accidental ajeno. Sería más limpio `assert s.company(ref) is not None` primero, pero no es necesario. Las filas son significativas: cada una anula una rama distinta (JSON de salida, JSON de entrada, columna `isin`, normalización a mayúsculas).

## Cifras de la puerta (vistas por mí)

- `tests/test_store.py tests/test_store_esef.py`: 39 passed (el plan espera 39).
- `ruff check -q --extend-exclude .handoff .`: sin salida (exit 0).
- `tools/mutate.py --task p5-10`: 4 KILLED, 0 SURVIVED/BROKEN; `KILLS by assertion 2, by error 2, unknown 0`.
- Comprobación de unicidad de `old`: 1934 filas, 0 incorrectas (cada `old` aparece exactamente una vez).
- `git status --short`: limpio al terminar. Borré `/home/user/tmp-rv10`. Suite completa omitida por encargo.

## Re-revisión (head 0cf7565)

Veredicto: **APROBADA**. Los 3 hallazgos anteriores quedan corregidos; 1 observación nueva baja, sin bloqueo.

Verificado:
- Referencia en blanco: `_code` devuelve `None` para vacío/espacios; `company('')` y `company('  ')` dan `None`; al guardar, `lei=''`/`isin='  '` se almacenan como `None` (prueba y mutación propias).
- Duplicados: con dos empresas con el mismo LEI o ISIN, `company()` lanza `AmbiguousCompany` con `matches` de 2 (en cualquier capitalización). El `company_id` exacto gana por una primera consulta aparte (`company_id = ? OR cik = ?`, `ORDER BY company_id = ? DESC`), antes de mirar LEI/ISIN; cubierto también el caso company_id frente a CIK igual.
- Normalización: se recorta y sube a mayúsculas al escribir (`upsert_company`) y al buscar.
- Sin regresiones SEC: la consulta por company_id/CIK es la anterior sin cambios, el ticker sigue de tercera fase; comprobé `brk b` y CIK `1` en una base real y las pruebas de ticker/AmbiguousCompany del repositorio pasan.
- Filas de mutación: las 2 reescritas siguen guardando lo mismo (rama ISIN; normalización en la búsqueda) y se añaden 4 más (blanco, ambigüedad, prioridad del id, normalización al escribir). Las 8 mueren por aserción (ya no hay muertes por error).

Observación nueva (baja, no bloquea) — `src/valor/store.py` migración 4 / `company()`: filas antiguas con LEI/ISIN en minúsculas guardadas antes de este cambio NO se encuentran (comprobado: fila con `lei='abc123'` insertada a mano, `company('ABC123')` y `company('abc123')` devuelven `None`). Ningún adaptador actual guarda minúsculas y la migración 4 no las normaliza. Arreglo opcional: comparar `upper(trim(lei))` en la consulta, o añadir un `UPDATE company SET lei=NULLIF(upper(trim(lei)),''), isin=...` al SCHEMA_V4 (las migraciones de Plan 5 aún no se han publicado).

Cifras: `tests/test_store.py tests/test_store_esef.py`: 44 passed (incluye las pruebas de ticker/AmbiguousCompany del store); ruff sin salida; `mutate --task p5-10`: 8 KILLED, `KILLS by assertion 8, by error 0, unknown 0`; comprobación de `old` único: 1938 filas, 0 incorrectas; `git status` limpio; temp root borrado.
