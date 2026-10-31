# Informe Task 11: fetch_esef

Estado: DONE.

- Aplicado tal cual el plan: `src/valor/esef/pipeline.py`, ampliación de `tests/esef_support.py` (anclaje: final del fichero tal como lo dejó la Task 6, sin cambios previos), `tests/test_esef_pipeline.py` (13 pruebas) y 9 filas `p5-11` añadidas al final de `tools/mutations.toml`.
- Rojo comprobado: sin `pipeline.py`, la colección falla con ModuleNotFoundError.
- Adaptaciones: ninguna. El código del plan ya usa las interfaces revisadas (ReportError, SourceRefused, ClientError, `.code`), y las 13 pruebas pasan sin cambios.
- No se ha tocado ninguna fila de mutación de otras tareas; las filas existentes siguen encontrando su `old` exactamente una vez (1990 filas comprobadas, 0 fallos).

Puerta:
- Suite completa: 5264 passed in 462.66s.
- ruff: sin salida.
- mutate p5-11: 9 KILLED; KILLS by assertion 7, by error 2, unknown 0.
- git status limpio tras mutate.

## Ronda de correcciones (revisión task-11-review.md)

1. Atomicidad: la prueba falla ahora tras empezar a escribir (derive roto), con almacén y carpeta de documentos nuevos; comprueba que la empresa y los ficheros existían en ese momento y que después no quedan ni empresa, ni hechos, ni documentos, ni ficheros. Filas: `store.atomic()` -> `contextlib.nullcontext()` y `_remove_created(created)` -> `pass`, ambas KILLED.
2. SourceRefused: se relanza en los dos `try` de `_store_run` (paquete e informe XHTML); pruebas parametrizadas con rechazo en .json, .zip y .xhtml. Una fila por manejador, más la de `_read_all`.
3. Mutantes de arañazo: pruebas y filas para la ventana `years`, informe más nuevo frente al más antiguo en el chequeo financiero, manejador de `_read_all`, `filed=row.day`, guarda `f.value is None` (prueba directa de `_twin_conflicts`), nota de ficheros ilegibles y `fetched_on` por defecto.
4. Conflicto de gemelos: usa `dataclasses.replace`, conserva unidad, divisa, escala, flags y el detalle (p. ej. `original_document`).
5. `except (DocumentTooLarge, ValueError)` pasa a `except DocumentTooLarge` (DocumentTooDeep es subclase); un ValueError ajeno se propaga (prueba), y DocumentTooLarge se registra como `unscannable` (prueba).

Puerta: suite completa 5274 passed in 449.28s; ruff sin salida; mutate p5-11 21 KILLED (KILLS by assertion 16, by error 5, unknown 0); 2002 filas, 0 con `old` distinto de una vez; solo se añadieron filas p5-11. Adaptaciones: ninguna más. Nota: la fila de identidades ahora muere por KeyError en vez de aserción (sigue KILLED).
