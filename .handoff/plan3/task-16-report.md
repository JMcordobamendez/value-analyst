# Informe de la tarea 16 (nota a PDF sobre dato real, decisión 0007, README)

Estado: DONE. Rama feat/plan3-t16, base afddec4.

## Qué se hizo
- `tests/test_pdf_golden.py`: cuatro empresas de la caché congelada (AAPL con KO y WMT de pares, KO, WMT, MU), todas las tablas de la corrida en una nota; render-note, check-note, render-pdf y check-pdf pasan; ninguna tabla partida; las de 8 columnas o más, en página apaisada. 12 pruebas.
- `tests/test_report_e2e.py`: camino con cifra, cita y tabla; campos JSON que lee el skill; rechazo en cada paso de una nota cambiada. 3 pruebas.
- `docs/decisions/0007-pdf-report-contract.md`: texto del brief más el catálogo de códigos nuevos (output_is_note, output_not_ours, table_in_comment, unclosed_comment, reserved_marker; F7), la sintaxis de bloque de tabla en notes.TABLE_BLOCK reflejada en notecheck/pdfreport, residuos seguros (m-10, fallback de glifos, BLOCK_BUDGET con filas envueltas, check.json falsificado con hashes reales) y la nota de AGPL de pymupdf (revisar en el Plan 7).
- `README.md`: comandos del plan, requisito de Pango (y aviso de HarfBuzz-subset), párrafo del informe, estado del Plan 3.
- `tools/mutations.toml`: 4 filas p3-16, todas KILLED por aserción.

## Desviaciones respecto al brief
- Prueba de nota cambiada: tras un render-pdf rechazado, el PDF propio de valor ya no existe (T14/T15 retiran el PDF obsoleto), así que `check-pdf` sobre la ruta original da error `io`. La prueba comprueba que el PDF ya no existe y pasa a check-pdf una copia guardada antes, que da el hallazgo `note_not_checked`.
- Texto de 0007: la línea de `check-pdf`/`render-pdf` se amplió con el formato `valor-pdfcheck/1` y la regla de sustituir solo lo que valor escribió. Las citas de pruebas, versiones y sha de fuentes del brief se verificaron contra el árbol.
- Las pruebas de oro llevan los tablas `overrides` de T17 incluidas sin cambios.

## Gate
- Suite completa con VALOR_REQUIRE_GOLDEN=1: 4426 passed (289 s).
- ruff (excluyendo .handoff): sin salida.
- mutate p3-16: 4 KILLED (assertion), 0 supervivientes.
- anchors HEAD: 1495 filas, 0 bad.
