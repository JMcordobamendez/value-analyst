# Revisión adversarial de las Tasks 10 y 11 (Plan 4, cadena C) — commit 5de8d4e

**Veredicto: APROBADA CON CAMBIOS.** No hay fallos críticos. La copia de los auditores y el renderizado de páginas cumplen la spec en el camino feliz. Los 20 tests pasan, y de 20 mutantes a mano mueren 16. Los fallos están en los caminos de error y en el registro de la revisión, que la skill (un LLM) escribe a mano.

**Cuenta: C 0 / I 4 / m 7.**

Método: `git archive 5de8d4e`, tests de ambas tareas, sondas ad hoc dentro del árbol extraído (borradas), 20 mutantes a mano. Todo lo de abajo se reprodujo ejecutando código. No se leyó `~/.config/valor`.

## Lo que está bien (verificado)

- **Destino dentro del análisis.** `audit_copy_inside_analysis` rechaza el destino con `..` y rechaza un symlink que apunta dentro. También resuelve un symlink dentro del análisis que apunta fuera, y entonces permite la copia, que es correcto. El caso inverso (el análisis dentro del destino) es imposible porque el destino debe estar vacío.
- **Contenido de la copia.** No copia configuración ni credenciales. `audit-copy` va con `no_config=True`, y el test busca el secreto y la clave en todos los ficheros. La copia lleva solo la nota, la corrida con sus rutas reescritas, `check.json`, `sources/*.txt` y, con `--store`, la base de datos. No se escapa ninguna ruta original: el run copiado no contiene ni `data_dir` ni la carpeta de la nota.
- **Nota y `ok`.** Comprueba `ok` y el `note_sha256` de `check.json`, y revalida con `check_note` sobre la copia. La copia del juez (sin `--store`) no lleva almacén ni registro, porque `.interrogation.json` no se copia.
- **Órdenes de solo lectura.** `gaps`, `metrics`, `accounts`, `graham`, `latest`, `compare`, `report-tables` y `status` funcionan dentro de una copia con `VALOR_DATA_DIR=<copia>/data VALOR_OFFLINE=1`. `report-tables` no filtra rutas originales.
- **Registro de revisión.** `check_review` exige el hash del PDF, todas las páginas `1..N` vistas sin duplicados ni extras, la hoja de contactos y `ok`. Un `page` fuera de rango o duplicado se detecta. `pdf-pages` rechaza lo que no es un PDF de `render-pdf`, un destino no vacío y un dpi fuera de 30–300, y no deja carpeta en esos casos.

## Importantes

### I1. `audit-copy` no comprueba que `run.json` sea el que comprobó `check-note` (`src/valor/auditcopy.py`, tras `note_changed_since_check`)

`check.json` guarda `run_sha256`, que la propia orden `check-pdf` usa en `pdfcheck.py:116`. `audit_copy` solo compara `note_sha256`. La spec pide comprobar el hash de `check.json`.

Reproducción:
1. Pasar `check-note` con una corrida.
2. Cambiar `company` y `params` en el `.json` de la corrida.
3. `valor audit-copy nota corrida --out X` sale con código 0 y copia la corrida alterada. Solo la revalidación de la nota la salvaría, y no mira `params` ni los juicios.

Arreglo: comparar `original.get("run_sha256")` con `sha256_file(run_path)` y lanzar `run_changed_since_check`, como hace `render-pdf`. Añadir test y fila de mutación.

### I2. Un fallo a mitad de camino deja la copia a medias, y el reintento choca con `audit_copy_not_empty`

`out.mkdir` y las copias se hacen antes de las validaciones tardías. Dejan la carpeta poblada estos fallos:
- `audit_copy_source_changed` y `audit_copy_source_missing`: queda `sources/` parcial.
- `--store` inexistente, directorio o basura: `database`, con `out` y `out/data` ya creados.
- `audit_copy_check_failed`: queda una copia completa que "no es lo que se comprobó". Un LLM podría entregársela a un auditor.

Reproducción: con `--store` inexistente, `out.exists()` es `True` tras salir con error. Repetir el mismo `--out` da `audit_copy_not_empty`. Los tests de `note_not_checked` sí aseguran `not exists`, pero ninguno cubre estos casos.

Arreglo: construir en una carpeta temporal hermana (o en `mktemp`) y hacer `rename` solo al final. Como mínimo, `shutil.rmtree(out)` si `out` no existía antes del intento y hubo error. Añadir tests que afirmen `not out.exists()` en cada código de error.

### I3. `check_review` revienta con un registro mal formado (`src/valor/pdfpages.py`)

