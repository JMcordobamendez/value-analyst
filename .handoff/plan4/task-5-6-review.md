# Revisión adversarial de las Tareas 5 y 6 del Plan 4 (commits 905c677..6f1d4a9)

Alcance: fuentes excluidas y tabla `sources` (Tarea 5); tabla `unknowns` (Tarea 6). Se ha trabajado sobre un `git archive` de 6f1d4a9, sin tocar el repositorio. Todo lo que sigue está comprobado ejecutando código.

## Veredicto

- Conformidad con el plan: COMPLIANT. El código hace lo que dice el texto de las Tareas 5 y 6.
- Conformidad con la spec («Lo que no sé»: *every data gap ... in one place*) y con lo que se pidió comprobar: NOT. `unknowns` no recoge los huecos de Graham, del mercado ni de los últimos doce meses (I-1).
- Decisión: CHANGES (cambios antes de dar la tarea por cerrada).
- Recuento: 0 Critical, 2 Important, 4 minor.

## Lo que está bien (comprobado)

- Pruebas de las dos tareas, golden de informe, pares, PDF, `check-golden`, CLI de snapshot y `report-cli`: 147 passed (`VALOR_REQUIRE_GOLDEN=1`). `ruff` limpio.
- Mutaciones `p4-5` (5), `p4-6` (4), `p3-7` (12) y `p3-17` (19): todas KILLED, ninguna SURVIVED/BROKEN. Las dos filas reancladas conservan su intención: `p3-7` sigue permutando `latest_balance` y `latest_market` en `TABLE_ORDER`; `p3-17` sigue quitando `text_columns` de la tabla de overrides (ancla única `overrides], extra, text_columns=range(1, 7),`, que aparece una vez en `report.py:524`). Sin embargo, la tabla `sources` repite `extra, text_columns=range(1, 7)` y ninguna fila de mutación la guarda (m-3).
- Tablas golden: el diff no toca ninguna fixture de `tests/golden`; solo cambian aserciones de orden (`unknowns`, `sources` al final). `summary_figures`, cuentas y métricas no cambian de bytes.
- Extremo a extremo (Apple con precio y FX, 5 y 60 instantáneas sembradas, hosts de 70 caracteres, niveles B/C): `snapshot` → nota con tabla `sources` y citas → `render-note` → `check-note` → `render-pdf` → `check-pdf`, todo con código 0 y `ok: true`. La tabla se parte en partes (`sources_1..3`) y se rehace entera en cada `snapshot`: las instantáneas nuevas aparecen con nivel, fecha de publicación, de descarga y antigüedad; todo id citable (informes e instantáneas) está en la tabla.
- Rechazo al guardar: `chatgpt.com`, `CHATGPT.COM`, `chatgpt.com:443`, `chatgpt.com.`, `www.perplexity.ai`, `labs.perplexity.ai`, `gemini.google.com` dan `snapshot_excluded` antes de descargar, y el `run.json` queda byte a byte igual (la prueba lo comprueba). `notperplexity.ai` no se rechaza (bien).
- `unknowns` sobre las cuatro doradas: Apple 8 filas, KO 10, WMT 11, MU 15; los años salen en tramos (`2014-2016, 2019`), el código es la familia, y MU muestra `leases_inside_debt`, `floor_binds`, `basis_break`, `left_out`, `input_not_meaningful`, `cagr_end_not_positive`. Cada parte cabe en la página y los encabezados viajan con la tabla (`div.keep`).

## Hallazgos

### I-1 (Important) `unknowns` no lista los huecos de Graham, del mercado ni de los últimos doce meses

Ubicación: `src/valor/report.py`, `unknowns_tables(analysis, accounts)` (recorre solo `accounts["lines"]`, `analysis["series"]` de los cinco grupos de `METRIC_GROUPS` y `analysis["averages"]`); llamada en `report_tables` sin pasar `graham` ni `recent`.

Es lo que la spec pide de la sección 10 («every data gap ... in one place») y lo que la comprobación pedía («criterios de Graham desconocidos»). Reproducción:

1. Apple dorado con precio y FX (`tests/run_support.build_world`): la tabla `graham` dice «Crecimiento del BPA ... Desconocido» (`insufficient_history:9_of_12_years`) y dos criterios «Cumple (cubierto)» con 9 de 10 y 9 de 20 años. Ninguno aparece en `unknowns_1/2` (comprobado: ni la palabra Graham ni esos códigos).
2. Apple dorado sin cotización (el caso normal antes de `valor quote`): `graham` tiene 4 de 7 «Desconocido» (`fx_unavailable:USD@...`, `missing_input:price(quote_not_stored)`); `market` tiene 14 cifras en «—»; `latest_market` 6. `unknowns` calla todo ello. La sección 10 de la nota diría «lo que el motor no sabe» sin mencionar que no hay precio.
3. `GAP_TEXT` tiene entradas para `quote_`, `ltm_` y `per_share_refused`, y `JUDGEMENT_TEXT` para `stale_share_count`, pero son inalcanzables: esas notas y razones viven en `analysis["market"]` y `recent["ltm"]`, que no se leen (`metrics/market.py:95` pone `stale_share_count` en la celda de acciones). Texto muerto con apariencia de cobertura.
4. Las desviaciones del grupo `stability` tampoco se leen: en Micron `left_out` aparece 5 veces en el análisis y solo 2 (las medias) llegan a la tabla; el ROIC con el año de pérdida excluido de la desviación típica no se explica.

