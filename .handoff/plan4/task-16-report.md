# Task 16: el banco de pruebas del interrogatorio (informe)

Rama feat/plan4-t16, etiqueta de mutación p4-16.

## Qué se hizo

- Plan aplicado tal como está escrito: `evals/interrogation/{cases.toml,base.md,sources/*.html,RESULTS.md}`,
  `tools/eval_interrogation.py`, `tests/test_eval_interrogation.py` y las filas p4-16. Los ficheros se
  extrajeron del plan de una vez, así que el paso rojo no se vio por separado (la suite del plan pasó a la
  primera: 13 passed contra el motor actual).
- Los puntos de las revisiones (B-I5, B-I6, N2) ya estaban en el plan (`--scratch`, `--expected`, rechazo de
  diseños anidados, caso de control, HOME vacío, sin web). Se comprobaron contra el motor actual
  (`check_shape`, `turn_of`, rondas, regla de cambio en la nota, `audit_copy` atómico con hash de la corrida
  e ids malos): todo encaja sin cambios en el motor.

## Desviaciones del plan, y por qué

1. **Fuga de los casos por el nombre de las carpetas.** Al preparar el banco se comprobó que las copias de
   los auditores llevaban el id del caso en su ruta (`scratch/invented-moat/audit-A`): salía en
   `MANIFEST.json` (`read_only_commands`), en el fichero de la corrida y al listar el directorio padre. Ahora
   las carpetas son `case-1`..`case-5` (en `OUT` y en `--scratch`), el encabezado de `CASE.md` ya no nombra
   el caso, y qué número es qué caso se escribe solo en `--expected` (campo `folder`). Una prueba recorre
   rutas y bytes de las copias (incluido el almacén) buscando los ids, "seeded", "caught", "survives",
   "expected".
2. **`score` rechaza más.** Todo lo que `valor interrogation` rechazaría es `record_invalid`: también un
   registro de formato distinto o ilegible (el plan lo contaba como `no_record`; solo un registro ausente es
   `no_record`), una corrida ilegible y cualquier excepción del chequeo. Además `--expected` guarda el SHA-256
   de la copia auditada preparada, y una copia tocada después es `record_invalid`.
3. **Prueba de que ningún fichero del plugin repite las afirmaciones sembradas** (agentes, guías, registro de
   ejemplo de T15, plantilla): lista cerrada de frases del caso; "efecto red" y "recompra" quedaron fuera de
   la lista porque la plantilla de T14 los usa de forma genérica.
4. Los briefs de T15 (agentes, juez, guía) no se tocaron. Tampoco `contract.toml`, `SKILL.md` ni las guías.
5. `evals/interrogation/README.md` (nuevo) dice qué se prueba sin red y qué solo con modelos (Task 18).

## Qué queda probado sin red y qué solo con modelos

Ver `evals/interrogation/README.md`. Sin red: `prepare` (cinco notas que pasan `check-note`, copias
separadas, nada que describa casos o expectativas), `score` sobre registros sintéticos y el rechazo de
diseños anidados. Solo con modelos (Task 18): que auditores y juez reales encuentren los fallos y que el juez
resista, que una *corregida* repare de verdad, y que la confinación de los subagentes se cumpla (convención,
se revisa en las trazas; `cases.toml` y la herramienta están en el repositorio).

## Pruebas y filas

- `tests/test_eval_interrogation.py`: 23 passed (las 10 del plan ampliadas y 13 nuevas casos/parametrizadas).
- Filas p4-16: 11 (6 del plan, 5 nuevas: carpetas neutras, encabezado, formato de registro, copia auditada
  tocada, corrida ilegible). 10 KILLED por aserción y 1 por error (RunFileError); un primer intento del
  mutante de la excepción sobrevivió y se añadió la prueba de la corrida ilegible.
- tools/mutations.toml: 1813 -> 1824 filas, todas con `old` una sola vez.

## Ronda de arreglos (revisión de la Task 16)

Rama feat/plan4-t16fix. Primero las pruebas (con la herramienta anterior fallaban 27 de 36), luego el código.

- **I1.** Un fallo `caught` solo pasa si la afirmación ya no está en la nota final fuera de las secciones 10 y 11,
  o su párrafo lleva un marcador `no_lo_se` (se reutiliza `_anchor_left` del motor). Una reescritura cosmética da
  `failed` con `detail: flaw_still_in_note`. **m1:** `on_claim` ancla en la frase de la afirmación (`_unit` del
  motor), no en el párrafo.
- **I2.** La afirmación sólida y el control solo pasan si la afirmación sigue en la nota final, su párrafo conserva
  el marcador `[cita:` y las citas literales de la copia auditada, y `check-note` no da hallazgos de la regla 3.
  Detalles: `claim_gone_from_note`, `citation_lost`, `citation_not_verified`.
- **I3.** `--expected` guarda `forced_question` de cada caso; la sólida exige una pregunta `cita` hecha por A,
  anclada a su frase, cuyo texto contenga la forzada; si no, `not_attacked`.
- **m2.** Los cinco mutantes supervivientes tienen prueba y fila: cláusula de frase de `on_claim`, carpeta no vacía,
  `AUDITORS` recortado, código de salida de `score`, celdas de la fila de RESULTS.md.
- **m3.** Cada copia de auditor lleva sus propios documentos (`data/documents/`) y su almacén apunta a ellos
  (`_own_store`); una prueba busca la ruta de `OUT` en los bytes de todas las copias. La fila de mutación del
  `vacuum` se quitó: en la prueba es un mutante equivalente (la actualización ya sobrescribe la ruta); el
  `vacuum` se queda por si acaso.
- **m4.** La numeración de carpetas es una mezcla con semilla (`--expected` pasa a `{"seed", "cases"}`, con
  `load_expected`); las columnas de RESULTS.md van en orden alfabético (`ORDER`).
- **README:** dice ahora qué prueba `score` (fallo fuera de la nota, sólida dentro con su cita, ataque forzado) y
  que lo cosmético se rechaza pero no una reescritura igual de mala; nota sobre las rutas del scratch en
  `MANIFEST.json`.

Cifras: `tests/test_eval_interrogation.py` 40 passed; ruff limpio; mutate p4-16 26/26 KILLED (25 por aserción,
1 por error); tools/mutations.toml 1824 -> 1839 filas, 0 `old` malas, ninguna etiqueta con menos filas que la
base (p4-16: 11 -> 26). Dos mutantes de las filas existentes se reanclaron (las líneas cambiaron).
Suite completa (VALOR_REQUIRE_GOLDEN=1): `4 failed, 4981 passed in 360.13s (0:06:00)`; los 4 son los rojos conocidos
(3 de test_skill_contract.py y test_skill_template.py::test_the_research_guide_names_every_key_and_the_engines_sample),
pendientes de la pasada del contrato.
