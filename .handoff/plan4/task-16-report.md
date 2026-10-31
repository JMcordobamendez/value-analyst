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
