# Re-revisión acotada de la ronda final de arreglos (Plan 3, e73f546 contra 7d4dc2f)

## Veredicto: APPROVED (0 Críticos, 0 Importantes, 3 menores)

Método: extracción de `e73f546` en `/home/user/rr-fin`. Pruebas dirigidas: 1020 (e2e, tablesyntax, redact, tokens, notes, run_cli, bypasses, check_pdf_cli, check_printed, cite_check) más 250 (notecheck, render_pdf_cli, pdfreport, check_cli, check_golden, check_oracle). Todas verdes, incluida la cadena e2e de Apple y los cuatro mundos dorados de `check_golden`. Además, sondas propias con `render_note` y `check_note` sobre el mundo de Apple (más abajo).

## Por punto ruled

| Punto | Estado | Evidencia |
|---|---|---|
| I1 `anchor_signed` | FIXED | Con ancla de valor correcto dan `anchor_signed` `-`, `−`, `+`, `–`, `—`, `\-`, `~-`, `+/-`, `$-`, `(-`, `(+`, `: -`, `> -`, `1) -`, inicio de línea y con énfasis (`**-{{}}**`, `-**{{}}**`, `` -`{{}}` ``). No dan falso positivo: `2022-`, `2022–`, `de 2022-`, `USD-`, signo separado por espacio (`- {{}}`, `− {{}}`), viñeta `- `, `* `, prefijo «Caja neta», signo en la línea anterior. Un ancla con valor erróneo sigue dando su código de valor, sin duplicar. Las anclas del golden pasan limpias. El recorrido hacia atrás está acotado por las marcas adyacentes, así que es lineal. |
| I2 «7 criterios» | FIXED | Dan `uncited_number 7`: «cumple los 7 criterios defensivos de Graham», «supera 7 pruebas», «cumple los 7 criterios (de Graham)», «Cumple 7 criterios defensivos», «Los 7 criterios de Graham se cumplen todos», «Graham: 7 de 7», «5 de los 7 criterios». Siguen libres: el denominador de «6 de 7 criterios» y «7 de 7 pruebas» (el 7 del recuento sí se marca), «de 7 criterios» y la palabra «siete». |
| R1 mensajes `--run` | FIXED | Los dos textos están en inglés en `_guard_run_path`, con prueba. |
| T10 N3 | FIXED | El mensaje de `table_not_alone` ahora dice lo que se comprueba (nada antes ni después en la línea). Las tres líneas casi-error del parametrizado pasan. |
| `_EMAIL` lineal | FIXED | Diferencial propio de 500.000 cadenas con 5 alfabetos (dígitos, `ñ`, `٣`, `ʰ`, guiones, `@@`, `..`) contra `_EMAIL.sub`: 0 diferencias. La prueba de tiempo pasa. |
| F7 `tablesyntax` | FIXED | Diferencial propio de 200.000 notas con aperturas y cierres mezclados (nombres `a`, `b`, `a_1`, cierres sin apertura): `table_blocks` es idéntico a la regex antigua. El módulo es hoja, y `report`, `notes`, `notecheck`, `pdfreport` y `printview` lo usan. Las pruebas de notes, printview, pdfreport y report pasan. |
| m5/m11 | FIXED | El código muerto era realmente muerto. Se verificó que `strip_comments("a `<!-- x 55 -->` b")` da ``"a `` b"``, o sea que el impresor sí borra el comentario entre comillas invertidas. El cambio de `test_cite_check` es legítimo, no esconde una regresión. |
| m6 `duplicate_table` | FIXED | La prueba cambiada (de `ok` a un hallazgo regla 1) es correcta: `check-pdf` solo ve la primera copia. |
| m7 y m10 | FIXED | Pruebas verdes, incluida la de `VALOR_OFFLINE=maybe` y la de `RecursionError`. |
| m8 (alcance reducido) | PARTIAL, aceptado | Sondas: `## Resumen ejecutivo` da `note_without_summary` en la línea 3, `⟦` da `reserved_marker` con su línea, y un `### Resumen de resultados` dentro del informe no da falso positivo. Una nota sin ningún Resumen pasa `check-note` y la rechaza `render-pdf` con el mismo código, como se acordó. |

Cambios en pruebas fijadas: todos tienen un motivo de comportamiento.
- `test_tokens`, la frase de Graham: cambió el comportamiento a propósito (I2).
- `test_check_printed`, el comentario sobre el fin del resumen: el comentario se traga el `## Informe`, así que `note_without_report` es lo que dice el impresor. Se añadió el caso de un segundo «Informe» que pasa limpio.
- `test_render_pdf_cli`: la nota solo-resumen ya no pasa `check-note`. `render_pdf` directo mantiene su código.
- Las pruebas borradas (`inline_code_spans` diferencial, tres filas de mutación) eran de código eliminado.

## Hallazgos nuevos (todos menores)

**m-A. Rango entre dos anclas con guion pegado da falso `anchor_signed`.**
- Reproducción: `entre {{valor:line.revenue:2022}}-{{valor:line.revenue:2023}}` (también con `–`). Da `anchor_signed` en la segunda ancla.
- Causa: el carácter previo es `>` del cierre `<!--/valor-->`, que no es letra ni dígito.
- Consecuencia: falla cerrado, y el mensaje dice cómo arreglarlo (separar con espacio o escribir «a»). Con `{{a}} – {{b}}` pasa.
- Arreglo opcional: tratar el cierre `<!--/valor-->` precedido de ancla como «figura» en `_sign_before`.

**m-B. Un comentario entre el signo y el ancla oculta el signo.**
- Reproducción: `Ventas -<!-- c -->{{valor:line.revenue:2023}}` da cero hallazgos, pero el impresor deja `-383.285,0 M USD`.
- Causa: `_sign_before` mira el texto original, no la vista impresa.
- Solo es explotable de forma deliberada (exótico). No lo detecta `check-pdf`, que compara dígitos.
- Arreglo: aplicar `_sign_before` sobre el texto sin comentarios, saltando `live.comments`.

**m-C. `<b>-</b>{{…}}` queda sin hallazgo.** El signo envuelto en HTML en línea se imprime pegado al ancla. Es el mismo tipo que m-B (deliberado, no una escritura realista). Se arregla igual que m-B.

Nada más: la cadena e2e de una nota buena sigue limpia (`render-note`, `check-note`, `render-pdf` y `check-pdf` en código 0).

Limpieza: `/home/user/rr-fin` y `/home/user/rr-fin-tmp` se borran al terminar.
