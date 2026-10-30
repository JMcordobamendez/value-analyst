# Revisión A del Plan 4 (cabecera y Tasks 1 a 9)

Plan: `docs/superpowers/plans/2026-10-30-value-analyst-plan4-skill.md` en `c0a7dc8`. Revisor A. Solo lectura sobre el repositorio; todo lo probado se hizo en una copia de `git archive c0a7dc8` (ya borrada).

**Veredicto: CHANGES.** Críticos 0, Importantes 5, menores 8.

## Cómo se comprobó

- Apliqué las Tasks 1 a 9 en orden con un programa que ejecuta literalmente los pasos «Fichero…», «sustituye… por…» y «añade al final…». Cada ancla apareció exactamente una vez, salvo lo dicho en I1.
- Las pruebas nuevas fallaron antes del código con el «Esperado» del paso 2 en las nueve tareas. Después pasaron con los números del paso 4 (5, 112, 55, 144, 172, 289, 21, 45 y 55). `ruff` salió limpio en todas.
- La suite completa tras la Task 9, con `VALOR_REQUIRE_GOLDEN=1`, salió sin ninguna `F` ni `E` (4616 puntos).
- Corrí `tools/mutate.py --task p4-N` en las nueve tareas, no solo en tres. De las 44 filas, 43 mueren por aserción. La fila 4 de `p4-1` sale `BROKEN` (I1).
- Además probé a mano los huecos que aparecen abajo (I2, I3, I4, m1 a m3 y el dominio excluido). El detalle está en cada hallazgo.

**Alcance y decisiones.** Las Tasks 1 a 9 no se desvían de la spec: no hay ESEF, importación de PDF, MCP ni Pluxee (solo se nombran como fuera de alcance). Ninguna decisión debilita la regla 3 de `check-note` ni `check-pdf`: la cita de la lectura de ASC 606 reutiliza `citations.verify`. La regla 7 y la tabla `interrogation` solo añaden exigencias. Los huecos que sí abren caminos «fail-open» son I3, I4 e I5.

## Importantes

### I1. Task 1, paso 5: la fila 4 de `p4-1` no ancla (`BROKEN`)

- **Dónde:** líneas 403-404 del plan.
- **Evidencia:** `python tools/mutate.py --task p4-1` da `BROKEN old text found 0 times in src/valor/cli.py`. El `old` termina en coma (`restated_figures(accounts),`), pero la Task 1 deja la línea con `)))` (plan, línea 342). La coma solo existe tras la Task 3 (líneas 1604 a 1611). El «Esperado: 4 KILLED… by assertion 4» no se cumple tal como está escrito.
- **Arreglo:** quitar la coma final de `old` y de `new` (`judgements={"overrides": in_force, "restatements": restated_figures(accounts)`). Sigue siendo único tras la Task 3, y la fila sigue muriendo.

### I2. Task 7: la rotación de la pregunta obligatoria se rompe al retirar un override

- **Dónde:** `check_structure`, línea 3831 del plan (`for turn, item in enumerate(mandatory_items(run))`).
- **Evidencia:**
  - Simulado con `tests/interrogation_support`: el run tiene los overrides 1, 2 y 3, con preguntas de A, B y C. Pasa sin problemas.
  - El override 1 acaba en *no lo sé*, así que el plan manda `override remove 1`, `report-tables --run` y volver a correr. La Task 1 dice que un retirado sin cifras desaparece de `judgements`.
  - Con el run `[2, 3]` el turno esperado pasa a A y B, y salen `mandatory_asker` en los overrides 2 y 3.
  - El flujo que el plan prescribe invalida el registro, que era correcto. El único test (`test_an_override_the_interrogation_did_not_support…`) solo cubre «retirado y aún no recargado» (`effect: removed`).
