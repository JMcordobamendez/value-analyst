# Informe de la tarea 15 (`valor check-pdf`)

## Commits
- 658e9eb feat(report): check-pdf (pdfcheck.py, pdfmap `Line`/`read_lines`/`images`, constantes compartidas en pdfreport, CLI, pruebas).
- commit siguiente: filas de mutación `p3-15` (35 filas).
- último commit de código: prueba del texto diminuto que no es marcador (mató la fila superviviente).

## Puerta (cifras vistas)
- Suite completa: `4370 passed in 264.61s`.
- ruff (`--extend-exclude .handoff`): sin salida.
- mutate `--task p3-15`: 35 filas, todas KILLED; `KILLS by assertion 29, by error 6, unknown 0`.
- anchors.py HEAD: `rows 1469 bad 0` (antes del último commit de pruebas; no cambia filas).
- `git status` limpio tras mutate.

## Desviaciones respecto al brief
1. m-7: `pdfmap.is_marker_span` solo confía en un span de 0,1 pt (`MARKER_PT`, constante nueva en pdfreport usada por el CSS) que contiene únicamente marcadores. `read_page_map` ancla solo con esos spans; `read_lines` descarta solo esos spans (no cualquier texto < 1 pt), de modo que un marcador escrito a mano a otro tamaño no ancla nada y sus dígitos cuentan como cifras de página; los dígitos de los marcadores del renderizador no cuentan.
2. `compare`: la tabla paginada se busca en `run.tables` por nombre exacto y, si no, por `table_base(nombre)`.
3. Las pruebas "ciegas" del brief (monkeypatch de `notecheck._nested_comments`, `_hidden_markup`) ya no existen: check-note lee con `printview` y el renderizador está endurecido (sin entidades ni imágenes, comentario que envuelve una tabla es `PdfError`). Adaptación: `legacy_numbers` (lectura antigua con comentarios anidados) hace de check-note ciego, y `lax_printer` restaura entidades/imágenes en el renderizador. Se eliminó el caso "tabla dentro de comentario" (el renderizador lo rechaza). Los dos casos `HONESTLY_PASSED` (dígitos partidos por comentario, lista `1.` repetida) ahora los cuenta igual check-note, así que pasan: la prueba afirma acuerdo.
4. `test_the_first_appearance_of_a_marker...` (T13) escribe su marcador ahora a `MARKER_PT`.
5. m-10: no se arregla (no es barato sin partir cifras). Una línea de código más ancha que la página falla con `text_outside_margins` y la media cifra cortada con `pdf_number_unowned`; el sobreconteo de `printed_numbers` nunca se reporta. Documentado en el docstring y fijado con prueba.
6. `CHECK_FORMAT = "valor-pdfcheck/1"` coherente con el prefijo que usa render-pdf; prueba CLI nueva comprueba que render-pdf borra el veredicto de check-pdf.
7. Filas de mutación extra (3): marcador a cualquier tamaño, texto pequeño tomado por marcador, tabla paginada por `table_base`; la fila de `MIN_VISIBLE_PT` del brief se sustituyó.

## Preocupaciones
- Ninguna bloqueante. La fila "texto pequeño" mostró una laguna de pruebas (superviviente) ya cerrada.
