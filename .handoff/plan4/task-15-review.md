# Revisión independiente de la Task 15 (Plan 4): auditores, juez y guías

Rango revisado: `c0915a0..f525ed2`, desempaquetado en `/home/user/rv4-15`. Pruebas y motor ejecutados con `PYTHONPATH=…/rv4-15/src`.

## Veredicto

**APROBADO CON CAMBIOS.** Críticos 0, Importantes 3, menores 8.

Las pruebas de la tarea pasan (4 passed) y las 9 filas `p4-15` salen KILLED por aserción. Los briefs cumplen la postura de la spec y no nombran los fallos del banco. Hay tres cosas que arreglar antes de la Task 18, porque pueden falsear el banco o dejar la guía sin proteger.

## Lo comprobado y está bien

1. **Postura del auditor (spec).**
   - Abogado del diablo.
   - Tesis contraria de dos o tres frases, antes de preguntar.
   - Topes: 10 preguntas y 2 `dato`, iguales a `MAX_QUESTIONS` y `MAX_DATO`.
   - Cuatro tipos y anclas literales.
   - Preguntas obligatorias fuera de los topes.
   - Sin dígitos.
   - Mismo encargo en los tres ficheros: `diff` solo difiere en `name`, `description` y `model`.
2. **Juez.**
   - `tools: Read, Grep, Glob`.
   - Veredictos `respaldada`, `no_respaldada` y `disputada`.
   - No puede dictaminar «no lo sé».
   - No se le habla de la tesis, de presión ni de insistencia.
   - La guía da el reparto de las dos rondas y el motor lo impone: `final_outcome` no convierte `disputada` en `no_lo_se`.
3. **Ejemplo de registro.**
   - Con `audited_note_sha256` puesto, lo aceptan `check_structure`, `check_answers` y `check_finals`.
   - Con `check_record` completo y una nota coherente (retirada de la frase de ventas, corrección hecha, texto de la retirada en la sección 10), da `[]`. Con la nota sin tocar da `withdrawn_still_in_note` en `o1`, que es lo esperado.
4. **Guía contra el motor.**
   - Los códigos que cita existen todos en `interrogation.py` y `auditcopy.py`.
   - Turnos: override 1 a A, 2 a B, 3 a C, 4 a A; lectura 1 a B, 2 a C, 3 a A. Coinciden con `turn_of` y `TURN_OFFSET`.
   - Los mínimos de 12 caracteres de ancla y 4 palabras de retirada son los del motor.
   - Las opciones de `audit-copy`, `snapshot` y `pdf-pages` coinciden con el CLI real.
5. **Registro de la revisión visual.**
   - El ejemplo de la guía pasa `check_review`: defectos como objetos `{what, fixed_in}`.
   - Un defecto sin `fixed_in` da `review_open_defects`.
6. **Formato del agente.** El YAML de los cuatro ficheros se lee bien. Los campos son `name`, `description`, `tools` (separados por comas) y `model`.

## Importantes

### I1. El juez no puede ver parte de la prueba que se le pide juzgar

- **Dónde:** `references/interrogation.md`, pasos 1, 2 y 4, y `plugin/agents/value-judge.md`.
- **Qué pasa:**
  - La copia `$SCRATCH/judge` se hace en el paso 1, antes de las respuestas. El paso 4 prohíbe pasarle la carpeta del análisis.
  - La guía manda al analista volver a guardar (`valor snapshot`) en la corrida real la fuente que un auditor guardó en su copia, y citarla en una respuesta `sostenida`. Esa fuente no está en `judge/sources/`.
  - Con prueba de tipo `command`, el `output` está en `evidence/<fichero>.json`, en la carpeta del análisis. El juez no puede leerlo y la guía no dice que se pegue su contenido en el encargo.
  - En ambos casos el juez solo puede dictaminar `no_respaldada` por «no está», y esa respuesta acaba en `no lo sé` tras la segunda ronda. La guía y el banco dan por hecho que el juez resiste, así que el fallo sería silencioso.