Arreglo: pasar `defensive` y `recent` (y `analysis["market"]`, `analysis["stability"]`) a `unknowns_tables`; una fila por criterio de Graham «Desconocido» o «cubierto» con su motivo y años (`insufficient_history:9_of_12_years` → «historia insuficiente»), una por cada razón del mercado (`quote_not_stored` → «sin cotización guardada»; `fx_unavailable` → «sin tipo de cambio») y por las razones/notas de `latest_*`. Añadir pruebas con el mundo dorado de Apple sin cotización y con ella, y una mutación que quite Graham. Si se decide dejarlo fuera de alcance, hay que decirlo en la plantilla de la sección 10 para que la skill lo escriba a mano, y quitar de `GAP_TEXT`/`JUDGEMENT_TEXT` lo que no se alcanza.

### I-2 (Important) La lista de hosts excluidos deja pasar servicios de IA corrientes

Ubicación: `src/valor/data/excluded_sources.toml`.

Reproducción (`check_url`, todos se guardan sin error): `https://grok.com/share/x`, `https://x.com/i/grok/share/x` (este no se puede excluir por host; sí `grok.com`), `https://chat.deepseek.com/a/chat/s/1`, `https://meta.ai/s/1`, `https://chat.mistral.ai/chat`, `https://huggingface.co/chat/c/1`, `https://duck.ai/`, `https://kagi.com/assistant`, `https://notebooklm.google.com/n/1`, `https://aistudio.google.com/prompts/1`, `https://g.co/gemini/share/abc`, `https://share.google/aimode/x`, `https://gemini.google/app`, `https://copilot.cloud.microsoft/c`, `https://chat.qwen.ai/`, `https://www.kimi.com/chat/1`, `https://grokipedia.com/page/Apple` (enciclopedia generada por IA). La spec pide «ver rechazar» una cita a una fuente excluida; la prueba de la tarea solo usa `chatgpt.com`.

Arreglo: ampliar el TOML con esos hosts y ampliar el `parametrize` de `test_an_excluded_host_is_known...` con varios de ellos (ahora cualquier edición del TOML sin cambiar la prueba pasa). Los que son de uso mixto (huggingface, x.com) quedan para el juicio de la skill; decirlo en el comentario del TOML.

### m-1 (minor) El rechazo se salta con la forma ancha del host y con redirecciones

- `https://ＣＨＡＴＧＰＴ.com/` (anchura completa) y `https://chatgpt%2Ecom/` pasan `check_url`; `excluded()` compara el host sin normalizar y `httpx` lo resolverá a `chatgpt.com`. Arreglo: normalizar con `unicodedata.normalize("NFKC", ...)` y `idna`/decodificado de porcentaje antes de comparar.
- `http.py:207` sigue redirecciones (`follow_redirects=True`) y `cmd_snapshot` solo comprueba la URL pedida: un acortador que redirija a un servicio excluido se guarda con la URL de partida. Arreglo: comprobar también la URL final (o la lista de saltos) tras `fetcher.get`, antes de `store`.

### m-2 (minor) La tabla `sources` da «A / oficial» a un informe cuyo texto no está en disco

`_document_row` ignora `text_sha256 is None` (que `document_entries` produce a propósito para que la cita falle). La tabla dice «citable» algo que no lo es. Arreglo: marcar la antigüedad «texto no guardado» o no listarlo.

### m-3 (minor) Mutaciones y pruebas flojas

- Ninguna fila de mutación guarda `text_columns=range(1, 7)` de `sources` ni `range(1, 4)` de `unknowns` (alineación a la derecha de columnas de texto), ni `wrap=SOURCES_WRAP`/`UNKNOWNS_WRAP`.
- `test_apple_has_its_table...` solo comprueba que existe una fila de `floor_binds` en Apple; ninguna prueba fija el contenido de `unknowns` de KO, WMT o MU (hay golden de esas tres), así que un cambio de agrupado o de tramos de años pasa si Apple sigue igual.
- Se han relajado aserciones de orden (`<=` en `test_report_golden`, `[-3:]` en `test_report_cli`); el orden `unknowns` antes de `sources` solo lo fija `RUN_ORDER[-1]`.

### m-4 (minor) La tabla `sources` muestra solo el primer host de una instantánea con varias direcciones

`_merged` conserva todas las URL (`urls`) cuando los mismos bytes vienen de direcciones distintas; `_snapshot_row` usa `s.get("url")`. Si una cita se apoya en la segunda dirección, la tabla no la nombra. Arreglo: listar los hosts distintos de `urls` separados por «; ».

## Conclusión

Sin Critical. Hay que corregir I-1 (cobertura real de «Lo que no sé» en el motor, incluidos los criterios de Graham) e I-2 (ampliar la lista de hosts con prueba) antes de que la Tarea 12 (`check-delivery`) exija `unknowns` como si fuese completa. Los minors pueden ir en la misma pasada.
