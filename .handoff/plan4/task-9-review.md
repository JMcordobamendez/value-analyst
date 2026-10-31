# Revisión independiente de la Task 9 (Plan 4): `valor interrogation`, la sección 11 como tabla del motor

Commit revisado: 722aab8 (diff `f73371d~2..722aab8`, sin el commit de bytecode 03f7372). Copia de trabajo: `git archive` en un directorio aparte; el repositorio no se ha tocado.

## Veredicto

**Cumplimiento: NOT COMPLIANT (por un punto, I-1).** **Decisión: CHANGES.**
Recuento: **0 Critical, 2 Important, 7 minor.**

Lo esencial funciona y lo he comprobado ejecutándolo:
- La orden valida el registro con las reglas de las Tasks 7-8 (`check_structure`, `check_answers`, `check_finals`) y con la regla de cambio en la nota. Si falla algo, no escribe nada y lista todos los problemas (`interrogation_invalid`).
- Un fuzz de 1014 mutaciones de tipo sobre cada campo del registro (None, número, lista, dict, cadena vacía...) no produjo ni un `internal`: todo sale 0 o `interrogation_invalid`/`record_shape`.
- Faltar la pregunta obligatoria de un override o de una lectura de base da `mandatory_missing`. La pregunta obligatoria no está exenta de la regla de cambio: «no lo sé» y «corregida» obligatorias exigen el cambio en la nota.
- No hay `except` genérico. Los códigos son distintos: `interrogation_missing`, `interrogation_record`, `interrogation_invalid`, `io` y `run_file`. Un fallo del programa sale como `internal`.
- La tabla es del motor. Con la sección 11 pegada, `check-note` pasa. Cambiar un dígito del N.º, el modelo, el resultado o el veredicto de la tabla pegada hace fallar `check-note` (cuatro manipulaciones, las cuatro dan código 1). Quitar la tabla da `table_required`.
- Un `report-tables --run` nuevo borra la tabla.
- Una tabla partida en partes se pega por su nombre base y `check-note` pasa.

## Importantes

### I-1. Un override que el juez no respaldó sigue «en vigor» en las cifras y la orden aun así escribe la sección 11
- **Dónde:** `src/valor/interrogation.py`, `check_record` (`if any(i.get("effect") != "removed" ...)`), y decisión 1 del plan («ya cuenta como quitado»).
- **Por qué es un fallo:**
  - `_overrides_in_force` (cli.py) solo deja en `judgements.overrides` una entrada con `effect: removed` cuando `pending[o.id]["figures"]` es mayor que 0. Es decir, cuando las cifras guardadas AÚN llevan el valor del override (`RETIRED_WHY`: «keep the value it gave until the next fetch»).
  - Por tanto la rama que acepta «removed» solo se dispara en el estado exactamente prohibido por la spec («An override the judge rules *no respaldada* is removed and its figures go back to missing:no_mapping»).
  - Una sesión realista hace `override remove 1`, `report-tables --run` SIN `fetch`, y `valor interrogation` pasa.
- **Reproducción:** dos preguntas `no_respaldada` seguidas dan «no lo sé» en la obligatoria del override 1. Se pone en la corrida `judgements.overrides = [{"id":1,"effect":"removed","figures":3}]`, que es lo que produce `report-tables --run` tras quitar el override sin `fetch`. Se reescribe la nota (sale la frase del ancla). Resultado: `valor interrogation` devuelve 0, `render-note` 0 y `check-note` 0, con 3 cifras que aún llevan el override. El test `test_an_override_the_interrogation_did_not_support_must_be_removed_first` fija precisamente ese comportamiento (el último paso, con `effect: removed`, espera 0).
- **Arreglo:**
  - Que cualquier entrada del id en la corrida (también `removed` con cifras pendientes) bloquee con `override_not_removed` y diga «ejecuta `valor fetch` y `report-tables --run`». Una vez hecho el fetch la entrada desaparece (`continue` en `_overrides_in_force`) y la orden pasa.
  - Corregir en consecuencia el test y la decisión 1 del plan.
  - Lo mismo no afecta a las lecturas de base: sus entradas no llevan `effect` y desaparecen al quitarlas.