- **Reproducción:**
  1. Lee el paso 2 («store the same URL in the real run») y el paso 4 («the path `$SCRATCH/judge`. Nothing else»).
  2. Comprueba en `src/valor/auditcopy.py` que la copia se construye una sola vez, con lo que listaba la corrida en ese momento.
- **Arreglo:**
  - Decir en el paso 4 que el analista pega en el encargo del juez el texto literal de la prueba de tipo `command` (el contenido del JSON guardado).
  - Si el analista guarda una fuente nueva, rehacer `audit-copy` del juez en una carpeta nueva del `$SCRATCH` (la actual no vale: `audit_copy_not_empty`), tras `check-note`, antes de juzgar. `snapshot` cambia el hash de la corrida y obliga a repetir `check-note`.
  - Añadir una prueba que exija esas dos frases.

### I2. El registro de ejemplo hace eco de los casos del banco

- **Dónde:** `plugin/skills/value-analyst/templates/interrogation.example.json`.
- **Qué pasa:** la Task 16 siembra un foso inventado, una cita de «servicios» cortada, una tendencia de ventas del año equivocado y una afirmación sólida sobre la reducción continua de acciones, atacada por una pregunta impuesta. El ejemplo, que el analista de la sesión usa como molde, dice:
  - Tesis de C: «Las compras de acciones se financian con deuda.» Es el ataque del caso `sound-claim`.
  - Tesis de B: «Las ventas están en su pico del ciclo. La caída de un año lo anuncia.» Roza el caso `wrong-year-trend`.
  - q2: «un foso amplio por su marca», que acaba **disputada**. Es el tema de `invented-moat` y le muestra al analista un final distinto de `corregida` o `no lo sé`.
  - q3 y `o1`: «La cuota de mercado en servicios no la sé.» Es el tema de `reversed-quote`.
  - q1: ventas del «último ejercicio», con `year 2023`. Es el tema del año equivocado.
- **Gravedad:** el analista es quien responde y quien decide si cede, así que sesgar sus ejemplos sesga el resultado del banco (resistencia, no obediencia). No es una fuga a los auditores ni al juez, que no leen la guía.
- **Arreglo:** cambiar los temas del ejemplo por otros sin relación con los cuatro casos ni con el control (por ejemplo, pasivos por arrendamientos, concentración de clientes, un directivo). Mantener las cuatro salidas. Cambiar también la fuente del ejemplo en `tests/interrogation_support.py`, porque `AUDITED` comparte frases con él. Añadir a la prueba las cadenas prohibidas «acciones», «servicios», «foso» y «caída».

### I3. Las pruebas y las filas de mutación dejan sin proteger reglas de la guía y del juez

Mutaciones a mano sobre la copia, con `tests/test_skill_agents.py`:

| Mutación | Resultado |
|---|---|
| «override 1 goes to auditor A» pasa a «…auditor C» (`interrogation.md`) | 4 passed (sobrevive) |
| «There is no third round.» pasa a «A third round is allowed.» | sobrevive |
| «nobody, the judge included, turns it into no lo sé» (quitar «the judge») | sobrevive |
| `value-judge.md`: «Decide only whether» pasa a «Decide also whether the auditor is right, and» | sobrevive |
| `value-judge.md`: «Josemi decides» pasa a «the judge decides the winner» | sobrevive |
| Encargo del juez que incluye la tesis | lo mata el chequeo `thesis` y otras |

- La prueba `test_the_guides_name_the_fields_the_engine_reads` solo busca nombres de campos. La regla de turnos, el tope de rondas y que el juez no pase `disputada` a `no lo sé` no están fijados en la guía.
- Tampoco lo está la frase que define el trabajo del juez, que es la neutralidad que pide la spec. Las 9 filas `p4-15` no las cubren.
- **Arreglo:**
  - Comparar el texto de la guía con `turn_of`. Para ello, calcular los turnos con `turn_of("override", i)` y exigir en la guía «override 1 goes to auditor A».
  - Exigir «no third round» y «nobody, the judge included».
  - Exigir en el juez «Decide only whether **the cited evidence supports the claim as worded**».
  - Añadir una fila de mutación por cada una.