- **Consecuencia:** hay que falsificar quién preguntó, o repetir el interrogatorio.
- **Arreglo:**
  - Calcular el turno sobre el conjunto estable de preguntas obligatorias del registro unido a lo vigente en la corrida, ordenado por (tipo, id).
  - O fijar el turno por el id (id mod 3) en vez de por la posición.
  - Añadir un test del flujo completo: quitar el 1 de 3 y repetir.

### I3. Task 9: *no lo sé* y *corregida* no obligan a que la nota cambie

- **Dónde:** `check_record`, línea 4688 del plan y siguientes.
- **Evidencia:** solo se comprueba que el texto `withdrawn` esté en la sección 10. El test del plan (línea 4468) y `test_an_override_the_interrogation_did_not_support…` pasan con la frase anclada (`un foso amplio por su marca`) todavía intacta en la sección 6. Lo mismo vale para una *corregida* con la nota sin tocar.
- **Spec:** «the claim is withdrawn or downgraded… and moves to section 10» y «corregida: the note is changed». La regla «nada se sostiene solo porque lo escribió el analista» queda sin mecanismo.
- **Arreglo:**
  - Para *no lo sé*: el ancla (`_squash`) no debe aparecer en el cuerpo de la nota fuera de las secciones 10 y 11, o debe llevar un marcador `[juicio: …=no_lo_se]`. Si el ancla es una cifra o celda que sigue legítimamente, exigir ese marcador.
  - Para *corregida*: exigir que el texto de la nota sin la sección 11 difiera del `.audited.md`, o que el ancla ya no esté tal cual.

### I4. Task 3: una lectura de ASC 606 no tiene que ver con su cita, y sustituye el aviso visible

- **Dónde:** `ASC606_READ` y `asc606_extra` (líneas 1369-1385 del plan); `add_reading` solo llama a `verify`.
- **Evidencia:** con la fixture de `test_basis_reading.py` registré `--method not_material` con la cita «using the modified retrospective transition method, and the prior periods were not restated». Salió con código 0. La línea de las tablas pasó a «…su efecto no fue material», y el aviso «los años cruzan esa adopción» desapareció de `accounts_is`.
- **Consecuencia:** una cita verbatim pero irrelevante, elegida por el modelo, apaga el aviso de base del Plan 2. La pregunta obligatoria llega después, y `check-note` y `check-pdf` pasan antes.
- **Arreglo:**
  - Comprobar de forma determinista que la cita contiene el marcador del método. Por ejemplo, una expresión regular por método: «modified retrospective» para el modificado, «full retrospective» para el completo, y «not material»/«no material»/«did not have a material» para el no material. Si no la contiene, `reading_quote_method`.
  - Para `not_material`, conservar además el aviso genérico y añadir la línea de la lectura, hasta que el interrogatorio la sostenga.

### I5. Task 4: una fuente sin fecha pasa como vigente

- **Dónde:** `tiers_of` (línea 1995) y `if any(stale …)` (línea 2109).
- **Evidencia:**
  - `snapshot` sin `--published` guarda `stale: None`, y `any(None)` es falso. Una fuente sin fecha respalda un juicio sin «fuente antigua» ni nada.
  - La tabla `sources` (Task 5) sí dice «sin fecha», pero `check-note` no hace nada con eso.
  - La spec excluye lo que presenta hechos «whose author or date cannot be established» y exige que cada fuente web muestre su fecha.
- **Arreglo:** tratar `stale is None` de una fuente web (B, C o D) como no apta para sostener un juicio salvo con el calificativo «fuente sin fecha» (nuevo), o con `fuente antigua`. Test: una C sin fecha como segunda fuente de un foso.

## Menores

- **m1.** Los textos libres del registro no pueden llevar ningún dígito (`has_figures`, línea 3725).
  - Probado: «¿Dónde dice ASC 606…?» da `digits_in_text`.
  - Tampoco se puede escribir «10-K», «FY» ni un año en preguntas, tesis o `withdrawn`. Así, la línea que va a «Lo que no sé» tiene que redactarse sin año.
  - La decisión es sólida porque protege el hueco de la tabla del motor. Pero hay que decirlo con ejemplos en la guía de la Task 15 y en el mensaje del problema, y cubrir el caso «ASC 606» en un test.
