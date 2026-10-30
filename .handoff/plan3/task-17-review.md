# Revisión independiente de la Task 17 (tabla `overrides` de la Ficha), Plan 3

Rango revisado: `ccf4f18..afddec4`. Árbol extraído con `git archive` en un directorio aparte; no se tocó el repositorio ni `/home/user/wt-mut`.

## Veredicto

**COMPLIANT / APPROVED.** Recuento: **Critical 0, Important 0, minor 3.**

## Qué se comprobó y cómo

| Decisión del brief | Resultado |
|---|---|
| 1. En vigor más retirados cuyas cifras aún los llevan; efecto desde `override_effects`; nunca «aplicado» sin cifra | Implementado en `cli._overrides_in_force`: los retirados se reevalúan con `replace(o, removed_at=None)` y solo salen si `figures > 0`. Cubierto por `test_a_retired_override_is_not_hidden_while_figures_still_carry_it` (retirado, luego `fetch`, desaparece) y por `test_an_override_that_a_figure_uses_says_how_many_after_the_next_fetch`. Singular y plural bien. |
| 2. Veredicto fuera de la tabla, dicho en la última línea | Está en el `extra` de `overrides_tables` y en `PINNED`. |
| 3. Entre `summary_figures` y las cuentas, solo con overrides, doradas intactas | `TABLE_ORDER[:2]`; sin overrides la tabla no existe. Pasan las 40 pruebas de oro/informe con `VALOR_REQUIRE_GOLDEN=1`. |
| 4. Texto libre con `\|` y `<!--` en una celda | `cell_text` = `clean` + escape de `\|`. Pruebas de tubería, de comentario y de PDF (`<td>Typo \| in…`). |
| 5. Peso por líneas (`OVERRIDE_WRAP`), `paged` corta bien | `row_lines`/`block_lines(wrap)`/`paged(wrap)`; ver «Verificación extra». |
| 6. Columnas de texto a la izquierda, sin marcas, `J` en el título | `text_columns=range(1, 7)`, título «Overrides de mapeo (J)». |

Pruebas ejecutadas: `test_report_overrides.py`, `test_overrides_table_cli.py`, `test_report.py`, `test_report_cli.py` (156 pasan), más las de oro/informe (40 pasan). `ruff check` sin salida.

## Verificación extra de extremo a extremo (con código)

Con Apple del caché congelado y un override real añadido por la CLI, para cada justificación: `report-tables --run` → nota con `{{valor-table:...}}` de todas las tablas → `render-note` → `check-note` → `render-pdf` → `check-pdf`. Todo pasa (exit 0) con estas justificaciones: texto normal con nota/página, `a | b`, `ruta a\|b`, `C:\temp\`, Markdown (`*it*`, `_u_`, enlace, `` `code` ``, `<b>`, `&`), «Ajuste de 2.050 M€ (3,5 %)», saltos de línea, `<!-- y -->`, 400 caracteres repetidos, `$5 y $10 ~~t~~`, entidades `&amp; &lt;`, y un párrafo largo.

Además, con `check_pdf` sobre `render_pdf` y la clave real de 59 caracteres, filas retiradas (la nota más larga del motor) y justificaciones con una URL de EDGAR de unos 120 caracteres sin cortes: 1, 8, 10, 25 y 40 filas, 3×400 caracteres sin espacios y 5×120 palabras. Todas dan `ok`: la tabla se parte en tablas completas y ninguna sale de la página.

## Hallazgos (todos minor)

### m1. Una justificación con una referencia de plantilla literal rompe `check-note`
- Lugar: `report.cell_text` (`src/valor/report.py`).
- Reproducción: `valor override ... --reason "ver {{valor-table:graham}} y {{valor:x}}"`, tabla pegada, `render-note` y `check-note`: sale `unrendered_reference` (regla 2) en la línea de la tabla; la nota no pasa.
- Realismo: bajo. Una persona rara vez escribe llaves dobles; la regla es correcta de por sí, y el error sale pronto y con el token, así que no hay corrupción silenciosa.
- Arreglo sugerido: neutralizar `{{` en `cell_text` (p. ej. `{&#8203;{`) o rechazar la justificación en `valor override`. Se puede dejar como está.

### m2. Barra invertida antes de una barra vertical: se pierde la barra invertida
- Lugar: `cell_text` escapa `|` pero no `\`.
- Reproducción: razón `ruta a\|b` → tabla `ruta a\\|b`; en el PDF la celda dice `ruta a|b` (la `\` desaparece). La tabla no se rompe (el PDF la mantiene en una sola celda), pero un renderizador GFM estricto vería `\\` + `|` y partiría la celda. `row_lines` también mide con el mismo regex `(?<!\\)\|`, así que en ese caso exótico cuenta mal las celdas.
- Arreglo sugerido: escapar primero `\` → `\\` y después `|` → `\|` (y el regex de `row_lines` debería saltar solo barras con un número impar de `\` delante).

### m3. Marcas Markdown de la justificación se interpretan al imprimir
- Lugar: `cell_text`/PDF.
- Reproducción: razón `*it* _u_ [l](http://x)` sale en el HTML como `<em>it</em> <em>u</em> <a href="http://x">l</a>`: los asteriscos desaparecen y el enlace queda activo. También `<!--` se imprime literal como `&lt;!--` (comportamiento ya existente de `clean`, común a las demás tablas).
- Realismo: bajo/medio (p. ej. «el campo *Revenues* y *Sales*» pierde los asteriscos). No afecta a ninguna cifra ni a las puertas.
- Arreglo sugerido: escapar `* _ [ ] \` `` ` `` en `cell_text`, o dejarlo documentado.

## Observaciones sin acción

- Los textos del motor (`why`, `RETIRED_WHY`) están en inglés y el resto de la celda en español; es lo que dice el brief («motivo exacto del motor»).
- `report-tables` pasa `[*main_entry.facts, *interim]` a `_overrides_in_force`, coherente con el `fetch` (`pipeline` usa `[*facts, *result.interim]`).
- Las 20 filas nuevas de `tools/mutations.toml` no se re-ejecutaron (hay una corrida viva en `wt-mut`); se fía del informe (19 KILLED de `p3-17`, reanclaje de `p3-8`).