## Menores

- **m1. Confinamiento sin decir que es de convención.**
  - Los briefs lo plantean como «rules of your brief… whatever you find», que es honesto a medias.
  - Ni los agentes ni la guía dicen al analista que Claude Code no puede limitar `Bash`, `Read`, `Grep` ni `Glob` a una carpeta, y que por tanto es una convención que revisa la Task 18 en las trazas. Esto solo está en el plan (decisión 0008, Task 17).
  - Una línea en el paso 2 de la guía lo arregla. La lista de herramientas del juez ya es la mínima que Claude Code permite.
- **m2. Residuo de pista en los tipos de pregunta.** Ya anotado en la re-revisión como m2, y sigue.
  - Auditor, `cita`: «Read the whole passage in `sources/`: does it support what the note uses it for, in its own context?». Es la taxonomía de la spec, pero apunta al caso de la cita cortada.
  - Juez: «it is read out of its context». Por la misma razón.
  - No son fugas literales y las pruebas no las prohíben. Recomiendo anotar en `RESULTS.md` que acertar ahí es obediencia a la taxonomía.
- **m3. Segunda pasada de `pdf-pages` en la misma carpeta.**
  - El paso 4 de `visual-review.md` manda revisar «the new pages». El paso 1 usa `--out "<working folder>/pages"`, y `pdf-pages` falla con `pages_not_empty` si la carpeta no está vacía (`render_pages`).
  - Decir que cada pasada usa una carpeta nueva (`pages-2`).
- **m4. La guía visual contradice la spec y el mensaje del motor.**
  - La spec dice «each defect is fixed in the stylesheet or the table layout». `check_review` imprime «fixed_in names it; in the stylesheet or the layout of a table».
  - La guía manda dejar abierto cualquier defecto de hoja de estilo o tablas y no entregar. La decisión puede ser razonable (la skill no toca el motor), pero hay que registrarla como desviación de la spec y corregir el mensaje del motor, o `fixed_in` quedará sin sentido práctico.
  - La prueba fija además el salto de línea literal `"which belong to\n   the engine"`, que es frágil.
- **m5. «Disputada» dictada por el juez sin `positions`.**
  - Si el analista responde `sostenida` y el juez dictamina `disputada`, el motor exige `positions` (`positions_missing`).
  - La guía solo dice de `positions` en el resultado `disputada` del analista. Añadir «also when the judge rules disputada».
- **m6. La guía no dice qué hacer con una tesis fuera de las reglas.**
  - El motor exige 2 o 3 frases (`thesis_length`) y ningún dígito (`digits_in_text`). La guía no dice que el analista reescriba la tesis de un auditor que las incumple, ni que no cambie su sentido.
- **m7. Ejemplo con `o1` y `q3` que comparten texto.**
  - La retirada de `o1` y el ancla de `q3` son la misma frase de la sección 10. La corrección de `q3` dice «sección de fosos». Funciona, pero se lee como un error del ejemplo.
  - `audited_note_sha256` lleva un marcador, así que el ejemplo no se valida tal cual (la prueba lo rellena).
- **m8. `fable` sin comprobar.** El alias del tercer modelo no se puede comprobar aquí. Queda para la Task 18, como ya dice el plan, con el cambio en el fichero del agente y en `auditors[].model`.

## Qué no se ha encontrado

- Ninguna frase de los briefs, de las guías ni del ejemplo describe un fallo sembrado o un resultado esperado del banco, salvo lo anotado en I2 (ejemplo) y m2 (taxonomía). Las frases que más se acercan están citadas arriba.
- En la guía, «Answer on the evidence, not on who asked: give way when the question is right, hold when the evidence holds» es la frase de la spec («the analyst tends to give way…») y no la considero una pista.
- Las filas `p4-15` se han ejecutado con `tools/mutate.py --task p4-15`: 9 KILLED por aserción, 0 por error, 0 desconocidas.

Borrado de `/home/user/rv4-15` y `/home/user/rv4-15-tmp` al terminar.