- **m2.** Un registro mal formado (`rounds: [1]`, `anchor: 5`, `mandatory.id` como lista, `auditors: [1,2,3]`) no da un código del registro. Da `{"error":"internal"}`, con salida 1. Es fail-closed, pero la skill lee por `code`. Conviene un `isinstance(dict)` por nivel y un código `interrogation_record`.
- **m3.** Ni `anchor` ni `withdrawn` tienen longitud mínima. Probado: `anchor="a"` encaja en cualquier nota, y un `withdrawn` de una letra está en cualquier sección 10. Exigir al menos 4 palabras (o la misma `MIN_QUOTE_WORDS` de `citations`).
- **m4.** La prueba `command` solo comprueba que `output` sea un JSON con ese hash. No lo ata a `argv`. El registro tampoco recoge el modelo del juez (la spec dice Sonnet) ni que no vio la tesis. Añadir `judge: {"model": …}` obligatorio, y que `output` lleve la orden o el motor lo rehaga offline.
- **m5.**
  - El nivel de una instantánea lo declara la skill (`--tier A` en cualquier dominio). La regla 7 se fía de él. Las fuentes A podrían exigir una pregunta obligatoria al estilo de los overrides, o un dominio de una lista oficial.
  - Los documentos guardados nunca son «antiguos» (`False` fijo). Un 10-K de hace seis años que sostiene un juicio actual no se marca, aunque `documents[].filed` está en la corrida.
  - La lista de exclusión es corta (faltan `grok.com`, `notebooklm.google.com`, `meta.ai`). Los casos `perplexity.ai.`, el puerto y las mayúsculas sí quedan cubiertos (probado).
- **m6.** `EVENTS["asc606"] = (2017, 2019)` rechaza una adopción en FY2020, posible para ejercicios no naturales de empresas emergentes. Ampliar a 2020, o decirlo en la decisión.
- **m7.** Los pasos 2 de las Tasks 2, 5 y 6 solo corren el fichero de pruebas nuevo. Las pruebas cambiadas por «sustituye» (`test_report_cli`, `test_report_golden`, etc.) no se ven rechazar antes del código. La afirmación de la cabecera («las pruebas nuevas fallaron antes») queda cubierta, pero la de los ficheros tocados no. No lo comprobé aparte.
- **m8.** El «Esperado» del paso 2 de la Task 3 dice que `test_store.py` falla porque el esquema sigue en la versión 2. El comando de ese paso solo corre `test_basis_reading.py` (`8 failed` es correcto para ese fichero). Añadir `tests/test_store.py` al comando o quitar la frase.

## Diseño y tamaño

- **Interfaces:** coherentes entre tareas. `judgements_of` (Task 1) lo consumen la Task 3 (`basis_readings`), la Task 7 (`mandatory_items`) y la Task 9. `RUN_ORDER` y `table_base` sirven a las Tasks 5 y 9. Sin lógica duplicada con módulos existentes: `citations.verify` y `references.resolve` se reutilizan.
- **Pruebas:** las 44 filas matan por aserción, no por error, salvo la fila rota de I1. No encontré pruebas tautológicas. Los huecos de I2 a I5 son de casos no cubiertos, no de pruebas que no muerden.
- **Tamaño:** la Task 3 es la más pesada (módulo, migración 3, 17 sustituciones en `report.py` y `cli.py`, y 7 pruebas). Es viable para un implementador, pero es el candidato a partirse (lectura y almacén; después efectos en tablas) si la ejecución subagente se queda corta.
- **Regla 7 es opt-in:** un foso afirmado sin marcador no la dispara. Lo cubre `check-delivery` (Task 12), fuera de mi alcance; lo anoto para que la revisión B lo mire.