### I-2. Reglas centrales de la tarea sin prueba que las vea fallar
He aplicado mutantes a mano y corrido `tests/test_interrogation_cli.py` y `tests/test_notes.py`. Sobreviven estos:
- **M2.** `judged[MANDATORY_KINDS[item["kind"]]]` cambiado por `judged["overrides"]`. `basis_reading_not_removed` no tiene ninguna prueba (`grep` no lo encuentra en `tests/`). Con el mutante, una lectura de base que el juez no respaldó nunca bloquea.
- **M9.** `body = _outside_10_and_11(note)` cambiado por `body = note`. Ninguna prueba pone el ancla (o la frase vieja de una «corregida») dentro de la sección 10 u 11. Es el caso natural, porque el analista copia la frase retirada a la sección 10. Sin la exclusión, `withdrawn_still_in_note` bloquearía lo correcto.
- **M13.** Se quita `section_10_missing`. Sin esa rama, una nota sin sección 10 da `AttributeError` en la línea siguiente, es decir `internal`. No hay prueba de una nota sin sección 10.
- **M16.** `with_interrogation` ya no descarta la tabla anterior. Ninguna prueba repite la orden sobre una corrida que ya la tiene (el caso normal de la segunda ronda de correcciones), y el resultado serían tablas duplicadas.
- **M41.** Si no existe `.audited.md` se pasa la nota en su lugar. `audited_note_missing` no se prueba.
- **Arreglo:** una prueba por cada uno y su fila en `tools/mutations.toml`. Una de ellas, la de M16, debe correr la orden dos veces y comprobar que `tables` tiene una sola `interrogation` y que `required` no la duplica.

## Minor

- **m-1. «No lo sé» solo con etiqueta.** Añadir `[juicio: foso=no_lo_se]` al final de la frase, dejándola intacta, pasa la orden y `check-note` (comprobado). La spec permite «downgraded to judgement», así que es defendible. Pero la afirmación sigue ahí con una etiqueta contradictoria, y cualquier marcador `no_lo_se` del párrafo vale, aunque no sea el de esa frase. Conviene exigir que el marcador sea posterior al ancla y que el texto cambie, o decirlo en la guía de la skill.
- **m-2. «Corregida» con la frase vieja movida a la sección 10.** Como el cuerpo excluye 10 y 11, la frase original pegada en «Lo que no sé» cuenta como corregida (comprobado). Es la contrapartida de la exclusión necesaria (I-2/M9). Se podría exigir que la frase vieja no esté tampoco en 10 y 11 en las «corregidas».
- **m-3. Límite léxico, inherente.**
  - Cambiar una palabra del ancla («amplio» por «ancho») basta para dar por «salida» una afirmación que sigue en pie.
  - El ancla se elige en el registro, que escribe el analista, y la copia `.audited.md` es una copia suya con el hash dentro del propio registro.
  - Debe constar como límite de confianza en la skill y en la decisión del plan. El motor no puede leer significado.
- **m-4. Nada reexamina la nota tras `valor interrogation`.** Reintroducir la afirmación retirada, o editar el registro después, deja pasar `check-note` (comprobado: tras editar el registro, `check-note` da 0). `record_sha256` se guarda, pero lo lee solo `check-delivery` (Task 12). Hay que comprobar allí también que la nota vigente sigue cumpliendo la regla de cambio (volver a llamar a `check_record`).
- **m-5. Fichero residual.** `valor interrogation n.md nope.json` con corrida inexistente devuelve bien `run_file`, pero deja un `nope.lock` en el directorio (`locked(run_path)` antes de leer). Basta con comprobar la existencia de la corrida antes de bloquear.
- **m-6. Contenido de la tabla sin pruebas.** Sobreviven:
  - la línea `Juez: …` (M22),
  - las razones de «no respaldada» (M23),
  - las líneas «corregida: …» (M24),
  - «(segunda ronda)» (M26),
  - «(obligatoria: …)» (M30),
  - la deduplicación de pruebas (M35),
  - `text_columns` (M36).
  Ninguna cadena aparece en `tests/`. Añadir una aserción por línea sobre un registro con segunda ronda y una obligatoria.
- **m-7. `template.py` y `render-note`.**
  - No hay pruebas propias de `template.py`: el título con énfasis (`## 10. Lo que *no* sé`, M49), la exclusión de encabezados dentro de tablas (M46) y `Section.body` (M47) sobreviven.
  - `render-note` con partes: `inserted.extend(parts)` (M43) y el separador `\n\n` (M44) sobreviven. Con `\n` las partes quedarían pegadas sin línea en blanco.
  - Sobreviven también `SENTENCE_END` sin `!?` (M51) y `found.end() - 1` (M52): faltan pruebas de frases con `!` o `?` y de ancla al final de frase.

## Mutantes que mueren (muestra)
Mueren al menos: la comprobación del override (M0, M1, M3), la regla de «corregida» y de la frase (M4-M6), el marcador (M7, M8, M29), `check_answers`/`check_structure` salteados (M10, M11), el retiro en sección 10 (M12, M14), `withdrawn_still_in_note` (M15), `required` y `order` (M17-M19), las posiciones disputadas (M20, M21), la fila de celda (M27), el ancla no colocable (M28), los totales y el hash (M31, M32, M40), el control `problems` de la CLI (M38), el nombre base en `render-note` (M45), la numeración de secciones (M48, M50) y `left`/`anchor` (M53, M54).