La skill escribe el registro a mano. Estas entradas lanzan `TypeError` en vez de devolver un hallazgo `review_*`:
- `{"page": "1"}` junto a `{"page": 1}`: `sorted` mezcla `str` e `int`.
- `"pages": 5`.
- `"defects": null`.

Reproducción: `check_review({...,"pages":[{"page":"1","seen":True},{"page":1,"seen":True}]}, pdf, 1)` lanza `TypeError: '<' not supported`. `read_review` captura los errores de JSON, pero `check_review` no valida tipos. Si `check-delivery` (Task 12) no lo captura, la entrega muere con traceback.

Arreglo: validar tipos al inicio (`pages` lista, `page` entero y no `bool`, `defects` lista) y devolver `review_missing` o `review_pages`. Comparar con un `set` o `Counter` en vez de `sorted`. Añadir parámetros al test.

### I4. Un defecto abierto escrito como texto pasa el registro (`src/valor/pdfpages.py`, `open_defects`)

Solo cuenta los defectos que son `dict` sin `fixed_in`.

| Registro | Resultado |
|---|---|
| `"defects": ["solapado en la tabla"]` | `[]` (pasa) |
| `"defects": "overlap"` | `[]` (pasa) |
| `{"what": "x", "fixed_in": true}` | `[]` (pasa) |

Con `ok: true` escrito por el LLM, una revisión con defectos sin arreglar se entrega, que es justo lo que `review_open_defects` debe impedir. Los dos primeros casos son el fallo realista: un modelo anota los defectos como lista de cadenas.

Arreglo:
- Tratar todo elemento de `defects` que no sea un `dict` con `fixed_in` como cadena no vacía como defecto abierto.
- Rechazar `defects` que no sea lista.
- Exigir `fixed_in` como `str` no vacía.
- Añadir los casos al test.

## Menores

- **m1. `id` con `../` escribe fuera de `out`** (`_copy_text`, `folder / f"{entry['id']}.txt"`). Con `id = "../../evil"` se crea `evil.txt` junto al padre de `out`; después falla el chequeo. Se necesita una corrida manipulada, pero el docstring promete "never writes outside the folder". Arreglo: rechazar `id` con separadores, o usar `Path(id).name` y exigir que coincida. También conviene detectar ids duplicados entre documentos e instantáneas, que se pisarían.
- **m2. El mutante `mode=ro` → `mode=rw` sobrevive.** Con `rw`, un `--store` inexistente crearía una base vacía en la ruta original, es decir, escribiría fuera de la copia. Falta test: un almacén inexistente no debe crear nada, y `store` no debe cambiar.
- **m3. Sobreviven `is_relative_to` sin `resolve` y el caso del fichero como `--out`.** Falta un test con un symlink dentro del análisis. Además, `not out.is_dir()` con un fichero normal produce el mismo error por otra vía.
- **m4. La hoja de contactos no tiene test de contenido.** Los mutantes "hoja en blanco" (`show_pdf_page` → `pass`) y "2 columnas" sobreviven; solo se comprueba que empieza por la cabecera PNG. Una hoja en blanco hace vacía la revisión de la hoja. Arreglo: comprobar el tamaño del PNG y que haya píxeles no blancos. No se probó una hoja de 40 páginas (no hay una fixture fácil de `render-pdf` con tantas): sale 247 px por celda, por diseño poco legible.
- **m5. `pdf-pages` sobre un fichero inexistente dice `not_a_report`**, no "no existe". Un camino de error engañoso para un LLM que se equivoca de ruta.
- **m6. Mensaje de `review_pages` con páginas duplicadas:** "missing []". Sale confuso con `[{"page":1},{"page":1}]`. Además `True` y `1.0` se aceptan como número de página.
- **m7. Restos de m9 de la revisión B.** `valor.sqlite` copiado conserva `document.text_path` con la ruta absoluta del almacén original y todas las empresas analizadas. `find` figura en `READ_ONLY` y falla offline (`fetch`) dentro de la copia. Ningún comando leído muestra la ruta, pero el almacén sí la lleva. Conviene al menos documentarlo, o reescribir `text_path` a `sources/` en la copia.

## Mutantes (20)

- **Mueren (16):** check.json no copiado, nota no copiada, almacén vacío, conteo de fuentes, comando sin entorno, revalidación, documentos y snapshots no copiados, hoja de contacto, formato, `ok`, `seen`, dpi fijo, rango de dpi, número de páginas.
- **Sobreviven (4):** `mode=rw`, `is_relative_to` sin `resolve`, fichero como `out`, hoja en blanco y columnas de la hoja.
